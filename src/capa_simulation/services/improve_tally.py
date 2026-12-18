# Purpose: 범위에 든 개선 카드의 수(개선 · 층별 · 분류별 · 칸 · 구역)를 세는 순수 함수를 둔다.

"""개선 카드 수 — 2D 지도 · FAB 층마다 수 · 카드 목록 · 개선 보고 · 엑셀 · 메일 글이 함께 쓴다.

셈은 모두 `in_view`(= `improve_range.in_range` 인 줄)를 바탕으로 한다. 그래서 같은 기간 · 같은 보는
날이면 어디서 세어도 같다 — 개선 = 완료 + 진행 중, 층별 합 = 개선, 분류별 합 = 개선, 한 층의 칸 합 =
구역 합 + 구역 밖 = 그 층 핀 수. 핀 뭉치기 · 배율 · 받은 수로 칠하기만 브라우저 몫이다.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Final, Protocol, TypeVar

from capa_simulation.services.fab_layout import FLOOR_KEYS, floor_param
from capa_simulation.services.improve_around import PlanBox, inside
from capa_simulation.services.improve_range import Dated, in_range, started_in, state_on

DENSITY_CELL: Final = 10.0
_FLOOR_RANK: Final = {floor_param(key): rank for rank, key in enumerate(FLOOR_KEYS)}


class Row(Dated, Protocol):
    """수를 셀 때 읽는 카드 칸 — 요약 줄과 카드 판이 함께 채운다."""

    @property
    def no(self) -> int: ...

    @property
    def floor(self) -> str: ...

    @property
    def x(self) -> float: ...

    @property
    def y(self) -> float: ...

    @property
    def cat(self) -> int | None: ...


R = TypeVar("R", bound=Row)


@dataclass(frozen=True)
class Tally:
    total: int
    done: int
    doing: int
    started: int
    by_floor: tuple[tuple[str, int], ...]
    by_cat: tuple[tuple[int | None, int], ...]


@dataclass(frozen=True)
class CellCount:
    col: int
    row: int
    count: int


@dataclass(frozen=True)
class ZoneCount:
    name: str
    count: int


@dataclass(frozen=True)
class ZoneTally:
    zones: tuple[ZoneCount, ...]
    outside: int


def floor_order(words: Iterable[str]) -> list[str]:
    """층 낱말(「C1-2F」)을 FAB 층 차례로 — 모르는 낱말은 뒤(글자 차례). 같은 낱말은 한 번만."""
    unique = set(words)
    known = sorted((word for word in unique if word in _FLOOR_RANK), key=_FLOOR_RANK.__getitem__)
    return known + sorted(word for word in unique if word not in _FLOOR_RANK)


def in_view(rows: Iterable[R], start: date, end: date, day: date) -> list[R]:
    """범위에 든 줄(받은 차례)."""
    return [row for row in rows if in_range(row, start, end, day)]


def _cat_key(cat: int | None) -> tuple[int, int]:
    return (1, 0) if cat is None else (0, cat)


def tally(rows: Iterable[Row], start: date, end: date, day: date) -> Tally:
    """개선 = 완료 + 진행 중, 그중 기간 안에 시작, 층별(층 차례) · 분류별(id 차례, 분류 없음
    맨 끝)."""
    seen = in_view(rows, start, end, day)
    done = sum(1 for row in seen if state_on(row, day) == "done")
    floors = Counter(row.floor for row in seen)
    cats = Counter(row.cat for row in seen)
    return Tally(
        total=len(seen),
        done=done,
        doing=len(seen) - done,
        started=sum(1 for row in seen if started_in(row, start, end)),
        by_floor=tuple((floor, floors[floor]) for floor in floor_order(floors)),
        by_cat=tuple((cat, cats[cat]) for cat in sorted(cats, key=_cat_key)),
    )


def floor_counts(rows: Iterable[Row], start: date, end: date, day: date) -> dict[str, int]:
    """층마다 범위 안 핀 수(층 차례) — 0 인 층은 싣지 않는다. 합 = 개선."""
    floors = Counter(row.floor for row in in_view(rows, start, end, day))
    return {floor: floors[floor] for floor in floor_order(floors)}


def cell_counts(
    rows: Iterable[Row],
    floor: str,
    start: date,
    end: date,
    day: date,
    *,
    size: float = DENSITY_CELL,
    canvas: tuple[float, float] | None = None,
) -> tuple[CellCount, ...]:
    """한 층의 밀도 칸 수 — 칸 (floor(x / size), floor(y / size)), (열, 줄) 차례, 0 칸은 뺀다.

    `canvas`(도면 w · h)를 주면 칸 번호를 도면 안 칸(0 ~ ceil(변 / size) - 1)으로
    죈다 — 도면 밖 판정은 테 위 · 테 밖 아주 조금을 도면 안으로 보므로, 그 핀이 그려지지
    않는 칸에 세이지 않게(칸 합 = 핀 수가 그림에서도 맞게) 바로 안쪽 칸에 센다."""
    if not size > 0:
        raise ValueError(f"밀도 칸 한 변은 0 보다 커야 합니다: {size}")

    def index(value: float, extent: float | None) -> int:
        at = math.floor(value / size)
        if extent is None:
            return at
        return min(max(at, 0), max(math.ceil(extent / size) - 1, 0))

    width, height = canvas if canvas is not None else (None, None)
    cells = Counter(
        (index(row.x, width), index(row.y, height))
        for row in in_view(rows, start, end, day)
        if row.floor == floor
    )
    return tuple(CellCount(col, line, cells[(col, line)]) for col, line in sorted(cells))


def zone_counts(
    rows: Iterable[Row],
    floor: str,
    zones: Sequence[PlanBox],
    start: date,
    end: date,
    day: date,
) -> ZoneTally:
    """한 층의 구역 수 — 핀 하나는 품은 구역 가운데 넓이가 가장 작은 하나(같으면 앞 차례)에만 센다.

    그래서 구역 수의 합 + 구역 밖 = 그 층 범위의 핀 수다. 구역은 받은 차례 그대로 0 도 싣는다."""
    counts = [0] * len(zones)
    outside = 0
    for row in in_view(rows, start, end, day):
        if row.floor != floor:
            continue
        holding = [index for index, zone in enumerate(zones) if inside(zone, row.x, row.y)]
        if not holding:
            outside += 1
            continue
        counts[min(holding, key=lambda index: (zones[index].w * zones[index].h, index))] += 1
    return ZoneTally(
        zones=tuple(ZoneCount(zone.name, count) for zone, count in zip(zones, counts, strict=True)),
        outside=outside,
    )
