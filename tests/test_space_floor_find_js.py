# Purpose: 새 화면 층 보기의 「설비 찾기」 칸 — 서는 때 · 고른 뒤 · 시선 끌기 · 접기를 본다.

"""새 화면(React 판)은 층 보기 도구 줄에도 FAB 과 같은 「설비 찾기」 칸을 세운다.

- 켜는 것은 저장 줄이 있는 React 판 주인이 층 보기 data 에 얹은 `find` 다(`FLOOR_FIND`). 지금 앱은
  층 data 에 `find` 를 싣지 않아(`test_space_unit_search`) 섬이 지금 꼴 그대로다. 층 배치 편집에는
  없다.
- 이 층 도면에 보이는 호기는 보내지 않고 그 자리에서 맞추고, 다른 층 호기와 이 층 도면에 없거나 그
  날 숨은 호기는 FAB 처럼 `find` 를 보낸다.
- 화면을 다 옮긴 뒤 그 호기 테에 시선을 한 번 끈다(「호기 정보」 목록 줄과 같은 테 · 같은 값).

고르기 · 잠금은 `editor.js` 선언을 글자 그대로 떼어 node 로 돌린다(node·bun 이 없으면 건너뛰고
CI 에서는 실패). 칸 자리 · 확대 · 움직임은 브라우저로 본다.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from space_editor_js import JS, between
from test_space_module_group import _js_decl, _node

_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
process.stdout.write(JSON.stringify(input.cases.map((c) => {
  const sent = []
  const { VIEW, FLOOR_FIND, OPEN_CONFIRM = '', data = { find: {} } } = c
  const FAB = c.fab === true
  const FLOOR = c.floor
  const FIND = { names: Object.keys(c.units), floors: new Map(Object.entries(c.units)) }
  const groups = new Map(c.here.map((id) => [id, { __visible: !(c.hidden || []).includes(id) }]))
  const S = { epoch: 'e1', items: new Map(c.here.map((id) => [id, { id }])), groups, note: '' }
  const isUnit = () => true
  const findInput = { value: 'x', disabled: false, blur() { sent.push(['blur']) } }
  const pickBox = { textContent: '', title: '' }
  const setFindOpen = () => {}
  const findOpen = () => false
  const hasPendingEdits = () => c.pending === true
  const updateStatus = () => {}
  const lockWith = (node, reason) => sent.push(['lock', reason])
  const applyFocus = (focus) => sent.push(['here', focus.id, focus.token])
  const notePick = () => sent.push(['pick'])
  const setTriggerValue = (name, value) => sent.push([name, value])
  const window = { confirm: (text) => { sent.push(['ask', text]); return c.yes === true } }
  __DECLS__
  for (const name of c.names || []) pickFind(name)
  if (c.lock) syncFindLock()
  const told = sent.filter((row) => row[0] !== 'blur')
  return { sent: told, text: pickBox.textContent, left: findInput.value }
})))
"""

UNITS = {"DEMO-EQ-01": "C1 2F", "DEMO-EQ-02": "C1 2F", "DEMO-EQ-09": "C3 1F"}


def _run(*cases: dict[str, Any]) -> list[dict[str, Any]]:
    decls = _js_decl("function pickFind(name) {") + _js_decl("function syncFindLock() {")
    base = {"VIEW": True, "FLOOR_FIND": True, "floor": "C1 2F", "units": UNITS}
    payload = {"cases": [{**base, "here": ["DEMO-EQ-01"], **case} for case in cases]}
    result: Any = _node(_RUNNER.replace("__DECLS__", decls), payload)
    return list(result)


def test_a_unit_on_this_drawing_is_fitted_here_without_asking_the_server() -> None:
    """이 층 도면에 있는 호기 — 층을 열 것이 없어 보내지도 묻지도 않고 그 자리에서 맞춘다. 같은
    호기를 다시 골라도 새 토큰이라 또 맞춘다. 층 사용 초안이 있어도 확인 창을 띄우지 않는다."""
    again, draft = _run(
        {"names": ["DEMO-EQ-01", "DEMO-EQ-01"]},
        {"names": ["DEMO-EQ-01"], "OPEN_CONFIRM": "「{target}」 층을 열까요?"},
    )
    assert again["sent"] == [
        ["here", "DEMO-EQ-01", "here-1"],
        ["pick"],
        ["here", "DEMO-EQ-01", "here-2"],
        ["pick"],
    ]
    assert draft["sent"] == [["here", "DEMO-EQ-01", "here-1"], ["pick"]]
    assert again["text"] == draft["text"] == "" and again["left"] == ""


def test_a_unit_of_another_floor_goes_the_fab_way_with_the_same_question() -> None:
    """다른 층 호기 — FAB 칸처럼 `find` 를 보낸다. 버려질 층 사용 초안이 있으면 같은 확인 창(그
    설비의 층 이름)을 먼저 띄우고, 「취소」 면 보내지 않는다."""
    ask = "「{target}」 층을 열까요?"
    plain, yes, no = _run(
        {"names": ["DEMO-EQ-09"]},
        {"names": ["DEMO-EQ-09"], "OPEN_CONFIRM": ask, "yes": True},
        {"names": ["DEMO-EQ-09"], "OPEN_CONFIRM": ask, "yes": False},
    )
    sent = {"epoch": "e1", "name": "DEMO-EQ-09", "discard": False}
    assert plain["sent"] == [["find", sent]]
    assert plain["text"] == "C3 1F 여는 중…"
    asked = ["ask", "「C3 1F」 층을 열까요?"]
    assert yes["sent"] == [asked, ["find", {**sent, "discard": True}]]
    assert no["sent"] == [asked] and no["text"] == ""


def test_a_unit_of_this_floor_off_the_drawing_is_sent_without_the_opening_word() -> None:
    """이 층이지만 도면에 없는 호기(미배치 · 제외)와 그 날 숨은 호기(반출 마침 · 겹친 반입 예정) —
    FAB 에서 찾은 때와 같은 까닭을 말하게 `find` 를 보내되, 이미 연 층이라 확인 창도 「여는 중…」
    글도 없다(도면이 다시 서지 않으면 그 글이 남는다)."""
    ask = "「{target}」 층을 열까요?"
    off, hidden = _run(
        {"names": ["DEMO-EQ-02"], "OPEN_CONFIRM": ask},
        {"names": ["DEMO-EQ-01"], "OPEN_CONFIRM": ask, "hidden": ["DEMO-EQ-01"]},
    )
    assert off["sent"] == [["find", {"epoch": "e1", "name": "DEMO-EQ-02", "discard": False}]]
    assert hidden["sent"] == [["find", {"epoch": "e1", "name": "DEMO-EQ-01", "discard": False}]]
    assert off["text"] == hidden["text"] == ""


def test_the_fab_box_keeps_its_way_and_a_wrong_name_is_quiet() -> None:
    """FAB 칸(`FLOOR_FIND` 거짓)은 지금 그대로다 — 호기 이름이 무엇이든 `find` 를 보내고 「여는
    중…」 을 적는다. 후보에 없는 이름은 아무 일도 없다."""
    fab, wrong = _run(
        {"FLOOR_FIND": False, "fab": True, "floor": "FAB 전체", "names": ["DEMO-EQ-01"]},
        {"names": ["NOPE"]},
    )
    assert fab["sent"] == [["find", {"epoch": "e1", "name": "DEMO-EQ-01", "discard": False}]]
    assert fab["text"] == "C1 2F 여는 중…"
    assert wrong["sent"] == []


def test_the_box_waits_locked_until_the_candidates_arrive() -> None:
    """잠금 — 층 보기 칸은 후보를 아직 받지 못한 동안(`find` 가 null) 그 까닭으로 잠기고, 받았는데
    비었으면 FAB 과 같은 글이다. 칸이 없는 층(지금 앱 · 배치 편집)은 잠금도 걸지 않는다."""
    waiting, empty, ready, none = _run(
        {"lock": True, "data": {"find": None}, "units": {}},
        {"lock": True, "units": {}},
        {"lock": True},
        {"lock": True, "FLOOR_FIND": False},
    )
    assert waiting["sent"] == [["lock", "설비 목록을 아직 받지 못했습니다"]]
    assert empty["sent"][0][1].startswith("찾을 설비가 없습니다")
    assert ready["sent"] == [["lock", ""]]
    assert none["sent"] == []


def test_only_a_react_floor_view_with_find_in_its_data_gets_the_box() -> None:
    """칸은 저장 줄이 있는 React 판 주인의 층 보기에 `find` 가 실린 때만 선다 — 자산 html 은
    FAB 만의 칸(`sle-fab-only`) 그대로이고 켠 때만 그 표지를 뗀다."""
    assert "const FLOOR_FIND = SAVE_ROW && VIEW && !FAB && data.find !== undefined" in JS
    marks = "for (const node of [findInput.closest('.sle-find'), findList])"
    assert f"{marks} node.classList.toggle('sle-fab-only', !FLOOR_FIND)\n  syncFindLock()" in JS


def test_the_found_unit_gets_one_look_after_the_view_has_moved() -> None:
    """시선 끌기 — 고르기 · 확대 · 창 비키기를 마친 뒤 그 호기 테에 건다(옮기면 테가 걷힌다). 도면에
    없거나 그 날 숨은 호기는 그 앞에서 끝난다. 「설비 찾기」 칸이 층 보기에도 서는 새 화면만이다."""
    body = _js_decl("function applyFocus(focus = data.focus) {")
    assert body.index("if (shift) panBy(") < body.index("if (FLOOR_FIND) attractRing(item)")
    assert body.index("if (!onCanvas(item)) return") < body.index("attractRing(item)")
    ring = _js_decl("function attractRing(item) {")
    assert "overlay.querySelector('.sle-group-box')" in ring and "'.sle-rect'" in ring
    assert "attractTo([ring.getBoundingClientRect()], 'pick')" in ring


_FOCUS_RUNNER = """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'))
process.stdout.write(JSON.stringify(input.cases.map((c) => {
  const sent = []
  const { VIEW = true, FLOOR_FIND = true, FAB = false } = c
  const data = { focus: null }
  const units = new Map(c.here.map((id) => [id, { id }]))
  const groups = new Map(c.here.map((id) => [id, {
    __visible: !(c.hidden || []).includes(id),
    querySelector: () => ({ getBoundingClientRect: () => ({}) }),
  }]))
  const S = {
    epoch: 'e1', items: units, groups, focusSeen: new Set(), covered: new Set(), sheetWin: null,
  }
  const isUnit = () => true
  const onCanvas = () => true
  const expanded = (list) => list
  const bbox = (list) => list
  const LIST_ROW_ZOOM = 3
  const sheetBox = null
  const stage = null
  const select = (id) => sent.push(['select', id])
  const zoomToBox = () => sent.push(['zoom'])
  const panBy = () => sent.push(['pan'])
  const unitsPerPx = () => 1
  const clearOfSheet = () => null
  const attractRing = (item) => sent.push(['ring', item.id])
  const setTriggerValue = (name, value) => sent.push([name, value.id])
  const queueMicrotask = (run) => run()
  __DECLS__
  for (const focus of c.focuses) applyFocus(focus)
  return sent
})))
"""


def _focus(*cases: dict[str, Any]) -> list[list[list[Any]]]:
    decls = _js_decl("function focusPlan(focus, seen, known, hidden) {") + _js_decl(
        "function applyFocus(focus = data.focus) {"
    )
    payload = {"cases": [{"here": ["DEMO-EQ-01", "DEMO-EQ-02"], **case} for case in cases]}
    result: Any = _node(_FOCUS_RUNNER.replace("__DECLS__", decls), payload)
    return list(result)


def test_a_unit_handed_back_from_3d_gets_the_same_one_look() -> None:
    """3D 를 끄고 도면으로 돌아오면 새 화면 층 보기가 보던 설비를 `focus`(토큰 `3d-n` — 끌 때마다
    새 수)로 넘긴다. 「설비 찾기」 와 같은 길(`applyFocus`)이라 그 호기도 고르고 맞춘 뒤 시선 끌기
    테가 한 번 선다 — 3D 에서 온 토큰이라고 거르지 않는다(총괄이 「둔다」 로 정한 거동). 같은 토큰은
    다시 걸지 않고, 그 날 숨은 호기는 고르지도 걸지도 않으며, 「설비 찾기」 칸이 없는 지금 앱 층
    보기에는 걸지 않는다."""
    root = Path(__file__).resolve().parents[1]
    screen = root / "frontend" / "src" / "screens" / "space_status" / "SpaceStatusScreen.tsx"
    assert "token: `3d-${handedCount.current}`" in screen.read_text(encoding="utf-8")
    first = {"id": "DEMO-EQ-01", "token": "3d-1"}
    again = {"id": "DEMO-EQ-02", "token": "3d-2"}
    handed, twice, hidden, old_app = _focus(
        {"focuses": [first, again]},
        {"focuses": [first, first]},
        {"focuses": [first], "hidden": ["DEMO-EQ-01"]},
        {"focuses": [first], "FLOOR_FIND": False},
    )
    assert handed == [
        ["select", "DEMO-EQ-01"],
        ["zoom"],
        ["ring", "DEMO-EQ-01"],
        ["select", "DEMO-EQ-02"],
        ["zoom"],
        ["ring", "DEMO-EQ-02"],
    ]
    assert twice == handed[:3]
    assert hidden == [["focusHidden", "DEMO-EQ-01"]]
    assert old_app == handed[:2]


def test_the_floor_toolbar_folds_words_before_a_second_line() -> None:
    """칸 하나가 늘어도 한 줄이 먼저다 — 「레이아웃 인쇄」 다음에 「단축키」 · 「화면 고정」 을
    아이콘만으로, 그다음 칸을 줄이고, 그래도 넘치면 둘째 줄이다. 고른 호기 글은 칸을 줄이기 전까지
    최소 폭(설비명 몫)을 지키고, 그 뒤로는 남는 몫이라 말줄임될 수 있다."""
    steps = "['is-vfit1', 'is-hfit1', 'is-hfit2', 'is-fit6']"
    assert f"  const FIND_FIT_STEPS = {steps}\n" in JS
    fit = between("  function fitToolbar() {", "\n  }\n")
    assert "FLOOR_FIND ? FIND_FIT_STEPS : VIEW_FIT_STEPS" in fit
    assert "toolbar.classList.toggle('has-floor-find', FLOOR_FIND)" in fit
    css = between("  const REFORM_CSS = `", "\n`\n")
    assert ".has-floor-find:not(.is-hfit2) > .sle-pick { min-width: 120px; }" in css
    narrow = ".has-floor-find.is-hfit2:not(.is-fit6) > .sle-find"
    assert f"{narrow} {{ flex-basis: 120px; min-width: 100px; }}" in css
    assert ".has-floor-find.is-fit6 > .sle-find { flex: 1 1 120px; max-width: 200px; }" in css
