# Purpose: 텃밭마을 집 꾸미기에서 보이는 가구의 몸 어디를 눌러도 그 가구가 들리는지 본다.

"""게임 문서의 꾸미기 누르기(`frontend/village/input.js` 의 `clickWorld` → `feats/deco.js` 의
`decoClick` → `rules/house.js` 의 `pickItem`)를 node 에서 점 캔버스(`test_village_scene_table.py` 의
`CANVAS_JS`)에 구운 실제 가구 그림으로 돌린다. 점마다 무엇이 보이는지는 이 시험이 그리기 차례(벽 ·
깔개는 목록 차례, 그 위에 단단한 것을 밑동 줄 차례)로 따로 칠해 셈한다.

- **그림 상자**: 표에 있는 모든 가구의 그림은 몸 상자(`bodyBox` — 칸 위로 `up` 만큼 솟음)에 테두리
  한 점씩을 더한 크기다. 가구가 늘어도 이 시험이 표를 훑는다.
- **홀로 놓인 가구**: 좌우 두 방향 모두 그림의 몸 어느 점을 눌러도 들린다.
- **여럿이 놓인 방**(처음 집 · 키 큰 것이 앞뒤로 겹친 집): 단단한 것이 보이는 점은 그것, 벽 · 깔개가
  보이는 점은 그 칸에 단단한 것이 없으면 그것이 들린다. 칸으로 들리던 점은 하나도 안 들리게 되지
  않는다.
- **보이기**: 마우스를 올리면 금빛 테가 솟은 몸까지 두른다. 집은 가구는 올린 자리가 없을 때(손가락 ·
  아직 움직이지 않은 마우스) 있던 자리에 비쳐 보여 들린 줄을 알고, 마우스가 움직이면 따라간다.
- **집은 점 그대로**: 비친 그림은 집은 점이 마우스에 붙은 채 따라온다 — 한 점 움직여도 튀지 않고,
  아홉 가구 모두 몸의 어디를 집었든 같은 점을 다시 누르면 제자리에 놓인다.
- **집 단계마다**: 든 가구는 그 단계의 방 끝까지 가고, 비친 자리와 놓이는 칸이 같다.
- **끌어다 놓기**(손가락): 누른 채 한 칸 넘게 끌었다 떼면 그 자리에 놓인다. 못 놓는 자리면 든 채로
  그 자리에 비쳐 보이고, 판 위에서 떼면 있던 자리에 비쳐 보인다. 톡 치기(한 칸 안)는 집기만 한다.
  마우스는 떼어도 들고 있다.
- **누르기**: 처음 집의 아홉을 몸의 위 · 가운데 · 아래에서 `clickWorld` 로 누르면 그것이 들리고,
  글쇠 길(칸만 줌)은 앞 칸의 가구를 그대로 집는다.
- **꾸미는 동안의 카메라**: 벽 줄 ~ 문 앞 줄이 가장자리 칸의 반까지라도 들어오면 어디에 서 있든
  방 가운데(벽 줄 위로 솟은 그림의 위 끝이 잘리면 그만큼 위)를 보고, 그만큼도 안 되는 낮은 창 ·
  좁은 창에서는 나를 따라가 벽 앞에 서면 벽 줄이 다 보인다.

겹침 · 빈 점의 손 셈 벡터는 `village_house.json` 의 `pick` 이고, 실제 화면에서 마우스 · 손가락으로
누르는 것은 저장소 밖 하네스(`deco_pick.py`)가 본다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"

# 키 큰 것이 앞뒤로 겹친 집 — [이름, x, y, 뒤집음]. 책장 뒤 액자, 책장 앞 책장, 스탠드 뒤 의자,
# 위아래로 맞붙은 깔개 둘과 그 위 탁자 · 소파, 옆으로 붙은 화분 · 어항.
# 목록 차례는 일부러 앞뒤와 어긋나게 둔다
CROWDED = [
    ["shelf", 1, 3, 0],
    ["shelf", 1, 2, 1],
    ["frame", 1, 1, 0],
    ["clock", 4, 1, 0],
    ["lamp", 4, 3, 0],
    ["chair", 4, 2, 1],
    ["table", 7, 5, 0],
    ["rug", 6, 6, 0],
    ["rug", 6, 4, 0],
    ["bowl", 9, 5, 0],
    ["plant", 10, 5, 0],
    ["teddy", 10, 4, 0],
    ["sofa", 8, 6, 1],
    ["bed", 8, 2, 0],
]

_RUNNER = (
    CANVAS_JS
    + r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const { S, SC, UI, V, holdStage } = await import(input.game + 'state.js');
  const Scenes = await import(input.game + 'scenes.js');
  const Draw = await import(input.game + 'draw.js');
  const Input = await import(input.game + 'input.js');
  const Deco = await import(input.game + 'feats/deco.js');
  const H = await import(input.game + 'rules/house.js');
  const { HOUSE_STAGES } = await import(input.game + 'rules/stages.js');
  const Art = await import(input.game + 'art/furniture.js');
  const { PAL } = await import(input.game + 'palette.js');
  for (const k of Object.keys(UI)) UI[k] = () => false;
  // 그리기가 부르는 그림 붙이기 · 테 두르기만 적는 붓. 다음 프레임 · 시계는 흉내
  let calls = [], boxes = [], next = null, now = 1000;
  Object.defineProperty(globalThis, 'performance', { value: { now: () => now } });
  globalThis.requestAnimationFrame = (f) => { next = f; return 1; };
  globalThis.matchMedia = () => ({ matches: false });
  UI.toast = (m) => { throw new Error(m); };
  const brush = {
    globalAlpha: 1, strokeStyle: '',
    drawImage(spr, x, y) { calls.push([spr, x, y, this.globalAlpha]); },
    strokeRect(...r) { boxes.push([this.strokeStyle, ...r]); },
    measureText: (text) => ({ width: text.length * 26 }),
    createRadialGradient: () => ({ addColorStop() {} }),
  };
  const ctx = new Proxy(brush, { get: (o, k) => (k in o ? o[k] : () => {}) });
  const bridge = { onHidden: () => {}, status: () => '', room: { send() {}, onMessage() {} } };
  const stage = { dataset: {}, width: 800, height: 600 };
  holdStage(stage, ctx, { width: 200, height: 150 }, ctx, bridge);
  Object.assign(V, { dpr: 1, cw: 800, ch: 600, S: 3 }); S.slowT = 1;
  SC.h = Scenes.buildHouse(); SC.h.grounds.set('0:0,0', {});
  S.sid = 'me'; S.owner = 'me'; S.scene = SC.h; S.sceneKey = 'h:me';
  Object.assign(S.me, { x: 5 * 16 + 8, y: 7 * 16 + 11 });
  const place = (rows) => rows.map(([t, x, y, r]) => ({ t, x, y, r }));
  const W = SC.h.w * 16, T = SC.h.h * 16;
  // 점마다 맨 나중에 칠해진 가구(목록 차례, 없으면 -1) — 그리기와 따로 셈한다
  const paint = (items) => {
    const top = new Int16Array(W * T).fill(-1), solid = (it) => H.FURN_BY[it.t].layer === 'solid';
    const foot = (it) => it.y + H.FURN_BY[it.t].h;
    const rows = [...items.filter((it) => !solid(it))];
    rows.push(...items.filter(solid).sort((a, b) => foot(a) - foot(b)));
    for (const it of rows) {
      const f = H.FURN_BY[it.t], c = Art.furnSprite(it.t, it.r), d = c.getContext('2d').d;
      const x0 = it.x * 16 - 1, y0 = (it.y + f.h) * 16 + 1 - c.height, k = items.indexOf(it);
      for (let j = 0; j < c.height; j++) for (let i = 0; i < c.width; i++) {
        const X = x0 + i, Y = y0 + j;
        if (X >= 0 && Y >= 0 && X < W && Y < T && d[(j * c.width + i) * 4 + 3] > 127) {
          top[Y * W + X] = k;
        }
      }
    }
    return top;
  };
  const pick = (h, X, Y) => {
    const it = H.pickItem(h, X + 0.5, Y + 0.5, Draw.furnDrawn);
    return it ? h.items.indexOf(it) : -1;
  };

  // 그림 크기 · 홀로 놓인 가구의 몸 점
  const fit = [], alone = [];
  for (const f of Object.values(H.FURN_BY)) for (const r of [0, 1]) {
    const it = { t: f.id, x: 3, y: f.layer === 'wall' ? 1 : 4, r }, h = { items: [it] };
    const b = H.bodyBox(it), c = Art.furnSprite(f.id, r);
    const want = [it.x * 16, it.y * 16 - f.up, f.w * 16, f.h * 16 + f.up];
    const fits = c.width === b.w + 2 && c.height === b.h + 2;
    fit.push([f.id, fits && JSON.stringify([b.x, b.y, b.w, b.h]) === JSON.stringify(want)]);
    const top = paint([it]); let seen = 0, missed = 0;
    for (let i = 0; i < top.length; i++) if (top[i] === 0) {
      seen++; if (pick(h, i % W, Math.floor(i / W)) !== 0) missed++;
    }
    alone.push([f.id, r, seen, missed]);
  }

  // 방 하나를 점마다 — 보이는 것과 들리는 것
  const sweep = (items) => {
    const h = { items }, top = paint(items), bad = { seen: [], lost: [], other: [] };
    let solids = 0, moved = 0;
    for (let Y = 0; Y < T; Y++) for (let X = 0; X < W; X++) {
      const see = top[Y * W + X], got = pick(h, X, Y);
      const cell = H.itemAt(h, X >> 4, Y >> 4), was = cell ? items.indexOf(cell) : -1;
      const layer = (k) => (k < 0 ? null : H.FURN_BY[items[k].t].layer);
      if (layer(see) === 'solid') { solids++; if (got !== see) bad.seen.push([X, Y, see, got]); }
      else if (see >= 0 && layer(was) !== 'solid') {
        if (got !== see) bad.seen.push([X, Y, see, got]);
      } else if (got !== was) bad.other.push([X, Y, was, got]);
      if (was >= 0 && got < 0) bad.lost.push([X, Y, was]);
      if (got !== was) moved++;
    }
    for (const k of Object.keys(bad)) bad[k] = bad[k].slice(0, 5);
    return { ...bad, solids, moved };
  };

  // 실제로 누름 — 아홉 가구의 보이는 몸 위 · 가운데 · 아래, 글쇠는 칸만
  S.save = { house: H.defaultHouse(), inv: {} }; S.deco.on = true;
  const lifted = (act) => {
    act(); const t = S.deco.hold && S.deco.hold.t; if (t) Deco.cancelHold();
    return t || null;
  };
  const presses = {};
  for (const name of S.save.house.items.map((it) => it.t)) {
    presses[name] = [0.08, 0.5, 0.92].map((part) => {
      const items = S.save.house.items, k = items.findIndex((it) => it.t === name);
      const cells = new Set(items.filter((it) => H.FURN_BY[it.t].layer === 'solid' && it.t !== name)
        .flatMap((it) => [...H.houseSolid({ items: [it] })]));
      // 깔개 위에 선 가구의 칸은 그 가구 몫이라 깔개의 점에서 뺀다
      const free = (i) => !cells.has(Math.floor(i / W / 16) * SC.h.w + ((i % W) >> 4));
      const mine = [...paint(items).entries()].filter(([i, v]) => v === k && free(i));
      const row = Math.floor(mine[Math.floor(mine.length * part)][0] / W);
      const line = mine.filter(([i]) => Math.floor(i / W) === row).map(([i]) => i % W);
      const x = line[line.length >> 1];
      return lifted(() => Input.clickWorld(x + 0.5, row + 0.5));
    });
  }
  // 집은 점을 그대로 다시 누름 — 아홉의 몸 네 귀퉁이 쪽과 가운데에서. 제자리가 아닌 것만 적는다
  const strayed = [], loud = UI.toast; let again = 0; UI.toast = () => {};
  const spots = () => JSON.stringify(S.save.house.items.map((it) => [it.t, it.x, it.y]).sort());
  for (const name of S.save.house.items.map((it) => it.t)) {
    const b = H.bodyBox(S.save.house.items.find((it) => it.t === name));
    for (const [u, v] of [[0.15, 0.15], [0.85, 0.15], [0.5, 0.5], [0.15, 0.9], [0.85, 0.9]]) {
      const at = [b.x + b.w * u, b.y + b.h * v], was = spots(); Input.clickWorld(...at);
      if (!S.deco.hold) continue;
      const got = S.deco.hold.t; again++; Input.clickWorld(...at);
      if (S.deco.hold) { strayed.push([got, at, null]); Deco.cancelHold(); }
      else if (spots() !== was) strayed.push([got, at, spots()]);
    }
  }
  UI.toast = loud;
  const keys = [[1, 2], [1, 1], [6, 5], [7, 2]].map((t) => lifted(() => Deco.decoClick(...t)));
  const chair = lifted(() => Input.clickWorld(6 * 16 + 8, 5 * 16 + 8));

  // 한 프레임 — 그 이름의 가구가 붙은 자리 [x, y, 진하기]들과 두른 테 [색 이름, x, y, 폭, 높이]들
  S.save.look = '00000'; S.save.farm = { t: [] };
  const frame = (name) => {
    calls = []; boxes = []; now += 16; if (!next) Draw.startLoops(); next(now);
    if (S.err) throw new Error('그리다 멈춤');
    const of = (spr) => spr === Art.furnSprite(name, 0) || spr === Art.furnSprite(name, 1);
    const tone = (c) => ['gold', 'placeOk', 'placeBad'].find((k) => PAL[k] === c) || c;
    const at = calls.filter(([spr]) => of(spr)).map(([, ...r]) => r);
    return { at, boxes: boxes.map(([c, ...r]) => [tone(c), ...r]) };
  };
  const shelf = S.save.house.items.find((it) => it.t === 'shelf');
  const b = H.bodyBox(shelf), top = [b.x + 10.5, b.y + 3.5], show = { body: [b.x, b.y, b.w, b.h] };
  S.hover = { x: top[0], y: top[1] }; show.over = frame('shelf');
  Input.clickWorld(...top); show.lifted = frame('shelf');
  S.hover = null; show.away = frame('shelf');
  S.hover = { x: top[0] + 1, y: top[1] }; show.nudged = frame('shelf');
  S.hover = { x: top[0] + 3 * 16, y: top[1] + 2 * 16 }; show.carried = frame('shelf');
  Deco.cancelHold(); S.hover = null; show.back = frame('shelf');
  S.deco.hold = { t: 'teddy', r: 0, from: 'inv' }; show.taken = frame('teddy');

  // 손가락 · 마우스로 끌기 — 캔버스가 듣는 사건을 차례로 준다. 배율 1 · 카메라 0 이라 화면 점이 곧
  // 세상 점이다
  const heard = {}, cv = { ...stage, focus() {} };
  cv.getBoundingClientRect = () => ({ left: 0, top: 0 });
  cv.addEventListener = (type, f) => { heard[type] = f; };
  holdStage(cv, ctx, { width: 200, height: 150 }, ctx, bridge);
  let over = cv; globalThis.addEventListener = () => {};
  globalThis.ResizeObserver = class { observe() {} };
  globalThis.document = { querySelector: () => null, elementFromPoint: () => over };
  Input.bindInput();
  UI.toast = (m) => { said.push(m); }; let said = [];
  const drag = (pointerType, from, to, on = cv) => {
    if (S.deco.hold) Deco.cancelHold();
    Object.assign(V, { S: 1, camX: 0, camY: 0 }); // 앞 프레임이 카메라를 옮겼다
    S.save.house = H.defaultHouse(); S.hover = null; said = []; over = cv;
    const ev = ([x, y]) => (
      { button: 0, pointerId: 7, pointerType, clientX: x, clientY: y, preventDefault() {} });
    heard.pointerdown(ev(from)); heard.pointermove(ev(to)); over = on;
    if (heard.pointerup) heard.pointerup(ev(to));
    if (pointerType !== 'mouse') heard.pointerleave(ev(to));
    const it = S.save.house.items.find((i) => i.t === 'shelf'), f = frame('shelf');
    return { tile: it ? [it.x, it.y] : null, held: !!S.deco.hold, at: f.at, boxes: f.boxes, said };
  };
  const onShelf = [26, 20], drags = {
    moved: drag('touch', onShelf, [26 + 48, 20 + 32]),
    jittered: drag('touch', onShelf, [26 + 6, 20 + 5]),
    refused: drag('touch', onShelf, [26 + 48, 10]),
    off: drag('touch', onShelf, [26 + 48, 20 + 32], {}),
    mouse: drag('mouse', onShelf, [26 + 48, 20 + 32]),
  };
  drag('touch', onShelf, onShelf); drags.hover = S.hover;
  Deco.cancelHold(); S.hover = null;

  // 집 단계마다 — 왼쪽 위 칸을 쥔 침대로 방의 오른쪽 아래 끝 칸을 누름: 비친 자리 · 테 · 놓인 칸
  const ends = HOUSE_STAGES.map(({ room }, z) => {
    S.save.house = { z, w: 0, f: 0, items: [] };
    S.deco.hold = { t: 'bed', r: 0, from: 'inv', grip: [8, 8] };
    const at = [(room.x + room.w) * 16 - 8, (room.y + room.h) * 16 - 8];
    S.hover = { x: at[0], y: at[1] }; const seen = frame('bed'); Input.clickWorld(...at);
    return { ...seen, placed: S.save.house.items.map((it) => [it.x, it.y]), up: H.FURN_BY.bed.up };
  });
  S.save.house = H.defaultHouse(); S.hover = null;

  // 꾸미는 동안 선 칸마다 보이는 자리 [왼쪽, 위, 오른쪽, 아래](세상 점) — 창은 배율 2, 판이 가린
  // 왼쪽 · 아래는 뺀다
  const eye = (cw, ch, insL, insB, spots) => spots.map(([x, y]) => {
    Object.assign(V, { S: 2, cw, ch, insL, insB });
    Object.assign(S.me, { x: x * 16 + 8, y: y * 16 + 11 }); Draw.snapCamera();
    return [V.camX + insL, V.camY, V.camX + V.vw, V.camY + V.vh - insB];
  });
  const corners = [[5, 7], [1, 2], [10, 2]];
  const eyes = {
    snug: eye(568, 262, 124, 31, corners), whole: eye(568, 310, 124, 31, corners),
    roomy: eye(568, 342, 124, 31, corners), low: eye(752, 220, 160, 31, corners),
    thin: eye(280, 600, 0, 130, corners),
  };
  return {
    boxes: fit, alone, presses, keys, strayed, again, drags, chair, show, eyes, ends,
    count: S.save.house.items.length,
    rooms: { first: sweep(H.defaultHouse().items), crowded: sweep(place(input.crowded)) },
    legal: H.settleItems(place(input.crowded)).length,
  };
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""
)


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 그림 · 방 · 누르기를 돌린 값."""
    stdin = json.dumps({"game": GAME_DIR.as_uri() + "/", "crowded": CROWDED})
    got = run_js_json(_RUNNER, what="village deco pick", stdin=stdin)
    assert isinstance(got, dict)
    return got


def test_every_furniture_drawing_fits_its_box(ran: dict[str, Any]) -> None:
    """표의 모든 가구 — 그림은 몸 상자에 테두리 한 점씩을 더한 크기이고, 상자는 칸 위로 up 만큼
    솟는다."""
    assert len(ran["boxes"]) >= 24
    assert [name for name, fits in ran["boxes"] if not fits] == []


def test_any_point_of_the_body_lifts_it(ran: dict[str, Any]) -> None:
    """홀로 놓인 가구는 좌우 두 방향 모두 몸의 어느 점을 눌러도 들린다."""
    assert all(seen > 40 for _, _, seen, _ in ran["alone"])
    assert [row for row in ran["alone"] if row[3]] == []


@pytest.mark.parametrize("room", ["first", "crowded"])
def test_what_is_seen_is_what_is_lifted(ran: dict[str, Any], room: str) -> None:
    """방의 모든 점 — 보이는 가구가 들리고, 아무것도 안 보이는 점은 칸으로 찾은 그대로이며, 칸으로
    들리던 점이 안 들리게 되지 않는다."""
    got = ran["rooms"][room]
    assert (got["seen"], got["other"], got["lost"]) == ([], [], [])
    assert got["solids"] > 2000 and got["moved"] > 500, "솟은 몸이 있는 방이어야 가른다"


def test_the_crowded_room_is_a_real_room(ran: dict[str, Any]) -> None:
    """겹친 집은 놓기 규칙을 모두 통과하는 집이다."""
    assert ran["legal"] == len(CROWDED)


def test_pressing_the_first_nine(ran: dict[str, Any]) -> None:
    """처음 집의 아홉을 보이는 몸의 위 · 가운데 · 아래에서 누르면 저마다 그것이 들린다."""
    assert ran["count"] == len(ran["presses"]) == 9
    assert ran["presses"] == {name: [name] * 3 for name in ran["presses"]}


def test_pressing_the_same_point_again_puts_it_back(ran: dict[str, Any]) -> None:
    """처음 집의 아홉을 몸의 다섯 곳에서 집어 그 점을 그대로 다시 누르면 모두 제자리에 놓인다."""
    assert ran["again"] >= 40
    assert ran["strayed"] == []


def test_the_key_way_looks_at_the_tile(ran: dict[str, Any]) -> None:
    """글쇠(칸만 줌)는 앞 칸의 가구 — 책장의 바닥 칸은 책장, 책장 몸이 솟은 벽 칸은 빈손.
    깔개 위 의자 칸의 한가운데(다리 사이)를 눌러도 의자다."""
    assert ran["keys"] == ["shelf", None, "chair", "lamp"]
    assert ran["chair"] == "chair"


def test_the_hover_box_wraps_the_whole_body(ran: dict[str, Any]) -> None:
    """책장의 솟은 몸에 마우스를 올리면 금빛 테가 바닥 칸이 아니라 몸 상자를 두른다."""
    x, y, w, h = ran["show"]["body"]
    assert ran["show"]["over"]["boxes"] == [["gold", x + 0.5, y + 0.5, w - 1, h - 1]]
    assert h > 16


def test_a_lifted_piece_stays_in_sight(ran: dict[str, Any]) -> None:
    """집은 책장은 있던 자리에 비쳐 보이고(손가락을 떼어도), 마우스가 움직이면 집은 점이 마우스에
    붙은 채 따라가며, 내려놓으면 다시 또렷하다. 창고에서 꺼낸 것은 있던 자리가 없어 올린 자리가
    있을 때만 보인다."""
    show = ran["show"]
    x, y, _, _ = show["body"]
    home = {"at": [[x - 1, y - 1, 0.75]], "boxes": [["placeOk", 16.5, 32.5, 31, 15]]}
    assert show["lifted"] == show["away"] == show["nudged"] == home
    assert show["carried"]["at"] == [[x + 3 * 16 - 1, y + 2 * 16 - 1, 0.75]]
    assert show["back"] == {"at": [[x - 1, y - 1, 1]], "boxes": []}
    assert show["taken"] == {"at": [], "boxes": []}


def test_a_held_piece_reaches_the_end_of_each_room(ran: dict[str, Any]) -> None:
    """집 단계마다 — 든 침대는 그 단계의 방 오른쪽 아래 끝까지 간다. 비친 자리와 놓인 칸이 같고 테는
    놓을 수 있다는 색이다."""
    assert [got["placed"] for got in ran["ends"]] == [[[9, 6]], [[13, 7]], [[17, 8]]]
    for got in ran["ends"]:
        ((x, y),) = got["placed"]
        assert got["at"] == [[x * 16 - 1, y * 16 - got["up"] - 1, 0.75]]
        assert got["boxes"] == [["placeOk", x * 16 + 0.5, y * 16 + 0.5, 31, 31]]


def test_the_room_stays_put_while_it_fits(ran: dict[str, Any]) -> None:
    """벽에 건 그림의 위 끝(8) ~ 문 앞 줄(128)이 100점만 보여도 카메라는 그 가운데(96, 68)에 서서,
    선 자리와 상관없이 위아래가 똑같이 잘린다."""
    assert ran["eyes"]["snug"] == [[16, 18, 176, 118]] * 3


def test_the_top_of_a_wall_picture_is_not_cut_for_nothing(ran: dict[str, Any]) -> None:
    """벽에 건 그림까지 들어올 만한 창에서는 그 위 끝(8)이 보이게 올려 보고, 넉넉한 창에서는 방
    가운데(96, 72) 그대로다 — 접은 놀이 단추가 덮는 아래쪽 가구를 더 가리지 않는다."""
    assert ran["eyes"]["whole"] == [[16, 8, 176, 132]] * 3
    assert ran["eyes"]["roomy"] == [[16, 2, 176, 142]] * 3


def test_the_eye_follows_me_when_the_room_does_not_fit(ran: dict[str, Any]) -> None:
    """79점만 보이는 낮은 창에서는 벽 앞에 서면 벽 줄이, 문 앞에 서면 문 앞 줄이 다 보인다. 폭이
    140점인 창에서는 선 쪽의 끝 칸이 다 보인다."""
    door, left, right = ran["eyes"]["low"]
    assert door[1] > 32 and door[3] >= 128
    assert left[1] == right[1] == 0 and left[3] == 79
    door, left, right = ran["eyes"]["thin"]
    assert left[0] <= 16 and right[2] >= 176


def test_a_finger_drags_and_drops(ran: dict[str, Any]) -> None:
    """책장을 (1,2) 에서 손가락으로 세 칸 오른쪽 · 두 칸 아래로 끌었다 떼면 (4,4) 에 놓인다.
    한 칸 안에서 뗀 톡 치기는 집기만 하고 있던 자리에 비쳐 보인다."""
    drags, (x, y, _, _) = ran["drags"], ran["show"]["body"]
    assert (drags["moved"]["tile"], drags["moved"]["held"]) == ([4, 4], False)
    assert (drags["jittered"]["tile"], drags["jittered"]["held"]) == (None, True)
    assert drags["jittered"]["at"] == [[x - 1, y - 1, 0.75]]


def test_a_refused_drop_stays_in_hand_where_it_was_let_go(ran: dict[str, Any]) -> None:
    """못 놓는 자리(벽)에서 떼면 글이 뜨고, 든 채로 그 자리에 빨간 테로 비쳐 보인다. 판 위에서 떼면
    놓지 않고 있던 자리에 비쳐 보인다."""
    refused, off = ran["drags"]["refused"], ran["drags"]["off"]
    home = [v - 1 for v in ran["show"]["body"][:2]]
    assert (refused["tile"], refused["held"]) == (None, True)
    assert refused["said"] == ["여기엔 놓을 수 없어요"]
    assert refused["at"][0][2] == 0.75 and refused["at"][0][:2] != home
    assert refused["boxes"][0][0] == "placeBad"
    assert (off["tile"], off["held"], off["said"]) == (None, True, [])
    assert off["at"] == [[*home, 0.75]]


def test_a_mouse_keeps_holding_after_the_button(ran: dict[str, Any]) -> None:
    """마우스는 끌었다 단추를 떼어도 놓지 않고 커서에 붙어 있다. 손가락을 떼면 올린 자리는 비운다 —
    든 가구의 마지막 자리는 그 가구가 지닌다."""
    mouse, (x, y, _, _) = ran["drags"]["mouse"], ran["show"]["body"]
    assert (mouse["tile"], mouse["held"]) == (None, True)
    assert mouse["at"] == [[x + 3 * 16 - 1, y + 2 * 16 - 1, 0.75]]
    assert ran["drags"]["hover"] is None
