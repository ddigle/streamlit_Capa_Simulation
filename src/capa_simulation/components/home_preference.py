# Purpose: HOME LOB 표시 조건 카드·제목 줄과 설정 팝업 Preference 편집기를 그려 저장한다.

"""HOME 사이드바 `LOB 표시 조건` 카드, `Capa LOB 현황` 제목 줄, 「HOME 설정」 팝업의 Preference
편집기(앞 네 탭).

**화면을 보는 조건(선행 B/O·선행 입고·확보율 보정·GAP·상세·EDP·Past Data·제품별 비중 단위)은
사이드바 조건 카드**다(2026-09-29 사용자 결정 — 전에는 제목 줄과 Preference 의 `표시 기준` 상자에
흩어져 있었다). 카드 맨 위는 주요 Case 칩이다(2026-11-02 — `home_main_case_chips`, 부르는 쪽이
넘긴다). Preference 편집기(전에는 HOME 본문 `Preference` 탭, 2026-11-02 부터 사이드바 「HOME 설정」
팝업 안 — `home_settings`)는 비교 시나리오·주요 Case(`home_main_cases`)·확보율 판정 기준·선행
B/O·선행 입고 실적·`Capa 요약`·Top5 대역·주요공정·확보율 보정·공정 그룹(`process_group_editor`)
이고, 저장은 모두 공용 프로필 교체다. 팝업 안 네 탭에 쓰는 묶음대로 나눠
선다(`render_home_preference` — 2026-11-04 사용자 검수 home-u01). 저장 버튼은 편집 칸 **위**다.
설명은 Guide(`guides/home.md`)다.

토글 **값은 계산보다 먼저** 필요하고 **위젯은 계산 뒤에** 그려진다. 그래서 `app_pages/home.py`
는 위젯이 쓰는 세션 키를 직접 읽고, 여기서는 같은 키로 위젯을 만든다. 키와 기본값은 UI
의존성이 없는 `home_state` 에서 가져온다.
"""

from __future__ import annotations

import hashlib
import html
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from math import isclose
from pathlib import Path
from typing import NoReturn

import pandas as pd
import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from capa_simulation import alerts
from capa_simulation.components.condition_field import condition_field
from capa_simulation.components.data_error_mark import render_data_error
from capa_simulation.components.dialog_host import DialogBody, DialogHost
from capa_simulation.components.flash import pending_flash, queue_flash, render_flash
from capa_simulation.components.grade_hooks import in_fragment, on_press, viewer_can
from capa_simulation.components.home_dimensions import DASHBOARD_TITLE_LINE_PX
from capa_simulation.components.home_main_cases import render_main_case_picker
from capa_simulation.components.literal_markdown import literal_markdown, quoted
from capa_simulation.components.monthly_table_base import text_width_units
from capa_simulation.components.process_group_editor import render_process_group_editor
from capa_simulation.components.process_labels import ProcessLabels, get_process_labels
from capa_simulation.components.profile_caption import (
    HasProfileVersion as VersionedProfile,
)
from capa_simulation.components.profile_caption import render_profile_heading
from capa_simulation.components.revision_label import revision_label
from capa_simulation.components.saved_note import (
    mark_note_saved,
    mark_note_saved_again,
    note_placeholder,
    ready_note_field,
)
from capa_simulation.components.state_alerts import AlertScope
from capa_simulation.components.tab_state import OpenTab
from capa_simulation.components.table_toolbar import (
    SheetFile,
    SheetMake,
    download_menu_key,
    render_download_pair,
    render_sheet_make,
    toolbar_clearance,
    toolbar_room_css,
)
from capa_simulation.components.write_guard import (
    SEEN_MISSING_MESSAGE,
    SeenToken,
    held_notice,
    held_profile_conflict,
    is_own_save,
    note_notice,
    note_profile_conflict,
    notice_marks,
    own_save_marks,
    profile_conflict_marks,
    queue_refusal,
    remember_own_save,
    remember_seen,
    save_once,
    seen,
    take_refusal,
)
from capa_simulation.design import tokens
from capa_simulation.home_state import (
    ADVANCE_SHIPMENT_TOGGLE_KEY as ADVANCE_SHIPMENT_TOGGLE_KEY,
)
from capa_simulation.home_state import (
    ADVANCE_TOGGLE_KEY as ADVANCE_TOGGLE_KEY,
)
from capa_simulation.home_state import (
    COMPARISON_TOGGLE_KEY as COMPARISON_TOGGLE_KEY,
)
from capa_simulation.home_state import (
    EDP_TOGGLE_KEY as EDP_TOGGLE_KEY,
)
from capa_simulation.home_state import (
    EXECUTION_TOGGLE_KEY as EXECUTION_TOGGLE_KEY,
)
from capa_simulation.home_state import (
    HOME_CASES_TAB,
    HOME_DIALOG_HOST_KEY,
    HOME_DIALOG_KEY,
    HOME_DISPLAY_TAB,
    HOME_KEY_PROCESS_DIALOG,
    HOME_MONTHLY_TAB,
    HOME_THRESHOLD_TAB,
    HOME_TOGGLE_DEFAULTS,
    HOME_TOGGLE_LABELS,
    PRODUCT_SHARE_BASIS_DEFAULT,
)
from capa_simulation.home_state import (
    PAST_DATA_TOGGLE_KEY as PAST_DATA_TOGGLE_KEY,
)
from capa_simulation.home_state import (
    PLAN_DETAIL_CUSTOMER_KEY as PLAN_DETAIL_CUSTOMER_KEY,
)
from capa_simulation.home_state import (
    PRODUCT_SHARE_BASIS_KEY as PRODUCT_SHARE_BASIS_KEY,
)
from capa_simulation.page_bootstrap import (
    BOOTSTRAP_ERRORS,
    bootstrap_error_message,
    prune_choice,
)
from capa_simulation.persistence._sql_helpers import ProfileVersionConflict, pinned_connections
from capa_simulation.persistence.cache import (
    clear_global_advance_load_cache,
    clear_global_advance_shipment_cache,
    clear_global_comparison_scenario_cache,
    clear_global_execution_capacity_cache,
    clear_global_key_process_cache,
    clear_global_securement_threshold_cache,
    clear_global_summary_note_cache,
    clear_global_top5_band_cache,
    get_scenario_repository,
    listed_comparison_candidates,
    load_global_comparison_scenario,
    load_global_key_process,
)
from capa_simulation.persistence.models import (
    GlobalAdvanceLoad,
    GlobalAdvanceShipment,
    GlobalExecutionCapacity,
    GlobalKeyProcess,
    GlobalSecurementThreshold,
    GlobalSummaryNote,
    GlobalTop5Band,
    RevisionSummary,
    ScenarioSummary,
)
from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.scenario_activation import active_persisted_revision_id
from capa_simulation.services.advance_load import (
    ADVANCE_LOAD_ROW_LABEL,
    ADVANCE_LOAD_VALUE_COLUMN,
    merge_advance_load_edits,
)
from capa_simulation.services.advance_shipment import (
    ADVANCE_SHIPMENT_ROW_LABEL,
    ADVANCE_SHIPMENT_VALUE_COLUMN,
    advance_shipment_by_month,
    merge_advance_shipment_edits,
)
from capa_simulation.services.execution_capacity import (
    EXECUTION_CAPACITY_COLUMNS,
    empty_execution_capacity,
    prepare_execution_capacity,
)
from capa_simulation.services.key_process import (
    KEY_PROCESS_LIMIT,
    PRESET_NAME_LIMIT,
    PresetNameError,
    normalize_preset_name,
    resolve_preset_name,
)
from capa_simulation.services.korean_particle import (
    direction_particle,
    object_particle,
    with_object_particle,
    with_topic_particle,
)
from capa_simulation.services.month_columns import month_label
from capa_simulation.services.monthly_amount import amounts_by_month, same_monthly_amounts
from capa_simulation.services.product_share import PRODUCT_SHARE_BASES
from capa_simulation.services.securement_threshold import (
    SECURE_COLUMN,
    WARNING_COLUMN,
    build_securement_thresholds,
    merge_securement_threshold_edits,
    out_of_range_thresholds,
    reversed_threshold_months,
    threshold_range_message,
    threshold_range_text,
)
from capa_simulation.services.threshold_label import (
    threshold_percent,
    threshold_percent_label,
    whole_percent,
)
from capa_simulation.session_slot import SessionSlot
from capa_simulation.sidebar_status import condition_card, keeps_app_run_open, lowers_app_run

EXECUTION_EDITOR_KEY = "home_preference_execution_editor"
EXECUTION_NOTE_KEY = "home_preference_execution_note"
# 확보율 보정 편집을 시작한 회차가 본 공용 version. 저장 회차에 저장소가 대조한다(판정 기준과 같다).
EXECUTION_BASE_VERSION_KEY = "home_preference_execution_base_version"
# 이 세션이 한 확보율 보정 저장의 표지 이름(`write_guard.own_save_marks`)과 성공 알림.
EXECUTION_SAVE_NAME = "home_preference_execution"
EXECUTION_SAVED_MESSAGE = "확보율 보정을 저장했습니다."
EXECUTION_FLASH_KEY = "home_execution_flash"
COMPARISON_SCENARIO_KEY = "home_preference_comparison_scenario"
COMPARISON_REVISION_KEY = "home_preference_comparison_revision"
ADVANCE_EDITOR_KEY = "home_preference_advance_editor"
ADVANCE_NOTE_KEY = "home_preference_advance_note"
ADVANCE_SHIPMENT_EDITOR_KEY = "home_preference_advance_shipment_editor"
ADVANCE_SHIPMENT_NOTE_KEY = "home_preference_advance_shipment_note"
ADVANCE_SHIPMENT_FLASH_KEY = "home_advance_shipment_flash"
# 선행 B/O · 선행 입고 · 확보율 보정 저장 줄(저장 단추 · 변경 메모) 칸 key — 오른쪽 끝을 표 도구
# 막대 자리로 비우는 서식(`table_toolbar.toolbar_room_css`)이 이 key 로 줄을 찾는다.
ADVANCE_SAVE_ROW_KEY = "home_preference_advance_save_row"
ADVANCE_SHIPMENT_SAVE_ROW_KEY = "home_preference_advance_shipment_save_row"
EXECUTION_SAVE_ROW_KEY = "home_preference_execution_save_row"
# 월별 판정 기준 편집표와 기본 확보·경고 두 칸의 key 머리 — 끝에 그 회차가 그린 저장본을 붙인다
# (`threshold_widget_key`).
THRESHOLD_EDITOR_KEY = "home_preference_threshold_editor"
THRESHOLD_DEFAULT_SECURE_KEY = "home_preference_threshold_default_secure"
THRESHOLD_DEFAULT_WARNING_KEY = "home_preference_threshold_default_warning"
THRESHOLD_NOTE_KEY = "home_preference_threshold_note"
THRESHOLD_CLEAR_OUTSIDE_KEY = "home_preference_threshold_clear_outside"
# 판정 기준 편집을 시작할 때 본 공용 version. 저장 회차에는 이 회차가 새로 읽은 version 이 아니라
# **앞 회차(사용자가 보고 고친 화면)** 의 version 을 대조해야 다른 세션의 먼저 저장을 잡는다.
THRESHOLD_BASE_VERSION_KEY = "home_preference_threshold_base_version"
THRESHOLD_FLASH_KEY = "home_threshold_flash"
# 월별 판정 기준 표 칸 — 소수점을 받아(한 자리) 사사오입한 정수 % 로 보이고 저장한다. 칸의
# `step` 이 정수면 Glide 숫자 편집기가 소수점 키를 받지 않아 「109.5」 를 친 칸이 1095 가
# 된다(2026-11-01 E2E). `%.0f` 는 반을 올린다(109.5 → 110) — 저장 검증의
# 사사오입(`threshold_percent`)과 같은 값이다.
MONTH_THRESHOLD_STEP = 0.1
MONTH_THRESHOLD_FORMAT = "%.0f"
MONTH_THRESHOLD_HELP = (
    f"{threshold_range_text()} 의 정수 % 로 넣습니다. 소수를 치면 사사오입한 정수로 보이고 "
    "저장합니다(109.5 → 110). 빈칸은 기본값을 따릅니다. 저장하기 전에 다른 사람이 저장하면 적은 "
    "칸은 버려지고 최신 저장본이 섭니다."
)
# 기본 확보·경고 두 칸 — 월별 칸과 같은 읽기다(2026-11-01 사용자 결정). 칸을 소수 칸(`float`)으로
# 세워야 「109.5」 가 그대로 오고(정수 칸은 브라우저가 `parseInt` 로, 서버가 `int()` 로 109 로
# 버렸다) `%.0f` 가 반을 올려 110 으로 보인다. 저장은 사사오입 정수(`whole_percent`)다.
DEFAULT_THRESHOLD_STEP = 1.0
DEFAULT_THRESHOLD_FORMAT = "%.0f"
# 이 세션이 한 판정 기준 저장의 표지 이름(`write_guard.own_save_marks`)과 성공 알림.
THRESHOLD_SAVE_NAME = "home_preference_threshold"
# 주요공정 프리셋 카드의 저장 결과 알림 칸(`flash`·`write_guard.held_notice`).
KEY_PROCESS_FLASH_KEY = "home_key_process_flash"
# 공용 저장 폼의 `write_guard.save_once` 이름. 같은 입력의 겹친·빠른 둘째 누름은 쓰지 않고 첫
# 저장으로 알린다 — 내용은 같은데 공용 버전만 두 번 올랐다(2026-10-25 E2E — Summary v5→v7·프리셋
# v3→v5). Capa 요약·Top5 구간·주요공정 프리셋은 그 위에 버전 대조도 한다(아래 `*_SAVE_NAME`).
SUMMARY_NOTE_SAVE_NAME = "home_summary_note"
TOP5_BAND_SAVE_NAME = "home_top5_band"
KEY_PROCESS_ONCE_NAME = "home_key_process_preset"
ADVANCE_LOAD_SAVE_NAME = "home_advance_load"
ADVANCE_SHIPMENT_SAVE_NAME = "home_advance_shipment"
THRESHOLD_SAVED_MESSAGE = "확보율 판정 기준을 공용 설정으로 저장했습니다."
# 바꾼 것 없는 판정 기준 저장의 알림(2026-11-01 개선 I5 — 새 버전을 만들지 않는다).
THRESHOLD_UNCHANGED_MESSAGE = (
    "바뀐 것이 없습니다 — 기본값·월별 기준이 지금 판정 기준 그대로라 새 버전을 만들지 않았습니다."
)
# 판정 기준과 같은 꼴로 넓힌 다른 Preference 공용 저장의 알림(2026-11-01 개선 I5 넓힘). 선행
# B/O·선행 입고 실적은 편집기 글자(`_MonthlyAmountEditor.unchanged_message`)가 든다.
EXECUTION_UNCHANGED_MESSAGE = (
    "바뀐 것이 없습니다 — 표가 지금 확보율 보정 그대로라 새 버전을 만들지 않았습니다."
)
SUMMARY_UNCHANGED_MESSAGE = (
    "바뀐 것이 없습니다 — 지금 Capa 요약 그대로라 새 버전을 만들지 않았습니다."
)
TOP5_UNCHANGED_MESSAGE = (
    "바뀐 것이 없습니다 — 하한·상한이 지금 구간 그대로라 새 버전을 만들지 않았습니다."
)
KEY_PROCESS_UNCHANGED_MESSAGE = (
    "바뀐 것이 없습니다 — 이름·공정이 지금 프리셋 그대로라 새 버전을 만들지 않았습니다."
)
# 비교 시나리오를 고르지 않아 잠긴 「GAP」 토글의 풍선.
GAP_LOCKED_HELP = "HOME 설정 → 비교 · 주요 Case 탭에서 비교 시나리오를 먼저 고르세요."
# 저장 단추 풍선 — 팝업 머리 안내 글(2026-11-04 사용자 검수 home-u01 「설명 제거」)이 하던 말 가운데
# 꼭 남길 둘(공용 설정 · 저장하지 않고 닫으면 사라짐)을 누르는 자리에 둔다.
SHARED_SAVE_HELP = (
    "모든 사용자가 함께 쓰는 공용 설정으로 저장합니다. 저장하지 않고 팝업을 닫으면 이 상자에서 "
    "고친 칸은 사라집니다(팝업 안 탭을 옮기는 것은 괜찮습니다)."
)
# 판정 기준 「조회기간 밖 월별 기준 지우기」 칸의 풍선 — 그런 달이 있을 때만 서는 칸이라 숨은 달이
# 남아 있는 동안의 뜻(판정에 그대로 쓰임 · 저장해도 남음)을 함께 든다.
THRESHOLD_CLEAR_OUTSIDE_HELP = (
    "표에 보이지 않는 달의 월별 기준입니다. 체크하지 않으면 그 달 판정에 그대로 쓰이고 저장해도 "
    "지워지지 않습니다. 체크하고 저장하면 지워 기본값을 따르게 합니다."
)
# 선행 B/O · 선행 입고 표 위 표지와 그 풍선 — 조회기간 밖에 저장된 달이 있을 때만 선다.
HIDDEN_MONTHS_MARKER = ":gray-badge[:material/visibility_off: 조회기간 밖 {count:,}개월]"
HIDDEN_MONTHS_HELP = (
    "{labels} — 표에 보이지 않지만 그대로 남고, 이 표를 저장해도 지워지지 않습니다."
)
# 주요공정 프리셋 「공정」 칸의 풍선 — 칩에 「· 이 화면에 없음」 이 붙은 공정이 있을 때만 단다.
ABSENT_KEY_PROCESS_HELP = (
    "「이 화면에 없음」 공정은 이번 시나리오 · 조회기간에 없어 히트맵에 그리지 않습니다. 공용 "
    "설정이라 저장해도 프리셋에 그대로 남고 그 공정이 있는 화면에서는 그려집니다. 빼려면 칩을 "
    "지웁니다."
)
# 비교 시나리오 상자 아래 값 줄(`_comparison_active_note`) — 지금 화면에 올라온 리비전이 이 비교
# 시나리오에 들어 있을 때만 선다. 고른 비교 리비전이 바로 그 리비전이면 「같은 리비전」 표지이고 그
# 뜻(증감이 모두 0)은 풍선이 말한다(설계 규칙 UI-TXT-01 · UI-TXT-04).
COMPARISON_ACTIVE_LABEL = "지금 화면 리비전"
COMPARISON_SAME_LABEL = "같은 리비전"
COMPARISON_SAME_HELP = (
    "고른 비교 리비전이 지금 화면이 쓰는 리비전입니다 — 자기와 견주는 셈이라 GAP 증감이 모두 "
    "0 으로 나옵니다."
)
# 「비교 · 주요 Case」 탭의 두 상자 폭 — 비교 시나리오(두 상자 세로) : 주요 Case(Case 두 칸 나란히).
CASES_COLUMN_WEIGHTS = (2, 3)
# Capa 요약·Top5 구간·주요공정 프리셋 편집을 시작한 회차가 본 공용 version 과 제 저장 표지
# 이름(`write_guard.own_save_marks`). 판정 기준과 같은 버전 대조다 — 칸에 key 가 없거나
# (Capa 요약) key 에 저장본 version(Top5)·고칠 프리셋 저장본의 지문(프리셋)이 붙어 남이 먼저
# 저장하면 제출 회차의 칸이 새 저장본으로 서서 이 화면의 입력이 버려지는데, 대조가 없으면 그
# 값을 version 만 올려 다시 쓰고 「저장했습니다」 를 띄웠다(2026-10-26 E2E).
SUMMARY_BASE_VERSION_KEY = "home_preference_summary_base_version"
SUMMARY_SAVE_NAME = "home_preference_summary"
SUMMARY_FLASH_KEY = "home_summary_note_flash"
TOP5_BASE_VERSION_KEY = "home_preference_top5_base_version"
TOP5_SAVE_NAME = "home_preference_top5"
TOP5_SAVED_MESSAGE = "B/N Top5 확보율 구간을 저장했습니다."
TOP5_FLASH_KEY = "home_top5_band_flash"
# Top5 구간 두 칸의 key 머리 — 끝에 저장본 version 을 붙인다(`_render_top5_band_editor`).
TOP5_MIN_KEY_PREFIX = "home_top5_band_min_v"
TOP5_MAX_KEY_PREFIX = "home_top5_band_max_v"
# 주요공정 프리셋은 version 하나가 아니라 직전 회차가 그린 **고칠 프리셋**(version·이름·공정)을
# 둔다 — 다른 프리셋을 남이 고친 것은 이 화면의 쓰기가 다시 읽은 묶음 위에 남기므로 막지 않는다.
KEY_PROCESS_SEEN_KEY = "home_preference_key_process_seen"
KEY_PROCESS_SAVE_NAME = "home_preference_key_process"
# 프리셋 이름·공정 두 칸의 key 머리 — 끝에 고칠 프리셋 저장본(이름·공정)의 지문을 붙인다
# (`_key_process_widget_key`).
KEY_PROCESS_NAME_KEY_PREFIX = "home_key_process_name_"
KEY_PROCESS_PROCESSES_KEY_PREFIX = "home_key_process_processes_"
# 빠른 두 번 누름의 둘째 회차가 다시 알리는 문구. 그 회차는 프리셋 고름이 첫 저장 뒤로 옮겨 가
# 어느 프리셋을 어떻게 바꿨는지 다시 지을 수 없어 이름 없이 말한다.
KEY_PROCESS_SAVED_MESSAGE = "주요공정 히트맵 프리셋을 저장했습니다."
# 주요공정 히트맵 프리셋. 사이드바에서 고른 프리셋(세션의 보는 조건)과 Preference 에서 고치는
# 프리셋은 다른 칸이다 — 고치려고 고른 것이 보는 화면을 바꾸면 안 된다. **위젯이 아닌 세션 값**이다
# (2026-10-10 — 사이드바 칸의 팝업이 적는다). 그래서 Preference 에서 이름을 바꿀 때도 곧바로 적는다.
KEY_PROCESS_PRESET_KEY = "home_key_process_preset"
# 팝업 안 라디오의 초안. 칸을 누를 때 지금 보는 프리셋으로 적는다.
KEY_PROCESS_PICK_KEY = "home_key_process_preset_pick"
# HOME 팝업 호스트(`home_settings.HOME_DIALOG_HOST` 와 같은 값 — 그 모듈은 import 할 수 없다,
# `home_state.HOME_DIALOG_HOST_KEY`). 「주요공정 히트맵」 팝업은 열림 값 `key_process` 로 이
# 호스트가 연다.
HOME_DIALOG_HOST = DialogHost(HOME_DIALOG_HOST_KEY, HOME_DIALOG_KEY)
KEY_PROCESS_FIELD_KEY = "home_key_process_field"
KEY_PROCESS_FIELD_LABEL = "주요공정 히트맵"
# `grid_view` 는 사이드바 `Space 현황` 링크 아이콘과 겹쳐 데이터 묶음을 뜻하는 `dataset` 이다.
KEY_PROCESS_ICON = ":material/dataset:"
# 프리셋이 하나도 없어 잠긴 칸의 까닭 풍선.
KEY_PROCESS_LOCKED_HELP = "HOME 설정 → Capa 요약 · 표시 탭에서 프리셋을 먼저 만드세요."
# 「기본으로」 의 뜻 · 잠긴 까닭과 「프리셋 삭제」 가 잠긴 까닭.
PRESET_DEFAULT_HELP = "맨 앞 프리셋이 새로 연 HOME 이 처음 보는 프리셋입니다."
PRESET_DEFAULT_LOCKED_HELP = "이미 기본 프리셋입니다."
PRESET_DELETE_LOCKED_HELP = "삭제 확인을 체크하면 누를 수 있습니다."
KEY_PROCESS_EDIT_TARGET_KEY = "home_key_process_preset_edit"
NEW_KEY_PROCESS_PRESET = "＋ 새 프리셋"
# 「고칠 프리셋」 밑 값 줄 — 지금 기본(맨 앞) 프리셋 이름. 「기본」 의 뜻은 풍선이다.
DEFAULT_PRESET_LABEL = "기본 프리셋"
DEFAULT_PRESET_HELP = (
    "새로 연 HOME 이 처음 보는 프리셋(맨 앞)입니다. 「기본으로」 가 고른 프리셋을 맨 앞으로 "
    "옮깁니다."
)
DIMENSION_COLUMN = "구분"
# 구획 제목의 글자 크기와 앞 강조 막대의 치수. `home_rendering` 의 Capa 요약 상자가 같은
# 값을 CSS 가상요소로 다시 그리므로 상수로 내보낸다 — 두 곳에 숫자를 따로 적으면 한쪽만
# 고쳐져 막대 크기가 어긋난다.
SECTION_TITLE_FONT_PX = 20
SECTION_BAR_WIDTH_PX = 4
SECTION_BAR_HEIGHT_PX = 18
SECTION_BAR_RADIUS_PX = 2
SECTION_BAR_GAP_PX = 8
STATUS_LEGEND_ROW_KEY = "home_status_legend"
# 범례 안쪽 div 의 클래스. 높이를 물려주는 CSS 가 이 이름을 읽는다.
STATUS_LEGEND_CLASS = "capa-status-legend"


# 마크다운·Streamlit 지시어·HTML 로 읽히는 글자 → 숫자 엔티티. 구획 제목에 사용자 이름이 들어간다.
_MARKDOWN_SAFE = str.maketrans(
    {char: f"&#{ord(char)};" for char in r"\`*_{}[]()#+-.!|~$:<>&'" + '"'}
)


def render_section_title_row(
    text: str, *, key: str, mark: str | None = None, mark_help: str | None = None
) -> None:
    """구획 제목 줄. `Capa LOB 현황` 줄과 같은 높이·같은 모양이다.

    네 구획의 제목이 같은 컴포넌트로 그려져야 제목과 표 사이 간격이 하나로 맞는다.
    하나만 Plotly 주석으로 남겨 두면 그 구획만 간격이 다르다.

    `mark` 는 제목 오른쪽 끝의 작은 회색 표지(값 한 마디 — 「상세 B/N 공정」 줄의 「계산 밖 n공정」)
    이고 `mark_help` 는 그 ⓘ 풍선이다. 없으면 그리지 않는다. 같은 줄 안이라 줄 높이 · 월 칸 짝 빈
    줄은 그대로이고, 한 줄을 넘지 않는 서식은 `home_rendering.dashboard_title_row_style` 이 건다.
    """
    with st.container(key=key, horizontal=True, vertical_alignment="center", gap="medium"):
        # 줄 폭을 채워야 넘친 제목이 줄 안에서 말줄임된다(내용 폭이면 칸 밖으로 삐져나간다).
        st.markdown(section_title_markup(text), unsafe_allow_html=True, width="stretch")
        if mark:
            st.caption(mark, width="content", help=mark_help)


def section_title_markup(text: str) -> str:
    """구획 제목 한 줄. Plotly 주석이 그리던 모양을 그대로 옮긴 것이다.

    앞의 강조 막대는 **글자가 아니라 그린 사각형**이다. `▍` 문자로 두면 막대 높이가 그
    글자가 상속한 글자 크기를 따라가는데, 제목 글자만 20px 로 키운 이 줄에서는 막대가
    본문 크기(작게)로 남고 Capa 요약 상자처럼 제목 전체가 20px 인 곳에서는 크게 나온다.
    같은 막대가 화면마다 다른 크기로 보이던 이유가 그것이다. px 로 못 박으면 어디에 놓든
    같다.

    실제 `<h2>` 가 아니라 **역할만** 붙인다. Streamlit 제목은 `padding: 7.5px 0 15px` 와
    감싸개 `margin-bottom: -15px` 짝을 함께 끌고 와(`app.py` 의 제목 CSS) 이미 맞춰 둔 제목
    줄 높이가 다시 어긋난다. 레벨이 2 인 것은 페이지 제목이 h1 이고 상세 B/N 구획 안에 h4 가
    이미 있기 때문이다.

    **한 줄을 넘지 않는다.** 제목 줄은 높이를 못박은 줄이고 월 칸의 짝 빈 줄도 같은 높이다.
    프리셋 이름처럼 사용자가 정한 긴 글이 구분 칸(260px)에서 줄을 바꾸면 이 줄만 높아져 아래
    표의 행이 월 칸과 어긋났다(2026-10-01 사용자 보고). 넘치면 말줄임하고 전체 글은 풍선
    (`title`)으로 보인다. 글은 사용자가 정한 이름일 수 있어 이스케이프한다.
    """
    safe = html.escape(text)
    # 보이는 글은 `st.markdown` 을 거친다. HTML 이스케이프만 하면 `~`(취소선)·`*`(기울임)·`$`(수식)·
    # `:`(아이콘 지시어) 같은 마크다운 글자가 해석돼 프리셋 이름 글자가 사라진다 — 숫자 엔티티로.
    visible = text.translate(_MARKDOWN_SAFE)
    return (
        f'<span role="heading" aria-level="2" title="{safe}" '
        f'style="display:inline-flex;align-items:center;max-width:100%;min-width:0;'
        f"gap:{SECTION_BAR_GAP_PX}px;"
        f"font-size:{SECTION_TITLE_FONT_PX}px;font-weight:700;"
        f'line-height:{DASHBOARD_TITLE_LINE_PX}px">'
        f'<span aria-hidden="true" style="{section_accent_bar_css()}"></span>'
        f'<span style="min-width:0;overflow:hidden;white-space:nowrap;'
        f'text-overflow:ellipsis">{visible}</span></span>'
    )


def section_accent_bar_css() -> str:
    """강조 막대의 모양 선언. `st.markdown` 과 CSS 가상요소가 같은 값을 읽는다."""
    return (
        f"display:inline-block;flex:none;"
        f"width:{SECTION_BAR_WIDTH_PX}px;height:{SECTION_BAR_HEIGHT_PX}px;"
        f"border-radius:{SECTION_BAR_RADIUS_PX}px;background:{tokens.ACCENT}"
    )


def status_legend_markup() -> str:
    """확보·경고·부족 세 색이 무슨 뜻인지 한 줄로 적는다.

    이 앱은 확보율을 세 색으로 판정해 놓고 **그 색이 무슨 뜻인지 화면 어디에도 적지
    않았다.** 처음 보는 사람은 회색 막대가 좋은 것인지 나쁜 것인지 알 길이 없다.
    색만으로 뜻을 나르지 않으려면 이름이 같이 있어야 한다.

    **경계 숫자는 적지 않는다**(2026-10-06 사용자 결정). 판정 기준은 달마다 다를 수 있어
    (HOME 설정 → 판정 기준 의 월별 기준) 숫자 한 짝으로 적으면 예외 달에서 거짓이 된다. 과거 구간
    칩도 두지 않는다 — 범례는 판정 세 색만 말한다.
    """
    chips: tuple[tuple[str, str], ...] = (
        (tokens.STATUS_SECURE, "확보"),
        (tokens.STATUS_WARNING, "경고"),
        (tokens.STATUS_SHORTAGE, "부족"),
    )
    swatches = "".join(
        f'<span style="display:inline-flex;align-items:center;gap:5px;margin-right:14px">'
        # 테두리는 `LINE` 이다. 확보 색(`STATUS_SECURE`)은 밝은 테마에서 바탕과 대비가 낮아
        # 테두리 없이는 칩이 흐려진다 — 확보 막대가 트랙 위에서 같은 이유로 쓰는 선이다
        # (`tokens.BAR_OUTLINE_WIDTH_PX` 주석).
        f'<span style="width:11px;height:11px;border-radius:3px;background:{color};'
        f'border:1px solid {tokens.LINE};display:inline-block"></span>'
        f'<span style="font-size:12px;color:{tokens.TEXT_MUTED}">{label}</span>'
        f"</span>"
        for color, label in chips
    )
    # 높이를 **여기서 정하지 않는다.** 칩은 11px 사각형이고 토글은 위젯이라 줄상자 높이가
    # 서로 다른데, 이 div 가 자기 높이를 가지면 Streamlit 이 잡은 칸 위쪽에 붙어 토글보다
    # 아래로 처진다. 칸 높이를 그대로 물려받아 그 안에서 가운데로 모으는 일은
    # `home_rendering.dashboard_title_row_style()` 의 CSS 가 한다.
    return f'<div class="{STATUS_LEGEND_CLASS}">{swatches}</div>'


def render_home_view_card(
    *,
    comparison_ready: bool,
    chips: Callable[[], None] | None = None,
    line_class: Callable[[], None] | None = None,
) -> None:
    """사이드바 조건 카드 `LOB 표시 조건`. HOME 이 열려 있으면 늘 선다(2026-11-02 — HOME 은 탭 없이
    Main 한 화면이다. 전에는 Main 탭에서만 섰다).

    계산이 멈춘 회차에도 `home.py` 의 `except` 가 그려, 오류문이 시키는 `EDP 포함` 켜기·`GAP`
    끄기를 그 자리에서 하게 한다(2026-10-22 사용자 결정).

    `chips` 는 카드 맨 위에 그릴 주요 Case 칩 필드다(`home_main_case_chips.render_main_case_chips` —
    2026-11-02 사용자 요청, 전에는 본문 제목 줄 끝). 칩이 카드 안이라 카드는 HOME 에서 처음 펼친 채
    선다(`condition_card(default=True)` — 한 번 접으면 기억 칸을 따른다). `line_class` 는 칩 바로 밑
    「라인 분류」 줄이다(`home.py` 의 `render_line_class` — 칩과 따로 부른다. 칩 재료를 못 읽어 칩
    필드가 서지 않아도 줄은 선다).

    토글은 값을 바꾸기만 하고 아무것도 계산하지 않는다. 다음 실행에서 `home.py` 가 이 키를
    읽어 계산에 반영한다. 안 그려진 회차(다른 화면)에도 값은 `persist_state` 가 지킨다. 토글은
    조건 패널 팝업에 넣지 않고 패널 밑 카드로 둔다 — 바로 보이고 한 번에 눌려야 쓸모가 있다.

    **토글의 기본값은 위젯 `value=` 가 아니라 세션에 심는다.** 시나리오를 바꾸면
    `scenario_activation` 이 토글 칸에 기본값을 **적어** 브라우저에 밀어 넣는데(지우기만 하면
    브라우저가 옛 값을 들고 있다가 되보낸다), `value=` 로 켬(`Past Data 포함`)을 준 위젯에 세션
    값까지 적으면 Streamlit 이 둘을 함께 썼다고 경고한다. 칸이 없을 때만 심으므로 사용자가 바꾼
    값과 `persist_state` 가 지킨 값은 건드리지 않는다.

    비교 시나리오를 고르지 않았으면 「GAP」 을 누를 수 없다. 켤 수는 있는데 아무것도 바뀌지
    않으면 고장으로 읽힌다 — 그래서 막힌 까닭만은 툴팁으로 남긴다. 각 토글의 뜻은 Guide 다.
    """
    for key, default in HOME_TOGGLE_DEFAULTS.items():
        if key not in st.session_state:
            st.session_state[key] = default
    with condition_card("LOB 표시 조건", name="home", default=True):
        if chips is not None:
            chips()
        if line_class is not None:
            line_class()
        # 「선행 B/O」 는 계획 밖 B/O 재공을 부하에 더하고(확보율이 그만큼 낮아진다), 「선행 입고」
        # 는 계획 안의 선행 입고 실적을 Density 칸에 적기만 한다(2026-10-06 사용자 결정).
        st.toggle(
            HOME_TOGGLE_LABELS[ADVANCE_TOGGLE_KEY],
            key=ADVANCE_TOGGLE_KEY,
            persist_state="session",
        )
        st.toggle(
            HOME_TOGGLE_LABELS[ADVANCE_SHIPMENT_TOGGLE_KEY],
            key=ADVANCE_SHIPMENT_TOGGLE_KEY,
            persist_state="session",
        )
        # 기준정보 밖 변수(비가동·UPEH·재공)를 확보율에 % 로 더하고 빼는 손입력 보정. 화면 이름만
        # 「확보율 보정」이고 세션 키·공용 프로필(`global_execution_capacity`)은 `execution`
        # 그대로다.
        st.toggle(
            HOME_TOGGLE_LABELS[EXECUTION_TOGGLE_KEY],
            key=EXECUTION_TOGGLE_KEY,
            persist_state="session",
        )
        st.toggle(
            HOME_TOGGLE_LABELS[COMPARISON_TOGGLE_KEY],
            key=COMPARISON_TOGGLE_KEY,
            persist_state="session",
            disabled=not comparison_ready,
            help=None if comparison_ready else GAP_LOCKED_HELP,
        )
        st.toggle(
            HOME_TOGGLE_LABELS[PLAN_DETAIL_CUSTOMER_KEY],
            key=PLAN_DETAIL_CUSTOMER_KEY,
            persist_state="session",
        )
        # 기본은 **끔**이다. LOB 로 읽는 수치는 EDP 를 뺀 값이 기준이다.
        st.toggle(
            HOME_TOGGLE_LABELS[EDP_TOGGLE_KEY],
            key=EDP_TOGGLE_KEY,
            persist_state="session",
        )
        # 기본은 **켬**이다. 과거 이력까지 이어 보는 것이 이 화면의 기본 쓰임이다.
        st.toggle(
            HOME_TOGGLE_LABELS[PAST_DATA_TOGGLE_KEY],
            key=PAST_DATA_TOGGLE_KEY,
            persist_state="session",
        )
        # `Capa LOB 현황` 맨 아래 `제품별 비중` 행의 분모. Wafer 는 같은 표의 `Wafer 계획`,
        # PKG 는 그 달 PKG 생산수량 전체다. 비워 둘 수 없는 선택이라 `required` 다 — 선택된
        # 칸을 다시 눌러 비우면 한 회차 동안 값이 없어 행이 깜박인다.
        st.segmented_control(
            "제품별 비중 단위",
            options=PRODUCT_SHARE_BASES,
            default=PRODUCT_SHARE_BASIS_DEFAULT,
            required=True,
            key=PRODUCT_SHARE_BASIS_KEY,
            persist_state="session",
            width="stretch",
        )


# HOME 요약 엑셀 단추 칸 key — 「내려받기 ▾」 메뉴 높이 서식이 접두어로 걸린다(CSV 짝이 없어 메뉴
# 없이 엑셀 칸만 선다 — `table_toolbar.render_download_pair`).
HOME_SUMMARY_MENU_KEY = download_menu_key("home_summary")
# HOME 요약 엑셀은 누를 때 두 걸음이다 — 그 칸에 첫 걸음 「요약 엑셀 만들기」(누른 회차에 페이지가
# 통을 짓는다), 지은 뒤 같은 칸에 「요약 엑셀」 내려받기. 페이지는 단추를 그리기 전에 누름 칸
# (`HOME_SUMMARY_MAKE`)을 읽는다.
HOME_SUMMARY_MAKE_KEY = "home_summary_xlsx_make"
HOME_SUMMARY_MAKE = SessionSlot(HOME_SUMMARY_MAKE_KEY, bool, bool)
HOME_SUMMARY_MAKE_LABEL = "요약 엑셀 만들기"
HOME_SUMMARY_DOWNLOAD_LABEL = "요약 엑셀"


def unapplied_advance_text(months: Sequence[int]) -> str:
    """선행 B/O 를 적용하지 못한 달의 짧은 글 — 상태 알림 `HM-04` 와 HOME 요약 엑셀 주의 줄이
    쓴다."""
    return f"선행 B/O 반영 계획이 0 이하인 달 {_month_labels(months)} — 그 달은 기존 계획으로 그림"


def render_lob_title_row(
    *,
    unapplied_months: Sequence[int],
    scope: AlertScope,
    sheet: SheetFile | SheetMake | None = None,
) -> None:
    """`Capa LOB 현황` 제목과 오른쪽 끝의 판정 색 범례 · HOME 요약 엑셀 단추(`sheet` — 지은
    통이면 내려받기, `SheetMake` 면 첫 걸음 「요약 엑셀 만들기」, 없으면 단추 없음), 선행 B/O 를
    적용하지 못한 달의 상태 알림(`HM-04`).

    **범례가 이 줄 안에 있는 이유.** 제목 줄과 Figure 사이 간격은 스크롤바 높이를 뺀
    나머지(`DASHBOARD_PANEL_TITLE_GAP_PX`)뿐이라 0 이다. 범례를 두 줄 사이에 독립
    블록으로 끼우면 바로 아래 월 영역 위에 얹힌 가로 스크롤바와 겹친다. 제목 줄은 이미
    높이가 못박힌 가로 컨테이너라 여기에 넣으면 세로 자리를 새로 먹지 않는다.

    적용하지 못한 달은 자리(제목 줄 밑)에 그리지 않는다 — 달이 바뀔 때만 알림창에 뜨고 Alarm 에
    남는다(2026-11-03 결정 보드 D2 (나)). 매 회차(달이 없어도) 부른다. `scope` 는 HOME 의 활성
    리비전 · 보는 기간이다.
    """
    with st.container(
        key="lob_title_row",
        horizontal=True,
        vertical_alignment="center",
        gap="medium",
    ):
        st.markdown(section_title_markup("Capa LOB 현황"), unsafe_allow_html=True)
        # 판정 색의 뜻. 경계 숫자는 Top5 막대에 그은 기준선이 말한다.
        # 아래 CSS 의 `margin-left:auto` 가 이 칸만 오른쪽 끝으로 민다.
        with st.container(key=STATUS_LEGEND_ROW_KEY):
            st.markdown(status_legend_markup(), unsafe_allow_html=True)
        # 엑셀 단추는 범례 뒤 줄 오른쪽 끝 하나다(CSV 짝 없음 — 설계 규칙 UI-LAY-13 · UI-LAY-03).
        # 첫 걸음 단추와 내려받기 단추가 같은 칸에 갈마들어 선다.
        if isinstance(sheet, SheetMake):
            render_sheet_make(render_download_pair(csv=None, menu_key=HOME_SUMMARY_MENU_KEY), sheet)
        elif sheet is not None:
            render_download_pair(csv=None, sheet=sheet, menu_key=HOME_SUMMARY_MENU_KEY)
    labels = _month_labels(unapplied_months) if unapplied_months else ""
    alerts.state(
        "HM-04",
        scope=scope.scope,
        content=sorted(int(month) for month in unapplied_months),
        active=bool(unapplied_months),
        text=unapplied_advance_text(unapplied_months),
        full=(
            f"선행 B/O 반영 계획이 0 이하가 되어 적용하지 못한 달이 있습니다: {labels}. 해당 달은 "
            "기존 계획 그대로 그립니다. 선행 B/O 는 「HOME 설정」 → 선행 · 보정 탭에서 고칩니다."
        ),
        scope_label=scope.label,
    )


def _settings_read_only() -> bool:
    """「HOME 설정」 창을 값만 보이나 — 화면 등급으로 HOME 설정을 저장할 수 없다(`home.settings` —
    관리자 미만). 같은 창이 고칠 수 없는 표 · 값으로 서고 저장 · 메모 · 확인 칸이 없다(설계 규칙
    UI-INP-07 예외 · UI-NTF-05). 운영 서버가 아닌 곳은 늘 고칠 수 있다(제한 없음)."""
    return not viewer_can("home.settings")


def render_home_preference(
    *,
    tabs: Mapping[str, OpenTab],
    months: Sequence[int],
    month_labels: Sequence[str],
    threshold_profile: GlobalSecurementThreshold,
    advance_profile: GlobalAdvanceLoad,
    advance_shipment_profile: GlobalAdvanceShipment,
    execution_profile: GlobalExecutionCapacity,
    top5_band_profile: GlobalTop5Band,
    summary_profile: GlobalSummaryNote,
    process_options: Sequence[str],
    process_labels: ProcessLabels,
    unmatched_execution: pd.DataFrame,
    clamped_execution: pd.DataFrame,
    database_path: str,
) -> None:
    """Preference 편집기 열을 「HOME 설정」 팝업의 네 탭(`tabs` — 라벨 → 탭,
    `home_state.HOME_PREFERENCE_TABS`)에 쓰는 묶음대로 세운다(2026-11-04 사용자 검수 home-u01 —
    전에는 한 탭에 아홉이 세로로 섰다). 상자 하나하나(저장 단추·저장 단위·key·저장 길)는 그대로이고
    놓는 자리만 정한다.

    - `비교 · 주요 Case` — 고르면 곧 저장되는 두 상자를 나란히(비교 시나리오 : 주요 Case =
      `CASES_COLUMN_WEIGHTS`). 주요 Case 상자는 제 탭을 본다 — 숨은 회차(다른 탭을 보는 회차)에 DB
      를 읽지 않는다(`home_main_cases`).
    - `판정 기준` — 확보율 판정 기준(기본 두 칸 + 월별 표). 달이 많은 표라 팝업 폭을 다 쓴다.
    - `선행 · 보정` — 사이드바 「LOB 표시 조건」 토글이 켜는 월별 입력 셋(선행 B/O · 선행 입고 실적
      · 확보율 보정). 앞 둘은 `구분` 칸 폭이 같아 달 칸이 같은 자리에 서도록 위아래로 둔다.
    - `Capa 요약 · 표시` — 화면에 보이는 것을 정하는 넷. 왼쪽 Capa 요약 · B/N Top5 구간,
      오른쪽 주요공정 히트맵 프리셋 · 공정 그룹(`process_group_editor` — 공정 필터 그룹 단추).

    탭 본문은 숨은 탭도 모두 그린다(`stateful_tabs`) — 탭을 옮겨도 폼의 고친 칸이 남는다. 주요공정
    프리셋은 인자로 받지 않는다 — 그 카드는 프래그먼트라 회차마다 공용 프로필을 스스로 읽는다
    (`_render_key_process_editor`). 공정 그룹 카드도 공용 프로필을 스스로 읽는다.
    """
    with tabs[HOME_CASES_TAB]:
        comparison_column, case_column = st.columns(CASES_COLUMN_WEIGHTS, gap="medium")
        with comparison_column:
            _render_comparison_picker(database_path)
        with case_column:
            render_main_case_picker(database_path, owner_tab=tabs[HOME_CASES_TAB])
    with tabs[HOME_THRESHOLD_TAB]:
        render_threshold_editor(
            months=months,
            month_labels=month_labels,
            threshold_profile=threshold_profile,
            database_path=database_path,
        )
    with tabs[HOME_MONTHLY_TAB]:
        _render_advance_editor(
            months=months,
            month_labels=month_labels,
            advance_profile=advance_profile,
            database_path=database_path,
        )
        render_advance_shipment_editor(
            months=months,
            month_labels=month_labels,
            advance_shipment_profile=advance_shipment_profile,
            database_path=database_path,
        )
        _render_execution_editor(
            months=months,
            execution_profile=execution_profile,
            process_options=process_options,
            process_labels=process_labels,
            unmatched=unmatched_execution,
            clamped=clamped_execution,
            database_path=database_path,
        )
    with tabs[HOME_DISPLAY_TAB]:
        notice_column, preset_column = st.columns(2, gap="medium")
        with notice_column:
            _render_summary_note_editor(
                summary_profile=summary_profile,
                database_path=database_path,
            )
            _render_top5_band_editor(
                top5_band_profile=top5_band_profile,
                database_path=database_path,
            )
        with preset_column:
            _render_key_process_editor(
                process_options=process_options,
                process_labels=process_labels,
                database_path=database_path,
            )
            render_process_group_editor(
                process_options=process_options,
                process_labels=process_labels,
                database_path=database_path,
                read_only=_settings_read_only(),
                save_help=SHARED_SAVE_HELP,
            )


def _recheck_intro_summary() -> None:
    """이 세션의 다음 회차가 입장 화면 Summary 를 곧바로 다시 확인하게 한다.

    Summary 는 판정 기준·선행 B/O·선행 입고 실적·비교 대상 공용 프로필을 쓴다. 이 세션이 들고
    있는 요약은 `RECHECK_SECONDS` 동안 그대로 보내므로, 그 프로필을 저장한 직후 부른다 — 다른
    세션은 다음 확인 때 새 version 의 키로 새 값을 받는다. 함수 안에서 들인다 —
    `intro_summary` → `intro_overlay` → `home_rendering` 이 이 모듈을 들이므로 모듈 머리에 두면
    순환한다.
    """
    from capa_simulation.components.intro_summary import forget_intro_summary_check

    forget_intro_summary_check()


def seed_comparison_selection(database_path: str) -> None:
    """비교 대상 공용 프로필을 세션에 심는다. 이미 세션 값이 있으면 덮지 않는다.

    **「HOME 설정」 팝업의 `Preference` 탭이 그려질 때가 아니라 HOME 진입 첫 줄에서 불러야 한다.**
    이 함수가 피커 안에만 있으면, 프로필에 비교 대상이 저장돼 있어도 첫 화면에서는 세션이 비어
    있어 「GAP」 토글이 꺼진 채로 뜬다. 팝업을 한 번 열어야 켜지는데 그 왕복이 사용자에게는
    고장으로 읽힌다.

    세션 값이 있으면 그쪽이 최신이므로 덮지 않는다 — 이번 실행에서 사용자가 고른 값이다.
    """
    if COMPARISON_SCENARIO_KEY in st.session_state:
        return
    try:
        profile = load_global_comparison_scenario(database_path)
    except BOOTSTRAP_ERRORS:
        # 심기에 실패해도 화면은 떠야 한다. 피커가 열릴 때 같은 오류를 사용자에게 알린다.
        return
    if profile.scenario_id is None:
        return
    st.session_state[COMPARISON_SCENARIO_KEY] = profile.scenario_id
    if profile.revision_id is not None:
        st.session_state[COMPARISON_REVISION_KEY] = profile.revision_id


def forget_unlisted_comparison(database_path: str) -> None:
    """세션의 비교 시나리오가 목록에서 사라졌으면(보관·영구 삭제) 세션의 비교 짝을 걷는다.

    `seed_comparison_selection` 바로 앞, HOME 이 비교 값을 읽기 **전에** 부른다. 다른 곳에서 보관·
    삭제하면 저장소는 공용 프로필만 비우고 세션 값은 그대로다 — 심기는 세션 값이 있으면 덮지 않는다.
    걷지 않으면 이 세션은 보관된 시나리오와 계속 견주고(GAP 이 그대로 그려진다), 영구 삭제면 토글이
    켜진 채 증감 없이 비어 있다(`_owned_comparison_revision` 이 조용히 끈다). 걷은 뒤 이어지는
    심기가 공용 프로필 값(다른 사용자가 고른 다른 시나리오 — 있으면)을 같은 회차에 심고, 없으면
    「GAP」 토글이 잠기고 툴팁이 까닭(`GAP_LOCKED_HELP`)을 말한다. 피커
    (`_render_comparison_picker`)도 같은 일을 하지만 「HOME 설정」 팝업을 연 회차에만 돈다 — 전에는
    숨은 `Preference` 탭이 매 회차 돌려 이 정리를 맡았다(2026-11-02 팝업으로 옮긴 뒤 검토에서 찾음).

    **회차마다 DB 를 보지 않는다** — 목록은 비교 대상 프로필과 같은 쓰기 세대의
    캐시(`listed_comparison_candidates`)라 보관·삭제 뒤 한 번만 읽는다. 새로 만든 시나리오는 세대를
    올리지 않아 캐시에 늦게 들 수 있으므로, 캐시에 없을 때만 DB 목록으로 한 번 더 보고 거기에도 없을
    때만 걷는다. 읽지 못하면 걷지 않는다 — 비교는 `_owned_comparison_revision` 이 회차마다 따로
    본다. 리비전은 보지 않는다 — 리비전 하나만 지우는 길이 저장소에 없다(append-only).
    """
    scenario_id = st.session_state.get(COMPARISON_SCENARIO_KEY)
    if scenario_id is None:
        return
    try:
        if str(scenario_id) in listed_comparison_candidates(database_path):
            return
        listed = {
            scenario.scenario_id
            for scenario in get_scenario_repository(database_path).list_scenarios()
        }
    except BOOTSTRAP_ERRORS:
        return
    if str(scenario_id) in listed:
        return
    st.session_state.pop(COMPARISON_SCENARIO_KEY, None)
    st.session_state.pop(COMPARISON_REVISION_KEY, None)


def _render_comparison_picker(database_path: str) -> None:
    """GAP 의 비교 대상. 시나리오와 리비전까지 골라 그 리비전의 계획을 쓴다.

    **지금 활성인 시나리오도 고를 수 있다.** 리비전이 달라지며 계획이 얼마나 바뀌었는지가
    비교의 중요한 쓰임이고, 시나리오가 하나뿐이면 그것을 빼는 순간 고를 것이 없어진다.
    지금 활성인 리비전을 그대로 고르면 자기와 견주는 셈이라 증감이 전부 0 이므로, 상자
    아래 값 줄의 「같은 리비전」 표지와 그 풍선으로 알린다(`_comparison_active_note`).

    **선택지 라벨에는 활성 상태를 붙이지 않는다.** Streamlit 1.63 선택 상자는 고른 항목의 라벨
    글자를 주고받는다. 라벨이 활성 리비전에 따라 바뀌면(전에는 「· 현재 활성」·「· 현재
    시나리오」를 붙였다) 시나리오를 불러온 뒤 브라우저가 옛 라벨을 되보내고, 서버는 그것을
    바뀐 값으로 읽어 다음 조작 하나를 앱 전체 재실행으로 만들고 저장 콜백이
    그 **라벨 글자**를 리비전 id 자리에 공용 프로필로 저장했다(2026-10-08 안정화 점검 계측).
    """
    with st.container(border=True):
        st.markdown("#### :material/compare_arrows: 비교 시나리오")
        repository = get_scenario_repository(database_path)
        seed_comparison_selection(database_path)
        try:
            scenarios = repository.list_scenarios()
        except BOOTSTRAP_ERRORS as exc:
            render_data_error(
                bootstrap_error_message(exc), code="HM-01", text="비교 시나리오를 읽지 못했습니다"
            )
            return
        if not scenarios:
            st.caption("저장된 시나리오가 없습니다.")
            st.session_state.pop(COMPARISON_SCENARIO_KEY, None)
            st.session_state.pop(COMPARISON_REVISION_KEY, None)
            return
        scenario_by_id = {scenario.scenario_id: scenario for scenario in scenarios}
        # 지운 시나리오가 세션에 남아 있으면 위젯이 옵션에 없는 값을 만나 죽는다.
        if st.session_state.get(COMPARISON_SCENARIO_KEY) not in scenario_by_id:
            st.session_state.pop(COMPARISON_SCENARIO_KEY, None)
            st.session_state.pop(COMPARISON_REVISION_KEY, None)
        elif COMPARISON_SCENARIO_KEY in st.session_state:
            # 선택지 글자는 시나리오 이름이라 다른 세션의 이름 바꾸기로 바뀐다. 고른 값을 매 회차
            # 다시 적어야 브라우저가 새 글자를 받는다 — 적지 않으면 옛 이름을 되보내 다음 회차에
            # 그 글자가 id 자리에 들어간다(AGENTS 9장 「글자가 바뀌는 것을 피할 수 없는 상자」).
            # 무효일 때 리비전 칸도 함께 지워야 해서 `prune_choice` 는 쓰지 않는다.
            st.session_state[COMPARISON_SCENARIO_KEY] = st.session_state[COMPARISON_SCENARIO_KEY]
        if not viewer_can("home.settings"):
            # HOME 설정을 저장할 수 없는 등급은 고른 값 글만 본다(설계 규칙 UI-INP-07 예외 ·
            # UI-NTF-05) — 메우기 쓰기(`_persist_comparison_choice`)도 하지 않는다.
            _render_comparison_value(repository, scenario_by_id)
            return
        scenario_id = st.selectbox(
            "비교 시나리오",
            options=[None, *scenario_by_id],
            format_func=lambda value: _comparison_label(scenario_by_id, value),
            key=COMPARISON_SCENARIO_KEY,
            persist_state="session",
            on_change=_save_comparison_scenario,
            args=(database_path,),
        )
        if scenario_id is None:
            st.session_state.pop(COMPARISON_REVISION_KEY, None)
            return
        try:
            revisions = repository.list_revisions(str(scenario_id))
        except BOOTSTRAP_ERRORS as exc:
            render_data_error(
                bootstrap_error_message(exc), code="HM-01", text="비교 리비전을 읽지 못했습니다"
            )
            return
        revision_by_id = {revision.revision_id: revision for revision in revisions}
        if not revision_by_id:
            st.session_state.pop(COMPARISON_REVISION_KEY, None)
            st.caption("선택한 시나리오에 저장된 리비전이 없습니다.")
            return
        # 시나리오를 바꾸면 앞서 고른 리비전은 남의 것이 된다. 위젯을 만들기 전에 그 시나리오의
        # 첫 리비전(선택 상자의 기본값)으로 **적는다.** 칸을 지우기만 하면 서버는 기본값을 쓰지만
        # 브라우저는 그 사실을 듣지 못해 앞 시나리오의 리비전 이름을 계속 보여 준다(2026-10-05 E2E).
        # 목록에 있는 값도 **매 회차** 다시 적는다 — 선택지 글자의 리비전명은 다른 세션이 바꿀 수
        # 있고, 적지 않으면 브라우저가 옛 글자를 되보내 1.63 이 첫 리비전으로 조용히 되돌린다
        # (AGENTS 9장 「글자가 바뀌는 것을 피할 수 없는 상자」). 적기는 `on_change` 를 부르지 않아
        # 공용 프로필을 다시 쓰지 않는다.
        prune_choice(
            COMPARISON_REVISION_KEY, list(revision_by_id), default=next(iter(revision_by_id))
        )
        active_revision_id = active_persisted_revision_id()
        st.selectbox(
            "비교 리비전",
            options=list(revision_by_id),
            format_func=lambda value: revision_label(revision_by_id[value]),
            key=COMPARISON_REVISION_KEY,
            persist_state="session",
            on_change=_save_comparison_revision,
            args=(database_path,),
        )
        # **위젯 기본값은 `on_change` 를 부르지 않는다.** 시나리오만 고르면 그 시점의
        # 콜백은 리비전 위젯이 생기기 전이라 `revision_id=None` 으로 저장하고, 뒤이어
        # 잡히는 리비전 기본값은 세션에만 들어간다. 그러면 다음 세션에서 짝이 맞지 않아
        # 「GAP」 토글이 꺼진 채로 뜨고, Preference 를 한 번 다녀와야 켜진다.
        _persist_comparison_choice(database_path, revision_by_id.keys())
        note = _comparison_active_note(
            selected_revision_id=st.session_state.get(COMPARISON_REVISION_KEY),
            active_revision=(
                revision_by_id.get(active_revision_id) if active_revision_id is not None else None
            ),
        )
        if note is not None:
            line, line_help = note
            st.caption(line, help=line_help)


def _render_comparison_value(
    repository: DuckDBScenarioRepository, scenario_by_id: Mapping[str, ScenarioSummary]
) -> None:
    """비교 대상의 값만 — 「시나리오 · 리비전」 한 줄(고르기 없음 — `_render_comparison_picker`).

    세션 값(공용 프로필에서 심은 것)을 그대로 보인다. 리비전 목록을 읽지 못하면 오류 표지 한 줄이다.
    """
    scenario_id = st.session_state.get(COMPARISON_SCENARIO_KEY)
    if scenario_id is None or scenario_id not in scenario_by_id:
        st.markdown(_comparison_label(dict(scenario_by_id), None))
        return
    scenario_name = literal_markdown(scenario_by_id[str(scenario_id)].scenario_name)
    try:
        revisions = repository.list_revisions(str(scenario_id))
    except BOOTSTRAP_ERRORS as exc:
        render_data_error(
            bootstrap_error_message(exc), code="HM-01", text="비교 리비전을 읽지 못했습니다"
        )
        return
    revision_id = st.session_state.get(COMPARISON_REVISION_KEY)
    revision = next((item for item in revisions if item.revision_id == revision_id), None)
    if revision is None and revisions:
        revision = revisions[0]
    revision_text = "—" if revision is None else literal_markdown(revision_label(revision))
    st.markdown(f"**{scenario_name}** · {revision_text}")


def _comparison_active_note(
    *,
    selected_revision_id: object,
    active_revision: RevisionSummary | None,
) -> tuple[str, str | None] | None:
    """고른 비교 대상과 지금 화면에 올라온 리비전의 관계 — 상자 아래 값 줄 하나와 그 풍선.

    선택지 라벨에 붙이던 활성 표시를 여기로 옮겼다. `active_revision` 은 비교 시나리오의 리비전
    가운데 지금 활성인 것이다 — 비교 시나리오가 활성 시나리오가 아니면 없다. 줄은 「**라벨** ·
    값」 이고 설명 문장을 두지 않는다 — 고른 리비전이 바로 그것이면 「같은 리비전」 표지이고 그 뜻은
    풍선(`COMPARISON_SAME_HELP`)이다.
    """
    if active_revision is None:
        return None
    if selected_revision_id == active_revision.revision_id:
        return f"**{COMPARISON_SAME_LABEL}** · {COMPARISON_ACTIVE_LABEL}", COMPARISON_SAME_HELP
    label = literal_markdown(revision_label(active_revision))
    return f"**{COMPARISON_ACTIVE_LABEL}** · {label}", None


def _persist_comparison_choice(database_path: str, revision_ids: Collection[str]) -> None:
    """프로필의 리비전 칸이 **그 시나리오의 것이 아닐 때만** 뒤늦게 메운다.

    선택 위젯의 기본값은 콜백을 부르지 않는다. 시나리오만 고른 순간의 콜백은 리비전
    위젯이 생기기 전이라 `revision_id=None` 으로 저장하고, 뒤이어 잡히는 리비전 기본값은
    세션에만 들어간다. 그 한 칸을 여기서 채운다 — 위젯이 다 그려진 뒤라 기본값이 보인다.

    시나리오 상자의 콜백(`_save_comparison_scenario`)도 리비전 칸을 비운 채 저장하므로, 그 칸을
    채우는 것이 이 함수다. 비어 있는 것만 메우지 않고 **「그 시나리오의 리비전 집합 안에
    있는가」**로 판정한다 — 프로필에 어긋난 짝(그 시나리오의 것이 아닌 리비전)이 남아 있으면 그것도
    바로잡는다. 집합은 피커가 이미 읽어 둔 것을 받으므로 DB 를 더 읽지 않는다.

    **그 밖의 불일치는 쓰지 않는다.** 프로필은 시나리오에 딸리지 않은 공용 값이라 다른 사용자도 같은
    행을 쓴다. 「세션과 다르다」를 「세션이 최신이다」로 읽으면, 남이 방금 고른 값을 이쪽 세션의 옛
    값으로 되쓰게 된다. Preference 는 「HOME 설정」 팝업이 열린 동안 매 회차 실행되므로(전에는 HOME
    탭이라 숨어서도 돌았다), 두 사람이 서로의 선택을 계속 뒤집는 핑퐁이 된다. 아무도 아무것도 고르지
    않아도 쓰기가 일어나 `version` 이 오르고 DB 가 dirty 로 표시된다.

    사용자가 실제로 고른 값은 두 상자의 콜백(`_save_comparison_scenario`·
    `_save_comparison_revision`)이 맡는다. 여기는 메우는 일만 한다.

    **저장에 실패해도 화면을 멈추지 않는다.** 이번 화면은 세션 값으로 이미 동작하고,
    남기지 못한 것은 다음 세션에서 기본값이 안 뜨는 정도의 일이다.
    """
    scenario_id = st.session_state.get(COMPARISON_SCENARIO_KEY)
    revision_id = st.session_state.get(COMPARISON_REVISION_KEY)
    if scenario_id is None or revision_id is None:
        return
    current = (str(scenario_id), str(revision_id))
    try:
        profile = load_global_comparison_scenario(database_path)
        if profile.scenario_id != current[0] or profile.revision_id in revision_ids:
            return
        get_scenario_repository(database_path).replace_global_comparison_scenario(
            current[0],
            current[1],
            source="HOME 비교 대상 선택",
        )
    except (*BOOTSTRAP_ERRORS, ValueError):
        return
    clear_global_comparison_scenario_cache()
    _recheck_intro_summary()


@lowers_app_run
@on_press
def _save_comparison_scenario(database_path: str) -> None:
    """비교 **시나리오** 상자의 콜백. 고른 시나리오를 리비전 칸을 비운 채 공용 프로필에 남긴다.

    선택 위젯이라 저장 버튼을 따로 두지 않는다 — 고르는 것이 곧 결정이고, 버튼을 한 번 더
    누르게 하면 눌렀는지 아닌지가 화면에 남지 않는다.

    **리비전은 여기서 정하지 않는다.** 시나리오를 바꾼 순간 세션의 리비전은 앞 시나리오의 것이다.
    같은 회차에 피커가 그 시나리오의 리비전(세션 값이 그 시나리오의 것이 아니면 첫 리비전)을 잡고,
    `_persist_comparison_choice` 가 비운 칸을 그 값으로 메운다. 두 상자가 콜백 하나를 나눠 쓰던
    때는 앞 시나리오의 리비전이 함께 와서, 공용 프로필이 이미 그 시나리오의 다른 리비전을 가리키면
    고른 것이 저장되지 않았다(2026-10-08 적대적 리뷰 F1).

    **저장에 실패해도 화면을 멈추지 않는다.** 비교 대상은 이번 화면에서 이미 세션 값으로
    동작하고, 남기지 못한 것은 다음 세션에서 기본값이 안 뜨는 정도의 일이다. 그것 때문에
    대시보드가 서면 손해가 더 크다.

    DB 에 쓰는 콜백이라 실행 표지를 내려 둔다(`lowers_app_run`) — 쓰는 동안 누른 사이드바 조작이 이
    실행을 끊어도 그 누름이 프래그먼트만 돌려 새 비교 대상 전의 본문을 남기지 않는다(리비전 상자도
    같다).
    """
    scenario_id = st.session_state.get(COMPARISON_SCENARIO_KEY)
    if scenario_id is None:
        # 시나리오를 비우면 리비전은 남의 것이 된다. 짝을 맞춰 함께 비운다.
        st.session_state.pop(COMPARISON_REVISION_KEY, None)
    _replace_comparison_profile(
        database_path, lambda repository: _scenario_choice(repository, scenario_id)
    )


@lowers_app_run
@on_press
def _save_comparison_revision(database_path: str) -> None:
    """비교 **리비전** 상자의 콜백. 고른 리비전이 고른 시나리오의 것일 때만 공용 프로필에 남긴다."""
    scenario_id = st.session_state.get(COMPARISON_SCENARIO_KEY)
    revision_id = st.session_state.get(COMPARISON_REVISION_KEY)
    _replace_comparison_profile(
        database_path,
        lambda repository: _revision_choice(repository, scenario_id, revision_id),
    )


def _replace_comparison_profile(
    database_path: str,
    choose: Callable[[DuckDBScenarioRepository], tuple[str | None, str | None] | None],
) -> None:
    """`choose` 가 낸 짝을 공용 프로필에 쓴다. 짝이 없거나 프로필과 같으면 쓰지 않는다.

    콜백은 Streamlit 이 「바뀌었다」고 본 회차마다 불리는데, 브라우저가 같은 항목을 다른 글자로
    되보낸 경우에도 그렇게 본다. 공용 프로필이라 쓸 때마다 `version` 이 오르고 DB 가 dirty 가
    되므로 같은 짝은 다시 쓰지 않는다.

    콜백은 `app.py` 의 실행 핀 밖(스크립트 본문 전)에서 돈다. 유효성 확인(`choose` 의 목록 읽기)·
    프로필 읽기·쓰기가 연결마다 DuckDB 인스턴스를 새로 만들지 않게 여기서 핀을 잡는다. 핀은 첫
    연결 때 잡히고 이 블록이 끝나면 풀린다 — 목록은 캐시 없이 DB 에서 읽는다.
    """
    with pinned_connections(Path(database_path)):
        try:
            repository = get_scenario_repository(database_path)
            chosen = choose(repository)
            if chosen is None:
                return
            profile = load_global_comparison_scenario(database_path)
            if (profile.scenario_id, profile.revision_id) == chosen:
                return
            repository.replace_global_comparison_scenario(
                chosen[0], chosen[1], source="HOME 비교 대상 선택"
            )
        except (*BOOTSTRAP_ERRORS, ValueError):
            return
    clear_global_comparison_scenario_cache()
    _recheck_intro_summary()


def _scenario_choice(
    repository: DuckDBScenarioRepository, scenario_id: object
) -> tuple[str | None, str | None] | None:
    """시나리오 상자가 받은 값의 저장할 짝. 실제 시나리오 id 가 아니면(라벨 글자 등) `None`."""
    if scenario_id is None:
        return None, None
    chosen = str(scenario_id)
    if chosen not in {scenario.scenario_id for scenario in repository.list_scenarios()}:
        return None
    return chosen, None


def _revision_choice(
    repository: DuckDBScenarioRepository, scenario_id: object, revision_id: object
) -> tuple[str | None, str | None] | None:
    """리비전 상자가 받은 값의 저장할 짝. 고른 시나리오의 실제 리비전이 아니면 `None`."""
    if scenario_id is None or revision_id is None:
        return None
    chosen_scenario, chosen_revision = str(scenario_id), str(revision_id)
    revision_ids = {revision.revision_id for revision in repository.list_revisions(chosen_scenario)}
    if chosen_revision not in revision_ids:
        return None
    return chosen_scenario, chosen_revision


def _comparison_label(scenarios: dict[str, ScenarioSummary], value: str | None) -> str:
    """비교 시나리오 선택지의 글. 활성 상태와는 무관하지만 시나리오 이름 바꾸기로 바뀔 수 있어
    `_render_comparison_picker` 가 고른 값을 매 회차 되쓴다."""
    if value is None:
        return "선택 안 함"
    return scenarios[value].scenario_name


def render_threshold_editor(
    *,
    months: Sequence[int],
    month_labels: Sequence[str],
    threshold_profile: GlobalSecurementThreshold,
    database_path: str,
) -> None:
    """확보율 판정 기준 — 기본 확보·경고 두 칸과 월별 예외 표(2026-10-06 사용자 결정).

    판정 기준은 시나리오와 무관한 공용 정책값이고 **여기 한 곳**에서만 정한다(사이드바 입력은
    없앴다). 월별 표의 빈칸은 그 달 그 항목이 기본값을 따른다. 입력은 **정수 퍼센트**(120)이고
    저장은 비율(1.2)이다(2026-11-01 사용자 결정 — 옛 저장값 1.095 도 칸에는 110 으로 선다). 기본 두
    칸과 월별 표 칸은 모두 소수점을 받아 사사오입한 정수로 보이고 그 값으로 저장한다(109.5 → 110 —
    `DEFAULT_THRESHOLD_FORMAT`·`MONTH_THRESHOLD_STEP`, `whole_percent`). 받는 범위는 50 ~ 300% 이고
    밖의 칸이 있으면 저장하지 않고 그 칸을 적는다(`_reject_out_of_range` — 제약 확보율과 한 범위).
    판정은 확보율을 사사오입한 정수 % 로 견준다(`securement_threshold.meets_threshold`). 저장은 공용
    프로필 교체이며 편집을 시작할 때 본 version 과 대조한다.

    **바꾼 것 없는 저장은 새 버전을 만들지 않는다**(2026-11-01 개선 I5) — 최신 저장본을 보고 고친
    값이 그 저장본과 같으면(`SecurementThresholds.same_as`) 쓰지 않고 「바뀐 것이 없습니다」 를
    알린다(변경 메모만 적은 저장도 같다). 아직 저장본이 없으면(v0 — 보이는 값은 공식버전 프리셋·코드
    기본값) 첫 저장이 그 값을 공용 기준으로 고정하므로 쓴다.
    """
    submitted_base = seen(THRESHOLD_BASE_VERSION_KEY)
    read_only = _settings_read_only()
    with st.container(border=True):
        render_profile_heading(
            "#### :material/rule: 확보율 판정 기준",
            threshold_profile,
            key="home_threshold",
            empty=(
                f"아직 저장하지 않아 {threshold_profile.fallback} 값"
                f"(확보 {_exact_percent(threshold_profile.default_secure)} · 경고 "
                f"{_exact_percent(threshold_profile.default_warning)})을 씁니다"
            ),
            detail=_threshold_detail(threshold_profile),
        )
        stored = _thresholds_by_month(threshold_profile)
        outside = sorted(set(stored) - set(months))
        with st.container() if read_only else st.form("home_threshold_form"):
            submitted, note = False, ""
            # 작업 줄(저장·메모)은 표 **위**다 — 선행 B/O 편집기와 같은 결이다.
            if not read_only:
                with st.container(horizontal=True, vertical_alignment="bottom", gap="small"):
                    submitted = st.form_submit_button(
                        "판정 기준 저장",
                        icon=":material/save:",
                        type="primary",
                        help=SHARED_SAVE_HELP,
                    )
                    ready_note_field(THRESHOLD_NOTE_KEY, submitted=submitted, start=submitted_base)
                    # 이름 줄 없이 칸 안 안내 글이 이름을 말한다(`note_placeholder` — 2026-11-09
                    # 상단 띠 재고 · 꼴은 사용자 수락 11-10 Q-12, 설계 규칙 UI-CON-03 · UI-TXT-01
                    # 예외).
                    note = st.text_input(
                        "변경 메모",
                        placeholder=note_placeholder("27년 이후 확보 기준 120% 적용"),
                        key=THRESHOLD_NOTE_KEY,
                        label_visibility="collapsed",
                    )
            # 저장 결과(성공·오류)는 누른 버튼 바로 아래 한 자리다. 거부 글도 그 알림 칸 안에 쓴다 —
            # 칸을 한 겹 더 싸면 알림이 없는 회차에 바깥 칸이 비지 않아 폼 줄 사이를 한 번 더
            # 먹는다(`app_header.EMPTY_FORM_SLOT_SELECTOR` — 2026-11-09 사용자 검수 g18).
            notice = render_flash(THRESHOLD_FLASH_KEY)
            with notice:
                refused = take_refusal(THRESHOLD_SAVE_NAME)
                if refused is not None:
                    st.error(refused)
            # 두 칸도 key 끝에 이 회차가 그린 저장본 version 을 붙인다(`threshold_widget_key` —
            # Top5 구간과 같다). key 가 없으면 위젯 id 가 `value` 를 따라 **값이 바뀐 칸만** 새로
            # 서서, 남이 확보만 바꿔 저장하면 남의 확보 값과 이 화면이 친 경고 값이 섞인 채
            # 저장됐다(2026-11-02 E2E). 고정 key 는 한 번 그려진 뒤 `value` 를 무시해 남이 바꾼
            # 기본값을 못 본다. 저장본이 없는 v0 은 보이는 값이 최신 공식버전 프리셋이라 그 두
            # 값도 붙여, 공식버전이 바뀌면 두 칸이 함께 새 값으로 선다. 이 칸은 세션에 적지
            # 않으므로 `value=` 를 함께 줘도 경고가 없다.
            defaults_view = (
                (threshold_profile.version,)
                if threshold_profile.version
                else (
                    0,
                    _percent_value(threshold_profile.default_secure),
                    _percent_value(threshold_profile.default_warning),
                )
            )
            secure_column, warning_column = st.columns(2)
            with secure_column:
                typed_secure = st.number_input(
                    "기본 확보 기준(%)",
                    value=float(_percent_value(threshold_profile.default_secure)),
                    # 하한은 0 이고 상한은 두지 않는다. 칸은 저장본·공식버전 프리셋이 무엇이든
                    # 그려져야 고칠 수 있고(범위 밖 값을 칸 범위로 막으면 칸이 서지 않는다), 범위
                    # 밖·0 이하 값은 저장 검사가 어느 칸인지 적어 거부한다.
                    min_value=0.0,
                    step=DEFAULT_THRESHOLD_STEP,
                    format=DEFAULT_THRESHOLD_FORMAT,
                    key=threshold_widget_key(THRESHOLD_DEFAULT_SECURE_KEY, *defaults_view),
                    disabled=read_only,
                    help=(
                        f"확보율이 이 값 이상이면 확보입니다({threshold_range_text()} 의 정수 % — "
                        "소수를 치면 사사오입한 정수로 보이고 저장합니다, 109.5 → 110). 확보율은 "
                        "소수 첫째 자리에서 반올림해 견줍니다 — 110 이면 109.5% 도 확보이고 여유는 "
                        "0 으로 적습니다. 월별 표에서 비워 둔 달은 이 값을 씁니다."
                    ),
                )
            with warning_column:
                typed_warning = st.number_input(
                    "기본 경고 기준(%)",
                    value=float(_percent_value(threshold_profile.default_warning)),
                    min_value=0.0,
                    step=DEFAULT_THRESHOLD_STEP,
                    format=DEFAULT_THRESHOLD_FORMAT,
                    key=threshold_widget_key(THRESHOLD_DEFAULT_WARNING_KEY, *defaults_view),
                    disabled=read_only,
                    help=(
                        "이 값 미만은 부족, 이 값 이상·확보 기준 미만은 경고입니다"
                        f"({threshold_range_text()} 의 정수 % — 소수는 사사오입, 확보 기준과 같이 "
                        "반올림해 견줍니다)."
                    ),
                )
            # 저장·견주기는 사사오입한 정수 % 다 — 칸이 보이는 값(`%.0f`)과 같은 수다.
            default_secure = whole_percent(typed_secure)
            default_warning = whole_percent(typed_warning)
            edited: pd.DataFrame | None = None
            if months:
                table = pd.DataFrame(
                    [
                        [label, *[_cell_percent(stored.get(month), index) for month in months]]
                        for index, label in enumerate((SECURE_COLUMN, WARNING_COLUMN))
                    ],
                    columns=[DIMENSION_COLUMN, *month_labels],
                    # 달 칸은 늘 float64 다 — 두 줄 모두 빈 달이 Arrow null 이면 남의 저장으로 첫
                    # 값이 들어온 회차에 데이터 서명이 바뀌어 폼 안의 보내지 않은 편집이 사라진다.
                ).astype({label: "float64" for label in month_labels})
                # 표 도구 막대가 바로 위 「기본 경고 기준(%)」 −/+ 를 덮지 않게 띄운다(AGENTS 9장
                # 「표 도구 막대」 — 오른쪽 칸 숫자 칸이라 단추가 표 오른쪽 끝 위에 선다).
                toolbar_clearance()
                # key 끝에 이 회차가 그린 저장본 version 을 붙인다(`threshold_widget_key`) — 남이
                # 저장한 뒤의 회차(탭 왕복 · 거부 뒤 · 제출)는 새 위젯이라 보내지 않은 편집을 버리고
                # 최신을 그린다. 제출 회차라면 대조 값(`submitted_base`)이 옛 version 이라 저장소가
                # 거부한다. 이것은 위젯 key 일 뿐 대조 값이 아니다.
                edited = st.data_editor(
                    table,
                    key=threshold_widget_key(THRESHOLD_EDITOR_KEY, threshold_profile.version),
                    hide_index=True,
                    num_rows="fixed",
                    width="stretch",
                    # 빈칸은 「기본값을 따른다」는 뜻이라 `None` 글자가 아니라 빈칸으로 그린다.
                    placeholder="",
                    disabled=True if read_only else [DIMENSION_COLUMN],
                    column_config={
                        DIMENSION_COLUMN: st.column_config.TextColumn(
                            DIMENSION_COLUMN, width="small"
                        ),
                        # 칸은 소수점을 받고(`step` 0.1) 사사오입한 정수 % 로 보인다(`%.0f` — 저장도
                        # 사사오입 정수, `validate_securement_thresholds`). 1 단위 칸(`step=1`)은
                        # Glide 편집기가 소수점 키를 버려 109.5 가 1095 로 저장됐다(2026-11-01 E2E).
                        **{
                            label: st.column_config.NumberColumn(
                                label,
                                step=MONTH_THRESHOLD_STEP,
                                format=MONTH_THRESHOLD_FORMAT,
                                help=MONTH_THRESHOLD_HELP,
                            )
                            for label in month_labels
                        },
                    },
                )
            else:
                st.caption("조회기간에 계획이 있는 달이 없어 월별 칸이 없습니다.")
            # 표에 보이지 않는 달은 여기서 고칠 수 없다. 그 달이 새 기본값과 거꾸로 짝이 되어 저장을
            # 막을 때 조회기간을 바꾸지 않고도 풀 수 있게, 기간 밖 예외를 지우는 길을 둔다. 이 칸은
            # 그런 달이 있을 때만 서서 숨은 달의 표지를 겸한다 — 남아 있는 동안의 뜻은 풍선이
            # 말하고 표 밑에 따로 안내 글을 두지 않는다(설계 규칙 UI-TXT-01 · AMB-02).
            clear_outside = bool(
                outside
                and not read_only
                and st.checkbox(
                    f"조회기간 밖 월별 기준 {len(outside):,}개월 지우기({_month_labels(outside)})",
                    key=THRESHOLD_CLEAR_OUTSIDE_KEY,
                    help=THRESHOLD_CLEAR_OUTSIDE_HELP,
                )
            )
        if not submitted:
            # 이 회차가 그린 저장본이 사용자가 본 화면이다 — 제출·충돌 회차에는 적지 않는다
            # (write_guard).
            remember_seen(THRESHOLD_BASE_VERSION_KEY, threshold_profile.version)
            return
        # 표지 dict 는 저장 전에 받아 둔다 — 저장 뒤 세션 칸 접근은 둘째 누름의 회차에 끊길 수 있다.
        save_marks = own_save_marks()
        conflict_marks = profile_conflict_marks()
        held = held_profile_conflict(conflict_marks, THRESHOLD_SAVE_NAME)
        if held is not None:
            # 남의 저장에 거부된 누름의 둘째 누름이다 — 옛 화면의 입력이라 저장하지 않고 그 거부를
            # 다시 알린다(write_guard). 이 회차가 거부 회차의 글을 이미 꺼내 그렸으면 한 번만
            # (2026-10-26 E2E — 둘째 누름이 거부 뒤 회차를 글을 꺼내기 전에 끊는다). 이 회차가 그린
            # 최신 저장본이 사용자가 보게 될 화면이라 본 version 은 적는다 — 둘째 누름이 거부 뒤
            # 회차(제출 아님)를 끊어 그 회차가 적지 못했다.
            remember_seen(THRESHOLD_BASE_VERSION_KEY, threshold_profile.version)
            if refused != held:
                notice.error(held)
            return
        if not isinstance(submitted_base, int):
            # 편집을 시작한 version 을 모른다 — 지금 version 으로 대체하지 않는다(write_guard).
            queue_refusal(THRESHOLD_SAVE_NAME, SEEN_MISSING_MESSAGE)
            st.rerun(scope="app")
        expected_version = submitted_base
        notices = notice_marks()
        try:
            if _thresholds_same_as_saved(
                threshold_profile,
                expected_version,
                default_secure=float(default_secure) / 100.0,
                default_warning=float(default_warning) / 100.0,
                rows=_threshold_rows(
                    threshold_profile,
                    months=months,
                    month_labels=month_labels,
                    edited=edited,
                    clear_outside=clear_outside,
                ),
            ):
                # 방금 저장한 같은 값의 느린 둘째 누름(새로 그린 칸에 닿았다)이면 알림 칸이 그
                # 성공을 이미 다시 그렸다 — 「바뀐 것이 없습니다」 로 덮지도 겹쳐 쓰지도
                # 않는다(write_guard.held_notice).
                if held_notice(THRESHOLD_FLASH_KEY) is None:
                    notice.info(THRESHOLD_UNCHANGED_MESSAGE, icon=":material/info:")
                return
            _save_thresholds(
                database_path,
                months=months,
                month_labels=month_labels,
                edited=edited,
                default_secure=float(default_secure),
                default_warning=float(default_warning),
                threshold_profile=threshold_profile,
                expected_version=expected_version,
                source=note.strip() or "웹 직접 편집",
                clear_outside=clear_outside,
                save_marks=save_marks,
            )
        except ProfileVersionConflict as exc:
            # 다른 세션이 저장한 것이 아직 이 화면에 없을 수 있다. 다음 회차가 최신 저장본을 그리게
            # 캐시를 비운다. 이 회차는 본 version 을 올리지 않는다 — 다음 회차(제출 아님)가 적는다.
            clear_global_securement_threshold_cache()
            if is_own_save(THRESHOLD_SAVE_NAME, exc.expected, exc.stored, save_marks):
                # 같은 단추의 빠른 두 번 누름이다 — 첫 누름이 이미 저장했다(write_guard). 끊긴 첫
                # 회차가 못 비운 메모 칸도 비운다(saved_note).
                queue_flash(THRESHOLD_FLASH_KEY, THRESHOLD_SAVED_MESSAGE)
                mark_note_saved_again(THRESHOLD_NOTE_KEY, note)
            else:
                # 버전 충돌의 원문이 무엇을 할지 말한다(물결표만 막아 그대로).
                message = bootstrap_error_message(exc)
                note_profile_conflict(conflict_marks, THRESHOLD_SAVE_NAME, message)
                queue_refusal(THRESHOLD_SAVE_NAME, message)
            st.rerun(scope="app")
        except BOOTSTRAP_ERRORS as exc:
            # 검증 실패(어느 달인지)는 ValueError 이고 원문이 고칠 곳을 말한다(물결표만 막아
            # 그대로).
            notice.error(bootstrap_error_message(exc))
        else:
            # 느린 둘째 누름이 이 알림을 다시 낸다(write_guard.held_notice — 위 「바뀐 것이
            # 없습니다」 갈래).
            note_notice(notices, THRESHOLD_FLASH_KEY, THRESHOLD_SAVED_MESSAGE)
            queue_flash(THRESHOLD_FLASH_KEY, THRESHOLD_SAVED_MESSAGE)
            mark_note_saved(THRESHOLD_NOTE_KEY, note)
            st.rerun(scope="app")


def threshold_widget_key(prefix: str, version: int, *identity: int) -> str:
    """판정 기준 칸의 위젯 key — 끝에 그 회차가 그린 저장본 version 을 든다(Top5 구간과 같은 규칙,
    `render_threshold_editor`). `identity` 는 version 이 같아도 보이는 값이 바뀌는 v0 의 기본 두
    칸이 그 값을 덧붙인다.

    key 가 같은 `num_rows="fixed"` 편집표는 데이터 서명(칸·행·형)이 같으면 같은 위젯이라 값이
    바뀌어도 브라우저가 보내지 않은 폼 편집을 들고 있다. 그 사이 본 version 만 최신으로 올라 남이
    저장한 월별 기준을 거부 없이 덮었다(2026-11-02 E2E — 입력 비가동 `manual_editor_key` 와 같은
    결함). 제출 회차도 그린 저장본 version 이다 — 거부된 누름의 둘째 누름(`held_profile_conflict`)
    회차가 본 version 을 그 저장본으로 적으므로, 그 회차가 그린 칸과 다음 누름의 칸이 같은
    위젯이어야 그 뒤 친 값이 닿는다.
    """
    return f"{prefix}__v{int(version)}" + "".join(f"_{int(part)}" for part in identity)


def _threshold_rows(
    threshold_profile: GlobalSecurementThreshold,
    *,
    months: Sequence[int],
    month_labels: Sequence[str],
    edited: pd.DataFrame | None,
    clear_outside: bool = False,
) -> pd.DataFrame:
    """저장할 월별 행 — 표에 보이는 달만 갈아 끼우고 조회기간 밖 저장분은 그대로 둔다(선행 B/O 와
    같은 규칙). `clear_outside` 면 조회기간 밖 월별 기준을 지운 뒤 합친다."""
    rows = threshold_profile.rows
    if clear_outside:
        rows = rows.loc[rows["생산계획년월"].isin([int(month) for month in months])]
    if edited is not None and months:
        secure_row = edited.iloc[0]
        warning_row = edited.iloc[1]
        rows = merge_securement_threshold_edits(
            rows,
            list(months),
            [_ratio_or_none(secure_row[label]) for label in month_labels],
            [_ratio_or_none(warning_row[label]) for label in month_labels],
        )
    return rows


def _thresholds_same_as_saved(
    threshold_profile: GlobalSecurementThreshold,
    expected_version: int,
    *,
    default_secure: float,
    default_warning: float,
    rows: pd.DataFrame,
) -> bool:
    """저장할 기준(비율)이 이 회차가 그린 최신 저장본과 같은가 — 바꾼 것 없는 저장(개선 I5).

    편집을 시작한 version 이 그 저장본이어야 한다 — 옛 화면의 저장은 견주지 않고 저장소의 버전
    대조에 맡긴다(남의 저장 뒤라면 거부). 저장본이 없으면(v0) 늘 다르다고 본다.
    """
    if threshold_profile.version <= 0 or expected_version != threshold_profile.version:
        return False
    candidate = build_securement_thresholds(default_secure, default_warning, rows)
    return candidate.same_as(threshold_profile.thresholds)


def _save_thresholds(
    database_path: str,
    *,
    months: Sequence[int],
    month_labels: Sequence[str],
    edited: pd.DataFrame | None,
    default_secure: float,
    default_warning: float,
    threshold_profile: GlobalSecurementThreshold,
    expected_version: int,
    source: str,
    clear_outside: bool = False,
    save_marks: dict[str, tuple[SeenToken, SeenToken]] | None = None,
) -> GlobalSecurementThreshold:
    """표에 보이는 달만 갈아 끼우고(`_threshold_rows`) 검증한 뒤 공용 판정 기준을 교체한다.

    받는 범위(50 ~ 300% — `THRESHOLD_RANGE`) 밖의 칸이 하나라도 있으면 저장소에 가지 않고 그 칸을
    적어 거부한다(`_reject_out_of_range`, 2026-11-01 사용자 결정).
    """
    rows = _threshold_rows(
        threshold_profile,
        months=months,
        month_labels=month_labels,
        edited=edited,
        clear_outside=clear_outside,
    )
    _reject_out_of_range(months, default_secure / 100.0, default_warning / 100.0, rows)
    _reject_hidden_reversed_months(months, default_secure / 100.0, default_warning / 100.0, rows)
    saved = get_scenario_repository(database_path).replace_global_securement_threshold(
        default_secure / 100.0,
        default_warning / 100.0,
        rows,
        source=source,
        expected_version=expected_version,
    )
    # 제 저장 짝은 저장소에 쓴 **바로 뒤**, 세션 칸을 건드리는 뒷정리(입장 화면 확인 비우기)
    # **앞**에 적는다 — 뒷정리는 둘째 누름의 회차에 끊길 수 있는 자리다(write_guard).
    if save_marks is not None:
        remember_own_save(THRESHOLD_SAVE_NAME, expected_version, saved.version, save_marks)
    clear_global_securement_threshold_cache()
    # 입장 화면 Summary 도 같은 기준으로 판정한다(새 기준의 지문으로 새로 만든다).
    _recheck_intro_summary()
    return saved


def _reject_out_of_range(
    months: Sequence[int],
    default_secure: float,
    default_warning: float,
    rows: pd.DataFrame,
) -> None:
    """받는 범위 밖의 칸(달 · 항목 · 값)을 적어
    거부한다(`securement_threshold.require_threshold_range` 와 같은 글). 그 가운데 표에 보이지 않는
    달이 있으면 고칠 길도 붙인다 — 범위 밖 옛 저장본(1095% 오타)이 조회기간 밖 달에 남아 있으면 그
    달을 이 화면에서 볼 수 없다."""
    cells = out_of_range_thresholds(default_secure, default_warning, rows)
    if not cells:
        return
    message = threshold_range_message(cells)
    visible = {int(month) for month in months}
    hidden = sorted({cell.month for cell in cells if cell.month is not None} - visible)
    if hidden:
        message += (
            f" 조회기간 밖 달 {with_topic_particle(_month_labels(hidden))} 표에 보이지 않습니다 — "
            "조회기간을 넓혀 그 달을 고치거나, 「조회기간 밖 월별 기준 지우기」를 체크하고 "
            "저장하세요."
        )
    raise ValueError(message)


def _reject_hidden_reversed_months(
    months: Sequence[int],
    default_secure: float,
    default_warning: float,
    rows: pd.DataFrame,
) -> None:
    """새 기본값과 합쳐 거꾸로 짝이 되는 달이 표에 보이지 않으면 고칠 길까지 적어 거부한다.

    저장 검증도 같은 달을 거부하지만 그 문구만으로는 표에 없는 달을 어디서 고칠지 알 수 없다.
    기본값 자체가 잘못된 경우는 저장 검증의 문구가 더 정확하므로 여기서는 보지 않는다.
    """
    if not 0 < default_warning <= default_secure:
        return
    visible = {int(month) for month in months}
    hidden = [
        month
        for month in reversed_threshold_months(
            build_securement_thresholds(default_secure, default_warning, rows)
        )
        if month not in visible
    ]
    if hidden:
        raise ValueError(
            f"조회기간 밖 달 {with_topic_particle(_month_labels(hidden))} 이 기본값과 합치면 경고 "
            "기준이 확보 기준보다 큽니다. 표에 보이지 않는 달이라 조회기간을 넓혀 그 달을 "
            "고치거나, 「조회기간 밖 월별 기준 지우기」를 체크하고 저장하세요."
        )


def _threshold_detail(threshold_profile: GlobalSecurementThreshold) -> str:
    """버전 캡션의 앞머리. 기본값과 월별 예외 수를 함께 적는다."""
    base = (
        f"기본 확보 {_exact_percent(threshold_profile.default_secure)} · "
        f"경고 {_exact_percent(threshold_profile.default_warning)}"
    )
    count = len(threshold_profile.rows)
    return f"{base} · 월별 예외 {count:,}개월" if count else base


def _thresholds_by_month(
    threshold_profile: GlobalSecurementThreshold,
) -> dict[int, tuple[float | None, float | None]]:
    return {
        month: (secure, warning) for month, secure, warning in threshold_profile.thresholds.monthly
    }


def _percent_value(ratio: float) -> int:
    """비율 기준을 입력 칸의 정수 % 로(사사오입 — 옛 저장값 1.095 도 110, `threshold_percent`)."""
    return threshold_percent(ratio)


def _exact_percent(ratio: float) -> str:
    """캡션용 기준 글자 — 정수 %(옛 저장값 1.095 도 「110%」)."""
    return threshold_percent_label(ratio)


def _cell_percent(pair: tuple[float | None, float | None] | None, index: int) -> float | None:
    if pair is None:
        return None
    value = pair[index]
    return None if value is None else float(_percent_value(value))


def _ratio_or_none(value: object) -> float | None:
    """표 칸(정수 %)을 비율로. 빈칸은 None — 그 달 그 항목은 기본값이다. 소수가 들어와도 저장
    검증이 사사오입 정수 % 로 맞춘다(`validate_securement_thresholds`)."""
    numeric = pd.to_numeric(pd.Series([value], dtype="object"), errors="coerce").iloc[0]
    return None if pd.isna(numeric) else float(numeric) / 100.0


@dataclass(frozen=True)
class _MonthlyAmountEditor:
    """월별 억Gb 한 줄 편집기(선행 B/O·선행 입고 실적)의 글자와 키.

    두 편집기는 모양·저장 규칙(`services/monthly_amount`)이 같고 이름과 저장 자리만 다르다. 폼을
    두 벌 적으면 한쪽만 고쳐져 두 상자가 다르게 움직인다. 키는 편집기마다 따로다 — 선행 B/O 의
    키는 예전 이름 그대로 둬 남아 있는 세션 값이 이어진다.
    """

    title: str
    empty: str
    form_key: str
    save_label: str
    note_key: str
    save_row_key: str
    placeholder: str
    flash_key: str
    editor_key: str
    row_label: str
    saved_message: str
    unchanged_message: str
    value_column: str


_ADVANCE_LOAD_EDITOR = _MonthlyAmountEditor(
    title="#### :material/fast_forward: 선행 B/O",
    empty="아직 넣은 선행 B/O 가 없습니다",
    form_key="home_advance_load_form",
    save_label="선행 B/O 저장",
    note_key=ADVANCE_NOTE_KEY,
    save_row_key=ADVANCE_SAVE_ROW_KEY,
    placeholder=note_placeholder("26.07 선행 B/O 재공 반영"),
    flash_key="home_advance_flash",
    editor_key=ADVANCE_EDITOR_KEY,
    row_label=ADVANCE_LOAD_ROW_LABEL,
    saved_message="선행 B/O 를 공용 설정으로 저장했습니다.",
    unchanged_message=(
        "바뀐 것이 없습니다 — 보이는 달의 값이 지금 선행 B/O 그대로라 새 버전을 만들지 않았습니다."
    ),
    value_column=ADVANCE_LOAD_VALUE_COLUMN,
)
_ADVANCE_SHIPMENT_EDITOR = _MonthlyAmountEditor(
    title="#### :material/local_shipping: 선행 입고 실적",
    empty="아직 넣은 선행 입고 실적이 없습니다",
    form_key="home_advance_shipment_form",
    save_label="선행 입고 저장",
    note_key=ADVANCE_SHIPMENT_NOTE_KEY,
    save_row_key=ADVANCE_SHIPMENT_SAVE_ROW_KEY,
    placeholder=note_placeholder("26.03 선행 입고 실적 반영"),
    flash_key=ADVANCE_SHIPMENT_FLASH_KEY,
    editor_key=ADVANCE_SHIPMENT_EDITOR_KEY,
    row_label=ADVANCE_SHIPMENT_ROW_LABEL,
    saved_message="선행 입고 실적을 공용 설정으로 저장했습니다.",
    unchanged_message=(
        "바뀐 것이 없습니다 — 보이는 달의 값이 지금 선행 입고 실적 그대로라 새 버전을 만들지 "
        "않았습니다."
    ),
    value_column=ADVANCE_SHIPMENT_VALUE_COLUMN,
)
# 두 편집기가 같이 쓰는 `구분` 칸 폭(px). 두 상자의 행 이름 가운데 가장 긴 것에 맞춘다 —
# `small`(75px)이면 「선행 입고 실적」이 「선행 입고 실ㅈ」로 잘린다. 폭이 하나라 두 상자의 달
# 칸이 같은 자리에 선다. 글자 폭은 분류 칸과 같은 셈(`text_width_units` × 글자 단위 px)이고,
# 칸 좌우 여백을 더한다.
_MONTHLY_AMOUNT_LABEL_PADDING_PX = 20
_MONTHLY_AMOUNT_LABEL_WIDTH_PX = round(
    max(
        text_width_units(text)
        for text in (
            DIMENSION_COLUMN,
            _ADVANCE_LOAD_EDITOR.row_label,
            _ADVANCE_SHIPMENT_EDITOR.row_label,
        )
    )
    * tokens.CLASSIFICATION_TEXT_UNIT_PX
    + _MONTHLY_AMOUNT_LABEL_PADDING_PX
)


def _render_advance_editor(
    *,
    months: Sequence[int],
    month_labels: Sequence[str],
    advance_profile: GlobalAdvanceLoad,
    database_path: str,
) -> None:
    """선행 B/O — 계획 밖으로 앞서 만든 B/O 재공(억Gb). 「선행 B/O」 토글을 켠 화면의 계획에
    더한다."""

    def merge(values: Sequence[object]) -> pd.DataFrame:
        return merge_advance_load_edits(advance_profile.rows, list(months), values)

    def save(values: Sequence[object], source: str) -> None:
        frame = merge(values)
        repository = get_scenario_repository(database_path)
        save_once(
            ADVANCE_LOAD_SAVE_NAME,
            _amounts_input(months, values, source),
            lambda: repository.replace_global_advance_load(frame, source=source),
            wrote=_saved,
        )
        clear_global_advance_load_cache()
        _recheck_intro_summary()

    _render_monthly_amount_editor(
        _ADVANCE_LOAD_EDITOR,
        months=months,
        month_labels=month_labels,
        profile=advance_profile,
        stored=amounts_by_month(advance_profile.rows, ADVANCE_LOAD_VALUE_COLUMN),
        rows=advance_profile.rows,
        merge=merge,
        save=save,
    )


def render_advance_shipment_editor(
    *,
    months: Sequence[int],
    month_labels: Sequence[str],
    advance_shipment_profile: GlobalAdvanceShipment,
    database_path: str,
) -> None:
    """선행 입고 실적 — 계획보다 앞서 입고한 물량(억Gb).

    계산은 바꾸지 않고 「선행 입고」 토글을 켜면 Density 칸 오른쪽 끝, 값과 같은 높이(값이 길면 겹칠
    수 있음 — 2026-10-07 사용자 결정)에 적는다.

    `months` 는 HOME `Capa LOB 현황` 월 축의 달 그대로다 — Past Data 를 켰으면 과거 구간 달도
    든다(실적이라 지난 달에 넣는 값이다). 조회기간 밖 저장분은 선행 B/O 처럼 보존한다.
    """

    def merge(values: Sequence[object]) -> pd.DataFrame:
        return merge_advance_shipment_edits(advance_shipment_profile.rows, list(months), values)

    def save(values: Sequence[object], source: str) -> None:
        frame = merge(values)
        repository = get_scenario_repository(database_path)
        save_once(
            ADVANCE_SHIPMENT_SAVE_NAME,
            _amounts_input(months, values, source),
            lambda: repository.replace_global_advance_shipment(frame, source=source),
            wrote=_saved,
        )
        clear_global_advance_shipment_cache()
        _recheck_intro_summary()

    _render_monthly_amount_editor(
        _ADVANCE_SHIPMENT_EDITOR,
        months=months,
        month_labels=month_labels,
        profile=advance_shipment_profile,
        stored=advance_shipment_by_month(advance_shipment_profile.rows),
        rows=advance_shipment_profile.rows,
        merge=merge,
        save=save,
    )


def _saved(_outcome: object) -> bool:
    """`save_once` 의 `wrote` — 공용 프로필 교체는 예외 없이 돌아오면 늘 쓴 것이다."""
    return True


def _amounts_input(
    months: Sequence[int], values: Sequence[object], source: str
) -> tuple[tuple[int, ...], tuple[str, ...], str]:
    """월별 억Gb 저장의 입력 지문(`save_once` 출발점) — 보이는 달·적은 값·메모. 결측(`NaN`)은
    자기와도 같지 않아 글자로 견준다."""
    return tuple(months), tuple(str(value) for value in values), source


def _render_monthly_amount_editor(
    editor: _MonthlyAmountEditor,
    *,
    months: Sequence[int],
    month_labels: Sequence[str],
    profile: VersionedProfile,
    stored: Mapping[int, float],
    rows: pd.DataFrame,
    merge: Callable[[Sequence[object]], pd.DataFrame],
    save: Callable[[Sequence[object], str], None],
) -> None:
    """월별 억Gb 한 줄 편집기. 저장은 **표에 보이는 달만** 갈아 끼운다(`merge` 가 병합하고 `save` 가
    그 병합으로 쓴다).

    보이지 않는 달까지 함께 지우면 조회기간을 좁힌 채 저장한 사람이 다른 달의 입력을 모르는 새
    날린다.

    **바꾼 것 없는 저장은 새 버전을 만들지 않는다**(2026-11-01 개선 I5 넓힘 — 판정 기준과 같은 꼴) —
    병합한 행이 이 회차가 그린 최신 저장본(`rows`)과 같으면(`same_monthly_amounts`) 쓰지 않고 알림
    칸에 「바뀐 것이 없습니다」 를 적는다(변경 메모만 적은 저장도 같다). 버전 대조가 없는 저장이라
    견줄 저장본은 제출 회차가 읽은 최신이다. 아직 저장본이 없으면(v0) 첫 저장은 쓴다.
    """
    with st.container(border=True):
        render_profile_heading(
            editor.title,
            profile,
            key=editor.form_key,
            empty=editor.empty,
            style=toolbar_room_css(editor.save_row_key),
        )
        if not months:
            st.caption("조회기간에 계획이 있는 달이 없어 입력할 칸이 없습니다.")
            return
        _render_hidden_months_marker(months, stored)
        table = pd.DataFrame(
            [[editor.row_label, *[stored.get(month, 0.0) for month in months]]],
            columns=[DIMENSION_COLUMN, *month_labels],
        )
        read_only = _settings_read_only()
        with st.container() if read_only else st.form(editor.form_key):
            submitted, note = False, ""
            # 작업 줄(저장·메모)은 표 **위**다 — 표를 고친 뒤 버튼을 찾지 않게 한다. 버튼이
            # 왼쪽이고 오른쪽 끝은 표 도구 막대 자리로 비운다(`save_row_key` — 서식은 제목 줄 캡션에
            # 실었다).
            if not read_only:
                with st.container(
                    horizontal=True,
                    vertical_alignment="bottom",
                    gap="small",
                    key=editor.save_row_key,
                ):
                    submitted = st.form_submit_button(
                        editor.save_label,
                        icon=":material/save:",
                        type="primary",
                        help=SHARED_SAVE_HELP,
                    )
                    ready_note_field(editor.note_key, submitted=submitted)
                    note = st.text_input(
                        "변경 메모",
                        placeholder=editor.placeholder,
                        key=editor.note_key,
                        label_visibility="collapsed",
                    )
            # 저장 결과(성공·오류)는 누른 버튼 바로 아래 한 자리다(`render_flash` 가 돌려준 칸
            # 하나 — 폼 안 빈 칸은 간격을 먹지 않는다, `app_header.EMPTY_FORM_SLOT_SELECTOR`).
            notice = render_flash(editor.flash_key)
            # 표 앞 띄움을 두지 않는다 — 표 도구 막대(표 머리 위 37px)는 저장 줄 오른쪽 끝 빈 자리
            # 위에 선다(AGENTS 9장 「표 도구 막대」 — 저장 줄 → 표 14px, 폼 안 빈 알림 칸은 간격을
            # 먹지 않는다).
            edited = st.data_editor(
                table,
                key=editor.editor_key,
                hide_index=True,
                num_rows="fixed",
                width="stretch",
                # 결측 칸은 `None` 글자가 아니라 빈칸으로 그린다(`month_editor` 와 같은 규칙).
                placeholder="",
                disabled=True if read_only else [DIMENSION_COLUMN],
                column_config={
                    DIMENSION_COLUMN: st.column_config.TextColumn(
                        DIMENSION_COLUMN, width=_MONTHLY_AMOUNT_LABEL_WIDTH_PX
                    ),
                    **{
                        label: st.column_config.NumberColumn(label, step=0.01, format="%.2f")
                        for label in month_labels
                    },
                },
            )
        if not submitted:
            return
        row = edited.iloc[0]
        values = [row[label] for label in month_labels]
        notices = notice_marks()
        try:
            if profile.version > 0 and same_monthly_amounts(
                merge(values), rows, value_column=editor.value_column
            ):
                # 방금 저장한 같은 값의 느린 둘째 누름(새로 그린 표에 닿았다)이면 알림 칸이 그
                # 성공을 이미 다시 그렸다 — 덮지도 겹쳐 쓰지도 않는다(write_guard.held_notice). 이
                # 저장은 버전 대조가 없어 다시 도는 회차가 없으니, 첫 누름이 쓴 메모면 여기서
                # 돌려 칸을 비운다(saved_note).
                if held_notice(editor.flash_key) is None:
                    notice.info(editor.unchanged_message, icon=":material/info:")
                elif note.strip() and note.strip() == profile.source:
                    mark_note_saved(editor.note_key, note)
                    st.rerun()
                return
            save(values, note.strip() or "웹 직접 편집")
        except BOOTSTRAP_ERRORS as exc:
            notice.error(bootstrap_error_message(exc))
        else:
            # 느린 둘째 누름이 이 알림을 다시 낸다(write_guard.held_notice — 위 「바뀐 것이
            # 없습니다」 갈래).
            note_notice(notices, editor.flash_key, editor.saved_message)
            queue_flash(editor.flash_key, editor.saved_message)
            mark_note_saved(editor.note_key, note)
            st.rerun()


def _render_hidden_months_marker(months: Sequence[int], stored: Mapping[int, float]) -> None:
    """조회기간 밖에 저장된 달이 있을 때만 표 위에 서는 칸 머리 표지.

    표지는 낱말과 수뿐이고 그 달 목록과 남는 규칙은 풍선이다 — 표 밑에 늘 서던 안내 문장을
    걷었다(설계 규칙 UI-TXT-01 · AMB-02 — 숨은 데이터 안내는 칸 머리 표지 + 풍선). 표 위 · 폼
    밖이라 저장 결과가 어느 갈래로 끝나도(바뀐 것 없음 · 오류) 누르지 않은 회차와 같은 자리에
    선다."""
    outside = sorted(set(stored) - set(months))
    if not outside:
        return
    st.markdown(
        HIDDEN_MONTHS_MARKER.format(count=len(outside)),
        help=HIDDEN_MONTHS_HELP.format(labels=_month_labels(outside)),
    )


def _month_labels(months: Sequence[int]) -> str:
    """차트 월 칸과 같은 `YY.MM` 표기. 안내 문구가 표와 같은 낱말을 써야 찾을 수 있다."""
    return ", ".join(month_label(month) for month in months)


def _render_summary_note_editor(
    *,
    summary_profile: GlobalSummaryNote,
    database_path: str,
) -> None:
    """HOME 맨 위에 띄우는 Capa 요약 문구.

    계산에 들어가지 않는 **화면 문구**다. 그래서 공용 프로필 중 유일하게 캐시를 비운 뒤
    `st.rerun` 을 부르지 않아도 되지만, 부르지 않으면 저장한 사람만 옛 문구를 본다.

    **빈 문구도 저장한다.** Capa 요약을 내리는 것도 결정이고, 지우고 저장하면 화면에서
    사라지는 것이 지우기의 뜻이다. 저장은 **버전 대조**다(판정 기준과 같다) — 편집을 시작한
    회차의 version 을 세션(`SUMMARY_BASE_VERSION_KEY`)에 두고 저장 회차에 넘긴다(`write_guard`
    본 값). 같은 글의 겹친·빠른 둘째 누름은 `save_once` 가 쓰지 않는다.

    **바꾼 것 없는 저장은 새 버전을 만들지 않는다**(2026-11-01 개선 I5 넓힘 — 판정 기준과 같은 꼴) —
    최신 저장본을 보고 누른 글이 그 저장본 글 그대로면 쓰지 않고 「바뀐 것이 없습니다」 를 알린다.
    아직 저장본이 없으면(v0) 빈 글의 첫 저장도 쓴다.
    """
    submitted_base = seen(SUMMARY_BASE_VERSION_KEY)
    with st.container(border=True):
        # 버전 줄에 옛 「공지 중 · 내림」 꼬리를 달지 않는다 — 바로 아래 글 칸이 지금 값을 그대로
        # 보인다(2026-11-09 사용자 검수 g18 「중복되는 문구(공지)」, 설계 규칙 UI-TXT-07).
        render_profile_heading(
            "#### :material/summarize: Capa 요약",
            summary_profile,
            key="home_summary",
            empty="아직 Capa 요약을 올린 적이 없습니다",
        )
        read_only = _settings_read_only()
        with st.container() if read_only else st.form("home_summary_note_form"):
            submitted = not read_only and st.form_submit_button(
                "Capa 요약 저장",
                icon=":material/save:",
                type="primary",
                help=SHARED_SAVE_HELP,
            )
            # 저장 결과(성공·오류)는 누른 버튼 바로 아래 한 자리다. 거부 글도 그 알림 칸 안에 쓴다 —
            # 칸을 한 겹 더 싸면 알림이 없는 회차에 바깥 칸이 비지 않아 폼 줄 사이를 한 번 더
            # 먹는다(`app_header.EMPTY_FORM_SLOT_SELECTOR` — 2026-11-09 사용자 검수 g18).
            notice = render_flash(SUMMARY_FLASH_KEY)
            with notice:
                refused = take_refusal(SUMMARY_SAVE_NAME)
                if refused is not None:
                    st.error(refused)
            # **`key` 를 두지 않는다.** 키가 붙은 위젯은 한 번 그려진 뒤 `value` 를 무시하고
            # 세션 값을 쓴다. Preference 는 팝업이 열린 동안 회차마다 위젯을 그리므로 처음 연
            # 회차의 Capa 요약(대개 빈 문구)이 세션에 박히고, 그 뒤 다른 사람이 올린 글을 이 화면은
            # 영영 못 본 채 저장 버튼 한 번으로 덮어쓴다. 값은 폼 반환값으로 받으면 된다.
            # 칸 이름 「Capa 요약」 은 숨긴다 — 상자 제목과 같은 말이다(2026-11-09 사용자 검수 g18).
            # 읽기 도구에는 남는다.
            note = st.text_area(
                "Capa 요약",
                value=summary_profile.note,
                height=180,
                placeholder="예: 9월 물량 확정 전 잠정 계획입니다. B/N 은 SAM 기준.",
                label_visibility="collapsed",
                disabled=read_only,
            )
        if not submitted:
            # 이 회차가 그린 저장본이 사용자가 본 화면이다 — 제출·충돌 회차에는 적지 않는다
            # (write_guard).
            remember_seen(SUMMARY_BASE_VERSION_KEY, summary_profile.version)
            return
        text = str(note)
        message = "Capa 요약을 저장했습니다." if text.strip() else "Capa 요약을 내렸습니다."
        # 표지 dict 는 저장 전에 받아 둔다 — 저장 뒤 세션 칸 접근은 둘째 누름의 회차에 끊길 수 있다.
        save_marks = own_save_marks()
        conflict_marks = profile_conflict_marks()
        held = held_profile_conflict(conflict_marks, SUMMARY_SAVE_NAME)
        if held is not None:
            # 남의 저장에 거부된 누름의 둘째 누름이다 — 옛 화면의 입력이라 저장하지 않고 그 거부를
            # 다시 알린다. 이 회차가 그린 최신 저장본을 본 값으로 적는다(판정 기준과 같다).
            remember_seen(SUMMARY_BASE_VERSION_KEY, summary_profile.version)
            if refused != held:
                notice.error(held)
            return
        if not isinstance(submitted_base, int):
            # 편집을 시작한 version 을 모른다 — 지금 version 으로 대체하지 않는다(write_guard).
            queue_refusal(SUMMARY_SAVE_NAME, SEEN_MISSING_MESSAGE)
            st.rerun(scope="app")
        expected_version = submitted_base
        if _unchanged_profile_save(
            summary_profile.version, expected_version, text == summary_profile.note
        ):
            # 방금 저장한 같은 글의 느린 둘째 누름(새로 그린 칸에 닿았다)이면 알림 칸이 그 성공을
            # 이미 다시 그렸다 — 덮지도 겹쳐 쓰지도 않는다(write_guard.held_notice).
            if held_notice(SUMMARY_FLASH_KEY) is None:
                notice.info(SUMMARY_UNCHANGED_MESSAGE, icon=":material/info:")
            return
        notices = notice_marks()
        try:
            repository = get_scenario_repository(database_path)
            # 같은 글의 겹친·빠른 둘째 누름은 쓰지 않고 첫 저장으로 알린다(`write_guard.save_once`).
            saved = save_once(
                SUMMARY_NOTE_SAVE_NAME,
                text,
                lambda: repository.replace_global_summary_note(
                    text, source="웹 직접 편집", expected_version=expected_version
                ),
                wrote=_saved,
            )
            remember_own_save(SUMMARY_SAVE_NAME, expected_version, saved.version, save_marks)
        except ProfileVersionConflict as exc:
            # 남이 저장한 것이 아직 이 화면에 없을 수 있다. 다음 회차가 최신 저장본을 그리게 캐시를
            # 비운다. 이 회차는 본 version 을 올리지 않는다 — 다음 회차(제출 아님)가 적는다.
            clear_global_summary_note_cache()
            _refuse_profile_write(
                exc,
                SUMMARY_SAVE_NAME,
                save_marks=save_marks,
                conflict_marks=conflict_marks,
                flash_key=SUMMARY_FLASH_KEY,
                saved_message=message,
            )
        except BOOTSTRAP_ERRORS as exc:
            notice.error(bootstrap_error_message(exc))
            return
        # 느린 둘째 누름이 이 알림을 다시 낸다(write_guard.held_notice — 위 「바뀐 것이 없습니다」
        # 갈래).
        note_notice(notices, SUMMARY_FLASH_KEY, message)
        clear_global_summary_note_cache()
        queue_flash(SUMMARY_FLASH_KEY, message)
        st.rerun(scope="app")


def _render_top5_band_editor(
    *,
    top5_band_profile: GlobalTop5Band,
    database_path: str,
) -> None:
    """B/N Top5 막대가 표현하는 확보율 구간. 저장은 버전 대조다(Capa 요약과 같다).

    **바꾼 것 없는 저장은 새 버전을 만들지 않는다**(2026-11-01 개선 I5 넓힘) — 최신 저장본을 보고
    누른 하한·상한이 그 저장본 그대로면(퍼센트 칸을 오간 끝자리는 접는다) 쓰지 않고 「바뀐 것이
    없습니다」 를 알린다. 아직 저장본이 없으면(v0 — 보이는 값은 기본 구간) 첫 저장이 그 구간을
    고정하므로 쓴다.
    """
    submitted_base = seen(TOP5_BASE_VERSION_KEY)
    with st.container(border=True):
        render_profile_heading(
            "#### :material/straighten: B/N Top5 확보율 구간",
            top5_band_profile,
            key="home_top5",
            empty=(
                f"기본값 {top5_band_profile.min_rate:.0%}~"
                f"{with_object_particle(f'{top5_band_profile.max_rate:.0%}')} 씁니다"
            ),
        )
        read_only = _settings_read_only()
        with st.container() if read_only else st.form("home_top5_band_form"):
            # 작업 줄(저장 · 하한 · 상한)은 한 줄이다 — 주요공정 프리셋 줄(저장 · 이름)과 같은 꼴로
            # 단추가 왼쪽이다(2026-11-09 사용자 검수 g18 「여백 … 최적화」 — 전에는 단추만 한 줄을
            # 썼다). **두 칸 key 끝에 저장본 version 을 붙인다.** 고정 key 는 한 번 그려진 뒤
            # `value` 를 무시하고 세션 값을 쓴다 — Preference 는 팝업이 열린 동안 회차마다
            # 그려지므로 처음 연 회차의 구간이 세션에 박히고, 다른 사람이 바꾼 구간을 못 본 채 저장
            # 한 번으로 되돌린다(위의 `공용 버전 v…` 캡션만 새 번호로 바뀌어 화면이 스스로 모순이
            # 된다). key 가 없으면 위젯 id 가 `value` 를 따라 **값이 바뀐 칸만** 새로 서서, 남의
            # 저장에 거부된 뒤 남이 바꾼 칸은 저장본·안 바꾼 칸은 이 화면이 친 값으로 섞였다
            # (2026-10-27 표적 E2E — 다시 누르면 아무도 정하지 않은 구간이 저장됐다). version 이
            # 바뀌면 두 칸이 함께 저장본으로 다시 서고, 같은 version 안에서는 친 값이 남는다. 이
            # 칸은 세션에 적지 않으므로 `value=` 를 함께 줘도 경고가 없다.
            with st.container(horizontal=True, vertical_alignment="bottom", gap="small"):
                submitted = not read_only and st.form_submit_button(
                    "확보율 구간 저장",
                    icon=":material/save:",
                    type="primary",
                    help=SHARED_SAVE_HELP,
                )
                minimum = st.number_input(
                    "하한(%)",
                    value=top5_band_profile.min_rate * 100,
                    step=10.0,
                    format="%.0f",
                    key=f"{TOP5_MIN_KEY_PREFIX}{top5_band_profile.version}",
                    disabled=read_only,
                )
                maximum = st.number_input(
                    "상한(%)",
                    value=top5_band_profile.max_rate * 100,
                    step=10.0,
                    format="%.0f",
                    key=f"{TOP5_MAX_KEY_PREFIX}{top5_band_profile.version}",
                    disabled=read_only,
                )
            # 저장 결과(성공·오류)는 누른 버튼 바로 아래 한 자리다. 거부 글도 그 알림 칸 안에 쓴다 —
            # 칸을 한 겹 더 싸면 알림이 없는 회차에 바깥 칸이 비지 않아 폼 줄 사이를 한 번 더
            # 먹는다(`app_header.EMPTY_FORM_SLOT_SELECTOR` — 2026-11-09 사용자 검수 g18).
            notice = render_flash(TOP5_FLASH_KEY)
            with notice:
                refused = take_refusal(TOP5_SAVE_NAME)
                if refused is not None:
                    st.error(refused)
        if not submitted:
            remember_seen(TOP5_BASE_VERSION_KEY, top5_band_profile.version)
            return
        # 표지 dict 는 저장 전에 받아 둔다 — 저장 뒤 세션 칸 접근은 둘째 누름의 회차에 끊길 수 있다.
        save_marks = own_save_marks()
        conflict_marks = profile_conflict_marks()
        held = held_profile_conflict(conflict_marks, TOP5_SAVE_NAME)
        if held is not None:
            # 남의 저장에 거부된 누름의 둘째 누름이다(Capa 요약과 같다).
            remember_seen(TOP5_BASE_VERSION_KEY, top5_band_profile.version)
            if refused != held:
                notice.error(held)
            return
        if not isinstance(submitted_base, int):
            queue_refusal(TOP5_SAVE_NAME, SEEN_MISSING_MESSAGE)
            st.rerun(scope="app")
        expected_version = submitted_base
        band = (float(minimum) / 100, float(maximum) / 100)
        if _unchanged_profile_save(
            top5_band_profile.version,
            expected_version,
            _same_ratio(band[0], top5_band_profile.min_rate)
            and _same_ratio(band[1], top5_band_profile.max_rate),
        ):
            # 방금 저장한 같은 구간의 느린 둘째 누름이면 알림 칸이 그 성공을 이미 다시 그렸다
            # (write_guard.held_notice — Capa 요약과 같다).
            if held_notice(TOP5_FLASH_KEY) is None:
                notice.info(TOP5_UNCHANGED_MESSAGE, icon=":material/info:")
            return
        notices = notice_marks()
        try:
            repository = get_scenario_repository(database_path)
            # 같은 구간의 겹친·빠른 둘째 누름은 쓰지 않고 첫 저장으로 알린다(`save_once`).
            saved = save_once(
                TOP5_BAND_SAVE_NAME,
                band,
                lambda: repository.replace_global_top5_band(
                    *band, source="웹 직접 편집", expected_version=expected_version
                ),
                wrote=_saved,
            )
            remember_own_save(TOP5_SAVE_NAME, expected_version, saved.version, save_marks)
        except ProfileVersionConflict as exc:
            clear_global_top5_band_cache()
            _refuse_profile_write(
                exc,
                TOP5_SAVE_NAME,
                save_marks=save_marks,
                conflict_marks=conflict_marks,
                flash_key=TOP5_FLASH_KEY,
                saved_message=TOP5_SAVED_MESSAGE,
            )
        except BOOTSTRAP_ERRORS as exc:
            notice.error(bootstrap_error_message(exc))
            return
        note_notice(notices, TOP5_FLASH_KEY, TOP5_SAVED_MESSAGE)
        clear_global_top5_band_cache()
        queue_flash(TOP5_FLASH_KEY, TOP5_SAVED_MESSAGE)
        st.rerun(scope="app")


def _unchanged_profile_save(version: int, expected_version: int, same: bool) -> bool:
    """버전 대조 공용 저장이 바꾼 것 없는 저장인가(2026-11-01 개선 I5 넓힘 — 판정 기준과 같은 규칙).

    `same` 은 저장할 값이 이 회차가 그린 저장본과 같은가다. 편집을 시작한 version 이 그 저장본이어야
    한다 — 옛 화면의 저장은 견주지 않고 저장소의 버전 대조에 맡긴다(남의 저장 뒤라면 거부). 저장본이
    없으면(v0) 첫 저장이 보이는 값을 고정하므로 늘 쓴다.
    """
    return version > 0 and expected_version == version and same


def _same_ratio(left: float, right: float) -> bool:
    """퍼센트 칸을 오간 비율 둘이 같은가 — 끝자리(상대 1e-9 아래)를 접는다(판정 기준과 같은 셈)."""
    return isclose(left, right, rel_tol=1e-9, abs_tol=1e-12)


def _refuse_profile_write(
    exc: ProfileVersionConflict,
    name: str,
    *,
    save_marks: Mapping[str, tuple[SeenToken, SeenToken]],
    conflict_marks: dict[str, tuple[str, float]],
    flash_key: str,
    saved_message: str,
) -> NoReturn:
    """Capa 요약·Top5 구간 저장이 버전 대조에 거부된 뒤(판정 기준과 같은 꼴) — 늘 다시 돈다.

    이 세션의 빠른 두 번 누름(제 저장)이면 거부 대신 저장을 다시 알린다. 남의 저장 때문이면 그
    알림을 충돌 표지(`held_profile_conflict` 몫)와 다음 회차 거부 칸에 담는다 — 이 회차는 본 version
    을 올리지 않는다(write_guard). 표지 dict 는 쓰기 전에 받아 둔 것이라 세션 칸을 읽지 않는다.
    """
    if is_own_save(name, exc.expected, exc.stored, save_marks):
        queue_flash(flash_key, saved_message)
    else:
        message = bootstrap_error_message(exc)
        note_profile_conflict(conflict_marks, name, message)
        queue_refusal(name, message)
    st.rerun(scope="app")


def _note_profile_rejection(
    exc: BaseException,
    name: str,
    message: str,
    *,
    save_marks: Mapping[str, tuple[SeenToken, SeenToken]],
    conflict_marks: dict[str, tuple[str, float]],
) -> bool:
    """버전 대조 저장(`name`)이 거부된 뒤의 표지. 이 세션의 빠른 두 번 누름(제 저장)이면 True.

    남의 저장 때문에 거부됐으면 그 알림(`message`)을 충돌 표지에 곧바로 적는다 — 거부한 회차가
    편집 시작 version 을 최신으로 올리므로, 사용자가 새 화면을 보기 전에 닿은 둘째 누름이 옛 화면의
    입력으로 대조를 지나 「저장했습니다」 를 띄우지 않게(`write_guard.held_profile_conflict`). 표지
    dict 는 쓰기 전에 받아 둔 것이라 세션 칸을 읽지 않는다.
    """
    if isinstance(exc, ProfileVersionConflict):
        if is_own_save(name, exc.expected, exc.stored, save_marks):
            return True
        note_profile_conflict(conflict_marks, name, message)
    return False


def _apply_pending_selection(key: str) -> None:
    """저장 뒤에 고를 값을 위젯을 만들기 **전**에 넣는다(만든 뒤에는 세션에 쓸 수 없다)."""
    pending = st.session_state.pop(f"{key}__pending", None)
    if isinstance(pending, str):
        st.session_state[key] = pending


def _queue_selection(key: str, value: str) -> None:
    st.session_state[f"{key}__pending"] = value


def render_key_process_field(
    profile: GlobalKeyProcess,
    *,
    process_options: Sequence[str],
    database_path: str,
) -> DialogBody | None:
    """사이드바 조건 패널의 `주요공정 히트맵` 줄 — 볼 프리셋을 고르는 팝업 칸(2026-10-10).

    B/N 판정 대상(공정 필터)과 **따로** 서는 줄이다. 공정 필터는 판정에 넣을 공정이고, 이것은
    히트맵이 **보여 줄** 행이다. 고른 값은 이 세션의 보는 조건이라 공용 프로필에 쓰지 않는다 —
    프리셋 자체만 공용이다. 아직 고르지 않았거나 고른 프리셋이 지워졌으면 첫 프리셋(기본)이다.
    프리셋이 없으면 칸을 잠그고 어디서 만드는지는 까닭 풍선이 말한다. 부르는 쪽이 페이지 칸 안으로
    들어간 뒤에 부른다.

    돌려주는 것은 팝업을 여는 함수다(프리셋이 없으면 None) — HOME 팝업 호스트가 열림 값
    `key_process` 로 부른다(`home_settings.render_home_dialog_host` 의 `dialogs`). 칸을 누르면
    호스트만 다시 돌아 HOME 을 다시 계산하지 않고 열린다(2026-11-08 사용자 답 U5 — 설계 규칙
    UI-PRF-01). 그 함수는 이 회차의 프리셋 목록을 싣지 않는다 — 호스트만 도는 여는 회차의 인자는
    직전 앱 전체 회차의 것이라, 그 사이 남이 이름을 바꾸거나 지운 프리셋이 팝업에 남는다. 팝업
    본문이 공용 프리셋을 다시 읽는다(`show_key_process_dialog` — `dialog_host` 「쓰는 쪽이 지키는
    것」 1).
    """
    names = list(profile.preset_names)
    if not names:
        condition_field(
            KEY_PROCESS_FIELD_LABEL,
            "프리셋 없음",
            slug="key_process",
            key=KEY_PROCESS_FIELD_KEY,
            icon=KEY_PROCESS_ICON,
            help=KEY_PROCESS_LOCKED_HELP,
            disabled=True,
        )
        return None
    applied = resolve_preset_name(names, st.session_state.get(KEY_PROCESS_PRESET_KEY))
    shown_count = sum(
        1 for process in profile.processes_of(applied) if process in set(process_options)
    )
    condition_field(
        KEY_PROCESS_FIELD_LABEL,
        # 값 칸은 버튼 라벨이라 마크다운으로 그려진다 — 사람이 지은 프리셋 이름은 글자 그대로
        # 싣는다(「P~1~2 *k*」 가 지움선·기울임이 됐다, 2026-10-26 E2E).
        f"{literal_markdown(applied)} · {shown_count}공정",
        slug="key_process",
        key=KEY_PROCESS_FIELD_KEY,
        icon=KEY_PROCESS_ICON,
        on_click=_open_key_process_dialog,
        args=(applied,),
    )
    return partial(show_key_process_dialog, database_path, tuple(process_options))


def render_stopped_key_process_field(value: str) -> None:
    """계산이 멈춘 회차의 `주요공정 히트맵` 줄 — 프리셋의 공정 수는 계산 뒤에야 나온다. 잠긴 채 정상
    회차와 같은 자리에 선다(공정 필터 줄과 같다). 부르는 쪽이 페이지 칸 안으로 들어간 뒤에
    부른다. `value` 는 공정 필터 줄과 같은 값 칸 글이다(`page_bootstrap.stopped_field_value` —
    「계산 멈춤」 · 공식버전이 없으면 「공식버전 없음」)."""
    condition_field(
        KEY_PROCESS_FIELD_LABEL,
        value,
        slug="key_process",
        key=KEY_PROCESS_FIELD_KEY,
        icon=KEY_PROCESS_ICON,
        disabled=True,
    )


def key_process_preview(
    processes: Sequence[str], process_labels: ProcessLabels, process_options: Sequence[str]
) -> str:
    """프리셋 하나의 공정 미리보기 — 「2공정 · A · B」, 이 화면에 없는 공정은 따로 적는다.

    공용 프리셋이라 다른 시나리오에는 있는 공정이다. 세어 넣으면 격자와 수가 맞지 않는다.
    글은 팝업 라디오의 캡션(마크다운)으로만 가서 공정 표시명을 막아 적는다(AGENTS 9장).
    """
    known = set(process_options)
    shown = [
        literal_markdown(process_labels.label(process)) for process in processes if process in known
    ]
    absent = [
        literal_markdown(process_labels.label(process))
        for process in processes
        if process not in known
    ]
    text = f"{len(shown)}공정 · " + " · ".join(shown) if shown else "그릴 공정 없음"
    if absent:
        text += " · 이 화면에 없음: " + ", ".join(absent)
    return text


def _open_key_process_dialog(applied: str | None) -> None:
    """칸의 콜백. 라디오 초안을 지금 보는 프리셋으로 적고 HOME 팝업 호스트로 연다(다른 팝업 칸부터
    비운다 — `DialogHost.open`). 호스트만 다시 돌 수 있으면 HOME 은 다시 계산하지 않는다."""
    st.session_state[KEY_PROCESS_PICK_KEY] = applied
    HOME_DIALOG_HOST.open(HOME_KEY_PROCESS_DIALOG, KEY_PROCESS_FIELD_KEY)


@st.dialog(
    KEY_PROCESS_FIELD_LABEL,
    width="small",
    icon=KEY_PROCESS_ICON,
    on_dismiss=HOME_DIALOG_HOST.close,
)
@in_fragment
@keeps_app_run_open
def show_key_process_dialog(database_path: str, process_options: Sequence[str]) -> None:
    """HOME 팝업 호스트가 열림 값 `key_process` 로 연다. 닫기(X · 바깥 · Esc)는 호스트만 돈다 — 닫는
    회차에 HOME 이 할 일이 없다. 본문은 아래 함수다.

    공용 프리셋과 공정 표시명은 **여기서 다시 읽는다** — 여는 회차는 호스트만 돌아 HOME 이 읽은
    프로필이 그 사이 남의 저장으로 낡았을 수 있다(옛 이름을 고르면 다음 앱 전체 회차가 그 이름을
    찾지 못해 기본 프리셋으로 말없이 바뀐다). `process_options` 는 이 세션의 계산 결과라 직전 앱
    전체 회차의 것을 그대로 쓴다. 그 사이 프리셋이 모두 지워졌으면 고를 것이 없으니 팝업을 닫고 앱
    전체를 다시 돌린다 — 칸이 「프리셋 없음」 으로 잠긴다.
    """
    try:
        profile = load_global_key_process(database_path)
    except BOOTSTRAP_ERRORS as exc:
        render_data_error(
            bootstrap_error_message(exc), code="HM-01", text="주요공정 프리셋을 읽지 못했습니다"
        )
        return
    names = list(profile.preset_names)
    if not names:
        HOME_DIALOG_HOST.finish()
    process_labels = get_process_labels()
    render_key_process_dialog_body(
        names,
        [
            key_process_preview(profile.processes_of(name), process_labels, process_options)
            for name in names
        ],
    )


def render_key_process_dialog_body(names: Sequence[str], previews: Sequence[str]) -> None:
    """프리셋 라디오와 프리셋마다의 공정 미리보기. **고르면 곧바로 적용하고 닫힌다.**

    라디오 조작은 팝업(프래그먼트)만 다시 돌린다. 그래서 돌려받은 값을 지금 보는 프리셋과 견주어
    다르면 세션에 적고 열림 칸을 지운 뒤 앱 전체를 다시 돌린다(`HOME_DIALOG_HOST.finish`) — 그
    회차에는 열림 칸이 비어 팝업이 다시 불리지 않는다(닫힘). 견주는 값은 **세션의 지금 값**이다 —
    적은 뒤 다시 도는 회차에 같아져 되풀이되지 않는다.

    머리 설명 글은 두지 않는다(2026-11-04 검수 의견 home-21). 고르면 곧바로 닫히며 바뀌는 것은
    누름이 말하고, 프리셋을 고치는 자리는 Guide 가 말한다.
    """
    choice = st.radio(
        "프리셋",
        options=list(names),
        # 선택지 글자는 마크다운으로 그려진다 — 프리셋 이름은 글자 그대로(이름의 순수 함수라
        # 회차마다 같은 글자다 — AGENTS 9장 선택 상자 라벨 규칙에 걸리지 않는다).
        format_func=literal_markdown,
        captions=list(previews),
        key=KEY_PROCESS_PICK_KEY,
        label_visibility="collapsed",
    )
    applied = resolve_preset_name(list(names), st.session_state.get(KEY_PROCESS_PRESET_KEY))
    if choice is not None and choice != applied:
        st.session_state[KEY_PROCESS_PRESET_KEY] = choice
        HOME_DIALOG_HOST.finish()


@st.fragment
@in_fragment
@keeps_app_run_open
def _render_key_process_editor(
    *,
    process_options: Sequence[str],
    process_labels: ProcessLabels,
    database_path: str,
) -> None:
    """HOME `주요공정 확보율` 격자의 **프리셋**을 만들고 고치는 시트(2026-09-29 사용자 요청).

    「A 그룹은 A·B·C·D, B 그룹은 D·E·F·G」처럼 이름 붙인 공정 묶음을 공용 프로필에 여럿 둔다.
    보는 사람은 HOME 사이드바 `주요공정 히트맵` 카드에서 그중 하나를 고른다. **맨 앞 프리셋이
    기본**이다 — 새로 연 화면이 그것을 본다(`기본으로` 가 맨 앞으로 옮긴다).

    저장은 언제나 **묶음 전체**의 교체다(version+1). 이름을 바꾸면 사이드바에서 그 프리셋을
    보고 있던 선택도 새 이름으로 옮긴다 — 그 선택은 위젯이 아닌 세션 값이라 곧바로 적는다.

    **공정·이름 위젯의 key 끝에 고칠 프리셋 저장본(이름·공정)의 지문을 붙인다**
    (`_key_process_widget_key`). 고정 key 는 팝업이 열린 동안 회차마다 그려지므로 처음 연 회차의
    값이 세션에 박혀 다른 사람이 저장한 프리셋을 영영 못 본다. key 가 없으면 위젯 id 가 값을 따라
    **값이 바뀐 칸만** 새로 서서, 남의 저장에 거부된 뒤 이름·공정이 섞였다(Top5 구간과 같은 꼴 —
    2026-11-01 결정 N7-preset). 지문이 바뀌면 두 칸이 함께 저장본으로 다시 서고, 같은 지문 안에서는
    친 값이 남는다 — 다른 프리셋만 바뀐 저장은 이 프리셋의 지문을 바꾸지 않아 입력이 그대로
    저장된다. 묶음 version 은 넣지 않는다(다른 프리셋을 남이 고친 회차에 이 화면의 입력이 버려진 채
    저장된다).

    **프래그먼트다.** 「고칠 프리셋」 선택·삭제 확인·이름·공정 입력과 폼 제출은 이 카드만 다시
    돌린다 — 앱 전체(HOME 계산·Figure 직렬화)를 돌릴 까닭이 없는 조작이다. 저장·기본으로·삭제는
    지금처럼 `st.rerun(scope="app")` 으로 앱 전체를 다시 돌려 사이드바 `주요공정 히트맵` 줄과
    히트맵 묶음 키가 새 프로필을 본다. 카드가 도는 동안은 실행 표지를 「끝나지 않음」으로 내려
    둔다(`keeps_app_run_open`) — 저장 도중 사이드바 값 칸·상자를 눌러 이 실행이 끊겨도 그 클릭은
    앱 전체를 다시 돌린다.

    **프로필은 인자로 받지 않고 여기서 회차마다 다시 읽는다.** 프래그먼트 회차는 직전 앱 전체
    회차의 인자를 그대로 쓰는데, 저장·기본으로·삭제는 늘 묶음 **전체의 교체**라 인자로 받은
    묶음으로 만들면 그 사이 다른 세션이 저장한 프리셋을 낡은 묶음으로 덮는다(lost update —
    `tests/test_home_key_process_fragment.py`). 공용 캐시라 적중이면 값싸고, 누가 저장하면
    `clear_global_key_process_cache` 가 프로세스 전역으로 비운다. 공정 목록·표시명은 앱 전체
    회차에서만 바뀌므로 인자 그대로 쓴다.

    다시 읽어도 **고칠 프리셋**은 따로 대조한다. 칸 key 가 저장본 지문을 따라 남이 먼저 고친
    프리셋(공정·이름)은 제출 회차에 두 칸이 새 값으로 서서 이 화면의 입력이 버려지고, 이름이
    바뀌었으면 「고칠 프리셋」 이 다른 프리셋으로 넘어간다. 그대로 쓰면 남의 값이나 다른 프리셋을
    「저장했습니다」 로 다시 썼다(2026-10-26 E2E). 그래서 직전 회차(사용자가 보고 고친 화면)가 그린
    고칠 프리셋을 세션(`KEY_PROCESS_SEEN_KEY`)에 두고, 그것이 바뀌었으면 저장·기본으로·삭제를
    거부한다(`_stale_key_process_target`). 쓰기는 이 회차가 읽은 version 을 넘겨 읽기와 쓰기 사이의
    남의 저장도 막는다.

    **바꾼 것 없는 저장은 새 버전을 만들지 않는다**(2026-11-01 개선 I5 넓힘) — 고칠 프리셋의 이름·
    공정(차례까지 — 고른 차례가 행 순서다)이 이 회차가 다시 읽은 저장본 그대로면 쓰지 않고 「바뀐
    것이 없습니다」 를 알린다. 새 프리셋은 늘 새로 넣는 것이라 견주지 않는다.
    """
    seen_target = seen(KEY_PROCESS_SEEN_KEY)
    try:
        profile = load_global_key_process(database_path)
    except BOOTSTRAP_ERRORS as exc:
        render_data_error(
            bootstrap_error_message(exc), code="HM-01", text="주요공정 프리셋을 읽지 못했습니다"
        )
        return
    with st.container(border=True):
        render_profile_heading(
            "#### :material/dataset: 주요공정 히트맵 프리셋",
            profile,
            key="home_key_process",
            empty="아직 만든 프리셋이 없습니다",
            detail=f"{len(profile.presets)}개 프리셋",
        )
        names = list(profile.preset_names)
        read_only = _settings_read_only()
        if read_only:
            _render_key_process_values(profile, process_labels)
            return
        targets = [*names, NEW_KEY_PROCESS_PRESET]
        _apply_pending_selection(KEY_PROCESS_EDIT_TARGET_KEY)
        if st.session_state.get(KEY_PROCESS_EDIT_TARGET_KEY) not in targets:
            st.session_state[KEY_PROCESS_EDIT_TARGET_KEY] = targets[0]
        # 선택지 라벨에 「· 기본」을 붙이지 않는다. 기본(맨 앞)은 `기본으로`·삭제로 바뀌는데, 라벨이
        # 따라 바뀌면 브라우저가 옛 라벨을 되보내 바뀐 값으로 읽힌다(AGENTS 9장 — 선택 상자 라벨에
        # 회차마다 바뀌는 상태를 넣지 않는다). 무엇이 기본인지는 아래 값 줄이 말한다.
        target = st.selectbox(
            "고칠 프리셋",
            options=targets,
            key=KEY_PROCESS_EDIT_TARGET_KEY,
            # 보는 프리셋은 다른 화면(탭)에 갔다 와도 남는다. 위에서 세션에 먼저 적으므로 `index=`
            # 를 주지 않는다.
            persist_state="session",
        )
        if names:
            # 「**라벨** · 값」 줄이고 「기본」 의 뜻은 풍선이다(설계 규칙 UI-TXT-01 · UI-TXT-04).
            st.caption(f"**{DEFAULT_PRESET_LABEL}** · {quoted(names[0])}", help=DEFAULT_PRESET_HELP)
        is_new = target == NEW_KEY_PROCESS_PRESET
        current = () if is_new else profile.processes_of(target)
        stale = _stale_key_process_target(seen_target, profile, target, current)
        stale_default = _stale_key_process_default(seen_target, profile)
        # 결과가 무엇이든 다음 쓰기는 이 회차가 그린 저장본에서 출발한다. 본 기본 프리셋(맨 앞
        # 이름)도 함께 적는다 — 「기본으로」 가 대조한다(2026-11-08 사용자 답 U2).
        remember_seen(
            KEY_PROCESS_SEEN_KEY,
            (profile.version, target, tuple(current), names[0] if names else ""),
        )
        known_options = set(process_options)
        # 이 시나리오·조회기간에 없는 공정도 **선택지에 남긴다**(표시만 「이 화면에 없음」). 빼 두면
        # 저장이 그 공정을 공용 프리셋에서 조용히 지웠고, 공정이 모두 없는 프리셋은 이름조차 못
        # 바꿨다(2026-09-29 리뷰에서 재현). 빼려면 목록에서 직접 지운다.
        absent = [process for process in current if process not in known_options]
        # 값은 원본이고 글자만 표시명이다. 보이는 글자가 겹치면 「표시명 (원본)」 으로 가른다
        # (`unique_format_func`) — 같은 글자면 multiselect 가 첫 선택지로 돌아와 고른 것과 다른
        # 공정이 공용 프리셋에 저장됐다. key 가 붙은 multiselect 는 위젯 id 에 보이는 글자가 들지
        # 않으므로 그 글자를 key 지문에 넣는다 — 글자가 바뀌면 새 위젯으로 서서 프리셋
        # 값(`default`)을 다시 읽는다(key 가 없던 때와 같다). 매 회차 세션에 다시 적을 칸이 없고
        # 적을 까닭도 없다.
        choices = [*process_options, *absent]
        base_format = process_labels.unique_format_func(choices)

        def choice_label(process: str) -> str:
            if process in known_options:
                return base_format(process)
            return f"{base_format(process)} · 이 화면에 없음"

        stored_target = (target, tuple(current))
        with st.form("home_key_process_form"):
            # 작업 줄(저장·이름)은 위다. 버튼이 왼쪽이다.
            with st.container(horizontal=True, vertical_alignment="bottom", gap="small"):
                submitted = st.form_submit_button(
                    "프리셋 저장",
                    icon=":material/save:",
                    type="primary",
                    help=SHARED_SAVE_HELP,
                )
                name = st.text_input(
                    "프리셋 이름",
                    value="" if is_new else target,
                    max_chars=PRESET_NAME_LIMIT,
                    placeholder="예: A 그룹",
                    key=_key_process_widget_key(KEY_PROCESS_NAME_KEY_PREFIX, stored_target),
                )
            # 저장 결과(성공·오류)는 누른 버튼 바로 아래 한 자리다. 거부 글도 그 알림 칸 안에 쓴다 —
            # 칸을 한 겹 더 싸면 알림이 없는 회차에 바깥 칸이 비지 않아 폼 줄 사이를 한 번 더
            # 먹는다(`app_header.EMPTY_FORM_SLOT_SELECTOR` — 2026-11-09 사용자 검수 g18).
            # 이 회차가 꺼내 그리는 담아 둔 알림 — 거부의 둘째 누름이 같은 글을 두 번 세우지 않게
            # 견준다.
            shown = pending_flash(KEY_PROCESS_FLASH_KEY)
            notice = _render_key_process_flash()
            # 이 화면에 없는 공정은 칩의 「· 이 화면에 없음」 이 표지이고, 그것이 남는 까닭은
            # 칸 머리 풍선이다 — 칸 밑에 늘 서던 안내 문장을 걷었다(설계 규칙 UI-TXT-01 ·
            # AMB-02). 풍선은 그런 공정이 있을 때만 단다(key 가 있는 multiselect 는 `help` 가
            # 위젯 id 에 들지 않는다).
            selected = st.multiselect(
                "공정",
                options=choices,
                default=list(current),
                format_func=choice_label,
                help=ABSENT_KEY_PROCESS_HELP if absent else None,
                max_selections=KEY_PROCESS_LIMIT,
                # 몇 개까지 되는지는 고르기 전에 알아야 해 자리 글자에 둔다. 고른 차례가 행 순서다.
                placeholder=f"공정을 고르세요 (최대 {KEY_PROCESS_LIMIT}개 · 고른 차례가 행 순서)",
                key=_key_process_widget_key(
                    KEY_PROCESS_PROCESSES_KEY_PREFIX,
                    stored_target,
                    tuple(choice_label(process) for process in choices),
                ),
            )
        if not is_new:
            _render_key_process_preset_actions(
                profile,
                target,
                database_path,
                stale=stale,
                stale_default=stale_default,
                shown=None if shown is None else shown.message,
            )
        if not submitted:
            return
        # 표지 dict 는 저장 전에 받아 둔다 — 저장 뒤 세션 칸 접근은 둘째 누름의 회차에 끊길 수 있다.
        save_marks = own_save_marks()
        conflict_marks = profile_conflict_marks()
        held = held_profile_conflict(conflict_marks, KEY_PROCESS_SAVE_NAME)
        if held is not None:
            # 남의 저장에 거부된 누름의 둘째 누름이다 — 거부한 회차가 고칠 프리셋을 새로 적어 두어
            # 대조를 지나므로, 옛 화면의 입력으로 저장하지 않고 그 거부를 다시 알린다(write_guard).
            # 이 회차가 거부 회차의 알림을 이미 꺼내 그렸으면 한 번만 — 알림창 · Alarm 은 첫 거부가
            # 냈다.
            if shown is None or shown.message != held:
                notice.error(held)
            return
        if stale is not None:
            _reject_key_process_write(stale, notice, save_marks, conflict_marks)
            return
        notices = notice_marks()
        try:
            new_name = normalize_preset_name(name)
            entry = (new_name, tuple(selected))
            unchanged = not is_new and _unchanged_profile_save(
                profile.version, profile.version, entry == (target, tuple(current))
            )
        except BOOTSTRAP_ERRORS as exc:
            _reject_key_process_write(exc, notice, save_marks, conflict_marks)
            return
        if unchanged:
            # 방금 저장한 같은 이름·공정의 느린 둘째 누름이면 알림 칸이 그 성공을 이미 다시
            # 그렸다(write_guard.held_notice — Capa 요약과 같다). 같은 칸의 「기본으로」·「삭제」
            # 알림은 그 둘째 누름이 아니다 — 저장 알림 글로 가른다(2026-11-01 리뷰).
            if held_notice(KEY_PROCESS_FLASH_KEY) == _key_process_saved_message(new_name):
                return
            # 이 카드는 프래그먼트라 카드만 돌면 다른 저장 칸(Capa 요약 등)이 앞 회차에 그린
            # 알림이 그대로 남아 이 알림과 두 줄로 섰다(2026-11-01 리뷰) — 저장처럼 앱 전체를 다시
            # 돌려 그 칸들을 걷고 이 알림만 세운다.
            queue_flash(
                KEY_PROCESS_FLASH_KEY,
                KEY_PROCESS_UNCHANGED_MESSAGE,
                kind="info",
                icon=":material/info:",
            )
            st.rerun(scope="app")
        try:
            presets = (
                [*profile.presets, entry]
                if is_new
                else [
                    entry if preset == target else (preset, processes)
                    for preset, processes in profile.presets
                ]
            )
            repository = get_scenario_repository(database_path)
            # 같은 이름·공정의 겹친·빠른 둘째 누름은 쓰지 않고 첫 저장으로 알린다(`write_guard.
            # save_once`). 출발점은 고칠 프리셋이 아니라 저장할 이름·공정이다 — 새 프리셋을 만든
            # 뒤 둘째 누름은 그 이름을 고칠 프리셋으로 연 화면에 닿거나(느린 누름), 아직 「새
            # 프리셋」 인 옛 화면의 입력으로 와 같은 이름 거절이 방금 한 저장 자리에 섰다. 쓰기는
            # 이 회차가 읽은 version 과 대조한다(읽기와 쓰기 사이의 남의 저장).
            saved = save_once(
                KEY_PROCESS_ONCE_NAME,
                (new_name, tuple(selected)),
                lambda: repository.replace_global_key_process_presets(
                    presets, source="웹 직접 편집", expected_version=profile.version
                ),
                wrote=_saved,
            )
        except BOOTSTRAP_ERRORS as exc:
            _reject_key_process_write(exc, notice, save_marks, conflict_marks)
            return
        remember_own_save(KEY_PROCESS_SAVE_NAME, profile.version, saved.version, save_marks)
        saved_message = _key_process_saved_message(new_name)
        # 느린 둘째 누름이 이 알림을 다시 낸다(write_guard.held_notice — 위 「바뀐 것이 없습니다」
        # 갈래).
        note_notice(notices, KEY_PROCESS_FLASH_KEY, saved_message)
        clear_global_key_process_cache()
        _queue_selection(KEY_PROCESS_EDIT_TARGET_KEY, new_name)
        if not is_new and st.session_state.get(KEY_PROCESS_PRESET_KEY) == target:
            st.session_state[KEY_PROCESS_PRESET_KEY] = new_name
        queue_flash(KEY_PROCESS_FLASH_KEY, saved_message)
        st.rerun(scope="app")


def _render_key_process_values(profile: GlobalKeyProcess, process_labels: ProcessLabels) -> None:
    """주요공정 프리셋의 값만 — 프리셋마다 「이름 · 공정」 한 줄(고칠 프리셋 고르기 · 저장 ·
    기본으로 · 삭제 없음 — `_render_key_process_editor`)."""
    names = list(profile.preset_names)
    if not names:
        return
    st.caption(f"**{DEFAULT_PRESET_LABEL}** · {quoted(names[0])}", help=DEFAULT_PRESET_HELP)
    for name in names:
        shown = " · ".join(process_labels.label(process) for process in profile.processes_of(name))
        st.markdown(f"**{literal_markdown(name)}** · {literal_markdown(shown) if shown else '—'}")


def _key_process_saved_message(name: str) -> str:
    """프리셋 저장 성공 알림 글 — 「바뀐 것이 없습니다」 갈래가 느린 둘째 누름을 이 글로 가른다."""
    return f"프리셋 {quoted(name)}{object_particle(name)} 저장했습니다."


def _key_process_widget_key(prefix: str, *identity: object) -> str:
    """프리셋 이름·공정 칸의 key — 머리 뒤에 고칠 프리셋 저장본(이름·공정)과 그 밖의 칸
    정체(`identity`)의 지문을 붙인다. 이름·공정은 아무 글자나 될 수 있어 지문으로 줄인다."""
    return f"{prefix}{hashlib.sha1(repr(identity).encode('utf-8')).hexdigest()[:16]}"


def _key_process_error_message(exc: BaseException) -> str:
    """프리셋 저장 실패 알림 글. 이름 하나에 걸린 실패(`PresetNameError`)는 막은 이름으로 다시
    짓는다 — 오류 글 길(`bootstrap_error_message`)은 물결표만 막아 이름의 `*k*` 가 기울임이
    됐다(2026-10-26 E2E). `ValueError` 는 `BOOTSTRAP_ERRORS` 에 들어 있다."""
    if isinstance(exc, PresetNameError):
        return exc.template.format(name=quoted(exc.name))
    return bootstrap_error_message(exc)


def _render_key_process_flash() -> DeltaGenerator:
    """프리셋 카드의 저장 결과 알림 칸을 세워 돌려준다. 담아 둔 알림이 없어도 `기본으로`·`삭제` 를
    방금 했으면 다시 그린다.

    두 단추를 빠르게 두 번 누르면(0.15초) 둘째 누름은 옛 화면의 단추에 닿는데, 그 회차에는 고칠
    프리셋이 바뀌어 단추가 잠겨 있다 — Streamlit 이 잠긴 단추의 누름을 버려 그 회차는 아무것도 하지
    않고, 앞 회차가 꺼내 그린 알림만 지웠다(2026-10-26 E2E). 두 동작이 쓰기 직후 적은 알림
    (`write_guard.note_notice`)을 `flash.render_flash` 가 그 꼬리 회차에도 다시 그린다.
    """
    return render_flash(KEY_PROCESS_FLASH_KEY)


def _render_key_process_preset_actions(
    profile: GlobalKeyProcess,
    target: str,
    database_path: str,
    *,
    stale: ProfileVersionConflict | None = None,
    stale_default: ProfileVersionConflict | None = None,
    shown: str | None = None,
) -> None:
    """고르고 있는 프리셋의 `기본으로`·`삭제`. 둘 다 묶음 전체를 다시 쓴다.

    `stale` 은 단추를 그린 화면이 본 고칠 프리셋이 그 사이 바뀌었다는 거부다(편집 카드가 넘긴다).
    있으면 쓰지 않는다 — 이름이 바뀌었으면 단추가 다른 프리셋에 닿는다. `stale_default` 는 그 화면이
    본 기본 프리셋(맨 앞)이 그 사이 남의 저장으로 바뀌었다는 거부다 — 「기본으로」 만 쓰지 않는다
    (2026-11-08 사용자 답 U2 「화면이 본 기본과 지금 기본이 다르면 거절한다 — 묶음에 하나뿐인
    값이라 이 값만 본다」). 「삭제」 는 고칠 프리셋만 대조한다(2026-10-26 결정). `shown` 은 이
    회차에 편집 카드 알림 칸이 꺼내 그린 글이다(둘째 누름이 같은 거부를 두 번 세우지 않게).
    """
    names = list(profile.preset_names)
    already_default = names[0] == target
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        make_default = st.button(
            "기본으로",
            icon=":material/vertical_align_top:",
            key="home_key_process_preset_default",
            disabled=already_default,
            help=PRESET_DEFAULT_LOCKED_HELP if already_default else PRESET_DEFAULT_HELP,
        )
        # 라벨에 이름을 넣어 프리셋마다 다른 칸이 되게 한다 — 다른 프리셋으로 옮기면 체크가 풀린다.
        confirmed = st.checkbox(f"{quoted(target)} 삭제 확인")
        delete = st.button(
            "프리셋 삭제",
            icon=":material/delete:",
            key="home_key_process_preset_delete",
            disabled=not confirmed,
            help=None if confirmed else PRESET_DELETE_LOCKED_HELP,
        )
    if not (make_default or delete):
        return
    if make_default:
        presets = [
            *(entry for entry in profile.presets if entry[0] == target),
            *(entry for entry in profile.presets if entry[0] != target),
        ]
        message = f"{quoted(target)}{object_particle(target)} 기본 프리셋으로 옮겼습니다."
    else:
        presets = [entry for entry in profile.presets if entry[0] != target]
        message = f"프리셋 {quoted(target)}{object_particle(target)} 지웠습니다."
    # 표지 dict 는 쓰기 전에 받아 둔다 — 쓴 뒤 세션 칸 접근은 둘째 누름의 회차에 끊길 수 있다.
    save_marks = own_save_marks()
    conflict_marks = profile_conflict_marks()
    marks = notice_marks()
    held = held_profile_conflict(conflict_marks, KEY_PROCESS_SAVE_NAME)
    if held is not None:
        # 남의 저장에 거부된 쓰기의 둘째 누름이다(편집 카드의 저장과 같다).
        if shown != held:
            st.error(held)
        return
    if stale is not None:
        _reject_key_process_write(stale, st.container(), save_marks, conflict_marks)
        return
    if make_default and stale_default is not None:
        _reject_key_process_write(stale_default, st.container(), save_marks, conflict_marks)
        return
    try:
        saved = get_scenario_repository(database_path).replace_global_key_process_presets(
            presets, source="웹 직접 편집", expected_version=profile.version
        )
    except BOOTSTRAP_ERRORS as exc:
        _reject_key_process_write(exc, st.container(), save_marks, conflict_marks)
        return
    remember_own_save(KEY_PROCESS_SAVE_NAME, profile.version, saved.version, save_marks)
    note_notice(marks, KEY_PROCESS_FLASH_KEY, message)
    clear_global_key_process_cache()
    queue_flash(KEY_PROCESS_FLASH_KEY, message)
    st.rerun(scope="app")


def _stale_key_process_target(
    seen: object, profile: GlobalKeyProcess, target: str, current: Sequence[str]
) -> ProfileVersionConflict | None:
    """직전 회차가 그린 고칠 프리셋(`seen`)이 그 사이 남의 저장으로 바뀌었으면 그 거부.

    묶음의 **다른** 프리셋이 바뀐 것은 막지 않는다 — 쓰기는 이 회차가 다시 읽은 묶음에 고칠 프리셋만
    갈아 끼우므로 남의 저장이 남는다(`tests/test_home_key_process_fragment.py`). 고칠 프리셋의
    공정이 바뀌었거나 그 이름이 없어져 「고칠 프리셋」 이 다른 프리셋으로 넘어갔으면 거부한다. 첫
    회차(`seen` 없음)와 version 이 그대로인 회차는 대조할 것이 없다.
    """
    if not (isinstance(seen, tuple) and len(seen) in (3, 4) and isinstance(seen[0], int)):
        return None
    seen_version, seen_target, seen_processes = seen[:3]
    if seen_version == profile.version:
        return None
    if seen_target == target and tuple(seen_processes) == tuple(current):
        return None
    return ProfileVersionConflict(
        "다른 사용자가 먼저 주요공정 프리셋을 저장해 이번 저장은 반영하지 않았습니다"
        f"(편집 시작 v{seen_version} · 지금 v{profile.version}). 최신 저장본을 확인한 뒤 다시 "
        "저장하세요.",
        expected=seen_version,
        stored=profile.version,
    )


def _stale_key_process_default(
    seen: object, profile: GlobalKeyProcess
) -> ProfileVersionConflict | None:
    """직전 회차가 그린 기본 프리셋(맨 앞 이름 — `seen` 의 넷째 값)이 그 사이 남의 저장으로
    바뀌었으면 그 거부 — 「기본으로」 만 쓴다(2026-11-08 사용자 답 U2).

    「기본으로」 는 묶음에 하나뿐인 기본을 바꾸는 쓰기라, 고칠 프리셋만 견주면 남이 방금 정한 기본을
    말없이 덮는다. 기본이 같으면(다른 프리셋만 바뀐 저장) 막지 않는다. 본 값이 없거나 옛 꼴(세 값 —
    기본을 적기 전 판)이면 대조할 것이 없다.
    """
    if not (isinstance(seen, tuple) and len(seen) == 4 and isinstance(seen[0], int)):
        return None
    seen_version, _target, _processes, seen_default = seen
    if seen_version == profile.version:
        return None
    names = list(profile.preset_names)
    current_default = names[0] if names else ""
    if seen_default == current_default:
        return None
    return ProfileVersionConflict(
        f"다른 사용자가 먼저 기본 프리셋을 {quoted(current_default)}"
        f"{direction_particle(current_default)} 바꿔 이번 「기본으로」 는 반영하지 않았습니다"
        f"(편집 시작 v{seen_version} · 지금 v{profile.version}). 최신 저장본을 확인한 뒤 다시 "
        "누르세요.",
        expected=seen_version,
        stored=profile.version,
    )


def _reject_key_process_write(
    exc: BaseException,
    notice: DeltaGenerator,
    save_marks: Mapping[str, tuple[SeenToken, SeenToken]],
    conflict_marks: dict[str, tuple[str, float]],
) -> None:
    """주요공정 프리셋 쓰기(저장·기본으로·삭제)가 거부된 뒤. 버전 충돌이면 캐시를 비운다.

    충돌이 이 세션의 빠른 두 번 누름이면(`is_own_save`) 거부 대신 저장을 다시 알리고, 남의
    저장 때문이면 충돌 표지에 적어 그 둘째 누름도 거부한다(`_note_profile_rejection`). 표지 dict 는
    쓰기 전에 받아 둔 것이다.
    """
    if isinstance(exc, ProfileVersionConflict):
        message = bootstrap_error_message(exc)
        own = _note_profile_rejection(
            exc,
            KEY_PROCESS_SAVE_NAME,
            message,
            save_marks=save_marks,
            conflict_marks=conflict_marks,
        )
        # 다음 회차가 최신 저장본을 그리게 비운다 — 앱 밖의 쓰기면 이 회차가 읽은 것도 낡았다.
        clear_global_key_process_cache()
        if own:
            # 첫 누름이 남긴 이름 있는 알림이 아직 그려지지 않았으면 그것을 둔다.
            if not st.session_state.get(KEY_PROCESS_FLASH_KEY):
                queue_flash(KEY_PROCESS_FLASH_KEY, KEY_PROCESS_SAVED_MESSAGE)
            st.rerun(scope="app")
        # 남의 저장에 진 거부는 저장 단추 곁 + 알림창 · Alarm 이다(2026-11-08 사용자 답 a1 — 팝업을
        # 닫아도 기록이 남게). 담아 두고 앱 전체를 다시 돌려 카드 알림 칸(`render_flash`)이 꺼낸다 —
        # 다음 회차는 최신 저장본을 그린다.
        queue_flash(KEY_PROCESS_FLASH_KEY, message, kind="error")
        st.rerun(scope="app")
    # 이름에 걸린 거부(「같은 이름의 프리셋이 이미 있습니다: …」)는 막은 이름으로 다시 짓는다.
    notice.error(_key_process_error_message(exc))


def _render_execution_editor(
    *,
    months: Sequence[int],
    execution_profile: GlobalExecutionCapacity,
    process_options: Sequence[str],
    process_labels: ProcessLabels,
    unmatched: pd.DataFrame,
    clamped: pd.DataFrame,
    database_path: str,
) -> None:
    """확보율 보정 — 기준정보 밖에서 생긴 변수를 확보율에 퍼센트포인트로 얹는 입력 표.

    저장은 **버전 대조**다 — 편집을 시작한 회차의 version 을 세션(`EXECUTION_BASE_VERSION_KEY`)에
    두고 저장 회차에 넘긴다. 그 사이 다른 사람이 저장했으면 저장소가 거부한다.

    **바꾼 것 없는 저장은 새 버전을 만들지 않는다**(2026-11-01 개선 I5 넓힘 — 판정 기준과 같은 꼴) —
    최신 저장본을 보고 고친 표가 저장소가 쓸 꼴(`prepare_execution_capacity` — 증감 0·빈 줄은 없는
    줄)로 그 저장본과 같으면 쓰지 않고 「바뀐 것이 없습니다」 를 알린다(변경 메모만 적은 저장도
    같다). 아직 저장본이 없으면(v0) 첫 저장은 쓴다.
    """
    submitted_base = seen(EXECUTION_BASE_VERSION_KEY)
    read_only = _settings_read_only()
    with st.container(border=True):
        render_profile_heading(
            "#### :material/exposure: 확보율 보정",
            execution_profile,
            key="home_execution",
            empty="아직 넣은 확보율 보정이 없습니다",
            style=toolbar_room_css(EXECUTION_SAVE_ROW_KEY),
        )
        if not months or not process_options:
            st.caption("조회기간에 계산된 공정이 없어 입력할 칸이 없습니다.")
            return
        table = _execution_editor_frame(execution_profile)
        with st.container() if read_only else st.form("home_execution_capacity_form"):
            submitted, note = False, ""
            # 작업 줄(저장·메모)은 표 **위**, 버튼이 왼쪽이다 — 오른쪽 끝은 표 도구 막대 자리로
            # 비운다(`EXECUTION_SAVE_ROW_KEY` — 서식은 제목 줄 캡션에 실었다).
            if not read_only:
                with st.container(
                    horizontal=True,
                    vertical_alignment="bottom",
                    gap="small",
                    key=EXECUTION_SAVE_ROW_KEY,
                ):
                    submitted = st.form_submit_button(
                        "확보율 보정 저장",
                        icon=":material/save:",
                        type="primary",
                        help=SHARED_SAVE_HELP,
                    )
                    ready_note_field(EXECUTION_NOTE_KEY, submitted=submitted, start=submitted_base)
                    note = st.text_input(
                        "변경 메모",
                        placeholder=note_placeholder("26.07 Wafer Mount 비가동 3대"),
                        key=EXECUTION_NOTE_KEY,
                        label_visibility="collapsed",
                    )
            # 저장 결과(성공·오류)는 누른 버튼 바로 아래 한 자리다. 거부 글도 그 알림 칸 안에 쓴다 —
            # 칸을 한 겹 더 싸면 알림이 없는 회차에 바깥 칸이 비지 않는다(폼 안 빈 칸은 간격을 먹지
            # 않는다 — `app_header.EMPTY_FORM_SLOT_SELECTOR`).
            notice = render_flash(EXECUTION_FLASH_KEY)
            with notice:
                refused = take_refusal(EXECUTION_SAVE_NAME)
                if refused is not None:
                    st.error(refused)
            # 표 앞 띄움을 두지 않는다 — 표 도구 막대(표 머리 위 37px)는 저장 줄 오른쪽 끝 빈 자리
            # 위에 선다(AGENTS 9장 「표 도구 막대」 — 저장 줄 → 표 14px, 폼 안 빈 알림 칸은 간격을
            # 먹지 않는다).
            edited = st.data_editor(
                table,
                key=EXECUTION_EDITOR_KEY,
                hide_index=True,
                num_rows="fixed" if read_only else "dynamic",
                disabled=read_only,
                width="stretch",
                # 결측 칸은 `None` 글자가 아니라 빈칸으로 그린다(`month_editor` 와 같은 규칙).
                placeholder="",
                column_config={
                    "생산계획년월": st.column_config.SelectboxColumn(
                        "년월",
                        options=list(months),
                        # 저장은 YYYYMM 정수다. 표시만 `26.07` 로 바꾼다.
                        format_func=_month_option_label,
                        required=True,
                    ),
                    "공정": st.column_config.SelectboxColumn(
                        "공정",
                        options=list(process_options),
                        # **값은 원본 공정명이고 보이는 글자만 표시명이다.** 표시명으로
                        # 저장하면 Proc Rename 을 바꾸는 순간 매칭이 끊긴다. 편집표 칸은 값을
                        # 글자가 아니라 옵션 `value` 로 주고받아(고르기·붙여넣기·복사 모두) 겹친
                        # 글자로 다른 공정이 들지는 않는다. 다만 목록에서 둘을 가려 고를 수
                        # 있도록 보이는 글자가 겹치면 「표시명 (원본)」 으로 가른다.
                        format_func=process_labels.unique_format_func(process_options),
                        required=True,
                    ),
                    "증감 확보율": st.column_config.NumberColumn(
                        "증감 확보율(%)",
                        step=0.1,
                        format="%.1f",
                        required=True,
                    ),
                    "비고": st.column_config.TextColumn("비고", width="medium"),
                },
            )
        if not submitted:
            # 이 회차가 그린 저장본이 사용자가 본 화면이다 — 제출·충돌 회차에는 적지 않는다
            # (write_guard).
            remember_seen(EXECUTION_BASE_VERSION_KEY, execution_profile.version)
            _render_execution_notices(unmatched, clamped, process_labels)
            return
        # 표지 dict 는 저장 전에 받아 둔다 — 저장 뒤 세션 칸 접근은 둘째 누름의 회차에 끊길 수 있다.
        save_marks = own_save_marks()
        conflict_marks = profile_conflict_marks()
        held = held_profile_conflict(conflict_marks, EXECUTION_SAVE_NAME)
        if held is not None:
            # 남의 저장에 거부된 누름의 둘째 누름이다 — 옛 화면의 입력이라 저장하지 않고 그 거부를
            # 다시 알린다(write_guard). 이 회차가 거부 회차의 글을 이미 꺼내 그렸으면 한 번만
            # (판정 기준과 같은 꼴). 본 version 은 이 회차가 그린 최신 저장본으로 적는다(판정
            # 기준과 같다 — 둘째 누름이 끊은 거부 뒤 회차 몫).
            remember_seen(EXECUTION_BASE_VERSION_KEY, execution_profile.version)
            if refused != held:
                notice.error(held)
            return
        if not isinstance(submitted_base, int):
            # 편집을 시작한 version 을 모른다 — 지금 version 으로 대체하지 않는다(write_guard).
            queue_refusal(EXECUTION_SAVE_NAME, SEEN_MISSING_MESSAGE)
            st.rerun(scope="app")
        expected_version = submitted_base
        notices = notice_marks()
        try:
            if _unchanged_profile_save(
                execution_profile.version,
                expected_version,
                _same_execution_capacity(edited, execution_profile),
            ):
                # 방금 저장한 같은 표의 느린 둘째 누름(새로 그린 표에 닿았다)이면 알림 칸이 그
                # 성공을 이미 다시 그렸다 — 덮지도 겹쳐 쓰지도 않는다(write_guard.held_notice).
                if held_notice(EXECUTION_FLASH_KEY) is None:
                    notice.info(EXECUTION_UNCHANGED_MESSAGE, icon=":material/info:")
                # 쓰지 않아 다시 돌지 않는 회차다 — 누르지 않은 회차와 같은 화면이게 짝 없는 행·
                # 0 에서 자른 행 안내도 그린다(판정 기준과 같다).
                _render_execution_notices(unmatched, clamped, process_labels)
                return
            saved = _save_execution_capacity(
                database_path,
                edited=edited,
                source=note.strip() or "웹 직접 편집",
                expected_version=expected_version,
            )
        except ProfileVersionConflict as exc:
            # 앱 밖의 쓰기면 이 회차가 그린 저장본도 낡았을 수 있다. 다음 회차가 최신 저장본을
            # 그리게 캐시를 비운다. 이 회차는 본 version 을 올리지 않는다 — 다음 회차(제출 아님)가
            # 최신을 그리며 적는다.
            clear_global_execution_capacity_cache()
            if is_own_save(EXECUTION_SAVE_NAME, exc.expected, exc.stored, save_marks):
                # 같은 단추의 빠른 두 번 누름이다 — 첫 누름이 이미 저장했다(write_guard). 끊긴 첫
                # 회차가 못 비운 메모 칸도 비운다(saved_note).
                queue_flash(EXECUTION_FLASH_KEY, EXECUTION_SAVED_MESSAGE)
                mark_note_saved_again(EXECUTION_NOTE_KEY, note)
            else:
                message = bootstrap_error_message(exc)
                note_profile_conflict(conflict_marks, EXECUTION_SAVE_NAME, message)
                queue_refusal(EXECUTION_SAVE_NAME, message)
            st.rerun(scope="app")
        except BOOTSTRAP_ERRORS as exc:
            notice.error(bootstrap_error_message(exc))
            return
        except ValueError as exc:
            notice.error(bootstrap_error_message(exc))
            return
        remember_own_save(EXECUTION_SAVE_NAME, expected_version, saved.version, save_marks)
        # 느린 둘째 누름이 이 알림을 다시 낸다(write_guard.held_notice — 위 「바뀐 것이 없습니다」
        # 갈래).
        note_notice(notices, EXECUTION_FLASH_KEY, EXECUTION_SAVED_MESSAGE)
        queue_flash(EXECUTION_FLASH_KEY, EXECUTION_SAVED_MESSAGE)
        mark_note_saved(EXECUTION_NOTE_KEY, note)
        st.rerun(scope="app")


def _month_option_label(value: str | int | float | bool) -> str:
    """`SelectboxColumn` 은 스칼라 합집합을 넘긴다. 저장값은 YYYYMM 정수다."""
    return month_label(int(value))


def _execution_editor_frame(execution_profile: GlobalExecutionCapacity) -> pd.DataFrame:
    """저장분을 그대로 보여준다. 한 행도 없으면 빈 표로 시작한다."""
    rows = execution_profile.rows
    if rows.empty:
        return empty_execution_capacity()
    return rows.loc[:, list(EXECUTION_CAPACITY_COLUMNS)].copy()


def _same_execution_capacity(
    edited: pd.DataFrame, execution_profile: GlobalExecutionCapacity
) -> bool:
    """편집표가 저장본과 같은 확보율 보정인가 — 둘 다 저장소가 쓸 꼴(`prepare_execution_capacity`)로
    견준다. 증감은 칸 값 그대로 저장하므로(비율로 바꾸지 않는다) 끝자리를 접지 않는다. 잘못된 입력
    (`ValueError`)은 저장 길과 같은 오류로 알린다."""
    candidate = prepare_execution_capacity(edited.loc[:, list(EXECUTION_CAPACITY_COLUMNS)].copy())
    stored = prepare_execution_capacity(_execution_editor_frame(execution_profile))
    return candidate.equals(stored)


def _save_execution_capacity(
    database_path: str,
    *,
    edited: pd.DataFrame,
    source: str,
    expected_version: int,
) -> GlobalExecutionCapacity:
    frame = edited.loc[:, list(EXECUTION_CAPACITY_COLUMNS)].copy()
    saved = get_scenario_repository(database_path).replace_global_execution_capacity(
        prepare_execution_capacity(frame),
        source=source,
        expected_version=expected_version,
    )
    clear_global_execution_capacity_cache()
    return saved


def _render_execution_notices(
    unmatched: pd.DataFrame,
    clamped: pd.DataFrame,
    process_labels: ProcessLabels,
) -> None:
    """넣었는데 화면이 그대로인 행과, 0 에서 잘린 행을 표 밑 입력 곁 경고로 알린다.

    경고는 건수 · 어느 행인지만 적는다 — 짝 없는 행이 공용 저장에 남아 그 공정이 있는 시나리오에서
    쓰인다는 것과 0 에서 자르는 까닭은 Guide(「확보율 보정」)가 말한다(설계 규칙 UI-TXT-01 ·
    UI-TXT-02).
    """
    if not unmatched.empty:
        examples = ", ".join(
            f"{month_label(int(month))}·{literal_markdown(process_labels.label(process))}"
            for month, process in zip(
                unmatched["생산계획년월"].head(5),
                unmatched["공정"].head(5),
                strict=True,
            )
        )
        st.warning(
            f"이번 시나리오·조회기간에 짝이 없어 반영되지 않은 행 {len(unmatched)}건: {examples}",
            icon=":material/link_off:",
        )
    if not clamped.empty:
        st.warning(
            f"조정 결과가 0% 아래로 내려가 0 에서 자른 행 {len(clamped)}건",
            icon=":material/vertical_align_bottom:",
        )
