# Purpose: 설비 마스터 서버 편집본 창구(열기·불러오기·칸 op·버리기·리비전 저장)를 낸다.

"""설비 마스터 서버 편집본(결정 7 — 저장 안 한 편집본은 서버가 번호 뒤에 든다 · 12-02 끝 검토 R2
(가)).

지금 앱의 설비 마스터 탭은 편집본 세 표(기존 보유대수 · 설비 마스터 · 비가동 일정)를 Space 현황과
함께 쓰는 세션 칸 하나(`BUFFER_KEY`)에 두고 표 컴포넌트의 출납 op 를
`services.equipment_grid.apply_ops` 로 얹는다. 새 서버는 같은 서비스 함수를 그대로 부르고, 세 표 ·
이름 바꿈 · 못 읽은 칸 · 되돌리기는 그 탭의 **설비 편집본 하나**(`api.space_draft` — Space 배치 · 층
대기분 · FAB 대기분과 한 벌)에 든다. 이 모듈의 편집본 번호(`api.drafts.DraftHandles`)는 그 위의 표
모양(불러온 목록 · 칸 결과 · 오늘)이다 — `EquipmentDraft.state` 가 그 편집본을 읽고 쓴다.

- **열기**(`POST /equipment/drafts`): 요청 쌍의 설비 세션 저장본으로 그 탭 설비 편집본을 열고(남이
  저장했으면 다시 세움 — 가정 배치 다시 얹기 · 버림 알림 `discarded_notice` 는 Space 와 한 번), 그
  위에 표 모양을 세운다. 열쇠는 (사람, 브라우저 탭, 「equipment」, 설비 시나리오 쌍 토큰)이라 같은
  열쇠면 같은 번호다. 이 탭이 다른 쌍에 저장 안 한 설비 편집을 쥐고 있으면 409(지금
  `select_equipment_scenario` 의 거절 — 확인한 불러오기는 먼저 버린다).
- **표 모양**은 `build_grid_view` → `grid_data` · `loader_data` · `changes_data` 그대로다(칸 정의 ·
  잠금 · 바뀐 칸 · 오류 표지가 지금 표와 같다). 칸 결과(오류 · 경고)는 저장과 같은 인자(저장된
  캔버스에 Space 가 넓힌 캔버스를 얹은 값 — 지금 `effective_floor_canvases`)로
  `equipment_master_issues` 를 돌린다. 표 단위 오류 줄 · 다른 것 한 줄은 지금 `_table_errors` ·
  `_others` 꼴이다(모듈 묶음은 편집기 적용 묶음 승인을 보고, 다른 것 한 줄에 층 배치 · FAB 대기분이
  든다). 일정 확인 표지(`alerts`)는 지금 `_alerts` 와 같은 판정이다. 불러오기 줄 재료 · 불러오기는
  `api.equipment_loader` 몫이다.
- **표 밖 변경**(Space 적용 · 배치 변경만 버리기 · 다시 세움)은 요청마다 편집본 세대를 견주어 표
  모양을 다시 짓고, 표의 되돌리기를 비웠으면 한 번 알린다(지금 `_forget_grid_undo`). 편집본이 다른
  저장본으로 다시 섰으면(남의 저장 · 쌍 옮김) 옛 번호의 요청은 쓰지 않고 거절 아닌 답(200
  `draftMoved`)을 낸다 — 화면은 편집본을 다시 열 뿐 따로 알리지 않고(알림은 쌍 옮김 SB-14 · 다시
  세운 알림 하나 — 지금 앱은 그 회차 편집을 버린 알림 하나로 끝낸다), 다시 선 표는 앞 표의 불러온
  목록을 잇는다(`_carried` — 지금 `GRID_LOADED_KEY` 는 편집본을 다시 세워도 남는다).
- **남의 저장 뒤 첫 조작**(칸 op · 불러오기 · 되돌리기 · 작은 편집표 「편집본에 적용」 · 엑셀 ·
  CSV 「편집본에 넣기」 · 비가동 「삭제 확정」 · 모두 버리기 · 호기 상세 · 예시 행 지우기): 같은
  쌍의 저장본 토큰이 옮았으면 그 누름을 얹지 않고 최신 저장본으로 다시 연 편집본을 200
  `draftReopened` 로 싣는다(`reopen_after_others_save` — 지금 앱이 다음 조작에 다시 세우는 것과
  같은 때, 버림 알림 · 「다시 열었습니다」 한 번 · 작은 편집표 거절 글).
- **op**(`POST /equipment/drafts/{id}/ops`): `apply_ops` 의 op 낱말(cell · paste · set · shift ·
  delete · restore · revert · official · include · add · undo) 그대로 받고, 응답은 **바뀐 줄만**(줄
  payload · 사라진 줄 · 옮김 지도 · 결과 글 · 수)이다(screens-equip 2-1 ⑨ — 칸마다 표 전체를 받지
  않는다).
- **저장**(`POST /equipment/drafts/{id}/save`): 지금 「리비전 저장」 콜백의 앞 판정(막는 수 · 고친
  것 없음)과 이 누름이 남의 저장을 처음 알아챘는지(다시 세우고 `common_conflict_reopened` 로 거절)
  뒤에 세 창구가 함께 쓰는 저장(`space_draft.save` — 지금 `save_equipment_buffer`: FAB 먼저 · 세 표
  · 층 값 한 트랜잭션, 감사 `data_equipment_save`)을 부른다. 저장 뒤 새 저장본으로 편집본을 다시
  세운다.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api.drafts import DraftHandle, DraftHandles, DraftKey
from capa_simulation.api.write_gate import idempotent, refusal_parts, screen_refusal

if TYPE_CHECKING:
    from capa_simulation.api.space_draft import SpaceDraft
    from capa_simulation.equipment_scenario_activation import EquipmentSession
    from capa_simulation.services.equipment_grid import GridContext, GridState, GridView

_LOGGER = logging.getLogger(__name__)

BODY_LIMIT: Final = 2_000_000
OPS_PER_REQUEST: Final = 500
# 저장 안 한 편집본을 든 탭이 다른 설비 시나리오 쌍으로 편집본을 열 때 — 지금
# `select_equipment_scenario` 의 거절 글(확인한 불러오기는 …/edits/discard 로 먼저 버린다).
UNSAVED_SWITCH_REFUSAL: Final = (
    "저장하지 않은 설비 편집이 있습니다 — 「변경을 버리고 불러오기」 를 체크한 뒤 불러오세요."
)
# 같은 탭의 다른 요청(Space 화면 · 확인한 불러오기)이나 남의 저장 뒤 쌍 옮김이 설비 편집본을 다른
# 저장본에서 다시 세웠다 — 옛 번호의 표 요청은 쓰지 않는다. 창구는 이 거절을 거절 아닌 답(200
# `{MOVED_ANSWER: true}` — `answer_refusal`)으로 내고 화면은 편집본을 다시 연다(글은 화면에
# 서지 않는다).
MOVED: Final = "draft_moved"
MOVED_ANSWER: Final = "draftMoved"
MOVED_REFUSAL: Final = "설비 편집본이 새 저장본에서 다시 섰습니다 — 설비 마스터를 다시 엽니다."
# 남의 저장(같은 쌍의 저장본 토큰이 옮음) 뒤 이 탭의 첫 조작(칸 고침 · 불러오기 · 작은 편집표
# 「편집본에 적용」)이 받는 답 — 그 누름은 옛 편집본 위의 것이라 얹지 않고 최신 저장본으로 다시 연
# 편집본 전체를 `{REOPENED_ANSWER: <편집본 전체>}` 로 싣는다(others-save (나) — 지금
# `ensure_equipment_drafts` 가 회차마다 저장본 토큰을 보고 다음 조작에 다시 세움). 화면은 그
# 편집본을 들이고 알린다(버린 편집이 있으면 EQ-05, 없으면 「… 다시 열었습니다」 한 번).
REOPENED_ANSWER: Final = "draftReopened"
# 작은 편집표 「편집본에 적용」 이 남의 저장을 처음 알아챘을 때의 거절 글 — 지금
# `render_small_editor` submit 의 drafts_replaced 갈래 글 그대로(지금 앱 파일은 글을 상수로 두지
# 않아 여기 둔다).
SMALL_EDITOR_REOPENED: Final = (
    "다른 사용자가 먼저 저장해 이번 제출은 반영하지 않았습니다. 최신 저장본으로 다시 "
    "열었으니 확인한 뒤 다시 고치세요."
)


def session_snapshot(session: Any) -> Any:
    """편집본을 세울 저장본 — 저장된 설비 데이터가 없으면(빈 설비 DB · 첫 데이터) 빈 세 표
    저장본이다. 지금 `ensure_equipment_drafts` 가 저장본이 없을 때 빈 세 표(empty_equipment_baseline
    · _master · empty_downtime_schedule)로 편집본을 세우고 그 출발점을 `EMPTY_REVISION_TOKEN` 으로
    드는 것과 같다 — 첫 「리비전 저장」 은 저장소가 공통 리비전 없음(EMPTY_REVISION_TOKEN)과 맞대
    쓴다."""
    if session.snapshot is not None:
        return session.snapshot
    return _empty_snapshot()


def _empty_snapshot() -> Any:
    from datetime import datetime

    from capa_simulation.persistence.equipment_repository import (
        EMPTY_REVISION_TOKEN,
        EquipmentRevisionSummary,
        EquipmentSnapshot,
    )
    from capa_simulation.services.equipment_contract import (
        empty_downtime_schedule,
        empty_equipment_baseline,
        empty_equipment_master,
    )

    return EquipmentSnapshot(
        revision=EquipmentRevisionSummary(
            revision_id=EMPTY_REVISION_TOKEN,
            revision_no=0,
            note=None,
            baseline_row_count=0,
            equipment_row_count=0,
            downtime_row_count=0,
            created_at=datetime(1970, 1, 1),
        ),
        baseline=empty_equipment_baseline(),
        equipment=empty_equipment_master(),
        downtime=empty_downtime_schedule(),
    )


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
# 설비 DB 를 읽지 못해 편집본을 열지 못함(열기 창구는 200 + `unreadable` — `open_route`).
UNREADABLE: Final = "unreadable"
# 표 밖이 편집본을 바꿔 표의 되돌리기를 비웠을 때(지금 `_forget_grid_undo` 의 알림).
GRID_UNDO_CLEARED: Final = (
    "표 밖에서 편집본을 바꿔 표의 되돌리기를 비웠습니다 — 고친 값은 그대로입니다"
)
# 남의 저장 뒤 다시 연 표가 고치던 편집은 남기고 되돌리기는 비웠을 때 — 함께 버린 편집이 있을 수
# 있어 「고친 값은 그대로」 라 하지 않는다(무엇이 남았나는 EQ-05 가 말한다).
REOPENED_UNDO_CLEARED: Final = "표를 다시 열며 「한 단계 되돌리기」 를 비웠습니다"
# 남의 저장을 처음 알아챈 일정 누름의 결과 글 — 친 칸도 다시 연 표에 얹었다(EQ-05 의 수는 고치던
# 편집만 센다) · 그 가운데 남이 지운 호기의 몫은 버렸다.
LATE_LAID: Final = "방금 고친 칸도 얹었습니다"
LATE_GONE: Final = "공통 대장에서 빠진 호기 {count:,}대({names})에 방금 고친 것은 버렸습니다"
# 「최신 rN 불러오기(변경 버림)」 단추 풍선 — 지금 `render_load_latest_button` 의 help 글.
LOAD_LATEST_HELP: Final = (
    "저장하지 않은 설비 편집(공통 칸 편집 포함)을 모두 버리고 이 설비 시나리오의 최신 "
    "r{latest_no} 위에서 다시 엽니다 — 공통 칸 편집을 살리려면 버려질 칸을 되돌려 먼저 "
    "저장합니다."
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
    """설비 마스터 표 모양 — 번호 뒤에 서버가 드는 것. 세 표 · 이름 바꿈 · 못 읽은 칸 · 되돌리기는
    그 탭 설비 편집본(`api.space_draft`)의 것을 `state` 로 읽고 쓴다."""

    handle: DraftHandle
    database: str
    session: EquipmentSession
    context: GridContext
    # 마지막 요청의 업무 오늘 — 요청마다 `follow_today` 가 다시 맞춘다(연 날을 쥐지 않는다 — R3 ㄷ).
    today: date
    # 저장된 층 캔버스(연 때) — 표 판정 · 칸 결과는 여기에 편집본의 층 캔버스 대기분을 얹은
    # `floor_canvases`(지금 `effective_floor_canvases`)를 쓴다.
    stored_canvases: dict[Any, Any]
    floor_canvases: dict[Any, Any] = field(default_factory=dict)
    view: Any = None
    rev: int = 0
    # 질의 `today`(스위치 `CAPA_WEB_TODAY_QUERY` — 시험 · 지문 판)로 연 편집본은 그 날에 묶는다.
    today_pinned: bool = False
    # 연 요청이 실은 설비 시나리오 쌍(`X-Capa-Eq` — 없으면 None = 새 세션 기본값).
    pair: tuple[str, str | None] | None = None
    # 「새 호기」 초안 번호 — `GridState.draft_seq` 는 `apply_ops` 가 돌려준 상태에 실리지 않아 여기
    # 들고 op 마다 얹는다(지금 화면은 세션 초안 번호 — `_new_draft`).
    draft_seq: int = 0
    # 일정 확인이 볼 공식 스냅샷(가정 설비 시나리오만 — 지금 페이지 `official_snapshot`).
    official: Any = None
    # 못 찾은 설비명(설비명 불러오기만, 다음 불러오기 · 목록 비우기까지 — 지금 `MISSING_KEY`).
    missing: tuple[str, ...] = ()
    # 표에 불러온 줄 id(지금 `GRID_LOADED_KEY`).
    loaded: tuple[str, ...] = ()
    # 그 탭 설비 편집본의 잠금(`space_draft.STORE.tab_lock` — 다시 들어가도 됨).
    lock: Any = None
    # 표 모양을 지은 설비 편집본 (번호, 세대) — 다르면 표 밖이 바꾼 것이다.
    synced: tuple[str, int] | None = None
    # 다음 전체 답에 한 번 싣는 결과 글(표 밖이 되돌리기를 비움).
    pending_result: str | None = None
    # 이 표의 배치 칸 판정(`SpaceEditMode` — 지금 `space_edit_mode(session, stamped_role=
    # live_layout_role())`). 요청마다 `follow_layout` 이 세션 · 살아 있는 찍힌 역할로 다시 맞춘다.
    layout: Any = None
    # 화면이 마지막으로 받은 판정(전체 답 · op 답이 머리 줄 재료를 실을 때 적는다) — op 답이 이것과
    # 다르면(그 사이 남의 발행 · 찍힘 걷힘) `layoutMoved` 로 편집본 전체를 다시 받게 한다.
    sent_layout: Any = None
    # 비활성 층 경고 메모 — (편집본 설비 마스터, 저장본 설비 마스터, 층 상태 줄, 글). 두 표가 같은
    # 개체이고 층 상태가 같으면 다시 세지 않는다(op 답마다 붙는 머리 재료 — 3천 대 한 번 ~9 ms).
    inactive_memo: Any = None
    # 다음 전체 답에 한 번 싣는 저장 구획 결과 줄(쌍 옮김을 처음 알아챈 「리비전 저장」 거절 —
    # 화면의 설비 마스터가 새 쌍으로 다시 서며 앞 화면의 결과 줄을 잃지 않게, `_first_notice`).
    carried_save: dict[str, str] | None = None

    @property
    def user(self) -> str:
        return self.handle.key.user

    @property
    def tab(self) -> str:
        return self.handle.key.tab

    @property
    def token(self) -> str:
        return self.handle.key.target

    @property
    def stood(self) -> tuple[str, str | None]:
        """이 표가 선 쌍 — 쌍 없이(새 세션 기본값) 열었으면 그때 기본값이던 쌍."""
        return self.pair or (self.session.scenario_id or "", self.session.schedule_revision_id)

    def buffer(self) -> SpaceDraft:
        """이 표가 쓰는 그 탭 설비 편집본. 없으면(Space 「모두 버리기」 · 제 저장 뒤) 이 표의
        저장본에서 다시 세우고, 다른 저장본에서 다시 섰으면 `draft_moved`(창구는 200 `draftMoved`
        — `answer_refusal`)."""
        from capa_simulation.api import pair_move, space_draft

        if self.pair is not None and pair_move.moved_from(self.pair) is not None:
            # 이 탭이 그 쌍에서 옮겼다(남의 저장 뒤 합쳐지지 않음 — `pair_move` 가 그 탭 편집본을
            # 버렸다) — 옛 쌍의 편집본을 다시 세우지 않는다(화면이 옮긴 쌍으로 다시 연다).
            raise DraftError(409, MOVED, MOVED_REFUSAL)
        held = space_draft.peek(self.user, self.tab)
        if held is None:
            snapshot = session_snapshot(self.session)
            held = space_draft._fresh(
                space_draft.Basis(self.session, snapshot), self.user, self.tab
            )
            held.pair = self.pair
            space_draft.STORE.put((self.user, self.tab), held)
        if held.token != self.token:
            raise DraftError(409, MOVED, MOVED_REFUSAL)
        return held

    @property
    def state(self) -> GridState:
        from capa_simulation.services.equipment_grid import GridState

        held = self.buffer()
        return GridState(
            frames=held.frames,
            saved=held.saved,
            renames=held.pending_renames(),
            overlay=dict(held.overlay),
            undo=tuple(held.undo),
            loaded=self.loaded,
            draft_seq=self.draft_seq,
            included=held.included,
            copied=held.copied,
        )

    @state.setter
    def state(self, value: GridState) -> None:
        """표 op · 작은 편집표 · 일괄 삭제 · 엑셀·CSV 넣기의 결과를 설비 편집본에 쓴다 — 세 표 ·
        이름 바꿈 · 못 읽은 칸 · 되돌리기 가운데 바뀐 것이 있으면 세대를 올린다(지금
        `apply_master_grid_result` · `_remember_edits` 의 세대 규칙 — 내용이 그대로면 올리지
        않는다). 되돌리기 단계는 같은 물건인지로 견준다(`_same_steps`). 표 모양은 부르는 쪽이
        `rebuild_view` 로 다시 짓는다(그때 표가 본 세대를 적는다)."""
        from capa_simulation.components.equipment_data_workspace import same_frame_content

        held = self.buffer()
        frames_moved = any(
            new is not old and not same_frame_content(old, new)
            for old, new in zip(held.frames, value.frames, strict=True)
        )
        renames = value.renames if value.renames else None
        changed = (
            frames_moved
            or held.pending_renames() != value.renames
            or dict(held.overlay) != dict(value.overlay)
            or not _same_steps(held.undo, value.undo)
            or (held.included, held.copied) != (value.included, value.copied)
        )
        if any(new is not old for old, new in zip(held.frames, value.frames, strict=True)):
            # 표가 그대로인 쓰기(행 불러오기 등)는 표 묶음을 새로 짓지 않는다 — 편집본 수명 표지
            # (`draft_life._signature`)가 고침으로 읽지 않게.
            held.frames = (value.frames[0], value.frames[1], value.frames[2])
        held.renames = renames
        held.overlay = dict(value.overlay)
        held.undo = tuple(value.undo)
        held.included, held.copied = frozenset(value.included), frozenset(value.copied)
        self.loaded = tuple(value.loaded)
        if changed:
            held.bump()


def _same_steps(old: Sequence[Any], new: Sequence[Any]) -> bool:
    """되돌리기 묶음이 같은 단계들인가 — 단계는 옛 표(DataFrame)를 들어 값으로 견주면 참 · 거짓이
    정해지지 않아 멈춘다(통째 단계 · 지운 줄을 든 단계)."""
    return len(old) == len(new) and all(a is b for a, b in zip(old, new, strict=True))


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
        """표 모양과 그 밑 설비 편집본(`space_draft.STORE` — 한 벌) · 탭의 쌍 옮김 기록을 함께
        비운다."""
        from capa_simulation.api import pair_move, space_draft

        with self._lock:
            self.handles = DraftHandles()
            self._drafts.clear()
            self._slots.clear()
        space_draft.STORE.clear()
        pair_move.clear()


BOOK: Final = EquipmentDraftBook()


def _who() -> tuple[str, str]:
    from capa_simulation.api import grid_drafts

    return grid_drafts._who()


# --------------------------------------------------------------------------- 세우기
def _include_fields(database: str, session: EquipmentSession) -> dict[str, Any]:
    """표 조건 가운데 「일정 없음」 표지와 「이 시나리오에 넣기」 재료 — 이 시나리오에 일정 행이
    없는 저장본 설비명과, 공식 설비 시나리오의 그 호기 일정 일곱 칸 · 비가동(호기 키로 맞댐). 일정
    없이 연 세션은 모든 호기가 일정 없음이라 표지를 세우지 않는다. 공식 시나리오에서는 복사할 곳이
    없어 빈 일정으로 넣는다."""
    import pandas as pd

    from capa_simulation.api.equipment_loader import confirmation_official
    from capa_simulation.services.equipment_contract import (
        EQUIPMENT_ID_COLUMN,
        SCENARIO_SCHEDULE_COLUMNS,
    )

    snapshot = session.snapshot
    names = frozenset() if snapshot is None or session.unmerged else snapshot.unscheduled_units
    fields: dict[str, Any] = {"unscheduled": names, "include_cells": {}, "include_downtime": {}}
    official = confirmation_official(database, session) if names else None
    if snapshot is None or official is None:
        return fields

    def plain(value: Any) -> Any:
        # 표 조건은 요청마다 같은지 견준다 — 결측(NA · NaT)은 견줄 수 있는 None 으로.
        return None if value is None or bool(pd.isna(value)) else value

    known = {key: name for name, key in official.unit_key_pairs}
    here = {
        known[key]: name
        for name, key in snapshot.unit_key_pairs
        if name in names and key in known and known[key] not in official.unscheduled_units
    }
    rows = official.equipment.loc[official.equipment[EQUIPMENT_ID_COLUMN].isin(list(here))]
    for row in rows.to_dict(orient="records"):
        fields["include_cells"][here[str(row[EQUIPMENT_ID_COLUMN])]] = tuple(
            plain(row[column]) for column in SCENARIO_SCHEDULE_COLUMNS
        )
    events = official.downtime.loc[official.downtime[EQUIPMENT_ID_COLUMN].isin(list(here))]
    for row in events.to_dict(orient="records"):
        name = here[str(row[EQUIPMENT_ID_COLUMN])]
        event = {
            str(column): plain(value)
            for column, value in row.items()
            if column != EQUIPMENT_ID_COLUMN
        }
        fields["include_downtime"][name] = (*fields["include_downtime"].get(name, ()), event)
    return fields


def _session_fields(database: str, session: EquipmentSession, layout: Any) -> dict[str, Any]:
    """표 조건 가운데 세션 · 배치 판정(`layout` — `SpaceEditMode`)에서 나오는 칸 — 지금
    `equipment_master_tab.grid_context` 의 그 몫(잠금 글은 세션에서 — 낡음 · 일정 없이 엶 · 배치
    잠금, 가정 배치면 공식 자리 · 공식 일곱 칸)."""
    from capa_simulation.components.equipment_data_workspace import (
        _official_places_by_name,
        _stale_lock_message,
        official_layout_cells,
        stale_delete_lock,
    )
    from capa_simulation.equipment_scenario_activation import UNMERGED_LOCK_REASON
    from capa_simulation.persistence.equipment_cache import load_official_equipment_snapshot

    snapshot = session_snapshot(session)
    basis = session.save_basis()
    stale = basis is not None and basis.stale
    stale_lock: str | None = None
    if stale and basis is not None:
        stale_lock = _stale_lock_message(basis)
    elif session.unmerged:
        stale_lock = session.notice or UNMERGED_LOCK_REASON
    overlay = layout.layout == "overlay"
    official = load_official_equipment_snapshot(database) if overlay else None
    return {
        "scenario_name": basis.scenario_name if basis is not None else None,
        "official": basis is None or basis.official_scenario,
        "stale_lock": stale_lock,
        "delete_lock": stale_delete_lock(basis) if stale and basis is not None else None,
        "layout_lock": layout.master_tab_lock_reason if layout.layout == "locked" else None,
        "new_rows_locked": stale or session.unmerged,
        "official_places": _official_places_by_name(snapshot) if overlay else {},
        "official_cells": official_layout_cells(snapshot, official) if overlay else {},
        **_include_fields(database, session),
    }


def _context(
    database: str, session: EquipmentSession, today: date, layout: Any
) -> tuple[Any, dict[Any, Any]]:
    """`equipment_master_tab.grid_context` 와 같은 표 조건 — 배치 판정(`layout`)은 그 탭 설비
    편집본의 살아 있는 찍힌 역할로 낸 것(`layout_mode`)."""
    from capa_simulation.persistence.equipment_cache import (
        load_floor_layout_canvases,
        load_floor_states,
    )
    from capa_simulation.services.equipment_grid import GridContext
    from capa_simulation.services.floor_state import floors_by_building, master_location_options

    snapshot = session_snapshot(session)
    floor_states = load_floor_states(database)
    floor_canvases = dict(load_floor_layout_canvases(database))
    location = master_location_options(floor_states, snapshot.equipment)
    context = GridContext(
        base=f"{snapshot.token}#1",
        location_options=(tuple(location[0]), tuple(location[1])) if location else None,
        floors_by_building=floors_by_building(floor_states),
        floor_canvases=floor_canvases,
        today=today,
        **_session_fields(database, session, layout),
    )
    return context, floor_canvases


def layout_mode(session: EquipmentSession, held: Any) -> Any:
    """설비 마스터 표 배치 칸 판정 — 지금 `space_edit_mode(session, stamped_role=
    live_layout_role())`(Space 와 한 판정 — 찍힌 역할은 그 탭 설비 편집본 하나의 것)."""
    from capa_simulation.api import space_draft
    from capa_simulation.equipment_scenario_activation import space_edit_mode

    return space_edit_mode(session, stamped_role=space_draft.live_role(held))


def same_pair(item: EquipmentDraft) -> bool:
    """이 요청이 실은 쌍이 이 표의 쌍인가. 쌍 없이(새 세션 기본값) 연 표에 그때 기본값이던 쌍을 실은
    요청(남의 발행 뒤 수명 문지기가 그 탭 편집이 선 쌍으로 읽은 요청 — `draft_life`)이면 그 쌍을
    든다(같은 저장본 — 그 탭 설비 편집본 `open_draft` 와 같은 규칙)."""
    from capa_simulation.api.equipment_scenarios import requested_pair

    requested = requested_pair()
    if requested == item.pair:
        return True
    held = item.session
    if item.pair is None and requested == (held.scenario_id, held.schedule_revision_id):
        item.pair = requested
        return True
    return False


def _fresh_session(item: EquipmentDraft) -> EquipmentSession:
    """이 요청의 설비 세션 — 지금 앱은 회차마다 세션을 다시 읽는다(남의 발행 · 저장으로 역할 ·
    낡음이 바뀜). 같은 쌍 · 같은 저장본(토큰)일 때만 갈아 끼운다 — 저장본이 옮았으면 편집본 열기 ·
    다시 세움 길이 맡는다. 목록이 그대로면 쥔 세션 그대로."""
    from capa_simulation.api.equipment_scenarios import open_session

    if not same_pair(item):
        return item.session
    session = open_session(item.database, item.pair)
    snapshot = session_snapshot(session)
    if snapshot.token != item.token:
        return item.session
    held = item.session
    if (
        session.catalog == held.catalog
        and session.scenario == held.scenario
        and session.schedule_revision_id == held.schedule_revision_id
    ):
        return held
    return session


def follow_layout(item: EquipmentDraft) -> bool:
    """세션 · 배치 칸 판정을 이 요청의 것으로 맞춘다(지금 앱 회차마다 `space_edit_mode(session,
    stamped_role=live_layout_role())`) — 남의 발행으로 역할이 바뀌었거나(찍힌 역할과 다르면 잠금),
    Space 가 배치 편집을 버려 찍힘이 걷혔으면 표 조건(잠금 글 · 공식 자리)을 다시 짓는다. 표 조건이
    바뀌었으면 참(부르는 쪽이 표 모양을 다시 짓는다). 부르는 쪽이 item.lock 을 든다."""
    from dataclasses import replace

    session = _fresh_session(item)
    layout = layout_mode(session, item.buffer())
    if session is item.session and layout == item.layout:
        return False
    fields = _session_fields(item.database, session, layout)
    item.session = session
    item.layout = layout
    if all(getattr(item.context, name) == value for name, value in fields.items()):
        return False
    item.context = replace(item.context, **fields)
    return True


# 지금 탭의 배치 잠김 표지(`LAYOUT_LOCK_MARK` — 「:material/lock: 배치 잠김」)를 아이콘 · 글로.
_MARK_PARTS: Final = re.compile(r"^:material/([a-z_]+):\s*(.+)$")


def layout_payload(item: EquipmentDraft) -> dict[str, Any]:
    """머리 줄 재료 — 표 고르기 풍선(`head_help` — 배치 칸 저장 자리), 잠긴 회차의 「배치
    잠김」 표지와 풍선(`layout_lock_help` — 무엇이 잠기는지 + 까닭). 새 화면은 마크다운을 그리지
    않아 맨 글."""
    from capa_simulation.api.space_draft import plain_text
    from capa_simulation.components.equipment_master_tab import (
        LAYOUT_LOCK_MARK,
        head_help,
        layout_lock_help,
    )

    layout = item.layout
    locked = layout.layout == "locked"
    parts = _MARK_PARTS.match(LAYOUT_LOCK_MARK)
    mark = {"icon": parts.group(1), "text": parts.group(2)} if parts else {"text": LAYOUT_LOCK_MARK}
    return {
        "mode": layout.layout,
        "headHelp": plain_text(head_help(layout.layout)),
        "mark": mark if locked else None,
        "lock": plain_text(layout_lock_help(layout.master_tab_lock_reason)) if locked else None,
    }


def table_extras(
    state: GridState,
    held: Any = None,
    context: GridContext | None = None,
    layout: str | None = None,
) -> tuple[tuple[str, ...], str]:
    """표 단위 오류 줄과 「저장 전 변경」 의 다른 것 한 줄 — 지금 `_table_errors` · `_others`
    (`equipment_master_tab`)의 편집본 몫(기존 보유대수 · 비가동 일정 정규화 · 예시 행 · 두 표 바뀐
    행 수)을 같은 함수로 낸다. 모듈 묶음 바둑판 줄도 지금 `_table_errors` 처럼 고칠 것 끝에
    싣는다(같은 판정 `module_layout_violations` — 승인은 그 편집본의 편집기 적용 묶음, 지금
    `saved_master_violations`). 가정 배치 회차(`layout` 이 overlay)면 공식 층이 다른 호기를
    한 묶음으로 묶는 고침 줄도 싣는다(지금 `assumption_group_refusal` — 저장소가 같은 글로
    거부할 것을 먼저, 배치 차이가 없는 갓 복제는 공식 = 저장본). 낡은 세션(`context.delete_lock`)
    이면 낡기 전에 지운 호기 · 고친 일정 칸 · 넣은 호기 줄도 싣는다(`space_draft.stale_lines` —
    저장이 같은 판정으로 막는다).
    다른 것 한 줄에는 그 편집본의 층 배치 대기분 · FAB 대기분도 든다(지금 한 버퍼 — 「… — 함께
    저장됩니다」). `held` 는 그 탭 설비 편집본(없으면 표 몫만)."""
    from capa_simulation.api import space_draft
    from capa_simulation.api.equipment_tables import others_line, table_errors
    from capa_simulation.components.equipment_data_workspace import layout_lock_origins
    from capa_simulation.services.layout_overlay import assumption_group_refusal
    from capa_simulation.services.space_layout_edit import (
        module_layout_message,
        module_layout_violations,
    )

    errors = table_errors(state.frames)
    approved = held.module_layouts if held is not None else {}
    violations = module_layout_violations(
        state.saved[1], state.frames[1], renames=state.renames.units, approved=approved
    )
    if violations:
        errors = (*errors, module_layout_message(violations))
    if layout == "overlay":
        frame, saved, units = state.frames[1], state.saved[1], state.renames.units
        found = assumption_group_refusal(
            frame,
            saved,
            layout_lock_origins(frame, saved, units),
            context.official_places if context is not None else {},
        )
        if found is not None:
            errors = (*errors, f"{found[1]} · Main 설비 — {found[0]}")
    if context is not None and context.delete_lock:
        errors = (
            *errors,
            *space_draft.stale_lines(
                state.frames[1],
                state.saved[1],
                state.renames.units,
                state.included,
                in_tab=True,
            ),
        )
    return errors, others_line(state.frames, state.saved, held)


def build_view(
    state: GridState,
    context: GridContext,
    canvases: Any,
    today: date,
    *,
    official: Any = None,
    held: Any = None,
    layout: str | None = None,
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
    table_errors, others = table_extras(state, held, context, layout)
    source = GridSource(
        frames=state.frames,
        saved=state.saved,
        renames=state.renames,
        overlay=state.overlay,
        issues=issues,
        alerts=confirmation_alerts(state.frames[1], official, state.renames.units, today),
        table_errors=table_errors,
        others=others,
        included=state.included,
    )
    return build_grid_view(source, context)


def _layout_of(item: EquipmentDraft) -> str | None:
    """그 회차 배치 칸 판정의 꼴(official · overlay · locked) — 판정 전이면 None."""
    return None if item.layout is None else str(item.layout.layout)


def rebuild_view(item: EquipmentDraft) -> None:
    """그 탭 설비 편집본으로 표 모양을 다시 짓고, 미저장 셈이 쓸 고침 수(칸 고침 + 다른 두 표)를 그
    편집본 세대에 적는다. 부르는 쪽이 item.lock 을 든다."""
    from capa_simulation.api.equipment_tables import others_line
    from capa_simulation.services.equipment_grid import change_counts

    held = item.buffer()
    state = item.state
    item.view = build_view(
        state,
        item.context,
        item.floor_canvases,
        item.today,
        official=item.official,
        held=held,
        layout=_layout_of(item),
    )
    counts = change_counts(item.view)
    tables = 1 if others_line(state.frames, state.saved) else 0
    held.master_count = (held.generation, int(counts.total) + tables)
    item.synced = (held.draft_id, held.generation)


def _snapshot_token(snapshot: Any) -> str | None:
    return None if snapshot is None else str(snapshot.token)


def follow_official(item: EquipmentDraft) -> bool:
    """가정 설비 시나리오 편집본이 볼 공식 스냅샷을 이 요청의 것으로 맞춘다 — 남이 공식 일정을
    저장해 공식 스냅샷이 바뀌었으면 일정 확인 재료(`official`)와 가정 배치 잠금 칸(`GridContext.
    official_cells`) · 「이 시나리오에 넣기」 가 복사할 일정(`_include_fields`)을 새 공식으로 바꾸고
    참을 돌려준다(부르는 쪽이 표 모양을 다시 짓는다). 지금 앱은 회차마다 `official_snapshot_for` 를
    다시 읽는다. 가정 쌍의 저장본 토큰은 그대로라 편집본 열쇠는 바꾸지 않는다(바꾸면 남의 저장으로
    알아 저장 안 한 편집을 버린다). 부르는 쪽이 item.lock 을 든다."""
    from dataclasses import replace

    if not item.session.is_assumption:
        return False
    from capa_simulation.api.equipment_loader import confirmation_official

    official = confirmation_official(item.database, item.session)
    if _snapshot_token(official) == _snapshot_token(item.official):
        return False
    item.official = official
    if item.context.unscheduled:
        item.context = replace(item.context, **_include_fields(item.database, item.session))
    if item.context.official_cells:
        from capa_simulation.components.equipment_data_workspace import official_layout_cells
        from capa_simulation.persistence.equipment_cache import load_official_equipment_snapshot

        snapshot = item.session.snapshot
        layout_official = load_official_equipment_snapshot(item.database)
        item.context = replace(
            item.context, official_cells=official_layout_cells(snapshot, layout_official)
        )
    return True


def _follow_buffer(item: EquipmentDraft) -> bool:
    """표 밖(Space 적용 · 배치 변경만 버리기 · Space 「모두 버리기」)이 그 탭 설비 편집본을 바꿨으면
    표를 그 편집본에 맞춘다 — 층 캔버스 대기분을 얹은 캔버스로 표 판정 · 칸 결과를 보고, 없어진 줄의
    불러온 id · 칸 초안을 걷고, 표의 되돌리기를 비웠으면(남의 저장 뒤 편집을 다시 얹은 때도) 다음
    전체 답에 한 번 알린다(지금 `_forget_grid_undo`). 바뀌었으면 참(부르는 쪽이 표 모양을 다시
    짓는다)."""
    from dataclasses import replace

    from capa_simulation.persistence.equipment_cache import load_floor_layout_canvases
    from capa_simulation.services.equipment_grid import grid_index, prune_overlay

    held = item.buffer()
    # 저장된 층 캔버스는 요청마다 다시 읽는다(쓰기 세대 캐시) — 층 값만 쓴 저장(새 리비전 없음 —
    # 저장본 토큰 그대로라 같은 표)도 넓힌 캔버스가 표 판정에 선다.
    stored = dict(load_floor_layout_canvases(item.database))
    canvases = {**stored, **held.canvases}
    moved = canvases != item.floor_canvases
    if moved:
        item.stored_canvases = stored
        item.floor_canvases = canvases
        item.context = replace(item.context, floor_canvases=canvases)
    if item.synced == (held.draft_id, held.generation):
        return moved
    index = grid_index(held.frames[1], held.saved[1], held.pending_renames().units)
    keep = set(index.live) | set(index.deleted)
    item.loaded = tuple(row for row in item.loaded if row in keep)
    pruned = prune_overlay(held.overlay, index)
    if pruned != held.overlay:
        held.overlay = pruned
    if held.undo_cleared:
        held.undo_cleared = False
        item.pending_result = REOPENED_UNDO_CLEARED if held.rebuilt_note else GRID_UNDO_CLEARED
    return True


def follow_today(item: EquipmentDraft) -> None:
    """편집본의 「오늘」 을 이 요청의 업무 오늘(`app.business_today`)로 맞춘다 — 날이 바뀌었으면 표
    조건(`GridContext.today` — 칸 op 판정)과 칸 결과(실적 > 오늘 등)를 새 날로 다시 짓는다. 저장 앞
    막는 수 · 모두 버리기도 이 값을 쓴다(지금 앱은 회차마다 오늘을 다시 읽는다). 질의 `today` 로 연
    편집본은 그 날에 묶여 있다. 가정 설비 시나리오면 공식 스냅샷도 이 요청의 것으로 맞춘다
    (`follow_official`). 그 탭 설비 편집본이 표 밖에서 바뀌었으면 표를 맞추고(`_follow_buffer`),
    세션 · 배치 칸 판정을 이 요청의 것으로 맞춘다(`follow_layout` — 남의 발행 · 찍힘 걷힘).
    부르는 쪽이 item.lock 을 든다."""
    from dataclasses import replace

    from capa_simulation.api import space_editor

    rebuild = _follow_buffer(item)
    rebuild = follow_layout(item) or rebuild
    rebuild = follow_official(item) or rebuild
    if not item.today_pinned:
        today = space_editor._business_today()
        if today != item.today:
            item.today = today
            item.context = replace(item.context, today=today)
            rebuild = True
    if rebuild or item.view is None:
        rebuild_view(item)
        item.rev += 1


def _fresh(
    database: str,
    session: EquipmentSession,
    today: date,
    handle: DraftHandle,
    *,
    pair: tuple[str, str | None] | None,
    pinned: bool,
    lock: Any,
) -> EquipmentDraft:
    """그 탭 설비 편집본 위에 표 모양을 세운다(편집본은 부르는 쪽이 먼저 열었다)."""
    from capa_simulation.api import space_draft
    from capa_simulation.api.equipment_loader import confirmation_official

    layout = layout_mode(session, space_draft.peek(handle.key.user, handle.key.tab))
    context, canvases = _context(database, session, today, layout)
    item = EquipmentDraft(
        handle=handle,
        database=database,
        session=session,
        context=context,
        today=today,
        stored_canvases=dict(canvases),
        floor_canvases=dict(canvases),
        official=confirmation_official(database, session),
        pair=pair,
        today_pinned=pinned,
        lock=lock,
        layout=layout,
    )
    _follow_buffer(item)
    rebuild_view(item)
    return item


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
    state = item.state
    counts["undo"] = len(state.undo)
    counts["overlay"] = len(state.overlay)
    # 머리 수 · 탭 점 — 지금 `pending = counts.total + (1 if view.source.others else 0)`(다른 것 한
    # 줄에는 층 배치 · FAB 대기분도 든다).
    counts["pending"] = counts["total"] + (1 if item.view.source.others else 0)
    return counts


def unsaved_count(item: EquipmentDraft) -> int:
    """저장 안 한 설비 편집 수 — 그 탭 설비 편집본 하나의 셈(`SpaceDraft.unsaved_count` — 칸 고침 ·
    다른 두 표 · 못 읽은 칸 · 층 값 대기분, FAB 대기분은 세지 않는다 — 지금
    `has_unsaved_equipment_edits`). 변경 칩 · 미저장 배지 · 쌍 바꿈 거절이 같은 셈을 쓴다. 부르는
    쪽이 item.lock 을 든다."""
    follow_today(item)
    return int(item.buffer().unsaved_count())


def full_payload(
    item: EquipmentDraft,
    *,
    notice: str | None = None,
    notice_short: str | None = None,
    notice_id: str | None = None,
) -> dict[str, Any]:
    """편집본 전체 — 열 때 · 버린 뒤 · 저장 뒤. `notice_id` 는 다시 세운 그 탭 설비 편집본
    (Space 와 같은 `SpaceDraft`)의 번호 — 두 화면이 같은 다시 세움 알림을 같은 id 로 싣게 한다."""
    from capa_simulation.api.equipment_loader import loader_payload
    from capa_simulation.services.equipment_grid import changes_data, grid_data

    follow_today(item)
    loaded = item.state.loaded
    from capa_simulation.auth import grades, request_context

    result = item.pending_result
    item.pending_result = None
    carried_save = item.carried_save
    item.carried_save = None
    editable = request_context.screen_allowed(MASTER_ACTION)
    grid = grid_data(item.view, loaded)
    if not editable:
        # 열람 등급 — 지금 `equipment_master_grid.read_only_data` 처럼 잠금 갈래 grade 의 까닭을
        # 싣는다(칸 풍선 · 설비명 칸 붙여넣기의 표 위 한 줄). 칸을 잠그는 것은 브라우저가
        # `editable` 로 한다.
        from capa_simulation.components.equipment_master_grid import GRADE_LOCK

        grid = {
            **grid,
            "lockReasons": {**grid["lockReasons"], GRADE_LOCK: grades.refusal_text(MASTER_ACTION)},
        }
    payload = {
        "draft_id": item.handle.draft_id,
        "rev": item.rev,
        "base": item.context.base,
        "editable": editable,
        # 「저장 전 변경」 칸 · 저장 구획은 비가동 일정이라도 고치는 등급에 선다(지금 hidden_sides).
        "downtimeEditable": request_context.screen_allowed("equipment.downtime"),
        "session": item.session.label(),
        "grid": grid,
        "loader": loader_payload(item),
        "changes": changes_data(item.view),
        "summary": _summary(item),
        "notice": notice,
        "noticeShort": notice_short if notice else None,
        # 다시 세운 알림 id 의 편집본 번호 — Space 도면 답 meta.draftId 와 같은 값(알림 있을 때만).
        "noticeId": notice_id if notice else None,
        "result": {"kind": "info", "text": result} if result else None,
        "saveResult": carried_save,
        "saveHelp": _save_help(item),
        "layout": layout_payload(item),
        "marks": head_marks(item),
    }
    item.sent_layout = item.layout
    return payload


def _icon_mark(markup: str, help_text: str) -> dict[str, str]:
    """`:material/…: 한 마디` 꼴 표지 → {icon, text, help}(풍선은 평문)."""
    from capa_simulation.api.shell_status import _icon_text

    return {**_icon_text(markup), "help": help_text}


def head_marks(item: EquipmentDraft) -> dict[str, Any]:
    """머리 표지 — 지금 `_render_head` 의 「일정 잠김」(낡은 세션 — 풍선 `_stale_lock_message`).
    「배치 잠김」 표지는 머리 줄 재료(`layout_payload` — mark · lock)가 싣는다. 풍선은 평문이다(지금
    풍선은 이름을 `literal_markdown` 으로 막아 그 글자 그대로 보인다)."""
    from capa_simulation.components.equipment_data_workspace import _stale_lock_message
    from capa_simulation.components.equipment_master_tab import STALE_LOCK_MARK

    basis = item.session.save_basis()
    stale = basis is not None and basis.stale
    return {
        "stale": _icon_mark(STALE_LOCK_MARK, _stale_lock_message(basis))
        if stale and basis is not None
        else None,
        "inactive": inactive_warnings(item),
        "loadLatest": load_latest(item) if stale else None,
    }


def inactive_warnings(item: EquipmentDraft) -> list[str]:
    """머리 줄 아래 경고 — 편집본에서 비활성 층으로 옮긴(새 호기 포함) 호기 한 줄(지금
    `_render_notices` 의 `inactive_floor_warnings`, 막지 않음). 지금 화면은 사유 · 이름을 마크다운
    막음으로 끼워 쓴 글자 그대로 보이므로 새 화면은 맨 글을 그대로 싣는다(「DA*31*R」 그대로)."""
    from capa_simulation.persistence.equipment_cache import load_floor_states
    from capa_simulation.services.floor_state import inactive_floor_warnings

    state = item.state
    master, saved = state.frames[1], state.saved[1]
    states = load_floor_states(item.database)
    memo = item.inactive_memo
    if memo is not None and memo[0] is master and memo[1] is saved and memo[2] == states.rows:
        return list(memo[3])
    found: list[str] = []
    inactive = states.inactive
    if inactive and {"동", "층"} <= set(master.columns):
        # 비활성 층에 선 줄의 설비명만 같은 함수에 넘긴다 — 그 밖의 줄은 그 함수가 건너뛰는 줄이라
        # 글이 같다(이름별 마지막 줄 규칙도 같게 그 이름의 줄을 모두 넘김). 3천 대 op 답마다 다 세지
        # 않게.
        near = master.loc[
            master["동"].isin({key[0] for key in inactive})
            & master["층"].isin({key[1] for key in inactive})
        ]
        names = [
            name
            for name, building, floor in zip(near["설비명"], near["동"], near["층"], strict=True)
            if (building, floor) in inactive
        ]
        if names:
            found = inactive_floor_warnings(
                master.loc[master["설비명"].isin(names)],
                saved.loc[saved["설비명"].isin(names)] if "설비명" in saved.columns else saved,
                states,
            )
    item.inactive_memo = (master, saved, states.rows, tuple(found))
    return found


def load_latest(item: EquipmentDraft) -> dict[str, str] | None:
    """「리비전 저장」 곁 「최신 rN 불러오기(변경 버림)」 재료 — 지금 `_render_save_section` 처럼
    낡은 세션의 낡기 전 편집(버려질 칸 · 지운 호기 · 넣은 호기)이 저장을 막을 때만.
    누르면 사이드바 팝업과 같은 길(그 쌍을 최신으로 옮기고 저장 안 한 설비 편집을 버림)이다."""
    from capa_simulation.api import space_draft
    from capa_simulation.components import equipment_scenario_status as es

    session = item.session
    scenario = session.scenario
    latest_no = session.latest_revision_no
    if scenario is None or latest_no is None or scenario.latest_schedule_revision_id is None:
        return None
    state = item.state
    if not space_draft.stale_lines(
        state.frames[1], state.saved[1], state.renames.units, state.included, in_tab=False
    ):
        return None
    return {
        "label": es.load_latest_label(latest_no),
        "scenario_id": scenario.equipment_scenario_id,
        "schedule_revision_id": scenario.latest_schedule_revision_id,
        "help": LOAD_LATEST_HELP.format(latest_no=latest_no),
    }


def _save_help(item: EquipmentDraft) -> str:
    """「리비전 저장」 풍선 — 지금 `save_button_help`(무엇이 어디로 저장되나 한 줄 · 배치 꼬리 — 그
    회차의 배치 칸 판정)."""
    from capa_simulation.components.equipment_master_tab import save_button_help

    return save_button_help(item.session.save_basis(), item.layout.layout)


def _carried(
    user: str, tab: str, pair: tuple[str, str | None] | None, token: str
) -> tuple[str, ...]:
    """새로 세울 표가 이을 불러온 목록 — 이 탭의 앞 표가 다른 저장본의 것이고 같은 쌍이거나 그
    쌍에서 이 쌍으로 이어져 왔으면(남의 저장 · 쌍 옮김 · 다른 화면에서 한 제 저장 · Space 가 다시
    세움 — 여러 번이어도, `pair_move.came_from`) 앞 표의 목록이다. 지금 앱은
    편집본을 다시 세워도(세션 옮김 포함) 불러온 목록(`GRID_LOADED_KEY`)을 지킨다. 쌍 없이(새 세션
    기본값) 연 표는 그때 기본값이던 쌍으로 다시 열어도 같은 쌍이다. 사람이 고른 다른 쌍(팝업
    불러오기)은 잇지 않는다. 부르는 쪽이 그 탭 잠금을 든다."""
    from capa_simulation.api import pair_move

    before = BOOK.previous(user, tab)
    if before is None or before.token == token or not before.loaded:
        return ()
    if pair in (before.pair, before.stood) or (
        pair is not None and pair_move.came_from(before.stood, pair)
    ):
        return before.loaded
    return ()


def _keep_loaded(item: EquipmentDraft, loaded: Sequence[str]) -> None:
    """불러온 목록을 이 표의 줄(살아 있는 줄 · 지운 줄)에 있는 것만 남겨 든다(없어진 호기만
    빠짐)."""
    keep = set(item.view.index.live) | set(item.view.index.deleted)
    item.loaded = tuple(row for row in loaded if row in keep)


def open_draft(query: Mapping[str, str]) -> dict[str, Any]:
    from capa_simulation.api import equipment_tables, space_draft, space_editor

    # 가용설비 창구 모듈에 더해 표 모양이 들이는 설비 마스터 ② 모듈(표 단위 오류 · 다른 표 한 줄)도
    # 잠금 안에서 한 번 들인다(`available_equipment_view.warm_imports` 를 함께 부른다).
    equipment_tables.warm_imports()
    try:
        database = space_editor.equipment_database()
        today = space_editor._requested_today(query.get("today")) or space_editor._business_today()
    except space_editor.SpaceRequestError as error:
        raise DraftError(error.status, error.code, error.message) from error
    from capa_simulation.api.equipment_scenarios import requested_pair
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message

    try:
        session = space_editor.open_session(database)
    except BOOTSTRAP_ERRORS as error:
        # 열기 창구는 `unreadable` 만 내지만 저장 · 버리기 뒤 다시 열기는 이 글을 거절 본문에 싣는다
        # — 지금 화면 머리(EQ-09)와 같은 감싸개, 날 원문은 서버 로그로만.
        _LOGGER.warning("설비 편집본 — 설비 DB 를 읽지 못했습니다", exc_info=error)
        message = "설비 현황을 준비하지 못했습니다. " + bootstrap_error_message(
            error, database_paths=(Path(database),), markdown=False
        )
        raise DraftError(503, UNREADABLE, message) from error
    snapshot = session_snapshot(session)
    pinned = space_editor._requested_today(query.get("today")) is not None
    user, tab = _who()
    pair = requested_pair()
    lock = space_draft.STORE.tab_lock(user, tab)
    with lock:
        # 그 탭 설비 편집본 — 남이 저장했으면 여기서(또는 먼저 온 Space 요청이) 한 번 다시 세운다.
        opened = space_draft.open_draft(space_draft.Basis(session, snapshot), create=True)
        if opened.blocked:
            # 이 탭이 쌍을 바꿨는데 다른 쌍에 저장 안 한 설비 편집이 있다(지금 앱은 「변경을 버리고
            # 불러오기」 체크 없이는 쌍을 옮기지 않는다 — 확인한 불러오기는 먼저 버린다).
            raise DraftError(409, "unsaved_elsewhere", UNSAVED_SWITCH_REFUSAL)
        key = DraftKey(user=user, tab=tab, family="equipment", target=snapshot.token)
        carried = _carried(user, tab, pair, key.target)

        def build(handle: DraftHandle) -> EquipmentDraft:
            made = _fresh(database, session, today, handle, pair=pair, pinned=pinned, lock=lock)
            if carried:
                _keep_loaded(made, carried)
            return made

        item, made = BOOK.open(key, build, time.time())
        # 다시 세운 알림은 이 표가 처음 보는 때(이 요청이 다시 세웠거나 새 저장본에서 표를 새로
        # 세움)에만 싣는다 — 화면을 다시 열 때마다 알림창에 다시 쌓지 않게.
        notice = opened.note if opened.rebuilt and (opened.now or made) else None
        with item.lock:
            if not made and item.pair != pair:
                # 같은 저장본을 다른 꼴의 쌍으로 다시 열었다(새 세션 기본값 → 팝업으로 고른 같은
                # 쌍) — 표 모양은 그대로 쓰되 이 쌍을 든다(그 탭 설비 편집본 `open_draft` 와 같은
                # 규칙). 옛 꼴을 들면 다음 요청마다 요청 쌍과 달라 세션을 다시 읽지 않아
                # (`_fresh_session`) 남의 일정 저장 뒤에도 낡은 세션이 서지 않는다.
                item.pair = pair
            payload = full_payload(
                item,
                notice=notice,
                notice_short=opened.short,
                notice_id=opened.draft.draft_id if opened.draft is not None else None,
            )
    payload["created"] = made
    return payload


# --------------------------------------------------------------------------- 불러오기 · op
def _rows_by_id(view: GridView, loaded: Sequence[str]) -> dict[str, Any]:
    from capa_simulation.services.equipment_grid import grid_data

    return {row["id"]: row for row in grid_data(view, loaded)["rows"]}


def load(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    """불러오기 — 지금 표 트리거 `load` 꼴 그대로(`equipment_loader.load`). 남의 저장 뒤 첫 조작이면
    불러오지 않고 다시 연 편집본 답(`reopen_after_others_save` — others-save (나))."""
    from capa_simulation.api import equipment_loader

    with item.lock:
        reopened = reopen_after_others_save(item)
        if reopened is not None:
            return reopened
    return equipment_loader.load(item, body)


def apply(item: EquipmentDraft, ops: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """op 를 얹고 바뀐 줄만 돌려준다(옮김 지도 · 끼운 형제 · 결과 글 · 수 포함)."""
    from capa_simulation.api.equipment_loader import loader_payload
    from capa_simulation.services.equipment_grid import apply_ops, changes_data

    if len(ops) > OPS_PER_REQUEST:
        raise DraftError(413, "too_many_ops", "한 번에 보낼 수 있는 편집 수를 넘었습니다.")
    from capa_simulation.auth import request_context

    if not request_context.screen_allowed(MASTER_ACTION):
        # 지금 화면 받기 콜백의 등급 밖 op 버림(`_within_grade` → `refuse_out_of_grade` — 감사 한
        # 줄 + 그 동작 글)과 같은 뜻. 설비 마스터 표는 `TABLE_ACTIONS` 의 설비 저장 등급이다.
        # 「한 단계 되돌리기」(undo)는 받는다 — 실무자의 비가동 일정 넣기도 되돌리기 단계를 남긴다.
        # 버린 op 가 있을 때만 거절 한 번(감사 한 줄)이고, 되돌리기만 남으면 그것은 얹는다.
        undos = [op for op in ops if op.get("op") == "undo"]
        if len(undos) < len(ops):
            # 「이 등급으로 보기」 로만 막혔으면 감사 없이 보는 등급의 글(`screen_refusal`).
            refused = screen_refusal(MASTER_ACTION)
            if refused is not None and not undos:
                raise DraftError(403, *refused)
        ops = undos
    from dataclasses import replace

    from capa_simulation.api import space_draft
    from capa_simulation.components.equipment_master_tab import _layout_neutral
    from capa_simulation.services.equipment_grid import draft_seq_of, draft_texts, kept_draft

    with item.lock:
        # 남의 저장 뒤 첫 칸 고침은 얹지 않고 최신 저장본으로 다시 연 편집본 답(others-save (나) —
        # 그 누름은 옛 편집본 위의 것이다, 지금 base 대조처럼).
        reopened = reopen_after_others_save(item)
        if reopened is not None:
            return _with_late_edits(item, ops, reopened)
        # 바뀐 줄은 표 밖 · 세션 변화(낡은 세션 잠금 등)까지 견준다 — 따라잡기 앞의 표 모양에서.
        before = _rows_by_id(item.view, item.state.loaded)
        follow_today(item)
        stamped = [{**op, "base": op.get("base", item.context.base)} for op in ops]
        seq = item.draft_seq
        memo_before = space_draft.layout_memo_mark(item.buffer())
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
            # 「이 시나리오에 넣기」 는 일정 칸 · 비가동만 바꿔 배치 판정과 상관없다.
            placing = [op for op in stamped if op.get("op") != "include"]
            if result.frames_changed[1] and not _layout_neutral(placing):
                # op 앞에 낸 그 요청의 판정으로 찍는다(지금 그 회차의 `layout`).
                _stamp_if_layout_edited(item, placing, item.layout)
            else:
                # 배치에 닿지 않는 편집 — 배치 편집 판정 메모를 새 세대로 옮긴다(지금
                # `carry_layout_memo` — 다음 판정이 편집본 전체를 다시 재지 않게, 개편 명세 8장).
                space_draft.carry_layout_memo(item.buffer(), memo_before)
            # 마지막 배치 편집을 걷은 op(칸 되돌리기 · 지우기)는 찍힘을 걷어 잠금이 풀릴 수 있다 —
            # 지금 앱은 다음 회차가 `live_layout_role` 로 다시 판정한다.
            follow_layout(item)
            rebuild_view(item)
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
            # 머리 줄 재료(표 고르기 풍선 · 배치 잠김 표지). 화면이 마지막으로 받은 판정과
            # 다르면(이 op 가 남의 발행을 처음 알아챘거나 찍힘이 걷힘) 표의 칸 잠금도 바뀌어 화면이
            # 편집본 전체를 다시 받는다(`layoutMoved`).
            "layout": layout_payload(item),
            "layoutMoved": _layout_moved(item),
            # 머리 표지 — 배치 잠금 까닭이 찍힌 역할을 따르면 op 뒤에도 바뀐다.
            "marks": head_marks(item),
        }


def _layout_moved(item: EquipmentDraft) -> bool:
    """화면이 마지막으로 받은 판정과 지금 판정이 다른가 — 답에 싣고 나면 받은 것으로 적는다."""
    moved = item.sent_layout is not None and item.layout != item.sent_layout
    item.sent_layout = item.layout
    return moved


def _stamp_if_layout_edited(
    item: EquipmentDraft, ops: Sequence[Mapping[str, Any]], layout: Any
) -> None:
    """배치를 바꿀 수 있는 op 뒤 편집본에 배치 편집이 있으면 그 요청의 배치 칸 판정(`layout` — op
    앞에 낸 `SpaceEditMode`)의 역할을 찍는다(지금 `_stamp_if_layout_edited` — 저장 때 쓰기 잠금 안의
    역할과 대조, 설계 6-2 — Space 적용과 같은 그 탭 편집본의 찍힌 역할). 이미 찍혀 있으면 그대로
    둔다(지금 `stamp_layout_role`), 배치 편집이 사라진 찍힘은 `space_draft.live_role` 이 걷는다.
    찍힌 가정 배치 편집은 남의 공통 저장 뒤 새 저장본 위에 다시 얹힌다(설계 9장). 잠긴 회차는 찍지
    않는다. 부르는 쪽이 item.lock 을 든다."""
    from capa_simulation.api import space_draft
    from capa_simulation.components.equipment_master_tab import _touches_layout

    mode = layout.layout if layout is not None else "locked"
    if mode == "locked" or not _touches_layout(ops):
        return
    held = item.buffer()
    if held.role is None and space_draft.has_layout_edits(held):
        held.role = mode


def discard(item: EquipmentDraft) -> dict[str, Any]:
    """모두 버리기 — 그 탭 설비 편집본을 저장본으로 다시 세운다(Space 배치 · 층 대기분 · 이름 바꿈 ·
    못 읽은 칸까지, FAB 대기분은 남김 — 지금 `_discard_all` 의
    `reset_equipment_drafts(keep_fab=True)`). 불러온 목록은 지킨다."""
    from capa_simulation.api import space_draft

    with item.lock:
        # 남의 저장 뒤 첫 「모두 버리기」 는 다시 연 편집본 답(others-save (나) — 버린 편집이 있으면
        # EQ-05, 없으면 「다시 열었습니다」 한 번, 리드 L21 D3). 다시 얹은 일정은 이 누름이 버리라
        # 한 것이라 남기지 않는다.
        reopened = reopen_after_others_save(item)
        if reopened is not None:
            return _with_nothing_left(item, reopened)
        item.buffer()
        space_draft.reset(item.user, item.tab, keep_fab=True)
        follow_today(item)
        return full_payload(item)


def _with_nothing_left(item: EquipmentDraft, answer: dict[str, Any]) -> dict[str, Any]:
    """다시 연 편집본에 다시 얹은 편집이 남았으면 그것까지 버린 답(「모두 버리기」) — 알림은 「…
    다시 열었습니다」 한 줄이다."""
    from capa_simulation.api import space_draft
    from capa_simulation.components.equipment_data_workspace import (
        _replaced_by_words,
        reopened_notice,
    )

    user, _tab = _who()
    again = BOOK.get(str(answer[REOPENED_ANSWER]["draft_id"]), user)
    with again.lock:
        if not again.buffer().unsaved():
            return answer
        space_draft.reset(again.user, again.tab, keep_fab=True)
        follow_today(again)
        number = _replaced_by_words(item.token, session_snapshot(again.session))
        return {
            REOPENED_ANSWER: {
                **full_payload(again),
                "result": {"kind": "info", "text": reopened_notice(number, renamed=0)},
            }
        }


# --------------------------------------------------------------------------- 저장
def _blocking_count(item: EquipmentDraft, overlay: Mapping[str, str]) -> int:
    """저장을 막는 수 — 지금 `_blocking_count`(칸 결과의 막는 것 · 못 읽은 칸 초안 · 표 단위 오류).
    메모 없이 누름마다 처음부터 본다."""
    from capa_simulation.services.equipment_validation import equipment_master_issues

    state = item.state
    try:
        issues = equipment_master_issues(
            state.frames[1], floor_canvases=item.floor_canvases, today=item.today
        )
    except ValueError:
        issues = ()
    table_errors, _others = table_extras(state, item.buffer(), item.context, _layout_of(item))
    return sum(1 for issue in issues if issue.blocking) + len(overlay) + len(table_errors)


def _reopened(
    item: EquipmentDraft,
    loaded: Sequence[str] = (),
    follow: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """저장 · 다시 세움 뒤 새 저장본으로 표를 다시 연다(불러온 목록은 `loaded` — 저장 뒤 id 지도로
    옮긴 것). 제 저장이 쌍을 새 리비전으로 옮기면(`follow` — 화면이 그 쌍을 든다) 그 쌍으로 연다 —
    요청이 실은 옛 쌍으로 열면 방금 저장한 최신을 낡음으로 세어 「일정 잠김」 · EQ-19 가 서고,
    화면이 새 쌍으로 다시 열 때 다른 편집본(불러온 목록 없음)이 선다."""
    from capa_simulation.api import equipment_scenarios

    user, _tab = _who()
    BOOK.close(item.handle.draft_id, user)
    token = None
    if follow is not None:
        token = equipment_scenarios._CURRENT_PAIR.set(
            (str(follow["scenario_id"]), str(follow["schedule_revision_id"]))
        )
    try:
        reopened = open_draft({})
    finally:
        if token is not None:
            equipment_scenarios._CURRENT_PAIR.reset(token)
    again = BOOK.get(reopened["draft_id"], user)
    if loaded:
        with again.lock:
            _keep_loaded(again, loaded)
            # 다시 연 답이 한 번만 싣는 글(다시 세운 알림 · 비운 되돌리기의 결과 글)은 그대로
            # 옮긴다.
            notice = reopened.get("notice")
            fresh = full_payload(
                again,
                notice=notice,
                notice_short=reopened.get("noticeShort"),
                notice_id=reopened.get("noticeId"),
            )
            told = fresh["result"] or reopened.get("result")
            reopened = {**fresh, "result": told, "created": reopened.get("created")}
    return reopened


def _first_notice(item: EquipmentDraft) -> dict[str, Any] | None:
    """이 누름이 남의 저장을 처음 알아챘으면(같은 쌍의 저장본 토큰이 옮음) 그 탭 설비 편집본을 다시
    세우고(가정 배치 다시 얹기 · 버림 알림) 쓰지 않는 답 — 지금 「리비전 저장」 은 그 누름을 저장소
    충돌로 거절하고 다시 연 화면의 알림을 보인다(`common_conflict_reopened` — Space 「배치 저장」 의
    D1 과 같은 길). 남의 저장으로 쌍이 옮았어도(옛 쌍이 지금 공통 대장과 합쳐지지 않아 `pair_move`
    가 그 탭 편집본을 버리고 이 요청을 옮긴 쌍으로 읽음) 같은 거절이다 — 지금 앱은 그 회차에 곧바로
    누른 「리비전 저장」 이 SB-14 와 함께 이 글(결과 줄 · 알림)을 낸다. 그때 화면의 설비 마스터는 새
    쌍으로 다시 서므로 다시 선 표의 첫 전체 답이 결과 줄을 이어 싣는다(`carried_save`). 쌍 없이 연
    표는 그때 기본값이던 쌍에서 옮겼나를 본다. 알아챌 것이 없으면 None."""
    from capa_simulation.api import pair_move, space_draft, space_editor

    session = space_editor.open_session(item.database)
    snapshot = session_snapshot(session)
    if snapshot.token == item.token:
        return None
    gone = pair_move.missing_text(item.stood)
    moved = gone is not None or pair_move.moved_from(item.stood) is not None
    if not moved and not same_pair(item):
        return None
    opened = space_draft.open_draft(space_draft.Basis(session, snapshot), create=True)
    words = (
        opened.draft.rebuilt_by if opened.draft is not None and opened.draft.rebuilt_by else None
    )
    if words is None:
        from capa_simulation.components.equipment_data_workspace import _replaced_by_words

        words = _replaced_by_words(item.token, snapshot)
    if gone is not None:
        message = space_draft.plain_text(f"저장하지 않았습니다 — {gone}")
    else:
        message = space_draft.first_press_refusal(opened.draft, words)
        if opened.draft is not None and space_draft.schedule_edits(opened.draft):
            message = f"저장하지 않았습니다: {message}"
    # 불러온 목록은 남긴다(지금 앱은 다시 연 표도 고른 호기를 그대로 보인다 — 없어진 호기만 빠짐).
    reopened = _reopened(item, item.loaded)
    if moved:
        user, _tab = _who()
        again = BOOK.get(str(reopened["draft_id"]), user)
        with again.lock:
            again.carried_save = {"kind": "error", "text": message}
    return {"saved": False, "kind": "error", "message": message, "draft": reopened}


def reopen_after_others_save(
    item: EquipmentDraft, *, refusal: str | None = None
) -> dict[str, Any] | None:
    """남의 저장 뒤 이 탭의 첫 조작이면 그 누름을 얹지 않고 최신 저장본으로 다시 연 편집본 답 —
    `{REOPENED_ANSWER: <편집본 전체>}`(작은 편집표는 `refusal` 글을 함께). 지금 앱은 회차마다
    `ensure_equipment_drafts` 가 저장본 토큰을 보고 바뀌었으면 편집본을 다시 세운다 — 저장 안 한
    편집이 있었으면 버림 알림(그 탭 설비 편집본의 `rebuilt_note` — Space 와 한 벌, EQ-05)을,
    없었으면 「… 최신 저장본으로 다시 열었습니다 · 이름 바뀐 호기 n대」 한 번(`reopened_notice` —
    결과 글)을 낸다. 불러온 목록은 남긴다(이름이 바뀐 저장본 호기는 새 이름 id 로 — 지금
    `renamed_saved_ids`). 고치던 일정을 들고 쌍을 앞당긴 탭(`pair_move.advance` — 다른 시나리오의
    「함께 넣기」 만 들어옴)도 이 길로 옮긴 쌍에서 다시 연다. 쌍이 옮은 탭(남의 저장 뒤 합쳐지지
    않음 — `pair_move`)은 지금 길(`draft_moved` — 화면이 다시 열고 SB-14) 그대로 둔다. 알아챌 것이
    없으면 None. 부르는 쪽이 item.lock 을 든다(다시 들어가도 되는 잠금)."""
    from capa_simulation.api import pair_move, space_draft, space_editor
    from capa_simulation.api.equipment_scenarios import requested_pair
    from capa_simulation.components.equipment_data_workspace import (
        _replaced_by_words,
        reopened_notice,
    )
    from capa_simulation.services.equipment_grid import move_ids, renamed_saved_ids

    moved = pair_move.moved_from(item.pair)
    if moved is not None and not moved.carried:
        return None
    if not same_pair(item) and (moved is None or moved.new != requested_pair()):
        return None
    held = space_draft.peek(item.user, item.tab)
    if held is not None and held.token != item.token:
        # 같은 탭의 다른 요청(Space 화면 등)이 먼저 새 저장본으로 다시 세웠다 — 지금 길
        # (`draft_moved` — 화면이 다시 열고, 버림 알림은 다시 연 답이 한 번).
        return None
    session = space_editor.open_session(item.database)
    moved = pair_move.moved_from(item.pair)
    if moved is not None and not moved.carried:
        # 이 요청이 세션을 열며 쌍이 합쳐지지 않음을 알아채 옮겼다(`pair_move.resolve`) — 지금 길
        # (`draft_moved` · SB-14) 그대로.
        return None
    snapshot = session_snapshot(session)
    if snapshot.token == item.token:
        return None
    before = session_snapshot(item.session)
    renamed = renamed_saved_ids(before.unit_key_pairs, snapshot.unit_key_pairs)
    reopened = _reopened(item, move_ids(item.loaded, renamed))
    if not reopened.get("notice"):
        number = _replaced_by_words(item.token, snapshot)
        reopened["result"] = {
            "kind": "info",
            "text": reopened_notice(number, renamed=len(renamed)),
        }
    answer: dict[str, Any] = {REOPENED_ANSWER: reopened}
    if refusal is not None:
        answer["refusal"] = refusal
    return answer


def _schedule_only(op: Mapping[str, Any]) -> bool:
    """이 시나리오의 일정만 바꾸는 op 인가 — 일정 일곱 칸(칸 · 값 넣기 · 붙여넣기 · 칸 되돌리기 ·
    날짜 밀기)과 「이 시나리오에 넣기」."""
    from capa_simulation.services.equipment_contract import SCENARIO_SCHEDULE_COLUMNS

    name = op.get("op")
    if name in ("shift", "include"):
        return True
    if name == "paste":
        columns = op.get("cols")
        return isinstance(columns, list) and set(columns) <= set(SCENARIO_SCHEDULE_COLUMNS)
    return name in ("cell", "set", "revert") and op.get("col") in SCENARIO_SCHEDULE_COLUMNS


def _with_late_edits(
    item: EquipmentDraft, ops: Sequence[Mapping[str, Any]], answer: dict[str, Any]
) -> dict[str, Any]:
    """남의 저장을 처음 알아챈 그 누름이 일정 칸 고침이면 다시 연 편집본 위에 얹은 답 — 알림은
    고치던 일정이 남았다고 말하는데 방금 친 칸만 사라지지 않게. 같은 시나리오에 남이 일정을
    저장했거나(앞 날짜를 보고 친 것이다 — 새 세션 기본값 탭은 새 공식을 따라가 잠기지 않으므로
    잠김만으로는 모른다) 공통 칸 · 행 op 가 섞인 누름은 지금처럼 얹지 않는다. 남이 지운 호기의
    몫은 버리고 결과 글이 말한다."""
    from capa_simulation.api import space_draft

    reopened = answer[REOPENED_ANSWER]
    user, _tab = _who()
    again = BOOK.get(str(reopened["draft_id"]), user)
    with again.lock:
        if again.context.stale_lock or not ops or not all(map(_schedule_only, ops)):
            return answer
        if not space_draft.schedule_untouched(item.session.scenario_id, item.token, again.session):
            return answer
        rows = _rows_by_unit(item, again)
        late = [_late_op({**op, "base": again.context.base}, rows) for op in ops]
        done = apply(again, [op for op in late if op is not None])
        if REOPENED_ANSWER in done:
            return done
        # 그 누름의 결과 글(얹은 칸 · 막힌 칸 · 붙여넣은 수 · 버린 호기)은 다시 연 안내 뒤에 잇고,
        # 다시 연 것을 알림(EQ-05)이 말하는 때면 앞에 세운다(남은 안내는 비운 되돌리기뿐이다).
        result = reopened.get("result")
        gone = _gone_words(item, ops, rows)
        laid = done["toast"] or (LATE_LAID if done["toastKind"] == "success" else "")
        said = [text for text in (laid, gone) if text]
        if said:
            told = [result["text"]] if result else []
            result = {
                "kind": "warning" if gone else done["toastKind"],
                "text": " · ".join([*said, *told] if reopened.get("notice") else [*told, *said]),
            }
        fresh = full_payload(
            again,
            notice=reopened.get("notice"),
            notice_short=reopened.get("noticeShort"),
            notice_id=reopened.get("noticeId"),
        )
    return {**answer, REOPENED_ANSWER: {**fresh, "result": result}}


def _rows_by_unit(item: EquipmentDraft, again: EquipmentDraft) -> dict[str, str | None]:
    """앞 표의 저장본 줄 id → 다시 연 표의 그 호기 줄 id — 이름이 아니라 호기 키로 잇는다. 남이 지운
    호기는 None 이다(그 이름을 다른 호기가 쓰고 있어도 그 줄에 얹지 않게)."""
    from capa_simulation.services.equipment_grid import SAVED_PREFIX

    names = {key: name for name, key in session_snapshot(again.session).unit_key_pairs}
    return {
        SAVED_PREFIX + name: SAVED_PREFIX + names[key] if key in names else None
        for name, key in session_snapshot(item.session).unit_key_pairs
    }


def _is_gone(row_id: object, rows: Mapping[str, str | None]) -> bool:
    return isinstance(row_id, str) and row_id in rows and rows[row_id] is None


def _late_op(op: Mapping[str, Any], rows: Mapping[str, str | None]) -> dict[str, Any] | None:
    """다시 연 표의 줄 id 로 옮긴 op — 여러 줄을 고친 누름이면 남이 지운 호기의 줄만 뺀다(붙여넣은
    값도 같은 자리를). 남은 줄이 없으면 None."""
    from capa_simulation.services.equipment_grid import moved_op

    ids = op.get("ids")
    if isinstance(ids, list):
        kept = [spot for spot, row_id in enumerate(ids) if not _is_gone(row_id, rows)]
        if not kept:
            return None
        op = {**op, "ids": [ids[spot] for spot in kept]}
        lines = op.get("rows")
        if isinstance(lines, list):
            op["rows"] = [lines[spot] for spot in kept if spot < len(lines)]
    return moved_op(op, rows)


def _gone_words(
    item: EquipmentDraft, ops: Sequence[Mapping[str, Any]], rows: Mapping[str, str | None]
) -> str:
    """방금 누른 것 가운데 남이 지운 호기의 몫을 버렸다는 글(없으면 빈 글)."""
    gone: dict[str, str] = {}
    for op in ops:
        ids = op.get("ids")
        for row_id in (op.get("id"), *(ids if isinstance(ids, list) else ())):
            if _is_gone(row_id, rows):
                gone[str(row_id)] = item.view.names.get(str(row_id), "")
    names = ", ".join(list(gone.values())[:3]) + (" 외" if len(gone) > 3 else "")
    return LATE_GONE.format(count=len(gone), names=names) if gone else ""


def save(item: EquipmentDraft, body: Mapping[str, Any]) -> dict[str, Any]:
    """리비전 저장 — 지금 「리비전 저장」 콜백(`_save_revision`)의 앞 판정(막는 수 · 고친 것 없음)
    뒤에 세 창구가 함께 쓰는 저장(`space_draft.save` — 지금 `save_equipment_buffer`)을 부른다. 그 탭
    설비 편집본 하나라 Space 배치 · 층 대기분 · FAB 대기분도 함께 저장된다."""
    from capa_simulation.api import space_draft
    from capa_simulation.auth import grades
    from capa_simulation.services.equipment_grid import grid_index, prune_overlay
    from capa_simulation.services.space_layout_edit import buffer_matches_saved

    try:
        grades.require_all(["equipment.downtime"])
    except grades.REFUSALS as error:
        raise DraftError(403, *refusal_parts(error)) from error
    with item.lock:
        first = _first_notice(item)
        if first is not None:
            return first
        follow_today(item)
        held = item.buffer()
        state = item.state
        frames = state.frames
        session = item.session
        basis = session.save_basis()
        if basis is None:
            raise DraftError(
                409, "no_scenario", "설비 시나리오가 없어 설비 마스터를 저장하지 않았습니다."
            )
        index = grid_index(frames[1], state.saved[1], state.renames.units)
        overlay = prune_overlay(state.overlay, index)
        # 지금 「리비전 저장」 콜백의 앞 판정 — 막는 오류를 다시 세어(칸 결과 · 못 읽은 칸 · 표 단위
        # 오류) 있으면 그 수, 고친 것이 없으면 「고친 것이 없습니다」(쓰지 않음 · 거절 아님). 층 값
        # · FAB 대기분도 고친 것이다(지금 `_has_changes`).
        blocking = _blocking_count(item, overlay)
        if blocking:
            # 같은 편집본의 지금 모양을 함께 싣는다 — 이 누름이 남의 저장으로 낡은 세션을 처음
            # 알아챘으면 고칠 것 줄 · 머리 표지 · 칸 잠금이 그 답으로 선다(지금 앱은 누른 회차가
            # 다시 그린다).
            return {
                "saved": False,
                "kind": "error",
                "message": BLOCKING_REFUSAL.format(count=blocking),
                "view": full_payload(item),
            }
        if (
            not overlay
            and not state.included
            and buffer_matches_saved(state.saved, frames, state.renames)
            and not held.floor_values_pending()
            and held.fab is None
        ):
            return {"saved": False, "kind": "info", "message": NOTHING_TO_SAVE}
        if overlay:
            raise DraftError(409, "overlay", OVERLAY_REFUSAL.format(count=len(overlay)))
        from capa_simulation.services.equipment_grid import move_ids, save_id_map

        loaded = move_ids(item.loaded, save_id_map(item.view.index, frames[1]))
        try:
            done = space_draft.save(
                item.database,
                held,
                str(body.get("note") or ""),
                str(body.get("saved_by") or "") or None,
                basis=basis,
            )
        except grades.REFUSALS as error:
            raise DraftError(403, *refusal_parts(error)) from error
        except space_draft.SaveRefused as error:
            text = space_draft.plain_text(str(error))
            if not error.equipment_saved:
                return {"saved": False, "kind": "error", "message": text}
            # FAB 만 거부되고 설비 쪽은 썼다 — 새 저장본으로 표를 다시 열고 쌍을 옮긴다(Space 와
            # 같은 답 꼴 — 지금 `_after_equipment_save` 는 FAB 거부 글 앞에 돈다).
            return {
                "saved": False,
                "kind": "error",
                "message": text,
                "equipmentSaved": True,
                "draft": _reopened(item, loaded, error.follow),
                "follow": error.follow,
            }
        if not done.wrote:
            # 설비 쪽은 쓴 것이 없다(FAB 만 썼거나 아무것도) — 편집본 · 메모를 그대로 둔다.
            follow_today(item)
            return {
                "saved": False,
                "kind": "info" if done.message != space_draft.FAB_SAVED_MESSAGE else "success",
                "message": space_draft.plain_text(done.message),
                "draft": full_payload(item),
            }
    # 새 저장본으로 편집본을 다시 세운다(불러온 목록은 저장 뒤 id 지도로 옮긴다). 쌍을 든 탭은 새
    # 최신으로 옮긴다(지금 앱 — 저장한 세션이 새 리비전으로, 3차 eq-scenario).
    return {
        "saved": True,
        "message": space_draft.plain_text(done.message),
        "draft": _reopened(item, loaded, done.follow),
        "follow": done.follow,
    }


# --------------------------------------------------------------------------- 창구
def _reply(data: Any, status: int = 200) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope(data, status=status)


def _refuse(error: DraftError) -> JSONResponse:
    from capa_simulation.api.app import refusal

    return refusal(error.status, error.code, error.message)


def answer_refusal(error: DraftError) -> JSONResponse:
    """표 번호 창구의 거절 — 옛 번호 요청(`draft_moved` — 편집본이 다른 저장본에서 다시 섬)만 거절
    아닌 답(200 `{draftMoved: true}`)으로 낸다(ES6 (가) — 지금 앱은 그 회차 편집을 버린 알림 하나로
    끝내고 오류 줄 · 콘솔 409 가 없다, 6차 A10 의 고칠 거절과 같은 길). 화면이 편집본을 다시 연다.
    여는 창구(`open_route`)는 쓰지 않는다 — 다시 여는 요청이 다시 열라는 답을 받으면 끝나지
    않는다."""
    if error.code == MOVED:
        return _reply({MOVED_ANSWER: True})
    return _refuse(error)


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
        if error.code == UNREADABLE:
            # 설비 DB 를 읽지 못한 회차 — 화면 값 창구가 「데이터 Error」 자리 · EQ-09 로 알리고
            # 탭을 내린다(`available_equipment_view.unreadable_view`). 먼저 뜬 설비 마스터가 연 이
            # 요청은 콘솔에 요청 실패 · 둘째 알림을 남기지 않게 200 + `unreadable` 만 낸다.
            return _reply({"unreadable": True})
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

    try:
        return _reply(await run_in_threadpool(read))
    except DraftError as error:
        # 같은 탭의 다른 요청 · 남의 저장 뒤 쌍 옮김이 편집본을 다른 저장본에서 다시 세웠다(200
        # draftMoved — 화면이 다시 연다).
        return answer_refusal(error)


async def load_route(request: Request) -> JSONResponse:
    """POST /equipment/drafts/{id}/load {kind · ids · missing · label | ids | unload | clear} —
    불러온 목록."""
    try:
        item = _found(request)
        body = await _body(request)
        return _reply(await run_in_threadpool(load, item, body))
    except DraftError as error:
        return answer_refusal(error)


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
        return answer_refusal(error)


async def discard_route(request: Request) -> JSONResponse:
    """POST /equipment/drafts/{id}/discard — 모두 버리기."""
    try:
        item = _found(request)
        return _reply(await run_in_threadpool(discard, item))
    except DraftError as error:
        return answer_refusal(error)


async def save_route(request: Request) -> JSONResponse:
    """POST /equipment/drafts/{id}/save {note, saved_by} — 리비전 저장(감사
    `data_equipment_save`)."""
    try:
        item = _found(request)
        body = await _body(request)
        return _reply(await run_in_threadpool(save, item, body))
    except DraftError as error:
        return answer_refusal(error)


ROUTES: Final[tuple[Route, ...]] = (
    Route("/equipment/drafts", open_route, methods=["POST"]),
    Route("/equipment/drafts/{draft_id}", read_route, methods=["GET"]),
    Route("/equipment/drafts/{draft_id}/load", load_route, methods=["POST"]),
    Route("/equipment/drafts/{draft_id}/ops", ops_route, methods=["POST"]),
    Route("/equipment/drafts/{draft_id}/discard", discard_route, methods=["POST"]),
    Route("/equipment/drafts/{draft_id}/save", idempotent(save_route), methods=["POST"]),
)
