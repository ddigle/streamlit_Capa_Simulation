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

import html
import math
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from functools import partial
from typing import TYPE_CHECKING, Any, Final, Literal

from capa_simulation.api import home_marks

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
    요약 엑셀 「시나리오 비교」 가 같은 줄을 읽는다. 뺀 뒤 줄이 없으면 덤벨은 빈 글 길을 탄다."""
    return rows, 0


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
# 라벨 칸 줄임(hc-frame-na — 2026-12-13 HOME 차트 개선 보드 답 home-frame 나). 지금 그림 함수는
# 라벨 칸을 `home_dimensions.DASHBOARD_LABEL_COLUMN_WIDTH_PX`(260)로 셈한다 — 같은 상수를 공정 Capa
# 상세 · 제약 시뮬레이션 · 가용설비 GAP 이 쓰므로 상수는 그대로 두고, 새 HOME 은 라벨 그림 넷의 260
# 기준 셈을 `ctx.label_width`(`home_view.HOME_LABEL_WIDTH_PX`)로 다시 한다. 줄인 글은 받은 그림에서
# 거꾸로 읽지 않는다(줄임 · 풍선 줄 나눔이 글을 잃는다) — 온전한 이름은 계산 결과(`ctx.frames` ·
# `ctx.done`)나 그 그림이 함께 실은 온전한 글(범례 `hovertext`)에서 읽는다.
_LEGEND_ENTRY: Final = re.compile(r'(<span style="color:[^"]*">■</span> )(.*)', re.DOTALL)
_X_AXIS_KEY: Final = re.compile(r"xaxis\d*")


def fit_labels(spec: Spec, ctx: TouchContext, *, block: str) -> Spec:
    """라벨 그림 `block` 을 라벨 칸 `ctx.label_width` 에 맞춘 새 사전.

    - `lob.labels`: 제품별 비중 범례 이름을 다시 줄인다 — 접힌 이름은 끝 남김(`fit_legend_names`),
      부품을 가른 이름표는 그림 함수의 부품 이름표 규칙(`_fit_part_label`)을 이 폭으로.
    - `plan_detail.labels`: 분류 칸 글 trace · 넘치는 칸 풍선 · 「현재만 · 비교만」 알약 자리를 그
      폭으로 다시 짓는다(`plan_label_traces`).
    - `key_process.labels`: 공정 이름을 그 폭으로 다시 줄인다(`key_process_name_markup`).
    - `bottleneck.labels`: 순위 · 머리 글은 가운데 정렬이라 폭에 기댄 셈이 없다.

    잘린 이름에 새 풍선을 더하지 않는다 — `plan_detail.labels` 밖 셋은 `static` 그림이라 풍선이
    뜨지 않는다(지금 260 에서 잘린 이름과 같은 꼴). 그림이 폭(`layout.width`)을 실었으면 그 값도
    바꾼다(지금 넷 다 싣지 않음 — 그릇이 폭을 정한다)."""
    out = _LABEL_FITS[block](spec, ctx)
    layout = out.get("layout") or {}
    if "width" in layout:
        out = {**out, "layout": {**layout, "width": ctx.label_width}}
    return out


def legend_name_budget_units(width: float) -> float:
    """라벨 칸 `width` 에서 범례 이름 한 칸의 폭 예산(글자 크기 1px 단위 —
    `home_lob_figures._legend_name_budget_units` 와 같은 셈, 폭만 받는다)."""
    from capa_simulation.components.home_figure_common import _text_width_units
    from capa_simulation.components.home_lob_figures import (
        _PRODUCT_SHARE_LEGEND_GUTTER_PX,
        _PRODUCT_SHARE_LEGEND_SWATCH,
        _PRODUCT_SHARE_LEGEND_X,
        PRODUCT_SHARE_LEGEND_FONT_SIZE_PX,
    )

    column_px = (_PRODUCT_SHARE_LEGEND_X[1] - _PRODUCT_SHARE_LEGEND_X[0]) * width
    text_px = column_px - _PRODUCT_SHARE_LEGEND_GUTTER_PX
    return text_px / PRODUCT_SHARE_LEGEND_FONT_SIZE_PX - _text_width_units(
        _PRODUCT_SHARE_LEGEND_SWATCH
    )


def fit_legend_names(names: Sequence[str], unit_budget: float) -> list[str]:
    """한 범례의 접힌 이름들(부품을 가르지 않은 제품 — 가른 이름표는 `_fit_part_label`)을 폭
    예산(`_text_width_units` 단위)에 맞춘다 — 끝을 남긴다(여쭘 4 답 전 기본).

    들면 그대로, 넘으면 앞을 말줄임 하나로 바꾸고 끝을 남긴다(「…O-H12A」 — 부품 이름표의 끝 남김
    꼴). 앞을 남기면 끝 글자만 다른 이름(「DEMO-H12A · H12B」)이 같은 글이 된다. 끝을 남겨도 겹친
    이름은 겹친 이름끼리 끝에서부터 처음 갈리는 글자부터 남기고 뒤를 줄인다(「…2A_X…」 —
    `home_figure_common._distinct_window` 꼴). 그래도 겹치거나 남길 폭이 없으면 끝 남김 그대로다."""
    plain = [_keep_end(name, unit_budget) for name in names]
    fitted = list(plain)
    for index, name in enumerate(names):
        rivals = [
            other
            for other_index, other in enumerate(names)
            if other_index != index and plain[other_index] == plain[index] and other != name
        ]
        if rivals:
            window = _distinct_end_window(name, rivals, unit_budget)
            if window is not None:
                fitted[index] = window
    counts = Counter(fitted)
    return [
        text if counts[text] == 1 or text == name else plain[index]
        for index, (name, text) in enumerate(zip(names, fitted, strict=True))
    ]


def _keep_end(name: str, unit_budget: float) -> str:
    from capa_simulation.components.home_figure_common import (
        BOTTLENECK_NAME_ELLIPSIS,
        _text_width_units,
    )

    if _text_width_units(name) <= unit_budget:
        return name
    room = unit_budget - _text_width_units(BOTTLENECK_NAME_ELLIPSIS)
    tail: list[str] = []
    used = 0.0
    for character in reversed(name):
        units = _text_width_units(character)
        if used + units > room:
            break
        tail.append(character)
        used += units
    return BOTTLENECK_NAME_ELLIPSIS + "".join(reversed(tail)).lstrip()


def _distinct_end_window(name: str, rivals: Sequence[str], unit_budget: float) -> str | None:
    from capa_simulation.components.home_figure_common import (
        BOTTLENECK_NAME_ELLIPSIS,
        _text_width_units,
    )

    ellipsis = BOTTLENECK_NAME_ELLIPSIS
    shared = max(_common_suffix(name, rival) for rival in rivals)
    start = max(0, len(name) - shared - 1)
    lead = "" if start == 0 else ellipsis
    room = unit_budget - _text_width_units(lead) - _text_width_units(ellipsis)
    kept: list[str] = []
    used = 0.0
    for character in name[start:]:
        units = _text_width_units(character)
        if used + units > room:
            break
        kept.append(character)
        used += units
    if not kept:
        return None
    return f"{lead}{''.join(kept)}{ellipsis}"


def _common_suffix(left: str, right: str) -> int:
    length = 0
    for left_character, right_character in zip(reversed(left), reversed(right), strict=False):
        if left_character != right_character:
            break
        length += 1
    return length


def _fit_lob_labels(spec: Spec, ctx: TouchContext) -> Spec:
    """범례 칸 이름만 다시 줄인다 — 색 네모 · 자리(종이 좌표 비율이라 폭을 따라감)는 그대로. 온전한
    이름은 그 주석의 `hovertext`(줄였을 때) · 글(그대로일 때)이다
    (`home_lob_figures._product_share_label_annotations`).

    부품을 가른 제품의 이름표(「제품 (부품)」 · 과거 달 「제품 (-)」)는 그림 함수와 같은 부품 이름표
    규칙(`_fit_part_label` — 부품을 남기고 제품을 줄임 · 함께 그리는 형제 부품을 넘김)을 이 폭
    예산으로 쓴다. 제품 · 부품은 이름표 글을 가르지 않고 계산 결과의 도넛 칸(`product_share_cells`)
    에서 읽는다. 접힌 이름만 끝 남김(`fit_legend_names`)이다."""
    from capa_simulation.components.home_figure_common import _fit_part_label, _text_width_units
    from capa_simulation.components.home_lob_figures import PRODUCT_SHARE_LEGEND_FONT_SIZE_PX
    from capa_simulation.services.product_parts import PART_NOT_SPLIT

    layout = spec.get("layout") or {}
    annotations = list(layout.get("annotations") or [])
    entries: list[tuple[int, str, str]] = []
    for index, annotation in enumerate(annotations):
        font = annotation.get("font") or {}
        match = _LEGEND_ENTRY.fullmatch(str(annotation.get("text") or ""))
        if match is None or font.get("size") != PRODUCT_SHARE_LEGEND_FONT_SIZE_PX:
            continue
        entries.append((index, match.group(1), str(annotation.get("hovertext") or match.group(2))))
    budget = legend_name_budget_units(ctx.label_width)
    cells = ctx.frames.lob().product_share_cells if entries else {}
    parts = {
        piece.product: (piece.base_product or piece.product, piece.part)
        for cell in cells.values()
        for piece in cell.slices
    }
    labels = [parts.get(name, (name, PART_NOT_SPLIT)) for _, _, name in entries]
    shown_parts: dict[str, set[str]] = {}
    for base_product, part in labels:
        if part != PART_NOT_SPLIT:
            shown_parts.setdefault(base_product, set()).add(part)
    folded = [
        name
        for (_, _, name), (_, part) in zip(entries, labels, strict=True)
        if part == PART_NOT_SPLIT
    ]
    folded_fits = iter(fit_legend_names(folded, budget))
    fitted = [
        next(folded_fits)
        if part == PART_NOT_SPLIT
        else _fit_part_label(
            base_product,
            part,
            budget,
            _text_width_units,
            siblings=shown_parts.get(base_product, ()),
        )
        for base_product, part in labels
    ]
    for (index, swatch, name), text in zip(entries, fitted, strict=True):
        annotation = {key: value for key, value in annotations[index].items() if key != "hovertext"}
        annotation["text"] = f"{swatch}{text}"
        if text != name:
            annotation["hovertext"] = name
        annotations[index] = annotation
    return {**spec, "layout": {**layout, "annotations": annotations}}


def key_process_name_markup(value: object, width: float) -> str:
    """라벨 칸 `width` 에 맞춰 자른 공정명(`home_key_process_figures._key_process_name_markup` 과
    같은 셈 — 폭만 받는다)."""
    from capa_simulation.components.home_dimensions import (
        KEY_PROCESS_NAME_FONT_SIZE_PX,
        KEY_PROCESS_NAME_INSET_PX,
    )
    from capa_simulation.components.home_figure_common import (
        BOTTLENECK_NAME_ELLIPSIS,
        _text_width_units,
        _truncate_to_units,
    )

    process = str(value)
    unit_budget = (width - 2 * KEY_PROCESS_NAME_INSET_PX) / KEY_PROCESS_NAME_FONT_SIZE_PX
    if _text_width_units(process) <= unit_budget:
        return html.escape(process)
    unit_budget -= _text_width_units(BOTTLENECK_NAME_ELLIPSIS)
    return html.escape(_truncate_to_units(process, unit_budget))


def _fit_key_process_labels(spec: Spec, ctx: TouchContext) -> Spec:
    """공정 이름 주석(줄마다 하나 — 행 가운데 y)의 글만 다시 줄인다. 이름은 계산 결과의 고른 공정 ·
    표시명에서 읽는다. 공정이 없을 때의 표 자리 글은 그대로다."""
    from capa_simulation.components.home_dimensions import (
        KEY_PROCESS_HEADER_HEIGHT_PX,
        KEY_PROCESS_NAME_FONT_SIZE_PX,
        KEY_PROCESS_ROW_HEIGHT_PX,
    )
    from capa_simulation.components.home_key_process_figures import _key_process_name_markup
    from capa_simulation.components.process_labels import ProcessLabels

    processes = list(ctx.done.applied_key_processes)
    labels = ctx.done.labels or ProcessLabels()
    table_height = KEY_PROCESS_HEADER_HEIGHT_PX + max(len(processes), 1) * KEY_PROCESS_ROW_HEIGHT_PX
    layout = spec.get("layout") or {}
    annotations = list(layout.get("annotations") or [])
    for row, process in enumerate(processes):
        name = labels.label(process)
        drawn = _key_process_name_markup(name)
        y = (
            1
            - (KEY_PROCESS_HEADER_HEIGHT_PX + (row + 0.5) * KEY_PROCESS_ROW_HEIGHT_PX)
            / table_height
        )
        for index, annotation in enumerate(annotations):
            font = annotation.get("font") or {}
            if (
                annotation.get("text") == drawn
                and font.get("size") == KEY_PROCESS_NAME_FONT_SIZE_PX
                and math.isclose(float(annotation.get("y") or 0.0), y, abs_tol=1e-9)
            ):
                annotations[index] = {
                    **annotation,
                    "text": key_process_name_markup(name, ctx.label_width),
                }
                break
    return {**spec, "layout": {**layout, "annotations": annotations}}


def _fit_bottleneck_labels(spec: Spec, _ctx: TouchContext) -> Spec:
    return {**spec}


def plan_label_traces(ctx: TouchContext, width: float) -> tuple[list[Spec], Spec]:
    """계획 세부수량 분류 칸 그림의 trace(글 · 넘치는 칸 풍선 막대)와 그 축 칸 — 라벨 칸 `width` 로.

    `home_plan_detail_figures.build_plan_detail_figures` 의 분류 칸 셈과 같은 차례다: 같은 줄 앞 칸
    비우기 · 부품 이름표 줄임(형제 부품 넘김) · 알약 줄 줄임 · `table_text_layer`(넘칠 수 있는 글만
    칸 경계에서 자르는 축) · 넘치는 칸 풍선(줄 폭 `width − 9`). 그 함수가 라벨 칸 상수로 하던 셈만
    `width` 로 한다 — `width` 가 그 상수면 받은 그림과 같다(시험이 맞댄다)."""
    import pandas as pd
    import plotly.graph_objects as go

    from capa_simulation.api.figures import spec_of
    from capa_simulation.components.home_dimensions import lower_delta_row_height, table_row_height
    from capa_simulation.components.home_plan_detail_figures import (
        DETAIL_HEADER_FONT_SIZE_PX,
        DETAIL_VALUE_FONT_SIZE_PX,
        SIDE_PILL_ROOM_PX,
        SIDE_PILL_TEXTS,
        _fit_label,
        _label_parts,
    )
    from capa_simulation.components.plotly_layout import (
        TableText,
        figure_from_spec,
        table_text_layer,
        table_text_y,
    )
    from capa_simulation.design import tokens
    from capa_simulation.services.dashboard import (
        DETAIL_DIMENSION_HEADERS,
        DETAIL_DIMENSION_WIDTHS,
        PRODUCTION_DETAIL_DIMENSIONS,
    )
    from capa_simulation.services.product_parts import (
        PART_NOT_SPLIT,
        PRODUCT_COLUMN,
        part_merged_columns,
    )

    tables = ctx.frames.plan_detail()
    detail = tables.detail
    requested = list(ctx.done.plan_detail_dimensions or PRODUCTION_DETAIL_DIMENSIONS)
    label_parts = _label_parts(detail, requested)
    dimensions, merged = part_merged_columns(detail, requested)
    product_column = dimensions.index(PRODUCT_COLUMN) if label_parts is not None else -1
    widths = [DETAIL_DIMENSION_WIDTHS.get(column, 1.0) for column in dimensions]
    values = [
        ["" if pd.isna(value) else str(value) for value in merged[column]] for column in dimensions
    ]
    grouped = _grouped_label_values(values, len(merged))
    row_height = lower_delta_row_height(DETAIL_VALUE_FONT_SIZE_PX)
    header_height = table_row_height(DETAIL_HEADER_FONT_SIZE_PX)
    figure_height = header_height + max(len(merged), 1) * row_height
    row_tops = [header_height + row * row_height for row in range(len(merged))]
    header_font = {
        "color": tokens.TEXT,
        "size": DETAIL_HEADER_FONT_SIZE_PX,
        "family": tokens.FONT_FAMILY,
    }
    value_font = {**header_font, "size": DETAIL_VALUE_FONT_SIZE_PX}
    header_y = table_text_y(0, DETAIL_HEADER_FONT_SIZE_PX, markup=True)
    value_y = [table_text_y(top, DETAIL_VALUE_FONT_SIZE_PX, markup=True) for top in row_tops]
    column_px = [share / sum(widths) * width for share in widths]
    product_parts: dict[str, set[str]] = {}
    for product, part in label_parts or ():
        if part != PART_NOT_SPLIT:
            product_parts.setdefault(product, set()).add(part)

    def fitted(column: int, row: int, value: str) -> str:
        if value and label_parts is not None and column == product_column:
            product, part = label_parts[row]
            return _fit_label(product, column_px[column], part, product_parts.get(product, ()))
        return _fit_label(value, column_px[column])

    pill_names: dict[int, str] = {}
    sides = tables.row_sides
    if sides is not None and grouped:
        for row, side in enumerate(sides):
            shown = grouped[0][row]
            if side in SIDE_PILL_TEXTS and shown:
                pill_names[row] = shown
                grouped[0][row] = _fit_label(shown, column_px[0] - 2 * SIDE_PILL_ROOM_PX)
    texts, axes = table_text_layer(
        [
            TableText(
                cells=[
                    (column, header_y, f"<b>{DETAIL_DIMENSION_HEADERS.get(name, name)}</b>")
                    for column, name in enumerate(dimensions)
                ],
                font=header_font,
            ),
            TableText(
                cells=[
                    (column, value_y[row], fitted(column, row, value))
                    for column, column_values in enumerate(grouped)
                    for row, value in enumerate(column_values)
                ],
                font=value_font,
            ),
        ],
        column_widths=widths,
        width_px=width,
        height_px=figure_height,
    )
    hover_axis = 1 + sum(name.startswith("xaxis") for name in axes)
    for row, name in pill_names.items():
        grouped[0][row] = name
    hover = _plan_label_hover_bar(
        grouped,
        column_widths=widths,
        row_tops=row_tops,
        row_height=row_height,
        xaxis=f"x{hover_axis}",
        width=width,
    )
    figure = figure_from_spec({"data": texts, "layout": {}})
    if hover is not None:
        axes = {
            **axes,
            "plot_bgcolor": tokens.TRANSPARENT,
            f"xaxis{hover_axis}": {**axes["xaxis"], "domain": [0, 1], "anchor": "y"},
        }
        figure.add_trace(go.Bar(hover))
    data: list[Spec] = spec_of(figure)["data"]
    return data, axes


def _grouped_label_values(values: list[list[str]], rows: int) -> list[list[str]]:
    """같은 앞 칸이 이어지는 줄의 칸 글을 비운다(분류 칸 한 칸 = 이은 줄 한 묶음)."""
    grouped = [column.copy() for column in values]
    for column, column_values in enumerate(grouped):
        previous: tuple[str, ...] | None = None
        for row in range(rows):
            prefix = tuple(values[index][row] for index in range(column + 1))
            if row > 0 and prefix == previous:
                column_values[row] = ""
            previous = prefix
    return grouped


def _plan_label_hover_bar(
    values: Sequence[Sequence[str]],
    *,
    column_widths: Sequence[float],
    row_tops: Sequence[float],
    row_height: float,
    xaxis: str,
    width: float,
) -> dict[str, Any] | None:
    """넘칠 수 있는 분류 이름의 전체 글 풍선 막대(`home_plan_detail_figures._label_hover_bar` 와
    같은 셈 — 칸 px 은 라벨 칸 `width` 로, 풍선 한 줄은 `width − 9` 로)."""
    from capa_simulation.components.home_plan_detail_figures import DETAIL_VALUE_FONT_SIZE_PX
    from capa_simulation.components.plotly_layout import table_text_max_width_px
    from capa_simulation.design import tokens

    px_per_unit = width / sum(column_widths)
    cells = [
        (column, row, value)
        for column, column_values in enumerate(values)
        for row, value in enumerate(column_values)
        if table_text_max_width_px(value, DETAIL_VALUE_FONT_SIZE_PX)
        > column_widths[column] * px_per_unit
    ]
    if not cells:
        return None
    return {
        "orientation": "h",
        "base": [sum(column_widths[:column]) for column, _, _ in cells],
        "x": [column_widths[column] for column, _, _ in cells],
        "y": [row_tops[row] + row_height / 2 for _, row, _ in cells],
        "width": row_height,
        "xaxis": xaxis,
        "marker": {"color": tokens.HIT_TARGET, "line": {"width": 0}},
        "hovertext": [_plan_hover_lines(value, width - 9) for _, _, value in cells],
        "hoverinfo": "text",
        "showlegend": False,
    }


def _plan_hover_lines(value: str, line_px: float) -> str:
    """풍선 글을 한 줄 `line_px` 에 드는 줄로 나눈다(`home_plan_detail_figures._hover_lines` 와 같은
    셈 — 줄 폭만 받는다)."""
    from capa_simulation.components.home_figure_common import HOVER_LABEL_FONT_SIZE_PX
    from capa_simulation.components.plotly_layout import table_text_max_width_px

    lines: list[str] = []
    line = ""
    for character in value:
        if table_text_max_width_px(line + character, HOVER_LABEL_FONT_SIZE_PX) > line_px:
            head, space, tail = line.rpartition(" ")
            lines.append(head if space else line)
            line = tail if space else ""
        line += character
    lines.append(line)
    return "<br>".join(html.escape(part) for part in lines)


def _fit_plan_detail_labels(spec: Spec, ctx: TouchContext) -> Spec:
    """분류 칸 글 trace · 풍선 막대와 그 축을 라벨 칸 폭으로 다시 짓고(`plan_label_traces`), 알약
    주석은 제품 칸 오른쪽 끝에서 같은 px 만큼 들인다. 면색 · 선 · 높이는 그대로다."""
    from capa_simulation.components.home_plan_detail_figures import (
        SIDE_PILL_INSET_PX,
        SIDE_PILL_TEXTS,
    )
    from capa_simulation.services.dashboard import (
        DETAIL_DIMENSION_WIDTHS,
        PRODUCTION_DETAIL_DIMENSIONS,
    )
    from capa_simulation.services.product_parts import part_merged_columns

    data, axes = plan_label_traces(ctx, ctx.label_width)
    kept = [trace for trace in spec.get("data") or [] if not _plan_label_trace(trace)]
    layout = {
        key: value
        for key, value in (spec.get("layout") or {}).items()
        if not _X_AXIS_KEY.fullmatch(key) and key != "plot_bgcolor"
    }
    layout.update(axes)
    if layout.get("annotations"):
        requested = list(ctx.done.plan_detail_dimensions or PRODUCTION_DETAIL_DIMENSIONS)
        dimensions, _ = part_merged_columns(ctx.frames.plan_detail().detail, requested)
        widths = [DETAIL_DIMENSION_WIDTHS.get(column, 1.0) for column in dimensions]
        boundary = widths[0] / sum(widths)
        pills = set(SIDE_PILL_TEXTS.values())
        layout["annotations"] = [
            {**note, "x": boundary - SIDE_PILL_INSET_PX / ctx.label_width}
            if note.get("text") in pills and note.get("xanchor") == "right"
            else note
            for note in layout["annotations"]
        ]
    return {**spec, "data": [*data, *kept], "layout": layout}


def _plan_label_trace(trace: Mapping[str, Any]) -> bool:
    """분류 칸 글 trace(`table_text_layer`) · 넘치는 칸 풍선 막대 — `plan_label_traces` 가 다시
    짓는 것."""
    if _kind(trace) == "scatter":
        return trace.get("mode") == "text"
    return _kind(trace) == "bar" and trace.get("hoverinfo") == "text"


_LABEL_FITS: Final[Mapping[str, Callable[[Spec, TouchContext], Spec]]] = {
    "lob.labels": _fit_lob_labels,
    "plan_detail.labels": _fit_plan_detail_labels,
    "key_process.labels": _fit_key_process_labels,
    "bottleneck.labels": _fit_bottleneck_labels,
}


# ---- L2a 계획 세부수량 · 덤벨 ----


# ---- L1 생산계획 LOB 덩이 ----
# B/N Top 5 기준선(hc-top5 — 2026-12-13 HOME 차트 개선 보드 답 home-top5 메모 「110% 점선은
# 걷고, 100% 확보율 선만 … 시트내에서 일직선」). 그림 함수는 달마다 그 달 판정 경계(확보 · 경고
# 둘)로 점선을 긋는다 — 달 예외가 있으면 그 달만 계단이 진다. 새 HOME 은 둘 다 걷고 고정 확보율
# 100% 선 하나를 달 칸 구간마다 같은 높이로 긋는다(달 예외와 상관없이 한 직선 — 판정은 막대 색이
# 말한다). 자리는 판정 경계(99.5% — 2026-11-01 결정 「차트 기준선은 판정 경계 자리 · 이름표는
# 정수」), 이름표는 라벨 칸 오른쪽 끝 「100% ┄」.
TOP5_REFERENCE_RATIO: Final = 1.0
TOP5_LABEL_TEXT: Final = "100% ┄"
LOB_LINE_LABEL_FONT_PX: Final = 12
# 이름표 오른쪽 끝을 라벨 칸 테두리에서 띄우는 px.
LOB_LINE_LABEL_INSET_PX: Final = 4


def _top5_dot(shape: Mapping[str, Any]) -> bool:
    """그림 함수의 Top 5 기준 점선(`home_lob_figures.build_lob_summary_figures` 의
    `threshold_shapes`)."""
    line = shape.get("line") or {}
    return (
        shape.get("type") == "line"
        and shape.get("xref") == "x2"
        and shape.get("yref") == "y2"
        and line.get("dash") == "dot"
    )


def _axis_px(spec: Mapping[str, Any], axis: str, value: float) -> float | None:
    """축 `axis`(`y2` 꼴)의 값 `value` 자리 — 그림 위 끝에서 px(`home_marks` 와 같은 셈)."""
    plot = home_marks._Plot.of(spec)
    found = None if plot is None else plot.axis(axis)
    if plot is None or found is None:
        return None
    return round(plot.y(value, found), 2)


def _paper_y(spec: Mapping[str, Any], px: float, width: float) -> float | None:
    """그림 위 끝에서 `px` 자리의 종이 좌표 y(그림 영역 아래 0 · 위 1)."""
    plot = home_marks._Plot.of(spec, width=width)
    if plot is None or plot.plot_height <= 0:
        return None
    return 1 - (px - plot.top) / plot.plot_height


def month_runs(ctx: TouchContext) -> list[tuple[int, int]]:
    """월 축에서 이어진 달 칸 구간(끝 포함) — 연 합계 칸에서 끊긴다(그림 함수 기준선과 같은 셈 —
    `home_lob_figures._contiguous_segments`)."""
    from capa_simulation.components.home_lob_figures import _contiguous_segments

    totals = ctx.frames.lob().year_totals or {}
    return _contiguous_segments(
        [index for index, label in enumerate(ctx.done.month_labels) if label not in totals]
    )


def _line_label(spec: Spec, ctx: TouchContext, px: float | None, text: str) -> Spec:
    """라벨 그림 오른쪽 끝 `px` 높이에 회색 이름표 하나를 더한 새 사전(`px` 가 없으면 그대로)."""
    from capa_simulation.design import tokens

    y = None if px is None else _paper_y(spec, px, float(ctx.label_width))
    if y is None:
        return {**spec}
    layout = spec.get("layout") or {}
    note = {
        "x": 1,
        "y": y,
        "xref": "paper",
        "yref": "paper",
        "text": text,
        "showarrow": False,
        "xanchor": "right",
        "yanchor": "middle",
        "xshift": -LOB_LINE_LABEL_INSET_PX,
        "font": {
            "size": LOB_LINE_LABEL_FONT_PX,
            "color": tokens.TEXT_MUTED,
            "family": tokens.FONT_FAMILY_NUMERIC,
        },
    }
    return {**spec, "layout": {**layout, "annotations": [*(layout.get("annotations") or []), note]}}


def top5_reference(spec: Spec, ctx: TouchContext) -> Spec:
    """Top 5 기준 점선(확보 · 경고 경계 — 달 예외 계단)을 걷고 고정 100% 선 하나를 달 칸
    구간마다 긋는다.

    선 높이는 `judgment_boundary(100%)`(99.5%), 꼴은 걷은 선과 같다(`tokens.LINE` · 1px · 점선 ·
    위 층). 걷은 첫 점선 자리에 넣어 도형 차례를 지킨다. 그림 함수처럼 Top 5 가 비었거나 선이
    Top 5 구간 밖이면 긋지 않는다. 막대 눈금(축 `y2`)은 그대로다. 선 높이(그림 위 끝 px)는
    `ctx.notes["top5.line_px"]` 에 남긴다(이름표 `top5_label` 이 읽음)."""
    from capa_simulation.design import tokens
    from capa_simulation.services.securement_threshold import judgment_boundary

    layout = spec.get("layout") or {}
    shapes = list(layout.get("shapes") or [])
    first = next((index for index, shape in enumerate(shapes) if _top5_dot(shape)), len(shapes))
    kept = [shape for shape in shapes if not _top5_dot(shape)]
    line = judgment_boundary(TOP5_REFERENCE_RATIO)
    band = ctx.done.top5_band_profile.band
    drawn: list[Spec] = []
    if not ctx.frames.lob().monthly_top5.empty and 0 < line <= band[1]:
        drawn = [
            {
                "type": "line",
                "x0": start - 0.5,
                "x1": end + 0.5,
                "y0": line,
                "y1": line,
                "xref": "x2",
                "yref": "y2",
                "line": {"color": tokens.LINE, "width": 1, "dash": "dot"},
                "layer": "above",
            }
            for start, end in month_runs(ctx)
        ]
    if drawn:
        px = _axis_px(spec, "y2", line)
        if px is not None:
            ctx.notes["top5.line_px"] = px
    if len(kept) == len(shapes) and not drawn:
        return {**spec}
    place = first - sum(1 for shape in shapes[:first] if _top5_dot(shape))
    return {**spec, "layout": {**layout, "shapes": [*kept[:place], *drawn, *kept[place:]]}}


def top5_label(spec: Spec, ctx: TouchContext) -> Spec:
    """라벨 칸 오른쪽 끝 Top 5 100% 선 높이에 이름표 「100% ┄」(선이 없으면 그대로)."""
    return _line_label(spec, ctx, ctx.notes.get("top5.line_px"), TOP5_LABEL_TEXT)


# 생산계획 LOB 과부족 보기(hc-lob-da — 2026-12-13 보드 답 home-lob 다 + 메모 「버튼을 누르면 다
# 형태로도 … 계획대비 월별 과부족 비교」). 질의 `lob_chart=gap` 일 때만 B/N 막대를 「확보율 −
# 100%」 로 100% 선(0 선) 위 · 아래에 세운다 — 기본(`cover`)은 손대지 않아 덩이가 바이트까지 지금과
# 같다. 축은 이 기간 계산 달의 가장 큰 |확보율 − 100%| × 1.35 를 위아래 같은 폭으로(시트 전체
# 하나 — 굴려도 그대로), 꺾은선(Density · 선행 B/O 전)은 빠진다. 막대 색 · customdata(이동 정보) ·
# 폭 · 막대 글은 걷은 B/N 막대 그대로다.
LOB_GAP_HEADROOM: Final = 1.35
# 계산 달 확보율이 모두 100% 여도 축이 서는 가장 작은 차(%).
LOB_GAP_MIN_PEAK: Final = 1.0
LOB_GAP_ZERO_WIDTH_PX: Final = 1.5
LOB_GAP_LABEL_TEXT: Final = "100%"
# 0 선 위 보이지 않는 누름 점 지름(px — 막대 폭 70 안).
LOB_GAP_HIT_PX: Final = 24
# 라벨 칸 LOB 행 제목(그림 함수 주석 글 — `<b>…</b>` 안).
LOB_TITLE: Final = "생산계획 LOB"
# 걷은 B/N 막대 풍선의 Capa 자리(그림 함수 `hovertemplate` — y 가 Capa 였다).
_CAPA_HOVER: Final = "%{y:,.2f}"


def _gap(rate: Any) -> float | None:
    """확보율(비율) → 100% 와의 차(%) — 값이 아니면 None(막대를 긋지 않음)."""
    number = home_marks._number(rate)
    return None if number is None else (number - 1) * 100


def _lob_rates(ctx: TouchContext) -> dict[str, tuple[float | None, float | None]]:
    """월 칸 글 → (확보율, 보정 전 확보율 — 없으면 None)(`frames.lob().bottleneck_capacity`)."""
    frame = ctx.frames.lob().bottleneck_capacity
    if frame is None or frame.empty:
        return {}
    bases = frame["기준 확보율"] if "기준 확보율" in frame.columns else [None] * len(frame)
    return {
        str(label): (home_marks._number(rate), home_marks._number(base))
        for label, rate, base in zip(frame["년월"], frame["확보율"], bases, strict=True)
    }


def lob_gap_span(ctx: TouchContext) -> float:
    """과부족 보기 축 반폭(%) — 계산 달의 가장 큰 |확보율 − 100%|(보정 전 확보율도 — 증감 조각이
    축 안에 들게, 그림 함수가 보정 전 Capa 로 축을 잡는 것과 같은 뜻) × 1.35."""
    from capa_simulation.services.month_columns import month_label

    calculated = {month_label(int(month)) for month in ctx.done.calculated_months}
    gaps = [
        abs(gap)
        for label, pair in _lob_rates(ctx).items()
        if label in calculated
        for gap in map(_gap, pair)
        if gap is not None
    ]
    return max(max(gaps, default=0.0), LOB_GAP_MIN_PEAK) * LOB_GAP_HEADROOM


def _gap_bar(trace: Mapping[str, Any]) -> Spec:
    """B/N 값 막대 → 과부족 막대(값 = (확보율 − 1) × 100, 0 에서). 확보율은 customdata 둘째
    칸(그림 함수 차례 — 년월 · 확보율 · 공정 · 이동 정보 일곱). 풍선의 Capa 는 걷은 막대 높이
    그대로 글로 — y 가 차(%)가 되므로 `hovertemplate` 의 Capa 자리만 `hovertext` 로 바꾼다. 막대
    글은 막대 안에 들지 않으면 막대 끝 밖으로(`auto`)."""
    customs = list(trace.get("customdata") or [])
    capas = home_marks._values(trace.get("y"))
    gaps = [_gap(row[1]) if isinstance(row, (list, tuple)) else None for row in customs]
    template = str(trace.get("hovertemplate") or "")
    out = {
        **trace,
        "y": gaps,
        "base": 0,
        "textposition": "auto",
        "hovertext": [
            "" if (capa := home_marks._number(value)) is None else f"{capa:,.2f}" for value in capas
        ],
    }
    if _CAPA_HOVER in template:
        out["hovertemplate"] = template.replace(_CAPA_HOVER, "%{hovertext}")
    return out


def _month_rate(
    place: Any,
    labels: Sequence[str],
    rates: Mapping[str, tuple[float | None, float | None]],
) -> tuple[float | None, float | None]:
    """막대 자리(달 칸 번호) → 그 달 (확보율, 보정 전 확보율)."""
    at = home_marks._number(place)
    if at is None or not 0 <= round(at) < len(labels):
        return None, None
    return rates.get(labels[round(at)], (None, None))


def _gap_pieces(
    trace: Mapping[str, Any],
    labels: Sequence[str],
    rates: Mapping[str, tuple[float | None, float | None]],
) -> Spec:
    """보정 증감 조각 → 과부족 축의 보정 전 → 후 조각(같은 색 · customdata · 풍선 — 자리만).

    보정 전 · 뒤가 100% 같은 쪽이면 둘 사이(지금 LOB 의 증감 조각과 같은 자리 뜻). 보정이 100% 를
    넘나들면(보정 전 넘침 → 뒤 모자람, 또는 반대) 둘 사이 조각이 보정 뒤 막대를 통째로 덮어 판정
    색이 사라지므로 0 선 건너편 보정 전 몫(0 ~ 보정 전)만 둔다."""
    bottoms: list[float] = []
    heights: list[float] = []
    for place in home_marks._values(trace.get("x")):
        rate, base = _month_rate(place, labels, rates)
        now, before = _gap(rate), _gap(rate if base is None else base)
        if now is None or before is None:
            bottoms.append(0.0)
            heights.append(0.0)
            continue
        low, high = sorted((0.0, before) if now * before < 0 else (now, before))
        bottoms.append(low)
        heights.append(high - low)
    return {**trace, "base": bottoms, "y": heights}


def _gap_hits(bars: Sequence[Mapping[str, Any]]) -> Spec | None:
    """달마다 0 선 위 보이지 않는 점 — 과부족 막대와 같은 이동 정보(customdata) · 풍선. 100% 에
    가까운 달은 막대 높이가 거의 0 이라 누를 자리가 없다(확보 현황 보기는 그 달 막대를 누름 —
    지금 그림 함수의 Density 점이 같은 이동 정보를 싣는 것과 같은 길)."""
    from capa_simulation.design import tokens

    places: list[Any] = []
    customs: list[Any] = []
    texts: list[Any] = []
    for bar in bars:
        places.extend(home_marks._values(bar.get("x")))
        customs.extend(bar.get("customdata") or [])
        texts.extend(bar.get("hovertext") or [])
    if not places:
        return None
    return {
        "type": "scatter",
        "mode": "markers",
        "x": places,
        "y": [0] * len(places),
        "customdata": customs,
        "hovertext": texts,
        "hovertemplate": bars[0].get("hovertemplate"),
        "marker": {"color": tokens.TRANSPARENT, "size": LOB_GAP_HIT_PX},
        "cliponaxis": False,
        "showlegend": False,
        "xaxis": "x",
        "yaxis": "y",
    }


def _gap_ring(
    trace: Mapping[str, Any],
    labels: Sequence[str],
    rates: Mapping[str, tuple[float | None, float | None]],
) -> Spec:
    """늘어난 결과 테 → 과부족 막대 테(0 에서 보정 뒤 차까지)."""
    heights = [
        _gap(_month_rate(place, labels, rates)[0]) for place in home_marks._values(trace.get("x"))
    ]
    return {**trace, "y": heights}


def lob_gap(spec: Spec, ctx: TouchContext) -> Spec:
    """과부족 보기(`lob_chart=gap`)면 생산계획 LOB 의 x 축 trace(B/N 막대 · 증감 조각 · 테 ·
    꺾은선 둘)를 걷고 그 자리에 과부족 막대 · 증감 조각 · 테를 넣는다(역할로 찾음 — B/N 막대
    이름 그대로라 겹층 재료 `marks` 가 이 막대에서 칸 자리 · 이동 정보를 읽는다).

    확보율 보정을 켰으면 보정 전 → 후 조각을 지금 LOB 와 같은 증감 색 · 같은 꼴로 둔다. 달마다
    0 선 위에 보이지 않는 누름 점(같은 이동 정보 · 풍선)을 둔다(100% 에 가까운 달). y 축
    범위는 ±`lob_gap_span`, 달 칸 구간마다 0 선(흐린 글자색 1.5px)을 긋고 그 높이(그림 위 끝
    px)를 `ctx.notes["lob.zero_px"]` 에 남긴다. 범위 밖 막대는 LOB 칸 끝에서 잘린다(잘린 막대는
    풍선이 실제 값). Top 5 · 도넛 · 표는 그대로다. 기본 보기 · B/N 막대가 없는 그림은 손대지
    않는다."""
    from capa_simulation.api.home_view import LOB_CHART_GAP
    from capa_simulation.design import tokens

    found = roles("lob.months", spec)
    if ctx.done.query.lob_chart != LOB_CHART_GAP or not found["lob_bar"]:
        return {**spec}
    data = list(spec.get("data") or [])
    rates = _lob_rates(ctx)
    labels = [str(label) for label in ctx.done.month_labels]
    bars = [_gap_bar(data[index]) for index in found["lob_bar"]]
    hits = _gap_hits(bars)
    drawn = [
        *bars,
        *(_gap_pieces(data[index], labels, rates) for index in found["lob_delta"]),
        *(_gap_ring(data[index], labels, rates) for index in found["lob_ring"]),
        *([] if hits is None else [hits]),
    ]
    removed = {
        index
        for role in ("lob_bar", "lob_delta", "lob_ring", "density_line", "density_before_line")
        for index in found[role]
    }
    first = min(removed)
    kept = [trace for index, trace in enumerate(data) if index not in removed]
    layout = spec.get("layout") or {}
    span = lob_gap_span(ctx)
    zero = [
        {
            "type": "line",
            "x0": start - 0.5,
            "x1": end + 0.5,
            "y0": 0,
            "y1": 0,
            "xref": "x",
            "yref": "y",
            "line": {"color": tokens.TEXT_MUTED, "width": LOB_GAP_ZERO_WIDTH_PX},
            "layer": "above",
        }
        for start, end in month_runs(ctx)
    ]
    out = {
        **spec,
        "data": [*kept[:first], *drawn, *kept[first:]],
        "layout": {
            **layout,
            "yaxis": {**(layout.get("yaxis") or {}), "range": [-span, span]},
            "shapes": [*(layout.get("shapes") or []), *zero],
        },
    }
    px = _axis_px(out, "y", 0.0)
    if px is not None:
        ctx.notes["lob.zero_px"] = px
    return out


def lob_gap_label(spec: Spec, ctx: TouchContext) -> Spec:
    """과부족 보기면 라벨 칸 오른쪽 끝 0 선 높이에 이름표 「100%」(Top 5 이름표와 같은 꼴).

    0 선은 위아래 같은 폭 축이라 LOB 행 가운데 — 행 제목 「생산계획 LOB」 과 같은 높이라 제목 끝에
    이름표가 붙어 읽힌다. 그래서 이 보기에서만 제목을 행 높이 4분의 1 만큼 올린다(`yshift` — 아래
    절반에는 보기 고르기가 선다)."""
    out = _line_label(spec, ctx, ctx.notes.get("lob.zero_px"), LOB_GAP_LABEL_TEXT)
    if out.get("layout") == spec.get("layout"):
        return out
    layout = out["layout"]
    plot = home_marks._Plot.of(out, width=float(ctx.label_width))
    domain = (layout.get("yaxis") or {}).get("domain")
    if plot is None or not isinstance(domain, (list, tuple)) or len(domain) != 2:
        return out
    lift = (float(domain[1]) - float(domain[0])) * plot.plot_height / 4
    annotations = [
        {**note, "yshift": lift} if LOB_TITLE in str(note.get("text") or "") else note
        for note in layout.get("annotations") or []
    ]
    return {**out, "layout": {**layout, "annotations": annotations}}


# 과부족 막대 끝 밖 글 자리(`home/lob_chart` 의 `texts` — 판정 끔 막이 막대 글까지 덮게). Plotly 는
# 막대 글이 막대 안(위아래 틈 3px 을 뺀 높이)에 들지 않으면 막대 끝에서 3px 띄운 밖에 세운다 — 안 ·
# 밖은 그리는 쪽 글꼴 상자로 정해져 서버가 알 수 없다. 그래서 글 높이를 넉넉히 어림해(글꼴 위
# 0.95em · 아래 0.30em, `<br>` 줄 간격 1.3em — 샘플 관측: Linux Chrome 한 줄 25px · 두 줄 31.6px)
# 막대 안 높이가 그 어림보다 낮은 막대에만 막대 끝 밖 글 자리를 준다. 글이 실제로는 안에 섰으면 그
# 자리는 빈 그림 바탕이고, 막 색이 그림 바탕색이라 보이지 않는다.
LOB_GAP_TEXT_PAD_PX: Final = 3
LOB_GAP_TEXT_ASCENT_EM: Final = 0.95
LOB_GAP_TEXT_DESCENT_EM: Final = 0.30
LOB_GAP_TEXT_LINE_EM: Final = 1.3


def gap_text_px(text: str) -> float:
    """막대 글 높이 어림(px). 글은 그림 함수 `_bottleneck_rate_labels` 꼴 — 확보율 한 줄(큰 글
    `LOB_BAR_LABEL_FONT_SIZE_PX`), 선행 기준이 있으면 그 위에 증감 줄(trace 글 크기
    `DELTA_FONT_SIZE_PX` — `<br>` 줄 간격도 이 크기로 정해진다)."""
    from capa_simulation.components.home_lob_figures import LOB_BAR_LABEL_FONT_SIZE_PX
    from capa_simulation.design import tokens

    lines = text.count("<br>") + 1
    first = tokens.DELTA_FONT_SIZE_PX if lines > 1 else LOB_BAR_LABEL_FONT_SIZE_PX
    return (
        LOB_GAP_TEXT_ASCENT_EM * first
        + (lines - 1) * LOB_GAP_TEXT_LINE_EM * tokens.DELTA_FONT_SIZE_PX
        + LOB_GAP_TEXT_DESCENT_EM * LOB_BAR_LABEL_FONT_SIZE_PX
    )


def gap_text_boxes(spec: Mapping[str, Any]) -> list[list[Any]]:
    """과부족 막대마다 막대 끝 밖 글 자리 `[m, x, y, w, h]`(그림 왼쪽 위 기준 px — `home/marks` 와
    같은 셈). 막대 안 높이(− 위아래 틈)가 글 어림(`gap_text_px`)보다 낮은 막대만 — 막대 끝(값이
    넘침이면 위 · 모자람이면 아래)에서 틈 + 글 어림만큼, 폭은 막대 폭(밖 글은 막대 폭 안으로 줄여
    선다), LOB 칸(축 `domain`) 안으로 자른다. 글이 없거나 값이 0 인 막대는 글을 그리지 않는다."""
    plot = home_marks._Plot.of(spec)
    x_axis = None if plot is None else plot.axis("x")
    y_axis = None if plot is None else plot.axis("y")
    if plot is None or x_axis is None or y_axis is None:
        return []
    data = list(spec.get("data") or [])
    low, high = sorted(y_axis[:2])
    top, bottom = plot.y(high, y_axis), plot.y(low, y_axis)
    boxes: list[list[Any]] = []
    for index in roles("lob.months", spec)["lob_bar"]:
        trace = data[index]
        places = home_marks._values(trace.get("x"))
        values = home_marks._values(trace.get("y"))
        count = min(len(places), len(values))
        texts = home_marks._per_point(trace.get("text"), count, "")
        widths = home_marks._per_point(trace.get("width"), count, 0.8)
        bases = home_marks._per_point(trace.get("base"), count, 0.0)
        offsets = home_marks._per_point(trace.get("offset"), count, None)
        for point in range(count):
            place, value = home_marks._number(places[point]), home_marks._number(values[point])
            thick, base = home_marks._number(widths[point]), home_marks._number(bases[point]) or 0.0
            text = "" if texts[point] is None else str(texts[point])
            if place is None or value is None or thick is None or not value or not text:
                continue
            start = plot.y(home_marks._clip(base, y_axis), y_axis)
            end = plot.y(home_marks._clip(base + value, y_axis), y_axis)
            need = gap_text_px(text)
            if abs(end - start) - 2 * LOB_GAP_TEXT_PAD_PX >= need:
                continue
            reach = LOB_GAP_TEXT_PAD_PX + need
            near, far = (end - reach, end) if value > 0 else (end, end + reach)
            near, far = max(near, top), min(far, bottom)
            if far <= near:
                continue
            offset = home_marks._number(offsets[point])
            left = place - thick / 2 if offset is None else place + offset
            box = (plot.x(left, x_axis), near, plot.x(left + thick, x_axis), far)
            boxes.append([round(place), *home_marks._place(box)])
    return boxes


def lob_chart(specs: Mapping[str, Spec | None], ctx: TouchContext) -> dict[str, Any] | None:
    """「생산계획 LOB」 보기 고르기 재료(`home/lob_chart` — 표 보기 `table_views` 와 같은 꼴). B/N
    막대가 없는 그림은 과부족으로 그릴 것이 없어 잠근다(보기는 「확보 현황」). 과부족 보기면
    막대 끝 밖 글 자리(`texts` — `gap_text_boxes`)를 싣는다 — 판정 끔 막이 그 달 칸 상자에
    합친다."""
    from capa_simulation.api.home_view import LOB_CHART_COVER, LOB_CHART_GAP, LOB_CHARTS

    spec = specs.get("lob.months")
    if spec is None:
        return None
    locked = not roles("lob.months", spec)["lob_bar"]
    chosen = LOB_CHART_COVER if locked else ctx.done.query.lob_chart
    block: dict[str, Any] = {
        "options": [{"value": value, "label": label} for value, label in LOB_CHARTS],
        "value": chosen,
        "locked": locked,
    }
    if chosen == LOB_CHART_GAP:
        block["texts"] = gap_text_boxes(spec)
    return block


# 제품 비중 새 색(hc-share-ga — 2026-12-13 보드 답 home-share 가 「같은 색 차례, 검사 통과
# 단계로」 · 아침 보드 MB-CHART1 ④ 가 — HOME 도넛 · 범례만). 그림 함수는 지금 앱 색
# (`PRODUCT_SHARE_COLORS` · `_LABEL_INKS`)으로 칠한다 — 새 HOME 은 같은 칸 번호의 새 이름
# (`HOME_SHARE_COLORS` · `HOME_SHARE_LABEL_INKS` — 값은 design/tokens)으로 바꾼다. 칸 번호는 색 →
# 칸 맞대기로 찾는다(같은 제품은 모든 도넛에서 같은 칸 — `product_share.assign_product_slots`).
# 「기타」 회색은 그대로다.
_LEGEND_SWATCH: Final = re.compile(r'(<span style="color:)([^"]*)(">■</span>)')


def _share_slot_map(mode: Literal["light", "dark"]) -> dict[str, int]:
    """지금 앱 제품 비중 색 → 칸 번호(그 테마)."""
    from capa_simulation.design.tokens import palette_value

    colors = palette_value(mode, "PRODUCT_SHARE_COLORS")
    return {str(color).upper(): slot for slot, color in enumerate(colors)}


def share_colors(spec: Spec, ctx: TouchContext) -> Spec:
    """도넛(역할 `share_pie`) 조각 색 · 조각 글 색을 같은 칸의 새 색으로 바꾼 새 사전. 지금 앱 색이
    아닌 조각(「기타」)은 그대로다."""
    from capa_simulation.design.tokens import palette_value

    slots = _share_slot_map(ctx.mode)
    colors = palette_value(ctx.mode, "HOME_SHARE_COLORS")
    inks = palette_value(ctx.mode, "HOME_SHARE_LABEL_INKS")
    data = list(spec.get("data") or [])
    for index in roles("lob.months", spec)["share_pie"]:
        trace = data[index]
        marker = trace.get("marker") or {}
        font = trace.get("textfont") or {}
        painted = [slots.get(str(color).upper()) for color in marker.get("colors") or []]
        new_marker = {
            **marker,
            "colors": [
                color if slot is None else colors[slot]
                for color, slot in zip(marker.get("colors") or [], painted, strict=True)
            ],
        }
        new_font = dict(font)
        if isinstance(font.get("color"), list):
            new_font["color"] = [
                ink if slot is None else inks[slot]
                for ink, slot in zip(font["color"], painted, strict=True)
            ]
        data[index] = {**trace, "marker": new_marker, "textfont": new_font}
    return {**spec, "data": data}


def share_legend_colors(spec: Spec, ctx: TouchContext) -> Spec:
    """범례 주석의 색 네모(■ span) 색을 같은 칸의 새 색으로 바꾼 새 사전 — 글은 그대로. 넣는 색
    글자는 토큰 값에서 읽는다."""
    from capa_simulation.design.tokens import palette_value

    slots = _share_slot_map(ctx.mode)
    colors = palette_value(ctx.mode, "HOME_SHARE_COLORS")

    def swap(match: re.Match[str]) -> str:
        slot = slots.get(match.group(2).upper())
        return match.group(0) if slot is None else f"{match.group(1)}{colors[slot]}{match.group(3)}"

    layout = spec.get("layout") or {}
    annotations = [
        {**note, "text": _LEGEND_SWATCH.sub(swap, str(note["text"]))}
        if _LEGEND_SWATCH.search(str(note.get("text") or ""))
        else note
        for note in layout.get("annotations") or []
    ]
    return {**spec, "layout": {**layout, "annotations": annotations}}


# 제품 비중 범례 눌러 따라 보기(hc-share-da — 2026-12-13 보드 답 home-share 다 「범례에서 제품을
# 누르면 모든 달 도넛에서 그 제품만 색을 남기고 나머지는 회색」). 서버는 범례 칸 자리(라벨 그림
# px)와 제품 이름 · 흐린 색을 준다 — 화면은 범례 위에 보이지 않는 단추를 얹고, 누르면 받은 월 그림
# 덩이의 도넛 조각 색만 바꿔 다시 그린다(화면에 색 글자를 두지 않으려고 흐린 색도 덩이에 싣는다).


def _legend_box(
    note: Mapping[str, Any], plot: home_marks._Plot, *, rows: int, single: bool
) -> home_marks.Box:
    """범례 주석 하나의 칸 상자(라벨 그림 px) — 그림 함수의 범례 칸 셈(두 칸 · 줄 높이 · 오른쪽
    틈)과 같다."""
    from capa_simulation.components.home_lob_figures import (
        _PRODUCT_SHARE_LEGEND_GUTTER_PX,
        _PRODUCT_SHARE_LEGEND_ROW_PX,
        _PRODUCT_SHARE_LEGEND_TIGHT_ROW_PX,
        _PRODUCT_SHARE_LEGEND_X,
    )

    width = (_PRODUCT_SHARE_LEGEND_X[1] - _PRODUCT_SHARE_LEGEND_X[0]) * plot.plot_width
    width -= _PRODUCT_SHARE_LEGEND_GUTTER_PX
    row = _PRODUCT_SHARE_LEGEND_ROW_PX if rows <= 3 else _PRODUCT_SHARE_LEGEND_TIGHT_ROW_PX
    x = float(note.get("x") or 0.0) * plot.plot_width + plot.left
    left = x - width / 2 if single else x
    middle = plot.top + (1 - float(note.get("y") or 0.0)) * plot.plot_height
    return {
        "x": home_marks._px(left),
        "y": home_marks._px(middle - row / 2),
        "w": home_marks._px(width),
        "h": home_marks._px(row),
    }


def share_legend(specs: Mapping[str, Spec | None], ctx: TouchContext) -> dict[str, Any] | None:
    """`home/share.legend` — 범례 항목마다 온전한 제품 이름(도넛 조각 이름과 같은 글) · 칸
    번호(「기타」 는 None) · 칸 상자(라벨 그림 px). 항목은 계산 결과(도넛 칸)에서 그림 함수와 같은
    차례로 읽고(`product_share_legend` · `_legend_rows_within_limit`), 자리는 손질 뒤 라벨 그림의
    범례 주석(같은 차례)에서 잰다. 흐린 색은 `tokens.BORDER`. 범례가 없으면 세우지 않는다."""
    from capa_simulation.components.home_lob_figures import (
        _PRODUCT_SHARE_LEGEND_COLUMNS,
        PRODUCT_SHARE_LEGEND_FONT_SIZE_PX,
        _legend_rows_within_limit,
        product_share_legend,
    )
    from capa_simulation.design import tokens

    spec = specs.get("lob.labels")
    plot = None if spec is None else home_marks._Plot.of(spec, width=float(ctx.label_width))
    if spec is None or plot is None:
        return None
    entries = _legend_rows_within_limit(product_share_legend(ctx.frames.lob().product_share_cells))
    notes = [
        note
        for note in (spec.get("layout") or {}).get("annotations") or []
        if (note.get("font") or {}).get("size") == PRODUCT_SHARE_LEGEND_FONT_SIZE_PX
        and _LEGEND_ENTRY.fullmatch(str(note.get("text") or ""))
    ]
    if not entries or len(notes) != len(entries):
        return None
    rows = math.ceil(len(entries) / _PRODUCT_SHARE_LEGEND_COLUMNS)
    return {
        "items": [
            {
                "product": name,
                "slot": slot,
                "box": _legend_box(note, plot, rows=rows, single=len(entries) == 1),
            }
            for (name, slot), note in zip(entries, notes, strict=True)
        ],
        "muted": tokens.BORDER,
    }


# 판정 범례 달 수(hc-head-da — 2026-12-13 보드 답 home-head 다 + 메모 「확보는 숫자 띄우지말고
# 경고와 부족만 숫자 띄우고」). 범례 칩 셋(확보 · 경고 · 부족) 가운데 경고 · 부족 뒤에 이 기간
# 생산계획 LOB 의 그 판정 달 수를 싣는다 — 계산 달만(과거 실적 · 연 합계 칸 뺌), 달마다 그 달
# 기준(달 예외). 셈은 겹층 재료 marks 의 `lob` 줄 판정(데이터 — `thresholds.status`)을 센다 —
# 그래서 확보율 보정 · 선행 B/O · 과부족 보기 어느 꼴이든 막대 색과 같다. 확보 수 · 경계 숫자는
# 싣지 않는다.
LEGEND_ITEMS: Final = (("secure", "확보"), ("warning", "경고"), ("shortage", "부족"))
LEGEND_COUNTED: Final = frozenset({"warning", "shortage"})


def legend(specs: Mapping[str, Spec | None], ctx: TouchContext) -> dict[str, Any] | None:
    """`home/legend` — 판정 칩 셋(차례 확보 · 경고 · 부족)과 경고 · 부족의 LOB 판정 달 수(확보는
    None). marks(이음에서 앞 줄 — `ctx.notes["marks"]`)가 없으면 세우지 않는다."""
    made = ctx.notes.get("marks")
    if not isinstance(made, Mapping):
        return None
    verdict = home_marks.COLS.index("verdict")
    counts = Counter(row[verdict] for row in made.get("lob") or [])
    return {
        "items": [
            {
                "verdict": name,
                "label": label,
                "count": counts.get(name, 0) if name in LEGEND_COUNTED else None,
            }
            for name, label in LEGEND_ITEMS
        ]
    }


# ---- L2b 요약 ----


# ---- L3 주요공정 · 상세 B/N ----


# --------------------------------------------------------------------------- 카드 손질 차례 표
# 함수 자리(위 갈래 머리) 뒤에 둔다 — 표가 부를 함수가 먼저 서야 한다. 갈래는 제 묶음 안에만
# 카드마다 한 줄씩 단다(묶음 안 차례는 그 갈래가 정함). 이음 두 줄은 고치지 않는다 — 라벨 칸
# 줄임(L0b)이 라벨 글 더하기(L1 · L3)보다 먼저, marks(L0a)가 새 덩이 맨 앞이다. 묶음 사이 주석 한
# 줄은 지우지 않는다 — 나란한 두 갈래가 이웃 묶음을 채워도 합칠 때 줄이 맞닿지 않게 하는 칸막이다.
# 손질 묶음 L0b — 라벨 칸 200 · 띠 40
TOUCHES_L0B: tuple[Touch, ...] = (
    Touch("hc-frame-na", "lob.labels", partial(fit_labels, block="lob.labels")),
    Touch("hc-frame-na", "plan_detail.labels", partial(fit_labels, block="plan_detail.labels")),
    Touch("hc-frame-na", "key_process.labels", partial(fit_labels, block="key_process.labels")),
    Touch("hc-frame-na", "bottleneck.labels", partial(fit_labels, block="bottleneck.labels")),
)
# 손질 묶음 L1 — 생산계획 LOB 덩이
TOUCHES_L1: tuple[Touch, ...] = (
    Touch("hc-top5", "lob.months", top5_reference),
    Touch("hc-lob-da", "lob.months", lob_gap),
    Touch("hc-share-ga", "lob.months", share_colors),
    Touch("hc-top5", "lob.labels", top5_label),
    Touch("hc-lob-da", "lob.labels", lob_gap_label),
    Touch("hc-share-ga", "lob.labels", share_legend_colors),
)
# 손질 묶음 L2a — 계획 세부수량 · 덤벨
TOUCHES_L2A: tuple[Touch, ...] = ()
# 손질 묶음 L3 — 주요공정 · 상세 B/N
TOUCHES_L3: tuple[Touch, ...] = ()
# 손질 이음(고치지 않음)
TOUCHES: tuple[Touch, ...] = (*TOUCHES_L0B, *TOUCHES_L1, *TOUCHES_L2A, *TOUCHES_L3)

# 새 덩이 묶음 L0a — marks(이음 맨 앞)
EXTRA_L0A: tuple[Extra, ...] = (Extra("hc-marks", "marks", home_marks.marks),)
# 새 덩이 묶음 L1 — 범례 · 생산계획 LOB 보기 · 제품 비중 범례
EXTRA_L1: tuple[Extra, ...] = (
    Extra("hc-lob-da", "lob_chart", lob_chart),
    Extra("hc-share-da", "share.legend", share_legend),
    Extra("hc-head-da", "legend", legend),
)
# 새 덩이 묶음 L2b — 요약
EXTRA_L2B: tuple[Extra, ...] = ()
# 새 덩이 묶음 L3 — 상세 B/N 접기
EXTRA_L3: tuple[Extra, ...] = ()
# 새 덩이 이음(고치지 않음)
EXTRA_BLOCKS: tuple[Extra, ...] = (*EXTRA_L0A, *EXTRA_L1, *EXTRA_L2B, *EXTRA_L3)
