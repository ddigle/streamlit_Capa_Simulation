# Purpose: 껍데기 상태의 계산 앞 조회기간 줄 표지(period_early)를 지킨다.

"""계산 앞에 조회기간을 정하는 화면(`shell_status.EARLY_PERIOD` — 지금
`resolve_effective_months` 를 계산 앞에서 부르는 페이지)은 다시 읽는 동안 사이드바 조회기간 줄이
「✓ 적용 · 시작–끝」(겹침 없으면 「데이터 없음」)이다. 껍데기 상태가 화면마다 그 글을 싣고, 글은
지금 `sidebar_status.show_applied_month_range` · `show_month_range_unavailable` 와 같은
함수(`period_status`)로 짓는다.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pandas as pd

from capa_simulation.api import shell_status

MONTH = "생산계획년월"


def _table(months: list[int]) -> pd.DataFrame:
    return pd.DataFrame({MONTH: months})


def _source(**tables: list[int]) -> Any:
    active = {name: _table(months) for name, months in tables.items() if name != "RQ_PKG_PLAN"}
    reference = {name: _table(months) for name, months in tables.items()}
    return SimpleNamespace(active={"tables": active}, reference_tables=reference)


def test_each_early_screen_reads_its_own_source_table() -> None:
    source = _source(
        RQ_REQB=[202611, 202712], RQ_UPEH=[202601, 202812], RQ_PKG_PLAN=[202612, 202706]
    )
    early = shell_status.period_early(source, (202612, 202811))
    assert set(early) == set(shell_status.EARLY_PERIOD)
    assert early["calculation_result"] == {"icon": "check_circle", "text": "적용 · 26.12–27.12"}
    assert early["static_capa"] == early["process_capa_detail"] == early["calculation_result"]
    assert early["constraint_simulation"] == early["calculation_result"]
    assert early["standard_target_capa"] == {"icon": "check_circle", "text": "적용 · 26.12–28.11"}
    assert early["reference_data"] == early["standard_target_capa"]
    assert early["load_conversion"] == {"icon": "check_circle", "text": "적용 · 26.12–27.06"}


def test_no_overlap_says_no_data_and_unreadable_tables_are_left_out() -> None:
    source = _source(RQ_REQB=[202501, 202512], RQ_UPEH=[202601, 202812])
    early = shell_status.period_early(source, (202612, 202811))
    assert early["calculation_result"] == {"icon": "block", "text": "데이터 없음"}
    # 생산 계획 원천 표가 없으면 그 화면은 중립 꼴 그대로(빼 둠).
    assert "load_conversion" not in early
    assert shell_status.period_early(None, (202612, 202811)) == {}


def test_the_texts_are_the_current_sidebar_status_texts() -> None:
    from capa_simulation.services.month_columns import month_label

    status = shell_status.period_status("applied", 202612, 202811)
    assert status["text"] == f"적용 · {month_label(202612)}–{month_label(202811)}"
    assert shell_status.period_status("unavailable", 0, 0)["text"] == "데이터 없음"
