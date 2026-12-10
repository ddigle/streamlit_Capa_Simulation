# Purpose: 「HOME 설정」 팝업 창구 — 공용 프로필 열하나를 세션 없이 읽고 같은 저장소 메서드로 쓴다.

"""「HOME 설정」 팝업 창구(F01 · F02 ~ F14 — `api-catalog.md`).

- **읽기 하나**(`GET /home/settings`)가 다섯 탭의 재료를 한 번에 낸다 — 공용 프로필 열하나(값 +
  `version` + 제목 옆 버전 줄 글), 팝업이 쓰는 HOME 계산 재료(달 · 공정 선택지 · 확보율 보정 대조 글
  — 지금 `HomeSettingsInputs`), 비교 · 주요 Case 후보, 등급(`read_only`), 화면 글(결정 4 — 문장은
  서버가 짓는다). 덩이(`blocks` — 지문 등록표 `home/settings.*`)도 함께 싣는다.
- **읽기는 쓰지 않는다**(아침 물음 Q9 가). 지금 팝업을 그리는 회차가 스스로 하던 쓰기 셋 — 비교
  리비전 메우기 · 주요 Case 첫 리비전 메우기 · 사라진 시나리오 비우기 — 은 여기서 「보이기만」
  한다(메울 값을 그 칸 값으로 내고 `filled` 표지를 단다). 비교 시나리오 · 주요 Case 시나리오를
  고르는 쓰기는 그 첫 리비전을 **함께** 짝으로 쓰므로 메울 일이 생기지 않는다. 그 밖의 길로 사라진
  시나리오를 가리키는 칸은 사람이 그 칸을 다시 고를 때 고쳐진다.
- **쓰기는 지금 화면이 부르는 저장소 메서드 그대로**(결정 1 — 지금 화면에 다시 잇지 않음)이고, 저장
  전 검증 · 합치기(보이는 달만 갈아 끼움 · 조회기간 밖 지움 · 저장본과 합친 Past Data)도 지금 화면
  모듈의 함수 · 글을 그대로 들인다(처리기 안에서 — 그 모듈이 아직 Streamlit 을 끌고 온다). 답은
  `saved`(저장됨) · `unchanged`(바뀐 것 없음 — 새 버전을 만들지 않음) 둘이고, 거절은 403(등급 —
  `grades.REFUSALS`) · 409(겹침 — `ProfileVersionConflict`) · 422(값 — `ValueError`)다. 저장 뒤 ·
  겹침 뒤 모두 그 프로필 캐시를 비운다(지금 화면과 같다 — 다음 읽기가 남의 새 값을 보게).
- **등급 벽은 서버다.** 저장소 표지(`@audited("data_profile_save")` → `home.settings`)가 이미
  벽이고, 처리기는 그 앞에서 `grades.require` 로 한 번 더 막아 값 검증보다 먼저 거절한다.
- **대조 없던 셋**(선행 B/O · 선행 입고 실적 · Past Data — 아침 물음 Q3 가): 저장소 메서드에
  `expected_version` 자리가 없어 이 모듈의 잠금 하나 안에서 「다시 읽어 견줌 → 씀」 을 한다. 새 서버
  프로세스 안에서만 원자적이다(지금 앱 · 스크립트의 쓰기와는 견주지 못한다).
- **화면 값**(조회기간 · 리비전 · HOME 토글 셋)은 질의로 받는다 — `source` · `from` · `to` 는 다른
  화면 창구와 같고, `past` · `edp` · `execution` 은 HOME 「LOB 표시 조건」 토글(브라우저 값 — 비우면
  지금 앱 기본값)이다. 달 · 공정 선택지는 HOME 계산과 같은 함수로 짓는다 — HOME 계산 조립을 서버로
  떼는 일(HOME 보기 갈래)이 끝나면 그쪽 함수로 바꾼다.
"""

from __future__ import annotations

import math
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.api import calc_entry
from capa_simulation.api.write_gate import tab_wrote

SCREEN: Final = "home"
BLOCK_PREFIX: Final = "home/settings."
DEFAULT_SOURCE: Final = "웹 직접 편집"
PAST_DEFAULT_SOURCE: Final = "웹 붙여넣기"
# HOME 「LOB 표시 조건」 토글 기본값(`home_state.HOME_TOGGLE_DEFAULTS` — Past Data 만 켜짐).
TOGGLE_QUERY: Final = {"past": True, "edp": False, "execution": False}
# 대조 없던 저장 셋을 한 프로세스 안에서 「다시 읽어 견줌 → 씀」 으로 묶는 잠금(Q3 가).
_COMPARE_LOCK: Final = threading.Lock()
# 주요 Case 칸 번호(`services.main_cases.MAIN_CASE_NUMBERS`).
CASE_NUMBERS: Final = (1, 2)


class Refused(Exception):
    """창구가 그대로 상태 코드 · 짧은 글로 내는 거절."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


# --------------------------------------------------------------------------- 공통
def _database() -> str:
    from capa_simulation.api.app import database

    return database()


def _envelope(data: Any, *, status: int = 200) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope(data, status=status)


def _refusal(status: int, code: str, message: str) -> JSONResponse:
    from capa_simulation.api.app import refusal

    return refusal(status, code, message)


def _plain(exc: BaseException) -> str:
    """오류 글 — 지금 화면 `bootstrap_error_message` 와 같은 갈래(JSON 이라 마크다운 막음 없음)."""
    from capa_simulation.page_bootstrap import bootstrap_error_message

    return bootstrap_error_message(exc, markdown=False)


def _require_grade() -> None:
    """HOME 설정 쓰기 벽 — 등급이 모자라면 감사 한 줄을 남기고 403(저장소 벽보다 먼저)."""
    from capa_simulation.auth import grades

    try:
        grades.require("home.settings")
    except grades.GradeDenied as exc:
        raise Refused(403, "grade", grades.refusal_text("home.settings")) from exc
    except grades.SignInEnded as exc:
        raise Refused(403, "signed_out", grades.SIGNED_OUT_TEXT) from exc


def _read_only() -> bool:
    from capa_simulation.auth import request_context

    return not request_context.screen_allowed("home.settings")


def _repository() -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    return get_scenario_repository(_database())


async def _body(request: Request) -> dict[str, Any]:
    try:
        payload = await request.json()
    except ValueError as exc:
        raise Refused(422, "bad_body", "본문이 JSON 이 아닙니다.") from exc
    if not isinstance(payload, dict):
        raise Refused(422, "bad_body", "본문 꼴이 다릅니다.")
    return payload


def _int(payload: Mapping[str, Any], name: str) -> int:
    value = payload.get(name)
    if isinstance(value, bool) or not isinstance(value, int):
        raise Refused(422, "bad_body", f"{name} 칸이 정수가 아닙니다.")
    return value


def _text(payload: Mapping[str, Any], name: str, default: str = "") -> str:
    value = payload.get(name, default)
    if value is None:
        return default
    if not isinstance(value, str):
        raise Refused(422, "bad_body", f"{name} 칸이 글이 아닙니다.")
    return value


def _number(value: Any) -> float | None:
    """표 칸 값 — 빈칸 · 글자 못 읽음은 None(지금 화면 `pd.to_numeric(errors="coerce")` 와 같다)."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return None if math.isnan(float(value)) else float(value)
    if isinstance(value, str):
        text = value.strip().replace(",", "")
        if not text:
            return None
        try:
            parsed = float(text)
        except ValueError:
            return None
        return None if math.isnan(parsed) else parsed
    return None


def _saved(message: str, profile: Any, **extra: Any) -> JSONResponse:
    return _envelope(
        {"status": "saved", "message": message, "version": int(profile.version), **extra}
    )


def _unchanged(message: str, version: int) -> JSONResponse:
    return _envelope({"status": "unchanged", "message": message, "version": int(version)})


def _write_route(handler: Callable[[dict[str, Any]], JSONResponse]) -> Callable[..., Any]:
    """쓰기 처리기 — 본문을 읽고(비동기) 저장소 일은 스레드 풀 일꾼 하나가 처음부터 끝까지 돈다
    (스레드 로컬 — 등급 깊이 · 감사 깊이 · DB 핀이 섞이지 않게, `app.py` 머리말)."""
    from starlette.concurrency import run_in_threadpool

    async def route(request: Request) -> JSONResponse:
        try:
            payload = await _body(request)
            payload["__path"] = dict(request.path_params)
            return await run_in_threadpool(_guarded, handler, payload)
        except Refused as exc:
            return _refusal(exc.status, exc.code, exc.message)

    return route


def _guarded(handler: Callable[[dict[str, Any]], JSONResponse], payload: dict[str, Any]) -> Any:
    from capa_simulation.auth import grades
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict

    try:
        _require_grade()
        return handler(payload)
    except Refused as exc:
        return _refusal(exc.status, exc.code, exc.message)
    except calc_entry.SourceError as exc:
        return _refusal(exc.status, exc.code, exc.message)
    except grades.GradeDenied:
        return _refusal(403, "grade", grades.refusal_text("home.settings"))
    except grades.SignInEnded:
        return _refusal(403, "signed_out", grades.SIGNED_OUT_TEXT)
    except ProfileVersionConflict as exc:
        return _refusal(409, "conflict", _plain(exc))
    except ValueError as exc:
        return _refusal(422, "invalid", _plain(exc))


def _caption(profile: Any, *, empty: str, detail: str | None = None) -> str:
    """제목 옆 버전 줄 — `profile_caption.profile_version_caption` 과 같은 꼴(평문 — 출처를
    마크다운으로 막지 않는다. 화면이 글자로 그린다)."""
    from capa_simulation.components.profile_caption import (
        CAPTION_SEPARATOR,
        VERSION_CAPTION_PREFIX,
    )

    if int(profile.version) == 0:
        return f"{VERSION_CAPTION_PREFIX}없음{CAPTION_SEPARATOR}{empty}"
    parts = [f"v{int(profile.version)}"]
    if detail is not None:
        parts.append(detail)
    if str(profile.source).strip():
        parts.append(str(profile.source))
    if profile.updated_at is not None:
        parts.append(format(profile.updated_at, "%Y-%m-%d %H:%M"))
    return VERSION_CAPTION_PREFIX + CAPTION_SEPARATOR.join(parts)


def _month_labels(months: Sequence[int]) -> str:
    from capa_simulation.services.month_columns import month_label

    return ", ".join(month_label(int(month)) for month in months)


def _conflict(label: str, expected: int, stored: int) -> Exception:
    """대조 없던 셋의 겹침 거절 — 저장소 대조(`require_profile_version`)와 같은 글."""
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
    from capa_simulation.services.korean_particle import with_object_particle

    return ProfileVersionConflict(
        f"다른 사용자가 먼저 {with_object_particle(label)} 저장해 이번 저장은 반영하지 "
        f"않았습니다(편집 시작 v{int(expected)} · 지금 v{stored}). 최신 저장본을 "
        "확인한 뒤 다시 저장하세요.",
        expected=int(expected),
        stored=stored,
    )


# --------------------------------------------------------------------------- 화면 글
def texts() -> dict[str, Any]:
    """화면 글 — 지금 화면 모듈의 상수 · 글자 그대로(결정 4 · 결정 9). 브라우저는 그리기만 한다."""
    from capa_simulation.components import home_main_cases as cases
    from capa_simulation.components import home_preference as pref
    from capa_simulation.components import home_settings as box
    from capa_simulation.components import past_data_management as past
    from capa_simulation.components import process_group_editor as group
    from capa_simulation.components.table_toolbar import CSV_TEMPLATE_LABEL as csv_template_label
    from capa_simulation.home_state import HOME_SETTINGS_TAB_LABELS
    from capa_simulation.services.key_process import KEY_PROCESS_LIMIT, PRESET_NAME_LIMIT
    from capa_simulation.services.securement_threshold import threshold_range_text

    return {
        "title": box.SETTINGS_TITLE,
        "box_help": box.SETTINGS_HELP,
        "pending_help": box.PENDING_HELP,
        "stopped_help": box.STOPPED_HELP,
        "tabs": [_icon_label(label) for label in HOME_SETTINGS_TAB_LABELS],
        "shared_save_help": pref.SHARED_SAVE_HELP,
        "note_label": "변경 메모",
        "grid_bad": "못 읽은 칸이 있습니다 — 수로 적거나 비웁니다.",
        "dimension": pref.DIMENSION_COLUMN,
        "threshold": {
            "title": "확보율 판정 기준",
            "icon": "rule",
            "save": "판정 기준 저장",
            "note_placeholder": _placeholder("27년 이후 확보 기준 120% 적용"),
            "secure_label": "기본 확보 기준(%)",
            "warning_label": "기본 경고 기준(%)",
            "secure_help": (
                f"확보율이 이 값 이상이면 확보입니다({threshold_range_text()} 의 정수 % — "
                "소수를 치면 사사오입한 정수로 보이고 저장합니다, 109.5 → 110). 확보율은 "
                "소수 첫째 자리에서 반올림해 견줍니다 — 110 이면 109.5% 도 확보이고 여유는 "
                "0 으로 적습니다. 월별 표에서 비워 둔 달은 이 값을 씁니다."
            ),
            "warning_help": (
                "이 값 미만은 부족, 이 값 이상·확보 기준 미만은 경고입니다"
                f"({threshold_range_text()} 의 정수 % — 소수는 사사오입, 확보 기준과 같이 "
                "반올림해 견줍니다)."
            ),
            "month_help": pref.MONTH_THRESHOLD_HELP,
            "rows": [_secure_label(), _warning_label()],
            "no_months": "조회기간에 계획이 있는 달이 없어 월별 칸이 없습니다.",
            "clear_outside_help": pref.THRESHOLD_CLEAR_OUTSIDE_HELP,
        },
        "advance_load": _monthly_texts(pref._ADVANCE_LOAD_EDITOR, icon="fast_forward"),
        "advance_shipment": _monthly_texts(pref._ADVANCE_SHIPMENT_EDITOR, icon="local_shipping"),
        "monthly_no_months": "조회기간에 계획이 있는 달이 없어 입력할 칸이 없습니다.",
        "execution": {
            "title": "확보율 보정",
            "icon": "exposure",
            "save": "확보율 보정 저장",
            "note_placeholder": _placeholder("26.07 Wafer Mount 비가동 3대"),
            "columns": ["년월", "공정", "증감 확보율(%)", "비고"],
            "no_rows": "조회기간에 계산된 공정이 없어 입력할 칸이 없습니다.",
            "add_row": "줄 더하기",
            "remove_row": "줄 지우기",
        },
        "summary": {
            "title": "Capa 요약",
            "icon": "summarize",
            "save": "Capa 요약 저장",
            "placeholder": "예: 9월 물량 확정 전 잠정 계획입니다. B/N 은 SAM 기준.",
        },
        "top5": {
            "title": "B/N Top5 확보율 구간",
            "icon": "straighten",
            "save": "확보율 구간 저장",
            "min_label": "하한(%)",
            "max_label": "상한(%)",
        },
        "key_process": {
            "title": "주요공정 히트맵 프리셋",
            "icon": "dataset",
            "target_label": "고칠 프리셋",
            "new_preset": pref.NEW_KEY_PROCESS_PRESET,
            "default_label": pref.DEFAULT_PRESET_LABEL,
            "default_help": pref.DEFAULT_PRESET_HELP,
            "save": "프리셋 저장",
            "name_label": "프리셋 이름",
            "name_placeholder": "예: A 그룹",
            "name_limit": PRESET_NAME_LIMIT,
            "processes_label": "공정",
            "processes_placeholder": (
                f"공정을 고르세요 (최대 {KEY_PROCESS_LIMIT}개 · 고른 차례가 행 순서)"
            ),
            "process_limit": KEY_PROCESS_LIMIT,
            "absent_help": pref.ABSENT_KEY_PROCESS_HELP,
            "make_default": "기본으로",
            "make_default_help": pref.PRESET_DEFAULT_HELP,
            "make_default_locked": pref.PRESET_DEFAULT_LOCKED_HELP,
            "delete": "프리셋 삭제",
            "delete_locked": pref.PRESET_DELETE_LOCKED_HELP,
            "delete_confirm": "{name} 삭제 확인",
        },
        "process_group": {
            "title": group.PROCESS_GROUP_TITLE.split(" ", 2)[-1],
            "icon": "category",
            "save": group.PROCESS_GROUP_SAVE_LABEL,
            "note_placeholder": _placeholder("DEMO_MOLD 를 PKG 로"),
            "columns": ["공정", group.PROCESS_GROUP_TITLE.split(" ", 2)[-1]],
            "absent_mark": group.ABSENT_MARK,
            "absent_help": group.ABSENT_PROCESS_GROUP_HELP,
            "no_rows": group.NO_PROCESS_CAPTION,
        },
        "comparison": {
            "title": "비교 시나리오",
            "icon": "compare_arrows",
            "scenario_label": "비교 시나리오",
            "revision_label": "비교 리비전",
            "unset": "선택 안 함",
            "no_scenarios": "저장된 시나리오가 없습니다.",
            "no_revisions": "선택한 시나리오에 저장된 리비전이 없습니다.",
        },
        "main_cases": {
            "title": cases.MAIN_CASE_TITLE,
            "icon": "star",
            "official_help": cases.OFFICIAL_SLOT_HELP,
            "scenario_label": "시나리오",
            "revision_label": "리비전",
            "idle_revision": cases.IDLE_REVISION_CHOICE,
            "no_revisions": "고른 시나리오에 저장된 리비전이 없습니다.",
            "overlap_label": cases.MAIN_CASE_OVERLAP_LABEL,
            "overlap_help": cases.MAIN_CASE_OVERLAP_HELP,
        },
        "past": {
            "title": "과거 구간",
            "icon": "history",
            "save": "과거 구간 저장",
            "note_placeholder": _placeholder("25년 실적 반영"),
            "save_help": f"{past.PAST_REPLACE_NOTICE} {past.PAST_SHARED_HELP}",
            "save_locked": "읽어 둔 표가 없습니다. 아래 표의 「Excel 붙여넣기」로 먼저 읽으세요.",
            "paste": "Excel 붙여넣기",
            "read": "붙여넣기 읽기",
            "close": "닫기",
            "template": csv_template_label,
            "replace_notice": past.PAST_REPLACE_NOTICE,
            "saved": "과거 구간을 공용 설정으로 저장했습니다.",
        },
    }


def _icon_label(text: str) -> dict[str, str]:
    """「:material/rule: 판정 기준」 → {icon, label} — 화면이 아이콘 글꼴로 그린다."""
    import re

    found = re.match(r"^:material/([a-z_]+):\s*(.*)$", text)
    if found is None:
        return {"icon": "", "label": text}
    return {"icon": found.group(1), "label": found.group(2)}


def _placeholder(example: str) -> str:
    from capa_simulation.components.saved_note import note_placeholder

    return str(note_placeholder(example))


def _secure_label() -> str:
    from capa_simulation.services.securement_threshold import SECURE_COLUMN

    return str(SECURE_COLUMN)


def _warning_label() -> str:
    from capa_simulation.services.securement_threshold import WARNING_COLUMN

    return str(WARNING_COLUMN)


def _monthly_texts(editor: Any, *, icon: str) -> dict[str, Any]:
    from capa_simulation.components import home_preference as pref

    return {
        "title": editor.title.split(": ", 1)[-1],
        "icon": icon,
        "save": editor.save_label,
        "note_placeholder": editor.placeholder,
        "row_label": editor.row_label,
        "saved": editor.saved_message,
        "unchanged": editor.unchanged_message,
        # 두 편집기가 같이 쓰는 「구분」 칸 폭(px) — 지금 `_MONTHLY_AMOUNT_LABEL_WIDTH_PX`
        # (가장 긴 행 이름 글 폭 + 20). small(75)이면 「선행 입고 실적」 이 잘린다.
        "key_width": int(pref._MONTHLY_AMOUNT_LABEL_WIDTH_PX),
    }


# --------------------------------------------------------------------------- HOME 계산 재료
@dataclass(frozen=True)
class Inputs:
    """팝업이 쓰는 HOME 계산 재료 — 지금 `HomeSettingsInputs` 와 같은 뜻."""

    months: tuple[int, ...]
    process_options: tuple[str, ...]
    unmatched: Any
    clamped: Any
    stopped: str | None = None


def _toggles(request: Request) -> dict[str, bool]:
    out: dict[str, bool] = {}
    for name, default in TOGGLE_QUERY.items():
        raw = request.query_params.get(name)
        out[name] = default if raw is None or raw == "" else raw in ("1", "true", "on")
    return out


def compute_inputs(source: Any, selected: tuple[int, int], toggles: Mapping[str, bool]) -> Inputs:
    """HOME 계산과 같은 함수 · 같은 차례로 달 · 공정 선택지 · 보정 대조 표를 짓는다
    (`app_pages/home.py` — 과거 구간으로 넓힌 기간 · HOME 계산 · 과거 합치기 · 확보율 보정 ·
    표시순서). 계산이 멈추면 `stopped`(상자 잠금 — 지금 화면의 계산 멈춤 회차와 같다)."""
    import pandas as pd

    from capa_simulation.components.home_settings import STOPPED_HELP
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.cache import (
        load_global_execution_capacity,
        load_global_past_data,
        load_global_route_load_exceptions,
    )
    from capa_simulation.services.display_order import apply_display_order, prepare_display_order
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_SECUREMENT
    from capa_simulation.services.execution_capacity import (
        apply_execution_adjustment,
        clamped_execution_adjustments,
        empty_execution_capacity,
        unmatched_execution_adjustments,
    )
    from capa_simulation.services.month_filter import available_month_range
    from capa_simulation.services.past_data import (
        display_month_range,
        merge_past_frame,
        merge_past_months,
    )
    from capa_simulation.services.simulation_cache import (
        build_home_simulation_cache_key,
        get_home_lob_without_edp,
        get_home_simulation,
    )

    database = source.database
    references = dict(source.reference_tables)
    active = source.active
    try:
        stored_past = load_global_past_data(database)
        past = stored_past
        if not toggles["past"]:
            past = replace(
                stored_past,
                version=0,
                monthly=stored_past.monthly.iloc[:0],
                plan_detail=stored_past.plan_detail.iloc[:0],
                securement=stored_past.securement.iloc[:0],
            )
        past_months = [int(value) for value in past.monthly["생산계획년월"]]
        source_range = available_month_range(references["RQ_PKG_PLAN"], "RQ_PKG_PLAN")
        shown = display_month_range(selected, source_range, past_months)
        if shown.empty:
            return Inputs((), (), None, None, STOPPED_HELP)
        start, end = shown.start, shown.end
        route = load_global_route_load_exceptions(database)
        key = build_home_simulation_cache_key(
            reference_version=source.reference_version,
            scenario_token=str(active["content_token"]),
            start_month=start,
            end_month=end,
            display_order=references["RQ_DISPLAY_ORDER"],
            route_exceptions=route.declaration,
        )
        density, _detail, _wafer, rate, _assumed, _volume = get_home_simulation(
            cache_key=key,
            _tables=active["tables"],
            _display_order=references["RQ_DISPLAY_ORDER"],
            _reference_tables=references,
        )
        if not toggles["edp"]:
            density = get_home_lob_without_edp(
                cache_key=key,
                _tables=active["tables"],
                _display_order=references["RQ_DISPLAY_ORDER"],
            )[0]
        density = merge_past_months(
            density,
            past.monthly,
            value_columns={"Density": "부하량"},
            start_month=start,
            end_month=end,
        )
        rate = merge_past_frame(rate, past.securement, start_month=start, end_month=end)
        execution = load_global_execution_capacity(database)
        rows = execution.rows if toggles["execution"] else empty_execution_capacity()
        unmatched = unmatched_execution_adjustments(rate, rows)
        rate = apply_execution_adjustment(rate, rows)
        clamped = clamped_execution_adjustments(rate)
        names = tuple(sorted(rate["공정"].astype("string").str.strip().dropna().unique().tolist()))
        ordered = apply_display_order(
            pd.DataFrame({"공정": list(names)}),
            prepare_display_order(references["RQ_DISPLAY_ORDER"]),
            PAGE_CALCULATION,
            TAB_SECUREMENT,
        )["공정"]
        return Inputs(
            tuple(int(value) for value in density["생산계획년월"]),
            tuple(str(value) for value in ordered.astype(str).tolist()),
            unmatched,
            clamped,
        )
    except BOOTSTRAP_ERRORS:
        return Inputs((), (), None, None, STOPPED_HELP)


def _execution_notices(inputs: Inputs, labels: Any) -> list[dict[str, str]]:
    """확보율 보정 표 밑 입력 곁 경고 둘(`home_preference._render_execution_notices` 와 같은 글)."""
    from capa_simulation.services.month_columns import month_label

    out: list[dict[str, str]] = []
    unmatched, clamped = inputs.unmatched, inputs.clamped
    if unmatched is not None and not unmatched.empty:
        examples = ", ".join(
            f"{month_label(int(month))}·{labels.label(process)}"
            for month, process in zip(
                unmatched["생산계획년월"].head(5), unmatched["공정"].head(5), strict=True
            )
        )
        out.append(
            {
                "icon": "link_off",
                "text": (
                    f"이번 시나리오·조회기간에 짝이 없어 반영되지 않은 행 {len(unmatched)}건: "
                    f"{examples}"
                ),
            }
        )
    if clamped is not None and not clamped.empty:
        out.append(
            {
                "icon": "vertical_align_bottom",
                "text": f"조정 결과가 0% 아래로 내려가 0 에서 자른 행 {len(clamped)}건",
            }
        )
    return out


# --------------------------------------------------------------------------- 읽기 조각
def _threshold_view(profile: Any, months: Sequence[int]) -> dict[str, Any]:
    from capa_simulation.components.home_preference import (
        _cell_percent,
        _exact_percent,
        _percent_value,
        _threshold_detail,
        _thresholds_by_month,
    )

    stored = _thresholds_by_month(profile)
    outside = sorted(set(stored) - {int(month) for month in months})
    return {
        "version": int(profile.version),
        "caption": _caption(
            profile,
            empty=(
                f"아직 저장하지 않아 {profile.fallback} 값"
                f"(확보 {_exact_percent(profile.default_secure)} · 경고 "
                f"{_exact_percent(profile.default_warning)})을 씁니다"
            ),
            detail=_threshold_detail(profile),
        ),
        "secure": _percent_value(profile.default_secure),
        "warning": _percent_value(profile.default_warning),
        "monthly": [
            [_cell_percent(stored.get(int(month)), 0), _cell_percent(stored.get(int(month)), 1)]
            for month in months
        ],
        "outside": (
            {
                "count": len(outside),
                "label": (
                    f"조회기간 밖 월별 기준 {len(outside):,}개월 지우기({_month_labels(outside)})"
                ),
            }
            if outside
            else None
        ),
    }


def _monthly_view(
    profile: Any, stored: Mapping[int, float], months: Sequence[int], empty: str
) -> dict[str, Any]:
    from capa_simulation.components.home_preference import HIDDEN_MONTHS_HELP

    outside = sorted(set(stored) - {int(month) for month in months})
    return {
        "version": int(profile.version),
        "caption": _caption(profile, empty=empty),
        "values": [float(stored.get(int(month), 0.0)) for month in months],
        "hidden": (
            {
                "label": f"조회기간 밖 {len(outside):,}개월",
                "help": HIDDEN_MONTHS_HELP.format(labels=_month_labels(outside)),
            }
            if outside
            else None
        ),
    }


def _execution_view(profile: Any) -> dict[str, Any]:
    from capa_simulation.components.home_preference import _execution_editor_frame

    frame = _execution_editor_frame(profile)
    rows = []
    for record in frame.to_dict("records"):
        delta = _number(record.get("증감 확보율"))
        note = record.get("비고")
        rows.append(
            {
                "month": None
                if record.get("생산계획년월") is None
                else int(record["생산계획년월"]),
                "process": None if record.get("공정") is None else str(record["공정"]),
                "delta": delta,
                "note": ""
                if note is None or (isinstance(note, float) and math.isnan(note))
                else str(note),
            }
        )
    return {
        "version": int(profile.version),
        "caption": _caption(profile, empty="아직 넣은 확보율 보정이 없습니다"),
        "rows": rows,
    }


def _top5_view(profile: Any) -> dict[str, Any]:
    from capa_simulation.services.korean_particle import with_object_particle

    return {
        "version": int(profile.version),
        "caption": _caption(
            profile,
            empty=(
                f"기본값 {profile.min_rate:.0%}~"
                f"{with_object_particle(f'{profile.max_rate:.0%}')} 씁니다"
            ),
        ),
        "min": round(float(profile.min_rate) * 100, 6),
        "max": round(float(profile.max_rate) * 100, 6),
    }


def _key_process_view(profile: Any, process_options: Sequence[str], labels: Any) -> dict[str, Any]:
    names = list(profile.preset_names)
    known = set(process_options)
    stored = [process for _name, processes in profile.presets for process in processes]
    absent = [process for process in dict.fromkeys(stored) if process not in known]
    choices = [*process_options, *absent]
    base = labels.unique_format_func(choices)
    return {
        "version": int(profile.version),
        "caption": _caption(
            profile, empty="아직 만든 프리셋이 없습니다", detail=f"{len(profile.presets)}개 프리셋"
        ),
        "presets": [
            {"name": name, "processes": list(processes)} for name, processes in profile.presets
        ],
        "default": names[0] if names else None,
        "options": [
            {
                "value": process,
                "label": base(process) if process in known else f"{base(process)} · 이 화면에 없음",
                "absent": process not in known,
            }
            for process in choices
        ],
        "values": [
            {
                "name": name,
                "text": " · ".join(labels.label(process) for process in profile.processes_of(name)),
            }
            for name in names
        ],
    }


def _process_group_view(
    profile: Any, process_options: Sequence[str], labels: Any
) -> dict[str, Any]:
    from capa_simulation.components.process_group_editor import ABSENT_MARK, PROCESS_GROUP_EMPTY
    from capa_simulation.services.process_group import (
        PROCESS_GROUP_COLUMNS,
        PROCESS_GROUPS,
        process_group_editor_frame,
    )

    table, outside = process_group_editor_frame(profile.assignments, process_options)
    processes = [str(process) for process in table[PROCESS_GROUP_COLUMNS[0]]]
    base = labels.unique_format_func(processes)
    absent = frozenset(outside)
    rows = []
    for process, group in zip(processes, table[PROCESS_GROUP_COLUMNS[1]].tolist(), strict=True):
        rows.append(
            {
                "process": process,
                "label": f"{base(process)}{ABSENT_MARK}" if process in absent else base(process),
                "group": None if group is None else str(group),
                "absent": process in absent,
            }
        )
    return {
        "version": int(profile.version),
        "caption": _caption(profile, empty=PROCESS_GROUP_EMPTY),
        "groups": list(PROCESS_GROUPS),
        "rows": rows if process_options else [],
        "has_absent": bool(absent),
    }


def _revision_options(revisions: Sequence[Any]) -> list[dict[str, str]]:
    from capa_simulation.components.revision_label import revision_label

    return [{"id": item.revision_id, "label": revision_label(item)} for item in revisions]


def _comparison_view(repository: Any, database: str, active_revision: str | None) -> dict[str, Any]:
    """비교 시나리오 상자 — 공용 프로필 값(지금 앱이 새 세션에 심는 값)을 보인다. 리비전 칸이 그
    시나리오의 것이 아니면 첫 리비전을 「보이기만」 한다(Q9 가 — 쓰지 않음 · `filled`)."""
    from capa_simulation.components.home_preference import (
        COMPARISON_ACTIVE_LABEL,
        COMPARISON_SAME_HELP,
        COMPARISON_SAME_LABEL,
    )
    from capa_simulation.components.revision_label import revision_label
    from capa_simulation.persistence.cache import load_global_comparison_scenario

    profile = load_global_comparison_scenario(database)
    scenarios = list(repository.list_scenarios())
    by_id = {item.scenario_id: item for item in scenarios}
    view: dict[str, Any] = {
        "scenarios": [{"id": item.scenario_id, "name": item.scenario_name} for item in scenarios],
        "scenario_id": None,
        "revision_id": None,
        "revisions": [],
        "filled": False,
        "note": None,
        "version": int(profile.version),
    }
    if profile.scenario_id is None or profile.scenario_id not in by_id:
        return view
    revisions = list(repository.list_revisions(profile.scenario_id))
    view["scenario_id"] = profile.scenario_id
    view["revisions"] = _revision_options(revisions)
    known = {item.revision_id for item in revisions}
    chosen = profile.revision_id
    if revisions and chosen not in known:
        chosen = revisions[0].revision_id
        view["filled"] = True
    view["revision_id"] = chosen if revisions else None
    active = next((item for item in revisions if item.revision_id == active_revision), None)
    if active is not None:
        if chosen == active.revision_id:
            view["note"] = {
                "label": COMPARISON_SAME_LABEL,
                "text": COMPARISON_ACTIVE_LABEL,
                "help": COMPARISON_SAME_HELP,
            }
        else:
            view["note"] = {
                "label": COMPARISON_ACTIVE_LABEL,
                "text": revision_label(active),
                "help": None,
            }
    return view


def _main_cases_view(repository: Any, database: str) -> dict[str, Any]:
    """주요 Case 상자 — 쓰지 않는다(Q9 가). 사라진 시나리오를 가리키는 칸은 「지정 안 함」 으로,
    어긋난 리비전은 첫 리비전으로 보이기만 한다(지금 숨은 회차 `_render_hidden` 과 같은 꼴)."""
    from capa_simulation.components.home_main_cases import unset_choice_label
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.cache import load_global_main_cases
    from capa_simulation.services.main_cases import (
        case_title,
        main_case_overlap_notes,
        official_slot_label,
    )

    official = repository.latest_official_release()
    scenarios = list(repository.list_scenarios())
    by_id = {item.scenario_id: item for item in scenarios}
    profile = load_global_main_cases(database)
    unset = unset_choice_label(item.scenario_name for item in scenarios)
    cases: list[dict[str, Any]] = []
    for case_no in CASE_NUMBERS:
        scenario_id, revision_id = profile.case(case_no)
        entry: dict[str, Any] = {
            "case_no": case_no,
            "head": f"슬롯 {case_no + 1} · {case_title(case_no)}",
            "seen": [scenario_id, revision_id],
            "scenario_id": None,
            "revision_id": None,
            "revisions": [],
            "filled": False,
            "vanished": scenario_id is not None and scenario_id not in by_id,
            "error": None,
        }
        if scenario_id is not None and scenario_id in by_id:
            entry["scenario_id"] = scenario_id
            try:
                revisions = list(repository.list_revisions(scenario_id))
            except BOOTSTRAP_ERRORS as exc:
                entry["error"] = _plain(exc)
                revisions = []
            entry["revisions"] = _revision_options(revisions)
            known = {item.revision_id for item in revisions}
            chosen = revision_id
            if revisions and chosen not in known:
                chosen = revisions[0].revision_id
                entry["filled"] = True
            entry["revision_id"] = chosen if revisions else None
        cases.append(entry)
    notes = main_case_overlap_notes(
        official_revision_id=None if official is None else official.revision_id,
        cases=[(item["scenario_id"], item["revision_id"]) for item in cases],
    )
    official_text = "아직 없음" if official is None else official_slot_label(official)
    return {
        "version": int(profile.version),
        "caption": _caption(profile, empty="아직 지정한 주요 Case 가 없습니다."),
        "official": f"슬롯 1 · 공식버전: {official_text}",
        "scenarios": [{"id": item.scenario_id, "name": item.scenario_name} for item in scenarios],
        "unset": unset,
        "cases": cases,
        "overlaps": list(notes),
    }


def _past_opening(spec: Any) -> dict[str, Any]:
    """붙여넣기 칸을 편 회차의 알림(`PA-01` — 지금 `paste_form.announce_on_open`): 되돌릴 수 없는
    덮어쓰기와 그 표의 양식 규칙. 칸 안에는 글을 두지 않는다(UI-NTF-09)."""
    from capa_simulation import alerts
    from capa_simulation.components.past_data_management import PAST_REPLACE_NOTICE
    from capa_simulation.components.paste_form import PASTE_OPENING_ALERT

    entry = alerts.spec(PASTE_OPENING_ALERT)
    plain = alerts.plain_text(f"{PAST_REPLACE_NOTICE} {spec.caption}")
    return {
        "code": PASTE_OPENING_ALERT,
        "kind": entry.kind,
        "level": entry.level,
        "short": alerts.short_text(plain),
        "full": plain,
        "flash": "warning",
    }


def past_template(name: str) -> tuple[str, bytes]:
    """`Past Data` 붙여넣기 칸 작업 줄의 「CSV 양식 다운로드」 — 저장본(비면 예시 행)을 양식으로
    (지금 `past_table_csv` · 파일 이름 `PAST_<표>.csv`)."""
    from capa_simulation.persistence.cache import load_global_past_data
    from capa_simulation.services.past_data import past_sample_rows, past_table_to_csv

    spec = _past_spec(name)
    profile = load_global_past_data(_database())
    stored = {"월별": profile.monthly, "계획": profile.plan_detail, "확보율": profile.securement}
    frame = stored[spec.name]
    body = past_table_to_csv(
        frame if not frame.empty else past_sample_rows(spec.columns), spec.columns
    )
    return f"PAST_{spec.name}.csv", body


def _past_view(profile: Any) -> dict[str, Any]:
    from capa_simulation.components.past_data_management import PAST_TABLE_SPECS

    stored = {"월별": profile.monthly, "계획": profile.plan_detail, "확보율": profile.securement}
    return {
        "version": int(profile.version),
        "caption": _caption(profile, empty="아직 넣은 과거 구간이 없습니다"),
        "tables": [
            {
                "name": spec.name,
                "title": spec.title,
                "icon": spec.icon.removeprefix(":material/").removesuffix(":"),
                "columns": list(spec.columns),
                "caption": spec.caption,
                "opening": _past_opening(spec),
                "count": len(stored[spec.name]),
                "rows": _frame_rows(stored[spec.name], spec.columns),
            }
            for spec in PAST_TABLE_SPECS
        ],
    }


def _frame_rows(frame: Any, columns: Sequence[str]) -> list[list[Any]]:
    rows: list[list[Any]] = []
    for record in frame.loc[:, list(columns)].itertuples(index=False, name=None):
        rows.append([_json_cell(value) for value in record])
    return rows


def _json_cell(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return None if math.isnan(value) else value
    try:
        import numpy as np

        if isinstance(value, np.integer):
            return int(value)
        if isinstance(value, np.floating):
            number = float(value)
            return None if math.isnan(number) else number
    except ImportError:  # pragma: no cover — numpy 는 늘 있다
        pass
    text = str(value)
    return None if text in ("<NA>", "nan", "NaT") else text


# --------------------------------------------------------------------------- 읽기 창구
def _open(request: Request) -> tuple[Any, tuple[int, int]] | tuple[None, tuple[int, int]]:
    query = request.query_params
    ref = calc_entry.parse_source(query.get("source"))
    try:
        source = calc_entry.open_source(_database(), ref)
    except calc_entry.NoRevision:
        return None, calc_entry.default_period(query.get("from"), query.get("to"))
    return source, calc_entry.selected_period(source, query.get("from"), query.get("to"))


def settings_data(request: Request) -> dict[str, Any]:
    """F01 응답 `data` — 다섯 탭 재료 · 화면 글 · 등급 · 지문 덩이."""
    from capa_simulation.api.app import served_meta
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.persistence.cache import (
        load_global_advance_load,
        load_global_advance_shipment,
        load_global_execution_capacity,
        load_global_key_process,
        load_global_past_data,
        load_global_process_group,
        load_global_securement_threshold,
        load_global_summary_note,
        load_global_top5_band,
    )
    from capa_simulation.services.advance_load import ADVANCE_LOAD_VALUE_COLUMN
    from capa_simulation.services.advance_shipment import advance_shipment_by_month
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.monthly_amount import amounts_by_month

    database = _database()
    source, selected = _open(request)
    toggles = _toggles(request)
    if source is None:
        from capa_simulation.components.home_settings import STOPPED_HELP

        inputs = Inputs((), (), None, None, STOPPED_HELP)
    else:
        inputs = compute_inputs(source, selected, toggles)
    labels = process_labels(database)
    months = list(inputs.months)
    repository = _repository()
    advance = load_global_advance_load(database)
    shipment = load_global_advance_shipment(database)
    summary = load_global_summary_note(database)
    data: dict[str, Any] = {
        "read_only": _read_only(),
        "stopped": inputs.stopped,
        "texts": texts(),
        "inputs": {
            "months": months,
            "month_labels": [month_label(month) for month in months],
            "processes": [
                {"value": process, "label": label}
                for process, label in zip(
                    inputs.process_options,
                    [
                        labels.unique_format_func(list(inputs.process_options))(process)
                        for process in inputs.process_options
                    ],
                    strict=True,
                )
            ],
            "notices": _execution_notices(inputs, labels),
        },
        "threshold": _threshold_view(load_global_securement_threshold(database), months),
        "advance_load": _monthly_view(
            advance,
            amounts_by_month(advance.rows, ADVANCE_LOAD_VALUE_COLUMN),
            months,
            "아직 넣은 선행 B/O 가 없습니다",
        ),
        "advance_shipment": _monthly_view(
            shipment,
            advance_shipment_by_month(shipment.rows),
            months,
            "아직 넣은 선행 입고 실적이 없습니다",
        ),
        "execution": _execution_view(load_global_execution_capacity(database)),
        "summary": {
            "version": int(summary.version),
            "caption": _caption(summary, empty="아직 Capa 요약을 올린 적이 없습니다"),
            "note": summary.note,
        },
        "top5": _top5_view(load_global_top5_band(database)),
        "key_process": _key_process_view(
            load_global_key_process(database), inputs.process_options, labels
        ),
        "process_group": _process_group_view(
            load_global_process_group(database), inputs.process_options, labels
        ),
        "comparison": _comparison_view(
            repository, database, None if source is None else source.revision_id
        ),
        "main_cases": _main_cases_view(repository, database),
        "past": _past_view(load_global_past_data(database)),
        "toggles": toggles,
    }
    # 계산이 멈춘 회차는 팝업을 열 수 없다(지금 화면은 상자를 잠근다) — 지문 덩이도 서지 않는다.
    data["blocks"] = {} if inputs.stopped else blocks(data)
    data["meta"] = {
        **served_meta(),
        "period": list(selected),
        "revision": None if source is None else source.revision_id,
        "source": None if source is None else source.source.text,
    }
    return data


def blocks(data: Mapping[str, Any]) -> dict[str, Any]:
    """지문 덩이(등록표 `home/settings.*`) — 팝업이 보이는 값(버전 줄 · 칸 값 · 표)을 지금 앱 화면과
    같은 꼴로. 팝업이 열린 지금 앱 화면에서 같은 이름의 덩이를
    뜬다(`tests/test_fp_screen_capture.py`)."""
    labels = data["inputs"]["month_labels"]
    threshold = data["threshold"]
    texts_ = data["texts"]
    out: dict[str, Any] = {
        f"{BLOCK_PREFIX}summary": {"items": [data["summary"]["caption"], data["summary"]["note"]]},
        f"{BLOCK_PREFIX}top5": {
            "items": [data["top5"]["caption"], _num(data["top5"]["min"]), _num(data["top5"]["max"])]
        },
        f"{BLOCK_PREFIX}threshold": {
            "items": [threshold["caption"], _num(threshold["secure"]), _num(threshold["warning"])]
        },
        f"{BLOCK_PREFIX}advance_load": {"items": [data["advance_load"]["caption"]]},
        f"{BLOCK_PREFIX}advance_shipment": {"items": [data["advance_shipment"]["caption"]]},
        f"{BLOCK_PREFIX}execution": {"items": [data["execution"]["caption"]]},
        f"{BLOCK_PREFIX}key_process": {
            "items": [
                data["key_process"]["caption"],
                *[preset["name"] for preset in data["key_process"]["presets"]],
            ]
        },
        f"{BLOCK_PREFIX}process_group": {"items": [data["process_group"]["caption"]]},
        f"{BLOCK_PREFIX}main_cases": {
            "items": [data["main_cases"]["caption"], data["main_cases"]["official"]]
        },
        f"{BLOCK_PREFIX}past": {
            "items": [
                data["past"]["caption"],
                *[f"저장 {table['count']:,}행" for table in data["past"]["tables"]],
            ]
        },
    }
    if labels:
        # 달 칸 머리 풍선 — React 는 같은 글(`threshold.month_help`)을 편집 표 전체 풍선으로 보인다.
        out[f"{BLOCK_PREFIX}threshold.table"] = {
            "columns": [
                {"name": texts_["dimension"], "label": texts_["dimension"]},
                *[
                    {"name": label, "label": label, "help": texts_["threshold"]["month_help"]}
                    for label in labels
                ],
            ],
            "rows": [
                [row_label, *[cells[index] for cells in threshold["monthly"]]]
                for index, row_label in enumerate(texts_["threshold"]["rows"])
            ],
        }
        for name in ("advance_load", "advance_shipment"):
            out[f"{BLOCK_PREFIX}{name}.table"] = {
                "columns": [
                    {"name": texts_["dimension"], "label": texts_["dimension"]},
                    *[{"name": label, "label": label} for label in labels],
                ],
                "rows": [[texts_[name]["row_label"], *data[name]["values"]]],
            }
    return out


def _num(value: Any) -> str:
    """지문 칸 값 — 수는 지금 앱 숫자 칸(`%.0f`)과 같은 글로 견준다."""
    number = _number(value)
    return "" if number is None else f"{number:.0f}"


def box_data() -> dict[str, Any]:
    """사이드바 상자 글만(계산 없음 — `?part=box`). 재료를 받기 전에도 상자 풍선이 선다."""
    from capa_simulation.components import home_settings as box

    return {
        "read_only": _read_only(),
        "texts": {
            "title": box.SETTINGS_TITLE,
            "box_help": box.SETTINGS_HELP,
            "pending_help": box.PENDING_HELP,
            "stopped_help": box.STOPPED_HELP,
        },
    }


READ_FAILED_TEXT = "HOME 설정을 읽지 못했습니다"


def read_failure(message: str) -> dict[str, Any]:
    """공용 프로필을 읽지 못한 팝업 — 500 대신 지금 화면 꼴(「데이터 Error」 마크 + `HM-01` 알림 —
    `render_data_error(code="HM-01")`)."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT, data_error_note

    note = dict(data_error_note(message, code="HM-01", text=READ_FAILED_TEXT))
    if not note.get("page"):
        note["page"], note["href"] = "HOME", ""
    return {
        "error": {
            "code": "HM-01",
            "mark": MARK_LABEL,
            "next": MARK_NEXT,
            "message": message,
            "note": note,
        }
    }


def settings_route(request: Request) -> JSONResponse:
    """F01 — 「HOME 설정」 팝업 재료(읽기만 — 쓰지 않는다). `?part=box` 면 상자 글만. 공용 프로필을
    읽지 못하면 200 과 함께 `error`(HM-01 마크 · 알림)."""
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message

    try:
        if request.query_params.get("part") == "box":
            return _envelope(box_data())
        return _envelope(settings_data(request))
    except calc_entry.SourceError as exc:
        return _refusal(exc.status, exc.code, exc.message)
    except BOOTSTRAP_ERRORS as exc:
        return _envelope(read_failure(bootstrap_error_message(exc)))


# --------------------------------------------------------------------------- 쓰기 — 판정 기준
def save_threshold(payload: dict[str, Any]) -> JSONResponse:
    """F02 — 확보율 판정 기준(기본 둘 + 보이는 달 월별 표 · 조회기간 밖 지움 · 버전 대조 필수)."""
    import pandas as pd

    from capa_simulation.components.home_preference import (
        THRESHOLD_SAVED_MESSAGE,
        THRESHOLD_UNCHANGED_MESSAGE,
        _reject_hidden_reversed_months,
        _reject_out_of_range,
        _threshold_rows,
        _thresholds_same_as_saved,
    )
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
    from capa_simulation.persistence.cache import (
        clear_global_securement_threshold_cache,
        load_global_securement_threshold,
    )
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.threshold_label import whole_percent

    expected = _int(payload, "expected_version")
    months = [int(month) for month in payload.get("months") or []]
    monthly = payload.get("monthly") or []
    if len(monthly) != len(months):
        raise Refused(422, "bad_body", "월별 칸 수가 달 수와 다릅니다.")
    secure = _number(payload.get("secure"))
    warning = _number(payload.get("warning"))
    if secure is None or warning is None:
        raise Refused(422, "bad_body", "기본 확보 · 경고 기준이 수가 아닙니다.")
    default_secure = float(whole_percent(secure))
    default_warning = float(whole_percent(warning))
    labels = [month_label(month) for month in months]
    edited = None
    if months:
        edited = pd.DataFrame(
            [
                ["확보", *[_number(cells[0]) for cells in monthly]],
                ["경고", *[_number(cells[1]) for cells in monthly]],
            ],
            columns=["구분", *labels],
        ).astype({label: "float64" for label in labels})
    database = _database()
    profile = load_global_securement_threshold(database)
    clear_outside = bool(payload.get("clear_outside"))
    rows = _threshold_rows(
        profile, months=months, month_labels=labels, edited=edited, clear_outside=clear_outside
    )
    if _thresholds_same_as_saved(
        profile,
        expected,
        default_secure=default_secure / 100.0,
        default_warning=default_warning / 100.0,
        rows=rows,
    ):
        return _unchanged(THRESHOLD_UNCHANGED_MESSAGE, profile.version)
    _reject_out_of_range(months, default_secure / 100.0, default_warning / 100.0, rows)
    _reject_hidden_reversed_months(months, default_secure / 100.0, default_warning / 100.0, rows)
    try:
        saved = _repository().replace_global_securement_threshold(
            default_secure / 100.0,
            default_warning / 100.0,
            rows,
            source=_text(payload, "note").strip() or DEFAULT_SOURCE,
            expected_version=expected,
        )
        tab_wrote()
    except ProfileVersionConflict:
        clear_global_securement_threshold_cache()
        raise
    clear_global_securement_threshold_cache()
    return _saved(THRESHOLD_SAVED_MESSAGE, saved)


# --------------------------------------------------------------------------- 쓰기 — 선행 둘
def _save_monthly(
    payload: dict[str, Any],
    *,
    editor: Any,
    label: str,
    load: Callable[[Any], Any],
    stored_rows: Callable[[Any], Any],
    merge: Callable[[Any, list[int], list[Any]], Any],
    write: Callable[..., Any],
    clear: Callable[[], None],
    value_column: str,
) -> JSONResponse:
    """선행 B/O · 선행 입고 실적 — 보이는 달만 갈아 끼움 · 바뀐 것 없음 · (Q3 가) 다시 읽어 견줌 →
    씀."""
    from capa_simulation.services.monthly_amount import same_monthly_amounts

    expected = _int(payload, "expected_version")
    months = [int(month) for month in payload.get("months") or []]
    values = list(payload.get("values") or [])
    if len(values) != len(months):
        raise Refused(422, "bad_body", "값 칸 수가 달 수와 다릅니다.")
    cells = [_number(value) for value in values]
    source = _text(payload, "note").strip() or DEFAULT_SOURCE
    with _COMPARE_LOCK:
        repository = _repository()
        profile = load(repository)
        merged = merge(stored_rows(profile), months, cells)
        if (
            profile.version > 0
            and expected == profile.version
            and same_monthly_amounts(merged, stored_rows(profile), value_column=value_column)
        ):
            return _unchanged(editor.unchanged_message, profile.version)
        if int(profile.version) != expected:
            clear()
            raise _conflict(label, expected, int(profile.version))
        saved = write(repository, merged, source=source)
    clear()
    return _saved(editor.saved_message, saved)


def save_advance_load(payload: dict[str, Any]) -> JSONResponse:
    """F03 — 선행 B/O(월별 억Gb 한 줄)."""
    from capa_simulation.components.home_preference import _ADVANCE_LOAD_EDITOR
    from capa_simulation.persistence.cache import clear_global_advance_load_cache
    from capa_simulation.services.advance_load import (
        ADVANCE_LOAD_VALUE_COLUMN,
        merge_advance_load_edits,
    )

    def write(repository: Any, frame: Any, *, source: str) -> Any:
        saved = repository.replace_global_advance_load(frame, source=source)
        tab_wrote()
        return saved

    return _save_monthly(
        payload,
        editor=_ADVANCE_LOAD_EDITOR,
        label="선행 B/O",
        load=lambda repository: repository.load_global_advance_load(),
        stored_rows=lambda profile: profile.rows,
        merge=merge_advance_load_edits,
        write=write,
        clear=clear_global_advance_load_cache,
        value_column=ADVANCE_LOAD_VALUE_COLUMN,
    )


def save_advance_shipment(payload: dict[str, Any]) -> JSONResponse:
    """F04 — 선행 입고 실적(월별 억Gb 한 줄 — 표시만)."""
    from capa_simulation.components.home_preference import _ADVANCE_SHIPMENT_EDITOR
    from capa_simulation.persistence.cache import clear_global_advance_shipment_cache
    from capa_simulation.services.advance_shipment import (
        ADVANCE_SHIPMENT_VALUE_COLUMN,
        merge_advance_shipment_edits,
    )

    def write(repository: Any, frame: Any, *, source: str) -> Any:
        saved = repository.replace_global_advance_shipment(frame, source=source)
        tab_wrote()
        return saved

    return _save_monthly(
        payload,
        editor=_ADVANCE_SHIPMENT_EDITOR,
        label="선행 입고 실적",
        load=lambda repository: repository.load_global_advance_shipment(),
        stored_rows=lambda profile: profile.rows,
        merge=merge_advance_shipment_edits,
        write=write,
        clear=clear_global_advance_shipment_cache,
        value_column=ADVANCE_SHIPMENT_VALUE_COLUMN,
    )


# --------------------------------------------------------------------------- 쓰기 — 확보율 보정
def save_execution(payload: dict[str, Any]) -> JSONResponse:
    """F05 — 확보율 보정(공정 · 달 · ±n% 줄 · 버전 대조)."""
    import pandas as pd

    from capa_simulation.components.home_preference import (
        EXECUTION_SAVED_MESSAGE,
        EXECUTION_UNCHANGED_MESSAGE,
        _same_execution_capacity,
    )
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
    from capa_simulation.persistence.cache import (
        clear_global_execution_capacity_cache,
        load_global_execution_capacity,
    )
    from capa_simulation.services.execution_capacity import (
        EXECUTION_CAPACITY_COLUMNS,
        prepare_execution_capacity,
    )

    expected = _int(payload, "expected_version")
    raw_rows = payload.get("rows") or []
    if not isinstance(raw_rows, list):
        raise Refused(422, "bad_body", "rows 칸 꼴이 다릅니다.")
    records = []
    for row in raw_rows:
        if not isinstance(row, dict):
            raise Refused(422, "bad_body", "rows 줄 꼴이 다릅니다.")
        month = row.get("month")
        records.append(
            {
                "생산계획년월": None if month in (None, "") else month,
                "공정": row.get("process"),
                "증감 확보율": _number(row.get("delta")),
                "비고": row.get("note") or None,
            }
        )
    edited = pd.DataFrame(records, columns=list(EXECUTION_CAPACITY_COLUMNS))
    database = _database()
    profile = load_global_execution_capacity(database)
    if (
        profile.version > 0
        and expected == profile.version
        and _same_execution_capacity(edited, profile)
    ):
        return _unchanged(EXECUTION_UNCHANGED_MESSAGE, profile.version)
    try:
        saved = _repository().replace_global_execution_capacity(
            prepare_execution_capacity(edited.loc[:, list(EXECUTION_CAPACITY_COLUMNS)].copy()),
            source=_text(payload, "note").strip() or DEFAULT_SOURCE,
            expected_version=expected,
        )
        tab_wrote()
    except ProfileVersionConflict:
        clear_global_execution_capacity_cache()
        raise
    clear_global_execution_capacity_cache()
    return _saved(EXECUTION_SAVED_MESSAGE, saved)


# -------------------------------------------------------------------------- 쓰기 — Capa 요약 · Top5
def save_summary(payload: dict[str, Any]) -> JSONResponse:
    """F06 — Capa 요약(빈 글도 저장 — 「내렸습니다」)."""
    from capa_simulation.components.home_preference import SUMMARY_UNCHANGED_MESSAGE
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
    from capa_simulation.persistence.cache import (
        clear_global_summary_note_cache,
        load_global_summary_note,
    )

    expected = _int(payload, "expected_version")
    text = _text(payload, "note")
    profile = load_global_summary_note(_database())
    if profile.version > 0 and expected == profile.version and text == profile.note:
        return _unchanged(SUMMARY_UNCHANGED_MESSAGE, profile.version)
    message = "Capa 요약을 저장했습니다." if text.strip() else "Capa 요약을 내렸습니다."
    try:
        saved = _repository().replace_global_summary_note(
            text, source=DEFAULT_SOURCE, expected_version=expected
        )
        tab_wrote()
    except ProfileVersionConflict:
        clear_global_summary_note_cache()
        raise
    clear_global_summary_note_cache()
    return _saved(message, saved)


def save_top5(payload: dict[str, Any]) -> JSONResponse:
    """F07 — B/N Top5 확보율 구간(하한 · 상한 %)."""
    from capa_simulation.components.home_preference import (
        TOP5_SAVED_MESSAGE,
        TOP5_UNCHANGED_MESSAGE,
        _same_ratio,
    )
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
    from capa_simulation.persistence.cache import (
        clear_global_top5_band_cache,
        load_global_top5_band,
    )

    expected = _int(payload, "expected_version")
    low, high = _number(payload.get("min")), _number(payload.get("max"))
    if low is None or high is None:
        raise Refused(422, "bad_body", "하한 · 상한이 수가 아닙니다.")
    band = (low / 100, high / 100)
    profile = load_global_top5_band(_database())
    if (
        profile.version > 0
        and expected == profile.version
        and _same_ratio(band[0], profile.min_rate)
        and _same_ratio(band[1], profile.max_rate)
    ):
        return _unchanged(TOP5_UNCHANGED_MESSAGE, profile.version)
    try:
        saved = _repository().replace_global_top5_band(
            *band, source=DEFAULT_SOURCE, expected_version=expected
        )
        tab_wrote()
    except ProfileVersionConflict:
        clear_global_top5_band_cache()
        raise
    clear_global_top5_band_cache()
    return _saved(TOP5_SAVED_MESSAGE, saved)


# --------------------------------------------------------------------------- 쓰기 — 주요공정 프리셋
def save_key_process(payload: dict[str, Any]) -> JSONResponse:
    """F08 — 주요공정 프리셋 저장 · 기본으로 · 삭제(늘 묶음 전체 교체).

    `target` 은 고칠 프리셋 이름(새 프리셋이면 None)이고 `seen` 은 화면이 그린 고칠 프리셋
    (`{version, target, processes, default}` — 지금 화면 `KEY_PROCESS_SEEN_KEY` 의 넷, 새 프리셋의
    target 은 「＋ 새 프리셋」 글)이다. 서버가 프로필을 다시 읽어 고칠 프리셋이 그 사이 남의
    저장으로 바뀌었으면 거절하고(「기본으로」 는 기본 프리셋도 견줌 — 2026-11-08 U2), 다시 읽은
    version 으로 쓴다(읽기와 쓰기 사이 남의 저장도 막는다). 묶음의 다른 프리셋이 바뀐 것은 막지
    않는다."""
    from capa_simulation.components.home_preference import (
        KEY_PROCESS_UNCHANGED_MESSAGE,
        NEW_KEY_PROCESS_PRESET,
        _key_process_error_message,
        _key_process_saved_message,
        _stale_key_process_default,
        _stale_key_process_target,
    )
    from capa_simulation.components.literal_markdown import quoted
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
    from capa_simulation.persistence.cache import clear_global_key_process_cache
    from capa_simulation.services.key_process import PresetNameError, normalize_preset_name
    from capa_simulation.services.korean_particle import object_particle

    action = _text(payload, "action")
    if action not in ("save", "default", "delete"):
        raise Refused(422, "bad_body", "action 은 save · default · delete 입니다.")
    target = payload.get("target")
    if target is not None and not isinstance(target, str):
        raise Refused(422, "bad_body", "target 칸이 글이 아닙니다.")
    is_new = target is None
    if is_new and action != "save":
        raise Refused(422, "bad_body", "새 프리셋은 저장만 합니다.")
    seen_raw = payload.get("seen")
    seen: tuple[Any, ...] | None = None
    if isinstance(seen_raw, dict) and isinstance(seen_raw.get("version"), int):
        seen = (
            int(seen_raw["version"]),
            str(seen_raw.get("target") or ""),
            tuple(str(item) for item in seen_raw.get("processes") or []),
            str(seen_raw.get("default") or ""),
        )
    repository = _repository()
    profile = repository.load_global_key_process()
    names = list(profile.preset_names)
    shown_target = NEW_KEY_PROCESS_PRESET if is_new else str(target)
    current = () if is_new else profile.processes_of(str(target))
    try:
        stale = (
            None
            if seen is None
            else _stale_key_process_target(seen, profile, shown_target, current)
        )
        if stale is not None:
            raise stale
        if not is_new and str(target) not in names:
            raise ProfileVersionConflict(
                "다른 사용자가 먼저 주요공정 프리셋을 저장해 이번 저장은 반영하지 않았습니다"
                f"(지금 v{profile.version}). 최신 저장본을 확인한 뒤 다시 저장하세요."
            )
        if action == "save":
            name = normalize_preset_name(_text(payload, "name"))
            processes = tuple(str(item) for item in payload.get("processes") or [])
            entry = (name, processes)
            if not is_new and profile.version > 0 and entry == (str(target), tuple(current)):
                return _unchanged(KEY_PROCESS_UNCHANGED_MESSAGE, profile.version)
            presets = (
                [*profile.presets, entry]
                if is_new
                else [
                    entry if preset == target else (preset, items)
                    for preset, items in profile.presets
                ]
            )
            message = _key_process_saved_message(name)
            chosen: str | None = name
        elif action == "default":
            stale_default = None if seen is None else _stale_key_process_default(seen, profile)
            if stale_default is not None:
                raise stale_default
            presets = [
                *(entry for entry in profile.presets if entry[0] == target),
                *(entry for entry in profile.presets if entry[0] != target),
            ]
            message = (
                f"{quoted(str(target))}{object_particle(str(target))} 기본 프리셋으로 옮겼습니다."
            )
            chosen = str(target)
        else:
            presets = [entry for entry in profile.presets if entry[0] != target]
            message = f"프리셋 {quoted(str(target))}{object_particle(str(target))} 지웠습니다."
            chosen = presets[0][0] if presets else None
        saved = repository.replace_global_key_process_presets(
            presets, source=DEFAULT_SOURCE, expected_version=profile.version
        )
        tab_wrote()
    except ProfileVersionConflict:
        clear_global_key_process_cache()
        raise
    except PresetNameError as exc:
        raise Refused(422, "invalid", _plain_quoted(_key_process_error_message(exc))) from exc
    clear_global_key_process_cache()
    return _saved(_plain_quoted(message), saved, target=chosen)


def _plain_quoted(text: str) -> str:
    """`quoted` 가 마크다운 자리용으로 막은 글자(역슬래시)를 걷는다 — 화면은 글자로 그린다."""
    import re

    return re.sub(r"\\(.)", r"\1", text)


# --------------------------------------------------------------------------- 쓰기 — 라인 그룹
def save_process_group(payload: dict[str, Any]) -> JSONResponse:
    """F10 — 라인 그룹(공정 → 그룹 대응 · 버전 대조). 저장된 줄을 모두 보이므로 통째 교체다."""
    import pandas as pd

    from capa_simulation.components.process_group_editor import (
        PROCESS_GROUP_SAVED_MESSAGE,
        PROCESS_GROUP_UNCHANGED_MESSAGE,
    )
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
    from capa_simulation.persistence.cache import (
        clear_global_process_group_cache,
        load_global_process_group,
    )
    from capa_simulation.services.process_group import (
        PROCESS_GROUP_COLUMNS,
        assignments_from_editor,
        same_process_groups,
    )

    expected = _int(payload, "expected_version")
    raw_rows = payload.get("rows") or []
    if not isinstance(raw_rows, list):
        raise Refused(422, "bad_body", "rows 칸 꼴이 다릅니다.")
    frame = pd.DataFrame(
        {
            PROCESS_GROUP_COLUMNS[0]: pd.Series(
                [str(row.get("process", "")) for row in raw_rows], dtype="object"
            ),
            PROCESS_GROUP_COLUMNS[1]: pd.Series(
                [row.get("group") or None for row in raw_rows], dtype="object"
            ),
        }
    )
    assignments = assignments_from_editor(frame)
    profile = load_global_process_group(_database())
    if (
        profile.version > 0
        and expected == profile.version
        and same_process_groups(assignments, profile.assignments)
    ):
        return _unchanged(PROCESS_GROUP_UNCHANGED_MESSAGE, profile.version)
    try:
        saved = _repository().replace_global_process_group(
            assignments,
            source=_text(payload, "note").strip() or DEFAULT_SOURCE,
            expected_version=expected,
        )
        tab_wrote()
    except ProfileVersionConflict:
        clear_global_process_group_cache()
        raise
    clear_global_process_group_cache()
    return _saved(PROCESS_GROUP_SAVED_MESSAGE, saved)


# -------------------------------------------------------------------------- 쓰기 — 비교 · 주요 Case
def save_comparison(payload: dict[str, Any]) -> JSONResponse:
    """F11 — 비교 대상(고르면 곧 저장 · 대조 없음 — R13). 시나리오를 고르면 그 첫 리비전을 함께
    짝으로 쓴다(Q9 가 — 지금 화면은 시나리오만 쓰고 그리는 회차가 리비전을 메웠다). 같은 짝은 쓰지
    않는다."""
    from capa_simulation.persistence.cache import (
        clear_global_comparison_scenario_cache,
        load_global_comparison_scenario,
    )

    scenario_id = payload.get("scenario_id")
    revision_id = payload.get("revision_id")
    repository = _repository()
    if scenario_id is None:
        chosen: tuple[str | None, str | None] = (None, None)
    else:
        scenario = str(scenario_id)
        if scenario not in {item.scenario_id for item in repository.list_scenarios()}:
            raise Refused(422, "invalid", "고른 시나리오가 목록에 없습니다.")
        revisions = [item.revision_id for item in repository.list_revisions(scenario)]
        if revision_id is None:
            chosen = (scenario, revisions[0] if revisions else None)
        else:
            if str(revision_id) not in revisions:
                raise Refused(422, "invalid", "고른 리비전이 그 시나리오의 것이 아닙니다.")
            chosen = (scenario, str(revision_id))
    database = _database()
    profile = load_global_comparison_scenario(database)
    if (profile.scenario_id, profile.revision_id) == chosen:
        return _envelope({"status": "unchanged", "message": "", "version": int(profile.version)})
    saved = repository.replace_global_comparison_scenario(
        chosen[0], chosen[1], source="HOME 비교 대상 선택"
    )
    tab_wrote()
    clear_global_comparison_scenario_cache()
    return _saved("", saved, pair=list(chosen))


def save_main_case(payload: dict[str, Any]) -> JSONResponse:
    """F12 — 주요 Case 한 칸(고르면 곧 저장 · 짝 대조). 시나리오를 고르면 그 첫 리비전과 짝으로
    쓰고, 「지정 안 함」 은 두 칸을 함께 비운다. 그 Case 의 지금 짝이 화면이 그린
    짝(`expected_pair`)일 때만 쓴다(같은 쓰기 트랜잭션 — 다르면 409)."""
    from capa_simulation.components.home_main_cases import MAIN_CASE_SOURCE
    from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
    from capa_simulation.persistence.cache import clear_global_main_cases_cache

    try:
        case_no = int(str(payload["__path"].get("case_no")))
    except (TypeError, ValueError) as exc:
        raise Refused(404, "no_case", "주요 Case 번호는 1 · 2 뿐입니다.") from exc
    if case_no not in CASE_NUMBERS:
        raise Refused(404, "no_case", "주요 Case 번호는 1 · 2 뿐입니다.")
    pair_raw = payload.get("expected_pair")
    if not (isinstance(pair_raw, list) and len(pair_raw) == 2):
        raise Refused(422, "bad_body", "expected_pair 는 [시나리오, 리비전] 두 칸입니다.")
    seen = (
        None if pair_raw[0] is None else str(pair_raw[0]),
        None if pair_raw[1] is None else str(pair_raw[1]),
    )
    scenario_id = payload.get("scenario_id")
    revision_id = payload.get("revision_id")
    repository = _repository()
    if scenario_id is None:
        chosen: tuple[str | None, str | None] = (None, None)
    else:
        scenario = str(scenario_id)
        if scenario not in {item.scenario_id for item in repository.list_scenarios()}:
            raise Refused(422, "invalid", "고른 시나리오가 목록에 없습니다.")
        revisions = [item.revision_id for item in repository.list_revisions(scenario)]
        if revision_id is None:
            chosen = (scenario, revisions[0] if revisions else None)
        elif str(revision_id) in revisions:
            chosen = (scenario, str(revision_id))
        else:
            raise Refused(422, "invalid", "고른 리비전이 그 시나리오의 것이 아닙니다.")
    current = repository.load_global_main_cases()
    if current.case(case_no) == chosen:
        return _envelope({"status": "unchanged", "message": "", "version": int(current.version)})
    try:
        saved = repository.replace_global_main_case(
            case_no, *chosen, source=MAIN_CASE_SOURCE, expected_pair=seen
        )
        tab_wrote()
    except ProfileVersionConflict:
        clear_global_main_cases_cache()
        raise
    clear_global_main_cases_cache()
    return _saved("", saved, pair=list(chosen))


# --------------------------------------------------------------------------- Past Data
def _past_spec(name: str) -> Any:
    from capa_simulation.components.past_data_management import PAST_TABLE_SPECS

    for spec in PAST_TABLE_SPECS:
        if spec.name == name:
            return spec
    raise Refused(422, "bad_body", "표 이름이 아닙니다(월별 · 계획 · 확보율).")


def parse_past(payload: dict[str, Any]) -> JSONResponse:
    """F13 — 붙여넣은 글을 표 하나로 읽는다(쓰지 않음). 읽은 표는 브라우저가 대기로 든다(Q8 가)."""
    from capa_simulation.services.past_data import past_table_from_clipboard

    spec = _past_spec(_text(payload, "table"))
    frame = past_table_from_clipboard(_text(payload, "text"), spec.columns)
    return _envelope(
        {
            "table": spec.name,
            "columns": list(spec.columns),
            "rows": _frame_rows(frame, spec.columns),
            "message": f"{len(frame):,}행을 읽었습니다. 맨 위 「과거 구간 저장」을 누르세요.",
        }
    )


def save_past(payload: dict[str, Any]) -> JSONResponse:
    """F14 — 과거 구간 세 표 한 판. 읽어 둔 표(브라우저 대기)만 갈아 끼우고 나머지는 **DB 에서 다시
    읽은 저장본**으로 합쳐 쓴다(`past_data_management.merged_past_tables` 와 같은 규칙). (Q3 가)
    다시 읽어 견줌 → 씀."""
    import pandas as pd

    from capa_simulation.persistence.cache import clear_global_past_data_cache
    from capa_simulation.services.past_data import prepare_past_table

    expected = _int(payload, "expected_version")
    raw = payload.get("tables")
    if not isinstance(raw, dict) or not raw:
        raise Refused(422, "bad_body", "읽어 둔 표가 없습니다.")
    draft: dict[str, Any] = {}
    for name, table in raw.items():
        spec = _past_spec(str(name))
        rows = table.get("rows") if isinstance(table, dict) else None
        if not isinstance(rows, list):
            raise Refused(422, "bad_body", "표 줄 꼴이 다릅니다.")
        frame = pd.DataFrame(rows, columns=list(spec.columns))
        draft[spec.name] = prepare_past_table(frame, spec.columns)
    source = _text(payload, "note").strip() or PAST_DEFAULT_SOURCE
    with _COMPARE_LOCK:
        repository = _repository()
        stored = repository.load_global_past_data()
        if int(stored.version) != expected:
            clear_global_past_data_cache()
            raise _conflict("과거 구간", expected, int(stored.version))
        current = {
            "월별": stored.monthly,
            "계획": stored.plan_detail,
            "확보율": stored.securement,
        }
        merged = {name: draft.get(name, frame) for name, frame in current.items()}
        saved = repository.replace_global_past_data(merged, source=source)
        tab_wrote()
    clear_global_past_data_cache()
    return _saved("과거 구간을 공용 설정으로 저장했습니다.", saved)


def past_template_route(request: Request) -> Response:
    """`GET /profiles/past-data/template.csv?table=` — 양식 CSV(읽기 — 등급 벽 없음, 지금 화면도
    칸을 편 사람 누구나 받는다)."""
    from urllib.parse import quote

    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message

    try:
        name, body = past_template(request.query_params.get("table") or "")
    except Refused as error:
        return _refusal(error.status, error.code, error.message)
    except BOOTSTRAP_ERRORS as exc:
        return _refusal(500, "read_failed", bootstrap_error_message(exc))
    return Response(
        body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )


# --------------------------------------------------------------------------- 경로
def routes() -> list[Route]:
    """`/api/v1` 아래 경로 — 읽기 F01 · 쓰기 F02 ~ F14(F09 Admin 읽기는 Admin 갈래 몫)."""
    return [
        Route("/home/settings", settings_route, methods=["GET"]),
        Route("/profiles/securement-threshold", _write_route(save_threshold), methods=["PUT"]),
        Route("/profiles/advance-load", _write_route(save_advance_load), methods=["PUT"]),
        Route("/profiles/advance-shipment", _write_route(save_advance_shipment), methods=["PUT"]),
        Route("/profiles/execution-capacity", _write_route(save_execution), methods=["PUT"]),
        Route("/profiles/summary-note", _write_route(save_summary), methods=["PUT"]),
        Route("/profiles/top5-band", _write_route(save_top5), methods=["PUT"]),
        Route("/profiles/key-process-presets", _write_route(save_key_process), methods=["PUT"]),
        Route("/profiles/process-group", _write_route(save_process_group), methods=["PUT"]),
        Route("/profiles/comparison", _write_route(save_comparison), methods=["PUT"]),
        Route("/profiles/main-case/{case_no}", _write_route(save_main_case), methods=["PUT"]),
        Route("/profiles/past-data/template.csv", past_template_route, methods=["GET"]),
        Route("/profiles/past-data/parse", _write_route(parse_past), methods=["POST"]),
        Route("/profiles/past-data", _write_route(save_past), methods=["PUT"]),
    ]
