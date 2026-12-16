# Purpose: 텃밭마을 창이 늘 맨 위부터 열리는지, 글이 든 단추가 제 글자색을 적는지 본다.

"""창(`frontend/village/ui.js` 의 `UI.open`)은 카드 하나를 다시 채워 쓴다. 브라우저는 감췄다 다시
띄운 상자의 굴림 자리를 되살리고, 감춘 동안에는 굴림 자리를 고쳐 적어도 듣지 않는다 — 그대로면 앞
창을 굴려 둔 만큼 다음 창이 중간부터 보인다. 그 두 가지만 흉내 낸 DOM 으로 창을 잇달아 연다.

게임 문서는 `color-scheme: dark` 라 글자색을 적지 않은 단추는 흰 글자가 된다. 밝은 판 위의 단추에서
읽히지 않으므로, 글 크기를 적은 단추 꼴은 글자색도 적어야 한다.

실제 브라우저에서 보는 것은 저장소 밖 하네스가 한다.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from js_runner import run_js_json

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"

_RUNNER = r"""
const game = JSON.parse(require('fs').readFileSync(0, 'utf8'));
// 흉내 DOM — 낱말 표(classList)와 굴림 자리만 진짜처럼 움직인다
const node = () => {
  const words = new Set();
  return {
    classList: {
      add: (w) => words.add(w), remove: (w) => words.delete(w), contains: (w) => words.has(w),
    },
    append() {}, setAttribute() {}, focus() {}, closest: () => null, querySelector: () => null,
  };
};
const nodes = { '#modal': node(), '#card': node() };
let rolled = 0;
Object.defineProperty(nodes['#card'], 'scrollTop', {
  get: () => (nodes['#modal'].classList.contains('on') ? rolled : 0),
  set: (v) => { if (nodes['#modal'].classList.contains('on')) rolled = v; },
});
globalThis.document = {
  querySelector: (q) => (nodes[q] = nodes[q] || node()), createElement: node, activeElement: null,
};
async function main() {
  const { UI, holdStage } = await import(game + 'state.js');
  await import(game + 'ui.js');
  holdStage(node(), null, null, null, null);
  const card = nodes['#card'], out = [];
  for (const down of [422, 300, 0]) {
    UI.open('창', () => {}); out.push(card.scrollTop);
    card.scrollTop = down; UI.close();
  }
  // 열려 있는 창에서 다른 창으로 바로 바꿔 열 때
  UI.open('창', () => {}); card.scrollTop = 150; UI.open('다른 창', () => {});
  return [...out, card.scrollTop];
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""


def test_every_window_opens_at_its_top() -> None:
    """앞 창을 어디까지 굴렸든 다음 창은 맨 위부터다."""
    game = json.dumps(GAME_DIR.as_uri() + "/")
    assert run_js_json(_RUNNER, what="village windows", stdin=game) == [0, 0, 0, 0]


def test_buttons_with_text_name_their_color() -> None:
    """꼴 파일에서 글꼴을 적은 단추 줄은 글자색도 적는다."""
    text = (GAME_DIR / "village.css").read_text(encoding="utf-8")
    css = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    rules = re.findall(r"([^{}]+)\{([^{}]*)\}", css)
    sized = {
        name.strip(): body
        for name, body in rules
        if re.search(r"(^|[\s,])(\S*\bbutton|\.btn|\.fi)$", name.strip()) and "font:" in body
    }
    assert {".btn", ".fi", ".pick button"} <= set(sized)
    bare = [name for name, body in sized.items() if not re.search(r"(^|;)color:", body)]
    assert bare == []
