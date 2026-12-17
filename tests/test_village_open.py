# Purpose: 텃밭마을 가게 · 옷장에 갈래를 더하는 자리와 문 · 사기 · 두 번 누르기 · 출하 줄을 본다.
# ruff: noqa: E501

"""가게(`feats/shop.js`)와 옷장(`feats/wardrobe.js`)은 갈래 · 출하 줄 · 미리보기를 밖에서 받는다.
가게는 제 갈래 다섯(씨앗 · 집 가구 · 농장 꾸밈 · 꾸밈 · 넓히기)을 세우고 옷장은 제 갈래 여섯(모습 · 옷 · 모자 · 소품 · 탈 · 반려)을
스스로 건다(그때의 세 창은 `test_village_windows.py`, 가게 갈래 넷의 속은 `test_village_shop.py`, 넓히기는 `test_village_widen.py`, 옷장 갈래 여섯의
속은 `test_village_wardrobe.py` · `test_village_pet_adopt.py` 가 본다). 여기서는 **가짜 갈래를 더 등록했을 때**를 작은 가짜 DOM 위에서 실제로 돌려 본다.

- **갈래**: 둘부터 줄이 서고, 누르면 그 갈래만 서며, 다시 채워도 초점이 제 칸에 남는다.
- **문**(`rules/open.js`): 하나씩 닫은 사본에서 그 갈래만 빠지고, 저장을 읽은 결과는 같다. 닫힌
  전신탈도 이미 가진 사람에게는 남는다.
- **사기**: 모자란 돈 · 밀린 창이면 안 사고, 산 것은 바로 적힌다. 적다가 다른 창의 판이 들어오면
  산 것이 아니다.
- **두 번 누르기**: 3초 안에 다시 눌러야 한다.
- **미리보기**: 두 창을 어떻게 오가도 움직이는 타이머는 하나이고, 닫으면 멎는다.
- **출하 상자**: 더한 줄까지 함께 팔고, 돈은 상한을 넘지 않는다.

폭 · 자리 · 붙박이는 저장소 밖 하네스(`win_seat.py`)가 진짜 브라우저로 본다.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
GATES = ("stage", "suit", "herd", "pet", "grow", "feed", "pwear")
# 가게가 제 손으로 세우는 갈래 — 등록한 차례
OWN = ["씨앗", "집 가구", "농장 꾸밈", "꾸밈", "넓히기"]

# 작은 가짜 DOM — 요소 나무 · 초점 · 누르기 · 고르기(#id · .낱말 · 태그, 빈칸은 아래 어디든)만
# 진짜처럼 움직인다. 캔버스는 점까지 그린다. 타이머는 시험이 손으로 돌린다
DOM_JS = (
    CANVAS_JS
    + r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
Object.assign(Ctx.prototype, {
  clearRect() { this.d.fill(0); }, beginPath() {}, ellipse() {}, fill() {},
});
class Node {
  constructor(tag) {
    Object.assign(this, { tag, childNodes: [], up: null, hidden: false, className: '', id: '',
      disabled: false, style: {}, dataset: {}, attrs: {}, text: '', title: '', inert: false,
      scrollTop: 0 });
    const words = () => this.className.split(' ').filter(Boolean);
    this.classList = {
      contains: (w) => words().includes(w),
      toggle: (w, on = !words().includes(w)) => {
        this.className = [...words().filter((x) => x !== w), ...(on ? [w] : [])].join(' ');
      },
      add: (w) => this.classList.toggle(w, true), remove: (w) => this.classList.toggle(w, false),
    };
  }
  set textContent(v) { for (const k of this.childNodes) k.up = null; this.childNodes = []; this.text = String(v); }
  get textContent() { return this.text + this.childNodes.map((k) => k.textContent).join(''); }
  get children() { return this.childNodes; }
  get lastChild() { return this.childNodes[this.childNodes.length - 1] ?? null; }
  get firstChild() { return this.childNodes[0] ?? null; }
  append(...more) { for (const k of more) { if (k.up) k.remove(); k.up = this; this.childNodes.push(k); } }
  remove() {
    if (!this.up) return;
    this.up.childNodes.splice(this.up.childNodes.indexOf(this), 1); this.up = null;
  }
  setAttribute(k, v) { this.attrs[k] = v; }
  contains(n) { for (let x = n; x; x = x.up) if (x === this) return true; return false; }
  get isConnected() { return page.contains(this); }
  get all() { return this.childNodes.flatMap((k) => [k, ...k.all]); }
  fits(q) {
    if (q[0] === '#') return this.id === q.slice(1);
    return q[0] === '.' ? this.classList.contains(q.slice(1)) : this.tag === q;
  }
  querySelectorAll(q) {
    return q.split(' ').reduce((from, part) => from.flatMap((n) => n.all.filter((k) => k.fits(part))), [this]);
  }
  querySelector(q) { return this.querySelectorAll(q)[0] ?? null; }
  closest() { return null; }
  focus() { document.activeElement = this; }
  click() { if (!this.disabled && this.onclick) this.onclick(); }
}
const page = new Node('body');
document.createElement = (tag) => {
  const n = new Node(tag); if (tag !== 'canvas') return n;
  const x = new Ctx(n); n.width = n.height = 0; n.getContext = () => x; return n;
};
document.querySelector = (q) => page.querySelector(q);
document.body = page;
const put = (id, host = page) => {
  const n = new Node('div'); n.id = id; host.append(n); return n;
};
for (const id of ['modal', 'toasts', 'hotbar', 'hClock', 'hDay', 'hCoin', 'sayLive']) put(id);
const win = put('card', document.querySelector('#modal')), face = put('cv'); face.focus();
globalThis.matchMedia = () => ({ matches: false });
globalThis.addEventListener = () => {};
const shelf = new Map();
Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: {
  getItem: (k) => shelf.get(k) ?? null, setItem: (k, v) => shelf.set(k, v),
} });
// 타이머 — beats 는 되풀이, waits 는 한 번. 시각은 skip 만큼 민다
const beats = new Map(), waits = []; let made = 0, skip = 0;
globalThis.setInterval = (f) => { beats.set(++made, f); return made; };
globalThis.clearInterval = (k) => { beats.delete(k); };
globalThis.setTimeout = (f, ms) => { waits.push([performance.now() + ms, f]); return 0; };
{ const now = performance.now.bind(performance); performance.now = () => now() + skip; }
const beat = () => { for (const f of [...beats.values()]) f(); };
const pass = (ms) => {
  skip += ms; const now = performance.now();
  for (const w of waits.splice(0)) if (w[0] <= now) w[1](); else waits.push(w);
};
const button = (text, n = 0) => win.querySelectorAll('button').filter((b) => b.textContent === text)[n];
const texts = (q) => win.querySelectorAll(q).map((n) => n.textContent);
const toasts = () => document.querySelector('#toasts').childNodes.map((t) => t.textContent);
const KEY = 'person_0001';
const SAVED = { v: 2, look: '01234', coins: 900, seeds: [5, 3, 2], crops: [4, 0, 2],
  inv: { chair: 1 }, house: { w: 0, f: 0, items: [{ t: 'bed', x: 2, y: 4, r: 0 }] } };
async function game(root, saved = SAVED) {
  const [St, Draw, Ui, Shop, Ward, Open, Save, Art] = await Promise.all(['state.js', 'draw.js', 'ui.js',
    'feats/shop.js', 'feats/wardrobe.js', 'rules/open.js', 'rules/save.js', 'art/objects.js',
  ].map((p) => import(root + p).catch((e) => { if (e.code === 'ERR_MODULE_NOT_FOUND') return {}; throw e; })));
  const { S, SC, UI, holdStage } = St, g = { S, UI, Draw, Ui, Shop, Ward, Open, Save, status: 'live' };
  holdStage(face, null, null, null, { status: () => g.status, me: () => ({}), room: {} });
  UI.sys = UI.deco = () => {}; SC.v = { key: 'v' }; S.scene = SC.v; S.name = '보라'; S.saveKey = KEY;
  S.me = { ...S.me, x: 100, y: 100 }; Art.buildArt();
  g.at = Save.SAVE_PREFIX + KEY; g.disk = () => Save.parseSave(shelf.get(g.at) ?? null, 2);
  g.fresh = (more = {}) => {
    S.save = Save.fixSave({ ...saved, ...more }); S.saveGen = 0; S.floats = []; shelf.clear();
    Draw.markDirty(); Draw.writeSave(); document.querySelector('#toasts').textContent = '';
  };
  g.fresh(); return g;
}
const run = (main) => main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""
)

_SEATS = (
    DOM_JS
    + r"""
run(async () => {
  const g = await game(input.root), { S, UI, Shop, Ward, Ui } = g, out = {};
  Shop.shopInit(); Ward.wardrobeInit();
  const rows = () => [texts('.tabs button'), win.querySelectorAll('.tabs button').map((b) => b.attrs['aria-pressed'])];
  const el = Ui.el, spr = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };

  // 가게는 제 갈래 다섯이 줄로 서고 첫 갈래 「씨앗」 에는 묶음 머리가 없다. 옷장은 제 갈래 여섯
  UI.shop(); out.alone = [rows()[0], texts('h3')]; UI.avatar(); out.alone.push(rows()[0]);

  // 가게 — 가짜 갈래 하나와 닫힌 갈래 하나
  const seen = []; let n = 0, shut = true;
  Shop.addShelf({ id: 'fake', n: '가짜', open: () => true, fill(box, ctx) {
    seen.push(Object.keys(ctx)); box.append(el('b', null, '채움 ' + ++n), Ui.btn('하나', '', () => {}),
      Ui.btn('둘', '', () => { S.save.coins -= 100; ctx.upd(); ctx.again(); }));
    box.childNodes[2].disabled = S.save.coins < 750; } });
  Shop.addShelf({ id: 'shut', n: '닫힌', open: () => !shut, fill: (box) => box.append(el('b', null, '닫힌 갈래')) });
  UI.shop(); const first = [rows(), texts('h3')];
  const tab = button('가짜'); tab.focus(); tab.click();
  const then = [rows(), texts('h3'), texts('b'), document.activeElement === tab];
  UI.shop('fake'); const named = [rows()[1], texts('b')];
  UI.shop('shut'); const closed = rows()[1]; shut = false; UI.shop('shut');
  out.shop = { first, then, named, closed, opened: [rows(), texts('b')], seen };
  // 다시 채워도 초점은 같은 차례의 단추로, 꺼졌으면 닫기 단추로
  UI.shop('fake'); button('둘').focus(); button('둘').click();
  const kept = [document.activeElement === button('둘'), document.activeElement.isConnected, texts('.mark')];
  button('둘').click(); out.again = { kept, off: document.activeElement === button('닫기'), b: button('둘').disabled };

  // 물건 한 칸 — 상자 크기 · 글 줄 사이 줄바꿈 · 만들어 둔 요소
  const made = el('span', null, '바뀌는 글'), box = Shop.card(spr(34, 54), 54, '이층 침대', ['520원', made], [Ui.btn('사기')]);
  out.card = [box.className, box.style.gridTemplateColumns, box.childNodes[0].style.width, box.childNodes[0].style.height,
    box.childNodes[1].childNodes.map((k) => k.tag), box.childNodes[1].childNodes[3] === made, box.childNodes.length];

  // 사기
  const did = []; const buy = (cost) => [Shop.buy(cost, () => { did.push(S.save.coins); S.save.inv.lamp = 1; }), S.save.coins, S.save.inv.lamp ?? 0, did.length];
  const look = () => [g.disk().coins, g.disk().inv.lamp ?? 0, S.dirty, document.querySelector('#hCoin').textContent, toasts()];
  g.fresh(); out.buy = { ok: [...buy(300), ...look()] };
  g.fresh(); out.buy.poor = [...buy(901), ...look()]; out.buy.nan = buy(undefined);
  g.fresh(); g.status = 'moved'; out.buy.moved = [...buy(300), ...look()]; g.status = 'live';
  g.fresh(); { const other = { ...S.save, coins: 77 }; shelf.set(g.at, g.Save.saveText(other, S.saveGen + 1)); UI.shop();
    out.buy.other = [...buy(300), S.save.coins, UI.modalOpen()]; }
  g.fresh({ coins: 1200000 }); out.buy.rich = buy(300).slice(0, 2);

  // 두 번 누르기
  { let went = 0; const b = Shop.twice(['사기', '한 번 더 누르기'], 'ghost', () => { went += 1; }), say = () => [b.textContent, b.className, went];
    const steps = [say()]; b.click(); steps.push(say()); pass(2900); b.click(); steps.push(say());
    b.click(); pass(3100); steps.push(say()); b.click(); steps.push(say());
    // 앞 누름의 되돌리기가 새 누름을 지우지 않는다
    pass(1000); b.click(); steps.push(say()); b.click(); pass(2500); steps.push(say()); pass(600); steps.push(say());
    // 되돌리기가 늦게 와도(쉬는 탭) 3초가 지난 누름은 처음 누름이다
    b.click(); skip += 3100; b.click(); steps.push(say()); pass(3100); steps.push(say());
    const one = Shop.twice('하나', '', () => {}); one.click(); out.twice = { steps, one: [one.textContent, one.className] }; }

  // 옷장 — 가짜 갈래. ctx 는 미리보기 물건 그것이라 값을 고치고 paint() 하면 그림이 바뀐다
  g.fresh(); const draws = []; let ctx = null;
  Ward.addPreview((px, view, k) => draws.push([typeof px.drawImage, view.dir, k]));
  UI.avatar(); out.bare = [win.querySelectorAll('.av').length, texts('.tabs button')];
  Ward.addTab({ id: 'fake', n: '가짜', open: () => true, fill(b, c) { ctx = c; b.append(el('b', null, '옷 갈래')); } });
  UI.avatar('fake'); const pv = win.querySelector('.wd-view'), dots = () => pv.getContext('2d').d.reduce((h, v) => (h * 31 + v) >>> 0, 7);
  const shots = [dots()]; ctx.dir = 1; ctx.paint(); shots.push(dots()); ctx.wear = 'AAAAAAFAAA'; ctx.dir = 0; ctx.paint(); shots.push(dots());
  beat(); out.ward = { rows: rows(), keys: Object.keys(ctx).sort(), shots: new Set(shots).size, draws: draws.slice(-2), b: texts('b') };
  // 안 산 모자를 입어 보는 중이면 저장하지 않고 창이 남는다. 벗고 나면 저장한다
  ctx.look[1] = 3; ctx.done(); out.ward.done = [S.save.look, UI.modalOpen(), toasts(), S.save.wear];
  ctx.wear = ''; ctx.done(); out.ward.done.push(S.save.look, UI.modalOpen(), toasts().slice(-1), S.save.wear);

  // 타이머 — 두 창(가게는 제 「꾸밈」 갈래)을 어떻게 오가도 하나, 닫으면 다음 박자에 멎는다
  const live = []; for (let i = 0; i < 3; i++) { UI.avatar(); live.push(beats.size); UI.shop('wear'); live.push(beats.size); UI.close(); UI.shop('wear'); live.push(beats.size); }
  UI.close(); beat(); live.push(beats.size); UI.shop('wear'); button('가짜').click(); beat(); live.push(beats.size); out.live = live;

  // 사서 입는 것의 목록 — 입어 보기 · 사기 · 가진 것
  g.fresh({ coins: 1000, own: ['item_scarf'] }); UI.close();
  { const b = el('div'), view = { wear: '', paint() { view.painted = (view.painted || 0) + 1; } }; let upd = 0, again = 0;
    win.append(b); Ward.fillWear(b, Object.assign(view, { buy: true, upd: () => { upd += 1; }, again: () => { again += 1; } }));
    const cell = (name) => b.querySelectorAll('.good').find((q) => q.childNodes[1].childNodes[0].textContent === name);
    const say = (name) => [cell(name).childNodes[1].childNodes[1].textContent, ...cell(name).childNodes.slice(2).map((q) => q.textContent + (q.disabled ? ' 꺼짐' : ''))];
    const before = [say('리본'), say('목도리'), say('작은 왕관')]; const put = cell('리본').childNodes[2]; put.click(); const worn = [view.wear, put.textContent, view.painted];
    cell('꽃핀').childNodes[2].click(); const swap = [view.wear, put.textContent]; cell('꽃핀').childNodes[2].click(); const bare = view.wear;
    const go = cell('리본').childNodes[3]; go.click(); const once = [S.save.coins, S.save.own]; go.click();
    out.wear = { heads: b.querySelectorAll('h3').map((h) => h.textContent), before, worn, swap, bare, once, twice: [S.save.coins, S.save.own, upd, again, toasts()] };
    // 산 뒤 알림은 입는 자리(「내 모습」 의 갈래)까지 — 머리탈 · 전신탈은 「탈」
    S.save.coins = 20000; for (const name of ['곰', '펭귄']) { const q = cell(name).childNodes[3]; q.disabled = false; q.click(); q.click(); } out.wear.where = toasts().slice(-2);
    const plain = el('div'); Ward.fillWear(plain, { wear: '', paint() {}, buy: false, upd() {}, again() {} });
    out.wear.plain = plain.querySelectorAll('button').filter((q) => q.textContent === '사기').length; b.remove(); }

  // 출하 상자 — 더한 줄. 창을 연 사이에 는 것도 함께 팔리고, 상한에서 잘린다
  let eggs = 2; Shop.addSale(() => [{ spr: spr(18, 18), n: '달걀', count: eggs, price: 25, clear() { eggs = 0; } }]);
  const sell = () => win.querySelectorAll('button').find((b) => b.className.includes('sh-sell'));
  const bin = () => [texts('.good b'), sell().textContent, sell().disabled];
  g.fresh(); UI.bin(); const start = bin(); eggs = 3; sell().click();
  out.bin = { start, coins: S.save.coins, crops: S.save.crops, eggs, after: bin(), floats: S.floats.map((f) => f.text) };
  eggs = 4; g.fresh({ coins: 999990 }); UI.bin(); sell().click(); out.bin.cap = [S.save.coins, S.floats.map((f) => f.text), toasts()];
  eggs = 4; g.fresh({ coins: 999999 }); UI.bin(); const full = bin().slice(1); sell().click(); out.bin.full = [...full, eggs, S.save.crops];
  eggs = 0; g.fresh({ crops: [0, 0, 0] }); UI.bin(); out.bin.none = bin().slice(1);
  return out;
});
"""
)


@pytest.fixture(scope="module")
def seats() -> dict[str, Any]:
    data = json.dumps({"root": GAME_DIR.as_uri() + "/"})
    got = run_js_json(_SEATS, what="village shelves", stdin=data)
    assert isinstance(got, dict)
    return got


def test_the_shop_and_the_wardrobe_stand_their_own_tabs(seats: dict[str, Any]) -> None:
    wardrobe = ["모습", "옷", "모자", "소품", "탈", "반려"]
    assert seats["alone"] == [OWN, [], wardrobe]
    assert seats["bare"] == [0, wardrobe]


def test_a_second_shelf_raises_the_row(seats: dict[str, Any]) -> None:
    """줄은 등록한 차례로 서고, 누르면 그 갈래만 선다. 없거나 닫힌 이름으로 열면 첫 갈래다."""
    got = seats["shop"]
    off = ["false"] * len(OWN)
    assert got["first"] == [[[*OWN, "가짜"], ["true", *off]], []]
    assert got["then"] == [[[*OWN, "가짜"], [*off, "true"]], [], ["채움 1"], True]
    assert got["named"] == [[*off, "true"], ["채움 2"]]
    assert got["closed"] == ["true", *off]
    assert got["opened"] == [
        [[*OWN, "가짜", "닫힌"], [*off, "false", "true"]],
        ["닫힌 갈래"],
    ]
    assert {tuple(sorted(keys)) for keys in got["seen"]} == {("again", "upd")}


def test_filling_again_keeps_the_focus(seats: dict[str, Any]) -> None:
    assert seats["again"]["kept"] == [True, True, ["가진 돈 800원"]]
    assert (seats["again"]["off"], seats["again"]["b"]) == (True, True)


def test_a_card_takes_the_picture_size(seats: dict[str, Any]) -> None:
    """54 상자에서는 이층 침대(34×54)가 뭉개지지 않고 제 크기로 선다."""
    cls, columns, width, height, tags, same, count = seats["card"]
    assert (cls, columns) == ("good", "54px minmax(0,1fr)")
    assert (width, height) == ("34px", "54px")
    assert (tags, same, count) == (["b", "span", "br", "span"], True, 3)


def test_buying_is_written_at_once(seats: dict[str, Any]) -> None:
    got = seats["buy"]
    assert got["ok"] == [True, 600, 1, 1, 600, 1, False, "600원", []]
    assert got["rich"] == [True, 1199700]


def test_buying_refuses_before_it_takes(seats: dict[str, Any]) -> None:
    """모자란 돈 · 값 없는 물건 · 밀린 창에서는 물건도 주지 않고 저장도 그대로다."""
    got = seats["buy"]
    assert got["poor"][:7] == [False, 900, 0, 1, 900, 0, False]
    assert got["poor"][8] == ["돈이 모자라요"]
    assert got["nan"] == [False, 900, 0, 1]
    assert got["moved"][:7] == [False, 900, 0, 1, 900, 0, False]


def test_a_newer_save_undoes_the_buying(seats: dict[str, Any]) -> None:
    """적는 때 다른 창의 더 새 판이 들어왔으면 그 판이 이기고, 산 것은 없던 일이다."""
    assert seats["buy"]["other"] == [False, 77, 0, 2, 77, False]


def test_twice_needs_the_second_press_in_time(seats: dict[str, Any]) -> None:
    first, armed = ["사기", "btn ghost"], ["한 번 더 누르기", "btn ghost on"]
    assert seats["twice"]["steps"] == [
        [*first, 0],
        [*armed, 0],
        [*first, 1],
        [*first, 1],
        [*armed, 1],
        [*first, 2],
        [*armed, 2],
        [*first, 2],
        [*armed, 2],
        [*first, 2],
    ]
    assert seats["twice"]["one"] == ["하나", "btn on"]


def test_the_wardrobe_hands_over_its_preview(seats: dict[str, Any]) -> None:
    got = seats["ward"]
    assert got["rows"] == [
        ["모습", "옷", "모자", "소품", "탈", "반려", "가짜"],
        [*["false"] * 6, "true"],
    ]
    assert got["keys"] == ["again", "dir", "done", "look", "paint", "pet", "wear"]
    assert got["shots"] == 3
    # 함께 그릴 것은 다시 그릴 때마다 불리고, 셋째 값은 미리보기가 움직인 횟수다
    assert got["draws"] == [["function", 0, 0], ["function", 0, 1]]
    refused = "안 산 것은 입어 보기만 돼요 — 가게에서 살 수 있어요"
    assert got["done"] == ["01234", True, [refused], "", "03234", False, ["모습을 바꿨어요"], ""]


def test_one_preview_timer_for_both_windows(seats: dict[str, Any]) -> None:
    assert seats["live"] == [*[1] * 9, 0, 0]


def test_the_wear_list_tries_and_buys(seats: dict[str, Any]) -> None:
    got = seats["wear"]
    assert got["heads"] == ["모자", "소품", "머리탈", "전신탈"]
    assert got["before"] == [
        ["300원", "입어 보기", "사기"],
        ["가진 것", "입어 보기"],
        ["1,500원", "입어 보기", "사기 꺼짐"],
    ]
    assert got["worn"] == ["AAAAAABAAA", "벗기", 1]
    assert (got["swap"], got["bare"]) == (["AAAAAACAAA", "입어 보기"], "")
    assert got["once"] == [1000, ["item_scarf"]]
    assert got["twice"] == [
        700,
        ["item_scarf", "hat_ribbon"],
        1,
        1,
        ["리본 샀어요 — 「내 모습」 의 「모자」 에서 입어요"],
    ]
    assert got["where"] == [
        "곰 샀어요 — 「내 모습」 의 「탈」 에서 입어요",
        "펭귄 샀어요 — 「내 모습」 의 「탈」 에서 입어요",
    ]
    assert got["plain"] == 0


def test_the_bin_sells_the_added_rows_too(seats: dict[str, Any]) -> None:
    got = seats["bin"]
    assert got["start"] == [
        ["무 4개", "딸기 0개", "해바라기 2개", "달걀 2개"],
        "모두 팔기 · 410원",
        False,
    ]
    # 연 사이에 하나 는 달걀까지 — 비운 만큼 받는다
    assert (got["coins"], got["crops"], got["eggs"]) == (1335, [0, 0, 0], 0)
    assert got["floats"] == ["+435원"]
    assert got["after"][1:] == ["팔 것이 없어요", True]
    assert got["none"] == ["팔 것이 없어요", True]


def test_the_bin_stops_at_the_coin_limit(seats: dict[str, Any]) -> None:
    """상한에 걸리면 받은 만큼만 적고, 이미 상한이면 물건만 사라지지 않게 팔지 않는다."""
    assert seats["bin"]["cap"] == [999999, ["+9원"], ["9원 벌었어요"]]
    assert seats["bin"]["full"] == ["돈이 가득 찼어요", True, 4, [4, 0, 2]]


_GATES = (
    DOM_JS
    + r"""
// 하나씩 닫은 사본마다 — 그 문을 보는 갈래, 사서 입는 것의 자리, 모두 가진 사람의 저장을 읽은 결과
const HELD = { ...SAVED, own: ['suit_bear', 'head_cat', 'pet_h_ribbon'], wear: 'AAAAAAAAAB', att: { n: 1, d: 1, s: 1 },
  herd: { day: 10, feed: 12, list: [[0, 12, 0, 1]], goods: [3, 0, 0] },
  pet: { k: 0, out: 1, hi: 1, a: [{ n: '콩', l: [0, 0, 0, 0, 0, 0, 0], w: [1, 0, 0], b: 5, g: 0, m: 0 }, null] },
  farm: { z: 1, day: 10, t: [] } };
run(async () => {
  const out = {}, random = Math.random; Math.random = () => 0.5;
  for (const [name, root] of Object.entries(input.roots)) {
    const g = await game(root, HELD), { OPEN } = g.Open, el = g.Ui.el;
    for (const k of ['always', ...Object.keys(OPEN)]) {
      g.Shop.addShelf({ id: k, n: k, open: () => k === 'always' || OPEN[k] > 0, fill() {} });
      g.Ward.addTab({ id: k, n: k, open: () => k === 'always' || OPEN[k] > 0, fill() {} });
    }
    g.UI.shop(); const shop = texts('.tabs button'); g.UI.avatar(); const ward = texts('.tabs button'); g.UI.close();
    const racks = (own) => { g.S.save.own = own; const b = el('div');
      g.Ward.fillWear(b, { wear: '', paint() {}, buy: true, upd() {}, again() {} });
      const at = b.childNodes.findIndex((n) => n.textContent === '전신탈');
      return [b.querySelectorAll('h3').map((h) => h.textContent), at < 0 ? 0 : b.childNodes[at + 1].childNodes.length]; };
    out[name] = { open: OPEN, frozen: Object.isFrozen(OPEN), shop, ward, none: racks([]), bear: racks(['suit_bear']),
      save: g.Save.fixSave(HELD) };
  }
  Math.random = random; return out;
});
"""
)


@pytest.fixture(scope="module")
def gates(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """문을 하나씩 닫은 사본 일곱과 다 연 지금 판을 한 번에 돌린다."""
    roots = {"": GAME_DIR}
    source = (GAME_DIR / "rules" / "open.js").read_text(encoding="utf-8")
    for gate in GATES:
        shut, count = re.subn(rf"(\b{gate}): [1-9]", r"\1: 0", source)
        assert count == 1, gate
        roots[gate] = tmp_path_factory.mktemp("gate") / gate
        shutil.copytree(GAME_DIR, roots[gate])
        (roots[gate] / "rules" / "open.js").write_text(shut, encoding="utf-8")
    data = {"roots": {name: path.as_uri() + "/" for name, path in roots.items()}}
    got = run_js_json(_GATES, what="village gates", stdin=json.dumps(data), timeout=120)
    assert isinstance(got, dict)
    return got


def test_the_gates_are_all_open(gates: dict[str, Any]) -> None:
    assert gates[""]["open"] == {gate: 2 if gate == "stage" else 1 for gate in GATES}
    assert gates[""]["frozen"] is True
    assert gates[""]["shop"] == gates[""]["ward"] == ["always", *GATES]


@pytest.mark.parametrize("gate", GATES)
def test_a_shut_gate_only_drops_its_row(gates: dict[str, Any], gate: str) -> None:
    """닫은 문의 줄만 빠진다. 저장을 읽는 길은 문을 보지 않아 이미 가진 것이 그대로 남는다."""
    got, every = gates[gate], gates[""]
    assert got["shop"] == got["ward"] == ["always", *(g for g in GATES if g != gate)]
    assert got["save"] == every["save"]
    held = got["save"]
    assert held["own"] == ["suit_bear", "head_cat", "pet_h_ribbon"]
    assert held["wear"] == "AAAAAAAAAB"
    assert held["herd"]["list"] and held["pet"]["a"][0]


def test_an_owned_suit_stays_when_the_suits_shut(gates: dict[str, Any]) -> None:
    # 저장에 새끼 강아지가 있어 사람 줄 뒤에 반려 옷 묶음 셋이 선다(속은 test_village_pet_wear.py)
    every = [
        "모자",
        "소품",
        "머리탈",
        "전신탈",
        "반려 · 모자",
        "반려 · 목",
        "반려 · 옷 · 다 자라면 입어요",
    ]
    assert (gates[""]["none"], gates[""]["bear"]) == ([every, 6], [every, 6])
    assert (gates["suit"]["none"], gates["suit"]["bear"]) == (
        [[*every[:3], *every[4:]], 0],
        [every, 1],
    )
    # 반려 옷 문이 닫히면 가진 것이 없는 사람에게 반려 묶음이 없다
    assert (gates["pwear"]["none"], gates["pwear"]["bear"]) == ([every[:4], 6], [every[:4], 6])
