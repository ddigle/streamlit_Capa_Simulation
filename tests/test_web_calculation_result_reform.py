# Purpose: 개편 산출 결과 확보율 표 「미달 첫 달」 칸(views-07)의 서버 판정 · 글 · 자리를 지킨다.

"""확보율 표 분류 칸 끝 붙박이 칸 「미달 첫 달」 — 그 줄이 처음 확보 기준 아래로 내려간 달(판정 한
길 — 공정 Capa 상세가 여는 달과 같은 `first_shortfall_month`)을 「27.01」 꼴로, 없으면 빈칸. 기준을
바꾸면 따라 바뀌고, 표 덩이 칸 · 줄 · 머리와 확보율 CSV 는 그대로다. 합성 표만 쓴다(DEMO 값).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from capa_simulation.api import month_table
from capa_simulation.services.securement_threshold import SecurementThresholds


def _table() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "공정": ["DEMO-공정 A", "DEMO-공정 B", "DEMO-공정 C"],
            "202612": [1.20, 1.12, np.nan],
            "202701": [1.15, 0.98, 1.08],
            "202702": [1.11, 1.05, 1.30],
        }
    )


def test_each_row_gets_its_first_month_under_the_secure_threshold() -> None:
    tail = month_table.first_short_tail(
        _table(), classification_columns=["공정"], thresholds=SecurementThresholds(1.10, 1.00)
    )
    assert tail is not None
    assert tail["label"] == "미달 첫 달" and tail["kind"] == "first_short"
    assert [cell["text"] for cell in tail["cells"]] == ["", "27.01", "27.01"]
    assert [cell["value"] for cell in tail["cells"]] == [None, 202701, 202701]


def test_the_month_follows_the_threshold() -> None:
    # 확보 기준 120 이면 A 도 26.12(120% — 기준과 같은 확보율은 확보) 다음 27.01 이 첫 미달.
    strict = month_table.first_short_tail(
        _table(), classification_columns=["공정"], thresholds=SecurementThresholds(1.20, 1.00)
    )
    assert strict is not None
    assert [cell["text"] for cell in strict["cells"]] == ["27.01", "26.12", "27.01"]
    # 달별 기준 — 27.01 만 기준 95 면 B 의 첫 미달이 27.02(105 < 110)로 밀린다.
    monthly = SecurementThresholds(1.10, 1.00, monthly=((202701, 0.95, 0.90),))
    shifted = month_table.first_short_tail(
        _table(), classification_columns=["공정"], thresholds=monthly
    )
    assert shifted is not None
    assert [cell["text"] for cell in shifted["cells"]] == ["", "27.02", ""]


def test_an_empty_table_has_no_tail() -> None:
    empty = _table().iloc[0:0]
    assert (
        month_table.first_short_tail(
            empty, classification_columns=["공정"], thresholds=SecurementThresholds(1.10, 1.00)
        )
        is None
    )


def test_only_cells_with_a_month_carry_a_detail_destination() -> None:
    """칸 글 링크(개편 views-08) — 그 칸에만 갈 곳(원본 공정 · 그 달), 빈칸은 null."""
    tail = month_table.first_short_tail(
        _table(),
        classification_columns=["공정"],
        thresholds=SecurementThresholds(1.10, 1.00),
        process_column="공정",
    )
    assert tail is not None
    assert tail["links"] == [
        None,
        {"process": "DEMO-공정 B", "month": 202701},
        {"process": "DEMO-공정 C", "month": 202701},
    ]
    plain = month_table.first_short_tail(
        _table(), classification_columns=["공정"], thresholds=SecurementThresholds(1.10, 1.00)
    )
    assert plain is not None and "links" not in plain
