# Purpose: 텃밭마을 농장 꾸미기(놓기 · 집기 · 칠하기 · 처음 등 · 덤불 · 이웃 화면 · 맞추기)를 본다.

"""게임 문서(`frontend/village/`)를 node 에서 그대로 들여 내 농장을 꾸며 본다. 화면 · 부모
다리의 흉내는 `test_village_places.py` 의 것을 쓰고, 농장 몫(`feats/deco_farm.js`)은 입구처럼
`decoFarmInit()` 으로 건다.

- **놓기 · 이웃이 봄**: 창고의 물건을 들어 땅을 누르면 그 칸이 막히고 `fo` 로 나간다. 그 글을
  받은 이웃 농장에 가면 같은 칸이 막히고 그 그림이 그려진다. 꾸밈이 없는 판은 `fk · fo · fb` 를
  싣지 않는다.
- **처음부터 있던 등 · 덤불**: 집으면 그 칸이 걷히고(막힘 · 빛도) `farm.deco.b` 에 번호가
  든다. 취소면 제자리, 창고면 `inv`, 놓으면 `fo` 의 물건이다. 이웃은 `fb` 로 같은 칸이 걷힌
  것을 본다. 우리가 서서 이미 걷힌 덤불 · 그 단계에 없는 번호는 안 집힌다.
- **칠하기**: 칸 꾸밈 붓을 들고 지나는 칸마다 하나씩 깔고 그만큼 창고에서 준다. 다 쓰면 손을
  놓는다. 막는 칸이 길을 막으면 「길을 막아요」, 끄는 동안 알림은 한 번. 글쇠는 앞 칸에 하나.
- **집기 · 되돌리기 · 든 채 저장**: 놓인 물건 · 칸을 누르면 다시 든다. 취소는 제자리, 든 채
  적는 저장 사본에는 제자리(또는 창고)에 있는 것으로 센다. 집은 칸을 다른 칸에 깔면 옮긴 것이다.
- **저장 맞추기**: `settleMine` 은 단계 · 내 우리에 못 서는 꾸밈을 창고로 보내고(조용한
  손댐), 맞춘 판은 다시 돌려도 안 바뀐다. `stageLoss(z)` · `penLoss(kind)` 는 그 수를 미리
  센다. 다른 판을 받으면 맞춘다.
- **앉는 자리**: 정원 의자 · 그네를 놓으면 내 농장 · 이웃 농장에 같은 자리가 서고, 집으면 걷힌다.
- **그리기**: 밟는 칸 꾸밈은 덧판 한 장으로 그리고 그사이 꾸밈이 안 바뀌면 다시 굽지 않는다.
  켜진 등은 놓은 차례와 상관없이 같은 여덟이고 넘는 등은 꺼진 그림이다.
- **미리 굽기**: 내 꾸밈 그림은 켤 때 모두, 그 뒤 바뀌면 느린 돌림마다 여덟 장까지 구워
  내 농장에 들어서는 프레임이 굽지 않는다.
"""

from __future__ import annotations

import json
from typing import Any

from js_runner import run_js_json
from test_village_places import _STAGE, FILES, GAME_DIR

MINE = {
    **FILES,
    "decoFarm": "feats/deco_farm.js",
    "farmdeco": "art/farmdeco.js",
    "palette": "palette.js",
}

# 꾸미기를 켠 내 농장 — home(단계, 판에 더할 것) 으로 판을 심고 농장 몫을 맞춘 뒤 농장에 든다
_FARM = r"""
  const { scenes: Sc, S, SC, NET, draw: Dr, deco: De, decoFarm: Fd, decor: D, farmdeco: A,
    farmScene: Fs, state: St } = g;
  const out = {};
  const home = (z = 0, more = {}) => {
    S.save = g.save(z, more); Dr.encSave(); Fd.settleMine(); Sc.enter('f:me', 1, 10, 3);
    De.setDeco(true); told = [];
  };
  const click = (x, y) => De.decoClick(x, y, [x * 16 + 8, y * 16 + 8]);
  const blocked = (x, y) => Sc.blocked(x, y);
  const deco = () => JSON.parse(JSON.stringify(S.save.farm.deco || {}));
  const lights = () => { const o = []; St.tellParts('lights', o); return o; };
  const sceneLights = () => Fs.farmLights(SC.f).map((l) => l.join());
  // 점 캔버스에 지우개 — 덧판은 바뀐 칸만 지우고 다시 그린다
  Object.getPrototypeOf(document.createElement('canvas').getContext('2d')).clearRect =
    function (X, Y, W, H) {
      const w = this.c.width;
      for (let y = Y; y < Y + H; y++) this.d.fill(0, (y * w + X) * 4, (y * w + X + W) * 4);
    };
  const drew = (spr) => lines.filter((l) => l[0] === 'c' && l[1] === 'drawImage' && l[2] === spr)
    .length;
"""


def _play(body: str, what: str, before: str = "") -> Any:
    """`_STAGE` 를 세우고 `before` 뒤 `decoFarmInit()` 을 건 다음 `body` 를 돌려 낸 값."""
    urls = {name: (GAME_DIR / path).as_uri() for name, path in MINE.items()}
    main = f"{before}\n  g.decoFarm.decoFarmInit();\n{_FARM}\n{body}"
    source = f"{_STAGE}\ndone(async () => {{ const g = await setup();\n{main}\n}});"
    return run_js_json(source, what=what, stdin=json.dumps({"urls": urls}))


def test_a_placed_thing_blocks_its_cell_and_the_neighbour_sees_it() -> None:
    got = _play(
        r"""
  home(0, { inv: { planter: 1 } });
  out.quiet = [S.dirty, Object.keys(g.tick()).filter((k) => k[0] === 'f' && k !== 'fa')];
  De.takeFromInv('planter'); out.held = S.deco.hold.t;
  out.put = click(20, 17); out.deco = deco(); out.inv = S.save.inv; out.blocked = blocked(20, 17);
  g.tick(); out.sent = [room.fk ?? null, room.fo ?? null, room.fb ?? null]; const p = room;
  // 같은 꾸밈을 받은 이웃 농장 — 같은 칸이 막히고 그 그림이 그려진다
  Sc.enter('v', 20, 14, 1);
  g.peer('near', g.presOf(g.save(0), { fo: p.fo }));
  Sc.enter('f:near', 1, 10, 3); g.frame();
  out.there = [blocked(20, 17), drew(A.decoSprite('planter', 0)), De.decoOps()];
  return out;
""",
        "놓기 · 이웃",
    )
    assert got["quiet"] == [False, []], "꾸밈이 없는 판이 새 칸을 싣는다"
    assert got["held"] == "planter" and got["put"] is True
    assert got["deco"] == {"o": "EURA"} and got["inv"] == {} and got["blocked"] is True
    assert got["sent"] == [None, "EURA", None]
    assert got["there"] == [True, 1, None]


def test_the_lamp_from_the_start_moves_and_comes_back() -> None:
    got = _play(
        r"""
  home(0); const lamp = [7 * 16 + 8, 8 * 16 - 9, 40].join();
  out.before = [blocked(7, 8), sceneLights().includes(lamp)];
  out.pick = click(7, 8);
  out.held = [S.deco.hold.t, S.deco.hold.from, deco().b, blocked(7, 8),
    sceneLights().includes(lamp)];
  g.tick(); out.sentHeld = room.fb ?? null;
  De.cancelHold(); out.back = [deco().b ?? null, blocked(7, 8), sceneLights().includes(lamp)];
  click(7, 8); De.stow(); out.stowed = [S.save.inv.farm_lamp, deco().b, told.slice(-1)[0]];
  De.takeFromInv('farm_lamp'); out.put = click(20, 17);
  out.after = [deco(), blocked(20, 17), blocked(7, 8), lights().map((l) => l.join())];
  g.tick(); out.sent = room.fb ?? null;
  // 이웃 화면 — 받은 fb 로 같은 칸이 걷힌다
  Sc.enter('v', 20, 14, 1);
  g.peer('near', g.presOf(g.save(0), { fb: '0', fo: deco().o }));
  Sc.enter('f:near', 1, 10, 3);
  out.there = [blocked(7, 8), sceneLights().includes(lamp), blocked(20, 17), lights().length];
  return out;
""",
        "처음 등",
    )
    lamp = f"{7 * 16 + 8},{8 * 16 - 9},40"
    assert got["before"] == [True, True]
    assert got["pick"] is True
    assert got["held"] == ["farm_lamp", "room", "0", False, False]
    assert got["sentHeld"] == "0"
    assert got["back"] == [None, True, True], "취소하면 제자리에 선다"
    assert got["stowed"] == [1, "0", "농장 등 창고에 넣었어요"]
    assert got["put"] is True
    assert got["after"][0] == {"o": "MURA", "b": "0"}
    assert got["after"][1:] == [True, False, [f"{20 * 16 + 8},{17 * 16 - 9},40"]]
    assert lamp not in got["after"][3]
    assert got["sent"] == "0"
    assert got["there"] == [False, False, True, 1]


def test_only_bushes_of_this_stage_and_outside_the_pens_are_picked() -> None:
    ranch = r"""
  // 닭 우리를 세운 목장 몫(가짜) — 우리 울타리 · 집이 막고, 우리 자리의 장면 물건이 걷힌다
  const H = g.herd;
  g.state.addPart({ at: 'f', land(o, z) {
    if (!g.S.save.herd) return;
    const w = g.SC.f.w; o.open = { hen: true, big: false };
    for (const i of H.penCells(w, o.open).solid) o.solid.add(i);
    for (let y = 0; y < g.SC.f.h; y++) for (let x = 0; x < w; x++)
      if (g.SC.f.solid[y * w + x] && H.inPens(w, o.open, x, y)) o.free.add(y * w + x);
  } });
"""
    got = _play(
        r"""
  home(0);
  out.zero = [click(13, 2), S.deco.hold && S.deco.hold.t, deco().b]; De.cancelHold();
  out.tree = click(15, 3);
  home(1); out.one = [click(13, 2), click(29, 6), deco().b]; De.cancelHold();
  home(0, { herd: { day: 0, feed: 0, list: [[0, 0, 0, 0]], goods: [0, 0, 0] } });
  out.pen = [click(13, 2), click(9, 3), deco().b];
  return out;
""",
        "덤불 고르기",
        before=ranch,
    )
    assert got["zero"] == [True, "farm_bush", "4"]
    assert got["tree"] is False, "나무는 안 집힌다"
    assert got["one"] == [False, True, "5"], "그 단계의 덤불만"
    assert got["pen"] == [False, True, "2"], "우리가 걷은 덤불은 안 집힌다"


def test_a_brush_paints_each_cell_it_passes_once() -> None:
    got = _play(
        r"""
  home(0, { tiles: { stone: 3, fence: 5 } });
  De.takeUp({ t: 'stone', r: 0, from: 'inv', tile: 1 }, false);
  const op = De.decoOps();
  for (const [x, y] of [[18, 17], [19, 17], [19, 17], [20, 17], [21, 17]]) op.drag(x, y);
  op.dragEnd();
  out.stone = [deco().k, S.save.tiles.stone ?? 0, S.deco.hold, told.slice()];
  // 막는 칸 — 출하 상자 앞(9, 7)을 둘러싸는 셋째는 길을 막는다. 끄는 동안 알림은 한 번
  De.takeUp({ t: 'fence', r: 0, from: 'inv', tile: 6 }, false); told = [];
  for (const [x, y] of [[8, 7], [10, 7], [9, 8], [9, 8]]) op.drag(x, y);
  op.dragEnd();
  out.fence = [deco().k, S.save.tiles.fence, told.slice(), blocked(8, 7), blocked(9, 8)];
  // 글쇠 — 앞 칸에 하나
  g.stand(22, 18); S.me.dir = 3; S.deco.keys = true; told = [];
  out.key = [De.decoClick(...g.input.frontSpot()), deco().k.length / 3, S.save.tiles.fence];
  out.walls = [blocked(23, 18), blocked(20, 17)];
  return out;
""",
        "칠하기",
    )
    stone, fence, key = got["stone"], got["fence"], got["key"]
    assert stone == ["BSRBTRBUR", 0, None, []], "다 쓴 붓은 손을 놓는다"
    assert fence[0] == "GIHGKHBSRBTRBUR" and fence[1] == 3
    assert fence[2] == ["길을 막아요"] and fence[3:] == [True, False]
    assert key == [True, 6, 2]
    assert got["walls"] == [True, False], "막는 칸은 막고 밟는 칸은 안 막는다"


def test_picking_cancelling_and_saving_while_holding() -> None:
    got = _play(
        r"""
  home(0, { inv: { well: 1 }, tiles: { dirt: 2 } });
  De.takeFromInv('well'); click(20, 16);
  De.takeUp({ t: 'dirt', r: 0, from: 'inv', tile: 0 }, false);
  const op = De.decoOps(); op.drag(18, 17); op.dragEnd(); De.cancelHold();
  const placed = deco();
  // 놓인 우물을 집고 돌린 채 — 저장 사본에는 제자리에 있다. 취소하면 제자리
  out.pick = [click(21, 17), S.deco.hold.t]; S.deco.hold.r ^= 1;
  const c = JSON.parse(JSON.stringify(S.save)); De.keepHold(c);
  out.copy = [c.farm.deco, deco().o ?? null];
  De.cancelHold(); out.back = deco();
  // 칸 꾸밈도 누르면 든다 — 창고에 하나 돌아오고, 취소하면 제자리
  out.tile = [click(18, 17), S.deco.hold.t, S.save.tiles.dirt, deco().k ?? null];
  const c2 = JSON.parse(JSON.stringify(S.save)); De.keepHold(c2);
  out.tileCopy = [c2.farm.deco, c2.tiles];
  De.cancelHold(); out.tileBack = [deco().k, S.save.tiles.dirt];
  // 집은 칸을 다른 칸에 깔면 옮긴 것 — 남은 붓은 창고의 붓이라
  // 든 채 저장 · 취소에 제자리가 다시 깔리지 않는다
  click(18, 17);
  out.moved = [click(19, 17), deco().k ?? null, S.save.tiles.dirt, S.deco.hold && S.deco.hold.t];
  const c3 = JSON.parse(JSON.stringify(S.save)); De.keepHold(c3);
  out.movedCopy = [c3.farm.deco.k, c3.tiles];
  De.cancelHold(); out.movedBack = [deco().k, S.save.tiles.dirt];
  return [out, placed];
""",
        "집기 · 되돌리기",
    )
    out, placed = got
    assert placed == {"k": "ASR", "o": "IUQA"}
    assert out["pick"] == [True, "well"]
    assert out["copy"] == [placed, None]
    assert out["back"] == placed, "취소하면 돌린 것도 제자리 그대로"
    assert out["tile"] == [True, "dirt", 2, None]
    assert out["tileCopy"] == [placed, {"dirt": 1}]
    assert out["tileBack"] == ["ASR", 1]
    assert out["moved"] == [True, "ATR", 1, "dirt"]
    assert out["movedCopy"] == ["ATR", {"dirt": 1}], "옮긴 칸이 저장 사본에서 둘이 된다"
    assert out["movedBack"] == ["ATR", 1], "옮긴 뒤 취소가 제자리에 하나 더 깐다"


def test_garden_seats_stand_here_and_next_door_and_go_with_the_thing() -> None:
    got = _play(
        r"""
  home(0, { inv: { garden_chair: 1, swing: 1 } });
  const seats = () => S.farmOver.seats.map((s) => [s.x, s.y, s.dir, s.kind]);
  const at = (x, y) => !!g.sit.seatAt(x, y);
  out.none = seats();
  De.takeFromInv('garden_chair'); out.put = [click(20, 17)];
  De.takeFromInv('swing'); S.deco.hold.r = 1; out.put.push(click(16, 3));
  out.here = [seats(), at(20, 17), at(16, 3), at(17, 3)];
  g.tick(); const p = room;
  // 같은 꾸밈을 받은 이웃 농장에도 같은 자리
  Sc.enter('v', 20, 14, 1);
  g.peer('near', g.presOf(g.save(0), { fo: p.fo }));
  Sc.enter('f:near', 1, 10, 3);
  out.there = [seats(), at(20, 17), at(17, 3)];
  // 집으면 그 자리도 걷힌다
  Sc.enter('f:me', 1, 10, 3); De.setDeco(true);
  out.pick = [click(20, 17), S.deco.hold.t, seats(), at(20, 17)];
  return out;
""",
        "앉는 자리",
    )
    swing, chair = [[17, 3, 0, "chair"], [16, 3, 0, "chair"]], [20, 17, 0, "chair"]
    assert got["none"] == []
    assert got["put"] == [True, True]
    assert got["here"] == [[*swing, chair], True, True, True], "돌린 그네는 칸도 뒤집힌다"
    assert got["there"] == [[*swing, chair], True, True]
    assert got["pick"] == [True, "garden_chair", swing, False]


def test_my_save_is_settled_to_the_stage_and_the_pens() -> None:
    got = _play(
        r"""
  home(0, { inv: { planter: 2 }, tiles: { stone: 1 } });
  De.takeFromInv('planter'); click(14, 18); De.takeFromInv('planter'); click(16, 3);
  De.takeUp({ t: 'stone', r: 0, from: 'inv', tile: 1 }, false); De.decoOps().drag(13, 1);
  De.decoOps().dragEnd(); De.cancelHold(); click(9, 3); De.stow();
  out.loss = [Fd.stageLoss(1), Fd.stageLoss(0), Fd.stageLoss(2), Fd.penLoss(0), Fd.penLoss(1),
    Fd.penLoss(2)];
  const before = deco();
  // 1단계로 넓힌 판 — 나무가 선 (14, 18) 의 화분만 창고로, 조용한 손댐
  S.save.farm.z = 1; S.dirty = false; S.hand = false;
  out.settle = [Fd.settleMine(), S.save.inv.planter ?? 0, S.dirty, S.hand, deco()];
  const once = JSON.stringify(S.save); S.dirty = false;
  out.again = [Fd.settleMine(), JSON.stringify(S.save) === once, S.dirty];
  // 첫 닭을 들인 판을 다른 창에서 받음 — 닭 우리 자리의 화분과 닭장 칸의 돌길이 창고로
  const raw = JSON.parse(JSON.stringify(S.save));
  raw.herd = { day: 0, feed: 0, list: [[0, 0, 0, 0]], goods: [0, 0, 0] };
  S.save = raw; St.tellAll('taken');
  out.taken = [deco(), S.save.inv.planter, S.save.tiles.stone, Fd.penLoss(0)];
  return [out, before];
""",
        "맞추기",
    )
    out, before = got
    assert before == {"k": "BNB", "o": "EQDAEOSA", "b": "2"}
    assert out["loss"] == [1, 0, 0, 2, 0, 0]
    assert out["settle"] == [1, 1, True, False, {"k": "BNB", "o": "EQDA", "b": "2"}]
    assert out["again"] == [0, True, False], "맞춘 판은 다시 돌려도 안 바뀐다"
    assert out["taken"] == [{"b": "2"}, 2, 1, 0]


def test_flat_tiles_are_one_sheet_and_the_lit_lamps_do_not_depend_on_order() -> None:
    got = _play(
        r"""
  // 정원 등 아홉과 농장 등 하나 — 두 차례로 적어도 켜진 여덟이 같다((y, x) 차례로 앞 여덟)
  const B64 = g.base.B64, spots = [[13, 17], [16, 17], [18, 17], [20, 17], [22, 17], [24, 17],
    [14, 18], [16, 18], [18, 18]];
  const code = (list) => list.map(([x, y]) => 'C' + B64[x] + B64[y] + 'A').join('') + 'MUQA';
  const flat = 'AOQAPQBQQ', lit = [];
  for (const order of [spots, [...spots].reverse()]) {
    home(0); S.save.farm.deco = { k: flat, o: code(order) }; Sc.refarm();
    lit.push(lights().map((l) => l.join()).sort());
  }
  out.lit = [lit[0].length, lit[0].join('|') === lit[1].join('|')];
  g.frame(); g.frame();
  const off = drew(A.decoSprite('lantern', 0, 1)), on = drew(A.decoSprite('lantern', 0, 0));
  // 밟는 칸 그림을 칸마다 그리지 않고 장면만 한 덧판 하나를 그린다
  const d = D.readDeco(S.save.farm.deco), one = new Set(d.tiles.map(([n, x, y]) =>
    A.tileSprite(D.FTILE[n].id, D.joinMask(d, x, y), A.tileVar(x, y))));
  const sheets = () => lines.filter((l) => l[0] === 'c' && l[1] === 'drawImage'
    && l[2].width === SC.f.w * 16 && l[2].height === SC.f.h * 16
    && ![...SC.f.grounds.values()].includes(l[2])).map((l) => l[2]);
  const a = sheets(), each = lines.filter((l) => l[1] === 'drawImage' && one.has(l[2])).length;
  g.frame(); const b = sheets();
  // 돌길 옆에 돌길 하나를 더 깔고 걷는다 — 같은 덧판에 그 칸이 찼다 비고, 이웃 돌길의 오른쪽
  // 변이 이어졌다 열린다
  const dot = (s, x, y) => s.getContext('2d').d[((y * 16 + 8) * s.width + x * 16 + 8) * 4 + 3];
  const edge = (s) => { let n = 0; for (let y = 0; y < 16; y++) n += s.getContext('2d')
    .d[((16 * 16 + y) * s.width + 16 * 16 + 15) * 4 + 3] ? 1 : 0; return n; };
  const was = [dot(a[0], 17, 16), edge(a[0])];
  S.save.farm.deco = { k: flat + 'BRQ', o: S.save.farm.deco.o }; Sc.refarm(); g.frame();
  const c = sheets(), now = [dot(c[0], 17, 16), edge(c[0])];
  S.save.farm.deco = { k: flat, o: S.save.farm.deco.o }; Sc.refarm(); g.frame();
  const back = [dot(c[0], 17, 16), edge(c[0])];
  out.draw = [off, on, a.length, each, b.length, a[0] === b[0], c.length, c[0] === a[0]];
  out.cells = [was, now, back];
  return out;
""",
        "그리기 · 빛",
    )
    assert got["lit"] == [8, True]
    assert got["draw"] == [2, 7, 1, 0, 1, True, 1, True]
    was, now, back = got["cells"]
    assert was == [0, 0] and now[0] > 0 and now[1] > 0, "바뀐 칸 · 이음이 안 그려진다"
    assert back == was


# 꾸밈 가득한 0단계 판 — 칸마다 칸 꾸밈(세 줄에 한 줄은 막는 칸), 물건 예순을 흩어 놓고
# 내 땅에 맞춘 것. shift 0 · 1 은 칸 꾸밈 종류의 앞 · 뒤 반과 물건 방향이 달라 그림이
# 겹치지 않는 두 판이다
_FULL = r"""
  const full = (shift) => {
    const D0 = g.decor, w = g.SC.f.w, h = g.SC.f.h;
    const ids = (solid) => D0.FTILE.map((t, n) => [t, n]).filter(([t]) => !t.solid === !solid)
      .map(([, n]) => n);
    const half = (list) => list.filter((_, i) => (i < list.length / 2) === !shift);
    const flat = half(ids(0)), wall = half(ids(1)), tiles = [], items = [];
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const k = x + y + shift;
      tiles.push([(y + shift) % 3 ? flat[k % flat.length] : wall[(x + shift) % wall.length], x, y]);
    }
    const kinds = ['lantern', 'windmill', 'well', 'swing', 'scarecrow', 'birdhouse', 'parasol',
      'planter', 'signpost', 'garden_chair', 'woodpile', 'haybale'];
    for (let i = 0; i < 60; i++) {
      items.push({ t: kinds[(i + shift) % kinds.length], x: 1 + ((i * 5 + shift) % (w - 3)),
        y: 1 + ((i * 3) % (h - 3)), r: (i + shift) % 2 });
    }
    const land = g.farmScene.farmLand(g.state.bareOver(), 0);
    return D0.writeDeco(D0.settleDeco({ tiles, items, more: {} }, 0, land));
  };
"""


def test_my_decorated_farm_is_baked_before_i_walk_in() -> None:
    """꾸밈 가득한 내 농장 — 켤 때 그 그림을 모두 미리 구워, 마을에서 걸어 들어서는
    프레임은 칸 꾸밈 · 물건 그림을 한 장도 새로 굽지 않는다. 마을에 있는 동안 다른 판을 받아
    꾸밈이 바뀌면 느린 돌림마다 여덟 장까지만 굽고, 다 구운 뒤 들어서면 역시 0 장이다(목장의
    미리 굽기와 같은 꼴 — plan-p3 6장 「첫 프레임」)."""
    got = _play(
        r"""
  const counts = () => {
    const d = D.readDeco(S.save.farm.deco); return [d.tiles.length, d.items.length];
  };
  const walkIn = () => {
    const n = A.decoBaked(); Sc.enter('f:me', 1, 10, 3); g.frame(); g.frame();
    return A.decoBaked() - n;
  };
  const mills = () => drew(A.decoSprite('windmill', 0)) + drew(A.decoSprite('windmill', 1));
  out.first = [...counts(), walkIn(), mills()];
  Sc.enter('v', 20, 14, 1); g.frame();
  S.save = { ...S.save, farm: { ...S.save.farm, deco: full(1) } }; St.tellAll('taken');
  const per = [];
  for (let i = 0; i < 40; i++) {
    const n = A.decoBaked(); St.tellAll('slow', now); per.push(A.decoBaked() - n);
  }
  out.second = [...counts(), Math.max(...per), per.reduce((a, b) => a + b, 0), walkIn()];
  return out;
""",
        "미리 굽기",
        _FULL + "  g.S.save.farm.deco = full(0);",
    )
    tiles, items, enter, mills = got["first"]
    assert tiles >= 60 and items >= 8, got["first"]
    assert mills >= 1, "풍차가 그려진다"
    assert enter == 0, f"들어서는 프레임에 {enter}장을 구웠다"
    tiles, items, most, total, enter = got["second"]
    assert tiles >= 60 and items >= 8, got["second"]
    assert 0 < most <= 8 and total > 8, got["second"]
    assert enter == 0, f"다 구운 뒤 들어서는 프레임에 {enter}장을 구웠다"


def test_the_start_lamp_and_bush_moved_by_hand_are_baked_at_start_too() -> None:
    """처음부터 있던 등 · 덤불을 옮겨 놓은(양쪽 방향) 저장으로 켜도 미리 굽기가 장면
    그림(ART.lamp · bush)을 잘 받아 멈추지 않고, 들어서는 프레임은 새로 굽지 않는다."""
    got = _play(
        r"""
  const d = D.readDeco(S.save.farm.deco), n = A.decoBaked();
  Sc.enter('f:me', 1, 10, 3); g.frame(); g.frame();
  out.got = [d.items.map((it) => it.t + it.r).sort(), A.decoBaked() - n];
  return out;
""",
        "처음 등 · 덤불 미리 굽기",
        "  const moved = [['farm_lamp', 20, 17, 0], ['farm_lamp', 22, 17, 1],"
        " ['farm_bush', 24, 17, 0], ['farm_bush', 14, 18, 1]];\n"
        "  g.S.save.farm.deco = { b: '0123456789',"
        " o: g.decor.encItems(moved.map(([t, x, y, r]) => ({ t, x, y, r }))) };",
    )
    assert got["got"] == [["farm_bush0", "farm_bush1", "farm_lamp0", "farm_lamp1"], 0], got


def test_the_ghost_shows_where_and_whether_it_fits() -> None:
    got = _play(
        r"""
  home(0, { inv: { swing: 1 }, tiles: { hedge: 1 } });
  const rec = [], pen = {
    set strokeStyle(v) { rec.push(['s', v]); }, set lineWidth(v) {}, set globalAlpha(v) {},
    strokeRect: (...a) => rec.push(['r', ...a]),
    drawImage: (spr, x, y) => rec.push(['i', spr.width, spr.height, x, y]),
  };
  const ghost = () => { rec.length = 0; De.decoOps().cursor(pen, SC.f, 0); return rec.slice(); };
  const P = g.palette.PAL;
  out.colors = [P.placeOk, P.placeBad, P.gold];
  De.takeFromInv('swing'); S.hover = { x: 20 * 16 + 8, y: 17 * 16 + 8 };
  out.fit = ghost();
  S.hover = { x: 13 * 16 + 8, y: 17 * 16 + 8 }; out.rock = ghost();
  S.hover = { x: 20 * 16 + 8, y: 17 * 16 + 8 }; S.deco.hold.r ^= 1;
  out.put = [De.decoClick(20, 17, [20 * 16 + 8, 17 * 16 + 8]), deco().o];
  out.over = ghost();
  // 붓 — 그 칸에 비친 칸 꾸밈과 테
  De.takeUp({ t: 'hedge', r: 0, from: 'inv', tile: 8 }, false);
  S.hover = { x: 9 * 16 + 8, y: 17 * 16 + 8 };
  out.brush = ghost();
  // 글쇠 — 앞 칸
  De.cancelHold(); g.stand(20, 12); S.me.dir = 0; S.deco.keys = true; out.keys = ghost();
  return out;
""",
        "비친 그림",
    )
    ok, bad, gold = got["colors"]
    # 그네(2×1) — 그림은 decoSpot 자리(양옆 4점 · 위로 18점), 테는 놓일 두 칸
    assert got["fit"] == [["i", 42, 36, 315, 253], ["s", ok], ["r", 320.5, 272.5, 31, 15]]
    assert got["rock"][1] == ["s", bad], "바위 칸에는 못 놓는다"
    assert got["put"] == [True, "JURB"], "돌린 채 놓인다"
    assert got["over"] == [["s", gold], ["r", 320.5, 272.5 - 18, 31, 15 + 18]]
    assert got["brush"][1:] == [["s", ok], ["r", 144.5, 272.5, 15, 15]]
    assert got["keys"] == [], "앞 칸(20, 13)이 밭이라 비어 있다"
