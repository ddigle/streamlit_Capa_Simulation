# Purpose: 텃밭마을의 단계마다 다른 농장 · 집 장면과 넓힌 몫을 이웃에게 보내기를 지킨다.

"""게임 문서(`frontend/village/`)를 node 에서 그대로 들여, 넓힌 농장 · 집에 서고 구경하는 일을
손으로 겪는다. 캔버스는 `test_village_scene_table.py` 의 점 캔버스, 부모 다리는 이 파일의 흉내다.

- **단계**: 단계 셋의 농장은 우리가 어떻게 서든 걸어서 닿을 곳에 모두 닿고, 넓힌 농장의 북쪽 띠는
  비어 있다. 처음부터 서 있는 등 · 덤불의 표(`START`)는 실제 장면과 같다.
- **장면**: 보이는 농장 · 집의 단계에 장면을 맞춘다 — 들 때, 선 채로 넓어진 때, 주인이 끊긴 동안.
- **덧땅**: 걷힌 칸의 등은 그림 · 막힘 · 빛이 함께 빠지고, 다른 농장으로 가면 앞 것이 안 남는다.
- **보내기**: 새 칸은 쓰는 사람에게만 있고, 한 번 보낸 칸은 없앨 때 null 로 지운다. 넓힌 밭 끝 칸 ·
  방 끝 칸 · 새 벽지 · 새 가구가 이웃 화면에 그대로 선다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
FILES = {
    "state": "state.js",
    "base": "base.js",
    "scenes": "scenes.js",
    "farmScene": "scenes/farm.js",
    "draw": "draw.js",
    "net": "net.js",
    "input": "input.js",
    "sit": "feats/sit.js",
    "deco": "feats/deco.js",
    "objects": "art/objects.js",
    "people": "art/people.js",
    "house": "rules/house.js",
    "farm": "rules/farm.js",
    "herd": "rules/herd.js",
    "decor": "rules/decor.js",
    "wide": "rules/wide.js",
}

# 화면 · 부모 다리 흉내와 판 만들기 — 아래 장면들이 함께 쓴다
_STAGE = (
    CANVAS_JS
    + r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let now = 1000, queue = [], lines = [], told = [], sent = [], room = {}, onPeers = null,
  onConnection = null;
Object.defineProperty(globalThis, 'performance', { value: { now: () => now } });
globalThis.requestAnimationFrame = (f) => { queue.push(f); return 1; };
globalThis.matchMedia = () => ({ matches: false });
globalThis.addEventListener = () => {};
const node = { style: {}, classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
  setAttribute() {}, append() {}, focus() {}, dataset: {}, hidden: true, offsetWidth: 1 };
document.querySelector = () => node; document.querySelectorAll = () => [];
document.activeElement = null;
const pen = (name) => new Proxy({}, {
  get: (o, k) => (k in o ? o[k] : (...a) => {
    lines.push([name, k, ...a]);
    return k === 'measureText' ? { width: a[0].length * 13 } : { addColorStop() {} };
  }),
  set: (o, k, v) => { o[k] = v; return true; },
});
async function setup() {
  const m = {}; for (const [k, url] of Object.entries(input.urls)) m[k] = await import(url);
  const { ART, S, SC, NET, UI, V } = m.state;
  for (const k of Object.keys(UI)) UI[k] = () => false;
  UI.toast = (t) => told.push(t); UI.sys = () => {};
  const put = (patch) => {
    sent.push(patch);
    for (const [k, v] of Object.entries(patch)) if (v === null) delete room[k]; else room[k] = v;
  };
  m.state.holdStage(Object.assign({}, node, { width: 800, height: 600 }), pen('c'),
    { width: 200, height: 150 }, pen('l'), {
    me: () => ({ peer: 'p-me', by: 'me', name: '감자', sid: 1 }),
    room: { presence: put, onPeers: (f) => { onPeers = f; },
      onConnection: (f) => { onConnection = f; } }, onHidden() {},
  });
  m.objects.buildArt(); m.people.buildPeople();
  SC.v = m.scenes.buildVillage(); SC.f = m.scenes.buildFarm(); SC.h = m.scenes.buildHouse();
  Object.assign(V, { dpr: 1, cw: 800, ch: 600, S: 2, vw: 400, vh: 300 }); S.slowT = 1;
  S.name = '감자';
  const day = m.base.dayNow();
  // 단계 z 의 판(게임 안 꼴 — 한 밭 · 한 집)
  const save = (z = 0, more = {}) => {
    const F = m.farm.fieldOf(z), items = m.house.defaultHouse().items;
    return { look: '01234', inv: {}, coins: 10, seeds: [1, 1, 1], crops: [0, 0, 0],
      farm: { day, z, t: new Array(F.w * F.h).fill(0) }, house: { z, w: 0, f: 0, items }, ...more };
  };
  S.save = save(); m.draw.encSave(); m.net.netInit(); onConnection(true);
  S.scene = SC.v; S.sceneKey = 'v'; S.owner = null;
  Object.assign(S.me, { x: 20 * 16 + 8, y: 14 * 16 + 11, dir: 1, po: 0, seat: null });
  // 이웃 — 단계 z 의 판을 실제 보내는 칸으로 지어 방에 넣는다
  const here = new Map();
  const presOf = (sv, more = {}) => ({ v: 1, lk: sv.look, sc: 'v', x: 8, y: 8, d: 0, m: 0,
    ...m.wide.sendFarm(sv), ...m.wide.sendHouse(sv), ...more });
  const peer = (by, presence) => {
    const row = { peer: 'p-' + by, by, name: by, sid: 3, presence }, old = here.has(by);
    here.set(by, row);
    onPeers({ joined: old ? [] : [row], updated: old ? [row] : [], left: [] });
  };
  const leave = (by) => {
    const row = here.get(by); here.delete(by); onPeers({ joined: [], updated: [], left: [row] });
  };
  const tick = () => { NET.lastSendT = -1e9; sent = []; m.net.netTick(); return sent[0] || {}; };
  const frame = () => {
    lines = []; now += 16; if (!S.raf) m.draw.startLoops();
    const due = queue; queue = []; for (const f of due) f(now);
    if (S.err) throw new Error('그리다 멈춤');
    return lines;
  };
  const stand = (x, y) => Object.assign(S.me,
    { x: x * 16 + 8, y: y * 16 + 11, po: 0, seat: null, path: null });
  return { ...m, ART, S, SC, NET, UI, V, save, presOf, peer, leave, tick, frame, stand };
}
const done = (main) => main().then(
  (out) => { process.stdout.write(JSON.stringify(out)); process.exit(0); },
  (e) => { console.error(e); process.exit(1); },
);
"""
)


def _play(body: str, what: str) -> Any:
    """`_STAGE` 를 세우고 `body`(async 함수의 몸 — `g` 가 세운 것)를 돌려 낸 값."""
    urls = {name: (GAME_DIR / path).as_uri() for name, path in FILES.items()}
    source = f"{_STAGE}\ndone(async () => {{ const g = await setup();\n{body}\n}});"
    return run_js_json(source, what=what, stdin=json.dumps({"urls": urls}))


# ---- 단계마다의 장면 -----------------------------------------------------------

_STAGES = r"""
  const { scenes: Sc, farmScene: Fs, herd: H, decor: D, house: Ho, farm: Fa, ART } = g,
    out = { farms: [], houses: [], start: Fs.START };
  const bare = { tiles: [], items: [] };
  for (const z of [0, 1, 2]) {
    const sc = Sc.placeOf('f', z), F = Fa.fieldOf(z), land = [];
    for (const hen of [false, true]) for (const big of [false, true]) {
      const open = { hen, big }, cells = H.penCells(sc.w, open), free = new Set();
      for (let i = 0; i < sc.w * sc.h; i++) {
        if (H.inPens(sc.w, open, i % sc.w, (i / sc.w) | 0)) free.add(i);
      }
      const l = Fs.farmLand({ solid: cells.solid, free, fence: cells.fence, seats: [], open }, z);
      land.push({ open: [hen, big], road: D.roadOpen(bare, l), goals: l.goals, from: l.from,
        shut: l.goals.filter(([x, y]) => l.solid(x, y)),
        keep: [[1, 10], [0, 11], [5, 6], [5, 7]].every(([x, y]) => l.keep(x, y)),
        pen: [l.keep(14, 3), l.keep(24, 3)], size: [l.w, l.h],
        field: [l.field(12, 8), l.field(11 + F.w, 7 + F.h), l.field(12 + F.w, 8),
          l.field(12, 8 + F.h)] });
    }
    const at = (o) => [o.at % sc.w, (o.at / sc.w) | 0],
      named = (spr) => sc.objs.filter((o) => o.spr === spr).map(at);
    out.farms.push({
      size: [sc.w, sc.h], z: sc.z || 0, exits: sc.exits, lights: sc.lights, land,
      lamps: named(ART.lamp), bushes: named(ART.bush),
      band: sc.objs.filter((o) => o.at !== undefined).map(at)
        .filter(([x, y]) => x >= 11 && x < sc.w - 1 && y >= 1 && y <= 5),
      own: sc.objs.flatMap((o) => o.lights || []).filter((l) => sc.lights.includes(l)).length,
      field: [F.w, F.h], soil: [...sc.g].filter((t) => t === Sc.G.FIELD).length,
    });
    const ho = Sc.placeOf('h', z), [dx, dy] = Ho.doorFront(z)[0];
    out.houses.push({ size: [ho.w, ho.h], exits: ho.exits, come: [dx, dy],
      shut: Sc.blockedIn(ho, dx, dy) });
  }
  return out;
"""


@pytest.fixture(scope="module")
def stages() -> Any:
    return _play(_STAGES, "village stages")


def test_each_stage_has_its_own_size(stages: Any) -> None:
    """농장 28×20 · 32×22 · 36×24, 집 안 12×9 · 16×10 · 20×11. 농장의 출구는 세 단계가 같다."""
    assert [f["size"] for f in stages["farms"]] == [[28, 20], [32, 22], [36, 24]]
    assert [f["z"] for f in stages["farms"]] == [0, 1, 2]
    assert [h["size"] for h in stages["houses"]] == [[12, 9], [16, 10], [20, 11]]
    assert stages["farms"][0]["exits"] == stages["farms"][1]["exits"] == stages["farms"][2]["exits"]
    assert [h["exits"][0]["x"] for h in stages["houses"]] == [5, 7, 9]
    assert [h["come"] for h in stages["houses"]] == [[5, 7], [7, 8], [9, 9]]
    assert not any(h["shut"] for h in stages["houses"])
    for farm in stages["farms"]:
        assert farm["soil"] == farm["field"][0] * farm["field"][1]


def test_every_stage_can_be_walked_with_any_pens(stages: Any) -> None:
    """우리가 하나도 없든 둘 다 서든 — 마을 출구에서 도착 칸 · 집 문 앞 · 출하 상자 앞 · 밭 들머리 ·
    우리 문 앞까지 걸어서 닿는다. 출구 · 도착 칸 · 문 앞 · 우리 안은 막는 것을 못 놓는 칸이다."""
    base, hen, big = [[1, 10], [5, 7], [9, 7], [11, 10]], [[14, 6]], [[22, 6]]
    for farm in stages["farms"]:
        assert len(farm["land"]) == 4
        for land in farm["land"]:
            has_hen, has_big = land["open"]
            trough = [[17, 6]] if has_hen or has_big else []
            assert land["goals"] == base + trough + (hen * has_hen) + (big * has_big)
            assert land["road"] is True and land["shut"] == [] and land["from"] == [0, 10]
            assert land["keep"] is True and land["pen"] == land["open"]
            assert land["size"] == farm["size"] and land["field"] == [True, True, False, False]


def test_nothing_is_strewn_where_the_pens_go(stages: Any) -> None:
    """넓힌 농장의 북쪽 띠(x 11 ~ 끝, y 1 ~ 5)에는 나무 · 덤불 · 바위가 없다."""
    assert [len(f["band"]) for f in stages["farms"][1:]] == [0, 0]


def test_the_start_table_is_what_stands_there(stages: Any) -> None:
    """단계마다 등 · 덤불이 선 칸 = `START` 의 칸. 줄 번호가 저장에 남는 번호라 차례를 못박는다."""
    assert [row[:3] for row in stages["start"][:4]] == [
        ["lamp", 7, 8],
        ["bush", 2, 7],
        ["bush", 9, 3],
        ["bush", 10, 4],
    ]
    assert len(stages["start"]) == 8
    for z, farm in enumerate(stages["farms"]):
        here = [row for row in stages["start"] if len(row) == 3 or row[3] == z]
        for kind, cells in (("lamp", farm["lamps"]), ("bush", farm["bushes"])):
            assert sorted(cells) == sorted(row[1:3] for row in here if row[0] == kind), (z, kind)


def test_the_first_farm_keeps_its_lights(stages: Any) -> None:
    """집 창 둘 · 등 하나 — 줄과 차례가 그대로이고, 세 줄 모두 그 물건이 쥔 줄이다."""
    assert stages["farms"][0]["lights"] == [[67, 90, 30], [119, 90, 30], [120, 119, 40]]
    assert [f["own"] for f in stages["farms"]] == [3, 3, 3]


# ---- 들고 · 구경하고 · 선 채로 넓어지기 ----------------------------------------------

_VISITS = r"""
  const { scenes: Sc, S, SC, NET, V, draw: Dr } = g, out = {},
    size = () => [S.scene.w, S.scene.h], tile = () => Sc.meTile();
  g.peer('big', g.presOf(g.save(2))); g.peer('mid', g.presOf(g.save(1)));
  g.peer('low', g.presOf(g.save(0)));
  const see = () => ({ size: size(), stage: Sc.viewedStage(), tile: tile(),
    over: [...S.farmOver.solid, ...S.farmOver.free].length });
  for (const key of ['f:big', 'h:big', 'f:mid', 'h:mid', 'f:low', 'h:low', 'f:me', 'v']) {
    const home = key[0] === 'h'; S.farmOver.solid.add(40); S.farmOver.free.add(50);
    out[key] = [Sc.enter(key, ...(home ? [null, null, 1] : key === 'v' ? [38, 11, 2] : [1, 10, 3])),
      see()];
  }
  // 문으로 — 구경하던 2단계 농장에서 그 집으로, 다시 농장으로
  Sc.enter('f:big', 1, 10, 3); Sc.takeExit(S.scene.exits.find((e) => e.to === 'house'));
  out.door = [S.sceneKey, see()];
  Sc.takeExit(S.scene.exits[0]); out.back = [S.sceneKey, see()];
  // 주인이 끊겨도(다시 붙는 몇 초) 보던 크기 그대로
  S.owner = 'big'; g.frame(); g.leave('big'); g.frame(); Sc.restage();
  out.gone = [see(), !!Sc.viewedFarm(), Sc.viewedFarm().t.length];
  // 선 채로 이웃이 농장을 넓힘 — 장면만 갈리고 나 · 카메라는 그대로다
  Sc.enter('f:low', 1, 10, 3); g.stand(6, 12); for (let i = 0; i < 90; i++) g.frame();
  const cam = [V.camX, V.camY], was = [S.me.x, S.me.y];
  g.peer('low', g.presOf(g.save(1))); out.grown =
    { ...see(), cam: [V.camX - cam[0], V.camY - cam[1]], me: [S.me.x - was[0], S.me.y - was[1]] };
  // 선 채로 이웃이 집을 넓힘 — 막힌 칸이 새 폭의 칸 번호로 다시 선다
  Sc.enter('h:low', null, null, 1); g.stand(3, 5); const wide = g.save(2);
  wide.house.items = [{ t: 'table', x: 8, y: 5, r: 0 }];
  g.peer('low', g.presOf(wide)); out.home = { ...see(),
    solid: [...S.houseSolid].map((i) => [i % S.scene.w, (i / S.scene.w) | 0]),
    shut: Sc.blocked(8, 5), open: Sc.blocked(3, 5) };
  // 넓힌 자리의 가구만 더 놓음(앞 판이 아는 칸은 그대로) · 화분 둘로 구석에 갇힘
  const plant = (x, y) => ({ t: 'plant', x, y, r: 0 });
  wide.house.items.push(plant(14, 6)); const ho = NET.peers.get('p-low').p.ho;
  g.peer('low', g.presOf(wide));
  out.added = [NET.peers.get('p-low').p.ho === ho, Sc.blocked(14, 6)];
  g.stand(1, 9); wide.house.items.push(plant(1, 8), plant(2, 9)); g.peer('low', g.presOf(wide));
  out.caught = tile();
  // 넓힌 밭 자리에 서 있다가 좁은 판으로 — 장면 안으로 비켜 선다
  S.save = g.save(2); Dr.encSave(); Sc.enter('f:me', 1, 10, 3); g.stand(33, 20); S.save = g.save(0);
  Dr.encSave(); Sc.restage(); out.shrunk = { ...see(), shut: Sc.blocked(...tile()) };
  Sc.enter('h:me', null, null, 1); S.save = g.save(2); Dr.encSave(); Sc.restage();
  out.mine = { ...see(), stand: Sc.blocked(...tile()) };
  Sc.enter('v', 38, 11, 2); S.save = g.save(1); const square = S.scene; Sc.restage();
  out.square = S.scene === square && S.scene === SC.v;
  return out;
"""


@pytest.fixture(scope="module")
def visits() -> Any:
    return _play(_VISITS, "village visits")


def test_a_visit_shows_the_owners_size(visits: Any) -> None:
    """단계가 다른 농장 · 집을 잇달아 구경해도 저마다 제 크기로, 집은 그 집의 문 앞에 선다. 앞
    농장의 덧땅은 어디로 가든 남지 않는다."""
    want = {
        "f:big": ([36, 24], 2, [1, 10]),
        "h:big": ([20, 11], 2, [9, 9]),
        "f:mid": ([32, 22], 1, [1, 10]),
        "h:mid": ([16, 10], 1, [7, 8]),
        "f:low": ([28, 20], 0, [1, 10]),
        "h:low": ([12, 9], 0, [5, 7]),
        "f:me": ([28, 20], 0, [1, 10]),
        "v": ([40, 36], 0, [38, 11]),
    }
    for key, (size, stage, tile) in want.items():
        assert visits[key] == [True, {"size": size, "stage": stage, "tile": tile, "over": 0}], key


def test_the_doors_lead_to_the_same_owners_places(visits: Any) -> None:
    assert visits["door"] == ["h:big", {"size": [20, 11], "stage": 2, "tile": [9, 9], "over": 0}]
    assert visits["back"] == ["f:big", {"size": [36, 24], "stage": 2, "tile": [5, 7], "over": 0}]


def test_the_place_stays_while_the_owner_is_away(visits: Any) -> None:
    seen, farm, cells = visits["gone"]
    assert (seen["size"], seen["stage"], farm, cells) == ([36, 24], 2, True, 144)


def test_a_farm_grows_around_a_visitor(visits: Any) -> None:
    """선 채로 넓어지면 장면만 갈린다 — 내 자리도 카메라도 튀지 않는다."""
    grown = visits["grown"]
    assert (grown["size"], grown["stage"], grown["tile"]) == ([32, 22], 1, [6, 12])
    assert grown["me"] == [0, 0] and grown["cam"] == [0, 0]


def test_a_house_grows_around_a_visitor(visits: Any) -> None:
    """넓힌 집의 탁자가 그 집의 칸에서 막는다 — 앞 집의 폭으로 센 칸 번호가 남지 않는다."""
    home = visits["home"]
    assert (home["size"], home["stage"], home["tile"]) == ([20, 11], 2, [3, 5])
    assert [8, 5] in home["solid"] and home["shut"] is True and home["open"] is False


def test_furniture_on_the_new_floor_counts_at_once(visits: Any) -> None:
    """넓힌 자리의 가구만 더 놓아도(앞 판이 아는 칸은 그대로) 바로 막히고, 구석에 갇힌 손님은 그
    집의 문 앞으로 비켜 선다."""
    assert visits["added"] == [True, True]
    assert visits["caught"] == [9, 9]


def test_another_save_fits_the_place_to_it(visits: Any) -> None:
    """선 채로 다른 단계의 판이 들어오면 내 농장 · 집도 그 크기로 — 밖이 된 칸에서는 비켜 선다."""
    assert visits["shrunk"]["size"] == [28, 20] and visits["shrunk"]["shut"] is False
    assert visits["mine"]["size"] == [20, 11] and visits["mine"]["stand"] is False
    assert visits["square"] is True


_LEAVE_SEATED = r"""
  const { scenes: Sc, S, sit: Sit } = g; g.peer('big', g.presOf(g.save(2)));
  const seat = S.scene.seats[0]; Object.assign(S.me, { x: seat.x * 16 + 8, y: seat.y * 16 + 11 });
  Sit.sitSeat(seat); g.tick(); const po = S.me.po;
  g.NET.lastSendT = -1e9; sent = []; Sc.enter('f:big', 1, 10, 3); now += 1000; g.frame();
  return { po, sent: sent.map((p) => ({ sc: p.sc, x: p.x, y: p.y, po: p.po })) };
"""


def test_leaving_a_seat_sends_the_new_place_first() -> None:
    """앉은 채 이웃 농장으로 — 첫 보냄이 바로 도착 칸이다(앞 장면의 자리를 새 장면의 것으로 먼저
    보내지 않는다)."""
    got = _play(_LEAVE_SEATED, "village leave seated")
    assert got["po"] == 2
    assert got["sent"][0] == {"sc": "f:big", "x": 24, "y": 171, "po": None}


# ---- 걷힌 물건 · 집 바깥 · 땅 그림 ----------------------------------------------------

_LAND = r"""
  const { scenes: Sc, farmScene: Fs, S, SC, ART, draw: Dr, objects: Ob } = g, out = { faces: [] };
  Sc.enter('f:me', 1, 10, 3); g.stand(7, 12); Dr.snapCamera();
  const lampAt = SC.f.objs.find((o) => o.spr === ART.lamp).at,
    drawn = (spr) => g.frame().filter((l) => l[1] === 'drawImage' && l[2] === spr).length;
  const look = () => ({ drawn: drawn(ART.lamp), shut: Sc.blocked(7, 8),
    lights: Fs.farmLights(SC.f) });
  out.stands = look(); S.farmOver.free.add(lampAt); out.gone = look(); S.farmOver.solid.add(lampAt);
  out.again = Sc.blocked(7, 8);
  // 물은 걷힌 칸이 되어도 물이다
  S.farmOver.free.add(15 * 28 + 4); out.water = Sc.blocked(4, 15);
  // 우리 울타리 — 밭 울타리와 같은 그림으로, 이웃한 것끼리 이어진다
  S.farmOver.fence = [[3, 13], [4, 13], [5, 13]];
  const top = 13 * 16 + 17 - Ob.SIZE.fence[1],
    posts = g.frame().filter((l) => l[1] === 'drawImage' && l[4] === top);
  S.farmOver.fence = [];
  const name = new Map([0, 1, 2, 3].map((m) => [Ob.fenceSprite(m), m]));
  out.fence = posts.filter((l) => l[3] < 100).map((l) => [(l[3] + 1) / 16, name.get(l[2])]);
  // 집 바깥은 주인의 집 단계 — 농장 단계와 따로 간다. 그림 · 창 빛이 그 단계의 것 하나뿐이다
  out.front = [0, 1, 2].map((z) => {
    S.save = g.save(0); S.save.house.z = z; S.farmOver.free.clear(); Sc.restage(); g.stand(6, 8);
    Dr.snapCamera();
    const spr = [0, 1, 2].map((k) => drawn(Ob.houseSprite(k)) || (k === 0 ? drawn(ART.house) : 0)),
      home = Fs.homeFront(SC.f.objs.find((o) => o.kind === 'house'));
    return { spr, low: home.y + home.spr.height, lights: Fs.farmLights(SC.f).length,
      extra: Fs.farmLights(SC.f).slice(0, -1).map(([x, y, r]) => [x - 48, y - 32, r]),
      want: Ob.HOUSE_LIGHTS[z], size: Sc.viewedStage() };
  });
  // 집 뒤 · 물건 뒤에 선 얼굴(12×12 = 144점)이 절반 넘게 보이나 — 농장 단계 셋 × 집 단계 셋
  const on = (o, x, y) => {
    const a = x - o.x, b = y - o.y, s = o.spr;
    if (a < 0 || b < 0 || a >= s.width || b >= s.height) return false;
    return s.getContext('2d').d[(b * s.width + a) * 4 + 3] > 0;
  };
  for (const z of [0, 1, 2]) for (const hz of [0, 1, 2]) {
    S.save = g.save(z); S.save.house.z = hz; Sc.restage();
    const sc = SC.f, objs = sc.objs.map((o) => (o.kind === 'house' ? Fs.homeFront(o) : o));
    for (let ty = 0; ty < sc.h; ty++) for (let tx = 0; tx < sc.w; tx++) {
      if (Sc.blocked(tx, ty) || Sc.onExit(sc, tx, ty)) continue;
      for (const down of Sc.blocked(tx, ty + 1) ? [11, 16] : [11]) {
        const fx = tx * 16 + 8, fy = ty * 16 + down;
        const front = objs.filter((o) => o.sy > fy && Math.abs(o.x - fx) < 120)
          .map((o) => [o, Dr.hidesFace(o, fx, fy) ? 1 - o.see : 0]);
        let seen = 0;
        for (let y = fy - 24; y < fy - 12; y++) for (let x = fx - 6; x < fx + 6; x++) {
          seen += front.reduce((k, [o, left]) => (on(o, x, y) ? k * left : k), 1);
        }
        if (seen < 72) out.faces.push([z, hz, tx, ty, down, Math.round(seen)]);
      }
    }
  }
  // 집 안의 땅 그림 — 벽지 · 바닥을 이것저것 발라 봐도 여섯 장까지, 방금 쓴 것은 남는다
  S.save = g.save(0); Sc.enter('h:me', null, null, 1);
  const h = S.scene, first = Sc.bakeGround(h, 0, [0, 0]);
  for (let k = 1; k < 12; k++) {
    Sc.bakeGround(h, 0, [k % 8, k >> 3]); Sc.bakeGround(h, 0, [0, 0]);
  }
  out.baked = [h.grounds.size, Sc.bakeGround(h, 0, [0, 0]) === first, h.grounds.has('0:31'),
    h.grounds.has('0:30')];
  S.save = g.save(1); Sc.restage(); out.swapped = [S.scene === h, h.grounds.size];
  return out;
"""


@pytest.fixture(scope="module")
def land() -> Any:
    return _play(_LAND, "village land")


def test_a_lifted_lamp_takes_its_light_along(land: Any) -> None:
    """걷힌 칸의 등은 그림 · 막힘 · 빛이 함께 빠진다. 그 칸에 덧땅이 서면 다시 막힌다."""
    house = [[67, 90, 30], [119, 90, 30]]
    assert land["stands"] == {"drawn": 1, "shut": True, "lights": [*house, [120, 119, 40]]}
    assert land["gone"] == {"drawn": 0, "shut": False, "lights": house}
    assert land["again"] is True
    assert land["water"] is True


def test_the_pen_fence_joins_like_the_field_fence(land: Any) -> None:
    """나란한 울타리 셋 — 왼쪽 끝 · 가운데 · 오른쪽 끝의 이은 꼴(왼쪽 1 · 오른쪽 2)."""
    assert land["fence"] == [[3, 2], [4, 3], [5, 1]]


def test_the_house_outside_follows_the_owners_house(land: Any) -> None:
    """농장이 처음 크기여도 집을 넓혔으면 그 집이 선다. 아래 끝은 그대로, 창 빛은 그 단계의 것만
    있다(처음 집의 빛과 겹치지 않는다)."""
    for z, front in enumerate(land["front"]):
        assert [k for k, n in enumerate(front["spr"]) if n] == [z]
        assert front["low"] == 7 * 16 + 9 and front["size"] == 0
        assert front["extra"] == [list(row) for row in front["want"]]
        assert front["lights"] == len(front["want"]) + 1


def test_a_face_never_disappears_behind_a_wider_house(land: Any) -> None:
    """남은 줄은 [농장 단계, 집 단계, 가로, 세로, 칸 안 발 줄, 보이는 점 수(144 가운데)]."""
    assert land["faces"] == []


def test_the_room_grounds_do_not_pile_up(land: Any) -> None:
    assert land["baked"] == [6, True, True, False]
    assert land["swapped"] == [False, 0]


# ---- 덧칸과 넓힌 몫 보내기 -----------------------------------------------------------

_SENDS = r"""
  const { scenes: Sc, S, NET, net: N, draw: Dr, house: Ho, farm: Fa } = g, out = {},
    keys = (p) => Object.keys(p);
  // 아무도 새것을 안 가진 판 — 새 칸은 이름도 안 실린다
  NET.last = {}; out.plain = keys(g.tick());
  let toy = null; const seen = [];
  N.addPres('tz', {
    put: () => toy, take: (v) => (typeof v === 'string' ? v.slice(0, 4) : null),
    seen: (e, v, was, first) => seen.push([e.key, v, was, first]),
  });
  out.unsent = keys(g.tick()); toy = 'abc'; out.sent = g.tick(); out.same = g.tick(); toy = null;
  out.cleared = g.tick();
  toy = 'abc'; g.tick(); onConnection(false); toy = null; sent = []; onConnection(true); g.tick();
  out.room = 'tz' in room; out.refresh = (NET.last = {}, g.tick().tz === null);
  // 넓힌 농장 · 집 — 새 벽지 · 새 가구 · 넓힌 자리에 놓은 것까지
  const big = g.save(2);
  big.farm.t = big.farm.t.map((_, i) => (i % 5 ? 0 : Fa.mkTile(1, i & 1, i % 3, 1)));
  big.house = { z: 2, w: 6, f: 5, items: [{ t: 'bed', x: 1, y: 2, r: 0 },
    { t: Ho.FURN_ALL[20].id, x: 12, y: 5, r: 0 }, { t: 'plant', x: 18, y: 9, r: 0 }] };
  S.save = big; Dr.encSave(); NET.last = {}; const p = g.tick();
  out.wide = { fa: p.fa.length, fz: p.fz, fx: p.fx.length, hz: p.hz, hx: p.hx.length };
  const rows = (h) => h.items.map((it) => [it.t, it.x, it.y, it.r]).sort();
  g.peer('big', { ...room }); Sc.enter('f:big', 1, 10, 3);
  out.farm = [Sc.viewedFarm().z, JSON.stringify(Sc.viewedFarm().t) === JSON.stringify(big.farm.t)];
  Sc.enter('h:big', null, null, 1); const h = Sc.viewedHouse();
  out.house = [h.z, h.w, h.f, JSON.stringify(rows(h)) === JSON.stringify(rows(big.house)),
    Sc.blocked(18, 9)];
  // 처음 크기로 돌아간 판 — 보냈던 새 칸을 지운다
  S.save = g.save(0); Dr.encSave(); const less = g.tick();
  out.less = ['fz', 'fx', 'hz', 'hx'].map((k) => less[k] === null);
  out.after = ['fz', 'fx', 'hz', 'hx'].filter((k) => k in room);
  // 받는 쪽 — 꼴이 틀린 칸은 그 칸만 없는 것으로, 긴 글은 가장 넓은 단계까지만
  const raw = (more) => {
    g.peer('odd', { ...g.presOf(g.save(0)), ...more }); const { p: got } = NET.peers.get('p-odd');
    return ['fz', 'fx', 'hz', 'hx', 'tz'].map((k) => got[k] ?? null)
      .map((v) => (typeof v === 'string' ? v.length : v));
  };
  out.odd = [{}, { fz: 1, hz: 2 }, { fz: 0, hz: 3 }, { fz: '1', hz: 1.5 },
    { fx: 'A'.repeat(500), hx: 'A'.repeat(900) }, { fx: 7, hx: ['A'], tz: {} },
    { tz: 'abcdefg' }].map(raw);
  // seen 은 처음 본 때와 값이 바뀐 때만
  seen.length = 0; const at = (tz) => g.peer('toy',
    { ...g.presOf(g.save(0)), ...(tz ? { tz } : {}) });
  at('one'); at('one'); at('two'); at(null); at(null); out.seen = seen.slice();
  return out;
"""


@pytest.fixture(scope="module")
def sends() -> Any:
    return _play(_SENDS, "village sends")


def test_a_plain_player_sends_nothing_new(sends: Any) -> None:
    """새것을 안 가진 사람이 보내는 칸은 앞 판과 같다 — 새 칸은 null 로도 안 실린다."""
    new = {"fz", "fx", "hz", "hx", "tz"}
    assert sends["plain"] and not new & set(sends["plain"])
    assert sends["unsent"] == []


def test_a_sent_key_is_wiped_not_forgotten(sends: Any) -> None:
    """보낸 적 있는 칸은 없앨 때 null 로 지운다 — 끊긴 사이에 없앴어도, 5초마다 온 칸을 다시 보낼
    때에도."""
    assert (sends["sent"], sends["same"], sends["cleared"]) == ({"tz": "abc"}, {}, {"tz": None})
    assert sends["room"] is False and sends["refresh"] is True


def test_a_wider_place_is_the_same_next_door(sends: Any) -> None:
    """2단계 밭 144칸과 새 벽지 · 새 바닥 · 새 가구 · 방 끝 칸의 가구가 이웃에게 그대로 보이고
    막힌다."""
    assert sends["wide"] == {"fa": 168, "fz": 2, "fx": 120, "hz": 2, "hx": 2 + 4 * 2}
    assert sends["farm"] == [2, True]
    assert sends["house"] == [2, 6, 5, True, True]
    assert sends["less"] == [True] * 4 and sends["after"] == []


def test_odd_fields_are_dropped_one_by_one(sends: Any) -> None:
    """[fz, fx 길이, hz, hx 길이, 시험 칸 길이]."""
    none = None
    assert sends["odd"] == [
        [none, none, none, none, none],
        [1, none, 2, none, none],
        [none, none, none, none, none],
        [none, none, none, none, none],
        [none, 120, none, 402, none],
        [none, none, none, none, none],
        [none, none, none, none, 4],
    ]


def test_a_neighbour_change_is_told_once(sends: Any) -> None:
    """[사람, 값, 앞 값, 처음 봄] — 같은 값이 다시 오면 부르지 않고, 걷힌 때는 null 로 부른다."""
    assert sends["seen"] == [
        ["toy", "one", None, True],
        ["toy", "two", "one", False],
        ["toy", None, "two", False],
    ]


# ---- 2단계 판에서 손 쓰기 -------------------------------------------------------------

_HANDS = r"""
  const { scenes: Sc, S, input: In, deco: De, draw: Dr, house: Ho, farm: Fa } = g, out = {};
  S.save = g.save(2); S.save.inv = { plant: 2, teddy: 2 }; Dr.encSave();
  Sc.enter('f:me', 1, 10, 3); In.setTool(1); g.stand(26, 16); now += 1000;
  In.clickWorld(27 * 16 + 8, 16 * 16 + 8);
  out.hoe = S.save.farm.t.map((v, i) => (Fa.tTill(v) ? i : -1)).filter((i) => i >= 0);
  // 밭 흙은 그 칸에 그려진다 · 밭 안에는 바닥 앉기가 안 된다
  Dr.snapCamera(); out.soil = g.frame().filter((l) => l[1] === 'drawImage' &&
    g.ART.soil.includes(l[2])).map((l) => [l[3] / 16, l[4] / 16]);
  g.stand(27, 16); told = []; g.sit.sitFloor(); out.floor = [S.me.po, told.length]; g.stand(27, 18);
  g.sit.sitFloor(); out.out = S.me.po; S.me.po = 0;
  Sc.enter('h:me', null, null, 1); out.come = Sc.meTile(); told = []; g.sit.sitFloor();
  out.door = S.me.po;
  g.stand(9, 5); S.deco.on = true; S.save.house.items = [];
  const take = (t) => { S.save.inv[t]--; S.deco.hold = { t, r: 0, from: 'inv' }; };
  take('plant'); De.decoClick(18, 9, [18 * 16 + 8, 9 * 16 + 8]);
  out.corner = [S.save.house.items, Sc.blocked(18, 9), !!S.deco.hold];
  // 예순 개를 넘겨 놓고, 백 개에서 멈춘다
  const many = (n) => Array.from({ length: n }, () => ({ t: 'rug', x: 1, y: 2, r: 0 }));
  S.save.house.items = many(60); take('teddy'); De.decoClick(12, 6, [12 * 16 + 8, 6 * 16 + 8]);
  out.more = S.save.house.items.length;
  S.save.house.items = many(100); told = []; take('teddy');
  De.decoClick(12, 6, [12 * 16 + 8, 6 * 16 + 8]); out.full = [S.save.house.items.length, told];
  return out;
"""


@pytest.fixture(scope="module")
def hands() -> Any:
    return _play(_HANDS, "village hands")


def test_the_hoe_tills_the_tile_under_it(hands: Any) -> None:
    """넓힌 밭의 끝 칸 (27, 16) — 저장의 143번째 칸이 갈리고 그 칸에 그려진다."""
    assert hands["hoe"] == [143] and hands["soil"] == [[27, 16]]


def test_the_floor_rules_know_the_wider_place(hands: Any) -> None:
    """넓힌 밭 안과 넓힌 집의 문 앞에는 앉지 못하고, 밭 밖에는 앉는다."""
    assert hands["floor"] == [0, 1] and hands["out"] == 1
    assert hands["come"] == [9, 9] and hands["door"] == 0


def test_the_last_tile_of_the_wider_room_takes_a_plant(hands: Any) -> None:
    items, shut, held = hands["corner"]
    assert items == [{"t": "plant", "x": 18, "y": 9, "r": 0}] and shut is True and held is False


def test_the_wider_house_holds_a_hundred(hands: Any) -> None:
    assert hands["more"] == 61
    count, told = hands["full"]
    assert count == 100 and len(told) == 1 and "100개까지" in told[0]
