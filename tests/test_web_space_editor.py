# Purpose: Space 편집기 섬 창구가 지금 Space 현황 화면이 부품에 넘기는 data 와 통째로 같은지 지킨다.

"""새 서버 Space 편집기 섬 창구(`api.space_editor`).

지금 화면(`app_pages/space_status.py`)을 AppTest 로 돌려 부품(`space_layout_editor._EDITOR`)에 넘긴
key · data 를 붙잡고, 같은 DB · 같은 날로 창구가 지은 것과 **통째로** 견준다 — 호기 상자
(id · 자리 · 크기 · 면 · 글자 · 단계) · 범례 · 요약 · 호기 정보 창 · 팔레트 · epoch 까지. 창구는
화면 파일을 부르지 않고 같은 재료 함수로 짠다(화면 파일은 import 하면 화면을 그린다).

DB 는 합성 데모 fleet(`equipment_samples` — 오늘 기준)을 저장본 하나로 세운 사본이다.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http
from streamlit.testing.v1 import AppTest
from test_equipment_pages import PROJECT_ROOT, _page_script

from capa_simulation import settings
from capa_simulation.api import space_editor
from capa_simulation.components import space_layout_editor
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_samples import (
    sample_downtime_schedule,
    sample_equipment_baseline,
    sample_equipment_master,
)
from capa_simulation.services.space_color_basis import COLOR_BASIS_CAPA

PAGE = PROJECT_ROOT / "app_pages" / "space_status.py"
COLOR_BASIS_KEY = "space_color_basis"
AS_OF_KEY = "space_status_as_of"
COMPARE_KEY = "space_compare_official_v1"
ARRIVAL_KEY = "space_arrival_dates_v1"


@pytest.fixture
def fleet(tmp_path: Path) -> Path:
    """합성 데모 fleet 을 저장본 하나로 세운 설비 DB(오늘 기준)."""
    today = date.today()
    database = tmp_path / "space_island.duckdb"
    repository = DuckDBEquipmentRepository(database)
    repository.initialize()
    repository.save_snapshot(
        sample_equipment_baseline(),
        sample_equipment_master(anchor_date=today),
        sample_downtime_schedule(anchor_date=today),
    )
    clear_equipment_repository()
    settings.EQUIPMENT_DUCKDB_PATH = database
    settings.DUCKDB_PATH = database.with_name(f"{database.stem}_simulation.duckdb")
    return database


@pytest.fixture
def captured(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """지금 화면이 부품에 넘긴 key · data(부르는 차례)."""
    calls: list[dict[str, Any]] = []

    def stand_in(**kwargs: Any) -> None:
        calls.append({"key": kwargs["key"], "data": kwargs["data"]})

    monkeypatch.setattr(space_layout_editor, "_EDITOR", stand_in)
    return calls


def _canonical(value: object) -> Any:
    return json.loads(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str))


def _page_call(
    database: Path,
    calls: list[dict[str, Any]],
    *,
    floor: str | None,
    state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    app = AppTest.from_string(_page_script(PAGE, database), default_timeout=120)
    if floor is not None:
        app.query_params["floor"] = floor
    for name, value in (state or {}).items():
        app.session_state[name] = value
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    assert calls, "화면이 부품을 부르지 않았다"
    last: dict[str, Any] = calls[-1]
    return last


def _island(call: space_editor.EditorCall) -> dict[str, Any]:
    return {"key": call.key, "data": call.data}


def _floors_with_units(database: Path) -> list[str]:
    context = space_editor.open_context(str(database), today=None, as_of=None, basis=None)
    located: pd.DataFrame = context.rows["located"]
    pairs = sorted({(str(b), str(f)) for b, f in zip(located["동"], located["층"], strict=True)})
    return [f"{building}-{floor}" for building, floor in pairs]


def test_floor_view_matches_the_page_on_every_floor_with_units(
    fleet: Path, captured: list[dict[str, Any]]
) -> None:
    floors = _floors_with_units(fleet)
    assert len(floors) >= 2, floors
    for floor in floors:
        captured.clear()
        page = _page_call(fleet, captured, floor=floor)
        context = space_editor.open_context(str(fleet), today=None, as_of=None, basis=None)
        mine = space_editor.floor_view(context, space_editor.parse_floor(floor))
        assert page["data"]["mode"] == "view" and page["data"]["scope"] == "floor"
        assert page["data"]["items"], floor
        assert _canonical(_island(mine)) == _canonical(page), floor
        # 지금 화면이 받는 출력 넷(인쇄 갈래가 합쳐지면 `printNote` 가 더해진다).
        assert {"apply", "asOf", "focusHidden", "pick"} <= set(mine.events)


def test_fab_view_matches_the_page(fleet: Path, captured: list[dict[str, Any]]) -> None:
    page = _page_call(fleet, captured, floor=None)
    context = space_editor.open_context(str(fleet), today=None, as_of=None, basis=None)
    mine = space_editor.fab_view(context)
    assert page["data"]["scope"] == "fab"
    assert _canonical(_island(mine)) == _canonical(page)
    assert {"apply", "asOf", "navigate"} <= set(mine.events)


def test_as_of_basis_and_compare_follow_the_page(
    fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """기준일(페이더를 놓은 날) · 색 기준 투자Capa · 「공식과 견주기」 · 「반입 일정」 을 켠 회차도
    같다."""
    floor = _floors_with_units(fleet)[0]
    released = date.today() + timedelta(days=45)
    page = _page_call(
        fleet,
        captured,
        floor=floor,
        state={
            AS_OF_KEY: released,
            COLOR_BASIS_KEY: COLOR_BASIS_CAPA,
            COMPARE_KEY: True,
            ARRIVAL_KEY: True,
        },
    )
    context = space_editor.open_context(
        str(fleet), today=None, as_of=released, basis=COLOR_BASIS_CAPA
    )
    mine = space_editor.floor_view(
        context, space_editor.parse_floor(floor), compare=True, arrival=True
    )
    assert page["data"]["asOf"] == released.isoformat()
    assert page["data"]["arrivalDates"] is True
    assert _canonical(_island(mine)) == _canonical(page)


def test_assets_are_the_registered_component_text() -> None:
    """등록 글 — 날짜 칸 조각을 넣은 html · 날짜 칸 css 를 앞에 둔 css · 떠나기 조각 + 날짜 칸 +
    편집기 js(모듈 기본 내보내기 하나)."""
    assets = space_editor.editor_assets()
    assert space_layout_editor.DATE_PANEL_SLOT not in assets["html"]
    assert 'class="sle' in assets["html"]
    assert assets["js"].count("export default function") == 1
    assert "capa-leaving" in assets["js"]
    assert len(assets["digest"]) == 16


def _api(database: Path) -> Any:
    """창구 경로만 꽂은 작은 앱(통합 전 — `api_app()` 에 붙일 경로 그대로)."""
    from starlette.applications import Starlette
    from starlette.routing import Mount

    from capa_simulation.api.app import ApiHeaders

    settings.EQUIPMENT_DUCKDB_PATH = database
    return ApiHeaders(Starlette(routes=[Mount("/api/v1", routes=space_editor.routes())]))


def test_routes_answer_in_the_envelope(fleet: Path) -> None:
    app = _api(fleet)
    floor = _floors_with_units(fleet)[0]
    view = http(app, "GET", f"/api/v1/space/floors/{floor}/view")
    assert view.status == 200 and view.header("x-capa-api") == "1"
    body = json.loads(view.body)
    assert body["data"]["editor"]["data"]["scope"] == "floor"
    assert body["data"]["meta"]["floors"][0]["param"] == "C1-1F"
    assert http(app, "GET", "/api/v1/space/fab/view").status == 200
    assets = json.loads(http(app, "GET", "/api/v1/space/editor/assets").body)["data"]
    assert set(assets) == {"html", "css", "js", "digest"}
    assert http(app, "GET", "/api/v1/space/floors/X9-9F/view").status == 422
    assert http(app, "GET", "/api/v1/space/floors/C1-1F/view?asOf=2026-13-40").status == 422
    assert http(app, "GET", "/api/v1/space/floors/C1-1F/view?basis=x").status == 422


EDIT_MODE_KEY = "space_layout_edit_mode"
FAB_EDIT_MODE_KEY = "space_fab_edit_mode"


def test_floor_editor_matches_the_page_except_the_sheet_cell_editing(
    fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """배치 편집기(편집본 = 저장본 회차)도 같다 — 「호기 정보」 창 칸 고치기 재료(`sheetEdit`)만 이
    판이 싣지 않는다(창 칸 확인 왕복을 짓지 않음)."""
    floor = _floors_with_units(fleet)[0]
    page = _page_call(fleet, captured, floor=floor, state={EDIT_MODE_KEY: True})
    assert page["key"].startswith("space_layout_editor_")
    context = space_editor.open_context(str(fleet), today=None, as_of=None, basis=None)
    mine = _canonical(_island(space_editor.floor_editor(context, space_editor.parse_floor(floor))))
    expected = _canonical(page)
    assert expected["data"].pop("sheetEdit") is not None
    assert mine["data"].pop("sheetEdit") is None
    assert mine == expected


def test_fab_editor_matches_the_page(fleet: Path, captured: list[dict[str, Any]]) -> None:
    page = _page_call(fleet, captured, floor=None, state={FAB_EDIT_MODE_KEY: True})
    context = space_editor.open_context(str(fleet), today=None, as_of=None, basis=None)
    assert _canonical(_island(space_editor.fab_editor(context))) == _canonical(page)


def test_apply_runs_the_page_checks_and_writes_nothing(fleet: Path) -> None:
    """적용은 지금 검증만 돌려 편집본 꼴을 낸다 — 옛 epoch · 창 칸 고치기는 거절, DB 는 그대로."""
    app = _api(fleet)
    floor = _floors_with_units(fleet)[0]
    before = fleet.read_bytes()
    editor = json.loads(http(app, "GET", f"/api/v1/space/floors/{floor}/editor").body)["data"]
    data = editor["editor"]["data"]
    unit = next(item for item in data["items"] if item["placed"] and not item["group"])
    change = {key: unit[key] for key in ("id", "x", "y", "w", "h")}
    body: dict[str, Any] = {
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

    def apply(payload: dict[str, Any]) -> dict[str, Any]:
        answer = http(
            app,
            "POST",
            f"/api/v1/space/floors/{floor}/apply",
            body=json.dumps(payload).encode(),
            headers={"content-type": "application/json"},
        )
        assert answer.status == 200
        result: dict[str, Any] = json.loads(answer.body)["data"]
        return result

    accepted = apply(body)
    assert accepted["accepted"] is True, accepted
    assert accepted["draft"]["changes"] == 1
    assert apply({**body, "epoch": "old"})["accepted"] is False
    cells = [{"id": unit["id"], "col": "공정구분", "text": "PKG"}]
    assert "칸 고치기" in apply({**body, "cells": cells})["message"]
    fab = json.loads(http(app, "GET", "/api/v1/space/fab/editor").body)["data"]["editor"]["data"]
    fab_answer = http(
        app,
        "POST",
        "/api/v1/space/fab/apply",
        body=json.dumps(
            {"epoch": fab["epoch"], "changes": [], "canvas": None, "marks": None}
        ).encode(),
    )
    assert json.loads(fab_answer.body)["data"]["accepted"] is True
    assert fleet.read_bytes() == before


ISLAND_CSS = PROJECT_ROOT / "frontend" / "src" / "space" / "island.css"
TOKENS_CSS = PROJECT_ROOT / "frontend" / "src" / "tokens" / "gen" / "tokens.css"
# 토큰이 :root(밝은 · 어두운 테마)에 지금 앱 값 그대로 두는 Streamlit 변수 — 섬은 물려받기만 한다.
INHERITED_ST_VARIABLES = (
    "--st-background-color",
    "--st-secondary-background-color",
    "--st-text-color",
    "--st-border-color",
    "--st-primary-color",
    "--st-base-radius",
)


def _css_block(css: str, selector: str) -> str:
    start = css.index(selector + " {")
    return css[start : css.index("}", start)]


def test_island_inherits_the_streamlit_variables_from_the_tokens() -> None:
    """섬 칸은 날짜 칸 조각이 읽는 `--st-*` 를 덮지 않는다 — 덮으면 팝업 바탕 · 둘째 바탕이 지금
    앱(`#F7F8FA` · `#FFFFFF`)과 달라진다(결정 9). 토큰에 없는 `--st-font` 만 지금 앱 값으로 둔다."""
    tokens = TOKENS_CSS.read_text(encoding="utf-8")
    light = _css_block(tokens, ':root,\n:root[data-theme="light"]')
    own = _css_block(ISLAND_CSS.read_text(encoding="utf-8"), ".capa-space-island")
    for name in INHERITED_ST_VARIABLES:
        assert f"{name}:" in light, name
        assert f"{name}:" not in own, name
    assert "--st-background-color: #F7F8FA;" in light
    assert "--st-secondary-background-color: #FFFFFF;" in light
    assert "--st-font:" not in tokens
    assert '--st-font: "Source Sans", sans-serif;' in own
