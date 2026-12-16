# Purpose: 탭의 설비 시나리오 쌍이 이어서 옮거나 사라진 뒤 불러온 목록 · 저장 · 까닭 글을 지킨다.

"""고치던 탭의 쌍이 옮는 길(앞당김 · 제 저장 · 공식 지정 · 보관)이 겹칠 때 새 서버가 지킬 것.

- 불러온 목록은 쌍이 몇 번을 이어 옮아도 남는다 — 사람이 다른 쌍을 고르면 새로 시작한다.
- 고치던 시나리오가 공식이 되면 저장은 한 번만 거절하고 까닭을 말한다.
- 사라진 시나리오에 적던 것은 무엇을 버렸는지 갈라 말하고, 눌린 저장은 저장하지 않았다고 말한다.

쌍 하나의 옮김은 `test_web_equipment_schedule_carry.py` · `test_web_equipment_archive.py` 몫이다.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import unquote

import pytest
from asgi_driver import http
from test_equipment_scenario_repository import OPERATIONS, _request, _scenario, _session, _set
from test_web_equipment_scenario_seams import INCLUDE, LATE, _publish, _scenes
from test_web_equipment_scenes import (
    _call,
    _cell,
    _clone,
    _errors,
    _forget,
    _open,
    _ops,
    _pair,
    _their_save,
    world,  # noqa: F401 — 픽스처를 이 모듈에 들인다
)
from test_web_equipment_schedule_carry import (
    _held,
    _save,
    _stored,
    _their_downtime,
    _their_manual,
)

PERIOD = "?from=2026-08&to=2026-10"
QUAL = _cell("EQ-01", "Qual일정", "2026-09-01")
SAVES = ["/space/draft/save", "/equipment-scenarios/save", "/equipment/drafts/{id}/save"]


def _ok(app: Any, method: str, path: str, body: Any = None, *, eq: str | None) -> dict[str, Any]:
    status, answer, _headers = _call(app, method, path, body, eq=eq)
    assert status == 200, answer
    return dict(answer["data"])


def _typed(app: Any, eq: str | None, units: float = 6.0) -> dict[str, Any]:
    """Preference 를 열어 8월 칸 하나를 적은 초안 — 저장 본문에 실을 번호까지."""
    from capa_simulation.api.available_equipment_view import MANUAL_TABLE

    draft = _ok(app, "POST", f"/equipment/manual-downtime/draft{PERIOD}", {}, eq=eq)
    reply = _ok(
        app,
        "POST",
        f"/grid-drafts/{draft['draft_id']}/ops",
        _write(draft, MANUAL_TABLE, units),
        eq=eq,
    )
    assert reply["counts"]["cells"] == 1
    return {**draft, "rev": reply["rev"]}


def _write(draft: dict[str, Any], table: str, units: float) -> dict[str, Any]:
    op = {
        "seq": 1,
        "at": 1,
        "gen": draft["gen"],
        "op": "write",
        "table": table,
        "rows": ["Process-A"],
        "cols": ["202608"],
        "values": [[units]],
    }
    return {"mount": "m-moves", "known_rev": draft["rev"], "ops": [op]}


def _save_manual(app: Any, draft: dict[str, Any], eq: str | None) -> tuple[int, dict[str, Any]]:
    body = {
        "draft_id": draft["draft_id"],
        "expected_rev": draft["rev"],
        "saved_by": "",
        "note": "",
        "official": False,
    }
    status, answer, _ = _call(app, "PUT", f"/equipment/manual-downtime{PERIOD}", body, eq=eq)
    return status, answer


def _loaded(app: Any, eq: str | None) -> str:
    """모든 호기를 불러온 편집본 번호."""
    draft_id = str(_open(app, eq)["draft_id"])
    _ok(app, "POST", f"/equipment/drafts/{draft_id}/load", {"kind": "all"}, eq=eq)
    return draft_id


def _rows(opened: dict[str, Any]) -> list[str]:
    return [str(row["id"]) for row in opened["grid"]["rows"]]


BOTH = ["s:EQ-01", "s:EQ-02"]


def _elsewhere(app: Any, eq: str) -> str:
    """설비 마스터 밖의 화면이 남의 저장을 알아채 옮긴 쌍."""
    status, answer, headers = _call(app, "GET", "/views/available-equipment", eq=eq)
    assert status == 200, answer
    return headers["x-capa-eq-moved"]


# ---------------------------------------------------------------- 불러온 목록
@pytest.mark.parametrize("then", ["spread", "manual"])
def test_the_loaded_rows_stay_after_two_moves_seen_elsewhere(world: Any, then: str) -> None:  # noqa: F811
    """설비 마스터를 떠나 있는 동안 쌍이 이어서 두 번 옮았다(함께 넣기 두 번 · 함께 넣기 + 이 탭의
    입력 비가동 저장) — 돌아온 표가 고치던 줄을 그대로 보인다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    _ops(app, _loaded(app, old), old, QUAL)
    _their_downtime(repository, OPERATIONS, "2026-10-01")
    middle = _elsewhere(app, old)
    if then == "spread":
        _their_downtime(repository, OPERATIONS, "2026-11-01")
        last = _elsewhere(app, middle)
    else:
        status, saved = _save_manual(app, _typed(app, middle), middle)
        assert status == 200, saved
        last = ":".join(saved["data"]["follow"].values())
    assert last == _pair(repository, chosen) and len({old, middle, last}) == 3

    opened = _open(app, last)

    assert _rows(opened) == BOTH
    assert opened["summary"]["total"] == 1

    # 사람이 다른 리비전을 고르면 빈 표에서 시작한다.
    _ok(app, "POST", "/equipment-scenarios/edits/discard", {}, eq=last)
    _loaded(app, last)
    scenario, revision = old.split(":")
    path = f"/equipment-scenarios/activation?scenario={scenario}&revision={revision}"
    _ok(app, "GET", path, eq=last)
    assert _rows(_open(app, old)) == []


@pytest.mark.parametrize("path", SAVES[:2])
def test_the_loaded_rows_stay_after_this_tab_saves_from_another_place(
    world: Any,  # noqa: F811
    path: str,
) -> None:
    """Space · 사이드바 팝업에서 저장해 쌍이 새 리비전으로 옮아도 설비 마스터의 목록은 그대로다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    _ops(app, _loaded(app, old), old, QUAL)

    saved = _ok(app, "POST", path, {"note": ""}, eq=old)

    new = ":".join(saved["follow"].values())
    assert saved["saved"] is True and new == _pair(repository, chosen) != old
    assert _rows(_open(app, new)) == BOTH


# ---------------------------------------------------------------- 고치던 중 공식 지정
@pytest.mark.parametrize("path", SAVES)
def test_a_save_into_a_scenario_made_official_meanwhile_is_refused_once(
    world: Any,  # noqa: F811
    path: str,
) -> None:
    """고치던 가정 시나리오를 남이 공식으로 지정했다 — 첫 누름은 그 사실을 말하고 쓰지 않으며, 다음
    누름은 새 공식으로 저장한다(저장 자리 셋이 같다)."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    pair = _pair(repository, chosen)
    draft_id = str(_open(app, pair)["draft_id"])
    _ops(app, draft_id, pair, QUAL)
    _publish(repository, chosen)
    _forget()
    path = path.format(id=draft_id)

    first = _ok_or_refused(app, path, pair)

    assert "「셋업 실무」가 공식 v2로 지정" in first, first
    assert "지정하세요" not in first
    assert _pair(repository, chosen) == pair
    status, second, _ = _call(app, "POST", path, {"note": ""}, eq=pair)
    assert status == 200 and second["data"]["saved"] is True, second
    _forget()
    assert _stored(repository, chosen, "EQ-01", "Qual일정") == "2026-09-01"
    release = repository.latest_equipment_release()
    assert release is not None and release.release_no == 3


def _ok_or_refused(app: Any, path: str, eq: str) -> str:
    """쓰지 않은 저장 누름의 글(거절 꼴은 저장 자리마다 다르다)."""
    _status, answer, _ = _call(app, "POST", path, {"note": ""}, eq=eq)
    data = answer.get("data") or {}
    assert data.get("saved") is not True, answer
    refused = data.get("refused") or (data if data.get("message") else answer)
    return str(refused["message"])


def test_a_save_after_this_tab_made_its_scenario_official_is_written_at_once(world: Any) -> None:  # noqa: F811
    """이 탭이 스스로 지정했으면 이미 아는 일이다 — 첫 누름이 저장된다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    pair = _pair(repository, chosen)
    draft_id = str(_open(app, pair)["draft_id"])
    _ops(app, draft_id, pair, QUAL)
    revision = pair.split(":")[1]
    query = f"?scenario={chosen}&revision={revision}"
    tools = _ok(app, "GET", f"/equipment-scenarios/tools{query}", eq=pair)
    body = {
        "scenario_id": chosen,
        "revision_id": revision,
        "token": tools["revision"]["publish"]["token"],
    }
    _ok(app, "POST", "/equipment-scenarios/publish", body, eq=pair)

    assert _save(app, draft_id, pair)["saved"] is True


# ---------------------------------------------------------------- 알림 글
def test_the_notice_names_the_revision_that_spread_not_a_later_manual_save(world: Any) -> None:  # noqa: F811
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    _ops(app, str(_open(app, old)["draft_id"]), old, QUAL)
    _their_downtime(repository, OPERATIONS, "2026-10-01")
    _their_manual(repository, chosen, 1.5)

    again = _open(app, old)

    assert _scenario(repository, chosen).latest_revision_no == 3
    cause = "다른 시나리오의 「함께 넣기」 r2가 들어와"
    assert again["noticeShort"].startswith(cause) and again["notice"].startswith(cause), again


def test_a_manual_save_tells_the_schedule_moved_even_with_schedule_edits(world: Any) -> None:  # noqa: F811
    """입력 비가동을 적는 동안 함께 넣기가 들어왔다 — 일정 편집을 든 탭의 저장 알림도 일정이
    바뀌었다고 말하고, 편집을 든 채 새 리비전으로 옮긴다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    _ops(app, str(_open(app, old)["draft_id"]), old, QUAL)
    draft = _typed(app, old)
    _their_downtime(repository, OPERATIONS, "2026-10-01")

    status, answer = _save_manual(app, draft, old)

    assert status == 200, answer
    assert answer["data"]["message"] == (
        "「셋업 실무」 새 리비전 r3으로 저장했습니다. 일정도 그 사이 저장된 최신 r2의 것으로 "
        "바뀌었습니다."
    )
    new = ":".join(answer["data"]["follow"].values())
    assert new == _pair(repository, chosen)
    assert _open(app, new)["summary"]["total"] == 1


# ---------------------------------------------------------------- 사라진 시나리오
def _gone(app: Any, eq: str | None) -> dict[str, Any]:
    """곁 요청이 실어 온 옮김 알림 표지."""
    _status, _answer, headers = _call(app, "GET", "/equipment-scenarios/unsaved", eq=eq)
    return dict(json.loads(unquote(headers["x-capa-eq-moved-note"])))


@pytest.mark.parametrize("held", ["manual", "both"])
def test_the_gone_notice_names_what_was_dropped(world: Any, held: str) -> None:  # noqa: F811
    """입력 비가동만 적던 탭에 설비 편집을 버렸다고 하지 않는다. 짧은 글은 시나리오 이름이 길어도
    버렸다는 말을 잃지 않는다."""
    from capa_simulation import alerts

    app, repository = world
    name = "2027년 하반기 반입 지연 대비 셋업 가속 검토안 셋째 판"
    chosen = _clone(repository, name)
    pair = _pair(repository, chosen)
    if held == "both":
        _ops(app, str(_open(app, pair)["draft_id"]), pair, QUAL)
    _typed(app, pair)
    repository.archive_equipment_scenario(chosen)
    _forget()

    note = _gone(app, pair)

    what = "입력 비가동" if held == "manual" else "설비 편집과 입력 비가동"
    assert note["full"].endswith(f"r1로 열었습니다. 저장하지 않은 {what}은 버렸습니다."), note
    assert note["short"].startswith(f"저장하지 않은 {what}을 버렸습니다 — "), note
    assert len(note["short"]) <= alerts.SHORT_LIMIT


def test_the_tab_that_archives_its_own_scenario_is_not_told_twice(world: Any) -> None:  # noqa: F811
    """제 손으로 보관한 탭은 결과 알림이 이미 옮긴다고 말했다 — 옛 쌍을 실은 늦은 요청은 옮긴 쌍만
    알리고, 같은 시나리오를 보던 다른 탭에는 까닭을 알린다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    pair = _pair(repository, chosen)
    _open(app, pair)
    body = {"scenario_id": chosen, "confirmed": True}
    done = _ok(app, "POST", "/equipment-scenarios/archive", body, eq=pair)
    official = _pair(repository, OPERATIONS)
    assert ":".join(done["follow"].values()) == official

    for path in ("/shell/changes", "/equipment-scenarios/unsaved"):
        _status, _answer, headers = _call(app, "GET", path, eq=pair)
        assert "x-capa-eq-moved-note" not in headers, path
    assert headers["x-capa-eq-moved"] == official
    other = http(
        app,
        "GET",
        "/api/v1/equipment-scenarios/unsaved",
        headers={"x-capa-tab": "t-other-0001", "x-capa-eq": pair},
    )
    assert other.header("x-capa-eq-moved-note") is not None


@pytest.mark.parametrize("case", ["first", "seen", "manual"])
def test_a_default_tab_is_told_why_its_save_was_not_written(world: Any, case: str) -> None:  # noqa: F811
    """쌍을 고르지 않고 공식을 고치던 탭 — 다른 시나리오가 공식이 되고 옛 공식이 보관된 뒤 누른
    저장이 까닭을 말한다. 그 저장이 처음 알아챔 · 곁 요청이 먼저 알아채 편집을 버림 · 고치는 사이
    입력 비가동만 저장돼 공식 리비전이 한 번 옮았던 때(`manual`)."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    draft_id = str(_open(app, None)["draft_id"])
    _ops(app, draft_id, None, QUAL)
    if case == "manual":
        cells = {("Process-A", 202608): 2.0}
        repository.save_schedule_manual_downtime(
            OPERATIONS, cells, processes=["Process-A"], months=[202608], expected_hash=None
        )
        _forget()
        _ok(app, "GET", f"/equipment/drafts/{draft_id}", eq=None)
    _publish(repository, chosen)
    repository.archive_equipment_scenario(OPERATIONS)
    _forget()
    if case != "first":
        assert "설비 편집은 버렸습니다" in _gone(app, None)["full"]

    answer = _save(app, draft_id, None)

    assert answer["saved"] is False
    assert answer["message"] == (
        "저장하지 않았습니다 — 「운영 일정」은 보관한 설비 시나리오라 「셋업 실무」 r1로 "
        "열었습니다. 저장하지 않은 설비 편집은 버렸습니다."
    )
    assert _stored(repository, chosen, "EQ-01", "Qual일정") != "2026-09-01"


def test_a_default_tab_told_of_a_spread_by_its_save_keeps_the_edit(world: Any) -> None:  # noqa: F811
    """쌍을 고르지 않은 탭의 「리비전 저장」 이 함께 넣기를 처음 알아챘다(그 사이 다른 시나리오가
    공식이 됨) — 편집을 다시 얹었다고 말하고 다음 누름이 저장한다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    draft_id = str(_open(app, None)["draft_id"])
    _ops(app, draft_id, None, QUAL)
    _their_downtime(repository, chosen, "2026-10-01")
    _publish(repository, chosen)
    _forget()

    first = _save(app, draft_id, None)

    assert first["saved"] is False and "일정 편집 1건을 다시 얹었습니다" in first["message"], first
    moved = _pair(repository, OPERATIONS)
    assert _save(app, str(first["draft"]["draft_id"]), moved)["saved"] is True


@pytest.mark.parametrize("case", ["first", "seen", "behind"])
def test_a_manual_save_for_a_gone_scenario_says_it_was_not_written(
    world: Any,  # noqa: F811
    case: str,
) -> None:
    """입력 비가동을 적던 시나리오가 보관됐다 — 저장도 이어 친 칸도 「그 편집본을 찾지 못했습니다」
    대신 저장하지 않은 까닭을 말한다. 저장이 처음 알아챔 · 곁 요청이 먼저 알아채 쌍이 이미 옮음 ·
    옮긴 공식이 발행하지 않은 새 리비전 탓에 잠긴 때(`behind`)."""
    from capa_simulation.api.available_equipment_view import MANUAL_TABLE

    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    pair = _pair(repository, chosen)
    draft = _typed(app, pair)
    official = _pair(repository, OPERATIONS)
    if case == "behind":
        session = _session(repository)
        moved = _set(session.equipment, "EQ-02", "Qual일정", "2026-09-10")
        repository.save_equipment(_request(session, equipment=moved, publish_official=False))
        assert _pair(repository, OPERATIONS) != official
    repository.archive_equipment_scenario(chosen)
    _forget()
    if case == "seen":
        _gone(app, pair)
        pair = official

    status, answer = _save_manual(app, draft, pair)

    why = (
        "「셋업 실무」는 보관한 설비 시나리오라 「운영 일정」 r1로 열었습니다. 저장하지 않은 입력 "
        "비가동은 버렸습니다."
    )
    assert (status, answer["error"]) == (409, "draft_gone"), answer
    assert answer["message"] == f"저장하지 않았습니다 — {why}"
    path = f"/grid-drafts/{draft['draft_id']}/ops"
    status, late, _ = _call(app, "POST", path, _write(draft, MANUAL_TABLE, 9.0), eq=pair)
    assert (status, late["message"]) == (409, why)


# ---------------------------------------------------------------- 낡은 탭의 넣은 호기
def test_a_stale_tab_names_the_included_unit_that_blocks_the_save(world: Any) -> None:  # noqa: F811
    """빈 일정으로 넣은 호기만 든 탭의 시나리오에 남이 일정을 저장했다 — 고칠 것 줄 · 팝업 · Space
    저장이 모두 그 호기를 말하고, 되돌리면 공통 칸은 저장된다."""
    app, repository = world
    setup, _other = _scenes(repository, blank=True)
    pair = _pair(repository, setup)
    draft_id = str(_open(app, pair)["draft_id"])
    _ops(app, draft_id, pair, INCLUDE, _cell("EQ-01", "담당자", "A 담당"))
    _their_save(repository, setup, "Qual일정", "2026-09-10")

    opened = _open(app, pair)

    said = f"「이 시나리오에 넣기」 로 넣은 호기 1대({LATE})는 저장되지 않습니다"
    assert any(said in line for line in _errors(opened["changes"])), opened["changes"]
    assert opened["marks"]["loadLatest"] is not None
    refused = _save(app, draft_id, pair)
    assert refused["saved"] is False and "오류 1개를 고쳐야" in refused["message"], refused
    popup = _ok(app, "GET", "/equipment-scenarios/popup?screen=available_equipment_status", eq=pair)
    assert said in popup["save"]["refusal"], popup["save"]
    for path in SAVES[:2]:
        assert said in _ok_or_refused(app, path, pair)
    _ops(app, draft_id, pair, {"op": "revert", "id": f"s:{LATE}"})
    assert _held().included == frozenset()
    assert _save(app, draft_id, pair)["saved"] is True
    assert _session(repository, setup).unscheduled_units == {LATE}


# ---------------------------------------------------------------- 등급 밖 안내
def test_the_unscheduled_note_names_the_button_only_to_those_who_have_it(world: Any) -> None:  # noqa: F811
    from capa_simulation.api.available_equipment_view import unscheduled_note
    from capa_simulation.auth import grades

    _app, repository = world
    setup, _other = _scenes(repository)
    session = _equipment_session(repository, setup)

    mine = unscheduled_note(session)
    grades.install_caller_source(lambda: grades.Caller(grades.EDITOR))
    try:
        theirs = unscheduled_note(session)
    finally:
        grades.install_caller_source(None)

    assert "넣기" in mine["short"] and "넣기" in mine["full"]
    assert theirs["short"] == "이 설비 시나리오에 일정이 없는 호기 1대 — 도면 · 계산에서 빠짐"
    assert "넣" not in theirs["full"] and "1대" in theirs["full"], theirs["full"]


def _equipment_session(repository: Any, scenario: str) -> Any:
    from capa_simulation import settings
    from capa_simulation.api.equipment_scenarios import open_session, parse_pair

    return open_session(
        str(settings.EQUIPMENT_DUCKDB_PATH), parse_pair(_pair(repository, scenario))
    )
