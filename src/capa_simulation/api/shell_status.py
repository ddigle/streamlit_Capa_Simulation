# Purpose: 새 서버 껍데기 상태(머리 띠 · 조회 조건 줄 · 껍데기 알림 · 앱 정보)를 짓는다.

"""껍데기 상태(`GET /api/v1/shell/status`)와 조회 조건 줄.

지금 앱은 이것을 회차마다 세션에서 읽어 그린다(`app.py` — 머리 띠 `app_header.header_lines`, 조건
패널 `scenario_status.render_scenario_field` · `period_field.render_period_field`, 스키마 앞섬
`page_bootstrap.render_schema_ahead_warning`(GL-02), 앱 정보 카드 `app_credits.credit_lines`). 새
서버는 요청이 고른 리비전(`calc_entry.SourceRef`)과 조회기간으로 같은 글을 짓는다 — 글 규칙은 지금
함수를 그대로 부른다(두 벌을 두지 않는다).

조회 조건 덩이는 화면이 함께 싣는다(조회기간 줄 오른쪽 표지가 그 화면의 계산 결과 — 「✓ 적용 · …」 ·
「데이터 없음」 — 이기 때문이다). 아직 옮기지 않은 화면은 이 모듈의 중립 꼴(「선택 · …」)을 쓴다.
"""

from __future__ import annotations

import re
from typing import Any, Final, Literal

from capa_simulation.api.calc_entry import CalcSource

_DIRECTIVE: Final = re.compile(r"^:(?P<color>[a-z]+)-badge\[(?P<text>.*)\]$")
_ICON: Final = re.compile(r"^:material/(?P<name>[a-z0-9_]+):\s*(?P<text>.*)$")
PeriodState = Literal["selected", "applied", "unavailable", "stopped"]


def _badge(markup: str) -> dict[str, str] | None:
    """`:green-badge[공식 v4]` → {text, color}. 빈 글이면 None."""
    if not markup:
        return None
    matched = _DIRECTIVE.match(markup)
    if matched is None:
        return {"text": markup, "color": "gray"}
    return {"text": matched.group("text"), "color": matched.group("color")}


def _icon_text(markup: str) -> dict[str, str]:
    """`:material/check_circle: 적용 · …` → {icon, text}."""
    matched = _ICON.match(markup)
    if matched is None:
        return {"text": markup}
    return {"icon": matched.group("name"), "text": matched.group("text")}


def period_status(state: PeriodState, start: int, end: int) -> dict[str, str]:
    """조회기간 이름 줄 오른쪽 표지 — `sidebar_status.show_*` 와 같은 글."""
    from capa_simulation.services.month_columns import month_label

    if state == "applied":
        return _icon_text(f":material/check_circle: 적용 · {month_label(start)}–{month_label(end)}")
    if state == "unavailable":
        return _icon_text(":material/block: 데이터 없음")
    if state == "stopped":
        return _icon_text(":material/block: 계산 멈춤")
    return {"text": f"선택 · {month_label(start)}–{month_label(end)}"}


# 지금 앱이 계산 앞에 조회기간 ∩ 원천 범위를 정해 「✓ 적용 · …」 을 먼저 적는 화면
# (`page_bootstrap.resolve_effective_months` 를 계산 앞에서 부르는 페이지) — 화면 id → (표가 든 곳,
# 원천 표). 활성 시나리오 표(`active["tables"]`) · 유효 기준정보 표(`reference_tables`). 그 화면이
# 다시 읽는 동안 사이드바 조회기간 줄은 이 글이다(지금 회차 중 글 — 「선택 · …」 이 아님). HOME ·
# 필요 단축 일정처럼 계산 뒤에 적는 화면은 넣지 않는다(지금 회차 중 「선택 · …」).
EARLY_PERIOD: Final[dict[str, tuple[Literal["active", "reference"], str]]] = {
    "calculation_result": ("active", "RQ_REQB"),
    "static_capa": ("active", "RQ_REQB"),
    "process_capa_detail": ("active", "RQ_REQB"),
    "constraint_simulation": ("active", "RQ_REQB"),
    "standard_target_capa": ("active", "RQ_UPEH"),
    "reference_data": ("reference", "RQ_UPEH"),
    "load_conversion": ("reference", "RQ_PKG_PLAN"),
}


def period_early(source: CalcSource | None, selected: tuple[int, int]) -> dict[str, dict[str, str]]:
    """화면마다 계산 앞 조회기간 줄 표지(`EARLY_PERIOD`) — 고른 조회기간 ∩ 그 원천 표 범위가 있으면
    「✓ 적용 · 시작–끝」, 없으면 「데이터 없음」(지금 `resolve_effective_months` 의 `show_*`). 계산
    대상이 없거나 표를 못 읽으면 그 화면은 빼 둔다(중립 꼴 그대로)."""
    from capa_simulation.services.month_filter import available_month_range

    if source is None:
        return {}
    early: dict[str, dict[str, str]] = {}
    ranges: dict[tuple[str, str], tuple[int, int] | None] = {}
    for screen, (place, table) in EARLY_PERIOD.items():
        key = (place, table)
        if key not in ranges:
            try:
                tables = source.active["tables"] if place == "active" else source.reference_tables
                ranges[key] = available_month_range(tables[table], table)
            except (KeyError, ValueError, TypeError):
                ranges[key] = None
        found = ranges[key]
        if found is None:
            continue
        start, end = max(selected[0], found[0]), min(selected[1], found[1])
        early[screen] = (
            period_status("unavailable", start, end)
            if start > end
            else period_status("applied", start, end)
        )
    return early


def conditions(
    source: CalcSource | None,
    selected: tuple[int, int],
    *,
    reads_scenario: bool = True,
    reads_period: bool = True,
    period: tuple[PeriodState, int, int] | None = None,
) -> dict[str, Any]:
    """조회 조건 패널의 줄(시나리오 → 조회기간). `items` 는 지문 대조용 보이는 글 차례다."""
    from capa_simulation.components.period_field import PERIOD_FIELD_ICON, PERIOD_FIELD_LABEL
    from capa_simulation.components.scenario_status import (
        SCENARIO_FIELD_ICON,
        scenario_name_label,
        scenario_status_badge,
    )
    from capa_simulation.services.month_columns import month_label

    rows: list[dict[str, Any]] = []
    if reads_scenario:
        badge = (
            None
            if source is None
            else _badge(
                scenario_status_badge(
                    active_revision_id=source.revision_id,
                    official=source.official,
                    unsaved=unsaved_draft(source),
                    newer_revision_no=source.newer_revision_no,
                )
            )
        )
        rows.append(
            {
                "slug": "scenario",
                "name": scenario_name_label(None if source is None else source.revision_no),
                "status": badge,
                "value": (
                    "올라온 리비전 없음"
                    if source is None
                    else f"{source.scenario_name} · r{source.revision_no}"
                ),
                "icon": _icon_text(SCENARIO_FIELD_ICON + " ").get("icon"),
                "pending": False,
            }
        )
    if reads_period:
        state, start, end = period or ("selected", selected[0], selected[1])
        rows.append(
            {
                "slug": "period",
                "name": PERIOD_FIELD_LABEL,
                "status": period_status(state, start, end),
                "value": f"{month_label(selected[0])} → {month_label(selected[1])}",
                "icon": _icon_text(PERIOD_FIELD_ICON + " ").get("icon"),
                "pending": False,
            }
        )
    items: list[str] = []
    for row in rows:
        items.append(row["name"])
        if row["status"]:
            items.append(row["status"]["text"])
        items.append(row["value"])
    return {"items": items, "rows": rows, "selected": list(selected)}


def equipment_session() -> Any | None:
    """요청 쌍(없으면 새 세션 기본값)의 설비 세션 — 머리 띠 꼬리 · 조건 줄이 함께 쓴다(한 번만
    연다). 손길 확인 때 도는 곁 요청이라 쌍을 앞당기지 않는다(`pair_move.advance` — 다음 조작 몫).
    설비 DB 를 못 읽으면 None."""
    from capa_simulation.api import space_editor
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS

    try:
        return space_editor.open_session(space_editor.equipment_database(), advance=False)
    except (*BOOTSTRAP_ERRORS, space_editor.SpaceRequestError):
        return None


def equipment_row(session: Any | None = None) -> dict[str, Any] | None:
    """조회 조건 패널의 설비 시나리오 줄 — 지금 `render_equipment_scenario_row` 와 같은 이름 ·
    배지 · 값(「운영 일정 · r3」 · 「공식 v3」).

    요청 쌍(없으면 새 세션 기본값)의 세션으로 짓고, 설비 시나리오를 읽는 화면만 시나리오 · 조회기간
    줄 뒤에 세운다(지금 패널 차례). 편집 미저장 배지는 이 판에 없다(설비 편집본은 화면이 든다).
    설비 DB 를 못 읽으면 None."""
    from capa_simulation.alerts import plain_text
    from capa_simulation.components.equipment_scenario_status import (
        EQUIPMENT_SCENARIO_FIELD_ICON,
        EQUIPMENT_SCENARIO_FIELD_LABEL,
        equipment_field_label,
        equipment_status_badge,
    )

    session = session if session is not None else equipment_session()
    if session is None:
        return None
    return {
        "slug": "equipment",
        "name": EQUIPMENT_SCENARIO_FIELD_LABEL,
        "status": _badge(equipment_status_badge(session, unsaved=False)),
        # 지금 값 칸은 마크다운이라 이름을 막아 둔다 — 새 화면은 평문으로 그린다.
        "value": plain_text(equipment_field_label(session)),
        "icon": _icon_text(EQUIPMENT_SCENARIO_FIELD_ICON + " ").get("icon"),
        "pending": False,
    }


def equipment_suffix(session: Any | None = None) -> str | None:
    """머리 띠 아래 줄 끝 설비 시나리오 꼬리 — 「설비 시나리오 · 운영 일정 · r3 · 공식 v3」
    (`app_header.equipment_header_suffix` 그대로). 요청이 실은 쌍(없으면 새 세션 기본값)의 세션
    라벨로 짓는다. 설비 시나리오를 읽는 화면(목록 `equipment_scenario`)만 화면이 붙인다. 설비 DB 를
    읽지 못하면 None."""
    from capa_simulation.components.app_header import equipment_header_suffix

    session = session if session is not None else equipment_session()
    if session is None:
        return None
    return equipment_header_suffix(session.label())


def unsaved_draft(source: CalcSource) -> bool:
    """계산 대상이 적용한 편집이 있는 탭 편집본(`draft:<번호>`)인가 — 지금 앱 머리 띠 · 시나리오 줄
    배지의 「미저장 변경」(세션 활성 시나리오 토큰이 리비전 그대로가 아님)."""
    from capa_simulation.scenario_state import is_pristine_content_token

    return source.source.kind == "draft" and not is_pristine_content_token(source.content_token)


def header(source: CalcSource | None) -> dict[str, str]:
    """머리 띠 두 줄 — `app_header.header_lines` 그대로(계산 대상이 적용한 편집이 있는 탭 편집본이면
    「미저장 변경」)."""
    from capa_simulation.components.app_header import header_lines
    from capa_simulation.scenario_activation import ActiveScenarioLabel

    label = (
        None
        if source is None
        else ActiveScenarioLabel(
            scenario_id=source.scenario_id,
            revision_id=source.revision_id,
            scenario_name=source.scenario_name,
            simulation_code=source.simulation_code,
            source_type=source.source_type,
            registered_at=source.registered_at,
            revision_no=source.revision_no,
            revision_name=source.revision_name,
            saved_at=source.saved_at,
            first_month=source.first_month,
            last_month=source.last_month,
        )
    )
    top, bottom = header_lines(
        label,
        official=None if source is None else source.official,
        unsaved=source is not None and unsaved_draft(source),
        newer_revision_no=None if source is None else source.newer_revision_no,
    )
    return {"top": top, "bottom": bottom}


def schema_ahead_note(database: str) -> dict[str, Any]:
    """`page_bootstrap.render_schema_ahead_warning(code="GL-02")` 와 같은 상태 알림(그리지 않음) —
    새 판이 아니어도 늘 싣는다(해소 표지 `active=false`)."""
    from capa_simulation import alerts
    from capa_simulation.page_bootstrap import SCHEMA_AHEAD_SIMULATION_CODE, schema_ahead_message
    from capa_simulation.persistence.cache import get_scenario_repository
    from capa_simulation.services.korean_particle import with_subject_particle

    notice = get_scenario_repository(database).schema_ahead
    note = alerts.state_note(
        SCHEMA_AHEAD_SIMULATION_CODE,
        scope=None,
        content=(
            None
            if notice is None
            else [notice.database_name, notice.database_version, notice.code_version]
        ),
        active=notice is not None,
        text=(
            None
            if notice is None
            else (
                f"{with_subject_particle(notice.database_name)} 코드보다 새 버전(DB "
                f"{notice.database_version} · 코드 {notice.code_version}) — 최신 배포를 다시 적용"
            )
        ),
        full=None if notice is None else schema_ahead_message(notice),
        pageless=True,
    )
    return dict(note)


def canon_code() -> str | None:
    """「정본 아님」 표지의 알림 코드 — 정본이 아닌 데이터로 뜬 서버(정본을 받지 않음
    `SY-05` · 동기화 꺼짐 `SY-01`)면 그 코드, 아니면 None(지금
    `object_sync_status.not_canonical_code` 그대로 — 프로세스에 한 번 정한 값이라 요청마다
    같다). 머리 띠 툴바에 표지가 서고 누르면 Alarm 판이 그 코드 줄을 연다."""
    from capa_simulation.components.object_sync_status import not_canonical_code

    return not_canonical_code()


def credits() -> list[str]:
    """앱 정보 카드 줄 — `app_credits.credit_lines`(통합인증 꺼짐이라 셋째 줄 없음)."""
    from capa_simulation.components.app_credits import credit_lines

    return list(credit_lines())


def process_labels(database: str) -> dict[str, str]:
    """공용 표시명 프로필(Admin `Proc Rename` — 정리한 원본 → 표시명). 바깥 틀 머리 칩 · 판 ·
    탭 풍선이 표시명 화면 글자로 적을 때 읽는다(지금 `process_field._shared_display_names`).
    프로필이 없거나 읽지 못하면 빈 매핑 — 바깥 틀은 보낸 화면이 실은 글자를 쓴다."""
    from capa_simulation.api import static_capa_view

    return dict(static_capa_view.process_labels(database).labels)
