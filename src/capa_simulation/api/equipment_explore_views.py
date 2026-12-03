# Purpose: 가용설비 Summary › Main 「Qual 일정」 · 「단계 전환」 덩이를 지금 탐색기 함수로 짓는다.

"""Summary › Main 볼 내용 둘 — 「Qual 일정」(호기 목록 · Qual상태 분포)과 「단계 전환」
(단계별 건수 · 전환 일정 목록). 지금 `equipment_explorer._render_result` 의 두 갈래와
`_transitions` 를 그대로 옮긴다.

- **고르는 값**: 질의 `question`(볼 내용 — 이 둘일 때만 이 모듈이 짓는다) · `as_of`(기준일 —
  지금 `AS_OF_KEY`, 비우면 업무 오늘) · 단계 전환 거름 `stages`(JSON 목록) · `schedule`(전체 ·
  완료 · 예정) · `confirmations`(JSON 목록). 「보기」 · 「표현」 은 화면 값이다 — 서버는 한 볼
  내용의 두 보기 · 두 표현을 함께 내고 화면이 고른 것만 그린다(값은 같은 집계).
- **덩이**(`@Summary/qual.*` · `@Summary/transition.*`): 제목은 지금 마크다운 글 그대로, 표는
  지금 `st.dataframe` 에 넘기는 프레임(공정 칸만 표시명 — `ProcessLabels.frame`), 지표는 지금
  `st.metric` 다섯, 그림은 지금 Altair 막대와 같은 그림의 Vega-Lite 명세
  (`vega_charts.altair_payload` — 끝 검토 R7 (가)). 그림 짓기만 다시 쓰고(`qual_chart` ·
  `transition_chart` — 지금 화면 함수는 그리기까지 한 몸이다), 거르기 · 집계 · 지분은 지금
  함수(`get_equipment_status_as_of` · `static_unit_shares` · `get_milestone_transition_events` ·
  `unit_transitions` · `_with_parent`)를 그대로 부른다.
- **조건 카드 재료**: 기준일 칸(값 · 범위 — 지금 `date_panel.date_field` 의 범위 규칙)과 단계
  전환 거름 칸 셋의 선택지. 걸린 조건 줄의 뒤 셋(전환단계 · Qual상태 · 일정상태)도 여기서 짓는다.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import date
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.figures import Mode
    from capa_simulation.components.process_labels import ProcessLabels

QUAL: Final = "Qual 일정"
TRANSITION: Final = "단계 전환"
QUESTIONS: Final = (QUAL, TRANSITION)
# 지금 `equipment_explorer` 의 보기 이름(`QUAL_STATUS_VIEW` = 「Qual상태 분포」).
QUAL_VIEWS: Final = ("호기 목록", "Qual상태 분포")
TRANSITION_VIEWS: Final = ("단계별 건수", "전환 일정 목록")
SCHEDULES: Final = ("전체", "완료", "예정")
TRANSITION_EMPTY_TEXT: Final = "조건에 맞는 설비 단계 전환 일정이 없습니다."
# 단계 전환 Altair 막대 높이(`_transitions` 의 `.properties(height=240)`).
TRANSITION_HEIGHT_PX: Final = 240
# 높이를 주지 않은 `st.dataframe` 의 높이 — 줄이 열 개를 넘으면 표 상자가 이 높이에서 멈추고
# 안에서 민다(지금 앱 머리 없는 Chrome 실측 350px · 넷 157 · 일곱 250 — 샘플 관측). 열 줄까지는
# 줄 수만큼이다.
TABLE_CONTENT_ROWS: Final = 10
TABLE_MAX_HEIGHT_PX: Final = 350


class ExploreError(Exception):
    """질의 값이 꼴에 맞지 않을 때 — 부르는 창구가 422 로 낸다."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def question_of(query: Mapping[str, str]) -> str | None:
    """질의의 볼 내용이 이 모듈 몫이면 그 이름, 아니면 None(가용대수 · 다른 갈래 몫)."""
    asked = query.get("question") or ""
    return asked if asked in QUESTIONS else None


def as_of_day(query: Mapping[str, str], today: date) -> date:
    """기준일 — 질의 `as_of`(YYYY-MM-DD), 비우면 오늘(지금 `date_field` 의 처음 값)."""
    raw = query.get("as_of")
    if not raw:
        return today
    try:
        return date.fromisoformat(raw)
    except ValueError as error:
        raise ExploreError("bad_day", f"없는 날입니다: {raw}") from error


def _listed(query: Mapping[str, str], name: str, allowed: Sequence[str]) -> tuple[str, ...]:
    raw = query.get(name)
    if not raw:
        return ()
    try:
        value = json.loads(raw)
    except ValueError as error:
        raise ExploreError("bad_filter", "거름 값이 JSON 목록이 아닙니다.") from error
    if not isinstance(value, list):
        raise ExploreError("bad_filter", "거름 값이 JSON 목록이 아닙니다.")
    # 고를 수 없는 값은 버린다(지금 multiselect 는 선택지 밖 값을 세션에 두지 않는다).
    return tuple(str(item) for item in value if str(item) in allowed)


def transition_picks(query: Mapping[str, str]) -> tuple[tuple[str, ...], str, tuple[str, ...]]:
    """단계 전환 거름 셋 — (전환단계, 일정상태, Qual상태). 지금 카드 위젯의 값 꼴 그대로."""
    from capa_simulation.services.equipment_contract import QUAL_CONFIRMATION_STATUSES

    stages = _listed(query, "stages", _stages())
    schedule = query.get("schedule") or SCHEDULES[0]
    if schedule not in SCHEDULES:
        raise ExploreError("bad_filter", f"없는 일정상태입니다: {schedule}")
    confirmations = _listed(query, "confirmations", QUAL_CONFIRMATION_STATUSES)
    return stages, schedule, confirmations


def _stages() -> tuple[str, ...]:
    from capa_simulation.components.equipment_explorer import TRANSITION_STAGES

    return tuple(TRANSITION_STAGES)


def card_parts(query: Mapping[str, str], today: date, as_of: date) -> dict[str, Any]:
    """조건 카드 덧 재료 — 기준일 칸(값 · 처음 값 · 고를 수 있는 범위)과 단계 전환 거름 칸
    선택지."""
    from capa_simulation.components.date_panel import _limits
    from capa_simulation.services.equipment_contract import (
        QUAL_CONFIRMATION_STATUSES,
        QUAL_STATUS_COLUMN,
    )

    low, high = _limits((as_of,), None, None, today)
    stages, schedule, confirmations = transition_picks(query)
    return {
        "as_of": {
            "label": "기준일",
            "value": as_of.isoformat(),
            "default": today.isoformat(),
            "min": low.isoformat(),
            "max": high.isoformat(),
        },
        "transition": {
            "fields": [
                {"name": "stages", "label": "전환단계", "options": list(_stages())},
                {"name": "schedule", "label": "일정상태", "options": list(SCHEDULES)},
                {
                    "name": "confirmations",
                    "label": QUAL_STATUS_COLUMN,
                    "options": list(QUAL_CONFIRMATION_STATUSES),
                },
            ],
            "picked": {
                "stages": list(stages),
                "schedule": schedule,
                "confirmations": list(confirmations),
            },
        },
    }


def transition_filter_items(query: Mapping[str, str]) -> list[str]:
    """걸린 조건 줄의 단계 전환 몫 — 지금 차례(전환단계 · Qual상태 · 일정상태), 맨 글."""
    from capa_simulation.services.equipment_contract import QUAL_STATUS_COLUMN

    stages, schedule, confirmations = transition_picks(query)
    items = [
        f"{name}: {', '.join(values)}"
        for name, values in (("전환단계", stages), (QUAL_STATUS_COLUMN, confirmations))
        if values
    ]
    if schedule != SCHEDULES[0]:
        items.append(f"일정상태: {schedule}")
    return items


# --------------------------------------------------------------------------- 표 꼴
def _table(
    frame: pd.DataFrame,
    *,
    labels: Mapping[str, str] | None = None,
    pinned: Sequence[str] = (),
    hidden: Sequence[str] = (),
) -> dict[str, Any]:
    """지금 `_table` 꼴 — 날짜 칸은 YYYY-MM-DD 글(`frame_table` 칸 글 — 지금
    `DateColumn(format="YYYY-MM-DD")`), 빈 칸은 빈 글(`placeholder=""`). `pinned` 칸은 가로로 밀어도
    왼쪽에 붙는다(지금 `pinned=True`). 높이는 지금 기본 높이(`TABLE_MAX_HEIGHT_PX` — 열 줄
    넘으면). `hidden` 칸은 자료에 두되 화면이 그리지 않는다(지금 `column_config={칸: None}`)."""
    from capa_simulation.api.available_equipment_view import frame_table

    table = frame_table(frame, labels=labels)
    for column in table["columns"]:
        if column["name"] in pinned:
            column["pinned"] = True
        if column["name"] in hidden:
            column["hidden"] = True
    if len(frame) > TABLE_CONTENT_ROWS:
        table["height"] = TABLE_MAX_HEIGHT_PX
    return table


# --------------------------------------------------------------------------- Qual 일정
def qual_chart(counts: pd.DataFrame) -> Any:
    """Qual상태 분포 막대 — 지금 `equipment_explorer._count_chart(counts, "Qual상태",
    QUAL_CONFIRMATION_COLORS)` 그대로(가로 막대 · 오른쪽 끝 둥근 모서리 · 범례 없음 · 높이
    max(160, 칸 수 × 30)). 토큰 색은 부르는 테마로 읽는다."""
    import altair as alt

    from capa_simulation.design import tokens
    from capa_simulation.services.equipment_contract import QUAL_STATUS_COLUMN

    column = QUAL_STATUS_COLUMN
    colors = tokens.QUAL_CONFIRMATION_COLORS
    return (
        alt.Chart(counts)
        .mark_bar(cornerRadiusTopRight=3, cornerRadiusBottomRight=3)
        .encode(
            y=alt.Y(f"{column}:N", sort=list(colors), title=None),
            x=alt.X("설비대수:Q", title="설비 (대)", axis=alt.Axis(tickMinStep=1)),
            color=alt.Color(
                f"{column}:N",
                scale=alt.Scale(domain=list(colors), range=list(colors.values())),
                legend=None,
            ),
            tooltip=[f"{column}:N", alt.Tooltip("설비대수:Q", format=",.2~f")],
        )
        .properties(height=max(160, len(colors) * 30))
    )


def qual_counts(status: pd.DataFrame, shares: pd.Series) -> pd.DataFrame:
    """Qual상태별 설비 대수 — 지금 `_render_result` 의 `counts`(고정 지분 합 · 네 상태 차례 ·
    반올림)."""
    from capa_simulation.services.equipment_contract import (
        QUAL_CONFIRMATION_STATUSES,
        QUAL_STATUS_COLUMN,
    )
    from capa_simulation.services.equipment_units import UNIT_COUNT_DECIMALS

    return (
        shares.groupby(status[QUAL_STATUS_COLUMN])
        .sum()
        .reindex(QUAL_CONFIRMATION_STATUSES, fill_value=0.0)
        .round(UNIT_COUNT_DECIMALS)
        .rename_axis(QUAL_STATUS_COLUMN)
        .rename("설비대수")
        .reset_index()
    )


def qual_blocks(
    prefix: str,
    filtered: pd.DataFrame,
    downtime: pd.DataFrame,
    *,
    as_of: date,
    labels: ProcessLabels,
    mode: Mode,
) -> dict[str, Any]:
    """「Qual 일정」 — 제목 · 호기 목록 표 · Qual상태 분포(표 · 그림). 지금 `_render_result` 의
    그 갈래."""
    from capa_simulation.api import figures, vega_charts
    from capa_simulation.components.equipment_explorer import PROCESS_COLUMN, _with_parent
    from capa_simulation.services.equipment_contract import (
        EQUIPMENT_ID_COLUMN,
        QUAL_STATUS_COLUMN,
    )
    from capa_simulation.services.equipment_units import UNIT_KEY_COLUMN, static_unit_shares
    from capa_simulation.services.simulation_cache import get_equipment_status_as_of

    status = get_equipment_status_as_of(filtered, downtime, as_of=as_of)
    # Qual 은 보유와 상관없는 계획이라 고정 지분(1 ÷ 모듈 수)을 쓰고, Qual일정이 빈 형제까지 넣어
    # **거르기 전에** 매긴다(지금 화면 그대로).
    shares = static_unit_shares(status[UNIT_KEY_COLUMN])
    status = status.loc[status["Qual일정"].notna()].copy()
    shares = shares.loc[status.index]
    columns = _with_parent(
        [EQUIPMENT_ID_COLUMN, PROCESS_COLUMN, "Qual일정", QUAL_STATUS_COLUMN, "상태"], status
    )
    listed = labels.frame(status.sort_values(["Qual일정", EQUIPMENT_ID_COLUMN]), PROCESS_COLUMN)
    counts = qual_counts(status, shares)
    chart = figures.build_in_mode(mode, lambda: qual_chart(counts))
    return {
        f"{prefix}/qual.heading": {"items": [f"#### Qual 일정 · {as_of:%Y-%m-%d}"]},
        f"{prefix}/qual.table": _table(listed.loc[:, columns]),
        f"{prefix}/qual.counts": _table(counts),
        f"{prefix}/qual.figure": vega_charts.altair_payload(chart, mode=mode),
    }


# --------------------------------------------------------------------------- 단계 전환
def transition_chart(summary: pd.DataFrame) -> Any:
    """단계별 건수 막대 — 지금 `equipment_explorer._transitions` 의 Altair 그림 그대로(완료 ·
    예정 쌓기 · 막대 70px · 넓음 등급 반경 · 범례 위 · 높이 240). 토큰 색은 부르는 테마로 읽는다."""
    import altair as alt

    from capa_simulation.components.equipment_explorer import (
        _TRANSITION_BAR_SIZE_PX,
        TRANSITION_STAGES,
    )
    from capa_simulation.design import tokens

    return (
        alt.Chart(summary)
        .mark_bar(
            size=_TRANSITION_BAR_SIZE_PX,
            cornerRadiusTopLeft=tokens.BAR_CORNER_RADIUS_WIDE_PX,
            cornerRadiusTopRight=tokens.BAR_CORNER_RADIUS_WIDE_PX,
        )
        .encode(
            x=alt.X(
                "전환단계:N",
                sort=list(TRANSITION_STAGES),
                axis=alt.Axis(title=None, labelAngle=0, labelFontSize=12),
            ),
            y=alt.Y("전환건수:Q", axis=alt.Axis(title=None, tickMinStep=1)),
            color=alt.Color(
                "일정상태:N",
                scale=alt.Scale(
                    domain=["완료", "예정"],
                    range=[tokens.SCHEDULE_DONE, tokens.SCHEDULE_PLANNED],
                ),
                legend=alt.Legend(title=None, orient="top"),
            ),
            tooltip=["전환단계:N", "일정상태:N", "전환건수:Q"],
        )
        .properties(height=TRANSITION_HEIGHT_PX)
    )


def filtered_events(
    filtered: pd.DataFrame,
    *,
    start: date,
    end: date,
    as_of: date,
    stages: Sequence[str],
    schedule: str,
    confirmations: Sequence[str],
) -> pd.DataFrame:
    """지금 `_transitions` 의 거르기 — 캐시된 전환 일정에서 전환단계 · 일정상태 · Qual상태
    차례로."""
    from capa_simulation.services.equipment_contract import QUAL_STATUS_COLUMN
    from capa_simulation.services.simulation_cache import get_milestone_transition_events

    events = get_milestone_transition_events(filtered, start_date=start, end_date=end, as_of=as_of)
    if stages and not events.empty:
        events = events.loc[events["전환단계"].isin(stages)]
    if schedule != SCHEDULES[0] and not events.empty:
        events = events.loc[events["일정상태"].eq(schedule)]
    if confirmations and not events.empty:
        events = events.loc[
            events["전환단계"].eq("Qual") & events[QUAL_STATUS_COLUMN].isin(confirmations)
        ]
    return events


def transition_metrics(unit_events: pd.DataFrame) -> list[dict[str, str]]:
    """지금 `metric_row` 안 `st.metric` 다섯 — (이름, 값) 그대로."""
    from capa_simulation.services.equipment_units import UNIT_KEY_COLUMN

    return [
        {"label": "전환 일정", "value": f"{len(unit_events):,}건"},
        {"label": "대상 설비", "value": f"{unit_events[UNIT_KEY_COLUMN].nunique():,}대"},
        {"label": "완료", "value": f"{int(unit_events['일정상태'].eq('완료').sum()):,}건"},
        {"label": "예정", "value": f"{int(unit_events['일정상태'].eq('예정').sum()):,}건"},
        {"label": "Qual 확정·완료", "value": f"{int(unit_events['Qual확정'].sum()):,}건"},
    ]


def transition_blocks(
    prefix: str,
    filtered: pd.DataFrame,
    query: Mapping[str, str],
    *,
    start: date,
    end: date,
    as_of: date,
    labels: ProcessLabels,
    mode: Mode,
) -> dict[str, Any]:
    """「단계 전환」 — 제목 · (빈 줄 | 전환 일정 목록 표 · 지표 다섯 · 단계별 건수 표 · 그림)."""
    from capa_simulation.api import figures, vega_charts
    from capa_simulation.components.equipment_explorer import PROCESS_COLUMN
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
    from capa_simulation.services.equipment_units import UNIT_KEY_COLUMN, unit_transitions

    stages, schedule, confirmations = transition_picks(query)
    events = filtered_events(
        filtered,
        start=start,
        end=end,
        as_of=as_of,
        stages=stages,
        schedule=schedule,
        confirmations=confirmations,
    )
    out: dict[str, Any] = {
        f"{prefix}/transition.heading": {
            "items": [
                f"#### 단계 전환 · {start:%Y-%m-%d} ~ {end:%Y-%m-%d} · 기준일 {as_of:%Y-%m-%d}"
            ]
        }
    }
    if events.empty:
        out[f"{prefix}/transition.empty"] = {"items": [TRANSITION_EMPTY_TEXT]}
        return out
    # 설비키는 모듈 행이 있을 때만 「설비」 로 보인다(지금 `column_config` — 없으면 칸을 숨긴다).
    has_modules = bool(events[UNIT_KEY_COLUMN].ne(events[EQUIPMENT_ID_COLUMN]).any())
    out[f"{prefix}/transition.list"] = _table(
        labels.frame(events, PROCESS_COLUMN),
        labels={UNIT_KEY_COLUMN: "설비"},
        pinned=(EQUIPMENT_ID_COLUMN,),
        hidden=() if has_modules else (UNIT_KEY_COLUMN,),
    )
    unit_events = unit_transitions(events)
    out[f"{prefix}/transition.metrics"] = {"items": transition_metrics(unit_events)}
    summary = (
        unit_events.groupby(["전환단계", "일정상태"], observed=True)
        .size()
        .rename("전환건수")
        .reset_index()
    )
    out[f"{prefix}/transition.summary"] = _table(summary)
    chart = figures.build_in_mode(mode, lambda: transition_chart(summary))
    out[f"{prefix}/transition.figure"] = vega_charts.altair_payload(chart, mode=mode)
    return out


# --------------------------------------------------------------------------- 들머리
def explore(
    prefix: str,
    query: Mapping[str, str],
    mode: Mode,
    *,
    today: date,
    labels: ProcessLabels,
    card: dict[str, Any],
    active: list[str],
    filtered: pd.DataFrame,
    downtime: pd.DataFrame,
    start: date,
    end: date,
) -> dict[str, Any] | None:
    """Summary › Main 들머리(`available_equipment_view.explore_blocks` 가 부름) — 카드 재료에
    기준일 · 단계 전환 거름 칸을 늘 얹고(카드는 볼 내용을 따라 칸을 세운다), 질의 볼 내용이 이
    모듈 몫이면 그 결과 덩이를 돌려준다(아니면 None — 가용대수 덩이는 부르는 쪽이 짓는다).

    결과 덩이는 지금 `_render_result` 차례다 — 「단계 전환」 은 조회기간을 쓰므로 시작이 끝보다
    늦으면 결과 자리에 그 글만(`error`), 「Qual 일정」 은 기준일만 쓰므로 조회기간과 상관없다.
    그리는 중 `ValueError`(설비 마스터 검증)는 지금 화면처럼 결과 자리 글로 낸다."""
    from capa_simulation.api.available_equipment_view import PERIOD_ERROR

    as_of = as_of_day(query, today)
    card.update(card_parts(query, today, as_of))
    asked = question_of(query)
    if asked is None:
        return None
    if asked == TRANSITION:
        active.extend(transition_filter_items(query))
    out: dict[str, Any] = {f"{prefix}/filters": {"items": active}}
    if asked == TRANSITION and start > end:
        out[f"{prefix}/error"] = {"items": [PERIOD_ERROR]}
        return out
    try:
        if asked == QUAL:
            out.update(
                qual_blocks(prefix, filtered, downtime, as_of=as_of, labels=labels, mode=mode)
            )
        else:
            out.update(
                transition_blocks(
                    prefix,
                    filtered,
                    query,
                    start=start,
                    end=end,
                    as_of=as_of,
                    labels=labels,
                    mode=mode,
                )
            )
    except ValueError as error:
        out[f"{prefix}/error"] = {"items": [str(error)]}
    return out
