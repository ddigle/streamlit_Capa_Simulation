# Purpose: Space 서버 편집본(적용한 배치 · FAB 대기분)을 들고 같은 저장소 함수로 저장 · 버린다.

"""Space 서버 편집본(결정 7 — 저장 안 한 편집은 서버가 번호 뒤에 든다).

지금 화면은 세션 칸(`equipment_data_workspace` 의 `BUFFER_KEY` · `PENDING_*_KEY` · `LAYOUT_ROLE_KEY`
· `PENDING_FAB_KEY`)에 적용한 배치를 쌓고, 「배치 저장」 이 `save_equipment_buffer` 한 곳으로 쓴다.
새 서버에는 세션이 없으므로 이 모듈이 같은 칸을 **편집본 객체 하나**에 든다.

- **열쇠** = (사람, 브라우저 탭, 설비 시나리오) — 일정 리비전은 편집본이 든 출발점이다.
  번호(`draft_id`)를 알아도 남의 것은 꺼내지 못한다(사람을 견준다).
- **남이 저장하면 다시 세운다** — 편집본을 꺼낼 때마다 세션 저장본 토큰(`revision_token`)을 견주고
  다르면 버리고 새로 세운다. 가정 역할로 찍힌 배치 편집은 남의 **공통** 저장(토큰의 일정 쪽
  그대로)이면 배치 일곱 칸을 새 저장본 위에 다시 얹는다(지금 `ensure_equipment_drafts` 의
  `reapply_layout_edits` 갈래 — 설계 9장). 버린 편집이 있었으면 응답이 지금 버림 알림
  (`discarded_notice` — `EQ-05`)과 같은 글을 싣는다.
- **적용**(`stage_floor` · `stage_fab`)은 지금 화면 적용 뒤의 반영(`replace_equipment_buffer` ·
  `stage_floor_*` · `stage_editor_module_layouts` · `stage_unit_renames` · `stamp_layout_role` ·
  `stage_fab_layout`)과 같은 규칙이다 — 저장값과 같아진 층 값은 대기분에서 빼고, 층마다 첫 대기분이
  본 저장값(`base`)만 남긴다.
- **저장**(`save`)은 `save_equipment_buffer` 의 몫 가운데 「남아야 할 벽」 을 그대로 탄다: 등급 벽
  (`grades.require_all` — 설비 편집본이면 `equipment.downtime`, FAB 대기분이 있으면 `equipment.save`
  를 한꺼번에), FAB 를 설비보다 먼저 따로 쓰기(FAB 거부가 설비 저장을 막지 않고 거부된 FAB 대기분은
  남김), 기존 보유대수 예시 행 막기, 모듈 묶음 바둑판 검사, 출발 리비전 · 공식 번호 · 층 본 값 ·
  배치 역할을 싣는 저장 요청(`EquipmentSaveRequest` → 저장소 `save_equipment`). 두 번 누름 거르기 ·
  이음 표지 · 제 저장 알아보기는 Streamlit 회차 꾀라 두지 않는다(화면이 누르는 동안 단추를 잠근다).
- 메모리 한 벌(한 프로세스 · 일꾼 1 전제 — `api.drafts` 머리말과 같다). 서버가 다시 서면 비워진다.
"""

from __future__ import annotations

import re
import threading
import time
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.space_editor import SpaceContext
    from capa_simulation.services.fab_layout import FabLayoutMark
    from capa_simulation.services.floor_layout_mark import FloorLayoutMark
    from capa_simulation.services.floor_layout_profile import FloorKey
    from capa_simulation.services.floor_layout_stack import FloorStack
    from capa_simulation.services.space_layout_edit import ModuleLayout, PendingRenames

Frames = tuple["pd.DataFrame", "pd.DataFrame", "pd.DataFrame"]

# 지금 화면 글(`app_pages/space_status.py` · `equipment_data_workspace.py`) — 화면 파일은
# import 하면 화면을 그려 옮겨 적는다.
FAB_SAVED_MESSAGE: Final = "S.PKG FAB 전체 배치를 저장했습니다. 설비 리비전과 무관한 현행값입니다."
NOTHING_SAVED_MESSAGE: Final = "바뀐 내용이 없어 저장하지 않았습니다."
# 지금 글은 단추 이름을 코드 글자(백틱)로 그린다 — 새 알림 칸은 마크다운을 안 그려 「…」 로 감싼다.
FAB_DISCARD_HINT: Final = (
    " FAB 대기분만 버리려면 Space 현황의 「저장 안 한 배치 변경」 › 「버리기」 › "
    "「FAB 배치만 버리기」 를 누르세요."
)
REBUILT_MESSAGE: Final = (
    "다른 사용자가 설비 데이터를 저장해 저장하지 않은 배치 편집을 버렸습니다 — 최신 저장본으로 "
    "다시 세웠습니다."
)
# 지금 화면 사건 알림 `EQ-05` 의 짧은 글(`ensure_equipment_drafts` — 「다른 사용자가 {number}을
# 저장해 내 설비 편집을 버렸습니다」).
REBUILT_SHORT: Final = "다른 사용자가 {number} 저장해 내 설비 편집을 버렸습니다"


@dataclass
class FabPending:
    """미저장 FAB 전체 배치 — 지금 `PendingFabLayout` 과 같은 칸."""

    canvas: tuple[float, float] | None
    marks: tuple[FabLayoutMark, ...] | None
    base: tuple[tuple[float, float] | None, str]


@dataclass
class SpaceDraft:
    """한 사람 · 한 탭 · 한 설비 시나리오 쌍의 Space 편집본."""

    draft_id: str
    user: str
    tab: str
    scenario_id: str
    schedule_id: str | None
    token: str
    base_common: str
    release_no: int
    official_scenario: bool
    scenario_name: str
    layout_role: str
    saved: Frames
    frames: Frames
    canvases: dict[FloorKey, tuple[float, float]] = field(default_factory=dict)
    marks: dict[FloorKey, tuple[FloorLayoutMark, ...]] = field(default_factory=dict)
    labels: dict[FloorKey, dict[str, str]] = field(default_factory=dict)
    stacks: dict[FloorKey, FloorStack] = field(default_factory=dict)
    bases: dict[FloorKey, Any] = field(default_factory=dict)
    renames: PendingRenames | None = None
    module_layouts: dict[str, ModuleLayout] = field(default_factory=dict)
    role: str | None = None
    fab: FabPending | None = None
    generation: int = 1
    touched_at: float = 0.0
    # 편집본이 나온 저장본의 (설비명, 호기 키) — 남의 공통 저장 뒤 가정 배치를 다시 얹을 때 호기를
    # 잇는 재료(지금 `DRAFT_UNIT_KEYS_KEY`).
    unit_keys: tuple[tuple[str, str], ...] = ()
    # 남의 저장으로 버린 편집이 있었으면 그 알림 — 다음 적용 · 버리기 · 저장까지 모든 응답이
    # 싣는다(동시 첫 요청 가운데 하나만 알아채고 나머지가 묻어 버리지 않게). `rebuilt_short` 는
    # 알림창 짧은 글(지금 `EQ-05` 의 text).
    rebuilt_note: str | None = None
    rebuilt_short: str | None = None
    # 버린 까닭이 된 저장(「공통 대장 r4」 · 「설비 시나리오 일정 r3」 — 지금 `_replaced_by_words`). 다시
    # 세운 그 요청이 「배치 저장」 이면 저장하지 않고 이 이름으로 거절한다(`common_conflict_reopened`).
    rebuilt_by: str | None = None

    # ------------------------------------------------------------------ 읽기
    def pending_renames(self) -> PendingRenames:
        from capa_simulation.services.space_layout_edit import PendingRenames

        return self.renames if self.renames is not None else PendingRenames()

    def floor_values_pending(self) -> bool:
        return bool(self.canvases or self.marks or self.labels or self.stacks)

    def frames_changed(self) -> bool:
        from capa_simulation.services.space_layout_edit import buffer_matches_saved

        return not buffer_matches_saved(self.saved, self.frames, self.pending_renames())

    def has_changes(self) -> bool:
        return self.frames_changed() or self.floor_values_pending() or self.fab is not None

    # ------------------------------------------------------------------ 층 적용 반영
    def _remember_base(self, key: FloorKey, base: Any) -> None:
        """그 층의 **첫** 대기분이 본 저장값만 남긴다. 대기분이 다 빠지면 함께 버린다
        (`_remember_base` 와 같다)."""
        if (
            key not in self.canvases
            and key not in self.marks
            and key not in self.labels
            and key not in self.stacks
        ):
            self.bases.pop(key, None)
        elif key not in self.bases and base is not None:
            self.bases[key] = base

    def stage_floor_value(self, slot: str, key: FloorKey, value: Any, *, base: Any) -> None:
        """층 값 하나(`canvases` · `marks` · `labels` · `stacks`)를 둔다 — None 이면 뺀다(저장값과
        같아짐)."""
        staged: dict[Any, Any] = getattr(self, slot)
        if value is None:
            staged.pop(key, None)
        else:
            staged[key] = value
        self._remember_base(key, base)

    def bump(self) -> None:
        self.generation += 1
        self.touched_at = time.time()
        self.rebuilt_note = None
        self.rebuilt_short = None
        self.rebuilt_by = None


class SpaceDraftStore:
    """편집본 한 벌(메모리)."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._by_key: dict[tuple[str, str, str], SpaceDraft] = {}

    @property
    def lock(self) -> threading.RLock:
        return self._lock

    def peek(self, key: tuple[str, str, str]) -> SpaceDraft | None:
        with self._lock:
            return self._by_key.get(key)

    def put(self, key: tuple[str, str, str], draft: SpaceDraft) -> None:
        with self._lock:
            self._by_key[key] = draft

    def drop(self, key: tuple[str, str, str]) -> SpaceDraft | None:
        with self._lock:
            return self._by_key.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._by_key.clear()


STORE: Final = SpaceDraftStore()


def who() -> tuple[str, str]:
    """요청 신원 칸의 (사람, 브라우저 탭). 통합인증 꺼짐 개발 길은 사람이 빈 글이다(편집 표 창구와
    같은 셈)."""
    from capa_simulation.auth import request_context

    held = request_context.current()
    user = held.identity.loginid if held is not None and held.identity is not None else ""
    tab = (held.tab if held is not None else None) or "-"
    return user, tab


def _key_of(context: SpaceContext, user: str, tab: str) -> tuple[str, str, str]:
    """편집본 열쇠 — (사람, 탭, 설비 시나리오). 일정 리비전은 열쇠가 아니라 편집본이 든 출발점이다 —
    남이 저장해 세션 쌍이 옮겨도 같은 편집본을 찾아 「다시 세움」 을 알린다."""
    session = context.session
    scenario = session.scenario.equipment_scenario_id if session.scenario is not None else ""
    return (user, tab, scenario)


@dataclass(frozen=True)
class Opened:
    """편집본을 연 결과 — 남의 저장으로 버린 편집이 있었으면 `rebuilt` 이 참이고 `note` 가 그
    알림(지금 `discarded_notice` 와 같은 글 · 맨 글)이다."""

    draft: SpaceDraft | None
    rebuilt: bool = False
    # 이 요청이 남의 저장을 처음 알아채 편집을 버리고 다시 세웠다(`rebuilt` 은 다음 적용까지 이어
    # 실리는 알림이고, 이것은 그 첫 요청에서만 참이다). 「배치 저장」 은 이때 쓰지 않는다 — 지금
    # 앱은 그 누름을 저장소 충돌로 거절하고 다시 연 화면의 알림을 보인 뒤 다시 저장하게 한다.
    now: bool = False

    @property
    def note(self) -> str | None:
        return self.draft.rebuilt_note if self.draft is not None else None

    @property
    def short(self) -> str | None:
        return self.draft.rebuilt_short if self.draft is not None else None


def _fresh(context: SpaceContext, user: str, tab: str) -> SpaceDraft:
    from capa_simulation.components.equipment_data_workspace import revision_token

    session = context.session
    snapshot = context.snapshot
    scenario = session.scenario
    frames = (snapshot.baseline.copy(), snapshot.equipment.copy(), snapshot.downtime.copy())
    return SpaceDraft(
        draft_id=uuid.uuid4().hex,
        user=user,
        tab=tab,
        scenario_id=scenario.equipment_scenario_id if scenario is not None else "",
        schedule_id=session.schedule_revision_id,
        token=revision_token(snapshot),
        base_common=snapshot.revision.revision_id,
        release_no=int(session.release_no or 0),
        official_scenario=bool(session.is_official_scenario),
        scenario_name=scenario.scenario_name if scenario is not None else "",
        layout_role=str(session.layout_role),
        saved=(snapshot.baseline, snapshot.equipment, snapshot.downtime),
        frames=frames,
        touched_at=time.time(),
        unit_keys=tuple((str(name), str(key)) for name, key in snapshot.unit_key_pairs),
    )


@dataclass(frozen=True)
class _Reapply:
    """남의 공통 저장으로 편집본을 다시 세우기 **전**에 든 다시 얹기 재료(지금
    `_ReapplyMaterial`)."""

    old_saved: pd.DataFrame
    buffer: pd.DataFrame
    origins: Mapping[str, str]
    old_keys: Mapping[str, str]
    approved: Mapping[str, ModuleLayout]


def _token_schedule(token: str) -> str:
    """쌍 토큰의 일정 쪽(지금 `_token_parts(...)[1]` — 옛 꼴 · 빈 저장소는 「-」)."""
    return token.partition("|")[2] or "-"


def _overlay_edit_count(held: SpaceDraft) -> int:
    """가정 역할로 찍힌 배치 편집의 호기 수(지금 `_stamped_overlay_edits`)."""
    from capa_simulation.components.equipment_data_workspace import layout_edits

    if held.role != "overlay":
        return 0
    return len(layout_edits(held.frames[1], held.saved[1], held.pending_renames().units).unit_names)


def _reapply_of(held: SpaceDraft, token: str) -> _Reapply | None:
    """다시 얹기 재료 — 가정 역할로 찍힌 배치 편집이 있고 토큰의 일정 쪽이 그대로(남의 **공통**
    저장)일 때만(지금 `_reapply_material`). 그 밖이면 None(지금처럼 버린다)."""
    from capa_simulation.components.equipment_data_workspace import layout_lock_origins

    if held.role != "overlay" or _token_schedule(held.token) != _token_schedule(token):
        return None
    if not held.unit_keys:
        return None
    saved = held.saved[1]
    return _Reapply(
        old_saved=saved.copy(),
        buffer=held.frames[1].copy(),
        origins=layout_lock_origins(held.frames[1], saved, held.pending_renames().units),
        old_keys=dict(held.unit_keys),
        approved=dict(held.module_layouts),
    )


def _live_rename_count(held: SpaceDraft) -> int:
    """저장 안 한 이름 바꿈 수(지금 `_live_rename_count` — 설비명 · Main 설비 바꿈마다 한 건)."""
    from capa_simulation.services.space_layout_edit import live_renames

    pending = held.renames
    if not pending:
        return 0
    live = live_renames(pending, held.saved[1], held.frames[1])
    return len(live.units) + len(live.groups)


def _rebuild(context: SpaceContext, held: SpaceDraft, user: str, tab: str) -> SpaceDraft | None:
    """남의 저장으로 토큰이 바뀐 편집본을 새 저장본 위에 다시 세운다(지금 `ensure_equipment_drafts`
    의 토큰 바뀜 갈래). 가정 배치 편집은 남의 공통 저장이면 다시 얹고 찍힌 역할을 남긴다. FAB
    대기분은 설비 리비전과 무관한 따로 쓰기라 남긴다. 버린 편집이 있었으면 지금 버림 알림과 같은
    글을 든다. 남길 것이 없으면 None(편집본을 세우지 않음)."""
    from capa_simulation.components.equipment_data_workspace import (
        _replaced_by_words,
        discarded_notice,
        revision_token,
    )
    from capa_simulation.services.korean_particle import object_particle
    from capa_simulation.services.layout_overlay import reapply_layout_edits

    snapshot = context.snapshot
    token = revision_token(snapshot)
    lost = held.frames_changed() or held.floor_values_pending()
    overlay_dropped = _overlay_edit_count(held) if lost else 0
    material = _reapply_of(held, token) if lost else None
    renames_dropped = _live_rename_count(held) if material is not None else 0
    reapplied = (
        reapply_layout_edits(
            material.old_saved,
            material.buffer,
            snapshot.equipment,
            origins=material.origins,
            old_keys=material.old_keys,
            new_names={str(key): str(name) for name, key in snapshot.unit_key_pairs},
            approved=material.approved,
        )
        if material is not None
        else None
    )
    if held.fab is None and not lost:
        return None
    fresh = _fresh(context, user, tab)
    fresh.fab = held.fab
    if reapplied is not None and reapplied.reapplied:
        # 다시 얹은 편집은 저장 안 한 편집이다 — 찍힌 역할 · 편집기 묶음 모양 승인(다시 얹은 결과
        # 에서도 그 모양인 묶음만 새 이름으로)을 남긴다.
        fresh.frames = (fresh.frames[0], reapplied.equipment, fresh.frames[2])
        fresh.module_layouts = dict(reapplied.approved)
        fresh.role = "overlay"
        fresh.generation += 1
    if lost:
        number = _replaced_by_words(held.token, snapshot)
        fresh.rebuilt_note = plain_text(
            discarded_notice(
                number,
                overlay_dropped=overlay_dropped,
                reapplied=reapplied,
                renames_dropped=renames_dropped,
            )
        )
        fresh.rebuilt_short = REBUILT_SHORT.format(number=f"{number}{object_particle(number)}")
        fresh.rebuilt_by = number
    return fresh


def open_draft(context: SpaceContext, *, create: bool) -> Opened:
    """이 요청 사람 · 탭 · 설비 쌍의 편집본. 저장본 토큰이 바뀌었으면(남이 저장) 새 저장본 위에
    다시 세운다(`_rebuild` — 가정 배치 편집은 남의 공통 저장이면 다시 얹는다) — 버린 것에 편집이
    있었으면 `rebuilt`. `create` 가 거짓이면 없는 편집본을 세우지 않는다."""
    from capa_simulation.components.equipment_data_workspace import revision_token

    user, tab = who()
    key = _key_of(context, user, tab)
    now = False
    with STORE.lock:
        held = STORE.peek(key)
        if held is not None and held.token != revision_token(context.snapshot):
            STORE.drop(key)
            held = _rebuild(context, held, user, tab)
            if held is not None:
                STORE.put(key, held)
                now = held.rebuilt_note is not None
        if held is None and create:
            held = _fresh(context, user, tab)
            STORE.put(key, held)
        return Opened(held, held is not None and held.rebuilt_note is not None, now)


def discard(context: SpaceContext, scope: str) -> SpaceDraft | None:
    """버리기 — `all`(모두 버리기 · 편집본 · 대기분 · FAB) · `fab`(FAB 배치만) · `layout`(배치
    변경만 — 배치 일곱 칸 · 층 대기분 · 찍힌 역할)."""
    from capa_simulation.components.equipment_data_workspace import layout_edits, revision_token

    user, tab = who()
    key = _key_of(context, user, tab)
    with STORE.lock:
        held = STORE.peek(key)
        if held is None:
            return None
        if scope == "all" or held.token != revision_token(context.snapshot):
            STORE.drop(key)
            return None
        if scope == "fab":
            held.fab = None
        elif scope == "layout":
            # 배치 일곱 칸을 저장본 값으로(새 호기는 자리 없이) — `discard_layout_edits` 규칙.
            lock = layout_edits(held.frames[1], held.saved[1], held.pending_renames().units)
            if lock:
                held.frames = (
                    held.frames[0],
                    lock.apply(held.frames[1], held.saved[1]),
                    held.frames[2],
                )
            held.canvases.clear()
            held.marks.clear()
            held.labels.clear()
            held.stacks.clear()
            held.bases.clear()
            held.module_layouts.clear()
            held.role = None
        held.bump()
        return held


# --------------------------------------------------------------------------- 적용 반영
def scenario_place(draft: SpaceDraft) -> str:
    """가정 배치가 저장될 곳 — 설비 시나리오 이름 「셋업 실무」(지금 `_scenario_place` — 새
    리비전이라 rN 을 적지 않는다. 맨 글이라 막기 글자 없이 「…」 만)."""
    return f"「{draft.scenario_name}」" if draft.scenario_name else "이 설비 시나리오"


def stage_floor_apply(
    context: SpaceContext,
    draft: SpaceDraft,
    made: Any,
    applied: Any,
    *,
    master: pd.DataFrame,
    downtime: pd.DataFrame,
    next_labels: dict[str, str],
    sizes: Mapping[str, int],
) -> str:
    """검증을 지난 층 적용을 편집본에 얹고 지금 화면의 적용 글을 돌려준다
    (`app_pages/space_status.py` 의 적용 뒤 반영 — `replace_equipment_buffer` · 모듈 모양 · 이름
    바꿈 · 층 캔버스 · 요소 · Main 설비명 위치 · 겹친 순서 · 역할 찍기)."""
    from capa_simulation.services.fab_layout import FLOOR_KEYS, floor_label
    from capa_simulation.services.floor_layout_mark import (
        floor_layout_fingerprint,
        marks_fingerprint,
    )
    from capa_simulation.services.floor_layout_profile import (
        DEFAULT_CANVAS_HEIGHT,
        DEFAULT_CANVAS_WIDTH,
    )
    from capa_simulation.services.floor_layout_stack import renamed_stack, same_stack, staged_stack
    from capa_simulation.services.korean_particle import with_topic_particle
    from capa_simulation.services.space_layout_edit import compose_renames, module_layouts

    key = made.key
    building, floor = key
    base = (
        made.stored_canvas,
        floor_layout_fingerprint(made.stored_marks, made.stored_labels, made.stored_stack_keys),
    )
    with STORE.lock:
        draft.frames = (draft.frames[0], master, downtime)
        touched = {change.unit_id for change in (*applied.changes, *applied.hidden_moves)}
        moved_groups = {
            applied.group_renames.get(str(row["group"]), str(row["group"]))
            for row in (*made.inputs.items, *made.inputs.ghosts)
            if row.get("group") in sizes and str(row["id"]) in touched
        }
        draft.module_layouts.update(module_layouts(master, moved_groups))
        if applied.renames:
            draft.renames = compose_renames(
                draft.pending_renames(), applied, saved=context.snapshot.equipment
            )
        if applied.canvas is not None:
            unchanged = applied.canvas == (
                made.stored_canvas or (DEFAULT_CANVAS_WIDTH, DEFAULT_CANVAS_HEIGHT)
            )
            draft.stage_floor_value(
                "canvases", key, None if unchanged else applied.canvas, base=base
            )
        if applied.marks is not None:
            unchanged = marks_fingerprint(applied.marks) == marks_fingerprint(made.stored_marks)
            draft.stage_floor_value("marks", key, None if unchanged else applied.marks, base=base)
        if next_labels != made.group_labels:
            draft.stage_floor_value(
                "labels",
                key,
                None if next_labels == made.stored_labels else next_labels,
                base=base,
            )
        if applied.stack is not None:
            received_ids = [str(item["id"]) for item in made.received.items]
            order_ids = received_ids + [unit.unit_id for unit in applied.created]
            order_groups = {
                str(item["id"]): str(item["group"]) if item.get("group") else None
                for item in (*made.received.items, *made.received.ghosts)
            }
            after_marks = applied.marks if applied.marks is not None else made.marks
            staged = staged_stack(
                applied.stack,
                base=made.stack,
                ids=order_ids,
                groups=order_groups,
                marks=after_marks,
            )
            unchanged = same_stack(
                staged, made.stored_stack, ids=order_ids, groups=order_groups, marks=after_marks
            )
            draft.stage_floor_value(
                "stacks",
                key,
                None if unchanged else renamed_stack(staged, applied.unit_renames),
                base=base,
            )
        moved_layout = bool(
            applied.changes
            or applied.hidden_moves
            or applied.created
            or applied.canvas is not None
            or applied.marks is not None
            or next_labels != made.group_labels
            or applied.stack is not None
        )
        if moved_layout and draft.role is None:
            draft.role = draft.layout_role if draft.layout_role in ("official", "overlay") else None
        draft.bump()
    renamed = (
        f" 이름 바꿈 {len(applied.renames)}건도 넣었습니다"
        + (
            " — 같은 호기라 비가동 일정의 설비명이 따라가고, 저장하면 모든 설비 시나리오의 일정이 "
            "새 이름을 따라갑니다."
            if applied.unit_renames
            else "."
        )
        if applied.renames
        else ""
    )
    inactive = context.floor_states.inactive
    sent_to = {change.move_to for change in applied.changes if change.move_to is not None}
    sent_note = "".join(
        f" 보낸 층 {with_topic_particle(floor_label(target))} 비활성 층입니다 — 호기는 그 층에 "
        "들어가고 Space 목록·도면에서 숨습니다."
        for target in FLOOR_KEYS
        if target in sent_to and target in inactive
    )
    overlay_note = (
        f" 저장하면 {scenario_place(draft)}의 가정 배치로 들어가고 공식 배치는 바뀌지 않습니다."
        if draft.layout_role == "overlay" and moved_layout
        else ""
    )
    return (
        f"{building} {floor} 배치를 편집본에 적용했습니다."
        + " 저장해야 다른 사람 화면에 반영됩니다."
        + overlay_note
        + renamed
        + sent_note
    )


FAB_APPLIED_MESSAGE: Final = (
    "S.PKG FAB 전체 배치를 이 세션에 적용했습니다. 저장해야 다른 사람 화면에 반영됩니다."
)


def stage_fab_apply(
    draft: SpaceDraft,
    *,
    next_canvas: tuple[float, float],
    next_marks: tuple[FabLayoutMark, ...],
    stored_canvas: tuple[float, float],
    stored_marks: tuple[FabLayoutMark, ...],
    base: tuple[tuple[float, float] | None, str],
) -> str:
    """FAB 적용을 대기분에 얹는다(`stage_fab_layout` — 저장값과 같아진 쪽은 빼고, 첫 대기분의
    본 값만 남긴다)."""
    from capa_simulation.services.fab_layout import fab_marks_fingerprint

    canvas = None if next_canvas == stored_canvas else next_canvas
    marks = (
        None
        if fab_marks_fingerprint(next_marks) == fab_marks_fingerprint(stored_marks)
        else next_marks
    )
    with STORE.lock:
        if canvas is None and marks is None:
            draft.fab = None
        else:
            draft.fab = FabPending(
                canvas=canvas,
                marks=marks,
                base=draft.fab.base if draft.fab is not None else base,
            )
        draft.bump()
    return FAB_APPLIED_MESSAGE


# --------------------------------------------------------------------------- 저장 안 한 배치 상자
DETAILS_HELP: Final = "변경 메모 · 저장자를 적고 바뀐 호기 · 이름 바꿈 목록을 봅니다."
DETAILS_NONE_HELP: Final = "FAB 전체 배치만 바뀌어 메모가 남을 리비전을 만들지 않습니다."
IDLE_MARK: Final = "저장할 배치 변경 없음"
IDLE_DETAILS_HELP: Final = "적용한 배치 변경이 없습니다."
IDLE_SAVE_HELP: Final = (
    "적용한 배치 변경이 없습니다 — 편집기에서 「적용」 을 누르면 저장할 수 있습니다."
)
IDLE_DISCARD_HELP: Final = "버릴 배치 변경이 없습니다."
DISCARD_ALL_HELP: Final = (
    "저장 안 한 설비 편집을 모두 버리고 최신 저장본으로 돌아갑니다. 가용설비 설비 마스터 탭의 "
    "저장 안 한 편집과 FAB 전체 배치도 함께 버려집니다."
)
DISCARD_FAB_HELP: Final = "설비·층 배치 편집은 두고 S.PKG FAB 전체 배치 대기분만 버립니다."
# 지금 화면 글(`_render_unsaved_layout_panel` 의 잠긴 회차 · `_discard_layout_only` ·
# `_discard_layout_and_load_latest`).
LOCKED_SAVE_MARK: Final = "배치 저장 잠김"
LOCKED_SAVE_HELP: Final = "배치 편집이 잠겨 이 배치 변경은 저장하지 않습니다 — "
LOCKED_SAVE_FALLBACK: Final = "최신을 불러온 뒤 다시 고칩니다."
DISCARD_LAYOUT_HELP: Final = (
    "호기 자리·크기·레이아웃표시와 층 도면 요소·Main 설비명 위치·캔버스 변경만 버립니다. 설비 "
    "마스터의 다른 편집과 이름 바꿈, FAB 전체 배치는 남습니다."
)
ONE_STEP_LOAD_HELP: Final = (
    "이 배치 변경을 버리고 곧바로 그 시나리오의 최신 리비전을 불러옵니다 — 배치 편집을 다시 할 수 "
    "있습니다. 저장하지 않은 S.PKG FAB 전체 배치는 남습니다."
)
LAYOUT_ONLY_LEFT: Final = (
    "배치 변경만 버렸습니다 — 설비 마스터의 다른 편집과 이름 바꿈은 남아 있습니다."
)
LAYOUT_ONLY_EMPTY: Final = "배치 변경만 버렸습니다 — 저장 안 한 설비 편집은 이제 없습니다."
NOTE_PLACEHOLDER_EXAMPLE: Final = "C1 1F 반입구 앞 정리"


_MARKDOWN_ESCAPE: Final = re.compile(r"\\([\\`*_{}\[\]()#+\-.!~|<>])")


def plain_text(text: str) -> str:
    """마크다운 자리 글(지금 화면 알림 · 성공 글 — `literal_markdown` · `quoted` 가 막은 글)을
    알림 칸이 그대로 그리는 맨 글로 — 막은 역빗금만 걷는다(새 알림 칸은 마크다운을 안 그린다)."""
    return _MARKDOWN_ESCAPE.sub(r"\1", text)


def plain(value: Any) -> Any:
    """표 칸 하나를 JSON 값으로 — 빈 값은 None, numpy 수는 파이썬 수, 날짜는 ISO 글."""
    import math
    from datetime import date, datetime

    import pandas as pd

    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (pd.Timestamp, datetime)):
        stamp = pd.Timestamp(value)
        return stamp.date().isoformat() if stamp == stamp.normalize() else stamp.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    item = getattr(value, "item", None)
    if callable(item) and not isinstance(value, (str, bytes)):
        value = item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (bool, int, float, str)):
        return value
    return str(value)


def rows_of(frame: pd.DataFrame) -> dict[str, Any]:
    """표 자료(열 이름 · 행 값) — 화면 표가 그대로 그린다."""
    columns = [str(column) for column in frame.columns]
    return {
        "columns": columns,
        "rows": [[plain(value) for value in row] for row in frame.itertuples(index=False)],
    }


# 같은 탭의 설비 마스터 편집본 · Space 편집본은 따로 들려 하나를 저장하면 다른 하나의 출발 리비전이
# 옮는다(지금 앱은 버퍼 하나라 한 트랜잭션에 함께 저장한다 — 가정, [정할 것] 편집본 합치기). 정하기
# 전에는 저장하지 않은 다른 쪽이 있으면 세 저장 창구(설비 마스터 「리비전 저장」 · Space 「배치 저장」 ·
# 사이드바 팝업 저장) 모두 쓰지 않고 까닭을 말한다. 둘 다 남았으면 한쪽을 버려야 저장되므로 글이 그
# 길을 함께 적는다(한쪽이 「먼저 저장」 하라고만 하면 두 창구가 서로를 가리켜 막힌다).
SPACE_PENDING_REFUSAL: Final = (
    "저장하지 않은 Space 배치 편집이 함께 있어 저장하지 않았습니다 — 두 편집은 함께 저장되지 "
    "않습니다. Space 현황 「저장 안 한 배치 변경」 › 「버리기」 로 배치 편집을 버린 뒤 저장하거나, "
    "이 설비 편집을 버린 뒤 Space 현황에서 배치를 저장하세요."
)
EQUIPMENT_PENDING_REFUSAL: Final = (
    "가용설비 현황 설비 마스터에 저장하지 않은 설비 편집 {count}건이 함께 있어 저장하지 "
    "않았습니다 — 두 편집은 함께 저장되지 않습니다. 설비 마스터 「모두 버리기」 로 그 편집을 버린 뒤 "
    "저장하거나, 배치 편집을 버린 뒤 설비 마스터에서 저장하세요."
)


def space_layout_pending(user: str, tab: str) -> bool:
    """그 탭에 저장하지 않은 Space 배치 편집(배치 일곱 칸 · 층 값 대기분)이 있는가. FAB 대기분은
    설비 리비전과 무관한 따로 쓰기라 다른 쪽 저장 뒤 다시 세움에도 남으므로 세지 않는다."""
    with STORE.lock:
        drafts = [draft for key, draft in STORE._by_key.items() if key[:2] == (user, tab)]
    return any(draft.frames_changed() or draft.floor_values_pending() for draft in drafts)


def equipment_master_edits(user: str, tab: str) -> int:
    """그 탭 설비 마스터 편집본(가용설비 현황 — `equipment_drafts`)의 저장하지 않은 편집 수. 지금
    앱은 두 화면이 편집본 하나를 함께 들어 「설비 마스터 다른 편집」 으로 세지만, 새 판은 따로
    들므로 불러오기가 함께 버릴 편집을 여기서 센다."""
    from capa_simulation.api import equipment_drafts

    item = equipment_drafts.BOOK.previous(user, tab)
    if item is None:
        return 0
    with item.lock:
        return int(equipment_drafts.unsaved_count(item))


def _latest_load(context: SpaceContext) -> dict[str, Any] | None:
    """잠금 줄 「최신 rM 불러오기」 가 옮길 쌍과 번호(그 시나리오 최신 일정 리비전)."""
    session = context.session
    scenario = session.scenario
    if (
        scenario is None
        or session.latest_revision_no is None
        or scenario.latest_schedule_revision_id is None
    ):
        return None
    return {
        "no": int(session.latest_revision_no),
        "target": {
            "scenario": scenario.equipment_scenario_id,
            "revision": scenario.latest_schedule_revision_id,
        },
    }


def summary(
    context: SpaceContext,
    draft: SpaceDraft | None,
    *,
    editable: bool,
    mode: Any = None,
) -> dict[str, Any]:
    """저장 안 한 배치 상자 재료(`_render_unsaved_layout_panel` 과 같은 셈) — 건수 조각 · 풍선 ·
    바뀐 호기 · 이름 바꿈 · 잠금. 층 배치 편집이 잠긴 회차에 남은 배치 변경이면 「배치 저장 잠김」
    표지 · 「배치 변경만 버리기」 풍선, 그리고 남이 그 시나리오에 다른 배치를 저장한 잠금(`mode`
    의 `lock_action == "latest"`)이고 버릴 것이 배치 변경뿐이면 한 단계 「배치 변경 버리고 최신 rM
    불러오기」(지금 개선 I72)를 싣는다."""
    import pandas as pd

    from capa_simulation.components.equipment_save_fields import (
        SAVED_BY_LABEL,
        SAVED_BY_PLACEHOLDER,
    )
    from capa_simulation.components.saved_note import NOTE_LABEL, note_placeholder
    from capa_simulation.services.equipment_bulk_delete import BASELINE_TARGET, DOWNTIME_TARGET
    from capa_simulation.services.space_layout_edit import (
        downtime_with_renames,
        layout_changes,
        name_changes,
        other_change_count,
        table_changed,
    )

    idle = {
        "pending": False,
        "idle": {
            "mark": IDLE_MARK,
            "detailsHelp": IDLE_DETAILS_HELP,
            "saveHelp": IDLE_SAVE_HELP,
            "discardHelp": IDLE_DISCARD_HELP,
        },
        "notePlaceholder": note_placeholder(NOTE_PLACEHOLDER_EXAMPLE),
        "noteLabel": NOTE_LABEL,
        "savedByLabel": SAVED_BY_LABEL,
        "savedByPlaceholder": SAVED_BY_PLACEHOLDER,
        "draftId": draft.draft_id if draft is not None else None,
        "generation": draft.generation if draft is not None else 0,
    }
    if draft is None or not draft.has_changes():
        return idle
    saved = draft.saved
    renames = draft.pending_renames()
    changed = draft.frames_changed()
    changes = layout_changes(saved[1], draft.frames[1], renames) if changed else pd.DataFrame()
    names = name_changes(saved[1], draft.frames[1], renames) if changed else pd.DataFrame()
    others = other_change_count(saved[1], draft.frames[1], renames) if changed else 0
    side_tables: list[str] = []
    if changed:
        renamed_downtime = downtime_with_renames(
            saved[2], renames, saved=saved[1], buffer=draft.frames[1]
        )
        side_tables = [
            label
            for label, before, after in (
                (BASELINE_TARGET, saved[0], draft.frames[0]),
                (DOWNTIME_TARGET, renamed_downtime, draft.frames[2]),
            )
            if table_changed(before, after)
        ]
    canvases, marks, labels, stacks = draft.canvases, draft.marks, draft.labels, draft.stacks
    fab_only_layout = changes.empty and names.empty and not draft.floor_values_pending()
    if fab_only_layout and not others and not side_tables and draft.fab is None:
        return idle
    parts = [f"호기 배치 {len(changes)}건"] if not changes.empty else []
    if not names.empty:
        parts.append(f"이름 바꿈 {len(names)}건")
    if canvases:
        parts.append(f"캔버스 {len(canvases)}개 층")
    if marks:
        parts.append(f"도면 요소 {len(marks)}개 층")
    if labels:
        parts.append(f"Main 설비명 위치 {len(labels)}개 층")
    if stacks:
        parts.append(f"겹친 순서 {len(stacks)}개 층")
    if draft.fab is not None:
        parts.append("S.PKG FAB 전체 배치")
    if others:
        parts.append(f"설비 마스터 다른 편집 {others}건")
    if side_tables:
        parts.append(f"{'·'.join(side_tables)} 표 편집")
    save_place = ""
    # 어디로 저장되나 — 지금 화면은 편집 잠금 판정의 배치 역할(`edit_mode.layout`)로 가른다(잠긴
    # 회차에는 저장 자리를 말하지 않는다). 판정을 받지 못한 부름은 세션 역할로.
    layout_mode = getattr(mode, "layout", None) if mode is not None else draft.layout_role
    if layout_mode == "overlay" and not fab_only_layout:
        renamed_to_common = (
            "이름 바꿈은 공통 대장에 저장합니다(어느 설비 시나리오에서나 같은 호기의 이름). "
        )
        layout_changed = not changes.empty or draft.floor_values_pending()
        save_place = (
            f"{scenario_place(draft)}의 새 리비전(가정 배치)으로 저장합니다 — "
            "공식 배치는 바뀌지 않습니다. " + (renamed_to_common if not names.empty else "")
            if layout_changed
            else renamed_to_common
        )
    save_help = (
        save_place + "적용한 변경은 이 화면(세션)에만 있습니다. 저장해야 도면·요약과 다른 사람 "
        "화면에 반영됩니다."
        + (
            f" 가용설비 현황 설비 마스터 탭의 저장 안 한 다른 편집 {others}건도 함께 저장됩니다."
            if others
            else ""
        )
        + (
            f" 가용설비 현황 설비 마스터 탭의 {'·'.join(side_tables)} 표 편집도 함께 저장됩니다."
            if side_tables
            else ""
        )
        + (
            " FAB 전체 배치는 설비 리비전을 만들지 않고 따로 저장합니다."
            if draft.fab is not None
            else ""
        )
    )
    layout_locked = not editable and bool(not changes.empty or draft.floor_values_pending())
    fab_only = fab_only_layout and not others and not side_tables
    locked: dict[str, Any] = {}
    if layout_locked:
        reason = getattr(mode, "lock_reason", None)
        locked["lockedMark"] = {
            "icon": "lock",
            "text": LOCKED_SAVE_MARK,
            "help": LOCKED_SAVE_HELP + (plain_text(reason) if reason else LOCKED_SAVE_FALLBACK),
        }
        locked["discardLayoutHelp"] = DISCARD_LAYOUT_HELP
        latest = _latest_load(context)
        if (
            getattr(mode, "lock_action", None) == "latest"
            and latest is not None
            and names.empty
            and not others
            and not side_tables
            and not equipment_master_edits(draft.user, draft.tab)
        ):
            locked["loadLatest"] = {
                "label": f"배치 변경 버리고 최신 r{latest['no']} 불러오기",
                "help": ONE_STEP_LOAD_HELP,
                "target": latest["target"],
            }
    return {
        **idle,
        **locked,
        "pending": True,
        "parts": parts,
        "title": "저장 안 한 배치 변경",
        "fabOnly": fab_only,
        "detailsHelp": DETAILS_NONE_HELP if fab_only else DETAILS_HELP,
        "saveHelp": (
            "배치 편집이 잠겨 저장하지 않습니다 — 「배치 변경만 버리기」 를 쓰세요."
            if layout_locked
            else save_help
        ),
        "saveDisabled": layout_locked,
        "layoutLocked": layout_locked,
        "discardAllHelp": DISCARD_ALL_HELP,
        "discardFab": draft.fab is not None,
        "discardFabHelp": DISCARD_FAB_HELP,
        "changes": rows_of(changes) if not changes.empty else None,
        "changesLabel": f"바뀐 호기 {len(changes)}건" if not changes.empty else None,
        "names": rows_of(names) if not names.empty else None,
        "namesLabel": f"이름 바꿈 {len(names)}건" if not names.empty else None,
    }


# --------------------------------------------------------------------------- 저장
class SaveRefused(Exception):
    """저장하지 않았다 — 글은 지금 화면의 저장 오류 글과 같은 꼴. FAB 만 거부되고 설비 쪽은 썼으면
    `equipment_saved` 가 참이고 `follow` 가 그 저장이 옮길 쌍이다(화면이 쌍을 옮기고 설비 저장본을
    읽는 다른 화면을 다시 받게 — 지금 `_after_equipment_save` 는 FAB 거부 글 앞에 돈다)."""

    def __init__(
        self,
        message: str,
        *,
        equipment_saved: bool = False,
        follow: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.equipment_saved = equipment_saved
        self.follow = follow


def _example_rows(baseline: pd.DataFrame) -> int:
    from capa_simulation.components.equipment_data_workspace import _example_baseline_rows

    return len(_example_baseline_rows(baseline))


def _layout_role_of(draft: SpaceDraft) -> str | None:
    """저장 요청의 대조 역할(`_layout_role_of` 와 같다) — 찍힌 역할, 없으면 배치 편집 · 층 값이 있을
    때 세션 역할, 배치를 건드리지 않았으면 None."""
    from capa_simulation.components.equipment_data_workspace import layout_edits

    if draft.role is not None:
        return draft.role
    if draft.floor_values_pending() or layout_edits(
        draft.frames[1], draft.saved[1], draft.pending_renames().units
    ):
        return "official" if draft.official_scenario else "overlay"
    return None


def _save_fab(database: str, draft: SpaceDraft) -> bool:
    """FAB 대기분을 쓴다(설비 리비전 없음 · 감사 `data_drawing_save`). 썼으면 대기분 · 캐시를
    비우고 True."""
    from capa_simulation.persistence.equipment_cache import (
        clear_floor_layout_cache,
        get_equipment_repository,
    )

    pending = draft.fab
    if pending is None:
        return False
    marks = [mark.editor_payload() for mark in pending.marks] if pending.marks is not None else None
    wrote = get_equipment_repository(database).save_fab_layout(
        canvas=pending.canvas, marks=marks, base=pending.base
    )
    draft.fab = None
    if wrote:
        clear_floor_layout_cache()
    return wrote


@dataclass(frozen=True)
class Saved:
    """「배치 저장」 결과 — 알림 글과, 이 저장이 쌍을 든 탭의 시나리오에 새 일정 리비전을 썼으면
    옮길 쌍(`follow` — 지금 앱은 저장한 세션이 새 리비전으로 옮는다, `follow_after_save`)."""

    message: str
    follow: dict[str, str] | None = None


def save(context: SpaceContext, draft: SpaceDraft, note: str, saved_by: str | None) -> Saved:
    """「배치 저장」 — 지금 `save_equipment_buffer`(FAB 먼저 · 설비 · 층 값 한 트랜잭션)와 같은
    벽 · 차례 · 글. 저장하지 않으면 `SaveRefused`(글), 등급 거절은 그대로 올린다. 가정 배치처럼 그
    시나리오에 새 일정 리비전을 쓰면 쌍을 든 탭이 옮길 쌍을 함께 돌려준다 — 옮기지 않으면 그 탭의
    쌍이 제 저장으로 낡아 배치 편집이 잠긴다."""
    from capa_simulation.auth import grades
    from capa_simulation.components.equipment_data_workspace import (
        floor_layout_words,
        save_result_message,
    )
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import (
        clear_equipment_snapshot_cache,
        clear_floor_layout_cache,
        get_equipment_repository,
    )
    from capa_simulation.persistence.equipment_repository import EquipmentSaveRequest
    from capa_simulation.services.space_layout_edit import (
        module_layout_message,
        module_layout_violations,
    )

    database = context.database
    grades.require_all(
        ["equipment.downtime", *(["equipment.save"] if draft.fab is not None else [])]
    )
    leftovers = _example_rows(draft.frames[0])
    if leftovers:
        raise SaveRefused(
            f"기존 보유대수에 지우지 않은 예시 행이 {leftovers}건 남아 있습니다. "
            "실제 값으로 고치거나 지운 뒤 저장하세요."
        )
    fab_pending = draft.fab
    fab_error: str | None = None
    try:
        fab_saved = _save_fab(database, draft)
    except BOOTSTRAP_ERRORS as error:
        fab_saved, fab_error = False, bootstrap_error_message(error)
        draft.fab = fab_pending
    renames = draft.pending_renames()
    violations = module_layout_violations(
        draft.saved[1], draft.frames[1], renames=renames.units, approved=draft.module_layouts
    )
    canvases = dict(draft.canvases)
    marks = {key: [mark.editor_payload() for mark in staged] for key, staged in draft.marks.items()}
    labels = dict(draft.labels)
    stacks = dict(draft.stacks)
    try:
        if violations:
            raise ValueError(module_layout_message(violations))
        request = EquipmentSaveRequest(
            baseline=draft.frames[0],
            equipment=draft.frames[1],
            downtime=draft.frames[2],
            equipment_scenario_id=draft.scenario_id,
            base_common_revision_id=draft.base_common,
            base_schedule_revision_id=draft.schedule_id,
            renames=dict(renames.units),
            group_renames=dict(renames.groups),
            note=note,
            saved_by=saved_by,
            expected_release_no=draft.release_no,
            floor_canvases=canvases,
            floor_marks=marks,
            floor_layout_bases=dict(draft.bases),
            floor_group_labels=labels,
            floor_stacks=stacks,
            expected_layout_role=_layout_role_of(draft),
        )
        result = get_equipment_repository(database).save_equipment(request)
    except grades.REFUSALS:
        raise
    except BOOTSTRAP_ERRORS as error:
        reason = bootstrap_error_message(error)
        if fab_saved:
            raise SaveRefused(
                f"S.PKG FAB 전체 배치는 저장했지만 설비·층 배치는 저장하지 못했습니다: {reason}"
            ) from error
        if fab_error is not None:
            raise SaveRefused(
                f"설비·층 배치를 저장하지 못했습니다: {reason} S.PKG FAB 전체 배치도 저장하지 "
                f"못했습니다: {fab_error}{FAB_DISCARD_HINT}"
            ) from error
        raise SaveRefused(reason) from error
    wrote = result.wrote_revision or result.floor_values_written or result.release_no is not None
    from capa_simulation.api.equipment_scenario_tools import follow_after_save

    follow = follow_after_save(
        draft.scenario_id,
        result.schedule.schedule_revision_id if result.schedule is not None else None,
    )
    fab = " S.PKG FAB 전체 배치도 저장했습니다." if fab_saved else ""
    floor_layouts = (
        floor_layout_words(canvases, marks, labels, stacks) if result.floor_values_written else ""
    )
    if not wrote:
        message = FAB_SAVED_MESSAGE if fab_saved else NOTHING_SAVED_MESSAGE
    else:
        layouts = f" {floor_layouts}도 함께 저장했습니다." if floor_layouts else ""
        if not result.wrote_revision:
            message = (
                f"{NOTHING_SAVED_MESSAGE}{fab}"
                if not floor_layouts
                else (
                    f"설비 마스터가 바뀌지 않아 새 리비전 없이 {floor_layouts}만 저장했습니다.{fab}"
                )
            )
        else:
            message = save_result_message(result, scenario_name=draft.scenario_name) + layouts + fab
        clear_equipment_snapshot_cache()
        if result.floor_values_written:
            clear_floor_layout_cache()
        # 저장한 편집본은 버린다 — 다음 요청이 새 저장본에서 다시 세운다(FAB 대기분은 남긴 것만).
        # 남긴 FAB 대기분은 배치 · 층 값 없는 편집본에 든다 — 방금 저장한 배치 편집과 옛 저장본을
        # 그대로 들면 다음 요청이 제 저장을 남의 저장으로 알아 「다른 사용자가 … 버렸습니다」(EQ-05)를
        # 낸다. 토큰은 옛것이라 다음 요청이 새 저장본으로 말없이 다시 세우고 FAB 대기분만 옮긴다.
        kept_fab = draft.fab
        user, tab = draft.user, draft.tab
        STORE.drop((user, tab, draft.scenario_id))
        if kept_fab is not None:
            fresh = replace(
                draft,
                draft_id=uuid.uuid4().hex,
                frames=(draft.saved[0].copy(), draft.saved[1].copy(), draft.saved[2].copy()),
                canvases={},
                marks={},
                labels={},
                stacks={},
                bases={},
                renames=None,
                module_layouts={},
                role=None,
                fab=kept_fab,
                generation=1,
                rebuilt_note=None,
                rebuilt_short=None,
                rebuilt_by=None,
            )
            STORE.put((user, tab, draft.scenario_id), fresh)
    if fab_error is None:
        return Saved(message, follow)
    if message == NOTHING_SAVED_MESSAGE:
        raise SaveRefused(f"{fab_error}{FAB_DISCARD_HINT}")
    raise SaveRefused(
        "S.PKG FAB 전체 배치만 저장하지 못했습니다(이 화면의 FAB 대기분은 남겼습니다): "
        f"{fab_error}{FAB_DISCARD_HINT} 설비 쪽은 저장했습니다 — {message}",
        equipment_saved=wrote,
        follow=follow,
    )


def save_fab_only(context: SpaceContext, draft: SpaceDraft) -> str:
    """설비 저장본이 없는 화면의 저장 — FAB 대기분만(`frames is None` 갈래)."""
    from capa_simulation.auth import grades

    grades.require_all(["equipment.save"])
    return FAB_SAVED_MESSAGE if _save_fab(context.database, draft) else NOTHING_SAVED_MESSAGE


__all__ = [
    "EQUIPMENT_PENDING_REFUSAL",
    "FAB_SAVED_MESSAGE",
    "NOTHING_SAVED_MESSAGE",
    "REBUILT_MESSAGE",
    "STORE",
    "FabPending",
    "Opened",
    "SPACE_PENDING_REFUSAL",
    "SaveRefused",
    "Saved",
    "SpaceDraft",
    "discard",
    "open_draft",
    "save",
    "save_fab_only",
    "space_layout_pending",
    "summary",
    "who",
]
