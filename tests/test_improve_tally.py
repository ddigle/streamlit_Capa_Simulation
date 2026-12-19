# Purpose: 개선 카드 수(개선 · 층별 · 분류별 · 칸 · 구역)의 합이 핀 수와 같은지 붙든다.

"""`capa_simulation.services.improve_tally` — 합성 카드 열두 장이 씨앗이다.

26.11.16 ~ 26.12.16 에 개선 12(완료 5 · 진행 중 7) · 그중 새로 시작 6 · 층별 C1 1F 3 · C1 2F 6 ·
C1 3F 3 · 분류별 5 · 4 · 3 이 나오게 짠 합성 카드(`BOARD_ROWS`)이고, 범위 밖 · 숨김 · 앞날 시작
카드를 섞어 그것이 세지지 않는지도 본다. 개선 보고 · 엑셀 시험도 이 카드를 읽어 쓴다.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

import pytest

from capa_simulation.services.improve_around import PlanBox
from capa_simulation.services.improve_tally import (
    DENSITY_CELL,
    CellCount,
    Row,
    Tally,
    ZoneCount,
    cell_counts,
    floor_counts,
    floor_order,
    in_view,
    tally,
    zone_counts,
)

DAY = date(2026, 12, 16)
START, END = date(2026, 11, 16), date(2026, 12, 16)


@dataclass(frozen=True)
class FakeRow:
    """요약 줄 꼴(`improve_store.IndexRow` 와 같은 칸) — 개선 보고 시험도 쓴다."""

    no: int
    floor: str
    x: float
    y: float
    cat: int | None
    before: date
    after: date | None = None
    n_after: int = 0
    hidden: bool = False
    title: str = ""
    place: str = ""
    author: str = "DEMO 사용자 A"
    n_before: int = 1
    cover_before: int | None = 1
    cover_after: int | None = None


def done_row(
    no: int, floor: str, x: float, y: float, cat: int | None, before: date, after: date, title: str
) -> FakeRow:
    return FakeRow(
        no=no,
        floor=floor,
        x=x,
        y=y,
        cat=cat,
        before=before,
        after=after,
        n_after=1,
        title=title,
        place=f"DEMO 영역 {no}",
        cover_after=2,
    )


def doing_row(
    no: int, floor: str, x: float, y: float, cat: int | None, before: date, title: str
) -> FakeRow:
    return FakeRow(
        no=no, floor=floor, x=x, y=y, cat=cat, before=before, title=title, place=f"DEMO 영역 {no}"
    )


D = date
# 완료 다섯(제목 · 층 · 분류 · 전 · 후).
BOARD_ROWS: tuple[FakeRow, ...] = (
    done_row(1, "C1-2F", 12.0, 8.0, 1, D(2026, 11, 20), D(2026, 12, 5), "배관 정리"),
    done_row(2, "C1-1F", 25.0, 30.0, 2, D(2026, 11, 5), D(2026, 11, 25), "통로 표시 다시 칠함"),
    done_row(3, "C1-2F", 15.0, 35.0, 2, D(2026, 11, 18), D(2026, 11, 28), "공구 선반 자리 옮김"),
    done_row(4, "C1-3F", 70.0, 10.0, 3, D(2026, 11, 24), D(2026, 12, 9), "배기 덕트 받침 보강"),
    done_row(5, "C1-2F", 18.0, 9.5, 1, D(2026, 12, 1), D(2026, 12, 12), "케이블 덮개 바꿈"),
    doing_row(6, "C1-1F", 40.0, 10.0, 1, D(2026, 10, 20), "통로 조명 바꿈"),
    doing_row(7, "C1-1F", 90.0, 50.0, 3, D(2026, 11, 10), "배수구 덮개 손봄"),
    doing_row(8, "C1-2F", 110.0, 55.0, 3, D(2026, 12, 10), "안전 펜스 보강"),
    doing_row(9, "C1-2F", 60.0, 40.0, 1, D(2026, 11, 1), "케이블 받침 바꿈"),
    doing_row(10, "C1-2F", 65.0, 42.0, 2, D(2026, 11, 30), "바닥 표시 더함"),
    doing_row(11, "C1-3F", 20.0, 20.0, 1, D(2026, 10, 25), "선반 이름표 붙임"),
    doing_row(12, "C1-3F", 30.0, 25.0, 2, D(2026, 11, 12), "소화기 자리 옮김"),
    # 세지 않는 것 — 범위 앞에 끝남 · 숨김 · 보는 날 뒤에 시작.
    done_row(13, "C1-2F", 5.0, 5.0, 1, D(2026, 10, 30), D(2026, 11, 14), "받침대 높이 맞춤"),
    replace(doing_row(14, "C1-2F", 6.0, 6.0, 2, D(2026, 12, 1), "숨긴 카드"), hidden=True),
    doing_row(15, "C2-1F", 6.0, 6.0, None, D(2026, 12, 17), "내일 시작"),
)


def _as_row(row: Row) -> Row:
    return row


def test_the_board_page_one_numbers() -> None:
    rows = [_as_row(row) for row in BOARD_ROWS]
    assert tally(rows, START, END, DAY) == Tally(
        total=12,
        done=5,
        doing=7,
        started=6,
        by_floor=(("C1-1F", 3), ("C1-2F", 6), ("C1-3F", 3)),
        by_cat=((1, 5), (2, 4), (3, 3)),
    )


def test_tally_sums_match_the_rows_in_range() -> None:
    seen = in_view(BOARD_ROWS, START, END, DAY)
    assert [row.no for row in seen] == list(range(1, 13))
    result = tally(BOARD_ROWS, START, END, DAY)
    assert result.total == len(seen) == result.done + result.doing
    assert sum(count for _, count in result.by_floor) == result.total
    assert sum(count for _, count in result.by_cat) == result.total
    assert floor_counts(BOARD_ROWS, START, END, DAY) == dict(result.by_floor)
    assert sum(floor_counts(BOARD_ROWS, START, END, DAY).values()) == result.total


def test_in_view_keeps_the_given_order() -> None:
    shuffled = tuple(reversed(BOARD_ROWS))
    assert [row.no for row in in_view(shuffled, START, END, DAY)] == list(range(12, 0, -1))


def test_zero_floors_and_categories_are_left_out_and_no_category_goes_last() -> None:
    rows = (
        doing_row(1, "C3-6F", 1.0, 1.0, None, D(2026, 12, 1), "가"),
        doing_row(2, "C1-1F", 1.0, 1.0, 4, D(2026, 12, 1), "나"),
        doing_row(3, "C1-1F", 1.0, 1.0, 2, D(2026, 12, 1), "다"),
        doing_row(4, "C5-2F", 1.0, 1.0, None, D(2026, 12, 1), "라"),
        doing_row(5, "C2-1F", 1.0, 1.0, 9, D(2025, 1, 1), "마"),
    )
    hidden_only = replace(rows[4], hidden=True)
    result = tally((*rows[:4], hidden_only), START, END, DAY)
    assert result.by_floor == (("C1-1F", 2), ("C3-6F", 1), ("C5-2F", 1))
    assert result.by_cat == ((2, 1), (4, 1), (None, 2))
    assert floor_counts((*rows[:4], hidden_only), START, END, DAY) == {
        "C1-1F": 2,
        "C3-6F": 1,
        "C5-2F": 1,
    }
    assert tally((), START, END, DAY) == Tally(0, 0, 0, 0, (), ())


def test_floor_order_follows_the_fab_floor_keys_and_puts_unknown_words_last() -> None:
    words = ["C2-1F", "Z-9F", "C1-2F", "C1-1F", "C5-6F", "C1-10F", "C1-2F", "A-1F"]
    assert floor_order(words) == ["C1-1F", "C1-2F", "C2-1F", "C5-6F", "A-1F", "C1-10F", "Z-9F"]
    assert floor_order([]) == []


def test_cell_counts_add_up_to_the_floor_pins() -> None:
    cells = cell_counts(BOARD_ROWS, "C1-2F", START, END, DAY)
    assert DENSITY_CELL == 10.0
    assert cells == (
        CellCount(col=1, row=0, count=2),  # 12, 8 · 18, 9.5
        CellCount(col=1, row=3, count=1),  # 15, 35
        CellCount(col=6, row=4, count=2),  # 60, 40 · 65, 42
        CellCount(col=11, row=5, count=1),  # 110, 55
    )
    assert sum(cell.count for cell in cells) == floor_counts(BOARD_ROWS, START, END, DAY)["C1-2F"]
    assert cell_counts(BOARD_ROWS, "C4-1F", START, END, DAY) == ()


def test_cell_edges_and_size() -> None:
    rows = (
        doing_row(1, "C1-1F", 0.0, 0.0, None, D(2026, 12, 1), "가"),
        doing_row(2, "C1-1F", 10.0, 9.9, None, D(2026, 12, 1), "나"),
        doing_row(3, "C1-1F", 400.0, 400.0, None, D(2026, 12, 1), "다"),
    )
    assert cell_counts(rows, "C1-1F", START, END, DAY) == (
        CellCount(0, 0, 1),
        CellCount(1, 0, 1),
        CellCount(40, 40, 1),
    )
    assert cell_counts(rows, "C1-1F", START, END, DAY, size=20.0) == (
        CellCount(0, 0, 2),
        CellCount(20, 20, 1),
    )
    with pytest.raises(ValueError, match="밀도 칸"):
        cell_counts(rows, "C1-1F", START, END, DAY, size=0.0)


def test_cells_on_the_canvas_edge_are_held_in_the_last_inside_cell() -> None:
    """도면 밖 판정은 테 위 · 테 밖 아주 조금을 도면 안으로 본다 — 도면(400 × 300칸)을
    주면 오른 · 위 테 위 핀과 테 밖 아주 조금 밖 핀이 그려지는 마지막 칸에 세여 칸 합 =
    핀 수다. 변이 칸 크기의 배수가 아니면 마지막 칸은 잘린 칸(40 = ceil(405 / 10) - 1)이다."""
    rows = (
        doing_row(1, "C1-1F", 400.0, 150.0, None, D(2026, 12, 1), "가"),
        doing_row(2, "C1-1F", 120.0, 300.0, None, D(2026, 12, 1), "나"),
        doing_row(3, "C1-1F", 400.0, 300.0, None, D(2026, 12, 1), "다"),
        doing_row(4, "C1-1F", -1e-10, -1e-10, None, D(2026, 12, 1), "라"),
        doing_row(5, "C1-1F", 395.0, 295.0, None, D(2026, 12, 1), "마"),
    )
    held = cell_counts(rows, "C1-1F", START, END, DAY, canvas=(400.0, 300.0))
    assert held == (
        CellCount(0, 0, 1),
        CellCount(12, 29, 1),
        CellCount(39, 15, 1),
        CellCount(39, 29, 2),
    )
    assert sum(cell.count for cell in held) == len(rows)
    assert max(cell.col for cell in held) * DENSITY_CELL < 400.0
    assert cell_counts(rows[:1], "C1-1F", START, END, DAY, canvas=(405.0, 300.0)) == (
        CellCount(40, 15, 1),
    )
    # 도면을 주지 않으면 지금처럼 floor 그대로다.
    assert cell_counts(rows[:1], "C1-1F", START, END, DAY) == (CellCount(40, 15, 1),)


def test_zone_counts_take_the_smallest_holding_zone_and_add_up() -> None:
    zones = [
        PlanBox("DEMO 영역 큰", x=0.0, y=0.0, w=120.0, h=60.0),
        PlanBox("DEMO 영역 1", x=10.0, y=0.0, w=10.0, h=10.0),
        PlanBox("DEMO 영역 1 같은 넓이", x=10.0, y=0.0, w=10.0, h=10.0),
        PlanBox("DEMO 영역 빈", x=100.0, y=0.0, w=5.0, h=5.0),
        PlanBox("DEMO 영역 2", x=55.0, y=35.0, w=15.0, h=10.0),
    ]
    result = zone_counts(BOARD_ROWS, "C1-2F", zones, START, END, DAY)
    assert result.zones == (
        ZoneCount("DEMO 영역 큰", 2),  # 15, 35 · 110, 55
        ZoneCount("DEMO 영역 1", 2),  # 12, 8 · 18, 9.5 — 같은 넓이면 앞 차례
        ZoneCount("DEMO 영역 1 같은 넓이", 0),
        ZoneCount("DEMO 영역 빈", 0),
        ZoneCount("DEMO 영역 2", 2),  # 60, 40 · 65, 42
    )
    assert result.outside == 0
    pins = floor_counts(BOARD_ROWS, START, END, DAY)["C1-2F"]
    assert sum(zone.count for zone in result.zones) + result.outside == pins

    small = zone_counts(BOARD_ROWS, "C1-2F", zones[1:], START, END, DAY)
    assert small.outside == 2
    assert sum(zone.count for zone in small.zones) + small.outside == pins
    assert zone_counts(BOARD_ROWS, "C1-2F", [], START, END, DAY).outside == pins
