# Purpose: 측정률 값 0 경로는 소요 0 으로 남고 빈 값 · 행 없음은 1.0 인지 계산 끝까지 검증한다.

"""측정률 값 0 · 빈 값 · 행 없음 — 내장 시드로 소요대수 · 제외 셈 · 측정률 가정까지 본다.

값 0 은 「측정 0%」 라 그 경로 소요가 0 이다(원천과 같다 — 2026-12-08 사용자 결정, 사내 리뷰
202612011100 발견 4). 빈 값 · 행 없음은 지금처럼 중립값 1.0 이다. 시드의 측정률은 모두 0 보다 커서
고친 한 칸만 숫자를 바꾼다.
"""

from __future__ import annotations

import pandas as pd
import pytest

from capa_simulation.services.builtin_seed import build_builtin_seed_dataset
from capa_simulation.services.required_equipment import (
    REQUIRED_EQUIPMENT_EXCLUSIONS_ATTR,
    required_exclusion_counts,
)
from capa_simulation.services.route_load_exceptions import NO_ROUTE_LOAD_EXCEPTIONS
from capa_simulation.services.securement_rate import calculate_securement_rate
from capa_simulation.services.simulation_cache import get_capacity_and_demand
from capa_simulation.services.unit_capacity import (
    CAPACITY_EXCLUSIONS_ATTR,
    capacity_assumptions,
)
from capa_simulation.services.weighted_unit_capacity import effective_process_capacity_long

MONTH = 202601
PROCESS = "DEMO_Wafer_Inspect"
ZEROED = "DEMO PRODUCT A"
KEPT = "DEMO PRODUCT B"


@pytest.fixture(scope="module")
def tables() -> dict[str, pd.DataFrame]:
    return dict(build_builtin_seed_dataset().reference_tables)


def _target(frame: pd.DataFrame, product: str = ZEROED) -> pd.Series:
    """그 달 · 그 공정 · 그 제품의 행 — 측정률 표 · 소요대수 결과 어디서나 같은 판정이다."""
    return (
        pd.to_numeric(frame["생산계획년월"]).eq(MONTH)
        & frame["공정"].astype("string").str.strip().eq(PROCESS).fillna(False)
        & frame["제품정보"].astype("string").eq(product).fillna(False)
    ).astype(bool)


def _with_wf_ratio(tables: dict[str, pd.DataFrame], value: float | None) -> dict[str, pd.DataFrame]:
    edited = dict(tables)
    wf = tables["RQ_WF_RATIO"].copy()
    wf["WF측정률"] = pd.to_numeric(wf["WF측정률"]).astype("float64")
    wf.loc[_target(wf), "WF측정률"] = float("nan") if value is None else value
    edited["RQ_WF_RATIO"] = wf
    return edited


def _without_wf_row(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    edited = dict(tables)
    wf = tables["RQ_WF_RATIO"]
    edited["RQ_WF_RATIO"] = wf.loc[~_target(wf)].reset_index(drop=True)
    return edited


def _calculate(tables: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    return get_capacity_and_demand(tables, route_exceptions=NO_ROUTE_LOAD_EXCEPTIONS)


def _demand(required: pd.DataFrame, product: str = ZEROED) -> float:
    return float(pd.to_numeric(required.loc[_target(required, product), "소요대수"]).sum())


def _base_ratio(tables: dict[str, pd.DataFrame]) -> float:
    wf = tables["RQ_WF_RATIO"]
    values = pd.to_numeric(wf.loc[_target(wf), "WF측정률"])
    assert len(values) == 1
    return float(values.iloc[0])


def test_the_seed_has_the_routes_this_file_edits(tables: dict[str, pd.DataFrame]) -> None:
    """고칠 칸이 하나이고 같은 달 · 공정에 남는 경로가 있다 — 아래 시험의 바탕."""
    _, required = _calculate(tables)

    assert 0 < _base_ratio(tables) < 1
    assert _demand(required) > 0
    assert _demand(required, KEPT) > 0


def test_a_zero_ratio_leaves_the_route_with_zero_demand_and_no_warning(
    tables: dict[str, pd.DataFrame],
) -> None:
    """값 0 → 그 경로 소요 0. 경로는 결과에 남고(원천 대조에서 「기존에만」 으로 갈리지 않는다)
    대당 Capa 칸만 빈다. 제외 목록 · 제외 셈 · 측정률 가정(`HM-02`)은 어느 것도 늘지 않는다."""
    base_unit, base_required = _calculate(tables)
    unit, required = _calculate(_with_wf_ratio(tables, 0.0))

    rows = required.loc[_target(required)]
    assert not rows.empty
    assert pd.to_numeric(rows["소요대수"]).eq(0).all()
    assert pd.to_numeric(rows["대당 Capa"]).isna().all()
    assert len(required) == len(base_required)
    assert len(unit) == len(base_unit)
    assert required_exclusion_counts(required) == required_exclusion_counts(base_required)
    assert required_exclusion_counts(required).excluded_routes == 0
    assert required.attrs[REQUIRED_EQUIPMENT_EXCLUSIONS_ATTR].empty
    assert unit.attrs[CAPACITY_EXCLUSIONS_ATTR].empty
    assert capacity_assumptions(unit).counts == {}


def test_a_mixed_process_month_counts_only_the_measured_routes(
    tables: dict[str, pd.DataFrame],
) -> None:
    """섞인 공정 — 같은 달 · 공정의 다른 경로는 그대로이고 공정 합은 그 경로만큼 준다."""
    _, base_required = _calculate(tables)
    _, required = _calculate(_with_wf_ratio(tables, 0.0))

    def process_total(frame: pd.DataFrame) -> float:
        here = pd.to_numeric(frame["생산계획년월"]).eq(MONTH) & frame["공정"].astype(
            "string"
        ).str.strip().eq(PROCESS).fillna(False).astype(bool)
        return float(pd.to_numeric(frame.loc[here, "소요대수"]).sum())

    assert _demand(required, KEPT) == pytest.approx(_demand(base_required, KEPT), rel=1e-12)
    assert process_total(required) == pytest.approx(
        process_total(base_required) - _demand(base_required), rel=1e-12
    )
    others = ~(_target(required) | _target(required, KEPT))
    assert pd.to_numeric(required.loc[others, "소요대수"]).tolist() == pytest.approx(
        pd.to_numeric(base_required.loc[others, "소요대수"]).tolist(), rel=1e-12
    )


def test_a_blank_ratio_still_reads_as_one(tables: dict[str, pd.DataFrame]) -> None:
    """빈 값 → 1.0(지금대로). 소요대수는 측정률에 비례하므로 바탕 값 ÷ 바탕 측정률이다."""
    _, base_required = _calculate(tables)
    _, required = _calculate(_with_wf_ratio(tables, None))

    assert _demand(required) == pytest.approx(
        _demand(base_required) / _base_ratio(tables), rel=1e-12
    )


def test_a_missing_ratio_row_still_reads_as_one_and_is_counted(
    tables: dict[str, pd.DataFrame],
) -> None:
    """행 없음 → 1.0(지금대로)이고 측정률 가정이 그 경로를 센다."""
    _, base_required = _calculate(tables)
    unit, required = _calculate(_without_wf_row(tables))

    assert _demand(required) == pytest.approx(
        _demand(base_required) / _base_ratio(tables), rel=1e-12
    )
    assert capacity_assumptions(unit).counts == {"RQ_WF_RATIO": 1}


def test_a_process_month_whose_routes_are_all_zero_has_no_rate_and_does_not_stop(
    tables: dict[str, pd.DataFrame],
) -> None:
    """그 달 · 공정의 경로가 모두 0 이면 소요 0 — 확보율 · 공정 유효 Capa 는 분모가 0 이라 빈 값이고
    계산은 멈추지 않는다(0 이나 무한대로 그리지 않는다)."""
    edited = dict(tables)
    wf = tables["RQ_WF_RATIO"].copy()
    wf["WF측정률"] = pd.to_numeric(wf["WF측정률"]).astype("float64")
    wf.loc[_target(wf) | _target(wf, KEPT), "WF측정률"] = 0.0
    edited["RQ_WF_RATIO"] = wf
    _, required = _calculate(edited)
    required = required.copy()
    required.attrs = {}

    rate = calculate_securement_rate(
        tables["RQ_EQP_AVBL"][["생산계획년월", "공정", "가용대수"]], required
    )
    effective = effective_process_capacity_long(required, "공정")

    def here(frame: pd.DataFrame) -> pd.DataFrame:
        return frame.loc[pd.to_numeric(frame["생산계획년월"]).eq(MONTH) & frame["공정"].eq(PROCESS)]

    assert here(rate)["소요대수"].tolist() == [0.0]
    assert here(rate)["확보율"].isna().all()
    assert here(effective)["STEP_소요대수"].tolist() == [0.0]
    assert here(effective)["공정 유효 Capa"].isna().all()
