# Purpose: 생산 계획 창구의 편집본 이름(BOOK · 판 · 갈아 끼우기)을 시나리오 편집본 하나에 잇는다.

"""생산 계획 편집본 — 결정 7(저장 안 한 편집본은 서버가 「편집본 번호」 뒤에 든다).

지금 앱은 생산 계획 적용 · 붙여넣기 대기 · 가상 제품이 기준 정보 적용과 **같은 세션 칸**
(`active_scenario` · `pkg_plan_staged_paste` · `session_virtual_products`)에 쌓인다. 새 서버도 같은
꼴로 탭마다 편집본 하나(`api.scenario_edits` — 기준 정보와 함께 쓰는 한 벌)를 든다. 이 모듈은 생산
계획 창구가 부르던 이름(`BOOK` · `PlanWorkspace` · `month_updates` · `table_updates`)을 그 한 벌에
잇는다.

- **열쇠**는 (사람, 브라우저 탭)이고 편집본은 리비전 하나 위에 선다. 같은 탭이 다른 리비전을 열면
  저장하지 않은 편집(적용 · 붙여넣기 대기 · 가상 제품)이 없을 때만 옛 편집본을 버린다 — 있으면 409
  (`unsaved_elsewhere`). 화면은 「변경을 버리고 불러오기」 확인 뒤 `scenario_save` 의 버리기 창구로
  먼저 비운다.
- **표 갈아 끼우기**는 지금 함수 `scenario_state.replace_month_range`(월 구간만) 그대로이고, 새 내용
  토큰 · 옛 편집본 칸 걷기도 `apply_month_updates` · `apply_table_updates` 와 같은 차례다
  (`tests/test_web_production_plan.py` 가 같은 입력으로 두 길의 표를 맞댄다).
- **판(`epoch`)** 은 내용이 바뀔 때마다 하나 오른다 — 기준 정보 적용도 같은 판을 올린다(한
  벌이므로). 쓰기 창구는 화면이 본 판을 `expected_epoch` 로 실어 오고, 다르면 거절한다(지금 앱
  `_still_drawn`).
- 만료는 탭 시계(`api.draft_life` — 마지막 고침 뒤 정한 시간)가 맡는다. 잠금 칸은 없다(R4 — 편집
  화면은 잠금 없이 「나중 저장 거절」).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Final

from capa_simulation.api import scenario_edits
from capa_simulation.api.drafts import DraftKey
from capa_simulation.api.scenario_edits import (
    STAGED_NAME,
    UNSAVED_ELSEWHERE_TEXT,
    DraftError,
    ScenarioEdit,
    latest_revision_id,
)

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.calc_entry import CalcSource

__all__ = [
    "BOOK",
    "SCREEN",
    "STAGED_NAME",
    "UNSAVED_ELSEWHERE_TEXT",
    "DraftKey",
    "PlanWorkspace",
    "WorkspaceError",
    "latest_revision_id",
    "month_updates",
    "table_updates",
]

# 생산 계획 편집본 = 시나리오 편집본 하나(옛 이름).
PlanWorkspace = ScenarioEdit
WorkspaceError = DraftError
# 생산 계획 화면이 다른 화면의 적용을 가르는 이름(`ScenarioEdit.other_change`).
SCREEN: Final = "plan"


def month_updates(
    item: PlanWorkspace, replacements: Mapping[str, pd.DataFrame], start: int, end: int
) -> None:
    """`scenario_state.apply_month_updates` 와 같은 갈아 끼우기 — 세션 대신 이 편집본에 쓴다."""
    scenario_edits.replace_months(item, replacements, start, end)
    item.mark_seen(SCREEN)


def table_updates(item: PlanWorkspace, replacements: Mapping[str, pd.DataFrame]) -> None:
    """`scenario_state.apply_table_updates` 와 같은 통째 갈아 끼우기 — 세션 대신 편집본에."""
    scenario_edits.replace_tables(item, replacements)
    item.mark_seen(SCREEN)


class WorkspaceBook:
    """생산 계획 창구가 보는 편집본 장부 — 시나리오 편집본 한 벌(`scenario_edits.EDITS`)의 창."""

    def open(
        self,
        user: str,
        tab: str,
        base: CalcSource,
        seen_latest: str | None,
        *,
        discard: bool = False,
    ) -> PlanWorkspace:
        return scenario_edits.EDITS.open(
            base, user=user, tab=tab, seen_latest=seen_latest, discard=discard
        )

    def slot_item(self, user: str, tab: str) -> PlanWorkspace | None:
        """그 사람 · 탭이 지금 쥔 편집본(없으면 None) — 열지 않는다."""
        return scenario_edits.EDITS.slot(user, tab)

    def get(self, ws_id: str, user: str, tab: str | None = None) -> PlanWorkspace:
        """번호로 꺼낸다 — 남의 번호 · 다른 탭의 번호(탭 머리를 실은 요청)는 404."""
        found = scenario_edits.EDITS.get(ws_id, user=user, tab=tab)
        if found is None:
            raise WorkspaceError(404, "ws_not_found", scenario_edits.NOT_FOUND_TEXT)
        return found

    def close(self, ws_id: str, user: str) -> None:
        scenario_edits.EDITS.drop(ws_id, user=user)

    def clear(self) -> None:
        """시험 · 다시 세움 — 모두 비운다."""
        scenario_edits.EDITS.clear()


BOOK: Final = WorkspaceBook()
