# Purpose: 도면(`editor.js`)이 고르는 설비 면 색 · 덧표시가 3D 와 함께 읽는 경우 표와 같은지 본다.

"""도면과 3D 보기는 설비 면 색 차례를 따로 적는다 — 도면은 `editor.js` `unitState` · `unitColors`,
3D 는 `frontend/src/space3d/unitPaint.ts`. 둘이 갈리면 같은 설비가 두 그림에서 다른 색이 된다.
경우 표 하나(`tests/fixtures/space_unit_paint_cases.json`)를 두 시험이 읽는다 — 여기는 도면의 두
함수를 글자 그대로 떼어 node 로 돌리고, 3D 쪽은 `unitPaint.test.ts` 가 본다.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from space_editor_js import between
from test_space_module_group import _node

CASES: list[dict[str, Any]] = json.loads(
    (Path(__file__).parent / "fixtures" / "space_unit_paint_cases.json").read_text(encoding="utf-8")
)
MARKS = ["stopped", "delay", "storage", "offline", "flag"]
PAINTS = ["given", "default", "delay", "storage", "short-s", "short-m", "short-l", "short-x"]
# 도면 CSS 변수 짝 → 면 색의 뜻(3D `PaintKey`).
_VARIABLE = re.compile(r"var\(--sle-(?:unit-(default|delay|storage)|(short-[smlx]))-(fill|ink)\)")

# 두 함수를 따로 뗀다 — 사이에 있는 것은 쓰지 않는다. 바깥 이름은 기준일 고정 글 하나다.
_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
let ASOF_PINNED = ''
%s
%s
process.stdout.write(JSON.stringify({
  seen: input.cases.map((c) => {
    ASOF_PINNED = c.pinned ? '오늘 고정' : ''
    const state = unitState(c.item, c.asOf)
    return { state, colors: unitColors(c.item, state) }
  }),
}))
"""


def _paint(colors: dict[str, str], item: dict[str, Any]) -> str:
    """도면이 고른 면 · 글자색 → 면 색의 뜻. 글자색은 같은 짝이어야 한다."""
    found = _VARIABLE.fullmatch(colors["fill"])
    if found is None:
        assert colors == {"fill": item["fill"], "ink": item["ink"]}
        return "given"
    assert found.group(3) == "fill"
    assert colors["ink"] == colors["fill"].replace("-fill)", "-ink)")
    return found.group(1) or found.group(2)


def test_the_drawing_paints_and_marks_every_case_of_the_shared_table() -> None:
    source = _RUNNER % (
        between("function unitState(item, T) {", "// ---"),
        between("function unitColors(item, st) {", "const color = (item)"),
    )
    seen = _node(source, {"cases": CASES})["seen"]
    assert len(seen) == len(CASES)
    for case, got in zip(CASES, seen, strict=True):
        assert _paint(got["colors"], case["item"]) == case["paint"], case["name"]
        assert [mark for mark in MARKS if got["state"][mark]] == case["marks"], case["name"]


def test_the_shared_table_covers_every_paint_and_every_mark() -> None:
    assert {case["paint"] for case in CASES} == set(PAINTS)
    assert {mark for case in CASES for mark in case["marks"]} == set(MARKS)
    names = [case["name"] for case in CASES]
    assert len(names) == len(set(names))
    assert {case["pinned"] for case in CASES if "delay" in case["marks"]} == {True, False}
