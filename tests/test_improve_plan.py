# Purpose: 개선 카드 공식 도면(층 캔버스 · 그날 상자)이 편집기 좌표 그대로이고 요청 쌍을 보지 않는지
# 본다.

"""`api/improve_plan` — 공식 도면 한 층.

DB 는 합성 데모 fleet(`equipment_samples` — 오늘 기준)을 저장본 하나로 세운 사본이고, 한 층에만
캔버스와 도면 요소(영역 · 베이 · 기둥 — 합성 `DEMO-*` 이름표)를 저장한다.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any, Final

import pandas as pd
import pytest
from test_web_space_editor import _saved_fleet

from capa_simulation.api import app, equipment_scenarios, improve_plan, space_editor
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services import improve_around
from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
from capa_simulation.services.equipment_samples import sample_equipment_master
from capa_simulation.services.fab_layout import FLOOR_KEYS, floor_param
from capa_simulation.services.floor_layout_mark import FloorLayoutMark

CANVAS: Final = (400.0, 300.0)
ZONE: Final = (10.0, 20.0, 60.0, 40.0)
BAY: Final = (12.0, 22.0, 8.0, 30.0)
COLUMN: Final = (100.0, 150.0, 2.0, 2.0)


@pytest.fixture(autouse=True)
def _served_data_dir(tmp_path: Path) -> Iterator[None]:
    before = app._SERVED["data_dir"]
    app.remember_data_dir(tmp_path)
    yield
    app._SERVED["data_dir"] = before


def _mark(mark_id: str, kind: str, box: tuple[float, float, float, float], label: str) -> Any:
    x, y, w, h = box
    return FloorLayoutMark(
        mark_id=mark_id,
        kind=kind,
        x=x,
        y=y,
        w=w,
        h=h,
        rotation=0,
        label=label,
        color="blue" if kind == "zone" else "",
        hatch=False,
        keep_out=False,
    ).editor_payload()


def _floor_with_units(database: Path) -> tuple[str, str]:
    context = space_editor.open_context(str(database), today=None, as_of=None, basis=None)
    located: pd.DataFrame = context.rows["located"]
    pairs = sorted({(str(b), str(f)) for b, f in zip(located["동"], located["층"], strict=True)})
    assert pairs, "합성 fleet 에 도면에 선 호기가 있어야 한다"
    return pairs[0]


@pytest.fixture
def drawn(tmp_path: Path) -> tuple[Path, tuple[str, str]]:
    """합성 fleet + 호기가 선 한 층의 캔버스 · 영역 · 베이 · 기둥(빈 이름표 기둥 하나 포함)."""
    database = _saved_fleet(
        tmp_path / "improve_plan.duckdb", sample_equipment_master(anchor_date=date.today())
    )
    key = _floor_with_units(database)
    repository = DuckDBEquipmentRepository(database)
    repository.save_floor_layout_canvas(*key, *CANVAS)
    repository.replace_floor_layout_marks(
        *key,
        [
            _mark("MK-Z", "zone", ZONE, "DEMO-ZONE"),
            _mark("MK-B", "bay", BAY, "80"),
            _mark("MK-C", "column", COLUMN, "DEMO-COL-7"),
            _mark("MK-N", "column", (300.0, 250.0, 2.0, 2.0), ""),
        ],
    )
    clear_equipment_repository()
    return database, key


def test_the_floor_plan_keeps_the_editor_boxes(drawn: tuple[Path, tuple[str, str]]) -> None:
    database, key = drawn
    plan = improve_plan.floor_plan(floor_param(key), None)
    assert plan is not None
    assert (plan.floor, plan.canvas_w, plan.canvas_h, plan.active) == (
        floor_param(key),
        *CANVAS,
        True,
    )
    assert plan.day == date.today()
    assert plan.zones == (improve_around.PlanBox("DEMO-ZONE", *ZONE),)
    assert plan.bays == (improve_around.PlanBox("B80", *BAY),)
    assert plan.columns == (
        improve_around.PlanBox("DEMO-COL-7", *COLUMN),
        improve_around.PlanBox("", 300.0, 250.0, 2.0, 2.0),
    )
    # 호기 상자는 저장된 좌표 · 크기 그대로(원점 왼쪽 아래) — 이름은 Main 설비, 비면 설비명.
    context = space_editor.open_context(str(database), today=None, as_of=None, basis=None)
    located = context.rows["located"]
    rows = located.loc[located["동"].eq(key[0]) & located["층"].eq(key[1])]
    parents = rows["Main 설비"] if "Main 설비" in rows.columns else pd.Series(pd.NA, rows.index)
    expected = {
        (
            str(parent).strip() if isinstance(parent, str) and parent.strip() else str(unit),
            float(x),
            float(y),
            float(w),
            float(h),
        )
        for unit, parent, x, y, w, h in zip(
            rows[EQUIPMENT_ID_COLUMN],
            parents,
            rows["X좌표"],
            rows["Y좌표"],
            rows["Xsize"],
            rows["Ysize"],
            strict=True,
        )
    }
    assert {(box.name, box.x, box.y, box.w, box.h) for box in plan.units} == expected
    assert plan.units
    # 영역 · 베이 안 왼쪽 아래 점의 그때 이름 — 빈 이름표 기둥은 고르지 않는다.
    names = improve_around.around_of(plan, ZONE[0] + 3.0, ZONE[1] + 3.0)
    assert names.zones == ("DEMO-ZONE",)
    assert names.bays == ("B80",)
    assert names.columns == ("DEMO-COL-7",)


def test_unknown_floors_and_floors_without_a_canvas_have_no_plan(
    drawn: tuple[Path, tuple[str, str]],
) -> None:
    _database, key = drawn
    assert improve_plan.floor_plan("Z9-9F", None) is None
    assert improve_plan.floor_plan("C1 1F", None) is None
    other = next(floor for floor in FLOOR_KEYS if floor != key)
    assert improve_plan.floor_plan(floor_param(other), None) is None
    assert set(improve_plan.floor_frames()) == {floor_param(key)}
    assert improve_plan.floor_words() == tuple(floor_param(floor) for floor in FLOOR_KEYS)


def test_frames_carry_the_floor_switch(drawn: tuple[Path, tuple[str, str]]) -> None:
    database, key = drawn
    DuckDBEquipmentRepository(database).save_floor_states(
        {key: "DEMO 사유"}, expected_version=None, source="test"
    )
    clear_equipment_repository()
    from capa_simulation.persistence.equipment_cache import clear_floor_state_cache

    clear_floor_state_cache()
    frame = improve_plan.floor_frames()[floor_param(key)]
    assert (frame.canvas_w, frame.canvas_h, frame.active) == (*CANVAS, False)
    assert improve_around.off_plan(frame, 1.0, 1.0) == "floor_off"


def test_the_official_plan_ignores_the_requested_pair(
    drawn: tuple[Path, tuple[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """머리 `X-Capa-Eq` 로 가정 쌍을 실은 요청에서도 공식 세션으로 연다 — 결과가 같다."""
    _database, key = drawn
    opened: list[Any] = []
    real_open = equipment_scenarios.open_session

    def spy(database: str, pair: Any, **options: Any) -> Any:
        opened.append(pair)
        return real_open(database, pair, **options)

    monkeypatch.setattr(equipment_scenarios, "open_session", spy)
    plain = improve_plan.floor_plan(floor_param(key), None)
    token = equipment_scenarios._CURRENT_PAIR.set(("DEMO-ASSUMED", None))
    try:
        paired = improve_plan.floor_plan(floor_param(key), None)
        space_editor.open_session(space_editor.equipment_database())
    finally:
        equipment_scenarios._CURRENT_PAIR.reset(token)
    assert paired == plain
    # 공식 문맥 둘은 쌍 없이, 견줌으로 연 요청 문맥은 실은 쌍으로 열었다.
    assert opened == [None, None, ("DEMO-ASSUMED", None)]


def test_many_floors_open_one_context(
    drawn: tuple[Path, tuple[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    _database, key = drawn
    opened: list[Any] = []
    real_context = improve_plan.official_context

    def spy(day: date | None) -> Any:
        opened.append(day)
        return real_context(day)

    monkeypatch.setattr(improve_plan, "official_context", spy)
    assert improve_plan.floor_plans(None, ["Z9-9F"]) == {}
    assert opened == []
    made = improve_plan.floor_plans(None, [floor_param(key), "Z9-9F", floor_param(key)])
    assert list(made) == [floor_param(key)] and opened == [None]
    assert made[floor_param(key)] == improve_plan.floor_plan(floor_param(key), None)
