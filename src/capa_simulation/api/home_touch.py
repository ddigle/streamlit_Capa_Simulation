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

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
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


# ---- L2a 계획 세부수량 · 덤벨 ----


# ---- L1 생산계획 LOB 덩이 ----


# ---- L2b 요약 ----
# 「Capa 요약」 글은 사람이 HOME 설정에서 쓴 공용 자유 글이다(`app_meta.global_summary_note`
# — 리비전과 상관없이 하나). 글은 고치지 않고 표지 자리(글자 차례 — 파이썬 글자 = 코드
# 포인트)만 싣는다.
#
# - 링크: 「YY.MM + 빈칸 + 공정 이름」. 공정 이름은 이 회차의 표시명(Proc Rename)과 원래 이름
#   둘 다, 긴 이름 먼저(「Pre B/D」 ⊃ 「Pre」). 달은 이 회차 월 축의 계산 달만(과거 실적 ·
#   연 합계 · 축 밖 달 · 「26년 12월」 같은 다른 꼴은 잇지 않음). 이을 칸은 marks 에서
#   주요공정 → 상세 B/N → 생산계획 LOB 차례로 그 공정 · 그 달의 확보율 있는 칸이 처음 있는
#   곳이고, 없으면 잇지 않는다. 풍선 값(확보율 · 판정 · 가용 · 소요)은 그 칸 그대로다(판정은
#   marks 가 데이터로 정한 값). 이름 바로 뒤가 영문 · 숫자면 다른 낱말이고, 한글이면 그 한글
#   덩이가 통째로 닫힌 조사 · 어미 목록(`_SUMMARY_TAILS`)에 있을 때만 이름이다(「Pre B/D는」 은
#   잇고, 한글로 끝나는 이름 뒤 「기」 처럼 다른 낱말이 붙으면 잇지 않음).
# - 굵게 · 판정: 달(YY.MM) · 퍼센트 · 「경고」 · 「확보」 는 굵게(`bold`), 「부족」 은 판정 글자 꼴
#   (`verdict` — ■ + 낱말). 판정 꼴은 「부족」 하나다 — 사람이 쓴 글의 판정 낱말을 넓히면 지금
#   회차 계산 판정처럼 읽힌다(UI-DAT-03). 낱말은 앞이 한글 · 영문 · 숫자가 아니고 뒤에 붙은 한글이
#   조사 조각으로 남김없이 나뉠 때만이다(「부족으로」 는 「부족」 두 글자, 「부족분」 · 「확보율」 ·
#   「미확보」 · 「부족한」 은 낱말 밖). 링크 안의 달은 링크 하나다(겹치지 않음 — 굵게는 화면이
#   링크 글 앞 달에 함께 단다).
SUMMARY_LINK_ORDER: Final = (("key", "key_process"), ("bn", "bottleneck"), ("lob", "lob"))
SUMMARY_VERDICT_WORDS: Final = {"shortage": "부족", "warning": "경고", "secure": "확보"}
_SUMMARY_MONTH: Final = re.compile(r"(?<![0-9.])[0-9]{2}\.(?:0[1-9]|1[0-2])(?![0-9]|\.[0-9])")
_SUMMARY_GAP: Final = re.compile(r"[ \u00a0]+")
# 이름 · 낱말 바로 뒤에 붙어도 그 이름 · 낱말로 보는 한글 덩이 — 조각을 잇지 않고 덩이 통째로만
# 맞춘다(「요인」 · 「과다」 · 「라인」 같은 다른 낱말이 조각 둘로 갈려 들지 않게). 하다 · 되다 꼴
# (「부족한」 · 「부족하여」 · 「확보됨」)은 넣지 않는다. 빠진 꼴은 표지 없이 글 그대로일 뿐이라
# 모자라는 쪽으로 둔다.
_SUMMARY_TAILS: Final = frozenset(
    # 조사
    "이 가 은 는 을 를 의 에 에서 에게 께 한테 으로 로 와 과 랑 이랑 도 만 까지 부터 보다 처럼"
    " 만큼 마다 뿐 이나 나 이든 든 이라도 라도 조차 마저 밖에"
    # 겹친 조사
    " 에는 에도 에만 에서는 에서도 에서만 에서의 에게는 으로는 으로도 으로만 으로의 로는 로도 로만"
    " 로의 와는 과는 와도 과도 와의 과의 까지는 까지도 까지의 부터는 부터도 만은 만도 만이 만을"
    " 보다는 보다도 처럼은 처럼도 은요 는요 도요 만요"
    # 이다 꼴(받침 뒤)
    " 이다 이며 이고 이면 이라 이라서 이라고 이라는 이라면 이란 이지만 이므로 이니 이니까 이어서"
    " 이어도 이었다 이었고 이었으며 이었음 이었는데 이었지만 이었으나 이었던 인 인데 인데도 인지"
    " 임 입니다 입니다만 이에요 이죠 이지요 이고요 이네요"
    # 이다 꼴(홀소리 뒤 — 「확보다」 · 「경고였다」)
    " 다 며 고 면 라 라서 라고 라는 라면 란 지만 므로 니 니까 여서 여도 였다 였고 였으며 였음"
    " 였는데 였지만 였으나 였던 예요 죠 지요 고요 네요".split()
)
_SUMMARY_HANGUL_RUN: Final = re.compile("[\uac00-\ud7a3]*")
_SUMMARY_PERCENT: Final = re.compile(r"(?<![0-9A-Za-z.])[+\-\u2212]?[0-9]+(?:\.[0-9]+)?%")
SUMMARY_BOLD_WORDS: Final = ("경고", "확보")
SUMMARY_VERDICT_WORD: Final = ("부족", "shortage")
# 낱말 뒤에 붙어도 그 낱말로 보는 조사 조각(이어 붙은 「으로도」 · 「에서는」 · 「이었다」 는 이
# 조각들의 이음).
_SUMMARY_PARTICLES: Final = frozenset(
    "이 가 은 는 을 를 의 에 에서 에게 으로 로 와 과 도 만 까지 부터 보다 처럼 만큼 이나 나 이다 다"
    " 이며 며 이고 고 이면 면 이라 라 인 임 입니다 이었 였 었 요 이에요 예요 뿐".split()
)


def summary_spans(specs: Mapping[str, Spec | None], ctx: TouchContext) -> dict[str, Any] | None:
    """「Capa 요약」 글의 표지 자리(`home/summary_note.spans`) — 글이 비면 덩이를 세우지 않는다
    (`home/summary_note` 와 같은 조건). 자리는 시작 차례로 겹치지 않는다."""
    note = str(ctx.done.summary_profile.note)
    if not note.strip():
        return None
    items = _summary_links(note, ctx)
    items += _summary_marks(note, items)
    return {"items": sorted(items, key=lambda item: int(item["start"]))}


def _summary_links(note: str, ctx: TouchContext) -> list[dict[str, Any]]:
    from capa_simulation.services.month_columns import month_label

    marks: Mapping[str, Any] = ctx.notes.get("marks") or {}
    labels = [str(label) for label in ctx.done.month_labels]
    calculated = {month_label(int(month)) for month in ctx.done.calculated_months}
    names = _summary_names(ctx, marks)
    out: list[dict[str, Any]] = []
    for found in _SUMMARY_MONTH.finditer(note):
        month = found.group(0)
        gap = _SUMMARY_GAP.match(note, found.end())
        if gap is None or month not in calculated or month not in labels:
            continue
        named = _summary_name_at(note, gap.end(), names)
        if named is None:
            continue
        name, process = named
        m = labels.index(month)
        cell = _summary_cell(marks, m, process)
        if cell is None:
            continue
        section, row = cell
        out.append(
            {
                "start": found.start(),
                "end": gap.end() + len(name),
                "kind": "link",
                "month": month,
                "process": str(ctx.done.labels.label(process)),
                "section": section,
                "m": m,
                "tip": _summary_tip(row, list(marks.get("cols") or [])),
            }
        )
    return out


def _summary_names(ctx: TouchContext, marks: Mapping[str, Any]) -> list[tuple[str, str]]:
    """찾을 공정 이름(글 → 원 공정), 긴 이름 먼저. 원 공정은 이 회차 확보율 표 · marks 칸의
    공정이다. 표시명이 다른 공정의 원래 이름과 같으면 표시명 쪽이다(화면에 그 글로 보이는
    공정)."""
    originals: set[str] = set()
    rates = ctx.done.securement_rate
    if rates is not None and not rates.empty:
        originals.update(str(value).strip() for value in rates["공정"].dropna().tolist())
    cols = list(marks.get("cols") or [])
    if "process" in cols:
        at = cols.index("process")
        for name, _section in SUMMARY_LINK_ORDER:
            originals.update(str(row[at]) for row in marks.get(name) or [] if row[at])
    originals.discard("")
    found = {name: name for name in originals}
    # 표시명을 가진 공정만 다시 쓴다 — 표시명이 없는 공정이 제 이름으로 되쓰면 같은 글의 주인이
    # 도는 차례(집합 · 해시 씨앗)를 따라 바뀐다. 두 공정이 같은 표시명이면 이름 차례로 뒤가 이긴다.
    for name in sorted(originals):
        shown = str(ctx.done.labels.label(name)).strip()
        if shown and shown != name:
            found[shown] = name
    return sorted(found.items(), key=lambda item: (-len(item[0]), item[0]))


def _summary_name_at(note: str, at: int, names: list[tuple[str, str]]) -> tuple[str, str] | None:
    """`at` 에서 시작하는 공정 이름(긴 것 먼저) — 이름 바로 뒤가 영문 · 숫자면 다른 낱말(오타
    등)이고, 한글이면 조사 · 어미 덩이일 때만 그 이름이다."""
    for name, process in names:
        end = at + len(name)
        if not note.startswith(name, at):
            continue
        if end < len(note) and note[end].isascii() and note[end].isalnum():
            continue
        if not _summary_tail(note, end):
            continue
        return name, process
    return None


def _summary_tail(note: str, at: int) -> bool:
    """`at` 에서 이어지는 한글 덩이가 없거나, 통째로 닫힌 조사 · 어미 목록에 있나."""
    match = _SUMMARY_HANGUL_RUN.match(note, at)
    run = match.group(0) if match else ""
    return not run or run in _SUMMARY_TAILS


def _summary_cell(marks: Mapping[str, Any], m: int, process: str) -> tuple[str, list[Any]] | None:
    """이을 칸 — 주요공정 → 상세 B/N → 생산계획 LOB 차례로 그 달 · 그 공정의 확보율 있는 칸."""
    cols = list(marks.get("cols") or [])
    if not {"m", "process", "rate"} <= set(cols):
        return None
    at_m, at_process, at_rate = (cols.index(name) for name in ("m", "process", "rate"))
    for name, section in SUMMARY_LINK_ORDER:
        for row in marks.get(name) or []:
            if row[at_m] == m and row[at_process] == process and row[at_rate] is not None:
                return section, list(row)
    return None


def _summary_tip(row: list[Any], cols: list[str]) -> dict[str, Any]:
    """풍선 값 — 확보율 · 판정은 marks 칸, 가용 · 소요는 그 칸 이동 정보(그림 풍선과 같은 꼴
    「12.0대」)."""
    from capa_simulation.components.home_figure_common import _format_equipment_count
    from capa_simulation.process_detail_state import HOME_CELL_LINK_FIELDS

    cell = dict(zip(cols, row, strict=False))
    link = cell.get("link")
    values: dict[str, Any] = {}
    if isinstance(link, (list, tuple)) and len(link) == len(HOME_CELL_LINK_FIELDS):
        values = dict(zip(HOME_CELL_LINK_FIELDS, link, strict=True))
    verdict = cell.get("verdict")
    return {
        "rate": cell.get("rate"),
        "verdict": verdict,
        "word": SUMMARY_VERDICT_WORDS.get(str(verdict)),
        "avail": _format_equipment_count(values.get("available")),
        "need": _format_equipment_count(values.get("required")),
    }


def _summary_marks(note: str, taken: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """굵게 · 판정 자리 — 이미 선 자리(링크)와 앞에 선 자리에 겹치는 것은 뺀다(같은 시작이면 긴
    것)."""
    found: list[tuple[int, int, dict[str, Any]]] = []
    for pattern in (_SUMMARY_MONTH, _SUMMARY_PERCENT):
        found += [(hit.start(), hit.end(), {"kind": "bold"}) for hit in pattern.finditer(note)]
    for word in SUMMARY_BOLD_WORDS:
        found += [(start, end, {"kind": "bold"}) for start, end in _summary_words(note, word)]
    word, tone = SUMMARY_VERDICT_WORD
    marked = {"kind": "verdict", "tone": tone}
    found += [(start, end, dict(marked)) for start, end in _summary_words(note, word)]
    claimed = [(int(item["start"]), int(item["end"])) for item in taken]
    out: list[dict[str, Any]] = []
    for start, end, extra in sorted(found, key=lambda hit: (hit[0], -hit[1])):
        if any(start < right and left < end for left, right in claimed):
            continue
        claimed.append((start, end))
        out.append({"start": start, "end": end, **extra})
    return out


def _summary_words(note: str, word: str) -> list[tuple[int, int]]:
    """낱말 자리 — 앞이 한글 · 영문 · 숫자가 아니고, 뒤에 붙은 한글이 조사 조각으로 나뉠 때만."""
    out = []
    for hit in re.finditer(re.escape(word), note):
        start, end = hit.span()
        if start and _summary_letter(note[start - 1]):
            continue
        tail = end
        while tail < len(note) and _summary_hangul(note[tail]):
            tail += 1
        if _summary_particles(note[end:tail]):
            out.append((start, end))
    return out


def _summary_hangul(char: str) -> bool:
    return "\uac00" <= char <= "\ud7a3"


def _summary_letter(char: str) -> bool:
    return _summary_hangul(char) or (char.isascii() and char.isalnum())


def _summary_particles(run: str) -> bool:
    """조사 조각들로 남김없이 나뉘나(빈 글은 참)."""
    longest = max(len(piece) for piece in _SUMMARY_PARTICLES)
    split = [True] + [False] * len(run)
    for end in range(1, len(run) + 1):
        split[end] = any(
            split[start] and run[start:end] in _SUMMARY_PARTICLES
            for start in range(max(0, end - longest), end)
        )
    return split[-1]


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
TOUCHES_L2A: tuple[Touch, ...] = ()
# 손질 묶음 L3 — 주요공정 · 상세 B/N
TOUCHES_L3: tuple[Touch, ...] = ()
# 손질 이음(고치지 않음)
TOUCHES: tuple[Touch, ...] = (*TOUCHES_L0B, *TOUCHES_L1, *TOUCHES_L2A, *TOUCHES_L3)

# 새 덩이 묶음 L0a — marks(이음 맨 앞)
EXTRA_L0A: tuple[Extra, ...] = (Extra("hc-marks", "marks", home_marks.marks),)
# 새 덩이 묶음 L1 — 범례 · 생산계획 LOB 보기 · 제품 비중 범례
EXTRA_L1: tuple[Extra, ...] = ()
# 새 덩이 묶음 L2b — 요약
EXTRA_L2B: tuple[Extra, ...] = (Extra("hc-sum-ga", "summary_note.spans", summary_spans),)
# 새 덩이 묶음 L3 — 상세 B/N 접기
EXTRA_L3: tuple[Extra, ...] = ()
# 새 덩이 이음(고치지 않음)
EXTRA_BLOCKS: tuple[Extra, ...] = (*EXTRA_L0A, *EXTRA_L1, *EXTRA_L2B, *EXTRA_L3)
