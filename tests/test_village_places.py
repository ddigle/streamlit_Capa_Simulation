# Purpose: 텃밭마을의 단계마다 다른 농장 · 집 장면, 넓힌 몫 보내기, 기능이 거는 부품을 지킨다.

"""게임 문서(`frontend/village/`)를 node 에서 그대로 들여, 넓힌 농장 · 집에 서고 구경하는 일을
손으로 겪는다. 캔버스는 `test_village_scene_table.py` 의 점 캔버스, 부모 다리는 이 파일의 흉내다.

- **단계**: 단계 셋의 농장은 우리가 어떻게 서든 걸어서 닿을 곳에 모두 닿고, 넓힌 농장의 북쪽 띠는
  비어 있다. 처음부터 서 있는 등 · 덤불의 표(`START`)는 실제 장면과 같다.
- **장면**: 보이는 농장 · 집의 단계에 장면을 맞춘다 — 들 때, 선 채로 넓어진 때, 주인이 끊긴 동안.
- **덧땅**: 걷힌 칸의 등은 그림 · 막힘 · 빛이 함께 빠지고, 다른 농장으로 가면 앞 것이 안 남는다.
- **보내기**: 새 칸은 쓰는 사람에게만 있고, 한 번 보낸 칸은 없앨 때 null 로 지운다. 넓힌 밭 끝 칸 ·
  방 끝 칸 · 새 벽지 · 새 가구가 이웃 화면에 그대로 선다.
- **부품**(`addPart`): 가짜 부품으로 부르는 자리와 차례를 모두 본다 — 그리기 · 덧땅 · 누르기 ·
  글쇠 · 날 넘김. 농장의 앉는 자리와 사람의 차림 글자도 같은 길로 화면에 닿는다.
- **저장**: 넓힌 판을 열고 고쳐 쓰고 다른 곳의 판을 받아도, 적힌 글의 옛 자리에는 앞 판이 아는
  몫만 남고 게임 안에서는 한 밭 · 한 집이다. 가축은 오늘까지 세되 사람이 손댄 것으로 치지 않는다.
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
    "kit": "art/kit.js",
    "people": "art/people.js",
    "house": "rules/house.js",
    "farm": "rules/farm.js",
    "herd": "rules/herd.js",
    "decor": "rules/decor.js",
    "wide": "rules/wide.js",
    "saves": "rules/save.js",
    "pose": "rules/pose.js",
    "look": "rules/look.js",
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
const heard = {}; globalThis.ResizeObserver = class { observe() {} };
globalThis.addEventListener = (type, f) => { (heard[type] = heard[type] || []).push(f); };
const node = { style: { setProperty() {} }, classList: { add() {}, remove() {}, toggle() {},
  contains: () => false },
  setAttribute() {}, append() {}, focus() {}, addEventListener() {}, dataset: {}, hidden: true,
  offsetWidth: 1, getBoundingClientRect: () => ({ left: 0, top: 0, width: 800, height: 600 }) };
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
  for (const k of [...Object.keys(UI), 'talkKey']) UI[k] = () => false;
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
  // 빈 글도 없는 칸 — 처음부터 빈 글이면 칸째 안 싣고, 보낸 뒤 빈 글이 되면 null 로 지운다
  let blank = ''; N.addPres('ty', { put: () => blank, take: (v) => v });
  NET.last = {}; const b0 = g.tick(); blank = 'x'; const b1 = g.tick(); blank = '';
  const b2 = g.tick(); blank = 'x'; g.tick(); onConnection(false); blank = '';
  onConnection(true); const b3 = (NET.last = {}, g.tick());
  out.blank = ['ty' in b0, b1.ty, b2.ty, b3.ty, 'ty' in room];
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


def test_an_empty_text_is_no_key(sends: Any) -> None:
    """빈 글을 내는 칸은 없는 칸이다 — 한 번도 안 보냈으면 이름도 안 실리고, 보낸 뒤 빈 글이 되면
    (끊긴 사이에 그랬어도) null 로 지워 방에 빈 칸이 남지 않는다."""
    assert sends["blank"] == [False, "x", None, None, False]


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


# ---- 부품: 기능이 장면마다 거는 자리 -------------------------------------------------------

# 장면마다 하나씩, 어디나 하나 — 불린 것을 log 에 적고 reply 에 적힌 답을 낸다
_SPIES = r"""
  const { state: St, scenes: Sc, S, SC, NET, UI, ART, draw: Dr, net: N, input: In, people: Pe } = g;
  let log = [], reply = {}, fill = {}, po = null; // po 는 누르기를 물을 때의 내 자세
  const KINDS = ['under', 'list', 'over', 'lights', 'acts', 'hit', 'press', 'space', 'land', 'came',
    'frame', 'slow', 'day', 'taken'];
  for (const at of ['f', '*', 'h', 'v']) {
    const part = { at };
    for (const k of KINDS) part[k] = (...a) => {
      log.push([at, k, ...a]); if (k === 'press') po = S.me.po;
      if (at === 'f') lines.push(['part', k]);
      if (fill[k] && at === 'f') fill[k](...a);
      return reply[k];
    };
    St.addPart(part);
  }
  St.addPart({ at: '*' });
  const called = (k) => log.filter((l) => l[1] === k).map((l) => l[0]);
  let wall = Date.now(); Date.now = () => wall;
  const clock = (day, hour) => {
    wall = Date.UTC(2026, 0, 1) + day * 3e5 + Math.round(((hour - 6) / 20) * 3e5);
  };
"""

_DRAWS = (
    _SPIES
    + r"""
  const out = {}, D = 700, { shadowSprite } = g.kit;
  clock(D, 23); S.save.farm.day = D; S.save.farm.t[0] = g.farm.mkTile(1, 0, -1, 0);
  g.peer('near', g.presOf(g.save(0), { sc: 'f:me', x: 100, y: 200 })); Sc.enter('f:me', 1, 10, 3);
  g.stand(10, 9); Dr.snapCamera(); for (let i = 0; i < 4; i++) g.frame();
  // 한 프레임 — 그린 것과 부품이 불린 자리를 한 줄로
  fill.list = (L, shadows, t, people, at) => {
    out.listed = [L.some((d) => d.who === null), people.length, typeof at(null).x];
    L.push({ sy: S.me.y + 1, spr: ART.rock, x: S.me.x, y: S.me.y });
  };
  let seen = null; fill.lights = (o) => { seen = o.map((l) => l.slice()); };
  fill.frame = () => { out.frameAt = NET.peers.get('p-near').rx; };
  S.me.emo = { k: 'heart', until: now + 1000 }; NET.peers.get('p-near').rx = 60; log = [];
  g.frame();
  const me = Pe.charSprite(S.save.look, 3, 0, 0), name = (l) => {
    if (l[0] === 'part') return l[1];
    if (l[1] !== 'drawImage') return null;
    if ([...SC.f.grounds.values()].includes(l[2])) return 'ground';
    const at = [[ART.soil[0], 'soil'], [ART.soil[1], 'soil'], [shadowSprite(5, 2), 'shadow'],
      [me, 'me'], [ART.rock, 'rock'], [ART.emo.heart, 'emo']].find(([spr]) => spr === l[2]);
    return at ? at[1] : null;
  };
  const row = lines.map(name).filter(Boolean); out.row = row.filter((v, i) => v !== row[i - 1]);
  out.calls = Object.fromEntries(KINDS.map((k) => [k, called(k)])); out.lights = seen;
  out.step = [60 < out.frameAt, log.find((l) => l[1] === 'frame').slice(2).map((v) => typeof v)];
  // 낮에는 빛을 묻지 않는다. 마을 · 집에서는 그 장면의 것과 어디나 것만
  clock(D, 12); log = []; g.frame(); out.noon = called('lights');
  Sc.enter('v', 20, 14, 1); log = []; g.frame(); out.square = called('under');
  Sc.enter('h:me', null, null, 1); log = []; g.frame(); out.room = called('under');
  // 쓸 거리 — 부품이 더한 것도 가까이 가면 이름이 뜨고 쓸 수 있다
  let opened = 0; Dr.ACT_KINDS.toy = { open: () => { opened++; } };
  fill.acts = (acts) => acts.push({ kind: 'toy', x: 6, y: 13, w: 1, h: 1, label: '장난감' });
  Sc.enter('f:me', 1, 10, 3); g.stand(6, 12); const near = Sc.nearestAct(); Sc.openAct(near.act);
  out.act = [near.label, opened, !!Sc.actAt(6, 13)];
  return out;
"""
)


@pytest.fixture(scope="module")
def draws() -> Any:
    return _play(_DRAWS, "village part draws")


def test_a_part_draws_in_its_turn(draws: Any) -> None:
    """땅 → under → 밭 흙 → list → 그림자 → 차례대로 세운 것(나 · 부품이 넣은 것) → over → 감정 표 →
    lights. 빛은 한 프레임에 한 번만 묻고, 쓸 거리는 이름표 자리를 나누기 앞(그림자 뒤)에 묻는다 — 쓸 거리 안내가
    내 이름표와 겹치면 올려 세우고 그 자리를 이웃 이름표가 비켜 간다."""
    assert draws["row"] == [
        *["frame", "ground", "under", "soil", "list", "shadow", "acts", "me", "rock", "over"],
        *["emo", "lights"],
    ]


def test_only_the_parts_of_this_place_are_called(draws: Any) -> None:
    calls = draws["calls"]
    for kind in ("frame", "under", "list", "over", "lights"):
        assert calls[kind] == ["f", "*"], kind
    for kind in ("hit", "press", "space", "land", "came", "slow", "day", "taken"):
        assert calls[kind] == [], kind
    assert draws["noon"] == []
    assert draws["square"] == ["*", "v"] and draws["room"] == ["*", "h"]


def test_a_part_sees_what_it_needs(draws: Any) -> None:
    """lights 는 장면의 빛 뒤 · 나의 빛 앞, list 는 사람까지 든 목록과 사람마다의 자리를, frame 은
    이웃이 한 걸음 옮긴 뒤의 자리를 받는다."""
    assert draws["lights"] == [[67, 90, 30], [119, 90, 30], [120, 119, 40]]
    assert draws["listed"] == [True, 1, "number"]
    assert draws["step"] == [True, ["number", "number"]]


def test_a_part_can_add_something_to_use(draws: Any) -> None:
    assert draws["act"] == ["장난감", 1, True]


_LANDS = (
    _SPIES
    + r"""
  const out = {}, text = (v) => (typeof v === 'string' ? v : null);
  for (const key of ['ta', 'tb', 'tc']) N.addPres(key, { put: () => null, take: text, land: 1 });
  N.addPres('td', { put: () => null, take: text });
  const { mkTile } = g.farm, own = (sv, more) => g.peer('own', g.presOf(sv, more));
  const of = (f) => { log = []; f(); return called('land').length; };
  const a = { ta: 'a', tb: 'a', tc: 'a', td: 'a' }, b = { ta: 'b', tb: 'b', tc: 'b', td: 'b' };
  own(g.save(0), a); g.peer('else', g.presOf(g.save(0), a));
  // 들 때 — came 은 새 장면에서, 나는 아직 앞 자리. 그다음 land 가 빈 덧땅을 받는다
  const was = [S.me.x, S.me.y]; fill.came = () => {
    out.came = [S.scene === SC.f, S.me.x === was[0] && S.me.y === was[1]];
  };
  fill.land = (o, z) => { out.bare = [o.solid.size, o.free.size, o.fence.length, z]; };
  log = []; Sc.enter('f:own', 1, 10, 3); out.enter = log.map((l) => l.slice(0, 2).join());
  fill = {};
  out.times = {
    three: of(() => own(g.save(0), b)), same: of(() => own(g.save(0), b)),
    other: of(() => own(g.save(0), { ...b, td: 'c' })),
    crops: of(() => { const s = g.save(0); s.farm.t[3] = mkTile(1, 0, 1, 1); own(s, b); }),
    gone: of(() => own(g.save(0))), wider: of(() => own(g.save(1), a)),
    next: of(() => g.peer('else', g.presOf(g.save(0), b))),
    village: (Sc.enter('v', 38, 11, 2), of(() => own(g.save(1), b))),
  };
  // 땅이 바뀌어 내 칸이 막히면 비켜 선다
  Sc.enter('f:own', 1, 10, 3); g.stand(6, 12);
  fill.land = (o) => o.solid.add(12 * S.scene.w + 6); own(g.save(1), a);
  out.pushed = [Sc.meTile(), Sc.blocked(6, 12), Sc.blocked(...Sc.meTile())]; fill = {};
  // 다른 곳에서 이어 한 판 — 보낼 글을 새로 지은 뒤 taken, 그다음 땅
  let load = null; S.srv = { first: () => false, onLoad: (f) => { load = f; }, onLast() {},
    read: () => null, write: () => true, state: () => 'ok' };
  Dr.watchSave(); Sc.enter('f:me', 1, 10, 3); const other = g.save(0, { v: 2 });
  other.farm.t[5] = mkTile(1, 0, 2, 1); let held = null;
  const want = g.wide.sendFarm(other).fa; log = [];
  fill.taken = () => { held = S.farmEnc === want; }; load(JSON.parse(JSON.stringify(other)));
  out.taken = [held, log.filter((l) => l[0] === 'f').map((l) => l[1])];
  Sc.enter('v', 38, 11, 2); log = []; load(JSON.parse(JSON.stringify(other)));
  out.away = [called('taken'), called('land')];
  // 날 — 0.5초마다 부르지만 바뀐 때 한 번. 어디에 있든, 시계가 뒤로 가도
  const D = 700, days = (d) => {
    clock(d, 12); log = []; for (let i = 0; i < 3; i++) Dr.checkDay();
    return log.map((l) => l.slice(0, 1).concat(l.slice(2)));
  };
  S.save.farm.day = D; out.days = [D, D + 1, D, D + 9].map(days);
  S.slowT = 0; S.raf = 1; log = []; Dr.startLoops(); out.slow = called('slow');
  return out;
"""
)


@pytest.fixture(scope="module")
def lands() -> Any:
    return _play(_LANDS, "village part lands")


def test_entering_empties_first_then_lays_the_land(lands: Any) -> None:
    assert lands["came"] == [True, True]
    assert lands["enter"][:4] == ["f,came", "*,came", "f,land", "*,land"]
    assert lands["bare"] == [0, 0, 0, 0]


def test_the_land_is_laid_once_however_many_fields_change(lands: Any) -> None:
    """부품 둘이 들으니 한 번이 2 다. 같은 값 · 땅을 안 바꾸는 칸 · 작물 · 다른 사람 · 마을에 있을
    때는 짓지 않는다."""
    want = {"three": 2, "same": 0, "other": 0, "crops": 0, "gone": 2, "wider": 2}
    assert lands["times"] == want | {"next": 0, "village": 0}


def test_a_visitor_steps_aside_for_new_ground(lands: Any) -> None:
    tile, shut, stuck = lands["pushed"]
    assert tile != [6, 12] and shut is True and stuck is False


def test_another_save_tells_the_parts_before_the_land(lands: Any) -> None:
    """보낼 글 → taken → 덧땅. 밖에 있으면 taken 만 — 어느 장면의 부품이든 듣는다."""
    held, order = lands["taken"]
    assert held is True and order[:2] == ["taken", "land"] and order.count("land") == 1
    assert lands["away"] == [["f", "*", "h", "v"], []]


def test_a_new_day_is_told_once(lands: Any) -> None:
    """[장면, 날, 앞에 알린 날] — 켠 뒤 첫 번은 앞 날이 없다."""
    everyone = ["f", "*", "h", "v"]
    for got, (day, was) in zip(
        lands["days"], [(700, None), (701, 700), (700, 701), (709, 700)], strict=True
    ):
        assert got == [[at, day, was] for at in everyone]
    assert lands["slow"] == everyone


_PRESSES = (
    _SPIES
    + r"""
  const out = {}, cards = []; UI.card = (who) => cards.push(who); let bins = 0;
  UI.bin = () => { bins++; }; In.bindInput();
  const tap = (x, y) => {
    log = []; cards.length = 0; S.me.path = null; In.clickWorld(x * 16 + 8, y * 16 + 8);
    return { press: called('press').length, po: S.me.po, walks: !!S.me.path, cards: [...cards] };
  };
  const key = (code) => {
    log = []; for (const f of heard.keydown) f({ code, key: code, preventDefault() {} });
    return called('space');
  };
  Sc.enter('f:me', 1, 10, 3); now += 1000;
  // 빈 땅 — 부품이 먹으면 걷지 않고, 안 먹으면 걷는다
  g.stand(6, 12); reply.press = true; out.eaten = tap(9, 12);
  out.pressed = log.find((l) => l[1] === 'press').slice(2);
  reply.press = false; out.passed = tap(9, 12); out.asked = called('press');
  // 내 머리에 겹친 칸 — 거기 누를 것이 그려져 있으면 내 카드가 아니라 그것이다
  g.stand(6, 12); reply.press = true; out.mine = tap(6, 11); reply.hit = true;
  out.under = tap(6, 11);
  g.stand(6, 12); out.foot = tap(6, 12); reply.hit = false;
  // 밭 · 쓸 거리 · 자리를 누르면 부품에 묻지 않는다
  g.stand(11, 10); out.field = tap(12, 9).press; g.stand(9, 7); out.bin = [tap(9, 6).press, bins];
  S.farmOver.seats = g.pose.houseSeats({ items: [{ t: 'garden_chair', x: 3, y: 13, r: 0 }] },
    g.decor.FDECO_BY);
  g.stand(4, 13); out.seat = tap(3, 13); g.sit.standUp(); S.farmOver.seats = [];
  // Space — 쓸 거리 · 자리가 없을 때만
  g.stand(6, 12); reply.space = true; out.space = key('Space'); g.stand(9, 7);
  out.atBin = [key('Space'), bins];
  const chairAt = [{ t: 'garden_chair', x: 3, y: 13, r: 0 }];
  S.farmOver.seats = g.pose.houseSeats({ items: chairAt }, g.decor.FDECO_BY);
  g.stand(4, 13); S.me.dir = 2; out.atChair = [[key('Space'), S.me.po], [key('Space'), S.me.po]];
  S.farmOver.seats = [];
  // 앉은 동안 — 일어서기 앞에 한 번. 먹으면 앉은 채, 안 먹으면 일어서서 걷는다(다시 묻지 않는다)
  Sc.enter('v', 20, 14, 1); const seat = SC.v.seats[0], sitDown = () => {
    g.stand(seat.x, seat.y + 1); S.me.po = 0; g.sit.sitSeat(seat);
  };
  sitDown(); reply.press = true; out.sitEaten = [tap(seat.x, seat.y + 3), po];
  sitDown(); reply.press = false; out.sitPassed = [tap(seat.x, seat.y + 3), po];
  sitDown(); const shop = SC.v.acts.find((a) => a.kind === 'shop');
  out.sitFar = tap(shop.x, shop.y).press;
  return out;
"""
)


@pytest.fixture(scope="module")
def presses() -> Any:
    return _play(_PRESSES, "village part presses")


def test_a_part_may_take_the_press_before_walking(presses: Any) -> None:
    """빈 땅을 누르면 걷기 앞에 묻는다 — 세상 점 그대로. 먼저 먹은 부품에서 멈춘다."""
    assert presses["eaten"] == {"press": 1, "po": 0, "walks": False, "cards": []}
    assert presses["pressed"] == [9 * 16 + 8, 12 * 16 + 8]
    assert presses["passed"] == {"press": 2, "po": 0, "walks": True, "cards": []}
    assert presses["asked"] == ["f", "*"]


def test_what_a_part_drew_over_my_head_is_pressed_first(presses: Any) -> None:
    """내 몸이 덮은 바로 위 칸 — 부품이 거기 그린 것이 있으면 내 카드 대신 그것이 눌린다. 내 발 칸은
    늘 나다."""
    assert presses["mine"]["cards"] == ["me"] and presses["mine"]["press"] == 0
    assert presses["under"]["cards"] == [] and presses["under"]["press"] == 1
    assert presses["foot"]["cards"] == ["me"] and presses["foot"]["press"] == 0


def test_things_of_the_place_come_before_parts(presses: Any) -> None:
    assert presses["field"] == 0 and presses["bin"] == [0, 1]
    assert presses["seat"]["press"] == 0 and presses["seat"]["po"] == 2


def test_space_reaches_a_part_last(presses: Any) -> None:
    """쓸 거리 앞 · 의자 앞(앉기) · 앉은 채(일어서기)에서는 부품에 닿지 않는다."""
    assert presses["space"] == ["f"]
    assert presses["atBin"] == [[], 2]
    assert presses["atChair"] == [[[], 2], [[], 0]]


def test_a_seated_press_asks_once_before_standing_up(presses: Any) -> None:
    (eaten, sat), (passed, asked_at) = presses["sitEaten"], presses["sitPassed"]
    assert (eaten["press"], eaten["po"], eaten["walks"], sat) == (1, 2, False, 2)
    assert (passed["press"], passed["po"], passed["walks"], asked_at) == (2, 0, True, 2)
    assert presses["sitFar"] == 0


# ---- 농장의 자리 · 사람의 차림 -----------------------------------------------------------

_PEOPLE = r"""
  const { scenes: Sc, state: St, S, NET, UI, ART, draw: Dr, net: N, sit: Sit, people: Pe } = g;
  const out = {}, { houseSeats } = g.pose, { FDECO_BY } = g.decor,
    { writeLx, LX, personBox } = g.look;
  let items = [{ t: 'garden_chair', x: 3, y: 13, r: 0 }];
  St.addPart({ at: 'f', land(o) {
    o.seats = houseSeats({ items }, FDECO_BY);
    for (const it of items) o.solid.add(it.y * S.scene.w + it.x);
  } });
  Sc.enter('f:me', 1, 10, 3); g.stand(4, 13); const seat = Sit.seatAt(3, 13); Sit.sitSeat(seat);
  const spot = Sit.spotsOf([])(null); g.tick();
  out.sat = [S.me.po, room.se, spot.stand, seat.stand];
  Sc.refarm(); out.stays = [S.me.po, Sc.meTile()]; items = []; Sc.refarm();
  out.gone = [S.me.po, Sc.blocked(...Sc.meTile()), Sit.spotsOf([])(null).stand];
  // 차림 — 나는 wearEnc, 이웃은 받은 lx. 그림 · 누르는 상자 · 머리 위 글이 함께 바뀐다
  N.addPres('lx', { put: () => S.wearEnc,
    take: (v) => (typeof v === 'string' ? v : null) });
  const hat = (n) => writeLx(LX.map((k) => (k === 'hat' ? n : 0))), cards = [];
  UI.card = (who) => cards.push(who); Object.assign(S.me, { dir: 0 }); g.stand(6, 13);
  const drawn = (spr) => lines.some((l) => l[1] === 'drawImage' && l[2] === spr);
  const look = (lx) => {
    S.wearEnc = lx; cards.length = 0; const box = personBox(S.save.look, lx, 0);
    S.me.emo = { k: 'heart', until: now + 1e5 }; for (let i = 0; i < 4; i++) g.frame();
    const emo = lines.find((l) => l[1] === 'drawImage' && l[2] === ART.emo.heart)[4];
    g.input.clickWorld(S.me.x, S.me.y + box.y + 1);
    return { own: drawn(Pe.charSprite(S.save.look, 0, 0, 0, lx)), up: box.up, emo,
      cards: [...cards] };
  };
  out.plain = look(''); let tall = '';
  for (let n = 1; n < g.look.WEAR.hat.length; n++) {
    const a = personBox(S.save.look, hat(n), 0).up;
    if (a > personBox(S.save.look, tall, 0).up) tall = hat(n);
  }
  out.hat = look(tall); g.stand(1, 10);
  const there = g.presOf(g.save(0), { sc: 'f:me', x: 7 * 16 + 8, y: 13 * 16 + 11, lk: '22222' });
  g.peer('pal', { ...there, lx: tall }); for (let i = 0; i < 4; i++) g.frame(); cards.length = 0;
  g.input.clickWorld(7 * 16 + 8, 13 * 16 + 11 + personBox('22222', tall, 0).y + 1);
  out.pal = [drawn(Pe.charSprite('22222', 0, 0, 0, tall)), [...cards]];
  g.peer('pal', there); for (let i = 0; i < 4; i++) g.frame();
  out.bare = drawn(Pe.charSprite('22222', 0, 0, 0, ''));
  return out;
"""


@pytest.fixture(scope="module")
def people() -> Any:
    return _play(_PEOPLE, "village farm seats and wear")


def test_a_farm_chair_can_be_sat_on(people: Any) -> None:
    """농장에 놓은 의자에 앉고, 땅이 다시 지어져도 같은 의자면 앉은 채다. 의자가 없어지면 막히지
    않은 칸에 일어선다. 앉은 사람의 자리에는 일어설 칸이 딸려 온다."""
    po, seat, stand, want = people["sat"]
    assert po == 2 and seat == [3, 13] and stand == want
    assert people["stays"] == [2, [3, 13]]
    assert people["gone"] == [0, False, None]


def test_what_one_wears_shows_and_counts(people: Any) -> None:
    """모자를 쓰면 그 그림으로 그리고, 머리 위 표가 모자만큼 올라가고, 모자를 눌러도 나다. 이웃도
    같다. 안 쓴 사람은 앞과 같다."""
    plain, hat = people["plain"], people["hat"]
    assert plain["own"] and hat["own"] and hat["up"] > plain["up"]
    assert plain["emo"] - hat["emo"] == hat["up"] - plain["up"]
    assert plain["cards"] == hat["cards"] == ["me"]
    assert people["pal"] == [True, ["p-pal"]] and people["bare"] is True


# ---- 저장: 나눠 적고 붙여 읽기 -----------------------------------------------------------

_SAVES = (
    _SPIES
    + r"""
  const { wide: W, house: Ho, farm: Fa, saves: Sv } = g, out = {}, D = 700;
  const shelf = new Map(), KEY = Sv.SAVE_PREFIX + 'keykeykey', { store } = St;
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: {
    getItem: (k) => shelf.get(k) ?? null, setItem: (k, v) => { shelf.set(k, v); } } });
  store.ok = true; S.saveKey = 'keykeykey'; clock(D, 12);
  const flags = () => [S.dirty, S.hand], clean = () => { S.dirty = S.hand = false; };
  const rows = (h) => h.items.map((it) => [it.t, it.x, it.y, it.r].join()).sort().join(' ');
  const same = (a, b) => a.farm.z === b.farm.z &&
    JSON.stringify(a.farm.t) === JSON.stringify(b.farm.t)
    && ['z', 'w', 'f'].every((k) => a.house[k] === b.house[k]) && rows(a.house) === rows(b.house);
  // 게임 안 꼴의 2단계 판 — 새 벽지 · 새 바닥 · 새 가구, 방 끝의 화분, 밭 끝 칸까지
  const big = () => {
    const sv = g.save(2, { v: 2 }); sv.farm.day = D;
    sv.farm.t = sv.farm.t.map((_, i) => (i % 7 ? 0 : Fa.mkTile(1, 0, i % 3, 1)));
    sv.farm.t[143] = Fa.mkTile(1, 0, 2, 3);
    sv.house = { z: 2, w: 6, f: 5, items: [{ t: 'bed', x: 1, y: 2, r: 0 },
      { t: Ho.FURN_ALL[20].id, x: 12, y: 5, r: 0 }, { t: 'plant', x: 18, y: 9, r: 1 }] };
    return sv;
  };
  // 적힌 판의 꼴 — 옛 자리의 밭 칸 수 · 벽지 · 바닥과 나머지 자리
  const shape = (sv) => [sv.farm.z, sv.farm.t.length, sv.house.w < 4 && sv.house.f < 4,
    sv.wide && sv.wide.farm ? sv.wide.farm.t.length : 0, !!(sv.wide && sv.wide.house)];
  const text = (sv, gen) => JSON.stringify({ ...W.splitSave(sv), gen });
  // 열기 — 나눠 적힌 판이 한 밭 · 한 집으로 서고, 그대로 다시 적으면 같은 꼴이다
  shelf.set(KEY, text(big(), 5)); const fresh = Dr.loadSave();
  out.open = [fresh, same(S.save, big()), 'wide' in S.save, flags()];
  Dr.encSave(); Dr.farmChanged(); Dr.writeSave(); const kept = JSON.parse(shelf.get(KEY));
  out.kept = [shape(kept), same(W.joinSave(Sv.fixSave(kept), D), big()), kept.gen, flags()];
  // 넓힌 자리의 화분을 든 채 적음 — 제자리에 있는 것으로 친다
  Sc.enter('h:me', null, null, 1); S.deco.on = true;
  g.deco.decoClick(18, 9, [18 * 16 + 8, 9 * 16 + 8]); const held = S.deco.hold && S.deco.hold.t;
  Dr.writeSave(); out.held = [held, same(W.joinSave(Sv.fixSave(JSON.parse(shelf.get(KEY))), D),
    big())];
  g.deco.cancelHold(); S.deco.on = false;
  // 서버로 — 다리가 받는 판도 같은 꼴이다
  const sentOff = []; let load = null;
  S.srv = { first: () => false, onLoad: (f) => { load = f; }, onLast() {}, read: () => null,
    write: (sv, hand) => { sentOff.push([JSON.parse(JSON.stringify(sv)), hand]); return true; } };
  Dr.markDirty(); Dr.writeSave();
  out.server = [shape(sentOff[0][0]), same(W.joinSave(Sv.fixSave(sentOff[0][0]), D), big()),
    sentOff[0][1]];
  S.srv.read = () => JSON.parse(text(big(), 7)); S.save = null; Dr.loadSave();
  out.read = [same(S.save, big()), flags()];
  // 놀다가 넓힘 — 처음 크기로 연 판의 단계를 올리고 새 벽지를 바른다. 두 길 모두 나눠 적힌다
  const small = g.save(0, { v: 2 }); small.farm.day = D; Sc.enter('v', 38, 11, 2);
  for (const srv of [null, S.srv]) {
    S.srv = null; S.saveGen = 0; shelf.set(KEY, text(small, 9)); Dr.loadSave(); S.srv = srv;
    const plain = JSON.stringify(W.splitSave(S.save)) === JSON.stringify(S.save);
    S.save.farm.t = W.widenField(S.save.farm.t, 0, 1); S.save.farm.z = 1; Dr.farmChanged();
    S.save.house.z = 2; S.save.house.w = 7; Dr.houseChanged(); sentOff.length = 0; Dr.writeSave();
    (out.grown = out.grown || []).push([plain,
      shape(srv ? sentOff[0][0] : JSON.parse(shelf.get(KEY)))]);
  }
  // 처음 크기의 농장 · 집에 선 채 다른 곳에서 넓히고 꾸민 판이 온다 — 화면과 막힌 칸이 새 판의
  // 것이다
  fill.land = (o) => { for (const i of S.save.farm.deco.shut || []) o.solid.add(i); };
  Dr.watchSave(); const there = big(); there.farm.deco = { shut: [12 * 36 + 6, 20 * 36 + 33] };
  const come = (key, x, y) => {
    S.save = W.joinSave(Sv.fixSave(JSON.parse(text(small, 1))), D); Dr.encSave(); clean();
    Sc.enter(key, 1, 10, 3); g.stand(x, y); const was = [S.scene.w, S.scene.h];
    load(JSON.parse(text(there, 2))); const at = Sc.meTile();
    return { was, size: [S.scene.w, S.scene.h], fits: same(S.save, there), me: at, flags: flags(),
      stuck: Sc.blocked(...at) };
  };
  out.farmCame = { ...come('f:me', 6, 12), shut: [[6, 12], [33, 20],
    [4, 12]].map((t) => Sc.blocked(...t)) };
  out.homeCame = { ...come('h:me', 5, 7), shut: [[18, 9], [1, 2],
    [8, 2]].map((t) => Sc.blocked(...t)) };
  fill = {};
  // 가축 — 날이 바뀐 만큼 세고(새끼가 자람), 손댄 것은 아니다. 같은 날이면 아무 일도 없다
  const herd = (day) => ({ day, feed: 5, list: [[0, 3, 0, 0]], goods: [0, 0, 0] });
  Sc.enter('v', 38, 11, 2); S.save = W.joinSave(Sv.fixSave({ ...small, herd: herd(D - 2) }), D);
  clean();
  clock(D, 13); Dr.checkDay(); out.herd = [S.save.herd.day - D, S.save.herd.list[0][1], flags()];
  clean(); Dr.checkDay(); out.herdAgain = [S.save.herd.list[0][1], flags()];
  clock(D + 1, 13); let atDay = null; fill.day = () => { atDay = S.save.herd.list[0][1]; };
  S.save.farm.day = D + 1; Dr.checkDay(); out.herdNext = [atDay, flags()];
  // 받은 판의 가축도 부품이 듣기 앞에 오늘까지
  let told2 = null; fill.taken = () => { told2 = [S.save.herd.day - D, S.save.herd.list[0][1]]; };
  load({ ...JSON.parse(text({ ...small, farm: { ...small.farm, day: D + 1 } }, 3)),
    herd: herd(D - 1) });
  out.herdCame = [told2, flags()];
  load({ ...JSON.parse(text({ ...small, farm: { ...small.farm, day: D + 1 } }, 4)),
    herd: herd(D + 1) });
  out.herdSame = [told2, flags()]; delete S.save.herd; clean(); clock(D + 2, 13);
  S.save.farm.day = D + 2; fill = {}; Dr.checkDay(); out.noHerd = [!!S.save.herd, flags()];
  return out;
"""
)


@pytest.fixture(scope="module")
def saves() -> Any:
    return _play(_SAVES, "village wide saves")


# [밭 단계, 옛 자리의 밭 칸 수, 옛 자리의 벽지 · 바닥이 앞 판의 번호인가, 나머지 칸 수, 나머지 집]
_SPLIT = [2, 84, True, 60, True]


def test_a_wide_save_opens_whole_and_is_written_apart(saves: Any) -> None:
    """나눠 적힌 판을 열면 144칸 밭과 새 벽지 · 새 가구의 한 집이고, 고쳐 적어도 옛 자리에는 앞 판이
    아는 몫만 있다. 여는 것만으로는 손댄 표시가 안 선다."""
    assert saves["open"] == [False, True, False, [False, False]]
    shape, whole, gen, flags = saves["kept"]
    assert (shape, whole, gen, flags[0]) == (_SPLIT, True, 6, False)
    assert saves["held"] == ["plant", True]


def test_the_server_gets_the_same_shape(saves: Any) -> None:
    assert saves["server"] == [_SPLIT, True, True]
    assert saves["read"] == [True, [False, False]]


def test_growing_in_play_is_written_apart(saves: Any) -> None:
    """처음 크기의 판은 나눌 것이 없어 한 글자도 안 바뀌고, 놀다가 넓히고 새 벽지를 바르면
    브라우저에도 서버에도 나눠 적힌다."""
    assert saves["grown"] == [[True, [1, 84, True, 28, True]]] * 2


def test_a_wider_save_from_elsewhere_fits_the_place(saves: Any) -> None:
    """처음 크기에 선 채 2단계 판이 오면 — 장면 크기 · 막힌 칸이 새 판의 것이고, 막힌 칸에 서 있던
    나는 비켜 선다. 앞 판의 막힌 칸은 남지 않는다."""
    farm, home = saves["farmCame"], saves["homeCame"]
    assert (farm["was"], farm["size"], farm["fits"]) == ([28, 20], [36, 24], True)
    assert farm["shut"] == [True, True, False] and farm["me"] != [6, 12] and not farm["stuck"]
    assert (home["was"], home["size"], home["fits"]) == ([12, 9], [20, 11], True)
    assert home["shut"] == [True, True, False] and not home["stuck"]
    assert farm["flags"] == home["flags"] == [False, False]


def test_the_herd_is_counted_up_to_today(saves: Any) -> None:
    """이틀 밀린 병아리가 이틀 자라고, 부품은 다 센 뒤에 듣는다. 적을 것은 생기지만 사람이 손댄
    것이 아니다. 같은 날이면 다시 세지 않고, 가축이 없으면 아무 일도 없다."""
    assert saves["herd"] == [0, 5, [True, False]]
    assert saves["herdAgain"] == [5, [False, False]]
    assert saves["herdNext"] == [6, [True, False]]
    assert saves["herdCame"] == [[1, 5], [True, False]]
    assert saves["herdSame"] == [[1, 3], [False, False]]
    assert saves["noHerd"] == [False, [False, False]]
