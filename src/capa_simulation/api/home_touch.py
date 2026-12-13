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
from typing import TYPE_CHECKING, Any, Final, Literal, cast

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


# ---- L2b 요약 ----


# ---- L3 주요공정 · 상세 B/N ----
# 상세 B/N 막대를 칸 바닥 얇은 띠로(hc-bn-na — 2026-12-13 HOME 차트 개선 보드 답 home-bn 나).
# 길 · 증감 · 값 · 증가 테 막대를 칸 가운데에서 `BN_STRIP_DROP_PX` 아래로 내려 폭
# `BN_STRIP_WIDTH_PX` 띠로 두고(테 0), 공정 이름 글은 `BN_NAME_LIFT_PX` 올려 칸 가운데에 다시
# 놓는다. 그림은 「데이터 1 = 1px」 이라 y 를 px 로 옮긴다. 맨 앞 투명 표적(누름 · 풍선)과 판정 색
# 배열 · customdata 는 그대로다.
BN_STRIP_DROP_PX: Final = 9.5
BN_STRIP_WIDTH_PX: Final = 4
BN_NAME_LIFT_PX: Final = 2.2
BN_BAR_ROLES: Final = ("track", "delta", "value", "ring")


def bn_thin_bars(spec: Spec, _ctx: TouchContext) -> Spec:
    """상세 B/N 월 그림의 막대 역할 trace 를 칸 아래 띠로, 이름 글을 칸 가운데로 옮긴 새 사전."""
    found = roles("bottleneck.months", spec)
    data = list(spec.get("data") or [])
    for role in BN_BAR_ROLES:
        for index in found[role]:
            trace = data[index]
            marker = dict(trace.get("marker") or {})
            marker["line"] = {**(marker.get("line") or {}), "width": 0}
            data[index] = {
                **trace,
                "y": [
                    float(value) - BN_STRIP_DROP_PX for value in home_marks._values(trace.get("y"))
                ],
                "width": BN_STRIP_WIDTH_PX,
                "marker": marker,
            }
    for index in found["name"]:
        trace = data[index]
        data[index] = {
            **trace,
            "y": [float(value) + BN_NAME_LIFT_PX for value in home_marks._values(trace.get("y"))],
        }
    return {**spec, "data": data}


# 주요공정 공정 이름 옆 첫 부족 달(hc-key-na — 보드 답 home-key 나). 라벨 칸을 둘로 — 왼쪽 공정
# 이름(칸 폭 − `KEY_FIRST_SHORT_PX`, 그 폭에 맞춰 잰 글꼴 폭으로 다시 줄임) · 오른쪽 「첫 부족」
# 칸. 줄마다 계산 달(과거 실적 · 연 합계 뺌) 가운데 처음 판정이 부족인 달을 「■ 26.12」 꼴로
# 적는다 — ■ 만 부족 색, 달 글은 본문 색 굵게(앱 판정 글자 꼴 — 밝음 부족 색 글은 흰 바탕 4.5:1
# 에 못 미침). 부족이 없는 줄은 빈칸이다(UI-DAT-06). 판정은 히트맵 칸 색과 같은 길
# (`thresholds.status(rate, month)` — 달 예외 기준).
KEY_FIRST_SHORT_PX: Final = 56
KEY_FIRST_SHORT_FONT_PX: Final = 12
KEY_FIRST_SHORT_HEAD: Final = "첫 부족"
SHORTAGE: Final = "shortage"


def key_first_shorts(ctx: TouchContext) -> dict[str, int]:
    """고른 공정 → 계산 달 가운데 처음 부족인 달(`YYYYMM`). 부족이 없는 공정은 키가 없다."""
    import pandas as pd

    from capa_simulation.components.home_key_process_figures import key_process_rows

    done = ctx.done
    processes = [str(process) for process in done.applied_key_processes]
    rows = key_process_rows(done.securement_rate, processes, done.month_labels)
    calculated = {int(month) for month in done.calculated_months}
    found: dict[str, int] = {}
    for process, month, rate in sorted(
        zip(rows["공정"].astype("string"), rows["생산계획년월"], rows["확보율"], strict=True),
        key=lambda row: int(row[1]),
    ):
        name, number = str(process), int(month)
        if name in found or number not in calculated or bool(pd.isna(rate)):
            continue
        if done.thresholds.status(float(rate), number) == SHORTAGE:
            found[name] = number
    return found


def key_short_name_markup(value: object, width: float) -> str:
    """첫 부족 칸 옆 이름 칸 `width` 에 맞춰 자른 공정명. 폭은 잰 글꼴 폭
    (`home_figure_common._table_label_width_units` — 계획 세부수량 분류 칸 줄임과 같은 셈)으로
    센다 — 반각 0.6 셈(`_text_width_units`)은 대문자 · 넓은 글자가 많은 이름을 좁게 잡아 바로 옆
    첫 부족 달 글을 덮는다(「WWWWWWWWWWWWWW…」 12.8px — 브라우저 잼)."""
    from capa_simulation.components.home_dimensions import (
        KEY_PROCESS_NAME_FONT_SIZE_PX,
        KEY_PROCESS_NAME_INSET_PX,
    )
    from capa_simulation.components.home_figure_common import (
        BOTTLENECK_NAME_ELLIPSIS,
        _table_label_width_units,
    )

    process = str(value)
    budget = (width - 2 * KEY_PROCESS_NAME_INSET_PX) / KEY_PROCESS_NAME_FONT_SIZE_PX
    if _table_label_width_units(process) <= budget:
        return html.escape(process)
    room = budget - _table_label_width_units(BOTTLENECK_NAME_ELLIPSIS)
    kept: list[str] = []
    used = 0.0
    for character in process:
        units = _table_label_width_units(character)
        if used + units > room:
            break
        kept.append(character)
        used += units
    return html.escape("".join(kept) + BOTTLENECK_NAME_ELLIPSIS)


def key_first_short_markup(month: int) -> str:
    """「■ 26.12」 — ■ 만 부족 색(`tokens.STATUS_SHORTAGE`), 달 글은 굵게(글 색은 주석 글꼴 색)."""
    from capa_simulation.design import tokens
    from capa_simulation.services.month_columns import month_label

    return f'<span style="color:{tokens.STATUS_SHORTAGE}">■</span> <b>{month_label(month)}</b>'


def key_first_short(spec: Spec, ctx: TouchContext) -> Spec:
    """주요공정 라벨 그림 — 이름 주석은 왼쪽 칸 가운데로 옮겨 그 폭으로 다시 줄이고(`text` ·
    `x`), 머리 「주요공정」 도 왼쪽 칸 가운데로(`x`), 끝에 「첫 부족」 머리 · 줄마다 첫 부족 달
    주석을 더한 새 사전. 공정이 없을 때의 표 자리 글은 그대로다."""
    from capa_simulation.components.home_dimensions import (
        KEY_PROCESS_HEADER_HEIGHT_PX,
        KEY_PROCESS_NAME_FONT_SIZE_PX,
        KEY_PROCESS_ROW_HEIGHT_PX,
    )
    from capa_simulation.components.process_labels import ProcessLabels
    from capa_simulation.design import tokens

    processes = [str(process) for process in ctx.done.applied_key_processes]
    if not processes:
        return {**spec}
    labels = ctx.done.labels or ProcessLabels()
    width = float(ctx.label_width)
    names_width = width - KEY_FIRST_SHORT_PX
    names_x = names_width / 2 / width
    shorts_x = (width - KEY_FIRST_SHORT_PX / 2) / width
    table_height = KEY_PROCESS_HEADER_HEIGHT_PX + len(processes) * KEY_PROCESS_ROW_HEIGHT_PX
    header_y = 1 - KEY_PROCESS_HEADER_HEIGHT_PX / 2 / table_height
    layout = spec.get("layout") or {}
    annotations = list(layout.get("annotations") or [])
    for index, annotation in enumerate(annotations):
        if math.isclose(float(annotation.get("y") or 0.0), header_y, abs_tol=1e-9):
            annotations[index] = {**annotation, "x": names_x}
            break
    shorts = key_first_shorts(ctx)
    added: list[dict[str, Any]] = []
    for row, process in enumerate(processes):
        name = labels.label(process)
        drawn = key_process_name_markup(name, width)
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
                    "text": key_short_name_markup(name, names_width),
                    "x": names_x,
                }
                break
        if process in shorts:
            added.append(
                _key_short_note(key_first_short_markup(shorts[process]), shorts_x, y, tokens.TEXT)
            )
    head = _key_short_note(KEY_FIRST_SHORT_HEAD, shorts_x, header_y, tokens.TEXT_MUTED)
    return {**spec, "layout": {**layout, "annotations": [*annotations, head, *added]}}


def _key_short_note(text: str, x: float, y: float, color: str) -> dict[str, Any]:
    from capa_simulation.design import tokens

    return {
        "x": x,
        "y": y,
        "xref": "paper",
        "yref": "paper",
        "text": text,
        "showarrow": False,
        "xanchor": "center",
        "yanchor": "middle",
        "font": {
            "color": color,
            "size": KEY_FIRST_SHORT_FONT_PX,
            "family": tokens.FONT_FAMILY,
        },
    }


# 상세 B/N 10위까지 + 펼치기(hc-bn-da — 보드 답 home-bn 다). 새 덩이 셋(`EXTRA_L3`):
# - `bottleneck.fold`: 접는 자리 — 머리 · 줄 높이 · 접는 순위 · 순위 수 · 접은 높이(머리 + 접는
#   순위 × 줄).
# - `bottleneck.labels.fold` · `bottleneck.months.fold`: 접은 꼴 10줄 짝 — 순위 ≤ 10 으로 거른 줄로
#   같은 그림 함수(`build_bottleneck_detail_figures` — 고치지 않음)를 한 번 더 불러 같은 손질
#   (`apply`)을 건 그림. 받은 덩이를 그릇으로 자르면 10위 칸 풍선이 그릇 아래끝에 잘려(풍선은 그림
#   높이 안에서 자리를 잡음 — 10위 칸 풍선 아래끝 352.7px > 326, 샘플 관측) 접은 꼴은 그림 높이
#   자체가 326 인 짝을 그린다. 위 열 줄의 px 자리는 두 짝이 같다(머리 · 줄 높이가 같고 위에서부터
#   셈). 순위가 접는 순위 이하면 짝을 짓지 않는다(접기 단추 없음).
BN_FOLD_RANK: Final = 10
_BN_FOLD_PAIR: Final = "bottleneck.fold.pair"


def bn_fold(specs: Mapping[str, Spec | None], ctx: TouchContext) -> dict[str, Any] | None:
    """접는 자리 덩이 — 상세 B/N 월 그림이 서지 않으면 None."""
    from capa_simulation.components.home_dimensions import (
        BOTTLENECK_DETAIL_HEADER_HEIGHT_PX,
        BOTTLENECK_DETAIL_ROW_HEIGHT_PX,
    )

    if specs.get("bottleneck.months") is None:
        return None
    head, row = BOTTLENECK_DETAIL_HEADER_HEIGHT_PX, BOTTLENECK_DETAIL_ROW_HEIGHT_PX
    return {
        "head": head,
        "row": row,
        "fold_rank": BN_FOLD_RANK,
        "ranks": bn_rank_count(ctx),
        "height": head + BN_FOLD_RANK * row,
    }


def bn_rank_count(ctx: TouchContext) -> int:
    """상세 B/N 그림의 줄 수 — 그림 함수와 같은 셈(월 축 달의 가장 큰 순위, 없으면 1)."""
    frame = ctx.frames.bottleneck_details()
    shown = frame.loc[frame["년월"].astype("string").isin(ctx.done.month_labels)]
    return 1 if shown.empty else max(int(shown["순위"].max()), 1)


def bn_fold_pair(ctx: TouchContext) -> tuple[Spec, Spec] | None:
    """접은 꼴 10줄 짝(라벨 · 월 — 손질 뒤 사전). 순위가 접는 순위 이하면 None. 두 덩이 줄이
    함께 쓰도록 한 요청에 한 번 짓는다(요청 프레임 칸 `Frames._once` — `ctx.notes` 는 손질 ·
    덩이 값만)."""

    def build() -> tuple[Spec, Spec] | None:
        if bn_rank_count(ctx) <= BN_FOLD_RANK:
            return None
        from capa_simulation.components.home_figures import build_bottleneck_detail_figures

        frame = ctx.frames.bottleneck_details()
        done = ctx.done
        labels, months = build_bottleneck_detail_figures(
            monthly_bottleneck_details=frame.loc[frame["순위"] <= BN_FOLD_RANK],
            month_labels=done.month_labels,
            thresholds=done.thresholds,
            process_labels=done.labels,
            year_total_labels=done.year_total_labels,
            past_month_labels=done.past_month_labels,
        )
        drawn = specs_of({"bottleneck.labels": labels, "bottleneck.months": months})
        return (
            apply("bottleneck.labels", cast(Spec, drawn["bottleneck.labels"]), ctx),
            apply("bottleneck.months", cast(Spec, drawn["bottleneck.months"]), ctx),
        )

    pair: tuple[Spec, Spec] | None = ctx.frames._once(_BN_FOLD_PAIR, build)
    return pair


def _bn_fold_payload(side: Literal["labels", "months"], ctx: TouchContext) -> dict[str, Any] | None:
    """짝 하나를 받은 덩이와 같은 설정(`home_view.FIGURE_BLOCKS` — 라벨 static · 월 hover +
    누름)으로 싣는다."""
    from capa_simulation.api.figures import figure_payload, home_cell_click
    from capa_simulation.api.home_view import FIGURE_BLOCKS, LOB_MONTHS_CONFIG
    from capa_simulation.components.plotly_layout import hover_chart_config, static_chart_config

    pair = bn_fold_pair(ctx)
    if pair is None:
        return None
    name = f"bottleneck.{side}"
    [(config, clickable)] = [(kind, click) for block, kind, click in FIGURE_BLOCKS if block == name]
    configs = {
        "static": static_chart_config(),
        "hover": hover_chart_config(),
        "lob": dict(LOB_MONTHS_CONFIG),
    }
    payload: dict[str, Any] = figure_payload(
        pair[0 if side == "labels" else 1],
        mode=ctx.mode,
        config=configs[config],
        click=home_cell_click() if clickable else None,
    )
    return payload


def bn_fold_labels(_specs: Mapping[str, Spec | None], ctx: TouchContext) -> dict[str, Any] | None:
    return _bn_fold_payload("labels", ctx)


def bn_fold_months(_specs: Mapping[str, Spec | None], ctx: TouchContext) -> dict[str, Any] | None:
    return _bn_fold_payload("months", ctx)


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
TOUCHES_L1: tuple[Touch, ...] = ()
# 손질 묶음 L2a — 계획 세부수량 · 덤벨
TOUCHES_L2A: tuple[Touch, ...] = ()
# 손질 묶음 L3 — 주요공정 · 상세 B/N
TOUCHES_L3: tuple[Touch, ...] = (
    Touch("hc-bn-na", "bottleneck.months", bn_thin_bars),
    Touch("hc-key-na", "key_process.labels", key_first_short),
)
# 손질 이음(고치지 않음)
TOUCHES: tuple[Touch, ...] = (*TOUCHES_L0B, *TOUCHES_L1, *TOUCHES_L2A, *TOUCHES_L3)

# 새 덩이 묶음 L0a — marks(이음 맨 앞)
EXTRA_L0A: tuple[Extra, ...] = (Extra("hc-marks", "marks", home_marks.marks),)
# 새 덩이 묶음 L1 — 범례 · 생산계획 LOB 보기 · 제품 비중 범례
EXTRA_L1: tuple[Extra, ...] = ()
# 새 덩이 묶음 L2b — 요약
EXTRA_L2B: tuple[Extra, ...] = ()
# 새 덩이 묶음 L3 — 상세 B/N 접기
EXTRA_L3: tuple[Extra, ...] = (
    Extra("hc-bn-da", "bottleneck.fold", bn_fold),
    Extra("hc-bn-da", "bottleneck.labels.fold", bn_fold_labels),
    Extra("hc-bn-da", "bottleneck.months.fold", bn_fold_months),
)
# 새 덩이 이음(고치지 않음)
EXTRA_BLOCKS: tuple[Extra, ...] = (*EXTRA_L0A, *EXTRA_L1, *EXTRA_L2B, *EXTRA_L3)
