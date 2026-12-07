# Purpose: 가용설비 Summary 「가용 대 필요」 보기 덩이(공정 하나 · 잠김 · 끊긴 선)를 지킨다.

"""views-17 — 「가용 대 필요」 보기(가용 선 + 필요 선, 달 값 계단).

공정 하나를 고른 동안만 그림(`need.figure` — 같은 vega 묶음)과 부족 주(`need.short`)가 서고,
공정이 하나가 아니면 잠김 까닭(`need.lock`). 필요는 같은 화면 「Static 대비 일정」 이 읽는 시나리오
소요대수를 그 공정 · 달로 더해 주차가 귀속되는 달(`owning_month`)의 값으로 편다 — 소요대수가 없는
달은 빈 값(선이 끊김, 0 아님). 「주차별 추이」 덩이(weekly.*)는 그대로다. 표본은 「Static 대비
일정」 시험과 같은 합성 fleet · 내장 시드 기준정보다.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import pandas as pd
import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.routing import Mount
from test_web_availability_gap import folder  # noqa: F401 — 픽스처를 이 모듈에 들인다

from capa_simulation.api import available_equipment_view as view
from capa_simulation.api.identity_gate import RequestIdentityGate

S = view.SUMMARY


@pytest.fixture
def served(folder: Path) -> Starlette:  # noqa: F811
    return Starlette(
        routes=[Mount("/api/v1", app=Starlette(routes=list(view.ROUTES)))],
        middleware=[Middleware(RequestIdentityGate)],
    )


def _summary(app: Starlette, **query: str) -> dict[str, Any]:
    target = "/api/v1/views/available-equipment?" + urlencode({"tab": "summary", **query})
    response = http(app, "GET", target, headers={"x-capa-tab": "tabA"})
    body = json.loads(response.body)
    assert response.status == 200, body
    blocks: dict[str, Any] = body["data"]["blocks"]
    return blocks


def _values(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Vega-Lite 꼴의 자료 줄(altair_payload 의 datasets 하나)."""
    datasets = payload.get("datasets") or payload.get("spec", {}).get("datasets") or {}
    (rows,) = datasets.values()
    return list(rows)


def test_one_process_draws_available_and_required_lines_and_marks_short_weeks(
    served: Starlette,
) -> None:
    blocks = _summary(served)
    options = blocks[f"{S}/process"]["options"]
    found = None
    for process in options:
        picked = _summary(served, processes=json.dumps([process]))
        if f"{S}/need.figure" in picked:
            found = (process, picked)
            break
    assert found is not None, "공정 하나를 고르면 그림이 선다"
    process, picked = found
    assert f"{S}/need.lock" not in picked
    rows = _values(picked[f"{S}/need.figure"])
    states = {row["상태"] for row in rows}
    assert states == {view.NEED_AVAILABLE, view.NEED_REQUIRED}
    required = [row for row in rows if row["상태"] == view.NEED_REQUIRED]
    # 필요 선은 달 안에서 평평(계단) — 같은 귀속 달의 주는 같은 값.
    from capa_simulation.services.iso_week_calendar import owning_month

    by_month: dict[int, set[Any]] = {}
    for row in required:
        month = owning_month(date.fromisoformat(row["주차시작일"]))
        by_month.setdefault(month, set()).add(row["대수"])
    assert by_month and all(len(values) == 1 for values in by_month.values()), by_month
    # 부족 주 = 필요 > 가용(풍선 두 값 칸이 같은 줄에 든다).
    short = [
        row["Weeknum"] for row in required if row["필요"] is not None and row["필요"] > row["가용"]
    ]
    assert picked[f"{S}/need.short"]["items"] == short
    assert all("가용" in row and "필요" in row for row in rows)
    # 「주차별 추이」 덩이는 그대로 선다.
    assert f"{S}/weekly.figure" in picked and f"{S}/weekly.table" in picked


def test_no_or_many_processes_lock_the_view_with_a_reason(served: Starlette) -> None:
    blocks = _summary(served)
    assert blocks[f"{S}/need.lock"] == {"text": view.NEED_LOCK_ONE}
    assert f"{S}/need.figure" not in blocks
    options = blocks[f"{S}/process"]["options"]
    two = _summary(served, processes=json.dumps(options[:2]))
    assert two[f"{S}/need.lock"] == {"text": view.NEED_LOCK_ONE}
    assert f"{S}/weekly.figure" in two


def test_a_month_without_required_breaks_the_line_and_an_unread_source_locks() -> None:
    trend = pd.DataFrame(
        {
            "주차시작일": pd.to_datetime(["2026-11-30", "2026-12-07", "2027-01-04", "2027-02-01"]),
            "Weeknum": ["26-W49", "26-W50", "27-W01", "27-W05"],
            "가용대수": [10.0, 10.0, 12.0, 12.0],
            "비가동대수": [0.0, 0.0, 0.0, 0.0],
        }
    )
    points = view.need_points(trend, {202612: 11.0, 202701: 9.0})
    assert points[view.NEED_REQUIRED].tolist()[:3] == [11.0, 11.0, 9.0]
    # 27.02 소요대수 없음 — 0 이 아니라 빈 값(선이 끊김).
    assert pd.isna(points[view.NEED_REQUIRED].tolist()[3])
    assert points["부족"].tolist() == [True, True, False, False]
    # 26-W49(11-30 월)는 12월 날이 더 많아 12월 값.
    assert points.loc[0, view.NEED_REQUIRED] == 11.0

    class _NoSource:
        source = None

    assert view.required_by_month(_NoSource(), "DEMO") is None  # type: ignore[arg-type]
