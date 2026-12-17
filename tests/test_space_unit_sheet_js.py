# Purpose: Space 「호기 정보」 창의 필터 판정·고른 호기 줄·강조 대상(편집기 JS)을 node 로 검사한다.

"""2026-11-03 사용자 요청 — 고른 호기의 칸을 도면 위 창으로, 거꾸로 칸 필터 → 맞는 호기 목록 → 도면
강조.

판정은 `editor.js` 의 `// <unit-sheet>` 구획이고(자연 정렬은 `// <module-tiling>` 의
`naturalCompare`) node 로 떼어 돌린다(node·bun 이 없으면 건너뛰고 CI 에서는 실패 —
`test_space_module_group._node`). 고른 호기 줄 차례는 파이썬 `space_layout.picked_unit_rows` 와 같은
입력으로 대조하고, 표 재료는 파이썬 `unit_sheet` 가 만든 것을 그대로 넣는다. 창 그리기·끌기·강조
칠하기의 둘레는 자산 글자로 붙잡고 실제 동작은 브라우저로 본다.
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any

import pandas as pd
from test_space_layout_edit import _master
from test_space_module_group import _node

from capa_simulation.components import space_layout_editor
from capa_simulation.components.space_layout import FLOOR_TABLE_COLUMNS, picked_unit_rows
from capa_simulation.services.space_unit_sheet import floor_csv, unit_sheet

ASSETS = space_layout_editor._ASSETS
JS = (ASSETS / "editor.js").read_text(encoding="utf-8")
CSS = (ASSETS / "editor.css").read_text(encoding="utf-8")
HTML = (ASSETS / "editor.html").read_text(encoding="utf-8")
_SHEET = re.compile(r"// <unit-sheet>\n(?P<body>.*?)\n\s*// </unit-sheet>", re.S)
_TILING = re.compile(r"// <module-tiling>\n(?P<body>.*?)\n\s*// </module-tiling>", re.S)

_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const ids = (rows) => rows.map((row) => row.id)
const hits = (set) => (set === null ? null : [...set].sort())
process.stdout.write(JSON.stringify({
  matches: (input.matches || []).map((c) => ids(sheetMatch(c.rows, c.columns, c.filters, c.skip))),
  values: (input.values || []).map((c) => distinctValues(c.rows, c.index, c.type)),
  picked: (input.picked || []).map((c) => ids(pickedRows(c.rows, c.id))),
  many: (input.many || []).map((c) => ids(pickedRowsMany(c.rows, c.ids))),
  shown: (input.shown || []).map((c) => {
    const pick = sheetPickIds(c.ids, c.view)
    return [pick, ids(pickedRowsMany(c.rows, pick))]
  }),
  rowPicks: (input.rowPicks || []).map((c) => sheetRowPick(c.selection, c.id, c.keep)),
  hits: (input.hits || []).map((c) => hits(sheetHits(c.rows, c.columns, c.filters))),
  active: (input.active || []).map((c) => sheetActive(c.columns, c.filters)),
  ranges: (input.ranges || []).map((c) => inRange(c.value, c.rule, c.type)),
  keys: (input.keys || []).map((value) => [sheetKey(value), sheetText(value)]),
  clamps: (input.clamps || []).map((c) => clampSheet(c.win, c.def, c.w, c.h, 360, 200, 34)),
  wins: (input.wins || []).map((raw) => storedSheetWin(raw)),
  states: (input.states || []).map((raw) => storedSheetState(raw)),
  clears: (input.clears || []).map((c) => clearOfSheet(c.stage, c.win, c.rect)),
  csvs: (input.csvs || []).map((c) => sheetCsv(c.columns, c.rows)),
  guards: (input.guards || []).map((text) => sheetGuardText(text)),
  csvHidden: (input.csvHidden || []).map((sheet) => sheetCsvHidden(sheet)),
}))
"""


def _run(payload: dict[str, Any]) -> dict[str, Any]:
    sheet = _SHEET.search(JS)
    tiling = _TILING.search(JS)
    assert sheet, "editor.js 에 // <unit-sheet> 구획이 없습니다"
    assert tiling, "editor.js 에 // <module-tiling> 구획이 없습니다"
    return _node(tiling.group("body") + "\n" + sheet.group("body") + _RUNNER, payload)


COLUMNS = [
    {"name": "공정소분류", "type": "text"},
    {"name": "설비명", "type": "text"},
    {"name": "투자Capa", "type": "number"},
    {"name": "반입일정", "type": "date"},
    {"name": "도면", "type": "text"},
]


def _row(unit: str, process: Any, capa: Any, arrival: Any, place: str = "배치") -> dict[str, Any]:
    return {"id": unit, "group": None, "cells": [process, unit, capa, arrival, place]}


ROWS = [
    _row("EQ-01", "DAF Attach", 120.0, "2026-10-01"),
    _row("EQ-02", "daf attach ", 80.0, "2026-12-15"),
    _row("EQ-03", "Saw", None, None, "미배치"),
    _row("EQ-04", None, "TBD", "2027-02-01"),
    _row("EQ-05", "Saw", 200.0, "2026-11-30", "레이아웃 제외"),
]


def test_columns_and_and_values_or_with_blanks_case_and_ranges() -> None:
    """칸 안은 OR(고른 값 가운데 하나), 칸끼리는 AND. 글은 대소문자·앞뒤 공백을 가리지 않고, 빈 값은
    열쇠 ''(「(빈칸)」). 숫자·날짜 범위는 양 끝 포함이고 빈 끝은 열림 — 범위가 걸리면 빈 값·수가
    아닌 글은 맞지 않는다. `skip` 칸의 필터는 보지 않는다(그 칸 값 목록을 셀 때)."""
    cases: list[dict[str, Any]] = [
        {"filters": {}},
        {"filters": {"공정소분류": {"values": ["daf attach"]}}},
        {"filters": {"공정소분류": {"values": ["daf attach", ""]}}},
        {"filters": {"공정소분류": {"values": ["saw"]}, "도면": {"values": ["배치"]}}},
        {"filters": {"투자Capa": {"from": "100"}}},
        {"filters": {"투자Capa": {"from": "80", "to": "120"}}},
        {"filters": {"반입일정": {"from": "2026-11-01", "to": "2026-12-31"}}},
        {"filters": {"반입일정": {"to": "2026-11-30"}}},
        {"filters": {"투자Capa": {"values": ["tbd"]}}},
        {"filters": {"공정소분류": {"values": []}}},
        {"filters": {"공정소분류": {"values": ["saw"]}, "반입일정": {"from": "2026-12-01"}}},
        {"filters": {"공정소분류": {"values": ["saw"]}}, "skip": "공정소분류"},
        {"filters": {"없는 칸": {"values": ["x"]}}},
    ]
    result = _run(
        {"matches": [{"rows": ROWS, "columns": COLUMNS, "skip": None, **case} for case in cases]}
    )
    assert result["matches"] == [
        ["EQ-01", "EQ-02", "EQ-03", "EQ-04", "EQ-05"],
        ["EQ-01", "EQ-02"],
        ["EQ-01", "EQ-02", "EQ-04"],
        [],
        ["EQ-01", "EQ-05"],
        ["EQ-01", "EQ-02"],
        ["EQ-02", "EQ-05"],
        ["EQ-01", "EQ-05"],
        ["EQ-04"],
        [],
        [],
        ["EQ-01", "EQ-02", "EQ-03", "EQ-04", "EQ-05"],
        ["EQ-01", "EQ-02", "EQ-03", "EQ-04", "EQ-05"],
    ]


def test_saw_on_the_drawing_matches_only_the_placed_one() -> None:
    """「Saw」 이면서 도면 「배치」 — 둘 다 맞는 줄은 없다(EQ-03 은 미배치, EQ-05 는 레이아웃
    제외)."""
    rows = [*ROWS, _row("EQ-06", "SAW", 10.0, "2026-09-01")]
    result = _run(
        {
            "matches": [
                {
                    "rows": rows,
                    "columns": COLUMNS,
                    "filters": {"공정소분류": {"values": ["saw"]}, "도면": {"values": ["배치"]}},
                    "skip": None,
                }
            ]
        }
    )
    assert result["matches"] == [["EQ-06"]]


def test_value_lists_group_case_count_and_put_blanks_last() -> None:
    """값 목록 — 대소문자만 다른 글은 한 항목(처음 만난 꼴), 개수, 빈 값은 「(빈칸)」 맨 뒤. 숫자
    칸은 수 차례이고 수가 아닌 글은 수 뒤다."""
    result = _run(
        {
            "values": [
                {"rows": ROWS, "index": 0, "type": "text"},
                {"rows": ROWS, "index": 2, "type": "number"},
                {"rows": ROWS, "index": 3, "type": "date"},
            ]
        }
    )
    process, capa, arrival = result["values"]
    assert process == [
        {"key": "daf attach", "text": "DAF Attach", "count": 2},
        {"key": "saw", "text": "Saw", "count": 2},
        {"key": "", "text": "(빈칸)", "count": 1},
    ]
    assert [value["text"] for value in capa] == ["80", "120", "200", "TBD", "(빈칸)"]
    assert [value["key"] for value in arrival] == [
        "2026-10-01",
        "2026-11-30",
        "2026-12-15",
        "2027-02-01",
        "",
    ]


def test_ranges_keys_and_shown_text() -> None:
    result = _run(
        {
            "ranges": [
                {"value": 5.0, "rule": {}, "type": "number"},
                {"value": None, "rule": {"from": "1"}, "type": "number"},
                {"value": "TBD", "rule": {"to": "9"}, "type": "number"},
                {"value": 9.0, "rule": {"to": "9"}, "type": "number"},
                {"value": 9.0, "rule": {"from": "x"}, "type": "number"},
                {"value": "2026-01-01", "rule": {"from": "2026-01-01"}, "type": "date"},
                {"value": "언젠가", "rule": {"from": "2026-01-01"}, "type": "date"},
                {"value": None, "rule": {"from": " ", "to": ""}, "type": "date"},
            ],
            "keys": [None, "", "  Ab ", 3.0, 2.346, "2026-01-02"],
        }
    )
    assert result["ranges"] == [True, False, False, True, False, True, False, True]
    assert result["keys"] == [
        ["", ""],
        ["", ""],
        ["ab", "Ab"],
        ["3", "3"],
        ["2.346", "2.35"],
        ["2026-01-02", "2026-01-02"],
    ]


def test_picked_rows_follow_the_python_rule_for_modules_and_names() -> None:
    """고른 호기의 줄 — 파이썬 `picked_unit_rows` 와 같은 입력·같은 차례(모듈이면 같은 Main 설비
    줄 전부, 누른 것이 첫 줄, 나머지 자연 정렬 · 설비명 앞뒤 공백을 걷는다 · 없는 설비는 빈 목록).
    표 재료는 파이썬 `unit_sheet` 가 만든 그대로다."""
    module = {"Main 설비": "MOD-1"}
    rows = _master(
        {**module, "설비명": "MOD-1C"},
        {**module, "설비명": "MOD-10"},
        {**module, "설비명": "MOD-1A"},
        {**module, "설비명": "MOD-1D", "X좌표": None},
        {**module, "설비명": "MOD-2"},
        {**module, "설비명": "MOD-1B"},
        {"설비명": " LONE "},
        {"Main 설비": " OTHER ", "설비명": "OT-1"},
        {"Main 설비": "OTHER", "설비명": "OT-2"},
    )
    sheet = unit_sheet(rows, columns=FLOOR_TABLE_COLUMNS, place_of={})
    asked = ["MOD-1B", "MOD-10", "EQ-01", "LONE", "OT-2", "GONE"]
    result = _run({"picked": [{"rows": sheet["rows"], "id": unit} for unit in asked]})
    expected = [
        [str(name).strip() for name in picked_unit_rows(rows, unit)["설비명"]] for unit in asked
    ]
    assert result["picked"] == expected
    assert expected[0] == [
        "MOD-1B",
        "MOD-1A",
        "MOD-1C",
        "MOD-1D",
        "MOD-2",
        "MOD-10",
    ]
    assert expected[-1] == []


def test_many_picked_units_join_in_order_without_repeats() -> None:
    rows = [
        {"id": "A-1", "group": "A", "cells": []},
        {"id": "A-2", "group": "A", "cells": []},
        {"id": "B", "group": None, "cells": []},
        {"id": "C", "group": None, "cells": []},
    ]
    result = _run(
        {
            "many": [
                {"rows": rows, "ids": ["C", "A-2", "A-1", "B"]},
                {"rows": rows, "ids": []},
                {"rows": rows, "ids": ["GONE", "B"]},
            ]
        }
    )
    assert result["many"] == [["C", "A-2", "A-1", "B"], [], ["B"]]


def test_the_viewer_picked_tab_counts_and_lists_the_same_one_unit() -> None:
    """「고른 호기」 탭의 머리 「고른 호기 n개 · m줄」 · 탭 수 · 줄은 같은 id(`sheetPickIds`)에서
    센다 — 층 보기는 여러 대를 골라도 앞의 하나(기준 — 마지막에 누른 것, 호기 정보 줄 · 필요 단축
    칸과 같은 호기)라 「고른 호기 1개」, 배치 편집은 고른 것 모두다. 모듈 묶음은 그 묶음 줄 전부."""
    rows = [
        {"id": "A-1", "group": "A", "cells": []},
        {"id": "A-2", "group": "A", "cells": []},
        {"id": "B", "group": None, "cells": []},
        {"id": "C", "group": None, "cells": []},
    ]
    result = _run(
        {
            "shown": [
                {"rows": rows, "ids": ["C", "B"], "view": True},
                {"rows": rows, "ids": ["A-2", "C"], "view": True},
                {"rows": rows, "ids": ["C", "B"], "view": False},
                {"rows": rows, "ids": [], "view": True},
            ]
        }
    )
    assert result["shown"] == [
        [["C"], ["C"]],
        [["A-2"], ["A-2", "A-1"]],
        [["C", "B"], ["C", "B"]],
        [[], []],
    ]
    render = JS[JS.index("  function renderSheet(fromUser) {") :]
    render = render[: render.index("    const chipKey = ")]
    assert "const ids = sheetPickIds(pickedUnitIds(), VIEW)" in render
    assert "const picked = pickedRowsMany(rows, ids)" in render
    assert "`고른 호기 ${ids.length}개 · ${picked.length}줄`" in render
    assert render.count("const ids = ") == 1


def test_a_row_press_in_the_picked_tab_keeps_the_picked_rows() -> None:
    """칸을 고치는 배치 편집의 「고른 호기」 탭에 둘 이상을 고른 채 줄을 누르면
    고른 것을 좁히지 않고 누른 호기를 앞(기준)에만 세운다. 보이는 줄 모음(표 열쇠 — 정렬한 id)이
    그대로라 표를 다시 그리지 않아, 같은 자리의 두 번째 누름이 그 칸을 연다(좁히면 다른 줄이 그
    자리에 섰다). 같은 묶음의 다른 모듈 줄을 눌러도 같다. 보기 화면 · 「필터」 탭은 누른 호기
    하나다."""
    rows = [
        {"id": "EQ-01", "group": None, "cells": []},
        {"id": "M-A", "group": "M", "cells": []},
        {"id": "M-B", "group": "M", "cells": []},
        {"id": "M-C", "group": "M", "cells": []},
        {"id": "EQ-02", "group": None, "cells": []},
    ]
    picked = ["EQ-01", "M-A"]
    result = _run(
        {
            "rowPicks": [
                {"selection": picked, "id": "M-C", "keep": True},
                {"selection": picked, "id": "EQ-01", "keep": True},
                {"selection": picked, "id": "M-C", "keep": False},
            ]
        }
    )
    kept, again, narrowed = result["rowPicks"]
    assert kept == ["M-C", "EQ-01", "M-A"]
    assert again == ["EQ-01", "M-A"]
    assert narrowed == ["M-C"]
    shown = _run({"many": [{"rows": rows, "ids": ids} for ids in (picked, kept, narrowed)]})
    before, after, alone = (sorted(ids) for ids in shown["many"])
    assert after == before == ["EQ-01", "M-A", "M-B", "M-C"]
    assert alone != before
    go = JS[JS.index("  function goToUnit(id) {") : JS.index("  function setRule(")]
    assert "const keep = Boolean(SHEET_EDIT && S.sheetState && S.sheetState.tab === 'picked')" in go
    assert "setSelection(sheetRowPick(picked, id, keep), id)" in go
    # 표 열쇠는 칸을 고치는 배치 편집에서 보이는 줄 id 모음(정렬)이다 — 고른 차례 · 기준이 바뀌어도
    # 같다.
    assert "const pickKey = SHEET_EDIT ? shown.map((row) => row.id).sort() : ids" in JS


def test_the_drawing_highlights_only_while_a_filter_is_on() -> None:
    """강조 대상 — 필터가 하나도 없으면 null(강조 없음), 있으면 맞는 줄의 id(빈 묶음이면 모두
    흐림). 걸린 칸은 이 표에 있는 칸만 센다."""
    result = _run(
        {
            "hits": [
                {"rows": ROWS, "columns": COLUMNS, "filters": {}},
                {"rows": ROWS, "columns": COLUMNS, "filters": {"공정소분류": {"values": ["saw"]}}},
                {"rows": ROWS, "columns": COLUMNS, "filters": {"공정소분류": {"values": []}}},
                {"rows": ROWS, "columns": COLUMNS, "filters": {"없는 칸": {"values": []}}},
            ],
            "active": [
                {"columns": COLUMNS, "filters": {"도면": {"values": []}, "투자Capa": {"to": "9"}}},
                {"columns": COLUMNS, "filters": {"반입일정": {"from": ""}, "없는 칸": {"to": "1"}}},
            ],
        }
    )
    assert result["hits"] == [None, ["EQ-03", "EQ-05"], [], None]
    assert result["active"] == [["투자Capa", "도면"], []]


def test_the_window_stays_inside_the_editor_body() -> None:
    """창 자리·크기 — 최소 360×200(몸이 더 작으면 몸), 몸보다 크지 않고, 창 전체가 몸 안이다(접힌
    창은 제목 줄 높이만). 값이 없으면 처음 자리(무대 왼쪽 아래)."""
    default = {"x": 228, "y": 400, "w": 720, "h": 320}
    result = _run(
        {
            "clamps": [
                {"win": {}, "def": default, "w": 1200, "h": 728},
                {
                    "win": {"x": 900, "y": 600, "w": 500, "h": 300},
                    "def": default,
                    "w": 1200,
                    "h": 728,
                },
                {
                    "win": {"x": -40, "y": -9, "w": 100, "h": 50},
                    "def": default,
                    "w": 1200,
                    "h": 728,
                },
                {"win": {"x": 10, "y": 10, "w": 900, "h": 900}, "def": default, "w": 600, "h": 300},
                {"win": {"x": 0, "y": 700, "min": True}, "def": default, "w": 1200, "h": 728},
                {"win": {}, "def": default, "w": 300, "h": 150},
            ]
        }
    )
    assert result["clamps"] == [
        {"x": 228, "y": 400, "w": 720, "h": 320},
        {"x": 700, "y": 428, "w": 500, "h": 300},
        {"x": 0, "y": 0, "w": 360, "h": 200},
        {"x": 0, "y": 0, "w": 600, "h": 300},
        {"x": 0, "y": 694, "w": 720, "h": 320},
        {"x": 0, "y": 0, "w": 300, "h": 150},
    ]


def test_stored_window_and_state_are_read_defensively() -> None:
    """저장값 — 꼴이 다르면 기본(창 자리는 None → 처음 자리, 상태는 닫힘·「고른 호기」·강조 켬·필터
    없음). 필터는 칸마다 글 열쇠 목록·범위 글만 남기고 걸린 것이 없는 칸은 뺀다."""
    result = _run(
        {
            "wins": ["", "[1]", "nope", '{"x": 10, "y": "a", "w": 400, "h": null, "min": true}'],
            "states": [
                None,
                '{"open": true, "tab": "filter", "hl": false, "filters": {"공정소분류": '
                '{"values": ["saw", 3, ""]}, "반입일정": {"from": " 2026-01-01 ", "to": 5}, '
                '"빈": {"from": "  "}, "틀림": 7}}',
                '{"tab": "other", "filters": []}',
            ],
        }
    )
    empty = {"x": None, "y": None, "w": None, "h": None, "min": False}
    assert result["wins"] == [
        empty,
        empty,
        empty,
        {"x": 10, "y": None, "w": 400, "h": None, "min": True},
    ]
    assert result["states"] == [
        {"open": False, "tab": "picked", "hl": True, "filters": {}},
        {
            "open": True,
            "tab": "filter",
            "hl": False,
            "filters": {
                "공정소분류": {"values": ["saw", ""]},
                "반입일정": {"from": "2026-01-01"},
            },
        },
        {"open": False, "tab": "picked", "hl": True, "filters": {}},
    ]


# ---------------------------------------------------------------- 둘레(자산 글자)


def test_units_carry_a_filter_ring_and_the_dim_multiplies_with_the_shortening_dim() -> None:
    """호기마다 테 부품(`.sle-filter-ring`, 보기·편집 모두)을 만들고 선택 후광보다 바깥에 둔다.
    강조는 class 둘이고 흐림은 필요 단축 흐림과 곱해진다. 색은 팔레트 변수다."""
    build = JS[
        JS.index("  function buildGroup(item) {") : JS.index("  function paintUnit(group, item) {")
    ]
    assert "el('rect', { class: 'sle-filter-ring', rx: 0.8 })" in build
    assert build.index("group.append(el('rect', { class: 'sle-filter-ring'") > build.index(
        "} else {"
    )
    assert "paintFilter(group, item.id)" in build
    assert "const FILTER_GAP_PX = 5" in JS and "const HALO_GAP_PX = 3" in JS
    assert "const gap = FILTER_GAP_PX * upp" in JS
    assert ".sle-unit.is-filter-hit .sle-filter-ring {" in CSS
    assert "stroke: var(--sle-filter-ring); stroke-width: 2.5;" in CSS
    assert ".sle-unit.is-filter-out { opacity: var(--sle-filter-dim-opacity); }" in CSS
    assert (
        ".sle.is-view .sle-unit.is-dim.is-filter-out { opacity: calc(var(--sle-short-dim-opacity) "
        "* var(--sle-filter-dim-opacity)); }"
    ) in CSS
    palette = space_layout_editor._palette()
    assert {"filter-ring", "filter-dim-opacity"} <= set(palette)


def test_the_window_lives_in_the_editor_and_never_reaches_python() -> None:
    """창은 편집기 몸 안 겹친 창이고(FAB 에는 없음 — `sle-floor-only`), 자리·크기·접힘은
    localStorage, 열림·탭·필터·강조는 sessionStorage 다(읽기·쓰기 모두 try). 필터를 고쳐도
    `setStateValue`·`setTriggerValue` 를 부르지 않는다. 창 안 키는 도면 단축키로 새지 않는다."""
    body = HTML[HTML.index('<div class="sle-body">') : HTML.index('<div class="sle-resize"')]
    assert '<section class="sle-sheet sle-floor-only" id="sle-sheet" role="region"' in body
    assert 'aria-label="호기 정보" hidden>' in body
    toolbar = HTML[HTML.index('<div class="sle-toolbar">') : HTML.index('<div class="sle-body">')]
    assert toolbar.index("sle-sheet-toggle sle-floor-only") < toolbar.index('class="sle-lock"')
    assert "const SHEET_WIN_KEY = 'capa.space.sheet.win.v1'" in JS
    assert "const SHEET_STATE_KEY = 'capa.space.sheet.state.v1'" in JS
    state = JS[JS.index("  function sheetLoad() {") : JS.index("  adoptSheet()\n  renderSheet()")]
    assert "window.sessionStorage.getItem(SHEET_STATE_KEY)" in state
    assert "window.localStorage.getItem(SHEET_WIN_KEY)" in state
    assert state.count("try {") >= 4
    assert "setStateValue" not in state and "setTriggerValue" not in state
    assert "event.stopPropagation()" in state[state.index("sheetBox.onkeydown") :]
    # 상태 줄을 고칠 때마다 창도 맞춘다(보기·편집 둘 다).
    status = JS[JS.index("  function updateStatus() {") : JS.index("  // 이름 칸(호기 `이름`")]
    assert status.count("renderSheet()") == 2
    # 호기를 두 번 누르면 「고른 호기」 를 연다 — 빈 곳은 보기에서 확대/전체 보기 그대로.
    dbl = JS[JS.index("  svg.ondblclick = (event) => {") : JS.index("  host.onkeyup = ")]
    assert dbl.index("openSheet('picked')") < dbl.index("if (!VIEW) return")
    assert "zoomAt(2.5, toUser(event))" in dbl


def test_the_editor_place_column_follows_the_unapplied_edit() -> None:
    """배치 편집의 「도면」 칸은 브라우저가 쥔 편집이다 — 트레이로 뺀 호기는 미배치, 다른 층으로
    보낸 호기는 「→ 그 층」. 보기는 받은 그대로다."""
    rows = JS[JS.index("  function sheetRows() {") : JS.index("  function pickedUnitIds() {")]
    assert "if (VIEW || sheet.placeIdx < 0) return sheet.rows" in rows
    assert "item.moveTo ? `→ ${item.moveTo}` : onCanvas(item) ? '배치' : '미배치'" in rows


def test_python_sheet_cells_line_up_with_the_js_columns() -> None:
    """파이썬 표 재료는 칸 수와 줄의 값 수가 같고 「도면」 이 끝 칸이다 — JS `placeIdx` 가 이름으로
    찾는다."""
    rows = _master({"설비명": "EQ-09", "레이아웃표시": "N"})
    sheet = unit_sheet(pd.concat([rows]), columns=FLOOR_TABLE_COLUMNS, place_of={"EQ-01": "배치"})
    assert all(len(row["cells"]) == len(sheet["columns"]) for row in sheet["rows"])
    assert sheet["columns"][-1] == {"name": "도면", "type": "text"}
    assert "SHEET_PLACE = '도면'" in JS


def test_a_unit_under_the_window_moves_to_the_widest_free_band() -> None:
    """목록 줄로 간 호기가 창 밑에 들면 무대에서 창이 덮지 않은 가장 넓은 띠의 가운데로 민다 — 창이
    무대 아래쪽이면 위 띠, 오른쪽 위면 왼쪽 띠. 창이 무대와 겹치지 않거나 호기가 창 밖이면
    그대로."""

    def box(left: float, top: float, right: float, bottom: float) -> dict[str, float]:
        return {"left": left, "top": top, "right": right, "bottom": bottom}

    stage = box(0, 0, 1000, 600)
    result = _run(
        {
            "clears": [
                {"stage": stage, "win": box(8, 280, 728, 592), "rect": box(480, 280, 520, 320)},
                {"stage": stage, "win": box(600, 0, 1000, 600), "rect": box(700, 100, 740, 140)},
                {"stage": stage, "win": box(8, 280, 728, 592), "rect": box(480, 100, 520, 140)},
                {"stage": stage, "win": box(1100, 0, 1400, 600), "rect": box(480, 280, 520, 320)},
            ]
        }
    )
    assert result["clears"] == [
        {"dx": 0, "dy": 160},
        {"dx": 420, "dy": -180},
        None,
        None,
    ]


def test_the_shown_rows_csv_quotes_like_python_and_keeps_the_window_values() -> None:
    """「CSV」 의 「보이는 줄」(`sheetCsv` — 2026-11-04 Space 결정 보드 답) — 창의 칸 이름이 머리,
    값은 창이 받은 그대로(날짜 글 · 수 글 · 빈 값은 빈칸 — 수식 꼴 글은 아래 시험)이고 쉼표 ·
    큰따옴표 · 줄바꿈이 든 칸만 큰따옴표로 싼다(파이썬 `csv` QUOTE_MINIMAL · LF 와 같은 글). 엑셀이
    다시 읽으면 같은 칸이다."""
    rows = [
        *ROWS,
        _row("EQ-06", 'Saw, "B"', 12.5, "2026-01-02", "줄\n바꿈"),
    ]
    (got,) = _run({"csvs": [{"columns": COLUMNS, "rows": rows}]})["csvs"]
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow([column["name"] for column in COLUMNS])
    for row in rows:
        writer.writerow(
            [
                "" if cell is None else (f"{cell:g}" if isinstance(cell, float) else cell)
                for cell in row["cells"]
            ]
        )
    assert got == buffer.getvalue()
    back = list(csv.reader(io.StringIO(got)))
    assert back[-1] == ['Saw, "B"', "EQ-06", "12.5", "2026-01-02", "줄\n바꿈"]
    assert back[4][0] == "" and back[3][2] == ""


def test_the_shown_rows_csv_guards_formula_text_like_the_all_columns_csv() -> None:
    """「보이는 줄」 도 내려받는 CSV 의 Excel 지킴을 거친다 — 글 칸 꼴은 사례 표(파이썬 `excel_csv`
    · 새 화면 `excelCsv` 와 같은 파일) 그대로이고, 같은 호기를 「도면에 선 호기 · 모든 칸」
    (`floor_csv`)과 같은 글로 낸다. 머리도 지키고 수 칸의 음수는 그대로 둔다."""
    cases = json.loads(
        (Path(__file__).parent / "fixtures" / "excel_csv_cases.json").read_text(encoding="utf-8")
    )["cases"]
    assert len(cases) > 10
    guards = _run({"guards": [case["value"] for case in cases]})["guards"]
    assert dict(zip([case["note"] for case in cases], guards, strict=True)) == {
        case["note"]: case["text"] for case in cases
    }

    frame = pd.DataFrame(
        {"설비명": ["=1+1", "-PKG", "'=x"], "-비고": ['=HYPERLINK("u")', "-", "보통"]}
    )
    columns = [{"name": name, "type": "text"} for name in frame.columns]
    rows = [
        {"id": str(number), "group": None, "cells": cells}
        for number, cells in enumerate(frame.to_numpy().tolist())
    ]
    numbers = [{"id": "n", "group": None, "cells": [-1.5, "-5"]}]
    shown, negative = _run(
        {"csvs": [{"columns": columns, "rows": rows}, {"columns": columns, "rows": numbers}]}
    )["csvs"]
    # 파이썬 쪽 줄끝은 서버 운영체제를 따른다(Windows 는 CRLF) — 줄끝만 맞춰 견준다.
    whole = floor_csv(frame, building="C1", floor="1F")["text"].replace("\r\n", "\n")
    assert shown == whole
    assert shown.splitlines()[1] == '\'=1+1,"\'=HYPERLINK(""u"")"'
    assert negative.splitlines() == ["설비명,'-비고", "-1.5,-5"]


def test_the_csv_button_lives_in_the_window_and_downloads_in_the_browser() -> None:
    """「CSV」 는 창 제목 줄 단추와 두 줄 펼침(도면에 선 호기 · 보이는 줄)이다 — 옛 도면 아래
    내려받기 줄을 걷었다(같은 일을 두 자리에 두지 않는다). 도면에 선 호기는 파이썬이 지은 글(data
    `sheet.csv` — 옛 내려받기와 같은 줄 · 칸이라 창의 미배치 · 레이아웃 제외 줄은 없다 — 재검 c-5
    로 이름을 맞춤)을, 보이는 줄은 지금 탭의 줄(`S.sheetShown`)을 창의 칸으로 지어 BOM + UTF-8 Blob
    으로 내려받는다. 파이썬으로 아무것도 보내지 않는다. 접힌 창에서 누르면 창을 편다. Esc 는 펼침을
    먼저 닫는다. 제목 줄 빈 칸은 도구 줄 빈 칸(보기에서 숨음)과 따로라 보기에서도 CSV · 접기 ·
    닫기가 오른쪽 끝이고, 펼침은 단추 오른쪽 끝에 맞춰 선다(재검 b-2 — 보기에서 펼침이 단추와 300px
    떨어졌다)."""
    head = HTML[
        HTML.index('<div class="sle-sheet-head"') : HTML.index('<div class="sle-sheet-main">')
    ]
    assert head.index('class="sle-sheet-gap"') < head.index('class="sle-sheet-csv"')
    assert head.index('class="sle-sheet-csv"') < head.index('class="sle-sheet-min"')
    assert 'class="sle-spacer"' not in head
    assert ".sle-sheet-gap { flex: 1 1 auto; min-width: 0; }" in CSS
    assert 'aria-haspopup="menu"' in head and 'aria-controls="sle-sheet-csvmenu"' in head
    menu = HTML[HTML.index('class="sle-sheet-csvmenu"') : HTML.index('<div class="sle-sheet-menu"')]
    assert 'data-csv="all"' in menu and 'data-csv="shown"' in menu and 'role="menu"' in menu
    assert ">도면에 선 호기 · 모든 칸</button>" in menu and "층 전체" not in menu
    adopt = JS[JS.index("  function adoptSheet() {") : JS.index("  function sheetRows() {")]
    assert "typeof SHEET.csv.text === 'string' && typeof SHEET.csv.file === 'string'" in adopt
    render = JS[
        JS.index("  function renderSheet(fromUser) {") : JS.index("  function drawSheetTable(")
    ]
    assert "S.sheetShown = shown" in render
    # 잘린 줄 수는 값 「n줄 더 있음」 이고 모든 줄을 받는 자리는 풍선이다 — 빈 결과 · 잘림 줄에
    # 하는 법 꼬리를 달지 않는다(설계 규칙 UI-TXT-03 · UI-TXT-04).
    assert "`${S.sheet.cut}줄 더 있음`" in render and "아래 층 CSV" not in JS
    assert "「CSV」 → 「도면에 선 호기 · 모든 칸」" in render
    for tail in ("로 보세요", "필터를 바꾸세요", "호기를 누르세요"):
        assert tail not in render, tail
    assert "'맞는 호기가 없습니다.'" in render and "'고른 호기가 없습니다.'" in render
    csv_part = JS[JS.index("  function closeCsvMenu(") : JS.index("  if (sheetBox) {")]
    assert (
        "sheetCsvMenu.style.right = `${Math.max(0, Math.round(inner - anchor.right))}px`"
        in csv_part
    )
    assert "new Blob([`\\ufeff${text}`], { type: 'text/csv;charset=utf-8' })" in csv_part
    assert "saveCsv(sheet.csv.text, sheet.csv.file)" in csv_part
    assert "saveCsv(sheetCsv(sheet.columns, S.sheetShown), `${base}_보이는줄.csv`)" in csv_part
    assert "if (S.sheetWin.min) {" in csv_part
    assert "setStateValue" not in csv_part and "setTriggerValue" not in csv_part
    keys = _escape_sheet_source()
    assert keys.index("if (!sheetCsvMenu.hidden) closeCsvMenu(true)") < keys.index(
        "else if (S.sheetMenu) closeMenu(true)"
    )
    assert ".sle-sheet.is-min .sle-sheet-csvmenu { display: none; }" in CSS.replace(
        ".sle-sheet.is-min .sle-sheet-menu,\n", ""
    )


def run_csv_hidden(sheets: list[Any]) -> list[bool]:
    """편집기의 「CSV」 감춤 판정(`sheetCsvHidden`)을 data `sheet` 들에 돌린다(등급 시험도 쓴다)."""
    got: list[bool] = _run({"csvHidden": sheets})["csvHidden"]
    return got


_CSV_GUARD_RUNNER = """
const log = []
let S
const sheetBox = { getBoundingClientRect: () => ({ left: 0 }), clientLeft: 0, clientWidth: 600 }
const sheetCsvButton = {
  setAttribute: (name, value) => log.push(`${name}=${value}`),
  getBoundingClientRect: () => ({ right: 500 }),
  focus: () => log.push('button-focus'),
}
const sheetCsvMenu = { hidden: true, style: {} }
const sheetCsvAll = { disabled: false, focus: () => log.push('all-focus') }
const sheetCsvShown = { disabled: false, focus: () => log.push('shown-focus') }
const setText = () => {}
const closeMenu = () => {}
const sheetSaveWin = () => {}
const layoutSheet = () => {}
const renderSheet = () => {}
const saveCsv = (text, file) => log.push(`save:${file}`)
%s
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8')).cases
const out = cases.map((c) => {
  log.length = 0
  sheetCsvMenu.hidden = true
  S = { sheet: c.sheet, sheetShown: c.shown, sheetWin: { min: false } }
  openCsvMenu()
  const opened = !sheetCsvMenu.hidden
  downloadCsv('all')
  downloadCsv('shown')
  return { opened, saved: log.filter((line) => line.startsWith('save:')) }
})
process.stdout.write(JSON.stringify({ out }))
"""


def test_below_the_download_grade_the_csv_button_menu_and_download_stay_out() -> None:
    """설비 화면 내려받기 등급 밖이면 파이썬이 data `sheet.csvHidden` 을 싣고 「모든 칸」 글은
    싣지 않는다(2026-11-18 접속 등급). 「보이는 줄」 은 창이 받은 줄로 브라우저가 짓는 내려받기라
    단추 · 펼침 · 내려받기가 한 판정(`sheetCsvHidden`)을 본다 — 단추 감춤만 믿지 않는다. 단추는
    마운트마다 양쪽으로 적고(「이 등급으로 보기」 를 끝내면 다시 선다), 편집기 단추 서식
    (`.sle button { display: inline-flex }`)이 `[hidden]` 을 덮지 않게 그 단추의 `[hidden]` 규칙이
    있다(E2E — 단추가 hidden 인데 보였다)."""
    assert run_csv_hidden([None, {}, {"csvHidden": False}, {"csvHidden": True}]) == [
        False,
        False,
        False,
        True,
    ]
    assert ".sle button.sle-sheet-csv[hidden] { display: none; }" in CSS
    assert "sheetCsvButton.hidden = sheetCsvHidden(SHEET)" in JS
    adopt = JS[JS.index("  function adoptSheet() {") : JS.index("  function sheetRows() {")]
    assert "csvHidden: sheetCsvHidden(SHEET)," in adopt

    begin = JS.index("  function openCsvMenu() {")
    source = JS[begin : JS.index("  // Esc 의 창 차례", begin)].replace(
        JS[JS.index("  function saveCsv(") : JS.index("  function downloadCsv(")], ""
    )
    closer = "function closeCsvMenu(back) { sheetCsvMenu.hidden = true }\n"
    shown = [{"id": "EQ-01", "cells": ["A"]}]
    columns = [{"name": "설비명", "type": "text"}]
    allowed = {"columns": columns, "rows": shown, "csv": {"text": "a\n", "file": "space.csv"}}
    hidden = {"columns": columns, "rows": shown, "csv": None, "csvHidden": True}
    out = _node(
        _CSV_GUARD_RUNNER % (closer + source + "\n" + _SHEET_CSV_STUB),
        {"cases": [{"sheet": allowed, "shown": shown}, {"sheet": hidden, "shown": shown}]},
    )["out"]
    assert out[0] == {"opened": True, "saved": ["save:space.csv", "save:space_보이는줄.csv"]}
    assert out[1] == {"opened": False, "saved": []}


_SHEET_CSV_STUB = """
const sheetCsvHidden = (sheet) => Boolean(sheet && sheet.csvHidden)
const sheetCsv = () => 'csv'
"""


def _escape_sheet_source() -> str:
    begin = JS.index("  function escapeSheet(focusToggle) {")
    return JS[begin : JS.index("\n  }\n", begin) + len("\n  }\n")]


_ESCAPE_SHEET_RUNNER = """
const log = []
let sheetBox, sheetCsvMenu, S
const sheetToggle = { focus: () => log.push('toggle') }
const closeCsvMenu = (back) => log.push(`csv:${back}`)
const closeMenu = (back) => log.push(`menu:${back}`)
const closeSheet = () => log.push('sheet')
%s
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8')).cases
const out = cases.map((c) => {
  log.length = 0
  sheetBox = c.box === null ? null : { hidden: c.box === 'hidden' }
  sheetCsvMenu = { hidden: !c.csv }
  S = { sheetMenu: c.menu ? { index: 0 } : null }
  const done = escapeSheet(c.focusToggle)
  return { done, log: [...log] }
})
process.stdout.write(JSON.stringify({ out }))
"""


def test_escape_takes_the_csv_menu_then_the_filter_menu_then_the_window() -> None:
    """사내 리뷰 202611041000 발견 5 — 창 안 · 창 밖 Esc 가 같은 차례를 쓴다. 창 안의 초점만 곁
    단추로 옮기고(창과 함께 사라진다) 창 밖 초점은 제자리에 둔다. 창이 닫혀 있으면 키를 쓰지
    않는다."""
    cases: list[dict[str, Any]] = [
        {"box": None},
        {"box": "hidden", "csv": True, "menu": True},
        {"box": "open", "csv": True, "menu": True},
        {"box": "open", "menu": True},
        {"box": "open"},
        {"box": "open", "focusToggle": True},
    ]
    result = _node(_ESCAPE_SHEET_RUNNER % _escape_sheet_source(), {"cases": cases})["out"]
    assert result == [
        {"done": False, "log": []},
        {"done": False, "log": []},
        {"done": True, "log": ["csv:true"]},
        {"done": True, "log": ["menu:true"]},
        {"done": True, "log": ["sheet"]},
        {"done": True, "log": ["sheet", "toggle"]},
    ]


def test_escape_closes_the_window_from_anywhere_in_the_editor() -> None:
    """창 밖 초점(도구 줄 단추 · 도면 · 페이더 · 체크박스 · 숫자 칸 · 글자 칸)에서도 Esc 가 창을
    닫는다. 끌기 취소 · 서식 붓은 지금 차례대로 먼저이고, 고른 것 풀기는 창 다음이다. 입력 칸에서
    비키는 것은 도면 단축키뿐이다."""
    begin = JS.index("host.onkeydown = (event) => {")
    keys = JS[begin : JS.index("for (const input of fieldInputs) {", begin)]
    line = "if (event.key === 'Escape' && escapeSheet()) { event.preventDefault(); return }"
    assert keys.count(line) == 2
    view, edit = keys.split("if (event.key === 'Escape' && S.drag)")
    assert view.index("if (event.ctrlKey || event.metaKey || event.altKey) return") < view.index(
        line
    )
    assert view.index(line) < view.index(
        "else if (event.key === 'Escape') { select(null); notePick() }"
    )
    assert edit.index("if (event.key === 'Escape' && S.paint)") < edit.index(line)
    assert edit.index(line) < edit.index("const typing = ")
    assert edit.index("if (typing) return") < edit.index(
        "if (event.key === 'Escape' && S.selection.size)"
    )
    # 창 안은 차례 한 곳을 쓰고 키는 여전히 도면으로 새지 않는다.
    inside = JS[
        JS.index("    sheetBox.onkeydown = (event) => {") : JS.index("    // 펼침 밖을 누르면")
    ]
    assert "escapeSheet(true)" in inside
    assert "closeSheet()" not in inside
    assert inside.index("escapeSheet(true)") < inside.index("event.stopPropagation()")
    # 단축키 판 · 레이아웃 인쇄 판은 창 안 초점에서도 창보다 먼저다.
    assert (
        "if (keysOpen()) setKeysOpen(false, true)\n"
        "        else if (printOpen()) setPrintOpen(false, true)\n"
        "        else escapeSheet(true)"
    ) in inside


def test_a_press_on_a_spot_that_takes_no_focus_keeps_the_keys_in_the_editor() -> None:
    """창의 빈 곳은 창이 초점을 받고, 창이 열린 동안 편집기의 초점 못 받는 자리를 누르거나 칸의
    Enter · 이름 칸의 Esc 가 초점을 빼면 초점이 밖으로 나가지 않게 창에 둔다 — 창이 닫혀 있으면
    초점을 건드리지 않는다. 컴포넌트는 회차마다 다시 불리므로 덧쌓이지 않는 `onclick` 이다."""
    assert "sheetBox.tabIndex = -1" in JS
    assert ".sle-sheet:focus { outline: none; }" in CSS
    assert "    host.onclick = keepKeysInSheet\n" in JS
    begin = JS.index("  function keepKeysInSheet() {")
    assert (
        "if (sheetBox && !sheetBox.hidden && !host.contains(host.getRootNode().activeElement)) "
        "sheetBox.focus({ preventScroll: true })"
    ) in JS[begin : JS.index("\n  }\n", begin)]
    assert "host.addEventListener" not in JS
    keys = JS[JS.index("host.onkeydown = (event) => {") :]
    assert keys.index("if (event.key === 'Enter') keepKeysInSheet()") < keys.index("if (VIEW) {")
    name = JS[JS.index("  unitLabel.onkeydown = (event) => {") :]
    name = name[: name.index("\n  }\n")]
    assert name.index("unitLabel.blur()\n    keepKeysInSheet()") > name.index("'Escape'")


def test_a_list_row_zooms_to_three_hundred_percent_and_the_pick_view_stays_at_most() -> None:
    """목록 줄 누르기(`goToUnit`)는 그 호기로 옮기며 300% 까지만 확대한다(2026-11-04 Space 결정
    보드 답 — 800% 는 둘레 호기가 거의 안 보였다). 「고른 곳 보기」 는 그대로 최대(800%)다. FAB
    「설비 찾기」 로 연 층의 맞춤(`applyFocus`)도 목록 줄과 같은 300% 다."""
    assert "  const MAX_ZOOM = 8\n" in JS and "  const LIST_ROW_ZOOM = 3\n" in JS
    fit = JS[JS.index("  function zoomToBox(") : JS.index("  function panBy(")]
    assert "function zoomToBox(box, cap = MAX_ZOOM) {" in fit
    assert "const limit = Math.min(cap, MAX_ZOOM)" in fit
    assert "printFocusView(box, baseBox(), canvas, margin(), limit, trayReserve())" in fit
    go = JS[
        JS.index("  function goToUnit(id) {") : JS.index("    if (item && isUnit(item) && !VIEW")
    ]
    assert "zoomToBox(bbox(VIEW ? [item] : expanded([item])), LIST_ROW_ZOOM)" in go
    assert "zoomToBox(bbox(expanded([item])), LIST_ROW_ZOOM)" in JS
    # 개선 지도 맞춤(`applyImproveFocus`)도 300% 에서 시작하고, 그 핀이 숫자 원에 묶여 있을 때만
    # 갈라질 때까지 더 올린다(`test_space_improve_hooks_js`).
    assert "improveSplitZoom(IMP.pins, plan.no, H(), unitPx, LIST_ROW_ZOOM, IMP.settings)" in JS
    assert JS.count("zoomToBox(") == 5
    assert "if (list.length) zoomToBox(bbox(list))\n" in JS


def test_a_list_row_of_a_module_kept_out_of_the_drawer_goes_to_its_standing_bundle() -> None:
    """도면에 선 묶음의 좌표 없는 모듈(자리 잃은 모듈 · 상자를 한 모듈에만 그린 옛
    설비)은 서랍에 따로 서지 않는다(`trayKeep`). 그 모듈의 목록 줄 누르기는 「오른쪽
    미배치 칸에 있습니다」 라 하지 않고 그 모듈을 고른 채(모듈은 묶음째 골라져 선택 칸에
    「범위에 맞춰 n등분」) 화면을 그 묶음의 도면에 선 모듈로 도면 호기와 같은 길로 옮기고
    창 아래에 그 Main 설비를 적는다. 서랍 칩을 찾는 갈래는 서랍에 서는 모듈만 받는다."""
    keep = JS[JS.index("  function trayKeep() {") : JS.index("  function trayEntries(")]
    assert "!m.placed && !m.moveTo && !(m.group && standing.has(m.group))" in keep
    go = JS[JS.index("  function goToUnit(id) {") : JS.index("  function setRule(")]
    lead = (
        "const lead = own && isUnit(own) && !VIEW && !onCanvas(own) && !own.moveTo"
        " ? placedMembers(own)[0] || null : null"
    )
    on_canvas = "if (item && isUnit(item) && onCanvas(item)) {"
    assert lead in go
    assert go.index(lead) < go.index("const item = lead || own") < go.index(on_canvas)
    canvas = go[go.index(on_canvas) : go.index("    if (item && isUnit(item) && !VIEW")]
    assert "const group = S.groups.get(item.id)" in canvas
    assert "      setSelection(sheetRowPick(picked, id, keep), id)\n" in canvas
    assert "if (lead) setSheetNote(`${id} — 도면에 없음 · Main 설비 ${own.group}`)" in canvas
    assert "오른쪽 미배치 칸에 있습니다" not in canvas
    # 「범위에 맞춰 n등분」 · 칩 놓기 같은 편집 뒤에는 그 한 줄이 틀릴 수 있어 지운다.
    undo = JS[JS.index("  function pushUndo(ops) {") : JS.index("  const commit = (entries)")]
    assert "if (sheetNote) setSheetNote('')" in undo


# --------------------------------------------- 창 칸 고치기(2026-11-12 시안 보드 답 5-4 ~ 5-6)

_EDIT = re.compile(r"// <sheet-edit>\n(?P<body>.*?)\n\s*// </sheet-edit>", re.S)
_EDIT_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const edit = input.edit
const asMap = (pairs) =>
  new Map(pairs.map(([id, col, text]) => [sheetEditKey(id, col), { id, col, text }]))
const listed = (cells) => [...cells.values()].map((cell) => [cell.id, cell.col, cell.text])
const out = {}
out.locks = input.locks.map(([id, col]) => sheetEditLock(edit, id, col))
out.originals = input.locks.map(([id, col]) => sheetEditOriginal(edit, id, col))
out.choices = input.choiceCols.map((col) => sheetEditChoices(edit, col))
let cells = new Map()
out.puts = []
for (const [id, col, text] of input.puts) {
  const put = sheetEditPut(cells, edit, id, col, text)
  const before = put.before ? put.before.text : null
  out.puts.push({ changed: put.changed, before, cells: listed(put.cells) })
  cells = put.cells
}
const held = asMap(input.held)
out.payload = sheetEditPayload(held)
const back = sheetEditRestore(held, sheetEditKey('EQ-01', '반입일정'), null)
out.restored = listed(back)
const verdict = sheetEditVerdict(input.verdict)
out.blocked = sheetEditBlocked(held, verdict)
out.marks = input.marks.map(
  ([id, col, shown]) => sheetEditMark(edit, held, verdict, id, col, shown)
)
process.stdout.write(JSON.stringify(out))
"""


def _edit_run(payload: dict[str, Any]) -> dict[str, Any]:
    body = _EDIT.search(JS)
    assert body, "editor.js 에 // <sheet-edit> 구획이 없습니다"
    return _node(body.group("body") + _EDIT_RUNNER, payload)


_EDIT_DATA: dict[str, Any] = {
    "cols": ["공정구분", "반입일정", "반입상태"],
    "kinds": {
        "공정구분": {"kind": "text"},
        "반입일정": {"kind": "date"},
        "반입상태": {"kind": "choice", "options": ["계획", "확정"], "blank": True},
    },
    "fixed": {"설비명": "이름 칸으로", "동": "보내기로"},
    "locks": {"stale": ["반입일정"]},
    "reasons": {"stale": "낡은 세션"},
    "missing": "한 줄로 못 찾음",
    "rows": {
        "EQ-01": {"t": ["PKG", "2026-08-04", ""], "k": [], "g": None},
        "EQ-02": {"t": ["", "2026-08-11", "계획"], "k": ["stale"], "g": None},
        "M-A": {"t": ["TEST", "", ""], "k": [], "g": "M"},
    },
    "shared": ["공정구분"],
    "groups": {"M": 3},
}


def test_the_window_edit_locks_choices_and_keeps_only_cells_that_differ() -> None:
    """잠금은 창에서만 잠그는 칸 → 편집본에 없는 줄 → 표와 같은 갈래 차례다. 원래 글과 같은 글을
    확정하면 고친 칸에서 빠진다(되돌린 것). 고르기 칸은 목록 밖 값을 받지 않는다."""
    result = _edit_run(
        {
            "edit": _EDIT_DATA,
            "locks": [
                ["EQ-01", "설비명"],
                ["EQ-09", "공정구분"],
                ["EQ-02", "반입일정"],
                ["EQ-02", "공정구분"],
                ["EQ-01", "반입일정"],
            ],
            "choiceCols": ["반입상태", "공정구분"],
            "puts": [
                ["EQ-01", "반입일정", "2026-08-05"],
                ["EQ-01", "반입일정", "2026-08-05"],
                ["EQ-01", "반입상태", "없는값"],
                ["EQ-02", "반입일정", "2026-09-01"],
                ["EQ-01", "반입일정", "2026-08-04"],
            ],
            "held": [],
            "verdict": None,
            "marks": [],
        }
    )
    assert result["locks"] == ["이름 칸으로", "한 줄로 못 찾음", "낡은 세션", "", ""]
    assert result["originals"] == ["", "", "2026-08-11", "", "2026-08-04"]
    assert result["choices"] == [["", "계획", "확정"], None]
    puts = result["puts"]
    assert puts[0] == {
        "changed": True,
        "before": None,
        "cells": [["EQ-01", "반입일정", "2026-08-05"]],
    }
    assert puts[1]["changed"] is False
    assert puts[2]["changed"] is False and puts[2]["cells"] == puts[1]["cells"]
    assert puts[3]["changed"] is False  # 낡은 세션 잠금
    assert puts[4] == {"changed": True, "before": "2026-08-05", "cells": []}


def test_the_window_edit_marks_blocked_follow_and_bundle_cells() -> None:
    """막힌 칸은 판정한 글이 지금 고친 글과 같을 때만 빨갛다 — 다시 고친 칸은 다음 판정을 기다린다.
    같이 바뀌는 형제 칸은 고친 칸 꼴이고, 묶음 줄의 같이 바뀌는 칸에는 「묶음」 풍선이 선다."""
    result = _edit_run(
        {
            "edit": _EDIT_DATA,
            "locks": [],
            "choiceCols": [],
            "puts": [],
            "held": [
                ["EQ-01", "반입일정", "2026-08-01"],
                ["M-A", "공정구분", "PKG"],
                ["EQ-01", "공정구분", "새 값"],
            ],
            "verdict": {
                "blocked": [
                    {"id": "EQ-01", "col": "반입일정", "text": "2026-08-01", "message": "순서"},
                    {"id": "EQ-01", "col": "공정구분", "text": "옛 값", "message": "옛 판정"},
                ],
                "follow": [{"id": "M-B", "col": "공정구분", "text": "PKG"}],
            },
            "marks": [
                ["EQ-01", "반입일정", "2026-08-04"],
                ["EQ-01", "공정구분", "PKG"],
                ["M-B", "공정구분", "TEST"],
                ["M-A", "공정구분", "TEST"],
                ["EQ-02", "반입일정", "2026-08-11"],
            ],
        }
    )
    assert result["payload"] == [
        {"id": "EQ-01", "col": "반입일정", "text": "2026-08-01"},
        {"id": "M-A", "col": "공정구분", "text": "PKG"},
        {"id": "EQ-01", "col": "공정구분", "text": "새 값"},
    ]
    assert result["restored"] == [["M-A", "공정구분", "PKG"], ["EQ-01", "공정구분", "새 값"]]
    assert result["blocked"] == 1
    blocked, again, follow, bundle, locked = result["marks"]
    assert blocked["blocked"] and blocked["tip"] == "순서" and blocked["text"] == "2026-08-01"
    assert not again["blocked"] and again["edited"] and again["text"] == "새 값"
    assert follow["edited"] and follow["text"] == "PKG" and not follow["blocked"]
    assert bundle["group"] == "M" and bundle["tip"] == "같은 Main 설비(M) 모듈 3줄에 함께"
    assert locked["locked"] and locked["tip"] == "낡은 세션" and not locked["edited"]


def test_an_apply_keeps_the_typed_cells_until_a_new_drawing() -> None:
    """시안 결함 — 「적용」 이 보내기 전에 고친 칸을 지워, 서버가 거부하면(같은 epoch) 친 값이
    사라졌다. 고친 칸은 보낸 뒤에도 남고 새 epoch(받아들인 적용 뒤) · 「처음 상태로」 에서만 비운다.
    칸만 고쳐도 「적용」 이 켜지고, 막힌 칸이 있으면 잠긴다."""
    apply = JS[JS.index("  applyButton.onclick = () => {") :]
    apply = apply[: apply.index("\n  }\n")]
    assert "cells," in apply and "sheetEditPayload(sheetEditCells())" in apply
    assert "resetSheetEdit" not in apply and "sheetCells = new Map" not in apply
    assert "!cells.length) return" in apply
    epoch = JS[JS.index("  if (S.epoch !== data.epoch) {") :]
    assert epoch.index("resetSheetEdit()") < epoch.index("initFromData()")
    reset = JS[JS.index("  resetButton.onclick = () => {") :]
    assert reset.index("resetSheetEdit()") < reset.index("initFromData()")
    status = JS[JS.index("  function updateStatus() {") : JS.index("  function commitTyping() {")]
    assert "sheetCells" in status and "sheetEditBlocked(" in status
    undo = JS[JS.index("  function undo() {") : JS.index("  function adjustedLook(")]
    assert "op.op === 'cell'" in undo and "sheetEditRestore(" in undo
    # 되돌린 칸은 단추 op 라 묶지 않고 곧바로 다시 묻는다.
    assert "if (sheetEdited) sheetEditSend(true)" in undo
    # 고친 칸은 잠깐 모아 「확인만」(5-6 메모 · Q1 (가) · 2026-11-20 사용자 결정 Q3,
    # `// <sheet-send>`) — 고친 칸 전부를 보내고, 판정은 이 마운트가 마지막으로 보낸 seq 의 것만
    # 받는다. 첫 칸은 묶지 않는다.
    commit = JS[JS.index("  function commitSheetCell(") : JS.index("  function adoptSheetEdit(")]
    assert "const first = sheetEditCells().size === 0" in commit
    assert commit.index("const first = sheetEditCells().size === 0") < commit.index(
        "S.sheetCells = put.cells"
    )
    assert "sheetEditSend(first)" in commit
    assert (
        "sheetSendQueue(S.sheetSend, S.sheetEnv, Boolean(now) || leavingNow(S.sheetLeave))"
    ) in commit
    assert "send: (body) => setTriggerValue('sheetCheck', body)," in JS
    assert (
        "return { mount: S.sheetMount, epoch: S.epoch, seq: S.sheetSeq || 0, "
        "base: S.sheetBase || 0, cells: sheetEditPayload(cells) }"
    ) in JS
    adopt = JS[JS.index("  function adoptSheetEdit(") :]
    adopt = adopt[: adopt.index("\n  }\n")]
    assert "verdict.mount === S.sheetMount" in adopt
    assert "mine && verdict.seq === S.sheetSeq" in adopt
    # 칸 안의 키는 도면 단축키로 새지 않는다(Delete 로 호기 빼기 등).
    opener = JS[JS.index("  function openSheetCell(") : JS.index("  function closeSheetCell(")]
    assert "event.stopPropagation()" in opener
    assert "input.type = 'text'" in opener and "type = 'date'" not in opener


_UNDO_KEY_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
process.stdout.write(JSON.stringify({
  undo: input.cases.map(([view, key]) => sheetEditUndoKey(view, key)),
}))
"""


def test_ctrl_z_on_a_window_row_undoes_like_the_undo_button() -> None:
    """창 줄에 초점이 있을 때 Ctrl+Z 가 칸 고침을 되돌린다 — 창 키는 도면 단축키로 새지 않게 모두
    막지만, 배치 편집에서 입력 칸 밖의 Ctrl(⌘)+Z 만은 「되돌리기」 단추와 같은 `undo()` 로
    보낸다(Shift 를 더해도 — 편집기 몸과 같은 판정). 그 밖의 키는 여전히 도면으로 새지 않는다. 보기
    화면 · 입력 칸 안(칸 글 · 펼침 찾기 칸)은 실행 취소가 아니다."""
    body = _EDIT.search(JS)
    assert body, "editor.js 에 // <sheet-edit> 구획이 없습니다"
    row = {"ctrl": True, "meta": False, "key": "z", "tag": "TR"}
    cases = [
        [False, row],
        [False, {**row, "ctrl": False, "meta": True, "key": "Z"}],
        [False, {**row, "tag": "SECTION"}],
        [True, row],
        [False, {**row, "tag": "INPUT"}],
        [False, {**row, "tag": "SELECT"}],
        [False, {**row, "ctrl": False}],
        [False, {**row, "key": "y"}],
    ]
    result = _node(body.group("body") + _UNDO_KEY_RUNNER, {"cases": cases})
    assert result["undo"] == [True, True, True, False, False, False, False, False]
    inside = JS[
        JS.index("    sheetBox.onkeydown = (event) => {") : JS.index("    // 펼침 밖을 누르면")
    ]
    assert inside.index("escapeSheet(true)") < inside.index("sheetEditUndoKey(VIEW, {")
    assert inside.index("undo()\n        keepKeysInSheet()") < inside.index(
        "event.stopPropagation()"
    )
    # 편집기 몸의 실행 취소도 같은 판정(입력 칸 밖 · Ctrl 또는 ⌘)이다.
    host = JS[JS.index("    const typing = event.target && ['INPUT', 'SELECT', 'TEXTAREA']") :]
    assert "if (ctrl && event.key.toLowerCase() === 'z' && !typing)" in host[:400]


_UNDO_PRESS_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
process.stdout.write(JSON.stringify({
  runs: input.cases.map((events) => {
    let swallow = false
    let runs = 0
    for (const event of events) {
      const step = sheetUndoPress(swallow, event)
      swallow = step.swallow
      if (step.run) runs += 1
    }
    return runs
  }),
}))
"""


def _down(*, dropped: bool, button: int = 0) -> dict[str, Any]:
    return {"type": "pointerdown", "button": button, "dropped": dropped}


def _click(detail: int = 1) -> dict[str, Any]:
    return {"type": "click", "detail": detail}


def test_undo_with_an_open_cell_drops_only_the_typed_text_by_touch_or_mouse() -> None:
    """칸을 연 채 「되돌리기」 를 누르면 친 글 하나만 버린다 — 누름 시작(pointerdown)이 열린 칸을
    확정 없이 닫고 그 누름의 click 을 삼킨다(`sheetUndoPress`). 사건 차례는 실제 편집기에서 잰
    그대로다: 터치는 손을 떼면 pointerleave 가 click 보다 먼저 오고, 마우스도 단추 밖에 나갔다
    들어와 떼면 click 이 온다 — 그 사이 pointerleave 로 표지를 풀면 click 이 앞 고침까지
    되돌렸다. 누르다 단추 밖에서 떼면 click 이 단추에 오지 않아 표지가 남지만, 키보드 click(detail
    0)은 삼키지 않고 다음 누름은 표지를 새로 정한다."""
    body = _EDIT.search(JS)
    assert body, "editor.js 에 // <sheet-edit> 구획이 없습니다"
    leave = {"type": "pointerleave"}
    up = {"type": "pointerup"}
    cases = [
        # 마우스 — pointerdown · pointerup · click.
        [_down(dropped=True), up, _click()],
        # 터치 — pointerdown · pointerup · pointerleave · click.
        [_down(dropped=True), up, leave, _click()],
        # 마우스가 단추 밖에 나갔다 들어와 뗌.
        [_down(dropped=True), leave, up, _click()],
        # 단추 밖에서 떼고(click 은 단추에 오지 않음) Enter.
        [_down(dropped=True), leave, up, _click(0)],
        # 터치가 굴리기로 바뀜(pointercancel — click 없음) 뒤 다음 누름.
        [_down(dropped=True), {"type": "pointercancel"}, _down(dropped=False), _click()],
        # 친 글이 칸을 바꾸지 않았으면 그 누름은 실행 취소다.
        [_down(dropped=False), up, _click()],
        # 칸을 닫은 누름 뒤 두 번째 누름은 실행 취소다.
        [_down(dropped=True), _click(), _down(dropped=False), _click(2)],
        # 왼쪽 아닌 단추는 표지를 세우지 않는다.
        [_down(dropped=True, button=2), _click()],
    ]
    result = _node(body.group("body") + _UNDO_PRESS_RUNNER, {"cases": cases})
    assert result["runs"] == [0, 0, 0, 1, 1, 1, 1, 1]

    block = JS[JS.index("  function dropOpenSheetCell() {") : JS.index("  unplaceButton.onclick =")]
    drop = block[: block.index("\n  }\n")]
    assert "closeSheetCell(false)" in drop and "closeSheetCell(true)" not in drop
    assert (
        "sheetEditPut(sheetEditCells(), SHEET_EDIT, open.id, open.col, "
        "String(open.input.value)).changed"
    ) in drop
    assert "if (event.button === 0 && !resetButton.disabled) dropOpenSheetCell()" in block
    assert (
        "const dropped = event.button === 0 && !undoButton.disabled && dropOpenSheetCell()"
    ) in block
    assert (
        "S.undoSwallow = sheetUndoPress(S.undoSwallow, { type: 'pointerdown', "
        "button: event.button, dropped }).swallow"
    ) in block
    click = block[block.index("  undoButton.onclick = (event) => {") :]
    assert "sheetUndoPress(S.undoSwallow, { type: 'click', detail: event.detail })" in click
    assert click.index("S.undoSwallow = press.swallow") < click.index("if (press.run) undo()")
    assert "onpointerleave" not in block and "onpointercancel" not in block
    # 「처음 상태로」 의 click 은 그대로 칸 · 배치를 모두 처음으로 돌린다.
    reset = JS[JS.index("  resetButton.onclick = () => {") :]
    assert reset.index("resetSheetEdit()") < reset.index("initFromData()")
    # 다른 곳 누름(열린 칸의 blur)은 여전히 확정이다 — 창 밖이면 묶은 확인을 곧바로 보낸다.
    opener = JS[JS.index("  function openSheetCell(") : JS.index("  function closeSheetCell(")]
    assert (
        "input.onblur = () => {\n      closeSheetCell(true)\n      sheetLeftSoon()\n    }" in opener
    )


def test_a_locked_reset_or_undo_press_lands_on_its_wrapper_and_only_commits() -> None:
    """잠긴 「처음 상태로」 · 「되돌리기」 는 누름을 받지 않는다 — 잠긴 단추는 pointer-events 가
    없어 감싼 칸(`.sle-tiphost`)이 누름을 받는다. 열린 칸은 다른 곳 누름처럼 blur 로 확정되고, 그
    확정이 단추를 풀어도 click 은 누름을 받은 감싼 칸에 가 단추 동작(처음으로 · 실행 취소)은
    일어나지 않는다(실제 편집기에서 마우스 · 터치로 잼). 이 CSS 가 빠지면 잠긴 단추가 누름을 받아
    확정 뒤 단추 동작까지 돈다."""
    locked = ".sle-tiphost > button:disabled, .sle-area.is-locked :disabled"
    assert f"{locked} {{ pointer-events: none; }}" in CSS
    for name in ("sle-undo", "sle-reset"):
        wrapped = re.search(
            rf'<span class="sle-tiphost[^"]*"[^>]*><button type="button" class="{name}"', HTML
        )
        assert wrapped, name
    assert "resetButton.parentElement.onpointerdown" not in JS
    assert "undoButton.parentElement.onpointerdown" not in JS


def test_a_check_carries_the_seq_where_the_window_last_emptied() -> None:
    """고친 칸이 0개가 되면(되돌리기 · 처음 상태로) 묻지 않으므로, 칸이 빈 자리의 seq 를 `base` 로
    기억해 다음 확인마다 싣는다 — 서버는 그보다 뒤의 판정만 「이미 알린 칸」 의 앞 판정으로
    쓴다(`space_status._check_sheet_request`). 「처음 상태로」 도 그 자리를 새로 잡고 seq 를 올려
    늦게 온 앞 판정을 받지 않는다."""
    send = JS[JS.index("  function sheetEditSend(now) {") : JS.index("  function adoptSheetEdit(")]
    empty = send[send.index("if (!cells.size) {") : send.index("sheetSendQueue(")]
    assert "S.sheetBase = S.sheetSeq" in empty
    # 칸이 0개가 되면 묶어 두던 확인 · 판정 기다림도 걷는다(묻지 않는다).
    assert empty.index("sheetSendStop(S.sheetSend, S.sheetEnv)") < empty.index("return")
    assert "base: S.sheetBase || 0, cells: sheetEditPayload(cells) }" in JS
    reset = JS[JS.index("  function resetSheetEdit() {") :]
    reset = reset[: reset.index("\n  }\n")]
    assert reset.index("S.sheetSeq = (S.sheetSeq || 0) + 1") < reset.index(
        "S.sheetBase = S.sheetSeq"
    )


def test_a_painted_cell_keeps_its_long_text_tip_in_step_with_the_shown_text() -> None:
    """18자를 넘는 칸의 브라우저 풍선(`title`)은 칸을 칠할 때 지금 글로 다시 달고, 짧아지면
    걷는다 — 표를 그릴 때 받은 글로만 두면 칸을 고친 뒤에도 옛 글을 보인다."""
    paint = JS[
        JS.index("  function paintSheetCell(td) {") : JS.index("  function paintSheetCells(")
    ]
    assert paint.index("setText(td, mark.text)") < paint.index(
        "if (mark.text.length > 18) td.title = mark.text"
    )
    assert "else td.removeAttribute('title')" in paint
    draw = JS[
        JS.index("    for (const row of rows) {\n      const tr = document.createElement('tr')") :
    ]
    assert "if (text.length > 18) td.title = text" in draw[: draw.index("paintSheetCells(true)")]


def test_the_window_edit_colours_come_from_the_master_grid_tokens() -> None:
    """고친 칸 · 막힌 칸 · 잠긴 칸은 설비 마스터 표와 같은 색이다(UI-CON-03) — 팔레트가 싣는다."""
    palette = space_layout_editor._palette()
    for name in ("cell-changed-fill", "cell-changed-mark", "cell-error-fill", "cell-error-line"):
        assert name in palette and f"var(--sle-{name})" in CSS
    assert "var(--sle-cell-lock-fill)" in CSS and "cell-lock-fill" in palette


_RENDER_MENU = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
let made = 0
let active = null
function node(tag) {
  const out = {
    tagName: tag.toUpperCase(), className: '', type: '', dataset: {}, checked: false, children: [],
    parent: null, own: '',
    get textContent() {
      return out.children.length ? out.children.map((kid) => kid.textContent).join('') : out.own
    },
    set textContent(text) { out.own = String(text) },
    append(...kids) { for (const kid of kids) { kid.parent = out; out.children.push(kid) } },
    replaceChildren(...kids) {
      for (const kid of out.children) kid.parent = null
      out.children = []
      out.append(...kids)
    },
    querySelectorAll(name) {
      const found = []
      const walk = (at) => {
        for (const kid of at.children) {
          if (kid.tagName === name.toUpperCase()) found.push(kid)
          walk(kid)
        }
      }
      walk(out)
      return found
    },
    querySelector(name) { return out.querySelectorAll(name)[0] || null },
    contains(one) {
      for (let at = one; at; at = at.parent) if (at === out) return true
      return false
    },
    focus() { active = out },
  }
  return out
}
const document = { createElement: (tag) => { if (tag === 'input') made += 1; return node(tag) } }
const sheetMenuList = node('div')
const host = { getRootNode: () => ({ activeElement: active }) }
const S = { sheetState: { filters: {} }, sheetMenu: { find: '' } }
const menuColumn = () => ({ name: '공정', type: 'text' })
const menuValues = () => input.values
const closeMenu = () => {}
const sheetMenuName = {}
const sheetMenuRange = { hidden: false }
const [sheetMenuFrom, sheetMenuTo] = [node('input'), node('input')]
const isFocused = () => false
const setText = (one, text) => { one.textContent = text }
%s
const boxes = () => sheetMenuList.querySelectorAll('input')
renderMenu()
const first = made
boxes()[1].focus()
const held = active
renderMenu()
const again = { made: made - first, held: active === held && sheetMenuList.contains(held) }
S.sheetState.filters['공정'] = { values: [input.values[1].key] }
renderMenu()
const narrowed = {
  made: made - first, key: active.dataset.key, inList: sheetMenuList.contains(active),
  checked: boxes().map((box) => box.checked),
}
process.stdout.write(JSON.stringify({ first, again, narrowed }))
"""


def test_a_rerun_with_the_same_values_keeps_the_open_filter_menu_boxes() -> None:
    """칸 필터 값 판이 열린 채 회차가 다시 와도(저절로 다시 묻는 색 기준 등) 값 · 글 · 체크가 같으면
    칸을 다시 세우지 않는다 — 초점을 쥔 체크 칸이 그대로라 화면 읽기가 같은 이름을 또 읽지 않는다.
    규칙이 바뀌면 다시 세우고 초점은 같은 값의 새 칸으로 돌린다."""
    start = JS.index("  function renderMenu() {")
    code = JS[start : JS.index("  // 고른 값 묶음 → 그 칸 규칙.", start)]
    values = [
        {"key": "a", "text": "DEMO 공정 A", "count": 2},
        {"key": "b", "text": "DEMO 공정 B", "count": 1},
        {"key": "c", "text": "DEMO 공정 C", "count": 4},
    ]
    out = _node(_RENDER_MENU % code, {"values": values})
    assert out["first"] == 3
    assert out["again"] == {"made": 3, "held": True}
    assert out["narrowed"] == {
        "made": 6,
        "key": "b",
        "inList": True,
        "checked": [False, True, False],
    }
