# Purpose: Static Capa 화면 값 묶음(덩이)을 세션 없이 지금 계산 함수로 짓는다.

"""Static Capa 창구 몫(`GET /api/v1/views/static-capa` — 부족 표 내려받기는 표 CSV 창구
`api/table_csv`).

화면이 그리는 덩이는 지문 등록표(`scripts/fp_registry.json`)의 id 그대로다 — 새 화면은 이 덩이를
그리기만 하고(결정 4), 지문 대조는 같은 덩이를 지금 앱 화면과 견준다. 그래서 「화면이 그린 값 = 견준
값」 이 된다.

계산은 지금 화면(`app_pages/static_capa.py`)이 부르는 함수 그대로다 — 판정 기준 · 확보율 칸 · 부족
표 · 결과 요약 · 제외 건수. 화면 파일은 import 하면 화면을 그려 부를 수 없어, 화면 쪽 규칙
셋(`_display_shortfalls` · `_monthly_peak` · `_bar_top`)과 글(빈 상자 글 · 머리 · 배지)은 여기 한
벌을 더 두고 `tests/test_web_static_capa.py` 가 화면 파일의 같은 함수 · 글과 묶는다(보일 값 떼기 —
아침 물음 m3 「ㄴ」 이 정해지면 한 벌로 합친다). ST-01 알림도 같은 까닭으로 `alert_uncounted_demand`
의 몸을 `alerts.state_note` 로 다시 짓고 시험이 묶는다.

계산 함수 import 는 함수 안에 둔다(`calc_entry` 머리말 — Streamlit 몫).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, Literal

from capa_simulation.api import cell_text
from capa_simulation.api.calc_entry import CalcSource

if TYPE_CHECKING:
    import pandas as pd

VIEW: Final = "static_capa"
TITLE: Final = "Static Capa"
# 화면 글 — `app_pages/static_capa.py` 와 같은 값(시험이 묶는다).
WARNING_EMPTY_TEXT: Final = "선택 기간에 경고 기준 미달 공정이 없습니다."
SECURE_EMPTY_TEXT: Final = "선택 기간에 경고 이상·확보 기준 미달 공정이 없습니다."
SHORTFALL_TABLE_MAX_HEIGHT_PX: Final = 560
SHORTFALL_TABLE_CONTENT_ROWS: Final = 16
EMPTY_DEMAND_MESSAGE: Final = "선택 범위에 소요대수 산출 기준이 없습니다."
THRESHOLD_CARD_LABEL: Final = "판정 기준"
THRESHOLD_CARD_ICON: Final = "rule"
ERROR_CODE: Final = "ST-20"
# 머리(아이콘 · 글 · 배지) — 화면 파일의 `st.markdown("#### :material/…: … :red-badge[…]")` 를 나눈
# 꼴.
HEADINGS: Final[Mapping[str, tuple[str, str, str, str]]] = {
    "warning": ("priority_high", "경고 기준 미달", "집중 관리", "red"),
    "secure": ("trending_up", "확보 기준 추가 확보", "계획 관리", "orange"),
}
# 칸: (프레임 열 이름 · 보이는 머리 · 꼴). 꼴은 cell_text 의 갈래다.
CellKind = Literal["text", "process", "percent", "fixed1", "integer"]
BASE_COLUMNS: Final[tuple[tuple[str, str, CellKind], ...]] = (
    ("년월", "년월", "text"),
    ("공정", "공정", "process"),
    ("확보율", "확보율", "percent"),
    ("가용대수", "가용대수", "fixed1"),
    ("소요대수", "소요대수", "fixed1"),
)
# 칸 폭 — 화면 파일 칸 설정의 `width`(공정만 large, 나머지 small). 새 화면은 Streamlit 표처럼
# 이 폭 비를 기준으로 표 폭을 채운다.
COLUMN_WIDTHS: Final[Mapping[str, Literal["small", "medium", "large"]]] = {"공정": "large"}
WARNING_COLUMNS: Final[tuple[tuple[str, str, CellKind], ...]] = (
    ("경고기준 필요대수", "경고까지 필요", "integer"),
    ("확보기준 추가대수", "확보까지 추가", "integer"),
    ("확보목표 총 필요대수", "총 추가 필요", "integer"),
)
SECURE_COLUMNS: Final[tuple[tuple[str, str, CellKind], ...]] = (
    ("확보기준 추가대수", "확보까지 추가", "integer"),
)


# --------------------------------------------------------------------------- 화면 쪽 규칙 한 벌
def display_shortfalls(data: pd.DataFrame, *, warning_section: bool) -> pd.DataFrame:
    """`app_pages/static_capa.py:_display_shortfalls` 와 같은 칸 고르기."""
    from capa_simulation.services.month_columns import month_label

    result = data.copy()
    result.insert(0, "년월", result["생산계획년월"].map(lambda value: month_label(int(value))))
    columns = [name for name, _label, _kind in BASE_COLUMNS]
    extra = WARNING_COLUMNS if warning_section else SECURE_COLUMNS
    columns.extend(name for name, _label, _kind in extra)
    return result[columns]


def worst_first(data: pd.DataFrame) -> pd.DataFrame:
    """경고 기준 미달 표의 처음 차례 — 모자란 대수(가용 − 소요) 큰 순(개편 views-15).

    static-worst-first (가) — 가장 모자란 줄이 첫 줄이고, 같으면 받은 차례(지금 앱 차례 년월 ·
    확보율 · 공정 — `build_securement_shortfall_tables`) 그대로다(안정 정렬). 표 덩이와 표 CSV
    프레임이 같은 차례를 받도록 둘을 짓기 전에 한 번 세운다. 기본 색인(0 ~ n-1)이면 새 차례로
    다시 매겨 지금처럼 색인을 싣지 않는다. 지금 앱 `services/securement_rate.py` 는 그대로다."""
    import pandas as pd

    if data.empty:
        return data
    gap = pd.to_numeric(data["가용대수"], errors="coerce") - pd.to_numeric(
        data["소요대수"], errors="coerce"
    )
    positions = gap.reset_index(drop=True).sort_values(kind="stable", na_position="last").index
    ordered = data.iloc[list(positions)]
    default = isinstance(data.index, pd.RangeIndex) and data.index.equals(pd.RangeIndex(len(data)))
    return ordered.reset_index(drop=True) if default else ordered


def monthly_peak(data: pd.DataFrame, value_column: str) -> int:
    """`_monthly_peak` 와 같다 — 달마다 더한 값의 최댓값(빈 표는 0)."""
    if data.empty:
        return 0
    monthly_sum = data.groupby("생산계획년월", sort=False)[value_column].sum()
    return int(monthly_sum.max())


def bar_top(rates: pd.Series, *, secure_threshold: float) -> float:
    """`_bar_top` 와 같다 — 기본 확보 기준과 이 표 확보율 최댓값 가운데 큰 쪽."""
    import numpy as np
    import pandas as pd

    values = pd.to_numeric(rates, errors="coerce").astype("float64")
    finite = values[np.isfinite(values)]
    return secure_threshold if finite.empty else max(secure_threshold, float(finite.max()))


# --------------------------------------------------------------------------- 덩이 짓기
def _cell(value: Any, kind: CellKind, label_of: Callable[[Any], str]) -> dict[str, Any]:
    import pandas as pd

    if kind == "text":
        return {"value": value, "text": "" if value is None else str(value)}
    if kind == "process":
        return {"value": value, "text": str(label_of(value))}
    raw = None if value is None or (not isinstance(value, str) and pd.isna(value)) else value
    number = None if raw is None else float(raw)
    if kind == "percent":
        text = cell_text.percent(number)
    elif kind == "fixed1":
        text = cell_text.fixed_unit(number, 1, "대")
    else:
        text = cell_text.integer_unit(number, "대")
    if number is not None and number.is_integer():
        return {"value": int(number), "text": text}
    return {"value": number, "text": text}


def shortfall_table(
    data: pd.DataFrame,
    *,
    warning_section: bool,
    label_of: Callable[[Any], str],
    secure_threshold: float,
    thresholds: Any = None,
) -> dict[str, Any]:
    """부족 표 덩이 — 칸마다 {원래 값, 보일 글}. 막대 끝 · 높이 규칙도 싣는다.

    `thresholds`(판정 기준)를 주면 막대 뒤 판정 세 구간 띠의 경계를 줄마다 싣는다(개편 views-32 —
    `bar.bands` = 줄마다 [경고 경계, 확보 경계], 그 달 `boundary_for` — 판정 한 길 views-22).
    화면은 자리만 놓는다(경계 너머가 확보 · 사이가 경고 · 아래가 부족, 확보 경계에 표지).
    줄마다 갈 곳(`links` — 원본 공정 · 년월)도 싣는다(개편 views-23 — 줄을 누르면 공정 Capa 상세가
    그 공정 · 그 달로, 표 지문은 칸 · 줄 · 머리만 봄)."""
    displayed = display_shortfalls(data, warning_section=warning_section)
    spec = BASE_COLUMNS + (WARNING_COLUMNS if warning_section else SECURE_COLUMNS)
    rows = [
        [
            _cell(value, kind, label_of)
            for value, (_name, _label, kind) in zip(record, spec, strict=True)
        ]
        for record in displayed.itertuples(index=False, name=None)
    ]
    bar: dict[str, Any] = {
        "column": "확보율",
        "min": 0.0,
        "max": bar_top(displayed["확보율"], secure_threshold=secure_threshold),
        "tone": "shortage" if warning_section else "warning",
    }
    if thresholds is not None:
        bar["bands"] = [
            [round(warning, 6), round(secure, 6)]
            for secure, warning in (
                thresholds.boundary_for(int(month)) for month in data["생산계획년월"].tolist()
            )
        ]
    links = [
        {"process": str(process), "month": int(month)}
        for process, month in zip(data["공정"].tolist(), data["생산계획년월"].tolist(), strict=True)
    ]
    return {
        "columns": [
            {
                "name": name,
                "label": label,
                "kind": kind,
                "align": "left" if kind in ("text", "process") else "right",
                "width": COLUMN_WIDTHS.get(name, "small"),
            }
            for name, label, kind in spec
        ],
        "rows": rows,
        "links": links,
        "bar": bar,
        "height": (
            "content"
            if len(displayed) <= SHORTFALL_TABLE_CONTENT_ROWS
            else SHORTFALL_TABLE_MAX_HEIGHT_PX
        ),
    }


def _heading(section: str) -> dict[str, Any]:
    icon, text, badge, color = HEADINGS[section]
    return {
        "items": [f"{text} {badge}"],
        "icon": icon,
        "text": text,
        "badge": {"text": badge, "color": color},
    }


def _metric(label: str, value: str, tone: str | None) -> dict[str, Any]:
    item: dict[str, Any] = {"label": label, "value": value}
    if tone is not None:
        item["tone"] = tone
    return item


def _shortage_tone(count: int) -> str:
    """`status_metric.shortage_tone` 와 같다 — 0 이면 평상, 1 건이라도 있으면 경고."""
    return "attention" if count > 0 else "neutral"


def warning_metrics(frame: pd.DataFrame) -> list[dict[str, Any]]:
    rows = len(frame)
    processes = int(frame["공정"].nunique())
    return [
        _metric("미달 공정·월", f"{rows:,}건", "critical" if rows else "neutral"),
        _metric("미달 공정", f"{processes:,}개", _shortage_tone(processes)),
        _metric("월 최대 경고 필요", f"{monthly_peak(frame, '경고기준 필요대수'):,}대", None),
        _metric("월 최대 확보 총 필요", f"{monthly_peak(frame, '확보목표 총 필요대수'):,}대", None),
    ]


def secure_metrics(frame: pd.DataFrame) -> list[dict[str, Any]]:
    rows = len(frame)
    processes = int(frame["공정"].nunique())
    return [
        _metric("추가 확보 공정·월", f"{rows:,}건", _shortage_tone(rows)),
        _metric("추가 확보 공정", f"{processes:,}개", _shortage_tone(processes)),
        _metric("월 최대 추가 필요", f"{monthly_peak(frame, '확보기준 추가대수'):,}대", None),
    ]


@dataclass(frozen=True)
class PeriodScope:
    """상태 알림 지문 범위 — `state_alerts.simulation_scope` 와 같은 꼴(이름표는 입구 값)."""

    scope: dict[str, object]
    label: str


def period_scope(source: CalcSource, start: int, end: int) -> PeriodScope:
    from capa_simulation.components.state_alerts import UNSAVED_LABEL
    from capa_simulation.scenario_state import is_pristine_content_token
    from capa_simulation.services.month_columns import month_label

    token = source.content_token
    parts = [f"{source.scenario_name} · r{source.revision_no}"]
    if not is_pristine_content_token(token):
        parts.append(UNSAVED_LABEL)
    parts.append(f"{month_label(start)}–{month_label(end)}")
    return PeriodScope({"token": token, "period": [start, end]}, " · ".join(parts))


def uncounted_demand_note(
    counts: Any, *, scope: PeriodScope, lists: Sequence[Any], href: str = VIEW
) -> dict[str, Any]:
    """`required_exclusion_notice.alert_uncounted_demand(code="ST-01")` 와 같은 알림(안 그림)."""
    from capa_simulation import alerts
    from capa_simulation.components.required_exclusion_notice import (
        PERIOD_SCOPE,
        REQUIRED_LIST_NOTE_ON_PAGE,
        REQUIRED_LIST_NOTE_THIS_ROW,
        REQUIRED_LIST_PLACE,
        plan_side_counts,
        required_exclusion_message,
    )
    from capa_simulation.components.state_alerts import ALARM_ROW_PLACE

    plan = plan_side_counts(counts)
    carried = bool(lists) and all(item.table is not None for item in lists)
    message = required_exclusion_message(
        plan,
        scope=PERIOD_SCOPE,
        list_note=REQUIRED_LIST_NOTE_THIS_ROW if carried else REQUIRED_LIST_NOTE_ON_PAGE,
    )
    total = plan.excluded_plans + plan.blank_plans + plan.unrouted_loads
    place = ALARM_ROW_PLACE if carried else REQUIRED_LIST_PLACE
    note = alerts.state_note(
        "ST-01",
        scope=scope.scope,
        content=[plan.excluded_plans, plan.blank_plans, plan.unrouted_loads, plan.excluded_routes],
        active=bool(message),
        text=(
            f"소요대수에 안 든 계획 수요 {total:,}건({PERIOD_SCOPE}) — 목록: {place}"
            if message
            else None
        ),
        full=alerts.plain_text(message) if message else None,
        scope_label=scope.label,
        tables=[item.table for item in lists],
        pageless=True,
    )
    note["page"], note["href"] = TITLE, href
    return dict(note)


def process_labels(database: str) -> Any:
    """공정 표시명 — `process_labels.get_process_labels` 와 같은 저하 규칙(DB 경로는 드러냄)."""
    from capa_simulation.components.process_labels import ProcessLabels, process_labels_from_rules
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
    from capa_simulation.persistence.cache import load_global_process_rename

    try:
        profile = load_global_process_rename(database)
    except BOOTSTRAP_ERRORS:
        return ProcessLabels()
    return process_labels_from_rules(profile.rules, profile.version)


@dataclass(frozen=True)
class Computed:
    """한 번의 계산 결과 — 덩이와 CSV 가 함께 쓴다."""

    start: int
    end: int
    thresholds: Any
    warning: pd.DataFrame | None
    secure: pd.DataFrame | None
    counts: Any
    lists: tuple[Any, ...]
    labels: Any
    error: str | None = None
    stage: str | None = None
    alert: dict[str, Any] | None = None


def compute(source: CalcSource, selected: tuple[int, int]) -> Computed:
    """지금 화면과 같은 차례로 계산한다. 멈추면 `error` 에 글 · `alert` 에 ST-20 사건 알림.

    멈춤 갈래도 화면 파일과 같다 — 조회기간에 소요대수가 없으면 「데이터 없음」, 대당 Capa ·
    소요대수 계산 자체가 멈추면(`check_scenario_capacity` 의 ValueError) 「계산 멈춤」, 계산은
    섰는데 확보율 · 요약 단계에서 난 오류면 「✓ 적용」 을 그대로 둔다. 알림 글은 지금 함수
    (`calculation_stop_notice` · `bootstrap_error_message` · `data_error_note`)가 짓는다.
    """
    from capa_simulation.components.data_error_mark import data_error_note
    from capa_simulation.page_bootstrap import (
        BOOTSTRAP_ERRORS,
        bootstrap_error_message,
        calculation_stop_notice,
    )
    from capa_simulation.persistence.cache import (
        load_global_route_load_exceptions,
        load_global_securement_threshold,
    )
    from capa_simulation.scenario_state import is_pristine_content_token, scenario_month_table
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.month_filter import available_month_range
    from capa_simulation.services.required_equipment import count_required_exclusions
    from capa_simulation.services.securement_rate import build_securement_shortfall_tables
    from capa_simulation.services.simulation_cache import (
        check_scenario_capacity,
        get_prepared_display_order,
        get_scenario_result_summary,
        get_scenario_securement_rate,
        scenario_cache_key,
    )

    database = source.database
    labels = process_labels(database)
    try:
        thresholds = load_global_securement_threshold(database).thresholds
    except BOOTSTRAP_ERRORS as exc:
        # 화면 파일과 같다 — 판정 기준을 못 읽으면 카드도 계산도 없이 ST-20 「데이터 Error」 로
        # 멈춘다(`render_data_error(bootstrap_error_message(exc), code="ST-20"); st.stop()`).
        message = bootstrap_error_message(exc)
        note = data_error_note(message, code=ERROR_CODE)
        if "page" not in note or not note.get("page"):
            note["page"], note["href"] = TITLE, VIEW
        return Computed(0, 0, None, None, None, None, (), labels, message, "threshold", dict(note))
    active = source.active
    tables = active["tables"]
    references = dict(source.reference_tables)
    stage = "unavailable"
    start = end = 0
    try:
        source_start, source_end = available_month_range(tables["RQ_REQB"], "RQ_REQB")
        start, end = max(selected[0], source_start), min(selected[1], source_end)
        if start > end:
            raise ValueError(
                f"{EMPTY_DEMAND_MESSAGE} (데이터 범위 {month_label(source_start)}–"
                f"{month_label(source_end)})"
            )
        stage = "applied"
        route = load_global_route_load_exceptions(database)
        key = scenario_cache_key(
            source.reference_version, active, start, end, route_exceptions=route.declaration
        )
        try:
            rate = get_scenario_securement_rate(
                key,
                _scenario_tables=tables,
                _reference_tables=references,
                _available_equipment=scenario_month_table(active, "RQ_EQP_AVBL", start, end),  # type: ignore[arg-type]
            )
        except BOOTSTRAP_ERRORS:
            # 계산 자체가 멈춘 것이면 그 오류를 「계산 멈춤」 과 함께, 아니면 이 오류를 그대로.
            try:
                check_scenario_capacity(key, _scenario_tables=tables, _reference_tables=references)
            except ValueError:
                stage = "stopped"
                raise
            raise
        warning, secure = build_securement_shortfall_tables(rate, thresholds=thresholds)
        summary = get_scenario_result_summary(
            key, _scenario_tables=tables, _reference_tables=references
        )
        counts = count_required_exclusions(
            summary.load_exclusions, summary.unrouted_loads, summary.required_exclusions
        )
        from capa_simulation.components.required_exclusion_notice import plan_exclusion_lists

        lists = plan_exclusion_lists(
            summary.load_exclusions,
            summary.unrouted_loads,
            display_order=get_prepared_display_order(source.reference_tables["RQ_DISPLAY_ORDER"]),
            labels=labels,
            file_suffix=f"{start}_{end}",
            # 고침 꼬리는 세션 칸이 아니라 계산 대상으로 — 저장된 리비전 그대로면 꼬리 없음, 편집본
            # (내용 토큰이 저장 판이 아님)이면 `_unsaved`(세션 칸은 프로세스 공용 모의 칸이다 — D5).
            unsaved=not is_pristine_content_token(source.content_token),
        )
    except BOOTSTRAP_ERRORS as exc:
        stop = calculation_stop_notice(exc, labels=labels)
        message = bootstrap_error_message(exc, labels=labels) if stop is None else stop.message
        note = data_error_note(
            message,
            code=ERROR_CODE,
            text=None if stop is None else stop.text,
            goto=None if stop is None else stop.goto,
        )
        if "page" not in note or not note.get("page"):
            note["page"], note["href"] = TITLE, VIEW
        return Computed(
            start, end, thresholds, None, None, None, (), labels, message, stage, dict(note)
        )
    return Computed(start, end, thresholds, warning, secure, counts, tuple(lists), labels)


def blocks(source: CalcSource, done: Computed, selected: tuple[int, int]) -> dict[str, Any]:
    """화면 덩이(등록표 id → 자료). 서지 않는 덩이는 키를 두지 않는다(등록표 `contract.absent`)."""
    from capa_simulation.api.shell_status import conditions
    from capa_simulation.api.table_csv import offer
    from capa_simulation.services.securement_threshold import securement_threshold_caption

    out: dict[str, Any] = {f"{VIEW}/title": {"items": [TITLE]}}
    if done.error is None or done.stage == "applied":
        period = ("applied", done.start, done.end)
    elif done.stage == "threshold":
        period = ("selected", *selected)  # 유효 기간을 풀기 전에 멈췄다 — 고른 값 그대로
    else:
        period = (done.stage or "stopped", *selected)
    out[f"{VIEW}/conditions"] = conditions(source, selected, period=period)  # type: ignore[arg-type]
    if done.thresholds is None:
        # 판정 기준을 못 읽은 날 — 카드 없이 마크와 ST-20 알림만(화면 파일이 카드를 꽂기 전에 멈춤).
        out[f"{VIEW}/error"] = _error_block(done)
        out[f"{VIEW}/alerts"] = {"items": [done.alert] if done.alert else []}
        return out
    # 멈춘 날의 카드는 지금 화면처럼 기간 없이(0, 0 — 월별 예외를 세지 않음) 기준 값만.
    caption_start, caption_end = (done.start, done.end) if done.error is None else (0, 0)
    caption = securement_threshold_caption(
        done.thresholds, start_month=caption_start, end_month=caption_end, with_warning=True
    )
    out[f"{VIEW}/card.threshold"] = {
        "items": [THRESHOLD_CARD_LABEL, caption],
        "icon": THRESHOLD_CARD_ICON,
    }
    if done.error is not None:
        out[f"{VIEW}/error"] = _error_block(done)
        out[f"{VIEW}/alerts"] = {"items": [done.alert] if done.alert else []}
        return out
    assert done.warning is not None and done.secure is not None
    label_of = done.labels.format_func()
    secure_threshold = float(done.thresholds.default_secure)
    scope = period_scope(source, done.start, done.end)
    out[f"{VIEW}/alerts"] = {
        "items": [uncounted_demand_note(done.counts, scope=scope, lists=done.lists)]
    }
    for section, frame, metrics, empty in (
        ("warning", done.warning, warning_metrics(done.warning), WARNING_EMPTY_TEXT),
        ("secure", done.secure, secure_metrics(done.secure), SECURE_EMPTY_TEXT),
    ):
        out[f"{VIEW}/{section}.heading"] = _heading(section)
        out[f"{VIEW}/{section}.metrics"] = {"items": metrics}
        if frame.empty:
            out[f"{VIEW}/{section}.empty"] = {"items": [empty]}
        else:
            # 경고 기준 미달 표만 처음 차례를 모자란 대수 큰 순으로(개편 views-15) — 덩이 · CSV
            # 프레임이 같은 차례를 받는다(화면 정렬 차례로 잇는 CSV 가 줄 번호로 맞춤).
            if section == "warning":
                frame = worst_first(frame)
            # 표 도구 막대 CSV — 지금 앱이 `st.dataframe` 에 넘기는 칸 고른 프레임(원본
            # 공정 · 원값)을 표 CSV 창구에 건넨다. 화면 정렬 차례를 따르는 내려받기는
            # 그 창구가 짓는다(B21).
            out[f"{VIEW}/{section}.table"] = offer(
                shortfall_table(
                    frame,
                    warning_section=section == "warning",
                    label_of=label_of,
                    secure_threshold=secure_threshold,
                    thresholds=done.thresholds,
                ),
                display_shortfalls(frame, warning_section=section == "warning"),
            )
    return out


def no_revision_blocks(database: str, selected: tuple[int, int]) -> dict[str, Any]:
    """불러온 리비전이 없는 장면(공식버전 없음) — 지금 화면과 같은 차례 · 같은 글(결정 9).

    화면 파일은 판정 기준을 먼저 읽어 카드를 꽂고(못 읽으면 ST-20 으로 멈춤 — `compute` 와 같다),
    `load_page_context` 가 `NoActiveRevision` 으로 멈추면 카드는 기간 없이(0, 0), 자리에는 빈 상태
    회색 줄(「공식버전 없음」 등 — `empty_state`), 알림은 `data_error_note` 가 고른 상태 알림
    `SC-01` 이다. 조건 줄은 「올라온 리비전 없음」 · 조회기간은 고른 값 그대로(「선택 · …」)."""
    from capa_simulation.api.shell_status import conditions
    from capa_simulation.components.data_error_mark import data_error_note
    from capa_simulation.io.reference_cache import NO_OFFICIAL_MESSAGE, NoActiveRevision
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.cache import load_global_securement_threshold
    from capa_simulation.services.securement_threshold import securement_threshold_caption

    labels = process_labels(database)
    out: dict[str, Any] = {f"{VIEW}/title": {"items": [TITLE]}}
    out[f"{VIEW}/conditions"] = conditions(None, selected, period=("selected", *selected))
    try:
        thresholds = load_global_securement_threshold(database).thresholds
    except BOOTSTRAP_ERRORS as exc:
        message = bootstrap_error_message(exc)
        stopped = Computed(0, 0, None, None, None, None, (), labels, message, "threshold")
        out[f"{VIEW}/error"] = _error_block(stopped)
        out[f"{VIEW}/alerts"] = {"items": [dict(data_error_note(message, code=ERROR_CODE))]}
        return out
    caption = securement_threshold_caption(
        thresholds, start_month=0, end_month=0, with_warning=True
    )
    out[f"{VIEW}/card.threshold"] = {
        "items": [THRESHOLD_CARD_LABEL, caption],
        "icon": THRESHOLD_CARD_ICON,
    }
    message = bootstrap_error_message(NoActiveRevision(NO_OFFICIAL_MESSAGE), labels=labels)
    stopped = Computed(0, 0, thresholds, None, None, None, (), labels, message, "no_revision")
    out[f"{VIEW}/error"] = _error_block(stopped)
    out[f"{VIEW}/alerts"] = {"items": [dict(data_error_note(message, code=ERROR_CODE))]}
    return out


def _error_block(done: Computed) -> dict[str, Any]:
    """자리에는 「데이터 Error」 마크(빈 상태 글이면 회색 한 줄)만 서고 글은 ST-20 알림으로만
    간다(`data_error_mark.place_html` 과 같다)."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.page_bootstrap import empty_state

    state = empty_state(done.error or "")
    return {
        "code": ERROR_CODE,
        "message": done.error,
        "stage": done.stage,
        "mark": None if state is not None else MARK_LABEL,
        "next": None if state is not None else MARK_NEXT,
        "line": None if state is None else state.line,
    }
