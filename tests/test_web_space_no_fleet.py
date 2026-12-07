# Purpose: 호기 없는 설비 DB 의 Space 창구가 지금 화면 「샘플 데이터」 끈 모습과 같은지 본다.

"""새 서버 Space 창구 — 호기 없는 화면(11차 SAMPLE (나)).

지금 화면(`app_pages/space_status.py`)은 설비 저장본이 없거나 비면 「샘플 데이터」 스위치를 끈
세션에서 빈 fleet 으로 선다(`no_fleet`). 새 앱은 스위치가 없어 늘 그 모습이다. 같은 빈 합성 설비
DB(초기화만 — 호기 0)와 옛 배포 흔적(계약 v3 리비전 한 줄 — 저장본은 있으나 설비 마스터가 빔)을
두고 AppTest 화면(스위치 끔)과 견준다 — 편집기 data 통째로 · 카드 값 한 마디 · 본문 「연결
대기」 · 토글 잠김 글 · 저장 안 한 배치 상자(FAB 만) · 「배치 저장」(리비전 없음) · 옛 배포 흔적
알림(`SB-19`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import pytest
from alert_marks import active_state
from space_editor_js import install_fake_editor
from streamlit.testing.v1 import AppTest
from test_equipment_pages import PROJECT_ROOT, _page_script
from test_web_space_overlay import Api

from capa_simulation import settings
from capa_simulation.api import space_editor, space_no_fleet
from capa_simulation.api.space_draft import (
    FAB_SAVED_MESSAGE,
    STORE,
    Basis,
    open_draft,
    peek,
)
from capa_simulation.components.sample_data import NO_UNITS_MARK, SAMPLE_TOGGLE_KEY
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository

PAGE = PROJECT_ROOT / "app_pages" / "space_status.py"
FAKE_APPLY_KEY = "test_fake_no_fleet_apply"
FAB_EDIT_MODE_KEY = "space_fab_edit_mode"
COLOR_BASIS_KEY = "space_color_basis"
SHAPES = ("empty", "legacy")


@pytest.fixture(autouse=True)
def _fresh(tmp_path: Path) -> Any:
    from capa_simulation.api import app

    STORE.clear()
    clear_equipment_repository()
    before = app._SERVED["data_dir"]
    paths = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    app.remember_data_dir(tmp_path)
    yield
    app._SERVED["data_dir"] = before
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = paths
    STORE.clear()
    clear_equipment_repository()


@pytest.fixture
def editor_calls(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    return install_fake_editor(monkeypatch, FAKE_APPLY_KEY)


def _empty_db(folder: Path, shape: str) -> Path:
    """초기화만 한 합성 설비 DB(호기 0). `legacy` 면 옛 배포가 0027 경계 뒤에 남긴 계약 v3 리비전
    한 줄을 얹는다(지금 시험 `test_a_legacy_trace_warns_and_the_section_continues_writing` 과 같은
    값 — 저장본은 서지만 설비 마스터가 빈다)."""
    database = folder / f"space_{shape}.duckdb"
    repository = DuckDBEquipmentRepository(database)
    repository.initialize()
    if shape == "legacy":
        with duckdb.connect(str(database)) as connection:
            connection.execute(
                """
                INSERT INTO equipment_ops.revision (
                    revision_id, revision_no, note, baseline_hash, schedule_hash, equipment_hash,
                    downtime_hash, equipment_contract_version
                ) VALUES ('old-deploy', 2, '옛 배포', 'b', 's', 'e', 'd', 3)
                """
            )
        assert repository.legacy_trace_count() == 1
    clear_equipment_repository()
    settings.EQUIPMENT_DUCKDB_PATH = database
    settings.DUCKDB_PATH = database.with_name(f"{database.stem}_simulation.duckdb")
    return database


def _page(
    database: Path, *, floor: str | None = None, state: dict[str, Any] | None = None
) -> AppTest:
    """지금 화면 한 회차 — 「샘플 데이터」 를 끈 세션(새 앱은 스위치 없이 늘 끈 모습)."""
    app = AppTest.from_string(_page_script(PAGE, database), default_timeout=120)
    if floor is not None:
        app.query_params["floor"] = floor
    app.session_state[SAMPLE_TOGGLE_KEY] = False
    for name, value in (state or {}).items():
        app.session_state[name] = value
    app.run()
    assert not app.exception, [item.message for item in app.exception]
    return app


def _context(database: Path, **query: Any) -> space_editor.SpaceContext:
    return space_editor.open_context(str(database), today=None, as_of=None, basis=None, **query)


def _canonical(value: object) -> Any:
    return json.loads(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str))


def _island(call: space_editor.EditorCall) -> dict[str, Any]:
    return {"key": call.key, "data": call.data}


def _toggle(app: AppTest, label: str) -> Any:
    (found,) = [item for item in app.toggle if item.label == label]
    return found


@pytest.mark.parametrize("shape", SHAPES)
def test_views_and_editor_data_match_the_page_with_the_sample_off(
    tmp_path: Path, editor_calls: list[dict[str, Any]], shape: str
) -> None:
    """FAB 보기 · 층 보기 · FAB 편집기 data 가 스위치를 끈 지금 화면이 부품에 넘긴 것과 통째로
    같다 — 빈 fleet 의 층 블록 대수 · 요약 · 미확인 0 · 범례 · 기본 배치 · epoch 까지."""
    database = _empty_db(tmp_path, shape)
    context = _context(database)
    assert context.no_fleet and context.equipment.empty and context.downtime.empty
    _page(database)
    assert _canonical(_island(space_editor.fab_view(context))) == _canonical(
        {"key": space_editor.FAB_VIEWER_KEY, "data": editor_calls[-1]}
    )
    editor_calls.clear()
    _page(database, floor="C1-1F")
    floor = space_editor.floor_view(context, space_editor.parse_floor("C1-1F"))
    assert _canonical(floor.data) == _canonical(editor_calls[-1])
    editor_calls.clear()
    _page(database, state={FAB_EDIT_MODE_KEY: True})
    assert _canonical(space_editor.fab_editor(context).data) == _canonical(editor_calls[-1])


@pytest.mark.parametrize("shape", SHAPES)
def test_conditions_heading_and_toggle_texts_match_the_page(
    tmp_path: Path, editor_calls: list[dict[str, Any]], shape: str
) -> None:
    """「Space 조건」 카드는 값 한 마디 + 풍선만(색 기준 라디오 · 그룹 · 공정 줄 없음), 본문
    머리는 제목(풍선) + 점선 「설비 운영 DB 연결 대기」, 「Space 도면」 상자 토글 잠김 글(FAB
    「배치 편집」 은 켜짐 · 견주기는 샘플 갈래 글 · 층 「배치 편집」 은 편집본이 서지 않는 까닭)이
    지금 화면과 같다."""
    database = _empty_db(tmp_path, shape)
    page = _page(database)
    (caption,) = [item for item in page.sidebar.caption if item.value == NO_UNITS_MARK]
    # 새 앱 풍선은 스위치 구절을 뺀 새 글 + 지금 꼬리(stale-texts (가)) — 지금 앱 글은 그대로.
    assert caption.proto.help.endswith(space_no_fleet.SPACE_NO_UNITS_TAIL)
    assert caption.proto.help != space_no_fleet.space_no_units_help()
    assert not [item for item in page.radio if item.label == "색 기준"]
    (heading,) = [
        item for item in page.markdown if "Space 현황" in item.value and "pending" in item.value
    ]
    slots = [item for item in page.get("html") if "설비 운영 DB 연결 대기" in str(item.proto.body)]
    assert slots
    compare = _toggle(page, space_editor.COMPARE_LABEL)
    edit = _toggle(page, space_editor.EDIT_LABEL)
    api = Api(database)
    view = api.get("/views/space-status")
    screen = view["screen"]
    assert screen["noFleet"] is True and view["process"] is None
    assert screen["card"]["noUnits"] == {
        "text": NO_UNITS_MARK,
        "help": space_no_fleet.space_no_units_help(),
    }
    assert screen["card"]["options"] == [] and screen["card"]["groups"] == []
    pending = screen["pending"]
    assert pending["heading"]["help"] == heading.proto.help
    assert f":material/{pending['heading']['icon']}: {pending['heading']['text']}" in heading.value
    assert pending["slot"]["title"] == "설비 운영 DB 연결 대기"
    assert screen["search"]["targets"] == {}
    fab = api.get("/space/fab/view")["meta"]["toggles"]
    assert fab["edit"]["lock"] is None and not edit.proto.disabled
    # 견주기 잠김 글은 새 글(stale-texts (가) — 지금 「샘플 데이터에는 …」 은 그대로).
    assert fab["compare"]["lock"] == space_no_fleet.SAMPLE_COMPARE_LOCK != compare.proto.help
    assert compare.proto.disabled
    floor_page = _page(database, floor="C1-1F")
    locked = _toggle(floor_page, space_editor.EDIT_LABEL)
    floor = api.get("/space/floors/C1-1F/view")["meta"]
    assert locked.proto.disabled and floor["toggles"]["edit"]["lock"] == locked.proto.help
    assert locked.proto.help == space_no_fleet.NO_FLEET_LAYOUT_LOCK
    arrival = _toggle(floor_page, space_editor.ARRIVAL_LABEL)
    assert floor["toggles"]["arrival"]["lock"] is None and not arrival.proto.disabled
    # 층 배치 편집기는 거절 대신 잠김 까닭을 싣는다(화면이 편집을 끄고 보기로 받는다).
    editor = api.get("/space/floors/C1-1F/editor")
    assert editor["editor"] is None and editor["meta"]["editLocked"] == locked.proto.help
    # 세션 줄에 잠금 표지를 세우지 않는다(지금 `buffer_frames is not None and …`).
    assert floor["session"]["mark"] is None


@pytest.mark.parametrize("shape", SHAPES)
def test_every_space_route_answers_on_an_empty_fleet(tmp_path: Path, shape: str) -> None:
    """빈 설비 DB 에서도 Space 창구가 모두 200 이다(옛 판은 409 `no_fleet`). 남은 색 기준
    「필요 단축」 · 끈 그룹 · 공용 공정 질의는 받지 않는다(지금 `no_fleet` — 조건 위젯이 없음)."""
    database = _empty_db(tmp_path, shape)
    api = Api(database)
    for path in (
        "/views/space-status",
        "/space/fab/view",
        "/space/fab/editor",
        "/space/floors/C1-1F/view",
        "/space/floors/C1-1F/editor",
        "/space/floor-states",
        "/space/draft",
        "/space/stamp",
        "/space/editor/assets",
    ):
        api.get(path)
    shortening = api.get("/views/space-status?basis=%ED%95%84%EC%9A%94%20%EB%8B%A8%EC%B6%95&off=A")
    assert shortening["screen"]["layer"] is None and shortening["screen"]["conditions"] is None
    assert shortening["meta"]["basis"] == "공정구분"
    # 층 사용 편집은 그대로 저장한다(호기가 없어 끄기 확인 없음).
    version = api.get("/space/floor-states")["version"]
    status, floor_saved = api.post(
        "/space/floor-states",
        {"floors": {"C5-6F": "UNUSED"}, "expectedVersion": version, "confirmed": None},
        method="PUT",
    )
    assert status == 200 and floor_saved["saved"] is True, floor_saved
    floors = {row["param"]: row for row in api.get("/space/fab/view")["meta"]["floors"]}
    assert floors["C5-6F"]["inactive"] is True and floors["C5-6F"]["selectable"] is False
    # 층 적용은 잠긴 쌍과 같은 거절이다(화면은 토글이 잠겨 보내지 않는다).
    status, refused = api.post("/space/floors/C1-1F/apply", {"epoch": "old"})
    assert status == 409 and refused["error"] == "layout_locked", refused
    assert refused["message"] == space_no_fleet.NO_FLEET_LAYOUT_LOCK
    # 「호기 정보」 창 칸 「확인만」(11차 SP3) 도 같은 거절이다 — 편집기가 서지 않아 화면은
    # 보내지 않는다.
    status, refused = api.post(
        "/space/floors/C1-1F/sheet-check",
        {"epoch": "old", "seq": 1, "mount": "m", "base": 0, "cells": []},
    )
    assert status == 409 and refused["error"] == "layout_locked", refused
    assert refused["message"] == space_no_fleet.NO_FLEET_LAYOUT_LOCK
    # 저장 안 한 배치 상자는 쉰다(창 칸 「호기 정보 칸 n건」 이 서지 않는다).
    assert api.get("/space/draft")["pending"] is False


def test_fab_apply_and_save_write_only_the_fab_layout(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """FAB 는 설비 리비전과 무관한 현행값이라 저장본 없이도 고치고 저장한다 — 적용 알림 · 저장 안 한
    배치 상자(「S.PKG FAB 전체 배치」 · 「변경 내용」 잠김 · 「모두 버리기」 FAB 풍선 · 「FAB
    배치만 버리기」 없음 · 「배치 저장」 풍선)가 지금 화면과 같고, 저장은 캔버스만 쓰고 리비전을
    만들지 않는다(지금 `test_fab_edit_and_save_work_without_any_saved_equipment`)."""
    database = _empty_db(tmp_path, "empty")
    page = _page(database, state={FAB_EDIT_MODE_KEY: True})
    data = editor_calls[-1]
    page.session_state[FAKE_APPLY_KEY] = {
        "epoch": data["epoch"],
        "changes": [],
        "canvas": {"width": 120, "height": 70},
        "marks": None,
    }
    page.run()
    assert not page.exception, [item.message for item in page.exception]
    save_button = page.button(key="space_layout_save")
    discard_all = page.button(key="space_layout_discard")
    assert not [item for item in page.button if item.key == "space_layout_discard_fab"]

    api = Api(database)
    epoch = api.get("/space/fab/editor")["editor"]["data"]["epoch"]
    assert epoch == data["epoch"]
    status, applied = api.post(
        "/space/fab/apply",
        {"epoch": epoch, "changes": [], "canvas": {"width": 120, "height": 70}, "marks": None},
    )
    assert status == 200 and applied["accepted"] is True, applied
    summary = api.get("/space/draft")
    assert summary["pending"] is True and summary["parts"] == ["S.PKG FAB 전체 배치"]
    assert summary["fabOnly"] is True and summary["discardFab"] is False
    assert (
        summary["discardAllHelp"] == discard_all.proto.help == space_no_fleet.FAB_DISCARD_ALL_HELP
    )
    assert summary["saveHelp"] == save_button.proto.help
    assert api.get("/space/fab/view")["meta"]["pending"] is True
    status, saved = api.post("/space/draft/save", {"note": "", "savedBy": ""})
    assert status == 200 and saved["saved"] is True and saved["message"] == FAB_SAVED_MESSAGE
    repository = DuckDBEquipmentRepository(database)
    profile = repository.load_fab_layout_profile()
    assert profile is not None and profile.canvas_size == (120.0, 70.0)
    assert repository.load_fab_layout_marks() == ()
    assert repository.list_revisions() == []
    assert api.get("/space/draft")["pending"] is False


def test_a_space_visit_keeps_the_first_data_draft_and_saves_only_the_fab(tmp_path: Path) -> None:
    """설비 마스터 탭의 첫 데이터 편집(빈 저장본에서 선 같은 (사람, 탭) 편집본)은 Space 를 열어도
    다시 세우지 않고(버림 알림 없음), Space 상자 · 「모두 버리기」 · 「배치 저장」 은 FAB 대기분만
    다룬다 — 지금 화면은 그 화면에서 편집본을 읽지 않는다(`buffer_frames` None)."""
    from capa_simulation.api import equipment_scenarios
    from capa_simulation.api.equipment_drafts import session_snapshot
    from capa_simulation.services.equipment_samples import sample_equipment_master

    database = _empty_db(tmp_path, "empty")
    session = equipment_scenarios.open_session(str(database), None)
    opened = open_draft(Basis(session, session_snapshot(session)), create=True)
    held = opened.draft
    assert held is not None
    edited = sample_equipment_master().head(2)
    held.frames = (held.frames[0], edited, held.frames[2])
    assert held.frames_changed()
    api = Api(database)
    view = api.get("/views/space-status")
    assert view["screen"]["noFleet"] is True
    assert api.get("/space/draft")["pending"] is False
    assert api.get("/space/fab/view")["meta"]["rebuilt"] is None
    assert peek("", "-") is held and held.frames_changed() and held.rebuilt_note is None
    epoch = api.get("/space/fab/editor")["editor"]["data"]["epoch"]
    status, applied = api.post(
        "/space/fab/apply",
        {"epoch": epoch, "changes": [], "canvas": {"width": 130, "height": 70}, "marks": None},
    )
    assert status == 200 and applied["accepted"] is True, applied
    assert api.get("/space/draft")["parts"] == ["S.PKG FAB 전체 배치"]
    status, _ = api.post("/space/draft/discard", {"scope": "all"})
    assert status == 200
    left = peek("", "-")
    assert left is not None and left.fab is None and left.frames_changed()
    status, applied = api.post(
        "/space/fab/apply",
        {
            "epoch": api.get("/space/fab/editor")["editor"]["data"]["epoch"],
            "changes": [],
            "canvas": {"width": 140, "height": 70},
            "marks": None,
        },
    )
    assert applied["accepted"] is True
    status, saved = api.post("/space/draft/save", {"note": "", "savedBy": ""})
    assert saved["saved"] is True and saved["message"] == FAB_SAVED_MESSAGE
    repository = DuckDBEquipmentRepository(database)
    assert repository.list_revisions() == []
    kept = peek("", "-")
    assert kept is not None and kept.frames_changed()


def test_the_legacy_trace_stands_on_the_empty_space(
    tmp_path: Path, editor_calls: list[dict[str, Any]]
) -> None:
    """옛 배포 흔적이 있는 빈 설비 DB — Space 화면 묶음의 상태 알림에 `SB-19`(조건 있음 · 지금
    화면과 같은 글 · 「그 화면으로」)가 서고, 배치 알림 · 일정 없는 호기 · 캔버스 밖 표지는 조건
    없이 선다."""
    database = _empty_db(tmp_path, "legacy")
    page = _page(database)
    expected = active_state(page, "SB-19")
    assert expected is not None
    alerts = Api(database).get("/views/space-status")["screen"]["alerts"]
    (trace,) = [note for note in alerts if note["code"] == "SB-19"]
    assert trace["active"] is True
    for key in ("full", "level", "tab", "fp"):
        assert trace.get(key) == expected.get(key), key
    assert "옛 배포로 저장한 설비 리비전 1개" in trace["full"]
    others = {note["code"]: note["active"] for note in alerts if note["code"] != "SB-19"}
    assert others and not any(others.values()), others


def test_the_fleet_path_keeps_its_conditions(tmp_path: Path) -> None:
    """호기가 있는 저장본은 그대로다 — 라디오 카드 · 공정 줄 · 본문 머리 없음."""
    from test_web_space_editor import _saved_fleet

    from capa_simulation.services.equipment_samples import sample_equipment_master

    database = _saved_fleet(tmp_path / "space_fleet.duckdb", sample_equipment_master())
    api = Api(database)
    view = api.get("/views/space-status")
    assert view["screen"]["noFleet"] is False and view["screen"]["pending"] is None
    assert "noUnits" not in view["screen"]["card"] and view["process"] is not None
    assert not _context(database).no_fleet
