# Purpose: 설비 마스터 서버 편집본 창구(열기·불러오기·칸 op·버리기·리비전 저장)를 낸다.

"""설비 마스터 서버 편집본(결정 7 — 저장 안 한 편집본은 서버가 번호 뒤에 든다).

지금 앱의 설비 마스터 탭은 편집본 세 표(기존 보유대수 · 설비 마스터 · 비가동 일정)를 세션 칸에 두고
표 컴포넌트의 출납 op 를 `services.equipment_grid.apply_ops` 로 얹는다. 새 서버는 같은 서비스 함수를
그대로 부르고, 세션 칸 대신 **편집본 번호**(`api.drafts.DraftHandles`) 뒤에 `GridState` 를 든다.

- **열기**(`POST /equipment/drafts`): 세션 없는 기본 설비 세션(Space 창구와 같은 `open_session`)의
  저장본 한 벌로 편집본을 세운다. 열쇠는 (사람, 브라우저 탭, 「equipment」, 설비 시나리오 쌍 토큰)
  이라 같은 열쇠면 같은 번호 · 같은 편집본이다. 남이 저장해 토큰이 바뀌면 다시 열 때 옛 편집본을
  버리고 새 저장본에서 다시 세우며, 버린 고침 수와 까닭을 싣는다(지금 `ensure_equipment_drafts` 의
  「남의 저장이면 다시 세움」 — 가정 배치 다시 얹기 · 이름 따라가기는 아직 없다, 가정).
- **표 모양**은 `build_grid_view` → `grid_data` · `loader_data` · `changes_data` 그대로다(칸 정의 ·
  잠금 · 바뀐 칸 · 오류 표지가 지금 표와 같다). 칸 결과(오류 · 경고)는 저장과 같은 인자로
  `equipment_master_issues` 를 돌린다. 표 단위 오류 줄 · 다른 표 한 줄은 편집본 세 표 몫만
  싣는다(`table_extras`). 일정 확인 표지(`alerts`)는 지금 `_alerts` 와 같은 판정이다(가정 설비
  시나리오면 공식 일정 기준 — `equipment_loader.confirmation_alerts`). 불러오기 줄 재료 · 불러오기는
  `api.equipment_loader` 몫이다.
- **op**(`POST /equipment/drafts/{id}/ops`): `apply_ops` 의 op 낱말(cell · paste · set · shift ·
  delete · restore · revert · official · add · undo) 그대로 받고, 응답은 **바뀐 줄만**(줄 payload ·
  사라진 줄 · 옮김 지도 · 결과 글 · 수)이다(screens-equip 2-1 ⑨ — 칸마다 표 전체를 받지 않는다).
- **저장**(`POST /equipment/drafts/{id}/save`): 지금 `save_equipment_buffer` 의 「남길 벽」 차례 —
  등급(`equipment.downtime`) → 못 읽은 칸 → 예시 행 → 모듈 묶음 바둑판 → 낡은 세션 → 저장소
  `save_equipment`(출발 리비전 · 공식 번호 · 배치 역할 대조, 감사 `data_equipment_save`). 두 번
  누름 거르기 · 이음 표지는 없다(요청 하나가 한 번 저장한다). FAB · 층 값 대기분은 이 화면에 없다.
  저장 뒤 캐시를 비우고 새 저장본으로 편집본을 다시 세운다.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING, Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api.drafts import DraftHandle, DraftHandles, DraftKey
from capa_simulation.api.write_gate import grade_refusal, idempotent, refusal_parts

if TYPE_CHECKING:
    from capa_simulation.equipment_scenario_activation import EquipmentSession
    from capa_simulation.services.equipment_grid import GridContext, GridState, GridView

BODY_LIMIT: Final = 2_000_000
OPS_PER_REQUEST: Final = 500
REBUILT_NOTICE: Final = (
    "다른 사용자가 설비 데이터를 저장해 편집본을 새 저장본({token})으로 다시 세웠습니다 — 저장하지 "
    "않은 고침 {count}건을 버렸습니다."
)
# 저장 안 한 편집본을 든 탭이 다른 설비 시나리오 쌍으로 편집본을 열 때 — 지금
# `select_equipment_scenario` 의 거절 글(확인한 불러오기는 …/edits/discard 로 먼저 버린다).
UNSAVED_SWITCH_REFUSAL: Final = (
    "저장하지 않은 설비 편집이 있습니다 — 「변경을 버리고 불러오기」 를 체크한 뒤 불러오세요."
)
NO_SNAPSHOT: Final = "저장된 설비 데이터가 없어 설비 마스터 편집본을 세우지 않았습니다."
OVERLAY_REFUSAL: Final = (
    "설비 마스터 표에 못 읽은 값 {count:,}칸이 남아 있어 저장하지 않았습니다 — 고치거나 되돌리세요."
)
# 설비 마스터 · 기존 보유대수 표를 고치는 등급 동작(지금 `TABLE_ACTIONS`).
MASTER_ACTION: Final = "equipment.save"
# 저장 앞 판정 글 — 지금 `equipment_master_tab._save_revision` 의 두 갈래.
NOTHING_TO_SAVE: Final = "고친 것이 없습니다"
BLOCKING_REFUSAL: Final = (
    "오류 {count:,}개를 고쳐야 저장됩니다 — 「저장 전 변경」 의 「저장하기 전에 고칠 것」 을 "
    "봅니다."
)
EXAMPLE_REFUSAL: Final = (
    "기존 보유대수에 지우지 않은 예시 행이 {count}건 남아 있습니다. 실제 값으로 고치거나 지운 뒤 "
    "저장하세요."
)


class DraftError(Exception):
    """창구가 그대로 상태 코드 · 짧은 글로 내는 거절."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


@dataclass
class EquipmentDraft:
    """편집본 알맹이 — 번호 뒤에 서버가 드는 것."""

    handle: DraftHandle
    database: str
    session: EquipmentSession
    context: GridContext
    state: GridState
    view: GridView
    # 마지막 요청의 업무 오늘 — 요청마다 `follow_today` 가 다시 맞춘다(연 날을 쥐지 않는다 — R3 ㄷ).
    today: date
    floor_canvases: dict[Any, Any]
    rev: int = 0
    # 질의 `today`(스위치 `CAPA_WEB_TODAY_QUERY` — 시험 · 지문 판)로 연 편집본은 그 날에 묶는다.
    today_pinned: bool = False
    # 연 요청이 실은 설비 시나리오 쌍(`X-Capa-Eq` — 없으면 None = 새 세션 기본값). 저장본 토큰이
    # 바뀐 까닭을 가른다 — 같은 쌍이면 남의 저장, 다른 쌍이면 이 탭이 쌍을 바꾼 것이다.
    pair: tuple[str, str | None] | None = None
    # 「새 호기」 초안 번호 — `GridState.draft_seq` 는 `apply_ops` 가 돌려준 상태에 실리지 않아 여기
    # 들고 op 마다 얹는다(지금 화면은 세션 초안 번호 — `_new_draft`).
    draft_seq: int = 0
    # 일정 확인이 볼 공식 스냅샷(가정 설비 시나리오만 — 지금 페이지 `official_snapshot`).
    official: Any = None
    # 못 찾은 설비명(설비명 불러오기만, 다음 불러오기 · 목록 비우기까지 — 지금 `MISSING_KEY`).
    missing: tuple[str, ...] = ()
    lock: threading.Lock = field(default_factory=threading.Lock)


class EquipmentDraftBook:
    """편집본 한 벌(메모리 — 한 프로세스 전제)."""

    def __init__(self) -> None:
        self.handles = DraftHandles()
        self._lock = threading.Lock()
        self._drafts: dict[str, EquipmentDraft] = {}
        self._slots: dict[tuple[str, str], str] = {}

    def get(self, draft_id: str, user: str) -> EquipmentDraft:
        handle = self.handles.get(draft_id, user=user)
        with self._lock:
            found = self._drafts.get(draft_id) if handle is not None else None
        if found is None:
            raise DraftError(404, "draft_not_found", "그 편집본을 찾지 못했습니다.")
        return found

    def previous(self, user: str, tab: str) -> EquipmentDraft | None:
        with self._lock:
            known = self._slots.get((user, tab))
            return self._drafts.get(known) if known is not None else None

    def open(self, key: DraftKey, build: Any, now: float) -> tuple[EquipmentDraft, bool]:
        slot = (key.user, key.tab)
        with self._lock:
            handle = self.handles.open(key, base=key.target, now=now)
            before = self._slots.get(slot)
            if before is not None and before != handle.draft_id:
                self.handles.close(before, user=key.user)
                self._drafts.pop(before, None)
            self._slots[slot] = handle.draft_id
            known = self._drafts.get(handle.draft_id)
            if known is not None:
                return known, False
            made: EquipmentDraft = build(handle)
            self._drafts[handle.draft_id] = made
            return made, True

    def close(self, draft_id: str, user: str) -> bool:
        with self._lock:
            if not self.handles.close(draft_id, user=user):
                return False
            self._drafts.pop(draft_id, None)
            for slot, known in list(self._slots.items()):
                if known == draft_id:
                    del self._slots[slot]
            return True

    def clear(self) -> None:
        with self._lock:
            self.handles = DraftHandles()
            self._drafts.clear()
            self._slots.clear()


BOOK: Final = EquipmentDraftBook()


def _who() -> tuple[str, str]:
    from capa_simulation.api import grid_drafts

    return grid_drafts._who()


# --------------------------------------------------------------------------- 세우기
def _context(database: str, session: EquipmentSession, today: date) -> tuple[Any, dict[Any, Any]]:
    """`equipment_master_tab.grid_context` 와 같은 표 조건(배치 판정은 찍힌 역할 없이)."""
    from capa_simulation.components.equipment_data_workspace import (
        _official_places_by_name,
        _stale_lock_message,
        official_layout_cells,
        stale_delete_lock,
    )
    from capa_simulation.equipment_scenario_activation import UNMERGED_LOCK_REASON, space_edit_mode
    from capa_simulation.persistence.equipment_cache import (
        load_floor_layout_canvases,
        load_floor_states,
        load_official_equipment_snapshot,
    )
    from capa_simulation.services.equipment_grid import GridContext
    from capa_simulation.services.floor_state import floors_by_building, master_location_options

    snapshot = session.snapshot
    assert snapshot is not None
    basis = session.save_basis()
    stale = basis is not None and basis.stale
    stale_lock: str | None = None
    if stale and basis is not None:
        stale_lock = _stale_lock_message(basis)
    elif session.unmerged:
        stale_lock = session.notice or UNMERGED_LOCK_REASON
    layout_mode = space_edit_mode(session, stamped_role=None)
    floor_states = load_floor_states(database)
    floor_canvases = dict(load_floor_layout_canvases(database))
    location = master_location_options(floor_states, snapshot.equipment)
    official = load_official_equipment_snapshot(database) if session.is_assumption else None
    context = GridContext(
        base=f"{snapshot.token}#1",
        scenario_name=basis.scenario_name if basis is not None else None,
        official=basis is None or basis.official_scenario,
        stale_lock=stale_lock,
        delete_lock=stale_delete_lock(basis) if stale and basis is not None else None,
        layout_lock=(
            layout_mode.master_tab_lock_reason if layout_mode.layout == "locked" else None
        ),
        new_rows_locked=stale or session.unmerged,
        location_options=(tuple(location[0]), tuple(location[1])) if location else None,
        floors_by_building=floors_by_building(floor_states),
        official_places=(
            _official_places_by_name(snapshot) if layout_mode.layout == "overlay" else {}
        ),
        official_cells=(
            official_layout_cells(snapshot, official) if layout_mode.layout == "overlay" else {}
        ),
        floor_canvases=floor_canvases,
        today=today,
    )
    return context, floor_canvases


def table_extras(state: GridState) -> tuple[tuple[str, ...], str]:
    """표 단위 오류 줄과 「저장 전 변경」 의 다른 것 한 줄 — 지금 `_frame_errors` · `_others`
    (`equipment_master_tab`)의 편집본 세 표 몫(기존 보유대수 · 비가동 일정 정규화 · 예시 행 · 두
    표 바뀐 행 수)을 같은 함수로 낸다. 모듈 묶음 바둑판 줄도 지금 `_table_errors` 처럼 고칠 것 끝에
    싣는다(같은 판정 `module_layout_violations` — 이 편집본에는 배치 편집기 적용이 없어 승인 묶음
    없음). 층 배치 · FAB 대기분 · 낡은 세션 줄은 이 편집본에 없다."""
    from capa_simulation.api.equipment_tables import others_line, table_errors
    from capa_simulation.services.space_layout_edit import (
        module_layout_message,
        module_layout_violations,
    )

    errors = table_errors(state.frames)
    violations = module_layout_violations(
        state.saved[1], state.frames[1], renames=state.renames.units, approved={}
    )
    if violations:
        errors = (*errors, module_layout_message(violations))
    return errors, others_line(state.frames, state.saved)


def build_view(
    state: GridState, context: GridContext, canvases: Any, today: date, *, official: Any = None
) -> GridView:
    """표 모양 — 칸 결과는 저장과 같은 인자(캔버스 · 오늘)로 돌린다. 일정 확인 표지는 편집본
    설비 마스터와 오늘로(`official` — 가정 설비 시나리오면 공식 스냅샷) 다시 본다."""
    from capa_simulation.api.equipment_loader import confirmation_alerts
    from capa_simulation.services.equipment_grid import GridSource, build_grid_view
    from capa_simulation.services.equipment_validation import equipment_master_issues

    try:
        issues = equipment_master_issues(state.frames[1], floor_canvases=canvases, today=today)
    except ValueError:
        issues = ()
    table_errors, others = table_extras(state)
    source = GridSource(
        frames=state.frames,
        saved=state.saved,
        renames=state.renames,
        overlay=state.overlay,
        issues=issues,
        alerts=confirmation_alerts(state.frames[1], official, state.renames.units, today),
        table_errors=table_errors,
        others=others,
    )
    return build_grid_view(source, context)


def _snapshot_token(snapshot: Any) -> str | None:
    return None if snapshot is None else str(snapshot.token)


def follow_official(item: EquipmentDraft) -> bool:
    """가정 설비 시나리오 편집본이 볼 공식 스냅샷을 이 요청의 것으로 맞춘다 — 남이 공식 일정을
    저장해 공식 스냅샷이 바뀌었으면 일정 확인 재료(`official`)와 가정 배치 잠금 칸(`GridContext.
    official_cells`)을 새 공식으로 바꾸고 참을 돌려준다(부르는 쪽이 표 모양을 다시 짓는다). 지금
    앱은 회차마다 `official_snapshot_for` 를 다시 읽는다. 가정 쌍의 저장본 토큰은 그대로라 편집본
    열쇠는 바꾸지 않는다(바꾸면 남의 저장으로 알아 저장 안 한 편집을 버린다). 부르는 쪽이 item.lock
    을 든다."""
    from dataclasses import replace

    if not item.session.is_assumption:
        return False
    from capa_simulation.api.equipment_loader import confirmation_official

    official = confirmation_official(item.database, item.session)
    if _snapshot_token(official) == _snapshot_token(item.official):
        return False
    item.official = official
    if item.context.official_cells:
        from capa_simulation.components.equipment_data_workspace import official_layout_cells
        from capa_simulation.persistence.equipment_cache import load_official_equipment_snapshot

        snapshot = item.session.snapshot
        layout_official = load_official_equipment_snapshot(item.database)
        item.context = replace(
            item.context, official_cells=official_layout_cells(snapshot, layout_official)
        )
    return True


def follow_today(item: EquipmentDraft) -> None:
    """편집본의 「오늘」 을 이 요청의 업무 오늘(`app.business_today`)로 맞춘다 — 날이 바뀌었으면 표
    조건(`GridContext.today` — 칸 op 판정)과 칸 결과(실적 > 오늘 등)를 새 날로 다시 짓는다. 저장 앞
    막는 수 · 모두 버리기도 이 값을 쓴다(지금 앱은 회차마다 오늘을 다시 읽는다). 질의 `today` 로 연
    편집본은 그 날에 묶여 있다. 가정 설비 시나리오면 공식 스냅샷도 이 요청의 것으로 맞춘다
    (`follow_official`). 부르는 쪽이 item.lock 을 든다."""
    from dataclasses import replace

    from capa_simulation.api import space_editor

    rebuild = follow_official(item)
    if not item.today_pinned:
        today = space_editor._business_today()
        if today != item.today:
            item.today = today
            item.context = replace(item.context, today=today)
            rebuild = True
    if rebuild:
        item.view = build_view(
            item.state, item.context, item.floor_canvases, item.today, official=item.official
        )


def _fresh(database: str, session: EquipmentSession, today: date, handle: DraftHandle) -> Any:
    from capa_simulation.services.equipment_grid import GridState

    snapshot = session.snapshot
    if snapshot is None:
        raise DraftError(409, "no_snapshot", NO_SNAPSHOT)
    frames = (snapshot.baseline.copy(), snapshot.equipment.copy(), snapshot.downtime.copy())
    saved = (snapshot.baseline.copy(), snapshot.equipment.copy(), snapshot.downtime.copy())
    from capa_simulation.api.equipment_loader import confirmation_official

    context, canvases = _context(database, session, today)
    state = GridState(frames=frames, saved=saved)
    official = confirmation_official(database, session)
    return EquipmentDraft(
        handle=handle,
        database=database,
        session=session,
        context=context,
        state=state,
        view=build_view(state, context, canvases, today, official=official),
        today=today,
        floor_canvases=canvases,
        official=official,
    )


def _counts(view: GridView) -> dict[str, int]:
    from capa_simulation.services.equipment_grid import change_counts

    counts = change_counts(view)
    return {
        "cells": counts.cells,
        "new": counts.new,
        "deleted": counts.deleted,
        "errors": counts.errors,
        "total": counts.total,
        "undo": 0,
    }


def _summary(item: EquipmentDraft) -> dict[str, Any]:
    counts = _counts(item.view)
    counts["undo"] = len(item.state.undo)
    counts["overlay"] = len(item.state.overlay)
    # 머리 수 · 탭 점 — 지금 `pending = counts.total + (1 if view.source.others else 0)`.
    counts["pending"] = counts["total"] + (1 if item.view.source.others else 0)
    return counts


def unsaved_count(item: EquipmentDraft) -> int:
    """저장 안 한 설비 편집 수 — 머리 수(`pending`: 칸 고침 + 다른 두 표가 바뀐 몫)와 못 읽은
    칸. 0 이 아니면 「설비 편집 저장 안 함」 이다(지금 `has_unsaved_equipment_edits` — 버퍼
    세대는 비가동 일정 · 기존 보유대수 표 변경에도 오른다). 변경 칩 · 미저장 배지 · 쌍 바꿈
    거절이 같은 셈을 쓴다."""
    summary = _summary(item)
    return int(summary["pending"]) + int(summary["overlay"])


def full_payload(item: EquipmentDraft, *, notice: str | None = None) -> dict[str, Any]:
    """편집본 전체 — 열 때 · 버린 뒤 · 저장 뒤."""
    from capa_simulation.api.equipment_loader import loader_payload
    from capa_simulation.services.equipment_grid import changes_data, grid_data

    follow_today(item)
    loaded = item.state.loaded
    from capa_simulation.auth import grades

    return {
        "draft_id": item.handle.draft_id,
        "rev": item.rev,
        "base": item.context.base,
        "editable": grades.allowed(MASTER_ACTION),
        # 「저장 전 변경」 칸 · 저장 구획은 비가동 일정이라도 고치는 등급에 선다(지금 hidden_sides).
        "downtimeEditable": grades.allowed("equipment.downtime"),
        "session": item.session.label(),
        "grid": grid_data(item.view, loaded),
        "loader": loader_payload(item),
        "changes": changes_data(item.view),
        "summary": _summary(item),
        "notice": notice,
        "saveHelp": _save_help(item),
    }


def _save_help(item: EquipmentDraft) -> str:
    """「리비전 저장」 풍선 — 지금 `save_button_help`(무엇이 어디로 저장되나 한 줄 · 배치 꼬리)."""
    from capa_simulation.components.equipment_master_tab import save_button_help
    from capa_simulation.equipment_scenario_activation import space_edit_mode

    layout = space_edit_mode(item.session, stamped_role=None).layout
    return save_button_help(item.session.save_basis(), layout)


def open_draft(query: Mapping[str, str]) -> dict[str, Any]:
    from capa_simulation.api import equipment_tables, space_editor

    # 가용설비 창구 모듈에 더해 표 모양이 들이는 설비 마스터 ② 모듈(표 단위 오류 · 다른 표 한 줄)도
    # 잠금 안에서 한 번 들인다(`available_equipment_view.warm_imports` 를 함께 부른다).
    equipment_tables.warm_imports()
    try:
        database = space_editor.equipment_database()
        today = space_editor._requested_today(query.get("today")) or space_editor._business_today()
    except space_editor.SpaceRequestError as error:
        raise DraftError(error.status, error.code, error.message) from error
    from capa_simulation.api.equipment_scenarios import requested_pair

    session = space_editor.open_session(database)
    if session.snapshot is None:
        raise DraftError(409, "no_snapshot", NO_SNAPSHOT)
    pinned = space_editor._requested_today(query.get("today")) is not None
    user, tab = _who()
    token = session.snapshot.token
    pair = requested_pair()
    key = DraftKey(user=user, tab=tab, family="equipment", target=token)
    previous = BOOK.previous(user, tab)
    dropped = 0
    if previous is not None and previous.handle.key.target != token:
        with previous.lock:
            unsaved = unsaved_count(previous)
        if previous.pair != pair:
            # 이 탭이 쌍을 바꿨다 — 저장 안 한 편집이 있으면 말없이 버리지 않는다(지금 앱은 「변경을
            # 버리고 불러오기」 체크 없이는 쌍을 옮기지 않는다). 확인한 불러오기는 먼저 버린다.
            if unsaved:
                raise DraftError(409, "unsaved_elsewhere", UNSAVED_SWITCH_REFUSAL)
        else:
            # 같은 쌍인데 저장본이 옮았다 — 남의 저장이다. 다시 세우고 버린 편집을 알린다.
            dropped = unsaved

    def build(handle: DraftHandle) -> EquipmentDraft:
        made: EquipmentDraft = _fresh(database, session, today, handle)
        made.pair = pair
        made.today_pinned = pinned
        return made

    item, made = BOOK.open(key, build, time.time())
    notice = None
    if dropped and previous is not None:
        from capa_simulation.components.equipment_data_workspace import _replaced_by_words

        # 다시 세운 까닭 — Space 다시 세움과 같은 이름(「공통 대장 r4」 · 「설비 시나리오 일정 r3」).
        notice = REBUILT_NOTICE.format(
            token=_replaced_by_words(previous.handle.key.target, session.snapshot), count=dropped
        )
    with item.lock:
        payload = full_payload(item, notice=notice)
    payload["created"] = made
    return payload


# --------------------------------------------------------------------------- 불러오기 · op
def _rows_by_id(view: GridView, loaded: Sequence[str]) -> dict[str, Any]:
    from capa_simulation.services.equipment_grid import grid_data

    return {row["id"]: row for row in grid_data(view, loaded)["rows"]}


def load(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    """불러오기 — 지금 표 트리거 `load` 꼴 그대로(`equipment_loader.load`)."""
    from capa_simulation.api import equipment_loader

    return equipment_loader.load(item, body)


def apply(item: EquipmentDraft, ops: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """op 를 얹고 바뀐 줄만 돌려준다(옮김 지도 · 끼운 형제 · 결과 글 · 수 포함)."""
    from capa_simulation.api.equipment_loader import loader_payload
    from capa_simulation.services.equipment_grid import apply_ops, changes_data

    if len(ops) > OPS_PER_REQUEST:
        raise DraftError(413, "too_many_ops", "한 번에 보낼 수 있는 편집 수를 넘었습니다.")
    from capa_simulation.auth import grades

    if not grades.allowed(MASTER_ACTION):
        # 지금 화면 받기 콜백의 등급 밖 op 버림(`_within_grade` → `refuse_out_of_grade` — 감사 한
        # 줄 + 그 동작 글)과 같은 뜻. 설비 마스터 표는 `TABLE_ACTIONS` 의 설비 저장 등급이다.
        # 「한 단계 되돌리기」(undo)는 받는다 — 실무자의 비가동 일정 넣기도 되돌리기 단계를 남긴다.
        # 버린 op 가 있을 때만 거절 한 번(감사 한 줄)이고, 되돌리기만 남으면 그것은 얹는다.
        kept = [op for op in ops if op.get("op") == "undo"]
        if len(kept) < len(ops):
            refused = grade_refusal(MASTER_ACTION)
            if refused is not None and not kept:
                raise DraftError(403, *refused)
        ops = kept
    from dataclasses import replace

    from capa_simulation.services.equipment_grid import draft_seq_of, draft_texts, kept_draft

    with item.lock:
        follow_today(item)
        stamped = [{**op, "base": op.get("base", item.context.base)} for op in ops]
        before = _rows_by_id(item.view, item.state.loaded)
        seq = item.draft_seq
        result = apply_ops(replace(item.state, draft_seq=seq), stamped, item.context)
        item.state = result.state
        # 「호기 추가」 뒤 — 지금 `_follow_added`: 넣었으면 번호를 올리고 초안은 공정소분류 · 동 ·
        # 층만 남긴다. 막혔으면 받은 초안 그대로(그 칸 오류가 다음 확인에 선다).
        adds = [op for op in stamped if op.get("op") == "add" and draft_seq_of(op) >= seq]
        kept: dict[str, Any] | None = None
        if adds:
            top = max([seq, *(draft_seq_of(op) for op in adds)])
            last = adds[-1].get("draft")
            if result.added:
                item.draft_seq = top + 1
                texts = draft_texts(last)
                if texts is not None:
                    kept = {"seq": item.draft_seq, "values": kept_draft(texts)}
        if result.changed:
            item.view = build_view(
                item.state, item.context, item.floor_canvases, item.today, official=item.official
            )
            item.rev += 1
        after = _rows_by_id(item.view, item.state.loaded)
        changed = [row for row_id, row in after.items() if before.get(row_id) != row]
        gone = [row_id for row_id in before if row_id not in after]
        return {
            "rev": item.rev,
            "base": item.context.base,
            "rows": changed,
            "gone": gone,
            "order": list(after),
            "moved": dict(result.moved),
            "inserted": list(result.inserted),
            "added": [list(pair) for pair in result.added],
            "toast": result.toast,
            # 막힌 「호기 추가」 만 고칠 칸이 있는 「새 호기」 칸 머리 — 나머지 결과는 알림창(지금
            # `_grid_result`).
            "toastAt": (
                "new"
                if stamped
                and stamped[-1].get("op") == "add"
                and result.refused
                and not result.added
                else None
            ),
            "toastKind": (
                "warning"
                if result.dropped or result.refused
                else "success"
                if result.changed
                else "info"
            ),
            "draftSeq": item.draft_seq,
            "keptDraft": kept,
            "dropped": result.dropped,
            "refused": result.refused,
            "summary": _summary(item),
            "changes": changes_data(item.view),
            "loader": loader_payload(item) if result.changed else None,
            # 딸린 비가동 행이 바뀌었다(이름 바꿈 · 호기 지움 · 되돌리기) — 화면이 비가동 일정 작은
            # 편집표를 다시 읽는다(지금 `frames_changed` — 그 표의 편집표만 버린다).
            "tableChanged": bool(result.frames_changed[2]),
        }


def discard(item: EquipmentDraft) -> dict[str, Any]:
    """모두 버리기 — 저장본에서 다시 세운다(불러온 목록은 지킨다)."""
    from dataclasses import replace

    with item.lock:
        follow_today(item)
        loaded = item.state.loaded
        fresh = _fresh(item.database, item.session, item.today, item.handle)
        item.state = replace(fresh.state, loaded=loaded)
        item.view = build_view(
            item.state, item.context, item.floor_canvases, item.today, official=item.official
        )
        item.rev += 1
        return full_payload(item)


# --------------------------------------------------------------------------- 저장
def _blocking_count(item: EquipmentDraft, overlay: Mapping[str, str]) -> int:
    """저장을 막는 수 — 지금 `_blocking_count`(칸 결과의 막는 것 · 못 읽은 칸 초안 · 표 단위 오류).
    메모 없이 누름마다 처음부터 본다."""
    from capa_simulation.services.equipment_validation import equipment_master_issues

    try:
        issues = equipment_master_issues(
            item.state.frames[1], floor_canvases=item.floor_canvases, today=item.today
        )
    except ValueError:
        issues = ()
    table_errors, _others = table_extras(item.state)
    return sum(1 for issue in issues if issue.blocking) + len(overlay) + len(table_errors)


def save(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    """리비전 저장 — 지금 `save_equipment_buffer` 의 남길 벽 차례 그대로."""
    from capa_simulation.auth import grades
    from capa_simulation.components.equipment_data_workspace import (
        _example_baseline_rows,
        layout_edits,
        save_result_message,
        stale_save_reasons,
    )
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import (
        clear_equipment_snapshot_cache,
        clear_floor_layout_cache,
        get_equipment_repository,
    )
    from capa_simulation.persistence.equipment_repository import (
        EquipmentRevisionConflict,
        EquipmentSaveRequest,
    )
    from capa_simulation.services.equipment_grid import grid_index, prune_overlay
    from capa_simulation.services.space_layout_edit import (
        buffer_matches_saved,
        module_layout_message,
        module_layout_violations,
    )

    try:
        grades.require_all(["equipment.downtime"])
    except grades.REFUSALS as error:
        raise DraftError(403, *refusal_parts(error)) from error
    from capa_simulation.api import space_draft

    user, tab = _who()
    if space_draft.space_layout_pending(user, tab):
        # 같은 탭 Space 배치 편집이 남았다 — 저장하면 그 편집본이 말없이 버려진다(팝업 저장과 같은
        # 거절, `space_draft.SPACE_PENDING_REFUSAL`).
        raise DraftError(409, "space_pending", space_draft.SPACE_PENDING_REFUSAL)
    with item.lock:
        follow_today(item)
        state = item.state
        frames = state.frames
        session = item.session
        basis = session.save_basis()
        snapshot = session.snapshot
        if basis is None or snapshot is None:
            raise DraftError(
                409, "no_scenario", "설비 시나리오가 없어 설비 마스터를 저장하지 않았습니다."
            )
        index = grid_index(frames[1], state.saved[1], state.renames.units)
        overlay = prune_overlay(state.overlay, index)
        # 지금 「리비전 저장」 콜백의 앞 판정 — 막는 오류를 다시 세어(칸 결과 · 못 읽은 칸 · 표 단위
        # 오류) 있으면 그 수, 고친 것이 없으면 「고친 것이 없습니다」(쓰지 않음 · 거절 아님).
        blocking = _blocking_count(item, overlay)
        if blocking:
            return {
                "saved": False,
                "kind": "error",
                "message": BLOCKING_REFUSAL.format(count=blocking),
            }
        if not overlay and buffer_matches_saved(state.saved, frames, state.renames):
            return {"saved": False, "kind": "info", "message": NOTHING_TO_SAVE}
        if overlay:
            raise DraftError(409, "overlay", OVERLAY_REFUSAL.format(count=len(overlay)))
        leftovers = _example_baseline_rows(frames[0])
        if not leftovers.empty:
            raise DraftError(409, "examples", EXAMPLE_REFUSAL.format(count=len(leftovers)))
        violations = module_layout_violations(
            state.saved[1], frames[1], renames=state.renames.units, approved={}
        )
        if violations:
            raise DraftError(409, "module_layout", module_layout_message(violations))
        if basis.stale:
            lines = stale_save_reasons(frames[1], state.saved[1], state.renames.units, in_tab=False)
            if lines:
                raise DraftError(409, "stale", " ".join(lines))
        role: str | None = None
        if layout_edits(frames[1], state.saved[1], state.renames.units):
            role = "overlay" if not basis.official_scenario else "official"
        request = EquipmentSaveRequest(
            baseline=frames[0],
            equipment=frames[1],
            downtime=frames[2],
            equipment_scenario_id=basis.equipment_scenario_id,
            base_common_revision_id=snapshot.revision.revision_id,
            base_schedule_revision_id=(
                snapshot.schedule.schedule_revision_id if snapshot.schedule is not None else None
            ),
            renames=dict(state.renames.units),
            group_renames=dict(state.renames.groups),
            note=str(body.get("note") or ""),
            saved_by=str(body.get("saved_by") or "") or None,
            expected_release_no=basis.release_no,
            expected_layout_role=role,
        )
        repository = get_equipment_repository(item.database)
        try:
            result = repository.save_equipment(request)
        except EquipmentRevisionConflict as error:
            clear_equipment_snapshot_cache()
            raise DraftError(409, "conflict", bootstrap_error_message(error)) from error
        except grades.REFUSALS as error:
            raise DraftError(403, *refusal_parts(error)) from error
        except ValueError as error:
            raise DraftError(422, "invalid", bootstrap_error_message(error)) from error
        clear_equipment_snapshot_cache()
        clear_floor_layout_cache()
        wrote = (
            result.wrote_revision or result.floor_values_written or result.release_no is not None
        )
        if not wrote:
            from capa_simulation.components.equipment_data_workspace import NOTHING_SAVED_MESSAGE

            return {"saved": False, "kind": "info", "message": NOTHING_SAVED_MESSAGE}
        message = save_result_message(result, scenario_name=basis.scenario_name)
    # 새 저장본으로 편집본을 다시 세운다(불러온 목록은 저장 뒤 id 지도로 옮긴다).
    from dataclasses import replace

    from capa_simulation.services.equipment_grid import move_ids, save_id_map

    loaded = move_ids(item.state.loaded, save_id_map(item.view.index, frames[1]))
    user, _tab = _who()
    BOOK.close(item.handle.draft_id, user)
    reopened = open_draft({})
    again = BOOK.get(reopened["draft_id"], user)
    with again.lock:
        keep = set(again.view.index.live) | set(again.view.index.deleted)
        again.state = replace(again.state, loaded=tuple(row for row in loaded if row in keep))
        reopened = full_payload(again)
    # 쌍을 든 탭은 새 최신으로 옮긴다(지금 앱 — 저장한 세션이 새 리비전으로, 3차 eq-scenario).
    from capa_simulation.api.equipment_scenario_tools import follow_after_save

    follow = follow_after_save(
        basis.equipment_scenario_id,
        result.schedule.schedule_revision_id if result.schedule is not None else None,
    )
    return {"saved": True, "message": message, "draft": reopened, "follow": follow}


# --------------------------------------------------------------------------- 창구
def _reply(data: Any, status: int = 200) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope(data, status=status)


def _refuse(error: DraftError) -> JSONResponse:
    from capa_simulation.api.app import refusal

    return refusal(error.status, error.code, error.message)


async def _body(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if len(raw) > BODY_LIMIT:
        raise DraftError(413, "too_large", "보낸 편집이 너무 큽니다.")
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise DraftError(422, "bad_json", "본문이 JSON 이 아닙니다.") from error
    if not isinstance(value, dict):
        raise DraftError(422, "bad_json", "본문이 JSON 객체가 아닙니다.")
    return value


def _found(request: Request) -> EquipmentDraft:
    user, _tab = _who()
    return BOOK.get(str(request.path_params["draft_id"]), user)


async def open_route(request: Request) -> JSONResponse:
    """POST /equipment/drafts — 편집본을 연다(같은 사람 · 탭 · 저장본이면 같은 번호)."""
    query = dict(request.query_params)
    try:
        return _reply(await run_in_threadpool(open_draft, query))
    except DraftError as error:
        return _refuse(error)


async def read_route(request: Request) -> JSONResponse:
    """GET /equipment/drafts/{id} — 편집본 전체."""
    try:
        item = _found(request)
    except DraftError as error:
        return _refuse(error)

    def read() -> dict[str, Any]:
        with item.lock:
            return full_payload(item)

    return _reply(await run_in_threadpool(read))


async def load_route(request: Request) -> JSONResponse:
    """POST /equipment/drafts/{id}/load {kind · ids · missing · label | ids | unload | clear} —
    불러온 목록."""
    try:
        item = _found(request)
        body = await _body(request)
        return _reply(await run_in_threadpool(load, item, body))
    except DraftError as error:
        return _refuse(error)


async def ops_route(request: Request) -> JSONResponse:
    """POST /equipment/drafts/{id}/ops {ops} — 칸 op(지금 apply_ops 낱말 그대로)."""
    try:
        item = _found(request)
        body = await _body(request)
        ops = body.get("ops")
        if not isinstance(ops, list) or not all(isinstance(op, dict) for op in ops):
            raise DraftError(422, "bad_ops", "op 목록이 없습니다.")
        return _reply(await run_in_threadpool(apply, item, ops))
    except DraftError as error:
        return _refuse(error)


async def discard_route(request: Request) -> JSONResponse:
    """POST /equipment/drafts/{id}/discard — 모두 버리기."""
    try:
        item = _found(request)
        return _reply(await run_in_threadpool(discard, item))
    except DraftError as error:
        return _refuse(error)


async def save_route(request: Request) -> JSONResponse:
    """POST /equipment/drafts/{id}/save {note, saved_by} — 리비전 저장(감사
    `data_equipment_save`)."""
    try:
        item = _found(request)
        body = await _body(request)
        return _reply(await run_in_threadpool(save, item, body))
    except DraftError as error:
        return _refuse(error)


ROUTES: Final[tuple[Route, ...]] = (
    Route("/equipment/drafts", open_route, methods=["POST"]),
    Route("/equipment/drafts/{draft_id}", read_route, methods=["GET"]),
    Route("/equipment/drafts/{draft_id}/load", load_route, methods=["POST"]),
    Route("/equipment/drafts/{draft_id}/ops", ops_route, methods=["POST"]),
    Route("/equipment/drafts/{draft_id}/discard", discard_route, methods=["POST"]),
    Route("/equipment/drafts/{draft_id}/save", idempotent(save_route), methods=["POST"]),
)
