# Purpose: 공정 Capa 상세 「최저 확보율」 칸 「앞 달 대비」 가 바로 앞 달과만 견주는지 지킨다(views-21 — 앞 달이 비면 그 줄을 뺌).

"""views-21 — 「앞 달 대비」 는 바로 앞 달(달력으로 한 달 앞)의 확보율과의 차이다. 앞 달 확보율이 빈 달
(소요 0 등 NaN)이면 두 달 앞과 견준 값에 「앞 달」 이름 · ▲▼ · 유불리 색을 붙이지 않고 그 줄을 뺀다.
기준 대비 두 줄은 그대로. 수는 합성 리터럴이다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pandas as pd

from capa_simulation.api.process_detail_view import _rate_kpi_extras
from capa_simulation.services.process_capa_detail import MONTH
from capa_simulation.services.securement_threshold import SecurementThresholds


def _extras(months: list[int], rates: list[float], low: int, rate: float) -> dict[str, Any]:
    summary = pd.DataFrame({MONTH: months, "확보율": rates})
    done = SimpleNamespace(
        kpis=SimpleNamespace(lowest_rate=rate, lowest_rate_month=low),
        summary=summary,
        assumed_summary=None,
        thresholds=SecurementThresholds(default_secure=1.10, default_warning=1.00),
    )
    return _rate_kpi_extras(done)  # type: ignore[arg-type]


def _labels(extras: dict[str, Any]) -> list[str]:
    return [line["label"] for line in extras["compare"]]


def test_an_empty_previous_month_drops_the_previous_month_line() -> None:
    extras = _extras([202611, 202612, 202701], [1.30, float("nan"), 0.95], 202701, 0.95)
    assert _labels(extras) == ["확보 기준 대비", "경고 기준 대비"]


def test_the_previous_month_line_reads_the_month_right_before() -> None:
    extras = _extras([202611, 202612, 202701], [1.30, 1.02, 0.95], 202701, 0.95)
    assert _labels(extras) == ["앞 달 대비", "확보 기준 대비", "경고 기준 대비"]
    assert extras["compare"][0]["value"] == "−7.0%"


def test_january_compares_with_december_of_the_year_before() -> None:
    extras = _extras([202612, 202701], [1.05, 0.95], 202701, 0.95)
    assert _labels(extras)[0] == "앞 달 대비"
    assert extras["compare"][0]["value"] == "−10.0%"


def test_the_first_month_has_no_previous_month_line() -> None:
    extras = _extras([202701, 202702], [0.95, 1.20], 202701, 0.95)
    assert _labels(extras) == ["확보 기준 대비", "경고 기준 대비"]
