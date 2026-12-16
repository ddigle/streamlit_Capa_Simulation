# Purpose: 텃밭마을에서 공개 말과 둘만의 말(1:1)이 글쇠 · 누르기 때문에 서로에게 새지 않는지 본다.

"""게임 문서(`frontend/village.html`)의 조각으로 세운 흉내 DOM 에 공개 말 칸 · 창 전체의 글쇠 처리기
(`ui.js` · `input.js`) · 1:1 이음(`feats/dm.js`) · 놀이 판(`feats/play.js`)을 node 에서 함께 걸고,
글쇠가 칸에서 창으로 오르는 것까지 흉내 내 친다. 감춘 칸은 초점을 받지 못한다.

- **공개 말 칸**: 1:1 쪽을 펼쳐 둔 채 잇달아 친 두 줄이 모두 공개 말이고 초점이 그 칸에 남는다. 한글
  조합을 끝내는 Enter 는 보내지도, 창으로 오르지도 않는다. Esc 는 칸에서 빠지기만 한다.
- **온 1:1 에 답하기**: 안 읽은 1:1 이 있으면 게임 화면의 Enter 도, 빈 공개 말 칸의 Enter 도 그
  대화를 연다 — 이어 친 답은 그 사람에게 한 번 가고 공개 말로는 0번이다. 대화창의 「1:1」 줄을
  눌러도 같다. 1:1 쪽이나 놀이 판을 펴 둬 온 말이 이미 읽은 것이면 그 칸으로 간다.
- **글을 쓰기 앞에 온 1:1**: 답하지 않은 채 공개 말 칸에서 보내면 누구에게 말할지 한 번 묻는다
  (펴 둔 대화 · 놀이 판 상대의 말도). 그 사람에게만 하면 글이 그 대화 칸으로 옮겨 가고(보내지는
  않음), 모두에게 하면 그대로 나가며 그때까지 온 말로는 다시 묻지 않는다(새로 오면 다시). 글을 쓰는
  중에 온 것 · 조합을 끝내는 Enter 에서는 묻지 않고, 묻는 동안 친 글은 한 글자도 지워지지 않는다.
  첫 초점은 창의 닫기 단추라 이어 친 Enter 는 창만 닫는다.
- **쓰다 만 1:1 글**: 칸을 연 Enter 를 누른 채 두어도 저절로 나가지 않는다.
- **받기를 꺼 둔 채 말 걸기 · 보내기**: 먼저 묻는다. 켜면 이어지고(허브에 켠 것이 글보다 먼저 닿음),
  그대로 두면 아무것도 나가지 않고 글은 칸에 남는다. 묻는 사이 상대가 떠났으면 알린다.
- **1:1 을 모르는 허브 · 옛 바깥 틀**: 글쇠도 칸의 안내 글도 첫째 판 그대로다.

실제 브라우저에서 보는 것(세 사람 · 손가락 · 낮은 창)은 저장소 밖 하네스(`fix_last.py`)가 한다.
"""

from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
GAME_DIR = FRONTEND / "village"
VOID_TAGS = {"input", "meta", "link", "br", "img"}

_DOM = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
// 흉내 DOM — 나무 · 초점 · 듣기 · 감춤 · 고르기(이름표 · #id · .꼴 · [칸="값"] · 빈칸으로 안쪽)만
const camel = (k) => k.slice(5).replace(/-(.)/g, (_, c) => c.toUpperCase());
class El {
  constructor(tag, attrs = {}) {
    Object.assign(this, { tagName: tag.toUpperCase(), parent: null, kids: [], on: {}, attrs: {} });
    Object.assign(this, { id: '', value: '', dataset: {}, hidden: 'hidden' in attrs });
    const set = this.cls = new Set((attrs.class || '').split(' ').filter(Boolean));
    this.classList = {
      add: (c) => set.add(c), remove: (c) => set.delete(c), contains: (c) => set.has(c),
      toggle: (c, want = !set.has(c)) => { if (want) set.add(c); else set.delete(c); },
    };
    const style = {}; this.style = {
      setProperty: (k, v) => { style[k] = v; }, getPropertyValue: (k) => style[k] || '',
    };
    for (const [k, v] of Object.entries(attrs)) this.setAttribute(k, v);
  }
  set className(v) { this.cls.clear(); for (const c of v.split(' ')) if (c) this.cls.add(c); }
  setAttribute(k, v) {
    this.attrs[k] = String(v); if (k === 'id' || k === 'placeholder') this[k] = v;
    if (k.startsWith('data-')) this.dataset[camel(k)] = v;
  }
  getAttribute(k) { return this.attrs[k] ?? null; }
  put(list, at) {
    for (const x of list.flat()) {
      const n = x instanceof El ? x : { text: x.text ?? String(x), remove() {} };
      if (n instanceof El) { n.remove(); n.parent = this; } this.kids.splice(at++, 0, n);
    }
  }
  append(...list) { this.put(list, this.kids.length); }
  prepend(...list) { this.put(list, 0); }
  after(...list) { this.parent.put(list, this.parent.kids.indexOf(this) + 1); }
  remove() {
    if (this.parent) this.parent.kids.splice(this.parent.kids.indexOf(this), 1);
    this.parent = null;
  }
  get children() { return this.kids.filter((n) => n instanceof El); }
  get firstChild() { return this.kids[0] || null; }
  get lastChild() { return this.kids[this.kids.length - 1] || null; }
  get textContent() { return this.kids.map((n) => n.text ?? n.textContent).join(''); }
  set textContent(v) {
    for (const n of this.children) n.parent = null;
    this.kids = v === '' ? [] : [{ text: String(v) }];
  }
  get isConnected() { return this === body || (!!this.parent && this.parent.isConnected); }
  get shown() { return !this.hidden && (this === body || (!!this.parent && this.parent.shown)); }
  get offsetParent() { return this.shown ? body : null; }
  contains(x) { for (let n = x; n; n = n.parent) if (n === this) return true; return false; }
  hit(q) {
    return q.match(/\[[^\]]+\]|[#.]?[\w-]+/g).every((c) => {
      if (c[0] === '#') return this.id === c.slice(1);
      if (c[0] === '.') return this.cls.has(c.slice(1));
      if (c[0] !== '[') return this.tagName === c.toUpperCase();
      const [k, v] = c.slice(1, -1).split('='), got = this.dataset[camel(k)];
      return got !== undefined && (v === undefined || got === v.slice(1, -1));
    });
  }
  closest(q) { for (let n = this; n; n = n.parent) if (n.hit(q)) return n; return null; }
  querySelectorAll(sel) {
    const parts = sel.trim().split(/\s+/), last = parts.pop(), out = [];
    const walk = (n) => { for (const c of n.children) { if (c.hit(last)) out.push(c); walk(c); } };
    walk(this);
    return out.filter((n) => {
      let up = n.parent;
      for (const q of [...parts].reverse()) {
        up = up && up.closest(q); if (!up) return false; up = up.parent;
      }
      return true;
    });
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
  addEventListener(type, f) { (this.on[type] = this.on[type] || []).push(f); }
  focus() {
    if (!this.shown || document.activeElement === this) return; document.activeElement = this;
    for (const f of this.on.focus || []) f({ type: 'focus', target: this });
  }
  blur() { if (document.activeElement === this) document.activeElement = body; }
  getContext() { return {}; }
  getBoundingClientRect() { return { left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0 }; }
}
const body = new El('body'), heard = {};
const grow = (into, [tag, attrs, kids]) => {
  const n = new El(tag, attrs); into.append(n);
  for (const k of kids) if (typeof k === 'string') n.append(k); else grow(n, k);
};
for (const k of input.page) grow(body, k);
globalThis.window = globalThis; globalThis.Element = El;
globalThis.document = {
  activeElement: body, body, addEventListener() {}, createTextNode: (t) => ({ text: t }),
  createElement: (tag) => new El(tag), querySelector: (q) => body.querySelector(q),
  querySelectorAll: (q) => body.querySelectorAll(q),
};
globalThis.addEventListener = (type, f) => { (heard[type] = heard[type] || []).push(f); };
globalThis.ResizeObserver = class { observe() {} };
globalThis.matchMedia = () => ({ matches: false });
const $ = (q) => body.querySelector(q);
// 사건 하나 — 그 자리에서 위로 오르고, 막지 않았으면 창까지
const fire = (at, type, more = {}) => {
  let up = true, stopped = false;
  const ev = { type, target: at, preventDefault: () => { stopped = true; }, ...more };
  ev.stopPropagation = () => { up = false; };
  for (let n = at; n && up; n = n.parent) {
    for (const f of n.on[type] || []) f(ev);
    if (type === 'click' && n.onclick) n.onclick(ev);
  }
  if (up) for (const f of heard[type] || []) f(ev);
  return stopped;
};
const focused = () => document.activeElement.id || document.activeElement.tagName;
// 막지 않은 Enter 는 초점이 있는 단추를 누른다 — 누르고 있어 되풀이되는 것도
const key = (code, more) => {
  const at = document.activeElement, stopped = fire(at, 'keydown', { key: code, code, ...more });
  if (!stopped && code === 'Enter' && at.tagName === 'BUTTON') fire(at, 'click');
  return focused();
};
"""

_STAGE = r"""
async function open({ features = { dm: true, play: true }, old = false, save = {} } = {}) {
  const at = (name) => import(input.game + name);
  const { ART, NET, S, SC, UI, holdStage } = await at('state.js');
  await at('ui.js');
  const Scenes = await at('scenes.js'), Input = await at('input.js'), Net = await at('net.js');
  const Dm = await at('feats/dm.js');
  const B = { NET, S, UI, Dm, sent: [], said: [], toasts: [], i: 0 };
  // 그림이 드는 것은 비운다
  for (const k of ['hotbar', 'emotes', 'net', 'hud', 'deco', 'where']) UI[k] = () => {};
  ART.tree = [null, null, null]; SC.v = Scenes.buildVillage(); S.scene = SC.v; S.sceneKey = 'v';
  S.save = { look: '00000', inv: {}, coins: 0, blk: [], off: {}, ...save };
  const room = {
    presence() {}, onPeers: (f) => { B.peers = f; }, onConnection: (f) => { B.conn = f; },
  };
  if (!old) Object.assign(room, {
    send: (k, to, b) => { B.sent.push([k, to, b]); B.i += 1; return B.i; },
    onMessage: (f) => { B.mail = f; }, prefs() {},
  });
  const bridge = {
    me: () => ({ peer: 'p-me', by: 'by-me', name: '나', sid: 1 }), room, activity() {},
    onHidden() {},
  };
  if (!old) bridge.features = () => ({ delta: true, build: null, ...features });
  const cv = $('#cv'); holdStage(cv, null, null, null, bridge);
  const log = UI.log, toast = UI.toast;
  UI.log = (who, m, ...more) => { if (who === '나') B.said.push(m); log(who, m, ...more); };
  UI.toast = (m) => { B.toasts.push(m); };
  UI.init(); Input.bindInput(); Net.netInit(); B.conn(true); B.sent.length = 0;
  B.person = (n, name) => ({
    peer: 'p-' + n, by: 'by-' + n, name, sid: n, cp: ['delta', 'dm', 'play'],
    presence: { v: 1, lk: '00000', sc: 'v', x: 1, y: 1, d: 0, m: 0, fa: '', ho: '' },
  });
  B.come = (...list) => B.peers({ joined: list, updated: [], left: [] });
  B.leave = (...list) => B.peers({ joined: [], updated: [], left: list });
  // 그 사람의 1:1 한 줄이 왔다
  B.hear = (n, name, m) => B.mail([{ k: 'dm', from: { by: 'by-' + n, name }, i: ++B.i, m }]);
  // 초점이 있는 칸에 이어서 친다 — 샌 초점이면 글도 그 칸으로 간다
  B.type = (m) => {
    const n = document.activeElement; if (n.tagName === 'INPUT') { n.value = m; fire(n, 'input'); }
  };
  B.line = (m, more) => { B.type(m); S.sayTok = 3; return key('Enter', more); };
  // 지금까지 모두에게 나간 말 · 한 사람에게 나간 말 — 읽고 비운다
  B.out = () => {
    const dm = B.sent.splice(0).filter(([k]) => k === 'dm').map(([, to, b]) => [to, b.m]);
    return { all: B.said.splice(0), one: dm };
  };
  B.stage = () => cv.focus();
  B.close = () => { fire($('#bTalkEnd'), 'click'); return $('#side').hidden; };
  B.unread = () => ($('#nDm').hidden ? 0 : Number($('#nDmNum').textContent));
  B.lines = () => $('#log').querySelectorAll('.dm');
  B.asked = () => ($('#modal').cls.has('on') ? $('#card h2').textContent : null);
  B.answer = (label) => {
    fire($('#card').querySelectorAll('button').find((b) => b.textContent === label), 'click');
    return focused();
  };
  return B;
}
"""

# 감자와 마주 앉은 놀이 판 한 장
_SHEET = r"""
  const sheet = (more) => ({
    k: 'room', tb: 't-1', g: 'rp', n: 1, me: 0, turn: true, ms: 10000, done: null, away: null,
    seats: [{ by: 'by-me', name: '나' }, { by: 'by-1', name: '감자' }], again: null,
    st: { past: 0, wins: [0, 0], did: [false, false], shown: null }, ...more,
  });
"""

_SCENES: dict[str, str] = {}

# 1:1 쪽을 펼쳐 둔 채 공개 말 칸에 잇달아 침 · 조합 · Esc
_SCENES["open"] = r"""
  const B = await open(), out = {};
  B.come(B.person(1, '감자')); B.Dm.talkTo(B.NET.peers.get('p-1'));
  const say = $('#sayIn'); say.focus();
  out.lines = { at: [B.line('하나'), B.line('두울')], ...B.out() };
  out.composing = { at: B.line('세엣', { isComposing: true }), left: say.value, ...B.out() };
  // 초점이 게임 화면이면 Enter 는 1:1 칸으로 — 위가 이 길에 닿지 않은 것임을 보인다
  B.stage(); out.stage = key('Enter');
  B.S.deco.on = true; B.S.deco.hold = { t: 'teddy', r: 0, from: 'inv' }; say.focus();
  out.esc = { at: key('Escape'), hold: !!B.S.deco.hold, deco: B.S.deco.on };
  out.toasts = B.toasts;
  return out;
"""

# 판을 닫은 채 1:1 을 받고 게임 화면에서 Enter
_SCENES["reply"] = r"""
  const B = await open(), out = { hint: $('#sayIn').placeholder };
  const [a, b] = [B.person(1, '감자'), B.person(2, '고구마')];
  B.come(a, b); B.stage();
  B.hear(1, '감자', '저녁 7시에 볼까요'); out.waits = B.unread();
  out.reply = { at: key('Enter'), who: $('#talkTo').textContent, left: B.unread() };
  B.line('좋아요'); out.reply.out = B.out();
  // 다 읽은 뒤의 Enter 는 공개 말 칸
  B.close(); out.read = { at: key('Enter') }; B.line('모두 안녕'); out.read.out = B.out();
  // 둘이 기다리면 가장 최근에 온 것부터 — 먼저 생긴 대화라도, 앞서 온 것이 더 많아도
  const turn = () => { B.stage(); return [key('Enter'), $('#talkName').textContent, B.close()]; };
  B.hear(2, '고구마', '하나'); B.hear(2, '고구마', '두울'); B.hear(1, '감자', '세엣');
  out.turns = [turn(), turn()]; B.stage(); out.turns.push(key('Enter'));
  // 떠난 사람의 안 읽은 말 — 그 대화가 읽기만으로 열리고, 친 것은 아무에게도 가지 않는다
  B.hear(1, '감자', '먼저 가요'); B.leave(a); B.stage();
  out.gone = { at: key('Enter'), who: $('#talkTo').textContent };
  B.line('잘 가요'); out.gone.out = B.out(); B.close();
  // 다른 창에서 막은 사람의 안 읽은 말은 치지 않는다(떠난 사람이라 수에는 남아 있다)
  B.hear(2, '고구마', '저기요'); B.leave(b);
  Object.assign(B.S.save, { blk: ['고구마'], blkBy: { me: 'by-me', of: [['by-2', '고구마']] } });
  B.Dm.dmSaved(); B.stage(); out.shut = [B.unread(), key('Enter')];
  return out;
"""

# 공개 말 칸에 초점이 있는 채 1:1 을 받음
_SCENES["empty"] = r"""
  const B = await open(), out = {}, say = $('#sayIn'); B.come(B.person(1, '감자'));
  const again = (how) => {
    B.close(); say.focus(); B.hear(1, '감자', '몇 시예요'); const at = how();
    B.line('세 시요'); return [at, B.out()];
  };
  say.focus(); B.line('안녕하세요'); B.out();
  out.empty = again(() => key('Enter'));
  out.blank = again(() => B.line('  '));
  out.form = again(() => { fire($('#sayForm'), 'submit'); return focused(); });
  // 쓰는 중에 온 1:1 이면 그 글의 Enter 는 모두에게 — 보낸 뒤 빈 칸에서 다시 누르면 그 대화
  B.close(); say.focus(); B.type('모두'); B.hear(1, '감자', '네');
  out.typed = [B.line('모두 안녕'), B.out(), key('Enter', { repeat: true }), key('Enter')];
  B.close(); say.focus(); out.read = [key('Enter'), B.out()];
  return out;
"""

# 공개로 한마디 한 뒤 초점이 남은 칸에서 1:1 을 받고 곧바로 답을 침
_WHOM = r"""
  const B = await open(), out = {}, say = $('#sayIn');
  const [a, b] = [B.person(1, '감자'), B.person(2, '고구마')];
  B.come(a, b); const asks = [], openUI = B.UI.open;
  B.UI.open = (title, build) => { asks.push(title); openUI(title, build); };
  const ME = '감자에게만', ALL = '모두에게';
  // 공개로 한마디 한 뒤 — 대화 쪽은 닫혀 있고 초점은 빈 공개 말 칸
  const choose = (label) => {
    const n = $('#card').querySelectorAll('button').find((k) => k.textContent === label);
    if (n) fire(n, 'click'); return focused();
  };
  // 앞 차례에 남은 물음은 모두에게로 걷는다
  const start = () => {
    B.close(); say.focus(); B.line('다들 안녕하세요'); if (B.asked()) choose(ALL);
    B.out(); asks.length = 0;
  };
  const read = () => { B.stage(); key('Enter'); B.close(); };
  const labels = () => (B.asked() ? $('#card .row').children.map((n) => n.textContent) : []);
  const at = () => [B.asked(), say.value, focused(), B.out()];
"""
_SCENES["whom"] = (
    _WHOM
    + r"""
  start(); B.hear(1, '감자', '저녁 7시에 볼까요'); B.line('좋아요 7시에 봬요');
  out.ask = [B.asked(), labels(), document.activeElement.textContent, say.value, B.out()];
  // 이어 누른 Enter 는 창만 닫는다(첫 초점이 닫기) — 글은 칸에 남는다
  out.habit = [key('Enter'), B.asked(), say.value, B.out()]; key('Enter');
  // 그 사람에게만 — 글이 그 대화 칸으로 옮겨 가고, Enter 를 한 번 더 눌러야 나간다
  out.one = { at: choose(ME), who: $('#talkTo').textContent, box: $('#talkIn').value };
  Object.assign(out.one, { say: say.value, out: B.out(), held: key('Enter', { repeat: true }) });
  out.one.still = B.out(); key('Enter'); out.one.sent = B.out();
  // 모두에게 — 그때까지 온 말로는 다시 묻지 않고, 새로 오면 다시 묻는다
  start(); B.hear(1, '감자', '네'); B.line('하나');
  out.all = [choose(ALL), say.value, B.out()]; B.line('두울'); out.quiet = at();
  B.hear(1, '감자', '또 네'); B.line('세엣'); out.more = [...at(), choose(ALL), B.out()];
  B.hear(2, '고구마', '저기요'); B.line('네엣');
  out.other = [B.asked(), labels()[0], choose(ALL), B.out()];
  B.hear(1, '감자', '저요'); B.hear(2, '고구마', '저도요'); B.line('다섯');
  out.both = [B.asked(), labels()[0], choose(ALL), B.out()]; B.line('여섯'); out.after = at();
  // 1:1 로 답하면 걷힌다
  B.hear(1, '감자', '다시'); read(); B.Dm.talkTo(B.NET.peers.get('p-1')); B.line('응');
  B.close(); say.focus(); B.out(); B.line('일곱'); out.again = at();
  return out;
"""
)
# Esc · 닫기 — 글은 칸에 남고 다음 Enter 에 다시 묻는다
_SCENES["whom_stay"] = (
    _WHOM
    + r"""
  start(); B.hear(1, '감자', '볼까요'); B.line('좋아요');
  key('Escape'); out.esc = at(); key('Enter'); choose('닫기'); out.close = at();
  // 묻는 동안 칸의 글이 늘었으면(조합하던 끝 글자가 늦게 듦) 그것까지 남고, 그것까지 옮긴다
  const late = (m) => { say.value = m; fire(say, 'input'); };
  key('Enter'); late('좋아요 네'); key('Escape'); out.late = at();
  key('Enter'); late('좋아요 네엡'); choose(ME);
  out.moved = [$('#talkIn').value, say.value, B.out()]; key('Enter'); B.out();
  // 쓰다 만 1:1 글이 있으면 그 뒤에 잇는다
  B.type('쓰다 만 글'); start(); B.hear(1, '감자', '바빠요?'); B.line('아니요'); choose(ME);
  out.draft = [$('#talkIn').value, B.out()]; key('Enter'); out.draft.push(B.out());
  // 이은 글이 한 번에 보낼 길이를 넘으면 나머지는 칸에 남아 다음 Enter 에 간다
  B.type('가'.repeat(60)); start(); B.hear(1, '감자', '네?'); B.line('나'.repeat(60)); choose(ME);
  key('Enter'); out.long = [$('#talkIn').value]; B.close(); B.stage();
  B.Dm.talkTo(B.NET.peers.get('p-1')); out.long.push($('#talkIn').value); key('Enter');
  out.long.push(B.out().one.map(([, m]) => m), $('#talkIn').value);
  return out;
"""
)
# 한 번만 선다 — 조합을 끝내는 Enter · 같은 Enter 의 submit · 누르고 있는 Enter
_SCENES["whom_once"] = (
    _WHOM
    + r"""
  start(); B.hear(1, '감자', '볼까요'); B.line('좋아요', { isComposing: true });
  out.composing = [...at(), asks.length]; key('Enter', { keyCode: 229 });
  out.code = [...at(), asks.length];
  key('Enter'); fire($('#sayForm'), 'submit'); out.enter = [asks.length, labels(), B.out()];
  for (let k = 0; k < 15; k++) key('Enter', { repeat: true });
  out.held = [B.asked(), document.activeElement.textContent, say.value, asks.length, B.out()];
  // 모두에게를 Enter 로 누르고 있으면 한 번만 나가고, 빈 칸의 되풀이는 그 대화를 열지 않는다
  $('#card .row')?.lastChild.focus();
  key('Enter'); for (let k = 0; k < 5; k++) key('Enter', { repeat: true });
  out.all = [...at(), asks.length];
  read(); start(); B.hear(1, '감자', '네'); B.type('좋아요'); fire($('#sayForm'), 'submit');
  out.form = [B.asked(), asks.length, B.out()]; choose(ALL); out.form.push(B.out());
  // 공개로만 잇달아 말하는 사람 — 한 사람의 1:1 다섯 · 공개 말 다섯 줄
  read(); start(); const went = [];
  for (let k = 0; k < 5; k++) {
    B.hear(1, '감자', '저기요 ' + k); B.line('공개 ' + k); if (B.asked()) choose(ALL);
    went.push(...B.out().all);
  }
  out.five = [asks.length, went];
  return out;
"""
)
# 묻는 때와 묻지 않는 때
_SCENES["whom_when"] = (
    _SHEET
    + _WHOM
    + r"""
  // 쓰는 중에 온 것은 그 글에는 묻지 않고, 보낸 뒤 새로 쓰는 글에는 묻는다
  start(); B.type('모두'); B.hear(1, '감자', '볼까요'); B.line('모두 안녕'); out.writing = at();
  B.line('좋아요'); out.next = at(); choose(ALL);
  // 쓰던 글을 다 지우고 새로 썼으면 새 글이다
  read(); start(); B.type('음'); B.hear(1, '감자', '네?'); B.type(''); B.line('좋아요');
  out.erased = at(); choose(ALL);
  // 탭이 숨은 사이 온 것 · 무대에서 Enter 로 연 빈 칸
  read(); start(); B.S.hidden = true; B.hear(1, '감자', '네?'); B.S.hidden = false; B.Dm.dmTick();
  B.line('좋아요'); out.hidden = at(); choose(ALL); B.out();
  read(); B.stage(); key('Enter'); B.hear(1, '감자', '네?'); B.line('좋아요');
  out.stage = at(); choose(ALL);
  // 안 읽은 사람이 여럿이면 가장 최근에 온 한 사람만 — 모두에게면 앞서 온 이로도 묻지 않는다
  read(); start(); B.hear(1, '감자', '하나'); B.hear(2, '고구마', '두울');
  B.hear(1, '감자', '세엣');
  B.line('좋아요'); out.many = [labels(), asks.length]; choose(ALL); B.out();
  B.line('둘째 줄'); out.rest = at(); B.hear(2, '고구마', '네엣'); B.line('셋째 줄');
  out.fresh = [labels(), choose('고구마에게만'), $('#talkName').textContent];
  key('Enter'); B.close(); read();
  // 펴 둔 대화 · 놀이 판 상대의 말은 이미 읽은 것이다
  B.Dm.talkTo(B.NET.peers.get('p-1')); say.focus(); B.out(); B.hear(1, '감자', '네');
  B.line('쪽을 펴 둔 채'); out.pane = [...at(), choose(ALL), B.out()]; B.close();
  B.mail([sheet()]); say.focus(); B.hear(1, '감자', '네');
  B.line('판을 펴 둔 채'); out.board = [...at(), choose(ALL), B.out()];
  fire($('#bPlFold'), 'click');
  // 다른 창에서 막은 사람의 것은 치지 않는다
  start(); B.hear(2, '고구마', '저기요'); B.leave(b);
  Object.assign(B.S.save, { blk: ['고구마'], blkBy: { me: 'by-me', of: [['by-2', '고구마']] } });
  B.Dm.dmSaved(); B.line('막은 뒤'); out.shut = at();
  // 1:1 이 꺼진 허브로 바뀜(되돌림)
  start(); B.hear(1, '감자', '네'); B.NET.feat = { ...B.NET.feat, dm: false }; B.line('꺼진 뒤');
  out.off = at();
  return out;
"""
)
# 너무 빠른 말 · 묻는 사이 떠남 · 받기를 끔 · 다른 창에서 막음
_SCENES["whom_stop"] = (
    _WHOM
    + r"""
  start(); B.hear(1, '감자', '볼까요'); B.line('좋아요');
  B.S.sayTok = 0; B.S.sayTokT = performance.now(); B.toasts.length = 0; choose(ALL);
  out.fast = [...at(), B.toasts.splice(0)]; B.S.sayTok = 3; key('Enter');
  out.retry = [...at(), asks.length];
  read(); start(); B.hear(1, '감자', '네?'); B.line('좋아요'); B.leave(a); B.toasts.length = 0;
  choose(ME); out.left = [...at(), B.toasts.splice(0), $('#side').hidden]; B.come(a); read();
  start(); B.hear(1, '감자', '네?'); B.S.save.off = { dm: true }; B.Dm.dmSaved(); B.line('좋아요');
  out.off = [B.asked(), choose(ME), $('#talkIn').value, key('Enter') && B.asked(), B.out()];
  choose('켜기'); key('Enter'); out.off.push(B.out());
  start(); B.hear(1, '감자', '네?'); B.line('좋아요');
  Object.assign(B.S.save, { blk: ['감자'], blkBy: { me: 'by-me', of: [['by-1', '감자']] } });
  B.Dm.dmSaved(); out.shut = [choose(ME), $('#talkIn').value, key('Enter') && B.asked(), B.out()];
  return out;
"""
)

# 대화창의 「1:1」 줄 누르기
_SCENES["press"] = r"""
  const B = await open(), out = {}, [a, b] = [B.person(1, '감자'), B.person(2, '고구마')];
  B.come(a, b); B.stage(); const press = (n) => { fire(n, 'click'); return focused(); };
  B.hear(1, '감자', '저녁 7시에 볼까요'); B.hear(2, '고구마', '저기요');
  const [one, two] = B.lines(); out.press = [press(one), $('#talkName').textContent, B.unread()];
  B.line('좋아요'); out.press.push(B.out());
  // 막은 사람의 줄은 걷힌다
  B.Dm.block('by-2', '고구마'); out.shut = [two.isConnected, B.lines().length]; B.close();
  // 대화가 걷힌 뒤 — 그 사람이 마을에 있으면 새로 열고, 떠났으면 알리기만 한다
  const crowd = () => { for (let k = 10; k < 18; k++) B.hear(k, '손님' + k, 'm'); };
  crowd(); out.dropped = [press(one), $('#talkTo').textContent, $('#talkLog').children.length];
  B.close(); crowd(); B.leave(a); B.stage(); B.toasts.length = 0;
  out.gone = [press(one), B.toasts.splice(0), $('#side').hidden];
  // 1:1 을 모르는 허브로 바뀌면(되돌림) 남은 줄은 눌리지 않는다
  const on = () => $('#log').cls.has('talks'); out.off = [on()];
  B.NET.feat = { ...B.NET.feat, dm: false }; B.Dm.paint(); out.off.push(on(), press(one));
  return out;
"""

# 놀이 판 아래 한 줄 대화가 먼저이고, 거기서 읽은 말은 읽은 것이다
_SCENES["near"] = (
    _SHEET
    + r"""
  const B = await open(), out = {}; B.come(B.person(1, '감자'), B.person(2, '고구마'));
  B.mail([sheet()]); B.hear(2, '고구마', '저기요'); B.stage();
  out.board = [key('Enter')]; B.line('잘 부탁해요'); out.board.push(B.out());
  // 탭이 숨은 사이 온 상대의 말도 다시 보이면 읽은 것이다
  B.S.hidden = true; B.hear(1, '감자', '네'); const hid = B.unread(); B.S.hidden = false;
  B.Dm.dmTick(); out.back = [hid, B.unread()];
  fire($('#bPlFold'), 'click'); B.stage(); out.folded = [key('Enter'), $('#talkName').textContent];
  return out;
"""
)

# 1:1 쪽 · 놀이 판을 펴 둔 채 공개 말 칸에 초점이 있음 — 그 상대의 말은 오자마자 읽은 것이 된다
_SCENES["beside"] = (
    _SHEET
    + r"""
  const B = await open(), out = {}, say = $('#sayIn');
  B.come(B.person(1, '감자'), B.person(2, '고구마'));
  const again = () => {
    say.focus(); B.line('다들 안녕'); B.hear(1, '감자', '저녁 7시에 볼까요'); B.out();
    const at = [B.unread(), key('Enter', { repeat: true }), key('Enter')];
    B.line('좋아요'); return [...at, B.out()];
  };
  B.Dm.talkTo(B.NET.peers.get('p-1')); out.pane = again();
  // 다른 사람의 안 읽은 말이 있으면 그것이 먼저다
  say.focus(); B.hear(2, '고구마', '저기요');
  out.other = [key('Enter'), $('#talkName').textContent]; B.line('네');
  B.close(); B.mail([sheet()]); out.board = again();
  // 접거나 닫아 펼친 것이 없으면 빈 칸의 Enter 는 아무것도 하지 않는다
  fire($('#bPlFold'), 'click'); say.focus(); out.folded = key('Enter');
  return out;
"""
)

# 쓰다 만 1:1 글이 남은 칸이 Enter 로 열림 — 그 Enter 를 누르고 있으면 되풀이가 칸에 닿는다
_SCENES["held"] = (
    _SHEET
    + r"""
  const B = await open(), out = {}, HOLD = { repeat: true };
  B.come(B.person(1, '감자')); B.Dm.talkTo(B.NET.peers.get('p-1'));
  const again = (inp) => {
    const got = [key('Enter'), key('Enter', HOLD), key('Enter', HOLD), inp.value, B.out()];
    key('Enter'); got.push(B.out()); return got;
  };
  B.type('쓰다 만 글'); B.close(); B.hear(1, '감자', '바빠요?'); B.stage();
  out.pane = again($('#talkIn'));
  // 칸에 와서 친 글은 되풀이로 온 Enter 에도 나간다(조합을 끝낸 글쇠가 되풀이로 올 수 있다)
  B.line('네', HOLD); out.typed = B.out();
  B.close(); B.mail([sheet()]); B.stage(); key('Enter'); B.type('쓰다 만 글'); key('Escape');
  out.board = again($('#plIn')); B.line('네', HOLD); out.board.push(B.out());
  return out;
"""
)

# 내 「1:1 받기」 를 꺼 둔 채 말 걸기 · 두 칸에서 보내기
_TAKE = r"""
  const off = () => { B.S.save.off = { dm: true }; B.Dm.dmSaved(); B.sent.length = 0; };
  const B = await open({ save: { off: { dm: true } } }), out = {}; B.come(B.person(1, '감자'));
  const kinds = () => B.sent.map(([k, , b]) => (k === 'set' ? ['set', b.dm] : [k, b.m ?? b.on]));
  const talk = () => B.Dm.talkTo(B.NET.peers.get('p-1'));
"""
_SCENES["take"] = (
    _SHEET
    + _TAKE
    + r"""
  // 말 걸기
  B.stage(); talk(); out.talk = { asked: B.asked() };
  B.answer('그대로 두기');
  Object.assign(out.talk, { left: [$('#side').hidden, B.S.save.off.dm, kinds()] });
  talk(); out.talk.on = [B.answer('켜기'), $('#talkTo').textContent, B.S.save.off.dm, B.asked()];
  B.line('몇 시에 봐요'); out.talk.sent = kinds();
  // 대화 쪽의 보내기 — 다른 창에서 끈 채
  const ways = (inp) => {
    const got = { at: B.line('답이에요'), asked: B.asked() };
    got.left = [B.answer('그대로 두기'), inp.value, kinds(), B.S.save.off.dm];
    key('Enter'); got.on = [B.asked(), B.answer('켜기'), inp.value, B.S.save.off.dm];
    key('Enter'); got.sent = kinds(); got.after = [inp.value, focused()]; return got;
  };
  off(); out.pane = ways($('#talkIn'));
  // 놀이 판 아래 한 줄 대화
  B.close(); B.mail([sheet()]); off(); B.stage(); key('Enter'); out.near = ways($('#plIn'));
  return out;
"""
)

# 막은 사람이면서 받기도 꺼져 있음 — 하나씩 차례로 묻는다
_SCENES["both"] = (
    _TAKE
    + r"""
  B.Dm.block('by-1', '감자'); B.sent.length = 0; B.stage(); talk(); out.card = [B.asked()];
  B.answer('풀기'); out.card.push(B.asked(), B.answer('켜기'), $('#talkTo').textContent, kinds());
  B.Dm.block('by-1', '감자'); off(); out.line = [B.line('답이에요'), B.asked()];
  B.answer('풀기'); out.line.push(B.asked(), B.answer('켜기'), $('#talkIn').value);
  key('Enter'); out.line.push(kinds());
  return out;
"""
)

# 켤까요 · 풀까요를 묻는 사이 그 사람이 떠남
_SCENES["left"] = (
    _TAKE
    + r"""
  const ask = (label) => {
    B.stage(); talk(); B.leave(B.person(1, '감자')); B.toasts.length = 0;
    const got = [B.asked(), B.answer(label), B.toasts.splice(0), $('#side').hidden];
    B.come(B.person(1, '감자')); return got;
  };
  out.take = ask('켜기'); B.Dm.block('by-1', '감자'); out.free = ask('풀기');
  return out;
"""
)

# 1:1 을 모르는 허브 · 옛 바깥 틀
for _why, _how in (("off", "{ features: { dm: false, play: false } }"), ("old", "{ old: true }")):
    _SCENES[_why] = (
        f"const B = await open({_how}), out = {{}};"
        + r"""
  B.come(B.person(1, '감자')); B.stage();
  out.hint = $('#sayIn').placeholder; out.stage = key('Enter'); out.blank = key('Enter');
  out.line = [B.line('안녕하세요'), B.out()]; out.talks = $('#log').cls.has('talks');
  out.sent = B.sent.length; B.UI.help();
  const rows = $('#card').querySelector('.keys').children;
  out.help = rows[rows.findIndex((k) => k.textContent === 'Enter') + 1].textContent;
  return out;
"""
    )


class _Page(HTMLParser):
    """`village.html` 의 몸 — [이름표, 칸, 안쪽] 나무."""

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[list[Any]] = [["root", {}, []]]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node: list[Any] = [tag, {name: value or "" for name, value in attrs}, []]
        self.stack[-1][2].append(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_endtag(self, tag: str) -> None:
        if tag not in VOID_TAGS:
            assert self.stack.pop()[0] == tag

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.stack[-1][2].append(data)


@pytest.fixture(scope="module")
def page() -> list[Any]:
    reader = _Page()
    reader.feed((FRONTEND / "village.html").read_text(encoding="utf-8"))
    [whole] = [node for node in reader.stack[0][2] if node[0] == "html"]
    [found] = [node for node in whole[2] if node[0] == "body"]
    return [node for node in found[2] if node[0] != "script"]


def _run(page: list[Any], scene: str) -> dict[str, Any]:
    source = (
        f"{_DOM}{_STAGE}async function main() {{{_SCENES[scene]}}}"
        + r"""
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""
    )
    stdin = json.dumps({"game": GAME_DIR.as_uri() + "/", "page": page})
    got = run_js_json(source, what=f"village say keys {scene}", stdin=stdin)
    assert isinstance(got, dict)
    return got


def _out(*everyone: str, one: list[list[str]] | None = None) -> dict[str, Any]:
    return {"all": list(everyone), "one": one or []}


# --------------------------------------------------------------------------- 공개 말 칸
@pytest.fixture(scope="module")
def opened(page: list[Any]) -> dict[str, Any]:
    return _run(page, "open")


def test_lines_typed_in_a_row_stay_public(opened: dict[str, Any]) -> None:
    """1:1 쪽을 펼쳐 둔 채 공개 말 칸에 잇달아 친 두 줄은 모두 공개 말이고 초점은 그 칸이다."""
    assert opened["lines"] == {"at": ["sayIn", "sayIn"], **_out("하나", "두울")}
    assert opened["toasts"] == []


def test_the_enter_that_ends_a_syllable_sends_nothing(opened: dict[str, Any]) -> None:
    """한글 조합을 끝내는 Enter 는 보내지 않고 글과 초점을 그대로 둔다."""
    assert opened["composing"] == {"at": "sayIn", "left": "세엣", **_out()}


def test_enter_on_the_stage_goes_to_the_open_talk(opened: dict[str, Any]) -> None:
    """게임 화면에서 누른 Enter 는 펼친 1:1 칸으로 간다."""
    assert opened["stage"] == "talkIn"


def test_esc_only_leaves_the_say_box(opened: dict[str, Any]) -> None:
    """말 칸의 Esc 는 게임 화면으로 초점만 옮긴다 — 든 가구 · 꾸미기는 그대로다."""
    assert opened["esc"] == {"at": "cv", "hold": True, "deco": True}


# --------------------------------------------------------------------------- 온 1:1 에 답하기
@pytest.fixture(scope="module")
def reply(page: list[Any]) -> dict[str, Any]:
    return _run(page, "reply")


def test_the_answer_to_a_talk_goes_to_that_person_only(reply: dict[str, Any]) -> None:
    """판을 닫은 채 1:1 을 받고 게임 화면에서 Enter — 친 답은 공개 말로 0번, 그 사람에게 한 번."""
    assert reply["waits"] == 1
    assert reply["reply"] == {
        "at": "talkIn",
        "who": "감자에게",
        "left": 0,
        "out": _out(one=[["by-1", "좋아요"]]),
    }


def test_enter_is_public_again_once_everything_is_read(reply: dict[str, Any]) -> None:
    assert reply["read"] == {"at": "sayIn", "out": _out("모두 안녕")}
    assert reply["hint"] == "모두에게 말하기", "1:1 이 켜진 허브의 공개 말 칸은 늘 이 글이다"


def test_the_last_one_heard_opens_first(reply: dict[str, Any]) -> None:
    assert reply["turns"] == [["talkIn", "감자", True], ["talkIn", "고구마", True], "sayIn"]


def test_an_unread_line_from_someone_who_left_opens_read_only(reply: dict[str, Any]) -> None:
    """떠난 사람의 안 읽은 말이면 그 대화가 읽기만으로 열린다 — 친 글이 모두에게 새지 않는다."""
    assert reply["gone"] == {"at": "talkIn", "who": "감자 · 마을에 없어요", "out": _out()}


def test_an_unread_line_of_a_blocked_person_does_not_count(reply: dict[str, Any]) -> None:
    assert reply["shut"] == [1, "sayIn"]


def test_enter_in_the_empty_say_box_opens_the_unread_talk(page: list[Any]) -> None:
    """공개 말을 보낸 뒤 초점이 그 칸에 남아 있어도 빈 칸의 Enter 는 온 1:1 을 연다."""
    got, private = _run(page, "empty"), _out(one=[["by-1", "세 시요"]])
    assert {way: got[way] for way in ("empty", "blank", "form")} == {
        way: ["talkIn", private] for way in ("empty", "blank", "form")
    }
    assert got["typed"] == ["sayIn", _out("모두 안녕"), "sayIn", "talkIn"], "쓰던 글은 모두에게"
    assert got["read"] == ["sayIn", _out()], "읽은 뒤 빈 칸의 Enter 는 아무것도 하지 않는다"


# --------------------------------------------------------------------------- 글을 쓰기 앞에 온 1:1
ASK_WHOM = "누구에게 말할까요?"


@pytest.fixture(scope="module")
def whom(page: list[Any]) -> dict[str, Any]:
    return _run(page, "whom")


def test_an_answer_typed_into_the_public_box_is_asked_about_first(whom: dict[str, Any]) -> None:
    """공개로 한마디 한 뒤 온 1:1 에 곧바로 친 글 — 나가기 앞에 묻고, 첫 단추가 그 사람이다."""
    labels = ["감자에게만", "모두에게"]
    assert whom["ask"] == [ASK_WHOM, labels, "닫기", "좋아요 7시에 봬요", _out()]
    habit = ["sayIn", None, "좋아요 7시에 봬요", _out()]
    assert whom["habit"] == habit, "이어 누른 Enter 는 창만 닫는다"


def test_only_to_that_person_moves_the_text_without_sending(whom: dict[str, Any]) -> None:
    assert whom["one"] == {
        "at": "talkIn",
        "who": "감자에게",
        "box": "좋아요 7시에 봬요",
        "say": "",
        "out": _out(),
        "held": "talkIn",
        "still": _out(),
        "sent": _out(one=[["by-1", "좋아요 7시에 봬요"]]),
    }


def test_to_everyone_covers_only_what_came_so_far(whom: dict[str, Any]) -> None:
    """모두에게면 그때까지 온 말로는 다시 묻지 않고, 같은 사람이든 남이든 새로 오면 다시 묻는다."""
    assert whom["all"] == ["sayIn", "", _out("하나")]
    assert whom["quiet"] == [None, "", "sayIn", _out("두울")]
    assert whom["more"] == [ASK_WHOM, "세엣", "BUTTON", _out(), "sayIn", _out("세엣")]
    assert whom["other"] == [ASK_WHOM, "고구마에게만", "sayIn", _out("네엣")]
    assert whom["both"] == [ASK_WHOM, "고구마에게만", "sayIn", _out("다섯")]
    assert whom["after"] == [None, "", "sayIn", _out("여섯")]
    assert whom["again"] == [None, "", "sayIn", _out("일곱")], "1:1 로 답한 말로는 묻지 않는다"


def test_nothing_typed_is_lost_around_the_question(page: list[Any]) -> None:
    """Esc · 닫기는 아무것도 보내지 않고 글을 남긴다. 옮길 때는 쓰다 만 1:1 글 뒤에 잇는다."""
    got = _run(page, "whom_stay")
    assert got["esc"] == got["close"] == [None, "좋아요", "sayIn", _out()]
    assert got["late"] == [None, "좋아요 네", "sayIn", _out()]
    assert got["moved"] == ["좋아요 네엡", "", _out()]
    joined = "쓰다 만 글 아니요"
    assert got["draft"] == [joined, _out(), _out(one=[["by-1", joined]])]
    whole = "가" * 60 + " " + "나" * 60
    assert got["long"] == [whole[80:], whole[80:], [whole[:80], whole[80:]], ""]


def test_the_question_opens_once(page: list[Any]) -> None:
    """조합을 끝내는 Enter 에서는 서지 않고, 한 Enter 에 한 번만 서며, 누르고 있어도 안 눌린다."""
    got = _run(page, "whom_once")
    assert got["composing"] == got["code"] == [None, "좋아요", "sayIn", _out(), 0]
    assert got["enter"] == [1, ["감자에게만", "모두에게"], _out()]
    assert got["held"] == [ASK_WHOM, "닫기", "좋아요", 1, _out()]
    assert got["all"] == [None, "", "sayIn", _out("좋아요"), 1]
    assert got["form"] == [ASK_WHOM, 1, _out(), _out("좋아요")]
    assert got["five"] == [5, [f"공개 {k}" for k in range(5)]], "새 1:1 마다 한 번 · 공개 다섯 줄"


def test_only_a_talk_that_came_before_the_text_is_asked_about(page: list[Any]) -> None:
    got, held = _run(page, "whom_when"), [ASK_WHOM, "좋아요", "BUTTON", _out()]
    assert got["writing"] == [None, "", "sayIn", _out("모두 안녕")]
    assert {way: got[way] for way in ("next", "erased", "hidden", "stage")} == dict.fromkeys(
        ("next", "erased", "hidden", "stage"), held
    )
    assert got["many"] == [["감자에게만", "모두에게"], 1]
    assert got["rest"] == [None, "", "sayIn", _out("둘째 줄")]
    assert got["fresh"] == [["고구마에게만", "모두에게"], "talkIn", "고구마"]
    for way, line in (("pane", "쪽을 펴 둔 채"), ("board", "판을 펴 둔 채")):
        assert got[way] == [ASK_WHOM, line, "BUTTON", _out(), "sayIn", _out(line)], "펴 둔 상대도"
    for way, line in (("shut", "막은 뒤"), ("off", "꺼진 뒤")):
        assert got[way] == [None, "", "sayIn", _out(line)], way


def test_the_question_keeps_the_ways_already_there(page: list[Any]) -> None:
    """너무 빠른 말은 글이 남고, 떠난 사람 · 꺼 둔 받기 · 막은 사람은 1:1 이 늘 하던 대로다."""
    got = _run(page, "whom_stop")
    assert got["fast"] == [None, "좋아요", "sayIn", _out(), ["말이 너무 빨라요 — 잠깐 뒤에 말해요"]]
    assert got["retry"] == [None, "", "sayIn", _out("좋아요"), 1], "다시 누를 때는 묻지 않는다"
    assert got["left"] == [None, "좋아요", "sayIn", _out(), ["마을에 없어요"], True]
    sent = _out(one=[["by-1", "좋아요"]])
    assert got["off"] == [ASK_WHOM, "talkIn", "좋아요", ASK_TAKE, _out(), sent]
    assert got["shut"] == ["talkIn", "좋아요", ASK_FREE, _out()]


def test_pressing_a_talk_line_opens_that_talk(page: list[Any]) -> None:
    """대화창의 「1:1」 줄을 누르면 그 대화가 열린다 — 걷힌 대화 · 막은 사람의 줄 · 되돌린 허브."""
    got = _run(page, "press")
    assert got["press"] == ["talkIn", "감자", 1, _out(one=[["by-1", "좋아요"]])]
    assert got["shut"] == [False, 1], "막은 사람의 줄은 걷힌다"
    assert got["dropped"] == ["talkIn", "감자에게", 0], "대화가 걷혔으면 그 사람에게 말 걸기와 같다"
    assert got["gone"] == ["cv", ["마을에 없어요"], True]
    assert got["off"] == [True, False, "cv"]


def test_the_talk_under_a_game_board_comes_first(page: list[Any]) -> None:
    got = _run(page, "near")
    assert got["board"] == ["plIn", _out(one=[["by-1", "잘 부탁해요"]])]
    assert got["back"] == [2, 1], "판 아래에서 본 말은 다시 보일 때 읽은 것이 된다"
    assert got["folded"] == ["talkIn", "고구마"]


def test_an_empty_enter_goes_to_the_talk_already_open(page: list[Any]) -> None:
    """펼쳐 둔 상대의 말은 안 읽은 수가 0 이다 — 그래도 빈 공개 말 칸의 Enter 는 그 칸으로 간다."""
    got, private = _run(page, "beside"), _out(one=[["by-1", "좋아요"]])
    assert got["pane"] == [0, "sayIn", "talkIn", private], "보낸 Enter 를 누른 채면 옮기지 않는다"
    assert got["board"] == [0, "sayIn", "plIn", private]
    assert got["other"] == ["talkIn", "고구마"]
    assert got["folded"] == "sayIn"


def test_an_unfinished_talk_is_not_sent_by_the_enter_that_opened_it(page: list[Any]) -> None:
    got, draft = _run(page, "held"), _out(one=[["by-1", "쓰다 만 글"]])
    typed = _out(one=[["by-1", "네"]])
    assert got["pane"] == ["talkIn", "talkIn", "talkIn", "쓰다 만 글", _out(), draft]
    assert got["typed"] == typed
    assert got["board"] == ["plIn", "plIn", "plIn", "쓰다 만 글", _out(), draft, typed]


# --------------------------------------------------------------------------- 받기를 꺼 둔 채
ASK_TAKE, ASK_FREE = "1:1 받기가 꺼져 있어요 — 켤까요?", "막은 사람이에요 — 풀까요?"


@pytest.fixture(scope="module")
def take(page: list[Any]) -> dict[str, Any]:
    return _run(page, "take")


def test_talking_to_someone_while_not_receiving_asks_first(take: dict[str, Any]) -> None:
    """말 걸기 — 그대로 두면 아무것도 나가지 않고, 켜면 대화가 열리며 켠 것이 글보다 먼저 나간다."""
    assert take["talk"] == {
        "asked": ASK_TAKE,
        "left": [True, True, []],
        "on": ["talkIn", "감자에게", False, None],
        "sent": [["set", False], ["dm", "몇 시에 봐요"]],
    }


@pytest.mark.parametrize(("where", "box"), [("pane", "talkIn"), ("near", "plIn")])
def test_sending_while_not_receiving_asks_first(take: dict[str, Any], where: str, box: str) -> None:
    """대화 쪽 · 놀이 판 아래 — 글은 칸에 남고, 켠 뒤 초점이 그 칸이라 Enter 한 번이면 나간다."""
    assert take[where] == {
        "at": "BUTTON",
        "asked": ASK_TAKE,
        "left": [box, "답이에요", [], True],
        "on": [ASK_TAKE, box, "답이에요", False],
        "sent": [["set", False], ["dm", "답이에요"]],
        "after": ["", box],
    }


def test_blocked_and_not_receiving_ask_one_at_a_time(page: list[Any]) -> None:
    """막은 사람이면서 받기도 꺼져 있으면 풀기 → 켜기 — 둘 다 허브에 글보다 먼저 나간다."""
    got, told = _run(page, "both"), [["blk", False], ["set", False]]
    assert got["card"] == [ASK_FREE, ASK_TAKE, "talkIn", "감자에게", told]
    assert got["line"] == [
        "BUTTON",
        ASK_FREE,
        ASK_TAKE,
        "talkIn",
        "답이에요",
        [*told, ["dm", "답이에요"]],
    ]


def test_the_person_who_left_while_asked_is_told(page: list[Any]) -> None:
    """묻는 사이 그 사람이 마을을 떠났으면 누른 뒤 아무 일도 없는 대신 알림이 뜬다."""
    got = _run(page, "left")
    assert got["take"] == [ASK_TAKE, "cv", ["마을에 없어요"], True]
    assert got["free"] == [ASK_FREE, "cv", ["감자 님을 풀었어요", "마을에 없어요"], True]


# --------------------------------------------------------------------------- 1:1 을 모르는 허브
@pytest.mark.parametrize("why", ["off", "old"])
def test_a_hub_without_talks_keeps_the_first_keys(page: list[Any], why: str) -> None:
    assert _run(page, why) == {
        "hint": "Enter 눌러 말하기",
        "stage": "sayIn",
        "blank": "sayIn",
        "line": ["sayIn", _out("안녕하세요")],
        "talks": False,
        "sent": 0,
        "help": "말하기(말풍선 · 대화창)",
    }
