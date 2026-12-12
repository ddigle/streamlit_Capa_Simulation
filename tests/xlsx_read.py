# Purpose: 시험이 xlsx 통을 표준 라이브러리만으로 열어 시트 칸 값 · 서식과 엑셀 차트를 읽는 도우미.

"""xlsx 읽기 도우미(`capa_simulation.io.xlsx_small` 이 쓴 통).

저장소 의존성에 openpyxl 이 없다 — 시험도 표준 라이브러리로 읽는다. 칸마다 값(글자 · 숫자 · 빈 칸),
글자 셀인지 숫자 셀인지, 서식 번호가 가리키는 숫자 꼴 · 칠 · 굵기 · 테두리(「꼴:색」), 시트의 「오류
무시」 표지(`numberStoredAsText`)가 덮는 칸을 돌려준다. `read_charts` 는 시트 관계 → 드로잉 →
차트를 따라가 시트마다 차트(묶음 · 계열 idx · order · 참조 · 캐시 · 색 · 점 표지 · 축 id · 제목 ·
범례 · 닻)를 돌려준다.
"""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass
from xml.etree import ElementTree

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
CHART_NS = {
    "c": "http://schemas.openxmlformats.org/drawingml/2006/chart",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "xdr": "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing",
    "pr": "http://schemas.openxmlformats.org/package/2006/relationships",
}
_R_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
_REF = re.compile(r"^([A-Z]+)(\d+)$")
_RANGE = re.compile(r"^([A-Z]+)(\d+)(?::([A-Z]+)(\d+))?$")


@dataclass(frozen=True)
class ReadCell:
    value: str | float | None
    numeric: bool
    number_format: str
    fill: str | None
    bold: bool
    color: str | None
    left: str | None = None
    right: str | None = None
    top: str | None = None
    bottom: str | None = None


@dataclass(frozen=True)
class ReadSheet:
    name: str
    cells: dict[tuple[int, int], ReadCell]
    """(줄, 열) — 0부터."""

    freeze: tuple[int, int] | None
    widths: dict[int, float]
    number_text_ignored: frozenset[tuple[int, int]] = frozenset()
    """「텍스트 형식으로 저장된 숫자」 경고를 끈 칸 (줄, 열) — `ignoredErrors` 범위를 펼친 것."""

    def row(self, index: int) -> list[str | float | None]:
        columns = [column for row, column in self.cells if row == index]
        if not columns:
            return []
        return [
            self.cells[(index, column)].value if (index, column) in self.cells else None
            for column in range(max(columns) + 1)
        ]

    def column(self, index: int) -> list[str | float | None]:
        rows = max((row for row, _ in self.cells), default=-1)
        return [
            self.cells[(row, index)].value if (row, index) in self.cells else None
            for row in range(rows + 1)
        ]

    def find_row(self, label: str, column: int = 0) -> int:
        for (row, col), cell in sorted(self.cells.items()):
            if col == column and cell.value == label:
                return row
        raise AssertionError(f"{label!r} 줄이 없다")


def column_index(letters: str) -> int:
    number = 0
    for letter in letters:
        number = number * 26 + (ord(letter) - ord("A") + 1)
    return number - 1


def read_workbook(data: bytes) -> dict[str, ReadSheet]:
    """통 바이트 → 시트 이름 → 읽은 시트."""
    archive = zipfile.ZipFile(io.BytesIO(data))
    strings = [
        "".join(text.text or "" for text in item.iter(f"{{{NS['m']}}}t"))
        for item in _xml(archive, "xl/sharedStrings.xml").findall("m:si", NS)
    ]
    styles = _xml(archive, "xl/styles.xml")
    formats = {
        int(item.get("numFmtId", "0")): item.get("formatCode", "")
        for item in styles.findall("m:numFmts/m:numFmt", NS)
    }
    fonts = styles.findall("m:fonts/m:font", NS)
    fills = styles.findall("m:fills/m:fill", NS)
    borders = styles.findall("m:borders/m:border", NS)
    xfs = styles.findall("m:cellXfs/m:xf", NS)
    workbook = _xml(archive, "xl/workbook.xml")
    names = [item.get("name", "") for item in workbook.findall("m:sheets/m:sheet", NS)]
    sheets: dict[str, ReadSheet] = {}
    for number, name in enumerate(names, start=1):
        root = _xml(archive, f"xl/worksheets/sheet{number}.xml")
        cells: dict[tuple[int, int], ReadCell] = {}
        for cell in root.findall("m:sheetData/m:row/m:c", NS):
            matched = _REF.match(cell.get("r", ""))
            assert matched is not None
            position = (int(matched.group(2)) - 1, column_index(matched.group(1)))
            xf = xfs[int(cell.get("s", "0"))]
            font = fonts[int(xf.get("fontId", "0"))]
            fill = fills[int(xf.get("fillId", "0"))].find("m:patternFill/m:fgColor", NS)
            color = font.find("m:color", NS)
            edges = _edges(borders[int(xf.get("borderId", "0"))])
            raw = cell.find("m:v", NS)
            kind = cell.get("t")
            value: str | float | None
            if raw is None or raw.text is None:
                value = None
            elif kind == "s":
                value = strings[int(raw.text)]
            else:
                value = float(raw.text)
            cells[position] = ReadCell(
                value=value,
                numeric=raw is not None and kind is None,
                number_format=formats.get(int(xf.get("numFmtId", "0")), "General"),
                fill=fill.get("rgb") if fill is not None else None,
                bold=font.find("m:b", NS) is not None,
                color=color.get("rgb") if color is not None else None,
                **edges,
            )
        pane = root.find("m:sheetViews/m:sheetView/m:pane", NS)
        freeze = (
            (int(float(pane.get("ySplit", "0"))), int(float(pane.get("xSplit", "0"))))
            if pane is not None
            else None
        )
        widths = {
            int(item.get("min", "1")) - 1: float(item.get("width", "0"))
            for item in root.findall("m:cols/m:col", NS)
        }
        sheets[name] = ReadSheet(
            name=name,
            cells=cells,
            freeze=freeze,
            widths=widths,
            number_text_ignored=_ignored_number_text(root),
        )
    return sheets


def _ignored_number_text(root: ElementTree.Element) -> frozenset[tuple[int, int]]:
    """`ignoredErrors` 가운데 `numberStoredAsText` 범위 → 덮인 칸 (줄, 열)."""
    covered: set[tuple[int, int]] = set()
    for item in root.findall("m:ignoredErrors/m:ignoredError", NS):
        if item.get("numberStoredAsText") not in ("1", "true"):
            continue
        for ref in item.get("sqref", "").split():
            matched = _RANGE.match(ref)
            assert matched is not None, ref
            first_column, first_row, last_column, last_row = matched.groups()
            top, left = int(first_row) - 1, column_index(first_column)
            bottom = int(last_row) - 1 if last_row else top
            right = column_index(last_column) if last_column else left
            covered.update(
                (row, column) for row in range(top, bottom + 1) for column in range(left, right + 1)
            )
    return frozenset(covered)


def _edges(border: ElementTree.Element) -> dict[str, str | None]:
    """테두리 한 벌 → 변마다 「꼴:색」(없으면 None)."""
    edges: dict[str, str | None] = {}
    for side in ("left", "right", "top", "bottom"):
        element = border.find(f"m:{side}", NS)
        style = element.get("style") if element is not None else None
        color = element.find("m:color", NS) if element is not None else None
        edges[side] = f"{style}:{color.get('rgb') if color is not None else ''}" if style else None
    return edges


def _xml(archive: zipfile.ZipFile, name: str) -> ElementTree.Element:
    return ElementTree.fromstring(archive.read(name))


@dataclass(frozen=True)
class ReadSeries:
    shape: str
    """`bar` · `line` — 계열이 든 묶음."""

    idx: int
    order: int
    """`c:idx` · `c:order` 값 — 한 차트(plotArea 전체) 안에서 겹치면 안 된다."""

    name: str | None
    name_ref: str | None
    categories_ref: str
    values_ref: str
    categories: list[str | float | None]
    """캐시 점을 칸 차례로 펼친 것(점이 없으면 None)."""

    values: list[float | None]
    categories_numeric: bool
    category_count: int
    value_count: int
    color: str | None
    dashed: bool
    marker: str | None = None
    """선 계열 점 표지 꼴(`c:marker/c:symbol` 값 — `none` · `circle`), 표지 원소가 없으면 None."""

    marker_color: str | None = None
    """점 표지 칠 색(`c:marker/c:spPr` 의 첫 `srgbClr`), 없으면 None."""


@dataclass(frozen=True)
class ReadChart:
    part: str
    groups: list[tuple[str, str, tuple[str, ...]]]
    """(묶음 `bar` · `line`, grouping 값, 축 id 짝) — plotArea 차례."""

    category_axis: tuple[str, str]
    """(축 id, 건너 축 id)."""

    value_axis: tuple[str, str]
    value_format: tuple[str, str]
    """세로축 (formatCode, sourceLinked)."""

    title: str | None
    x_title: str | None
    y_title: str | None
    legend: str | None
    anchor: tuple[tuple[int, int], tuple[int, int]]
    """닻 ((줄, 열) 부터, (줄, 열) 까지) — 0부터, 까지 칸은 덮지 않는다."""

    series: list[ReadSeries]


def read_charts(data: bytes) -> dict[str, list[ReadChart]]:
    """통 바이트 → 시트 이름 → 그 시트의 차트(드로잉 안 차례). 차트 없는 시트는 빈 목록."""
    archive = zipfile.ZipFile(io.BytesIO(data))
    workbook = _xml(archive, "xl/workbook.xml")
    names = [item.get("name", "") for item in workbook.findall("m:sheets/m:sheet", NS)]
    found: dict[str, list[ReadChart]] = {}
    for number, name in enumerate(names, start=1):
        sheet = _xml(archive, f"xl/worksheets/sheet{number}.xml")
        drawing = sheet.find("m:drawing", NS)
        if drawing is None:
            found[name] = []
            continue
        sheet_rels = _rels(archive, f"xl/worksheets/_rels/sheet{number}.xml.rels")
        drawing_part = resolve_part("xl/worksheets", sheet_rels[drawing.get(_R_ID, "")])
        folder, _, leaf = drawing_part.rpartition("/")
        drawing_rels = _rels(archive, f"{folder}/_rels/{leaf}.rels")
        charts = []
        for anchor in _xml(archive, drawing_part).findall("xdr:twoCellAnchor", CHART_NS):
            frame = anchor.find("xdr:graphicFrame/a:graphic/a:graphicData/c:chart", CHART_NS)
            assert frame is not None
            part = resolve_part(folder, drawing_rels[frame.get(_R_ID, "")])
            charts.append(_read_chart(archive, part, _anchor(anchor)))
        found[name] = charts
    return found


def _rels(archive: zipfile.ZipFile, name: str) -> dict[str, str]:
    root = _xml(archive, name)
    return {
        item.get("Id", ""): item.get("Target", "")
        for item in root.findall("pr:Relationship", CHART_NS)
    }


def resolve_part(folder: str, target: str) -> str:
    """관계 파일이 든 파트의 폴더 + 상대 대상(`../charts/chart1.xml`) → 통 안 파트 이름."""
    parts = folder.split("/")
    for piece in target.split("/"):
        if piece == "..":
            parts.pop()
        else:
            parts.append(piece)
    return "/".join(parts)


def _anchor(anchor: ElementTree.Element) -> tuple[tuple[int, int], tuple[int, int]]:
    def point(tag: str) -> tuple[int, int]:
        element = anchor.find(f"xdr:{tag}", CHART_NS)
        assert element is not None
        return (
            int(element.findtext("xdr:row", "0", CHART_NS)),
            int(element.findtext("xdr:col", "0", CHART_NS)),
        )

    return point("from"), point("to")


def _rich_text(title: ElementTree.Element | None) -> str | None:
    if title is None:
        return None
    return "".join(text.text or "" for text in title.iter(f"{{{CHART_NS['a']}}}t"))


def _cache(reference: ElementTree.Element) -> tuple[int, dict[int, str]]:
    """strRef · numRef 의 캐시 → (점 수, 칸 차례 → 값 글)."""
    cache = reference.find("c:strCache", CHART_NS)
    if cache is None:
        cache = reference.find("c:numCache", CHART_NS)
    assert cache is not None
    count = int(cache.find("c:ptCount", CHART_NS).get("val", "0"))  # type: ignore[union-attr]
    points = {
        int(point.get("idx", "0")): point.findtext("c:v", "", CHART_NS)
        for point in cache.findall("c:pt", CHART_NS)
    }
    return count, points


def _read_chart(
    archive: zipfile.ZipFile, part: str, anchor: tuple[tuple[int, int], tuple[int, int]]
) -> ReadChart:
    root = _xml(archive, part)
    chart = root.find("c:chart", CHART_NS)
    assert chart is not None
    plot = chart.find("c:plotArea", CHART_NS)
    assert plot is not None
    groups = []
    series = []
    for group in plot:
        shape = {"barChart": "bar", "lineChart": "line"}.get(group.tag.rsplit("}", 1)[-1])
        if shape is None:
            continue
        grouping = group.find("c:grouping", CHART_NS)
        axes = tuple(item.get("val", "") for item in group.findall("c:axId", CHART_NS))
        groups.append((shape, grouping.get("val", "") if grouping is not None else "", axes))
        for item in group.findall("c:ser", CHART_NS):
            series.append(_read_series(item, shape))
    category = plot.find("c:catAx", CHART_NS)
    value = plot.find("c:valAx", CHART_NS)
    assert category is not None and value is not None
    number_format = value.find("c:numFmt", CHART_NS)
    legend = chart.find("c:legend/c:legendPos", CHART_NS)
    return ReadChart(
        part=part,
        groups=groups,
        category_axis=(
            category.find("c:axId", CHART_NS).get("val", ""),  # type: ignore[union-attr]
            category.find("c:crossAx", CHART_NS).get("val", ""),  # type: ignore[union-attr]
        ),
        value_axis=(
            value.find("c:axId", CHART_NS).get("val", ""),  # type: ignore[union-attr]
            value.find("c:crossAx", CHART_NS).get("val", ""),  # type: ignore[union-attr]
        ),
        value_format=(
            (number_format.get("formatCode", ""), number_format.get("sourceLinked", ""))
            if number_format is not None
            else ("", "")
        ),
        title=_rich_text(chart.find("c:title", CHART_NS)),
        x_title=_rich_text(category.find("c:title", CHART_NS)),
        y_title=_rich_text(value.find("c:title", CHART_NS)),
        legend=legend.get("val") if legend is not None else None,
        anchor=anchor,
        series=series,
    )


def _read_series(item: ElementTree.Element, shape: str) -> ReadSeries:
    name: str | None = None
    name_ref: str | None = None
    text = item.find("c:tx", CHART_NS)
    if text is not None:
        reference = text.find("c:strRef", CHART_NS)
        if reference is not None:
            name_ref = reference.findtext("c:f", "", CHART_NS)
            _, points = _cache(reference)
            name = points.get(0)
        else:
            name = text.findtext("c:v", None, CHART_NS)
    categories = item.find("c:cat/*", CHART_NS)
    values = item.find("c:val/c:numRef", CHART_NS)
    assert categories is not None and values is not None
    numeric = categories.tag.endswith("numRef")
    category_count, category_points = _cache(categories)
    value_count, value_points = _cache(values)
    color = item.find("c:spPr//a:srgbClr", CHART_NS)
    symbol = item.find("c:marker/c:symbol", CHART_NS)
    marker_fill = item.find("c:marker/c:spPr//a:srgbClr", CHART_NS)
    return ReadSeries(
        shape=shape,
        idx=int(item.find("c:idx", CHART_NS).get("val", "-1")),  # type: ignore[union-attr]
        order=int(item.find("c:order", CHART_NS).get("val", "-1")),  # type: ignore[union-attr]
        name=name,
        name_ref=name_ref,
        categories_ref=categories.findtext("c:f", "", CHART_NS),
        values_ref=values.findtext("c:f", "", CHART_NS),
        categories=[
            (float(category_points[i]) if numeric else category_points[i])
            if i in category_points
            else None
            for i in range(category_count)
        ],
        values=[float(value_points[i]) if i in value_points else None for i in range(value_count)],
        categories_numeric=numeric,
        category_count=category_count,
        value_count=value_count,
        color=color.get("val") if color is not None else None,
        dashed=item.find("c:spPr/a:ln/a:prstDash", CHART_NS) is not None,
        marker=symbol.get("val") if symbol is not None else None,
        marker_color=marker_fill.get("val") if marker_fill is not None else None,
    )
