# Purpose: 가용설비 현황 탭 ① 「설비 마스터」 본문(표·오른쪽 칸·저장 구획)을 그리고 출납을 받는다.

"""가용설비 현황 탭 ① 「설비 마스터」(개편 명세 2-3·4장 — 옛 RawData 폼을 대신한다).

- **열려 있을 때만 그린다**(D11 — AGENTS 9장 「숨은 탭에서도 입력 위젯은 그린다」 의 예외). 표
  편집은
  세션 칸(편집본·출납 기억)에 살아 숨은 회차에 그릴 까닭이 없다. 숨은 회차에 버려지는 위젯 값은 작은
  편집표 둘의 적용 전 편집(화면 탭 줄 떠나기 확인이 잡는다)·변경 메모(입력 초안)뿐이고, 저장자는
  `persist_state` 로 지킨다. 페이지는 이 모듈을 탭이 열린 회차에만 불러온다
  —
  표 컴포넌트 모듈이 읽힐 때 등록한다.
- **자리**: 맨 위 줄(표 고르기 · 설비 시나리오 알약 · 저장 전 변경 수) → 알림 칸(늘 서 있는 칸 —
  CCv2 마운트 앞에 생겼다 사라지는 요소를 모두 그 안에 둔다, 명세 2-3) → 테두리 하나의 편집기 영역
  (`equipment_master_grid.FRAME_KEY`) 안 두 칸(key 가로 칸 — `SPLIT_KEY`). 왼쪽은 표 구획(불러오기
  · 그 줄 끝의 메뉴 「엑셀·CSV」 · 표) 또는 작은 편집표, 오른쪽은 칸막이(끌어 폭 바꾸기 · 칸 머리의
  접기 단추 — 브라우저 몫) → 「호기 상세 · 새 호기 · 저장 전 변경 · 저장 이력」 고르기 → 본문
  칸(`SIDE_BODY_KEY` — 그 칸, 창 높이 상한 안에서 스크롤). 오른쪽 칸은 붙어 있다(sticky). 받기
  콜백이 오른쪽 칸을 열면(`_switch_side`) 접힌 칸을 편다.
- **새 호기**(개편 단계 C): 오른쪽 「새 호기」 칸 — 초안(세션 `NEW_UNIT_DRAFT_KEY`, 브라우저가
  확정해 둔 초안을 칸을 떠날 때 · 쉼 뒤 · 「호기 추가」 직전에 상태 값 `draft` 로 보낸다)을
  `equipment_grid.new_unit_check` 로 보고 체크 상자 셋(에러 없이 추가 · 가용대수 · 도면)과 칸
  오류를 싣는다. 「호기 추가」 는 출납 op `add` 라 받은
  초안을 다시 보고 편집본 끝·불러온 목록 맨 위에 넣은 뒤 그 호기를 「호기 상세」 로 연다. 오른쪽 칸
  고르기 말고도 첫 화면 「+ 새 호기」·상세 「이 호기로 새 호기 만들기」·「비슷한 호기에서 값
  가져오기」 가 이 칸을 연다.
  오른쪽 칸 고르기는 받기 콜백이 바로 적지 않고 다음 고르기 앞에서 적는다(`side_panel.switch_side` —
  그 고르기 뒤에 그린 마운트의 콜백도 같은 길).
- **출납**: 표·오른쪽 칸이 보낸 상태 값 `outbox` 를 받기 콜백(본문보다 먼저 돈다)이 두 마운트를 함께
  읽어 반영한다(`equipment_grid.pending_ops`·`apply_ops` → `apply_master_grid_result`). 반영한
  마지막
  seq 는 마운트마다 `ack` 로 돌려준다. 그린 회차의 조건(`GridContext` — `base`·잠금)을 콜백 인자로
  묶는다. 배치 칸을 바꾼 출납은 그때의 역할을 찍는다(`stamp_layout_role` — 탭 제출과 같다).
- **저장**: 「저장 전 변경」 아래 저장 구획 하나 — 변경 메모 · 저장자 · 「한 단계 되돌리기」·
  「모두 버리기」(확인 팝오버)·「리비전 저장」. 체크 · 확인 칸은 없다 — 함께 넣기 · 공식 발행 ·
  지우기는 늘 하고 일어난 일은 결과 알림이 적는다(`equipment_save_fields` 모듈 설명). 「리비전
  저장」 은
  잠그지
  않는다(출납은 묶어 보내므로 마지막 회차의 판정은 브라우저보다 늦다) — 콜백이 출납을 먼저 반영한
  뒤
  오류·고친 것 없음을 판정해 단추 아래에 알린다. 두 번 누름 거르기의 잣대는 편집본 세대가 아니라
  `base`(저장본 쌍 토큰 + 씨뿌린 세대 — `buffer_base`)다.
"""

from __future__ import annotations

import functools
import threading
from collections import Counter
from collections.abc import Callable, Hashable, Mapping, Sequence
from dataclasses import astuple, dataclass, replace
from datetime import date
from functools import partial
from pathlib import Path
from typing import Any, Final, TypeVar, cast

import pandas as pd
import streamlit as st

from capa_simulation import alerts
from capa_simulation.components import admin_view, fragment_scope, grade_ui, sso_identity
from capa_simulation.components import equipment_master_grid as grid_component
from capa_simulation.components.data_error_mark import render_data_error
from capa_simulation.components.dialog_host import IDLE_MARKUP
from capa_simulation.components.equipment_data_workspace import (
    _NOTE_CLEAR_KEY,
    _NOTE_KEY,
    BASELINE_DRAFT_KEY,
    BUFFER_KEY,
    DOWNTIME_DRAFT_KEY,
    DOWNTIME_EDITOR_KEY,
    DOWNTIME_VIEW_PREFIX,
    DRAFT_REVISION,
    DRAFT_REVISION_KEY,
    EQUIPMENT_DRAFT_KEY,
    GRID_DETAIL_KEY,
    GRID_LOADED_KEY,
    GRID_MEMO,
    GRID_MEMO_KEY,
    GRID_RESULT_KEY,
    MASTER_TABLE_KEY,
    NEW_UNIT_DRAFT_KEY,
    NOTHING_SAVED_MESSAGE,
    SAVE_FIELDS_PREFIX,
    STALE_SCENARIO_EDITS_TAB,
    TABLE_ACTIONS,
    Frames,
    LayoutMode,
    _example_row_count,
    _history_scenario,
    _official_places_by_name,
    _render_current_data_downloads,
    _render_history,
    _stale_lock_message,
    apply_master_grid_result,
    buffer_base,
    buffer_has_layout_edits,
    carry_layout_memo,
    carry_until_head_rerun,
    defer_grid_undo,
    effective_floor_canvases,
    equipment_buffer_generation,
    floor_layout_words,
    foreign_origins,
    grid_loaded_ids,
    grid_overlay,
    grid_toasts,
    grid_undo_steps,
    has_unsaved_equipment_edits,
    head_stale_if_unsaved_changed,
    layout_lock_origins,
    layout_memo_mark,
    live_layout_role,
    note_late_ops,
    official_layout_cells,
    own_save_carry,
    own_save_unsettled,
    pending_fab_layout,
    pending_floor_canvases,
    pending_floor_group_labels,
    pending_floor_marks,
    pending_floor_stacks,
    pending_unit_renames,
    queue_grid_result,
    queue_grid_toast,
    refuse_out_of_grade,
    render_name_changes,
    render_small_editor,
    reset_equipment_drafts,
    restore_bulk_deletion,
    save_equipment_buffer,
    saved_master_violations,
    settle_bulk_restore,
    settle_grid_toasts,
    settle_grid_undo,
    settle_own_save_carry,
    small_editor_edits,
    stage_own_save_carry,
    stale_delete_lock,
    stale_save_reasons,
    stale_save_refusal,
    stamp_layout_role,
    stamped_layout_role,
    table_editable,
    table_generations,
    table_lock,
    take_late_ops,
)
from capa_simulation.components.equipment_data_workspace import (
    NAME_CHANGES_EXPANDER_KEY as _NAME_CHANGES_KEY,
)
from capa_simulation.components.equipment_data_workspace import (
    _confirmation_master as confirmation_master,
)
from capa_simulation.components.equipment_import_dialog import (
    IMPORT_DIALOG_TITLE,
    import_closed_count,
    import_opened_from_menu,
    open_equipment_import,
)
from capa_simulation.components.equipment_save_fields import (
    EquipmentSaveBasis,
    render_saved_by_field,
    saved_by_from_state,
)
from capa_simulation.components.equipment_scenario_status import render_load_latest_button
from capa_simulation.components.equipment_settings_dialog import (
    EQUIPMENT_DIALOG_KEY,
    IMPORT_DIALOG,
)
from capa_simulation.components.flash import FlashKind, queue_flash, render_flash
from capa_simulation.components.literal_markdown import (
    literal_markdown,
    markdown_safe_tildes,
    quoted,
)
from capa_simulation.components.save_section import discard_popover
from capa_simulation.components.saved_note import note_placeholder
from capa_simulation.components.side_panel import render_side_head, split_frame, switch_side
from capa_simulation.components.state_alerts import alert_table, equipment_scope, tab_name
from capa_simulation.components.table_toolbar import render_csv_download
from capa_simulation.components.table_view_controls import filter_widget_key
from capa_simulation.components.widget_generation import bump, widget_key
from capa_simulation.components.write_guard import current_generation, just_written, note_written
from capa_simulation.equipment_scenario_activation import (
    UNMERGED_LOCK_REASON,
    EquipmentSession,
    SpaceEditMode,
    current_selection,
    space_edit_mode,
)
from capa_simulation.navigation import EQUIPMENT_MASTER_TAB
from capa_simulation.page_bootstrap import (
    BOOTSTRAP_ERRORS,
    bootstrap_error_message,
    forget_page_dialogs,
)
from capa_simulation.persistence._sql_helpers import pinned_connections
from capa_simulation.persistence.equipment_cache import (
    get_equipment_repository,
    latest_equipment_revision_id,
    load_equipment_scenario_catalog,
    load_floor_layout_canvases,
    load_floor_states,
    load_merged_equipment_snapshot,
)
from capa_simulation.persistence.equipment_repository import (
    DuckDBEquipmentRepository,
    EquipmentSnapshot,
    legacy_trace_message,
)
from capa_simulation.services.equipment_bulk_delete import (
    BASELINE_TARGET,
    DOWNTIME_TARGET,
)
from capa_simulation.services.equipment_contract import (
    ACTUAL_STAGES,
    EQUIPMENT_COLUMNS,
    EQUIPMENT_ID_COLUMN,
    PARENT_EQUIPMENT_COLUMN,
    SCENARIO_LAYOUT_COLUMNS,
)
from capa_simulation.services.equipment_csv import (
    baseline_csv_template,
    downtime_csv_template,
    equipment_csv_template,
)
from capa_simulation.services.equipment_grid import (
    DROPPED_TOAST,
    FOREIGN_DROPPED_TOAST,
    GRID_ROW_LIMIT,
    NAME_INDEX,
    GridApplied,
    GridContext,
    GridSource,
    GridState,
    GridView,
    TextMatrix,
    all_load_ids,
    apply_ops,
    blank_draft,
    build_grid_view,
    cell_text,
    change_counts,
    changed_positions,
    changes_data,
    copied_draft,
    copy_source,
    detail_data,
    draft_seq_of,
    draft_texts,
    grid_data,
    grid_index,
    kept_draft,
    load_ids,
    loader_data,
    move_ids,
    moved_op,
    new_unit_check,
    new_unit_data,
    pending_ops,
    prune_loaded,
    save_id_map,
    text_matrix,
    text_matrix_since,
    unit_texts,
)
from capa_simulation.services.equipment_units import (
    MODULE_RATIO_SUM_COLUMNS,
    module_ratio_sum_content,
    module_ratio_sum_full,
    module_ratio_sum_groups,
    module_ratio_sum_mark,
)
from capa_simulation.services.equipment_validation import (
    MasterIssue,
    MasterIssueState,
    equipment_master_issues,
    equipment_master_issues_since,
    prepare_downtime_for_prepared_equipment,
    prepare_equipment_baseline,
)
from capa_simulation.services.floor_layout_profile import FloorCanvasMap
from capa_simulation.services.floor_state import (
    FloorStates,
    floors_by_building,
    inactive_floor_warnings,
    master_location_options,
)
from capa_simulation.services.grid_outbox import this_session
from capa_simulation.services.korean_particle import with_object_particle
from capa_simulation.services.layout_overlay import assumption_group_refusal
from capa_simulation.services.schedule_confirmation import (
    CONFIRMATION_INPUT_COLUMNS,
    CONFIRMATION_KINDS,
    row_confirmation_words,
    rowwise_confirmation,
)
from capa_simulation.services.space_layout_edit import (
    buffer_matches_saved,
    module_layout_message,
    name_changes,
)
from capa_simulation.session_slot import SessionSlot

T = TypeVar("T")
C = TypeVar("C", bound=Callable[..., Any])

# 탭 ① 본문의 편집기 구역 key(AGENTS 9장 「구역 회차 규칙」) — 칸 고치기 · 오른쪽 칸 · 저장 구획
# 조작은 이 구역만 돈다(`render_equipment_master_scope`). 구역 칸 key 는 `fragment_scope.box_key`.
MASTER_SCOPE: Final = "equipment_master_scope"
# 구역 본문은 표 고르기 · 오른쪽 칸 · 상태와 상관없이 이벤트 칸에 같은 수의 자리를 쓴다(AGENTS 9장
# 「구역 회차 규칙」 R5 — 구역 회차는 이벤트 칸 쓰기 자리를 구역 자리로 되돌린다). 갈래마다 쓰는 수:
# 작은 편집표(결과 · 안내 알림 칸 + 작업 줄 서식)와 저장 구획(저장 결과 알림 칸 + 「최신 rN
# 불러오기」 실패 칸). 그 갈래를 그리지 않는 회차는 빈 서식으로 그 수를 채운다(`_fill_event_slots`).
SMALL_EDITOR_EVENT_SLOTS: Final = 2
SAVE_SECTION_EVENT_SLOTS: Final = 2


def _fill_event_slots(count: int) -> None:
    """이벤트 칸 자리 `count` 개를 빈 서식으로 채운다 — 그리지 않은 갈래 몫(R5)."""
    for _ in range(count):
        st.html(IDLE_MARKUP)


def _to_app_run(fn: C) -> C:
    """그 상호작용을 늘 앱 전체 회차로 — 하는 일이 탭 밖(페이지가 세우는 세션 · 편집본, 팝업
    호스트)에 닿는 콜백(「리비전 저장」 · 「모두 버리기」 · 팝업 열기). 구역 회차면 콜백 끝에서
    올리고(R1 — 본문 전이라 위젯 상태가 남는다) 앱 전체 회차면 아무 일도 하지 않는다.
    `grade_ui.on_press` **위**에 단다."""

    @functools.wraps(fn)
    def inner(*args: Any, **kwargs: Any) -> Any:
        result = fn(*args, **kwargs)
        fragment_scope.escalate()
        return result

    return cast(C, inner)


# 표 고르기(맨 위 줄)와 오른쪽 칸 고르기 — 라벨은 고정한다(수를 넣으면 위젯 id 가 흔들린다). 표
# 고르기 key 는 작은 편집표 판정(`small_editor_edits` — 탭 줄이 페이지보다 먼저 읽는다)도 읽어
# `equipment_data_workspace` 에 둔다.
TABLE_KEY: Final = MASTER_TABLE_KEY
SIDE_KEY: Final = grid_component.SIDE_CHOICE_KEY
TABLE_MASTER: Final = "설비 마스터"
TABLES: Final = (TABLE_MASTER, BASELINE_TARGET, DOWNTIME_TARGET)
SIDE_DETAIL: Final = "호기 상세"
SIDE_NEW: Final = "새 호기"
SIDE_CHANGES: Final = "저장 전 변경"
SIDE_HISTORY: Final = "저장 이력"
SIDES: Final = (SIDE_DETAIL, SIDE_NEW, SIDE_CHANGES, SIDE_HISTORY)
# 받기 콜백이 오른쪽 칸을 연 수 — 칸막이 data `reveal`. 늘면 접힌 오른쪽 칸을 편다(표에서 설비명을
# 누른 것이 보이게). 접힘 자체는 브라우저에만 있다.
SIDE_REVEAL_KEY: Final = grid_component.MASTER_SIDE.reveal_key
# 다음 회차에 처음 설 오른쪽 칸의 머리를 보이라는 표지 — 칸 아래쪽에서 누른 「호기 추가」 · 「이
# 호기로 새 호기 만들기」 는 다른 칸을 연다. 스크롤이 그대로면 새 칸의 가운데부터 보인다.
SIDE_HEAD_KEY: Final = "equipment_grid_side_head_v1"
# 저장 이력 표의 표 도구 막대를 등급으로 가르는 칸(설비 화면 내려받기 — 관리자부터).
HISTORY_TOOLS_KEY: Final = "equipment_master_history_tools_v1"
# 못 찾은 설비명(다음 불러오기까지)·마운트별 마지막으로 반영한 출납 seq.
MISSING_KEY: Final = "equipment_grid_missing_v1"
APPLIED_KEY: Final = "equipment_grid_applied_v1"
# 편집본이 없을 때 온 출납을 본문에 넘긴다는 표지(`apply_outbox`).
OUTBOX_HELD_KEY: Final = "equipment_grid_outbox_held_v1"
# 다음 표 그리기에 한 번 실을 출납 결과 — 새 호기 이름 바꿈의 행 id 옮김(`moved`)과 묶음 같이
# 쓰기가 끼운 형제 줄(`inserted`). 그리는 회차가 꺼낸다 — 그것으로만 목록 지문이 바뀐 회차에
# 브라우저가 고름 · 기준 줄 · 스크롤을 지킨다(설계 규칙 UI-PRF-03).
VIEW_CARRY_KEY: Final = "equipment_grid_view_carry_v1"
# 저장 구획의 단추·결과 칸.
SAVE_BUTTON_KEY: Final = "equipment_master_save_v1"
# 낡은 세션 저장 거절 곁 「최신 rN 불러오기(변경 버림)」.
LOAD_LATEST_BUTTON_KEY: Final = "equipment_master_load_latest_v1"
UNDO_BUTTON_KEY: Final = "equipment_master_undo_v1"
# 「한 단계 되돌리기」 누름 세대(정수)·쓰기 표지 이름. 단추는 그린 회차의 값을 콜백 인자로 받아,
# 지금 값과 다르거나 앞 되돌리기의 창 안이면 더블클릭의 둘째 누름이라 아무것도 되돌리지
# 않는다(`_undo_step`).
UNDO_PRESS_KEY: Final = "equipment_master_undo_press_v1"
DISCARD_POPOVER_KEY: Final = "equipment_master_discard_v1"
DISCARD_CONFIRM_KEY: Final = "equipment_master_discard_confirm_v1"
SAVE_RESULT_KEY: Final = "equipment_master_save_result_v1"
# 머리를 다시 그리려 다시 도는 회차가 그리는 앞 누름의 결과(남의 공통 저장에 진 거부) — 결과 칸과
# 한 자리에 그린다. 결과 칸에 되돌리면 그 회차가 그리기 전에 온 둘째 누름의 결과가 덮는다
# (`carry_until_head_rerun`).
SAVE_RESULT_CARRIED_KEY: Final = "equipment_master_save_result_carried_v1"
# 불러오기 · 목록 비우기 결과 칸 — 고칠 입력이 없어 알림창 · Alarm 으로만 낸다(`_load_result`).
LOAD_RESULT_KEY: Final = "equipment_master_load_result_v1"
# 불러오기 줄 끝 메뉴 — 팝오버 key 꼬리는 메뉴 세대다. 「엑셀·CSV로 한꺼번에」 가 세대를 올려
# 메뉴가 팝업 뒤에 남지 않고 닫힌 채 다시 선다(`on_change` 로 여닫힘을 받으면 메뉴를 열 때마다
# 앱이 다시 돈다).
DATA_MENU_KEY: Final = "equipment_master_data_menu_v1"
DATA_MENU_GENERATION_KEY: Final = "equipment_master_data_menu_generation_v1"
IMPORT_MENU_BUTTON_KEY: Final = "equipment_master_import_open_v1"
DATA_MENU_LABEL: Final = "엑셀·CSV"
IMPORT_MENU_LABEL: Final = IMPORT_DIALOG_TITLE
SAVE_LABEL: Final = "리비전 저장"
DISCARD_LABEL: Final = "모두 버리기"
UNDO_LABEL: Final = "한 단계 되돌리기"
UNDO_HELP: Final = (
    "표 · 상세의 마지막 고침부터 한 단계씩 되돌립니다. 표 고침을 다 되돌리면 기존 보유대수 · "
    "비가동 일정의 일괄 삭제를 되살립니다 — 그 표의 적용하지 않은 편집은 먼저 편집본에 넣습니다."
)
NOTE_PLACEHOLDER: Final = note_placeholder("10월 신규 호기 반입일정 갱신")
DOWNLOAD_NOTE: Final = (
    "표에서 고친 값은 곧바로 편집본에 들어가 이 파일에 함께 실립니다(못 읽은 칸 초안은 빼고)."
)
NOTHING_TO_SAVE: Final = "고친 것이 없습니다"
# 출납을 보내는 마운트(`ack` 칸 이름) → 그 마운트 key.
_MOUNT_KEYS: Final = {
    "grid": grid_component.GRID_KEY,
    "detail": grid_component.side_key("detail"),
    "new": grid_component.side_key("new"),
    "changes": grid_component.side_key("changes"),
}
# 「새 호기」 칸 안내(가정 설비 시나리오·배치 잠금 — 설계 Q1). 가정은 표지 + 풍선(설계 규칙
# UI-TXT-01 — 새 호기 자리의 뜻은 늘 세우지 않는다), 잠금은 그 칸의 잠금 까닭 한 줄이다.
NEW_UNIT_OVERLAY_MARK: Final = "가정 배치 · 공식에는 자리 없이"
NEW_UNIT_OVERLAY_NOTE: Final = (
    "가정 설비 시나리오 — 새 호기의 동·층은 이 시나리오의 배치로만 저장되고, 공식 배치에는 자리 "
    "없이 들어갑니다(있는 묶음에 드는 모듈은 그 묶음의 동·층)."
)
NEW_UNIT_LOCKED_NOTE: Final = (
    "배치 편집이 잠겨 새 호기는 자리 없이 들어갑니다(있는 묶음에 드는 모듈은 그 묶음의 동·층)"
)


# ------------------------------------------------------------------ 세션 칸


def _store_loaded(ids: Sequence[str]) -> None:
    st.session_state[GRID_LOADED_KEY] = tuple(ids)


def _detail_id() -> str | None:
    value = st.session_state.get(GRID_DETAIL_KEY)
    return value if isinstance(value, str) and value else None


def _saved_frames() -> Frames:
    return (
        st.session_state[BASELINE_DRAFT_KEY],
        st.session_state[EQUIPMENT_DRAFT_KEY],
        st.session_state[DOWNTIME_DRAFT_KEY],
    )


def _grid_state() -> GridState:
    frames: Frames = st.session_state[BUFFER_KEY]
    return GridState(
        frames=frames,
        saved=_saved_frames(),
        renames=pending_unit_renames(),
        overlay=grid_overlay(),
        undo=grid_undo_steps(),
        loaded=grid_loaded_ids(),
        draft_seq=_new_draft()[0],
    )


def _switch_side(side: str) -> None:
    """오른쪽 칸을 바꾼다 — 다음 고르기 위젯 앞에서 적고 접힌 칸을 편다(`side_panel.switch_side` —
    진짜 콜백은 회차 맨 앞이라 같은 회차, 시험 대역은 그 고르기 뒤 마운트에서 부르므로 다음 회차).
    """
    switch_side(grid_component.MASTER_SIDE, side)


def _new_draft() -> tuple[int, list[str]]:
    """「새 호기」 칸 세션 초안 (번호, 39칸 글) — 없거나 꼴이 다르면 빈 초안."""
    value = st.session_state.get(NEW_UNIT_DRAFT_KEY)
    if isinstance(value, dict):
        seq, values = value.get("seq"), draft_texts(value.get("values"))
        if isinstance(seq, int) and values is not None:
            return seq, values
    return 0, blank_draft()


def _store_new_draft(seq: int, values: Sequence[str]) -> None:
    st.session_state[NEW_UNIT_DRAFT_KEY] = {"seq": seq, "values": list(values)}


def _result(kind: FlashKind, text: str) -> None:
    """저장 구획 단추 아래 한 줄(성공·오류·안내) — 다음 회차에 그 칸이 한 번 그린다(`flash`).

    글에 설비 시나리오·호기 이름이 들어 물결표를 막는다(「NEW~01~」 가 지움선이 되지 않게).
    """
    queue_flash(SAVE_RESULT_KEY, markdown_safe_tildes(text), kind=kind)


def _load_result(kind: FlashKind, text: str) -> None:
    """불러오기 · 목록 비우기 결과 — 표 안 띠가 아니라 알림창 · Alarm 으로만(설계 규칙 UI-NTF-03).
    띠는 닫을 때까지 남아 표를 밀어내고 그 뒤 호기를 더해도 옛 대수를 적었다. 글에 호기 이름 ·
    조건 값이 들어 구두점을 막는다."""
    queue_flash(LOAD_RESULT_KEY, literal_markdown(text), kind=kind, popup_only=True)


# ------------------------------------------------------------------ 표 조건·모양


def grid_context(
    session: EquipmentSession,
    basis: EquipmentSaveBasis | None,
    layout_mode: SpaceEditMode,
    *,
    latest_snapshot: EquipmentSnapshot | None,
    floor_states: FloorStates | None,
    master: pd.DataFrame,
    official_snapshot: EquipmentSnapshot | None = None,
    floor_canvases: FloorCanvasMap | None = None,
    today: date | None = None,
) -> GridContext:
    """한 회차의 표 조건 — 잠금 글은 세션에서(낡음·일정 없이 엶·배치 잠금), `base` 는 편집본
    출발점. `official_snapshot` 은 가정 세션의 공식 스냅샷이다 — 「공식 자리로 되돌리기」 가 공식
    일곱 칸 원래 값을 적는다(`official_layout_cells`). `floor_canvases`·`today` 는 저장 검증과 같은
    인자다(「새 호기」 칸 체크·`add` op)."""
    stale = basis is not None and basis.stale
    stale_lock: str | None = None
    if stale and basis is not None:
        stale_lock = _stale_lock_message(basis)
    elif session.unmerged:
        stale_lock = session.notice or UNMERGED_LOCK_REASON
    location = master_location_options(floor_states, master) if floor_states is not None else None
    return GridContext(
        base=buffer_base(),
        scenario_name=basis.scenario_name if basis is not None else None,
        official=basis is None or basis.official_scenario,
        stale_lock=stale_lock,
        delete_lock=stale_delete_lock(basis) if stale and basis is not None else None,
        layout_lock=(
            layout_mode.master_tab_lock_reason if layout_mode.layout == "locked" else None
        ),
        new_rows_locked=stale or session.unmerged,
        location_options=(tuple(location[0]), tuple(location[1])) if location else None,
        floors_by_building=floors_by_building(floor_states) if floor_states is not None else None,
        official_places=(
            _official_places_by_name(latest_snapshot) if layout_mode.layout == "overlay" else {}
        ),
        official_cells=(
            official_layout_cells(latest_snapshot, official_snapshot)
            if layout_mode.layout == "overlay"
            else {}
        ),
        floor_canvases=dict(floor_canvases or {}),
        today=today,
    )


def _canvas_key(canvases: FloorCanvasMap) -> tuple[tuple[Any, ...], ...]:
    return tuple(sorted((tuple(key), tuple(size)) for key, size in canvases.items()))


def _issues(master: pd.DataFrame, canvases: FloorCanvasMap, today: date) -> tuple[MasterIssue, ...]:
    """편집본 마스터의 칸 결과(저장과 같은 인자 — 캔버스·오늘). 편집본 세대·저장본 토큰·오늘·캔버스
    열쇠로 회차마다 한 번 — 세션 칸에는 튜플로 푼다. 열쇠가 바뀐 회차는 앞 계산의 재료(같은 메모의
    `issue_state` — 꼴이 다르면 버린다)에서 바뀐 칸만 다시 본다(`equipment_master_issues_since` —
    처음부터 본 것과 같은 결과). 저장 판정(`_blocking_count`)은 이 메모를 쓰지 않는다."""
    key = (
        equipment_buffer_generation(),
        buffer_base(),
        today.isoformat(),
        _canvas_key(canvases),
    )
    memo = st.session_state.get(GRID_MEMO_KEY)
    if isinstance(memo, dict) and memo.get("issues_key") == key:
        rows = memo.get("issues")
        if isinstance(rows, tuple):
            return tuple(MasterIssue(*row) for row in rows)
    previous = memo.get("issue_state") if isinstance(memo, dict) else None
    state: MasterIssueState | None
    try:
        issues, state = equipment_master_issues_since(
            previous if isinstance(previous, MasterIssueState) else None,
            master,
            floor_canvases=canvases,
            today=today,
        )
    except ValueError:
        issues, state = (), None
    memo = dict(memo) if isinstance(memo, dict) else {}
    memo["issues_key"] = key
    memo["issues"] = tuple(astuple(issue) for issue in issues)
    memo["issue_state"] = state
    st.session_state[GRID_MEMO_KEY] = memo
    return issues


def _texts(buffer: pd.DataFrame, saved: pd.DataFrame) -> tuple[list[list[str]], list[list[str]]]:
    """(편집본, 저장본) 설비 마스터의 화면 글자(`text_matrix` — 3천 대 × 39칸). 편집본은 편집본
    세대·출발점, 저장본은 저장본 사본 토큰 열쇠로 세션 메모(`GRID_MEMO_KEY` — 글 목록만)에 한 번 —
    바뀐 것 없는 회차·편집본만 바뀐 회차가 둘 다 다시 내지 않게(개편 명세 8장 「payload 메모」).
    편집본 열쇠가 바뀐 회차는 직전 행렬(같은 메모의 `buffer_texts_matrix` — 재료 사본 포함)에서
    바뀐 칸 · 줄만 갈아 끼운다(`text_matrix_since` — 통째로 만든 것과 같은 글자)."""
    memo = st.session_state.get(GRID_MEMO_KEY)
    memo = dict(memo) if isinstance(memo, dict) else {}
    keys = {
        "buffer": (equipment_buffer_generation(), buffer_base(), len(buffer)),
        "saved": (st.session_state.get(DRAFT_REVISION_KEY), buffer_base(), len(saved)),
    }
    result: dict[str, list[list[str]]] = {}
    for name, frame in (("buffer", buffer), ("saved", saved)):
        cached = memo.get(f"{name}_texts")
        if memo.get(f"{name}_texts_key") == keys[name] and isinstance(cached, list):
            result[name] = cached
            continue
        if name == "buffer":
            previous = memo.get("buffer_texts_matrix")
            matrix = text_matrix_since(
                previous if isinstance(previous, TextMatrix) else None, frame
            )
            memo["buffer_texts_matrix"] = matrix
            result[name] = matrix.rows
        else:
            result[name] = text_matrix(frame.reset_index(drop=True))
        memo[f"{name}_texts_key"] = keys[name]
        memo[f"{name}_texts"] = result[name]
    st.session_state[GRID_MEMO_KEY] = memo
    return result["buffer"], result["saved"]


def _table_key(position: int) -> tuple[object, ...]:
    """편집본 한 표(0 기존 보유대수 · 1 설비 마스터 · 2 비가동 일정)의 내용을 가르는 열쇠 — (그 표
    세대, 출발점, 저장본 사본 쌍 토큰). 다른 표만 바뀐 회차에는 그대로다(`table_generations`)."""
    return (table_generations()[position], buffer_base(), DRAFT_REVISION.peek())


def _remembered(name: str, key: tuple[object, ...], build: Callable[[], T]) -> T:
    """회차 메모(`GRID_MEMO`)의 `name` 칸 — 열쇠가 같으면 그 값, 다르면 `build()` 로 새로 적는다.
    값은 기본형(튜플 · 글 · 수)만 둔다(모델 인스턴스를 세션에 두지 않는다)."""
    memo = GRID_MEMO.get()
    if memo.get(f"{name}_key") == key and name in memo:
        return cast(T, memo[name])
    value = build()
    # 짓는 사이 다른 칸이 메모에 적혔을 수 있다 — 지은 뒤의 메모 위에 적는다.
    fresh = dict(GRID_MEMO.get())
    fresh[f"{name}_key"] = key
    fresh[name] = value
    GRID_MEMO.set(fresh)
    return value


def _changed_rows(saved: pd.DataFrame, buffer: pd.DataFrame) -> int:
    """두 표에서 바뀐 행 수(넣음·뺌·고침을 한 행으로 — 많은 쪽)."""
    if saved.equals(buffer):
        return 0

    def rows(frame: pd.DataFrame) -> Counter[tuple[str, ...]]:
        return Counter(
            tuple(cell_text(value) for value in row) for row in frame.itertuples(index=False)
        )

    before, after = rows(saved), rows(buffer)
    return max(sum((after - before).values()), sum((before - after).values()))


# 낡기 전에 고친 시나리오 칸의 고칠 것 줄 — 저장 길 셋이 같은 판정을 쓴다
# (`equipment_data_workspace.stale_save_reasons`).
STALE_SCENARIO_EDITS: Final = STALE_SCENARIO_EDITS_TAB


def _table_errors(
    frames: Frames,
    saved: Frames,
    context: GridContext,
    *,
    layout: LayoutMode,
) -> list[str]:
    """표 단위로 저장을 막는 것 — 기존 보유대수·비가동 일정(칸 단위로 그리지 않는다)·예시 행·모듈
    묶음 바둑판·가정 세션 묶음 거부·낡은 세션의 지운 호기(개편 명세 5-2·4-5). 앞 셋(편집본 세 표만
    보는 것)은 그 표 열쇠로 회차 메모에 한 번(`_frame_errors`) — 뒤 셋은 이름 바꿈 · 묶음 승인 ·
    잠금처럼 편집본 밖 칸도 보아 회차마다 본다."""
    errors = list(_frame_errors(frames))
    violations = saved_master_violations(frames[1])
    if violations:
        errors.append(module_layout_message(violations))
    renames = pending_unit_renames().units
    # 배치 차이가 아직 없는 가정 시나리오(갓 복제한 것)는 `official_places` 가 비어도 판정한다 —
    # 그때 공식 = 저장본이다(저장소 `split_layout` 와 같은 판정, 옛 탭 제출·팝업과 같은 조건).
    if layout == "overlay":
        found = assumption_group_refusal(
            frames[1],
            saved[1],
            layout_lock_origins(frames[1], saved[1], renames),
            context.official_places,
        )
        if found is not None:
            errors.append(f"{found[1]} · Main 설비 — {found[0]}")
    if context.delete_lock:
        # 낡은 세션 — 저장(`save_equipment_buffer`)이 같은 판정으로 거부한다. 탭은 고칠 것 줄로
        # 보인다.
        errors.extend(stale_save_reasons(frames[1], saved[1], renames, in_tab=True))
    return errors


def _frame_errors(frames: Frames) -> tuple[str, ...]:
    """`_table_errors` 의 앞 셋 — 편집본 세 표만 본다(기존 보유대수 · 비가동 일정 정규화 · 예시
    행). 기존 보유대수 둘은 그 표 열쇠로, 비가동 일정은 그 표 열쇠 + 설비 마스터 설비명(그 판정의
    재료 그대로)으로 회차 메모에 한 번이다 — 설비 마스터 칸 하나를 고친 회차가 두 표를 다시 보지
    않는다."""
    errors = [*_remembered("baseline_errors", _table_key(0), partial(_baseline_errors, frames[0]))]
    names = tuple(frames[1][EQUIPMENT_ID_COLUMN].astype("string").str.strip().dropna().tolist())
    errors.extend(
        _remembered(
            "downtime_errors",
            (*_table_key(2), names),
            partial(_downtime_errors, frames[2], names),
        )
    )
    examples = _remembered("example_rows", _table_key(0), partial(_example_row_count, frames))
    if examples:
        errors.append(
            f"기존 보유대수에 손대지 않은 예시 행 {examples:,}건 — 표 고르기 「기존 보유대수」 "
            "에서 "
            "지우거나 실제 값으로 고칩니다"
        )
    return tuple(errors)


def _baseline_errors(baseline: pd.DataFrame) -> tuple[str, ...]:
    try:
        prepare_equipment_baseline(baseline)
    except ValueError as exc:
        return (f"기존 보유대수 — {exc}",)
    return ()


def _downtime_errors(downtime: pd.DataFrame, names: tuple[str, ...]) -> tuple[str, ...]:
    try:
        prepare_downtime_for_prepared_equipment(
            downtime, pd.DataFrame({EQUIPMENT_ID_COLUMN: list(names)})
        )
    except ValueError as exc:
        return (f"비가동 일정 — {exc}",)
    return ()


def _alerts(
    master: pd.DataFrame, official: EquipmentSnapshot | None, today: date
) -> dict[str, str]:
    """설비명 → 일정 확인 갈래 글(「Qual 미확인 · 반입 실적 누락」) — 저장을 막지 않는다. 가정 설비
    시나리오면 공식 일정 기준이다(`official`).

    **바뀐 줄만 다시 본다.** 판정은 줄마다 그 줄의 설비명 · 단계 칸과 오늘로만 정해지므로
    (`row_confirmation_words`) 앞 회차의 판정 재료(그 칸 사본)와 줄마다 견주어 바뀐 줄만 다시
    판정하고 나머지 줄의 낱말은 그대로 쓴다. 출발점 · 저장본 토큰 · 오늘이 바뀌거나 줄 수가 바뀌면
    처음부터 본다. 같은 설비명의 낱말은 확인구분 → 단계 차례로 한 번씩 잇는다(통째로 본 일정 확인
    목록에서 설비명마다 낱말을 모은 것과 같다)."""
    frame = confirmation_master(master, official)
    columns = [column for column in CONFIRMATION_INPUT_COLUMNS if column in frame.columns]
    material = frame.loc[:, columns].reset_index(drop=True)
    key = (buffer_base(), DRAFT_REVISION.peek(), today.isoformat())
    memo = GRID_MEMO.get()
    kept = memo.get("alert_rows")
    previous = kept if isinstance(kept, dict) and kept.get("key") == key else None
    prior = previous.get("material") if previous is not None else None
    positions = changed_positions(prior if isinstance(prior, pd.DataFrame) else None, material)
    if previous is not None and positions == []:
        pairs = previous.get("pairs")
        if isinstance(pairs, tuple):
            return dict(pairs)
    names = (
        material[EQUIPMENT_ID_COLUMN].astype("string").str.strip().tolist()
        if EQUIPMENT_ID_COLUMN in material.columns
        else [None] * len(material)
    )
    if previous is None or positions is None or not rowwise_confirmation(material):
        words = row_confirmation_words(material, today=today)
    else:
        words = list(previous["words"])
        fresh = row_confirmation_words(material.iloc[positions], today=today)
        for position, found in zip(positions, fresh, strict=True):
            words[position] = found
    pairs = _alert_pairs(names, words)
    GRID_MEMO.set(
        {
            **memo,
            "alert_rows": {
                "key": key,
                "material": material,
                "words": tuple(words),
                "pairs": pairs,
            },
        }
    )
    return dict(pairs)


# 일정 확인 낱말의 차례 — 확인구분 → 단계(`row_confirmation_words` 가 한 줄 안에서 낸 차례).
_ALERT_WORD_ORDER: Final = {
    f"{stage.label} {kind}": order
    for order, (kind, stage) in enumerate(
        (kind, stage) for kind in CONFIRMATION_KINDS for stage in ACTUAL_STAGES
    )
}


def _alert_pairs(
    names: Sequence[object], words: Sequence[tuple[str, ...]]
) -> tuple[tuple[str, str], ...]:
    """줄마다 낱말을 설비명으로 모은 (설비명, 글) — 같은 설비명의 낱말은 차례대로 한 번씩."""
    found: dict[str, set[str]] = {}
    for name, row_words in zip(names, words, strict=True):
        if not row_words or not isinstance(name, str) or not name:
            continue
        found.setdefault(cell_text(name), set()).update(row_words)
    return tuple(
        (name, " · ".join(sorted(items, key=_ALERT_WORD_ORDER.__getitem__)))
        for name, items in found.items()
        if name
    )


def _others(frames: Frames, saved: Frames) -> str:
    """편집본 밖 두 표 · 층 배치 · FAB 의 저장 전 변경 한 줄. 두 표의 바뀐 행 수는 표마다 그 표
    열쇠(`_table_key`)로 회차 메모에 한 번이다 — 설비 마스터만 고친 회차는 두 표를 다시 견주지
    않는다(층 배치 · FAB 대기분은 표 세대를 올리지 않아 회차마다 읽는다)."""
    parts: list[str] = []
    baseline = _remembered(
        "baseline_rows", _table_key(0), partial(_changed_rows, saved[0], frames[0])
    )
    downtime = _remembered(
        "downtime_rows", _table_key(2), partial(_changed_rows, saved[2], frames[2])
    )
    if baseline:
        parts.append(f"기존 보유대수 {baseline:,}행")
    if downtime:
        parts.append(f"비가동 일정 {downtime:,}행 바뀜")
    floor = floor_layout_words(
        pending_floor_canvases(),
        pending_floor_marks(),
        pending_floor_group_labels(),
        pending_floor_stacks(),
    )
    if floor:
        parts.append(f"층 배치({floor})")
    if pending_fab_layout() is not None:
        parts.append("S.PKG FAB 전체 배치")
    return " · ".join(parts) + " — 함께 저장됩니다" if parts else ""


def build_view(
    context: GridContext,
    *,
    floor_canvases: FloorCanvasMap,
    today: date,
    confirmation_official: EquipmentSnapshot | None,
    layout: LayoutMode,
) -> GridView:
    """이 회차의 표 모양 — 세 마운트 data 가 모두 여기서 나온다. 재료는 저마다 바뀐 것만 다시
    낸다 — 글 행렬(바뀐 칸 · 줄), 칸 결과(바뀐 칸), 일정 확인(바뀐 줄), 표 단위 오류 · 다른 두 표
    바뀐 행 수(그 표 세대), 「바뀐 칸」 표지(두 글 줄이 그대로인 줄은 앞 회차 것 — 출발점 · 저장본
    토큰 열쇠로 회차 메모에 둔다)."""
    frames: Frames = st.session_state[BUFFER_KEY]
    saved = _saved_frames()
    texts = _texts(frames[1], saved[1])
    changed_key = (buffer_base(), DRAFT_REVISION.peek())
    memo = GRID_MEMO.get()
    kept = memo.get("changed_rows")
    prior = (
        kept[1] if isinstance(kept, tuple) and len(kept) == 2 and kept[0] == changed_key else None
    )
    source = GridSource(
        frames=frames,
        saved=saved,
        renames=pending_unit_renames(),
        overlay=grid_overlay(),
        issues=_issues(frames[1], floor_canvases, today),
        alerts=_alerts(frames[1], confirmation_official, today),
        table_errors=tuple(_table_errors(frames, saved, context, layout=layout)),
        others=_others(frames, saved),
        texts=texts,
        changed_memo=prior if isinstance(prior, dict) else None,
    )
    view = build_grid_view(source, context)
    GRID_MEMO.set({**GRID_MEMO.get(), "changed_rows": (changed_key, view.changed_memo)})
    return view


# ------------------------------------------------------------------ 받기 처리


def _acks(applied: Mapping[str, int]) -> dict[str, dict[str, Any]]:
    """마운트마다 제 `ack`(그 마운트가 보낸 출납 가운데 반영한 마지막 seq)."""
    result: dict[str, dict[str, Any]] = {}
    for target, key in _MOUNT_KEYS.items():
        mount = grid_component.outbox_mount(grid_component.outbox_value(key))
        if mount:
            result[target] = {"mount": mount, "seq": int(applied.get(mount, 0))}
    return result


def _applied() -> dict[str, int]:
    value = st.session_state.get(APPLIED_KEY)
    return (
        {str(mount): int(seq) for mount, seq in value.items() if isinstance(seq, int)}
        if isinstance(value, dict)
        else {}
    )


def apply_outbox(context: GridContext, layout: LayoutMode) -> None:
    """두 마운트(표·오른쪽 칸)의 출납에서 아직 반영하지 않은 op 를 `(at, mount, seq)` 차례로
    편집본에 얹는다. 받기 콜백과 「리비전 저장」·「한 단계 되돌리기」 콜백이 먼저 부른다(콜백
    차례에 기대지 않는다). `base` 가 다른 op 는 서비스가 버리고 결과 알림으로 세고, 앞 세션의 op 는
    세지 않고 뺀다(`this_session`).

    편집본이 없으면(저장 · 모두 버리기 콜백이 비운 뒤 본문이 다시 세우기 전에 회차가 끊김) 얹을 곳이
    없다 — op 를 건드리지 않고 표지만 남겨, 다시 세운 편집본을 본 본문이 부른다. 결과 알림 칸은 그
    회차에 다시 세우면서 비우는 칸이라 여기서 세면 사라진다. 제 「리비전 저장」 이 지금 편집본을
    이미 썼는데 뒷정리 전에 끊긴 회차(`own_save_unsettled`)도 같다 — 여기 얹으면 다시 세울 때
    사라진다.
    미루는 것은 seq 를 적기 **전**이다(다시 부를 때 그 op 를 거르지 않게).

    **제 저장 이음**: 저장 직전 편집본에 그렸으나 그 저장 뒤에 닿은 op(저장 직후 친 칸)는 버리지
    않는다 — 다시 세운 편집본이 곧 그때 편집본의 저장본이라 행 id 를 저장 뒤 id 로 옮겨(지운 호기를
    가리키면 뺀다) 지금 `base` 로 얹는다(`_carried`). 그 밖의 옛 `base` op 는 버리고 그 수를 알린다
    — 남의 저장으로 다시 세운 출발점이면 그렇게 적는다."""
    if BUFFER_KEY not in st.session_state or own_save_unsettled():
        st.session_state[OUTBOX_HELD_KEY] = True
        return
    values = [grid_component.outbox_value(key) for key in _MOUNT_KEYS.values()]
    ops, applied = pending_ops(values, _applied())
    st.session_state[APPLIED_KEY] = applied
    ops = _within_grade(this_session(ops, context.base))
    note_late_ops([op for op in ops if op.get("base") == context.base], context.base)
    _apply_received(ops, context, layout)


def _apply_received(ops: list[dict[str, Any]], context: GridContext, layout: LayoutMode) -> None:
    """받은 op 를 제 저장 이음(`_carried`)을 거쳐 편집본에 얹고 결과를 적는다."""
    ops = _carried(ops, context.base)
    if not ops:
        return
    before = layout_memo_mark()
    result = apply_ops(_grid_state(), ops, context, dropped_toast=_dropped_toast(ops, context.base))
    apply_master_grid_result(result)
    _store_loaded(result.state.loaded)
    _follow_view(result)
    _follow_added(ops, result)
    _grid_result(ops, result)
    if result.frames_changed[1] and not _layout_neutral(ops):
        _stamp_if_layout_edited(ops, layout)
    else:
        # 배치에 닿지 않는 편집 — 배치 편집 판정 메모를 새 세대로 옮긴다(다음 회차
        # `live_layout_role` 이 편집본 전체를 다시 재지 않게, 개편 명세 8장).
        carry_layout_memo(before)


def _carried(ops: list[dict[str, Any]], base: str) -> list[dict[str, Any]]:
    """제 저장 직전 편집본(이음 표지 `froms`)에 그린 op 를 지금 편집본(`to` — 그 저장본)에 얹는 꼴로
    옮긴다 — 행 id 는 저장 뒤 id 로(`moved_op`), `base` 는 지금 것으로. 저장에 이미 든 op(마운트별
    seq — 이음 표지 `applied`)는 뺀다(넣기 · 붙여넣기가 두 번 들지 않게). 지운 호기를 가리키는
    op 는 옛 `base` 그대로 두어 버린 수로 센다. 이음 표지가 지금 편집본의 것이 아니면 그대로."""
    carry = own_save_carry()
    if carry is None or carry.get("to") != base:
        return ops
    froms = set(carry.get("froms") or ())
    ids, applied = carry.get("ids"), carry.get("applied")
    moved: dict[str, str | None] = ids if isinstance(ids, dict) else {}
    saved: dict[str, int] = applied if isinstance(applied, dict) else {}
    result: list[dict[str, Any]] = []
    for op in ops:
        if op.get("base") == base or op.get("base") not in froms:
            result.append(op)
            continue
        if int(op.get("seq") or 0) <= int(saved.get(str(op.get("mount")), 0)):
            continue
        rebased = moved_op(op, moved)
        result.append(op if rebased is None else {**rebased, "base": base})
    return result


def _dropped_toast(ops: Sequence[Mapping[str, Any]], base: str) -> str:
    """버릴 op(옛 `base`)의 까닭 글 — 남의 저장으로 다시 세운 출발점에서 온 것이 있으면 그 글."""
    foreign = set(foreign_origins())
    if any(op.get("base") != base and op.get("base") in foreign for op in ops):
        return FOREIGN_DROPPED_TOAST
    return DROPPED_TOAST


def _within_grade(ops: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """화면 등급으로 설비 마스터를 고칠 수 없으면 표 출납 가운데 「한 단계 되돌리기」(`undo`) 말고는
    받지 않는다 — 설비 마스터 표 · 오른쪽 칸의 op 는 모두 설비 마스터 쪽이다(호기 지우기는 딸린
    비가동까지). 버린 것이 있으면 거절 알림 한 번. 되돌리기는 받는다 — 실무자의 비가동 일정 넣기도
    되돌리기 단계를 남긴다."""
    if table_editable(TABLE_MASTER):
        return list(ops)
    kept = [op for op in ops if op.get("op") == "undo"]
    if len(kept) < len(ops):
        refuse_out_of_grade(TABLE_ACTIONS[TABLE_MASTER])
    return kept


def _view_carry() -> tuple[dict[str, str], list[str]]:
    """아직 그리지 않은 출납 결과의 (행 id 옮김, 끼운 줄) — 없거나 꼴이 다르면 빈 것."""
    value = st.session_state.get(VIEW_CARRY_KEY)
    if not isinstance(value, dict):
        return {}, []
    moved = value.get("moved")
    inserted = value.get("inserted")
    return (
        {str(old): str(new) for old, new in moved.items()} if isinstance(moved, dict) else {},
        [str(row_id) for row_id in inserted] if isinstance(inserted, list) else [],
    )


def take_view_carry() -> tuple[dict[str, str], list[str]]:
    """표를 그리는 회차가 한 번 꺼낸다 — 다음 회차에는 다시 실리지 않는다."""
    carried = _view_carry()
    st.session_state.pop(VIEW_CARRY_KEY, None)
    return carried


def _follow_view(result: GridApplied) -> None:
    """출납 결과의 행 id 옮김 · 끼운 형제 줄을 따른다 — 상세에 연 id 를 옮기고, 다음 표 그리기에 한
    번 실을 몫(`VIEW_CARRY_KEY`)에 잇는다. 앞 몫이 아직 그려지지 않았으면 이어 붙인다(옮김
    사슬 A → B · B → C 는 A → C, 제자리로 오면 뺀다). 받기 콜백의 출납과 「한 단계 되돌리기」
    둘 다 지난다."""
    detail = _detail_id()
    if detail is not None and detail in result.moved:
        st.session_state[GRID_DETAIL_KEY] = result.moved[detail]
    if not (result.moved or result.inserted):
        return
    moved, inserted = _view_carry()
    for old, new in result.moved.items():
        source = next((key for key, value in moved.items() if value == old), old)
        if source == new:
            moved.pop(source, None)
        else:
            moved[source] = new
    inserted = list(dict.fromkeys([*inserted, *result.inserted]))
    st.session_state[VIEW_CARRY_KEY] = {"moved": moved, "inserted": inserted}


def _grid_result(ops: Sequence[Mapping[str, Any]], result: GridApplied) -> None:
    """출납 결과 — 고칠 입력이 없는 결과는 알림창으로, 막힌 「호기 추가」 는 고칠 칸이 그 자리에
    있어 「새 호기」 칸 머리에 둔다(설계 규칙 UI-NTF-03)."""
    if not result.toast:
        return
    if ops[-1].get("op") == "add" and result.refused and not result.added:
        queue_grid_toast("new", result.toast)
        return
    queue_grid_result(result.toast, kind=_result_kind(result))


def _result_kind(result: GridApplied) -> FlashKind:
    """막힌 조작이 있으면 경고, 바뀐 것이 있으면 성공, 없으면 안내."""
    if result.dropped or result.refused:
        return "warning"
    return "success" if result.changed else "info"


def _follow_added(ops: Sequence[Mapping[str, Any]], result: Any) -> None:
    """「호기 추가」 op 뒤 — 마지막 호기를 상세로 열고 초안은 공정소분류·동·층만 남긴다(번호를 올려
    브라우저가 바꾼다). 막혔으면 받은 초안을 세션 초안으로 둔다(그 초안의 칸 오류가 다음 회차에
    선다). 세션 초안보다 번호가 작은 op(서비스가 말없이 버린 두 번 누름·옛 초안)는 보지 않는다 —
    다음 회차에 따로 온 둘째 누름이 넣은 뒤 초안을 옛 초안으로 덮지 않게."""
    seq, values = _new_draft()
    adds = [op for op in ops if op.get("op") == "add" and draft_seq_of(op) >= seq]
    if not adds:
        return
    top = max([seq, *(draft_seq_of(op) for op in adds)])
    last = draft_texts(adds[-1].get("draft"))
    if result.added:
        row_id, _name = result.added[-1]
        _store_new_draft(top + 1, kept_draft(last if last is not None else values))
        st.session_state[GRID_DETAIL_KEY] = row_id
        _switch_side(SIDE_DETAIL)
        st.session_state[SIDE_HEAD_KEY] = True
    elif last is not None:
        _store_new_draft(top, last)


def _stamp_if_layout_edited(ops: Sequence[Mapping[str, Any]], layout: LayoutMode) -> None:
    """배치를 바꿀 수 있는 op 뒤 편집본에 배치 편집이 있으면 그때의 역할을 찍는다(저장 때 쓰기 잠금
    안의 역할과 대조, 설계 6-2 — 탭 제출·Space 적용과 같다). 잠긴 회차는 찍지 않는다."""
    if layout == "locked" or not _touches_layout(ops):
        return
    if buffer_has_layout_edits():
        stamp_layout_role(layout)


# 배치 편집 판정에 닿지 않는 op — 칸 고침·값 넣기·붙여넣기·날짜 밀기(배치·설비명·Main 설비 칸이 아닐
# 때). 지우기·되살리기·되돌리기는 행이나 배치를 저장본 쪽으로 옮겨 판정이 바뀔 수 있다.
_NEUTRAL_OPS: Final = frozenset({"cell", "set", "paste", "shift"})


def _layout_neutral(ops: Sequence[Mapping[str, Any]]) -> bool:
    return all(op.get("op") in _NEUTRAL_OPS for op in ops) and not _touches_layout(ops)


# 배치를 바꿀 수 있는 칸 — 배치 일곱 칸과 새 호기 자리를 정하는 설비명·Main 설비.
_LAYOUT_TRIGGERS: Final = frozenset(
    {*SCENARIO_LAYOUT_COLUMNS, EQUIPMENT_ID_COLUMN, PARENT_EQUIPMENT_COLUMN}
)


def _touches_layout(ops: Sequence[Mapping[str, Any]]) -> bool:
    """배치 칸을 바꿀 수 있는 op 가 있는가 — 역할 찍기 판정(`layout_edits`, 합성 3천 대에 0.17 s
    남짓 — 샘플 관측)을 칸 고침마다 돌리지 않는다. 지우기·되살리기·칸 되돌리기는 저장본 쪽으로 가는
    길이라 새 배치 편집을 만들지 않는다. **한 단계 되돌리기(`undo`)는 넣는다** — 찍힘이 걷힌 뒤
    (`live_layout_role` — 배치 편집이 사라짐) 되돌리기가 배치 편집을 되살릴 수 있다(칸
    되돌리기·지우기·엑셀·CSV 넣기를 되돌림). **「호기 추가」(`add`)도 넣는다** — 새 호기 자리(동·층·
    레이아웃표시)는 배치 편집이라(붙여넣기 새 행·엑셀·CSV 넣기와 같다) 넣은 뒤 저장 전에 공식 설비
    시나리오가 바뀌면 찍힌 역할로 막는다(설계 6-2·Q1)."""
    for op in ops:
        name = op.get("op")
        if name in ("official", "undo", "add"):
            return True
        columns: list[object] = []
        if name in ("cell", "set"):
            columns = [op.get("col")]
        elif name == "paste" and isinstance(op.get("cols"), list):
            columns = list(op["cols"])
        if any(column in _LAYOUT_TRIGGERS for column in columns):
            return True
    return False


@fragment_scope.escalates(MASTER_SCOPE)
def _on_outbox(context: GridContext, layout: LayoutMode) -> None:
    apply_outbox(context, layout)


@fragment_scope.escalates(MASTER_SCOPE)
def _on_load(request: grid_component.LoadRequest) -> None:
    if BUFFER_KEY not in st.session_state:
        return
    frames: Frames = st.session_state[BUFFER_KEY]
    saved = st.session_state[EQUIPMENT_DRAFT_KEY]
    index = grid_index(frames[1], saved, pending_unit_renames().units)
    if request.kind == "all":
        ids = all_load_ids(frames[1], index)
    else:
        known = set(index.live) | set(index.deleted)
        ids = [row_id for row_id in request.ids if row_id in known]
    result = load_ids(grid_loaded_ids(), ids)
    _store_loaded(result.loaded)
    st.session_state[MISSING_KEY] = request.missing if request.kind == "names" else ()
    label = request.label or {"all": "전체", "alerts": "일정 확인"}.get(request.kind, "")
    text = (
        f"{label} — {result.added:,}대를 새로 불러왔습니다"
        if label
        else (f"{result.added:,}대를 새로 불러왔습니다")
    )
    if result.already:
        text += f"({result.already:,}대는 이미 목록에 있음)"
    if result.cut or (request.kind == "all" and len(index.live) > GRID_ROW_LIMIT):
        text = f"앞 {GRID_ROW_LIMIT:,}대만 불러왔습니다 — 공정·설비명으로 좁혀 불러오세요"
        _load_result("warning", text)
        return
    _load_result("success" if result.added else "info", text)


@fragment_scope.escalates(MASTER_SCOPE)
def _on_clear() -> None:
    _store_loaded(())
    st.session_state[MISSING_KEY] = ()
    _load_result("info", "목록을 비웠습니다 — 고친 내용은 그대로 남습니다")


def _open_detail(row_id: str) -> None:
    st.session_state[GRID_DETAIL_KEY] = row_id
    _switch_side(SIDE_DETAIL)


@fragment_scope.escalates(MASTER_SCOPE)
def _on_new() -> None:
    """첫 화면 「+ 새 호기」 — 오른쪽 칸을 「새 호기」 로(설비 마스터를 고치는 등급만)."""
    if table_editable(TABLE_MASTER):
        _switch_side(SIDE_NEW)


@fragment_scope.escalates(MASTER_SCOPE)
def _on_draft(value: grid_component.DraftValue) -> None:
    """「새 호기」 칸이 보낸 초안 — 번호가 세션 초안보다 작지 않을 때만 적는다(늦게 온 옛 초안이
    가져오기·「호기 추가」 뒤 초안을 덮지 않게)."""
    seq, _values = _new_draft()
    if value.seq >= seq:
        _store_new_draft(value.seq, value.values)


@fragment_scope.escalates(MASTER_SCOPE)
def _on_copy(request: grid_component.CopyRequest) -> None:
    """가져오기 — 상세 「이 호기로 새 호기 만들기」(빈 초안에 그 호기 값) 또는 「비슷한 호기에서
    값 가져오기」(브라우저 초안 위에 설비명이 같거나 앞부분이 맞는 첫 호기 값). 「새 호기」 칸을
    연다. 설비 마스터를 고치는 등급만 받는다."""
    if BUFFER_KEY not in st.session_state or not table_editable(TABLE_MASTER):
        return
    frames: Frames = st.session_state[BUFFER_KEY]
    master = frames[1].reset_index(drop=True)
    seq, values = _new_draft()
    if request.draft is not None:
        seq = max(seq, request.draft.seq)
        values = list(request.draft.values)
    if request.row_id is not None:
        live = grid_index(master, _saved_frames()[1], pending_unit_renames().units).live
        position = live.get(request.row_id)
        base: list[str] | None = None
    else:
        names = [cell_text(value) for value in master[EQUIPMENT_ID_COLUMN].tolist()]
        position = copy_source(names, request.query)
        base = values
    if position is None:
        if request.draft is not None:
            _store_new_draft(seq, values)
        what = f"「{request.query}」 설비명" if request.query else "그 호기"
        queue_grid_toast(
            "new" if request.query else "detail", f"{with_object_particle(what)} 찾지 못했습니다"
        )
        return
    source = unit_texts(master, position)
    _store_new_draft(seq + 1, copied_draft(source, base))
    name = source[NAME_INDEX]
    queue_grid_result(f"{name} 의 호기 정보·위치를 가져왔습니다 — 설비명과 일정을 채웁니다")
    _switch_side(SIDE_NEW)
    st.session_state[SIDE_HEAD_KEY] = True


@fragment_scope.escalates(MASTER_SCOPE)
def _on_grid_open(row_id: str) -> None:
    _open_detail(row_id)


@fragment_scope.escalates(MASTER_SCOPE)
def _on_side_open(row_id: str) -> None:
    """「저장 전 변경」 의 고칠 것·호기 이름 — 목록에 없으면 맨 위로 불러와 상세로 연다."""
    if row_id not in grid_loaded_ids():
        _store_loaded(load_ids(grid_loaded_ids(), [row_id]).loaded)
    _open_detail(row_id)


@fragment_scope.escalates(MASTER_SCOPE)
def _on_unload(ids: list[str]) -> None:
    drop = set(ids)
    _store_loaded(tuple(row_id for row_id in grid_loaded_ids() if row_id not in drop))


@fragment_scope.escalates(MASTER_SCOPE)
def _on_goto(table: str, unit: str) -> None:
    """「비가동 일정 표에서 고치기」 — 표 고르기를 그 표로, 그 표 설비명 거르기를 그 이름으로. 그
    표는 이 회차에 아직 그려지지 않아 잃을 편집이 없다 — 적용 보기도 거둬 요청 보기가 그대로
    선다."""
    st.session_state[TABLE_KEY] = table
    if table == DOWNTIME_TARGET and unit:
        st.session_state[filter_widget_key(DOWNTIME_VIEW_PREFIX, EQUIPMENT_ID_COLUMN)] = [unit]
        st.session_state.pop(f"{DOWNTIME_EDITOR_KEY}_applied_view", None)


@_to_app_run
def _on_import_menu() -> None:
    """메뉴 「엑셀·CSV로 한꺼번에」 — 팝업을 열고 메뉴는 세대를 올려 닫는다."""
    open_equipment_import(from_menu=True)
    bump(DATA_MENU_GENERATION_KEY)


@_to_app_run
def _on_dialog(name: str) -> None:
    if name == IMPORT_DIALOG:
        # 첫 화면의 「엑셀·CSV로 한꺼번에」 — 고치는 표가 하나도 없는 등급(열람)은 열지 않는다.
        if sso_identity.viewer_can(TABLE_ACTIONS[DOWNTIME_TARGET]):
            open_equipment_import()
        return
    forget_page_dialogs()
    st.session_state[EQUIPMENT_DIALOG_KEY] = name


# ------------------------------------------------------------------ 저장 구획 콜백


@fragment_scope.escalates(MASTER_SCOPE)
def _undo_step(context: GridContext, layout: LayoutMode, press: int) -> None:
    """「한 단계 되돌리기」 — 출납을 먼저 반영하고 맨 위 단계 하나를 되돌린다. 표 단계가 없으면 그
    아래 일괄 삭제를 되살린다 — 일괄 삭제가 표 단계를 비우므로 삭제는 늘 표 단계 밑이다. 그 표에
    적용하지 않은 편집이 있으면 그 편집표의 제출이 편집을 먼저 넣고 되살린다
    (`restore_bulk_deletion`).

    더블클릭(0.15초)은 한 번으로 친다. 옛 코드는 둘째 누름이 한 단계를 더 꺼내 메모3·메모2 가
    함께 돌아갔고, 첫 회차의 알림(「되돌림: 메모3 고침」)을 둘째의 것이 덮었다(2026-10-27 E2E).
    둘째 누름은 두 꼴로 닿는다 — 거르는 것도 둘이다.

    - 첫 회차가 단추를 다시 그리기 **전**의 옛 화면 — `press`(그린 회차의 누름 세대
      `UNDO_PRESS_KEY`)가 지금 세대와 다르다.
    - 첫 회차가 단추를 다시 그린 **뒤** — 세대가 같아 그것만으로는 일부러 누른 다음 단계와 가를
      수 없다. 첫 되돌리기에서 `write_guard.TRAILING_PRESS_SECONDS`(1초 — 사람 더블클릭 간격에
      회차 한 번의 여유) 안의 누름은 같은 더블클릭으로 본다(`just_written`). 두 단계를
      되돌리려면 결과를 보고 다시 누른다.

    거른 누름은 되돌리지도 알리지도 않는다. 세대·시각은 되돌리기 **전에** 적는다 — 이 회차가 그
    뒤에 끊기면 둘째 누름이 다시 되돌리지 않고 이번 누름이 빈손으로 끝날 뿐이다(다시 누르면
    된다)."""
    apply_outbox(context, layout)
    if BUFFER_KEY not in st.session_state or own_save_unsettled():
        return
    if press != current_generation(UNDO_PRESS_KEY) or just_written(UNDO_PRESS_KEY):
        return
    note_written(UNDO_PRESS_KEY)
    st.session_state[UNDO_PRESS_KEY] = press + 1
    if not grid_undo_steps() and restore_bulk_deletion():
        return
    if defer_grid_undo():
        return
    _grid_undo(context, layout)


def _grid_undo(context: GridContext, layout: LayoutMode) -> None:
    """표의 맨 위 단계 하나를 되돌린다 — 「한 단계 되돌리기」 콜백, 또는 미룬 되돌리기를 잇는 작은
    편집표 제출(`render_small_editor` 의 `undo`) · 그 표가 그려지지 않은
    회차(`settle_grid_undo`)."""
    ops = [{"op": "undo", "base": context.base}]
    before = layout_memo_mark()
    result = apply_ops(_grid_state(), ops, context)
    apply_master_grid_result(result)
    _store_loaded(result.state.loaded)
    _follow_view(result)
    _grid_result(ops, result)
    if result.frames_changed[1]:
        _stamp_if_layout_edited(ops, layout)
    else:
        carry_layout_memo(before)


@_to_app_run
def _discard_all() -> None:
    """「모두 버리기」 확인 — 편집본을 저장본으로 다시 세운다(FAB 대기분은 남김, 되돌릴 수 없음)."""
    reset_equipment_drafts(keep_fab=True)
    _result("info", "저장하지 않은 설비 편집을 모두 버리고 저장본으로 다시 열었습니다.")


def _blocking_count(
    frames: Frames, canvases: FloorCanvasMap, today: date, context: GridContext, layout: LayoutMode
) -> int:
    # 저장 판정은 메모 · 바뀐 칸 계산을 거치지 않고 처음부터 본다 — 「저장이 막힌다 ⇔ 막는 결과」 를
    # 그 자리에서 지킨다(누름마다 한 번).
    try:
        issues = equipment_master_issues(frames[1], floor_canvases=canvases, today=today)
    except ValueError:
        issues = ()
    overlay = grid_overlay()
    drafts = 0
    if overlay:
        live = grid_index(frames[1], _saved_frames()[1], pending_unit_renames().units).live
        drafts = sum(1 for key in overlay if key.partition("\t")[0] in live)
    table = _table_errors(frames, _saved_frames(), context, layout=layout)
    return sum(1 for issue in issues if issue.blocking) + drafts + len(table)


def _has_changes(frames: Frames) -> bool:
    return (
        not buffer_matches_saved(_saved_frames(), frames, pending_unit_renames())
        or bool(grid_overlay())
        or bool(
            pending_floor_canvases()
            or pending_floor_marks()
            or pending_floor_group_labels()
            or pending_floor_stacks()
        )
        or pending_fab_layout() is not None
    )


@_to_app_run
@grade_ui.on_press
def _save_revision(
    repository: DuckDBEquipmentRepository,
    *,
    basis: EquipmentSaveBasis | None,
    context: GridContext,
    layout: LayoutMode,
    floor_canvases: FloorCanvasMap,
    today: date,
    drawn_base: str,
) -> None:
    """「리비전 저장」 — 출납을 먼저 반영하고 오류를 다시 센 뒤 0 이면 저장한다. 그린 회차의 `base`
    와 지금 `base` 가 다르면(저장 뒤의 옛 누름) 쓰지도 알리지도 않는다. 등급 거절(비가동 밖 변경을
    실무자가 저장 — 저장소 내용 대조)은 받는 자리(`grade_ui.on_press`)가 알림창 · Alarm 에 한 번
    낸다. 실패 글 전문은 개발자에게만(`admin_view.diagnostic_message`)."""
    if buffer_base() != drawn_base:
        return
    apply_outbox(context, layout)
    frames: Frames = st.session_state[BUFFER_KEY]
    errors = _blocking_count(frames, floor_canvases, today, context, layout)
    if errors:
        _result(
            "error",
            f"오류 {errors:,}개를 고쳐야 저장됩니다 — 「저장 전 변경」 의 「저장하기 전에 고칠 "
            "것」 을 "
            "봅니다.",
        )
        return
    if not _has_changes(frames):
        _result("info", NOTHING_TO_SAVE)
        return
    renames = pending_unit_renames()
    id_map = save_id_map(grid_index(frames[1], _saved_frames()[1], renames.units), frames[1])
    loaded, detail = grid_loaded_ids(), _detail_id()
    note = st.session_state.get(_NOTE_KEY)
    # 저장 뒤에 닿을 이 편집본의 op(저장 직후 친 칸)를 저장본 위에 이을 표지 — DB 쓰기 **전에**
    # 적는다.
    stage_own_save_carry(id_map, _applied())
    try:
        message = save_equipment_buffer(
            repository,
            frames,
            note if isinstance(note, str) else "",
            basis=basis,
            saved_by=saved_by_from_state(SAVE_FIELDS_PREFIX),
            # 콜백이라 이 회차 편집본을 세우기 전이다 — 남의 공통 저장 거부면 본문이 다시 세운다.
            reopens=True,
        )
    except BOOTSTRAP_ERRORS as exc:
        settle_own_save_carry()
        _result(
            "error",
            admin_view.diagnostic_message(
                bootstrap_error_message(exc, database_paths=(repository.database_path,))
            ),
        )
        return
    settle_own_save_carry()
    if message == NOTHING_SAVED_MESSAGE:
        _result("info", message)
        return
    # 저장 뒤 목록·상세 id 를 새 저장본 id 로(이름 바꾼 호기 s:옛 → s:새, 새 호기 n:X → s:X, 지운
    # 호기는 뺀다 — 개편 명세 7-3).
    _store_loaded(move_ids(loaded, id_map))
    if detail is not None:
        moved = id_map.get(detail, detail)
        if moved:
            st.session_state[GRID_DETAIL_KEY] = moved
        else:
            st.session_state.pop(GRID_DETAIL_KEY, None)
    _result("success", message)


# ------------------------------------------------------------------ 그리기


def _seed(key: str, value: str, options: Sequence[str]) -> None:
    """세션에 값을 적는 위젯(콜백이 적는다)에는 `default=` 를 주지 않고 칸이 없거나 목록 밖일 때만
    심는다(AGENTS 9장)."""
    if st.session_state.get(key) not in options:
        st.session_state[key] = value


# 맨 위 줄 표 고르기의 뜻과 칸의 저장 자리 — 표 고르기는 라벨 줄이 없고(접근성 이름 「표」 로만
# 남는다) 1.63 은 그때 위젯 풍선도 숨기므로 그 곁 빈 캡션의 풍선이 말한다. 공통 · 시나리오 · 배치
# 칸이 어디에 저장되나도 이 풍선이 말한다(2026-11-09 사용자 규칙 「페이지 상단 최소화」 — 자리는
# 상단 띠 재고 권장, 설계 규칙 UI-TXT-01 · UI-TXT-02).
HEAD_HELP: Final = (
    "표 — 설비 마스터 · 기존 보유대수 · 비가동 일정 가운데 고칠 표를 고릅니다. 일정 칸(시나리오)은 "
    "이 설비 시나리오에만, 나머지 칸(공통)은 모든 설비 시나리오에 함께 저장됩니다."
)
HEAD_LAYOUT_HELP: Final[dict[str, str]] = {
    "overlay": (
        "배치 칸은 이 시나리오에만(공식과 다른 것만) 저장되고 공식 배치는 바뀌지 않습니다 — 호기 "
        "상세 「위치」 에서 공식 자리로 되돌릴 수 있습니다."
    ),
    "official": "배치 칸은 공식 배치(공통 대장)에 저장됩니다.",
}
HEAD_LOCKED_LAYOUT_HELP: Final = "배치 칸은 지금 잠겨 있습니다."


def head_help(layout: LayoutMode) -> str:
    """맨 위 줄 표 고르기 곁 풍선 — 표의 뜻 + 칸의 저장 자리(배치 칸은 이 회차의 배치 갈래)."""
    return f"{HEAD_HELP} {HEAD_LAYOUT_HELP.get(str(layout), HEAD_LOCKED_LAYOUT_HELP)}"


def _render_head(
    session: EquipmentSession,
    basis: EquipmentSaveBasis | None,
    layout: LayoutMode,
    pending: int,
) -> str:
    """맨 위 줄 — 표 고르기 · 그 뜻 풍선 · 일정 없이 엶 · 저장 전 변경 수 · 일정 잠김. 고른 표를
    돌려준다."""
    _seed(TABLE_KEY, TABLE_MASTER, TABLES)
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        table = st.segmented_control(
            "표",
            TABLES,
            key=TABLE_KEY,
            required=True,
            persist_state="session",
            label_visibility="collapsed",
        )
        st.caption("", help=head_help(layout), width="content")
        # 설비 시나리오 알약(「설비 시나리오 · 운영 일정(공식)」)과 리비전 알약(「공통 rN · 일정
        # rM」)은 두지 않는다 — 사이드바 「설비 시나리오」 줄과 머리 띠 둘째 줄이 같은 값이다(설계
        # 규칙 UI-TXT-07, 2026-11-09 상단 띠 재고). 어느 칸이 어디에 저장되는지는 바로 앞 풍선
        # (`head_help`)이다. 일정 없이 연 회차만 그 상태 표지를 남긴다(값이 아니라 조건이 있을 때만
        # 서는 표지).
        if session.unmerged:
            st.badge("일정 없이 엶", icon=":material/event_busy:", color="gray")
        # 수가 0 이면 알약이 없다 — 늘 서 있는 칸 안에 둔다(이 줄의 자리는 그대로).
        with st.container():
            if pending:
                st.badge(f"저장 전 변경 {pending:,}건", icon=":material/edit_note:", color="orange")
        # 남이 이 시나리오에 일정을 저장해 지금 보는 리비전이 낡았다 — 자리에는 표지 한 마디, 무엇이
        # 잠겼고 어떻게 푸는지는 풍선 · 상태 알림이다(Space 배치 잠김과 같은 꼴, 2026-11-08 사용자
        # 답 c1 · 설계 규칙 UI-NTF-02 · UI-INP-07).
        with st.container(width="content"):
            if basis is not None and basis.stale:
                st.caption(
                    STALE_LOCK_MARK,
                    help=literal_markdown(_stale_lock_message(basis)),
                    width="content",
                )
    report_stale_lock(basis)
    return str(table)


# 낡은 세션 잠김 표지 — 무엇이 잠겼고 어떻게 푸는지는 풍선(`_stale_lock_message`)과 상태 알림
# `EQ-19` 다.
STALE_LOCK_MARK: Final = ":material/lock_clock: 일정 잠김"


def report_stale_lock(basis: EquipmentSaveBasis | None) -> None:
    """낡은 세션의 상태 알림(`EQ-19` — 다른 사용자가 이 설비 시나리오에 일정을 저장해 최신 리비전이
    있음). 머리 줄 표지가 서는 회차와 같은 조건이고 없어도 부른다(해소). 범위는 본 리비전, 내용은
    최신 번호다 — 더 새 리비전이 또 생기면 다시 알린다."""
    stale = basis is not None and basis.stale
    latest = basis.latest_revision_no if basis is not None else None
    alerts.state(
        "EQ-19",
        scope=(basis.equipment_scenario_id, basis.revision_no) if basis is not None else None,
        content=latest if stale else None,
        active=stale,
        text=(
            f"{quoted(basis.scenario_name)} 최신 r{latest} 있음 — 일정 칸 잠김 · 사이드바 「설비 "
            "시나리오」 에서 최신 불러오기"
            if stale and basis is not None
            else None
        ),
        full=_stale_lock_message(basis) if stale and basis is not None else None,
        tab=tab_name(EQUIPMENT_MASTER_TAB),
    )


# 모듈 환산비 합 점검 알림 — 저장본 설비 마스터에서 Main 설비 묶음의 환산비 합이 1 이 아닌 묶음.
MODULE_RATIO_ALERT: Final = "EQ-26"
MODULE_RATIO_TABLE_TITLE: Final = "환산비 합이 1 이 아닌 묶음"


def report_module_ratio_sums(session: EquipmentSession) -> None:
    """모듈 환산비 합 점검(`EQ-26`) 상태 알림 — 탭이 열린 회차마다(없어도 — 해소 · 이벤트 칸 한
    자리) 부른다. 재료는 저장본 설비 마스터(편집본이 아니다 — 고쳐 저장하면 풀린다)이고 저장본
    사본 토큰마다 한 번 센다(회차 메모 — 줄 튜플). 범위는 설비 세션 쌍이다. 표 칸 경고(환산비가
    모두 1 인 묶음 — `module_ratio_default`)는 그대로 둔다."""
    rows = _remembered(
        "module_ratio_sums",
        (DRAFT_REVISION.peek(),),
        lambda: tuple(
            (str(parent), int(count), float(total))
            for parent, count, total in module_ratio_sum_groups(_saved_frames()[1]).itertuples(
                index=False, name=None
            )
        ),
    )
    groups = pd.DataFrame(list(rows), columns=list(MODULE_RATIO_SUM_COLUMNS))
    mark = module_ratio_sum_mark(groups)
    scope = equipment_scope(session)
    alerts.state(
        MODULE_RATIO_ALERT,
        scope=scope.scope,
        scope_label=scope.label,
        content=module_ratio_sum_content(groups) if mark is not None else None,
        active=mark is not None,
        text=f"{mark} — 설비 마스터 환산비 칸" if mark is not None else None,
        full=module_ratio_sum_full(groups),
        tab=tab_name(EQUIPMENT_MASTER_TAB),
        tables=(
            [
                alert_table(
                    groups,
                    title=MODULE_RATIO_TABLE_TITLE,
                    file_name="module_ratio_sums.csv",
                    csv=sso_identity.viewer_can("equipment.export"),
                )
            ]
            if mark is not None
            else []
        ),
    )


# 배치 잠금 표지 — Space 현황의 같은 표지(`LAYOUT_LOCK_MARK`)와 같은 한 마디다. 무엇이 잠기는지와
# 까닭은 풍선이 말한다(`layout_lock_help`, 설계 규칙 UI-TXT-01 · UI-INP-07).
LAYOUT_LOCK_MARK: Final = ":material/lock: 배치 잠김"
LAYOUT_LOCK_HELP: Final = (
    "배치 편집이 잠겨 있어, 원래 있던 호기의 배치 칸은 고칠 수 없고 새 호기는 자리 없이 들어갑니다."
)


def layout_lock_help(reason: str | None) -> str:
    """배치 잠김 표지의 풍선 — 무엇이 잠기는지 한 문장, 까닭(`master_tab_lock_reason`)은 둘째 문장.
    까닭 글에도 대시가 있어 「— 까닭」 으로 이으면 대시 둘이 이어 붙는다. 까닭은 평문 겸용 글이라
    통째로 `literal_markdown` 으로 막는다."""
    if not reason:
        return LAYOUT_LOCK_HELP
    return f"{LAYOUT_LOCK_HELP} {literal_markdown(reason)}"


def _render_notices(
    layout_mode: SpaceEditMode,
    floor_states: FloorStates | None,
    latest_snapshot: EquipmentSnapshot | None,
) -> None:
    """알림 — 늘 서 있는 한 칸 안에(아래 컴포넌트 마운트의 자리를 고정한다, 개편 명세 2-3)."""
    with st.container():
        layout = layout_mode.layout
        if layout == "locked":
            st.caption(
                LAYOUT_LOCK_MARK,
                help=layout_lock_help(layout_mode.master_tab_lock_reason),
                width="content",
            )
        # 가정 배치가 어디에 저장되나는 맨 위 줄 설비 시나리오 알약의 풍선이 말한다 — 자리에 같은
        # 설명 줄을 두지 않는다(설계 규칙 UI-TXT-01 · UI-TXT-07).
        frames: Frames = st.session_state[BUFFER_KEY]
        renames = pending_unit_renames()
        if renames:
            names = name_changes(_saved_frames()[1], frames[1], renames)
            if not names.empty:
                render_name_changes(names, key=_NAME_CHANGES_KEY)
        if floor_states is not None:
            saved = (
                latest_snapshot.equipment if latest_snapshot is not None else frames[1].iloc[0:0]
            )
            # 사유·호기 이름은 사람 글이다 — 짓는 함수가 하나씩 막아 끼운다(`escape`). 물결표만
            # 막으면 「DA*31*R」 의 별표가 기울임이 됐다(2026-10-27 E2E).
            for message in inactive_floor_warnings(
                frames[1], saved, floor_states, escape=literal_markdown
            ):
                st.warning(message, icon=":material/block:")


def _render_data_menu(
    repository: DuckDBEquipmentRepository,
    latest_snapshot: EquipmentSnapshot | None,
    scenario_name: str | None,
) -> None:
    """메뉴 「엑셀·CSV」 — 맨 위 「엑셀·CSV로 한꺼번에」(팝업), 그 아래 양식 셋 + 현재 데이터
    셋(개편 명세 4-9). 폭 고정은 불러오기 줄이 비워 두는 자리와 맞추려는 것이다
    (`tools_menu_style`).

    화면 등급마다 항목이 갈린다(설계 규칙 UI-INP-07 예외 — 등급 밖 기능은 숨김, 2026-11-18 접속
    등급): 열람은 메뉴가 없고, 실무자는 비가동 일정 셋(「엑셀·CSV로 한꺼번에」 — 비가동 일정만 ·
    양식 · 현재 데이터), 관리자부터 전부(설비 마스터 · 기존 보유대수 양식은 설비 저장 등급, 현재
    데이터는 설비 화면 내려받기 등급)."""
    if not table_editable(DOWNTIME_TARGET):
        return
    editable = {target for target in TABLES if table_editable(target)}
    exported = set(TABLES) if sso_identity.viewer_can("equipment.export") else {DOWNTIME_TARGET}
    with st.popover(
        DATA_MENU_LABEL,
        key=widget_key(DATA_MENU_KEY, DATA_MENU_GENERATION_KEY, bare_zero=False),
        width=grid_component.TOOLS_MENU_WIDTH_PX,
    ):
        st.button(
            IMPORT_MENU_LABEL,
            key=IMPORT_MENU_BUTTON_KEY,
            icon=":material/upload_file:",
            on_click=_on_import_menu,
        )
        for target, label, payload, filename, key in (
            (
                TABLE_MASTER,
                "설비 마스터 양식",
                equipment_csv_template,
                "equipment_master_template.csv",
                "equipment_master_template_download_v3",
            ),
            (
                BASELINE_TARGET,
                "기존 보유대수 양식",
                baseline_csv_template,
                "equipment_baseline_template.csv",
                "equipment_baseline_template_download_v3",
            ),
            (
                DOWNTIME_TARGET,
                "비가동 일정 양식",
                downtime_csv_template,
                "equipment_downtime_template.csv",
                "equipment_downtime_template_download_v3",
            ),
        ):
            if target in editable:
                render_csv_download(
                    data=_remembered(f"template:{filename}", (), payload),
                    file_name=filename,
                    key=key,
                    label=label,
                )
        revision_id = latest_snapshot.revision.revision_id if latest_snapshot is not None else None
        _render_current_data_downloads(
            st.session_state[BUFFER_KEY],
            saved=_saved_frames(),
            latest_snapshot=latest_snapshot,
            database_path=str(repository.database_path),
            scenario_name=scenario_name,
            edit_note=DOWNLOAD_NOTE,
            memo_keys=(
                (*_table_key(1), revision_id),
                (*_table_key(0), revision_id),
                (*_table_key(2), revision_id),
            ),
            targets=exported,
        )


def _render_grid_section(
    view: GridView,
    context: GridContext,
    layout: LayoutMode,
    *,
    repository: DuckDBEquipmentRepository,
    latest_snapshot: EquipmentSnapshot | None,
    acks: Mapping[str, Mapping[str, Any]],
    carried: tuple[Mapping[str, str], Sequence[str]] = ({}, ()),
) -> None:
    loaded = prune_loaded(grid_loaded_ids(), view.index)
    read_only = table_lock(TABLE_MASTER)
    missing = st.session_state.get(MISSING_KEY)
    alert_ids = [row_id for row_id in view.index.live if row_id in view.alerts]
    grid_component.render_grid_loader(
        loader_data(
            view,
            loaded,
            missing=tuple(missing) if isinstance(missing, tuple) else (),
            alert_ids=alert_ids,
            first_data=latest_snapshot is None and not view.index.live,
            new_enabled=True,
            dialog_closed=import_closed_count(),
            dialog_from_menu=import_opened_from_menu(),
            menu_key=grid_component.TOOLS_KEY,
        ),
        on_load=_on_load,
        on_clear=_on_clear,
        on_dialog=_on_dialog,
        on_new=_on_new,
        read_only=read_only,
    )
    # 메뉴는 불러오기 마운트 다음 차례다 — 서식(`tools_menu_style`)이 불러오기 줄 끝에 얹어도 키보드
    # 차례는 불러오기 줄 → 값 줄(「목록 비우기」 · 「전체 N대 불러오기」) 다음이 메뉴다.
    with st.container(key=grid_component.TOOLS_KEY, horizontal=True, horizontal_alignment="right"):
        _render_data_menu(repository, latest_snapshot, context.scenario_name)
    kept = GRID_MEMO.get().get("grid_shell")
    shell = grid_component.render_grid_table(
        {
            **grid_data(
                view,
                loaded,
                ack=acks.get("grid"),
                moved=carried[0],
                inserted=carried[1],
                open_id=_detail_id(),
            ),
            # 깨끗한 편집본의 첫 칸 고침은 묶지 않고 곧바로 보낸다(feed 칸 — 브라우저 `schedule`).
            "clean": not has_unsaved_equipment_edits(),
        },
        on_outbox=partial(_on_outbox, context, layout),
        on_open=_on_grid_open,
        on_unload=_on_unload,
        read_only=read_only,
        shell=kept if isinstance(kept, dict) else None,
    )
    # 보낸 껍데기 — 다음 회차가 줄 밖 칸 · 목록이 그대로면 그것을 다시 보낸다(브라우저 해시 참조).
    if not isinstance(kept, dict) or kept.get("shell") != shell["shell"]:
        GRID_MEMO.set({**GRID_MEMO.get(), "grid_shell": shell})


def save_target(basis: EquipmentSaveBasis | None) -> str:
    """저장 안내가 가리키는 설비 시나리오 — 막은 「이름」, 출발점이 없으면 「이 설비 시나리오」."""
    return quoted(basis.scenario_name) if basis is not None else "「이 설비 시나리오」"


def save_button_help(basis: EquipmentSaveBasis | None, layout: LayoutMode) -> str:
    """「리비전 저장」 풍선 — 무엇이 어디로 저장되나 한 줄(저장이 늘 하는 일은 Guide, 일어난 일은
    결과 알림 — 그림 검수표 equip-13)."""
    scenario = save_target(basis)
    place = f"공통 칸은 모든 설비 시나리오에, 시나리오 칸은 {scenario} 에 새 리비전으로 저장됩니다"
    if layout == "overlay":
        place += f" — 배치 칸은 {scenario} 에만(공식과 다른 것만)"
    return f"{place}."


def _render_save_section(
    repository: DuckDBEquipmentRepository,
    *,
    basis: EquipmentSaveBasis | None,
    session: EquipmentSession,
    context: GridContext,
    layout: LayoutMode,
    floor_canvases: FloorCanvasMap,
    today: date,
) -> None:
    """「저장 전 변경」 아래 저장 구획(개편 명세 4-6 다)."""
    frames: Frames = st.session_state[BUFFER_KEY]
    if st.session_state.pop(_NOTE_CLEAR_KEY, False):
        st.session_state[_NOTE_KEY] = ""
    # 변경 메모 · 저장자는 이름 줄 없이 칸 안 안내 글이 이름을 말한다(2026-11-09 상단 띠 재고 ·
    # 꼴은 사용자 수락 11-10 Q-12 — 설계 규칙 UI-CON-03).
    st.text_input(
        "변경 메모", key=_NOTE_KEY, placeholder=NOTE_PLACEHOLDER, label_visibility="collapsed"
    )
    render_saved_by_field(SAVE_FIELDS_PREFIX, persist=True)
    # 수 칸 · 「저장하기 전에 고칠 것」 줄이 고친 것 없음 · 오류 수를 이미 말하고 저장 뒤의 거부는
    # 단추 아래에 선다 — 이 칸은 다른 자리에 없는 옛 배포 흔적만(늘 서 있는 칸이라 아래 단추 줄의
    # 자리가 밀리지 않는다, 설계 규칙 UI-TXT-07).
    with st.container():
        if session.legacy_trace_count:
            st.caption(legacy_trace_message(session.legacy_trace_count))
    has_fab = pending_fab_layout() is not None
    floor_pending = bool(
        pending_floor_canvases()
        or pending_floor_marks()
        or pending_floor_group_labels()
        or pending_floor_stacks()
    )
    with st.container(horizontal=True, gap="small"):
        # 「리비전 저장」 처럼 잠그지 않는다 — 출납은 묶어 보내므로 이 회차의 단계 수는
        # 브라우저보다 늦고, 콜백이 출납을 먼저 반영한 뒤 판정해 없으면 알림창이 알린다(설계 규칙
        # UI-INP-07 의 제출 단추).
        st.button(
            UNDO_LABEL,
            key=UNDO_BUTTON_KEY,
            icon=":material/undo:",
            help=UNDO_HELP,
            on_click=_undo_step,
            args=(context, layout, current_generation(UNDO_PRESS_KEY)),
        )
        discard_popover(
            label=DISCARD_LABEL,
            popover_key=DISCARD_POPOVER_KEY,
            confirm_key=DISCARD_CONFIRM_KEY,
            note=(
                "편집본을 저장본으로 다시 세웁니다 — 되돌릴 수 없습니다."
                + (" Space 층 배치 대기분도 함께 버립니다." if floor_pending else "")
                + (" S.PKG FAB 전체 배치 대기분은 남깁니다." if has_fab else "")
            ),
            on_confirm=_discard_all,
        )
        st.button(
            SAVE_LABEL,
            key=SAVE_BUTTON_KEY,
            type="primary",
            icon=":material/save:",
            help=save_button_help(basis, layout),
            on_click=_save_revision,
            args=(repository,),
            kwargs={
                "basis": basis,
                "context": context,
                "layout": layout,
                "floor_canvases": floor_canvases,
                "today": today,
                "drawn_base": context.base,
            },
        )
    slot = render_flash(SAVE_RESULT_CARRIED_KEY, SAVE_RESULT_KEY)
    # 낡은 세션의 낡기 전 편집(버려질 칸·지운 호기)이 저장을 막으면 그 거절 곁에서 최신으로 옮긴다 —
    # 버려질 칸은 「저장하기 전에 고칠 것」 줄이 적는다. 단추 아래 실패 칸이 서지 않는 회차는 그
    # 자리를 빈 서식으로 채운다(이벤트 칸 자리 수 — `SAVE_SECTION_EVENT_SLOTS`).
    if stale_save_refusal(frames, basis) is not None:
        with slot:
            render_load_latest_button(
                str(repository.database_path), session, key=LOAD_LATEST_BUTTON_KEY
            )
    else:
        _fill_event_slots(1)


def _render_new_unit(
    view: GridView,
    context: GridContext,
    layout_mode: SpaceEditMode,
    *,
    ack: Mapping[str, Any] | None,
    toast: Mapping[str, Any] | None,
    reveal_head: bool,
) -> None:
    """오른쪽 「새 호기」 칸(개편 명세 4-6 나) — 세션 초안을 이 회차 편집본 위에서 보고(체크 상자·칸
    오류·잠금) 그린다. 가정 설비 시나리오면 새 호기 자리 안내를 싣는다."""
    seq, values = _new_draft()
    check = new_unit_check(
        values,
        frames=st.session_state[BUFFER_KEY],
        saved_master=_saved_frames()[1],
        renames=pending_unit_renames(),
        context=context,
    )
    notes: list[str | tuple[str, str]] = []
    if layout_mode.layout == "overlay":
        notes.append((NEW_UNIT_OVERLAY_MARK, NEW_UNIT_OVERLAY_NOTE))
    elif layout_mode.layout == "locked" and context.layout_lock:
        notes.append(f"{NEW_UNIT_LOCKED_NOTE} — {context.layout_lock}")
    grid_component.render_grid_side(
        "new",
        new_unit_data(
            view,
            check,
            seq=seq,
            ack=ack,
            toast=toast,
            reveal_head=reveal_head,
            notes=notes,
        ),
        on_outbox=partial(_on_outbox, context, layout_mode.layout),
        on_open=_on_side_open,
        on_goto=_on_goto,
        on_draft=_on_draft,
        on_copy=_on_copy,
        columns=len(EQUIPMENT_COLUMNS),
    )


def render_equipment_master_tab(
    *,
    repository: DuckDBEquipmentRepository,
    session: EquipmentSession,
    latest_snapshot: EquipmentSnapshot | None,
    floor_canvases: FloorCanvasMap,
    layout_mode: SpaceEditMode,
    today: date,
    confirmation_official: EquipmentSnapshot | None = None,
    drafts_replaced: bool = False,
) -> None:
    """탭 ① 본문. 페이지가 `ensure_equipment_drafts` 를 부른 뒤, 탭이 열린 회차에만 부른다."""
    # 남의 저장에 진 「리비전 저장」 거부는 머리를 다시 그리려 다시 도는 회차가 그린다(페이지 끝).
    carry_until_head_rerun(SAVE_RESULT_KEY, into=SAVE_RESULT_CARRIED_KEY)
    basis = session.save_basis()
    layout: LayoutMode = layout_mode.layout
    settle_bulk_restore()
    frames: Frames = st.session_state[BUFFER_KEY]
    floor_states: FloorStates | None
    try:
        floor_states = load_floor_states(str(repository.database_path))
    except BOOTSTRAP_ERRORS:
        floor_states = None
    context = grid_context(
        session,
        basis,
        layout_mode,
        latest_snapshot=latest_snapshot,
        floor_states=floor_states,
        master=frames[1],
        official_snapshot=confirmation_official,
        floor_canvases=floor_canvases,
        today=today,
    )
    # 본문에서 얹는 출납(미뤄 둔 것 · 제 저장 뒤 다시 얹는 것)은 머리를 그린 뒤라 미저장 표시가
    # 바뀌면 페이지 끝에서 한 번 다시 돈다.
    unsaved_before = has_unsaved_equipment_edits()
    late = take_late_ops()
    if late:
        # 제 저장 뒤 다시 세운 편집본 — 저장 뒤에 곧 버려질 옛 편집본에 얹었던 op 를 이 편집본에
        # 잇는다.
        _apply_received(late, context, layout)
    if st.session_state.pop(OUTBOX_HELD_KEY, False):
        apply_outbox(context, layout)
    head_stale_if_unsaved_changed(unsaved_before)
    settle_grid_undo(partial(_grid_undo, context, layout))
    view = build_view(
        context,
        floor_canvases=floor_canvases,
        today=today,
        confirmation_official=confirmation_official,
        layout=layout,
    )
    counts = change_counts(view)
    pending = counts.total + (1 if view.source.others else 0)
    table = _render_head(session, basis, layout, pending)
    report_module_ratio_sums(session)
    _render_notices(layout_mode, floor_states, latest_snapshot)
    acks = _acks(_applied())
    toasts = grid_toasts()
    reveal_head = bool(st.session_state.pop(SIDE_HEAD_KEY, False))
    carried = take_view_carry()
    submit = None
    # 테두리 하나의 편집기 영역 안 두 칸 — 왼쪽 표, 오른쪽 칸(칸막이로 폭을 바꾸고 칸 머리 단추로
    # 접는다). 간격은 서식이 경계선 양쪽 여백으로 둔다. 배치 서식은 늘 같은 글 한 덩이다.
    left, right = split_frame(grid_component.MASTER_SIDE)
    st.html(grid_component.tools_menu_style())
    with left:
        if table == TABLE_MASTER:
            _render_grid_section(
                view,
                context,
                layout,
                repository=repository,
                latest_snapshot=latest_snapshot,
                acks=acks,
                carried=carried,
            )
            _fill_event_slots(SMALL_EDITOR_EVENT_SLOTS)
        else:
            stale = (basis is not None and basis.stale) or session.unmerged
            submit = render_small_editor(
                table,
                read_only=table_lock(table),
                stale=stale,
                delete_locked=context.delete_lock,
                drafts_replaced=drafts_replaced,
                undo=partial(_grid_undo, context, layout),
                # 삭제를 확정하면 「한 단계 되돌리기」 가 있는 「저장 전 변경」 칸을 연다 — 오른쪽
                # 칸이 접혀 있으면 펴고(c6).
                on_deleted=partial(_switch_side, SIDE_CHANGES),
                # 적용 전 편집이 서거나 걷히는 칸(탭 점 · 떠나기 확인)은 편집표 콜백 끝에서 올린다.
                rise=partial(fragment_scope.escalate_if_moved, MASTER_SCOPE),
            )
    with right:
        # 칸막이(칸 머리 접기 단추 포함)는 오른쪽 칸 맨 앞에 늘 선다(절대 위치 — 흐름 높이 0). 그
        # 뒤 고르기, 그 뒤 본문 칸.
        # 「새 호기」 칸은 설비 마스터를 고치는 등급에만, 「저장 전 변경」 칸은 비가동 일정이라도
        # 고치는 등급에만 선다 — 열람은 쌓을 변경이 없다(설계 규칙 UI-INP-07 예외, 시나리오 관리
        # 오른쪽 칸과 같은 꼴). 저장 구획도 같은 판정이다.
        master_lock = table_lock(TABLE_MASTER)
        hidden_sides = {
            *(() if master_lock is None else (SIDE_NEW,)),
            *(() if table_editable(DOWNTIME_TARGET) else (SIDE_CHANGES,)),
        }
        sides = tuple(item for item in SIDES if item not in hidden_sides)
        side, body = render_side_head(grid_component.MASTER_SIDE, sides, SIDE_DETAIL)
    with body:
        if side == SIDE_HISTORY:
            try:
                # 이력 표 위 작은 단추 줄(내려받기 포함)은 설비 화면 내려받기 등급(관리자부터)에만.
                with grade_ui.toolbar_scope("equipment.export", HISTORY_TOOLS_KEY):
                    _render_history(
                        repository,
                        scenario_id=_history_scenario(repository, basis, latest_snapshot),
                        scenario_name=basis.scenario_name if basis is not None else None,
                    )
            except BOOTSTRAP_ERRORS as exc:
                render_data_error(
                    "저장 이력을 읽지 못했습니다: "
                    + admin_view.diagnostic_message(
                        bootstrap_error_message(exc, database_paths=(repository.database_path,))
                    ),
                    code="EQ-09",
                    text="설비 저장 이력을 읽지 못했습니다",
                )
        elif side == SIDE_CHANGES:
            grid_component.render_grid_side(
                "changes",
                changes_data(view, ack=acks.get("changes")),
                on_outbox=partial(_on_outbox, context, layout),
                on_open=_on_side_open,
                on_goto=_on_goto,
                read_only=master_lock,
            )
            # 저장 구획은 비가동 일정이라도 고치는 등급에만 선다 — 열람은 쌓을 변경이 없다.
            if table_editable(DOWNTIME_TARGET):
                _render_save_section(
                    repository,
                    basis=basis,
                    session=session,
                    context=context,
                    layout=layout,
                    floor_canvases=floor_canvases,
                    today=today,
                )
        elif side == SIDE_NEW:
            _render_new_unit(
                view,
                context,
                layout_mode,
                ack=acks.get("new"),
                toast=toasts.get("new"),
                reveal_head=reveal_head,
            )
        else:
            grid_component.render_grid_side(
                "detail",
                {
                    **detail_data(
                        view,
                        _detail_id(),
                        ack=acks.get("detail"),
                        toast=toasts.get("detail"),
                        reveal_head=reveal_head,
                    ),
                    # 깨끗한 편집본의 첫 칸 고침은 묶지 않고 곧바로 보낸다(표와 같다).
                    "clean": not has_unsaved_equipment_edits(),
                },
                on_outbox=partial(_on_outbox, context, layout),
                on_open=_on_side_open,
                on_goto=_on_goto,
                on_copy=_on_copy,
                read_only=master_lock,
            )
    # 저장 구획을 그리지 않은 회차는 그 이벤트 칸 자리를 빈 서식으로 채운다(R5).
    if not (side == SIDE_CHANGES and table_editable(DOWNTIME_TARGET)):
        _fill_event_slots(SAVE_SECTION_EVENT_SLOTS)
    # 그린 마운트의 자리 거부는 실어 보냈다고 적고, 사라진 마운트의 실어 보낸 것은 거둔다(닫은 한
    # 줄이 다시 마운트할 때 되살아나지 않게).
    settle_grid_toasts({"detail"} if side == SIDE_DETAIL else {"new"} if side == SIDE_NEW else ())
    # 불러오기 · 표 조작 결과는 알림창으로만 가 그릴 것이 없다 — 탭 맨 끝에 둔다. 표 위 알림 칸에
    # 두면 그 칸이 늘 서서 편집기 영역이 틈 하나만큼 내려간다.
    render_flash(LOAD_RESULT_KEY, GRID_RESULT_KEY)
    # 작은 편집표 제출은 화면의 모든 위젯을 그린 뒤 처리한다(`st.rerun()` 으로 끝난다).
    if submit is not None:
        submit()


# ------------------------------------------------------------------ 탭 ① 진입
#
# 탭 본문은 한 함수(`render_equipment_master_scope`)로 들어간다 — 받는 인자는 작은 값(한 번만
# 쓰는 표지 `drafts_replaced`)뿐이다. 표 · 스냅숏을 든 재료(`MasterMaterials`)는 그 회차 페이지가
# 세운 것을 스레드 칸으로 넘기고(`render_equipment_master`), 넘긴 것이 없는 회차(탭 본문만 다시
# 도는 회차)는 마지막 페이지 회차가 적은 자리(`_MasterPlace` — DB 자리 · 저장본 쌍 id · 스냅숏 뺀
# 세션)로 캐시에서 다시 세운다. 다시 세우기는 세션을 옮기거나 편집본을 세우지 않는다 — 그 일은
# 페이지 회차(`resolve_equipment_session` · `ensure_equipment_drafts`)의 몫이다. 저장 토큰
# (`saved_pair_token`)과 머리 표지(`master_head`)는 탭 밖이 본 값과 지금 값을 견주는 재료다.


@dataclass(frozen=True)
class MasterMaterials:
    """탭 ① 본문이 쓰는 그 회차의 재료 — 페이지가 세운 저장소 · 설비 시나리오 세션(합친 스냅숏
    포함) · 캔버스 · 배치 편집 권한 · 오늘 · 확인용 공식 스냅숏."""

    database_path: str
    repository: DuckDBEquipmentRepository
    session: EquipmentSession
    floor_canvases: FloorCanvasMap
    layout_mode: SpaceEditMode
    today: date
    confirmation_official: EquipmentSnapshot | None = None


SnapshotPair = tuple[str, str | None]


@dataclass(frozen=True)
class _MasterPlace:
    """마지막 페이지 회차가 적은 탭 ① 재료의 자리 — 세션 칸에 드는 작은 값(표 · 스냅숏 없음)."""

    database_path: str
    # 스냅숏 · 한 회차 알림(`notice` · `head_dropped`)을 뺀 세션 — 목록은 그 회차 것 그대로.
    session: EquipmentSession
    # 세션 스냅숏 · 확인용 공식 스냅숏의 (공통 대장, 일정) 리비전 id 쌍 — 없으면 None.
    pair: SnapshotPair | None
    official: SnapshotPair | None


MASTER_PLACE_KEY: Final = "equipment_master_place_v1"
_PLACE = SessionSlot(MASTER_PLACE_KEY, _MasterPlace)
# 머리 표지가 읽는 칸 — 편집본(있나), 팝업 호스트 열림 칸(어느 팝업).
_BUFFER = SessionSlot(BUFFER_KEY, tuple)
_DIALOG_OPEN = SessionSlot(EQUIPMENT_DIALOG_KEY, str)


def _pair_of(snapshot: EquipmentSnapshot | None) -> SnapshotPair | None:
    if snapshot is None:
        return None
    schedule = snapshot.schedule.schedule_revision_id if snapshot.schedule is not None else None
    return snapshot.revision.revision_id, schedule


def _place_of(materials: MasterMaterials) -> _MasterPlace:
    return _MasterPlace(
        database_path=materials.database_path,
        session=replace(materials.session, snapshot=None, notice=None, head_dropped=False),
        pair=_pair_of(materials.session.snapshot),
        official=_pair_of(materials.confirmation_official),
    )


class _Handoff(threading.local):
    """페이지 회차가 세운 재료를 같은 회차의 탭 본문에 넘기는 스레드 칸 — 본문이 꺼내 비운다."""

    held: MasterMaterials | None = None

    def give(self, materials: MasterMaterials) -> None:
        self.held = materials

    def take(self) -> MasterMaterials | None:
        held, self.held = self.held, None
        return held


_HANDOFF = _Handoff()


def _rebuilt_materials() -> MasterMaterials:
    """마지막 페이지 회차가 적은 자리로 재료를 다시 세운다 — 스냅숏은 쌍 id 캐시에서(리비전 내용은
    불변), 캔버스 · 배치 편집 권한 · 오늘은 지금 값이다. 자리가 없으면(페이지 회차를 거치지 않음)
    `RuntimeError`."""
    place = _PLACE.peek()
    if place is None:
        raise RuntimeError("설비 마스터 탭 재료의 자리가 없습니다 — 페이지 회차를 먼저 거칩니다")
    path = place.database_path
    snapshot = load_merged_equipment_snapshot(path, *place.pair) if place.pair else None
    session = replace(place.session, snapshot=snapshot)
    official: EquipmentSnapshot | None = None
    if place.official is not None:
        official = (
            snapshot
            if place.official == place.pair
            else load_merged_equipment_snapshot(path, *place.official)
        )
    return MasterMaterials(
        database_path=path,
        repository=get_equipment_repository(path),
        session=session,
        floor_canvases=effective_floor_canvases(load_floor_layout_canvases(path)),
        layout_mode=space_edit_mode(session, stamped_role=live_layout_role()),
        today=date.today(),
        confirmation_official=official,
    )


def saved_pair_token() -> Hashable:
    """남의 저장을 알아보는 저장본 쌍 토큰 — (공통 대장 최신 리비전, 세션 설비 시나리오의 최신 일정
    리비전). 둘 다 쓰기 세대 · DB stat 을 키로 둔 캐시에서 읽어(`latest_equipment_revision_id` ·
    `load_equipment_scenario_catalog`) 바뀐 것이 없으면 DB 를 열지 않는다. 자리가 없으면 None."""
    place = _PLACE.peek()
    if place is None:
        return None
    path = place.database_path
    scenario_id = place.session.scenario_id
    scenario = (
        load_equipment_scenario_catalog(path).scenario(scenario_id)
        if scenario_id is not None
        else None
    )
    latest_schedule = scenario.latest_schedule_revision_id if scenario is not None else None
    return latest_equipment_revision_id(path), latest_schedule


def _seen_pair_token() -> Hashable:
    """페이지가 세션 · 편집본을 세운 회차에 본 저장 토큰 — 마지막 페이지 회차가 적은 자리의 (세션
    스냅숏의 공통 대장 리비전, 그 회차 목록이 적은 세션 설비 시나리오의 최신 일정 리비전).
    `saved_pair_token` 과 같은 꼴이라 그 뒤 저장이 없으면 둘이 같다. DB 를 읽지 않는다. 자리가
    없으면 None, 고른 설비 시나리오가 없는 세션(페이지가 공통 대장을 읽지 않았다)은 지금 값이다."""
    place = _PLACE.peek()
    if place is None:
        return None
    scenario = place.session.scenario
    if scenario is None:
        return saved_pair_token()
    common = place.pair[0] if place.pair is not None else None
    return common, scenario.latest_schedule_revision_id


def _scope_token() -> Hashable:
    """구역의 저장 토큰(AGENTS 9장 「구역 회차 규칙」 R4) — 앱 전체 회차는 페이지가 편집본을 세운
    회차에 본 값(`_seen_pair_token`)을 찍고, 구역 회차는 지금 값(`saved_pair_token`)을 읽어
    견준다. 앱 전체 회차도 지금 값을 찍으면 페이지가 편집본을 세운 뒤 · 찍기 전에 든 남의 저장이
    찍혀 그 뒤 구역 회차가 끝내 알아보지 못한다."""
    if fragment_scope.fragment_only_run():
        return saved_pair_token()
    return _seen_pair_token()


def _drafts_outdated() -> bool:
    """구역 회차에서 편집본이 낡았는가 — 페이지가 편집본을 세운 뒤 남이 저장했다(`_scope_token` 이
    R4 로 보는 견줌과 같다). 한 번만 쓰는 표지 `drafts_replaced` 는 구역 회차에서 꺼지므로 본문 끝의
    작은 편집표 제출은 이것으로 거절한다 — 그 편집본은 올라간 앱 전체 회차가 버리고 다시 세운다. 제
    저장의 뒷정리 대기(`own_save_unsettled`)는 남의 저장이 아니다."""
    return (
        fragment_scope.fragment_only_run()
        and not own_save_unsettled()
        and saved_pair_token() != _seen_pair_token()
    )


def master_head() -> tuple[object, ...]:
    """탭 ① 밖이 이 탭의 세션에서 읽어 그리는 값 — 머리 띠 변경 칩 · 화면 탭 줄 점 · 떠나기 확인 ·
    테마 표지 · 탭 ① 점(미저장 편집 · FAB 배치 대기 · 작은 편집표 적용 전 편집), 편집본 출발점 ·
    저장본 사본 리비전(저장 · 모두 버리기 · 불러오기 · 남의 저장), 팝업 호스트 열림 칸, 찍힌 배치
    역할, 세션이 든 설비 시나리오 쌍(사이드바 「설비 시나리오」 줄 · 머리 띠), 제 저장의 뒷정리
    대기(`own_save_unsettled` — 편집본을 다시 세우는 페이지 회차가 잇는다)."""
    return (
        _BUFFER.exists(),
        has_unsaved_equipment_edits(),
        pending_fab_layout() is not None,
        tuple(small_editor_edits()),
        buffer_base(),
        DRAFT_REVISION.peek(),
        _DIALOG_OPEN.peek(),
        stamped_layout_role(),
        current_selection(),
        own_save_unsettled(),
    )


def _pinned_in_scope(fn: C) -> C:
    """구역 회차는 앱 전체 회차의 실행 핀(`app.py`) 밖에서 돈다 — 저장 토큰
    읽기(`_scope_token`)와 본문을 설비 DB 핀 하나 안에서 돌린다(AGENTS 9장 「구역 회차 규칙」
    DB 핀). `editor_scope` **위**, `grade_ui.in_fragment` 아래에 단다 — 토큰은 `editor_scope` 가
    본문보다 먼저 읽는다. 앱 전체 회차는 실행 핀 안이라 그대로 부른다."""

    @functools.wraps(fn)
    def inner(*args: Any, **kwargs: Any) -> Any:
        place = _PLACE.peek()
        if place is None or not fragment_scope.fragment_only_run():
            return fn(*args, **kwargs)
        with pinned_connections(Path(place.database_path)):
            return fn(*args, **kwargs)

    return cast(C, inner)


@fragment_scope.fragment(MASTER_SCOPE)
@grade_ui.in_fragment
@_pinned_in_scope
@fragment_scope.editor_scope(
    MASTER_SCOPE, head=master_head, token=_scope_token, one_shot=("drafts_replaced",)
)
def render_equipment_master_scope(*, drafts_replaced: bool = False) -> None:
    """탭 ① 본문 — 편집기 구역(AGENTS 9장 「구역 회차 규칙」). 앱 전체 회차는 페이지가 넘긴
    재료(`render_equipment_master`)로, 구역 회차는 마지막 페이지 회차의 자리에서 다시 세운 재료로
    그린다(모듈 끝 설명). 구역 밖이 그리는 값(`master_head`) · 저장 토큰(`_scope_token`)이
    바뀐 상호작용은 콜백 끝 · 본문 뒤에서 앱 전체로 올라가 페이지가 세션 · 편집본을 다시 세운다.
    남의 저장을 본 구역 회차의 작은 편집표 제출은 거절한다(`_drafts_outdated`).
    표 고르기 · 오른쪽 칸은 이벤트 칸 자리 수가 같아(`_fill_event_slots`) 바꿔도 구역 회차다."""
    materials = _HANDOFF.take()
    if materials is None or fragment_scope.fragment_only_run():
        materials = _rebuilt_materials()
    render_equipment_master_tab(
        repository=materials.repository,
        session=materials.session,
        latest_snapshot=materials.session.snapshot,
        floor_canvases=materials.floor_canvases,
        layout_mode=materials.layout_mode,
        today=materials.today,
        confirmation_official=materials.confirmation_official,
        drafts_replaced=drafts_replaced or _drafts_outdated(),
    )


def render_equipment_master(materials: MasterMaterials, *, drafts_replaced: bool = False) -> None:
    """페이지가 부르는 탭 ① 진입 — 그 회차 재료를 넘기고 자리를 적은 뒤 탭 본문을 그린다."""
    _PLACE.set(_place_of(materials))
    _HANDOFF.give(materials)
    try:
        render_equipment_master_scope(drafts_replaced=drafts_replaced)
    finally:
        _HANDOFF.take()
