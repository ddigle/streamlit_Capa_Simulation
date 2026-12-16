# Purpose: 탭마다 한 벌인 설비 편집본(세 표 · 층 · FAB 대기분)을 들고 저장소 함수로 쓰고 버린다.

"""설비 편집본 한 벌(결정 7 — 저장 안 한 편집은 서버가 번호 뒤에 든다 · 12-02 끝 검토 R2 (가)).

지금 앱은 세션 칸 하나(`equipment_data_workspace` 의 `BUFFER_KEY` · `PENDING_*_KEY` ·
`PENDING_RENAMES_KEY` · `LAYOUT_ROLE_KEY` · `EDITOR_MODULE_LAYOUTS_KEY` · `PENDING_FAB_KEY` ·
`GRID_OVERLAY_KEY` · `GRID_UNDO_KEY`)를 가용설비 설비 마스터 탭과 Space 현황이 함께 쓰고, 세 저장
창구(설비 마스터 「리비전 저장」 · Space 「배치 저장」 · 사이드바 설비 시나리오 팝업)가 모두
`save_equipment_buffer` 한 곳으로 쓴다. 새 서버에는 세션이 없으므로 이 모듈이 같은 칸을 **사람 ·
탭마다 편집본 객체 하나**(`SpaceDraft`)에 든다 — 설비 마스터 편집본(`api.equipment_drafts`)은 그
위의 표 모양(불러온 목록 · 칸 결과)이고 세 표 · 이름 바꿈 · 못 읽은 칸 · 되돌리기는 이 편집본 것을
읽고 쓴다.

- **열쇠** = (사람, 브라우저 탭) — 설비 시나리오 쌍(`pair` — 요청 머리 `X-Capa-Eq`)과 저장본 토큰은
  편집본이 든 출발점이다. 번호(`draft_id`)를 알아도 남의 것은 꺼내지 못한다(사람을 견준다).
- **남이 저장하면 다시 세운다** — 같은 쌍인데 저장본 토큰(`revision_token`)이 바뀌었으면 버리고 새로
  세운다. 가정 역할로 찍힌 배치 편집은 남의 **공통** 저장(토큰의 일정 쪽 그대로)이면 배치 일곱 칸을
  새 저장본 위에 다시 얹는다(지금 `ensure_equipment_drafts` 의 `reapply_layout_edits` 갈래 — 설계
  9장). **일정 편집**(날짜 여섯 · 시나리오 메모 · 비가동 줄)은 이 시나리오의 일정을 남이 고치지
  않았을 때(`_schedule_carries` — 남의 공통 저장 · 입력 비가동 저장 · 다른 시나리오의 「함께 넣기」
  만) 새 저장본 위에 다시 얹는다(`services.equipment_schedule_rebase`) — 지금 앱은 버린다. 다시
  얹었거나 버린 편집이 있었으면 응답이 사건 알림 `EQ-05` 글을 싣는다(일정 편집이 없었으면 지금
  버림 알림 `discarded_notice` 와 같은 글). FAB 대기분은 남긴다. **이 탭이 쌍을 바꿨으면**(쌍이
  다름) 저장 안 한 설비 편집이 있을 때 새로 열지 않고 (지금 `select_equipment_scenario` 의 거절 —
  확인한 불러오기는 먼저 버린다), 없으면 새 쌍에서 말없이 다시 세우며 FAB 대기분을 옮긴다(지금
  `reset_equipment_drafts(keep_fab=True)`).
- **적용**(`stage_floor` · `stage_fab`)은 지금 화면 적용 뒤의 반영(`replace_equipment_buffer` ·
  `stage_floor_*` · `stage_editor_module_layouts` · `stage_unit_renames` · `stamp_layout_role` ·
  `stage_fab_layout`)과 같은 규칙이다 — 저장값과 같아진 층 값은 대기분에서 빼고, 층마다 첫 대기분이
  본 저장값(`base`)만 남긴다. 세 표가 바뀌면 설비 마스터 표의 되돌리기를
  비운다(`_forget_grid_undo`).
- **저장**(`save`)은 `save_equipment_buffer` 의 「남아야 할 벽」 을 그대로 탄다: 등급 벽
  (`grades.require_all` — `equipment.downtime`, FAB 대기분이 있으면 `equipment.save` 를 한꺼번에),
  설비 마스터 표 못 읽은 칸, 기존 보유대수 예시 행, FAB 를 설비보다 먼저 따로 쓰기(FAB 거부가 설비
  저장을 막지 않고 거부된 FAB 대기분은 남김), 모듈 묶음 바둑판 검사(편집기 적용 묶음 승인), 낡은
  세션의 낡기 전 편집, 출발 리비전 · 공식 번호 · 층 본 값 · 배치 역할을 싣는 저장
  요청(`EquipmentSaveRequest` → 저장소 `save_equipment`). 세 창구가 같은 함수를 부르고 창구마다 앞
  판정(설비 마스터 막는 수 · Space 첫 알아챔 거절 · 팝업 바뀐 것 없음)만 따로다. 두 번 누름 거르기 ·
  이음 표지 · 제 저장 알아보기는 Streamlit 회차 꾀라 두지 않는다(화면이 누르는 동안 단추를 잠근다).
- 잠금은 탭마다 하나(`SpaceDraftStore.tab_lock` — 다시 들어가도 되는 잠금)다. 읽고 고쳐 쓰는 길(적용
  · 설비 마스터 op · 버리기 · 저장 · 다시 세움)은 그 잠금 안에서 돈다 — 두 화면의 편집이 서로를 덮지
  않게. 편집본 책(`STORE.lock`)은 그 안에서 잠깐만 잡는다(차례: 탭 잠금 → 책 잠금).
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
    from capa_simulation.equipment_scenario_activation import EquipmentSession
    from capa_simulation.persistence.equipment_repository import (
        EquipmentScenarioSummary,
        EquipmentSnapshot,
    )
    from capa_simulation.services.equipment_grid import CopiedDowntime
    from capa_simulation.services.equipment_schedule_rebase import SavedSchedule
    from capa_simulation.services.fab_layout import FabLayoutMark
    from capa_simulation.services.floor_layout_mark import FloorLayoutMark
    from capa_simulation.services.floor_layout_profile import FloorKey
    from capa_simulation.services.floor_layout_stack import FloorStack
    from capa_simulation.services.layout_overlay import ReappliedLayout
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
# 「이 시나리오에 넣기」 로 넣은 호기의 저장 결과 문장(새 화면에만 있는 조작이라 지금 앱 글이 없다).
INCLUDED_SENTENCE: Final = " 일정 없음 호기 {count:,}대를 이 시나리오에 넣었습니다."
# 저장 안 한 배치 변경 상자의 그 조각 — 「배치 저장」 이 함께 넣는다.
INCLUDED_PART: Final = "이 시나리오에 넣을 호기 {count:,}대"
REBUILT_MESSAGE: Final = (
    "다른 사용자가 설비 데이터를 저장해 저장하지 않은 배치 편집을 버렸습니다 — 최신 저장본으로 "
    "다시 세웠습니다."
)
# 지금 화면 사건 알림 `EQ-05` 의 짧은 글(`ensure_equipment_drafts` — 「다른 사용자가 {number}을
# 저장해 내 설비 편집을 버렸습니다」).
REBUILT_SHORT: Final = "다른 사용자가 {number} 저장해 내 설비 편집을 버렸습니다"
# 고치던 일정을 새 저장본 위에 다시 얹었을 때의 짧은 글 — 버린 것이 없을 때 · 일정 밖 편집은 버렸을
# 때 · 남이 지운 호기의 편집만 있었을 때 · 지운 호기의 몫이 섞였을 때 · 함께 들어온 같은 비가동을 내
# 값이 대신했을 때. 둘이 겹치면 잃은 것이 먼저다 — 지운 호기 → 일정 밖 편집 → 같은 비가동 차례로
# 하나만 말하고 전문이 모두 말한다.
CARRIED_SHORT: Final = "{cause} 편집본을 새로 세웠습니다 — 일정 편집 {count:,}건은 다시 얹었습니다"
CARRIED_REST_SHORT: Final = (
    "{cause} 일정 밖 편집을 버렸습니다 — 일정 편집 {count:,}건은 다시 얹었습니다"
)
GONE_SHORT: Final = "{cause} 지운 호기의 일정 편집 {count:,}건을 버렸습니다"
CARRIED_GONE_SHORT: Final = (
    "{cause} 일정 편집 {count:,}건은 다시 얹고 지운 호기의 {gone:,}건은 버렸습니다"
)
CARRIED_OVER_SHORT: Final = (
    "{cause} 일정 편집 {count:,}건을 다시 얹었습니다 — 같은 비가동 {over:,}건은 내 값"
)
# 남의 저장을 처음 알아챈 저장 누름의 거절(세 저장 창구) — 고치던 일정을 다시 얹었을 때.
CARRIED_REFUSAL: Final = (
    "다른 사용자가 먼저 저장해 일정 편집 {count:,}건을 다시 얹었습니다 — 확인 뒤 저장하세요"
)
# 새로 세운 까닭 — 공통 대장이 바뀌었으면 남의 저장, 그대로면 다른 시나리오 저장이 이 시나리오에
# 함께 넣은 것(새 비가동).
SAVED_CAUSE: Final = "다른 사용자가 {number} 저장해"
SPREAD_CAUSE: Final = "다른 시나리오의 「함께 넣기」 {number} 들어와"
# 다른 사람이 저장하기 전에 넣은 호기 — 지금 앱에는 없는 편집이라 `stale_save_reasons` 가 모른다.
STALE_INCLUDED_LINE: Final = (
    "다른 사람이 저장하기 전에 「이 시나리오에 넣기」 로 넣은 호기 {count:,}대({names})는 저장되지 "
    "않습니다 — {place} 그 호기를 되돌리면(↶) 공통 칸은 저장됩니다. 넣으려면 최신을 불러와 다시 "
    "넣습니다"
)
# 고치는 사이 공식이 바뀐 저장의 거절 — 한 번 말하고 다음 누름은 쓴다.
OFFICIAL_SINCE: Final = (
    "그 사이 {name} 공식 v{no}{particle} 지정되어 저장하지 않았습니다 — 저장하면 새 공식이 됩니다. "
    "확인한 뒤 다시 저장하세요."
)
OFFICIAL_MOVED: Final = (
    "그 사이 공식이 v{no}{particle} 바뀌어 저장하지 않았습니다 — 저장하면 새 공식이 됩니다. "
    "확인한 뒤 다시 저장하세요."
)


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
    # 이 탭이 아는 최신 공식 번호 — 저장이 공식을 새로 낼 때 저장소가 대조한다(`know_release`).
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
    # 버린 까닭이 된 저장(「공통 대장 r4」 · 「설비 시나리오 일정 r3」 — 지금 `_replaced_by_words`).
    # 다시 세운 그 요청이 「배치 저장」 이면 저장하지 않고 이 이름으로
    # 거절한다(`common_conflict_reopened`).
    rebuilt_by: str | None = None
    # 편집본을 세운 요청이 실은 설비 시나리오 쌍(`X-Capa-Eq` — 없으면 None = 새 세션 기본값). 저장본
    # 토큰이 바뀐 까닭을 가른다 — 같은 쌍이면 남의 저장, 다른 쌍이면 이 탭이 쌍을 바꾼 것이다.
    pair: tuple[str, str | None] | None = None
    # 설비 마스터 표의 칸 초안(못 읽은 글 — 편집본 밖, 지금 `GRID_OVERLAY_KEY`)과 표의 되돌리기
    # 단계(지금 `GRID_UNDO_KEY`). 편집본과 함께 버려지고, 못 읽은 칸이 남으면 어느 창구도 저장하지
    # 않는다(`save_equipment_buffer` 의 `unsaved_grid_drafts`).
    overlay: dict[str, str] = field(default_factory=dict)
    undo: tuple[Any, ...] = ()
    # 표 밖(Space 적용 · 배치 변경만 버리기 · 남의 저장 뒤 고치던 일정을 다시 얹음)이 세 표를 바꿔
    # 비운 되돌리기가 있었다 — 설비 마스터 표가 다음에 열 때 한 번 알린다(지금 `_forget_grid_undo`
    # 의 알림).
    undo_cleared: bool = False
    # 설비 마스터 표 모양이 이 편집본 세대에서 센 저장 안 한 고침 수(칸 고침 + 다른 두 표) — 미저장
    # 셈이 표 모양을 다시 짓지 않고 쓴다(세대가 다르면 쓰지 않는다).
    master_count: tuple[int, int] | None = None
    # 배치 편집 판정 메모 — ((번호, 세대), 있나). 세대가 같으면 다시 재지 않는다
    # (`has_layout_edits`).
    layout_memo: tuple[tuple[str, int], bool] | None = None
    # 저장 안 한 일정 편집 수 메모 — ((번호, 세대), 수). 세대가 같으면 다시 세지
    # 않는다(`schedule_edits`).
    schedule_memo: tuple[tuple[str, int], int] | None = None
    # Space 「호기 정보」 창에서 고쳐 적용한 칸(지금 설비명, 칸 — 따라간 묶음 형제 칸 포함, 지금
    # `PENDING_SHEET_CELLS_KEY`). 저장 안 한 배치 상자가 지금도 저장본과 다른 칸을 「호기 정보 칸
    # n건」 으로 세고 「설비 마스터 다른 편집」 셈에서 뺀다. 편집본과 함께 버려지고(다시 세움 · 모두
    # 버리기 · 저장), 「배치 변경만 버리기」 는 남긴다(지금 `discard_layout_edits`).
    sheet_cells: frozenset[tuple[str, str]] = frozenset()
    # 「이 시나리오에 넣기」 로 넣은 일정 없음 호기 — 저장본 설비명(호기 키는 `unit_keys` 가
    # 잇는다). 공식에도 일정이 없는 호기는 세 표가 그대로라 이 목록이 유일한 고침이다. 저장 요청이
    # 싣는다.
    included: frozenset[str] = frozenset()
    # 그때 끼운 공식 비가동(`equipment_grid.GridState.copied`) — `included` 와 늘 함께 다닌다.
    copied: frozenset[CopiedDowntime] = frozenset()

    # ------------------------------------------------------------------ 읽기
    def pending_renames(self) -> PendingRenames:
        from capa_simulation.services.space_layout_edit import PendingRenames

        return self.renames if self.renames is not None else PendingRenames()

    def floor_values_pending(self) -> bool:
        return bool(self.canvases or self.marks or self.labels or self.stacks)

    def frames_changed(self) -> bool:
        from capa_simulation.services.space_layout_edit import buffer_matches_saved

        return bool(self.included) or not buffer_matches_saved(
            self.saved, self.frames, self.pending_renames()
        )

    def has_changes(self) -> bool:
        return self.frames_changed() or self.floor_values_pending() or self.fab is not None

    def unsaved_count(self) -> int:
        """저장 안 한 설비 편집 수 — 지금 `has_unsaved_equipment_edits`(FAB 대기분은 세지 않는다)의
        수 꼴. 설비 마스터 표가 이 세대에서 센 고침 수가 있으면 그것(칸 고침 + 다른 두 표 — 되돌린
        칸은 빠진다), 없으면 세 표 · 이름 바꿈이 저장본과 다를 때 1, 그리고 못 읽은 칸 수와 층 값
        대기분(있으면 1)을 더한다."""
        count = len(self.overlay) + (1 if self.floor_values_pending() else 0)
        held = self.master_count
        if held is not None and held[0] == self.generation:
            return count + held[1]
        return count + (1 if self.frames_changed() else 0)

    def unsaved(self) -> bool:
        return self.unsaved_count() > 0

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

    def stage_sheet_cells(self, cells: Any, *, renames: Mapping[str, str] | None = None) -> None:
        """창에서 고쳐 적용한 칸을 더한다(지금 `stage_sheet_cells`). `renames` 는 같은 적용의 설비명
        바꿈(옛 이름 → 새 이름) — 앞서 둔 칸과 이번 칸(옛 이름으로 온다)이 새 이름을 따라간다."""
        moves = dict(renames or {})
        self.sheet_cells = frozenset(
            (moves.get(str(unit), str(unit)), str(column))
            for unit, column in (*self.sheet_cells, *cells)
        )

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
    """편집본 한 벌(메모리) — 사람 · 탭마다 하나."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._by_key: dict[tuple[str, str], SpaceDraft] = {}
        self._tab_locks: dict[tuple[str, str], threading.RLock] = {}
        self._tab_locks_guard = threading.Lock()
        # 탭마다 「호기 정보」 창 칸 판정 메모(지금 세션 칸 `space_sheet_verdict_v1` ·
        # `space_sheet_refused_v1` · `space_sheet_check_seen_v1`) — 편집본이 없어도(첫 적용 앞)
        # 쓴다.
        self._sheet_memos: dict[tuple[str, str], dict[str, Any]] = {}

    @property
    def lock(self) -> threading.RLock:
        return self._lock

    def tab_lock(self, user: str, tab: str) -> threading.RLock:
        """그 탭 편집본을 읽고 고쳐 쓰는 잠금 — 편집본을 다시 세워도(객체가 바뀌어도) 같은 잠금이다.
        다시 들어가도 된다(설비 마스터 op 가 잠근 채 편집본 동기를 부른다)."""
        with self._tab_locks_guard:
            found = self._tab_locks.get((user, tab))
            if found is None:
                found = self._tab_locks[(user, tab)] = threading.RLock()
            return found

    def peek(self, key: tuple[str, str]) -> SpaceDraft | None:
        with self._lock:
            return self._by_key.get(key)

    def put(self, key: tuple[str, str], draft: SpaceDraft) -> None:
        with self._lock:
            self._by_key[key] = draft

    def drop(self, key: tuple[str, str]) -> SpaceDraft | None:
        with self._lock:
            return self._by_key.pop(key, None)

    def sheet_memo(self, key: tuple[str, str]) -> dict[str, Any]:
        """그 탭의 창 칸 판정 메모(없으면 빈 것을 세움) — 그 탭 잠금 안에서 읽고 쓴다."""
        with self._lock:
            return self._sheet_memos.setdefault(key, {})

    def peek_sheet(self, key: tuple[str, str]) -> dict[str, Any]:
        """그 탭의 창 칸 판정 메모 — 없으면 세우지 않고 빈 것(읽기만 하는 편집기 data 길이 탭마다
        메모를 남기지 않게)."""
        with self._lock:
            return self._sheet_memos.get(key, {})

    def forget_sheet(self, key: tuple[str, str]) -> None:
        with self._lock:
            self._sheet_memos.pop(key, None)

    def forget_sheets_except(self, keep: set[tuple[str, str]]) -> list[tuple[str, str]]:
        """`keep` 밖 탭의 창 칸 판정 메모를 걷는다(수명 훑기 — 편집본도 시계도 없는 탭 몫).
        걷은 탭."""
        with self._lock:
            gone = [key for key in self._sheet_memos if key not in keep]
            for key in gone:
                del self._sheet_memos[key]
            return gone

    def clear(self) -> None:
        with self._lock:
            self._by_key.clear()
            self._sheet_memos.clear()
        with self._tab_locks_guard:
            self._tab_locks.clear()


STORE: Final = SpaceDraftStore()


def who() -> tuple[str, str]:
    """요청 신원 칸의 (사람, 브라우저 탭). 통합인증 꺼짐 개발 길은 사람이 빈 글이다(편집 표 창구와
    같은 셈)."""
    from capa_simulation.auth import request_context

    held = request_context.current()
    user = held.identity.loginid if held is not None and held.identity is not None else ""
    tab = (held.tab if held is not None else None) or "-"
    return user, tab


def _key_of(user: str, tab: str) -> tuple[str, str]:
    """편집본 열쇠 — (사람, 탭). 설비 시나리오 쌍과 저장본 토큰은 열쇠가 아니라 편집본이 든
    출발점이다 — 남이 저장해 토큰이 옮아도 같은 편집본을 찾아 「다시 세움」 을 알리고, 이 탭이 쌍을
    바꿔도 FAB 대기분을 옮긴다(지금 세션 칸 하나와 같다)."""
    return (user, tab)


@dataclass(frozen=True)
class Basis:
    """편집본을 세우는 재료 — 요청 쌍의 설비 세션과 그 저장본(Space 화면 문맥 `SpaceContext` 도 같은
    두 칸을 든다)."""

    session: EquipmentSession
    snapshot: EquipmentSnapshot


# 저장 안 한 설비 편집을 든 탭이 다른 설비 시나리오 쌍으로 편집본을 열 때 — 지금
# `select_equipment_scenario` 의 거절 글(확인한 불러오기는 …/edits/discard 로 먼저 버린다).
UNSAVED_SWITCH_REFUSAL: Final = (
    "저장하지 않은 설비 편집이 있습니다 — 「변경을 버리고 불러오기」 를 체크한 뒤 불러오세요."
)


@dataclass(frozen=True)
class Opened:
    """편집본을 연 결과 — 남의 저장으로 버린 편집이 있었으면 `rebuilt` 이 참이고 `note` 가 그
    알림(지금 `discarded_notice` 와 같은 글 · 맨 글)이다. `blocked` 는 이 탭이 다른 쌍에 저장 안 한
    설비 편집을 쥔 채 이 쌍으로 연 경우다(편집본을 내주지 않는다 — 쓰는 창구는 409)."""

    draft: SpaceDraft | None
    rebuilt: bool = False
    # 이 요청이 남의 저장을 처음 알아채 편집을 버리고 다시 세웠다(`rebuilt` 은 다음 적용까지 이어
    # 실리는 알림이고, 이것은 그 첫 요청에서만 참이다). 「배치 저장」 은 이때 쓰지 않는다 — 지금
    # 앱은 그 누름을 저장소 충돌로 거절하고 다시 연 화면의 알림을 보인 뒤 다시 저장하게 한다.
    now: bool = False
    blocked: bool = False

    @property
    def note(self) -> str | None:
        return self.draft.rebuilt_note if self.draft is not None else None

    @property
    def short(self) -> str | None:
        return self.draft.rebuilt_short if self.draft is not None else None


def _fresh(context: Any, user: str, tab: str) -> SpaceDraft:
    """저장본에서 새 편집본 — `context` 는 `session` · `snapshot` 두 칸을 든 것(`SpaceContext` ·
    `Basis`)."""
    from capa_simulation.api.equipment_scenarios import requested_pair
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
        pair=requested_pair(),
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


def _reapply_of(held: SpaceDraft, token: str, *, spread: bool) -> _Reapply | None:
    """다시 얹기 재료 — 가정 역할로 찍힌 배치 편집이 있고 토큰의 일정 쪽이 그대로(남의 **공통**
    저장)일 때만(지금 `_reapply_material`). 쌍이 「함께 넣기」 를 따라 앞당겨졌으면(`spread`) 일정
    쪽이 달라도 얹는다 — 「함께 넣기」 는 그 시나리오의 배치 차이를 그대로 옮긴다. 그 밖이면
    None(지금처럼 버린다)."""
    from capa_simulation.components.equipment_data_workspace import layout_lock_origins

    if held.role != "overlay":
        return None
    if _token_schedule(held.token) != _token_schedule(token) and not spread:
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


def _book(held: SpaceDraft) -> SavedSchedule:
    """편집본이 나온 저장본의 일정 쪽 재료(설비 마스터 · 비가동 일정 · 호기 키)."""
    from capa_simulation.services.equipment_schedule_rebase import SavedSchedule

    return SavedSchedule(held.saved[1], held.saved[2], held.unit_keys)


def schedule_edits(held: SpaceDraft) -> int:
    """저장 안 한 일정 편집 수(고친 일정 칸 — 못 읽은 글이 든 칸도 — + 바뀐 비가동 줄, 내 새 호기의
    것은 빼고 + 「이 시나리오에 넣기」 로 넣은 호기 — 빈 일정으로 넣은 호기는 칸이 하나도 바뀌지
    않는다). (번호, 세대) 열쇠로 한 번만 센다."""
    from capa_simulation.services.equipment_schedule_rebase import schedule_edit_count

    key = (held.draft_id, held.generation)
    memo = held.schedule_memo
    if memo is not None and memo[0] == key:
        return memo[1]
    count = (
        schedule_edit_count(
            _book(held),
            held.frames[1],
            held.frames[2],
            held.pending_renames().units,
            unread=held.overlay,
        )
        if held.overlay or held.frames_changed()
        else 0
    ) + len(held.included)
    held.schedule_memo = (key, count)
    return count


def spreads_to(
    database: str,
    user: str,
    tab: str,
    pair: tuple[str, str | None],
    scenario: EquipmentScenarioSummary,
) -> bool:
    """그 탭이 `pair` 위에서 고치던 일정을 들었고, 그 뒤 그 시나리오(`scenario` — 지금 목록 줄)
    최신까지가 다른 시나리오의 「함께 넣기」(와 입력 비가동 저장)뿐인가 — `pair_move.advance` 가
    쌍을 앞당길 때. 일정 내용이 그대로면(입력 비가동만 — 낡은 것이 아님) 앞당길 것이 없다. 부르는
    쪽이 탭 잠금을 든다."""
    from capa_simulation.api.pair_move import spread_only

    held = peek(user, tab)
    if held is None or held.scenario_id != pair[0]:
        return False
    base = _token_schedule(held.token)
    return (
        base != scenario.latest_content_id
        and spread_only(database, base, pair[1])
        and spread_only(database, pair[1], scenario.latest_schedule_revision_id)
        and schedule_edits(held) > 0
    )


def schedule_behind(session: EquipmentSession) -> bool:
    """이 요청 탭이 고치던 일정이 아직 이 세션보다 앞 저장본 위에 있나 — 쌍은 앞당겨졌는데 편집본을
    다시 열지 않아 일정이 바뀐 것을 아직 듣지 못한 때다."""
    held = peek(*who())
    schedule = session.snapshot.schedule if session.snapshot is not None else None
    return (
        held is not None
        and schedule is not None
        and held.scenario_id == session.scenario_id
        and _token_schedule(held.token) != schedule.content_id
        and schedule_edits(held) > 0
    )


def schedule_untouched(scenario_id: str | None, token: str, session: EquipmentSession) -> bool:
    """그 설비 시나리오의 저장본 `token` 에서 이 세션의 저장본까지 남이 그 시나리오의 일정을 고치지
    않았나 — 공통 대장 · 입력 비가동만 바뀌었거나 다른 시나리오의 「함께 넣기」 만 들어왔을 때
    참이다. 앞 저장본을 보고 친 일정을 이 세션의 저장본 위에 얹어도 되는 조건이다(고치던 편집본 ·
    남의 저장을 처음 알아챈 누름이 함께 쓴다)."""
    from capa_simulation import settings
    from capa_simulation.api.pair_move import spread_only

    schedule = session.snapshot.schedule if session.snapshot is not None else None
    if schedule is None or session.scenario is None or scenario_id != session.scenario_id:
        return False
    base = _token_schedule(token)
    database = str(settings.EQUIPMENT_DUCKDB_PATH.resolve())
    if schedule.content_id != base:
        # 세션이 이미 옮겼다(앞당긴 쌍 · 새 공식 발행을 따라간 기본값).
        return spread_only(database, base, schedule.schedule_revision_id)
    return not session.stale or spread_only(
        database, base, session.scenario.latest_schedule_revision_id
    )


def _schedule_carries(held: SpaceDraft, session: EquipmentSession) -> bool:
    """고치던 일정을 이 세션의 저장본 위에 다시 얹어도 되나 — 같은 시나리오에 남이 일정을 저장했으면
    지금처럼 버린다(`schedule_untouched`)."""
    return schedule_untouched(held.scenario_id, held.token, session)


def _live_rename_count(held: SpaceDraft) -> int:
    """저장 안 한 이름 바꿈 수(지금 `_live_rename_count` — 설비명 · Main 설비 바꿈마다 한 건)."""
    from capa_simulation.services.space_layout_edit import live_renames

    pending = held.renames
    if not pending:
        return 0
    live = live_renames(pending, held.saved[1], held.frames[1])
    return len(live.units) + len(live.groups)


def _rebuild(context: Any, held: SpaceDraft, user: str, tab: str) -> SpaceDraft | None:
    """남의 저장으로 토큰이 바뀐 편집본을 새 저장본 위에 다시 세운다(지금 `ensure_equipment_drafts`
    의 토큰 바뀜 갈래). 가정 배치 편집은 남의 공통 저장이면 다시 얹고 찍힌 역할을 남긴다. 일정
    편집은 남이 이 시나리오의 일정을 고치지 않았으면 다시 얹는다(`_schedule_carries` — 지금 앱은
    버린다). FAB 대기분은 설비 리비전과 무관한 따로 쓰기라 남긴다. 잃거나 다시 얹은 편집이
    있었으면(설비 마스터 칸 · 못 읽은 칸 · Space 배치 · 층 값) 그 알림 글을 든다. 남길 것이 없으면
    None(편집본을 세우지 않음)."""
    from capa_simulation.components.equipment_data_workspace import (
        _replaced_by_words,
        discarded_notice,
        revision_token,
    )
    from capa_simulation.services.layout_overlay import reapply_layout_edits

    snapshot = context.snapshot
    token = revision_token(snapshot)
    lost = held.frames_changed() or held.floor_values_pending() or bool(held.overlay)
    if held.fab is None and not lost:
        return None
    overlay_dropped = _overlay_edit_count(held) if lost else 0
    spread = lost and _moved_on(held, context.session)
    whole = spread and _master_kept(held, snapshot)
    material = _reapply_of(held, token, spread=spread) if lost and not whole else None
    renames_dropped = _live_rename_count(held) if lost else 0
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
    laid = reapplied is not None and bool(reapplied.reapplied)
    fresh = _fresh(context, user, tab)
    fresh.fab = held.fab
    if reapplied is not None and laid:
        # 다시 얹은 편집은 저장 안 한 편집이다 — 찍힌 역할 · 편집기 묶음 모양 승인(다시 얹은 결과
        # 에서도 그 모양인 묶음만 새 이름으로)을 남긴다.
        fresh.frames = (fresh.frames[0], reapplied.equipment, fresh.frames[2])
        fresh.module_layouts = dict(reapplied.approved)
        fresh.role = "overlay"
        fresh.generation += 1
    if not lost:
        return fresh
    number = _replaced_by_words(held.token, snapshot)
    carried = _carry_schedule(held, fresh, context.session, whole=whole)
    rest = carried is not None and _rest_edits(held, layout_told=reapplied is not None)
    if carried is not None and (carried.kept or carried.dropped):
        cause = _carried_cause(number, held, snapshot, whole=whole)
        fresh.rebuilt_note = _carried_note(
            cause, carried, reapplied, rest=rest, whole=whole, renames=renames_dropped
        )
        fresh.rebuilt_short = _carried_short(
            cause, carried, dropped=rest and not whole, number=number
        )
    elif carried is not None and (whole or not rest and reapplied is None):
        # 고치던 일정이 새 저장본과 같아졌고 버린 것도 없다 — 알릴 것이 없다.
        return fresh
    else:
        fresh.rebuilt_note = plain_text(
            discarded_notice(
                number,
                overlay_dropped=overlay_dropped,
                reapplied=reapplied,
                renames_dropped=renames_dropped if material is not None else 0,
            )
        )
        fresh.rebuilt_short = _dropped_short(number)
    fresh.rebuilt_by = number
    return fresh


@dataclass(frozen=True)
class _Carried:
    """고치던 일정을 다시 얹은 결과 — 남은 편집 수(칸 · 비가동 줄 · 못 읽은 칸 · 넣은 호기), 남이
    지운 호기라 버린 수와 그 설비명, 내 비가동이 대신한 남의 같은 비가동 수."""

    kept: int
    dropped: int
    units: tuple[str, ...]
    replaced: int


def _master_kept(held: SpaceDraft, snapshot: EquipmentSnapshot) -> bool:
    """공통 대장이 그대로인 「함께 넣기」(새 비가동만)인가 — 설비 마스터 저장본이 바뀌지 않았으니
    일정 밖 편집도 버릴 까닭이 없다."""
    from capa_simulation.components.equipment_data_workspace import same_frame_content

    return held.base_common == snapshot.revision.revision_id and same_frame_content(
        held.saved[1], snapshot.equipment
    )


def _carry_schedule(
    held: SpaceDraft, fresh: SpaceDraft, session: EquipmentSession, *, whole: bool
) -> _Carried | None:
    """고치던 일정 편집을 새로 세운 편집본(`fresh` — 가정 배치를 이미 얹었을 수 있다) 위에 다시
    얹는다(「이 시나리오에 넣기」 기록도 — `_carry_included`). 얹을 수 없는 때(남이 이 시나리오의
    일정을 저장함)거나 일정 편집이 없으면 None. `whole` 이면(`_master_kept`) 일정 밖 편집도 그대로
    옮긴다."""
    from capa_simulation.services.equipment_contract import SCENARIO_SCHEDULE_COLUMNS
    from capa_simulation.services.equipment_schedule_rebase import rebase_schedule_edits
    from capa_simulation.services.space_layout_edit import natural_name_key

    if not _moved_on(held, session):
        return None
    done = rebase_schedule_edits(
        _book(held),
        held.frames[1],
        held.frames[2],
        _book(fresh),
        renames=held.pending_renames().units,
        unread=held.overlay,
        onto=fresh.frames[1],
        keep_common=whole,
    )
    gone = _carry_included(held, fresh, session)
    kept = done.applied + len(fresh.included)
    if whole:
        _move_rest(held, fresh)
        fresh.frames = (held.frames[0], done.equipment, done.downtime)
        fresh.generation += 1
        return _Carried(kept, 0, (), done.replaced)
    if kept:
        fresh.frames = (fresh.frames[0], done.equipment, done.downtime)
        fresh.overlay = dict(done.unread)
        fresh.undo_cleared = held.undo_cleared or bool(held.undo)
        # Space 「호기 정보」 창에서 고친 일정 칸은 다시 얹은 뒤에도 그 창의 칸으로 센다.
        fresh.sheet_cells = frozenset(
            (done.names[name], column)
            for name, column in held.sheet_cells
            if name in done.names and column in SCENARIO_SCHEDULE_COLUMNS
        )
        fresh.generation += 1
    units = tuple(sorted({*done.dropped_units, *gone}, key=natural_name_key))
    return _Carried(kept, done.dropped + len(gone), units, done.replaced)


def _carry_included(
    held: SpaceDraft, fresh: SpaceDraft, session: EquipmentSession
) -> tuple[str, ...]:
    """「이 시나리오에 넣기」 기록(넣은 호기 · 그때 끼운 공식 비가동)을 호기 키로 이어 새 편집본에
    옮기고, 남이 지운 호기의 편집본 설비명을 돌려준다. 그 사이 이 시나리오에 일정이 생긴 호기는
    이미 들었으니 넣을 목록에서 빠진다. 끼운 비가동 기록은 그 호기의 것도 남긴다 — 잃으면 저장이 그
    줄을 사람이 새로 적은 비가동으로 읽어 다른 시나리오에도 넣는다."""
    if not held.included and not held.copied:
        return ()
    waiting = session.snapshot.unscheduled_units if session.snapshot is not None else frozenset()
    keys = dict(held.unit_keys)
    names = {key: name for name, key in fresh.unit_keys}
    fresh.included = waiting & {
        names[keys[name]] for name in held.included if keys.get(name) in names
    }
    fresh.copied = frozenset(
        (names[keys[name]], kind, start)
        for name, kind, start in held.copied
        if keys.get(name) in names
    )
    mine = {saved: now for now, saved in held.pending_renames().units.items()}
    return tuple(mine.get(name, name) for name in held.included if keys.get(name) not in names)


def _move_rest(held: SpaceDraft, fresh: SpaceDraft) -> None:
    """세 표 밖 편집(층 값 대기분 · 이름 바꿈 · 찍힌 역할 · 못 읽은 칸 …)을 새 편집본으로 옮긴다 —
    설비 마스터 저장본이 그대로일 때만. 표의 되돌리기는 비운다(비가동 표가 바뀌어 옛 단계가 맞지
    않는다)."""
    fresh.canvases = dict(held.canvases)
    fresh.marks = dict(held.marks)
    fresh.labels = {key: dict(value) for key, value in held.labels.items()}
    fresh.stacks = dict(held.stacks)
    fresh.bases = dict(held.bases)
    fresh.renames = held.renames
    fresh.module_layouts = dict(held.module_layouts)
    fresh.role = held.role
    fresh.overlay = dict(held.overlay)
    fresh.sheet_cells = held.sheet_cells
    fresh.undo_cleared = held.undo_cleared or bool(held.undo)


def _rest_edits(held: SpaceDraft, *, layout_told: bool) -> bool:
    """일정 편집 밖의 편집이 있었나 — 기존 보유대수 · 공통 칸 · 새 호기 · 지운 호기 · 이름 바꿈
    · 층 값 · 공통 칸의 못 읽은 글. 가정 배치 일곱 칸을 다시 얹는 갈래(`layout_told`)면 그 수와 빠진
    호기를 따로 말하므로 세지 않는다."""
    from capa_simulation.components.equipment_data_workspace import same_frame_content
    from capa_simulation.services.equipment_contract import (
        SCENARIO_LAYOUT_COLUMNS,
        SCENARIO_SCHEDULE_COLUMNS,
    )
    from capa_simulation.services.equipment_grid import overlay_parts
    from capa_simulation.services.equipment_schedule_rebase import common_edits_left

    return (
        held.floor_values_pending()
        or not same_frame_content(held.saved[0], held.frames[0])
        or any(overlay_parts(key)[1] not in SCENARIO_SCHEDULE_COLUMNS for key in held.overlay)
        or common_edits_left(
            held.saved[1],
            held.frames[1],
            held.pending_renames().units,
            ignored=SCENARIO_LAYOUT_COLUMNS if layout_told else (),
        )
    )


def _dropped_short(number: str) -> str:
    """버린 것만 있는 알림의 짧은 글(지금 `EQ-05` 의 text)."""
    from capa_simulation.services.korean_particle import object_particle

    return REBUILT_SHORT.format(number=f"{number}{object_particle(number)}")


def _carried_cause(
    number: str, held: SpaceDraft, snapshot: EquipmentSnapshot, *, whole: bool
) -> str:
    """편집본을 새로 세운 까닭 — 「다른 사용자가 공통 대장 r18을 저장해」 또는(공통 대장이 그대로)
    「다른 시나리오의 「함께 넣기」 r6이 들어와」. 번호는 함께 넣은 리비전의 것이다(그 뒤에 입력
    비가동 리비전이 섰어도)."""
    from capa_simulation import settings
    from capa_simulation.api.pair_move import spread_no
    from capa_simulation.services.korean_particle import object_particle, with_subject_particle

    if whole and snapshot.schedule is not None:
        spread = spread_no(
            str(settings.EQUIPMENT_DUCKDB_PATH.resolve()),
            _token_schedule(held.token),
            snapshot.schedule,
        )
        return SPREAD_CAUSE.format(number=with_subject_particle(f"r{spread}"))
    return SAVED_CAUSE.format(number=f"{number}{object_particle(number)}")


def _carried_short(cause: str, carried: _Carried, *, dropped: bool, number: str) -> str:
    """다시 얹은 알림의 알림창 짧은 글 — 남은 수 · 버린 것이 있었나 · 지운 호기의 몫 · 내 값이
    대신한 같은 비가동."""
    if not carried.kept:
        return (
            _dropped_short(number)
            if dropped
            else GONE_SHORT.format(cause=cause, count=carried.dropped)
        )
    if carried.dropped:
        return CARRIED_GONE_SHORT.format(cause=cause, count=carried.kept, gone=carried.dropped)
    if carried.replaced and not dropped:
        return CARRIED_OVER_SHORT.format(cause=cause, count=carried.kept, over=carried.replaced)
    text = CARRIED_REST_SHORT if dropped else CARRIED_SHORT
    return text.format(cause=cause, count=carried.kept)


def _carried_note(
    cause: str,
    carried: _Carried,
    reapplied: ReappliedLayout | None,
    *,
    rest: bool,
    whole: bool,
    renames: int,
) -> str:
    """다시 얹은 알림의 전문(맨 글) — 무엇이 새 저장본 위에 남았고 무엇을 버렸나(`whole` 이면 일정
    밖 편집도 남았다)."""
    laid = []
    if reapplied is not None and reapplied.reapplied:
        laid.append(f"가정 배치 편집 {reapplied.reapplied:,}대(호기 위치)")
    if carried.kept:
        laid.append(f"일정 편집 {carried.kept:,}건")
    text = f"{cause} 최신 저장본으로 편집본을 새로 세웠습니다."
    if laid:
        topic = "은" if carried.kept else "는"
        text += f" 저장하지 않은 {' · '.join(laid)}{topic} 그 위에 다시 얹었습니다."
    if carried.replaced:
        text += (
            f" 그 사이 들어온 비가동 {carried.replaced:,}건은 호기 · 유형 · 시작일이 같아 내 값으로"
            " 남겼습니다."
        )
    gone = tuple(dict.fromkeys((*carried.units, *(reapplied.dropped if reapplied else ()))))
    if gone:
        names = ", ".join(gone[:3]) + (" 외" if len(gone) > 3 else "")
        lost = f"편집(일정 편집 {carried.dropped:,}건)은" if carried.dropped else "편집은"
        text += f" 그 사이 공통 대장에서 빠진 호기 {len(gone):,}대({names})의 {lost} 버렸습니다."
    if rest and whole:
        text += " 그 밖의 저장하지 않은 설비 편집도 그대로 남았습니다."
    elif rest:
        renamed = f" · 이름 바꿈 {renames:,}건" if renames else ""
        text += (
            f" 그 밖의 저장하지 않은 설비 편집(설비 마스터 공통 칸{renamed} · Space 배치 · 도면 "
            "요소)은 버렸습니다."
        )
    return text + (" 확인한 뒤 저장하세요." if laid else "")


def first_press_refusal(held: SpaceDraft | None, words: str) -> str:
    """남의 저장(`words`)을 처음 알아챈 저장 누름을 거절하는 글 — 고치던 일정을 다시 얹었으면 다시
    고치라 하지 않고 그 수를 말하고, 아니면 지금 저장소 충돌 글(`common_conflict_reopened`)이다."""
    from capa_simulation.components.equipment_data_workspace import common_conflict_reopened

    kept = schedule_edits(held) if held is not None else 0
    if kept:
        return CARRIED_REFUSAL.format(count=kept)
    return plain_text(common_conflict_reopened(words))


def same_base(held: SpaceDraft, pair: tuple[str, str | None] | None) -> bool:
    """이 요청이 편집본을 세운 쌍을 실었나. 쌍 없이(새 세션 기본값) 세운 편집본은 그때 기본값이던
    쌍을 실은 요청(기본값이 옮은 뒤 수명 문지기가 그 쌍으로 읽음 — `draft_life`)도 같은 쌍이다."""
    return held.pair == pair or (held.pair is None and pair == (held.scenario_id, held.schedule_id))


def _moved_on(held: SpaceDraft, session: EquipmentSession) -> bool:
    """고치던 일정을 들고 이 세션의 저장본으로 옮길 수 있나 — 쌍이 달라도 `pair_move.advance` 가
    앞당긴 것이지 사람이 다른 쌍을 고른 것이 아니다."""
    return schedule_edits(held) > 0 and _schedule_carries(held, session)


def open_draft(context: Any, *, create: bool) -> Opened:
    """이 요청 사람 · 탭의 편집본(`context` 는 `session` · `snapshot` 을 든 것 — `SpaceContext` ·
    `Basis`). 같은 쌍인데 저장본 토큰이 바뀌었으면(남이 저장) 새 저장본 위에 다시 세운다(`_rebuild`
    — 가정 배치 · 일정 편집은 얹을 수 있으면 다시 얹는다) — 버리거나 다시 얹은 편집이 있었으면
    `rebuilt`. 고치던 일정을 들고 앞당긴 쌍(`pair_move.advance`)도 같은 길이다. 이 탭이 쌍을
    바꿨으면 저장 안 한 설비 편집이 있을 때 `blocked`(편집본 없음), 없으면 새 쌍에서 다시 세우고 FAB
    대기분을 옮긴다. `create` 가 거짓이면 없는 편집본을 세우지 않는다."""
    from capa_simulation.api.equipment_scenarios import requested_pair
    from capa_simulation.components.equipment_data_workspace import revision_token

    user, tab = who()
    key = _key_of(user, tab)
    pair = requested_pair()
    now = False
    with STORE.tab_lock(user, tab):
        held = STORE.peek(key)
        if held is not None and held.token != revision_token(context.snapshot):
            if not same_base(held, pair) and not _moved_on(held, context.session):
                # 이 탭이 쌍을 바꿨다 — 저장 안 한 설비 편집이면 말없이 버리지 않는다(지금 앱은
                # 「변경을 버리고 불러오기」 체크 없이는 쌍을 옮기지 않는다).
                if held.unsaved():
                    return Opened(None, blocked=True)
                fresh = _fresh(context, user, tab)
                fresh.fab = held.fab
                fresh.generation = held.generation + 1
                STORE.put(key, fresh)
                held = fresh
            else:
                STORE.drop(key)
                held = _rebuild(context, held, user, tab)
                if held is not None:
                    STORE.put(key, held)
                    now = held.rebuilt_note is not None
        elif held is not None and held.pair != pair:
            # 같은 저장본을 다른 꼴의 쌍으로 불렀다(새 세션 기본값 ↔ 고른 쌍) — 출발점만 적는다.
            held.pair = pair
        if held is None and create:
            held = _fresh(context, user, tab)
            STORE.put(key, held)
        return Opened(held, held is not None and held.rebuilt_note is not None, now)


def peek(user: str, tab: str) -> SpaceDraft | None:
    """그 탭 편집본을 다시 세우지 않고 본다(미저장 셈 · 버리기)."""
    return STORE.peek(_key_of(user, tab))


def reset(user: str, tab: str, *, keep_fab: bool) -> bool:
    """그 탭 설비 편집본을 버린다 — `keep_fab` 이면 FAB 대기분만 남긴다(지금
    `reset_equipment_drafts(keep_fab=True)` — 설비 마스터 「모두 버리기」 · 확인한 불러오기). 버린
    것이 있었으면 참."""
    key = _key_of(user, tab)
    with STORE.tab_lock(user, tab):
        STORE.forget_sheet(key)
        held = STORE.peek(key)
        if held is None:
            return False
        if keep_fab and held.fab is not None:
            STORE.put(key, _cleared(held, fab=held.fab))
        else:
            STORE.drop(key)
        return True


def _cleared(held: SpaceDraft, *, fab: FabPending | None) -> SpaceDraft:
    """같은 저장본 · 같은 쌍에서 편집을 모두 걷은 편집본(FAB 대기분은 `fab`) — 세대는 한 칸 올린다
    (열린 편집기의 옛 적용을 받지 않게)."""
    return replace(
        held,
        draft_id=uuid.uuid4().hex,
        frames=(held.saved[0].copy(), held.saved[1].copy(), held.saved[2].copy()),
        canvases={},
        marks={},
        labels={},
        stacks={},
        bases={},
        renames=None,
        module_layouts={},
        role=None,
        fab=fab,
        generation=held.generation + 1,
        touched_at=time.time(),
        rebuilt_note=None,
        rebuilt_short=None,
        rebuilt_by=None,
        overlay={},
        undo=(),
        undo_cleared=False,
        master_count=None,
        sheet_cells=frozenset(),
        included=frozenset(),
        copied=frozenset(),
    )


def has_layout_edits(draft: SpaceDraft) -> bool:
    """편집본에 배치 편집(있던 호기 배치 칸 · 새 호기 자리)이 있는가(지금
    `buffer_has_layout_edits`). 편집본 전체를 저장본에 대 보므로(합성 3천 대에 0.13~0.17 s — 샘플
    관측) (번호, 세대) 열쇠로 한 번만 잰다 — 세 표 · 이름 바꿈이 바뀌는 쓰기는 세대를 올린다."""
    from capa_simulation.components.equipment_data_workspace import layout_edits

    key = (draft.draft_id, draft.generation)
    memo = draft.layout_memo
    if memo is not None and memo[0] == key:
        return memo[1]
    found = bool(layout_edits(draft.frames[1], draft.saved[1], draft.pending_renames().units))
    draft.layout_memo = (key, found)
    return found


def layout_memo_mark(draft: SpaceDraft) -> tuple[str, int]:
    """편집을 얹기 **전** 판정 메모 열쇠 — 배치에 닿지 않는 편집 뒤 `carry_layout_memo` 에 넘긴다
    (지금 `layout_memo_mark`)."""
    return (draft.draft_id, draft.generation)


def carry_layout_memo(draft: SpaceDraft, before: tuple[str, int]) -> None:
    """배치 칸 · 설비명 · Main 설비 · 행을 건드리지 않은 편집(칸 고침 · 날짜 밀기 — 표 op)은 배치
    편집 판정을 바꾸지 않는다 — 얹기 전 열쇠(`before`)의 판정을 지금 세대로 옮긴다(지금
    `carry_layout_memo`). 얹기 전 메모가 없으면 그대로 둔다(다음에 잰다)."""
    memo = draft.layout_memo
    if memo is not None and memo[0] == before:
        draft.layout_memo = ((draft.draft_id, draft.generation), memo[1])


def live_role(draft: SpaceDraft | None) -> str | None:
    """찍힌 역할 — 편집본에 배치 편집이나 층 값 대기분이 아직 있을 때만(지금 `live_layout_role`).
    모두 사라졌으면(되돌린 편집 · 저장본과 같아진 편집) 찍힌 역할을 지우고 None 이다 — 남은 찍힘이
    역할이 바뀐 뒤의 새 편집을 잠그지 않게. 설비 마스터 표 · Space 가 편집 권한(`space_edit_mode`)을
    정하기 전에 부른다. 찍힘은 내용이 아니라 세대를 올리지 않는다."""
    if draft is None or draft.role is None:
        return None
    if draft.floor_values_pending() or has_layout_edits(draft):
        return draft.role
    draft.role = None
    return None


def peek_role(draft: SpaceDraft | None) -> str | None:
    """`live_role` 의 읽기 전용 판 — 찍힘을 걷지 않고 판정 메모도 쓰지 않는다(그 탭 잠금을 잡지 못한
    판정 — 같은 탭 쓰기가 그 편집본을 고치는 중). 배치 편집이 사라져 걷을 찍힘이면 None(걷은 것으로
    읽는다 — 잠금을 잡았을 때와 같은 판정). 메모가 이 세대 것이면 그것을 쓰고, 아니면 다시 잰다."""
    from capa_simulation.components.equipment_data_workspace import layout_edits

    if draft is None or draft.role is None:
        return None
    if draft.floor_values_pending():
        return draft.role
    memo = draft.layout_memo
    if memo is not None and memo[0] == (draft.draft_id, draft.generation):
        found = memo[1]
    else:
        found = bool(layout_edits(draft.frames[1], draft.saved[1], draft.pending_renames().units))
    return draft.role if found else None


def _forget_grid_undo(held: SpaceDraft) -> None:
    """표 밖(Space 적용 · 배치 변경만 버리기)이 세 표를 바꿨다 — 설비 마스터 표의 되돌리기는 조작 뒤
    자리의 역 patch 라 그 위에서 맞지 않으므로 비우고, 비울 것이 있었으면 표가 다음에 열 때 알리게
    적는다(지금 `_forget_grid_undo`)."""
    if held.undo:
        held.undo = ()
        held.undo_cleared = True


def discard(context: SpaceContext, scope: str) -> SpaceDraft | None:
    """버리기 — `all`(모두 버리기 · 편집본 · 대기분 · FAB · 설비 마스터 표 편집까지) · `fab`(FAB
    배치만) · `layout`(배치 변경만 — 배치 일곱 칸 · 층 대기분 · 찍힌 역할, 설비 마스터의 다른 편집과
    이름 바꿈은 남음)."""
    from capa_simulation.components.equipment_data_workspace import layout_edits

    user, tab = who()
    key = _key_of(user, tab)
    with STORE.tab_lock(user, tab):
        if scope == "all":
            STORE.drop(key)
            return None
        opened = open_draft(context, create=False)
        held = opened.draft
        if held is None:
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
                _forget_grid_undo(held)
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
    sheet_check: Any = None,
) -> str:
    """검증을 지난 층 적용을 편집본에 얹고 지금 화면의 적용 글을 돌려준다
    (`app_pages/space_status.py` 의 적용 뒤 반영 — `replace_equipment_buffer` · 모듈 모양 · 이름
    바꿈 · 「호기 정보」 창 칸 · 층 캔버스 · 요소 · Main 설비명 위치 · 겹친 순서 · 역할 찍기).
    `sheet_check` 는 창에서 고친 칸의 판정(`space_sheet_edit.check_sheet_cells` — 막힌 칸 없음),
    없으면 None."""
    from capa_simulation.components.equipment_data_workspace import same_frame_content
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
    role = str(context.session.layout_role)
    base = (
        made.stored_canvas,
        floor_layout_fingerprint(made.stored_marks, made.stored_labels, made.stored_stack_keys),
    )
    with STORE.tab_lock(draft.user, draft.tab):
        if not (
            same_frame_content(draft.frames[1], master)
            and same_frame_content(draft.frames[2], downtime)
        ):
            # 지금 `replace_equipment_buffer` → `_forget_grid_undo` — 내용이 바뀐 적용만.
            _forget_grid_undo(draft)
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
        # 창에서 고쳐 적용한 칸(따라간 묶음 형제 포함) — 저장 상자가 「호기 정보 칸 n건」 으로 센다.
        # 앞서 둔 칸도 이번 이름 바꿈을 따라간다.
        if sheet_check is not None or applied.unit_renames:
            draft.stage_sheet_cells(
                sheet_check.written if sheet_check is not None else (),
                renames=applied.unit_renames,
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
            # 그 요청 세션의 역할을 찍는다(지금 `stamp_layout_role(edit_mode.layout)` — 잠긴 회차는
            # 적용이 오지 않는다). 편집본을 세울 때의 역할은 그 사이 남의 발행으로 낡을 수 있다.
            draft.role = role if role in ("official", "overlay") else None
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
        if role == "overlay" and moved_layout
        else ""
    )
    # 창 칸만 고친 적용은 배치가 아니다 — 「배치를 …」 이라 하지 않는다.
    cells_only = sheet_check is not None and not moved_layout and not applied.renames
    sheet_note = sheet_applied_note(sheet_check, lead=cells_only)
    return (
        (
            f"{building} {floor} {sheet_note}"
            if cells_only
            else f"{building} {floor} 배치를 편집본에 적용했습니다."
        )
        + " 저장해야 다른 사람 화면에 반영됩니다."
        + overlay_note
        + renamed
        + ("" if cells_only else sheet_note)
        + sent_note
    )


def sheet_applied_note(check: Any, *, lead: bool) -> str:
    """적용 알림의 창 칸 몫 — 「「호기 정보」 칸 n개 …」 + 같이 바뀐 묶음 형제 줄 수(지금 화면
    `_sheet_applied_note` 와 같은 글 — 화면 파일은 import 하면 화면을 그려 옮겨 적는다). `lead` 면
    문장 머리다."""
    if check is None:
        return ""
    asked = sum(1 for verdict in check.verdicts if not verdict.blocked)
    siblings = len({unit for unit, _, _ in check.followers})
    together = f" 묶음 형제 {siblings}줄도 함께 바뀝니다." if siblings else ""
    if lead:
        return f"「호기 정보」 칸 {asked}개를 편집본에 적용했습니다.{together}"
    return f" 「호기 정보」 칸 {asked}개도 넣었습니다.{together}"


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
    with STORE.tab_lock(draft.user, draft.tab):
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
# 「적용」 은 저장 줄의 바로 앞 단추다(지금 화면은 편집기 도구 줄 — 글이 「편집기에서」).
IDLE_SAVE_HELP: Final = "적용한 배치 변경이 없습니다 — 먼저 「적용」 을 누르면 저장할 수 있습니다."
IDLE_DISCARD_HELP: Final = "버릴 배치 변경이 없습니다."
# 저장 줄 「버리기 ▾」 의 「편집 취소」 — 편집기에서 적용하지 않은 변경을 버린다
# (편집기 「처음 상태로」 와 같은 일 · 같은 풍선 — 되돌릴 수 없는 결과라 평소 풍선이
# 말한다, UI-NTF-09).
CANCEL_HELP: Final = "적용 안 한 변경을 모두 버립니다 — 되돌리기로 돌아오지 않습니다."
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


_MARKDOWN_ESCAPE: Final = re.compile(r"\\([!-/:-@\[-`{-~])")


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


def read_table(frame: pd.DataFrame, *, action: str | None = None) -> dict[str, Any]:
    """읽기 표 덩이(칸 이름 · 꼴 · 행 값) — 화면이 표 도구 막대(칸 보이기 · 숨기기 · CSV · 찾기 ·
    전체 화면)와 함께 그린다(지금 `st.dataframe` 막대). 지금 화면이 그 표에 넘기는 프레임을
    `table_csv.offer` 로 건네 내려받기가 서버 CSV(지금 내려받기와 같은 바이트)를 낸다 — `action` 은
    지금 `toolbar_scope` 가 막대 내려받기를 감추는 등급 동작(없으면 모든 등급). 꼴: 참거짓 칸 체크,
    수 칸 `figure`(오른쪽 맞춤 · 칸 설정 없는 수 글), 그 밖 글."""
    from pandas.api.types import is_bool_dtype, is_numeric_dtype

    from capa_simulation.api.table_csv import offer

    def kind(series: pd.Series) -> str:
        if is_bool_dtype(series):
            return "checkbox"
        return "figure" if is_numeric_dtype(series) else "text"

    block = {
        "columns": [
            {"name": str(column), "kind": kind(frame[column]), "help": None}
            for column in frame.columns
        ],
        "rows": [[plain(value) for value in row] for row in frame.itertuples(index=False)],
    }
    return offer(block, frame, action=action)


def unsaved_state(user: str, tab: str, session: Any = None) -> tuple[int, bool]:
    """그 탭의 (저장 안 한 설비 편집 수, FAB 배치 대기) — 미저장 배지 · 머리 변경 칩 · 확인한
    불러오기 판정 · 팝업이 같은 셈을 쓴다(지금 `has_unsaved_equipment_edits` ·
    `pending_fab_layout`). 편집본을 다시 세우지 않고 본다. `session` 을 주면 남의 저장으로 다음
    요청에 다시 세울 편집본은 다시 얹을 가정 배치 · 일정 편집만 남는다고 센다(그 밖은 버려질
    편집이라 미저장으로 세지 않는다)."""
    from capa_simulation.api.equipment_scenarios import requested_pair
    from capa_simulation.components.equipment_data_workspace import revision_token

    with STORE.tab_lock(user, tab):
        held = STORE.peek(_key_of(user, tab))
        if held is None:
            return 0, False
        fab = held.fab is not None
        snapshot = getattr(session, "snapshot", None) if session is not None else None
        if snapshot is not None and same_base(held, requested_pair()):
            token = revision_token(snapshot)
            if held.token != token:
                spread = _moved_on(held, session)
                laid = 1 if _reapply_of(held, token, spread=spread) is not None else 0
                return laid + (schedule_edits(held) if spread else 0), fab
        return held.unsaved_count(), fab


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

    from capa_simulation.components.equipment_data_workspace import (
        NAME_CHANGES_CAPTION,
        NAME_CHANGES_MARK,
    )
    from capa_simulation.components.equipment_save_fields import (
        SAVED_BY_LABEL,
        SAVED_BY_PLACEHOLDER,
    )
    from capa_simulation.components.saved_note import NOTE_LABEL, note_placeholder
    from capa_simulation.services.equipment_bulk_delete import BASELINE_TARGET, DOWNTIME_TARGET
    from capa_simulation.services.space_layout_edit import (
        downtime_with_renames,
        layout_changes,
        live_renames,
        name_changes,
        other_change_count,
        table_changed,
    )
    from capa_simulation.services.space_sheet_edit import changed_cell_count

    idle = {
        "pending": False,
        "idle": {
            "mark": IDLE_MARK,
            "detailsHelp": IDLE_DETAILS_HELP,
            "saveHelp": IDLE_SAVE_HELP,
            "discardHelp": IDLE_DISCARD_HELP,
        },
        "cancelHelp": CANCEL_HELP,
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
    # 「호기 정보」 창에서 고쳐 적용한 칸 가운데 지금도 저장본과 다른 칸(지금 화면 — 2026-11-12 시안
    # 보드 답 5-5) — 칸만 고쳐도 상자가 서고 「배치 저장」 이 켜진다. 그 칸은 「설비 마스터 다른
    # 편집」 셈에서 뺀다(두 번 세지 않는다).
    sheet_cells = draft.sheet_cells if changed else frozenset()
    sheet_count = (
        changed_cell_count(
            sheet_cells,
            draft.frames[1],
            saved[1],
            live_renames(renames, saved[1], draft.frames[1]).units,
        )
        if sheet_cells
        else 0
    )
    others = (
        other_change_count(saved[1], draft.frames[1], renames, skip=sheet_cells) if changed else 0
    )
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
    # 쉬는 상자 판정은 배치 쪽(배치 · 이름 바꿈 · 층 값 · 호기 정보 칸 · FAB 대기분)만 본다 — 설비
    # 마스터의 다른 편집 · 곁표 편집만 남았으면 지금 화면처럼 「저장할 배치 변경 없음」 이다(지금
    # `_render_unsaved_layout_panel` — 그 둘은 상자를 그릴 때 머리 줄 조각으로만 센다).
    if fab_only_layout and not sheet_count and draft.fab is None:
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
    if sheet_count:
        parts.append(f"호기 정보 칸 {sheet_count}건")
    if draft.fab is not None:
        parts.append("S.PKG FAB 전체 배치")
    if others:
        parts.append(f"설비 마스터 다른 편집 {others}건")
    if side_tables:
        parts.append(f"{'·'.join(side_tables)} 표 편집")
    included = len(draft.included)
    if included:
        parts.append(INCLUDED_PART.format(count=included))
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
        + (f" {INCLUDED_PART.format(count=included)}도 함께 저장됩니다." if included else "")
        + (
            " FAB 전체 배치는 설비 리비전을 만들지 않고 따로 저장합니다."
            if draft.fab is not None
            else ""
        )
    )
    layout_locked = not editable and bool(not changes.empty or draft.floor_values_pending())
    # 메모는 설비 리비전에만 남는다 — 설비 쪽 차이가 하나도 없는(FAB 만 바뀐) 저장이면 칸을 두지
    # 않는다.
    fab_only = (
        fab_only_layout and not others and not side_tables and not sheet_count and not included
    )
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
            and not included
            # 「호기 정보」 칸도 불러오기가 함께 버릴 설비 마스터 편집이다(지금 화면 조건
            # `not sheet_count` — 「다른 편집」 셈에서 뺀 칸이라 따로 본다).
            and not sheet_count
            # 설비 마스터 표의 못 읽은 칸도 함께 버려질 편집이다(지금 한 버퍼 — 세 표 편집은 위
            # 「다른 편집」 · 「표 편집」 이 센다).
            and not draft.overlay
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
        # 「변경 내용」 팝오버 안 두 표 — 지금 st.dataframe(막대 — 팝오버 안이라 전체 화면은 끈다,
        # 내려받기는 등급을 가리지 않음).
        "changes": read_table(changes) if not changes.empty else None,
        "changesLabel": f"바뀐 호기 {len(changes)}건" if not changes.empty else None,
        "names": read_table(names) if not names.empty else None,
        "namesLabel": f"이름 바꿈 {len(names)}건" if not names.empty else None,
        # 이름 바꿈 표 아래 한 마디 + 풍선(지금 `render_name_changes` — 같은 상수, 아이콘은 칸이).
        "namesNote": (
            {
                "icon": "badge",
                "text": NAME_CHANGES_MARK.split(": ", 1)[-1],
                "help": NAME_CHANGES_CAPTION,
            }
            if not names.empty
            else None
        ),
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


def _layout_role_of(draft: SpaceDraft, basis: Any = None) -> str | None:
    """저장 요청의 대조 역할(`_layout_role_of` 와 같다) — 살아 있는 찍힌 역할(`live_role` — 지금
    앱은 회차마다 `live_layout_role` 이 사라진 찍힘을 걷은 뒤 저장한다), 없으면 배치 편집 · 층 값이
    있을 때 그 요청 세션의 역할(`basis` — 없으면 편집본을 세울 때의 역할), 배치를 건드리지
    않았으면 None."""
    stamped = live_role(draft)
    if stamped is not None:
        return stamped
    if draft.floor_values_pending() or has_layout_edits(draft):
        official = basis.official_scenario if basis is not None else draft.official_scenario
        return "official" if official else "overlay"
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
    # 설비 쪽이 무엇이든 썼다(리비전 · 층 현행값 · 공식 발행) — 편집본을 버렸다.
    wrote: bool = False


# 지금 `save_equipment_buffer` 의 못 읽은 칸 거절 — 칸 초안은 편집본 밖이라 이 저장 길(Space 배치
# 저장 · 사이드바 팝업)이 모른 채 저장하면 저장 성공이 초안을 지워 친 글이 말없이 사라진다.
UNREAD_CELLS_REFUSAL: Final = (
    "설비 마스터 표에 못 읽은 값 {count:,}칸이 남아 있어 저장하지 않았습니다 — 가용설비 현황 설비 "
    "마스터에서 고치거나 되돌리세요."
)


def unread_cells(draft: SpaceDraft) -> int:
    """편집본의 살아 있는 행에 남은 설비 마스터 표 칸 초안 수(지금 `unsaved_grid_drafts` — 없는 행의
    초안은 세지 않는다)."""
    from capa_simulation.services.equipment_grid import grid_index, prune_overlay

    if not draft.overlay:
        return 0
    index = grid_index(draft.frames[1], draft.saved[1], draft.pending_renames().units)
    return len(prune_overlay(draft.overlay, index))


def save(
    database: str,
    draft: SpaceDraft,
    note: str,
    saved_by: str | None,
    *,
    basis: Any = None,
) -> Saved:
    """세 저장 창구(설비 마스터 「리비전 저장」 · Space 「배치 저장」 · 사이드바 팝업)의 저장 — 지금
    `save_equipment_buffer`(FAB 먼저 · 설비 · 층 값 한 트랜잭션)와 같은 벽 · 차례 · 글. 저장하지
    않으면 `SaveRefused`(글), 등급 거절은 그대로 올린다. `basis` 는 그 요청 쌍의 저장 기준
    (`EquipmentSession.save_basis()`) — 낡은 세션이면 낡기 전 편집을 같은 글로 막는다. 가정 배치처럼
    그 시나리오에 새 일정 리비전을 쓰면 쌍을 든 탭이 옮길 쌍을 함께 돌려준다 — 옮기지 않으면 그 탭의
    쌍이 제 저장으로 낡아 배치 편집이 잠긴다. 저장했으면 편집본을 버린다(남긴 FAB 대기분만 든
    편집본은 남긴다 — `_cleared`)."""
    from capa_simulation.auth import grades

    grades.require_all(
        ["equipment.downtime", *(["equipment.save"] if draft.fab is not None else [])]
    )
    with STORE.tab_lock(draft.user, draft.tab):
        return _save_locked(database, draft, note, saved_by, basis)


def stale_lines(
    master: pd.DataFrame,
    saved_master: pd.DataFrame,
    renames: Mapping[str, str],
    included: frozenset[str],
    *,
    in_tab: bool,
) -> list[str]:
    """낡은 세션의 저장을 막을 까닭 줄 — 지금 `stale_save_reasons`(지운 호기 · 고친 일정 칸)에 「이
    시나리오에 넣기」 로 넣은 호기를 더한다. 빈 일정으로 넣은 호기는 고친 칸이 없어 앞 줄이 잡지
    못한다. 설비 마스터의 고칠 것 줄(`in_tab` — 맨 이름) · 사이드바 팝업 · 저장 셋이 이 한 판정을
    쓴다."""
    from capa_simulation.components.equipment_data_workspace import (
        stale_names_words,
        stale_save_reasons,
    )
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.services.space_layout_edit import natural_name_key

    lines = stale_save_reasons(master, saved_master, renames, in_tab=in_tab)
    if included:
        now = {saved: name for name, saved in renames.items()}
        names = sorted((now.get(name, name) for name in included), key=natural_name_key)
        names = names if in_tab else [literal_markdown(name) for name in names]
        line = STALE_INCLUDED_LINE.format(
            count=len(names),
            names=stale_names_words(names),
            place="아래 목록에서"
            if in_tab
            else "가용설비 현황 › 설비 마스터 「저장 전 변경」 에서",
        )
        lines.append(line if in_tab else line + ".")
    return lines


def know_release(release_no: int) -> None:
    """이 요청 탭이 그 공식 번호를 안다(스스로 지정함) — 그 뒤 저장을 「그 사이 공식이 바뀌어」 로
    거절하지 않는다."""
    user, tab = who()
    with STORE.tab_lock(user, tab):
        held = peek(user, tab)
        if held is not None:
            held.release_no = release_no


def _official_moved(draft: SpaceDraft, basis: Any, current: int) -> str:
    """고치는 사이 공식이 바뀐 저장의 거절 글 — 지금 번호를 적어 두어 다음 누름은 쓴다(지금 앱도 앞
    회차의 번호로 누른 저장만 거절한다)."""
    from capa_simulation.services.korean_particle import direction_particle, with_subject_particle

    draft.release_no = current
    particle = direction_particle(f"v{current}")
    if basis is not None and basis.official_scenario and not draft.official_scenario:
        name = with_subject_particle(f"「{draft.scenario_name}」")
        return OFFICIAL_SINCE.format(name=name, no=current, particle=particle)
    return OFFICIAL_MOVED.format(no=current, particle=particle)


def _save_locked(
    database: str, draft: SpaceDraft, note: str, saved_by: str | None, basis: Any
) -> Saved:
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
    from capa_simulation.persistence.equipment_repository import (
        EquipmentReleaseMoved,
        EquipmentSaveRequest,
    )
    from capa_simulation.services.space_layout_edit import (
        module_layout_message,
        module_layout_violations,
    )

    unread = unread_cells(draft)
    if unread:
        raise SaveRefused(UNREAD_CELLS_REFUSAL.format(count=unread))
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
    stale = (
        stale_lines(draft.frames[1], draft.saved[1], renames.units, draft.included, in_tab=False)
        if basis is not None and basis.stale
        else []
    )
    try:
        if violations:
            raise ValueError(module_layout_message(violations))
        if stale:
            # 낡은 세션의 낡기 전 편집(지운 호기 · 고친 일정 칸 · 넣은 호기) — 저장소가 공통 칸까지
            # 거부하므로 설비 쪽을 쓰기 전에 같은 글로 멈춘다(지금 `_save_equipment_frames` 의
            # `stale_save_refusal`).
            raise ValueError(plain_text(" ".join(stale)))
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
            expected_layout_role=_layout_role_of(draft, basis),
            include_units=draft.included,
            include_downtime=draft.copied,
        )
        result = get_equipment_repository(database).save_equipment(request)
    except grades.REFUSALS:
        raise
    except BOOTSTRAP_ERRORS as error:
        reason = (
            _official_moved(draft, basis, error.current)
            if isinstance(error, EquipmentReleaseMoved)
            else bootstrap_error_message(error)
        )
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
            included = (
                INCLUDED_SENTENCE.format(count=result.included_units)
                if result.included_units
                else ""
            )
            message = (
                save_result_message(result, scenario_name=draft.scenario_name)
                + included
                + layouts
                + fab
            )
        clear_equipment_snapshot_cache()
        if result.floor_values_written:
            clear_floor_layout_cache()
        # 저장한 편집본은 버린다 — 다음 요청이 새 저장본에서 다시 세운다(FAB 대기분은 남긴 것만).
        # 남긴 FAB 대기분은 배치 · 층 값 없는 편집본에 든다 — 방금 저장한 배치 편집과 옛 저장본을
        # 그대로 들면 다음 요청이 제 저장을 남의 저장으로 알아 「다른 사용자가 …
        # 버렸습니다」(EQ-05)를 낸다. 토큰은 옛것이라 다음 요청이 새 저장본으로 말없이 다시 세우고
        # FAB 대기분만 옮긴다.
        kept_fab = draft.fab
        key = _key_of(draft.user, draft.tab)
        if STORE.peek(key) is draft:
            STORE.drop(key)
            if kept_fab is not None:
                STORE.put(key, _cleared(draft, fab=kept_fab))
    if fab_error is None:
        return Saved(message, follow, wrote=wrote)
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
    "FAB_SAVED_MESSAGE",
    "NOTHING_SAVED_MESSAGE",
    "REBUILT_MESSAGE",
    "STORE",
    "UNREAD_CELLS_REFUSAL",
    "UNSAVED_SWITCH_REFUSAL",
    "Basis",
    "FabPending",
    "Opened",
    "SaveRefused",
    "Saved",
    "SpaceDraft",
    "discard",
    "carry_layout_memo",
    "has_layout_edits",
    "layout_memo_mark",
    "live_role",
    "open_draft",
    "peek",
    "reset",
    "save",
    "save_fab_only",
    "summary",
    "unread_cells",
    "unsaved_state",
    "who",
]
