# Purpose: 설비 시나리오 2단계 기능(보관·넣기·견주기·고치던 일정 지키기)이 만나는 자리를 지킨다.

"""저마다 따로 지은 기능이 한 편집본 · 한 쌍에서 만날 때 새 서버가 잃지 않아야 하는 것.

- **넣기 × 고치던 일정 지키기** — 넣은 호기 목록(`SpaceDraft.included`)과 그때 끼운 공식
  비가동(`copied`)은 표에 없는 편집이다. 남의 저장 뒤 편집본을 다시 세울 때 함께 옮기지 않으면, 빈
  일정으로 넣은 호기가 말없이 빠지고 끼운 비가동이 「사람이 새로 적은 비가동」 으로 읽혀 다른
  시나리오에도 들어간다.
- **보관 × 고치던 일정 지키기** — 편집을 들고 앞당긴 쌍 · 쌍을 고르지 않은 탭의 쌍이 사라져도 공식이
  열리고 까닭을 알린다.
- **보관 × 견주기** — 사라진 시나리오는 기준도 견줄 쪽도 아니다.

기능 하나하나는 `test_web_equipment_schedule_carry.py` · `test_equipment_scenario_include.py` ·
`test_web_equipment_archive.py` · `test_web_equipment_scenario_compare.py` 몫이다.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import unquote

import pytest
from asgi_driver import http
from test_equipment_scenario_repository import (
    OPERATIONS,
    _request,
    _scenario,
    _session,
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
    _their_unmergeable_saves,
    world,  # noqa: F401 — 픽스처를 이 모듈에 들인다
)
from test_web_equipment_schedule_carry import (
    _day,
    _held,
    _save,
    _stored,
    _their_downtime,
    _their_master,
    _their_unit,
    _unsaved,
)

from capa_simulation.api.equipment_drafts import REOPENED_ANSWER
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_contract import SCENARIO_SCHEDULE_COLUMNS

LATE = "EQ-LATE"
INCLUDE = {"op": "include", "ids": [f"s:{LATE}"]}
COPIED = {(LATE, "PM", "2027-05-03")}
QUAL = "2027-04-05"


def _scenes(repository: DuckDBEquipmentRepository, *, blank: bool = False) -> tuple[str, str]:
    """(「셋업 실무」, 「비가동 뺀 안」) — 공식에만 있는 EQ-LATE 는 「셋업 실무」 에서 일정
    없음이고, 「비가동 뺀 안」 에는 일정만 있고 공식의 비가동은 없다(끼운 비가동이 새 비가동으로
    읽히면 여기에 들어간다). `blank` 면 공식의 그 호기도 일정 · 비가동이 비었다."""
    setup = _clone(repository, "셋업 실무")
    official = _session(repository)
    values = dict.fromkeys(SCENARIO_SCHEDULE_COLUMNS)
    values.update({} if blank else {"Qual일정": QUAL})
    downtime = official.downtime
    if not blank:
        downtime = _with_downtime(downtime, LATE, "PM", "2027-05-03")
    repository.save_equipment(
        _request(
            official,
            equipment=_with_unit(official.equipment, LATE, 85.0, **values),
            downtime=downtime,
            propagate_new_units=False,
            propagate_new_downtime=False,
        )
    )
    _forget()
    other = _clone(repository, "비가동 뺀 안")
    held = _session(repository, other)
    if not blank:
        bare = held.downtime.loc[held.downtime["설비명"].ne(LATE)]
        repository.save_equipment(_request(held, other, downtime=bare))
        _forget()
    assert _session(repository, setup).unscheduled_units == {LATE}
    return setup, other


def _included(app: Any, pair: str) -> str:
    """EQ-LATE 를 넣은 편집본 번호."""
    draft_id = str(_open(app, pair)["draft_id"])
    _ops(app, draft_id, pair, INCLUDE)
    assert _held().included == {LATE}
    return draft_id


def _pending(opened: dict[str, Any]) -> dict[str, Any]:
    """「저장 전 변경」 의 수 — 되돌리기 단계는 다시 연 표에서 비운다."""
    return {name: value for name, value in opened["summary"].items() if name != "undo"}


def _others(repository: DuckDBEquipmentRepository, *scenarios: str) -> list[Any]:
    """그 시나리오들의 (리비전 수, EQ-LATE 비가동 수)."""
    return [
        (
            _scenario(repository, scenario).revision_count,
            int(_session(repository, scenario).downtime["설비명"].eq(LATE).sum()),
        )
        for scenario in scenarios
    ]


@pytest.fixture
def spreads(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """저장마다 다른 시나리오에 함께 넣은 것(`EquipmentSaveResult.propagated`)."""
    seen: list[Any] = []
    real = DuckDBEquipmentRepository.save_equipment

    def spy(self: Any, request: Any) -> Any:
        result = real(self, request)
        seen.append(result.propagated)
        return result

    monkeypatch.setattr(DuckDBEquipmentRepository, "save_equipment", spy)
    return seen


# ---------------------------------------------------------------- 다시 얹기
@pytest.mark.parametrize("kind", ["common", "unit", "downtime"])
def test_an_included_unit_stays_and_spreads_nowhere_after_their_save(
    world: Any,  # noqa: F811
    spreads: list[Any],
    kind: str,
) -> None:
    """남이 공통 칸만 저장함 · 새 호기를 함께 넣음 · 새 비가동을 함께 넣음 — 세 때 모두 넣은 호기가
    복사한 일정 · 비가동째 남고, 저장하면 이 시나리오에만 든다."""
    app, repository = world
    setup, other = _scenes(repository)
    old = _pair(repository, setup)
    draft_id = _included(app, old)
    before = _pending(_open(app, old))
    if kind == "common":
        _their_save(repository, OPERATIONS, "담당자", "B 담당")
    elif kind == "unit":
        _their_unit(repository, OPERATIONS, "EQ-03")
    else:
        _their_downtime(repository, OPERATIONS, "2026-10-01")
    assert _unsaved(app, old)["unsaved"] is True

    again = _open(app, old)

    assert again["draft_id"] != draft_id
    assert _held().included == {LATE} and _held().copied == COPIED
    assert _pending(again) == before and before["pending"] > 0
    # 알림의 수 = 복사한 칸 1 + 끼운 비가동 1 + 넣은 호기 1.
    assert "일정 편집 3건은 다시 얹었습니다" in again["noticeShort"], again["noticeShort"]
    assert _day(LATE, "Qual일정") == QUAL

    kept = _others(repository, OPERATIONS, other)
    spreads.clear()
    saved = _save(app, str(again["draft_id"]), _pair(repository, setup))
    assert saved["saved"] is True, saved
    assert "일정 없음 호기 1대를 이 시나리오에 넣었습니다." in saved["message"]
    _forget()
    assert spreads == [()]
    assert _others(repository, OPERATIONS, other) == kept
    assert _session(repository, setup).unscheduled_units == frozenset()
    assert _stored(repository, setup, LATE, "Qual일정") == QUAL
    assert _others(repository, setup)[0][1] == 1


@pytest.mark.parametrize("kind", ["common", "downtime"])
def test_an_include_that_changed_no_cell_stays_too(world: Any, kind: str) -> None:  # noqa: F811
    """공식에도 일정이 없어 빈 일정으로 넣은 호기는 칸이 하나도 바뀌지 않는다 — 넣은 목록만으로
    편집이다. 비운 되돌리기도 다른 편집처럼 말한다."""
    app, repository = world
    setup, _other = _scenes(repository, blank=True)
    old = _pair(repository, setup)
    _included(app, old)
    assert all(
        mine.equals(theirs) for mine, theirs in zip(_held().frames, _held().saved, strict=True)
    )
    if kind == "common":
        _their_save(repository, OPERATIONS, "담당자", "B 담당")
    else:
        _their_downtime(repository, OPERATIONS, "2026-10-01")

    again = _open(app, old)

    assert _held().included == {LATE}
    assert "일정 편집 1건은 다시 얹었습니다" in again["noticeShort"], again["noticeShort"]
    assert "「한 단계 되돌리기」 를 비웠습니다" in again["result"]["text"]
    saved = _save(app, str(again["draft_id"]), _pair(repository, setup))
    assert saved["saved"] is True, saved
    _forget()
    assert _session(repository, setup).unscheduled_units == frozenset()


def test_an_included_unit_follows_the_name_someone_else_gave_it(
    world: Any,  # noqa: F811
    spreads: list[Any],
) -> None:
    """남이 그 사이 이름을 바꿨으면 호기 키로 따라간다 — 끼운 비가동 기록도 새 이름이라 저장 때
    퍼지지 않는다."""
    app, repository = world
    setup, other = _scenes(repository)
    old = _pair(repository, setup)
    _included(app, old)
    theirs = _session(repository)
    master, downtime = theirs.equipment.copy(), theirs.downtime.copy()
    for frame in (master, downtime):
        frame.loc[frame["설비명"].eq(LATE), "설비명"] = "EQ-새이름"
    repository.save_equipment(
        _request(theirs, equipment=master, downtime=downtime, renames={"EQ-새이름": LATE})
    )
    _forget()

    again = _open(app, old)

    assert _held().included == {"EQ-새이름"}
    assert _held().copied == {("EQ-새이름", "PM", "2027-05-03")}
    spreads.clear()
    saved = _save(app, str(again["draft_id"]), _pair(repository, setup))
    assert saved["saved"] is True and spreads == [()], saved
    _forget()
    assert _session(repository, setup).unscheduled_units == frozenset()
    assert _session(repository, other).downtime["설비명"].ne("EQ-새이름").all()


@pytest.mark.parametrize("blank", [False, True])
def test_an_included_unit_someone_else_removed_is_told(world: Any, blank: bool) -> None:  # noqa: F811
    """넣은 호기를 남이 지웠으면 넣을 곳이 없다 — 빈 일정으로 넣어 칸이 하나도 안 바뀐 때도 버린
    수와 이름을 말한다."""
    app, repository = world
    setup, _other = _scenes(repository, blank=blank)
    old = _pair(repository, setup)
    _included(app, old)
    _their_master(
        repository,
        OPERATIONS,
        lambda master, downtime: {
            "equipment": master.loc[master["설비명"].ne(LATE)].reset_index(drop=True),
            "downtime": downtime.loc[downtime["설비명"].ne(LATE)].reset_index(drop=True),
        },
    )

    again = _open(app, old)

    count = 1 if blank else 3
    assert f"지운 호기의 일정 편집 {count}건을 버렸습니다" in again["noticeShort"], again
    assert f"호기 1대({LATE})의 편집" in again["notice"]
    assert (_held().included, _held().copied) == (frozenset(), frozenset())
    assert again["summary"]["pending"] == 0


def test_their_schedule_save_in_this_scenario_still_drops_the_include(world: Any) -> None:  # noqa: F811
    """같은 시나리오에 남이 일정을 저장했으면 넣은 호기도 다른 일정 편집처럼 얹지 않는다 — 쌍을
    고정한 탭은 앞당기지 않고 「일정 잠김」 이다."""
    app, repository = world
    setup, _other = _scenes(repository)
    old = _pair(repository, setup)
    _included(app, old)
    _their_save(repository, setup, "Qual일정", "2026-09-01")
    _their_save(repository, OPERATIONS, "담당자", "B 담당")

    status, answer, headers = _call(app, "POST", "/equipment/drafts", {}, eq=old)

    assert status == 200 and "x-capa-eq-moved" not in headers
    assert "설비 편집(설비 마스터·Space 배치)을 버리고" in answer["data"]["notice"]
    assert answer["data"]["marks"]["stale"]["text"] == "일정 잠김"
    assert (_held().included, _held().copied) == (frozenset(), frozenset())


# ---------------------------------------------------------------- 처음 알아챈 누름
def test_an_include_pressed_right_after_their_save_is_laid(world: Any) -> None:  # noqa: F811
    """남의 저장을 처음 알아챈 누름이 「이 시나리오에 넣기」 여도 일정 칸 고침처럼 다시 연 표에
    얹는다."""
    app, repository = world
    setup, _other = _scenes(repository)
    pair = _pair(repository, setup)
    draft_id = str(_open(app, pair)["draft_id"])
    _ops(app, draft_id, pair, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_save(repository, OPERATIONS, "담당자", "B 담당")

    reopened = _ops(app, draft_id, pair, INCLUDE)[REOPENED_ANSWER]

    assert _held().included == {LATE} and _held().copied == COPIED
    assert _day("EQ-01", "Qual일정") == "2026-09-01"
    assert "1대를 이 시나리오에 넣었습니다" in reopened["result"]["text"], reopened["result"]
    assert "일정 편집 1건은 다시 얹었습니다" in reopened["noticeShort"]


# ---------------------------------------------------------------- 고치던 시나리오가 사라진 때
def _note(headers: dict[str, str]) -> str:
    """응답이 실은 쌍 옮김 알림의 전문."""
    return str(json.loads(unquote(headers["x-capa-eq-moved-note"]))["full"])


def _publish(repository: DuckDBEquipmentRepository, scenario: str) -> None:
    """그 시나리오 최신을 공식으로 지정한다."""
    release = repository.latest_equipment_release()
    assert release is not None
    repository.publish_equipment_release(
        _pair(repository, scenario).split(":")[1],
        released_by="홍길동",
        note=None,
        expected_latest_release_no=release.release_no,
    )


def test_a_default_tab_whose_scenario_was_archived_opens_the_official_one_and_is_told(
    world: Any,  # noqa: F811
) -> None:
    """쌍을 고르지 않은 탭이 공식을 고치는 동안 다른 시나리오가 공식이 되고 옛 공식이 보관됐다 —
    편집을 버린 까닭을 첫 답이 알리고, 저장할 곳 없는 편집이 새 공식을 여는 길을 막지 않는다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    _ops(
        app,
        str(_open(app, None)["draft_id"]),
        None,
        _cell("EQ-01", "Qual일정", "2026-09-01"),
    )
    _publish(repository, chosen)
    repository.archive_equipment_scenario(OPERATIONS)
    _forget()

    status, _answer, headers = _call(app, "GET", "/equipment-scenarios/unsaved")

    assert status == 200 and headers["x-capa-eq-moved"] == _pair(repository, chosen)
    assert _note(headers) == (
        "「운영 일정」은 보관한 설비 시나리오라 「셋업 실무」 r1로 열었습니다. 저장하지 않은 설비 "
        "편집은 버렸습니다."
    )
    assert _open(app, headers["x-capa-eq-moved"])["summary"]["total"] == 0


def test_a_late_request_from_before_the_advance_also_leaves_the_archived_scenario(
    world: Any,  # noqa: F811
) -> None:
    """일정을 들고 쌍을 앞당긴 뒤 그 시나리오가 보관됐다 — 앞당기기 전 쌍을 실은 늦은 요청이 먼저
    알아채도 그 편집을 버리고 공식을 연다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    old = _pair(repository, chosen)
    draft_id = str(_open(app, old)["draft_id"])
    _ops(app, draft_id, old, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_unit(repository, OPERATIONS, "EQ-03")
    assert _open(app, old)["summary"]["total"] == 1
    repository.archive_equipment_scenario(chosen)
    _forget()

    status, answer, headers = _call(app, "POST", "/equipment/drafts", {}, eq=old)

    assert status == 200, answer
    assert headers["x-capa-eq-moved"] == _pair(repository, OPERATIONS)
    assert _note(headers).endswith("저장하지 않은 설비 편집은 버렸습니다.")
    assert answer["data"]["summary"]["total"] == 0


def test_a_default_tab_whose_revision_no_longer_merges_is_moved_and_told(world: Any) -> None:  # noqa: F811
    """쌍을 고르지 않은 탭의 편집이 선 옛 리비전이 지금 공통 대장과 합쳐지지 않게 됐다 — 쌍을 고정한
    탭처럼 그 편집을 버리고 최신으로 옮겨 까닭을 알린다(409 로 막지 않는다)."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _ops(app, draft_id, None, _cell("EQ-01", "담당자", "담당Z"))
    _their_unmergeable_saves(repository)

    status, _answer, headers = _call(app, "GET", "/equipment-scenarios/unsaved")

    latest = _pair(repository, OPERATIONS)
    assert status == 200 and headers["x-capa-eq-moved"] == latest
    assert "지금 공통 대장과 합칠 수 없어" in _note(headers)
    assert _note(headers).endswith("저장하지 않은 설비 편집은 버렸습니다.")
    assert _open(app, latest)["summary"]["total"] == 0


@pytest.mark.parametrize("gone", ["archived", "purged"])
@pytest.mark.parametrize("path", ["compare", "compare.xlsx"])
def test_a_gone_scenario_is_neither_side_of_the_comparison(
    world: Any,  # noqa: F811
    gone: str,
    path: str,
) -> None:
    """보관 · 영구 삭제한 시나리오를 기준으로 부르면 까닭 있는 404, 견줄 쪽으로 들고 있으면 처음
    차례로 고른다."""
    app, repository = world
    chosen = _clone(repository, "셋업 실무")
    other = _clone(repository, "다른 안")
    old, kept, official = (_pair(repository, name) for name in (chosen, other, OPERATIONS))
    repository.archive_equipment_scenario(chosen)
    if gone == "purged":
        repository.purge_equipment_scenario(chosen, typed_name="셋업 실무")
    _forget()

    def ask(base: str, against: str) -> Any:
        query = f"a={base}&b={against}"
        return http(
            app,
            "GET",
            f"/api/v1/equipment-scenarios/{path}?{query}",
            headers={"x-capa-tab": TAB},
        )

    refused = ask(old, official)
    assert refused.status == 404, refused.body
    # 화면은 이 머리가 없는 답을 서버가 바뀐 것으로 읽는다 — 파일 답에도 있어야 엑셀을 받는다.
    assert refused.header("x-capa-api") == "1"
    assert json.loads(refused.body)["error"] == "no_scenario"
    answer = ask(kept, old)
    assert answer.status == 200 and answer.header("x-capa-api") == "1", answer.body
    if path == "compare":
        assert json.loads(answer.body)["data"]["picked"]["scenario"] == OPERATIONS
