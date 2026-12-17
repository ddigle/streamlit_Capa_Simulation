# Purpose: 텃밭마을 창 — 맨 위 열림 · 세 창 요소 · 단추 글자색 · 비치지 않는 닫기 띠 · 아래 줄.

"""창(`frontend/village/ui.js` 의 `UI.open`)은 카드 하나를 다시 채워 쓴다. 브라우저는 감췄다 다시
띄운 상자의 굴림 자리를 되살리고, 감춘 동안에는 굴림 자리를 고쳐 적어도 듣지 않는다 — 그대로면 앞
창을 굴려 둔 만큼 다음 창이 중간부터 보인다. 그 두 가지만 흉내 낸 DOM 으로 창을 잇달아 연다.

가게 · 출하 상자 · 「내 모습」 은 갈래 · 줄을 등록받는 창이다. 밖에서 등록한 것이 없을 때의 요소를
글로 떠 두고 견준다 — 창의 겉을 일부러 바꾸면 이 글도 함께 고친다.

게임 문서는 `color-scheme: dark` 라 글자색을 적지 않은 단추는 흰 글자가 된다. 밝은 판 위의 단추에서
읽히지 않으므로, 글 크기를 적은 단추 꼴은 글자색도 적어야 한다.

창을 굴려도 닫기 단추는 위에 남는다. 그 밑으로 글 · 단추가 비쳐 지나가지 않도록 창 제목은 머리 띠로
붙박이고, 띠와 닫기 단추의 맨 아래 칠은 비치지 않는 빛깔이다. 창 아래에 붙박인 단추
줄(옷장 · 출하 상자)도 비치지 않는 띠라, 흐린 단추여도 그 뒤로 굴러 온 글이 보이지 않는다.

실제 브라우저에서 보는 것은 저장소 밖 하네스가 한다.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from js_runner import run_js_json
from test_village_open import DOM_JS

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

# 창 하나를 글로 — `꼬리표.낱말 크기 [부르는 이름] 눌림 {꼴} ! "글"(자식…)`. 부르는 이름과 풍선 글이
# 다르면 풍선 글도, 단추가 `type=button` 이 아니면 그것도 적는다. 긴 요소는 자식마다 줄을 나눈다
_WINDOWS = (
    DOM_JS
    + r"""
const line = (n, deep = '') => {
  const { 'aria-label': name, 'aria-pressed': on, ...rest } = n.attrs;
  const style = Object.entries(n.style);
  if (n.title && n.title !== name) rest.title = n.title;
  if (n.tag === 'button' && n.type !== 'button') rest.type = n.type;
  if (n.disabled) rest.disabled = true;
  const words = [n.tag + n.className.split(/ +/).filter(Boolean).map((w) => '.' + w).join('')];
  if (n.tag === 'canvas') words.push(n.width + 'x' + n.height);
  if (name) words.push('[' + name + ']');
  if (on) words.push(on === 'true' ? '+' : '-');
  words.push(...Object.entries(rest).map(([k, v]) => k + '=' + v));
  if (style.length) words.push('{' + style.map(([k, v]) => k + ':' + v).join(';') + '}');
  if (n.onclick) words.push('!');
  if (n.text) words.push('"' + n.text + '"');
  const head = words.join(' '), kids = n.childNodes.map((k) => line(k, deep + ' '));
  const flat = head + (kids.length ? '(' + kids.map((k) => k.trim()).join(', ') + ')' : '');
  return deep + (flat.length > 64 && kids.length ? [head, ...kids].join('\n') : flat);
};
run(async () => {
  const g = await game(input.root), out = {};
  g.Shop.shopInit(); g.Ward.wardrobeInit();
  for (const name of ['shop', 'bin', 'avatar']) { g.UI[name](); out[name] = line(win); }
  return out;
});
"""
)

# 밖에서 갈래를 더하지 않은 세 창 — 가게(첫 갈래 「씨앗」) · 출하 상자 · 「내 모습」
# (옷장은 제 갈래 여섯 — 모습 · 옷 · 모자 · 소품 · 탈 · 반려 — 을 시작 함수에서 스스로 건다)
WINDOWS = {
    "shop": """
div [가게]
 button.btn.ghost.x ! "닫기"
 h2 "가게"
 p.mark "가진 돈 900원"
 div.tabs.sh-tabs [갈래] role=group
  button.btn.ghost.on + ! "씨앗"
  button.btn.ghost - ! "집 가구"
  button.btn.ghost - ! "농장 꾸밈"
  button.btn.ghost - ! "꾸밈"
  button.btn.ghost - ! "넓히기"
 div.sh-box
  div.goods
   div.good
    canvas 18x18 {width:36px;height:36px;imageRendering:pixelated}
    div(b "무 씨앗", span "10원 · 3일 · 팔면 35원", br, span "가진 것 5개")
    button.btn ! "사기"
   div.good
    canvas 18x18 {width:36px;height:36px;imageRendering:pixelated}
    div
     b "딸기 씨앗"
     span "20원 · 4일 · 팔면 60원 · 다시 열림"
     br
     span "가진 것 3개"
    button.btn ! "사기"
   div.good
    canvas 18x18 {width:36px;height:36px;imageRendering:pixelated}
    div(b "해바라기 씨앗", span "30원 · 5일 · 팔면 110원", br, span "가진 것 2개")
    button.btn ! "사기"
""",
    "bin": """
div [출하 상자]
 button.btn.ghost.x ! "닫기"
 h2 "출하 상자"
 p.mark "가진 돈 900원"
 div.sh-box
  div.goods
   div.good
    canvas 18x34 {width:18px;height:34px;imageRendering:pixelated}
    div(b "무 4개", span "하나에 35원")
   div.good
    canvas 18x34 {width:18px;height:34px;imageRendering:pixelated}
    div(b "딸기 0개", span "하나에 60원")
   div.good
    canvas 18x34 {width:18px;height:34px;imageRendering:pixelated}
    div(b "해바라기 2개", span "하나에 110원")
  div.sh-act(button.btn.sh-sell ! "모두 팔기 · 360원")
""",
    "avatar": """
div [내 모습]
 button.btn.ghost.x ! "닫기"
 h2 "내 모습"
 div.wd-av
  canvas.wd-view 30x45
  div
   div.tabs.wd-tabs [갈래] role=group
    button.btn.ghost.on + ! "모습"
    button.btn.ghost - ! "옷"
    button.btn.ghost - ! "모자"
    button.btn.ghost - ! "소품"
    button.btn.ghost - ! "탈"
    button.btn.ghost - ! "반려"
   div.wd-box
    p.field(span "아이디 ", b "보라")
    h3 "피부"
    div.pick
     button.on [피부 1] + {background:#f7d6bb} !
     button [피부 2] - {background:#eab48f} !
     button [피부 3] - {background:#c78d65} !
     button [피부 4] - {background:#8d5a3b} !
    h3 "눈"
    div.pick
     button.on [기본 눈] + {background:#f6e4c4} !
      canvas.wd-see 13x13 {width:39px;height:39px;imageRendering:pixelated}
     button [동그란 눈] - {background:#f6e4c4} !
      canvas.wd-see 13x13 {width:39px;height:39px;imageRendering:pixelated}
     button [반짝이는 눈] - {background:#f6e4c4} !
      canvas.wd-see 13x13 {width:39px;height:39px;imageRendering:pixelated}
     button [웃는 눈] - {background:#f6e4c4} !
      canvas.wd-see 13x13 {width:39px;height:39px;imageRendering:pixelated}
    h3 "머리 모양"
    div.pick
     button [짧은 머리] - {background:#f6e4c4} !
      canvas.wd-see 20x18 {width:40px;height:36px;imageRendering:pixelated}
     button.on [긴 머리] + {background:#f6e4c4} !
      canvas.wd-see 20x18 {width:40px;height:36px;imageRendering:pixelated}
     button [올림 머리] - {background:#f6e4c4} !
      canvas.wd-see 20x18 {width:40px;height:36px;imageRendering:pixelated}
     button [챙 모자] - {background:#f6e4c4} !
      canvas.wd-see 20x18 {width:40px;height:36px;imageRendering:pixelated}
     button [단발머리] - {background:#f6e4c4} !
      canvas.wd-see 20x18 {width:40px;height:36px;imageRendering:pixelated}
     button [양 갈래 머리] - {background:#f6e4c4} !
      canvas.wd-see 20x18 {width:40px;height:36px;imageRendering:pixelated}
     button [곱슬머리] - {background:#f6e4c4} !
      canvas.wd-see 20x18 {width:40px;height:36px;imageRendering:pixelated}
    h3 "머리 색"
    div.pick
     button [머리 색 1] - {background:#3b2a20} !
     button [머리 색 2] - {background:#6b4226} !
     button.on [머리 색 3] + {background:#c4823f} !
     button [머리 색 4] - {background:#e9c46a} !
     button [머리 색 5] - {background:#2f3a4f} !
     button [머리 색 6] - {background:#b5485d} !
     button [은색] - {background:#b8c2cc} !
     button [분홍] - {background:#f49ac1} !
     button [하늘] - {background:#7fb2e5} !
     button [보라] - {background:#9d93e8} !
 div.row.wd-act
  button.btn.ghost ! "돌려 보기"
  button.btn.ghost ! "아무렇게나"
  button.btn.on aria-disabled=false ! "이대로 하기"
""",
}


def test_every_window_opens_at_its_top() -> None:
    """앞 창을 어디까지 굴렸든 다음 창은 맨 위부터다."""
    game = json.dumps(GAME_DIR.as_uri() + "/")
    assert run_js_json(_RUNNER, what="village windows", stdin=game) == [0, 0, 0, 0]


def test_the_three_windows_stand_as_they_did() -> None:
    """밖에서 등록한 것이 없으면 가게 · 출하 상자 · 「내 모습」 은 요소 하나까지 이 글 그대로다."""
    root = json.dumps({"root": GAME_DIR.as_uri() + "/"})
    got = run_js_json(_WINDOWS, what="village three windows", stdin=root)
    assert isinstance(got, dict)
    assert {name: text.strip() for name, text in WINDOWS.items()} == got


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


def _rules() -> dict[str, str]:
    css = (GAME_DIR / "village.css").read_text(encoding="utf-8")
    text = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    got: dict[str, str] = {}
    for names, body in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
        for name in names.split(","):
            got[name.strip()] = got.get(name.strip(), "") + ";" + body
    return got


def _solid(body: str) -> bool:
    """칠의 맨 아래 겹이 알파 없는 빛깔(palette.js 의 #rrggbb)인가."""
    paint = re.findall(r"(?:^|;)background:([^;]*)", body)
    if not paint:
        return False
    layers, deep = [""], 0
    for ch in paint[-1]:
        deep += (ch == "(") - (ch == ")")
        if ch == "," and deep == 0:
            layers.append("")
        else:
            layers[-1] += ch
    last = re.fullmatch(r"var\(--([\w-]+)\)", layers[-1].strip())
    pal = (GAME_DIR / "palette.js").read_text(encoding="utf-8")
    key = last and re.search(rf"['\s]{re.escape(last.group(1))}'?: PAL\.(\w+),", pal)
    hexa = key and re.search(rf"\s{key.group(1)}: '(#[0-9a-f]+)',", pal)
    return hexa is not None and len(hexa.group(1)) == 7


def test_the_close_button_stands_on_a_solid_title_band() -> None:
    """창 제목 · 닫기 단추가 붙박이고, 띠와 닫기는 비치지 않으며, 닫기가 띠보다 위다."""
    rules = _rules()
    head, band = rules.get(".card>h2", ""), rules.get(".card>h2::before", "")
    close = rules.get(".card .x", "")
    assert "position:sticky" in head and "position:sticky" in close
    assert _solid(band)
    assert _solid(rules.get(".panel .btn.ghost.x", ""))
    z = [int(m.group(1)) if (m := re.search(r"z-index:(-?\d+)", b)) else 0 for b in (head, close)]
    assert z[1] > z[0]


def test_the_bottom_button_rows_stand_on_a_solid_band() -> None:
    """창 아래에 붙박인 단추 줄 — 옷장 「돌려 보기 · 아무렇게나 · 이대로 하기」 와 출하 상자
    「모두 팔기」 — 은 붙박인 띠가 단추를 감싸고, 띠의 칠이 비치지 않는 빛깔이다. 흐린
    단추(.btn:disabled 의 opacity)는 단추째 옅어지므로 단추에 칠을 두면 뒤가 비친다."""
    rules = _rules()
    for row in (".wd-act", ".sh-act"):
        body = rules.get(row, "")
        assert "position:sticky" in body, row
        assert _solid(body), row
    assert "position:sticky" not in rules.get(".sh-sell", "")
    shop = (GAME_DIR / "feats" / "shop.js").read_text(encoding="utf-8")
    assert re.search(r"el\('div', 'sh-act'\)[^\n]*\.append\(sell\)", shop)
