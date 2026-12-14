# Purpose: Space 창구가 섬 켬 깃발을 깃발 창구로만 내고 보기 · 편집 data 는 그대로 두는지 본다.

"""개편 1차 views-35 · 36 · 38 — 섬(editor.js)의 새 갈래는 React 판 주인이 넘기는 깃발로만
선다.

깃발은 창구 `/space/editor/flags`(`ISLAND_FLAGS`)가 내고 React 판 섬 덮개가 모듈을 부를 때 한 번
받아 섬 data 에 얹는다. 층 · FAB 보기 · 편집 응답의 부품 data 는 지금 앱 부품 data 와 통째로
견주는 값이라 깃발을 싣지 않고(지문 덩이 `space_status/fab.viewer` 도 그대로), 진입 함수 data 도
그대로다.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from test_web_space_editor import _api, _floors_with_units, _saved_fleet

from capa_simulation.api import space_editor
from capa_simulation.services.equipment_samples import sample_equipment_master


@pytest.fixture(autouse=True)
def _served_data_dir(tmp_path: Path) -> Any:
    """창구가 DB 를 여는 표지(「폴더를 받았다」)만 세우고 끝에 되돌린다 — 서버 편집본도 비운다."""
    from capa_simulation.api import app
    from capa_simulation.api.space_draft import STORE

    before = app._SERVED["data_dir"]
    STORE.clear()
    app.remember_data_dir(tmp_path)
    yield
    app._SERVED["data_dir"] = before
    STORE.clear()


@pytest.fixture
def fleet(tmp_path: Path) -> Path:
    return _saved_fleet(
        tmp_path / "island_flags.duckdb", sample_equipment_master(anchor_date=date.today())
    )


def test_flags_route_answers_the_island_flags_and_views_stay_like_the_page(fleet: Path) -> None:
    """깃발 창구는 깃발(같은 간격 · 선택 창 · 거리 · 저장 줄 · 화면 고정 · 낱말 — 모두 켬)을 봉투에
    싣고,
    층 · FAB 보기 · 편집 네 응답의 부품 data 에는 깃발이 없다."""
    assert space_editor.ISLAND_FLAGS == {
        "evenGap": True,
        "selectPane": True,
        "distance": True,
        "saveRow": True,
        "hostLock": True,
        "words": True,
    }
    app = _api(fleet)
    answer = http(app, "GET", "/api/v1/space/editor/flags")
    assert answer.status == 200 and answer.header("x-capa-api") == "1"
    assert json.loads(answer.body)["data"] == space_editor.ISLAND_FLAGS
    floor = _floors_with_units(fleet)[0]
    for path in (
        f"/space/floors/{floor}/view",
        f"/space/floors/{floor}/editor",
        "/space/fab/view",
        "/space/fab/editor",
    ):
        answer = http(app, "GET", f"/api/v1{path}")
        assert answer.status == 200, path
        assert "reactFlags" not in json.loads(answer.body)["data"]["editor"]["data"], path


def test_entry_data_compared_with_the_current_page_has_no_flags(fleet: Path) -> None:
    """진입 함수 data(지금 앱 부품과 견주는 값)와 화면 재료 FAB 보기 data 에는 깃발이 없고, 깃발
    창구 답을 고쳐도 깃발 표는 그대로다."""
    context = space_editor.open_context(str(fleet), today=None, as_of=None, basis=None)
    floor = space_editor.parse_floor(_floors_with_units(fleet)[0])
    assert "reactFlags" not in space_editor.floor_view(context, floor).data
    assert "reactFlags" not in space_editor.fab_view(context).data
    answer = json.loads(http(_api(fleet), "GET", "/api/v1/space/editor/flags").body)["data"]
    answer["evenGap"] = False
    assert space_editor.ISLAND_FLAGS["evenGap"] is True
