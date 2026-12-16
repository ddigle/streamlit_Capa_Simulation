# Purpose: 레이아웃 인쇄의 맞추는 셈(`print_fit.js` — 1칸 · 이름 꼴 · 쪽 · 기둥 비키기)을 본다.

"""2026-12-01 요청 「Space 레이아웃만 인쇄」 첫 판 — 순수 셈은
`space_layout_editor_assets/print_fit.js` 한 파일이고 DOM 이 없어 node 로 통째로 돈다(`js_runner` —
node·bun 이 없으면 건너뛰고 CI 에서는 실패). 글자 폭은 브라우저가 실제 글꼴로 재어 넘기는 자리라
여기서는 어림(라틴 0.6 em · 한글 1 em, 굵기 700 은 5% 넓게)을 넘긴다. 도면 재료는 합성
견본(`DEMO-…` 설비명 · 6 × 4칸 상자)이다 — 표본 수치를 계약으로 박지 않고 꼴(한 장 · 여러 장 ·
숨김 · 비킴)을 본다.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from itertools import pairwise
from typing import Any

import pytest
from js_runner import run_js_json
from test_space_module_group import _js_decl

from capa_simulation.components import space_layout_editor

PRINT_JS = (space_layout_editor._ASSETS / "print_fit.js").read_text(encoding="utf-8")

_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
%s
const wide = (ch) => (ch.charCodeAt(0) >= 0x1100 ? 1 : 0.6)
const em = (text, weight) => [...String(text)].reduce((sum, ch) => sum + wide(ch), 0)
  * (weight >= 700 ? 1.05 : 1)
const out = {}
const run = {
  settings: () => PRINT_SETTINGS,
  choice: (raw) => printChoice(raw),
  minPt: (value) => printMinPt(value),
  orient: ([view, paper, margin, pages, band]) => printOrient(
    view, printPaper(paper), margin, pages, () => ({ height: band }),
  ),
  pickAt: ([room, name, minPt, mpu, prefix]) => printLabelPick(
    room, printLabelTries(name, prefix, em), printFloors(minPt), mpu, em,
  ),
  sheets: ([paper, margin]) => printSheets(printPaper(paper), margin),
  split: (name) => printSplitTwo(name, em),
  prefix: (names) => printCommonPrefix(names),
  objects: (units) => printObjects(units),
  plan: (body) => printPlan({
    ...body, em, ...(body.live ? { live: (unit) => body.live[unit.id] || null } : {}),
  }),
  band: ([cells, width]) => printBand(cells, width, em),
  recolor: ([value, map]) => printRecolor(value, map),
  words: ([template, values]) => printWords(template, values),
  markPt: ([size, minPt]) => printMarkPt(size, minPt),
  css: (sheet) => printPageCss(sheet),
  place: ([sheet, box]) => printPlace(sheet, box),
  columns: ([columns, blockers, size, bounds]) =>
    printColumnSpots(columns, blockers, () => size, bounds || null),
  tries: ([name, prefix]) => printLabelTries(name, prefix, em),
  title: ([words, values, entries]) => printTitleCells(words, values, entries),
  pick: ([list, canvas, base, edge, cap]) => printPickView(list, canvas, base, edge, cap),
  missing: ([names, prefix, count]) => printMissing(names, prefix, count),
  bundleLooks: () => PRINT_BUNDLE_LOOKS,
  bundleLook: (mods) => printBundleLook(mods),
  caption: ([caption, w, h, bounds]) => printCaptionInside(caption, w, h, bounds),
  liveSpot: ([box, label, width, mpu, namePt]) => printLiveSpot(box, label, width, mpu, namePt),
  liveUnder: ([box, rim, y, option, text, mpu]) => printLiveUnder(
    box, rim, y, option, em(text, 700), mpu,
  ),
  splitAt: ([view, need, sheet, margin, band]) => printSplit(view, need, sheet, margin, band),
  planBand: (body) => {
    const plan = printPlan({ ...body, em })
    const cellsOf = (page) => (body.title
      ? printTitleCells(body.title.words, {
        ...body.title.values,
        mm: plan.mpu.toFixed(2),
        page: page.index + 1,
        pages: plan.pages.length,
        prefix: plan.prefix,
        missing: plan.missing,
      }, body.title.entries)
      : body.band)
    return { plan, pages: plan.pages.map((page) => printBandPage(plan, cellsOf(page), page, em)) }
  },
}
for (const [key, list] of Object.entries(input)) out[key] = list.map((value) => run[key](value))
process.stdout.write(JSON.stringify(out))
"""


def _run(payload: dict[str, list[Any]], source: str = PRINT_JS) -> dict[str, list[Any]]:
    result: dict[str, list[Any]] = run_js_json(
        _RUNNER % source, what="레이아웃 인쇄 셈", stdin=json.dumps(payload)
    )
    return result


def _grid_units(
    cols: int,
    rows: int,
    *,
    prefix: str = "DEMO-",
    tags: tuple[str, ...] = ("LGR-",),
    pitch: tuple[float, float] = (7.5, 5.5),
) -> list[dict[str, Any]]:
    """합성 층 — 6 × 4칸 상자를 격자로 늘어놓은 호기(이름 `DEMO-LGR-001` 꼴, 위가 0). `tags` 를
    여럿 주면 차례로 돌려 써 공통 앞글자가 없는 층이 된다."""
    units = []
    for row in range(rows):
        for col in range(cols):
            number = row * cols + col + 1
            tag = tags[number % len(tags)]
            units.append(
                {
                    "id": f"u{number}",
                    "name": f"{prefix}{tag}{number:03d}",
                    "x": 2 + col * pitch[0],
                    "top": 2 + row * pitch[1],
                    "w": 6.0,
                    "h": 4.0,
                    "group": None,
                    "flag": False,
                    "offline": False,
                }
            )
    return units


def _plan(units: list[dict[str, Any]], **settings: Any) -> dict[str, Any]:
    body = {
        "view": {"x": 0, "top": 0, "w": 160, "h": 100},
        "units": units,
        "columns": [],
        "zones": [],
        "settings": {
            **{"paper": "A3", "pages": 1, "minPt": 7, "margin": 5, "scope": "floor"},
            **settings,
        },
        "band": [{"text": "C1 2F 레이아웃", "pt": 11, "weight": 700, "row": 0}],
    }
    plan: dict[str, Any] = _run({"plan": [body]})["plan"][0]
    return plan


# ------------------------------------------------------------------------------- 기본값 표


def test_the_defaults_and_the_choices_are_one_table() -> None:
    """기본값 · 고를 값은 표 한 곳에 있다. 바꾸면 이 시험도 바뀐다. 장수는 사람이 고르고 기본 한
    장이며, 최소 글자는 3 ~ 20pt 정수 칸이고(비우면 자동) 이름마다 8pt 문턱부터 줄여 본다. 영역
    이름표는 늘 8pt(인쇄 물음 보드 답 P3). 용지의 짧은 변에 늘 비우는 자리는 A4 10mm(2026-12-15 요청
    「A4용지 기준 하단 1cm만큼」) · A3 같은 비율 14mm 다. 용지마다 다른 최소 글자는 없다."""
    settings = _run({"settings": [None]})["settings"][0]
    assert [paper["id"] for paper in settings["papers"]] == ["A4", "A3"]
    assert [sorted(paper) for paper in settings["papers"]] == [["h", "id", "stamp", "w"]] * 2
    assert [paper["stamp"] for paper in settings["papers"]] == [10, 14]
    assert settings["paper"] == "A4"
    assert settings["pageCounts"] == [1, 2, 4, 6, 9]
    assert settings["pages"] == 1
    assert settings["minPtRange"] == [3, 20]
    assert settings["fitPt"] == 8
    assert settings["margins"] == [5, 0]
    assert settings["margin"] == 5
    assert settings["scopes"] == ["floor", "pick"]
    assert settings["scope"] == "floor"
    assert settings["zonePt"] == 8 and settings["zonePt"] >= settings["fitPt"]
    assert settings["missingMax"] == 3


def test_stored_choices_outside_the_table_fall_back_to_the_defaults() -> None:
    out = _run(
        {
            "choice": [
                None,
                {"paper": "A0", "pages": 3, "minPt": "작게", "margin": 3, "scope": "fab"},
                {"paper": "A3", "pages": 6, "minPt": 12, "margin": 0, "scope": "pick"},
                "junk",
                {"pages": 2, "minPt": None},
                {"pages": 2, "minPt": True},
                {"pages": "4", "minPt": [5]},
            ]
        }
    )["choice"]
    default = {"paper": "A4", "pages": 1, "minPt": None, "margin": 5, "scope": "floor"}
    assert out[0] == default
    assert out[1] == default
    assert out[2] == {"paper": "A3", "pages": 6, "minPt": 12, "margin": 0, "scope": "pick"}
    assert out[3] == default
    assert out[4] == out[5] == {**default, "pages": 2}
    assert out[6] == default


def test_the_old_stored_shape_keeps_everything_but_the_minimum_letter() -> None:
    """장수 칸이 없는 옛 꼴은 용지 · 여백 · 범위를 살리고 최소 글자만 버린다(자동) — 그 값은 고르지
    않아도 늘 적히던 용지 기본값이라, 살리면 한 장에 이름이 무더기로 빠진다. 장수가 있는 꼴의 최소
    글자는 그대로다."""
    old = [
        {"paper": "A4", "minPt": 6, "margin": 5, "scope": "floor"},
        {"paper": "A3", "minPt": 7, "margin": 0, "scope": "pick"},
    ]
    out = _run({"choice": [*old, {**old[0], "pages": 1}]})["choice"]
    assert out[:2] == [{**value, "pages": 1, "minPt": None} for value in old]
    assert out[2]["minPt"] == 6


def test_the_typed_minimum_letter_is_a_whole_number_inside_its_range() -> None:
    """「최소 글자」 칸 — 빈 칸 · 수가 아닌 값은 자동(null), 소수는 반올림, 범위 밖은 끝 값이다."""
    typed = ["", "  ", None, "abc", False, "3", "20", 12, "4.6", "2", "0", "-5", "21", "1e9"]
    out = _run({"minPt": typed})["minPt"]
    assert out == [None, None, None, None, None, 3, 20, 12, 5, 3, 3, 3, 20, 20]


# ------------------------------------------------------------------------------- 용지 · 1칸


def test_the_orientation_follows_the_drawing_shape() -> None:
    wide = {"x": 0, "top": 0, "w": 160, "h": 100}
    tall = {"x": 0, "top": 0, "w": 60, "h": 120}
    square = {"x": 0, "top": 0, "w": 100, "h": 100}
    even = {"x": 0, "top": 0, "w": 297, "h": 283}
    out = _run(
        {
            "orient": [
                [wide, "A3", 5, 1, 14],
                [tall, "A3", 5, 1, 14],
                [wide, "A4", 0, 1, 14],
                [square, "A3", 0, 1, 0],
                [even, "A3", 0, 1, 0],
                [wide, "A4", 5, 2, 14],
                [wide, "A4", 5, 4, 14],
            ]
        }
    )["orient"]
    assert out[0]["sheet"] == {
        **{"w": 420, "h": 297, "landscape": True, "id": "A3"},
        **{"left": 14, "right": 14, "foot": 5},
    }
    assert out[1]["sheet"] == {
        **{"w": 297, "h": 420, "landscape": False, "id": "A3"},
        **{"left": 5, "right": 5, "foot": 14},
    }
    assert out[2]["sheet"]["landscape"] is True
    # 두 방향의 1칸이 같으면 넓적한(정사각 포함) 범위는 가로다.
    assert out[3]["sheet"]["landscape"] is True
    assert out[4]["sheet"]["landscape"] is True
    # 방향은 장수도 본다 — 넓적한 범위라도 두 장이면 세로 쪽을 옆으로 잇는 편이 크고, 넉 장이면 다시
    # 가로다.
    assert [
        (pick["sheet"]["landscape"], pick["split"]["cols"], pick["split"]["rows"])
        for pick in out[5:]
    ] == [(False, 2, 1), (True, 2, 2)]


def test_one_cell_in_mm_fills_one_direction_inside_the_margin_and_the_title_strip() -> None:
    view = {"x": 0, "top": 0, "w": 160, "h": 100}
    a3 = {"w": 420, "h": 297, "left": 14, "right": 14, "foot": 5}
    a4 = {"w": 210, "h": 297, "left": 5, "right": 5, "foot": 10}
    cuts = _run({"splitAt": [[view, 1, a3, 5, 14], [view, 1, a4, 5, 14], [view, 1, a3, 5, 100]]})
    out = [cut["mpu"] for cut in cuts["splitAt"]]
    assert abs(out[0] - min((420 - 28) / 160, (297 - 5 - 5 - 14) / 100)) < 1e-9
    assert abs(out[1] - min(200 / 160, (297 - 5 - 10 - 14) / 100)) < 1e-9
    assert abs(out[2] - (297 - 5 - 5 - 100) / 100) < 1e-9


def test_the_short_edge_of_the_paper_is_kept_whatever_the_margin_and_is_not_added_to_it() -> None:
    """용지의 짧은 변은 여백을 무엇으로 골라도(0 이어도) 그 용지의 `stamp` 만큼 비운다 — 사내
    프린터가 출력한 사람 정보를 찍는 자리다(요청 「하단 1cm만큼 이부분만 여백을 두고」, 답 「가로로
    찍으면 짧은 변」). 세로 쪽은 아래, 가로로 눕힌 쪽은 양옆이고 나머지 변은 고른 여백 그대로다.
    여백과 더하지 않고 큰 쪽이다."""
    out = _run({"sheets": [["A4", 0], ["A4", 5], ["A3", 0], ["A3", 5], ["A4", 12]]})["sheets"]
    sides = [[(s["left"], s["right"], s["foot"]) for s in pair] for pair in out]
    assert sides == [
        [(0, 0, 10), (10, 10, 0)],
        [(5, 5, 10), (10, 10, 5)],
        [(0, 0, 14), (14, 14, 0)],
        [(5, 5, 14), (14, 14, 5)],
        [(12, 12, 12), (12, 12, 12)],
    ]
    assert [(sheet["w"], sheet["h"], sheet["landscape"]) for sheet in out[0]] == [
        (210, 297, False),
        (297, 210, True),
    ]


# ------------------------------------------------------------------------------- 이름 꼴


def test_two_lines_cut_after_a_separator_where_the_longer_line_is_shortest() -> None:
    out = _run({"split": ["DEMO-LGR-001", "ABCDEFGH", "가나 다라마", "X"]})["split"]
    assert out[0] == ["DEMO-", "LGR-001"]
    assert out[1] == ["ABCD", "EFGH"]
    assert out[2] == ["가나", "다라마"]
    assert out[3] is None


def test_the_common_prefix_ends_at_a_separator_and_needs_most_names() -> None:
    names = [f"DEMO-LGR-{n:03d}" for n in range(1, 10)]
    out = _run(
        {
            "prefix": [
                names,
                [*names, "OTHER-1", "OTHER-2", "OTHER-3"],
                ["AB12", "AB13"],
                [],
            ]
        }
    )["prefix"]
    # 「DEMO-LGR-」 는 아홉 글자라 상한(8) 밖 — 「DEMO-」 까지다.
    assert out[0] == "DEMO-"
    assert out[1] == ""
    assert out[2] == ""
    assert out[3] == ""


# ------------------------------------------------------------------------------- 장수 · 최소 글자


def test_a3_fits_the_whole_floor_on_one_sheet_with_two_line_names() -> None:
    plan = _plan(_grid_units(20, 16))
    assert plan["sheet"]["id"] == "A3" and plan["sheet"]["landscape"] is True
    assert (plan["cols"], plan["rows"]) == (1, 1)
    assert plan["hidden"] == []
    assert len(plan["units"]) == 320
    assert all(len(label["lines"]) == 2 for label in plan["units"])
    assert all(7 <= label["pt"] <= 9 for label in plan["units"])
    assert plan["prefix"] == ""
    # 여백 안쪽(가로 쪽 — 짧은 변 14mm · 나머지 5mm) — 도면은 한 방향 끝까지, 남는 띠는 제목 칸.
    page = plan["pages"][0]
    room = 297 - 5 - 5 - plan["band"]["height"]
    assert abs(page["map"]["w"] - (420 - 28)) < 1e-6 or abs(page["map"]["h"] - room) < 1e-6
    assert page["map"]["top"] == 5
    assert plan["band"]["top"] >= 5 + page["map"]["h"] - 1e-9


def test_a4_drops_the_common_prefix_before_splitting_into_sheets() -> None:
    plan = _plan(_grid_units(20, 16), paper="A4")
    assert (plan["cols"], plan["rows"]) == (1, 1)
    assert plan["hidden"] == []
    assert plan["prefix"] == "DEMO-"
    assert all(not line.startswith("DEMO-") for label in plan["units"] for line in label["lines"])


def test_two_sheets_overlap_for_joining_and_cover_the_whole_floor() -> None:
    tags = ("LGR-", "PBD-", "MNT-", "DCC-", "WBD-")
    plan = _plan(_grid_units(20, 16, prefix="", tags=tags), paper="A4", pages=2, minPt=8)
    # 넓적한 범위라도 세로 용지를 옆으로 이은 두 장이 1칸이 크다 — 나누기는 두 방향을 모두 본다.
    assert (plan["cols"], plan["rows"]) == (2, 1)
    assert plan["sheet"]["landscape"] is False
    assert len(plan["pages"]) == 2
    assert plan["hidden"] == []
    assert all(label["pt"] >= 8 for label in plan["units"])
    # 쪽마다 겹쳐 덮는다 — 첫 쪽과 끝 쪽이 범위 양 끝에 닿고, 이웃 쪽은 이어 붙일 겹침(10mm) 이상
    # 겹친다.
    first, last = plan["pages"][0]["window"], plan["pages"][-1]["window"]
    assert first["x"] == 0 and first["top"] == 0
    assert abs(last["x"] + last["w"] - 160) < 1e-6 and abs(last["top"] + last["h"] - 100) < 1e-6
    overlap_mm = (first["x"] + first["w"] - last["x"]) * plan["mpu"]
    assert overlap_mm >= 10 - 1e-6


def test_the_split_makes_exactly_the_chosen_sheets_at_the_biggest_scale() -> None:
    """한 변 200mm 용지에 여백 · 제목 칸 0, 겹침 10mm — 고른 장수가 되는 나눔 가운데 1칸이 가장 큰
    것이다(같으면 위아래로 나눈 쪽). 네모난 범위와 옆으로 긴 범위(400 × 100칸)."""
    sheet = {"w": 200, "h": 200, "left": 0, "right": 0, "foot": 0}
    square, long = ({"x": 0, "top": 0, "w": w, "h": 100} for w in (100, 400))
    counts = (1, 2, 4, 6, 9)
    out = _run({"splitAt": [[view, n, sheet, 0, 0] for view in (square, long) for n in counts]})[
        "splitAt"
    ]
    picked = [(cut["cols"], cut["rows"], round(cut["mpu"], 4)) for cut in out]
    assert picked[:5] == [(1, 1, 2.0), (1, 2, 2.0), (2, 2, 3.9), (2, 3, 3.9), (3, 3, 5.8)]
    assert picked[5:] == [(1, 1, 0.5), (2, 1, 0.975), (4, 1, 1.925), (6, 1, 2.0), (9, 1, 2.0)]


@pytest.mark.parametrize("paper", ["A4", "A3"])
def test_the_person_picks_the_sheets_and_the_letters_never_change_them(paper: str) -> None:
    """장수는 사람이 고른 그대로다(사내 요청 「기본 한장 · 매수 고르기」) — 장수가 늘면 1칸이
    커지고, 최소 글자는 무엇을 적어도 장수를 바꾸지 않는다(한 장이면 1칸도 같고, 여러 장이면
    보통 글자 상한보다 큰 이름이 이음매 겹침만 넓힌다). 비우면 어느 장수에서도 이름이 빠지지
    않는다."""
    floor = _c2_floor()
    letters = [None, 3, 8, 12, 20]
    scales = []
    for count in (1, 2, 4, 6, 9):
        plans = _run(
            {
                "plan": [
                    {**floor, "settings": {"paper": paper, "pages": count, "minPt": letter}}
                    for letter in letters
                ]
            }
        )["plan"]
        assert {len(plan["pages"]) for plan in plans} == {count}
        assert len({(plan["mpu"], plan["cols"], plan["rows"]) for plan in plans[:3]}) == 1
        assert {plan["mpu"] <= plans[0]["mpu"] for plan in plans} == {True}
        assert count > 1 or len({plan["mpu"] for plan in plans}) == 1
        assert plans[0]["hidden"] == [] and plans[0]["missing"] is None
        assert plans[0]["leastPt"] == min(label["pt"] for label in plans[0]["units"]) >= 3
        scales.append(plans[0]["mpu"])
    assert scales == sorted(scales) and len(set(scales)) == 5


def _whole_on_a_page(box: dict[str, float], plan: dict[str, Any]) -> bool:
    """글 상자(칸)가 어느 한 쪽의 범위 안에 온전히 드는가."""
    return any(
        box["x"] >= window["x"] - 1e-6
        and box["x"] + box["w"] <= window["x"] + window["w"] + 1e-6
        and box["y"] >= window["top"] - 1e-6
        and box["y"] + box["h"] <= window["top"] + window["h"] + 1e-6
        for window in (page["window"] for page in plan["pages"])
    )


@pytest.mark.parametrize("letter", [None, 12, 20])
@pytest.mark.parametrize("pages", [2, 4, 6, 9])
@pytest.mark.parametrize("paper", ["A4", "A3"])
def test_a_name_on_a_seam_stands_whole_on_one_of_the_sheets(
    paper: str, pages: int, letter: int | None
) -> None:
    """이웃 쪽은 이음매에 걸린 설비명이 적어도 한 쪽에는 온전히 서도록 겹친다 — 겹침이 10mm 뿐이면
    그보다 넓은 한 줄 이름(20mm 남짓)이 두 쪽에 반씩만 찍힌다. 넓은 상자 하나(30칸)가 섞여도 겹침은
    이름 길이까지만 넓어져 1칸이 크게 줄지 않는다."""
    floor = _c2_floor()
    wide = {**floor["units"][0], "id": "wide", "name": "DEMO-TCB-900", "x": 60, "top": 70, "w": 30}
    settings = {"paper": paper, "pages": pages, "minPt": letter, "margin": 5}
    plain, mixed = _run(
        {
            "plan": [
                {**floor, "settings": settings},
                {**floor, "units": [*floor["units"], wide], "settings": settings},
            ]
        }
    )["plan"]
    for plan in (plain, mixed):
        assert len(plan["pages"]) == pages
        assert all(_whole_on_a_page(box, plan) for box in _name_boxes(plan))
        first, second = plan["pages"][0]["window"], plan["pages"][-1]["window"]
        assert first["x"] == first["top"] == 0
        assert second["x"] + second["w"] == pytest.approx(200)
        assert second["top"] + second["h"] == pytest.approx(120)
    assert mixed["mpu"] >= plain["mpu"] * (0.9 if letter is None else 0.7)


def test_an_empty_minimum_gives_every_name_the_biggest_letter_it_can_hold() -> None:
    """비운 최소 글자(자동)는 이름마다 8pt 문턱부터 3pt 까지 내려간다 — 작은 상자 하나가 다른 이름의
    글자를 줄이지 않는다. 한 문턱 안에서는 한 줄 · 두 줄 가운데 글자가 큰 쪽이고, 앞글자는 둘 다 안
    들 때만 뗀다. 짜기가 지킨 문턱(요소 이름표 · 알림이 쓰는 `minPt`)은 3 이다."""
    units = _grid_units(20, 16)
    tiny = {**units[0], "id": "tiny", "name": "DEMO-LGR-999", "x": 154, "top": 92, "w": 3, "h": 2.2}
    alone = _plan(units, paper="A4", minPt=None)
    beside = _plan([*units, tiny], paper="A4", minPt=None)
    letters = {label["id"]: label["pt"] for label in beside["units"]}
    assert 3 <= letters.pop("tiny") < 5 and beside["hidden"] == []
    assert letters == {label["id"]: label["pt"] for label in alone["units"]}
    assert min(letters.values()) >= 6
    assert beside["leastPt"] < 5 <= alone["leastPt"]
    assert beside["minPt"] == alone["minPt"] == 3
    # 이름 자리 6 × 4칸에서 1칸 mm 을 줄여 간다 — 한 줄이 9pt 면 한 줄, 8pt 뿐이면 9pt 로 설 두 줄,
    # 그다음 앞글자 뗀 꼴, 그래도 안 되면 한 문턱 아래로 내려가 다시 온 이름부터다.
    room = {"w": 6, "h": 4}
    scales = (4.3, 3.8, 2.3, 2.1, 1.65, 1.0, 0.5)
    picks = _run({"pickAt": [[room, "DEMO-LGR-001", None, mpu, "DEMO-"] for mpu in scales]})[
        "pickAt"
    ]
    assert [(pick["kind"], pick["pt"]) if pick else None for pick in picks] == [
        ("one", 9),
        ("two", 9),
        ("two", 8.5),
        ("prefix", 8.5),
        ("two", 6),
        ("prefix", 4),
        None,
    ]


@pytest.mark.parametrize("letter", [None, 6])
@pytest.mark.parametrize("paper", ["A4", "A3"])
def test_more_sheets_never_make_a_name_smaller(paper: str, letter: int | None) -> None:
    """크게 보려고 장수를 늘린 사람에게 설비명이 작아지지 않는다 — 문턱에 드는 첫 꼴에서 멈추면
    두 줄 9pt 이름이 1칸이 커진 뒤 한 줄 8pt 로 내려간다. 앞글자를 떼지 않은 이름은 1칸을 잘게
    키우는 내내 작아지지 않는다."""
    floor = _c2_floor()
    counts = (1, 2, 4, 6, 9)
    settings = [{"paper": paper, "pages": n, "minPt": letter, "margin": 5} for n in counts]
    plans = _run({"plan": [{**floor, "settings": each} for each in settings]})["plan"]
    letters = [{label["id"]: label["pt"] for label in plan["units"]} for plan in plans]
    for fewer, more in pairwise(letters):
        assert set(fewer) <= set(more)
        assert all(more[uid] >= pt for uid, pt in fewer.items())
    room = {"w": 6, "h": 4}
    scales = [1 + step * 0.05 for step in range(90)]
    picks = _run({"pickAt": [[room, "DEMO-TCB-001", letter, mpu, ""] for mpu in scales]})["pickAt"]
    sizes = [pick["pt"] if pick else 0 for pick in picks]
    assert sizes == sorted(sizes) and sizes[-1] == 9


def test_a_small_typed_minimum_never_makes_a_bigger_name_smaller() -> None:
    """최소 글자는 어디까지 줄이나만 정한다 — 작게 적어도 더 큰 글자로 설 이름은 그대로다(한 문턱만
    보면 한 줄로 드는 작은 글자에서 멈춰, 3 을 적은 쪽이 비운 쪽보다 작아진다). 3 은 비운 것과 같고,
    6 은 6pt 아래로 설 이름만 빠진다."""
    units = [*_grid_units(20, 16)]
    units.append({**units[0], "id": "tiny", "name": "DEMO-LGR-999", "x": 154, "w": 3, "h": 2.2})
    auto, three, six = (_plan(units, paper="A3", minPt=letter) for letter in (None, 3, 6))
    assert three == auto
    letters = {label["id"]: label["pt"] for label in auto["units"]}
    assert letters["tiny"] < 6 <= min(pt for uid, pt in letters.items() if uid != "tiny")
    assert six["hidden"] == ["tiny"]
    assert {label["id"]: label["pt"] for label in six["units"]} == {
        uid: pt for uid, pt in letters.items() if uid != "tiny"
    }


def test_a_typed_minimum_keeps_every_letter_at_or_above_it_and_leaves_out_the_rest() -> None:
    """적은 최소 글자보다 작게는 쓰지 않는다 — 고른 장수에 안 드는 이름은 빼고(장수는 그대로) 수와
    이름을 제목 칸 · 알림으로 낸다. 같은 값이라도 장수를 늘리면 든다. 보통 글자 상한(9pt)보다 크게
    적으면 그 크기로 쓴다."""
    floor = _c2_floor()
    asks = [(1, 4), (1, 8), (4, 8), (4, 10), (9, 12), (1, 20)]
    plans = _run(
        {
            "plan": [
                {**floor, "settings": {"paper": "A4", "pages": count, "minPt": letter}}
                for count, letter in asks
            ]
        }
    )["plan"]
    names = len(plans[0]["units"])
    assert [len(plan["pages"]) for plan in plans] == [count for count, _ in asks]
    for (_, letter), plan in zip(asks, plans, strict=True):
        assert plan["minPt"] == letter
        assert all(label["pt"] >= letter for label in plan["units"])
        assert len(plan["units"]) + len(plan["hidden"]) == names
        assert (plan["missing"] or {"n": 0})["n"] == len(plan["hidden"])
        # 기둥 이름 · 요소 이름표는 최소 글자를 6 ~ 8pt 안에서만 따르고 영역 이름표는 늘 8pt 다.
        assert plan["markMinPt"] == min(max(letter, 6), 8)
        assert {column["pt"] for column in plan["columns"]} == {max(7, plan["markMinPt"])}
        assert {zone["pt"] for zone in plan["zones"]} == {8}
    assert [len(plan["hidden"]) for plan in plans] == [0, names, 0, 0, 0, names]
    assert {label["pt"] for label in plans[4]["units"]} == {12}
    assert plans[5]["leastPt"] is None


def test_names_that_never_fit_are_counted_as_hidden_instead_of_dropped_silently() -> None:
    units = _grid_units(3, 2)
    units.append(
        {
            "id": "tiny",
            "name": "VERY-LONG-EQUIPMENT-NAME-0001",
            "x": 100,
            "top": 60,
            "w": 0.3,
            "h": 0.3,
            "group": None,
            "flag": False,
            "offline": False,
        }
    )
    plan = _plan(units, paper="A4")
    assert plan["hidden"] == ["tiny"]
    assert len(plan["units"]) == 6


def test_a_flagged_unit_moves_its_name_below_the_badge() -> None:
    units = _grid_units(2, 1)
    units[0]["flag"] = True
    plan = _plan(units)
    flagged, plain = plan["units"]
    assert flagged["y"] > plain["y"]
    badge = plan["badges"]["u1"]
    assert badge["flag"] is not None and badge["offline"] is None
    assert abs(badge["flag"]["cy"] - units[0]["top"]) < 1e-9
    assert "u2" not in plan["badges"]


# ------------------------------------------------------------------------------- 모듈 · 기둥 · 영역


def _module(uid: str, name: str, x: float, top: float, w: float, h: float, **extra: Any) -> Any:
    return {
        "id": uid,
        "name": name,
        "x": x,
        "top": top,
        "w": w,
        "h": h,
        "group": None,
        "flag": False,
        "offline": False,
        "looks": [],
        **extra,
    }


def test_modules_of_one_main_unit_become_one_object_with_the_main_name() -> None:
    """모듈로 나뉜 설비는 첫 모듈 자리에 Main 설비 하나로 모인다(2026-12-15 요청 「모듈로 나뉜
    설비들은 모듈명 표시하지말고 메인설비명 기준 단일 객체로」) — 이름은 Main 설비명, 상자는 모듈을
    모두 감싼 범위, 「!」 · 운영 비가동은 하나라도 있으면. 그 층에 모듈이 하나만 서도 이름은 Main
    설비명이고 상자 · 꼴은 그 모듈 그대로다. 모듈이 아닌 설비는 그대로고 차례도 그대로다."""
    plain = _module("u1", "DEMO-LGR-001", 2, 2, 6, 4)
    mods = [
        _module("m0", "DEMO-PBD-001A", 20, 30, 3, 2, group="DEMO-PBD-001"),
        _module("m1", "DEMO-PBD-001B", 23, 30, 3, 2, group="DEMO-PBD-001", flag=True),
        _module("m2", "DEMO-PBD-001C", 20, 32, 3, 2, group="DEMO-PBD-001", looks=["is-pre"]),
    ]
    alone = _module("x0", "DEMO-WLD-007B", 50, 50, 4, 3, group="DEMO-WLD-007", looks=["is-pre"])
    (out,) = _run({"objects": [[mods[0], plain, *mods[1:], alone]]})["objects"]
    assert [(unit["id"], unit["name"]) for unit in out] == [
        ("m0", "DEMO-PBD-001"),
        ("u1", "DEMO-LGR-001"),
        ("x0", "DEMO-WLD-007"),
    ]
    assert out[0] == {
        "id": "m0",
        "name": "DEMO-PBD-001",
        "split": False,
        "bare": False,
        "x": 20,
        "top": 30,
        "w": 6,
        "h": 4,
        "flag": True,
        "offline": False,
        "look": ["is-pre"],
        "ids": ["m0", "m1", "m2"],
    }
    assert out[1] == plain
    assert out[2] == {**alone, "name": "DEMO-WLD-007"}


def test_the_box_around_the_modules_never_covers_another_unit() -> None:
    """감싼 상자가 다른 설비를 덮으면 덮지 않는 상자로 나눈다 — 덮으면 먼저 그려진 설비의 상자가
    종이에서 사라지고 이름끼리 포개진다. (1) 2 × 2 에서 빠진 모듈 자리에 다른 설비가 섬 — 붙어 선
    상자 둘, 이름은 넓은 것에 한 번. (2) 떨어진 모듈 사이에 다른 설비가 섬 — 따로 선 상자마다 이름.
    (3) 사이가 비었으면 떨어져 있어도 하나. (4) 자료에서 이미 겹쳐 선 설비는 나누는 까닭이 되지
    않는다. 상태 꼴은 설비 전체의 것이고 「!」 는 그 모듈이 든 상자에 선다."""
    a, b, c = (
        _module(f"m{tail}", f"DEMO-PBD-001{tail}", x, top, 3, 2, group="DEMO-PBD-001")
        for tail, x, top in [("A", 20, 30), ("B", 23, 30), ("C", 20, 32)]
    )
    c = {**c, "flag": True, "looks": ["is-pre"]}
    guest = _module("u1", "DEMO-LGR-001", 23, 32, 3, 2)
    far = {**c, "x": 40, "top": 30}
    between = _module("u2", "DEMO-LGR-002", 30, 30, 6, 4)
    over = _module("u3", "DEMO-LGR-003", 19, 29, 2, 2)
    hole, apart, alone, stacked = _run(
        {"objects": [[guest, a, b, c], [a, b, between, far], [a, b, far], [a, b, c, over]]}
    )["objects"]

    def boxes(out: list[dict[str, Any]]) -> list[Any]:
        return [
            (u["id"], u["x"], u["top"], u["w"], u["h"], u["bare"], u["flag"])
            for u in out
            if "ids" in u
        ]

    assert boxes(hole) == [("mA", 20, 30, 6, 2, False, False), ("mC", 20, 32, 3, 2, True, True)]
    assert boxes(apart) == [("mA", 20, 30, 6, 2, False, False), ("mC", 40, 30, 3, 2, False, True)]
    assert boxes(alone) == [("mA", 20, 30, 23, 2, False, True)]
    assert boxes(stacked) == [("mA", 20, 30, 6, 4, False, True)]
    for out in (hole, apart):
        assert [u["look"] for u in out if "ids" in u] == [["is-pre"], ["is-pre"]]
        others = [u for u in out if "ids" not in u]
        for piece in (u for u in out if "ids" in u):
            for other in others:
                rects = [
                    {"x": u["x"], "y": u["top"], "w": u["w"], "h": u["h"]} for u in (piece, other)
                ]
                assert _area(*rects) == 0


def test_a_split_moduled_unit_is_left_out_once() -> None:
    """덩어리로 나뉜 모듈 설비는 어느 덩어리에도 이름이 들지 않으면 빠진 이름으로 한 번만 세고, 한
    덩어리에라도 서면 빠진 것이 아니다. 1칸 · 쪽은 그 설비가 없을 때와 같다."""
    floor = _c2_floor()
    others = [unit for unit in floor["units"] if unit["group"] != "DEMO-TCB-M02"]
    narrow = [
        _module(f"m{tail}", f"DEMO-TCB-M02{tail}", x, 31, 1.5, 4, group="DEMO-TCB-M02")
        for tail, x in [("A", 12.5), ("B", 26), ("C", 41)]
    ]
    wide = [narrow[0], {**narrow[1], "x": 124.4, "w": 6}]
    body = {**floor, "settings": {"paper": "A4", "pages": 2, "minPt": 6, "margin": 5}}
    alone, thin, mixed = _run(
        {"plan": [{**body, "units": [*others, *more]} for more in ([], narrow, wide)]}
    )["plan"]
    for plan in (thin, mixed):
        assert (plan["mpu"], len(plan["pages"])) == (alone["mpu"], len(alone["pages"]))
    assert thin["hidden"] == ["mA"]
    assert thin["missing"]["n"] == 1 and thin["missing"]["names"][0].endswith("TCB-M02")
    assert mixed["hidden"] == [] and mixed["missing"] is None
    assert [label["id"] for label in mixed["units"] if label["id"].startswith("m")] == ["mB"]


def test_a_split_moduled_unit_prints_one_name_and_stays_out_of_other_ranges() -> None:
    """나뉜 모듈 설비의 이름 없는 상자는 빠진 이름으로 세지 않고, 떨어진 모듈 사이만 걸친
    「고른 곳」 범위에는 그 설비를 찍지 않는다."""
    floor = _c2_floor()
    guest = next(u for u in floor["units"] if u["id"] == "DEMO-TCB-049")
    guest.update({"x": 120.5, "top": 27.5, "w": 3, "h": 2})
    body = {**floor, "settings": {"paper": "A3", "pages": 4, "minPt": 6, "margin": 5}}
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["hidden"] == [] and plan["missing"] is None
    m01 = [unit for unit in plan["merged"] if unit["name"] == "DEMO-TCB-M01"]
    assert [unit["ids"] for unit in m01] == [["DEMO-TCB-M01A", "DEMO-TCB-M01B"], ["DEMO-TCB-M01C"]]
    written = [label["id"] for label in plan["units"] if label["id"].startswith("DEMO-TCB-M01")]
    assert written == ["DEMO-TCB-M01A"]
    mods = [
        _module("mA", "DEMO-PBD-001A", 2, 10, 6, 4, group="DEMO-PBD-001"),
        _module("mB", "DEMO-PBD-001B", 60, 10, 6, 4, group="DEMO-PBD-001"),
    ]
    body = {
        "view": {"x": 25, "top": 4, "w": 20, "h": 14},
        "units": [*mods, _module("u1", "DEMO-LGR-001", 32, 10, 6, 4)],
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "scope": "pick"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["merged"] == [] and [label["id"] for label in plan["units"]] == ["u1"]


@pytest.mark.parametrize("min_pt", [None, 6, 8])
@pytest.mark.parametrize("view", [(160, 100), (40, 25), (16, 10)], ids=["층", "곁", "바짝"])
def test_a_moduled_unit_is_written_like_a_plain_unit_at_every_scale(
    view: tuple[int, int], min_pt: int | None
) -> None:
    """모듈로 나뉜 설비의 이름은 배율 · 고른 최소 글자와 상관없이 같은 자리 · 같은 크기의 보통
    설비와 똑같이 선다(「폰트사이즈를 적용해」) — 이름 꼴 · 글자 크기 · 1칸 · 쪽이 모두 같다. 크게
    뽑아도 모듈 이름 · 끝 글자를 쓰지 않는다."""
    cells = [("A", 3, 2), ("B", 6, 2), ("C", 3, 4)]
    mods = [
        _module(f"m{tail}", f"DEMO-PBD-001{tail}", x, top, 3, 2, group="DEMO-PBD-001")
        for tail, x, top in cells
    ]
    other = _module("u1", "DEMO-LGR-001", 9.5, 2, 6, 4)
    body = {
        "view": {"x": 0, "top": 0, "w": view[0], "h": view[1]},
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "pages": 2, "minPt": min_pt, "scope": "pick"},
        "band": [],
    }
    single = _module("mA", "DEMO-PBD-001", 3, 2, 6, 4)
    split, whole = _run(
        {"plan": [{**body, "units": [*mods, other]}, {**body, "units": [single, other]}]}
    )["plan"]
    assert split["hidden"] == [] and split["units"] == whole["units"]
    assert split["mpu"] == whole["mpu"] and split["pages"] == whole["pages"]
    first = split["units"][0]
    assert "".join(first["lines"]).endswith("PBD-001") and first["pt"] >= (min_pt or 8)
    (merged,) = split["merged"]
    assert merged["lead"] == "mA" and merged["ids"] == ["mA", "mB", "mC"]
    assert whole["merged"] == []


def _c2_floor() -> dict[str, Any]:
    """사본 앱 C2 2F 회차와 같은 꼴의 합성 층(200 × 120칸) — 설비 6 × 4칸을 가로 7.5 · 세로 5.5칸
    걸음으로 늘어놓은 두 영역(TCB 16대 × 5줄 남짓 · MRF 4대 × 5줄)과 모듈 묶음 둘: M01 은 줄 끝
    3 × 2칸 셋(A · B 위, C 아래), M02 는 둘째 칸 자리 2 × 4칸 셋. 묶음 바로 위 줄에는 「!」 표지
    호기가 섞이고, 기둥은 20칸 걸음 격자(E 줄이 묶음 위 줄에 걸림)다. 이름은 모두 `DEMO-…`."""

    def unit(
        name: str, x: float, top: float, w: float = 6, h: float = 4, **extra: Any
    ) -> dict[str, Any]:
        return {
            "id": name,
            "name": name,
            "x": x,
            "top": top,
            "w": w,
            "h": h,
            "group": None,
            "flag": False,
            "offline": False,
            **extra,
        }

    flagged = {50, 51, 53, 55, 57, 58, 61, 62, 63}
    units: list[dict[str, Any]] = []
    for row in range(4):
        for col in range(16 if row < 3 else 15):
            number = row * 16 + col + 1
            units.append(
                unit(f"DEMO-TCB-{number:03d}", 5 + col * 7.5, 9 + row * 5.5, flag=number in flagged)
            )
    numbers = [65, *range(67, 76), *range(77, 82)]
    for col, number in zip([0, *range(2, 16)], numbers, strict=True):
        units.append(unit(f"DEMO-TCB-{number:03d}", 5 + col * 7.5, 31))
    for col in range(4):
        units.append(unit(f"DEMO-TCB-{82 + col:03d}", 5 + col * 7.5, 36.5))
    for row in range(5):
        for col in range(4):
            units.append(
                unit(f"DEMO-MRF-{row * 4 + col + 1:03d}", 132.5 + col * 7.5, 9 + row * 5.5)
            )
    m01 = [("A", 117.5, 25.5), ("B", 120.5, 25.5), ("C", 117.5, 27.5)]
    for tail, x, top in m01:
        units.append(unit(f"DEMO-TCB-M01{tail}", x, top, 3, 2, group="DEMO-TCB-M01"))
    for k, tail in enumerate("ABC"):
        units.append(unit(f"DEMO-TCB-M02{tail}", 12.5 + 2 * k, 31, 2, 4, group="DEMO-TCB-M02"))
    columns = [
        {
            "id": f"col-{row}-{col}",
            "label": f"{row}-{col + 1:02d}",
            "x": 11.25 + 20 * col,
            "top": 3.25 + 22 * k,
            "w": 1.5,
            "h": 1.5,
        }
        for k, row in enumerate("FEDCBA")
        for col in range(10)
    ]
    zones = [
        {"id": "z-TCB", "label": "TC Bonding", "x": 4, "top": 8, "w": 120.5, "h": 33.5},
        {"id": "z-MRF", "label": "Mass Reflow", "x": 131.5, "top": 8, "w": 30.5, "h": 28},
    ]
    return {
        "view": {"x": 0, "top": 0, "w": 200, "h": 120},
        "units": units,
        "columns": columns,
        "zones": zones,
        "band": [
            {"text": "C2 2F 레이아웃", "pt": 11, "weight": 700, "row": 0},
            {
                "text": "기준일 2026-12-01 · 설비 시나리오 · 인쇄 2026-12-01 · 1칸 = 00.00 mm",
                "pt": 8,
                "row": 0,
            },
            {
                "text": "PKG 104대 · 반입 전 34대 · 반출/이설 예정 8대 · 미확인 9대",
                "pt": 8,
                "row": 1,
            },
        ],
    }


# C2 층 모듈 설비 둘의 범위(x, top, w, h) — 모듈 셋을 감싼 6 × 4칸.
_C2_MAINS = {"DEMO-TCB-M01": (117.5, 25.5, 6, 4), "DEMO-TCB-M02": (12.5, 31, 6, 4)}


def _near_view(floor: dict[str, Any], key: str, paper: str, min_pt: int) -> dict[str, Any]:
    """C2 모듈 설비 key 둘레를 크게 뽑는 「고른 곳」 범위의 짜기 재료 — 범위는 그 설비 가운데에 두고
    캔버스 안으로 민다(A4 72 × 44칸 · A3 100 × 60칸)."""
    x, top, width, height = _C2_MAINS[key]
    w, h = (72.0, 44.0) if paper == "A4" else (100.0, 60.0)
    view = {
        "x": min(max(x + width / 2 - w / 2, 0.0), 200 - w),
        "top": min(max(top + height / 2 - h / 2, 0.0), 120 - h),
        "w": w,
        "h": h,
    }
    return {
        **floor,
        "view": view,
        "settings": {"paper": paper, "pages": 1, "minPt": min_pt, "margin": 5, "scope": "pick"},
    }


def _badge_boxes(plan: dict[str, Any]) -> list[dict[str, float]]:
    """「!」 · 운영 비가동 표지 동그라미를 감싼 네모(칸) — 상자 위 변에 반쯤 걸쳐 선다."""
    boxes = []
    for badge in plan["badges"].values():
        r = badge["r"]
        for spot in (badge["flag"], badge["offline"]):
            if spot:
                boxes.append({"x": spot["cx"] - r, "y": spot["cy"] - r, "w": 2 * r, "h": 2 * r})
    return boxes


@pytest.mark.parametrize(
    "flagged", [(), ("047", "048", "081", "065", "067")], ids=["c2", "flagged"]
)
@pytest.mark.parametrize(
    ("paper", "pages", "min_pt"),
    [("A3", 1, 7), ("A4", 2, 7), ("A4", 4, 8), ("A4", 1, None)],
    ids=["A3-7pt", "A4-2장-7pt", "A4-4장-8pt", "A4-자동"],
)
def test_zone_tags_cover_no_badge(
    paper: str, pages: int, min_pt: int | None, flagged: tuple[str, ...]
) -> None:
    """영역 꼬리표(흰 불투명 — 표지 위에 그린다)는 「!」 · 운영 비가동 표지를 덮지 않는다 — 표지는
    상자 위 변에 반쯤 걸쳐 줄 사이 틈으로 나온다. 모듈 설비 둘레 줄의 곁 호기에 「!」 를 단 판도
    겹침 0 이다."""
    floor = _c2_floor()
    for unit in floor["units"]:
        if unit["id"].removeprefix("DEMO-TCB-") in flagged:
            unit["flag"] = True
    body = {**floor, "settings": {"paper": paper, "pages": pages, "minPt": min_pt, "margin": 5}}
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["hidden"] == []
    badges = _badge_boxes(plan)
    assert len(badges) == 9 + len(flagged)
    for zone in plan["zones"]:
        tag = {"x": zone["x"], "y": zone["y"], "w": zone["w"], "h": zone["h"]}
        assert sum(_area(tag, badge) for badge in badges) <= 1e-9, zone["label"]
        assert zone["overlap"] <= 1e-9


@pytest.mark.parametrize(
    ("paper", "pages", "min_pt"),
    [("A3", 1, 7), ("A4", 2, 7), ("A4", 4, 8), ("A4", 2, 6), ("A4", 1, None)],
    ids=["A3-7pt", "A4-2장-7pt", "A4-4장-8pt", "A4-2장-6pt", "A4-자동"],
)
def test_zone_tags_cover_no_unit_name_and_stay_at_eight_points(
    paper: str, pages: int, min_pt: int | None
) -> None:
    """영역 꼬리표는 설비명 상자와 겹치지 않는 자리(영역 테 위 · 빈 모서리)에 선다 — 사본 앱 PDF
    에서 꼬리표가 영역 첫 설비명 윗줄을 덮던 판들(7pt 12 ~ 27%, 6pt 24 ~ 34%). 글자는 최소 글자 ·
    설비명 크기와 상관없이 늘 8pt 다(인쇄 물음 보드 답 P3 (나)) — 6pt 판에서도 자리 비키기로
    설비명을 덮지 않는다. 꼬리표는 찍을 범위 안이고 기둥 이름과도 겹치지 않는다."""
    settings = {"paper": paper, "pages": pages, "minPt": min_pt, "margin": 5}
    body = {**_c2_floor(), "settings": settings}
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["hidden"] == []
    names = _name_boxes(plan)
    assert len(plan["zones"]) == 2
    for zone in plan["zones"]:
        tag = {"x": zone["x"], "y": zone["y"], "w": zone["w"], "h": zone["h"]}
        assert sum(_area(tag, box) for box in names) <= 1e-9, zone["label"]
        assert zone["overlap"] <= 1e-9
        assert zone["pt"] == 8
        assert tag["x"] >= -1e-9 and tag["x"] + tag["w"] <= 200 + 1e-9
        assert tag["y"] >= -1e-9 and tag["y"] + tag["h"] <= 120 + 1e-9
    for column in plan["columns"]:
        rect = {
            "x": column["x"] - column["w"] / 2,
            "y": column["y"] - column["h"] / 2,
            "w": column["w"],
            "h": column["h"],
        }
        tags = [{"x": z["x"], "y": z["y"], "w": z["w"], "h": z["h"]} for z in plan["zones"]]
        assert sum(_area(rect, tag) for tag in tags) <= 1e-9, column["label"]


def test_a_covered_zone_tag_lifts_above_the_edge_or_takes_a_free_corner() -> None:
    """덮이지 않은 꼬리표는 고른 정렬의 위 변 안쪽 그대로다. 첫 설비가 위 변 안쪽을 덮으면 화면처럼
    위 변 바로 바깥으로 올리고, 위가 도면 위 끝이라 자리가 없으면 비어 있는 모서리로 간다."""

    def unit(uid: str, x: float, top: float) -> dict[str, Any]:
        return {
            "id": uid,
            "name": f"DEMO-LGR-{uid}",
            "x": x,
            "top": top,
            "w": 6,
            "h": 4,
            "group": None,
            "flag": False,
            "offline": False,
        }

    zone = {"id": "z", "label": "Laser Grooving", "x": 10, "top": 20, "w": 40, "h": 20}
    body = {
        "view": {"x": 0, "top": 0, "w": 160, "h": 100},
        "units": [unit("001", 11, 21)],
        "columns": [],
        "zones": [zone],
        "settings": {"paper": "A3"},
        "band": [],
    }
    (free,) = _run({"plan": [{**body, "units": [unit("001", 30, 30)]}]})["plan"][0]["zones"]
    assert (free["x"], free["y"], free["spot"]) == (10, 20, "top")
    (lifted,) = _run({"plan": [body]})["plan"][0]["zones"]
    assert lifted["spot"] == "above" and lifted["x"] == 10
    assert lifted["y"] + lifted["h"] == pytest.approx(20)
    edge = {**zone, "top": 0}
    (corner,) = _run({"plan": [{**body, "units": [unit("001", 11, 1)], "zones": [edge]}]})["plan"][
        0
    ]["zones"]
    assert corner["overlap"] == 0 and corner["y"] >= 0
    assert corner["spot"] != "top" and corner["spot"] != "above"


def test_a_zone_tag_steps_off_a_badge() -> None:
    """꼬리표는 설비명만이 아니라 「!」 표지도 덮지 않는다 — 흰 불투명 꼬리표 밑에 깔리면 종이에서
    사라진다. 위 변에 붙은 호기의 「!」 가 위 변 바깥으로 나오면 꼬리표는 그 자리도 비킨다."""
    body = {
        "view": {"x": 0, "top": 0, "w": 160, "h": 100},
        "units": [_module("f", "DEMO-PBD-002", 12, 20.1, 6, 4, flag=True)],
        "columns": [],
        "zones": [{"id": "z", "label": "Laser Grooving", "x": 10, "top": 20, "w": 40, "h": 20}],
        "settings": {"paper": "A3"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    (tag,) = plan["zones"]
    (badge,) = _badge_boxes(plan)
    assert badge["y"] < 20
    assert tag["spot"] != "above" and tag["overlap"] == 0
    assert _area({k: tag[k] for k in ("x", "y", "w", "h")}, badge) == 0


def test_a_zone_tag_steps_off_a_column_body_and_its_label() -> None:
    """꼬리표(8pt — 보드 답 P3)는 이름 다음으로 기둥 자리(몸통 · 기둥 이름이 먼저 설 가운데)도
    덮지 않는다 — 반투명 꼬리표가 기둥 네모 아랫단을 덮고 기둥 이름 글상자와 닿던 판(합성 C1 2F
    A4 「Laser Grooving」 ↔ E-01). 위 변 안쪽 자리에 기둥이 서면 꼬리표는 위 변 바깥으로 비키고 기둥
    이름은 제자리(가운데)에 겹침 없이 선다. 기둥이 없으면 위 변 안쪽 그대로다."""
    zone = {"id": "z", "label": "Laser Grooving", "x": 10, "top": 10, "w": 40, "h": 20}
    column = {"id": "c", "label": "E-01", "x": 10.5, "top": 10.25, "w": 1.5, "h": 1.5}
    far = {
        "id": "u",
        "name": "DEMO-PBD-001",
        "x": 70,
        "top": 40,
        "w": 6,
        "h": 4,
        "group": None,
        "flag": False,
        "offline": False,
    }
    body = {
        "view": {"x": 0, "top": 0, "w": 100, "h": 60},
        "units": [far],
        "zones": [zone],
        "settings": {"paper": "A4", "pages": 1, "minPt": 6, "margin": 5},
        "band": [],
    }
    alone, beside = _run({"plan": [{**body, "columns": []}, {**body, "columns": [column]}]})["plan"]
    assert alone["zones"][0]["spot"] == "top"
    (tag,) = beside["zones"]
    assert tag["spot"] == "above" and tag["overlap"] == 0
    rect = {k: tag[k] for k in ("x", "y", "w", "h")}
    body_rect = {"x": 10.5, "y": 10.25, "w": 1.5, "h": 1.5}
    assert _area(rect, body_rect) == 0
    (label,) = beside["columns"]
    assert label["spot"] == "center" and label["overlap"] == 0
    name = {
        "x": label["x"] - label["w"] / 2,
        "y": label["y"] - label["h"] / 2,
        "w": label["w"],
        "h": label["h"],
    }
    assert _area(rect, name) == 0
    assert _area({k: alone["zones"][0][k] for k in ("x", "y", "w", "h")}, body_rect) > 0


def test_a_column_label_stays_centred_when_free_and_steps_aside_when_it_covers_a_name() -> None:
    size = {"w": 2.0, "h": 1.0}
    free = {"id": "c1", "label": "A-01", "x": 50, "top": 50, "w": 1.5, "h": 1.5}
    busy = {"id": "c2", "label": "A-02", "x": 10, "top": 10, "w": 1.5, "h": 1.5}
    # 기둥 c2 가운데에 설비명 상자가 있고 아래쪽도 막혔다 — 위 · 오른쪽 · 왼쪽 가운데 덜 겹치는
    # 곳(위)으로 비킨다.
    blockers = [
        {"x": 9.5, "y": 10.0, "w": 2.5, "h": 1.5},
        {"x": 9.0, "y": 11.5, "w": 3.5, "h": 2.0},
        {"x": 11.6, "y": 10.0, "w": 2.0, "h": 1.5},
        {"x": 7.0, "y": 10.0, "w": 2.5, "h": 1.5},
    ]
    (spots,) = _run({"columns": [[[free, busy], blockers, size]]})["columns"]
    first, second = spots
    assert first["spot"] == "center" and first["overlap"] == 0
    assert (first["x"], first["y"]) == (50.75, 50.75)
    assert second["spot"] == "up"
    assert second["y"] < busy["top"]
    assert second["overlap"] < 1e-9


def test_a_column_label_does_not_land_on_an_earlier_column_label() -> None:
    size = {"w": 3.0, "h": 1.0}
    left = {"id": "c1", "label": "B-01", "x": 10, "top": 10, "w": 1.5, "h": 1.5}
    right = {"id": "c2", "label": "B-02", "x": 11.5, "top": 10, "w": 1.5, "h": 1.5}
    (spots,) = _run({"columns": [[[left, right], [], size]]})["columns"]
    assert spots[0]["spot"] == "center"
    assert spots[1]["spot"] != "center"


def test_column_and_zone_labels_come_from_the_material_not_from_the_screen() -> None:
    body = {
        "view": {"x": 0, "top": 0, "w": 160, "h": 100},
        "units": [],
        "columns": [
            {"id": "c1", "label": "A-01", "x": 40, "top": 40, "w": 1.5, "h": 1.5},
            {"id": "c2", "label": "", "x": 60, "top": 40, "w": 1.5, "h": 1.5},
        ],
        "zones": [
            {
                "id": "z1",
                "label": "3층 B 베이",
                "x": 10,
                "top": 10,
                "w": 40,
                "h": 20,
                "align": "right",
            }
        ],
        "settings": {"paper": "A4", "pages": 1, "minPt": 8},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    # 칸이 없어도 제목 칸은 최소 높이다.
    assert plan["band"]["height"] == 14
    assert [column["label"] for column in plan["columns"]] == ["A-01"]
    assert all(column["pt"] >= 8 for column in plan["columns"])
    (zone,) = plan["zones"]
    assert zone["pt"] >= 8
    assert abs(zone["x"] + zone["w"] - 50) < 1e-9


def test_the_pick_scope_only_weighs_units_inside_the_range() -> None:
    units = _grid_units(20, 16)
    units.append({**units[0], "id": "far", "name": "X", "x": 150, "top": 95, "w": 0.2, "h": 0.2})
    body = {
        "view": {"x": 0, "top": 0, "w": 30, "h": 20},
        "units": units,
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "scope": "pick"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["hidden"] == []
    assert (plan["cols"], plan["rows"]) == (1, 1)
    assert all(label["id"] != "far" for label in plan["units"])
    assert plan["mpu"] > 5
    # 높이로 1칸이 정해진 쪽은 도면을 여백 안 폭의 가운데에 둔다.
    page = plan["pages"][0]
    assert plan["sheet"]["landscape"] is True
    assert page["map"]["w"] < 287 - 1e-6
    assert abs(page["map"]["left"] - (5 + (287 - page["map"]["w"]) / 2)) < 1e-6


def test_the_label_tries_go_one_line_then_two_lines_then_drop_the_prefix() -> None:
    """설비명이 시도할 꼴은 한 줄 → 두 줄 → 공통 앞글자 뗀 한 줄 → 뗀 두 줄 차례다(결정 보드 B3
    권장안 — 임시 기본값)."""
    out = _run(
        {
            "tries": [
                ["DEMO-LGR-001", "DEMO-"],
                ["DEMO-LGR-001", ""],
                ["OTHER-01", "DEMO-"],
            ]
        }
    )["tries"]
    assert out[0] == [
        {"kind": "one", "lines": ["DEMO-LGR-001"]},
        {"kind": "two", "lines": ["DEMO-", "LGR-001"]},
        {"kind": "prefix", "lines": ["LGR-001"]},
        {"kind": "prefix", "lines": ["LGR-", "001"]},
    ]
    assert [t["kind"] for t in out[1]] == ["one", "two"]
    assert [t["kind"] for t in out[2]] == ["one", "two"]


def test_a_flagged_unit_gives_its_badge_room_before_the_letter() -> None:
    """「!」 · 운영 비가동 표지 자리(이름을 그만큼 내림)는 글자 크기를 정할 때 뺀다 — 납작한 상자의
    표지 단 호기는 비운 최소 글자면 작은 글자로 서고, 그보다 크게 적으면 한 장에서는 빠지고 장수를
    늘리면 선다."""
    unit = {
        "id": "u1",
        "name": "LGR-01",
        "x": 10,
        "top": 10,
        "w": 10,
        "h": 2,
        "group": None,
        "flag": True,
        "offline": False,
    }
    plain, small, left_out, wide = (
        _plan([{**unit, "flag": flag}], paper="A4", pages=pages, minPt=letter)
        for flag, pages, letter in [(False, 1, 7), (True, 1, None), (True, 1, 7), (True, 4, 7)]
    )
    assert plain["units"][0]["pt"] >= 7
    assert 3 <= small["units"][0]["pt"] < 7
    assert left_out["hidden"] == ["u1"] and len(left_out["pages"]) == 1
    assert wide["hidden"] == [] and wide["units"][0]["pt"] >= 7


def _em(text: str, weight: int) -> float:
    """러너와 같은 글자 폭 어림(라틴 0.6 em · 한글 1 em, 굵기 700 이상 5% 넓게)."""
    return sum(1.0 if ord(ch) >= 0x1100 else 0.6 for ch in text) * (1.05 if weight >= 700 else 1)


def _area(a: dict[str, float], b: dict[str, float]) -> float:
    w = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
    h = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
    return w * h if w > 0 and h > 0 else 0.0


def _name_boxes(plan: dict[str, Any]) -> list[dict[str, float]]:
    """짜기가 놓은 설비명 상자(칸) — 순수 셈의 이름 자리와 같은 꼴."""
    boxes = []
    for label in plan["units"]:
        size = label["pt"] * 25.4 / 72 / plan["mpu"]
        w = max(_em(line, 600) for line in label["lines"]) * size
        h = len(label["lines"]) * size * 1.18
        boxes.append({"x": label["x"] - w / 2, "y": label["y"] - h / 2, "w": w, "h": h})
    return boxes


def _column_grid(rows: int, cols: int, pitch: float) -> list[dict[str, Any]]:
    """합성 기둥 격자(`A-01` 꼴 이름, 1.2칸 정사각) — 설비 격자와 걸음이 달라 여럿이 설비명 위에
    선다."""
    return [
        {
            "id": f"c{r}-{c}",
            "label": f"{chr(65 + r)}-{c + 1:02d}",
            "x": c * pitch + 0.4,
            "top": r * pitch + 0.4,
            "w": 1.2,
            "h": 1.2,
        }
        for r in range(rows)
        for c in range(cols)
    ]


def test_sidestepping_cuts_column_overlaps_on_a_column_grid() -> None:
    """합성 층(설비 320대) 위 기둥 격자 160개 — 모두 기둥 가운데에 두면 설비명과 겹치는 기둥 이름이
    많고, 비키면 그 수와 겹친 넓이가 크게 준다(다 풀리지는 않는다 — 둘레 후보 넷). 모든 이름은
    찍을 범위 안에 있다."""
    body: dict[str, Any] = {
        "view": {"x": 0, "top": 0, "w": 160, "h": 100},
        "units": _grid_units(20, 16),
        "columns": _column_grid(10, 16, 10.0),
        "zones": [],
        "settings": {"paper": "A3", "pages": 1, "minPt": 7},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    names = _name_boxes(plan)
    centred_hits = 0
    centred_area = 0.0
    for column in body["columns"]:
        spot = next(item for item in plan["columns"] if item["id"] == column["id"])
        rect = {
            "x": column["x"] + column["w"] / 2 - spot["w"] / 2,
            "y": column["top"] + column["h"] / 2 - spot["h"] / 2,
            "w": spot["w"],
            "h": spot["h"],
        }
        area = sum(_area(rect, box) for box in names)
        centred_area += area
        centred_hits += area > 1e-9
    chosen_hits = sum(1 for item in plan["columns"] if item["overlap"] > 1e-9)
    chosen_area = sum(item["overlap"] for item in plan["columns"])
    assert centred_hits > 50
    assert chosen_hits <= centred_hits * 0.6
    assert chosen_area <= centred_area * 0.25
    assert {item["spot"] for item in plan["columns"]} - {"center"}
    for item in plan["columns"]:
        assert item["x"] - item["w"] / 2 >= -1e-9 and item["x"] + item["w"] / 2 <= 160 + 1e-9
        assert item["y"] - item["h"] / 2 >= -1e-9 and item["y"] + item["h"] / 2 <= 100 + 1e-9


def test_a_column_on_a_name_steps_aside_inside_the_plan() -> None:
    """짜기 안에서 기둥 이름은 설비명 상자를 비키는 몫으로 본다 — 설비 가운데 선 기둥은 가운데에
    두지 않고, 가운데보다 덜 겹치는 둘레로 간다(두 줄 이름이 상자를 거의 채워 다 풀리지는
    않는다)."""
    unit = {
        "id": "u1",
        "name": "DEMO-LGR-001",
        "x": 40,
        "top": 40,
        "w": 6,
        "h": 4,
        "group": None,
        "flag": False,
        "offline": False,
    }
    column: dict[str, Any] = {
        "id": "c1",
        "label": "B-07",
        "x": 42.4,
        "top": 41.4,
        "w": 1.2,
        "h": 1.2,
    }
    body = {
        "view": {"x": 0, "top": 0, "w": 160, "h": 100},
        "units": [unit],
        "columns": [column],
        "zones": [],
        "settings": {"paper": "A3"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    (spot,) = plan["columns"]
    assert spot["spot"] != "center"
    (name,) = _name_boxes(plan)
    rect = {
        "x": spot["x"] - spot["w"] / 2,
        "y": spot["y"] - spot["h"] / 2,
        "w": spot["w"],
        "h": spot["h"],
    }
    assert abs(_area(rect, name) - spot["overlap"]) < 1e-9
    centred = {
        "x": column["x"] + column["w"] / 2 - spot["w"] / 2,
        "y": column["top"] + column["h"] / 2 - spot["h"] / 2,
        "w": spot["w"],
        "h": spot["h"],
    }
    assert spot["overlap"] < _area(centred, name) * 0.75


def test_column_labels_at_the_edge_are_pushed_inside_the_print_range() -> None:
    """캔버스 가장자리 기둥의 이름은 가운데여도 종이 끝에서 잘린다 — 범위 안으로 밀어 넣는다(겹침이
    없으면 자리 이름은 그대로 `center`)."""
    size = {"w": 3.0, "h": 1.0}
    bounds = {"x": 0, "top": 0, "w": 50, "h": 30}
    corner = {"id": "c1", "label": "A-01", "x": 0, "top": 0, "w": 1.0, "h": 1.0}
    far = {"id": "c2", "label": "A-02", "x": 49, "top": 29, "w": 1.0, "h": 1.0}
    (spots,) = _run({"columns": [[[corner, far], [], size, bounds]]})["columns"]
    first, second = spots
    assert first["spot"] == "center" and second["spot"] == "center"
    assert (first["x"], first["y"]) == (1.5, 0.5)
    assert (second["x"], second["y"]) == (48.5, 29.5)
    assert first["outside"] == 0 and second["outside"] == 0
    (unbounded,) = _run({"columns": [[[corner], [], size]]})["columns"]
    assert unbounded[0]["x"] == 0.5


def test_mark_captions_at_the_edge_are_pushed_inside_the_print_range() -> None:
    """「출입문」 처럼 도면 끝 요소의 이름표도 기둥 이름처럼 찍을 범위 안으로 민다 — 여백 0 이면
    도면 끝이 종이 끝이다. 기준(start · middle · end)은 그대로이고 x 만 그만큼 옮긴다. 안에 있으면
    그대로, 범위보다 넓으면 범위 가운데다."""
    bounds = {"x": 0, "top": 0, "w": 160, "h": 100}
    cases = [
        [{"x": 0.6, "y": 40, "anchor": "middle"}, 4.0, 1.0, bounds],
        [{"x": 0.5, "y": 40, "anchor": "end"}, 4.0, 1.0, bounds],
        [{"x": 158, "y": 40, "anchor": "start"}, 4.0, 1.0, bounds],
        [{"x": 80, "y": -0.2, "anchor": "middle"}, 4.0, 1.0, bounds],
        [{"x": 80, "y": 40, "anchor": "middle"}, 4.0, 1.0, bounds],
        [{"x": 10, "y": 40, "anchor": "start"}, 200.0, 1.0, bounds],
    ]
    out = _run({"caption": cases})["caption"]
    assert out[0] == {"x": 2.0, "y": 40}
    assert out[1] == {"x": 4.0, "y": 40}
    assert out[2] == {"x": 156.0, "y": 40}
    assert out[3] == {"x": 80, "y": 0.5}
    assert out[4] == {"x": 80, "y": 40}
    assert out[5] == {"x": -20.0, "y": 40}


# 「고른 곳 보기」 화면 범위를 잰 사본 앱 회차(합성 층 160 × 100칸, 무대 1057 × 683px — 전체 보기
# 상자 169.6 × 109.6칸, 둘레 여백 3%)와 같은 재료.
_CANVAS = {"w": 160, "h": 100}
_BASE = {"w": 169.615234375, "h": 109.5999984741211}
_EDGE = 160 * 0.03


def _pick(list_: list[dict[str, float]], base: dict[str, float] = _BASE) -> Any:
    return _run({"pick": [[list_, _CANVAS, base, _EDGE, 8]]})["pick"][0]


def test_the_pick_range_is_the_screen_pick_view_cut_to_the_canvas() -> None:
    """「고른 곳」 범위는 화면 「고른 곳 보기」 와 같다 — 고른 것 + 둘레 3칸이 전체 보기에 맞는
    배율(확대 상한 8배에서 멈춤)로 그 가운데를 보이고, 영역 + 여백 밖으로 나가지 않게 옮긴 뒤
    캔버스 안으로 자른다. 상자 하나(6 × 4칸)는 상한에서 멈춰 전체 보기의 1/8(21.2 × 13.7칸)이고,
    멀리 떨어진 둘은 상한 아래 배율로 둘 다 든다. 고른 것이 없으면 null."""
    one = _pick([{"x": 80, "y": 48.5, "w": 6, "h": 4}])
    assert one["x"] == pytest.approx(83 - _BASE["w"] / 16)
    assert one["top"] == pytest.approx(49.5 - _BASE["h"] / 16)
    assert (one["w"], one["h"]) == (pytest.approx(_BASE["w"] / 8), pytest.approx(_BASE["h"] / 8))
    # 위 왼쪽 끝 — 여백(4.8칸)까지 옮긴 화면 범위를 캔버스로 자른다.
    corner = _pick([{"x": 1, "y": 95, "w": 6, "h": 4}])
    assert (corner["x"], corner["top"]) == (0, 0)
    assert corner["w"] == pytest.approx(_BASE["w"] / 8 - _EDGE)
    assert corner["h"] == pytest.approx(_BASE["h"] / 8 - (_BASE["h"] / 16 - 3))
    far = _pick([{"x": 10, "y": 10, "w": 6, "h": 4}, {"x": 100, "y": 60, "w": 6, "h": 4}])
    z = min(_BASE["w"] / 102, _BASE["h"] / 60)
    assert far["w"] == pytest.approx(_BASE["w"] / z)
    assert far["x"] <= 7 and far["x"] + far["w"] >= 109
    assert far["top"] <= 100 - 67 and far["top"] + far["h"] >= 100 - 7
    assert _pick([]) is None


def test_units_cut_by_the_pick_range_write_their_names_in_the_part_inside() -> None:
    """「고른 곳」 범위 끝에 걸린 곁 호기는 범위 안 몫에 이름을 쓴다(범위 밖은 자름) — 가운데가 범위
    밖이어도 이름이 잘리지 않는다. 범위 안 몫에 안 들지만 온전한 상자면 들었을 호기는 쓰지 않고
    `cut` 으로만 남긴다(범위가 자른 것이라 빠진 설비명 수 `hidden` 에 넣지 않는다)."""

    def unit(uid: str, name: str, x: float, top: float) -> dict[str, Any]:
        return {
            "id": uid,
            "name": name,
            "x": x,
            "top": top,
            "w": 6,
            "h": 4,
            "group": None,
            "flag": False,
            "offline": False,
        }

    view = {"x": 0, "top": 0, "w": 20, "h": 20}
    units = [
        unit("in", "DEMO-PBD-051", 8, 8),
        unit("half", "DEMO-PBD-052", 17, 8),
        unit("low", "DEMO-PBD-044", 8, 18),
        unit("sliver", "DEMO-PBD-053", 19.8, 8),
        {**unit("tiny", "DEMO-WLD-0001", 19.75, 2), "w": 0.5, "h": 0.5},
    ]
    body = {
        "view": view,
        "units": units,
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "scope": "pick"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    boxes = dict(zip([label["id"] for label in plan["units"]], _name_boxes(plan), strict=True))
    assert set(boxes) == {"in", "half", "low"}
    for box in boxes.values():
        assert box["x"] >= -1e-9 and box["x"] + box["w"] <= 20 + 1e-9
        assert box["y"] >= -1e-9 and box["y"] + box["h"] <= 20 + 1e-9
    assert boxes["half"]["x"] >= 17 - 1e-9
    assert boxes["low"]["y"] >= 18 - 1e-9
    assert plan["cut"] == ["sliver", "tiny"]
    assert plan["hidden"] == []
    assert (plan["cols"], plan["rows"]) == (1, 1)


def test_a_name_too_big_for_its_whole_box_is_left_out_even_at_the_pick_range_edge() -> None:
    """최소 글자를 크게 적어 빠진 이름은 「고른 곳」 범위 끝에 걸린 곁 호기라도 빠진 설비명으로
    센다 — 온전한 상자에도 안 들 글자라 범위가 자른 탓이 아니다(세지 않으면 거의 다 보이는 상자가
    까닭 없이 이름 없이 찍힌다). 온전하면 들었을 큰 상자만 `cut` 이다. 덩어리로 나뉜 모듈 설비는
    걸린 덩어리가 있어도 한 번만 센다."""
    edge = _module("edge", "DEMO-PBD-052", 58.2, 8, 6, 4)
    big = _module("big", "DEMO-PBD-053", 62, 20, 24, 16)
    mods = [
        _module(f"m{tail}", f"DEMO-PBD-054{tail}", x, 30, 6, 4, group="DEMO-PBD-054")
        for tail, x in [("A", 20), ("B", 59)]
    ]
    between = _module("between", "DEMO-PBD-055", 40, 30, 6, 4)
    body = {
        "view": {"x": 0, "top": 0, "w": 64, "h": 42},
        "units": [_module("in", "DEMO-PBD-051", 8, 8, 6, 4), edge, big, *mods, between],
        "columns": [],
        "zones": [],
        "band": [],
    }
    typed, auto = _run(
        {
            "plan": [
                {**body, "settings": {"paper": "A4", "pages": 1, "minPt": letter, "scope": "pick"}}
                for letter in (20, None)
            ]
        }
    )["plan"]
    assert typed["units"] == [] and typed["cut"] == ["big"]
    assert sorted(typed["hidden"]) == ["between", "edge", "in", "mA"]
    assert typed["missing"]["n"] == 4
    assert auto["hidden"] == [] and auto["missing"] is None
    assert {"in", "edge", "mA", "between"} <= {label["id"] for label in auto["units"]}


def test_a_unit_over_the_canvas_edge_on_the_whole_floor_is_counted_as_left_out() -> None:
    """층 전체 범위는 캔버스 그대로라 끝에 걸린 호기(받은 자료가 캔버스 밖까지 놓인 때 — 편집기는
    받은 좌표를 캔버스로 자르지 않는다)는 고른 범위가 자른 것이 아니다 — 캔버스 안 몫에 이름이 안
    들면 `cut` 이 아니라 빠진 설비명(`hidden` — 알림창)으로 센다. 이름이 들면 캔버스 안 몫에
    쓴다."""
    units = [
        {
            "id": uid,
            "name": f"DEMO-PBD-{uid}",
            "x": x,
            "top": 8,
            "w": 6,
            "h": 4,
            "group": None,
            "flag": False,
            "offline": False,
        }
        for uid, x in [("051", 8), ("052", 17), ("053", 19.8)]
    ]
    body = {
        "view": {"x": 0, "top": 0, "w": 20, "h": 20},
        "units": units,
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "scope": "floor"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    boxes = dict(zip([label["id"] for label in plan["units"]], _name_boxes(plan), strict=True))
    assert set(boxes) == {"051", "052"}
    assert boxes["052"]["x"] >= 17 - 1e-9 and boxes["052"]["x"] + boxes["052"]["w"] <= 20 + 1e-9
    assert plan["hidden"] == ["053"]
    assert plan["cut"] == []


_FOCUS_DECLS = (
    "const MAX_ZOOM = ",
    "const VIEW_MARGIN = ",
    "const DRAWER_INSET_PX = ",
    "const clamp = ",
    "const W = ",
    "const H = ",
    "const margin = ",
    "const baseBox = ",
    "const viewW = ",
    "const viewH = ",
    "const bbox = ",
    "function trayReserve(",
    "function clampView(",
    "function zoomToBox(",
)
# 옛 「고른 곳 보기」 셈(둘레 3칸 · 배율 → 가운데 → `clampView` 맞춤)을 따로 둔 맞대기 기준 — 편집기
# `zoomToBox` 가 순수 셈을 부르므로 그 함수끼리 견주지 않는다.
_FOCUS_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
%s
let VIEW = true
const FAB = false
const S = { canvas: input.canvas, port: input.port, view: { z: 1, x: 0, top: 0 } }
S.drawerOpen = false
const host = { classList: { contains: (name) => name === 'is-narrow' && S.drawerOpen } }
const trayBox = { hidden: false, getBoundingClientRect: () => ({ width: 300 }) }
const applyView = () => clampView()
%s
const legacy = (box, cap) => {
  const pad = 3
  const base = baseBox()
  S.view.z = clamp(Math.min(base.w / (box.maxR - box.minX + pad * 2),
    base.h / (box.maxT - box.minY + pad * 2)), 1, Math.min(cap, MAX_ZOOM))
  S.view.x = (box.minX + box.maxR) / 2 - viewW() / 2
  S.view.top = H() - (box.minY + box.maxT) / 2 - viewH() / 2
  clampView()
}
const out = input.picks.map(([list, edit, startZ, cap]) => {
  VIEW = !edit
  S.drawerOpen = edit
  const runs = [legacy, zoomToBox].map((go) => {
    S.view = { z: startZ, x: 0, top: 0 }
    go(bbox(list), cap)
    return { z: S.view.z, x: S.view.x, top: S.view.top, w: viewW(), h: viewH() }
  })
  const screen = runs[0]
  const x0 = Math.max(0, screen.x)
  const t0 = Math.max(0, screen.top)
  const cut = {
    x: x0, top: t0,
    w: Math.min(W(), screen.x + screen.w) - x0,
    h: Math.min(H(), screen.top + screen.h) - t0,
  }
  const print = VIEW ? printPickView(list, { w: W(), h: H() }, baseBox(), margin(), MAX_ZOOM) : null
  return { legacy: runs[0], editor: runs[1], cut, print }
})
process.stdout.write(JSON.stringify(out))
"""


def test_the_pick_range_and_the_screen_pick_view_come_from_one_sum() -> None:
    """편집기의 「고른 곳 보기」 · 목록 줄 찾아가기(`zoomToBox` — editor.js 글자 그대로)가 옛
    셈(배율 → 가운데 → `clampView`)과 같은 화면을 보이고, 그 화면을 캔버스로 자른 것이 「고른 곳」
    인쇄 범위다 — 무대 비율(넓적 · 길쭉) · 가운데 · 끝 · 여럿 · 상한 아래 배율 모두. 좁은 배치
    편집에서 서랍이 열린 채 높은 배율에서 목록 줄(300%)로 옮겨도 서랍 몫은 옮긴 뒤 배율로 잰다."""
    decls = "\n".join(_js_decl(head) for head in _FOCUS_DECLS)
    lists = [
        [{"x": 80, "y": 48.5, "w": 6, "h": 4}],
        [{"x": 1, "y": 95, "w": 6, "h": 4}],
        [{"x": 150, "y": 0.5, "w": 9, "h": 3}],
        [{"x": 10, "y": 10, "w": 6, "h": 4}, {"x": 100, "y": 60, "w": 6, "h": 4}],
        [{"x": 0, "y": 0, "w": 160, "h": 100}],
    ]
    picks = [[list_, False, 1, 8] for list_ in lists]
    picks.append([[{"x": 150, "y": 48, "w": 6, "h": 4}], True, 8, 3])
    for port in ({"w": 1057, "h": 683}, {"w": 500, "h": 900}):
        out = run_js_json(
            _FOCUS_RUNNER % (PRINT_JS, decls),
            what="고른 곳 범위 맞대기",
            stdin=json.dumps({"canvas": _CANVAS, "port": port, "picks": picks}),
        )
        for case in out:
            assert case["editor"] == pytest.approx(case["legacy"]), port
            if case["print"] is not None:
                assert case["print"] == pytest.approx(case["cut"]), port


_LEGEND = [
    "DEMO-공정A 12대",
    "DEMO-공정B 33대",
    "DEMO-공정C 7대",
    "DEMO-공정D 21대",
    "DEMO-공정E 5대",
    "DEMO-공정F 9대",
    "그 밖 3대",
    "보관 2대",
    "지연 1대",
    "반입 전 2대",
    "반출/이설 예정 1대",
    "정지 중 3대",
    "운영 비가동 1대",
    "미확인 4대",
]


@pytest.mark.parametrize("pages", [2, 4, 9])
@pytest.mark.parametrize(
    "view", [{"x": 0, "top": 0, "w": 160, "h": 100}, {"x": 0, "top": 0, "w": 100, "h": 160}]
)
def test_a_multi_sheet_title_strip_fits_beside_the_small_map(
    view: dict[str, float], pages: int
) -> None:
    """여러 장이면 제목 칸 오른쪽 끝에 작은 지도가 선다 — 띠 높이는 그 몫을 뺀 폭(그리고 최종 용지
    방향의 폭)으로 잰다. 쪽마다 놓은 글 · 견본 · 지도가 모두 띠 안에 들고 글은 지도 왼쪽까지다."""
    band = [
        {"text": "C1 2F 레이아웃", "pt": 11, "weight": 700, "row": 0},
        {"text": "기준일 2026-12-01", "pt": 8, "row": 0},
        {"text": "가정 배치", "pt": 8, "weight": 700, "row": 0},
        {"text": "설비 시나리오 · 가정 · 증설안 r3 (2026-11-30)", "pt": 8, "row": 0},
        {"text": "인쇄 2026-12-01", "pt": 8, "row": 0},
        {"text": "1칸 = 0.00 mm", "pt": 8, "row": 0},
        {"text": "9/9쪽", "pt": 8, "row": 0},
        *({"text": text, "pt": 8, "row": 1, "swatch": {"look": "fill"}} for text in _LEGEND),
    ]
    tags = ("LGR-", "PBD-", "MNT-", "DCC-", "WBD-")
    units = [
        unit
        for unit in _grid_units(20, 16, prefix="", tags=tags)
        if unit["x"] < view["w"] and unit["top"] < view["h"]
    ]
    body = {
        "view": view,
        "units": units,
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "pages": pages},
        "band": band,
    }
    out = _run({"planBand": [body]})["planBand"][0]
    plan = out["plan"]
    assert len(plan["pages"]) == pages
    strip = plan["band"]
    assert strip["mini"] is not None
    room = plan["sheet"]["h"] - plan["sheet"]["foot"] - strip["top"]
    assert strip["height"] <= room + 1e-6
    for page in out["pages"]:
        mini = page["mini"]
        assert mini["y"] + mini["h"] <= strip["height"] + 1e-6
        sheet = plan["sheet"]
        room_w = sheet["w"] - sheet["left"] - sheet["right"]
        assert abs(mini["x"] + mini["w"] + _mini_inset() - room_w) < 1e-6
        frame = mini["frame"]
        assert (
            mini["x"] - 1e-6 <= frame["x"]
            and frame["x"] + frame["w"] <= mini["x"] + mini["w"] + 1e-6
        )
        for item in page["items"]:
            half = item["pt"] * 25.4 / 72 * 1.35 / 2
            assert item["y"] - half >= 1 - 1e-6
            assert item["y"] + half <= strip["height"] + 1e-6
            assert item["x"] + item["w"] <= strip["text"] + 1e-6
        assert strip["text"] + 4 - _mini_inset() <= mini["x"] + 1e-6


def _mini_lines() -> tuple[float, float]:
    """작은 지도 테 · 이 쪽 자리 테 굵기(mm — 기본값 표)."""
    settings = _run({"settings": [None]})["settings"][0]
    return float(settings["miniLine"]), float(settings["miniFrameLine"])


def _mini_inset() -> float:
    """작은 지도를 띠 오른쪽 끝 안으로 들인 몫 — 지도 테 · 이 쪽 자리 테 가운데 굵은 것의 절반."""
    return max(_mini_lines()) / 2


@pytest.mark.parametrize("pages", [2, 4, 9])
@pytest.mark.parametrize(
    "view", [{"x": 0, "top": 0, "w": 160, "h": 100}, {"x": 0, "top": 0, "w": 100, "h": 160}]
)
def test_the_small_map_frames_stay_inside_the_right_end_of_the_strip(
    view: dict[str, float], pages: int
) -> None:
    """작은 지도가 제목 칸 오른쪽 끝에 딱 붙으면 테 굵기의 바깥 절반이 띠(SVG) 밖이라 잘린다 —
    지도는 테(지도 테 · 이 쪽 자리 테 가운데 굵은 것) 굵기의 절반만큼 안으로 든다. 끝 열 쪽의 이 쪽
    자리 테는 지도 오른쪽 끝에 서므로 그 테까지 띠 안이다. 그리기는 같은 표의 굵기를 쓴다."""
    body = {
        "view": view,
        "units": _grid_units(4, 4),
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "pages": pages},
        "band": [{"text": "C1 2F 레이아웃", "pt": 11, "weight": 700, "row": 0}],
    }
    out = _run({"planBand": [body]})["planBand"][0]
    sheet = out["plan"]["sheet"]
    room_w = sheet["w"] - sheet["left"] - sheet["right"]
    line, frame_line = _mini_lines()
    rights = []
    for page in out["pages"]:
        mini, frame = page["mini"], page["mini"]["frame"]
        assert mini["x"] + mini["w"] + line / 2 <= room_w + 1e-9
        assert frame["x"] + frame["w"] + frame_line / 2 <= room_w + 1e-9
        rights.append(frame["x"] + frame["w"])
    assert abs(max(rights) - (out["pages"][0]["mini"]["x"] + out["pages"][0]["mini"]["w"])) < 1e-6
    editor = (space_layout_editor._ASSETS / "editor.js").read_text(encoding="utf-8")
    assert "'stroke-width': PRINT_SETTINGS.miniLine }" in editor
    assert "'stroke-width': PRINT_SETTINGS.miniFrameLine }" in editor


def test_the_title_material_is_measured_before_the_values_are_known() -> None:
    """짜기에 제목 칸 재료(`title` — 낱말 · 범례 · 값)를 주면 1칸 · 쪽 · 앞글자 자리를 가장 넓은
    값(1칸 `00.00` · 끝 쪽 · 이 층의 공통 앞글자)으로 재어 띠를 잡는다 — 쪽마다 실제 값을 끼운
    칸이 모두 띠 안에 든다. 표본: 두 장으로 나눈 층에서 납작한 상자 하나가 한글 앞글자를 뗀다."""
    words = {
        "title": "C1 2F 레이아웃",
        "asOf": "기준일 {date}",
        "printed": "인쇄 {date}",
        "scale": "1칸 = {mm} mm",
        "page": "{n}/{N}쪽",
        "prefix": "설비명 앞 「{prefix}」 생략",
        "assumption": "가정 배치",
        "scenario": "설비 시나리오 · 운영 · r3",
    }
    units = [
        {
            "id": f"u{k}",
            "name": f"공정가나다-A{k}",
            "x": 5 + k * 14,
            "top": 10,
            "w": 12,
            "h": 4,
            "group": None,
            "flag": False,
            "offline": False,
        }
        for k in range(10)
    ]
    units.append({**units[0], "id": "narrow", "name": "공정가나다-BCD", "top": 50, "w": 2, "h": 3})
    entries = [{"label": text, "look": "fill", "fill": "#AABBCC"} for text in _LEGEND]
    body = {
        "view": {"x": 0, "top": 0, "w": 160, "h": 100},
        "units": units,
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "pages": 2, "minPt": 7},
        "title": {
            "words": words,
            "entries": entries,
            "values": {"asOf": "2026-12-01", "today": "2026-12-01", "assumption": True},
        },
    }
    out = _run({"planBand": [body]})["planBand"][0]
    plan = out["plan"]
    assert len(plan["pages"]) == 2 and plan["prefix"] == "공정가나다-"
    for k, page in enumerate(out["pages"]):
        texts = [item["text"] for item in page["items"]]
        assert f"{k + 1}/{len(plan['pages'])}쪽" in texts
        assert "설비명 앞 「공정가나다-」 생략" in texts
        for item in page["items"]:
            assert item["y"] + item["pt"] * 25.4 / 72 * 1.35 / 2 <= plan["band"]["height"] + 1e-6


# ------------------------------------------------------------------------------- 제목 칸 · 색 ·
# 서식


def test_the_title_strip_wraps_and_starts_the_legend_on_its_own_line() -> None:
    cells = [
        {"text": "C1 2F 레이아웃", "pt": 11, "weight": 700, "row": 0},
        {"text": "기준일 2026-12-01", "pt": 8, "row": 0},
        {"text": "PKG 5대", "pt": 8, "row": 1, "swatch": {"look": "fill"}},
        {"text": "반입 전 2대", "pt": 8, "row": 1, "swatch": {"look": "pre"}},
    ]
    wide, narrow = _run({"band": [[cells, 400], [cells, 30]]})["band"]
    assert [item["line"] for item in wide["items"]][:2] == [0, 0]
    assert wide["items"][2]["line"] > 0 and wide["items"][2]["x"] == 0
    assert wide["items"][3]["line"] == wide["items"][2]["line"]
    assert narrow["height"] > wide["height"]


def test_title_cells_only_fill_python_words_and_skip_screen_only_marks() -> None:
    """제목 칸 글은 파이썬 낱말(`print.words`)의 `{…}` 자리에 값만 끼운 것이다(React 결정 4) — 빈
    값 칸은 싣지 않고, 쪽 글은 여러 장일 때만, 가정 배치는 굵게. 범례 칸은 화면 범례 글 그대로이되
    종이에 없는 표지(필요 단축 배지의 임박 테)는 뺀다."""
    words = {
        "title": "C1 2F 레이아웃",
        "asOf": "기준일 {date}",
        "printed": "인쇄 {date}",
        "scale": "1칸 = {mm} mm",
        "page": "{n}/{N}쪽",
        "prefix": "설비명 앞 「{prefix}」 생략",
        "assumption": "가정 배치",
        "scenario": "설비 시나리오 · 운영 · r3",
    }
    entries = [
        {"label": "S 2대", "look": "fill", "fill": "#E6D4B3"},
        {"label": "임박 테", "look": "imminent", "fill": "#E6D4B3"},
        {"label": "흐림 = 단축 없음", "look": "dim", "fill": "#D9D9D9"},
        {"label": "반입 전 1대", "look": "pre", "fill": ""},
    ]
    full = {
        "asOf": "2026-12-01",
        "today": "2026-12-02",
        "mm": "2.44",
        "page": 2,
        "pages": 3,
        "prefix": "DEMO-",
        "assumption": True,
    }
    bare = {"asOf": "", "today": "", "mm": "2.44", "page": 1, "pages": 1, "prefix": ""}
    one, two = _run({"title": [[words, full, entries], [words, bare, entries]]})["title"]
    head = [cell["text"] for cell in one if cell["row"] == 0]
    assert head == [
        "C1 2F 레이아웃",
        "기준일 2026-12-01",
        "가정 배치",
        "설비 시나리오 · 운영 · r3",
        "인쇄 2026-12-02",
        "1칸 = 2.44 mm",
        "2/3쪽",
        "설비명 앞 「DEMO-」 생략",
    ]
    strong = next(cell for cell in one if cell["text"] == "가정 배치")
    assert strong["weight"] == 700 and strong["strong"] is True
    assert one[0]["pt"] == 11 and all(cell["pt"] == 8 for cell in one[1:])
    legend = [(cell["text"], cell["swatch"]["look"]) for cell in one if cell["row"] == 1]
    assert legend == [("S 2대", "fill"), ("흐림 = 단축 없음", "dim"), ("반입 전 1대", "pre")]
    assert [cell["text"] for cell in two if cell["row"] == 0] == [
        "C1 2F 레이아웃",
        "설비 시나리오 · 운영 · r3",
        "1칸 = 2.44 mm",
    ]


def test_recolor_maps_dark_group_colours_to_light_ones_in_both_spellings() -> None:
    table = {"#112233": "#AABBCC"}
    out = _run(
        {
            "recolor": [
                ["#112233", table],
                ["rgb(17, 34, 51)", table],
                ["#445566", table],
                ["var(--sle-unit-default-fill)", table],
                ["#112233", {}],
                ["", table],
            ]
        }
    )["recolor"]
    assert out == [
        "#AABBCC",
        "#AABBCC",
        "#445566",
        "var(--sle-unit-default-fill)",
        "#112233",
        "",
    ]


def test_words_fill_their_places_and_leave_unknown_places() -> None:
    out = _run(
        {
            "words": [
                ["기준일 {date}", {"date": "2026-12-01"}],
                ["{n}/{N}쪽", {"n": 2, "N": 4}],
                ["1칸 = {mm} mm · {x}", {"mm": "2.63"}],
            ]
        }
    )["words"]
    assert out == ["기준일 2026-12-01", "2/4쪽", "1칸 = 2.63 mm · {x}"]


def test_mark_captions_never_go_below_the_minimum() -> None:
    out = _run({"markPt": [[None, 7], [9, 7], [24, 7], [11, 8]]})["markPt"]
    assert out == [8, 7, 18, 8.5]


def test_the_print_document_owns_its_page_size_and_a_zero_page_margin() -> None:
    (css,) = _run({"css": [{"w": 420, "h": 297, "landscape": True}]})["css"]
    assert "@page { size: 420mm 297mm; margin: 0; }" in css
    assert "print-color-adjust: exact" in css
    assert "break-after: page" in css


def test_the_sheet_follows_the_printed_page_instead_of_a_length_in_mm() -> None:
    """쪽 칸(`.lp-sheet`)은 mm 가 아니라 인쇄 쪽의 100% 다 — 브라우저가 문서를 줄이거나 용지가
    어긋나 1mm 가 종이의 1mm 로 찍히지 않아도 쪽 칸이 종이 왼쪽 위에 작게 남지 않는다. 높이 100% 가
    서려면 뿌리(html · body · `.lp-root`)도 100% 여야 한다. mm 는 용지 크기(`@page`)에만 쓴다."""
    (css,) = _run({"css": [{"w": 297, "h": 210, "landscape": True}]})["css"]
    rules = dict(re.findall(r"^([^{}\n]+?) \{ ([^{}]*) \}$", css, re.M))
    assert "width: 100%; height: 100%;" in rules[".lp-sheet"]
    assert rules["html, body, .lp-root"] == "width: 100%; height: 100%;"
    assert [name for name, body in rules.items() if "mm" in body] == ["@page"]


@pytest.mark.parametrize(("paper", "stamp"), [("A4", 10), ("A3", 14)])
@pytest.mark.parametrize("margin", [5, 0])
@pytest.mark.parametrize(
    ("view", "pages", "sheets"),
    [
        ((160, 100), 1, "한 장"),
        ((70, 100), 1, "한 장"),
        ((420, 120), 2, "옆으로"),
        ((200, 300), 2, "위아래로"),
        ((160, 100), 4, "두 방향"),
    ],
)
def test_drawing_and_title_strip_use_all_the_room_beside_the_short_edge_on_every_sheet(
    view: tuple[int, int], pages: int, sheets: str, margin: int, paper: str, stamp: int
) -> None:
    """도면 · 제목 칸 자리(`printPlace`)는 쪽에 견준 %이고, 쪽마다 도면이 가로나 세로 한쪽을 여백
    안에서 다 쓴다(한 장 · 옆으로 나눔 · 위아래로 나눔 · 두 방향). 용지의 짧은 변(A4
    10mm · A3 14mm — 세로 쪽은 아래, 가로 쪽은 양옆)에는 여백을 「표기 자리만」(0)으로 골라도 도면도
    제목 칸도 들어가지 않는다 — 나머지 변은 고른 여백 그대로다."""
    body = {
        "view": {"x": 0, "top": 0, "w": view[0], "h": view[1]},
        "units": _grid_units(8, 8, prefix="", tags=("LGR-", "WGR-", "PBD-")),
        "columns": [],
        "zones": [],
        "settings": {"paper": paper, "pages": pages, "margin": margin},
        "band": [{"text": "C1 2F 레이아웃", "pt": 11, "weight": 700, "row": 0}],
    }
    (plan,) = _run({"plan": [body]})["plan"]
    assert (plan["cols"] > 1, plan["rows"] > 1) == {
        "한 장": (False, False),
        "옆으로": (True, False),
        "위아래로": (False, True),
        "두 방향": (True, True),
    }[sheets]
    assert len(plan["pages"]) == pages
    sheet = plan["sheet"]
    assert plan["margin"] == margin
    side, foot = (stamp, margin) if sheet["landscape"] else (margin, stamp)
    assert (sheet["left"], sheet["right"], sheet["foot"]) == (side, side, foot)
    # 제목 칸은 도면 바로 아래에서 시작해 아래 여백 위에서 끝난다.
    strip = plan["band"]
    assert strip["top"] + strip["height"] <= sheet["h"] - foot + 1e-6
    assert strip["text"] <= sheet["w"] - 2 * side + 1e-6
    for page in plan["pages"]:
        assert page["map"]["top"] + page["map"]["h"] <= strip["top"] + 1e-9
    for text, box in zip(
        _run({"place": [[sheet, page["map"]] for page in plan["pages"]]})["place"],
        [page["map"] for page in plan["pages"]],
        strict=True,
    ):
        parts = dict(part.split(":") for part in text.split(";"))
        assert list(parts) == ["left", "top", "width", "height"]
        assert all(value.endswith("%") for value in parts.values())
        left, top, width, height = (float(value[:-1]) for value in parts.values())
        assert width * sheet["w"] / 100 == pytest.approx(box["w"], abs=1e-3)
        assert height * sheet["h"] / 100 == pytest.approx(box["h"], abs=1e-3)
        assert left >= 100 * side / sheet["w"] - 1e-3
        assert left + width <= 100 - 100 * side / sheet["w"] + 1e-3
        assert top == pytest.approx(100 * margin / sheet["h"], abs=1e-3)
        wide = width == pytest.approx(100 - 200 * side / sheet["w"], abs=1e-2)
        room = 100 * (sheet["h"] - margin - foot - strip["height"]) / sheet["h"]
        assert wide or height == pytest.approx(room, abs=1e-2)


# ------------------------------------------------------------------- 모듈로 나뉜 설비 — 한 객체


def _need(box_w: float, box_h: float, lines: list[str], pt: float) -> float:
    """줄들이 pt 로 상자(칸) 안에 서려면 1칸이 몇 mm 여야 하나 — 순수 셈 `printLabelPt` 를 거꾸로 푼
    꼴(표지 몫 없음)."""
    mm = 25.4 / 72
    wide = max(_em(line, 600) for line in lines)
    return max(wide * pt * mm / (box_w * 0.92), len(lines) * 1.18 * pt * mm / 0.86 / box_h)


@pytest.mark.parametrize("near", [None, "DEMO-TCB-M01", "DEMO-TCB-M02"], ids=["층", "M01", "M02"])
@pytest.mark.parametrize(
    ("paper", "min_pt"), [("A4", 6), ("A4", 8), ("A3", 7)], ids=["A4-6pt", "A4-8pt", "A3-7pt"]
)
def test_every_print_draws_each_moduled_unit_as_one_main_unit(
    paper: str, min_pt: int, near: str | None
) -> None:
    """모듈로 나뉜 설비는 층 전체든 크게 뽑는 「고른 곳」 이든 Main 설비 한 객체로 그린다(2026-12-15
    요청 — 12-02 에는 크게 뽑을 때 모듈을 나눠 그렸다) — 모듈을 감싼 상자 하나에 Main 설비명을 최소
    글자 이상으로 쓰고, 모듈 이름 · 끝 글자가 없다. 「고른 곳」 의 1칸은 모듈 끝 글자와 Main 설비명
    한 줄이 모두 들 만큼 크다(옛 문턱 위). 모듈의 「!」 는 한 객체에 서고, 그 몫만큼 이름 자리를
    내린다."""
    floor = _c2_floor()
    for unit in floor["units"]:
        if unit["id"] == "DEMO-TCB-M01C":
            unit["flag"] = True
    body = (
        _near_view(floor, near, paper, min_pt)
        if near
        else {
            **floor,
            "settings": {
                **{"paper": paper, "minPt": min_pt, "margin": 5},
                "pages": 4 if paper == "A4" else 1,
            },
        }
    )
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["hidden"] == [] and plan["missing"] is None
    merged = {unit["name"]: unit for unit in plan["merged"]}
    assert sorted(merged) == ([near] if near else sorted(_C2_MAINS))
    labels = {label["id"]: label for label in plan["units"]}
    for key, unit in merged.items():
        assert unit["lead"] == f"{key}A" and unit["ids"] == [f"{key}{t}" for t in "ABC"]
        assert f"{key}B" not in labels and f"{key}C" not in labels
        lead = labels[unit["lead"]]
        assert "".join(lead["lines"]).endswith(key.removeprefix("DEMO-TCB-"))
        assert lead["pt"] >= min_pt
        assert (unit["x"], unit["top"], unit["w"], unit["h"]) == _C2_MAINS[key]
        if near:
            assert _need(2, 2, ["A"], min_pt) <= plan["mpu"]
            assert _need(6, 4, [key], min_pt) <= plan["mpu"]
    assert not [label for label in plan["units"] if label["lines"] in (["A"], ["B"], ["C"])]
    # 설비명 밀림 0 — 모든 이름이 제 상자(한 객체는 모듈을 감싼 범위) 안, 표지 몫 아래.
    boxes = {unit["id"]: unit for unit in floor["units"] if not unit["group"]} | {
        unit["lead"]: {k: unit[k] for k in ("x", "top", "w", "h")} for unit in plan["merged"]
    }
    for label, name in zip(plan["units"], _name_boxes(plan), strict=True):
        own = boxes[label["id"]]
        assert name["x"] >= own["x"] - 1e-9 and name["x"] + name["w"] <= own["x"] + own["w"] + 1e-9
        assert name["y"] >= own["top"] - 1e-9
        assert name["y"] + name["h"] <= own["top"] + own["h"] + 1e-9
    if near != "DEMO-TCB-M02":
        # 모듈 「!」 는 한 객체(첫 모듈 이름)에 서고 모듈 자리에는 없다.
        assert plan["badges"]["DEMO-TCB-M01A"]["flag"] is not None
        assert "DEMO-TCB-M01C" not in plan["badges"]
        reserve = 1.1 / plan["mpu"]
        m01 = labels["DEMO-TCB-M01A"]
        assert m01["y"] == pytest.approx(25.5 + reserve + (4 - reserve) / 2)


def test_narrow_module_cells_still_print_one_main_name() -> None:
    """이름 자리는 모듈 칸이 아니라 Main 설비 한 객체의 상자다 — 모듈 칸이 좁아(0.5칸) 그 칸에는
    최소 글자가 들지 않아도 Main 설비명은 빠지지 않는다."""
    units = _grid_units(8, 6)
    mods = [
        {
            "id": f"m{k}",
            "name": f"DEMO-PBD-001{tail}",
            "x": 70 + 0.5 * k,
            "top": 40,
            "w": 0.5,
            "h": 4,
            "group": "DEMO-PBD-001",
            "flag": False,
            "offline": False,
        }
        for k, tail in enumerate("ABCDEFGHIJKL")
    ]
    body = {
        "view": {"x": 0, "top": 0, "w": 100, "h": 60},
        "units": [*units, *mods],
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "pages": 1, "minPt": 8, "scope": "floor"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    assert _need(0.5, 4, ["A"], 8) > plan["mpu"]
    assert [unit["name"] for unit in plan["merged"]] == ["DEMO-PBD-001"]
    assert plan["hidden"] == []
    assert [label["id"] for label in plan["units"] if label["id"].startswith("m")] == ["m0"]


def test_a_merged_bundle_that_never_fits_is_one_left_out_main_name() -> None:
    """한 객체로도 최소 글자에 들지 않는 설비는 Main 설비명 하나로 빠진다 — 알림
    수 · 제목 칸 이름은 모듈 수가 아니라 Main 설비 하나다."""
    units = _grid_units(4, 3)
    mods = [
        {
            "id": f"m{k}",
            "name": f"DEMO-PBD-009{tail}",
            "x": 60 + 0.25 * k,
            "top": 40,
            "w": 0.25,
            "h": 0.3,
            "group": "DEMO-PBD-009",
            "flag": False,
            "offline": False,
        }
        for k, tail in enumerate("AB")
    ]
    body = {
        "view": {"x": 0, "top": 0, "w": 100, "h": 60},
        "units": [*units, *mods],
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "scope": "floor"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["hidden"] == ["m0"]
    assert plan["missing"] == {"n": 1, "names": ["DEMO-PBD-009"], "more": 0}
    assert [unit["name"] for unit in plan["merged"]] == ["DEMO-PBD-009"]


# ------------------------------------------------------- 한 객체 묶음의 상자 꼴 — 가장 무거운 상태

# 섞인 묶음 견본 — C2 묶음 M02 모듈 A · B · C 의 상태 class(보기 화면 `paintUnit`)와 한 객체
# 상자에 달 꼴. 첫 모듈 A 는 늘 가벼운 쪽이다 — 첫 모듈 꼴로 되돌린 변이가 같은 답을 내지 않게.
MIXED_LOOKS: dict[str, tuple[dict[str, list[str]], list[str]]] = {
    "보통+정지": ({"A": [], "B": ["is-stopped"], "C": []}, ["is-stopped"]),
    "보통+반입 전": ({"A": [], "B": [], "C": ["is-pre"]}, ["is-pre"]),
    "반출+반입 전": ({"A": ["is-pre"], "B": ["is-exitplan"], "C": ["is-pre"]}, ["is-exitplan"]),
    "모두 보통": ({"A": [], "B": [], "C": []}, []),
    "보통+반출 · 정지+반입 전": (
        {"A": [], "B": ["is-exitplan", "is-stopped"], "C": ["is-pre"]},
        ["is-exitplan", "is-stopped"],
    ),
    "반출+정지(다른 모듈)": (
        {"A": [], "B": ["is-exitplan"], "C": ["is-stopped"]},
        ["is-exitplan", "is-stopped"],
    ),
}


def _mixed_floor(looks: dict[str, list[str]]) -> dict[str, Any]:
    """층 전체 A4 두 장 6pt — M02 모듈에 looks 를 달고 M01 은 모두 보통. M02 B 에는
    「!」 · 운영 비가동도 단다(표지 합치기는 상자 꼴과 따로다)."""
    floor = _c2_floor()
    for unit in floor["units"]:
        unit["looks"] = []
        if unit["group"] == "DEMO-TCB-M02":
            tail = unit["id"].removeprefix("DEMO-TCB-M02")
            unit["looks"] = looks[tail]
            unit["flag"] = unit["offline"] = tail == "B"
    return {**floor, "settings": {"paper": "A4", "pages": 2, "minPt": 6, "margin": 5}}


def test_the_bundle_look_order_is_one_table_of_screen_state_classes() -> None:
    """차례는 표 한 곳(`PRINT_BUNDLE_LOOKS` — 2026-12-02 배포 점검 보드 답 D2 (다) 「반출 · 정지 >
    반입 전 > 보통」)이고, 꼴 이름은 보기 화면 호기의 상태 class 그대로다 — `paintUnit` 이 달고
    CSS 가 테 · 빗금으로 그리는 이름."""
    (table,) = _run({"bundleLooks": [None]})["bundleLooks"]
    assert table == [["is-exitplan", "is-stopped"], ["is-pre"]]
    editor = (space_layout_editor._ASSETS / "editor.js").read_text(encoding="utf-8")
    css = (space_layout_editor._ASSETS / "editor.css").read_text(encoding="utf-8")
    for look in (name for tier in table for name in tier):
        assert f"group.classList.toggle('{look}', " in editor, look
        assert f".sle.is-view .sle-unit.{look} .sle-" in css, look


def test_the_heaviest_tier_wins_and_its_looks_overlap_like_one_module_box() -> None:
    """모듈 하나라도 앞 칸 꼴이면 그 칸 꼴만 단다 — 반출 · 정지가 있으면 반입 전 점선은 없고, 반출
    노란 테와 정지 빗금은 다른 모듈 것이어도 한 모듈 상자처럼 겹친다. 꼴이 없는 모듈(옛 재료 —
    `looks` 칸 없음)은 보통이다."""
    cases = [
        [{"looks": []}, {"looks": ["is-pre"]}],
        [{"looks": ["is-pre"]}, {"looks": ["is-stopped"]}],
        [{"looks": ["is-exitplan"]}, {"looks": ["is-pre"]}, {"looks": ["is-stopped"]}],
        [{"looks": ["is-pre", "is-stopped"]}],
        [{}, {"looks": []}],
    ]
    out = _run({"bundleLook": cases})["bundleLook"]
    assert out == [["is-pre"], ["is-stopped"], ["is-exitplan", "is-stopped"], ["is-stopped"], []]


@pytest.mark.parametrize("sample", list(MIXED_LOOKS))
def test_a_mixed_bundle_drawn_as_one_object_takes_the_heaviest_module_look(sample: str) -> None:
    """한 객체로 그리는 모듈 설비의 상자 꼴은 모듈 가운데 가장 무거운 상태다(배포 점검 보드
    답 D2 (다)) — 첫 모듈 꼴이 아니다. 이름 · 표지 자리 · 1칸 · 쪽은 모두 보통인 묶음과 같다(꼴은
    그리기만 바꾼다). 모두 보통인 묶음 M01 은 꼴이 없다."""
    looks, want = MIXED_LOOKS[sample]
    plan = _run({"plan": [_mixed_floor(looks)]})["plan"][0]
    plain = _run({"plan": [_mixed_floor(MIXED_LOOKS["모두 보통"][0])]})["plan"][0]
    merged = {unit["name"]: unit for unit in plan["merged"]}
    assert merged["DEMO-TCB-M02"]["look"] == want
    assert merged["DEMO-TCB-M01"]["look"] == []
    assert merged["DEMO-TCB-M02"]["lead"] == "DEMO-TCB-M02A"
    for bundle in plan["merged"]:
        bundle.pop("look")
    for bundle in plain["merged"]:
        bundle.pop("look")
    assert plan == plain
    assert plan["badges"]["DEMO-TCB-M02A"]["flag"] is not None
    assert plan["badges"]["DEMO-TCB-M02A"]["offline"] is not None


def test_drawing_a_mixed_bundle_from_its_first_module_again_fails_the_samples() -> None:
    """변이 — 상자 꼴을 옛 꼴(첫 모듈 것)로 되돌리면 섞인 견본은 모두 떨어지고 모두 보통만 남는다.
    위 견본이 첫 모듈 꼴과 가장 무거운 꼴을 가른다는 뜻이다."""
    start = PRINT_JS.index("function printBundleLook(mods) {")
    body = PRINT_JS[start : PRINT_JS.index("\n}\n", start) + 3]
    assert PRINT_JS.count(body) == 1
    mutant = PRINT_JS.replace(
        body, "function printBundleLook(mods) {\n  return [...((mods[0] || {}).looks || [])]\n}\n"
    )
    names = list(MIXED_LOOKS)
    plans = _run({"plan": [_mixed_floor(MIXED_LOOKS[name][0]) for name in names]}, mutant)["plan"]
    for name, plan in zip(names, plans, strict=True):
        look = next(b["look"] for b in plan["merged"] if b["name"] == "DEMO-TCB-M02")
        assert (look == MIXED_LOOKS[name][1]) == (name == "모두 보통"), name


# ---------------------------------------------------------------------------- 빠진 설비명 — 제목 칸


def _missing_body(edges: int) -> dict[str, Any]:
    """층 전체 A4 — 합성 격자 8 × 6 과 캔버스 오른쪽 끝(100칸)에 반쯤 걸친 호기 edges 대(이름이
    캔버스 안 몫에 들지 않아 빠짐). 제목 칸은 파이썬 낱말(`PRINT_WORDS`) 그대로."""
    units = _grid_units(8, 6)
    for k in range(edges):
        units.append(
            {
                **units[0],
                "id": f"edge{k}",
                "name": f"DEMO-LGR-9{k:02d}",
                "x": 98.5,
                "top": 2 + 6 * k,
            }
        )
    words = {**space_layout_editor.PRINT_WORDS, "title": "C1 2F 레이아웃", "scenario": ""}
    entries = [{"label": text, "look": "fill", "fill": "#AABBCC"} for text in _LEGEND]
    return {
        "view": {"x": 0, "top": 0, "w": 100, "h": 60},
        "units": units,
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "pages": 1, "minPt": 6, "scope": "floor"},
        "title": {
            "words": words,
            "entries": entries,
            "values": {"asOf": "2026-12-01", "today": "2026-12-02", "assumption": False},
        },
    }


def test_a_left_out_name_is_written_in_the_title_strip_on_the_same_single_sheet() -> None:
    """빠진 설비명은 알림창만이 아니라 종이 제목 칸에도 적는다 — 「이름 빠짐 1 — DEMO-LGR-900」
    (인쇄 물음 보드 답 P4 (다)). 장수 · 1칸 · 띠 높이는 빠진 호기가 없을 때와 같다(1장 그대로 —
    띠의 남는 자리에 든다). 칸은 굵게, 띠 안에 든다."""
    without = _run({"planBand": [_missing_body(0)]})["planBand"][0]
    out = _run({"planBand": [_missing_body(1)]})["planBand"][0]
    plan = out["plan"]
    assert plan["hidden"] == ["edge0"] and len(plan["pages"]) == 1
    assert plan["missing"] == {"n": 1, "names": ["DEMO-LGR-900"], "more": 0}
    assert plan["mpu"] == pytest.approx(without["plan"]["mpu"])
    assert plan["band"]["height"] == pytest.approx(without["plan"]["band"]["height"])
    (page,) = out["pages"]
    (cell,) = [item for item in page["items"] if item["text"].startswith("이름 빠짐")]
    assert cell["text"] == "이름 빠짐 1 — DEMO-LGR-900"
    assert cell["weight"] == 700 and cell["strong"] is True and cell["row"] == 0
    for item in page["items"]:
        assert item["y"] + item["pt"] * 25.4 / 72 * 1.35 / 2 <= plan["band"]["height"] + 1e-6
        assert item["x"] + item["w"] <= plan["band"]["text"] + 1e-6
    assert without["plan"]["missing"] is None
    assert not [i for i in without["pages"][0]["items"] if i["text"].startswith("이름 빠짐")]


def test_many_left_out_names_list_the_first_three_and_count_the_rest() -> None:
    """빠진 설비명이 많으면 앞 세 개(`missingMax`)와 「외 n」 — 칸은 띠 안에 든다."""
    body = _missing_body(5)
    body["settings"].update({"paper": "A3", "minPt": 7})
    out = _run({"planBand": [body]})["planBand"][0]
    plan = out["plan"]
    assert plan["hidden"] == [f"edge{k}" for k in range(5)]
    assert plan["missing"] == {
        "n": 5,
        "names": ["DEMO-LGR-900", "DEMO-LGR-901", "DEMO-LGR-902"],
        "more": 2,
    }
    texts = [item["text"] for item in out["pages"][0]["items"]]
    assert "이름 빠짐 5 — DEMO-LGR-900 · DEMO-LGR-901 · DEMO-LGR-902 외 2" in texts
    for item in out["pages"][0]["items"]:
        assert item["y"] + item["pt"] * 25.4 / 72 * 1.35 / 2 <= plan["band"]["height"] + 1e-6


def test_missing_name_cells_fill_python_words_and_drop_the_printed_prefix() -> None:
    """「이름 빠짐」 칸 글은 파이썬 낱말(`missing` · `missingMore`)의 자리에 값만 끼운 것이다(React
    결정 4) — 종이가 공통 앞글자를 떼었으면 빠진 이름도 뗀다(「PBD-014」). 칸은 첫 줄 끝(뗀 앞글자
    칸 뒤, 범례 앞)이다."""
    words = dict(space_layout_editor.PRINT_WORDS)
    assert "{n}" in words["missing"] and "{names}" in words["missing"]
    assert "{names}" in words["missingMore"] and "{n}" in words["missingMore"]
    one, many, nothing = _run(
        {
            "missing": [
                [["DEMO-PBD-014"], "DEMO-", 3],
                [["A1", "B2", "C3", "D4"], "", 3],
                [[], "", 3],
            ]
        }
    )["missing"]
    assert one == {"n": 1, "names": ["PBD-014"], "more": 0}
    assert many == {"n": 4, "names": ["A1", "B2", "C3"], "more": 1}
    assert nothing == {"n": 0, "names": [], "more": 0}
    values = {"mm": "1.79", "pages": 1, "prefix": "DEMO-"}
    entries = [{"label": "PKG 5대", "look": "fill", "fill": "#AABBCC"}]
    first, second, empty = _run(
        {
            "title": [
                [words, {**values, "missing": one}, entries],
                [words, {**values, "missing": many}, entries],
                [words, {**values, "missing": nothing}, entries],
            ]
        }
    )["title"]
    texts = [cell["text"] for cell in first]
    assert texts[-2:] == ["이름 빠짐 1 — PBD-014", "PKG 5대"]
    assert texts[-3] == "설비명 앞 「DEMO-」 생략"
    assert [cell["text"] for cell in second][-2] == "이름 빠짐 4 — A1 · B2 · C3 외 1"
    assert not [cell for cell in empty if cell["text"].startswith("이름 빠짐")]


@pytest.mark.parametrize(
    ("edges", "legend", "scenario", "outcome"),
    [
        (5, 60, "가" * 55, "fewer"),
        (3, 40, "설비 시나리오 · 가정 · 증설안 r3 (2026-11-30) " * 3, "taller"),
    ],
    ids=["fewer-names", "taller-strip"],
)
def test_the_missing_cell_fits_the_strip_with_fewer_names_or_one_more_line(
    edges: int, legend: int, scenario: str, outcome: str
) -> None:
    """띠의 남는 자리가 모자라면 이름 수를 줄여 「외 n」 으로 넣고(적어도 하나), 하나도 안 들면 그
    칸을 넣어 띠를 다시 재 한 번 더 짠다 — 어느 쪽이든 칸은 띠 안에 들고 A3 한 장은 그대로다.
    표본: 범례 칸이 많고 설비 시나리오 글이 긴 A3 층 전체."""
    body = _missing_body(edges)
    body["settings"].update({"paper": "A3", "minPt": 7})
    body["title"]["entries"] = [
        {"label": f"{_LEGEND[k % len(_LEGEND)]} {k}", "look": "fill", "fill": "#AABBCC"}
        for k in range(legend)
    ]
    body["title"]["words"] = {**body["title"]["words"], "scenario": scenario}
    alone = {**body, "units": [u for u in body["units"] if not u["id"].startswith("edge")]}
    out, base = _run({"planBand": [body, alone]})["planBand"]
    plan = out["plan"]
    assert len(plan["pages"]) == len(base["plan"]["pages"]) == 1
    assert plan["missing"]["n"] == edges
    if outcome == "fewer":
        assert plan["missing"]["names"] == ["DEMO-LGR-900"] and plan["missing"]["more"] == edges - 1
        assert plan["band"]["height"] == pytest.approx(base["plan"]["band"]["height"])
    else:
        assert plan["band"]["height"] > base["plan"]["band"]["height"] + 1
    texts = [item["text"] for item in out["pages"][0]["items"]]
    assert [text for text in texts if text.startswith(f"이름 빠짐 {edges} — DEMO-LGR-900")]
    for item in out["pages"][0]["items"]:
        assert item["y"] + item["pt"] * 25.4 / 72 * 1.35 / 2 <= plan["band"]["height"] + 1e-6


def test_the_title_strip_says_the_values_are_made_up_next_to_the_dates() -> None:
    """색 기준 「설비 상태」 · 「효율 차이」 — 종이는 화면 밖에서 혼자 돌아다니므로 제목 줄에
    「가상 데이터」 를 굵게 적고 짧은 줄(지은 시각 · 견준 무리)을 그 뒤에 둔다. 새 기준이 아니면
    칸이 지금과 글자까지 같고, 실제 원천이 붙으면(표지 글이 빈 글) 표지만 걷힌다. 판정 빗금
    범례는 견본에 `hatch` 를 옮긴다."""
    words = {"title": "C1 2F 레이아웃", "asOf": "기준일 {date}", "scale": "1칸 = {mm} mm"}
    values = {"asOf": "2026-12-16", "mm": "2.44", "pages": 1}
    entries = [
        {"label": "가동 43대", "look": "fill", "fill": "#A3C4B3"},
        {"label": "상태 모름 7대", "look": "fill", "fill": "#FFFFFF", "hatch": True},
    ]
    live = {"mark": "가상 데이터", "notes": ["09:10 에 지은 값"]}
    said, real, plain, empty = _run(
        {
            "title": [
                [words, {**values, "live": live}, entries],
                [words, {**values, "live": {**live, "mark": ""}}, entries],
                [words, values, entries[:1]],
                [words, {**values, "live": None}, entries[:1]],
            ]
        }
    )["title"]
    assert [cell["text"] for cell in said] == [
        "C1 2F 레이아웃",
        "기준일 2026-12-16",
        "가상 데이터",
        "09:10 에 지은 값",
        "1칸 = 2.44 mm",
        "가동 43대",
        "상태 모름 7대",
    ]
    strong = [cell["text"] for cell in said if cell.get("strong")]
    assert strong == ["가상 데이터"] and said[2]["weight"] == 700 and said[2]["row"] == 0
    assert [cell["swatch"].get("hatch") for cell in said if cell["row"] == 1] == [None, True]
    assert [cell["text"] for cell in real][1:3] == ["기준일 2026-12-16", "09:10 에 지은 값"]
    assert plain == empty
    assert [cell["text"] for cell in plain] == [
        "C1 2F 레이아웃",
        "기준일 2026-12-16",
        "1칸 = 2.44 mm",
        "가동 43대",
    ]
    assert "hatch" not in plain[-1]["swatch"]


@pytest.mark.parametrize("paper", ["A4", "A3"])
@pytest.mark.parametrize("tall", [False, True], ids=["landscape", "portrait"])
def test_the_made_up_data_cells_stay_inside_the_grown_title_strip(paper: str, tall: bool) -> None:
    """제목 줄에 표지 · 짧은 줄이, 범례에 새 칸(판정 다섯 · 빗금 둘 · 들여다볼 설비)이 더해져도 모든
    칸이 제목 칸 안에 들고 비운 짧은 변으로 나가지 않는다. 띠가 높아진 만큼 도면 칸이 줄어 둘은
    겹치지 않는다. 쪽 수는 그대로다."""
    labels = ["−6% 아래 4대", "−6 ~ −3% 2대", "±3% 안 54대", "+3 ~ +6% 3대", "+6% 위 4대"]
    marks = ["판정 안 함 9대", "효율 없음 41대", "들여다볼 설비 8대", "모델 섞어 견줌 2대"]
    plain = _missing_body(0)
    plain["settings"]["paper"] = paper
    if tall:
        plain["view"] = {"x": 0, "top": 0, "w": 60, "h": 100}
        plain["units"] = _grid_units(6, 8)
    live = {"mark": "가상 데이터", "notes": ["최근 4주 · 같은 공정 · 모델 대비"]}
    added = [{"label": text, "look": "fill", "fill": "#FFFFFF"} for text in (*labels, *marks)]
    title = plain["title"]
    said = {
        **plain,
        "title": {
            **title,
            "values": {**title["values"], "live": live},
            "entries": [*added, *title["entries"]],
        },
    }
    out, base = _run({"planBand": [said, plain]})["planBand"]
    plan, strip = out["plan"], out["plan"]["band"]
    assert len(plan["pages"]) == len(base["plan"]["pages"])
    assert (plan["sheet"]["h"] > plan["sheet"]["w"]) is tall
    room = plan["sheet"]["w"] - plan["sheet"]["left"] - plan["sheet"]["right"]
    for page in out["pages"]:
        texts = [item["text"] for item in page["items"]]
        assert texts.count("가상 데이터") == texts.count(live["notes"][0]) == 1
        assert not set(labels + marks) - set(texts)
        for item in page["items"]:
            half = item["pt"] * 25.4 / 72 * 1.35 / 2
            assert item["x"] >= 0 and item["x"] + item["w"] <= room + 1e-6, item["text"]
            assert half <= item["y"] + 1e-6, item["text"]
            assert item["y"] + half <= strip["height"] + 1e-6, item["text"]
    assert strip["top"] + strip["height"] <= plan["sheet"]["h"] - plan["sheet"]["foot"] + 1e-6
    for page in plan["pages"]:
        assert page["map"]["top"] + page["map"]["h"] <= strip["top"] + 1e-6


def test_the_printed_word_takes_only_the_room_the_name_leaves() -> None:
    """상태 · 차이 글자는 설비명 아래 남은 띠에만 선다 — 이름 자리는 그대로이고, 이름이 자리를 다
    쓰거나(두 줄) 글자가 5pt 아래로 작아지면 쓰지 않는다(면 · 테 · 범례가 말한다). 글자는 이름
    글자의 0.9 배 · 띠 높이까지 커지고(띠가 5pt 남짓이면 5pt 로 선다), 글 아래에도 띠의 1/5 이
    빈다 — 상자 아랫변(테가 있으면 그 안쪽)에 붙지 않는다."""
    box = {"x": 10, "top": 20, "w": 6, "h": 4}
    mpu = 1.79
    size = 8 * 25.4 / 72 / mpu
    snug_room = 5.2 * 25.4 / 72 / mpu
    roomy, full, tiny, snug, capped = _run(
        {
            "liveSpot": [
                [box, {"y": 22, "half": size * 0.55}, 2.1, mpu, 8],
                [box, {"y": 22, "half": 1.8}, 2.1, mpu, 8],
                [box, {"y": 22, "half": size * 0.55}, 2.1, 0.6, 8],
                [box, {"y": 22, "half": 2 - snug_room}, 2.1, mpu, 8],
                [{"x": 0, "top": 0, "w": 20, "h": 12}, {"y": 3, "half": 0.5}, 2.1, mpu, 6],
            ]
        }
    )["liveSpot"]
    assert full is None and tiny is None
    # 띠 · 폭이 넉넉해도 이름 글자의 0.9 배에서 멈춘다 — 판정 글이 이름보다 크게 서지 않는다.
    assert abs(capped["pt"] - 6 * 0.9) < 1e-9
    assert snug is not None and abs(snug["pt"] - 5.2) < 1e-6
    snug_below = box["top"] + box["h"] - (snug["y"] + snug["pt"] * 25.4 / 72 / mpu / 2 * 0.78)
    assert snug_below >= snug_room / 5 - 1e-9
    assert roomy["x"] == 13 and 5 <= roomy["pt"] <= 8 * 0.9
    half = roomy["pt"] * 25.4 / 72 / mpu / 2
    room = box["top"] + box["h"] - (22 + size * 0.55)
    assert roomy["y"] - half * 0.78 >= 22 + size * 0.55 - 1e-6
    # 글자 몸(0.78em) 아래 빈 몫 — 띠의 1/5 이상, 종이에서 0.4mm 이상.
    below = box["top"] + box["h"] - (roomy["y"] + half * 0.78)
    assert below >= room / 5 - 1e-9 and below * mpu >= 0.4


def _judged_floor() -> list[dict[str, Any]]:
    """공통 앞글자가 없는 합성 층(20 × 10대, 6 × 4칸) — 판정 글이 바꾸는 것은 한 줄 · 두
    줄뿐이다."""
    return _grid_units(20, 10, prefix="", tags=("LGR-", "PBD-", "MNT-", "DCC-", "WBD-"))


def _judged_plan(
    live: dict[str, Any] | None,
    *,
    units: list[dict[str, Any]] | None = None,
    view: Mapping[str, float] | None = None,
    zones: list[dict[str, Any]] | None = None,
    columns: list[dict[str, Any]] | None = None,
    **settings: Any,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "view": view or {"x": 0, "top": 0, "w": 160, "h": 100},
        "units": _judged_floor() if units is None else units,
        "columns": columns or [],
        "zones": zones or [],
        "settings": {
            "paper": "A4",
            "pages": 1,
            "minPt": 5,
            "margin": 5,
            "scope": "floor",
            **settings,
        },
        "band": [{"text": "C1 2F 레이아웃", "pt": 11, "weight": 700, "row": 0}],
        **({"live": live} if live is not None else {}),
    }
    plan: dict[str, Any] = _run({"plan": [body]})["plan"][0]
    return plan


def test_a_judged_unit_takes_one_line_when_two_lines_leave_no_room_for_its_word() -> None:
    """두 줄 이름이 글자가 더 커 상자 높이를 다 쓰면 그 아래 판정 글(고장 · −11% 등)이 들
    자리가 없다. 판정 글이 있는 설비만, 판정 글이 드는 꼴 가운데에서 같은 셈(문턱을 큰
    것부터 — 이 인쇄의 최소 글자까지)으로 다시 고른다 — 한 줄 이름이 최소 글자를 지키면 한
    줄 아래 판정 글이 선다. 한 줄이 최소 글자에 못 미치거나 테(mm)가 자리를 먹어 어느 꼴로도
    안 들면 처음 꼴 그대로이고 판정 글은 없다. 판정 글이 없는 설비는 한 글자도 바뀌지
    않는다."""
    live = {
        "u1": {"text": "고장", "rim": 0},
        "u2": {"text": "−11%", "rim": 0.33},
        "u3": {"text": "PM", "rim": 0.66},
    }
    plain, judged, strict = (
        _judged_plan(None),
        _judged_plan(live),
        _judged_plan(live, minPt=7),
    )
    by = {
        name: {unit["id"]: unit for unit in plan["units"]}
        for name, plan in (("plain", plain), ("judged", judged), ("strict", strict))
    }
    for key in ("u1", "u2", "u3"):
        assert len(by["plain"][key]["lines"]) == 2 and "live" not in by["plain"][key]
    for key in ("u1", "u2"):
        one = by["judged"][key]
        assert (
            len(one["lines"]) == 1
            and one["pt"] >= judged["minPt"]
            and one["pt"] < by["plain"][key]["pt"]
        )
        assert one["live"]["pt"] >= 5
        assert (one["x"], one["y"]) == (by["plain"][key]["x"], by["plain"][key]["y"])
    # 테 몫 0.66mm — 어느 꼴로도 안 들어 처음 두 줄 그대로.
    assert by["judged"]["u3"] == by["plain"]["u3"]
    # 최소 글자 7pt — 한 줄(6pt)은 못 지켜 두 줄 그대로, 판정 글 없음.
    for key in ("u1", "u2", "u3"):
        assert by["strict"][key] == by["plain"][key]
    rest = [unit for unit in judged["units"] if unit["id"] not in live]
    assert rest == [unit for unit in plain["units"] if unit["id"] not in live]
    assert {**judged, "units": rest, "leastPt": None} == {**plain, "units": rest, "leastPt": None}


def test_a_judged_word_stays_inside_the_ring_and_off_the_bottom_edge() -> None:
    """판정 글은 테가 상자 안으로 들어온 몫(mm)을 뺀 자리에 선다 — 같은 꼴 · 같은 자리에서 테가
    두꺼우면 글이 위로 오르거나 작아지고, 글자 몸 아래로 0.4mm 이상이 빈다."""
    bare, ringed = (
        _judged_plan({"u5": {"text": "고장", "rim": 0}}, paper="A3", pages=2),
        _judged_plan({"u5": {"text": "고장", "rim": 0.86}}, paper="A3", pages=2),
    )
    unit = next(one for one in _judged_floor() if one["id"] == "u5")
    for plan, rim in ((bare, 0), (ringed, 0.86)):
        label = next(one for one in plan["units"] if one["id"] == "u5")
        word = label["live"]
        body = word["pt"] * 25.4 / 72 / plan["mpu"] * 0.39
        below = (unit["top"] + unit["h"] - rim / plan["mpu"]) - (word["y"] + body)
        assert below * plan["mpu"] >= 0.4, (rim, below * plan["mpu"])
    low = next(one for one in bare["units"] if one["id"] == "u5")["live"]
    high = next(one for one in ringed["units"] if one["id"] == "u5")["live"]
    assert high["y"] < low["y"] or high["pt"] < low["pt"]


@pytest.mark.parametrize("paper", ["A4", "A3"])
@pytest.mark.parametrize("pages", [1, 2, 4, 9])
def test_a_print_without_judged_words_is_the_same_plan(paper: str, pages: int) -> None:
    """판정 글이 없는 인쇄(다른 색 기준 — `live` 가 없거나 모두 null)는 짜기가 한 글자도
    다르지 않다."""
    without = _judged_plan(None, paper=paper, pages=pages, minPt=None)
    empty = _judged_plan({}, paper=paper, pages=pages, minPt=None)
    assert empty == without


def _ringed_floor() -> list[dict[str, Any]]:
    """`_judged_floor` 와 같은 층에 상자만 7 × 5칸(u3 은 6 × 5칸) — 두 줄 이름이 판정 글 자리를 다
    쓰고, 다시 고를 한 줄 이름은 상자 폭을 거의 다 써 테 몫(mm)에 따라 글자가 작아지거나 두 줄로
    남는다."""
    return [{**unit, "w": 6.0 if unit["id"] == "u3" else 7.0, "h": 5.0} for unit in _judged_floor()]


def test_a_name_picked_again_for_its_word_stays_inside_the_ring() -> None:
    """다시 고를 때 이름 자리 폭은 좌우 테 안쪽이다 — 이름이 쓸 폭 몫(`fillW`)도 그 안에서 잰다. 두
    줄보다 넓은 한 줄이 좁은 상자의 반출/이설 예정 테(2.5px ≈ 0.66mm · 들여다볼 테와 겹치면 3.25px ≈
    0.86mm)에 올라타지 않고 테 없는 같은 상자보다 글자가 작게 선다. 줄인 한 줄 아래 판정 글이 못
    서면(이름 글자 0.9 배가 5pt 아래) 처음 두 줄 그대로이고 판정 글은 없다(이름이 먼저다)."""
    live: dict[str, dict[str, Any]] = {
        "u1": {"text": "고장", "rim": 0.66},
        "u2": {"text": "−11%", "rim": 0.86},
        "u3": {"text": "PM", "rim": 0.66},
        "u6": {"text": "고장", "rim": 0},
    }
    units = _ringed_floor()
    plain, judged = _judged_plan(None, units=units), _judged_plan(live, units=units)
    before = {unit["id"]: unit for unit in plain["units"]}
    after = {unit["id"]: unit for unit in judged["units"]}
    boxes = {unit["id"]: unit for unit in units}
    for key in live:
        assert len(before[key]["lines"]) == 2 and "live" not in before[key]
    for key in ("u1", "u2", "u6"):
        assert len(after[key]["lines"]) == 1 and after[key]["live"]["pt"] >= 5
    assert after["u2"]["pt"] <= after["u1"]["pt"] < after["u6"]["pt"]
    assert after["u3"] == before["u3"]
    for key, said in live.items():
        label = after[key]
        wide = max(_em(line, 600) for line in label["lines"]) * label["pt"] * 25.4 / 72
        room = (boxes[key]["w"] * judged["mpu"] - 2 * said["rim"]) * 0.92
        if len(label["lines"]) == 1:
            assert wide <= room + 1e-9, (key, label, wide, room)


def _roomy_demo_floor() -> list[dict[str, Any]]:
    """공통 앞글자(`DEMO-`)를 가진 합성 층 — 14.5 × 7.2칸 상자(9 × 10대). 최소 글자 12pt 에서 온
    이름 한 줄은 폭이 모자라 두 줄(12pt)로 서고, 그 아래에는 판정 글 자리가 없다."""
    return [{**unit, "w": 14.5, "h": 7.2} for unit in _grid_units(9, 10, pitch=(17, 9))]


def test_a_judged_unit_may_take_the_short_name_and_the_title_strip_says_so() -> None:
    """다시 고를 꼴에는 공통 앞글자를 뗀 꼴도 든다(같은 셈 — 온 이름이 그 문턱에 안 들 때만).
    최소 글자를 설비명 상한(9pt)보다 크게 적으면(12pt) 다시 고르기도 그 값을 상한으로 잰다. 앞글자를
    뗀 이름이 종이에 서면 짜기의 앞글자(제목 칸 「설비명 앞 … 생략」)는 처음 꼴이 아니라 종이에
    선 꼴로 정한다 — 판정 글이 없는 같은 인쇄에는 그 칸이 없다."""
    live = {"u1": {"text": "고장", "rim": 0}, "u2": {"text": "−11%", "rim": 0.33}}
    units = _roomy_demo_floor()
    plain = _judged_plan(None, units=units, minPt=12)
    judged = _judged_plan(live, units=units, minPt=12)
    assert plain["prefix"] == "" and judged["prefix"] == "DEMO-"
    before = {unit["id"]: unit for unit in plain["units"]}
    after = {unit["id"]: unit for unit in judged["units"]}
    for key in live:
        number = f"LGR-{int(key[1:]):03d}"
        assert before[key]["lines"] == ["DEMO-", number] and before[key]["pt"] == 12
        assert "live" not in before[key]
        assert after[key]["lines"] == [number] and after[key]["pt"] >= 12
        assert after[key]["live"]["pt"] >= 5
    rest = [unit for unit in judged["units"] if unit["id"] not in live]
    assert rest == [unit for unit in plain["units"] if unit["id"] not in live]


def test_a_judged_word_follows_the_name_under_a_badge_and_at_a_cut_edge() -> None:
    """판정 글은 종이에 선 이름 아래에서 잰다 — 「!」 표지가 있으면 이름이 표지 몫만큼 내려 선
    자리다(`printLiveUnder` 를 그 이름 y 로 부른 것과 같다). 「고른 곳」 범위 끝에 걸린 호기는 다시
    고를 때도 범위 안 몫에서 잰다 — 다시 고른 한 줄 이름이 범위 밖으로 넘지 않는다."""
    side = 2.17
    units = [
        {"id": "u1", "name": "LGR-001", "x": 10, "top": 10, "w": side, "h": side},
        {"id": "u2", "name": "PBD-002", "x": 60 - side, "top": 10, "w": 4, "h": side},
        {"id": "u3", "name": "MNT-003", "x": 10, "top": 25, "w": side, "h": side, "flag": True},
    ]
    units = [{"group": None, "flag": False, "offline": False, **unit} for unit in units]
    live = {key: {"text": "고장", "rim": 0} for key in ("u1", "u2", "u3")}
    view: dict[str, float] = {"x": 0, "top": 0, "w": 60, "h": 40}
    plain = _judged_plan(None, units=units, view=view, scope="pick")
    plan = _judged_plan(live, units=units, view=view, scope="pick")
    before = {unit["id"]: unit for unit in plain["units"]}
    after = {unit["id"]: unit for unit in plan["units"]}
    mpu = plan["mpu"]
    for key in live:
        assert len(before[key]["lines"]) == 2 and "live" not in before[key]
        assert len(after[key]["lines"]) == 1 and after[key]["live"]["pt"] >= 5
    # 표지 아래로 내려 선 이름 — 판정 글은 그 이름 아래 남은 띠에서 잰다.
    reserve = plan["badges"]["u3"]["reserve"]
    flagged = after["u3"]
    assert reserve > 0 and flagged["y"] == pytest.approx(25 + reserve + (side - reserve) / 2)
    box = {"x": 10, "top": 25, "w": side, "h": side}
    option = {"lines": flagged["lines"], "pt": flagged["pt"]}
    expected = _run({"liveUnder": [[box, 0, flagged["y"], option, "고장", mpu]]})["liveUnder"][0]
    assert flagged["live"] == expected
    # 범위 끝에 걸린 호기 — 이름은 범위 안 몫(폭 side)의 `fillW` 안이다.
    edge = after["u2"]
    wide = max(_em(line, 600) for line in edge["lines"]) * edge["pt"] * 25.4 / 72 / mpu
    assert wide <= side * 0.92 + 1e-9 and edge["x"] == pytest.approx(60 - side / 2)


def test_zone_tags_and_column_names_step_off_a_judged_word() -> None:
    """영역 꼬리표와 기둥 이름은 설비명뿐 아니라 그 아래 판정 글도 덮지 않는 자리로 비킨다 —
    꼬리표의 첫 자리(고른 정렬의 위 변 안쪽)나 기둥 이름의 가운데 자리가 판정 글에 걸치면 다른
    자리로 간다. 판정 글이 없는 설비 · 인쇄는 피할 것이 그대로다."""
    units = [
        {"id": "u1", "name": "LGR-001", "x": 20, "top": 20, "w": 6, "h": 5},
        {"id": "u2", "name": "PBD-002", "x": 120, "top": 20, "w": 6, "h": 5},
        {"id": "u3", "name": "MNT-003", "x": 20, "top": 80, "w": 6, "h": 5},
        {"id": "u4", "name": "DCC-004", "x": 120, "top": 80, "w": 6, "h": 5},
        {"id": "u5", "name": "WBD-005", "x": 10, "top": 30, "w": 30, "h": 26},
    ]
    units = [{"group": None, "flag": False, "offline": False, **unit} for unit in units]
    live = {"u1": {"text": "고장", "rim": 0}}
    first = _judged_plan(live, units=units)
    mpu = float(first["mpu"])
    word = next(unit for unit in first["units"] if unit["id"] == "u1")["live"]

    def size(pt: float) -> float:
        return float(pt * 25.4 / 72 / mpu)

    body = size(word["pt"])
    word_box = {
        "x": word["x"] - _em("고장", 700) * body / 2,
        "y": word["y"] - body / 2,
        "w": _em("고장", 700) * body,
        "h": body,
    }
    tag_w = _em("영역 A", 700) * size(8) + size(8) * 0.9
    tag_h = size(8) * 1.6
    zone = {
        "id": "z1",
        "label": "영역 A",
        "x": word["x"] - tag_w / 2,
        "top": word["y"],
        "w": tag_w,
        "h": 30,
        "align": "left",
    }
    column = {"id": "c1", "label": "C1", "x": word["x"] + 0.6, "top": word["y"] + 0.15}
    column |= {"w": 0.5, "h": 0.5}
    mark_w, mark_h = _em("C1", 700) * size(7), size(7) * 1.2
    # 첫 자리 그대로면 판정 글에 걸친다.
    assert _area(word_box, {"x": zone["x"], "y": zone["top"], "w": tag_w, "h": tag_h}) > 0
    middle = {"x": column["x"] + 0.25 - mark_w / 2, "y": column["top"] + 0.25 - mark_h / 2}
    assert _area(word_box, {**middle, "w": mark_w, "h": mark_h}) > 0
    zoned = _judged_plan(live, units=units, zones=[zone])
    columned = _judged_plan(live, units=units, columns=[column])
    for plan in (zoned, columned):
        assert next(unit for unit in plan["units"] if unit["id"] == "u1")["live"] == word
    tag = zoned["zones"][0]
    assert tag["spot"] != "top"
    assert _area(word_box, {"x": tag["x"], "y": tag["y"], "w": tag["w"], "h": tag["h"]}) == 0
    mark = columned["columns"][0]
    assert mark["spot"] != "center"
    spot = {"x": mark["x"] - mark["w"] / 2, "y": mark["y"] - mark["h"] / 2}
    assert _area(word_box, {**spot, "w": mark["w"], "h": mark["h"]}) == 0
