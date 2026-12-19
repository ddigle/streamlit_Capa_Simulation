# Purpose: 개선 보고 창구(R20)의 층 고르기 칸(floor_list)과 답 열쇠가 types.ts 와 같은지 본다.

"""`GET /views/improve_report` — 개선 보고 화면 사이드바 「층」 고르기 판의 재료.

메모리 저장소 · 도면 대역은 `test_improve_views` 의 자리를 그대로 빌린다(값은 합성). 층 목록은
개선 지도(R15 · R16)와 같은 `_floor_list()` 이고, 카드가 없는 층 · 빈 저장소에서도 선다.
"""

from __future__ import annotations

from typing import Any

from improve_shapes import Shapes
from test_improve_views import FLOOR, Lab, _fresh, _other, lab, shapes, stocked

from capa_simulation.api import improve_gate, improve_plan

__all__ = ["_fresh", "lab", "shapes", "stocked"]

REPORT = "/views/improve_report"


def _floor_refs() -> list[dict[str, str]]:
    return [
        {"floor": word, "label": improve_gate.floor_label(word)}
        for word in improve_plan.floor_words()
    ]


def test_the_report_answer_lists_every_map_floor_like_the_map_views(stocked: Lab) -> None:
    data = stocked.data(REPORT)
    assert data["floor_list"] == _floor_refs()
    assert {FLOOR, _other()} <= {item["floor"] for item in data["floor_list"]}
    # 개선 지도 두 보기와 같은 목록 · 같은 차례(층 고르기 판이 화면마다 다르지 않게).
    assert stocked.data("/views/improve_map/fab")["floor_list"] == data["floor_list"]
    assert stocked.data(f"/views/improve_map/floors/{FLOOR}")["floor_list"] == data["floor_list"]


def test_the_floor_list_does_not_follow_the_picked_floors(stocked: Lab) -> None:
    picked = stocked.data(f"{REPORT}?floor={FLOOR}")
    assert picked["filter"]["floors"] == [FLOOR]
    assert picked["floor_list"] == _floor_refs()


def test_an_empty_store_still_lists_the_floors(lab: Lab) -> None:
    empty: dict[str, Any] = lab.data(REPORT)
    assert empty["tally"]["total"] == 0 and empty["sketches"] == []
    assert empty["floor_list"] == _floor_refs()


def test_the_report_keys_are_the_types_file_keys(stocked: Lab, shapes: Shapes) -> None:
    data = stocked.data(REPORT)
    fields = shapes.fields("ImproveReportView")
    assert fields is not None and fields["floor_list"] == "ImproveFloorRef[]"
    assert set(data) == set(fields)
    shapes.check(data, "ImproveReportView", "report")
    assert set(data["floor_list"][0]) == set(shapes.fields("ImproveFloorRef") or ())
