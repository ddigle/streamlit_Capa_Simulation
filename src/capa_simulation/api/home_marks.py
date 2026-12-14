# Purpose: HOME 월 그림 칸 자리 · 판정 · 이번 달을 손질 뒤 그림과 계산에서 재어 겹층 재료로 싣는다.

"""HOME 겹층 재료(`home/marks` — 새 덩이, 지금 앱 짝 없음).

화면은 월 그림 위에 겹층(옅은 막 · 테 · 띠 · 작은 값 글)을 그림 그릇과 따로 얹는다. 그 자리(px) ·
판정 · 이번 달은 **손질 뒤** 그림 사전(`home_touch.extras` 가 넘김)과 계산 결과에서 잰다.

- **자리**: 그림 왼쪽 위 기준 px, 그림마다 따로. 축 `range` · `domain` · 여백 · `height` · 막대
  `width` · `base` 로 센다(그림 색 · trace 자리 번호는 보지 않음 — trace 는 `home_touch.roles` 로
  찾는다).
  - `lob`: 생산계획 LOB B/N 막대 — 달 칸마다 값 막대 · 증감 조각 · 테(확보율 보정 켬)를 합친 상자
    하나(값 끝은 축 범위로 자름).
  - `top5`: B/N Top 5 막대 칸 — `home_lob_figures.top5_bar_targets` 와 같은 셈(막대 폭 × 막대 띠 +
    드리운 공정명 띠).
  - `key` · `bn`: 주요공정 · 상세 B/N 칸 — 표적 막대(`hit` — 칸 전체라 보이는 막대 꼴이 바뀌어도
    그대로).
- **값 · 판정은 데이터에서**: 칸의 (달 칸 번호, 순위 · 줄)로 계산 결과(`frames` · `done`)의 그
  공정 · 확보율을 찾고, 판정은 `thresholds.status(rate, month)` 다(그림 색에서 거꾸로 읽지 않음).
  계산 달이 아닌 칸(과거 실적 · 연 합계)과 확보율이 없는 칸은 판정 `None` 이다.
- `process` 는 **원 공정 이름**(계산 · 이동 정보의 공정 — 표시 이름이 아님)이다. 같은 공정 찾기 ·
  이동 정보(`link` 첫 칸)와 맞댈 때 이 값을 쓴다.
- `rate` 는 그림 값 글 꼴(「96%」), `link` 는 공정 Capa 상세 이동 정보 일곱 칸(`top5.keys` 의 `link`
  와 같음 — 이동이 없는 칸은 `None`).
- `now` 는 요청의 업무 오늘(`ctx.today`)이 든 달이 월 축에 있으면 그 칸 번호 · 달 글, 없으면 `None`.
- `lob_label` 은 라벨 칸 「생산계획 LOB」 행 자리(라벨 그림 기준 px — 폭은 라벨 칸 폭).

응답을 작게 두려고 칸은 배열의 배열이다 — 줄 꼴은 `cols`, `top5` · `bn` 줄은 끝에 순위가 하나 더
붙는다.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, Literal, TypedDict

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.home_touch import TouchContext

Spec = dict[str, Any]
Box4 = tuple[float, float, float, float]
COLS: Final = ("m", "process", "verdict", "rate", "x", "y", "w", "h", "link")
# 이동 정보 칸 수(`process_detail_state.HOME_CELL_LINK_FIELDS`) — 표적 customdata 끝.
LINK_WIDTH: Final = 7


class Now(TypedDict):
    m: int
    label: str


class Box(TypedDict):
    x: float
    y: float
    w: float
    h: float


class Marks(TypedDict):
    """`home/marks` 덩이 꼴 — 줄 꼴(`cols`) · 그림마다 칸(`lob` · `top5` · `key` · `bn` — `top5` ·
    `bn` 은 끝에 순위) · 이번 달(`now` — 축에 없으면 None) · 라벨 칸 「생산계획 LOB」 행 자리
    (`lob_label`)."""

    cols: list[str]
    lob: list[list[Any]]
    top5: list[list[Any]]
    key: list[list[Any]]
    bn: list[list[Any]]
    now: Now | None
    lob_label: Box | None


def marks(specs: Mapping[str, Spec | None], ctx: TouchContext) -> dict[str, Any]:
    """손질 뒤 그림 사전 모음 → 겹층 재료."""
    from capa_simulation.services.month_columns import month_label

    labels = [str(label) for label in ctx.done.month_labels]
    calculated = {month_label(int(month)) for month in ctx.done.calculated_months}
    judge = _Judge(labels, calculated, ctx)
    made: Marks = {
        "cols": list(COLS),
        "lob": _lob_rows(specs.get("lob.months"), judge),
        "top5": _top5_rows(specs.get("lob.months"), judge),
        "key": _key_rows(specs.get("key_process.months"), judge),
        "bn": _bn_rows(specs.get("bottleneck.months"), judge),
        "now": _now(labels, ctx),
        "lob_label": _lob_label(specs.get("lob.labels"), ctx.label_width),
    }
    return dict(made)


# --------------------------------------------------------------------------- 판정 · 값
@dataclass(frozen=True)
class _Cell:
    process: str | None
    rate: float | None
    month: int | None


class _Judge:
    """달 칸 번호 · 계산 칸 → 줄 앞 넷(m · process · verdict · rate)."""

    def __init__(self, labels: list[str], calculated: set[str], ctx: TouchContext) -> None:
        self.labels = labels
        self.calculated = calculated
        self.ctx = ctx

    def label(self, m: int) -> str | None:
        return self.labels[m] if 0 <= m < len(self.labels) else None

    def row(self, m: int, cell: _Cell | None) -> list[Any]:
        if cell is None:
            return [m, None, None, None]
        verdict = None
        if cell.rate is not None and cell.month is not None and self.label(m) in self.calculated:
            verdict = self.ctx.done.thresholds.status(cell.rate, cell.month)
        rate = None if cell.rate is None else f"{cell.rate:.0%}"
        return [m, cell.process, verdict, rate]


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _process(value: Any) -> str | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    text = str(value).strip()
    return text if text and text != "<NA>" else None


def _cells(
    frame: pd.DataFrame | None, by: Literal["순위", "공정"] | None = None
) -> dict[tuple[Any, ...], _Cell]:
    """계산 표 → (년월 글[, 순위 · 공정]) → 공정 · 확보율 · 계산 달."""
    from capa_simulation.services.month_columns import month_label

    out: dict[tuple[Any, ...], _Cell] = {}
    if frame is None or frame.empty:
        return out
    months = frame["생산계획년월"].tolist()
    processes = frame["공정"].tolist()
    rates = frame["확보율"].tolist()
    ranks = frame["순위"].tolist() if by == "순위" else [None] * len(months)
    for month, process, rate, rank in zip(months, processes, rates, ranks, strict=True):
        parsed = _number(month)
        if parsed is None:
            continue
        cell = _Cell(_process(process), _number(rate), int(parsed))
        extra: tuple[Any, ...] = ()
        if by == "순위":
            number = _number(rank)
            extra = (None if number is None else int(number),)
        elif by == "공정":
            extra = (cell.process,)
        out[(month_label(int(parsed)), *extra)] = cell
    return out


# --------------------------------------------------------------------------- 자리 셈
def _values(value: Any) -> list[Any]:
    """trace 배열 칸 → 목록(plotly 가 numpy 배열을 실은 `{"dtype", "bdata"}` 꼴이면 풀어서)."""
    if isinstance(value, Mapping) and "bdata" in value:
        import base64

        import numpy as np

        array = np.frombuffer(base64.b64decode(value["bdata"]), dtype=np.dtype(value["dtype"]))
        if "shape" in value:
            array = array.reshape([int(size) for size in str(value["shape"]).split(",")])
        return list(array.tolist())
    if isinstance(value, (list, tuple)):
        return list(value)
    return []


def _per_point(value: Any, count: int, default: Any) -> list[Any]:
    """막대 칸(`width` · `base` · `offset`) — 스칼라면 점마다 같은 값."""
    if value is None:
        return [default] * count
    if isinstance(value, (int, float)):
        return [value] * count
    listed = _values(value)
    return [listed[index] if index < len(listed) else default for index in range(count)]


def _px(value: float) -> float | int:
    rounded = round(value, 2)
    return int(rounded) if rounded == int(rounded) else rounded


Axis = tuple[float, float, float, float]


@dataclass(frozen=True)
class _Plot:
    """그림 하나의 px 셈(그림 왼쪽 위 기준)."""

    layout: Mapping[str, Any]
    left: float
    top: float
    plot_width: float
    plot_height: float

    @classmethod
    def of(cls, spec: Mapping[str, Any], width: float | None = None) -> _Plot | None:
        layout = spec.get("layout") or {}
        height = _number(layout.get("height"))
        width = _number(layout.get("width")) if width is None else width
        if height is None or width is None:
            return None
        margin = layout.get("margin") or {}
        left, right = _number(margin.get("l")) or 0.0, _number(margin.get("r")) or 0.0
        top, bottom = _number(margin.get("t")) or 0.0, _number(margin.get("b")) or 0.0
        return cls(layout, left, top, width - left - right, height - top - bottom)

    def axis(self, name: str) -> Axis | None:
        """축 이름(`x` · `x2` · `y` …) → 범위 둘 · 자리(domain) 둘. 범위가 없으면 None."""
        found = self.layout.get(f"{name[0]}axis{name[1:]}") or {}
        span = found.get("range")
        if not isinstance(span, (list, tuple)) or len(span) != 2:
            return None
        start, end = _number(span[0]), _number(span[1])
        if start is None or end is None or start == end:
            return None
        domain = found.get("domain") or (0.0, 1.0)
        return start, end, float(domain[0]), float(domain[1])

    def x(self, value: float, axis: Axis) -> float:
        start, end, low, high = axis
        return self.left + (low + (value - start) / (end - start) * (high - low)) * self.plot_width

    def y(self, value: float, axis: Axis) -> float:
        start, end, low, high = axis
        share = low + (value - start) / (end - start) * (high - low)
        return self.top + (1 - share) * self.plot_height


def _clip(value: float, axis: Axis) -> float:
    low, high = sorted(axis[:2])
    return min(max(value, low), high)


@dataclass(frozen=True)
class _Bar:
    """막대 점 하나 — 놓인 자리(세운 막대 x · 누운 막대 y) · 값 시작(`base`) · px 상자 ·
    customdata."""

    at: float
    start: float
    box: Box4
    custom: Any


def _bars(plot: _Plot, trace: Mapping[str, Any]) -> Iterator[_Bar]:
    """막대 trace 의 점마다 px 상자(왼 · 위 · 오른 · 아래 — 값 끝은 축 범위로 자름)."""
    flat = trace.get("orientation") == "h"
    x_axis = plot.axis(str(trace.get("xaxis") or "x"))
    y_axis = plot.axis(str(trace.get("yaxis") or "y"))
    if x_axis is None or y_axis is None:
        return
    places = _values(trace.get("y" if flat else "x"))
    lengths = _values(trace.get("x" if flat else "y"))
    count = min(len(places), len(lengths))
    widths = _per_point(trace.get("width"), count, 0.8)
    bases = _per_point(trace.get("base"), count, 0.0)
    offsets = _per_point(trace.get("offset"), count, None)
    customs = list(trace.get("customdata") or [])
    for index in range(count):
        place, length = _number(places[index]), _number(lengths[index])
        thick, base = _number(widths[index]), _number(bases[index]) or 0.0
        if place is None or length is None or thick is None:
            continue
        offset = _number(offsets[index])
        near = place - thick / 2 if offset is None else place + offset
        far = near + thick
        low, high = sorted((base, base + length))
        if flat:
            left, right = plot.x(_clip(low, x_axis), x_axis), plot.x(_clip(high, x_axis), x_axis)
            top, bottom = plot.y(far, y_axis), plot.y(near, y_axis)
        else:
            left, right = plot.x(near, x_axis), plot.x(far, x_axis)
            top, bottom = plot.y(_clip(high, y_axis), y_axis), plot.y(_clip(low, y_axis), y_axis)
        box = (min(left, right), min(top, bottom), max(left, right), max(top, bottom))
        custom = customs[index] if index < len(customs) else None
        yield _Bar(place, base, box, custom)


def _union(boxes: Sequence[Box4]) -> Box4:
    return (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )


def _place(box: Box4) -> list[float | int]:
    left, top, right, bottom = box
    return [_px(left), _px(top), _px(right - left), _px(bottom - top)]


def _link(custom: Any) -> list[Any] | None:
    if not isinstance(custom, (list, tuple)) or len(custom) < LINK_WIDTH:
        return None
    tail = list(custom[-LINK_WIDTH:])
    return tail if tail[0] is not None else None


def _role_bars(
    name: str, spec: Mapping[str, Any], plot: _Plot, wanted: Sequence[str]
) -> list[tuple[str, _Bar]]:
    from capa_simulation.api.home_touch import roles

    found = roles(name, spec)
    data = list(spec.get("data") or [])
    return [
        (role, bar)
        for role in wanted
        for index in found.get(role, [])
        for bar in _bars(plot, data[index])
    ]


# --------------------------------------------------------------------------- 그림마다
def _lob_rows(spec: Spec | None, judge: _Judge) -> list[list[Any]]:
    """생산계획 LOB B/N 막대 — 달 칸마다 값 막대 · 증감 조각 · 테를 합친 상자 하나."""
    plot = None if spec is None else _Plot.of(spec)
    if spec is None or plot is None:
        return []
    boxes: dict[int, list[Box4]] = {}
    links: dict[int, list[Any] | None] = {}
    for role, bar in _role_bars("lob.months", spec, plot, ("lob_bar", "lob_delta", "lob_ring")):
        m = round(bar.at)
        boxes.setdefault(m, []).append(bar.box)
        if role == "lob_bar":
            links[m] = _link(bar.custom)
    cells = _cells(judge.ctx.frames.lob().bottleneck_capacity)
    rows = []
    for m in sorted(boxes):
        cell = cells.get((judge.label(m),))
        rows.append([*judge.row(m, cell), *_place(_union(boxes[m])), links.get(m)])
    return rows


def _top5_rows(spec: Spec | None, judge: _Judge) -> list[list[Any]]:
    """B/N Top 5 막대 칸 — `top5_bar_targets` 와 같은 셈(막대 폭 × 막대 띠 + 공정명 띠). 순위는 그
    달 막대의 x 차례(순위 1 이 왼쪽)."""
    from capa_simulation.components.home_dimensions import (
        LOB_PLOT_AREA_HEIGHT_PX,
        LOB_TOP5_LABEL_ZONE_PX,
        LOB_TOP_MARGIN_PX,
    )

    plot = None if spec is None else _Plot.of(spec)
    zone = None if plot is None else plot.axis("y2")
    if spec is None or plot is None or zone is None:
        return []
    low, high = zone[2], zone[3]
    top = LOB_TOP_MARGIN_PX + (1 - high) * LOB_PLOT_AREA_HEIGHT_PX
    height = (high - low) * LOB_PLOT_AREA_HEIGHT_PX + LOB_TOP5_LABEL_ZONE_PX
    edges: dict[float, list[tuple[float, float]]] = {}
    links: dict[float, list[Any] | None] = {}
    for role, bar in _role_bars("lob.months", spec, plot, ("top5_bar", "top5_delta", "top5_ring")):
        at = round(bar.at, 6)
        edges.setdefault(at, []).append((bar.box[0], bar.box[2]))
        if role == "top5_bar":
            links[at] = _link(bar.custom)
    by_month: dict[int, list[float]] = {}
    for at in sorted(edges):
        by_month.setdefault(round(at), []).append(at)
    cells = _cells(judge.ctx.frames.lob().monthly_top5, "순위")
    rows = []
    for m, places in sorted(by_month.items()):
        for rank, at in enumerate(places, start=1):
            cell = cells.get((judge.label(m), rank))
            left = min(edge for edge, _ in edges[at])
            right = max(edge for _, edge in edges[at])
            box = (left, top, right, top + height)
            rows.append([*judge.row(m, cell), *_place(box), links.get(at), rank])
    return rows


def _grid_hits(
    name: str, spec: Spec | None, header: float, row_height: float
) -> list[tuple[int, int, _Bar]]:
    """주요공정 · 상세 B/N 표적 칸 → (달 칸 번호, 줄 번호 — 머리 아래 0 부터, 칸), 달 · 줄 차례.
    「데이터 1 = 1px」 그림이라 y 축 범위 위끝이 표 높이다."""
    plot = None if spec is None else _Plot.of(spec)
    axis = None if plot is None else plot.axis("y")
    if spec is None or plot is None or axis is None:
        return []
    table_height = max(axis[:2])
    out = []
    for _, bar in _role_bars(name, spec, plot, ("hit",)):
        row = (table_height - header - bar.at) / row_height - 0.5
        out.append((round(bar.start), round(row), bar))
    return sorted(out, key=lambda hit: hit[:2])


def _key_rows(spec: Spec | None, judge: _Judge) -> list[list[Any]]:
    """주요공정 칸 — 줄은 고른 공정 차례(`applied_key_processes`)."""
    from capa_simulation.components.home_dimensions import (
        KEY_PROCESS_HEADER_HEIGHT_PX,
        KEY_PROCESS_ROW_HEIGHT_PX,
    )
    from capa_simulation.components.home_key_process_figures import key_process_rows

    done = judge.ctx.done
    processes = [str(process) for process in done.applied_key_processes]
    hits = _grid_hits(
        "key_process.months", spec, KEY_PROCESS_HEADER_HEIGHT_PX, KEY_PROCESS_ROW_HEIGHT_PX
    )
    if not hits:
        return []
    cells = _cells(key_process_rows(done.securement_rate, processes, done.month_labels), "공정")
    rows = []
    for m, row, bar in hits:
        process = processes[row] if 0 <= row < len(processes) else None
        cell = cells.get((judge.label(m), process)) or _Cell(process, None, None)
        rows.append([*judge.row(m, cell), *_place(bar.box), _link(bar.custom)])
    return rows


def _bn_rows(spec: Spec | None, judge: _Judge) -> list[list[Any]]:
    """상세 B/N 칸 — 순위는 칸 줄(1 부터)."""
    from capa_simulation.components.home_dimensions import (
        BOTTLENECK_DETAIL_HEADER_HEIGHT_PX,
        BOTTLENECK_DETAIL_ROW_HEIGHT_PX,
    )

    hits = _grid_hits(
        "bottleneck.months",
        spec,
        BOTTLENECK_DETAIL_HEADER_HEIGHT_PX,
        BOTTLENECK_DETAIL_ROW_HEIGHT_PX,
    )
    if not hits:
        return []
    cells = _cells(judge.ctx.frames.bottleneck_details(), "순위")
    rows = []
    for m, row, bar in hits:
        rank = row + 1
        cell = cells.get((judge.label(m), rank))
        rows.append([*judge.row(m, cell), *_place(bar.box), _link(bar.custom), rank])
    return rows


def _now(labels: list[str], ctx: TouchContext) -> Now | None:
    from capa_simulation.services.month_columns import month_label

    label = month_label(ctx.today.year * 100 + ctx.today.month)
    return {"m": labels.index(label), "label": label} if label in labels else None


def _lob_label(spec: Spec | None, label_width: int) -> Box | None:
    """라벨 칸 「생산계획 LOB」 행 — 라벨 그림의 B/N 막대 행(`yaxis.domain`)."""
    plot = None if spec is None else _Plot.of(spec, width=float(label_width))
    if plot is None:
        return None
    domain = (plot.layout.get("yaxis") or {}).get("domain")
    if not isinstance(domain, (list, tuple)) or len(domain) != 2:
        return None
    low, high = float(domain[0]), float(domain[1])
    return {
        "x": 0,
        "y": _px(plot.top + (1 - high) * plot.plot_height),
        "w": _px(float(label_width)),
        "h": _px((high - low) * plot.plot_height),
    }
