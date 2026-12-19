# Purpose: 개선 지도 순수 셈(`improve_pins.js` — 뭉치기 · 진하기 · 밀도 · 구역 · 가장자리)을 본다.

"""`space_layout_editor_assets/improve_pins.js` 는 DOM 이 없어 node 로 통째로 돈다(`js_runner` —
node·bun 이 없으면 건너뛰고 CI 에서는 실패). 핀 재료는 합성 번호 · 자리이고, 표본 수치를 계약으로
박지 않고 꼴(같은 입력 → 같은 묶음 · 경계 · 단계 · 변)을 본다. 좌표는 편집기 칸(원점 왼쪽 아래)이고
그림 px 는 원점 왼쪽 위다.
"""

from __future__ import annotations

import json
import re
from itertools import permutations
from typing import Any

import pytest
from js_runner import check_js_module, run_js_json

from capa_simulation.components import grid_shared, space_layout_editor
from capa_simulation.components.date_panel import DATE_PANEL_MOUNT_JS

ASSETS = space_layout_editor._ASSETS
IMPROVE_JS = (ASSETS / "improve_pins.js").read_text(encoding="utf-8")

_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
%s
const run = {
  settings: () => ({ ...IMPROVE_PIN_SETTINGS, frozen: Object.isFrozen(IMPROVE_PIN_SETTINGS) }),
  project: (args) => improveProject(...args),
  cluster: (args) => improveCluster(...args),
  zoomTo: (scale) => improveZoomTo(scale),
  shade: (args) => improveShade(...args),
  edges: (args) => improveEdgeSpots(...args),
  density: (args) => improveDensityBoxes(...args),
  zones: (args) => improveZoneBoxes(...args),
  spans: (args) => improveShadeSpans(...args),
  arrows: () => ({ ...IMPROVE_EDGE_ARROWS, frozen: Object.isFrozen(IMPROVE_EDGE_ARROWS) }),
  untouched: (pins) => {
    const before = JSON.stringify(pins)
    improveCluster(pins, 50, 2)
    improveEdgeSpots(pins, { w: 10, h: 10 }, 2)
    return JSON.stringify(pins) === before
  },
}
const out = {}
for (const [key, list] of Object.entries(input)) out[key] = list.map((value) => run[key](value))
process.stdout.write(JSON.stringify(out))
"""

# 계약의 맨 위 이름(뭉치기 · 확대 · 진하기 · 가장자리).
_CONTRACT_NAMES = {
    "IMPROVE_PIN_SETTINGS",
    "improveProject",
    "improveCluster",
    "improveZoomTo",
    "improveShade",
    "improveEdgeSpots",
}


def _run(payload: dict[str, list[Any]]) -> dict[str, list[Any]]:
    result: dict[str, list[Any]] = run_js_json(
        _RUNNER % IMPROVE_JS, what="개선 지도 핀 셈", stdin=json.dumps(payload)
    )
    return result


def _pin(
    no: int, x: float, y: float, state: str = "doing", cat: int | None = None
) -> dict[str, Any]:
    return {"no": no, "x": x, "y": y, "state": state, "cat": cat}


def _clusters(pins: list[dict[str, Any]], frame_h: float, scale: float) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = _run({"cluster": [[pins, frame_h, scale]]})["cluster"][0]
    return out


# ------------------------------------------------------------------------------- 기본값 표


def test_the_settings_are_one_frozen_table() -> None:
    """기본값은 표 한 곳에 있고 얼어 있다. 확대 상한은 편집기 최대 배율(`MAX_ZOOM`)과 같다."""
    settings = _run({"settings": [None]})["settings"][0]
    assert settings == {
        "clusterPx": 24,
        "splitZoom": 1.6,
        "maxZoom": 8,
        "shadeSteps": 5,
        "edgeInsetPx": 10,
        "edgeGapPx": 24,
        "frozen": True,
    }
    editor = (ASSETS / "editor.js").read_text(encoding="utf-8")
    assert f"const MAX_ZOOM = {settings['maxZoom']}\n" in editor


def test_a_cell_point_maps_to_picture_px_with_y_flipped() -> None:
    """칸(원점 왼쪽 아래) → 그림 px(원점 왼쪽 위) — 도면 아래 변이 그림 맨 아래다."""
    out = _run(
        {
            "project": [
                [{"x": 3, "y": 10}, 40, 2],
                [{"x": 0, "y": 0}, 40, 2],
                [{"x": 0, "y": 40}, 40, 2],
            ]
        }
    )
    assert out["project"] == [{"px": 6, "py": 60}, {"px": 0, "py": 80}, {"px": 0, "py": 0}]


# ------------------------------------------------------------------------------- 뭉치기


_SPREAD = [
    _pin(10, 20.0, 30.0),
    _pin(2, 25.0, 30.0, "done", 1),
    _pin(9, 22.0, 34.0, cat=1),
    _pin(31, 80.0, 10.0),
    _pin(100, 84.0, 12.0, "done"),
    _pin(7, 150.0, 70.0, cat=3),
]


def test_the_same_pins_make_the_same_clusters_in_any_input_order() -> None:
    """같은 핀이면 입력 차례를 어떻게 섞어도 같은 묶음 · 같은 차례다."""
    orders = [list(order) for order in permutations(_SPREAD[:5])]
    orders += [[*order, _SPREAD[5]] for order in orders[:: len(orders) // 6]]
    out = _run({"cluster": [[order, 60, 2] for order in orders]})["cluster"]
    for answer in out[:120]:
        assert answer == out[0]
    for answer in out[120:]:
        assert answer == out[120]
    assert [group["key"] for group in out[0]] == ["c2", "c31"]
    assert [group["key"] for group in out[120]] == ["c2", "c7", "c31"]


def test_the_key_is_the_smallest_number_and_the_numbers_ascend_as_numbers() -> None:
    """묶음 열쇠는 가장 작은 번호 · 번호는 수로 오름(글자 차례라면 10 이 2 · 9 앞에 선다) · count 는
    숫자 원에 적을 수다. 묶음 차례도 열쇠 번호 오름이다."""
    groups = _clusters(_SPREAD, 60, 2)
    assert [group["key"] for group in groups] == ["c2", "c7", "c31"]
    first = groups[0]
    assert first["nos"] == [2, 9, 10]
    assert first["count"] == 3
    assert groups[1]["nos"] == [7] and groups[1]["count"] == 1
    assert groups[2]["nos"] == [31, 100] and groups[2]["count"] == 2


def test_the_distance_is_measured_from_the_first_pin_of_a_cluster() -> None:
    """거리는 묶음의 첫 핀(가장 작은 번호)에서 잰다 — 1 에서 20px 인 2 는 들고, 1 에서 40px 인
    3 은 2 에서 20px 이어도 새 묶음을 연다(번지지 않음). 두 묶음 첫 핀에 모두 닿는 핀은 앞선
    묶음에 든다."""
    chain = [_pin(1, 0, 0), _pin(2, 10, 0), _pin(3, 20, 0), _pin(4, 22, 0)]
    groups = _clusters(chain, 50, 2)
    assert [group["nos"] for group in groups] == [[1, 2], [3, 4]]

    both = [_pin(1, 0, 0), _pin(2, 15, 0), _pin(3, 7.5, 0)]
    groups = _clusters(both, 50, 2)
    assert [group["nos"] for group in groups] == [[1, 3], [2]]


def test_a_pin_on_the_cluster_reach_is_inside() -> None:
    """그림 거리가 꼭 clusterPx(24px)면 한 묶음이고, 그보다 조금이라도 멀면 따로다. 대각은 곧은
    거리로 잰다 — 가로 · 세로가 저마다 24px 안이어도(18 · 18 → 25.5px) 따로다."""
    out = _run(
        {
            "cluster": [
                [[_pin(1, 0, 0), _pin(2, 12, 0)], 50, 2],
                [[_pin(1, 0, 0), _pin(2, 12.25, 0)], 50, 2],
                [[_pin(1, 0, 0), _pin(2, 0, 12)], 50, 2],
                [[_pin(1, 0, 0), _pin(2, 8, 8)], 50, 2],
                [[_pin(1, 0, 0), _pin(2, 9, 9)], 50, 2],
                [[_pin(1, 0, 0), _pin(2, 12, 0)], 50, 2, 23.5],
            ]
        }
    )["cluster"]
    assert [len(groups) for groups in out] == [1, 2, 1, 1, 2, 2]


def test_zooming_in_splits_a_cluster() -> None:
    """같은 핀이 낮은 배율에서는 한 묶음이고, 묶음을 눌러 간 배율(`improveZoomTo`)에서는 갈라진다 —
    1칸 px 는 전체 보기 1칸 px × 편집기 배율이다."""
    base = 2.0
    pins = [_pin(4, 30, 30), _pin(5, 40, 30)]
    zoom = _run({"zoomTo": [1]})["zoomTo"][0]
    out = _run({"cluster": [[pins, 60, base * 1], [pins, 60, base * zoom]]})["cluster"]
    assert [group["nos"] for group in out[0]] == [[4, 5]]
    assert [group["nos"] for group in out[1]] == [[4], [5]]


def test_a_cluster_sits_at_the_mean_of_its_pins() -> None:
    """묶음 자리는 핀 자리의 평균(칸)이고, px · py 는 그 평균 자리의 그림 px 다(y 뒤집음)."""
    groups = _clusters([_pin(1, 0, 0), _pin(2, 10, 0), _pin(3, 5, 3)], 50, 2)
    assert len(groups) == 1
    group = groups[0]
    assert group["x"] == pytest.approx(5.0)
    assert group["y"] == pytest.approx(1.0)
    assert group["px"] == pytest.approx(10.0)
    assert group["py"] == pytest.approx(98.0)


def test_state_and_category_are_shared_or_mixed() -> None:
    """상태 · 분류는 묶음 핀이 모두 같으면 그 값, 다르면 'mixed' 다. 분류 없음(null)끼리는 같고,
    분류 없음과 분류가 섞이면 'mixed' 다."""
    near = [(0, 0), (1, 0), (2, 0)]

    def group(states: list[str], cats: list[int | None]) -> list[Any]:
        pins = [
            _pin(no + 1, x, y, state, cat)
            for no, ((x, y), state, cat) in enumerate(zip(near, states, cats, strict=True))
        ]
        return [pins, 50, 2]

    out = _run(
        {
            "cluster": [
                group(["doing"] * 3, [2, 2, 2]),
                group(["done"] * 3, [None, None, None]),
                group(["doing", "done", "doing"], [2, None, 2]),
                group(["done", "done", "doing"], [1, 2, 1]),
            ]
        }
    )["cluster"]
    looks = [(groups[0]["state"], groups[0]["cat"]) for groups in out]
    assert looks == [("doing", 2), ("done", None), ("mixed", "mixed"), ("mixed", "mixed")]


def test_the_given_pins_are_left_as_they_were() -> None:
    """뭉치기 · 가장자리 셈은 받은 목록을 고쳐 쓰지 않는다(편집기가 같은 목록을 다시 쓴다)."""
    pins = [_pin(9, 40, 5), _pin(2, 1, 1), _pin(10, 41, 5)]
    assert _run({"untouched": [pins]})["untouched"] == [True]


# ------------------------------------------------------------------------------- 확대


def test_the_zoom_to_split_a_cluster_stops_at_the_editor_maximum() -> None:
    """묶음을 누르면 지금 배율의 1.6 배로 가고, 편집기 최대 배율 8 을 넘지 않는다(이미 최대면
    그대로)."""
    out = _run({"zoomTo": [1, 2, 4, 5, 6, 8]})["zoomTo"]
    assert out == pytest.approx([1.6, 3.2, 6.4, 8, 8, 8])


# ------------------------------------------------------------------------------- 진하기


def test_the_shade_level_is_zero_for_none_one_for_a_few_and_the_top_for_the_most() -> None:
    """0 은 0 단계 · 1건이라도 있으면 1 단계 이상 · 가장 큰 수가 끝 단계(5)다. 받은 차례
    그대로다."""
    counts = [
        {"key": "a", "count": 0},
        {"key": "b", "count": 1},
        {"key": "c", "count": 50},
        {"key": "d", "count": 100},
    ]
    out = _run({"shade": [[counts]]})["shade"][0]
    assert out == [
        {"key": "a", "count": 0, "level": 0},
        {"key": "b", "count": 1, "level": 1},
        {"key": "c", "count": 50, "level": 3},
        {"key": "d", "count": 100, "level": 5},
    ]


def test_the_shade_levels_rise_in_proportion_without_float_slip() -> None:
    """그 사이는 수에 비례해 올림한다 — 딱 나눠떨어지는 수(3/5 · 6/10)가 소수 오차로 한 단계
    올라가지 않는다. 단계 수를 넘기면 그 수가 끝 단계다."""
    tens = [{"key": f"k{n}", "count": n} for n in range(1, 11)]
    fives = [{"key": f"k{n}", "count": n} for n in range(1, 6)]
    out = _run({"shade": [[tens], [fives], [fives, 3]]})["shade"]
    assert [item["level"] for item in out[0]] == [1, 1, 2, 2, 3, 3, 4, 4, 5, 5]
    assert [item["level"] for item in out[1]] == [1, 2, 3, 4, 5]
    assert [item["level"] for item in out[2]] == [1, 2, 2, 3, 3]


def test_the_shade_survives_empty_flat_and_broken_counts() -> None:
    """빈 목록 · 모두 0 · 모두 같은 수 · 수가 아닌 값 · 음수에서도 단계가 선다 — 망가진 칸
    하나가 다른 칸 단계를 흔들지 않는다."""
    out = _run(
        {
            "shade": [
                [[]],
                [[{"key": "a", "count": 0}, {"key": "b", "count": 0}]],
                [[{"key": "a", "count": 3}, {"key": "b", "count": 3}]],
                [
                    [
                        {"key": "a", "count": None},
                        {"key": "b", "count": 4},
                        {"key": "c", "count": -2},
                    ]
                ],
            ]
        }
    )["shade"]
    assert out[0] == []
    assert [item["level"] for item in out[1]] == [0, 0]
    assert [item["level"] for item in out[2]] == [5, 5]
    assert [item["level"] for item in out[3]] == [0, 5, 0]


# ------------------------------------------------------------------------------- 가장자리


_FRAME = {"w": 40, "h": 20}


def _edges(pins: list[dict[str, Any]], scale: float = 3) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = _run({"edges": [[pins, _FRAME, scale]]})["edges"][0]
    return out


def test_an_off_plan_pin_stands_inside_the_side_it_left_by() -> None:
    """도면(40 × 20칸, 1칸 3px → 120 × 60px) 네 변 — 넘은 변의 안쪽 10px 에 서고, 변을 따라서는 핀
    자리 그대로다. 위 변은 칸 y 가 도면 높이보다 큰 쪽이다(y 뒤집음)."""
    spots = _edges(
        [
            {"no": 1, "x": -5, "y": 10},
            {"no": 2, "x": 45, "y": 5},
            {"no": 3, "x": 20, "y": 25},
            {"no": 4, "x": 8, "y": -3},
        ]
    )
    assert spots == [
        {"no": 1, "px": 10, "py": 30, "side": "left"},
        {"no": 2, "px": 110, "py": 45, "side": "right"},
        {"no": 3, "px": 60, "py": 10, "side": "top"},
        {"no": 4, "px": 24, "py": 50, "side": "bottom"},
    ]


def test_a_corner_pin_takes_the_side_it_overshoots_most_and_stays_inside_the_frame() -> None:
    """모서리 밖 핀은 더 멀리 넘은 변(같으면 왼 · 오른 · 위 · 아래 차례)이고, 변을 따라서도 테 안쪽
    10px 안으로 죈다. 돌려주는 차례는 번호 오름이고 받은 핀마다 하나다. 셋이 모두 왼 위 모서리
    (10, 10)을 바라면 먼저 놓인 11 이 그 자리에 서고, 12 · 30 은 제 변을 따라 표지 지름(24px)만큼
    비킨다 — 포개지지 않아 모두 누를 수 있다."""
    spots = _edges(
        [
            {"no": 30, "x": -2, "y": 22},
            {"no": 12, "x": -1, "y": 26},
            {"no": 11, "x": -5, "y": 21},
            {"no": 40, "x": 41, "y": -9},
        ]
    )
    assert spots == [
        {"no": 11, "px": 10, "py": 10, "side": "left"},
        {"no": 12, "px": 34, "py": 10, "side": "top"},
        {"no": 30, "px": 10, "py": 34, "side": "left"},
        {"no": 40, "px": 110, "py": 50, "side": "bottom"},
    ]


def test_edge_spots_on_one_side_keep_a_ring_apart_while_the_side_has_room() -> None:
    """한 변 밖에 몰린 카드(도면 100 × 20칸, 1칸 3px → 위 변 300px)는 번호 차례로 놓이며 서로 표지
    지름(24px) 이상 떨어지고 테 안쪽 10px 안에 선다. 받은 차례와 상관없이 같은 자리다."""
    pins = [
        {"no": 4, "x": 51.5, "y": 25},
        {"no": 1, "x": 50, "y": 25},
        {"no": 3, "x": 51, "y": 25},
        {"no": 2, "x": 50.5, "y": 25},
    ]
    frame = {"w": 100, "h": 20}
    out = _run({"edges": [[pins, frame, 3], [list(reversed(pins)), frame, 3]]})["edges"]
    spots = out[0]
    assert out[1] == spots
    assert [spot["no"] for spot in spots] == [1, 2, 3, 4]
    assert {spot["side"] for spot in spots} == {"top"} and {spot["py"] for spot in spots} == {10}
    assert spots[0]["px"] == 150
    assert all(10 <= spot["px"] <= 290 for spot in spots)
    for at, one in enumerate(spots):
        for other in spots[at + 1 :]:
            assert abs(one["px"] - other["px"]) >= 24, (one, other)


def test_edge_spots_stay_on_the_wanted_spot_when_the_side_has_no_room() -> None:
    """변이 짧아 비킬 빈 자리가 테 안쪽에 없으면(왼 변 60px — 30 에서 ±24 는 모두 테 밖) 뒤 표지는
    바란 자리에 그대로 선다(테 밖으로 나가지 않는다)."""
    spots = _edges([{"no": 1, "x": -3, "y": 10}, {"no": 2, "x": -4, "y": 10}])
    assert spots == [
        {"no": 1, "px": 10, "py": 30, "side": "left"},
        {"no": 2, "px": 10, "py": 30, "side": "left"},
    ]


def test_an_edge_spot_in_a_frame_narrower_than_the_insets_sits_in_the_middle() -> None:
    """도면이 안쪽 들임 두 번보다 좁으면 그 축은 가운데다(테 밖으로 나가지 않는다)."""
    spots = _run({"edges": [[[{"no": 1, "x": -4, "y": 3}], {"w": 6, "h": 5}, 3]]})["edges"][0]
    assert spots == [{"no": 1, "px": 9, "py": 7.5, "side": "left"}]


def test_an_edge_arrow_points_to_the_side_the_pin_left_by() -> None:
    """가장자리 표지 화살은 변마다 하나이고 표는 얼어 있다."""
    arrows = _run({"arrows": [None]})["arrows"][0]
    assert arrows == {"left": "←", "right": "→", "top": "↑", "bottom": "↓", "frozen": True}


# --------------------------------------------------------------------------- 밀도 칸 · 구역 상자


def test_density_cells_become_boxes_with_shade_levels_and_are_cut_at_the_canvas() -> None:
    """칸 (col, row) 은 [col·size, (col+1)·size) × [row·size, (row+1)·size)(원점 왼쪽 아래) 네모다.
    진하기는 받은 수로 고르고(가장 큰 수가 꼭대기), 도면에 걸친 몫은 잘라 내며 통째로 밖인 칸은
    뺀다(받은 차례). 캔버스를 주지 않으면 자르지 않고, 칸 크기가 양수가 아니면 빈 목록이다."""
    cells = [
        {"col": 0, "row": 0, "count": 4},
        {"col": 3, "row": 1, "count": 1},
        {"col": 4, "row": 0, "count": 2},
        {"col": 0, "row": 9, "count": 1},
    ]
    out = _run(
        {
            "density": [
                [cells, 10, {"w": 45, "h": 30}],
                [cells[:1], 10, None],
                [cells, 0, {"w": 45, "h": 30}],
                [[], 10, {"w": 45, "h": 30}],
            ]
        }
    )["density"]
    assert out[0] == [
        {"key": "0:0", "x": 0, "y": 0, "w": 10, "h": 10, "count": 4, "level": 5},
        {"key": "3:1", "x": 30, "y": 10, "w": 10, "h": 10, "count": 1, "level": 2},
        {"key": "4:0", "x": 40, "y": 0, "w": 5, "h": 10, "count": 2, "level": 3},
    ]
    assert out[1] == [{"key": "0:0", "x": 0, "y": 0, "w": 10, "h": 10, "count": 4, "level": 5}]
    assert out[2] == [] and out[3] == []


def test_zone_boxes_keep_the_plan_order_with_zero_and_repeated_names() -> None:
    """구역 상자는 받은 차례 그대로이고 열쇠는 차례(`z<n>`)라 이름이 겹쳐도 갈린다. 0 건은 0
    단계다."""
    zones = [
        {"name": "DEMO-Z1", "count": 3, "x": 0, "y": 0, "w": 30, "h": 10},
        {"name": "DEMO-Z1", "count": 0, "x": 30, "y": 0, "w": 5, "h": 5},
        {"name": "", "count": 1, "x": 0, "y": 10, "w": 5, "h": 5},
    ]
    out = _run({"zones": [[zones]]})["zones"][0]
    assert [(box["key"], box["name"], box["count"], box["level"]) for box in out] == [
        ("z0", "DEMO-Z1", 3, 5),
        ("z1", "DEMO-Z1", 0, 0),
        ("z2", "", 1, 2),
    ]
    assert [(box["x"], box["y"], box["w"], box["h"]) for box in out] == [
        (0, 0, 30, 10),
        (30, 0, 5, 5),
        (0, 10, 5, 5),
    ]


def test_the_shade_spans_give_each_painted_level_its_count_range() -> None:
    """칠한 단계(1 이상)마다 수 폭 — 단계 오름, 0 단계는 빠진다."""
    shaded = [
        {"count": 9, "level": 5},
        {"count": 1, "level": 1},
        {"count": 8, "level": 5},
        {"count": 0, "level": 0},
        {"count": 2, "level": 1},
    ]
    out = _run({"spans": [[shaded], [[]]]})["spans"]
    assert out == [
        [{"level": 1, "min": 1, "max": 2}, {"level": 5, "min": 8, "max": 9}],
        [],
    ]


# ------------------------------------------------------------------------------- 이어 붙는 꼴


def _top_level_names(source: str) -> list[str]:
    pattern = r"^(?:const|let|var|class|function\*?|async function\*?)\s+([A-Za-z_$][\w$]*)"
    return re.findall(pattern, source, re.M)


def test_every_top_level_name_starts_with_improve() -> None:
    """편집기 앞에 이어 붙는 파일이라 맨 위 이름은 모두 `improve` · `IMPROVE_` 로 시작하고,
    `import` · `export` 를 쓰지 않는다. 그물이 빈손이 아님 — 계약 이름 여섯이 모두 잡힌다."""
    names = _top_level_names(IMPROVE_JS)
    assert _CONTRACT_NAMES <= set(names), names
    assert len(names) == len(set(names)), names
    assert all(name.startswith(("improve", "IMPROVE_")) for name in names), names
    assert not re.search(r"^\s*(?:import|export)\b", IMPROVE_JS, re.M)
    assert _top_level_names("const printX = 1\nfunction other() {}\n  const inner = 2\n") == [
        "printX",
        "other",
    ]


def test_it_reads_as_one_module_joined_before_the_editor() -> None:
    """떠나기 조각 · 날짜 칸 · 인쇄 맞추는 셈 · 이 파일 · 편집기를 차례로 이으면 한 ES 모듈로
    읽힌다 — 맨 위 이름이 앞 조각과 부딪히지 않는다."""
    joined = (
        grid_shared.leave_js()
        + "\n"
        + DATE_PANEL_MOUNT_JS
        + (ASSETS / "print_fit.js").read_text(encoding="utf-8")
        + "\n"
        + IMPROVE_JS
        + "\n"
        + (ASSETS / "editor.js").read_text(encoding="utf-8")
    )
    completed = check_js_module(joined, what="개선 핀 셈 + 편집기 이음")
    assert completed.returncode == 0, completed.stderr
