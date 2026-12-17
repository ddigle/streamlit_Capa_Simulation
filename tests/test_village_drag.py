# Purpose: 텃밭마을을 꾸미는 동안의 끌기 · 글쇠 · 화면 밀기 · 손을 놓은 뒤의 테 · 켤 등을 지킨다.

"""게임 문서(`frontend/village/`)를 node 에서 그대로 들여 손놀림을 겪는다. 화면 · 부모 다리의 흉내는
`test_village_places.py` 의 것이고, 캔버스가 듣는 사건(`pointerdown` …)은 이 파일이 차례로 준다.

- **끌기**: 한 번의 누름은 누를 때 정한 갈래로 뗄 때까지 간다 — 빈손으로 물건을 누르면 그것을
  옮기고(화면은 안 밀림), 이미 든 채 누르면 8점 넘게 움직일 때 화면을 밀고 아니면 뗀 자리에 놓고,
  칸 꾸밈 붓이면 지나는 칸을 빠짐없이 칠한다. 그사이 손에 든 것이 바뀌면 떼어도 아무 일이 없다.
- **밀기**: 방이 다 들어온 축은 안 밀리고, 끝에서 자른 몫은 쌓이지 않으며, 다른 곳으로 가거나 다시
  켜면 처음 자리다.
- **비친 그림**: 걷거나 밀어도 마우스 아래에 남고, 글쇠로 하면 보는 쪽 앞 칸에 선다.
- **손을 놓은 뒤**: 마우스로 집은 뒤 그대로 Esc · Del · 다른 곳의 판으로 손을 놓으면 마우스를 움직일
  때까지 테가 없다(움직인 뒤 놓았으면 바로 선다).
- **글쇠로 놓기**: 네 방향 어디를 보든 바로 앞에 놓인다(왼쪽 · 위는 폭 · 깊이만큼 물린다).
- **꾸미기 몫**(`addDeco`): 농장 몫을 걸면 판 · 누르기 · 글쇠 · 그리기 · 저장 · 취소가 모두 그것을
  부르고, 걸지 않으면 농장은 지금 그대로다.
- **켠 등**: 아홉이 넘게 놓아도 켜진 여덟은 놓은 차례와 상관없이 같고, 이웃 화면과도 같다.

손가락을 떼는 사건의 실제 차례(뗌 → 떠남)와 잡아 두기는 저장소 밖 하네스(`deco_pick.py`)가 진짜
브라우저로 본다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from test_village_places import _SPIES, _play

PEOPLE = json.loads(
    (Path(__file__).parent / "fixtures" / "community" / "village_decor.json").read_text(
        encoding="utf-8"
    )
)["people"]

# 캔버스가 듣는 사건 · 손가락 하나 · 비친 자리. 배율 2 — 화면 2점이 세상 1점이다
_HANDS = (
    _SPIES
    + r"""
  const { deco: De, house: H, wide: W, decor: D } = g, out = {}, taps = {}, { V } = g;
  let over = null; const cv = { width: 800, height: 600, dataset: {}, style: {}, focus() {},
    getBoundingClientRect: () => ({ left: 0, top: 0 }), caught: [],
    setPointerCapture(id) { this.caught.push(id); },
    addEventListener(type, f) { taps[type] = f; } };
  St.holdStage(cv, pen('c'), { width: 200, height: 150 }, pen('l'), St.BRIDGE); over = cv;
  document.elementFromPoint = () => over; In.bindInput();
  const ev = (type, [x, y], more) => taps[type]({ button: 0, pointerId: 7, pointerType: 'touch',
    isPrimary: true, clientX: x, clientY: y, preventDefault() {}, ...more });
  // 화면 점 — 세상 점 (wx, wy) 이 지금 보이는 자리
  const scr = (wx, wy) => [(wx - V.camX) * V.S, (wy - V.camY) * V.S];
  const tileAt = (x, y, dx = 8, dy = 8) => scr(x * 16 + dx, y * 16 + dy);
  const cam = () => [V.camX, V.camY], gap = (a, b) => [a[0] - b[0], a[1] - b[1]];
  const hold = () => S.deco.hold && S.deco.hold.t, calm = () => { told = []; over = cv; };
  // 그린 테의 왼쪽 위 칸 — 든 것이 비친 자리
  const ghost = () => {
    g.frame(); const r = lines.filter((l) => l[0] === 'c' && l[1] === 'strokeRect');
    return r.length ? [(r[0][2] - 0.5) / 16, (r[0][3] - 0.5) / 16] : null;
  };
  // 단계 z 의 빈 방(가구 items) 에 서서 꾸미기를 켠다. size 는 창의 화면 점 크기
  const room = (z, items, size = [320, 200], at = [10, 6]) => {
    S.deco.hold = null; S.deco.on = false; S.save = g.save(z);
    S.save.house.items = items.map(([t, x, y, r = 0]) => ({ t, x, y, r }));
    Object.assign(V, { S: 2, dpr: 1, cw: size[0], ch: size[1], insL: 0, insB: 0 });
    Dr.encSave(); Sc.enter('h:me', null, null, 1); g.stand(...at); De.setDeco(true);
    Dr.snapCamera(); calm();
  };
  const where = (t) => S.save.house.items.filter((i) => i.t === t).map((i) => [i.x, i.y]);
"""
)

_DRAGS = (
    _HANDS
    + r"""
  // 빈손으로 물건을 누름 — 집어서 옮긴다. 넓은 방에서도 화면은 안 밀린다
  room(2, [['teddy', 10, 4]]); let was = cam();
  ev('pointerdown', tileAt(10, 4)); out.lift = [hold(), cv.caught.length];
  ev('pointermove', tileAt(12, 5)); ev('pointerup', tileAt(12, 5));
  out.carry = { at: where('teddy'), held: hold(), cam: gap(cam(), was), pan: S.deco.pan.slice() };
  // 든 채 새로 눌러 끎 — 화면이 손가락을 따라오고, 든 것은 그대로다
  room(2, [['teddy', 10, 4]]); ev('pointerdown', tileAt(10, 4)); ev('pointerup', tileAt(10, 4));
  ev('pointerleave', tileAt(10, 4)); was = cam(); const from = [200, 120];
  ev('pointerdown', from); ev('pointermove', [194, 115]); out.slip = gap(cam(), was);
  ev('pointermove', [160, 100]); out.slide = { cam: gap(cam(), was), held: hold() };
  const under = ghost(); ev('pointermove', [150, 96]); out.slide.ghost = [under, ghost()];
  ev('pointerup', [150, 96]); ev('pointerleave', [150, 96]);
  out.slide.end = [hold(), where('teddy'), told, ghost()];
  // 8점 안에서 떼면 뗀 자리에 놓는다
  const spot = tileAt(12, 6, 4, 8); ev('pointerdown', spot); out.down = hold();
  ev('pointermove', [spot[0] + 6, spot[1]]); ev('pointerup', [spot[0] + 6, spot[1]]);
  out.tap = [where('teddy'), hold(), told];
  // 빈손으로 빈 곳 — 밀기. 안에서 떼면 아무 일도 없다
  room(2, [['teddy', 10, 4]]); was = cam(); ev('pointerdown', [100, 150]);
  ev('pointerup', [104, 150]);
  out.empty = [gap(cam(), was), hold(), told]; ev('pointerdown', [100, 150]);
  ev('pointermove', [140, 150]); ev('pointerup', [140, 150]);
  out.emptySlide = [gap(cam(), was), hold(), told];
  // 끝을 넘겨 끌고 되돌아오면 곧바로 따라온다
  ev('pointerdown', [10, 10]); ev('pointermove', [310, 190]); out.edge = cam();
  ev('pointermove', [900, 600]); out.edge.push(...cam()); ev('pointermove', [880, 590]);
  out.backAtOnce = cam(); ev('pointerup', [880, 590]);
  // 꺼도 켜도 · 다른 데로 가도 민 자리는 처음으로
  De.setDeco(false); const follow = (Dr.snapCamera(), cam()); S.deco.pan = [30, 20];
  De.setDeco(true); Dr.snapCamera(); out.again = gap(cam(), follow); S.deco.pan = [30, 20];
  Sc.enter('v', 38, 11, 2);
  out.left = S.deco.pan;
  // 방이 다 들어온 창 — 얼마나 움직였든 뗀 자리에 놓는다. 세로만 안 들어온 창에서는 세로만 센다
  room(0, [['teddy', 5, 4]], [800, 600], [5, 6]); was = cam();
  ev('pointerdown', tileAt(5, 4)); ev('pointerup', tileAt(5, 4)); ev('pointerdown', tileAt(5, 4));
  ev('pointermove', tileAt(8, 5)); ev('pointerup', tileAt(8, 5));
  out.fits = [where('teddy'), hold(), gap(cam(), was), Dr.panAxes()];
  room(0, [], [340, 260], [5, 6]); was = cam(); ev('pointerdown', [100, 100]);
  ev('pointermove', [160, 160]); ev('pointerup', [160, 160]); out.snug = gap(cam(), was);
  room(2, [['teddy', 10, 4]], [800, 200]); out.tall = [Dr.panAxes()];
  ev('pointerdown', tileAt(10, 4)); ev('pointerup', tileAt(10, 4));
  const side = tileAt(10, 4); was = cam(); ev('pointerdown', side);
  ev('pointermove', [side[0] + 96, side[1] + 3]); ev('pointerup', [side[0] + 96, side[1] + 3]);
  out.tall.push(where('teddy'), gap(cam(), was)); ev('pointerdown', [200, 100]);
  ev('pointermove', [240, 70]); ev('pointerup', [240, 70]); out.tall.push(gap(cam(), was));
  // 놓지 않는 것들 — 거둠 · 판 위 · Esc · 둘째 손가락
  const held = (f) => {
    room(2, [['teddy', 10, 4]]); ev('pointerdown', tileAt(10, 4));
    ev('pointerup', tileAt(10, 4));
    ev('pointerdown', tileAt(12, 5)); f(); ev('pointerup', tileAt(12, 5)); const got =
      [where('teddy'), hold(), told]; if (S.deco.hold) De.cancelHold(); return got;
  };
  const second = { pointerId: 8, isPrimary: false };
  out.kept = { plain: held(() => {}), cancel: held(() => ev('pointercancel', tileAt(12, 5))),
    panel: held(() => { over = {}; }), esc: held(() => De.cancelHold()),
    swap: held(() => { S.save.inv.bowl = 1; De.takeFromInv('bowl'); }),
    second: held(() => { ev('pointerdown', tileAt(8, 7), second);
      ev('pointermove', tileAt(3, 7), second); ev('pointerup', tileAt(8, 7), second); }) };
  // 마우스 — 집은 누름은 떼어도 들고, 든 채 누르고 떼면 놓는다
  const mouse = { pointerType: 'mouse' }; room(2, [['teddy', 10, 4]]);
  ev('pointerdown', tileAt(10, 4), mouse); ev('pointermove', tileAt(12, 5), mouse);
  ev('pointerup', tileAt(12, 5), mouse); out.mouse = [hold(), ghost()];
  ev('pointerdown', tileAt(12, 5), mouse); ev('pointerup', tileAt(12, 5), mouse);
  out.mouse.push(where('teddy'));
  return out;
"""
)


@pytest.fixture(scope="module")
def drags() -> Any:
    return _play(_DRAGS, "village drags")


def test_a_press_on_a_thing_moves_the_thing(drags: Any) -> None:
    """누른 순간 들리고 손가락을 잡아 둔다. 끌었다 떼면 그 자리에 놓이고, 다 안 보이는 넓은 방에서도
    화면은 그대로다."""
    assert drags["lift"] == ["teddy", 1]
    assert drags["carry"] == {"at": [[12, 5]], "held": None, "cam": [0, 0], "pan": [0, 0]}


def test_dragging_with_full_hands_moves_the_view(drags: Any) -> None:
    """든 채 새로 눌러 끌면 — 8점까지는 그대로, 넘으면 누른 점부터 화면이 손가락을 따라온다. 든 것은
    손가락 아래 같은 칸에 비치고, 떼어도 놓이지 않는다."""
    assert drags["slip"] == [0, 0]
    assert drags["slide"]["cam"] == [20, 10] and drags["slide"]["held"] == "teddy"
    before, after = drags["slide"]["ghost"]
    assert before == after
    assert drags["slide"]["end"] == ["teddy", [], [], before]


def test_a_short_press_with_full_hands_drops_where_it_ends(drags: Any) -> None:
    """놓는 때는 누른 순간이 아니라 뗀 순간이고, 놓이는 자리는 뗀 점이다."""
    assert drags["down"] == "teddy"
    assert drags["tap"] == [[[12, 6]], None, []]


def test_an_empty_hand_on_the_floor_only_moves_the_view(drags: Any) -> None:
    assert drags["empty"] == [[0, 0], None, []]
    assert drags["emptySlide"] == [[-20, 0], None, []]


def test_the_view_stops_at_the_end_without_piling_up(drags: Any) -> None:
    """방의 왼쪽 위 끝에서 멈추고, 그 뒤로 더 끈 몫은 세지 않아 되돌아오면 바로 따라온다."""
    assert drags["edge"] == [0, 0, 0, 0]
    assert drags["backAtOnce"] == [10, 5]


def test_the_view_starts_over(drags: Any) -> None:
    assert drags["again"] == [0, 0]
    assert drags["left"] == [0, 0]


def test_a_room_that_fits_never_slides(drags: Any) -> None:
    """방이 다 들어온 창에서는(벽 끝이 조금 잘려도) 얼마나 움직였든 뗀 자리에 놓기다. 세로만 모자란
    창에서는 옆으로 끈 것은 안 세고 위아래로 끈 것만 민다."""
    assert drags["snug"] == [0, 0]
    assert drags["fits"] == [[[8, 5]], None, [0, 0], [False, False]]
    axes, placed, beside, down = drags["tall"]
    assert axes == [False, True]
    assert (placed, beside) == ([[13, 4]], [0, 0])
    assert down == [0, 15]


def test_what_left_the_hand_is_not_dropped(drags: Any) -> None:
    """거둔 손가락 · 판 위에서 뗌 · 누르는 사이 Esc 나 다른 것을 듦 — 떼어도 아무 일이 없다. 둘째
    손가락은 첫 손가락의 놓기를 흔들지 않는다."""
    kept = drags["kept"]
    assert kept["plain"] == kept["second"] == [[[12, 5]], None, []]
    assert kept["cancel"] == kept["panel"] == [[], "teddy", []]
    assert kept["esc"] == [[[10, 4]], None, []]
    assert kept["swap"] == [[[10, 4]], "bowl", []]


def test_a_mouse_lifts_and_drops_with_two_presses(drags: Any) -> None:
    assert drags["mouse"] == ["teddy", [12, 5], [[12, 5]]]


# ---- 비친 그림 · 글쇠 · 켠 등 · 비켜 서기 --------------------------------------------------

_KEYS = (
    _HANDS
    + r"""
  const steps = (n) => { for (let i = 0; i < n; i++) g.frame(); };
  const press = (code) => {
    for (const f of heard.keydown) f({ code, key: code, target: {}, preventDefault() {} });
  };
  // 걷는 동안 — 마우스는 그대로인데 화면이 흐른다. 비친 칸은 마우스 아래의 칸이다
  const mouse = { pointerType: 'mouse' }; room(2, [['teddy', 10, 4]]); steps(60);
  ev('pointerdown', tileAt(10, 4), mouse); ev('pointerup', tileAt(10, 4), mouse);
  const at = [222, 111]; ev('pointermove', at, mouse); const first = ghost(), cam0 = cam();
  const mine = () => [Math.floor((at[0] / V.S + V.camX) / 16),
    Math.floor((at[1] / V.S + V.camY) / 16)];
  In.keys.add('ArrowRight'); steps(70); In.keys.clear(); steps(90);
  out.walk = { moved: V.camX - cam0[0] > 32, first, now: ghost(), want: mine() };
  // 글쇠로 바꾸면 앞 칸에, 마우스를 움직이면 다시 마우스 아래에
  g.stand(10, 6); S.me.dir = 3; Dr.snapCamera(); S.deco.keys = true; const front = ghost();
  ev('pointermove', at, mouse); out.mind = [front, ghost(), mine(), S.deco.keys];
  // 네 방향 — 단단한 가구 모두가 바로 앞에 놓이고 내 칸과 안 겹친다
  out.front = []; const solids = H.FURN_ALL.filter((f) => f.layer === 'solid');
  for (const dir of [0, 1, 2, 3]) for (const f of solids) {
    room(2, []); S.me.dir = dir; S.save.inv = { [f.id]: 1 }; De.takeFromInv(f.id, true);
    const seen = ghost(); press('Space'); const [it] = S.save.house.items;
    const got = it && [it.x, it.y]; const x = it ? it.x : 0, y = it ? it.y : 0;
    const near = [y === 7, y + f.h === 6, x + f.w === 10, x === 11][dir];
    const side = dir < 2 ? x <= 10 && x + f.w > 10 : y <= 6 && y + f.h > 6;
    out.front.push([f.id, dir, !!it && near && side, JSON.stringify(seen) === JSON.stringify(got),
      told.length, hold()]);
  }
  // 앞 칸의 것을 글쇠로 집고, 돌아서서 글쇠로 놓는다. 목록 단추도 글쇠로 누르면 앞 칸에 비친다
  room(2, [['teddy', 11, 6]]); S.me.dir = 3; S.deco.keys = true; const box = ghost();
  S.hover = { x: 0, y: 0 };
  press('KeyE'); const taken = [hold(), S.hover, ghost()]; S.me.dir = 2; press('KeyE');
  out.keys = { box, taken, put: where('teddy'), hold: hold(), next: ghost() };
  S.deco.keys = false; S.save.inv = { bowl: 2 }; De.takeFromInv('bowl', true);
  const byKey = ghost();
  De.cancelHold(); De.takeFromInv('bowl', false); out.list = [byKey, ghost()]; De.cancelHold();

  // 등 열하나 — 놓은 차례를 섞어도, 이웃에게 건너가도 켜진 여덟이 같다
  const lamps = [['wall_lamp', 2, 1], ['string_lights', 5, 1], ['lamp', 1, 3], ['candles', 4, 3],
    ['moon_lamp', 7, 3, 1], ['paper_lamp', 2, 5], ['nightstand', 9, 5], ['fireplace', 12, 5],
    ['candles', 1, 7], ['lamp', 4, 7], ['wall_lamp', 9, 1]];
  const { furnSprite } = await import(input.urls.house.replace('rules/house.js',
    'art/furniture.js'));
  const night = (key) => {
    let seen = null; fill = {}; reply = {}; clock(700, 23); g.frame();
    const off = [], on = [];
    for (const l of lines) if (l[0] === 'c' && l[1] === 'drawImage') for (const [t] of lamps) {
      for (const r of [0, 1]) {
        if (l[2] === furnSprite(t, r, true)) off.push(t + l[3] + ',' + l[4]);
        else if (l[2] === furnSprite(t, r)) on.push(t + l[3] + ',' + l[4]);
      }
    }
    const glow = lines.filter((l) => l[0] === 'l' && l[1] === 'createRadialGradient')
      .map((l) => [l[2], l[3], l[6]].map((v) => Math.round(v * 100) / 100).join());
    const uniq = (a) => [...new Set(a)].sort();
    return { on: uniq(on), off: uniq(off), glow: glow.sort() };
  };
  const mix = [0, 5, 3, 9, 1, 10, 7, 2, 8, 6, 4].map((i) => lamps[i]);
  matchMedia = () => ({ matches: true });
  room(2, lamps, [800, 600]); De.setDeco(false); steps(90); const plain = night();
  S.save.house.items = mix.map(([t, x, y, r = 0]) => ({ t, x, y, r })); const mixed = night();
  const theirs = g.save(2); theirs.house.items = S.save.house.items;
  g.peer('lit', g.presOf(theirs)); Sc.enter('h:lit', 10, 6, 0); g.stand(10, 6); steps(90);
  const next = night(), dark = (it, x, y) => Dr.furnDrawn(it, x, y, new Set());
  out.lit = { plain, same: [mixed, next].map((n) => JSON.stringify(n) === JSON.stringify(plain)) };
  // 꺼진 촛대는 불꽃이 없다 — 그 점은 눌러도 안 들리고, 켜지면 들린다
  const candle = { t: 'candles', x: 4, y: 7, r: 0 }; let flame = null;
  for (let y = 90; y < 112 && !flame; y++) for (let x = 64; x < 80 && !flame; x++) {
    if (Dr.furnDrawn(candle, x + 0.5, y + 0.5) && !dark(candle, x + 0.5, y + 0.5)) flame = [x, y];
  }
  const lift = (n) => {
    room(2, [...lamps.slice(0, n), ['candles', 4, 7]], [800, 600]);
    De.decoClick(4, 6, [flame[0] + 0.5, flame[1] + 0.5]); return hold();
  };
  out.flame = [flame[1] < 112, lift(9), lift(3)];

  // 둘러막힌 칸 — 농장에서도 마을 출구까지 걸어갈 수 있는 칸으로 나온다
  const ring = AROUND.ring; out.ring = [];
  const open = (a, b) => !Sc.blocked(a, b);
  for (const [x, y] of AROUND.at) {
    S.save = g.save(0); Dr.encSave(); Sc.enter('f:me', 1, 10, 3); fill = {}; Sc.refarm();
    g.stand(x, y); const free = open(x, y);
    fill.land = (o) => { for (const [i, j] of ring) o.solid.add((y + j) * S.scene.w + x + i); };
    Sc.refarm(); const me = Sc.meTile();
    out.ring.push({ free, shut: ring.every(([i, j]) => !open(x + i, y + j)), same: open(x, y),
      me, enter: In.safeSpot(S.scene, x, y) });
  }
  fill = {}; Sc.refarm();
  // 둘레의 설 수 있는 칸만 여섯 · 닿으면 부르는 일
  const shut = [[7, 9], [7, 10], [7, 11], [6, 9], [6, 11], [5, 9]];
  g.stand(9, 10); fill.land = (o) => { for (const [x, y] of shut) o.solid.add(y * 28 + x); };
  Sc.refarm(); const near = In.around(4, 10, 3, 1); let ran = 0;
  out.around = [near.length, near.every(([x, y]) => open(x, y)), near[0]];
  In.walkTo(near, { run: () => { ran++; } }); out.run = [ran]; steps(150); out.run.push(ran);
  out.came = Sc.meTile(); In.walkTo([out.came], { run: () => { ran++; } }); out.run.push(ran);
  return out;
"""
)


@pytest.fixture(scope="module")
def keys() -> Any:
    return _play(f"const AROUND = {json.dumps(PEOPLE)};\n{_KEYS}", "village deco keys")


def test_the_ghost_stays_under_the_mouse_while_walking(keys: Any) -> None:
    walk = keys["walk"]
    assert walk["moved"] and walk["now"] == walk["want"] != walk["first"]


def test_the_last_one_used_places_the_ghost(keys: Any) -> None:
    """글쇠로 하던 동안은 보는 쪽 앞 칸, 마우스를 움직이면 그 아래."""
    front, under, want, by_key = keys["mind"]
    assert front == [11, 6]
    assert under == want and by_key is False


def test_the_key_puts_it_right_in_front(keys: Any) -> None:
    """단단한 가구 모두를 네 방향으로 — 비친 자리에 그대로, 내 칸과 안 겹치고 바로 앞에 놓인다."""
    assert len(keys["front"]) >= 4 * 20
    assert [row for row in keys["front"] if row[2:] != [True, True, 0, None]] == []


def test_the_key_lifts_and_puts(keys: Any) -> None:
    got = keys["keys"]
    assert got["box"] == [11, 6 - 6 / 16]
    assert got["taken"] == ["teddy", None, [11, 6]]
    assert (got["put"], got["hold"], got["next"]) == ([[9, 6]], None, [9, 6 - 6 / 16])
    assert keys["list"] == [[9, 6], None]


def test_the_same_eight_lights_burn_for_everyone(keys: Any) -> None:
    """(y, x) 차례로 앞의 여덟만 켜진 그림이고 빛을 낸다(나머지 하나는 내 둘레의 빛). 놓은 차례를
    섞어도, 이웃 화면에서도 같다."""
    plain = keys["lit"]["plain"]
    assert keys["lit"]["same"] == [True, True]
    assert (len(plain["on"]), len(plain["off"]), len(plain["glow"])) == (8, 3, 9)
    assert [name.rstrip("0123456789,-") for name in plain["off"]] == [
        "candles",
        "fireplace",
        "lamp",
    ]


def test_an_unlit_candle_is_pressed_as_it_looks(keys: Any) -> None:
    assert keys["flame"] == [True, None, "candles"]


def test_a_closed_in_spot_lets_me_out_on_the_farm(keys: Any) -> None:
    """선 칸은 비었어도 둘레 여덟이 막히면 마을에서 들어서는 칸으로 나온다. 그 칸에 들어서려는 때도
    같다."""
    for ring in keys["ring"]:
        assert (ring["free"], ring["shut"], ring["same"]) == (True, True, True)
        assert ring["me"] == ring["enter"] == [1, 10]


def test_walking_next_to_something_looks_at_open_tiles_only(keys: Any) -> None:
    """가까운 여섯이 모두 막혀도 그 너머의 빈칸으로 걸어가고, 닿은 때 맡긴 일을 한 번 부른다."""
    assert keys["around"] == [6, True, [5, 11]]
    assert keys["run"] == [0, 1, 2] and keys["came"] == [5, 11]


# ---- 손을 놓은 뒤의 테 -------------------------------------------------------------------

_RINGS = (
    _HANDS
    + r"""
  const mouse = { pointerType: 'mouse' }, steps = (n) => { for (let i = 0; i < n; i++) g.frame(); };
  const key = (code) => {
    for (const f of heard.keydown) f({ code, key: code, target: {}, preventDefault() {} });
  };
  // 빈손일 때 그린 테가 있나 — 올린 가구를 두른 금빛 테
  const ring = () => ghost() !== null;
  let load = null;
  // 깔개 위의 곰 인형을 마우스로 집고 손을 놓는다(go). moved 면 놓기 앞에 마우스를 조금 움직였다
  const lift = (go, moved) => {
    room(2, [['rug', 9, 3], ['teddy', 10, 4]]); const at = tileAt(10, 4);
    ev('pointerdown', at, mouse); ev('pointerup', at, mouse); const held = hold();
    if (moved) ev('pointermove', [at[0] + 1, at[1]], mouse);
    go(); const now = ring(); ev('pointermove', [at[0], at[1] + 1], mouse);
    return [held, hold(), now, ring()];
  };
  out.esc = lift(() => key('Escape')); out.del = lift(() => key('Delete'));
  out.moved = lift(() => key('Escape'), true);
  // 다른 곳에서 이어 한 판 — 곰 인형이 제자리에 있는 판
  S.srv = { first: () => false, onLoad: (f) => { load = f; }, onLast() {}, read: () => null,
    write: () => true, state: () => 'ok' };
  Dr.watchSave();
  out.take = lift(() => {
    const other = { ...JSON.parse(JSON.stringify(S.save)), v: 2 };
    other.house.items.push({ t: 'teddy', x: 10, y: 4, r: 0 }); load(W.splitSave(other));
  });
  S.srv = null;
  // 집고 마우스를 그대로 둔 채 걸어도 비친 그림은 마우스 아래에 남는다
  room(2, [['teddy', 10, 4]]); steps(60); const at = tileAt(10, 4);
  ev('pointerdown', at, mouse); ev('pointerup', at, mouse); const cam0 = cam();
  In.keys.add('ArrowRight'); steps(70); In.keys.clear(); steps(90);
  const mine = [Math.floor((at[0] / V.S + V.camX) / 16), Math.floor((at[1] / V.S + V.camY) / 16)];
  out.walk = { moved: V.camX - cam0[0] > 32, held: hold(), now: ghost(), want: mine };
  return out;
"""
)


@pytest.fixture(scope="module")
def rings() -> Any:
    return _play(_RINGS, "village deco rings")


def test_letting_go_without_moving_the_mouse_shows_no_ring(rings: Any) -> None:
    """[집은 것, 손에 남은 것, 놓은 바로 뒤의 테, 마우스를 움직인 뒤의 테] — 마우스로 집은 뒤 그대로
    Esc · Del · 다른 곳의 판으로 손을 놓으면 테가 없다가, 마우스를 움직이면 그 아래 가구에 선다."""
    for case in ("esc", "del", "take"):
        assert rings[case] == ["teddy", None, False, True], case


def test_letting_go_after_moving_the_mouse_shows_the_ring(rings: Any) -> None:
    assert rings["moved"] == ["teddy", None, True, True]


def test_the_ghost_follows_an_unmoved_mouse_while_walking(rings: Any) -> None:
    walk = rings["walk"]
    assert walk["moved"] and walk["held"] == "teddy" and walk["now"] == walk["want"]


# ---- 농장 꾸미기가 걸리는 자리 · 꾸미기 판 ------------------------------------------------

_OPS = (
    _HANDS
    + r"""
  const calls = [], note = (k, v) => (...a) => { calls.push([k, ...a]); return v; };
  const took = () => calls.splice(0), tabs = [{ id: 'ground', n: '땅' },
    { id: 'thing', n: '물건' }];
  const ops = { label: '농장 꾸미기', tabs: () => tabs,
    fill: (tab) => { calls.push(['fill', tab]); },
    hint: () => '', press: note('press', true), drag: note('drag'), dragEnd: note('dragEnd'),
    back: (h) => { calls.push(['back', h.t]); return h.from === 'room'; },
    stow: (h) => { calls.push(['stow', h.t]); }, keep: (c, h) => { calls.push(['keep', h.t]);
      c.inv[h.t] = 1; }, cursor: (c, sc, t) => { calls.push(['cursor', sc === SC.f, typeof t]); } };
  // 꾸미기 판 흉내 — 이 파일이 다시 들인 판의 DOM. UI.deco 는 바깥 흉내가 지웠으므로 새로 들인다
  const nodes = {}; class El {
    constructor() { this.kids = []; this.attrs = {}; this.cls = new Set(); this.style = {};
      this.classList = { add: (c) => this.cls.add(c), contains: (c) => this.cls.has(c),
        toggle: (c, on) => { if (on) this.cls.add(c); else this.cls.delete(c); } }; }
    set textContent(v) { this.text = v; this.kids = []; } append(...k) { this.kids.push(...k); }
    setAttribute(k, v) { this.attrs[k] = v; } focus() { El.focused = this; }
    getBoundingClientRect() { return { left: 0, top: 0, right: 800, bottom: 600 }; }
  }
  const bare = document.querySelector, made = document.createElement;
  const dom = (f) => {
    document.querySelector = (q) => (q === '#decoTabs .on'
      ? nodes['#decoTabs'].kids.find((b) => b.cls.has('on')) : (nodes[q] = nodes[q] || new El()));
    nodes['#stage'] = nodes['#stage'] || new El(); nodes['#stage'].style.setProperty = () => {};
    document.createElement = (t) => (t === 'canvas' ? made(t) : new El());
    try { return f(); } finally { document.querySelector = bare; document.createElement = made; }
  };
  const De2 = await import(input.urls.deco + '?again'), panel = UI.deco; UI.deco = () => false;
  const look = () => dom(() => {
    panel(); const n = (q) => (nodes[q] = nodes[q] || new El());
    return { shown: !n('#deco').hidden, open: !n('#decoBody').hidden,
      label: n('#deco').attrs['aria-label'] || null, button: n('#bDeco').text,
      tabs: !n('#decoTabs').hidden ? n('#decoTabs').kids.map((b) => [b.text,
        b.cls.has('on'), b.attrs['aria-pressed']]) : null,
      walls: [n('#decoWalls'), n('#decoFloors')].map((e) => !e.hidden), tab: S.deco.tab };
  });
  Object.assign(V, { S: 2, dpr: 1, cw: 800, ch: 600, insL: 0, insB: 0 });
  S.save = g.save(0); Dr.encSave(); Sc.enter('f:me', 1, 10, 3); g.stand(6, 11); S.me.dir = 2;
  // 걸지 않은 농장 — 꾸밀 것이 없다
  out.bare = [De.decoOps(), look().shown]; De.addDeco('f', ops); De2.addDeco('f', ops);
  out.where = [De.decoOps() === ops]; out.off = look(); S.deco.on = true; out.on = look();
  out.filled = took(); dom(() => nodes['#decoTabs'].kids[1].onclick({ detail: 0 }));
  out.picked = S.deco.tab; look(); took();
  El.focused = null; UI.deco = panel; dom(() => nodes['#decoTabs'].kids[0].onclick({ detail: 0 }));
  UI.deco = () => false; out.focus = [S.deco.tab, El.focused && El.focused.text]; took();
  S.deco.tab = 'gone'; out.lost = look().tab; took();
  // 걸면 — 그리기 · 글쇠 · 누르기가 모두 그 몫으로
  g.frame(); out.draw = took(); for (const f of heard.keydown) {
    f({ code: 'Space', key: ' ', target: {}, preventDefault() {} }); } out.space = took();
  In.clickWorld(100, 90); out.click = took(); g.frame(); took();
  // 저장할 사본에는 되돌려 세고, 취소 · 창고는 그 몫이 한다
  S.deco.hold = { t: 'well', r: 0, from: 'inv' }; let wrote = null;
  S.srv = { write: (v) => { wrote = v; return true; } }; Dr.markDirty(); Dr.writeSave();
  out.keep = [took(), wrote.inv, S.save.inv]; De.cancelHold(); out.cancel = took();
  S.deco.hold = { t: 'well', r: 0, from: 'room' }; De.cancelHold(); out.cancelled = took();
  S.deco.hold = { t: 'well', r: 0, from: 'room' }; De.stow(); out.stow = [took(), S.deco.hold];
  S.srv = null;
  // 농장 · 남의 농장 · 마을 · 집
  g.peer('far', g.presOf(g.save(0))); const at = (key) => {
    Sc.enter(key, ...(key[0] === 'h' ? [null, null, 1] : [20, 14, 1]));
    const o = De.decoOps(); return o && o.label; };
  out.where.push(...['f:me', 'f:far', 'v', 'h:me', 'h:far'].map(at)); took();
  Sc.enter('h:me', null, null, 1); S.deco.on = true; out.home = look(); S.deco.on = false;

  // 칸 꾸밈 붓 — 빨리 그어도 이어지고, 한 칸에 한 번이다
  Sc.enter('f:me', 6, 11, 2); De.setDeco(true); Dr.snapCamera(); took();
  const brush = () => { S.deco.hold = { t: 'fence', r: 0, from: 'inv', tile: 6 }; took(); calm(); };
  const cells = () => took().filter((c) => c[0] === 'drag').map((c) => c.slice(1));
  brush(); const was = cam(); ev('pointerdown', tileAt(5, 12));
  ev('pointermove', tileAt(5, 12, 12, 9));
  ev('pointermove', tileAt(9, 14)); ev('pointermove', tileAt(9, 11)); out.line = cells();
  ev('pointerup', tileAt(9, 11)); out.lineEnd = [took(), hold(), gap(cam(), was)];
  // 붓이 떨어짐 — 뗄 때까지 아무 일도 안 하고 화면도 안 밀린다
  brush(); ev('pointerdown', tileAt(5, 12)); took(); S.deco.hold = null;
  ev('pointermove', tileAt(9, 12)); out.dry = [cells(), gap(cam(), was)];
  ev('pointerup', tileAt(9, 12)); out.dryEnd = took();
  // 판 뒤로 지나감 — 안 보이는 칸은 안 깔고, 나온 데서 새로 잇는다. 거두어도 끝을 한 번 알린다
  brush(); ev('pointerdown', tileAt(5, 12)); over = {}; ev('pointermove', tileAt(7, 12)); over = cv;
  ev('pointermove', tileAt(9, 12)); ev('pointermove', tileAt(10, 12)); out.hidden = cells();
  ev('pointercancel', tileAt(10, 12)); ev('pointerup', tileAt(10, 12)); out.cut = took();
  return out;
"""
)


@pytest.fixture(scope="module")
def ops() -> Any:
    return _play(_OPS, "village deco ops")


def test_a_farm_without_its_part_stays_as_it_is(ops: Any) -> None:
    assert ops["bare"] == [None, False]


def test_only_my_own_places_can_be_decorated(ops: Any) -> None:
    assert ops["where"] == [True, "농장 꾸미기", None, None, "집 꾸미기", None]


def test_the_panel_takes_its_words_from_the_place(ops: Any) -> None:
    """단추와 판의 이름 · 갈래 줄 · 벽지와 바닥 — 집은 가구 갈래 여섯 뒤에 벽지 · 바닥이 갈래로 서고
    (그 칸은 그 갈래에서만 펴짐 — `test_village_house_deco.py`), 농장에는 벽지 · 바닥이 없다. 모르는
    갈래를 쥐고 있으면 첫 갈래다."""
    off, on, home = ops["off"], ops["on"], ops["home"]
    assert (off["shown"], off["open"], off["button"]) == (True, False, "농장 꾸미기")
    assert (on["open"], on["button"], on["label"]) == (True, "꾸미기 끝", "농장 꾸미기")
    assert on["tabs"] == [["땅", True, "true"], ["물건", False, "false"]]
    assert on["walls"] == [False, False] and ops["filled"] == [["fill", "ground"]]
    assert (home["label"], home["walls"]) == ("집 꾸미기", [False, False])
    assert [t[0] for t in home["tabs"]][-2:] == ["벽지", "바닥"] and len(home["tabs"]) == 8
    assert ops["picked"] == "thing" and ops["focus"] == ["ground", "땅"]
    assert ops["lost"] == "ground"


def test_every_hand_goes_to_the_part_of_the_place(ops: Any) -> None:
    assert ops["draw"] == [["cursor", True, "number"]]
    assert ops["space"] == [["press", 5, 11, None]]
    assert ops["click"] == [["press", 6, 5, [100, 90]]]
    kept, written, mine = ops["keep"]
    assert (kept, written, mine) == ([["keep", "well"]], {"well": 1}, {})
    assert ops["cancel"] == [["back", "well"], ["stow", "well"]]
    assert ops["cancelled"] == [["back", "well"]]
    assert ops["stow"] == [[["stow", "well"]], None]


def test_a_brush_paints_every_tile_on_the_way(ops: Any) -> None:
    """한 번에 여러 칸을 건너뛴 움직임도 네 방향으로 이어지고, 같은 칸 안의 움직임은 다시 안 센다.
    화면은 안 밀리고, 떼면 끝을 한 번 알린다."""
    line = ops["line"]
    assert line[0] == [5, 12] and [9, 14] in line and line[-1] == [9, 11]
    steps = [abs(a[0] - b[0]) + abs(a[1] - b[1]) for a, b in zip(line, line[1:], strict=False)]
    assert steps == [1] * 9
    assert ops["lineEnd"] == [[["dragEnd"]], "fence", [0, 0]]


def test_an_empty_brush_does_nothing_until_let_go(ops: Any) -> None:
    assert ops["dry"] == [[], [0, 0]]
    assert ops["dryEnd"] == [["dragEnd"]]


def test_a_brush_skips_what_the_panel_hides(ops: Any) -> None:
    assert ops["hidden"] == [[5, 12], [9, 12], [10, 12]]
    assert ops["cut"] == [["dragEnd"]]
