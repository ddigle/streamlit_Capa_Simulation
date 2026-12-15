# Purpose: 텃밭마을 1:1 대화 규칙(줄 상태 · 알림 · 막은 목록 · 허브 맞춤 줄)과 통로 이음을 본다.

"""게임 문서의 1:1 규칙(`frontend/village/rules/dm.js` — DOM · 다리 0, 시계는 인자)을 node 에서
그대로 들여 기대값과 견준다. 기대값은 계획(1:1 — 대화 여덟 · 40줄 · 6초 무답 · 20초 알림 · 10분
읽기만 · 15초 이어 붙임 · 막은 아이디 50개)을 손으로 적은 것이다.

- **줄 상태**: 보내는 중 → 닿음 · 까닭 글 넷(그 밖의 까닭은 한 글) · 6초 무답 「전해졌는지
  몰라요」, 그 뒤 늦게 온 확인이면 고친다.
- **대화 묶음**: 안 읽은 수 · 알림 사이 · 오래된 대화 걷기(보고 있는 것은 두고) · 떠난 상대.
- **막은 목록**: 저장 거름 · 아이디를 바꾼 사람 따라가기(놓은 아이디를 가져간 남은 막지 않음).
- **허브 맞춤 줄**: 받음 확인을 받을 때까지 남고, 설정 통(10개 + 초당 하나)보다 빨리 보내지 않는다.

통로 이음(`net.js` · `feats/dm.js`)은 부모 다리를 흉내 내 본다 — 막은 목록 · 받지 않기가 들어가기
전 값(prefs)과 처음 이어졌을 때 · 다시 이어졌을 때 · 사람 열쇠가 바뀐 뒤(서버 다시 뜸)에 허브로
가는지, 서버 저장이 다른 곳의 판을 주면 그 목록으로 바뀌는지, 막은 사람의 공개 말이 대화창에 오지
않는지, 1:1 을 모르는 허브 · 옛 바깥 틀이면 아무것도 보내지 않는지. 화면(대화 쪽 · 수 · 알림 · 막기
단추)은 저장소 밖 하네스 · E2E(`dm.py` · `dm_mix.py`)가 본다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

from capa_simulation.api import community_relay as relay
from capa_simulation.api.community_rules import NAME_MAX

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"

_PRELUDE = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const run = (main) => main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""

_RULES = (
    _PRELUDE
    + r"""
run(async () => {
  const D = await import(input.urls.rules);
  const out = { limits: {
    TALKS: D.TALKS, LINES: D.LINES, WAIT_MS: D.WAIT_MS, TOAST_GAP: D.TOAST_GAP,
    MARK_MS: D.MARK_MS, KEEP_MS: D.KEEP_MS, BACK_MS: D.BACK_MS, BLOCK_MAX: D.BLOCK_MAX,
    SET_TOKENS: D.SET_TOKENS, SET_REFILL: D.SET_REFILL,
  } };
  const notes = (t) => t.lines.map((l) => D.lineNote(l));

  // 줄 상태
  {
    const b = D.newBook(), t = D.talkWith(b, 'by-1', '감자', 0);
    const steps = [];
    D.addSent(t, 7, '하나', 1000); steps.push(notes(t));
    steps.push([D.waitLines(b, 6999), ...notes(t)]);
    steps.push([D.waitLines(b, 7000), ...notes(t)]);
    steps.push([D.waitLines(b, 9000), ...notes(t)]);
    D.ackLine(b, 7, true); steps.push(notes(t));
    D.addSent(t, 8, '두울', 9000); D.ackLine(b, 8, true); steps.push(notes(t));
    steps.push([D.waitLines(b, 99000), D.ackLine(b, 12345, true)]);
    out.states = steps;
    out.reasons = Object.fromEntries(input.codes.map((code, k) => {
      const l = D.addSent(t, 100 + k, 'x', 0); D.ackLine(b, 100 + k, false, code);
      return [String(code), D.lineNote(l)];
    }));
    D.addSent(t, 200, 'x', 0); D.ackLine(b, 200, false, 'gone'); D.ackLine(b, 200, true);
    out.fixed = D.lineNote(t.lines[t.lines.length - 1]);
  }

  // 받은 말 · 수 · 알림 사이
  {
    const b = D.newBook(), got = [];
    const hear = (by, at, here = true) => {
      const r = D.addHeard(b, by, by, 'm' + at, at, here);
      got.push([r.toast, r.talk.unread, D.unreadOf(b)]); return r.talk;
    };
    const t = hear('a', 0); hear('a', 19999); hear('b', 19999); hear('a', 20000);
    D.readTalk(b, t.id); got.push(['open', t.unread, D.unreadOf(b)]);
    hear('a', 90000); hear('a', 90001, false);
    out.heard = got;
    // 놀이 판 아래에 펼쳐 둔 상대의 말 — 보고 있는 대화와 같이 수 · 알림이 없다
    const c = D.newBook(); c.near = 'a'; const near = D.addHeard(c, 'a', '가', 'm', 0, true);
    D.addHeard(c, 'b', '나', 'm', 0, true);
    out.near = [near.toast, near.talk.unread, D.unreadOf(c)];
    for (let k = 0; k < 60; k++) D.addHeard(b, 'b', 'b', 'n' + k, 100000 + k, true);
    const n = D.talkBy(b, 'b');
    out.lines = [n.lines.length, n.lines[0].m, n.lines[39].m, n.unread];
  }

  // 대화 여덟 — 보고 있는 것은 두고 가장 오래된 것을 걷는다
  {
    const b = D.newBook();
    for (let k = 1; k <= 8; k++) D.addHeard(b, 'p' + k, 'p' + k, 'm', k, true);
    D.readTalk(b, D.talkBy(b, 'p1').id); D.addHeard(b, 'p2', 'p2', '또', 50, true);
    D.addHeard(b, 'p9', 'p9', 'm', 60, true);
    out.eight = b.talks.map((t) => t.by);
    // 줄도 쓰던 글도 없이 연 대화는 다른 대화로 옮기면 걷힌다
    const e = D.newBook(), one = D.talkWith(e, 'x', '가', 0); D.readTalk(e, one.id);
    const two = D.talkWith(e, 'y', '나', 1); two.draft = '쓰던 글'; D.readTalk(e, two.id);
    D.readTalk(e, 0); out.empty = e.talks.map((t) => [t.by, e.open]);
  }

  // 떠난 상대 — 서버가 다시 떠 열쇠가 모두 바뀌었을 때만 15초 안 같은 아이디로 잇고, 10분 뒤 걷는다
  {
    const seen = (people, at, b) => {
      D.seeTalks(b, people, at); const t = b.talks[0];
      return t ? [t.by, t.name, t.gone] : null;
    };
    const make = () => {
      const b = Object.assign(D.newBook(), { hub: 'me-1' });
      D.addHeard(b, 'old', '감자', 'm', 0, true); return b;
    };
    const again = (b, cut) => Object.assign(b, { hub: 'me-2', cut });
    const b = make(), late = make(), other = make(), here = { by: 'old', name: '감자' };
    const next = { by: 'new', name: '감자' };
    out.gone = {
      stays: seen([here], 10, b), renamed: seen([{ by: 'old', name: '왕감자' }], 20, b),
      left: seen([], 100, b), held: seen([], 200, b),
      back: seen([{ by: 'new', name: '왕감자' }], 15100, again(b, 150)),
      late: [seen([], 100, late), seen([next], 15101, again(late, 120))],
      other: [seen([], 100, other), seen([{ by: 'new', name: '옥수수' }], 200, again(other, 120))],
    };
    // 같은 서버에서 아이디를 이어 가진 남 — 보는 앞이든, 다른 화면에 다녀온 첫 묶음이든 잇지 않는다
    const same = make(), tab = Object.assign(make(), { cut: 50 });
    out.stranger = [
      seen([], 100, same), seen([next], 110, same),
      seen([next], 3600000, tab), seen([here], 3600010, tab),
    ];
    // 서버도 다시 떴지만 끊긴 지 15초를 넘겼으면 그 아이디의 임자를 모른다
    out.cut = [[15050, 50], [15051, 50]].map(([at, cut]) => seen([next], at, again(make(), cut)));
    out.keep = [600100, 600101].flatMap((at) => [D.dropGone(late, at), late.talks.length]);
    const open = make(); D.readTalk(open, open.talks[0].id); D.seeTalks(open, [], 0);
    out.keep_open = [D.dropGone(open, 9e9), open.talks.length];
    // 이미 새 열쇠로 온 대화가 있으면 두 대화를 한 사람에게 묶지 않는다
    const two = again(make(), null); D.addHeard(two, 'new', '감자', 'm2', 5, true);
    D.seeTalks(two, [{ by: 'new', name: '감자' }], 10);
    out.twice = two.talks.map((t) => [t.by, t.gone]);
  }

  // 막은 목록
  out.fix = input.fix.map((raw) => D.fixBlocked(raw));
  {
    const known = new Map(), keep = () => [...known.entries()];
    const follow = (list, people) => [D.followBlocked(list, known, people), keep()];
    out.follow = [
      follow(['감자', 'Corn'], [
        { by: '1', name: '감자' }, { by: '2', name: 'corn' }, { by: '3', name: '무' },
      ]),
      // 감자가 당근이 되고, 같은 때 다른 사람이 놓인 감자를 가져간다 — 남은 막지 않는다
      follow(['감자', 'Corn'], [{ by: '4', name: '감자' }, { by: '1', name: '당근' }]),
      follow(['당근', 'Corn'], [{ by: '1', name: '당근' }]),
    ];
    D.forgetFreed(known, ['당근']); out.freed = keep();
    // 내가 없는 사이 막은 사람(1)이 놓은 아이디를 남(4)이 가졌다 — 남은 막지 않고 1 을 따라간다
    const held = new Map([['1', '감자']]);
    const meet = (list, people) => [D.followBlocked(list, held, people), [...held.entries()]];
    out.released = [
      D.isShut(['감자'], held, '4', '감자'), D.isShut(['감자'], new Map(), '4', '감자'),
      meet(['감자'], [{ by: '4', name: '감자' }]),
      meet(['감자'], [{ by: '1', name: '당근' }, { by: '4', name: '감자' }]),
    ];
    // 둘을 같은 아이디로 막았으면 하나가 바꿔도 남은 이의 줄은 남는다
    held.set('1', '감자'); held.set('4', '감자');
    out.released.push(meet(['감자'], [{ by: '1', name: '당근' }]));
    // 저장 왕복 — 내 열쇠가 그때와 다르면(서버 다시 뜸) 버린다
    const raw = D.writeKnown(held, 'me-1');
    const read = (from, me, list) => [...D.readKnown(from, me, list)];
    out.stored = {
      raw, same: read(raw, 'me-1', ['감자', '당근']), freed: read(raw, 'me-1', ['당근']),
      other: read(raw, 'me-2', ['감자', '당근']),
      junk: input.known.map((x) => read(x, 'me-1', ['감자'])),
      empty: D.writeKnown(new Map(), 'me-1'),
    };
  }

  // 막으면 그 사람의 안 읽은 수만 걷는다
  {
    const b = D.newBook();
    for (const by of ['a', 'b']) D.addHeard(b, by, by, 'm', 0, true);
    D.dropUnread(b, (by) => by === 'a'); out.unread = [D.unreadOf(b), D.talkBy(b, 'a').unread];
  }

  // 허브 맞춤 줄
  {
    const d = D.newDesk(), sent = []; let i = 0;
    const pump = (at) => {
      const now = [];
      for (let j; (j = D.nextJob(d, at));) { D.sentJob(d, j, ++i, at); now.push(j.key); }
      sent.push(now.length); return now;
    };
    for (let k = 0; k < 13; k++) D.putJob(d, 'n' + k, 'blk', null, { n: 'n' + k, on: true });
    pump(100000); pump(100500); pump(101100); pump(102200);
    D.putJob(d, 'now', 'blk', null, { n: 'now', on: true }, true);
    const first = pump(103300);
    out.paced = { sent, first };
    // 받음 확인 · 너무 빠름 · 막자마자 풀기 · 6초 무답 · 다시 이어짐
    const q = D.newDesk(), log = [];
    const step = (at) => {
      const j = D.nextJob(q, at); if (j) D.sentJob(q, j, ++i, at);
      log.push(j ? [j.key, j.b.on] : null); return j;
    };
    D.putJob(q, 'a', 'blk', null, { on: true }); D.putJob(q, 'a', 'blk', null, { on: false });
    const a = step(1000); log.push(D.ackJob(q, a.i, false, 'rate', 1100)); step(1200); step(2200);
    D.ackJob(q, i, true, undefined, 2300); step(9000);
    log.push(D.ackJob(q, 999, true, undefined, 9000));
    D.putJob(q, 'b', 'set', null, { on: null }); step(9000); step(14999); step(15000);
    D.againJobs(q); step(15001); D.ackJob(q, i, false, 'off', 15002); step(99999);
    out.desk = log;
  }
  return out;
});
"""
)

_WIRE = (
    _PRELUDE
    + r"""
run(async () => {
  let ahead = 0; const real = performance.now.bind(performance);
  performance.now = () => real() + ahead;
  const { ART, S, SC, NET, UI, holdStage } = await import(input.urls.state);
  const Scenes = await import(input.urls.scenes);
  const Net = await import(input.urls.net);
  const Dm = await import(input.urls.dm);
  const Draw = await import(input.urls.draw);
  const Save = await import(input.urls.save);
  const quiet = 'sit net people peopleTick where sys hush deco hud hotbar toast'.split(' ');
  for (const k of quiet) UI[k] = () => {};
  UI.modalOpen = () => false;
  let logged = []; UI.log = (name, m) => logged.push(name + ': ' + m);
  ART.tree = [null, null, null]; SC.v = Scenes.buildVillage(); S.scene = SC.v; S.sceneKey = 'v';
  const start = ({ features, old, save, by }) => {
    const B = { sent: [], prefs: [], order: [], i: 0, code: null };
    Object.assign(S, { save: { look: '00000', ...save }, dirty: false });
    for (const f of NET.unsub.splice(0)) f();
    NET.peers.clear(); NET.connected = false;
    const room = {
      presence: () => {}, onPeers: (f) => { B.peers = f; },
      onConnection: (f) => { B.conn = f; B.order.push('conn'); },
    };
    if (!old) Object.assign(room, {
      send: (k, to, b) => { B.sent.push([k, to, b]); B.i += 1; return B.i; },
      onMessage: (f) => { B.mail = f; }, prefs: (p) => { B.prefs.push(p); B.order.push('prefs'); },
    });
    const me = B.me = { peer: 'p-me', by: by || 'by-me', name: '나', sid: 1 };
    const bridge = { me: () => me, room, onHidden: () => {} };
    if (!old) bridge.features = () => ({ delta: true, play: false, build: null, ...features });
    holdStage(null, null, null, null, bridge); Net.netInit();
    return B;
  };
  const still = { v: 1, lk: '00000', sc: 'v', x: 1, y: 1, d: 0, m: 0, fa: '', ho: '' };
  let say = 0;
  const peer = (by, name, m) => ({ peer: 'p-' + by, by, name, sid: 2, cp: ['delta', 'dm'],
    presence: { ...still, sy: [{ i: ++say, m, t: Date.now() }] } });
  const join = (B, ...list) => B.peers({ joined: list, updated: [], left: [] });
  const leave = (B, ...list) => B.peers({ joined: [], updated: [], left: list });
  const take = (B) => B.sent.splice(0);
  // 받음 확인을 주며 더 나갈 말이 없을 때까지 — 나간 묶음마다 하나. 설정 통은 앞서 채워 둔다
  const flow = (B, go) => {
    ahead += 20000; if (go) go(); const all = [];
    for (let sent; (sent = take(B)).length;) {
      all.push(sent); B.mail(sent.map((_, k) => ({ k: 'ack', i: B.i - k, ok: true })));
    }
    return all;
  };
  const out = {}, dm = { dm: true };

  // 처음 이어짐 — 게임이 서기 전에 들어간 세션이라 다 보낸다. 다시 이어지면 들어가기(prefs)가
  // 실어 새로 보낼 것이 없다
  {
    const B = start({ features: dm, save: { blk: ['감자', '무'], off: { dm: true, play: true } } });
    out.order = B.order; out.prefs = B.prefs[0]; B.conn(true); out.first = take(B);
    B.mail([1, 2, 3].map((i) => ({ k: 'ack', i, ok: true })));
    B.conn(false); B.conn(true); out.again = take(B);
    // 막은 사람의 공개 말은 처음 보는 사람 열쇠로 와도(서버 다시 뜸) 거른다
    logged = []; join(B, peer('by-1', '감자', '막힌 말'), peer('by-2', '옥수수', '들리는 말'));
    B.conn(false); B.me.by = 'by-me-2';
    leave(B, peer('by-1', '감자')); join(B, peer('by-9', '감자', '또 막힌 말')); B.conn(true);
    out.logged = logged; out.restarted = [take(B), S.save.blkBy];
    // 이름을 바꾸면 저장 · prefs · 허브가 새 이름으로 — 옛 이름을 푸는 말은 없다
    S.dirty = false; S.hand = false; join(B, peer('by-9', '왕감자', '바꾼 뒤 말'));
    out.renamed = { blk: S.save.blk, dirty: [S.dirty, S.hand], sent: flow(B) };
    out.renamed.logged = logged.length;
    out.renamed.prefs = B.prefs.at(-1).blk;
    // 다른 창이 푼 것 · 받기로 바꾼 것을 불러오면 허브에도 푼다
    S.save = { look: '00000', blk: ['왕감자'], off: {} };
    out.loaded = flow(B, () => Dm.dmSaved());
    logged = []; join(B, peer('by-9', '왕감자', '여전히')); out.still = logged;
    flow(B, () => Dm.unblock('왕감자'));
  }
  // 막은 사람(by-1)이 내가 없는 사이 놓은 아이디를 남(by-4)이 가졌다 — 다시 열면 남의 말은 들리고,
  // 그 남을 골라 막으면 이미 목록에 있는 아이디여도 그 사람의 열쇠로 막는다. 풀면 둘 다 푼다
  {
    const save = { blk: ['감자'], off: {}, blkBy: { me: 'by-me-3', of: [['by-1', '감자']] } };
    const B = start({ features: dm, save, by: 'by-me-3' });
    out.opened = flow(B, () => B.conn(true));
    logged = []; join(B, peer('by-4', '감자', '남의 말')); out.next = [logged, flow(B)];
    out.both = [flow(B, () => Dm.block('by-4', '감자')), S.save.blk, S.save.blkBy.of];
    logged = []; join(B, peer('by-4', '감자', '막힌 남의 말')); out.both.push(logged);
    out.freed = [flow(B, () => Dm.unblock('감자')), S.save.blk, 'blkBy' in S.save];
    // 끊긴 사이 막고 풀고 다른 이를 막음 — 푼 막기는 나가지 않고, 나머지는 넣은 차례로 나간다
    B.conn(false); Dm.block('by-4', '감자'); Dm.unblock('감자'); Dm.block('by-1', '감자');
    out.turn = flow(B, () => B.conn(true));
    // 다른 창이 쓴 저장의 열쇠를 이어받는다 — 이어지지 않은 창은 열쇠를 쓰지 않는다(옛 열쇠를 쥔 채
    // 멈춘 창과 저장을 주고받지 않게)
    const other = (me) => ({ look: '00000', off: {}, blk: ['감자', '무'],
      blkBy: { me, of: [['by-7', '무']] } });
    S.save = other('by-me-3'); flow(B, () => Dm.dmSaved());
    logged = []; join(B, peer('by-8', '무', '무의 새 임자'));
    out.window = [logged, S.save.blkBy.of];
    B.conn(false); S.save = other('by-me-9'); S.dirty = false; Dm.dmSaved();
    out.window.push([S.dirty, S.save.blkBy.me]);
  }
  // 서버 저장 — 다른 PC 에서 막고 푼 판이 들어가기 앞에 오면 그 들어가기의 값(prefs)이 먼저 바뀌고,
  // 이어진 뒤 허브에 푼 것 · 새로 막은 것을 맞춘다. 서버가 다시 떠 열쇠만 고쳐 적은 것은 손댄 것이
  // 아니고, 막고 푸는 것 · 받지 않기는 손댄 것이다
  {
    const keys = (me, ...of) => ({ me, of });
    const save = { blk: ['감자'], off: {}, blkBy: keys('by-me-5', ['by-1', '감자']) };
    const B = start({ features: dm, save: Save.fixSave({ v: 2, ...save }), by: 'by-me-5' });
    const wrote = []; let load = null;
    const put = (now, hand) => { wrote.push([now.blk, now.blkBy ?? null, hand]); return true; };
    const srv = { onLoad: (f) => { load = f; }, onLast: () => {}, write: put, state: () => 'ok' };
    B.me.saveKey = '0123456789abcdef';
    Object.assign(S, { srv, dirty: false, hand: false, saveKey: B.me.saveKey });
    Draw.watchSave(); flow(B, () => B.conn(true)); out.place = { idle: [S.dirty, S.hand] };
    B.conn(false); const n = B.prefs.length;
    load({ v: 2, blk: ['무'], off: { dm: true }, blkBy: keys('by-me-5', ['by-7', '무']) });
    Object.assign(out.place, { prefs: B.prefs.slice(n), loaded: [S.dirty, S.hand] });
    out.place.sent = flow(B, () => B.conn(true));
    logged = []; join(B, peer('by-7', '무', '막힌 말'), peer('by-1', '감자', '풀린 말'));
    out.place.logged = logged;
    // 서버가 다시 떴다 — 사람 열쇠가 모두 바뀐다
    B.conn(false); B.me.by = 'by-me-6'; leave(B, peer('by-7', '무'), peer('by-1', '감자'));
    join(B, peer('by-17', '무', '막힌 말')); B.conn(true); flow(B);
    out.place.again = [S.dirty, S.hand]; Draw.writeSave();
    flow(B, () => Dm.unblock('무')); Draw.writeSave();
    out.place.wrote = wrote; Object.assign(S, { srv: null, saveKey: null });
  }
  // 1:1 을 모르는 허브 · 옛 바깥 틀 — 보내지 않고, 막은 사람의 공개 말은 그대로 거른다
  for (const [why, how] of [['off', { features: { dm: false } }], ['old', { old: true }]]) {
    const B = start({ ...how, save: { blk: ['무'], off: {} } }); B.conn(true);
    logged = []; join(B, peer('by-3', '무', '막힌 말'));
    out[why] = { sent: B.sent, on: Dm.dmOn(), logged };
  }
  return out;
});
"""
)


def _run(source: str, what: str, files: dict[str, str], **more: Any) -> dict[str, Any]:
    urls = {name: (GAME_DIR / path).as_uri() for name, path in files.items()}
    got = run_js_json(source, what=what, stdin=json.dumps({"urls": urls, **more}))
    assert isinstance(got, dict)
    return got


# 까닭 코드 → 줄 곁 글. 계획의 넷과, 그 밖은 한 글
REASONS = {
    "gone": "마을에 없어요",
    "closed": "지금 1:1 을 받지 않아요",
    "rate": "너무 빨라요",
    "old": "상대 화면이 옛 판이에요",
}
OTHER = "보내지 못했어요"
CODES = [*relay.REASONS, "lost", "constructor", None]

MANY = [f"아이디{n}" for n in range(60)]
FIX: list[tuple[Any, list[str]]] = [
    (["감자", "무"], ["감자", "무"]),
    (["감자", "", 3, None, "가" * 12, "가" * 13, ["무"]], ["감자", "가" * 12]),
    (["Corn", "corn", "CORN", "감자", "감자"], ["Corn", "감자"]),
    (MANY, MANY[:50]),
    ("감자", []),
    (None, []),
]


# 저장한 사람 열쇠 칸에 올 수 있는 꼴 밖의 값
JUNK_KNOWN: list[Any] = [
    None,
    "글",
    {"me": "me-1"},
    {"me": "me-1", "of": [["x"], [1, "감자"], ["x", "무"], ["", "감자"], ["x" * 65, "감자"], 3]},
]


@pytest.fixture(scope="module")
def rules() -> dict[str, Any]:
    return _run(
        _RULES,
        "village dm rules",
        {"rules": "rules/dm.js"},
        codes=CODES,
        fix=[raw for raw, _ in FIX],
        known=JUNK_KNOWN,
    )


@pytest.fixture(scope="module")
def wire() -> dict[str, Any]:
    files = {name: f"{name}.js" for name in ("state", "scenes", "net", "draw")}
    files |= {"dm": "feats/dm.js", "save": "rules/save.js"}
    return _run(_WIRE, "village dm wire", files)


def test_the_limits_follow_the_plan_and_the_hub(rules: dict[str, Any]) -> None:
    """한도는 계획대로이고, 허브와 나눠 쓰는 값(막은 수 · 설정 통)은 허브 값과 같거나 느리다."""
    limits = rules["limits"]
    assert limits["TALKS"] == 8
    assert limits["LINES"] == 40
    assert (limits["WAIT_MS"], limits["TOAST_GAP"], limits["MARK_MS"]) == (6_000, 20_000, 10_000)
    assert (limits["KEEP_MS"], limits["BACK_MS"]) == (600_000, 15_000)
    assert limits["BLOCK_MAX"] == relay.BLOCK_LIMIT
    assert limits["SET_TOKENS"] == relay.SETTING_BURST
    assert limits["SET_REFILL"] >= relay.SETTING_REFILL_SECONDS * 1000
    assert NAME_MAX == 12


def test_a_line_waits_six_seconds_and_a_late_receipt_fixes_it(rules: dict[str, Any]) -> None:
    assert rules["states"] == [
        ["보내는 중"],
        [False, "보내는 중"],
        [True, "전해졌는지 몰라요"],
        [False, "전해졌는지 몰라요"],
        [""],
        ["", ""],
        [False, None],
    ]
    assert rules["fixed"] == ""


@pytest.mark.parametrize("code", CODES)
def test_every_reason_has_its_words(rules: dict[str, Any], code: str | None) -> None:
    """허브 · 통로가 주는 까닭마다 글이 있다 — 물건 뿌리 이름이 와도 글로만 읽는다."""
    key = "null" if code is None else code
    assert rules["reasons"][key] == REASONS.get(key, OTHER)


def test_heard_lines_count_and_tell_once_in_twenty_seconds(rules: dict[str, Any]) -> None:
    """[알림을 띄우나, 그 대화 안 읽은 수, 모두 더한 수] — 보고 있는 대화는 세지 않지만 화면이
    숨은 동안 온 것은 센다."""
    assert rules["heard"] == [
        [True, 1, 1],
        [False, 2, 2],
        [True, 1, 3],
        [True, 3, 4],
        ["open", 0, 1],
        [False, 0, 1],
        [True, 1, 2],
    ]
    assert rules["lines"] == [40, "n20", "n59", 40]


def test_the_talk_under_a_game_board_counts_as_seen(rules: dict[str, Any]) -> None:
    """놀이 판 아래에 펼쳐 둔 상대의 말은 수 · 알림이 없고, 다른 사람의 말은 센다."""
    assert rules["near"] == [False, 0, 1]


def test_eight_talks_keep_the_open_one(rules: dict[str, Any]) -> None:
    assert rules["eight"] == ["p1", "p2", "p4", "p5", "p6", "p7", "p8", "p9"]
    assert rules["empty"] == [["y", 0]]


def test_a_person_who_left_is_read_only_until_back_after_a_restart(rules: dict[str, Any]) -> None:
    """[사람 열쇠, 아이디, 떠난 때] — 서버가 다시 떠 열쇠가 바뀐 사람만 아이디로 잇는다."""
    assert rules["gone"] == {
        "stays": ["old", "감자", None],
        "renamed": ["old", "왕감자", None],
        "left": ["old", "왕감자", 100],
        "held": ["old", "왕감자", 100],
        "back": ["new", "왕감자", None],
        "late": [["old", "감자", 100], ["old", "감자", 100]],
        "other": [["old", "감자", 100], ["old", "감자", 100]],
    }
    assert rules["keep"] == [False, 1, True, 0]
    assert rules["keep_open"] == [False, 1]
    assert rules["twice"] == [["old", 10], ["new", None]]


def test_the_next_owner_of_a_name_never_gets_the_talk(rules: dict[str, Any]) -> None:
    """서버가 그대로면 열쇠가 다른 사람은 늘 남이다 — 떠난 때는 화면이 알아챈 때가 아니라 끊긴
    때이고, 그 사람이 다시 오면 열쇠로 이어진다."""
    assert rules["stranger"] == [
        ["old", "감자", 100],
        ["old", "감자", 100],
        ["old", "감자", 50],
        ["old", "감자", None],
    ]
    assert rules["cut"] == [["new", "감자", None], ["old", "감자", 50]]


def test_the_name_a_blocked_person_left_does_not_block_its_next_owner(
    rules: dict[str, Any],
) -> None:
    assert rules["released"] == [
        False,
        True,
        [None, [["1", "감자"]]],
        [["당근"], [["1", "당근"]]],
        [["감자", "당근"], [["1", "당근"], ["4", "감자"]]],
    ]


def test_the_keys_of_blocked_people_are_kept_for_the_same_hub_only(rules: dict[str, Any]) -> None:
    both = [["1", "당근"], ["4", "감자"]]
    assert rules["stored"] == {
        "raw": {"me": "me-1", "of": both},
        "same": both,
        "freed": both[:1],
        "other": [],
        "junk": [[]] * len(JUNK_KNOWN),
        "empty": None,
    }


def test_blocking_clears_the_unread_count_of_that_person_only(rules: dict[str, Any]) -> None:
    assert rules["unread"] == [1, 0]


def test_the_stored_block_list_is_checked_name_by_name(rules: dict[str, Any]) -> None:
    assert rules["fix"] == [want for _, want in FIX]


def test_a_blocked_person_is_followed_not_the_name_left_behind(rules: dict[str, Any]) -> None:
    """[새 목록(안 바뀌면 null), 아는 막은 사람]."""
    assert rules["follow"] == [
        [None, [["1", "감자"], ["2", "corn"]]],
        [["당근", "Corn"], [["1", "당근"], ["2", "corn"]]],
        [None, [["1", "당근"], ["2", "corn"]]],
    ]
    assert rules["freed"] == [["1", "당근"]]


def test_settings_are_sent_no_faster_than_the_hub_takes(rules: dict[str, Any]) -> None:
    """열 개까지 잇달아, 그 뒤 하나씩 — 지금 누른 것이 먼저 나간다."""
    assert rules["paced"] == {"sent": [10, 0, 1, 1, 1], "first": ["now"]}


def test_a_setting_stays_until_the_hub_answers(rules: dict[str, Any]) -> None:
    assert rules["desk"] == [
        ["a", False],  # 막자마자 풀면 풀기만
        True,  # 너무 빠름 — 줄에 남는다
        None,  # 잠깐 쉰다
        ["a", False],
        None,  # 받음 확인을 받아 걷혔다
        False,  # 이 줄의 번호가 아니다
        ["b", None],
        None,
        ["b", None],  # 6초 무답
        ["b", None],  # 다시 이어짐
        None,  # 끄개 값이면 더 보내지 않는다
    ]


def test_the_first_link_tells_the_hub_everything_once(wire: dict[str, Any]) -> None:
    """들어가기에 실을 값은 이어짐을 듣기 전에 건네고, 게임보다 먼저 들어가 있던 세션에는 받지
    않기 · 막은 아이디를 한 번씩 보낸다. 다시 이어지면 들어가기가 실어 새로 보낼 것이 없다."""
    assert wire["order"][:2] == ["prefs", "conn"]
    assert wire["prefs"] == {"blk": ["감자", "무"], "off": {"dm": True, "play": True}}
    assert wire["first"] == [
        ["set", None, {"dm": True, "play": True}],
        ["blk", None, {"n": "감자", "on": True}],
        ["blk", None, {"n": "무", "on": True}],
    ]
    assert wire["again"] == []


def test_a_blocked_person_is_not_heard_in_public(wire: dict[str, Any]) -> None:
    """서버가 다시 떠(내 열쇠도 바뀜) 처음 보는 열쇠로 와도 거르고, 그 열쇠를 새로 기억한다."""
    assert wire["logged"] == ["옥수수: 들리는 말"]
    assert wire["restarted"] == [[], {"me": "by-me-2", "of": [["by-9", "감자"]]}]


def test_a_renamed_blocked_person_stays_blocked(wire: dict[str, Any]) -> None:
    """새 아이디로 저장 · 들어가기 값 · 허브를 고친다 — 옛 아이디를 푸는 말은 허브가 쥔 그
    사람까지 풀므로 보내지 않는다. 그 사람이 바꾼 것이라 적기는 하되 손댄 것으로 치지 않는다 —
    열어만 둔 화면이 다른 곳에서 이어 한 농장을 이기지 않게."""
    got = wire["renamed"]
    assert got["blk"] == ["왕감자", "무"] == got["prefs"]
    assert got["dirty"] == [True, False]
    assert got["sent"] == [[["blk", "by-9", {"n": "왕감자", "on": True}]]]
    assert got["logged"] == 1


def test_a_save_from_another_window_is_told_to_the_hub(wire: dict[str, Any]) -> None:
    [sent] = wire["loaded"]
    assert sorted(sent) == [
        ["blk", None, {"n": "무", "on": False}],
        ["set", None, {"dm": False, "play": False}],
    ]
    assert wire["still"] == []


def test_the_next_owner_of_a_blocked_name_is_heard_until_chosen(wire: dict[str, Any]) -> None:
    """막은 사람이 놓은 아이디 — 저장한 열쇠로 그 사람만 막고, 새 임자를 골라 막으면 허브에도 그
    사람의 열쇠로 말한다. 목록에는 한 줄이라 풀면 둘 다 푼다."""
    held = [["by-1", "감자"], ["by-4", "감자"]]
    on, off = {"n": "감자", "on": True}, {"n": "감자", "on": False}
    assert wire["opened"] == [[["blk", "by-1", on]]]
    assert wire["next"] == [["감자: 남의 말"], []]
    assert wire["both"] == [[[["blk", "by-4", on]]], ["감자"], held, []]
    freed = [[["blk", "by-1", off]], [["blk", "by-4", off]]]
    assert wire["freed"] == [freed, [], False], "같은 아이디의 말은 앞의 답을 받고 하나씩"


def test_another_window_hands_over_the_keys_of_blocked_people(wire: dict[str, Any]) -> None:
    held = [["by-1", "감자"], ["by-7", "무"]]
    assert wire["window"] == [["무: 무의 새 임자"], held, [False, "by-me-9"]]


def test_a_save_from_another_place_is_fitted_before_the_join(wire: dict[str, Any]) -> None:
    """서버 저장 — 다른 PC 에서 이어 한 판이 들어가기 바로 앞에 온다. 그 들어가기가 새 목록을 싣고,
    허브에는 저쪽에서 푼 사람을 풀고 막은 사람을 막는 말이 간다. 불러온 것은 바뀐 것이 아니다."""
    got = wire["place"]
    assert got["prefs"] == [{"blk": ["무"], "off": {"dm": True, "play": False}}]
    assert (got["idle"], got["loaded"]) == ([False, False], [False, False])
    [sent] = got["sent"]
    assert sorted(sent) == [
        ["blk", "by-1", {"n": "감자", "on": False}],
        ["blk", "by-7", {"n": "무", "on": True}],
        ["set", None, {"dm": True, "play": False}],
    ]
    assert got["logged"] == ["감자: 풀린 말"]


def test_new_keys_after_a_restart_are_not_a_hand(wire: dict[str, Any]) -> None:
    """서버가 다시 뜨면 막은 사람의 열쇠를 새것으로 고쳐 적는다 — 손댄 것으로 치면 열어만 본 PC 가
    다른 PC 의 아직 못 올린 판을 이긴다. 풀기는 손댄 것이다."""
    got = wire["place"]
    assert got["again"] == [True, False]
    assert got["wrote"] == [
        [["무"], {"me": "by-me-6", "of": [["by-17", "무"]]}, False],
        [[], None, True],
    ]


def test_block_and_free_of_one_name_go_out_in_order(wire: dict[str, Any]) -> None:
    """풀기가 뒤에 넣은 막기보다 늦게 닿으면 허브가 그 아이디로 쥔 새 막기까지 푼다."""
    on, off = {"n": "감자", "on": True}, {"n": "감자", "on": False}
    assert wire["turn"] == [[["blk", "by-4", off]], [["blk", "by-1", on]]]


@pytest.mark.parametrize("why", ["off", "old"])
def test_a_hub_without_talks_gets_nothing(wire: dict[str, Any], why: str) -> None:
    """끄개 값 · 옛 허브(`off`)와 옛 바깥 틀(`old`) — 1:1 은 꺼진 채이고, 막은 사람의 공개 말은
    그대로 보이지 않는다."""
    assert wire[why] == {"sent": [], "on": False, "logged": []}
