# Purpose: 새 서버가 남의 저장을 처음 알아챈 설비 일정 누름을 언제 · 어느 호기에 얹는지 지킨다.

"""남의 저장을 처음 알아챈 누름(설비 시나리오 2단계 — 새 화면만).

누름은 남이 저장하기 앞의 표를 보고 친 것이다. 그 사이 이 설비 시나리오의 일정을 남이 고치지 않았을
때만 다시 연 표에 얹고, 얹을 호기는 이름이 아니라 호기 키로 잇는다. 장면 · 합성 설비 DB 는
`test_web_equipment_schedule_carry` 와 같다.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from test_equipment_scenario_repository import OPERATIONS, _set
from test_web_equipment_scenes import (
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
from test_web_equipment_schedule_carry import _day, _held, _their_master, _their_unit

from capa_simulation.api.equipment_drafts import REOPENED_ANSWER
from capa_simulation.services.equipment_grid import cell_text

# 고치던 편집이 있던 표를 다시 열면 누름의 결과 뒤에 서는 말.
UNDO_GONE = " · 표를 다시 열며 「한 단계 되돌리기」 를 비웠습니다"
SHIFT = {"op": "shift", "ids": ["s:EQ-02"], "days": 7}


# ---------------------------------------------------------------- 얹어도 되는 때
@pytest.mark.parametrize("with_common", [False, True])
@pytest.mark.parametrize("press", [SHIFT, _cell("EQ-02", "Qual일정", "2026-09-30")])
def test_a_press_right_after_their_schedule_save_is_not_laid_on_their_dates(
    world: Any,  # noqa: F811
    press: dict[str, Any],
    with_common: bool,
) -> None:
    """쌍을 고르지 않은 탭(새 세션 기본값)은 남이 같은 공식에 저장한 새 일정을 따라가 잠기지
    않는다 — 그래도 앞 날짜를 보고 누른 밀기 · 칸은 남의 새 날짜 위에 서지 않는다(두 번 밀리거나
    남의 값을 덮지 않게)."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])

    def change(master: pd.DataFrame, downtime: pd.DataFrame) -> dict[str, Any]:
        master = _set(master, "EQ-02", "Qual일정", "2026-08-28")
        return {"equipment": _set(master, "EQ-02", "담당자", "B 담당") if with_common else master}

    _their_master(repository, OPERATIONS, change)
    reopened = _ops(app, draft_id, None, press)[REOPENED_ANSWER]
    assert _day("EQ-02", "Qual일정") == "2026-08-28"
    assert reopened["summary"]["pending"] == 0, reopened["summary"]
    assert reopened["marks"]["stale"] is None and not reopened["notice"]
    assert reopened["result"]["text"].endswith("최신 저장본으로 다시 열었습니다")
    # 다시 연 표에서 한 번 더 누르면 남의 새 날짜 위에 선다.
    again = _ops(app, str(reopened["draft_id"]), None, press)
    assert again["summary"]["pending"] > 0 and _day("EQ-02", "Qual일정") != "2026-08-28"


def test_a_press_is_not_laid_on_another_scenario_that_became_official(world: Any) -> None:  # noqa: F811
    """그 사이 다른 설비 시나리오가 공식이 됐다 — 기본값 탭은 그 시나리오로 다시 열리지만, 옛
    공식을 보고 누른 밀기를 그 일정에 얹지 않는다."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    chosen = _clone(repository, "셋업 실무")
    _their_save(repository, chosen, "Qual일정", "2026-08-28")
    release = repository.latest_equipment_release()
    assert release is not None
    repository.publish_equipment_release(
        _pair(repository, chosen).split(":")[1],
        released_by="홍길동",
        note=None,
        expected_latest_release_no=release.release_no,
    )
    _forget()
    reopened = _ops(app, draft_id, None, SHIFT)[REOPENED_ANSWER]
    assert _held().scenario_id == chosen
    assert _day("EQ-02", "Qual일정") == "2026-08-28" and reopened["summary"]["pending"] == 0


def test_a_press_on_a_revision_that_went_stale_is_not_laid(world: Any) -> None:  # noqa: F811
    """고치던 일정이 없는 탭은 고른 리비전에 남는다 — 함께 들어온 새 호기로 그 리비전이 낡았으면
    다시 연 표의 일정이 잠기고, 방금 누른 밀기는 막힌 결과 글 없이 얹히지 않는다."""
    app, repository = world
    pair, draft_id = _assumption(app, repository)
    before = _day("EQ-02", "Qual일정")
    _their_unit(repository, OPERATIONS, "EQ-03")
    reopened = _ops(app, draft_id, pair, SHIFT)[REOPENED_ANSWER]
    assert reopened["marks"]["stale"]["text"] == "일정 잠김"
    assert reopened["result"]["text"].endswith("최신 저장본으로 다시 열었습니다")
    assert _day("EQ-02", "Qual일정") == before and reopened["summary"]["pending"] == 0


def test_a_paste_that_also_holds_a_common_column_is_not_laid(world: Any) -> None:  # noqa: F811
    """일정 칸과 공통 칸을 함께 붙여넣은 누름은 통째로 얹지 않는다 — 공통 칸은 남의 새 값 위에 서지
    않는다. 일정 칸만의 붙여넣기는 얹는다."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    paste = {
        "op": "paste",
        "ids": ["s:EQ-02"],
        "cols": ["Qual일정", "담당자"],
        "rows": [["2026-09-02", "A 담당"]],
    }
    reopened = _ops(app, draft_id, None, paste)[REOPENED_ANSWER]
    assert reopened["summary"]["pending"] == 0, reopened["summary"]
    assert reopened["result"]["text"].endswith("최신 저장본으로 다시 열었습니다")

    _their_save(repository, OPERATIONS, "담당자", "C 담당")
    paste = {**paste, "cols": ["Qual일정"], "rows": [["2026-09-02"]]}
    laid = _ops(app, str(reopened["draft_id"]), None, paste)[REOPENED_ANSWER]
    assert laid["result"]["text"].endswith("붙여넣기 1줄 → 1칸 바뀜"), laid["result"]
    assert _day("EQ-02", "Qual일정") == "2026-09-02"


# ---------------------------------------------------------------- 어느 호기에
def _swap(master: pd.DataFrame, downtime: pd.DataFrame) -> dict[str, Any]:
    """EQ-01 과 EQ-02 의 이름을 맞바꾼 저장 요청 값."""
    names = {"EQ-01": "EQ-02", "EQ-02": "EQ-01"}
    return {
        "equipment": master.assign(설비명=master["설비명"].map(names)),
        "downtime": downtime.assign(설비명=downtime["설비명"].map(names)),
        "renames": {new: old for old, new in names.items()},
    }


def _without(master: pd.DataFrame, downtime: pd.DataFrame, unit: str) -> dict[str, Any]:
    """그 호기를 지운 저장 요청 값."""
    return {
        "equipment": master.loc[master["설비명"].ne(unit)],
        "downtime": downtime.loc[downtime["설비명"].ne(unit)],
    }


def _renamed(master: pd.DataFrame, downtime: pd.DataFrame, old: str, new: str) -> dict[str, Any]:
    """그 호기의 이름을 바꾼 저장 요청 값."""
    return {
        "equipment": _set(master, old, "설비명", new),
        "downtime": downtime.assign(설비명=downtime["설비명"].replace({old: new})),
        "renames": {new: old},
    }


def _saved(unit: str, column: str) -> Any:
    """다시 연 편집본이 나온 저장본의 한 칸."""
    return _held().saved[1].set_index("설비명").loc[unit, column]


def _assumption(app: Any, repository: Any, *ops: dict[str, Any]) -> tuple[str, str]:
    """가정 시나리오를 열어 `ops` 를 고친 탭 — (쌍, 편집본 번호)."""
    pair = _pair(repository, _clone(repository, "셋업 실무"))
    draft_id = str(_open(app, pair)["draft_id"])
    if ops:
        _ops(app, draft_id, pair, *ops)
    return pair, draft_id


def test_a_press_follows_the_unit_whose_name_was_swapped(world: Any) -> None:  # noqa: F811
    """남이 두 호기의 이름을 맞바꿨다 — 옛 EQ-01 줄에 친 칸은 지금 EQ-02 라 불리는 그 호기에
    선다(칸 하나 · 붙여넣기 모두)."""
    app, repository = world
    pair, draft_id = _assumption(app, repository)
    _their_master(repository, OPERATIONS, _swap)
    paste = {"op": "paste", "ids": ["s:EQ-02"], "cols": ["시나리오 메모"], "rows": [["둘째"]]}
    press = (_cell("EQ-01", "시나리오 메모", "첫째"), paste)
    reopened = _ops(app, draft_id, pair, *press)[REOPENED_ANSWER]
    assert (_day("EQ-02", "시나리오 메모"), _day("EQ-01", "시나리오 메모")) == ("첫째", "둘째")
    assert reopened["summary"]["cells"] == 2, reopened["summary"]


@pytest.mark.parametrize("reuse", ["renamed", "registered", "unused"])
def test_a_press_on_a_removed_unit_never_lands_on_the_unit_that_took_its_name(
    world: Any,  # noqa: F811
    reuse: str,
) -> None:
    """남이 EQ-02 를 지웠다 — 그 이름을 다른 호기가 이어받았어도(EQ-01 이 이름을 바꿈 · 같은 이름의
    새 호기) 옛 EQ-02 에 친 칸은 그 호기에 서지 않고, 버렸다는 것을 말한다."""
    app, repository = world
    pair, draft_id = _assumption(app, repository, _cell("EQ-01", "시나리오 메모", "당겨 봄"))
    _their_master(
        repository, OPERATIONS, lambda master, downtime: _without(master, downtime, "EQ-02")
    )
    if reuse == "renamed":
        _their_master(
            repository,
            OPERATIONS,
            lambda master, downtime: _renamed(master, downtime, "EQ-01", "EQ-02"),
        )
    elif reuse == "registered":
        _their_unit(repository, OPERATIONS, "EQ-02")
    before = {"renamed": ["EQ-02"], "registered": ["EQ-01", "EQ-02"], "unused": ["EQ-01"]}[reuse]
    press = _cell("EQ-02", "Qual일정", "2027-01-05")
    reopened = _ops(app, draft_id, pair, press)[REOPENED_ANSWER]
    master = _held().frames[1]
    assert master["설비명"].tolist() == before
    assert "2027-01-05" not in {cell_text(value) for value in master["Qual일정"]}
    assert reopened["summary"]["total"] == 1, reopened["summary"]
    assert reopened["result"] == {
        "kind": "warning",
        "text": "공통 대장에서 빠진 호기 1대(EQ-02)에 방금 고친 것은 버렸습니다" + UNDO_GONE,
    }


@pytest.mark.parametrize("kind", ["shift", "set", "paste"])
def test_a_press_over_a_removed_unit_still_lands_on_the_others(world: Any, kind: str) -> None:  # noqa: F811
    """여러 줄을 함께 고친 누름에 남이 지운 호기가 섞였으면 그 줄만 버린다 — 남은 줄은 제 값을
    받는다."""
    app, repository = world
    pair, draft_id = _assumption(app, repository, _cell("EQ-02", "시나리오 메모", "당겨 봄"))
    _their_master(
        repository, OPERATIONS, lambda master, downtime: _without(master, downtime, "EQ-01")
    )
    _their_unit(repository, OPERATIONS, "EQ-01")
    ids = ["s:EQ-01", "s:EQ-02"]
    presses: dict[str, dict[str, Any]] = {
        "shift": {"op": "shift", "ids": ids, "days": 7},
        "set": {"op": "set", "ids": ids, "col": "Qual일정", "text": "2026-08-28"},
        "paste": {
            "op": "paste",
            "ids": ids,
            "cols": ["Qual일정"],
            "rows": [["2027-01-05"], ["2026-08-28"]],
        },
    }
    reopened = _ops(app, draft_id, pair, presses[kind])[REOPENED_ANSWER]
    assert _day("EQ-02", "Qual일정") == "2026-08-28"
    # 그 사이 새로 등록된 같은 이름의 호기는 저장본 그대로다.
    assert _day("EQ-01", "Qual일정") == cell_text(_saved("EQ-01", "Qual일정"))
    assert reopened["result"]["text"].endswith(
        "칸 바뀜 · 공통 대장에서 빠진 호기 1대(EQ-01)에 방금 고친 것은 버렸습니다" + UNDO_GONE
    ), reopened["result"]


# ---------------------------------------------------------------- 그 누름이 남았다는 말
@pytest.mark.parametrize("edited", [False, True])
def test_the_cell_laid_by_the_press_is_told_next_to_the_carried_count(
    world: Any,  # noqa: F811
    edited: bool,
) -> None:
    """알림의 수는 고치던 편집만 센다 — 방금 친 칸도 얹었으면 결과 글이 그것을 말해, 화면의 「저장
    전 변경」 수가 하나 더 많은 까닭이 보인다."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    if edited:
        _ops(app, draft_id, None, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    press = _cell("EQ-02", "Qual일정", "2026-09-02")
    reopened = _ops(app, draft_id, None, press)[REOPENED_ANSWER]
    assert reopened["summary"]["total"] == 1 + edited, reopened["summary"]
    assert reopened["result"]["kind"] == "success"
    if edited:
        assert "일정 편집 1건은 다시 얹었습니다" in reopened["noticeShort"]
        assert reopened["result"]["text"] == "방금 고친 칸도 얹었습니다" + UNDO_GONE
    else:
        assert not reopened["notice"]
        assert reopened["result"]["text"] == (
            "다른 사용자가 공통 대장 r2를 저장해 최신 저장본으로 다시 열었습니다 · 방금 고친 칸도 "
            "얹었습니다"
        )


def test_a_table_with_loaded_rows_still_tells_the_emptied_undo(world: Any) -> None:  # noqa: F811
    """호기를 불러 둔 표(늘 쓰는 꼴)는 다시 연 답을 불러온 목록으로 한 번 더 짓는다 — 그래도 한 번만
    싣는 「되돌리기를 비웠습니다」 가 사라지지 않는다."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    path = f"/equipment/drafts/{draft_id}/load"
    assert _call(app, "POST", path, {"kind": "all"})[0] == 200
    _ops(app, draft_id, None, _cell("EQ-01", "Qual일정", "2026-09-01"))
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    press = _cell("EQ-02", "Qual일정", "2026-09-02")
    reopened = _ops(app, draft_id, None, press)[REOPENED_ANSWER]
    assert len(reopened["grid"]["rows"]) == 2
    assert reopened["result"]["text"] == "방금 고친 칸도 얹었습니다" + UNDO_GONE


def test_a_press_that_changed_nothing_is_not_told_as_laid(world: Any) -> None:  # noqa: F811
    """저장본과 같은 값을 친 누름은 얹은 것이 없다 — 다시 열었다는 안내만 선다."""
    app, repository = world
    draft_id = str(_open(app, None)["draft_id"])
    _their_save(repository, OPERATIONS, "담당자", "B 담당")
    press = _cell("EQ-02", "Qual일정", cell_text(_saved("EQ-02", "Qual일정")))
    reopened = _ops(app, draft_id, None, press)[REOPENED_ANSWER]
    assert reopened["summary"]["pending"] == 0
    assert reopened["result"]["text"].endswith("최신 저장본으로 다시 열었습니다")
