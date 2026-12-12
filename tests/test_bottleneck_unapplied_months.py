# Purpose: 가용 0 · 확보율 0 인 (달, 공정)이 그 달 B/N 순위에서만 빠지고 HOME 이 서는지 본다.

"""그 달 미적용 공정 — LOB B/N 순위에서만 뺀다.

가용대수가 없어 확보율이 0% 로 나온 (달, 공정)은 그 달 그 공정이 아직 적용되지 않은 것으로 보고 HOME
Capa LOB 의 B/N 순위(Top 1 · Top 5 · 상세 B/N · 요약 엑셀 · 입장 화면 Summary)에서 그 달에만 뺀다.
세 조건(가용대수 0 · 소요대수 > 0 · 순위에 드는 확보율 0)이 모두 맞을 때만이고, 공정별 확보율 표는
0% 그대로다. 합성 표본 · 내장 시드에는 그런 줄이 없어 내장 시드 리비전의 가용대수를 0 으로 고친
리비전을 공식으로 내 화면까지 붙든다.
"""

from __future__ import annotations

import re
import textwrap
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from test_home_page import _home_script, _key_process_cell
from xlsx_read import read_workbook

from capa_simulation.components.home_bottleneck_figures import build_bottleneck_detail_figures
from capa_simulation.components.home_lob_figures import build_lob_summary_figures
from capa_simulation.components.home_preference import HOME_SUMMARY_MAKE_KEY
from capa_simulation.components.home_rendering import HOME_DRAWN_CONDITIONS_KEY
from capa_simulation.components.home_summary_workbook import CAPA_LABEL, LOB_SHEET
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.home_state import HOME_SUMMARY_SHEET_MEMO_KEY
from capa_simulation.services.advance_load import (
    apply_advance_to_securement,
    build_advance_load_ratio,
)
from capa_simulation.services.dashboard import (
    build_bottleneck_capacity,
    build_monthly_bottleneck_details_from_ranking,
    build_monthly_bottleneck_ranking,
    build_monthly_bottleneck_top5_from_ranking,
    build_monthly_bottlenecks_from_ranking,
    build_production_lob_summary,
    unapplied_process_months,
)
from capa_simulation.services.execution_capacity import apply_execution_adjustment
from capa_simulation.services.official_summary import build_official_summary
from capa_simulation.services.securement_rate import (
    calculate_securement_rate,
    securement_rate_to_month_table,
)
from capa_simulation.services.securement_threshold import SecurementThresholds

COLUMNS = ["생산계획년월", "공정", "확보율", "가용대수", "소요대수"]
MONTHS = [202601, 202602, 202603]
LABELS = ["26.01", "26.02", "26.03"]
THRESHOLDS = SecurementThresholds(1.1, 1.0)

# 26.01 DEMO_A 는 가용 0 이라 그 달 순위에서 빠지고 DEMO_B 가 B/N 이다. 26.02 의 DEMO_A 는 가용이
# 있어 그대로 B/N 이다(같은 공정 다른 달). 26.03 은 모든 공정이 가용 0 이라 그 달 B/N 이 없다.
ROWS = [
    (202601, "DEMO_A", 0.0, 0.0, 3.0),
    (202601, "DEMO_B", 0.9, 9.0, 10.0),
    (202601, "DEMO_C", 1.2, 12.0, 10.0),
    (202602, "DEMO_A", 0.8, 8.0, 10.0),
    (202602, "DEMO_B", 0.9, 9.0, 10.0),
    (202602, "DEMO_C", 1.2, 12.0, 10.0),
    (202603, "DEMO_A", 0.0, 0.0, 2.0),
    (202603, "DEMO_B", 0.0, 0.0, 1.0),
    (202603, "DEMO_C", 0.0, 0.0, 4.0),
]


def _rates(rows: list[tuple[int, str, float, float, float]] = ROWS) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=COLUMNS)


def _density() -> pd.DataFrame:
    return pd.DataFrame({"생산계획년월": MONTHS, "년월": LABELS, "부하량": [10.0, 20.0, 30.0]})


def _wafer() -> pd.DataFrame:
    return pd.DataFrame(
        {"생산계획년월": MONTHS, "년월": LABELS, "Wafer 부하량": [1_000.0, 2_000.0, 3_000.0]}
    )


def _top1(rates: pd.DataFrame) -> dict[int, tuple[str, float]]:
    top = build_monthly_bottlenecks_from_ranking(build_monthly_bottleneck_ranking(rates))
    return {
        int(month): (str(process), float(rate))
        for month, process, rate in top[["생산계획년월", "공정", "확보율"]].itertuples(index=False)
    }


def test_a_month_drops_only_its_zero_rate_unavailable_processes() -> None:
    ranking = build_monthly_bottleneck_ranking(_rates())

    assert _top1(_rates()) == {202601: ("DEMO_B", 0.9), 202602: ("DEMO_A", 0.8)}
    # 26.01 은 남은 두 공정이 1 · 2 위로 다시 매겨지고, 같은 공정 DEMO_A 는 26.02 에 그대로 든다.
    by_month = {
        int(str(month)): list(group.sort_values("순위")["공정"])
        for month, group in ranking.groupby("생산계획년월")
    }
    assert by_month == {202601: ["DEMO_B", "DEMO_C"], 202602: ["DEMO_A", "DEMO_B", "DEMO_C"]}
    assert ranking.loc[ranking["생산계획년월"].eq(202601), "순위"].tolist() == [1, 2]


@pytest.mark.parametrize(
    ("row", "case"),
    [
        ((202601, "DEMO_A", 0.0, 4.0, 3.0), "가용대수가 있는데 보정으로 0"),
        ((202601, "DEMO_A", 0.0, 0.0, 0.0), "소요대수 0"),
        ((202601, "DEMO_A", 0.05, 0.0, 3.0), "보정으로 0 이 아님"),
        ((202601, "DEMO_A", 0.0, float("nan"), float("nan")), "대수가 빈 과거 구간 줄"),
    ],
)
def test_a_row_missing_any_of_the_three_conditions_stays_in(
    row: tuple[int, str, float, float, float], case: str
) -> None:
    rates = _rates([row, (202601, "DEMO_B", 0.9, 9.0, 10.0)])

    assert _top1(rates)[202601] == ("DEMO_A", row[2]), case


def test_a_frame_without_equipment_columns_drops_nothing() -> None:
    rates = _rates()[["생산계획년월", "공정", "확보율"]]

    assert not unapplied_process_months(rates).any()
    ranking = build_monthly_bottleneck_ranking(rates)
    assert len(ranking) == len(rates)
    assert _top1(rates)[202603] == ("DEMO_A", 0.0)


def test_nullable_equipment_columns_are_read_as_kept() -> None:
    """과거 구간을 합친 프레임은 대수 칸이 `pd.NA` 일 수 있다 — 빠짐 판정이 그 줄에서 멈추지
    않는다."""
    rates = _rates()
    rates["가용대수"] = rates["가용대수"].astype("Float64")
    rates.loc[rates["생산계획년월"].eq(202602), "가용대수"] = pd.NA

    assert _top1(rates) == {202601: ("DEMO_B", 0.9), 202602: ("DEMO_A", 0.8)}


def test_the_rule_reads_the_rate_after_adjustment_and_advance() -> None:
    """앱과 같은 길 — 가용 ÷ 소요 → 확보율 보정 → 선행 B/O — 뒤의 확보율로 가른다."""
    available = pd.DataFrame(
        {
            "생산계획년월": [202601, 202601, 202602, 202602],
            "공정": ["DEMO_A", "DEMO_B", "DEMO_A", "DEMO_B"],
            "가용대수": [0.0, 9.0, 0.0, 9.0],
        }
    )
    required = pd.DataFrame(
        {
            "생산계획년월": [202601, 202601, 202602, 202602],
            "공정": ["DEMO_A", "DEMO_B", "DEMO_A", "DEMO_B"],
            "소요대수": [3.0, 10.0, 3.0, 10.0],
        }
    )
    securement = calculate_securement_rate(available, required)
    # 26.02 DEMO_A 에만 +10% 보정 — 0% 가 10% 가 되어 그 달 B/N 으로 남는다. 26.01 DEMO_A 는 0%
    # 그대로다.
    adjusted = apply_execution_adjustment(
        securement,
        pd.DataFrame(
            {"생산계획년월": [202602], "공정": ["DEMO_A"], "증감 확보율": [10.0], "비고": ["합성"]}
        ),
    )
    density = pd.DataFrame({"생산계획년월": [202601, 202602], "부하량": [10.0, 10.0]})
    ratio = build_advance_load_ratio(
        density, pd.DataFrame({"생산계획년월": [202601], "선행 물량": [5.0]})
    )
    advanced = apply_advance_to_securement(adjusted, ratio, processes=("DEMO_A", "DEMO_B"))

    top = _top1(advanced)
    assert top[202601][0] == "DEMO_B"
    assert top[202602][0] == "DEMO_A"
    assert top[202602][1] == pytest.approx(0.1)
    # 공정별 확보율 표는 이 순위를 거치지 않는다 — 26.01 DEMO_A 의 0% 가 그대로 보인다.
    table = securement_rate_to_month_table(securement)
    assert table.loc[table["공정"].eq("DEMO_A"), "202601"].tolist() == [0.0]


def test_a_month_without_any_bottleneck_draws_blank_through_every_builder() -> None:
    """모든 공정이 빠진 달 — LOB 요약 · B/N Capa · Top 5 · 상세 B/N · 그림 · Summary 가 빈 달로
    선다."""
    ranking = build_monthly_bottleneck_ranking(_rates())
    monthly = build_monthly_bottlenecks_from_ranking(ranking)
    density, wafer = _density(), _wafer()

    summary = build_production_lob_summary(density, wafer, monthly)
    capacity = build_bottleneck_capacity(density, monthly)
    top5 = build_monthly_bottleneck_top5_from_ranking(ranking, density, monthly_wafer=wafer)
    details = build_monthly_bottleneck_details_from_ranking(ranking, wafer, rank_limit=5)

    blank = summary.set_index("생산계획년월").loc[202603]
    assert pd.isna(blank["확보율"]) and pd.isna(blank["Wafer Capa"])
    assert blank["부하량"] == 30.0 and blank["Wafer 부하량"] == 3_000.0
    assert pd.isna(capacity.set_index("생산계획년월").loc[202603, "B/N Capa"])
    assert 202603 not in set(top5["생산계획년월"])
    assert 202603 not in set(details["생산계획년월"])

    # 표시명이 있는 화면 — 빈 달 B/N 막대 풍선 자료(customdata)의 공정 칸에 결측 글자가 새지 않는다.
    labels = ProcessLabels(version=1, labels={"DEMO_A": "DEMO_Alpha"})
    figures = build_lob_summary_figures(
        monthly_density=density,
        monthly_top5=top5,
        bottleneck_capacity=capacity,
        lob_summary=summary,
        month_labels=LABELS,
        thresholds=THRESHOLDS,
        process_labels=labels,
    )
    figures += build_bottleneck_detail_figures(
        monthly_bottleneck_details=details,
        month_labels=LABELS,
        thresholds=THRESHOLDS,
        process_labels=labels,
    )
    for figure in figures:
        texts = _figure_texts(figure)
        assert texts and not [text for text in texts if NAN.search(text)]

    official = build_official_summary(
        months=MONTHS,
        monthly_density=density,
        monthly_wafer=wafer,
        securement_rate=_rates(),
        product_volume=pd.DataFrame(
            columns=["생산계획년월", "제품정보", "Wafer 부하량", "생산수량", "과거"]
        ),
        slot_volume=pd.DataFrame(
            columns=["생산계획년월", "제품정보", "Wafer 부하량", "생산수량", "과거"]
        ),
        display_order=None,
        included_processes=["DEMO_A", "DEMO_B", "DEMO_C"],
        thresholds=THRESHOLDS,
    )
    first, second, third = official.bottlenecks
    assert first is not None and (first.process, first.available) == ("DEMO_B", 9.0)
    assert second is not None and second.process == "DEMO_A"
    assert third is None


# ------------------------------------------------------------------ HOME 화면

# 내장 시드의 B/N 은 달마다 DEMO_Wafer_Inspect 다. 26.03 은 그 공정만, 26.05 는 세 공정 모두 가용
# 0 으로 고친 리비전을 공식으로 낸다. 26.04 는 그대로다(같은 공정 다른 달).
BOTTLENECK = "DEMO_Wafer_Inspect"
SEED_PROCESSES = ("DEMO_Chip_Attach", "DEMO_Final_Test", BOTTLENECK)


def _publish_zero_available(database_path: Path) -> None:
    from capa_simulation.persistence.cache import (
        clear_global_execution_capacity_cache,
        clear_global_key_process_cache,
        load_scenario_snapshot,
    )
    from capa_simulation.persistence.models import ScenarioCreate
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    repository = DuckDBScenarioRepository(database_path)
    official = repository.latest_official_release()
    assert official is not None
    snapshot = load_scenario_snapshot(str(database_path), official.revision_id)
    tables = dict(snapshot.tables)
    available = tables["RQ_EQP_AVBL"].copy()
    month = pd.to_numeric(available["생산계획년월"])
    zero = (month.eq(202603) & available["공정"].eq(BOTTLENECK)) | month.eq(202605)
    assert int(zero.sum()) == 4
    available.loc[zero, "가용대수"] = 0.0
    tables["RQ_EQP_AVBL"] = available
    created = repository.create_scenario(
        ScenarioCreate(
            scenario_name="DEMO 가용 0 달",
            source_simulation_code="DEMO-ZERO-AVBL",
            source_simulation_name="DEMO 가용 0 달",
            source_type="DUCKDB_SCENARIO_CLONE",
            pipeline_version="duckdb-rq-snapshot-v3",
        ),
        tables,
        snapshot.preset,
    )
    repository.publish_official_revision(
        str(created.scenario.scenario_id),
        str(created.revision.revision_id),
        release_name="DEMO 가용 0 달",
    )
    repository.replace_global_key_process_presets([("DEMO 그룹", [BOTTLENECK])], source="테스트")
    # 26.03 DEMO_Wafer_Inspect 에 +10% · 26.04 DEMO_Wafer_Inspect 에 크게 빼서 0 으로 — 보정 토글을
    # 켠 화면에서만 걸린다.
    repository.replace_global_execution_capacity(
        pd.DataFrame(
            {
                "생산계획년월": [202603, 202604],
                "공정": [BOTTLENECK, BOTTLENECK],
                "증감 확보율": [10.0, -99_999.0],
                "비고": ["합성", "합성"],
            }
        ),
        source="테스트",
    )
    # 화면 저장 길처럼 두 공용 프로필 칸을 비운다 — 앞 회차가 읽어 둔 빈 프로필을 쓰지 않게.
    clear_global_key_process_cache()
    clear_global_execution_capacity_cache()


def _spied(database_path: Path) -> str:
    """HOME 시험 스크립트에 LOB · 상세 B/N 그림 입력 엿보기를 두른다."""
    return (
        """
import streamlit as st

import capa_simulation.components.home_figures as home_figures

_original_lob = home_figures.build_lob_summary_figures
_original_detail = home_figures.build_bottleneck_detail_figures


def _lob_spy(**kwargs):
    st.session_state["seen_lob"] = kwargs
    return _original_lob(**kwargs)


def _detail_spy(**kwargs):
    st.session_state["seen_detail"] = kwargs
    return _original_detail(**kwargs)


home_figures.build_lob_summary_figures = _lob_spy
home_figures.build_bottleneck_detail_figures = _detail_spy
try:
"""
        + textwrap.indent(_home_script(database_path), "    ")
        + """
finally:
    home_figures.build_lob_summary_figures = _original_lob
    home_figures.build_bottleneck_detail_figures = _original_detail
"""
    )


# `<NA>` 는 앞뒤가 글자 칸이 아니라 `\b` 로 묶으면 잡히지 않는다.
NAN = re.compile(r"\b(?:nan|NaN|None)\b|<NA>")


def _figure_texts(figure: Any) -> list[str]:
    """그림이 화면에 쓰는 글 — trace 의 글 · 풍선 · customdata 와 표지(annotation)."""
    texts: list[str] = []

    def collect(value: Any) -> None:
        if hasattr(value, "tolist"):
            value = value.tolist()
        if isinstance(value, str):
            texts.append(value)
        elif isinstance(value, (list, tuple)):
            for item in value:
                collect(item)

    for trace in figure.data:
        for name in ("text", "hovertext", "customdata", "texttemplate"):
            collect(getattr(trace, name, None))
    for annotation in figure.layout.annotations or ():
        collect(annotation.text)
    return texts


def _bottlenecks(app: AppTest) -> dict[int, tuple[Any, Any]]:
    capacity = app.session_state["seen_lob"]["bottleneck_capacity"]
    return {
        int(month): (process, rate)
        for month, process, rate in capacity[["생산계획년월", "공정", "확보율"]].itertuples(
            index=False
        )
    }


def test_home_leaves_the_unapplied_month_out_of_every_lob_view(tmp_path: Path) -> None:
    from capa_simulation.services.simulation_cache import shared_home_figure_store

    database_path = tmp_path / "scenario.duckdb"
    AppTest.from_string(_home_script(database_path), default_timeout=300).run()
    _publish_zero_available(database_path)
    # 같은 프로세스의 앞 시험이 같은 키로 남긴 그림이 있으면 그림 입력을 만들지 않는다.
    shared_home_figure_store.clear()

    app = AppTest.from_string(_spied(database_path), default_timeout=300).run()
    assert not list(app.exception), [element.message for element in app.exception]

    bottlenecks = _bottlenecks(app)
    # 26.03 은 B/N 공정이 빠져 다음 낮은 공정이, 26.04 는 그대로 DEMO_Wafer_Inspect 다.
    assert bottlenecks[202603][0] == "DEMO_Chip_Attach"
    assert bottlenecks[202604][0] == BOTTLENECK
    # 26.05 는 모든 공정이 빠져 B/N 이 없다 — 그 달은 빈 칸으로 그려진다.
    assert pd.isna(bottlenecks[202605][0]) and pd.isna(bottlenecks[202605][1])
    summary = app.session_state["seen_lob"]["lob_summary"].set_index("생산계획년월")
    assert pd.isna(summary.loc[202605, "Wafer Capa"])
    assert summary.loc[202605, "부하량"] > 0
    top5 = app.session_state["seen_lob"]["monthly_top5"]
    assert 202605 not in set(top5["생산계획년월"])
    assert BOTTLENECK not in set(top5.loc[top5["생산계획년월"].eq(202603), "공정"])
    assert set(top5.loc[top5["생산계획년월"].eq(202604), "공정"]) == set(SEED_PROCESSES)
    details = app.session_state["seen_detail"]["monthly_bottleneck_details"]
    assert 202605 not in set(details["생산계획년월"])
    assert BOTTLENECK not in set(details.loc[details["생산계획년월"].eq(202603), "공정"])
    # 빈 달을 그린 그림 글(막대 글 · 풍선 · 표지)에 결측이 글자로 새지 않는다.
    for key in ("production_lob_labels", "production_lob_months", "bottleneck_detail_months"):
        texts = _figure_texts(app.session_state["spy_figures"][key])
        leaked = [text for text in texts if NAN.search(text)]
        assert texts and not leaked, (key, leaked[:5])
    # 공정별 화면(주요공정 확보율)은 0% 그대로다.
    assert _key_process_cell(app, "26.03")[2] == "0.0%"
    assert _key_process_cell(app, "26.05")[2] == "0.0%"

    # 요약 엑셀도 같은 프레임 — 빈 달은 B/N 공정 칸이 비고 짓기가 멈추지 않는다.
    app.button(key=HOME_SUMMARY_MAKE_KEY).click().run()
    assert not list(app.exception), [element.message for element in app.exception]
    sheet = read_workbook(app.session_state[HOME_SUMMARY_SHEET_MEMO_KEY][0][1])[LOB_SHEET]
    (name_row,) = [
        row
        for row in sorted({row for row, _ in sheet.cells})
        if (cell := sheet.cells.get((row, 1))) is not None and cell.value == "B/N 공정"
    ]
    # 값 칸은 셋째 칸부터 HOME 월 축(연간 Total 칸 포함) 차례다.
    labels = list(app.session_state[HOME_DRAWN_CONDITIONS_KEY].month_labels)

    def value_of(row: int, label: str) -> object:
        cell = sheet.cells.get((row, 2 + labels.index(label)))
        return None if cell is None else cell.value

    assert value_of(name_row, "26.03") == "DEMO_Chip_Attach"
    assert value_of(name_row, "26.04") == BOTTLENECK
    # 빈 달은 B/N 공정 · 확보율 · B/N Capa 칸이 모두 빈칸이다(「nan」 글자가 찍히지 않는다).
    (capa_row,) = [
        row
        for row in sorted({row for row, _ in sheet.cells})
        if row > name_row
        and (cell := sheet.cells.get((row, 1))) is not None
        and cell.value == CAPA_LABEL
    ][:1]
    for row in (name_row, name_row + 1, capa_row):
        assert value_of(row, "26.05") in (None, ""), row
    assert value_of(name_row + 1, "26.04") not in (None, "")

    # 확보율 보정을 켜면 보정 뒤 확보율로 다시 가른다 — 26.03 은 10% 가 되어 다시 B/N 이고, 가용이
    # 있는데 보정으로 0 이 된 26.04 는 0% 로 그대로 B/N 이다. 그림 키(보정 프로필 판)가 바뀌어 옛
    # 그림을 쓰지 않는다.
    app.session_state["home_show_execution"] = True
    app.run()
    assert not list(app.exception), [element.message for element in app.exception]
    bottlenecks = _bottlenecks(app)
    assert bottlenecks[202603] == (BOTTLENECK, pytest.approx(0.1))
    assert bottlenecks[202604] == (BOTTLENECK, 0.0)
    assert pd.isna(bottlenecks[202605][0])
