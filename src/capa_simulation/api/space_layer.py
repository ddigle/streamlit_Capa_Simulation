# Purpose: Space 현황 색 기준 「필요 단축」 보기 재료(계획 · 칸 · 카드 · 알림)를 세션 없이 짓는다.

"""Space 「필요 단축」 보기(지금 `components/space_shortening_view` · `app_pages/space_status.py` 의
필요 단축 갈래).

지금 화면이 세션에서 읽던 값(목표 확보율 · 현재 일정 기준 · 시작 · 끝 월 · 기한 임박 날수 · 흐리게 ·
층 공정 칩 · 누른 호기)은 요청 질의로 받는다(결정 7 — 화면 값은 브라우저가 든다). 계획은
`load_space_layer` 와 **같은 차례 · 같은 함수**(`shortening_source.load_official_shortening` — 필요
단축 일정과 키를 내는 함수 하나)로 세우고, 시나리오 · 조회기간 · 수요는 필요 단축 일정 창구가 쓰는
세션 없는 길(`shortening_view.open_source` · `page_context` · `shortening_demand`)을 빌린다.

- `load(context)` — 보기 재료 한 벌(계획 + 고른 목표의 표시) 또는 멈춤 까닭. 같은 요청 안에서는
  문맥에 한 번 쥔다.
- `fab_parts` · `floor_parts` — FAB 블록 셋째 줄 · 요약 한 줄 · 추가 호기 표 · 층 목록 칸 넷 /
  층 표시(면 · 흐림 · 배지 · 범례) · 층 칸(머리 줄 · 공정 칩 · 누른 호기 · 목록 둘).
- `card_parts` · `conditions` · `level_field` — 카드의 현재 일정 기준 전환 · 흐리게 칸 · 기준 달
  한 줄, 조회 조건 패널 줄(목표 확보율 `space_target`), 목표 팝업 재료.
- `notes` — 맞대지 못한 공정(`RS-02` · `RS-07` — 필요 단축 일정과 같은 함수를 받아 모음) · 못 칠함
  (`EQ-10`).

**가정**(반환 assumptions): 공정소분류 필터가 없어 「필터 밖 n대」 · 도착 알림 `EQ-24` 는
서지 않는다.
기준 달 풍선의 「(미저장 편집 포함)」 꼬리는 싣지 않는다(시나리오 편집본은 화면마다 따로다).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.space_editor import SpaceContext
    from capa_simulation.components.shortening_source import ShorteningStop
    from capa_simulation.components.space_shortening_view import SpaceLayer
    from capa_simulation.services.floor_layout_profile import FloorKey
    from capa_simulation.services.space_shortening_layer import FloorLayer

SCREEN: Final = "space_status"
TITLE: Final = "Space 현황"
LEVEL_SLUG: Final = "space_target"
DIM_LABEL: Final = "단축 없는 호기 흐리게"
CHIP_LABEL: Final = "이 층 공정"
CHIP_HELP: Final = (
    "고르면 다른 공정의 호기·배지를 흐리고 아래 목록을 그 공정만으로 좁힙니다. 비우면 모든 공정."
)
OPEN_BOARD_LABEL: Final = "필요 단축 일정에서 이 공정 보기"
OPEN_BOARD_HELP: Final = (
    "필요 단축 일정 화면을 이 공정 카드 강조(「Space 도면에서 연 공정」)·같은 목표로 엽니다. "
    "공정 필터와 공용 조회 조건은 바꾸지 않습니다."
)
ROWS_TITLE: Final = "이 층에서 단축할 호기"
LOOSE_TITLE: Final = "도면에 자리가 없는 호기"
MARK_COLUMNS: Final = ("호기", "공정", "단축(일)", "목표 Qual", "D-n/기한", "담당자")
LOOSE_COLUMNS: Final = ("구분", *MARK_COLUMNS)
VIRTUAL_COLUMNS: Final = ("공정", "이름", "필요 Qual", "대상 월")
LAYER_COLUMN_HELPS: Final[Mapping[str, str]] = {
    "단축 호기": "고른 목표에서 Qual 을 당겨야 하는 호기(필요 단축 일정과 같은 계획).",
    "최대 단축(일)": "이 층 단축 호기 가운데 가장 많이 당기는 일수.",
    "기한 지남": "목표 Qual 이 오늘 앞인 단축 호기.",
    "추가 호기": (
        "기존 호기를 다 당겨도 모자라 새로 들여야 하는 대수(그 공정 호기가 그려진 층마다)."
    ),
}
STOP_CODE: Final = "EQ-10"


# --------------------------------------------------------------------------- 질의
@dataclass(frozen=True)
class LayerAsk:
    """요청이 실은 필요 단축 보기 값 — 빈 칸은 지금 앱 새 세션의 첫 값으로 심는다."""

    level: float | None = None
    basis: str | None = None
    start: int | None = None
    end: int | None = None
    due: int | None = None
    dim: bool = True
    chip: str | None = None
    chip_level: float | None = None
    picked: str | None = None
    picked_now: bool = False


def parse(query: Mapping[str, str]) -> LayerAsk:
    """질의 → `LayerAsk`. 꼴 밖은 필요 단축 일정 창구와 같은 422 거절이다
    (`shortening_view.parse_ask` 가 목표 · 기준 · 달 · 날수를 읽는다)."""
    from capa_simulation.api import shortening_view
    from capa_simulation.api.space_editor import SpaceRequestError
    from capa_simulation.components.target_level_field import read_level_entry

    # 질의 `basis` 는 Space 색 기준이다 — 현재 일정 기준은 `sbasis` 로 받아 필요 단축 일정
    # 꼴로 넘긴다.
    picked_query = {
        name: str(query[name]) for name in ("level", "start", "end", "due") if query.get(name)
    }
    if query.get("sbasis"):
        picked_query["basis"] = str(query["sbasis"])
    try:
        ask = shortening_view.parse_ask(picked_query)
    except shortening_view.ViewRequestError as error:
        raise SpaceRequestError(error.status, error.code, error.message) from error
    chip_level: float | None = None
    raw_chip_level = (query.get("chipLevel") or "").strip()
    if raw_chip_level:
        read = read_level_entry(raw_chip_level)
        chip_level = read if not isinstance(read, str) else None
    chip = (query.get("chip") or "").strip() or None
    picked = (query.get("picked") or "").strip() or None
    return LayerAsk(
        level=ask.level,
        basis=ask.basis,
        start=ask.start,
        end=ask.end,
        due=ask.due_days,
        dim=query.get("dim") != "0",
        chip=chip if chip is None or len(chip) <= 200 else None,
        chip_level=chip_level,
        picked=picked if picked is None or len(picked) <= 200 else None,
        picked_now=query.get("pickedNow") == "1",
    )


def level_of(ask: LayerAsk) -> float:
    """고른 목표 — 없으면 필요 단축 일정과 같은 첫 값(110%)."""
    from capa_simulation.services.required_shortening import DEFAULT_TARGET_LEVEL

    return float(ask.level if ask.level is not None else DEFAULT_TARGET_LEVEL)


def basis_of(ask: LayerAsk) -> str:
    """현재 일정 기준 — 없으면 Static(`settle_basis` 의 처음 값)."""
    from capa_simulation.services.static_qual_schedule import BASES, DEFAULT_BASIS

    return ask.basis if ask.basis in BASES else DEFAULT_BASIS


def due_of(ask: LayerAsk) -> int:
    """기한 임박 날수 — 없으면 필요 단축 일정 처음 값(`DEFAULT_DUE_DAYS`)."""
    from capa_simulation.components.shortening_board import DEFAULT_DUE_DAYS

    return ask.due if ask.due is not None else DEFAULT_DUE_DAYS


# --------------------------------------------------------------------------- 계획
@dataclass
class Loaded:
    """한 요청의 보기 재료 — 계획을 세웠으면 `layer`, 못 세웠으면 `stop`."""

    ask: LayerAsk
    level: float
    layer: SpaceLayer | None = None
    stop: ShorteningStop | None = None
    source: Any = None
    selected: tuple[int, int] | None = None
    notes: list[dict[str, Any]] = field(default_factory=list)


def _original_name_stop(stop: ShorteningStop) -> ShorteningStop:
    """`space_shortening_view._original_name_stop` 과 같다(예시 행 화면 꼴 · 원본 공정 이름)."""
    from dataclasses import replace

    from capa_simulation.page_bootstrap import bootstrap_error_message

    if stop.cause is None:
        return stop
    message = bootstrap_error_message(stop.cause, labels=None, example_rows=True)
    return replace(stop, message=message, cause=None)


def _plan(context: SpaceContext, ask: LayerAsk, query: Mapping[str, str]) -> Loaded:
    """`space_shortening_view.load_space_layer` 와 같은 차례 — 시나리오 수요 → Cut-off → 달 →
    입력 비가동 → 계획(같은 키) → 고른 목표의 표시."""
    from capa_simulation import settings
    from capa_simulation.api import shortening_view
    from capa_simulation.api.manual_values import manual_downtime_of
    from capa_simulation.components.shortening_source import (
        ShorteningStop,
        load_official_shortening,
        shortening_filter_profile_or_default,
        shortening_frames,
        shortening_month_options,
    )
    from capa_simulation.components.space_shortening_view import UNMERGED_MESSAGE, SpaceLayer
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import load_process_cutoff
    from capa_simulation.services.shortening_filter_profile import effective_filter_months
    from capa_simulation.services.space_shortening_layer import build_shortening_layer

    level = level_of(ask)
    loaded = Loaded(ask=ask, level=level)
    if context.session.unmerged:
        loaded.stop = ShorteningStop("info", UNMERGED_MESSAGE)
        return loaded
    try:
        source, selected = shortening_view.open_source(query)
    except shortening_view.ViewRequestError as error:
        from capa_simulation.api.space_editor import SpaceRequestError

        raise SpaceRequestError(error.status, error.code, error.message) from error
    loaded.source, loaded.selected = source, selected
    if source is None:
        loaded.stop = ShorteningStop("scenario", "공식버전이 없습니다.")
        return loaded
    try:
        demand = shortening_view.shortening_demand(shortening_view.page_context(source, selected))
    except BOOTSTRAP_ERRORS as exc:
        loaded.stop = ShorteningStop(
            "scenario",
            bootstrap_error_message(
                exc,
                database_paths=(settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH),
                labels=None,
                example_rows=True,
            ),
        )
        return loaded
    database = context.database
    try:
        cutoff = load_process_cutoff(database)
    except BOOTSTRAP_ERRORS as exc:
        loaded.stop = ShorteningStop(
            "error",
            bootstrap_error_message(exc, database_paths=(settings.EQUIPMENT_DUCKDB_PATH,)),
        )
        return loaded
    options = shortening_month_options(demand, cutoff)
    if isinstance(options, ShorteningStop):
        loaded.stop = _original_name_stop(options)
        return loaded
    months = effective_filter_months(
        options, shortening_filter_profile_or_default(database), ask.start, ask.end
    )
    frames = shortening_frames(
        context.snapshot.calculation_frames(),
        sample=False,
        show_sample=False,
        has_snapshot=True,
        today=context.today,
    )
    try:
        manual = manual_downtime_of(database, context.session)
    except BOOTSTRAP_ERRORS as exc:
        loaded.stop = ShorteningStop(
            "error",
            bootstrap_error_message(exc, database_paths=(settings.EQUIPMENT_DUCKDB_PATH,)),
        )
        return loaded
    try:
        keyed = load_official_shortening(
            demand,
            frames,
            cutoff,
            tuple(months),
            context.today,
            manual_downtime=manual,
            level=level,
            basis=basis_of(ask),
        )
    except ValueError as exc:
        loaded.stop = ShorteningStop(
            "error", f"필요 단축 일정을 계산하지 못했습니다 — {bootstrap_error_message(exc)}"
        )
        return loaded
    if not keyed.plan.processes:
        loaded.stop = ShorteningStop(
            "info",
            "시나리오 소요대수와 설비 일정 기준 가용대수에 같은 이름으로 함께 있는 공정이 "
            "없습니다.",
        )
        return loaded
    layer = build_shortening_layer(
        keyed.plan, level, today=keyed.plan.today, imminent_days=due_of(ask)
    )
    loaded.layer = SpaceLayer(
        layer=layer,
        plan_key=keyed.key,
        plan=keyed.plan,
        months=tuple(months),
        scenario=demand.context.active_scenario,
    )
    return loaded


def load(context: SpaceContext) -> Loaded | None:
    """이 요청의 보기 재료 — 보기를 켜지 않은 요청(색 기준이 다르거나 배치 편집 중)이면 None. 같은
    요청 안에서는 한 번만 세운다."""
    if not context.layer_active:
        return None
    held = context.extras.get("layer")
    if isinstance(held, Loaded):
        return held
    query = context.extras.get("query") or {}
    loaded = _plan(context, parse(query), query)
    loaded.notes = notes(context, loaded)
    context.extras["layer"] = loaded
    return loaded


# --------------------------------------------------------------------------- 알림
def notes(context: SpaceContext, loaded: Loaded) -> list[dict[str, Any]]:
    """보기 회차의 알림 — 그린 회차는 맞대지 못한 공정(`RS-02` · `RS-07` — 필요 단축 일정과 같은
    함수 · 같은 범위), 못 칠한 회차는 마크의 사건 알림(`EQ-10` — `render_layer_stop` 과 같은 글)."""
    from capa_simulation.api import alert_capture
    from capa_simulation.components.data_error_mark import data_error_note
    from capa_simulation.components.required_shortening_panel import (
        report_unmatched_processes,
    )

    if loaded.layer is not None:
        snapshot = context.snapshot
        with alert_capture.captured(TITLE, SCREEN) as bucket:
            report_unmatched_processes(
                loaded.layer.plan,
                active_scenario=loaded.layer.scenario,
                months=loaded.layer.months,
                revision=(snapshot.revision.revision_id, snapshot.revision.revision_no),
            )
        return [dict(note) for note in bucket]
    stop = loaded.stop
    if stop is None or stop.kind == "info":
        return []
    note = dict(
        data_error_note(
            stop_message(stop),
            code=STOP_CODE,
            text=stop.brief("필요 단축을 칠하지 못했습니다"),
            goto=stop.goto,
        )
    )
    if not note.get("page"):
        note["page"], note["href"] = TITLE, SCREEN
    return [note]


def stop_message(stop: ShorteningStop) -> str:
    """못 칠함 글 — `render_layer_stop` 과 같다."""
    if stop.kind == "scenario":
        reason = "활성 시나리오의 소요대수를 읽지 못했습니다" + (
            f" — {stop.message}" if stop.message else ""
        )
    else:
        reason = stop.message or "계획을 세우지 못했습니다"
    return f"필요 단축을 칠하지 못했습니다: {reason} 도면·배치 편집·다른 색 기준은 그대로 씁니다."


def stop_view(loaded: Loaded) -> dict[str, Any] | None:
    """못 칠한 회차의 자리 — 빈 상태(`info`)는 회색 평문 한 줄, 그 밖은 「데이터 Error」 마크."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT

    stop = loaded.stop
    if stop is None:
        return None
    if stop.kind == "info":
        return {"kind": "info", "text": stop.message or ""}
    return {
        "kind": "error",
        "text": MARK_LABEL,
        "next": MARK_NEXT,
        "goto": None if stop.goto is None else {"title": stop.goto[0], "href": stop.goto[1]},
    }


# --------------------------------------------------------------------------- FAB 전체
def _table(columns: Sequence[str], rows: Sequence[Sequence[object]]) -> dict[str, Any]:
    """필요 단축 칸의 읽기 표(막대 · 서버 CSV — `space_draft.read_table`). 지금 화면은 같은 줄로
    프레임을 지어 `st.dataframe` 에 넘기고, 막대 내려받기는 설비 화면 내려받기 등급에만 선다
    (`toolbar_scope("equipment.export", …)`)."""
    from capa_simulation.api.space_draft import read_table
    from capa_simulation.api.space_status import EXPORT_ACTION
    from capa_simulation.api.table_csv import frame_from_rows

    return read_table(frame_from_rows(columns, rows), action=EXPORT_ACTION)


def fab_parts(context: SpaceContext, loaded: Loaded) -> dict[str, Any] | None:
    """FAB 칸 — 블록 셋째 줄 · 층 목록 칸 넷(사용 층만) · 요약 한 줄(+ 풍선) · 「도면에 자리가 없는
    추가 호기」 표(`render_fab_layer_summary` 와 같은 글). 계획이 없으면 None."""
    from capa_simulation.components.space_shortening_view import (
        _FILTERED_HELP,
        _VIRTUAL_HELP,
        layer_table_columns,
    )
    from capa_simulation.components.target_level_field import level_text as _level_text
    from capa_simulation.services.month_columns import iso_month_text
    from capa_simulation.services.space_shortening_layer import (
        fab_floor_counts,
        fab_layer_summary,
        floor_short_line,
    )

    space_layer = loaded.layer
    if space_layer is None:
        return None
    rows = context.rows
    inactive = frozenset(context.floor_states.inactive)
    # 공용 공정 필터를 따른다(결정 D11 — 화면 `layer_scope`: 거는 공정이 없으면 전체).
    scope = frozenset(context.processes) if context.processes else None
    counts = fab_floor_counts(
        space_layer.layer, rows["counted"], rows["not_placed"], processes=scope, inactive=inactive
    )
    short_lines = {
        key: line for key, count in counts.items() if (line := floor_short_line(count)) is not None
    }
    summary = fab_layer_summary(
        space_layer.layer, rows["counted"], processes=scope, inactive=inactive
    )
    shown = summary.drawn - summary.inactive
    where = [f"도면 {shown}"]
    if summary.inactive:
        where.append(f"비활성 층 {summary.inactive}")
    where.append(f"자리 없음 {summary.unplaced}")
    parts = [
        f"목표 {_level_text(space_layer.layer.level)}",
        f"단축 {summary.total}대({' · '.join(where)})",
    ]
    if summary.max_days is not None:
        parts.append(f"최대 −{summary.max_days}일")
    parts.append(f"기한 지남 {summary.expired}")
    if summary.expired_months:
        parts.append(f"기한 지남 달 {summary.expired_months}")
    parts.append(f"추가 호기 {summary.virtual}대")
    tips = [_VIRTUAL_HELP]
    if summary.filtered_out:
        parts.append(f"필터 밖 {summary.filtered_out}대")
        tips.append(_FILTERED_HELP)
    virtuals = [
        unit for unit in space_layer.layer.virtuals if scope is None or unit.process in scope
    ]
    return {
        "shortLines": short_lines,
        "columns": layer_table_columns(counts),
        "summary": {"icon": "event_upcoming", "text": " · ".join(parts), "help": " ".join(tips)},
        "virtuals": (
            {
                "label": f"도면에 자리가 없는 추가 호기 {len(virtuals)}대",
                "table": _table(
                    VIRTUAL_COLUMNS,
                    [
                        (
                            unit.process,
                            unit.name,
                            unit.target_qual.isoformat(),
                            iso_month_text(unit.month) if unit.month else "",
                        )
                        for unit in virtuals
                    ],
                ),
            }
            if virtuals
            else None
        ),
    }


# --------------------------------------------------------------------------- 층 상세
@dataclass
class FloorParts:
    """층 상세 보기 하나의 필요 단축 재료 — 도면 얹기(`looks` · `badges` · 범례)와 칸."""

    shown: FloorLayer | None
    legend: list[dict[str, Any]]
    picked: str | None
    panel: dict[str, Any] | None
    released: bool = False


def _floor_rows(frame: pd.DataFrame, key: FloorKey) -> pd.DataFrame:
    return frame.loc[
        frame["동"].eq(key[0]).fillna(False).astype(bool)
        & frame["층"].eq(key[1]).fillna(False).astype(bool)
    ]


def floor_parts(
    context: SpaceContext,
    key: FloorKey,
    loaded: Loaded,
    *,
    floor_status: pd.DataFrame,
    boundaries: pd.DataFrame,
) -> FloorParts:
    """층 상세 — 오늘 그려지는 행으로 표시 · 배지 · 목록(`floor_layer`), 칩 풀기
    (`release_process_chip` 과 같은 규칙 — 칩을 본 목표는 브라우저가 `chipLevel` 로 싣는다), 범례
    (`shortening_legend_entries` — 못 칠한 회차는 채우기 칸 없이), 누른 호기 상세와 층 칸."""
    from capa_simulation.components.space_layout import (
        picked_unit_processes,
        picked_unit_rows,
        shortening_legend_entries,
        space_legend_counts,
        space_legend_entries,
    )
    from capa_simulation.services.space_shortening_layer import floor_layer
    from capa_simulation.services.space_unit_state import drawn_in_range

    ask = loaded.ask
    rows = context.rows
    floor_counted = _floor_rows(rows["counted"], key)
    mark_counts = space_legend_counts(
        floor_counted, boundaries, choice=context.choice, as_of=context.as_of
    )
    space_layer = loaded.layer
    if space_layer is None:
        return FloorParts(
            shown=None,
            legend=space_legend_entries(mark_counts, choice=context.choice, fills=False),
            picked=None,
            panel=None,
        )
    picked = ask.picked
    picked_rows = picked_unit_rows(floor_status, picked) if picked is not None else None
    if picked_rows is not None and picked_rows.empty:
        picked = picked_rows = None
    layer_rows = floor_status.loc[drawn_in_range(floor_status, boundaries, start=context.as_of)]
    processes = (
        set(layer_rows["공정소분류"].dropna().astype(str).str.strip())
        if "공정소분류" in layer_rows.columns
        else set()
    )
    focus = ask.chip if ask.chip in processes else None
    loose = _floor_rows(rows["not_placed"], key)
    inactive = key in context.floor_states.inactive
    shown = floor_layer(
        space_layer.layer, layer_rows, loose, focus=focus, dim_others=ask.dim, inactive=inactive
    )
    released = False
    if focus is not None:
        quiet = not shown.rows and not shown.unplaced and not shown.virtuals
        changed = ask.chip_level is not None and not math.isclose(
            ask.chip_level, space_layer.layer.level
        )
        outside = (
            ask.picked_now
            and picked_rows is not None
            and focus not in set(picked_unit_processes(picked_rows))
        )
        if (changed and quiet) or outside:
            released = True
            shown = floor_layer(
                space_layer.layer,
                layer_rows,
                loose,
                focus=None,
                dim_others=ask.dim,
                inactive=inactive,
            )
    legend = shortening_legend_entries(shown.counts, mark_counts, dim=ask.dim)
    return FloorParts(
        shown=shown,
        legend=legend,
        picked=picked,
        panel=_panel(key, shown, space_layer, picked, picked_rows, floor_status),
        released=released,
    )


def _tag(mark: Any) -> dict[str, str]:
    """꼬리표 — `_tag` 의 배지 색 · 글(기한 지남 빨강 · 임박 주황 · 여유 회색)."""
    from capa_simulation.services.space_shortening_layer import BUCKET_EXPIRED

    if mark.bucket == BUCKET_EXPIRED:
        return {"text": "기한 지남", "tone": "red"}
    if mark.imminent:
        return {"text": "임박", "tone": "orange"}
    return {"text": "여유", "tone": "gray"}


def _picked_view(
    key: FloorKey,
    picked: str,
    picked_rows: pd.DataFrame,
    space_layer: SpaceLayer,
    key_of: Mapping[str, str],
) -> dict[str, Any]:
    """누른 호기 상세 — `_render_picked` 와 같은 글(마크다운 대신 구조 값)."""
    import pandas as pd

    from capa_simulation.components.space_shortening_view import _months_text
    from capa_simulation.components.target_level_field import level_text as _level_text
    from capa_simulation.services.fab_layout import floor_label
    from capa_simulation.services.month_columns import iso_month_text

    level = space_layer.layer.level
    unit_key = key_of.get(picked, picked)
    mark = space_layer.layer.marks.get(unit_key)
    first = picked_rows.iloc[0] if not picked_rows.empty else None
    stage = str(first["단계"]) if first is not None and "단계" in picked_rows.columns else ""
    qual = first["Qual일정"] if first is not None and "Qual일정" in picked_rows.columns else None
    qual_text = "" if qual is None or pd.isna(qual) else str(qual)[:10]
    if mark is None:
        return {
            "name": unit_key,
            "none": (
                f"목표 {_level_text(level)} 에서는 이 호기를 당길 필요가 없습니다."
                + (f" · 상태 {stage}" if stage else "")
                + (f" · Qual 일정 {qual_text}" if qual_text else "")
            ),
        }
    facts = [mark.process]
    if mark.model:
        facts.append(mark.model)
    facts.append(floor_label(key))
    if mark.modules > 1:
        facts.append(f"모듈 {mark.modules}개 한 대")
    month = (f"{iso_month_text(mark.month)} 부족을 메웁니다" if mark.month is not None else "—") + (
        f" (해소 기여 월 {_months_text(mark.contributes)})" if mark.contributes else ""
    )
    lines = [f"목표까지 {mark.sub_text}", f"대상 월 {month}"]
    if stage:
        lines.append(f"상태 {stage}")
    if mark.manager:
        lines.append(f"담당자 {mark.manager}")
    return {
        "name": unit_key,
        "facts": facts,
        "main": mark.main_text,
        "tag": _tag(mark),
        "qual": (
            {"from": mark.original_qual.isoformat(), "to": mark.target_qual.isoformat()}
            if mark.original_qual is not None
            else {"from": None, "to": mark.target_qual.isoformat()}
        ),
        "lines": lines,
        "open": {
            "label": OPEN_BOARD_LABEL,
            "help": OPEN_BOARD_HELP,
            "process": mark.process,
            "level": level,
        },
    }


def _mark_rows(rows: Sequence[Any], managers: Mapping[str, str | None]) -> list[list[object]]:
    return [
        [
            mark.unit,
            mark.process,
            mark.days,
            mark.target_qual.isoformat(),
            mark.sub_text,
            managers.get(mark.unit) or "",
        ]
        for mark in rows
    ]


def _panel(
    key: FloorKey,
    shown: FloorLayer,
    space_layer: SpaceLayer,
    picked: str | None,
    picked_rows: pd.DataFrame | None,
    floor_status: pd.DataFrame,
) -> dict[str, Any]:
    """층 칸 — `render_floor_layer_panel` 과 같은 글 · 차례(머리 줄 · 공정 칩 · 누른 호기 · 목록
    둘 ·
    빈 글)."""
    from capa_simulation.components.space_shortening_view import (
        _VIRTUAL_HELP,
        unit_keys_by_name,
    )
    from capa_simulation.components.target_level_field import level_text as _level_text
    from capa_simulation.services.space_shortening_layer import day_text

    level = space_layer.layer.level
    rows, loose, virtuals = shown.rows, shown.unplaced, shown.virtuals
    focus = shown.focus
    scope = "이 층" if focus is None else f"이 층 · {focus}"
    parts = [f"{scope} · 목표 {_level_text(level)}", f"단축 {len(rows) + len(loose)}대"]
    if shown.max_days is not None:
        parts.append(f"최대 −{shown.max_days}일")
    if virtuals:
        parts.append(f"추가 {len(virtuals)}")
    if shown.elsewhere:
        parts.append(f"다른 층 {shown.elsewhere}대")
    managers = {mark.unit: mark.manager for mark in (*rows, *loose)}
    empty = None
    if not rows and not loose and not virtuals:
        empty = (
            f"이 층에는 목표 {_level_text(level)} 에서 단축할 호기가 없습니다."
            if focus is None
            else f"이 층 {focus} 공정에는 목표 {_level_text(level)} 에서 단축할 호기가 없습니다."
        )
    loose_rows = [["좌표 없음", *row] for row in _mark_rows(loose, managers)] + [
        [
            "추가",
            unit.name,
            unit.process,
            None,
            unit.target_qual.isoformat(),
            day_text(unit.left),
            "",
        ]
        for unit in virtuals
    ]
    return {
        "key": f"{key[0]}_{key[1]}",
        "head": {"icon": "event_upcoming", "text": " · ".join(parts), "help": None},
        "chips": {
            "label": CHIP_LABEL,
            "help": CHIP_HELP,
            "options": [{"value": process, "text": text} for process, text in shown.chips.items()],
            "value": focus,
        },
        "picked": (
            _picked_view(key, picked, picked_rows, space_layer, unit_keys_by_name(floor_status))
            if picked is not None and picked_rows is not None
            else None
        ),
        "empty": empty,
        "rows": (
            {
                "title": ROWS_TITLE,
                "table": _table(MARK_COLUMNS, _mark_rows(rows, managers)),
                "pick": list(shown.pick_ids),
            }
            if rows and empty is None
            else None
        ),
        "loose": (
            {
                "title": LOOSE_TITLE,
                "help": (
                    "좌표가 없어 그리지 못한 단축 호기와, 이 층에 호기가 그려진 공정의 추가N "
                    f"입니다. {_VIRTUAL_HELP}"
                ),
                "table": _table(LOOSE_COLUMNS, loose_rows),
            }
            if (loose or virtuals) and empty is None
            else None
        ),
    }


# --------------------------------------------------------------------------- 카드 · 조건 줄
def card_parts(context: SpaceContext, loaded: Loaded | None, ask: LayerAsk) -> dict[str, Any]:
    """「색 기준」 이 필요 단축일 때 카드에 서는 칸 — 현재 일정 기준 전환(필요 단축 일정과 같은 칸)
    · 「단축 없는 호기 흐리게」 · 기준 달 한 줄(그린 회차만 — `render_layer_basis` 와 같은 글)."""
    from capa_simulation.components.shortening_basis_switch import (
        BASIS_SWITCH_HELP,
        BASIS_SWITCH_LABEL,
    )
    from capa_simulation.components.space_shortening_view import _equipment_basis_text
    from capa_simulation.services.month_columns import iso_month_text
    from capa_simulation.services.static_qual_schedule import BASES

    line = None
    if loaded is not None and loaded.layer is not None:
        source = loaded.source
        scenario = (
            f"「{source.scenario_name} · r{source.revision_no}」"
            if source is not None
            else "활성 시나리오"
        )
        months = loaded.layer.months
        span = f"{iso_month_text(months[0])}~{iso_month_text(months[-1])}" if months else "달 없음"
        equipment = f"설비 시나리오 「{_equipment_basis_text(context.session)}」"
        line = {
            "icon": "grid_view",
            "text": span,
            "help": (
                f"필요 단축 · {equipment} 기준 · 시뮬레이션 {scenario} · "
                f"오늘 {loaded.layer.plan.today.isoformat()} — 필요 단축 일정과 같은 계산"
            ),
        }
    return {
        "switch": {
            "label": BASIS_SWITCH_LABEL,
            "options": list(BASES),
            "value": basis_of(ask),
            "help": BASIS_SWITCH_HELP,
        },
        "dim": {"label": DIM_LABEL, "value": ask.dim},
        "line": line,
    }


def level_field(level: float, *, resting: bool) -> dict[str, Any]:
    """목표 확보율 팝업 재료 — 필요 단축 일정 팝업과 같은 꼴(`shortening_view.level_field`)."""
    from capa_simulation.components.space_shortening_view import LEVEL_REST_HELP
    from capa_simulation.components.target_level_field import ENTRY_UNIT_LABEL, LEVEL_LABEL
    from capa_simulation.components.target_level_field import level_text as _level_text
    from capa_simulation.services.required_shortening import TARGET_LEVELS, target_preset

    return {
        "label": LEVEL_LABEL,
        "value": level,
        "text": _level_text(level),
        "options": [{"value": value, "text": _level_text(value)} for value in TARGET_LEVELS],
        "preset": target_preset(level),
        "entryLabel": ENTRY_UNIT_LABEL,
        "entry": round(level * 100),
        "resting": resting,
        "restHelp": LEVEL_REST_HELP,
    }


def conditions(
    context: SpaceContext, query: Mapping[str, str], *, level: float | None
) -> dict[str, Any]:
    """조회 조건 패널 줄 — 껍데기 줄(시나리오 · 조회기간)에 필요 단축을 고른 동안 목표 확보율 줄
    (`space_target` — 다른 줄과 같은 이름 줄 + 값 칸)을 더한다. 설비 시나리오 줄은 껍데기가 단다."""
    from capa_simulation.api import calc_entry
    from capa_simulation.api.app import database
    from capa_simulation.api.shell_status import _icon_text
    from capa_simulation.api.shell_status import conditions as shell_conditions
    from capa_simulation.components.target_level_field import LEVEL_ICON, LEVEL_LABEL
    from capa_simulation.components.target_level_field import level_text as _level_text

    try:
        ref = calc_entry.parse_source(query.get("source"))
        try:
            source = calc_entry.open_source(database(), ref)
            selected = calc_entry.selected_period(source, query.get("from"), query.get("to"))
        except calc_entry.NoRevision:
            source = None
            selected = calc_entry.default_period(query.get("from"), query.get("to"))
    except calc_entry.SourceError as error:
        from capa_simulation.api.space_editor import SpaceRequestError

        raise SpaceRequestError(error.status, error.code, error.message) from error
    base = shell_conditions(source, selected)
    rows = list(base["rows"])
    if level is not None:
        rows.append(
            {
                "slug": LEVEL_SLUG,
                "name": LEVEL_LABEL,
                "status": None,
                "value": _level_text(level),
                "icon": _icon_text(LEVEL_ICON + " ").get("icon"),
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


__all__ = [
    "LEVEL_SLUG",
    "FloorParts",
    "LayerAsk",
    "Loaded",
    "card_parts",
    "conditions",
    "fab_parts",
    "floor_parts",
    "level_field",
    "load",
    "notes",
    "parse",
    "stop_view",
]
