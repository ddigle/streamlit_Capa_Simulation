# Purpose: 「개조 일정」 요약 확보율 칸의 판정 글자 · 비교 줄(views-19 · L21 D1)을 지킨다.

"""리드 L21 D1 — 「개조 일정」 요약 넷(`constraint_simulation/kpis` — 지문 판 schedule.kpis) 가운데
확보율을 싣는 칸 「개조 달 최저 여유」 에 제약 영향 요약 칸과 같은 꼴의 새 열쇠(verdict ·
compare)를 싣는다(`constraint_schedule_view.tightest_kpi_extras`).

- 판정 글자는 칸 색 띠와 같은 판정 — 칸 tone 이 그 달 개조 뒤 확보율의 두 단계(`secure_after`)라
  「확보」(neutral) · 「부족」(critical).
- 비교 「확보 기준 대비」 는 칸 값과 같은 글(같은 여유 — 반올림으로 겨우 든 달은 0.0%), 「경고 기준
  대비」 는 기준이 HOME 일 때만.
- 지문이 보는 이름 · 값 · 회색 줄 · tone 은 받아 적은 그대로.

순수 함수는 거짓 결과(SimpleNamespace)로, 창구는 합성 표본(FP_SIM_DB · FP_EQ_DB — 지문 도구와 함께
도는 표본, 없으면 건너뜀)으로 본다.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation.api.constraint_schedule_view import TIGHTEST_KPI_ITEM, tightest_kpi_extras
from capa_simulation.services.securement_threshold import SecurementThresholds

# 지문 도구 모듈(fp_today — 「오늘」 얼림)은 scripts/ 에 있다 — 창구 견주기
# (`test_web_constraint_simulation`)와 같은 꼴로 길을 더해, 이 파일이 혼자 · 다른 묶음에서
# 돌아도 들임이 같은 차례로 선다.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

MINUS = "−"


def _result(rate: float | None, margin: float | None, *, secure: bool | None) -> Any:
    month = 202612 if rate is not None else None
    row = SimpleNamespace(month=202612, secure_after=secure)
    return SimpleNamespace(
        tightest_month=month,
        tightest_rate=rate,
        tightest_margin=margin,
        month=lambda _month: row,
    )


def test_a_home_basis_month_gets_secure_and_two_comparisons() -> None:
    thresholds = SecurementThresholds(default_secure=1.10, default_warning=1.00)
    extras = tightest_kpi_extras(
        _result(1.164, 0.064, secure=True), general_value=None, thresholds=thresholds
    )
    assert extras["verdict"] == {"text": "확보", "tone": "secure"}
    assert extras["compare"] == [
        {"label": "확보 기준 대비", "value": "+6.4%"},
        {"label": "경고 기준 대비", "value": "+16.4%"},
    ]


def test_a_direct_basis_month_gets_one_comparison_and_a_shortage_follows_the_stripe() -> None:
    thresholds = SecurementThresholds(default_secure=1.10, default_warning=1.00)
    extras = tightest_kpi_extras(
        _result(1.02, -0.08, secure=False), general_value=110.0, thresholds=thresholds
    )
    # 칸 tone 이 critical(secure_after 거짓)이면 글자도 「부족」 — 색 띠와 같은 판정.
    assert extras["verdict"] == {"text": "부족", "tone": "shortage"}
    assert extras["compare"] == [{"label": "확보 기준 대비", "value": f"{MINUS}8.0%"}]


def test_a_rounded_in_month_reads_zero_like_the_card_value() -> None:
    from capa_simulation.components.constraint_simulation_figures import signed_points

    thresholds = SecurementThresholds(default_secure=1.10, default_warning=1.00)
    extras = tightest_kpi_extras(
        _result(1.096, 0.0, secure=True), general_value=None, thresholds=thresholds
    )
    assert extras["compare"][0]["value"] == signed_points(0.0) == "0.0%"


def test_no_downtime_month_carries_nothing() -> None:
    thresholds = SecurementThresholds(default_secure=1.10, default_warning=1.00)
    assert (
        tightest_kpi_extras(
            _result(None, None, secure=None), general_value=None, thresholds=thresholds
        )
        == {}
    )


# --------------------------------------------------------------------------- 창구(합성 표본)
@pytest.fixture(scope="module")
def sample_host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """합성 표본 사본 — 지문 도구 · 창구 견주기(`test_web_constraint_simulation`)와 같은 「오늘」
    2026-11-02 로 얼려 연다. 창구의 요약 받아 적기(`constraint_simulation_view.kpi_items`)는 지금
    컴포넌트 모듈의 카드 함수를 처음 부를 때 갈아 끼우므로, 끝에 그 둘을 되돌리고 캐시를 비운다 —
    같은 프로세스에서 뒤에 도는 지금 앱 견주기(AppTest 상태색 받아 적기)가 갈아 끼운 함수를 만나지
    않게."""
    sim, eq = os.environ.get("FP_SIM_DB"), os.environ.get("FP_EQ_DB")
    if not sim or not eq:
        pytest.skip("합성 표본(FP_SIM_DB · FP_EQ_DB)이 없다 — 지문 도구와 함께 돈다")
    import fp_today
    import streamlit as st

    from capa_simulation import settings
    from capa_simulation.api import calc_entry
    from capa_simulation.api.host import create_host
    from capa_simulation.components import constraint_simulation_view as constraint_view
    from capa_simulation.components import modification_schedule_view as schedule_view

    kept = [
        (module, name, getattr(module, name))
        for module in (schedule_view, constraint_view)
        for name in ("render_status_metric", "metric_row")
    ]

    folder = tmp_path_factory.mktemp("scheduledb")
    shutil.copy(sim, folder / "capa_simulation.duckdb")
    shutil.copy(eq, folder / "equipment_availability.duckdb")
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    restore = fp_today.freeze(date(2026, 11, 2))
    st.cache_data.clear()
    calc_entry.forget_rechecks()
    try:
        yield create_host(tmp_path_factory.mktemp("www"), data_dir=Path(folder))
    finally:
        for module, name, value in kept:
            setattr(module, name, value)
        restore()
        st.cache_data.clear()
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()


def _schedule_kpis(app: Any, query: str = "") -> list[dict[str, Any]]:
    response = http(app, "GET", f"/api/v1/views/constraint-simulation?mode=schedule{query}")
    assert response.status == 200, response.body
    blocks = json.loads(response.body)["data"]["blocks"]
    items: list[dict[str, Any]] = blocks["constraint_simulation/kpis"]["items"]
    return items


def test_the_tightest_card_carries_a_verdict_that_matches_its_stripe(sample_host: Any) -> None:
    items = _schedule_kpis(sample_host)
    card = next(item for item in items if item.get("key") == TIGHTEST_KPI_ITEM)
    assert card["label"] == "개조 달 최저 여유"
    verdict = card["verdict"]
    assert verdict["text"] in ("확보", "부족")
    assert {"secure": "neutral", "shortage": "critical"}[verdict["tone"]] == card["tone"]
    labels = [line["label"] for line in card["compare"]]
    assert labels == ["확보 기준 대비", "경고 기준 대비"]
    # 확보 기준 대비는 칸 값 그대로(같은 여유) — 차이도 「%」, 「%p」 없음.
    assert card["compare"][0]["value"] == card["value"]
    assert all(
        line["value"].endswith("%") and "%p" not in line["value"] for line in card["compare"]
    )
    # 다른 세 칸에는 새 열쇠가 없다(판정 칸이 아님 — 값 + 회색 줄만).
    others = [item for item in items if item.get("key") != TIGHTEST_KPI_ITEM]
    assert len(others) == 3 and all("verdict" not in item for item in others)


def test_a_direct_basis_drops_the_warning_comparison(sample_host: Any) -> None:
    items = _schedule_kpis(sample_host, "&general=110")
    card = next(item for item in items if item.get("key") == TIGHTEST_KPI_ITEM)
    assert [line["label"] for line in card["compare"]] == ["확보 기준 대비"]
