# Purpose: 필요 단축 일정의 조건·목표 선택과 공정 카드형 화면(KPI·LOB 요약·호기 타임라인)을 그린다.

"""필요 단축 일정 화면 — 시안 B 「공정 카드형」(2026-10-07 사용자 승인).

계산은 `services/required_shortening.py` 가 하고 결과는 `simulation_cache.get_required_shortening`
이 다섯 목표를 한 번에 캐시한다. 이 화면은 **고르기만** 한다 — 목표 확보율·공정을 바꾸는 rerun 은
계산을 다시 돌리지 않는다. 다섯 밖의 목표를 직접 넣으면 그 값 하나만 목표 하나 칸에서 더 계산한다
(`shortening_source.load_official_shortening(level=)` — 2026-11-11 사용자 고칠 것 Q2-26). 본문은 키
붙은 프래그먼트라(`_render_view` · `VIEW_FRAGMENT_KEY`) 기준선 팝오버 조작은 그것만 다시 돌고, 조건
카드의 진척 비교를 바꾸면 그 칸의 콜백이 본문 프래그먼트만 다시 돌린다(`_rerun_view` — 설계 규칙
UI-PRF-01).

**목표 확보율**은 사이드바 조회 조건 패널 줄이다 — Space 「필요 단축」 보기와 같은 부품
(`target_level_field.TargetLevelField` — 값 칸 + 팝업, 같은 세션 저장 · 같은 다섯 값 + 직접 입력,
2차 보드 Q2-26). 값 칸을 누르면 이 화면 팝업 호스트(`SHORTENING_DIALOG_HOST` — Qual 마감 계산기와
같은 호스트)만 돌아 팝업이 열리고, 고르면 닫히며 앱 전체를 한 번 다시 돌린다(값 칸 글이 프래그먼트
밖이라 본문만 다시 돌리면 값 칸과 본문이 어긋난다). 줄은 페이지가 데이터를 읽기 전에 세워 멈춘
회차에도 서고 고를 수 있다(`LEVEL_FIELD.render` — 설계 규칙 UI-PRF-03). 호기가 없는 회차에는 같은
자리이고, 설비 DB 를 못 읽은 회차에는 그 앞 「설비 시나리오」 줄이 서지 않아 한 줄만큼 위에 선다.
값은 세션 칸(`SHORTENING_LEVEL_KEY`)이고 본문은 프래그먼트 회차마다 그 칸을 읽는다(`_view_choices`).

진척 비교와 거르는 조건(시작 월·끝 월·공정)은 사이드바 `필요 단축 일정 조건` 카드다 — 진척
비교가 맨 위(카드 폭을 다 쓰는 칸), 그 밑이 「공용 설정」 묶음(2026-11-08 사용자 그림 메모 g03 —
본문 맨 위 머리 줄에서 옮김, 설계 규칙 UI-LAY-02). 카드는 처음 펼친 채 선다(설계 규칙 UI-LAY-06 —
옮겨 온 칸이 첫 화면에 보이게). 공정을 고르지 않으면 **고른 목표에서 한 달이라도 모자란 공정
전체**를 카드로 보인다 — 공정 필터의 「미선택 시 전체」 관례를 「미선택 시 목표 미달 전체」로
읽는다. 목표를 바꾸면 카드 목록도 따라 바뀐다.

본문 맨 위는 KPI 카드다 — 따로 선 값 줄은 없고 기준 값 「설비 일정 기준 가용(환산) · 오늘」 은 KPI
아래 CSV 작업 줄 오른쪽 끝 작은 글이다(2026-11-09 사용자 보드 T2 — 값 한 줄을 이웃 줄 오른쪽으로,
지우지 않는다). CSV 줄이 서지 않는 회차(멈춤 마크 · 빈 상태 글)에는 그 줄 오른쪽
끝이다(`_render_basis`). KPI 카드는 라벨 · 값만이고 공정 카드의 호기 줄 위에 범례 글이
없다 — 카드마다의 뜻과 호기 줄 표지(● ◀ ○ ◌)는 Guide 「단축 계획」 이 말한다(2026-11-20 사용자
요청, 설계 규칙 UI-TXT-01). 진척 비교 화면(`shortening_progress_panel`)의 합계 칸 · 두 줄 카드도
같은 꼴이다 — 뜻은 Guide 「진척 비교」.
일정 미정 · 사용기준 밖 · 입력 비가동 반영은 자리에 그리지 않고 상태 알림 `RS-03` ~ `RS-05` 만이다
— 짧은 글이 표지 몫(건수)을, 전문이 뜻 · 내역(미정구분 · 합 대수 · 가용 넘침 자리)을 싣는다(설계
규칙 UI-NTF-02 · UI-TXT-07 — 같은 말을 자리와 알림에 거듭 두지 않는다). 고칠 입력이 가용설비
현황에 있는 일정 미정(설비 마스터 일정 칸) · 입력 비가동(Preference)은 그 줄의 「그 화면으로」 가 그
탭을 연다(`goto`).

**거르는 조건 셋은 공용 프로필이다**(2026-10-08 사용자 요청, 설비 DB 0019). 세션에 값이 없을 때만
프로필로 심고(HOME 비교 대상과 같은 관례), 사용자가 바꾸면 그 위젯의 `on_change` 가 그 자리에서
저장한다 — 심기·가지치기는 프로필에 쓰지 않는다(공용 행이라 쓰면 남의 선택을 되쓴다). 목표
확보율은 세션 값이다. 규칙은 `services/shortening_filter_profile.py` 다.

**화면의 공정 이름은 공용 공정 표시명(Proc Rename)이다**(2026-10-08 사용자 요청) — 공정 선택지의
라벨, 카드 제목, LOB 요약의 B/N 공정. 값(세션·프로필·계산 키·CSV `공정`)은 원본이다. 「맞대지 못한
공정」은 이름을 맞추라는 안내라 원본을 그대로 적는다(AGENTS 8장 — 원본 키를 확인하는 화면). 그
목록은 상태 알림 `RS-02` 의 Alarm 줄 표다(본문 접힘에 두지 않는다 — 설계 규칙 UI-TXT-04).

**진척 비교**(2026-10-08 사용자 요청, 시안 B)는 조건 카드의 `진척 비교` 상자에서 저장해 둔 기준선을
고르면 KPI·LOB·공정 카드 자리를 요약과 호기마다 과거·현재 두 줄 카드로 바꾼다
(`shortening_progress_panel`). `비교 안 함`(기본)이면 이 화면은 그대로이고 기준선 목록 캐시만
읽는다. 기준선 저장·지우기 팝오버는 CSV 단추 줄에 선다. 기준선은 다섯 목표만 얼리므로 목표가
직접 넣은 다섯 밖 값이면 견주지 않고 빈 결과 한 줄이다(`_render_missing_baseline_level`).

**UPEH 가정**(조건 카드 끝 「이 세션만」 — 공정 Capa 상세와 같은 세션 칸,
`upeh_assumption_controls`)은 **이 화면에 걸지 않는다** — KPI·LOB·공정 카드·CSV 세 벌·기준선·
진척 비교는 늘 공식 계획이다(모두가 보는 진척 화면이라 가정 숫자가 공식 진척으로 돌지 않게). 공식
대 가정 비교 보기는 두지 않는다 — 가정의 효과는 공정 Capa 상세에서 본다(TODO 3장 결정 기록
「화면」). 칸이 여기에도 서는 것은 두 화면이 같은 세션 값을 나눠 쓰기 때문이다. 가정이 켜졌음은
머리 변경 칩이 알리고(이 화면 자리에는 적지 않는다 — 「늘 공식 계획」 은 Guide 가 말한다), 그동안
기준선 저장은 거절한다.

**진척 관리**(2026-10-22 「단축이 필요한 공정 전부의 진척 관리 한 페이지」)는 `shortening_board` 다
— KPI 아래·카드 위의 공정 진척 보드(접는 상자, 처음은 접힘 — g03. 줄을 고르면 그 카드 강조)·카드
차례·기한 임박·이행 지연,
카드마다 「공정 Capa 상세에서 근거 보기」(샘플 fleet 이면 숨김). 공정 Capa 상세에서 옮겨 온 공정은
**강조 공정**(세션 칸)으로 카드 맨 앞에 선다 — 공정 필터(공용 프로필 0019 의 세션 칸)는 심지 않는다.

화면은 HOME 「Capa LOB Summary」 결의 HTML 이다(`st.html`). 색은 모두 `design/tokens` 에서 실행마다
읽어 밝은·어두운 테마를 따른다. 상태색(`STATUS_*`)은 면색이라 그 위 글자는 `TEXT` 다. 호기·공정
이름은 사용자가 적은 글이라 모두 이스케이프한다.
"""

from __future__ import annotations

import html
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, replace
from datetime import date, timedelta
from functools import partial
from typing import Final

import pandas as pd
import streamlit as st
from streamlit.delta_generator import DeltaGenerator

import capa_simulation.components.process_labels as process_labels_module
import capa_simulation.persistence.cache as persistence_cache
import capa_simulation.services.simulation_cache as simulation_cache
from capa_simulation import alerts
from capa_simulation.components.data_error_mark import render_data_error
from capa_simulation.components.dialog_host import DialogHost
from capa_simulation.components.edit_file_tail import edited_file_name
from capa_simulation.components.grade_hooks import in_fragment, on_press, viewer_can
from capa_simulation.components.literal_markdown import literal_markdown, literal_names
from capa_simulation.components.process_field import (
    board_trigger,
    first_and_rest,
    mount_process_board,
    parse_board_apply,
)
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.components.profile_caption import render_row_value
from capa_simulation.components.sheet_download import remembered_bytes, scenario_line
from capa_simulation.components.shortening_basis_switch import (
    other_mark_label,
    render_basis_switch,
    supply_label,
)
from capa_simulation.components.shortening_board import (
    ShorteningHighlight,
    current_highlight,
    highlight_badge,
    highlight_first,
    remembered_detail_numbers,
    render_detail_link,
    render_highlight_notice,
    render_progress_board,
    render_space_link,
)
from capa_simulation.components.shortening_cumulative import (
    forget_screen_total,
    remember_screen_total,
)
from capa_simulation.components.shortening_progress_panel import (
    NO_COMPARISON,
    SCOPE_NOTE_TITLE,
    SHORTENING_COMPARE_KEY,
    UNITS_CONTAINER,
    BaselineSaveContext,
    ScopeNote,
    consume_baseline_write,
    load_baseline_options,
    load_selected_baseline,
    progress_card_markup,
    progress_csv_file,
    progress_style,
    progress_summary_markup,
    progress_view,
    read_baseline_options,
    render_baseline_controls,
    render_baseline_notice,
    render_compare_select,
    scope_note,
)
from capa_simulation.components.shortening_report_workbook import (
    REPORT_SCHEMA_VERSION,
    ProgressPart,
    ReportRequest,
    report_file_name,
    shortening_report_workbook,
)
from capa_simulation.components.shortening_source import (
    SHORTENING_END_KEY,
    SHORTENING_LEVEL_KEY,
    SHORTENING_START_KEY,
    ShorteningDemand,
    ShorteningStop,
    current_basis,
    load_official_shortening,
    manual_downtime_for,
    shortening_filter_profile_or_default,
    shortening_month_options,
)
from capa_simulation.components.shortening_timeline import UNIT_NAME_STYLE, unit_name
from capa_simulation.components.shortening_timeline import month_day as _month_day
from capa_simulation.components.shortening_timeline import timeline_axis as _axis
from capa_simulation.components.shortening_timeline import timeline_grid_lines as _grid_lines
from capa_simulation.components.shortening_timeline import timeline_position as _position
from capa_simulation.components.state_alerts import (
    ALARM_ROW_PLACE,
    alarm_table_place,
    alert_table,
    simulation_scope,
    tab_name,
)
from capa_simulation.components.tab_state import OpenTab, tab_is_hidden
from capa_simulation.components.table_toolbar import CsvFile, SheetFile, render_download_menu
from capa_simulation.components.target_level_field import TargetLevelField
from capa_simulation.components.typography import FIGURE_CLASS
from capa_simulation.components.upeh_assumption_controls import render_upeh_assumption_controls
from capa_simulation.design import tokens
from capa_simulation.home_state import PAST_DATA_TOGGLE_KEY, home_toggle
from capa_simulation.navigation import (
    AVAILABLE_EQUIPMENT_STATUS,
    EQUIPMENT_MASTER_TAB,
    EQUIPMENT_PREFERENCE_TAB,
    REQUIRED_SHORTENING,
)
from capa_simulation.page_bootstrap import (
    BOOTSTRAP_ERRORS,
    PAGE_DIALOG_SUFFIX,
    PageContext,
    bootstrap_error_message,
    prune_list_selection,
)
from capa_simulation.page_tabs_state import tab_label
from capa_simulation.persistence.equipment_cache import (
    clear_shortening_filter_cache,
    get_equipment_repository,
    load_shortening_progress_log,
    load_shortening_progress_snapshots,
)
from capa_simulation.scenario_activation import (
    active_scenario_label,
    has_unsaved_scenario_changes,
)
from capa_simulation.scenario_state import ActiveScenario
from capa_simulation.services.display_order import apply_display_order
from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_SECUREMENT
from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
from capa_simulation.services.floor_layout_profile import FloorKey
from capa_simulation.services.manual_downtime import (
    manual_effect_band,
    overdrawn_rows,
)
from capa_simulation.services.month_columns import month_label
from capa_simulation.services.month_filter import available_month_range
from capa_simulation.services.past_data import display_month_range
from capa_simulation.services.required_shortening import (
    KIND_NEW,
    STATUS_EXPIRED,
    STATUS_NEW_LIMIT,
    TARGET_LEVELS,
    LevelPlan,
    ShorteningPlan,
    level_percent,
)
from capa_simulation.services.securement_threshold import (
    DEFAULT_SECURE_THRESHOLD,
    DEFAULT_WARNING_THRESHOLD,
    SecurementThresholds,
)
from capa_simulation.services.shortening_baseline import (
    BaselineProvenance,
    ShorteningBaseline,
    ShorteningBaselineSummary,
    ShorteningEquipmentBasis,
    baseline_label,
)
from capa_simulation.services.shortening_filter_profile import (
    ShorteningFilterProfile,
    absent_filter_processes,
    filter_month_window,
    seeded_filter_month,
)
from capa_simulation.services.shortening_progress_log import ProgressLog, ProgressWeek
from capa_simulation.services.shortening_progress_reasons import ProgressSnapshot
from capa_simulation.services.shortening_watch import (
    delayed_units,
    unit_managers,
)
from capa_simulation.services.space_shortening_layer import shortening_space_floors
from capa_simulation.services.static_qual_schedule import BASIS_MASTER, BASIS_STATIC
from capa_simulation.services.undated_equipment import (
    UNDATED_HELP,
    undated_candidate_note,
    undated_equipment_mark,
)
from capa_simulation.services.upeh_assumption import UpehAssumption
from capa_simulation.services.usage_basis import usage_exclusion_mark
from capa_simulation.session_slot import SessionSlot
from capa_simulation.settings import DUCKDB_PATH
from capa_simulation.sidebar_status import NO_PROCESS_MARK, rerun_fragment_if_alone

__all__ = [
    "LEVEL_FIELD",
    "MANUAL_NOTICE_HELP",
    "MATCH_RULE_HELP",
    "SHORTENING_DIALOG_HOST",
    "SHARED_FILTER_HELP",
    "SHORTENING_END_KEY",
    "SHORTENING_LEVEL_KEY",
    "PROCESS_BOARD_KEY",
    "PROCESS_CLEAR_LABEL",
    "PROCESS_FIELD_EMPTY",
    "PROCESS_FIELD_NAME",
    "PROCESS_POPOVER_KEY",
    "SHORTENING_PROCESS_KEY",
    "SHORTENING_START_KEY",
    "USAGE_NOTICE_HELP",
    "VIEW_FRAGMENT_KEY",
    "other_basis_dates",
    "render_required_shortening_tab",
    "static_states_note",
    "report_unmatched_processes",
]

# 목표·시작 월·끝 월 칸은 `shortening_source` 에 있다(Space 「필요 단축」 보기가 같은 칸을 읽는다) —
# 여기서 다시 내보낸다.
# 적용한 공정(원본, 고른 차례) — 위젯 key 가 아니라 세션 칸이다. 팝오버 안 고르기 판의 「적용」 이
# 적는다(`_apply_processes`).
SHORTENING_PROCESS_KEY = "equipment_shortening_process_filter_v1"
SHORTENING_PROCESS: Final = SessionSlot(SHORTENING_PROCESS_KEY, list)
# 조건 카드의 공정 칸 — 이름 줄, 고른 값 한 줄 팝오버(안이 고르기 판), 고르지 않았을 때의 글.
PROCESS_FIELD_NAME = "공정 (표시순서)"
PROCESS_FIELD_EMPTY = "미선택 시 목표 미달 공정 전체"
PROCESS_POPOVER_KEY = "equipment_shortening_process_popover"
# 팝오버 안 고르기 판(공용 공정 팝업과 같은 판 — `process_field.mount_process_board`)과 그 판의 고른
# 것 비우기 단추 글(판의 「전체」 자리 — 이 칸에서 비움은 「목표 미달 공정 전체」 라 「전체」 가
# 「모든 공정」 으로 읽히지 않게). 그 단추는 판 안의 고름만 비우고 저장은 「적용」 이 한다(다른
# 화면의 「선택 해제」 처럼 고름만 푼다).
PROCESS_BOARD_KEY = "equipment_shortening_process_board"
PROCESS_CLEAR_LABEL = "선택 해제"
# 이름 줄과 한 줄 칸의 꼴 — 이웃 고르기 칸(진척 비교 · 시작 월)처럼 이름은 위젯 라벨
# 글(0.875rem)이고 값은 왼쪽 · 펼침 표식은 오른쪽 끝이다(팝오버 단추는 기본이 가운데 정렬이라 단추로
# 읽혔다). 서식과 이름을 한 `st.html` 에 실어 카드 안 그 자리에 그린다(스타일만 든 `st.html` 은
# 이벤트 칸으로 간다 — AGENTS 9장).
_PROCESS_BUTTON = f'.st-key-{PROCESS_POPOVER_KEY} button[data-testid="stPopoverButton"]'
PROCESS_FIELD_HEAD = (
    "<style>"
    ".capa-shortening-process-name{margin:0 0 -0.25rem;font-size:0.875rem;line-height:1.6;}"
    f"{_PROCESS_BUTTON} > div{{width:100%;justify-content:space-between;min-width:0;}}"
    f"{_PROCESS_BUTTON} > div > div:first-child{{justify-content:flex-start;min-width:0;}}"
    f"{_PROCESS_BUTTON} p{{text-align:left;}}"
    "</style>"
    f'<p class="capa-shortening-process-name">{PROCESS_FIELD_NAME}</p>'
)
# 본문 프래그먼트 key — 조건 카드의 진척 비교 콜백이 이것만 다시 돌린다.
VIEW_FRAGMENT_KEY = "required_shortening_view"
# 이 화면의 팝업 호스트(화면당 하나 — 열림 칸은 페이지에 한 칸, AGENTS 9장 「팝업과 콜백」).
# 페이지가 매 앱 전체 회차 세우고(Qual 마감 계산기 · 목표 확보율 팝업) 목표 확보율 줄이 그것으로
# 연다.
SHORTENING_DIALOG_HOST = DialogHost(
    "required_shortening_dialog_host", f"required_shortening{PAGE_DIALOG_SUFFIX}"
)
# 목표 확보율 줄 — Space 「필요 단축」 보기와 같은 부품(값 칸 + 팝업, 2차 보드 Q2-26). 값은 세션
# 칸 `SHORTENING_LEVEL_KEY`(Space 가 처음 목표로 읽고 「필요 단축 일정에서 이 공정 보기」 가
# 적는다).
LEVEL_FIELD = TargetLevelField(
    state_key=SHORTENING_LEVEL_KEY,
    field_key="equipment_shortening_level_field",
    slug="shortening_target",
    pick_key="equipment_shortening_level_pick",
    dialog="shortening_target_level",
    host=SHORTENING_DIALOG_HOST,
)
_SHORTENING_OWNER = "required_shortening"
_UNITS_CSV_KEY = "equipment_shortening_units_csv"
_UNITS_ALL_LEVELS_CSV_KEY = "equipment_shortening_units_all_levels_csv"
_MONTHS_CSV_KEY = "equipment_shortening_months_csv"
# CSV 줄의 「내려받기 ▾」 메뉴 — CSV 셋(진척 비교면 넷)과 「진척 보고」 엑셀(2026-11-29 사용자 답).
# 이웃 「기준선 저장」 팝오버가 기본 높이라 메뉴도 기본 높이다(`compact=False` — 설계 규칙
# UI-CON-01). 엑셀 통은 조건 키로 세션에 몇 벌 기억한다(`sheet_download.remembered_bytes`).
DOWNLOADS_MENU_KEY = "equipment_shortening_downloads"
REPORT_XLSX_KEY = "equipment_shortening_report_xlsx"
REPORT_LABEL = "진척 보고"
_REPORT_MEMO_KEY = "equipment_shortening_report_memo_v1"
# 「진척 보고」 넣기 스냅숏을 못 읽는 동안의 상태 알림(`_report_snapshot_alert`).
REPORT_SNAPSHOT_ALERT = "RS-08"
# 「진척 보고」 진척 비교 · 이행 지연 시트 머리 「조건 표지」 — 파일 이름 꼬리(`_unsaved` — 기준
# 정보 · 생산 계획만 본다)가 말하지 않는 상태를 적는다(총괄 지시).
SAMPLE_FLEET_MARK = "설비 합성 샘플 — 저장된 호기가 없어 합성 호기로 계산"
UNSAVED_EQUIPMENT_MARK = "저장하지 않은 설비 편집 있음 — 이 보고는 설비 저장본 기준"
UNSAVED_SCENARIO_MARK = "저장하지 않은 기준 정보 · 생산 계획 고침 있음"
# 「진척 보고」 공정 범위 글에 이름을 하나씩 적는 공정 수의 위끝.
_REPORT_NAMES_MAX = 6
# 공용 조회 조건 프로필에 남기는 출처 글.
_MONTHS_SOURCE = "필요 단축 일정 조회 기간"
_PROCESSES_SOURCE = "필요 단축 일정 공정 선택"
# 입력 비가동 출처 줄에 이름을 적는 넘친 칸 수.
_MANUAL_OVER_LIMIT = 5
# 자리에는 값 · 표지만 두고 저장 규칙 · 출처 설명은 풍선으로 둔다.
SHARED_FILTER_HELP = "기간 · 공정을 바꾸면 모든 사용자의 기본 조회 조건이 됩니다."
MANUAL_NOTICE_HELP = (
    "가용설비 현황 › Preference 의 공정 × 달 비가동대수를 설비 일정 기준 가용에서 뺐습니다(호기별 "
    "비가동과 별도)."
)
# 맞대는 규칙 — 맞대지 못한 공정 알림 표(`RS-02`)의 「원본 공정명」 칸 머리 풍선, 맞댄 공정이 하나도
# 없는 빈 결과 줄의 풍선이 같은 글을 쓴다.
MATCH_RULE_HELP = (
    "설비 마스터 `공정소분류` 와 시나리오 `공정` 이 같은 이름일 때만 맞댑니다. Cut-off 를 "
    "적지 않은 공정은 일정 기준 가용을 낼 수 없어 시나리오 쪽에만 남습니다."
)
# 맞대지 못한 공정 알림 표(`RS-02`)의 이름 · 칸 · 값.
UNMATCHED_TITLE = "맞대지 못한 공정"
UNMATCHED_NAME_COLUMN = "원본 공정명"
UNMATCHED_SCENARIO_ONLY = "시나리오에만 있는 공정"
UNMATCHED_EQUIPMENT_ONLY = "설비 일정에만 있는 공정"
UNMATCHED_STATIC_MISSING = "Static 가용 없음"
# Static 역산 상태 알림(`RS-07`)의 표 이름 · 구분 값(보드 답 Q10 · Q11 · Q12 — 자리에 그리지
# 않는다).
STATIC_STATE_TITLE = "Static 역산 상태"
STATIC_SHORTAGE = "Static 대비 호기 부족"
STATIC_PAST = "Static 마감 지남"
STATIC_SPARE = "남는 호기"
CUTOFF_MISSING = "미기재"
USAGE_NOTICE_HELP = (
    "사용기준이 HBM·EDP 가 아닌 호기(설비 마스터 기준)는 가용대수에서 뺐고 단축 후보에도 들지 "
    "않습니다. 배치·호기 목록에는 그대로 있습니다."
)
# 상태 알림 `RS-03` · `RS-05` 의 고칠 자리 — 일정 칸은 설비 마스터, 입력 비가동은 Preference 다
# (둘 다 가용설비 현황). 줄의 「그 화면으로」 가 그 탭을 열고(`goto` · `tab`), 전문 첫머리는 이 화면
# 이름이다(설계 규칙 UI-NTF-02 · UI-NTF-06).
_FIX_SCREEN = (tab_label(AVAILABLE_EQUIPMENT_STATUS), AVAILABLE_EQUIPMENT_STATUS.href)
_UNDATED_FIX = "설비 마스터 일정 칸"
_UNDATED_FIX_FULL = "날짜는 가용설비 현황 › 설비 마스터의 일정 칸에 적어 저장합니다."
_MANUAL_FIX = "가용설비 현황 › Preference"

# 표 첫 칸(행 이름)과 월 칸의 최소 폭. 달이 많으면 가로로 흐르고 첫 칸은 붙박인다. 기준 창(1600 ·
# 사이드바 펼침)의 표 폭 1227px 에 14달이 스크롤 막대 자리까지 남기고 든다.
_LABEL_COLUMN_PX = 170
_MONTH_COLUMN_MIN_PX = 74
# 호기 줄: 이름·일정 칸 · 타임라인 · 단축일수 칸. 한 줄에 이름과 「기존 MM.DD → 단축 MM.DD」
# (해가 다르면 `YY.MM.DD`)를 나란히 두므로 이름 칸이 넓고, 오른쪽은 「−N일」 하나뿐이라 좁다.
_UNIT_NAME_PX = 250
_UNIT_RESULT_PX = 70
# 호기 줄 묶음 폭이 이보다 좁으면 붙박인 이름 칸이 끝까지 굴린 결과 칸을 덮는다(이름 칸 + 칸 사이
# 10 + 결과 칸 + 줄 안쪽 여백 10 · 테 1) — 그때는 이름 칸을 붙박지 않고 줄 전체가 같이 구른다.
_UNIT_STICKY_MIN_PX = _UNIT_NAME_PX + 10 + _UNIT_RESULT_PX + 10 + 1
# 타임라인 한 줄의 높이와 표지(선·◀·●·◌)의 세로 가운데. 표지는 모두 이 가운데에 맞춘다.
_TRACK_HEIGHT_PX = 24
_TRACK_CENTER_PX = _TRACK_HEIGHT_PX / 2
_TRACK_MIN_PX = 480
# 타임라인 위 달 이름의 최대 개수. 넘으면 몇 달씩 건너뛴다.
_MAX_AXIS_LABELS = 12
# 카드 과부족 칸 「→ 단축 후」 아래 한 줄로 적는 상태 글 — 단축으로 다 못 메운 까닭.
_STATUS_NOTES: Mapping[str, str] = {
    STATUS_EXPIRED: "기한 지남",
    STATUS_NEW_LIMIT: "남은 날 부족",
}


@dataclass(frozen=True)
class _LobRows:
    """`계획 · LOB 요약` 의 계획 두 줄. 못 읽으면 `error` 에 까닭을 둔다."""

    density: dict[int, float]
    wafer: dict[int, float]
    error: str | None = None


@dataclass(frozen=True)
class _StatusNote:
    """상태 알림 하나의 글 — 짧은 글(`text` — 건수 · 고칠 자리)과 전문(`full` — 뜻 · 내역). 자리에는
    그리지 않는다(설계 규칙 UI-NTF-02 · UI-TXT-07). `content` 는 알림 지문 재료다(바뀔 때만
    알림창이 다시 뜬다)."""

    text: str
    full: str
    content: object


@dataclass(frozen=True)
class _Plan:
    """앱 전체 회차가 조건 카드까지 그리고 세운 계획 — 머리·본문 프래그먼트가 받는다.

    프래그먼트 회차는 직전 앱 전체 회차의 이 값을 그대로 쓴다. 계산 입력(조건 카드·탭·설비·
    Cut-off·시나리오)을 바꾸는 조작은 모두 앱 전체 회차라 이 값도 새로 선다. `selected` 는 조건
    카드에서 고른 공정(원본), `labels` 는 그 회차의 공정 표시명이다(공정 선택지의 글자와 같은 판).

    계획은 **키와 한 묶음**(`official` — `simulation_cache.KeyedShorteningPlan`)으로만 든다 — 키
    전용 캐시(CSV·진척)에 키와 계획을 따로 넘겨 짝이 어긋날 길을 두지 않는다.
    """

    official: simulation_cache.KeyedShorteningPlan
    context: PageContext
    months: tuple[int, ...]
    ordered: tuple[str, ...]
    selected: tuple[str, ...]
    labels: ProcessLabels
    assumption: UpehAssumption | None = None
    """조건 카드의 UPEH 가정(100% 여도 구간이 있으면 든다 — `active` 가 거짓). 계획에는 걸지 않고
    기준선 저장 거절에만 쓴다(가정이 켜졌음은 머리 변경 칩이 알린다 — 자리에 적지 않는다)."""
    shown_baselines: tuple[str, ...] | None = None
    """카드 `진척 비교` 상자에 세운 기준선 id 들(상자가 없으면 None) — 본문 프래그먼트 회차가 지금
    목록과 견준다(`_view_choices`)."""
    basis: str = BASIS_MASTER
    """조건 카드 맨 위 전환의 현재 일정 기준(Static | 설비 마스터) — 계획이 이 기준이다."""
    plan_for: Callable[[str], simulation_cache.KeyedShorteningPlan] | None = None
    """같은 입력으로 다른 기준의 계획을 받는 길 — 진척 비교가 기준선과 같은 기준의 지금 계획과 견줄
    때(보드 답 Q14 (가)) 프래그먼트 회차에서 부른다(두 기준의 계획은 따로 캐시)."""

    @property
    def plan(self) -> ShorteningPlan:
        """공식 계획."""
        return self.official.plan


def render_required_shortening_tab(
    *,
    equipment: pd.DataFrame,
    downtime: pd.DataFrame,
    baseline: pd.DataFrame,
    cutoff: pd.DataFrame,
    today: date,
    context: PageContext | None,
    required_equipment: Callable[[], pd.DataFrame] | None = None,
    required_equipment_key: simulation_cache.ScenarioCacheKey | None = None,
    scenario_error: str | None = None,
    owner_tab: OpenTab | None = None,
    conditions: DeltaGenerator | None = None,
    equipment_database_path: str | None = None,
    equipment_revision_id: str | None = None,
    equipment_revision_no: int | None = None,
    baseline_refusal: str | None = None,
    link_details: bool = True,
    equipment_basis: ShorteningEquipmentBasis | None = None,
    inactive_floors: frozenset[FloorKey] = frozenset(),
    report_marks: tuple[str, ...] = (),
) -> None:
    """필요 단축 일정 화면 본문. 숨은 탭이면 아무것도 그리지 않는다(담아 둔 기준선 결과 알림은 탭을
    다시 열 때 보낸다).

    `report_marks` 는 「진척 보고」 엑셀 진척 비교 · 이행 지연 시트 머리의 조건 표지(`report_marks`
    가 짓는다 — 설비 합성 샘플 · 저장 안 한 설비 편집)다.

    `equipment_basis` 는 세션 설비 시나리오 쪽 출처·표시(`ShorteningEquipmentBasis`)다. 없으면
    (컴포넌트만 띄운 자리) 기준선 머리에 공통 리비전만 남기고 카드 링크에 `eq` 를 싣지 않는다.

    조건 위젯 값은 숨은 동안 `persist_state` 가 지킨다.

    `context` 는 페이지가 읽어 넘긴 활성 시나리오다. 페이지는 그 시나리오의 계산이 서는지 먼저
    보고(`simulation_cache.check_scenario_capacity`), 못 읽었거나 계산이 멈췄으면
    `scenario_error` 에 까닭이 오고 **이 탭 안에서만** 알린다 — 다른 탭은 그대로 쓴다. 소요대수는
    프레임이 아니라 로더(`required_equipment`, `simulation_cache.scenario_required_equipment`)와
    그것을 낸 시나리오 키(`required_equipment_key`)로 받는다 — 고를 달은 그 키의 범위
    (`get_required_month_span`)로 정하고, 프레임은 그 캐시나 `get_required_shortening` 이 빗나갈
    때만 로더로 꺼낸다. 달 범위를 꺼내다 멈추면 `scenario_error` 와 같은 경고로 멈추고, 조회기간에
    소요대수가 없으면 다른 계산 화면처럼 데이터 범위를 알리고 멈춘다.

    `equipment_database_path` 는 공용 조회 조건 프로필과 진척 비교 기준선이 사는 설비 DB 다. 없으면
    (컴포넌트를 홀로 띄우는 자리) 조건은 세션 값뿐이고 진척 비교 상자·기준선 저장을 세우지 않는다.
    `equipment_revision_id`·`equipment_revision_no` 는 화면의 호기가 나온 저장 리비전(기준선 머리에
    남긴다), `baseline_refusal` 은 기준선을 저장하지 않을 까닭(샘플 fleet)이다. `link_details` 가
    거짓이면(샘플 fleet) 공정 카드의 「공정 Capa 상세에서 근거 보기」 를 숨긴다 — 상세는 설비
    저장본만 본다. 그 옆 「도면에서 보기」(Space 현황 필요 단축 보기)도 같이 숨긴다(결정 D13).
    `inactive_floors` 는 그 링크가 열 층에서 뺄 비활성 층(층 사용 0029)이다.

    **둘로 나눠 그린다.** 조건 카드(진척 비교·시작 월·끝 월·공정)와 계획
    (`get_required_shortening`)은 이 함수가 앱 전체 회차에서 먼저 끝내고(`_prepare`),
    본문(값 줄·KPI·LOB·공정 카드·CSV·기준선 저장/지우기)은 그 결과를 인자로 받는 키 붙은
    프래그먼트(`_render_view`)다 — 진척 비교 칸의 콜백은 페이지 전체(설비 DB·시나리오·다른 탭
    준비)를 다시 돌리지 않고 본문만 다시 그린다(`_rerun_view`). 계획은 다섯 목표를 한 번에
    세우므로 다섯 안의 목표는 계산 입력이 아니다 — 목표 확보율 패널 줄(`LEVEL_FIELD`)은 페이지가
    세우고 본문은 그 세션 칸을 읽는다. 다섯 밖의 직접 넣은 목표는 `_prepare` 가 그 값 하나를 더해
    세운다(목표를 바꾸는 팝업은 앱 전체 회차로 닫힌다).
    """
    if tab_is_hidden(owner_tab):
        return
    # 기준선을 쓴 뒤 앱 전체를 다시 돌리라는 표지는 앱 전체 회차가 거둔다 — 이 회차가 곧 그것이다.
    consume_baseline_write()
    controls: AbstractContextManager[object] = (
        conditions if conditions is not None else nullcontext()
    )
    # 머리·본문 자리를 먼저 잡는다 — 조건 카드가 본문 제자리에 서는 자리(카드를 주지 않을 때)에서도
    # 머리가 카드 위에 선다.
    view = st.container()
    # 카드 맨 위는 현재 일정 기준 전환(Static | 설비 마스터 — 보드 답 Q01 (가), 설계 규칙 UI-LAY-02
    # 예외 줄). 멈춘 회차에도 같은 자리에 선다 — 무엇을 계산할지 정하는 칸이라 계산보다 먼저다.
    with controls:
        basis = render_basis_switch()
    prepared = _prepare(
        equipment=equipment,
        downtime=downtime,
        baseline=baseline,
        cutoff=cutoff,
        today=today,
        context=context,
        required_equipment=required_equipment,
        required_equipment_key=required_equipment_key,
        scenario_error=scenario_error,
        controls=controls,
        database_path=equipment_database_path,
        basis=basis,
    )
    # 맞대지 못한 공정 · 상태 알림은 프래그먼트 밖에서 낸다 — 계획 · 설비 · 공정 선택은 앱 전체
    # 회차에서만 바뀐다.
    _report_unmatched(prepared, revision=(equipment_revision_id, equipment_revision_no))
    _report_status_alerts(
        prepared,
        equipment,
        revision=(equipment_revision_id, equipment_revision_no),
        database_path=equipment_database_path,
    )
    with view:
        _render_view(
            prepared,
            equipment=equipment,
            today=today,
            database_path=equipment_database_path,
            revision=(equipment_revision_id, equipment_revision_no),
            refusal=baseline_refusal,
            link_details=link_details,
            equipment_basis=equipment_basis,
            inactive_floors=inactive_floors,
            report_marks=report_marks,
        )


def report_marks(*, sample: bool, unsaved_equipment: bool) -> tuple[str, ...]:
    """「진척 보고」 조건 표지 — 설비 합성 샘플로 계산했는가 · 저장 안 한 설비 편집이 있는가(계산은
    늘 저장본이라 숫자는 그대로지만 받은 사람이 가를 수 있게 적는다)."""
    marks = [SAMPLE_FLEET_MARK] if sample else []
    if unsaved_equipment:
        marks.append(UNSAVED_EQUIPMENT_MARK)
    return tuple(marks)


def _prepare(
    *,
    equipment: pd.DataFrame,
    downtime: pd.DataFrame,
    baseline: pd.DataFrame,
    cutoff: pd.DataFrame,
    today: date,
    context: PageContext | None,
    required_equipment: Callable[[], pd.DataFrame] | None,
    required_equipment_key: simulation_cache.ScenarioCacheKey | None,
    scenario_error: str | None,
    controls: AbstractContextManager[object],
    database_path: str | None,
    basis: str = BASIS_MASTER,
) -> _Plan | ShorteningStop:
    """조건 카드(시작 월·끝 월·공정)를 그리고 계획을 세운다 — 앱 전체 회차에서만 돈다.

    본문 자리에는 아무것도 쓰지 않는다(카드 안에만 쓴다). 멈출 까닭은 `ShorteningStop` 으로 돌려주고
    머리 아래에서 알린다. 달·계획은 Space 「필요 단축」 보기와 같은 함수(`shortening_source`)로
    꺼낸다.
    """
    if (
        scenario_error is not None
        or context is None
        or required_equipment is None
        or required_equipment_key is None
    ):
        return _mark_empty_card(ShorteningStop("scenario", scenario_error), controls)
    demand = ShorteningDemand(
        context=context, key=required_equipment_key, loader=required_equipment
    )
    # 화면에서만 갈아 끼운다 — 계산·CSV 캐시 키에는 닿지 않으므로 표시명을 고치면 다음 회차에 그대로
    # 보인다(공용 프로필 캐시는 Admin 저장이 비운다). 달 범위 멈춤 글의 예시 행도 이 표시명으로
    # 다시 짓는다(`_named_stop` — F7 (나)).
    labels = process_labels_module.get_process_labels()
    month_options = shortening_month_options(demand, cutoff)
    if isinstance(month_options, ShorteningStop):
        return _mark_empty_card(_named_stop(month_options, labels), controls)
    profile = shortening_filter_profile_or_default(database_path)
    with controls:
        # 무엇을 볼지가 맨 위 — 그 밑이 「공용 설정」 묶음(기간·공정)이다.
        shown_baselines = _render_view_choices(database_path)
        if database_path is not None:
            # 표지만 자리에 둔다 — 저장 규칙(바꾸면 모두의 기본값)은 풍선이 말한다.
            st.caption(":material/groups: 공용 설정", help=SHARED_FILTER_HELP)
        months = _render_month_range(month_options, profile=profile, database_path=database_path)

    try:
        manual = manual_downtime_for(database_path)
    except BOOTSTRAP_ERRORS as exc:
        return ShorteningStop(
            "error", f"입력 비가동대수를 읽지 못했습니다 — {bootstrap_error_message(exc)}"
        )
    frames = (baseline, equipment, downtime)

    def plan_for(chosen: str) -> simulation_cache.KeyedShorteningPlan:
        """같은 입력 · 다섯 목표로 `chosen` 기준의 계획(진척 비교가 기준선과 같은 기준으로 견줄
        때). 기준선은 다섯 목표만 얼리므로 직접 넣은 목표는 더하지 않는다."""
        return load_official_shortening(
            demand, frames, cutoff, tuple(months), today, manual_downtime=manual, basis=chosen
        )

    try:
        # 지금 목표가 다섯 밖의 직접 넣은 값이면 그 값 하나를 더 계산해 계획에 더한다(Space 와 같은
        # 길 — 2026-11-11 사용자 고칠 것 Q2-26). 본문은 같은 세션 칸을 읽는다(`_view_choices`).
        official = load_official_shortening(
            demand,
            frames,
            cutoff,
            tuple(months),
            today,
            manual_downtime=manual,
            level=LEVEL_FIELD.current(),
            basis=basis,
        )
    except ValueError as exc:
        return ShorteningStop(
            "error", f"필요 단축 일정을 계산하지 못했습니다 — {bootstrap_error_message(exc)}"
        )
    plan = official.plan

    ordered = _ordered_processes(plan, context)
    with controls:
        selected = _render_process_filter(
            ordered, profile=profile, labels=labels, database_path=database_path
        )
        # 「이 세션만」 묶음 — 공용 설정 캡션(기간·공정)과 따로 선다. 공정 Capa 상세와 같은 세션
        # 칸이다.
        assumption = render_upeh_assumption_controls(
            owner=_SHORTENING_OWNER,
            start_month=context.selected_start_month,
            end_month=context.selected_end_month,
            today=today,
            applied_here=False,
        )
    return _Plan(
        official=official,
        context=context,
        months=tuple(months),
        ordered=tuple(ordered),
        selected=tuple(selected),
        labels=labels,
        assumption=assumption,
        shown_baselines=shown_baselines,
        basis=basis,
        plan_for=plan_for,
    )


def _named_stop(stop: ShorteningStop, labels: ProcessLabels) -> ShorteningStop:
    """공용 길이 원문으로 지어 온 멈춤 글을 같은 예외(`cause`)로 다시 짓는다 — 예시 행이 이 화면의
    공정 표시명 꼴이다. `shortening_source` 는 표시명을 읽지도 받지도 않는다(Space 「필요 단축」
    보기가 같은 길을 원본 공정소분류로 쓴다 — 결정 D10). 예외가 없는 멈춤은 그대로다.

    돌려주는 멈춤은 예외를 놓는다 — 본문 프래그먼트 인자로 다음 앱 회차까지 남으므로 예외의
    traceback(계산 프레임의 지역 값)을 쥐지 않게."""
    if stop.cause is None:
        return stop
    return replace(stop, message=bootstrap_error_message(stop.cause, labels=labels), cause=None)


def _mark_empty_card(
    stop: ShorteningStop, controls: AbstractContextManager[object]
) -> ShorteningStop:
    """칸을 세우기 전에 멈춘 회차 — 조건 카드에 표지 한 줄을 둔다(공정 Capa 상세 · 제약 시뮬레이션과
    같은 꼴, 제목만 남은 빈 구역을 만들지 않는다). 까닭은 본문 마크의 알림이다."""
    with controls:
        st.caption(NO_PROCESS_MARK)
    return stop


@st.fragment(key=VIEW_FRAGMENT_KEY)
@in_fragment
def _render_view(
    prepared: _Plan | ShorteningStop,
    *,
    equipment: pd.DataFrame,
    today: date,
    database_path: str | None,
    revision: tuple[str | None, int | None],
    refusal: str | None,
    link_details: bool = True,
    equipment_basis: ShorteningEquipmentBasis | None = None,
    inactive_floors: frozenset[FloorKey] = frozenset(),
    report_marks: tuple[str, ...] = (),
) -> None:
    """본문(KPI · CSV · 보드 · LOB · 공정 카드 · 기준선) — 키 붙은 프래그먼트다.

    CSV, 기준선 저장·지우기 팝오버의 조작과 조건 카드의 진척 비교 콜백(`_rerun_view`)은 이것만
    다시 돌린다. 인자(계획·고른 달·공정·표시명·오늘·설비 마스터)는
    직전 앱 전체 회차의 것이다 — 조건 카드의 거르는 조건·탭·저장처럼 계산 입력을 바꾸는
    조작은 앱 전체 회차라 새 인자로 다시 부른다. **회차마다 다시 읽는 것**: 목표 확보율 · 진척 비교
    세션 값, 기준선 목록·고른 기준선(목록이 카드 상자에 세운 것과 다르면 — 다른 세션이 지웠거나
    새로 저장했다 — 앱 전체를 다시 돌려 카드 칸과 맞춘다, `_view_choices`), 공용 판정
    기준(`_thresholds`), 미저장 시나리오 편집 여부(`_save_context`).
    기준선을 저장·지운 콜백이 표지를 남기면 앱 전체를 다시 돌린다 — 쓰기 뒤에는 앱 전체 회차다.
    """
    if consume_baseline_write():
        st.rerun(scope="app")
    forget_screen_total()
    if isinstance(prepared, ShorteningStop):
        render_baseline_notice()
        _render_stop(prepared, today)
        return
    level, compare_id = _view_choices(database_path, prepared.shown_baselines)
    if not prepared.plan.covers(level):
        # 직전 앱 전체 회차가 세운 계획에 없는 목표(다섯 밖 직접 입력)다 — 그 회차가 지금 목표를
        # 더해 세우도록 앱 전체를 한 번 돌린다(목표를 바꾸는 조작은 모두 앱 전체 회차라 보통은 오지
        # 않는다).
        st.rerun(scope="app")
    render_baseline_notice()
    _render_body(
        prepared,
        level=level,
        compare_id=compare_id,
        equipment=equipment,
        today=today,
        database_path=database_path,
        revision=revision,
        refusal=refusal,
        link_details=link_details,
        equipment_basis=equipment_basis,
        inactive_floors=inactive_floors,
        report_marks=report_marks,
    )


def _render_stop(stop: ShorteningStop, today: date) -> None:
    """멈춘 까닭 한 자리 — 소요를 못 읽음 · 계산 오류 · 다른 화면에서 채울 입력이 빠짐(`input` —
    Cut-off, 「그 화면으로」 가 그 화면을 연다)은 데이터 Error 마크(글은 알림)이고, 그릴 것이 없는
    빈 상태(`info`)는 회색 평문 한 줄이다(설계 규칙 UI-TXT-04 · 반영 검수표 D4). 마크와 표지가 한
    칸이라 이벤트 칸을 쓰지 않는다. 그 줄 오른쪽 끝에 기준 값 작은 글이 선다(`_render_basis` — CSV
    줄이 서지 않는 회차에도 기준 값을 지우지 않는다, 2026-11-09 사용자 보드 T2)."""
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        if stop.kind == "info":
            st.caption(stop.message or "")
        else:
            render_data_error(
                _stop_text(stop),
                code="RS-01",
                text=stop.brief("필요 단축 일정을 계산하지 못했습니다"),
                goto=stop.goto,
            )
        _render_basis(today)


def _stop_text(stop: ShorteningStop) -> str:
    """멈춘 까닭의 알림 전문."""
    return _scenario_error_text(stop.message) if stop.kind == "scenario" else stop.message or ""


def _render_body(
    prepared: _Plan,
    *,
    level: float,
    compare_id: str,
    equipment: pd.DataFrame,
    today: date,
    database_path: str | None,
    revision: tuple[str | None, int | None],
    refusal: str | None,
    link_details: bool = True,
    equipment_basis: ShorteningEquipmentBasis | None = None,
    inactive_floors: frozenset[FloorKey] = frozenset(),
    report_marks: tuple[str, ...] = (),
) -> None:
    """고른 목표의 KPI·진척 보드·LOB 요약·공정 카드, 또는 고른 기준선과의 진척 비교. 둘 다 공식
    계획이다 — UPEH 가정이 켜졌음은 머리 변경 칩이, 이 화면에 걸리지 않음은 조건 카드 UPEH 칸의
    표지 「이 화면 미반영」 과 그 풍선이 말한다(본문에 설명 줄을 두지 않는다).

    강조 공정(`shortening_board.current_highlight` — 공정 Capa 상세에서 옮겨 왔거나 보드 줄을
    골랐다)은 두 보기 모두 카드 맨 앞이다. 공정 필터(조건 카드)는 건드리지 않는다.
    """
    plan, months, labels = prepared.plan, list(prepared.months), prepared.labels
    ordered, selected = list(prepared.ordered), list(prepared.selected)
    level_plan = plan.at(level)
    scope = [process for process in ordered if process in set(selected)] if selected else ordered
    short = _short_processes(level_plan)
    shown = scope if selected else [process for process in ordered if process in short]

    if not plan.processes:
        # 그릴 것이 없는 빈 상태 — 회색 평문 한 줄, 맞대는 규칙은 풍선(설계 규칙 UI-TXT-04 · D4).
        # 그 줄 오른쪽 끝이 기준 값이다(`_render_basis`).
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            empty_line, empty_help = _empty_plan_line(plan)
            st.caption(empty_line, help=empty_help)
            _render_basis(today, plan.basis)
        return

    save = _save_context(
        plan,
        today=today,
        context=prepared.context,
        database_path=database_path,
        revision=revision,
        refusal=refusal,
        assumption=prepared.assumption,
        equipment_basis=equipment_basis,
    )
    # 「누적 진척 설정」 의 「이번 주 값 넣기」 가 읽는 지금 화면 합계(`shortening_cumulative`) —
    # 전환이 고른 기준의 계획이다(아래 진척 비교가 기준선의 기준으로 바꿔 그려도 이 값은 그대로).
    # 계획의 오늘 · 조회 달 · Cut-off · 출처는 넣기가 곁에 남기는 스냅숏(설비 0037)의 재료다.
    remember_screen_total(
        level_plan.units,
        scope,
        level=level,
        selected=bool(selected),
        basis=plan.basis,
        refusal=None if save is None else save.refusal,
        today=plan.today,
        months=months,
        cutoff_days=plan.cutoff_days,
        provenance=None if save is None else save.provenance,
    )
    highlight = current_highlight()
    compared = load_selected_baseline(database_path, compare_id)
    link_label = equipment_basis.label if equipment_basis is not None else None
    if compared is not None:
        if equipment_basis is not None and equipment_basis.compare_note is not None:
            st.caption(f":material/account_tree: {equipment_basis.compare_note}")
        if not compared.has_level(level):
            _render_missing_baseline_level(level, today)
            return
        # 진척 비교는 기준선과 **같은 기준**의 지금 계획과 견준다(보드 답 Q14 (가)) — 기준 차이가
        # 진척으로 둔갑하지 않게. 전환과 다르면 그 기준의 계획을 받는다(따로 캐시된 칸).
        keyed = prepared.official
        if compared.summary.schedule_basis != prepared.basis and prepared.plan_for is not None:
            try:
                keyed = prepared.plan_for(compared.summary.schedule_basis)
                # 이 보기의 숫자 · CSV 는 그 기준의 계획이다 — 「기준선 저장」 도 보이는 계획을
                # 얼린다.
                save = _save_context(
                    keyed.plan,
                    today=today,
                    context=prepared.context,
                    database_path=database_path,
                    revision=revision,
                    refusal=refusal,
                    assumption=prepared.assumption,
                    equipment_basis=equipment_basis,
                )
            except ValueError as exc:
                _render_stop(
                    ShorteningStop(
                        "error",
                        "기준선과 같은 기준의 계획을 세우지 못했습니다 — "
                        + bootstrap_error_message(exc),
                    ),
                    today,
                )
                return
        _render_progress(
            keyed,
            compared,
            level=level,
            months=months,
            ordered=ordered,
            scope=scope,
            selected=bool(selected),
            labels=labels,
            save=save,
            equipment=equipment,
            highlight=highlight,
            link_details=link_details,
            equipment_label=link_label,
            inactive_floors=inactive_floors,
            current_basis=prepared.basis,
            database_path=database_path,
            report_marks=report_marks,
        )
        return

    thresholds = _thresholds()
    # 서식은 KPI 와 한 `st.html` 에 싣는다. 스타일만 든 `st.html` 은 이벤트 칸(본문 밖 최상위
    # 칸)으로 가는데, 이 본문은 프래그먼트라 갈래(일반·진척 비교)마다 그 칸에 쓰는 수가 달라진다.
    st.html(_style() + _kpi_markup(level_plan, scope, short))
    _render_downloads(
        prepared.official,
        scope,
        level,
        months,
        extra=lambda: render_baseline_controls(save, None),
        today=today,
        report=_report_file(database_path, plan.today, labels),
    )
    managers = unit_managers(plan.unit_master)
    other_dates = other_basis_dates(plan)
    # 「도면에서 보기」 가 열 층 — 공정 전부를 한 번에 고른다(카드마다 다시 세지 않는다). 본문은
    # 프래그먼트라 목표를 바꿀 때마다 돈다.
    space_floors = (
        shortening_space_floors(level_plan, plan.unit_master, equipment, inactive=inactive_floors)
        if link_details
        else {}
    )
    # 「공정 Capa 상세에서 근거 보기」 의 숫자도 공정 전부를 한 번에 — 계획 키 · 목표 · 기간이 같은
    # 회차는 세션에 든 한 벌을 쓴다.
    detail_numbers = (
        remembered_detail_numbers(prepared.official.key, level_plan, level=level, months=months)
        if link_details
        else None
    )
    order = render_progress_board(
        level_plan,
        shown,
        scope=scope,
        labels=labels,
        today=plan.today,
        months=months,
        managers=managers,
        collapsible=True,
    )
    st.html(
        _lob_markup(
            months,
            _lob_rows(prepared.context, months),
            level_plan,
            scope,
            thresholds,
            labels,
        )
    )
    # LOB 요약의 읽는 법(Density · Wafer 는 HOME 과 같은 계산, B/N 확보율이 HOME 과 다른 까닭)은
    # Guide 가 말한다 — 자리에 늘 두지 않는다.
    if not shown:
        # 목록 구획의 빈 결과는 값(「없음」)이라 평문 한 줄이다(성공 상자 · 하는 법 없음).
        st.caption(f"목표 {_percent(level)} 에서 모자란 달이 있는 공정이 없습니다.")
    for process in _card_order(order, highlight, plan=plan, scope=scope, labels=labels):
        focus = highlight if highlight is not None and highlight.process == process else None
        with st.container(gap="xsmall"):
            st.html(
                _card_markup(
                    process,
                    labels.label(process),
                    plan.cutoff_days.get(process, 0),
                    level_plan,
                    months,
                    level,
                    thresholds,
                    plan.today,
                    highlight=highlight_badge(focus) if focus is not None else None,
                    managers=managers,
                    other_dates=other_dates,
                    basis=plan.basis,
                )
            )
            if link_details:
                with st.container(horizontal=True, gap="small", vertical_alignment="center"):
                    render_detail_link(
                        level_plan,
                        process,
                        level=level,
                        months=months,
                        equipment=link_label,
                        numbers=detail_numbers,
                    )
                    render_space_link(process, floors=space_floors, level=level)


# 기준선에 없는 목표(다섯 밖 직접 입력)로 진척 비교를 고른 회차 — 빈 결과 줄의 풍선. 다섯은
# 기준선이 얼리는 목표 그대로다(`TARGET_LEVELS` — 설계 규칙 UI-CON-04, 같은 꼴은 한 곳).
_BASELINE_LEVELS_TEXT = " · ".join(str(level_percent(level)) for level in TARGET_LEVELS)
MISSING_BASELINE_LEVEL_HELP = (
    f"기준선은 저장할 때 목표 다섯({_BASELINE_LEVELS_TEXT}%)의 결과만 얼립니다 — 그 가운데 "
    "하나를 고르면 견줍니다."
)


def _render_missing_baseline_level(level: float, today: date) -> None:
    """진척 비교를 고른 채 목표가 다섯 밖(직접 입력)인 회차 — 고른 기준선에 그 목표의 결과가 없다.
    빈 기준선과 견주면 지금 호기가 모두 「신규 필요」 로 읽히므로 견주지 않고 빈 결과 한 줄과 그 줄
    오른쪽 끝 기준 값만 둔다(설계 규칙 UI-TXT-04 — 빈 결과는 평문 한 줄, 까닭은 풍선)."""
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        st.caption(
            f"기준선에 목표 {_percent(level)} 결과가 없습니다.",
            help=MISSING_BASELINE_LEVEL_HELP,
        )
        _render_basis(today)


def _card_order(
    order: Sequence[str],
    highlight: ShorteningHighlight | None,
    *,
    plan: ShorteningPlan,
    scope: Sequence[str],
    labels: ProcessLabels,
) -> list[str]:
    """카드로 세울 공정 차례 — 강조 공정이 맨 앞이다(보이는 범위 밖이어도 맞댄 공정이면 선다).

    강조가 있으면 그 안내 줄(공용 설정 밖·맞대지 못함과 「강조 끄기」)을 여기서 먼저 그린다.
    """
    if highlight is None:
        return list(order)
    matched = highlight.process in set(plan.processes)
    render_highlight_notice(
        highlight, labels=labels, matched=matched, in_scope=highlight.process in set(scope)
    )
    ranked = highlight_first(order, highlight)
    return ranked if matched else ranked[1:]


def _empty_plan_line(plan: ShorteningPlan) -> tuple[str, str]:
    """맞댄 공정이 없는 빈 결과 줄과 풍선 — Static 기준에서 Static 가용대수가 없어 뺀 공정만 있으면
    그 까닭(보드 답 Q13 — 공정 이름은 「맞대지 못한 공정」 알림 표)."""
    if plan.static_missing:
        return (
            "계산할 달에 Static 가용대수가 있는 공정이 없습니다.",
            "Static 기준은 기준 정보 월별 가용대수(활성 시나리오)로 현재 일정을 역산합니다 — 그 "
            "표에 없는 공정은 계산하지 않습니다. 조건 카드 맨 위를 설비 마스터로 바꾸면 설비 "
            "마스터 Qual일정으로 봅니다.",
        )
    return (
        "시나리오 소요대수와 설비 일정 기준 가용대수에 같은 이름으로 함께 있는 공정이 없습니다.",
        MATCH_RULE_HELP,
    )


def _scenario_error_text(reason: str | None) -> str:
    return "활성 시나리오의 소요대수를 읽지 못해 필요 단축 일정을 계산하지 않았습니다." + (
        f"\n\n{reason}" if reason else ""
    )


# ------------------------------------------------------------------ 위젯


def _render_view_choices(database_path: str | None) -> tuple[str, ...] | None:
    """조건 카드 맨 위 — `진척 비교`(2026-11-08 그림 메모 g03 — 본문 머리 줄에서 옮김). 무엇을
    볼지라 계획을 다시 세우지 않는다 — 바꾸면 콜백이 본문 프래그먼트만 다시 돌린다(`_rerun_view`).
    목표 확보율은 조회 조건 패널 줄이다(`LEVEL_FIELD` — 페이지가 세운다, 2차 보드 Q2-26).
    `database_path` 가 없으면(설비 DB 없음) 진척 비교 상자를 세우지 않는다.

    상자는 카드 폭을 다 쓰는 칸이다 — 기준선 라벨(「기준 · 저장일 · 이름」)이 반 칸에서는 닫힌 칸 ·
    펼친 목록 모두 끝이 잘렸다. 돌려주는 값은 상자에 세운 기준선 id 들(상자가 없으면 None)이다 —
    본문 프래그먼트가 목록이 바뀌었는지 견준다(`_view_choices`)."""
    read = read_baseline_options(database_path)
    if read is None:
        return None
    baselines, listed = read
    render_compare_select(
        baselines, listed=listed, on_change=_rerun_view, args=(SHORTENING_COMPARE_KEY,)
    )
    return tuple(summary.baseline_id for summary in baselines)


def _rerun_view(widget_key: str) -> None:
    """진척 비교 칸의 콜백 — 계획은 그대로라 본문 프래그먼트만 다시 돌린다(설계 규칙 UI-PRF-01).
    함께 바뀐 위젯이 있거나 직전 앱 전체 회차가 끝나지 않았으면 앱 전체 회차다."""
    rerun_fragment_if_alone(VIEW_FRAGMENT_KEY, widget_key)


def _view_choices(database_path: str | None, shown: tuple[str, ...] | None) -> tuple[float, str]:
    """본문이 볼 목표 확보율 · 진척 비교 — 프래그먼트 회차마다 세션 칸에서 읽는다(목표는 패널 줄
    `LEVEL_FIELD` 의 세션 칸).

    `shown` 은 직전 앱 전체 회차가 카드 `진척 비교` 상자에 세운 기준선 id 들이다. 지금 목록이 그와
    다르면(다른 세션이 지웠거나 새로 저장했다) 앱 전체를 다시 돌린다 — 카드 칸은 프래그먼트 밖이라
    이 회차에 고쳐 그릴 수 없고, 앱 전체 회차의 `render_compare_select` 가 선택지를 다시 세우며
    지워진 기준선이면 「비교 안 함」 으로 되적는다. 그래야 카드 칸과 본문이 같은 비교를 말한다
    (설계 규칙 UI-DAT-11). 그 밖의 회차(카드가 상자를 세우지 않았거나 목록이 같다)는 세션 값을
    그대로 쓴다."""
    level = LEVEL_FIELD.current()
    compare = st.session_state.get(SHORTENING_COMPARE_KEY, NO_COMPARISON)
    baselines = load_baseline_options(database_path)
    current = None if baselines is None else tuple(summary.baseline_id for summary in baselines)
    if shown is not None and current is not None and current != shown:
        st.rerun(scope="app")
    if current is None or compare not in current:
        compare = NO_COMPARISON
    return float(level), str(compare)


def basis_text(today: date, basis: str | None = None) -> str:
    """기준 값 — 「Static 역산 가용(환산) · 오늘 2026-11-20」(설비 마스터 기준이면 「설비 일정 기준
    가용(환산)」 — 보드 답 Q02 (가)). 따로 줄을 세우지 않고 이웃 줄 오른쪽 끝 작은 글이다
    (`_render_basis` — 2026-11-09 사용자 보드 T2, 설계 규칙 UI-TXT-04 · UI-LAY-11). 기준을 주지
    않으면 세션 칸(`current_basis` — 이 회차의 계획과 같은 값)이다."""
    chosen = current_basis() if basis is None else basis
    return f"{supply_label(chosen)} · 오늘 {today:%Y-%m-%d}"


def _render_basis(today: date, basis: str | None = None) -> None:
    """기준 값 작은 글(`basis_text`) — 가로 줄 안에서 부르는 값
    글(`profile_caption.render_row_value` 의 `"push"`). 글은 늘지도 줄지도 않는 한 덩이로 줄 오른쪽
    끝에 서고, 앞 칸들 곁에 자리가 모자라면 통째로 다음 줄 오른쪽 끝으로 내려간다 — 좁은 자리에서 두
    줄로 접히지 않는다(2026-11-09 독립 검토, 설계 규칙 UI-ACC-02). 미는 서식은 같은 캡션 마크다운에
    실려 이 프래그먼트 갈래마다 이벤트 칸 자리 수가 바뀌지 않는다. 글은 앱이 지은 것이다(날짜)."""
    render_row_value(basis_text(today, basis), place="push")


def _render_month_range(
    options: list[int],
    *,
    profile: ShorteningFilterProfile | None = None,
    database_path: str | None = None,
) -> list[int]:
    """시작 월·끝 월. 기본은 사이드바 조회기간 전체이고 그 안에서만 고른다.

    소요대수를 그 기간으로 받기 때문이다. **세션에 값이 없으면** 공용 프로필의 달로 심는다(지금
    고를 수 있는 달일 때만 — 아니면 위 기본값). 위젯에 `index=` 를 주지 않고 세션에만 적는다(AGENTS
    9장 — 기본값과 세션 API 를 함께 쓰면 경고). 사용자가 바꾸면 `on_change` 가 프로필에 저장한다.
    """
    stored = profile if profile is not None else ShorteningFilterProfile()
    for key, saved, fallback in (
        (SHORTENING_START_KEY, stored.start_month, options[0]),
        (SHORTENING_END_KEY, stored.end_month, options[-1]),
    ):
        if key not in st.session_state:
            st.session_state[key] = seeded_filter_month(saved, options, fallback)
        # 조회기간이 바뀌어 옛 값이 옵션에 없으면 **새 값을 적는다**(pop 하면 브라우저가 옛 선택을
        # 계속 보인다 — AGENTS 9장).
        elif st.session_state.get(key) not in options:
            st.session_state[key] = fallback
    on_change = _save_month_range if database_path is not None else None
    args = (database_path, tuple(options)) if database_path is not None else None
    start_column, end_column = st.columns(2)
    with start_column:
        start = st.selectbox(
            "시작 월",
            options=options,
            format_func=month_label,
            key=SHORTENING_START_KEY,
            persist_state="session",
            on_change=on_change,
            args=args,
        )
    with end_column:
        end = st.selectbox(
            "끝 월",
            options=options,
            format_func=month_label,
            key=SHORTENING_END_KEY,
            persist_state="session",
            on_change=on_change,
            args=args,
        )
    if int(start) > int(end):
        st.caption("시작 월이 끝 월보다 늦어 바꿔 읽었습니다.")
    return filter_month_window(int(start), int(end), options)


def _render_process_filter(
    ordered: list[str],
    *,
    profile: ShorteningFilterProfile,
    labels: ProcessLabels,
    database_path: str | None,
) -> list[str]:
    """공정 고르기(표시순서). 선택지는 맞댄 공정이고 글자는 공정 표시명, 값은 원본이다.

    카드에는 고른 값 한 줄(「Wafer Saw 외 2개」 — `process_field.first_and_rest`, 하나면 이름,
    고르지 않았으면 「미선택 시 목표 미달 공정 전체」)만 서고, 누르면 뜨는 팝오버 안이 고르기 판이다
    (2026-11-09 사용자 검수 g03-2 — 고른 칩이 카드를 몇 줄씩 늘렸다). 첫 공정은 **가장 먼저 고른
    공정**이다 — 판이 누른 차례대로 쌓고(`pick_order`) 적용한 값도 그 차례다(같은 공정을 차례만
    바꿔 고른 것도 「적용」 한다). 둘 이상이면 한 줄 칸의 풍선이 전체 목록이다. 팝오버는 key 가 있어
    「적용」 회차에도 열린 채 남는다.

    **여럿 고른 뒤 「적용」 한 번이다**(2026-11-20 사용자 결정 — 편집기 다시 로딩 줄이기 Q6). 판은
    공용 공정 팝업과 같은 Components v2 판이라(`process_field.mount_process_board`) 타일을 누르는
    동안은 서버가 돌지 않고, 「적용」 이 고른 공정을 트리거 하나로 보내 앱 전체 회차 한 번이
    된다(콜백 `_apply_processes` 가 회차 앞에서 세션 칸을 적고 공용 프로필에 남긴다 — 한 줄 칸 글이
    그 회차에 바로 맞는다). 고르고 적용하지 않은 동안은 「적용」 만 켜진다(지금 값과 같으면 잠김 —
    설계 규칙 UI-INP-04, 설명 글은 두지 않는다). 모두 켬은 고르지 않음과 다르다(「미선택 = 목표 미달
    공정 전체」 — `whole_is_all=False`). 판의 「선택 해제」(공용 판의 「전체」 자리)는 판에 켠
    공정이 있을 때만 켜지고 판 안의 고름만 비운다(`clear_draft` — 서버에 가지 않는다). 비운 고름도
    「적용」 이 보내 그때 「목표 미달 공정 전체」 가 된다 — 이 칸에서 공용 설정을 쓰는 단추는
    「적용」 하나다. 적용하지 않은 고름은 판(브라우저) 안에만 있어 팝오버를 닫거나 다른 화면에
    다녀오면 사라지고 판은 적용한 값으로 다시 선다 — 거르는 조건이라 잃는 입력이 없고 한 줄 칸이 늘
    적용한 값을 말한다(공용 공정 팝업이 열 때 고르다 만 판을 비우는 것과 같은 꼴). 찾기 칸에 글이
    있을 때 Esc 는 글만 지우고 팝오버는 그대로다.

    **세션에 값이 없으면** 공용 프로필의 공정으로 심는다 — 지금 맞댄 공정에 없는 것만 빼고
    (`prune_list_selection` 의 `default`). 프로필에서는 지우지 않는다. 「적용」 이 저장한다(그때도
    화면에 없던 저장 공정은 남긴다 — `merge_filter_processes`).
    """
    chosen = prune_list_selection(SHORTENING_PROCESS_KEY, ordered, default=profile.processes)
    # 보이는 글자가 겹치면 「표시명 (원본)」 으로 가른다 — 겹친 글자로는 고른 것과 다른 공정이
    # 세션·공용 프로필에 들어간다(`unique_format_func`).
    shown_text = labels.unique_format_func(ordered)
    names = [literal_markdown(shown_text(process)) for process in chosen]
    st.html(PROCESS_FIELD_HEAD)
    with st.popover(
        first_and_rest(names) or PROCESS_FIELD_EMPTY,
        key=PROCESS_POPOVER_KEY,
        width="stretch",
        wrap=False,
        help=" · ".join(names) if len(names) >= 2 else None,
    ):
        mount_process_board(
            key=PROCESS_BOARD_KEY,
            options=ordered,
            texts=[shown_text(process) for process in ordered],
            selected=chosen,
            has_shared=bool(chosen),
            on_apply=partial(_apply_processes, database_path, tuple(ordered)),
            whole_is_all=False,
            pick_order=True,
            clear_draft=True,
            clear_label=PROCESS_CLEAR_LABEL,
        )
    absent = absent_filter_processes(profile.processes, set(ordered))
    if absent:
        # 공용 설정이라 다른 시나리오·설비 마스터에는 그 공정이 있다. 말없이 빠지면 왜 덜 골라졌는지
        # 알 수 없다(HOME 주요공정 프리셋의 「이 화면에 없음」과 같은 까닭). 숨은 저장분이라 칸 밑
        # 표지 + 풍선(이름 · 남는다는 말)이다(설계 규칙 UI-TXT-04).
        st.caption(
            f":material/visibility_off: 고를 수 없는 공용 설정 공정 {len(absent)}개",
            help=(
                "공용 설정의 공정 가운데 지금 맞댄 공정에 없어 고를 수 없는 것: "
                + literal_names(labels.label(process) for process in absent)
                + " — 공용 설정에는 남습니다."
            ),
        )
    return list(chosen)


def _apply_processes(database_path: str | None, visible: tuple[str, ...]) -> None:
    """고르기 판 「적용」 의 콜백 — 회차 앞에서 적용한 공정(고른 차례 — 비었으면 「목표 미달 공정
    전체」)을 세션 칸에 적고 공용 프로필에 남긴다(`_save_processes`). 선택지에 없는 값은 버린다(공정
    표시명이 바뀐 직후 옛 판의 누름 — `parse_board_apply`). 이 판의 「선택 해제」 는 트리거를 보내지
    않지만 공용 판 꼴의 비우기 트리거(`clear`)가 오면 비운 「적용」 과 같이 받는다. 꼴이 맞지 않는
    트리거는 아무것도 하지 않는다."""
    result = parse_board_apply(board_trigger(PROCESS_BOARD_KEY), visible, pick_order=True)
    if result is None:
        return
    SHORTENING_PROCESS.set([] if result.clear else list(result.values))
    if database_path is not None:
        _save_processes(database_path, visible)


@on_press
def _save_month_range(database_path: str, options: tuple[int, ...]) -> None:
    """시작 월·끝 월 상자의 콜백. 고른 기간을 공용 프로필에 남긴다(공정은 그대로).

    선택 위젯이라 저장 버튼을 따로 두지 않는다 — 고르는 것이 곧 결정이다(HOME 비교 대상과 같다).
    값이 그 상자의 달이 아니면 쓰지 않는다. 같은 기간이면 Repository 가 쓰지 않는다. **저장에
    실패해도 화면을 멈추지 않는다** — 이번 화면은 세션 값으로 이미 동작하고, 남기지 못한 것은 다음
    세션의 기본값이 안 바뀌는 정도의 일이다.
    """
    if not viewer_can("shortening.filter_default"):
        # 모두의 기본값으로 남기는 것은 관리자부터다 — 아래 등급의 고름은 세션에만 남아 자기 화면만
        # 바뀐다(`persist_state="session"`). 벽에 닿기 전에 걸러 거절이 감사에 남지 않는다.
        return
    start = st.session_state.get(SHORTENING_START_KEY)
    end = st.session_state.get(SHORTENING_END_KEY)
    if start not in options or end not in options:
        return
    try:
        wrote = get_equipment_repository(database_path).save_shortening_filter_months(
            start, end, source=_MONTHS_SOURCE
        )
    except BOOTSTRAP_ERRORS:
        return
    if wrote:
        clear_shortening_filter_cache()


@on_press
def _save_processes(database_path: str, visible: tuple[str, ...]) -> None:
    """공정 「적용」 의 저장(`_apply_processes` 가 부른다). 적용한 공정을 공용 프로필에
    남긴다(기간은 그대로).

    선택지에 없는 값이 섞여 있으면 쓰지 않는다 — 그 값을 그대로 쓰면 사용자가 고르지 않은 빠짐이
    공용 설정이 된다. 실패해도 화면은 멈추지 않는다(`_save_month_range`).
    """
    if not viewer_can("shortening.filter_default"):
        # 기간과 같다 — 아래 등급의 고름은 세션에만 남는다(`_save_month_range`).
        return
    selected = st.session_state.get(SHORTENING_PROCESS_KEY)
    if not isinstance(selected, list) or any(str(value) not in visible for value in selected):
        return
    try:
        wrote = get_equipment_repository(database_path).save_shortening_filter_processes(
            [str(value) for value in selected], visible=visible, source=_PROCESSES_SOURCE
        )
    except BOOTSTRAP_ERRORS:
        return
    if wrote:
        clear_shortening_filter_cache()


def _here() -> str:
    """상태 알림 전문 첫머리의 화면 이름 — 줄의 화면 칸이 고칠 화면(`goto`)일 때 어느 화면의 일인지
    전문이 말한다(설계 규칙 UI-NTF-02)."""
    return tab_label(REQUIRED_SHORTENING)


def _undated_note(
    equipment: pd.DataFrame,
    chosen: Sequence[str] | None,
    *,
    reversed_ids: frozenset[str] = frozenset(),
) -> _StatusNote | None:
    """반입·Qual 일정이 비어 가용대수에 들지 못하는 신규 설비. 0대면 None.

    짧은 글은 「일정 미정 N대 (미정구분)」(Main·Static 대비 일정과 같은 표지 —
    `undated_equipment_mark`)과 고칠 자리다. **Qual 일정이 없는 몫은 단축 후보도 아니라는
    말**(`undated_candidate_note`)은 알림 전문에 둔다 — 이 화면은 Qual 일정이 있는
    호기만 당기므로, 알리지 않으면 「그 호기를 당기면 될 텐데 왜 추가N 이 필요한가」로 읽힌다.
    반입만 빈 호기는 Qual 일정이 있어 후보이므로 그 말을 하지 않는다. 범위는 사용기준 밖과 같다:
    공정을 고르면 그 공정, 고르지 않으면 설비 마스터 전체 — 호기가 모두 일정 미정인 공정은 일정 기준
    가용이 없어 「맞대지 못한 공정」에만 남기 때문이다.

    `reversed_ids` 는 Static 기준 계획이 역산한 모듈 행의 설비명이다
    (`StaticQualSchedule.reversed_ids` — 설비 마스터 기준은 빈 값). 그 행은 세지 않는다 — 일정
    미정이어도 역산 마감을 받아 가용에 들거나(반입일정은 보지 않는다) 남는 호기로 추가N 보다 먼저
    단축 후보가 되어(보드 답 Q08 · Q11 (가)) 위 두 말이 맞지 않는다. 남는 호기는 Static 역산 상태
    알림(`RS-07`)이 알린다. 역산하지 않는 행(Static 행이 없는 공정 · Qual 이 끝난 것으로 보는
    호기)은 그대로 센다.
    """
    try:
        undated = simulation_cache.get_undated_equipment(equipment)
    except ValueError:
        return None
    kept: set[str] | None = None
    if reversed_ids:
        kept = {
            str(raw)
            for raw in undated[EQUIPMENT_ID_COLUMN].dropna()
            if str(raw).strip() not in reversed_ids
        }
    detail = undated_equipment_mark(undated, processes=chosen, unit_ids=kept)
    if detail is None:
        return None
    note = undated_candidate_note(undated, processes=chosen, unit_ids=kept)
    meaning = UNDATED_HELP + (f" {note}" if note else "")
    return _StatusNote(
        text=f"{detail} — 가용대수에 세지 않음 · {_UNDATED_FIX}",
        full=f"{_here()} — {detail} — {meaning} {_UNDATED_FIX_FULL}",
        content=[detail, note],
    )


def _usage_note(equipment: pd.DataFrame, chosen: Sequence[str] | None) -> _StatusNote | None:
    """사용기준이 HBM·EDP 가 아니어서 가용·후보에서 뺀 설비. 0대면 None.

    공정을 고르면 그 공정만, 고르지 않으면 설비 마스터 전체를 센다 — 호기가 모두 HBM·EDP 가 아닌
    공정은 일정 기준 가용이 없어 「맞대지 못한 공정」에만 남으므로 맞댄 공정으로 좁히면 그 까닭이
    사라진다. 설비 마스터가 검증을 못 넘으면 알리지 않는다(계산 자리가 이미 알린다).
    """
    try:
        excluded = simulation_cache.get_usage_excluded_equipment(equipment)
    except ValueError:
        return None
    detail = usage_exclusion_mark(excluded, processes=chosen)
    if detail is None:
        return None
    return _StatusNote(
        text=detail,
        full=f"{detail} — {USAGE_NOTICE_HELP}",
        content=[detail],
    )


def _manual_note(
    plan: ShorteningPlan, *, scope: Sequence[str], labels: ProcessLabels
) -> _StatusNote | None:
    """입력 비가동(가용설비 현황 › Preference)을 뺀 계획이면 그 출처. 보이는 범위(`scope`) 공정에
    칸이 없으면 None.

    짧은 글은 합 대수 띠(`manual_effect_band` — 「입력 비가동 반영(n칸 · 합 x대 · 가용 넘침
    k칸)」)와 고칠 자리, 전문은 출처의 뜻과 넘친 자리(공정 표시명 · 달 — 그 달 가용보다 커 0 에서
    멈춘 칸)다(설계 규칙 UI-TXT-04 · UI-NTF-02)."""
    band = manual_effect_band(plan.manual_downtime, scope)
    if not band:
        return None
    over = overdrawn_rows(plan.manual_downtime)
    over = over.loc[over["공정"].astype("string").isin(list(scope)).fillna(False).to_numpy()]
    meaning = MANUAL_NOTICE_HELP
    places = ""
    if not over.empty:
        places = ", ".join(
            f"{literal_markdown(labels.label(str(process)))} {month_label(int(month))}"
            for process, month in zip(
                over["공정"].head(_MANUAL_OVER_LIMIT),
                over["생산계획년월"].head(_MANUAL_OVER_LIMIT),
                strict=True,
            )
        )
        more = f" 외 {len(over) - _MANUAL_OVER_LIMIT}칸" if len(over) > _MANUAL_OVER_LIMIT else ""
        # 알림 전문은 마크다운으로 그려진다 — 공정 표시명은 글자 그대로 싣는다
        # (`literal_markdown`).
        meaning = (
            f"{MANUAL_NOTICE_HELP} 가용 넘침(그 달 가용보다 커 0 에서 멈춘 칸): {places}{more}."
        )
    return _StatusNote(
        text=f"{band} — {_MANUAL_FIX}",
        full=f"{_here()} — {band} — {meaning}",
        content=[band, places],
    )


def _report_status_alerts(
    prepared: _Plan | ShorteningStop,
    equipment: pd.DataFrame,
    *,
    revision: tuple[str | None, int | None],
    database_path: str | None = None,
) -> None:
    """상태 알림 넷을 낸다 — 일정 미정(`RS-03`) · 사용기준 밖(`RS-04`) · 입력 비가동 반영 · 가용
    넘침(`RS-05`) · 「진척 보고」 넣기 스냅숏 못 읽음(`RS-08` — `_report_snapshot_alert`).

    자리에는 그리지 않는다 — 건수는 짧은 글, 뜻 · 내역은 전문이 싣는다(2026-11-09 사용자 규칙
    「페이지 상단의 여백이나 문구를 최소화」, 설계 규칙 UI-NTF-02 · UI-TXT-07 · UI-NTF-05 — 문제는
    숨기지 않고 자리를 옮긴다). 앱 전체 회차마다 넷을 모두 부른다(조건이 없거나 멈춘 회차는
    `active=False` — 이벤트 칸 자리 수가 갈래마다 같다).
    """
    if isinstance(prepared, ShorteningStop):
        for code in ("RS-03", "RS-04", "RS-05", REPORT_SNAPSHOT_ALERT):
            alerts.state(code, scope=None, content=None, active=False)
        return
    selected = set(prepared.selected)
    ordered = list(prepared.ordered)
    scope = [process for process in ordered if process in selected] if selected else ordered
    chosen = scope if selected else None
    equipment_id, equipment_no = revision
    equipment_label = f"설비 r{equipment_no}" if equipment_no is not None else "설비 합성 샘플"
    fleet = {"equipment": equipment_id, "processes": sorted(selected) or None}
    fleet_label = equipment_label + (f" · 공정 {len(selected)}개" if selected else " · 공정 전체")
    months = prepared.months
    sim = simulation_scope(
        prepared.context.active_scenario, (months[0], months[-1]) if months else None
    )

    # Static 기준은 역산한 일정 미정 호기를 세지 않는다(`_undated_note`). 기준을 범위에 실어 전환이
    # 앞 줄을 「해소」 가 아니라 「범위 바뀜」 으로 닫는다(`RS-07` 과 같다). 설비 마스터 기준 계획도
    # 흐린 표지용 역산을 들 수 있어 계획의 기준으로 가른다.
    plan = prepared.plan
    reversed_ids = (
        plan.static_schedule.reversed_ids
        if plan.basis == BASIS_STATIC and plan.static_schedule is not None
        else frozenset[str]()
    )
    undated = _undated_note(equipment, chosen, reversed_ids=reversed_ids)
    alerts.state(
        "RS-03",
        scope={**fleet, "basis": plan.basis},
        content=None if undated is None else undated.content,
        active=undated is not None,
        text=None if undated is None else undated.text,
        full=None if undated is None else undated.full,
        scope_label=fleet_label,
        tab=tab_name(EQUIPMENT_MASTER_TAB),
        goto=_FIX_SCREEN,
    )
    usage = _usage_note(equipment, chosen)
    alerts.state(
        "RS-04",
        scope=fleet,
        content=None if usage is None else usage.content,
        active=usage is not None,
        text=None if usage is None else usage.text,
        full=None if usage is None else usage.full,
        scope_label=fleet_label,
    )
    manual = _manual_note(prepared.plan, scope=scope, labels=prepared.labels)
    alerts.state(
        "RS-05",
        scope={**sim.scope, "equipment": equipment_id, "processes": sorted(selected) or None},
        content=None if manual is None else manual.content,
        active=manual is not None,
        text=None if manual is None else manual.text,
        full=None if manual is None else manual.full,
        scope_label=f"{sim.label} · {equipment_label}",
        tab=tab_name(EQUIPMENT_PREFERENCE_TAB),
        goto=_FIX_SCREEN,
    )
    _report_snapshot_alert(database_path)


def _report_snapshot_alert(database_path: str | None) -> None:
    """「진척 보고」 넣기 스냅숏(설비 0037)을 못 읽는 동안 상태 알림 `RS-08` — 통은 스냅숏 없이
    짓는다(`_report_file` — 넣기 주가 「손으로 적음」 으로 내려가고 「지난 주 대비」 는 견주지
    않는다). 단추가 서는 본문은 프래그먼트라 거기서 알리면 갈래마다 이벤트 칸 자리 수가 바뀐다 —
    같은 캐시 경계로 앱 전체 회차에서 한 번 읽어 본다. 기록부터 못 읽으면 단추가 없고 띠가
    알린다(`RS-01`)."""
    message = None
    if database_path is not None:
        try:
            load_shortening_progress_log(database_path)
        except BOOTSTRAP_ERRORS:
            pass
        else:
            try:
                load_shortening_progress_snapshots(database_path)
            except BOOTSTRAP_ERRORS as exc:
                message = bootstrap_error_message(exc)
    alerts.state(
        REPORT_SNAPSHOT_ALERT,
        scope=None,
        content=message,
        active=message is not None,
        text=None if message is None else "넣기 스냅숏을 읽지 못함 — 진척 보고는 기록만으로 지음",
        full=(
            None
            if message is None
            else f"{_here()} — 「이번 주 값 넣기」 로 남긴 화면 호기 표(설비 DB)를 읽지 못해 "
            "「진척 보고」 엑셀을 기록만으로 짓습니다 — 「누적 진척」 의 넣기 주가 「손으로 적음」 "
            f"으로 서고 「지난 주 대비」 는 견주지 않습니다. {message}"
        ),
        detail=message or "",
    )


def _report_unmatched(
    prepared: _Plan | ShorteningStop, *, revision: tuple[str | None, int | None]
) -> None:
    """맞대지 못한 공정은 비교하지 않고 이름만 알린다 — 상태 알림 `RS-02` 와 그 줄의 표(조건의
    내역이라 본문 접힘에 두지 않는다 — 2026-11-05 사용자 요청(검수표), 설계 규칙 UI-TXT-04).

    조용히 빠지면 부족이 이유 없이 작아 보인다. 이름은 **원본**이다 — 설비 마스터·Cut-off 의
    이름을 맞추라는 안내라 표시명을 적으면 마스터에 없는 이름을 찾게 된다(AGENTS 8장, 원본 키를
    확인하는 화면). 맞대는 규칙은 그 칸 머리 풍선이다. 공정 이름 수라 표가 알림에 싣는 끝을 넘을
    일이 없어 본문 자리를 두지 않는다.
    """
    if isinstance(prepared, ShorteningStop):
        alerts.emit(
            [
                alerts.state_note("RS-02", scope=None, content=None, active=False),
                alerts.state_note("RS-07", scope=None, content=None, active=False),
            ]
        )
        return
    report_unmatched_processes(
        prepared.plan,
        active_scenario=prepared.context.active_scenario,
        months=prepared.months,
        revision=revision,
    )


def report_unmatched_processes(
    plan: ShorteningPlan,
    *,
    active_scenario: ActiveScenario,
    months: Sequence[int],
    revision: tuple[str | None, int | None],
) -> None:
    """상태 알림 `RS-02` 와 `RS-07`(Static 역산 상태 — `static_states_note`)을 한 자리에 — 필요 단축
    일정과 Space 「필요 단축」 보기가 같은 계획 · 같은 범위(시뮬레이션 내용 토큰 + 달, 설비 리비전)
    · 같은 내용(이름 목록)으로 낸다. 한쪽에서 본 알림은 다른 쪽에서 다시 뜨지 않는다(AGENTS 9장
    「알림 칸」 — 같은 조건을 두 화면이 보면 같은 코드 · 같은 범위). 두 알림을 한 표지에 실어 이벤트
    칸 자리 수는 전과 같다(한 자리)."""
    sim = simulation_scope(active_scenario, (months[0], months[-1]) if months else None)
    equipment_id, equipment_no = revision
    label = sim.label + (f" · 설비 r{equipment_no}" if equipment_no is not None else "")
    uncut = set(plan.missing_cutoff)
    groups = (
        (UNMATCHED_SCENARIO_ONLY, plan.required_only),
        (UNMATCHED_EQUIPMENT_ONLY, plan.availability_only),
        # Static 기준에서 계산할 달에 Static 가용대수가 없어 계산하지 않은 공정(보드 답 Q13 (가)).
        (UNMATCHED_STATIC_MISSING, plan.static_missing),
    )
    rows = [(group, name) for group, names in groups for name in names]
    frame = pd.DataFrame(rows, columns=["구분", UNMATCHED_NAME_COLUMN])
    if uncut:
        frame["Cut-off"] = [CUTOFF_MISSING if name in uncut else "" for _, name in rows]
    parts = [f"{group} {len(names)}개" for group, names in groups if names]
    if uncut:
        parts.append(f"그 가운데 Cut-off 미기재 {len(uncut)}개")
    unmatched = alerts.state_note(
        "RS-02",
        scope={**sim.scope, "equipment": equipment_id},
        content=[
            sorted(plan.required_only),
            sorted(plan.availability_only),
            sorted(uncut),
            *([sorted(plan.static_missing)] if plan.static_missing else []),
        ],
        active=bool(rows),
        text=f"맞대지 못한 공정 {len(rows)}개 — 비교에서 뺌. 목록: {ALARM_ROW_PLACE}",
        full=(
            f"맞대지 못한 공정을 비교에서 뺐습니다 — {' · '.join(parts)}. 그만큼 부족이 작아 보일 "
            f"수 있습니다. 목록은 {alarm_table_place(UNMATCHED_TITLE)} 이고, 설비 마스터 · "
            "시나리오 · Cut-off 에서 그 이름을 맞춥니다."
        ),
        scope_label=label,
        tables=[
            alert_table(
                frame,
                title=UNMATCHED_TITLE,
                file_name="Capa_Shortening_Unmatched_Processes.csv",
                column_help={
                    UNMATCHED_NAME_COLUMN: (
                        MATCH_RULE_HELP + " 이 이름은 공정 표시명이 아니라 원본 공정명입니다."
                    )
                },
            )
        ],
    )
    alerts.emit(
        [
            unmatched,
            static_states_note(
                plan, active_scenario=active_scenario, months=months, revision=revision
            ),
        ]
    )


def static_states_note(
    plan: ShorteningPlan,
    *,
    active_scenario: ActiveScenario,
    months: Sequence[int],
    revision: tuple[str | None, int | None],
) -> alerts.AlertNote:
    """Static 기준 계획의 새 상태 셋을 한 알림 `RS-07` 로 — Static 대비 호기 부족(공정 · 달 · 대수,
    보드 답 Q10) · Static 마감 지남(오늘로 미룬 호기, Q12) · 남는 호기(Static 을 채우고 남은 호기,
    Q11). 자리에는 그리지 않는다(초안 6장 11, 설계 규칙 UI-NTF-02). 필요 단축 일정과 Space 「필요
    단축」 보기가 같은 범위 · 같은 내용으로 낸다(`RS-02` 와 같은 길 — 이름은 원본 공정명).

    맞댄 공정(`plan.processes`)만 센다. 설비 마스터 기준이거나 셋 다 없으면 `active=False` 다. 알림
    하나(`alerts.AlertNote`)를 돌려준다 — `report_unmatched_processes` 가 `RS-02` 와 한 표지에
    싣는다.
    """
    sim = simulation_scope(active_scenario, (months[0], months[-1]) if months else None)
    equipment_id, equipment_no = revision
    schedule = plan.static_schedule if plan.basis == BASIS_STATIC else None
    rows: list[tuple[str, str, str, str]] = []
    counts = {STATIC_SHORTAGE: 0, STATIC_PAST: 0, STATIC_SPARE: 0}
    if schedule is not None:
        wanted = set(plan.processes)
        for check in schedule.shortages():
            if check.process in wanted:
                counts[STATIC_SHORTAGE] += 1
                rows.append(
                    (
                        STATIC_SHORTAGE,
                        check.process,
                        month_label(check.month),
                        f"{check.shortfall:,.2f}대",
                    )
                )
        for item in schedule.past_assignments():
            if item.process in wanted:
                counts[STATIC_PAST] += 1
                rows.append(
                    (
                        STATIC_PAST,
                        item.process,
                        month_label(item.month),
                        f"{item.unit} 마감 {item.deadline:%Y-%m-%d} → 현재 {item.current:%Y-%m-%d}",
                    )
                )
        for unit in schedule.leftovers:
            if unit.process in wanted:
                counts[STATIC_SPARE] += 1
                rows.append((STATIC_SPARE, unit.process, "", unit.unit))
    parts = []
    if counts[STATIC_SHORTAGE]:
        parts.append(f"{STATIC_SHORTAGE} {counts[STATIC_SHORTAGE]}칸")
    if counts[STATIC_PAST]:
        parts.append(f"{STATIC_PAST} {counts[STATIC_PAST]}대")
    if counts[STATIC_SPARE]:
        parts.append(f"{STATIC_SPARE} {counts[STATIC_SPARE]}대")
    frame = pd.DataFrame(rows, columns=["구분", UNMATCHED_NAME_COLUMN, "월", "내용"])
    return alerts.state_note(
        "RS-07",
        scope={**sim.scope, "equipment": equipment_id, "basis": plan.basis},
        content=rows,
        active=bool(rows),
        text=f"{' · '.join(parts)} — 목록: {ALARM_ROW_PLACE}",
        full=(
            f"{_here()} — Static 기준 현재 일정(Static 월별 가용대수 · Cut-off · Qual 순서로 "
            f"역산)의 상태입니다 — {' · '.join(parts)}. 호기 부족은 Static 을 채울 신규 호기가 "
            "모자란 달이고(그 몫은 단축 · 추가N 으로 이어집니다), 마감 지남은 역산 마감이 오늘보다 "
            "앞이라 현재 일정을 오늘로 미룬 호기, 남는 호기는 Static 을 채우고 남아 현재 일정이 "
            "없는 호기입니다(모자라면 추가N 보다 먼저 씁니다). 목록은 "
            f"{alarm_table_place(STATIC_STATE_TITLE)} 입니다."
        ),
        scope_label=sim.label + (f" · 설비 r{equipment_no}" if equipment_no is not None else ""),
        tables=[
            alert_table(
                frame,
                title=STATIC_STATE_TITLE,
                file_name="Capa_Shortening_Static_States.csv",
                column_help={UNMATCHED_NAME_COLUMN: "공정 표시명이 아니라 원본 공정명입니다."},
            )
        ]
        if rows
        else [],
    )


def _render_downloads(
    keyed: simulation_cache.KeyedShorteningPlan,
    scope: Sequence[str],
    level: float,
    months: Sequence[int],
    *,
    extra: Callable[[], None] | None = None,
    today: date | None = None,
    more: Sequence[CsvFile] = (),
    report: SheetFile | None = None,
) -> None:
    """CSV 줄 — 「내려받기 ▾」 메뉴 하나(`DOWNLOADS_MENU_KEY`) 안에 CSV 세 벌(고른 목표의 호기별
    단축 일정, 다섯 목표를 한 파일로, 고른 목표의 공정 x 월)과 `more`(진척 비교 CSV), 그 아래
    「진척 보고」 엑셀(`report` — 누적 진척을 못 읽으면 없음)이다(2026-11-29 사용자 답 — 설계 규칙
    UI-LAY-11). 기준 값 글은 넘겨받은 계획(`keyed`)의 현재 일정 기준이다 — 진척 비교가 전환과 다른
    기준의 계획을 보일 때도 보이는 숫자와 같은 기준을 적는다.

    `extra` 는 같은 줄 뒤에 세울 것(기준선 저장·지우기 팝오버)이다. `today` 가 있으면 그 줄 오른쪽
    끝에 기준 값 작은 글을 둔다(`_render_basis`) — 본문 맨 위에 따로 줄을 세우지 않는다.

    범위는 셋 다 화면과 같다(조건 카드의 공정, 비우면 맞댄 공정 전체 · 고른 달). 표는 캐시된 결과를
    고르기만 해 만든다 — 다섯 목표가 이미 계산돼 있고 마스터 속성도 결과에 실려 있다. 바이트는
    계획 키에 목표·공정 차례·달을 더한 키로 캐시한다(`get_required_shortening_csvs`) — 목표만 바꾼
    rerun 이 세 표를 다시 만들지 않는다. 숨은 탭은 이 함수까지 오지 않는다.
    """
    span = f"{months[0]}_{months[-1]}" if months else "empty"
    percent = level_percent(level)
    units, all_levels, process_months = simulation_cache.shortening_csvs(
        keyed, float(level), tuple(scope), tuple(int(month) for month in months)
    )
    csvs = (
        CsvFile(
            data=units,
            file_name=edited_file_name(f"required_shortening_units_{percent}pct_{span}.csv"),
            key=_UNITS_CSV_KEY,
            label="호기별 단축 일정 CSV",
        ),
        CsvFile(
            data=all_levels,
            file_name=edited_file_name(f"required_shortening_units_all_levels_{span}.csv"),
            key=_UNITS_ALL_LEVELS_CSV_KEY,
            label="호기별 단축 일정 CSV · 목표 전체",
        ),
        CsvFile(
            data=process_months,
            file_name=edited_file_name(
                f"required_shortening_process_months_{percent}pct_{span}.csv"
            ),
            key=_MONTHS_CSV_KEY,
            label="공정·월 CSV",
        ),
        *more,
    )
    with st.container(horizontal=True, gap="small", vertical_alignment="center"):
        render_download_menu(
            csvs=csvs,
            sheets=() if report is None else (report,),
            menu_key=DOWNLOADS_MENU_KEY,
            compact=False,
        )
        if extra is not None:
            extra()
        if today is not None:
            _render_basis(today, keyed.plan.basis)


def _report_file(
    database_path: str | None,
    today: date,
    labels: ProcessLabels,
    *,
    progress: ProgressPart | None = None,
    progress_key: tuple[object, ...] | None = None,
) -> SheetFile | None:
    """「진척 보고」 엑셀 단추의 재료 — 누적 진척 기록 · 넣기 스냅숏(설비 0036 · 0037)과, 기준선을
    골랐으면 그 진척 비교 · 이행 지연(`progress` — 받은 날의 계획과 견준 값). 받은 날은 계획의
    오늘(`today`)이고 그 ISO 주가 이번 주 · 파일 이름이다(저장하지 않은 기준 정보 · 생산 계획
    고침이 있으면 꼬리 `_unsaved`).

    통은 조건 키로 세션에 몇 벌 기억하고 빗나간 회차에 이 자리에서 짓는다(AGENTS 9장 —
    `sheet_download.remembered_bytes`, 누를 때 짓는 콜러블을 쓰지 않는다). 키는 바이트를 바꾸는 것
    전부다 — 기록 · 목표(저장 시각 · version), 스냅숏(구성 글 · 기록 시각 — 같은 일수의 넣기는 기록
    줄을 쓰지 않고 스냅숏만 갈아 쓴다) · 스냅숏 못 읽음, 받은 날, 공정 표시명 판, 시트 꼴 판, 진척
    비교 쪽(계획 키 · 기준선 · 목표 · 카드 차례 · 머리 줄). 받은 시각(분)은 싣지 않는다 — 회차마다
    다시 짓게 된다. 설비 DB 가 없는 자리(컴포넌트만 띄운 곳)거나 기록을 못 읽으면 None — CSV 는
    그대로 선다(띠가 읽기 오류를 알린다 — `RS-01`). 넣기 스냅숏만 못 읽으면 스냅숏 없이 짓는다(넣기
    주가 「손으로 적음」 으로 서고 「지난 주 대비」 는 견주지 않음 — 두 시트 머리 조건 표지
    `SNAPSHOT_UNREAD_MARK`, 앱 전체 회차는 상태 알림 `RS-08`, `_report_snapshot_alert`).
    """
    if database_path is None:
        return None
    try:
        log = load_shortening_progress_log(database_path)
    except BOOTSTRAP_ERRORS:
        return None
    unread = False
    try:
        snapshots = load_shortening_progress_snapshots(database_path)
    except BOOTSTRAP_ERRORS:
        snapshots, unread = {}, True
    key = (
        REPORT_SCHEMA_VERSION,
        today,
        _log_marks(log),
        _snapshot_marks(snapshots),
        unread,
        labels.version,
        None if progress is None else (progress_key, progress.heading),
    )
    request = ReportRequest(
        today=today,
        log=log,
        snapshots=snapshots,
        label=labels.label,
        progress=progress,
        snapshots_unread=unread,
    )
    return SheetFile(
        data=remembered_bytes(_REPORT_MEMO_KEY, key, partial(shortening_report_workbook, request)),
        file_name=edited_file_name(report_file_name(ProgressWeek.of(today))),
        key=REPORT_XLSX_KEY,
        label=REPORT_LABEL,
    )


def _log_marks(log: ProgressLog) -> tuple[object, ...]:
    """기록 · 최종 목표의 기억 키 몫 — 주마다 (주, 일수, 저장자, 저장 시각)과 목표 version."""
    goal = log.goal
    return (
        tuple(
            (entry.week, entry.days, entry.recorded_by, entry.updated_at) for entry in log.entries
        ),
        (goal.goal, goal.version),
    )


def _snapshot_marks(snapshots: Mapping[ProgressWeek, ProgressSnapshot]) -> tuple[object, ...]:
    """넣기 스냅숏의 기억 키 몫 — 주마다 (주, 구성 글, 기록 시각, 넣은 시각)."""
    return tuple(
        (week, snapshot.draft.digest, snapshot.log_updated_at, snapshot.captured_at)
        for week, snapshot in sorted(snapshots.items())
    )


def _report_heading(
    *,
    level: float,
    basis: str,
    current_basis: str | None,
    scope: Sequence[str],
    selected: bool,
    labels: ProcessLabels,
    months: Sequence[int],
    baseline: ShorteningBaselineSummary,
    equipment_label: str | None,
    marks: Sequence[str],
    caution: ScopeNote | None = None,
) -> tuple[tuple[str, str], ...]:
    """「진척 보고」 진척 비교 · 이행 지연 시트 머리의 화면 조건 줄 — 화면 그대로(목표 · 견준 현재
    일정 기준 · 공정 범위 · 기준선 · 시나리오 · 조회 달 · 설비 시나리오)와, 있으면 기준선과 견줌
    주의(`caution` — 화면 캡션 · 풍선과 같은 `scope_note` 의 글: 조회 달 · 공정 차이 · 필요 시점
    지남 · 이름 바꿈 의심) · 조건 표지(설비 합성 샘플 · 저장하지 않은 설비 편집 · 저장하지 않은
    기준 정보 · 생산 계획 고침). 공정은 표시명이다."""
    compared = basis + (
        f" — 이 기준으로 견줌(전환은 {current_basis})"
        if current_basis is not None and current_basis != basis
        else ""
    )
    names = [labels.label(process) for process in scope]
    shown = " · ".join(names[:_REPORT_NAMES_MAX]) + (
        f" 외 {len(names) - _REPORT_NAMES_MAX}개" if len(names) > _REPORT_NAMES_MAX else ""
    )
    processes = (
        f"고른 공정 {len(names)}개 — {shown}" if selected else f"맞댄 공정 전체 {len(names)}개"
    )
    span = f"{month_label(months[0])}–{month_label(months[-1])}" if months else "—"
    reference = (
        f"{baseline_label(baseline)} · 저장 {baseline.saved_at:%Y-%m-%d %H:%M} · 그날 오늘 "
        f"{baseline.plan_today:%Y-%m-%d} · 조회 {month_label(baseline.start_month)}–"
        f"{month_label(baseline.end_month)}"
    )
    rows = [
        ("목표 확보율", f"{level_percent(level)}%"),
        ("현재 일정 기준", compared),
        ("공정 범위", processes),
        ("기준선", reference),
        *([(SCOPE_NOTE_TITLE, caution.line)] if caution is not None else []),
        ("시나리오", scenario_line() or "—"),
        ("조회 달", span),
        ("설비 시나리오", equipment_label or "—"),
    ]
    flags = [*marks, *([UNSAVED_SCENARIO_MARK] if has_unsaved_scenario_changes() else [])]
    if flags:
        rows.append(("조건 표지", " · ".join(flags)))
    return tuple(rows)


def _save_context(
    plan: ShorteningPlan,
    *,
    today: date,
    context: PageContext,
    database_path: str | None,
    revision: tuple[str | None, int | None],
    refusal: str | None,
    assumption: UpehAssumption | None = None,
    equipment_basis: ShorteningEquipmentBasis | None = None,
) -> BaselineSaveContext | None:
    """「기준선 저장」 이 얼릴 계획과 머리에 남길 출처. 설비 DB 가 없는 자리면 None(단추 없음).

    미저장 시나리오 편집도 거절한다 — 기준선은 모든 사용자가 보는 고칠 수 없는 기록인데 그 편집은 이
    세션에만 있다. UPEH 가정이 켜진 동안도 같은 까닭으로 거절한다(얼리는 것은 공식 계획이지만,
    화면에 가정이 켜진 채 얼리면 무엇을 얼렸는지 헷갈린다). 시나리오 이름표는 세션에서만
    읽는다(없으면 이름 없이 남긴다).
    """
    if database_path is None:
        return None
    if refusal is None and assumption is not None and assumption.active:
        refusal = (
            f"UPEH 가정 {assumption.percent}% 가 켜져 있어 기준선을 저장하지 않습니다 — 조건 "
            "카드의 "
            "「UPEH 가정」을 100% 로 되돌린 뒤 저장하세요. 기준선·진척 비교는 늘 공식 계획입니다."
        )
    if refusal is None and has_unsaved_scenario_changes():
        refusal = (
            "저장하지 않은 시나리오 편집이 있어 기준선을 저장하지 않습니다 — 사이드바에서 "
            "시나리오를 저장하거나 편집을 되돌린 뒤 다시 누르세요."
        )
    label = active_scenario_label()
    return BaselineSaveContext(
        database_path=database_path,
        plan=plan,
        today=today,
        provenance=BaselineProvenance(
            equipment_revision_id=revision[0],
            equipment_revision_no=revision[1],
            reference_version=context.reference_version,
            scenario_id=label.scenario_id if label is not None else None,
            scenario_name=label.scenario_name if label is not None else None,
            scenario_revision_id=label.revision_id if label is not None else None,
            scenario_revision_no=label.revision_no if label is not None else None,
            scenario_content_token=str(context.active_scenario["content_token"]),
            equipment_schedule_revision_ref=(
                equipment_basis.schedule_revision_id if equipment_basis is not None else None
            ),
            equipment_schedule_revision_no=(
                equipment_basis.schedule_revision_no if equipment_basis is not None else None
            ),
            equipment_scenario_name=(
                equipment_basis.scenario_name if equipment_basis is not None else None
            ),
            equipment_release_no=(
                equipment_basis.release_no if equipment_basis is not None else None
            ),
        ),
        refusal=refusal,
    )


def _render_progress(
    keyed: simulation_cache.KeyedShorteningPlan,
    baseline: ShorteningBaseline,
    *,
    level: float,
    months: Sequence[int],
    ordered: Sequence[str],
    scope: Sequence[str],
    selected: bool,
    labels: ProcessLabels,
    save: BaselineSaveContext | None,
    equipment: pd.DataFrame | None = None,
    highlight: ShorteningHighlight | None = None,
    link_details: bool = True,
    equipment_label: str | None = None,
    inactive_floors: frozenset[FloorKey] = frozenset(),
    current_basis: str | None = None,
    database_path: str | None = None,
    report_marks: tuple[str, ...] = (),
) -> None:
    """진척 비교 화면 — 요약 → CSV 줄 → 범위 차이 한 줄 → 공정 진척 보드(기준선 대비·이행 지연) →
    공정 카드(호기마다 두 줄). 카드 링크는 일반 보기와 같다(「공정 Capa 상세에서 근거
    보기」·「도면에서 보기」).

    짝짓기는 계획 키 + 기준선 id + 목표로 캐시한다(`get_shortening_progress`) — 공정 선택만 바꾼
    rerun 은 다시 짝짓지 않는다. 계획·LOB 요약은 그리지 않는다(`비교 안 함` 으로 돌아가면 그대로다).
    이행 지연은 지금 설비 마스터(`equipment` — 계산과 같은 저장본 사본)의 Qual 실적·상태로 낸다.
    """
    key, plan = keyed
    rows = simulation_cache.shortening_progress(keyed, baseline, float(level))
    view = progress_view(rows, ordered=ordered, scope=scope, selected=selected, months=months)
    # 서식은 요약과 한 `st.html` 에 싣는다(`_render_body` 와 같은 까닭 — 이벤트 칸에 쓰지 않는다).
    st.html(
        _style()
        + progress_style()
        + progress_summary_markup(view, baseline, level=level, current_basis=current_basis)
    )

    # 이행 지연 · 담당자는 CSV 줄의 「진척 보고」 도 싣는다 — 줄보다 먼저 센다.
    status = (
        simulation_cache.get_unit_qual_status(equipment)
        if equipment is not None and not equipment.empty
        else pd.DataFrame()
    )
    delayed = delayed_units(view.rows, status, today=plan.today, processes=scope)
    managers = unit_managers(plan.unit_master, status)
    note = scope_note(
        baseline, plan, months, labels, lapsed=view.summary.lapsed, renamed=view.renamed
    )
    part = ProgressPart(
        baseline=baseline.summary,
        rows=view.rows,
        processes=view.csv_processes,
        summary=view.summary,
        delayed=delayed,
        managers=managers,
        heading=_report_heading(
            level=level,
            basis=plan.basis,
            current_basis=current_basis,
            scope=scope,
            selected=selected,
            labels=labels,
            months=months,
            baseline=baseline.summary,
            equipment_label=equipment_label,
            marks=report_marks,
            caution=note,
        ),
    )
    _render_downloads(
        keyed,
        scope,
        level,
        months,
        extra=lambda: render_baseline_controls(save, baseline.summary),
        today=plan.today,
        more=(progress_csv_file(key, baseline, view, level, plan.today),),
        report=_report_file(
            database_path,
            plan.today,
            labels,
            progress=part,
            progress_key=(key, baseline.summary.baseline_id, float(level), view.csv_processes),
        ),
    )
    if note is not None:
        # 표지만 자리에 — 이름 · 까닭은 풍선(설계 규칙 UI-TXT-01 · UI-TXT-04).
        st.caption(note.caption, help=note.detail)
    level_plan = plan.at(level)
    space_floors = (
        shortening_space_floors(
            level_plan,
            plan.unit_master,
            equipment if equipment is not None else pd.DataFrame(),
            inactive=inactive_floors,
        )
        if link_details
        else {}
    )
    detail_numbers = (
        remembered_detail_numbers(key, level_plan, level=level, months=months)
        if link_details
        else None
    )
    order = render_progress_board(
        level_plan,
        view.cards,
        scope=scope,
        labels=labels,
        today=plan.today,
        months=months,
        managers=managers,
        progress_rows=view.rows,
        delayed=delayed,
        collapsible=True,
    )
    if not view.cards and not view.outside:
        st.caption(f"목표 {_percent(level)} 에서 기준선과 지금 모두 단축할 호기가 없습니다.")
    late = {
        str(process): frozenset(str(unit) for unit in units)
        for process, units in (delayed.groupby("공정")["호기"] if not delayed.empty else ())
    }
    for process in _card_order(order, highlight, plan=plan, scope=scope, labels=labels):
        focus = highlight if highlight is not None and highlight.process == process else None
        with st.container(gap="xsmall"):
            st.html(
                progress_card_markup(
                    process,
                    labels.label(process),
                    plan.cutoff_days.get(process),
                    view,
                    today=plan.today,
                    delayed=late.get(process, frozenset()),
                    managers=managers,
                    highlight=highlight_badge(focus) if focus is not None else None,
                )
            )
            if link_details:
                with st.container(horizontal=True, gap="small", vertical_alignment="center"):
                    render_detail_link(
                        level_plan,
                        process,
                        level=level,
                        months=months,
                        equipment=equipment_label,
                        numbers=detail_numbers,
                    )
                    render_space_link(process, floors=space_floors, level=level)
    for process in view.outside:
        st.html(
            progress_card_markup(
                process,
                labels.label(process),
                baseline.cutoff_days.get(process),
                view,
                today=plan.today,
                outside=True,
            )
        )


# ------------------------------------------------------------------ 데이터 고르기


def _ordered_processes(plan: ShorteningPlan, context: PageContext) -> list[str]:
    """맞댄 공정을 확보율 표와 같은 공용 표시순서로. 규칙이 깨져 있으면 이름순이다.

    규칙은 `load_page_context` 가 같은 `RQ_DISPLAY_ORDER` 로 이미 검증·파생해 둔 것
    (`context.display_order`)을 쓴다 — 날표를 넘기면 회차마다 같은 규칙을 다시 준비한다.
    """
    names = list(plan.processes)
    try:
        ordered = apply_display_order(
            pd.DataFrame({"공정": names}),
            context.display_order,
            PAGE_CALCULATION,
            TAB_SECUREMENT,
        )
    except (KeyError, ValueError):
        return names
    return [str(name) for name in ordered["공정"]]


def _short_processes(level_plan: LevelPlan) -> set[str]:
    frame = level_plan.process_months
    if frame.empty:
        return set()
    return {str(name) for name in frame.loc[frame["과부족"].lt(0), "공정"]}


def _thresholds() -> SecurementThresholds:
    """확보·경고·부족 칩의 판정 기준. HOME 과 같은 공용 기준이다(못 읽으면 코드 기본값)."""
    try:
        profile = persistence_cache.load_global_securement_threshold(str(DUCKDB_PATH.resolve()))
    except BOOTSTRAP_ERRORS:
        return SecurementThresholds(DEFAULT_SECURE_THRESHOLD, DEFAULT_WARNING_THRESHOLD)
    return profile.thresholds


def _lob_rows(context: PageContext, months: Sequence[int]) -> _LobRows:
    """Density·Wafer 계획. HOME 과 **같은 캐시 키**로 부른다.

    키의 달은 HOME 과 같은 함수(`past_data.display_month_range`)로 낸다 — 조회기간 ∩ 계산 원천
    범위를 **과거 구간(Past Data) 달까지 넓힌** 범위이고, 과거 구간을 넣을지는 HOME 의 `Past Data
    포함` 토글 값을 그대로 따른다. 그래야 HOME 을 본 뒤에는 다시 계산하지 않는다.

    Wafer 는 HOME `Wafer 계획` 과 같은 셋째 원소다 — HOME 집계 기준(Dummy 계열을 뺀 합, EDP 포함).
    """
    try:
        source = available_month_range(context.reference_tables["RQ_PKG_PLAN"], "RQ_PKG_PLAN")
        include_past = home_toggle(st.session_state, PAST_DATA_TOGGLE_KEY)
        past_months = (
            [
                int(month)
                for month in persistence_cache.load_global_past_data(
                    str(DUCKDB_PATH.resolve())
                ).monthly["생산계획년월"]
            ]
            if include_past
            else []
        )
        display_range = display_month_range(
            (context.selected_start_month, context.selected_end_month), source, past_months
        )
        if display_range.empty:
            return _LobRows({}, {}, "조회기간에 생산계획이 없습니다.")
        home_key = simulation_cache.build_home_simulation_cache_key(
            reference_version=context.reference_version,
            scenario_token=str(context.active_scenario["content_token"]),
            start_month=display_range.start,
            end_month=display_range.end,
            display_order=context.reference_tables["RQ_DISPLAY_ORDER"],
            route_exceptions=context.route_exceptions.declaration,
        )
        density, _, wafer, *_ = simulation_cache.get_home_simulation(
            cache_key=home_key,
            _tables=context.active_scenario["tables"],
            _display_order=context.reference_tables["RQ_DISPLAY_ORDER"],
            _reference_tables=context.reference_tables,
        )
    except BOOTSTRAP_ERRORS as exc:
        return _LobRows({}, {}, str(exc))
    wanted = set(months)
    return _LobRows(
        density=_month_values(density, "부하량", wanted),
        wafer=_month_values(wafer, "Wafer 부하량", wanted),
    )


def _month_values(frame: pd.DataFrame, column: str, wanted: set[int]) -> dict[int, float]:
    if frame.empty or column not in frame.columns:
        return {}
    values: dict[int, float] = {}
    for month, value in zip(frame["생산계획년월"], frame[column], strict=True):
        if pd.notna(month) and int(month) in wanted and pd.notna(value):
            values[int(month)] = float(value)
    return values


# ------------------------------------------------------------------ 글자 모양


def _percent(level: float) -> str:
    return f"{round(level * 100)}%"


def _signed(value: float) -> str:
    return ("+" if value >= 0 else "−") + f"{abs(value):,.2f}"


def _whole(value: object) -> int | None:
    """표 칸의 정수. 빈칸(`pd.NA`·NaN·None)이면 None 이다."""
    number = pd.to_numeric(pd.Series([value], dtype="object"), errors="coerce").iloc[0]
    return None if pd.isna(number) else int(number)


def _escape(text: object) -> str:
    return html.escape(str(text))


def _status_color(rate: float, month: int, thresholds: SecurementThresholds) -> str:
    # 상태 → 색 짝은 함수 안에서 만든다. 모듈 상수로 두면 처음 임포트한 순간의 팔레트가 굳는다.
    return {
        "secure": tokens.STATUS_SECURE,
        "warning": tokens.STATUS_WARNING,
        "shortage": tokens.STATUS_SHORTAGE,
    }[thresholds.status(rate, month)]


def _rate_chip(rate: float, month: int, thresholds: SecurementThresholds) -> str:
    if pd.isna(rate):
        return '<span class="shk-muted">—</span>'
    color = _status_color(rate, month, thresholds)
    return (
        f'<span class="shk-chip {FIGURE_CLASS}" style="background:{color}">'
        f"{round(rate * 100):,}%</span>"
    )


def _style() -> str:
    """이 탭의 서식. 색은 지금 테마의 토큰이라 실행마다 만든다."""
    display = tokens.FONT_FAMILY_DISPLAY
    return f"""
<style>
.shk-kpis {{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}}
.shk-kpi {{background:{tokens.SURFACE};border:1px solid {tokens.BORDER};border-radius:10px;
  padding:14px 16px;display:flex;flex-direction:column;gap:4px;color:{tokens.TEXT}}}
.shk-kpi-label {{font-size:12px;color:{tokens.TEXT_MUTED}}}
.shk-kpi-value {{font-family:{display};font-weight:800;font-size:28px;line-height:1.15;
  font-variant-numeric:tabular-nums}}
.shk-kpi-note {{font-size:11.5px;color:{tokens.TEXT_MUTED}}}
.shk-kpis > .shk-kpi {{padding:10px 16px;gap:2px}}
.shk-panel {{background:{tokens.SURFACE};border:1px solid {tokens.BORDER};border-radius:10px;
  padding:14px 18px;display:flex;flex-direction:column;gap:10px;color:{tokens.TEXT}}}
.shk-title {{display:flex;align-items:center;gap:10px;font-size:17px;font-weight:700;
  font-family:{display}}}
.shk-title::before {{content:"";width:4px;height:18px;border-radius:2px;background:{tokens.ACCENT}}}
.shk-scroll {{overflow-x:auto}}
.shk-grid {{display:grid;font-size:13px;font-variant-numeric:tabular-nums}}
.shk-grid > div {{padding:6px 4px;border-top:1px solid {tokens.BORDER};text-align:center;
  display:flex;flex-direction:column;align-items:center;justify-content:center;gap:1px}}
.shk-grid > div.shk-head {{border-top:none;background:{tokens.SURFACE_CLASSIFICATION};
  font-family:{display};font-weight:700}}
.shk-grid > div.shk-row {{align-items:flex-start;text-align:left;font-weight:600}}
.shk-grid > div.shk-row-muted {{align-items:flex-start;text-align:left;color:{tokens.TEXT_MUTED}}}
.shk-grid > div.shk-row, .shk-grid > div.shk-row-muted {{position:sticky;left:0;z-index:1;
  background:{tokens.SURFACE};box-shadow:1px 0 0 {tokens.BORDER}}}
.shk-grid > div.shk-head.shk-row-muted {{background:{tokens.SURFACE_CLASSIFICATION}}}
.shk-num {{font-family:{display};font-weight:700;font-size:14px}}
.shk-sub {{font-size:10.5px;color:{tokens.TEXT_MUTED};white-space:nowrap}}
.shk-bn-name {{max-width:100%;overflow:hidden;text-overflow:ellipsis}}
.shk-lob-error {{white-space:normal;overflow-wrap:anywhere}}
.shk-muted {{color:{tokens.TEXT_MUTED}}}
.shk-chip {{font-weight:700;font-size:12.5px;padding:2px 8px;border-radius:999px;
  color:{tokens.TEXT};font-variant-numeric:tabular-nums}}
.shk-short {{background:{tokens.STATUS_SHORTAGE};color:{tokens.TEXT};border-radius:6px;
  padding:0 6px}}
.shk-card {{background:{tokens.SURFACE};border:1px solid {tokens.BORDER};border-radius:12px;
  overflow:hidden;display:flex;flex-direction:column;color:{tokens.TEXT}}}
.shk-card-head {{display:flex;align-items:center;justify-content:space-between;gap:12px;
  padding:12px 18px;background:{tokens.SURFACE_CLASSIFICATION};border-bottom:1px solid
  {tokens.BORDER};flex-wrap:wrap}}
.shk-card-name {{font-family:{display};font-weight:800;font-size:20px;margin-right:10px}}
.shk-card-cutoff {{font-size:12px;color:{tokens.TEXT_MUTED}}}
.shk-badge {{font-size:12.5px;font-weight:700;border-radius:999px;padding:4px 12px;
  color:{tokens.TEXT}}}
.shk-card-body {{margin:0 18px;padding:8px 0 4px}}
.shk-units {{padding:10px 18px 16px;display:flex;flex-direction:column;gap:6px;
  container:{UNITS_CONTAINER} / inline-size}}
.shk-unit {{display:grid;grid-template-columns:{_UNIT_NAME_PX}px minmax({_TRACK_MIN_PX}px,1fr)
  {_UNIT_RESULT_PX}px;align-items:center;gap:10px;background:{tokens.SURFACE_SUBTLE};
  border:1px solid {tokens.BORDER};border-radius:8px;padding:3px 10px}}
.shk-unit-axis {{background:none;border:none;padding:0 10px}}
.shk-unit-label {{display:flex;align-items:baseline;gap:8px;min-width:0;white-space:nowrap;
  position:sticky;left:0;z-index:1;background:{tokens.SURFACE_SUBTLE}}}
@container {UNITS_CONTAINER} (width < {_UNIT_STICKY_MIN_PX}px) {{
  .shk-unit-label {{position:static}}}}
.shk-unit-name {{font-weight:700;font-size:13.5px;{UNIT_NAME_STYLE};min-width:0}}
.shk-unit-dates {{flex:none;font-size:13px;color:{tokens.TEXT};white-space:nowrap;
  font-variant-numeric:tabular-nums}}
.shk-unit-dates .shk-muted {{font-size:12px}}
.shk-track {{position:relative;height:{_TRACK_HEIGHT_PX}px}}
.shk-axis {{position:relative;height:16px;font-size:10.5px;color:{tokens.TEXT_MUTED}}}
.shk-grid-line {{position:absolute;top:0;bottom:0;width:1px;background:{tokens.BORDER}}}
.shk-today {{position:absolute;top:0;bottom:0;width:0;border-left:1px dashed {tokens.TEXT_MUTED}}}
.shk-result {{display:flex;justify-content:flex-end;align-items:center;white-space:nowrap}}
.shk-cut {{font-family:{display};font-weight:800;font-size:16px;line-height:1.2;
  color:{tokens.ACCENT}}}
.shk-new {{font-weight:700;font-size:12.5px;border-radius:999px;
  padding:1px 10px;background:{tokens.STATUS_SHORTAGE};color:{tokens.TEXT}}}
.shk-empty {{font-size:12.5px;color:{tokens.TEXT_MUTED};padding:6px 2px}}
</style>
"""


# ------------------------------------------------------------------ KPI


def _kpi_markup(level_plan: LevelPlan, scope: Sequence[str], short: set[str]) -> str:
    """요약 카드 넷 — 라벨과 값만 선다. 카드마다의 뜻(목표 기준 · 고른/맞댄 공정 중 · 당기는
    차례 · 추가N)은 Guide 「단축 계획」 의 화면 줄이 말한다(설계 규칙 UI-TXT-01 · UI-TXT-02)."""
    units = level_plan.units.loc[level_plan.units["공정"].isin(list(scope))]
    moved = units.loc[units["구분"].ne(KIND_NEW)]
    new = units.loc[units["구분"].eq(KIND_NEW)]
    days = pd.to_numeric(moved["단축일수"], errors="coerce")
    longest = int(days.max()) if not days.dropna().empty else 0
    short_count = sum(1 for process in scope if process in short)
    tiles = (
        ("부족 공정", f"{short_count} / {len(scope)}"),
        ("단축 대상 호기", f"{len(moved)}대"),
        ("최대 단축", f"{longest}일"),
        ("신규 필요", f"{len(new)}대"),
    )
    cells = "".join(
        f'<div class="shk-kpi"><span class="shk-kpi-label">{_escape(label)}</span>'
        f'<span class="shk-kpi-value">{_escape(value)}</span></div>'
        for label, value in tiles
    )
    return f'<div class="shk-kpis" role="group" aria-label="필요 단축 일정 요약">{cells}</div>'


# ------------------------------------------------------------------ LOB 요약


def _grid_style(months: Sequence[int]) -> str:
    count = max(len(months), 1)
    return (
        f"grid-template-columns:{_LABEL_COLUMN_PX}px repeat({count},"
        f"minmax({_MONTH_COLUMN_MIN_PX}px,1fr));"
        f"min-width:{_LABEL_COLUMN_PX + count * _MONTH_COLUMN_MIN_PX}px"
    )


def _month_header(months: Sequence[int], first: str = "월") -> str:
    head = f'<div class="shk-head shk-row-muted">{_escape(first)}</div>'
    return head + "".join(f'<div class="shk-head">{month_label(month)}</div>' for month in months)


def _bottlenecks(
    frame: pd.DataFrame, months: Sequence[int], column: str
) -> dict[int, tuple[float, str]]:
    """달마다 B/N — 소요대수가 있는 공정 가운데 `column ÷ 소요대수` 가 가장 낮은 공정과 그 값.

    모든 달을 한 번에 고른다(달마다 표를 거르지 않는다). 고르는 규칙은 numpy `argmin` 이다: 값이
    같으면 앞 행, 값이 NaN 인 행이 있으면 그 달의 첫 NaN 행이다. 소요대수가 0 이하인 행은 보지
    않고, 그런 행만 있는 달은 결과에 없다.
    """
    rows = frame.loc[frame["생산계획년월"].isin(list(months)) & frame["소요대수"].gt(0)]
    if rows.empty:
        return {}
    rates = (rows[column] / rows["소요대수"]).to_numpy(dtype="float64")
    ranked = pd.DataFrame(
        {
            "month": rows["생산계획년월"].to_numpy(),
            "unset": ~pd.isna(rates),  # NaN 이 먼저(False < True)
            "rate": rates,
            "position": range(len(rows)),
            "process": rows["공정"].to_numpy(),
        }
    ).sort_values(["month", "unset", "rate", "position"], na_position="first")
    first = ranked.drop_duplicates("month", keep="first")
    return {
        int(month): (float(rate), str(process))
        for month, rate, process in zip(
            first["month"], first["rate"], first["process"], strict=True
        )
    }


def _lob_markup(
    months: Sequence[int],
    lob: _LobRows,
    level_plan: LevelPlan,
    scope: Sequence[str],
    thresholds: SecurementThresholds,
    labels: ProcessLabels,
) -> str:
    """계획 두 줄과 일정 기준 B/N 두 줄. B/N 아래 공정 이름은 공정 표시명이다."""
    frame = level_plan.process_months.loc[level_plan.process_months["공정"].isin(list(scope))]
    rows = [_month_header(months)]
    rows.append('<div class="shk-row-muted">Density (억Gb)</div>')
    rows.extend(
        f'<div><span class="shk-num">{lob.density[month]:,.2f}</span></div>'
        if month in lob.density
        else '<div><span class="shk-muted">—</span></div>'
        for month in months
    )
    rows.append('<div class="shk-row-muted">Wafer 계획</div>')
    rows.extend(
        f'<div><span class="shk-num">{lob.wafer[month] / 1_000:,.0f}K</span></div>'
        if month in lob.wafer
        else '<div><span class="shk-muted">—</span></div>'
        for month in months
    )
    for label, column in (
        ("일정 기준 B/N 확보율 현재", "가용대수"),
        ("일정 기준 B/N 확보율 단축 후", "단축후가용대수"),
    ):
        rows.append(f'<div class="shk-row-muted">{label}</div>')
        bottlenecks = _bottlenecks(frame, months, column)
        for month in months:
            found = bottlenecks.get(int(month))
            if found is None:
                rows.append('<div><span class="shk-muted">—</span></div>')
                continue
            rate, process = found
            name = _escape(labels.label(process))
            # 이름은 달 칸 폭에서 말줄임으로 끝난다 — 넘으면 옆 달 이름과 포개진다(전체는 풍선).
            rows.append(
                f"<div>{_rate_chip(rate, month, thresholds)}"
                f'<span class="shk-sub shk-bn-name" title="{name}">{name}</span></div>'
            )
    # 까닭 글은 길 수 있어 줄을 바꾼다 — 한 줄이면 상자 오른쪽 밖으로 나간다.
    error = (
        f'<div class="shk-sub shk-lob-error">계획 값을 읽지 못했습니다 — {_escape(lob.error)}</div>'
        if lob.error
        else ""
    )
    return (
        '<section class="shk-panel" aria-label="계획 · LOB 요약">'
        '<div class="shk-title" role="heading" aria-level="2">계획 · LOB 요약</div>'
        f'<div class="shk-scroll"><div class="shk-grid" style="{_grid_style(months)}">'
        + "".join(rows)
        + f"</div></div>{error}</section>"
    )


# ------------------------------------------------------------------ 공정 카드


def _card_markup(
    process: str,
    display_name: str,
    cutoff_days: int,
    level_plan: LevelPlan,
    months: Sequence[int],
    level: float,
    thresholds: SecurementThresholds,
    today: date,
    *,
    highlight: str | None = None,
    managers: Mapping[str, str] | None = None,
    other_dates: Mapping[str, date] | None = None,
    basis: str = BASIS_MASTER,
) -> str:
    """공정 카드 하나. 고르기는 원본 `process` 로, 제목·`aria-label` 은 `display_name`(공정
    표시명)으로 한다 — 표시명이 원본과 다르면 제목 풍선에 원본을 남긴다(CSV `공정` 칸은 원본이다).
    `highlight` 는 강조 공정 배지 글(머리 오른쪽 배지 뒤에 붙이고 테두리를 강조색으로), `managers`
    는 호기 → 담당자(호기 줄 풍선).
    """
    frame = level_plan.process_months
    rows = frame.loc[frame["공정"].eq(process) & frame["생산계획년월"].isin(list(months))]
    by_month = {
        int(str(row["생산계획년월"])): {str(key): value for key, value in row.items()}
        for row in rows.to_dict("records")
    }
    units = level_plan.units.loc[level_plan.units["공정"].eq(process)]
    moved = units.loc[units["구분"].ne(KIND_NEW)]
    new = units.loc[units["구분"].eq(KIND_NEW)]
    worst = min((float(row["과부족"]) for row in by_month.values()), default=0.0)
    if worst < 0:
        badge = (
            f'<span class="shk-badge" style="background:{tokens.STATUS_SHORTAGE}">'
            f"최대 부족 {abs(worst):,.2f}대 · 단축 {len(moved)}대 · 신규 {len(new)}대</span>"
        )
    else:
        badge = (
            f'<span class="shk-badge" style="background:{tokens.STATUS_SECURE}">목표 충족</span>'
        )
    if highlight is not None:
        badge = (
            '<span style="display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end">'
            + badge
            + f'<span class="shk-badge" style="background:{tokens.SURFACE_SUBTLE}">'
            + f"{_escape(highlight)}</span></span>"
        )
    table = _card_table(by_month, months, level, thresholds)
    timeline = _units_markup(
        units,
        months,
        today=today,
        short=worst < 0,
        managers=managers,
        other_dates=other_dates,
        basis=basis,
    )
    name = _escape(display_name)
    original = f' title="원본 공정명 {_escape(process)}"' if display_name != process else ""
    return (
        f'<section class="shk-card" aria-label="{name}"{_focus_attributes(highlight)}>'
        '<div class="shk-card-head"><div>'
        f'<span class="shk-card-name"{original}>{name}</span>'
        f'<span class="shk-card-cutoff">Cut-off {cutoff_days}일</span></div>{badge}</div>'
        f'<div class="shk-card-body shk-scroll">{table}</div>{timeline}</section>'
    )


def _focus_attributes(highlight: str | None) -> str:
    """강조 카드의 속성 — 테두리를 강조색 두 줄 굵기로. 강조가 아니면 빈 글.

    클래스는 그대로 `shk-card` 다(화면 확인·시험이 카드를 그 글자로 찾는다).
    """
    if highlight is None:
        return ""
    return f' data-highlight="{_escape(highlight)}" style="border:2px solid {tokens.ACCENT}"'


def _card_table(
    by_month: dict[int, dict[str, object]],
    months: Sequence[int],
    level: float,
    thresholds: SecurementThresholds,
) -> str:
    cells = [_month_header(months, first="")]
    cells.append('<div class="shk-row">가용대수</div>')
    for month in months:
        row = by_month.get(month)
        if row is None:
            cells.append('<div><span class="shk-muted">—</span></div>')
            continue
        before, after = float(str(row["가용대수"])), float(str(row["단축후가용대수"]))
        sub = f"→ {after:,.2f}" if round(after - before, 6) != 0 else ""
        cells.append(
            f'<div><span class="shk-num">{before:,.2f}</span>'
            f'<span class="shk-sub">{sub}</span></div>'
        )
    cells.append('<div class="shk-row">소요대수</div>')
    for month in months:
        row = by_month.get(month)
        value = "—" if row is None else f"{float(str(row['소요대수'])):,.2f}"
        cells.append(f'<div><span class="shk-num">{value}</span></div>')
    cells.append('<div class="shk-row">확보율</div>')
    for month in months:
        row = by_month.get(month)
        rate = float("nan") if row is None else float(str(row["확보율"]))
        cells.append(f"<div>{_rate_chip(rate, month, thresholds)}</div>")
    cells.append(f'<div class="shk-row">과부족 (목표 {_percent(level)})</div>')
    # 상태 글 줄이 하나라도 서면 부족 칸마다 그 줄 자리를 둔다 — 칸은 세로 가운데 맞춤이라 줄 수가
    # 갈리면 같은 줄 부족 칩(큰 숫자)의 높이가 어긋난다.
    status_line = any(
        float(str(row["과부족"])) < 0 and str(row["상태"]) in _STATUS_NOTES
        for row in (by_month.get(month) for month in months)
        if row is not None
    )
    for month in months:
        row = by_month.get(month)
        if row is None:
            cells.append('<div><span class="shk-muted">—</span></div>')
            continue
        gap, after_gap = float(str(row["과부족"])), float(str(row["단축후과부족"]))
        status = str(row["상태"])
        if gap < 0:
            # 단축 후 값과 상태 글은 따로 한 줄씩이다 — 한 줄로 이으면 `nowrap` 이라 달 칸을 넘어
            # 옆 달에 얹힌다.
            notes = [f'<span class="shk-sub">→ {_escape(_signed(after_gap))}</span>']
            if status in _STATUS_NOTES:
                notes.append(f'<span class="shk-sub">{_escape(_STATUS_NOTES[status])}</span>')
            elif status_line:
                notes.append('<span class="shk-sub" aria-hidden="true">&nbsp;</span>')
            cells.append(
                f'<div title="{_escape(status)}"><span class="shk-num shk-short">'
                f"{_signed(gap)}</span>" + "".join(notes) + "</div>"
            )
        else:
            cells.append(f'<div><span class="shk-num">{_signed(gap)}</span></div>')
    return f'<div class="shk-grid" style="{_grid_style(months)}">{"".join(cells)}</div>'


def other_basis_dates(plan: ShorteningPlan) -> dict[str, date]:
    """호기마다 **고르지 않은 기준**의 현재 일정 — 호기 줄의 흐린 표지(○, 보드 답 Static-0 메모).

    Static 기준 계획이면 설비 마스터 Qual일정, 설비 마스터 기준 계획이면 Static 역산 일정이다(계획에
    붙은 역산 — `shortening_source.load_official_shortening`). 역산이 없으면(Static 가용대수를 못
    읽음) 빈 사전 — 흐린 표지만 빠진다."""
    schedule = plan.static_schedule
    if schedule is None:
        return {}
    return schedule.master_current() if plan.basis == BASIS_STATIC else schedule.static_current()


def _units_markup(
    units: pd.DataFrame,
    months: Sequence[int],
    *,
    today: date,
    short: bool,
    managers: Mapping[str, str] | None = None,
    other_dates: Mapping[str, date] | None = None,
    basis: str = BASIS_MASTER,
) -> str:
    if not months:
        return ""
    axis = _axis(months)
    lines = _grid_lines(months, axis)
    today_mark = (
        f'<span class="shk-today" title="오늘" style="left:{_position(today, axis):.3f}%"></span>'
        if axis[0] <= today < axis[1]
        else ""
    )
    # 표지(● ◀ ○ ◌)의 뜻은 줄 위 범례 글로 두지 않고 Guide 「단축 계획」 의 호기 줄 표지 목록이
    # 말한다(설계 규칙 UI-TXT-01 · UI-TXT-02). 날짜 · 기여는 줄 풍선이다.
    if units.empty:
        message = (
            "부족한 달이 모두 지난 구간이라 당길 수 있는 호기가 없습니다."
            if short
            else "이 목표에서는 부족한 달이 없어 단축할 호기가 없습니다."
        )
        return f'<div class="shk-units"><div class="shk-empty">{message}</div></div>'
    # 달이 많으면 이름은 건너뛰며 적는다(격자선은 달마다 그대로). 글자가 서로 겹치지 않게 열둘 남짓.
    step = max(1, -(-len(months) // _MAX_AXIS_LABELS))
    labels = "".join(
        f'<span style="position:absolute;left:{_position(date(m // 100, m % 100, 1), axis):.3f}%;'
        f'padding-left:3px">{month_label(m)}</span>'
        for m in months[::step]
    )
    rows = [
        '<div class="shk-unit shk-unit-axis" aria-hidden="true"><span></span>'
        f'<div class="shk-axis">{labels}</div><span></span></div>'
    ]
    for row in units.to_dict("records"):
        rows.append(
            _unit_row(
                {str(k): v for k, v in row.items()},
                axis,
                lines + today_mark,
                today=today,
                manager=(managers or {}).get(str(row["호기"])),
                other=(other_dates or {}).get(str(row["호기"])),
                basis=basis,
            )
        )
    return (
        f'<div class="shk-units"><div class="shk-scroll"><div style="min-width:'
        f"{_UNIT_NAME_PX + _TRACK_MIN_PX + _UNIT_RESULT_PX + 60}px;display:flex;"
        f'flex-direction:column;gap:4px">{"".join(rows)}</div></div></div>'
    )


def _unit_row(
    row: dict[str, object],
    axis: tuple[date, date],
    lines: str,
    *,
    today: date,
    manager: str | None = None,
    other: date | None = None,
    basis: str = BASIS_MASTER,
) -> str:
    """호기 하나를 **한 줄**로 — 이름과 「현재 MM.DD → 단축 MM.DD」, 타임라인, 「−N일」.

    가상 호기 「추가N」은 이름과 「필요 MM.DD」, 타임라인, 「신규」 다(2026-10-07 사용자 요청).
    Static 기준의 남는 호기(현재 일정 없이 당긴 이름 있는 호기 — 보드 답 Q11 (가))는 이름과 「필요
    MM.DD」, 「남는 호기」 다. 고르지 않은 기준의 일정(`other`)은 흐린 ○ 로만 함께 그린다(보드 답
    Static-0 — 당길 몫 ◀ 은 고른 기준에서만). 기여 시작일·늘어난 환산대수·모듈 수·해소 기여
    월·담당자(설비 마스터)는 줄에서 걷고 줄의 풍선(`title`)에 연도까지 남긴다 — CSV 는 모든 칸을
    그대로 낸다.
    """
    name = _escape(row["호기"])
    target = row["목표 Qual"]
    assert isinstance(target, date)
    start = target + timedelta(days=1)
    gain = f"+{float(str(row['늘어난 환산대수'])):,.2f}대"
    modules = _whole(row["모듈 수"]) or 1
    left = _position(target, axis)
    center = _TRACK_CENTER_PX
    details = [str(row["호기"])]
    original = row["기존 Qual"]
    if row["구분"] == KIND_NEW or not isinstance(original, date):
        spare = row["구분"] != KIND_NEW
        dates = f'<span class="shk-muted">필요</span> {_month_day(target, today=today)}'
        details.append(
            f"{'남는 호기 — 현재 일정 없음 · ' if spare else '신규 '}필요 Qual {target:%Y-%m-%d}"
        )
        # 부족 면색을 채우고 점선 테두리는 글자색이다 — 어두운 테마의 부족색(`STATUS_SHORTAGE`)은
        # 선으로만 그리면 바탕에 묻힌다(2026-10-07 브라우저 확인).
        marks = (
            f'<span style="position:absolute;top:{center - 8:g}px;left:calc({left:.3f}% - 8px);'
            f"width:16px;height:16px;border-radius:50%;border:2px dashed {tokens.TEXT};"
            f'background:{tokens.STATUS_SHORTAGE};box-sizing:border-box"></span>'
        )
        result = f'<span class="shk-new">{"남는 호기" if spare else "신규"}</span>'
    else:
        right = _position(original, axis)
        cut = _whole(row["단축일수"]) or 0
        dates = (
            f'<span class="shk-muted">현재</span> {_month_day(original, today=today)} → '
            f'<span class="shk-muted">단축</span> {_month_day(target, today=today)}'
        )
        details += [
            f"현재 Qual {original:%Y-%m-%d} → 목표 Qual {target:%Y-%m-%d}",
            f"−{cut}일",
        ]
        marks = (
            f'<span style="position:absolute;top:{center - 1.5:g}px;height:3px;border-radius:2px;'
            f'background:{tokens.ACCENT};left:{left:.3f}%;width:{max(right - left, 0):.3f}%">'
            "</span>"
            f'<span style="position:absolute;top:{center - 6:g}px;left:calc({left:.3f}% - 2px);'
            "width:0;height:0;border-top:6px solid transparent;border-bottom:6px solid "
            f'transparent;border-right:10px solid {tokens.ACCENT}"></span>'
            f'<span style="position:absolute;top:{center - 6.5:g}px;left:calc({right:.3f}% - 6px);'
            f"width:13px;height:13px;border-radius:50%;background:{tokens.TEXT_MUTED};"
            f'border:2px solid {tokens.SURFACE_SUBTLE};box-sizing:border-box"></span>'
        )
        result = f'<span class="shk-cut">−{cut}일</span>'
    if other is not None:
        details.append(f"{other_mark_label(basis)} {other:%Y-%m-%d}")
        if axis[0] <= other < axis[1]:
            # 고르지 않은 기준의 일정 — 속이 빈 흐린 원(표지 위에 겹쳐도 가리지 않게 맨 아래).
            marks = (
                f'<span class="shk-other" aria-hidden="true" style="position:absolute;'
                f"top:{center - 6:g}px;left:calc({_position(other, axis):.3f}% - 6px);width:12px;"
                f"height:12px;border-radius:50%;border:2px solid {tokens.TEXT_MUTED};"
                'background:transparent;box-sizing:border-box;opacity:0.45"></span>'
            ) + marks
    details += [
        f"기여 시작 {start:%Y-%m-%d}",
        f"늘어난 환산대수 {gain}",
        *([f"모듈 {modules}"] if modules > 1 else []),
        f"해소 기여 월 {row['해소 기여 월'] or '-'}",
        *([f"담당자 {manager}"] if manager else []),
    ]
    return (
        f'<div class="shk-unit" title="{_escape(" · ".join(details))}">'
        f'<div class="shk-unit-label">{unit_name(name)}'
        f'<span class="shk-unit-dates">{dates}</span></div>'
        f'<div class="shk-track">{lines}{marks}</div>'
        f'<div class="shk-result">{result}</div></div>'
    )
