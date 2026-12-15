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
    _cell,
    _clone,
    _forget,
    _open,
    _ops,
    _pair,
    _their_save,
    world,  # noqa: F401 — 픽스처를 이 모듈에 들인다
)
from test_web_equipment_schedule_carry import _day, _held, _their_master

from capa_simulation.api.equipment_drafts import REOPENED_ANSWER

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
