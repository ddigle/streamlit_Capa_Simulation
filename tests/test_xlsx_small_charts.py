# Purpose: xlsx 작성기의 엑셀 차트가 복구 창 없는 꼴이고 차트 없는 통은 바이트가 그대로인지 본다.

"""`capa_simulation.io.xlsx_small` 의 차트 — 표준 라이브러리만으로 읽어 본다.

차트가 없는 통은 차트를 넣기 전과 바이트가 같아야 한다 — 지금 쓰는 통을 닮은 대표 둘(월 표 한 장 ·
상세 두 장)과 지금 쓰는 통 둘(부품 시험의 합성 재료로 지은 월 표 · 공정 Capa 상세)의 해시를
못박는다. 파트 바이트 해시는 OS 와 무관하고, zip 통 해시는 `zipfile.ZipInfo`
의 만든 OS 칸(Windows 0 · 그 밖 3)에 따라 갈려 OS 마다 따로 둔다.

차트를 얹은 통은 Excel 이 「복구」 창을 띄우는 자리를 그물로 둔다 — 파트 · 관계 ·
`[Content_Types].xml` 의 짝, worksheet 안 `<drawing>` 자리(`pageMargins` · `ignoredErrors` 뒤),
차트 원소 차례(ECMA-376 CT_ChartSpace · CT_PlotArea · 계열 · 축)와 필수 자식, 축 id 짝, 캐시 점
수 = 범위 칸 수, 시트 이름 따옴표 · 이스케이프. 실제 Excel 로 여는 확인은 저장소 밖 견본으로 한다.
"""

from __future__ import annotations

import dataclasses
import hashlib
import io
import math
import sys
import zipfile
from collections.abc import Callable
from datetime import datetime
from xml.etree import ElementTree

import pandas as pd
import pytest
import test_monthly_table_workbook as monthly_case
import test_process_capa_workbook as process_case
from test_xlsx_small import WORKSHEET_ORDER
from xlsx_read import CHART_NS, NS, read_charts, read_workbook, resolve_part

from capa_simulation.components.monthly_table_workbook import monthly_table_workbook
from capa_simulation.components.process_capa_workbook import process_capa_workbook
from capa_simulation.design import theme, tokens
from capa_simulation.io.xlsx_small import (
    CellRange,
    Chart,
    ChartSeries,
    Edge,
    Sheet,
    Style,
    XlsxCell,
    workbook_bytes,
)

CREATED = datetime(2026, 11, 29, 9, 30, 0)
HEADER = "#E4E7EB"
TEXT = "#18181B"
MUTED = "#646973"
STRIPE = "#F1F3F6"


def _monthly_like() -> bytes:
    """산출 결과 월 표 시트를 닮은 한 장 — 제목 · 머리 값 줄 · 빈 줄 · 머리(글자 달 「26.11」) ·
    분류 줄무늬 · 숫자 꼴 · 테두리 · 고정 · 열 너비."""
    title = Style(bold=True, size=12.0, color=TEXT)
    name = Style(color=MUTED, size=9.0)
    value = Style(color=TEXT, size=9.0)
    thin = Edge("thin", "#DDE0E5")
    thick = Edge("medium", "#A3A9B2")
    head = Style(bold=True, color=TEXT, fill=HEADER, horizontal="center", bottom=thick, right=thin)
    label = Style(color=TEXT, fill=STRIPE, right=thin)
    number = Style(number_format="#,##0.00", horizontal="right", right=thin)
    percent = Style(number_format="0.00%", horizontal="right", right=thin, fill="#FAFAFB")
    rows: list[list[XlsxCell | None]] = [
        [XlsxCell("DEMO 공정별 대당 Capa", title)],
        [XlsxCell("시나리오", name), XlsxCell("DEMO · r1", value)],
        [XlsxCell("조회기간", name), XlsxCell("26.11–27.01", value)],
        [],
        [
            XlsxCell("공정", head),
            XlsxCell("제품", head),
            XlsxCell("26.11", head),
            XlsxCell("26.12", head),
            XlsxCell("27.01", head),
        ],
        [
            XlsxCell("DEMO-A", label),
            XlsxCell("P1", label),
            XlsxCell(2.5, number),
            XlsxCell(1500.0, number),
            None,
        ],
        [
            XlsxCell(None, label),
            XlsxCell("P2", label),
            XlsxCell(None, number),
            XlsxCell(3.333, number),
            XlsxCell(1.0, number),
        ],
        [
            XlsxCell("DEMO-B", label),
            XlsxCell("P1", label),
            XlsxCell(0.875, percent),
            XlsxCell(1.25, percent),
            XlsxCell(12, number),
        ],
    ]
    sheet = Sheet(
        name="대당 Capa",
        rows=rows,
        widths={0: 14.5, 1: 10.0, 2: 13.0, 3: 13.0, 4: 13.0},
        freeze=(5, 2),
    )
    return workbook_bytes([sheet], created=CREATED)


def _detail_like() -> bytes:
    """공정 Capa 상세 두 장을 닮은 통 — 줄 높이 · 줄바꿈 · 들여쓰기 · NaN · 무한 · 부호 꼴 · 굵은
    선 · 제어 문자 · 앞뒤 빈칸 · 정수 · 참거짓, 둘째 장은 위 줄만 고정."""
    signed = '+#,##0.0;"−"#,##0.0;#,##0.0'
    rows: list[list[XlsxCell | None]] = [
        [XlsxCell("구분", Style(bold=True, fill=HEADER)), XlsxCell("26.11"), XlsxCell("26.12")],
        [
            XlsxCell("확보율", Style(indent=1)),
            XlsxCell(1.26, Style(number_format="#,##0%", fill="#F43F5E", bold=True)),
            XlsxCell(-2.5, Style(number_format=signed, bottom=Edge("thick", "#F43F5E"))),
        ],
        [
            XlsxCell(" 앞뒤 빈칸 ", Style(wrap=True, vertical="top")),
            XlsxCell(math.nan),
            XlsxCell(math.inf, Style(bold=True)),
        ],
        [XlsxCell("제어\x01문자"), XlsxCell(7), XlsxCell(True)],
        [XlsxCell("→ 25.7", Style(horizontal="left", color="#0F766E")), None, XlsxCell("2026")],
    ]
    first = Sheet(
        name="상세 Capa",
        rows=rows,
        widths={0: 34.0, 1: 13.0},
        heights={2: 30.0, 4: 18.0},
        freeze=(1, 1),
    )
    second = Sheet(
        name="단축 일정",
        rows=[[XlsxCell("호기"), XlsxCell("단축일")], [XlsxCell("U-1"), XlsxCell(3)]],
        freeze=(1, 0),
    )
    return workbook_bytes([first, second], created=CREATED)


def _parts_sha256(data: bytes) -> str:
    """zip 안 파트(이름 · 풀린 바이트)를 차례대로 이은 해시 — 만든 OS 칸 · 압축과 무관하다."""
    digest = hashlib.sha256()
    archive = zipfile.ZipFile(io.BytesIO(data))
    for name in archive.namelist():
        digest.update(name.encode("utf-8") + b"\0" + archive.read(name) + b"\0")
    return digest.hexdigest()


# 차트 없는 통에 작성기가 내는 값 — 차트 기능이 이 바이트를 바꾸면 안 된다.
PINNED_PARTS = {
    "monthly": "f8acbffd468feb898c389b189796060f2869d978bbbeb0d83b23762e76b1f7dc",
    "detail": "6cfa3a54282f6f39ea86cc2eb601a24f447dd3dcb000af2a91ab3bf0c1443051",
}
PINNED_ZIP = {
    ("monthly", "linux"): "10f46470f0e647a81f1d28245ced6e346af381b4ca7602fe0f1a751b16b0d231",
    ("monthly", "win32"): "4e6002500e904968ae42e20b58d33bb1848b2babc41c73d31f7359221ce422d0",
    ("detail", "linux"): "8021320a55c2810ea566a6b632c8aecb45abe057ba43046c805b58ce9b5658ab",
    ("detail", "win32"): "9f9c9889b9465d1c88eaef1b02947739ba984d5e4c9ac3a8da58643ad80fc982",
}
BUILDERS = {"monthly": _monthly_like, "detail": _detail_like}


@pytest.mark.parametrize("book", sorted(BUILDERS))
def test_a_workbook_without_charts_keeps_its_part_bytes(book: str) -> None:
    assert _parts_sha256(BUILDERS[book]()) == PINNED_PARTS[book]


@pytest.mark.parametrize("platform", ["linux", "win32"])
@pytest.mark.parametrize("book", sorted(BUILDERS))
def test_a_workbook_without_charts_keeps_its_zip_bytes(
    monkeypatch: pytest.MonkeyPatch, book: str, platform: str
) -> None:
    """`zipfile.ZipInfo` 는 만든 OS 칸 기본값을 `sys.platform` 으로 고른다 — 두 OS 값을 다 본다."""
    monkeypatch.setattr(sys, "platform", platform)
    data = BUILDERS[book]()
    assert hashlib.sha256(data).hexdigest() == PINNED_ZIP[(book, platform)]


def _units() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "목표 확보율(%)": pd.array([110, None], dtype="Int64"),
            "호기": ["EQ-21", "추가1"],
            "단축일수": pd.array([17, pd.NA], dtype="Int64"),
            "늘어난 환산대수": [0.1666666, float("nan")],
            "대상 월": ["2027-01", ""],
        }
    )


def _monthly_table() -> bytes:
    return monthly_table_workbook(monthly_case._request(2))


def _process_capa_with_units() -> bytes:
    return process_capa_workbook(process_case._request(units_export=_units()))


# 지금 쓰는 통(산출 결과 월 표 · 공정 Capa 상세 + 단축 일정)을 그 부품 시험의 합성 재료로 지은 파트
# 해시. 부품 · 토큰 · 재료에도 묶여 있다 — 실패 글이 다시 잴 때와 판 올림 거리를 가른다.
IN_USE: dict[str, tuple[Callable[[], bytes], str]] = {
    "monthly_table": (
        _monthly_table,
        "c6aa2e88791fffa66d711b6dcb53c88405a9f37645b4a0b0d375f161a0bf32cf",
    ),
    "process_capa_with_units": (
        _process_capa_with_units,
        "3bd005e7b9814512a5a7263c6aa21e82e81d76c8533db9dfaef4180f1f6a94f6",
    ),
}


@pytest.mark.parametrize("book", sorted(IN_USE))
def test_the_workbooks_in_use_keep_their_part_bytes(
    monkeypatch: pytest.MonkeyPatch, book: str
) -> None:
    monkeypatch.setattr(theme._LOCAL, "mode", "light", raising=False)
    build, pinned = IN_USE[book]
    assert _parts_sha256(build()) == pinned, (
        "부품 · 토큰 · 부품 시험 재료를 바꿨으면 이 해시를 다시 잰다. `xlsx_small` 만 바꿨는데 "
        "달라졌으면 차트 없는 통의 바이트가 바뀐 것이다(위 대표 통 해시도 함께 빨개진다 — 세션 통 "
        "판 올림 거리)."
    )


# ================================================================== 차트를 얹은 통

NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CHART_TYPE = "application/vnd.openxmlformats-officedocument.drawingml.chart+xml"
DRAWING_TYPE = "application/vnd.openxmlformats-officedocument.drawing+xml"
QUOTED = "DEMO's & 표 %"
TEXT_NAME = 'DEMO <값> & "합"'
# 부르는 쪽이 넘기는 팔레트 — 밝은 테마 제품 비중 색 여섯과 「기타」 회색(작성기는 토큰을 모른다).
PALETTE = (
    *tokens.palette_value("light", "PRODUCT_SHARE_COLORS"),
    tokens.palette_value("light", "PRODUCT_SHARE_OTHER"),
)


def _row(*values: str | float | None) -> list[XlsxCell | None]:
    return [None if value is None else XlsxCell(value) for value in values]


def _line_sheet() -> Sheet:
    """주차 머리가 글자 달(「26.11」 — `ignoredErrors`)이고 꺾은선 + 목표 점선 차트 하나."""
    rows = [
        _row("주차", "26.11", "26.12", "27.01", "27.02"),
        _row("필요 단축일", 12, math.nan, 7.5, 3),
        _row("목표", 4, 4, 4, 4),
    ]
    chart = Chart(
        kind="line",
        categories=CellRange((0, 1), (0, 4)),
        series=(
            ChartSeries(CellRange((1, 1), (1, 4)), name=(1, 0)),
            ChartSeries(CellRange((2, 1), (2, 4)), name=(2, 0), color="#646973", dashed=True),
        ),
        top_left=(4, 0),
        bottom_right=(18, 7),
        title="DEMO 단축 필요일수",
        x_title="주차",
        y_title="일",
        number_format="0.0",
        colors=PALETTE,
    )
    return Sheet(name="선", rows=rows, charts=(chart,))


def _bar_sheet() -> Sheet:
    """달마다 막대+선(같은 세로축)과 100% 누적 — 한 시트에 차트 둘. Density 에 글자 칸 「—」,
    항목 칸 · 이름 칸 · 제목 · 축 제목에 XML 이 이스케이프해야 할 「&」 · 「<」."""
    rows = [
        _row("달", "1월", "2월 <A&B>", "3월"),
        _row("B/N Capa", 120, 135, 128),
        _row("Density", 100, "—", 110),
        _row("DEMO_P1", 3, 2, 1),
        _row("DEMO_P2", 1, 2, 3),
        _row("DEMO_P3 & <기타>", 1, 1, 1),
    ]
    months = CellRange((0, 1), (0, 3))
    combo = Chart(
        kind="column_line",
        categories=months,
        series=(
            ChartSeries(CellRange((1, 1), (1, 3)), name=(1, 0)),
            ChartSeries(CellRange((2, 1), (2, 3)), name=(2, 0), line=True),
        ),
        top_left=(7, 0),
        bottom_right=(21, 7),
        title="DEMO B/N Capa & <Density>",
        y_title="매/월 <&>",
        legend="right",
        colors=PALETTE,
    )
    shares = Chart(
        kind="percent_column",
        categories=months,
        series=tuple(
            ChartSeries(CellRange((row, 1), (row, 3)), name=(row, 0)) for row in (3, 4, 5)
        ),
        top_left=(7, 9),
        bottom_right=(21, 16),
        legend=None,
        colors=PALETTE,
    )
    return Sheet(name="막대+선", rows=rows, charts=(combo, shares))


def _quoted_sheet() -> Sheet:
    """세로 범위 · 숫자 항목(202611 꼴) · 글 이름(「&」 · 「<」 · 큰따옴표) · 제목 없음 — 시트
    이름에 작은따옴표 · & · % · 한글."""
    rows = [_row("월", "값"), _row(202611, 1.5), _row(202612, 2.25), _row(202701, None)]
    chart = Chart(
        kind="line",
        categories=CellRange((1, 0), (3, 0)),
        series=(ChartSeries(CellRange((1, 1), (3, 1)), name=TEXT_NAME),),
        top_left=(0, 3),
        bottom_right=(12, 9),
        colors=PALETTE,
    )
    return Sheet(name=QUOTED, rows=rows, charts=(chart,))


def _table_sheet() -> Sheet:
    return Sheet(name="표만", rows=[_row("호기", "단축일"), _row("U-1", 3)], freeze=(1, 0))


def _charted_sheets() -> list[Sheet]:
    """시트 넷 가운데 셋에 차트 — 둘째 시트(「표만」)는 차트가 없다."""
    return [_line_sheet(), _table_sheet(), _bar_sheet(), _quoted_sheet()]


def _charted() -> bytes:
    return workbook_bytes(_charted_sheets())


def _parts(data: bytes) -> dict[str, ElementTree.Element]:
    archive = zipfile.ZipFile(io.BytesIO(data))
    return {name: ElementTree.fromstring(archive.read(name)) for name in archive.namelist()}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def test_the_chart_parts_relationships_and_content_types_pair_up() -> None:
    parts = _parts(_charted())
    charted = {
        "xl/worksheets/_rels/sheet1.xml.rels",
        "xl/worksheets/_rels/sheet3.xml.rels",
        "xl/worksheets/_rels/sheet4.xml.rels",
        "xl/drawings/drawing1.xml",
        "xl/drawings/drawing2.xml",
        "xl/drawings/drawing3.xml",
        "xl/drawings/_rels/drawing1.xml.rels",
        "xl/drawings/_rels/drawing2.xml.rels",
        "xl/drawings/_rels/drawing3.xml.rels",
        "xl/charts/chart1.xml",
        "xl/charts/chart2.xml",
        "xl/charts/chart3.xml",
        "xl/charts/chart4.xml",
    }
    plain = {
        "[Content_Types].xml",
        "_rels/.rels",
        "docProps/app.xml",
        "docProps/core.xml",
        "xl/workbook.xml",
        "xl/_rels/workbook.xml.rels",
        "xl/styles.xml",
        "xl/sharedStrings.xml",
        *(f"xl/worksheets/sheet{number}.xml" for number in range(1, 5)),
    }
    assert set(parts) == plain | charted
    kinds = {
        item.get("PartName", "").lstrip("/"): item.get("ContentType", "")
        for item in parts["[Content_Types].xml"]
        if _local(item.tag) == "Override"
    }
    assert set(kinds) == {name for name in parts if not name.endswith(".rels")} - {
        "[Content_Types].xml"
    }
    for number in range(1, 5):
        assert kinds[f"xl/charts/chart{number}.xml"] == CHART_TYPE
    for number in range(1, 4):
        assert kinds[f"xl/drawings/drawing{number}.xml"] == DRAWING_TYPE
    # 통 관계는 그대로(시트 · 서식 · 글자 표) — 드로잉은 시트 관계에만 든다.
    assert {item.get("Target") for item in parts["xl/_rels/workbook.xml.rels"]} == {
        *(f"worksheets/sheet{number}.xml" for number in range(1, 5)),
        "styles.xml",
        "sharedStrings.xml",
    }
    # 시트 3 → 드로잉 2 → 차트 2 · 3 처럼 차트를 얹은 시트끼리 · 통 전체로 번호를 매긴다.
    expected = {
        "xl/worksheets/_rels/sheet1.xml.rels": ["xl/drawings/drawing1.xml"],
        "xl/worksheets/_rels/sheet3.xml.rels": ["xl/drawings/drawing2.xml"],
        "xl/worksheets/_rels/sheet4.xml.rels": ["xl/drawings/drawing3.xml"],
        "xl/drawings/_rels/drawing1.xml.rels": ["xl/charts/chart1.xml"],
        "xl/drawings/_rels/drawing2.xml.rels": ["xl/charts/chart2.xml", "xl/charts/chart3.xml"],
        "xl/drawings/_rels/drawing3.xml.rels": ["xl/charts/chart4.xml"],
    }
    for name, targets in expected.items():
        folder = name.split("/_rels/")[0]
        relations = list(parts[name])
        assert [resolve_part(folder, item.get("Target", "")) for item in relations] == targets
        assert [item.get("Id") for item in relations] == [
            f"rId{n}" for n in range(1, len(targets) + 1)
        ]
        kind = "drawing" if "worksheets" in name else "chart"
        assert all(item.get("Type", "").endswith(f"/relationships/{kind}") for item in relations)


def test_the_drawing_sits_after_page_margins_and_ignored_errors() -> None:
    parts = _parts(_charted())
    tails = {
        1: ("pageMargins", "ignoredErrors", "drawing"),
        2: ("sheetData", "pageMargins"),
        3: ("sheetData", "pageMargins", "drawing"),
        4: ("sheetData", "pageMargins", "drawing"),
    }
    for number, tail in tails.items():
        root = parts[f"xl/worksheets/sheet{number}.xml"]
        children = [_local(child.tag) for child in root]
        positions = [WORKSHEET_ORDER.index(name) for name in children]
        assert positions == sorted(positions), children
        assert tuple(children[-len(tail) :]) == tail, children
        drawing = root.find("m:drawing", NS)
        if drawing is None:
            continue
        r_id = drawing.get(f"{{{NS_R}}}id")
        relations = parts[f"xl/worksheets/_rels/sheet{number}.xml.rels"]
        assert [item.get("Id") for item in relations] == [r_id] == ["rId1"]


# 차트 원소의 자식 차례(ECMA-376 CT_*). 차트 묶음(barChart · lineChart)은 한 자리에서 고르는 무리다.
CHART_ORDER: dict[str, list[str]] = {
    "chartSpace": (
        "date1904 lang roundedCorners AlternateContent style clrMapOvr pivotSource protection "
        "chart spPr txPr externalData printSettings userShapes extLst"
    ).split(),
    "chart": (
        "title autoTitleDeleted pivotFmts view3D floor sideWall backWall plotArea legend "
        "plotVisOnly dispBlanksAs showDLblsOverMax extLst"
    ).split(),
    "lineChart": (
        "grouping varyColors ser dLbls dropLines hiLowLines upDownBars marker smooth axId extLst"
    ).split(),
    "barChart": (
        "barDir grouping varyColors ser dLbls gapWidth overlap serLines axId extLst"
    ).split(),
    "catAx": (
        "axId scaling delete axPos majorGridlines minorGridlines title numFmt majorTickMark "
        "minorTickMark tickLblPos spPr txPr crossAx crosses crossesAt auto lblAlgn lblOffset "
        "tickLblSkip tickMarkSkip noMultiLvlLbl extLst"
    ).split(),
    "valAx": (
        "axId scaling delete axPos majorGridlines minorGridlines title numFmt majorTickMark "
        "minorTickMark tickLblPos spPr txPr crossAx crosses crossesAt crossBetween majorUnit "
        "minorUnit dispUnits extLst"
    ).split(),
    "legend": "legendPos legendEntry layout overlay spPr txPr extLst".split(),
    "marker": "symbol size spPr extLst".split(),
    "title": "tx layout overlay spPr txPr extLst".split(),
    "strRef": "f strCache extLst".split(),
    "numRef": "f numCache extLst".split(),
    "strCache": "ptCount pt extLst".split(),
    "numCache": "formatCode ptCount pt extLst".split(),
}
LINE_SER = ("idx order tx spPr marker dPt dLbls trendline errBars cat val smooth extLst").split()
BAR_SER = (
    "idx order tx spPr invertIfNegative pictureOptions dPt dLbls trendline errBars cat val "
    "shape extLst"
).split()
REQUIRED: dict[str, set[str]] = {
    "chartSpace": {"chart"},
    "chart": {"plotArea", "plotVisOnly"},
    "plotArea": {"layout", "catAx", "valAx"},
    "lineChart": {"grouping", "axId"},
    "barChart": {"barDir", "grouping", "axId"},
    "ser": {"idx", "order", "cat", "val"},
    "catAx": {"axId", "scaling", "axPos", "crossAx"},
    "valAx": {"axId", "scaling", "axPos", "crossAx"},
    "numCache": {"formatCode", "ptCount"},
    "strCache": {"ptCount"},
}
PLOT_RANKS = {"layout": 0, "barChart": 1, "lineChart": 1, "catAx": 2, "valAx": 2}


def _check_order(element: ElementTree.Element, parent: str | None = None) -> None:
    """c: 원소마다 자식 차례 · 필수 자식을 본다(a: 서식 원소 안으로는 들어가지 않는다)."""
    if not element.tag.startswith(f"{{{CHART_NS['c']}}}"):
        return
    name = _local(element.tag)
    children = [_local(child.tag) for child in element]
    if name == "ser":
        order = LINE_SER if parent == "lineChart" else BAR_SER
    elif name == "plotArea":
        ranks = [PLOT_RANKS[child] for child in children]
        assert ranks == sorted(ranks), children
        order = None
    else:
        order = CHART_ORDER.get(name)
    if order is not None:
        positions = [order.index(child) for child in children]
        assert positions == sorted(positions), (name, children)
    assert REQUIRED.get(name, set()) <= set(children), (name, children)
    for child in element:
        _check_order(child, name)


def test_every_chart_keeps_the_schema_order_and_required_children() -> None:
    parts = _parts(_charted())
    charts = [name for name in parts if name.startswith("xl/charts/")]
    assert len(charts) == 4
    for name in charts:
        _check_order(parts[name])
    for number in range(1, 4):
        drawing = parts[f"xl/drawings/drawing{number}.xml"]
        for anchor in drawing:
            assert _local(anchor.tag) == "twoCellAnchor"
            assert [_local(child.tag) for child in anchor] == [
                "from",
                "to",
                "graphicFrame",
                "clientData",
            ]


def test_each_chart_pairs_one_category_axis_with_one_value_axis() -> None:
    """축 id 짝 — 묶음마다 (항목 축, 값 축), 서로 건너 축을 가리키고 막대+선은 두 묶음이 한 짝을
    나눈다(세로축 하나). 짝은 차트마다 다르다."""
    charts = [chart for sheet in read_charts(_charted()).values() for chart in sheet]
    pairs = []
    for chart in charts:
        category, value = chart.category_axis, chart.value_axis
        assert category == (value[1], value[0])
        assert all(axes == (category[0], value[0]) for _, _, axes in chart.groups)
        pairs.append((category[0], value[0]))
    assert pairs == [
        ("50010001", "50010002"),
        ("50020001", "50020002"),
        ("50030001", "50030002"),
        ("50040001", "50040002"),
    ]
    parts = _parts(_charted())
    for number in range(1, 5):
        plot = parts[f"xl/charts/chart{number}.xml"].find("c:chart/c:plotArea", CHART_NS)
        assert plot is not None
        assert len(plot.findall("c:catAx", CHART_NS)) == len(plot.findall("c:valAx", CHART_NS)) == 1
    combo = charts[1]
    assert [(shape, grouping) for shape, grouping, _ in combo.groups] == [
        ("bar", "clustered"),
        ("line", "standard"),
    ]
    assert [(shape, grouping) for shape, grouping, _ in charts[2].groups] == [
        ("bar", "percentStacked")
    ]
    # 100% 누적은 조각이 한 막대에 겹쳐야 한다(없으면 Excel 이 조각을 옆으로 어긋나게 그린다).
    # 묶은 막대는 겹치지 않는다.
    overlaps = [
        [
            item.get("val")
            for item in parts[f"xl/charts/chart{number}.xml"].iter(f"{{{CHART_NS['c']}}}overlap")
        ]
        for number in range(1, 5)
    ]
    assert overlaps == [[], [], ["100"], []]


def test_series_idx_and_order_run_once_through_each_chart() -> None:
    """계열 idx · order 는 차트 하나(plotArea 전체 — 막대 묶음 · 선 묶음을 이어)에서 0..n-1
    차례로 한 번씩이다. 묶음마다 0 부터 다시 매기면 막대와 선이 같은 idx 를 나눠 Excel 이 복구
    거리로 본다."""
    charts = [chart for sheet in read_charts(_charted()).values() for chart in sheet]
    for chart in charts:
        expected = list(range(len(chart.series)))
        assert [item.idx for item in chart.series] == expected, chart.part
        assert [item.order for item in chart.series] == expected, chart.part
    combo = charts[1]
    assert [(item.shape, item.idx, item.order) for item in combo.series] == [
        ("bar", 0, 0),
        ("line", 1, 1),
    ]


def test_series_point_at_the_sheet_cells_and_cache_their_values() -> None:
    data = _charted()
    charts = read_charts(data)
    assert list(charts) == ["선", "표만", "막대+선", QUOTED]
    assert charts["표만"] == []
    line = charts["선"][0]
    need, goal = line.series
    assert (need.name, need.name_ref) == ("필요 단축일", "'선'!$A$2")
    assert need.categories_ref == "'선'!$B$1:$E$1" and need.values_ref == "'선'!$B$2:$E$2"
    # 글자 달 머리는 글자 캐시, NaN 칸은 점이 빠진다 — 점 수는 늘 범위 칸 수다.
    assert not need.categories_numeric
    assert need.categories == ["26.11", "26.12", "27.01", "27.02"]
    assert need.values == [12.0, None, 7.5, 3.0]
    assert (need.category_count, need.value_count) == (4, 4)
    assert goal.values == [4.0] * 4 and goal.dashed and goal.color == "646973"
    assert not need.dashed and need.color == PALETTE[0][1:]
    combo, shares = charts["막대+선"]
    capa, density = combo.series
    assert (capa.shape, density.shape) == ("bar", "line")
    # 글자 칸(「—」)은 Excel 이 그리는 대로 0 이다.
    assert density.values == [100.0, 0.0, 110.0]
    assert [item.color for item in combo.series] == [c[1:] for c in PALETTE[:2]]
    # 「&」 · 「<」 가 든 항목 칸 · 이름 칸도 캐시를 되읽으면 칸 글 그대로다(이스케이프).
    bar_cells = read_workbook(data)["막대+선"].cells
    assert shares.series[0].categories == [bar_cells[(0, column)].value for column in (1, 2, 3)]
    assert shares.series[0].categories == ["1월", "2월 <A&B>", "3월"]
    assert [item.name for item in shares.series] == [bar_cells[(row, 0)].value for row in (3, 4, 5)]
    assert [item.name for item in shares.series] == ["DEMO_P1", "DEMO_P2", "DEMO_P3 & <기타>"]
    assert [item.values_ref for item in shares.series] == [
        "'막대+선'!$B$4:$D$4",
        "'막대+선'!$B$5:$D$5",
        "'막대+선'!$B$6:$D$6",
    ]
    assert [item.color for item in shares.series] == [c[1:] for c in PALETTE[:3]]
    quoted = charts[QUOTED][0].series[0]
    assert quoted.categories_numeric and quoted.categories == [202611.0, 202612.0, 202701.0]
    assert quoted.values == [1.5, 2.25, None]
    assert (quoted.name, quoted.name_ref) == (TEXT_NAME, None)
    # 캐시 값은 시트 칸 값과 같다.
    cells = read_workbook(data)["선"].cells
    assert need.values == [
        cells[(1, column)].value if (1, column) in cells else None for column in range(1, 5)
    ]


def test_sheet_names_are_quoted_doubled_and_escaped_in_formulas() -> None:
    data = _charted()
    series = read_charts(data)[QUOTED][0].series[0]
    assert series.categories_ref == "'DEMO''s & 표 %'!$A$2:$A$4"
    assert series.values_ref == "'DEMO''s & 표 %'!$B$2:$B$4"
    raw = zipfile.ZipFile(io.BytesIO(data)).read("xl/charts/chart4.xml").decode("utf-8")
    assert "<c:f>'DEMO''s &amp; 표 %'!$A$2:$A$4</c:f>" in raw


def test_one_sheet_holds_two_charts_in_one_drawing() -> None:
    parts = _parts(_charted())
    anchors = parts["xl/drawings/drawing2.xml"].findall("xdr:twoCellAnchor", CHART_NS)
    assert len(anchors) == 2
    frames = [
        anchor.find("xdr:graphicFrame/xdr:nvGraphicFramePr/xdr:cNvPr", CHART_NS)
        for anchor in anchors
    ]
    assert [(f.get("id"), f.get("name")) for f in frames if f is not None] == [
        ("2", "Chart 1"),
        ("3", "Chart 2"),
    ]
    links = [
        anchor.find("xdr:graphicFrame/a:graphic/a:graphicData/c:chart", CHART_NS)
        for anchor in anchors
    ]
    assert [link.get(f"{{{NS_R}}}id") for link in links if link is not None] == ["rId1", "rId2"]
    # 자리는 칸 기준 — 끝 칸을 넣고(그다음 칸의 왼쪽 위까지) 칸 안 어긋남은 0 이다.
    combo, shares = read_charts(_charted())["막대+선"]
    assert combo.anchor == ((7, 0), (22, 8)) and shares.anchor == ((7, 9), (22, 17))
    offsets = {
        item.text
        for item in parts["xl/drawings/drawing2.xml"].iter()
        if _local(item.tag) in ("colOff", "rowOff")
    }
    assert offsets == {"0"}


def test_titles_legends_and_value_formats() -> None:
    charts = [chart for sheet in read_charts(_charted()).values() for chart in sheet]
    line, combo, shares, quoted = charts
    assert (line.title, line.x_title, line.y_title) == ("DEMO 단축 필요일수", "주차", "일")
    assert (combo.title, shares.title, quoted.title) == ("DEMO B/N Capa & <Density>", None, None)
    assert (combo.y_title, shares.y_title, quoted.y_title) == ("매/월 <&>", None, None)
    assert [chart.legend for chart in charts] == ["b", "r", None, "b"]
    # 숫자 꼴을 주면 칸 꼴과 끊고(sourceLinked 0), 안 주면 칸 꼴을 따른다 — 100% 누적의 기본은 0%.
    assert [chart.value_format for chart in charts] == [
        ("0.0", "0"),
        ("General", "1"),
        ("0%", "1"),
        ("General", "1"),
    ]
    parts = _parts(_charted())
    for number, deleted in ((1, None), (3, "1"), (4, "1")):
        element = parts[f"xl/charts/chart{number}.xml"].find("c:chart/c:autoTitleDeleted", CHART_NS)
        assert (element.get("val") if element is not None else None) == deleted
    # 세로축 제목 돌림은 xlsxwriter 와 같다 — 꺾은선은 -90° 를 적고 세로 막대는 Excel 기본에 맡긴다.
    bodies = [
        parts[f"xl/charts/chart{number}.xml"].find(
            "c:chart/c:plotArea/c:valAx/c:title/c:tx/c:rich/a:bodyPr", CHART_NS
        )
        for number in (1, 2)
    ]
    assert [body.attrib if body is not None else None for body in bodies] == [
        {"rot": "-5400000", "vert": "horz"},
        {},
    ]


def test_charts_only_add_parts_and_a_drawing_element_to_a_chartless_workbook() -> None:
    """같은 시트에서 차트만 뺀 통과 견주면 — 차트 없는 시트(「표만」)는 같은 바이트, 차트를 얹은
    시트는 `<drawing r:id="rId1"/>` 한 원소만 더 있고, 나머지 파트도 `[Content_Types].xml` 밖은
    같은 바이트다(차트 · 드로잉 · 그 관계 파트가 뒤에 붙을 뿐)."""
    sheets = _charted_sheets()
    charted = zipfile.ZipFile(io.BytesIO(workbook_bytes(sheets)))
    plain = zipfile.ZipFile(
        io.BytesIO(workbook_bytes([dataclasses.replace(sheet, charts=()) for sheet in sheets]))
    )
    assert charted.namelist()[: len(plain.namelist())] == plain.namelist()
    with_drawing = {
        f"xl/worksheets/sheet{number}.xml"
        for number, sheet in enumerate(sheets, start=1)
        if sheet.charts
    }
    assert with_drawing == {f"xl/worksheets/sheet{number}.xml" for number in (1, 3, 4)}
    for name in plain.namelist():
        if name == "[Content_Types].xml":
            continue
        ours, theirs = charted.read(name), plain.read(name)
        if name in with_drawing:
            end = b"</worksheet>"
            assert ours == theirs.replace(end, b'<drawing r:id="rId1"/>' + end), name
        else:
            assert ours == theirs, name
    assert "xl/worksheets/_rels/sheet2.xml.rels" not in charted.namelist()


def test_the_same_charted_input_is_the_same_bytes() -> None:
    assert _charted() == _charted()


def _chart(**changes: object) -> Chart:
    values: dict[str, object] = {
        "kind": "line",
        "categories": CellRange((0, 1), (0, 3)),
        "series": (ChartSeries(CellRange((1, 1), (1, 3))),),
        "top_left": (3, 0),
        "bottom_right": (10, 5),
        "colors": PALETTE,
    }
    values.update(changes)
    return Chart(**values)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "build",
    [
        lambda: CellRange((0, 0), (1, 1)),  # 한 줄도 한 열도 아니다
        lambda: CellRange((1, 2), (1, 1)),  # 거꾸로
        lambda: CellRange((-1, 0), (0, 0)),
        lambda: _chart(series=()),
        lambda: _chart(series=(ChartSeries(CellRange((1, 1), (1, 2))),)),  # 칸 수가 다르다
        lambda: _chart(kind="column_line"),  # 선 계열이 없다
        lambda: _chart(
            kind="column_line", series=(ChartSeries(CellRange((1, 1), (1, 3)), line=True),)
        ),
        lambda: _chart(series=(ChartSeries(CellRange((1, 1), (1, 3)), line=True),)),
        lambda: _chart(
            kind="percent_column", series=(ChartSeries(CellRange((1, 1), (1, 3)), dashed=True),)
        ),
        lambda: _chart(
            kind="percent_column", series=(ChartSeries(CellRange((1, 1), (1, 3)), markers=True),)
        ),
        lambda: _chart(kind="pie"),
        lambda: _chart(legend="middle"),
        lambda: _chart(top_left=(5, 0), bottom_right=(4, 5)),
        lambda: ChartSeries(CellRange((1, 1), (1, 3)), color="blue"),
        lambda: _chart(colors=()),  # 색 없는 계열인데 팔레트가 비었다 — 기본 팔레트가 없다
        lambda: _chart(colors=("blue",)),
        lambda: Sheet(name="표", rows=[_row("달", 1, 2, 3)], charts=(_chart(),)),  # 시트 밖 범위
        lambda: Sheet(
            name="표",
            rows=[_row("달", 1, 2, 3), _row("값", 1, 2, 3)],
            charts=(_chart(series=(ChartSeries(CellRange((1, 1), (1, 3)), name=(5, 0)),)),),
        ),
    ],
)
def test_a_chart_excel_cannot_draw_is_refused(build: object) -> None:
    with pytest.raises(ValueError):
        build()  # type: ignore[operator]


def test_a_dashed_bar_beside_a_line_series_is_refused() -> None:
    """막대+선 차트의 점선은 선(`line=True`) 계열에만 쓴다 — 선 계열이 있어 앞 검사를 지난 점선
    막대도 거절한다."""
    with pytest.raises(ValueError, match="점선은 선 계열에만"):
        _chart(
            kind="column_line",
            series=(
                ChartSeries(CellRange((1, 1), (1, 3)), dashed=True),
                ChartSeries(CellRange((2, 1), (2, 3)), line=True),
            ),
        )


def test_a_dashed_line_series_beside_a_bar_is_drawn_dashed() -> None:
    """막대+선 차트의 선 계열은 점선으로 그릴 수 있다 — 막대는 점선이 아니다."""
    chart = _chart(
        kind="column_line",
        series=(
            ChartSeries(CellRange((1, 1), (1, 3))),
            ChartSeries(CellRange((2, 1), (2, 3)), line=True, dashed=True),
        ),
    )
    rows = [_row("달", 1, 2, 3), _row("값", 1, 2, 3), _row("목표", 2, 2, 2)]
    data = workbook_bytes([Sheet(name="표", rows=rows, charts=(chart,))])
    bar, goal = read_charts(data)["표"][0].series
    assert (bar.shape, goal.shape) == ("bar", "line")
    assert not bar.dashed and goal.dashed


def test_a_marked_bar_beside_a_line_series_is_refused() -> None:
    """점 표지도 선 계열에만 쓴다 — 선 계열이 있어 앞 검사를 지난 막대+선 차트의 표지 막대도
    거절한다."""
    with pytest.raises(ValueError, match="점 표지는 선 계열에만"):
        _chart(
            kind="column_line",
            series=(
                ChartSeries(CellRange((1, 1), (1, 3)), markers=True),
                ChartSeries(CellRange((2, 1), (2, 3)), line=True),
            ),
        )


def test_a_marked_line_series_draws_a_circle_on_each_value_in_its_colour() -> None:
    """`markers=True` 인 선 계열은 표지가 동그라미(크기 5)이고 칠 · 테두리가 그 계열 선 색이다 —
    빈 칸은 캐시 점이 없어 표지도 서지 않는다. 표지를 고르지 않은 선(점선 목표선 포함)은 지금처럼
    표지 없음(`none`)이다. 표지 원소 차례도 스키마 차례다."""
    rows = [_row("주", 1, 2, 3, 4), _row("값", 5, None, 3, None), _row("목표", 2, 2, 2, 2)]
    chart = _chart(
        categories=CellRange((0, 1), (0, 4)),
        series=(
            ChartSeries(CellRange((1, 1), (1, 4)), markers=True),
            ChartSeries(CellRange((2, 1), (2, 4)), color=MUTED, dashed=True),
        ),
    )
    data = workbook_bytes([Sheet(name="표", rows=rows, charts=(chart,))])
    marked, goal = read_charts(data)["표"][0].series
    assert (marked.marker, goal.marker) == ("circle", "none")
    assert marked.marker_color == marked.color == PALETTE[0].lstrip("#").upper()
    assert goal.marker_color is None and goal.dashed
    assert marked.values == [5.0, None, 3.0, None]
    parts = _parts(data)
    (name,) = [name for name in parts if name.startswith("xl/charts/")]
    _check_order(parts[name])
    (size,) = parts[name].iter(f"{{{CHART_NS['c']}}}size")
    assert size.get("val") == "5"


def test_series_without_a_colour_take_the_chart_palette_in_turn() -> None:
    """작성기에는 기본 팔레트가 없다 — 색 없는 계열은 차트 팔레트를 계열 차례로 돌아 쓰고(모자라면
    처음부터), 색을 정한 계열은 그 색이다. 팔레트가 비어도 모든 계열에 색이 있으면 받는다."""
    rows = [_row("달", 1, 2, 3)] + [_row(f"DEMO_P{n}", 1, 2, 3) for n in range(1, 10)]
    palette = PALETTE[:3]
    series = [ChartSeries(CellRange((row, 1), (row, 3)), name=(row, 0)) for row in range(1, 10)]
    series[4] = dataclasses.replace(series[4], color=MUTED)
    chart = _chart(kind="percent_column", series=tuple(series), colors=palette)
    data = workbook_bytes([Sheet(name="비중", rows=rows, charts=(chart,))])
    colors = [item.color for item in read_charts(data)["비중"][0].series]
    expected = [palette[index % 3] for index in range(9)]
    expected[4] = MUTED
    assert colors == [color[1:] for color in expected]
    coloured = _chart(series=(ChartSeries(CellRange((1, 1), (1, 3)), color=MUTED),), colors=())
    sheet = Sheet(name="표", rows=[_row("달", 1, 2, 3), _row("값", 1, 2, 3)], charts=(coloured,))
    assert [item.color for item in read_charts(workbook_bytes([sheet]))["표"][0].series] == [
        MUTED[1:]
    ]
