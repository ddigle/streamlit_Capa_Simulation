# Purpose: 개선 지도 섬의 레이아웃 인쇄 핀 겹(`print_fit.js` 핀 셈 · 편집기 개선 갈래)을 본다.

"""S7 인쇄 핀 겹(C2 「핀 · 묶음 수까지 같은 길로」) — 순수 셈은 `print_fit.js` 맨 아래
구획이고 DOM 이 없어 그 파일 하나만 node 로 돈다(`js_runner` — node · bun 이 없으면 건너뛰고
CI 에서는 실패). 글자 폭은 `test_space_print_fit_js` 와 같은 어림이고 도면 재료는 그 시험의 합성
층(`DEMO-…`)과 합성 카드(번호 · 자리만)다. 표본 수치를 계약으로 박지 않고 꼴(묶음이 배율을 따름 ·
머리가 이름을 비킴 · 개선 재료가 없으면 지금과 같음)을 본다. 편집기 쪽(재료 · 그리기 · 범례
견본)은 글을 읽어 갈래 자리만 본다 — 실제 그림은 시험 앱 인쇄 미리 보기(단계 보고)가 본다."""

from __future__ import annotations

import json
import math
import re
from typing import Any

import pytest
from js_runner import run_js_json
from test_space_print_fit_js import _area, _badge_boxes, _c2_floor, _name_boxes

from capa_simulation.components import space_layout_editor

ASSETS = space_layout_editor._ASSETS
PRINT_JS = (ASSETS / "print_fit.js").read_text(encoding="utf-8")
JS = (ASSETS / "editor.js").read_text(encoding="utf-8")
PT_MM = 25.4 / 72

_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
%s
const wide = (ch) => (ch.charCodeAt(0) >= 0x1100 ? 1 : 0.6)
const em = (text, weight) => [...String(text)].reduce((sum, ch) => sum + wide(ch), 0)
  * (weight >= 700 ? 1.05 : 1)
const out = {}
const run = {
  settings: () => ({ ...PRINT_PIN_SETTINGS, frozen: Object.isFrozen(PRINT_PIN_SETTINGS) }),
  looks: () => ({ pin: PRINT_PIN_LOOKS, screen: PRINT_SCREEN_ONLY_LOOKS }),
  plan: (body) => printPlan({ ...body, em }),
  groups: ([pins, mpu]) => printPinGroups(pins, mpu),
  spots: ([groups, blockers, sheet]) => printPinSpots(groups, blockers, sheet),
  legend: ([raw, words]) => printPinLegend(raw, words),
  title: ([words, values, entries]) => printTitleCells(words, values, entries),
  input: (raw) => printPinInput(raw),
}
for (const [key, list] of Object.entries(input)) out[key] = list.map((value) => run[key](value))
process.stdout.write(JSON.stringify(out))
"""

WORDS = {"doing": "진행 중", "done": "완료", "cluster": "카드", "none": "분류 없음"}
CATS = [
    {"id": 1, "letter": "안", "color": "#1F77B4", "name": "안전"},
    {"id": 2, "letter": "5", "color": "#FF7F0E", "name": "5S"},
    {"id": 3, "letter": "설", "color": "#2CA02C", "name": "설비개선"},
    {"id": 4, "letter": "공", "color": "#D62728", "name": "공정개선"},
]


def _run(payload: dict[str, list[Any]]) -> dict[str, list[Any]]:
    result: dict[str, list[Any]] = run_js_json(
        _RUNNER % PRINT_JS, what="레이아웃 인쇄 핀 겹", stdin=json.dumps(payload)
    )
    return result


def _settings() -> dict[str, Any]:
    settings: dict[str, Any] = _run({"settings": [None]})["settings"][0]
    return settings


def _pin(no: int, x: float, y: float, state: str = "doing", cat: int | None = 1) -> dict[str, Any]:
    return {"no": no, "x": x, "y": y, "state": state, "cat": cat}


def _floor_pins() -> list[dict[str, Any]]:
    """C2 합성 층 위 카드 — 설비명 위(설비 가운데) 넷, 기둥 위 둘, 영역 꼬리표 자리 하나, 「!」 표지
    위 하나와 한 칸 안에 몰린 셋(묶음)."""
    floor = _c2_floor()
    units = {unit["id"]: unit for unit in floor["units"]}

    def centre(name: str) -> tuple[float, float]:
        unit = units[name]
        return unit["x"] + unit["w"] / 2, unit["top"] + unit["h"] / 2

    spots = [
        centre("DEMO-TCB-001"),
        centre("DEMO-TCB-020"),
        centre("DEMO-MRF-006"),
        centre("DEMO-TCB-070"),
        (11.25 + 0.75, 25.25 + 0.75),
        (51.25 + 0.75, 25.25 + 0.75),
        (5.0, 8.6),
        (units["DEMO-TCB-051"]["x"] + 6 - 0.5, units["DEMO-TCB-051"]["top"]),
        (90.0, 45.0),
        (90.3, 45.2),
        (90.1, 45.5),
    ]
    states = ["doing", "done"]
    return [
        _pin(k + 1, x, y, states[k % 2], [1, 2, 3, 4, None][k % 5])
        for k, (x, y) in enumerate(spots)
    ]


def _c2_plan(pins: list[dict[str, Any]] | None, **settings: Any) -> dict[str, Any]:
    body = {**_c2_floor(), "settings": {"paper": "A4", "pages": 1, "margin": 5, **settings}}
    if pins is not None:
        body["improve"] = {"pins": pins, "cats": CATS}
    plan: dict[str, Any] = _run({"plan": [body]})["plan"][0]
    return plan


def _head(pin: dict[str, Any], settings: dict[str, Any]) -> dict[str, float]:
    """머리를 감싼 네모(종이 mm)."""
    r = (settings["headMm"] if pin["count"] == 1 else settings["countMm"]) / 2
    return {"x": pin["hx"] - r, "y": pin["hy"] - r, "w": 2 * r, "h": 2 * r}


def _mm(box: dict[str, float], mpu: float) -> dict[str, float]:
    return {key: box[key] * mpu for key in ("x", "y", "w", "h")}


def _word_boxes(plan: dict[str, Any]) -> dict[str, list[dict[str, float]]]:
    """짜기가 놓은 글 상자(칸) — 설비명 · 영역 꼬리표 · 기둥 이름 · 표지."""
    columns = [
        {"x": c["x"] - c["w"] / 2, "y": c["y"] - c["h"] / 2, "w": c["w"], "h": c["h"]}
        for c in plan["columns"]
    ]
    zones = [{"x": z["x"], "y": z["y"], "w": z["w"], "h": z["h"]} for z in plan["zones"]]
    return {
        "names": _name_boxes(plan),
        "zones": zones,
        "columns": columns,
        "badges": _badge_boxes(plan),
    }


# ------------------------------------------------------------------------------- 표 · 재료


def test_the_pin_settings_are_one_frozen_table_and_heads_apart_do_not_touch() -> None:
    """핀 겹 값은 `PRINT_PIN_SETTINGS` 한 곳이다(계약 3-5 의 넷 + 그리기 값). 묶는 거리는 숫자 원
    지름보다 넓어 따로 선 머리끼리 덮지 않는다."""
    settings = _settings()
    assert settings["frozen"] is True
    for name in ("headMm", "clusterMm", "leaderMinMm", "fontPt"):
        assert settings[name] > 0, name
    assert settings["headMm"] < settings["countMm"] < settings["clusterMm"]
    assert settings["rings"] >= 1


def test_the_material_is_read_as_a_trusted_shape() -> None:
    """개선 재료가 객체가 아니면 개선 섬이 아니다(None). 핀은 번호 · 수 자리가 맞는 줄만(번호가
    거듭되면 앞 줄), 상태는 완료가 아니면 진행 중, 분류는 1 이상 정수만이다."""
    raw = {
        "pins": [
            _pin(1, 1, 1, "done", 2),
            _pin(1, 9, 9),
            {"no": 0, "x": 1, "y": 1, "state": "doing"},
            {"no": 2, "x": "1", "y": 1},
            {"no": 3, "x": 2, "y": 2, "state": "odd", "cat": 1.5},
            None,
        ],
        "cats": [{"id": 1, "letter": "안"}, {"id": 1, "letter": "x"}, {"id": "2"}],
    }
    read, nothing, listed = _run({"input": [raw, None, []]})["input"]
    assert nothing is None and listed is None
    assert read["pins"] == [
        {"no": 1, "x": 1, "y": 1, "state": "done", "cat": 2},
        {"no": 3, "x": 2, "y": 2, "state": "doing", "cat": None},
    ]
    assert read["cats"] == [{"id": 1, "letter": "안", "color": "", "name": ""}]


# ------------------------------------------------------------------------------- 묶음


def test_the_counts_of_the_groups_add_up_to_the_pins_and_cover_each_pin_once() -> None:
    pins = _floor_pins()
    plan = _c2_plan(pins)
    assert sum(group["count"] for group in plan["pins"]) == len(pins)
    nos = [no for group in plan["pins"] for no in group["nos"]]
    assert sorted(nos) == [pin["no"] for pin in pins]
    for group in plan["pins"]:
        assert group["nos"] == sorted(group["nos"])
        if group["count"] == 1:
            (no,) = group["nos"]
            assert (group["state"], group["cat"]) == (pins[no - 1]["state"], pins[no - 1]["cat"])
        else:
            assert group["state"] is None and group["cat"] is None


def test_the_print_scale_decides_the_groups() -> None:
    """묶는 거리는 종이 mm 라 1칸 mm 가 커지면(장수를 늘리면) 묶음이 갈라진다 — 한 장에서 숫자 원
    하나인 몰린 셋이 아홉 장에서는 따로 선다."""
    pins = [_pin(1, 90.0, 45.0), _pin(2, 91.5, 45.0), _pin(3, 93.0, 45.0)]
    one, nine = (_c2_plan(pins, pages=pages) for pages in (1, 9))
    assert one["mpu"] < nine["mpu"]
    assert [group["count"] for group in one["pins"]] == [3]
    assert [group["count"] for group in nine["pins"]] == [1, 1, 1]
    near, far = _run({"groups": [[pins, 1.0], [pins, 10.0]]})["groups"]
    assert len(near) < len(far)


def test_the_groups_do_not_depend_on_the_input_order() -> None:
    pins = _floor_pins()
    forward, backward = _run({"groups": [[pins, 1.2], [pins[::-1], 1.2]]})["groups"]
    assert forward == backward


def test_the_group_place_is_the_pin_place_stretched_to_paper_millimetres() -> None:
    """종이 mm 는 위가 0 인 칸 × 1칸 mm 다 — 위쪽 핀은 작은 y, 아래쪽 핀은 큰 y(편집기가 칸 원점이
    아래인 화면 자리를 `H() - y` 로 뒤집어 넘긴다)."""
    top, bottom = _pin(1, 10.0, 2.0), _pin(2, 10.0, 110.0)
    (groups,) = _run({"groups": [[[top, bottom], 2.5]]})["groups"]
    assert [(g["x"], g["y"]) for g in groups] == [(25.0, 5.0), (25.0, 275.0)]
    assert "pins: IMP.pins.map((pin) => ({ no: pin.no, x: pin.x, y: H() - pin.y," in JS


# ------------------------------------------------------------------------------- 머리 자리


@pytest.mark.parametrize(("paper", "pages"), [("A4", 1), ("A3", 1), ("A4", 4)])
def test_heads_keep_off_names_zone_tags_column_labels_badges_and_each_other(
    paper: str, pages: int
) -> None:
    """머리는 설비명 · 영역 꼬리표 · 기둥 이름 · 표지를 덮지 않는다(UI-ACC-04) — 설비명 위 · 기둥
    위 · 꼬리표 자리 · 표지 위에 꽂은 카드도 비켜 선다. 머리끼리도 겹치지 않는다."""
    settings = _settings()
    plan = _c2_plan(_floor_pins(), paper=paper, pages=pages)
    mpu = plan["mpu"]
    boxes = {kind: [_mm(box, mpu) for box in found] for kind, found in _word_boxes(plan).items()}
    heads = [_head(pin, settings) for pin in plan["pins"]]
    for pin, head in zip(plan["pins"], heads, strict=True):
        for kind, found in boxes.items():
            assert sum(_area(head, box) for box in found) <= 1e-6, (kind, pin["nos"])
    for k, head in enumerate(heads):
        for other in heads[k + 1 :]:
            assert _area(head, other) <= 1e-6
    assert any(pin["moved"] for pin in plan["pins"])


def test_a_moved_head_keeps_its_anchor_and_a_leader_longer_than_the_least() -> None:
    """비킨 머리는 닻(묶음 자리)을 그대로 갖고, 닻에서 머리 테까지 끌줄이 `leaderMinMm` 이상 보인다.
    비키지 않은 머리는 닻 위에 선다."""
    settings = _settings()
    plan = _c2_plan(_floor_pins())
    for pin in plan["pins"]:
        r = (settings["headMm"] if pin["count"] == 1 else settings["countMm"]) / 2
        gap = math.hypot(pin["hx"] - pin["ax"], pin["hy"] - pin["ay"])
        assert (pin["ax"], pin["ay"]) == (pin["x"], pin["y"])
        if pin["moved"]:
            assert gap - r >= settings["leaderMinMm"] - 1e-6, pin["nos"]
        else:
            assert gap <= r + 1e-9, pin["nos"]


def test_a_head_on_a_name_steps_aside_and_a_free_head_stays() -> None:
    """설비명 가운데 꽂은 카드는 비키고(끌줄), 빈 바닥의 카드는 제자리다."""
    floor = _c2_floor()
    unit = next(u for u in floor["units"] if u["id"] == "DEMO-TCB-001")
    on_name = _pin(1, unit["x"] + unit["w"] / 2, unit["top"] + unit["h"] / 2)
    free = _pin(2, 180.0, 100.0)
    plan = _c2_plan([on_name, free])
    by_no = {pin["nos"][0]: pin for pin in plan["pins"]}
    assert by_no[1]["moved"] is True
    assert by_no[2]["moved"] is False and (by_no[2]["hx"], by_no[2]["hy"]) == (
        by_no[2]["ax"],
        by_no[2]["ay"],
    )


def test_heads_stay_inside_the_printed_range() -> None:
    """도면 모서리의 카드도 머리가 찍을 범위(1칸 mm 로 늘인 것) 안에 다 든다."""
    settings = _settings()
    plan = _c2_plan([_pin(1, 0.0, 0.0), _pin(2, 200.0, 120.0, "done")])
    mpu = plan["mpu"]
    room = _mm({"x": 0, "y": 0, "w": 200, "h": 120}, mpu)
    for pin in plan["pins"]:
        head = _head(pin, settings)
        assert _area(head, room) == pytest.approx(head["w"] * head["h"])


def test_spots_without_blockers_stand_on_their_anchors() -> None:
    groups = [{"x": 10.0, "y": 10.0, "count": 1, "nos": [1], "state": "doing", "cat": 1}]
    (spots,) = _run({"spots": [[groups, [], {"x": 0, "y": 0, "w": 100, "h": 100}]]})["spots"]
    assert spots == [{**groups[0], "hx": 10.0, "hy": 10.0, "ax": 10.0, "ay": 10.0, "moved": False}]


def test_pins_outside_the_print_range_are_left_out() -> None:
    """「고른 곳」 범위 밖 카드는 종이에 없다(그 범위 안 핀만 묶고 놓는다)."""
    body = {
        **_c2_floor(),
        "view": {"x": 0, "top": 0, "w": 60, "h": 40},
        "settings": {"paper": "A4", "scope": "pick"},
        "improve": {"pins": [_pin(1, 30, 20), _pin(2, 150, 100)], "cats": CATS},
    }
    plan = _run({"plan": [body]})["plan"][0]
    assert [pin["nos"] for pin in plan["pins"]] == [[1]]


# ------------------------------------------------------------------------------- 지금과 같음


@pytest.mark.parametrize(
    "settings",
    [
        {"paper": "A4", "pages": 1, "margin": 5},
        {"paper": "A3", "pages": 4, "margin": 0, "minPt": 6},
        {"paper": "A4", "pages": 9, "margin": 5, "minPt": 3},
    ],
)
def test_without_improve_the_plan_is_the_same_and_has_no_pins_key(settings: dict[str, Any]) -> None:
    """개선 재료가 없으면 `pins` 열쇠가 없고, 있어도 나머지 값은 한 글자도 같다 — Space 현황 인쇄는
    지금 그대로다(핀 겹은 짜기 맨 끝에 더할 뿐 1칸 · 이름 · 꼬리표 · 쪽을 바꾸지 않는다)."""
    body = {**_c2_floor(), "settings": settings}
    plain, with_pins, empty = _run(
        {
            "plan": [
                body,
                {**body, "improve": {"pins": _floor_pins(), "cats": CATS}},
                {**body, "improve": {"pins": [], "cats": []}},
            ]
        }
    )["plan"]
    assert "pins" not in plain
    assert empty["pins"] == []
    rest = {key: value for key, value in with_pins.items() if key != "pins"}
    assert rest == plain


# ------------------------------------------------------------------------------- 제목 칸 · 범례


def test_the_legend_wears_the_four_looks_and_only_the_used_categories() -> None:
    """범례는 빈 머리 · 찬 머리 · 숫자 원과, 핀이 쓴 분류만(분류 색 + 글자)이다 — 분류 없는 카드가
    있으면 「분류 없음」(회색 · 글자 없음). 카드가 없으면 견본도 없다."""
    pins = [_pin(1, 5, 5, cat=3), _pin(2, 9, 9, "done", cat=1), _pin(3, 20, 20, cat=None)]
    used, empty = _run(
        {"legend": [[{"pins": pins, "cats": CATS}, WORDS], [{"pins": [], "cats": CATS}, WORDS]]}
    )["legend"]
    assert empty == []
    assert used == [
        {"look": "imp-doing", "label": "진행 중"},
        {"look": "imp-done", "label": "완료"},
        {"look": "imp-cluster", "label": "카드"},
        {"look": "imp-cat", "label": "안전", "fill": "#1F77B4", "letter": "안"},
        {"look": "imp-cat", "label": "설비개선", "fill": "#2CA02C", "letter": "설"},
        {"look": "imp-cat", "label": "분류 없음", "fill": ""},
    ]


def test_the_title_strip_carries_the_pin_swatches_after_the_space_legend() -> None:
    """핀 견본은 Space 범례 뒤 범례 줄이고 분류 글자가 견본에 실린다. 종이에 없는 표지(`imminent`)
    만 빼는 표는 그대로이고, 글자 없는 Space 견본에는 `letter` 칸이 서지 않는다."""
    space = [{"label": "반입 전", "look": "pre", "fill": ""}]
    pins = [_pin(1, 5, 5, cat=2)]
    (entries,) = _run({"legend": [[{"pins": pins, "cats": CATS}, WORDS]]})["legend"]
    words = dict(space_layout_editor.PRINT_WORDS)
    (cells,) = _run({"title": [[words, {"asOf": ""}, space + entries]]})["title"]
    swatches = [cell["swatch"] for cell in cells if "swatch" in cell]
    assert [swatch["look"] for swatch in swatches] == [
        "pre",
        "imp-doing",
        "imp-done",
        "imp-cluster",
        "imp-cat",
    ]
    assert swatches[0] == {"look": "pre", "fill": ""}
    assert swatches[-1] == {"look": "imp-cat", "fill": "#FF7F0E", "letter": "5"}
    looks = _run({"looks": [None]})["looks"][0]
    assert looks == {
        "pin": ["imp-doing", "imp-done", "imp-cluster", "imp-cat"],
        "screen": ["imminent"],
    }


def test_the_range_cell_stands_after_the_as_of_day_only_with_a_range() -> None:
    """개선 섬의 조회 범위는 기준일 뒤 한 칸(파이썬 낱말 `improveRange`)이다. 범위가 없으면(Space
    현황 · 범위를 아직 안 넘긴 화면) 칸이 없고 나머지 칸은 같다."""
    words = dict(space_layout_editor.PRINT_WORDS)
    values = {"asOf": "2026-12-18", "today": "2026-12-18", "mm": "1.00"}
    ranged = {**values, "improveRange": {"from": "2026-11-18", "to": "2026-12-18"}}
    plain, with_range, half = _run(
        {
            "title": [
                [words, values, []],
                [words, ranged, []],
                [words, {**values, "improveRange": {"from": "2026-11-18"}}, []],
            ]
        }
    )["title"]
    texts = [cell["text"] for cell in with_range]
    assert texts[texts.index("기준일 2026-12-18") + 1] == "개선 카드 2026-11-18 ~ 2026-12-18"
    assert [cell for cell in with_range if not cell["text"].startswith("개선 카드")] == plain
    assert half == plain


# ------------------------------------------------------------------------------- 편집기 글


def _print_section() -> str:
    start = JS.index(
        "// ---------------------------------------------------------------- 레이아웃 인쇄"
    )
    return JS[
        start : JS.index(
            "// ---------------------------------------------------------------- 화면 고정", start
        )
    ]


def test_the_editor_hands_the_pins_only_on_the_improve_floor_island() -> None:
    """재료 · 제목 칸의 개선 갈래는 개선 층 섬만이다 — Space 현황 · 지금 앱은 재료에 `improve`
    가 없고 제목 칸 값이 그대로라 종이가 지금과 같다. 범위 칸은 화면이 넘긴 `IMP.range` 가 있을
    때만이다."""
    section = _print_section()
    material = section[
        section.index("function printMaterial(") : section.index("function printTitle(")
    ]
    assert (
        "return { units, columns, zones, "
        "...(IMPROVE && !FAB ? { improve: printPinMaterial() } : {}) }" in material
    )
    title = section[
        section.index("function printTitle(") : section.index("function printBandCells(")
    ]
    assert "if (!IMPROVE || FAB) return { words: PRINT && PRINT.words, entries, values }" in title
    assert "printPinLegend(printPinMaterial(), IMP.words)" in title
    assert "improveRange: IMP.range || null" in title
    # 분류 색은 지금 테마 색으로 풀고 밝은 색 표로 바꾼다(어두운 테마도 종이는 밝다).
    assert "printRecolor(improveColor(cat.color, markColors), recolor)" in material
    # 종이는 분류 글자를 싣는다 — 화면 핀 · 범례는 색만(UI-ACC-03 예외)이어도 재료는 섬
    # 분류의 글자를 나른다.
    assert "letter: cat.letter" in material


def test_the_editor_draws_the_pin_layer_last_outside_the_screen_layer() -> None:
    """핀 겹은 짜기가 `pins` 를 낼 때만 이름표 위에 그린다. 화면 겹 class(`sle-imp`)를 쓰지 않는다
    — 떠 낸 사본에서 걷히고 `@media print` 가 숨기는 겹이다. 칠은 인라인 서식이다."""
    section = _print_section()
    drawing = section[
        section.index("function printDrawing(") : section.index("function printPinLayer(")
    ]
    assert drawing.index("base.append(labels)") < drawing.index(
        "if (plan.pins) base.append(printPinLayer(plan, em, pal))"
    )
    layer = section[
        section.index("function printPinLayer(") : section.index("function printDocument(")
    ]
    assert "sle-imp" not in layer
    assert "class: 'lp-pins'" in layer
    assert "node.style.setProperty('fill', fill)" in layer
    # 혼자 선 종이 핀은 분류 글자, 묶음은 수다(화면 핀과 달리 — 2026-12-18 「화면은 색만 ·
    # 종이는 글자」).
    assert "const mark = single ? String((cat && cat.letter) || '') : String(pin.count)" in layer
    # 인쇄 범례 견본도 분류 글자를 넘겨받아 그린다 — 화면 견본에서 글자를 걷은 뒤에도 종이 몫이다.
    swatch = section[
        section.index("function printSwatch(") : section.index("function printPinSwatch(")
    ]
    assert (
        "if (PRINT_PIN_LOOKS.includes(look)) "
        "return printPinSwatch({ look, fill, letter }, x, y, size, pal)"
    ) in swatch
    pin_swatch = section[
        section.index("function printPinSwatch(") : section.index("function printBandSvg(")
    ]
    assert "look === 'imp-cat' ? String(letter || '')" in pin_swatch


def test_the_fit_file_never_calls_the_screen_pin_file() -> None:
    """`print_fit.js` 는 `improve_pins.js` 를 부르지 않는다(node 시험이 이 파일만 돈다) — 맨 위
    이름은 모두 `print` · `PRINT_` 로 시작한다."""
    assert not re.search(r"\bimprove[A-Z]\w*\(", PRINT_JS)
    names = re.findall(r"^(?:function|const) (\w+)", PRINT_JS, re.MULTILINE)
    assert names and all(name.startswith(("print", "PRINT_")) for name in names)
