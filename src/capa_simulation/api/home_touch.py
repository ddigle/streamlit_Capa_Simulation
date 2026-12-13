# Purpose: HOME 그림 덩이를 받은 그대로 풀어 카드 손질 차례 표대로 고치고 새 덩이를 덧붙인다.

"""HOME 차트 개선 손질 — 새 화면 몫(지금 앱은 그대로).

지금 그림 함수(`components/home_*_figures` · `plan_comparison_dumbbell`)는 고치지 않는다 — 지금
앱이 같은 함수를 그린다. `home_view.build_figures` 의 안쪽 `build()`(테마 핀 안 — 토큰을 그 테마로
읽음)가 그 그림을 `specs_of` 로 풀어 넘기면, 여기서

- **카드 손질 차례 표**(`TOUCHES`)대로 한 줄씩 고치고(`apply_all` — 이은 표 차례, 덩이 차례가
  아님: 앞 줄이 `ctx.notes` 에 남긴 값을 뒤 줄이 읽는다),
- 손질 **뒤** 사전 모음으로 새 덩이(`EXTRA_BLOCKS` — 응답 `home/<block>`)를 짓는다(`extras` — 앞
  줄 결과를 `ctx.notes[block]` 에 넣어 뒤 줄이 읽는다).

표는 갈래마다 묶음 하나(`TOUCHES_L0B` · `TOUCHES_L1` · `TOUCHES_L2A` · `TOUCHES_L3`, 새 덩이는
`EXTRA_L0A` · `EXTRA_L1` · `EXTRA_L2B` · `EXTRA_L3`)이고 이음의 차례는 못박는다(시험이 이름으로
지킴) — 나란히 가는 갈래가 같은 꼬리에 줄을 더하면 합칠 때마다 줄이 섞여 차례가 조용히 바뀔 수
있다. 한 줄을 빼면 그 카드만 걷힌다(되돌림 단위 = 카드 하나).

- 손질 함수는 받은 사전을 고치지 않고 새 사전을 돌려준다.
- trace 는 자리 번호가 아니라 역할(`roles`)로 찾는다 — 확보율 보정 · 선행 B/O · 차이 보기에서
  trace 차례가 바뀐다.
- 판정은 서버가 데이터로 정한다(`thresholds.status`) — 그림 색에서 판정을 거꾸로 읽지 않는다.
- 표가 비면 응답은 바이트까지 손질 전과 같다(`tests/test_web_home_touch.py`).

계산 · 그림 모듈 import 는 함수 안에 둔다(`calc_entry` 머리말 — Streamlit 몫).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING, Any, Final, Literal

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.home_view import Frames, HomeComputed

Spec = dict[str, Any]
PREFIX: Final = "home/"


@dataclass(frozen=True)
class TouchContext:
    """손질 · 새 덩이 함수가 받는 계산 결과와 화면 조건.

    `today` 는 요청의 업무 오늘(`shortening_view.request_today` — 시험 판 `today` 질의 스위치 포함),
    `label_width` 는 라벨 칸 폭(px), `notes` 는 손질 사이에 넘길 값(덤벨에서 뺀 줄 수 · marks 등 —
    칸은 얼어도 사전 안은 쓴다)."""

    done: HomeComputed
    frames: Frames
    mode: Literal["light", "dark"]
    today: date
    label_width: int
    notes: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Touch:
    """카드 손질 한 줄 — 장부 id(`hc-…`) · 덩이 이름(`FIGURE_BLOCKS` 이름 · `dumbbell`) · 손질
    함수."""

    ledger: str
    block: str
    fn: Callable[[Spec, TouchContext], Spec]


@dataclass(frozen=True)
class Extra:
    """새 덩이 한 줄 — 장부 id · 덩이 이름(응답 `home/` 뒤) · 짓는 함수(손질 뒤 사전 모음을 받고,
    덩이를 세우지 않으면 None)."""

    ledger: str
    block: str
    fn: Callable[[Mapping[str, Spec | None], TouchContext], dict[str, Any] | None]


def specs_of(figures: Mapping[str, Any]) -> dict[str, Spec | None]:
    """그림(Figure · 서지 않으면 None)을 지금 앱이 브라우저로 보내는 것과 같은 사전으로 푼다."""
    from capa_simulation.api.figures import spec_of

    return {name: None if figure is None else spec_of(figure) for name, figure in figures.items()}


def apply(name: str, spec: Spec, ctx: TouchContext) -> Spec:
    """덩이 `name` 의 손질 줄만 이은 표 차례로 건다(새 덩이가 같은 손질을 다시 걸 때)."""
    for touch in TOUCHES:
        if touch.block == name:
            spec = touch.fn(spec, ctx)
    return spec


def apply_all(specs: Mapping[str, Spec | None], ctx: TouchContext) -> dict[str, Spec | None]:
    """이은 표 차례로 한 줄씩 건다. 서지 않은 덩이(None — 덤벨 없음 등)의 줄은 건너뛴다."""
    out = dict(specs)
    for touch in TOUCHES:
        current = out.get(touch.block)
        if current is not None:
            out[touch.block] = touch.fn(current, ctx)
    return out


def extras(specs: Mapping[str, Spec | None], ctx: TouchContext) -> dict[str, dict[str, Any]]:
    """새 덩이 표를 이은 차례로 부른다 — 응답 이름(`home/<block>`) → 덩이. 세운 덩이는
    `ctx.notes[block]` 에도 넣어 뒤 줄이 읽는다."""
    out: dict[str, dict[str, Any]] = {}
    for extra in EXTRA_BLOCKS:
        made = extra.fn(specs, ctx)
        if made is None:
            continue
        ctx.notes[extra.block] = made
        out[f"{PREFIX}{extra.block}"] = made
    return out


def comparison_rows(rows: pd.DataFrame | None) -> tuple[pd.DataFrame | None, int]:
    """덤벨이 그릴 줄과 뺀 줄 수. `rows`(`Frames.plan_detail().comparison_rows`)는 고치지 않는다 —
    요약 엑셀 「시나리오 비교」 가 같은 줄을 읽는다. 뺀 뒤 줄이 없으면 덤벨은 빈 글 길을 탄다.

    차이를 덤벨 표시 꼴(`DIFFERENCE_TEXT_FORMAT` — 정수 어림)로 적어 0 인 줄(「+0 · −0」 — 두 계획
    합의 소수점 찌꺼기)을 뺀다. 줄은 보인 줄(차이 큰 순 상위 `DEFAULT_TOP_N`) 안에서만 세고 —
    정확히 0 인 분류는 `plan_comparison_rows` 가 이미 뺐다 — 남은 줄의 차례 · 값은 그대로다. 빼는
    줄이 없으면 받은 표를 그대로 돌려준다."""
    if rows is None:
        return None, 0
    from capa_simulation.components.plan_comparison_dumbbell import DIFFERENCE_COLUMN

    shown = [_difference_shows(value) for value in rows[DIFFERENCE_COLUMN]]
    dropped = len(shown) - sum(shown)
    if dropped == 0:
        return rows, 0
    kept = rows.loc[shown].reset_index(drop=True)
    return (None if kept.empty else kept), dropped


# --------------------------------------------------------------------------- 역할(trace 찾기)
# 그림 함수의 trace 이름 그대로(`home_lob_figures.build_lob_summary_figures`). Top 5 막대 이름은
# 그 모듈 상수(`TOP5_TRACE_NAME`)를 읽는다.
LOB_BAR_NAME: Final = "B/N 공정"
DENSITY_NAME: Final = "Density"
DENSITY_BEFORE_NAME: Final = "Density (선행 B/O 전)"
LABEL_BLOCKS: Final = (
    "lob.labels",
    "plan_detail.labels",
    "key_process.labels",
    "bottleneck.labels",
)
# 덩이마다 역할 이름(`roles` 가 모두 키로 돌려줌 — 없는 역할은 빈 목록).
ROLES: Final[Mapping[str, tuple[str, ...]]] = {
    "lob.months": (
        "lob_bar",
        "lob_delta",
        "lob_ring",
        "density_line",
        "density_before_line",
        "top5_bar",
        "top5_delta",
        "top5_ring",
        "share_pie",
        "other",
    ),
    "bottleneck.months": ("hit", "track", "value", "delta", "ring", "name", "other"),
    "key_process.months": ("hit", "cell", "text", "other"),
    "plan_detail.months": ("header_text", "value_text", "hit", "other"),
    "dumbbell": ("current", "comparison", "other"),
    **{name: ("hit", "other") for name in LABEL_BLOCKS},
}


def roles(name: str, spec: Mapping[str, Any]) -> dict[str, list[int]]:
    """역할 → trace 자리(차례대로). 이름 · 축 · 꼴로 가르고 자리 번호는 쓰지 않는다. 가르지 못한
    trace 는 `other` 다.

    - `lob.months`: B/N 막대(`x` 축 · 이름 `B/N 공정` — 보정한 달은 네모 머리 둘째 trace 로 갈림) ·
      그 증감 조각(이름 없음 · `base` 가 있는 막대)과 테(이름 없음 · 풍선 없음) · 꺾은선 둘 · Top 5
      (`x2` 축 — 막대 · 증감 · 테 같은 가름) · 도넛.
    - `bottleneck.months`: 표적(풍선 있는 막대) · 길(값 막대 앞 단색 막대) · 증감(값 막대 앞 색 배열
      막대) · 값(마지막 색 배열 막대) · 테(값 막대 뒤 단색 막대) · 공정 이름 글.
    - `key_process.months`: 표적 · 칸(풍선 없는 막대) · 값 글. `plan_detail.months`: 자르지 않는 글
      trace 둘(머리 · 값 — `table_text_layer` 의 차례), 자르는 축 글은 `other`.
    - 라벨 그림 넷: 풍선 있는 막대가 표적. `dumbbell`: 현재 · 비교 점.
    """
    data = list(spec.get("data") or [])
    found: dict[str, list[int]] = {role: [] for role in ROLES.get(name, ("other",))}
    if name == "lob.months":
        from capa_simulation.components.home_lob_figures import TOP5_TRACE_NAME

        for index, trace in enumerate(data):
            found[_lob_month_role(trace, TOP5_TRACE_NAME)].append(index)
    elif name == "bottleneck.months":
        for role, index in _bottleneck_month_roles(data):
            found[role].append(index)
    elif name == "key_process.months":
        for index, trace in enumerate(data):
            if _kind(trace) == "bar":
                found["cell" if trace.get("hoverinfo") == "skip" else "hit"].append(index)
            elif _kind(trace) == "scatter":
                found["text"].append(index)
            else:
                found["other"].append(index)
    elif name == "plan_detail.months":
        unclipped = ("header_text", "value_text")
        seen = 0
        for index, trace in enumerate(data):
            if _kind(trace) == "scatter" and not trace.get("xaxis") and seen < len(unclipped):
                found[unclipped[seen]].append(index)
                seen += 1
            elif _kind(trace) == "bar" and trace.get("hoverinfo") != "skip":
                found["hit"].append(index)
            else:
                found["other"].append(index)
    elif name == "dumbbell":
        from capa_simulation.components.plan_comparison_dumbbell import (
            COMPARISON_NAME,
            CURRENT_NAME,
        )

        for index, trace in enumerate(data):
            role = {CURRENT_NAME: "current", COMPARISON_NAME: "comparison"}.get(
                str(trace.get("name")), "other"
            )
            found[role].append(index)
    elif name in LABEL_BLOCKS:
        for index, trace in enumerate(data):
            hit = _kind(trace) == "bar" and trace.get("hoverinfo") != "skip"
            found["hit" if hit else "other"].append(index)
    else:
        found["other"].extend(range(len(data)))
    return found


def _kind(trace: Mapping[str, Any]) -> str:
    return str(trace.get("type") or "scatter")


def _lob_month_role(trace: Mapping[str, Any], top5_name: str) -> str:
    kind = _kind(trace)
    name = None if trace.get("name") is None else str(trace.get("name"))
    if kind == "pie":
        return "share_pie"
    if kind == "scatter":
        lines = {DENSITY_NAME: "density_line", DENSITY_BEFORE_NAME: "density_before_line"}
        return lines.get(name or "", "other")
    if kind != "bar" or trace.get("orientation") == "h":
        return "other"
    axis = trace.get("xaxis") or "x"
    head = {"x": ("lob", LOB_BAR_NAME), "x2": ("top5", top5_name)}.get(axis)
    if head is None:
        return "other"
    prefix, bar_name = head
    if name == bar_name:
        return f"{prefix}_bar"
    if name is not None:
        return "other"
    return f"{prefix}_delta" if "base" in trace else f"{prefix}_ring"


def _bottleneck_month_roles(data: list[Mapping[str, Any]]) -> list[tuple[str, int]]:
    bars = [index for index, trace in enumerate(data) if _kind(trace) == "bar"]
    hits = {index for index in bars if data[index].get("hoverinfo") != "skip"}
    painted = [
        index
        for index in bars
        if index not in hits and isinstance((data[index].get("marker") or {}).get("color"), list)
    ]
    value = painted[-1] if painted else None
    out: list[tuple[str, int]] = []
    for index, trace in enumerate(data):
        if index in hits:
            out.append(("hit", index))
        elif _kind(trace) == "scatter":
            out.append(("name", index))
        elif index not in bars:
            out.append(("other", index))
        elif index == value:
            out.append(("value", index))
        elif index in painted:
            out.append(("delta", index))
        elif value is None or index < value:
            out.append(("track", index))
        else:
            out.append(("ring", index))
    return out


# ---- L0b 라벨 칸 200 · 띠 40 ----


# ---- L2a 계획 세부수량 · 덤벨 ----
# 공용 도우미(카드 여섯이 함께 씀 — 카드 하나를 되돌려도 남음). 계획 세부수량 월 칸 그림
# (`plan_detail.months`)의 칸 격자는 x 가 칸 폭 단위(칸 i 는 [i, i + 1] — 지금 값 글 점은 i + 0.5),
# y 가 그림 위에서 잰 px 다(`plotly_layout.table_text_layer`). 줄 수 · 달 · 값은 데이터
# (`frames.plan_detail()`)에서, 칸 자리는 그림 높이 · 축에서 읽고 둘이 어긋나면 손대지 않는다. 덤벨
# 줄은 `comparison_rows` 가 거른 줄(그림이 그린 줄)이다.
# 값 글 오른쪽 끝(칸 폭 비율) — 달 칸 100px 에서 오른쪽 14px 안쪽.
PLAN_RIGHT_INSET: Final = 0.86


def _array(value: Any) -> list[Any]:
    """trace 배열 칸을 목록으로 — plotly 가 numpy 배열을 실은 꼴(`{"dtype", "bdata"}`)은 풀어서."""
    if isinstance(value, Mapping) and "bdata" in value:
        import base64

        import numpy as np

        raw = np.frombuffer(base64.b64decode(value["bdata"]), dtype=np.dtype(value["dtype"]))
        return list(raw.tolist())
    return list(value or [])


def _plan_column(position: float) -> int:
    """칸 폭 단위 x(또는 paper x × 칸 수)가 든 칸 번호."""
    return math.floor(position + 1e-9)


def _plan_column_count(spec: Mapping[str, Any]) -> int | None:
    """월 칸 수 — 그림 x 축 범위 끝(칸 폭 단위)."""
    axis = (spec.get("layout") or {}).get("xaxis") or {}
    span = list(axis.get("range") or [])
    if len(span) != 2 or float(span[0]) != 0 or float(span[1]) < 1:
        return None
    return int(round(float(span[1])))


@dataclass(frozen=True)
class _PlanGrid:
    """계획 세부수량 월 칸 그림의 칸 격자(그림 높이 · 축이 데이터 줄 수 · 달 수와 맞을 때만)."""

    rows: int
    columns: int
    header: float
    row_height: float
    height: float
    markup: bool

    def value_y(self, row: int) -> float:
        """그 줄 값 글의 y(그림 위에서 잰 px — 그림 함수와 같은 셈)."""
        from capa_simulation.components.home_plan_detail_figures import DETAIL_VALUE_FONT_SIZE_PX
        from capa_simulation.components.plotly_layout import table_text_y

        top = self.header + row * self.row_height
        return table_text_y(top, DETAIL_VALUE_FONT_SIZE_PX, markup=self.markup)

    def cell(self, row: int, column: int) -> dict[str, float]:
        """그 칸 사각형(paper 0 ~ 1 — 칸 면색 사각형과 같은 셈)."""
        return {
            "x0": column / self.columns,
            "x1": (column + 1) / self.columns,
            "y0": 1 - (self.header + (row + 1) * self.row_height) / self.height,
            "y1": 1 - (self.header + row * self.row_height) / self.height,
        }


def _plan_grid(spec: Mapping[str, Any], ctx: TouchContext) -> _PlanGrid | None:
    from capa_simulation.components.home_dimensions import (
        lower_delta_row_height,
        table_row_height,
    )
    from capa_simulation.components.home_plan_detail_figures import (
        DETAIL_HEADER_FONT_SIZE_PX,
        DETAIL_VALUE_FONT_SIZE_PX,
    )

    tables = ctx.frames.plan_detail()
    columns = _plan_column_count(spec)
    if columns is None or columns != len(ctx.done.month_labels):
        return None
    rows = len(tables.detail)
    header = table_row_height(DETAIL_HEADER_FONT_SIZE_PX)
    row_height = lower_delta_row_height(DETAIL_VALUE_FONT_SIZE_PX)
    height = float((spec.get("layout") or {}).get("height") or 0)
    if height != header + max(rows, 1) * row_height:
        return None
    return _PlanGrid(
        rows=rows,
        columns=columns,
        header=header,
        row_height=row_height,
        height=height,
        # 비교가 붙은 판은 값이 칸 위에 붙고 그 아래가 증감 자리다(그림 함수와 같은 가름).
        markup=tables.comparison_detail is None,
    )


def _plan_value_cells(ctx: TouchContext) -> list[list[str]]:
    """칸마다 줄별 값 글 — 그림이 쓰는 같은 셈(`plan_detail_month_cells`, 없음 · 0 은 빈 글)."""
    from capa_simulation.components.home_plan_detail_figures import plan_detail_month_cells

    detail = ctx.frames.plan_detail().detail
    return [values for values, _ in plan_detail_month_cells(detail, list(ctx.done.month_labels))]


@dataclass(frozen=True)
class _DumbbellRow:
    """덤벨 한 줄(줄 이름 · 기간 합계 현재 · 비교)."""

    label: str
    current: float
    comparison: float

    @property
    def difference(self) -> float:
        return self.current - self.comparison

    @property
    def increased(self) -> bool:
        """색 방향 — 그림 함수의 잇는 선과 같은 가름(같으면 늘어난 쪽)."""
        return self.current >= self.comparison


def _dumbbell_rows(spec: Mapping[str, Any], ctx: TouchContext) -> list[_DumbbellRow] | None:
    """그림이 그린 덤벨 줄(거른 줄 — 위에서부터 차이 큰 순). 그림 줄 이름과 어긋나면 None."""
    from capa_simulation.components.plan_comparison_dumbbell import (
        COMPARISON_NAME,
        CURRENT_NAME,
        ROW_LABEL_COLUMN,
    )

    rows, _dropped = comparison_rows(ctx.frames.plan_detail().comparison_rows)
    if rows is None or rows.empty:
        return None
    made = [
        _DumbbellRow(str(label), float(current), float(comparison))
        for label, current, comparison in zip(
            rows[ROW_LABEL_COLUMN], rows[CURRENT_NAME], rows[COMPARISON_NAME], strict=True
        )
    ]
    data = list(spec.get("data") or [])
    drawn = {
        str(label)
        for index in roles("dumbbell", spec)["comparison"]
        for label in _array(data[index].get("y"))
    }
    if drawn != {row.label for row in made}:
        return None
    return made


# L2a 칸 — hc-plan-ra 라 숫자 오른쪽 맞춤
def plan_right_align(spec: Spec, ctx: TouchContext) -> Spec:
    """값 글을 칸 오른쪽 안쪽(칸 x + `PLAN_RIGHT_INSET`, 점 왼쪽 글 `middle left`)으로, 차이 보기
    증감 주석도 같은 오른쪽 끝(`xanchor: right`)으로 옮긴다. 머리 달 이름은 가운데 그대로다. 자르는
    축에 따로 선 넘치는 긴 값 글(`other`)도 가운데 그대로다 — 오른쪽으로 붙이면 앞자리가 칸 왼쪽
    경계에서 잘려 끝자리만 남은 온전한 작은 수로 읽힌다(가운데면 양끝이 함께 잘려 잘림이 보임)."""
    data = list(spec.get("data") or [])
    targets = roles("plan_detail.months", spec)["value_text"]
    columns = _plan_column_count(spec)
    if not targets or columns is None:
        return {**spec}
    for index in targets:
        trace = data[index]
        data[index] = {
            **trace,
            "x": [_plan_column(float(x)) + PLAN_RIGHT_INSET for x in _array(trace.get("x"))],
            "textposition": "middle left",
        }
    out: Spec = {**spec, "data": data}
    layout = spec.get("layout") or {}
    if layout.get("annotations"):
        out["layout"] = {
            **layout,
            "annotations": [
                {
                    **note,
                    "x": (_plan_column(float(note["x"]) * columns) + PLAN_RIGHT_INSET) / columns,
                    "xanchor": "right",
                }
                if _plan_delta_note(note)
                else note
                for note in layout["annotations"]
            ],
        }
    return out


def _plan_delta_note(note: Mapping[str, Any]) -> bool:
    """차이 보기 증감 주석(값 아래 — 칸 가운데 · 위 모서리 기준 `yshift`)인가."""
    return (
        note.get("xref") == "paper"
        and note.get("xanchor") == "center"
        and "yshift" in note
        and not note.get("showarrow")
    )


# L2a 칸 — hc-plan-na 나 빈 칸에 「–」
# 계획이 없는 칸(그림이 값 글을 비운 칸 — 없음 · 0)의 글.
PLAN_BLANK_TEXT: Final = "–"


def plan_blanks(spec: Spec, ctx: TouchContext) -> Spec:
    """계획이 없는 칸(그림이 값 글을 비운 칸 — 없음 · 0, 달 · 연 합계 모두)에 옅은 「–」 를 적는다.
    새 trace 를 두지 않고 값 글 trace 에 점으로 더하며(점 배열 꼬리), 글 색은 점마다(값 = 지금 색,
    「–」 = `TEXT_MUTED`, 과거 칸은 `TEXT` — 과거 칸 바탕 위 `TEXT_MUTED` 는 밝음에서 4.5:1 아래)다.
    가로 자리는 있는 값 글 점을 따른다(라 를 걷으면 가운데). 차이 보기에서도 값 자리에만 적는다 —
    증감 줄 자리는 비운다."""
    from capa_simulation.design import tokens

    found = roles("plan_detail.months", spec)
    grid = _plan_grid(spec, ctx)
    if len(found["value_text"]) != 1 or grid is None:
        return {**spec}
    blanks = [
        (column, row)
        for column, values in enumerate(_plan_value_cells(ctx))
        for row, text in enumerate(values)
        if not text
    ]
    if not blanks:
        return {**spec}
    data = list(spec.get("data") or [])
    [index] = found["value_text"]
    trace = data[index]
    xs = _array(trace.get("x"))
    if xs:
        offset = float(xs[0]) - _plan_column(float(xs[0]))
    else:
        offset = PLAN_RIGHT_INSET if trace.get("textposition") == "middle left" else 0.5
    font = dict(trace.get("textfont") or {})
    ink = font.get("color")
    inks = list(ink) if isinstance(ink, list) else [ink] * len(xs)
    added = len(blanks)
    months = list(ctx.done.month_labels)
    past = set(ctx.done.past_month_labels or ())
    dash_inks = [
        tokens.TEXT if months[column] in past else tokens.TEXT_MUTED for column, _ in blanks
    ]
    grown: Spec = {
        **trace,
        "x": [*xs, *(column + offset for column, _ in blanks)],
        "y": [*_array(trace.get("y")), *(grid.value_y(row) for _, row in blanks)],
        "text": [*_array(trace.get("text")), *([PLAN_BLANK_TEXT] * added)],
        "textfont": {**font, "color": [*inks, *dash_inks]},
    }
    if "customdata" in trace:
        grown["customdata"] = [*_array(trace.get("customdata")), *([None] * added)]
    data[index] = grown
    return {**spec, "data": data}


# L2a 칸 — hc-plan-da 다 차이 보기 칸 바탕
# 바뀐 비율(|차이| ÷ max(|지금|, |비교|, 1))이 `PLAN_TINT_FULL_RATIO` 에 닿으면 가장 진하다.
# 불투명은 바닥 `PLAN_TINT_FLOOR` 에서 테마 상한까지 — 상한은 칠하는 어느 바탕(줄무늬 둘 · 연
# 합계) 위에서도 칸 안 증감 글이 4.5:1 을 지키는 데까지다(밝음은 연 합계 칸 위 주황 글이 0.20 에서
# 4.5 아래라 0.15).
PLAN_TINT_FLOOR: Final = 0.05
PLAN_TINT_FULL_RATIO: Final = 0.20
PLAN_TINT_CAP: Final[Mapping[str, float]] = {"light": 0.15, "dark": 0.20}


def plan_tint_opacity(ratio: float, mode: str) -> float:
    """바뀐 비율 → 칸 바탕 불투명(바닥 ~ 테마 상한, 소수 넷째 자리)."""
    cap = PLAN_TINT_CAP[mode]
    reach = min(1.0, max(0.0, ratio) / PLAN_TINT_FULL_RATIO)
    return round(PLAN_TINT_FLOOR + (cap - PLAN_TINT_FLOOR) * reach, 4)


def plan_diff_tint(spec: Spec, ctx: TouchContext) -> Spec:
    """표 보기가 차이 · % 차이일 때 칸마다 바탕 사각형 — 줄어든 칸 `DELTA_DECREASE`, 늘어난 칸
    `DELTA_INCREASE`(증감 글과 같은 토큰) + `opacity`.

    칠하는 칸은 데이터 차이가 있는 칸 전부다(견줄 달 · 연 합계는 견줄 달의 합 · 없는 쪽은 0 · 화면
    단위 |차이| 0.5 이상). 그래서 양쪽에 있는 줄에서 현재가 없음 · 0 으로 떨어진 칸(그림이 증감
    글을 적지 않는 칸)도 칠한다. % 차이 보기도 같은 칸을 칠한다 — 비교가 0 이거나 「0.00%」 라 %
    글이 비는 칸도 칠한다. 숫자는 데이터에서 읽고 그림에서는 칸 자리만 읽는다. 도형은
    `layout.shapes` 끝에 `below` 로 더한다 — 줄 바탕 사각형 위 · 글 trace 아래."""
    from capa_simulation.api.home_view import TABLE_VIEW_VALUE, applied_view
    from capa_simulation.components.home_plan_detail_figures import _compared_amounts
    from capa_simulation.design import tokens

    tables = ctx.frames.plan_detail()
    if applied_view(ctx.done, "plan") == TABLE_VIEW_VALUE or tables.comparison_detail is None:
        return {**spec}
    grid = _plan_grid(spec, ctx)
    if grid is None:
        return {**spec}
    rects: list[dict[str, Any]] = []
    for column, month in enumerate(ctx.done.month_labels):
        amounts = _compared_amounts(
            tables.detail,
            tables.comparison_detail,
            month,
            gap_month_labels=ctx.done.gap_month_labels,
            year_total_labels=ctx.done.year_total_labels,
        )
        if amounts is None:
            continue
        for row, (current, before) in enumerate(zip(*amounts, strict=True)):
            difference = current - before
            if abs(difference) < 0.5:
                continue
            ratio = abs(difference) / max(abs(current), abs(before), 1.0)
            rects.append(
                {
                    "type": "rect",
                    **grid.cell(row, column),
                    "xref": "paper",
                    "yref": "paper",
                    "fillcolor": (
                        tokens.DELTA_DECREASE if difference < 0 else tokens.DELTA_INCREASE
                    ),
                    "opacity": plan_tint_opacity(ratio, ctx.mode),
                    "line": {"width": 0},
                    "layer": "below",
                }
            )
    if not rects:
        return {**spec}
    layout = spec.get("layout") or {}
    return {**spec, "layout": {**layout, "shapes": [*(layout.get("shapes") or []), *rects]}}


# L2a 칸 — hc-cmp-ga 가 차이 없는 줄 빼기
# 「차이 없음 n줄」 오른쪽 끝을 그림 칸 오른쪽 끝에서 안쪽으로 띄우는 틈(px) — 여백의 「차이」 열
# 머리와 한 낱말로 붙어 읽히지 않게 한다.
DUMBBELL_NOTE_INSET_PX: Final = 24


def _difference_shows(value: float) -> bool:
    """차이가 덤벨 표시 꼴(`DIFFERENCE_TEXT_FORMAT` — 정수 어림)로 0 이 아닌가."""
    from capa_simulation.components.plan_comparison_dumbbell import DIFFERENCE_TEXT_FORMAT

    return float(DIFFERENCE_TEXT_FORMAT.format(float(value)).replace(",", "")) != 0


def dumbbell_same_count(ctx: TouchContext) -> int:
    """견준 분류 가운데 덤벨 표시 꼴로 차이가 0 인 분류 수.

    정확히 0 인 분류(`plan_comparison_rows` 가 줄로 내지 않음 — 견준 분류 수 − 줄 수)와 소수점
    찌꺼기 줄(「+0 · −0」 — `comparison_rows` 가 뺌)의 합이다. 덤벨과 같은 두 세부수량 · 같은 견줄
    달로 줄 수 제한 없이 세므로, 차이가 있지만 위 `DEFAULT_TOP_N` 줄 밖이라 그리지 않은 분류는 세지
    않는다. 견준 분류는 덤벨 줄 이름 칸(`part_merged_columns`)의 두 쪽 합집합이다."""
    import pandas as pd

    from capa_simulation.components import plan_comparison_dumbbell as dumbbell
    from capa_simulation.services.product_parts import part_merged_columns

    done = ctx.done
    current, comparison = done.production_detail, done.comparison_detail
    if current is None or comparison is None:
        return 0
    dimensions = list(done.plan_detail_dimensions)
    keys, current_keyed = part_merged_columns(current, dimensions)
    _, comparison_keyed = part_merged_columns(comparison, dimensions)
    frames = (current_keyed, comparison_keyed)
    if not keys or any(key not in frame.columns for frame in frames for key in keys):
        return 0
    categories = len(
        pd.concat([frame[keys] for frame in frames], ignore_index=True)
        .astype("string")
        .drop_duplicates()
    )
    rows = dumbbell.plan_comparison_rows(
        current,
        comparison,
        dimensions=dimensions,
        top_n=max(1, categories),
        months=done.gap_month_labels,
    )
    if rows is None:
        return categories
    differences = list(rows[dumbbell.DIFFERENCE_COLUMN])
    residue = sum(not _difference_shows(value) for value in differences)
    return max(0, categories - len(differences)) + residue


def dumbbell_note(spec: Spec, ctx: TouchContext) -> Spec:
    """차이 없는 분류(`dumbbell_same_count` — 정확히 0 + 화면 단위 0)가 있으면 범례 줄 오른쪽
    (그림 칸 오른쪽 끝에서 `DUMBBELL_NOTE_INSET_PX` 안쪽)에 「차이 없음 n줄」(`TEXT_MUTED` 12px)."""
    from capa_simulation.design import tokens

    same = dumbbell_same_count(ctx)
    if same <= 0:
        return {**spec}
    note = {
        "x": 1,
        "y": 1,
        "xref": "paper",
        "yref": "paper",
        "xanchor": "right",
        "yanchor": "bottom",
        "xshift": -DUMBBELL_NOTE_INSET_PX,
        "showarrow": False,
        "text": f"차이 없음 {same}줄",
        "font": {"size": 12, "color": tokens.TEXT_MUTED, "family": tokens.FONT_FAMILY},
    }
    layout = spec.get("layout") or {}
    return {**spec, "layout": {**layout, "annotations": [*(layout.get("annotations") or []), note]}}


# L2a 칸 — hc-cmp-da 다 차이 값 열 고정
# 차이 열 — 오른쪽 여백(px)과 그림 칸 오른쪽 끝에서 띄우는 틈(px), 머리 글.
DUMBBELL_COLUMN_MARGIN_PX: Final = 150
DUMBBELL_COLUMN_SHIFT_PX: Final = 14
DUMBBELL_COLUMN_HEADER: Final = "차이"


def dumbbell_column_text(row: _DumbbellRow) -> str:
    """차이 열 한 줄 — 차이(굵게 · 덤벨 표시 꼴 그대로)와 비교 대비 %(한 자리 · `TEXT_MUTED` —
    비교가 0 인 줄은 적지 않음)."""
    from capa_simulation.components.plan_comparison_dumbbell import DIFFERENCE_TEXT_FORMAT
    from capa_simulation.design import tokens

    text = f"<b>{DIFFERENCE_TEXT_FORMAT.format(row.difference)}</b>"
    if row.comparison == 0:
        return text
    percent = row.difference / row.comparison * 100
    return f'{text}  <span style="color:{tokens.TEXT_MUTED}">{percent:+.1f}%</span>'


def dumbbell_column(spec: Spec, ctx: TouchContext) -> Spec:
    """점 옆 차이 글을 걷고 오른쪽 여백(`DUMBBELL_COLUMN_MARGIN_PX`)에 「차이」 머리 + 줄마다 차이 ·
    % 한 열을 둔다(글 색 = 증감 방향 — 늘면 `DELTA_INCREASE`, 줄면 `DELTA_DECREASE`). 숫자는 덤벨
    줄에서 읽는다(그림 글에서 거꾸로 읽지 않음)."""
    from capa_simulation.design import tokens

    rows = _dumbbell_rows(spec, ctx)
    found = roles("dumbbell", spec)
    if rows is None or len(found["current"]) != 1:
        return {**spec}
    data = list(spec.get("data") or [])
    [current] = found["current"]
    data[current] = {
        **{key: value for key, value in data[current].items() if key != "text"},
        "mode": "markers",
    }
    place = {
        "x": 1,
        "xref": "paper",
        "xanchor": "left",
        "xshift": DUMBBELL_COLUMN_SHIFT_PX,
        "showarrow": False,
    }
    header = {
        **place,
        "y": 1,
        "yref": "paper",
        "yanchor": "bottom",
        "text": f"<b>{DUMBBELL_COLUMN_HEADER}</b>",
        "font": {"size": 12, "color": tokens.TEXT_MUTED, "family": tokens.FONT_FAMILY},
    }
    column = [
        {
            **place,
            "y": row.label,
            "yref": "y",
            "yanchor": "middle",
            "text": dumbbell_column_text(row),
            "font": {
                "size": 12,
                "color": tokens.DELTA_INCREASE if row.increased else tokens.DELTA_DECREASE,
                "family": tokens.FONT_FAMILY_NUMERIC,
            },
        }
        for row in rows
    ]
    layout = spec.get("layout") or {}
    return {
        **spec,
        "data": data,
        "layout": {
            **layout,
            "margin": {**(layout.get("margin") or {}), "r": DUMBBELL_COLUMN_MARGIN_PX},
            "annotations": [*(layout.get("annotations") or []), header, *column],
        },
    }


# L2a 칸 — hc-cmp-ra 라 화살표 · 줄 안내선
# 화살표 머리 · 꼬리가 점 둘레에서 멈추는 틈(px — 현재 점 지름 10 · 비교 점 9 의 반 + 1).
DUMBBELL_ARROW_STANDOFF_PX: Final = 6


def dumbbell_arrows(spec: Spec, ctx: TouchContext) -> Spec:
    """줄마다 비교 ○ → 현재 ● 를 잇는 선 도형을 걷고 화살표 주석(색 = 증감 방향)과 옅은 가로
    안내선(`BORDER` 1px · `below`)을 둔다. 점 꼴(비교 속 빈 원 · 현재 채운 원)은 그대로다."""
    from capa_simulation.design import tokens

    rows = _dumbbell_rows(spec, ctx)
    if rows is None:
        return {**spec}
    labels = {row.label for row in rows}
    layout = spec.get("layout") or {}
    kept = [shape for shape in layout.get("shapes") or [] if not _dumbbell_link(shape, labels)]
    guides = [
        {
            "type": "line",
            "xref": "paper",
            "x0": 0,
            "x1": 1,
            "yref": "y",
            "y0": row.label,
            "y1": row.label,
            "line": {"color": tokens.BORDER, "width": 1},
            "layer": "below",
        }
        for row in rows
    ]
    arrows = [
        {
            "x": row.current,
            "y": row.label,
            "ax": row.comparison,
            "ay": row.label,
            "xref": "x",
            "yref": "y",
            "axref": "x",
            "ayref": "y",
            "text": "",
            "showarrow": True,
            "arrowhead": 2,
            "arrowwidth": 1.5,
            "arrowcolor": tokens.DELTA_INCREASE if row.increased else tokens.DELTA_DECREASE,
            "standoff": DUMBBELL_ARROW_STANDOFF_PX,
            "startstandoff": DUMBBELL_ARROW_STANDOFF_PX,
        }
        for row in rows
    ]
    return {
        **spec,
        "layout": {
            **layout,
            "shapes": [*kept, *guides],
            "annotations": [*(layout.get("annotations") or []), *arrows],
        },
    }


def _dumbbell_link(shape: Mapping[str, Any], labels: set[str]) -> bool:
    """그림 함수가 줄마다 그은 비교 → 현재 잇는 선(가로 선 · 데이터 축 · 줄 이름 y)인가."""
    return (
        shape.get("type") == "line"
        and shape.get("xref", "x") == "x"
        and shape.get("yref", "y") == "y"
        and shape.get("y0") == shape.get("y1")
        and str(shape.get("y0")) in labels
    )


# ---- L1 생산계획 LOB 덩이 ----


# ---- L2b 요약 ----


# ---- L3 주요공정 · 상세 B/N ----


# --------------------------------------------------------------------------- 카드 손질 차례 표
# 함수 자리(위 갈래 머리) 뒤에 둔다 — 표가 부를 함수가 먼저 서야 한다. 갈래는 제 묶음 안에만
# 카드마다 한 줄씩 단다(묶음 안 차례는 그 갈래가 정함). 이음 두 줄은 고치지 않는다 — 라벨 칸
# 줄임(L0b)이 라벨 글 더하기(L1 · L3)보다 먼저, marks(L0a)가 새 덩이 맨 앞이다. 묶음 사이 주석 한
# 줄은 지우지 않는다 — 나란한 두 갈래가 이웃 묶음을 채워도 합칠 때 줄이 맞닿지 않게 하는 칸막이다.
# 손질 묶음 L0b — 라벨 칸 200 · 띠 40
TOUCHES_L0B: tuple[Touch, ...] = ()
# 손질 묶음 L1 — 생산계획 LOB 덩이
TOUCHES_L1: tuple[Touch, ...] = ()
# 손질 묶음 L2a — 계획 세부수량 · 덤벨
TOUCHES_L2A: tuple[Touch, ...] = (
    # hc-plan-ra 라 숫자 오른쪽 맞춤(먼저 — 나 의 「–」 가 이 가로 자리를 따름)
    Touch("hc-plan-ra", "plan_detail.months", plan_right_align),
    # hc-plan-na 나 빈 칸에 「–」
    Touch("hc-plan-na", "plan_detail.months", plan_blanks),
    # hc-plan-da 다 차이 보기 칸 바탕
    Touch("hc-plan-da", "plan_detail.months", plan_diff_tint),
    # hc-cmp-ga 가 차이 없는 줄 빼기(줄 거르기는 `comparison_rows`)
    Touch("hc-cmp-ga", "dumbbell", dumbbell_note),
    # hc-cmp-da 다 차이 값 열 고정
    Touch("hc-cmp-da", "dumbbell", dumbbell_column),
    # hc-cmp-ra 라 화살표 · 줄 안내선
    Touch("hc-cmp-ra", "dumbbell", dumbbell_arrows),
)
# 손질 묶음 L3 — 주요공정 · 상세 B/N
TOUCHES_L3: tuple[Touch, ...] = ()
# 손질 이음(고치지 않음)
TOUCHES: tuple[Touch, ...] = (*TOUCHES_L0B, *TOUCHES_L1, *TOUCHES_L2A, *TOUCHES_L3)

# 새 덩이 묶음 L0a — marks(이음 맨 앞)
EXTRA_L0A: tuple[Extra, ...] = ()
# 새 덩이 묶음 L1 — 범례 · 생산계획 LOB 보기 · 제품 비중 범례
EXTRA_L1: tuple[Extra, ...] = ()
# 새 덩이 묶음 L2b — 요약
EXTRA_L2B: tuple[Extra, ...] = ()
# 새 덩이 묶음 L3 — 상세 B/N 접기
EXTRA_L3: tuple[Extra, ...] = ()
# 새 덩이 이음(고치지 않음)
EXTRA_BLOCKS: tuple[Extra, ...] = (*EXTRA_L0A, *EXTRA_L1, *EXTRA_L2B, *EXTRA_L3)
