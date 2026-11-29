# Purpose: HOME 요약 엑셀의 시트 · 값(화면 프레임 글) · 조건 줄 · 파일 이름 · 단추 자리를 본다.

"""HOME 요약 엑셀(`components/home_summary_workbook.py`).

통은 화면 그림과 같은 함수(`lob_table_texts` · `plan_detail_month_cells` · 풍선 글 도우미 ·
`plan_comparison_rows`)가 지은 글을 되읽은 숫자 셀이다 — 시험은 그 함수의 글과 칸 값을 맞댄다. 단추
자리(「Capa LOB 현황」 제목 줄 오른쪽 끝) · 「HOME 설정」 팝업 회차 · 파일 이름은 HOME AppTest 로
본다.
"""

from __future__ import annotations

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
from xlsx_read import ReadSheet, read_workbook

from capa_simulation.components.home_figure_common import _capacity_color
from capa_simulation.components.home_lob_figures import (
    build_lob_summary_figures,
    lob_table_texts,
)
from capa_simulation.components.home_plan_detail_figures import plan_detail_month_cells
from capa_simulation.components.home_preference import HOME_SUMMARY_MENU_KEY
from capa_simulation.components.home_rendering import HOME_DRAWN_CONDITIONS_KEY
from capa_simulation.components.home_summary_workbook import (
    BOTTLENECK_SHEET,
    COMPARISON_SHEET,
    KEY_PROCESS_SHEET,
    LOB_SHEET,
    PAST_BAND_TEXT,
    PLAN_DETAIL_SHEET,
    HomeSummaryRequest,
    LobTables,
    PlanDetailTables,
    home_summary_file_name,
    home_summary_workbook,
    lob_summary_sheet,
)
from capa_simulation.components.plan_comparison_dumbbell import plan_comparison_rows
from capa_simulation.components.process_capa_workbook import screen_number
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.design import theme, tokens
from capa_simulation.home_state import HOME_SUMMARY_SHEET_MEMO_KEY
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


def _screen_values(texts: list[str]) -> list[object]:
    """화면 글 → 칸 값(빈 글 · 0 은 빈칸)."""
    values: list[object] = []
    for text in texts:
        number = screen_number(text) if text else None
        values.append(None if number is None or number[0] == 0 else number[0])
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
    """값 표 세 줄은 그림이 적는 글(`lob_table_texts`)을 되읽은 값 — 화면 자릿수로 반올림, 0 은
    빈칸."""
    request = _request()
    sheet = _sheets(request)[LOB_SHEET]
    texts = lob_table_texts(request.lob.lob_summary, list(LABELS))
    for label, expected in (
        ("Density (억Gb)", texts.density),
        ("Wafer 계획", texts.wafer_plan),
        ("Wafer Capa", texts.wafer_capa),
    ):
        row = _row_of(sheet, 0, label)
        assert _month_values(sheet, row) == _screen_values(expected), label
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
    second = _row_of(sheet, 0, "Top 2")
    zero_rate = sheet.cells[(second + 1, 3)]
    assert zero_rate.value == 0 and zero_rate.number_format == "#,##0.0%"
    # 수량 0 은 빈칸이다(Wafer Capa 0).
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
    assert sheet.freeze == (header + 1, 2)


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


def test_chart_hooks_point_at_the_density_and_capa_rows() -> None:
    """차트 자리 — Density · B/N Capa 줄, 제품별 수량 줄, 연간 Total 을 뺀 달 열, 표 아래 빈 줄."""
    request = _request(month_labels=(*LABELS, "26년"), year_total_labels=("26년",))
    with theme.pinned_mode("light"):
        sheet, hooks = lob_summary_sheet(request)
    assert sheet.rows[hooks.density_row][0].value == "Density (억Gb)"  # type: ignore[union-attr]
    assert sheet.rows[hooks.capa_row][1].value == "B/N Capa (억Gb)"  # type: ignore[union-attr]
    assert [sheet.rows[row][1].value for row in hooks.amount_rows] == ["DEMO_A", "기타"]  # type: ignore[union-attr]
    assert hooks.month_columns == (2, 3, 4, 5)
    assert hooks.anchor_row == len(sheet.rows) + 1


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


def _download_keys(block: object) -> list[str]:
    keys: list[str] = []
    for child in _children(block):
        if getattr(child, "type", None) == "download_button":
            keys.append(str(child.key))  # type: ignore[attr-defined]
        else:
            keys += _download_keys(child)
    return keys


def _spied_home_script(database: Path, *, unsaved: bool = False) -> str:
    """HOME 시험 스크립트(`test_home_page._home_script`)에 내려받기 단추 인자 엿보기를 두른다 —
    `unsaved` 면 저장 안 한 기준 정보 · 생산 계획 고침이 있는 회차(파일 이름 꼬리)."""
    body = textwrap.indent(_home_script(database), "    ")
    return f"""
import streamlit as st

import capa_simulation.components.edit_file_tail as edit_file_tail

_original_download = st.download_button
_original_unsaved = edit_file_tail.has_unsaved_scenario_changes


def _spy_download(label, *args, **kwargs):
    captured = dict(st.session_state.get("captured_downloads", {{}}))
    captured[kwargs.get("key")] = {{"file_name": kwargs.get("file_name"), "label": label}}
    st.session_state["captured_downloads"] = captured
    return _original_download(label, *args, **kwargs)


st.download_button = _spy_download
if {unsaved!r}:
    edit_file_tail.has_unsaved_scenario_changes = lambda: True
try:
{body}
finally:
    st.download_button = _original_download
    edit_file_tail.has_unsaved_scenario_changes = _original_unsaved
"""


def test_the_button_sits_at_the_end_of_the_lob_title_row(seeded_database: Path) -> None:
    """단추는 「Capa LOB 현황」 제목 줄 안 범례 뒤 하나(메뉴 없이 엑셀 칸 — CSV 짝 없음)이고 파일
    이름은 조회기간 첫 달 · 끝 달이다(저장 안 한 고침이 있으면 `_unsaved`). 통은 조건 키로 세션에
    기억해 같은 조건의 다음 회차는 다시 짓지 않는다."""
    app = AppTest.from_string(_spied_home_script(seeded_database), default_timeout=300).run()
    assert not list(app.exception), [element.message for element in app.exception]
    row = _keyed(app.main, "lob_title_row")
    assert row is not None
    assert _download_keys(row) == [HOME_SUMMARY_XLSX_KEY]
    children = _children(row)
    assert str(children[-1].proto.id).endswith(f"-{HOME_SUMMARY_MENU_KEY}")  # type: ignore[attr-defined]
    conditions = app.session_state[HOME_DRAWN_CONDITIONS_KEY]
    captured = app.session_state["captured_downloads"][HOME_SUMMARY_XLSX_KEY]
    assert captured == {
        "file_name": home_summary_file_name(conditions.start_month, conditions.end_month),
        "label": "시트 엑셀",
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

    app.run()
    assert app.session_state[HOME_SUMMARY_SHEET_MEMO_KEY][0][1] is memo[0][1]

    unsaved = AppTest.from_string(
        _spied_home_script(seeded_database, unsaved=True), default_timeout=300
    ).run()
    assert not list(unsaved.exception)
    assert unsaved.session_state["captured_downloads"][HOME_SUMMARY_XLSX_KEY]["file_name"] == (
        home_summary_file_name(conditions.start_month, conditions.end_month).replace(
            ".xlsx", "_unsaved.xlsx"
        )
    )


def test_no_workbook_is_built_while_the_settings_popup_is_open(seeded_database: Path) -> None:
    """「HOME 설정」 팝업이 열린 회차에는 통을 짓지 않고 단추도 서지 않는다 — 본문이 모달 뒤다."""
    app = AppTest.from_string(_home_script(seeded_database), default_timeout=300).run()
    assert not list(app.exception)
    del app.session_state[HOME_SUMMARY_SHEET_MEMO_KEY]
    app = _open_settings(app)
    # 팝업을 연 회차는 호스트만 돈다 — AppTest 는 앱 전체로 돌린다(팝업 칸이 열려 있다).
    assert app.session_state[HOME_DIALOG_KEY] == "settings"
    app.run()
    assert HOME_SUMMARY_SHEET_MEMO_KEY not in app.session_state
    assert [item for item in app.download_button if item.key == HOME_SUMMARY_XLSX_KEY] == []
    app = _close_settings(app)
    assert len(app.session_state[HOME_SUMMARY_SHEET_MEMO_KEY]) == 1
