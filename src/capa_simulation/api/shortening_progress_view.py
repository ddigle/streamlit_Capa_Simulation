# Purpose: 필요 단축 일정 진척 비교 화면의 요약 · 범위 주의 · 보드 · 두 줄 카드 · 파일 값을 짓는다.

"""진척 비교 창구 몫 — 지금 `required_shortening_panel._render_body` 비교 갈래 ·
`_render_progress`.

기준선을 고르면 지금 화면은 KPI · LOB · 일반 카드 대신 진척 비교 요약(합계 과거 → 현재 · 호기 변동 ·
기준선) → 내려받기 줄(CSV 셋 + 「진척 비교 CSV」 + 「진척 보고」 에 진척 비교 · 이행 지연
시트) → 범위 주의 한 줄 → 공정 진척 보드(「기준선 대비」 · 「이행 지연」 칸과 이행 지연 상자) →
공정 카드(호기마다
과거 · 현재 두 줄) → 지금 범위 밖 공정(접은 상자)을 그린다. 계산은 지금 함수 그대로다 — 짝짓기
`simulation_cache.shortening_progress`, 카드 목록 · 달 축 `shortening_progress_panel.progress_view`,
범위 주의 `scope_note`, 이행 지연 `shortening_watch.delayed_units`, CSV
`simulation_cache.get_shortening_progress_csv`, 엑셀 `shortening_report_workbook`(`ProgressPart`).

- **같은 기준으로 견준다**(보드 답 Q14 (가)) — 기준선의 현재 일정 기준이 조건 카드 전환과 다르면 그
  기준의 계획(`Opened.plan_for`)과 견주고, 이 보기의 숫자 · CSV · 「기준선 저장」 이 얼릴 계획도 그
  계획이다(`shown_keyed`). 「이번 주 값 넣기」 의 화면 합계는 전환 쪽 그대로다.
- **보일 값은 서버가 짓는다**(결정 4) — 요약 · 카드 · 호기 줄은 HTML 이 아니라 구조 값(글 · 색
  갈래 이름 · 자리 백분율)이다. 글은 패널 마크업 함수의 조각(`_badge` · `_movement` · `_detail` ·
  `_change_text` · `_withheld_help` …)을 그대로 불러 짓고, 색은 그 조각이 고른 토큰을 갈래
  이름(accent · increase · muted · text)으로 바꿔 싣는다 — 테마를 바꿔도 다시 묻지 않는다.
- 「진척 보고」 시트 머리 조건 줄(`_report_heading`)은 지금 함수가 세션(시나리오 줄 · 미저장 편집)을
  읽어 그 꼴을 서버 재료로 다시 짓는다 — 시나리오 줄은 머리 띠 위 줄(`shell_status.header`)이고,
  「조건 표지」 는 이 탭의 설비 편집본(저장하지 않은 설비 편집)과 계산 대상 편집본(저장하지 않은
  기준 정보 · 생산 계획 고침)으로 선다(2026-11-29 결정 · 끝 검토 R10). 「진척 비교 CSV」 이름도 그
  고침이면 꼬리 `_unsaved` 다.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from capa_simulation.api.shortening_view import Ask, Opened

PROGRESS_CSV: Final = "equipment_shortening_progress_csv"
PROGRESS_CSV_LABEL: Final = "진척 비교 CSV"
# 기준선 뒤에 이름이 바뀐 호기 줄의 표지 — 그때 이름은 줄 풍선이 말한다(설계 규칙 UI-TXT-01 · 04).
RENAMED_BADGE: Final = "이름 바꿈"
_MAX_AXIS_LABELS: Final = 12


@dataclass
class Compared:
    """고른 기준선과 견줄 계획 — 기준선을 못 읽었으면 `error`, 고른 목표가 기준선에 없으면
    `missing_level`, 같은 기준의 계획을 세우지 못했으면 `stop`."""

    baseline: Any = None
    keyed: Any = None
    error: str | None = None
    missing_level: bool = False
    stop: str | None = None


def compared_plan(opened: Opened, compare_id: str) -> Compared | None:
    """고른 기준선 한 벌과 견줄 계획(`_render_body` 의 비교 갈래 앞 몫). 비교 안 함이면 None."""
    from capa_simulation.components.shortening_progress_panel import NO_COMPARISON
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import load_shortening_baseline

    if compare_id == NO_COMPARISON or opened.plan is None:
        return None
    try:
        baseline = load_shortening_baseline(opened.equipment_db, compare_id)
    except BOOTSTRAP_ERRORS as exc:
        return Compared(
            error=(
                "기준선을 읽지 못해 진척 비교를 하지 않았습니다 — " + bootstrap_error_message(exc)
            )
        )
    if not baseline.has_level(opened.level):
        return Compared(baseline=baseline, missing_level=True)
    keyed = opened.keyed
    if baseline.summary.schedule_basis != opened.basis and opened.plan_for is not None:
        try:
            keyed = opened.plan_for(baseline.summary.schedule_basis)
        except ValueError as exc:
            return Compared(
                baseline=baseline,
                stop=(
                    "기준선과 같은 기준의 계획을 세우지 못했습니다 — "
                    + bootstrap_error_message(exc)
                ),
            )
    return Compared(baseline=baseline, keyed=keyed)


def shown_keyed(opened: Opened, ask: Ask) -> Any:
    """이 화면이 보인 계획 — 진척 비교가 기준선의 기준으로 바꿔 그렸으면 그 계획(「기준선 저장」 ·
    내려받기가 얼리고 짓는 계획), 아니면 전환 쪽 계획."""
    from capa_simulation.api.shortening_view import baselines

    if opened.keyed is None:
        return None
    compare = baselines(opened, ask)["compare"]
    chosen = compared_plan(opened, compare)
    if chosen is None or chosen.keyed is None:
        return opened.keyed
    return chosen.keyed


# --------------------------------------------------------------------------- 색 갈래
def _tone(color: str) -> str:
    """패널 조각이 고른 토큰 값 → 갈래 이름(화면 CSS 가 같은 토큰으로 칠한다)."""
    from capa_simulation.design import tokens

    table = {
        str(tokens.ACCENT): "accent",
        str(tokens.DELTA_INCREASE): "increase",
        str(tokens.TEXT_MUTED): "muted",
        str(tokens.TEXT): "text",
    }
    return table.get(str(color), "text")


# --------------------------------------------------------------------------- 요약
def summary(view: Any, baseline: Any, *, level: float, current_basis: str | None) -> dict[str, Any]:
    """`progress_summary_markup` 의 값 — 합계 칸 · 호기 변동 · 기준선 칸."""
    from capa_simulation.components.shortening_progress_panel import (
        _WITHHELD_TAIL,
        _change_text,
        _span,
        _withheld_shares,
    )
    from capa_simulation.design import tokens
    from capa_simulation.services.required_shortening import level_percent

    total = view.summary
    top = max(total.past_days, total.current_days, 1)
    change, color = _change_text(total.change)
    counts = [
        ("개선", total.improved, tokens.ACCENT),
        ("악화", total.worsened, tokens.DELTA_INCREASE),
        ("변동 없음", total.unchanged, tokens.TEXT_MUTED),
        ("신규", total.new, tokens.DELTA_INCREASE),
        ("해소", total.resolved, tokens.ACCENT),
    ]
    if total.kept_new:
        counts.append(("신규 유지", total.kept_new, tokens.TEXT_MUTED))
    if total.lapsed:
        counts.append(("필요 시점 지남", total.lapsed, tokens.TEXT_MUTED))
    if total.rebased:
        counts.append(("기준 바뀜", total.rebased, tokens.TEXT_MUTED))
    head = baseline.summary
    source = [
        f"저장 {head.saved_at:%Y-%m-%d %H:%M}" + (f" · {head.saved_by}" if head.saved_by else "")
    ]
    source.append(
        f"그날 오늘 {head.plan_today:%Y-%m-%d} · 조회 {_span((head.start_month, head.end_month))}"
    )
    origin = []
    scheduled = head.equipment_schedule_revision_no is not None
    if head.equipment_revision_no is not None:
        origin.append(f"설비 {'공통 ' if scheduled else ''}r{head.equipment_revision_no}")
    if scheduled:
        scenario = head.equipment_scenario_name or "설비 시나리오"
        release = (
            f" · 공식 v{head.equipment_release_no}" if head.equipment_release_no is not None else ""
        )
        origin.append(f"{scenario} r{head.equipment_schedule_revision_no}{release}")
    if head.scenario_name:
        revision = f" r{head.scenario_revision_no}" if head.scenario_revision_no is not None else ""
        origin.append(f"시나리오 {head.scenario_name}{revision}")
    if origin:
        source.append(" · ".join(origin))
    basis = head.schedule_basis
    source.append(
        f"현재 일정 기준 {basis}"
        + (
            f" — 이 기준으로 견줌(전환은 {current_basis})"
            if current_basis is not None and current_basis != basis
            else ""
        )
    )
    return {
        "total": {
            "label": "단축 필요일수 합계",
            "target": f"(목표 {level_percent(level)}%)",
            "value": f"{total.current_days:,}일",
            "notes": [f"{share} {_WITHHELD_TAIL}" for share in _withheld_shares(total)],
            "bars": [
                {
                    "tag": "과거",
                    "now": False,
                    "share": round(total.past_days / top * 100, 1),
                    "text": f"{total.past_days:,}일",
                },
                {
                    "tag": "현재",
                    "now": True,
                    "share": round(total.current_days / top * 100, 1),
                    "text": f"{total.current_days:,}일",
                },
            ],
            "change": {"text": change, "tone": _tone(color)},
        },
        "units": {
            "label": "호기 변동",
            "counts": [
                {"label": label, "value": value, "tone": _tone(tone) if value else None}
                for label, value, tone in counts
            ],
            "virtualLabel": "신규 투자(추가N)",
            "virtual": [total.past_virtual, total.current_virtual],
        },
        "reference": {"label": "기준선", "name": head.name, "lines": source},
    }


# --------------------------------------------------------------------------- 카드
def _lane(
    need: date | None, secure: date | None, axis: Any, *, virtual: bool, past: bool, tone: str
) -> dict[str, Any] | None:
    """`_lane` 의 값 — 과거는 가는 선 · 빈 원, 현재는 굵은 선 · 찬 원, 가상 · 남는 호기는 ◌ 하나."""
    from capa_simulation.components.shortening_timeline import timeline_position

    if need is None:
        return None
    left = round(timeline_position(need, axis), 3)
    if virtual or secure is None:
        return {"kind": "dot", "need": left, "past": past}
    right = round(timeline_position(secure, axis), 3)
    return {
        "kind": "bar",
        "need": left,
        "secure": right,
        "width": round(max(right - left, 0), 3),
        "past": past,
        "tone": "muted" if past else tone,
    }


def _lane_text(
    need: date, secure: date | None, days: int | None, *, virtual: bool, today: date
) -> dict[str, str]:
    """`_lane_text` 의 값 — 앞 글과 굵은 끝 말(「신규」 · 「남는 호기」 · 「−N일」)."""
    from capa_simulation.components.shortening_progress_panel import _SPARE
    from capa_simulation.components.shortening_timeline import month_day

    if virtual:
        return {"text": f"필요 {month_day(need, today=today)} ", "bold": "신규"}
    if secure is None:
        return {"text": f"필요 {month_day(need, today=today)} ", "bold": _SPARE}
    return {
        "text": f"{month_day(secure, today=today)} → {month_day(need, today=today)} ",
        "bold": f"−{days or 0}일",
    }


def _unit(
    row: Mapping[str, Any], axis: Any, today: date, *, late: bool, manager: str | None
) -> dict[str, Any]:
    """`_unit_markup` 의 값 — 호기 하나의 두 줄. 기준선 뒤에 이름이 바뀐 호기는 표지 `renamed` 와
    풍선 「기준선 때 이름 …」 이 더 선다(지금 화면 카드에는 없는 값)."""
    from capa_simulation.components.shortening_progress_panel import (
        _DELAYED,
        _badge,
        _day,
        _detail,
        _movement,
        _whole,
    )
    from capa_simulation.design import tokens
    from capa_simulation.services.frame_contracts import blank_cell
    from capa_simulation.services.required_shortening import KIND_NEW
    from capa_simulation.services.shortening_progress import (
        BASELINE_UNIT_COLUMN,
        PROGRESS_NEW,
        PROGRESS_OUT_OF_SCOPE,
        PROGRESS_REBASED,
        PROGRESS_WORSENED,
    )

    virtual = row["구분"] == KIND_NEW
    status = row["상태"]
    badge, badge_color = _badge(dict(row), virtual)
    movement = _movement(dict(row))
    modules = _whole(row["모듈 수"]) or 1
    past_need, past_secure = _day(row["과거 필요 시점"]), _day(row["과거 확보 시점"])
    now_need, now_secure = _day(row["현재 필요 시점"]), _day(row["현재 확보 시점"])
    past_days, now_days = _whole(row["과거 단축일수"]), _whole(row["현재 단축일수"])
    now_color = (
        tokens.DELTA_INCREASE
        if status in (PROGRESS_WORSENED, PROGRESS_NEW)
        else tokens.TEXT
        if status == PROGRESS_REBASED
        else tokens.ACCENT
    )
    lanes = [
        _lane(past_need, past_secure, axis, virtual=virtual, past=True, tone="muted"),
        _lane(now_need, now_secure, axis, virtual=virtual, past=False, tone=_tone(now_color)),
    ]
    if now_need is None:
        gone = (
            "범위 밖"
            if status == PROGRESS_OUT_OF_SCOPE
            else "신규 불필요"
            if virtual
            else "단축 불필요"
        )
        now_text: dict[str, Any] = {"text": gone, "bold": None, "tone": _tone(badge_color)}
    else:
        now_text = {
            **_lane_text(now_need, now_secure, now_days, virtual=virtual, today=today),
            "tone": None,
        }
    past_text = (
        {"text": "—", "bold": None}
        if past_need is None
        else _lane_text(past_need, past_secure, past_days, virtual=virtual, today=today)
    )
    name = str(row["호기"])
    then = row[BASELINE_UNIT_COLUMN]
    renamed = not blank_cell(then)
    details = [name, *([f"기준선 때 이름 {then}"] if renamed else []), f"상태 {badge}"]
    for tag, need, secure, days in (
        ("과거", past_need, past_secure, past_days),
        ("현재", now_need, now_secure, now_days),
    ):
        details.append(f"{tag} " + _detail(need, secure, days, virtual=virtual))
    if movement:
        details.append(movement)
    if modules > 1:
        details.append(f"모듈 {modules}")
    if late:
        details.append(
            f"{_DELAYED} — 기준선 목표 Qual 이 지났는데 설비 마스터 Qual실적이 비었거나 "
            "Qual상태가 완료가 아님"
        )
    if manager:
        details.append(f"담당자 {manager}")
    return {
        "name": name,
        "title": " · ".join(details),
        "badge": {"text": badge, "tone": _tone(badge_color)},
        "renamed": RENAMED_BADGE if renamed else None,
        "late": _DELAYED if late else None,
        "movement": movement or None,
        "manager": f"담당 {manager}" if manager else None,
        "lanes": lanes,
        "past": past_text,
        "now": now_text,
    }


def units(
    rows: Any,
    months: Sequence[int],
    *,
    today: date,
    delayed: Any = None,
    managers: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """`_units_markup` 의 값 — 같은 달 축(화면의 모든 카드가 함께 쓴다) · 격자선 · 오늘 · 호기
    두 줄. `delayed` 는 행마다 이행 지연인가(`delayed_rows`)다 — 지금 화면은 호기 이름으로 찾아,
    이름이 같은 두 행(지운 호기의 이름을 다른 호기가 씀)을 가르지 못한다. 담당자도 행으로 찾는다."""
    from capa_simulation.components.shortening_timeline import timeline_axis, timeline_position
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.shortening_watch import row_manager

    if rows.empty or not months:
        return {
            "axis": [],
            "lines": [],
            "today": None,
            "rows": [],
            "empty": "두 시점 모두 이 목표에서 단축할 호기가 없습니다.",
        }
    axis = timeline_axis(months)
    lines = [round(timeline_position(date(m // 100, m % 100, 1), axis), 3) for m in months[1:]]
    today_left = round(timeline_position(today, axis), 3) if axis[0] <= today < axis[1] else None
    step = max(1, -(-len(months) // _MAX_AXIS_LABELS))
    labels = [
        {
            "text": month_label(m),
            "left": round(timeline_position(date(m // 100, m % 100, 1), axis), 3),
        }
        for m in list(months)[::step]
    ]
    out = [
        _unit(
            {str(key): value for key, value in record.items()},
            axis,
            today,
            late=delayed is not None and bool(delayed.at[label]),
            manager=row_manager(record, managers or {}),
        )
        for label, record in zip(rows.index, rows.to_dict("records"), strict=True)
    ]
    return {"axis": labels, "lines": lines, "today": today_left, "rows": out, "empty": None}


def card(
    process: str,
    display_name: str,
    cutoff_days: int | None,
    view: Any,
    *,
    today: date,
    outside: bool = False,
    delayed: Any = None,
    managers: Mapping[str, str] | None = None,
    highlight: str | None = None,
) -> dict[str, Any]:
    """`progress_card_markup` 의 값 — 머리 합계 과거 → 현재 · 증감(뺀 몫은 풍선) · 지연 표지 ·
    호기 두 줄."""
    from capa_simulation.components.shortening_progress_panel import (
        _DELAYED,
        _change_text,
        _withheld_help,
    )
    from capa_simulation.services.shortening_progress import summarize_progress

    rows = view.rows.loc[view.rows["공정"].eq(process)]
    total = summarize_progress(rows)
    body = units(rows, view.axis_months, today=today, delayed=delayed, managers=managers)
    out: dict[str, Any] = {
        "process": process,
        "name": display_name,
        "original": process if display_name != process else None,
        "cutoff": None if cutoff_days is None else f"Cut-off {cutoff_days}일",
        "units": body,
        "outside": outside,
    }
    if outside:
        out["outsideText"] = (
            f"지금 범위 밖 · 기준선 단축 {total.past_days:,}일 · 호기 {len(rows)}대 — "
            "지금 계획이 맞대지 않는 공정이라 견줄 짝이 없습니다"
        )
        return out
    change, color = _change_text(total.change)
    shown_late = 0 if delayed is None else int(delayed.loc[rows.index].sum())
    out.update(
        {
            "highlight": highlight,
            "late": f"{_DELAYED} {shown_late}대" if shown_late else None,
            "past": f"과거 {total.past_days:,}일 → ",
            "current": f"현재 {total.current_days:,}일",
            "change": {"text": change, "tone": _tone(color), "help": _withheld_help(total)},
        }
    )
    return out


# --------------------------------------------------------------------------- 묶음
def report_heading(
    opened: Opened,
    *,
    level: float,
    basis: str,
    current_basis: str | None,
    scope: Sequence[str],
    selected: bool,
    baseline: Any,
    equipment_label: str | None,
    caution: Any,
) -> tuple[tuple[str, str], ...]:
    """`_report_heading` 과 같은 줄 — 시나리오 줄은 머리 띠 위 줄(새 서버
    `shell_status.header`)이고, 조건 표지는 지금 차례 그대로 저장하지 않은 설비 편집(이 탭의 설비
    마스터 · Space 편집본 — 계산은 늘 설비 저장본이라 숫자는 그대로) → 저장하지 않은 기준 정보 ·
    생산 계획 고침(계산 대상이 탭 편집본)이다. 설비 합성 샘플 표지는 서지 않는다 — 호기가 없는 설비
    DB 는 진척 비교가 서지 않는다(`Opened.no_units`)."""
    from capa_simulation.api.equipment_scenario_tools import unsaved_edits
    from capa_simulation.api.shell_status import header
    from capa_simulation.api.shortening_view import scenario_unsaved
    from capa_simulation.components.required_shortening_panel import (
        _REPORT_NAMES_MAX,
        UNSAVED_EQUIPMENT_MARK,
        UNSAVED_SCENARIO_MARK,
    )
    from capa_simulation.components.shortening_progress_panel import SCOPE_NOTE_TITLE
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.required_shortening import level_percent
    from capa_simulation.services.shortening_baseline import baseline_label

    months = opened.months
    compared = basis + (
        f" — 이 기준으로 견줌(전환은 {current_basis})"
        if current_basis is not None and current_basis != basis
        else ""
    )
    names = [opened.labels.label(process) for process in scope]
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
    assert opened.source is not None
    flags = [
        *([UNSAVED_EQUIPMENT_MARK] if unsaved_edits() > 0 else []),
        *([UNSAVED_SCENARIO_MARK] if scenario_unsaved(opened) else []),
    ]
    return (
        ("목표 확보율", f"{level_percent(level)}%"),
        ("현재 일정 기준", compared),
        ("공정 범위", processes),
        ("기준선", reference),
        *([(SCOPE_NOTE_TITLE, caution.line)] if caution is not None else []),
        ("시나리오", header(opened.source)["top"] or "—"),
        ("조회 달", span),
        ("설비 시나리오", equipment_label or "—"),
        *([("조건 표지", " · ".join(flags))] if flags else []),
    )


@dataclass
class ProgressBuilt:
    """진척 비교 한 벌 — 화면 덩이와 내려받기 재료."""

    keyed: Any
    view: Any
    part: Any
    blocks: dict[str, Any]


def build(
    opened: Opened,
    ask: Ask,
    chosen: Compared,
    *,
    equipment_label: str | None,
    highlight_badge: str | None,
) -> ProgressBuilt:
    """`_render_progress` 의 값 — 요약 · 범위 주의 · 보드 · 카드 · 지금 범위 밖 카드 · 진척
    보고 재료."""
    import pandas as pd

    from capa_simulation.api.shortening_view import board, highlight_notice
    from capa_simulation.components.shortening_progress_panel import progress_view, scope_note
    from capa_simulation.components.shortening_report_workbook import ProgressPart
    from capa_simulation.services import simulation_cache
    from capa_simulation.services.shortening_watch import (
        delayed_rows,
        delayed_units,
        unit_managers,
    )

    keyed, baseline = chosen.keyed, chosen.baseline
    plan = keyed.plan
    level = float(opened.level)
    months = list(opened.months)
    ordered, scope = list(opened.ordered), opened.scope
    selected = bool(opened.selected)
    rows = simulation_cache.shortening_progress(keyed, baseline, level)
    view = progress_view(rows, ordered=ordered, scope=scope, selected=selected, months=months)
    assert opened.frames is not None
    equipment = opened.frames[1]
    status = (
        simulation_cache.get_unit_qual_status(equipment)
        if equipment is not None and not equipment.empty
        else pd.DataFrame()
    )
    delayed = delayed_units(view.rows, status, today=plan.today, processes=scope)
    managers = unit_managers(plan.unit_master, status)
    note = scope_note(
        baseline, plan, months, opened.labels, lapsed=view.summary.lapsed, renamed=view.renamed
    )
    part = ProgressPart(
        baseline=baseline.summary,
        rows=view.rows,
        processes=view.csv_processes,
        summary=view.summary,
        delayed=delayed,
        managers=managers,
        heading=report_heading(
            opened,
            level=level,
            basis=plan.basis,
            current_basis=opened.basis,
            scope=scope,
            selected=selected,
            baseline=baseline.summary,
            equipment_label=equipment_label,
            caution=note,
        ),
    )
    level_plan = plan.at(level)
    board_view = board(
        opened,
        level_plan,
        list(view.cards),
        ask,
        progress_rows=view.rows,
        delayed=delayed,
        plan=plan,
        managers=managers,
    )
    order = list(board_view.get("order") or [])
    process_set = set(plan.processes)
    highlight = ask.highlight
    ranked = order
    if highlight is not None:
        ranked = [highlight, *[p for p in order if p != highlight]]
        if highlight not in process_set:
            ranked = ranked[1:]
    late = delayed_rows(view.rows, status, today=plan.today, processes=scope)
    cards = [
        card(
            process,
            opened.labels.label(process),
            plan.cutoff_days.get(process),
            view,
            today=plan.today,
            delayed=late,
            managers=managers,
            highlight=highlight_badge if process == highlight else None,
        )
        for process in ranked
    ]
    _attach_links(opened, cards, level_plan, plan, equipment, equipment_label)
    outside = [
        card(
            process,
            opened.labels.label(process),
            baseline.cutoff_days.get(process),
            view,
            today=plan.today,
            outside=True,
        )
        for process in view.outside
    ]
    out: dict[str, Any] = {
        "required_shortening/progress.summary": summary(
            view, baseline, level=level, current_basis=opened.basis
        ),
        "required_shortening/progress.note": (
            None
            if note is None
            else {"marks": list(note.marks), "title": "기준선과 견줌", "detail": list(note.parts)}
        ),
        "required_shortening/board": board_view,
        "required_shortening/progress.cards": {
            "items": cards,
            "outside": outside,
            "empty": (
                f"목표 {round(level * 100)}% 에서 기준선과 지금 모두 단축할 호기가 없습니다."
                if not view.cards and not view.outside
                else None
            ),
        },
        "required_shortening/highlight": highlight_notice(opened, ask, plan),
    }
    return ProgressBuilt(keyed=keyed, view=view, part=part, blocks=out)


def _attach_links(
    opened: Opened,
    cards: list[dict[str, Any]],
    level_plan: Any,
    plan: Any,
    equipment: Any,
    equipment_label: str | None,
) -> None:
    """카드 밑 「공정 Capa 상세에서 근거 보기」 · 「도면에서 보기」 — 일반 보기와 같은 링크(견준
    계획의 목표 · 달 · 층). 샘플 fleet 이면 숨긴다(진척 비교는 그때 서지 않는다)."""
    from capa_simulation.components.shortening_board import detail_link_params, space_link_params
    from capa_simulation.services.shortening_watch import detail_numbers
    from capa_simulation.services.space_shortening_layer import shortening_space_floors

    months = list(opened.months)
    if opened.no_units or not months:
        for item in cards:
            item["links"] = None
        return
    floors = shortening_space_floors(
        level_plan, plan.unit_master, equipment, inactive=opened.inactive_floors
    )
    numbers = detail_numbers(level_plan, months)
    for item in cards:
        process = item["process"]
        item["links"] = {
            "detail": detail_link_params(
                level_plan,
                process,
                level=opened.level,
                months=months,
                theme=None,
                equipment=equipment_label,
                numbers=numbers,
            ),
            "space": space_link_params(process, floors=floors, level=opened.level, theme=None),
        }


def progress_csv(built: ProgressBuilt, opened: Opened) -> tuple[str, bytes]:
    """「진척 비교 CSV」 — 지금 `progress_csv_file` 와 같은 바이트 · 이름(저장하지 않은 기준 정보 ·
    생산 계획 고침이면 꼬리 `_unsaved` — 지금 `edited_file_name`)."""
    from capa_simulation.api.shortening_view import edited_name
    from capa_simulation.services import simulation_cache
    from capa_simulation.services.required_shortening import level_percent

    baseline = built.part.baseline
    level = float(opened.level)
    data = simulation_cache.get_shortening_progress_csv(
        built.keyed.key,
        baseline.baseline_id,
        level,
        built.view.csv_processes,
        _rows=built.view.rows,
    )
    name = (
        f"required_shortening_progress_{level_percent(level)}pct_"
        f"{baseline.saved_at:%Y%m%d}_vs_{built.keyed.plan.today:%Y%m%d}.csv"
    )
    return edited_name(opened, name), data
