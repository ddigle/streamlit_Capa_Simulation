# Purpose: 개선 카드 그때 이름 · 도면 밖 판정(services/improve_around)의 경계와 자르기를 붙든다.

"""`capa_simulation.services.improve_around` — 합성 도면(`DEMO-EQP-*` · 「DEMO 영역 n」)만 쓴다.

거리 경계는 부동소수로 정확히 나타나는 값(5 · 3-4-5 삼각형)으로 잰다.
"""

from __future__ import annotations

import dataclasses
from datetime import date

import pytest

from capa_simulation.services.improve_around import (
    AROUND_CHARS,
    AROUND_ITEMS,
    NEAR_CELLS,
    NEAR_UNITS,
    AroundNames,
    FloorFrame,
    FloorPlan,
    FrameLike,
    PlanBox,
    around_of,
    clip_name,
    distance,
    inside,
    off_plan,
)

DAY = date(2026, 12, 17)


def _plan(
    *,
    zones: tuple[PlanBox, ...] = (),
    bays: tuple[PlanBox, ...] = (),
    units: tuple[PlanBox, ...] = (),
    columns: tuple[PlanBox, ...] = (),
    active: bool = True,
) -> FloorPlan:
    return FloorPlan(
        floor="C1-2F",
        day=DAY,
        canvas_w=120.0,
        canvas_h=60.0,
        active=active,
        zones=zones,
        bays=bays,
        units=units,
        columns=columns,
    )


def test_constants_match_the_contract() -> None:
    assert (NEAR_CELLS, NEAR_UNITS, AROUND_ITEMS, AROUND_CHARS) == (5.0, 3, 24, 64)
    assert [field.name for field in dataclasses.fields(AroundNames)] == [
        "zones",
        "bays",
        "units",
        "columns",
    ]


@pytest.mark.parametrize(
    ("x", "y", "expected"),
    [
        (10.0, 20.0, True),  # 왼쪽 아래 모서리
        (30.0, 25.0, True),  # 오른쪽 위 모서리
        (20.0, 20.0, True),  # 아래 변
        (10.0, 22.5, True),  # 왼쪽 변
        (9.9, 22.5, False),
        (30.1, 22.5, False),
        (20.0, 25.1, False),
        (20.0, 19.9, False),
    ],
)
def test_points_on_the_edge_are_inside(x: float, y: float, expected: bool) -> None:
    box = PlanBox("DEMO 영역 1", x=10.0, y=20.0, w=20.0, h=5.0)
    assert inside(box, x, y) is expected


def test_decimal_sums_do_not_push_an_edge_point_out() -> None:
    box = PlanBox("DEMO 영역 1", x=4.1, y=0.1, w=0.1, h=0.7)
    assert 4.1 + 0.1 < 4.2 and 0.1 + 0.7 < 0.8  # 끝수가 모자란 합 — 여유가 없으면 밖으로 밀린다
    assert inside(box, 4.2, 0.8)


def test_distance_is_to_the_box_edge() -> None:
    box = PlanBox("DEMO-EQP-01", x=10.0, y=10.0, w=10.0, h=10.0)
    assert distance(box, 15.0, 15.0) == 0.0
    assert distance(box, 25.0, 15.0) == 5.0
    assert distance(box, 23.0, 24.0) == 5.0  # 3 · 4 · 5
    assert distance(box, 5.0, 10.0) == 5.0


def test_units_within_five_cells_are_named_and_the_edge_counts() -> None:
    plan = _plan(
        units=(
            PlanBox("DEMO-EQP-01", x=0.0, y=0.0, w=10.0, h=10.0),  # 거리 5 — 경계 안
            PlanBox("DEMO-EQP-02", x=20.0, y=0.0, w=10.0, h=10.0),  # 거리 5 — 경계 안
            PlanBox("DEMO-EQP-03", x=0.0, y=20.0, w=10.0, h=10.0),  # 거리 √(25 + 25) — 밖
            PlanBox("DEMO-EQP-04", x=15.5, y=20.0, w=1.0, h=1.0),  # 거리 15 — 밖
        )
    )
    names = around_of(plan, 15.0, 5.0)
    assert names.units == ("DEMO-EQP-01", "DEMO-EQP-02")
    just_out = _plan(units=(PlanBox("DEMO-EQP-05", x=20.5, y=0.0, w=1.0, h=1.0),))
    assert around_of(just_out, 15.0, 0.0).units == ()
    diagonal = _plan(units=(PlanBox("DEMO-EQP-06", x=18.0, y=4.0, w=1.0, h=1.0),))
    assert around_of(diagonal, 15.0, 0.0).units == ("DEMO-EQP-06",)


def test_the_nearest_three_units_with_ties_in_name_order() -> None:
    plan = _plan(
        units=(
            PlanBox("DEMO-EQP-09", x=12.0, y=0.0, w=1.0, h=1.0),  # 거리 2
            PlanBox("DEMO-EQP-08", x=12.0, y=0.0, w=1.0, h=1.0),  # 거리 2 — 이름이 앞
            PlanBox("DEMO-EQP-07", x=14.0, y=0.0, w=1.0, h=1.0),  # 거리 4
            PlanBox("DEMO-EQP-01", x=8.0, y=0.0, w=1.0, h=1.0),  # 거리 1
            PlanBox("DEMO-EQP-02", x=0.0, y=0.0, w=1.0, h=1.0),  # 거리 9 — 밖
        )
    )
    assert around_of(plan, 10.0, 0.5).units == ("DEMO-EQP-01", "DEMO-EQP-08", "DEMO-EQP-09")


def test_a_unit_drawn_as_several_boxes_counts_once_at_its_nearest_box() -> None:
    plan = _plan(
        units=(
            PlanBox("DEMO-EQP-01", x=30.0, y=0.0, w=1.0, h=1.0),  # 같은 이름의 먼 상자
            PlanBox("DEMO-EQP-02", x=12.0, y=0.0, w=1.0, h=1.0),  # 거리 2
            PlanBox("DEMO-EQP-01", x=11.0, y=0.0, w=1.0, h=1.0),  # 거리 1
            PlanBox("DEMO-EQP-03", x=13.0, y=0.0, w=1.0, h=1.0),  # 거리 3
            PlanBox("DEMO-EQP-04", x=14.0, y=0.0, w=1.0, h=1.0),  # 거리 4
        )
    )
    assert around_of(plan, 10.0, 0.5).units == ("DEMO-EQP-01", "DEMO-EQP-02", "DEMO-EQP-03")


def test_blank_names_are_dropped_before_the_cut() -> None:
    plan = _plan(
        zones=(PlanBox(" ", x=0.0, y=0.0, w=50.0, h=50.0),),
        units=(
            PlanBox("", x=10.0, y=0.0, w=1.0, h=1.0),
            PlanBox("  ", x=10.0, y=0.0, w=1.0, h=1.0),
            PlanBox("DEMO-EQP-01", x=12.0, y=0.0, w=1.0, h=1.0),
        ),
        columns=(
            PlanBox("", x=10.0, y=0.0, w=0.5, h=0.5),
            PlanBox("A-3", x=20.0, y=0.0, w=0.5, h=0.5),
        ),
    )
    names = around_of(plan, 10.0, 0.5)
    assert names.zones == ()
    assert names.units == ("DEMO-EQP-01",)
    assert names.columns == ("A-3",)


def test_every_zone_and_bay_holding_the_point_in_plan_order() -> None:
    plan = _plan(
        zones=(
            PlanBox("DEMO 영역 2", x=0.0, y=0.0, w=100.0, h=50.0),
            PlanBox("DEMO 영역 1", x=5.0, y=5.0, w=10.0, h=10.0),
            PlanBox("DEMO 영역 3", x=50.0, y=0.0, w=10.0, h=10.0),  # 점 밖
            PlanBox("DEMO 영역 2", x=0.0, y=0.0, w=20.0, h=20.0),  # 같은 이름 — 한 번만
        ),
        bays=(
            PlanBox("B1", x=0.0, y=0.0, w=20.0, h=20.0),
            PlanBox("B2", x=10.0, y=10.0, w=5.0, h=5.0),
        ),
    )
    names = around_of(plan, 10.0, 10.0)
    assert names.zones == ("DEMO 영역 2", "DEMO 영역 1")
    assert names.bays == ("B1", "B2")


def test_the_nearest_column_only_with_ties_in_name_order() -> None:
    plan = _plan(
        columns=(
            PlanBox("B-1", x=12.0, y=0.0, w=1.0, h=1.0),  # 거리 2
            PlanBox("A-9", x=7.0, y=0.0, w=1.0, h=1.0),  # 거리 2 — 이름이 앞
            PlanBox("C-1", x=40.0, y=0.0, w=1.0, h=1.0),
        )
    )
    assert around_of(plan, 10.0, 0.5).columns == ("A-9",)
    far = _plan(columns=(PlanBox("Z-1", x=100.0, y=50.0, w=1.0, h=1.0),))
    assert around_of(far, 0.0, 0.0).columns == ("Z-1",)  # 거리 상한이 없다
    assert around_of(_plan(), 0.0, 0.0) == AroundNames((), (), (), ())


def test_lists_stop_at_24_and_names_at_64_characters() -> None:
    zones = tuple(PlanBox(f"DEMO 영역 {n:02d}", x=0.0, y=0.0, w=10.0, h=10.0) for n in range(30))
    names = around_of(_plan(zones=zones), 5.0, 5.0)
    assert len(names.zones) == AROUND_ITEMS
    assert names.zones[0] == "DEMO 영역 00" and names.zones[-1] == "DEMO 영역 23"

    exact = "가" * AROUND_CHARS
    long = "나" * (AROUND_CHARS + 6)
    assert clip_name(exact) == exact
    assert clip_name(long) == "나" * (AROUND_CHARS - 1) + "…"
    assert len(clip_name(long)) == AROUND_CHARS
    plan = _plan(
        bays=(PlanBox(long, x=0.0, y=0.0, w=10.0, h=10.0),),
        units=(PlanBox(long, x=0.0, y=0.0, w=10.0, h=10.0),),
        columns=(PlanBox(exact, x=0.0, y=0.0, w=1.0, h=1.0),),
    )
    clipped = around_of(plan, 5.0, 5.0)
    assert clipped.bays == (clip_name(long),)
    assert clipped.units == (clip_name(long),)
    assert clipped.columns == (exact,)


def _frame(frame: FrameLike | None) -> FrameLike | None:
    return frame


@pytest.mark.parametrize(
    ("frame", "x", "y", "expected"),
    [
        (None, 1.0, 1.0, "no_floor"),
        (FloorFrame("C1-2F", 120.0, 60.0, active=False), 1.0, 1.0, "floor_off"),
        (FloorFrame("C1-2F", 120.0, 60.0, active=False), 500.0, 1.0, "floor_off"),
        (FloorFrame("C1-2F", 120.0, 60.0, active=True), 120.1, 1.0, "canvas"),
        (FloorFrame("C1-2F", 120.0, 60.0, active=True), 1.0, 60.1, "canvas"),
        (FloorFrame("C1-2F", 120.0, 60.0, active=True), 120.0, 60.0, None),
        (FloorFrame("C1-2F", 120.0, 60.0, active=True), 0.0, 0.0, None),
    ],
)
def test_off_plan_words(frame: FloorFrame | None, x: float, y: float, expected: str | None) -> None:
    assert off_plan(_frame(frame), x, y) == expected


def test_a_floor_plan_is_also_a_frame() -> None:
    shrunk = _plan()
    assert off_plan(_frame(shrunk), 119.9, 59.9) is None
    assert off_plan(_frame(shrunk), 121.0, 10.0) == "canvas"
    assert off_plan(_frame(_plan(active=False)), 10.0, 10.0) == "floor_off"
