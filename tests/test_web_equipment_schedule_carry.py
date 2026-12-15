# Purpose: 새 서버가 남의 저장 뒤 고치던 설비 일정을 새 저장본 위에 남기는지 지킨다.

"""남이 먼저 저장해도 고치던 일정 지키기(설비 시나리오 2단계 — 새 화면만).

남이 공통 칸만 저장했거나 다른 시나리오의 「함께 넣기」 만 들어왔으면 저장 안 한 일정 편집(일곱 칸 ·
비가동)을 새 저장본 위에 다시 얹고 사건 알림 EQ-05 가 그 수를 말한다. 같은 시나리오에 남이 일정을
저장했으면 지금처럼 버린다. 남의 저장은 저장소를 직접 부른다(다른 세션 — `test_web_equipment_scenes`
와 같은 합성 설비 DB).
"""

from __future__ import annotations

from typing import Any

import pytest
from test_equipment_scenario_repository import (
    OPERATIONS,
    _request,
    _scenario,
    _session,
    _set,
    _with_downtime,
    _with_unit,
)
from test_web_equipment_scenes import (
    TAB,
    _call,
    _cell,
    _clone,
    _forget,
    _open,
    _ops,
    _pair,
    _their_save,
    world,  # noqa: F401 — 픽스처를 이 모듈에 들인다
)

from capa_simulation.api import pair_move, space_draft
from capa_simulation.api.equipment_drafts import REOPENED_ANSWER
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_grid import cell_text


def _held() -> space_draft.SpaceDraft:
    """시험 탭의 설비 편집본."""
    (key,) = [key for key in space_draft.STORE._by_key if key[1] == TAB]
    held = space_draft.STORE.peek(key)
    assert held is not None
    return held


def _value(unit: str, column: str) -> Any:
    return _held().frames[1].set_index("설비명").loc[unit, column]


def _day(unit: str, column: str) -> str:
    return cell_text(_value(unit, column))


def _stored(repository: DuckDBEquipmentRepository, scenario: str, unit: str, column: str) -> str:
    """저장소 최신 저장본의 한 칸."""
    _forget()
    saved = _session(repository, scenario).equipment.set_index("설비명")
    return cell_text(saved.loc[unit, column])


def _unsaved(app: Any, eq: str | None) -> dict[str, Any]:
    status, answer, _ = _call(app, "GET", "/equipment-scenarios/unsaved", eq=eq)
    assert status == 200, answer
    return dict(answer["data"])


def _save(app: Any, draft_id: str, eq: str | None) -> dict[str, Any]:
    status, answer, _ = _call(
        app, "POST", f"/equipment/drafts/{draft_id}/save", {"note": ""}, eq=eq
    )
    assert status == 200, answer
    return dict(answer["data"])


def _put_downtime(app: Any, draft_id: str, eq: str | None, change: Any) -> None:
    """비가동 일정 줄을 `change`(지금 줄들 → 새 줄들)로 바꿔 「편집본에 적용」."""
    status, table, _ = _call(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime", eq=eq)
    assert status == 200, table
    payload = table["data"]["table"]
    rows: list[dict[str, Any]] = [
        {"at": index, "cells": list(row)} for index, row in enumerate(payload["rows"])
    ]
    status, done, _ = _call(
        app,
        "PUT",
        f"/equipment/drafts/{draft_id}/tables/downtime",
        {"rows": change(rows), "version": payload["version"]},
        eq=eq,
    )
    assert status == 200 and done["data"]["changed"] is True, done


def _edit_downtime(app: Any, draft_id: str, eq: str | None, reason: str) -> None:
    """비가동 일정 첫 줄의 상세사유를 바꿔 「편집본에 적용」."""

    def change(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        rows[0]["cells"][4] = reason
        return rows

    _put_downtime(app, draft_id, eq, change)


def _added(*lines: list[str]) -> Any:
    """비가동 일정 끝에 줄을 더하는 `_put_downtime` 의 `change`."""
    return lambda rows: [*rows, *({"at": None, "cells": line} for line in lines)]


def _their_master(repository: DuckDBEquipmentRepository, scenario: str, change: Any) -> None:
    """다른 세션이 그 시나리오에서 설비 마스터(와 그 호기의 비가동)를 바꿔 저장한다 — `change` 는
    (설비 마스터, 비가동) → 저장 요청에 실을 값."""
    theirs = _session(repository, scenario)
    repository.save_equipment(
        _request(theirs, scenario, **change(theirs.equipment, theirs.downtime))
    )
    _forget()


# ---------------------------------------------------------------- 남의 공통 저장
@pytest.mark.parametrize("scenario", ["assumption", "official"])
def test_schedule_edits_stay_on_top_of_their_common_save(world: Any, scenario: str) -> None:  # noqa: F811
    """가정 · 공식 어느 쪽이든 — 남이 담당자만 저장했으면 고치던 일정 칸 둘과 비가동 한 줄이 새
    저장본 위에 남고(화면의 「저장 전 변경」 이 그대로), 알림은 그 수를 말하는 한 줄이다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무") if scenario == "assumption" else OPERATIONS
    pair = _pair(repository, chosen) if scenario == "assumption" else None
    draft_id = str(_open(app, pair)["draft_id"])
    _edit_downtime(app, draft_id, pair, "당겨 봄")
    _ops(
        app,
        draft_id,
        pair,
        _cell("EQ-01", "Qual일정", "2026-09-01"),
        _cell("EQ-02", "시나리오 메모", "당겨 봄"),
    )
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    assert _unsaved(app, pair)["unsaved"] is True  # 다시 열기 전에도 잃을 편집으로 센다

    again = _open(app, pair)
    assert again["draft_id"] != draft_id
    assert again["noticeShort"] == (
        "다른 사용자가 공통 대장 r2를 저장해 편집본을 새로 세웠습니다 — 일정 편집 3건은 다시 "
        "얹었습니다"
    )
    assert again["notice"] == (
        "다른 사용자가 공통 대장 r2를 저장해 최신 저장본으로 편집본을 새로 세웠습니다. 저장하지 "
        "않은 일정 편집 3건은 그 위에 다시 얹었습니다. 확인한 뒤 저장하세요."
    )
    assert again["summary"]["cells"] == 2, again["summary"]
    assert again["changes"]["others"].startswith("비가동 일정 1행 바뀜"), again["changes"]
    assert again["marks"]["stale"] is None
    assert _day("EQ-01", "Qual일정") == "2026-09-01"
    assert _value("EQ-02", "담당자") == "B 담당"
    assert _unsaved(app, pair)["unsaved"] is True

    saved = _save(app, str(again["draft_id"]), pair)
    assert saved["saved"] is True, saved
    assert _stored(repository, chosen, "EQ-01", "Qual일정") == "2026-09-01"
    assert _stored(repository, chosen, "EQ-02", "담당자") == "B 담당"
    assert _session(repository, chosen).downtime["상세사유"].tolist() == ["당겨 봄"]


def test_common_edits_are_dropped_and_the_notice_says_both(world: Any) -> None:  # noqa: F811
    """공통 칸 편집은 지금처럼 버린다 — 짧은 글이 「일정 밖 편집을 버렸습니다」 와 다시 얹은 수를
    함께 말하고 전문이 버린 이름 바꿈 수까지 적는다."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _ops(
        app,
        draft_id,
        None,
        _cell("EQ-01", "담당자", "A 담당"),
        _cell("EQ-01", "설비명", "EQ-새이름"),
        _cell("EQ-01", "Qual일정", "2026-09-01"),
    )
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    again = _open(app, None)
    assert again["noticeShort"] == (
        "다른 사용자가 공통 대장 r2를 저장해 일정 밖 편집을 버렸습니다 — 일정 편집 1건은 다시 "
        "얹었습니다"
    )
    assert "이름 바꿈 1건" in again["notice"] and again["notice"].count("버렸습니다") == 1
    assert again["summary"]["total"] == 1, again["summary"]
    assert _day("EQ-01", "Qual일정") == "2026-09-01"
    assert _value("EQ-01", "담당자") == "담당A"


@pytest.mark.parametrize("edited", [False, True])
def test_downtime_rows_without_a_known_unit_are_not_lost(world: Any, edited: bool) -> None:  # noqa: F811
    """설비명을 아직 적지 않은 비가동 줄 · 대장에 없는 설비명 줄도 남의 공통 저장 뒤 친 그대로
    남는다 — 고친 것이 그 줄뿐이어도 알림의 수와 화면의 바뀐 행 수가 같다."""
    app, repository = world
    pair = _pair(repository, _clone(repository, "셋업 실무"))
    draft_id = str(_open(app, pair)["draft_id"])
    lines = [["", "개조", "2026-09-01", "", "이름 전", ""], ["EQ-99", "개조", "", "", "", ""]]
    _put_downtime(app, draft_id, pair, _added(*lines))
    if edited:
        _ops(app, draft_id, pair, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    again = _open(app, pair)
    assert f"일정 편집 {2 + edited}건은 다시 얹었습니다" in again["noticeShort"]
    assert "버렸" not in again["notice"]
    assert again["changes"]["others"].startswith("비가동 일정 2행 바뀜"), again["changes"]
    events = _held().frames[2].iloc[1:]
    assert [cell_text(value) for value in events["설비명"]] == ["", "EQ-99"]
    assert [cell_text(value) for value in events["상세사유"]] == ["이름 전", ""]


def test_an_edit_follows_a_unit_someone_else_renamed(world: Any) -> None:  # noqa: F811
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _ops(app, draft_id, None, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _edit_downtime(app, draft_id, None, "당겨 봄")
    _their_master(
        repository,
        OPERATIONS,
        lambda master, downtime: {
            "equipment": _set(master, "EQ-01", "설비명", "EQ-91"),
            "downtime": downtime.assign(설비명="EQ-91"),
            "renames": {"EQ-91": "EQ-01"},
        },
    )
    again = _open(app, None)
    assert "일정 편집 2건은 다시 얹었습니다" in again["noticeShort"], again["noticeShort"]
    assert _day("EQ-91", "Qual일정") == "2026-09-01"
    events = _held().frames[2]
    assert (events["설비명"].tolist(), events["상세사유"].tolist()) == (["EQ-91"], ["당겨 봄"])


def test_a_deletion_in_the_same_scenario_is_their_schedule_save(world: Any) -> None:  # noqa: F811
    """같은 시나리오에서 호기를 지운 저장은 그 시나리오의 일정도 새 리비전으로 쓴다 — 남이 일정을
    저장한 것이라 지금처럼 모두 버린다. 쌍을 싣지 않은 탭(새 세션 기본값)도 막히지 않고 다시
    연다(공통과 공식 일정이 함께 바뀌어 수명 문지기가 옛 쌍을 얹어 읽는 길)."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    path = f"/equipment/drafts/{draft_id}/load"
    assert _call(app, "POST", path, {"kind": "all"})[0] == 200
    _ops(
        app,
        draft_id,
        None,
        _cell("EQ-01", "Qual일정", "2026-09-01"),
        _cell("EQ-02", "Qual일정", "2026-09-02"),
        _cell("EQ-02", "시나리오 메모", "당겨 봄"),
    )
    _their_master(
        repository,
        OPERATIONS,
        lambda master, downtime: {"equipment": master.loc[master["설비명"].ne("EQ-02")]},
    )
    again = _open(app, None)
    assert again["summary"]["pending"] == 0, again["summary"]
    assert "버리고" in again["notice"]
    # 불러온 목록은 남은 호기만 잇는다.
    assert [row["id"] for row in again["grid"]["rows"]] == ["s:EQ-01"]


def test_a_deletion_from_another_scenario_drops_only_that_units_edits(world: Any) -> None:  # noqa: F811
    """공식에서 호기를 지웠다(공통 대장에서 빠짐) — 가정 시나리오를 고치던 탭은 남은 호기의 일정을
    지키고, 지운 호기의 몫은 몇 건인지 이름과 함께 말한다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    pair = _pair(repository, chosen)
    draft_id = str(_open(app, pair)["draft_id"])
    _ops(
        app,
        draft_id,
        pair,
        _cell("EQ-01", "Qual일정", "2026-09-01"),
        _cell("EQ-02", "Qual일정", "2026-09-02"),
        _cell("EQ-02", "시나리오 메모", "당겨 봄"),
    )
    _their_master(
        repository,
        OPERATIONS,
        lambda master, downtime: {"equipment": master.loc[master["설비명"].ne("EQ-02")]},
    )
    again = _open(app, pair)
    assert again["noticeShort"] == (
        "다른 사용자가 공통 대장 r2를 저장해 일정 편집 1건은 다시 얹고 지운 호기의 2건은 버렸습니다"
    )
    assert "빠진 호기 1대(EQ-02)의 편집(일정 편집 2건)은 버렸습니다" in again["notice"]
    assert again["summary"]["total"] == 1 and _day("EQ-01", "Qual일정") == "2026-09-01"


def test_the_first_save_press_after_their_save_is_refused_then_saves_the_carried_edits(
    world: Any,  # noqa: F811
) -> None:
    """남의 저장을 처음 알아챈 누름이 「리비전 저장」 이면 쓰지 않는다 — 다시 얹은 편집을 본 뒤 한
    번 더 누르면 저장된다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    pair = _pair(repository, chosen)
    draft_id = str(_open(app, pair)["draft_id"])
    _ops(app, draft_id, pair, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    before = _scenario(repository, chosen).latest_revision_no

    first = _save(app, draft_id, pair)
    assert first["saved"] is False, first
    assert first["message"] == (
        "저장하지 않았습니다: 다른 사용자가 먼저 저장해 일정 편집 1건을 다시 얹었습니다 — 확인 뒤 "
        "저장하세요"
    )
    assert first["draft"]["summary"]["total"] == 1 and first["draft"]["notice"]
    assert _scenario(repository, chosen).latest_revision_no == before
    second = _save(app, str(first["draft"]["draft_id"]), pair)
    assert second["saved"] is True, second
    assert _stored(repository, chosen, "EQ-01", "Qual일정") == "2026-09-01"


# ---------------------------------------------------------------- 지금처럼 버리는 때
def test_their_schedule_save_in_the_same_scenario_still_drops_everything(world: Any) -> None:  # noqa: F811
    """같은 시나리오에 남이 일정을 저장했으면(공통 저장이 함께 왔어도) 지금처럼 버리고 지금
    글이다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    pair = _pair(repository, chosen)
    draft_id = str(_open(app, pair)["draft_id"])
    _ops(app, draft_id, pair, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_save(repository, chosen, "Qual일정", "2026-09-10")
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    assert _unsaved(app, pair)["unsaved"] is False
    again = _open(app, pair)
    assert again["summary"]["pending"] == 0, again["summary"]
    assert again["noticeShort"] == "다른 사용자가 공통 대장 r2를 저장해 내 설비 편집을 버렸습니다"
    assert "버리고 최신 저장본으로 다시 열었습니다" in again["notice"]


def test_their_manual_downtime_save_leaves_the_draft_alone(world: Any) -> None:  # noqa: F811
    """남이 입력 비가동만 저장한 새 리비전은 편집본을 다시 세우지도 잠그지도 않는다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    pair = _pair(repository, chosen)
    draft_id = str(_open(app, pair)["draft_id"])
    _ops(app, draft_id, pair, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_manual(repository, chosen, 1.5)
    after = _ops(app, draft_id, pair, _cell("EQ-02", "Qual일정", "2026-09-02"))
    assert REOPENED_ANSWER not in after and after["summary"]["total"] == 2, after
    assert after["marks"]["stale"] is None
    # 그 뒤 남의 공통 저장이 와도 일정은 남는다 — 그 사이가 입력 비가동뿐이다.
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    again = _open(app, pair)
    assert again["summary"]["total"] == 2, again["summary"]
    assert _save(app, str(again["draft_id"]), pair)["saved"] is True


# ---------------------------------------------------------------- 그 누름
def test_the_cell_typed_right_after_their_save_is_kept_too(world: Any) -> None:  # noqa: F811
    """남의 저장을 처음 알아챈 누름이 일정 칸 고침이면 그 칸도 다시 연 편집본 위에 선다 — 공통 칸
    고침이면 지금처럼 얹지 않는다."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _ops(app, draft_id, None, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    answer = _ops(app, draft_id, None, _cell("EQ-02", "Qual일정", "2026-09-02"))
    assert set(answer) == {REOPENED_ANSWER}, sorted(answer)
    reopened = answer[REOPENED_ANSWER]
    assert "일정 편집 1건은 다시 얹었습니다" in reopened["noticeShort"]
    assert reopened["result"]["text"].startswith("방금 고친 칸도 얹었습니다"), reopened["result"]
    assert reopened["summary"]["total"] == 2, reopened["summary"]
    assert _day("EQ-02", "Qual일정") == "2026-09-02"

    _their_save(repository, OPERATIONS, "담당자", "D 담당")
    shift = {"op": "shift", "ids": ["s:EQ-01"], "days": 7}
    shifted = _ops(app, str(reopened["draft_id"]), None, shift)[REOPENED_ANSWER]
    assert shifted["result"]["text"].startswith("날짜 밀기 — 2칸 바뀜"), shifted["result"]
    assert _day("EQ-01", "Qual일정") == "2026-09-08"
    reopened = shifted

    _their_save(repository, OPERATIONS, "담당자", "C 담당")
    late = _ops(app, str(reopened["draft_id"]), None, _cell("EQ-02", "메모1", "공통 메모"))
    assert late[REOPENED_ANSWER]["summary"]["total"] == 3
    assert _day("EQ-02", "메모1") == ""


def test_discarding_everything_right_after_their_save_leaves_nothing(world: Any) -> None:  # noqa: F811
    """「모두 버리기」 가 남의 저장을 처음 알아챈 누름이면 다시 얹은 일정도 남기지 않는다."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _ops(app, draft_id, None, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    status, answer, _ = _call(app, "POST", f"/equipment/drafts/{draft_id}/discard", {})
    assert status == 200, answer
    reopened = answer["data"][REOPENED_ANSWER]
    assert reopened["summary"]["pending"] == 0 and not reopened["notice"], reopened["summary"]
    assert reopened["result"]["text"].endswith("다시 열었습니다"), reopened["result"]
    assert _unsaved(app, None)["unsaved"] is False


# ---------------------------------------------------------------- 남의 「함께 넣기」
def _their_unit(repository: DuckDBEquipmentRepository, scenario: str, name: str) -> None:
    """다른 세션이 `scenario` 에 새 호기를 넣어 저장한다 — 다른 시나리오에 함께 들어간다(공통 대장 ·
    그 시나리오 일정이 새 리비전)."""
    _their_master(
        repository,
        scenario,
        lambda master, downtime: {"equipment": _with_unit(master, name, 50.0)},
    )


def _their_downtime(repository: DuckDBEquipmentRepository, scenario: str, start: str) -> None:
    """다른 세션이 `scenario` 에 새 비가동을 넣어 저장한다 — 공통 대장은 그대로다."""
    _their_master(
        repository,
        scenario,
        lambda master, downtime: {"downtime": _with_downtime(downtime, "EQ-02", "개조", start)},
    )


def test_a_unit_spread_from_another_scenario_moves_the_pair_and_keeps_the_edits(
    world: Any,  # noqa: F811
) -> None:
    """공식에 새 호기가 들어와 가정 시나리오에도 함께 들어갔다 — 탭의 쌍이 그 새 리비전으로
    앞당겨지고 고치던 일정이 그 위에 남는다. 「일정 잠김」 이 서지 않고 그대로 저장된다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    draft_id = str(_open(app, old)["draft_id"])
    _ops(app, draft_id, old, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_unit(repository, OPERATIONS, "EQ-03")
    new = _pair(repository, chosen)
    assert new != old and _unsaved(app, old)["unsaved"] is True

    status, answer, headers = _call(
        app,
        "POST",
        f"/equipment/drafts/{draft_id}/ops",
        {"ops": [_cell("EQ-02", "Qual일정", "2026-09-02")]},
        eq=old,
    )
    assert status == 200, answer
    assert headers["x-capa-eq-moved"] == new and "x-capa-eq-moved-note" not in headers
    reopened = answer["data"][REOPENED_ANSWER]
    assert reopened["noticeShort"] == (
        "다른 사용자가 공통 대장 r2를 저장해 편집본을 새로 세웠습니다 — 일정 편집 1건은 다시 "
        "얹었습니다"
    )
    assert reopened["marks"]["stale"] is None and reopened["summary"]["total"] == 2
    assert reopened["result"]["text"].startswith("방금 고친 칸도 얹었습니다"), reopened["result"]
    assert _held().frames[1]["설비명"].tolist() == ["EQ-01", "EQ-02", "EQ-03"]

    saved = _save(app, str(reopened["draft_id"]), new)
    assert saved["saved"] is True, saved
    assert _stored(repository, chosen, "EQ-01", "Qual일정") == "2026-09-01"
    assert _stored(repository, chosen, "EQ-02", "Qual일정") == "2026-09-02"
    assert _session(repository, chosen).unscheduled_units == frozenset()  # 새 호기의 일정도 남음


def test_downtime_spread_from_another_scenario_keeps_every_edit(world: Any) -> None:  # noqa: F811
    """새 비가동만 함께 들어왔으면 공통 대장이 그대로다 — 공통 칸 편집도 버리지 않고, 남의 새 비가동
    아래 내 편집이 모두 남아 저장된다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    draft_id = str(_open(app, old)["draft_id"])
    _edit_downtime(app, draft_id, old, "당겨 봄")
    _ops(
        app,
        draft_id,
        old,
        _cell("EQ-01", "Qual일정", "2026-09-01"),
        _cell("EQ-01", "담당자", "A 담당"),
    )
    _their_downtime(repository, OPERATIONS, "2026-10-01")
    new = _pair(repository, chosen)

    again = _open(app, old)
    assert again["noticeShort"] == (
        "다른 시나리오의 「함께 넣기」 r2가 들어와 편집본을 새로 세웠습니다 — 일정 편집 2건은 다시 "
        "얹었습니다"
    )
    assert "그대로 남았습니다" in again["notice"] and "버렸습니다" not in again["notice"]
    assert again["summary"]["cells"] == 2 and again["marks"]["stale"] is None
    assert _value("EQ-01", "담당자") == "A 담당"
    assert _held().frames[2]["비가동유형"].tolist() == ["고장", "개조"]

    saved = _save(app, str(again["draft_id"]), new)
    assert saved["saved"] is True, saved
    assert _stored(repository, chosen, "EQ-01", "담당자") == "A 담당"
    stored = _session(repository, chosen).downtime
    assert stored["상세사유"].fillna("").tolist() == ["당겨 봄", ""]


@pytest.mark.parametrize("kind", ["downtime", "unit", "dropped"])
def test_my_downtime_standing_over_theirs_is_told(world: Any, kind: str) -> None:  # noqa: F811
    """함께 들어온 비가동과 내가 넣은 비가동의 (호기 · 유형 · 시작일)이 같으면 내 값으로 한 줄이
    선다 — 저장하면 이 시나리오에서 남의 종료일 · 사유가 사라지므로 알림이 그 수를 말한다(새
    비가동만 들어왔든 새 호기와 함께든). 공통 칸 편집도 함께 버렸으면 짧은 글은 잃은 것을 먼저
    말하고 전문이 둘 다 말한다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    draft_id = str(_open(app, old)["draft_id"])
    mine = ["EQ-02", "개조", "2026-10-01", "2026-10-05", "내 것", ""]
    _put_downtime(app, draft_id, old, _added(mine))
    if kind == "dropped":
        _ops(app, draft_id, old, _cell("EQ-01", "담당자", "A 담당"))

    def change(master: Any, downtime: Any) -> dict[str, Any]:
        events = _with_downtime(downtime, "EQ-02", "개조", "2026-10-01", end="2026-12-31")
        return {
            "downtime": events,
            "equipment": master if kind == "downtime" else _with_unit(master, "EQ-03", 50.0),
        }

    _their_master(repository, OPERATIONS, change)
    again = _open(app, old)
    cause = (
        "다른 시나리오의 「함께 넣기」 r2가 들어와"
        if kind == "downtime"
        else "다른 사용자가 공통 대장 r2를 저장해"
    )
    if kind == "dropped":
        assert again["noticeShort"] == (
            f"{cause} 일정 밖 편집을 버렸습니다 — 일정 편집 1건은 다시 얹었습니다"
        )
        assert "그 밖의 저장하지 않은 설비 편집" in again["notice"]
    else:
        assert again["noticeShort"] == (
            f"{cause} 일정 편집 1건을 다시 얹었습니다 — 같은 비가동 1건은 내 값"
        )
    assert (
        "그 사이 들어온 비가동 1건은 호기 · 유형 · 시작일이 같아 내 값으로 남겼습니다"
        in again["notice"]
    )
    events = _held().frames[2]
    assert events["상세사유"].fillna("").tolist() == ["부품 교체", "내 것"]
    assert cell_text(events["종료일"].iloc[1]) == "2026-10-05"


@pytest.mark.parametrize("kind", ["common", "dropped", "spread"])
def test_the_emptied_undo_is_told_where_edits_stay(world: Any, kind: str) -> None:  # noqa: F811
    """다시 연 표는 「한 단계 되돌리기」 를 이어받지 않는다 — 편집이 남았으면(남의 공통 저장이든
    함께 들어온 비가동이든, 함께 버린 것이 있든) 그것을 한 번 말한다. 칸마다 되돌리기는 된다."""
    app, repository = world
    old = _pair(repository, _clone(repository, "셋업 실무"))
    draft_id = str(_open(app, old)["draft_id"])
    ops = [_cell("EQ-01", "Qual일정", "2026-09-01")]
    if kind == "dropped":
        ops.append(_cell("EQ-01", "담당자", "A 담당"))
    _ops(app, draft_id, old, *ops)
    if kind == "spread":
        _their_downtime(repository, OPERATIONS, "2026-10-01")
    else:
        _their_save(repository, OPERATIONS, "담당자", "B 담당")
    status, answer, headers = _call(app, "POST", "/equipment/drafts", {}, eq=old)
    assert status == 200, answer
    again, pair = answer["data"], headers.get("x-capa-eq-moved", old)
    assert again["notice"] and again["summary"]["undo"] == 0
    assert again["result"] == {
        "kind": "info",
        "text": "표를 다시 열며 「한 단계 되돌리기」 를 비웠습니다",
    }
    assert _open(app, pair)["result"] is None  # 한 번만
    revert = {"op": "revert", "id": "s:EQ-01", "col": "Qual일정"}
    assert _ops(app, str(again["draft_id"]), pair, revert)["summary"]["total"] == 0


def test_no_undo_is_told_when_nothing_was_left_to_undo(world: Any) -> None:  # noqa: F811
    """남긴 편집이 없으면(모두 버림) 되돌리기를 말하지 않는다 — 버렸다는 알림이 이미 있다."""
    app, repository = world
    pair = _pair(repository, _clone(repository, "셋업 실무"))
    _ops(app, str(_open(app, pair)["draft_id"]), pair, _cell("EQ-01", "담당자", "A 담당"))
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    again = _open(app, pair)
    assert again["noticeShort"].endswith("내 설비 편집을 버렸습니다") and again["result"] is None


def test_the_default_tab_follows_the_new_official_with_its_edits(world: Any) -> None:  # noqa: F811
    """쌍을 고르지 않은 탭(공식을 보는 새 세션 기본값) — 다른 시나리오가 공식에 함께 넣어 새 공식이
    발행되면 새 공식 위에 고치던 일정이 남는다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    draft_id = str(_open(app, None)["draft_id"])
    _ops(app, draft_id, None, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_unit(repository, chosen, "EQ-03")
    status, answer, headers = _call(app, "POST", "/equipment/drafts", {})
    assert status == 200 and "x-capa-eq-moved" not in headers, answer
    again = answer["data"]
    assert "일정 편집 1건은 다시 얹었습니다" in again["noticeShort"], again["noticeShort"]
    assert again["marks"]["stale"] is None and again["summary"]["total"] == 1
    assert _save(app, str(again["draft_id"]), None)["saved"] is True
    assert _stored(repository, OPERATIONS, "EQ-01", "Qual일정") == "2026-09-01"


def test_the_default_tab_stays_on_its_scenario_when_another_becomes_official(world: Any) -> None:  # noqa: F811
    """쌍을 고르지 않은 탭이 일정을 고치는 동안 다른 시나리오가 새 비가동을 함께 넣고 공식이 됐다 —
    편집이 선 옛 공식에 남되 함께 들어온 최신 위에서 이어지고, 응답 머리가 그 최신 쌍을 알린다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    opened = _open(app, None)
    _ops(app, str(opened["draft_id"]), None, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_downtime(repository, chosen, "2026-10-01")
    release = repository.latest_equipment_release()
    assert release is not None
    repository.publish_equipment_release(
        _pair(repository, chosen).split(":")[1],
        released_by="홍길동",
        note=None,
        expected_latest_release_no=release.release_no,
    )
    _forget()
    status, answer, headers = _call(app, "POST", "/equipment/drafts", {})
    assert status == 200, answer
    again = answer["data"]
    assert headers["x-capa-eq-moved"] == _pair(repository, OPERATIONS)
    assert again["summary"]["total"] == 1 and again["marks"]["stale"] is None
    assert _held().scenario_id == OPERATIONS
    assert _save(app, str(again["draft_id"]), headers["x-capa-eq-moved"])["saved"] is True
    assert _stored(repository, OPERATIONS, "EQ-01", "Qual일정") == "2026-09-01"


def test_a_late_request_with_the_old_pair_reads_the_moved_pair(world: Any) -> None:  # noqa: F811
    """앞당긴 뒤 옛 쌍을 실은 늦은 요청도 같은 옮김으로 읽는다 — 409 로 막지 않고 편집도
    그대로다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    draft_id = str(_open(app, old)["draft_id"])
    _ops(app, draft_id, old, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_unit(repository, OPERATIONS, "EQ-03")
    new = _pair(repository, chosen)
    # 편집본을 열지 않는 읽기가 먼저 알아채도 다음 열기가 그 편집을 얹는다.
    status, view, headers = _call(app, "GET", "/views/available-equipment", eq=old)
    assert status == 200 and headers["x-capa-eq-moved"] == new, view
    codes = [
        note.get("code")
        for note in view["data"]["blocks"]["available_equipment_status/alerts"]["items"]
        if note.get("active")
    ]
    assert "EQ-19" not in codes, codes
    opened = _open(app, new)
    assert opened["summary"]["total"] == 1 and opened["notice"]
    status, _view, headers = _call(app, "GET", "/views/available-equipment", eq=old)
    assert status == 200 and headers["x-capa-eq-moved"] == new
    late = _open(app, old)
    assert late["draft_id"] == opened["draft_id"] and not late["notice"]
    assert late["summary"]["total"] == 1


def test_a_revision_picked_again_is_not_moved_by_the_old_record(world: Any) -> None:  # noqa: F811
    """앞당긴 뒤 사람이 옛 리비전을 다시 고르면(편집을 버리고 불러오기) 그 리비전을 그대로
    읽는다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    _ops(app, str(_open(app, old)["draft_id"]), old, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_unit(repository, OPERATIONS, "EQ-03")
    new = _pair(repository, chosen)
    assert _open(app, old)["summary"]["total"] == 1
    scenario, revision = old.split(":")
    _call(app, "POST", "/equipment-scenarios/edits/discard", {}, eq=new)
    status, done, _ = _call(
        app,
        "GET",
        f"/equipment-scenarios/activation?scenario={scenario}&revision={revision}",
        eq=new,
    )
    assert status == 200, done
    status, opened, headers = _call(app, "POST", "/equipment/drafts", {}, eq=old)
    assert status == 200 and "x-capa-eq-moved" not in headers
    assert opened["data"]["marks"]["stale"]["text"] == "일정 잠김"


def test_only_picking_the_old_pair_again_clears_the_carried_move() -> None:
    """편집을 들고 앞당긴 기록은 옛 쌍이 다시 합쳐졌다는 것만으로 걷히지 않는다(옛 쌍은 늘
    합쳐진다) — 늦은 요청이 옛 리비전으로 읽히지 않게. 사람이 그 쌍을 다시 골랐을 때만 걷는다."""
    old, new = ("operations", "r-old"), ("operations", "r-new")
    pair_move.clear()
    pair_move._MOVES[pair_move._who()] = pair_move.Move(old, new, {})
    try:
        pair_move.settled(old)
        assert pair_move.effective(old) == new
        pair_move.settled(old, picked=True)
        assert pair_move.effective(old) == old
    finally:
        pair_move.clear()


def test_a_tab_without_schedule_edits_stays_on_its_revision(world: Any) -> None:  # noqa: F811
    """고치던 일정이 없는 탭은 지금처럼 고정한 리비전에 남는다(「일정 잠김」 · 최신을 불러오는
    길)."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    _open(app, old)
    _their_downtime(repository, OPERATIONS, "2026-10-01")
    status, opened, headers = _call(app, "POST", "/equipment/drafts", {}, eq=old)
    assert status == 200 and "x-capa-eq-moved" not in headers
    assert opened["data"]["marks"]["stale"]["text"] == "일정 잠김"


def _their_manual(repository: DuckDBEquipmentRepository, scenario: str, value: float) -> None:
    """다른 세션이 그 시나리오의 입력 비가동만 저장한다."""
    seen = _scenario(repository, scenario)
    saved = repository.save_schedule_manual_downtime(
        scenario,
        {("Process-A", 202609): value},
        processes=["Process-A"],
        months=[202609],
        expected_hash=seen.latest_manual_hash,
        expected_official=False,
    )
    assert saved is not None and saved.schedule.origin == "manual"
    _forget()


@pytest.mark.parametrize("typing", [False, True])
def test_a_tab_typing_manual_downtime_is_not_moved_over_their_manual_save(
    world: Any,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    typing: bool,
) -> None:
    """함께 넣기 뒤에 남이 입력 비가동도 저장했다 — 일정만 고치던 탭은 앞당기고, 입력 비가동을 적던
    탭은 옮기지 않는다(옮기면 적던 칸이 버려진다). 어느 쪽도 일정 편집을 버리지 않는다."""
    from capa_simulation.api import equipment_scenarios

    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    _ops(app, str(_open(app, old)["draft_id"]), old, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_downtime(repository, OPERATIONS, "2026-10-01")
    _their_manual(repository, chosen, 1.5)
    monkeypatch.setattr(equipment_scenarios, "manual_edits", lambda user, tab: typing)
    status, opened, headers = _call(app, "POST", "/equipment/drafts", {}, eq=old)
    assert status == 200 and ("x-capa-eq-moved" in headers) is not typing, opened
    assert opened["data"]["summary"]["total"] == 1, opened["data"]["summary"]


def test_a_spread_followed_by_their_schedule_save_drops_like_now(world: Any) -> None:  # noqa: F811
    """함께 넣기 뒤에 남이 이 시나리오의 일정까지 저장했으면 앞당기지 않는다 — 지금처럼 버린다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    _ops(app, str(_open(app, old)["draft_id"]), old, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_unit(repository, OPERATIONS, "EQ-03")
    _their_save(repository, chosen, "Qual일정", "2026-09-10")
    status, opened, headers = _call(app, "POST", "/equipment/drafts", {}, eq=old)
    assert status == 200 and "x-capa-eq-moved" not in headers
    assert opened["data"]["summary"]["pending"] == 0
    assert opened["data"]["noticeShort"].endswith("저장해 내 설비 편집을 버렸습니다")


# ---------------------------------------------------------------- 가정 배치와 함께 · 다른 저장 창구
@pytest.mark.parametrize("spread", [False, True])
def test_layout_and_schedule_edits_are_laid_together(world: Any, spread: bool) -> None:  # noqa: F811
    """가정 시나리오에서 자리와 일정을 함께 고치던 탭 — 남의 공통 저장이든 함께 들어온 새 호기든 두
    편집이 모두 남고 알림이 수를 함께 말한다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    _ops(
        app,
        str(_open(app, old)["draft_id"]),
        old,
        _cell("EQ-02", "X좌표", "70"),
        _cell("EQ-01", "Qual일정", "2026-09-01"),
    )
    if spread:
        _their_master(
            repository,
            OPERATIONS,
            lambda master, downtime: {"equipment": _with_unit(master, "EQ-03", 50.0)},
        )
    else:
        _their_save(repository, OPERATIONS, "담당자", "B 담당")
    new = _pair(repository, chosen)
    assert (new != old) is spread
    again = _open(app, old)
    assert "가정 배치 편집 1대(호기 위치) · 일정 편집 1건은 그 위에" in again["notice"]
    assert "버렸습니다" not in again["notice"] and "버렸" not in again["noticeShort"]
    assert again["summary"]["total"] == 2 and _held().role == "overlay"
    assert _save(app, str(again["draft_id"]), new)["saved"] is True
    assert _stored(repository, chosen, "EQ-02", "X좌표") == cell_text(70.0)
    assert _stored(repository, chosen, "EQ-01", "Qual일정") == "2026-09-01"
    assert _stored(repository, OPERATIONS, "EQ-02", "X좌표") == cell_text(30.0)


@pytest.mark.parametrize(
    "path", ["/space/draft/save", "/equipment-scenarios/save", "/equipment/drafts/{id}/save"]
)
def test_every_save_window_refuses_once_after_a_spread_then_saves_the_carried_edits(
    world: Any,  # noqa: F811
    path: str,
) -> None:
    """설비 마스터 「리비전 저장」 · Space 「배치 저장」 · 사이드바 팝업 「저장」 모두 함께 넣기를
    처음 알아챈 누름은 쓰지 않고, 다음 누름이 옮긴 쌍에 저장한다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    draft_id = str(_open(app, old)["draft_id"])
    _ops(app, draft_id, old, _cell("EQ-01", "Qual일정", "2026-09-01"))
    template, path = path, path.format(id=draft_id)
    _their_unit(repository, OPERATIONS, "EQ-03")
    new = _pair(repository, chosen)
    status, first, headers = _call(app, "POST", path, {"note": ""}, eq=old)
    assert headers["x-capa-eq-moved"] == new, first
    assert status == 200, first
    refused = first["data"].get("refused") or first["data"]
    assert first["data"].get("saved") is not True
    assert refused["message"].startswith(("저장하지 못했습니다: ", "저장하지 않았습니다: "))
    assert "일정 편집 1건을 다시 얹었습니다" in refused["message"], refused
    assert _pair(repository, chosen) == new
    if "{id}" in template:
        path = template.format(id=first["data"]["draft"]["draft_id"])
    status, second, _ = _call(app, "POST", path, {"note": ""}, eq=new)
    assert status == 200 and second["data"]["saved"] is True, second
    assert _stored(repository, chosen, "EQ-01", "Qual일정") == "2026-09-01"


def test_an_unread_schedule_cell_stays_as_typed(world: Any) -> None:  # noqa: F811
    """못 읽은 일정 칸 글(「9월 초」)도 고치던 일정이다 — 새 표에 친 글 그대로 남아 고칠 수 있다."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _ops(app, draft_id, None, _cell("EQ-01", "Qual일정", "9월 초"))
    assert list(_held().overlay.values()) == ["9월 초"]
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    again = _open(app, None)
    assert "일정 편집 1건은 다시 얹었습니다" in again["noticeShort"], again["noticeShort"]
    assert list(_held().overlay.values()) == ["9월 초"] and again["summary"]["overlay"] == 1


@pytest.mark.parametrize("memo", [False, True])
def test_unread_cells_of_a_removed_unit_are_counted_as_dropped(world: Any, memo: bool) -> None:  # noqa: F811
    """남이 지운 호기에 친 못 읽은 글도 잃은 일정 편집이다 — 고친 것이 그 칸 하나뿐이어도 알린다."""
    app, repository = world
    pair = _pair(repository, _clone(repository, "셋업 실무"))
    draft_id = str(_open(app, pair)["draft_id"])
    ops = [_cell("EQ-02", "Qual일정", "9월 초")]
    if memo:
        ops.append(_cell("EQ-02", "시나리오 메모", "당겨 봄"))
    _ops(app, draft_id, pair, *ops)
    assert _unsaved(app, pair)["unsaved"] is True
    _their_master(
        repository,
        OPERATIONS,
        lambda master, downtime: {"equipment": master.loc[master["설비명"].ne("EQ-02")]},
    )
    again = _open(app, pair)
    count = 1 + memo
    assert again["noticeShort"] == (
        f"다른 사용자가 공통 대장 r2를 저장해 지운 호기의 일정 편집 {count}건을 버렸습니다"
    )
    assert f"빠진 호기 1대(EQ-02)의 편집(일정 편집 {count}건)은 버렸습니다" in again["notice"]
    assert again["summary"]["pending"] == again["summary"]["overlay"] == 0


@pytest.mark.parametrize("spread", [False, True])
def test_an_unread_text_over_an_edited_cell_is_one_edit(world: Any, spread: bool) -> None:  # noqa: F811
    """날짜로 고친 칸에 못 읽는 글을 다시 쳤으면 화면의 고친 칸은 하나다 — 알림 · 저장 거절의 수도
    하나다(남의 공통 저장이든 함께 들어온 비가동이든)."""
    app, repository = world
    pair = _pair(repository, _clone(repository, "셋업 실무"))
    draft_id = str(_open(app, pair)["draft_id"])
    _ops(app, draft_id, pair, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _ops(app, draft_id, pair, _cell("EQ-01", "Qual일정", "9월 초"))
    if spread:
        _their_downtime(repository, OPERATIONS, "2026-10-01")
    else:
        _their_save(repository, OPERATIONS, "담당자", "B 담당")
    first = _save(app, draft_id, pair)
    assert "일정 편집 1건을 다시 얹었습니다" in first["message"], first["message"]
    reopened = first["draft"]
    assert "일정 편집 1건은 다시 얹었습니다" in reopened["noticeShort"], reopened["noticeShort"]
    assert (reopened["summary"]["cells"], reopened["summary"]["overlay"]) == (0, 1)
    assert list(_held().overlay.values()) == ["9월 초"]
    assert _day("EQ-01", "Qual일정") == "2026-09-01"


def test_the_editing_tab_moves_on_its_next_step_not_on_a_status_poll(world: Any) -> None:  # noqa: F811
    """껍데기 상태 · 미저장 표지 같은 곁 요청은 쌍을 앞당기지 않는다 — 치던 중에 표가 다시 서지
    않는다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    _ops(app, str(_open(app, old)["draft_id"]), old, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_unit(repository, OPERATIONS, "EQ-03")
    for path in ("/shell/status", "/shell/changes", "/equipment-scenarios/unsaved"):
        status, answer, headers = _call(app, "GET", path, eq=old)
        assert status == 200 and "x-capa-eq-moved" not in headers, (path, answer)
    assert _open(app, old)["summary"]["total"] == 1


def test_a_reloaded_tab_resumes_on_the_moved_pair(world: Any) -> None:  # noqa: F811
    """쌍을 잃은 새로고침 — 서버가 이어 주는 쌍이 앞당겨져도 편집이 이어지고 머리가 새 쌍을
    알린다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    _ops(app, str(_open(app, old)["draft_id"]), old, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_unit(repository, OPERATIONS, "EQ-03")
    new = _pair(repository, chosen)
    opened = _open(app, None)
    assert opened["summary"]["total"] == 1 and "다시 얹었습니다" in opened["noticeShort"]
    status, shell, _ = _call(app, "GET", "/shell/status")
    assert status == 200, shell
    resumed = shell["data"]["drafts"]["equipment_pair"]
    assert f"{resumed['scenario']}:{resumed['revision']}" == new, resumed
