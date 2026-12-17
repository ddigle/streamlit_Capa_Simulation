# Purpose: 개선 카드 자리의 그때 이름과 「도면 밖」 판정을 셈하는 순수 함수를 둔다.

"""개선 카드 그때 이름 · 도면 밖.

카드는 층 + 칸 좌표 한 점이다. 넣을 때 그날 공식 도면에서 둘레 이름을 글로 남겨(설비를 옮겨도 핀은
제자리다), 도면이 바뀐 뒤에도 그때 무엇 곁이었는지 보인다. 도면이 줄거나 층이 꺼져 점이 도면 밖이 된
카드는 막지 않고 「도면 밖」 으로 가린다.

- **좌표.** 편집기 상자와 같다 — 칸 단위, 원점 왼쪽 아래, 상자는 (x, y) → (x + w, y + h)
  (돌린 뒤의 축 정렬 상자). 경계 위 점은 안이다.
- **그때 이름.** 점을 품은 영역 모두 · 베이 모두(도면 차례), 점을 품거나 상자 가장자리까지 5칸 안인
  Main 설비 가운데 가까운 3대(같은 거리는 이름 차례), 가장 가까운 기둥 하나(같은 거리는 이름 차례).
  빈 이름은 고르기 전에 뺀다. 같은 이름은 한 번만 싣는다(설비는 그 이름 상자 가운데 가장 가까운
  거리로 잰다). 목록마다 24개 · 이름마다 64자(넘으면 63자 + 「…」).
- 공식 도면을 여는 일(문맥 · 세션)은 창구 몫이다(`api/improve_plan`). 여기는 받은 상자만 센다.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Final, Literal, Protocol

NEAR_CELLS: Final = 5.0
NEAR_UNITS: Final = 3
AROUND_ITEMS: Final = 24
AROUND_CHARS: Final = 64
# 소수 1자리 좌표의 덧셈 끝수(12.3 + 4.5 = 16.799…)가 경계 위 점을 밖으로 밀지 않게 두는 여유.
_EPSILON: Final = 1e-9
_ELLIPSIS: Final = "…"

OffPlan = Literal["canvas", "floor_off", "no_floor"]


@dataclass(frozen=True)
class PlanBox:
    """도면 상자 하나 — 칸 단위 · 원점 왼쪽 아래(편집기 상자)."""

    name: str
    x: float
    y: float
    w: float
    h: float


@dataclass(frozen=True)
class FloorFrame:
    """도면 밖 판정의 가벼운 재료 — 층 캔버스와 켬/끔(세션 없음)."""

    floor: str
    canvas_w: float
    canvas_h: float
    active: bool


@dataclass(frozen=True)
class FloorPlan:
    """그날 공식 도면 한 층."""

    floor: str
    day: date
    canvas_w: float
    canvas_h: float
    active: bool
    zones: tuple[PlanBox, ...]
    bays: tuple[PlanBox, ...]
    units: tuple[PlanBox, ...]
    columns: tuple[PlanBox, ...]


class FrameLike(Protocol):
    @property
    def canvas_w(self) -> float: ...

    @property
    def canvas_h(self) -> float: ...

    @property
    def active(self) -> bool: ...


@dataclass(frozen=True)
class AroundNames:
    """그때 이름 — 저장 꼴 `improve_store.Around` 와 칸 이름 · 꼴이 같다."""

    zones: tuple[str, ...]
    bays: tuple[str, ...]
    units: tuple[str, ...]
    columns: tuple[str, ...]


def inside(box: PlanBox, x: float, y: float) -> bool:
    """점이 상자 안인가 — 경계 위 = 안."""
    return (
        box.x - _EPSILON <= x <= box.x + box.w + _EPSILON
        and box.y - _EPSILON <= y <= box.y + box.h + _EPSILON
    )


def distance(box: PlanBox, x: float, y: float) -> float:
    """점에서 상자 가장자리까지 거리(칸). 안이면 0."""
    dx = max(box.x - x, 0.0, x - (box.x + box.w))
    dy = max(box.y - y, 0.0, y - (box.y + box.h))
    return math.hypot(dx, dy)


def clip_name(name: str) -> str:
    """이름 하나를 64자 안으로 — 넘으면 63자 + 「…」."""
    return name if len(name) <= AROUND_CHARS else name[: AROUND_CHARS - 1] + _ELLIPSIS


def _names(boxes: Iterable[PlanBox]) -> tuple[str, ...]:
    """빈 이름을 빼고 같은 이름은 처음 하나만, 24개까지."""
    seen: dict[str, None] = {}
    for box in boxes:
        name = clip_name(box.name.strip())
        if name:
            seen.setdefault(name, None)
    return tuple(seen)[:AROUND_ITEMS]


def _nearest(boxes: Iterable[PlanBox], x: float, y: float) -> list[tuple[float, str]]:
    """(거리, 이름) — 이름마다 가장 가까운 상자 거리, 거리 → 이름 차례. 빈 이름은 뺀다."""
    best: dict[str, float] = {}
    for box in boxes:
        name = clip_name(box.name.strip())
        if not name:
            continue
        gap = distance(box, x, y)
        if name not in best or gap < best[name]:
            best[name] = gap
    return sorted((gap, name) for name, gap in best.items())


def around_of(plan: FloorPlan, x: float, y: float) -> AroundNames:
    """그날 공식 도면에서 점 (x, y) 의 그때 이름."""
    units = [name for gap, name in _nearest(plan.units, x, y) if gap <= NEAR_CELLS + _EPSILON][
        :NEAR_UNITS
    ]
    columns = [name for _, name in _nearest(plan.columns, x, y)][:1]
    return AroundNames(
        zones=_names(box for box in plan.zones if inside(box, x, y)),
        bays=_names(box for box in plan.bays if inside(box, x, y)),
        units=tuple(units),
        columns=tuple(columns),
    )


def off_plan(frame: FrameLike | None, x: float, y: float) -> OffPlan | None:
    """지금 공식 도면에서 점이 밖인 까닭 — 층 없음 · 층 꺼짐 · 캔버스 밖. 안이면 None."""
    if frame is None:
        return "no_floor"
    if not frame.active:
        return "floor_off"
    on_canvas = (
        -_EPSILON <= x <= frame.canvas_w + _EPSILON and -_EPSILON <= y <= frame.canvas_h + _EPSILON
    )
    return None if on_canvas else "canvas"
