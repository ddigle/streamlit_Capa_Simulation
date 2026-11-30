# Purpose: S.PKG FAB 전체에서 층 상세로 이어지는 Space 현황 2단 화면과 필요 단축 보기를 렌더링한다.

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import date
from functools import partial
from typing import Any, NamedTuple

import pandas as pd
import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from capa_simulation import alerts, shared_process
from capa_simulation.components import grade_ui, sso_identity
from capa_simulation.components.app_header import equipment_header_suffix
from capa_simulation.components.data_error_mark import render_data_error
from capa_simulation.components.equipment_data_workspace import (
    Frames,
    discard_layout_edits,
    effective_floor_canvases,
    ensure_equipment_drafts,
    equipment_buffer_generation,
    follow_unit_renames,
    has_unsaved_equipment_edits,
    hold_until_head_rerun,
    live_layout_role,
    official_confirmation_master,
    pending_fab_layout,
    pending_floor_canvases,
    pending_floor_group_labels,
    pending_floor_marks,
    pending_floor_stacks,
    pending_sheet_cells,
    pending_unit_renames,
    pop_drafts_replaced,
    render_name_changes,
    render_reopen_notices,
    replace_equipment_buffer,
    rerun_if_head_stale,
    reset_equipment_drafts,
    revision_token,
    save_equipment_buffer,
    snapshot_digest,
    stage_editor_module_layouts,
    stage_fab_layout,
    stage_floor_canvas,
    stage_floor_group_labels,
    stage_floor_marks,
    stage_floor_stack,
    stage_sheet_cells,
    stage_unit_renames,
    stamp_layout_role,
)
from capa_simulation.components.equipment_master_tab import grid_context
from capa_simulation.components.equipment_save_fields import (
    EquipmentSaveBasis,
    render_saved_by_field,
    saved_by_from_state,
)
from capa_simulation.components.equipment_scenario_status import (
    equipment_value_label,
    render_equipment_scenario_row,
    render_legacy_trace_warning,
    render_load_latest_button,
    report_unscheduled_units,
)
from capa_simulation.components.flash import FlashKind, queue_flash, render_flash
from capa_simulation.components.literal_markdown import (
    literal_markdown,
    markdown_safe_tildes,
    quoted,
)
from capa_simulation.components.page_guide import render_page_guide
from capa_simulation.components.page_header import render_page_header
from capa_simulation.components.popover_field_commit import ESC_COMMIT_PREFIX
from capa_simulation.components.process_field import render_process_filter
from capa_simulation.components.sample_data import (
    NO_UNITS_HELP,
    NO_UNITS_MARK,
    render_pending_source,
    render_sample_switch,
)
from capa_simulation.components.saved_note import note_placeholder
from capa_simulation.components.shortening_basis_switch import render_basis_switch
from capa_simulation.components.shortening_source import ShorteningStop
from capa_simulation.components.space_floor_layout import (
    compare_payload,
    effective_floor_layout,
    floor_layout_differences,
    floor_moved_overlaps,
    floor_stack_by_name,
    floor_unit_differences,
    official_floor_stack,
    report_canvas_outside,
    report_layout_notices,
    report_layout_warnings,
    space_layout_notices,
)
from capa_simulation.components.space_floor_list import (
    FLOOR_OPEN_DISCARD_LABEL,
    FloorListColumn,
    discard_floor_state_draft,
    floor_open_allowed,
    floor_open_confirm,
    floor_state_draft_pending,
    layer_columns,
    queue_floor_state_notice,
    render_space_floor_list,
    settle_floor_state_draft,
)
from capa_simulation.components.space_layout import (
    FLOOR_TABLE_COLUMNS,
    SEARCH_EXCLUDED,
    SEARCH_EXITED,
    SEARCH_PLACED,
    SEARCH_UNPLACED,
    ColorChoice,
    UnitSearchTarget,
    apply_layer_looks,
    color_check_style,
    default_color_choice,
    equipment_unit_total,
    floor_block_stats,
    floor_placements,
    legend_as_of,
    occupancy_ratio,
    picked_unit_processes,
    picked_unit_rows,
    row_unit_shares,
    shortening_legend_entries,
    space_legend_counts,
    space_legend_entries,
    unit_appearance,
    unit_search_targets,
)
from capa_simulation.components.space_layout_editor import (
    print_note_text,
    render_fab_layout_editor,
    render_fab_layout_viewer,
    render_space_layout_editor,
    render_space_layout_viewer,
    space_lock_style,
)
from capa_simulation.components.space_shortening_view import (
    LEVEL_DIALOGS,
    PINNED_NOTE,
    SPACE_DIALOG_HOST,
    SpaceLayer,
    consume_layer_link,
    forget_arrival_note,
    layer_table_columns,
    load_space_layer,
    note_unit_pick,
    release_process_chip,
    render_dim_field,
    render_fab_layer_summary,
    render_floor_layer_panel,
    render_layer_basis,
    render_layer_stop,
    render_level_field,
    report_arrival_filter,
    report_layer_unmatched,
    switch_to_queued_shortening,
    take_unit_pick,
    unit_keys_by_name,
    valid_focus,
)
from capa_simulation.components.table_toolbar import toolbar_clearance
from capa_simulation.components.write_guard import (
    NoticeMark,
    just_submitted,
    note_notice,
    note_submission,
    notice_marks,
)
from capa_simulation.equipment_scenario_activation import (
    CANVAS_LOCK_REASON,
    FAB_LOCK_REASON,
    FLOOR_STATE_LOCK_REASON,
    ORDER_LOCK_REASON,
    EquipmentSession,
    official_snapshot_for,
    resolve_equipment_session,
    select_equipment_scenario,
    space_edit_mode,
)
from capa_simulation.navigation import SPACE_COLOR_BASIS_KEY
from capa_simulation.page_bootstrap import (
    BOOTSTRAP_ERRORS,
    bootstrap_error_message,
    render_schema_ahead_warning,
)
from capa_simulation.persistence.equipment_cache import (
    get_equipment_repository,
    load_fab_layout,
    load_floor_layout_canvases,
    load_floor_layout_profile,
    load_floor_states,
    load_layout_overlay_extent,
)
from capa_simulation.services.equipment_bulk_delete import BASELINE_TARGET, DOWNTIME_TARGET
from capa_simulation.services.equipment_contract import (
    EQUIPMENT_ID_COLUMN,
    INVESTMENT_CAPA_COLUMN,
    LAYOUT_EXITED_COLUMN,
    LAYOUT_REFLECTED_COLUMN,
    empty_downtime_schedule,
    empty_equipment_baseline,
    empty_equipment_master,
)
from capa_simulation.services.equipment_grid import GridContext
from capa_simulation.services.equipment_samples import (
    sample_downtime_schedule,
    sample_equipment_master,
)
from capa_simulation.services.equipment_units import (
    format_unit_count,
    placed_unit_rows,
)
from capa_simulation.services.equipment_validation import (
    prepare_downtime_for_prepared_equipment,
    prepare_equipment_master,
    require_floor_inside_canvas,
)
from capa_simulation.services.fab_layout import (
    FLOOR_KEYS,
    FabLayoutMark,
    duplicate_block_links,
    effective_fab_layout,
    fab_layout_fingerprint,
    fab_marks_fingerprint,
    floor_from_label,
    floor_from_param,
    floor_label,
    floor_param,
    parse_fab_editor_apply,
    prepare_fab_layout_marks,
    require_fab_layout_fits,
)
from capa_simulation.services.floor_layout_mark import (
    FloorLayoutMark,
    floor_layout_fingerprint,
    marks_fingerprint,
)
from capa_simulation.services.floor_layout_profile import (
    DEFAULT_CANVAS_HEIGHT,
    DEFAULT_CANVAS_WIDTH,
    FloorCanvasMap,
    FloorKey,
)
from capa_simulation.services.floor_layout_stack import (
    FloorStack,
    ordered_items,
    raised_ids,
    renamed_stack,
    same_stack,
    staged_stack,
)
from capa_simulation.services.floor_state import (
    floor_states_fingerprint,
    floor_unit_counts,
    inactive_label,
    selectable_floor_keys,
)
from capa_simulation.services.korean_particle import (
    object_particle,
    with_direction_particle,
    with_object_particle,
    with_topic_particle,
)
from capa_simulation.services.schedule_confirmation import UNCONFIRMED, confirmation_counts
from capa_simulation.services.simulation_cache import (
    get_floors_outside_canvas,
    get_schedule_confirmation_issues,
    get_space_equipment_status,
    get_space_unit_boundaries,
)
from capa_simulation.services.space_color_basis import (
    COLOR_BASES,
    COLOR_BASIS_CAPA,
    COLOR_BASIS_LINE_TYPE,
    COLOR_BASIS_SHORTENING,
    capa_groups,
    color_basis_groups,
)
from capa_simulation.services.space_layout_edit import (
    LayoutWarnings,
    apply_layout_edits,
    apply_name_changes,
    buffer_matches_saved,
    compose_renames,
    downtime_with_renames,
    editor_inputs,
    layout_changes,
    layout_warnings,
    live_renames,
    module_group_sizes,
    module_layouts,
    name_changes,
    new_unit_options,
    next_group_labels,
    other_change_count,
    parse_editor_apply,
    reserved_names,
    table_changed,
    unsaved_unit_ids,
    viewer_items,
)
from capa_simulation.services.space_sheet_edit import (
    CellVerdict,
    SheetCheck,
    blocked_keys,
    blocked_line,
    changed_cell_count,
    check_sheet_cells,
    parse_sheet_cells,
    sheet_edit_data,
    sheet_ids_of,
    unit_lock_kinds,
    verdict_payload,
)
from capa_simulation.services.space_shortening_layer import (
    FabSummary,
    FloorLayer,
    fab_floor_counts,
    fab_layer_summary,
    floor_layer,
    floor_short_line,
)
from capa_simulation.services.space_unit_sheet import (
    PLACE_PLACED,
    PLACE_UNPLACED,
    floor_csv,
    unit_sheet,
)
from capa_simulation.services.space_unit_state import (
    as_of_range,
    clamp_as_of,
    drawn_in_range,
    unit_boundaries,
)
from capa_simulation.session_slot import SessionSlot
from capa_simulation.settings import EQUIPMENT_DUCKDB_PATH
from capa_simulation.sidebar_status import condition_card, page_box_key

# 연 층. 두 키는 한 묶음이다 — 둘 다 있고 FAB 의 층이면 층 상세, 아니면 FAB 전체.
SELECTED_BUILDING_KEY = "space_status_selected_building"
SELECTED_FLOOR_KEY = "space_status_selected_floor"
# 주소의 조회 인자(`?floor=C1-1F`). 새로고침해도 보던 층에 머문다. 이 키만 넣고 지운다 —
# `st.query_params.clear()` 는 테마 인자(`theme`)까지 지워 테마 스크립트가 첫 방문으로 보고 다시
# 새로고침한다.
FLOOR_PARAM = "floor"
# 층 바로 가기의 위젯 키 앞머리. 지금 자리(FAB 은 `fab`, 층은 `C1-1F`)를 붙여 자리마다 키를 갈라 그
# 자리의 값으로 선다. 층 목록 표의 키는 `components/space_floor_list.py` 가 갖는다.
FLOOR_JUMP_PREFIX = "space_status_floor_jump_"
# FAB 전체 「설비 찾기」 — 자리 줄 바로 밑 고르기 칸 하나. key 는 FAB 회차마다 같고 콜백이 값을
# 비운다(같은 설비를 다시 골라도 움직인다). 고른 설비가 도면에 선 호기면 연 층 도면이 맞출 대상(동,
# 층, 설비명, 토큰)을 `UNIT_FOCUS_KEY` 에 두고, 그 층 상세를 처음 그리는 회차가 꺼내 도면 data
# `focus` 로 한 번 싣는다 — 뒤 회차 · 배치 편집 토글 · 다른 화면에 다녀오기에 다시 맞추지 않는다.
UNIT_SEARCH_KEY = "space_status_unit_search"
UNIT_SEARCH_LABEL = "설비 찾기"
UNIT_FOCUS_KEY = "space_status_unit_focus"
UNIT_FOCUS = SessionSlot(UNIT_FOCUS_KEY, tuple)
FAB_VIEWER_KEY = "space_fab_viewer"
FAB_EDITOR_KEY = "space_fab_editor"
# 배치 편집. 저장 알림·메모는 가용설비 현황의 키(`FLASH_KEY`·`_NOTE_KEY`)를 쓰지 않는다 — 그쪽
# 페이지가 소비해 엉뚱한 화면에 뜬다. 메모 칸은 저장할 때마다 키를 바꿔 비운다.
SPACE_FLASH_KEY = "space_status_flash"
EDIT_MODE_KEY = "space_layout_edit_mode"
# FAB 배치 편집 토글은 층의 것과 따로다 — 같은 키면 FAB 편집에서 [열기] 로 연 층이 곧장 편집 모드로
# 선다.
FAB_EDIT_MODE_KEY = "space_fab_edit_mode"
SAVE_NOTE_KEY = "space_layout_save_note"
SAVE_NOTE_NONCE_KEY = "space_layout_save_note_nonce"
SAVE_ERROR_KEY = "space_layout_save_error"
# 배치 편집 「호기 정보」 창에서 고친 칸이 막혀 거부한 적용의 판정(편집기 key · epoch · nonce · 막힌
# 칸) — 같은 epoch 동안 편집기 data `sheetRefused` 로 가 막힌 칸을 빨갛게 짚는다(2026-11-12 Space
# 시안 보드 답 5-6).
SHEET_REFUSED_KEY = "space_sheet_refused_v1"
# 창 칸을 받아들인 적용 수 — epoch 에 든다. 같은 값으로 다듬어져 편집본이 그대로인 적용(「2026-8-4」
# → 2026-08-04)도 새 epoch 로 브라우저의 고친 칸을 비운다(편집본 세대는 내용이 같으면 오르지
# 않는다).
SHEET_APPLIED_KEY = "space_sheet_applied_v1"
# 창 칸을 고치면 브라우저가 모아 보낸 「확인만」 판정(편집기 key · epoch · 마운트 · seq · 막힌 칸 ·
# 같이 바뀌는 형제 칸) — 다음 회차 편집기 data `sheetVerdict` 로 간다. 편집본에는 넣지 않는다
# (2026-11-12 시안 보드 답 5-6 · Q1 (가), 2026-11-20 사용자 결정 Q3).
SHEET_VERDICT_KEY = "space_sheet_verdict_v1"
# 「공식으로 바꾸기」·「최신 rM 불러오기」 실패 글 — 저장 오류와 따로 둔다(저장 안 한 상자가
# 「배치를 저장하지 못했습니다」 머리로 꺼내 보이지 않게). 잠금 줄 자리에 한 번 보이고 버린다
# (`flash`).
SWITCH_ERROR_KEY = "space_scenario_switch_error"
SAVE_BUTTON_KEY = "space_layout_save"
DISCARD_BUTTON_KEY = "space_layout_discard"
DISCARD_FAB_BUTTON_KEY = "space_layout_discard_fab"
# 잠긴 「최신 rM 불러오기」 · 「공식으로 바꾸기」 풍선 머리 — 곁 체크가 푼다는 말이다.
DISCARD_CHECK_HELP = "「변경을 버리고 불러오기」 를 체크하면 풀립니다."
# 저장 안 한 배치 상자의 「버리기」 팝오버와 「바뀐 호기 n건」 펼침. 위 Space 알림·저장 오류가
# 생기고 사라지거나 라벨의 건수가 바뀌어도 같은 블록으로 남게 key 로 고정한다(AGENTS 9장 「조건부
# 알림」 — 알림 다음 회차에 key 없는 팝오버가 저절로 닫혔다).
DISCARD_POPOVER_KEY = "space_layout_discard_popover"
CHANGES_EXPANDER_KEY = "space_layout_changes_expander"
# 저장 안 한 배치 상자와 그 머리 줄(건수 · 「변경 내용」 · 「배치 저장」 · 「버리기」), 메모 · 바뀐
# 호기 · 이름 바꿈을 담은 머리 줄 안 팝오버. 상자는 배치 편집 중 늘 서서 자리를 잡아 둔다(설계 규칙
# UI-PRF-03) — 안쪽 여백을 줄여 도면 쪽 높이를 남긴다.
UNSAVED_PANEL_KEY = "space_unsaved_layout_panel"
UNSAVED_HEAD_KEY = "space_unsaved_layout_head"
DETAILS_POPOVER_KEY = "space_layout_details_popover"
DETAILS_FIELDS_KEY = f"{ESC_COMMIT_PREFIX}space_layout_details"
UNSAVED_PANEL_STYLE = f"<style>.st-key-{UNSAVED_PANEL_KEY}{{padding:0.375rem 0.75rem}}</style>"
DETAILS_LABEL = "변경 내용"
DETAILS_ICON = ":material/notes:"
# 팝오버 칸은 안 내용 폭을 따른다 — 없으면 280px 로 서서 바뀐 호기 표 칸이 잘린다.
DETAILS_WIDTH = 640
DETAILS_HELP = "변경 메모 · 저장자를 적고 바뀐 호기 · 이름 바꿈 목록을 봅니다."
DETAILS_NONE_HELP = "FAB 전체 배치만 바뀌어 메모가 남을 리비전을 만들지 않습니다."
# 저장할 배치 변경이 없는 회차의 머리 줄 — 저장 안 한 설비 마스터 · 곁표 편집이 있어도 맞는 말이게
# 「배치」 로 좁혀 적는다(머리 띠 · 사이드바의 미저장 표지와 어긋나지 않게). 두 팝오버 key 는 저장할
# 변경이 있는 줄과 따로다 — 같은 key 면 브라우저가 같은 팝오버로 이어 「모두 버리기」 뒤 잠긴 채 빈
# 상자로 열려 남는다(AGENTS 9장 — 작업을 마친 팝오버는 key 로 닫는다).
IDLE_MARK = ":material/edit_note: 저장할 배치 변경 없음"
IDLE_DETAILS_POPOVER_KEY = "space_layout_idle_details_popover"
IDLE_DISCARD_POPOVER_KEY = "space_layout_idle_discard_popover"
IDLE_DETAILS_HELP = "적용한 배치 변경이 없습니다."
IDLE_SAVE_HELP = "적용한 배치 변경이 없습니다 — 편집기에서 「적용」 을 누르면 저장할 수 있습니다."
IDLE_DISCARD_HELP = "버릴 배치 변경이 없습니다."
# 설비 샘플 화면에서 FAB 대기분 저장을 막은 까닭(상자 안내와 단추 풍선).
SAMPLE_SAVE_BLOCKED = (
    "설비 합성 샘플을 보는 동안에는 FAB 전체 배치를 저장할 수 없습니다 — 샘플 스위치를 끄면 "
    "저장할 수 있습니다."
)
# 배치 저장의 저장자 칸(`equipment_save_fields`). 가용설비 설비 마스터의 칸과 key 를 가른다.
SPACE_SAVE_FIELDS_PREFIX = "space_layout_save_fields"
# 가정 설비 시나리오에서 FAB 전체 배치 자리의 「공식으로 바꾸기」(G5 — FAB 은 공식에서만 고친다).
SWITCH_TO_OFFICIAL_KEY = "space_switch_to_official"
# 층 배치 편집이 잠긴 회차(남이 그 시나리오에 다른 배치를 저장·가정이던 때 리비전)의 「최신 rM
# 불러오기」, 꺼진 「배치 편집」 토글, 저장 안 한 상자의 「배치 변경만 버리기」.
LOAD_LATEST_KEY = "space_load_latest"
# 사이드바 「Space 도면」 상자의 표지 — 자리에는 한 마디, 까닭 · 저장되는 곳은 그 풍선이다(설계 규칙
# UI-INP-07 · UI-TXT-01).
LAYOUT_LOCK_MARK = ":material/lock: 배치 잠김"
FAST_FORWARD_MARK = ":material/fast_forward: 최신 일정에 저장"
# 「배치 저장」 의 낡은 세션 거절 곁 「최신 rN 불러오기(변경 버림)」.
SAVE_LOAD_LATEST_KEY = "space_save_load_latest"
LOCKED_EDIT_TOGGLE_KEY = "space_layout_edit_mode_locked"
# 설비 저장본이 없는 층(편집본이 서지 않는다)의 꺼진 「배치 편집」 풍선 — 샘플 화면 · 호기 없음.
SAMPLE_LAYOUT_LOCK = "샘플 데이터를 보는 중에는 배치를 고치지 않습니다."
NO_FLEET_LAYOUT_LOCK = "설비 마스터를 저장한 뒤 배치를 편집합니다."
DISCARD_LAYOUT_BUTTON_KEY = "space_layout_discard_layout"
# 「최신 rM 불러오기」 잠금에서 배치 변경만 남았으면 「배치 변경만 버리기」 곁에 서는 한 단계 단추.
DISCARD_AND_LOAD_LATEST_KEY = "space_layout_discard_and_load_latest"
# 도면 「색 기준」(공정구분 | 투자Capa | 필요 단축)과 그 기준의 그룹 체크(2026-10-16 사용자 결정).
# 체크 key 는 `space_color_<line|capa>_<그룹>` 이다 — 기준마다 따로라 기준을 바꿔도 다른 쪽 체크가
# 남는다. 필요 단축은 그룹이 없다(2026-10-24 — 색은 단축 일수 구간). 칸 이름은 사이드바가 먼저 읽어
# `navigation` 에 있다(그 값이 필요 단축일 때만 시나리오·조회기간 줄이 선다).
COLOR_BASIS_KEY = SPACE_COLOR_BASIS_KEY
_COLOR_KEY_PARTS = {COLOR_BASIS_LINE_TYPE: "line", COLOR_BASIS_CAPA: "capa"}
# 세션 기준일(T). 층 상세 도면 맨 위의 페이더를 놓을 때·FAB 의 「오늘로」가 바꾼다(2026-10-16
# 사용자 결정). 세션에 든 날짜는 범위 안으로 맞춰 쓰고, 값이 없는 세션은 늘 오늘이다.
# `space_status_stage_filter` 키는 읽지 않는다.
SPACE_AS_OF_KEY = "space_status_as_of"
# 층 상세 도면에서 누른 호기(동, 층, 설비명) — 색 기준 「필요 단축」 칸의 누른 호기 상세가 쓴다.
# 뷰어의 `on_pick_change` 콜백이 쓰고, 뷰어는 그 보기를 켠 동안만 보낸다(`pick_to_server` — 고른
# 호기의 칸은 도면 위 「호기 정보」 창이 브라우저 안에서 보인다, 2026-11-03 사용자 요청). 그 보기가
# 꺼진 층 보기·배치 편집 회차와 연 층이 바뀐 회차(다른 층·FAB)에 풀린다.
SPACE_PICKED_KEY = "space_status_picked_unit"
# 「공식과 견주기」(설계 8-3) — 사이드바 「Space 도면」 상자에 늘 선다. 해당 없는 회차(공식
# 배치·호기 차이 없음·배치 편집 중·샘플)에는 다른 key 의 끈 채 잠근 토글을 같은 자리에 세운다 —
# 조건부로 생겼다 사라지면 상자 줄이 흔들린다(검토 L11). 켠 값은 세션에 남는다(층·화면을
# 옮겨도).
COMPARE_KEY = "space_compare_official_v1"
COMPARE_LOCKED_KEY = "space_compare_official_locked_v1"
COMPARE_LABEL = "공식과 견주기"
COMPARE_HELP = (
    "옮긴 호기의 공식 자리를 점선으로 그립니다 — 같은 층 안에서 옮겼으면 가는 선으로 잇고, 다른 "
    "층으로 보냈거나 다른 층에서 왔으면 꼬리표를 답니다. FAB 전체에서는 층 목록에 「공식과 다름」 "
    "칸과 층 블록 풍선 한 줄이 섭니다. 도면 요소·Main 설비명 위치 차이는 가정 배치 알림(알림창 · "
    "Alarm)의 수로만 봅니다."
)
# 「반입 일정」(2026-11-12 Space 보드 답 1-1 ~ 1-6) — 견주기 바로 아래 토글. 층 보기에서 반입
# 전(점선 테) 호기에 반입 일정을 쓴다(epoch 밖 — 켜고 꺼도 도면을 다시 마운트하지 않는다). 처음은
# 끔이고 켠 값은 세션에 남는다. 층 배치 편집 중과 FAB 전체(호기 상자가 없다)에는 다른 key 의 끈 채
# 잠근 토글을 같은 자리에 세운다 — 세션 값은 그대로라 편집을 끄거나 층으로 가면 돌아온다.
ARRIVAL_KEY = "space_arrival_dates_v1"
ARRIVAL_LOCKED_KEY = "space_arrival_dates_locked_v1"
ARRIVAL_LABEL = "반입 일정"
ARRIVAL_HELP = "층 도면의 반입 전 호기에 반입 일정을 씁니다."
ARRIVAL_EDIT_LOCK = "배치 편집 중에는 쓰지 않습니다."
ARRIVAL_FAB_LOCK = "층 도면에서 씁니다."
# 비활성 층을 연 회차의 표지(「비활성 층 · 사유」) 풍선 — 빠지는 곳과 다시 켜는 곳.
INACTIVE_FLOOR_HELP = (
    "FAB 도면·층 바로 가기·「다른 층으로 보내기」에서 빠집니다. 호기는 그대로이고 FAB 전체 층 목록 "
    "표의 「사용 편집」에서 다시 켭니다."
)
COMPARE_COLUMN = "공식과 다름"
COMPARE_COLUMN_HELP = (
    "이 층에서 나갔거나 들어왔거나 이 층 안에서 옮긴, 공식과 자리가 다른 설비 수입니다(Main 설비로 "
    "묶은 모듈은 합쳐 1대, 이 설비 시나리오에 일정이 없는 호기는 세지 않음)."
)


def color_group_key(basis: str, group: str) -> str:
    """색 기준 그룹 체크박스의 위젯 key."""
    return f"space_color_{_COLOR_KEY_PARTS[basis]}_{group}"


def _set_space_as_of(chosen: date) -> None:
    """페이더·「오늘로」의 기준일 콜백(`on_asOf_change`). 본문보다 먼저 돌아 그 회차의 범례·
    요약·「호기 정보」 창이 새 기준일이다. 범위 밖이면 가까운 끝으로 맞춘다."""
    st.session_state[SPACE_AS_OF_KEY] = clamp_as_of(chosen, date.today())


def _pick_unit(key: FloorKey, unit_id: str | None) -> None:
    """층 상세 뷰어의 호기 누르기 콜백(`on_pick_change`). 누른 호기를 그 층과 함께 쥔다 — 필요
    단축 칸이 그 호기 상세를 보인다. None(도면 요소·빈 곳·Esc)이면 푼다."""
    if unit_id is None:
        st.session_state.pop(SPACE_PICKED_KEY, None)
    else:
        st.session_state[SPACE_PICKED_KEY] = (key[0], key[1], unit_id)
        note_unit_pick()


def _picked_unit(key: FloorKey) -> str | None:
    """이 층에서 누른 호기의 설비명. 다른 층에서 누른 값이면 지우고 None 이다(층을 바꾸면
    풀린다)."""
    stored = st.session_state.get(SPACE_PICKED_KEY)
    if (
        isinstance(stored, tuple)
        and len(stored) == 3
        and (stored[0], stored[1]) == key
        and isinstance(stored[2], str)
        and stored[2]
    ):
        return stored[2]
    st.session_state.pop(SPACE_PICKED_KEY, None)
    return None


def _show_fab_overview() -> None:
    """FAB 전체로 돌아간다(콜백). 주소의 `floor` 인자만 지운다. 「설비 찾기」 맞춤 대상도 버린다."""
    st.session_state.pop(SELECTED_BUILDING_KEY, None)
    st.session_state.pop(SELECTED_FLOOR_KEY, None)
    UNIT_FOCUS.clear()
    if FLOOR_PARAM in st.query_params:
        del st.query_params[FLOOR_PARAM]


def _open_floor(key: FloorKey, *, discard: bool = False) -> None:
    """그 층을 연다. 블록 누르기·층 바로 가기·층 목록 표가 모두 이것을 **콜백**에서 부른다 — 콜백은
    본문보다 먼저 돌아 재실행 한 번으로 층 상세가 서고, 본문에서 `st.rerun()` 할 때처럼 아직 안 그린
    위젯 상태가 버려지지 않는다. 주소에는 `floor` 인자만 적는다(다른 인자는 그대로).

    층 목록의 `사용 편집` 초안이 있으면 버리겠다고 답한 열기(`discard` — 블록 누름의 브라우저 확인
    창 · 바로 가기 팝오버의 「변경을 버리고 열기」 체크)만 연다(2026-11-19 사용자 요청 — 묻지 않고
    온 열기는 초안을 두고 층 목록 알림 칸에 알린다, `floor_open_allowed`). 연 회차에는 초안을 여기서
    버린다 — 초안은 위젯 밖 칸이라 층을 열어도 남으므로, 답한 대로 버리고 페이지보다 먼저 도는
    `app.py` 의 탭 점·변경 칩·테마 단추 확인이 이 회차부터 걷히게 한다."""
    _floor_opened(key, discard=discard)


def _floor_opened(key: FloorKey, *, discard: bool) -> bool:
    """`_open_floor` 의 몸 — 열었으면 참이다(「설비 찾기」 는 연 층에만 맞춤 대상을 둔다). 앞 「설비
    찾기」 맞춤 대상은 버린다 — 다른 길로 연 층이 그것을 받지 않게."""
    if not floor_open_allowed(key, discard=discard):
        return False
    discard_floor_state_draft()
    UNIT_FOCUS.clear()
    st.session_state[SELECTED_BUILDING_KEY], st.session_state[SELECTED_FLOOR_KEY] = key
    if st.query_params.get(FLOOR_PARAM) != floor_param(key):
        st.query_params[FLOOR_PARAM] = floor_param(key)
    return True


def _open_unless_inactive(inactive: frozenset[FloorKey], key: FloorKey, discard: bool) -> None:
    """FAB 도면 블록 누르기(뷰어·편집기 [열기])의 서버 쪽 거름 — 그린 회차의 비활성 층이면
    아무것도 하지 않는다. 브라우저도 비활성 블록을 열지 않지만 옛 브라우저·같은 epoch 안의 경합
    대비 두 겹이다. 층 목록 표·층 바로 가기·주소는 이 거름을 지나지 않는다(비활성 층도 연다).
    `discard` 는 JS 가 층 열기 확인 창에 「확인」 을 받았는가다(`floor_open_confirm`)."""
    if key in inactive:
        return
    _open_floor(key, discard=discard)


def _jump_to_floor(widget_key: str, discard_key: str | None = None) -> None:
    """`층 바로 가기` 콜백. 층 사용 편집 초안이 있는 동안은 팝오버 안 「변경을 버리고 열기」
    체크(`discard_key`)가 켜진 고르기만 연다."""
    key = floor_from_label(st.session_state.get(widget_key))
    discard = discard_key is not None and SessionSlot(discard_key, bool).peek() is True
    if key is not None:
        _open_floor(key, discard=discard)


def _find_unit(
    widget_key: str,
    targets: Mapping[str, UnitSearchTarget],
    as_of_day: date,
    pick: bool,
    discard_key: str | None = None,
) -> None:
    """「설비 찾기」 콜백(FAB 전체). 그린 회차의 후보(`targets` — 설비명 → 층 · 자리, 연 층이 그릴
    날 `as_of_day` 로 가름)로 그 층을 연다(`_floor_opened` — 층 사용 초안 규칙은 바로 가기와 같다.
    비활성 층도 연다 — 배너가 말한다).
    실제로 열렸을 때만 다음을 둔다 — 도면에 선 호기면 맞춤 대상(`UNIT_FOCUS_KEY`)이고, 색 기준
    「필요 단축」 을 고른 회차(`pick`)면 필요 단축 칸의 고른 호기로도 쥔다(`_pick_unit` — 보기가
    서지 않으면 층 본문이 푼다). 도면에 서지 않은 호기면 알림창 한 마디이고(`_search_miss`), 그
    호기가 같은 층 도면에 형제가 선 모듈이면 맞춤 대상은 그 형제다(묶음으로 맞춘다). 고르기 칸은 늘
    비운다 — 같은 설비를 다시 골라도 움직이게(열기를 거절한 회차도)."""
    search = SessionSlot(widget_key, object)
    name = search.peek()
    search.set(None)
    if not isinstance(name, str) or name not in targets:
        return
    target = targets[name]
    discard = discard_key is not None and SessionSlot(discard_key, bool).peek() is True
    if not _floor_opened(target.floor, discard=discard):
        return
    if target.place != SEARCH_PLACED:
        _queue_space_flash(_search_miss(name, target, as_of_day), kind="info")
    # 도면에 선 호기 — 그 호기, 도면에 서지 않은 모듈 — 같은 층 도면에 선 형제(그 묶음으로 맞춘다).
    unit = name if target.place == SEARCH_PLACED else target.lead
    if unit is None:
        return
    UNIT_FOCUS.set((*target.floor, unit, uuid.uuid4().hex))
    if pick:
        _pick_unit(target.floor, unit)


def _search_miss(name: str, target: UnitSearchTarget, as_of_day: date) -> str:
    """「설비 찾기」 로 연 층 도면에 그 호기가 없는 까닭 한 마디(알림창 · Alarm — 무엇을 ·
    어디서). 까닭은 이름 · 층 바로 뒤이고 Main 설비 이름은 맨 끝 괄호다 — 알림창 짧은 글이 60자에서
    말줄임해도(`alerts.short_text`) 까닭과 「묶음으로 맞춤」 이 남는다. 낱말은 FAB 요약 · Guide 와
    같다(「레이아웃표시 N」 뜻은 Guide)."""
    where = floor_label(target.floor)
    if target.place == SEARCH_UNPLACED:
        why = "미배치(좌표 없음)"
    elif target.place == SEARCH_EXCLUDED:
        why = "레이아웃 제외"
    elif target.place == SEARCH_EXITED:
        why = f"{as_of_day.isoformat()}에 반출/이설 마침"
    else:
        why = "도면에 없음"
    tail = (
        f" · 묶음으로 맞춤(Main 설비 {quoted(target.group)})"
        if target.group is not None and target.lead is not None
        else ""
    )
    return f"{quoted(name)} {where} · {why}{tail}"


def _search_hidden(key: FloorKey, as_of_day: date, unit: str, covered: bool) -> None:
    """층 도면 `focusHidden` 콜백 — 「설비 찾기」 로 맞출 호기가 그 날 도면에 숨어(겹친 반입 예정 —
    파이썬은 겹침을 모른다) 브라우저가 고르지도 맞추지도 않았다. 알림창 · Alarm 안내 한 마디다."""
    why = "겹쳐 숨긴 반입 예정" if covered else "도면에 보이지 않음"
    _queue_space_flash(
        f"{quoted(unit)} {floor_label(key)} · {as_of_day.isoformat()}에 {why}", kind="info"
    )


def _print_note(key: FloorKey, payload: Mapping[str, Any]) -> None:
    """층 도면 `printNote` 콜백 — 레이아웃 인쇄가 최소 글자로 들어가지 않은 설비명을 빼고
    찍었거나 인쇄 문서를 짓지 못했다. 알림창 · Alarm 한 마디다(글은 `print_note_text`)."""
    text = print_note_text(key, payload)
    if text:
        _queue_space_flash(text, kind="error" if payload.get("failed") is True else "info")


def _take_unit_focus(key: FloorKey) -> dict[str, str] | None:
    """「설비 찾기」 가 둔 이 층의 맞춤 대상을 꺼내고 비운다 — 층 상세를 그리는 회차마다 부르고,
    값은 그 층 도면 data `focus` 로 한 번만 간다. 다른 층의 값 · 깨진 값은 버리고 None 이다."""
    stored = UNIT_FOCUS.peek()
    UNIT_FOCUS.clear()
    if (
        isinstance(stored, tuple)
        and len(stored) == 4
        and (stored[0], stored[1]) == key
        and all(isinstance(part, str) and part for part in stored[2:])
    ):
        return {"id": stored[2], "token": stored[3]}
    return None


def _compare_lock_reason(editing: bool) -> str | None:
    """「공식과 견주기」 를 켤 수 없는 까닭(켤 수 있으면 None). 견줄 것은 그리는 스냅샷의 호기
    차이다(배치 알림 `EQ-13` 과 같은 재료 — 역할이 아니라 그리는 한 벌로 정한다)."""
    if using_sample_equipment:
        return "샘플 데이터에는 공식과 견줄 배치가 없습니다."
    if equipment_session.unmerged or latest_snapshot is None:
        return "일정 없이 연 세션이라 공식과 견줄 배치가 없습니다."
    if not latest_snapshot.layout_official_places:
        if equipment_session.is_assumption:
            return "이 설비 시나리오의 호기 배치는 공식과 같습니다."
        return "공식 배치를 보는 중입니다 — 가정 설비 시나리오를 고르면 공식과 견줍니다."
    if editing:
        return "배치 편집 중에는 견주지 않습니다 — 편집을 끄면 다시 켤 수 있습니다."
    return None


def _units(value: float) -> str:
    return f"{format_unit_count(value)}대"


SPACE_CARD_LABEL = "Space 조건"
# 공정소분류는 조회 조건 패널의 공용 공정 칸이다(2026-11-08 사용자 답 P1 —
# `components/process_field.py`). 이 이름은 다른 화면 칩 · 이름 줄의 출처(「Space 에서」)다. 글자는
# 원본 공정소분류다(2026-10-24 D10 · D11 — 다른 화면의 표시명과 다를 수 있다). 도구 줄 요약 맨 앞
# 표지(`_filter_mark`)의 뜻은 Guide 다.
SHARED_PROCESS_SCREEN = "Space"
# 배치 편집 토글 도움말 끝 — 켜기 전에 필요 단축 보기가 쉰다는 것을 알 수 있게(결정 D7·명세 4-4).
LAYER_REST_HELP = (
    "색 기준이 「필요 단축」 이면 편집하는 동안 그 보기를 쉬고, 편집을 끄면 다시 보입니다."
)
SPACE_CARD_NAME = "space"
# 호기가 없고 샘플도 끈 화면의 `Space 조건` 카드 값 한 마디(`NO_UNITS_MARK`) 풍선 — 하는 법과 호기
# 없이도 FAB 전체 배치는 고친다는 것을 자리 글 대신 여기에 둔다(설계 규칙 UI-TXT-03 · UI-TXT-04).
SPACE_NO_UNITS_HELP = (
    f"{NO_UNITS_HELP} 호기가 없어도 본문의 S.PKG FAB 전체 배치(층 블록·영역·글자)는 고치고 "
    "저장할 수 있습니다."
)
# 사이드바 「Space 도면」 상자(2026-11-03 사용자 요청 — 레이아웃 위 요소 넷을 사이드바 조회 조건
# 상자 꼴로). 조회 조건 패널 바로 밑 · `Space 조건` 카드 위에 이 화면을 볼 때만
# 선다(`sidebar_status.PAGE_BOX_PREFIX`).
SPACE_BOX_NAME = "space"
SPACE_BOX_TITLE = "Space 도면"


def _render_layer_rest_caption(*, pinned_today: bool = False) -> None:
    """필요 단축 보기가 배치 편집 중 쉰다는 한 줄(결정 D7·명세 4-4). 한 화면에 한 번만 적는다 — 층
    상세는 편집기 위(`_render_layout_editor`), FAB 편집은 편집기 캡션이 없어 본문 조작 줄이 적는다.
    `pinned_today` 면 보기는 오늘 기준이었다고 덧붙인다(편집기는 세션 기준일이다)."""
    # 자리에는 표지 한 마디, 동작 원리는 풍선이다(설계 규칙 UI-TXT-01 · UI-TXT-04).
    st.caption(
        ":material/pause_circle: 필요 단축 보기 쉼",
        help=(
            "배치 편집 중에는 필요 단축 보기를 쉽니다 — 편집을 끄면 다시 보입니다"
            + (" (필요 단축 보기는 오늘 기준이었습니다)." if pinned_today else ".")
        ),
        width="stretch",
    )


today = date.today()
# 필요 단축 보기의 「필요 단축 일정에서 이 공정 보기」 대기 — 본문 맨 앞에서 옮긴다(콜백 안
# switch_page 금지).
switch_to_queued_shortening()
try:
    equipment_database_path = str(EQUIPMENT_DUCKDB_PATH.resolve())
    # 사이드바에서 고른 설비 시나리오(새 세션은 공식)의 배치를 그린다(설비 시나리오 2단계 LY3) —
    # 세션 쌍(공통 최신, 고른 일정 리비전)을 합친 스냅샷 하나다. 가정 설비 시나리오면 그 리비전의
    # 배치 차이가 얹혀 있다. 상태 색·일정 없음·층 목록 대수·FAB 블록 대수도 모두 세션 쌍이다.
    equipment_session = resolve_equipment_session(equipment_database_path)
    latest_snapshot = equipment_session.snapshot
    floor_canvases = load_floor_layout_canvases(equipment_database_path)
    # 저장된 FAB 전체 도면(캔버스 행, 요소). 요소가 없으면 기본 배치를 그린다.
    fab_profile, fab_stored_marks = load_fab_layout(equipment_database_path)
    # 동·층 사용 상태(설비 0029, 공용 현행값 — 설비 시나리오와 무관). 비활성 층은 층 목록 표 맨
    # 아래로 내려가고 FAB 도면에서 회색 빗금으로 흐려지며, 층 고르기(바로 가기·「다른 층으로
    # 보내기」)에서 빠진다. 샘플 fleet 화면에서도 저장된 상태를 그대로 그린다.
    floor_states = load_floor_states(equipment_database_path)
    inactive_floors = floor_states.inactive
    # 필요 단축 보기가 계획에 넘길 계산 세 표 — 샘플로 덮기 **전**의 것이다(필요 단축 일정과 같은
    # 길로 `shortening_frames` 가 샘플 세 표를 다시 낸다 — 같은 계획 키).
    shortening_saved: Frames = (
        latest_snapshot.calculation_frames()
        if latest_snapshot is not None
        else (empty_equipment_baseline(), empty_equipment_master(), empty_downtime_schedule())
    )
    if latest_snapshot is None or latest_snapshot.equipment.empty:
        equipment = sample_equipment_master(anchor_date=today)
        downtime = sample_downtime_schedule(anchor_date=today)
        using_sample_equipment = True
    else:
        # 이 설비 시나리오에 일정이 없는 호기는 그리지 않는다(G2 — 계산 프레임 — 상태 알림 `EQ-04`).
        _, equipment, downtime = latest_snapshot.calculation_frames()
        using_sample_equipment = False
    # 배치 알림(`EQ-13`)의 도면 요소·Main 설비명 위치 실효 차이(가정 리비전만 질의한다).
    floor_differences = floor_layout_differences(equipment_database_path, equipment_session)
except BOOTSTRAP_ERRORS as exc:
    message = "Space 설비 데이터를 준비하지 못했습니다: " + bootstrap_error_message(
        exc, database_paths=(EQUIPMENT_DUCKDB_PATH,)
    )
    render_data_error(
        message, code="EQ-10", text="Space 설비 데이터를 준비하지 못했습니다(설비 DB)"
    )
    st.stop()

# 필요 단축 일정 「도면에서 보기」 로 온 회차 — 색 기준·목표·공정 칩·층을 한 번 받고 주소 인자를
# 거둔다. 그 층은 세션 층을 덮는다(링크만 예외). 받았으면 회차를 한 번 더 돈다 —
# 사이드바(시나리오·조회기간 줄)는 페이지보다 먼저 그려져 이 회차에는 옛 색 기준으로 섰다. 아직 그린
# 편집기가 없는 자리다.
if consume_layer_link(
    basis_key=COLOR_BASIS_KEY,
    location_keys=(SELECTED_BUILDING_KEY, SELECTED_FLOOR_KEY),
    floor_param_name=FLOOR_PARAM,
    clear_keys=(SPACE_PICKED_KEY,),
    edit_keys=(EDIT_MODE_KEY, FAB_EDIT_MODE_KEY),
    inactive=frozenset(inactive_floors),
    filter_values=shared_process.values(),
):
    st.rerun()

valid_location_pairs = set(FLOOR_KEYS)
# 연 층: 세션이 먼저다. 세션에 층이 없을 때만 주소(`?floor=`)를 읽는다 — 새로고침·주소로 들어온 첫
# 회차가 그 층을 연다. 잘못된 값은 조용히 FAB 이고 그 인자만 지운다. 세션에 층이 있는데 주소가
# 다르면 주소를 세션에 맞춘다.
selected: FloorKey | None = None
session_building = st.session_state.get(SELECTED_BUILDING_KEY)
session_floor = st.session_state.get(SELECTED_FLOOR_KEY)
if (
    isinstance(session_building, str)
    and isinstance(session_floor, str)
    and (session_building, session_floor) in valid_location_pairs
):
    selected = (session_building, session_floor)
    if st.query_params.get(FLOOR_PARAM) != floor_param(selected):
        st.query_params[FLOOR_PARAM] = floor_param(selected)
else:
    st.session_state.pop(SELECTED_BUILDING_KEY, None)
    st.session_state.pop(SELECTED_FLOOR_KEY, None)
    if FLOOR_PARAM in st.query_params:
        selected = floor_from_param(st.query_params.get(FLOOR_PARAM))
        if selected is None:
            del st.query_params[FLOOR_PARAM]
        else:
            st.session_state[SELECTED_BUILDING_KEY], st.session_state[SELECTED_FLOOR_KEY] = selected

# 본문 머리에는 적용 이력 줄을 두지 않는다 — 배치도가 쓸 자리다
# (2026-10-01 사용자 결정). 사이드바 메뉴 이름은 그대로다.
render_page_header("Space 현황", show_status=False)
render_page_guide("space_status", title="Space 현황", howto="space_status")
# 저장 알림·버림 알림은 늘 서 있는 한 칸 안에 그린다 — 알림이 생기고 사라질 때 아래 key 있는
# 묶음의 자리가 밀리면 `st.rerun()` 으로 끊긴 회차의 사본이 남는다(가용설비 현황과 같은 까닭).
notices = st.container()
with notices:
    render_flash(SPACE_FLASH_KEY)
    # 설비 DB 가 이 코드보다 새 버전이면(예전 배포로 되돌린 상태) 경고 한 줄. 막지 않는다.
    render_schema_ahead_warning(get_equipment_repository(equipment_database_path).schema_ahead)
    render_legacy_trace_warning(equipment_session)
    # 화면 고정(편집기 도구 줄 「화면 고정」)의 페이지 서식 — `<html data-space-lock>` 을 읽는 규칙.
    # 스타일만 든 `st.html` 이라 자리를 차지하지 않고, 다른 화면으로 가면 사라져 고정이
    # 풀린다(AGENTS 9장).
    st.html(space_lock_style())
    st.html(UNSAVED_PANEL_STYLE)
# 편집본은 실제 저장본이 있을 때만 세운다 — 합성 데모 fleet 을 편집본에 섞으면 첫 실제 저장이
# 막힌다. 가용설비 설비 마스터와 **같은 편집본**이고 세션 토큰 하나라 어느 화면을 먼저 열어도 같다.
buffer_frames: Frames | None = None
if not using_sample_equipment and latest_snapshot is not None:
    # 세션 이동이 앱 머리가 센 편집을 버렸으면 그것도 넘긴다(그 회차에 한 번 다시 돈다).
    buffer_frames = ensure_equipment_drafts(
        latest_snapshot, head_dropped=equipment_session.head_dropped
    )
    # 이 화면에는 설비 마스터 제출이 없지만 표시를 여기서 읽어 버린다 — 남기면 가용설비 현황의 다음
    # 회차가 정상 제출까지 막는다.
    pop_drafts_replaced()
    # 남의 저장에 진 「배치 저장」 거부는 머리를 다시 그리려 다시 도는 회차가 그린다(그 회차 끝).
    hold_until_head_rerun(SAVE_ERROR_KEY)
    with notices:
        render_reopen_notices()
# 사이드바 「설비 시나리오」 줄 — 고를 수 있는 줄(팝업은 「불러오기」 만 — 배치 저장은 본문 상자).
# 편집본을 세운 **뒤에** 그린다 — 남의 저장으로 편집본을 버린 회차에 배지·머리 띠 꼬리가 「미저장
# 변경」 을 한 회차 늦게 말하지 않게(가용설비 현황·필요 단축 일정과 같은 차례).
render_equipment_scenario_row(equipment_session)
# 사이드바 「Space 도면」 상자의 자리 — 지금 세우고(조건 카드보다 먼저 — 사이드바는 부른 차례로
# 선다) 안은 아래 「상자 채우기」 가 채운다. 상자에는 조작(자리 · 도면 · 견주기)만 둔다.
# 테두리는 조회 조건 패널 · 설정 상자와 같은 1px 선이다(`border=True` — 패널과 같은 꼴).
space_box = st.sidebar.container(border=True, key=page_box_key(SPACE_BOX_NAME))
# 상자 끝에 서던 상태 문장(배치 줄 「가정 배치 · 공식과 다른 호기 n대 · …」 · 모듈 구성이
# 바뀐 묶음 · 지운 호기의 차이 · 일정 없는 호기)은 상태 알림이다(화면에 상태 문장을 달지 않는다 —
# 설계 규칙 UI-TXT-01 · UI-NTF-02). 내용이 바뀔 때만 알림창이 뜨고 Alarm 에 쌓이며, 없어지면 해소
# 줄이 선다 — 그래서 조건이 없는 회차에도 넷 모두 늘 같은 자리에서 부른다(표지 자리 수가 회차마다
# 같다). 배치 알림 셋은 `report_layout_notices`(범위는 세션의 (공통 대장, 일정) 리비전 쌍)다. 일정
# 없는 호기는 가용설비 현황과 같은 조건이라 같은 함수(`report_unscheduled_units` — `EQ-04`, 설비명
# 목록, 「그 화면으로」 는 고칠 자리인 가용설비 현황 › 설비 마스터)로 낸다 — 화면을 옮겨도 다시
# 뜨지 않는다.
unscheduled_units = (
    sorted(latest_snapshot.unscheduled_units)
    if latest_snapshot is not None and not using_sample_equipment
    else []
)
with notices:
    report_layout_notices(
        equipment_session,
        []
        if using_sample_equipment
        else space_layout_notices(equipment_session, floor_differences),
    )
    report_unscheduled_units(equipment_session, unscheduled_units)
    # 저장된 캔버스 밖 호기(전 층 — 고른 층에 기대지 않는다). 조건이 없어도 늘 부른다. 저장 검증이
    # 보는 표 전체를 넘긴다 — 이 시나리오에 일정 없는 호기도 저장을 막는다.
    report_canvas_outside(
        equipment_session,
        get_floors_outside_canvas(latest_snapshot.token, latest_snapshot.equipment, floor_canvases)
        if latest_snapshot is not None and not using_sample_equipment
        else {},
        floor_canvases,
    )
# 편집 권한(설계 8-4 — 설비 마스터 탭 배치 칸과 같은 판정). 찍힌 역할은 편집본을 세운 뒤에 읽는다
# (새 토큰이면 지워진다).
# 설비 · Space 저장(관리자부터 — 2026-11-18 접속 등급)을 못 하는 화면 등급이면 배치 편집 · 층 사용
# 편집 · FAB 편집이 모두 꺼진 꼴이다(잠김 표지 없이 숨김 — 설계 규칙 UI-INP-07 예외).
can_edit_layout = sso_identity.viewer_can("equipment.save")
edit_mode = space_edit_mode(
    equipment_session, stamped_role=live_layout_role(), can_edit=can_edit_layout
)
# 층 배치 편집(호기·도면 요소·Main 설비명 위치)을 열 수 있는가. 잠긴 회차에도 편집본은 그대로다 —
# 잠기기 전에 쌓은 변경은 저장 안 한 상자가 말한다(「배치 변경만 버리기」).
editable = buffer_frames is not None and edit_mode.layout_editable
# 설비 샘플 화면(설비 마스터가 비어 샘플 스위치를 켠 상태)인가. 이때는 FAB 편집도 끈다 — 합성 fleet
# 위에서 고친 FAB 가 실제 저장소에 들어간다(2026-10-03 사용자 결정 2).
showing_sample = False
# 호기가 없고 샘플을 끈 상태. 조건 카드에 값 한 마디만 두고, 빈 fleet 으로 FAB·층 목록을 그린다 —
# FAB 배치는 설비 리비전과 무관한 현행값이라 설비 저장본이 없어도 고치고 저장한다(결정 2).
no_fleet = False
if using_sample_equipment:
    # 스위치는 설비 마스터가 비었을 때만 뜻이 있다. 실데이터가 있으면 끌 것이 없다. 켜면 스위치의
    # 「합성 샘플」 배지가 데모 fleet 임을 말한다 — 같은 말을 자리에 한 줄 더 적지 않는다.
    if render_sample_switch(key="space_sample_switch", source="설비 운영 DB"):
        showing_sample = True
    else:
        no_fleet = True
        # 카드를 세우고 값 한 마디(「조회할 호기 없음」)와 풍선을 둔다. 카드 없이 지나가면 사이드바
        # CSS 가 홀로 남은 「조회 조건」 제목까지 감춰 이 화면의 조건 자리가 통째로 사라진다.
        # 가용설비 현황 · 필요 단축 일정의 같은 자리와 같은 모양이다.
        with condition_card(SPACE_CARD_LABEL, name=SPACE_CARD_NAME):
            st.caption(NO_UNITS_MARK, help=SPACE_NO_UNITS_HELP)
        render_pending_source(
            subject="Space 현황",
            source="설비 운영 DB",
            expects=(
                "호기별 **동 · 층 · X좌표 · Y좌표 · Xsize · Ysize** — 배치도의 사각형 하나가 "
                "이 여섯 값입니다",
                "**레이아웃표시** 플래그 — 도면에 올릴 호기를 가릅니다",
                "동·층별 캔버스 치수",
                "생애주기 상태를 만드는 일정 여섯 개와 비가동 일정",
            ),
        )
        equipment = empty_equipment_master()
        downtime = empty_downtime_schedule()
# FAB 전체 배치 편집은 공식 설비 시나리오에서만(G5 — 건물은 가정 시나리오가 없다). FAB 대기분 저장은
# 어느 세션에서나 된다(대기분은 공식 세션에서만 생기고 FAB 은 시나리오 없는 공용 값이다 — 설계 8-5).
# 샘플 화면에서는 둘 다 막는다.
fab_editable = not showing_sample and edit_mode.fab
fab_save_blocked = showing_sample
# 층 사용 편집 초안은 위젯 밖 칸이라 다른 화면에 다녀와도 남는다(2026-11-19 보드 m19-e2e-space-leave
# (나)). FAB 회차마다 층 목록 · 층 바로 가기를 그리기 전에 되살아난 초안을 거른다 — 더는 고칠 수
# 없게 됐거나(등급 · 가정 설비 시나리오 · 샘플 화면) 다녀온 사이 남이 저장했으면 버린다. 바뀐 층이
# 있던 초안을 버린 회차는 회차 끝에 그 수를 알림 칸에 담고 앱 머리(탭 점 · 변경 칩)를 새로 그리려 한
# 번 더 돈다(알림은 다시 돈 회차에 선다).
floor_dropped = (
    settle_floor_state_draft(
        floor_states,
        editable=not showing_sample and edit_mode.floor_state,
    )
    if selected is None
    else None
)

# 색 기준 「필요 단축」(2026-10-24 결정). 고른 회차(`layer_requested`)라도 배치 편집 중이면
# 쉰다(결정 D7 — 라디오 값은 그대로, 편집기는 공정구분 기본 색). 둘 다 위젯보다 먼저 세션에서
# 읽는다(`editing_requested` 와 같은 꼴). FAB 편집 토글은 `fab_editable` 이 거짓이면 아래가 값을
# 끄므로 그 조건도 함께 본다. 비활성 층 상세에서도 보기는 선다(층 사용 명세 8-2 — 배너 아래, 그
# 층에 남은 호기를 열어 보여 준다). 그 층에는 추가N 을 붙이지 않는다(새 호기를 들일 자리가 아니다).
layer_requested = st.session_state.get(COLOR_BASIS_KEY) == COLOR_BASIS_SHORTENING
# 호기가 없는 화면은 색 기준 라디오를 세우지 않는다 — 세션에 남은(또는 링크가 적은) 「필요 단축」
# 이면 사이드바가 시나리오·조회기간 줄을 세우는데 끌 길이 없다. 기본 값으로 적고 회차 끝에 한 번
# 더 돈다(그 회차의 위젯을 모두 그린 뒤 — `st.rerun()` 규칙).
sidebar_rows_stale = no_fleet and layer_requested
if sidebar_rows_stale:
    st.session_state[COLOR_BASIS_KEY] = COLOR_BASIS_LINE_TYPE
    layer_requested = False
layer_editing = (
    bool(st.session_state.get(EDIT_MODE_KEY, False)) and editable
    if selected is not None
    else bool(st.session_state.get(FAB_EDIT_MODE_KEY, False)) and fab_editable
)
layer_active = layer_requested and not no_fleet and not layer_editing

# 세션 기준일(T)은 페이더 범위(오늘 ±12개월) 안이다. 날이 지나 범위를 벗어난 값은 가까운 끝으로
# 맞춰 둔다. 값이 없으면(페이더를 아직 건드리지 않은 세션) 오늘이고 세션에 적지 않는다 — 날이
# 바뀌면 새 오늘을 따른다. 필요 단축 보기가 켠 회차는 오늘로 고정한다(결정 D2 — 계획이 오늘
# 기준이다). 세션 기준일은 지우지도 쓰지도 않는다 — 색 기준을 되돌리면 보던 날로 돌아온다.
as_of_bounds = as_of_range(today)
stored_as_of = st.session_state.get(SPACE_AS_OF_KEY)
as_of = today if layer_active else clamp_as_of(stored_as_of, today)
if not layer_active and stored_as_of is not None and stored_as_of != as_of:
    st.session_state[SPACE_AS_OF_KEY] = as_of
# 그리는 설비 마스터(스냅샷 계산 프레임)의 내용 지문 — 스냅샷 쌍 토큰마다 한 번(세션 메모). 기준일
# 페이더 · 색 기준 회차의 캐시 키가 39칸 표를 다시 해시하지 않게 넘긴다. 샘플 fleet · 빈 화면은
# 넘기지 않는다(그 함수가 낸다).
space_equipment_digest = (
    snapshot_digest(equipment, latest_snapshot, "calculation")
    if latest_snapshot is not None and not using_sample_equipment
    else None
)
all_status = get_space_equipment_status(
    equipment, downtime, as_of=as_of, equipment_digest=space_equipment_digest
)
# 필요 단축 보기의 「단축 없는 호기 흐리게」 값과 기준 달 한 줄 자리 — 둘 다 `Space 조건` 카드의
# 「색 기준」 밑이다(2026-11-09 사용자 검수 g05 — 도면 위 본문 줄 셋을 걷는다). 기준 달은 계획을
# 꺼낸 뒤 아래에서 그 자리에 채운다.
layer_dim = True
layer_basis_slot: DeltaGenerator | None = None
if no_fleet:
    # 고를 호기가 없어 조건 위젯을 세우지 않는다(카드에는 위의 까닭 한 줄).
    selected_processes: list[str] = []
    color_choice = default_color_choice()
else:
    # 조건은 사이드바다(2026-09-29 사용자 결정 — 색 기준은 조건 카드 `Space 조건`). 기준일은 층
    # 상세 도면 맨 위의 페이더이고, 단계 필터는 두지 않는다(2026-10-16 사용자 결정). 이 화면은
    # 배치·공간만 본다 — 기간별 단계 전환은 가용설비 현황 Main 의 「단계 전환」이다(2026-10-01
    # 사용자 결정).
    # 공정소분류는 조회 조건 패널의 공용 공정 칸이다(2026-11-08 사용자 답 P1) — 다른 화면에서 고른
    # 공정을 따라가고, 이 화면에 없는 공정이면 전체를 보인다 — 없는 공정은 값 칸 아이콘 · 머리 띠
    # 공정 칩 · 탭 표지가 말한다. 글자는 원본이다(labels 없음 — 2026-10-24 D10 · D11).
    selected_processes = render_process_filter(
        all_status["공정소분류"].dropna().drop_duplicates().tolist(),
        screen=SHARED_PROCESS_SCREEN,
    )
    with condition_card(SPACE_CARD_LABEL, name=SPACE_CARD_NAME):
        # 도면 색 기준은 하나만 고른다(2026-10-16 사용자 결정 — 질문 7). 고른 기준의 그룹마다
        # 체크(처음엔 모두 켬)이고, 체크한 그룹만 그 색이다. 바꾸면 도면은 같은 epoch 로 색만 다시
        # 칠한다(배율 유지).
        basis = st.radio(
            "색 기준",
            options=COLOR_BASES,
            horizontal=True,
            key=COLOR_BASIS_KEY,
            persist_state="session",
            help=(
                "도면 상자를 무엇으로 칠할지 고릅니다. 체크한 그룹만 그 색이고 나머지는 "
                "회색입니다. 보관(검정)·지연(빨강)은 체크와 상관없이 칠합니다(필요 단축에서는 "
                "칠하지 않습니다). 「필요 단축」 은 필요 단축 일정과 같은 계산 · 이 화면의 설비 "
                "시나리오 · 오늘 기준으로 Qual 을 당길 호기를 단축 일수 구간 색과 배지로 보입니다 "
                "— "
                "켠 동안 사이드바에 시나리오·조회기간 줄이 섭니다."
            ),
        )
        capa = (
            capa_groups(all_status[INVESTMENT_CAPA_COLUMN])
            if INVESTMENT_CAPA_COLUMN in all_status.columns
            else ()
        )
        basis_groups = color_basis_groups(basis, capa)
        if basis == COLOR_BASIS_SHORTENING:
            # 필요 단축은 그룹 체크가 없다 — 그 자리에 현재 일정 기준 전환(필요 단축 일정과 같은
            # 세션 칸 — 보드 답 Q03 (나)) · 흐리게 칸 · 기준 달 줄이 선다(배치 편집으로 쉬는
            # 회차에도 칸은 선다 — 고른 값은 편집을 끈 뒤 보기가 쓴다).
            render_basis_switch()
            layer_dim = render_dim_field()
            layer_basis_slot = st.container()
        enabled: set[str] = set()
        if basis == COLOR_BASIS_CAPA and not basis_groups:
            # 값 한 마디 + 풍선(설계 규칙 UI-TXT-04 — 숨은 데이터 안내는 표지 + 풍선).
            st.caption(
                "투자Capa 값 없음",
                help="숫자로 읽히는 투자Capa 값이 없어 모든 상자가 회색입니다.",
            )
        with st.container(horizontal=True, gap="small", key="space_color_groups"):
            for group in basis_groups:
                if st.checkbox(
                    group.replace("~", "\\~"),
                    value=True,
                    key=color_group_key(basis, group),
                    persist_state="session",
                ):
                    enabled.add(group)
        color_choice = ColorChoice(basis, capa, frozenset(enabled))
        # 체크박스 글자 앞의 그룹 색 견본(CSS — 라벨에는 색 칸을 넣을 수 없다).
        st.html(
            color_check_style(
                [
                    (color_group_key(basis, style.label), style.fill)
                    for style in color_choice.styles()
                ]
            )
        )

# 그리는 색 기준 하나 — 필요 단축을 골랐는데 쉬는 회차(배치 편집 중·호기 없음)는 공정구분 기본
# 색이다. 편집기 채우기와 머리 줄 범례가 같이 쓴다(범례만 빈 「그 밖」 으로 남지 않게).
effective_choice = (
    default_color_choice(color_choice.capa)
    if color_choice.basis == COLOR_BASIS_SHORTENING and not layer_active
    else color_choice
)


class _SpaceRows(NamedTuple):
    """한 기준일 상태 표를 공정 필터 뒤 도면 자리로 가른 것(`_space_rows`)."""

    space: pd.DataFrame
    located: pd.DataFrame
    counted: pd.DataFrame
    exited: pd.Series
    not_placed: pd.DataFrame
    unplaced: pd.DataFrame
    excluded: pd.DataFrame


def _space_rows(status: pd.DataFrame) -> _SpaceRows:
    """기준일 상태 표(`get_space_equipment_status`)를 공용 공정 필터로 거르고 도면 자리로 가른다 —
    FAB · 층 회차의 표와 「설비 찾기」 가 연 층이 그릴 날의 표가 같은 규칙을 쓴다."""
    space = status.copy()
    if selected_processes:
        space = space.loc[space["공정소분류"].isin(selected_processes)]
    has_supported_location = pd.Series(
        [
            (building, floor) in valid_location_pairs
            for building, floor in zip(space["동"], space["층"], strict=False)
        ],
        index=space.index,
    )
    located = space.loc[
        space[LAYOUT_REFLECTED_COLUMN].fillna(False)
        & space["동"].notna()
        & space["층"].notna()
        & space[["X좌표", "Y좌표", "Xsize", "Ysize"]].notna().all(axis=1)
        & has_supported_location
    ].copy()
    # 그리는 행(located)과 세는 행(counted)을 가른다 — 배치는 설비 단위다. 공정소분류 필터가 모듈 행
    # 일부만 남기면 그 몫만 센다. 여기서 되돌리지 않는다.
    counted = placed_unit_rows(space, located)
    # 도면에 서지 않은 설비는 둘로 가른다. 레이아웃표시 Y 면 「미배치」(좌표를 넣으면 설 자리가
    # 있다), N 이면 「레이아웃 제외」. 도면 이탈일(반출/이설일정, 없으면 정지일정)이 지난 호기는
    # 공간에 없으니 어디에도 세지 않는다 — 상태 이름이 아니라 판정의 `도면이탈여부` 를 본다(정지한
    # 뒤 반출/이설 전인 호기는 「정지」이지만 아직 공간에 있다).
    exited = space[LAYOUT_EXITED_COLUMN].fillna(False).astype(bool)
    not_placed = space.loc[~space.index.isin(counted.index) & ~exited]
    wants_layout = not_placed["레이아웃표시"].eq("Y").fillna(False)
    return _SpaceRows(
        space,
        located,
        counted,
        exited,
        not_placed,
        not_placed.loc[wants_layout],
        not_placed.loc[~wants_layout],
    )


def _search_targets(rows: _SpaceRows) -> dict[str, UnitSearchTarget]:
    """「설비 찾기」 후보(`unit_search_targets`) — 도면 · 미배치 · 레이아웃 제외 · 도면 이탈 행에
    더해, 도면에 선 묶음의 숨은 모듈(세는 행이지만 그리지 않는 행 — 레이아웃표시 N · 좌표 없음)도
    미배치 · 레이아웃 제외로 갈라 넣는다(같은 층에 선 형제로 맞춘다 — `UnitSearchTarget.lead`)."""
    hidden_modules = rows.counted.loc[
        ~rows.counted.index.isin(rows.located.index) & ~rows.exited.loc[rows.counted.index]
    ]
    hidden_wanted = hidden_modules["레이아웃표시"].eq("Y").fillna(False).astype(bool)
    return unit_search_targets(
        placed=rows.located,
        unplaced=pd.concat([rows.unplaced, hidden_modules.loc[hidden_wanted]]),
        excluded=pd.concat([rows.excluded, hidden_modules.loc[~hidden_wanted]]),
        exited=rows.space.loc[rows.exited],
    )


space_rows = _space_rows(all_status)
(
    space_equipment,
    located_equipment,
    counted_equipment,
    exited,
    not_placed,
    unplaced_equipment,
    excluded_equipment,
) = space_rows
exited_count = equipment_unit_total(space_equipment.loc[exited])
# 동·층이 정해지지 않은(또는 FAB 의 층이 아닌) 미배치는 층 집계에 들어갈 자리가 없다. FAB
# 요약의 미배치 = 층 목록 표 미배치 합 + 미정이 되도록 FAB 요약에서 따로 말한다(층 요약에 더하면
# 여러 층에서 거듭 세어진다).
location_unknown = pd.Series(
    [
        (building, floor) not in valid_location_pairs
        for building, floor in zip(unplaced_equipment["동"], unplaced_equipment["층"], strict=False)
    ],
    index=unplaced_equipment.index,
    dtype=bool,
)


def _filter_mark(*, emptied: bool = False) -> str:
    """도구 줄 요약 맨 앞 표지 — 공정 필터가 걸렸다는 것과, 그 때문에 층이 비었으면 그 말(설계 규칙
    UI-STA-03). 공정은 조회 조건 패널의 공용 공정 칸이고 뜻은 Guide 다. 필터가 없으면 빈 글이다."""
    if not selected_processes:
        return ""
    return f"공정 필터 {len(selected_processes)}개 · " + ("필터로 0대 · " if emptied else "")


def _floor_units_before_filter(key: FloorKey) -> bool:
    """공정 필터를 걸기 전 그 층에 배치 · 미배치로 셀 호기가 있는가(도면 이탈 뒤 · 레이아웃
    제외는 빼고) — 요약의 0대가 필터 때문인지 가른다."""
    on_floor = all_status["동"].eq(key[0]).fillna(False).astype(bool) & all_status["층"].eq(
        key[1]
    ).fillna(False).astype(bool)
    wanted = all_status["레이아웃표시"].eq("Y").fillna(False).astype(bool)
    return bool((on_floor & wanted & ~_exited_mask(all_status)).any())


def _canvas_of(key: FloorKey) -> tuple[float, float]:
    return floor_canvases.get(key, (DEFAULT_CANVAS_WIDTH, DEFAULT_CANVAS_HEIGHT))


def _canvas_text(key: FloorKey) -> str:
    width, height = _canvas_of(key)
    return f"{width:g} × {height:g}"


def _roster_rows(floor_status: pd.DataFrame, boundaries: pd.DataFrame) -> pd.DataFrame:
    """층 상세 뷰어가 그리는 행 — 페이더 범위 전체의 합집합(`drawn_in_range`)."""
    return floor_status.loc[drawn_in_range(floor_status, boundaries, start=as_of_bounds[0])]


def _floor_viewer_inputs(
    key: FloorKey,
    floor_status: pd.DataFrame,
    boundaries: pd.DataFrame,
    layer_looks: dict[str, dict[str, Any]] | None = None,
) -> tuple[tuple[FloorLayoutMark, ...], dict[str, str], list[dict[str, Any]], str, FloorStack]:
    """층 상세 뷰어의 도면 요소·Main 설비명 위치·호기 payload·그리는 호기 지문·겹친 순서.

    요소·위치는 세션 설비 시나리오의 합친 값이다(`effective_floor_layout` — 공식 층 현행값 ⊕ 그
    리비전의 배치 차이). 겹친 순서는 공식 층 현행값 그대로다(설비 `0034` — 호기는 그 차례로 줄
    세우고, 그리는 호기 지문도 그 차례라 순서가 바뀌면 epoch 이 바뀐다).

    그리는 호기는 기준일 하나의 행이 아니라 **페이더 범위 전체의 합집합**이다(레이아웃표시 Y ·
    좌표 · 범위 시작 뒤까지 도면에 남음, `drawn_in_range`). 기준일에 안 보이는 호기는 브라우저가
    숨긴다 — 끄는 동안 도면 이탈일을 넘어도 목록·epoch 가 그대로라 다시 서며 배율을 잃지 않는다.

    `layer_looks` 는 색 기준 「필요 단축」 을 켠 회차의 설비명 → 구간·흐림(`floor_layer.looks`)이다
    — 기본 면 위에 얹는다(`apply_layer_looks`). epoch 는 바뀌지 않는다(호기마다의 칸만 바뀐다)."""
    marks, labels = effective_floor_layout(equipment_database_path, key, equipment_session)
    stack = floor_stack_by_name(
        official_floor_stack(equipment_database_path, key), equipment_session
    )
    roster_rows = _roster_rows(floor_status, boundaries)
    looks = unit_appearance(roster_rows, boundaries, choice=effective_choice)
    if layer_looks is not None:
        looks = apply_layer_looks(looks, layer_looks)
    items = ordered_items(viewer_items(roster_rows, looks=looks), stack)
    # 설비지분(기준일 보유 지분 — 모듈 넷이 모두 반입했으면 0.25씩, 둘만 반입했으면 그
    # 둘이 0.5씩이고 반입 전 둘은 0) — 뷰어 요약의 「겹쳐 숨긴 반입 예정 n대」를 범례·배치
    # 대수와 같은 축으로 센다. 일부 모듈만 반입한 Main 설비의 반입 전 모듈은 범례의 반입 전
    # 대수에 0 으로 들므로 숨겨도 0 이다. 파이썬의 기준일 값이라 페이더를 끄는 동안은 직전
    # 날의 지분이다(놓으면 그 날로 다시 받는다).
    shares = dict(
        zip(
            floor_status[EQUIPMENT_ID_COLUMN].astype("string").str.strip(),
            row_unit_shares(floor_status),
            strict=True,
        )
    )
    for item in items:
        item["share"] = float(shares.get(str(item["id"]), 1.0))
    roster = hashlib.sha256("|".join(str(item["id"]) for item in items).encode()).hexdigest()[:16]
    return tuple(marks), labels, items, roster, stack


def _exited_mask(rows: pd.DataFrame) -> pd.Series:
    """기준일에 도면에서 빠진 행(도면 이탈일이 지남 — 판정 `도면이탈여부`)."""
    if LAYOUT_EXITED_COLUMN not in rows.columns:
        return pd.Series(False, index=rows.index, dtype=bool)
    return rows[LAYOUT_EXITED_COLUMN].fillna(False).astype(bool)


def _view_sheet(
    floor_status: pd.DataFrame, drawn: pd.DataFrame, csv: Mapping[str, str]
) -> dict[str, Any]:
    """층 상세 보기 「호기 정보」 창의 표 — 이 층 행(공정소분류 필터 뒤) 가운데 기준일에 도면에서
    빠지지 않은 것, 칸은 `FLOOR_TABLE_COLUMNS`(21칸) + 「도면」. 도면에 선 행(`drawn` — 레이아웃
    반영·좌표가 다 있음)은 배치, 나머지는 레이아웃표시로 미배치·레이아웃 제외다. `csv` 는 창
    「CSV」 의 도면에 선 호기(`floor_csv`)다."""
    placed = {str(name).strip() for name in drawn[EQUIPMENT_ID_COLUMN].dropna()}
    sheet = unit_sheet(
        floor_status.loc[~_exited_mask(floor_status)],
        columns=FLOOR_TABLE_COLUMNS,
        place_of=dict.fromkeys(placed, PLACE_PLACED),
    )
    return {**sheet, "csv": dict(csv)}


def _edit_sheet(
    status: pd.DataFrame,
    key: FloorKey,
    items: Sequence[Mapping[str, Any]],
    csv: Mapping[str, str] | None,
) -> dict[str, Any]:
    """배치 편집기 「호기 정보」 창의 표 — 편집본 상태 가운데 이 층 행(기준일에 도면에서 빠지지 않은
    것, 공정 필터와 상관없이 — 편집기와 같다)과 편집기 호기(층 미정 미배치 포함). 「도면」 칸은
    편집기에 보낸 자리(배치·미배치)이고 브라우저가 적용 전 편집으로 덮어 쓴다. `csv` 는 창 「CSV」
    의 도면에 선 호기(보기와 같은 저장본 글 — `floor_csv`)다."""
    ids = {str(item["id"]) for item in items}
    names = status[EQUIPMENT_ID_COLUMN].astype("string").str.strip()
    on_floor = status["동"].eq(key[0]).fillna(False).astype(bool) & status["층"].eq(key[1]).fillna(
        False
    ).astype(bool)
    rows = status.loc[(on_floor & ~_exited_mask(status)) | names.isin(ids).fillna(False)]
    sheet = unit_sheet(
        rows,
        columns=FLOOR_TABLE_COLUMNS,
        place_of={
            str(item["id"]): PLACE_PLACED if item.get("placed") else PLACE_UNPLACED
            for item in items
        },
    )
    return sheet if csv is None else {**sheet, "csv": dict(csv)}


def _today_status() -> pd.DataFrame:
    """오늘 기준 상태(층 사용 끄기 확인의 호기 셈 — 공정소분류 필터 전). 세션 기준일이 오늘이면 이
    회차의 `all_status` 를 그대로 쓴다. 편집 모드 본문에서만 부른다."""
    if as_of == today:
        return all_status
    return get_space_equipment_status(
        equipment, downtime, as_of=today, equipment_digest=space_equipment_digest
    )


def _unconfirmed_count() -> int:
    """FAB 도구 줄의 「미확인 N대」 — 오늘 기준 미확인 설비 수(설비키, 공정소분류 필터 안). 기준일·
    도면 이탈과 무관하다(가용설비 현황 설비 마스터의 미확인과 같은 셈). 가정 설비 시나리오면 공식
    시나리오 일정 기준이다(1단계 결정 — 가용설비 현황 Main 과 같은 규칙)."""
    if no_fleet:
        return 0
    master = equipment
    master_digest = space_equipment_digest
    if equipment_session.is_assumption and not using_sample_equipment:
        official = official_snapshot_for(equipment_database_path, equipment_session)
        if official is not None:
            master = official_confirmation_master(equipment, official)
            master_digest = None
    issues = get_schedule_confirmation_issues(master, today=today, equipment_digest=master_digest)
    return confirmation_counts(issues, processes=selected_processes or None)[UNCONFIRMED]


# 「다른 층으로 보내기」 목록 순서 — C1 1F, C1 2F, … (도면의 동·층 배치 순서가 아니라 이름 순).
ALL_FLOORS: tuple[FloorKey, ...] = FLOOR_KEYS


def _saved_frames() -> Frames:
    """최신 저장본의 세 표 — 편집본(`Frames`)과 같은 차례(기존 보유대수·설비 마스터·비가동 일정)."""
    assert latest_snapshot is not None
    return (latest_snapshot.baseline, latest_snapshot.equipment, latest_snapshot.downtime)


def _session_place() -> str:
    """세션 설비 시나리오 「운영 일정 · r1」(지금 보는 쌍)."""
    return f"「{equipment_value_label(equipment_session)}」"


def _scenario_place() -> str:
    """세션 설비 시나리오 이름 「셋업 실무」(가정 배치가 저장될 곳 — 새 리비전이라 rN 을 적지
    않는다)."""
    return quoted(equipment_session.scenario_name, empty="이 설비 시나리오")


def _queue_space_flash(message: str, *, kind: FlashKind = "success") -> None:
    """Space 알림 칸(`SPACE_FLASH_KEY`)에 결과 글을 담는다(기본은 성공, 「설비 찾기」 의 도면에
    없음은 안내 — 둘 다 알림창 · Alarm 으로만 간다). 글은 설비 시나리오 이름(「10~12월 증설」)을
    싣는다 — 물결표를 `\\~` 로 막아 담는다(한 글에 이름이 두 번 나오면 물결표 하나짜리 이름도 지움선
    짝이 된다)."""
    queue_flash(SPACE_FLASH_KEY, markdown_safe_tildes(message), kind=kind)


def _official_target(session: EquipmentSession) -> tuple[str, str | None]:
    """「공식 설비 시나리오로 바꾸기」 가 옮겨 갈 (시나리오, 일정 리비전) — 최신 공식 발행, 없으면
    공식으로 볼 시나리오의 최신."""
    release = session.catalog.latest_release
    if release is not None:
        return release.equipment_scenario_id, release.schedule_revision_id
    official = session.catalog.scenario(session.official_scenario_id)
    if official is None:
        return "", None
    return official.equipment_scenario_id, official.latest_schedule_revision_id


def _latest_target(session: EquipmentSession) -> tuple[str, str | None]:
    """「최신 rM 불러오기」 가 옮겨 갈 (시나리오, 그 최신 일정 리비전)."""
    if session.scenario is None:
        return "", None
    return session.scenario.equipment_scenario_id, session.scenario.latest_schedule_revision_id


def _switch_scenario(
    database_path: str,
    scenario_id: str,
    schedule_revision_id: str | None,
    discard: bool,
    done: str,
) -> None:
    """「공식 설비 시나리오로 바꾸기」·「최신 rM 불러오기」 콜백 — 세션 설비 시나리오를 옮긴다(팝업
    「불러오기」 와 같은 `select_equipment_scenario`). 미저장 편집이 있으면 「변경을 버리고
    불러오기」 를 체크해야 한다. 미저장 FAB 전체 배치는 남는다."""
    if not scenario_id:
        return
    failure = select_equipment_scenario(
        database_path, scenario_id, schedule_revision_id, discard=discard
    )
    if failure is not None:
        queue_flash(
            SWITCH_ERROR_KEY,
            markdown_safe_tildes(f"설비 시나리오를 바꾸지 못했습니다: {failure}"),
            kind="error",
        )
        return
    _queue_space_flash(done)


def _render_switch_popover(
    label: str,
    *,
    key: str,
    target: tuple[str, str | None],
    explanation: str,
    done: str,
) -> None:
    """설비 시나리오를 옮기는 단추 하나 — 잃을 것이 없으면 묻지 않고 바로 옮긴다(설계 규칙
    UI-STA-02). 미저장 편집이 있을 때만 팝오버 안 「변경을 버리고 불러오기」 체크 뒤다. 무엇을
    옮기는지는 단추 풍선이다.

    팝오버는 단추 key 로 고정한다 — 라벨(「최신 rN 불러오기」)이 바뀌거나 위 알림이 생기고 사라져도
    같은 팝오버로 남는다(AGENTS 9장 「조건부 알림」).
    """
    told = markdown_safe_tildes(explanation)
    nowhere = None if target[0] else "옮겨 갈 설비 시나리오가 없습니다."
    if not has_unsaved_equipment_edits():
        st.button(
            label,
            icon=":material/swap_horiz:",
            key=key,
            disabled=not target[0],
            on_click=_switch_scenario,
            args=(equipment_database_path, target[0], target[1], True, done),
            help=nowhere or told,
        )
        return
    with st.popover(label, icon=":material/swap_horiz:", key=f"{key}_popover"):
        discard = st.checkbox("변경을 버리고 불러오기", key=f"{key}_discard")
        st.button(
            label,
            type="primary",
            key=key,
            disabled=not discard or not target[0],
            on_click=_switch_scenario,
            args=(equipment_database_path, target[0], target[1], discard, done),
            help=nowhere or (told if discard else f"{DISCARD_CHECK_HELP} {told}"),
        )


def _render_switch_to_official(key: str) -> None:
    """「공식 설비 시나리오로 바꾸기」(G5 — FAB·층 캔버스·층 사용은 공식에서 고친다)."""
    _render_switch_popover(
        "공식으로 바꾸기",
        key=key,
        target=_official_target(equipment_session),
        explanation=(
            "세션의 설비 시나리오를 공식으로 옮깁니다 — 가용설비 현황·필요 단축 일정도 공식을 "
            "봅니다. 저장하지 않은 S.PKG FAB 전체 배치는 남습니다."
        ),
        done="공식 설비 시나리오를 불러왔습니다.",
    )


def _render_edit_lock_line() -> None:
    """층 배치 편집이 잠긴 회차의 표지 한 마디(+ 「최신 rM 불러오기」), 또는 배치 빨리 감기 표지.
    까닭 · 저장되는 곳은 표지 풍선이다. 「배치 변경만 버리기」 는 저장 안 한 배치 상자에 선다(그
    변경이 있을 때만)."""
    if not edit_mode.layout_editable and edit_mode.lock_reason:
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.caption(
                LAYOUT_LOCK_MARK, help=literal_markdown(edit_mode.lock_reason), width="content"
            )
            if edit_mode.lock_action == "latest":
                latest = equipment_session.latest_revision_no
                _render_switch_popover(
                    f"최신 r{latest} 불러오기",
                    key=LOAD_LATEST_KEY,
                    target=_latest_target(equipment_session),
                    explanation=(
                        f"세션을 {_session_place()} 에서 그 시나리오의 최신 "
                        f"{with_direction_particle(f'r{latest}')} 옮깁니다."
                    ),
                    done=(
                        f"최신 r{latest}{object_particle(f'r{latest}')} 불러왔습니다 — 배치 편집을 "
                        "할 수 있습니다."
                    ),
                )
    elif edit_mode.notice:
        st.caption(FAST_FORWARD_MARK, help=literal_markdown(edit_mode.notice))


class UnsavedPanel(NamedTuple):
    """저장 안 한 배치 상자를 그린 결과 — `drawn` 은 저장할 변경이 있어 상자를 그렸는가, `warnings`
    · `doubled` 는 그 변경의 겹침 · 같은 층을 가리키는 FAB 블록이다(상태 알림 재료). `warnings` 가
    None 이면 이번 회차에 재지 못했다는 뜻이다 — 겹침이 없다는 말이 아니다."""

    drawn: bool = False
    warnings: LayoutWarnings | None = LayoutWarnings()
    doubled: tuple[str, ...] = ()


def _render_idle_save_row() -> None:
    """배치 편집 중 저장할 변경이 없는 회차의 저장 상자 — 저장 안 한 배치 상자와 같은 머리 줄이고
    단추는 잠긴다(설계 규칙 UI-INP-07). 첫 「적용」 에 상자가 새로 서며 도면이 밀리지 않게 그 줄
    높이를 늘 잡아 둔다(UI-PRF-03)."""
    with st.container(border=True, key=UNSAVED_PANEL_KEY):
        with st.container(
            horizontal=True, gap="small", vertical_alignment="center", key=UNSAVED_HEAD_KEY
        ):
            st.caption(IDLE_MARK)
            st.popover(
                DETAILS_LABEL,
                icon=DETAILS_ICON,
                key=IDLE_DETAILS_POPOVER_KEY,
                disabled=True,
                help=IDLE_DETAILS_HELP,
            )
            st.button(
                "배치 저장",
                type="primary",
                icon=":material/save:",
                key=SAVE_BUTTON_KEY,
                disabled=True,
                help=IDLE_SAVE_HELP,
            )
            st.popover(
                "버리기",
                icon=":material/undo:",
                key=IDLE_DISCARD_POPOVER_KEY,
                disabled=True,
                help=IDLE_DISCARD_HELP,
            )


def _render_unsaved_layout_panel(frames: Frames | None, *, reserve: bool) -> UnsavedPanel:
    """저장 안 한 배치 변경(호기 배치·캔버스·도면 요소·FAB 전체 배치)과 저장·버리기. 어느 단계
    화면에서나 뜬다.

    늘 보이는 몫은 머리 줄 하나(건수 · 「변경 내용」 · 「배치 저장」 · 「버리기」)다. 메모 · 바뀐
    호기 · 이름 바꿈은 그 줄 안 「변경 내용」 팝오버이고 위젯 key 는 그대로다. `reserve`(배치 편집
    중)면 저장할 변경이 없는 회차에도 같은 줄을 잠근 채 세운다(`_render_idle_save_row`).

    저장은 가용설비 설비 마스터와 같은 `save_equipment_buffer` 다 — 편집본 전체를 저장하므로 설비
    마스터의 저장 안 한 다른 편집도 함께 들어간다. 그 사실을 건수로 말한다. FAB 전체 배치는 설비
    리비전과 무관한 별도 쓰기라 `frames` 가 None(설비 저장본이 없는 화면)이어도 상자가 서고 FAB 만
    저장한다.

    편집본은 늘 세션 스냅샷에서 섰다 — 견주기도 그것과 한다. 저장은 역할로 갈린다(저장소) — 공식
    설비 시나리오면 공식 배치에, 가정이면 그 시나리오의 새 리비전(가정 배치 차이)에 쓴다. 층 배치
    편집이 잠긴 회차(`edit_mode.layout == "locked"` — 찍힌 역할이 바뀜·남이 그 시나리오에 다른
    배치를 저장·가정이던 때 리비전)에 잠기기 전에 적용한 배치 변경이 남았으면 「배치 변경만 버리기」
    가 서고 저장은 꺼진다(저장해도 저장소가 같은 까닭으로 막는다). 배치 변경이 없으면 상자는 그대로
    저장한다. 상자를 그렸으면 `drawn` 이 참이다 — 스크롤 고정 중 편집기가 「저장 안 한 배치가
    있습니다」 한 줄을 단다. 겹침 · 중복 블록은 상자에 적지 않고 돌려준다 — 페이지가 상태 알림으로
    낸다(`report_layout_warnings`).
    """
    saved_snapshot = equipment_session.snapshot
    # 저장 오류는 상자를 그리지 않는 회차에도 한 번만 보이고 버린다(남의 저장으로 편집이 버려진
    # 회차에는 상자가 없다). 남겨 두면 나중의 상관없는 적용 옆에 다시 뜬다.
    error = st.session_state.pop(SAVE_ERROR_KEY, None)
    fab_pending = pending_fab_layout()
    renames = pending_unit_renames()
    # 편집본이 저장본과 내용까지 같고 이름 바꿈이 없으면 셀 비교(1,566행이면 회차마다 0.1초 넘게)를
    # 건너뛴다 — 결과는 모두 빈 값이다. 판정은 내용으로만 한다(세대 번호는 일괄 삭제를 놓친다).
    unchanged = (
        frames is None
        or saved_snapshot is None
        or buffer_matches_saved(
            (saved_snapshot.baseline, saved_snapshot.equipment, saved_snapshot.downtime),
            frames,
            renames,
        )
    )
    if frames is not None and not unchanged:
        assert saved_snapshot is not None
        changes = layout_changes(saved_snapshot.equipment, frames[1], renames)
        names = name_changes(saved_snapshot.equipment, frames[1], renames)
    else:
        changes, names = pd.DataFrame(), pd.DataFrame()
    # 「호기 정보」 창에서 고쳐 적용한 칸 가운데 지금도 저장본과 다른 칸(2026-11-12 시안 보드 답
    # 5-5) — 칸만 고쳐도 상자가 서고 「배치 저장」 이 켜진다. 그 칸은 「설비 마스터 다른 편집」
    # 셈에서 뺀다(두 번 세지 않는다).
    sheet_cells = pending_sheet_cells() if frames is not None and not unchanged else frozenset()
    sheet_count = 0
    if sheet_cells and frames is not None and saved_snapshot is not None:
        origins = live_renames(renames, saved_snapshot.equipment, frames[1]).units
        sheet_count = changed_cell_count(sheet_cells, frames[1], saved_snapshot.equipment, origins)
    canvases = pending_floor_canvases() if frames is not None else {}
    marks = pending_floor_marks() if frames is not None else {}
    group_labels = pending_floor_group_labels() if frames is not None else {}
    stacks = pending_floor_stacks() if frames is not None else {}
    # 층 배치 편집이 잠긴 회차에 남은 배치 변경 — 저장을 끄고 「배치 변경만 버리기」 를 세운다.
    layout_locked = (
        frames is not None
        and not edit_mode.layout_editable
        and bool(not changes.empty or canvases or marks or group_labels or stacks)
    )
    if (
        changes.empty
        and names.empty
        and not canvases
        and not marks
        and not group_labels
        and not stacks
        and not sheet_count
        and fab_pending is None
    ):
        if isinstance(error, str):
            st.error(markdown_safe_tildes(f"배치를 저장하지 못했습니다: {error}"))
        if reserve:
            _render_idle_save_row()
        return UnsavedPanel()
    # 설비 마스터의 다른 편집 건수와 곁표 편집은 상자 안내에만 쓰인다 — 상자를 그릴 때만 센다.
    others, side_tables = 0, []
    if frames is not None and not unchanged:
        assert saved_snapshot is not None
        others = other_change_count(saved_snapshot.equipment, frames[1], renames, skip=sheet_cells)
        # 저장은 세 표를 다 견준다. 설비 마스터 밖의 편집도 리비전을 만드니 따로 말한다. 비가동
        # 일정은 저장본에 이름 바꿈을 얹어 견준다 — 따라간 설비명은 설비 마스터 편집이 아니다.
        renamed_downtime = downtime_with_renames(
            saved_snapshot.downtime, renames, saved=saved_snapshot.equipment, buffer=frames[1]
        )
        side_tables = [
            label
            for label, saved, buffer in (
                (BASELINE_TARGET, saved_snapshot.baseline, frames[0]),
                (DOWNTIME_TARGET, renamed_downtime, frames[2]),
            )
            if table_changed(saved, buffer)
        ]
    # 호기·층 배치 변경이 없다(FAB 대기분·이름 바꿈·다른 편집만).
    fab_only_layout = (
        changes.empty
        and names.empty
        and not canvases
        and not marks
        and not group_labels
        and not stacks
    )
    parts = [f"호기 배치 {len(changes)}건"] if not changes.empty else []
    if not names.empty:
        parts.append(f"이름 바꿈 {len(names)}건")
    if canvases:
        parts.append(f"캔버스 {len(canvases)}개 층")
    if marks:
        parts.append(f"도면 요소 {len(marks)}개 층")
    if group_labels:
        parts.append(f"Main 설비명 위치 {len(group_labels)}개 층")
    if stacks:
        parts.append(f"겹친 순서 {len(stacks)}개 층")
    if sheet_count:
        parts.append(f"호기 정보 칸 {sheet_count}건")
    if fab_pending is not None:
        parts.append("S.PKG FAB 전체 배치")
    # 함께 저장되는 다른 편집은 누르기 전에 보이게 값으로 머리 줄에 잇는다(설계 규칙 UI-NTF-09).
    if others:
        parts.append(f"설비 마스터 다른 편집 {others}건")
    if side_tables:
        parts.append(f"{'·'.join(side_tables)} 표 편집")
    # 어디로 저장되나 — 가정 설비 시나리오의 배치는 그 시나리오 새 리비전의 배치 차이로 간다.
    # 이름 바꿈은 어느 설비 시나리오에서나 같은 호기의 이름이라 공통 대장으로 간다 — 이름만 바꿨으면
    # 가정 배치 리비전을 만들지 않는다(E2E r6 — 「새 리비전(가정 배치)으로 저장합니다」 라 했지만
    # 공통 대장에만 저장됐다).
    save_place = ""
    if frames is not None and edit_mode.layout == "overlay" and not fab_only_layout:
        renamed_to_common = (
            "이름 바꿈은 공통 대장에 저장합니다(어느 설비 시나리오에서나 같은 호기의 이름). "
        )
        layout_changed = not changes.empty or bool(canvases or marks or group_labels or stacks)
        save_place = (
            f"{_scenario_place()}의 새 리비전(가정 배치)으로 저장합니다 — 공식 배치는 바뀌지 "
            "않습니다. " + (renamed_to_common if not names.empty else "")
            if layout_changed
            else renamed_to_common
        )
    # 저장의 범위(어디로 · 세션에만 있음 · 함께 저장되는 것 · FAB 은 따로)는 자리 글이 아니라 `배치
    # 저장` 풍선이다(설계 규칙 UI-TXT-01 · UI-NTF-09).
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
            if fab_pending is not None
            else ""
        )
        + (
            " S.PKG FAB 전체 배치(공식 세션에서 고친 것)도 함께 저장합니다 — 건물은 설비 "
            "시나리오가 없는 공용 값입니다."
            if fab_pending is not None and equipment_session.is_assumption
            else ""
        )
    )
    note_key = f"{SAVE_NOTE_KEY}_{int(st.session_state.get(SAVE_NOTE_NONCE_KEY, 0))}"
    # 메모는 설비 리비전에만 남는다. 설비 쪽 차이가 하나도 없는(FAB 만 바뀐) 저장은 리비전을 만들지
    # 않으니 칸을 두지 않는다.
    fab_only = fab_only_layout and not others and not side_tables and not sheet_count
    with st.container(border=True, key=UNSAVED_PANEL_KEY):
        if isinstance(error, str):
            st.error(markdown_safe_tildes(f"저장하지 못했습니다: {error}"))
            # 낡은 세션의 저장 거절 곁에서 최신으로 옮긴다(설비 마스터 탭·사이드바 팝업과 같음).
            render_load_latest_button(
                equipment_database_path, equipment_session, key=SAVE_LOAD_LATEST_KEY
            )
        # 저장·버리기는 **콜백**이다. 본문에서 저장하고 `st.rerun()` 하면 이 상자 아래 위젯
        # (층 상세의 `배치 편집` 토글 등)이 그 회차에 그려지지 않은 것으로 끝나 상태가 버려진다 —
        # 저장하자마자 편집기가 꺼졌다(2026-10-01 브라우저 확인). 콜백은 다음 회차 전에 돈다.
        with st.container(
            horizontal=True, gap="small", vertical_alignment="center", key=UNSAVED_HEAD_KEY
        ):
            st.markdown(
                f"**:material/edit_note: 저장 안 한 배치 변경** — {' · '.join(parts)}",
                width="stretch",
            )
            with st.popover(
                DETAILS_LABEL,
                icon=DETAILS_ICON,
                key=DETAILS_POPOVER_KEY,
                disabled=fab_only,
                help=DETAILS_NONE_HELP if fab_only else DETAILS_HELP,
            ):
                # 메모 · 저장자는 팝오버 밖 「배치 저장」 이 읽는다 — Esc 로 닫아도 값을 보낸다.
                with st.container(width=DETAILS_WIDTH, key=DETAILS_FIELDS_KEY):
                    if not fab_only:
                        with st.container(horizontal=True, gap="small"):
                            # 두 칸은 이름 줄 없이 칸 안 안내 글이 이름이다(2026-11-09 상단
                            # 띠 재고 · 꼴은 사용자 수락 11-10 Q-12 — 설계 규칙 UI-CON-03).
                            st.text_input(
                                "변경 메모",
                                key=note_key,
                                placeholder=note_placeholder("C1 1F 반입구 앞 정리"),
                                width=420,
                                label_visibility="collapsed",
                            )
                            # 설비 마스터 저장과 같은 부품 — 저장 칸 체크는
                            # 없고(`equipment_save_fields`) 실제로 퍼진 목록은 저장 결과 알림이
                            # 적는다.
                            render_saved_by_field(SPACE_SAVE_FIELDS_PREFIX, width=204)
                    if not changes.empty:
                        with st.expander(f"바뀐 호기 {len(changes)}건", key=CHANGES_EXPANDER_KEY):
                            # 표 도구 막대가 바로 위 펼침 머리의 오른쪽 끝(접는 자리)을 덮지
                            # 않게(AGENTS 9장).
                            toolbar_clearance()
                            st.dataframe(changes, hide_index=True, width="stretch")
                    if not names.empty:
                        # 이름 바꿈은 설비 마스터의 설비명(묶음이면 Main 설비) 자체를
                        # 바꾼다(2026-10-08 사용자 결정). 같은 호기라 모든 설비 시나리오의
                        # 일정·비가동이 따라가고(G4·R2), 진척 비교 기준선·바깥 Excel 은 따라가지
                        # 않는다(Guide). 설비 마스터 탭과 같은 목록 꼴이다.
                        render_name_changes(names)
            # 설비 샘플 화면에서는 FAB 편집이 꺼진다(결정 2). 그 전에 적용한 FAB 대기분도 저장하지
            # 않는다 — 대기분은 두고, 스위치를 끄면 저장할 수 있다. 버리기는 그대로 된다.
            st.button(
                "배치 저장",
                type="primary",
                icon=":material/save:",
                key=SAVE_BUTTON_KEY,
                on_click=_save_space_layout,
                args=(frames, note_key, equipment_database_path, equipment_session.save_basis()),
                kwargs={"drawn": _save_generation()},
                disabled=fab_save_blocked or layout_locked,
                help=(
                    SAMPLE_SAVE_BLOCKED
                    if fab_save_blocked
                    else (
                        "배치 편집이 잠겨 저장하지 않습니다 — 「배치 변경만 버리기」 를 쓰세요."
                        if layout_locked
                        else save_help
                    )
                ),
            )
            with st.popover("버리기", icon=":material/undo:", key=DISCARD_POPOVER_KEY):
                # 되돌릴 수 없는 결과는 누르기 전에 보이는 풍선이다 — 건수는 머리 줄 값이다(설계
                # 규칙 UI-NTF-09).
                st.button(
                    "모두 버리기",
                    key=DISCARD_BUTTON_KEY,
                    on_click=_discard_space_layout,
                    args=(frames is not None,),
                    help=(
                        "저장 안 한 설비 편집을 모두 버리고 최신 저장본으로 돌아갑니다. 가용설비 "
                        "설비 마스터 탭의 저장 안 한 편집과 FAB 전체 배치도 함께 버려집니다."
                        if frames is not None
                        else "저장 안 한 S.PKG FAB 전체 배치를 버리고 저장본(없으면 기본 배치)으로 "
                        "돌아갑니다."
                    ),
                )
                if frames is not None and fab_pending is not None:
                    # FAB 는 별도 쓰기라 따로 버릴 수 있어야 한다 — 남이 먼저 FAB 를 저장해 거부된
                    # 대기분을 설비·층 편집까지 버리지 않고 치운다.
                    st.button(
                        "FAB 배치만 버리기",
                        key=DISCARD_FAB_BUTTON_KEY,
                        on_click=_discard_space_layout,
                        args=(False,),
                        help="설비·층 배치 편집은 두고 S.PKG FAB 전체 배치 대기분만 버립니다.",
                    )
        if layout_locked:
            # 자리에는 표지 한 마디, 까닭은 풍선이다(설계 규칙 UI-TXT-03 · UI-TXT-04).
            st.caption(
                ":material/lock: 배치 저장 잠김",
                help=(
                    "배치 편집이 잠겨 이 배치 변경은 저장하지 않습니다 — "
                    + (
                        literal_markdown(edit_mode.lock_reason)
                        if edit_mode.lock_reason
                        else "최신을 불러온 뒤 다시 고칩니다."
                    )
                ),
            )
            with st.container(horizontal=True, gap="small", vertical_alignment="center"):
                st.button(
                    "배치 변경만 버리기",
                    icon=":material/layers_clear:",
                    key=DISCARD_LAYOUT_BUTTON_KEY,
                    on_click=_discard_layout_only,
                    help=(
                        "호기 자리·크기·레이아웃표시와 층 도면 요소·Main 설비명 위치·캔버스 "
                        "변경만 버립니다. 설비 마스터의 다른 편집과 이름 바꿈, FAB 전체 배치는 "
                        "남습니다."
                    ),
                )
                # 남이 그 시나리오에 다른 배치를 저장한 잠금이고 버릴 것이 배치 변경뿐이면 버리기와
                # 잠금 줄의 「최신 rM 불러오기」 를 한 번에 한다(버린 뒤 팝오버를 다시 여는
                # 두 단계였다). 다른 편집이 있으면 불러오기가 그것까지 버리므로 세우지 않는다.
                if (
                    edit_mode.lock_action == "latest"
                    and names.empty
                    and not others
                    and not side_tables
                    and not sheet_count
                ):
                    latest = equipment_session.latest_revision_no
                    st.button(
                        f"배치 변경 버리고 최신 r{latest} 불러오기",
                        icon=":material/swap_horiz:",
                        key=DISCARD_AND_LOAD_LATEST_KEY,
                        on_click=_discard_layout_and_load_latest,
                        args=(equipment_database_path, _latest_target(equipment_session), latest),
                        help=(
                            "이 배치 변경을 버리고 곧바로 그 시나리오의 최신 리비전을 불러옵니다 — "
                            "배치 편집을 다시 할 수 있습니다. 저장하지 않은 S.PKG FAB 전체 배치는 "
                            "남습니다."
                        ),
                    )
        doubled = (
            duplicate_block_links(fab_pending.marks)
            if fab_pending is not None and fab_pending.marks is not None
            else []
        )
        warnings = (
            _pending_layout_warnings(frames, marks) if frames is not None else LayoutWarnings()
        )
    return UnsavedPanel(True, warnings, tuple(doubled))


def _pending_layout_warnings(
    frames: Frames, marks: dict[FloorKey, tuple[FloorLayoutMark, ...]]
) -> LayoutWarnings | None:
    """편집본의 겹침·가림(상태 알림 재료). 설비 마스터의 검증 실패 편집이 남아 있으면 재지 못해
    자리에 마크만 세우고 None 이다."""
    try:
        status = get_space_equipment_status(frames[1], frames[2], as_of=as_of)
    except ValueError as exc:
        # 저장·버리기는 둔다(저장하면 같은 까닭으로 막히고, 버리면 풀린다). 고칠 입력은 다른 탭에
        # 있어 자리에는 마크만, 글은 알림이다(설계 규칙 UI-NTF-08).
        render_data_error(
            "가용설비 현황 설비 마스터 탭에 검증을 통과하지 못한 저장 안 한 편집이 있어 겹침 "
            f"경고를 계산하지 못했습니다: {bootstrap_error_message(exc)}",
            code="EQ-10",
            text="겹침 경고를 계산하지 못했습니다",
        )
        return None
    return layout_warnings(status, {**_stored_marks_for(status, set(marks)), **marks})


def _discard_layout_only() -> None:
    """「배치 변경만 버리기」 콜백 — 배치 일곱 칸·층 대기분·찍힌 역할만 버린다(설계 8-6)."""
    st.session_state.pop(SAVE_ERROR_KEY, None)
    remaining = discard_layout_edits()
    # 남은 설비 편집이 없으면 「남아 있습니다」 라고 하지 않는다(2026-10-27 E2E).
    _queue_space_flash(
        "배치 변경만 버렸습니다 — 설비 마스터의 다른 편집과 이름 바꿈은 남아 있습니다."
        if remaining
        else "배치 변경만 버렸습니다 — 저장 안 한 설비 편집은 이제 없습니다.",
    )


def _discard_layout_and_load_latest(
    database_path: str, target: tuple[str, str | None], latest: int | None
) -> None:
    """「배치 변경 버리고 최신 rM 불러오기」 콜백 — 「배치 변경만 버리기」 뒤 잠금 줄의 「최신 rM
    불러오기」 를 잇는다. 버린 뒤 설비 편집이 남았으면(단추를 그린 뒤 생겼다) 불러오지
    않는다 — 불러오기는 남은 편집까지 버리므로 잠금 줄에서 「변경을 버리고」 를 체크해 부르게
    둔다."""
    st.session_state.pop(SAVE_ERROR_KEY, None)
    revision = f"r{latest}"
    if discard_layout_edits():
        _queue_space_flash(
            "배치 변경만 버렸습니다 — 설비 마스터의 다른 편집이 남아 있어 최신 "
            f"{with_object_particle(revision)} 불러오지 않았습니다. 사이드바 「최신 {revision} "
            "불러오기」 에서 변경을 버리고 불러오세요."
        )
        return
    _switch_scenario(
        database_path,
        target[0],
        target[1],
        False,
        f"배치 변경을 버리고 최신 {with_object_particle(revision)} 불러왔습니다 — 배치 편집을 할 "
        "수 있습니다.",
    )


def _discard_space_layout(with_equipment: bool) -> None:
    """`모두 버리기`·`FAB 배치만 버리기` 콜백. 편집본·대기분(FAB 포함)과 남은 저장 오류를 버린다.
    `with_equipment` 가 거짓이면(설비 저장본이 없는 화면, 또는 `FAB 배치만 버리기`) FAB 대기분만
    버린다."""
    st.session_state.pop(SAVE_ERROR_KEY, None)
    if with_equipment:
        reset_equipment_drafts()
    else:
        stage_fab_layout(None, None, base=(None, ""))


@grade_ui.on_press
def _save_space_layout(
    frames: Frames | None,
    note_key: str,
    database_path: str,
    basis: EquipmentSaveBasis | None = None,
    *,
    drawn: int | None = None,
) -> None:
    """`배치 저장` 콜백. 편집본(세 표)과 미저장 층 배치를 한 번에 쓰고 알림을 남긴다. FAB 전체
    배치는 그 앞에 따로 쓴다(설비 리비전 없음). `frames` 가 None 이면 FAB 만 쓴다. 저장은 바뀐 쪽만
    — 세 표가 그대로면 층 값만 쓴다. `basis` 는 세션의 설비 시나리오다 — 공식이면 공식 배치에,
    가정이면 그 시나리오 새 리비전의 배치 차이에 간다(저장소가 역할로 가른다). `drawn` 은 단추를
    그린 회차의 저장 세대(`_save_generation`)다."""
    if drawn is not None and drawn != _save_generation():
        # 그린 회차의 저장 세대(변경 메모 칸 번호)가 지금과 다르다 — 이 세션이 그 사이 이미
        # 저장한 옛 화면의 누름이다(같은 단추를 0.15~0.5초 간격으로 두 번 눌러 첫 콜백이 끝까지 돈
        # 뒤 닿음). 쓰지 않고 알리지도 않는다 — 첫 저장의 성공 알림은 담아 둔 칸이나 아래에 적은
        # 알림 표지로 남는다(`flash.render_flash`). 다시 저장하면 비운 편집본으로 「편집본이 아직
        # 서지 않아 …」·「바뀐 내용이 없어 …」 가 첫 성공을 덮었다(2026-10-27 E2E, AGENTS 9장).
        return
    # 알림 표지 dict 는 쓰기 전에 받아 둔다 — 쓴 뒤 세션 칸 접근은 둘째 누름의 회차에 끊길 수 있다.
    notices = notice_marks()
    note = st.session_state.get(note_key)
    try:
        message = save_equipment_buffer(
            get_equipment_repository(database_path),
            frames,
            note if isinstance(note, str) else "",
            basis=basis,
            saved_by=saved_by_from_state(SPACE_SAVE_FIELDS_PREFIX),
            # 콜백이라 이 회차 편집본을 세우기 전이다 — 남의 공통 저장 거부면 본문이 다시 세운다.
            reopens=True,
        )
    except BOOTSTRAP_ERRORS as exc:
        # 검증·충돌(ValueError)만이 아니라 DuckDB 잠금 같은 저장 실패도 문구로 남긴다 — 콜백에서
        # 터지면 화면 전체가 오류 상자가 된다.
        st.session_state[SAVE_ERROR_KEY] = bootstrap_error_message(
            exc, database_paths=(EQUIPMENT_DUCKDB_PATH,)
        )
        return
    note_notice(notices, SPACE_FLASH_KEY, markdown_safe_tildes(message))
    st.session_state[SAVE_NOTE_NONCE_KEY] = int(st.session_state.get(SAVE_NOTE_NONCE_KEY, 0)) + 1
    _queue_space_flash(message)


def _save_generation() -> int:
    """Space 「배치 저장」 의 저장 세대(「변경 메모」 칸 key 끝 번호 — 저장에 성공할 때마다 오른다).
    저장 단추는 그린 회차의 이 번호를 콜백 인자로 받아 지금과 견준다."""
    return int(st.session_state.get(SAVE_NOTE_NONCE_KEY, 0))


def _stored_marks_for(
    status: pd.DataFrame, pending: set[FloorKey]
) -> dict[FloorKey, tuple[FloorLayoutMark, ...]]:
    """경고에 필요한 층의 저장된 도면 요소 — 편집본에 좌표가 선 호기가 있고 대기 요소가 없는 층만.
    모든 층(30개)을 읽으면 회차마다 느려지고 요소 캐시(층 단위 항목)가 밀려난다. 요소는 세션 설비
    시나리오의 합친 값이다(가정 회차의 겹침·출입금지 경고가 공식 요소로 판정되지 않게)."""
    placed = status.loc[status[["X좌표", "Y좌표"]].notna().all(axis=1), ["동", "층"]].dropna()
    floors = {(str(building), str(floor)) for building, floor in placed.itertuples(index=False)}
    return {
        key: effective_floor_layout(equipment_database_path, key, equipment_session)[0]
        for key in sorted(floors & set(ALL_FLOORS))
        if key not in pending
    }


def _render_layout_editor(
    frames: Frames,
    building: str,
    floor: str,
    *,
    pending_save: bool = False,
    sheet_csv: Mapping[str, str] | None = None,
    focus: Mapping[str, str] | None = None,
) -> None:
    """한 층 배치 편집기. 편집본을 그리고, `적용` 이 오면 검증해 편집본·대기분에 얹는다.

    저장된 요소·이름표는 세션 설비 시나리오의 합친 값(`effective_floor_layout` — 공식 층 현행값 ⊕ 그
    리비전의 차이)이다. 대기분·「그대로인가」 판정·저장 대조 기준 지문이 모두 그것과 견준다 — 공식과
    견주면 가정 회차에 편집이 없는데도 대기분이 생긴다(검토 F15·M7). 적용이 배치를 바꾸면 그때의
    역할을 찍는다(설계 6-2). `focus` 는 「설비 찾기」 맞춤 신호다(보기 뷰어와 같다)."""
    assert latest_snapshot is not None
    key: FloorKey = (building, floor)
    canvases = effective_floor_canvases(floor_canvases)
    canvas = canvases.get(key, (DEFAULT_CANVAS_WIDTH, DEFAULT_CANVAS_HEIGHT))
    stored_marks, stored_labels = effective_floor_layout(
        equipment_database_path, key, equipment_session
    )
    marks = pending_floor_marks().get(key, stored_marks)
    group_labels = pending_floor_group_labels().get(key, stored_labels)
    # 겹친 순서(설비 `0034`) — 공식 층 현행값(호기 키 꼴)을 편집본 설비명으로 옮긴 것, 대기분이
    # 있으면 그것. 기준 지문은 저장소가 대조하는 호기 키 꼴 그대로다.
    stored_stack_keys = official_floor_stack(equipment_database_path, key)
    stored_stack = floor_stack_by_name(
        stored_stack_keys, equipment_session, pending_unit_renames().units
    )
    stack = pending_floor_stacks().get(key, stored_stack)
    try:
        status = get_space_equipment_status(frames[1], frames[2], as_of=as_of)
    except ValueError as exc:
        if layer_requested:
            # 편집기를 못 연 회차도 보기는 쉰다 — 쉬는 까닭 한 줄은 여기가 맡는다(본문 조작 줄은
            # FAB 편집만).
            _render_layer_rest_caption(pinned_today=as_of != today)
        # 고칠 입력은 다른 탭에 있어 자리에는 마크만, 글은 알림이다(설계 규칙 UI-NTF-08).
        render_data_error(
            "가용설비 현황 설비 마스터 탭에 검증을 통과하지 못한 저장 안 한 편집이 있어 배치 "
            "편집기를 열 수 없습니다. 설비 마스터 탭에서 고치거나 버린 뒤 여세요: "
            + bootstrap_error_message(exc),
            code="EQ-10",
            text="배치 편집기를 열 수 없습니다",
        )
        return
    renames = pending_unit_renames()
    new_ids, arrived_ids = (
        (set(), set())
        if buffer_matches_saved(_saved_frames(), frames, renames)
        else unsaved_unit_ids(latest_snapshot.equipment, frames[1], key, renames)
    )
    # 편집기도 보기와 같은 채우기(색 기준·보관·지연, 기준일 = 사이드바 기준일)다. 테·덧표시는
    # 그리지 않는다.
    received = editor_inputs(
        status,
        floor=key,
        new_ids=new_ids,
        arrived_ids=arrived_ids,
        appearance=lambda rows: unit_appearance(
            rows, unit_boundaries(rows, frames[2], today=today), choice=effective_choice
        ),
    )
    # 호기는 겹친 순서로 줄 세워 보낸다(아래 → 위 — 적히지 않은 호기는 그 위에 받은 차례).
    inputs = replace(received, items=tuple(ordered_items(received.items, stack)))
    options = new_unit_options(frames[1])
    # 낡은 세션(공식 시나리오·배치 빨리 감기) — 새 호기 폼만 끈다(일정이 생기는 새 호기는 낡은
    # 리비전 위 저장에서 막힌다). 가정 세션 최신에서는 새 호기를 넣는다(Q1 — 공식에는 자리 없이
    # 들어간다).
    new_unit_reason = None if edit_mode.new_units else edit_mode.new_unit_reason
    if not edit_mode.new_units:
        options = {**options, "disabled": new_unit_reason or "새 호기를 넣지 않습니다."}
        if new_unit_reason:
            st.caption(f":material/lock_clock: {literal_markdown(new_unit_reason)}")
    if layer_requested:
        # 필요 단축 보기는 편집 중 쉰다(결정 D7) — 편집기는 공정구분 기본 색이고 배지·흐림·고정 줄이
        # 없다. 층 상세의 쉬는 까닭 한 줄은 여기만 적는다(본문 조작 줄은 FAB 편집만).
        _render_layer_rest_caption(pinned_today=as_of != today)
    # 편집 안내(끌어 놓아 고치고 「적용」, 공정 필터와 상관없이 이 층 도면 대상 호기 모두, 층 미정
    # 미배치는 오른쪽 칸, 기준일은 편집 중 고정)는 Guide 가, 키는 도구 줄 「단축키」 가 말한다 —
    # 도면 위에는 캡션을 두지 않는다(2026-11-03 사용자 요청 — 여백 걷기). 고정 기준일은 도구 줄 제목
    # 옆 칩이다. epoch: 층·저장본·편집본 세대·이 층 캔버스·요소·Main 설비명 위치·**편집 대상 호기
    # 목록**. 하나라도 바뀌면 브라우저가 새 값으로 다시 선다. 같으면 진행 중인 편집과 확대 배율을
    # 지킨다. 호기 목록은 기준일로도 바뀐다(도면 이탈일이 지난 호기가 빠진다) — 빠뜨리면 브라우저가
    # 옛 목록을 쥔 채 「이 편집기에 없는 호기」로 적용 전체가 거부된다. 숨은 모듈(묶음 바둑판의 칸만
    # 차지)도 기준일로 바뀐다 — 목록에 넣는다.
    roster = hashlib.sha256(
        "|".join(
            [f"{item['id']}:{int(bool(item['placed']))}" for item in inputs.items]
            + [f"ghost:{ghost['id']}" for ghost in inputs.ghosts]
        ).encode()
    ).hexdigest()[:16]
    epoch = "|".join(
        (
            building,
            floor,
            revision_token(latest_snapshot),
            str(equipment_buffer_generation()),
            f"{canvas[0]:g}x{canvas[1]:g}",
            floor_layout_fingerprint(marks, group_labels, stack),
            roster,
            f"sheet{int(st.session_state.get(SHEET_APPLIED_KEY, 0))}",
        )
    )
    editor_key = f"space_layout_editor_{building}_{floor}"
    # 「호기 정보」 창(epoch 밖) — 편집본의 이 층 행 + 편집기 호기. 칸 고치기는 설비 마스터 표와
    # 같은 칸 · 같은 잠금이다(같은 표 조건 `grid_context` 와 줄마다 잠금 갈래 한 벌 — 2026-11-12
    # 시안 보드 답 5-4).
    sheet = _edit_sheet(status, key, inputs.items, sheet_csv)
    context = grid_context(
        equipment_session,
        equipment_session.save_basis(),
        edit_mode,
        latest_snapshot=latest_snapshot,
        floor_states=floor_states,
        master=frames[1],
        floor_canvases=canvases,
        today=today,
    )
    sheet_locks = unit_lock_kinds(context, frames[1], _saved_frames()[1], pending_unit_renames())
    submission = render_space_layout_editor(
        key=editor_key,
        epoch=epoch,
        title=f"{building} {floor}",
        inputs=inputs,
        canvas=canvas,
        floor=key,
        # 「다른 층으로 보내기」 목록은 사용 층(과 지금 층 — 편집기가 자기 층은 뺀다)이다. epoch
        # 밖이라 남이 층을 꺼도 다음 회차에 목록만 준다. 적용 검사(`parse_editor_apply`)는 30개
        # 그대로다.
        floors=selectable_floor_keys(floor_states, keep=key),
        marks=marks,
        group_labels=group_labels,
        new_unit=options,
        as_of=as_of,
        # 층 캔버스는 공용 값이라 가정 설비 시나리오에서 끈다(설계 8-4 — 서버도 아래에서 거부).
        canvas_editable=edit_mode.canvas,
        canvas_lock=None if edit_mode.canvas else CANVAS_LOCK_REASON,
        # 캔버스를 고치는 회차만 — 다른 가정 설비 시나리오의 이 층 배치 차이보다 작게 줄이지 못한다
        # (줄이면 그 시나리오의 다음 저장이 막힌다 — 설계 6-4).
        overlay_extents=(
            load_layout_overlay_extent(equipment_database_path, *key).scenario_extents()
            if edit_mode.canvas
            else ()
        ),
        # 겹친 순서는 공식 배치에서만 바꾼다(가정 배치 차이는 요소 차례를 담지 않는다 — 보드 7-4).
        order_editable=edit_mode.order,
        order_lock=None if edit_mode.order else ORDER_LOCK_REASON,
        raised=raised_ids(stack, marks),
        # 왼쪽 칸 범례는 채우기 뜻만(편집 화면은 테·덧표시를 그리지 않고 편집본은 저장본과 대수가
        # 다르다).
        legend={"entries": space_legend_entries(None, choice=effective_choice), "asOf": ""},
        pending_save=pending_save,
        sheet=sheet,
        sheet_edit=sheet_edit_data(sheet, frames[1], context=context, locks=sheet_locks),
        sheet_refused=_sheet_refused(editor_key, epoch),
        sheet_verdict=_sheet_verdict(editor_key, epoch),
        # 창에서 고친 칸을 브라우저가 잠깐 모아 「확인만」 — 콜백이 본문보다 먼저 판정하고 새로 막힌
        # 칸을 알림창 · Alarm 에 낸다. 그린 편집본 세대와 다르면(그 사이 편집본이 바뀜) 버린다.
        on_sheet_check=partial(
            _check_sheet_request,
            editor_key,
            epoch,
            equipment_buffer_generation(),
            frames[1],
            context,
            sheet_locks,
            canvases,
            sheet_ids_of(sheet),
            today,
        ),
        focus=focus,
    )
    if submission is None:
        return
    submitted = _submission_print(submission.payload)
    if submission.stale:
        # 방금 받아들인 적용과 같은 입력이면 같은 단추를 한 번 더 누른 꼬리다 — 이미 얹었다(첫
        # 적용의 성공 알림은 알림 칸이 다시 그린다, `write_guard.just_submitted`).
        if not just_submitted(editor_key, submitted):
            _refuse_apply(
                "편집기가 새 값으로 다시 서는 사이에 누른 적용이라 반영하지 않았습니다.",
                kind="warning",
            )
        return
    try:
        applied = parse_editor_apply(
            submission.payload,
            editor_ids={str(item["id"]) for item in inputs.items},
            master_ids=set(frames[1][EQUIPMENT_ID_COLUMN].dropna().astype(str).str.strip()),
            floor=key,
            floors=ALL_FLOORS,
            canvas=canvas,
            unit_options=options,
            editor_groups={str(item["group"]) for item in inputs.items if item.get("group")},
            # 놓이거나 자리·크기가 바뀐 모듈 묶음은 정본 바둑판 규칙과 견줘 바로잡거나 거부한다.
            # 숨은 모듈은 그 칸을 차지하고 묶음과 함께 옮겨진다.
            editor_items=inputs.items,
            editor_ghosts=inputs.ghosts,
            # 편집본에 없지만 새 설비명으로 쓸 수 없는 이름 — 설비 마스터에서 지우고 저장 안 한
            # 저장본 이름, 설비 마스터에 없는 설비명을 가리키는 비가동 일정.
            reserved=reserved_names(
                latest_snapshot.equipment, frames[1], frames[2], pending_unit_renames()
            ),
            sheet_ids=sheet_ids_of(sheet),
            current_marks=marks,
        )
        if applied.stack is not None and not edit_mode.order:
            # 단추를 잠갔지만 옛 화면이 보낸 순서(두 겹 — 저장소도 가정 역할의 순서를 거부한다).
            raise ValueError(ORDER_LOCK_REASON)
        if applied.created and not edit_mode.new_units:
            # 폼을 껐지만 옛 화면이 보낸 적용 — 새 호기는 낡은 리비전 위 저장에서 막힌다.
            raise ValueError(new_unit_reason or "새 호기를 넣지 않습니다.")
        if applied.canvas is not None and not edit_mode.canvas:
            # 칸을 껐지만 옛 브라우저가 보낸 캔버스 값(두 겹 — 설계 8-4).
            raise ValueError(CANVAS_LOCK_REASON)
        if applied.canvas is not None:
            # 편집기 하한(다른 가정 설비 시나리오의 이 층 배치 차이)의 서버 쪽 겹 — 낡은 편집기 ·
            # 옛 화면이 그보다 작게 보낸 캔버스(줄이면 그 시나리오의 다음 저장이 막힌다 — 설계 6-4).
            behind = load_layout_overlay_extent(equipment_database_path, *key).scenarios_outside(
                applied.canvas
            )
            if behind:
                raise ValueError(_overlay_canvas_message(applied.canvas, behind))
        next_canvases = {**canvases, **({key: applied.canvas} if applied.canvas else {})}
        master = apply_layout_edits(
            frames[1],
            applied,
            floor=key,
            canvases=next_canvases,
            default_canvas=(DEFAULT_CANVAS_WIDTH, DEFAULT_CANVAS_HEIGHT),
        )
        # 「호기 정보」 창에서 고친 칸 — 설비 마스터 표와 같은 다듬기 · 잠금 · 묶음 같이 쓰기 ·
        # 규칙(표와 같은 인자 — 캔버스 · 오늘)이다. 칸은 옛 이름(편집기에 실린 이름)으로 오므로 이름
        # 바꿈보다 앞이다. 막힌 칸이 있으면 적용 전체를 받지 않는다.
        sheet_check: SheetCheck | None = None
        if applied.cells:
            sheet_check = check_sheet_cells(
                master,
                applied.cells,
                columns=FLOOR_TABLE_COLUMNS,
                context=context,
                locks=sheet_locks,
                floor_canvases=next_canvases,
                today=today,
            )
            if not sheet_check.ok:
                raise _SheetCellsRefused(sheet_check)
            master = sheet_check.master
        # 이름 바꿈은 배치 변경(옛 이름으로 온다) 뒤에 얹고 비가동 일정의 설비명도 함께 바꾼다.
        master, downtime = apply_name_changes(master, frames[2], applied.renames)
        # 저장 때와 같은 검사를 지금 한다 — 저장 단추에서야 막히면 무엇이 문제인지 멀어진다.
        # 「캔버스 밖」 만은 이 층을 본다 — 다른 층의 밖 호기(`EQ-18`)가 이 층을 넓히는 적용을
        # 막지 않게. 층마다 넓혀 두면 「배치 저장」 이 마스터 전체를 한 번에 검사한다
        # (2026-11-12 Space 보드 답 1-4 — 캔버스는 이 칸 하나다).
        prepared = prepare_equipment_master(master)
        require_floor_inside_canvas(prepared, key, next_canvases)
        if applied.renames:
            prepare_downtime_for_prepared_equipment(downtime, prepared)
        # Main 설비명 위치 — 실린 모듈 묶음은 보낸 위치로(처음 위치면 행 없음), 이름을 바꾼 묶음은
        # 새 이름으로 따라간다.
        sizes = module_group_sizes(inputs.items, inputs.ghosts)
        next_labels = next_group_labels(group_labels, applied, sizes)
    except _SheetCellsRefused as refused:
        _refuse_sheet_cells(editor_key, epoch, refused.check)
        return
    except ValueError as exc:
        _refuse_apply(f"적용하지 못했습니다: {bootstrap_error_message(exc)}")
        return
    stored_canvas = floor_canvases.get(key)
    base = (
        stored_canvas,
        floor_layout_fingerprint(stored_marks, stored_labels, stored_stack_keys),
    )
    # 알림 표지 dict 는 세션에 얹기 전에 받아 둔다 — 그 뒤 세션 칸 접근은 둘째 누름의 회차에 끊길 수
    # 있다.
    notices = notice_marks()
    replace_equipment_buffer((frames[0], master, downtime))
    # 이 적용이 옮기거나 빼거나 보낸 모듈 묶음의 적용 뒤 모양 — 저장 검사가 그 모양 그대로인 묶음을
    # 편집기 결과로 보고 통과시킨다(설비 마스터의 모듈 좌표·크기 막기, `saved_master_violations`).
    touched = {change.unit_id for change in (*applied.changes, *applied.hidden_moves)}
    moved_groups = {
        applied.group_renames.get(str(row["group"]), str(row["group"]))
        for row in (*inputs.items, *inputs.ghosts)
        if row.get("group") in sizes and str(row["id"]) in touched
    }
    stage_editor_module_layouts(module_layouts(master, moved_groups))
    if applied.renames:
        stage_unit_renames(
            compose_renames(pending_unit_renames(), applied, saved=latest_snapshot.equipment)
        )
        follow_unit_renames(applied.unit_renames, applied.group_renames)
    # 창에서 고쳐 적용한 칸(따라간 묶음 형제 포함) — 저장 상자가 「호기 정보 칸 n건」 으로 센다.
    # 앞서 둔 칸도 이번 이름 바꿈을 따라간다.
    if sheet_check is not None or applied.unit_renames:
        stage_sheet_cells(
            sheet_check.written if sheet_check is not None else (),
            renames=applied.unit_renames,
        )
    if sheet_check is not None:
        st.session_state[SHEET_APPLIED_KEY] = int(st.session_state.get(SHEET_APPLIED_KEY, 0)) + 1
    if applied.canvas is not None:
        unchanged = applied.canvas == (
            stored_canvas or (DEFAULT_CANVAS_WIDTH, DEFAULT_CANVAS_HEIGHT)
        )
        stage_floor_canvas(key, None if unchanged else applied.canvas, base=base)
    if applied.marks is not None:
        unchanged = marks_fingerprint(applied.marks) == marks_fingerprint(stored_marks)
        stage_floor_marks(key, None if unchanged else applied.marks, base=base)
    if next_labels != group_labels:
        stage_floor_group_labels(
            key, None if next_labels == stored_labels else next_labels, base=base
        )
    if applied.stack is not None:
        # 비교는 편집기에 실린 설비명(+ 이번 새 호기)으로 하고, 둘 꼴은 이번 이름 바꿈을 따라간다.
        # 호기 차례를 손대지 않은 적용(올림만 바꿈)은 층의 호기 차례를 굳히지 않고, 차례를 바꾼
        # 적용도 편집기 밖 호기(숨은 모듈 포함 — 묶음은 형제 곁)의 자리를 지킨다(`staged_stack`).
        received_ids = [str(item["id"]) for item in received.items]
        order_ids = received_ids + [unit.unit_id for unit in applied.created]
        order_groups = {
            str(item["id"]): str(item["group"]) if item.get("group") else None
            for item in (*received.items, *received.ghosts)
        }
        after_marks = applied.marks if applied.marks is not None else marks
        staged = staged_stack(
            applied.stack, base=stack, ids=order_ids, groups=order_groups, marks=after_marks
        )
        unchanged = same_stack(
            staged, stored_stack, ids=order_ids, groups=order_groups, marks=after_marks
        )
        stage_floor_stack(
            key, None if unchanged else renamed_stack(staged, applied.unit_renames), base=base
        )
    moved_layout = bool(
        applied.changes
        or applied.hidden_moves
        or applied.created
        or applied.canvas is not None
        or applied.marks is not None
        or next_labels != group_labels
        or applied.stack is not None
    )
    if moved_layout:
        # 배치를 바꾼 적용 — 그때의 역할(공식 배치 · 이 시나리오의 가정 배치)을 찍는다. 저장이 쓰기
        # 잠금 안의 역할과 대조한다(그 사이 남의 발행이면 막힌다 — 설계 6-2).
        stamp_layout_role(equipment_session.layout_role)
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
    # 목록이 줄기 전에 비활성 층으로 보낸 호기 — 받되(저장 검사 그대로, S5) 알린다.
    sent_to = {change.move_to for change in applied.changes if change.move_to is not None}
    sent_note = "".join(
        f" 보낸 층 {with_topic_particle(floor_label(target))} 비활성 층입니다 — 호기는 그 층에 "
        "들어가고 Space 목록·도면에서 숨습니다."
        for target in FLOOR_KEYS
        if target in sent_to and target in inactive_floors
    )
    # 가정 배치로 가는 것은 배치를 바꾼 적용뿐이다 — 이름 바꿈만이면 공통 대장으로 간다(E2E r6).
    overlay_note = (
        f" 저장하면 {_scenario_place()}의 가정 배치로 들어가고 공식 배치는 바뀌지 않습니다."
        if equipment_session.layout_role == "overlay" and moved_layout
        else ""
    )
    # 창 칸만 고친 적용은 배치가 아니다 — 「배치를 …」 이라 하지 않는다.
    cells_only = sheet_check is not None and not moved_layout and not applied.renames
    sheet_note = _sheet_applied_note(sheet_check, lead=cells_only)
    _note_applied(
        notices,
        editor_key,
        submitted,
        (
            f"{building} {floor} {sheet_note}"
            if cells_only
            else f"{building} {floor} 배치를 편집본에 적용했습니다."
        )
        + " 저장해야 다른 사람 화면에 반영됩니다."
        + overlay_note
        + renamed
        + ("" if cells_only else sheet_note)
        + sent_note,
    )
    st.rerun()


def _refuse_apply(message: str, *, kind: FlashKind = "error") -> None:
    """편집기(층 · FAB) 적용 거부 — 편집기 아래 글 상자 대신 알림창 · Alarm 으로 낸다(`FL-04` · 다시
    서는 사이의 누름은 `FL-03`). 거부 글이 편집기 아래 보이는 칸 밖에 서 보이지 않았다(2026-11-12
    Space 시안 보드 답 5-6 메모 「즉시 막고, 알람으로」 의 같은 꼴 — 설계 규칙 UI-NTF-03 예외). 담고
    한 번 더 돈다 — 머리 알림 칸이 그 회차에 보낸다. 편집기는 같은 epoch 라 브라우저의 편집이
    남는다."""
    queue_flash(SPACE_FLASH_KEY, markdown_safe_tildes(message), kind=kind, popup_only=True)
    st.rerun()


def _overlay_canvas_message(canvas: tuple[float, float], names: Sequence[str]) -> str:
    """편집기 적용이 보낸 캔버스가 다른 가정 설비 시나리오의 이 층 배치 차이보다 작을 때의 거부 글 —
    편집기 하한 까닭(「가정 설비 시나리오 「이름」 배치」)과 같은 이름 꼴이고 이름은 `quoted` 로
    막는다(알림창 마크다운 자리)."""
    shown = " · ".join(quoted(name) for name in names)
    return (
        f"캔버스 {canvas[0]:g} × {canvas[1]:g} 밖에 가정 설비 시나리오 {shown} 배치가 남습니다 — "
        "그 배치보다 작게 줄이지 않습니다."
    )


class _SheetCellsRefused(Exception):
    """「호기 정보」 창에서 고친 칸이 막혀 적용 전체를 받지 않는다(`check_sheet_cells`). 적용값
    검증의 `ValueError` 와 길을 나눈다 — 막힌 칸은 편집기에 빨간 칸으로 돌려준다."""

    def __init__(self, check: SheetCheck) -> None:
        super().__init__("호기 정보 칸이 막혔습니다")
        self.check = check


def _sheet_applied_note(check: SheetCheck | None, *, lead: bool) -> str:
    """적용 알림의 창 칸 몫 — 「「호기 정보」 칸 n개 …」 + 같이 바뀐 묶음 형제 줄 수. `lead` 면 문장
    머리다."""
    if check is None:
        return ""
    asked = sum(1 for verdict in check.verdicts if not verdict.blocked)
    siblings = len({unit for unit, _, _ in check.followers})
    together = f" 묶음 형제 {siblings}줄도 함께 바뀝니다." if siblings else ""
    if lead:
        return f"「호기 정보」 칸 {asked}개를 편집본에 적용했습니다.{together}"
    return f" 「호기 정보」 칸 {asked}개도 넣었습니다.{together}"


def _refuse_sheet_cells(editor_key: str, epoch: str, check: SheetCheck) -> None:
    """막힌 창 칸으로 적용을 거부한다 — 판정을 세션에 두어 다음 회차 편집기가 막힌 칸을 빨갛게
    짚고(같은 epoch 라 고친 칸은 그대로다), 알림창 · Alarm 에 사건 `EQ-25` 를 담는다. 편집기 data 는
    그린 뒤에야 판정이 나오므로 한 번 더 돈다(성공 적용과 같은 꼴)."""
    st.session_state[SHEET_REFUSED_KEY] = {
        "editor": editor_key,
        "epoch": epoch,
        "nonce": uuid.uuid4().hex[:12],
        **verdict_payload(check),
    }
    # 칸 「확인만」 이 같은 칸 · 같은 글로 이미 알렸으면 다시 알리지 않는다 — 칸 확인은
    # 「적용」 보다 먼저 닿는다(칸을 떠나며 곧바로 보낸 것 · 「적용」 이 같은 틱에 먼저 보낸 묶음).
    # 이 거부 뒤로는 브라우저가 「적용」 때의 seq 까지 확인 기다림을 걷어 같은 칸을 다시 묻지
    # 않는다.
    seen = blocked_keys(_sheet_verdict(editor_key, epoch))
    _alert_blocked_cells(
        [
            verdict
            for verdict in check.blocked
            if (verdict.cell.unit, verdict.cell.column, verdict.cell.text, verdict.rule) not in seen
        ],
        cause="「적용」 누름",
    )
    st.rerun()


def _alert_blocked_cells(blocked: Sequence[CellVerdict], *, cause: str) -> None:
    """막힌 창 칸을 알림창 · Alarm 사건 `EQ-25` 로 낸다 — 무엇을 · 어디서(「{설비명} {칸} {글} —
    {까닭}」, UI-NTF-06). 그리지 않는다(다음 표지 자리가 보낸다)."""
    lines = [blocked_line(verdict) for verdict in blocked]
    if not lines:
        return
    short = lines[0] if len(lines) == 1 else f"{lines[0]} 외 {len(lines) - 1}칸"
    alerts.event(
        "EQ-25",
        text=short,
        full="「호기 정보」 창에서 고친 칸을 막았습니다.\n" + "\n".join(lines),
        cause=cause,
        detail=", ".join(sorted({verdict.rule for verdict in blocked})),
    )


def _check_sheet_request(
    editor_key: str,
    epoch: str,
    generation: int,
    master: pd.DataFrame,
    context: GridContext,
    locks: Mapping[str, tuple[str, ...]],
    canvases: FloorCanvasMap,
    sheet_ids: frozenset[str],
    today: date,
    payload: Mapping[str, Any],
) -> None:
    """`on_sheetCheck_change` 이 넘긴 창 칸 「확인만」 요청을 판정한다(콜백 — 본문보다 먼저 돈다).

    편집본은 고치지 않는다 — 판정(`check_sheet_cells`, 표와 같은 인자)을 세션에 두어 다음 회차
    편집기 data `sheetVerdict`(요청의 마운트 · seq 를 실음 — 브라우저는 그 마운트가 마지막으로 보낸
    seq 의 것만 받는다)로 돌려주고, **새로** 막힌 칸(같은 편집기 · epoch · 마운트의 앞 판정에 없던
    칸 · 글 · 규칙)만 알림창 · Alarm 사건 `EQ-25` 로 낸다. 앞 판정은 요청의 `base`(브라우저에서 고친
    칸이 마지막으로 빈 seq — 처음 상태로 · 되돌리기로 칸이 0개가 되면 묻지 않고 판정을 걷는다)보다
    뒤의 seq 일 때만 쓴다 — 칸을 비운 뒤 같은 칸에 같은 막힌 값을 다시 치면 다시 알린다. 잇달아 친
    확인(앞 판정을 받기 전)은 같은 base 라 앞 판정을 쓴다. 다시 선 편집기(새 마운트 — seq 가
    처음부터 다시 오른다)는 앞 마운트의 판정을 쓰지 않는다. 그린 회차의 편집본 세대와 지금 세대가
    다르면(그 사이 편집본이 바뀜 — 다음 회차에 편집기가 새 epoch 로 선다) 버린다. 꼴이 어긋난 요청도
    조용히 버린다 — 「적용」 이 같은 판정을 한 번 더 한다."""
    if equipment_buffer_generation() != generation:
        return
    try:
        cells = parse_sheet_cells(payload.get("cells"), sheet_ids=sheet_ids)
        check = check_sheet_cells(
            master,
            cells,
            columns=FLOOR_TABLE_COLUMNS,
            context=context,
            locks=locks,
            floor_canvases=canvases,
            today=today,
        )
    except (ValueError, TypeError, KeyError):
        return
    previous = st.session_state.get(SHEET_VERDICT_KEY)
    base = payload.get("base", 0)
    since = base if isinstance(base, int) and not isinstance(base, bool) else 0
    mount = payload.get("mount")
    mount_id = mount if isinstance(mount, str) else ""
    seen = (
        blocked_keys(previous)
        if isinstance(previous, Mapping)
        and previous.get("editor") == editor_key
        and previous.get("epoch") == epoch
        and previous.get("mount", "") == mount_id
        and int(previous.get("seq") or 0) > since
        else frozenset()
    )
    st.session_state[SHEET_VERDICT_KEY] = {
        "editor": editor_key,
        "epoch": epoch,
        "mount": mount_id,
        "seq": int(payload["seq"]),
        **verdict_payload(check),
    }
    _alert_blocked_cells(
        [
            verdict
            for verdict in check.blocked
            if (verdict.cell.unit, verdict.cell.column, verdict.cell.text, verdict.rule) not in seen
        ],
        cause="「호기 정보」 칸 확정",
    )


def _sheet_verdict(editor_key: str, epoch: str) -> dict[str, Any] | None:
    """이 편집기 · 이 epoch 의 창 칸 「확인만」 판정(편집기 data `sheetVerdict`), 없으면 None. 다른
    epoch 의 판정은 버린다."""
    value = st.session_state.get(SHEET_VERDICT_KEY)
    if not isinstance(value, Mapping):
        return None
    if value.get("editor") != editor_key or value.get("epoch") != epoch:
        st.session_state.pop(SHEET_VERDICT_KEY, None)
        return None
    return {
        "epoch": epoch,
        "mount": str(value.get("mount") or ""),
        "seq": int(value.get("seq") or 0),
        "blocked": list(value.get("blocked") or ()),
        "follow": list(value.get("follow") or ()),
    }


def _sheet_refused(editor_key: str, epoch: str) -> dict[str, Any] | None:
    """이 편집기 · 이 epoch 의 막힌 창 칸 판정(편집기 data `sheetRefused`), 없으면 None. 다른
    epoch 의 판정은 버린다 — 새 도면에서는 고친 칸이 비었다."""
    value = st.session_state.get(SHEET_REFUSED_KEY)
    if not isinstance(value, Mapping):
        return None
    if value.get("editor") != editor_key or value.get("epoch") != epoch:
        st.session_state.pop(SHEET_REFUSED_KEY, None)
        return None
    return {
        "epoch": epoch,
        "nonce": str(value.get("nonce")),
        "blocked": list(value.get("blocked") or ()),
        "follow": list(value.get("follow") or ()),
    }


def _submission_print(payload: Mapping[str, Any]) -> str:
    """편집기 적용값의 입력 지문 — 같은 적용을 두 번 보냈는지 가린다(epoch 포함)."""
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()


def _note_applied(
    notices: dict[str, NoticeMark], editor_key: str, submitted: str, message: str
) -> None:
    """받아들인 편집기 적용을 적고(`note_submission`) 성공 알림을 담는다. 알림은 표지에도 적는다 —
    브라우저가 새 epoch 를 받기 전에 같은 「적용」 을 한 번 더 누르면 그 회차가 옛 epoch 의 같은
    적용을 받는다. 그 회차는 경고하지 않고(`just_submitted`) 알림 칸이 이 알림을 다시 그린다
    (2026-10-27 E2E — 성공 알림이 사라지고 「반영하지 않았습니다」 만 남았다)."""
    note_submission(editor_key, submitted)
    note_notice(notices, SPACE_FLASH_KEY, markdown_safe_tildes(message))
    _queue_space_flash(message)


def _render_fab_editor(
    link_stats: dict[str, dict[str, str | None]],
    on_open: Callable[[FloorKey, bool], None],
    *,
    pending_save: bool = False,
) -> None:
    """FAB 전체 배치 편집기. 대기분(없으면 저장본, 그것도 없으면 기본 배치)을 그리고, `적용` 이
    오면 검증해 세션 대기분에 얹는다(저장 전). 설비 편집본과 무관하다. 비활성 층 블록은 회색으로
    그리고(`link_stats` 의 `inactive`) 옮기기·크기·연결 바꾸기는 되며 [열기] 만 꺼진다(`on_open` 이
    서버에서도 거른다). epoch 에 층 사용 상태를 넣지 않는다 — 남이 층을 꺼도 적용 전 편집을 잃지
    않게."""
    pending = pending_fab_layout()
    stored_canvas, stored_marks = effective_fab_layout(fab_profile, fab_stored_marks)
    canvas = pending.canvas if pending is not None and pending.canvas else stored_canvas
    marks: tuple[FabLayoutMark, ...] = (
        pending.marks if pending is not None and pending.marks is not None else stored_marks
    )
    # 편집 안내(끌어 놓아 고치고 「적용」, 층 블록의 연결 층·색·[열기], S.PKG 아닌 자리는
    # 영역·글자)는 Guide 가, 키는 도구 줄 「단축키」 가 말한다(도면 위에는 캡션을 두지 않는다 —
    # 2026-11-03 사용자 요청). epoch: 그리는 도면(대기분 또는 저장본)과 저장본. 적용하면 대기분이,
    # 남이 저장하면 저장본이 바뀌어 브라우저가 새 값으로 다시 선다. 블록 대수는 epoch 밖이다.
    epoch = "|".join(
        (
            "fab-edit",
            fab_layout_fingerprint(canvas, marks),
            fab_layout_fingerprint(stored_canvas, stored_marks),
        )
    )
    submission = render_fab_layout_editor(
        key=FAB_EDITOR_KEY,
        epoch=epoch,
        canvas=canvas,
        marks=marks,
        link_stats=link_stats,
        on_open=on_open,
        pending_save=pending_save,
        open_confirm=floor_open_confirm(),
    )
    if submission is None:
        return
    submitted = _submission_print(submission.payload)
    if submission.stale:
        # 방금 받아들인 적용과 같은 입력이면 같은 단추를 한 번 더 누른 꼬리다(층 편집기와 같다).
        if not just_submitted(FAB_EDITOR_KEY, submitted):
            _refuse_apply(
                "그 사이 FAB 도면이 바뀌어(예: 다른 화면에서 저장) 편집기를 새 값으로 다시 "
                "불러왔습니다. 방금 누른 적용은 반영하지 않았으니 다시 고친 뒤 적용하세요.",
                kind="warning",
            )
        return
    try:
        applied = parse_fab_editor_apply(submission.payload, canvas)
        next_canvas = applied.canvas or canvas
        next_marks = applied.marks if applied.marks is not None else marks
        if applied.marks is None:
            # 영역만 바꿨다 — 지금 요소가 새 영역 안인지 저장 때와 같은 검사를 지금 한다.
            prepare_fab_layout_marks([mark.editor_payload() for mark in next_marks], next_canvas)
        # 요소를 모두 지웠으면 기본 배치를 그린다 — 그것도 영역 안이어야 한다(저장 때와 같은 검사).
        require_fab_layout_fits(next_canvas, next_marks)
    except ValueError as exc:
        _refuse_apply(f"적용하지 못했습니다: {bootstrap_error_message(exc)}")
        return
    # 저장값과 같아진 쪽은 대기분에서 뺀다. 견주는 기준은 그리는 저장값(요소가 없으면 기본
    # 배치)이고, 저장 때 대조할 본 값은 실제 저장 행이다(캔버스 행이 없으면 None, 요소가 없으면 빈
    # 목록의 지문).
    base = (
        fab_profile.canvas_size if fab_profile is not None else None,
        fab_marks_fingerprint(fab_stored_marks),
    )
    notices = notice_marks()
    stage_fab_layout(
        None if next_canvas == stored_canvas else next_canvas,
        None
        if fab_marks_fingerprint(next_marks) == fab_marks_fingerprint(stored_marks)
        else next_marks,
        base=base,
    )
    _note_applied(
        notices,
        FAB_EDITOR_KEY,
        submitted,
        "S.PKG FAB 전체 배치를 이 세션에 적용했습니다. 저장해야 다른 사람 화면에 반영됩니다.",
    )
    st.rerun()


# 사이드바 「Space 도면」 상자 채우기(2026-11-03 사용자 요청 — 레이아웃 위 요소: `S.PKG FAB 전체`
# › 층 · `배치 편집` · `공식과 견주기` — 배치 줄 · 일정 없는 호기 줄은 2026-11-04 결정 보드 답으로
# 상태 알림이다, 위 「상자의 자리」). 위젯 key 는 옮기기 전 그대로다(세션 값·화면 확인이 산다).
# 자리를 옮기는 것은 모두 콜백이다(재실행 한 번). 안의 위젯은 범위를 따르고, FAB 에만 서는 줄은
# 자리 줄 밑 「설비 찾기」 와 가정 설비 시나리오의 「공식으로 바꾸기」 다 — 줄 수가 바뀐 회차는
# `page_box_reveal` 이 상자가 보이게 굴린다(결정 기록 「Space 설비 찾기」).
# 자리 줄 밑은 줄마다 위젯 하나이고 줄 사이는 Streamlit 기본 칸 틈 그대로다 — 토글
# 줄끼리의 간격이 같다(2026-11-12 Space 보드 답 1-4 「각 버튼의 간격 일정하게」). 캔버스 폭 ·
# 높이는 상자가 아니라 「배치 편집」 왼쪽 칸 「캔버스」 다(같은 답 — 「캔버스 편집 버튼은
# 지우고」). FAB 잠근 까닭 — 샘플 화면, 가정 설비 시나리오(FAB 은 공식에서만 — G5).
fab_lock = (
    "샘플 데이터를 보는 중에는 FAB 배치를 고치지 않습니다." if showing_sample else FAB_LOCK_REASON
)
editing = False
fab_editing = False
with space_box:
    st.markdown(f":material/map: {SPACE_BOX_TITLE}")
    # 자리 줄 — `FAB 전체` › `층 바로 가기`(30개 층). FAB 에서는 고르기 칸이 비어 있고 층을 고르면
    # 그 층이 열린다. 줄마다 이름 줄을 달지 않는다 — 단추 · 고르기 칸 글이 하는 일을
    # 말한다(2026-11-09 사용자 검수 P1-5 「자리, 도면 문구 제거」 · 설계 규칙 UI-TXT-01).
    with st.container(
        horizontal=True, gap="small", vertical_alignment="center", key="space_box_place_row"
    ):
        st.button(
            "FAB 전체",
            icon=":material/domain:",
            type="primary" if selected is None else "secondary",
            key="space_status_fab_breadcrumb",
            on_click=_show_fab_overview,
            help="S.PKG FAB 전체 배치로 돌아갑니다.",
        )
        # 선택지는 사용 층과 지금 연 층(비활성이어도 — 이 칸이 「지금 어디인가」 를 말하게)이다.
        # 글자는 「C1 3F」 그대로다 — 라벨에 상태를 넣으면 남이 그 층을 다시 켤 때 브라우저가 옛
        # 글자를 되보낸다(AGENTS 9장). 비활성이라는 말은 층 상세의 배너가 한다. 비활성 층으로 옮기는
        # 길은 층 목록 표 「비활성 층」 이다.
        floor_labels = [
            floor_label(key) for key in selectable_floor_keys(floor_states, keep=selected)
        ]
        jump_key = f"{FLOOR_JUMP_PREFIX}{floor_param(selected) if selected is not None else 'fab'}"
        if floor_state_draft_pending():
            # 층 사용 편집 초안이 있는 동안 — 바로 가기가 그 초안을 버리므로 팝오버 안 「변경을
            # 버리고 열기」 체크 뒤에 고른다(같은 화면 「공식으로 바꾸기」 팝오버와 같은 꼴 — 설계
            # 규칙 UI-STA-02 · UI-NTF-09). 잃을 것이 없으면 지금처럼 바로 고른다.
            discard_key = f"{jump_key}_discard"
            with st.popover(
                "층 바로 가기",
                icon=":material/warning:",
                key=f"{jump_key}_popover",
                width="stretch",
            ):
                discard = st.checkbox(FLOOR_OPEN_DISCARD_LABEL, key=discard_key)
                st.selectbox(
                    "층 바로 가기",
                    options=floor_labels,
                    index=None,
                    placeholder="층 바로 가기",
                    key=jump_key,
                    on_change=_jump_to_floor,
                    args=(jump_key, discard_key),
                    label_visibility="collapsed",
                    width="stretch",
                    disabled=not floor_labels or not discard,
                )
        else:
            st.selectbox(
                "층 바로 가기",
                options=floor_labels,
                index=floor_labels.index(floor_label(selected)) if selected is not None else None,
                placeholder="층 바로 가기",
                key=jump_key,
                on_change=_jump_to_floor,
                args=(jump_key,),
                label_visibility="collapsed",
                width="stretch",
                disabled=not floor_labels,
            )
    if selected is None:
        # 설비 찾기 — 자리 줄 바로 밑 한 줄(FAB 전체만). 후보는 FAB 블록 · 층 목록 대수와 같은
        # 표에서 층이 정해진 설비명이다(층 미정은 열 층이 없어 뺀다). 글자는 설비명 그대로다 — 층 ·
        # 상태를 넣으면 남이 바꿀 때 브라우저가 옛 글자를 되보낸다(AGENTS 9장). 비슷한 이름은
        # Streamlit 기본 거름(퍼지 — 친 글자가 차례대로 든 이름을 맞음 점수 차례로)이 띄운다. 층
        # 사용 편집 초안이 있는 동안은 바로 가기와 같은 팝오버 꼴이다(설계 규칙 UI-STA-02 ·
        # UI-NTF-09).
        # 후보의 자리는 연 층이 그릴 날로 가른다 — 층 배치 편집 토글은 FAB 회차에 걷혀 연 층은 늘
        # 보기이므로 「필요 단축」 이면 오늘이다. 이 회차와 날이 다른 것은 FAB 배치 편집 중(필요
        # 단축이 쉬어 세션 기준일)뿐이고, 그때만 그날 표를 한 번 더 낸다(같은 캐시 함수).
        search_as_of = today if layer_requested and not no_fleet else as_of
        search_targets = _search_targets(
            space_rows
            if search_as_of == as_of
            else _space_rows(
                get_space_equipment_status(
                    equipment,
                    downtime,
                    as_of=search_as_of,
                    equipment_digest=space_equipment_digest,
                )
            )
        )
        search_names = list(search_targets)
        search_args = (
            UNIT_SEARCH_KEY,
            search_targets,
            search_as_of,
            layer_requested and not no_fleet,
        )
        if floor_state_draft_pending():
            search_discard_key = f"{UNIT_SEARCH_KEY}_discard"
            with st.popover(
                UNIT_SEARCH_LABEL,
                icon=":material/warning:",
                key=f"{UNIT_SEARCH_KEY}_popover",
                width="stretch",
            ):
                search_discard = st.checkbox(FLOOR_OPEN_DISCARD_LABEL, key=search_discard_key)
                st.selectbox(
                    UNIT_SEARCH_LABEL,
                    options=search_names,
                    index=None,
                    placeholder=UNIT_SEARCH_LABEL,
                    key=UNIT_SEARCH_KEY,
                    on_change=_find_unit,
                    args=(*search_args, search_discard_key),
                    label_visibility="collapsed",
                    width="stretch",
                    disabled=not search_names or not search_discard,
                )
        else:
            st.selectbox(
                UNIT_SEARCH_LABEL,
                options=search_names,
                index=None,
                placeholder=UNIT_SEARCH_LABEL,
                key=UNIT_SEARCH_KEY,
                on_change=_find_unit,
                args=search_args,
                label_visibility="collapsed",
                width="stretch",
                disabled=not search_names,
            )
    # 도면 줄 — 「배치 편집」 토글 하나. 설비 · Space 저장 등급이 아니면 세우지 않는다(숨김).
    if not can_edit_layout:
        st.session_state[EDIT_MODE_KEY] = False
        st.session_state[FAB_EDIT_MODE_KEY] = False
    elif selected is None:
        # FAB 배치 편집 — 설비 저장본이 없어도 켠다(FAB 는 설비 리비전과 무관한 현행값, 결정 2).
        # 샘플 화면· 가정 설비 시나리오에서는 끈다. 잠글 때는 **값도 끈다** — 켜 둔 채 잠그면
        # 스위치는 켜짐인데 보기 전용 도면이 그려져 화면이 서로 다른 말을 했다(2026-10-05 E2E).
        # 적용해 둔 대기분은 그대로다(어느 세션에서나 저장된다).
        if not fab_editable:
            st.session_state[FAB_EDIT_MODE_KEY] = False
        fab_editing = (
            st.toggle(
                "배치 편집",
                key=FAB_EDIT_MODE_KEY,
                disabled=not fab_editable,
                help=(
                    fab_lock
                    if not fab_editable
                    else "층 블록·영역·글자를 끌어 놓아 자리·크기를 고치고, 층 블록의 "
                    "연결 층과 색을 고릅니다. 적용한 변경은 저장하기 전까지 이 세션에만 "
                    "있습니다. " + LAYER_REST_HELP
                ),
            )
            and fab_editable
        )
    elif editable:
        editing = st.toggle(
            "배치 편집",
            key=EDIT_MODE_KEY,
            help=(
                "호기·반입구·문·영역을 끌어 놓아 자리와 크기를 고칩니다. 적용한 변경은 "
                "저장하기 전까지 이 세션에만 있습니다. " + LAYER_REST_HELP
            ),
        )
    else:
        # 꺼진 단추 — 까닭은 풍선이다. 설비 저장본이 있으면 바로 아래 표지 곁에 「최신 rM 불러오기」
        # 가 선다. 저장본이 없으면(설비 샘플 화면 · 호기 없음 — 편집본이 서지 않는다) 그 까닭이다 —
        # 줄 수와 자리가 화면마다 같다(설계 규칙 UI-PRF-03).
        if buffer_frames is not None:
            locked_help = literal_markdown(edit_mode.lock_reason) if edit_mode.lock_reason else None
        else:
            locked_help = SAMPLE_LAYOUT_LOCK if showing_sample else NO_FLEET_LAYOUT_LOCK
        st.toggle(
            "배치 편집",
            value=False,
            key=LOCKED_EDIT_TOGGLE_KEY,
            disabled=True,
            help=locked_help,
        )
    if (
        selected is None
        and not showing_sample
        and equipment_session.is_assumption
        and not equipment_session.unmerged
    ):
        # 가정 설비 시나리오 — FAB 자리의 「공식으로 바꾸기」(설계 8-4 표). 세션을 옮기는 일이라
        # 등급과 상관없이 모두에게 선다 — 편집 권한 `edit_mode.fab`(등급 밖이면 늘 거짓)으로
        # 가르지 않는다. 일정 없이 연 회차(`unmerged` — 옛 배포 흔적)는 세우지 않는다 — 공식으로
        # 옮겨도 같은 까닭으로 합쳐지지 않는다(1단계 규칙 그대로).
        _render_switch_to_official(SWITCH_TO_OFFICIAL_KEY)
    if buffer_frames is not None and can_edit_layout:
        # 층 배치 편집이 잠긴 회차의 표지(「최신 rM 불러오기」)·배치 빨리 감기 표지 — `배치 편집`
        # 바로 아래(FAB 에서도 선다).
        _render_edit_lock_line()
    # 견주기 — 이름 줄 없이 토글 하나(라벨이 이름이다). 층 배치 편집 중에는 견주지 않는다(편집기에는
    # 보내지 않는다).
    compare_lock = _compare_lock_reason(selected is not None and editable and editing)
    if compare_lock is None:
        compare_on = st.toggle(
            COMPARE_LABEL, key=COMPARE_KEY, persist_state="session", help=COMPARE_HELP
        )
    else:
        st.toggle(
            COMPARE_LABEL, value=False, key=COMPARE_LOCKED_KEY, disabled=True, help=compare_lock
        )
        compare_on = False
    # 반입 일정 — 견주기 바로 아래 토글 하나(라벨이 이름이다). 층 보기에서만 그린다.
    arrival_lock = (
        ARRIVAL_FAB_LOCK
        if selected is None
        else ARRIVAL_EDIT_LOCK
        if editable and editing
        else None
    )
    if arrival_lock is None:
        arrival_on = st.toggle(
            ARRIVAL_LABEL, key=ARRIVAL_KEY, persist_state="session", help=ARRIVAL_HELP
        )
    else:
        st.toggle(
            ARRIVAL_LABEL, value=False, key=ARRIVAL_LOCKED_KEY, disabled=True, help=arrival_lock
        )
        arrival_on = False

# 저장 안 한 배치 상자의 자리는 늘 서 있다(내용만 비었다 찼다). 상자가 첫 적용에 새로
# 서거나 저장·버리기로 사라질 때 아래 층 상세·FAB 상자의 순번이 밀리면, Streamlit 은 요소를
# key 가 아니라 순번으로 갈아 끼우므로 편집기를 새로 마운트한다. 그 사이 본문 높이가 화면
# 높이로 무너져 스크롤이 맨 위로 튀고, 브라우저에 둔 편집기 상태(서랍·배율)도 잃는다. 높이는
# 따로다 — 배치 편집 중에는 머리 줄을 늘 세워 첫 적용 · 저장 · 버리기에 도면이 밀리지 않는다.
save_row_reserved = editing or fab_editing
# 「배치 저장」 상자는 설비 · Space 저장 등급에만 선다(실무자는 Space 에서 비가동을 고치지 않는다).
panel_drawn = can_edit_layout and (
    save_row_reserved or buffer_frames is not None or pending_fab_layout() is not None
)
unsaved_panel = UnsavedPanel()
with st.container(key="space_unsaved_layout_slot"):
    if panel_drawn:
        unsaved_panel = _render_unsaved_layout_panel(buffer_frames, reserve=save_row_reserved)
# 저장 안 한 배치 상자를 그렸는가 — 스크롤 고정 중 편집기가 「저장 안 한 배치가 있습니다」 한 줄을
# 단다(상자가 화면 밖이다).
pending_save = unsaved_panel.drawn
# 겹침 · 중복 블록은 상태 알림이다 — 상자가 없는 회차에도 같은 자리에서 부른다(표지 자리 수가
# 회차마다 같다).
report_layout_warnings(equipment_session, unsaved_panel.warnings, unsaved_panel.doubled)
# 시나리오 바꾸기 실패·저장 오류 자리. 자리는 늘 선다(알림이 생기고 사라질 때 아래 층 상세·FAB
# 도면이 밀리지 않게). 시나리오 바꾸기 실패는 늘 여기서 한 번 보이고, 저장 오류는 상자가 없는
# 회차에만 여기서 보인다. 층 배치 편집 잠금 줄(「최신 rM 불러오기」)은 사이드바 「Space 도면」
# 상자의 `배치 편집` 아래다.
with st.container(key="space_edit_lock_slot"):
    render_flash(SWITCH_ERROR_KEY)
    save_error = None if panel_drawn else st.session_state.pop(SAVE_ERROR_KEY, None)
    if isinstance(save_error, str):
        st.error(markdown_safe_tildes(save_error))

# 필요 단축 보기의 본문 자리 — 못 읽음 마크 · 쉼 표지만 선다(목표 확보율은 사이드바 조회 조건
# 패널 줄, 흐리게 · 기준 달은 `Space 조건` 카드 — 2026-11-09 사용자 검수 g05). 자리는 늘 선다 —
# 빈 칸은 높이가 없다(테두리를 주지 않는다). 끈 회차는 칸만 세우고 아무것도 부르지
# 않는다(AGENTS 5장 9 — 시뮬레이션 쪽 부름 0). 쉬는 회차(배치 편집 중)는 사이드바 목표 줄만 잠근
# 채 세우고(켜고 끌 때 아래 「Space 도면」 상자가 밀리지 않게 — 설계 규칙 UI-PRF-03), FAB 편집이면
# 까닭 한 줄을 더한다 — 층 상세는 편집기 위 캡션이 같은 글을 적어 여기는 비운다(한 화면에 한 번).
space_layer: SpaceLayer | None = None
with st.container(
    horizontal=True, vertical_alignment="center", gap="small", key="space_shortening_toolbar"
):
    if layer_active:
        level = render_level_field()
        loaded = load_space_layer(
            saved=shortening_saved,
            sample=using_sample_equipment,
            show_sample=showing_sample,
            has_snapshot=latest_snapshot is not None,
            database_path=equipment_database_path,
            today=today,
            level=level,
            unmerged=equipment_session.unmerged,
        )
        if isinstance(loaded, ShorteningStop):
            render_layer_stop(loaded)
        else:
            space_layer = loaded
    elif layer_requested and layer_editing:
        render_level_field(resting=True)
        if selected is None:
            _render_layer_rest_caption()
# 필요 단축 FAB 요약(공정소분류 필터를 따름 — 결정 D11). 비활성 층은 층 대수를 싣지 않는다.
layer_scope = frozenset(selected_processes) if selected_processes else None
layer_summary: FabSummary | None = (
    fab_layer_summary(
        space_layer.layer,
        counted_equipment,
        processes=layer_scope,
        inactive=frozenset(inactive_floors),
    )
    if space_layer is not None
    else None
)
# 기준 달 한 줄은 카드 자리(위)에 채운다.
if space_layer is not None and layer_basis_slot is not None:
    with layer_basis_slot:
        render_layer_basis(equipment_session, space_layer, sample=showing_sample)
# 링크 공정 알림 — 「도면에서 보기」 로 온 공정이 공정 필터 밖이면 사건 알림 `EQ-24` 를 담는다(도면
# 위 표지 줄은 없다 — 2026-11-09 사용자 보드 T10). 그리지 않고 바로 아래 늘 부르는 표지 자리
# (`RS-02` 상태 · `alerts.flush()`)가 같은 회차에 보낸다.
if space_layer is not None:
    report_arrival_filter(selected_processes, selected, shared_process.values())
elif not layer_active:
    forget_arrival_note()
# 맞대지 못한 공정 — 필요 단축 일정과 같은 상태 알림 `RS-02`(같은 계획 · 범위 · 내용). 보기를
# 그린 회차에만 내고, 그 밖의 회차는 같은 자리에서 `alerts.flush()` 로 한 자리를 채운다(본문 끝
# 팝업 호스트 앞 표지 자리 수가 회차마다 같다 — AGENTS 9장 「알림 칸」).
if space_layer is not None:
    report_layer_unmatched(
        space_layer,
        revision=(
            (latest_snapshot.revision.revision_id, latest_snapshot.revision.revision_no)
            if latest_snapshot is not None and not using_sample_equipment
            else (None, None)
        ),
    )
else:
    alerts.flush()

if selected is None:
    # FAB 로 돌아오면 층 상세에서 누른 호기와 「설비 찾기」 맞춤 대상은 풀린다(층을 바꾼 것과 같다).
    st.session_state.pop(SPACE_PICKED_KEY, None)
    UNIT_FOCUS.clear()
    placements = floor_placements(
        counted_equipment, unplaced_equipment, located_equipment, _canvas_of
    )
    # FAB 전체는 층 도면과 같은 편집기의 보기 전용이다(scope="fab"). 카드 없이 배치·미배치·
    # 레이아웃 제외가 뷰어 도구 줄 오른쪽 한 줄 요약이다. 층 미정 미배치는 층 목록 표 어디에도
    # 들지 않아 따로 단다.
    fab_summary = (
        f"배치 {_units(equipment_unit_total(counted_equipment))} · "
        f"미배치 {_units(equipment_unit_total(unplaced_equipment))} · "
        f"레이아웃 제외 {_units(equipment_unit_total(excluded_equipment))}"
    )
    if location_unknown.any():
        fab_summary += (
            " · 미배치 중 동·층 미정 "
            f"{_units(equipment_unit_total(unplaced_equipment.loc[location_unknown]))}"
        )
    # 합계는 모든 층이다(가용설비 현황 대수와 맞는다). 비활성 층에 남은 배치·미배치는 끝에 따로
    # 말한다 — 사용 층 표 합 + 비활성 층 + 동·층 미정 = 배치 + 미배치.
    inactive_units = sum(
        placement.placed + placement.unplaced
        for placement in placements
        if placement.key in inactive_floors
    )
    if inactive_units > 0:
        fab_summary += f" · 비활성 층 {_units(inactive_units)}"
    fab_summary = _filter_mark() + fab_summary
    # 보기는 저장본이다(저장된 요소가 없으면 기본 배치). 저장 안 한 FAB 편집은 편집기와 상자가
    # 말한다.
    fab_canvas, fab_marks = effective_fab_layout(fab_profile, fab_stored_marks)
    # 「공식과 견주기」 를 켜면 층마다 공식과 자리가 다른 설비 수 — 층 목록 칸과 블록 풍선 한 줄.
    # 층 상세 견주기와 같이 그리는 호기(공정 필터를 지난 것)만 센다 — 같은 표의 배치대수와 맞게.
    unit_differences = (
        floor_unit_differences(
            equipment_session,
            shown=set(space_equipment[EQUIPMENT_ID_COLUMN].dropna().astype(str)),
        )
        if compare_on
        else {}
    )
    # 같은 회차의 겹침 — 공식과 자리가 다른 호기가 든 겹친 쌍(블록 풍선 「겹침 n쌍」).
    unit_overlaps = floor_moved_overlaps(equipment_session, space_equipment) if compare_on else {}
    # 필요 단축 보기를 켠 동안 층 블록 셋째 줄과 층 목록 표 칸 넷(비활성 층에는 싣지 않는다). epoch
    # 밖이라 목표·필터를 바꿔도 배율이 그대로다.
    layer_counts = (
        fab_floor_counts(
            space_layer.layer,
            counted_equipment,
            not_placed,
            processes=layer_scope,
            inactive=frozenset(inactive_floors),
        )
        if space_layer is not None
        else None
    )
    short_lines = (
        {
            key: short_line
            for key, count in layer_counts.items()
            if (short_line := floor_short_line(count)) is not None
        }
        if layer_counts is not None
        else None
    )
    block_stats = floor_block_stats(
        placements,
        inactive={key: inactive_label(reason) for key, reason in inactive_floors.items()},
        layout_differences=unit_differences,
        layout_overlaps=unit_overlaps,
        short_lines=short_lines,
    )
    # 비활성 층 블록은 눌러도 열지 않는다(브라우저가 거르고 서버도 거른다 — 그린 회차의 집합).
    open_active_floor = partial(_open_unless_inactive, frozenset(inactive_floors))
    # FAB 도면 — 테두리 상자·머리 줄 없이 편집기/뷰어가 본문 폭을 쓴다(2026-11-03 사용자 요청).
    # 제목은 도구 줄 제목, 배치 편집은 사이드바 「Space 도면」 상자다. 자리는 늘 서는 칸이다.
    with st.container(key="space_fab_stage"):
        if fab_editing:
            _render_fab_editor(block_stats, open_active_floor, pending_save=pending_save)
        else:
            render_fab_layout_viewer(
                key=FAB_VIEWER_KEY,
                # 도면(캔버스·요소)과 층 사용 상태가 바뀔 때만 새로 선다 — 비활성 블록의 초점·역할은
                # 블록을 세울 때 정해진다. 보던 배율은 잃지 않는다(FAB 의 보기 층은 늘 같다). 블록
                # 대수·기준일·미확인 대수는 epoch 밖이라 기준일·필터가 바뀌면 글자만 다시 쓴다.
                epoch="|".join(
                    (
                        "fab",
                        fab_layout_fingerprint(fab_canvas, fab_marks),
                        floor_states_fingerprint(floor_states),
                    )
                ),
                canvas=fab_canvas,
                marks=fab_marks,
                link_stats=block_stats,
                summary=fab_summary,
                on_open=open_active_floor,
                as_of=as_of,
                today=today,
                as_of_range=as_of_bounds,
                unconfirmed=_unconfirmed_count(),
                on_as_of=_set_space_as_of,
                pending_save=pending_save,
                # 층 사용 편집 초안이 있으면 블록을 열기 전에 묻는다(epoch 밖).
                open_confirm=floor_open_confirm(),
            )
    # 필요 단축 요약·추가 호기 상자 — 자리는 늘 선다(켜고 끌 때 아래 key 있는 층 목록 표가 밀리지
    # 않게).
    with (
        st.container(key="space_shortening_fab_slot"),
        # 표 위 작은 단추 줄(내려받기 포함)은 설비 화면 내려받기 등급(관리자부터)에만 선다.
        grade_ui.toolbar_scope("equipment.export", "space_shortening_fab_tools_v1"),
    ):
        if space_layer is not None and layer_summary is not None:
            render_fab_layer_summary(
                space_layer,
                layer_summary,
                [
                    unit
                    for unit in space_layer.layer.virtuals
                    if layer_scope is None or unit.process in layer_scope
                ],
            )
    if exited_count > 0:
        # 값 한 마디 + 풍선 — 왜 세지 않는지는 풍선이 말한다(설계 규칙 UI-TXT-04).
        st.caption(
            f":material/logout: 반출/이설 마침 {_units(exited_count)} 제외",
            help=(
                f"기준일 {as_of.isoformat()}에 반출/이설(없으면 정지)을 마친 호기는 공간에 없어 "
                "배치·미배치·레이아웃 제외 어디에도 세지 않습니다."
            ),
        )

    # 층 목록 표. 층마다 배치·미배치·점유율을 견주는 자리이고, 층 바로 가기와 함께 키보드로 층을
    # 여는 길이다(행에 초점을 두고 Shift+Space). 행을 고르면 그 층이 열린다. 비활성 층은 맨 아래
    # 접힌 「비활성 층 n개」 로 내려가고 표 머리 `사용 편집` 이 층 사용 상태를 고친다 — 공용
    # 설정이라 공식 설비 시나리오에서만 연다(Q3 — G5 와 같은 까닭). 샘플 fleet 화면에서도 잠근다.
    # 표 위 작은 단추 줄(내려받기 포함)은 설비 화면 내려받기 등급(관리자부터)에만 선다.
    with grade_ui.toolbar_scope("equipment.export", "space_floor_list_tools_v1"):
        render_space_floor_list(
            database_path=equipment_database_path,
            placements=placements,
            canvas_text=_canvas_text,
            states=floor_states,
            unit_counts=lambda: floor_unit_counts(_today_status()),
            editable=not showing_sample and edit_mode.floor_state,
            on_open=_open_floor,
            locked_reason=None if showing_sample else FLOOR_STATE_LOCK_REASON,
            # 덧붙임 칸 — 「공식과 견주기」 를 켜면 「공식과 다름」(사용·비활성 두 표), 필요 단축
            # 보기를 켠 동안은 칸 넷(사용 층 표만). 함께 켜지면 이 차례로 기본 칸 뒤에 선다.
            extra_columns=(
                *(
                    (
                        FloorListColumn(
                            COMPARE_COLUMN,
                            {
                                placement.key: unit_differences.get(placement.key, 0)
                                for placement in placements
                            },
                            st.column_config.NumberColumn(
                                format="localized", help=COMPARE_COLUMN_HELP
                            ),
                        ),
                    )
                    if compare_on
                    else ()
                ),
                *(
                    layer_columns(layer_table_columns(layer_counts))
                    if layer_counts is not None
                    else ()
                ),
            ),
        )

else:
    selected_building, selected_floor = selected
    # 「설비 찾기」 로 연 첫 회차의 맞춤 대상 — 꺼내 비우고 이 회차 도면(보기 · 배치 편집)에만
    # 싣는다.
    search_focus = _take_unit_focus(selected)
    floor_equipment = (
        located_equipment.loc[
            located_equipment["동"].eq(selected_building)
            & located_equipment["층"].eq(selected_floor)
        ]
        .copy()
        .reset_index(drop=True)
    )
    # 「호기 정보」 창 「CSV」 의 도면에 선 호기(옛 도면 아래 내려받기와 같은 칸 · 줄 — 보기 · 편집
    # 모두).
    floor_sheet_csv = floor_csv(floor_equipment, building=selected_building, floor=selected_floor)
    layout_profile = load_floor_layout_profile(
        equipment_database_path, selected_building, selected_floor
    )
    canvas_width, canvas_height = (
        layout_profile.canvas_size
        if layout_profile is not None
        else (DEFAULT_CANVAS_WIDTH, DEFAULT_CANVAS_HEIGHT)
    )
    # 비활성 층을 연 회차(층 목록 표 「비활성 층」·주소)의 배너. 자리는 늘 선다 — 남이 층을 켜고
    # 끌 때 아래 층 상세가 밀리지 않게. 사유는 사람이 적은 글이라 글자 그대로 막는다.
    with st.container(key="space_floor_inactive_notice_slot"):
        selected_reason = floor_states.reason_of(selected)
        if selected_reason is not None:
            reason_text = literal_markdown(inactive_label(selected_reason))
            # 자리에는 표지와 사유(값)만, 빠지는 곳과 다시 켜는 곳은 풍선이다(설계 규칙 UI-TXT-01 ·
            # UI-TXT-04).
            st.caption(f":material/block: **비활성 층** · {reason_text}", help=INACTIVE_FLOOR_HELP)

    floor_counted = counted_equipment.loc[
        counted_equipment["동"].eq(selected_building) & counted_equipment["층"].eq(selected_floor)
    ]
    floor_unplaced = unplaced_equipment.loc[
        unplaced_equipment["동"].eq(selected_building) & unplaced_equipment["층"].eq(selected_floor)
    ]
    occupancy = occupancy_ratio(floor_equipment, canvas_width, canvas_height)
    floor_unknown_here = unplaced_equipment["동"].isna() | (
        unplaced_equipment["동"].eq(selected_building).fillna(False)
        & unplaced_equipment["층"].isna()
    )
    # 층 화면은 카드 없이 배치도가 화면을 쓴다(2026-10-01 사용자 결정). 배치·미배치·점유율은 뷰어
    # 도구 줄 오른쪽 한 줄 요약이다. 층 미정 미배치는 이 층 미배치에 세지 않고 따로 말한다.
    summary = (
        f"배치 {_units(equipment_unit_total(floor_counted))} · "
        f"미배치 {_units(equipment_unit_total(floor_unplaced))} · 점유율 {occupancy:.1%}"
    )
    if floor_unknown_here.any():
        summary += (
            f" · 층 미정 미배치 "
            f"{with_topic_particle(_units(equipment_unit_total(unplaced_equipment.loc[floor_unknown_here])))}"
            " 배치 편집 미배치 칸에"
        )
    summary = (
        _filter_mark(
            emptied=floor_counted.empty
            and floor_unplaced.empty
            and _floor_units_before_filter(selected)
        )
        + summary
    )

    # 층 도면 — 테두리 상자·머리 줄 없이 편집기/뷰어가 본문 폭을 쓴다(2026-11-03 사용자 요청).
    # 제목은 도구 줄 제목, 배치 편집은 사이드바 「Space 도면」 상자, 범례는 편집기 왼쪽 칸이다.
    # 자리는 늘 서는 칸이다.
    with st.container(key="space_floor_stage"):
        # 보기 회차는 이 층 행 전체(세는 행과 페이더 범위의 그리는 행을 모두 품는다)의 경계 날짜를
        # 한 번 구해 범례 대수와 도면 payload 가 나눠 쓴다. 편집 중에는 편집본으로 편집기가 따로
        # 구한다.
        viewing = not (editable and editing)
        floor_status = space_equipment.loc[
            space_equipment["동"].eq(selected_building).fillna(False).astype(bool)
            & space_equipment["층"].eq(selected_floor).fillna(False).astype(bool)
        ]
        # 도면에서 누른 호기(이 층의 것만). 그 사이 이름이 바뀌었거나 공정소분류 필터로 빠져
        # 이 층 행에 없으면 푼다.
        picked_unit = _picked_unit(selected)
        # 이번 회차에 도면에서 누른 것인가 — 칩 밖 공정의 호기를 누르면 칩을 푼다(아래).
        picked_now = take_unit_pick()
        picked_rows = (
            picked_unit_rows(floor_status, picked_unit) if picked_unit is not None else None
        )
        if picked_rows is not None and picked_rows.empty:
            st.session_state.pop(SPACE_PICKED_KEY, None)
            picked_unit = picked_rows = None
        floor_boundaries = (
            get_space_unit_boundaries(floor_status, downtime, today=today) if viewing else None
        )
        # 필요 단축 보기 — 이 층에 오늘 그려지는 행의 표시·배지·목록. 페이더 범위 합집합(뷰어
        # roster)이 아니다 — 켠 동안 기준일은 오늘 고정이라 지난 12개월 안에 나간 호기는 도면에
        # 없고, FAB 층 대수(오늘 배치 행)와 같은 축이어야 공정 칩·추가N 이 두 화면에서 같다(결정 D8
        # 「그려진 층」). 공정 칩 값은 도면을 칠하기 전에 세션에서 읽는다(칩 위젯은 도면 아래
        # 칸이다). 선택지 밖이면 위젯 전에 None 을 적는다.
        shown_layer: FloorLayer | None = None
        if space_layer is not None and floor_boundaries is not None:
            layer_rows = floor_status.loc[
                drawn_in_range(floor_status, floor_boundaries, start=as_of)
            ]
            focus = valid_focus(
                selected,
                set(layer_rows["공정소분류"].dropna().astype(str).str.strip())
                if "공정소분류" in layer_rows.columns
                else set(),
            )
            floor_loose = not_placed.loc[
                not_placed["동"].eq(selected_building).fillna(False).astype(bool)
                & not_placed["층"].eq(selected_floor).fillna(False).astype(bool)
            ]
            shown_layer = floor_layer(
                space_layer.layer,
                layer_rows,
                floor_loose,
                focus=focus,
                dim_others=layer_dim,
                inactive=selected in inactive_floors,
            )
            # 목표를 바꿔 칩 공정이 「단축 없음」 이 됐거나 칩 밖 공정의 호기를 눌렀으면 칩을 풀고
            # 이 층 모든 공정으로 다시 낸다(칩 위젯·도면 payload 전).
            if release_process_chip(
                selected,
                space_layer.layer.level,
                shown_layer,
                picked_processes=(
                    picked_unit_processes(picked_rows)
                    if picked_now and picked_rows is not None
                    else None
                ),
            ):
                shown_layer = floor_layer(
                    space_layer.layer,
                    layer_rows,
                    floor_loose,
                    focus=None,
                    dim_others=layer_dim,
                    inactive=selected in inactive_floors,
                )
        # 누른 호기는 필요 단축 칸만 쓴다 — 그 보기가 서지 않은 회차(끈 층 보기·배치 편집)에는 풀어
        # 둔다. 뷰어는 그 동안 누르기를 보내지 않으므로(`pick_to_server`) 남겨 두면 다시 켤 때 낡은
        # 호기가 도면의 고르기를 덮는다. 켜는 회차에는 브라우저가 지금 고른 호기를 한 번 보낸다.
        if shown_layer is None:
            st.session_state.pop(SPACE_PICKED_KEY, None)
            picked_unit = picked_rows = None
        # 뷰어 payload 는 머리 줄 앞에서 구한다 — 범례와 도면이 한 회차 안에서 붙어 나가야 페이더를
        # 놓은 뒤 브라우저가 둘을 한 번에 맞춘다(그 사이에 payload 를 만들면 범례만 먼저 바뀐다).
        viewer_inputs = (
            _floor_viewer_inputs(
                selected,
                floor_status,
                floor_boundaries,
                shown_layer.looks if shown_layer is not None else None,
            )
            if floor_boundaries is not None
            else None
        )
        # 범례(편집기 왼쪽 칸 「범례」 — epoch 밖). 보기는 기준일의 색·테·덧표시별 대수(미확인은
        # 오늘 기준 설비 수)다. 편집 중에는 편집본을 그리므로 저장본의 대수를 달지 않고 채우기 뜻만
        # 보인다(편집기가 그 꼴로 받는다).
        legend: dict[str, Any] | None = None
        if floor_boundaries is not None:
            if shown_layer is not None:
                # 필요 단축 — 구간 대수(목록 줄과 같은 축)·임박 테·흐림과 지금의 테·덧표시 칸.
                legend_entries = shortening_legend_entries(
                    shown_layer.counts,
                    space_legend_counts(
                        floor_counted, floor_boundaries, choice=effective_choice, as_of=as_of
                    ),
                    dim=layer_dim,
                )
            else:
                # 켠 동안 계획을 못 읽은 회차는 상자가 모두 기본 회색이고 뷰어가 지연·보관 면을
                # 끈다(고정 줄 회차 — D12) — 채우기 칸 없이 테·덧표시만(도면에 없는 빨강·검정
                # 견본을 세우지 않는다).
                legend_entries = space_legend_entries(
                    space_legend_counts(
                        floor_counted, floor_boundaries, choice=effective_choice, as_of=as_of
                    ),
                    choice=effective_choice,
                    fills=not layer_active,
                )
            legend = {"entries": legend_entries, "asOf": legend_as_of(as_of)}
        if editing and buffer_frames is not None:
            _render_layout_editor(
                buffer_frames,
                selected_building,
                selected_floor,
                pending_save=pending_save,
                sheet_csv=floor_sheet_csv,
                focus=search_focus,
            )
        else:
            if viewer_inputs is None:
                # 편집 토글은 켜졌는데 편집기가 서지 않은 회차(보통은 오지 않는다).
                viewer_inputs = _floor_viewer_inputs(
                    selected,
                    floor_status,
                    get_space_unit_boundaries(floor_status, downtime, today=today),
                )
            marks, viewer_labels, items, roster, viewer_stack = viewer_inputs
            render_space_layout_viewer(
                key=f"space_layout_viewer_{selected_building}_{selected_floor}",
                # 저장본·캔버스·요소·그리는 호기(조건 카드 필터, 페이더 범위)가 바뀌면 새로 선다.
                # 기준일·색 기준·그룹 체크만 바뀌면 같은 epoch 다 — 날짜는 epoch 에 넣지 않는다
                # (기준일은 epoch 밖의 `asOf`, 색은 호기마다의 `fill`·`ink`). 브라우저는 바뀐 것만
                # 다시 칠하고 보던 배율을 지킨다. 저장본 쌍 토큰은 편집이 잠긴 회차에도 넣는다 —
                # 같은 epoch 회차에 브라우저는 상자 기하(자리·크기)를 쥔 것대로 지키므로, 잠긴 두
                # 쌍을 오가거나 잠긴 회차에 남이 공통을 저장하면 옛 좌표가 남는다(설계 8-1·검토 F1).
                epoch="|".join(
                    (
                        "view",
                        selected_building,
                        selected_floor,
                        "sample" if using_sample_equipment else revision_token(latest_snapshot),
                        f"{canvas_width:g}x{canvas_height:g}",
                        floor_layout_fingerprint(marks, viewer_labels, viewer_stack),
                        roster,
                    )
                ),
                items=items,
                raised=raised_ids(viewer_stack, marks),
                canvas=(canvas_width, canvas_height),
                floor=(selected_building, selected_floor),
                marks=marks,
                group_labels=viewer_labels,
                summary=summary,
                as_of=as_of,
                today=today,
                as_of_range=as_of_bounds,
                on_as_of=_set_space_as_of,
                picked=picked_unit,
                on_pick=partial(_pick_unit, selected),
                # 「공식과 견주기」 — epoch 밖이라 켜고 꺼도 다시 마운트하지 않는다. 그리는
                # 호기(공정 필터·일정 없음을 지난 것)만 견준다.
                compare=(
                    compare_payload(
                        equipment_session,
                        selected,
                        shown=set(space_equipment[EQUIPMENT_ID_COLUMN].dropna().astype(str)),
                        inactive=frozenset(inactive_floors),
                    )
                    if compare_on
                    else None
                ),
                # 필요 단축 보기 — 배지와 기준일 고정 줄(epoch 밖, 켠 동안만 키가 실린다). 계획을 못
                # 읽은 회차도 켠 동안이면 고정 줄이다 — 기준일이 오늘로 고정이라 페이더가 움직이지
                # 않는다(상자는 모두 기본 회색 — R5).
                badges=shown_layer.badges if shown_layer is not None else None,
                as_of_pinned=PINNED_NOTE if layer_active else None,
                legend=legend,
                pending_save=pending_save,
                # 「호기 정보」 창(epoch 밖) — 이 층 행(공정 필터 뒤) 가운데 기준일에 도면에서
                # 빠지지 않은 것. 「도면」 칸은 도면에 선 호기면 배치다.
                sheet=_view_sheet(floor_status, floor_equipment, floor_sheet_csv),
                pick_to_server=shown_layer is not None,
                # 「반입 일정」 — epoch 밖, 켠 회차에만 키가 실린다.
                arrival_dates=arrival_on,
                # 「설비 찾기」 맞춤(epoch 밖) — 연 첫 회차에만 실린다. 그 날 숨은 호기면 브라우저가
                # 맞추지 않고 알려 온다(알림창).
                focus=search_focus,
                on_focus_hidden=partial(_search_hidden, selected, as_of),
                # 「레이아웃 인쇄」 제목 칸의 설비 시나리오 글(머리 띠 꼬리와 같은 글) · 가정 배치
                # 표지(epoch 밖).
                print_scenario=equipment_header_suffix(equipment_session.label()),
                print_assumption=equipment_session.is_assumption,
                on_print_note=partial(_print_note, selected),
            )
    # 필요 단축 보기 칸 — 바깥은 늘 서는 테두리 없는 칸이고 켠 동안만 안쪽 테두리 칸이 선다(빈 칸에
    # 테두리를 주지 않는다 — 끈 동안 빈 테두리가 선다).
    with (
        st.container(key="space_shortening_slot"),
        grade_ui.toolbar_scope("equipment.export", "space_shortening_tools_v1"),
    ):
        if space_layer is not None and shown_layer is not None:
            render_floor_layer_panel(
                selected,
                shown_layer,
                space_layer,
                picked_unit=picked_unit,
                picked_rows=picked_rows,
                key_of=unit_keys_by_name(floor_status),
                picked_key=SPACE_PICKED_KEY,
                filtered_out=layer_summary.filtered_out if layer_summary is not None else 0,
            )
    # 호기 칸과 층 CSV 는 도면 위 「호기 정보」 창 안이다(2026-11-03 사용자 요청 — 「하단이 아니라
    # 편집기 안에서」, 2026-11-04 Space 결정 보드 답 — CSV 단추도 창 안으로). 도면 아래에는 아무것도
    # 두지 않는다.
# Space 화면 팝업 호스트 — 필요 단축 보기의 목표 확보율 팝업(값 칸은 사이드바 조회 조건 패널 줄 —
# 검수 보드 p-target-form)을 본문 끝 한 자리에서 연다(사이드바 `with` 안에서 팝업을 열지 않는다).
# 매 앱 전체 회차 빠짐없이 부르고, 팝업은 값 칸이 서는(보기를 그리는) 회차에만 넘긴다.
SPACE_DIALOG_HOST.render(
    {value: body for value, (body, _) in LEVEL_DIALOGS.items()} if layer_active else {},
    widget_keys={value: keys for value, (_, keys) in LEVEL_DIALOGS.items()},
)
# 되살아난 층 사용 초안을 버린 회차 — 버린 수를 다음 회차 알림 칸에 담는다(아래 어느 다시 돌기보다
# 먼저 — 담기 전에 끊기면 말없이 버린 꼴이 된다).
if floor_dropped is not None:
    queue_floor_state_notice(floor_dropped)
# 남의 저장으로 앱 머리(변경 칩 · 화면 탭 점)가 센 편집을 버린 회차 — 머리를 새로 그리려 한 번 더
# 돈다.
rerun_if_head_stale()
# 호기 없는 화면에 남은 「필요 단축」 을 기본 값으로 적은 회차 — 사이드바 줄을 걷으려 한 번 더 돈다.
# 층 사용 초안을 버린 회차도 같다(머리 점 · 칩). 모든 위젯을 그린 뒤라 그 회차의 위젯 값을 잃지
# 않는다.
if sidebar_rows_stale or floor_dropped is not None:
    st.rerun()
