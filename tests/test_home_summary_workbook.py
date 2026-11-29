# Purpose: HOME 요약 엑셀의 시트 · 값(화면 프레임 글) · 조건 줄 · 파일 이름 · 단추 자리를 본다.

"""HOME 요약 엑셀(`components/home_summary_workbook.py`).

통은 화면 그림과 같은 함수(`lob_table_texts` · `plan_detail_month_cells` · 풍선 글 도우미 ·
`plan_comparison_rows`)가 지은 글을 되읽은 숫자 셀이다 — 시험은 그 함수의 글과 칸 값을 맞댄다. 단추
자리(「Capa LOB 현황」 제목 줄 오른쪽 끝) · 누를 때 두 걸음 · 「HOME 설정」 팝업 회차 · 파일 이름은
HOME AppTest 로 본다.
"""

from __future__ import annotations

import re
import textwrap
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from test_home_page import (
    HOME_DIALOG_KEY,
    _close_settings,
    _home_script,
    _open_settings,
)
from xlsx_read import ReadSheet, column_index, read_charts, read_workbook

from capa_simulation.components.home_figure_common import _capacity_color
from capa_simulation.components.home_lob_figures import (
    TOP5_WAFER_HOVER_UNIT,
    build_lob_summary_figures,
    lob_table_texts,
)
from capa_simulation.components.home_plan_detail_figures import plan_detail_month_cells
from capa_simulation.components.home_preference import (
    HOME_SUMMARY_DOWNLOAD_LABEL,
    HOME_SUMMARY_MAKE_KEY,
    HOME_SUMMARY_MAKE_LABEL,
    HOME_SUMMARY_MENU_KEY,
)
from capa_simulation.components.home_rendering import HOME_DRAWN_CONDITIONS_KEY
from capa_simulation.components.home_summary_workbook import (
    BOTTLENECK_SHEET,
    COMPARISON_SHEET,
    KEY_PROCESS_SHEET,
    LOB_SHEET,
    NOTE_MAX_HEIGHT,
    PAST_BAND_TEXT,
    PLAN_DETAIL_SHEET,
    HomeSummaryRequest,
    LobTables,
    PlanDetailTables,
    home_summary_file_name,
    home_summary_sheets,
    home_summary_workbook,
)
from capa_simulation.components.plan_comparison_dumbbell import plan_comparison_rows
from capa_simulation.components.process_capa_workbook import screen_number
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.design import theme, tokens
from capa_simulation.home_state import EDP_TOGGLE_KEY, HOME_SUMMARY_SHEET_MEMO_KEY
from capa_simulation.services.product_share import ProductShareCell, ProductShareSlice
from capa_simulation.services.securement_threshold import SecurementThresholds

MONTHS = (202512, 202601, 202602, 202603)
LABELS = ("25.12", "26.01", "26.02", "26.03")
PAST = frozenset({"25.12"})
HEADING = (("시나리오", "DEMO 시나리오 · r1"), ("조회기간", "25.12–26.03"))
THRESHOLDS = SecurementThresholds(default_secure=1.1, default_warning=1.0)
# 단추 key(`app_pages/home.py` 의 `HOME_SUMMARY_XLSX_KEY` — 페이지 스크립트는 import 할 수 없다).
HOME_SUMMARY_XLSX_KEY = "home_summary_xlsx"


def _lob() -> LobTables:
    summary = pd.DataFrame(
        {
            "생산계획년월": list(MONTHS),
            "년월": list(LABELS),
            "부하량": [11.5, 12.345, 0.0, 13.0],
            "Wafer 부하량": [118_000.0, 120_400.0, 0.0, 125_600.0],
            "확보율": [1.02, 0.954, 1.2, 1.31],
        }
    )
    summary["Wafer Capa"] = summary["Wafer 부하량"] * summary["확보율"]
    capacity = summary[["생산계획년월", "년월", "부하량"]].copy()
    capacity["공정"] = ["DEMO_MOLD", "DEMO_SAW", "DEMO_MOLD", "DEMO_SAW"]
    capacity["확보율"] = summary["확보율"]
    capacity["B/N Capa"] = capacity["부하량"] * capacity["확보율"]
    top5 = pd.DataFrame(
        {
            "생산계획년월": [202601, 202601],
            "공정": ["DEMO_SAW", "DEMO_MOLD"],
            "확보율": [0.954, 0.0],
            "순위": [1, 2],
            "부하량": [12.345, 12.345],
            "Wafer 부하량": [120_400.0, 120_400.0],
            "년월": ["26.01", "26.01"],
        }
    )
    top5["B/N Capa"] = top5["부하량"] * top5["확보율"]
    top5["Wafer Capa"] = top5["Wafer 부하량"] * top5["확보율"]
    cells = {
        "26.01": ProductShareCell(
            "26.01",
            120_400.0,
            (
                ProductShareSlice("DEMO_A", 90_300.0, 0.75, 0),
                ProductShareSlice("기타", 30_100.0, 0.25, None, (("DEMO_C", 30_100.0),)),
            ),
        )
    }
    return LobTables(
        lob_summary=summary,
        bottleneck_capacity=capacity,
        monthly_top5=top5,
        year_totals={},
        product_share_cells=cells,
        product_share_basis="Wafer",
    )


def _plan_detail(*, comparison: bool) -> PlanDetailTables:
    detail = pd.DataFrame(
        {
            "제품정보": ["DEMO_A", "DEMO_A", "DEMO_B"],
            "Stack": ["8H", "12H", "8H"],
            "25.12": [44.0, None, 0.0],
            "26.01": [1_234.4, 50.0, 10.0],
            "26.02": [None, 60.0, 0.0],
            "26.03": [900.0, 70.0, 5.0],
        }
    )
    if not comparison:
        return PlanDetailTables(detail=detail, dimensions=("제품정보", "Stack"))
    before = detail.copy()
    before["26.01"] = [1_000.0, 50.0, 12.0]
    return PlanDetailTables(
        detail=detail,
        dimensions=("제품정보", "Stack"),
        comparison_detail=before,
        comparison_rows=plan_comparison_rows(
            detail, before, dimensions=["제품정보", "Stack"], months={"26.01", "26.02", "26.03"}
        ),
    )


def _request(*, comparison: bool = False, **changes: object) -> HomeSummaryRequest:
    securement = pd.DataFrame(
        {
            "생산계획년월": [202601, 202602, 202601],
            "공정": ["DEMO_MOLD", "DEMO_MOLD", "DEMO_SAW"],
            "확보율": [1.234, 0.0, 0.954],
            "가용대수": [3.0, 0.0, 2.0],
            "소요대수": [2.43, 1.5, 2.1],
        }
    )
    details = pd.DataFrame(
        {
            "생산계획년월": [202601, 202601],
            "공정": ["DEMO_SAW", "DEMO_MOLD"],
            "가용대수": [2.0, 3.0],
            "소요대수": [2.1, 2.43],
            "확보율": [0.954, 1.234],
            "순위": [1, 2],
            "Wafer Capa": [114_861.6, 0.0],
            "년월": ["26.01", "26.01"],
        }
    )
    fields: dict[str, object] = {
        "heading": HEADING,
        "cautions": (),
        "summary_note": "",
        "month_labels": LABELS,
        "year_total_labels": (),
        "past_month_labels": PAST,
        "gap_month_labels": frozenset(LABELS) - PAST,
        "thresholds": THRESHOLDS,
        "process_labels": ProcessLabels(),
        "lob": _lob(),
        "plan_detail": _plan_detail(comparison=comparison),
        "securement_rate": securement,
        "key_processes": ("DEMO_MOLD", "DEMO_SAW"),
        "key_process_title": "주요공정 - DEMO",
        "key_process_empty_notice": "프리셋 없음",
        "bottleneck_details": details,
        "comparison": comparison,
    }
    fields.update(changes)
    return HomeSummaryRequest(**fields)  # type: ignore[arg-type]


def _argb(color: str) -> str:
    """토큰 `#RRGGBB` → 읽은 칸 칠 꼴(`FFRRGGBB`)."""
    return f"FF{color.lstrip('#').upper()}"


def _sheets(request: HomeSummaryRequest) -> dict[str, ReadSheet]:
    return read_workbook(home_summary_workbook(request))


def _row_of(sheet: ReadSheet, column: int, text: str, *, start: int = 0) -> int:
    rows = sorted({row for row, _ in sheet.cells})
    for row in rows:
        if row < start:
            continue
        cell = sheet.cells.get((row, column))
        if cell is not None and cell.value == text:
            return row
    raise AssertionError(f"{text!r} 줄이 없습니다")


def _month_values(sheet: ReadSheet, row: int, first: int = 2) -> list[object]:
    return [
        None if (cell := sheet.cells.get((row, first + index))) is None else cell.value
        for index in range(len(LABELS))
    ]


def _screen_values(texts: list[str], raws: list[object] | None = None) -> list[object]:
    """화면 글 → 칸 값. 빈 글은 빈칸이고, 0 으로 읽히는 글은 원 값(`raws`)이 0 · 결측일 때만
    빈칸이다 — 원 값을 주지 않은 줄은 화면이 0 · 결측을 빈 글로 적는 줄이다."""
    values: list[object] = []
    for index, text in enumerate(texts):
        number = screen_number(text) if text else None
        if number is None:
            values.append(None)
        elif number[0] == 0 and raws is not None and not raws[index]:
            values.append(None)
        else:
            values.append(number[0])
    return values


def test_one_sheet_per_section_and_the_comparison_sheet_only_with_gap() -> None:
    """시트는 구획마다 하나 — GAP 이 실제로 붙었을 때만 「시나리오 비교」 가 끝에 선다."""
    assert list(_sheets(_request())) == [
        LOB_SHEET,
        PLAN_DETAIL_SHEET,
        KEY_PROCESS_SHEET,
        BOTTLENECK_SHEET,
    ]
    assert list(_sheets(_request(comparison=True)))[-1] == COMPARISON_SHEET


def test_every_sheet_carries_the_title_heading_and_only_present_cautions() -> None:
    """시트마다 제목 · 조건 줄 · 주의 줄(넘긴 것만) · 한 줄 띄움 — 「Capa 요약」 글은 첫 시트 첫
    칸."""
    plain = _sheets(_request())
    for name, sheet in plain.items():
        assert sheet.cells[(1, 0)].value == "시나리오", name
        assert sheet.cells[(1, 1)].value == "DEMO 시나리오 · r1", name
        assert sheet.cells[(2, 0)].value == "조회기간", name
        assert (3, 0) not in sheet.cells, name
    assert plain[LOB_SHEET].cells[(0, 0)].value == "Capa LOB 현황"
    assert plain[KEY_PROCESS_SHEET].cells[(0, 0)].value == "주요공정 - DEMO"
    assert plain[BOTTLENECK_SHEET].cells[(0, 0)].value == "상세 B/N 공정"

    noted = _sheets(
        _request(
            summary_note="DEMO 요약 한 줄\n둘째 줄",
            cautions=(
                ("선행 B/O", "선행 B/O 반영 계획이 0 이하인 달 26.02 — 그 달은 기존 계획으로 그림"),
            ),
        )
    )
    first = noted[LOB_SHEET]
    assert first.cells[(0, 0)].value == "DEMO 요약 한 줄\n둘째 줄"
    assert first.cells[(1, 0)].value == "Capa LOB 현황"
    assert first.cells[(4, 0)].value == "선행 B/O"
    assert first.cells[(4, 0)].bold
    # 「Capa 요약」 칸은 첫 시트에만 선다.
    assert noted[PLAN_DETAIL_SHEET].cells[(0, 0)].value == PLAN_DETAIL_SHEET
    assert noted[PLAN_DETAIL_SHEET].cells[(3, 0)].value == "선행 B/O"


def test_lob_values_are_the_screen_texts_read_back() -> None:
    """값 표 세 줄은 그림이 적는 글(`lob_table_texts`)을 되읽은 값 — 화면 자릿수로 반올림, 실제
    0 은 빈칸."""
    request = _request()
    sheet = _sheets(request)[LOB_SHEET]
    summary = request.lob.lob_summary
    texts = lob_table_texts(summary, list(LABELS))
    for label, expected, column in (
        ("Density (억Gb)", texts.density, "부하량"),
        ("Wafer 계획", texts.wafer_plan, "Wafer 부하량"),
        ("Wafer Capa", texts.wafer_capa, "Wafer Capa"),
    ):
        row = _row_of(sheet, 0, label)
        raws = summary[column].tolist()
        assert _month_values(sheet, row) == _screen_values(expected, raws), label
    # 26.02 는 Density · Wafer 가 실제 0 이다 — 화면은 「0.00」 · 「0K」 이고 칸은 빈칸이다.
    assert texts.density[2] == "0.00"
    density = _row_of(sheet, 0, "Density (억Gb)")
    assert sheet.cells[(density, 3)].value == 12.35
    assert sheet.cells[(density, 3)].number_format == "#,##0.00"
    wafer = _row_of(sheet, 0, "Wafer 계획")
    assert sheet.cells[(wafer, 3)].value == 120
    assert sheet.cells[(wafer, 3)].number_format == '#,##0"K"'


def test_the_lob_figure_draws_the_same_table_texts() -> None:
    """그림의 표 칸 글이 엑셀이 되읽는 글과 같다 — 둘이 `lob_table_texts` 하나를 쓴다."""
    lob = _lob()
    with theme.pinned_mode("light"):
        _, months = build_lob_summary_figures(
            monthly_density=lob.lob_summary[["생산계획년월", "년월", "부하량"]],
            monthly_top5=lob.monthly_top5,
            bottleneck_capacity=lob.bottleneck_capacity,
            lob_summary=lob.lob_summary,
            month_labels=list(LABELS),
            thresholds=THRESHOLDS,
            product_share_cells=lob.product_share_cells,
        )
    drawn = {str(annotation.text) for annotation in months.layout.annotations}
    texts = lob_table_texts(lob.lob_summary, list(LABELS))
    written = [text for row in (texts.density, texts.wafer_plan, texts.wafer_capa) for text in row]
    assert written and set(filter(None, written)) <= drawn


def test_hover_only_values_open_into_cells_with_status_fills() -> None:
    """풍선에만 있는 값 — B/N 공정명 · 확보율 소수 첫째(판정 색) · B/N Capa · Top 5 · 도넛 비중 ·
    수량 ·
    「기타」 목록. 확보율 0% 는 판정 값이라 빈칸이 아니다."""
    request = _request()
    sheet = _sheets(request)[LOB_SHEET]
    process_row = _row_of(sheet, 1, "B/N 공정")
    assert _month_values(sheet, process_row) == ["DEMO_MOLD", "DEMO_SAW", "DEMO_MOLD", "DEMO_SAW"]
    rate = sheet.cells[(process_row + 1, 3)]
    assert (rate.value, rate.number_format) == (0.954, "#,##0.0%")
    with theme.pinned_mode("light"):
        assert rate.fill == _argb(_capacity_color(0.954, thresholds=THRESHOLDS, month=202601))
        assert rate.fill == _argb(tokens.STATUS_SHORTAGE)
    capa_row = _row_of(sheet, 1, "B/N Capa (억Gb)")
    assert sheet.cells[(capa_row, 3)].value == round(12.345 * 0.954, 2)

    top = _row_of(sheet, 0, "B/N Top 1")
    assert sheet.cells[(top, 3)].value == "DEMO_SAW"
    # Top 5 풍선의 Wafer Capa 는 매 단위 정수다(상세 B/N 의 천 매 「K」 가 아니다).
    wafer = sheet.cells[(top + 2, 3)]
    assert (wafer.value, wafer.number_format) == (114_862, '#,##0" 매"')
    second = _row_of(sheet, 0, "Top 2")
    zero_rate = sheet.cells[(second + 1, 3)]
    assert zero_rate.value == 0 and zero_rate.number_format == "#,##0.0%"
    # 원 값이 0 인 수량은 빈칸이다(Wafer Capa 0).
    assert (second + 2, 3) not in sheet.cells or sheet.cells[(second + 2, 3)].value is None

    share = _row_of(sheet, 1, "DEMO_A")
    assert sheet.cells[(share, 3)].value == 0.75
    amount = _row_of(sheet, 1, "DEMO_A", start=share + 1)
    assert (sheet.cells[(amount, 3)].value, sheet.cells[(amount, 3)].number_format) == (
        90.3,
        '#,##0.0"K"',
    )
    members = _row_of(sheet, 1, "기타 구성")
    assert sheet.cells[(members, 3)].value == "DEMO_C 25.0%"


_HOVER_FIELD = re.compile(r"%\{(customdata\[(\d+)\]|y)(?::([^}]*))?\}")


def _hover_texts(trace: object) -> list[str]:
    """막대 trace 의 풍선 글 — `hovertemplate` 의 `%{customdata[i]:꼴}` · `%{y:꼴}` 을 그 막대
    값으로 채운다(쓰는 꼴 `,.2f` · `,.0f` · `.1%` 는 d3 와 파이썬이 같은 글을 낸다)."""
    template = str(trace.hovertemplate).replace("<extra></extra>", "")  # type: ignore[attr-defined]
    texts: list[str] = []
    for y, row in zip(trace.y, trace.customdata, strict=True):  # type: ignore[attr-defined]

        def field(match: re.Match[str], y: object = y, row: object = row) -> str:
            value = y if match.group(1) == "y" else row[int(match.group(2))]  # type: ignore[index]
            return format(value, match.group(3)) if match.group(3) else str(value)

        texts.append(_HOVER_FIELD.sub(field, template))
    return texts


def _hover_number(text: str, pattern: str) -> float:
    found = re.search(pattern, text)
    assert found is not None, (pattern, text)
    number = found.group(1).replace(",", "")
    if not number.endswith("%"):
        return float(number)
    # 퍼센트 글 → 비율(글의 자릿수 + 2 에서 반올림 — 칸 값과 같은 방식).
    return round(float(number[:-1]) / 100, len(number[:-1].partition(".")[2]) + 2)


def _lob_month_figure(lob: LobTables) -> object:
    with theme.pinned_mode("light"):
        _, months = build_lob_summary_figures(
            monthly_density=lob.lob_summary[["생산계획년월", "년월", "부하량"]],
            monthly_top5=lob.monthly_top5,
            bottleneck_capacity=lob.bottleneck_capacity,
            lob_summary=lob.lob_summary,
            month_labels=list(LABELS),
            thresholds=THRESHOLDS,
            product_share_cells=lob.product_share_cells,
        )
    return months


def test_hover_cells_match_the_drawn_hover_texts() -> None:
    """풍선에만 있는 값 칸은 그림 풍선 글(`hovertemplate` · `customdata`)과 같은 수 · 같은 단위다 —
    B/N Top 5(Capa · 확보율 · Wafer Capa 매)와 생산계획 LOB 막대(Capa · 확보율, 확보율 보정이 없는
    달). 원 값이 0 인 칸만 빈칸이다."""
    lob = _lob()
    figure = _lob_month_figure(lob)
    sheet = _sheets(_request())[LOB_SHEET]
    column = {label: 2 + index for index, label in enumerate(LABELS)}

    top5 = [trace for trace in figure.data if trace.name == "B/N Capa Top 5"]  # type: ignore[attr-defined]
    seen = 0
    for trace in top5:
        for text, row in zip(_hover_texts(trace), trace.customdata, strict=True):
            month, process = str(row[0]), str(row[1])
            rank = int(lob.monthly_top5.loc[lob.monthly_top5["공정"] == process, "순위"].iloc[0])
            top = _row_of(sheet, 0, "B/N Top 1" if rank == 1 else f"Top {rank}")
            assert sheet.cells[(top, column[month])].value == process
            rate = sheet.cells[(top + 1, column[month])]
            assert rate.value == _hover_number(text, r"확보율 ([\d.]+%)")
            wafer = _hover_number(text, rf"Wafer Capa ([\d,]+){TOP5_WAFER_HOVER_UNIT}")
            capa = _hover_number(text, r"Capa ([\d,.]+) 억Gb")
            wafer_cell = sheet.cells.get((top + 2, column[month]))
            capa_cell = sheet.cells.get((top + 3, column[month]))
            if wafer == 0:
                assert wafer_cell is None or wafer_cell.value is None
            else:
                assert wafer_cell is not None
                assert (wafer_cell.value, wafer_cell.number_format) == (
                    wafer,
                    f'#,##0"{TOP5_WAFER_HOVER_UNIT}"',
                )
            if capa == 0:
                assert capa_cell is None or capa_cell.value is None
            else:
                assert capa_cell is not None
                assert (capa_cell.value, capa_cell.number_format) == (capa, "#,##0.00")
            seen += 1
    assert seen == len(lob.monthly_top5)

    bars = [trace for trace in figure.data if trace.name == "B/N 공정"]  # type: ignore[attr-defined]
    process_row = _row_of(sheet, 1, "B/N 공정")
    capa_row = _row_of(sheet, 1, "B/N Capa (억Gb)")
    seen = 0
    for trace in bars:
        for text, row in zip(_hover_texts(trace), trace.customdata, strict=True):
            month = str(row[0])
            assert f"B/N {sheet.cells[(process_row, column[month])].value}" in text
            rate = sheet.cells[(process_row + 1, column[month])]
            assert rate.value == _hover_number(text, r"확보율 ([\d.]+%)")
            capa = _hover_number(text, r"Capa ([\d,.]+) 억Gb")
            cell = sheet.cells.get((capa_row, column[month]))
            if capa == 0:
                assert cell is None or cell.value is None
            else:
                assert cell is not None and (cell.value, cell.number_format) == (capa, "#,##0.00")
            seen += 1
    assert seen == len(LABELS)


def test_values_rounded_to_zero_keep_the_screen_form() -> None:
    """칸은 실제 0 · 결측일 때만 빈칸이다 — 반올림해 0 이 된 0 아닌 값은 화면 · 풍선 글 그대로
    (Density 0.004 → 「0.00」, Wafer 계획 300 매 → 「0K」, 세부수량 0.3 → 「0K」, 합계 40 매 →
    「0.0K」, 필요대수 0.038 → 「0.0대」, 비중 0.04% → 「0.0%」) 0 과 그 꼴로 적어 「자료 없음」 과
    갈린다."""
    lob = _lob()
    summary = lob.lob_summary.copy()
    summary.loc[1, ["부하량", "Wafer 부하량"]] = [0.004, 300.0]
    small = {"26.03": ProductShareCell("26.03", 40.0, (ProductShareSlice("DEMO_A", 40.0, 1.0, 0),))}
    detail = _plan_detail(comparison=False).detail.assign(**{"26.03": [900.0, 70.0, 0.3]})
    sheets = _sheets(
        _request(
            lob=LobTables(
                lob_summary=summary,
                bottleneck_capacity=lob.bottleneck_capacity,
                monthly_top5=lob.monthly_top5,
                year_totals={},
                product_share_cells=small,
                product_share_basis="Wafer",
            ),
            plan_detail=PlanDetailTables(detail=detail, dimensions=("제품정보", "Stack")),
        )
    )
    sheet = sheets[LOB_SHEET]
    density = _row_of(sheet, 0, "Density (억Gb)")
    assert (sheet.cells[(density, 3)].value, sheet.cells[(density, 3)].number_format) == (
        0,
        "#,##0.00",
    )
    # 26.02 는 실제 0 이라 빈칸 그대로다.
    assert sheet.cells[(density, 4)].value is None
    wafer = _row_of(sheet, 0, "Wafer 계획")
    assert (sheet.cells[(wafer, 3)].value, sheet.cells[(wafer, 3)].number_format) == (
        0,
        '#,##0"K"',
    )
    total = _row_of(sheet, 1, "합계")
    assert (sheet.cells[(total, 5)].value, sheet.cells[(total, 5)].number_format) == (
        0,
        '#,##0.0"K"',
    )
    plan = sheets[PLAN_DETAIL_SHEET]
    header = _row_of(plan, 0, "제품")
    rounded = plan.cells[(header + 3, 5)]
    assert (rounded.value, rounded.number_format) == (0, '#,##0"K"')
    # 실제 0(25.12 · 26.02 DEMO_B)은 화면도 빈 글이라 빈칸이다.
    assert plan.cells[(header + 3, 4)].value is None


def test_hover_values_rounded_to_zero_keep_the_hover_form() -> None:
    """풍선 값은 원 값이 정확히 0 · 없을 때만 빈칸이다 — 반올림해 0 이 된 0 아닌 값(필요대수
    0.038 → 「0.0대」, 비중 0.04% → 「0.0%」)은 0 과 풍선 꼴로 적어 「자료 없음」 과 갈린다."""
    securement = _request().securement_rate.assign(소요대수=[0.038, 0.0, 2.1])
    details = _request().bottleneck_details.assign(소요대수=[0.038, 2.43])
    lob = _lob()
    tiny = {
        "26.01": ProductShareCell(
            "26.01",
            120_400.0,
            (
                ProductShareSlice("DEMO_A", 120_352.0, 0.9996, 0),
                ProductShareSlice("DEMO_B", 48.0, 0.0004, 1),
            ),
        )
    }
    sheets = _sheets(
        _request(
            securement_rate=securement,
            bottleneck_details=details,
            lob=LobTables(
                lob_summary=lob.lob_summary,
                bottleneck_capacity=lob.bottleneck_capacity,
                monthly_top5=lob.monthly_top5,
                year_totals={},
                product_share_cells=tiny,
                product_share_basis="Wafer",
            ),
        )
    )
    key = sheets[KEY_PROCESS_SHEET]
    mold = _row_of(key, 0, "DEMO_MOLD")
    rounded = key.cells[(mold + 2, 3)]
    assert (rounded.value, rounded.number_format) == (0, '#,##0.0"대"')
    # 원 값 0(26.02 DEMO_MOLD 필요대수 0.0 아님 · 가용대수 0.0)은 빈칸 그대로다.
    assert key.cells[(mold + 1, 4)].value is None
    bottleneck = sheets[BOTTLENECK_SHEET]
    first = _row_of(bottleneck, 0, "1")
    assert bottleneck.cells[(first + 3, 3)].value == 0
    assert bottleneck.cells[(first + 3, 3)].number_format == '#,##0.0"대"'
    lob_sheet = sheets[LOB_SHEET]
    share = _row_of(lob_sheet, 1, "DEMO_B")
    assert (lob_sheet.cells[(share, 3)].value, lob_sheet.cells[(share, 3)].number_format) == (
        0,
        "#,##0.0%",
    )


def test_a_long_summary_note_stays_within_the_row_limit_and_no_row_is_frozen() -> None:
    """긴 「Capa 요약」(15줄 넘게)도 줄 높이는 Excel 상한(409pt) 아래고, 시트마다 틀 고정은 왼쪽
    구분 열만이다 — 맨 위 묶음 줄을 고정하면 고정 틀이 창보다 커져 표를 넘겨 볼 수 없다."""
    note = "\n".join(
        f"{index}. DEMO 요약 줄 — 합성 공정 B/N 확보율 메모입니다." for index in range(20)
    )
    request = _request(
        comparison=True,
        summary_note=note,
        cautions=(("선행 B/O", "DEMO 주의"), ("계산 밖", "DEMO 공정 둘")),
    )
    with theme.pinned_mode("light"):
        sheets = home_summary_sheets(request)
    assert sheets[0].rows[0][0].value == note  # type: ignore[union-attr]
    assert 0 < max(sheets[0].heights.values()) <= NOTE_MAX_HEIGHT
    for sheet in sheets:
        assert all(height <= NOTE_MAX_HEIGHT for height in sheet.heights.values()), sheet.name
        assert sheet.freeze is None or sheet.freeze[0] == 0, sheet.name
    read = read_workbook(home_summary_workbook(request))
    assert all(sheet.freeze is None or sheet.freeze[0] == 0 for sheet in read.values())


def test_past_months_carry_the_band_and_the_pressed_surface() -> None:
    """과거 구간 열은 머리 위 띠 「과거 구간」 과 눌린 면색 — 다른 달은 칠하지 않는다."""
    sheet = _sheets(_request())[LOB_SHEET]
    header = _row_of(sheet, 0, "구분")
    assert sheet.cells[(header - 1, 2)].value == PAST_BAND_TEXT
    assert (header - 1, 3) not in sheet.cells
    density = _row_of(sheet, 0, "Density (억Gb)")
    with theme.pinned_mode("light"):
        assert sheet.cells[(density, 2)].fill == _argb(tokens.SURFACE_PAST)
    assert sheet.cells[(density, 3)].fill is None
    # 틀 고정은 구분 열만이다 — 맨 위 묶음(조건 · 주의 줄)이 길어 줄을 고정하면 고정 틀이 창을
    # 채운다.
    assert sheet.freeze == (0, 2)


def test_plan_detail_cells_follow_the_screen_texts_and_gap_rows() -> None:
    """계획 세부수량 칸은 그림 글(`plan_detail_month_cells`) — 위 줄과 같은 앞 분류는 비우고, GAP 이
    붙으면 줄마다 「└ 비교 GAP」 딸린 줄."""
    plain = _sheets(_request())[PLAN_DETAIL_SHEET]
    header = _row_of(plain, 0, "제품")
    assert plain.cells[(header, 1)].value == "Stack"
    cells = plan_detail_month_cells(_plan_detail(comparison=False).detail, list(LABELS))
    for position in range(3):
        expected = _screen_values([values[position] for values, _ in cells])
        assert _month_values(plain, header + 1 + position) == expected
    assert plain.cells[(header + 1, 0)].value == "DEMO_A"
    assert (header + 2, 0) not in plain.cells or plain.cells[(header + 2, 0)].value is None
    assert plain.cells[(header + 1, 3)].value == 1_234

    gap = _sheets(_request(comparison=True))[PLAN_DETAIL_SHEET]
    header = _row_of(gap, 0, "제품")
    assert gap.cells[(header + 2, 1)].value == "└ 비교 GAP"
    assert gap.cells[(header + 2, 3)].value == 234
    assert gap.cells[(header + 2, 3)].number_format.startswith("+")


def test_key_process_and_bottleneck_sheets_unfold_hover_values() -> None:
    """주요공정 · 상세 B/N — 확보율(판정 색) · 가용 · 필요대수(풍선 「대」 소수 첫째) · Wafer
    Capa."""
    sheets = _sheets(_request())
    key = sheets[KEY_PROCESS_SHEET]
    mold = _row_of(key, 0, "DEMO_MOLD")
    assert key.cells[(mold, 3)].value == 1.234
    assert key.cells[(mold + 2, 3)].value == 2.4
    assert key.cells[(mold + 2, 3)].number_format == '#,##0.0"대"'
    # 수량(대수) 0 은 빈칸이다 — 0 을 그대로 두는 것은 판정 값인 확보율뿐이다.
    assert key.cells[(mold + 1, 4)].value is None
    assert key.cells[(mold, 4)].value == 0
    empty = _sheets(_request(key_processes=()))[KEY_PROCESS_SHEET]
    assert _row_of(empty, 0, "프리셋 없음")

    bottleneck = sheets[BOTTLENECK_SHEET]
    first = _row_of(bottleneck, 0, "1")
    assert [bottleneck.cells[(first + offset, 1)].value for offset in range(5)] == [
        "공정",
        "확보율",
        "가용대수",
        "필요대수",
        "Wafer Capa",
    ]
    assert bottleneck.cells[(first, 3)].value == "DEMO_SAW"
    assert bottleneck.cells[(first + 4, 3)].value == 115

    # 숫자처럼 보이는 공정 이름도 글자 칸이다(이름을 숫자로 읽지 않는다).
    numeric = _request().bottleneck_details.assign(공정=["300", "DEMO_MOLD"])
    named = _sheets(_request(bottleneck_details=numeric))[BOTTLENECK_SHEET]
    cell = named.cells[(_row_of(named, 0, "1"), 3)]
    assert (cell.value, cell.numeric) == ("300", False)


def test_the_comparison_sheet_is_the_dumbbell_rows_with_a_recheck_mark() -> None:
    """시나리오 비교 — 덤벨 줄(차이 큰 순)의 현재 · 비교 · 차이(합계 반올림). 반올림한 두 합계의
    차가
    반올림한 차이와 다르면 차이 칸 꼴에 「≈」."""
    request = _request(comparison=True)
    sheet = _sheets(request)[COMPARISON_SHEET]
    header = _row_of(sheet, 0, "분류")
    assert [sheet.cells[(header, column)].value for column in range(4)] == [
        "분류",
        "현재",
        "비교",
        "차이",
    ]
    rows = request.plan_detail.comparison_rows
    assert rows is not None
    assert sheet.cells[(header + 1, 0)].value == rows.iloc[0]["분류"] == "DEMO_A · 8H"
    assert sheet.cells[(header + 1, 1)].value == 2_134
    assert sheet.cells[(header + 1, 3)].value == 234
    assert "≈" not in sheet.cells[(header + 1, 3)].number_format

    near = pd.DataFrame({"분류": ["DEMO_X"], "현재": [10.6], "비교": [9.4], "차이": [1.2]})
    marked = _sheets(
        _request(
            comparison=True,
            plan_detail=PlanDetailTables(
                detail=_plan_detail(comparison=False).detail,
                dimensions=("제품정보", "Stack"),
                comparison_detail=_plan_detail(comparison=False).detail,
                comparison_rows=near,
            ),
        )
    )[COMPARISON_SHEET]
    assert marked.cells[(header + 1, 3)].value == 1
    assert marked.cells[(header + 1, 3)].number_format.startswith('"≈"')

    same = _sheets(
        _request(
            comparison=True,
            plan_detail=PlanDetailTables(
                detail=_plan_detail(comparison=False).detail, dimensions=("제품정보", "Stack")
            ),
        )
    )[COMPARISON_SHEET]
    assert same.cells[(header + 1, 0)].value == "두 시나리오의 계획 물량이 같습니다."

    # 한쪽에만 있는 분류의 없는 쪽은 합계가 실제 0 이라 빈칸이고(차이 검산은 0 으로 뺀다), 반올림해
    # 0 이 된 합계는 「0K」 그대로다.
    sided = pd.DataFrame(
        {
            "분류": ["DEMO_N", "DEMO_G"],
            "현재": [12.0, 0.3],
            "비교": [0.0, 5.0],
            "차이": [12.0, -4.7],
        }
    )
    one_side = _sheets(
        _request(
            comparison=True,
            plan_detail=PlanDetailTables(
                detail=_plan_detail(comparison=False).detail,
                dimensions=("제품정보", "Stack"),
                comparison_detail=_plan_detail(comparison=False).detail,
                comparison_rows=sided,
            ),
        )
    )[COMPARISON_SHEET]
    assert [one_side.cells[(header + 1, column)].value for column in (1, 2, 3)] == [12, None, 12]
    assert "≈" not in one_side.cells[(header + 1, 3)].number_format
    rounded = one_side.cells[(header + 2, 1)]
    assert (rounded.value, rounded.number_format) == (0, '#,##0"K"')
    assert one_side.cells[(header + 2, 2)].value == 5


_RANGE = re.compile(
    r"^'(?P<sheet>[^']+)'!\$(?P<left>[A-Z]+)\$(?P<top>\d+):\$(?P<right>[A-Z]+)\$(?P<bottom>\d+)$"
)


def _span(reference: str) -> tuple[str, int, int, int]:
    """차트 범위 수식 → (시트, 줄, 첫 열, 끝 열) — 0부터, 한 줄 범위만."""
    found = _RANGE.match(reference)
    assert found is not None, reference
    assert found["top"] == found["bottom"], reference
    return (
        found["sheet"],
        int(found["top"]) - 1,
        column_index(found["left"]),
        column_index(found["right"]),
    )


def _cell_values(sheet: ReadSheet, row: int, first: int, last: int) -> list[object]:
    return [
        None if (cell := sheet.cells.get((row, column))) is None else cell.value
        for column in range(first, last + 1)
    ]


def test_lob_charts_point_at_the_month_only_data_block() -> None:
    """「LOB 요약」 차트 둘 — 막대+꺾은선(B/N Capa 막대 · Density 선, 세로축 하나)과 100% 누적
    막대(제품별 수량, 계열 이름 = 제품). 연간 Total 이 달 사이에 끼어도 계열 · 항목은 표 아래
    「차트 자료(달만)」 의 이어진 한 줄 범위를 가리키고, 캐시 값은 표(화면 값) 칸 그대로다. 두
    차트는 자료 칸 아래에서 겹치지 않는다. 색은 토큰이다."""
    labels = ("25.12", "25년", "26.01", "26.02", "26.03")
    lob = _lob()
    request = _request(
        month_labels=labels,
        year_total_labels=("25년",),
        lob=LobTables(
            lob_summary=lob.lob_summary,
            bottleneck_capacity=lob.bottleneck_capacity,
            monthly_top5=lob.monthly_top5,
            year_totals={"25년": {"부하량": 11.5, "Wafer 부하량": 118_000.0}},
            product_share_cells=lob.product_share_cells,
            product_share_basis="Wafer",
        ),
    )
    data = home_summary_workbook(request)
    sheet = read_workbook(data)[LOB_SHEET]
    charts = read_charts(data)
    assert [len(found) for found in charts.values()] == [2, 0, 0, 0]
    bars, shares = charts[LOB_SHEET]
    # 표의 달 열(연간 Total 열 「25년」 = 3열은 뺀다)과 그 표 줄.
    header = _row_of(sheet, 0, "구분")
    assert sheet.cells[(header, 3)].value == "25년"
    months = [2, 4, 5, 6]
    density = _row_of(sheet, 0, "Density (억Gb)")
    assert sheet.cells[(density, 3)].value == 11.5
    capa = _row_of(sheet, 1, "B/N Capa (억Gb)")
    title = _row_of(sheet, 0, "차트 자료(달만)")
    assert title > _row_of(sheet, 1, "기타 구성")

    assert [(shape, grouping) for shape, grouping, _ in bars.groups] == [
        ("bar", "clustered"),
        ("line", "standard"),
    ]
    assert [(item.shape, item.name) for item in bars.series] == [
        ("bar", "B/N Capa (억Gb)"),
        ("line", "Density (억Gb)"),
    ]
    with theme.pinned_mode("light"):
        assert [item.color for item in bars.series] == [
            tokens.SERIES_EFFECTIVE.lstrip("#").upper(),
            tokens.LINE.lstrip("#").upper(),
        ]
        assert [item.color for item in shares.series] == [
            tokens.PRODUCT_SHARE_COLORS[0].lstrip("#").upper(),
            tokens.PRODUCT_SHARE_OTHER.lstrip("#").upper(),
        ]
    assert bars.title == "B/N Capa · Density"
    assert bars.y_title == "억Gb"
    assert [shape for shape, _, _ in shares.groups] == ["bar"]
    assert shares.groups[0][1] == "percentStacked"
    assert [item.name for item in shares.series] == ["DEMO_A", "기타"]

    for chart, sources in ((bars, [capa, density]), (shares, None)):
        for index, item in enumerate(chart.series):
            name, row, first, last = _span(item.values_ref)
            assert name == LOB_SHEET
            # 이어진 달만 — 첫 달 열부터 달 수만큼(연간 Total 열이 끼지 않는다).
            assert (first, last) == (2, 2 + len(months) - 1)
            assert row > title
            assert _span(item.categories_ref) == (LOB_SHEET, title + 1, 2, 5)
            assert item.categories == ["25.12", "26.01", "26.02", "26.03"]
            # 캐시 = 자료 칸 = 표 칸(화면 값).
            assert item.values == _cell_values(sheet, row, first, last)
            if sources is not None:
                table = [sheet.cells.get((sources[index], column)) for column in months]
                assert item.values == [None if cell is None else cell.value for cell in table]
    amount = _row_of(sheet, 1, "DEMO_A", start=_row_of(sheet, 1, "DEMO_A") + 1)
    assert shares.series[0].values == [
        None if (cell := sheet.cells.get((amount, column))) is None else cell.value
        for column in months
    ]
    assert shares.series[0].values[1] == 90.3

    (bars_top, bars_left), (bars_bottom, _) = bars.anchor
    (shares_top, shares_left), _ = shares.anchor
    last_row = max(row for row, _ in sheet.cells)
    assert last_row < bars_top < bars_bottom <= shares_top
    # 틀 고정 열(구분 · 이름 — 첫 달 열 앞) 밖에 선다 — 오른쪽으로 넘겨도 고정 선에서
    # 차트가 갈리지 않게.
    assert bars_left == shares_left == 2


def test_the_charts_need_months_and_products() -> None:
    """제품 줄이 없으면 비중 차트가 없다 — 막대+꺾은선 하나만."""
    lob = _lob()
    request = _request(
        lob=LobTables(
            lob_summary=lob.lob_summary,
            bottleneck_capacity=lob.bottleneck_capacity,
            monthly_top5=lob.monthly_top5,
            year_totals={},
            product_share_cells={},
            product_share_basis="Wafer",
        )
    )
    charts = read_charts(home_summary_workbook(request))[LOB_SHEET]
    assert [chart.groups[0][1] for chart in charts] == ["clustered"]


def test_the_file_name_spans_the_first_and_last_month() -> None:
    assert home_summary_file_name(202512, 202612) == "Home_Summary_202512_202612.xlsx"


# ================================================================== HOME 화면


@pytest.fixture(scope="module")
def seeded_database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("home_summary") / "scenario.duckdb"


def _children(block: object) -> list[object]:
    return list(getattr(block, "children", {}).values())


def _keyed(block: object, key: str) -> object | None:
    """요소 트리에서 key 가 `key` 로 끝나는 묶음(컨테이너)을 찾는다."""
    for child in _children(block):
        proto = getattr(child, "proto", None)
        if proto is not None and str(getattr(proto, "id", "")).endswith(f"-{key}"):
            return child
        found = _keyed(child, key)
        if found is not None:
            return found
    return None


def _keys_of(block: object, kind: str) -> list[str]:
    """요소 트리에서 종류가 `kind`(「button」 · 「download_button」)인 위젯 key 를 화면 차례로."""
    keys: list[str] = []
    for child in _children(block):
        if getattr(child, "type", None) == kind:
            keys.append(str(child.key))  # type: ignore[attr-defined]
        else:
            keys += _keys_of(child, kind)
    return keys


def _spied_home_script(database: Path, *, unsaved: bool = False) -> str:
    """HOME 시험 스크립트(`test_home_page._home_script`)에 내려받기 단추 인자 엿보기와 통 짓기 셈을
    두른다 — `unsaved` 면 저장 안 한 기준 정보 · 생산 계획 고침이 있는 회차(파일 이름 꼬리). 세션
    칸 `spy_heading_tag` 에 글을 넣으면 조건 줄에만 한 줄이 붙는다(그림 조건은 그대로)."""
    body = textwrap.indent(_home_script(database), "    ")
    return f"""
import streamlit as st

import capa_simulation.components.edit_file_tail as edit_file_tail
import capa_simulation.components.home_summary_workbook as home_summary_workbook
import capa_simulation.components.sheet_download as sheet_download

_original_download = st.download_button
_original_unsaved = edit_file_tail.has_unsaved_scenario_changes
_original_workbook = home_summary_workbook.home_summary_workbook
_original_period_rows = sheet_download.scenario_period_rows


def _spy_download(label, *args, **kwargs):
    captured = dict(st.session_state.get("captured_downloads", {{}}))
    captured[kwargs.get("key")] = {{"file_name": kwargs.get("file_name"), "label": label}}
    st.session_state["captured_downloads"] = captured
    return _original_download(label, *args, **kwargs)


def _spy_workbook(request):
    st.session_state["workbook_builds"] = st.session_state.get("workbook_builds", 0) + 1
    return _original_workbook(request)


def _spy_period_rows(**kwargs):
    rows = _original_period_rows(**kwargs)
    tag = st.session_state.get("spy_heading_tag")
    return rows if tag is None else (*rows, ("시험", tag))


st.download_button = _spy_download
home_summary_workbook.home_summary_workbook = _spy_workbook
sheet_download.scenario_period_rows = _spy_period_rows
if {unsaved!r}:
    edit_file_tail.has_unsaved_scenario_changes = lambda: True
try:
{body}
finally:
    st.download_button = _original_download
    home_summary_workbook.home_summary_workbook = _original_workbook
    sheet_download.scenario_period_rows = _original_period_rows
    edit_file_tail.has_unsaved_scenario_changes = _original_unsaved
"""


def _title_slot(app: AppTest) -> object:
    """「Capa LOB 현황」 제목 줄 끝 엑셀 칸(범례 뒤 — CSV 짝이 없어 메뉴 없이 그 칸만)."""
    row = _keyed(app.main, "lob_title_row")
    assert row is not None
    slot = _children(row)[-1]
    assert str(slot.proto.id).endswith(f"-{HOME_SUMMARY_MENU_KEY}")  # type: ignore[attr-defined]
    return slot


def test_the_make_button_builds_on_press_and_the_download_takes_its_place(
    seeded_database: Path,
) -> None:
    """평소 HOME 회차는 통을 짓지 않는다 — 제목 줄 끝 칸에 첫 걸음 「요약 엑셀 만들기」 만
    선다. 누른 회차에 바로 지어 같은 칸에 「요약 엑셀」(파일 이름은 조회기간 첫 달 · 끝 달, 저장
    안 한 고침이면 `_unsaved`)이 서고, 같은 조건의 다음 회차는 다시 짓지 않는다. 조건이 바뀌면
    (그림 조건이 그대로인 조건 줄만이어도) 다시 첫 걸음이고, 돌아오면 기억한 통이 다시 선다."""
    app = AppTest.from_string(_spied_home_script(seeded_database), default_timeout=300).run()
    assert not list(app.exception), [element.message for element in app.exception]
    slot = _title_slot(app)
    assert _keys_of(slot, "button") == [HOME_SUMMARY_MAKE_KEY]
    assert _keys_of(slot, "download_button") == []
    assert app.button(key=HOME_SUMMARY_MAKE_KEY).label == HOME_SUMMARY_MAKE_LABEL
    assert "workbook_builds" not in app.session_state
    assert HOME_SUMMARY_SHEET_MEMO_KEY not in app.session_state

    app.button(key=HOME_SUMMARY_MAKE_KEY).click().run()
    assert not list(app.exception), [element.message for element in app.exception]
    assert app.session_state["workbook_builds"] == 1
    slot = _title_slot(app)
    assert _keys_of(slot, "download_button") == [HOME_SUMMARY_XLSX_KEY]
    assert _keys_of(slot, "button") == []
    conditions = app.session_state[HOME_DRAWN_CONDITIONS_KEY]
    captured = app.session_state["captured_downloads"][HOME_SUMMARY_XLSX_KEY]
    assert captured == {
        "file_name": home_summary_file_name(conditions.start_month, conditions.end_month),
        "label": HOME_SUMMARY_DOWNLOAD_LABEL,
    }
    memo = app.session_state[HOME_SUMMARY_SHEET_MEMO_KEY]
    assert len(memo) == 1
    sheets = read_workbook(memo[0][1])
    assert list(sheets)[0] == LOB_SHEET
    assert COMPARISON_SHEET not in sheets
    assert sheets[LOB_SHEET].cells[(0, 0)].value == "Capa LOB 현황"
    heading = [
        sheets[LOB_SHEET].cells[(row, 0)].value
        for row in range(1, 10)
        if (row, 0) in sheets[LOB_SHEET].cells
    ]
    assert heading[:8] == [
        "시나리오",
        "조회기간",
        "공정 필터",
        "주요공정 프리셋",
        "표시 조건",
        "제품별 비중 단위",
        "판정 기준",
        "만든 시각",
    ]
    # 어느 칩과도 같지 않은 리비전(내장 시드)은 주의 줄(굵은 이름)에 「슬롯 밖」 — 칠한 칩 글은
    # 정체 표지라 조건 줄 몫이다.
    assert sheets[LOB_SHEET].row(9)[:2] == ["주요 Case", "슬롯 밖"]
    assert sheets[LOB_SHEET].cells[(9, 0)].bold

    app.run()
    assert not list(app.exception)
    assert app.session_state["workbook_builds"] == 1
    assert app.session_state[HOME_SUMMARY_SHEET_MEMO_KEY][0][1] is memo[0][1]
    assert _keys_of(_title_slot(app), "download_button") == [HOME_SUMMARY_XLSX_KEY]

    # 키는 그림 조건만이 아니라 전부(Capa 요약 글 · 조건 줄 · 주의 줄)를 견준다.
    app.session_state["spy_heading_tag"] = "B"
    app.run()
    assert not list(app.exception), [element.message for element in app.exception]
    assert app.session_state["workbook_builds"] == 1
    assert _keys_of(_title_slot(app), "button") == [HOME_SUMMARY_MAKE_KEY]
    app.session_state["spy_heading_tag"] = None
    app.run()
    assert app.session_state["workbook_builds"] == 1
    assert _keys_of(_title_slot(app), "download_button") == [HOME_SUMMARY_XLSX_KEY]

    app.session_state[EDP_TOGGLE_KEY] = not conditions.include_edp
    app.run()
    assert not list(app.exception), [element.message for element in app.exception]
    assert app.session_state["workbook_builds"] == 1
    slot = _title_slot(app)
    assert _keys_of(slot, "button") == [HOME_SUMMARY_MAKE_KEY]
    assert _keys_of(slot, "download_button") == []

    unsaved = AppTest.from_string(
        _spied_home_script(seeded_database, unsaved=True), default_timeout=300
    ).run()
    assert not list(unsaved.exception)
    unsaved.button(key=HOME_SUMMARY_MAKE_KEY).click().run()
    assert not list(unsaved.exception)
    assert unsaved.session_state["captured_downloads"][HOME_SUMMARY_XLSX_KEY]["file_name"] == (
        home_summary_file_name(conditions.start_month, conditions.end_month).replace(
            ".xlsx", "_unsaved.xlsx"
        )
    )


def test_no_workbook_is_built_while_the_settings_popup_is_open(seeded_database: Path) -> None:
    """「HOME 설정」 팝업이 열린 회차에는 통을 짓지 않는다 — 본문이 모달 뒤다. 그린 조건으로 기억한
    통이 있으면 그것으로 단추 자리를 지키고(팝업 안 저장이 앱 전체 회차를 돌려도 제목 줄이 그대로),
    없으면 첫 걸음 단추가 그 자리다. 팝업을 닫는 회차도 짓지 않는다(누를 때 짓는다)."""
    app = AppTest.from_string(_home_script(seeded_database), default_timeout=300).run()
    assert not list(app.exception)
    app.button(key=HOME_SUMMARY_MAKE_KEY).click().run()
    assert not list(app.exception)
    memo = app.session_state[HOME_SUMMARY_SHEET_MEMO_KEY]
    app = _open_settings(app)
    # 팝업을 연 회차는 호스트만 돈다 — AppTest 는 앱 전체로 돌린다(팝업 칸이 열려 있다).
    assert app.session_state[HOME_DIALOG_KEY] == "settings"
    app.run()
    assert app.session_state[HOME_SUMMARY_SHEET_MEMO_KEY] == memo
    kept = [item for item in app.download_button if item.key == HOME_SUMMARY_XLSX_KEY]
    assert len(kept) == 1
    # 팝업이 열린 채 조건이 바뀐 회차(팝업 안 저장 꼴 — 그린 조건 ≠ 지금 조건)도 짓지 않고 그린
    # 조건의 통을 넘긴다.
    drawn = app.session_state[HOME_DRAWN_CONDITIONS_KEY]
    app.session_state[EDP_TOGGLE_KEY] = not drawn.include_edp
    app.run()
    assert not list(app.exception), [element.message for element in app.exception]
    assert app.session_state[HOME_DRAWN_CONDITIONS_KEY] == drawn
    assert app.session_state[HOME_SUMMARY_SHEET_MEMO_KEY] == memo
    kept = [item for item in app.download_button if item.key == HOME_SUMMARY_XLSX_KEY]
    assert len(kept) == 1

    del app.session_state[HOME_SUMMARY_SHEET_MEMO_KEY]
    app.run()
    assert HOME_SUMMARY_SHEET_MEMO_KEY not in app.session_state
    assert [item for item in app.download_button if item.key == HOME_SUMMARY_XLSX_KEY] == []
    assert [item.key for item in app.button if item.key == HOME_SUMMARY_MAKE_KEY] == [
        HOME_SUMMARY_MAKE_KEY
    ]
    app = _close_settings(app)
    assert HOME_SUMMARY_SHEET_MEMO_KEY not in app.session_state
    assert [item.key for item in app.button if item.key == HOME_SUMMARY_MAKE_KEY] == [
        HOME_SUMMARY_MAKE_KEY
    ]
