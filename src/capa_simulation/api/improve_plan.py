# Purpose: 개선 카드가 읽는 공식 도면(층 캔버스 · 켬/끔 · 그날 영역 · 베이 · Main 설비 · 기둥)을
# 짓는다.

"""개선 카드의 공식 도면.

카드의 그때 이름(`services/improve_around.around_of`)과 도면 밖 판정(`off_plan`)은 **공식** 도면을
본다 — 요청이 실은 설비 시나리오 쌍(머리 `X-Capa-Eq`, 가정 배치)을 보지 않는다
(`space_editor.open_context(official=True)`). 상자는 편집기 좌표 그대로다(칸 단위 · 원점 왼쪽
아래 · (x, y) → (x + w, y + h)).

- `floor_frames` 는 세션 없이 저장된 층 캔버스와 층 켬/끔만 읽는다(가볍다). 캔버스를 저장한 적이
  없는 층은 들지 않는다.
- `floor_plan` · `floor_plans` 는 공식 문맥을 한 번 열어 그날 선 Main 설비(모듈 묶음은 Main 설비
  이름 하나 — 대수 축과 같은 한 대)와 영역 · 베이 · 기둥 요소를 상자로 옮긴다. 이름은 화면에
  보이는 이름표 글(베이는 「B」 + 번호)이고, 이름표가 빈 요소는 이름 없이 둔다(셈이 뺀다).
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import TYPE_CHECKING, Final

from capa_simulation.services.fab_layout import FLOOR_KEYS, floor_from_param, floor_param
from capa_simulation.services.floor_layout_profile import FloorKey
from capa_simulation.services.improve_around import FloorFrame, FloorPlan, PlanBox

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.space_editor import SpaceContext
    from capa_simulation.services.floor_layout_mark import FloorLayoutMark

# 도면 요소 종류 → 공식 도면 칸.
ZONE_KIND: Final = "zone"
BAY_KIND: Final = "bay"
COLUMN_KIND: Final = "column"
# 베이 번호 앞 글자 — 편집기가 그릴 때 붙인다(저장값에는 없다).
BAY_PREFIX: Final = "B"


def floor_words() -> tuple[str, ...]:
    """FAB 층 낱말(「C1-2F」) — `FLOOR_KEYS` 차례."""
    return tuple(floor_param(key) for key in FLOOR_KEYS)


def floor_frames() -> dict[str, FloorFrame]:
    """층 낱말 → 저장된 공식 캔버스 · 층 켬/끔(세션 · 설비 표를 열지 않는다)."""
    from capa_simulation.api.space_editor import equipment_database
    from capa_simulation.persistence.equipment_cache import (
        load_floor_layout_canvases,
        load_floor_states,
    )

    database = equipment_database()
    canvases = load_floor_layout_canvases(database)
    states = load_floor_states(database)
    return {
        floor_param(key): FloorFrame(
            floor=floor_param(key),
            canvas_w=float(canvases[key][0]),
            canvas_h=float(canvases[key][1]),
            active=states.is_active(key),
        )
        for key in FLOOR_KEYS
        if key in canvases
    }


def official_context(day: date | None) -> SpaceContext:
    """공식 설비 세션의 Space 문맥 — 기준일은 `day`(없으면 오늘, 문맥이 범위 안으로 죈다)."""
    from capa_simulation.api.space_editor import equipment_database, open_context

    return open_context(equipment_database(), today=None, as_of=day, basis=None, official=True)


def floor_plan(floor: str, day: date | None) -> FloorPlan | None:
    """그날 공식 도면 한 층. 모르는 층 · 캔버스를 저장하지 않은 층은 None."""
    key = floor_from_param(floor)
    if key is None or floor_param(key) not in floor_frames():
        return None
    return _plan_of(official_context(day), key)


def floor_plans(day: date | None, floors: Iterable[str]) -> dict[str, FloorPlan]:
    """여러 층을 한 문맥으로 — 층 낱말 → 도면(모르는 층 · 캔버스 없는 층은 뺀다). 고를 층이 없으면
    문맥을 열지 않는다."""
    frames = floor_frames()
    keys: dict[str, FloorKey] = {}
    for word in floors:
        key = floor_from_param(word)
        if key is not None and floor_param(key) in frames:
            keys.setdefault(floor_param(key), key)
    if not keys:
        return {}
    context = official_context(day)
    made = {word: _plan_of(context, key) for word, key in keys.items()}
    return {word: plan for word, plan in made.items() if plan is not None}


def _plan_of(context: SpaceContext, key: FloorKey) -> FloorPlan | None:
    """문맥 하나에서 그 층의 공식 도면 — 캔버스가 없으면 None."""
    from capa_simulation.components.space_floor_layout import effective_floor_layout

    canvas = context.floor_canvases.get(key)
    if canvas is None:
        return None
    marks, _labels = effective_floor_layout(context.database, key, context.session)
    return FloorPlan(
        floor=floor_param(key),
        day=context.as_of,
        canvas_w=float(canvas[0]),
        canvas_h=float(canvas[1]),
        active=context.floor_states.is_active(key),
        zones=_mark_boxes(marks, ZONE_KIND),
        bays=_mark_boxes(marks, BAY_KIND),
        units=_unit_boxes(context.rows["located"], key),
        columns=_mark_boxes(marks, COLUMN_KIND),
    )


def _caption(mark: FloorLayoutMark) -> str:
    """요소가 도면에 보이는 이름표 글 — 베이는 번호 앞에 「B」(편집기 `bayCaption`), 빈 이름표는
    빈 글(종류 이름으로 채우지 않는다)."""
    label = mark.label.strip()
    if mark.kind == BAY_KIND and label:
        return f"{BAY_PREFIX}{label}"
    return label


def _mark_boxes(marks: Iterable[FloorLayoutMark], kind: str) -> tuple[PlanBox, ...]:
    """그 종류 요소의 상자(도면 차례)."""
    return tuple(
        PlanBox(name=_caption(mark), x=mark.x, y=mark.y, w=mark.w, h=mark.h)
        for mark in marks
        if mark.kind == kind
    )


def _unit_boxes(located: pd.DataFrame, key: FloorKey) -> tuple[PlanBox, ...]:
    """그날 도면에 선 호기의 상자 — 이름은 Main 설비(비면 설비명). 모듈 묶음의 행은 같은 이름이라
    셈이 가장 가까운 상자 하나로 잰다."""
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
    from capa_simulation.services.equipment_units import parent_equipment

    on_floor = located.loc[
        located["동"].eq(key[0]).fillna(False).astype(bool)
        & located["층"].eq(key[1]).fillna(False).astype(bool)
    ]
    if on_floor.empty:
        return ()
    parents = parent_equipment(on_floor)
    boxes: list[PlanBox] = []
    rows = zip(
        on_floor[EQUIPMENT_ID_COLUMN].tolist(),
        parents.tolist(),
        on_floor["X좌표"].tolist(),
        on_floor["Y좌표"].tolist(),
        on_floor["Xsize"].tolist(),
        on_floor["Ysize"].tolist(),
        strict=True,
    )
    for unit, parent, x, y, width, height in rows:
        name = parent if isinstance(parent, str) and parent else str(unit).strip()
        boxes.append(PlanBox(name=name, x=float(x), y=float(y), w=float(width), h=float(height)))
    return tuple(boxes)
