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
  paperMinPt: (id) => printPaperMinPt(id),
  orient: ([view, paper, margin, band]) => printOrient(view, printPaper(paper), margin, band),
  fit: ([view, w, h, margin, band]) => printFitMpu(view, w, h, margin, band),
  split: (name) => printSplitTwo(name, em),
  prefix: (names) => printCommonPrefix(names),
  tails: (names) => printModuleTails(names),
  plan: (body) => printPlan({ ...body, em }),
  band: ([cells, width]) => printBand(cells, width, em),
  recolor: ([value, map]) => printRecolor(value, map),
  words: ([template, values]) => printWords(template, values),
  markPt: ([size, minPt]) => printMarkPt(size, minPt),
  css: (sheet) => printPageCss(sheet),
  place: ([sheet, box]) => printPlace(sheet, box),
  columns: ([columns, blockers, size, bounds]) =>
    printColumnSpots(columns, blockers, () => size, bounds || null),
  tries: ([name, prefix, tail]) => printLabelTries(name, prefix, tail, em),
  title: ([words, values, entries]) => printTitleCells(words, values, entries),
  pick: ([list, canvas, base, edge, cap]) => printPickView(list, canvas, base, edge, cap),
  missing: ([names, prefix, count]) => printMissing(names, prefix, count),
  bundleLooks: () => PRINT_BUNDLE_LOOKS,
  bundleLook: (mods) => printBundleLook(mods),
  caption: ([caption, w, h, bounds]) => printCaptionInside(caption, w, h, bounds),
  groupSpot: ([group, pill, gap, labels, fixed, bounds, clear]) =>
    printGroupSpot(group, pill, gap, labels, fixed, bounds, clear),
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
        "groups": [],
        "columns": [],
        "zones": [],
        "settings": {"paper": "A3", "minPt": 7, "margin": 5, "scope": "floor", **settings},
        "band": [{"text": "C1 2F 레이아웃", "pt": 11, "weight": 700, "row": 0}],
    }
    plan: dict[str, Any] = _run({"plan": [body]})["plan"][0]
    return plan


# ------------------------------------------------------------------------------- 기본값 표


def test_the_first_cut_defaults_are_the_board_recommendations_in_one_table() -> None:
    """기본값(결정 보드 답 · 인쇄 물음 보드 답)은 표 한 곳에 있다. 바꾸면 이 시험도 바뀐다. 최소
    글자 기본은 용지마다다 — A4 6pt · A3 7pt(2026-12-01 보드 답 B2), 칸이 없는 더 큰 용지는 7pt.
    영역 이름표는 늘 8pt(인쇄 물음 보드 답 P3) — 고를 최소 글자 어느 것보다 작지 않다. 「다른 안」
    임시 칸은 답을 받아 걷었다."""
    settings = _run({"settings": [None]})["settings"][0]
    assert [paper["id"] for paper in settings["papers"]] == ["A4", "A3"]
    assert [paper["minPt"] for paper in settings["papers"]] == [6, 7]
    assert settings["paper"] == "A4"
    assert settings["minPts"] == [6, 7, 8]
    assert settings["minPt"] == 7
    assert settings["margins"] == [5, 0]
    assert settings["margin"] == 5
    assert settings["scopes"] == ["floor", "pick"]
    assert settings["scope"] == "floor"
    assert settings["maxSheets"] >= 2
    assert settings["zonePt"] == 8 and settings["zonePt"] >= max(settings["minPts"])
    assert settings["missingMax"] == 3
    assert "안" not in settings and "PRINT_SETTINGS.안" not in PRINT_JS


def test_stored_choices_outside_the_table_fall_back_to_the_defaults() -> None:
    out = _run(
        {
            "choice": [
                None,
                {"paper": "A0", "minPt": 5, "margin": 3, "scope": "fab"},
                {"paper": "A3", "minPt": 8, "margin": 0, "scope": "pick"},
                "junk",
                {"paper": "A3"},
                {"paper": "A4", "minPt": 7},
            ]
        }
    )["choice"]
    default = {"paper": "A4", "minPt": 6, "margin": 5, "scope": "floor"}
    assert out[0] == default
    assert out[1] == default
    assert out[2] == {"paper": "A3", "minPt": 8, "margin": 0, "scope": "pick"}
    assert out[3] == default
    # 최소 글자가 없거나 망가지면 그 용지 값, 고른 값이 있으면 그대로(용지를 고를 때 편집기가 용지
    # 값으로 되돌린다 — `test_space_layout_print`).
    assert out[4] == {"paper": "A3", "minPt": 7, "margin": 5, "scope": "floor"}
    assert out[5] == {"paper": "A4", "minPt": 7, "margin": 5, "scope": "floor"}


def test_the_minimum_letter_follows_the_paper_and_bigger_papers_keep_seven() -> None:
    """용지별 최소 글자(B2 — A4 6pt · A3 과 더 큰 용지 7pt). 용지 칸에 값이 없는 용지(A2 를 더한
    판)는 표의 `minPt` 7 이고, 짜기는 지킨 최소 글자를 돌려준다(요소 이름표 · 알림이 같은 값을
    쓴다)."""
    out = _run({"paperMinPt": ["A4", "A3", "B5"]})["paperMinPt"]
    assert out == [6, 7, 6]
    bigger = PRINT_JS.replace(
        "    Object.freeze({ id: 'A3', w: 297, h: 420, minPt: 7 }),\n",
        "    Object.freeze({ id: 'A3', w: 297, h: 420, minPt: 7 }),\n"
        "    Object.freeze({ id: 'A2', w: 420, h: 594 }),\n",
    )
    assert bigger != PRINT_JS
    wider: list[int] = run_js_json(
        _RUNNER % bigger,
        what="레이아웃 인쇄 셈(A2 더한 판)",
        stdin=json.dumps({"paperMinPt": ["A2"]}),
    )["paperMinPt"]
    assert wider == [7]
    units = _grid_units(4, 3)
    plans = [_plan(units, paper=paper, minPt=None) for paper in ("A4", "A3")] + [
        _plan(units, paper="A4", minPt=8)
    ]
    assert [plan["minPt"] for plan in plans] == [6, 7, 8]
    assert all(label["pt"] >= plan["minPt"] for plan in plans for label in plan["units"])


# ------------------------------------------------------------------------------- 용지 · 1칸


def test_the_orientation_follows_the_drawing_shape() -> None:
    wide = {"x": 0, "top": 0, "w": 160, "h": 100}
    tall = {"x": 0, "top": 0, "w": 60, "h": 120}
    square = {"x": 0, "top": 0, "w": 100, "h": 100}
    out = _run(
        {
            "orient": [
                [wide, "A3", 5, 14],
                [tall, "A3", 5, 14],
                [wide, "A4", 0, 14],
                [square, "A3", 0, 0],
            ]
        }
    )["orient"]
    assert out[0] == {"w": 420, "h": 297, "landscape": True}
    assert out[1] == {"w": 297, "h": 420, "landscape": False}
    assert out[2]["landscape"] is True
    # 두 방향의 1칸이 같으면 넓적한(정사각 포함) 범위는 가로다.
    assert out[3]["landscape"] is True


def test_one_cell_in_mm_fills_one_direction_inside_the_margin_and_the_title_strip() -> None:
    view = {"x": 0, "top": 0, "w": 160, "h": 100}
    out = _run(
        {"fit": [[view, 420, 297, 0, 14], [view, 420, 297, 5, 14], [view, 297, 210, 5, 14]]}
    )["fit"]
    assert abs(out[0] - min(420 / 160, 283 / 100)) < 1e-9
    assert abs(out[1] - min(410 / 160, 273 / 100)) < 1e-9
    assert abs(out[2] - min(287 / 160, 186 / 100)) < 1e-9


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


def test_module_cells_keep_only_the_tail_and_do_not_cut_inside_a_number() -> None:
    out = _run(
        {
            "tails": [
                ["DEMO-PBD-001A", "DEMO-PBD-001B", "DEMO-PBD-001C"],
                ["M-10", "M-11"],
                ["EQ-1_A", "EQ-1_B"],
                ["SAME", "SAME"],
            ]
        }
    )["tails"]
    assert out[0] == {"DEMO-PBD-001A": "A", "DEMO-PBD-001B": "B", "DEMO-PBD-001C": "C"}
    assert out[1] == {"M-10": "10", "M-11": "11"}
    assert out[2] == {"EQ-1_A": "A", "EQ-1_B": "B"}
    assert out[3] == {"SAME": "SAME"}


# ------------------------------------------------------------------------------- 한 장 · 여러 장


def test_a3_fits_the_whole_floor_on_one_sheet_with_two_line_names() -> None:
    plan = _plan(_grid_units(20, 16))
    assert plan["sheet"]["id"] == "A3" and plan["sheet"]["landscape"] is True
    assert (plan["cols"], plan["rows"]) == (1, 1)
    assert plan["hidden"] == []
    assert len(plan["units"]) == 320
    assert all(len(label["lines"]) == 2 for label in plan["units"])
    assert all(7 <= label["pt"] <= 9 for label in plan["units"])
    assert plan["prefix"] == ""
    # 여백 5mm 안쪽 — 도면은 한 방향 끝까지, 남는 띠는 제목 칸.
    page = plan["pages"][0]
    assert abs(page["map"]["w"] - 410) < 1e-6 or abs(page["map"]["h"] - (297 - 10 - 14)) < 1e-6
    assert page["map"]["top"] == 5
    assert plan["band"]["top"] >= 5 + page["map"]["h"] - 1e-9


def test_a4_drops_the_common_prefix_before_splitting_into_sheets() -> None:
    plan = _plan(_grid_units(20, 16), paper="A4")
    assert (plan["cols"], plan["rows"]) == (1, 1)
    assert plan["hidden"] == []
    assert plan["prefix"] == "DEMO-"
    assert all(not line.startswith("DEMO-") for label in plan["units"] for line in label["lines"])


def test_without_a_prefix_a4_splits_into_the_fewest_sheets_that_keep_every_name() -> None:
    tags = ("LGR-", "PBD-", "MNT-", "DCC-", "WBD-")
    plan = _plan(_grid_units(20, 16, prefix="", tags=tags), paper="A4", minPt=8)
    # 넓적한 범위라도 세로 용지 두 장(1칸 약 2.44mm)이 가로 용지 넉 장보다 적다 — 나누기는 두 방향을
    # 모두 본다.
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


def test_the_split_takes_the_fewest_sheets_that_reach_the_need() -> None:
    """한 변 200mm 용지에 100 × 100칸(여백 · 제목 칸 0, 겹침 10mm) — 쪽 수 상한 안에서 need 에
    닿는 가장 적은 쪽, 아무것도 못 닿으면 1칸이 가장 큰 나눔."""
    view = {"x": 0, "top": 0, "w": 100, "h": 100}
    sheet = {"w": 200, "h": 200}
    out = _run({"splitAt": [[view, need, sheet, 0, 0] for need in (1.5, 3.0, 4.0, 6.0)]})["splitAt"]
    picked = [(cut["cols"], cut["rows"], round(cut["mpu"], 6)) for cut in out]
    assert picked == [(1, 1, 2.0), (2, 2, 3.9), (3, 3, 5.8), (3, 3, 5.8)]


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
    # 닿을 수 없는 상자 하나가 층 전체를 상한 쪽 수로 만들지 않는다.
    assert (plan["cols"], plan["rows"]) == (1, 1)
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


def test_module_cells_show_tails_and_the_main_name_stands_once_above_the_group() -> None:
    units = [
        {
            "id": f"m{k}",
            "name": f"DEMO-PBD-001{tail}",
            "x": 20 + k * 3,
            "top": 30,
            "w": 3,
            "h": 2,
            "group": "DEMO-PBD-001",
            "flag": False,
            "offline": False,
        }
        for k, tail in enumerate("ABC")
    ]
    groups = [{"key": "DEMO-PBD-001", "name": "DEMO-PBD-001", "x": 20, "top": 30, "w": 9, "h": 2}]
    body = {
        "view": {"x": 0, "top": 0, "w": 160, "h": 100},
        "units": units,
        "groups": groups,
        "columns": [],
        "zones": [],
        "settings": {"paper": "A3"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    assert [label["lines"] for label in plan["units"]] == [["A"], ["B"], ["C"]]
    (group,) = plan["groups"]
    assert group["name"] == "DEMO-PBD-001"
    assert group["y"] + group["h"] / 2 <= 30
    assert abs(group["x"] - 24.5) < 1e-9


def test_module_tails_come_from_the_whole_group_even_when_one_module_is_in_range() -> None:
    """「고른 곳」 에 모듈 하나만 걸리거나 그 날 하나만 보여도 끝 글자는 묶음 모듈 이름 전부로 낸다.
    끝 글자가 이름 그대로면(묶음 이름이 앞부분을 나누지 않음) 보통 차례(두 줄 · 앞글자)다."""
    one = {
        "id": "m0",
        "name": "DEMO-PBD-001A",
        "x": 20,
        "top": 30,
        "w": 3,
        "h": 2,
        "group": "DEMO-PBD-001",
        "flag": False,
        "offline": False,
    }
    group = {
        "key": "DEMO-PBD-001",
        "name": "DEMO-PBD-001",
        "x": 20,
        "top": 30,
        "w": 9,
        "h": 2,
        "names": ["DEMO-PBD-001A", "DEMO-PBD-001B", "DEMO-PBD-001C"],
    }
    loose = {**one, "id": "x0", "name": "ALPHA-01", "x": 40, "w": 12, "h": 6, "group": "G2"}
    loose_group = {**group, "key": "G2", "name": "G2", "x": 40, "names": ["ALPHA-01", "BETA-02"]}
    body = {
        "view": {"x": 18, "top": 28, "w": 40, "h": 12},
        "units": [one, loose],
        "groups": [group, loose_group],
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "scope": "pick"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    lines = {label["id"]: label["lines"] for label in plan["units"]}
    assert lines["m0"] == ["A"]
    assert "".join(lines["x0"]).replace(" ", "") == "ALPHA-01"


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
    groups = [
        {
            "key": f"DEMO-TCB-M0{n}",
            "name": f"DEMO-TCB-M0{n}",
            "x": x,
            "top": top,
            "w": w,
            "h": h,
            "names": [f"DEMO-TCB-M0{n}{tail}" for tail in "ABC"],
        }
        for n, x, top, w, h in [(1, 117.5, 25.5, 6, 4), (2, 12.5, 31, 6, 4)]
    ]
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
        "groups": groups,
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


def _split_view(floor: dict[str, Any], key: str, paper: str, min_pt: int) -> dict[str, Any]:
    """C2 묶음 key 둘레를 크게 뽑는 「고른 곳」 범위의 짜기 재료 — 메인 설비명 한 줄이 묶음 폭에
    드는 배율(모듈을 나눠 그림)이다. 범위는 묶음 가운데에 두고 캔버스 안으로 민다(A4 72 × 44칸 ·
    A3 100 × 60칸)."""
    group = next(g for g in floor["groups"] if g["key"] == key)
    w, h = (72.0, 44.0) if paper == "A4" else (100.0, 60.0)
    cx, cy = group["x"] + group["w"] / 2, group["top"] + group["h"] / 2
    view = {
        "x": min(max(cx - w / 2, 0.0), 200 - w),
        "top": min(max(cy - h / 2, 0.0), 120 - h),
        "w": w,
        "h": h,
    }
    return {
        **floor,
        "view": view,
        "settings": {"paper": paper, "minPt": min_pt, "margin": 5, "scope": "pick"},
    }


def _pill_box(group: dict[str, float]) -> dict[str, float]:
    return {
        "x": group["x"] - group["w"] / 2,
        "y": group["y"] - group["h"] / 2,
        "w": group["w"],
        "h": group["h"],
    }


@pytest.mark.parametrize("key", ["DEMO-TCB-M01", "DEMO-TCB-M02"])
@pytest.mark.parametrize(
    ("paper", "min_pt"), [("A3", 7), ("A4", 7), ("A4", 8)], ids=["A3-7pt", "A4-7pt", "A4-8pt"]
)
def test_the_main_name_pill_covers_no_unit_name_on_the_c2_floor(
    paper: str, min_pt: int, key: str
) -> None:
    """모듈을 나눠 그리는 배율(묶음 둘레를 크게 뽑는 「고른 곳」)의 Main 설비명 알약(흰 불투명 —
    설비명 위에 그린다)은 설비명과 겹치지 않는 자리에 선다 — 사본 앱 C2 2F PDF 에서 알약이 바로
    위 줄 설비명(M02 위 「!」 호기 둘째 줄 25%)을 덮던 판(A3 7pt · A4 7pt · A4 8pt)의 묶음 둘레.
    묶음 위 빈 자리가 모자라면 설비명을 제 상자 안 틈만큼 비킨다 — 비킨 설비명도 제 상자 안이다.
    알약은 찍을 범위 안이고, 기둥 이름도 알약을 덮지 않는다."""
    body = _split_view(_c2_floor(), key, paper, min_pt)
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["hidden"] == [] and plan["merged"] == []
    (group,) = plan["groups"]
    assert group["key"] == key
    assert sorted(
        "".join(label["lines"]) for label in plan["units"] if label["id"].startswith(key)
    ) == ["A", "B", "C"]
    pill = _pill_box(group)
    names = _name_boxes(plan)
    assert sum(_area(pill, name) for name in names) <= 1e-9
    assert group["overlap"] <= 1e-9
    # 위아래 설비명과는 틈을 둔다 — 셈의 설비명 자리(줄 간격 높이)보다 브라우저 글꼴 칸이
    # 위아래로 글자의 0.13 배 남짓 커서, 맞닿게 두면 종이에서 알약 테가 글자 칸에 닿는다.
    size = group["h"] / 1.5
    for name in names:
        if name["x"] < pill["x"] + pill["w"] and pill["x"] < name["x"] + name["w"]:
            gap = max(name["y"] - (pill["y"] + pill["h"]), pill["y"] - (name["y"] + name["h"]))
            assert gap >= 0.15 * size - 1e-9
    view = body["view"]
    assert view["x"] - 1e-9 <= pill["x"] and pill["x"] + pill["w"] <= view["x"] + view["w"] + 1e-9
    assert (
        view["top"] - 1e-9 <= pill["y"] and pill["y"] + pill["h"] <= view["top"] + view["h"] + 1e-9
    )
    units = {unit["id"]: unit for unit in body["units"]}
    for label, box in zip(plan["units"], names, strict=True):
        unit = units[label["id"]]
        assert box["x"] >= unit["x"] - 1e-9 and box["x"] + box["w"] <= unit["x"] + unit["w"] + 1e-9
        assert box["y"] >= unit["top"] - 1e-9
        assert box["y"] + box["h"] <= unit["top"] + unit["h"] + 1e-9
    for column in plan["columns"]:
        rect = {
            "x": column["x"] - column["w"] / 2,
            "y": column["y"] - column["h"] / 2,
            "w": column["w"],
            "h": column["h"],
        }
        assert _area(rect, pill) <= 1e-9, column["label"]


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
    ("paper", "min_pt"), [("A3", 7), ("A4", 7), ("A4", 8)], ids=["A3-7pt", "A4-7pt", "A4-8pt"]
)
def test_the_main_name_pill_and_zone_tags_cover_no_badge(
    paper: str, min_pt: int, flagged: tuple[str, ...]
) -> None:
    """알약 · 영역 꼬리표(흰 불투명 — 표지 위에 그린다)는 「!」 · 운영 비가동 표지도 덮지 않는다 —
    표지는 상자 위 변에 반쯤 걸쳐 줄 사이 틈으로 나오므로, 묶음 위 틈에 선 알약이 같은 줄 곁
    호기(C2 의 063)의 「!」 를 깎고, 위가 막혀 아래로 간 알약은 아래 줄 호기의 「!」 를 통째로
    덮었다. 표지를 살리느라 알약이 영역 테 밖으로 나가는 것은 그대로다(인쇄 물음 보드 답 P2 (가)).
    묶음 둘레 줄의 곁 호기에 「!」 를 단 판도 설비명 · 표지 모두 겹침 0 이다. 꼬리표는 층
    전체(묶음은 한 객체), 알약은 묶음마다 모듈을 나눠 그리는 「고른 곳」 배율에서 본다."""
    floor = _c2_floor()
    for unit in floor["units"]:
        if unit["id"].removeprefix("DEMO-TCB-") in flagged:
            unit["flag"] = True
    body = {**floor, "settings": {"paper": paper, "minPt": min_pt, "margin": 5}}
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["hidden"] == [] and plan["groups"] == []
    badges = _badge_boxes(plan)
    assert len(badges) == 9 + len(flagged)
    for zone in plan["zones"]:
        tag = {"x": zone["x"], "y": zone["y"], "w": zone["w"], "h": zone["h"]}
        assert sum(_area(tag, badge) for badge in badges) <= 1e-9, zone["label"]
        assert zone["overlap"] <= 1e-9
    for group in floor["groups"]:
        near = _run({"plan": [_split_view(floor, group["key"], paper, min_pt)]})["plan"][0]
        (pilled,) = near["groups"]
        pill = _pill_box(pilled)
        marks = _badge_boxes(near)
        assert marks, group["key"]
        assert sum(_area(pill, badge) for badge in marks) <= 1e-9, group["key"]
        assert sum(_area(pill, name) for name in _name_boxes(near)) <= 1e-9, group["key"]
        assert pilled["overlap"] <= 1e-9


def test_a_pill_with_room_above_stays_centred_above_and_one_with_no_room_steps_outside() -> None:
    """빈 묶음 위는 화면 자리(위 변 바로 바깥 · 가운데) 그대로다(모듈을 나눠 그리는 「고른 곳」
    배율). 위 · 아래가 모두 막히고 설비명을 비킬 틈도 없으면 테 밖 옆(왼쪽 · 오른쪽)으로 간다
    (`printGroupSpot`)."""

    def unit(
        uid: str, name: str, x: float, top: float, w: float, h: float, group: Any
    ) -> dict[str, Any]:
        return {
            "id": uid,
            "name": name,
            "x": x,
            "top": top,
            "w": w,
            "h": h,
            "group": group,
            "flag": False,
            "offline": False,
        }

    mods = [
        unit(f"m{k}", f"DEMO-PBD-001{t}", 40 + 3 * k, 40, 3, 2, "G") for k, t in enumerate("AB")
    ]
    group = {"key": "G", "name": "DEMO-PBD-001", "x": 40, "top": 40, "w": 6, "h": 2}
    body = {
        "view": {"x": 20, "top": 27, "w": 46, "h": 28},
        "units": mods,
        "groups": [group],
        "columns": [],
        "zones": [],
        "settings": {"paper": "A3", "scope": "pick"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["merged"] == []
    (free,) = plan["groups"]
    assert free["x"] == pytest.approx(43)
    assert free["y"] + free["h"] / 2 < 40
    # 바로 위 · 아래에 이름이 꽉 찬 납작한 상자(비킬 틈 없음)와 묶음 안 모듈 이름 — 위 · 아래
    # 어디에 서도 덮는다.
    labels = [
        {"x": 20, "y": 38.4, "w": 46, "h": 1.6, "up": 0, "down": 0},
        {"x": 20, "y": 42, "w": 46, "h": 1.6, "up": 0, "down": 0},
        {"x": 40, "y": 40.2, "w": 6, "h": 1.6, "up": 0, "down": 0},
    ]
    bounds = {"x": 0, "top": 0, "w": 160, "h": 100}
    (side,) = _run({"groupSpot": [[group, {"w": 8, "h": 1.2}, 0.25, labels, [], bounds, 0.2]]})[
        "groupSpot"
    ]
    assert side["overlap"] <= 1e-9 and side["moves"] == []
    assert side["x"] + 4 <= 40 + 1e-9 or side["x"] - 4 >= 46 - 1e-9


def test_pills_of_neighbouring_groups_do_not_cover_each_other() -> None:
    """붙어 선 두 묶음(사이 0.5칸 — 모듈을 나눠 그리는 문턱 바로 위 배율에서 알약이 두 묶음 가운데
    사이보다 넓다)의 알약은 서로 덮지 않는다 — 뒤 알약은 앞 알약을 비키는 것(`fixed`)으로 보고
    가로로 비킨다."""

    def unit(uid: str, x: float, key: str) -> dict[str, Any]:
        return {
            "id": uid,
            "name": uid,
            "x": x,
            "top": 40,
            "w": 3,
            "h": 2,
            "group": key,
            "flag": False,
            "offline": False,
        }

    units: list[dict[str, Any]] = []
    groups: list[dict[str, Any]] = []
    for n, x in [(1, 40), (2, 46.5)]:
        key = f"DEMO-PBD-00{n}"
        units += [unit(f"{key}{tail}", x + 3 * k, key) for k, tail in enumerate("AB")]
        names = [f"{key}{tail}" for tail in "AB"]
        groups.append({"key": key, "name": key, "x": x, "top": 40, "w": 6, "h": 2, "names": names})
    body = {
        "view": {"x": 0, "top": 0, "w": 124, "h": 80},
        "units": units,
        "groups": groups,
        "columns": [],
        "zones": [],
        "settings": {"paper": "A3"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["merged"] == []
    first, second = plan["groups"]
    assert first["w"] > 6.5
    assert _area(_pill_box(first), _pill_box(second)) == 0
    assert first["overlap"] == 0 and second["overlap"] == 0


def test_a_moved_unit_name_does_not_land_on_an_earlier_pill() -> None:
    """설비명 비키기(`printGroupSpot` 의 비키는 갈래)는 비킨 설비명이 앞서 놓은 알약 · 표지
    (`fixed`)에 닿거나 비키고도 새 알약과 겹치는 자리를 쓰지 않고 다음 갈래로 간다 — 앞선 알약의
    겹침 0 이 뒤 묶음 때문에 깨지지 않게. 위 줄 설비명 L 은 제 상자 안 위로 비킬 틈이 넉넉한데 그
    위에 앞서 놓은 알약 A 가 있다. 묶음 위 띠는 L 과 묶음 안 모듈 이름 M 사이가 좁아 L 을 위로
    비켜야 선다."""
    group = {"x": 0, "top": 10, "w": 6, "h": 2}
    pill = {"w": 6, "h": 1}
    labels = [
        {"x": 0, "y": 8.2, "w": 6, "h": 1, "up": 2.7, "down": 0.5},
        {"x": 0, "y": 10.2, "w": 6, "h": 1.6, "up": 0.2, "down": 0.2},
    ]
    earlier = {"x": 0, "y": 7.0, "w": 6, "h": 0.9}
    bounds = {"x": -50, "top": -50, "w": 200, "h": 200}
    free, guarded = _run(
        {
            "groupSpot": [
                [group, pill, 0.25, labels, [], bounds, 0.2],
                [group, pill, 0.25, labels, [earlier], bounds, 0.2],
            ]
        }
    )["groupSpot"]
    # 앞선 알약이 없으면 L 을 위로 비켜 묶음 위에 선다.
    assert free["y"] + 0.5 <= 10 and free["overlap"] == 0
    assert free["moves"] == [{"index": 0, "dy": pytest.approx(-0.65)}]
    # 있으면 L 을 비키지 않고 묶음 아래 빈 자리에 선다.
    assert guarded["moves"] == [] and guarded["overlap"] == 0
    assert guarded["y"] - 0.5 >= 12


@pytest.mark.parametrize(
    ("paper", "min_pt"),
    [("A3", 7), ("A4", 7), ("A4", 8), ("A4", 6)],
    ids=["A3-7pt", "A4-7pt", "A4-8pt", "A4-6pt"],
)
def test_zone_tags_cover_no_unit_name_and_stay_at_eight_points(paper: str, min_pt: int) -> None:
    """영역 꼬리표는 설비명 상자와 겹치지 않는 자리(영역 테 위 · 빈 모서리)에 선다 — 사본 앱 PDF
    에서 꼬리표가 영역 첫 설비명 윗줄을 덮던 판들(7pt 12 ~ 27%, 6pt 24 ~ 34%). 글자는 최소 글자 ·
    설비명 크기와 상관없이 늘 8pt 다(인쇄 물음 보드 답 P3 (나)) — 6pt 판에서도 자리 비키기로
    설비명을 덮지 않는다. 꼬리표는 찍을 범위 안이고 알약 · 기둥 이름과도 겹치지 않는다."""
    body = {**_c2_floor(), "settings": {"paper": paper, "minPt": min_pt, "margin": 5}}
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["hidden"] == []
    names = _name_boxes(plan)
    pills = [_pill_box(group) for group in plan["groups"]]
    assert len(plan["zones"]) == 2
    for zone in plan["zones"]:
        tag = {"x": zone["x"], "y": zone["y"], "w": zone["w"], "h": zone["h"]}
        assert sum(_area(tag, box) for box in names + pills) <= 1e-9, zone["label"]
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
        "groups": [],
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


def test_a_zone_tag_steps_off_a_main_name_pill_and_a_badge() -> None:
    """꼬리표는 설비명만이 아니라 앞서 놓은 Main 설비명 알약과 「!」 표지도 덮지 않는다 — 둘 다 흰
    불투명 꼬리표 밑에 깔리면 종이에서 사라진다. 영역 위 변 바로 아래 묶음의 알약이 위 변 안쪽
    자리를 차지하면 꼬리표는 위 변 바깥으로, 위 변에 붙은 호기의 「!」 가 위 변 바깥으로 나오면
    꼬리표는 그 자리도 비킨다."""

    def unit(uid: str, x: float, top: float, w: float, h: float, **extra: Any) -> dict[str, Any]:
        return {
            "id": uid,
            "name": uid,
            "x": x,
            "top": top,
            "w": w,
            "h": h,
            "group": None,
            "flag": False,
            "offline": False,
            **extra,
        }

    zone = {"id": "z", "label": "Laser Grooving", "x": 10, "top": 20, "w": 40, "h": 20}
    body = {
        "view": {"x": 0, "top": 0, "w": 160, "h": 100},
        "groups": [],
        "columns": [],
        "zones": [zone],
        "settings": {"paper": "A3"},
        "band": [],
    }
    mods = [unit(f"DEMO-PBD-001{t}", 12 + 3 * k, 22, 3, 2, group="G") for k, t in enumerate("AB")]
    group = {"key": "G", "name": "DEMO-PBD-001", "x": 12, "top": 22, "w": 6, "h": 2}
    plan = _run({"plan": [{**body, "units": mods, "groups": [group]}]})["plan"][0]
    (tag,) = plan["zones"]
    (pill,) = [_pill_box(g) for g in plan["groups"]]
    assert pill["y"] < 20 + tag["h"] and pill["x"] < 10 + tag["w"]
    assert tag["spot"] == "above" and tag["overlap"] == 0
    assert _area({k: tag[k] for k in ("x", "y", "w", "h")}, pill) == 0
    flagged = unit("DEMO-PBD-002", 12, 20.1, 6, 4, flag=True)
    plan = _run({"plan": [{**body, "units": [flagged]}]})["plan"][0]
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
        "groups": [],
        "zones": [zone],
        "settings": {"paper": "A4", "minPt": 6, "margin": 5},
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
        "groups": [],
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
        "settings": {"paper": "A4", "minPt": 8},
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
        "groups": [],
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
    권장안 — 임시 기본값). 모듈 칸은 끝 글자 한 줄만이다."""
    out = _run(
        {
            "tries": [
                ["DEMO-LGR-001", "DEMO-", ""],
                ["DEMO-LGR-001", "", ""],
                ["OTHER-01", "DEMO-", ""],
                ["DEMO-PBD-001A", "DEMO-", "A"],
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
    assert out[3] == [{"kind": "module", "lines": ["A"]}]


def test_a_flagged_unit_weighs_its_badge_when_choosing_the_sheets() -> None:
    """「!」 · 운영 비가동 표지 자리(이름을 그만큼 내림)도 쪽 수를 정할 때 함께 본다 — 납작한 상자의
    표지 단 호기는 표지 몫 때문에 한 장에 안 들어가면 여러 장으로 가고, 빠지지 않는다. 같은 상자에
    표지가 없으면 한 장이다."""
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
    flagged = _plan([unit], paper="A4", minPt=7)
    plain = _plan([{**unit, "flag": False}], paper="A4", minPt=7)
    assert flagged["hidden"] == [] and plain["hidden"] == []
    assert flagged["cols"] * flagged["rows"] > 1
    assert (plain["cols"], plain["rows"]) == (1, 1)
    assert flagged["units"][0]["pt"] >= 7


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
        "groups": [],
        "columns": _column_grid(10, 16, 10.0),
        "zones": [],
        "settings": {"paper": "A3", "minPt": 7},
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
        "groups": [],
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
    밖이어도 이름이 잘리지 않는다. 범위 안 몫에 최소 글자로 안 드는 호기는 쓰지 않고 `cut` 으로만
    남긴다(범위가 자른 것이라 빠진 설비명 수 `hidden` 에 넣지 않는다). 쪽 수는 범위 안에 온전히
    든 호기로 정한다 — 범위 끝에 걸린 작은 곁 호기(`tiny`, 0.5칸)는 온 상자로 재면 2장이 필요하지만
    쪽 수를 늘리지 않는다."""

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
        "groups": [],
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
        "groups": [],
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


@pytest.mark.parametrize(
    ("view", "min_pt"),
    [({"x": 0, "top": 0, "w": 160, "h": 100}, 8), ({"x": 0, "top": 0, "w": 100, "h": 160}, 7)],
)
def test_a_multi_sheet_title_strip_fits_beside_the_small_map(
    view: dict[str, float], min_pt: int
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
        "groups": [],
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "minPt": min_pt},
        "band": band,
    }
    out = _run({"planBand": [body]})["planBand"][0]
    plan = out["plan"]
    assert len(plan["pages"]) > 1
    strip = plan["band"]
    assert strip["mini"] is not None
    room = plan["sheet"]["h"] - plan["margin"] - strip["top"]
    assert strip["height"] <= room + 1e-6
    for page in out["pages"]:
        mini = page["mini"]
        assert mini["y"] + mini["h"] <= strip["height"] + 1e-6
        assert abs(mini["x"] + mini["w"] - (plan["sheet"]["w"] - 2 * plan["margin"])) < 1e-6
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
        assert strip["text"] + 4 <= mini["x"] + 1e-6


def test_the_title_material_is_measured_before_the_values_are_known() -> None:
    """짜기에 제목 칸 재료(`title` — 낱말 · 범례 · 값)를 주면 1칸 · 쪽 · 앞글자 자리를 가장 넓은
    값(1칸 `00.00` · 상한 쪽 수 · 이 층의 공통 앞글자)으로 재어 띠를 잡는다 — 쪽마다 실제 값을 끼운
    칸이 모두 띠 안에 든다. 표본: 납작한 상자 하나가 여러 장을 부르고 그 상자가 한글 앞글자를
    떼는 층."""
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
        "groups": [],
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "minPt": 7},
        "title": {
            "words": words,
            "entries": entries,
            "values": {"asOf": "2026-12-01", "today": "2026-12-01", "assumption": True},
        },
    }
    out = _run({"planBand": [body]})["planBand"][0]
    plan = out["plan"]
    assert len(plan["pages"]) > 1 and plan["prefix"] == "공정가나다-"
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


@pytest.mark.parametrize(
    ("view", "sheets"), [((160, 100), "한 장"), ((420, 120), "옆으로"), ((200, 300), "위아래로")]
)
def test_drawing_and_title_strip_use_all_the_room_inside_the_margins_on_every_sheet(
    view: tuple[int, int], sheets: str
) -> None:
    """도면 · 제목 칸 자리(`printPlace`)는 쪽에 견준 %이고, 쪽마다 도면이 가로나 세로 한쪽을 여백
    안에서 다 쓴다(한 장 · 옆으로 나눔 · 위아래로 나눔)."""
    body = {
        "view": {"x": 0, "top": 0, "w": view[0], "h": view[1]},
        "units": _grid_units(8, 8, prefix="", tags=("LGR-", "WGR-", "PBD-")),
        "groups": [],
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "minPt": 6, "margin": 5, "scope": "floor"},
        "band": [{"text": "C1 2F 레이아웃", "pt": 11, "weight": 700, "row": 0}],
    }
    (plan,) = _run({"plan": [body]})["plan"]
    assert (plan["cols"] > 1, plan["rows"] > 1) == {
        "한 장": (False, False),
        "옆으로": (True, False),
        "위아래로": (plan["cols"] > 1, True),
    }[sheets]
    sheet, margin = plan["sheet"], plan["margin"]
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
        assert left >= 100 * margin / sheet["w"] - 1e-3
        assert top == pytest.approx(100 * margin / sheet["h"], abs=1e-3)
        wide = width == pytest.approx(100 - 200 * margin / sheet["w"], abs=1e-2)
        room = 100 * (sheet["h"] - 2 * margin - plan["band"]["height"]) / sheet["h"]
        assert wide or height == pytest.approx(room, abs=1e-2)


# ------------------------------------------------------------------- 모듈 묶음 — 한 객체 · 나눔


def _need(box_w: float, box_h: float, lines: list[str], pt: float) -> float:
    """줄들이 pt 로 상자(칸) 안에 서려면 1칸이 몇 mm 여야 하나 — 순수 셈 `printNeedMpu`(표지 몫
    없음)와 같은 꼴."""
    mm = 25.4 / 72
    wide = max(_em(line, 600) for line in lines)
    return max(wide * pt * mm / (box_w * 0.92), len(lines) * 1.18 * pt * mm / 0.86 / box_h)


@pytest.mark.parametrize(("paper", "min_pt"), [("A4", 6), ("A3", 7)], ids=["A4-6pt", "A3-7pt"])
def test_a_reduced_floor_draws_each_module_bundle_as_one_main_unit(paper: str, min_pt: int) -> None:
    """줄인 배율(층 전체 A4 · A3)에서는 묶음을 모듈로 나누지 않고 메인 설비 한 객체로 그린다(인쇄
    물음 보드 답 P1 — 「스케일을 축소한 경우엔 모듈로 나누지말고 메인설비 기준으로 한 객체로」) —
    묶음 범위 상자 하나에 메인 설비명을 최소 글자 이상으로 쓰고, 모듈 칸 끝 글자 · 따로 붙는 알약이
    없다. 그래서 알약 자리 때문에 설비명을 미는 일도 없다(설비명은 모두 제 상자 안). 이 배율에서
    모듈 칸 끝 글자는 칸에 들지만 메인 설비명 한 줄이 묶음 폭에 들지 않는다 — 한 객체를 정하는
    것은 메인 설비명 쪽이다. 모듈의 「!」 는 한 객체에 서고, 그 몫만큼 이름 자리를 내린다."""
    floor = _c2_floor()
    for unit in floor["units"]:
        if unit["id"] == "DEMO-TCB-M01C":
            unit["flag"] = True
    body = {**floor, "settings": {"paper": paper, "minPt": min_pt, "margin": 5}}
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["hidden"] == [] and plan["missing"] is None
    assert plan["groups"] == []
    merged = {bundle["key"]: bundle for bundle in plan["merged"]}
    assert sorted(merged) == ["DEMO-TCB-M01", "DEMO-TCB-M02"]
    labels = {label["id"]: label for label in plan["units"]}
    for key, bundle in merged.items():
        assert bundle["lead"] == f"{key}A" and bundle["ids"] == [f"{key}{t}" for t in "ABC"]
        assert f"{key}B" not in labels and f"{key}C" not in labels
        lead = labels[bundle["lead"]]
        assert "".join(lead["lines"]).endswith(key.removeprefix("DEMO-TCB-"))
        assert lead["pt"] >= min_pt
        group = next(g for g in floor["groups"] if g["key"] == key)
        assert (bundle["x"], bundle["top"], bundle["w"], bundle["h"]) == (
            group["x"],
            group["top"],
            group["w"],
            group["h"],
        )
        # 이 배율 — 끝 글자는 칸(가장 작은 칸)에 들고, 메인 설비명 한 줄은 묶음 폭에 들지 않는다.
        cells = [u for u in floor["units"] if u["group"] == key]
        assert max(_need(u["w"], u["h"], ["A"], min_pt) for u in cells) <= plan["mpu"]
        assert _need(group["w"], group["h"], [key], min_pt) > plan["mpu"]
    assert not [label for label in plan["units"] if label["lines"] in (["A"], ["B"], ["C"])]
    # 모듈 「!」 는 한 객체(첫 모듈 이름)에 서고 모듈 자리에는 없다.
    assert plan["badges"]["DEMO-TCB-M01A"]["flag"] is not None
    assert "DEMO-TCB-M01C" not in plan["badges"]
    # 설비명 밀림 0 — 모든 이름이 제 상자(한 객체는 묶음 범위) 안, 표지 몫 아래.
    boxes = {unit["id"]: unit for unit in floor["units"] if not unit["group"]} | {
        bundle["lead"]: {k: bundle[k] for k in ("x", "top", "w", "h")} for bundle in plan["merged"]
    }
    reserve = 1.1 / plan["mpu"]
    for label, name in zip(plan["units"], _name_boxes(plan), strict=True):
        own = boxes[label["id"]]
        assert name["x"] >= own["x"] - 1e-9 and name["x"] + name["w"] <= own["x"] + own["w"] + 1e-9
        assert name["y"] >= own["top"] - 1e-9
        assert name["y"] + name["h"] <= own["top"] + own["h"] + 1e-9
    m01 = labels["DEMO-TCB-M01A"]
    assert m01["y"] == pytest.approx(25.5 + reserve + (4 - reserve) / 2)


def test_a_large_pick_splits_the_bundle_into_module_cells_with_the_main_name_pill() -> None:
    """크게 뽑는 「고른 곳」(묶음 M01 둘레 — A4 1칸이 4mm 남짓)은 메인 설비명 한 줄이 묶음 폭에
    최소 글자로 들고 모듈 칸 끝 글자도 칸에 든다 — 모듈을 나눠 칸마다 끝 글자, Main 설비명은 알약
    하나(그때 「!」 를 살리는 규칙 — P2)로 그린다. 같은 묶음을 층 전체 A4 로 뽑으면 한 객체다."""
    floor = _c2_floor()
    near = _run({"plan": [_split_view(floor, "DEMO-TCB-M01", "A4", 6)]})["plan"][0]
    assert near["merged"] == []
    assert [group["name"] for group in near["groups"]] == ["DEMO-TCB-M01"]
    tails = {
        label["id"]: label["lines"]
        for label in near["units"]
        if label["id"].startswith("DEMO-TCB-M01")
    }
    assert tails == {
        "DEMO-TCB-M01A": ["A"],
        "DEMO-TCB-M01B": ["B"],
        "DEMO-TCB-M01C": ["C"],
    }
    assert _need(6, 4, ["DEMO-TCB-M01"], 6) <= near["mpu"]
    whole = _run({"plan": [{**floor, "settings": {"paper": "A4", "margin": 5}}]})["plan"][0]
    assert [bundle["key"] for bundle in whole["merged"]] == ["DEMO-TCB-M01", "DEMO-TCB-M02"]
    assert near["mpu"] > whole["mpu"]


def test_module_cells_do_not_set_the_page_count() -> None:
    """쪽 수 · 1칸은 묶음을 메인 설비 한 객체로 보고 정한다 — 칸이 좁아(0.5칸) 끝 글자가 최소 글자로
    들지 않는 묶음 하나가 층 전체를 여러 장으로 늘리지 않는다. 그 배율에서 그 묶음은 한 객체다."""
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
    group = {
        "key": "DEMO-PBD-001",
        "name": "DEMO-PBD-001",
        "x": 70,
        "top": 40,
        "w": 6,
        "h": 4,
        "names": [m["name"] for m in mods],
    }
    body = {
        "view": {"x": 0, "top": 0, "w": 100, "h": 60},
        "units": [*units, *mods],
        "groups": [group],
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "minPt": 8, "scope": "floor"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    alone = _run({"plan": [{**body, "units": units, "groups": []}]})["plan"][0]
    assert len(plan["pages"]) == len(alone["pages"]) == 1
    assert _need(0.5, 4, ["A"], 8) > plan["mpu"]
    assert [bundle["key"] for bundle in plan["merged"]] == ["DEMO-PBD-001"]
    assert plan["hidden"] == []
    assert [label["id"] for label in plan["units"] if label["id"].startswith("m")] == ["m0"]


def _narrow_cells_pick(width: float, height: float) -> dict[str, Any]:
    """「고른 곳」 A4 6pt — 합성 격자 4 × 3 곁에 6 × 4칸 묶음 하나를 0.4칸 모듈 열다섯(A ~ O)으로
    채운 층. 범위(width × height 칸)는 묶음 가운데에 두고 묶음을 온전히 감싼다."""
    mods = [
        {
            "id": f"m{k}",
            "name": f"DEMO-PBD-001{chr(65 + k)}",
            "x": 40 + 0.4 * k,
            "top": 30,
            "w": 0.4,
            "h": 4,
            "group": "DEMO-PBD-001",
            "flag": False,
            "offline": False,
        }
        for k in range(15)
    ]
    group = {
        "key": "DEMO-PBD-001",
        "name": "DEMO-PBD-001",
        "x": 40,
        "top": 30,
        "w": 6,
        "h": 4,
        "names": [m["name"] for m in mods],
    }
    return {
        "view": {"x": 43 - width / 2, "top": 32 - height / 2, "w": width, "h": height},
        "units": [*_grid_units(4, 3), *mods],
        "groups": [group],
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "minPt": 6, "margin": 5, "scope": "pick"},
        "band": [],
    }


def test_narrow_module_cells_merge_a_bundle_whose_main_name_fits() -> None:
    """한 객체 문턱의 다른 반쪽(인쇄 물음 보드 답 P1) — 메인 설비명 한 줄은 묶음 폭에 최소 글자로
    들어도 모듈 칸이 좁아 끝 글자가 칸에 최소 글자로 들지 않는 배율이면 한 객체로 그린다(범위가
    묶음을 온전히 감싼 「고른 곳」 — 메인 설비명은 상자 안, 알약 · 끝 글자 없음). 더 크게 뽑아 끝
    글자도 칸에 들면 나눠 그린다."""
    main = _need(6, 4, ["DEMO-PBD-001"], 6)
    tail = _need(0.4, 4, ["A"], 6)
    assert main < tail
    mid = _run({"plan": [_narrow_cells_pick(90, 50)]})["plan"][0]
    assert main <= mid["mpu"] < tail
    assert [bundle["key"] for bundle in mid["merged"]] == ["DEMO-PBD-001"]
    assert mid["groups"] == [] and mid["hidden"] == []
    lead = [label for label in mid["units"] if label["id"].startswith("m")]
    assert [label["id"] for label in lead] == ["m0"]
    assert "".join(lead[0]["lines"]).endswith("PBD-001")
    near = _run({"plan": [_narrow_cells_pick(70, 40)]})["plan"][0]
    assert near["mpu"] >= tail
    assert near["merged"] == []
    assert [group["name"] for group in near["groups"]] == ["DEMO-PBD-001"]
    tails = {label["id"]: label["lines"] for label in near["units"] if label["id"].startswith("m")}
    assert tails == {f"m{k}": [chr(65 + k)] for k in range(15)}


def test_a_merged_bundle_that_never_fits_is_one_left_out_main_name() -> None:
    """한 객체로도 최소 글자에 들지 않는 묶음(쪽 수 상한으로도)은 메인 설비명 하나로 빠진다 — 알림
    수 · 제목 칸 이름은 모듈 수가 아니라 메인 설비 하나다."""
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
    group = {"key": "DEMO-PBD-009", "name": "DEMO-PBD-009", "x": 60, "top": 40, "w": 0.5, "h": 0.3}
    body = {
        "view": {"x": 0, "top": 0, "w": 100, "h": 60},
        "units": [*units, *mods],
        "groups": [group],
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "scope": "floor"},
        "band": [],
    }
    plan = _run({"plan": [body]})["plan"][0]
    assert plan["hidden"] == ["m0"]
    assert plan["missing"] == {"n": 1, "names": ["DEMO-PBD-009"], "more": 0}
    assert [bundle["key"] for bundle in plan["merged"]] == ["DEMO-PBD-009"]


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
    """층 전체 A4 6pt(두 묶음 모두 한 객체) — M02 모듈에 looks 를 달고 M01 은 모두 보통. M02 B 에는
    「!」 · 운영 비가동도 단다(표지 합치기는 상자 꼴과 따로다)."""
    floor = _c2_floor()
    for unit in floor["units"]:
        unit["looks"] = []
        if unit["group"] == "DEMO-TCB-M02":
            tail = unit["id"].removeprefix("DEMO-TCB-M02")
            unit["looks"] = looks[tail]
            unit["flag"] = unit["offline"] = tail == "B"
    return {**floor, "settings": {"paper": "A4", "minPt": 6, "margin": 5}}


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
    """줄인 배율 한 객체 묶음(층 전체 A4)의 상자 꼴은 모듈 가운데 가장 무거운 상태다(배포 점검 보드
    답 D2 (다)) — 첫 모듈 꼴이 아니다. 이름 · 표지 자리 · 1칸 · 쪽은 모두 보통인 묶음과 같다(꼴은
    그리기만 바꾼다). 모두 보통인 묶음 M01 은 꼴이 없다."""
    looks, want = MIXED_LOOKS[sample]
    plan = _run({"plan": [_mixed_floor(looks)]})["plan"][0]
    plain = _run({"plan": [_mixed_floor(MIXED_LOOKS["모두 보통"][0])]})["plan"][0]
    merged = {bundle["key"]: bundle for bundle in plan["merged"]}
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
        look = next(b["look"] for b in plan["merged"] if b["key"] == "DEMO-TCB-M02")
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
        "groups": [],
        "columns": [],
        "zones": [],
        "settings": {"paper": "A4", "scope": "floor"},
        "title": {
            "words": words,
            "entries": entries,
            "values": {"asOf": "2026-12-01", "today": "2026-12-02", "assumption": False},
        },
    }


def test_a_left_out_name_is_written_in_the_title_strip_on_the_same_single_sheet() -> None:
    """빠진 설비명은 알림창만이 아니라 종이 제목 칸에도 적는다 — 「이름 빠짐 1 — DEMO-LGR-900」
    (인쇄 물음 보드 답 P4 (다)). 쪽 수 · 1칸 · 띠 높이는 빠진 호기가 없을 때와 같다(1장 그대로 —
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
    out = _run({"planBand": [_missing_body(5)]})["planBand"][0]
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
        (5, 60, "가" * 60, "fewer"),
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
    body["settings"]["paper"] = "A3"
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
