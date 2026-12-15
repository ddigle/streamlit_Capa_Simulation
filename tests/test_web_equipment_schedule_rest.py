# Purpose: 새 서버가 다시 연 설비 편집본에서 일정 밖 편집을 남기거나 버렸다고 말하는지 지킨다.

"""남의 저장 뒤 일정과 함께 든 일정 밖 편집(설비 시나리오 2단계 — 새 화면만).

새 비가동만 함께 들어왔으면 공통 대장이 그대로라 층 값 · 이름 바꿈 · 찍힌 역할 · 못 읽은 공통 칸까지
모두 남고, 남의 공통 저장이면 그것들은 버리고 버렸다고 말한다. 장면 · 합성 설비 DB 는
`test_web_equipment_schedule_carry` 와 같다.
"""

from __future__ import annotations

from typing import Any

import pytest
from test_equipment_scenario_repository import OPERATIONS
from test_web_equipment_scenes import (
    _call,
    _cell,
    _clone,
    _open,
    _ops,
    _pair,
    _their_save,
    world,  # noqa: F401 — 픽스처를 이 모듈에 들인다
)
from test_web_equipment_schedule_carry import (
    _day,
    _held,
    _save,
    _stored,
    _their_downtime,
    _their_master,
    _value,
)

from capa_simulation.api.equipment_drafts import REOPENED_ANSWER
from capa_simulation.services.equipment_grid import overlay_key

FLOOR = "C1-1F"
ZONE = {"id": "Z1", "kind": "zone", "x": 61, "y": 0, "w": 10, "h": 10}
CARRIED = "일정 편집 1건은 다시 얹었습니다"
REST_DROPPED = "일정 밖 편집을 버렸습니다 — " + CARRIED


def _space_apply(app: Any, eq: str | None, **values: Any) -> None:
    """Space 층 배치 편집기의 「적용」 — 준 것 밖은 빈 값이다."""
    status, editor, _ = _call(app, "GET", f"/space/floors/{FLOOR}/editor", eq=eq)
    assert status == 200, editor
    body: dict[str, Any] = {
        "epoch": editor["data"]["editor"]["data"]["epoch"],
        "cells": [],
        "changes": [],
        "ghosts": [],
        "renames": [],
        "canvas": None,
        "marks": None,
        "groupLabels": [],
        "stack": None,
    }
    status, answer, _ = _call(
        app, "POST", f"/space/floors/{FLOOR}/apply", {**body, **values}, eq=eq
    )
    assert status == 200 and answer["data"]["accepted"] is True, answer


def _put_baseline(app: Any, draft_id: str, eq: str | None) -> None:
    """기존 보유대수 첫 줄의 대수를 바꿔 「편집본에 적용」."""
    path = f"/equipment/drafts/{draft_id}/tables/baseline"
    status, body, _ = _call(app, "GET", path, eq=eq)
    assert status == 200, body
    rows = [list(row) for row in body["data"]["rows"]]
    rows[0][2] = float(rows[0][2]) + 5
    status, answer, _ = _call(app, "PUT", path, {"rows": rows}, eq=eq)
    assert status == 200 and REOPENED_ANSWER not in answer["data"], answer


# ---------------------------------------------------------------- 공통 대장이 그대로면 모두 남는다
def test_a_spread_downtime_keeps_every_edit_outside_the_schedule(world: Any) -> None:  # noqa: F811
    """공식에서 층 캔버스 · 도면 요소 · 호기 이름 · 공통 칸의 못 읽은 글 · 「호기 정보」 칸을 고치던
    탭 — 다른 시나리오의 새 비가동만 들어왔으면 하나도 잃지 않고 저장된다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    pair = _pair(repository, OPERATIONS)
    draft_id = str(_open(app, pair)["draft_id"])
    _ops(app, draft_id, pair, _cell("EQ-02", "설비명", "새이름"))
    _space_apply(
        app,
        pair,
        canvas={"width": 130, "height": 70},
        marks=[ZONE],
        cells=[{"id": "EQ-01", "col": "Qual일정", "text": "2026-09-01"}],
    )
    _ops(app, draft_id, pair, _cell("EQ-01", "환산비", "두 배"))
    before = _held()
    assert before.role == "official" and before.sheet_cells == {("EQ-01", "Qual일정")}

    _their_downtime(repository, chosen, "2026-10-01")
    again = _open(app, pair)
    assert again["noticeShort"].endswith(CARRIED), again["noticeShort"]
    assert "그 밖의 저장하지 않은 설비 편집도 그대로 남았습니다" in again["notice"]
    held = _held()
    assert held is not before
    assert held.canvases == {("C1", "1F"): (130.0, 70.0)}
    assert [mark.mark_id for mark in held.marks[("C1", "1F")]] == ["Z1"]
    assert held.bases == before.bases and held.bases
    assert (held.role, held.sheet_cells) == (before.role, before.sheet_cells)
    assert held.overlay == {overlay_key("s:EQ-01", "환산비"): "두 배"}
    assert dict(held.pending_renames().units) == {"새이름": "EQ-02"}
    assert again["summary"]["overlay"] == 1 and held.frames[2]["설비명"].tolist()[1] == "새이름"

    latest = _pair(repository, OPERATIONS)
    _ops(app, str(again["draft_id"]), latest, {"op": "revert", "id": "s:EQ-01", "col": "환산비"})
    saved = _save(app, str(again["draft_id"]), latest)
    assert saved["saved"] is True, saved
    assert _stored(repository, OPERATIONS, "EQ-01", "Qual일정") == "2026-09-01"
    assert repository.load_floor_layout_canvases()[("C1", "1F")] == (130.0, 70.0)
    assert [mark.mark_id for mark in repository.load_floor_layout_marks("C1", "1F")] == ["Z1"]


def test_a_spread_downtime_keeps_every_staged_floor_value(world: Any) -> None:  # noqa: F811
    """Main 설비명 위치 · 겹친 순서 · 편집기 묶음 모양 승인도 새 편집본으로 옮긴다."""
    from capa_simulation.services.floor_layout_stack import FloorStack
    from capa_simulation.services.space_layout_edit import module_layouts

    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    pair = _pair(repository, OPERATIONS)
    ops = (
        _cell("EQ-01", "Main 설비", "MAIN-A"),
        _cell("EQ-02", "Main 설비", "MAIN-A"),
        _cell("EQ-01", "Qual일정", "2026-09-01"),
    )
    _ops(app, str(_open(app, pair)["draft_id"]), pair, *ops)
    before = _held()
    key = ("C1", "1F")
    before.stage_floor_value("labels", key, {"MAIN-A": "top"}, base=None)
    before.stage_floor_value("stacks", key, FloorStack(("EQ-02", "EQ-01")), base=None)
    before.module_layouts = module_layouts(before.frames[1], {"MAIN-A"})
    assert before.module_layouts

    _their_downtime(repository, chosen, "2026-10-01")
    assert _open(app, pair)["noticeShort"].endswith("다시 얹었습니다")
    held = _held()
    assert held is not before
    assert (held.labels, held.stacks) == (before.labels, before.stacks)
    assert held.module_layouts == before.module_layouts


def test_a_spread_downtime_keeps_the_stamped_layout_role(world: Any) -> None:  # noqa: F811
    """가정 시나리오에서 자리를 옮기던 탭 — 새 비가동만 들어온 뒤에도 가정 배치로 찍혀 있어, 이어진
    남의 공통 저장이 그 자리를 다시 얹는다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    pair = _pair(repository, chosen)
    ops = (_cell("EQ-02", "X좌표", "70"), _cell("EQ-01", "Qual일정", "2026-09-01"))
    _ops(app, str(_open(app, pair)["draft_id"]), pair, *ops)
    _their_downtime(repository, OPERATIONS, "2026-10-01")
    _open(app, pair)
    assert _held().role == "overlay"
    latest = _pair(repository, chosen)
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    again = _open(app, latest)
    assert "가정 배치 편집 1대(호기 위치) · 일정 편집 1건은" in again["notice"], again["notice"]
    assert float(_value("EQ-02", "X좌표")) == 70.0 and _day("EQ-01", "Qual일정") == "2026-09-01"


# ---------------------------------------------------------------- 공통 대장이 바뀌면 버리고 말한다
@pytest.mark.parametrize("kind", ["canvas", "baseline", "unread"])
def test_the_notice_says_what_outside_the_schedule_was_dropped(world: Any, kind: str) -> None:  # noqa: F811
    """일정과 함께 든 것이 층 값 · 기존 보유대수 · 공통 칸의 못 읽은 글 하나뿐이어도 남의 공통 저장
    뒤 「일정 밖 편집을 버렸습니다」 가 선다."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    if kind == "canvas":
        _space_apply(app, None, canvas={"width": 130, "height": 70})
    elif kind == "baseline":
        _put_baseline(app, draft_id, None)
    else:
        _ops(app, draft_id, None, _cell("EQ-01", "환산비", "두 배"))
    _ops(app, draft_id, None, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    again = _open(app, None)
    assert again["noticeShort"].endswith(REST_DROPPED), again["noticeShort"]
    assert "그 밖의 저장하지 않은 설비 편집" in again["notice"]
    assert "버렸습니다" in again["notice"]
    held = _held()
    assert not held.floor_values_pending() and not held.overlay
    assert again["summary"]["pending"] == 1, again["summary"]


def test_window_cells_of_the_schedule_stay_counted_after_a_common_save(world: Any) -> None:  # noqa: F811
    """Space 「호기 정보」 창에서 고친 일정 칸은 남의 공통 저장 뒤에도 그 창의 칸으로 센다 — 이름이
    바뀐 호기는 새 이름으로, 버린 공통 칸은 빼고."""
    app, repository = world
    _open(app, None)
    cells = [
        {"id": "EQ-01", "col": "Qual일정", "text": "2026-09-01"},
        {"id": "EQ-01", "col": "투자구분", "text": "개발"},
    ]
    _space_apply(app, None, cells=cells)
    _their_master(
        repository,
        OPERATIONS,
        lambda master, downtime: {
            "equipment": master.assign(설비명=master["설비명"].replace({"EQ-01": "EQ-91"})),
            "downtime": downtime.assign(설비명="EQ-91"),
            "renames": {"EQ-91": "EQ-01"},
        },
    )
    assert _open(app, None)["noticeShort"].endswith(REST_DROPPED)
    assert _held().sheet_cells == {("EQ-91", "Qual일정")}
