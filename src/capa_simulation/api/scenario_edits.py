# Purpose: 서버가 드는 시나리오 편집본 하나(기준 정보 · 생산 계획이 함께 씀)를 사람 · 탭마다 든다.

"""시나리오 편집본 하나 — 지금 앱 세션 칸 `active_scenario`(편집 14표 + 내용 토큰)의 서버 자리.

지금 앱은 기준 정보 「변경사항 적용」 · 붙여넣기 · STEP 추가 · 삭제와 생산 계획 적용 · 수율
붙여넣기 · 가상 제품 등록이 **같은 세션 칸 하나**의 표를 차례로 갈아 끼우고 새 내용 토큰을 낸다
(`scenario_state.apply_month_updates` · `apply_table_updates`). 그래서 두 화면이 같은 표를 고쳐도
나중 적용이 앞 적용 결과 위에 쌓이고, 모든 계산 화면(HOME · 산출 결과 …)이 저장 전에도 그 표로
계산한다. 새 서버도 같은 꼴로 편집본을 **탭마다 하나** 든다.

- **열쇠**는 (사람, 브라우저 탭)이고 편집본은 리비전 하나 위에 선다(`api.drafts.DraftHandles` 의
  갈래 `scenario` 번호). 같은 탭이 같은 리비전을 다시 열면 같은 편집본이다(새로고침 · 화면 다시
  열기). 다른 리비전을 열면 저장 안 한 것이 없을 때만 옛 편집본을 버리고 새로 짓는다 — 있으면 409
  (`unsaved_elsewhere`)로 거절한다(지금 앱은 「변경을 버리고 불러오기」 확인 뒤에만 불러온다 —
  화면은 그 확인 뒤 `api.scenario_save` 의 버리기 창구를 먼저 부른다).
- **번호는 하나**다. 생산 계획 창구 경로의 `ws` · 기준 정보 응답의 `edit_id` · 계산 대상 질의
  `source=draft:<번호>` 가 모두 이 번호다. 남의 번호는 없는 것과 같고, 탭 머리(`X-Capa-Tab`)를 실은
  요청이면 그 탭의 번호여야 한다(탭마다 섞이지 않게). 탭 머리를 싣지 못하는 내려받기
  (`<a download>`)는 사람만 견준다.
- **처음 열 때**는 리비전 표를 그대로 함께 쓴다(편집 없는 토큰 `pristine-<버전>` — 계산 칸이
  리비전과 같은 칸을 쓴다). 표를 갈면 그 표만 새 프레임이고 토큰은 새 uuid 다(지금
  `_new_content_token`). 갈아 끼울 때 옛 편집 토큰의 전체 기간 칸을 걷는다(`_retire_edit_cell`).
  갈아 끼운 결과가 리비전과 같은 줄이면(적용 되돌리기 등) 처음 연 때로 돌아간다(`publish`).
- **판(`epoch`)** 은 내용이 바뀔 때마다 하나 오른다(어느 화면의 적용이든). 생산 계획 쓰기는 화면이
  본 판을 싣고, 다르면 거절한다(지금 `_still_drawn`).
- **계산 대상**으로는 `source=draft:<번호>` 가 이 편집본이다(`as_source`) — 리비전의 `CalcSource` 에
  활성 dict 만 바꿔 낀다.
- 편집본을 버리면(저장 · 「변경을 버리고 불러오기」 · 다른 리비전) 화면 모듈이 단 뒷정리
  (`FORGET_HOOKS` — 그 편집본에 걸린 편집 표 초안)를 함께 부른다.
- **불러올 때 본 최신**(신규 리비전 저장의 대조 값 — 규칙 5장 25, 지금 `SEEN_LATEST_REVISION_KEY`)은
  탭이 리비전을 **불러오는 자리에서만** 적는다(`note_loaded` — 첫 상태 · 불러오기 확인 · 복제 · 등록
  · 저장). 첫 상태(껍데기 질의 `resume`)는 탭마다 한 번이다 — 화면은 리비전을 세우기 전에만
  싣는다(다시 실으면 그때 최신을 본 것으로 적는다). 적은 값은 그 탭이 선 리비전에 묶여, 다른
  리비전을 가리키는 요청에는 없는 것과 같다(`seen_for`). 편집본을 처음 지을 때 이 값을 싣고, 모르면
  비운 채로 둬 저장이 `SEEN_MISSING_TEXT` 로 막힌다 — 저장하는 순간 저장소에 물어 채우면 낡은 탭 ·
  같은 누름의 둘째 요청이 남의 저장(제 첫 저장)을 말없이 되돌린다. 표지가 하나도 없는 탭(서버가 다시
  섰다 · 오래되어 잊음 · 수명이 그 탭의 시나리오 편집을 버림 — `forget_load`)은 그 리비전이 지금
  최신이어도 채우지 않는다 — 화면에 남은 편집 값은 서버에 없어, 채우면 보이는 편집 없이 저장이
  선다(지금 앱은 서버가 다시 서면 세션이 처음부터다). 시나리오 복제도 같은 판정으로 막는다
  (`scenario_save.load_forgotten`).
- 메모리 한 벌(한 프로세스 전제 — 일꾼 1). 서버가 다시 서면 비워진다(지금 세션과 같음).
"""

from __future__ import annotations

import dataclasses
import threading
import time
import uuid
from collections import OrderedDict
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

from capa_simulation.api.calc_entry import SourceError
from capa_simulation.api.drafts import DraftHandles, DraftKey

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.calc_entry import CalcSource

# 붙여넣기 대기 표 이름 — 지금 생산 계획 화면 `STAGED_NAMES` 와 같은 글.
STAGED_NAME: Final = "PKG PLAN 붙여넣기"
# 다른 리비전의 저장 안 한 편집본을 쥔 탭이 확인 없이 새 리비전 편집본을 열 때.
UNSAVED_ELSEWHERE_TEXT: Final = (
    "저장하지 않은 시나리오 편집이 다른 리비전에 남아 있습니다 — 사이드바 시나리오 칸에서 "
    "「변경을 버리고 불러오기」 를 체크한 뒤 다시 불러오세요."
)
NOT_FOUND_TEXT: Final = "그 편집본을 찾지 못했습니다."
# 탭 머리가 없는 요청(내려받기)의 탭 값 — `request_who` 가 빈 머리를 이 글로 둔다.
NO_TAB: Final = "-"
# 「불러올 때 본 최신」 을 드는 탭 수 — 넘치면 오래 불러오지 않은 탭부터 잊는다(그 탭의 저장은
# `SEEN_MISSING_TEXT` 로 막힌다).
LOAD_NOTE_LIMIT: Final = 4096
# 신규 리비전 저장의 대조 값(본 최신)을 모를 때의 거절(시나리오 복제도 같은 글) — 그 탭의 불러오기
# 표지가 없다(서버가 다시 섰다 · 오래되어 잊음 · 수명이 편집을 버림 · 탭 머리 없는 요청) · 그 탭이
# 그 리비전에 서 있지 않다(창 밖에 다시 보낸 누름). 글은 어느 갈래에도 참인 것만 말한다(서버가
# 다시 섰는지는 모른다). 화면은 이 글을 그대로 띄운다(지금 앱 `write_guard.SEEN_MISSING_MESSAGE` 는
# 앱이 다시 불러온 회차 글이라 새 서버는 이 글을 쓴다).
SEEN_MISSING_TEXT: Final = (
    "이 탭이 불러온 기록이 서버에 없습니다 — 변경을 버리고 다시 불러온 뒤 편집 · 저장하세요."
)


@dataclass(frozen=True)
class LoadNote:
    """탭이 리비전을 불러온 때 — 그 리비전과, 그때 본 그 시나리오의 최신 리비전 id."""

    revision_id: str
    scenario_id: str
    seen_latest: str


class DraftError(SourceError):
    """편집본 창구가 그대로 상태 코드 · 짧은 글로 내는 거절(계산 대상 거절과 같은 꼴)."""


@dataclass
class ScenarioEdit:
    """편집본 하나 — 바탕 리비전 입력 한 벌과 지금 활성 dict(지금 앱 `ActiveScenario` 꼴) +
    생산 계획 화면 칸(붙여넣기 대기 · 가상 제품 · 불러올 때 본 최신 리비전)."""

    edit_id: str
    user: str
    tab: str
    base: CalcSource
    active: dict[str, Any]
    # 불러올 때 본 그 시나리오의 최신 리비전 id — 신규 리비전 저장의 대조 값(지금
    # `seen_latest_revision_id`). 지을 때 그 탭의 불러오기 표지(`seen_for`)에서 싣고, 모르면 None
    # (저장은 `SEEN_MISSING_TEXT` 로 막힌다).
    seen_latest: str | None = None
    # 내용이 바뀔 때마다 +1(화면이 늦게 온 응답 · 낡은 누름을 가리는 값).
    epoch: int = 0
    staged: pd.DataFrame | None = None
    staged_period: tuple[int, int] | None = None
    virtual: list[Any] = field(default_factory=list)
    # 화면마다 마지막으로 본 내용 토큰 — 다른 화면의 적용을 가른다(지금 `OWN_CHANGE_KEY` +
    # `only_revision_changed`).
    seen_by: dict[str, str] = field(default_factory=dict)
    lock: threading.RLock = field(default_factory=threading.RLock)

    @property
    def content_token(self) -> str:
        return str(self.active["content_token"])

    @property
    def revision_id(self) -> str:
        return self.base.revision_id

    @property
    def ws_id(self) -> str:
        """생산 계획 창구 경로의 번호 — 편집본 번호와 같다."""
        return self.edit_id

    @property
    def key(self) -> DraftKey:
        return DraftKey(user=self.user, tab=self.tab, family="scenario", target=self.revision_id)

    @property
    def changed(self) -> set[str]:
        """리비전 표에서 갈아 끼운 표 이름(갈지 않은 표는 리비전 프레임 그대로다)."""
        base_tables = self.base.active["tables"]
        return {
            name
            for name, frame in self.active["tables"].items()
            if base_tables.get(name) is not frame
        }

    def changed_tables(self) -> set[str]:
        return self.changed

    @property
    def unsaved(self) -> bool:
        """적용한 편집이 있나 — 내용 토큰이 리비전 그대로(`pristine-…`)가 아니면 참."""
        from capa_simulation.scenario_state import is_pristine_content_token

        return not is_pristine_content_token(self.content_token)

    @property
    def dirty(self) -> bool:
        """버리면 사라지는 것이 있나 — 적용한 편집 · 붙여넣기 대기 · 가상 제품."""
        return self.unsaved or self.staged is not None or bool(self.virtual)

    def summary(self) -> dict[str, Any]:
        """생산 계획 창구 응답의 `ws` 꼬리 — 화면이 자기가 그린 판 · 토큰과 견준다."""
        return {
            "ws": self.edit_id,
            "epoch": self.epoch,
            "content_token": self.content_token,
            "revision_id": self.base.revision_id,
            "revision_no": self.base.revision_no,
            "scenario_id": self.base.scenario_id,
            "scenario_name": self.base.scenario_name,
            "unsaved": self.unsaved,
            "staged": self.staged is not None,
            "virtual_products": len(self.virtual),
            # 공용 표시순서 지문 — 바뀌면 화면이 열린 편집 표를 다시 열어 새 차례로 세운다.
            "order_digest": order_digest(self.base),
        }

    def other_change(self, screen: str) -> bool:
        """그 화면이 마지막으로 본 뒤 다른 화면이 내용을 바꿨나 — 보고 나면 지금 토큰을 적는다."""
        seen = self.seen_by.get(screen)
        self.seen_by[screen] = self.content_token
        return seen is not None and seen != self.content_token

    def mark_seen(self, screen: str) -> None:
        """그 화면이 제 쓰기로 바꾼 내용을 본 것으로 적는다(제 적용은 다른 화면 적용이 아니다)."""
        self.seen_by[screen] = self.content_token


# 편집본을 버릴 때 함께 부르는 뒷정리(화면 모듈이 단다 — 그 편집본의 편집 표 초안 닫기).
FORGET_HOOKS: list[Callable[[ScenarioEdit], None]] = []


def order_digest(base: CalcSource) -> str:
    """그 바탕의 공용 표시순서 지문(`simulation_cache.display_order_digest`)."""
    from capa_simulation.services.simulation_cache import display_order_digest

    return str(display_order_digest(base.reference_tables["RQ_DISPLAY_ORDER"]))


def _follow_display_order(held: ScenarioEdit, base: CalcSource) -> None:
    """같은 리비전 편집본을 다시 열 때 공용 표시순서(리비전 표가 아니라 모두가 쓰는 설정)만 지금
    것으로 바꾼다 — 지금 화면은 회차마다 그때 표시순서로 양식을 짓는다. 편집본을 연 때의 바탕에
    묶이면 표시순서만 바뀐 뒤에도 옛 차례 양식을 짓는다. 내용(리비전 표 · 편집)은 그대로다."""
    _adopt_order(held, base.reference_tables.get("RQ_DISPLAY_ORDER"))


def _adopt_order(held: ScenarioEdit, fresh: pd.DataFrame | None) -> None:
    """편집본 바탕의 공용 표시순서 표만 `fresh` 로 — 같은 내용(지문)이면 그대로 둔다(편집본 요약의
    `order_digest` 가 헛되이 바뀌어 편집 표를 다시 열지 않게)."""
    from capa_simulation.services.simulation_cache import display_order_digest

    if fresh is None or fresh is held.base.reference_tables.get("RQ_DISPLAY_ORDER"):
        return
    if str(display_order_digest(fresh)) == order_digest(held.base):
        return
    held.base = dataclasses.replace(
        held.base, reference_tables={**held.base.reference_tables, "RQ_DISPLAY_ORDER": fresh}
    )


def _saved_display_order(database: str) -> pd.DataFrame | None:
    """지금 저장된 공용 표시순서 표(리비전을 열 때 얹는 표와 같은 길 — 프로세스 캐시). 공용 프로필이
    없으면(리비전 표 그대로 쓰는 저장소) None."""
    from capa_simulation.persistence.cache import load_global_display_order

    try:
        return load_global_display_order(database).rules
    except RuntimeError:
        return None


class ScenarioEdits:
    """편집본 한 벌(메모리) — 사람 · 탭마다 하나."""

    def __init__(self) -> None:
        self.handles = DraftHandles()
        self._lock = threading.Lock()
        self._edits: dict[str, ScenarioEdit] = {}
        # (사람, 브라우저 탭) → 지금 그 탭의 편집본 번호.
        self._slots: dict[tuple[str, str], str] = {}
        # (사람, 브라우저 탭) → 그 탭이 마지막으로 불러온 리비전 · 그때 본 최신(오래된 탭부터 잊음).
        self._loads: OrderedDict[tuple[str, str], LoadNote] = OrderedDict()

    def note_loaded(
        self,
        user: str,
        tab: str,
        note: LoadNote,
        *,
        busy: Callable[[ScenarioEdit], bool] | None = None,
    ) -> None:
        """그 탭이 리비전을 불러왔다 — 불러올 때 본 최신을 적는다(탭 머리가 없는 요청은 적지
        않는다).

        그 탭이 같은 리비전 위에 버리면 사라지는 것이 없는 편집본을 쥐었으면 그 편집본의 본 최신도
        새로 한다 — 다시 불러온 것과 같다(내용이 리비전 그대로라 새 머리를 얹어도 남의 저장을 덮지
        않는다). 적용한 편집 · 붙여넣기 대기 · 가상 제품을 쥔 편집본은 그대로 둔다 — 끊긴 불러오기가
        옛 편집에 새 머리를 얹으면 그 사이 남의 저장을 덮는다(지금
        `scenario_activation._activate`). 적용 전 편집(표 초안)도 같다 — `busy`(버리면 사라지는
        것이 있나, `scenario_save.has_work`)가 참이면 그대로 둔다(확인한 불러오기가 편집 버리기보다
        먼저 오므로 버리기가 끊기면 그 편집이 새 머리를 안고 남는다). 그 판정은 편집본 잠금 밖에서
        한다(표 초안 장부의 잠금을 편집본 잠금 안에서 잡지 않는다)."""
        if tab == NO_TAB:
            return
        with self._lock:
            self._loads[(user, tab)] = note
            self._loads.move_to_end((user, tab))
            while len(self._loads) > LOAD_NOTE_LIMIT:
                self._loads.popitem(last=False)
            held_id = self._slots.get((user, tab))
            held = self._edits.get(held_id) if held_id is not None else None
        if held is None or held.revision_id != note.revision_id:
            return
        if busy is not None and busy(held):
            return
        with held.lock:
            if not held.dirty:
                held.seen_latest = note.seen_latest

    def forget_load(self, user: str, tab: str) -> None:
        """그 탭의 불러오기 표지를 지운다 — 수명이 그 탭의 시나리오 편집을 버린 때(`draft_life`).
        다시 불러올 때까지 그 탭의 저장 · 복제는 서버가 다시 선 뒤처럼 `SEEN_MISSING_TEXT` 로
        막힌다."""
        with self._lock:
            self._loads.pop((user, tab), None)

    def seen_for(self, user: str, tab: str, revision_id: str) -> str | None:
        """그 탭이 `revision_id` 를 불러올 때 본 최신(그 탭이 지금 그 리비전에 서지 않았거나 모르면
        None — 저장하는 순간의 최신으로 대체하지 않는다)."""
        with self._lock:
            note = self._loads.get((user, tab))
        return note.seen_latest if note is not None and note.revision_id == revision_id else None

    def live(self, edit: ScenarioEdit) -> bool:
        """그 편집본이 아직 장부에 있나(저장 · 버리기로 닫히지 않았나)."""
        with self._lock:
            return self._edits.get(edit.edit_id) is edit

    def open(
        self,
        base: CalcSource,
        *,
        user: str,
        tab: str,
        seen_latest: str | None = None,
        discard: bool = False,
    ) -> ScenarioEdit:
        """그 탭의 그 리비전 편집본 — 있으면 그것, 없으면 리비전 표 그대로 새로 짓는다. 그 탭이 다른
        리비전의 저장 안 한 편집본을 쥐고 있으면 `discard` 없이는 거절한다(조용히 버리지 않는다)."""
        key = DraftKey(user=user, tab=tab, family="scenario", target=base.revision_id)
        dropped: ScenarioEdit | None = None
        with self._lock:
            held_id = self._slots.get((user, tab))
            held = self._edits.get(held_id) if held_id is not None else None
            if held is not None and held.revision_id == base.revision_id:
                self.handles.open(key, base=base.revision_id, now=time.time())
                _follow_display_order(held, base)
                return held
            if held is not None:
                if held.dirty and not discard:
                    raise DraftError(409, "unsaved_elsewhere", UNSAVED_ELSEWHERE_TEXT)
                dropped = self._pop(held)
            handle = self.handles.open(key, base=base.revision_id, now=time.time())
            active = {**base.active, "tables": dict(base.active["tables"])}
            made = ScenarioEdit(handle.draft_id, user, tab, base, active, seen_latest=seen_latest)
            self._edits[handle.draft_id] = made
            self._slots[(user, tab)] = handle.draft_id
        if dropped is not None:
            _forgotten(dropped)
        return made

    def follow_saved_order(self, edit: ScenarioEdit) -> None:
        """계산 대상으로 꺼낸 편집본(`resolve`)의 공용 표시순서를 지금 저장된 것으로 — 지금 앱은
        표시순서를 저장하면 그 세션 표를 곧바로 갈아 끼워(`reference_cache.
        apply_global_display_order` — 편집은 그대로) 다음 회차 계산 화면이 새 차례로 선다. 다시 열
        때(`open`)만 따르면 같은 탭에 적용한 편집이 있는 채 곧장 연 계산 화면이 옛 차례였다."""
        fresh = _saved_display_order(edit.base.database)
        with self._lock:
            _adopt_order(edit, fresh)

    def _pop(self, edit: ScenarioEdit) -> ScenarioEdit:
        """잠금을 쥔 채 장부에서만 뺀다(뒷정리는 잠금 밖에서 `_forgotten`)."""
        self.handles.close(edit.edit_id, user=edit.user)
        self._edits.pop(edit.edit_id, None)
        if self._slots.get((edit.user, edit.tab)) == edit.edit_id:
            del self._slots[(edit.user, edit.tab)]
        return edit

    def slot(self, user: str, tab: str) -> ScenarioEdit | None:
        """그 사람 · 탭이 지금 쥔 편집본(없으면 None) — 열지 않는다."""
        with self._lock:
            held = self._slots.get((user, tab))
            return self._edits.get(held) if held is not None else None

    def held(self, *, user: str, tab: str) -> list[ScenarioEdit]:
        """그 사람 · 탭이 쥔 편집본(하나 또는 없음) — 열지 않는다."""
        held = self.slot(user, tab)
        return [] if held is None else [held]

    def find(self, *, user: str, tab: str, revision_id: str) -> ScenarioEdit | None:
        """그 사람 · 탭 · 리비전의 편집본(없으면 None) — 열지 않는다."""
        held = self.slot(user, tab)
        return held if held is not None and held.revision_id == revision_id else None

    def get(self, edit_id: str, *, user: str, tab: str | None = None) -> ScenarioEdit | None:
        """번호로 꺼낸다 — 다른 사람의 번호, 또는 탭 머리를 실은 요청이 다른 탭의 번호면 없는 것과
        같다(`tab` 이 None · 「-」 이면 사람만 견준다 — 내려받기)."""
        if self.handles.get(edit_id, user=user) is None:
            return None
        with self._lock:
            found = self._edits.get(edit_id)
        if found is None or (tab not in (None, NO_TAB) and found.tab != tab):
            return None
        return found

    def drop(self, edit_id: str, *, user: str) -> bool:
        """편집본을 버린다(저장 · 「변경을 버리고 불러오기」 · 복제에 실음)."""
        with self._lock:
            found = self._edits.get(edit_id)
            if found is None or found.user != user:
                return False
            self._pop(found)
        _forgotten(found)
        return True

    def clear(self) -> None:
        """시험 · 다시 세움 — 모두 비운다."""
        with self._lock:
            self.handles = DraftHandles()
            self._edits.clear()
            self._slots.clear()
            self._loads.clear()


def _forgotten(edit: ScenarioEdit) -> None:
    for hook in list(FORGET_HOOKS):
        hook(edit)


EDITS: Final = ScenarioEdits()


def request_who() -> tuple[str, str]:
    """요청 신원 칸의 (사람, 브라우저 탭). 통합인증 꺼짐 개발 길은 사람이 빈 글, 탭 머리 없음은
    「-」."""
    from capa_simulation.auth import request_context

    held = request_context.current()
    user = held.identity.loginid if held is not None and held.identity is not None else ""
    tab = (held.tab if held is not None else None) or NO_TAB
    return user, tab


def latest_revisions(database: str) -> dict[str, str]:
    """시나리오마다 지금 최신 리비전 id(저장소에 한 번 묻는다 — 껍데기 첫 상태는 리비전을 열기
    **앞에서** 읽는다)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    listed = get_scenario_repository(database).list_scenarios(include_archived=True)
    return {item.scenario_id: str(item.active_revision_id) for item in listed}


def latest_revision_id(database: str, scenario_id: str) -> str | None:
    """그 시나리오의 지금 최신 리비전 id(저장소에 묻는다 — 불러오는 자리가 「본 최신」 으로
    적는다)."""
    return latest_revisions(database).get(scenario_id)


def note_loaded(
    database: str, scenario_id: str, revision_id: str, seen_latest: str | None = None
) -> None:
    """요청한 탭이 `revision_id` 를 불러왔다 — 그때 본 최신(`seen_latest`, 주지 않으면 지금 저장소의
    최신)을 적는다. 탭이 리비전을 바꾸는 자리(첫 상태 · 불러오기 확인 · 복제 · 등록 · 저장)만
    부른다 — 같은 리비전을 계속 보는 요청(상태 다시 받기 · 계산 화면)이 부르면 탭이 보지 못한 남의
    저장을 본 것으로 적는다."""
    from capa_simulation.api.scenario_save import has_work

    user, tab = request_who()
    seen = seen_latest if seen_latest is not None else latest_revision_id(database, scenario_id)
    if seen is None:
        return
    EDITS.note_loaded(user, tab, LoadNote(revision_id, scenario_id, seen), busy=has_work)


def open_for(base: CalcSource, *, discard: bool = False) -> ScenarioEdit:
    """요청한 탭의 그 리비전 편집본 — 처음 지을 때 그 탭이 그 리비전을 불러올 때 본 최신
    (`EDITS.seen_for`)을 싣는다. 모르면 비운다(저장하는 순간의 최신으로 채우지 않는다 — 표지가 없는
    탭은 그 리비전이 지금 최신이어도 비운다)."""
    user, tab = request_who()
    seen = EDITS.seen_for(user, tab, base.revision_id)
    return EDITS.open(base, user=user, tab=tab, seen_latest=seen, discard=discard)


def resolve(edit_id: str) -> ScenarioEdit:
    """계산 대상 `draft:<번호>` 의 편집본 — 요청한 사람(탭 머리를 실었으면 그 탭)의 것만. 없으면
    404."""
    user, tab = request_who()
    found = EDITS.get(edit_id, user=user, tab=tab)
    if found is None:
        raise DraftError(404, "draft_not_found", NOT_FOUND_TEXT)
    EDITS.follow_saved_order(found)
    return found


def mark_of(user: str, tab: str) -> str:
    """응답 머리 `X-Capa-Draft` 값 — 그 탭이 적용한 편집을 쥐었으면 「번호.판.리비전」, 아니면
    「-」. 화면은 이 값으로 계산 화면이 실을 계산 대상(`draft:<번호>` · `revision:<id>`)을
    고른다."""
    held = EDITS.slot(user, tab)
    if held is None or not held.unsaved:
        return NO_TAB
    return f"{held.edit_id}.{held.epoch}.{held.revision_id}"


# --------------------------------------------------------------------------- 표 갈아 끼우기
def _retire_edit_cell(previous: Mapping[str, Any], database: str) -> None:
    """갈아 끼워지는 편집본의 전체 기간 결과 칸 하나를 걷는다 — `scenario_state._retire_edit_cell`
    와 같은 일(선언은 세션이 아니라 그 DB 의 지금 판으로 접는다)."""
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


def same_rows(left: pd.DataFrame, right: pd.DataFrame) -> bool:
    """두 표가 같은 줄 한 벌인가 — 열 이름 · 열 차례 · 줄 수가 같고 줄마다 값이 같으면 참이다. 줄
    차례와 열 꼴(int32 · int64 · float64, object · string)은 보지 않는다(적용이 그 달 줄을 편집 표
    차례로 다시 쌓고 열 꼴을 바꾼다). 값은 그대로 견준다 — 숫자는 float64 로, 그 밖은 글자로 놓고
    빈 값끼리만 같다. 한쪽만 숫자 열이면 다르다(모르면 다르다고 본다)."""
    from pandas.api.types import is_bool_dtype, is_numeric_dtype

    columns = list(left.columns)
    if columns != list(right.columns) or len(set(columns)) != len(columns):
        return False
    if len(left) != len(right):
        return False

    def canonical(frame: pd.DataFrame) -> pd.DataFrame:
        import pandas as pd

        cells: dict[Any, pd.Series] = {}
        for name in columns:
            series = frame[name].reset_index(drop=True)
            numeric = is_numeric_dtype(series) and not is_bool_dtype(series)
            cells[name] = series.astype("float64") if numeric else series.astype("string")
        out = pd.DataFrame(cells)
        return out.sort_values(columns, kind="stable", na_position="last").reset_index(drop=True)

    try:
        return bool(canonical(left).equals(canonical(right)))
    except (TypeError, ValueError):
        return False


def _back_to_base(
    edit: ScenarioEdit, previous: Mapping[str, pd.DataFrame], tables: dict[str, pd.DataFrame]
) -> bool:
    """이번에 갈아 끼운 표가 바탕 리비전 표와 같은 줄이면 바탕 프레임으로 되돌려 놓고(`changed`
    에서 빠진다), 모든 표가 바탕 프레임이면 참 — 편집본이 불러온 리비전과 같아졌다(적용 되돌리기 ·
    고친 칸을 원래 값으로 다시 적용)."""
    base_tables = edit.base.active["tables"]
    for name, frame in tables.items():
        base = base_tables.get(name)
        if base is None or frame is base or frame is previous.get(name):
            continue
        if same_rows(frame, base):
            tables[name] = base
    return set(tables) == set(base_tables) and all(
        tables[name] is frame for name, frame in base_tables.items()
    )


def publish(edit: ScenarioEdit, tables: dict[str, pd.DataFrame]) -> str:
    """표를 다 갈아 끼운 뒤 새 내용 토큰을 낸다(막히면 — 앞에서 예외 — 아무 칸도 걷지 않는다).
    갈아 끼운 결과가 바탕 리비전과 같은 줄이면 처음 연 때의 활성 dict(편집 없는 토큰)로 돌아간다 —
    저장할 것이 없으니 미저장 표지(`unsaved` · 머리 `X-Capa-Draft`)가 걷히고 계산은 리비전 칸을
    함께 쓴다. 부르는 쪽이 `edit.lock` 을 쥔다."""
    previous = edit.active
    _retire_edit_cell(previous, edit.base.database)
    if _back_to_base(edit, previous["tables"], tables):
        edit.active = {**edit.base.active, "tables": dict(edit.base.active["tables"])}
    else:
        edit.active = {
            "reference_version": previous["reference_version"],
            "revision": int(previous["revision"]) + 1,
            "content_token": uuid.uuid4().hex,
            "tables": tables,
        }
    edit.epoch += 1
    return edit.content_token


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
    return publish(edit, tables)


def replace_tables(edit: ScenarioEdit, replacements: Mapping[str, pd.DataFrame]) -> str:
    """`scenario_state.apply_table_updates` 와 같은 통째 갈아 끼우기 — 세션 대신 편집본에."""
    tables = dict(edit.active["tables"])
    for name, replacement in replacements.items():
        if name not in tables:
            raise KeyError(f"활성 시나리오 테이블이 없습니다: {name}")
        tables[name] = replacement.reset_index(drop=True)
    return publish(edit, tables)


def as_source(edit: ScenarioEdit) -> CalcSource:
    """이 편집본을 계산 입력 한 벌로 — 리비전 입력에 활성 dict 만 바꿔 낀다(`draft:<번호>`)."""
    from capa_simulation.api.calc_entry import SourceRef

    return dataclasses.replace(
        edit.base, source=SourceRef("draft", edit.edit_id), active=dict(edit.active)
    )
