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


@pytest.fixture(autouse=True)
def _fresh_drafts() -> Any:
    """서버 편집본은 프로세스 메모리 한 벌이다 — 시험마다 비운다."""
    from capa_simulation.api.space_draft import STORE

    STORE.clear()
    yield
    STORE.clear()


@pytest.fixture(autouse=True)
def _served_data_dir(tmp_path: Path) -> Any:
    """창구는 기동 때 DB 폴더를 받은 서버에서만 DB 를 연다(`app.database()` — 결정 1). 이 파일의
    시험은 경로를 `settings` 에 직접 잡으므로 「폴더를 받았다」 표지만 세우고 끝에 되돌린다."""
    from capa_simulation.api import app

    before = app._SERVED["data_dir"]
    app.remember_data_dir(tmp_path)
    yield
    app._SERVED["data_dir"] = before


def _saved_fleet(
    database: Path, master: pd.DataFrame, *, inactive: dict[tuple[str, str], str] | None = None
) -> Path:
    """설비 마스터 하나를 저장본으로 세우고(비활성 층이 있으면 층 사용 상태도) 두 DB 경로를
    잡는다."""
    today = date.today()
    repository = DuckDBEquipmentRepository(database)
    repository.initialize()
    repository.save_snapshot(
        sample_equipment_baseline(), master, sample_downtime_schedule(anchor_date=today)
    )
    if inactive:
        repository.save_floor_states(inactive, expected_version=None, source="test")
    clear_equipment_repository()
    settings.EQUIPMENT_DUCKDB_PATH = database
    settings.DUCKDB_PATH = database.with_name(f"{database.stem}_simulation.duckdb")
    return database


@pytest.fixture
def fleet(tmp_path: Path) -> Path:
    """합성 데모 fleet 을 저장본 하나로 세운 설비 DB(오늘 기준)."""
    return _saved_fleet(
        tmp_path / "space_island.duckdb", sample_equipment_master(anchor_date=date.today())
    )


# 가장자리 표본 — 합성 데모 fleet 에 화면 짜맞춤 갈래가 갈리는 자리를 얹는다(값은 모두 합성).
EDGE_INACTIVE_FLOOR = ("C4", "2F")
EDGE_MODULE_PARENT = "DEMO-EDGE-MAIN"
_MODULE_SHARED_COLUMNS = (
    "Area Code",
    "공정대분류",
    "공정소분류",
    "Maker",
    "Model",
    "공정구분",
    "투자Capa",
    "투자구분",
    "사용기준",
)


def _edge_master() -> pd.DataFrame:
    """합성 데모 fleet + 가장자리: 층 미정 미배치(동만 있음) · 같은 층 미배치 · 레이아웃표시 N
    (레이아웃 제외) · 모듈 묶음(Main 설비 하나에 넷 — 설비지분 0.25) · 미확인(반입 일정 지남 ·
    실적 없음 · 계획)."""
    master = sample_equipment_master(anchor_date=date.today())
    located = master["X좌표"].notna()

    def copy_of(where: pd.Series, name: str, **values: object) -> dict[str, object]:
        row: dict[str, object] = master.loc[master.index[where][0]].to_dict()
        return {**row, "설비명": name, "X좌표": None, "Y좌표": None, **values}

    c1 = master["동"].eq("C1") & located
    c2_2f = master["동"].eq("C2") & master["층"].eq("2F") & located
    extra = pd.DataFrame(
        [
            copy_of(c1, "DEMO-EDGE-U1", 층=None),
            copy_of(c2_2f, "DEMO-EDGE-U2"),
            copy_of(c1, "DEMO-EDGE-X1", 동=None, 층=None, 레이아웃표시="N"),
        ]
    ).astype(master.dtypes.to_dict())
    edge = pd.concat([master, extra], ignore_index=True)
    modules = list(edge.index[edge["동"].eq("C2") & edge["층"].eq("3F")])[:4]
    edge.loc[modules, "Main 설비"] = EDGE_MODULE_PARENT
    for column in _MODULE_SHARED_COLUMNS:
        edge.loc[modules, column] = edge.loc[modules[0], column]
    overdue = edge.index[
        edge["반입일정"].lt(pd.Timestamp(date.today()))
        & edge["반입실적"].isna()
        & edge["Qual상태"].ne("완료")
        & edge["X좌표"].notna()
        & ~edge.index.isin(modules)
    ]
    edge.loc[overdue[:1], "반입상태"] = "계획"
    return edge


@pytest.fixture
def edge_fleet(tmp_path: Path) -> Path:
    """가장자리 표본 + 호기가 있는 비활성 층 하나."""
    return _saved_fleet(
        tmp_path / "space_edge.duckdb", _edge_master(), inactive={EDGE_INACTIVE_FLOOR: "UNUSED"}
    )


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


def _page_run(
    database: Path,
    calls: list[dict[str, Any]],
    *,
    floor: str | None,
    state: dict[str, Any] | None = None,
) -> tuple[AppTest, dict[str, Any]]:
    """지금 화면 한 회차 — 앱(위젯을 읽는다)과 부품에 마지막으로 넘긴 key · data."""
    app = AppTest.from_string(_page_script(PAGE, database), default_timeout=120)
    if floor is not None:
        app.query_params["floor"] = floor
    for name, value in (state or {}).items():
        app.session_state[name] = value
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    assert calls, "화면이 부품을 부르지 않았다"
    last: dict[str, Any] = calls[-1]
    return app, last


def _page_call(
    database: Path,
    calls: list[dict[str, Any]],
    *,
    floor: str | None,
    state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return _page_run(database, calls, floor=floor, state=state)[1]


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
        # 지금 화면이 받는 출력 다섯(레이아웃 인쇄의 빠진 설비명 · 실패 알림 `printNote` 까지).
        assert {"apply", "asOf", "focusHidden", "pick", "printNote"} <= set(mine.events)


def test_fab_view_matches_the_page(fleet: Path, captured: list[dict[str, Any]]) -> None:
    page = _page_call(fleet, captured, floor=None)
    context = space_editor.open_context(str(fleet), today=None, as_of=None, basis=None)
    mine = space_editor.fab_view(context)
    assert page["data"]["scope"] == "fab"
    assert _canonical(_island(mine)) == _canonical(page)
    assert {"apply", "asOf", "navigate"} <= set(mine.events)


def test_as_of_basis_and_arrival_follow_the_page(
    fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """기준일(페이더를 놓은 날) · 색 기준 투자Capa · 「반입 일정」 을 켠 회차도 같다. 「공식과
    견주기」 는 이 판(늘 공식 세션 — 공식 배치에는 견줄 것이 없다)에서 화면 · 창구 모두 잠겨 켜 둔
    세션 값 · 질의를 줘도 견줌 칸이 빈다(견줌 data 자체의 견줌이 아니다 — 잠김은 아래 토글 시험)."""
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
    assert page["data"]["compare"] is None and mine.data["compare"] is None
    assert _canonical(_island(mine)) == _canonical(page)


def _page_toggles(app: AppTest) -> dict[str, dict[str, Any]]:
    """화면 토글(이름 → 꺼짐 · 풍선)."""
    return {
        toggle.label: {"disabled": bool(toggle.disabled), "help": toggle.help}
        for toggle in app.toggle
    }


def _island_toggles(meta: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """창구 meta 의 토글(세우는 것만)을 화면 토글 꼴로 — 잠기면 꺼진 칸이고 풍선이 까닭이다."""
    return {
        item["label"]: {
            "disabled": item["lock"] is not None,
            "help": item["help"] if item["lock"] is None else item["lock"],
        }
        for item in meta["toggles"].values()
        if item.get("visible", True)
    }


def test_toggle_locks_follow_the_page(fleet: Path, captured: list[dict[str, Any]]) -> None:
    """「공식과 견주기」 · 「반입 일정」 의 잠김 · 풍선이 지금 화면 토글과 같다 — 공식 세션은
    견주기를 잠그고, 반입 일정은 FAB 전체 · 층 배치 편집 중에 잠근다."""
    app = _api(fleet)
    floor = _floors_with_units(fleet)[0]
    cases = (
        (floor, {COMPARE_KEY: True, ARRIVAL_KEY: True}, f"/space/floors/{floor}/view"),
        (None, {COMPARE_KEY: True, ARRIVAL_KEY: True}, "/space/fab/view"),
        (floor, {EDIT_MODE_KEY: True, ARRIVAL_KEY: True}, f"/space/floors/{floor}/editor"),
        (None, {FAB_EDIT_MODE_KEY: True}, "/space/fab/editor"),
    )
    for page_floor, state, path in cases:
        captured.clear()
        page_app, _ = _page_run(fleet, captured, floor=page_floor, state=state)
        page = _page_toggles(page_app)
        meta = json.loads(http(app, "GET", f"/api/v1{path}").body)["data"]["meta"]
        for label, item in _island_toggles(meta).items():
            assert page[label] == item, (path, label)
    official = space_editor.open_context(str(fleet), today=None, as_of=None, basis=None)
    assert space_editor.compare_lock(official, editing=False) is not None


def test_edit_toggle_is_hidden_below_the_save_grade_like_the_page(
    fleet: Path, captured: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """설비 · Space 저장 등급이 아니면 「배치 편집」 을 세우지 않는다(층 · FAB 모두) — 견주기 · 반입
    일정은 그대로 선다."""
    from capa_simulation.components import sso_identity

    real_can = sso_identity.viewer_can
    monkeypatch.setattr(
        sso_identity, "viewer_can", lambda action: action != "equipment.save" and real_can(action)
    )
    monkeypatch.setattr(space_editor, "_can_edit_layout", lambda: False)
    app = _api(fleet)
    floor = _floors_with_units(fleet)[0]
    for page_floor, path in ((floor, f"/space/floors/{floor}/view"), (None, "/space/fab/view")):
        captured.clear()
        page_app, _ = _page_run(fleet, captured, floor=page_floor)
        page = _page_toggles(page_app)
        meta = json.loads(http(app, "GET", f"/api/v1{path}").body)["data"]["meta"]
        assert space_editor.EDIT_LABEL not in page and meta["toggles"]["edit"]["visible"] is False
        assert page == _island_toggles(meta), path


def test_floor_jump_lists_the_floors_the_page_lists(
    edge_fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """「층 바로 가기」 선택지는 사용 층과 지금 연 층이다 — FAB 에서는 비활성 층이 빠지고, 비활성
    층을 열면 그 층이 남는다(화면 `selectable_floor_keys(keep=연 층)`)."""
    from capa_simulation.services.fab_layout import floor_param

    app = _api(edge_fleet)
    inactive = floor_param(EDGE_INACTIVE_FLOOR)
    for page_floor, path in (
        (None, "/space/fab/view"),
        (inactive, f"/space/floors/{inactive}/view"),
        ("C1-1F", "/space/floors/C1-1F/view"),
    ):
        captured.clear()
        page_app, _ = _page_run(edge_fleet, captured, floor=page_floor)
        meta = json.loads(http(app, "GET", f"/api/v1{path}").body)["data"]["meta"]
        jump = next(box for box in page_app.selectbox if box.label == meta["floorJump"])
        mine = [item["label"] for item in meta["floors"] if item["selectable"]]
        assert list(jump.options) == mine, path
        assert ("C4 2F" in mine) is (page_floor == inactive)


def test_assets_are_the_registered_component_text() -> None:
    """등록 글 — 날짜 칸 조각을 넣은 html · 날짜 칸 css 를 앞에 둔 css · 떠나기 조각 + 날짜 칸 +
    편집기 js(모듈 기본 내보내기 하나)."""
    assets = space_editor.editor_assets()
    assert space_layout_editor.DATE_PANEL_SLOT not in assets["html"]
    assert 'class="sle' in assets["html"]
    assert assets["js"].count("export default function") == 1
    assert "capa-leaving" in assets["js"]
    # 레이아웃 인쇄의 맞추는 셈(`print_fit.js`)이 편집기 앞에 이어진, 부품이 등록한 js 그대로다.
    assert assets["js"] == space_layout_editor._EDITOR_JS
    assert assets["js"].index("function printChoice(") < assets["js"].index(
        "export default function"
    )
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
    assert set(assets) == {"html", "css", "digest", "module"}
    assert http(app, "GET", "/api/v1/space/floors/X9-9F/view").status == 422
    assert http(app, "GET", "/api/v1/space/floors/C1-1F/view?asOf=2026-13-40").status == 422
    assert http(app, "GET", "/api/v1/space/floors/C1-1F/view?basis=x").status == 422


def test_print_note_route_answers_the_page_alarm_text(fleet: Path) -> None:
    """층 보기 「레이아웃 인쇄」 알림 창구 — 빠진 설비명은 안내(FL-02), 인쇄 문서를 짓지 못함은
    오류(FL-04)이고 글은 지금 화면 콜백이 쓰는 `print_note_text` 그대로다. 알릴 것이 없는 값은 글 ·
    코드가 None, 객체가 아닌 값 · 모르는 층은 422."""
    app = _api(fleet)
    floor = _floors_with_units(fleet)[0]
    key = space_editor.parse_floor(floor)

    def note(body: bytes) -> tuple[int, Any]:
        answer = http(
            app,
            "POST",
            f"/api/v1/space/floors/{floor}/print-note",
            body=body,
            headers={"content-type": "application/json"},
        )
        return answer.status, json.loads(answer.body)

    hidden = {"epoch": "e1", "hidden": 2, "minPt": 6}
    status, body = note(json.dumps(hidden).encode())
    assert status == 200
    assert body["data"] == {
        "text": space_layout_editor.print_note_text(key, hidden),
        "kind": "info",
        "code": "FL-02",
    }
    assert "설비명 2개를 빼고 찍었습니다(최소 6pt)" in body["data"]["text"]
    status, body = note(json.dumps({"epoch": "e1", "failed": True}).encode())
    assert status == 200 and body["data"]["kind"] == "error" and body["data"]["code"] == "FL-04"
    assert body["data"]["text"].endswith("인쇄 문서를 만들지 못했습니다 — 다시 눌러 봅니다")
    status, body = note(json.dumps({"epoch": "e1", "hidden": 0}).encode())
    assert status == 200 and body["data"] == {"text": None, "kind": "info", "code": None}
    status, body = note(b"[1]")
    assert status == 422 and body["error"] == "bad_print_note"
    assert body["message"] == "인쇄 알림값은 객체입니다."
    status, body = note(b"{")
    assert status == 422 and body["message"] == "인쇄 알림값이 JSON 이 아닙니다."
    bad = http(
        app,
        "POST",
        "/api/v1/space/floors/X9-9F/print-note",
        body=json.dumps(hidden).encode(),
        headers={"content-type": "application/json"},
    )
    assert bad.status == 422


def test_routes_refuse_without_a_served_data_dir(fleet: Path) -> None:
    """DB 폴더 없이 뜬 서버면 층 · FAB 보기는 503 으로 거절한다 — 저장소 `data/` 로 떨어지지 않는다
    (다른 창구의 `app.database()` 와 같다, 결정 1)."""
    from capa_simulation.api import app as api

    app = _api(fleet)
    api.remember_data_dir(None)
    floor = _floors_with_units(fleet)[0]
    view = http(app, "GET", f"/api/v1/space/floors/{floor}/view")
    assert view.status == 503 and json.loads(view.body)["error"] == "no_data_dir"
    assert http(app, "GET", "/api/v1/space/fab/view").status == 503


EDIT_MODE_KEY = "space_layout_edit_mode"
FAB_EDIT_MODE_KEY = "space_fab_edit_mode"


def test_floor_editor_matches_the_page(fleet: Path, captured: list[dict[str, Any]]) -> None:
    """배치 편집기(편집본 = 저장본 회차)도 같다 — 「호기 정보」 창 칸 고치기 재료(`sheetEdit` — 칸
    꼴 · 잠금 · 원래 글)까지."""
    floor = _floors_with_units(fleet)[0]
    page = _page_call(fleet, captured, floor=floor, state={EDIT_MODE_KEY: True})
    assert page["key"].startswith("space_layout_editor_")
    context = space_editor.open_context(str(fleet), today=None, as_of=None, basis=None)
    mine = _canonical(_island(space_editor.floor_editor(context, space_editor.parse_floor(floor))))
    expected = _canonical(page)
    assert expected["data"]["sheetEdit"] is not None
    assert expected["data"]["sheetEdit"]["rows"]
    assert mine == expected


def test_fab_editor_matches_the_page(fleet: Path, captured: list[dict[str, Any]]) -> None:
    page = _page_call(fleet, captured, floor=None, state={FAB_EDIT_MODE_KEY: True})
    context = space_editor.open_context(str(fleet), today=None, as_of=None, basis=None)
    assert _canonical(_island(space_editor.fab_editor(context))) == _canonical(page)


def test_apply_runs_the_page_checks_into_the_server_draft_and_writes_no_db(fleet: Path) -> None:
    """적용은 지금 검증을 돌려 서버 편집본에 얹는다(편집본 세대가 올라 편집기 epoch 가 바뀐다) —
    옛 epoch 는 거절, 「호기 정보」 창 칸만 고친 적용도 받는다. DB 는 그대로(저장은 「배치 저장」
    몫)."""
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
    assert accepted["draft"]["changes"] == 1 and accepted["generation"] == 2
    assert apply({**body, "epoch": "old"})["accepted"] is False
    # 받은 적용 뒤의 편집기는 새 세대 epoch 로 선다 — 앞 epoch 는 「다시 서는 사이」 로 거절한다.
    assert apply(body)["accepted"] is False
    again = json.loads(http(app, "GET", f"/api/v1/space/floors/{floor}/editor").body)["data"]
    fresh = again["editor"]["data"]["epoch"]
    assert fresh != data["epoch"] and again["meta"]["generation"] == 2
    cells = [{"id": unit["id"], "col": "투자구분", "text": "개발"}]
    only_cells = {**body, "epoch": fresh, "changes": [], "cells": cells}
    answer = apply(only_cells)
    assert answer["accepted"] is True, answer
    assert answer["message"] == (
        f"{floor.replace('-', ' ')} 「호기 정보」 칸 1개를 편집본에 적용했습니다. 저장해야 다른 "
        "사람 화면에 반영됩니다."
    )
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
    앱(`#F7F8FA` · `#FFFFFF`)과 달라진다(결정 9). `--st-font` 도 공용 글꼴 토큰(R1)이 테마 무관
    상수로 지금 앱 값을 두므로 섬은 물려받는다."""
    tokens = TOKENS_CSS.read_text(encoding="utf-8")
    light = _css_block(tokens, ':root,\n:root[data-theme="light"]')
    constants = _css_block(tokens, ":root")
    own = _css_block(ISLAND_CSS.read_text(encoding="utf-8"), ".capa-space-island")
    for name in INHERITED_ST_VARIABLES:
        assert f"{name}:" in light, name
        assert f"{name}:" not in own, name
    assert "--st-background-color: #F7F8FA;" in light
    assert "--st-secondary-background-color: #FFFFFF;" in light
    assert '--st-font: "Source Sans", sans-serif;' in constants
    assert "--st-font:" not in own


def _edge_context(database: Path) -> space_editor.SpaceContext:
    return space_editor.open_context(str(database), today=None, as_of=None, basis=None)


def test_edge_fleet_views_match_the_page(edge_fleet: Path, captured: list[dict[str, Any]]) -> None:
    """가장자리 표본(비활성 층 · 층 미정 · 동·층 미정 · 레이아웃 제외 · 모듈 지분 · 미확인)에서도 층
    보기 · FAB 보기가 지금 화면과 통째로 같다 — 표본이 그 갈래를 실제로 드는지 먼저 본다."""
    from capa_simulation.services.fab_layout import FLOOR_KEYS, floor_param

    context = _edge_context(edge_fleet)
    floors = _floors_with_units(edge_fleet)
    inactive = floor_param(EDGE_INACTIVE_FLOOR)
    assert inactive in floors and EDGE_INACTIVE_FLOOR in context.floor_states.inactive
    assert not context.rows["excluded"].empty and not context.rows["unplaced"].empty
    fab = space_editor.fab_view(context)
    assert "동·층 미정" in fab.data["summary"] and "비활성 층 9대" in fab.data["summary"]
    assert fab.data["unconfirmed"] > 0
    c1 = space_editor.floor_view(context, ("C1", "1F"))
    assert "층 미정 미배치" in c1.data["summary"]
    modules = space_editor.floor_view(context, ("C2", "3F"))
    assert any(item["share"] < 1 for item in modules.data["items"])
    empty = next(
        floor_param(key)
        for key in FLOOR_KEYS
        if floor_param(key) not in floors and key not in context.floor_states.inactive
    )
    for floor in [*floors, empty]:
        captured.clear()
        page = _page_call(edge_fleet, captured, floor=floor)
        assert page["key"].startswith("space_layout_viewer_"), (floor, page["key"])
        mine = space_editor.floor_view(_edge_context(edge_fleet), space_editor.parse_floor(floor))
        assert _canonical(_island(mine)) == _canonical(page), floor
    captured.clear()
    page = _page_call(edge_fleet, captured, floor=None)
    assert _canonical(_island(space_editor.fab_view(_edge_context(edge_fleet)))) == _canonical(page)


def test_edge_fleet_editors_match_the_page(
    edge_fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """가장자리 표본의 층 편집기(비활성 층 포함 — 층 고르기 목록에 그 층을 남긴다) · FAB 편집기도
    같다."""
    from capa_simulation.services.fab_layout import floor_param

    inactive = floor_param(EDGE_INACTIVE_FLOOR)
    for floor in _floors_with_units(edge_fleet):
        captured.clear()
        page = _page_call(edge_fleet, captured, floor=floor, state={EDIT_MODE_KEY: True})
        assert page["key"].startswith("space_layout_editor_"), (floor, page["key"])
        context = _edge_context(edge_fleet)
        mine = _canonical(
            _island(space_editor.floor_editor(context, space_editor.parse_floor(floor)))
        )
        expected = _canonical(page)
        assert expected["data"]["sheetEdit"] is not None
        assert mine == expected, floor
        if floor == inactive:
            assert "C4 2F" in mine["data"]["floors"]
    captured.clear()
    page = _page_call(edge_fleet, captured, floor=None, state={FAB_EDIT_MODE_KEY: True})
    mine = _canonical(_island(space_editor.fab_editor(_edge_context(edge_fleet))))
    assert mine == _canonical(page)


def test_as_of_outside_the_range_is_clamped_like_the_page(
    fleet: Path, captured: list[dict[str, Any]]
) -> None:
    """범위 밖 기준일은 지금 화면처럼 끝날로 당긴다(창구 질의 · 화면 세션 값 모두)."""
    floor = _floors_with_units(fleet)[0]
    far = date.today() + timedelta(days=3 * 366)
    page = _page_call(fleet, captured, floor=floor, state={AS_OF_KEY: far})
    context = space_editor.open_context(str(fleet), today=None, as_of=far, basis=None)
    assert context.as_of == context.as_of_bounds[1] < far
    mine = space_editor.floor_view(context, space_editor.parse_floor(floor))
    assert _canonical(_island(mine)) == _canonical(page)
    app = _api(fleet)
    meta = json.loads(
        http(app, "GET", f"/api/v1/space/floors/{floor}/view?asOf={far.isoformat()}").body
    )["data"]["meta"]
    assert meta["asOf"] == meta["asOfRange"][1]


def test_fab_apply_refuses_a_canvas_the_drawn_layout_does_not_fit(fleet: Path) -> None:
    """요소를 모두 지우면 기본 배치를 그린다 — 그 배치가 들지 않는 작은 캔버스는 지금 검증
    (`require_fab_layout_fits`)대로 거절한다."""
    app = _api(fleet)
    fab = json.loads(http(app, "GET", "/api/v1/space/fab/editor").body)["data"]["editor"]["data"]
    answer = json.loads(
        http(
            app,
            "POST",
            "/api/v1/space/fab/apply",
            body=json.dumps(
                {
                    "epoch": fab["epoch"],
                    "changes": [],
                    "canvas": {"width": 20, "height": 20},
                    "marks": [],
                }
            ).encode(),
        ).body
    )["data"]
    assert answer["accepted"] is False
    assert "FAB 캔버스 20 × 20 밖" in answer["message"]


def test_new_unit_lock_refuses_created_units(fleet: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """새 호기 잠금(`edit_mode.new_units` 거짓)이면 새 호기를 넣는 적용을 그 까닭으로 거절한다 —
    잠금이 없으면 같은 적용을 받는다."""
    from dataclasses import replace

    app = _api(fleet)
    floor = _floors_with_units(fleet)[0]
    data = json.loads(http(app, "GET", f"/api/v1/space/floors/{floor}/editor").body)["data"][
        "editor"
    ]["data"]
    process = data["newUnit"]["processes"][0]
    body = {
        "epoch": data["epoch"],
        "cells": [],
        "changes": [
            {
                "id": "DEMO-EDGE-NEW",
                "created": {"process": process, "existing": True},
                "placed": False,
                "w": 10,
                "h": 10,
            }
        ],
        "ghosts": [],
        "renames": [],
        "canvas": None,
        "marks": None,
        "groupLabels": [],
        "stack": None,
    }

    def apply() -> dict[str, Any]:
        answer = http(
            app,
            "POST",
            f"/api/v1/space/floors/{floor}/apply",
            body=json.dumps(body).encode(),
            headers={"content-type": "application/json"},
        )
        result: dict[str, Any] = json.loads(answer.body)["data"]
        return result

    assert apply()["draft"]["created"] == ["DEMO-EDGE-NEW"]
    # 받은 적용은 서버 편집본에 얹혀 세대가 오른다 — 같은 epoch 로 다시 보내려면 편집본을 비운다.
    from capa_simulation.api.space_draft import STORE

    STORE.clear()
    real = space_editor._edit_mode
    monkeypatch.setattr(
        space_editor,
        "_edit_mode",
        lambda context, draft=None: replace(
            real(context, draft), new_units=False, new_unit_reason="새 호기 잠금 시험"
        ),
    )
    refused = apply()
    assert refused["accepted"] is False and "새 호기 잠금 시험" in refused["message"]


def test_editor_module_is_a_same_origin_script_file(fleet: Path) -> None:
    """등록 js 는 같은 출처 파일(지문 붙은 주소)로 낸다 — 화면 묶음 머리 권고
    `Content-Security-Policy: default-src 'self'` 에서도 `import()` 가 서고(Blob 주소는 'self' 가
    아니다), 등록 글 응답에는 js 를 싣지 않는다. 지문이 다르면 404."""
    app = _api(fleet)
    assets = json.loads(http(app, "GET", "/api/v1/space/editor/assets").body)["data"]
    registered = space_editor.editor_assets()
    assert assets["module"] == f"/space/editor/module/{registered['digest']}.js"
    assert assets["digest"] == registered["digest"]
    module = http(app, "GET", f"/api/v1{assets['module']}")
    assert module.status == 200
    assert module.header("content-type") == "text/javascript; charset=utf-8"
    assert module.header("x-content-type-options") == "nosniff"
    assert "immutable" in (module.header("cache-control") or "")
    assert module.body.decode("utf-8") == registered["js"]
    stale = http(app, "GET", "/api/v1/space/editor/module/0000000000000000.js")
    assert stale.status == 404 and stale.header("cache-control") == "no-store"


def _lazy_imports_in(source: str) -> set[str]:
    """함수 안에서 들이는 모듈(꾸러미 말고 모듈) 가운데 capa_simulation · pandas(무거운 쪽)."""
    import ast
    import importlib.util

    found: set[str] = set()
    for function in ast.walk(ast.parse(source)):
        if not isinstance(function, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        for node in ast.walk(function):
            if isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module, *(f"{node.module}.{alias.name}" for alias in node.names)]
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            else:
                continue
            for name in names:
                if name != "pandas" and not name.startswith("capa_simulation."):
                    continue
                try:
                    spec = importlib.util.find_spec(name)
                except ModuleNotFoundError:
                    spec = None
                # 꾸러미(`from capa_simulation.components import x`)는 아래 모듈과 함께 든다.
                if spec is not None and spec.submodule_search_locations is None:
                    found.add(name)
    return found


def test_lazy_imports_are_warmed_once_before_any_handler(
    fleet: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """처리기 안에서 들이는 무거운 모듈은 모두 `_warm_imports` 목록에 있고, 창구 경로마다 처리기가
    먼저 그것을 부른다 — 갓 띄운 프로세스의 동시 첫 요청이 반쯤 들인 모듈로 넘어지지 않게."""
    folder = Path(space_editor.__file__).parent
    missing: set[str] = set()
    # 화면 창구(`space_status`) · 편집본(`space_draft`) · 필요 단축 보기(`space_layer`) · 설비 상태
    # · 효율 차이 보기(`space_live`)도 같은 데우기를 탄다 — 화면이 첫 요청 넷을 한꺼번에 보낸다(등록
    # 글 · 도면 · 화면 묶음 · 저장 안 한 배치 상자).
    names = (
        "space_editor.py",
        "space_status.py",
        "space_draft.py",
        "space_layer.py",
        "space_live.py",
    )
    for name in names:
        missing |= _lazy_imports_in((folder / name).read_text(encoding="utf-8"))
    missing -= set(space_editor._LAZY_MODULES)
    assert not missing, sorted(missing)
    calls: list[str] = []
    real = space_editor._warm_imports

    def counted() -> None:
        calls.append("warm")
        real()

    monkeypatch.setattr(space_editor, "_warm_imports", counted)
    app = _api(fleet)
    floor = _floors_with_units(fleet)[0]
    digest = space_editor.editor_assets()["digest"]
    for method, path in (
        ("GET", "/space/editor/assets"),
        ("GET", f"/space/editor/module/{digest}.js"),
        ("GET", "/space/fab/view"),
        ("GET", f"/space/floors/{floor}/view"),
        ("GET", "/space/fab/editor"),
        ("GET", f"/space/floors/{floor}/editor"),
        ("POST", "/space/fab/apply"),
        ("POST", f"/space/floors/{floor}/apply"),
        ("POST", f"/space/floors/{floor}/sheet-check"),
    ):
        calls.clear()
        http(app, method, f"/api/v1{path}", body=b'{"epoch": "old"}' if method == "POST" else b"")
        assert calls, path


COLD_START = """
import json, sys, threading
from pathlib import Path
from asgi_driver import http
from starlette.applications import Starlette
from starlette.routing import Mount
from capa_simulation import settings
from capa_simulation.api import space_editor
from capa_simulation.api.app import ApiHeaders, remember_data_dir

settings.EQUIPMENT_DUCKDB_PATH = Path(sys.argv[1])
settings.DUCKDB_PATH = Path(sys.argv[2])
remember_data_dir(Path(sys.argv[1]).parent)
app = ApiHeaders(Starlette(routes=[Mount("/api/v1", routes=space_editor.routes())]))
paths = ["/space/editor/assets", f"/space/floors/{sys.argv[3]}/view", "/space/fab/view"]
out = {}

def hit(path):
    try:
        out[path] = http(app, "GET", "/api/v1" + path).status
    except Exception as error:
        out[path] = type(error).__name__ + ": " + str(error)[:200]

threads = [threading.Thread(target=hit, args=(path,)) for path in paths]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
print(json.dumps(out, ensure_ascii=False))
"""


def test_concurrent_first_requests_in_a_fresh_process(fleet: Path) -> None:
    """갓 띄운 프로세스에 등록 글 · 층 보기 · FAB 보기를 한꺼번에 보내도 모두 200 이다(화면이 처음
    여는 꼴 — 잠금 없이는 반쯤 들인 pandas · streamlit 으로 넘어지는 것을 재확인에서 봤다)."""
    import os
    import subprocess
    import sys

    floor = _floors_with_units(fleet)[0]
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(
            [
                str(PROJECT_ROOT / "src"),
                str(PROJECT_ROOT / "tests"),
                os.environ.get("PYTHONPATH", ""),
            ]
        ),
        "CAPA_SSO": "off",
        "PYTHONIOENCODING": "utf-8",
    }
    done = subprocess.run(
        [sys.executable, "-c", COLD_START, str(fleet), str(settings.DUCKDB_PATH), floor],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        timeout=600,
        check=False,
    )
    assert done.returncode == 0, done.stderr[-2000:]
    answers = json.loads(done.stdout.strip().splitlines()[-1])
    assert set(answers.values()) == {200}, answers


def test_operational_routes_ignore_the_today_query(
    fleet: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """운영 창구는 질의 `today` 로 업무 「오늘」 을 바꾸지 않는다(지금 앱에 없는 길) — 지문 · 시험
    스위치(`CAPA_WEB_TODAY_QUERY=1`)를 켠 판에서만 받는다."""
    app = _api(fleet)
    floor = _floors_with_units(fleet)[0]
    past = date.today() - timedelta(days=400)
    path = f"/api/v1/space/floors/{floor}/view?today={past.isoformat()}"
    monkeypatch.delenv(space_editor.TODAY_QUERY_ENV, raising=False)
    meta = json.loads(http(app, "GET", path).body)["data"]["meta"]
    assert meta["today"] == date.today().isoformat()
    monkeypatch.setenv(space_editor.TODAY_QUERY_ENV, "1")
    meta = json.loads(http(app, "GET", path).body)["data"]["meta"]
    assert meta["today"] == past.isoformat()
    assert http(app, "GET", "/api/v1/space/fab/view?today=2026-02-30").status == 422
