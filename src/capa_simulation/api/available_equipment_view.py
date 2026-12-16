# Purpose: 가용설비 현황 화면 값 묶음(알림·주차 추이·입력 비가동·Cut-off)과 공용 설정 저장 창구.

"""가용설비 현황 화면 값 묶음 — 설비 DB 를 세션 없이 열어 지금 화면과 같은 값을 짓는다(결정 4).

- **세션**: 설비 시나리오는 새 세션 기본값(최신 공식 발행 → 공식으로 볼 시나리오 최신)이다 —
  Space 창구와 같은 입구(`space_editor.open_session`). 고른 설비 시나리오 쌍을 브라우저가 들고 싣는
  일은 사이드바 「설비 시나리오」 줄 웨이브 몫이다(가정 — screens-equip 9-6).
- **덩이**(지문 등록표 id): 탭마다 알림(`<화면>[@탭]/alerts` — 지금 화면이 그 탭을 그린 회차에 내는
  상태 알림 차례 그대로), Summary › Main 의 주차 추이(제목 · 값 줄 · 자료 · 그림 — 가용대수 밖 볼
  내용 넷은 따로 창구 `equipment_main_view`), Preference 의 입력 비가동 표 · 버전 줄 · 저장
  이력(**고른 설비 시나리오 리비전의 값** — 설비 0039). 화면은 보는 탭 몫만 묻는다(질의 `tab` — 지금
  화면처럼 설비 마스터 회차에는 Summary 셈이 없다, `view_blocks`). 알림 글은 지금 함수의 글을 그대로
  쓰고 (`alerts.state_note`), 입력 비가동 표도 지금 화면 함수(`manual_editor_frame`)로 짓는다 — 화면
  파일(`app_pages/`)은 부르지 않는다.
- **주차 그림**은 지금 화면과 같은 Altair 막대(쌓기 · 가용 / 비가동)를 짓고 그 Vega-Lite
  명세 · 자료 · 테마 설정을 내린다(`vega_charts.altair_payload` — 2026-12-02 끝 검토 R7 (가),
  화면은 vega-embed). 지문은 명세 덩이(`weekly.figure` — 지금 앱 그림 칸의 명세 · 자료와
  맞댐)와 자료(`weekly.table`)로 견준다.
- **쓰기 둘**: Cut-off(`PUT /equipment/cutoff` — 리비전 없는 공용 설정, 지문 대조 ·
  `save_process_cutoff`)와 입력 비가동(`PUT /equipment/manual-downtime` — 고른 설비 시나리오의 새
  일정 리비전, 값 지문 대조 · `save_schedule_manual_downtime`, 저장한 탭은 새 리비전으로 옮김).
  저장소 감사 표지가 등급 벽을 세우고, 창구는 그 앞에서 같은 등급을 한 번 보고 거절 글을 낸다. 저장
  뒤 캐시를 비운다(지금 화면과 같은 `clear_*`).
- **입력 비가동 초안은 서버 편집본**이다(결정 7) — 편집 표 바닥(`grid_drafts.BOOK`)에 양식(공정 ×
  달)을 얹어 번호를 주고, 칸 고침 · 되돌리기 · 버리기는 바닥 창구(`/grid-drafts/{id}/…`) 그대로다.
  초안의 열쇠는 (설비 시나리오, 값 지문, 조회기간)이라 일정만 저장해 리비전이 올라도 남고, 다른 값을
  든 리비전으로 옮기면 다음에 열 때 버리고 버린 칸 수를 알린다. 다른 시나리오로 바꾸는 불러오기는
  설비 편집처럼 먼저 묻는다(`manual_draft_source`).

처리기는 동기 함수를 스레드 풀 일꾼 하나에서 처음부터 끝까지 돌린다(`app.py` 머리말). 무거운 모듈은
Space 창구와 **같은 잠금**(`space_editor._IMPORT_LOCK`) 안에서 한 번 들인다 — 갓 띄운 서버의 첫
요청들이 서로 다른 처리기에서 같은 모듈을 동시에 처음 들여 넘어지는 일을 막는다.
"""

from __future__ import annotations

import importlib
import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.api.write_gate import refusal_parts

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.calc_entry import CalcSource
    from capa_simulation.api.grid_drafts import GridDraft
    from capa_simulation.components.process_labels import ProcessLabels
    from capa_simulation.equipment_scenario_activation import EquipmentSession
    from capa_simulation.persistence.equipment_repository import ManualDowntimeSaveResult
    from capa_simulation.services.manual_downtime import ManualDowntimeChange

VIEW: Final = "available_equipment_status"
TITLE: Final = "가용설비 현황"
VIEW_PATH: Final = "/views/available-equipment"
CUTOFF_PATH: Final = "/equipment/cutoff"
# 「가용설비 설정」 팝업의 왕복 양식 CSV(지금 cutoff_management._render_roundtrip_csv —
# process_cutoff.csv).
CUTOFF_CSV_PATH: Final = "/equipment/cutoff/process_cutoff.csv"
MANUAL_PATH: Final = "/equipment/manual-downtime"
MANUAL_DRAFT_PATH: Final = "/equipment/manual-downtime/draft"
# 탭 덩이 머리(등록표 `<화면>@<탭>/…` — 탭 이름은 아이콘을 뗀 글).
SUMMARY: Final = f"{VIEW}@Summary"
PREFERENCE: Final = f"{VIEW}@Preference"
# 편집 표 바닥에 얹는 입력 비가동 표 이름(op 의 `table`).
MANUAL_TABLE: Final = "MANUAL_DOWNTIME"
MANUAL_ID_COLUMN: Final = "_process"
BODY_LIMIT: Final = 1_000_000

_LAZY_MODULES: Final = (
    "pandas",
    "capa_simulation.alerts",
    "capa_simulation.api.calc_entry",
    "capa_simulation.api.figures",
    "capa_simulation.api.space_editor",
    "capa_simulation.api.static_capa_view",
    "capa_simulation.auth.grades",
    "capa_simulation.components.state_alerts",
    "capa_simulation.components.manual_downtime_tab",
    "capa_simulation.components.profile_caption",
    "capa_simulation.components.process_labels",
    "capa_simulation.components.equipment_scenario_status",
    "capa_simulation.components.equipment_scenario_management",
    "capa_simulation.components.equipment_data_workspace",
    "capa_simulation.components.equipment_explorer",
    "capa_simulation.api.equipment_explore_views",
    "capa_simulation.components.availability_gap_panel",
    "capa_simulation.components.availability_gap_figure",
    "capa_simulation.components.availability_sheet_canvas",
    "capa_simulation.components.availability_sheet_workbook",
    "capa_simulation.services.availability_sheet",
    "capa_simulation.components.cutoff_management",
    "capa_simulation.components.equipment_settings_dialog",
    "capa_simulation.components.scenario_management_tabs",
    "capa_simulation.equipment_scenario_activation",
    "capa_simulation.navigation",
    "capa_simulation.persistence.equipment_cache",
    "capa_simulation.persistence.equipment_repository",
    "capa_simulation.services.equipment_contract",
    "capa_simulation.services.equipment_units",
    "capa_simulation.services.manual_downtime",
    "capa_simulation.services.monthly_equipment_availability",
    "capa_simulation.services.process_cutoff",
    "capa_simulation.services.simulation_cache",
    "capa_simulation.services.undated_equipment",
    "capa_simulation.services.usage_basis",
    "capa_simulation.services.edit_grid",
    "capa_simulation.services.equipment_grid",
    "capa_simulation.services.equipment_validation",
    "capa_simulation.services.floor_state",
    "capa_simulation.services.space_layout_edit",
    "capa_simulation.api.vega_charts",
    "altair",
)
_warmed: dict[str, bool] = {"done": False}


def warm_imports() -> None:
    """처리기 안 무거운 모듈을 Space 창구와 같은 잠금 안에서 한 번 모두 들인다."""
    if _warmed["done"]:
        return
    from capa_simulation.api import space_editor

    space_editor._warm_imports()
    with space_editor._IMPORT_LOCK:
        if _warmed["done"]:
            return
        for name in _LAZY_MODULES:
            importlib.import_module(name)
        _warmed["done"] = True


class ViewError(Exception):
    """창구가 그대로 상태 코드 · 짧은 글로 내는 거절."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class EquipmentUnreadable(Exception):
    """설비 DB 를 읽지 못한 요청(서버가 뜬 뒤 다른 프로세스가 쥔 잠김 · 열기 실패 — 지금 화면 머리의
    `BOOTSTRAP_ERRORS` 갈래). 화면 값 창구가 오류 자리 덩이로 바꾼다(`unreadable_view`)."""

    def __init__(self, error: BaseException, selected: tuple[int, int]) -> None:
        super().__init__(str(error))
        self.error = error
        self.selected = selected


# --------------------------------------------------------------------------- 문맥
@dataclass
class Opened:
    """한 요청의 화면 재료 — 지금 화면 머리(설비 세션 · 오늘 · 조회기간 · 공정 표시명)."""

    equipment_db: str
    session: EquipmentSession
    today: date
    selected: tuple[int, int]
    labels: ProcessLabels
    source: CalcSource | None = None
    frames: tuple[Any, Any, Any] | None = None
    extra: dict[str, Any] = field(default_factory=dict)


def open_view(query: Mapping[str, str]) -> Opened:
    """설비 DB(세션 없는 기본 세션) · 시뮬레이션 DB(조회기간 · 공정 표시명)를 연다."""
    warm_imports()
    from capa_simulation.api import calc_entry, space_editor, static_capa_view
    from capa_simulation.api.app import database

    try:
        sim = database()
        ref = calc_entry.parse_source(query.get("source"))
        source: CalcSource | None
        try:
            source = calc_entry.open_source(sim, ref)
            selected = calc_entry.selected_period(source, query.get("from"), query.get("to"))
        except calc_entry.NoRevision:
            source = None
            selected = calc_entry.default_period(query.get("from"), query.get("to"))
    except calc_entry.SourceError as error:
        raise ViewError(error.status, error.code, error.message) from error
    try:
        equipment_db = space_editor.equipment_database()
        today = space_editor._requested_today(query.get("today")) or space_editor._business_today()
    except space_editor.SpaceRequestError as error:
        raise ViewError(error.status, error.code, error.message) from error
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS

    try:
        session = space_editor.open_session(equipment_db)
    except BOOTSTRAP_ERRORS as error:
        raise EquipmentUnreadable(error, selected) from error
    return Opened(
        equipment_db=equipment_db,
        session=session,
        today=today,
        selected=selected,
        labels=static_capa_view.process_labels(sim),
        source=source,
    )


def calculation_frames(opened: Opened) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """계산 사본 — 저장본 기존보유 그대로 · 이 설비 시나리오에 일정 없는 호기와 그 비가동을 뺀
    마스터 · 비가동(지금 화면 `calculation_drafts` 의 저장본 쪽)."""
    if opened.frames is None:
        from capa_simulation.services.equipment_contract import (
            empty_downtime_schedule,
            empty_equipment_baseline,
            empty_equipment_master,
        )

        snapshot = opened.session.snapshot
        if snapshot is None:
            opened.frames = (
                empty_equipment_baseline(),
                empty_equipment_master(),
                empty_downtime_schedule(),
            )
        else:
            _, equipment, downtime = snapshot.calculation_frames()
            opened.frames = (snapshot.baseline.copy(), equipment, downtime)
    return opened.frames


def empty_fleet(opened: Opened) -> bool:
    """저장본 설비 마스터에 호기가 하나도 없나(일정 없음 호기도 셈 — 계산 사본이 아니라 저장본
    전체 마스터) — 지금 화면 `using_dashboard_sample`(저장본 사본 `EQUIPMENT_DRAFT_KEY` 마스터가
    빔)이고 「샘플 데이터」 스위치는 새 앱에 없어 늘 끈 모습이다(12-05 SAMPLE (나) · 12-06 물음 1
    (가)). 그 화면은 Summary › Main 에 「등록된 호기가 없습니다.」 만 그리고 탐색기
    (`render_equipment_explorer`)를 부르지 않아 호기 알림(`EQ-20` · `EQ-22` · `EQ-21`)을 내지도
    걷지도 않는다(`no_fleet_blocks`). 이 시나리오에 일정 있는 호기만 없는 판(계산 사본은 빔)은
    탐색기가 돈다."""
    snapshot = opened.session.snapshot
    return snapshot is None or bool(snapshot.equipment.empty)


def screen_processes(opened: Opened) -> list[str]:
    """화면 호기의 공정(설비 마스터 `공정소분류` · 기존보유 `공정`) — Cut-off 빠짐 판정 재료."""
    from capa_simulation.services.monthly_equipment_availability import processes_in

    baseline, equipment, _ = calculation_frames(opened)
    return processes_in(equipment, baseline)


# --------------------------------------------------------------------------- 상태 알림
def _note(code: str, **kwargs: Any) -> dict[str, Any]:
    """`alerts.state` 와 같은 표지(그리지 않음) — 화면 · 주소는 이 화면(가는 곳이 있으면 그곳)."""
    from capa_simulation import alerts

    goto = kwargs.pop("goto", None)
    note = alerts.state_note(code, pageless=True, **kwargs)
    note["page"], note["href"] = goto if goto is not None else (TITLE, VIEW)
    return dict(note)


def legacy_trace_note(session: EquipmentSession) -> dict[str, Any]:
    """`equipment_scenario_status.render_legacy_trace_warning` 와 같은 `SB-19`."""
    from capa_simulation.components.equipment_scenario_management import LEGACY_TRACE_GOTO
    from capa_simulation.components.scenario_management_tabs import EQUIPMENT_SCENARIO_TAB_NAME
    from capa_simulation.persistence.equipment_repository import legacy_trace_message

    count = session.legacy_trace_count
    return _note(
        "SB-19",
        scope=None,
        content=count,
        active=bool(count),
        text=f"옛 배포 설비 리비전 {count}개 — 설비 저장이 막힘. 시나리오 관리 › 설비 시나리오",
        full=legacy_trace_message(count) if count else None,
        tab=EQUIPMENT_SCENARIO_TAB_NAME,
        goto=LEGACY_TRACE_GOTO,
    )


def unmerged_note(session: EquipmentSession) -> dict[str, Any]:
    """`equipment_scenario_management.report_session_notices` 의 `SB-20`."""
    from capa_simulation.components.equipment_scenario_management import LEGACY_TRACE_GOTO
    from capa_simulation.components.scenario_management_tabs import EQUIPMENT_SCENARIO_TAB_NAME

    return _note(
        "SB-20",
        scope=session.scenario_id or "",
        content=session.notice if session.unmerged else None,
        active=session.unmerged and bool(session.notice),
        text="옛 배포 공통 대장이 일정과 합쳐지지 않아 일정 없이 열었습니다 — 백업 복원 필요",
        full=session.notice if session.unmerged else None,
        tab=EQUIPMENT_SCENARIO_TAB_NAME,
        goto=LEGACY_TRACE_GOTO,
    )


UNSCHEDULED_WHERE: Final = " · 설비 마스터 「이 시나리오에 넣기」"
UNSCHEDULED_HOW: Final = (
    "넣으려면 설비 마스터에서 「일정 없음」 으로 불러와 「이 시나리오에 넣기」 를 누르고 "
    "저장하세요."
)


def unscheduled_note(session: EquipmentSession) -> dict[str, Any]:
    """`equipment_scenario_status.report_unscheduled_units` 의 `EQ-04` — 재료는 저장본의 일정 없음
    호기(지금 화면 `draft_unscheduled_units` 의 저장본 쪽). 넣는 길만 새 화면의 것으로 말한다 —
    일정 칸에 값을 적는 대신 「이 시나리오에 넣기」 단추가 있다. 그 단추가 서지 않는 등급에는 넣는
    길을 말하지 않는다. Space 도 이 글을 쓴다(`space_status.state_notes`)."""
    from capa_simulation.auth import request_context
    from capa_simulation.components.equipment_scenario_status import unscheduled_notice
    from capa_simulation.components.state_alerts import equipment_scope, tab_name
    from capa_simulation.navigation import AVAILABLE_EQUIPMENT_STATUS, EQUIPMENT_MASTER_TAB
    from capa_simulation.page_tabs_state import tab_label

    snapshot = session.snapshot
    names = sorted(snapshot.unscheduled_units) if snapshot is not None else []
    count = len(names)
    official = session.is_official_pair
    head = (
        f"공식 일정 없음 {count:,}대"
        if official
        else f"이 설비 시나리오에 일정이 없는 호기 {count:,}대"
    )
    scope = equipment_scope(session)
    facts = (unscheduled_notice(count, official=official) or "").partition("넣으려면")[0]
    where, how = (
        (UNSCHEDULED_WHERE, UNSCHEDULED_HOW)
        if request_context.screen_allowed("equipment.save")
        else ("", "")
    )
    return _note(
        "EQ-04",
        scope=scope.scope,
        content=names or None,
        active=bool(names),
        text=f"{head} — 도면 · 계산에서 빠짐{where}",
        full=f"{facts}{how}".rstrip() if facts else None,
        scope_label=scope.label,
        tab=tab_name(EQUIPMENT_MASTER_TAB),
        goto=(tab_label(AVAILABLE_EQUIPMENT_STATUS), AVAILABLE_EQUIPMENT_STATUS.href),
    )


def missing_cutoff_note(processes: Sequence[str], stored: pd.DataFrame) -> dict[str, Any]:
    """`cutoff_management.report_missing_cutoffs` 의 `EQ-12`."""
    from capa_simulation.services.process_cutoff import missing_cutoff_processes

    missing = missing_cutoff_processes(processes, stored)
    shown = ", ".join(missing[:10]) + (" …" if len(missing) > 10 else "")
    return _note(
        "EQ-12",
        scope=None,
        content=missing or None,
        active=bool(missing),
        text=(
            f"Cut-off 를 적지 않은 공정 {len(missing)}개 — 가용대수에서 빠짐 · "
            "「가용설비 설정」 에서 행을 더하세요"
        ),
        full=(
            f"설비는 있는데 Cut-off 를 적지 않은 공정 {len(missing)}개는 월별 가용대수 산출에서 "
            f"빠집니다 — {shown}. 가용설비 현황 사이드바 「가용설비 설정」 › 공정별 Cut-off "
            "에서 「설비 공정으로 채우기」 로 행을 더해 저장하세요."
        ),
    )


def stale_note(session: EquipmentSession) -> dict[str, Any]:
    """`equipment_master_tab.report_stale_lock` 의 `EQ-19`(그 모듈은 표 부품을 등록해 들이지
    않는다 — 글은 `_stale_lock_message` 를 그대로 쓴다)."""
    from capa_simulation.components.equipment_data_workspace import _stale_lock_message
    from capa_simulation.components.literal_markdown import quoted
    from capa_simulation.components.state_alerts import tab_name
    from capa_simulation.navigation import EQUIPMENT_MASTER_TAB

    basis = session.save_basis()
    stale = basis is not None and basis.stale
    latest = basis.latest_revision_no if basis is not None else None
    return _note(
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


def module_ratio_note(session: EquipmentSession) -> dict[str, Any]:
    """`equipment_master_tab.report_module_ratio_sums` 의 `EQ-26`(모듈 환산비 합이 1 이 아닌 묶음) —
    재료는 저장본 설비 마스터(지금 화면의 저장본 사본과 같은 표), 글 · 지문 · 표는 같은 함수로."""
    from capa_simulation.auth import request_context
    from capa_simulation.components.state_alerts import alert_table, equipment_scope, tab_name
    from capa_simulation.navigation import EQUIPMENT_MASTER_TAB
    from capa_simulation.services.equipment_units import (
        module_ratio_sum_content,
        module_ratio_sum_full,
        module_ratio_sum_groups,
        module_ratio_sum_mark,
    )

    snapshot = session.snapshot
    groups = module_ratio_sum_groups(
        snapshot.equipment if snapshot is not None else _empty_master()
    )
    mark = module_ratio_sum_mark(groups)
    scope = equipment_scope(session)
    return _note(
        "EQ-26",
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
                    title="환산비 합이 1 이 아닌 묶음",
                    file_name="module_ratio_sums.csv",
                    csv=request_context.screen_allowed("equipment.export"),
                )
            ]
            if mark is not None
            else []
        ),
    )


def _empty_master() -> pd.DataFrame:
    from capa_simulation.services.equipment_contract import empty_equipment_master

    return empty_equipment_master()


def unit_notes(opened: Opened, equipment: pd.DataFrame) -> list[dict[str, Any]]:
    """`equipment_explorer.report_unit_notices` 의 `EQ-20`(일정 미정) · `EQ-22`(사용기준 밖)."""
    from capa_simulation.auth import request_context
    from capa_simulation.components.state_alerts import alert_table, equipment_scope, tab_name
    from capa_simulation.navigation import EQUIPMENT_MASTER_TAB
    from capa_simulation.services.equipment_contract import (
        EQUIPMENT_ID_COLUMN,
        USAGE_BASIS_COLUMN,
    )
    from capa_simulation.services.simulation_cache import (
        get_undated_equipment,
        get_usage_excluded_equipment,
    )
    from capa_simulation.services.undated_equipment import (
        UNDATED_HELP,
        UNDATED_KIND_COLUMN,
        undated_equipment_mark,
    )
    from capa_simulation.services.usage_basis import usage_exclusion_help, usage_exclusion_mark

    scope = equipment_scope(opened.session)
    csv = request_context.screen_allowed("equipment.export")
    tab = tab_name(EQUIPMENT_MASTER_TAB)
    try:
        undated = get_undated_equipment(equipment)
    except ValueError:
        undated = None
    mark = None if undated is None else undated_equipment_mark(undated)
    first = _note(
        "EQ-20",
        scope=scope.scope,
        scope_label=scope.label,
        content=None
        if undated is None or mark is None
        else _names(undated, EQUIPMENT_ID_COLUMN, UNDATED_KIND_COLUMN),
        active=mark is not None,
        text=f"{mark} — 가용대수에 세지 않음 · 설비 마스터 일정 칸",
        full=(
            f"{mark} — {UNDATED_HELP} Main 의 가용대수 · 호기 현황과 Static 대비 일정의 설비 일정 "
            "기준에서 빠집니다. 설비 마스터의 반입 · Qual 일정 칸에 날짜를 적어 저장하면 셉니다."
        ),
        tab=tab,
        tables=(
            [
                alert_table(
                    undated.loc[:, [EQUIPMENT_ID_COLUMN, "공정소분류", UNDATED_KIND_COLUMN]],
                    title="일정 미정 호기",
                    file_name="undated_units.csv",
                    csv=csv,
                )
            ]
            if undated is not None and mark is not None
            else []
        ),
    )
    try:
        excluded = get_usage_excluded_equipment(equipment)
    except ValueError:
        excluded = None
    usage = None if excluded is None else usage_exclusion_mark(excluded)
    second = _note(
        "EQ-22",
        scope=scope.scope,
        scope_label=scope.label,
        content=None
        if excluded is None or usage is None
        else _names(excluded, EQUIPMENT_ID_COLUMN),
        active=usage is not None,
        text=f"{usage} — 총 · 가용 · 비가동 대수에서 뺌",
        full=(
            f"{usage} — {usage_exclusion_help(totals=True)} Static 대비 일정의 설비 일정 "
            "기준에서도 뺍니다."
        ),
        tab=tab,
        tables=(
            [
                alert_table(
                    excluded.loc[:, [EQUIPMENT_ID_COLUMN, "공정소분류", USAGE_BASIS_COLUMN]],
                    title="사용기준 밖 호기",
                    file_name="usage_excluded_units.csv",
                    csv=csv,
                )
            ]
            if excluded is not None and usage is not None
            else []
        ),
    )
    return [first, second]


def _names(frame: pd.DataFrame, *columns: str) -> list[tuple[str, ...]]:
    rows = frame.loc[:, list(columns)].astype("string").fillna("")
    return sorted({tuple(str(value) for value in row) for row in rows.itertuples(index=False)})


def common_notes(opened: Opened, stored_cutoff: pd.DataFrame) -> list[dict[str, Any]]:
    """세 탭이 모두 내는 차례(지금 화면 머리) — SB-19 · SB-20 · EQ-04 · EQ-12."""
    session = opened.session
    return [
        legacy_trace_note(session),
        unmerged_note(session),
        unscheduled_note(session),
        missing_cutoff_note(screen_processes(opened), stored_cutoff),
    ]


# --------------------------------------------------------------------------- 표 꼴
def _cell(value: Any, text: str | None = None) -> dict[str, Any]:
    """칸 하나 — 보일 글이 없으면 칸 설정 없는 `st.dataframe` 수 칸 글
    (`cell_text.dataframe_default_number` — 쉼표 없는 정수 · 소수 넷째 자리 반올림 · 끝 0 뗌)."""
    import pandas as pd

    from capa_simulation.api.cell_text import dataframe_default_number

    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return {"value": None, "text": ""}
    if hasattr(value, "item") and not isinstance(value, str):
        value = value.item()
    if isinstance(value, float) and value.is_integer() and text is None:
        return {"value": int(value), "text": dataframe_default_number(value)}
    if isinstance(value, int) and not isinstance(value, bool):
        return {"value": value, "text": dataframe_default_number(value) if text is None else text}
    if isinstance(value, float):
        return {"value": value, "text": dataframe_default_number(value) if text is None else text}
    if hasattr(value, "isoformat"):
        shown = value.isoformat()[:10]
        return {"value": shown, "text": shown if text is None else text}
    return {"value": value, "text": str(value) if text is None else text}


def frame_table(
    frame: pd.DataFrame,
    *,
    labels: Mapping[str, str] | None = None,
    texts: Mapping[str, Callable[[Any], str]] | None = None,
    numeric: Sequence[str] = (),
    hidden: Sequence[str] = (),
    dates: Sequence[str] = (),
) -> dict[str, Any]:
    """읽기 표 덩이(공용 `DataTable` 꼴) — 칸마다 {원래 값, 보일 글}. 칸 이름은 원본 그대로.
    표 도구 막대 CSV 는 이 프레임으로 짓고 설비 화면 내려받기 등급부터다(지금 설비 화면 표는 모두
    `grade_ui.toolbar_scope("equipment.export")` 안 — `table_csv.offer`). `hidden` 칸은 자료에
    두되 화면이 그리지 않고 CSV 에도 들지 않는다(지금 `column_config={칸: None}`). `dates` 칸은
    지금 `DateColumn` 을 건 칸이다 — CSV 의 시각이 날만이다(`table_csv` 모듈 설명)."""
    from capa_simulation.api.table_csv import offer

    names = [str(column) for column in frame.columns]
    number_columns = set(numeric) | {
        name for name, kind in zip(names, frame.dtypes, strict=True) if kind.kind in "iuf"
    }
    rows = []
    for record in frame.itertuples(index=False, name=None):
        row = []
        for name, value in zip(names, record, strict=True):
            maker = (texts or {}).get(name)
            row.append(_cell(value, maker(value) if maker is not None else None))
        rows.append(row)
    block = {
        "columns": [
            {
                "name": name,
                "label": (labels or {}).get(name, name),
                "kind": "number" if name in number_columns else "text",
                "align": "right" if name in number_columns else "left",
                **({"hidden": True} if name in hidden else {}),
            }
            for name in names
        ],
        "rows": rows,
        "height": "content",
    }
    return offer(block, frame, action="equipment.export", dates=dates)


# --------------------------------------------------------------------------- Summary › Main
QUESTIONS: Final = ("가용대수", "호기 현황", "비가동 호기", "Qual 일정", "단계 전환")
AVAILABILITY_VIEWS: Final = ("주차별 추이", "공정별 내역")
EXPRESSIONS: Final = ("차트", "표")
WEEKLY_HEADING: Final = "#### 주차별 설비 현황"
PROCESS_HEADING: Final = "#### 공정소분류별 현황"
NO_UNITS_TEXT: Final = "조건에 맞는 설비가 없습니다."
# 호기 없는 Main 본문 한 줄 — 지금 app_pages/available_equipment_status 의 st.caption 글.
NO_FLEET_TEXT: Final = "등록된 호기가 없습니다."
FILTER_COLUMNS: Final = ("공정구분", "투자구분", "공정대분류")
PERIOD_ERROR: Final = "시작일은 종료일보다 늦을 수 없습니다."
# 읽기 표 높이 — 지금 st.dataframe 기본(`height="auto"` — 열 줄까지, 넘으면 표 안 스크롤 · 350px 은
# 지금 앱 머리 없는 Chrome 실측 — 샘플 관측).
AUTO_TABLE_ROWS: Final = 10
AUTO_TABLE_HEIGHT_PX: Final = 350


def glide_sized(table: dict[str, Any], rows: int) -> dict[str, Any]:
    """칸 설정 없는 st.dataframe 꼴 — 칸마다 자동 폭(화면이 glide 처럼 표본 줄 글 폭을 잰다), 열
    줄을 넘으면 350px 표 안 스크롤(지금 기본 높이)."""
    for column in table["columns"]:
        column["auto"] = True
    if rows > AUTO_TABLE_ROWS:
        table["height"] = AUTO_TABLE_HEIGHT_PX
    return table


# 지금 Altair 막대 높이(`equipment_explorer._availability` 의 `.properties(height=300)`).
WEEKLY_HEIGHT_PX: Final = 300
# 「가용 대 필요」 보기(views-17 — 12-04 아침 M6 (가), React 판 단독) — 공정 하나를 고른 동안 주차별
# 가용 선 + 필요 선(소요대수는 생산계획년월 단위라 달 값을 그 달 주차에 편 계단). 공정이 하나가
# 아니거나 소요대수를 읽지 못하면 보기를 잠그고 까닭(UI-INP-07). 「주차별 추이」 그림(weekly_chart ·
# weekly.figure)은 그대로.
NEED_VIEW: Final = "가용 대 필요"
NEED_AVAILABLE: Final = "가용대수"
NEED_REQUIRED: Final = "필요대수"
NEED_LOCK_ONE: Final = "공정을 하나만 고르면 가용 대 필요를 봅니다 — 필요 대수는 공정마다 다릅니다."
NEED_LOCK_UNREAD: Final = (
    "시나리오 소요대수를 읽지 못해 가용 대 필요를 그리지 않습니다 — 「Static 대비 일정」 탭이 "
    "까닭을 알립니다."
)


def default_period(today: date) -> tuple[date, date]:
    """`equipment_explorer.render_equipment_period` 의 처음 값 — 이달 1일 ~ 오늘 + 12주."""
    return date(today.year, today.month, 1), today + timedelta(weeks=12)


# 공용 공정 칸의 출처 이름(지금 app_pages/available_equipment_status.SHARED_PROCESS_SCREEN —
# shared_process.FOLLOWERS 「가용설비」).
SHARED_PROCESS_SCREEN: Final = "가용설비"


def shared_processes(
    shared: Sequence[str], equipment: pd.DataFrame, baseline: pd.DataFrame, labels: Any
) -> tuple[list[str], list[str], Callable[[object], str]]:
    """Main 의 공정소분류는 조회 조건 패널의 공용 공정 칸이다(지금 `equipment_explorer` 의
    `shared_screen` 갈래 — 2026-11-08 사용자 답 P1). 선택지는 설비 마스터 공정소분류 ∪ 기존보유
    공정을 보이는 글자 차례로, 걸리는 공정은 공용 값 가운데 그 선택지에 있는 것(선택지 차례 —
    `shared_process.applied`)이다. 돌려주는 값: (선택지 · 걸린 공정 · 보이는 글자 함수)."""
    owned = set(_options(equipment, "공정소분류")) | set(_options(baseline, "공정"))
    process_format = labels.unique_format_func(owned)
    options = sorted(owned, key=lambda process: (process_format(process), process))
    held = {str(value) for value in shared}
    hits = [option for option in options if option in held]
    return options, hits, process_format


def process_row(
    options: Sequence[str],
    hits: Sequence[str],
    shared: Sequence[str],
    text: Callable[[object], str],
    origin: str | None,
) -> dict[str, Any]:
    """조회 조건 패널의 공용 공정 줄 — 지금 `process_field.render_process_filter(screen="가용설비")`
    와 같은 글 · 아이콘 · 강조 · 풍선 · 출처(다른 화면에서 온 값이 이 화면에 걸렸을 때만)."""
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.components.process_field import (
        FIELD_LABEL,
        filter_help,
        filter_value,
        first_and_rest,
        origin_status,
    )

    allowed = set(options)
    gone = [str(value) for value in shared if str(value) not in allowed]
    source = origin if hits and origin and origin != SHARED_PROCESS_SCREEN else None
    status = origin_status(source)
    markdown = filter_value(hits, options, text)
    plain = markdown if not hits else first_and_rest([text(value) for value in hits])
    return {
        "slug": "process",
        "name": FIELD_LABEL,
        "screen": SHARED_PROCESS_SCREEN,
        "status": None if status is None else {"text": status},
        "value": plain,
        "markdown": markdown,
        "icon": "filter_alt_off" if gone and not hits else "filter_alt",
        "pending": False,
        "disabled": not options,
        "accent": bool(hits),
        "help": (
            " · ".join(text(value) for value in hits)
            if filter_help(hits, lambda value: literal_markdown(text(value)))
            else None
        ),
        "options": list(options),
        "texts": [text(option) for option in options],
        "selected": list(hits),
        "missing": gone,
    }


def picker_texts() -> dict[str, str]:
    """공용 공정 팝업 글(지금 process_field 판 — 산출 결과 화면과 같은 글)."""
    from capa_simulation.api.calculation_result_view import PICKER_TEXTS
    from capa_simulation.components.process_field import FIELD_LABEL

    return {"title": FIELD_LABEL, "icon": "filter_alt", **PICKER_TEXTS}


# 첫 데이터 안내 단추의 풍선 — 지금 app_pages/available_equipment_status.FIRST_DATA_HELP(같은 글 —
# 시험이 페이지 상수와 맞댄다).
FIRST_DATA_HELP: Final = (
    "처음 쓰는 화면입니다 — 설비 마스터를 「엑셀·CSV로 한꺼번에」 팝업에 붙여넣어 편집본에 "
    "넣고, 설비 마스터 탭 「저장 전 변경」 에서 리비전을 저장하면 첫 데이터가 섭니다."
)
FIRST_DATA_LABEL: Final = "설비 데이터 입력"
FIRST_DATA_ROW_ACTION: Final = "설비 마스터 탭에서 붙여넣기"


def first_data_block(opened: Opened) -> dict[str, Any] | None:
    """저장된 설비 데이터가 없는 회차의 Main 머리 안내 — 지금 페이지 first_action(「설비 데이터
    입력」 primary 단추 + 풍선, 설비 · Space 저장 등급만)과 `_render_first_data_checklist`(설비
    마스터 · 비가동 일정 · 공정별 Cut-off 건수 줄 — 앞 둘에 「설비 마스터 탭에서 붙여넣기」 단추,
    저장 등급만). 저장본이 있으면 None."""
    if opened.session.snapshot is not None:
        return None
    from capa_simulation.auth import request_context
    from capa_simulation.persistence.equipment_cache import load_process_cutoff

    can_import = request_context.screen_allowed("equipment.save")
    counts = (0, 0, len(load_process_cutoff(opened.equipment_db)))
    titles = ("설비 마스터", "비가동 일정", "공정별 Cut-off")
    return {
        "button": (
            {"label": FIRST_DATA_LABEL, "icon": "add", "help": FIRST_DATA_HELP}
            if can_import
            else None
        ),
        "rows": [
            {
                "mark": "✓" if count else "✗",
                "title": title,
                "count": f"{count:,}건",
                "action": FIRST_DATA_ROW_ACTION if can_import and index < 2 else None,
            }
            for index, (title, count) in enumerate(zip(titles, counts, strict=True))
        ],
    }


def period_limits(start: date, end: date, today: date) -> list[str]:
    """조회일 범위 칸(지금 `date_range_field` — min · max 없음)이 고를 수 있는 범위 — 오늘 앞뒤 십
    년, 값이 그 밖이면 값까지(지금 `date_panel._limits`)."""
    from capa_simulation.components.date_panel import _limits

    low, high = _limits((start, end), None, None, today)
    return [low.isoformat(), high.isoformat()]


def _day(raw: str | None, fallback: date) -> date:
    if not raw:
        return fallback
    try:
        return date.fromisoformat(raw)
    except ValueError as error:
        raise ViewError(422, "bad_day", f"없는 날입니다: {raw}") from error


def _picked(raw: str | None) -> tuple[str, ...]:
    if not raw:
        return ()
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise ViewError(422, "bad_filter", "거름 값이 JSON 목록이 아닙니다.") from error
    if not isinstance(value, list):
        raise ViewError(422, "bad_filter", "거름 값이 JSON 목록이 아닙니다.")
    return tuple(str(item) for item in value)


def _options(frame: pd.DataFrame, column: str) -> list[str]:
    if column not in frame.columns:
        return []
    return sorted(frame[column].dropna().astype(str).unique().tolist())


def no_fleet_blocks(opened: Opened) -> dict[str, Any]:
    """호기 없는 Summary › Main — 지금 화면 「샘플 데이터」 끈 모습(12-06 물음 1 (가)). 탐색기를
    부르지 않아 볼 내용 · 보기 · 표현 줄 · 조건 카드 칸 · 조회 조건 패널의 공용 공정 줄이 서지 않고,
    사이드바 「설비 조회 조건」 카드에 값 한 마디 「조회할 호기 없음」 + 풍선(새 앱 글
    `space_no_fleet.NO_UNITS_HELP` — 스위치 구절 없음, stale-texts), 본문에 「등록된 호기가
    없습니다.」 한 줄만 둔다. 저장본이 없으면 첫 데이터 안내는 그대로 선다(지금 `first_action` 은
    스위치와 무관). 호기 알림은 싣지 않는다(해소 칸도 없음)."""
    from capa_simulation.api.space_no_fleet import NO_UNITS_HELP
    from capa_simulation.components.sample_data import NO_UNITS_MARK

    out: dict[str, Any] = {
        f"{SUMMARY}/no_units": {"text": NO_UNITS_MARK, "help": NO_UNITS_HELP},
        f"{SUMMARY}/alerts.units": [],
    }
    first_data = first_data_block(opened)
    if first_data is not None:
        out[f"{SUMMARY}/first_data"] = first_data
    out[f"{SUMMARY}/empty"] = {"items": [NO_FLEET_TEXT]}
    return out


def explore_blocks(opened: Opened, query: Mapping[str, str], mode: str) -> dict[str, Any]:
    """Summary › Main(가용대수 — 주차별 추이 · 공정별 내역) 덩이와 조건 카드 재료(기준일 · 단계
    전환 거름 칸 재료 포함 — `equipment_explore_views.card_parts`). 가용대수 밖 볼 내용 넷은 따로
    창구(`equipment_main_view`)다. 호기가 없으면 끈 모습 덩이(`no_fleet_blocks`)만이다."""
    from capa_simulation.services.equipment_units import format_unit_count
    from capa_simulation.services.simulation_cache import get_weekly_equipment_availability

    if empty_fleet(opened):
        return no_fleet_blocks(opened)
    baseline, equipment, downtime = calculation_frames(opened)
    labels = opened.labels
    first, last = default_period(opened.today)
    start, end = _day(query.get("start"), first), _day(query.get("end"), last)
    shared = _picked(query.get("processes"))
    picked = {column: _picked(query.get(f"f.{column}")) for column in FILTER_COLUMNS}
    process_options, hits, process_format = shared_processes(shared, equipment, baseline, labels)
    processes = tuple(hits)
    card = {
        "filters": [
            {
                "column": column,
                "options": _options(equipment, column),
                "picked": list(picked[column]),
            }
            for column in FILTER_COLUMNS
        ],
        "period": [start.isoformat(), end.isoformat()],
        "default_period": [first.isoformat(), last.isoformat()],
        "period_limits": period_limits(start, end, opened.today),
    }
    filtered = equipment
    for column, values in (("공정소분류", processes), *picked.items()):
        if values and column in filtered.columns:
            filtered = filtered.loc[filtered[column].isin(values)]
    filtered = filtered.copy()
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN

    filtered_downtime = downtime.loc[
        downtime[EQUIPMENT_ID_COLUMN].isin(filtered[EQUIPMENT_ID_COLUMN])
    ].copy()
    filtered_baseline = (
        baseline.loc[baseline["공정"].isin(processes)].copy() if processes else baseline
    )
    # 걸린 조건 줄 — 공정은 조회 조건 패널의 공용 공정 칸이라 머리 띠 공정 칩이 이미 말한다(지금
    # 탐색기 shared_screen 갈래 — 이 줄에 거듭 적지 않음, 설계 규칙 UI-TXT-07). 카드 세 칸만.
    active = [f"{name}: {', '.join(values)}" for name, values in picked.items() if values]
    out: dict[str, Any] = {
        f"{SUMMARY}/card": card,
        f"{SUMMARY}/filters": {"items": active},
        f"{SUMMARY}/process": process_row(
            process_options, hits, shared, process_format, query.get("porigin") or None
        ),
        f"{SUMMARY}/picker": picker_texts(),
        f"{SUMMARY}/alerts.units": unit_notes(opened, equipment),
    }
    # 기준일 · 단계 전환 거름 칸(카드 — 고른 값과 상관없는 재료).
    from capa_simulation.api import equipment_explore_views as more

    card.update(more.card_parts(opened.today))
    first_data = first_data_block(opened)
    if first_data is not None:
        out[f"{SUMMARY}/first_data"] = first_data
    if start > end:
        out[f"{SUMMARY}/error"] = {"items": [PERIOD_ERROR]}
        return out
    weekly = get_weekly_equipment_availability(
        filtered_baseline, filtered, filtered_downtime, start_date=start, end_date=end
    )
    if weekly.empty:
        out[f"{SUMMARY}/empty"] = {"items": [NO_UNITS_TEXT]}
        return out
    latest = weekly.loc[weekly["주차시작일"].eq(weekly["주차시작일"].max())]
    available = float(latest["가용대수"].sum())
    total = float(latest["총대수"].sum())
    inactive = float(latest["비가동대수"].sum())
    summary = (
        f"마지막 주 {latest['Weeknum'].iloc[0]} · {latest['주차종료일'].max():%Y-%m-%d} 기준"
        f"　총 {format_unit_count(total)}대 · 가용 {format_unit_count(available)}대 · 비가동 "
        f"{format_unit_count(inactive)}대 · 가용률 {available / total if total else 0:.1%}"
    )
    trend = (
        weekly.groupby(["주차시작일", "Weeknum"], as_index=False)[["가용대수", "비가동대수"]]
        .sum()
        .sort_values("주차시작일")
    )
    long = trend.melt(
        id_vars=["주차시작일", "Weeknum"],
        value_vars=["가용대수", "비가동대수"],
        var_name="상태",
        value_name="대수",
    )
    out[f"{SUMMARY}/weekly.heading"] = {"items": [WEEKLY_HEADING]}
    out[f"{SUMMARY}/weekly.value"] = {"items": [summary]}
    out[f"{SUMMARY}/weekly.table"] = _weekly_table(long)
    # 「표」 보기 · 공정별 내역 표는 칸 설정 없는 st.dataframe(지금 _availability) — 자동 폭 · 열 줄
    # 넘으면 350px.
    out[f"{SUMMARY}/weekly.trend"] = glide_sized(
        frame_table(trend.assign(주차시작일=_iso(trend["주차시작일"]))), len(trend)
    )
    out[f"{SUMMARY}/weekly.figure"] = weekly_figure(trend, mode)
    # 「가용 대 필요」(views-17) — 공정 하나일 때만 그림, 아니면 잠김 까닭.
    out.update(need_blocks(opened, processes, trend, mode))
    from capa_simulation.services.equipment_contract import STATUS_COUNT_COLUMNS

    process_rows = latest.loc[
        :,
        [
            "공정소분류",
            "기존보유대수",
            "추가설비대수",
            "총대수",
            "가용대수",
            "비가동대수",
            *STATUS_COUNT_COLUMNS.values(),
        ],
    ].sort_values(["비가동대수", "공정소분류"], ascending=[False, True])
    out[f"{SUMMARY}/process.heading"] = {"items": [PROCESS_HEADING]}
    # 지금 `_table` 처럼 공정 칸은 값부터 표시명이다(차례는 원본 공정명으로 위에서 정했다).
    out[f"{SUMMARY}/process.table"] = glide_sized(
        frame_table(labels.frame(process_rows, "공정소분류")), len(process_rows)
    )
    return out


def _iso(series: pd.Series) -> list[str]:
    return [value.date().isoformat() if hasattr(value, "date") else str(value) for value in series]


def _weekly_table(long: pd.DataFrame) -> dict[str, Any]:
    """주차 막대 자료 — 지금 Altair 자료와 같은 긴 꼴(주차시작일 · Weeknum · 상태 · 대수)."""
    columns = ["주차시작일", "Weeknum", "상태", "대수"]
    rows = [
        [
            {"value": start, "text": start},
            {"value": str(week), "text": str(week)},
            {"value": str(state), "text": str(state)},
            {"value": float(count), "text": f"{float(count):,.2f}"},
        ]
        for start, week, state, count in zip(
            _iso(long["주차시작일"]), long["Weeknum"], long["상태"], long["대수"], strict=True
        )
    ]
    return {
        "columns": [
            {"name": name, "label": name, "kind": "text", "align": "left"} for name in columns
        ],
        "rows": rows,
        "height": "content",
    }


def weekly_chart(trend: pd.DataFrame) -> Any:
    """주차 막대 그림 — 지금 `equipment_explorer._availability` 의 Altair 그림 그대로(쌓기 ·
    가용 / 비가동 색 · 범례 위 · 높이 300 · 주 수로 고르는 막대 머리 반경). 토큰 색은 부르는
    테마로 읽는다."""
    import altair as alt

    from capa_simulation.components.equipment_explorer import _WEEKLY_BAR_SPAN_PX
    from capa_simulation.design import tokens

    long = trend.melt(
        id_vars=["주차시작일", "Weeknum"],
        value_vars=["가용대수", "비가동대수"],
        var_name="상태",
        value_name="대수",
    )
    corner_radius = tokens.bar_corner_radius(_WEEKLY_BAR_SPAN_PX / max(len(trend), 1))
    return (
        alt.Chart(long)
        .mark_bar(cornerRadiusTopLeft=corner_radius, cornerRadiusTopRight=corner_radius)
        .encode(
            x=alt.X(
                "Weeknum:N", sort=trend["Weeknum"].tolist(), axis=alt.Axis(title=None, labelAngle=0)
            ),
            y=alt.Y("sum(대수):Q", stack="zero", title="설비 (대)"),
            color=alt.Color(
                "상태:N",
                scale=alt.Scale(
                    domain=["가용대수", "비가동대수"], range=[tokens.ACCENT, tokens.STATUS_WARNING]
                ),
                legend=alt.Legend(title=None, orient="top"),
            ),
            tooltip=["Weeknum:N", "상태:N", alt.Tooltip("대수:Q", format=",.2~f")],
        )
        .properties(height=WEEKLY_HEIGHT_PX)
    )


def weekly_figure(trend: pd.DataFrame, mode: str) -> dict[str, Any]:
    """주차 막대 그림 덩이 — 그 테마의 토큰 색으로 지은 Altair 그림의 Vega-Lite 꼴
    (`altair_payload`)."""
    from capa_simulation.api import figures, vega_charts

    picked: figures.Mode = "dark" if mode == "dark" else "light"
    chart = figures.build_in_mode(picked, lambda: weekly_chart(trend))
    return vega_charts.altair_payload(chart, mode=picked)


def required_by_month(opened: Opened, process: str) -> dict[int, float] | None:
    """그 공정의 달 소요대수(생산계획년월 → 대수) — 같은 화면 「Static 대비 일정」 탭이 읽는
    시나리오 소요대수(`simulation_cache.scenario_required_equipment` — 같은 시뮬레이션 DB · 시나리오
    · 조회기간 `CalcSource`)를 그 공정 · 달로 더한다(확보율 셈 `calculate_securement_rate` 와 같은
    묶음). 소요대수가 없는 달은 빠진다(그 주는 필요 선이 끊김 — 0 아님, UI-DAT-06). 읽지 못하면
    None(보기를 잠금 — Summary 덩이는 그대로 선다)."""
    import pandas as pd

    from capa_simulation.api.shortening_view import page_context
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.services.simulation_cache import (
        scenario_cache_key,
        scenario_required_equipment,
    )

    if opened.source is None:
        return None
    try:
        context = page_context(opened.source, opened.selected)
        key = scenario_cache_key(
            context.reference_version,
            context.active_scenario,
            context.selected_start_month,
            context.selected_end_month,
            route_exceptions=context.route_exceptions.declaration,
        )
        frame = scenario_required_equipment(
            key,
            scenario_tables=context.active_scenario["tables"],
            reference_tables=context.reference_tables,
        )()
    except (*BOOTSTRAP_ERRORS, KeyError, TypeError, ValueError):
        return None
    if not {"공정", "생산계획년월", "소요대수"} <= set(frame.columns):
        return None
    rows = frame.loc[frame["공정"].astype("string").str.strip().eq(process)]
    months = pd.to_numeric(rows["생산계획년월"], errors="coerce")
    values = pd.to_numeric(rows["소요대수"], errors="coerce")
    sums = values.groupby(months).sum(min_count=1)
    out: dict[int, float] = {}
    for month, value in zip(sums.index.tolist(), sums.tolist(), strict=True):
        if pd.notna(month) and pd.notna(value):
            out[int(month)] = float(value)
    return out


def need_points(trend: pd.DataFrame, required: Mapping[int, float]) -> pd.DataFrame:
    """주차마다 가용 · 필요 — 필요는 그 주가 귀속되는 달(`iso_week_calendar.owning_month` — 일수가
    더 많은 달)의 달 값(계단), 그 달 값이 없으면 빈 값. 부족 = 필요 > 가용."""
    import pandas as pd

    from capa_simulation.services.iso_week_calendar import owning_month

    rows = []
    for start, week, available in zip(
        trend["주차시작일"], trend["Weeknum"], trend["가용대수"], strict=True
    ):
        day = start.date() if hasattr(start, "date") else date.fromisoformat(str(start)[:10])
        need = required.get(owning_month(day))
        rows.append(
            {
                "주차시작일": day.isoformat(),
                "Weeknum": str(week),
                NEED_AVAILABLE: float(available),
                NEED_REQUIRED: None if need is None else float(need),
                "부족": need is not None and float(need) > float(available),
            }
        )
    return pd.DataFrame(
        rows, columns=["주차시작일", "Weeknum", NEED_AVAILABLE, NEED_REQUIRED, "부족"]
    )


def need_chart(points: pd.DataFrame) -> Any:
    """「가용 대 필요」 그림 — 주차별 가용 선(실선 · 점) + 필요 선(달 값 계단 · 끊은 선), 필요가
    가용을 넘는 주는 필요 선 위 채운 세모 표지(색만으로 말하지 않음 — UI-ACC-03). 값 풍선(React 판
    곧바로 — B18 (나))에 그 주 두 값. 「주차별 추이」 그림과 같은 vega 묶음 · 토큰 색 · 높이."""
    import altair as alt

    from capa_simulation.design import tokens

    weeks = points["Weeknum"].tolist()
    # 두 값을 한 풍선에 — 상태 줄마다 그 주 가용 · 필요 칸(「가용」 · 「필요」)을 함께 든다.
    wide = points.assign(가용=points[NEED_AVAILABLE], 필요=points[NEED_REQUIRED])
    long = wide.melt(
        id_vars=["주차시작일", "Weeknum", "부족", "가용", "필요"],
        value_vars=[NEED_AVAILABLE, NEED_REQUIRED],
        var_name="상태",
        value_name="대수",
    )
    tooltip = [
        alt.Tooltip("Weeknum:N", title="주차"),
        alt.Tooltip("가용:Q", title=NEED_AVAILABLE, format=",.2~f"),
        alt.Tooltip("필요:Q", title=NEED_REQUIRED, format=",.2~f"),
    ]
    x = alt.X("Weeknum:N", sort=weeks, axis=alt.Axis(title=None, labelAngle=0))
    color = alt.Color(
        "상태:N",
        scale=alt.Scale(
            domain=[NEED_AVAILABLE, NEED_REQUIRED], range=[tokens.ACCENT, tokens.STATUS_WARNING]
        ),
        legend=alt.Legend(title=None, orient="top"),
    )
    base = alt.Chart(long).encode(x=x, color=color, tooltip=tooltip)
    available = (
        base.transform_filter(alt.datum.상태 == NEED_AVAILABLE)
        .mark_line(point=True)
        .encode(y=alt.Y("대수:Q", title="설비 (대)"))
    )
    required = (
        base.transform_filter(alt.datum.상태 == NEED_REQUIRED)
        .mark_line(interpolate="step-after", strokeDash=[6, 3])
        .encode(y=alt.Y("대수:Q"))
    )
    short = (
        base.transform_filter((alt.datum.상태 == NEED_REQUIRED) & alt.datum.부족)
        .mark_point(shape="triangle-up", filled=True, size=70)
        .encode(y=alt.Y("대수:Q"))
    )
    return alt.layer(available, required, short).properties(height=WEEKLY_HEIGHT_PX)


def need_blocks(
    opened: Opened, processes: Sequence[str], trend: pd.DataFrame, mode: str
) -> dict[str, Any]:
    """「가용 대 필요」 덩이 — 공정 하나면 그림(`need.figure` — Vega-Lite 꼴)과 부족
    주(`need.short`), 아니면 잠김 까닭(`need.lock`). 소요대수를 읽지 못해도 잠김 까닭으로
    그친다(Summary 덩이는 그대로)."""
    from capa_simulation.api import figures, vega_charts

    if len(processes) != 1:
        return {f"{SUMMARY}/need.lock": {"text": NEED_LOCK_ONE}}
    required = required_by_month(opened, str(processes[0]))
    if required is None:
        return {f"{SUMMARY}/need.lock": {"text": NEED_LOCK_UNREAD}}
    points = need_points(trend, required)
    picked: figures.Mode = "dark" if mode == "dark" else "light"
    chart = figures.build_in_mode(picked, lambda: need_chart(points))
    return {
        f"{SUMMARY}/need.figure": vega_charts.altair_payload(chart, mode=picked),
        f"{SUMMARY}/need.short": {
            "items": [str(week) for week in points.loc[points["부족"], "Weeknum"]]
        },
    }


# --------------------------------------------------------------------------- Preference
# 입력 비가동은 설비 시나리오마다 따로다(설비 0039 — 일정 리비전이 든다). 지금 앱 글은 공용 값을
# 말해 시나리오를 말하는 자리만 새 글로 둔다.
MANUAL_COLUMNS_HELP: Final = (
    "열은 사이드바 조회기간의 생산월 — 공정별 Cut-off 의 W/D 월(공정 Capa 상세와 같은 달)입니다. "
    "빈칸은 0 이고, 조회기간 밖에 저장된 칸은 그대로 둡니다. 값은 설비 시나리오마다 따로이고, "
    "시나리오를 복제하면 따라갑니다."
)
MANUAL_SAVE_HELP: Final = (
    "적은 칸을 {place}의 새 리비전으로 저장합니다{official}. 다른 설비 시나리오의 값은 "
    "그대로입니다. 저장 전에는 이 탭에만 남습니다."
)
MANUAL_EMPTY_CAPTION: Final = "아직 넣은 입력 비가동이 없습니다"
MANUAL_LOCK_REASON: Final = (
    "{place} 최신 r{latest}의 입력 비가동이 지금 보는 리비전과 달라 표를 잠갔습니다 — 사이드바 "
    "「설비 시나리오」 에서 최신을 불러온 뒤 고치세요."
)
MANUAL_BEHIND_REASON: Final = (
    "지금 보는 리비전이 {place} 최신 r{latest}{particle} 아니라 표를 잠갔습니다 — 사이드바 「설비 "
    "시나리오」 에서 최신을 불러온 뒤 고치세요."
)
MANUAL_SAVED_TEXT: Final = "{place} 새 리비전 r{no}{particle} 저장했습니다{official}."
MANUAL_WITHHELD_TEXT: Final = (
    " 공식으로 지정하지 않은 더 새 리비전이 있어 공식 지정은 하지 않았습니다 — 시나리오 관리 › "
    "설비 시나리오에서 하세요."
)
MANUAL_SCHEDULE_MOVED_TEXT: Final = " 일정도 그 사이 저장된 최신 r{no}의 것으로 바뀌었습니다."
MANUAL_STAYED_TEXT: Final = (
    " 저장하지 않은 설비 편집이 있어 이 탭은 r{no}에 그대로 있습니다 — 최신을 불러오면 저장한 값이 "
    "보입니다."
)
MANUAL_UNCHANGED_TEXT: Final = (
    "바뀐 것이 없습니다 — 보이는 칸의 값이 지금 입력 비가동 그대로라 새 리비전을 만들지 않았습니다."
)
MANUAL_DROPPED_TEXT: Final = (
    "{place}의 입력 비가동이 고치던 값과 달라져 저장하지 않은 칸 {count}개{particle} 버렸습니다 — "
    "저장본을 다시 그렸습니다."
)
MANUAL_DROPPED_SCENARIO_TEXT: Final = (
    "설비 시나리오가 {place}{direction} 바뀌어 저장하지 않은 입력 비가동 칸 {count}개{particle} "
    "버렸습니다."
)
MANUAL_HISTORY_LIMIT: Final = 20


def _scenario_place(session: EquipmentSession) -> str:
    """글에 끼우는 설비 시나리오 이름 — 새 화면 글은 평문이라 막지 않는다."""
    return f"「{session.scenario_name}」" if session.scenario_name else "이 설비 시나리오"


def manual_changes(opened: Opened) -> tuple[ManualDowntimeChange, ...]:
    """이 설비 시나리오에서 입력 비가동이 바뀐 자리(최근 것부터)."""
    from capa_simulation.persistence.equipment_cache import load_manual_downtime_changes

    scenario_id = opened.session.scenario_id
    if scenario_id is None:
        return ()
    return load_manual_downtime_changes(opened.equipment_db, scenario_id)


def manual_caption(
    session: EquipmentSession, changes: Sequence[ManualDowntimeChange], *, outside: int
) -> str:
    """버전 줄 — 지금 보는 값을 저장한 자리: 「「셋업 가속안」 r4 · 조회기간 밖 저장 2칸 · 저장자 ·
    메모 · 시각」. 이관한 값이면 그 공용 version 을 저장한 사람 · 시각이다."""
    place = _scenario_place(session)
    shown = session.revision_no
    held = next(
        (
            change
            for change in changes
            if change.revision_no is None or shown is None or change.revision_no <= shown
        ),
        None,
    )
    if held is None:
        return f"{place} · {MANUAL_EMPTY_CAPTION}"
    if held.revision_no is not None:
        head = f"{place} r{held.revision_no}"
    else:
        head = f"{place} · 공용 v{held.shared_version}에서 옮긴 값"
        held = next((item for item in changes if item.shared_version and not item.migrated), held)
    parts = [head]
    if outside:
        parts.append(f"조회기간 밖 저장 {outside}칸")
    parts.extend(part for part in (held.saved_by.strip(), held.note.strip()) if part)
    parts.append(f"{held.saved_at:%Y-%m-%d %H:%M}")
    return " · ".join(parts)


def manual_history_frame(changes: Sequence[ManualDowntimeChange]) -> pd.DataFrame:
    """저장 이력 표 — 이 설비 시나리오에서 값을 바꾼 리비전들, 이관 줄, 이관 앞의 공용 저장."""
    import pandas as pd

    from capa_simulation.services.manual_downtime import manual_units_text

    def where(change: ManualDowntimeChange) -> str:
        if change.revision_no is not None:
            return f"r{change.revision_no}"
        return "이관" if change.migrated else f"공용 v{change.shared_version}"

    return pd.DataFrame(
        {
            "리비전": [where(change) for change in changes],
            "저장 시각": [f"{change.saved_at:%Y-%m-%d %H:%M}" for change in changes],
            "저장자": [change.saved_by for change in changes],
            "메모": [
                f"공용 v{change.shared_version}에서 복사" if change.migrated else change.note
                for change in changes
            ],
            "바뀐 칸": pd.Series(
                [None if change.migrated else change.changed_cells for change in changes],
                dtype="Int64",
            ),
            "채운 칸": [change.filled_cells for change in changes],
            "대수 합": [manual_units_text(change.total_units) for change in changes],
        }
    )


def manual_blocks(opened: Opened) -> dict[str, Any]:
    """입력 비가동 표(저장본) · 버전 줄 · 저장 이력 — 고른 설비 시나리오 리비전이 든 값."""
    from capa_simulation.api.manual_values import manual_downtime_of
    from capa_simulation.components.manual_downtime_tab import (
        MANUAL_INTRO_HELP,
        MANUAL_NO_CELLS_HELP,
        MANUAL_REVERT_HELP,
        manual_editor_frame,
        manual_tab_processes,
    )
    from capa_simulation.services.manual_downtime import manual_downtime_hash, period_months
    from capa_simulation.services.month_columns import month_label

    session = opened.session
    profile = manual_downtime_of(opened.equipment_db, session)
    changes = manual_changes(opened)
    months = period_months(*opened.selected)
    snapshot_processes = manual_snapshot_processes(opened)
    processes, absent = manual_tab_processes(snapshot_processes, profile)
    frame = manual_editor_frame(profile, processes, months, opened.labels, absent=absent)
    outside = sum(1 for _, month, _ in profile.rows if month not in set(months))
    period = f"{month_label(months[0])}–{month_label(months[-1])}" if months else "없음"
    history = manual_history_frame(changes[:MANUAL_HISTORY_LIMIT])
    table = frame_table(
        frame.reset_index(drop=True),
        labels={str(month): month_label(month) for month in months},
        texts={str(month): _two_digits for month in months},
        numeric=[str(month) for month in months],
    )
    official = session.is_official_scenario
    return {
        f"{PREFERENCE}/downtime.heading": {
            "items": ["#### :material/event_busy: 월별 비가동대수(입력)"]
        },
        f"{PREFERENCE}/downtime.caption": {
            "items": [manual_caption(session, changes, outside=outside)]
        },
        f"{PREFERENCE}/downtime.table": table,
        f"{PREFERENCE}/downtime.meta": {
            # 화면이 보는 값(시나리오 · 값 지문)과 역할 — 저장이 역할을 되싣는다.
            "value": f"{session.scenario_id}/{manual_downtime_hash(profile.rows)}",
            "official": official,
            "processes": list(processes),
            "months": list(months),
            "help": f"{MANUAL_INTRO_HELP}\n\n지금 열: 생산월 {period}. {MANUAL_COLUMNS_HELP}",
            "save_help": MANUAL_SAVE_HELP.format(
                place=_scenario_place(session),
                official="(공식 설비 시나리오라 바로 공식이 됩니다)" if official else "",
            ),
            "revert_help": MANUAL_REVERT_HELP,
            "locked": _manual_lock(session),
            # 넣을 칸이 없는 화면(공정 없는 설비 시나리오 · 달 없음) — 표 · 저장 줄 · 이력
            # 없이 평문 한 줄과 풍선(지금 `render_manual_downtime_tab` 의 그 갈래).
            "no_cells": (
                {"text": MANUAL_NO_CELLS_TEXT, "help": MANUAL_NO_CELLS_HELP}
                if not processes or not months
                else None
            ),
        },
        f"{PREFERENCE}/history.label": {
            "items": [
                f"저장 이력 {min(len(changes), MANUAL_HISTORY_LIMIT)}건"
                + (
                    f"(최근 {MANUAL_HISTORY_LIMIT}건)"
                    if len(changes) >= MANUAL_HISTORY_LIMIT
                    else ""
                )
            ]
        },
        f"{PREFERENCE}/history.table": frame_table(history),
    }


MANUAL_NO_CELLS_TEXT: Final = "넣을 칸이 없습니다."


def _manual_lock(session: EquipmentSession) -> str | None:
    """표를 잠근 까닭 — 지금 보는 리비전이 이 설비 시나리오의 최신이 아닐 때다(일정 칸과 같은 규칙).
    옛 리비전에서 저장하면 탭이 최신 일정으로 옮겨 가 화면의 수가 일정 몫까지 바뀐다.

    최신에서 **적던 중에** 남이 일정만 저장한 탭은 잠그지 않는다 — 값이 같아 그대로 저장할 수 있고,
    일정도 바뀐다는 것은 저장 알림이 말한다. 최신을 보는 동안의 부름마다 초안에 그 리비전을 적어
    두므로(`newest_id`), 적은 칸을 든 채 옛 리비전을 불러온 탭은 잠긴다."""
    from capa_simulation.services.edit_grid import change_counts
    from capa_simulation.services.korean_particle import subject_particle

    item = _held_manual_draft(session)
    if not session.behind:
        if item is not None:
            item.newest_id = session.schedule_revision_id or ""
        return None
    place, latest = _scenario_place(session), session.latest_revision_no
    if session.manual_stale:
        return MANUAL_LOCK_REASON.format(place=place, latest=latest)
    if item is not None and item.newest_id == session.schedule_revision_id:
        with item.lock:
            if change_counts(item.draft)[0]:
                return None
    return MANUAL_BEHIND_REASON.format(
        place=place, latest=latest, particle=subject_particle(f"r{latest}")
    )


def _held_manual_draft(session: EquipmentSession) -> GridDraft | None:
    """이 탭이 쥔 입력 비가동 초안 — 지금 보는 설비 시나리오 · 값 위의 것일 때만."""
    from capa_simulation.api import grid_drafts

    item = grid_drafts.BOOK.held(*grid_drafts._who(), MANUAL_TABLE)
    schedule = session.snapshot.schedule if session.snapshot is not None else None
    if item is None or schedule is None:
        return None
    same = (session.scenario_id, schedule.manual_hash)
    return item if (_draft_scenario(item), item.content_token) == same else None


def _two_digits(value: Any) -> str:
    from capa_simulation.api import cell_text

    return cell_text.fixed_unit(value, 2, "")


def manual_snapshot_processes(opened: Opened) -> list[str]:
    """행 공정 — 지금 설비 시나리오 저장본의 공정(샘플 fleet 은 쓰지 않는다)."""
    from capa_simulation.services.monthly_equipment_availability import processes_in

    snapshot = opened.session.snapshot
    if snapshot is None:
        return []
    snapshot_baseline, snapshot_equipment, _ = snapshot.calculation_frames()
    return processes_in(snapshot_equipment, snapshot_baseline)


# --------------------------------------------------------------------------- Cut-off
CUTOFF_HEADING: Final = "#### :material/schedule: 공정별 Cut-off"
SETTINGS_TITLE: Final = "가용설비 설정"
# 편집 표 「Cutoff일수」 칸 머리 풍선 — 지금 앱 Cut-off 편집 표 칸 설정의 help 글
# (`components/cutoff_management` — 지금 앱 파일이라 상수로 떼지 않는다)과 같은 글이다. 두 글은
# `tests/test_web_available_equipment.py` 가 묶는다.
CUTOFF_DAYS_HELP: Final = (
    "0 은 「달력 월 그대로」입니다. 비워 두는 것과 뜻이 다릅니다. 소수점은 "
    "내림해 일 단위로 셉니다(35.8 → 35일) — 다른 화면은 그 일수로 적습니다."
)


def cutoff_payload(opened: Opened) -> dict[str, Any]:
    """「가용설비 설정」 팝업 재료 — 저장된 표 · 지문 · 빠진 공정 · 잠금 · 등급."""
    from capa_simulation.api.react_words import CSV_DOWNLOAD_LABEL
    from capa_simulation.auth import request_context
    from capa_simulation.components.cutoff_management import CUTOFF_SAVE_HELP
    from capa_simulation.components.equipment_scenario_status import PREFERENCE_LOCK_MESSAGE
    from capa_simulation.components.equipment_settings_dialog import SETTINGS_HELP
    from capa_simulation.persistence.equipment_cache import load_process_cutoff
    from capa_simulation.services.process_cutoff import (
        PROCESS_CUTOFF_EDIT_COLUMNS,
        build_process_cutoff_template,
        missing_cutoff_processes,
        process_cutoff_fingerprint,
    )

    stored = load_process_cutoff(opened.equipment_db)
    processes = screen_processes(opened)
    shown = (
        stored.loc[:, PROCESS_CUTOFF_EDIT_COLUMNS]
        if not stored.empty
        else build_process_cutoff_template(processes).loc[:, PROCESS_CUTOFF_EDIT_COLUMNS]
    )
    rows = [
        {
            "공정": str(record[0]),
            "Cutoff일수": None if _blank(record[1]) else float(record[1]),
            "비고": "" if _blank(record[2]) else str(record[2]),
        }
        for record in shown.itertuples(index=False, name=None)
    ]
    return {
        "title": SETTINGS_TITLE,
        "help": SETTINGS_HELP,
        "heading": CUTOFF_HEADING,
        "save_help": CUTOFF_SAVE_HELP,
        "fill_help": (
            "설비 마스터와 기존보유대수에 있는데 표에 없는 공정을 빈 행으로 덧붙입니다. "
            "적어 둔 값은 그대로 둡니다."
        ),
        "rows": rows,
        # 편집 표 머리 풍선(열 이름 → 글) — 지금 편집 표 칸 설정의 help 와 같은 글.
        "column_help": {"Cutoff일수": CUTOFF_DAYS_HELP},
        "fingerprint": process_cutoff_fingerprint(stored),
        "missing": missing_cutoff_processes(processes, stored),
        "processes": processes,
        "locked": PREFERENCE_LOCK_MESSAGE if opened.session.is_assumption else None,
        "can_save": request_context.screen_allowed("equipment.cutoff"),
        "labels": {name: opened.labels.label(name) for name in processes},
        # 「표 보기 ▾」 의 `공정` 거름 선택지 글자 — 지금
        # `render_table_view_controls(value_labels=…)` 가 그 상자에 쓰는 `unique_format_func`
        # (겹친 표시명은 「표시명 (원본)」). 값은 원본이다.
        "filter_labels": _filter_labels(opened, [str(row["공정"]) for row in rows]),
        "missing_text": _missing_text(missing_cutoff_processes(processes, stored)),
        # 그 글에서 굵게 그릴 말(지금 `_render_missing_cutoffs` 의 「**빠집니다**」).
        "missing_strong": MISSING_STRONG,
        # 폼 오른쪽 위 왕복 양식 CSV 단추(지금 toolbar_scope("equipment.export") 안 — 등급 밖이면
        # 없음).
        "csv": (
            {"label": CSV_DOWNLOAD_LABEL, "href": f"/api/v1{CUTOFF_CSV_PATH}"}
            if request_context.screen_allowed("equipment.export")
            else None
        ),
    }


def cutoff_csv() -> bytes:
    """왕복 양식 `process_cutoff.csv` — 지금 `_render_roundtrip_csv`: 저장된 표 그대로(감춘 칸
    포함), 비었으면 머리 줄만 든 빈 양식, BOM 붙은 UTF-8. 내려받기 등급 밖이면 403."""
    from capa_simulation.api import space_editor
    from capa_simulation.api.write_gate import screen_refusal
    from capa_simulation.persistence.equipment_cache import load_process_cutoff
    from capa_simulation.services.excel_csv import excel_csv_bytes
    from capa_simulation.services.process_cutoff import PROCESS_CUTOFF_COLUMNS

    refused = screen_refusal("equipment.export")
    if refused is not None:
        raise ViewError(403, *refused)
    try:
        database = space_editor.equipment_database()
    except space_editor.SpaceRequestError as error:
        raise ViewError(error.status, error.code, error.message) from error
    stored = load_process_cutoff(database)
    missing = [column for column in PROCESS_CUTOFF_COLUMNS if column not in stored.columns]
    frame = stored.reindex(columns=[*stored.columns, *missing]) if missing else stored
    return excel_csv_bytes(frame)


def _filter_labels(opened: Opened, values: Sequence[str]) -> dict[str, str]:
    """Cut-off 표 `공정` 거름 선택지(지금 `table_view_controls._options` — 앞뒤 공백 뗀 빈 것
    아닌 값)의 보이는 글자. 표시명이 없으면 빈 사전(글자 = 원본)."""
    options = sorted({str(value).strip() for value in values if str(value).strip()})
    if not opened.labels.labels:
        return {}
    text = opened.labels.unique_format_func(options)
    return {value: str(text(value)) for value in options}


# 「Cut-off 를 적지 않은 공정」 글에서 굵게 그리는 말(지금 `_render_missing_cutoffs`).
MISSING_STRONG: Final = "빠집니다"


def _missing_text(missing: Sequence[str]) -> str | None:
    """팝업 안 「Cut-off 를 적지 않은 공정」 자리 글(`cutoff_management._render_missing_cutoffs` 의
    글 — 표지 없는 평문, 굵게 그릴 말은 `missing_strong` 으로 따로 싣는다)."""
    if not missing:
        return None
    return (
        f"설비는 있는데 Cut-off 를 적지 않은 공정 {len(missing)}개는 월별 가용대수 산출에서 "
        f"{MISSING_STRONG} — {', '.join(missing[:10])}" + (" …" if len(missing) > 10 else "")
    )


def screen_grades() -> dict[str, bool]:
    """이 사람이 이 화면에서 고칠 수 있는 것(화면 판정 — 길 줄이기). 벽은 저장 창구 · 저장소가
    다시 본다. 열람 등급이면 표는 모든 칸이 잠기고 저장 줄이 서지 않는다(지금 화면과 같다)."""
    from capa_simulation.auth import request_context

    return {
        "master": request_context.screen_allowed("equipment.downtime"),
        "manual_downtime": request_context.screen_allowed("equipment.manual_downtime"),
        "cutoff": request_context.screen_allowed("equipment.cutoff"),
        "export": request_context.screen_allowed("equipment.export"),
    }


def screen_texts() -> dict[str, str]:
    """화면 글 가운데 지금 앱 상수인 긴 글(풍선 · 안내) — 글은 서버가 낸다(결정 4)."""
    from capa_simulation.components.equipment_explorer import MAIN_ROW_HELP
    from capa_simulation.components.equipment_save_fields import SAVED_BY_PLACEHOLDER
    from capa_simulation.components.manual_downtime_tab import NOTE_PLACEHOLDER

    return {
        "main_row_help": MAIN_ROW_HELP,
        "note_placeholder": NOTE_PLACEHOLDER,
        "saved_by_placeholder": SAVED_BY_PLACEHOLDER,
        # Preference 잠김 표지 — 지금 `render_manual_downtime_tab` 의
        # st.caption(「:material/lock: 입력 비가동 잠김」, help=까닭).
        "manual_locked_mark": MANUAL_LOCKED_MARK,
    }


MANUAL_LOCKED_MARK: Final = "입력 비가동 잠김"


def _blank(value: Any) -> bool:
    import pandas as pd

    return value is None or (not isinstance(value, str) and bool(pd.isna(value)))


def save_cutoff(body: Mapping[str, Any]) -> dict[str, Any]:
    """Cut-off 를 통째로 갈아 끼운다 — 지문 대조(`expected_fingerprint`). 바뀐 것이 없으면 쓰지
    않는다."""
    import pandas as pd

    from capa_simulation.auth import grades
    from capa_simulation.components.cutoff_management import CUTOFF_UNCHANGED_MESSAGE
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import (
        clear_process_cutoff_cache,
        get_equipment_repository,
        load_process_cutoff,
    )
    from capa_simulation.persistence.equipment_repository import ProcessCutoffConflict
    from capa_simulation.services.process_cutoff import (
        PROCESS_CUTOFF_EDIT_COLUMNS,
        prepare_process_cutoff,
        process_cutoff_fingerprint,
    )

    warm_imports()
    opened = open_view({})
    if opened.session.is_assumption:
        from capa_simulation.components.equipment_scenario_status import PREFERENCE_LOCK_MESSAGE

        raise ViewError(409, "locked", PREFERENCE_LOCK_MESSAGE)
    try:
        grades.require("equipment.cutoff")
    except grades.REFUSALS as error:
        raise ViewError(403, *refusal_parts(error)) from error
    raw_rows = body.get("rows")
    expected = body.get("fingerprint")
    if not isinstance(raw_rows, list) or not isinstance(expected, str):
        raise ViewError(422, "bad_body", "rows · fingerprint 가 없습니다.")
    frame = pd.DataFrame(
        [
            {
                "공정": str(row.get("공정") or "").strip(),
                "Cutoff일수": row.get("Cutoff일수"),
                "비고": str(row.get("비고") or ""),
            }
            for row in raw_rows
            if isinstance(row, Mapping)
        ],
        columns=PROCESS_CUTOFF_EDIT_COLUMNS,
    )
    stored = load_process_cutoff(opened.equipment_db)
    try:
        prepared = prepare_process_cutoff(frame)
    except ValueError as error:
        raise ViewError(422, "invalid", bootstrap_error_message(error)) from error
    if expected == process_cutoff_fingerprint(stored) and process_cutoff_fingerprint(
        prepared
    ) == process_cutoff_fingerprint(stored):
        return {"saved": False, "message": CUTOFF_UNCHANGED_MESSAGE}
    repository = get_equipment_repository(opened.equipment_db)
    try:
        saved = repository.save_process_cutoff(frame, expected_fingerprint=expected)
    except ProcessCutoffConflict as error:
        clear_process_cutoff_cache()
        raise ViewError(
            409,
            "conflict",
            f"{bootstrap_error_message(error)} 최신 저장본으로 다시 열었으니 확인한 뒤 다시 "
            "고치세요.",
        ) from error
    except grades.REFUSALS as error:
        raise ViewError(403, *refusal_parts(error)) from error
    except ValueError as error:
        raise ViewError(422, "invalid", bootstrap_error_message(error)) from error
    clear_process_cutoff_cache()
    return {"saved": True, "message": f"공정별 Cut-off {len(saved):,}건을 저장했습니다."}


# ----------------------------------------------------------------- 입력 비가동 초안 · 저장
def _manual_format() -> Any:
    from capa_simulation.services import edit_grid as eg
    from capa_simulation.services.manual_downtime import MANUAL_DOWNTIME_MAX_UNITS

    return eg.ValueFormat("fixed", 2, min_value=0.0, max_value=MANUAL_DOWNTIME_MAX_UNITS)


def _open_manual_draft(query: Mapping[str, str]) -> dict[str, Any]:
    import pandas as pd

    from capa_simulation.api import grid_drafts
    from capa_simulation.api.drafts import DraftKey
    from capa_simulation.api.manual_values import manual_downtime_of, manual_schedule_id
    from capa_simulation.components.manual_downtime_tab import (
        manual_editor_frame,
        manual_tab_processes,
    )
    from capa_simulation.services import edit_grid as eg
    from capa_simulation.services.korean_particle import direction_particle
    from capa_simulation.services.manual_downtime import manual_downtime_hash, period_months
    from capa_simulation.services.month_columns import month_label

    opened = open_view(query)
    session = opened.session
    profile = manual_downtime_of(opened.equipment_db, session)
    value_hash = manual_downtime_hash(profile.rows)
    months = period_months(*opened.selected)
    processes, absent = manual_tab_processes(manual_snapshot_processes(opened), profile)
    frame = manual_editor_frame(profile, processes, months, opened.labels, absent=absent)
    template = frame.reset_index(drop=True)
    template.insert(0, MANUAL_ID_COLUMN, list(processes))
    month_columns = tuple(str(month) for month in months)
    spec = eg.GridSpec(
        MANUAL_TABLE,
        "입력 비가동",
        ("공정",),
        month_columns,
        _manual_format(),
        id_column=MANUAL_ID_COLUMN,
    )
    for column in month_columns:
        template[column] = pd.to_numeric(template[column], errors="coerce").astype("float64")
    user, tab = grid_drafts._who()
    # 열쇠는 (설비 시나리오, 값 지문, 조회기간)이다 — 리비전 번호로 두면 남이나 내가 일정만 저장해
    # 번호가 올라도 적은 칸이 버려진다.
    target = (
        f"manual/{session.scenario_id}/{value_hash}/"
        f"{months[0] if months else 0}-{months[-1] if months else 0}"
    )
    key = DraftKey(user=user, tab=tab, family="manual_downtime", target=target)
    slot = (user, tab, MANUAL_TABLE)
    previous_id = grid_drafts.BOOK._slots.get(slot)
    dropped, dropped_text = 0, MANUAL_DROPPED_TEXT
    if previous_id is not None:
        try:
            previous = grid_drafts.BOOK.get(previous_id, user)
        except grid_drafts.GridDraftError:
            previous = None
        # 다른 시나리오의 초안은 값이 같아도 버려진다(이관 · 복제 바로 뒤에는 값이 늘 같다).
        moved = previous is not None and _draft_scenario(previous) != str(session.scenario_id)
        if moved:
            dropped_text = MANUAL_DROPPED_SCENARIO_TEXT
        if previous is not None and (moved or previous.content_token != value_hash):
            dropped = eg.change_counts(previous.draft)[0]
    source = grid_drafts.TableSource(MANUAL_TABLE, "입력 비가동", None, spec.fmt, "Preference")

    def build(handle: Any) -> Any:
        return grid_drafts.GridDraft(
            handle=handle,
            source=source,
            spec=spec,
            template=template,
            index=eg.build_index(template, spec),
            revision_id=manual_schedule_id(session) or "-",
            period=opened.selected,
            content_token=value_hash,
        )

    item, made = grid_drafts.BOOK.open(key, MANUAL_TABLE, build, time.time())
    if not session.behind:
        item.newest_id = session.schedule_revision_id or ""
    with item.lock:
        payload = grid_drafts.state_payload(item, with_shell=True)
    payload["created"] = made
    payload["value"] = f"{session.scenario_id}/{value_hash}"
    payload["processes"] = list(processes)
    payload["shell"]["keyCols"] = [{"name": "공정", "width": 180}]
    payload["shell"]["valueLabels"] = [month_label(month) for month in months]
    payload["shell"]["texts"] = {
        **payload["shell"]["texts"],
        "changesLabel": "저장 전 변경",
    }
    place = _scenario_place(session)
    payload["dropped"] = (
        dropped_text.format(
            place=place,
            direction=direction_particle(place),
            count=dropped,
            particle=_object(f"{dropped}개"),
        )
        if dropped
        else None
    )
    return payload


def _draft_scenario(item: GridDraft) -> str:
    """초안이 선 설비 시나리오 — 열쇠 글의 둘째 마디(`_open_manual_draft`)."""
    return item.handle.key.target.split("/")[1]


def _object(word: str) -> str:
    from capa_simulation.services.korean_particle import object_particle

    return object_particle(word)


def manual_draft_source(user: str, tab: str) -> tuple[str, str] | None:
    """그 탭이 저장하지 않은 입력 비가동(고친 칸)을 들었으면 그 초안이 선 (설비 시나리오, 일정
    리비전). 초안이 없거나 열기만 한 것이면 None — 시나리오를 바꾸는 불러오기의 거절과 이어 쓸 쌍이
    읽는다."""
    from capa_simulation.api import grid_drafts
    from capa_simulation.services.edit_grid import change_counts

    item = grid_drafts.BOOK.held(user, tab, MANUAL_TABLE)
    if item is None:
        return None
    with item.lock:
        if not change_counts(item.draft)[0]:
            return None
        return _draft_scenario(item), item.revision_id


def manual_cells_lost(session: EquipmentSession, value_hash: str | None) -> bool:
    """이 탭이 같은 시나리오의 그 값(지문)을 든 리비전으로 옮기면 저장하지 않은 입력 비가동이
    버려지는가 — 적은 칸을 들었고 값이 적기 시작할 때 본 것과 다르면 그렇다. 값이 같으면 초안이
    따라간다."""
    from capa_simulation.services.edit_grid import change_counts

    item = _held_manual_draft(session)
    if item is None or item.content_token == value_hash:
        return False
    with item.lock:
        return change_counts(item.draft)[0] > 0


def drop_manual_draft(user: str, tab: str, *, why: str | None = None) -> bool:
    """그 탭의 입력 비가동 초안을 버린다(확인한 불러오기가 설비 시나리오를 바꾸기 전에 · 적던
    시나리오가 사라졌을 때 — 그때는 까닭 `why` 를 남긴다)."""
    from capa_simulation.api import grid_drafts

    item = grid_drafts.BOOK.held(user, tab, MANUAL_TABLE)
    return item is not None and grid_drafts.BOOK.close(item.handle.draft_id, user, why=why)


def save_manual(body: Mapping[str, Any], query: Mapping[str, str]) -> dict[str, Any]:
    """입력 비가동 저장 — 편집본(서버 초안)의 보이는 칸을 고른 설비 시나리오의 새 리비전으로 쓴다.

    대조는 값으로 한다 — 편집을 시작할 때 본 지문이 그 시나리오 최신의 것과 같으면 그 사이 남이
    일정을 저장했어도 받는다. 화면이 본 역할(`official` — 공식 시나리오인가)이 바뀌었으면 쓰지
    않는다. 저장한 탭은 새 리비전으로 옮긴다(`follow`)."""
    from capa_simulation.api import grid_drafts
    from capa_simulation.auth import grades
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import (
        clear_manual_downtime_cache,
        get_equipment_repository,
    )
    from capa_simulation.persistence.equipment_repository import (
        ManualDowntimeConflict,
        ManualDowntimeRoleChanged,
    )
    from capa_simulation.services import edit_grid as eg

    opened = open_view(query)
    session = opened.session
    user, _tab = grid_drafts._who()
    draft_id = body.get("draft_id")
    # 적던 시나리오가 사라져 버린 초안이면 그 까닭이 먼저다 — 아래 판정은 옮겨 온 시나리오의 것이다.
    gone = grid_drafts.BOOK.why_gone(str(draft_id), user)
    if gone is not None:
        raise ViewError(409, grid_drafts.GONE, f"저장하지 않았습니다 — {gone}")
    locked = _manual_lock(session)
    if locked is not None:
        raise ViewError(409, "locked", locked)
    try:
        grades.require("equipment.manual_downtime")
    except grades.REFUSALS as error:
        raise ViewError(403, *refusal_parts(error)) from error
    if not isinstance(draft_id, str):
        raise ViewError(422, "bad_body", "draft_id 가 없습니다.")
    try:
        item = grid_drafts.BOOK.get(draft_id, user)
    except grid_drafts.GridDraftError as error:
        raise ViewError(error.status, error.code, error.message) from error
    with item.lock:
        if body.get("expected_rev") != item.rev:
            raise ViewError(409, "stale", grid_drafts.STALE_NOTICE)
        _changed, _rows, errors = eg.change_counts(item.draft)
        if errors:
            raise ViewError(409, "bad_cells", grid_drafts.ERRORS_NOTICE.format(n=errors))
        merged = (
            eg.merge_into_template(item.template, item.spec, item.draft)
            if item.draft is not None
            else item.template
        )
        processes = [str(name) for name in merged[MANUAL_ID_COLUMN].tolist()]
        months = [int(column) for column in item.spec.value_columns]
        cells: dict[tuple[str, int], object] = {}
        for position, process in enumerate(processes):
            for month in months:
                value = merged.iloc[position][str(month)]
                cells[(process, month)] = None if _blank(value) else float(value)
        scenario_id = _draft_scenario(item)
        expected = item.content_token
    if scenario_id != session.scenario_id:
        raise ViewError(409, "stale", grid_drafts.STALE_NOTICE)
    official = body.get("official")
    repository = get_equipment_repository(opened.equipment_db)
    try:
        saved = repository.save_schedule_manual_downtime(
            scenario_id,
            cells,
            processes=processes,
            months=months,
            expected_hash=expected,
            expected_official=official if isinstance(official, bool) else None,
            saved_by=str(body.get("saved_by") or ""),
            note=str(body.get("note") or ""),
        )
    except (ManualDowntimeConflict, ManualDowntimeRoleChanged) as error:
        clear_manual_downtime_cache()
        raise ViewError(409, "conflict", bootstrap_error_message(error)) from error
    except grades.REFUSALS as error:
        raise ViewError(403, *refusal_parts(error)) from error
    except ValueError as error:
        raise ViewError(422, "invalid", bootstrap_error_message(error)) from error
    if saved is None:
        return {"saved": False, "message": MANUAL_UNCHANGED_TEXT}
    clear_manual_downtime_cache()
    grid_drafts.BOOK.close(draft_id, user)
    return _manual_saved(session, saved)


def _manual_saved(session: EquipmentSession, saved: ManualDowntimeSaveResult) -> dict[str, Any]:
    """저장 답 — 알림 글과 이 탭이 옮길 쌍. 새 리비전이 그 사이 남이 바꾼 일정 위에 섰으면(일정 쪽
    내용이 이 탭이 보던 것과 다름) 일정도 바뀐다고 말한다. 그때 이 탭이 저장하지 않은 설비 편집을
    들었으면 옮기지 않는다 — 옮기면 그 편집을 버려야 한다. 일정 편집을 든 탭이 이미 앞당겨진
    것이면(`space_draft.schedule_behind`) 편집이 남으므로 그대로 옮긴다."""
    from capa_simulation.api import pair_move, space_draft
    from capa_simulation.api.equipment_scenarios import requested_pair
    from capa_simulation.services.korean_particle import direction_particle

    number = saved.schedule.revision_no
    message = MANUAL_SAVED_TEXT.format(
        place=_scenario_place(session),
        no=number,
        particle=direction_particle(f"r{number}"),
        official=f" — 공식 v{saved.release_no}" if saved.release_no is not None else "",
    )
    if saved.release_withheld:
        message += MANUAL_WITHHELD_TEXT
    new_pair = (saved.schedule.equipment_scenario_id, saved.schedule.schedule_revision_id)
    pair = requested_pair()
    seen = session.snapshot.schedule if session.snapshot is not None else None
    moved = seen is None or seen.content_id != saved.schedule.content_id
    follow: dict[str, str] | None = {
        "scenario_id": new_pair[0],
        "schedule_revision_id": new_pair[1],
    }
    if pair == new_pair or (pair is None and saved.release_no is not None):
        # 쌍을 싣지 않은 탭(새 세션 기본값)은 늘 최신 공식 발행을 읽는다 — 옮길 것이 없다.
        follow = None
    elif moved and space_draft.unsaved_state(*space_draft.who())[0] > 0:
        stays = MANUAL_STAYED_TEXT.format(no=session.revision_no)
        return {"saved": True, "message": message + stays, "revision_no": number, "follow": None}
    if moved or space_draft.schedule_behind(session):
        message += MANUAL_SCHEDULE_MOVED_TEXT.format(no=number - 1)
    if follow is not None:
        pair_move.followed(pair or (new_pair[0], session.schedule_revision_id), new_pair)
    return {"saved": True, "message": message, "revision_no": number, "follow": follow}


# --------------------------------------------------------------------------- 화면 값 묶음
# 보는 탭 몫(질의 `tab`) — 지금 화면은 그 회차에 보이는 탭 본문만 셈한다(`NestedTab` · 사양
# R23 — 설비 마스터 회차에 Summary 의 주차 가용대수 셈이 없다. 2026-12-05 아침 답 AE15 (가)
# 「나눔」). summary 는 Summary › Main(가용대수 — 볼 내용 넷은 따로 창구 `equipment_main_view`),
# gap 은 Summary › 「Static 대비 일정」 회차의 머리 덩이만이다(그 탭 값 · 알림은 따로 창구
# `availability_gap_view`).
TABS: Final = ("master", "summary", "gap", "preference")


def requested_tab(query: Mapping[str, str]) -> str | None:
    """질의 `tab` — 없으면 None(세 탭 모두 — 지문 도구 · 서버 시험이 한 번에 견주는 몫이고, 화면은
    늘 싣는다). 모르는 값은 422."""
    raw = query.get("tab")
    if not raw:
        return None
    if raw not in TABS:
        raise ViewError(422, "bad_tab", f"없는 탭입니다: {raw}")
    return raw


def view_blocks(opened: Opened, query: Mapping[str, str]) -> dict[str, Any]:
    """화면 값 묶음 — 머리 덩이(제목 · 「가용설비 설정」 재료 · 글 · 등급 — 사이드바 상자는 모든
    탭에 선다)와 질의 `tab` 이 고른 탭 몫(그 탭 알림 차례 · 본문 덩이)만 짓는다. `tab` 이 없으면
    세 탭 모두이고, 덩이 이름 · 값 · 차례는 탭 몫을 하나씩 부른 것을 이은 것과 같다(서버 시험이
    맞댄다)."""
    from capa_simulation.persistence.equipment_cache import load_process_cutoff

    tab = requested_tab(query)
    held: list[list[dict[str, Any]]] = []

    def common() -> list[dict[str, Any]]:
        # 세 탭이 모두 내는 머리 알림(SB-19 · SB-20 · EQ-04 · EQ-12) — 탭 몫이 부를 때 한 번만
        # 짓는다.
        if not held:
            held.append(common_notes(opened, load_process_cutoff(opened.equipment_db)))
        return held[0]

    blocks: dict[str, Any] = {f"{VIEW}/title": {"items": [TITLE]}}
    if tab in (None, "master"):
        blocks[f"{VIEW}/alerts"] = {
            "items": [*common(), stale_note(opened.session), module_ratio_note(opened.session)]
        }
    explore: dict[str, Any] = {}
    if tab in (None, "summary"):
        mode = "dark" if query.get("theme") == "dark" else "light"
        explore = explore_blocks(opened, query, mode)
        units = explore.pop(f"{SUMMARY}/alerts.units")
        blocks[f"{SUMMARY}/alerts"] = {"items": [*common(), *units]}
    if tab in (None, "preference"):
        blocks[f"{PREFERENCE}/alerts"] = {"items": common()}
    blocks[f"{VIEW}/cutoff"] = cutoff_payload(opened)
    blocks[f"{VIEW}/texts"] = screen_texts()
    blocks[f"{VIEW}/grades"] = screen_grades()
    blocks.update(explore)
    if tab in (None, "preference"):
        blocks.update(manual_blocks(opened))
    return blocks


def _meta(opened: Opened) -> dict[str, Any]:
    from capa_simulation.api.app import served_meta

    return {
        **served_meta(),
        "today": opened.today.isoformat(),
        "period": list(opened.selected),
        "revision": None if opened.source is None else opened.source.revision_id,
        "equipment": opened.session.label(),
    }


def view(query: Mapping[str, str]) -> dict[str, Any]:
    requested_tab(query)
    try:
        opened = open_view(query)
    except EquipmentUnreadable as unreadable:
        return unreadable_view(unreadable)
    return {"blocks": view_blocks(opened, query), "meta": _meta(opened)}


def unreadable_view(unreadable: EquipmentUnreadable) -> dict[str, Any]:
    """설비 DB 를 읽지 못한 회차 — 지금 화면 머리처럼 「데이터 Error」 자리(EQ-09 사건 알림 —
    「설비 현황을 준비하지 못했습니다. …」)만 서고 탭은 그리지 않으며, 사이드바 「가용설비 설정」
    상자는 잠긴 채 같은 자리에 선다(`render_equipment_settings_box(disabled=True)` — 풍선
    `LOCKED_HELP`). 200 으로 낸다 — 화면 값 창구의 오류 자리 꼴(「Static 대비 일정」 의 EQ-09 와
    같음)."""
    from capa_simulation import settings
    from capa_simulation.api.availability_gap_view import _error_note
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.components.equipment_settings_dialog import LOCKED_HELP
    from capa_simulation.page_bootstrap import bootstrap_error_message

    message = "설비 현황을 준비하지 못했습니다. " + bootstrap_error_message(
        unreadable.error, database_paths=(settings.EQUIPMENT_DUCKDB_PATH,)
    )
    note = _error_note(message, text="가용설비 현황을 준비하지 못했습니다(설비 DB)")
    return {
        "blocks": {
            f"{VIEW}/title": {"items": [TITLE]},
            f"{VIEW}/alerts": {"items": [note]},
            f"{VIEW}/error": {"code": "EQ-09", "mark": MARK_LABEL, "next": MARK_NEXT},
            f"{VIEW}/settings": {"title": SETTINGS_TITLE, "help": LOCKED_HELP, "locked": True},
        },
        "meta": unreadable_meta(unreadable),
    }


def unreadable_meta(unreadable: EquipmentUnreadable) -> dict[str, Any]:
    """설비 DB 를 읽지 못한 회차의 머리 — 조회기간만(설비 세션 없음)."""
    from capa_simulation.api.app import served_meta

    return {**served_meta(), "period": list(unreadable.selected), "equipment": None}


# --------------------------------------------------------------------------- 창구
def _reply(data: Any) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope(data)


def _refuse(error: ViewError) -> JSONResponse:
    from capa_simulation.api.app import refusal

    return refusal(error.status, error.code, error.message)


async def _body(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if len(raw) > BODY_LIMIT:
        raise ViewError(413, "too_large", "보낸 내용이 너무 큽니다.")
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise ViewError(422, "bad_json", "본문이 JSON 이 아닙니다.") from error
    if not isinstance(value, dict):
        raise ViewError(422, "bad_json", "본문이 JSON 객체가 아닙니다.")
    return value


async def view_route(request: Request) -> JSONResponse:
    """GET /views/available-equipment?tab=… — 머리 덩이(Cut-off 팝업 재료 포함)와 보는 탭 몫(그 탭
    알림 · 본문 · 조건 카드 재료). `tab` 이 없으면 세 탭 모두."""
    query = dict(request.query_params)
    try:
        return _reply(await run_in_threadpool(view, query))
    except ViewError as error:
        return _refuse(error)


async def cutoff_route(request: Request) -> JSONResponse:
    """GET /equipment/cutoff — 「가용설비 설정」 팝업 재료(열 때마다 최신 저장본)."""
    query = dict(request.query_params)
    try:
        return _reply(await run_in_threadpool(lambda: cutoff_payload(open_view(query))))
    except ViewError as error:
        return _refuse(error)


async def cutoff_csv_route(request: Request) -> Response:
    """GET /equipment/cutoff/process_cutoff.csv — 왕복 양식 CSV."""
    try:
        body = await run_in_threadpool(cutoff_csv)
    except ViewError as error:
        return _refuse(error)
    return Response(
        body,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="process_cutoff.csv"'},
    )


async def cutoff_save_route(request: Request) -> JSONResponse:
    """PUT /equipment/cutoff {rows, fingerprint} — 지문 대조 저장(감사 `data_cutoff_save`)."""
    try:
        body = await _body(request)
        return _reply(await run_in_threadpool(save_cutoff, body))
    except ViewError as error:
        return _refuse(error)


async def manual_draft_route(request: Request) -> JSONResponse:
    """POST /equipment/manual-downtime/draft — 입력 비가동 서버 편집본을 연다(칸 고침은 바닥
    창구)."""
    query = dict(request.query_params)
    try:
        return _reply(await run_in_threadpool(_open_manual_draft, query))
    except ViewError as error:
        return _refuse(error)
    except EquipmentUnreadable:
        # 설비 DB 를 읽지 못한 회차 — 화면이 오류 자리로 바뀌어 Preference 는 곧 내려간다(알림은
        # 화면 값 창구의 EQ-09 하나). 기억한 탭이 Preference 라 같이 뜬 이 요청은 200 + unreadable.
        return _reply({"unreadable": True})


async def manual_save_route(request: Request) -> JSONResponse:
    """PUT /equipment/manual-downtime {draft_id, expected_rev, saved_by, note} — 버전 대조 저장."""
    query = dict(request.query_params)
    try:
        body = await _body(request)
        return _reply(await run_in_threadpool(save_manual, body, query))
    except ViewError as error:
        return _refuse(error)


ROUTES: Final[tuple[Route, ...]] = (
    Route(VIEW_PATH, view_route, methods=["GET"]),
    Route(CUTOFF_PATH, cutoff_route, methods=["GET"]),
    Route(CUTOFF_PATH, cutoff_save_route, methods=["PUT"]),
    Route(CUTOFF_CSV_PATH, cutoff_csv_route, methods=["GET"]),
    Route(MANUAL_DRAFT_PATH, manual_draft_route, methods=["POST"]),
    Route(MANUAL_PATH, manual_save_route, methods=["PUT"]),
)
