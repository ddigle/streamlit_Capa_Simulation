# Purpose: 개편 공용 KPI 칸 서버 몫(views-19 · 21 · 20)의 판정 · 비교 · 방향 · 꺾은선을 지킨다.

"""공정 Capa 상세 「최저 확보율」 · 제약 시뮬레이션 「기존 제품 최저 확보율」 칸이 새 열쇠
(verdict · compare · spark)로 판정 글자 · 비교(소수 한 자리 %) · 지표별 좋은 방향 · 꺾은선 점을
싣는지 본다. 지문은 이름 · 값 · 회색 줄 · tone 만 보므로(scripts/fp_api.py metrics) 그 넷은
그대로여야 한다.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, constraint_simulation_view
from capa_simulation.api.host import create_host
from capa_simulation.api.process_detail_view import (
    GOOD_DIRECTION,
    VERDICT_WORDS,
    direction_mark,
    kpi_compare,
    kpi_verdict,
    rate_spark,
    signed_percent,
)

VIEW = "/api/v1/views/process-capa-detail"
MINUS = "−"


# --------------------------------------------------------------------------- 순수 함수
def test_signed_percent_is_one_decimal_with_a_true_minus() -> None:
    assert signed_percent(0.9375 - 1.0) == f"{MINUS}6.2%"
    assert signed_percent(0.05) == "+5.0%"
    assert signed_percent(0.00001) == "0.0%"
    assert "%p" not in signed_percent(-0.1)


def test_each_metric_has_a_good_direction_and_the_mark_follows_it() -> None:
    # 지표별 방향 표 — 확보율은 높을수록 좋음, 일수는 낮을수록 좋음.
    assert GOOD_DIRECTION == {"rate": "higher", "days": "lower"}
    # 확보율이 앞 달보다 내려가면 ▼ 와 불리(increase), 오르면 ▲ 와 유리(accent).
    assert direction_mark(-0.0745, GOOD_DIRECTION["rate"]) == ("▼", "increase")
    assert direction_mark(0.02, GOOD_DIRECTION["rate"]) == ("▲", "accent")
    # 일수가 늘면 ▲ 가 불리, 줄면 ▼ 가 유리.
    assert direction_mark(0.03, GOOD_DIRECTION["days"]) == ("▲", "increase")
    assert direction_mark(-0.03, GOOD_DIRECTION["days"]) == ("▼", "accent")
    # 같으면 표지 · tone 없음.
    assert direction_mark(0.0, GOOD_DIRECTION["rate"]) == (None, None)
    # tone 은 판정 3색 낱말을 쓰지 않는다.
    assert {"shortage", "warning", "secure"}.isdisjoint({"increase", "accent"})


def test_verdict_words_and_compare_lines() -> None:
    assert VERDICT_WORDS == {"shortage": "부족", "warning": "경고", "secure": "확보"}
    assert kpi_verdict("shortage") == {"text": "부족", "tone": "shortage"}
    assert kpi_verdict(None) is None
    # 기준 대비 줄은 방향 표지 · tone 이 없다(앞 달 대비만).
    line = kpi_compare("확보 기준 대비", -0.1)
    assert line == {"label": "확보 기준 대비", "value": f"{MINUS}10.0%"}
    line = kpi_compare("앞 달 대비", -0.0745, good="higher")
    assert line["mark"] == "▼" and line["tone"] == "increase" and line["value"] == f"{MINUS}7.5%"


def test_the_sparkline_points_stay_in_the_unit_box_and_carry_only_an_alt_text() -> None:
    spark = rate_spark([(202601, 1.0), (202602, 0.9), (202603, 1.2)], 1.1, alt="달별 확보율")
    assert spark is not None
    assert set(spark) == {"points", "goal", "alt"}
    for x, y in spark["points"]:
        assert 0 <= x <= 1 and 0 <= y <= 1
    # y 는 위가 0 — 가장 높은 달(1.2)이 0, 가장 낮은 달(0.9)이 1.
    assert spark["points"][2][1] == 0.0 and spark["points"][1][1] == 1.0
    assert 0 < spark["goal"] < 1
    assert rate_spark([(202601, 1.0)], 1.1, alt="") is None


# --------------------------------------------------------------------------- 공정 Capa 상세 창구
@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(설비 DB 는 비어 있음)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("kpidb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _kpis(app: Any) -> list[dict[str, Any]]:
    response = http(app, "GET", VIEW)
    assert response.status == 200, response.body
    items: list[dict[str, Any]] = json.loads(response.body)["data"]["blocks"][
        "process_capa_detail/kpis"
    ]["items"]
    return items


def test_the_lowest_rate_kpi_carries_a_verdict_three_comparisons_and_a_sparkline(host: Any) -> None:
    items = _kpis(host)
    lowest = items[0]
    assert lowest["label"] == "최저 확보율"
    verdict = lowest["verdict"]
    # 판정 글자는 색 띠(tone)와 같은 판정 — 부족 = critical · 경고 = attention · 확보 = neutral.
    assert verdict["text"] == VERDICT_WORDS[verdict["tone"]]
    tones = {"shortage": "critical", "warning": "attention", "secure": "neutral"}
    assert tones[verdict["tone"]] == lowest["tone"]
    labels = [line["label"] for line in lowest["compare"]]
    assert labels[-2:] == ["확보 기준 대비", "경고 기준 대비"]
    assert len(labels) <= 3 and set(labels) <= {"앞 달 대비", "확보 기준 대비", "경고 기준 대비"}
    for line in lowest["compare"]:
        assert line["value"] == "0.0%" or line["value"][0] in "+" + MINUS
        assert line["value"].endswith("%") and "." in line["value"]
    if labels[0] == "앞 달 대비":
        first = lowest["compare"][0]
        assert first["mark"] in ("▲", "▼", None)
        assert first["tone"] in ("accent", "increase", None)
    spark = lowest["spark"]
    assert spark is None or (spark["alt"] and spark["points"])
    # 다른 칸에는 새 열쇠가 없다(판정 칸이 아님 — 건수 · 원인 · 대책).
    for item in items[1:]:
        assert "verdict" not in item and "compare" not in item and "spark" not in item


def test_the_fingerprinted_strings_are_the_same_as_without_the_new_keys(host: Any) -> None:
    items = _kpis(host)
    for item in items:
        rest = set(item) - {"verdict", "compare", "spark"}
        assert rest == {"label", "value", "tone", "note", "help"}


# --------------------------------------------------------------------------- 제약 시뮬레이션 요약
def _fake(rate: float | None, month: int | None, target: float, warnings: dict[int, float]) -> Any:
    row = SimpleNamespace(month=month, general_target=target)
    result = SimpleNamespace(
        kpis=SimpleNamespace(lowest_existing_month=month, lowest_existing_rate=rate),
        month=lambda _m: row,
    )
    labels = SimpleNamespace(warning_targets=tuple(warnings.items()))
    return result, labels


def test_the_constraint_lowest_kpi_adds_verdict_and_threshold_gaps() -> None:
    result, labels = _fake(0.98, 202702, 1.10, {202702: 0.995})
    thresholds = SimpleNamespace(warning_for=lambda _m: 1.0)
    extras = constraint_simulation_view._lowest_kpi_extras(result, labels, thresholds)
    assert extras["verdict"] == {"text": "부족", "tone": "shortage"}
    assert [line["label"] for line in extras["compare"]] == ["확보 기준 대비", "경고 기준 대비"]
    assert extras["compare"][0]["value"] == f"{MINUS}12.0%"
    assert extras["compare"][1]["value"] == f"{MINUS}2.0%"
    # 직접 넣은 기준(경고 기준 없음)은 확보 · 부족 두 단계 — 경고 기준 대비가 없다.
    result, labels = _fake(1.12, 202702, 1.10, {})
    extras = constraint_simulation_view._lowest_kpi_extras(result, labels, None)
    assert extras["verdict"] == {"text": "확보", "tone": "secure"}
    assert [line["label"] for line in extras["compare"]] == ["확보 기준 대비"]
    # 값이 없으면 새 열쇠도 없다.
    result, labels = _fake(None, None, 1.10, {})
    assert constraint_simulation_view._lowest_kpi_extras(result, labels, None) == {}
