# Purpose: Space 창구가 섬 켬 깃발(reactFlags)을 보기 · 편집 응답에만 싣는지 본다.

"""개편 1차 views-35 · 36 · 38 — 섬(editor.js)의 새 갈래는 React 판 주인이 넘기는 깃발로만
선다.

깃발은 층 · FAB 보기 · 편집 창구 응답의 `editor.data.reactFlags` 에만 실린다. 진입 함수
(`floor_view` · `fab_view` …)의 data 는 지금 앱 부품 data 와 견주는 값이라 그대로 두고, 화면
재료의 FAB 보기 부품 data(지문 덩이 `space_status/fab.viewer`)에도 싣지 않는다.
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


def test_view_and_editor_answers_carry_the_island_flags(fleet: Path) -> None:
    """층 · FAB 보기 · 편집 네 응답 모두 같은 깃발(같은 간격 · 선택 창 · 거리 — 모두 켬)을
    싣는다."""
    assert space_editor.ISLAND_FLAGS == {"evenGap": True, "selectPane": True, "distance": True}
    app = _api(fleet)
    floor = _floors_with_units(fleet)[0]
    for path in (
        f"/space/floors/{floor}/view",
        f"/space/floors/{floor}/editor",
        "/space/fab/view",
        "/space/fab/editor",
    ):
        answer = http(app, "GET", f"/api/v1{path}")
        assert answer.status == 200, path
        data = json.loads(answer.body)["data"]["editor"]["data"]
        assert data["reactFlags"] == space_editor.ISLAND_FLAGS, path


def test_entry_data_compared_with_the_current_page_has_no_flags(fleet: Path) -> None:
    """진입 함수 data(지금 앱 부품과 견주는 값)와 화면 재료 FAB 보기 data 에는 깃발이 없다 —
    응답 사본만 더한다(한 응답이 다음 응답의 깃발을 바꾸지 않는다)."""
    context = space_editor.open_context(str(fleet), today=None, as_of=None, basis=None)
    floor = space_editor.parse_floor(_floors_with_units(fleet)[0])
    view = space_editor.floor_view(context, floor)
    fab = space_editor.fab_view(context)
    assert "reactFlags" not in view.data and "reactFlags" not in fab.data
    payload = space_editor._island_payload(view)
    payload["data"]["reactFlags"]["evenGap"] = False
    assert "reactFlags" not in view.data
    assert space_editor.ISLAND_FLAGS["evenGap"] is True
