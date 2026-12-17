# Purpose: Space 섬 React 판 깃발 갈래(간격 · 선택 창 · 거리 · 저장 줄)와 꺼짐 = 지금 꼴을 본다.

"""개편 1차 views-35 · 36 · 38 — 섬(editor.js)은 두 앱이 같은 JS 라 React 판 주인이
넘기는 켬 깃발(`data.reactFlags` — 창구 `api/space_editor.py` `ISLAND_FLAGS`)로만 켠다.
깃발이 없으면(지금 앱) 새 갈래는 하나도 서지 않는다.

- 같은 간격 붙임(views-35): 끄는 호기가 이웃 둘 사이와 같은 간격(예 DEMO-EQ-07 · 08 사이
  1.7)에 오면 붙고(정렬선 다음 · 격자 앞), 끄는 동안 두 간격 수치를 보인다. Alt 면 붙지 않는다.
- 선택 창(views-36): 층 배치 편집 왼쪽 칸 맨 아래 접는 구획 — 도면 위 것을 겹친 차례
  위 → 아래, 가려진 줄에 「가려짐」, 줄 · ↑↓ · Enter 로 고름(도면 누름과 같은 `select`).
- 두 호기 거리(views-38): 호기를 고른 채 Alt 를 누른 동안(끌지 않을 때) · 「↔ 거리」 단추로
  마우스 아래 호기까지 변 → 변 가로 · 세로(겹치는 축은 뺌), 도면 단위 「칸」.
- 저장 줄: 편집은 섬 「적용」 · 「처음 상태로」 를 칸째 숨기고 적용 전
  상태(`edits`)를 알리며 화면 저장 줄의 누름(그림자 뿌리 사건)이 숨은 단추를 누른다. 보기는
  첫 줄 왼쪽 끝에 화면이 꽂는 칸(`<slot name="lead">`)을 둔다.

순수 판정은 `// <reform-tools>` 구획이고 node 로 떼어 돌린다(node·bun 이 없으면 건너뛰고
CI 에서는 실패 — `test_space_module_group._node`). 둘레는 자산 글자로 붙잡고 실제 동작은
브라우저로 본다.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from space_editor_js import JS
from space_editor_js import between as _between
from space_editor_js import block as _block
from test_space_editor_tools import _GUIDE_DECLS, _TOOLS
from test_space_module_group import _js_decl, _node

from capa_simulation.components import space_layout_editor

HTML = (space_layout_editor._ASSETS / "editor.html").read_text(encoding="utf-8")
CSS = (space_layout_editor._ASSETS / "editor.css").read_text(encoding="utf-8")
_REFORM = re.compile(r"// <reform-tools>\n(?P<body>.*?)\n\s*// </reform-tools>", re.S)
_SHORTCUTS = re.compile(r"// <shortcuts>\n(?P<body>.*?)\n\s*// </shortcuts>", re.S)
SCREENS = ("vf", "vb", "ef", "eb")

_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
process.stdout.write(JSON.stringify({
  snaps: (input.snaps || []).map((c) => evenGapSnap(c.raw, c.boxes, c.tol, c.axis)),
  gaps: (input.gaps || []).map((c) => edgeGaps(c.a, c.b)),
  texts: (input.texts || []).map((c) => unitsText(c.value, c.decimals)),
  panes: (input.panes || []).map((c) => paneRows(c.items, c.kinds)),
  steps: (input.steps || []).map((c) => paneStep(c.key, c.at, c.count)),
}))
"""


def _run(payload: dict[str, Any]) -> dict[str, Any]:
    return _node(_block(_REFORM) + _RUNNER, payload)


def _box(x: float, y: float, w: float = 5, h: float = 4) -> dict[str, float]:
    return {"x": x, "y": y, "w": w, "h": h}


# DEMO-EQ-07(0~5) · DEMO-EQ-08(6.7~11.7) — 사이 1.7. DEMO-EQ-09(폭 5)를 08 오른쪽으로 끈다.
EQ07 = _box(0, 10)
EQ08 = _box(6.7, 10)


def test_a_dragged_unit_snaps_to_the_gap_of_its_two_neighbours() -> None:
    """09 를 08 오른쪽 13.6 에 끌면 08 과 1.7 벌어진 13.4 로 붙는다(이동량 −0.2) — 두 간격은 07·08,
    08·09 이고 둘 다 1.7. 허용 거리 밖(13.9 — 0.5 떨어짐)이면 붙지 않는다."""
    result = _run(
        {
            "snaps": [
                {"raw": _box(13.6, 10.5), "boxes": [EQ07, EQ08], "tol": 0.3, "axis": "x"},
                {"raw": _box(13.9, 10.5), "boxes": [EQ07, EQ08], "tol": 0.3, "axis": "x"},
            ]
        }
    )
    hit, far = result["snaps"]
    assert abs(hit["d"] - -0.2) < 1e-9 and abs(hit["gap"] - 1.7) < 1e-9
    spans = [(round(s["from"], 6), round(s["to"], 6)) for s in hit["spans"]]
    assert spans == [(5, 6.7), (11.7, 13.4)]
    # 수치 자리(다른 축 가운데)는 두 상자가 함께 걸친 y 범위의 가운데다.
    assert [round(s["at"], 6) for s in hit["spans"]] == [12, 12.25]
    assert far is None


def test_the_gap_snap_works_before_the_pair_and_between_the_pair() -> None:
    """앞으로 이음(07 왼쪽에 1.7 — 끄는 상자 오른 변이 −1.7) · 사이(07 과 넓게 떨어진
    상자 사이 한가운데)도 붙는다. 다른 줄(y 가 겹치지 않음)의 상자는 이웃이 아니다. 세로(y)도
    같은 셈이다."""
    wide = _box(20, 10)
    result = _run(
        {
            "snaps": [
                {"raw": _box(-6.5, 10), "boxes": [EQ07, EQ08], "tol": 0.3, "axis": "x"},
                {"raw": _box(10.2, 10), "boxes": [EQ07, wide], "tol": 0.3, "axis": "x"},
                {"raw": _box(13.6, 30), "boxes": [EQ07, EQ08], "tol": 0.3, "axis": "x"},
                {
                    "raw": _box(0, 13.6, 5, 5),
                    "boxes": [_box(0, 0, 5, 5), _box(0, 6.7, 5, 5)],
                    "tol": 0.3,
                    "axis": "y",
                },
            ]
        }
    )
    before, middle, other_row, vertical = result["snaps"]
    assert abs(before["d"] - -0.2) < 1e-9 and abs(before["gap"] - 1.7) < 1e-9
    assert abs(middle["d"] - -0.2) < 1e-9 and abs(middle["gap"] - 5) < 1e-9
    assert other_row is None
    assert abs(vertical["d"] - -0.2) < 1e-9 and abs(vertical["gap"] - 1.7) < 1e-9


def test_a_box_between_the_pair_breaks_the_pair() -> None:
    """07 과 08 사이에 다른 상자가 끼면 그 짝의 간격으로 붙지 않는다(이웃 둘만 본다)."""
    result = _run(
        {
            "snaps": [
                {
                    "raw": _box(13.6, 10),
                    "boxes": [EQ07, _box(5.5, 10, 0.8, 4), EQ08],
                    "tol": 0.05,
                    "axis": "x",
                }
            ]
        }
    )
    assert result["snaps"] == [None]


def test_distance_runs_edge_to_edge_and_drops_the_overlapping_axis() -> None:
    """카드 그림(R18 칸 3): DEMO-LGR-008(X 12.5 · Y 76 · 6×4)에서 DEMO-LGR-015(X 20 ·
    Y 65)까지 가로 1.5 · 세로 7. 한 줄로 늘어선 둘은 수 하나, 포개진 둘은 없음. 값은 도면
    단위라 배율과 무관하다."""
    lgr008 = _box(12.5, 76, 6, 4)
    result = _run(
        {
            "gaps": [
                {"a": lgr008, "b": _box(20, 65, 6, 4)},
                {"a": lgr008, "b": _box(22.4, 77, 6, 4)},
                {"a": lgr008, "b": _box(14, 77, 6, 4)},
            ],
            "texts": [{"value": 1.5, "decimals": 1}, {"value": 7.0000001, "decimals": 1}],
        }
    )
    both, one, none = result["gaps"]
    assert [(g["axis"], round(g["value"], 6)) for g in both] == [("x", 1.5), ("y", 7)]
    x, y = both
    assert (x["from"], x["to"], x["at"]) == (18.5, 20, 78)
    assert x["ext"] == {"pos": 20, "from": 78, "to": 69}
    assert (y["from"], y["to"], y["at"]) == (69, 76, 15.5)
    assert y["ext"] == {"pos": 69, "from": 15.5, "to": 20}
    assert [(g["axis"], round(g["value"], 6), g["ext"]) for g in one] == [("x", 3.9, None)]
    assert none == []
    assert result["texts"] == ["1.5", "7"]


def test_the_select_pane_lists_top_to_bottom_and_marks_covered_rows() -> None:
    """선택 창 줄 — 위 겹(기둥) → 호기(나중에 그린 DEMO-LGR-021 이 위) → 아래 겹(영역). 021 밑에
    겹친 015 와 호기 아래 영역은 「가려짐」, 기둥 이름은 「기둥 C-3」, 영역은 「영역 Grinding」."""
    kinds = {"zone": "영역", "column": "기둥", "text": "글자"}
    items = [
        {"id": "Z", "kind": "zone", "label": "Grinding", "tier": "below", **_box(0, 0, 40, 30)},
        {"id": "U15", "kind": "unit", "label": "DEMO-LGR-015", "tier": "unit", **_box(2, 10, 20)},
        {"id": "U21", "kind": "unit", "label": "DEMO-LGR-021", "tier": "unit", **_box(8, 8, 20)},
        {"id": "C", "kind": "column", "label": "C-3", "tier": "above", **_box(35, 25, 1.5, 1.5)},
        {"id": "T", "kind": "text", "label": "", "tier": "above", **_box(50, 50, 4, 2)},
    ]
    result = _run({"panes": [{"items": items, "kinds": kinds}]})
    assert result["panes"][0] == [
        {"id": "T", "text": "글자", "covered": False},
        {"id": "C", "text": "기둥 C-3", "covered": False},
        {"id": "U21", "text": "DEMO-LGR-021", "covered": False},
        {"id": "U15", "text": "DEMO-LGR-015", "covered": True},
        {"id": "Z", "text": "영역 Grinding", "covered": True},
    ]


def test_the_select_pane_keys_move_one_row_and_stop_at_the_ends() -> None:
    """↑ · ↓ 한 줄(끝에서 멈춤), Home · End 끝, 줄이 없거나 다른 키면 null."""
    result = _run(
        {
            "steps": [
                {"key": "ArrowDown", "at": -1, "count": 3},
                {"key": "ArrowDown", "at": 2, "count": 3},
                {"key": "ArrowUp", "at": 0, "count": 3},
                {"key": "ArrowUp", "at": -1, "count": 3},
                {"key": "End", "at": 0, "count": 3},
                {"key": "Home", "at": 2, "count": 3},
                {"key": "Enter", "at": 1, "count": 3},
                {"key": "ArrowDown", "at": -1, "count": 0},
            ]
        }
    )
    assert result["steps"] == [0, 2, 0, 0, 2, 0, None, None]


_DRAG_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const SCALE = 10
const S = { items: new Map(), ghosts: new Map(), original: new Map(), view: input.view, step: 0.5 }
const W = () => input.canvas.w
const H = () => input.canvas.h
const viewW = () => input.viewSize.w
const viewH = () => input.viewSize.h
const unitsPerPx = () => input.upp
%s
%s
%s
for (const raw of input.items) {
  const m = { kind: 'unit', placed: true, moveTo: null, group: null, ...raw }
  S.items.set(m.id, m)
}
// pointermove 차례 — alignDrag(정렬선) 다음 evenGapDrag(같은 간격), 그 뒤 격자.
const step = (drag, dx, dTop) => {
  const aligned = alignDrag(drag, dx, dTop, false)
  const guide = { ...aligned }
  evenGapDrag(aligned, drag, dx, dTop)
  return { guide, aligned }
}
const box = (m) => ({ minX: m.x, minY: m.y, maxR: m.x + m.w, maxT: m.y + m.h })
const item = (id) => S.items.get(id)
process.stdout.write(JSON.stringify({
  across: step({ mode: 'move', ids: ['M'], box: box(item('M')) }, input.across.dx, 0),
  down: step({ mode: 'move', ids: ['M2'], box: box(item('M2')) }, 0, input.down.dTop),
  resize: step({ mode: 'resize', id: 'M', ids: ['M'], dir: 'e',
    befores: new Map([['M', { ...item('M') }]]) }, input.across.dx, 0),
}))
"""


def test_a_drag_fills_only_the_axis_the_guides_left_open() -> None:
    """끄는 중(편집기 둘레 그대로 — alignDrag · evenGapDrag): DEMO-EQ-07(10~15) · 08(16.7~21.7)
    사이 1.7, DEMO-EQ-09(폭 5.3)를 왼 변 23.6 까지 끌면 정렬선(허용 1.2)에 닿는 x 선이 없어 정렬선은
    dx 를 비우고, 같은 간격이 23.4 에 붙인다(dx = 손 그대로 −0.2). y 는 07 · 08 의 선에 이미 붙어
    (dTop 0) 같은 간격이 건드리지 않는다. 세로 — 위로 끈 상자가 이웃 둘 사이 1.7 에 붙는 dTop(데이터
    Y 는 위로 · dTop 은 화면 아래로)의 부호, 크기 바꾸기는 그대로."""
    decls = "\n".join(_js_decl(head) for head in _GUIDE_DECLS)
    glue = _js_decl("function evenGapDrag(")
    source = _DRAG_RUNNER % (_block(_TOOLS) + "\n" + _block(_REFORM), decls, glue)
    payload = {
        "canvas": {"w": 200, "h": 100},
        "view": {"x": -5, "top": -5, "z": 1},
        "viewSize": {"w": 160, "h": 110},
        "upp": 0.2,
        "items": [
            {"id": "E07", "x": 10, "y": 40, "w": 5, "h": 4},
            {"id": "E08", "x": 16.7, "y": 40, "w": 5, "h": 4},
            {"id": "M", "x": 50, "y": 40, "w": 5.3, "h": 4},
            {"id": "F1", "x": 100, "y": 10, "w": 6, "h": 3},
            {"id": "F2", "x": 100, "y": 14.7, "w": 6, "h": 3},
            {"id": "M2", "x": 100, "y": 60, "w": 6, "h": 2.6},
        ],
        "across": {"dx": 23.6 - 50},
        "down": {"dTop": 60 - 19.6},
    }
    out = _node(source, payload)
    across, down, resize = out["across"], out["down"], out["resize"]
    assert across["guide"]["dx"] is None and abs(across["guide"]["dTop"]) < 1e-9
    assert abs(across["aligned"]["dx"] - (23.6 - 50 - 0.2)) < 1e-9
    assert abs(across["aligned"]["dTop"]) < 1e-9
    # 세로: 손 그대로 아래 변 19.6 → 이웃 F1 · F2 사이 1.7 을 이어 19.4(dTop 은 0.2 더 큼).
    assert down["guide"]["dTop"] is None and abs(down["guide"]["dx"]) < 1e-9
    assert abs(down["aligned"]["dTop"] - (60 - 19.6 + 0.2)) < 1e-9
    assert abs(60 - down["aligned"]["dTop"] - 19.4) < 1e-9
    assert resize["aligned"] == resize["guide"]


_SHORTCUT_RUNNER = """
%s
const screens = ['vf', 'vb', 'ef', 'eb']
const pick = (flags) => Object.fromEntries(screens.map((s) => [s, flaggedShortcutRows(s, flags)]))
process.stdout.write(JSON.stringify({
  plain: Object.fromEntries(screens.map((s) => [s, shortcutRows(s)])),
  none: pick(undefined),
  off: pick({}),
  gap: pick({ evenGap: true }),
  distance: pick({ distance: true }),
  both: pick({ evenGap: true, distance: true }),
  words: pick({ words: true }),
}))
"""


def _shortcuts() -> dict[str, Any]:
    match = _SHORTCUTS.search(JS)
    assert match, "editor.js 에 // <shortcuts> 구획이 없습니다"
    return _node(_SHORTCUT_RUNNER % match.group("body"), {})


def test_flags_off_the_shortcut_panel_is_the_current_one() -> None:
    """깃발이 없으면(지금 앱 판) 단축키 판 줄은 지금 표(`shortcutRows`) 그대로 — Alt 줄 글은
    「정렬선에 붙이지 않기」 이고 거리 줄은 없다."""
    rows = _shortcuts()
    assert rows["none"] == rows["plain"] and rows["off"] == rows["plain"]
    for screen in SCREENS:
        keys = [row[0] for row in rows["plain"][screen]]
        assert "Alt 누른 채(끌지 않을 때)" not in keys
    assert dict(map(tuple, rows["plain"]["ef"]))["Alt 누른 채 끌기"] == "정렬선에 붙이지 않기"


def test_flags_on_change_the_alt_row_and_add_the_distance_row() -> None:
    """같은 간격 깃발은 편집 화면 Alt 줄 글을 「정렬선 · 같은 간격에 붙이지 않기」 로, 거리
    깃발은 층 화면(vf · ef)에만 「Alt 누른 채(끌지 않을 때) : 두 호기 사이 거리」 를 더한다
    (편집은 Alt 줄 바로 다음). 한 화면에 같은 키조합은 두 번 서지 않는다."""
    rows = _shortcuts()
    for screen in ("ef", "eb"):
        assert dict(map(tuple, rows["gap"][screen]))["Alt 누른 채 끌기"] == (
            "정렬선 · 같은 간격에 붙이지 않기"
        )
        assert len(rows["gap"][screen]) == len(rows["plain"][screen])
    assert rows["gap"]["vf"] == rows["plain"]["vf"] and rows["gap"]["vb"] == rows["plain"]["vb"]
    distance = ["Alt 누른 채(끌지 않을 때)", "두 호기 사이 거리"]
    for screen in ("vf", "ef"):
        assert distance in rows["distance"][screen]
        assert len(rows["distance"][screen]) == len(rows["plain"][screen]) + 1
    for screen in ("vb", "eb"):
        assert rows["distance"][screen] == rows["plain"][screen]
    ef = [row[0] for row in rows["both"]["ef"]]
    assert ef.index("Alt 누른 채(끌지 않을 때)") == ef.index("Alt 누른 채 끌기") + 1
    assert rows["distance"]["vf"][-1] == distance
    for screen in SCREENS:
        keys = [row[0] for row in rows["both"][screen]]
        assert len(keys) == len(set(keys)), screen


# 깃발 켠 판의 새 · 바뀐 줄 → 그 줄을 맡는 코드 표식(지금 표 맞댐 `HANDLED` 와 같은 꼴).
FLAGGED_HANDLED: dict[tuple[str, str], str] = {
    ("Alt 누른 채 끌기", "정렬선 · 같은 간격에 붙이지 않기"): (
        "if (EVEN_GAP && !event.altKey) evenGapDrag(aligned, drag"
    ),
    ("Alt 누른 채(끌지 않을 때)", "두 호기 사이 거리"): "S.distanceAlt = event.type === 'keydown'",
}


def test_every_flagged_row_is_handled_in_the_code() -> None:
    """깃발 판에만 있는 줄은 맡는 코드가 있다 — Alt 끌기는 정렬선과 함께 같은 간격도 풀고(같은 Alt),
    거리 줄은 끌지 않을 때의 Alt 를 듣는다(끄는 중이면 거리를 그리지 않는다)."""
    rows = _shortcuts()
    plain = {(r[0], r[1]) for s in SCREENS for r in rows["plain"][s]}
    flagged = {(r[0], r[1]) for s in SCREENS for r in rows["both"][s]}
    assert flagged - plain == set(FLAGGED_HANDLED)
    missing = {row: mark for row, mark in FLAGGED_HANDLED.items() if mark not in JS}
    assert not missing, missing
    assert "showDragGuides(drag, event.altKey)" in JS
    assert "const on = !S.drag && (S.distanceAlt || S.distanceButton)" in JS


def test_flags_come_only_from_the_react_owner_and_default_off() -> None:
    """깃발은 data `reactFlags` 의 참(true)만 켜고 화면 몫을 가른다 — 같은 간격은 편집, 선택
    창은 층 편집, 거리는 층(보기 · 편집). 지금 앱 부품 진입(`space_layout_editor`)은 이 칸을
    넘기지 않는다."""
    flags = _between("  const REACT_FLAGS = ", "  // ---")
    assert "data.reactFlags && typeof data.reactFlags === 'object' ? data.reactFlags : {}" in flags
    assert "const EVEN_GAP = REACT_FLAGS.evenGap === true && !VIEW" in flags
    assert "const SELECT_PANE = REACT_FLAGS.selectPane === true && !VIEW && !FAB" in flags
    assert "const DISTANCE = REACT_FLAGS.distance === true && !FAB" in flags
    assert "reactFlags" not in Path(space_layout_editor.__file__).read_text(encoding="utf-8")


def test_flags_off_nothing_new_is_built_or_wired() -> None:
    """깃발이 꺼지면 새 자리(선택 창 구획 · 거리 단추 · 거리 층 · 서식표)를 세우지 않고 새
    듣기 · 그리기도 부르지 않는다 — 모든 갈래가 깃발 뒤에 있다. 자산 html · css 에는 새 자리가
    없다(JS 가 켠 판에서만 짓는다)."""
    assert "if (SELECT_PANE && !q('.sle-sec[data-sec=\"select-pane\"]'))" in JS
    assert "if (DISTANCE && !q('.sle-distance-toggle'))" in JS
    assert "if (DISTANCE && !svg.querySelector('.sle-distance'))" in JS
    assert "if (EVEN_GAP || SELECT_PANE || DISTANCE || SAVE_ROW) adoptReformCss()" in JS
    assert "host.classList.toggle('is-host-save', SAVE_ROW && !VIEW)" in JS
    # 첫 줄 lead 칸은 개선 지도 섬(data `improve`)도 세운다 — 그 칸이 없으면 꺼진다
    # (`test_space_improve_hooks_js`).
    assert "if ((SAVE_ROW || IMPROVE) && VIEW && !q('slot[name=\"lead\"]')) {" in JS
    assert "const leadSlot = (SAVE_ROW || IMPROVE) && VIEW ? q('slot[name=\"lead\"]') : null" in JS
    report = _between("  function reportEdits() {", "\n  }\n")
    assert "    if (!SAVE_ROW || VIEW || !S.hostEdits) return\n" in report
    keys = _between("  host.onkeydown = (event) => {\n", "    if (VIEW) {")
    assert "    if (leadSlot && !host.contains(event.target)) return\n" in keys
    assert "  if (SAVE_ROW) {\n" in _between("  S.onHostCommand = null\n", "  // ---")
    assert "const selectPaneList = SELECT_PANE ? q('.sle-selpane-list') : null" in JS
    assert "const distanceLayer = DISTANCE ? svg.querySelector('.sle-distance') : null" in JS
    assert "if (EVEN_GAP && drag.mode === 'move') drawEvenGaps(" in JS
    keys = _between("  const keysScreen = ", "keysToggle.onclick")
    assert "if (EVEN_GAP || DISTANCE || WORDS) {" in keys
    for hook in ("    if (SELECT_PANE) schedulePane()\n", "    if (DISTANCE) showDistance()\n"):
        assert hook in _between("  function markSelection() {", "  const overlaps = ")
    fit = _between("  function fitToolbar() {", "\n  }\n")
    lead = "const lead = FAB && leadSlot !== null && leadSlot.assignedElements().length > 0"
    assert lead in fit
    assert "toolbar.classList.toggle('has-lead', lead)" in fit
    assert "for (const step of lead ? LEAD_FIT_STEPS : steps) {" in fit
    names = ("select-pane", "sle-selpane", "sle-distance", "sle-measure", "sle-lead")
    for name in (*names, "sle-host-off", "is-host-save", "is-hfit1", "is-hfit2", "has-lead"):
        assert name not in HTML and name not in CSS
    assert "slot" not in HTML


def test_a_lead_toggle_in_the_fab_toolbar_folds_before_a_second_line() -> None:
    """FAB 보기 도구 줄 왼쪽 끝에 「배치 편집」 켜기가 비친 동안(`has-lead`)은 그 몫만큼 접는 차례가
    늘어난다 — ① 다음 「단축키」 · 「화면 고정」 아이콘만(미확인 대수 글보다 먼저), ② · ③, 찾기 칸
    최소 폭 100, 그래도 넘치면 ⑥. ⑥ 에서는 찾기 칸이 120 에서 제 폭까지만 넓어져 첫 줄이 다시
    접히지 않는다. 켜기가 비치지 않으면 FAB 보기 차례 그대로다."""
    steps = "['is-fit1', 'is-hfit1', 'is-fit2', 'is-fit3', 'is-hfit2', 'is-fit6']"
    assert f"  const LEAD_FIT_STEPS = {steps}\n" in JS
    assert "  const FIT_STEPS = ['is-fit1', 'is-fit2', 'is-fit3', 'is-fit6']\n" in JS
    css = _between("  const REFORM_CSS = `", "\n`\n")
    assert ".sle-toolbar.has-lead.is-hfit2:not(.is-fit6) > .sle-find { min-width: 100px; }" in css
    assert ".sle-toolbar.has-lead.is-fit6 > .sle-find { flex: 1 1 120px; max-width: 200px; }" in css


def test_save_row_hands_apply_and_reset_to_the_screen_row() -> None:
    """저장 줄 깃발 — 편집은 섬 「적용」 · 「처음 상태로」 를 칸째 숨기고(단추 · 잠김 · 칸
    확정은 그대로), 화면 저장 줄이 보낸 사건(React 판 `space/bridge.ts` `ISLAND_COMMAND` 와
    같은 이름)이 숨은 단추를 누른다(잠긴 단추는 눌리지 않는다). 적용 전 변경 수 · 잠긴 까닭 ·
    열린 칸은 회차 · 칸 여닫기마다 바뀐 때만 알린다. 듣는 쪽은 회차마다 갈아 달고 정리 함수가
    걷는다."""
    bridge_path = Path(__file__).resolve().parents[1] / "frontend/src/space/bridge.ts"
    bridge = bridge_path.read_text(encoding="utf-8")
    unlisten = (
        "if (S.onHostCommand) parentElement.removeEventListener(HOST_COMMAND, S.onHostCommand)"
    )
    assert "  const HOST_COMMAND = 'capa-island-command'\n" in JS
    assert "export const ISLAND_COMMAND = 'capa-island-command'\n" in bridge
    wiring = _between("  if (SAVE_ROW && !VIEW) for (const button", "  // ---")
    assert "button.parentElement.classList.add('sle-host-off')" in wiring
    assert "if (act === 'apply') applyButton.click()" in wiring
    assert "else if (act === 'reset') resetButton.click()" in wiring
    assert "else if (act === 'focus') svg.focus({ preventScroll: true })" in wiring
    # 화면이 층을 열지 않기로 하면(확인창을 걷음) 섬이 적어 둔 「… 여는 중…」 을 걷는다 — 편집은
    # 왼쪽 칸 알림(`S.note`), 보기는 고른 것 칸(updateStatus 가 다시 쓴다). 보기에서는 이 말만
    # 듣는다.
    stay = wiring[wiring.index("if (act === 'stay') {") : wiring.index("} else if (VIEW) return")]
    for line in ("S.note = ''", "pickBox.textContent = ''", "updateStatus()"):
        assert line in stay, line
    assert "\n  if (SAVE_ROW) {\n    S.onHostCommand = (event) => {" in wiring
    assert "export type IslandCommand = 'apply' | 'reset' | 'focus' | 'stay'\n" in bridge
    assert "parentElement.addEventListener(HOST_COMMAND, S.onHostCommand)" in wiring
    assert unlisten in wiring
    cleanup = _between("  return () => {\n    if (S.ro) S.ro.disconnect()", "\n  }")
    assert unlisten in cleanup
    status = _between("  function updateStatus() {", "\n  }\n")
    assert "S.hostEdits = { changed, applyLock, resetLock: noChange }\n    reportEdits()" in status
    report = _between("  function reportEdits() {", "\n  }\n")
    assert "const edits = { epoch: S.epoch, ...S.hostEdits, cell: Boolean(S.sheetOpen) }" in report
    assert "if (S.hostEditsSign === sign) return" in report
    assert "setStateValue('edits', edits)" in report
    assert "    S.sheetOpen = { id, col, input, td }\n    reportEdits()\n" in JS
    assert "    S.sheetOpen = null\n    reportEdits()\n" in JS
    assert ".sle.is-host-save .sle-host-off { display: none !important; }" in JS


def test_the_host_lock_scrolls_and_stops_the_screen_scroller_instead_of_streamlit() -> None:
    """고정 깃발(`hostLock` — React 판 주인) — 「화면 고정」 이 Streamlit 본문 칸(`stMain`) 대신
    섬 칸(그림자 뿌리 주인)을 품은 가장 가까운 스크롤 칸을 굴려 편집기 맨 위를 그 칸 위 끝 + 8 에
    맞추고, 그 칸에만 속성을 달아 막는다(React 판 `space/island.css`). 칸 안이 바뀌면 그 칸의
    아이들 크기로 다시 맞추고, 풀 때 · 내릴 때 속성을 걷는다. 깃발이 없으면(지금 앱) 지금 길
    그대로다(2026-12-13 보드 D6-BULK ① 쪽지 — 새 화면 「화면 고정」 결함)."""
    flags = _between("  const REACT_FLAGS = ", "  // ---")
    assert "const HOST_LOCK = REACT_FLAGS.hostLock === true" in flags
    lock = _between(
        "  // ---------------------------------------------------------------- 화면 고정",
        "  function setLock(on) {",
    )
    owner = "HOST_LOCK && parentElement.host instanceof Element ? parentElement.host : null"
    assert f"const islandOwner = {owner}" in lock
    found = "if (flow === 'auto' || flow === 'scroll' || node.hasAttribute(LOCK_ATTR)) return node"
    assert found in lock
    scroller = (
        "islandOwner ? S.lockScroller || hostScroller()"
        " : document.querySelector('[data-testid=\"stMain\"]')"
    )
    assert f"const mainScroller = () => {scroller}" in lock
    cover = _between("  function coverBottom() {", "    const strip")
    assert "return main ? main.getBoundingClientRect().top : 0" in cover
    watch = _between("  function watchMain(on) {", "\n  }\n")
    assert "for (const box of boxes) S.mainRo.observe(box)" in watch
    assert "islandOwner ? (main ? [...main.children] : [])" in watch
    hold = _between("  function holdScroller(on) {", "\n  }\n")
    assert "S.lockScroller = on && islandOwner ? hostScroller() : null" in hold
    toggle = _between("  function setLock(on) {", "\n  }\n")
    assert toggle.index("holdScroller(true)") < toggle.index("alignLock()")
    assert "holdScroller(false)" in toggle
    cleanup = _between("  return () => {\n    if (S.ro) S.ro.disconnect()", "\n  }")
    assert "holdScroller(false)" in cleanup
    css_path = Path(__file__).resolve().parents[1] / "frontend/src/space/island.css"
    island_css = css_path.read_text(encoding="utf-8")
    rule = island_css[island_css.index("[data-space-lock='1']:not(html) {") :][:80]
    assert "overflow: hidden;" in rule


def test_the_host_lock_keeps_the_screen_save_row_inside_the_locked_frame() -> None:
    """고정 깃발 판의 맞춤 자리 — 스크롤 칸 안 저장 줄 표지(`data-space-lock-frame` — React
    판 `UnsavedPanel` 뿌리)가 편집기 위에 서 있으면 그 줄 위 끝을 가림 끝 + 8 에 맞추고 무대
    높이도 그 줄부터 잰다(저장 줄 · 도구 줄 · 도면을 한 틀로 — 2026-12-13 보드 D6-BULK ① 가
    「남김」). 그때는 「저장 안 한 배치가 있습니다 — 화면 고정을 풀고 …」 점 · 풍선이 서지
    않는다. 표지가 없으면(지금 앱 · 확인판) 편집기 맨 위 그대로다."""
    anchor = _between("  function lockAnchor() {", "\n  }\n")
    assert "main.querySelector('[data-space-lock-frame]')" in anchor
    pick = "frame.getBoundingClientRect().top <= host.getBoundingClientRect().top ? frame : host"
    assert pick in anchor
    assert "const main = islandOwner ? mainScroller() : null" in anchor
    mark = _between("  function showLockMark() {", "\n  }\n")
    assert "Boolean(S.lock && data.pendingSave && lockAnchor() === host)" in mark
    align = _between("  function alignLock() {", "\n  }\n")
    assert "const anchor = lockAnchor()" in align
    assert "stage.getBoundingClientRect().top - anchor.getBoundingClientRect().top" in align
    assert "const delta = anchor.getBoundingClientRect().top - top" in align
    assert "host.getBoundingClientRect().top - top" not in align
    panel = (
        Path(__file__).resolve().parents[1] / "frontend/src/screens/space_status/UnsavedPanel.tsx"
    ).read_text(encoding="utf-8")
    assert 'data-testid="capa-space-unsaved"' in panel and 'data-space-lock-frame=""' in panel


# 고정 깃발 판의 칸 고르기 · 막기 · 맞춤 자리를 가짜 DOM 에서 돌린다 — 선언은 editor.js 글자
# 그대로다. 가짜 DOM: <html> > 몸 > 바깥 칸(auto) > 화면 칸(auto) > 감싼 칸 > 섬 주인(그림자
# 뿌리 주인). 막은 칸은 `overflowY` 가 hidden 으로 읽힌다(React 판 `space/island.css`).
_LOCK_DECLS = (
    "const LOCK_ATTR = ",
    "const docEl = ",
    "const islandOwner = ",
    "function hostScroller(",
    "const mainScroller = ",
    "function holdScroller(",
    "function lockAnchor(",
)
_LOCK_RUNNER = """
class Element {
  constructor(name, parent, flow, top) {
    this.name = name
    this.parentElement = parent || null
    this.flow = flow || 'visible'
    this.top = top || 0
    this.attrs = {}
    this.children = []
    if (parent) parent.children.push(this)
  }
  hasAttribute(n) { return Object.prototype.hasOwnProperty.call(this.attrs, n) }
  getAttribute(n) { return this.hasAttribute(n) ? this.attrs[n] : null }
  setAttribute(n, v) { this.attrs[n] = String(v) }
  removeAttribute(n) { delete this.attrs[n] }
  getBoundingClientRect() { return { top: this.top } }
  querySelector(selector) {
    const [, name, value] = selector.match(/^\\[([\\w-]+)(?:="([^"]*)")?\\]$/)
    for (const kid of this.children) {
      const hit = kid.hasAttribute(name) && (value === undefined || kid.attrs[name] === value)
      if (hit) return kid
      const deep = kid.querySelector(selector)
      if (deep) return deep
    }
    return null
  }
}
const window = {
  getComputedStyle: (node) => ({
    overflowY: node.getAttribute('data-space-lock') === '1' ? 'hidden' : node.flow,
  }),
}
function mount(HOST_LOCK, frameTop) {
  const html = new Element('html', null, 'visible')
  const body = new Element('body', html, 'visible')
  const shell = new Element('shell', body, 'auto')
  const screen = new Element('screen', shell, 'auto', 40)
  if (frameTop !== null) {
    new Element('frame', screen, 'visible', frameTop).setAttribute('data-space-lock-frame', '')
  }
  const wrap = new Element('wrap', screen, 'visible')
  const owner = new Element('owner', wrap, 'visible')
  const stMain = new Element('stMain', body, 'auto')
  stMain.setAttribute('data-testid', 'stMain')
  const document = { documentElement: html, querySelector: (s) => html.querySelector(s) }
  const parentElement = { host: owner }
  const host = new Element('sle', null, 'visible', 150)
  const S = {}
  %s
  const name = (node) => (node ? node.name : null)
  const all = [html, body, shell, screen, wrap, owner, stMain]
  const locked = () => all.filter((n) => n.hasAttribute(LOCK_ATTR)).map(name)
  const seen = { owner: name(islandOwner), scroller: name(hostScroller()) }
  seen.main = name(mainScroller())
  seen.anchor = name(lockAnchor())
  holdScroller(true)
  seen.held = { locked: locked(), value: screen.getAttribute(LOCK_ATTR) }
  seen.held.flow = window.getComputedStyle(screen).overflowY
  seen.held.scroller = name(hostScroller())
  seen.held.main = name(mainScroller())
  seen.held.anchor = name(lockAnchor())
  holdScroller(false)
  seen.freed = { locked: locked(), main: name(mainScroller()) }
  return seen
}
process.stdout.write(JSON.stringify({
  above: mount(true, 100),
  below: mount(true, 400),
  none: mount(true, null),
  off: mount(false, 100),
}))
"""


def test_the_host_lock_picks_holds_and_frees_the_nearest_screen_scroller() -> None:
    """고정 깃발 판(React 판 주인)을 가짜 DOM 에서 돌린다 — 「화면 고정」 이 굴리고 막는 칸은 섬
    주인을 품은 가장 가까운 스크롤 칸(화면 칸 — 바깥 칸 · Streamlit `stMain` 아님)이고, 켜면 그
    칸에만 속성이 서며(막혀 hidden 으로 읽혀도 같은 칸을 다시 찾음), 풀면 걷힌다. 맞춤 자리는 저장
    줄 표지가 편집기 위면 그 줄, 아래거나 없으면 편집기다(D6-BULK ① 가). 깃발이 없으면(지금 앱)
    `stMain` 길 그대로이고 아무 칸도 막지 않는다 — 2026-12-13 새 화면 「화면 고정」 결함."""
    out: Any = _node(_LOCK_RUNNER % "\n".join(_js_decl(head) for head in _LOCK_DECLS), {})
    for case in ("above", "below", "none"):
        seen = out[case]
        assert (seen["owner"], seen["scroller"], seen["main"]) == ("owner", "screen", "screen")
        held = seen["held"]
        assert held["locked"] == ["screen"] and held["value"] == "1", case
        assert held["flow"] == "hidden" and held["scroller"] == "screen" == held["main"], case
        assert seen["freed"] == {"locked": [], "main": "screen"}, case
    assert out["above"]["anchor"] == out["above"]["held"]["anchor"] == "frame"
    assert out["below"]["anchor"] == out["none"]["anchor"] == "sle"
    off = out["off"]
    assert (off["owner"], off["scroller"], off["main"]) == (None, None, "stMain")
    assert off["anchor"] == "sle"
    assert off["held"]["locked"] == [] and off["freed"]["locked"] == []


def test_the_words_flag_names_one_step_back_undo_on_the_new_screen() -> None:
    """낱말 깃발(`words` — 2026-12-13 보드 D0-WHEN W-WORDS 나 · 낱말 표 N-1) — 한 걸음
    거꾸로의 이름을 「실행 취소」 에서 「되돌리기」 로 쓴다: 도구 줄 단추 글, 편집 화면 단축키 판
    「Ctrl+Z」 줄, 다른 층으로 보내기 칩 풍선. 다른 줄은 그대로이고 깃발이 없으면(지금 앱)
    「실행 취소」 그대로다."""
    rows = _shortcuts()
    for screen in ("ef", "eb"):
        plain = dict(map(tuple, rows["plain"][screen]))
        named = dict(map(tuple, rows["words"][screen]))
        assert plain["Ctrl+Z"] == "실행 취소" and named["Ctrl+Z"] == "되돌리기"
        assert {k: v for k, v in named.items() if k != "Ctrl+Z"} == {
            k: v for k, v in plain.items() if k != "Ctrl+Z"
        }
    for screen in ("vf", "vb"):
        assert rows["words"][screen] == rows["plain"][screen]
    flags = _between("  const REACT_FLAGS = ", "  // ---")
    assert "const WORDS = REACT_FLAGS.words === true" in flags
    assert "const UNDO_NAME = WORDS ? '되돌리기' : '실행 취소'" in flags
    named_button = (
        "  const undoButton = q('.sle-undo')\n  if (WORDS) setText(undoButton, UNDO_NAME)\n"
    )
    assert named_button in JS
    chip = _between("      chip.title = WORDS", "\n      chip.")
    assert "「되돌리기」 로 돌아옵니다." in chip and "되돌리려면 실행 취소." in chip
    keys = _between("  const keysScreen = ", "keysToggle.onclick")
    assert "if (EVEN_GAP || DISTANCE || WORDS) {" in keys
    assert "{ evenGap: EVEN_GAP, distance: DISTANCE, words: WORDS }" in keys
    assert ">실행 취소</button>" in HTML


def test_the_select_pane_picks_like_a_press_on_the_drawing() -> None:
    """선택 창 줄 누름 · Enter 는 도면 누름과 같은 `select` 다(겹친 순서 · 「적용」 표지를
    건드리지 않는다 — `stackOrder` · `pushUndo` 를 부르지 않음). 다룬 키는 도면 키 처리로 올려
    보내지 않는다(방향키가 고른 것을 옮기지 않게)."""
    wiring = _between("  if (selectPaneList) {", "  const stage = q('.sle-stage')")
    assert "select(row.dataset.id)" in wiring and "select(rows[at].dataset.id)" in wiring
    assert "stackOrder" not in wiring and "pushUndo" not in wiring
    assert wiring.count("event.stopPropagation()") == 2
    paint = _between("  function paintSelectPane() {", "  // ---")
    assert "paneRows(items, PANE_KIND_NAMES)" in paint and "tierOf(m)" in paint
    assert "mark.textContent = '가려짐'" in paint
    assert "node.setAttribute('aria-selected', String(S.selection.has(node.dataset.id)))" in paint


def test_the_distance_alt_never_reaches_the_browser_menu_and_never_shows_while_dragging() -> None:
    """Alt 를 떼는 키는 편집기 안에서 기본 동작을 막고(브라우저 메뉴로 초점이 가지 않게), 끄는
    중에는 거리를 그리지 않는다(끄는 중 Alt 는 지금처럼 정렬선 끔). 듣는 쪽은 칸마다 한 번이다."""
    wiring = _between("    S.distanceEvent = (event) => {", "  if (selectPaneList) {")
    assert "if (event.type === 'keyup') event.preventDefault()" in wiring
    assert "if (!S.distanceBound) {" in wiring
    show = _between("  function showDistance() {", "  // 선택 창(views-36)")
    assert "for (const gap of edgeGaps(a, b))" in show
    assert "unitsText(gap.value, DECIMALS)" in show
    # 도면 키 처리(`host.onkeydown`) 조각에는 Alt 리터럴을 더하지 않는다(지금 표 맞댐 그대로).
    handler = JS[JS.index("  host.onkeydown = (event) => {") :]
    handler = handler[: handler.index("for (const input of fieldInputs) {")]
    assert "'Alt'" not in handler


# 층 보기가 고른 호기를 알리는 함수(`reportChosen`)를 editor.js 글자 그대로 node 로 돌린다 — 깃발 ·
# 화면 종류 · 고른 것만 세우고, 차례마다 부른 뒤 화면이 받은 상태 값을 모은다.
_CHOSEN_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const out = input.cases.map((c) => {
  const { SAVE_ROW, VIEW, FAB } = c
  const sent = []
  const setStateValue = (name, value) => sent.push([name, value])
  const S = { items: new Map(input.items.map((item) => [item.id, item])) }
  %s
  for (const step of c.steps) {
    Object.assign(S, { epoch: step.epoch, selected: step.last, selection: new Set(step.picked) })
    reportChosen()
  }
  return sent
})
process.stdout.write(JSON.stringify({ sent: out }))
"""


def _chosen(cases: list[dict[str, Any]]) -> list[list[list[Any]]]:
    source = _js_decl("const isUnit = ") + "\n" + _js_decl("function reportChosen() {")
    items = [
        {"id": "DEMO-EQ-01", "kind": "unit"},
        {"id": "DEMO-EQ-02", "kind": "unit"},
        {"id": "요소-1", "kind": "area"},
    ]
    sent: list[list[list[Any]]] = _node(_CHOSEN_RUNNER % source, {"cases": cases, "items": items})[
        "sent"
    ]
    return sent


def _step(last: str | None, *picked: str, epoch: str = "v|1") -> dict[str, Any]:
    return {"epoch": epoch, "last": last, "picked": list(picked)}


def test_only_the_floor_view_of_the_save_row_owner_reports_the_chosen_unit() -> None:
    """고른 호기(`chosen`)는 저장 줄 깃발을 켠 층 보기만 알린다 — 지금 앱(깃발 없음) · 편집기 ·
    FAB 전체는 고른 것이 바뀌어도 아무것도 보내지 않는다."""
    body = _js_decl("function reportChosen() {").splitlines()
    assert body[1].strip() == "if (!SAVE_ROW || !VIEW || FAB) return"
    steps = [_step(None), _step("DEMO-EQ-01", "DEMO-EQ-01"), _step(None)]
    kinds = [(True, True, False), (False, True, False), (True, False, False), (True, True, True)]
    floor, plain, editor, fab = _chosen(
        [{"SAVE_ROW": s, "VIEW": v, "FAB": f, "steps": steps} for s, v, f in kinds]
    )
    assert [value["id"] for _name, value in floor] == [None, "DEMO-EQ-01", None]
    assert plain == editor == fab == []


def test_the_chosen_unit_is_reported_from_the_view_branch_of_the_status_line_alone() -> None:
    """부르는 자리는 `updateStatus` 의 보기 갈래 끝 하나다 — 누름 · 찾기 · Esc · 기준일 어느 길로
    고른 것이 바뀌어도 이 줄을 지난다."""
    assert JS.count("reportChosen()") == 2  # 선언 하나 · 부름 하나
    status = _between("  function updateStatus() {", "\n  }\n")
    view = status[status.index("    if (VIEW) {\n") :]
    view = view[: view.index("\n    }\n")]
    assert view.endswith("\n      renderSheet()\n      reportChosen()\n      return")


def test_the_chosen_unit_is_the_last_pressed_one_and_the_same_answer_is_not_sent_twice() -> None:
    """여럿을 고르면 마지막에 누른 호기이고, 도면 요소 · 풀린 고름은 null 이다. 같은 지문(그린
    epoch · 설비명)이면 다시 보내지 않고, epoch 가 바뀌면 같은 호기라도 다시 보낸다."""
    (sent,) = _chosen(
        [
            {
                "SAVE_ROW": True,
                "VIEW": True,
                "FAB": False,
                "steps": [
                    _step("DEMO-EQ-01", "DEMO-EQ-01"),
                    _step("DEMO-EQ-01", "DEMO-EQ-01"),
                    _step("DEMO-EQ-02", "DEMO-EQ-01", "DEMO-EQ-02"),
                    _step("DEMO-EQ-02"),
                    _step("DEMO-EQ-02", "DEMO-EQ-02"),
                    _step("요소-1", "요소-1"),
                    _step("DEMO-EQ-02", "DEMO-EQ-02", epoch="v|2"),
                ],
            }
        ]
    )
    assert sent == [
        ["chosen", {"epoch": "v|1", "id": "DEMO-EQ-01"}],
        ["chosen", {"epoch": "v|1", "id": "DEMO-EQ-02"}],
        ["chosen", {"epoch": "v|1", "id": None}],
        ["chosen", {"epoch": "v|1", "id": "DEMO-EQ-02"}],
        ["chosen", {"epoch": "v|1", "id": None}],
        ["chosen", {"epoch": "v|2", "id": "DEMO-EQ-02"}],
    ]
