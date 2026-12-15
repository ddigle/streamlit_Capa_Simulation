# Purpose: 남의 저장 뒤 설비 일정 편집을 새 저장본 위에 옮기는 순수 함수를 지킨다.

"""`services.equipment_schedule_rebase` — 옛 저장본 · 내 편집본 · 새 저장본만으로 본다(DB 없음).

호기 키는 저장소가 정하는 값이라 여기서는 뜻이 보이는 글(K1 · K2 …)로 둔다. 값은 합성이다.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
from test_equipment_availability import _downtime, _equipment
from test_equipment_scenario_repository import _set, _with_downtime, _with_unit

from capa_simulation.services.equipment_contract import (
    DOWNTIME_COLUMNS,
    SCENARIO_LAYOUT_COLUMNS,
)
from capa_simulation.services.equipment_grid import cell_text, overlay_key
from capa_simulation.services.equipment_schedule_rebase import (
    SavedSchedule,
    common_edits_left,
    rebase_schedule_edits,
    schedule_edit_count,
)
from capa_simulation.services.equipment_validation import (
    prepare_downtime_schedule,
    prepare_equipment_master,
)

KEYS = {"EQ-01": "K1", "EQ-02": "K2", "EQ-03": "K3"}


def _book(
    equipment: pd.DataFrame | None = None,
    downtime: pd.DataFrame | None = None,
    **keys: str,
) -> SavedSchedule:
    """저장본 한 벌 — 저장이 지나는 정규화를 태운 표. `keys` 는 이름이 바뀐 호기의 키다."""
    master = prepare_equipment_master(_equipment() if equipment is None else equipment)
    events = prepare_downtime_schedule(_downtime() if downtime is None else downtime)
    known = {**KEYS, **{name.replace("_", "-"): key for name, key in keys.items()}}
    names = [str(name) for name in master["설비명"]]
    return SavedSchedule(master, events, tuple((name, known[name]) for name in names))


def _cell(frame: pd.DataFrame, name: str, column: str) -> str:
    return cell_text(frame.set_index("설비명").loc[name, column])


def _events(frame: pd.DataFrame) -> list[tuple[str, ...]]:
    return [tuple(cell_text(value) for value in row) for row in frame.itertuples(index=False)]


def _renamed(frame: pd.DataFrame, old: str, new: str) -> pd.DataFrame:
    result = frame.copy()
    result["설비명"] = result["설비명"].replace({old: new})
    return result


def _rebase(old: SavedSchedule, new: SavedSchedule, **options: Any) -> Any:
    equipment = options.pop("equipment", old.equipment)
    downtime = options.pop("downtime", old.downtime)
    return rebase_schedule_edits(
        old,
        equipment,
        downtime,
        new,
        renames=options.pop("renames", {}),
        unread=options.pop("unread", {}),
        **options,
    )


def test_schedule_cells_land_on_the_new_book_and_common_cells_come_from_it() -> None:
    """남이 공통 칸(담당자)만 바꿨다 — 내 일정 칸 셋은 그대로 얹히고, 내 공통 칸 편집은 빠지고 남의
    값이 선다. 비운 날짜도 편집이다."""
    old = _book()
    mine = _set(old.equipment, "EQ-01", "Qual일정", "2026-09-01")
    mine = _set(mine, "EQ-01", "물류일정", pd.NaT)
    mine = _set(mine, "EQ-02", "시나리오 메모", "당겨 봄")
    mine = _set(mine, "EQ-02", "담당자", "내 담당")
    new = _book(_set(_equipment(), "EQ-02", "담당자", "남의 담당"))

    done = _rebase(old, new, equipment=mine)
    assert (done.applied, done.dropped, done.dropped_units) == (3, 0, ())
    assert _cell(done.equipment, "EQ-01", "Qual일정") == "2026-09-01"
    assert _cell(done.equipment, "EQ-01", "물류일정") == ""
    assert _cell(done.equipment, "EQ-02", "시나리오 메모") == "당겨 봄"
    assert _cell(done.equipment, "EQ-02", "담당자") == "남의 담당"
    assert done.equipment.dtypes.to_dict() == new.equipment.dtypes.to_dict()
    assert _events(done.downtime) == _events(new.downtime)


def test_the_datetime_unit_of_a_book_is_not_an_edit() -> None:
    """날짜 시각 단위(ns · us)만 다른 같은 표는 편집이 아니다."""
    old = _book()
    dates = [name for name, kind in old.equipment.dtypes.items() if "datetime64" in str(kind)]
    mine = old.equipment.astype({name: "datetime64[us]" for name in dates})
    events = old.downtime.astype({"시작일": "datetime64[us]", "종료일": "datetime64[us]"})
    assert schedule_edit_count(old, mine, events, {}, unread={}) == 0
    done = _rebase(old, _book(), equipment=mine, downtime=events)
    assert done.applied == done.dropped == 0


def test_a_unit_renamed_by_someone_else_is_followed_by_its_key() -> None:
    """남이 EQ-01 을 EQ-91 로 바꿨다 — 내 일정 칸 · 비가동 편집이 새 이름 줄에 선다."""
    old = _book()
    mine = _set(old.equipment, "EQ-01", "반입일정", "2026-08-20")
    events = old.downtime.assign(비고="야간")
    new = _book(
        _renamed(_equipment(), "EQ-01", "EQ-91"),
        _renamed(_downtime(), "EQ-01", "EQ-91"),
        EQ_91="K1",
    )

    done = _rebase(old, new, equipment=mine, downtime=events)
    assert (done.applied, done.dropped) == (2, 0)
    assert _cell(done.equipment, "EQ-91", "반입일정") == "2026-08-20"
    assert _events(done.downtime) == [
        ("EQ-91", "고장", "2026-08-10", "2026-08-20", "부품 교체", "야간")
    ]


def test_my_unsaved_rename_still_names_the_same_unit() -> None:
    """내가 저장하지 않은 이름 바꿈(EQ-01 → 새이름)은 공통 편집이라 빠지고, 그 호기에 친 일정 칸 ·
    비가동은 저장본 이름 줄에 얹힌다 — 이름만 바뀐 비가동 줄은 편집으로 세지 않는다."""
    old = _book()
    mine = _renamed(_set(old.equipment, "EQ-01", "반입일정", "2026-08-20"), "EQ-01", "새이름")
    events = _renamed(old.downtime, "EQ-01", "새이름")
    renames = {"새이름": "EQ-01"}
    assert schedule_edit_count(old, mine, events, renames, unread={}) == 1

    done = _rebase(old, _book(), equipment=mine, downtime=events, renames=renames)
    assert (done.applied, done.dropped) == (1, 0)
    assert _cell(done.equipment, "EQ-01", "반입일정") == "2026-08-20"
    assert "새이름" not in done.equipment["설비명"].tolist()
    assert _events(done.downtime) == _events(old.downtime)


def test_edits_of_a_unit_someone_else_deleted_are_dropped_and_counted() -> None:
    """남이 EQ-01 을 지웠다 — 그 호기의 일정 칸 둘 · 비가동 줄 하나는 버리고 센다. EQ-02 는
    얹는다."""
    old = _book()
    mine = _set(old.equipment, "EQ-01", "반입일정", "2026-08-20")
    mine = _set(mine, "EQ-01", "시나리오 메모", "당겨 봄")
    mine = _set(mine, "EQ-02", "Qual일정", "2026-09-01")
    events = old.downtime.assign(비고="야간")
    kept = _equipment().loc[lambda frame: frame["설비명"].eq("EQ-02")]
    new = _book(kept, _downtime().iloc[0:0])

    done = _rebase(old, new, equipment=mine, downtime=events)
    assert (done.applied, done.dropped, done.dropped_units) == (1, 3, ("EQ-01",))
    assert done.equipment["설비명"].tolist() == ["EQ-02"]
    assert done.downtime.empty
    # 비가동만 고쳤어도 어느 호기의 것을 버렸는지 이름을 낸다.
    only_rows = _rebase(old, new, downtime=events)
    assert (only_rows.applied, only_rows.dropped) == (0, 1)
    assert only_rows.dropped_units == ("EQ-01",)


def test_downtime_added_by_someone_else_survives_my_downtime_edits() -> None:
    """「함께 넣기」 가 더한 비가동은 남고 그 위에 내 더함 · 고침 · 지움이 선다."""
    two = _with_downtime(_downtime(), "EQ-02", "점검", "2026-09-01", end="2026-09-02")
    old = _book(downtime=two)
    mine = old.downtime.copy()
    mine.loc[mine["설비명"].eq("EQ-01"), "종료일"] = pd.Timestamp("2026-08-25")  # 고침
    mine = mine.loc[mine["설비명"].ne("EQ-02")]  # 지움
    mine = prepare_downtime_schedule(_with_downtime(mine, "EQ-02", "개조", "2026-10-01"))  # 더함
    theirs = _with_downtime(two, "EQ-01", "개조", "2026-11-01", end="2026-11-03")

    done = _rebase(old, _book(downtime=theirs), downtime=mine)
    assert done.applied == 2  # 바뀐 줄은 많은 쪽 하나로 센다 — 넣음 둘 · 뺌 둘
    assert done.replaced == 0  # 내가 고친 · 지운 줄은 남의 것이 아니다
    assert [(row[0], row[1], row[2], row[3]) for row in _events(done.downtime)] == [
        ("EQ-01", "고장", "2026-08-10", "2026-08-25"),
        ("EQ-01", "개조", "2026-11-01", "2026-11-03"),
        ("EQ-02", "개조", "2026-10-01", ""),
    ]
    assert done.downtime.dtypes.to_dict() == old.downtime.dtypes.to_dict()
    assert list(done.downtime.columns) == list(DOWNTIME_COLUMNS)


def test_the_same_downtime_added_on_both_sides_stands_once_with_my_values() -> None:
    """남과 내가 같은 (호기, 유형, 시작일) 비가동을 더했으면 한 줄이고 내 값이다 — 두 줄이면 저장이
    겹침으로 막힌다. 내 값이 대신한 남의 줄은 센다. 값까지 같으면 남은 편집도 대신한 줄도 없다."""
    old = _book()
    theirs = _with_downtime(_downtime(), "EQ-02", "개조", "2026-10-01", end="2026-10-05")
    mine = prepare_downtime_schedule(
        _with_downtime(_downtime(), "EQ-02", "개조", "2026-10-01", end="2026-10-09")
    )
    done = _rebase(old, _book(downtime=theirs), downtime=mine)
    assert (done.applied, done.replaced) == (1, 1) and len(done.downtime) == 2
    assert _events(prepare_downtime_schedule(done.downtime))[1][3] == "2026-10-09"

    same = _rebase(old, _book(downtime=theirs), downtime=prepare_downtime_schedule(theirs))
    assert (same.applied, same.replaced) == (0, 0) and len(same.downtime) == 2


def test_downtime_of_units_i_added_or_deleted_is_not_a_schedule_edit() -> None:
    """내가 지운 호기 · 새로 넣은 호기는 공통 편집이다 — 딸린 비가동 줄은 일정 편집으로 세지 않고,
    지운 호기의 저장본 비가동도 사라지지 않는다."""
    old = _book()
    mine = _with_unit(old.equipment, "EQ-03", 50.0)
    mine = prepare_equipment_master(mine.loc[mine["설비명"].ne("EQ-01")])
    events = prepare_downtime_schedule(
        _with_downtime(_downtime().iloc[0:0], "EQ-03", "개조", "2026-10-01")
    )
    assert schedule_edit_count(old, mine, events, {}, unread={}) == 0
    done = _rebase(old, _book(), equipment=mine, downtime=events)
    assert done.applied == done.dropped == 0
    assert done.equipment["설비명"].tolist() == ["EQ-01", "EQ-02"]
    assert _events(done.downtime) == _events(old.downtime)


def test_my_row_beside_a_saved_one_does_not_take_its_place() -> None:
    """내가 저장본에 있던 줄과 같은 (호기, 유형, 시작일) 줄을 하나 더 넣었다 — 남의 새 줄이 아니므로
    대신하지 않고 두 줄을 그대로 둔다(겹침은 저장 검사가 말한다)."""
    old = _book()
    mine = pd.concat([old.downtime, old.downtime.assign(상세사유="한 줄 더")], ignore_index=True)
    done = _rebase(old, _book(_set(_equipment(), "EQ-02", "담당자", "남의 담당")), downtime=mine)
    assert (done.applied, done.replaced) == (1, 0)
    assert done.downtime["상세사유"].tolist() == ["부품 교체", "한 줄 더"]


def test_downtime_rows_still_being_typed_stay_in_the_table() -> None:
    """설비명이 아직 빈 줄 · 대장에 없는 이름을 친 줄도 고치던 일정이다 — 친 그대로 남고 편집 수에
    든다. 저장본 줄의 이름을 고치다 만 것은 한 줄의 고침이다."""
    old = _book()
    blank = {"설비명": pd.NA, "비가동유형": "개조", "시작일": pd.Timestamp("2026-09-01")}
    unknown = {"설비명": "EQ-99", "비가동유형": "개조", "시작일": pd.Timestamp("2026-09-01")}
    mine = old.downtime.copy()
    mine.loc[0, "설비명"] = "EQ-0"  # 저장본 줄의 이름을 고치다 만 것
    mine = pd.concat([mine, pd.DataFrame([blank, unknown])], ignore_index=True)
    mine = mine.astype(old.downtime.dtypes.to_dict())
    assert schedule_edit_count(old, old.equipment, mine, {}, unread={}) == 3

    theirs = _set(_equipment(), "EQ-02", "담당자", "남의 담당")
    for keep_common in (False, True):
        new = old if keep_common else _book(theirs)
        done = _rebase(old, new, downtime=mine, keep_common=keep_common)
        assert (done.applied, done.dropped, done.replaced) == (3, 0, 0)
        assert [row[:2] for row in _events(done.downtime)] == [
            ("EQ-0", "고장"),
            ("", "개조"),
            ("EQ-99", "개조"),
        ]
        assert done.downtime["설비명"].isna().tolist() == [False, True, False]
        assert done.downtime.dtypes.to_dict() == old.downtime.dtypes.to_dict()


def test_keeping_the_common_side_merges_only_the_downtime() -> None:
    """공통이 그대로인 「함께 넣기」(새 비가동만) — 내 공통 편집 · 새 호기와 그 비가동 · 이름 바꿈이
    남고, 남의 새 비가동은 내가 바꾼 이름으로 든다."""
    old = _book()
    mine = _with_unit(old.equipment, "EQ-03", 50.0)
    mine = _set(mine, "EQ-01", "담당자", "내 담당")
    mine = prepare_equipment_master(_renamed(mine, "EQ-02", "새이름"))
    mine = _set(mine, "EQ-01", "Qual일정", "2026-09-01")
    events = prepare_downtime_schedule(_with_downtime(_downtime(), "EQ-03", "개조", "2026-10-01"))
    theirs = _with_downtime(_downtime(), "EQ-02", "점검", "2026-11-01")

    done = _rebase(
        old,
        _book(downtime=theirs),
        equipment=mine,
        downtime=events,
        renames={"새이름": "EQ-02"},
        keep_common=True,
    )
    assert done.applied == 1 and done.dropped == 0
    pd.testing.assert_frame_equal(done.equipment, mine)
    assert [row[:3] for row in _events(done.downtime)] == [
        ("EQ-01", "고장", "2026-08-10"),
        ("새이름", "점검", "2026-11-01"),
        ("EQ-03", "개조", "2026-10-01"),
    ]


def test_the_cells_can_be_laid_on_a_master_that_already_holds_the_layout() -> None:
    """가정 배치를 먼저 다시 얹은 표 위에도 얹는다 — 배치 칸은 그 표의 것 그대로."""
    old = _book()
    mine = _set(old.equipment, "EQ-01", "Qual일정", "2026-09-01")
    laid = _set(_book().equipment, "EQ-01", "X좌표", 41.0)
    done = _rebase(old, _book(), equipment=mine, onto=laid)
    assert _cell(done.equipment, "EQ-01", "X좌표") == cell_text(41.0)
    assert _cell(done.equipment, "EQ-01", "Qual일정") == "2026-09-01"


def test_common_edits_are_told_apart_from_schedule_edits() -> None:
    old = _book().equipment
    schedule = _set(old, "EQ-01", "Qual일정", "2026-09-01")
    assert not common_edits_left(old, schedule, {})
    assert common_edits_left(old, _set(old, "EQ-01", "담당자", "내 담당"), {})
    assert common_edits_left(old, _renamed(old, "EQ-01", "새이름"), {"새이름": "EQ-01"})
    assert common_edits_left(old, old.loc[old["설비명"].ne("EQ-01")], {})
    assert common_edits_left(old, _with_unit(old, "EQ-03", 50.0), {})
    moved = _set(schedule, "EQ-01", "X좌표", 41.0)
    assert common_edits_left(old, moved, {})
    assert not common_edits_left(old, moved, {}, ignored=SCENARIO_LAYOUT_COLUMNS)


def test_unread_schedule_cells_move_with_the_unit_and_count_by_cell() -> None:
    """못 읽은 칸 글 — 일정 칸의 것만 남고 이름이 바뀐 호기는 새 줄로 간다. 같은 칸의 고친 값과 못
    읽은 글은 하나로 세고, 지운 호기의 것은 버린 수에 든다. 공통 칸 · 새 호기의 것은 일정 편집이
    아니다."""
    old = _book()
    mine = _set(old.equipment, "EQ-01", "Qual일정", "2026-09-01")
    unread = {
        overlay_key("s:EQ-01", "Qual일정"): "9월 초",
        overlay_key("s:EQ-01", "물류일정"): "8월 말",
        overlay_key("s:EQ-01", "X좌표"): "열둘",
        overlay_key("s:EQ-02", "Qual일정"): "미정",
        overlay_key("n:EQ-03", "Qual일정"): "미정",
    }
    assert schedule_edit_count(old, mine, old.downtime, {}, unread=unread) == 3
    kept = _equipment().loc[lambda frame: frame["설비명"].eq("EQ-01")]
    new = _book(
        _renamed(kept, "EQ-01", "EQ-91"), _renamed(_downtime(), "EQ-01", "EQ-91"), EQ_91="K1"
    )

    done = _rebase(old, new, equipment=mine, unread=unread)
    assert done.unread == {
        overlay_key("s:EQ-91", "Qual일정"): "9월 초",
        overlay_key("s:EQ-91", "물류일정"): "8월 말",
    }
    assert (done.applied, done.dropped, done.dropped_units) == (2, 1, ("EQ-02",))
    assert _cell(done.equipment, "EQ-91", "Qual일정") == "2026-09-01"
