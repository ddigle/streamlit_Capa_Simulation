# Purpose: 텃밭마을 가게 「넓히기」 — 농장 · 집을 한 단계씩 사서 바로 커지고, 선 사람 · 앉은 사람 · 꾸미는 사람이 갇히지 않고, 돈 · 창 · 누름이 엇갈려도 두 번 커지지 않음을 본다.
# ruff: noqa: E501

"""가게(`frontend/village/feats/shop.js`)의 「넓히기」 갈래를 가짜 DOM 위의 실제 게임 문서로 써 본다.
장면은 실제로 짓고(`scenes.js`), 목장(`feats/ranch.js`) · 농장 꾸미기(`feats/deco_farm.js`)도 입구처럼 건다.

- **칸**: 농장 · 집마다 살 단계 · 값 · 크기, 농장이면 창고로 갈 꾸밈 수(`stageLoss`). 다 넓혔으면 꺼진 단추.
- **사기**: 두 번 눌러 사면 값만큼 빠지고 그 자리에서 커진다 — 밭의 심은 것은 제 칸에, 못 서게 된 꾸밈은 창고로,
  저장은 옛 몫 · 넓힌 몫으로 나뉘어 바로 적히고, 다시 열어도 같은 밭이다. 이웃에게 갈 칸(`fz · fx · hz`)도 곧 바뀐다.
- **엇갈림**: 모자란 돈 · 밀린 창 · 그사이 들어온 다른 창의 판 · 단계가 바뀐 뒤의 옛 칸 · 잇달아 누름에서 돈만
  빠지거나 두 번 커지지 않는다.
- **갇히지 않음**: 내 농장 · 집의 어느 칸에 서서 사도(우리가 있든 없든) 막히지 않은 칸에 서고 출구까지 걸어갈 수
  있다. 앉은 의자가 창고로 가면 일어서고, 꾸미기 판을 펴고 들고 있어도, 다른 창에서 넓힌 판이 들어와도 그렇다.
- **문**(`rules/open.js` 의 `stage`): 닫으면 갈래가 없고, 1 이면 1단계까지만 판다. 이미 넓힌 판은 그대로 읽힌다.

400 폭 카메라 · 집 바깥 그림 · 이웃 화면 · 앞 판 이웃은 저장소 밖 하네스(`wide_buy.py`)가 진짜 브라우저로 본다.
"""

from __future__ import annotations

import json
import re
import shutil
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_open import DOM_JS, GAME_DIR

FILES = {
    "state": "state.js",
    "scenes": "scenes.js",
    "input": "input.js",
    "sit": "feats/sit.js",
    "deco": "feats/deco.js",
    "decoF": "feats/deco_farm.js",
    "ranch": "feats/ranch.js",
    "people": "art/people.js",
    "base": "base.js",
    "farm": "rules/farm.js",
    "house": "rules/house.js",
    "decor": "rules/decor.js",
    "wide": "rules/wide.js",
    "stages": "rules/stages.js",
}

# 입구처럼 세운 게임 — 장면 셋을 짓고 가게 · 목장 · 농장 꾸미기를 건다. 판은 게임 안 꼴(한 밭 · 한 집)로 지어 저장 꼴로 나눴다 다시 읽는다
_WORLD = (
    DOM_JS
    + r"""
globalThis.requestAnimationFrame = () => 0;
for (const id of ['veil', 'stage', 'deco', 'play', 'side', 'where']) put(id);
async function world(root) {
  const g = await game(root), M = {};
  for (const [k, p] of Object.entries(input.files)) M[k] = await import(root + p);
  const { S, SC, UI } = M.state; g.SC = SC; S.sid = 'me';
  UI.where = UI.sys = UI.deco = () => {};
  M.people.buildPeople(); SC.v = M.scenes.buildVillage(); SC.f = M.scenes.buildFarm(); SC.h = M.scenes.buildHouse(); S.scene = SC.v;
  g.Shop.shopInit(); M.ranch.ranchInit(); M.decoF.decoFarmInit();
  const day = M.base.dayNow();
  // 단계 zf 의 밭(줄마다 무 · 딸기 · 해바라기 — 옛 12×7 의 끝 칸까지 심음) · 단계 zh 의 집(처음 가구)
  const form = (zf = 0, zh = 0, more = {}) => {
    const F = M.farm.fieldOf(zf), t = new Array(F.w * F.h).fill(0);
    for (let y = 0; y < F.h; y++) for (let x = 0; x < F.w; x++) if ((x + y) % 3 === 0) t[y * F.w + x] = M.farm.mkTile(1, 0, y % 3, 1);
    return { v: 2, look: '01234', coins: 20000, seeds: [1, 1, 1], crops: [0, 0, 0], inv: {}, tiles: {},
      farm: { day, z: zf, t }, house: { z: zh, w: 0, f: 0, items: M.house.defaultHouse().items }, ...more };
  };
  // 판을 연다 — 저장 꼴로 나눠 다시 읽고(입구와 같은 길), 켤 때처럼 꾸밈을 맞추고 한 번 적는다
  g.load = (sv) => {
    S.save = M.wide.joinSave(g.Save.fixSave(JSON.parse(JSON.stringify(M.wide.splitSave(sv)))), day); S.saveGen = 0; S.floats = []; shelf.clear();
    M.decoF.settleMine(); g.Draw.encSave(); g.Draw.markDirty(); g.Draw.writeSave(); document.querySelector('#toasts').textContent = '';
    S.deco.on = false; S.deco.hold = null; g.status = 'live'; if (S.scene !== SC.v) M.scenes.restage();
  };
  // 꾸밈 — 물건 [id, x, y] · 칸 꾸밈 [id, x, y]
  g.deco = (items, tiles = []) => M.decor.writeDeco({ items: items.map(([t, x, y]) => ({ t, x, y, r: 0 })),
    tiles: tiles.map(([id, x, y]) => [M.decor.FTILE_BY[id].i, x, y]), more: {} });
  const goods = () => win.querySelectorAll('.good');
  g.cell = (k) => goods()[k === 'farm' ? 0 : 1];
  g.say = (k) => { const c = g.cell(k); const b = c.querySelector('button');
    return [c.childNodes[1].childNodes[0].textContent, c.childNodes[1].childNodes.filter((n) => n.tag === 'span').map((n) => n.textContent.replace(/\u00a0/g, ' ')), b.textContent, b.disabled]; };
  g.pic = (k) => { const c = g.cell(k).childNodes[0]; return [c.width, c.height]; };
  g.press = (k, n = 2) => { for (let i = 0; i < n; i++) g.cell(k).querySelector('button').click(); };
  g.rest = () => pass(1100);
  g.held = () => [S.save.farm.z || 0, S.save.house.z || 0, S.save.coins];
  g.toasts = toasts;
  g.stand = (x, y) => Object.assign(S.me, { x: x * 16 + 8, y: y * 16 + 11, po: 0, seat: null, path: null, pending: null });
  g.tile = () => M.scenes.meTile();
  // 막히지 않은 칸에 서서 출구(농장은 마을로 가는 칸, 집은 문 앞)까지 걸어갈 수 있나
  g.free = () => { const [x, y] = g.tile(), sc = S.scene, home = sc === SC.h;
    const [gx, gy] = home ? M.house.doorFront(sc.z || 0)[0] : M.stages.FARM_WAYS.fromVillage;
    return !M.scenes.blocked(x, y) && (x === gx && y === gy || !!M.scenes.findPath(sc, x, y, gx, gy, M.scenes.blocked)); };
  return Object.assign(g, { M, form, S, SC, UI });
}
"""
)

# 가게 칸 · 사기 · 엇갈림
_SHELF = (
    _WORLD
    + r"""
run(async () => {
  const g = await world(input.root), { S, SC, UI, M } = g, out = {};
  // 1단계에서 밭이 되는 자리(25, 10) · (25, 12) 에 화분과 돌길, 그대로 설 자리(3, 12)에 화분 하나
  const lose = [['planter', 25, 10]], keep = [['planter', 3, 12]], stone = [['stone', 25, 12]];
  { const sv = g.form(0, 0, { coins: 30000 }); sv.farm.deco = g.deco([...lose, ...keep], stone); g.load(sv); }
  const before = { deco: JSON.parse(JSON.stringify(S.save.farm.deco)), t: [...S.save.farm.t] };
  UI.shop(); out.tabs = texts('.tabs button');
  UI.shop('wide');
  out.open = { farm: g.say('farm'), house: g.say('house'), pics: [g.pic('farm'), g.pic('house')], heads: texts('h3'), loss: M.decoF.stageLoss(1) };

  // 농장 0 → 1 — 첫 누름은 「한 번 더 누르기」, 둘째에 산다
  g.cell('farm').querySelector('button').focus(); g.press('farm', 1); const armed = [g.say('farm')[2], g.held()];
  g.press('farm', 1);
  const F0 = M.farm.fieldOf(0), F1 = M.farm.fieldOf(1), t = S.save.farm.t;
  let same = 0, moved = 0, fresh = 0;
  for (let y = 0; y < F1.h; y++) for (let x = 0; x < F1.w; x++) {
    const v = t[y * F1.w + x]; if (x < F0.w && y < F0.h) (v === before.t[y * F0.w + x] ? same++ : moved++); else if (v === 0) fresh++;
  }
  const d = M.decor.readDeco(S.save.farm.deco), disk = g.disk(), back = M.wide.joinSave(g.Save.fixSave(disk), M.base.dayNow());
  out.farm = { armed, held: g.held(), len: t.length, same, moved, fresh, toasts: g.toasts(), scene: S.scene === SC.v,
    items: d.items.map((it) => [it.t, it.x, it.y]), tiles: d.tiles.map(([n, x, y]) => [M.decor.FTILE[n].id, x, y]), inv: S.save.inv, kept: S.save.tiles,
    disk: [disk.coins, disk.farm.z, disk.farm.t.length, disk.wide && disk.wide.farm && disk.wide.farm.t.length, disk.inv, disk.tiles],
    reopen: JSON.stringify(back.farm.t) === JSON.stringify(t), sent: [S.farmEnc.length, S.wideEnc.fz, (S.wideEnc.fx || '').length],
    seen: (() => { const r = M.wide.readFarm({ fa: S.farmEnc, ...S.wideEnc }); return [r.z, JSON.stringify(r.t) === JSON.stringify(t)]; })(),
    after: g.say('farm'), focus: document.activeElement === g.cell('farm').querySelector('button'), dirty: S.dirty };

  // 집 0 → 1 — 가구 그대로, 이웃 칸 hz
  g.rest(); const items = JSON.stringify(S.save.house.items); g.press('house');
  out.house = { held: g.held(), items: JSON.stringify(S.save.house.items) === items, disk: g.disk().house.z, hz: S.wideEnc.hz, after: g.say('house'), toasts: g.toasts().slice(-1) };
  // 둘 다 2단계까지 — 다 넓히면 꺼진 단추
  g.rest(); g.press('farm'); g.rest(); g.press('house');
  out.top = { held: g.held(), farm: g.say('farm'), house: g.say('house'), pics: [g.pic('farm'), g.pic('house')] };
  g.press('farm'); g.press('house'); out.top.again = g.held();

  // 잇달아 누름 — 네 번 · 여섯 번 빨리 눌러도 한 단계, 잠깐 뒤 두 번이면 다음 단계
  g.load(g.form()); UI.shop('wide'); g.rest();
  const quick = []; for (const n of [3, 4, 6]) { g.load(g.form()); UI.shop('wide'); g.rest(); g.press('farm', n); quick.push([n, g.held(), S.save.farm.t.length]); }
  g.press('farm', 2); const soon = g.held(); g.rest(); g.press('farm', 2);
  out.quick = { quick, soon, later: [g.held(), S.save.farm.t.length, g.say('farm')] };

  // 모자란 돈 — 단추가 꺼지고, 칸을 지은 뒤 돈이 줄었으면 「돈이 모자라요」 로 안 산다
  g.load(g.form(0, 0, { coins: 3999 })); UI.shop('wide'); g.rest();
  out.poor = { farm: g.say('farm'), house: g.say('house') }; g.press('farm'); out.poor.held = g.held();
  g.load(g.form(0, 0, { coins: 5000 })); UI.shop('wide'); g.rest(); S.save.coins = 100; g.press('farm');
  out.poor.race = [g.held(), S.save.farm.t.length, g.toasts(), g.disk().coins];

  // 밀린 창 — 안 사고 적지도 않는다
  g.load(g.form()); UI.shop('wide'); g.rest(); g.status = 'moved'; const card = g.say('farm')[0]; g.press('farm');
  out.moved = [card, g.held(), S.save.farm.t.length, g.disk().coins, g.disk().farm.z]; g.status = 'live';

  // 다른 창이 먼저 넓혀 적어 둠 — 그 판을 받고(돈 · 단계 모두 그 창의 것) 이 창은 산 것이 없다
  g.load(g.form()); UI.shop('wide'); g.rest();
  { const other = M.wide.splitSave(M.wide.joinSave(g.Save.fixSave(M.wide.splitSave({ ...g.form(1), coins: 16000 })), M.base.dayNow()));
    shelf.set(g.at, g.Save.saveText(other, S.saveGen + 1)); g.press('farm');
    out.other = [g.held(), S.save.farm.t.length, UI.modalOpen(), g.disk().coins, g.disk().farm.z]; }

  // 옛 칸 — 칸을 지은 뒤 단계가 바뀌었으면 그 칸의 단추는 아무것도 안 산다(잘못 넓혀 밭이 틀어지지 않게)
  g.load(g.form()); UI.shop('wide'); g.rest(); const old = g.cell('farm').querySelector('button');
  S.save = M.wide.joinSave(g.Save.fixSave(M.wide.splitSave(g.form(1))), M.base.dayNow()); old.click(); old.click();
  out.stale = [g.held(), S.save.farm.t.length, g.say('farm')[0]];
  return out;
});
"""
)


# 서 있던 자리 · 앉은 자리 · 꾸미는 손 — 내 농장 · 집 안에서 넓힌다(가게 창은 곳을 가리지 않고 열리고, 다른 창이 넓힌 판도 같은 길로 받는다)
_PLACES = (
    _WORLD
    + r"""
run(async () => {
  const g = await world(input.root), { S, SC, UI, M } = g, out = {};
  const herd = { day: M.base.dayNow(), feed: 20, list: [[0, 12, 0, 0], [1, 24, 0, 0]], goods: [0, 0, 0] };
  const enterFarm = () => M.scenes.enter('f:me', ...M.stages.FARM_WAYS.fromVillage, 3, true);
  const enterHouse = () => M.scenes.enter('h:me', null, null, 1, true);
  const buy = (k) => { UI.shop('wide'); g.rest(); g.press(k); UI.close(); };
  // 설 수 있는 칸 모두 — 막히지 않고 출구까지 걸어갈 수 있는 칸
  const spots = () => { const sc = S.scene, out = []; for (let y = 0; y < sc.h; y++) for (let x = 0; x < sc.w; x++) { g.stand(x, y); if (g.free()) out.push([x, y]); } return out; };
  // 그 칸마다 서서 한 단계 넓힌다 — 산 단계 · 장면 단계 · 선 칸이 막히지 않고 출구까지 닿는지
  const sweep = (k, sv, into) => {
    g.load(sv); into(); const at = spots(), bad = [], shifted = [];
    for (const [x, y] of at) {
      g.load(sv); into(); g.stand(x, y); const z = S.save[k].z || 0; buy(k);
      const ok = (S.save[k].z || 0) === z + 1 && M.scenes.sceneStage(S.scene) === z + 1 && S.scene === (k === 'farm' ? SC.f : SC.h) && g.free();
      if (!ok) bad.push([x, y, g.tile()]);
      // 새 단계에서도 그 칸에 설 수 있었으면 옮겨지지 않는다
      const [tx, ty] = g.tile(); if (tx !== x || ty !== y) { g.stand(x, y); if (g.free()) shifted.push([x, y, tx, ty]); }
    }
    return [at.length, bad.slice(0, 5), shifted.slice(0, 5)];
  };
  out.sweep = {
    farm0: sweep('farm', g.form(0, 0), enterFarm), farm1: sweep('farm', g.form(1, 0), enterFarm),
    pens0: sweep('farm', g.form(0, 0, { herd }), enterFarm), pens1: sweep('farm', g.form(1, 0, { herd }), enterFarm),
    house0: sweep('house', g.form(0, 0), enterHouse), house1: sweep('house', g.form(0, 1), enterHouse),
  };

  // 앉은 의자가 넓어진 밭 자리라 창고로 가면 일어서서 걸을 수 있는 칸에, 그대로 서는 의자면 앉은 채
  const seated = (x, y) => { const sv = g.form(); sv.farm.deco = g.deco([['garden_chair', x, y]]); g.load(sv); enterFarm(); g.stand(x - 1, y);
    const s = M.sit.seatAt(x, y); const sat = !!s && M.sit.sitSeat(s); buy('farm');
    const d = M.decor.readDeco(S.save.farm.deco);
    return { sat, po: S.me.po, seat: S.me.seat ? [S.me.seat.x, S.me.seat.y] : null, free: S.me.po ? true : g.free(), inv: S.save.inv, left: d.items.length, z: S.save.farm.z }; };
  out.seat = { gone: seated(25, 10), kept: seated(3, 12) };
  // 집 안 의자에 앉은 채 — 가구가 그대로라 앉은 채 넓어진다
  g.load(g.form()); enterHouse(); g.stand(6, 6); { const s = M.sit.seatAt(6, 5); out.seat.house = [!!s && M.sit.sitSeat(s)]; }
  buy('house'); out.seat.house.push(S.me.po, S.me.seat && [S.me.seat.x, S.me.seat.y], S.save.house.z, M.scenes.sceneStage(S.scene));

  // 꾸미기 판을 펴고 넓어질 밭 자리의 화분을 든 채 산다 — 든 것은 그대로 손에 있고, 내려놓기를 그만두면 창고로. 어느 때 다시 열어도 화분은 하나다
  const count = (sv) => { const d = M.decor.readDeco(sv.farm.deco); return d.items.filter((it) => it.t === 'planter').length + (sv.inv.planter || 0); };
  const reread = () => M.wide.joinSave(g.Save.fixSave(g.disk()), M.base.dayNow());
  { const sv = g.form(); sv.farm.deco = g.deco([['planter', 25, 10]]); g.load(sv); }
  enterFarm(); g.stand(23, 10); M.deco.setDeco(true); out.hold = { took: M.deco.decoClick(25, 10) };
  buy('farm'); g.Draw.markDirty(); g.Draw.writeSave();
  { const back = reread(); out.hold.held = [S.deco.on, S.deco.hold && S.deco.hold.t, S.save.farm.z, g.free()];
    // 디스크의 판을 켜면(settleMine) 밭 자리에 남겨 센 화분은 창고로 — 둘이 되지 않는다
    const keepSave = S.save; S.save = back; M.decoF.settleMine(); out.hold.disk = [count(S.save), S.save.inv.planter || 0]; S.save = keepSave; }
  M.deco.cancelHold(); g.Draw.markDirty(); g.Draw.writeSave();
  out.hold.after = [S.deco.hold, S.save.inv.planter || 0, count(S.save), count(reread())];

  // 다른 창이 넓힌 판이 들어올 때 — 꾸미기 판을 펴고 든 채 · 앉은 채 모두 새 단계 장면에 서서 걸을 수 있다
  const other = (sv) => { const text = g.Save.saveText(M.wide.splitSave(sv), S.saveGen + 1); shelf.set(g.at, text); g.Draw.markDirty(); g.Draw.writeSave(); };
  { const sv = g.form(); sv.farm.deco = g.deco([['planter', 3, 12]]); g.load(sv); }
  enterFarm(); g.stand(4, 13); M.deco.setDeco(true); M.deco.decoClick(3, 12);
  other({ ...g.form(1), coins: 16000 });
  out.taken = { hold: [S.deco.hold, S.save.farm.z, M.scenes.sceneStage(S.scene), g.free(), S.save.coins, g.toasts().slice(-1)] };
  { const sv = g.form(); sv.farm.deco = g.deco([['garden_chair', 25, 10]]); g.load(sv); }
  enterFarm(); g.stand(24, 10); M.sit.sitSeat(M.sit.seatAt(25, 10)); const sat = S.me.po;
  { const sv = g.form(1); sv.inv = { garden_chair: 1 }; other(sv); }
  out.taken.seat = [sat, S.me.po, S.save.farm.z, M.scenes.sceneStage(S.scene), g.free()];
  g.load(g.form()); enterHouse(); g.stand(9, 6); other(g.form(0, 2));
  out.taken.house = [S.save.house.z, M.scenes.sceneStage(S.scene), g.free(), g.tile()];
  return out;
});
"""
)

# 문 — 넓히기를 닫은 사본 · 1단계까지만 연 사본
_GATE = (
    _WORLD
    + r"""
run(async () => {
  const g = await world(input.root), { S, UI } = g, out = {};
  g.load(g.form()); UI.shop(); out.tabs = texts('.tabs button');
  if (!out.tabs.includes('넓히기')) { g.load(g.form(2, 2)); out.big = [S.save.farm.z, S.save.farm.t.length, S.save.house.z, g.disk().wide.farm.t.length]; return out; }
  UI.shop('wide'); out.zero = g.say('farm'); g.rest(); g.press('farm');
  out.one = [g.held(), g.say('farm'), g.say('house')]; g.rest(); g.press('farm'); out.again = g.held();
  g.load(g.form(2, 2)); UI.shop('wide'); out.big = [S.save.farm.z, S.save.farm.t.length, g.say('farm'), g.say('house')];
  return out;
});
"""
)


def _run(script: str, what: str, root: str | None = None, timeout: int = 180) -> Any:
    data = {"root": root or GAME_DIR.as_uri() + "/", "files": FILES}
    return run_js_json(script, what=what, stdin=json.dumps(data), timeout=timeout)


@pytest.fixture(scope="module")
def shelf() -> Any:
    return _run(_SHELF, "village widen shelf")


def test_the_shop_sells_widening_last(shelf: Any) -> None:
    """넓히기는 가게가 제 손으로 세우는 갈래의 끝이다 — 「동물」 은 목장(`ranchInit`)이 그 뒤에 건다."""
    assert shelf["tabs"] == ["씨앗", "집 가구", "농장 꾸밈", "꾸밈", "넓히기", "동물"]


def test_each_place_shows_its_next_stage(shelf: Any) -> None:
    """농장은 밭 칸 수, 집은 방 크기 — 그 단계에서 못 서게 될 꾸밈 수가 함께 선다(집은 가구가 그대로라 없음)."""
    got = shelf["open"]
    assert got["loss"] == 2
    assert got["farm"] == [
        "농장 1단계",
        ["4,000원 · 밭 84칸 → 112칸", "꾸밈 2개는 창고로 가요"],
        "넓히기",
        False,
    ]
    assert got["house"] == ["집 1단계", ["3,500원 · 방 10×6 → 14×7"], "넓히기", False]
    assert got["pics"][1] == [98, 104]
    assert got["heads"] == []


def test_buying_grows_the_farm_at_once(shelf: Any) -> None:
    """두 번 눌러 산다 — 값만큼 빠지고 밭이 넓어지며 심은 것은 제 칸에 남는다. 광장에 선 채라 장면은 그대로다."""
    got = shelf["farm"]
    assert got["armed"] == ["한 번 더 누르기", [0, 0, 30000]]
    assert got["held"] == [1, 0, 26000]
    assert (got["len"], got["moved"], got["fresh"]) == (112, 0, 112 - 84)
    assert got["same"] == 84 and got["scene"] is True
    assert got["toasts"][-1] == "농장을 넓혔어요 — 꾸밈 2개는 창고에 들어갔어요"


def test_what_no_longer_fits_goes_to_storage(shelf: Any) -> None:
    """넓어진 밭 자리의 화분 · 돌길은 창고로, 그대로 설 화분은 제자리다 — 땅 위 + 창고의 수가 같다."""
    got = shelf["farm"]
    assert got["items"] == [["planter", 3, 12]] and got["tiles"] == []
    assert got["inv"] == {"planter": 1} and got["kept"] == {"stone": 1}


def test_the_wider_farm_is_written_apart_at_once(shelf: Any) -> None:
    """2초 저장을 기다리지 않고 적힌다 — 옛 자리에는 앞 판이 아는 84칸, 넓힌 칸은 wide. 다시 열면 같은 밭이다."""
    got = shelf["farm"]
    assert got["disk"] == [26000, 1, 84, 28, {"planter": 1}, {"stone": 1}]
    assert got["reopen"] is True and got["dirty"] is False


def test_neighbours_get_the_wider_farm(shelf: Any) -> None:
    """이웃에게 갈 칸이 곧 바뀌고, 이웃이 그 칸으로 푼 밭이 내 밭과 같다."""
    got = shelf["farm"]
    assert got["sent"] == [168, 1, 56]
    assert got["seen"] == [1, True]


def test_the_card_moves_on_to_the_next_stage(shelf: Any) -> None:
    got = shelf["farm"]
    assert got["after"] == ["농장 2단계", ["10,000원 · 밭 112칸 → 144칸"], "넓히기", False]
    assert got["focus"] is True


def test_the_house_grows_with_its_furniture(shelf: Any) -> None:
    got = shelf["house"]
    assert got["held"] == [1, 1, 22500] and got["items"] is True
    assert (got["disk"], got["hz"]) == (1, 1)
    assert got["after"] == ["집 2단계", ["9,000원 · 방 14×7 → 18×8"], "넓히기", False]
    assert got["toasts"] == ["집을 넓혔어요"]


def test_a_full_stage_is_shown_but_not_sold(shelf: Any) -> None:
    got = shelf["top"]
    assert got["held"] == [2, 2, 3500]
    assert got["farm"] == ["농장 2단계", ["밭 144칸"], "다 넓혔어요", True]
    assert got["house"] == ["집 2단계", ["방 18×8"], "다 넓혔어요", True]
    assert got["pics"][1] == [98, 120]
    assert got["again"] == got["held"]


def test_quick_presses_buy_one_stage(shelf: Any) -> None:
    """세 번 · 네 번 · 여섯 번을 빨리 눌러도 한 단계(4,000원)만 — 잠깐 뒤 다시 두 번 누르면 다음 단계다."""
    got = shelf["quick"]
    for n, held, cells in got["quick"]:
        assert (held, cells) == ([1, 0, 16000], 112), n
    assert got["soon"] == [1, 0, 16000]
    assert got["later"][:2] == [[2, 0, 6000], 144]
    assert got["later"][2][2:] == ["다 넓혔어요", True]


def test_short_coins_buy_nothing(shelf: Any) -> None:
    got = shelf["poor"]
    assert got["farm"][2:] == ["넓히기", True] and got["house"][2:] == ["넓히기", False]
    assert got["held"] == [0, 0, 3999]
    held, cells, told, disk = got["race"]
    assert (held, cells, disk) == ([0, 0, 100], 84, 5000)
    assert told[-1] == "돈이 모자라요"


def test_a_moved_window_buys_nothing(shelf: Any) -> None:
    assert shelf["moved"] == ["농장 1단계", [0, 0, 20000], 84, 20000, 0]


def test_another_windows_save_wins(shelf: Any) -> None:
    """다른 창이 먼저 넓혀 적었으면 그 판을 받는다 — 이 창의 사기는 없던 일이고 두 번 커지지 않는다."""
    assert shelf["other"] == [[1, 0, 16000], 112, False, 16000, 1]


def test_an_old_card_does_not_widen_again(shelf: Any) -> None:
    assert shelf["stale"] == [[1, 0, 20000], 112, "농장 2단계"]


@pytest.fixture(scope="module")
def places() -> Any:
    return _run(_PLACES, "village widen places", timeout=600)


@pytest.mark.parametrize("case", ["farm0", "farm1", "pens0", "pens1", "house0", "house1"])
def test_standing_anywhere_you_stay_free(places: Any, case: str) -> None:
    """설 수 있는 모든 칸에서 산다 — 우리가 있든 없든, 산 곳의 장면이 그 자리에서 새 단계가 되고 선 칸은 막히지 않고 출구까지 닿는다.
    새 단계에서도 설 수 있는 칸이었으면 그 자리 그대로다."""
    n, bad, shifted = places["sweep"][case]
    assert n > 40 and bad == [] and shifted == []


def test_a_chair_that_goes_to_storage_stands_you_up(places: Any) -> None:
    got = places["seat"]["gone"]
    assert got["sat"] is True and got["z"] == 1
    assert (got["po"], got["seat"], got["free"]) == (0, None, True)
    assert got["inv"] == {"garden_chair": 1} and got["left"] == 0


def test_a_chair_that_stays_keeps_you_seated(places: Any) -> None:
    got = places["seat"]["kept"]
    assert got["sat"] is True and got["z"] == 1 and got["po"] != 0
    assert got["seat"] == [3, 12] and got["left"] == 1 and got["inv"] == {}


def test_the_house_grows_under_a_seated_guest(places: Any) -> None:
    sat, po, seat, z, scene = places["seat"]["house"]
    assert sat is True and po != 0 and seat == [6, 5] and z == scene == 1


def test_a_held_decoration_is_never_doubled(places: Any) -> None:
    """든 채 넓혀도 손에는 그대로 — 그때 적힌 판을 켜면 창고 하나, 그만두면 창고 하나. 둘이 되지도 없어지지도 않는다."""
    got = places["hold"]
    assert got["took"] is True
    assert got["held"] == [True, "planter", 1, True]
    assert got["disk"] == [1, 1]
    assert got["after"] == [None, 1, 1, 1]


def test_another_windows_wider_farm_takes_over_without_trapping(places: Any) -> None:
    hold, z, scene, free, coins, told = places["taken"]["hold"]
    assert (hold, z, scene, free, coins) == (None, 1, 1, True, 16000)
    assert told == ["다른 창에서 바뀐 것을 불러왔어요"]
    sat, po, z, scene, free = places["taken"]["seat"]
    assert sat != 0 and (po, z, scene, free) == (0, 1, 1, True)
    hz, hscene, hfree, _ = places["taken"]["house"]
    assert (hz, hscene, hfree) == (2, 2, True)


@pytest.fixture(scope="module")
def gates(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """넓히기 문을 닫은 사본(0)과 1단계까지만 연 사본(1)."""
    source = (GAME_DIR / "rules" / "open.js").read_text(encoding="utf-8")
    out = {}
    for top in ("0", "1"):
        shut, count = re.subn(r"(\bstage): [1-9]", rf"\1: {top}", source)
        assert count == 1
        root = tmp_path_factory.mktemp("stage") / top
        shutil.copytree(GAME_DIR, root)
        (root / "rules" / "open.js").write_text(shut, encoding="utf-8")
        out[top] = _run(_GATE, f"village widen gate {top}", root=root.as_uri() + "/")
    return out


def test_a_shut_gate_sells_no_widening_but_reads_wide_saves(gates: dict[str, Any]) -> None:
    got = gates["0"]
    assert got["tabs"] == ["씨앗", "집 가구", "농장 꾸밈", "꾸밈", "동물"]
    assert got["big"] == [2, 144, 2, 60]


def test_a_gate_of_one_sells_only_the_first_stage(gates: dict[str, Any]) -> None:
    got = gates["1"]
    assert got["zero"] == ["농장 1단계", ["4,000원 · 밭 84칸 → 112칸"], "넓히기", False]
    assert got["one"] == [
        [1, 0, 16000],
        ["농장 1단계", ["밭 112칸"], "다 넓혔어요", True],
        ["집 1단계", ["3,500원 · 방 10×6 → 14×7"], "넓히기", False],
    ]
    assert got["again"] == [1, 0, 16000]
    assert got["big"] == [
        2,
        144,
        ["농장 2단계", ["밭 144칸"], "다 넓혔어요", True],
        ["집 2단계", ["방 18×8"], "다 넓혔어요", True],
    ]
