# Purpose: 새 서버 설비 시나리오 보관 · 되살리기 · 영구 삭제 창구와 사라진 쌍 옮기기를 지킨다.

"""새 서버의 보관 창구(`api.equipment_scenario_archive`)와 사라진 쌍(`api.pair_move.leave_missing`).

- 쓰기는 저장소 함수를 부르므로 쓴 뒤 저장소를 직접 읽어 본다. 저장소의 규칙(무엇을 지우나 · 언제
  되살리지 않나)은 `test_equipment_scenario_archive.py` 몫이고, 여기서는 확인 재료 · 거절 · 알림 ·
  탭의 쌍을 본다.
- 보던 시나리오가 사라진 탭은 공식으로 옮겨 가며 한 번 알린다 — 설비 화면 · Space(3D 도 이 창구다)가
  같은 쌍을 따른다.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import unquote

import pytest
from asgi_driver import http
from test_equipment_scenario_repository import (
    OPERATIONS,
    _clone,
    _request,
    _scenario,
    _session,
    _set,
)
from test_web_equipment_scenario_tools import TAB, _get, _headers, _post, world  # noqa: F401

from capa_simulation.api import space_draft
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_scenario_cache,
    clear_equipment_snapshot_cache,
)


@pytest.fixture
def setup(world: Any) -> tuple[Any, Any, str]:  # noqa: F811
    """(앱, 저장소, 「셋업 실무」 id) — 공식 「운영 일정」 r2 에서 복제한 가정 시나리오 하나."""
    app, repository = world
    scenario = _clone(repository).equipment_scenario_id
    clear_equipment_scenario_cache()
    return app, repository, scenario


def _pair(repository: Any, scenario: str) -> str:
    return f"{scenario}:{_scenario(repository, scenario).latest_schedule_revision_id}"


def _archive(app: Any, scenario: str, **options: Any) -> dict[str, Any]:
    status, answer = _post(
        app,
        "/equipment-scenarios/archive",
        {"scenario_id": scenario, "confirmed": True},
        **options,
    )
    assert status == 200, answer
    data: dict[str, Any] = answer["data"]
    return data


def test_the_archive_button_locks_on_the_official_scenario_with_the_reason(setup: Any) -> None:
    app, repository, scenario = setup

    official = _get(app, f"/equipment-scenarios/archived?scenario={OPERATIONS}")
    assert official["archive"]["kind"] == "locked"
    assert official["archive"]["help"].startswith("지금 공식인 설비 시나리오는 보관할 수 없습니다")
    ready = _get(app, f"/equipment-scenarios/archived?scenario={scenario}")
    assert ready["archive"]["kind"] == "ready"
    assert ready["archive"]["confirm"] == "「셋업 실무」를 보관합니다"
    assert ready["box"] == {"items": [], "picked": None}

    data = _archive(app, OPERATIONS)
    assert "지금 공식이라 보관할 수 없습니다" in data["refused"]["message"]
    assert _scenario(repository, OPERATIONS).status == "ACTIVE"


def test_archiving_moves_this_tab_to_the_official_pair_and_fills_the_box(setup: Any) -> None:
    app, repository, scenario = setup
    held = _pair(repository, scenario)

    data = _archive(app, scenario, eq=held, key="k-archive-0001")

    assert data["notices"][0]["text"] == (
        "설비 시나리오 「셋업 실무」를 보관했습니다. 이 탭은 공식 설비 시나리오로 옮겼습니다."
    )
    official = _pair(repository, OPERATIONS)
    assert ":".join(data["follow"].values()) == official
    # 같은 열쇠의 둘째 누름은 첫 답이다(「이미 보관」 거절이 아니라).
    assert _archive(app, scenario, eq=held, key="k-archive-0001") == data
    box = _get(app, "/equipment-scenarios/archived", official)["box"]
    assert [item["name"] for item in box["items"]] == ["셋업 실무"]
    assert box["picked"]["scope"] == (
        "리비전 1개 · 일정 3행 · 비가동 1행 · 배치 차이 0건 · 입력 비가동 0칸 · 공식 지정 이력 "
        "0건이 지워지고 되돌릴 수 없습니다."
    )
    # 탭의 목록 · 고르기에서 빠진다.
    tab = _get(app, "/views/scenario-management/equipment", official)
    assert [item["name"] for item in tab["scenarios"]] == ["운영 일정"]
    popup = _get(app, "/equipment-scenarios/popup?screen=available_equipment_status", official)
    assert [item["label"] for item in popup["load"]["scenarios"]] == ["운영 일정"]


def test_an_unconfirmed_archive_writes_nothing(setup: Any) -> None:
    app, repository, scenario = setup
    status, answer = _post(app, "/equipment-scenarios/archive", {"scenario_id": scenario})
    assert status == 422 and answer["message"] == "보관 확인을 체크하세요."
    assert _scenario(repository, scenario).status == "ACTIVE"


def test_an_unsaved_edit_in_this_tab_keeps_its_scenario_from_being_archived(setup: Any) -> None:
    app, repository, scenario = setup
    held = _pair(repository, scenario)
    _edit_a_cell(app, held)

    tool = _get(app, f"/equipment-scenarios/archived?scenario={scenario}", held)["archive"]
    assert tool["kind"] == "locked" and "저장하지 않은 편집" in tool["mark"]["text"]
    refused = _archive(app, scenario, eq=held)["refused"]
    assert refused["code"] == "unsaved"
    assert _scenario(repository, scenario).status == "ACTIVE"


def test_bringing_back_says_how_many_units_have_no_schedule(setup: Any) -> None:
    from test_equipment_scenario_repository import _with_unit

    app, repository, scenario = setup
    _archive(app, scenario)
    session = _session(repository)
    repository.save_equipment(
        _request(session, equipment=_with_unit(session.equipment, "EQ-LATER", 85))
    )
    clear_equipment_snapshot_cache()

    status, answer = _post(app, "/equipment-scenarios/unarchive", {"scenario_id": scenario})

    assert status == 200
    assert answer["data"]["notices"][0]["text"] == (
        "설비 시나리오 「셋업 실무」를 되살렸습니다 — 일정 없음 1대"
    )
    assert answer["data"]["pick_scenario"] == scenario
    assert _get(app, "/equipment-scenarios/archived")["box"]["items"] == []
    # 되살린 쌍을 다시 든 탭은 옮겨지지 않는다.
    response = http(
        app,
        "GET",
        "/api/v1/equipment-scenarios/unsaved",
        headers=_headers(_pair(repository, scenario)),
    )
    assert response.header("x-capa-eq-moved") is None


def test_bringing_back_is_reported_even_if_the_count_cannot_be_read(
    setup: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """되살리기는 이미 저장됐다 — 그 뒤 「일정 없음」 대수를 못 읽어도 되살렸다고 말한다."""
    from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository

    app, repository, scenario = setup
    _archive(app, scenario)

    def broken(*_args: Any) -> Any:
        raise OSError("잠깐 못 읽음")

    monkeypatch.setattr(DuckDBEquipmentRepository, "load_merged_snapshot", broken)
    _status, answer = _post(app, "/equipment-scenarios/unarchive", {"scenario_id": scenario})

    assert "refused" not in answer["data"], answer
    assert answer["data"]["notices"][0]["text"] == "설비 시나리오 「셋업 실무」를 되살렸습니다."
    assert _scenario(repository, scenario).status == "ACTIVE"


def test_a_scenario_that_does_not_fit_the_ledger_is_not_brought_back_and_says_why(
    setup: Any,
) -> None:
    app, repository, scenario = setup
    _archive(app, scenario)
    for column in ("Qual일정", "Qual상태"):
        session = _session(repository)
        repository.save_equipment(
            _request(session, equipment=_set(session.equipment, "EQ-02", column, None))
        )
    clear_equipment_snapshot_cache()

    _status, answer = _post(app, "/equipment-scenarios/unarchive", {"scenario_id": scenario})

    message = answer["data"]["refused"]["message"]
    assert message.startswith("되살리지 않았습니다: 「셋업 실무」 r1을 지금 공통 대장과 합칠 수")
    assert "EQ-02" in message and "Qual상태" in message
    assert _scenario(repository, scenario).status == "ARCHIVED"


def test_purging_needs_the_name_and_the_amount_that_was_shown(setup: Any) -> None:
    app, repository, scenario = setup
    _archive(app, scenario)
    seen = _get(app, "/equipment-scenarios/archived")["box"]["picked"]["seen"]
    body = {"scenario_id": scenario, "typed": "셋업", "seen": seen}

    status, answer = _post(app, "/equipment-scenarios/purge", body)
    assert status == 422 and "이름을 그대로" in answer["message"]
    other = {**seen, "revisions": seen["revisions"] + 1}
    _status, answer = _post(
        app, "/equipment-scenarios/purge", {**body, "typed": "셋업 실무", "seen": other}
    )
    assert "지울 양이 바뀌었습니다" in answer["data"]["refused"]["message"]
    assert _scenario(repository, scenario).status == "ARCHIVED"

    _status, answer = _post(app, "/equipment-scenarios/purge", {**body, "typed": "셋업 실무"})
    assert answer["data"]["notices"][0]["text"] == (
        "설비 시나리오 「셋업 실무」를 영구 삭제했습니다 — 리비전 1개"
    )
    assert [item.scenario_name for item in repository.list_equipment_scenarios()] == ["운영 일정"]


def test_a_purged_revision_does_not_stay_readable_from_the_cache(setup: Any) -> None:
    """본문 캐시는 리비전 id 를 키로 들어 쓰기만으로는 비지 않는다 — 지운 일정이 남아 열리지
    않는다."""
    from capa_simulation import settings
    from capa_simulation.persistence.equipment_cache import (
        latest_equipment_revision_id,
        load_merged_equipment_snapshot,
    )

    app, repository, scenario = setup
    _moved(app, "/equipment-scenarios/unsaved", _pair(repository, scenario))
    database = str(settings.EQUIPMENT_DUCKDB_PATH)
    common = latest_equipment_revision_id(database)
    revision = _scenario(repository, scenario).latest_schedule_revision_id
    assert common is not None
    assert load_merged_equipment_snapshot(database, common, revision) is not None
    _archive(app, scenario)
    seen = _get(app, "/equipment-scenarios/archived")["box"]["picked"]["seen"]
    body = {"scenario_id": scenario, "typed": "셋업 실무", "seen": seen}

    status, answer = _post(app, "/equipment-scenarios/purge", body)

    assert status == 200 and "refused" not in answer["data"], answer
    with pytest.raises(KeyError):
        load_merged_equipment_snapshot(database, common, revision)


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("archive", {"confirmed": True}),
        ("unarchive", {}),
        ("purge", {"typed": "셋업 실무", "seen": {}}),
    ],
)
def test_writes_below_the_manager_grade_are_refused(
    setup: Any, path: str, body: dict[str, Any]
) -> None:
    from capa_simulation.auth import grades

    app, repository, scenario = setup
    if path != "archive":
        repository.archive_equipment_scenario(scenario)
        clear_equipment_scenario_cache()
    status_before = _scenario(repository, scenario).status
    grades.install_caller_source(lambda: grades.Caller(grades.EDITOR))
    try:
        status, answer = _post(
            app, f"/equipment-scenarios/{path}", {"scenario_id": scenario, **body}
        )
    finally:
        grades.install_caller_source(None)

    assert status == 403, answer
    assert answer["message"] == "관리자부터 설비 시나리오를 만들거나 고칠 수 있습니다"
    assert _scenario(repository, scenario).status == status_before


# ── 보던 시나리오가 사라진 탭 ─────────────────────────────────────────────────────────


def _edit_a_cell(app: Any, pair: str) -> None:
    """그 쌍의 설비 마스터 편집본에 저장하지 않은 칸 하나."""
    status, opened = _post(app, "/equipment/drafts", {}, eq=pair)
    assert status == 200, opened
    draft = opened["data"]["draft_id"]
    status, answer = _post(
        app,
        f"/equipment/drafts/{draft}/ops",
        {"ops": [{"op": "cell", "id": "s:EQ-01", "col": "담당자", "text": "담당Z"}]},
        eq=pair,
    )
    assert status == 200, answer
    assert answer["data"]["summary"]["cells"] == 1


def _moved(app: Any, path: str, pair: str) -> tuple[str | None, dict[str, Any]]:
    """그 쌍으로 부른 답이 실은 옮긴 쌍과 알림 표지."""
    response = http(app, "GET", f"/api/v1{path}", headers=_headers(pair))
    assert response.status == 200, response.body
    note = response.header("x-capa-eq-moved-note")
    return response.header("x-capa-eq-moved"), json.loads(unquote(note)) if note else {}


@pytest.mark.parametrize("gone", ["archived", "purged"])
@pytest.mark.parametrize(
    "path",
    [
        "/equipment-scenarios/unsaved",
        "/views/scenario-management/equipment",
        "/space/stamp",
    ],
)
def test_a_tab_on_a_gone_scenario_moves_to_the_official_one_and_is_told_once(
    setup: Any, gone: str, path: str
) -> None:
    app, repository, scenario = setup
    held = _pair(repository, scenario)
    _edit_a_cell(app, held)
    # 본문 캐시가 든 채(다른 프로세스가 지운 것처럼) — 지운 리비전이 캐시에서 열려 남지 않는다.
    repository.archive_equipment_scenario(scenario)
    if gone == "purged":
        repository.purge_equipment_scenario(scenario, typed_name="셋업 실무")
    clear_equipment_scenario_cache()

    query = f"?eq={held}" if path.startswith("/views") else ""
    moved, note = _moved(app, path + query, held)

    assert moved == _pair(repository, OPERATIONS)
    why = (
        "「셋업 실무」는 보관한 설비 시나리오라"
        if gone == "archived"
        else "보던 설비 시나리오가 영구 삭제되어"
    )
    assert note["full"] == (
        f"{why} 「운영 일정」 r2로 열었습니다. 저장하지 않은 설비 편집은 버렸습니다."
    )
    assert note["code"] == "SB-14" and "보관하거나 영구 삭제" in note["cause"]
    held_draft = space_draft.peek("", TAB)
    assert held_draft is None or not held_draft.unsaved()
    # 같은 탭의 다음 요청이 아직 옛 쌍이어도 같은 알림(같은 id)이고 새로 버리지 않는다.
    again, second = _moved(app, "/equipment-scenarios/unsaved", held)
    assert (again, second["id"], second["full"]) == (moved, note["id"], note["full"])


@pytest.mark.parametrize("opened", [True, False])
def test_a_scenario_archived_again_moves_and_tells_the_tab_again(setup: Any, opened: bool) -> None:
    """보관 → 되살리기 → 다시 불러오기 → 다시 보관. 옛 쌍 · 옮긴 쌍이 첫 번과 같아도 다른 옮김이다 —
    같은 id 면 화면이 이미 본 것으로 거르고 옛 쌍에 남아, 그 탭의 저장이 공식에 들어간다.
    `opened` 가 거짓이면 다시 불러온 쌍으로 아무것도 읽기 전에 남이 또 보관한 때다."""
    app, repository, scenario = setup
    held = _pair(repository, scenario)
    _archive(app, scenario)
    moved, first = _moved(app, "/equipment-scenarios/unsaved", held)
    _status, _answer = _post(app, "/equipment-scenarios/unarchive", {"scenario_id": scenario})
    picked = held.split(":")[1]
    _get(app, f"/equipment-scenarios/activation?scenario={scenario}&revision={picked}", moved)
    if opened:
        assert _moved(app, "/equipment-scenarios/unsaved", held) == (None, {})
    _archive(app, scenario)

    again, second = _moved(app, "/equipment-scenarios/unsaved", held)

    assert again == moved == _pair(repository, OPERATIONS)
    assert second["full"] == first["full"] and second["id"] != first["id"]
    # 그 옮김을 실은 다른 답은 같은 id 다 — 화면은 한 번만 알린다.
    assert _moved(app, "/space/stamp", held)[1]["id"] == second["id"]


def test_a_tab_that_never_held_the_gone_scenario_stays_where_it_was(setup: Any) -> None:
    app, repository, scenario = setup
    repository.archive_equipment_scenario(scenario)
    clear_equipment_scenario_cache()
    moved, note = _moved(app, "/equipment-scenarios/unsaved", _pair(repository, OPERATIONS))
    assert moved is None and note == {}


def test_a_save_into_a_scenario_archived_meanwhile_is_not_written_elsewhere(setup: Any) -> None:
    """남이 보관한 뒤 누른 「리비전 저장」 은 공식에 쓰지 않고 다시 연다."""
    app, repository, scenario = setup
    held = _pair(repository, scenario)
    status, opened = _post(app, "/equipment/drafts", {}, eq=held)
    draft = opened["data"]["draft_id"]
    _post(
        app,
        f"/equipment/drafts/{draft}/ops",
        {"ops": [{"op": "cell", "id": "s:EQ-01", "col": "담당자", "text": "담당Z"}]},
        eq=held,
    )
    before = (repository.latest_revision_id(), _scenario(repository, OPERATIONS).revision_count)
    repository.archive_equipment_scenario(scenario)
    clear_equipment_scenario_cache()

    status, answer = _post(app, f"/equipment/drafts/{draft}/save", {"note": "x"}, eq=held)

    assert status == 200
    data = answer["data"]
    assert data["saved"] is False
    assert data["message"].startswith(
        "저장하지 않았습니다 — 「셋업 실무」는 보관한 설비 시나리오라 「운영 일정」 r2로"
    )
    after = (repository.latest_revision_id(), _scenario(repository, OPERATIONS).revision_count)
    assert after == before


def test_manual_downtime_typed_for_a_gone_scenario_does_not_linger(setup: Any) -> None:
    """입력 비가동 초안이 사라진 시나리오를 다시 물지 않는다 — 쌍 머리 없는 다음 요청도 공식에
    서고, 「변경을 버리고 불러오기」 를 묻지 않는다."""
    from test_web_draft_life import _ok
    from test_web_manual_downtime import _typed

    app, repository, scenario = setup
    held = _pair(repository, scenario)
    _typed(app, 3.0, held)
    assert _ok(app, "GET", "/equipment-scenarios/edits", eq=held)["unsaved"] is True
    repository.archive_equipment_scenario(scenario)
    clear_equipment_scenario_cache()

    _ok(app, "GET", "/equipment-scenarios/unsaved", eq=held)

    assert _ok(app, "GET", "/equipment-scenarios/edits")["unsaved"] is False
    unsaved = _ok(app, "GET", "/equipment-scenarios/unsaved")
    assert unsaved["suffix"].startswith("설비 시나리오 · 운영 일정 · r2")
