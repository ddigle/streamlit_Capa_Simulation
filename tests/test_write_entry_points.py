# Purpose: 화면 · 새 서버 창구의 저장소 쓰기마다 두 번 누름 거름을 장부로 묶고 겹친 저장을 잰다.

"""화면 쓰기 장부와 겹친 저장(2026-10-26 쓰기 단추 세대 정리).

**장부** — 화면 모듈(`app.py`·`app_pages/`·`components/`)과 새 서버 쓰기 창구(`api/`)가 부르는
저장소 쓰기를 (파일, 바깥 함수, 쓰기 이름)마다 그 쓰기가 빠른 두 번 누름을 무엇으로 거르는지 하나로
적는다. 쓰기 이름은 저장소 클래스에서 쓰기 트랜잭션(`_write_transaction`)을 여는 메서드와, 화면 밖
모듈에서 그것을 부르는 공개 함수다. 장부에 없는 쓰기 호출이 생기면 실패한다 — 새 쓰기마다 한 줄을
요구하는 일부러 둔 마찰이다. 세대 대조 없이 덧붙이기만 하는 쓰기가 남지 않게 한다(AGENTS 9장 「쓰기
콜백은 빠른 두 번 누름을 거른다」). 새 서버 창구는 세션 · 회차가 없어 세대 거름 대신 요청 열쇠 ·
본문 지문으로 거르거나(`SAME_KEY` · `KEY_AND_TEXT` · `SAME_BODY` — 시험이 그 거름을 지나는지 본다)
저장소 · 처리기의 대조로 받는다. 창구 함수는 화면 쪽이라 쓰기 이름(감싼 공개 함수)으로 세지 않는다 —
세면 `publish` · `clone` · `restore` 같은 짧은 창구 이름이 쓰기 이름이 되어 화면의 모든 같은 이름
부름이 쓰기가 된다.

**겹친 저장** — 스피너 도는 저장 중 둘째 누름이 닿으면 Streamlit 은 돌던 회차에 멈춤을 걸고 둘째
회차를 세운다. 첫 회차는 쓰기를 마친 뒤 다음 세션 칸 접근에서 끊겨 알림·세대 올리기를 하지
못하고, 둘째 회차는 같은 세대·같은 입력으로 다시 쓴다 — 같은 리비전이 두 건 서거나, 같은 이름이라
거절되어 방금 한 저장 자리에 오류가 섰다. 여기서는 쓰기가 끝나는 순간 그 회차에 멈춤을 걸고
(`_SecondPress`) 누른 화면의 위젯 값을 그대로 한 번 더 보낸다(`AppTest._run(widget_state=...)`).
옛 코드는 둘째 회차가 다시 썼고, 지금은 한 번만 쓰고 성공 알림이 하나 선다.
"""

from __future__ import annotations

import ast
import warnings
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pandas as pd
import pytest
import streamlit as st
from alert_marks import place_errors, successes
from streamlit.runtime.scriptrunner_utils.script_run_context import get_script_run_ctx
from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import Button
from test_all_pages_render import _page_script
from test_duckdb_repository import _metadata, _reference_tables
from test_equipment_scenario_repository import _seeded
from test_required_shortening_tab import _run as _run_shortening_page
from test_scenario_sidebar import TEST_SCRIPT as SIDEBAR_SCRIPT
from test_scenario_sidebar import FakeRepository, _open_save, sidebar_replacements
from test_shortening_progress_tab import _name_input, _notices, _save_button, _saved_database
from test_standard_target_capa_page import TEST_SCRIPT as STANDARD_TARGET_SCRIPT

import capa_simulation.components.scenario_status as scenario_status
from capa_simulation.components.equipment_scenario_management import (
    CLONE_BUTTON_KEY,
    CLONE_NAME_KEY,
    GENERATION_KEY,
)
from capa_simulation.components.scenario_management import (
    CLONE_FORM_GENERATION_KEY,
    CLONE_MODE,
    MODE_KEY,
)
from capa_simulation.components.shortening_progress_panel import (
    _BASELINE_FORM_GENERATION_KEY,
)
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.persistence.models import ScenarioPreset, ScenarioSnapshot
from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.services.scenario_transform import MONTHLY_TABLES

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "capa_simulation"

# ------------------------------------------------------------------ 장부

WRITE_ONCE = "write_once — 그린 회차의 세대·입력 지문마다 한 번"
VERSION_CHECK = "버전 대조 — 편집 시작에 본 version·이름·지문·차례와 견줘 다르면 거부(T3)"
SAME_REPLACE = "같은 내용 교체 — 공용 행·도면을 통째로 바꿔 두 번 써도 같은 상태"
STATE_CHANGE = "대상 하나의 상태 바꾸기 — 지우기·보관·되살리기·비우기(지운 id 거름 포함)"
NAME_UNIQUE = "이름 유일 — 저장소가 같은 이름을 거절한다"
BOOTSTRAP = "부트스트랩 — 빈 저장소의 첫 시드·세션 첫 활성화"
RUN_CLAIM = "실행 잠금 — 저장소가 한 실행만 받는다"
START_POINT = (
    "출발점 대조 — save_once 가 같은 출발점(설비 편집본)·같은 입력(버전 대조가 없는 공용 저장 "
    "폼)의 겹친·빠른 둘째 누름에 첫 결과를 돌려준다"
)
# 새 서버(`api/`) 쓰기 창구만 — 세션 · 회차가 없어 세대 거름 대신 요청 열쇠로 거른다. 열쇠
# 거름은 **화면이 한 입력 세대(창 · 폼을 연 뒤 저장이 끝나기까지)에 열쇠 하나를 쥐고 다시 보낼
# 때도 그 열쇠를 실을 때만** 둘째 요청을 거른다 — 누름마다 새 열쇠를 싣는 창구는 write_gate 를
# 지나도 이 줄이 아니라 실제 거름(버전 대조 · 이름 유일 · 상태 바꾸기 · 실행 잠금)으로 적는다.
SAME_KEY = (
    "같은 요청 열쇠 — 새 서버 write_gate(idempotent · BOOK.run)가 같은 사람·탭·경로의 같은 "
    "Idempotency-Key 둘째 요청에 쓰지 않고 첫 응답을 돌려준다(화면은 폼 세대마다 열쇠 하나)"
)
KEY_AND_TEXT = (
    "열쇠 + 입력 지문 — 같은 본문 열쇠·같은 글의 둘째 요청은 쓰지 않고 든 결과를 돌려준다(새 서버 "
    "표준 목표 `ONCE` — 지금 write_once_value 의 몫). 화면은 창 세대마다 열쇠 하나를 싣고, 열쇠 "
    "없는 요청은 422 로 쓰지 않는다"
)
# 화면이 누름마다 새 열쇠를 싣는 덧붙이는 쓰기(복제 · 파생 · 연도 Shift · 기준선 · 신규 리비전
# 저장)는 열쇠 대신 본문 지문으로 거른다 — 지금 write_once 의 입력 지문 몫(규칙 9장).
SAME_BODY = (
    "같은 본문 — 새 서버 write_gate `once_per_body` 가 같은 사람·탭·경로의 같은 질의·본문 둘째 "
    "요청에 쓰지 않고 첫 성공 답을 돌려준다(첫 요청이 돌면 기다림 · 끝난 뒤 SAME_BODY_SECONDS 창 — "
    "같은 사람·탭이 그 사이 덧붙인 것을 없애거나 바꾸면 `tab_wrote` 가 창을 닫는다 — `TAB_SLOTS`). "
    "창 밖은 저장소의 이름 유일 · 본 최신 대조가 받는다"
)

_PAGES = "app_pages"
_PARTS = "src/capa_simulation/components"
_API = "src/capa_simulation/api"


def _api(module: str) -> str:
    """새 서버 창구 파일 — 이름만 적고 `.py` 는 여기서 붙인다. 「<화면>.py」 글은 점검표 생성기
    (`scripts/build_react_checklist.py`)가 화면 파일 언급으로 읽어, 화면과 이름이 같은 창구
    (`admin_area` · `space_status`)를 적으면 이 파일 시험들의 화면 가름이 바뀐다."""
    return f"{_API}/{module}.py"


LEDGER: dict[tuple[str, str, str], str] = {
    ("app.py", "<module>", "bootstrap_latest_official_scenario"): BOOTSTRAP,
    (f"{_PAGES}/standard_target_capa.py", "_paste_dialog", "save_standard_target_availability"): (
        WRITE_ONCE
    ),
    (f"{_PAGES}/standard_target_capa.py", "_clear_dialog", "clear_standard_target_availability"): (
        STATE_CHANGE
    ),
    (f"{_PAGES}/voc.py", "_submit_post", "create_voc_post"): WRITE_ONCE,
    (f"{_PAGES}/voc.py", "_submit_reply", "create_voc_reply"): WRITE_ONCE,
    (f"{_PAGES}/voc.py", "_set_resolved", "set_voc_post_resolved"): WRITE_ONCE,
    (f"{_PAGES}/voc.py", "_delete_post", "remove_voc_post"): STATE_CHANGE,
    (
        f"{_PARTS}/auto_official_update_tab.py",
        "_render_settings_form",
        "replace_auto_official_update_settings",
    ): VERSION_CHECK,
    (f"{_PARTS}/auto_official_update_tab.py", "_render_run_now", "run_auto_official_update"): (
        RUN_CLAIM
    ),
    (f"{_PARTS}/bigdataquery_registration.py", "_save_scenario", "save_bigdataquery_scenario"): (
        NAME_UNIQUE
    ),
    # 원천 CSV 등록(DB 등록 탭 「CSV 파일」 길)은 DB 등록과 같은 저장 길 — 파일을 읽기 전에 같은
    # 이름을 막고 저장소도 거절한다(겹친 둘째 누름은 같은 이름 거절로 끝난다 — DB 등록과 같은 대가).
    (
        f"{_PARTS}/source_csv_registration.py",
        "_save_source_csv_scenario",
        "save_bigdataquery_scenario",
    ): NAME_UNIQUE,
    (f"{_PARTS}/cutoff_management.py", "render_cutoff_management", "save_process_cutoff"): (
        VERSION_CHECK
    ),
    # 직접 편집은 편집 시작 version 과 대조하고 제 저장·충돌 표지를 쓴다. 붙여넣기는 「현재 전체
    # 교체」 를 확인받아 version 없이 통째로 바꾼다(같은 내용 교체).
    (
        f"{_PARTS}/display_order_management.py",
        "_save_global_display_order",
        "replace_global_display_order",
    ): VERSION_CHECK,
    # 저장소의 버전 대조(FAB)·편집본 지문(설비) 위에, 첫 콜백이 쓰고 출발점을 옮기기 전에 끊긴 둘째
    # 누름은 `save_once` 가 저장소에 가지 않고 첫 결과를 돌려준다.
    (f"{_PARTS}/equipment_data_workspace.py", "save_pending_fab_layout", "save_fab_layout"): (
        START_POINT
    ),
    (f"{_PARTS}/equipment_data_workspace.py", "_save_equipment_frames", "save_equipment"): (
        START_POINT
    ),
    (
        f"{_PARTS}/equipment_scenario_management.py",
        "_render_restore",
        "restore_schedule_revision",
    ): VERSION_CHECK,
    # 부대공정 판 이력은 넣기만 하고, 화면이 본 마지막 차례와 대조해 겹친 둘째 누름 · 남의 먼저
    # 쓰기를 쓰지 않는다(`extra_process_store.ExtraProcessMoved`).
    (f"{_PARTS}/extra_process_admin.py", "_apply", "apply_extra_process"): VERSION_CHECK,
    (f"{_PARTS}/extra_process_admin.py", "_apply", "resume_extra_process"): VERSION_CHECK,
    (f"{_PARTS}/extra_process_admin.py", "_render_toggle", "resume_extra_process"): VERSION_CHECK,
    (f"{_PARTS}/extra_process_admin.py", "_render_toggle", "turn_off_extra_process"): VERSION_CHECK,
    (f"{_PARTS}/extra_process_admin.py", "_apply_revision", "revise_extra_process"): VERSION_CHECK,
    # 편집기 판은 펼친 때의 차례와 대조한다 — 펼친 뒤 남이 적용한 판도 막는다.
    (
        f"{_PARTS}/extra_process_admin.py",
        "_apply_editor",
        "apply_editor_extra_process",
    ): VERSION_CHECK,
    # S3 Drive 쓰기 기록은 넣기만 하고, 같은 판을 두 번 써도 S3 의 파일은 같다. 「S3 에 다시
    # 쓰기」 는 누른 회차에 판 이력을 다시 읽어 이미 쓴 판이면 쓰지 않는다.
    (f"{_PARTS}/extra_process_admin.py", "_write_active", "record_extra_process_write"): (
        SAME_REPLACE
    ),
    # 「놓인 파일 같음」 도 넣기만 하고, 누른 회차에 판 이력을 다시 읽어 아직 S3 Drive 에 없는
    # 「새 판」 일 때만 적는다 — 겹친 둘째 누름은 이미 적은 것을 보고 적지 않는다.
    (f"{_PARTS}/extra_process_admin.py", "_note_placed", "record_extra_process_placed"): (
        SAME_REPLACE
    ),
    # 부하 예외 선언 판 이력도 넣기만 하고, 고르기 칸을 채운 판(화면이 본 판)과 대조해 남의 먼저
    # 쓰기를 쓰지 않는다(`route_load_exception_store.RouteLoadExceptionMoved`). 같은 단추의 겹친
    # 둘째 누름은 제 저장 짝(`write_guard.save_remembered`)으로 가려 성공을 다시 알린다.
    (
        f"{_PARTS}/route_load_exception_admin.py",
        "_save",
        "append_route_load_exceptions",
    ): VERSION_CHECK,
    (
        f"{_PARTS}/equipment_scenario_management.py",
        "_render_branch",
        "clone_equipment_scenario",
    ): WRITE_ONCE,
    (
        f"{_PARTS}/equipment_scenario_management.py",
        "_render_revision_name",
        "rename_schedule_revision",
    ): VERSION_CHECK,
    (
        f"{_PARTS}/equipment_scenario_management.py",
        "_render_rename",
        "rename_equipment_scenario",
    ): VERSION_CHECK,
    (
        f"{_PARTS}/equipment_scenario_management.py",
        "_render_clear_layout",
        "clear_layout_overlay",
    ): VERSION_CHECK,
    (
        f"{_PARTS}/equipment_scenario_management.py",
        "_render_publish",
        "publish_equipment_release",
    ): VERSION_CHECK,
    (
        f"{_PARTS}/equipment_scenario_management.py",
        "_render_legacy_trace",
        "acknowledge_legacy_trace",
    ): VERSION_CHECK,
    (
        f"{_PARTS}/home_main_cases.py",
        "_drop_vanished_scenarios",
        "clear_global_main_case_scenario",
    ): STATE_CHANGE,
    (f"{_PARTS}/home_main_cases.py", "_plan_case", "replace_global_main_case"): VERSION_CHECK,
    (f"{_PARTS}/home_main_cases.py", "_replace_case", "replace_global_main_case"): VERSION_CHECK,
    (
        f"{_PARTS}/home_preference.py",
        "_persist_comparison_choice",
        "replace_global_comparison_scenario",
    ): SAME_REPLACE,
    (
        f"{_PARTS}/home_preference.py",
        "_replace_comparison_profile",
        "replace_global_comparison_scenario",
    ): SAME_REPLACE,
    (f"{_PARTS}/home_preference.py", "_save_thresholds", "replace_global_securement_threshold"): (
        VERSION_CHECK
    ),
    # 버전 대조가 없는 공용 저장 폼 — 같은 입력의 겹친·빠른 둘째 누름은 `save_once` 가 거른다
    # (같은 내용인데 공용 버전만 두 번 올랐다 — 2026-10-25 E2E).
    (f"{_PARTS}/home_preference.py", "_render_advance_editor", "replace_global_advance_load"): (
        START_POINT
    ),
    (
        f"{_PARTS}/home_preference.py",
        "render_advance_shipment_editor",
        "replace_global_advance_shipment",
    ): START_POINT,
    (
        f"{_PARTS}/home_preference.py",
        "_render_summary_note_editor",
        "replace_global_summary_note",
    ): START_POINT,
    (f"{_PARTS}/home_preference.py", "_render_top5_band_editor", "replace_global_top5_band"): (
        START_POINT
    ),
    (
        f"{_PARTS}/home_preference.py",
        "_render_key_process_editor",
        "replace_global_key_process_presets",
    ): START_POINT,
    (
        f"{_PARTS}/home_preference.py",
        "_render_key_process_preset_actions",
        "replace_global_key_process_presets",
    ): VERSION_CHECK,
    (
        f"{_PARTS}/home_preference.py",
        "_save_execution_capacity",
        "replace_global_execution_capacity",
    ): VERSION_CHECK,
    (f"{_PARTS}/past_data_management.py", "save_past_tables", "replace_global_past_data"): (
        SAME_REPLACE
    ),
    (
        f"{_PARTS}/process_group_editor.py",
        "_save_process_group",
        "replace_global_process_group",
    ): VERSION_CHECK,
    (
        f"{_PARTS}/process_rename_management.py",
        "_save_process_rename",
        "replace_global_process_rename",
    ): VERSION_CHECK,
    (
        f"{_PARTS}/required_shortening_panel.py",
        "_save_month_range",
        "save_shortening_filter_months",
    ): SAME_REPLACE,
    (
        f"{_PARTS}/required_shortening_panel.py",
        "_save_processes",
        "save_shortening_filter_processes",
    ): SAME_REPLACE,
    # 이름·차례 버전 대조 위에, 첫 콜백이 쓰고 편집을 비우기 전에 끊긴 둘째 누름은 `save_once` 가
    # 저장소에 가지 않고 첫 결과를 돌려준다(출발점은 그 이름·순서 편집).
    (f"{_PARTS}/scenario_management.py", "_save_list_edits", "apply_scenario_list_edits"): (
        START_POINT
    ),
    (f"{_PARTS}/scenario_management.py", "save_revision_name", "rename_revision"): VERSION_CHECK,
    (f"{_PARTS}/scenario_management.py", "_render_official", "publish_official_revision"): (
        VERSION_CHECK
    ),
    # 시나리오 하나의 상태 바꾸기 위에, 첫 쓰기 전 목록을 그린 겹친 둘째 누름은 `save_once` 가
    # 저장소에 가지 않고 첫 결과를 돌려준다(출발점은 그 시나리오 id). 고른 보관본이 빠져 고름을
    # 바꾼 회차의 「되돌리기」 는 쓰지 않는다(`page_bootstrap.prune_named_choice`).
    (f"{_PARTS}/scenario_management.py", "_render_archive", "archive_scenario"): START_POINT,
    (f"{_PARTS}/scenario_management.py", "_restore_scenario", "restore_scenario"): START_POINT,
    (f"{_PARTS}/scenario_management.py", "_render_delete", "delete_scenario"): START_POINT,
    (f"{_PARTS}/scenario_management.py", "_render_clone", "create_scenario"): WRITE_ONCE,
    (f"{_PARTS}/scenario_status.py", "_render_revision_save", "save_revision"): WRITE_ONCE,
    (f"{_PARTS}/scenario_transform.py", "render_derived_save", "create_scenario"): WRITE_ONCE,
    (f"{_PARTS}/shortening_progress_panel.py", "_save_baseline", "save_shortening_baseline"): (
        WRITE_ONCE
    ),
    (
        f"{_PARTS}/shortening_progress_panel.py",
        "_delete_baseline",
        "delete_shortening_baseline",
    ): STATE_CHANGE,
    # 누적 진척 — 기록은 그 세대 칸이 본 그 주의 저장값, 목표는 본 version 과 저장소가 쓰기 잠금
    # 안에서 대조한다. 같은 값의 둘째 누름은 저장소가 쓰지 않고(False · None) 화면은 첫 성공을
    # 덮지 않는다(`held_notice`).
    (f"{_PARTS}/shortening_cumulative.py", "_save_record", "save_shortening_progress_entry"): (
        VERSION_CHECK
    ),
    (
        f"{_PARTS}/shortening_cumulative.py",
        "_delete_record",
        "delete_shortening_progress_entry",
    ): VERSION_CHECK,
    (f"{_PARTS}/shortening_cumulative.py", "_save_goal", "save_shortening_progress_goal"): (
        VERSION_CHECK
    ),
    (f"{_PARTS}/space_floor_list.py", "_write", "save_floor_states"): VERSION_CHECK,
    # 편집 시작 version 대조 위에, 같은 입력의 꼬리 누름(첫 저장 뒤 새로 그린 표에서 온 둘째
    # 누름 — 저장소는 바뀐 것이 없다고 돌려준다)은 `save_once` 가 첫 결과로 성공을 다시
    # 알린다(2026-10-27 리뷰).
    (f"{_PARTS}/manual_downtime_tab.py", "_render_editor", "save_manual_downtime"): START_POINT,
    # ---- 새 서버 쓰기 창구(`api/`). 화면은 저장 중 단추를 쥐어 둘째 누름을 보내지 않고, 서버는
    # 아래 거름으로 받는다. `SAME_KEY` 줄은 write_gate 감싸개(`idempotent` · `_posting` ·
    # `_writing` · VOC `_write`)를, `SAME_BODY` 줄은 `once_per_body` 를 모든 길이 지나야 한다(시험이
    # 본다). 감싸개를 지나도 화면이 누름마다 새 열쇠를 싣는 그 밖의 창구(시나리오 관리 · 등록 · 자동
    # 갱신)는 실제 거름으로 적고, 다른 열쇠 둘째 요청이 한 번만 쓰거나 거절되는지 거동 시험이 본다
    # (`tests/test_web_scenario_{mgmt,derive,save,register,register_db}.py` ·
    # `tests/test_web_auto_update.py` 의 둘째 요청 · 같은 이름 시험).
    # 관리 영역 — 편집 시작 version · 판 대조, 붙여넣기는 확인받은 통째 교체(같은 표면 쓰지 않음).
    (_api("admin_area"), "save_process_rename", "replace_global_process_rename"): VERSION_CHECK,
    (_api("admin_area"), "paste_process_rename", "replace_global_process_rename"): SAME_REPLACE,
    (_api("admin_area"), "save_display_order", "replace_global_display_order"): VERSION_CHECK,
    (_api("admin_area"), "paste_display_order", "replace_global_display_order"): SAME_REPLACE,
    (_api("admin_area"), "save_process_group", "replace_global_process_group"): VERSION_CHECK,
    (_api("admin_area"), "save_route_exceptions", "append_route_load_exceptions"): VERSION_CHECK,
    (_api("admin_area"), "toggle_extra_process", "resume_extra_process"): VERSION_CHECK,
    (_api("admin_area"), "toggle_extra_process", "turn_off_extra_process"): VERSION_CHECK,
    # 자동 갱신 — 설정은 본 version(없으면 거절), 「지금 실행」 은 지금 앱과 같은 실행 잠금.
    (_api("auto_update_view"), "settings_route", "replace_auto_official_update_settings"): (
        VERSION_CHECK
    ),
    (_api("auto_update_view"), "run_route", "run_auto_official_update"): RUN_CLAIM,
    # 가용설비 — Cut-off 는 본 지문, 입력 비가동은 표 초안 차례 · 본 값 지문 대조.
    (_api("available_equipment_view"), "save_cutoff", "save_process_cutoff"): VERSION_CHECK,
    (_api("available_equipment_view"), "save_manual", "save_schedule_manual_downtime"): (
        VERSION_CHECK
    ),
    (_api("calc_entry"), "_ensure_bootstrapped", "ensure_initial_scenario"): BOOTSTRAP,
    (_api("equipment_scenario_archive"), "archive", "archive_equipment_scenario"): SAME_KEY,
    (_api("equipment_scenario_archive"), "unarchive", "unarchive_equipment_scenario"): SAME_KEY,
    (_api("equipment_scenario_archive"), "purge", "purge_equipment_scenario"): SAME_KEY,
    (_api("equipment_scenario_tools"), "rename_scenario", "rename_equipment_scenario"): SAME_KEY,
    (_api("equipment_scenario_tools"), "rename_revision", "rename_schedule_revision"): SAME_KEY,
    (_api("equipment_scenario_tools"), "clone", "clone_equipment_scenario"): SAME_KEY,
    (_api("equipment_scenario_tools"), "restore", "restore_schedule_revision"): SAME_KEY,
    (_api("equipment_scenario_tools"), "clear_layout", "clear_layout_overlay"): SAME_KEY,
    (_api("equipment_scenario_tools"), "publish", "publish_equipment_release"): SAME_KEY,
    (_api("equipment_scenario_tools"), "legacy_ack", "acknowledge_legacy_trace"): SAME_KEY,
    # HOME 설정 — 본 version 대조. 저장소에 대조 자리가 없던 셋(선행 둘 · Past Data)은 처리기가
    # 한 잠금 안에서 다시 읽어 견준 뒤 쓴다. 비교 대상은 같은 짝이면 쓰지 않는다.
    (_api("home_settings"), "save_threshold", "replace_global_securement_threshold"): (
        VERSION_CHECK
    ),
    (_api("home_settings"), "save_advance_load", "replace_global_advance_load"): VERSION_CHECK,
    (_api("home_settings"), "save_advance_shipment", "replace_global_advance_shipment"): (
        VERSION_CHECK
    ),
    (_api("home_settings"), "save_execution", "replace_global_execution_capacity"): VERSION_CHECK,
    (_api("home_settings"), "save_summary", "replace_global_summary_note"): VERSION_CHECK,
    (_api("home_settings"), "save_top5", "replace_global_top5_band"): VERSION_CHECK,
    (_api("home_settings"), "save_key_process", "replace_global_key_process_presets"): (
        VERSION_CHECK
    ),
    (_api("home_settings"), "save_process_group", "replace_global_process_group"): VERSION_CHECK,
    (_api("home_settings"), "save_comparison", "replace_global_comparison_scenario"): (
        SAME_REPLACE
    ),
    (_api("home_settings"), "save_main_case", "replace_global_main_case"): VERSION_CHECK,
    (_api("home_settings"), "save_past", "replace_global_past_data"): VERSION_CHECK,
    # 신규 리비전 저장(사이드바 · 생산 계획 화면) — 같은 본문의 둘째 요청은 첫 답이다. 창 밖은 그
    # 탭이 불러올 때 본 최신(모르면 거절 — 저장소가 쓰기 잠금 안에서 대조)과 생산 계획 화면의 편집본
    # 판.
    (_api("production_plan"), "revision_save_sync", "save_revision"): SAME_BODY,
    # 새 시나리오를 짓는 넷(머지 · 덧씌우기 · 복제 · 연도 Shift)은 같은 본문의 둘째 요청이 첫 답이고
    # 창 밖은 저장소가 같은 이름을 거절한다. 원천 등록은 같은 이름 거절이다(규칙 9장 — 쓰기 앞 사내
    # 조회). 목록 저장은 본 이름 · 차례, 공식 지정은 본 공식 번호를 대조한다. 보관 · 되돌리기 · 영구
    # 삭제는 대상 상태가 이미 바뀌었으면 「없음」 으로 거절한다.
    (_api("scenario_derive"), "_save", "create_scenario"): SAME_BODY,
    (_api("scenario_mgmt"), "list_save_route", "apply_scenario_list_edits"): VERSION_CHECK,
    (_api("scenario_mgmt"), "archive_route", "archive_scenario"): STATE_CHANGE,
    (_api("scenario_mgmt"), "restore_route", "restore_scenario"): STATE_CHANGE,
    (_api("scenario_mgmt"), "delete_route", "delete_scenario"): STATE_CHANGE,
    (_api("scenario_mgmt"), "official_route", "publish_official_revision"): VERSION_CHECK,
    (_api("scenario_mgmt"), "clone_route", "create_scenario"): SAME_BODY,
    (_api("scenario_mgmt"), "shift_save_route", "create_scenario"): SAME_BODY,
    (_api("scenario_register"), "db_save_route", "save_bigdataquery_scenario"): NAME_UNIQUE,
    (_api("scenario_register"), "csv_save_route", "save_bigdataquery_scenario"): NAME_UNIQUE,
    # 필요 단축 일정 — 기준선은 같은 본문의 둘째 요청이 첫 답(창 밖은 같은 이름 거절), 기록은 본 값,
    # 목표는 본 version, 공용 조건은 같은 값이면 쓰지 않는다(모듈 머리말).
    (_api("shortening_writes"), "save_baseline", "save_shortening_baseline"): SAME_BODY,
    (_api("shortening_writes"), "delete_baseline", "delete_shortening_baseline"): STATE_CHANGE,
    (_api("shortening_writes"), "save_record", "save_shortening_progress_entry"): VERSION_CHECK,
    (_api("shortening_writes"), "delete_record", "delete_shortening_progress_entry"): (
        VERSION_CHECK
    ),
    (_api("shortening_writes"), "save_goal", "save_shortening_progress_goal"): VERSION_CHECK,
    (_api("shortening_writes"), "save_filter", "save_shortening_filter_months"): SAME_REPLACE,
    (_api("shortening_writes"), "save_filter", "save_shortening_filter_processes"): SAME_REPLACE,
    (_api("shortening_writes"), "save_default", "save_shortening_filter_months"): SAME_REPLACE,
    (_api("shortening_writes"), "save_default", "save_shortening_filter_processes"): SAME_REPLACE,
    # 설비 편집본 저장 — 탭 잠금 안에서 편집본의 출발 리비전 · 공식 번호 · 층 본 값(FAB 는 본
    # 값)을 저장소가 대조하고, 저장한 편집본은 걷어 겹친 둘째 요청은 쓸 편집본이 없다(세 창구
    # 가운데 Space 「배치 저장」 은 열쇠가 없어 이 대조가 거름이다).
    (_api("space_draft"), "_save_fab", "save_fab_layout"): VERSION_CHECK,
    (_api("space_draft"), "_save_locked", "save_equipment"): VERSION_CHECK,
    (_api("space_status"), "save_floor_states", "save_floor_states"): VERSION_CHECK,
    (_api("standard_target_view"), "save_availability", "save_standard_target_availability"): (
        KEY_AND_TEXT
    ),
    (
        _api("standard_target_view"),
        "clear_availability",
        "clear_standard_target_availability",
    ): KEY_AND_TEXT,
    # 설비 시나리오 도구 · VOC — 화면이 한 입력(같은 내용)에 열쇠 하나를 쥐고 다시 보낼 때도 싣는다
    # (`EquipmentWrites.tsx` 의 같은 내용 열쇠 — 답이 끊긴 뒤 다시 누름 · VOC `writeKey(kind,
    # generation, payload)`).
    (_api("voc_view"), "create_post", "create_voc_post"): SAME_KEY,
    (_api("voc_view"), "create_reply", "create_voc_reply"): SAME_KEY,
    (_api("voc_view"), "set_resolved", "set_voc_post_resolved"): SAME_KEY,
    (_api("voc_view"), "delete_post", "remove_voc_post"): SAME_KEY,
}


def _parse(path: Path) -> ast.Module:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return ast.parse(path.read_text(encoding="utf-8"))


def _called(node: ast.AST) -> set[str]:
    names: set[str] = set()
    for call in ast.walk(node):
        if not isinstance(call, ast.Call):
            continue
        if isinstance(call.func, ast.Attribute):
            names.add(call.func.attr)
        elif isinstance(call.func, ast.Name):
            names.add(call.func.id)
    return names


def _repository_writes() -> set[str]:
    """저장소 클래스의 쓰기 메서드 — 쓰기 트랜잭션을 열거나, 그런 메서드를 부르는 메서드."""
    methods: dict[str, list[tuple[bool, set[str]]]] = {}
    for path in sorted((SOURCE / "persistence").glob("*.py")):
        for cls in _parse(path).body:
            if not isinstance(cls, ast.ClassDef):
                continue
            for function in cls.body:
                if isinstance(function, ast.FunctionDef):
                    opens = "_write_transaction" in _called(function)
                    methods.setdefault(function.name, []).append((opens, _called(function)))
    writes = {name for name, found in methods.items() if any(opens for opens, _ in found)}
    grown = True
    while grown:
        grown = False
        for name, found in methods.items():
            if name not in writes and any(calls & writes for _, calls in found):
                writes.add(name)
                grown = True
    return {name for name in writes if not name.startswith("_")}


def _ui_paths() -> list[Path]:
    return [
        ROOT / "app.py",
        *sorted((ROOT / "app_pages").glob("*.py")),
        *sorted((SOURCE / "components").rglob("*.py")),
        *sorted((SOURCE / "api").rglob("*.py")),
    ]


def _write_names() -> set[str]:
    """저장소 쓰기 메서드와, 화면 밖 모듈에서 그것을 부르는 모듈 함수(공개 이름만 화면이 부른다)."""
    writes = _repository_writes()
    ui = set(_ui_paths())
    functions: list[tuple[str, set[str]]] = []
    for path in sorted(SOURCE.rglob("*.py")):
        if "persistence" in path.parts or path in ui:
            continue
        for node in _parse(path).body:
            if isinstance(node, ast.FunctionDef):
                functions.append((node.name, _called(node)))
    wrappers: set[str] = set()
    grown = True
    while grown:
        grown = False
        for name, calls in functions:
            if name not in wrappers and calls & (writes | wrappers):
                wrappers.add(name)
                grown = True
    return writes | {name for name in wrappers if not name.startswith("_")}


def _scan_writes(
    tree: ast.Module, path: str, names: set[str], found: dict[tuple[str, str, str], ast.AST]
) -> None:
    """한 모듈의 쓰기 호출을 (파일, 바깥 함수, 쓰기 이름) → 그 바깥 함수(모듈 단이면 모듈)로 적는다.
    바깥 함수는 `def` 와 `async def` 모두다(새 서버 창구 처리기 — 비동기 창구 안의 쓰기가 모듈 단
    `<module>` 줄로 잘못 잡히지 않게)."""

    def visit(node: ast.AST, outer: ast.AST, label: str) -> None:
        for child in ast.iter_child_nodes(node):
            scope, scope_label = outer, label
            if label == "<module>" and isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
                scope, scope_label = child, child.name
            if isinstance(child, ast.Call):
                func = child.func
                name = (
                    func.attr
                    if isinstance(func, ast.Attribute)
                    else func.id
                    if isinstance(func, ast.Name)
                    else None
                )
                if name in names:
                    found[(path, scope_label, str(name))] = scope
            visit(child, scope, scope_label)

    visit(tree, tree, "<module>")


def _write_calls() -> dict[tuple[str, str, str], ast.AST]:
    """화면 모듈의 쓰기 호출 — (파일, 바깥 함수, 쓰기 이름) → 그 바깥 함수(모듈 단이면 모듈)."""
    names = _write_names()
    found: dict[tuple[str, str, str], ast.AST] = {}
    for path in _ui_paths():
        # 장부 열쇠는 `/` 꼴이다 — Windows 의 `str()`(`\`)로 지으면 모든 줄이 빠진·남은 줄이 된다.
        _scan_writes(_parse(path), path.relative_to(ROOT).as_posix(), names, found)
    return found


def test_a_write_inside_an_async_route_is_held_under_that_route() -> None:
    """비동기 창구(`async def`) 안의 쓰기는 그 창구 이름 줄이다 — 모듈 단 줄로 뭉개지지 않는다. 오늘
    `api/` 의 쓰기는 모두 동기 함수 안이라 실제 장부로는 드러나지 않아 합성 모듈로 본다."""
    tree = ast.parse(
        "async def save_route(request):\n"
        "    body = await request.json()\n"
        "    return repository.create_scenario(body)\n"
        "def plain(body):\n"
        "    repository.archive_scenario(body)\n"
    )
    found: dict[tuple[str, str, str], ast.AST] = {}
    _scan_writes(tree, "x.py", {"create_scenario", "archive_scenario"}, found)
    assert set(found) == {
        ("x.py", "save_route", "create_scenario"),
        ("x.py", "plain", "archive_scenario"),
    }
    assert isinstance(found[("x.py", "save_route", "create_scenario")], ast.AsyncFunctionDef)


def test_the_write_name_scan_finds_the_repository_writes() -> None:
    """이름 찾기가 실제로 저장소 쓰기를 잡는다 — 잡지 못하는 장부는 아무것도 지키지 않는다."""
    names = _write_names()
    for expected in (
        "save_revision",
        "create_scenario",
        "clone_equipment_scenario",
        "save_standard_target_availability",
        "save_shortening_baseline",
        "create_voc_post",
        "replace_global_process_rename",
        "save_bigdataquery_scenario",
    ):
        assert expected in names, expected
    assert "list_scenarios" not in names
    assert "load_standard_target_availability" not in names


def test_every_ui_write_call_is_in_the_ledger() -> None:
    """화면의 쓰기 호출마다 두 번 누름을 무엇으로 거르는지 장부에 한 줄이 있다 — 빠진 줄·남은
    줄이 없다."""
    found = set(_write_calls())
    missing = sorted(found - set(LEDGER))
    stale = sorted(set(LEDGER) - found)
    assert not missing, (
        "장부에 없는 쓰기 호출 — 두 번 누름을 무엇으로 거르는지 정해 LEDGER 에 한 줄 더한다"
        f"(덧붙이기 쓰기라면 widget_generation.write_once_value 로 감싼다): {missing}"
    )
    assert not stale, f"이제 없는 쓰기 호출이 장부에 남았다: {stale}"


_GUARDS = {"write_once", "write_once_value"}


def _call_name(call: ast.Call) -> str | None:
    func = call.func
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    return None


def _unguarded_writes(
    scope: ast.AST, write: str, *, guards: set[str] = _GUARDS, keyword: str = "write"
) -> list[int]:
    """`scope` 안의 `write` 호출 가운데 세대 거름의 `write` 인자(람다, 또는 이름으로 넘긴 안쪽 함수)
    **밖**에 있는 것의 줄 번호. 이름만 보면 쓰기를 거름 밖에서 먼저 부르고 결과만 `lambda: made` 로
    감싸도, 같은 함수에 같은 쓰기를 하나 더 두어도 지나간다(2026-10-26 리뷰). 출발점 대조는
    `guards={"save_once"}`·`keyword="save"` 로 같은 셋째 인자를 본다."""
    nested = {
        node.name: node
        for node in ast.walk(scope)
        if isinstance(node, ast.FunctionDef) and node is not scope
    }
    inside: set[int] = set()
    for call in ast.walk(scope):
        if not isinstance(call, ast.Call) or _call_name(call) not in guards:
            continue
        given = [*call.args[2:3], *(item.value for item in call.keywords if item.arg == keyword)]
        for argument in given:
            body: ast.AST | None = argument if isinstance(argument, ast.Lambda) else None
            if isinstance(argument, ast.Name):
                body = nested.get(argument.id)
            if body is not None:
                inside.update(id(node) for node in ast.walk(body))
    return sorted(
        call.lineno
        for call in ast.walk(scope)
        if isinstance(call, ast.Call) and _call_name(call) == write and id(call) not in inside
    )


def test_write_once_entries_go_through_the_generation_guard() -> None:
    """`write_once` 줄의 쓰기 호출은 **모두** 세대 거름의 `write` 인자 안에 있고, 세대 거름을 지나는
    쓰기는 그 줄이다."""
    calls = _write_calls()
    for key, scope in calls.items():
        guarded = bool(_called(scope) & _GUARDS)
        if LEDGER.get(key) == WRITE_ONCE:
            assert guarded, f"{key} 는 write_once 줄인데 세대 거름을 지나지 않는다"
            outside = _unguarded_writes(scope, key[2])
            assert not outside, f"{key} 의 쓰기가 세대 거름의 write 인자 밖에 있다(줄 {outside})"
        elif guarded and key[1] != "<module>":
            assert LEDGER.get(key) == WRITE_ONCE, f"{key} 는 세대 거름을 지난다 — 장부를 고친다"


def test_start_point_entries_go_through_save_once() -> None:
    """출발점 대조 줄의 쓰기 호출은 **모두** `save_once` 의 `save` 인자 안에 있고, `save_once` 를
    지나는 쓰기는 그 줄이다."""
    for key, scope in _write_calls().items():
        through = "save_once" in _called(scope)
        if LEDGER.get(key) == START_POINT:
            assert through, f"{key} 는 출발점 대조 줄인데 save_once 를 지나지 않는다"
            outside = _unguarded_writes(scope, key[2], guards={"save_once"}, keyword="save")
            assert not outside, f"{key} 의 쓰기가 save_once 의 save 인자 밖에 있다(줄 {outside})"
        elif through:
            assert LEDGER.get(key) == START_POINT, f"{key} 는 save_once 를 지난다 — 장부를 고친다"


# ------------------------------------------------------------------ 새 서버 요청 열쇠 거름
#
# 새 서버 창구에는 세대 칸이 없다. `SAME_KEY` 줄은 그 쓰기를 든 창구 함수가 **모든 부르는 자리에서**
# write_gate 감싸개 — `write_gate.idempotent` 를 부르거나 `write_gate.BOOK.run` 에 일을 맡기는 함수
# (모듈 안 정의 · 다른 창구 모듈에서 들인 이름) — 의 인자 안에 있어야 한다. 창구 표의
# `_posting(official_route)` · VOC `_write(request, create_post)` 꼴, 또는 그렇게 감싼 다른 창구
# 함수 안에서만 부르는 꼴(`_save` ← `merge_save_route` ← `_posting(...)`). 감싸지 않은 길이
# 하나라도 있으면(창구 표에 맨 이름으로 꽂힘 · 감싸지 않은 다른 창구가 부름) 그 쓰기는 열쇠 거름을
# 건너뛴다.

_FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef
_API_PACKAGE = "capa_simulation.api"


def _gate_reference(node: ast.AST) -> bool:
    """`idempotent(...)` 부름이나 `BOOK.run` 참조(일을 맡기는 자리)."""
    if isinstance(node, ast.Call) and _call_name(node) == "idempotent":
        return True
    return (
        isinstance(node, ast.Attribute)
        and node.attr == "run"
        and (
            (isinstance(node.value, ast.Attribute) and node.value.attr == "BOOK")
            or (isinstance(node.value, ast.Name) and node.value.id == "BOOK")
        )
    )


def _api_trees() -> dict[str, ast.Module]:
    """새 서버 창구 모듈(점 이름 → 나무)."""
    base = SOURCE / "api"
    return {
        ".".join(path.relative_to(base).with_suffix("").parts): _parse(path)
        for path in sorted(base.rglob("*.py"))
    }


def _body_gate_reference(node: ast.AST) -> bool:
    """`once_per_body(...)` 부름(같은 본문 거름)."""
    return isinstance(node, ast.Call) and _call_name(node) == "once_per_body"


class _GateMap:
    """창구 모듈들의 감싸개 이름 · 부모 지도 · 들인 이름을 한 번 지어 두고 묻는다. 감싸개는 기본이
    요청 열쇠 거름(`idempotent` · `BOOK.run`)이고, `base` · `reference` 로 같은 본문 거름
    (`once_per_body`)을 본다."""

    def __init__(
        self,
        trees: dict[str, ast.Module],
        *,
        base: str = "idempotent",
        reference: Callable[[ast.AST], bool] = _gate_reference,
    ) -> None:
        self.trees = trees
        self.parents = {
            module: {
                id(child): node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)
            }
            for module, tree in trees.items()
        }
        # (들인 모듈, 들인 곳 모듈, 이름) → 들인 곳의 이름 · 모듈 → 그 모듈을 가리키는 이름.
        self.imports: dict[tuple[str, str], dict[str, set[str]]] = {}
        self.aliases: dict[tuple[str, str], set[str]] = {}
        for module, tree in trees.items():
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module == _API_PACKAGE:
                    for item in node.names:
                        key = (module, item.name)
                        self.aliases.setdefault(key, set()).add(item.asname or item.name)
                elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
                    _API_PACKAGE + "."
                ):
                    source = str(node.module).removeprefix(_API_PACKAGE + ".")
                    held = self.imports.setdefault((module, source), {})
                    for item in node.names:
                        held.setdefault(item.name, set()).add(item.asname or item.name)
        # 감싸개 = `base` 자신과, 일(인자)을 받아 감싸개를 여는 모듈 수준 함수(인자 없는 창구 표
        # 함수 `routes()` 는 아니다).
        self.wrappers = {
            module: {base}
            | {
                node.name
                for node in tree.body
                if isinstance(node, _FunctionNode)
                and node.args.args
                and any(map(reference, ast.walk(node)))
            }
            for module, tree in trees.items()
        }
        grown = True
        while grown:
            grown = False
            for module in trees:
                for source, names in list(self.wrappers.items()):
                    held = self.imports.get((module, source), {})
                    added = {alias for name in names for alias in held.get(name, ())}
                    if added - self.wrappers[module]:
                        self.wrappers[module] |= added
                        grown = True
        # 모듈마다 읽는 이름 → 마디, (모듈 이름, 속성) → 마디(`space_draft.save` 꼴).
        self.loads: dict[str, dict[str, list[ast.AST]]] = {}
        self.dotted: dict[str, dict[tuple[str, str], list[ast.AST]]] = {}
        for module, tree in trees.items():
            loads = self.loads.setdefault(module, {})
            dotted = self.dotted.setdefault(module, {})
            for node in ast.walk(tree):
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                    loads.setdefault(node.id, []).append(node)
                elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                    dotted.setdefault((node.value.id, node.attr), []).append(node)
        self._memo: dict[tuple[str, str], bool] = {}

    def _places(self, home: str, target: str) -> list[tuple[str, ast.AST, str]]:
        """`home` 의 `target` 을 가리키는 자리 — (모듈, 마디, 그 자리에서의 이름)."""
        places: list[tuple[str, ast.AST, str]] = []
        for other in self.trees:
            if other == home:
                names = {target}
            else:
                names = self.imports.get((other, home), {}).get(target, set())
            for name in names:
                places.extend((other, node, name) for node in self.loads[other].get(name, ()))
            for alias in self.aliases.get((other, home), set()):
                places.extend(
                    (other, node, target) for node in self.dotted[other].get((alias, target), ())
                )
        return places

    def served(
        self, home: str, target: str, seen: frozenset[tuple[str, str]] = frozenset()
    ) -> bool:
        """`home` 의 함수 `target` 을 부르는 자리가 있고 모두 write_gate 감싸개를 지난다."""
        if (home, target) in self._memo:
            return self._memo[(home, target)]
        if (home, target) in seen:
            return False
        seen = seen | {(home, target)}
        found = False
        for other, node, name in self._places(home, target):
            parents = self.parents[other]
            child, parent = node, parents.get(id(node))
            outer: ast.AST | None = None
            local = False
            gated = False
            while parent is not None:
                if (
                    isinstance(parent, ast.Call)
                    and child is not parent.func
                    and _call_name(parent) in self.wrappers[other]
                ):
                    gated = True
                    break
                if isinstance(parent, _FunctionNode | ast.Lambda) and _binds(parent, name):
                    local = True  # 그 자리의 지역 이름 — 창구 함수가 아니다
                    break
                if isinstance(parent, _FunctionNode) and isinstance(
                    parents.get(id(parent)), ast.Module
                ):
                    outer = parent
                    break
                child, parent = parent, parents.get(id(parent))
            if gated or local:
                found = found or gated
                continue
            if outer is None:
                self._memo[(home, target)] = False
                return False
            assert isinstance(outer, _FunctionNode)
            if other == home and outer.name == target:
                continue  # 제 몸 안의 다시 부름
            if not self.served(other, outer.name, seen):
                self._memo[(home, target)] = False
                return False
            found = True
        self._memo[(home, target)] = found
        return found


def _binds(function: ast.AST, name: str) -> bool:
    """`function` 의 인자이거나 그 몸에서 대입하는 이름이다."""
    arguments = getattr(function, "args", None)
    if arguments is not None and any(
        item.arg == name
        for item in [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]
    ):
        return True
    return any(
        isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, ast.Store)
        for node in ast.walk(function)
    )


def _api_module(path: str) -> str:
    return path.removeprefix(f"{_API}/").removesuffix(".py").replace("/", ".")


def test_same_key_entries_are_served_only_through_the_write_gate() -> None:
    """`SAME_KEY` 줄의 창구 함수는 모든 부르는 자리가 write_gate 감싸개를 지난다. 거꾸로(감싸개를
    지나면 `SAME_KEY`)는 묻지 않는다 — 화면이 누름마다 새 열쇠를 싣는 창구는 감싸개를 지나도 그
    거름이 둘째 요청을 거르지 않아 실제 거름으로 적는다(`SAME_KEY` 설명)."""
    gates = _GateMap(_api_trees())
    same_key = [key for key in _write_calls() if LEDGER.get(key) == SAME_KEY]
    assert len(same_key) >= 11, same_key
    for key in same_key:
        assert key[0].startswith(f"{_API}/"), key
        assert gates.served(_api_module(key[0]), key[1]), (
            f"{key} 는 SAME_KEY 줄인데 write_gate 를 지나지 않는 길이 있다"
        )


def test_same_body_entries_and_only_they_are_served_through_the_body_gate() -> None:
    """`SAME_BODY` 줄의 창구 함수는 모든 부르는 자리가 같은 본문 거름(`once_per_body`)을 지나고,
    그 거름을 지나는 새 서버 쓰기는 그 줄이다(덧붙이는 쓰기 다섯 — 규칙 9장)."""
    gates = _GateMap(_api_trees(), base="once_per_body", reference=_body_gate_reference)
    api_writes = [key for key in _write_calls() if key[0].startswith(f"{_API}/")]
    same_body = [key for key in api_writes if LEDGER.get(key) == SAME_BODY]
    assert len(same_body) == 5, same_body
    for key in api_writes:
        served = gates.served(_api_module(key[0]), key[1])
        if LEDGER.get(key) == SAME_BODY:
            assert served, f"{key} 는 SAME_BODY 줄인데 once_per_body 를 지나지 않는 길이 있다"
        else:
            assert not served, f"{key} 는 once_per_body 를 지난다 — 장부를 SAME_BODY 로 고친다"


def test_the_body_gate_net_catches_a_route_that_skips_it() -> None:
    """같은 본문 그물이 감싼 창구(열쇠 감싸개를 안에 둔 꼴 포함)는 지나게 두고, 맨 이름 · 열쇠
    감싸개만 지난 창구는 잡는다."""
    gated = """
def _save(body):
    repository.create_scenario(body)

def clone_route(request, body):
    return _save(body)

def routes():
    return [Route("/clone", once_per_body(_posting(clone_route)))]
"""
    keyed = gated.replace("once_per_body(_posting(clone_route))", "_posting(clone_route)")
    bare = gated.replace(
        'Route("/clone", once_per_body(_posting(clone_route)))]',
        'Route("/clone", once_per_body(_posting(clone_route))), Route("/again", clone_route)]',
    )

    def served(text: str) -> bool:
        return _GateMap(
            {"one": ast.parse(text)}, base="once_per_body", reference=_body_gate_reference
        ).served("one", "_save")

    assert served(gated)
    assert not served(keyed)
    assert not served(bare)


# ------------------------------------------------------------------ 같은 본문 칸 비움(`tab_wrote`)
#
# 같은 본문 거름(`SAME_BODY` 줄)이 덧붙이는 것은 시나리오 · 리비전(복제 · 파생 · 연도 Shift · 신규
# 리비전 저장)과 기준선이다. 새 서버 쓰기마다 그것을 없애거나 바꾸는지 하나로 적고, 비움 줄만 쓴 뒤
# `write_gate.tab_wrote` 를 불러 그 탭의 끝난 같은 본문 칸을 비운다 — 그 뒤 창 안 같은 본문은 첫
# 답(없거나 바뀐 것)이 아니라 새 쓰기다. 안 비움 줄 뒤 창 안 다시 누름은 첫 답이다(방금 한 저장 뒤에
# 저장소 거절 글을 보지 않는다). 근거는 그 쓰기의 저장소 메서드가 시나리오 · 리비전 · 기준선 표를
# 지우거나 고치는가다. 장부에 새 `api/` 줄이 서면 여기에도 한 줄이다(없으면 실패).
GONE = "비움 — 지우기 · 보관 · 되살리기: 덧붙인 시나리오 · 리비전 · 기준선의 있음 · 상태를 바꾼다"
RENAMED = "비움 — 이름 바꾸기: 시나리오 · 리비전 이름(목록 저장 — 차례만 바꾼 저장도 같은 쓰기다)"
OFFICIAL = "비움 — 공식 지정 바꿈: 최신 공식이 옮겨 간다(최신 공식 시나리오는 보관 · 삭제가 막힌다)"
APPENDS = "안 비움 — 덧붙이는 쓰기: 새 시나리오 · 리비전 · 기준선을 더할 뿐 앞의 것은 그대로다"
OTHERS = (
    "안 비움 — 시나리오 · 리비전 · 기준선 표를 고치지 않는다(공용 설정 · 설비 · 진척 기록 · "
    "가용설비 · 표준 목표 · VOC — 이름이 닮은 지우기 · 이름 바꾸기 · 발행도 덧붙인 것 밖이다)"
)
EMPTYING = (GONE, RENAMED, OFFICIAL)

TAB_SLOTS: dict[tuple[str, str, str], str] = {
    (_api("scenario_mgmt"), "archive_route", "archive_scenario"): GONE,
    (_api("scenario_mgmt"), "restore_route", "restore_scenario"): GONE,
    (_api("scenario_mgmt"), "delete_route", "delete_scenario"): GONE,
    (_api("shortening_writes"), "delete_baseline", "delete_shortening_baseline"): GONE,
    (_api("scenario_mgmt"), "list_save_route", "apply_scenario_list_edits"): RENAMED,
    (_api("scenario_mgmt"), "official_route", "publish_official_revision"): OFFICIAL,
    # 「지금 실행」 은 공식 지정과 같은 저장소 발행(`publish_official_revision`)을 지난다.
    (_api("auto_update_view"), "run_route", "run_auto_official_update"): OFFICIAL,
    (_api("production_plan"), "revision_save_sync", "save_revision"): APPENDS,
    (_api("scenario_derive"), "_save", "create_scenario"): APPENDS,
    (_api("scenario_mgmt"), "clone_route", "create_scenario"): APPENDS,
    (_api("scenario_mgmt"), "shift_save_route", "create_scenario"): APPENDS,
    (_api("shortening_writes"), "save_baseline", "save_shortening_baseline"): APPENDS,
    (_api("scenario_register"), "db_save_route", "save_bigdataquery_scenario"): APPENDS,
    (_api("scenario_register"), "csv_save_route", "save_bigdataquery_scenario"): APPENDS,
    (_api("admin_area"), "save_process_rename", "replace_global_process_rename"): OTHERS,
    (_api("admin_area"), "paste_process_rename", "replace_global_process_rename"): OTHERS,
    (_api("admin_area"), "save_display_order", "replace_global_display_order"): OTHERS,
    (_api("admin_area"), "paste_display_order", "replace_global_display_order"): OTHERS,
    (_api("admin_area"), "save_process_group", "replace_global_process_group"): OTHERS,
    (_api("admin_area"), "save_route_exceptions", "append_route_load_exceptions"): OTHERS,
    (_api("admin_area"), "toggle_extra_process", "resume_extra_process"): OTHERS,
    (_api("admin_area"), "toggle_extra_process", "turn_off_extra_process"): OTHERS,
    (_api("auto_update_view"), "settings_route", "replace_auto_official_update_settings"): OTHERS,
    (_api("available_equipment_view"), "save_cutoff", "save_process_cutoff"): OTHERS,
    (_api("available_equipment_view"), "save_manual", "save_schedule_manual_downtime"): OTHERS,
    (_api("equipment_scenario_archive"), "archive", "archive_equipment_scenario"): OTHERS,
    (_api("equipment_scenario_archive"), "unarchive", "unarchive_equipment_scenario"): OTHERS,
    (_api("equipment_scenario_archive"), "purge", "purge_equipment_scenario"): OTHERS,
    (_api("equipment_scenario_tools"), "rename_scenario", "rename_equipment_scenario"): OTHERS,
    (_api("equipment_scenario_tools"), "rename_revision", "rename_schedule_revision"): OTHERS,
    (_api("equipment_scenario_tools"), "clone", "clone_equipment_scenario"): OTHERS,
    (_api("equipment_scenario_tools"), "restore", "restore_schedule_revision"): OTHERS,
    (_api("equipment_scenario_tools"), "clear_layout", "clear_layout_overlay"): OTHERS,
    (_api("equipment_scenario_tools"), "publish", "publish_equipment_release"): OTHERS,
    (_api("equipment_scenario_tools"), "legacy_ack", "acknowledge_legacy_trace"): OTHERS,
    (_api("home_settings"), "save_threshold", "replace_global_securement_threshold"): OTHERS,
    (_api("home_settings"), "save_advance_load", "replace_global_advance_load"): OTHERS,
    (_api("home_settings"), "save_advance_shipment", "replace_global_advance_shipment"): OTHERS,
    (_api("home_settings"), "save_execution", "replace_global_execution_capacity"): OTHERS,
    (_api("home_settings"), "save_summary", "replace_global_summary_note"): OTHERS,
    (_api("home_settings"), "save_top5", "replace_global_top5_band"): OTHERS,
    (_api("home_settings"), "save_key_process", "replace_global_key_process_presets"): OTHERS,
    (_api("home_settings"), "save_process_group", "replace_global_process_group"): OTHERS,
    (_api("home_settings"), "save_comparison", "replace_global_comparison_scenario"): OTHERS,
    (_api("home_settings"), "save_main_case", "replace_global_main_case"): OTHERS,
    (_api("home_settings"), "save_past", "replace_global_past_data"): OTHERS,
    (_api("shortening_writes"), "save_record", "save_shortening_progress_entry"): OTHERS,
    (_api("shortening_writes"), "delete_record", "delete_shortening_progress_entry"): OTHERS,
    (_api("shortening_writes"), "save_goal", "save_shortening_progress_goal"): OTHERS,
    (_api("shortening_writes"), "save_filter", "save_shortening_filter_months"): OTHERS,
    (_api("shortening_writes"), "save_filter", "save_shortening_filter_processes"): OTHERS,
    (_api("shortening_writes"), "save_default", "save_shortening_filter_months"): OTHERS,
    (_api("shortening_writes"), "save_default", "save_shortening_filter_processes"): OTHERS,
    (_api("space_draft"), "_save_fab", "save_fab_layout"): OTHERS,
    (_api("space_draft"), "_save_locked", "save_equipment"): OTHERS,
    (_api("space_status"), "save_floor_states", "save_floor_states"): OTHERS,
    (_api("standard_target_view"), "save_availability", "save_standard_target_availability"): (
        OTHERS
    ),
    (
        _api("standard_target_view"),
        "clear_availability",
        "clear_standard_target_availability",
    ): OTHERS,
    (_api("voc_view"), "create_post", "create_voc_post"): OTHERS,
    (_api("voc_view"), "create_reply", "create_voc_reply"): OTHERS,
    (_api("voc_view"), "set_resolved", "set_voc_post_resolved"): OTHERS,
    (_api("voc_view"), "delete_post", "remove_voc_post"): OTHERS,
}


def _tab_marks(scope: ast.AST) -> list[int]:
    """`scope` 안의 `tab_wrote` 부름 줄 번호."""
    return sorted(
        node.lineno
        for node in ast.walk(scope)
        if isinstance(node, ast.Call) and _call_name(node) == "tab_wrote"
    )


def _unmarked_writes(scope: ast.AST, write: str) -> list[int]:
    """`scope` 안의 `write` 호출 가운데 뒤(줄이 더 아래)에 `tab_wrote` 부름이 없는 것의 줄 번호."""
    marks = _tab_marks(scope)
    return sorted(
        call.lineno
        for call in ast.walk(scope)
        if isinstance(call, ast.Call)
        and _call_name(call) == write
        and not any(mark > (call.end_lineno or call.lineno) for mark in marks)
    )


def _tab_slot_problems(
    rows: dict[tuple[str, str, str], ast.AST],
    marked: set[tuple[str, str]],
    slots: dict[tuple[str, str, str], str],
) -> list[tuple[str, Any]]:
    """비움 · 안 비움 그물 — (갈래, 자리) 목록. 갈래: `missing`(분류 없는 쓰기) · `stale`(이제 없는
    쓰기의 분류) · `unmarked`(비움 줄인데 쓰기 뒤 `tab_wrote` 없음) · `marked`(안 비움 줄의 함수가
    `tab_wrote` 를 부름) · `stray`(비움 줄 밖 함수의 `tab_wrote`). 인자 `marked` 는 `tab_wrote`
    부름 자리(파일, 바깥 함수)다."""
    problems: list[tuple[str, Any]] = [("missing", key) for key in sorted(set(rows) - set(slots))]
    problems += [("stale", key) for key in sorted(set(slots) - set(rows))]
    emptying = {key for key in rows if slots.get(key) in EMPTYING}
    for key, scope in sorted(rows.items()):
        if key in emptying and _unmarked_writes(scope, key[2]):
            problems.append(("unmarked", key))
        elif key in slots and key not in emptying and _tab_marks(scope):
            problems.append(("marked", key))
    allowed = {(key[0], key[1]) for key in emptying}
    problems += [("stray", place) for place in sorted(marked - allowed)]
    return problems


def _api_tab_marks() -> set[tuple[str, str]]:
    """`api/` 모듈의 `tab_wrote` 부름 자리 — (파일, 바깥 함수 · 모듈 단이면 `<module>`)."""
    found: dict[tuple[str, str, str], ast.AST] = {}
    for path in sorted((SOURCE / "api").rglob("*.py")):
        _scan_writes(_parse(path), path.relative_to(ROOT).as_posix(), {"tab_wrote"}, found)
    return {(path, outer) for path, outer, _name in found}


def test_every_api_write_is_sorted_into_emptying_or_keeping_the_tabs_same_body_slots() -> None:
    """새 서버 쓰기(장부의 `api/` 줄 — 첫 시드 `BOOTSTRAP` 밖)는 모두 `TAB_SLOTS` 에 비움 · 안 비움
    가운데 하나로 있다(빠진 · 남은 줄이 없다). 비움 줄은 쓰기 뒤에 `write_gate.tab_wrote` 를 부르고,
    안 비움 줄의 함수는 부르지 않으며, `api/` 의 `tab_wrote` 부름은 모두 비움 줄의 함수 안이다 —
    상관없는 쓰기가 그 탭의 같은 본문 창을 닫아 방금 한 저장 뒤 다시 누름이 저장소 거절(이름 겹침 ·
    「다시 불러와」 · 편집본 없음)을 보지 않게(L66 ③)."""
    rows = {
        key: scope
        for key, scope in _write_calls().items()
        if key[0].startswith(f"{_API}/") and LEDGER.get(key) != BOOTSTRAP
    }
    assert len(rows) >= 50, len(rows)
    assert _tab_slot_problems(rows, _api_tab_marks(), TAB_SLOTS) == []
    emptying = sorted(key[1] for key in rows if TAB_SLOTS[key] in EMPTYING)
    assert emptying == [
        "archive_route",
        "delete_baseline",
        "delete_route",
        "list_save_route",
        "official_route",
        "restore_route",
        "run_route",
    ], emptying
    for key in rows:
        if LEDGER[key] == SAME_BODY:
            assert TAB_SLOTS[key] == APPENDS, key


def test_the_tab_slot_net_catches_a_wrong_or_missing_sort() -> None:
    """비움 · 안 비움 그물이 분류 없는 쓰기 · 이제 없는 분류 · 쓰기 뒤 부름 없는 비움 줄 · 부르는 안
    비움 줄 · 비움 줄 밖의 부름을 잡고, 맞게 나눈 모듈은 지나게 둔다."""
    text = (
        "def delete(body):\n"
        "    repository.delete_scenario(body)\n"
        "    tab_wrote()\n"
        "def save(body):\n"
        "    repository.save_revision(body)\n"
        "def helper():\n"
        "    tab_wrote()\n"
    )
    tree = ast.parse(text)
    rows: dict[tuple[str, str, str], ast.AST] = {}
    _scan_writes(tree, "x", {"delete_scenario", "save_revision"}, rows)
    marks: dict[tuple[str, str, str], ast.AST] = {}
    _scan_writes(tree, "x", {"tab_wrote"}, marks)
    marked = {(path, outer) for path, outer, _name in marks}
    delete, save = ("x", "delete", "delete_scenario"), ("x", "save", "save_revision")
    good = {delete: GONE, save: APPENDS}
    assert _tab_slot_problems(rows, marked - {("x", "helper")}, good) == []
    assert _tab_slot_problems(rows, marked, good) == [("stray", ("x", "helper"))]
    swapped = _tab_slot_problems(rows, {("x", "delete")}, {delete: APPENDS, save: GONE})
    assert swapped == [
        ("marked", delete),
        ("unmarked", save),
        ("stray", ("x", "delete")),
    ], swapped
    gone = ("x", "gone", "delete_scenario")
    assert _tab_slot_problems(rows, {("x", "delete")}, {delete: GONE, gone: GONE}) == [
        ("missing", save),
        ("stale", gone),
    ]


def test_the_tab_write_net_catches_a_write_without_a_mark() -> None:
    """그물은 쓰기 뒤의 `tab_wrote` 만 센다 — 없거나 쓰기 앞에만 있으면 잡는다."""
    marked = "def delete(body):\n    repository.delete_scenario(body)\n    tab_wrote()\n"
    before = "def delete(body):\n    tab_wrote()\n    repository.delete_scenario(body)\n"
    bare = "def delete(body):\n    repository.delete_scenario(body)\n"
    for text, expected in ((marked, []), (before, [3]), (bare, [2])):
        scope = ast.parse(text).body[0]
        assert _unmarked_writes(scope, "delete_scenario") == expected


def _once_lines(scope: ast.AST, method: str) -> list[int]:
    return [
        node.lineno
        for node in ast.walk(scope)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == method
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "ONCE"
    ]


def test_key_and_text_entries_check_the_book_before_and_fill_it_after_the_write() -> None:
    """`KEY_AND_TEXT` 줄의 쓰기는 같은 함수에서 `ONCE.get`(든 결과면 쓰지 않음) 뒤 · `ONCE.put` 앞에
    있고, `ONCE` 를 보는 새 서버 쓰기는 그 줄이다."""
    for key, scope in _write_calls().items():
        if not key[0].startswith(f"{_API}/"):
            continue
        looks, fills = _once_lines(scope, "get"), _once_lines(scope, "put")
        writes = _unguarded_writes(scope, key[2], guards=set())
        if LEDGER.get(key) == KEY_AND_TEXT:
            assert looks and fills and writes, key
            order = (looks, writes, fills)
            assert min(looks) < min(writes) and max(writes) < min(fills), (key, order)
        else:
            assert not looks, f"{key} 는 ONCE 를 본다 — 장부를 고친다"


def test_the_gate_net_catches_a_route_that_skips_the_gate() -> None:
    """감싸개 그물이 맨 이름으로 꽂힌 창구 · 감싸지 않은 창구 안의 부름 · 다른 모듈의 맨 부름을
    잡고, 감싼 창구 안의 부름 · 들인 감싸개는 지나게 둔다."""
    gated = """
def _posting(handler):
    return idempotent(handler)

def _save(body):
    repository.create_scenario(body)

def merge_route(request, body):
    return _save(body)

def routes():
    return [Route("/merge", _posting(merge_route))]
"""
    bare = gated.replace(
        'Route("/merge", _posting(merge_route))]',
        'Route("/merge", _posting(merge_route)), Route("/again", merge_route)]',
    )
    voc = """
def _write(request, work):
    return run_in_threadpool(BOOK.run, scope, key, work)

def create_post(body):
    repository.create_voc_post(body)

def post_route(request):
    return _write(request, lambda body: create_post(body))
"""
    other = """
from capa_simulation.api.one import create_post

def side_route(request):
    return create_post({})
"""
    imported = """
from capa_simulation.api.one import _write, create_post

def side_route(request):
    return _write(request, create_post)
"""

    def served(sources: dict[str, str], module: str, name: str) -> bool:
        return _GateMap({key: ast.parse(text) for key, text in sources.items()}).served(
            module, name
        )

    assert served({"one": gated}, "one", "_save")
    assert not served({"one": bare}, "one", "_save")
    assert served({"one": voc}, "one", "create_post")
    assert not served({"one": voc, "two": other}, "one", "create_post")
    assert served({"one": voc, "two": imported}, "one", "create_post")


def test_the_guard_placement_net_catches_a_write_outside_the_guard() -> None:
    """거름 밖에서 먼저 쓰고 결과만 감싼 꼴, 같은 쓰기를 거름 밖에 하나 더 둔 꼴을 잡는다."""
    hoisted = ast.parse(
        """
def _save():
    made = repository.create_scenario(request)
    written = write_once_value(KEY, generation, lambda: made, fingerprint=name)
"""
    )
    doubled = ast.parse(
        """
def _save():
    written = write_once_value(
        KEY, generation, lambda: repository.create_scenario(request), fingerprint=name
    )
    repository.create_scenario(request)
"""
    )
    nested = ast.parse(
        """
def _save():
    def run():
        return repository.create_scenario(request)

    written = write_once_value(KEY, generation, run, fingerprint=name)
"""
    )
    assert _unguarded_writes(hoisted.body[0], "create_scenario") == [3]
    assert _unguarded_writes(doubled.body[0], "create_scenario") == [6]
    assert _unguarded_writes(nested.body[0], "create_scenario") == []


# ------------------------------------------------------------------ 겹친 저장


class _SecondPress:
    """쓰기가 끝나는 순간 그 회차에 멈춤을 건다 — 같은 단추의 둘째 누름이 닿은 것과 같다.

    `tries` 는 쓰기를 부른 수, `writes` 는 끝까지 쓴 수다. 첫 쓰기의 회차만 멈춘다.
    """

    def __init__(self) -> None:
        self.tries = 0
        self.writes = 0

    def wrap(self, original: Callable[..., Any]) -> Callable[..., Any]:
        def racing(*args: Any, **kwargs: Any) -> Any:
            self.tries += 1
            result = original(*args, **kwargs)
            self.writes += 1
            if self.writes == 1:
                context = get_script_run_ctx()
                assert context is not None and context.script_requests is not None
                context.script_requests.request_stop()
            return result

        return racing


def _press_twice(app: AppTest, button: Button) -> None:
    """`button` 을 누른 화면의 위젯 값으로 두 회차를 돌린다 — 첫 회차는 쓰기 뒤 멈추고 둘째가 같은
    누름이다."""
    button.click()
    pressed = app._tree.get_widget_states()
    app.run()
    app._run(widget_state=pressed)


def _ok(app: AppTest) -> AppTest:
    assert not app.exception, [item.message for item in app.exception]
    return app


def _successes(app: AppTest, text: str) -> int:
    return sum(text in str(item.value) for item in successes(app))


@pytest.fixture
def sidebar_app() -> Iterator[AppTest]:
    with patch.multiple(scenario_status, **sidebar_replacements()):
        yield AppTest.from_string(SIDEBAR_SCRIPT)


def test_a_second_press_of_the_sidebar_revision_save_saves_once(
    sidebar_app: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """사이드바 「신규 리비전 저장」(스피너 몇 초) — 옛 코드는 같은 리비전을 두 건 남겼다."""
    press = _SecondPress()
    monkeypatch.setattr(FakeRepository, "save_revision", press.wrap(FakeRepository.save_revision))
    app = _open_save(sidebar_app.run())
    app.text_input(key=scenario_status.SAVE_REVISION_NAME_KEY).set_value("겹친 저장안")
    app = _ok(app.run())
    button = next(item for item in app.button if item.label == "신규 리비전 저장")

    _press_twice(app, button)

    _ok(app)
    assert press.tries == 1
    assert app.session_state["test_saved_revision_name"] == "겹친 저장안"
    assert app.session_state["test_activation_path"] == "저장"
    assert app.session_state[scenario_status.SAVE_FORM_GENERATION_KEY] == 1
    assert _successes(app, "저장했습니다") == 1


def test_a_second_press_of_create_scenario_creates_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """시나리오 관리 「신규 시나리오 저장」 — 옛 코드는 둘째 회차가 같은 이름으로 거절돼 방금 만든
    시나리오 자리에 「같은 이름의 시나리오가 이미 있습니다」 가 섰다."""
    database_path = tmp_path / "scenario.duckdb"
    script = _page_script("app_pages/scenario_management.py", database_path, tmp_path / "eq.duckdb")
    app = _ok(AppTest.from_string(script, default_timeout=120).run())
    app = _ok(app.segmented_control(key=MODE_KEY).set_value(CLONE_MODE).run())
    for widget in app.text_input:
        if not str(widget.key or "").startswith("scenario_create_"):
            continue
        value = {"시나리오명": "겹친 복제", "원천 시뮬레이션 코드": "RACE-1"}.get(widget.label)
        widget.set_value(value if value is not None else "겹친 원천")
    press = _SecondPress()
    monkeypatch.setattr(
        DuckDBScenarioRepository,
        "create_scenario",
        press.wrap(DuckDBScenarioRepository.create_scenario),
    )

    _press_twice(app, next(item for item in app.button if item.label == "신규 시나리오 저장"))

    _ok(app)
    assert press.tries == 1
    names = [
        item.scenario_name
        for item in DuckDBScenarioRepository(database_path).list_scenarios(include_archived=True)
    ]
    assert names.count("겹친 복제") == 1
    assert not place_errors(app), [item.value for item in app.error]
    assert _successes(app, "겹친 복제") == 1
    assert _successes(app, "저장했습니다") == 1
    assert app.session_state[CLONE_FORM_GENERATION_KEY] == 1


def _shift_source(tmp_path: Path) -> tuple[Path, ScenarioSnapshot]:
    """연도 Shift 원본 — `tests/test_scenario_shift_ui.py` 의 `source` 와 같은 꼴."""
    database = tmp_path / "shift.duckdb"
    repository = DuckDBScenarioRepository(database)
    repository.initialize()
    tables = _reference_tables()
    for name in MONTHLY_TABLES:
        tables[name] = pd.concat(
            [tables[name].assign(생산계획년월=month) for month in (202701, 202712)],
            ignore_index=True,
        )
    snapshot = repository.create_scenario(
        _metadata("이동할 2027"), tables, ScenarioPreset(202701, 202712, ("Process-A",))
    )
    repository.initialize_global_display_order(tables["RQ_DISPLAY_ORDER"])
    return database, snapshot


def test_a_second_press_of_a_derived_save_creates_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """파생 「새 시나리오로 저장」(연도 Shift) — 옛 코드는 둘째 회차가 같은 이름으로 거절됐다."""
    database, source = _shift_source(tmp_path)
    script = f"""
from capa_simulation.components.scenario_year_shift import render_scenario_year_shift
from capa_simulation.persistence.cache import get_scenario_repository

render_scenario_year_shift(get_scenario_repository({str(database)!r}), {str(database)!r})
"""
    app = _ok(AppTest.from_string(script, default_timeout=60).run())
    app = _ok(
        app.selectbox(key="shift_source_scenario").set_value(source.scenario.scenario_id).run()
    )
    app = _ok(app.number_input(key="scenario_shift_years").set_value(1).run())
    app.text_input(key="scenario_shift_name").set_value("겹친 Shift")
    press = _SecondPress()
    monkeypatch.setattr(
        DuckDBScenarioRepository,
        "create_scenario",
        press.wrap(DuckDBScenarioRepository.create_scenario),
    )

    _press_twice(app, next(item for item in app.button if item.label == "새 시나리오로 저장"))

    _ok(app)
    assert press.tries == 1
    names = [item.scenario_name for item in DuckDBScenarioRepository(database).list_scenarios()]
    assert names.count("겹친 Shift") == 1
    assert not place_errors(app), [item.value for item in app.error]
    assert _successes(app, "‘겹친 Shift’") == 1


@pytest.fixture
def _fresh_equipment_repository() -> Iterator[None]:
    clear_equipment_repository()
    yield
    clear_equipment_repository()


@pytest.mark.usefixtures("_fresh_equipment_repository")
def test_a_second_press_of_an_equipment_scenario_branch_creates_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """설비 시나리오 「새 시나리오 만들기」 — 옛 코드는 둘째 회차가 같은 이름으로 거절됐다."""
    repository = _seeded(tmp_path)
    path = str(repository.database_path)
    script = f"""
from capa_simulation.components.equipment_scenario_management import (
    render_equipment_scenario_management,
)
from capa_simulation.equipment_scenario_activation import resolve_equipment_session

render_equipment_scenario_management({path!r}, resolve_equipment_session({path!r}))
"""
    app = _ok(AppTest.from_string(script, default_timeout=60).run())
    app.text_input(key=CLONE_NAME_KEY).input("겹친 가지")
    press = _SecondPress()
    monkeypatch.setattr(
        DuckDBEquipmentRepository,
        "clone_equipment_scenario",
        press.wrap(DuckDBEquipmentRepository.clone_equipment_scenario),
    )

    _press_twice(app, app.button(key=CLONE_BUTTON_KEY))

    _ok(app)
    assert press.tries == 1
    names = [item.scenario_name for item in repository.list_equipment_scenarios()]
    assert names.count("겹친 가지") == 1
    assert not place_errors(app), [item.value for item in app.error]
    assert _successes(app, "「겹친 가지」 r1을 만들었습니다") == 1
    assert app.session_state[GENERATION_KEY] == 1


# 표준 목표 화면의 가짜 설비 저장소(시험 스크립트 안)가 쓰기를 마친 순간 그 회차에 멈춤을 건다.
_AVAILABILITY_SAVE = '        st.session_state["captured_saved_availability"] = data.copy()\n'
_AVAILABILITY_RACE = (
    _AVAILABILITY_SAVE
    + "        from streamlit.runtime.scriptrunner_utils.script_run_context import "
    "get_script_run_ctx\n"
    + '        st.session_state["race_writes"] = st.session_state.get("race_writes", 0) + 1\n'
    + '        if st.session_state["race_writes"] == 1:\n'
    + "            get_script_run_ctx().script_requests.request_stop()\n"
)


def test_a_second_press_of_the_availability_paste_saves_once() -> None:
    """표준 목표 「붙여넣기 적용」 — 옛 코드는 둘째 회차가 같은 표를 한 번 더 썼다."""
    assert STANDARD_TARGET_SCRIPT.count(_AVAILABILITY_SAVE) == 1
    st.cache_data.clear()
    script = STANDARD_TARGET_SCRIPT.replace(_AVAILABILITY_SAVE, _AVAILABILITY_RACE)
    app = _ok(AppTest.from_string(script, default_timeout=60).run())
    app = _ok(app.button(key="open_standard_target_availability_paste").click().run())
    app.text_area(key="standard_target_availability_clipboard_text").set_value(
        "공정\tWeeknum\t가용대수\nProcess-B\t26-W32\t3\n"
    )

    _press_twice(app, next(item for item in app.button if item.label == "붙여넣기 적용"))

    _ok(app)
    assert app.session_state["race_writes"] == 1
    assert _successes(app, "주차별 가용설비 최신본을 저장했습니다") == 1
    st.cache_data.clear()


@pytest.mark.usefixtures("_fresh_equipment_repository")
def test_a_second_press_of_the_baseline_save_saves_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """「기준선 저장」(콜백) — 옛 코드는 둘째 회차가 같은 이름으로 거절돼 성공 대신 거절이 섰다."""
    database_path, _ = _saved_database(tmp_path)
    app = _run_shortening_page(database_path)
    app = _ok(_name_input(app).set_value("겹친 기준선").run())
    press = _SecondPress()
    monkeypatch.setattr(
        DuckDBEquipmentRepository,
        "save_shortening_baseline",
        press.wrap(DuckDBEquipmentRepository.save_shortening_baseline),
    )

    _press_twice(app, _save_button(app))

    _ok(app)
    assert press.tries == 1
    names = [
        item.name for item in DuckDBEquipmentRepository(database_path).list_shortening_baselines()
    ]
    assert names == ["겹친 기준선"]
    assert "기준선을 저장했습니다 — 「겹친 기준선」" in _notices(app)
    assert "저장하지 않았습니다" not in _notices(app)
    assert app.session_state[_BASELINE_FORM_GENERATION_KEY] == 1


# ------------------------------------------------------------------ 끊긴 쓰기 뒤의 다른 입력
#
# 쓴 뒤 **둘째 누름이 아닌** 조작(스피너 중 다른 단추·팝업 닫기·페이지 이동)이 회차를 끊으면
# 표지와 든 결과는 남고 세대는 그대로다. 세대만 보던 표지는 그 뒤 다른 내용을 적어 누른 저장을
# 「이미 썼다」 로 보고 쓰지 않은 채 옛 결과로 성공을 알렸다(2026-10-26 리뷰). 표지는 입력 지문도
# 들어 새 입력은 새로 쓴다. 시험은 첫 쓰기가 끝나는 순간 그 회차에 멈춤을 걸고(`_SecondPress`),
# 누르기 전 화면의 위젯 값으로 한 회차를 더 돌린 뒤(제출이 아닌 조작) 다른 입력으로 다시 누른다.


def _press_and_cut(app: AppTest, button: Button) -> AppTest:
    """`button` 을 누른 회차가 쓴 뒤 끊기고, 그 다음 회차는 누름이 아닌 조작의 회차다."""
    before = app._tree.get_widget_states()
    button.click()
    app.run()
    app._run(widget_state=before)
    return _ok(app.run())


def _sidebar_save_button(app: AppTest) -> Button:
    return next(item for item in app.button if item.label == "신규 리비전 저장")


def test_a_differently_named_sidebar_save_after_an_interrupted_one_writes(
    sidebar_app: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """사이드바 「신규 리비전 저장」 — 첫 저장 뒤 끊긴 세션에서 다른 이름으로 누른 저장이 쓰이지
    않고 「신규 리비전 r2를 저장했습니다」 와 첫 저장 스냅샷 활성화로 끝났다."""
    press = _SecondPress()
    monkeypatch.setattr(FakeRepository, "save_revision", press.wrap(FakeRepository.save_revision))
    app = _open_save(sidebar_app.run())
    app.text_input(key=scenario_status.SAVE_REVISION_NAME_KEY).set_value("첫 저장안")
    app = _ok(app.run())

    app = _press_and_cut(app, _sidebar_save_button(app))
    assert press.tries == 1
    app.text_input(key=scenario_status.SAVE_REVISION_NAME_KEY).set_value("둘째 저장안")
    app = _ok(app.run())
    _sidebar_save_button(app).click()
    app = _ok(app.run())

    assert press.tries == 2
    assert app.session_state["test_saved_revision_name"] == "둘째 저장안"
    assert app.session_state["test_activation_path"] == "저장"
    assert app.session_state[scenario_status.SAVE_FORM_GENERATION_KEY] == 1


def test_a_same_named_sidebar_save_of_new_edits_after_an_interrupted_one_writes(
    sidebar_app: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """같은 이름이라도 그 사이 편집을 적용했으면(편집본 토큰이 바뀜) 새 저장이다 — 옛 스냅샷을
    활성화하면 적용한 편집이 말없이 사라졌다."""
    press = _SecondPress()
    monkeypatch.setattr(FakeRepository, "save_revision", press.wrap(FakeRepository.save_revision))
    original = sidebar_replacements()["ensure_active_scenario"]

    def active(tables: object, version: int) -> dict[str, object]:
        scenario: dict[str, object] = dict(original(tables, version))
        scenario["content_token"] = st.session_state.get("test_content_token", "처음 편집본")
        return scenario

    with patch.object(scenario_status, "ensure_active_scenario", active):
        app = _open_save(sidebar_app.run())
        app.text_input(key=scenario_status.SAVE_REVISION_NAME_KEY).set_value("같은 이름")
        app = _ok(app.run())
        app = _press_and_cut(app, _sidebar_save_button(app))
        app.session_state["test_content_token"] = "편집을 적용한 편집본"
        app = _ok(app.run())
        _sidebar_save_button(app).click()
        app = _ok(app.run())

    assert press.tries == 2
    assert app.session_state[scenario_status.SAVE_FORM_GENERATION_KEY] == 1


def test_a_sidebar_save_whose_activation_fails_says_it_saved_and_reloads_on_the_next_press(
    sidebar_app: AppTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """쓴 뒤 활성화가 실패하면 「저장하지 못했습니다」 가 아니라 저장했다고 알린다(리비전은 이미
    DB 에 있다). 같은 입력으로 다시 누르면 다시 쓰지 않고 든 결과로 불러오기만 다시 한다."""
    writes: list[str] = []
    original_save = FakeRepository.save_revision

    def counted(self: FakeRepository, *args: Any, **kwargs: Any) -> Any:
        writes.append(str(kwargs["revision_name"]))
        return original_save(self, *args, **kwargs)

    monkeypatch.setattr(FakeRepository, "save_revision", counted)
    activate = sidebar_replacements()["activate_saved_revision"]
    attempts: list[int] = []

    def flaky(snapshot: object) -> None:
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("활성화 실패 대역")
        activate(snapshot)

    with patch.object(scenario_status, "activate_saved_revision", flaky):
        app = _open_save(sidebar_app.run())
        app.text_input(key=scenario_status.SAVE_REVISION_NAME_KEY).set_value("불러오기 실패안")
        app = _ok(app.run())
        _sidebar_save_button(app).click()
        app = _ok(app.run())

        errors = [str(item.value) for item in app.error]
        assert any("신규 리비전 r2를 저장했지만" in text for text in errors), errors
        assert not any("저장하지 못했습니다" in text for text in errors), errors
        assert writes == ["불러오기 실패안"]

        _sidebar_save_button(app).click()
        app = _ok(app.run())

    assert writes == ["불러오기 실패안"]
    assert len(attempts) == 2
    assert app.session_state["test_activation_path"] == "저장"
    assert app.session_state[scenario_status.SAVE_FORM_GENERATION_KEY] == 1


def _fill_clone(app: AppTest, name: str) -> None:
    for widget in app.text_input:
        if not str(widget.key or "").startswith("scenario_create_"):
            continue
        value = {"시나리오명": name, "원천 시뮬레이션 코드": "RACE-1"}.get(widget.label)
        widget.set_value(value if value is not None else "끊긴 원천")


def test_a_differently_named_clone_after_an_interrupted_one_creates_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """시나리오 관리 「신규 시나리오 저장」 — 끊긴 첫 복제 뒤 다른 이름의 복제가 만들어지지 않고
    첫 복제의 이름으로 성공이 떴다(2026-10-26 리뷰 — 브라우저 재현과 같은 꼴)."""
    database_path = tmp_path / "scenario.duckdb"
    script = _page_script("app_pages/scenario_management.py", database_path, tmp_path / "eq.duckdb")
    app = _ok(AppTest.from_string(script, default_timeout=120).run())
    app = _ok(app.segmented_control(key=MODE_KEY).set_value(CLONE_MODE).run())
    _fill_clone(app, "끊긴 첫 복제")
    press = _SecondPress()
    monkeypatch.setattr(
        DuckDBScenarioRepository,
        "create_scenario",
        press.wrap(DuckDBScenarioRepository.create_scenario),
    )

    app = _press_and_cut(
        app, next(item for item in app.button if item.label == "신규 시나리오 저장")
    )
    _fill_clone(app, "끊긴 뒤 둘째 복제")
    app = _ok(app.run())
    next(item for item in app.button if item.label == "신규 시나리오 저장").click()
    app = _ok(app.run())

    assert press.tries == 2
    names = {
        item.scenario_name
        for item in DuckDBScenarioRepository(database_path).list_scenarios(include_archived=True)
    }
    assert {"끊긴 첫 복제", "끊긴 뒤 둘째 복제"} <= names
    assert _successes(app, "끊긴 뒤 둘째 복제") == 1
    assert _successes(app, "끊긴 첫 복제") == 0


# 붙여 쓴 표도 적는다 — 멈춤을 건 뒤의 세션 칸 접근은 끊기므로 멈춤 앞에 둔다.
_AVAILABILITY_LOG = _AVAILABILITY_RACE.replace(
    _AVAILABILITY_SAVE,
    _AVAILABILITY_SAVE
    + '        st.session_state.setdefault("race_saved", []).append(data.copy())\n',
)


def test_a_different_paste_after_an_interrupted_one_saves_it() -> None:
    """표준 목표 「붙여넣기 적용」 — 끊긴 첫 붙여넣기 뒤 다른 표를 붙여 누른 적용이 쓰이지 않고
    성공만 떴다(저장값은 첫 표 그대로)."""
    st.cache_data.clear()
    assert _AVAILABILITY_LOG.count("race_saved") == 1
    script = STANDARD_TARGET_SCRIPT.replace(_AVAILABILITY_SAVE, _AVAILABILITY_LOG)
    app = _ok(AppTest.from_string(script, default_timeout=60).run())
    app = _ok(app.button(key="open_standard_target_availability_paste").click().run())
    area = "standard_target_availability_clipboard_text"
    app.text_area(key=area).set_value("공정\tWeeknum\t가용대수\nProcess-B\t26-W32\t3\n")

    app = _press_and_cut(app, next(item for item in app.button if item.label == "붙여넣기 적용"))
    app.text_area(key=area).set_value("공정\tWeeknum\t가용대수\nProcess-B\t26-W32\t7\n")
    app = _ok(app.run())
    next(item for item in app.button if item.label == "붙여넣기 적용").click()
    app = _ok(app.run())

    assert app.session_state["race_writes"] == 2
    saved = app.session_state["race_saved"][-1]
    assert saved["가용대수"].tolist() == [7]
    assert _successes(app, "주차별 가용설비 최신본을 저장했습니다") == 1
    st.cache_data.clear()


@pytest.mark.usefixtures("_fresh_equipment_repository")
def test_a_differently_named_baseline_after_an_interrupted_one_saves_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """「기준선 저장」(콜백) — 끊긴 첫 저장 뒤 다른 이름으로 누른 저장이 쓰이지 않고 첫 기준선
    이름으로 성공이 떴다."""
    database_path, _ = _saved_database(tmp_path)
    app = _run_shortening_page(database_path)
    app = _ok(_name_input(app).set_value("끊긴 첫 기준선").run())
    press = _SecondPress()
    monkeypatch.setattr(
        DuckDBEquipmentRepository,
        "save_shortening_baseline",
        press.wrap(DuckDBEquipmentRepository.save_shortening_baseline),
    )

    app = _press_and_cut(app, _save_button(app))
    app = _ok(_name_input(app).set_value("끊긴 뒤 둘째 기준선").run())
    _save_button(app).click()
    app = _ok(app.run())

    assert press.tries == 2
    names = {
        item.name for item in DuckDBEquipmentRepository(database_path).list_shortening_baselines()
    }
    assert names == {"끊긴 첫 기준선", "끊긴 뒤 둘째 기준선"}
    assert "기준선을 저장했습니다 — 「끊긴 뒤 둘째 기준선」" in _notices(app)
