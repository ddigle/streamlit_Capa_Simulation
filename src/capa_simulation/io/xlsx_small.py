# Purpose: 값 · 서식 · 열 너비 · 고정 · 엑셀 차트를 든 작은 xlsx 통을 표준 라이브러리만으로 쓴다.

"""작은 xlsx 작성기.

화면 표 하나를 서식째 엑셀로 내려받게 하는 자리다(공정 Capa 상세 「시트 엑셀」). 새 의존성을 넣지
않는다 — 사내 이미지 · WebIDE 가 새 패키지를 받는지 따로 확인해야 하므로 `io/s3_small.py` 처럼
표준 라이브러리(`zipfile` · 글자 XML)만 쓴다.

- **순수 함수다.** Streamlit · 토큰 · 도메인을 모른다 — 색은 `#RRGGBB` 글자, 숫자 꼴은 Excel 꼴
  글자로 받는다. 화면의 무엇을 어떤 칸으로 옮길지는 부르는 쪽(`components/process_capa_workbook.py`)
  몫이다.
- **Excel 이 「복구」 창 없이 여는 꼴**을 지킨다 — 요소 차례는 ECMA-376 차례(worksheet:
  `dimension` · `sheetViews` · `sheetFormatPr` · `cols` · `sheetData` · `pageMargins` ·
  `ignoredErrors`, styles: `numFmts` · `fonts` · `fills` · `borders` · `cellStyleXfs` · `cellXfs` ·
  `cellStyles`), `fills` 의 첫 둘은 `none` · `gray125`, 사용자 숫자 꼴 번호는 164 부터, 색은
  `FFRRGGBB`, `[Content_Types].xml` · `_rels/.rels` · `xl/_rels/workbook.xml.rels` · `docProps` 를
  갖춘다. 뼈대는 xlsxwriter 출력과 같다(테마 파트만 없다 — 글꼴이 테마를 가리키지 않는다).
- **글자는 sharedStrings** 이고 XML 1.0 이 받지 않는 제어 문자는 걷는다. 앞뒤 빈칸은
  `xml:space="preserve"` 로 지킨다.
- **숫자 칸은 숫자 셀**이다. NaN · 무한은 빈 칸이다(그대로 쓰면 Excel 이 복구 창을 띄운다).
  `bool` 은 글자다.
- **숫자처럼 보이는 글자 칸**(달 머리 「26.11」 · 「2026」 처럼 부르는 쪽이 글자로 넘긴 것 — 숫자로
  두면 「26.1」 처럼 끝 0 이 사라진다)은 Excel 이 초록 삼각형(「텍스트 형식으로 저장된 숫자」)을
  띄운다. 작성기가 그런 칸을 모아 시트의 「오류 무시」 표지(`ignoredErrors` · `numberStoredAsText`)
  범위로 싣는다 — 이웃 칸은 범위로 묶는다. 숫자 칸 · 숫자로 안 보이는 글자 칸은 덮지 않는다.
- **통이 늘 같다** — zip 항목 시각과 문서 속성 시각은 넘긴 값(없으면 고정 값)이라 같은 입력은 같은
  바이트다.
- **엑셀 차트 셋**(`Chart` — 꺾은선 · 묶은 세로 막대+꺾은선(세로축 하나) · 100% 누적 세로 막대)을
  시트에 얹는다. 계열 값 · 항목은 같은 시트의 한 줄 또는 한 열 칸 범위(`'시트'!$B$2:$M$2`)를
  가리키고 캐시는 그 칸 값이다. 차트 · 드로잉 XML 은 xlsxwriter 3.2.0 이 같은 차트에 쓰는 꼴(원소
  차례 · 축 id 짝 · 캐시 · 관계 · `[Content_Types].xml` 덮어쓰기)을 따르고, 차트 파트는 기존 파트
  뒤에만 붙어 **차트가 없는 통은 바이트가 그대로**다. 테마 파트가 없어 계열 색은 늘 적는다 — 색은
  부르는 쪽이 차트 팔레트(`Chart.colors`)나 계열 색(`ChartSeries.color`)으로 넘긴다(기본 팔레트가
  없다 — 토큰을 모른다).
"""

from __future__ import annotations

import io
import math
import numbers
import re
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Final, Literal
from xml.sax.saxutils import escape

__all__ = [
    "CellRange",
    "Chart",
    "ChartSeries",
    "Edge",
    "Sheet",
    "Style",
    "XlsxCell",
    "column_letter",
    "workbook_bytes",
]

# 문서 속성 · zip 항목 시각(넘기지 않으면). 같은 입력이 같은 바이트가 되게 한다.
_FIXED_TIME: Final = datetime(2026, 1, 1)
# Excel 기본 글꼴 · 크기. 한글 화면이라 맑은 고딕이다.
DEFAULT_FONT: Final = "맑은 고딕"
DEFAULT_FONT_SIZE: Final = 10.0
# 시트 이름 — Excel 은 31자까지, 이 글자들을 받지 않는다.
_SHEET_NAME_MAX: Final = 31
_SHEET_NAME_FORBIDDEN: Final = frozenset("[]:*?/\\")
# 사용자 숫자 꼴의 첫 번호(그 앞은 Excel 내장 꼴이다).
_FIRST_CUSTOM_FORMAT_ID: Final = 164
# XML 1.0 이 받지 않는 문자(탭 · 줄바꿈 · 캐리지 리턴 밖의 제어 문자, 대리 쌍 반쪽, FFFE · FFFF).
_ILLEGAL_XML: Final = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff￾￿]")
_HORIZONTAL: Final = frozenset({"left", "center", "right"})
_VERTICAL: Final = frozenset({"top", "center", "bottom"})
_EDGE_STYLES: Final = frozenset({"thin", "medium", "thick", "dashed", "dotted", "hair"})
# Excel 이 숫자로 읽을 글자 — 부호 · 천 단위 쉼표 · 소수 · 지수 · 끝 % 와 앞뒤 빈칸. 넓게
# 잡는다(덮어도 그 칸에는 해가 없고, 놓치면 초록 삼각형이 남는다). 「nan」 · 「inf」 · 「1_0」 ·
# U+2212 부호는 Excel 이 숫자로 읽지 않아 뺀다. 첫 글자로 먼저 거른다 — 큰 표(5만 칸)의 글자
# 칸마다 든다.
_NUMBER_LIKE: Final = re.compile(
    r" *[+-]?(?:(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?%? *"
)
_NUMBER_START: Final = frozenset("0123456789+-. ")

_NS_MAIN: Final = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_NS_REL: Final = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_NS_PACKAGE_REL: Final = "http://schemas.openxmlformats.org/package/2006/relationships"
_NS_CHART: Final = "http://schemas.openxmlformats.org/drawingml/2006/chart"
_NS_DRAWING: Final = "http://schemas.openxmlformats.org/drawingml/2006/main"
_NS_SHEET_DRAWING: Final = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
_XML_HEAD: Final = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'

ChartKind = Literal["line", "column_line", "percent_column"]
LegendPosition = Literal["right", "left", "top", "bottom"]
_CHART_KINDS: Final = frozenset({"line", "column_line", "percent_column"})
_LEGEND_POSITIONS: Final = {"right": "r", "left": "l", "top": "t", "bottom": "b"}
# 선 계열 굵기 — Excel 기본 꺾은선 굵기 2.25pt(EMU). 색만 적고 굵기를 비우면 Excel 이 가는
# 선으로 그린다.
_LINE_WIDTH_EMU: Final = 28575
# 선 계열 점 표지(`ChartSeries.markers`) — Excel 「표식이 있는 꺾은선」 기본 크기 5 ·
# 동그라미, 테두리 0.75pt(EMU). 색은 그 계열 선 색이다.
_MARKER_SIZE: Final = 5
_MARKER_EDGE_EMU: Final = 9525


@dataclass(frozen=True)
class Edge:
    """테두리 한 변 — `style` 은 `thin` · `medium` · `thick` · `dashed` · `dotted` · `hair`."""

    style: str
    color: str

    def __post_init__(self) -> None:
        if self.style not in _EDGE_STYLES:
            raise ValueError(f"테두리 꼴을 모릅니다: {self.style}")
        _argb(self.color)


@dataclass(frozen=True)
class Style:
    """칸 하나의 서식. 비운 칸은 Excel 기본(글꼴 `DEFAULT_FONT` · 칠 없음 · 일반 꼴)이다."""

    bold: bool = False
    color: str | None = None
    """글자색 `#RRGGBB`."""

    size: float | None = None
    """글자 크기(pt). None 이면 `DEFAULT_FONT_SIZE`."""

    fill: str | None = None
    """칠 `#RRGGBB`(단색)."""

    number_format: str | None = None
    """Excel 숫자 꼴 글자(`+#,##0.0;"−"#,##0.0;0.0` 꼴). None 이면 일반."""

    horizontal: str | None = None
    vertical: str | None = "center"
    indent: int = 0
    wrap: bool = False
    left: Edge | None = None
    right: Edge | None = None
    top: Edge | None = None
    bottom: Edge | None = None

    def __post_init__(self) -> None:
        if self.horizontal is not None and self.horizontal not in _HORIZONTAL:
            raise ValueError(f"가로 정렬을 모릅니다: {self.horizontal}")
        if self.vertical is not None and self.vertical not in _VERTICAL:
            raise ValueError(f"세로 정렬을 모릅니다: {self.vertical}")
        for color in (self.color, self.fill):
            if color is not None:
                _argb(color)


PLAIN: Final = Style()

CellValue = str | int | float | None


@dataclass(frozen=True)
class XlsxCell:
    """칸 하나 — 값(글자 · 숫자 · 빈 칸)과 서식."""

    value: CellValue = None
    style: Style = PLAIN


@dataclass(frozen=True)
class Sheet:
    """시트 하나.

    `rows` 는 위에서 아래로 줄, 줄마다 왼쪽부터 칸이다(None 은 아무것도 없는 칸). `widths` 는 열
    번호(0부터) → Excel 열 너비, `heights` 는 줄 번호(0부터) → 줄 높이(pt), `freeze` 는 (위에 고정할
    줄 수, 왼쪽에 고정할 열 수)다.
    """

    name: str
    rows: Sequence[Sequence[XlsxCell | None]]
    widths: Mapping[int, float] = field(default_factory=dict)
    heights: Mapping[int, float] = field(default_factory=dict)
    freeze: tuple[int, int] | None = None
    charts: Sequence[Chart] = ()
    """이 시트에 얹는 차트 — 범위는 이 시트의 칸이다."""

    def __post_init__(self) -> None:
        if not self.name or len(self.name) > _SHEET_NAME_MAX:
            raise ValueError(f"시트 이름은 1~{_SHEET_NAME_MAX}자입니다: {self.name!r}")
        # 작은따옴표로 시작하거나 끝나는 이름은 Excel 이 받지 않는다(차트 수식 `'이름'!` 에도 든다).
        if set(self.name) & _SHEET_NAME_FORBIDDEN or "'" in (self.name[0], self.name[-1]):
            raise ValueError(f"시트 이름에 쓸 수 없는 글자가 있습니다: {self.name!r}")
        if self.freeze is not None and (self.freeze[0] < 0 or self.freeze[1] < 0):
            raise ValueError("고정 줄 · 열 수는 0 이상입니다.")
        if self.charts:
            height = len(self.rows)
            width = max((len(row) for row in self.rows), default=0)
            for chart in self.charts:
                for row, column in chart.cells():
                    if row >= height or column >= width:
                        raise ValueError(
                            f"차트 범위가 시트({self.name!r}, {height}줄 × {width}열) 밖입니다: "
                            f"{column_letter(column)}{row + 1}"
                        )


@dataclass(frozen=True)
class CellRange:
    """한 줄 또는 한 열의 칸 범위 — (줄, 열) 0부터, 양 끝을 넣는다."""

    first: tuple[int, int]
    last: tuple[int, int]

    def __post_init__(self) -> None:
        (top, left), (bottom, right) = self.first, self.last
        if min(top, left) < 0 or bottom < top or right < left:
            raise ValueError(f"칸 범위는 왼쪽 위 → 오른쪽 아래, 0 이상입니다: {self}")
        if top != bottom and left != right:
            raise ValueError(f"칸 범위는 한 줄이나 한 열입니다: {self}")

    def cells(self) -> list[tuple[int, int]]:
        (top, left), (bottom, right) = self.first, self.last
        return [
            (row, column) for row in range(top, bottom + 1) for column in range(left, right + 1)
        ]


@dataclass(frozen=True)
class ChartSeries:
    """차트 계열 하나 — 값 칸 범위, 이름(칸 (줄, 열) 이면 그 칸 글 · 글이면 그대로 · None 이면
    Excel 기본 「계열1」), 색 `#RRGGBB`(None 이면 차트 팔레트 `Chart.colors` 의 계열 차례 색)."""

    values: CellRange
    name: tuple[int, int] | str | None = None
    color: str | None = None
    line: bool = False
    """막대+선 차트(`column_line`)에서 이 계열을 꺾은선으로 — 다른 차트에서는 쓰지 않는다."""

    dashed: bool = False
    """선 계열을 점선으로(목표 수평선 같은 것)."""

    markers: bool = False
    """선 계열의 값 칸마다 점 표지(동그라미 — 선 색). 빈 칸에는 서지 않고, 앞뒤 칸이 빈 값도 점
    하나로 보인다. 끄면 표지 없음(`symbol none`)이다."""

    def __post_init__(self) -> None:
        if self.color is not None:
            _argb(self.color)


@dataclass(frozen=True)
class Chart:
    """시트에 얹는 엑셀 차트 하나.

    `kind` 는 `line`(꺾은선) · `column_line`(묶은 세로 막대 + 꺾은선, 세로축 하나) ·
    `percent_column`(100% 누적 세로 막대). 모든 계열이 `categories`(항목 칸 범위)와 같은 칸 수다.
    자리는 칸 기준 — `top_left` 칸부터 `bottom_right` 칸까지(둘 다 넣는다, (줄, 열) 0부터).
    `number_format` 은 세로축 숫자 꼴(None 이면 칸 꼴을 따른다 — 100% 누적은 `0%`).
    `colors` 는 색(`#RRGGBB`)을 정하지 않은 계열이 계열 차례로 돌아 쓰는 팔레트다(모자라면 처음부터
    다시 돈다). 이 모듈에는 기본 팔레트가 없다 — 색 없는 계열이 있는데 팔레트가 비면 거절한다.
    """

    kind: ChartKind
    categories: CellRange
    series: Sequence[ChartSeries]
    top_left: tuple[int, int]
    bottom_right: tuple[int, int]
    title: str | None = None
    x_title: str | None = None
    y_title: str | None = None
    legend: LegendPosition | None = "bottom"
    number_format: str | None = None
    colors: Sequence[str] = ()

    def __post_init__(self) -> None:
        if self.kind not in _CHART_KINDS:
            raise ValueError(f"차트 종류를 모릅니다: {self.kind}")
        for color in self.colors:
            _argb(color)
        if not self.colors and any(item.color is None for item in self.series):
            raise ValueError(
                "색을 정하지 않은 계열이 있는데 차트 팔레트(`colors`)가 비었습니다 — "
                "부르는 쪽이 색을 넘깁니다."
            )
        if self.legend is not None and self.legend not in _LEGEND_POSITIONS:
            raise ValueError(f"범례 자리를 모릅니다: {self.legend}")
        if not self.series:
            raise ValueError("차트에 계열이 하나는 있어야 합니다.")
        count = len(self.categories.cells())
        for item in self.series:
            if len(item.values.cells()) != count:
                raise ValueError(
                    f"계열 칸 수가 항목 칸 수와 다릅니다(항목 {count}칸): {item.values}"
                )
        lines = [item.line for item in self.series]
        if self.kind == "column_line" and (all(lines) or not any(lines)):
            raise ValueError(
                "막대+선 차트는 막대 계열과 선(`line=True`) 계열이 하나씩은 있어야 합니다."
            )
        if self.kind != "column_line" and any(lines):
            raise ValueError("`line=True` 는 막대+선 차트에서만 씁니다.")
        if any(item.dashed and self.kind != "line" and not item.line for item in self.series):
            raise ValueError("점선은 선 계열에만 씁니다.")
        if any(item.markers and self.kind != "line" and not item.line for item in self.series):
            raise ValueError("점 표지는 선 계열에만 씁니다.")
        (top, left), (bottom, right) = self.top_left, self.bottom_right
        if min(top, left) < 0 or bottom < top or right < left:
            raise ValueError("차트 자리는 왼쪽 위 칸 → 오른쪽 아래 칸, 0 이상입니다.")

    def cells(self) -> list[tuple[int, int]]:
        """차트가 가리키는 칸 전부 — 항목 · 계열 값 · 이름 칸."""
        found = self.categories.cells()
        for item in self.series:
            found += item.values.cells()
            if isinstance(item.name, tuple):
                found.append(item.name)
        return found


def column_letter(index: int) -> str:
    """열 번호(0부터) → Excel 열 이름(A · Z · AA · …)."""
    if index < 0:
        raise ValueError("열 번호는 0 이상입니다.")
    letters = ""
    number = index + 1
    while number:
        number, rest = divmod(number - 1, 26)
        letters = chr(ord("A") + rest) + letters
    return letters


def workbook_bytes(sheets: Sequence[Sheet], *, created: datetime | None = None) -> bytes:
    """시트들을 xlsx 통 하나의 바이트로 낸다. 첫 시트가 열린 시트다."""
    if not sheets:
        raise ValueError("시트가 하나는 있어야 합니다.")
    names = [sheet.name for sheet in sheets]
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError(f"시트 이름이 겹칩니다: {names}")
    moment = created or _FIXED_TIME
    styles = _StyleBook()
    strings = _StringTable()
    sheet_parts = [
        _sheet_xml(sheet, styles, strings, selected=position == 0, drawing=bool(sheet.charts))
        for position, sheet in enumerate(sheets)
    ]
    chart_parts = _chart_parts(sheets)
    chart_count = sum(len(sheet.charts) for sheet in sheets)
    drawing_count = sum(1 for sheet in sheets if sheet.charts)
    parts: list[tuple[str, str]] = [
        ("[Content_Types].xml", _content_types_xml(len(sheets), chart_count, drawing_count)),
        ("_rels/.rels", _root_rels_xml()),
        ("docProps/app.xml", _app_xml(names)),
        ("docProps/core.xml", _core_xml(moment)),
        ("xl/workbook.xml", _workbook_xml(names)),
        ("xl/_rels/workbook.xml.rels", _workbook_rels_xml(len(sheets))),
        ("xl/styles.xml", styles.xml()),
        ("xl/sharedStrings.xml", strings.xml()),
    ]
    parts += [
        (f"xl/worksheets/sheet{number}.xml", part)
        for number, part in enumerate(sheet_parts, start=1)
    ]
    # 차트 파트는 기존 파트 뒤에만 붙는다 — 차트가 없는 통은 바이트가 그대로다.
    parts += chart_parts
    buffer = io.BytesIO()
    stamp = (moment.year, moment.month, moment.day, moment.hour, moment.minute, moment.second)
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, body in parts:
            info = zipfile.ZipInfo(name, date_time=stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, body.encode("utf-8"))
    return buffer.getvalue()


# ================================================================== 시트


def _sheet_xml(
    sheet: Sheet, styles: _StyleBook, strings: _StringTable, *, selected: bool, drawing: bool
) -> str:
    width = max((len(row) for row in sheet.rows), default=0)
    height = len(sheet.rows)
    dimension = f"A1:{column_letter(width - 1)}{height}" if width and height else "A1"
    parts = [
        _XML_HEAD,
        f'<worksheet xmlns="{_NS_MAIN}" xmlns:r="{_NS_REL}">',
        f'<dimension ref="{dimension}"/>',
        _sheet_views_xml(sheet.freeze, selected=selected),
        '<sheetFormatPr defaultRowHeight="15"/>',
    ]
    if sheet.widths:
        parts.append("<cols>")
        for column in sorted(sheet.widths):
            value = _width(sheet.widths[column])
            parts.append(
                f'<col min="{column + 1}" max="{column + 1}" width="{value}" customWidth="1"/>'
            )
        parts.append("</cols>")
    parts.append("<sheetData>")
    # 숫자처럼 보이는 글자 칸 (줄, 열) — 줄 · 열 차례로 모인다.
    number_text: list[tuple[int, int]] = []
    for row_index, row in enumerate(sheet.rows):
        cells = [
            _cell_xml(
                cell,
                f"{column_letter(column)}{row_index + 1}",
                styles,
                strings,
                at=(row_index, column),
                number_text=number_text,
            )
            for column, cell in enumerate(row)
            if cell is not None
        ]
        cells = [cell for cell in cells if cell]
        row_height = sheet.heights.get(row_index)
        attributes = f' r="{row_index + 1}"'
        if row_height is not None:
            attributes += f' ht="{_number_text(float(row_height))}" customHeight="1"'
        if cells:
            parts.append(f"<row{attributes}>" + "".join(cells) + "</row>")
        elif row_height is not None:
            parts.append(f"<row{attributes}/>")
    parts.append("</sheetData>")
    parts.append(
        '<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>'
    )
    # ECMA-376 차례로 `pageMargins` 뒤(그 사이 `pageSetup` · `headerFooter` · 쪽 나눔은 이
    # 작성기가 쓰지 않는다). 빈 `ignoredErrors` 는 받지 않으므로 칸이 없으면 싣지 않는다.
    if number_text:
        parts.append(
            f'<ignoredErrors><ignoredError sqref="{_sqref(number_text)}" '
            'numberStoredAsText="1"/></ignoredErrors>'
        )
    # 차트 드로잉은 ECMA-376 차례로 `ignoredErrors` 뒤 — 시트 관계 파일의 첫 관계다.
    if drawing:
        parts.append('<drawing r:id="rId1"/>')
    parts.append("</worksheet>")
    return "".join(parts)


def _sqref(cells: Sequence[tuple[int, int]]) -> str:
    """(줄, 열) 칸들(줄 · 열 차례) → `sqref` 글. 한 줄에서 이웃한 열은 가로 범위로, 같은 가로
    범위가 바로 아래 줄에 이어지면 한 네모로 묶는다. 네모는 (첫 줄, 첫 열) 차례다."""
    runs: list[tuple[int, int, int]] = []
    for row, column in cells:
        if runs and runs[-1][0] == row and runs[-1][2] == column - 1:
            runs[-1] = (row, runs[-1][1], column)
        else:
            runs.append((row, column, column))
    growing: dict[tuple[int, int], tuple[int, int]] = {}
    boxes: list[tuple[int, int, int, int]] = []
    for row, first, last in runs:
        box = growing.get((first, last))
        if box is not None and box[1] == row - 1:
            growing[(first, last)] = (box[0], row)
            continue
        if box is not None:
            boxes.append((box[0], first, box[1], last))
        growing[(first, last)] = (row, row)
    boxes += [(top, first, bottom, last) for (first, last), (top, bottom) in growing.items()]
    refs = []
    for top, first, bottom, last in sorted(boxes):
        start = f"{column_letter(first)}{top + 1}"
        end = f"{column_letter(last)}{bottom + 1}"
        refs.append(start if start == end else f"{start}:{end}")
    return " ".join(refs)


def _sheet_views_xml(freeze: tuple[int, int] | None, *, selected: bool) -> str:
    view = '<sheetView workbookViewId="0"' + (' tabSelected="1"' if selected else "")
    if freeze is None or freeze == (0, 0):
        return f"<sheetViews>{view}/></sheetViews>"
    rows, columns = freeze
    top_left = f"{column_letter(columns)}{rows + 1}"
    if rows and columns:
        pane = (
            f'<pane xSplit="{columns}" ySplit="{rows}" topLeftCell="{top_left}" '
            'activePane="bottomRight" state="frozen"/>'
            f'<selection pane="topRight" activeCell="{column_letter(columns)}1" '
            f'sqref="{column_letter(columns)}1"/>'
            f'<selection pane="bottomLeft" activeCell="A{rows + 1}" sqref="A{rows + 1}"/>'
            f'<selection pane="bottomRight" activeCell="{top_left}" sqref="{top_left}"/>'
        )
    elif rows:
        pane = (
            f'<pane ySplit="{rows}" topLeftCell="{top_left}" activePane="bottomLeft" '
            'state="frozen"/>'
            f'<selection pane="bottomLeft" activeCell="{top_left}" sqref="{top_left}"/>'
        )
    else:
        pane = (
            f'<pane xSplit="{columns}" topLeftCell="{top_left}" activePane="topRight" '
            'state="frozen"/>'
            f'<selection pane="topRight" activeCell="{top_left}" sqref="{top_left}"/>'
        )
    return f"<sheetViews>{view}>{pane}</sheetView></sheetViews>"


def _cell_xml(
    cell: XlsxCell,
    ref: str,
    styles: _StyleBook,
    strings: _StringTable,
    *,
    at: tuple[int, int],
    number_text: list[tuple[int, int]],
) -> str:
    """칸 하나의 `<c>`. 숫자처럼 보이는 글자 칸이면 그 자리(`at`)를 `number_text` 에 더한다."""
    style_id = styles.index(cell.style)
    style = f' s="{style_id}"' if style_id else ""
    value = cell.value
    # 흔한 꼴(파이썬 실수 · 글자)은 추상 기반 검사 없이 먼저 — 큰 표(5만 칸)에서 칸마다 든다.
    if type(value) is float:
        if not math.isfinite(value):
            return f'<c r="{ref}"{style}/>' if style_id else ""
        return f'<c r="{ref}"{style}><v>{_number_text(value)}</v></c>'
    if type(value) is str and value:
        return _text_xml(value, ref, style, strings, at=at, number_text=number_text)
    if isinstance(value, bool):
        value = "TRUE" if value else "FALSE"
    if isinstance(value, numbers.Integral):
        return f'<c r="{ref}"{style}><v>{int(value)}</v></c>'
    if isinstance(value, numbers.Real):
        number = float(value)
        if not math.isfinite(number):
            return f'<c r="{ref}"{style}/>' if style_id else ""
        return f'<c r="{ref}"{style}><v>{_number_text(number)}</v></c>'
    if value is None:
        return f'<c r="{ref}"{style}/>' if style_id else ""
    return _text_xml(str(value), ref, style, strings, at=at, number_text=number_text)


def _text_xml(
    raw: str,
    ref: str,
    style: str,
    strings: _StringTable,
    *,
    at: tuple[int, int],
    number_text: list[tuple[int, int]],
) -> str:
    """글자 칸 — sharedStrings 번호. 걷고 나서 비면 서식만 남는 칸(서식도 없으면 칸 없음)이다."""
    text = _clean(raw)
    if not text:
        return f'<c r="{ref}"{style}/>' if style else ""
    if text[0] in _NUMBER_START and _NUMBER_LIKE.fullmatch(text):
        number_text.append(at)
    return f'<c r="{ref}"{style} t="s"><v>{strings.index(text)}</v></c>'


def _number_text(value: int | float) -> str:
    """숫자 칸 글자 — 정수는 그대로, 실수는 되읽어 같은 가장 짧은 글자(`repr`)."""
    if isinstance(value, int):
        return str(value)
    if value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    return repr(value)


def _width(value: float) -> str:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"열 너비는 양수입니다: {value}")
    return _number_text(round(float(value), 4))


def _clean(text: str) -> str:
    return _ILLEGAL_XML.sub("", text)


# ================================================================== 글자 표


class _StringTable:
    def __init__(self) -> None:
        self._order: list[str] = []
        self._index: dict[str, int] = {}
        self._count = 0

    def index(self, text: str) -> int:
        self._count += 1
        found = self._index.get(text)
        if found is None:
            found = len(self._order)
            self._index[text] = found
            self._order.append(text)
        return found

    def xml(self) -> str:
        items = []
        for text in self._order:
            preserve = ' xml:space="preserve"' if text != text.strip() or "\n" in text else ""
            items.append(f"<si><t{preserve}>{escape(text)}</t></si>")
        return (
            _XML_HEAD
            + f'<sst xmlns="{_NS_MAIN}" count="{self._count}" uniqueCount="{len(self._order)}">'
            + "".join(items)
            + "</sst>"
        )


# ================================================================== 서식 표


@dataclass(frozen=True)
class _Font:
    bold: bool
    color: str | None
    size: float


@dataclass(frozen=True)
class _Border:
    left: Edge | None
    right: Edge | None
    top: Edge | None
    bottom: Edge | None


@dataclass(frozen=True)
class _Xf:
    format_id: int
    font_id: int
    fill_id: int
    border_id: int
    horizontal: str | None
    vertical: str | None
    indent: int
    wrap: bool


class _StyleBook:
    """서식 → `cellXfs` 번호. 글꼴 · 칠 · 테두리 · 숫자 꼴은 같은 값을 한 번만 싣는다."""

    def __init__(self) -> None:
        self._formats: dict[str, int] = {}
        self._fonts: dict[_Font, int] = {_Font(False, None, DEFAULT_FONT_SIZE): 0}
        # 첫 둘은 Excel 이 늘 기대하는 자리(none · gray125)다 — 다른 값을 두면 복구 창이 뜬다.
        self._fills: dict[str | None, int] = {None: 0}
        self._borders: dict[_Border, int] = {_Border(None, None, None, None): 0}
        default = _Xf(0, 0, 0, 0, None, None, 0, False)
        self._xfs: dict[_Xf, int] = {default: 0}
        self._cache: dict[Style, int] = {}
        # 같은 서식 객체를 여러 칸이 나눠 쓰는 표(부르는 쪽이 서식을 한 번 지어 돌려씀)는 객체 값
        # 해시 없이 찾는다. 객체를 함께 쥐어 두므로 그 id 가 이 통을 짓는 동안 다른 객체로 바뀌지
        # 않는다.
        self._by_identity: dict[int, tuple[Style, int]] = {}

    def index(self, style: Style) -> int:
        known = self._by_identity.get(id(style))
        if known is not None and known[0] is style:
            return known[1]
        found = self._value_index(style)
        self._by_identity[id(style)] = (style, found)
        return found

    def _value_index(self, style: Style) -> int:
        cached = self._cache.get(style)
        if cached is not None:
            return cached
        if style == PLAIN:
            self._cache[style] = 0
            return 0
        format_id = 0
        if style.number_format:
            format_id = self._formats.setdefault(
                style.number_format, _FIRST_CUSTOM_FORMAT_ID + len(self._formats)
            )
        font = _Font(
            style.bold,
            style.color.upper() if style.color else None,
            DEFAULT_FONT_SIZE if style.size is None else float(style.size),
        )
        font_id = self._fonts.setdefault(font, len(self._fonts))
        fill_key = style.fill.upper() if style.fill else None
        fill_id = self._fills.setdefault(fill_key, len(self._fills) + 1)
        border = _Border(style.left, style.right, style.top, style.bottom)
        border_id = self._borders.setdefault(border, len(self._borders))
        xf = _Xf(
            format_id,
            font_id,
            fill_id,
            border_id,
            style.horizontal,
            style.vertical,
            max(0, int(style.indent)),
            style.wrap,
        )
        xf_id = self._xfs.setdefault(xf, len(self._xfs))
        self._cache[style] = xf_id
        return xf_id

    def xml(self) -> str:
        parts = [_XML_HEAD, f'<styleSheet xmlns="{_NS_MAIN}">']
        if self._formats:
            parts.append(f'<numFmts count="{len(self._formats)}">')
            for code, number in sorted(self._formats.items(), key=lambda item: item[1]):
                parts.append(f'<numFmt numFmtId="{number}" formatCode="{_attribute(code)}"/>')
            parts.append("</numFmts>")
        parts.append(f'<fonts count="{len(self._fonts)}">')
        for font in sorted(self._fonts, key=self._fonts.__getitem__):
            parts.append(
                "<font>"
                + ("<b/>" if font.bold else "")
                + f'<sz val="{_number_text(font.size)}"/>'
                + (f'<color rgb="{_argb(font.color)}"/>' if font.color else "")
                + f'<name val="{_attribute(DEFAULT_FONT)}"/><family val="2"/><charset val="129"/>'
                + "</font>"
            )
        parts.append("</fonts>")
        fills = sorted(self._fills, key=lambda key: self._fills[key])
        parts.append(f'<fills count="{len(fills) + 1}">')
        parts.append('<fill><patternFill patternType="none"/></fill>')
        parts.append('<fill><patternFill patternType="gray125"/></fill>')
        for color in fills:
            if color is None:
                continue
            parts.append(
                '<fill><patternFill patternType="solid">'
                f'<fgColor rgb="{_argb(color)}"/><bgColor indexed="64"/>'
                "</patternFill></fill>"
            )
        parts.append("</fills>")
        parts.append(f'<borders count="{len(self._borders)}">')
        for border in sorted(self._borders, key=self._borders.__getitem__):
            parts.append(
                "<border>"
                + _edge_xml("left", border.left)
                + _edge_xml("right", border.right)
                + _edge_xml("top", border.top)
                + _edge_xml("bottom", border.bottom)
                + "<diagonal/></border>"
            )
        parts.append("</borders>")
        parts.append(
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
            "</cellStyleXfs>"
        )
        parts.append(f'<cellXfs count="{len(self._xfs)}">')
        for xf in sorted(self._xfs, key=self._xfs.__getitem__):
            parts.append(_xf_xml(xf))
        parts.append("</cellXfs>")
        parts.append(
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
        )
        parts.append('<dxfs count="0"/>')
        parts.append(
            '<tableStyles count="0" defaultTableStyle="TableStyleMedium9" '
            'defaultPivotStyle="PivotStyleLight16"/>'
        )
        parts.append("</styleSheet>")
        return "".join(parts)


def _xf_xml(xf: _Xf) -> str:
    if xf == _Xf(0, 0, 0, 0, None, None, 0, False):
        return '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
    alignment = ""
    if xf.horizontal:
        alignment += f' horizontal="{xf.horizontal}"'
    if xf.vertical:
        alignment += f' vertical="{xf.vertical}"'
    if xf.wrap:
        alignment += ' wrapText="1"'
    if xf.indent:
        alignment += f' indent="{xf.indent}"'
    applied = (
        (' applyNumberFormat="1"' if xf.format_id else "")
        + (' applyFont="1"' if xf.font_id else "")
        + (' applyFill="1"' if xf.fill_id else "")
        + (' applyBorder="1"' if xf.border_id else "")
        + (' applyAlignment="1"' if alignment else "")
    )
    head = (
        f'<xf numFmtId="{xf.format_id}" fontId="{xf.font_id}" fillId="{xf.fill_id}" '
        f'borderId="{xf.border_id}" xfId="0"{applied}'
    )
    if not alignment:
        return head + "/>"
    return head + f"><alignment{alignment}/></xf>"


def _edge_xml(side: str, edge: Edge | None) -> str:
    if edge is None:
        return f"<{side}/>"
    return f'<{side} style="{edge.style}"><color rgb="{_argb(edge.color)}"/></{side}>'


def _argb(color: str) -> str:
    """`#RRGGBB` → `FFRRGGBB`. 다른 꼴(이름 · rgba)은 받지 않는다 — 알파는 부르는 쪽이 섞어 온다."""
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
        raise ValueError(f"색은 #RRGGBB 꼴입니다: {color!r}")
    return "FF" + color[1:].upper()


def _attribute(text: str) -> str:
    return escape(_clean(text), {'"': "&quot;"})


# ================================================================== 통 파트


def _content_types_xml(sheet_count: int, chart_count: int = 0, drawing_count: int = 0) -> str:
    overrides = [
        (
            "/docProps/app.xml",
            "application/vnd.openxmlformats-officedocument.extended-properties+xml",
        ),
        ("/docProps/core.xml", "application/vnd.openxmlformats-package.core-properties+xml"),
        (
            "/xl/styles.xml",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml",
        ),
        (
            "/xl/workbook.xml",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
        ),
    ]
    overrides += [
        (
            f"/xl/worksheets/sheet{number}.xml",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml",
        )
        for number in range(1, sheet_count + 1)
    ]
    overrides += [
        (
            f"/xl/charts/chart{number}.xml",
            "application/vnd.openxmlformats-officedocument.drawingml.chart+xml",
        )
        for number in range(1, chart_count + 1)
    ]
    overrides += [
        (
            f"/xl/drawings/drawing{number}.xml",
            "application/vnd.openxmlformats-officedocument.drawing+xml",
        )
        for number in range(1, drawing_count + 1)
    ]
    overrides.append(
        (
            "/xl/sharedStrings.xml",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml",
        )
    )
    return (
        _XML_HEAD
        + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        + '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        + '<Default Extension="xml" ContentType="application/xml"/>'
        + "".join(f'<Override PartName="{name}" ContentType="{kind}"/>' for name, kind in overrides)
        + "</Types>"
    )


def _root_rels_xml() -> str:
    return (
        _XML_HEAD
        + f'<Relationships xmlns="{_NS_PACKAGE_REL}">'
        + f'<Relationship Id="rId1" Type="{_NS_REL}/officeDocument" Target="xl/workbook.xml"/>'
        + '<Relationship Id="rId2" '
        'Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/'
        'core-properties" Target="docProps/core.xml"/>'
        + f'<Relationship Id="rId3" Type="{_NS_REL}/extended-properties" '
        'Target="docProps/app.xml"/>' + "</Relationships>"
    )


def _workbook_rels_xml(sheet_count: int) -> str:
    items = [
        f'<Relationship Id="rId{number}" Type="{_NS_REL}/worksheet" '
        f'Target="worksheets/sheet{number}.xml"/>'
        for number in range(1, sheet_count + 1)
    ]
    items.append(
        f'<Relationship Id="rId{sheet_count + 1}" Type="{_NS_REL}/styles" Target="styles.xml"/>'
    )
    items.append(
        f'<Relationship Id="rId{sheet_count + 2}" Type="{_NS_REL}/sharedStrings" '
        'Target="sharedStrings.xml"/>'
    )
    return (
        _XML_HEAD
        + f'<Relationships xmlns="{_NS_PACKAGE_REL}">'
        + "".join(items)
        + "</Relationships>"
    )


def _workbook_xml(names: Sequence[str]) -> str:
    sheets = "".join(
        f'<sheet name="{_attribute(name)}" sheetId="{number}" r:id="rId{number}"/>'
        for number, name in enumerate(names, start=1)
    )
    return (
        _XML_HEAD
        + f'<workbook xmlns="{_NS_MAIN}" xmlns:r="{_NS_REL}">'
        + '<fileVersion appName="xl" lastEdited="4" lowestEdited="4" rupBuild="4505"/>'
        + "<workbookPr/>"
        + '<bookViews><workbookView xWindow="240" yWindow="15" windowWidth="16095" '
        'windowHeight="9660"/></bookViews>'
        + f"<sheets>{sheets}</sheets>"
        + '<calcPr calcId="124519"/>'
        + "</workbook>"
    )


def _core_xml(moment: datetime) -> str:
    stamp = moment.strftime("%Y-%m-%dT%H:%M:%SZ")
    return (
        _XML_HEAD
        + '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/'
        'core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:dcterms="http://purl.org/dc/terms/" xmlns:dcmitype="http://purl.org/dc/dcmitype/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        + "<dc:creator></dc:creator><cp:lastModifiedBy></cp:lastModifiedBy>"
        + f'<dcterms:created xsi:type="dcterms:W3CDTF">{stamp}</dcterms:created>'
        + f'<dcterms:modified xsi:type="dcterms:W3CDTF">{stamp}</dcterms:modified>'
        + "</cp:coreProperties>"
    )


def _app_xml(names: Sequence[str]) -> str:
    titles = "".join(f"<vt:lpstr>{escape(_clean(name))}</vt:lpstr>" for name in names)
    return (
        _XML_HEAD + '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/'
        'extended-properties" xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/'
        'docPropsVTypes">'
        + "<Application>Microsoft Excel</Application><DocSecurity>0</DocSecurity>"
        + "<ScaleCrop>false</ScaleCrop>"
        + '<HeadingPairs><vt:vector size="2" baseType="variant">'
        + "<vt:variant><vt:lpstr>Worksheets</vt:lpstr></vt:variant>"
        + f"<vt:variant><vt:i4>{len(names)}</vt:i4></vt:variant></vt:vector></HeadingPairs>"
        + f'<TitlesOfParts><vt:vector size="{len(names)}" baseType="lpstr">{titles}'
        + "</vt:vector></TitlesOfParts>"
        + "<LinksUpToDate>false</LinksUpToDate><SharedDoc>false</SharedDoc>"
        + "<HyperlinksChanged>false</HyperlinksChanged><AppVersion>12.0000</AppVersion>"
        + "</Properties>"
    )


# ================================================================== 차트


def _chart_parts(sheets: Sequence[Sheet]) -> list[tuple[str, str]]:
    """차트를 얹은 시트마다 시트 관계 · 드로잉 · 드로잉 관계, 차트마다 차트 파트.

    드로잉 번호는 차트를 얹은 시트끼리 1부터, 차트 번호는 통 전체에서 시트 차례 · 시트 안 차례로
    1부터다(xlsxwriter 와 같은 매김).
    """
    parts: list[tuple[str, str]] = []
    drawing_number = 0
    chart_number = 0
    for sheet_number, sheet in enumerate(sheets, start=1):
        if not sheet.charts:
            continue
        drawing_number += 1
        first_chart = chart_number + 1
        chart_number += len(sheet.charts)
        numbers = range(first_chart, chart_number + 1)
        parts.append(
            (
                f"xl/worksheets/_rels/sheet{sheet_number}.xml.rels",
                _relationships_xml(
                    [("rId1", "drawing", f"../drawings/drawing{drawing_number}.xml")]
                ),
            )
        )
        parts.append((f"xl/drawings/drawing{drawing_number}.xml", _drawing_xml(sheet.charts)))
        parts.append(
            (
                f"xl/drawings/_rels/drawing{drawing_number}.xml.rels",
                _relationships_xml(
                    [
                        (f"rId{position}", "chart", f"../charts/chart{number}.xml")
                        for position, number in enumerate(numbers, start=1)
                    ]
                ),
            )
        )
        parts += [
            (f"xl/charts/chart{number}.xml", _chart_xml(chart, sheet, number))
            for number, chart in zip(numbers, sheet.charts, strict=True)
        ]
    return parts


def _relationships_xml(items: Sequence[tuple[str, str, str]]) -> str:
    """(Id, 관계 종류, 대상) → 관계 파일."""
    body = "".join(
        f'<Relationship Id="{rid}" Type="{_NS_REL}/{kind}" Target="{target}"/>'
        for rid, kind, target in items
    )
    return _XML_HEAD + f'<Relationships xmlns="{_NS_PACKAGE_REL}">' + body + "</Relationships>"


def _drawing_xml(charts: Sequence[Chart]) -> str:
    """시트 드로잉 — 차트마다 두 칸 닻(`twoCellAnchor`). 끝 칸 다음 칸의 왼쪽 위까지 덮어 끝 칸을
    넣는다. 그림 틀 id 는 드로잉 안 차례 + 1, 이름은 「Chart n」 이다."""
    anchors = []
    for position, chart in enumerate(charts, start=1):
        (top, left), (bottom, right) = chart.top_left, chart.bottom_right
        anchors.append(
            "<xdr:twoCellAnchor>"
            + _anchor_point("from", top, left)
            + _anchor_point("to", bottom + 1, right + 1)
            + '<xdr:graphicFrame macro="">'
            + "<xdr:nvGraphicFramePr>"
            + f'<xdr:cNvPr id="{position + 1}" name="Chart {position}"/>'
            + "<xdr:cNvGraphicFramePr/></xdr:nvGraphicFramePr>"
            + '<xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm>'
            + f'<a:graphic><a:graphicData uri="{_NS_CHART}">'
            + f'<c:chart xmlns:c="{_NS_CHART}" xmlns:r="{_NS_REL}" r:id="rId{position}"/>'
            + "</a:graphicData></a:graphic></xdr:graphicFrame><xdr:clientData/>"
            + "</xdr:twoCellAnchor>"
        )
    return (
        _XML_HEAD
        + f'<xdr:wsDr xmlns:xdr="{_NS_SHEET_DRAWING}" xmlns:a="{_NS_DRAWING}">'
        + "".join(anchors)
        + "</xdr:wsDr>"
    )


def _anchor_point(tag: str, row: int, column: int) -> str:
    return (
        f"<xdr:{tag}><xdr:col>{column}</xdr:col><xdr:colOff>0</xdr:colOff>"
        f"<xdr:row>{row}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:{tag}>"
    )


def _chart_xml(chart: Chart, sheet: Sheet, number: int) -> str:
    """차트 파트 하나 — xlsxwriter 3.2.0 이 같은 차트에 쓰는 원소 차례 그대로다.

    축 id 짝은 xlsxwriter 매김(`5001 + 차트 번호 - 1` 네 자리 + `0001` · `0002`)이고 막대+선은 두
    묶음이 같은 짝을 나눈다(세로축 하나). 제목이 없으면 `autoTitleDeleted` 로 Excel 의 자동 제목을
    끈다.
    """
    prefix = f"{5000 + number:04d}"
    axis_ids = (f"{prefix}0001", f"{prefix}0002")
    categories = _range_values(sheet, chart.categories)
    numeric_categories = _numeric_data(categories)
    colors = [
        item.color or chart.colors[index % len(chart.colors)]
        for index, item in enumerate(chart.series)
    ]
    if chart.kind == "line":
        groups = [("line", "standard", list(range(len(chart.series))))]
    elif chart.kind == "percent_column":
        groups = [("bar", "percentStacked", list(range(len(chart.series))))]
    else:
        groups = [
            ("bar", "clustered", [i for i, item in enumerate(chart.series) if not item.line]),
            ("line", "standard", [i for i, item in enumerate(chart.series) if item.line]),
        ]
    plot = ["<c:plotArea><c:layout/>"]
    written = 0
    for shape, grouping, members in groups:
        series_xml = []
        for index in members:
            series_xml.append(
                _series_xml(
                    chart.series[index],
                    written,
                    shape,
                    colors[index],
                    sheet,
                    chart.categories,
                    categories,
                    numeric_categories,
                )
            )
            written += 1
        axes = f'<c:axId val="{axis_ids[0]}"/><c:axId val="{axis_ids[1]}"/>'
        if shape == "line":
            plot.append(
                f'<c:lineChart><c:grouping val="{grouping}"/>'
                + "".join(series_xml)
                + f'<c:marker val="1"/>{axes}</c:lineChart>'
            )
        else:
            overlap = '<c:overlap val="100"/>' if grouping == "percentStacked" else ""
            plot.append(
                f'<c:barChart><c:barDir val="col"/><c:grouping val="{grouping}"/>'
                + "".join(series_xml)
                + f"{overlap}{axes}</c:barChart>"
            )
    plot.append(_category_axis_xml(axis_ids, chart.x_title, numeric=numeric_categories))
    default_format = "0%" if chart.kind == "percent_column" else "General"
    plot.append(
        _value_axis_xml(
            axis_ids,
            chart.y_title,
            chart.number_format,
            default_format,
            rotated=chart.kind == "line",
        )
    )
    plot.append("</c:plotArea>")
    title = (
        _title_xml(chart.title, rotated=False) if chart.title else '<c:autoTitleDeleted val="1"/>'
    )
    legend = (
        f'<c:legend><c:legendPos val="{_LEGEND_POSITIONS[chart.legend]}"/><c:layout/></c:legend>'
        if chart.legend
        else ""
    )
    return (
        _XML_HEAD
        + f'<c:chartSpace xmlns:c="{_NS_CHART}" xmlns:a="{_NS_DRAWING}" xmlns:r="{_NS_REL}">'
        + '<c:lang val="en-US"/>'
        + "<c:chart>"
        + title
        + "".join(plot)
        + legend
        + '<c:plotVisOnly val="1"/>'
        + "</c:chart>"
        + "<c:printSettings><c:headerFooter/>"
        + '<c:pageMargins b="0.75" l="0.7" r="0.7" t="0.75" header="0.3" footer="0.3"/>'
        + "<c:pageSetup/></c:printSettings>"
        + "</c:chartSpace>"
    )


def _series_xml(
    series: ChartSeries,
    index: int,
    shape: str,
    color: str,
    sheet: Sheet,
    categories_range: CellRange,
    categories: Sequence[CellValue],
    numeric_categories: bool,
) -> str:
    """계열 하나 — idx · order · 이름 · 선/칠 · (선이면) 점 표지(`markers` — 없으면 표지 없음) ·
    항목 · 값."""
    parts = [f'<c:ser><c:idx val="{index}"/><c:order val="{index}"/>']
    if isinstance(series.name, tuple):
        row, column = series.name
        parts.append(
            "<c:tx><c:strRef>"
            + f"<c:f>{escape(_formula(sheet.name, row, column))}</c:f>"
            + _str_cache([_cell_value(sheet, row, column)])
            + "</c:strRef></c:tx>"
        )
    elif series.name is not None:
        parts.append(f"<c:tx><c:v>{escape(_clean(series.name))}</c:v></c:tx>")
    fill = f'<a:solidFill><a:srgbClr val="{_argb(color)[2:]}"/></a:solidFill>'
    if shape == "line":
        dash = '<a:prstDash val="dash"/>' if series.dashed else ""
        parts.append(f'<c:spPr><a:ln w="{_LINE_WIDTH_EMU}">{fill}{dash}</a:ln></c:spPr>')
        if series.markers:
            parts.append(
                f'<c:marker><c:symbol val="circle"/><c:size val="{_MARKER_SIZE}"/>'
                + f'<c:spPr>{fill}<a:ln w="{_MARKER_EDGE_EMU}">{fill}</a:ln></c:spPr></c:marker>'
            )
        else:
            parts.append('<c:marker><c:symbol val="none"/></c:marker>')
    else:
        parts.append(f"<c:spPr>{fill}</c:spPr>")
    categories_formula = escape(_range_formula(sheet.name, categories_range))
    if numeric_categories:
        parts.append(
            f"<c:cat><c:numRef><c:f>{categories_formula}</c:f>"
            + _num_cache(categories)
            + "</c:numRef></c:cat>"
        )
    else:
        parts.append(
            f"<c:cat><c:strRef><c:f>{categories_formula}</c:f>"
            + _str_cache(categories)
            + "</c:strRef></c:cat>"
        )
    parts.append(
        f"<c:val><c:numRef><c:f>{escape(_range_formula(sheet.name, series.values))}</c:f>"
        + _num_cache(_range_values(sheet, series.values))
        + "</c:numRef></c:val>"
    )
    parts.append("</c:ser>")
    return "".join(parts)


def _category_axis_xml(axis_ids: tuple[str, str], title: str | None, *, numeric: bool) -> str:
    """가로(항목) 축 — 숫자 꼴은 항목이 숫자 칸일 때만(xlsxwriter 와 같다)."""
    return (
        f'<c:catAx><c:axId val="{axis_ids[0]}"/>'
        + '<c:scaling><c:orientation val="minMax"/></c:scaling><c:axPos val="b"/>'
        + (_title_xml(title, rotated=False) if title else "")
        + ('<c:numFmt formatCode="General" sourceLinked="1"/>' if numeric else "")
        + f'<c:tickLblPos val="nextTo"/><c:crossAx val="{axis_ids[1]}"/>'
        + '<c:crosses val="autoZero"/><c:auto val="1"/><c:lblAlgn val="ctr"/>'
        + '<c:lblOffset val="100"/></c:catAx>'
    )


def _value_axis_xml(
    axis_ids: tuple[str, str],
    title: str | None,
    number_format: str | None,
    default: str,
    *,
    rotated: bool,
) -> str:
    """세로(값) 축 하나 — 주 눈금선, 숫자 꼴은 늘 적는다(기본 꼴이면 칸 꼴을 따른다).

    축 제목 돌림은 xlsxwriter 와 같다 — 꺾은선은 -90° 를 적고, 세로 막대(막대+선 · 100% 누적)는
    돌림을 비워 Excel 기본(세로축 제목은 돌린 글)에 맡긴다."""
    code = number_format or default
    linked = "1" if code == default else "0"
    return (
        f'<c:valAx><c:axId val="{axis_ids[1]}"/>'
        + '<c:scaling><c:orientation val="minMax"/></c:scaling><c:axPos val="l"/>'
        + "<c:majorGridlines/>"
        + (_title_xml(title, rotated=rotated) if title else "")
        + f'<c:numFmt formatCode="{_attribute(code)}" sourceLinked="{linked}"/>'
        + f'<c:tickLblPos val="nextTo"/><c:crossAx val="{axis_ids[0]}"/>'
        + '<c:crosses val="autoZero"/><c:crossBetween val="between"/></c:valAx>'
    )


def _title_xml(text: str, *, rotated: bool) -> str:
    """차트 · 축 제목(서식 있는 글). `rotated` 면 -90° 돌린다."""
    body = '<a:bodyPr rot="-5400000" vert="horz"/>' if rotated else "<a:bodyPr/>"
    return (
        f"<c:title><c:tx><c:rich>{body}<a:lstStyle/>"
        + '<a:p><a:pPr><a:defRPr/></a:pPr><a:r><a:rPr lang="en-US"/>'
        + f"<a:t>{escape(_clean(text))}</a:t></a:r></a:p>"
        + "</c:rich></c:tx><c:layout/></c:title>"
    )


def _formula(sheet_name: str, row: int, column: int) -> str:
    """칸 하나의 절대 참조 — 시트 이름은 늘 작은따옴표로 싸고 안의 작은따옴표는 겹친다."""
    return f"{_quoted(sheet_name)}!${column_letter(column)}${row + 1}"


def _range_formula(sheet_name: str, cells: CellRange) -> str:
    (top, left), (bottom, right) = cells.first, cells.last
    return (
        f"{_quoted(sheet_name)}!${column_letter(left)}${top + 1}"
        f":${column_letter(right)}${bottom + 1}"
    )


def _quoted(sheet_name: str) -> str:
    return "'" + _clean(sheet_name).replace("'", "''") + "'"


def _cell_value(sheet: Sheet, row: int, column: int) -> CellValue:
    cells = sheet.rows[row] if row < len(sheet.rows) else ()
    cell = cells[column] if column < len(cells) else None
    return cell.value if cell is not None else None


def _range_values(sheet: Sheet, cells: CellRange) -> list[CellValue]:
    return [_cell_value(sheet, row, column) for row, column in cells.cells()]


def _finite_number(value: CellValue) -> float | int | None:
    """칸에 숫자 셀로 적히는 값(참거짓 · NaN · 무한 밖의 수)이면 그 수."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        return None
    if isinstance(value, numbers.Integral):
        return int(value)
    number = float(value)
    return number if math.isfinite(number) else None


def _is_blank(value: CellValue) -> bool:
    """칸에 값이 적히지 않는 값 — None · NaN · 무한 · 걷고 나면 빈 글자."""
    if value is None:
        return True
    if isinstance(value, bool):
        return False
    if isinstance(value, numbers.Real):
        return not math.isfinite(float(value))
    return not _clean(str(value))


def _numeric_data(values: Sequence[CellValue]) -> bool:
    """항목이 숫자 칸뿐이면 참(빈 칸은 건너뛴다) — 캐시 꼴은 칸의 실제 꼴을 따른다."""
    return all(_is_blank(value) or _finite_number(value) is not None for value in values)


def _num_cache(values: Sequence[CellValue]) -> str:
    """숫자 캐시 — 점 수는 범위 칸 수, 빈 칸은 점을 빼고 글자 칸은 0(Excel 이 그리는 값)이다."""
    points = []
    for index, value in enumerate(values):
        if _is_blank(value):
            continue
        number = _finite_number(value)
        points.append(
            f'<c:pt idx="{index}"><c:v>{_number_text(number if number is not None else 0)}</c:v>'
            "</c:pt>"
        )
    return (
        "<c:numCache><c:formatCode>General</c:formatCode>"
        + f'<c:ptCount val="{len(values)}"/>'
        + "".join(points)
        + "</c:numCache>"
    )


def _str_cache(values: Sequence[CellValue]) -> str:
    """글자 캐시 — 점 수는 범위 칸 수, 빈 칸은 점을 뺀다. 숫자 칸은 숫자 글자로 적는다."""
    points = []
    for index, value in enumerate(values):
        if _is_blank(value):
            continue
        number = _finite_number(value)
        if number is not None:
            text = _number_text(number)
        elif isinstance(value, bool):
            text = "TRUE" if value else "FALSE"
        else:
            text = _clean(str(value))
        points.append(f'<c:pt idx="{index}"><c:v>{escape(text)}</c:v></c:pt>')
    return f'<c:strCache><c:ptCount val="{len(values)}"/>' + "".join(points) + "</c:strCache>"
