# Purpose: 새 서버 설비 시나리오 쓰기 · 사이드바 팝업 · 미저장 표지 창구를 끝-끝으로 지킨다.

"""새 서버 설비 시나리오 쓰기 창구(`api.equipment_scenario_tools`).

- 시험 설비 DB(공통 r1 · 「운영 일정」 r1 · 공식 v1 에서 시작)를 새 서버 사본 폴더에 두고 창구를
  끝까지 부른다. 쓰기는 지금 저장소 함수를 부르므로 쓴 뒤 저장소를 직접 읽어 같은 결과인지 본다(지금
  앱이 읽는 자리).
- 확인 글을 정한 값(`token`)을 돌려받아 대조하는지, 그 사이 남의 쓰기면 쓰지 않고 지금 화면 글로
  거절하는지(200 + `refused` — 콘솔 오류가 남지 않게), 같은 열쇠의 둘째 누름이 쓰지 않는지, 등급
  거절이 403 봉투인지 본다. 글은 지금 함수 그대로라 글 견주기는 대표 줄만 본다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from test_equipment_availability import _baseline, _downtime, _equipment
from test_equipment_scenario_repository import OPERATIONS, _request, _session, _set, _with_unit

from capa_simulation import settings
from capa_simulation.api import calc_entry
from capa_simulation.api.host import EQUIPMENT_DB_NAME, create_host
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_scenario_cache,
    clear_equipment_snapshot_cache,
)
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository

TAB = "t-eqtools-0001"


@pytest.fixture
def world(tmp_path: Path) -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path / "data"
    folder.mkdir()
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    repository = DuckDBEquipmentRepository(folder / EQUIPMENT_DB_NAME)
    repository.initialize()
    repository.save_snapshot(_baseline(), _equipment(), _downtime(), note="처음")
    # 「운영 일정」 r2 — EQ-02 의 Qual일정을 옮기고 새 호기를 넣는다(공통 r2 · 공식 v2).
    session = _session(repository)
    repository.save_equipment(
        _request(
            session,
            equipment=_with_unit(
                _set(session.equipment, "EQ-02", "Qual일정", "2026-08-24"), "EQ-NEW", 70
            ),
        )
    )
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    clear_equipment_scenario_cache()
    clear_equipment_snapshot_cache()
    app = create_host(tmp_path / "www", data_dir=folder)
    yield app, repository
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    clear_equipment_scenario_cache()
    clear_equipment_snapshot_cache()


def _headers(eq: str | None = None, key: str | None = None) -> dict[str, str]:
    headers = {"x-capa-tab": TAB, "content-type": "application/json"}
    if eq:
        headers["x-capa-eq"] = eq
    if key:
        headers["idempotency-key"] = key
    return headers


def _get(app: Any, path: str, eq: str | None = None) -> dict[str, Any]:
    response = http(app, "GET", f"/api/v1{path}", headers=_headers(eq))
    assert response.status == 200, response.body
    return json.loads(response.body)["data"]


def _post(
    app: Any, path: str, body: dict[str, Any], *, eq: str | None = None, key: str | None = None
) -> tuple[int, dict[str, Any]]:
    response = http(
        app,
        "POST",
        f"/api/v1{path}",
        headers=_headers(eq, key),
        body=json.dumps(body).encode("utf-8"),
    )
    return response.status, json.loads(response.body)


def _revision_id(
    repository: DuckDBEquipmentRepository, number: int, scenario: str = OPERATIONS
) -> str:
    return next(
        item.schedule_revision_id
        for item in repository.list_schedule_revisions(scenario)
        if item.revision_no == number
    )


def test_the_tools_carry_the_current_confirm_words_and_tokens(world: Any) -> None:
    app, repository = world
    first = _revision_id(repository, 1)
    tools = _get(app, f"/equipment-scenarios/tools?scenario={OPERATIONS}&revision={first}")
    assert tools["can_change"] and tools["can_publish"]
    assert tools["scenario"]["name"] == "운영 일정"
    assert tools["scenario"]["clear"] is None  # 공식 시나리오에는 지울 배치 차이가 없다
    restore = tools["revision"]["restore"]
    assert restore["kind"] == "ready"
    # 지금 화면 시험(test_the_tab_restores_an_old_revision_after_a_confirm_…)과 같은 글.
    assert restore["value_line"] == (
        "새 리비전 r3 · 비가동 1행 → 1행 · 일정 없음 1대(새로 빠짐 1대) · 공식 v3 지정"
    )
    assert restore["confirm"] == (
        "r1의 일정으로 되돌립니다 — 호기 2대의 일정이 바뀌고, r1 뒤에 공통 대장에 든 호기 1대는 "
        "「일정 없음」 이 됩니다."
    )
    assert restore["help_locked"].startswith("위 확인 체크를 켜면 누를 수 있습니다. r1의 일정")
    latest = _revision_id(repository, 2)
    tools = _get(app, f"/equipment-scenarios/tools?scenario={OPERATIONS}&revision={latest}")
    assert tools["revision"]["restore"] == {
        "kind": "latest",
        "captions": ["r2는 「운영 일정」 의 최신이라 되돌릴 것이 없습니다."],
    }
    publish = tools["revision"]["publish"]
    assert publish["disabled"] is True  # 이미 지금 공식
    assert publish["lines"][1]["text"] == "이미 공식 리비전"


def test_restore_writes_follows_the_session_and_refuses_a_moved_confirm(world: Any) -> None:
    app, repository = world
    first = _revision_id(repository, 1)
    tools = _get(app, f"/equipment-scenarios/tools?scenario={OPERATIONS}&revision={first}")
    token = tools["revision"]["restore"]["token"]
    body = {"scenario_id": OPERATIONS, "revision_id": first, "token": token, "note": "시험"}
    status, answer = _post(app, "/equipment-scenarios/restore", body, key="k-restore-0001")
    assert status == 200
    data = answer["data"]
    assert data["notices"][0]["text"].startswith(
        "「운영 일정」 r1의 일정으로 되돌려 r3을 저장했습니다(일정이 바뀐 호기 2대)."
    )
    assert "이 세션을 r3으로 옮겼습니다." in data["notices"][0]["text"]
    third = _revision_id(repository, 3)
    assert data["follow"] == {"scenario_id": OPERATIONS, "schedule_revision_id": third}
    assert data["pick_revision"] == third
    # 같은 열쇠의 둘째 누름은 쓰지 않고 첫 답을 받는다.
    status, again = _post(app, "/equipment-scenarios/restore", body, key="k-restore-0001")
    assert again["data"]["notices"] == data["notices"]
    assert len(repository.list_schedule_revisions(OPERATIONS)) == 3
    # 그 사이(첫 누름) 최신이 바뀐 확인 글로 다시 누르면 — 이제 r3 이 r1 과 같아 쓸 것이 없다.
    status, gone = _post(app, "/equipment-scenarios/restore", body, key="k-restore-0002")
    assert status == 200 and gone["data"]["gone"] is True
    assert (
        "되돌릴 것이 없습니다 — 아무것도 바꾸지 않았습니다." in gone["data"]["notices"][0]["text"]
    )
    assert len(repository.list_schedule_revisions(OPERATIONS)) == 3


def test_a_restore_confirmed_before_someone_else_saved_waits_for_a_new_confirm(world: Any) -> None:
    app, repository = world
    first = _revision_id(repository, 1)
    tools = _get(app, f"/equipment-scenarios/tools?scenario={OPERATIONS}&revision={first}")
    token = tools["revision"]["restore"]["token"]
    # 남이 r3 을 저장한다(일정이 r1 과도 r2 와도 다르다).
    session = _session(repository)
    repository.save_equipment(
        _request(session, equipment=_set(session.equipment, "EQ-01", "Qual일정", "2026-09-30"))
    )
    clear_equipment_scenario_cache()
    status, answer = _post(
        app,
        "/equipment-scenarios/restore",
        {"scenario_id": OPERATIONS, "revision_id": first, "token": token},
    )
    assert status == 200
    refused = answer["data"]["refused"]
    assert refused["message"] == (
        "확인한 뒤 공통 대장·이 시나리오 최신·공식 지정이 바뀌어 확인 체크를 풀었습니다 — 바뀐 "
        "확인 글을 다시 보고 체크하세요."
    )
    assert len(repository.list_schedule_revisions(OPERATIONS)) == 3


def test_an_unsaved_edit_keeps_the_session_where_it_was(world: Any, monkeypatch: Any) -> None:
    from capa_simulation.api import equipment_scenario_tools as tools_module

    app, repository = world
    monkeypatch.setattr(tools_module, "unsaved_edits", lambda: 2)
    first = _revision_id(repository, 1)
    tools = _get(app, f"/equipment-scenarios/tools?scenario={OPERATIONS}&revision={first}")
    status, answer = _post(
        app,
        "/equipment-scenarios/restore",
        {
            "scenario_id": OPERATIONS,
            "revision_id": first,
            "token": tools["revision"]["restore"]["token"],
        },
    )
    data = answer["data"]
    assert data["follow"] is None and data["pick_revision"]
    assert (
        "이 세션에는 저장하지 않은 설비 편집이 있어 보던 리비전을 그대로 둡니다"
        in (data["notices"][0]["text"])
    )
    unsaved = _get(app, "/equipment-scenarios/unsaved")
    assert unsaved["unsaved"] is True and unsaved["badge"]["text"].startswith("미저장 변경")
    assert "미저장 변경" in unsaved["suffix"]


def test_names_are_compared_with_the_name_seen_when_the_field_was_drawn(world: Any) -> None:
    app, repository = world
    status, same = _post(
        app,
        "/equipment-scenarios/rename",
        {"scenario_id": OPERATIONS, "name": "운영 일정", "seen_name": "운영 일정"},
    )
    assert same["data"]["notices"] == [
        {
            "kind": "info",
            "text": "바뀐 것이 없습니다 — 지금 이름 그대로라 바꾸지 않았습니다.",
            "place": "beside",
        }
    ]
    status, renamed = _post(
        app,
        "/equipment-scenarios/rename",
        {"scenario_id": OPERATIONS, "name": "운영*일정~", "seen_name": "운영 일정"},
    )
    assert renamed["data"]["notices"][0]["text"] == (
        "설비 시나리오 이름을 바꿨습니다 — 새 이름 「운영*일정~」."
    )
    status, moved = _post(
        app,
        "/equipment-scenarios/rename",
        {"scenario_id": OPERATIONS, "name": "또 다른", "seen_name": "운영 일정"},
    )
    assert status == 200
    # 남이 쓴 이름의 별표 · 물결표가 그대로 남는다(평문 — 지금 화면은 막은 마크다운).
    assert moved["data"]["refused"]["message"] == (
        "설비 시나리오 이름을 바꾸지 않았습니다 — 다른 사용자가 먼저 이름을 바꿨습니다(지금: "
        "운영*일정~)."
    )
    first = _revision_id(repository, 1)
    status, named = _post(
        app,
        "/equipment-scenarios/revision-name",
        {"scenario_id": OPERATIONS, "revision_id": first, "name": "처음 일정", "seen_name": ""},
    )
    assert (
        named["data"]["notices"][0]["text"]
        == "「운영*일정~」 r1 · 처음 일정 — 리비전명을 저장했습니다."
    )
    assert repository.schedule_revision_summary(first).revision_name == "처음 일정"


def test_clone_then_clear_layout_then_publish(world: Any) -> None:
    app, repository = world
    first = _revision_id(repository, 1)
    status, cloned = _post(
        app,
        "/equipment-scenarios/clone",
        {"scenario_id": OPERATIONS, "revision_id": first, "name": "셋업 실무", "created_by": ""},
    )
    created = cloned["data"]["created"]
    assert cloned["data"]["notices"][0]["text"].startswith(
        "「운영 일정」 r1에서 설비 시나리오 「셋업 실무」 r1을 만들었습니다"
    )
    status, duplicate = _post(
        app,
        "/equipment-scenarios/clone",
        {"scenario_id": OPERATIONS, "revision_id": first, "name": "셋업 실무"},
    )
    assert duplicate["data"]["refused"]["message"].startswith("새 시나리오를 만들지 못했습니다: ")
    # 가정 시나리오 최신에 배치 차이가 없으면 「배치 차이 모두 지우기」 는 서지 않는다.
    tools = _get(app, f"/equipment-scenarios/tools?scenario={created}")
    assert tools["scenario"]["clearable"] is False and tools["scenario"]["clear"] is None
    # 공식으로 지정 — 확인 글 값이 그대로면 쓰고, 같은 값으로 다시 누르면 이미 공식이라 쓰지 않는다.
    latest = repository.list_schedule_revisions(created)[0].schedule_revision_id
    tools = _get(app, f"/equipment-scenarios/tools?scenario={created}&revision={latest}")
    publish = tools["revision"]["publish"]
    assert publish["lines"][0]["text"].startswith("지금 공식 v2 · 「운영 일정」 r2 → 새 공식 v3")
    body = {"scenario_id": created, "revision_id": latest, "token": publish["token"]}
    status, published = _post(app, "/equipment-scenarios/publish", body)
    assert published["data"]["notices"][0]["text"] == "공식 v3으로 지정했습니다 — 「셋업 실무」 r1."
    status, again = _post(app, "/equipment-scenarios/publish", body)
    assert again["data"]["gone"] is True
    assert (
        "지정할 것이 없습니다 — 아무것도 바꾸지 않았습니다." in again["data"]["notices"][0]["text"]
    )
    assert repository.latest_equipment_release().release_no == 3


def test_a_publish_after_someone_elses_release_is_refused_with_the_moved_words(world: Any) -> None:
    app, repository = world
    first = _revision_id(repository, 1)
    tools = _get(app, f"/equipment-scenarios/tools?scenario={OPERATIONS}&revision={first}")
    token = tools["revision"]["publish"]["token"]
    # 남이 r1 을 … 대신 다른 시나리오를 먼저 공식으로 지정한다.
    clone = repository.clone_equipment_scenario(first, name="남의 안", created_by=None)
    repository.publish_equipment_release(
        clone.latest_schedule_revision_id, released_by=None, note=None, expected_latest_release_no=2
    )
    clear_equipment_scenario_cache()
    status, answer = _post(
        app,
        "/equipment-scenarios/publish",
        {"scenario_id": OPERATIONS, "revision_id": first, "token": token},
    )
    assert answer["data"]["refused"]["message"].startswith(
        "확인 글을 본 뒤 공식이 바뀌어(v2 → 지금 v3) 지정하지 않았습니다"
    )
    assert repository.latest_equipment_release().release_no == 3


def test_writes_below_the_grade_are_refused_with_a_403_and_write_nothing(world: Any) -> None:
    from capa_simulation.auth import grades, request_context

    app, repository = world
    first = _revision_id(repository, 1)
    held = grades.caller_source()
    try:
        grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))
        tools = _get(app, f"/equipment-scenarios/tools?scenario={OPERATIONS}&revision={first}")
        assert tools["can_change"] is False and tools["revision"]["restore"] is None
        cases = [
            (
                "/equipment-scenarios/rename",
                {"scenario_id": OPERATIONS, "name": "x", "seen_name": "운영 일정"},
                "equipment.scenario",
            ),
            (
                "/equipment-scenarios/publish",
                {"scenario_id": OPERATIONS, "revision_id": first, "token": {}},
                "equipment.publish",
            ),
            ("/equipment-scenarios/legacy-ack", {"token": {}}, "equipment.legacy_ack"),
            ("/equipment-scenarios/save", {"note": ""}, "equipment.downtime"),
        ]
        for path, body, action in cases:
            status, answer = _post(app, path, body)
            assert status == 403, (path, answer)
            assert answer["error"] == "grade"
            assert answer["message"] == grades.refusal_text(action)
    finally:
        grades.install_caller_source(held or request_context.api_caller)
    assert repository.load_scenario_catalog().scenario(OPERATIONS).scenario_name == "운영 일정"


def test_the_sidebar_popup_lists_recent_revisions_and_offers_save_only_where_drafts_live(
    world: Any,
) -> None:
    app, repository = world
    popup = _get(app, "/equipment-scenarios/popup?screen=available_equipment_status")
    assert popup["head"]["text"] == "올라와 있음 · 운영 일정 · r2"
    assert popup["head"]["badge"] == {"text": "공식 v2", "color": "green"}
    assert popup["modes"] == ["불러오기", "저장"] and popup["open_mode"] == "불러오기"
    load = popup["load"]
    assert [item["label"].split(" · ")[0] for item in load["revisions"]] == ["r2", "r1"]
    assert "공식 v2 · 올라와 있음" in load["revisions"][0]["caption"]
    assert load["discard"] is None and load["count_line"] is None
    assert popup["save"]["empty"] == "저장할 설비 편집본이 없습니다."
    elsewhere = _get(app, "/equipment-scenarios/popup?screen=space_status")
    assert elsewhere["modes"] == ["불러오기"] and "save" not in elsewhere
    # 옛 리비전을 고른 탭(쌍 r1)은 낡은 세션 — 배지가 「최신 r2 있음」.
    first = _revision_id(repository, 1)
    stale = _get(app, "/equipment-scenarios/popup", eq=f"{OPERATIONS}:{first}")
    assert stale["head"]["badge"] == {"text": "최신 r2 있음", "color": "orange"}


def test_the_popup_save_refuses_without_a_draft(world: Any) -> None:
    app, _repository = world
    status, answer = _post(app, "/equipment-scenarios/save", {"note": ""})
    assert status == 200
    assert answer["data"]["refused"]["message"] == "저장할 설비 편집본이 없습니다."


def test_a_stale_popup_save_offers_loading_the_latest_beside_the_warning(world: Any) -> None:
    """옛 리비전 쌍(r1)을 든 탭이 설비 마스터 편집본을 세운 뒤 팝업 「저장」 — 낡음 경고와 「최신 r2
    불러오기(변경 버림)」 가 선다(지금 `_render_save`)."""
    app, repository = world
    first = _revision_id(repository, 1)
    pair = f"{OPERATIONS}:{first}"
    status, opened = _post(app, "/equipment/drafts", {}, eq=pair)
    assert status == 200, opened
    popup = _get(app, "/equipment-scenarios/popup?screen=available_equipment_status", eq=pair)
    save = popup["save"]
    assert save["empty"] is None
    assert save["stale"] == (
        "지금 보는 r1은 최신(r2)이 아니라 일정이 바뀐 저장은 거부됩니다 — 공통 칸만 저장됩니다."
    )
    assert save["load_latest"]["label"] == "최신 r2 불러오기(변경 버림)"
    assert save["load_latest"]["schedule_revision_id"] == _revision_id(repository, 2)
    assert save["has_changes"] is False
    assert save["help"].startswith("저장할 변경이 없습니다. ")


def test_only_a_schedule_save_moves_a_pinned_pair() -> None:
    """제 저장 뒤 쌍 옮기기 — 일정 리비전을 쓴 저장만 그 시나리오를 든 탭의 쌍을 새 리비전으로
    옮기고, 공통 칸만 쓴 저장(일정 리비전 없음) · 쌍 없는 탭 · 다른 시나리오를 든 탭은 그대로다."""
    from capa_simulation.api import equipment_scenarios
    from capa_simulation.api.equipment_scenario_tools import follow_after_save

    token = equipment_scenarios._CURRENT_PAIR.set((OPERATIONS, "rev-1"))
    try:
        assert follow_after_save(OPERATIONS, "rev-2") == {
            "scenario_id": OPERATIONS,
            "schedule_revision_id": "rev-2",
        }
        assert follow_after_save(OPERATIONS, None) is None
        assert follow_after_save(OPERATIONS, "rev-1") is None
        assert follow_after_save("other", "rev-9") is None
    finally:
        equipment_scenarios._CURRENT_PAIR.reset(token)
    assert follow_after_save(OPERATIONS, "rev-2") is None


def _downtime_only_edit(app: Any, eq: str | None = None) -> str:
    """설비 마스터 편집본을 열고 비가동 일정 한 칸(상세사유)만 고쳐 넣는다 — 칸 고침 0 ·
    다른 표 1."""
    status, opened = _post(app, "/equipment/drafts", {}, eq=eq)
    assert status == 200, opened
    draft_id = opened["data"]["draft_id"]
    table = _get(app, f"/equipment/drafts/{draft_id}/tables/downtime", eq=eq)["table"]
    rows = [{"at": index, "cells": list(row)} for index, row in enumerate(table["rows"])]
    rows[0]["cells"][4] = "탭 미저장 고침"
    response = http(
        app,
        "PUT",
        f"/api/v1/equipment/drafts/{draft_id}/tables/downtime",
        headers=_headers(eq),
        body=json.dumps({"rows": rows, "version": table.get("version")}).encode("utf-8"),
    )
    assert response.status == 200, response.body
    summary = json.loads(response.body)["data"]["summary"]
    assert (summary["total"], summary["pending"]) == (0, 1)
    return str(draft_id)


def test_a_downtime_only_draft_is_an_unsaved_equipment_edit_everywhere(world: Any) -> None:
    """D1 — 비가동 일정만 고친 편집본(칸 고침 0 · pending 1)도 「저장 안 한 설비 편집」
    이다: 변경 칩과 미저장 배지 · 확인 판정 · 팝업 「변경을 버리고 불러오기」 가 같은 답을
    낸다(지금 `has_unsaved_equipment_edits` 는 버퍼 세대 — 비가동 표 변경도 세대를 올린다)."""
    app, _repository = world
    _downtime_only_edit(app)
    changes = _get(app, "/shell/changes")
    assert any(item["text"] == "설비 편집 저장 안 함" for item in changes["items"])
    unsaved = _get(app, "/equipment-scenarios/unsaved")
    assert unsaved["unsaved"] is True and unsaved["count"] >= 1
    assert _get(app, "/equipment-scenarios/edits")["unsaved"] is True
    popup = _get(app, "/equipment-scenarios/popup?screen=available_equipment_status")
    assert popup["unsaved"] is True and popup["open_mode"] == "저장"
    assert popup["load"]["discard"] == "변경을 버리고 불러오기"


def test_a_pair_switch_over_an_unsaved_draft_is_refused_until_the_edits_are_discarded(
    world: Any,
) -> None:
    """D1 — 저장 안 한 설비 편집본을 든 탭이 다른 쌍으로 편집본을 열면 옛 편집본을 말없이 버리지
    않고 409 로 거절한다(지금 `select_equipment_scenario` — 「변경을 버리고 불러오기」 체크 뒤에만).
    확인한 불러오기(…/edits/discard) 뒤에는 연다."""
    app, repository = world
    draft_id = _downtime_only_edit(app)
    pair = f"{OPERATIONS}:{_revision_id(repository, 1)}"
    status, refused = _post(app, "/equipment/drafts", {}, eq=pair)
    assert status == 409, refused
    assert refused["error"] == "unsaved_elsewhere"
    assert refused["message"] == (
        "저장하지 않은 설비 편집이 있습니다 — 「변경을 버리고 불러오기」 를 체크한 뒤 불러오세요."
    )
    kept = _get(app, f"/equipment/drafts/{draft_id}")
    assert kept["summary"]["pending"] == 1
    status, discarded = _post(app, "/equipment-scenarios/edits/discard", {})
    assert status == 200 and discarded["data"]["discarded"] is True
    status, opened = _post(app, "/equipment/drafts", {}, eq=pair)
    assert status == 200, opened
    assert opened["data"]["notice"] is None and opened["data"]["summary"]["pending"] == 0


def test_someone_elses_save_rebuilds_a_downtime_only_draft_with_the_discard_notice(
    world: Any,
) -> None:
    """D1 — 같은 쌍(새 세션 기본값)에서 남이 저장해 저장본이 옮으면 거절하지 않고 새 저장본으로 다시
    세우되, 비가동 일정만 고친 편집본을 버린 것도 알린다."""
    app, repository = world
    draft_id = _downtime_only_edit(app)
    session = _session(repository)
    repository.save_equipment(
        _request(session, equipment=_set(session.equipment, "EQ-01", "Qual일정", "2026-09-30"))
    )
    clear_equipment_scenario_cache()
    clear_equipment_snapshot_cache()
    status, opened = _post(app, "/equipment/drafts", {})
    assert status == 200, opened
    data = opened["data"]
    assert data["draft_id"] != draft_id
    assert data["notice"] and "버렸습니다" in data["notice"]
    assert data["summary"]["pending"] == 0


def test_equipment_scenario_tables_size_unset_columns_to_their_text(world: Any) -> None:
    """B4 — 칸 설정이 없는 칸은 지금 `st.dataframe` 자동 폭처럼 글 길이에 맞춘 px 이다(모든 칸
    medium 이면 11칸 리비전 표가 가로로 밀렸다). 칸 설정이 있는 칸은 그 값(출처 112px · 배치
    medium)이다."""
    from capa_simulation.components.equipment_scenario_management import (
        REVISION_ORIGIN_COLUMN_WIDTH,
    )

    data = _get(app_of(world), "/views/scenario-management/equipment")
    revisions = data["blocks"]["scenario_management@설비 시나리오/revisions"]["columns"]
    by_name = {column["name"]: column for column in revisions}
    assert by_name["출처"]["px"] == REVISION_ORIGIN_COLUMN_WIDTH
    assert by_name["배치"]["width"] == "medium"
    auto = [column for column in revisions if column["name"] not in ("출처", "배치")]
    assert auto and all(44 <= column["px"] <= 438 and "width" not in column for column in auto)
    # 글 폭 어림은 공용 표 글꼴(12.25px Source Sans)로 잰 글자 폭 + 칸 안 여백 14 — 저장시각 「YYYY-MM-DD HH:MM」
    # 열여섯 글자는 지금 표처럼 100 ~ 120px 안팎(넉넉한 어림 144px 이 11칸 표를 밀었다 — 4차).
    assert 100 <= by_name["저장시각"]["px"] <= 125
    scenarios = data["blocks"]["scenario_management@설비 시나리오/scenarios"]["columns"]
    assert all("px" in column for column in scenarios)


def app_of(world: Any) -> Any:
    app, _repository = world
    return app


def _tab_call(
    app: Any, method: str, path: str, body: dict[str, Any] | None = None, *, tab: str = TAB
) -> tuple[int, dict[str, Any]]:
    response = http(
        app,
        method,
        f"/api/v1{path}",
        headers={"x-capa-tab": tab, "content-type": "application/json"},
        body=b"" if body is None else json.dumps(body).encode("utf-8"),
    )
    return response.status, json.loads(response.body)


def _floor_move(app: Any, *, tab: str = TAB) -> None:
    """Space C1-1F 의 첫 호기를 한 칸 옮겨 적용한다(공식 쌍 — 배치 편집본 미저장)."""
    status, opened = _tab_call(app, "GET", "/space/floors/C1-1F/editor", tab=tab)
    assert status == 200, opened
    editor = opened["data"]["editor"]["data"]
    unit = editor["items"][0]
    move = {
        "id": unit["id"],
        "placed": True,
        "x": unit["x"] + 1,
        "y": unit["y"],
        "w": unit["w"],
        "h": unit["h"],
    }
    body = {"epoch": editor["epoch"], "cells": [], "ghosts": [], "changes": [move]}
    status, applied = _tab_call(app, "POST", "/space/floors/C1-1F/apply", body, tab=tab)
    assert status == 200 and applied["data"]["accepted"] is True, applied


def _fab_canvas(app: Any, width: int, *, tab: str = TAB) -> None:
    status, opened = _tab_call(app, "GET", "/space/fab/editor", tab=tab)
    assert status == 200, opened
    editor = opened["data"]["editor"]["data"]
    canvas = editor.get("canvas") if isinstance(editor.get("canvas"), dict) else {}
    body = {
        "epoch": editor["epoch"],
        "canvas": {"width": width, "height": canvas.get("height", 100)},
        "marks": None,
    }
    status, applied = _tab_call(app, "POST", "/space/fab/apply", body, tab=tab)
    assert status == 200 and applied["data"]["accepted"] is True, applied


def _master_memo(app: Any) -> str:
    """설비 마스터 편집본을 열고 EQ-01 설비이력 한 칸을 고친다(저장 안 한 설비 편집 1건)."""
    status, opened = _tab_call(app, "POST", "/equipment/drafts")
    assert status == 200, opened
    draft_id = str(opened["data"]["draft_id"])
    op = {"op": "cell", "id": "s:EQ-01", "col": "설비이력", "text": "탭 미저장 고침"}
    status, applied = _tab_call(app, "POST", f"/equipment/drafts/{draft_id}/ops", {"ops": [op]})
    assert status == 200 and applied["data"]["summary"]["pending"] == 1, applied
    return draft_id


def test_a_master_save_with_an_unsaved_space_layout_in_the_same_tab_is_refused(
    world: Any,
) -> None:
    """D2 — 같은 탭에 저장하지 않은 Space 배치 편집이 있으면 설비 마스터 「리비전 저장」 도 팝업
    저장처럼 쓰지 않는다(쓰면 Space 편집본이 말없이 버려지고 「다른 사용자가」 알림이 섰다). 배치
    편집을 버리면 저장하고, 그 뒤 Space 상자는 남 탓 알림 없이 비어 있다."""
    app, repository = world
    _floor_move(app)
    draft_id = _master_memo(app)
    common_before = repository.latest_revision_id()
    status, refused = _tab_call(app, "POST", f"/equipment/drafts/{draft_id}/save", {"note": ""})
    assert status == 409 and refused["error"] == "space_pending", refused
    assert "배치 편집을 버린 뒤 저장하거나" in refused["message"]
    assert repository.latest_revision_id() == common_before
    status, popup = _tab_call(app, "POST", "/equipment-scenarios/save", {"note": ""})
    held = popup["data"]["refused"]
    assert status == 200 and held["code"] == "space_pending", popup
    assert held["message"] == refused["message"]
    space = _tab_call(app, "GET", "/space/draft")[1]["data"]
    assert space["pending"] is True and space["rebuilt"] is None

    status, _ = _tab_call(app, "POST", "/space/draft/discard", {"scope": "all"})
    assert status == 200
    status, saved = _tab_call(app, "POST", f"/equipment/drafts/{draft_id}/save", {"note": ""})
    assert status == 200 and saved["data"]["saved"] is True, saved
    space = _tab_call(app, "GET", "/space/draft")[1]["data"]
    assert space["pending"] is False and space["rebuilt"] is None


def test_a_space_save_with_unsaved_master_edits_in_the_same_tab_is_refused(world: Any) -> None:
    """D2 — 같은 탭 설비 마스터에 저장하지 않은 고침이 있으면 Space 「배치 저장」 도 쓰지 않는다(쓰면
    그 고침이 「다른 사용자가 … 버렸습니다」 와 함께 사라졌다). 설비 마스터를 버리면 저장하고, 다시 연
    설비 편집본에는 남 탓 알림이 없다."""
    app, repository = world
    draft_id = _master_memo(app)
    _floor_move(app)
    common_before = repository.latest_revision_id()
    status, refused = _tab_call(app, "POST", "/space/draft/save", {"note": ""})
    assert status == 409 and refused["error"] == "equipment_pending", refused
    assert refused["message"].startswith(
        "가용설비 현황 설비 마스터에 저장하지 않은 설비 편집 1건이 함께 있어 저장하지 않았습니다"
    )
    assert repository.latest_revision_id() == common_before

    status, _ = _tab_call(app, "POST", f"/equipment/drafts/{draft_id}/discard")
    assert status == 200
    status, saved = _tab_call(app, "POST", "/space/draft/save", {"note": ""})
    assert status == 200 and saved["data"]["saved"] is True, saved
    clear_equipment_snapshot_cache()
    status, reopened = _tab_call(app, "POST", "/equipment/drafts")
    assert status == 200 and reopened["data"]["notice"] is None, reopened
    assert reopened["data"]["summary"]["pending"] == 0


def test_someone_elses_save_names_the_common_revision_in_the_master_notice(world: Any) -> None:
    """D2 — 남의 저장으로 설비 마스터 편집본을 다시 세운 알림은 바뀐 쪽 이름(「공통 대장 rN」)을
    Space 알림과 같은 셈으로 적는다(일정 리비전 번호가 아니다)."""
    app, repository = world
    _master_memo(app)
    session = _session(repository)
    repository.save_equipment(
        _request(session, equipment=_set(session.equipment, "EQ-02", "설비이력", "남의 저장"))
    )
    clear_equipment_scenario_cache()
    clear_equipment_snapshot_cache()
    status, opened = _tab_call(app, "POST", "/equipment/drafts")
    assert status == 200, opened
    latest = max(item.revision_no for item in repository.list_revisions())
    assert opened["data"]["notice"] == (
        f"다른 사용자가 설비 데이터를 저장해 편집본을 새 저장본(공통 대장 r{latest})으로 다시 "
        "세웠습니다 — 저장하지 않은 고침 1건을 버렸습니다."
    )


def test_a_fab_refused_save_that_wrote_equipment_keeps_only_the_fab_draft(world: Any) -> None:
    """D5 — 「배치 저장」 에서 FAB 만 남이 먼저 저장해 거절되고 설비 쪽은 저장했으면, 남긴 편집본은
    FAB 대기분만 든다 — 다음 요청이 제 저장을 「다른 사용자가 … 버렸습니다」(EQ-05)로 알리지 않는다.
    답은 설비 쪽을 썼다는 표지와 옮길 쌍을 싣는다(화면이 다른 화면을 다시 받게)."""
    app, repository = world
    mine, theirs = TAB, "t-eqtools-0002"
    _floor_move(app, tab=mine)
    _fab_canvas(app, 120, tab=mine)
    _fab_canvas(app, 130, tab=theirs)
    status, first = _tab_call(app, "POST", "/space/draft/save", {"note": ""}, tab=theirs)
    assert status == 200 and first["data"]["saved"] is True, first
    common_before = repository.latest_revision_id()
    status, answer = _tab_call(app, "POST", "/space/draft/save", {"note": ""}, tab=mine)
    data = answer["data"]
    assert status == 200 and data["saved"] is False, answer
    assert "S.PKG FAB 전체 배치만 저장하지 못했습니다" in data["message"]
    assert data["equipmentSaved"] is True and "follow" in data
    assert repository.latest_revision_id() != common_before
    space = _tab_call(app, "GET", "/space/draft", tab=mine)[1]["data"]
    assert space["rebuilt"] is None and space["rebuiltShort"] is None, space
    assert space["pending"] is True and space["parts"] == ["S.PKG FAB 전체 배치"], space


def test_space_refusals_are_plain_text_without_markdown_escapes(world: Any) -> None:
    """D8 — Space 알림 칸은 마크다운을 그리지 않으므로 거절 글에 막기 글자가 남지 않는다: FAB 적용
    거절 「캔버스 폭은 10~400 …」 에 역빗금이 없고, FAB 거절 안내는 단추 이름을 백틱 대신 「…」 로
    감싼다(지금 화면은 마크다운으로 그려 「10~400」 과 코드 글자로 보인다)."""
    app, _repository = world
    status, opened = _tab_call(app, "GET", "/space/fab/editor")
    editor = opened["data"]["editor"]["data"]
    body = {"epoch": editor["epoch"], "canvas": {"width": 5, "height": 100}, "marks": None}
    status, refused = _tab_call(app, "POST", "/space/fab/apply", body)
    message = refused["data"]["message"]
    assert status == 200 and refused["data"]["accepted"] is False, refused
    assert "10~400" in message and "\\" not in message, message
    mine, theirs = TAB, "t-eqtools-0003"
    _fab_canvas(app, 120, tab=mine)
    _fab_canvas(app, 130, tab=theirs)
    assert _tab_call(app, "POST", "/space/draft/save", {"note": ""}, tab=theirs)[0] == 200
    status, answer = _tab_call(app, "POST", "/space/draft/save", {"note": ""}, tab=mine)
    text = answer["data"]["message"]
    assert "「FAB 배치만 버리기」" in text and "`" not in text, text
