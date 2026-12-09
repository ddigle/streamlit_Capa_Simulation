# Purpose: 새 서버 제약 시뮬레이션 「개조 일정」 모드 — 지금 화면의 카드·요약·그래프·차수를 짓는다.

"""「개조 일정」 모드(지금 `modification_schedule_view.render_schedule_mode` 의 세션 없는 짝).

`constraint_simulation_view` 가 공통 진입 · 설비 · 공정 · 모드 분기 앞 알림(`CS-03` · `CS-06`)까지
지은 뒤 모드가 「개조 일정」 이면 여기로 온다. 카드 나머지(이 세션만 · 개조 · 일정 · 기준 · Cut-off)
→ 설비 일정 확인 · 계획(두 모드가 함께 쓰는 `_load_plan`) → `CS-05` → 계산(순수 서비스
`services/modification_schedule.py`) → 요약 넷(지금 컴포넌트 `render_schedule_kpis` 를 받아 적음)
→ 대안 셋 · 그래프 · 차수 목록. 글 · 그림은 지금 컴포넌트 함수 그대로다(결정 4).

질의(브라우저가 든 값 — 빠지면 지금 기본값): `s_units` · `s_days` · `s_concurrent`(`none` 이거나
대) · `s_start` · `s_deadline`(YYYYMM, 0 = 내일 · 없음) · `s_aligned` · `s_margin` · `s_objective`
(`earliest` · `even`). 기준 확보율 `general` 은 제약 영향 모드와 한 값이다.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from capa_simulation.api.constraint_simulation_view import Built
    from capa_simulation.api.figures import Mode
    from capa_simulation.services.securement_threshold import SecurementThresholds

SUBJECT: Final = "개조 일정"


# 「개조 달 최저 여유」 칸을 받아 적은 KPI 목록에서 찾는 표 — 지금 컴포넌트
# (render_schedule_kpis)가 그 칸에 단 위젯 key 를 받아 적은 값과 맞댄다. api 는 세션 값을
# 만들지 않으므로 세션 키 상수(`*_KEY`)로 두지 않는다(`LOWEST_KPI_ITEM` 과 같은 꼴).
TIGHTEST_KPI_ITEM: Final = "constraint_sim_sched_kpi_lowest"


def tightest_kpi_extras(
    result: Any, *, general_value: float | None, thresholds: Any
) -> dict[str, Any]:
    """「개조 달 최저 여유」 칸의 개편 판정 글자 · 비교(views-19 ① ② — 리드 L21 D1).

    그 칸은 확보율을 싣는 칸(값 = 그 달 개조 뒤 확보율의 기준 대비 여유, 회색 줄 = 그 달 ·
    확보율)이라 제약 영향 요약 「기존 제품 최저 확보율」 칸
    (`constraint_simulation_view._lowest_kpi_extras`)과 같은 꼴을 새 열쇠(verdict · compare)로
    더 싣는다 — 이름 · 값 · 회색 줄 · tone 은 받아 적은 그대로. 판정 글자는 그 칸 색 띠와 같은
    판정이다 — 칸 tone 이 그 달 개조 뒤 확보율을 기준 확보율(판정 경계)에 견준 두 단계
    (`ScheduleMonth.secure_after` — 확보면 neutral, 아니면 critical)라 글자도 「확보」 · 「부족」
    둘이다(색만으로 말하지 않음 — UI-ACC-03). 비교 「확보 기준 대비」 는 칸 값과 같은 여유
    (`threshold_margin` — 반올림으로 겨우 든 달은 0.0%)이고 「경고 기준 대비」 는 기준이 HOME 일
    때만(그 달 경고 기준). 비가동이 든 달이 없으면(칸 값 「—」) 싣지 않는다."""
    from capa_simulation.api.process_detail_view import kpi_compare, kpi_verdict
    from capa_simulation.components.constraint_simulation_figures import signed_points

    month = result.tightest_month
    rate = result.tightest_rate
    margin = result.tightest_margin
    if month is None or rate is None or margin is None:
        return {}
    compare: list[dict[str, Any]] = [{"label": "확보 기준 대비", "value": signed_points(margin)}]
    if general_value is None:
        compare.append(kpi_compare("경고 기준 대비", float(rate) - thresholds.warning_for(month)))
    status = "secure" if result.month(month).secure_after else "shortage"
    return {"verdict": kpi_verdict(status), "compare": compare}


class ScheduleRequestError(Exception):
    """질의 꼴이 틀림 — 창구가 422 로 낸다."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class AskedSchedule:
    """브라우저가 보낸 개조 일정 조건 — None 은 보내지 않음(기본값)."""

    units: int | None = None
    days: float | None = None
    concurrent: int | None = None
    concurrent_none: bool = False
    start: int | None = None
    deadline: int | None = None
    aligned: bool | None = None
    margin: float | None = None
    objective: str | None = None


def parse_schedule(query: Mapping[str, str]) -> AskedSchedule:
    def text(name: str) -> str | None:
        value = (query.get(name) or "").strip()
        return value or None

    def number(name: str) -> float | None:
        value = text(name)
        if value is None:
            return None
        try:
            parsed = float(value)
        except ValueError as error:
            raise ScheduleRequestError(f"bad_{name}", f"{name} 칸은 수입니다.") from error
        if not math.isfinite(parsed):
            raise ScheduleRequestError(f"bad_{name}", f"{name} 칸은 수입니다.")
        return parsed

    def month(name: str) -> int | None:
        value = text(name)
        if value is None:
            return None
        if value == "0":
            return 0
        if not (value.isdigit() and len(value) == 6 and 1 <= int(value[4:]) <= 12):
            raise ScheduleRequestError(f"bad_{name}", f"{name} 칸은 YYYYMM 이거나 0 입니다.")
        return int(value)

    concurrent_raw = text("s_concurrent")
    concurrent_none = concurrent_raw is not None and concurrent_raw.lower() == "none"
    concurrent = None if concurrent_none else number("s_concurrent")
    units = number("s_units")
    aligned_raw = text("s_aligned")
    if aligned_raw is not None and aligned_raw not in ("0", "1"):
        raise ScheduleRequestError("bad_s_aligned", "s_aligned 은 1 · 0 입니다.")
    objective = text("s_objective")
    if objective is not None and objective not in ("earliest", "even"):
        raise ScheduleRequestError("bad_s_objective", "s_objective 는 earliest · even 입니다.")
    return AskedSchedule(
        units=None if units is None else int(units),
        days=number("s_days"),
        concurrent=None if concurrent is None else int(math.floor(concurrent + 0.5)),
        concurrent_none=concurrent_none,
        start=month("s_start"),
        deadline=month("s_deadline"),
        aligned=None if aligned_raw is None else aligned_raw == "1",
        margin=number("s_margin"),
        objective=objective,
    )


def _check(name: str, value: float, bounds: tuple[float, float]) -> float:
    if not bounds[0] <= value <= bounds[1]:
        raise ScheduleRequestError(
            f"bad_{name}", f"{name} 칸은 {bounds[0]:g} ~ {bounds[1]:g} 사이입니다."
        )
    return value


def _round_to(value: float, digits: int) -> float:
    """숫자 칸이 보이는 자리까지 반 올림(지금 `preset_number_field` — `%.1f` 면 첫째 자리)."""
    scale = 10.0**digits
    return math.floor(value * scale + 0.5) / scale


def schedule_branch(  # noqa: C901, PLR0912, PLR0915 — 화면 차례 그대로
    built: Built,
    *,
    asked: AskedSchedule,
    general_value: float | None,
    card: dict[str, Any],
    captions: list[str],
    page_inputs: Any,
    plan_source: Any,
    process: str | None,
    process_label: str,
    months: list[int],
    thresholds: SecurementThresholds,
    today: date,
    cutoff: Any,
    manual_note: Callable[[Any, str | None, str], dict[str, Any]],
    finish: Callable[[Built], Built],
    view_name: str,
    theme: Mode,
) -> Built:
    """카드 나머지 → 설비 일정 확인 · 계획 → 계산 → 본문. 멈출 갈래는 까닭 덩이를 싣고 돌아온다."""
    from capa_simulation import settings
    from capa_simulation.api.constraint_simulation_view import (
        _error_block,
        _error_note,
        kpi_items,
    )
    from capa_simulation.api.figures import build_in_mode, figure_payload
    from capa_simulation.components import modification_schedule_view as schedule_view
    from capa_simulation.components.constraint_equipment_plan import (
        _NO_SCHEDULE_BADGE,
        CUTOFF_SOURCE_HELP,
        EQUIPMENT_SCREEN,
        SAME_AS_DETAIL,
        SESSION_ONLY_CAPTION,
        SESSION_ONLY_HELP,
        _load_plan,
        absent_note,
        equipment_readiness,
    )
    from capa_simulation.components.constraint_simulation_figures import chart_min_width_px
    from capa_simulation.components.literal_markdown import literal_markdown, markdown_safe_tildes
    from capa_simulation.components.modification_schedule_figures import (
        ScheduleLabels,
        batch_line,
        schedule_figure,
        shortfall_lines,
    )
    from capa_simulation.components.plotly_layout import hover_chart_config
    from capa_simulation.constraint_simulation_state import GENERAL_PRESETS, MOD_DAY_PRESETS
    from capa_simulation.modification_schedule_state import (
        CONCURRENT_PRESETS,
        DEFAULT_CONCURRENT,
        DEFAULT_MARGIN_POINTS,
        DEFAULT_SCHEDULE_DAYS,
        DEFAULT_SCHEDULE_UNITS,
        MARGIN_PRESETS,
        NO_CHOICE,
        OBJECTIVE_LABELS,
    )
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.constraint_simulation import (
        GENERAL_INPUT_RANGE,
        MODIFICATION_DAYS_RANGE,
    )
    from capa_simulation.services.korean_particle import topic_particle
    from capa_simulation.services.modification_schedule import (
        CONCURRENT_RANGE,
        MARGIN_RANGE,
        UNITS_RANGE,
        ScheduleConditions,
        plan_modification_schedule,
        schedule_month_inputs,
    )
    from capa_simulation.services.process_cutoff import cutoff_days_words, cutoff_setting
    from capa_simulation.services.process_equipment_timeline import NO_COUNTED_UNITS, NO_SNAPSHOT
    from capa_simulation.services.securement_threshold import (
        judgment_boundary,
        securement_threshold_caption,
    )
    from capa_simulation.services.threshold_label import threshold_percent

    out = built.blocks
    readiness = equipment_readiness(plan_source, process)
    cutoff_days = readiness.cutoff_days if readiness is not None and readiness.ready else None

    # ---- 카드(지금 `_render_conditions` 차례)
    captions.append(SESSION_ONLY_CAPTION)
    card["session"] = {"text": SESSION_ONLY_CAPTION, "help": SESSION_ONLY_HELP}
    captions.append("**개조**")
    units = DEFAULT_SCHEDULE_UNITS if asked.units is None else int(asked.units)
    if not UNITS_RANGE[0] <= units <= UNITS_RANGE[1]:
        units = min(max(DEFAULT_SCHEDULE_UNITS, UNITS_RANGE[0]), UNITS_RANGE[1])
    card["s_units"] = {
        "label": "개조 대수",
        "help": schedule_view.UNITS_HELP,
        "value": units,
        "min": UNITS_RANGE[0],
        "max": UNITS_RANGE[1],
    }
    days_raw = DEFAULT_SCHEDULE_DAYS if asked.days is None else asked.days
    days = int(
        math.floor(
            _check("s_days", float(days_raw), tuple(map(float, MODIFICATION_DAYS_RANGE))) + 0.5  # type: ignore[arg-type]
        )
    )
    card["s_days"] = {
        "label": "개조 기간",
        "input_label": "개조 기간 직접 입력",
        "unit": "일",
        "step": 1,
        "help": (
            "한 대의 개조 일수(이어진 날, 그동안 완전 비가동). 끝나면 다음 날부터 일반 가용입니다."
        ),
        "tone": "accent",
        "none_label": None,
        "presets": list(MOD_DAY_PRESETS),
        "value": days,
        "fallback": DEFAULT_SCHEDULE_DAYS,
        "min": MODIFICATION_DAYS_RANGE[0],
        "max": MODIFICATION_DAYS_RANGE[1],
    }
    captions.append("일 직접 입력")
    if asked.concurrent_none:
        concurrent: int | None = None
    elif asked.concurrent is None:
        concurrent = DEFAULT_CONCURRENT
    else:
        concurrent = int(_check("s_concurrent", float(asked.concurrent), CONCURRENT_RANGE))
    card["s_concurrent"] = {
        "label": "동시 개조 상한",
        "input_label": "동시 개조 상한 직접 입력",
        "unit": "대",
        "step": 1,
        "help": (
            "같은 날 개조 중인 대수의 상한(인력·부품·업체). 「없음」 이면 칸이 비고 결과에 "
            "최대 동시 대수를 보입니다. 어느 쪽이든 같은 날 개조 대수는 그 달 가용(환산 대수 "
            "내림)을 넘지 않습니다."
        ),
        "tone": "accent",
        "none_label": "없음",
        "none_placeholder": "없음",
        "presets": list(CONCURRENT_PRESETS),
        "value": concurrent,
        "fallback": CONCURRENT_RANGE[0],
        "min": CONCURRENT_RANGE[0],
        "max": CONCURRENT_RANGE[1],
    }
    captions.append("대 직접 입력")
    captions.append("**일정**")
    starts = schedule_view.start_options(months, cutoff_days=cutoff_days, today=today)
    start_month = asked.start if asked.start is not None and asked.start in starts else NO_CHOICE
    deadlines = schedule_view.deadline_options(
        months, cutoff_days=cutoff_days, today=today, start_month=start_month
    )
    deadline_month = (
        asked.deadline if asked.deadline is not None and asked.deadline in deadlines else NO_CHOICE
    )
    card["s_start"] = {
        "label": "시작",
        "help": "가장 이른 개조 시작. 이미 지난 W/D 구간에는 넣지 않습니다.",
        "options": [
            {
                "value": month,
                "text": schedule_view._start_label(month, cutoff_days=cutoff_days, today=today),
            }
            for month in starts
        ],
        "value": start_month,
    }
    card["s_deadline"] = {
        "label": "기한",
        "help": (
            "모든 개조를 마칠 날 — 「X월 W/D 첫날 전」 이면 X월 생산부터 개조 비가동이 없습니다. "
            "고른 시작보다 뒤인 달만 나옵니다."
        ),
        "options": [
            {"value": month, "text": schedule_view._deadline_label(month, cutoff_days=cutoff_days)}
            for month in deadlines
        ],
        "value": deadline_month,
    }
    aligned = bool(asked.aligned) if asked.aligned is not None else False
    card["s_aligned"] = {
        "label": "달 맞춤 창",
        "help": (
            "켜면 개조 창을 그 달 W/D 끝 날에 끝나도록 달마다 하나로만 놓습니다(제약 "
            "영향 모드의 창 꼴) — 차수가 적어 읽기 쉽지만 날 단위보다 늦게 끝날 수 있습니다."
        ),
        "value": aligned,
    }
    captions.append("**기준**")
    home_percent = threshold_percent(thresholds.default_secure)
    card["general"] = {
        "label": "기준 확보율",
        "input_label": "기준 확보율 직접 입력",
        "unit": "%",
        "step": 1,
        "help": (
            "개조 뒤 공정 확보율이 모든 달 이 값(정수 % — 소수를 치면 사사오입합니다, 109.5 → 110) "
            "이상이어야 합니다 — 확보율을 사사오입한 "
            "정수 % 로 견주므로 110% 면 109.5% 도 지킨 것입니다. 「HOME 기준」 은 HOME 설정 → "
            "판정 기준 탭의 공용 판정 기준(기본 + 월별 예외)을 달마다 씁니다. 제약 영향 모드와 한 "
            "값을 나눕니다."
        ),
        "tone": "accent",
        "none_label": "HOME 기준",
        "presets": list(GENERAL_PRESETS),
        "value": general_value,
        "fallback": home_percent,
        "min": round(GENERAL_INPUT_RANGE[0] * 100),
        "max": round(GENERAL_INPUT_RANGE[1] * 100),
    }
    captions.append("% 직접 입력")
    home_caption = "HOME · " + securement_threshold_caption(
        thresholds, start_month=page_inputs.effective_start, end_month=page_inputs.effective_end
    )
    captions.append(home_caption)
    card["home_caption"] = home_caption
    margin_raw = DEFAULT_MARGIN_POINTS if asked.margin is None else asked.margin
    margin = _round_to(
        _check("s_margin", float(margin_raw), (MARGIN_RANGE[0] * 100, MARGIN_RANGE[1] * 100)), 1
    )
    card["s_margin"] = {
        "label": "안전 여유",
        "input_label": "안전 여유 직접 입력",
        "unit": "%",
        "step": 0.5,
        "digits": 1,
        "help": (
            "기준 확보율에 더해 띄울 여유. 「가장 빨리」 는 기준에 딱 붙기 쉬워 계획이 조금만 "
            "늘어도 미달이 됩니다 — 여유를 넣으면 같은 계산이 그만큼 띄웁니다."
        ),
        "tone": "accent",
        "none_label": None,
        "presets": list(MARGIN_PRESETS),
        "value": margin,
        "fallback": DEFAULT_MARGIN_POINTS,
        "min": MARGIN_RANGE[0] * 100,
        "max": MARGIN_RANGE[1] * 100,
    }
    captions.append("% 직접 입력")
    has_deadline = deadline_month != NO_CHOICE
    objective = (
        asked.objective if asked.objective in OBJECTIVE_LABELS and has_deadline else "earliest"
    )
    card["s_objective"] = {
        "label": "목적",
        "help": (
            "가장 빨리 — 모든 달 기준을 지키며 가장 이른 달에 끝냅니다. 가장 고르게(기한이 "
            "있을 때만) — 기한 안에서 개조가 든 달의 기준 대비 여유(확보율 − 그 달 기준) 가운데 "
            "가장 작은 것을 가장 크게 둡니다. 여유만으로도 기한을 못 맞추면 가장 빨리로 배치합니다."
        ),
        "options": [{"value": key, "text": text} for key, text in OBJECTIVE_LABELS.items()],
        "value": objective,
        "disabled": not has_deadline,
    }
    if readiness is not None and readiness.cutoff_days is not None:
        setting = None if process is None else cutoff_setting(cutoff, str(process))
        shown = setting if setting is not None else readiness.cutoff_days
        cutoff_line = f"Cut-off {cutoff_days_words(shown)}"
        card["cutoff"] = {"text": cutoff_line, "help": CUTOFF_SOURCE_HELP}
    else:
        cutoff_line = "Cut-off 미기재"
        card["cutoff"] = {"text": cutoff_line, "help": None}
    captions.append(cutoff_line)
    card["items"] = [card["label"], *captions]
    out[f"{view_name}/card"] = card
    built.resolved.update(
        {
            "s_start": start_month,
            "s_deadline": deadline_month,
            "s_objective": objective,
            "mode": "schedule",
        }
    )

    if process is None or not months:
        out[f"{view_name}/empty"] = {"items": ["조회기간에 확보율을 낼 공정이 없습니다."]}
        built.alerts.append(manual_note(None, process, ""))
        return finish(built)

    def header(badge: str | None) -> None:
        # 지금 render_header 처럼 이름은 `literal_markdown` 으로 막은 글(React 가 풀어 그린다).
        out[f"{view_name}/header"] = {
            "items": [
                f"**{literal_markdown(process_label)}**"
                + (f" :blue-badge[{badge}]" if badge else "")
            ],
            "process": process_label,
            "badge": None if badge is None else {"text": badge, "color": "blue"},
        }

    # ---- 설비 일정 확인(`render_equipment_plan` 의 갈래 차례 · 주어 「개조 일정」)
    if readiness is None:
        header("설비 일정 없음: 설비 DB 오류")
        message = plan_source.equipment_error or "설비 DB 를 열지 못했습니다."
        out[f"{view_name}/error"] = _error_block(message)
        built.main_notes.append(
            _error_note(message, text="설비 일정 없음: 설비 DB 를 읽지 못했습니다")
        )
        built.alerts.append(manual_note(None, process, process_label))
        return finish(built)
    snapshot = plan_source.snapshot
    if not readiness.ready or readiness.cutoff_days is None or snapshot is None:
        empty = readiness.status == NO_COUNTED_UNITS
        header(_NO_SCHEDULE_BADGE if empty else readiness.badge)
        rule = (
            f"{SUBJECT}{topic_particle(SUBJECT)} 설비 일정 기준 가용({SAME_AS_DETAIL})으로 "
            "계산하므로"
        )
        if empty:
            out[f"{view_name}/empty"] = {
                "items": [readiness.detail],
                "help": f"{rule} 사용기준 HBM·EDP 호기나 기존보유가 있는 공정에만 섭니다.",
            }
        else:
            note = absent_note(
                readiness.badge,
                f"{readiness.detail} {rule} 설비 DB 에 저장본이 있고 이름이 같으며 Cut-off 가 "
                "적힌 공정에만 섭니다.",
                screen=SUBJECT,
                process_label=None if readiness.status == NO_SNAPSHOT else process_label,
            )
            out[f"{view_name}/error"] = _error_block(note.message)
            built.main_notes.append(
                _error_note(note.message, text=note.text, goto=EQUIPMENT_SCREEN)
            )
        built.alerts.append(manual_note(None, process, process_label))
        return finish(built)
    try:
        plan, target_level, _timeline, _held = _load_plan(
            plan_source,
            snapshot,
            process=process,
            cutoff_days=int(readiness.cutoff_days),
            with_timeline=False,
            with_held_units=False,
        )
    except BOOTSTRAP_ERRORS as exc:
        header("설비 일정 없음: 계산 오류")
        message = "설비 일정을 계산하지 못했습니다 — " + bootstrap_error_message(
            exc, database_paths=(settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
        )
        out[f"{view_name}/error"] = _error_block(message)
        built.main_notes.append(_error_note(message, text="설비 일정을 계산하지 못했습니다"))
        built.alerts.append(manual_note(None, process, process_label))
        return finish(built)
    if process not in plan.processes:
        missing_cutoff = process in plan.missing_cutoff
        badge = (
            "설비 일정 없음: Cut-off 미기재"
            if missing_cutoff
            else "설비 일정 없음: 계획에 공정 없음"
        )
        header(badge)
        note = absent_note(
            badge,
            (
                "가용설비 현황의 공정별 Cut-off 에 이 공정이 없습니다."
                if missing_cutoff
                else "설비 일정 기준 가용에 이 공정이 없습니다. 설비 마스터 "
                "공정소분류·기존보유 공정 이름이 시나리오 공정과 완전히 같아야 맞댑니다."
            ),
            screen=SUBJECT,
            process_label=process_label,
        )
        out[f"{view_name}/error"] = _error_block(note.message)
        built.main_notes.append(_error_note(note.message, text=note.text, goto=EQUIPMENT_SCREEN))
        built.alerts.append(manual_note(None, process, process_label))
        return finish(built)
    built.alerts.append(manual_note(plan, process, process_label))

    def general_target(month: int) -> float:
        if general_value is None:
            return thresholds.boundary_for(month)[0]
        return judgment_boundary(general_value / 100)

    cutoff_value = int(readiness.cutoff_days)
    try:
        inputs = schedule_month_inputs(
            plan.at(target_level).process_months,
            process=process,
            months=months,
            general_target=general_target,
        )
        conditions = ScheduleConditions(
            units=units,
            days=days,
            cutoff_days=cutoff_value,
            earliest=schedule_view.earliest_day(start_month, cutoff_days=cutoff_value, today=today),
            deadline=schedule_view.deadline_day(deadline_month, cutoff_days=cutoff_value),
            concurrent=concurrent,
            margin=margin / 100,
            objective=objective,  # type: ignore[arg-type]
            aligned=aligned,
        )
        result = plan_modification_schedule(inputs, conditions)
    except (KeyError, ValueError) as exc:
        message = (
            markdown_safe_tildes(exc.args[0])
            if isinstance(exc, KeyError) and exc.args
            else bootstrap_error_message(exc)
        )
        header(None)
        failure = f"개조 일정을 찾지 못했습니다 — {message}"
        out[f"{view_name}/error"] = _error_block(failure)
        built.main_notes.append(_error_note(failure, text="개조 일정을 찾지 못했습니다"))
        return finish(built)

    labels = ScheduleLabels(process_label=process_label, general_percent=general_value)
    items = kpi_items(schedule_view, "render_schedule_kpis", result, labels)
    extras = tightest_kpi_extras(result, general_value=general_value, thresholds=thresholds)
    if extras:
        for item in items:
            if item.get("key") == TIGHTEST_KPI_ITEM:
                item.update(extras)
    out[f"{view_name}/kpis"] = {"items": items}
    lines = shortfall_lines(result)
    if lines:
        out[f"{view_name}/schedule.shortfall"] = {
            "title": ":material/warning: **다 넣지 못했습니다 — 대안**",
            "lines": list(lines),
        }
    figure = build_in_mode(theme, lambda: schedule_figure(result, labels))
    out[f"{view_name}/chart"] = figure_payload(figure, mode=theme, config=hover_chart_config())
    out[f"{view_name}/chart.frame"] = {
        "title": "월별 확보율 — 개조 전 · 뒤",
        "help": schedule_view.CHART_HELP,
        "min_width": chart_min_width_px(len(result.months)),
    }
    out[f"{view_name}/schedule.list"] = {
        "title": "개조 일정",
        "help": schedule_view.LIST_HELP,
        "lines": [
            batch_line(number, batch) for number, batch in enumerate(result.batches, start=1)
        ],
        "empty": None if result.batches else schedule_view.NO_BATCH_TEXT,
    }
    return finish(built)
