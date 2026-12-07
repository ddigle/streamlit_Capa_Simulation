# Purpose: 표준 목표 화면 값이 자료 달 범위(data_months)를 싣고 조회일 범위 끝이 그 겹침임을 지킨다.

"""개편 고침 2바퀴 Δ1-1(grid-04) — 조회기간을 바꿔 다시 받는 동안 화면(conditions.weekDates)이 이번
요청의 조회일 범위 끝(서버 open_view 의 lower · upper = 조회기간 ∩ RQ_UPEH 자료 달)을 가늠해 늘어날
주차 열만 뼈대로 세우도록, 답이 자료 달 범위를 함께 싣는다. 지문 덩이(blocks) 밖 — 화면 값(view)만.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from test_web_standard_target import (
    BASE,
    _json,
    host,  # noqa: F401 — 준비(빈 저장소 · 내장 시드)
)


def _first(month: int) -> str:
    return date(month // 100, month % 100, 1).isoformat()


def test_the_view_carries_the_data_months_and_the_dates_bound_their_overlap(host: Any) -> None:  # noqa: F811
    status, body = _json(host, BASE)
    assert status == 200, body
    shown, meta = body["data"]["view"], body["data"]["meta"]
    first, last = shown["data_months"]
    selected = meta["period"]
    low, high = max(selected[0], first), min(selected[1], last)
    assert shown["dates"]["min"] == _first(low)
    assert shown["dates"]["max"][:7] == f"{high // 100:04d}-{high % 100:02d}"
    # 조회기간을 자료 달 밖까지 넓혀도 범위 끝은 자료 끝에서 멈춘다(늘어날 열 = 자료 달 안만).
    wide = f"{BASE}?from={selected[0]}&to={last + 100}"
    status, body = _json(host, wide)
    assert status == 200, body
    assert body["data"]["view"]["data_months"] == [first, last]
    assert body["data"]["view"]["dates"]["max"][:7] == f"{last // 100:04d}-{last % 100:02d}"
