# Purpose: 개선 지도 섬 갈고리(editor.js · improve_pins.js)와 도면의 공식 배치를 본다.

"""개선 지도는 Space 보기 섬을 그대로 쓰고, 화면(React)이 섬 data 에 `improve` 칸을 얹은 때만
갈고리가 선다 — 핀 겹 · 넣기 누름 · 핀 · 숫자 원 · 키 · 맞춤 · 범례 묶음 · lead 칸. 지금 앱 · Space
현황은 이 칸이 없어 섬이 지금 꼴 그대로다(Space data 는 1바이트도 바뀌지 않는다 —
`test_web_space_editor` 가 손대지 않은 채 그대로 지킨다).

- 섬 data 표본(아래 `SAMPLE`)과 사건 값 표본은 화면 쪽 시험과 같은 글자다 — 두 쪽이 합치기 전에
  서로를 보지 못하므로 같은 글자로 맞물림을 잰다.
- 순수 셈(`improve_pins.js`)은 파일 전체를, 갈고리(`editor.js`)는 선언을 글자 그대로 떼어 node 로
  돌린다(node·bun 이 없으면 건너뛰고 CI 에서는 실패). 그리기 · 누름은 가짜 DOM 이고, 자리 · 움직임은
  브라우저로 본다.
- 개선 지도 도면은 공식 배치다 — 요청이 가정 설비 시나리오 쌍(머리 `X-Capa-Eq`)을 실어도 같은
  섬이다.
"""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http
from js_runner import run_js_json
from space_editor_js import JS, between
from test_space_module_group import _js_decl

from capa_simulation import settings
from capa_simulation.components import space_layout_editor

ASSETS = space_layout_editor._ASSETS
IMPROVE_JS = (ASSETS / "improve_pins.js").read_text(encoding="utf-8")
HTML = (ASSETS / "editor.html").read_text(encoding="utf-8")
CSS = (ASSETS / "editor.css").read_text(encoding="utf-8")

# 섬 data 의 개선 칸 표본 — 화면 쪽 시험과 같은 글자(고치지 않는다).
SAMPLE: dict[str, Any] = json.loads(
    """{"improve": {
  "pins": [{"no": 3, "x": 12.5, "y": 4.0, "state": "doing", "cat": 1, "title": "합성 카드 3"},
           {"no": 4, "x": 12.7, "y": 4.1, "state": "done", "cat": null, "title": "합성 카드 4"},
           {"no": 9, "x": 40.0, "y": 20.0, "state": "done", "cat": 2, "title": "합성 카드 9"}],
  "cats": [{"id": 1, "letter": "1", "name": "분류 1", "color": "#2E7D32", "retired": false},
           {"id": 2, "letter": "2", "name": "분류 2", "color": "#1565C0", "retired": true}],
  "placing": false, "draft": null, "open": 9,
  "focus": {"no": 4, "token": "t-1"},
  "words": {"doing": "진행 중", "done": "완료", "cluster": "카드", "none": "분류 없음", "legend": "개선 카드",
            "outside": "구역 밖", "off": "도면 밖"},
  "mode": "pin",
  "cells": [{"col": 1, "row": 0, "count": 2}, {"col": 4, "row": 2, "count": 1}],
  "cellSize": 10,
  "zones": {"zones": [{"name": "DEMO-Z1", "count": 2, "x": 0, "y": 0, "w": 30, "h": 10},
                      {"name": "DEMO-Z2", "count": 1, "x": 30, "y": 10, "w": 20, "h": 20}], "outside": 0},
  "edges": [{"no": 11, "x": -3.0, "y": 5.0, "title": "합성 카드 11"}],
  "range": {"from": "2026-11-18", "to": "2026-12-18"}}}"""  # noqa: E501
)
# 섬 → 화면 사건 값 표본(섬 data 의 epoch 는 "e-1").
POINT = {"epoch": "e-1", "x": 21.3, "y": 7.0}
PIN = {"epoch": "e-1", "no": 9}
CANCEL = {"epoch": "e-1"}
OFF = {"epoch": "e-1", "no": 11}
WORDS = ("doing", "done", "cluster", "none", "legend", "outside", "off")
DEFAULTS = {"clusterPx": 24, "splitZoom": 1.6, "maxZoom": 8}


def _improve(**changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = copy.deepcopy(SAMPLE["improve"])
    data.update(changes)
    return data


# ------------------------------------------------------------------------------- 순수 셈

_PURE = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
%s
const run = {
  data: (raw) => improveData(raw),
  point: (args) => improveCanvasPoint(...args),
  back: (args) => {
    const at = improveProject(args[0], args[1], args[2])
    return improveCanvasPoint(at.px, at.py, args[1], args[2])
  },
  inside: (args) => improveInside(...args),
  focus: (c) => improveFocusPlan(
    c.focus, c.seenArray ? c.seen : new Set(c.seen), improveCluster(c.pins, c.h, c.scale),
  ),
  split: (c) => improveSplitZoom(c.pins, c.no, c.h, c.unitPx, c.start, c.settings),
  zoomTo: (c) => improveZoomTo(c.scale, c.settings),
  press: (args) => improvePressPlan(...args),
  key: (args) => improveKeyPlan(...args),
  color: (args) => improveColor(...args),
  pinLabel: (args) => improvePinLabel(...args),
  clusterLabel: (args) => improveClusterLabel(...args),
  legend: (raw) => improveLegendRows(improveData(raw)),
  look: () => ({ ...IMPROVE_PIN_LOOK, frozen: Object.isFrozen(IMPROVE_PIN_LOOK) }),
}
const out = {}
for (const [key, list] of Object.entries(input)) out[key] = list.map((value) => run[key](value))
process.stdout.write(JSON.stringify(out))
"""


def _pure(payload: dict[str, list[Any]]) -> dict[str, list[Any]]:
    result: dict[str, list[Any]] = run_js_json(
        _PURE % IMPROVE_JS, what="개선 섬 순수 셈", stdin=json.dumps(payload)
    )
    return result


def test_the_sample_island_data_reads_back_as_it_was_with_the_default_settings() -> None:
    """표본은 꼴이 모두 맞아 그대로 읽히고, 넘기지 않은 묶음 설정은
    기본값(`IMPROVE_PIN_SETTINGS`)이다."""
    read = _pure({"data": [SAMPLE["improve"]]})["data"][0]
    assert read == {
        **SAMPLE["improve"],
        "settings": {**DEFAULTS, "shadeSteps": 5, "edgeInsetPx": 10, "edgeGapPx": 24},
    }


def test_broken_fields_read_as_empty_values() -> None:
    """틀린 칸은 그 칸만 빈 값이다 — 꼴이 틀린 핀 · 분류 줄은 빠지고(번호 · id 가 거듭되면 앞 줄),
    점선 · 연 카드 · 맞춤은 null, 낱말은 빈 글, 쓸 수 없는 묶음 설정은 기본값이다. 분류 색은 #RRGGBB
    또는 색 키(도면 요소 색 키)만 받는다. data 가 아예 꼴이 아니어도 선다."""
    broken = {
        "pins": [
            {"no": 3, "x": 1, "y": 2, "state": "doing", "cat": 1, "title": "합성 카드 3"},
            {"no": 3, "x": 9, "y": 9, "state": "done", "cat": None, "title": "거듭"},
            {"no": 0, "x": 1, "y": 1, "state": "doing"},
            {"no": 5.5, "x": 1, "y": 1, "state": "doing"},
            {"no": 6, "x": "1", "y": 1, "state": "doing"},
            {"no": 7, "x": 1, "y": 1, "state": "open"},
            {"no": 8, "x": 1, "y": 1, "state": "done", "cat": "1", "title": 8},
            "핀",
        ],
        "cats": [
            {"id": 1, "letter": "1", "name": "분류 1", "color": "blue", "retired": "yes"},
            {"id": 1, "letter": "X", "name": "거듭", "color": "#000000"},
            {"id": 2, "letter": 2, "name": None, "color": "url(x)"},
            {"id": -1, "letter": "3"},
        ],
        "placing": "yes",
        "draft": {"x": 1},
        "open": "9",
        "focus": {"no": 4, "token": ""},
        "words": {"doing": 1, "done": "완료"},
        "settings": {"clusterPx": -3, "splitZoom": 1, "maxZoom": 4},
    }
    read = _pure({"data": [broken, None, [], {"pins": "x", "cats": {}, "words": []}]})["data"]
    first = read[0]
    assert first["pins"] == [
        {"no": 3, "x": 1, "y": 2, "state": "doing", "cat": 1, "title": "합성 카드 3"},
        {"no": 8, "x": 1, "y": 1, "state": "done", "cat": None, "title": ""},
    ]
    assert first["cats"] == [
        {"id": 1, "letter": "1", "name": "분류 1", "color": "blue", "retired": False},
        {"id": 2, "letter": "", "name": "", "color": "", "retired": False},
    ]
    assert (first["placing"], first["draft"], first["open"], first["focus"]) == (
        False,
        None,
        None,
        None,
    )
    assert first["words"] == {**dict.fromkeys(WORDS, ""), "done": "완료"}
    assert {name: first["settings"][name] for name in DEFAULTS} == {**DEFAULTS, "maxZoom": 4}
    empty = {
        "pins": [],
        "cats": [],
        "placing": False,
        "draft": None,
        "open": None,
        "focus": None,
        "words": dict.fromkeys(WORDS, ""),
        "mode": "pin",
        "cells": [],
        "cellSize": 0,
        "zones": None,
        "edges": [],
        "range": None,
    }
    for other in read[1:]:
        assert {key: other[key] for key in empty} == empty


def test_the_view_kind_counts_and_edges_read_only_their_right_shapes() -> None:
    """보기 종류는 모르면 핀, 밀도 칸은 0 이상 정수 칸 · 1 이상 수만(같은 칸은 앞 줄), 칸 크기는
    양수가 아니면 0, 구역은 꼴이 아니면 null 이고 줄은 이름 글 · 0 이상 수 · 양수 크기만(구역 밖은
    0 이상 정수가 아니면 0), 가장자리는 번호 · 자리가 맞는 줄만(번호가 거듭되면 앞 줄), 범위는
    날짜 둘이 from ≤ to 일 때만이다."""
    broken = {
        "mode": "heat",
        "cells": [
            {"col": 1, "row": 0, "count": 2},
            {"col": 1, "row": 0, "count": 9},
            {"col": -1, "row": 0, "count": 1},
            {"col": 2, "row": 1.5, "count": 1},
            {"col": 3, "row": 0, "count": 0},
            "칸",
        ],
        "cellSize": -10,
        "zones": {
            "zones": [
                {"name": "DEMO-Z1", "count": 0, "x": 0, "y": 0, "w": 30, "h": 10},
                {"name": 1, "count": 1, "x": 0, "y": 0, "w": 1, "h": 1},
                {"name": "DEMO-Z3", "count": -1, "x": 0, "y": 0, "w": 1, "h": 1},
                {"name": "DEMO-Z4", "count": 1, "x": 0, "y": 0, "w": 0, "h": 1},
            ],
            "outside": "2",
        },
        "edges": [
            {"no": 11, "x": -3, "y": 5, "title": "합성 카드 11"},
            {"no": 11, "x": 0, "y": 0, "title": "거듭"},
            {"no": 12, "x": "1", "y": 0},
            {"no": 13, "x": 120, "y": 0, "title": 13},
        ],
        "range": {"from": "2026-12-18", "to": "2026-11-18"},
    }
    density = {"mode": "density", "zones": [], "range": {"from": "2026-11-18", "to": "2026-12"}}
    read = _pure({"data": [broken, density, {**density, "mode": "zone", "cellSize": 2.5}]})["data"]
    first = read[0]
    assert first["mode"] == "pin"
    assert first["cells"] == [{"col": 1, "row": 0, "count": 2}]
    assert first["cellSize"] == 0
    assert first["zones"] == {
        "zones": [{"name": "DEMO-Z1", "count": 0, "x": 0, "y": 0, "w": 30, "h": 10}],
        "outside": 0,
    }
    assert first["edges"] == [
        {"no": 11, "x": -3, "y": 5, "title": "합성 카드 11"},
        {"no": 13, "x": 120, "y": 0, "title": ""},
    ]
    assert first["range"] is None
    assert [(one["mode"], one["zones"], one["range"]) for one in read[1:]] == [
        ("density", None, None),
        ("zone", None, None),
    ]
    assert read[2]["cellSize"] == 2.5


def test_a_pressed_point_becomes_a_cell_point_with_one_decimal() -> None:
    """누른 그림 자리 → 칸 점(원점 왼쪽 아래, 소수 1자리) — 칸 → 그림의 거꾸로다. 사건 값 표본
    (21.3, 7.0)은 높이 60칸 도면에서 SVG 좌표(21.3, 53.0)를 누른 것이다. −0 은 0 이다."""
    out = _pure(
        {
            "point": [
                [21.3, 53.0, 60, 1],
                [21.34, 52.96, 60, 1],
                [42.6, 106, 60, 2],
                [-0.01, 60.01, 60, 1],
            ],
            "back": [[{"x": 21.3, "y": 7.0}, 60, 3], [{"x": 0, "y": 60}, 60, 2.5]],
        }
    )
    assert out["point"] == [
        {"x": 21.3, "y": 7},
        {"x": 21.3, "y": 7},
        {"x": 21.3, "y": 7},
        {"x": 0, "y": 0},
    ]
    assert out["back"] == [{"x": 21.3, "y": 7}, {"x": 0, "y": 60}]
    assert json.dumps(out["point"][3]) == '{"x": 0, "y": 0}'


def test_a_point_is_inside_the_canvas_with_its_edges() -> None:
    """캔버스 안은 경계 포함이고, 수가 아닌 자리는 밖이다."""
    canvas = {"w": 100, "h": 60}
    out = _pure(
        {
            "inside": [
                [{"x": 0, "y": 0}, canvas],
                [{"x": 100, "y": 60}, canvas],
                [{"x": 100.1, "y": 30}, canvas],
                [{"x": 50, "y": -0.1}, canvas],
                [{"x": None, "y": 1}, canvas],
                [None, canvas],
            ]
        }
    )
    assert out["inside"] == [True, True, False, False, False, False]


def test_a_press_places_while_placing_and_opens_a_pin_or_splits_a_cluster_otherwise() -> None:
    """넣는 동안은 핀 위를 눌러도 자리다(캔버스 밖이면 먹고 아무것도 하지 않음). 넣지 않을 때는 핀은
    카드, 숫자 원은 확대, 그 밖은 지금 보기 누름(null)이다."""
    canvas = {"w": 100, "h": 60}
    at = {"x": 21.3, "y": 7}
    out = _pure(
        {
            "press": [
                [None, True, at, canvas],
                [{"pin": 9}, True, at, canvas],
                [None, True, {"x": 120, "y": 7}, canvas],
                [{"pin": 9}, False, at, canvas],
                [{"cluster": "c3"}, False, at, canvas],
                [None, False, at, canvas],
                [{"edge": 11}, False, at, canvas],
                [{"edge": 11}, True, at, canvas],
            ]
        }
    )
    assert out["press"] == [
        {"act": "point", "x": 21.3, "y": 7},
        {"act": "point", "x": 21.3, "y": 7},
        {"act": "none"},
        {"act": "pin", "no": 9},
        {"act": "cluster", "key": "c3"},
        None,
        {"act": "off", "no": 11},
        {"act": "point", "x": 21.3, "y": 7},
    ]


def test_keys_cancel_placing_and_press_a_focused_pin_or_cluster() -> None:
    """넣는 동안 Esc 는 취소, 핀 · 숫자 원에 초점이 있으면 꾸밈 키 없는 Enter · Space 가 누름과
    같다. 그 밖(넣지 않는 Esc · 꾸밈 키 · 초점 없음 · 다른 키)은 지금 보기 키(null)다."""
    out = _pure(
        {
            "key": [
                ["Escape", False, None, True],
                ["Escape", False, {"pin": 9}, False],
                ["Enter", False, {"pin": 9}, False],
                [" ", False, {"cluster": "c3"}, True],
                ["Enter", True, {"pin": 9}, False],
                ["Enter", False, None, False],
                ["ArrowLeft", False, {"pin": 9}, False],
                ["Enter", False, {"edge": 11}, False],
            ]
        }
    )
    assert out["key"] == [
        {"act": "cancel"},
        None,
        {"act": "pin", "no": 9},
        {"act": "cluster", "key": "c3"},
        None,
        None,
        None,
        {"act": "off", "no": 11},
    ]


def test_the_focus_plan_uses_a_token_once_and_only_when_the_pin_is_drawn() -> None:
    """표본 맞춤(4 번 · t-1) — 1칸 10px 에서 4 는 3 과 한 숫자 원(c3)이라 열쇠가 서고, 1칸 200px
    에서는 혼자라 열쇠가 없다. 이미 쓴 토큰(Set · 배열) · 이번 그림에 없는 핀은 null 이다."""
    pins = SAMPLE["improve"]["pins"]
    focus = SAMPLE["improve"]["focus"]
    base = {"focus": focus, "pins": pins, "h": 60, "seen": []}
    out = _pure(
        {
            "focus": [
                {**base, "scale": 10},
                {**base, "scale": 200},
                {**base, "scale": 10, "seen": ["t-1"]},
                {**base, "scale": 10, "seen": ["t-1"], "seenArray": True},
                {**base, "scale": 10, "focus": {"no": 99, "token": "t-2"}},
                {**base, "scale": 10, "focus": None},
            ]
        }
    )
    assert out["focus"] == [
        {"token": "t-1", "no": 4, "key": "c3"},
        {"token": "t-1", "no": 4, "key": None},
        None,
        None,
        None,
        None,
    ]


def test_the_split_zoom_rises_until_the_pin_stands_alone_and_stops_at_the_maximum() -> None:
    """맞춤 배율은 시작 배율에서 1.6 배씩 올려 그 핀이 혼자 서는 첫 배율이다 — 3 · 4 는 0.22칸
    떨어져 1칸 10px 이면 최대 8 배에도 묶여 8 에서 멈추고, 1칸 30px 이면 3 × 1.6 = 4.8 배에서
    갈라진다. 혼자인 핀 · 없는 핀은 시작 배율 그대로다. 넘긴 묶음 설정을 따른다."""
    pins = SAMPLE["improve"]["pins"]
    base = {"pins": pins, "no": 4, "h": 60, "start": 3}
    out = _pure(
        {
            "split": [
                {**base, "unitPx": 10},
                {**base, "unitPx": 30},
                {**base, "unitPx": 10, "no": 9},
                {**base, "unitPx": 10, "no": 99},
                {**base, "unitPx": 10, "settings": {**DEFAULTS, "maxZoom": 5}},
            ],
            "zoomTo": [{"scale": 2}, {"scale": 2, "settings": {**DEFAULTS, "splitZoom": 2}}],
        }
    )
    assert out["split"] == pytest.approx([8, 4.8, 3, 3, 5])
    assert out["zoomTo"] == pytest.approx([3.2, 4])


def test_the_legend_rows_list_retired_categories_only_while_a_pin_uses_them() -> None:
    """범례 묶음(핀 갈래) — 머리 · 빈 핀 · 찬 핀 · 숫자 원 · 분류(받은 차례, 숨김 분류는 이 층
    핀이 쓸 때만 — 이름 · 색만, 글자는 싣지 않는다) · 분류 없음(분류 없는 핀이 있을 때만) · 도면
    밖(가장자리 표지가 있을 때만)."""
    head = [
        {"kind": "head", "text": "개선 카드"},
        {"kind": "doing", "text": "진행 중"},
        {"kind": "done", "text": "완료"},
        {"kind": "cluster", "text": "카드"},
    ]
    one = {"kind": "cat", "text": "분류 1", "color": "#2E7D32"}
    two = {"kind": "cat", "text": "분류 2", "color": "#1565C0"}
    none = {"kind": "none", "text": "분류 없음"}
    pins = SAMPLE["improve"]["pins"]
    out = _pure(
        {
            "legend": [
                SAMPLE["improve"],
                _improve(pins=[pins[0]]),
                _improve(pins=[{**pins[2], "cat": 7}]),
            ]
        }
    )
    edge = {"kind": "edge", "text": "도면 밖"}
    assert out["legend"] == [
        [*head, one, two, none, edge],
        [*head, one, edge],
        [*head, one, none, edge],
    ]


def test_colours_labels_and_sizes() -> None:
    """분류 색은 #RRGGBB 그대로 · 색 키는 섬 `markColors` 에서 풀고 모르면 빈 글. 핀 읽기
    이름은 「번호 제목 · 상태 · 분류 이름」(분류 없음 · 모르는 분류 · 분류를 넘기지 않으면 분류
    칸을 뺀다), 숫자 원은 「낱말 수」 뒤에 묶인 핀의 분류 이름을 분류 차례로 거듭 없이 잇는다(섞인
    묶음은 여럿 · 분류 없는 핀은 보태지 않음). 화면 크기 표는 얼어 있다."""
    words = SAMPLE["improve"]["words"]
    pins = SAMPLE["improve"]["pins"]
    cats = SAMPLE["improve"]["cats"]
    named = {"blue": "#1f77b4"}
    out = _pure(
        {
            "color": [
                ["#2E7D32", named],
                ["blue", named],
                ["rose", named],
                ["", named],
                [3, named],
            ],
            "pinLabel": [
                [pins[0], words],
                [pins[1], words],
                [{**pins[2], "title": ""}, words],
                [pins[0], words, cats],
                [pins[1], words, cats],
                [{**pins[2], "title": ""}, words, cats],
                [{**pins[0], "cat": 7}, words, cats],
            ],
            "clusterLabel": [
                [{"count": 2}, words],
                [{"count": 2, "nos": [3, 4]}, words, pins, cats],
                [{"count": 3, "nos": [9, 4, 3]}, words, pins, cats],
                [{"count": 2, "nos": [4, 8]}, words, pins, cats],
            ],
            "look": [None],
        }
    )
    assert out["color"] == ["#2E7D32", "#1f77b4", "", "", ""]
    assert out["pinLabel"] == [
        "3 합성 카드 3 · 진행 중",
        "4 합성 카드 4 · 완료",
        "9 · 완료",
        "3 합성 카드 3 · 진행 중 · 분류 1",
        "4 합성 카드 4 · 완료",
        "9 · 완료 · 분류 2",
        "3 합성 카드 3 · 진행 중",
    ]
    assert out["clusterLabel"] == [
        "카드 2",
        "카드 2 · 분류 1",
        "카드 3 · 분류 1 · 분류 2",
        "카드 2",
    ]
    assert out["look"][0]["frozen"] is True


# ------------------------------------------------------------------------------- 갈고리(가짜 DOM)

_HOOKS = (
    "function drawImprove(",
    "function improveShadeMark(",
    "function improveEdgeMark(",
    "function improveMark(",
    "function improveDraftMark(",
    "function improveTargetOf(",
    "function improvePress(",
    "function improveKey(",
    "function improveAct(",
    "function improveZoomInto(",
    "function applyImproveFocus(",
    "function improveLegendNode(",
)

_FAKE_DOM = """
let focused = null
class Node {
  constructor(tag) {
    this.tag = tag
    this.attrs = {}
    this.children = []
    this.dataset = {}
    this.parent = null
    this.textContent = ''
    this.classes = new Set()
    const props = {}
    this.style = { props, setProperty: (name, value) => { props[name] = value } }
    const classes = this.classes
    this.classList = {
      add: (...names) => names.forEach((name) => classes.add(name)),
      toggle: (name, on) => {
        if (on === undefined ? !classes.has(name) : on) classes.add(name)
        else classes.delete(name)
      },
      contains: (name) => classes.has(name),
    }
  }
  set className(value) {
    this.classes.clear()
    for (const name of String(value).split(' ').filter(Boolean)) this.classes.add(name)
  }
  get className() { return [...this.classes].join(' ') }
  setAttribute(name, value) {
    this.attrs[name] = String(value)
    if (name === 'class') this.className = value
  }
  getAttribute(name) { return this.attrs[name] }
  append(...nodes) { for (const node of nodes) { node.parent = this; this.children.push(node) } }
  replaceChildren(...nodes) {
    this.drawn = (this.drawn || 0) + 1
    this.children = []
    this.append(...nodes)
  }
  get firstChild() { return this.children[0] || null }
  contains(node) {
    for (let at = node; at; at = at.parent) if (at === this) return true
    return false
  }
  closest(selector) {
    const names = selector.split(',').map((part) => part.trim().replace(/^\\./, ''))
    for (let at = this; at; at = at.parent) {
      if (names.some((name) => at.classes.has(name))) return at
    }
    return null
  }
  focus() { focused = this }
  getBoundingClientRect() { return { left: 0, top: 0, right: 1, bottom: 1 } }
}
const el = (tag, attrs) => {
  const node = new Node(tag)
  for (const [name, value] of Object.entries(attrs || {})) node.setAttribute(name, value)
  return node
}
const document = { createElement: (tag) => new Node(tag) }
const look = (node) => ({
  tag: node.tag,
  cls: [...node.classes].sort(),
  no: node.dataset.no || null,
  key: node.dataset.key || null,
  aria: node.attrs['aria-label'] || null,
  tip: node.children.filter((child) => child.tag === 'title')
    .map((child) => child.textContent)[0] || null,
  hidden: node.attrs['aria-hidden'] || null,
  tab: node.attrs.tabindex || null,
  role: node.attrs.role || null,
  move: node.attrs.transform || null,
  color: node.style.props['--imp-c'] || null,
  text: node.children.filter((child) => child.tag === 'text')
    .map((child) => child.textContent).join('') || node.textContent || null,
  rings: node.children.filter((child) => child.tag === 'circle')
    .map((child) => [child.attrs.class || null, Number(child.attrs.r)]),
  side: node.dataset.side || null,
  box: node.children.filter((child) => child.tag === 'rect')
    .map((child) => ['x', 'y', 'width', 'height'].map((name) => Number(child.attrs[name])))[0]
    || null,
  count: node.children.filter((child) => child.tag === 'g').map((child) => {
    const [text] = child.children
    return [child.attrs.transform, text.attrs.class, text.textContent]
  })[0] || null,
})
"""

_HOOK_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
%s
%s
process.stdout.write(JSON.stringify(input.cases.map((c) => {
  const sent = []
  const IMPROVE = c.improve !== false
  const FAB = c.fab === true
  const IMP = IMPROVE ? improveData(c.data) : null
  const LIST_ROW_ZOOM = 3
  const markColors = { blue: '#1f77b4' }
  const S = {
    epoch: 'e-1', canvas: { w: 100, h: 60 }, view: { z: c.z || 1, x: 0, top: 0 },
    improveSeen: new Set(), improveKey: '',
  }
  const W = () => S.canvas.w
  const H = () => S.canvas.h
  let upp = c.upp || 0.1
  const unitsPerPx = () => upp
  const viewW = () => 120 / S.view.z
  const viewH = () => 80 / S.view.z
  const applyView = () => sent.push(['view', { ...S.view }])
  const zoomToBox = (box, cap) => sent.push(['box', box, cap])
  const attractTo = (boxes, tone) => sent.push(['attract', boxes.length, tone])
  const setTriggerValue = (name, value) => sent.push([name, value])
  const impLayer = el('g', { class: 'sle-imp' })
  const svg = { getRootNode: () => ({ activeElement: focused }) }
  __DECLS__
  focused = null
  const out = {}
  const marks = () => impLayer.children.map(look)
  const byNo = (no) => impLayer.children.find((node) => node.dataset.no === no)
  const byKey = (key) => impLayer.children.find((node) => node.dataset.key === key)
  for (const step of c.steps) {
    if (step.do === 'draw') {
      drawImprove()
      out[step.as || 'drawn'] = marks()
      out.redraws = impLayer.drawn || 0
    } else if (step.do === 'upp') upp = step.upp
    else if (step.do === 'focusMark') (step.no ? byNo(step.no) : byKey(step.key)).focus()
    else if (step.do === 'focused') out.focused = focused ? look(focused) : null
    else if (step.do === 'press') {
      const target = step.key ? byKey(step.key) : step.no ? byNo(step.no) : null
      const imp = improveTargetOf(target ? target.children[1] || target : null)
      out.pressed = (out.pressed || []).concat([improvePress({ at: step.at || null, imp })])
    } else if (step.do === 'key') {
      const target = step.no ? byNo(step.no) : step.cluster ? byKey(step.cluster) : el('svg')
      let stopped = false
      const event = {
        key: step.key, shiftKey: step.shift === true, ctrlKey: false, metaKey: false, altKey: false,
        target, preventDefault: () => { stopped = true },
      }
      out.keyed = (out.keyed || []).concat([[improveKey(event), stopped]])
    } else if (step.do === 'focus') applyImproveFocus()
    else if (step.do === 'seen') out.seen = [...S.improveSeen]
    else if (step.do === 'legend') out.legend = improveLegendRows(IMP).map((row) => {
      const node = improveLegendNode(row)
      const [swatch, text] = node.children
      if (!swatch) return { cls: [...node.classes].sort(), text: node.textContent }
      return {
        cls: [...node.classes].sort(), text: text.textContent,
        swatch: [...swatch.classes].sort(), mark: swatch.textContent,
        color: swatch.style.props['--imp-c'] || null, hidden: swatch.attrs['aria-hidden'] || null,
      }
    })
  }
  out.sent = sent
  return out
})))
"""


def _moves(transform: str) -> list[float]:
    """`translate(x y) scale(k)` → [x, y, k]."""
    return [float(value) for value in re.findall(r"-?[\d.]+(?:e-?\d+)?", transform)]


def _hooks(*cases: dict[str, Any]) -> list[dict[str, Any]]:
    decls = "".join(_js_decl(head) for head in _HOOKS)
    source = _HOOK_RUNNER % (IMPROVE_JS, _FAKE_DOM)
    result: list[dict[str, Any]] = run_js_json(
        source.replace("__DECLS__", decls),
        what="개선 섬 갈고리",
        stdin=json.dumps({"cases": list(cases)}),
    )
    return result


def test_pins_and_clusters_are_drawn_in_screen_px_with_their_marks() -> None:
    """1칸 10px(배율 1) — 3 · 4 는 숫자 원 c3(「카드 2 · 분류 1」), 9 는 혼자 핀이다. 9 는
    완료(찬 꼴) · 숨김 분류 2 의 색(글자 없음 — 분류는 색만, UI-ACC-03 예외) · 연 카드
    (`is-open`) · 읽기 이름 「9 합성 카드 9 · 완료 · 분류 2」. 핀 · 숫자 원은 Tab 자리(단추)이고
    화면 px 크기라 칸 자리로 옮긴 뒤 1px = upp 칸으로 줄인다(y 뒤집음). 핀 · 숫자 원 · 가장자리
    표지의 마우스 풍선은 읽기 이름 그대로다. 점선 핀은 묶음 밖 · 누름 없음 · 읽기 이름 없음이다."""
    (drawn,) = _hooks(
        {"data": _improve(draft={"x": 21.3, "y": 7.0}), "steps": [{"do": "draw"}]},
    )
    cluster, pin, edge, draft = drawn["drawn"]
    assert cluster["cls"] == ["sle-imp-cluster"] and cluster["key"] == "c3"
    assert (cluster["aria"], cluster["text"], cluster["tab"], cluster["role"]) == (
        "카드 2 · 분류 1",
        "2",
        "0",
        "button",
    )
    assert _moves(cluster["move"]) == pytest.approx([12.6, 55.95, 0.1])
    assert pin["cls"] == ["is-done", "is-open", "sle-imp-pin"] and pin["no"] == "9"
    assert (pin["aria"], pin["text"], pin["color"]) == (
        "9 합성 카드 9 · 완료 · 분류 2",
        None,
        "#1565C0",
    )
    assert pin["move"] == "translate(40 40) scale(0.1)"
    assert pin["rings"] == [["sle-imp-ring", 12], ["sle-imp-dot", 8]]
    assert draft["cls"] == ["sle-imp-draft"] and draft["hidden"] == "true"
    assert (draft["tab"], draft["aria"]) == (None, None)
    assert draft["move"] == "translate(21.3 53) scale(0.1)"
    # 도면 밖 카드 11(x −3) — 왼 변 안쪽 10px(= 1칸) · 핀 높이, 화살은 왼쪽, Tab 자리(단추).
    assert edge["cls"] == ["sle-imp-edge"] and edge["no"] == "11" and edge["side"] == "left"
    assert (edge["aria"], edge["text"], edge["tab"], edge["role"]) == (
        "도면 밖 11 합성 카드 11",
        "←",
        "0",
        "button",
    )
    assert _moves(edge["move"]) == pytest.approx([1, 55, 0.1])
    # 마우스 풍선(SVG `<title>`)은 읽기 이름과 같은 글이다 — 점선 핀은 읽지 않으니 풍선도 없다.
    assert [mark["tip"] for mark in (cluster, pin, edge, draft)] == [
        "카드 2 · 분류 1",
        "9 합성 카드 9 · 완료 · 분류 2",
        "도면 밖 11 합성 카드 11",
        None,
    ]


def test_a_pin_shows_its_category_by_colour_alone_and_a_doing_pin_is_hollow() -> None:
    """확대해 3 · 4 가 갈라지면 — 3 은 진행 중(빈 꼴) · 분류 1 색, 4 는 분류 없음(회색). 화면 핀은
    분류 글자를 그리지 않고(색만 — UI-ACC-03 예외, 글자는 종이 몫) 분류 이름은 읽기 이름에 남는다.
    색 키 분류는 섬 `markColors` 로 푼다."""
    cats = [{**SAMPLE["improve"]["cats"][0], "color": "blue"}, SAMPLE["improve"]["cats"][1]]
    (drawn,) = _hooks({"data": _improve(cats=cats), "upp": 0.002, "steps": [{"do": "draw"}]})
    three, four, _nine, _edge = drawn["drawn"]
    assert three["cls"] == ["is-doing", "sle-imp-pin"]
    assert (three["text"], three["color"]) == (None, "#1f77b4")
    assert three["aria"] == "3 합성 카드 3 · 진행 중 · 분류 1"
    assert four["cls"] == ["is-done", "is-none", "sle-imp-pin"]
    assert (four["text"], four["color"]) == (None, None)
    assert four["aria"] == "4 합성 카드 4 · 완료"


def test_the_same_picture_is_not_redrawn_and_a_held_focus_follows_the_split() -> None:
    """같은 그림이면 다시 그리지 않는다. 숫자 원에 초점을 둔 채 확대해 갈라지면 그 묶음의 첫 번호
    핀(3)이 초점을 받는다. 개선 칸이 없는 섬은 겹을 비운다."""
    held, plain = _hooks(
        {
            "data": SAMPLE["improve"],
            "steps": [
                {"do": "draw"},
                {"do": "draw", "as": "again"},
                {"do": "focusMark", "key": "c3"},
                {"do": "upp", "upp": 0.002},
                {"do": "draw", "as": "split"},
                {"do": "focused"},
            ],
        },
        {"improve": False, "data": None, "steps": [{"do": "draw"}]},
    )
    assert held["redraws"] == 2
    assert [mark["no"] or mark["key"] for mark in held["split"]] == ["3", "4", "9", "11"]
    assert held["focused"]["no"] == "3"
    assert plain["drawn"] == [] and plain["redraws"] == 0


def test_presses_send_the_sample_events_and_a_cluster_zooms_in_on_its_centre() -> None:
    """넣는 동안 누른 자리는 `improvePoint` 표본(21.3, 7.0 — epoch e-1), 넣지 않을 때 핀 9 는
    `improvePin` 표본이다. 숫자 원은 사건 없이 그 묶음 가운데로 1.6 배 확대한다. 아무것도 아닌
    누름은 거짓(지금 보기 누름 — FAB 층 블록 열기)이고, 넣는 동안 캔버스 밖 누름은 먹고 보내지
    않는다."""
    placing, picking = _hooks(
        {
            "data": _improve(placing=True),
            "steps": [
                {"do": "draw"},
                {"do": "press", "at": {"x": 21.3, "top": 53.0}},
                {"do": "press", "no": "9", "at": {"x": 40, "top": 40}},
                {"do": "press", "at": {"x": -4, "top": 53.0}},
            ],
        },
        {
            "data": SAMPLE["improve"],
            "steps": [
                {"do": "draw"},
                {"do": "press", "no": "9"},
                {"do": "press", "key": "c3"},
                {"do": "press"},
            ],
        },
    )
    assert placing["pressed"] == [True, True, True]
    assert placing["sent"] == [
        ["improvePoint", POINT],
        ["improvePoint", {"epoch": "e-1", "x": 40, "y": 20}],
    ]
    assert picking["pressed"] == [True, True, False]
    assert picking["sent"][0] == ["improvePin", PIN]
    view = picking["sent"][1]
    assert view[0] == "view" and view[1]["z"] == pytest.approx(1.6)
    assert view[1]["x"] == pytest.approx(12.6 - 120 / 1.6 / 2)
    assert view[1]["top"] == pytest.approx(60 - 4.05 - 80 / 1.6 / 2)
    assert len(picking["sent"]) == 2


def test_placing_never_comes_on_the_fab() -> None:
    """FAB 섬은 넣기가 오지 않는다 — data 가 넣는 중이어도 누름은 지금 보기 누름(층 블록 열기)이고
    Esc 도 취소하지 않는다."""
    (fab,) = _hooks(
        {
            "fab": True,
            "data": _improve(placing=True, pins=[]),
            "steps": [
                {"do": "draw"},
                {"do": "press", "at": {"x": 21.3, "top": 53.0}},
                {"do": "key", "key": "Escape"},
            ],
        }
    )
    assert fab["pressed"] == [False] and fab["keyed"] == [[False, False]]
    assert fab["sent"] == []


def test_keys_send_the_sample_cancel_and_press_a_focused_pin() -> None:
    """넣는 동안 Esc 는 `improveCancel` 표본, 핀 9 의 Enter 는 `improvePin` 표본, 숫자 원의 Space 는
    확대 — 셋 다 키 기본 동작을 막는다. Shift+Enter 는 지금 보기 키다."""
    placing, picking = _hooks(
        {
            "data": _improve(placing=True),
            "steps": [{"do": "draw"}, {"do": "key", "key": "Escape"}],
        },
        {
            "data": SAMPLE["improve"],
            "steps": [
                {"do": "draw"},
                {"do": "key", "key": "Enter", "no": "9"},
                {"do": "key", "key": " ", "cluster": "c3"},
                {"do": "key", "key": "Enter", "no": "9", "shift": True},
                {"do": "key", "key": "Escape"},
            ],
        },
    )
    assert placing["keyed"] == [[True, True]]
    assert placing["sent"] == [["improveCancel", CANCEL]]
    assert picking["keyed"] == [[True, True], [True, True], [False, False], [False, False]]
    assert picking["sent"][0] == ["improvePin", PIN]
    assert picking["sent"][1][0] == "view" and len(picking["sent"]) == 2


def test_the_focus_token_fits_once_and_waits_while_the_pin_is_missing() -> None:
    """표본 맞춤(4 · t-1) — 1칸 10px 에서는 최대 8 배까지 올려도 3 과 묶여 8 배로 그 핀 자리를
    맞추고 그 핀이 든 숫자 원에 시선을 한 번 끈다. 같은 토큰은 다시 맞추지 않는다. 이번 그림에 없는
    핀은 토큰을 쓰지 않고 둔다(다음 회차에 다시 본다). 혼자 선 핀은 찾아가기 배율(3)이다."""
    fitted, missing, alone = _hooks(
        {
            "data": SAMPLE["improve"],
            "steps": [{"do": "draw"}, {"do": "focus"}, {"do": "focus"}, {"do": "seen"}],
        },
        {
            "data": _improve(focus={"no": 99, "token": "t-2"}),
            "steps": [{"do": "draw"}, {"do": "focus"}, {"do": "seen"}],
        },
        {
            "data": _improve(focus={"no": 9, "token": "t-3"}),
            "steps": [{"do": "draw"}, {"do": "focus"}],
        },
    )
    box = {"minX": 12.7, "minY": 4.1, "maxR": 12.7, "maxT": 4.1}
    assert fitted["sent"] == [["box", box, 8], ["attract", 1, "pick"]]
    assert fitted["seen"] == ["t-1"]
    assert missing["sent"] == [] and missing["seen"] == []
    assert alone["sent"][0] == ["box", {"minX": 40, "minY": 20, "maxR": 40, "maxT": 20}, 3]


def test_the_legend_lines_reach_the_page_as_text_with_pin_swatches() -> None:
    """범례 개선 묶음 — 머리 줄 하나와 줄마다 핀 꼴 견본(`.sle-imp-key`, 읽지 않음) + 글. 분류
    견본은 핀처럼 색 점만(글자 없음)이고 분류 이름은 글이 나른다. 글은 `textContent` 로만 단다."""
    (legend,) = _hooks({"data": SAMPLE["improve"], "steps": [{"do": "legend"}]})
    head, *rows = legend["legend"]
    assert head["cls"] == ["sle-imp-legend-head"] and head["text"] == "개선 카드"
    assert [(row["swatch"][0], row["mark"], row["color"], row["text"]) for row in rows] == [
        ("is-doing", "", None, "진행 중"),
        ("is-done", "", None, "완료"),
        ("is-cluster", "2", None, "카드"),
        ("is-cat", "", "#2E7D32", "분류 1"),
        ("is-cat", "", "#1565C0", "분류 2"),
        ("is-none", "", None, "분류 없음"),
        ("is-edge", "→", None, "도면 밖"),
    ]
    assert all(row["cls"] == ["sle-legend-item"] and row["hidden"] == "true" for row in rows)
    assert all("sle-imp-key" in row["swatch"] for row in rows)
    assert "innerHTML" not in _js_decl("function improveLegendNode(")


def test_screen_pins_and_legend_swatches_draw_no_category_letter() -> None:
    """화면 핀 · 범례 분류 견본은 분류 글자를 읽지도 칠하지도 않는다 — 분류는 색만(UI-ACC-03 예외,
    2026-12-18 사용자 결정). 분류 이름은 읽기 이름 · 범례 글이 나르고, 섬 data 의 글자 칸은 종이
    몫이 쓰므로 그대로 읽는다(표본 그대로 읽힘 시험이 본다). 숫자 원의 수 · 가장자리 표지 화살은
    글자 그대로다."""
    for head in ("function improveMark(", "function improveLegendNode("):
        assert "letter" not in _js_decl(head), head
    legend_rows = IMPROVE_JS.split("\nfunction improveLegendRows(")[1].split("\n}\n")[0]
    assert "kind: 'cat'" in legend_rows and "letter" not in legend_rows
    assert ".sle-imp-pin.is-doing text" not in CSS and ".sle-imp-pin.is-done text" not in CSS
    assert ".sle-imp-cluster text { fill: var(--sle-surface); }" in CSS
    assert ".sle-imp-edge text { fill: var(--sle-text); }" in CSS


def test_the_legend_rows_of_density_and_zones_are_shade_spans_and_the_outside() -> None:
    """밀도 · 구역 갈래의 범례 — 머리 뒤 칠한 진하기 단계마다 「카드 최소~최대」(같으면 수 하나 ·
    단계 오름), 구역은 끝에 「구역 밖 n」(1 이상일 때만). 핀 · 분류 · 도면 밖 줄은 서지 않는다."""
    zones = {"zones": [*SAMPLE["improve"]["zones"]["zones"]], "outside": 3}
    out = _pure(
        {
            "legend": [
                _improve(mode="density"),
                _improve(mode="zone"),
                _improve(mode="zone", zones=zones),
                _improve(mode="density", cells=[]),
                _improve(mode="zone", zones=None),
            ]
        }
    )
    head = {"kind": "head", "text": "개선 카드"}
    assert out["legend"] == [
        [
            head,
            {"kind": "shade", "level": 3, "text": "카드 1"},
            {"kind": "shade", "level": 5, "text": "카드 2"},
        ],
        [
            head,
            {"kind": "shade", "level": 3, "text": "카드 1"},
            {"kind": "shade", "level": 5, "text": "카드 2"},
        ],
        [
            head,
            {"kind": "shade", "level": 3, "text": "카드 1"},
            {"kind": "shade", "level": 5, "text": "카드 2"},
            {"kind": "outside", "text": "구역 밖 3"},
        ],
        [head],
        [head],
    ]


def test_density_and_zones_paint_unpressable_boxes_and_hide_pins_and_edges() -> None:
    """밀도 갈래 — 표본 칸 (1, 0) · (4, 2) 를 칸 10 네모로(y 뒤집음 · 단계 `lv-5` · `lv-3`)
    칠하고, 짧은 변이 화면 22px 이상이면 가운데 수 글자(테두리 글자)를 단다. 구역 갈래는 영역
    상자를 칠한다. 두 갈래 모두 핀 · 숫자 원 · 가장자리 표지가 서지 않고 점선 핀은 선다. 칠은 읽지
    않는 겹이고 누름은 지금 보기 누름(거짓)이다."""
    draft = {"x": 21.3, "y": 7.0}
    density, zone, small = _hooks(
        {
            "data": _improve(mode="density", draft=draft),
            "steps": [{"do": "draw"}, {"do": "press", "at": {"x": 15, "top": 55}}],
        },
        {"data": _improve(mode="zone"), "steps": [{"do": "draw"}]},
        {"data": _improve(mode="density"), "upp": 0.5, "steps": [{"do": "draw"}]},
    )
    first, second, dotted = density["drawn"]
    assert first["cls"] == ["lv-5", "sle-imp-cell"] and first["key"] == "1:0"
    assert (first["hidden"], first["tab"], first["aria"]) == ("true", None, None)
    assert first["box"] == [10, 50, 10, 10]
    assert first["count"] == ["translate(15 55) scale(0.1)", "sle-imp-count", "2"]
    assert second["cls"] == ["lv-3", "sle-imp-cell"] and second["box"] == [40, 30, 10, 10]
    assert dotted["cls"] == ["sle-imp-draft"]
    assert density["pressed"] == [False] and density["sent"] == []
    assert [(mark["cls"], mark["box"]) for mark in zone["drawn"]] == [
        (["lv-5", "sle-imp-zone"], [0, 50, 30, 10]),
        (["lv-3", "sle-imp-zone"], [30, 30, 20, 20]),
    ]
    assert zone["drawn"][1]["count"][2] == "1"
    # 1칸 2px — 칸 10 은 화면 20px 라 수 글자가 없다(범례 단계 폭이 나른다).
    assert [mark["count"] for mark in small["drawn"]] == [None, None]


def test_a_density_cell_over_the_canvas_edge_is_cut_and_an_empty_zone_is_not_painted() -> None:
    """도면 밖으로 걸친 칸은 잘라 칠하고 통째로 밖인 칸은 뺀다. 0 건 영역은 0 단계(칠 없음) · 수
    글자 없음이다. 칸 크기가 0 이면 밀도 겹이 없다."""
    cells = [{"col": 8, "row": 4, "count": 1}, {"col": 10, "row": 0, "count": 1}]
    zones = {
        "zones": [{"name": "DEMO-Z0", "count": 0, "x": 0, "y": 0, "w": 50, "h": 50}],
        "outside": 0,
    }
    cut, empty, none = _hooks(
        {
            "data": _improve(mode="density", cells=cells, cellSize=12),
            "steps": [{"do": "draw"}],
        },
        {"data": _improve(mode="zone", zones=zones), "steps": [{"do": "draw"}]},
        {"data": _improve(mode="density", cellSize=0), "steps": [{"do": "draw"}]},
    )
    # 캔버스 100 × 60, 칸 12 — (8, 4) 는 x 96 ~ 100 만(너비 4), (10, 0) 은 x 120 이라 빠진다.
    assert [mark["box"] for mark in cut["drawn"]] == [[96, 0, 4, 12]]
    assert [mark["cls"] for mark in empty["drawn"]] == [["lv-0", "sle-imp-zone"]]
    assert empty["drawn"][0]["count"] is None
    assert none["drawn"] == []


def test_an_edge_mark_sends_the_sample_off_event_by_press_and_key() -> None:
    """가장자리 표지를 누르거나 초점을 두고 Enter 를 누르면 `improveOff` 표본(11 — epoch e-1)이다.
    넣는 동안 표지 위 누름은 자리다. 다시 그려도 표지에 둔 초점은 같은 번호의 새 표지로 간다."""
    pressed, placing, held = _hooks(
        {
            "data": SAMPLE["improve"],
            "steps": [
                {"do": "draw"},
                {"do": "press", "no": "11"},
                {"do": "key", "key": "Enter", "no": "11"},
            ],
        },
        {
            "data": _improve(placing=True),
            "steps": [{"do": "draw"}, {"do": "press", "no": "11", "at": {"x": 1, "top": 55}}],
        },
        {
            "data": SAMPLE["improve"],
            "steps": [
                {"do": "draw"},
                {"do": "focusMark", "no": "11"},
                {"do": "upp", "upp": 0.05},
                {"do": "draw", "as": "again"},
                {"do": "focused"},
            ],
        },
    )
    assert pressed["pressed"] == [True] and pressed["keyed"] == [[True, True]]
    assert pressed["sent"] == [["improveOff", OFF], ["improveOff", OFF]]
    assert placing["sent"] == [["improvePoint", {"epoch": "e-1", "x": 1, "y": 5}]]
    assert held["focused"]["no"] == "11" and held["focused"]["cls"] == ["sle-imp-edge"]


# ------------------------------------------------------------------------------- 둘레 글자


def test_the_hooks_stand_only_when_the_screen_puts_improve_on_the_island() -> None:
    """`IMPROVE` 는 보기 섬이 data `improve`(객체)를 받은 때만이고 `REACT_FLAGS` 바로 뒤 · 거리 깃발
    앞에 선다. 「↔ 거리」 는 개선 섬에서 걷히고, 첫 줄 lead 칸 · 개편 서식표는 개선 섬에도 선다(저장
    줄 깃발 없이). 걸린 갈래는 모두 `IMPROVE` 뒤에 있다 — 지금 앱 · Space 현황은 이 칸이 없어 섬이
    지금 꼴 그대로다."""
    flags = between("  const REACT_FLAGS = ", "  const HOST_LOCK = ")
    decl = "  const IMPROVE = VIEW && data.improve !== null && typeof data.improve === 'object'\n"
    assert decl in flags
    assert flags.index(decl) < flags.index("  const DISTANCE = ")
    assert "  const IMP = IMPROVE ? improveData(data.improve) : null\n" in flags
    assert "const DISTANCE = REACT_FLAGS.distance === true && !FAB && !IMPROVE\n" in flags
    assert "  host.classList.toggle('is-imp', IMPROVE)\n" in JS
    assert "  host.classList.toggle('is-imp-placing', IMPROVE && !FAB && IMP.placing)\n" in JS
    assert "if ((SAVE_ROW || IMPROVE) && VIEW && !q('slot[name=\"lead\"]')) {" in JS
    assert "const leadSlot = (SAVE_ROW || IMPROVE) && VIEW ? q('slot[name=\"lead\"]') : null" in JS
    assert "  if (IMPROVE) adoptReformCss()\n" in JS
    assert "  const impLayer = svg.querySelector('.sle-imp')\n" in JS
    assert "improveSeen: new Set()," in JS
    # 저장 줄 깃발만 화면 명령(`HOST_COMMAND`)을 받는다 — 개선 섬은 명령이 없다.
    assert "  if (SAVE_ROW) {\n" in between("  S.onHostCommand = null\n", "  // ---")
    for name in ("improvePoint", "improvePin", "improveCancel", "improveOff"):
        assert JS.count(f"setTriggerValue('{name}'") == 1, name


def test_the_view_press_key_and_double_click_go_to_the_island_first() -> None:
    """보기 누름 — 누를 때 대상(핀 · 숫자 원)과 자리를 잡고(포인터 캡처 뒤 대상이 캔버스로 바뀐다),
    끌지 않고 떼면 개선 누름이 FAB 층 블록 열기보다 먼저다. 개선 섬에서 그 밖 누름은 호기 고르기 ·
    정보 한 줄(`select` · `notePick`)을 건너뛴다. 넣는 중 · 핀 · 숫자 원 위와 개선 누름 바로 뒤(두
    번 누름의 둘째 — `DOUBLE_PRESS_MS` 안)의 더블클릭은 확대하지 않고, 그 둘째 누름은 다시 넣거나
    카드를 열지 않는다. 키는 보기 갈래 맨 앞에서 개선 키를 먼저 본다."""
    down = between("  svg.onpointerdown = (event) => {", "    const start = {")
    assert "imp: IMPROVE ? improveTargetOf(event.target) : null, at: p," in down
    up = between("    if (drag.mode === 'view') {", "    if (drag.mode === 'marquee') {")
    again = "      const impAgain = IMPROVE && Date.now() - S.improveActAt <= DOUBLE_PRESS_MS\n"
    assert again in up
    assert (
        "      S.lastViewOnImp = Boolean(IMPROVE && (IMP.placing || drag.imp || impAgain))\n" in up
    )
    assert up.index(again) < up.index("      if (drag.moved) return\n")
    press = "      if (IMPROVE && !drag.travelled && !impAgain && improvePress(drag)) return\n"
    assert up.index("      if (drag.moved) return\n") < up.index(press)
    assert up.index(press) < up.index("      if (S.lastViewOnBlock) {")
    skip = "      if (IMPROVE) return\n"
    assert up.index("      if (drag.travelled) return\n") < up.index(skip)
    assert up.index(skip) < up.index("      select(drag.id)\n")
    assert "    S.improveActAt = Date.now()\n    return true\n" in _js_decl("function improveAct(")
    dbl = between("  svg.ondblclick = (event) => {", "  host.onkeyup = ")
    assert "    if (IMPROVE && (IMP.placing || S.lastViewOnImp)) return\n" in dbl
    keys = between("  host.onkeydown = (event) => {", "    if (event.key === 'Escape' && S.drag)")
    view = keys[keys.index("    if (VIEW) {\n") :]
    assert view.index("      if (IMPROVE && improveKey(event)) return\n") < view.index(
        "const addNode = "
    )


def test_pins_redraw_each_round_and_zoom_and_the_focus_waits_for_the_stage() -> None:
    """핀은 회차 그리기 끝(견주기 다음)과 배율 · 자리가 바뀌는 길(`drawSelectionBox`)에서 다시 본다.
    맞춤은 무대 크기를 잰 뒤 「설비 찾기」 맞춤 다음이다. 개선 섬의 호기는 누름을 받지 않아 Tab
    자리에서 빠진다(핀에 바로 닿게)."""
    end = JS.index("  S.lastPinned = ASOF_PINNED\n")
    rounds = JS[JS.rindex("  drawCompare()\n", 0, end) : end]
    assert "  drawImprove()\n" in rounds
    box = between("  function drawSelectionBox() {", "    overlay.replaceChildren()")
    assert box.index("    drawCompare()\n") < box.index("    drawImprove()\n")
    tail = JS[JS.rindex("  S.onResize()\n") :]
    assert tail.startswith("  S.onResize()\n  applyFocus()\n  applyImproveFocus()\n")
    unit = between("function buildGroup(item) {", "function paintUnit(")
    drop = "    if (IMPROVE && !FAB) {\n      group.removeAttribute('tabindex')\n"
    assert unit.index("    group.setAttribute('role', 'button')\n") < unit.index(drop)


def test_the_find_box_the_print_and_the_legend_know_the_improve_layer() -> None:
    """개선 섬은 「설비 찾기」 칸 · 목록과 「레이아웃 인쇄」 단추를 숨긴다(`is-imp` 서식 —
    칸이 inline-flex 라 hidden 으로는 안 숨고, 서버가 `print` 칸을 걷어도 단추는 「인쇄 재료
    없음」 으로 잠긴 채 서므로 단추를 싼 풍선 자리째 걷는다 — 계획 5-2 「섬에서 걷는 칸」). 인쇄
    그림은 개선 겹을 떠 낸 사본에서도 걷고, 종이 인쇄에서도 숨긴다. 범례는 Space 줄 뒤에 개선
    묶음을 붙이고, 같은 값이면 다시 그리지 않는 견줌에 개선 줄도 든다."""
    assert ".sle.is-imp .sle-find, .sle.is-imp .sle-find-list { display: none !important; }" in CSS
    assert ".sle.is-imp .sle-tiphost:has(> .sle-print-toggle) { display: none !important; }" in CSS
    assert re.search(
        r'<span class="sle-tiphost[^"]*"[^>]*><button type="button" class="sle-print-toggle"', HTML
    )
    drawing = between("  function printDrawing(", "    for (const selector of drop)")
    assert "'.sle-adjusts', '.sle-imp', 'text', 'title']" in drawing
    assert re.search(r"@media print \{ \.sle-imp \{ display: none; \} \}", CSS)
    legend = between("  function drawLegend() {", "  // ---")
    assert "const impRows = IMPROVE && !FAB ? improveLegendRows(IMP) : []" in legend
    assert "legendSection.hidden = !legend && !impRows.length" in legend
    assert "JSON.stringify([legend, LIVE_MARK, LIVE_NOTES]) + JSON.stringify(impRows)" in legend
    assert legend.index("if (legend && legend.asOf) {") < legend.index(
        "nodes.push(...impRows.map(improveLegendNode))"
    )


def test_the_layer_sits_between_the_compare_and_the_overlay_with_its_own_colour() -> None:
    """개선 겹은 견주기 위 · 덧그림 아래다. 핀 색은 팔레트 밖 값이라 `--sle-` 가 아닌 `--imp-c` 로
    받는다(편집기 CSS 의 `--sle-*` 는 모두 팔레트 칸이다 — 팔레트를 늘리면 Space data 가 바뀐다)."""
    layers = HTML[HTML.index('<g class="sle-compare"') : HTML.index('<g class="sle-guides">')]
    assert re.fullmatch(
        r'<g class="sle-compare" aria-hidden="true"></g>\s*<g class="sle-imp"></g>\s*'
        r'<g class="sle-overlay"></g>\s*',
        layers,
    )
    assert "var(--imp-c" in CSS and "--sle-imp" not in CSS
    assert "node.style.setProperty('--imp-c', color)" in JS


def test_the_pure_file_joins_between_the_print_fit_and_the_editor() -> None:
    """등록 글은 떠나기 조각 · 날짜 칸 · 인쇄 맞추는 셈 · 개선 핀 셈 · 편집기 차례다(새 화면 섬 짐
    `editor_assets` 도 같은 값)."""
    js = space_layout_editor._EDITOR_JS
    order = [
        js.index("function printFocusView("),
        js.index("const IMPROVE_PIN_SETTINGS = "),
        js.index("export default function (component) {"),
    ]
    assert order == sorted(order)


# ------------------------------------------------------------------------------- 공식 배치


@pytest.fixture
def assumed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Any, str]]:
    """「운영 일정」(공식) + EQ-01 을 X=50 으로 옮긴 가정 「셋업 실무」 — 개선 창구가 저장소를
    부르지 않게 자리는 off, 끄개는 기본(on) · 제한 없는 사람."""
    from test_space_layout_overlay_page import _overlay

    from capa_simulation.api import app as app_module
    from capa_simulation.api.space_draft import STORE
    from capa_simulation.auth import grades, request_context
    from capa_simulation.io import bucket_place, improve_store
    from capa_simulation.io.bucket_place import PlaceInfo
    from capa_simulation.persistence.equipment_cache import clear_equipment_repository

    database = tmp_path / "equipment.duckdb"
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", database)
    monkeypatch.setattr(
        settings, "DUCKDB_PATH", database.with_name(f"{database.stem}_simulation.duckdb")
    )
    _repository, scenario = _overlay(tmp_path)
    monkeypatch.setitem(app_module._SERVED, "data_dir", str(tmp_path))
    monkeypatch.delenv(improve_store.SWITCH_ENV, raising=False)
    monkeypatch.setattr(grades, "_SOURCE", None)
    monkeypatch.setattr(request_context, "_SCREEN_SOURCE", None)
    monkeypatch.setattr(bucket_place, "place", lambda: PlaceInfo("off", None, False))
    STORE.clear()
    improve_store.reset()
    clear_equipment_repository()
    yield _pair_app(), scenario
    STORE.clear()
    improve_store.reset()
    clear_equipment_repository()


def _pair_app() -> Any:
    """요청 머리 `X-Capa-Eq` 를 읽는 문 + Space · 개선 보기 창구."""
    from starlette.applications import Starlette
    from starlette.routing import Mount

    from capa_simulation.api import improve_views, space_editor
    from capa_simulation.api.app import ApiHeaders
    from capa_simulation.api.equipment_scenarios import EquipmentPairGate

    routes = [*space_editor.routes(), *improve_views.ROUTES]
    return ApiHeaders(EquipmentPairGate(Starlette(routes=[Mount("/api/v1", routes=routes)])))


def _editor(app: Any, path: str, pair: str | None) -> dict[str, Any]:
    headers = {} if pair is None else {"x-capa-eq": pair}
    answer = http(app, "GET", f"/api/v1{path}", headers=headers)
    assert answer.status == 200, answer.text
    data: dict[str, Any] = json.loads(answer.body)["data"]["editor"]["data"]
    return data


def _x(data: dict[str, Any], unit: str) -> float:
    return float(next(item["x"] for item in data["items"] if str(item["id"]) == unit))


def test_the_improve_map_drawing_ignores_an_assumed_pair_on_the_request(
    assumed: tuple[Any, str],
) -> None:
    """같은 층을 가정 쌍(머리 `X-Capa-Eq`)을 싣고 열면 Space 층 보기는 그 가정 배치(EQ-01 X 50)를
    그리지만, 개선 지도 층 섬은 쌍이 없을 때와 한 글자도 다르지 않다 — 개선 지도는 늘 공식 배치다.
    """
    app, scenario = assumed
    pair = f"{scenario}:"
    floor = "C1-1F"
    plain = _editor(app, f"/space/floors/{floor}/view", None)
    paired = _editor(app, f"/space/floors/{floor}/view", pair)
    assert _x(plain, "EQ-01") != 50 and _x(paired, "EQ-01") == 50
    official = _editor(app, f"/views/improve_map/floors/{floor}", None)
    with_pair = _editor(app, f"/views/improve_map/floors/{floor}", pair)
    assert json.dumps(with_pair, sort_keys=True) == json.dumps(official, sort_keys=True)
    assert _x(with_pair, "EQ-01") == _x(plain, "EQ-01")
    # 맞춤 시선 끌기(UI-NAV-02)의 시간 · 곡선이 개선 섬에도 실린다.
    assert official["attention"]
