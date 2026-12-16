# Purpose: 텃밭마을에서 공개 말 칸에 친 글쇠가 둘만의 말(1:1) 칸이나 집 꾸미기로 새지 않는지 본다.

"""공개 말 칸(`frontend/village/ui.js` 의 `#sayIn`)과 창 전체의 글쇠 처리기
(`frontend/village/input.js` 의 `bindInput`)를 node 에서 함께 걸고, 글쇠가 말 칸에서 창으로 오르는
것까지 흉내 낸 DOM 으로 친다.

- **Enter**: 1:1 쪽을 펼쳐 둔 동안 창의 Enter 는 초점을 1:1 칸으로 옮긴다. 말 칸의 Enter 가 거기까지
  오르면 다음 공개 말이 1:1 로 나간다 — 잇달아 친 두 줄이 모두 공개 말이고 초점이 말 칸에 남아야
  한다. 한글 조합을 끝내는 Enter 는 보내지도, 오르지도 않는다.
- **Esc**: 말 칸에서 빠지기만 한다 — 들고 있던 가구와 꾸미기는 그대로다.

놀이 판을 펴 둔 때와 실제 브라우저에서 보는 것은 저장소 밖 하네스(`fix_last.py`)가 한다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"

_RUNNER = r"""
const game = JSON.parse(require('fs').readFileSync(0, 'utf8'));
// 흉내 DOM — 초점 · 듣기 · 감춤만 진짜처럼 움직인다
const heard = {}, nodes = {};
const node = (id, tagName = 'DIV') => {
  const on = {};
  const it = {
    id, tagName, on, value: '', hidden: false, textContent: '', dataset: {}, style: {},
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false }, children: [],
    addEventListener: (type, f) => { (on[type] = on[type] || []).push(f); },
    focus() { document.activeElement = it; },
    blur() { if (document.activeElement === it) document.activeElement = null; },
    contains: (x) => x === it, getContext: () => ({}), querySelector: () => null,
    append() {}, after() {}, setAttribute() {}, getAttribute: () => null, remove() {},
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 0, height: 0 }),
  };
  return it;
};
const INPUTS = ['#sayIn', '#talkIn', '#plIn'];
globalThis.document = {
  activeElement: null, addEventListener() {}, createTextNode: (t) => t,
  createElement: (tag) => node(tag, tag.toUpperCase()), querySelectorAll: () => [],
  querySelector: (q) => (
    nodes[q] = nodes[q] || node(q, INPUTS.includes(q) ? 'INPUT' : 'DIV')),
};
globalThis.addEventListener = (type, f) => { (heard[type] = heard[type] || []).push(f); };
globalThis.ResizeObserver = class { observe() {} };
globalThis.matchMedia = () => ({ matches: false });
async function main() {
  const { NET, S, UI, holdStage } = await import(game + 'state.js');
  await import(game + 'ui.js');
  const Input = await import(game + 'input.js');
  const cv = node('cv', 'CANVAS');
  const room = { presence() {}, send: () => null, onMessage: () => () => {} };
  holdStage(cv, null, null, null, { me: () => null, activity() {}, room });
  // 그림이 드는 것 · 이 시험 밖의 화면은 비운다
  for (const k of ['hotbar', 'emotes', 'net', 'hud', 'deco', 'where', 'people']) UI[k] = () => {};
  const toasts = []; UI.toast = (m) => toasts.push(m);
  S.save = { look: '00000', inv: {} };
  UI.init(); Input.bindInput();
  const said = []; UI.log = (who, m) => said.push(m); NET.connected = true;
  // 글쇠 하나 — 초점이 있는 칸이 먼저 듣고, 막지 않았으면 창까지 오른다
  const key = (code, more = {}) => {
    const at = document.activeElement || cv; let up = true;
    const ev = { key: code, code, target: at, preventDefault() {}, ...more };
    ev.stopPropagation = () => { up = false; };
    for (const f of at.on.keydown || []) f(ev);
    if (up) for (const f of heard.keydown) f(ev);
    return document.activeElement && document.activeElement.id;
  };
  // 곁 판에 1:1 쪽을 펼쳐 둔 채
  nodes['#side'].hidden = false; nodes['#talkPane'].hidden = false;
  UI.modalOpen = () => false;
  const line = (m, more) => {
    // 초점이 간 칸에 이어서 친다 — 샌 초점이면 글도 그 칸으로 간다
    document.activeElement.value = m; S.sayTok = 3; return key('Enter', more);
  };
  const say = nodes['#sayIn']; say.focus();
  const out = {};
  out.lines = { at: [line('하나'), line('두울')], said: [...said] };
  say.focus(); said.length = 0;
  out.composing = { at: line('세엣', { isComposing: true }), said: [...said], left: say.value };
  // 초점이 게임 화면이면 Enter 는 1:1 칸으로 — 위가 이 길에 닿지 않은 것임을 보인다
  cv.focus(); out.stage = key('Enter');
  S.deco.on = true; S.deco.hold = { t: 'teddy', r: 0, from: 'inv' }; say.focus();
  out.esc = { at: key('Escape'), hold: !!S.deco.hold, deco: S.deco.on };
  out.toasts = toasts;
  return out;
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 글쇠를 쳐 본 값."""
    stdin = json.dumps(GAME_DIR.as_uri() + "/")
    got = run_js_json(_RUNNER, what="village say keys", stdin=stdin)
    assert isinstance(got, dict)
    return got


def test_lines_typed_in_a_row_stay_public(ran: dict[str, Any]) -> None:
    """1:1 쪽을 펼쳐 둔 채 공개 말 칸에 잇달아 친 두 줄은 모두 공개 말이고 초점은 그 칸이다."""
    assert ran["lines"] == {"at": ["#sayIn", "#sayIn"], "said": ["하나", "두울"]}
    assert ran["toasts"] == []


def test_the_enter_that_ends_a_syllable_sends_nothing(ran: dict[str, Any]) -> None:
    """한글 조합을 끝내는 Enter 는 보내지 않고 글과 초점을 그대로 둔다."""
    assert ran["composing"] == {"at": "#sayIn", "said": [], "left": "세엣"}


def test_enter_on_the_stage_goes_to_the_open_talk(ran: dict[str, Any]) -> None:
    """게임 화면에서 누른 Enter 는 펼친 1:1 칸으로 간다."""
    assert ran["stage"] == "#talkIn"


def test_esc_only_leaves_the_say_box(ran: dict[str, Any]) -> None:
    """말 칸의 Esc 는 게임 화면으로 초점만 옮긴다 — 든 가구 · 꾸미기는 그대로다."""
    assert ran["esc"] == {"at": "cv", "hold": True, "deco": True}
