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
from typing import Any

from js_runner import run_js_json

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
  columns: ([columns, blockers, size]) => printColumnSpots(columns, blockers, () => size),
}
for (const [key, list] of Object.entries(input)) out[key] = list.map((value) => run[key](value))
process.stdout.write(JSON.stringify(out))
"""


def _run(payload: dict[str, list[Any]]) -> dict[str, list[Any]]:
    result: dict[str, list[Any]] = run_js_json(
        _RUNNER % PRINT_JS, what="레이아웃 인쇄 셈", stdin=json.dumps(payload)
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
        "canvasH": 100,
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
    """임시 기본값(결정 보드 권장안 — 사용자 답 대기)은 표 한 곳에 있다. 바꾸면 이 시험도
    바뀐다."""
    settings = _run({"settings": [None]})["settings"][0]
    assert [paper["id"] for paper in settings["papers"]] == ["A4", "A3"]
    assert settings["paper"] == "A4"
    assert settings["minPts"] == [6, 7, 8]
    assert settings["minPt"] == 7
    assert settings["margins"] == [5, 0]
    assert settings["margin"] == 5
    assert settings["scopes"] == ["floor", "pick"]
    assert settings["scope"] == "floor"
    assert settings["maxSheets"] >= 2


def test_stored_choices_outside_the_table_fall_back_to_the_defaults() -> None:
    out = _run(
        {
            "choice": [
                None,
                {"paper": "A0", "minPt": 5, "margin": 3, "scope": "fab"},
                {"paper": "A3", "minPt": 8, "margin": 0, "scope": "pick"},
                "junk",
            ]
        }
    )["choice"]
    default = {"paper": "A4", "minPt": 7, "margin": 5, "scope": "floor"}
    assert out[0] == default
    assert out[1] == default
    assert out[2] == {"paper": "A3", "minPt": 8, "margin": 0, "scope": "pick"}
    assert out[3] == default


# ------------------------------------------------------------------------------- 용지 · 1칸


def test_the_orientation_follows_the_drawing_shape() -> None:
    wide = {"x": 0, "top": 0, "w": 160, "h": 100}
    tall = {"x": 0, "top": 0, "w": 60, "h": 120}
    out = _run({"orient": [[wide, "A3", 5, 14], [tall, "A3", 5, 14], [wide, "A4", 0, 14]]})[
        "orient"
    ]
    assert out[0] == {"w": 420, "h": 297, "landscape": True}
    assert out[1] == {"w": 297, "h": 420, "landscape": False}
    assert out[2]["landscape"] is True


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
    pages = plan["cols"] * plan["rows"]
    assert 1 < pages <= 9
    assert len(plan["pages"]) == pages
    assert plan["hidden"] == []
    assert all(label["pt"] >= 8 for label in plan["units"])
    # 쪽마다 겹쳐 덮는다 — 첫 쪽과 끝 쪽이 범위 양 끝에 닿는다.
    first, last = plan["pages"][0]["window"], plan["pages"][-1]["window"]
    assert first["x"] == 0 and first["top"] == 0
    assert abs(last["x"] + last["w"] - 160) < 1e-6 and abs(last["top"] + last["h"] - 100) < 1e-6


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
        "canvasH": 100,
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
        "canvasH": 100,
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
        "canvasH": 100,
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
        "canvasH": 100,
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
