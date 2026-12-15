# Purpose: 새 화면 Preference 가 고른 설비 시나리오의 입력 비가동만 고치고 잠금 · 초안 · 쌍을
# 지키는지 본다.

"""가용설비 현황 › Preference 창구 — 입력 비가동이 설비 시나리오마다 따로다(설비 `0039`).

- 저장은 고른 시나리오의 새 리비전이고(공식이면 바로 공식 발행) 그 탭이 새 리비전으로 옮긴다.
- 잠금은 지금 보는 리비전이 그 시나리오 최신이 아닐 때다(일정 칸과 같은 규칙). 최신에서 적던 중에
  남이 일정만 저장한 탭은 잠그지 않고, 저장 알림이 일정도 바뀌었다고 말한다.
- 저장하지 않은 칸은 일정만 바뀐 리비전을 지나도 남고, 다른 시나리오로 바꾸는 불러오기는 먼저
  묻는다.
"""

from __future__ import annotations

from typing import Any

from test_equipment_migration_0039_schedule_manual_downtime import put_shared, rewind_0039
from test_equipment_scenario_repository import OPERATIONS, _clone, _request, _session, _set
from test_web_draft_life import _call, _master_edit, _ok, _status, world

from capa_simulation import settings
from capa_simulation.api import available_equipment_view as view
from capa_simulation.api import draft_life
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.manual_downtime import ManualRow

__all__ = ["world"]

PROCESS, AUGUST = "Process-A", 202608
PERIOD = "?from=2026-08&to=2026-10"
P = "available_equipment_status@Preference"


def _blocks(app: Any, eq: str | None = None) -> dict[str, Any]:
    data = _ok(app, "GET", f"/views/available-equipment{PERIOD}&tab=preference", eq=eq)
    blocks: dict[str, Any] = data["blocks"]
    return blocks


def _meta(app: Any, eq: str | None = None) -> dict[str, Any]:
    meta: dict[str, Any] = _blocks(app, eq)[f"{P}/downtime.meta"]
    return meta


def _caption(app: Any, eq: str | None = None) -> str:
    return str(_blocks(app, eq)[f"{P}/downtime.caption"]["items"][0])


def _typed(app: Any, units: float, eq: str | None = None) -> dict[str, Any]:
    """Preference 를 열어 8월 칸 하나를 적은 초안 — 저장 본문에 실을 번호까지."""
    draft = _ok(app, "POST", f"/equipment/manual-downtime/draft{PERIOD}", eq=eq)
    op = {
        "seq": draft["seen"].get("m-test", 0) + 1 if isinstance(draft.get("seen"), dict) else 1,
        "at": 1,
        "gen": draft["gen"],
        "op": "write",
        "table": view.MANUAL_TABLE,
        "rows": [PROCESS],
        "cols": [str(AUGUST)],
        "values": [[units]],
    }
    reply = _ok(
        app,
        "POST",
        f"/grid-drafts/{draft['draft_id']}/ops",
        {"mount": "m-test", "known_rev": draft["rev"], "ops": [op]},
        eq=eq,
    )
    assert reply["counts"]["cells"] == 1
    return {**draft, "rev": reply["rev"]}


def _save(
    app: Any, draft: dict[str, Any], eq: str | None = None, *, official: bool
) -> tuple[int, Any]:
    return _call(
        app,
        "PUT",
        f"/equipment/manual-downtime{PERIOD}",
        {
            "draft_id": draft["draft_id"],
            "expected_rev": draft["rev"],
            "saved_by": "담당 A",
            "note": "PM",
            "official": official,
        },
        eq=eq,
    )


def _latest(repository: DuckDBEquipmentRepository, scenario_id: str) -> tuple[str, int]:
    newest = repository.list_schedule_revisions(scenario_id)[0]
    return newest.schedule_revision_id, newest.revision_no


def _rows(repository: DuckDBEquipmentRepository, scenario_id: str) -> tuple[ManualRow, ...]:
    return repository.load_schedule_manual_downtime(_latest(repository, scenario_id)[0])


def _elsewhere(repository: DuckDBEquipmentRepository, scenario_id: str, units: float) -> None:
    """다른 사람의 입력 비가동 저장."""
    repository.save_schedule_manual_downtime(
        scenario_id,
        {(PROCESS, AUGUST): units},
        processes=[PROCESS],
        months=[AUGUST],
        expected_hash=None,
        saved_by="담당 B",
    )
    clear_equipment_repository()


def _schedule_elsewhere(
    repository: DuckDBEquipmentRepository, scenario_id: str, qual: str = "2026-08-20"
) -> None:
    """다른 사람의 일정 저장."""
    session = _session(repository, scenario_id)
    repository.save_equipment(
        _request(session, scenario_id, equipment=_set(session.equipment, "EQ-01", "Qual일정", qual))
    )
    clear_equipment_repository()


def _assumption(repository: DuckDBEquipmentRepository) -> tuple[str, str]:
    """가정 시나리오 하나와 그 최신을 고른 쌍 머리."""
    clone = _clone(repository, "셋업 가속안")
    clear_equipment_repository()
    return clone.equipment_scenario_id, (
        f"{clone.equipment_scenario_id}:{clone.latest_schedule_revision_id}"
    )


# ── 저장 ─────────────────────────────────────────────────────────────────────────────


def test_an_assumption_is_open_and_saves_only_its_own_value(world: Any) -> None:
    app, repository, _clock = world
    scenario_id, eq = _assumption(repository)
    meta = _meta(app, eq)
    assert (meta["locked"], meta["official"]) == (None, False)
    assert _caption(app, eq) == "「셋업 가속안」 · 아직 넣은 입력 비가동이 없습니다"

    status, body = _save(app, _typed(app, 4.0, eq), eq, official=False)

    assert status == 200, body
    revision, number = _latest(repository, scenario_id)
    assert body["data"]["message"] == "「셋업 가속안」 새 리비전 r2로 저장했습니다."
    assert (number, body["data"]["revision_no"]) == (2, 2)
    assert body["data"]["follow"] == {"scenario_id": scenario_id, "schedule_revision_id": revision}
    assert _rows(repository, scenario_id) == ((PROCESS, AUGUST, 4.0),)
    assert _rows(repository, OPERATIONS) == ()
    moved = f"{scenario_id}:{revision}"
    assert _caption(app, moved).startswith("「셋업 가속안」 r2 · 담당 A · PM · ")
    assert _meta(app, moved)["locked"] is None
    # 공식은 그대로다.
    assert _caption(app) == "「운영 일정」 · 아직 넣은 입력 비가동이 없습니다"


def test_the_official_scenario_publishes_on_save(world: Any) -> None:
    """쌍을 싣지 않은 탭(새 세션 기본값)은 새 공식을 저절로 읽는다 — 옮길 쌍이 없다."""
    app, repository, _clock = world
    assert _meta(app)["official"] is True
    before = repository.latest_equipment_release()
    assert before is not None

    status, body = _save(app, _typed(app, 2.0), official=True)

    assert status == 200, body
    number = _latest(repository, OPERATIONS)[1]
    assert (number, before.release_no) == (3, 2)
    assert body["data"]["message"] == "「운영 일정」 새 리비전 r3으로 저장했습니다 — 공식 v3."
    assert body["data"]["follow"] is None
    assert _caption(app).startswith(f"「운영 일정」 r{number} · 담당 A")


def test_a_role_changed_behind_the_screen_refuses_the_save(world: Any) -> None:
    app, repository, _clock = world
    scenario_id, eq = _assumption(repository)
    draft = _typed(app, 4.0, eq)
    release = repository.latest_equipment_release()
    assert release is not None
    repository.publish_equipment_release(
        eq.split(":")[1],
        released_by=None,
        note=None,
        expected_latest_release_no=release.release_no,
    )
    clear_equipment_repository()

    status, body = _save(app, draft, eq, official=False)

    assert (status, body["error"]) == (409, "conflict"), body
    assert "공식이 됐습니다" in body["message"]
    assert _rows(repository, scenario_id) == ()


def test_a_draft_of_another_scenario_is_not_saved(world: Any) -> None:
    """화면이 보는 시나리오와 초안의 시나리오가 다르면 어느 쪽에도 쓰지 않는다."""
    app, repository, _clock = world
    scenario_id, eq = _assumption(repository)
    draft = _typed(app, 4.0, eq)
    official = f"{OPERATIONS}:{_latest(repository, OPERATIONS)[0]}"
    before = [_latest(repository, item) for item in (scenario_id, OPERATIONS)]

    for role in (False, True):
        status, body = _save(app, draft, official, official=role)
        assert (status, body["error"]) == (409, "stale"), body

    assert [_latest(repository, item) for item in (scenario_id, OPERATIONS)] == before


# ── 잠금 ─────────────────────────────────────────────────────────────────────────────


def test_the_table_locks_when_the_shown_revision_is_not_the_newest(world: Any) -> None:
    """남이 일정만 저장했어도 옛 리비전에서는 고치지 않는다 — 저장하면 탭이 남의 일정으로 말없이
    옮겨 간다."""
    app, repository, _clock = world
    scenario_id, eq = _assumption(repository)
    assert _meta(app, eq)["locked"] is None

    _schedule_elsewhere(repository, scenario_id)
    locked = _meta(app, eq)["locked"]
    assert locked is not None and "「셋업 가속안」 최신 r2가 아니라" in locked
    status, body = _save(app, _typed(app, 4.0, eq), eq, official=False)
    assert (status, body["error"], body["message"]) == (409, "locked", locked), body
    assert _latest(repository, scenario_id)[1] == 2

    _elsewhere(repository, scenario_id, 5.0)
    locked = _meta(app, eq)["locked"]
    assert locked is not None and "「셋업 가속안」 최신 r3의 입력 비가동이" in locked
    newest = f"{scenario_id}:{_latest(repository, scenario_id)[0]}"
    assert _meta(app, newest)["locked"] is None


def test_a_schedule_saved_by_someone_else_does_not_take_the_typed_cells(world: Any) -> None:
    """적는 사이 남이 일정을 저장해도 초안이 남고, 저장은 남의 일정 위의 새 리비전이 된다."""
    app, repository, _clock = world
    scenario_id, eq = _assumption(repository)
    draft = _typed(app, 4.0, eq)
    _schedule_elsewhere(repository, scenario_id)

    again = _ok(app, "POST", f"/equipment/manual-downtime/draft{PERIOD}", eq=eq)
    assert again["draft_id"] == draft["draft_id"] and again["dropped"] is None
    assert _meta(app, eq)["locked"] is None
    status, body = _save(app, draft, eq, official=False)

    assert status == 200, body
    revision, number = _latest(repository, scenario_id)
    assert (number, body["data"]["follow"]["schedule_revision_id"]) == (3, revision)
    assert body["data"]["message"] == (
        "「셋업 가속안」 새 리비전 r3으로 저장했습니다. 일정도 그 사이 저장된 최신 r2의 것으로 "
        "바뀌었습니다."
    )
    saved = _session(repository, scenario_id).equipment.set_index("설비명")
    assert str(saved.loc["EQ-01", "Qual일정"])[:10] == "2026-08-20"


def test_typed_cells_do_not_open_an_older_revision(world: Any) -> None:
    """최신에서 적은 칸을 든 채 같은 시나리오의 옛 리비전을 불러오면 값이 같아 초안은 남지만 표는
    잠긴다 — 적던 중에 뒤처진 것이 아니라 옛 리비전을 고른 것이다. 최신으로 돌아오면 이어 적는다."""
    app, repository, _clock = world
    scenario_id, older = _assumption(repository)
    _schedule_elsewhere(repository, scenario_id)
    newest = f"{scenario_id}:{_latest(repository, scenario_id)[0]}"
    draft = _typed(app, 4.0, newest)

    assert "최신 r2가 아니라" in _meta(app, older)["locked"]
    status, body = _save(app, draft, older, official=False)
    assert (status, body["error"]) == (409, "locked"), body

    assert _meta(app, newest)["locked"] is None
    status, body = _save(app, draft, newest, official=False)
    assert status == 200 and "일정도" not in body["data"]["message"], body


def test_typed_cells_stay_open_after_the_tab_moved_to_its_own_schedule(world: Any) -> None:
    """적던 탭이 제 일정 저장으로 새 리비전에 옮긴 뒤 남이 일정을 저장해도 적던 중이다."""
    app, repository, _clock = world
    scenario_id, eq = _assumption(repository)
    draft = _typed(app, 4.0, eq)
    _schedule_elsewhere(repository, scenario_id)
    moved = f"{scenario_id}:{_latest(repository, scenario_id)[0]}"
    assert _meta(app, moved)["locked"] is None

    _schedule_elsewhere(repository, scenario_id, "2026-09-15")

    assert _meta(app, moved)["locked"] is None
    status, body = _save(app, draft, moved, official=False)
    assert status == 200 and "최신 r3의 것으로" in body["data"]["message"], body


def test_an_unpublished_newer_official_revision_locks_the_default_tab(world: Any) -> None:
    """공식 시나리오에 공식이 아닌 더 새 리비전이 있으면 공식을 보는 탭은 최신이 아니다. 최신을
    불러와 저장하면 새 리비전만 남고 공식 지정은 미룬다."""
    app, repository, _clock = world
    session = _session(repository)
    repository.save_equipment(
        _request(
            session,
            equipment=_set(session.equipment, "EQ-01", "Qual일정", "2026-08-20"),
            publish_official=False,
        )
    )
    clear_equipment_repository()
    assert "「운영 일정」 최신 r3이 아니라" in _meta(app)["locked"]

    newest = f"{OPERATIONS}:{_latest(repository, OPERATIONS)[0]}"
    status, body = _save(app, _typed(app, 2.0, newest), newest, official=True)

    assert status == 200, body
    assert "공식 지정은 하지 않았습니다" in body["data"]["message"]
    release = repository.latest_equipment_release()
    assert release is not None and release.release_no == 2


def test_unsaved_equipment_edits_keep_the_tab_where_it_is(world: Any) -> None:
    """남이 바꾼 일정 위에 새 리비전이 섰는데 이 탭이 저장하지 않은 설비 편집을 들었으면 옮기지
    않는다 — 옮기면 그 편집을 버려야 한다. 일정이 그대로면 들고 옮긴다."""
    app, repository, _clock = world
    scenario_id, eq = _assumption(repository)
    opened = _master_edit(app, eq)
    status, body = _save(app, _typed(app, 4.0, eq), eq, official=False)
    assert status == 200, body
    moved = f"{scenario_id}:{body['data']['follow']['schedule_revision_id']}"
    again = _ok(app, "POST", "/equipment/drafts", eq=moved)
    assert (again["draft_id"], again["summary"]["cells"]) == (opened["draft_id"], 1)

    draft = _typed(app, 6.0, moved)
    _schedule_elsewhere(repository, scenario_id)
    status, body = _save(app, draft, moved, official=False)

    assert status == 200 and body["data"]["follow"] is None, body
    assert "이 탭은 r2에 그대로 있습니다" in body["data"]["message"]
    assert "일정도" not in body["data"]["message"]


# ── 시나리오 바꾸기 ──────────────────────────────────────────────────────────────────


def test_switching_scenarios_asks_first_and_then_drops_the_typed_cells(world: Any) -> None:
    app, repository, _clock = world
    scenario_id, eq = _assumption(repository)
    assert _ok(app, "GET", "/equipment-scenarios/edits", eq=eq)["unsaved"] is False
    draft = _typed(app, 4.0, eq)

    assert _ok(app, "GET", "/equipment-scenarios/edits", eq=eq)["unsaved"] is True
    popup = _ok(app, "GET", "/equipment-scenarios/popup?screen=available_equipment_status", eq=eq)
    assert popup["load"]["discard"] == "변경을 버리고 불러오기"
    # 설비 편집은 없다 — 배지 · 저장 구획은 그대로다.
    assert popup["unsaved"] is False

    # 같은 시나리오의 다른 리비전이면 남긴다(값이 같으면 이어 쓴다).
    _ok(app, "POST", f"/equipment-scenarios/edits/discard?scenario={scenario_id}", {}, eq=eq)
    again = _ok(app, "POST", f"/equipment/manual-downtime/draft{PERIOD}", eq=eq)
    assert again["draft_id"] == draft["draft_id"]
    _ok(app, "POST", f"/equipment-scenarios/edits/discard?scenario={OPERATIONS}", {}, eq=eq)
    assert _ok(app, "GET", "/equipment-scenarios/edits", eq=eq)["unsaved"] is False


def test_loading_a_revision_with_another_value_says_what_was_dropped(world: Any) -> None:
    app, repository, _clock = world
    scenario_id, eq = _assumption(repository)
    _typed(app, 4.0, eq)
    _elsewhere(repository, scenario_id, 5.0)
    newest = f"{scenario_id}:{_latest(repository, scenario_id)[0]}"

    reopened = _ok(app, "POST", f"/equipment/manual-downtime/draft{PERIOD}", eq=newest)

    assert reopened["draft"]["cells"] == []
    assert "「셋업 가속안」의 입력 비가동이" in reopened["dropped"]
    assert "칸 1개를 버렸습니다" in reopened["dropped"]


def test_a_default_tab_keeps_its_cells_when_someone_else_publishes_another_value(
    world: Any,
) -> None:
    """쌍 없이 적은 탭 — 남의 저장으로 공식이 옮으면 그 초안이 선 쌍에 남아 잠긴다(말없이 버리지
    않는다). 남이 일정만 발행했으면 묶지 않고 새 공식을 따라간다."""
    app, repository, _clock = world
    draft = _typed(app, 4.0)
    held = _latest(repository, OPERATIONS)[0]
    _schedule_elsewhere(repository, OPERATIONS)
    assert _status(app)["drafts"]["equipment_pair"] is None
    again = _ok(app, "POST", f"/equipment/manual-downtime/draft{PERIOD}")
    assert again["draft_id"] == draft["draft_id"]

    _elsewhere(repository, OPERATIONS, 5.0)

    assert _status(app)["drafts"]["equipment_pair"] == {"scenario": OPERATIONS, "revision": held}
    assert _meta(app)["locked"] is not None
    assert draft_life.losses("", "tabA") in {(), ("manual_downtime",)}
    again = _ok(app, "POST", f"/equipment/manual-downtime/draft{PERIOD}")
    assert again["draft_id"] == draft["draft_id"]


def test_a_pair_that_moves_to_another_scenario_says_what_was_dropped(world: Any) -> None:
    """버리기를 묻지 않고 쌍이 다른 시나리오로 옮으면(합쳐지지 않는 쌍을 서버가 옮김) 두 시나리오의
    값이 같아도 버린 칸 수를 알린다 — 이관 · 복제 바로 뒤에는 값이 늘 같다."""
    app, repository, _clock = world
    _scenario_id, eq = _assumption(repository)
    _typed(app, 4.0, eq)
    official = f"{OPERATIONS}:{_latest(repository, OPERATIONS)[0]}"

    reopened = _ok(app, "POST", f"/equipment/manual-downtime/draft{PERIOD}", eq=official)

    assert reopened["draft"]["cells"] == []
    assert reopened["dropped"] == (
        "설비 시나리오가 「운영 일정」으로 바뀌어 저장하지 않은 입력 비가동 칸 1개를 버렸습니다."
    )
    again = _ok(app, "POST", f"/equipment/manual-downtime/draft{PERIOD}", eq=eq)
    assert again["dropped"] is None


def _restore(app: Any, scenario_id: str, revision: str, eq: str) -> dict[str, Any]:
    """「이 리비전으로 되돌리기」 — 확인 글의 값을 그대로 실어 누른다."""
    path = f"/equipment-scenarios/tools?scenario={scenario_id}&revision={revision}"
    token = _ok(app, "GET", path, eq=eq)["revision"]["restore"]["token"]
    body = {"scenario_id": scenario_id, "revision_id": revision, "token": token}
    return _ok(app, "POST", "/equipment-scenarios/restore", body, eq=eq)


def test_a_restore_to_another_value_does_not_take_the_typed_cells(world: Any) -> None:
    """제 되돌리기가 입력 비가동을 바꾸면 적은 칸을 든 탭은 옮기지 않는다 — 옮기면 그 칸을 묻지 않고
    버린다(저장하지 않은 설비 편집과 같다)."""
    app, repository, _clock = world
    scenario_id, first = _assumption(repository)
    _elsewhere(repository, scenario_id, 4.0)
    held = f"{scenario_id}:{_latest(repository, scenario_id)[0]}"
    draft = _typed(app, 6.0, held)

    reply = _restore(app, scenario_id, first.split(":")[1], held)

    assert reply["follow"] is None and reply["pick_revision"]
    text = reply["notices"][0]["text"]
    assert "새 리비전으로" not in text and "설비 편집" not in text
    assert text.endswith(
        "저장하지 않은 입력 비가동이 있어 이 탭은 r2에 그대로 있습니다 — 최신 r3을 불러오면 그 "
        "칸은 버려집니다."
    )
    again = _ok(app, "POST", f"/equipment/manual-downtime/draft{PERIOD}", eq=held)
    assert (again["draft_id"], again["dropped"]) == (draft["draft_id"], None)
    assert "최신 r3의 입력 비가동이" in _meta(app, held)["locked"]


def test_a_restore_that_keeps_the_value_takes_the_typed_cells_along(world: Any) -> None:
    """일정만 되돌리면 값이 같아 적은 칸을 든 채 새 리비전으로 옮긴다."""
    app, repository, _clock = world
    scenario_id, first = _assumption(repository)
    _schedule_elsewhere(repository, scenario_id)
    held = f"{scenario_id}:{_latest(repository, scenario_id)[0]}"
    draft = _typed(app, 6.0, held)

    reply = _restore(app, scenario_id, first.split(":")[1], held)

    newest, number = _latest(repository, scenario_id)
    assert (number, reply["follow"]["schedule_revision_id"]) == (3, newest)
    moved = f"{scenario_id}:{newest}"
    again = _ok(app, "POST", f"/equipment/manual-downtime/draft{PERIOD}", eq=moved)
    assert (again["draft_id"], again["dropped"]) == (draft["draft_id"], None)
    assert _meta(app, moved)["locked"] is None


# ── 저장 이력 ────────────────────────────────────────────────────────────────────────


def _history(app: Any, eq: str | None = None) -> list[list[Any]]:
    table = _blocks(app, eq)[f"{P}/history.table"]
    names = [column["name"] for column in table["columns"]]
    assert names == ["리비전", "저장 시각", "저장자", "메모", "바뀐 칸", "채운 칸", "대수 합"]
    return [[row[0]["text"], *(cell["text"] for cell in row[2:])] for row in table["rows"]]


def test_the_history_lists_the_revisions_that_changed_the_value(world: Any) -> None:
    """이관한 DB — 시나리오마다 제 줄이 쌓이고, 그 아래 이관 줄과 이관 앞의 공용 저장이 선다."""
    app, repository, _clock = world
    path = settings.EQUIPMENT_DUCKDB_PATH
    rewind_0039(path)
    put_shared(path, ((PROCESS, AUGUST, 2.0),), version=1)
    import duckdb

    with duckdb.connect(str(path)) as connection:
        connection.execute(
            "INSERT INTO equipment_ops.manual_downtime_save (version, saved_by, note, "
            "changed_cells, filled_cells, total_units) VALUES (1, '담당 A', 'PM', 1, 1, 2.0)"
        )
    clear_equipment_repository()
    repository.initialize()
    copied = [
        ["이관", "", "공용 v1에서 복사", "", "1", "2"],
        ["공용 v1", "담당 A", "PM", "1", "1", "2"],
    ]
    assert _history(app) == copied
    assert _caption(app).startswith("「운영 일정」 · 공용 v1에서 옮긴 값 · 담당 A · PM · ")
    scenario_id, eq = _assumption(repository)
    assert _history(app, eq) == [["r1", "홍길동", "「운영 일정」 r2에서 복제", "1", "1", "2"]]

    _schedule_elsewhere(repository, OPERATIONS)
    _elsewhere(repository, OPERATIONS, 3.0)

    assert _history(app) == [["r4", "담당 B", "입력 비가동 1칸", "1", "1", "3"], *copied]
    assert _history(app, eq) == [["r1", "홍길동", "「운영 일정」 r2에서 복제", "1", "1", "2"]]
    label = _blocks(app)[f"{P}/history.label"]["items"][0]
    assert label == "저장 이력 3건"


# ── 시나리오 관리 ────────────────────────────────────────────────────────────────────


def test_the_scenario_tools_say_how_many_cells_a_restore_or_a_release_changes(world: Any) -> None:
    """되돌리기 · 공식 지정이 바꾸는 입력 비가동 칸 수가 확인 값 줄에 서고, 리비전 목록은 출처를
    「입력 비가동」 으로 적는다."""
    app, repository, _clock = world
    scenario_id, _eq = _assumption(repository)
    _elsewhere(repository, scenario_id, 4.0)
    newest, _number = _latest(repository, scenario_id)
    first = repository.list_schedule_revisions(scenario_id)[-1].schedule_revision_id

    def tools(revision: str) -> dict[str, Any]:
        path = f"/equipment-scenarios/tools?scenario={scenario_id}&revision={revision}"
        return _ok(app, "GET", path)

    assert "입력 비가동 1칸 바뀜" in tools(first)["revision"]["restore"]["value_line"]
    lines = [line["text"] for line in tools(newest)["revision"]["publish"]["lines"]]
    assert "입력 비가동 1칸이 지금 공식과 다름" in lines
    unchanged = tools(first)["revision"]["publish"]["lines"]
    assert not any("입력 비가동" in line["text"] for line in unchanged)
    view_data = _ok(app, "GET", f"/views/scenario-management/equipment?scenario={scenario_id}")
    rows = view_data["blocks"]["scenario_management@설비 시나리오/revisions"]["rows"]
    assert "입력 비가동" in {cell["text"] for cell in rows[0]}
    assert "입력 비가동 1" in view_data["count_line"]
