# Purpose: 일정 없음 호기를 이 설비 시나리오에 넣는 표 조작 · 저장 · 새 서버 편집본 길을 지킨다.

"""「이 시나리오에 넣기」 — 이 설비 시나리오에 일정이 없는 호기를 공식 일정으로 채워 넣는다.

- **표 조작**(`equipment_grid` 의 `include` op) — 공식 일정 일곱 칸 · 비가동을 복사하고, 사람이 적은
  칸은 덮지 않으며, 한 단계로 되돌아간다. 공식에도 없으면 칸이 하나도 안 바뀌므로 넣은 목록
  (`GridState.included`)이 고침이다.
- **저장**(`EquipmentSaveRequest.include_units`) — 일정 칸이 모두 비어도 일정 행을 만든다. 이
  시나리오에만 넣는다.
- **새 서버 편집본** — 저장 전 변경 · 미저장 셈 · 버리기 · 저장 결과가 그 목록을 안다.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pandas as pd
import pytest
from test_equipment_grid_ops import _apply, _id, _op, _saved, _state, _value
from test_equipment_scenario_repository import (
    OPERATIONS,
    _clone,
    _request,
    _scenario,
    _seeded,
    _session,
    _set,
    _with_downtime,
    _with_unit,
)
from test_equipment_scenario_repository import (
    _value as _cell,
)
from test_web_equipment_scenario_tools import TAB, _get, _post, world  # noqa: F401

from capa_simulation.persistence.equipment_cache import clear_equipment_snapshot_cache
from capa_simulation.services import equipment_grid as eg
from capa_simulation.services.equipment_contract import SCENARIO_SCHEDULE_COLUMNS

SCHEDULE = list(SCENARIO_SCHEDULE_COLUMNS)
ARRIVAL, QUAL = pd.Timestamp("2027-03-02"), pd.Timestamp("2027-04-15")
OFFICIAL = dict(zip(SCHEDULE, (None, None, ARRIVAL, QUAL, None, None, "공식 메모"), strict=True))
EVENT = {
    "비가동유형": "PM",
    "시작일": pd.Timestamp("2027-05-03"),
    "종료일": pd.Timestamp("2027-05-07"),
    "상세사유": "정기",
    "비고": None,
}


# ── 표 조작 ───────────────────────────────────────────────────────────────────────────


def _grid(*, official: bool = False, stale: str | None = None) -> tuple[eg.GridState, Any]:
    """앞 두 호기가 일정 없음인 가정 시나리오 — 첫째만 공식 일정(비가동 1건)이 있다."""
    saved = _saved()
    master = saved[1].copy()
    for column in SCHEDULE:
        master.loc[[0, 1], column] = pd.NaT if column != "시나리오 메모" else pd.NA
    names = [str(name) for name in master["설비명"].iloc[:2]]
    downtime = saved[2].loc[~saved[2]["설비명"].isin(names)].reset_index(drop=True)
    state = _state((saved[0], master, downtime))
    return state, eg.GridContext(
        base="tok#1",
        scenario_name="셋업 실무",
        official=official,
        stale_lock=stale,
        unscheduled=frozenset(names),
        include_cells={} if official else {names[0]: tuple(OFFICIAL.values())},
        include_downtime={} if official else {names[0]: (EVENT,)},
    )


def _view(state: eg.GridState, context: eg.GridContext) -> eg.GridView:
    return eg.build_grid_view(
        eg.GridSource(
            frames=state.frames,
            saved=state.saved,
            renames=state.renames,
            overlay=state.overlay,
            included=state.included,
        ),
        context,
    )


def _same(left: eg.GridState, right: eg.GridState) -> None:
    for before, after in zip(left.frames, right.frames, strict=True):
        pd.testing.assert_frame_equal(before, after)
    assert (left.included, left.copied) == (right.included, right.copied)


def test_including_copies_the_official_dates_and_downtime_in_one_undoable_step() -> None:
    state, context = _grid()
    first, second = _id(state, 0), _id(state, 1)
    assert _view(state, context).schedules == {first: "none", second: "none"}

    result = _apply(state, _op("include", ids=[first, second]), context=context)

    after = result.state
    assert [_value(after, 0, name) for name in ("반입일정", "Qual일정")] == [ARRIVAL, QUAL]
    assert _value(after, 0, "시나리오 메모") == "공식 메모"
    assert after.frames[1].dtypes.equals(state.frames[1].dtypes)
    added = after.frames[2].iloc[-1]
    assert (added["설비명"], added["시작일"]) == (
        state.frames[1].iloc[0]["설비명"],
        EVENT["시작일"],
    )
    assert after.frames[2].dtypes.equals(state.frames[2].dtypes)
    assert len(after.included) == 2
    assert result.toast is not None and result.toast.startswith(
        "공식 일정으로 2대를 이 시나리오에 넣었습니다 · 비가동 1건 · 공식에도 일정이 없는 1대는 빈"
    )
    view = _view(after, context)
    assert view.schedules == {first: "included", second: "included"}
    counts = eg.change_counts(view)
    assert (counts.cells, counts.included, counts.total) == (3, 2, 5)
    changes = eg.changes_data(view)
    assert changes["counts"]["included"] == 2
    # 칸이 하나도 안 바뀐 둘째 호기도 「저장 전 변경」 에 선다.
    assert [(unit["tag"], len(unit["lines"])) for unit in changes["units"]] == [
        ("included", 3),
        ("included", 0),
    ]

    undone = _apply(after, _op("undo", seq=2), context=context)
    _same(undone.state, state)


def test_a_blank_include_is_a_change_on_its_own() -> None:
    state, context = _grid(official=True)
    result = _apply(state, _op("include", ids=[_id(state, 0)]), context=context)
    assert result.changed
    for before, after in zip(state.frames, result.state.frames, strict=True):
        pd.testing.assert_frame_equal(before, after)
    assert result.toast is not None
    assert result.toast.startswith("빈 일정으로 1대를 이 시나리오에 넣었습니다")
    _same(_apply(result.state, _op("undo", seq=2), context=context).state, state)


def test_typed_cells_and_the_same_downtime_are_not_overwritten() -> None:
    state, context = _grid()
    row = _id(state, 0)
    name = str(state.frames[1].iloc[0]["설비명"])
    typed = _apply(
        state,
        _op("cell", id=row, col="Qual일정", text="2027-06-01"),
        _op("cell", seq=2, id=row, col="반입일정", text="3월쯤"),
        context=context,
    ).state
    own = pd.DataFrame([{"설비명": name, **EVENT, "상세사유": "내가 적은 것"}])
    downtime = pd.concat([typed.frames[2], own.astype(typed.frames[2].dtypes)], ignore_index=True)
    typed = replace(typed, frames=(typed.frames[0], typed.frames[1], downtime))

    result = _apply(typed, _op("include", seq=3, ids=[row]), context=context)

    assert _value(result.state, 0, "Qual일정") == pd.Timestamp("2027-06-01")
    assert result.state.overlay[eg.overlay_key(row, "반입일정")] == "3월쯤"
    assert pd.isna(_value(result.state, 0, "반입일정"))
    assert _value(result.state, 0, "시나리오 메모") == "공식 메모"
    assert len(result.state.frames[2]) == len(downtime)


def test_rows_that_join_by_their_own_values_carry_no_mark() -> None:
    """일정 칸에 값을 적은 호기는 저장하면 스스로 들어간다 — 「일정 없음」 을 세우지 않는다."""
    state, context = _grid()
    row = _id(state, 0)
    typed = _apply(state, _op("cell", id=row, col="반입일정", text="2027-06-01"), context=context)
    assert row not in _view(typed.state, context).schedules


def test_reverting_a_unit_takes_it_out_again_with_the_copied_downtime() -> None:
    state, context = _grid()
    rows = [_id(state, 0), _id(state, 1)]
    included = _apply(state, _op("include", ids=rows), context=context).state
    renamed = _apply(
        included, _op("cell", seq=2, id=rows[0], col="설비명", text="DEMO-RENAMED"), context=context
    ).state

    back = _apply(renamed, _op("revert", seq=3, id=rows[0], col=None), context=context)

    assert back.state.included == included.included - {str(state.saved[1].iloc[0]["설비명"])}
    pd.testing.assert_frame_equal(back.state.frames[2], state.frames[2])
    assert back.state.frames[1].iloc[0]["설비명"] == state.frames[1].iloc[0]["설비명"]
    _same(_apply(back.state, _op("undo", seq=4), context=context).state, renamed)
    # 아무것도 복사하지 않은 호기도 그 단추로 빠진다.
    both = _apply(back.state, _op("revert", seq=4, id=rows[1], col=None), context=context)
    assert both.changed and both.state.included == frozenset()


def _downtime_of(state: eg.GridState, position: int) -> pd.DataFrame:
    """그 저장본 호기의 편집본 비가동 줄."""
    name = str(state.saved[1].iloc[position]["설비명"])
    return state.frames[2].loc[state.frames[2]["설비명"].eq(name)].reset_index(drop=True)


def test_reverting_keeps_the_downtime_the_user_typed_before_including() -> None:
    """공식과 유형 · 시작일이 같아도 먼저 적은 줄은 넣기가 끼운 줄이 아니다."""
    state, context = _grid()
    row = _id(state, 0)
    own = pd.DataFrame(
        [{"설비명": state.frames[1].iloc[0]["설비명"], **EVENT, "상세사유": "내 것"}]
    )
    downtime = pd.concat([state.frames[2], own.astype(state.frames[2].dtypes)], ignore_index=True)
    typed = replace(state, frames=(state.frames[0], state.frames[1], downtime))
    included = _apply(typed, _op("include", ids=[row]), context=context).state

    back = _apply(included, _op("revert", seq=2, id=row, col=None), context=context)

    assert back.state.included == frozenset()
    assert _downtime_of(back.state, 0)["상세사유"].tolist() == ["내 것"]
    assert back.toast is not None and back.toast.endswith(
        "· 비가동 1건은 그대로 둡니다 — 저장하면 이 시나리오에 듭니다"
    )


def test_reverting_takes_out_the_copied_downtime_even_if_the_official_one_moved() -> None:
    """걷을 줄은 넣을 때 끼운 줄이다 — 그 뒤 공식 비가동이 바뀌어도 남지 않는다."""
    state, context = _grid()
    row, name = _id(state, 0), str(state.frames[1].iloc[0]["설비명"])
    included = _apply(state, _op("include", ids=[row]), context=context).state
    moved = {**EVENT, "시작일": pd.Timestamp("2027-06-01"), "종료일": pd.Timestamp("2027-06-05")}

    later = replace(context, include_downtime={name: (moved,)})
    back = _apply(included, _op("revert", seq=2, id=row, col=None), context=later)

    assert _downtime_of(back.state, 0).empty
    assert _view(back.state, later).schedules[row] == "none"
    _same(back.state, state)


def test_reverting_keeps_a_copied_downtime_whose_start_was_changed_and_says_so() -> None:
    state, context = _grid()
    row, name = _id(state, 0), str(state.frames[1].iloc[0]["설비명"])
    included = _apply(state, _op("include", ids=[row]), context=context).state
    downtime = included.frames[2].copy()
    downtime.loc[downtime["설비명"].eq(name), "시작일"] = pd.Timestamp("2027-05-04")
    edited = replace(included, frames=(included.frames[0], included.frames[1], downtime))

    back = _apply(edited, _op("revert", seq=2, id=row, col=None), context=context)

    assert back.state.included == frozenset()
    assert _downtime_of(back.state, 0)["시작일"].tolist() == [pd.Timestamp("2027-05-04")]
    # 고친 줄도 공식에서 온 것이다 — 그 기록은 남아 저장이 새 비가동으로 보지 않는다.
    assert back.state.copied == included.copied
    assert back.toast is not None and "비가동 1건은 그대로 둡니다" in back.toast
    _same(_apply(back.state, _op("undo", seq=3), context=context).state, edited)


def test_deleting_an_included_unit_drops_it_from_the_list() -> None:
    state, context = _grid()
    row = _id(state, 0)
    included = _apply(state, _op("include", ids=[row]), context=context).state
    gone = _apply(included, _op("delete", seq=2, ids=[row]), context=context).state
    assert gone.included == frozenset() and gone.copied == frozenset()
    _same(_apply(gone, _op("undo", seq=3), context=context).state, included)


def test_a_stale_session_refuses_and_says_why() -> None:
    state, context = _grid(stale="더 새 리비전이 있습니다")
    row = _id(state, 0)
    result = _apply(state, _op("include", ids=[row]), context=context)
    assert not result.changed and result.refused == 1
    assert result.toast == "더 새 리비전이 있습니다"
    unit = eg.detail_data(_view(state, context), row)["unit"]
    assert unit["include"]["lock"] == "더 새 리비전이 있습니다"


def test_units_that_already_have_a_schedule_are_left_alone() -> None:
    state, context = _grid()
    result = _apply(state, _op("include", ids=[_id(state, 3), "s:없는 호기"]), context=context)
    assert not result.changed and result.refused == 2
    assert "include" not in eg.detail_data(_view(state, context), _id(state, 3))["unit"]


def test_existing_and_stored_units_without_a_date_are_named_in_the_result() -> None:
    """기존설비 · 보관 호기는 반입일정이 비어도 넣는 순간 보유로 센다."""
    state, context = _grid(official=True)
    master = state.frames[1].copy()
    master.loc[0, ["기존설비여부", "보관유무"]] = ["Y", "N"]
    master.loc[1, ["기존설비여부", "보관유무"]] = ["N", "N"]
    state = replace(state, frames=(state.frames[0], master, state.frames[2]))
    result = _apply(state, _op("include", ids=[_id(state, 0), _id(state, 1)]), context=context)
    assert result.toast is not None
    assert result.toast.endswith("· 날짜 없이 바로 셈에 드는 기존 · 보관 호기 1대")


def test_the_current_app_grid_data_is_untouched() -> None:
    """지금 앱은 일정 없음 재료를 넘기지 않는다 — 표 · 상세 · 변경 재료에 새 칸이 없다."""
    state, _context = _grid()
    view = _view(state, eg.GridContext(base="tok#1"))
    row = _id(state, 0)
    assert "schedule" not in eg.grid_data(view, [row])["rows"][0]
    assert "include" not in eg.detail_data(view, row)["unit"]
    assert set(eg.changes_data(view)["counts"]) == {"cells", "new", "deleted", "errors"}


# ── 저장 ──────────────────────────────────────────────────────────────────────────────


def _with_missing_units(repository: Any) -> str:
    """「셋업 실무」 를 만든 뒤 공식에만 EQ-LATE(비가동 1건) 를 넣는다 — 그 시나리오에서 일정
    없음."""
    setup = str(_clone(repository).equipment_scenario_id)
    session = _session(repository)
    repository.save_equipment(
        _request(
            session,
            equipment=_with_unit(session.equipment, "EQ-LATE", 85),
            downtime=_with_downtime(session.downtime, "EQ-LATE", "PM", "2027-05-03"),
            propagate_new_units=False,
            propagate_new_downtime=False,
        )
    )
    clear_equipment_snapshot_cache()
    assert _session(repository, setup).unscheduled_units == {"EQ-LATE"}
    return setup


def test_an_included_unit_joins_even_with_an_empty_schedule(tmp_path: Any) -> None:
    repository = _seeded(tmp_path)
    setup = _with_missing_units(repository)
    session = _session(repository, setup)

    untouched = repository.save_equipment(_request(session, setup))
    result = repository.save_equipment(
        _request(session, setup, include_units=frozenset({"EQ-LATE", "EQ-01", "없는 호기"}))
    )

    assert untouched.schedule is None
    assert result.common is None and result.schedule is not None
    assert result.included_units == 1
    after = _session(repository, setup)
    assert after.unscheduled_units == frozenset()
    assert pd.isna(_cell(after, "EQ-LATE", "반입일정"))


def test_what_is_included_here_does_not_spread_to_other_scenarios(tmp_path: Any) -> None:
    """복사한 공식 비가동은 새 비가동이 아니다 — 그 호기 일정이 있는 다른 시나리오에 함께 들지
    않는다."""
    repository = _seeded(tmp_path)
    setup = _with_missing_units(repository)
    official = repository.latest_equipment_release()
    assert official is not None
    other = repository.clone_equipment_scenario(
        official.schedule_revision_id, name="비가동 뺀 안", created_by=None
    ).equipment_scenario_id
    held = _session(repository, other)
    repository.save_equipment(
        _request(held, other, downtime=held.downtime.loc[held.downtime["설비명"].ne("EQ-LATE")])
    )
    session = _session(repository, setup)

    result = repository.save_equipment(
        _request(
            session,
            setup,
            downtime=_with_downtime(session.downtime, "EQ-LATE", "PM", "2027-05-03"),
            include_units=frozenset({"EQ-LATE"}),
            include_downtime=COPIED,
        )
    )

    assert result.propagated == ()
    assert "EQ-LATE" not in set(_session(repository, other).downtime["설비명"])
    assert "EQ-LATE" in set(_session(repository, setup).downtime["설비명"])


COPIED = frozenset({("EQ-LATE", "PM", "2027-05-03")})


def _late_downtime(repository: Any, scenario: str) -> set[tuple[str, str]]:
    """그 시나리오 최신의 EQ-LATE 비가동 — (유형, 시작일)."""
    downtime = _session(repository, scenario).downtime
    mine = downtime.loc[downtime["설비명"].eq("EQ-LATE")]
    return {
        (str(kind), str(start.date()))
        for kind, start in zip(mine["비가동유형"], mine["시작일"], strict=True)
    }


def test_new_downtime_typed_on_an_included_unit_goes_to_every_scenario(tmp_path: Any) -> None:
    """넣은 호기에 사람이 새로 적은 비가동은 다른 호기처럼 함께 든다 — 복사한 줄만 빠진다."""
    repository = _seeded(tmp_path)
    setup = _with_missing_units(repository)
    session = _session(repository, setup)
    downtime = _with_downtime(session.downtime, "EQ-LATE", "PM", "2027-05-03")

    result = repository.save_equipment(
        _request(
            session,
            setup,
            downtime=_with_downtime(downtime, "EQ-LATE", "개조", "2027-08-02"),
            include_units=frozenset({"EQ-LATE"}),
            include_downtime=COPIED,
        )
    )

    assert [(item.scenario_name, item.downtime, item.skipped) for item in result.propagated] == [
        ("운영 일정", (("EQ-LATE", "개조", "2027-08-02"),), 0)
    ]
    both = {("PM", "2027-05-03"), ("개조", "2027-08-02")}
    assert _late_downtime(repository, OPERATIONS) == both == _late_downtime(repository, setup)


@pytest.mark.parametrize("edited", ["official", "here"])
def test_a_copied_downtime_never_doubles_the_official_one(tmp_path: Any, edited: str) -> None:
    """복사한 뒤 공식에서 시작일을 고쳤거나(옛 값이 되돌아가면 안 됨) 여기서 고쳤으면(고치기는 이
    시나리오만) 공식에는 그 비가동이 하나뿐이다."""
    repository = _seeded(tmp_path)
    setup = _with_missing_units(repository)
    session = _session(repository, setup)
    start = "2027-05-03" if edited == "official" else "2027-05-04"
    if edited == "official":
        held = _session(repository)
        moved = held.downtime.copy()
        moved.loc[moved["설비명"].eq("EQ-LATE"), "시작일"] = pd.Timestamp("2027-06-01")
        repository.save_equipment(_request(held, downtime=moved))
    before = _late_downtime(repository, OPERATIONS)

    result = repository.save_equipment(
        _request(
            session,
            setup,
            downtime=_with_downtime(session.downtime, "EQ-LATE", "PM", start),
            include_units=frozenset({"EQ-LATE"}),
            include_downtime=COPIED,
        )
    )

    assert result.propagated == ()
    assert _late_downtime(repository, OPERATIONS) == before and len(before) == 1
    assert _late_downtime(repository, setup) == {("PM", start)}


def test_including_a_blank_schedule_is_a_managers_write(tmp_path: Any) -> None:
    from capa_simulation.auth import grades

    repository = _seeded(tmp_path)
    setup = _with_missing_units(repository)
    session = _session(repository, setup)
    grades.install_caller_source(lambda: grades.Caller(grades.EDITOR))
    try:
        with pytest.raises(grades.GradeDenied):
            repository.save_equipment(
                _request(session, setup, include_units=frozenset({"EQ-LATE"}))
            )
    finally:
        grades.install_caller_source(None)
    assert _scenario(repository, setup).revision_count == 1


# ── 새 서버 편집본 ────────────────────────────────────────────────────────────────────


def _opened(app: Any, repository: Any, scenario: str) -> tuple[str, dict[str, Any]]:
    pair = f"{scenario}:{_scenario(repository, scenario).latest_schedule_revision_id}"
    status, answer = _post(app, "/equipment/drafts", {}, eq=pair)
    assert status == 200, answer
    draft = answer["data"]
    ids = draft["loader"]["unscheduledIds"]
    status, answer = _post(
        app,
        f"/equipment/drafts/{draft['draft_id']}/load",
        {"kind": "conditions", "ids": ids, "missing": [], "label": "일정 없음"},
        eq=pair,
    )
    assert status == 200, answer
    return pair, answer["data"]


def _ops(app: Any, pair: str, draft: str, *ops: dict[str, Any]) -> dict[str, Any]:
    status, answer = _post(app, f"/equipment/drafts/{draft}/ops", {"ops": list(ops)}, eq=pair)
    assert status == 200, answer
    data: dict[str, Any] = answer["data"]
    return data


def test_the_draft_marks_includes_and_saves_the_unit(world: Any) -> None:  # noqa: F811
    app, repository = world
    setup = _with_missing_units(repository)
    pair, draft = _opened(app, repository, setup)
    assert draft["result"]["text"].startswith("일정 없음 — 1대를 새로 불러왔습니다")
    (row,) = draft["grid"]["rows"]
    assert (row["id"], row["schedule"]) == ("s:EQ-LATE", "none")

    answer = _ops(app, pair, draft["draft_id"], {"op": "include", "ids": [row["id"]]})

    assert answer["toast"].startswith("공식 일정으로 1대를 이 시나리오에 넣었습니다 · 비가동 1건")
    assert answer["rows"][0]["schedule"] == "included"
    assert answer["loader"]["unscheduledIds"] == []
    assert answer["tableChanged"] is True
    assert answer["summary"]["pending"] > 0
    assert _get(app, "/equipment-scenarios/unsaved", pair)["unsaved"] is True

    status, saved = _post(
        app, f"/equipment/drafts/{draft['draft_id']}/save", {"note": "넣음"}, eq=pair
    )
    assert status == 200 and saved["data"]["saved"] is True, saved
    assert "일정 없음 호기 1대를 이 시나리오에 넣었습니다." in saved["data"]["message"]
    after, official = _session(repository, setup), repository.load_official_snapshot()
    assert official is not None and after.unscheduled_units == frozenset()
    for column in SCHEDULE:
        left, right = _cell(after, "EQ-LATE", column), _cell(official, "EQ-LATE", column)
        assert (pd.isna(left) and pd.isna(right)) or left == right
    assert _scenario(repository, OPERATIONS).revision_count == 3


def _with_blank_official(repository: Any) -> str:
    """공식에서도 그 호기의 일정 칸 · 비가동이 빈 때 — 공식에는 일정 행이 남아 빈 일곱 칸이
    복사된다."""
    setup = _with_missing_units(repository)
    session = _session(repository)
    blank = session.equipment
    for column in SCHEDULE:
        blank = _set(blank, "EQ-LATE", column, None)
    repository.save_equipment(
        _request(
            session,
            equipment=blank,
            downtime=session.downtime.loc[session.downtime["설비명"].ne("EQ-LATE")],
        )
    )
    clear_equipment_snapshot_cache()
    return setup


def _blank_include(app: Any, repository: Any) -> tuple[str, str, str]:
    """빈 일정으로 넣은 호기 하나만 든 편집본 — (시나리오, 쌍, 편집본 번호). 칸은 하나도 안
    바뀌었다."""
    from capa_simulation.api import space_draft

    setup = _with_blank_official(repository)
    pair, draft = _opened(app, repository, setup)
    _ops(app, pair, draft["draft_id"], {"op": "include", "ids": ["s:EQ-LATE"]})
    held = space_draft.peek("", TAB)
    assert held is not None and held.included == {"EQ-LATE"}
    assert all(before.equals(after) for before, after in zip(held.saved, held.frames, strict=True))
    return setup, pair, draft["draft_id"]


def _stage_fab() -> None:
    """이 탭에 FAB 전체 배치 대기분 하나."""
    from capa_simulation.api import space_draft

    held = space_draft.peek("", TAB)
    assert held is not None
    with space_draft.STORE.tab_lock("", TAB):
        held.fab = space_draft.FabPending(canvas=(90.0, 60.0), marks=None, base=(None, ""))
        held.bump()


def test_the_space_save_writes_an_include_that_changed_no_cell(world: Any) -> None:  # noqa: F811
    """세 표가 저장본 그대로여도 넣은 목록이 고침이다 — Space 의 저장이 「바뀐 것 없음」 으로 보지
    않는다."""
    app, repository = world
    setup, pair, _draft = _blank_include(app, repository)
    status, saved = _post(app, "/space/draft/save", {"note": "넣음"}, eq=pair)
    assert status == 200 and saved["data"]["saved"] is True, saved
    assert "일정 없음 호기 1대를 이 시나리오에 넣었습니다." in saved["data"]["message"]
    assert _session(repository, setup).unscheduled_units == frozenset()


def test_a_waiting_fab_layout_survives_discarding_everything_but_the_include_does_not(
    world: Any,  # noqa: F811
) -> None:
    """「모두 버리기」 는 FAB 대기분만 남긴다 — 넣은 목록이 함께 남으면 버린 뒤 저장에 그 호기가
    든다."""
    from capa_simulation.api import space_draft

    app, repository = world
    setup = _with_missing_units(repository)
    pair, draft = _opened(app, repository, setup)
    _ops(app, pair, draft["draft_id"], {"op": "include", "ids": ["s:EQ-LATE"]})
    _stage_fab()

    status, _answer = _post(app, f"/equipment/drafts/{draft['draft_id']}/discard", {}, eq=pair)

    assert status == 200
    held = space_draft.peek("", TAB)
    assert held is not None and held.fab is not None
    assert (held.included, held.copied) == (frozenset(), frozenset())


def test_the_space_box_says_that_the_layout_save_includes_the_unit(
    world: Any,  # noqa: F811
) -> None:
    """Space 「배치 저장」 은 이 탭 편집본을 통째로 저장한다 — 칸이 안 바뀐 넣기도 누르기 전에
    말한다(설비 마스터의 다른 편집과 같은 자리)."""
    app, repository = world
    setup, pair, draft = _blank_include(app, repository)
    _ops(app, pair, draft, {"op": "cell", "id": "s:EQ-01", "col": "X좌표", "text": "33"})

    box = _get(app, "/space/draft", pair)

    assert box["parts"] == ["호기 배치 1건", "이 시나리오에 넣을 호기 1대"]
    assert "이 시나리오에 넣을 호기 1대도 함께 저장됩니다." in box["saveHelp"]
    status, saved = _post(app, "/space/draft/save", {"note": "배치"}, eq=pair)
    assert status == 200 and saved["data"]["saved"] is True, saved
    assert "일정 없음 호기 1대를 이 시나리오에 넣었습니다." in saved["data"]["message"]
    assert _session(repository, setup).unscheduled_units == frozenset()


def test_a_fab_layout_waiting_beside_an_include_is_not_fab_only(
    world: Any,  # noqa: F811
) -> None:
    """넣은 호기가 있으면 저장이 설비 리비전을 만든다 — 변경 메모 칸을 걷지 않는다."""
    app, repository = world
    _setup, pair, _draft = _blank_include(app, repository)
    _stage_fab()
    box = _get(app, "/space/draft", pair)
    assert box["parts"] == ["S.PKG FAB 전체 배치", "이 시나리오에 넣을 호기 1대"]
    assert box["fabOnly"] is False


def test_the_draft_save_spreads_only_the_downtime_typed_after_including(
    world: Any,  # noqa: F811
) -> None:
    """편집본이 넣을 때 끼운 비가동을 저장까지 들고 간다 — 저장 알림이 함께 넣은 건수를 말한다."""
    from capa_simulation.api import space_draft

    app, repository = world
    setup = _with_missing_units(repository)
    pair, draft = _opened(app, repository, setup)
    _ops(app, pair, draft["draft_id"], {"op": "include", "ids": ["s:EQ-LATE"]})
    held = space_draft.peek("", TAB)
    assert held is not None and held.copied == COPIED
    held.frames = (
        held.frames[0],
        held.frames[1],
        _with_downtime(held.frames[2], "EQ-LATE", "개조", "2027-08-02"),
    )

    _status, saved = _post(app, f"/equipment/drafts/{draft['draft_id']}/save", {}, eq=pair)

    assert saved["data"]["saved"] is True, saved
    assert "비가동 1건" in saved["data"]["message"] and "「운영 일정」" in saved["data"]["message"]
    both = {("PM", "2027-05-03"), ("개조", "2027-08-02")}
    assert _late_downtime(repository, OPERATIONS) == both


def test_a_blank_include_alone_is_unsaved_saved_and_discarded(world: Any) -> None:  # noqa: F811
    """공식에도 일정이 없으면 칸이 하나도 안 바뀐다 — 그래도 미저장이고, 저장되고, 버려진다."""
    app, repository = world
    setup = _with_blank_official(repository)
    pair, draft = _opened(app, repository, setup)
    include = {"op": "include", "ids": ["s:EQ-LATE"]}

    answer = _ops(app, pair, draft["draft_id"], include)
    assert (answer["summary"]["cells"], answer["summary"]["pending"]) == (0, 1)
    assert _get(app, "/equipment-scenarios/unsaved", pair)["count"] == 1
    status, _answer = _post(app, f"/equipment/drafts/{draft['draft_id']}/discard", {}, eq=pair)
    assert status == 200
    assert _get(app, "/equipment-scenarios/unsaved", pair)["unsaved"] is False

    _ops(app, pair, draft["draft_id"], include)
    _status, saved = _post(app, f"/equipment/drafts/{draft['draft_id']}/save", {}, eq=pair)
    assert saved["data"]["saved"] is True, saved
    assert _session(repository, setup).unscheduled_units == frozenset()


def test_someone_elses_common_save_keeps_the_include(world: Any) -> None:  # noqa: F811
    """남이 공통 칸만 저장했으면 넣은 호기도 고치던 일정처럼 새 저장본 위에 남는다 — 공통 칸을 친
    그 누름만 얹지 않는다(다시 얹는 규칙의 나머지는 `test_web_equipment_scenario_seams.py`)."""
    from capa_simulation.api import space_draft

    app, repository = world
    setup = _with_missing_units(repository)
    pair, draft = _opened(app, repository, setup)
    _ops(app, pair, draft["draft_id"], {"op": "include", "ids": ["s:EQ-LATE"]})
    held = space_draft.peek("", TAB)
    assert held is not None and held.included == {"EQ-LATE"}
    session = _session(repository)
    repository.save_equipment(
        _request(session, equipment=_set(session.equipment, "EQ-01", "담당자", "담당Q"))
    )
    clear_equipment_snapshot_cache()

    answer = _ops(
        app, pair, draft["draft_id"], {"op": "cell", "id": "s:EQ-01", "col": "담당자", "text": "Z"}
    )

    reopened = answer["draftReopened"]
    assert "그 위에 다시 얹었습니다" in reopened["notice"], reopened["notice"]
    (row,) = reopened["grid"]["rows"]
    assert row["schedule"] == "included"
    held = space_draft.peek("", TAB)
    assert held is not None and held.included == {"EQ-LATE"} and held.copied == COPIED


def test_someone_elses_schedule_save_tells_that_even_a_blank_include_was_dropped(
    world: Any,  # noqa: F811
) -> None:
    """바뀐 칸이 없는 넣기도 사람이 한 일이다 — 남이 이 시나리오의 일정을 저장해 버리면 다른 편집과
    같은 알림을 낸다."""
    app, repository = world
    setup, pair, draft = _blank_include(app, repository)
    for scenario, column, value in ((setup, "Qual일정", "2027-02-01"), (None, "담당자", "담당Q")):
        session = _session(repository, scenario or OPERATIONS)
        equipment = _set(session.equipment, "EQ-01", column, value)
        repository.save_equipment(_request(session, scenario or OPERATIONS, equipment=equipment))
        clear_equipment_snapshot_cache()

    answer = _ops(app, pair, draft, {"op": "cell", "id": "s:EQ-01", "col": "담당자", "text": "Z"})

    assert "설비 편집(설비 마스터·Space 배치)을 버리고" in answer["draftReopened"]["notice"]


def test_the_copied_schedule_follows_a_new_official_one(world: Any) -> None:  # noqa: F811
    """편집본을 연 뒤 공식 일정이 바뀌었으면 넣는 순간의 공식을 복사한다."""
    app, repository = world
    setup = _with_missing_units(repository)
    pair, draft = _opened(app, repository, setup)
    session = _session(repository)
    repository.save_equipment(
        _request(session, equipment=_set(session.equipment, "EQ-LATE", "Qual일정", "2027-09-09"))
    )
    clear_equipment_snapshot_cache()

    answer = _ops(app, pair, draft["draft_id"], {"op": "include", "ids": ["s:EQ-LATE"]})

    lines = answer["changes"]["units"][0]["lines"]
    assert ["Qual일정", "scenario", "", "2027-09-09"] in lines
