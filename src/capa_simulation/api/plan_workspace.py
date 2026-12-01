# Purpose: 생산 계획 화면의 서버 편집본(적용한 표 · 붙여넣기 대기 · 가상 제품)을 든다.

"""생산 계획 편집본(결정 7 — 저장 안 한 편집본은 서버가 「편집본 번호」 뒤에 든다).

지금 앱은 세션 칸 `active_scenario`(편집 대상 표 14장 + 내용 토큰) · 붙여넣기 대기 표
(`pkg_plan_staged_paste`) · 가상 제품 목록(`session_virtual_products`)을 세션이 든다. 새 서버는 같은
것을 브라우저 탭마다 번호 하나(`ws`) 뒤에 든다.

- **열쇠**는 (사람, 브라우저 탭, 올린 리비전)이다(`api.drafts.DraftKey` — 갈래 `scenario`). 같은
  열쇠로 다시 열면 같은 편집본을 돌려준다(새로고침 · 화면 다시 열기). 같은 사람 · 탭이 다른 리비전을
  열면 옛 편집본은 버린다 — 지금 앱이 리비전을 불러오면 편집본을 새로 짓는 것과 같다
  (`scenario_state.reset_active_scenario`). 다만 옛 편집본에 저장하지 않은 편집(적용 · 붙여넣기
  대기 · 가상 제품)이 있으면 조용히 버리지 않고 409 로 거절한다 — 지금 앱은 「변경을 버리고
  불러오기」 확인을 받아야 불러온다. 화면은 그 확인 뒤 `scenario_save` 의 버리기 창구로 먼저
  비운다.
- **표 갈아 끼우기**는 지금 함수 `scenario_state.replace_month_range`(월 구간만) 그대로이고, 새 내용
  토큰 · 옛 편집본 칸 걷기도 `apply_month_updates` · `apply_table_updates` 와 같은 차례다. 다만 세션
  칸(`st.session_state`)에 쓰지 않고 이 편집본에 쓴다 — 두 함수의 몸 가운데 세션에 쓰는 한 줄만 뺀
  꼴이다(`tests/test_web_production_plan.py` 가 같은 입력으로 두 길의 표를 맞댄다).
- **판(`epoch`)** 은 내용이 바뀔 때마다 하나 오른다(적용 · 붙여넣기 적용 · 가상 제품 등록). 쓰기
  창구는 화면이 본 판을 `expected_epoch` 로 실어 오고, 다르면 거절한다(지금 앱 `_still_drawn`).
- 메모리 한 벌(한 프로세스 전제 — 일꾼 1). 서버가 다시 서면 비워진다(지금 세션과 같음). 만료 ·
  잠금 칸은 아직 없다(R4 — 편집 화면은 잠금 없이 「나중 저장 거절」).
"""

from __future__ import annotations

import threading
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

from capa_simulation.api.drafts import DraftHandles, DraftKey

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.calc_entry import CalcSource

# 붙여넣기 대기 표 이름 · 그리드 초안 이름 — 지금 화면 `STAGED_NAMES` · `DRAFT_NAMES` 와 같은 글.
STAGED_NAME: Final = "PKG PLAN 붙여넣기"
# 다른 리비전의 저장 안 한 편집본을 쥔 탭이 확인 없이 새 리비전 편집본을 열 때.
UNSAVED_ELSEWHERE_TEXT: Final = (
    "저장하지 않은 생산 계획 편집이 다른 리비전에 남아 있습니다 — 사이드바 시나리오 칸에서 "
    "「변경을 버리고 불러오기」 를 체크한 뒤 다시 불러오세요."
)


class WorkspaceError(Exception):
    """편집본 창구가 그대로 상태 코드 · 짧은 글로 내는 거절."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


@dataclass
class PlanWorkspace:
    """편집본 알맹이 — 번호 뒤에 서버가 드는 것."""

    ws_id: str
    key: DraftKey
    base: CalcSource
    # 지금 앱 `ActiveScenario` 꼴(reference_version · revision · content_token · tables).
    active: dict[str, Any]
    # 불러올 때 본 그 시나리오의 최신 리비전 id — 신규 리비전 저장의 대조 값(지금
    # `seen_latest_revision_id`).
    seen_latest: str | None
    staged: pd.DataFrame | None = None
    staged_period: tuple[int, int] | None = None
    virtual: list[Any] = field(default_factory=list)
    epoch: int = 0
    lock: threading.RLock = field(default_factory=threading.RLock)

    @property
    def content_token(self) -> str:
        return str(self.active["content_token"])

    @property
    def unsaved(self) -> bool:
        """적용한 편집이 있나 — 내용 토큰이 리비전 그대로(`pristine-…`)가 아니면 참."""
        from capa_simulation.scenario_state import is_pristine_content_token

        return not is_pristine_content_token(self.content_token)

    @property
    def dirty(self) -> bool:
        """버리면 사라지는 것이 있나 — 적용한 편집 · 붙여넣기 대기 · 가상 제품."""
        return self.unsaved or self.staged is not None or bool(self.virtual)

    def changed_tables(self) -> set[str]:
        """리비전 표에서 갈아 끼운 표 이름(갈지 않은 표는 리비전 프레임 그대로다)."""
        base_tables = self.base.active["tables"]
        return {
            name
            for name, frame in self.active["tables"].items()
            if base_tables.get(name) is not frame
        }

    def summary(self) -> dict[str, Any]:
        """창구 응답의 `ws` 꼬리 — 화면이 자기가 그린 판 · 토큰과 견준다(`screens-edit.md` 1-5)."""
        return {
            "ws": self.ws_id,
            "epoch": self.epoch,
            "content_token": self.content_token,
            "revision_id": self.base.revision_id,
            "revision_no": self.base.revision_no,
            "scenario_id": self.base.scenario_id,
            "scenario_name": self.base.scenario_name,
            "unsaved": self.unsaved,
            "staged": self.staged is not None,
            "virtual_products": len(self.virtual),
        }


def _retire_edit_cell(previous: Mapping[str, Any], database: str) -> None:
    """갈아 끼워지는 편집본의 전체 기간 결과 칸 하나를 걷는다 —
    `scenario_state._retire_edit_cell` 와 같은 일(선언은 세션이 아니라 그 DB 의 지금 판으로
    접는다)."""
    from capa_simulation.persistence.cache import load_global_route_load_exceptions
    from capa_simulation.scenario_state import is_pristine_content_token
    from capa_simulation.services.simulation_cache import (
        full_scenario_cache_key,
        retire_full_capacity_outcome,
    )

    old_token = previous.get("content_token")
    old_version = previous.get("reference_version")
    if not (isinstance(old_token, str) and isinstance(old_version, int)):
        return
    if is_pristine_content_token(old_token):
        return
    declaration = load_global_route_load_exceptions(database).declaration
    retire_full_capacity_outcome(
        full_scenario_cache_key(old_version, old_token, route_exceptions=declaration)
    )


def month_updates(
    item: PlanWorkspace, replacements: Mapping[str, pd.DataFrame], start: int, end: int
) -> None:
    """`scenario_state.apply_month_updates` 와 같은 갈아 끼우기 — 세션 대신 이 편집본에 쓴다."""
    from capa_simulation.scenario_state import replace_month_range

    previous = item.active
    tables = dict(previous["tables"])
    for name, replacement in replacements.items():
        if name not in tables:
            raise KeyError(f"활성 시나리오 테이블이 없습니다: {name}")
        tables[name] = replace_month_range(tables[name], replacement, start, end, name)
    _publish(item, tables)


def table_updates(item: PlanWorkspace, replacements: Mapping[str, pd.DataFrame]) -> None:
    """`scenario_state.apply_table_updates` 와 같은 통째 갈아 끼우기 — 세션 대신 편집본에."""
    previous = item.active
    tables = dict(previous["tables"])
    for name, replacement in replacements.items():
        if name not in tables:
            raise KeyError(f"활성 시나리오 테이블이 없습니다: {name}")
        tables[name] = replacement.reset_index(drop=True)
    _publish(item, tables)


def _publish(item: PlanWorkspace, tables: dict[str, pd.DataFrame]) -> None:
    """표를 다 갈아 끼운 뒤 새 내용 토큰을 낸다(막히면 — 위에서 예외 — 아무 칸도 걷지 않는다)."""
    previous = item.active
    _retire_edit_cell(previous, item.base.database)
    item.active = {
        "reference_version": previous["reference_version"],
        "revision": int(previous["revision"]) + 1,
        "content_token": uuid.uuid4().hex,
        "tables": tables,
    }
    item.epoch += 1


class WorkspaceBook:
    """편집본 한 벌(메모리 — 한 프로세스 전제)."""

    def __init__(self) -> None:
        self.handles = DraftHandles()
        self._lock = threading.Lock()
        self._items: dict[str, PlanWorkspace] = {}
        # (사람, 브라우저 탭) → 지금 그 탭의 편집본 번호.
        self._slots: dict[tuple[str, str], str] = {}

    def open(
        self,
        user: str,
        tab: str,
        base: CalcSource,
        seen_latest: str | None,
        *,
        discard: bool = False,
    ) -> PlanWorkspace:
        """그 리비전의 편집본 — 있으면 그것, 없으면 리비전 표 그대로 새로 짓는다. 그 탭이 다른
        리비전의 저장 안 한 편집본을 쥐고 있으면 `discard` 없이는 거절한다(조용히 버리지 않는다)."""
        key = DraftKey(user=user, tab=tab, family="scenario", target=f"plan:{base.revision_id}")
        with self._lock:
            previous = self._slots.get((user, tab))
            held = self._items.get(previous) if previous is not None else None
            if (
                held is not None
                and held.base.revision_id != base.revision_id
                and held.dirty
                and not discard
            ):
                raise WorkspaceError(409, "unsaved_elsewhere", UNSAVED_ELSEWHERE_TEXT)
            handle = self.handles.open(key, base=base.revision_id, now=time.time())
            if previous is not None and previous != handle.draft_id:
                self.handles.close(previous, user=user)
                self._items.pop(previous, None)
            self._slots[(user, tab)] = handle.draft_id
            known = self._items.get(handle.draft_id)
            if known is not None:
                return known
            made = PlanWorkspace(
                ws_id=handle.draft_id,
                key=key,
                base=base,
                active=dict(base.active),
                seen_latest=seen_latest,
            )
            self._items[handle.draft_id] = made
            return made

    def slot_item(self, user: str, tab: str) -> PlanWorkspace | None:
        """그 사람 · 탭이 지금 쥔 편집본(없으면 None) — 열지 않는다."""
        with self._lock:
            ws_id = self._slots.get((user, tab))
            return self._items.get(ws_id) if ws_id is not None else None

    def get(self, ws_id: str, user: str) -> PlanWorkspace:
        handle = self.handles.get(ws_id, user=user)
        with self._lock:
            found = self._items.get(ws_id) if handle is not None else None
        if found is None:
            raise WorkspaceError(404, "ws_not_found", "그 편집본을 찾지 못했습니다.")
        return found

    def close(self, ws_id: str, user: str) -> None:
        with self._lock:
            if self.handles.close(ws_id, user=user):
                self._items.pop(ws_id, None)
                for slot, known in list(self._slots.items()):
                    if known == ws_id:
                        del self._slots[slot]

    def clear(self) -> None:
        """시험 · 다시 세움 — 모두 비운다."""
        with self._lock:
            self.handles = DraftHandles()
            self._items.clear()
            self._slots.clear()


BOOK: Final = WorkspaceBook()


def latest_revision_id(database: str, scenario_id: str) -> str | None:
    """그 시나리오의 지금 최신 리비전 id(저장소에 묻는다 — 저장 대조 값)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    listed = get_scenario_repository(database).list_scenarios(include_archived=True)
    found = next((item for item in listed if item.scenario_id == scenario_id), None)
    return None if found is None else str(found.active_revision_id)
