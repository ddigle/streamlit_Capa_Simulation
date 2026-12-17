# Purpose: 텃밭마을 반려동물 규칙(부호 · 이름 · 저장 · 자라기 · 밥 · 따라가기)을 본다.

"""게임 문서의 반려동물 규칙(`frontend/village/rules/pet.js` — DOM · 캔버스 · 다리 0, 오늘 · 흐른
시간 · 빈 칸은 인자)을 node 에서 그대로 들여 벡터(`tests/fixtures/community/village_pet.json`)와
견준다. 기대값은 정한 꼴을 손으로 적은 것이다.

- **표**: 생김새 · 옷의 차례가 곧 번호다 — 끝에만 덧붙인다. 값은 두지 않는다.
- **이름**: 사람 아이디와 같은 글자 규칙 · 같은 사칭 낱말(허브 `community_rules` 와 바로 견줌),
  길이만 1 ~ 8자.
- **이웃에게 보내는 글**: 첫 글자 넷(개 · 고양이 × 다 자람 · 새끼) 왕복 · 틀린 글자는 그 칸만
  0 · 첫 글자가 틀리면 없음 · 데려온 날과 밥은 싣지 않음. 동작(`pa`)에 모르는 칸이 있으면 안 그린다.
- **저장**: 모르는 칸 · 종류 · 번호 · 뒤 글자가 다시 맞춘 뒤에도 남고, 두 번 맞춰도 같다.
- **자라기 · 밥**: 네 밤은 새끼 · 다섯 밤은 때가 됨 · 걸쇠 · 하루 한 번. 열흘 날마다 먹인 판과 한
  번도 안 먹인 판은 마지막 밥 날(`m`) 말고 모두 같다 — 자랄 때 · 보내는 글 · 걸음 · 자세까지.
- **따라가기**: 합성 지도에서 주인을 걷게 해 막힌 칸을 안 밟는지, 내 화면 · 이웃 화면(0.1초마다) ·
  막 온 화면의 쉬는 자리가 보내는 것 없이 같은지, 같은 칸에서 장면만 바뀌면 새로 놓이는지, 몸만
  돌리면 2초 안에는 안 옮기는지. 쉬는 자리는 주인과 21점 떨어지고, 그 자리가 막히면 14점으로
  붙으며, 사이 칸이 막힌 담 너머에는 서지 않는다.

실제 장면 · 느린 연결에서의 걸음과 그림은 저장소 밖 하네스가 본다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

from capa_simulation.api.community_rules import NAME_MAX, NAME_MIN, RESERVED_WORDS, check_name

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PET_RULES = PROJECT_ROOT / "frontend" / "village" / "rules" / "pet.js"
BASE = PROJECT_ROOT / "frontend" / "village" / "base.js"
VECTORS = Path(__file__).resolve().parent / "fixtures" / "community" / "village_pet.json"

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
  const P = await import(input.urls.pet), V = input.vectors;
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const out = {
    limits: Object.fromEntries(Object.keys(V.limits).map((k) => [k, P[k]])),
    baby_wear: P.BABY_WEAR, reserved: P.RESERVED,
    table: { kinds: P.PKINDS, look: P.PLOOK, wear: P.PWEAR.map((w) => [w.id, w.slot]) },
    wear_names: P.PWEAR.map((w) => w.n), wear_keys: [...new Set(P.PWEAR.flatMap(Object.keys))],
    name: V.name.map((c) => P.petName(c.raw)),
    hub_names: input.names.map((n) => P.petName(n)),
    encode: V.encode.map((c) => P.encPet(c.pet)),
    decode: V.decode.map((c) => P.decPet(c.raw)),
    look: V.look.map((c) => P.petLook(c.p)),
    week: V.week.map(([day]) => [day, P.weekOf(day)]),
    pa: V.pa.map((c) => P.encPa(c.send)), pa_back: V.pa.map((c) => P.decPa(P.encPa(c.send))),
    pa_bad: V.pa_bad.map((c) => P.decPa(c.raw)),
  };
  // 저장 — 한 번 · 두 번, 받은 판을 고치지 않나
  out.fix = V.fix.map((c) => {
    const before = JSON.stringify(c.raw), first = P.fixPet(c.raw, c.own);
    const again = P.fixPet(first, c.own);
    return { got: first, twice: same(first, again), kept: JSON.stringify(c.raw) === before,
      root: Object.getPrototypeOf(first) === Object.prototype };
  });
  // 자라기 — 때가 됐을 때만 걸쇠가 서고, 선 뒤에는 시계가 어디로 가도 그대로다
  out.grow = V.grow.map((c) => {
    const one = { b: c.b, g: c.g, m: 0 };
    const seen = {
      baby: P.isBaby(one), due: P.canGrow(one, c.today), days: P.petDays(one, c.today),
    };
    const grew = P.growPet(one, c.today), after = [P.isBaby(one), P.growPet(one, c.today)];
    return { ...seen, grew, after, back: [P.isBaby(one), P.isBaby({ ...one, b: c.b + 9 })] };
  });
  out.feed = V.feed.map((c) => {
    const one = { n: '콩이', b: 20000, g: 0, m: c.m }, rest = JSON.stringify({ ...one, m: 0 });
    const fed = P.fedToday(one, c.today), gave = P.feedPet(one, c.today);
    return { fed, gave, after: one.m, rest: JSON.stringify({ ...one, m: 0 }) === rest };
  });
  // 데려오기 — 새끼로 온다. 개와 고양이를 바꿨다 되돌려도 앞 동물이 그대로
  {
    const pet = P.newPet(), steps = [];
    const step = (kind, name, today) => {
      steps.push([P.bringPet(pet, kind, name, today), pet.k, P.encPet(pet)]);
    };
    step(0, '운영자', 20000); step(2, '솜', 20000); step(0, ' 콩이 ', 20000);
    Object.assign(pet.a[0], { f: 'BCDBCFD', w: 'BAE', m: 20001 });
    const dog = JSON.stringify(pet.a[0]);
    step(1, '', 20002); step(1, '보리', 20002); pet.out = 0; step(0, '다른이름', 20003);
    out.bring = { start: P.newPet(), steps, dog: JSON.stringify(pet.a[0]) === dog, pet };
    out.bring.same = same(P.fixPet(pet, ['pet_h_ribbon', 'pet_c_cape']), pet);
  }
  return out;
});
"""
)

# 걸음 — 합성 지도(# 막힘) 위에서 주인을 걷게 한다. 주인은 초 80px, 화면은 초 60장
_WALK = (
    _PRELUDE
    + r"""
run(async () => {
  const P = await import(input.urls.pet), { mulberry32 } = await import(input.urls.base);
  const MAP = input.map, W = MAP[0].length, H = MAP.length, dt = 1 / 60, out = {};
  const shut = (tx, ty) => tx < 0 || ty < 0 || tx >= W || ty >= H || MAP[ty][tx] === '#';
  const free = (x, y) => !shut(Math.floor(x / 16), Math.floor((y - 4) / 16));
  const foot = (tx, ty) => ({ x: tx * 16 + 8, y: ty * 16 + 11 });
  const spotOf = (me) => ({ x: Math.round(me.x), y: Math.round(me.y), d: me.d, stand: null });
  const pathTo = (from, to) => {
    const back = new Map([[from[1] * W + from[0], null]]), queue = [from];
    for (const [x, y] of queue) {
      if (x === to[0] && y === to[1]) break;
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const k = (y + dy) * W + x + dx; if (shut(x + dx, y + dy) || back.has(k)) continue;
        back.set(k, [x, y]); queue.push([x + dx, y + dy]);
      }
    }
    if (!back.has(to[1] * W + to[0])) return [];
    const list = []; for (let at = to; at; at = back.get(at[1] * W + at[0])) list.unshift(at);
    return list.slice(1);
  };
  const walk = (me, path) => {
    const g = foot(...path[0]), dx = g.x - me.x, dy = g.y - me.y, d = Math.hypot(dx, dy);
    if (d <= 80 * dt) { Object.assign(me, g); path.shift(); return; }
    me.x += (dx / d) * 80 * dt; me.y += (dy / d) * 80 * dt;
    me.d = Math.abs(dx) > Math.abs(dy) ? (dx < 0 ? 2 : 3) : dy < 0 ? 1 : 0;
  };

  // 아무 데나 걷고 쉬기 — 세 화면(나 · 0.1초마다 받는 이웃 · 막 온 사람)
  {
    const r = mulberry32(5), me = { ...foot(...input.start), d: 0 }, near = { ...spotOf(me) };
    const mine = P.petNew('v', me, spotOf(me), free);
    const theirs = P.petNew('v', near, spotOf(me), free);
    let sent = spotOf(me), mail = [], t = 0, at = 0, path = [], rest = 1, checked = true;
    const got = { walks: 0, rests: 0, blocked: 0, apart: 0, late: 0, far: 0, fast: 0 }, gaps = [];
    while (got.walks < input.walks) {
      t += dt;
      if (path.length) {
        walk(me, path); if (!path.length) { got.walks++; rest = 1 + r() * 6; checked = false; }
      } else if ((rest -= dt) <= 0) {
        const to = [Math.floor(r() * W), Math.floor(r() * H)];
        if (!shut(...to)) path = pathTo([Math.floor(me.x / 16), Math.floor((me.y - 4) / 16)], to);
      }
      P.petStep(mine, 'v', me, spotOf(me), dt, free);
      const gap = Math.hypot(mine.x - me.x, mine.y - me.y);
      if (!free(mine.x, mine.y)) got.blocked++;
      got.fast = Math.max(got.fast, mine.v);
      if (path.length && mine.still < P.STILL) gaps.push(gap);
      if (t - at >= 0.1) { at = t; mail.push([t + 0.12, spotOf(me)]); }
      while (mail.length && mail[0][0] <= t) sent = mail.shift()[1];
      const e = 1 - Math.exp(-dt * 12);
      near.x += (sent.x - near.x) * e; near.y += (sent.y - near.y) * e;
      P.petStep(theirs, 'v', near, sent, dt, free);
      if (!path.length && !checked && mine.still > 4) {
        const late = P.petNew('v', me, spotOf(me), free);
        const off = (p) => Math.hypot(p.x - mine.x, p.y - mine.y) > 0.5;
        checked = true; got.rests++;
        if (off(theirs)) got.apart++; if (off(late)) got.late++; if (gap > 22) got.far++;
      }
    }
    gaps.sort((a, b) => a - b); got.gap = gaps[gaps.length >> 1]; out.roam = got;
  }
  // 손으로 걷기 — 게임의 발 상자(10×6)로 막힌 칸에 바짝 붙어 걷는다. 발 점이 막힌 칸에 1px 넘게
  // 든 프레임 · 걷다 튄 걸음(3px 넘음) · 넉넉히 쉬고도 쉬는 자리에 못 닿은 프레임을 센다
  {
    const r = mulberry32(9), me = { ...foot(...input.start), d: 0 };
    const got = { frames: 0, deep: 0, pops: 0, astray: 0 };
    const box = (x, y) => [-5, 4.99].every((a) => [-2, 3.99].every((b) => free(x + a, y + b)));
    const edge = (x, y) => [[0, 0], [-1, 0], [1, 0], [0, -1], [0, 1]]
      .some(([a, b]) => free(x + a, y + b));
    const p = P.petNew('v', me, spotOf(me), free); let left = 0, vx = 0, vy = 0, calm = 0, was = '';
    for (; got.frames < input.frames; got.frames++) {
      left -= dt;
      if (left <= 0 && (vx || vy)) { vx = vy = 0; left = 0.1 + r() * 5; } else if (left <= 0) {
        const a = Math.floor(r() * 8) * Math.PI / 4; vx = Math.cos(a) * 80; vy = Math.sin(a) * 80;
        me.d = Math.abs(vx) > Math.abs(vy) ? (vx < 0 ? 2 : 3) : vy < 0 ? 1 : 0;
        left = 0.1 + r() * 1.5;
      }
      if (box(me.x + vx * dt, me.y)) me.x += vx * dt;
      if (box(me.x, me.y + vy * dt)) me.y += vy * dt;
      const x = p.x, y = p.y; P.petStep(p, 'v', me, spotOf(me), dt, free);
      if (!edge(p.x, p.y)) got.deep++; if (Math.hypot(p.x - x, p.y - y) > 3) got.pops++;
      const t = JSON.stringify(spotOf(me)); calm = t === was ? calm + dt : 0; was = t;
      if (calm > 3.5 && Math.hypot(p.x - p.spot[0], p.y - p.spot[1]) > 0.5) got.astray++;
    }
    out.hand = got;
  }

  const open = () => true, rest = (p, sc, t, seconds, ok = open) => {
    for (let k = 0; k < Math.round(seconds / dt); k++) P.petStep(p, sc, t, t, dt, ok);
    return [p.x, p.y];
  };
  // 자리에 앉기 — 의자(막힌 칸 5, 5) 뒤(5, 4)에 섰던 주인이 건너 앉으면 동물은 의자를 지나지 않고
  // 일어설 칸(5, 6)에 놓인다. 앞에서 앉으면 걸어서 온다
  {
    const ok = (x, y) => !(Math.floor(x / 16) === 5 && Math.floor((y - 4) / 16) === 5);
    const sit = { x: 88, y: 90, d: 0, stand: [5, 6] };
    out.sit = [[5, 4], [5, 6], [6, 5]].map(([tx, ty]) => {
      const t = { ...foot(tx, ty), d: 1, stand: null }, p = P.petNew('v', t, t, ok);
      rest(p, 'v', t, 1, ok); let bad = 0, leap = 0;
      for (let k = 0; k < 300; k++) {
        const x = p.x, y = p.y; P.petStep(p, 'v', sit, sit, dt, ok); if (!ok(p.x, p.y)) bad++;
        if (Math.hypot(p.x - x, p.y - y) > 3) leap++;
      }
      return { bad, leap, at: [p.x, p.y], pose: P.petPose(p, true) };
    });
  }
  // 모서리 — 막힌 칸(6, 7)의 아래 변을 스치는 곁. 튀지 않고 주인 발치를 거쳐 서고, 거기서 주인이
  // 그 칸에 건너 앉으면 질러가지 않고 일어설 칸에 놓인다
  {
    const ok = (x, y) => !(Math.floor(x / 16) === 6 && Math.floor((y - 4) / 16) === 7);
    const t = { x: 91, y: 131, d: 0, stand: null }, p = P.petNew('v', t, t, ok);
    const legs = [{ ...t, d: 2 }, { x: 104, y: 122, d: 0, stand: [6, 6] }].map((to) => {
      let deep = 0, leap = 0;
      for (let k = 0; k < 300; k++) {
        const x = p.x, y = p.y; P.petStep(p, 'v', to, to, dt, ok);
        if (!ok(p.x, p.y) && !ok(p.x, p.y + 1)) deep++;
        if (Math.hypot(p.x - x, p.y - y) > 3) leap++;
      }
      return { deep, leap, at: [p.x, p.y] };
    });
    out.corner = { blocked: !ok(105, 131), legs };
  }
  // 주인이 아주 빨라도(초 300px) 동물은 VMAX 로만 따르고 발자국은 예순넷까지만 든다
  {
    const o = { ...foot(5, 7), d: 3 }, p = P.petNew('v', o, spotOf(o), open); let v = 0, marks = 0;
    for (let k = 0; k < 300; k++) {
      o.x += 5; P.petStep(p, 'v', o, spotOf(o), dt, open);
      v = Math.max(v, p.v); marks = Math.max(marks, p.pts.length);
    }
    out.run = { v, marks };
  }
  // 같은 칸에서 장면만 바뀜 — 앞 장면의 발자국이 남지 않고 곁에 바로 선다
  {
    const a = { ...foot(5, 7), d: 1, stand: null }, p = P.petNew('f:me', a, a, open);
    for (let k = 1; k <= 60; k++) {
      const up = { ...a, y: a.y - k }; P.petStep(p, 'f:me', up, up, dt, open);
    }
    const here = { ...a, y: a.y - 60, d: 2 }, trail = p.pts.length, before = [p.x, p.y];
    P.petStep(p, 'h:me', here, here, dt, open);
    out.scene = { trail, left: p.pts.length, at: [p.x - here.x, p.y - here.y], sc: p.sc, before };
    P.petStep(p, 'h:me', here, here, dt, open); out.scene.pose = P.petPose(p, false);
    // 같은 장면에서 크게 뛰면(97px) 새로 놓이고, 96px 까지는 걸어서 따라간다
    out.scene.jump = [96, 97].map((far) => {
      const q = P.petNew('f:me', a, a, open), to = { ...a, x: a.x + far, d: 2 };
      P.petStep(q, 'f:me', to, to, dt, open); return q.x - to.x === 21;
    });
  }
  // 몸만 돌림 — 2초 안에 또 돌리면 안 옮기고, 2초 그대로면 옮긴다
  {
    const t = { ...foot(5, 7), d: 0, stand: null }, p = P.petNew('v', t, t, open);
    const at = rest(p, 'v', t, 5); let moved = 0;
    for (let k = 0; k < 12; k++) {
      const a = rest(p, 'v', { ...t, d: (k + 1) % 4 }, 0.5);
      if (a[0] !== at[0] || a[1] !== at[1]) moved++;
    }
    const left = { ...t, d: 3 }; out.turn = { moved, before: rest(p, 'v', left, 1.9), from: at };
    out.turn.after = rest(p, 'v', left, 2); out.turn.want = P.restSpot(left, open);
  }
  // 쉬는 자리의 차례 — 방향마다 첫 곁 · 그 곁이 막히면 다음 · 다 막히면 같은 칸 안
  {
    const t = (d) => ({ ...foot(5, 7), d, stand: null }), rel = (o, ok) => {
      const [x, y] = P.restSpot(o, ok); return [x - o.x, y - o.y];
    };
    const [ax, ay] = P.restSpot(t(0), () => false), seat = { ...t(0), stand: [6, 8] };
    out.spot = {
      open: [0, 1, 2, 3].map((d) => rel(t(d), open)),
      walled: [0, 1, 2, 3].map((d) => rel(t(d), (x) => x <= t(d).x)),
      alone: [0, 1, 2, 3].map((d) => rel(t(d), () => false)),
      inside: Math.floor(ax / 16) === 5 && Math.floor((ay - 4) / 16) === 7,
      // 자리에 앉은 주인 — 일어설 칸, 막히면 그 곁
      seat: P.restSpot(seat, open), seat_next: P.restSpot(seat, (x) => x !== 104),
    };
    // 칸 끝(왼쪽에서 12점)에 선 주인 — 21 은 두 칸 옆이다. 바로 옆 칸(6)이 막혔을 때 · 그다음
    // 칸(7)이 막혔을 때
    const edge = (d) => ({ x: 92, y: 123, d, stand: null });
    const wall = (tx) => (x) => Math.floor(x / 16) !== tx;
    out.spot.edge = [6, 7].map((tx) => [0, 2].map((d) => rel(edge(d), wall(tx))));
    // 쉬는 동안 곁이 비면 막 온 화면과 같은 자리로 돌아온다
    let blocked = true; const ok = (x) => !(blocked && x > 98), o = t(0);
    const p = P.petNew('v', o, o, ok);
    const a = rest(p, 'v', o, 3, ok); blocked = false;
    out.spot.reopened = [a, rest(p, 'v', o, 3, ok), P.restSpot(o, open)];
  }
  // 자세 — 걷는 중 · 선 채 3초 · 앉음 · 40초 뒤 잠. 주인이 앉아 있으면 바로 앉는다
  {
    const o = { ...foot(5, 7), d: 3, stand: null }, p = P.petNew('v', o, o, open), seen = [];
    for (let k = 0; k < 60; k++) { o.x += 80 * dt; P.petStep(p, 'v', o, spotOf(o), dt, open); }
    seen.push(P.petPose(p, false)); const t = spotOf(o);
    for (const s of [2, 2, 35, 3]) {
      for (let k = 0; k < Math.round(s / dt); k++) P.petStep(p, 'v', o, t, dt, open);
      seen.push([P.petPose(p, false), P.petPose(p, true)]);
    }
    out.pose = seen;
  }
  // 열흘 날마다 먹인 판과 한 번도 안 먹인 판 — 걸음 상태에 그 동물을 붙여 함께 돌린다
  {
    const live = (feeds) => {
      const pet = P.newPet(), log = []; P.bringPet(pet, 0, '콩이', 20000);
      const one = pet.a[0]; one.w = 'BAE';
      const o = { ...foot(5, 7), d: 3 };
      const p = Object.assign(P.petNew('v', o, spotOf(o), open), { one });
      for (let day = 20000; day < 20010; day++) {
        const fed = feeds ? [P.feedPet(one, day), P.fedToday(one, day)] : [true, true];
        log.push(fed, P.canGrow(one, day), P.growPet(one, day), P.isBaby(one), P.petDays(one, day));
        log.push(P.encPet(pet), P.petLook({ kind: 0, baby: P.isBaby(one), ...one }));
        for (let k = 0; k < 240; k++) {
          if (k < 60) o.x += 80 * dt; P.petStep(p, 'v', o, spotOf(o), dt, open);
          if (k % 20 === 0) log.push([p.x, p.y, p.v, P.petPose(p, false)]);
        }
      }
      return { log: JSON.stringify(log), pet, codes: log.filter((x) => typeof x === 'string') };
    };
    const fed = live(true), not = live(false), { m: a, ...x } = fed.pet.a[0];
    const { m: b, ...y } = not.pet.a[0];
    out.fed = {
      same: fed.log === not.log, rest: JSON.stringify(x) === JSON.stringify(y), m: [a, b],
      grown: fed.codes.map((s) => s[0]).join(''),
    };
  }
  return out;
});
"""
)

# 방 · 한 칸 문 · 한 칸 골목 · 드문 나무(막힌 칸은 #)
_MAP = [
    "########################",
    "#......#.......#.......#",
    "#......#.......#.##.##.#",
    "#..##..........#.......#",
    "#......#.......#.##.##.#",
    "#......#...............#",
    "####.#####.#####.###.###",
    "#......#.......#.......#",
    "#.#..#.#.#####.#..#....#",
    "#......#.#...#.#.....#.#",
    "#..#.....#.#.#......#..#",
    "#......#.#...#.#.......#",
    "#.#..#.#.##.##.#..#..#.#",
    "#......#.......#.......#",
    "########################",
]


def _load() -> dict[str, Any]:
    data = json.loads(VECTORS.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


PET = _load()
URLS = {"pet": PET_RULES.as_uri(), "base": BASE.as_uri()}
# 허브와 견줄 이름 — 허브가 받는 길이(2 ~ 12자) 안에서 받나 · 안 받나와 다듬은 글이 같아야 한다
HUB_NAMES = [
    "콩이",
    " 콩이\t",
    "Bori_1",
    "a-b",
    "콩 이",
    "콩!",
    "ㅋㅋ",
    "漢字",
    "ｂｏｒｉ",
    "Ünal",
    "콩‍이",
    "café",
    "콩이",
    "운영자",
    "내운영",
    "관리자",
    "시스템1",
    "ADMIN",
    "xSystem",
    "개발자님",
    "Develope",
    "__",
    "--",
    "12345678",
]


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    payload = {"urls": URLS, "vectors": PET, "names": HUB_NAMES}
    result = run_js_json(_RULES, what="텃밭마을 반려동물 규칙", stdin=json.dumps(payload))
    assert isinstance(result, dict)
    return result


@pytest.fixture(scope="module")
def walked() -> dict[str, Any]:
    payload = {"urls": URLS, "map": _MAP, "start": [2, 2], "walks": 150, "frames": 90000}
    result = run_js_json(_WALK, what="텃밭마을 반려동물 따라가기", stdin=json.dumps(payload))
    assert isinstance(result, dict)
    return result


def _wrong(name: str, got: list[Any]) -> str:
    cases = PET[name]
    assert len(got) == len(cases)
    return "\n".join(
        f"{case['why']}\n  기대 {case['want']!r}\n  나온 값 {value!r}"
        for case, value in zip(cases, got, strict=True)
        if value != case["want"]
    )


def test_the_table_order_is_pinned(ran: dict[str, Any]) -> None:
    """표의 차례가 곧 부호다 — 끝에 덧붙일 때만 이 표를 함께 늘린다. 값은 벌이 표가 쥔다."""
    assert ran["limits"] == PET["limits"] and ran["baby_wear"] == PET["baby_wear"]
    assert ran["table"] == PET["table"]
    assert list(ran["table"]["look"]) == ["fur", "pat", "patc", "ear", "tail", "eye", "face"]
    names = ran["wear_names"]
    assert all(names) and len(names) == len(set(names)) == 12
    assert ran["wear_keys"] == ["id", "slot", "n"]


def test_pet_names_follow_the_hub(ran: dict[str, Any]) -> None:
    """사칭 낱말 목록이 허브와 같고, 허브가 받는 길이에서는 같은 이름을 받고 거른다."""
    assert not (wrong := _wrong("name", ran["name"])), wrong
    assert tuple(ran["reserved"]) == RESERVED_WORDS
    limit = PET["limits"]["PET_NAME_MAX"]
    assert NAME_MIN <= limit <= NAME_MAX
    hub = [check_name(name).name or "" for name in HUB_NAMES]
    assert all(len(name) <= limit for name in hub)
    assert ran["hub_names"] == hub
    assert "" in hub and "콩이" in hub


def test_the_pet_code_goes_out_and_comes_back(ran: dict[str, Any]) -> None:
    assert not (wrong := _wrong("encode", ran["encode"])), wrong
    assert not (wrong := _wrong("decode", ran["decode"])), wrong
    assert {code[0] for code in ran["encode"] if code} == set("ABCD")
    # 게임 셈(ASCII 밖 글자 6바이트)으로 가장 큰 꼴이 예산(칸 하나 68바이트) 안이다
    longest = max(len(json.dumps({"pt": code}, separators=(",", ":"))) for code in ran["encode"])
    assert longest - 1 == 68


def test_the_picture_gets_named_numbers(ran: dict[str, Any]) -> None:
    """새끼는 모자 · 목만 보인다 — 옷은 글에 실린 채 그릴 때만 0 이다."""
    assert not (wrong := _wrong("look", ran["look"])), wrong


def test_unknown_parts_survive_the_save_check(ran: dict[str, Any]) -> None:
    assert not (wrong := _wrong("fix", [row["got"] for row in ran["fix"]])), wrong
    assert [row for row in ran["fix"] if not (row["twice"] and row["kept"] and row["root"])] == []


def test_a_pet_comes_as_a_baby_and_waits_while_the_other_is_out(ran: dict[str, Any]) -> None:
    bring = ran["bring"]
    assert bring["start"] == {"k": -1, "out": 1, "hi": 0, "a": [None, None]}
    assert bring["steps"] == [
        [False, -1, ""],  # 사칭 이름
        [False, -1, ""],  # 모르는 종류
        [True, 0, "CAAAAAAAAAA:콩이"],
        [False, 0, "CBCDBCFDBAE:콩이"],  # 처음 데려오는 고양이에 이름이 없음
        [True, 1, "DAAAAAAAAAA:보리"],
        [True, 0, ""],  # 숨긴 채 바꿈 — 숨긴 그대로
    ]
    assert bring["dog"] and bring["same"]
    assert [one["b"] for one in bring["pet"]["a"]] == [20000, 20002]


def test_a_pet_grows_after_five_nights(ran: dict[str, Any]) -> None:
    """네 밤은 새끼, 다섯 밤은 때가 됨. 걸쇠가 서면 시계 · 날이 어떻게 되어도 다 자란 모습이다."""
    for case, got in zip(PET["grow"], ran["grow"], strict=True):
        why = case["why"]
        assert all(got[key] == case[key] for key in ("baby", "due", "days")), why
        assert got["grew"] is case["due"], why
        still_baby = case["baby"] and not case["due"]
        assert got["after"] == [still_baby, False], why
        assert case["b"] == 0 or got["back"] == [still_baby, still_baby], why


def test_food_is_once_a_day_and_leaves_only_its_date(ran: dict[str, Any]) -> None:
    for case, got in zip(PET["feed"], ran["feed"], strict=True):
        want = {"fed": case["fed"], "gave": case["gave"], "after": case["after"], "rest": True}
        assert got == want, case["why"]


def test_days_are_told_by_their_weekday(ran: dict[str, Any]) -> None:
    assert ran["week"] == PET["week"]


def test_a_pet_act_with_an_unknown_part_is_dropped(ran: dict[str, Any]) -> None:
    assert not (wrong := _wrong("pa", ran["pa"])), wrong
    assert ran["pa_back"] == ran["pa"]
    assert [
        case["why"]
        for case, got in zip(PET["pa_bad"], ran["pa_bad"], strict=True)
        if got is not None
    ] == []


def test_the_pet_never_steps_on_a_blocked_cell(walked: dict[str, Any]) -> None:
    """칸을 따라 걷는 주인 뒤에서는 막힌 칸에 발을 안 들이고, 손으로 벽에 바짝 붙어 걸어도 1px 넘게
    파고들거나 튀지 않고 쉬는 자리에 닿는다."""
    roam = walked["roam"]
    assert roam["walks"] == 150 and roam["rests"] > 50
    assert roam["blocked"] == 0
    assert roam["fast"] <= PET["limits"]["VMAX"] + 1e-6
    assert PET["limits"]["LEASH"] + 4 <= roam["gap"] <= 26
    assert walked["hand"] == {"frames": 90000, "deep": 0, "pops": 0, "astray": 0}


def test_the_pet_goes_around_the_chair_or_is_put_down(walked: dict[str, Any]) -> None:
    behind, front, side = walked["sit"]
    spot = {"at": [88, 107], "pose": "sit", "bad": 0}
    assert behind == {**spot, "leap": 1}
    assert front == {**spot, "leap": 0}
    assert side == {**spot, "leap": 0}


def test_a_grazed_corner_does_not_stop_or_throw_the_pet(walked: dict[str, Any]) -> None:
    corner = walked["corner"]
    assert corner["blocked"]
    assert corner["legs"] == [
        {"deep": 0, "leap": 0, "at": [112, 132]},
        {"deep": 0, "leap": 1, "at": [104, 107]},
    ]


def test_a_fast_owner_leaves_the_pet_behind(walked: dict[str, Any]) -> None:
    assert walked["run"]["marks"] == 64
    assert abs(walked["run"]["v"] - PET["limits"]["VMAX"]) < 1e-6


def test_every_screen_rests_the_pet_at_the_same_spot(walked: dict[str, Any]) -> None:
    """보내는 것은 주인의 자리뿐인데 이웃 화면과 막 온 화면의 쉬는 자리가 내 화면과 같다."""
    roam = walked["roam"]
    assert [roam["apart"], roam["late"], roam["far"]] == [0, 0, 0]


def test_a_new_scene_puts_the_pet_down_again(walked: dict[str, Any]) -> None:
    """거리로는 못 가른다 — 농장의 집 문 앞과 집 안 첫 칸이 같은 칸이다."""
    scene = walked["scene"]
    assert scene["trail"] > 5 and scene["before"][1] > 78
    assert (scene["sc"], scene["left"], scene["at"], scene["pose"]) == ("h:me", 0, [21, 1], "sit")
    assert scene["jump"] == [False, True]


def test_turning_on_the_spot_does_not_move_the_pet(walked: dict[str, Any]) -> None:
    turn = walked["turn"]
    assert turn["moved"] == 0 and turn["before"] == turn["from"]
    assert turn["after"] == turn["want"] != turn["from"]


def test_the_rest_spot_order(walked: dict[str, Any]) -> None:
    spot = walked["spot"]
    assert spot["open"] == [[21, 0], [21, 0], [21, 1], [-21, 1]]
    assert spot["walled"] == [[-21, 0], [-21, 0], [0, 9], [-21, 1]]
    beside, beyond = spot["edge"]
    assert beside == [[-21, 0], [0, 9]], "사이 칸이 막혔으면 그 너머에 서지 않는다"
    assert beyond == [[-21, 0], [14, 1]], "두 칸 옆만 막혔으면 붙어 선다"
    assert spot["alone"] == [[-5, 0]] * 4 and spot["inside"] is True
    assert spot["seat"] == [104, 139] and spot["seat_next"] == [120, 139]
    blocked, reopened, fresh = spot["reopened"]
    assert blocked != fresh and reopened == fresh


def test_the_pet_walks_stands_sits_and_sleeps(walked: dict[str, Any]) -> None:
    assert walked["pose"] == [
        "walk",
        ["stand", "sit"],
        ["sit", "sit"],
        ["sit", "sit"],
        ["lie", "lie"],
    ]


def test_feeding_changes_nothing_but_the_last_day(walked: dict[str, Any]) -> None:
    """열흘 날마다 먹인 판과 한 번도 안 먹인 판 — 자랄 때 · 보내는 글 · 걸음 · 자세가 같다."""
    fed = walked["fed"]
    assert fed["m"] == [20009, 0]
    assert fed["same"] is True and fed["rest"] is True
    assert fed["grown"] == "CCCCCAAAAA"
