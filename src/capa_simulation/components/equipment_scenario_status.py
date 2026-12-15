# Purpose: 사이드바 조건 패널의 「설비 시나리오」 줄(배지·잠근 꼴)과 팝업(불러오기·저장)을 그린다.

"""사이드바 「조회 조건」 패널의 설비 시나리오 줄과 팝업(설계 6-1).

- **줄은 페이지가 그린다.** `app.py` 는 패널 안에 블록 칸 하나만 세우고(`sidebar_status`), 페이지가
  `resolve_equipment_session` 뒤 그 칸에 줄을 그린다 — 배지가 그 회차 목록으로 맞고(한 회차 늦지
  않음), 부트스트랩 오류는 페이지의 오류 처리 안에서 나며, `app.py` 는 설비 DB 를 읽지 않는다. 값 칸
  단추는 위젯 상태가 없고 값은 세션 칸에만 있어 페이지가 그려도 화면 사이에 잃을 것이 없다.
- 값 칸 「운영 일정 · r12」, 배지 하나 — `미저장 변경`(주황 띠) → `일정 없이 엶` → `공식 vN` →
  `최신 rM 있음`(낡음) → `가정 배치`(그리는 한 벌의 배치가 공식과 다름 — 설비 0031) → `저장된
  리비전` 차례. 라벨은 늘 「설비 시나리오」.
- **잠근 꼴**(팝업 없음): 값 칸 「운영 일정 · r12 (고정)」 — 공정 Capa 상세 HOME 방문(까닭은 줄 아래
  한 줄). 긴 이름은 값 칸에서 줄여 리비전 번호가 늘 보인다. Space 현황은 고를 수 있는 줄이다(설비
  시나리오 2단계 S3 — 그 시나리오의 배치를 그린다).
- **계산이 멈춘 회차**(공정 Capa 상세 · 제약 시뮬레이션의 공통 진입 오류)에도 줄은 잠그지 않고
  선다(`render_stopped_equipment_scenario_row`) — 잠긴 공정 줄 · 조건 카드가 정상 회차 자리에 선다.
- **팝업은 세션 키로 연다** — `app.py` 의 호스트 프래그먼트가 셋째 갈래로 부른다(한 실행에 팝업
  하나). 「불러오기」 는 모든 설비 화면, 「저장」 은 편집본을 세우는 화면(가용설비 현황·필요 단축
  일정)에만 선다. 저장소는 팝업을 연 동안에만 읽는다.
"""

from __future__ import annotations

from collections.abc import Collection
from pathlib import Path

import streamlit as st

# 테스트가 `settings.EQUIPMENT_DUCKDB_PATH` 를 갈아끼운다 — 부를 때 모듈에서 찾는다.
import capa_simulation.settings as settings
from capa_simulation import alerts
from capa_simulation.components import fragment_scope, grade_ui, sso_identity
from capa_simulation.components.app_header import (
    STATUS_NEWER,
    STATUS_UNSAVED,
    UNMERGED_STATUS,
    equipment_header_suffix,
    equipment_return_mark,
    refresh_equipment_header,
    short_scenario_name,
)
from capa_simulation.components.condition_field import condition_field
from capa_simulation.components.data_error_mark import render_data_error
from capa_simulation.components.equipment_data_workspace import (
    BUFFER_KEY,
    has_unsaved_equipment_edits,
    pending_fab_layout,
    revision_count_line,
    save_equipment_buffer,
    schedule_revision_title,
    stale_save_refusal,
)
from capa_simulation.components.equipment_save_fields import (
    render_saved_by_field,
)
from capa_simulation.components.equipment_scenario_management import (
    LEGACY_TRACE_GOTO,
    LOAD_DISCARD_HELP,
    report_session_notices,
)
from capa_simulation.components.flash import queue_flash, render_flash
from capa_simulation.components.literal_markdown import (
    literal_markdown,
    markdown_safe_tildes,
    quoted,
)
from capa_simulation.components.saved_note import note_placeholder
from capa_simulation.components.scenario_management_tabs import EQUIPMENT_SCENARIO_TAB_NAME
from capa_simulation.components.space_floor_list import (
    discard_floor_state_draft,
    floor_state_draft_pending,
)
from capa_simulation.components.state_alerts import equipment_scope, tab_name
from capa_simulation.components.widget_generation import bump, widget_key
from capa_simulation.equipment_scenario_activation import (
    EquipmentSession,
    current_selection,
    remembered_equipment_label,
    resolve_equipment_session,
    select_equipment_scenario,
)
from capa_simulation.navigation import (
    AVAILABLE_EQUIPMENT_STATUS,
    EQUIPMENT_MASTER_TAB,
    REQUIRED_SHORTENING,
)
from capa_simulation.page_bootstrap import (
    BOOTSTRAP_ERRORS,
    PAGE_DIALOG_SUFFIX,
    bootstrap_error_message,
    forget_page_dialogs,
    prune_choice,
)
from capa_simulation.page_tabs_state import tab_label
from capa_simulation.persistence._sql_helpers import pinned_connections
from capa_simulation.persistence.equipment_cache import (
    get_equipment_repository,
    load_equipment_schedule_revision_counts,
    load_recent_equipment_schedule_revisions,
)
from capa_simulation.persistence.equipment_repository import (
    EquipmentScheduleRevisionSummary,
    legacy_trace_message,
)
from capa_simulation.services.korean_particle import with_object_particle, with_topic_particle
from capa_simulation.services.shortening_baseline import ShorteningEquipmentBasis
from capa_simulation.sidebar_status import (
    CONDITION_DIALOG_FRAGMENT_KEY,
    equipment_scenario_slot,
    keeps_app_run_open,
    rerun_fragment_if_alone,
)

EQUIPMENT_SCENARIO_FIELD_KEY = "sidebar_equipment_scenario_field"
EQUIPMENT_SCENARIO_FIELD_LABEL = "설비 시나리오"
EQUIPMENT_SCENARIO_FIELD_ICON = ":material/account_tree:"
EQUIPMENT_SCENARIO_DIALOG_TITLE = "설비 시나리오"
# 팝업 열림 칸. `PAGE_DIALOG_SUFFIX` 로 끝나 페이지를 떠나면 비워진다.
EQUIPMENT_SCENARIO_DIALOG_KEY = f"sidebar_equipment_scenario{PAGE_DIALOG_SUFFIX}"
EQUIPMENT_SCENARIO_DIALOG_MODE_KEY = "sidebar_equipment_scenario_dialog_mode"
LOAD_MODE = "불러오기"
SAVE_MODE = "저장"
# 팝업 안 시나리오·리비전 초안. 열 때마다 세션 값으로 다시 적는다.
DIALOG_SCENARIO_KEY = "sidebar_equipment_scenario_id"
DIALOG_REVISION_KEY = "sidebar_equipment_schedule_revision_id"
DISCARD_KEY = "sidebar_equipment_discard_unsaved"
# 리비전 라디오(최근 50개) 밖의 더 옛 리비전을 고르는 자리 — 그 구획의 리비전 표·상자는 전부 싣는다.
OLDER_REVISIONS_PLACE = "시나리오 관리 › 설비 시나리오"
# Space 층 사용 편집 초안이 있는데 가정 설비 시나리오를 고른 회차의 한 줄(그 초안은 버려진다 — Q3).
FLOOR_DRAFT_DISCARD_NOTE = (
    "저장하지 않은 Space 층 사용 편집이 있습니다 — 층 사용은 공식 설비 시나리오에서만 고쳐, 가정 "
    "설비 시나리오를 불러오면 버려집니다."
)
LOAD_BUTTON_KEY = "sidebar_equipment_load_revision"
NO_REVISIONS_LINE = "이 설비 시나리오에 저장된 리비전이 없습니다."
SAVE_BUTTON_KEY = "sidebar_equipment_save"
# 팝업 「저장」 구획의 낡은 세션 「최신 rN 불러오기(변경 버림)」.
LOAD_LATEST_BUTTON_KEY = "sidebar_equipment_load_latest"
SAVE_NOTE_KEY = "sidebar_equipment_save_note"
# 메모 칸 key 세대 — 저장에 성공한 회차에만 올라 다음에 빈 칸으로 선다(닫힌 팝업의 칸은 세션에 빈
# 값을 적어도 브라우저가 옛 값을 되보낸다 — `scenario_status.save_field_key` 와 같은 까닭).
SAVE_NOTE_GENERATION_KEY = "sidebar_equipment_save_note_generation"
SAVE_FIELDS_PREFIX = "sidebar_equipment_save"
# 팝업 「설비 데이터 저장」 단추 풍선 — 무엇이 어디로 저장되나 한 줄(저장이 늘 하는 일 · 작은
# 편집표의 적용 전 편집은 Guide, 일어난 일은 결과 알림 — 그림 검수표 equip-13). 저장 대상 이름은
# 머리 「올라와 있음」 줄이 말한다.
SAVE_BUTTON_HELP = (
    "올라와 있는 설비 시나리오에 저장합니다 — 공통 칸은 공통 대장, 일정·시나리오 메모·비가동은 이 "
    "설비 시나리오로, 바뀐 쪽만 새 리비전이 됩니다."
)
# 바뀐 것이 없어 잠긴 동안 그 풍선 앞에 붙는 까닭(설계 규칙 UI-INP-07).
SAVE_LOCKED_HELP = "저장할 변경이 없습니다."
# 불러오기·저장 알림 — 다음 회차에 한 번, 줄 바로 아래.
FLASH_KEY = "sidebar_equipment_scenario_flash"
# 「저장」 구획을 세우는 화면(편집본을 세우는 화면)의 파일 이름.
SAVE_PAGES = frozenset(
    {Path(AVAILABLE_EQUIPMENT_STATUS.path).name, Path(REQUIRED_SHORTENING.path).name}
)
_NOTE_PREVIEW_LIMIT = 40


# 잠근 꼴(공정 Capa 상세 HOME 방문)의 값 칸 꼬리.
FIXED_LOCK_REASON = "(고정)"
# 이름 줄 배지 「가정 배치」 — 그리는 한 벌의 배치가 공식과 다르다(가정 설비 시나리오의 배치 차이).
LAYOUT_BADGE = "가정 배치"
# HOME 칸으로 들어온 공정 Capa 상세의 잠근 까닭. 값 칸에는 「(고정)」 만 붙이고 줄 아래에 표지 한
# 마디(`LOCK_REASON_MARK`)를 두고 이 글은 그 표지의 풍선이다 — 값 칸 끝에 붙이면 1280px 창에서도
# 「(HOME 칸에서 들어…」 로 잘리고, 꺼진 단추라 풍선도 없어 ◀▶ 뒤(출처 띠가 걷힌 뒤) 기준을 알리는
# 자리가 사라진다(2026-10-24 E2E). 설명 · 하는 법 문장은 자리에 늘 두지 않는다(설계 규칙 UI-TXT-01 ·
# 02). 푸는 법도 적는다 — 고정은 그 화면 탭이 열린 동안 이어지고(탭 이어 보기) 사이드바로 다시
# 들어와도 그대로라, 탭을 닫았다 다시 여는 것이 세션 설비 시나리오로 돌아가는 길이다
# (`process_detail_state`).
LOCK_REASON_MARK = "HOME 칸 방문 · 공식 고정"
HOME_VISIT_LOCK_REASON = (
    "HOME 칸에서 들어온 방문이라 공식 설비 시나리오로 고정했습니다 — ◀▶ 로 옮겨도 그대로입니다. "
    "사이드바에서 고른 설비 시나리오로 보려면 위 탭 줄에서 이 화면 탭을 닫고 다시 여세요."
)
# 가정 설비 시나리오에서 「가용설비 설정」 팝업의 공용 Cut-off 를 잠근 까닭(E3).
PREFERENCE_LOCK_MESSAGE = (
    "Cut-off 는 모든 설비 시나리오 공용입니다 — 공식 설비 시나리오에서 고칩니다. 지금은 가정 설비 "
    "시나리오를 보는 중이라 표를 잠갔습니다."
)
# 가용설비 현황 「Preference」 입력 비가동 대수도 모든 설비 시나리오 공용이다(Cut-off 와 같은 E3).
MANUAL_DOWNTIME_LOCK_MESSAGE = (
    "입력 비가동대수는 모든 설비 시나리오 공용입니다 — 공식 설비 시나리오에서 고칩니다. "
    "지금은 가정 설비 시나리오를 보는 중이라 표를 잠갔습니다."
)


def unscheduled_notice(count: int, *, official: bool = False) -> str | None:
    """이 설비 시나리오에 일정 행이 없는 호기 n대 한 줄(F4). 0대면 None.

    `official` 이면 공식 설비 시나리오(공식 발행 쌍)를 그리는 회차의 문구다(「공식 일정 없음 n대」 —
    Space 가 공식 세션일 때).
    """
    if count <= 0:
        return None
    if official:
        return (
            f"공식 일정 없음 {count:,}대 — 공식 설비 시나리오에 일정이 없는 호기(가정 설비 "
            "시나리오에만 든 호기)는 도면에 그리지 않고 계산에 들지 않습니다. 넣으려면 그 호기의 "
            "일정 칸에 값을 적어 저장하세요."
        )
    return (
        f"이 설비 시나리오에 일정이 없는 호기 {count:,}대 — 이 시나리오 계산에 들지 않습니다. "
        "넣으려면 그 호기의 일정 칸이나 시나리오 메모에 값을 적어 저장하세요."
    )


def report_unscheduled_units(session: EquipmentSession, units: Collection[str]) -> None:
    """이 설비 시나리오에 일정이 없는 호기의 상태 알림(`EQ-04` — 자리에는 그리지 않는다). 가용설비
    현황과 Space 현황이 이 함수 하나로 낸다 — 같은 코드 · 범위(세션의 리비전 쌍) · 내용(설비명
    목록) · 글이고 「그 화면으로」 는 늘 고칠 자리인 가용설비 현황 › 설비 마스터 탭이라, 어느
    화면이 먼저 내도 Alarm 줄이 같고 화면을 옮겨도 다시 뜨지 않는다(재검 b-3 · c-3 — Space 가 먼저
    내면 줄이 Space 로 굳었다). 없어도 부른다(해소). 공식 발행 쌍이면 「공식 일정 없음 n대」 다."""
    names = sorted(units)
    count = len(names)
    official = session.is_official_pair
    head = (
        f"공식 일정 없음 {count:,}대"
        if official
        else f"이 설비 시나리오에 일정이 없는 호기 {count:,}대"
    )
    scope = equipment_scope(session)
    alerts.state(
        "EQ-04",
        scope=scope.scope,
        content=names or None,
        active=bool(names),
        text=f"{head} — 도면 · 계산에서 빠짐 · 설비 마스터 일정 칸에 적어 저장",
        full=unscheduled_notice(count, official=official),
        scope_label=scope.label,
        tab=tab_name(EQUIPMENT_MASTER_TAB),
        goto=(tab_label(AVAILABLE_EQUIPMENT_STATUS), AVAILABLE_EQUIPMENT_STATUS.href),
    )


def render_legacy_trace_warning(session: EquipmentSession) -> None:
    """옛 배포로 저장한 설비 리비전의 상태 알림(`SB-19` — 저장 거부 문구와 같은 글). 「이대로 이어
    쓰기」 는 다른 화면(시나리오 관리 「설비 시나리오」 탭)에 있어 알림의 「그 화면으로」 가 그 탭을
    연다 — 자리에는 경고 상자도 링크 단추도 그리지 않는다(2026-11-03 결정 보드 D2 (나) · 설계 규칙
    UI-NTF-02 — 흔적 수가 바뀔 때만 알림창, Alarm 에 남음). 설비 DB 를 여는 회차마다 부른다."""
    count = session.legacy_trace_count
    alerts.state(
        "SB-19",
        scope=None,
        content=count,
        active=bool(count),
        text=f"옛 배포 설비 리비전 {count}개 — 설비 저장이 막힘. 시나리오 관리 › 설비 시나리오",
        full=legacy_trace_message(count) if count else None,
        tab=EQUIPMENT_SCENARIO_TAB_NAME,
        goto=LEGACY_TRACE_GOTO,
    )


def equipment_basis_label(session: EquipmentSession) -> str | None:
    """화면이 보는 설비 시나리오 한 마디 — 「셋업 실무 r4」(공식 발행 쌍이면 「공식 v3」)."""
    if session.scenario_name is None:
        return None
    if session.is_official_pair and session.release_no is not None:
        return f"공식 v{session.release_no}"
    if session.revision_no is None:
        return session.scenario_name
    return f"{session.scenario_name} r{session.revision_no}"


def baseline_equipment_refusal(session: EquipmentSession | None) -> str | None:
    """진척 비교 기준선을 저장하지 않을 설비 쪽 까닭 — 세션이 **공식 발행 쌍**이 아니면(E5).

    까닭은 둘로 가른다 — 가정 설비 시나리오, 또는 공식 시나리오의 발행하지 않은 리비전. 시나리오가
    없거나(빈 설비 DB) 공식 발행 쌍이면 None. 글은 마크다운 자리(`st.info`·토스트)에 그대로 싣도록
    시나리오 이름을 `quoted` 로 막아 둔다.
    """
    if session is not None and session.unmerged:
        return (
            "옛 배포로 저장한 공통 대장이 설비 시나리오 일정과 합쳐지지 않아 일정 없이 연 상태라 "
            "기준선을 저장하지 않습니다 — 런북 4-2 대로 백업을 복원한 뒤 저장하세요."
        )
    if session is None or session.scenario is None or session.is_official_pair:
        return None
    official = f"공식 v{session.release_no}" if session.release_no is not None else "공식"
    # 거절 글은 알림 상자·토스트(마크다운)로 그린다 — 시나리오 이름은 사람이 적은 글이라 막는다.
    name = quoted(session.scenario_name)
    if session.is_assumption:
        return (
            f"가정 설비 시나리오({name} r{session.revision_no})를 보는 중이라 "
            f"기준선을 저장하지 않습니다 — 진척 비교 기준선은 공식 설비 시나리오({official})에서만 "
            "저장합니다. 사이드바 설비 시나리오에서 공식을 불러온 뒤 저장하세요."
        )
    return (
        f"발행하지 않은 리비전({name} r{session.revision_no} — 공식은 "
        f"{official})을 보는 중이라 기준선을 저장하지 않습니다 — 공식으로 발행하거나 공식 "
        "리비전을 불러온 뒤 저장하세요."
    )


def shortening_equipment_basis(session: EquipmentSession) -> ShorteningEquipmentBasis:
    """필요 단축 일정이 기준선 머리(0027 출처 칸)·진척 비교 머리·카드 링크 `eq` 에 실을 설비 쪽."""
    schedule = session.snapshot.schedule if session.snapshot is not None else None
    label = equipment_basis_label(session)
    note = None
    if session.scenario is not None and not session.is_official_pair:
        # 진척 비교 머리 캡션(마크다운)에만 간다 — `label` 은 카드 링크 주소 인자에도 가므로
        # 날로 두고 이 글에서만 막는다.
        note = (
            f"지금 = {literal_markdown(label)} · 기준선 = 공식(진척 비교 기준선은 공식 설비 "
            "시나리오에서 저장)"
        )
    return ShorteningEquipmentBasis(
        schedule_revision_id=schedule.schedule_revision_id if schedule is not None else None,
        schedule_revision_no=schedule.revision_no if schedule is not None else None,
        scenario_name=session.scenario_name,
        release_no=session.release_no if session.is_official_pair else None,
        label=label,
        compare_note=note,
    )


def equipment_value_label(session: EquipmentSession) -> str:
    """값 칸 글 — 「운영 일정 · r12」(리비전이 없으면 시나리오 이름만)."""
    if session.scenario_name is None:
        return "설비 시나리오 없음"
    name = literal_markdown(session.scenario_name)
    return f"{name} · r{session.revision_no}" if session.revision_no is not None else name


def equipment_field_label(session: EquipmentSession) -> str:
    """사이드바 값 칸 글 — 「운영 일정 · r12」. 이름이 길면 줄여 「 · rN」 이 잘리지 않게 한다."""
    if session.scenario_name is None:
        return "설비 시나리오 없음"
    name = literal_markdown(short_scenario_name(session.scenario_name))
    return f"{name} · r{session.revision_no}" if session.revision_no is not None else name


def equipment_status_badge(session: EquipmentSession, *, unsaved: bool) -> str:
    """이름 줄 배지 하나 — 미저장 → 일정 없이 엶 → 공식 vN → 낡음 → 가정 배치 → 저장된 리비전
    차례(공식 쌍은 배치 차이가 없어 「공식 vN」 과 겹치지 않고, 낡음이 더 급하다 — 설계 8-2).
    「가정 배치」 재료는 세션 라벨의 판정(`EquipmentSession.layout_differs`)이라 그리는 동안
    저장소를 부르지 않는다.

    미저장이면서 낡았으면 둘을 한 배지에 잇는다(「미저장 변경 · 최신 r5 있음」) — 미저장이 먼저라
    낡음이 가려지면 그 편집을 저장하려 할 때에야 남이 먼저 저장해 거절된다는 것을 안다(공식 발행
    쌍이어도 낡으면 저장은 같은 까닭으로 거절된다). 낡음은 일정이나 입력 비가동이 다른 더 새
    리비전이 있다는 뜻이다(`EquipmentSession.newer`)."""
    if unsaved:
        return f":orange-badge[{unsaved_status(session)}]"
    if session.scenario is None:
        return ""
    if session.unmerged:
        return f":red-badge[{UNMERGED_STATUS}]"
    if session.is_official_pair and session.release_no is not None:
        return f":green-badge[공식 v{session.release_no}]"
    if session.newer and session.latest_revision_no is not None:
        return f":orange-badge[{STATUS_NEWER.format(revision_no=session.latest_revision_no)}]"
    if session.layout_differs:
        return f":violet-badge[{LAYOUT_BADGE}]"
    return ":gray-badge[저장된 리비전]"


def unsaved_status(session: EquipmentSession) -> str:
    """미저장 배지 글 — 낡은 세션이면 「미저장 변경 · 최신 rM 있음」, 아니면 「미저장 변경」.
    머리 띠 꼬리(`equipment_header_suffix`)도 라벨 dict 로 같은 글을 낸다."""
    if session.newer and session.latest_revision_no is not None:
        return f"{STATUS_UNSAVED} · {STATUS_NEWER.format(revision_no=session.latest_revision_no)}"
    return STATUS_UNSAVED


def render_equipment_scenario_row(
    session: EquipmentSession, *, locked_reason: str | None = None
) -> None:
    """패널의 설비 시나리오 줄을 칸에 그린다(칸이 없는 회차는 그리지 않는다). **세션만 읽는다.**

    `locked_reason` 을 주면 팝업 없는 잠근 꼴이다 — 값 칸이 꺼지고 값 칸 끝에 「(고정)」 이 붙는다.
    까닭이 「(고정)」 그 자체가 아니면(공정 Capa 상세 HOME 방문 — `HOME_VISIT_LOCK_REASON`) 줄
    아래에 표지 한 마디(`LOCK_REASON_MARK`)가 서고 그 글은 표지의 풍선이다(값 칸은 한 줄
    말줄임이고 꺼진 단추라 풍선이 없다). 머리 띠 꼬리는 잠근 꼴에서도 세션 라벨
    그대로다(「(고정)」 을 붙이지 않는다).
    """
    slot = equipment_scenario_slot()
    if slot is None:
        return
    unsaved = has_unsaved_equipment_edits() and locked_reason is None
    # 머리 띠 아래 줄 끝의 설비 시나리오 꼬리 — 이 회차 목록으로 정해 같은 회차에 맞춘다.
    # 「새로 읽으면 공식으로 돌아감」 표지는 그리는 쪽(잠근 꼴은 공식)이 아니라 세션 라벨로 정한다.
    refresh_equipment_header(
        equipment_header_suffix(session.label(), unsaved=unsaved),
        equipment_return=equipment_return_mark(remembered_equipment_label()),
    )
    value = equipment_field_label(session)
    if locked_reason is not None:
        value = f"{value} {FIXED_LOCK_REASON}"
    with slot.container():
        condition_field(
            EQUIPMENT_SCENARIO_FIELD_LABEL,
            value,
            slug="equipment_scenario",
            key=EQUIPMENT_SCENARIO_FIELD_KEY,
            icon=EQUIPMENT_SCENARIO_FIELD_ICON,
            status=equipment_status_badge(session, unsaved=unsaved),
            pending=unsaved,
            disabled=locked_reason is not None or session.scenario is None,
            on_click=open_equipment_scenario_dialog,
        )
        with st.container():
            if locked_reason is not None and locked_reason != FIXED_LOCK_REASON:
                st.caption(f":material/lock: {LOCK_REASON_MARK}", help=locked_reason)
            # 불러오기 · 저장 결과(`FLASH_KEY`)는 알림창으로만 뜬다(`render_flash`). 세션 이동(다른
            # 리비전으로 옮겨 엶 — `SB-14`)과 일정 없이 연 세션(`SB-20`)도 자리에는 그리지 않고 알림
            # 칸으로 낸다(2026-11-03 결정 보드 D2 · D3 — `report_session_notices`).
            render_flash(FLASH_KEY)
            report_session_notices(session)


def render_stopped_equipment_scenario_row() -> None:
    """계산(공통 진입)이 멈춘 회차의 설비 시나리오 줄 — 정상 회차처럼 세션 설비 시나리오를 잠그지
    않고 세운다. 다른 설비 시나리오로 옮기는 길이고, 아래 잠긴 공정 줄 · 조건 카드가 한 줄 올라오지
    않는다(공정 Capa 상세 — 2026-11-10 답 Q2-29, 제약 시뮬레이션 — 2026-11-11 보드 C1). 화면은 잠긴
    공정 줄(`process_field.render_stopped_process_field`)과 함께 멈춘 갈래에서 부른다. 설비 DB 를 못
    읽으면 줄 없이 둔다 — 그 까닭은 계산이 서는 회차의 설비 일정 확인이 말한다."""
    try:
        session = resolve_equipment_session(str(settings.EQUIPMENT_DUCKDB_PATH.resolve()))
    except BOOTSTRAP_ERRORS:
        return
    render_equipment_scenario_row(session)


def open_equipment_scenario_dialog() -> None:
    """값 칸 콜백 — 다른 팝업 칸을 비우고 초안을 세션 값으로 적고 팝업을 연다. 미저장 편집이 있으면
    저장 구획으로 연다(그 편집을 남기려는 사람이 먼저 할 일이 저장이다). 마지막 줄에서 팝업 호스트만
    다시 돌린다."""
    forget_page_dialogs()
    selection = current_selection()
    if selection is None:
        st.session_state.pop(DIALOG_SCENARIO_KEY, None)
    else:
        st.session_state[DIALOG_SCENARIO_KEY] = selection[0]
    # 리비전은 고른 시나리오의 **최신**이 기본이다 — 낡은 세션이 팝업을 열면 곧바로 최신을 불러온다.
    st.session_state.pop(DIALOG_REVISION_KEY, None)
    st.session_state[EQUIPMENT_SCENARIO_DIALOG_MODE_KEY] = (
        SAVE_MODE if has_unsaved_equipment_edits() else LOAD_MODE
    )
    st.session_state[EQUIPMENT_SCENARIO_DIALOG_KEY] = True
    rerun_fragment_if_alone(CONDITION_DIALOG_FRAGMENT_KEY, EQUIPMENT_SCENARIO_FIELD_KEY)


def close_equipment_scenario_dialog() -> None:
    st.session_state.pop(EQUIPMENT_SCENARIO_DIALOG_KEY, None)


def equipment_scenario_dialog_is_open() -> bool:
    return EQUIPMENT_SCENARIO_DIALOG_KEY in st.session_state


@st.dialog(
    EQUIPMENT_SCENARIO_DIALOG_TITLE,
    width="medium",
    icon=EQUIPMENT_SCENARIO_FIELD_ICON,
    on_dismiss=close_equipment_scenario_dialog,
)
@grade_ui.in_fragment
def show_equipment_scenario_dialog(page_file: str | None) -> None:
    """팝업 껍데기. 열림 키가 있는 동안 `app.py` 의 호스트 프래그먼트가 매 회차 부른다."""
    render_equipment_scenario_dialog_body(page_file=page_file)


@keeps_app_run_open
def render_equipment_scenario_dialog_body(
    database_path: Path | None = None, *, page_file: str | None
) -> None:
    """팝업 본문. `database_path` 를 주지 않으면 **부를 때의** `settings.EQUIPMENT_DUCKDB_PATH`.

    팝업 안 조작은 `app.py` 의 실행 핀 밖에서 도는 프래그먼트라 핀을 여기서 다시 잡는다.
    """
    resolved = (
        settings.EQUIPMENT_DUCKDB_PATH if database_path is None else database_path
    ).resolve()
    with pinned_connections(resolved):
        try:
            session = resolve_equipment_session(str(resolved))
        except BOOTSTRAP_ERRORS as exc:
            render_data_error(
                "설비 시나리오를 읽지 못했습니다: "
                + bootstrap_error_message(exc, database_paths=(resolved,)),
                code="SB-21",
                text="설비 시나리오를 읽지 못했습니다",
            )
            return
        # 저장 구획은 비가동 일정이라도 저장하는 등급(실무자부터)에만 선다 — 열람은 불러오기만
        # (설계 규칙 UI-INP-07 예외, 2026-11-18 접속 등급). 실무자의 비가동 밖 변경은 저장소가
        # 쓰기 잠금 안에서 내용으로 막는다.
        _render_dialog_body(
            str(resolved),
            session,
            can_save=page_file in SAVE_PAGES and sso_identity.viewer_can("equipment.downtime"),
        )


def _render_dialog_body(database_path: str, session: EquipmentSession, *, can_save: bool) -> None:
    unsaved = has_unsaved_equipment_edits()
    badge = equipment_status_badge(session, unsaved=unsaved)
    if session.scenario is None:
        st.caption("설비 시나리오가 없습니다.")
        return
    st.caption(f"올라와 있음 · {equipment_value_label(session)}" + (f" {badge}" if badge else ""))
    modes = [LOAD_MODE, SAVE_MODE] if can_save else [LOAD_MODE]
    if st.session_state.get(EQUIPMENT_SCENARIO_DIALOG_MODE_KEY) not in modes:
        st.session_state[EQUIPMENT_SCENARIO_DIALOG_MODE_KEY] = LOAD_MODE
    mode = (
        st.segmented_control(
            "구획",
            options=modes,
            required=True,
            key=EQUIPMENT_SCENARIO_DIALOG_MODE_KEY,
            label_visibility="collapsed",
        )
        if len(modes) > 1
        else LOAD_MODE
    )
    if mode == SAVE_MODE:
        _render_save(database_path, session)
        return
    _render_load(database_path, session, unsaved=unsaved)


def load_locked_help(*, discard: bool, has_revisions: bool) -> str | None:
    """잠긴 「불러오기」 의 까닭(잠기지 않았으면 None). 리비전이 없으면 버리기 체크로도 풀리지 않아
    그 까닭이 먼저다."""
    if not has_revisions:
        return NO_REVISIONS_LINE
    return None if discard else LOAD_DISCARD_HELP


def _render_load(database_path: str, session: EquipmentSession, *, unsaved: bool) -> None:
    """불러오기 구획 — 시나리오 → 리비전 라디오(최신 기본, 공식 발행에 「공식 vN」, 최근
    `SCHEDULE_REVISION_LIST_LIMIT` 개까지 — 한도에 걸리면 라디오 아래 「최근 50개 · 전체 82개 — 더
    옛 32개는 시나리오 관리 › 설비 시나리오에서 고릅니다.」) → 버리기 확인. 라디오만 최근 50이다
    (2026-11-01 사용자 결정 A4 — 한 줄씩 길어서). 시나리오 관리 설비 시나리오 탭의 표·상자는 전부
    싣는다."""
    scenario_by_id = {item.equipment_scenario_id: item for item in session.catalog.scenarios}
    selected_scenario = prune_choice(
        DIALOG_SCENARIO_KEY,
        list(scenario_by_id),
        default=session.scenario_id or next(iter(scenario_by_id)),
    )
    try:
        revisions = load_recent_equipment_schedule_revisions(database_path, selected_scenario)
        origins = load_equipment_schedule_revision_counts(database_path, selected_scenario)
    except BOOTSTRAP_ERRORS as exc:
        render_data_error(
            f"리비전 목록을 읽지 못했습니다: {bootstrap_error_message(exc)}",
            code="SB-21",
            text="설비 리비전 목록을 읽지 못했습니다",
        )
        return
    revision_by_id = {item.schedule_revision_id: item for item in revisions}
    if revision_by_id:
        preferred = scenario_by_id[selected_scenario].latest_schedule_revision_id
        prune_choice(
            DIALOG_REVISION_KEY,
            list(revision_by_id),
            default=preferred
            if preferred is not None and preferred in revision_by_id
            else next(iter(revision_by_id)),
        )
    # Space 층 사용 편집 초안은 공식 설비 시나리오에서만 산다(Q3) — 가정 시나리오를 불러오면 그
    # 초안을 버린다(불러온 회차에 팝업이 토글·초안을 걷고, Space 는 편집을 잠근다). 그때도 「변경을
    # 버리고 불러오기」 를 묻는다(설계 9장).
    floor_draft = floor_state_draft_pending() and selected_scenario != session.official_scenario_id
    discard = True
    if unsaved or floor_draft:
        discard = st.checkbox("변경을 버리고 불러오기", key=DISCARD_KEY)
    if floor_draft:
        st.caption(FLOOR_DRAFT_DISCARD_NOTE)
    load_clicked = st.button(
        "불러오기",
        icon=":material/download:",
        type="primary",
        disabled=not discard or not revision_by_id,
        key=LOAD_BUTTON_KEY,
        help=load_locked_help(discard=discard, has_revisions=bool(revision_by_id)),
    )
    st.selectbox(
        "설비 시나리오",
        options=list(scenario_by_id),
        format_func=lambda value: scenario_by_id[value].scenario_name,
        key=DIALOG_SCENARIO_KEY,
    )
    if not revision_by_id:
        st.caption(NO_REVISIONS_LINE)
    else:
        options = list(revision_by_id)
        release = session.catalog.latest_release
        st.radio(
            "리비전",
            options=options,
            format_func=lambda value: literal_markdown(
                schedule_revision_title(revision_by_id[value])
            ),
            captions=[
                _revision_caption(
                    revision_by_id[value],
                    official_id=release.schedule_revision_id if release else None,
                    official_no=release.release_no if release else None,
                    active_id=session.schedule_revision_id,
                )
                for value in options
            ],
            key=DIALOG_REVISION_KEY,
        )
        # 라디오는 최근 `SCHEDULE_REVISION_LIST_LIMIT` 개까지다 — 한도에 걸렸을 때만 전체
        # 수와 더 옛 리비전을 고르는 자리를 적는다(팝업 맨 끝이라 생겨도 다른 칸이 밀리지 않는다).
        if len(options) < sum(origins.values()):
            st.caption(
                revision_count_line(
                    len(options),
                    origins,
                    unit="개",
                    elsewhere=OLDER_REVISIONS_PLACE,
                    by_origin=False,
                )
            )
    if load_clicked:
        failure = select_equipment_scenario(
            database_path,
            str(st.session_state[DIALOG_SCENARIO_KEY]),
            str(st.session_state[DIALOG_REVISION_KEY]),
            discard=discard,
        )
        if failure is not None:
            st.error(markdown_safe_tildes(failure))
            return
        if selected_scenario != session.official_scenario_id:
            # 묻고 버린 층 사용 초안은 여기서 버린다 — Space 가 잠그며 버리기를 기다리면 다음
            # 회차 `app.py` 의 탭 점·떠나기 확인이 버린 초안을 한 회차 더 센다(E2E).
            discard_floor_state_draft()
        chosen = revision_by_id[str(st.session_state[DIALOG_REVISION_KEY])]
        name = scenario_by_id[str(st.session_state[DIALOG_SCENARIO_KEY])].scenario_name
        queue_flash(FLASH_KEY, loaded_revision_message(name, chosen.revision_no))
        close_equipment_scenario_dialog()
        st.rerun()


def _revision_caption(
    revision: EquipmentScheduleRevisionSummary,
    *,
    official_id: str | None,
    official_no: int | None,
    active_id: str | None,
) -> str:
    """리비전 선택지 아래 한 줄 — 저장 시각 · 저장자 · 공식 · 올라와 있음 · 메모."""
    parts = [f"{revision.created_at:%y.%m.%d %H:%M}"]
    if revision.saved_by:
        parts.append(literal_markdown(revision.saved_by))
    if official_no is not None and revision.schedule_revision_id == official_id:
        parts.append(f"공식 v{official_no}")
    if revision.schedule_revision_id == active_id:
        parts.append("올라와 있음")
    note = (revision.note or "").strip().replace("\n", " ")
    if note:
        shown = note if len(note) <= _NOTE_PREVIEW_LIMIT else note[:_NOTE_PREVIEW_LIMIT] + "…"
        parts.append(literal_markdown(shown))
    return " · ".join(parts)


def stale_save_warning(revision_no: int | None, latest_revision_no: int | None) -> str:
    """팝업 「저장」 구획의 낡은 리비전 경고 — 번호 뒤 조사는 끝소리로 고른다."""
    return (
        f"지금 보는 {with_topic_particle(f'r{revision_no}')} 최신(r{latest_revision_no})이 "
        "아니라 일정이 바뀐 저장은 거부됩니다 — 공통 칸만 저장됩니다."
    )


def loaded_revision_message(scenario_name: str, revision_no: int) -> str:
    """팝업 「불러오기」 뒤 알림 — 번호 뒤 조사는 끝소리로 고른다."""
    revision = with_object_particle(f"r{revision_no}")
    return f"설비 시나리오 「{literal_markdown(scenario_name)}」 {revision} 불러왔습니다."


# 낡은 세션 저장 거절 곁의 「최신 rN 불러오기(변경 버림)」 실패 글 — 다음 회차 그 단추 아래에
# 한 번(`flash` 한 칸).
LOAD_LATEST_ERROR_KEY = "equipment_load_latest_error_v1"


def load_latest_label(latest_no: int) -> str:
    return f"최신 r{latest_no} 불러오기(변경 버림)"


def render_load_latest_button(
    database_path: str, session: EquipmentSession, *, key: str, in_dialog: bool = False
) -> None:
    """낡은 세션의 저장 거절 곁 「최신 rN 불러오기(변경 버림)」 — 세션을 그 설비 시나리오의 최신
    일정 리비전으로 옮기고 저장 안 한 설비 편집은 모두 버린다(팝업 「불러오기」 와 같은
    `select_equipment_scenario`, 저장 안 한 FAB 전체 배치는 남는다). 다시 불러오면 무엇을 잃는지는
    곁의 거절 글(버려질 칸)이 말하고, 단추 풍선이 공통 칸 편집도 함께 버린다고 적는다. 낡은 세션이
    아니면 그리지 않는다(남은 실패 글도 걷는다 — 낡지 않은 세션에는 뜻이 없다).

    `in_dialog` 면 사이드바 설비 시나리오 팝업 안이다. 팝업은 조건 팝업 호스트 프래그먼트 안이라
    콜백으로 옮기면 그 프래그먼트만 다시 돌아 페이지·사이드바 줄이 낡은 세션 그대로 남는다 —
    팝업 「불러오기」 처럼 본문에서 옮기고 앱 전체를 다시 돌린다(`st.rerun()`)."""
    scenario = session.scenario
    latest_no = session.latest_revision_no
    if (
        not session.stale
        or scenario is None
        or latest_no is None
        or scenario.latest_schedule_revision_id is None
    ):
        st.session_state.pop(LOAD_LATEST_ERROR_KEY, None)
        return
    target = (
        database_path,
        scenario.equipment_scenario_id,
        scenario.latest_schedule_revision_id,
        scenario.scenario_name,
        latest_no,
    )
    clicked = st.button(
        load_latest_label(latest_no),
        key=key,
        icon=":material/download:",
        help=(
            "저장하지 않은 설비 편집(공통 칸 편집 포함)을 모두 버리고 이 설비 시나리오의 최신 "
            f"r{latest_no} 위에서 다시 엽니다 — 공통 칸 편집을 살리려면 버려질 칸을 되돌려 먼저 "
            "저장합니다."
        ),
        on_click=None if in_dialog else _load_latest,
        args=None if in_dialog else target,
    )
    if in_dialog and clicked and _move_to_latest(*target):
        st.rerun()
    render_flash(LOAD_LATEST_ERROR_KEY)


def _load_latest(
    database_path: str, scenario_id: str, revision_id: str, scenario_name: str, latest_no: int
) -> None:
    """「최신 rN 불러오기(변경 버림)」 콜백(팝업 밖 — 설비 마스터 탭·Space). 옮겼으면 그 상호작용은
    앱 전체 회차다 — 세션 · 편집본은 페이지 회차가 세운다(편집기 구역 회차의 누름이면 콜백 끝에서
    올린다, AGENTS 9장 「구역 회차 규칙」 R1)."""
    if _move_to_latest(database_path, scenario_id, revision_id, scenario_name, latest_no):
        fragment_scope.escalate()


def _move_to_latest(
    database_path: str, scenario_id: str, revision_id: str, scenario_name: str, latest_no: int
) -> bool:
    """세션을 최신으로 옮긴다 — 옮기면 사이드바 줄 알림, 못 옮기면 단추 아래 한 줄. 옮겼는가를
    돌려준다(팝업 안에서는 옮긴 뒤 앱 전체를 다시 돌린다)."""
    failure = select_equipment_scenario(database_path, scenario_id, revision_id, discard=True)
    if failure is not None:
        queue_flash(LOAD_LATEST_ERROR_KEY, markdown_safe_tildes(failure), kind="error")
        return False
    close_equipment_scenario_dialog()
    queue_flash(FLASH_KEY, loaded_revision_message(scenario_name, latest_no))
    return True


def _render_save(database_path: str, session: EquipmentSession) -> None:
    """저장 구획 — 지금 편집본을 이 설비 시나리오에(바뀐 쪽만). 체크 · 확인 칸은 없다 — 설비 마스터
    탭과 같은 저장이고 일어난 일은 결과 알림이 적는다(`equipment_save_fields` 모듈 설명). 작은
    편집표(기존 보유대수·비가동 일정)에서 아직 「편집본에 적용」 하지 않은 편집은 편집본에 없어
    저장되지 않는다 — Guide 가 말한다."""
    buffer = st.session_state.get(BUFFER_KEY)
    basis = session.save_basis()
    if not isinstance(buffer, tuple) or basis is None:
        st.caption("저장할 설비 편집본이 없습니다.")
        return
    has_changes = has_unsaved_equipment_edits() or pending_fab_layout() is not None
    if basis.stale:
        st.warning(
            stale_save_warning(basis.revision_no, basis.latest_revision_no),
            icon=":material/lock_clock:",
        )
        # 낡기 전에 고친 일정 칸·지운 호기가 있으면 공통 칸까지 거부된다 — 저장 전에 그 칸과 고칠
        # 길을 알린다(누르면 같은 글로 거부한다 — `save_equipment_buffer`).
        refusal = stale_save_refusal(buffer, basis)
        if refusal is not None:
            st.warning(markdown_safe_tildes(refusal), icon=":material/block:")
        render_load_latest_button(
            database_path, session, key=LOAD_LATEST_BUTTON_KEY, in_dialog=True
        )
    note = st.text_input(
        "변경 메모",
        key=save_note_key(),
        placeholder=note_placeholder("셋업 실무 일정 반영"),
        label_visibility="collapsed",
    )
    saved_by = render_saved_by_field(SAVE_FIELDS_PREFIX)
    clicked = st.button(
        "설비 데이터 저장",
        icon=":material/save:",
        type="primary",
        disabled=not has_changes,
        key=SAVE_BUTTON_KEY,
        help=SAVE_BUTTON_HELP if has_changes else f"{SAVE_LOCKED_HELP} {SAVE_BUTTON_HELP}",
    )
    if not clicked:
        return
    try:
        message = save_equipment_buffer(
            get_equipment_repository(database_path),
            buffer,
            note if isinstance(note, str) else "",
            basis=basis,
            saved_by=saved_by,
        )
    except BOOTSTRAP_ERRORS as exc:
        # 아무것도 저장하지 않은 거부 — 그 자리에 고칠 입력이 없어 알림창 · Alarm 에만 낸다(설계
        # 규칙 UI-NTF-03). 팝업 안 누름은 팝업만 도는 회차라 사이드바 줄의 알림 칸이 서지 않는다 —
        # 앱 전체를 다시 돌려 그 칸이 내게 하고, 열림 칸이 남은 팝업은 낡음 잠금 · 「최신 rN
        # 불러오기」 와 함께 다시 선다(메모 칸은 그대로 남는다).
        queue_flash(
            FLASH_KEY,
            "저장하지 못했습니다: "
            + bootstrap_error_message(exc, database_paths=(Path(database_path),)),
            kind="error",
            popup_only=True,
        )
        st.rerun()
    bump(SAVE_NOTE_GENERATION_KEY)
    queue_flash(FLASH_KEY, message, popup_only=True)
    close_equipment_scenario_dialog()
    st.rerun()


def save_note_key() -> str:
    """팝업 저장 구획 메모 칸의 지금 key(첫 세대는 바탕 key 그대로)."""
    return widget_key(SAVE_NOTE_KEY, SAVE_NOTE_GENERATION_KEY)
