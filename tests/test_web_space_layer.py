# Purpose: 새 서버 Space 「필요 단축」 보기 · 상태 알림이 지금 화면과 같은지 본다.

"""Space 현황 색 기준 「필요 단축」(`api/space_layer.py` · `space_editor.py` · `space_status.py`).

- **쉬는 · 못 칠한 회차는 지금 화면과 통째로 같다** — 합성 데모 fleet 만 둔 DB(시뮬레이션 공식버전이
  없다)에서 지금 화면(AppTest, 세션 색 기준 = 필요 단축)과 창구가 부품에 넘기는 data 를 견준다.
  보기를 켠 회차는 기준일이 오늘로 고정이고(세션 기준일을 줘도), 계획을 못 읽으면 범례에 채우기
  칸이 없다. 배치 편집 중에는 보기가 쉬고 편집기는 공정구분 기본 색이다.
- **카드 · 조회 조건 줄 · 상태 알림** — 「필요 단축」 은 잠기지 않고 그 칸(현재 일정 기준
  전환 · 흐리게 · 목표 팝업)이 서며, 조회 조건 줄에 목표 확보율(`space_target`)이 더 선다. 상태
  알림은 지금 화면 머리와 같은 함수 · 같은 차례다.

계획이 서는 회차(구간 색 · 배지 · 층 칸 · FAB 요약 · 층 목록 칸 넷)는 합성 검수 표본 사본으로 지금
화면(app.py 경유 AppTest)과 견준 탐침이 맡는다(worklog `w3-space/probe/test_layer_equiv.py`) — 이
저장소 시험 표본에는 공식버전의 소요가 없다.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest
from asgi_driver import http
from test_web_space_editor import (
    AS_OF_KEY,
    COLOR_BASIS_KEY,
    EDIT_MODE_KEY,
    _canonical,
    _floors_with_units,
    _island,
    _page_call,
    _saved_fleet,
)

from capa_simulation.api import space_editor, space_layer, space_status
from capa_simulation.components import space_layout_editor
from capa_simulation.services.equipment_samples import sample_equipment_master
from capa_simulation.services.space_color_basis import COLOR_BASIS_SHORTENING
from capa_simulation.services.static_qual_schedule import BASES

SHORT = COLOR_BASIS_SHORTENING
BASIS = f"basis={quote(SHORT)}"


@pytest.fixture(autouse=True)
def _fresh(tmp_path: Path) -> Any:
    """편집본(프로세스 메모리)을 비우고 「DB 폴더를 받은 서버」 표지를 세운다."""
    from capa_simulation.api import app
    from capa_simulation.api.space_draft import STORE

    STORE.clear()
    before = app._SERVED["data_dir"]
    app.remember_data_dir(tmp_path)
    yield
    app._SERVED["data_dir"] = before
    STORE.clear()


@pytest.fixture
def captured(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    def stand_in(**kwargs: Any) -> None:
        calls.append({"key": kwargs["key"], "data": kwargs["data"]})

    monkeypatch.setattr(space_layout_editor, "_EDITOR", stand_in)
    return calls


@pytest.fixture
def fleet(tmp_path: Path) -> Path:
    return _saved_fleet(
        tmp_path / "space_layer.duckdb", sample_equipment_master(anchor_date=date.today())
    )


def _api(database: Path) -> Any:
    from starlette.applications import Starlette
    from starlette.routing import Mount

    from capa_simulation import settings
    from capa_simulation.api.app import ApiHeaders

    settings.EQUIPMENT_DUCKDB_PATH = database
    return ApiHeaders(
        Starlette(
            routes=[Mount("/api/v1", routes=[*space_editor.routes(), *space_status.routes()])]
        )
    )


def _get(app: Any, path: str) -> tuple[int, dict[str, Any]]:
    answer = http(app, "GET", f"/api/v1{path}")
    return answer.status, json.loads(answer.body)


def _data(app: Any, path: str) -> dict[str, Any]:
    status, body = _get(app, path)
    assert status == 200, body
    data: dict[str, Any] = body["data"]
    return data


def _context(request_query: dict[str, str], database: Path, *, editing: bool = False) -> Any:
    context = space_editor.open_context(
        str(database),
        today=None,
        as_of=None,
        basis=request_query.get("basis"),
        editing=editing,
    )
    context.extras["query"] = dict(request_query)
    return context


# --------------------------------------------------------------------------- 도면 data
def test_a_stopped_layer_pins_today_and_drops_fill_swatches_like_the_page(
    fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """켠 동안 계획을 못 읽은 회차(공식버전 없음) — 층 보기는 기준일 고정 줄 · 오늘 기준일 · 채우기
    칸 없는 범례 · 호기 누르기 안 보냄으로 지금 화면과 통째로 같다. 세션 기준일을 줘도 오늘이다."""
    floor = _floors_with_units(fleet)[0]
    later = date.today() + timedelta(days=40)
    page = _page_call(
        fleet, captured, floor=floor, state={COLOR_BASIS_KEY: SHORT, AS_OF_KEY: later}
    )
    context = space_editor.open_context(
        str(fleet), today=None, as_of=later, basis=SHORT, editing=False
    )
    mine = space_editor.floor_view(context, space_editor.parse_floor(floor))
    assert page["data"]["asOf"] == date.today().isoformat()
    assert page["data"]["asOfPinned"]
    assert _canonical(_island(mine)) == _canonical(page)
    loaded = space_layer.load(context)
    assert loaded is not None and loaded.layer is None and loaded.stop is not None


def test_the_fab_of_a_stopped_layer_matches_the_page(
    fleet: Path, captured: list[dict[str, Any]]
) -> None:
    page = _page_call(fleet, captured, floor=None, state={COLOR_BASIS_KEY: SHORT})
    context = space_editor.open_context(str(fleet), today=None, as_of=None, basis=SHORT)
    mine = space_editor.fab_view(context)
    assert _canonical(_island(mine)) == _canonical(page)


def test_layout_editing_rests_the_layer_with_the_default_colours_like_the_page(
    fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """배치 편집 중에는 보기가 쉰다 — 편집기는 공정구분 기본 색이고 세션 기준일을 쓴다(지금 화면
    `effective_choice`). 같은 요청의 화면 묶음은 카드 칸과 잠긴 목표 줄만 싣는다."""
    floor = _floors_with_units(fleet)[0]
    page = _page_call(
        fleet, captured, floor=floor, state={COLOR_BASIS_KEY: SHORT, EDIT_MODE_KEY: True}
    )
    assert page["key"].startswith("space_layout_editor_")
    context = space_editor.open_context(
        str(fleet), today=None, as_of=None, basis=SHORT, editing=True
    )
    assert context.layer_requested and not context.layer_active
    assert context.choice.basis != SHORT
    mine = _canonical(_island(space_editor.floor_editor(context, space_editor.parse_floor(floor))))
    theirs = _canonical(page)
    # 「호기 정보」 창 칸 고치기 재료(`sheetEdit`)는 이 판이 싣지 않는다(편집기 같음 시험과
    # 같은 예외).
    mine["data"].pop("sheetEdit", None)
    theirs["data"].pop("sheetEdit", None)
    assert mine == theirs
    view = _data(_api(fleet), f"/views/space-status?{BASIS}&editing=1")["screen"]
    assert view["layer"]["resting"] is True and view["layer"]["summary"] is None
    assert view["layer"]["level"]["resting"] is True


# --------------------------------------------------------------------------- 카드 · 조건 줄 · 알림
def test_the_card_offers_the_shortening_basis_with_its_fields(fleet: Path) -> None:
    app = _api(fleet)
    plain = _data(app, "/views/space-status")["screen"]
    assert plain["card"]["locked"] == {}
    assert SHORT in plain["card"]["options"]
    assert plain["layer"] is None
    # 끈 화면은 조회 조건 줄을 싣지 않는다(시뮬레이션 쪽을 열지 않음).
    assert plain["conditions"] is None
    screen = _data(app, f"/views/space-status?{BASIS}&level=120&sbasis={quote(BASES[-1])}&dim=0")[
        "screen"
    ]
    assert screen["card"]["value"] == SHORT and screen["card"]["groups"] == []
    card = screen["layer"]["card"]
    assert card["switch"]["options"] == list(BASES) and card["switch"]["value"] == BASES[-1]
    assert card["dim"] == {"label": space_layer.DIM_LABEL, "value": False}
    rows = {row["slug"]: row for row in screen["conditions"]["rows"]}
    assert rows[space_layer.LEVEL_SLUG]["value"] == "120%"
    assert screen["layer"]["level"]["value"] == pytest.approx(1.2)
    # 공식버전이 없는 표본 — 못 칠한 자리(마크)와 그 알림(EQ-10)이 선다.
    assert screen["layer"]["stop"]["kind"] == "error"
    codes = [note["code"] for note in screen["alerts"]]
    assert codes[-1] == space_layer.STOP_CODE


def test_status_alerts_come_from_the_page_functions_in_the_page_order(fleet: Path) -> None:
    """지금 화면 머리가 회차마다 내는 상태 알림 — 옛 배포 흔적 · 배치 알림 셋 · 일정 없는 호기 ·
    캔버스 밖 호기 · 저장 안 한 배치의 겹침. 조건이 없어도 늘 같은 차례로 낸다(해소 줄)."""
    screen = _data(_api(fleet), "/views/space-status")["screen"]
    notes = screen["alerts"]
    assert [note["code"] for note in notes] == [
        "SB-19",
        "EQ-13",
        "EQ-14",
        "EQ-15",
        "EQ-04",
        "EQ-18",
        "EQ-17",
    ]
    assert all(note["kind"] == "state" for note in notes)
    assert all(note["href"] for note in notes)


def test_layer_query_refusals(fleet: Path) -> None:
    app = _api(fleet)
    status, body = _get(app, f"/views/space-status?{BASIS}&level=abc")
    assert status == 422 and body["error"] == "bad_level"
    status, body = _get(app, f"/views/space-status?{BASIS}&sbasis=nope")
    assert status == 422 and body["error"] == "bad_basis"
    status, body = _get(app, "/views/space-status?basis=nope")
    assert status == 422 and body["error"] == "bad_basis"


def test_the_layer_query_reads_the_shortening_screen_values() -> None:
    ask = space_layer.parse(
        {"level": "130", "sbasis": BASES[0], "start": "202612", "end": "202705", "due": "14"}
    )
    assert ask.level == pytest.approx(1.3) and ask.basis == BASES[0]
    assert (ask.start, ask.end, ask.due, ask.dim) == (202612, 202705, 14, True)
    first = space_layer.parse({})
    assert space_layer.level_of(first) == pytest.approx(1.1)
    assert space_layer.basis_of(first) == BASES[0]
    chip = space_layer.parse(
        {"chip": "W/B", "chipLevel": "110", "picked": "DEMO-1", "pickedNow": "1"}
    )
    assert (chip.chip, chip.chip_level, chip.picked, chip.picked_now) == (
        "W/B",
        pytest.approx(1.1),
        "DEMO-1",
        True,
    )


def test_an_overlapping_draft_raises_the_layout_warning_alert(fleet: Path) -> None:
    """저장 안 한 배치가 호기를 다른 호기 위에 겹치면 화면 묶음 알림에 `EQ-17`(겹친 호기)이 선다 —
    지금 화면 `report_layout_warnings` 와 같은 함수 · 같은 글. 편집을 버리면 해소다."""
    from capa_simulation.api.space_draft import STORE

    app = _api(fleet)
    floor = _floors_with_units(fleet)[0]
    data = _data(app, f"/space/floors/{floor}/editor")["editor"]["data"]
    alone = [item for item in data["items"] if item["placed"] and not item["group"]]
    mover, target = alone[0], alone[1]
    change = {
        "id": mover["id"],
        "placed": True,
        "x": target["x"],
        "y": target["y"],
        "w": mover["w"],
        "h": mover["h"],
    }
    body = {
        "epoch": data["epoch"],
        "cells": [],
        "changes": [change],
        "ghosts": [],
        "renames": [],
        "canvas": None,
        "marks": None,
        "groupLabels": [],
        "stack": None,
    }
    answer = http(
        app,
        "POST",
        f"/api/v1/space/floors/{floor}/apply",
        body=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
    )
    assert json.loads(answer.body)["data"]["accepted"] is True, answer.body
    notes = {note["code"]: note for note in _data(app, "/views/space-status")["screen"]["alerts"]}
    warning = notes["EQ-17"]
    assert warning["active"] is True and warning["short"].startswith("겹친 호기")
    assert any(mover["id"] in json.dumps(table, ensure_ascii=False) for table in warning["tables"])
    STORE.clear()
    notes = {note["code"]: note for note in _data(app, "/views/space-status")["screen"]["alerts"]}
    assert notes["EQ-17"]["active"] is False
