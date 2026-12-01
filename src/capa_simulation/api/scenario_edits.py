# Purpose: 서버가 드는 시나리오 편집본(결정 7 — 적용한 편집 표)을 사람 · 탭 · 리비전마다 든다.

"""시나리오 편집본 — 지금 앱 세션 칸 `active_scenario`(편집 14표 + 내용 토큰)의 서버 자리.

지금 앱은 「변경사항 적용」 · 붙여넣기 적용 · STEP 추가 · 삭제가 세션의 활성 시나리오 표를 통째로
갈아 끼우고 새 내용 토큰을 낸다(`scenario_state.apply_month_updates`). 그 함수는 세션 칸에 쓰므로
새 서버는 같은 순수 조각(`scenario_state.replace_month_range`)으로 표를 갈고 같은 꼴의 dict 를 든다.

- **열쇠**는 (사람, 브라우저 탭, 리비전) — 손잡이는 `api.drafts.DraftHandles` 의 갈래 `scenario`
  번호다. 같은 열쇠면 같은 번호 · 같은 편집본이다(새로고침 · 탭 다시 열기). 남의 번호는 없는 것과
  같다. 리비전을 바꿔 열면 다른 열쇠라 앞 리비전 편집본은 그대로 메모리에 남는다 — 지금 앱처럼
  불러오기가 버리는 것은 「변경을 버리고 불러오기」 확인 뒤의 버리기 창구(`api.scenario_save`)다.
  신규 리비전 저장은 이 편집본과 생산 계획 편집본을 한 리비전에 함께 싣는다.
- **처음 열 때**는 리비전 표를 그대로 함께 쓴다(편집 없는 토큰 `pristine-<버전>` — 계산 칸이
  리비전과 같은 칸을 쓴다). 표를 갈면 그 표만 새 프레임이고 토큰은 새 uuid 다(지금
  `_new_content_token`).
- **계산 대상**으로는 `source=draft:<번호>` 가 이 편집본이다(`as_source`) — 리비전의 `CalcSource` 에
  활성 dict 만 바꿔 낀다.
- 메모리 한 벌(한 프로세스 전제 — 일꾼 1). 서버가 다시 서면 비워진다(지금 세션과 같음).
"""

from __future__ import annotations

import dataclasses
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


@dataclass
class ScenarioEdit:
    """편집본 하나 — 바탕 리비전 입력 한 벌과 지금 활성 dict(지금 앱 `ActiveScenario` 꼴)."""

    edit_id: str
    user: str
    base: CalcSource
    active: dict[str, Any]
    # 표를 갈 때마다 +1(화면이 늦게 온 응답을 가리는 값 · 「적용 n번」).
    epoch: int = 0
    # 갈아 낀 표 이름(편집 없는 리비전과 다른 표).
    changed: set[str] = field(default_factory=set)
    lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def content_token(self) -> str:
        return str(self.active["content_token"])

    @property
    def revision_id(self) -> str:
        return self.base.revision_id


class ScenarioEdits:
    """편집본 한 벌(메모리)."""

    def __init__(self) -> None:
        self.handles = DraftHandles()
        self._lock = threading.Lock()
        self._edits: dict[str, ScenarioEdit] = {}

    def open(self, base: CalcSource, *, user: str, tab: str) -> ScenarioEdit:
        """그 열쇠의 편집본 — 없으면 리비전 표로 새로 연다."""
        key = DraftKey(user=user, tab=tab, family="scenario", target=base.revision_id)
        with self._lock:
            handle = self.handles.open(key, base=base.revision_id, now=time.time())
            known = self._edits.get(handle.draft_id)
            if known is not None:
                return known
            active = {**base.active, "tables": dict(base.active["tables"])}
            made = ScenarioEdit(handle.draft_id, user, base, active)
            self._edits[handle.draft_id] = made
            return made

    def held(self, *, user: str, tab: str) -> list[ScenarioEdit]:
        """그 사람 · 탭이 쥔 편집본 모두(리비전마다 하나) — 열지 않는다."""
        with self._lock:
            edits = list(self._edits.values())
        return [
            edit
            for edit in edits
            if (handle := self.handles.get(edit.edit_id, user=user)) is not None
            and handle.key.tab == tab
        ]

    def find(self, *, user: str, tab: str, revision_id: str) -> ScenarioEdit | None:
        """그 사람 · 탭 · 리비전의 편집본(없으면 None) — 열지 않는다."""
        return next(
            (edit for edit in self.held(user=user, tab=tab) if edit.revision_id == revision_id),
            None,
        )

    def drop(self, edit_id: str, *, user: str) -> bool:
        """편집본을 버린다(저장 · 「변경을 버리고 불러오기」 뒤)."""
        with self._lock:
            if not self.handles.close(edit_id, user=user):
                return False
            self._edits.pop(edit_id, None)
            return True

    def get(self, edit_id: str, *, user: str) -> ScenarioEdit | None:
        handle = self.handles.get(edit_id, user=user)
        if handle is None:
            return None
        with self._lock:
            return self._edits.get(edit_id)

    def clear(self) -> None:
        """시험 · 다시 세움 — 모두 비운다."""
        with self._lock:
            self.handles = DraftHandles()
            self._edits.clear()


EDITS: Final = ScenarioEdits()


def request_who() -> tuple[str, str]:
    """요청 신원 칸의 (사람, 브라우저 탭). 통합인증 꺼짐 개발 길은 사람이 빈 글이다."""
    from capa_simulation.auth import request_context

    held = request_context.current()
    user = held.identity.loginid if held is not None and held.identity is not None else ""
    tab = (held.tab if held is not None else None) or "-"
    return user, tab


def replace_months(
    edit: ScenarioEdit, replacements: Mapping[str, pd.DataFrame], start: int, end: int
) -> str:
    """고른 표의 그 기간 행만 갈아 끼우고 새 내용 토큰을 낸다(`apply_month_updates` 와 같은 꼴 —
    세션에 쓰지 않는다). 갈다 막히면(`ValueError` · `KeyError`) 아무 표도 바꾸지 않는다. 부르는 쪽이
    `edit.lock` 을 쥔다."""
    from capa_simulation.scenario_state import replace_month_range

    tables = dict(edit.active["tables"])
    for table_name, replacement in replacements.items():
        if table_name not in tables:
            raise KeyError(f"활성 시나리오 테이블이 없습니다: {table_name}")
        tables[table_name] = replace_month_range(
            tables[table_name], replacement, start, end, table_name
        )
    edit.active = {
        "reference_version": edit.active["reference_version"],
        "revision": int(edit.active["revision"]) + 1,
        "content_token": uuid.uuid4().hex,
        "tables": tables,
    }
    edit.changed |= set(replacements)
    edit.epoch += 1
    return edit.content_token


def as_source(edit: ScenarioEdit) -> CalcSource:
    """이 편집본을 계산 입력 한 벌로 — 리비전 입력에 활성 dict 만 바꿔 낀다(`draft:<번호>`)."""
    from capa_simulation.api.calc_entry import SourceRef

    return dataclasses.replace(
        edit.base, source=SourceRef("draft", edit.edit_id), active=dict(edit.active)
    )
