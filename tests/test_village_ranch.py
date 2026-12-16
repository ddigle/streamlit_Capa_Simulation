# Purpose: 텃밭마을 가축(우리 · 먹이통 · 거닐기 · 거두기 · 쓰다듬기 · 날 넘김 · 이웃 화면)을 본다.

"""게임 문서(`frontend/village/`)를 node 에서 그대로 들여, 가축을 심은 저장으로 농장에 선다. 화면 ·
부모 다리의 흉내는 `test_village_places.py` 의 것을 쓰고, 목장 몫(`feats/ranch.js`)은 입구처럼
농장 꾸미기보다 먼저 `ranchInit()` 으로 건다. 가축을 들이는 길(가게 「동물」)은 다음 바퀴라 저장을
심어서 본다. 걸음은 시계로만 정해지므로 시계(`Date.now`)를 못박는다.

- **땅**: 가축이 없으면 덧땅이 한 칸도 안 바뀌고 그리는 것도 그대로다. 우리가 서면 울타리 · 집 ·
  먹이통이 막고 그 자리의 장면 물건(0단계 — 나무 셋 · 덤불 하나)만 걷힌다. 단계 셋 × 우리 꼴 셋에서
  빈칸은 모두 마을 출구에서 걸어 닿는다. 주인이 잠깐 끊겨도 우리가 그대로다.
- **그리기**: 닭장 · 외양간 · 먹이통과 동물이 걸음 규칙의 자리에 선다(내 농장 · 이웃 농장이 같은
  길). 내 농장에서만 거둘 것이 있는 동물 머리 위에 생산품 그림이 뜬다. 처음 보는 농장의 첫
  그림은 들어간 프레임에 굽지 않고 뒤 프레임들에 나눠 굽는다. 내 농장의 그림은 마을에 있는 동안
  미리 굽는다. 걷다 새 장이 굽기 몫에 밀려도 동물이 깜빡이지 않는다.
- **누르기**: 내 동물은 거둘 것이 있으면 거두고(달걀 · 양털 · 우유), 없으면 쓰다듬는다(하트 — 내
  화면에만). 남의 동물은 쓰다듬기만. 멀면 걸어가서 한다 — 닭장 옆 닭을 서쪽 길에서 눌러도 닿는다.
- **먹이통**: 내 농장에서만 쓸 거리다. 먹이 채우기는 돈이 되는 만큼 끼마다 값을 받는다. 이웃
  화면의 먹이통은 늘 담긴 그림이다.
- **날 넘김 · 이웃**: 날이 바뀌면 가축이 자라고 사람이 손댄 것으로 치지 않으며, 이웃에게 가는
  `hd` 가 새 꼴로 바뀐다. 가축이 없는 판은 `hd` 를 싣지 않는다.
"""

from __future__ import annotations

import json
from typing import Any

from js_runner import run_js_json
from test_village_places import _STAGE, FILES, GAME_DIR

MINE = {
    **FILES,
    "ranch": "feats/ranch.js",
    "decoFarm": "feats/deco_farm.js",
    "animals": "art/animals.js",
    "pets": "art/pets.js",
}

# 가축을 심은 판 — 줄은 저장의 list 꼴 [종류, 자란 날, 남은 날, 지닌 수]. HENS 는 거둘 것이
# 있는 닭 · 병아리, BOTH 는 거둘 것이 있는 닭 · 양과 만드는 중인 젖소. at(f) 는 오늘의
# f(0 ~ 1) 때로 시계를 못박는다
_RANCH = r"""
  const { scenes: Sc, S, SC, NET, draw: Dr, ranch: R, herd: H, animals: A, state: St,
    input: In } = g;
  const out = {};
  const HENS = [[0, 12, 0, 2], [0, 3, 0, 0]], BOTH = [[0, 12, 0, 2], [1, 24, 0, 1], [2, 36, 10, 0]];
  const DAY = 300000, EPOCH = Date.UTC(2026, 0, 1);
  // 날을 못박는다(걸음 씨앗이 날마다 달라 동물 자리가 바뀐다) — 그날의 판이 쓰는 날도 같은 날
  const D = 20000;
  const at = (f) => {
    const T = EPOCH + D * DAY + Math.round(f * DAY);
    Date.now = () => T; return T;
  };
  at(0.3);
  const herdOf = (rows, feed = 30) =>
    ({ day: g.base.dayNow(), feed, list: JSON.parse(JSON.stringify(rows)), goods: [0, 0, 0] });
  // 내 판을 바꾼다 — 다른 판을 받은 것처럼 부품에 알린다
  const mine = (z, rows, more = {}) => {
    const { feed, ...rest } = more;
    S.save = g.save(z, { coins: 500, ...(rows && { herd: herdOf(rows, feed) }), ...rest });
    S.save.farm.day = g.base.dayNow();
    Dr.encSave(); St.tellAll('taken');
  };
  const home = (z, rows, more) => {
    mine(z, rows, more); Sc.enter('f:me', 1, 10, 3); g.stand(20, 6); Dr.snapCamera(); told = [];
  };
  const visit = (by, z, hd) => {
    Sc.enter('v', 20, 14, 1); g.peer(by, g.presOf(g.save(z), hd ? { hd } : {}));
    Sc.enter('f:' + by, 1, 10, 3); g.stand(20, 6); Dr.snapCamera();
  };
  const blocked = (x, y) => Sc.blocked(x, y);
  const sorted = (s) => [...s].sort((a, b) => a - b);
  const over = () => ({ solid: sorted(S.farmOver.solid), free: sorted(S.farmOver.free),
    fence: S.farmOver.fence.length, open: S.farmOver.open });
  // 그린 그림 — [그림, x, y] (세상 점)
  const pics = (ls) => ls.filter((l) => l[0] === 'c' && l[1] === 'drawImage' && l.length === 5)
    .map((l) => [l[2], l[3], l[4]]);
  // 목장 그림 — 동물 모든 장 · 우리 집 둘 · 먹이통 셋(크기가 같은 장면 물건이 있어 그림으로 가른다)
  let herdSet = null;
  const herdPics = (ls) => {
    if (!herdSet) {
      herdSet = new Set([A.penHouseSprite('hen'), A.penHouseSprite('big'),
        ...[0, 1, 2].map(A.troughSprite)]);
      for (const k of [0, 1, 2]) for (const st of [0, 1, 2]) for (const dir of [0, 1, 2, 3])
        for (const fr of [0, 1, 2]) for (const pose of ['walk', 'stand', 'eat', 'rest'])
          herdSet.add(A.herdSprite(k, st, dir, fr, pose));
    }
    return pics(ls).filter(([s]) => herdSet.has(s));
  };
  const goods = (ls) => pics(ls).filter(([s]) => [0, 1, 2].some((k) => s === A.goodSprite(k)))
    .length;
  const hearted = (ls) => pics(ls).some(([s]) => s === g.pets.heartSprite());
  const trough = (ls) => [0, 1, 2].find((n) => pics(ls).some(([s]) => s === A.troughSprite(n)));
  // 걸음 규칙으로 센 동물 자리(발 점은 반올림) — 주인 열쇠 · 몇 번째 · 종류 · 꼴 · 농장 폭
  const spot = (owner, i, kind, st, w) => {
    const p = H.walk(owner, i, kind, g.base.nowMs(), w);
    p.x = Math.round(p.x); p.y = Math.round(p.y);
    const q = A.herdSpot(kind, st, p), b = A.herdBox(kind, st, p.dir, p.pose);
    const tile = [Math.floor(p.x / 16), Math.floor((p.y - 4) / 16)];
    return { p, q, b, tile, mid: [p.x, p.y + b.y + Math.floor(b.h / 2)] };
  };
  // 그 칸 곁의 빈칸에 선다(아래 · 왼쪽 · 오른쪽 · 위 차례)
  const beside = (t) => {
    for (const [dx, dy] of [[0, 1], [-1, 0], [1, 0], [0, -1], [1, 1], [-1, 1]]) {
      const x = t[0] + dx, y = t[1] + dy;
      if (!blocked(x, y)) { g.stand(x, y); Dr.snapCamera(); return [x, y]; }
    }
    return null;
  };
  const frames = (n) => {
    const all = []; for (let i = 0; i < n; i++) all.push(g.frame().slice()); return all;
  };
  const slow = (n = 1) => { for (let i = 0; i < n; i++) St.tellAll('slow', now); };
"""


def _play(body: str, what: str) -> Any:
    """`_STAGE` 를 세우고 입구 차례대로 `ranchInit()` · `decoFarmInit()` 을 건 다음 `body` 를
    돌려 낸 값."""
    urls = {name: (GAME_DIR / path).as_uri() for name, path in MINE.items()}
    main = f"  g.ranch.ranchInit(); g.decoFarm.decoFarmInit();\n{_RANCH}\n{body}"
    source = f"{_STAGE}\ndone(async () => {{ const g = await setup();\n{main}\n}});"
    return run_js_json(source, what=what, stdin=json.dumps({"urls": urls}))


def test_no_herd_changes_nothing() -> None:
    """가축이 없으면 덧땅 · 막힌 칸 · 그리는 것 · 쓸 거리 · 보내는 칸이 그대로다."""
    got = _play(
        r"""
  home(0, null); frames(3); const ls = g.frame();
  out.over = over(); out.herd = herdPics(ls).length;
  out.trough = Sc.actAt(17, 5); out.hd = 'hd' in g.tick() || 'hd' in room;
  return out;
""",
        "가축 없음",
    )
    bare = {"solid": [], "free": [], "fence": 0, "open": {"hen": False, "big": False}}
    assert got["over"] == bare
    assert got["herd"] == 0 and got["trough"] is None and got["hd"] is False


def test_pens_take_only_their_own_ground() -> None:
    """0단계 — 닭만이면 닭 마당 자리의 덤불 (13, 2) · 나무 (15, 3), 둘 다면 풀밭의 나무 (19, 4) ·
    (23, 4) 까지 넷만 걷힌다. 울타리 · 집 · 먹이통은 막고, 우리 문은 열려 있다. 1 · 2단계 북쪽
    띠에는 걷을 것이 없다."""
    got = _play(
        r"""
  const cells = (list) => list.map(([x, y]) => blocked(x, y));
  home(0, [[0, 12, 0, 0]]); out.hen = over();
  out.henCells = cells([[11, 2], [12, 1], [13, 2], [17, 5], [14, 5], [15, 3], [16, 4]]);
  home(0, [[0, 12, 0, 0], [2, 36, 10, 0]]); out.both = over();
  out.bothCells = cells([[18, 1], [21, 2], [22, 5], [19, 4], [23, 4], [26, 3], [17, 3]]);
  out.want = [[13, 2], [15, 3], [19, 4], [23, 4]].map(([x, y]) => y * SC.f.w + x);
  for (const z of [1, 2]) { home(z, [[0, 12, 0, 0], [1, 0, 0, 0]]); out['z' + z] = over().free; }
  return out;
""",
        "우리 땅",
    )
    a, b, c, d = got["want"]
    assert got["hen"]["free"] == [a, b] and got["hen"]["open"] == {"hen": True, "big": False}
    assert got["henCells"] == [True, True, True, True, False, False, False]
    assert got["both"]["free"] == [a, b, c, d] and got["both"]["open"] == {"hen": True, "big": True}
    assert got["bothCells"] == [True, True, False, False, False, False, True]
    assert got["z1"] == [] and got["z2"] == []


def test_every_empty_cell_still_reaches_the_village() -> None:
    """단계 셋 × 우리 꼴 셋(닭만 · 큰 동물만 · 둘 다) — 실제로 선 덧땅에서 막히지 않은 칸은 모두
    마을로 가는 출구 칸에서 걸어 닿는다(우리 안도 문으로)."""
    got = _play(
        r"""
  const res = [], kinds = [[[0, 0, 0, 0]], [[2, 0, 0, 0]], [[0, 0, 0, 0], [1, 0, 0, 0]]];
  for (const z of [0, 1, 2]) for (const rows of kinds) {
    home(z, rows); const sc = SC.f, seen = new Set(['0,10']), q = [[0, 10]];
    while (q.length) {
      const [x, y] = q.shift();
      for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const nx = x + dx, ny = y + dy, k = nx + ',' + ny;
        if (seen.has(k) || blocked(nx, ny)) continue;
        seen.add(k); q.push([nx, ny]);
      }
    }
    let lost = 0;
    for (let y = 0; y < sc.h; y++) for (let x = 0; x < sc.w; x++)
      if (!blocked(x, y) && !seen.has(x + ',' + y)) lost++;
    res.push([z, rows.length, over().fence > 0, lost, seen.has('15,3') || !S.farmOver.open.hen]);
  }
  out.res = res; return out;
""",
        "우리와 길",
    )
    assert len(got["res"]) == 9
    for z, n, fenced, lost, inside in got["res"]:
        assert fenced and lost == 0 and inside, (z, n, lost)


def test_animals_stand_where_the_walk_puts_them_on_both_screens() -> None:
    """내 농장과 이웃 농장 모두 닭장 · 외양간 · 먹이통과 동물 셋이 걸음 규칙의 자리에 그 꼴의
    그림으로 선다. 거둘 것 표는 내 농장에서만 거둘 것이 있는 동물(닭 · 양) 위에 뜬다. 먹이통은 내
    농장이면 먹이만큼(5끼 — 조금), 이웃 농장이면 늘 가득이다."""
    got = _play(
        r"""
  const hd = H.encHerd(herdOf(BOTH));
  const want = (owner) => H.decHerd(hd, 0).map((a, i) => {
    const s = spot(owner, i, a.kind, a.st, 28);
    return [A.herdSprite(a.kind, a.st, s.p.dir, s.p.frame, s.p.pose), s.q.x, s.q.y];
  });
  const stands = (owner, ls) => want(owner).every(([w, x, y]) =>
    herdPics(ls).some(([s, sx, sy]) => s === w && sx === x && sy === y));
  const houses = (ls) => herdPics(ls).filter(([s]) => s.height === 48 || s.height === 54).length;
  home(0, BOTH, { feed: 5 }); frames(12); let ls = g.frame();
  out.mine = [stands('me', ls), houses(ls), goods(ls), trough(ls)];
  g.tick(); out.hd = [room.hd, hd];
  visit('nb', 0, hd); frames(12); ls = g.frame();
  out.theirs = [stands('nb', ls), houses(ls), goods(ls), trough(ls)];
  return out;
""",
        "두 화면",
    )
    assert got["mine"] == [True, 2, 2, 1], "내 농장 — 동물 셋 · 집 둘 · 표 둘 · 조금 찬 먹이통"
    assert got["hd"][0] == got["hd"][1] and len(got["hd"][0]) == 3
    assert got["theirs"] == [True, 2, 0, 2], "이웃 농장 — 같은 동물 · 집 둘 · 표 없음 · 가득"


def test_a_ready_animal_is_harvested_then_petted() -> None:
    """곁의 내 닭을 누르면 달걀 둘을 거두고(사람이 손댄 것) hd 의 꼴이 바뀐다. 다시 누르면 쓰다듬어
    하트가 뜬다 — 보내는 칸은 그대로다(남에게 안 보임). 남의 농장의 거둘 것 있는 닭은 쓰다듬기만."""
    got = _play(
        r"""
  home(0, HENS); const s = spot('me', 0, 0, 2, 28); out.beside = beside(s.tile); frames(6);
  S.hand = false; g.tick(); const hd0 = room.hd;
  In.clickWorld(...s.mid);
  out.took = [S.save.herd.goods, S.save.herd.list[0][3], S.hand, S.floats.map((f) => f.text)];
  g.tick(); out.hd = [hd0, room.hd];
  sent = []; In.clickWorld(...s.mid); const ls = frames(3).flat(); g.tick();
  const keys = [...new Set(sent.flatMap(Object.keys))];
  out.pet = [S.save.herd.goods, hearted(ls), keys.filter((k) => !['x', 'y', 'd', 'm'].includes(k))];
  // 이웃 — 같은 판을 받은 남의 농장
  visit('nb', 0, H.encHerd(herdOf(HENS)));
  const t = spot('nb', 0, 0, 2, 28); beside(t.tile); frames(6);
  const mineNow = JSON.stringify(S.save.herd), f0 = S.floats.length;
  In.clickWorld(...t.mid); const ls2 = frames(3).flat();
  out.visit = [JSON.stringify(S.save.herd) === mineNow, hearted(ls2), S.floats.length - f0];
  return out;
""",
        "거두기 · 쓰다듬기",
    )
    assert got["beside"] is not None
    assert got["took"] == [[2, 0, 0], 0, True, ["+달걀 2"]]
    assert got["hd"] == ["IA", "EA"], "거둔 닭은 다 자란 꼴로 나간다"
    assert got["pet"] == [[2, 0, 0], True, []], "쓰다듬기는 내 화면의 하트뿐"
    assert got["visit"] == [True, True, 0], "남의 닭은 쓰다듬기만"


def test_a_hen_by_the_coop_is_reached_from_the_west_road() -> None:
    """닭장 곁에 선 닭을 서쪽 길(10, 6)에서 누르면 우리 문으로 걸어 들어가 곁에 닿아 거둔다."""
    got = _play(
        r"""
  // 닭이 닭장 곁(닭장 오른쪽 · 아래 칸)에 서 있는 때를 찾는다
  let found = null;
  for (let k = 0; k < 2000 && !found; k++) {
    at(0.05 + k * 0.0003); const p = H.walk('me', 0, 0, g.base.nowMs(), 28);
    const tx = Math.floor(p.x / 16), ty = Math.floor((p.y - 4) / 16);
    if ((tx === 14 && ty <= 2) || (ty === 3 && tx <= 13)) found = [tx, ty];
  }
  out.found = found;
  home(0, HENS);
  const s = spot('me', 0, 0, 2, 28); out.road = blocked(10, 6);
  g.stand(10, 6); Dr.snapCamera(); frames(2);
  In.clickWorld(...s.mid); out.walking = !!S.me.path && typeof S.me.pending.run;
  for (let i = 0; i < 600 && S.me.path; i++) g.frame();
  const [mx, my] = Sc.meTile();
  out.arrived = [S.me.path, S.save.herd.goods[0],
    Math.max(Math.abs(mx - s.tile[0]), Math.abs(my - s.tile[1]))];
  return out;
""",
        "서쪽 길에서",
    )
    assert got["found"] is not None and got["road"] is False
    assert got["walking"] == "function"
    assert got["arrived"][0] is None and got["arrived"][1] == 2 and got["arrived"][2] <= 1


def test_a_seated_press_stays_seated_only_within_reach() -> None:
    """바닥에 앉은 채 곁의 동물을 누르면 앉은 채로 거두고, 먼 동물을 누르면 일어서서 걸어간다."""
    got = _play(
        r"""
  home(0, BOTH); const hen = spot('me', 0, 0, 2, 28), cow = spot('me', 2, 2, 1, 28);
  beside(hen.tile); frames(2); out.sat = g.sit.sitFloor() && S.me.po > 0;
  In.clickWorld(...hen.mid); out.near = [S.save.herd.goods[0], S.me.po > 0, S.me.path];
  const [mx, my] = Sc.meTile();
  out.far = Math.max(Math.abs(cow.tile[0] - mx), Math.abs(cow.tile[1] - my));
  In.clickWorld(...cow.mid); out.walk = [S.me.po, !!S.me.path, typeof S.me.pending.run];
  return out;
""",
        "앉아서",
    )
    assert got["sat"] is True and got["far"] > 1
    assert got["near"] == [2, True, None], "곁의 닭 — 앉은 채 거둠"
    assert got["walk"] == [0, True, "function"], "먼 젖소 — 일어서서 걸어감"


def test_the_trough_is_mine_and_fills_for_coins() -> None:
    """먹이통은 내 농장에서만 쓸 거리다. 채우면 빈 끼만큼 한 끼 4원씩 받고, 돈이 모자라면 되는
    만큼, 가득이거나 돈이 없으면 거절 글을 띄운다."""
    got = _play(
        r"""
  home(0, HENS, { feed: 10 });
  const a = Sc.actAt(17, 5); out.act = a && [a.kind, a.label];
  out.fill = [R.fillTrough(), S.save.herd.feed, S.save.coins, S.hand];
  told = []; out.full = [R.fillTrough(), S.save.coins, told.slice()];
  home(0, HENS, { feed: 10, coins: 22 });
  out.some = [R.fillTrough(), S.save.herd.feed, S.save.coins];
  home(0, HENS, { feed: 10, coins: 3 });
  out.none = [R.fillTrough(), S.save.herd.feed, S.save.coins, told.slice()];
  visit('nb', 0, H.encHerd(herdOf(HENS))); out.theirs = Sc.actAt(17, 5);
  return out;
""",
        "먹이통",
    )
    assert got["act"] == ["trough", "먹이통"]
    assert got["fill"] == [True, 60, 300, True]
    assert got["full"] == [False, 300, ["먹이통이 가득 찼어요"]]
    assert got["some"] == [True, 15, 2]
    assert got["none"] == [False, 10, 3, ["돈이 모자라요"]]
    assert got["theirs"] is None


def test_a_new_day_grows_the_herd_quietly_and_resends() -> None:
    """병아리가 다 자라는 날이 지나면 hd 가 새 꼴(다 자람)로 나가고, 날 넘김은 사람이 손댄 것이
    아니다."""
    got = _play(
        r"""
  home(0, [[0, 11, 0, 0]], { feed: 20 }); g.tick(); const hd0 = room.hd;
  S.save.herd.day -= 1; S.hand = false; S.dirty = false;
  Dr.checkDay(); g.tick();
  out.day = [hd0, room.hd, S.save.herd.list[0][1], S.hand, S.dirty];
  return out;
""",
        "날 넘김",
    )
    assert got["day"] == ["A", "E", 12, False, True]


def test_hd_goes_only_with_a_herd() -> None:
    """가축이 없으면 hd 를 싣지 않고, 있으면 encHerd 그대로, 가축이 없어지면 한 번 지운다."""
    got = _play(
        r"""
  mine(0, null); slow(); NET.last = {}; out.none = 'hd' in g.tick();
  mine(0, HENS); slow(); out.some = g.tick().hd;
  mine(0, null); slow(); out.gone = g.tick().hd;
  return out;
""",
        "hd",
    )
    assert got["none"] is False and got["some"] == "IA" and got["gone"] is None


def test_a_new_pen_rises_when_the_herd_changes() -> None:
    """내 농장에 선 채 가축이 바뀌면(가게의 사기가 부르는 `herdChanged()`) 그 우리가 곧바로 서고
    hd 도 새 꼴이다. 느린 돌림만으로도 따라온다."""
    got = _play(
        r"""
  home(0, HENS); out.before = [S.farmOver.open.big, blocked(18, 1)];
  S.save.herd.list.push([2, 0, 0, 0]); R.herdChanged();
  out.after = [S.farmOver.open.big, blocked(18, 1), g.tick().hd];
  S.save.herd.list.pop(); slow(); out.back = [S.farmOver.open.big, blocked(18, 1), g.tick().hd];
  return out;
""",
        "우리가 섬",
    )
    assert got["before"] == [False, False]
    assert got["after"] == [True, True, "IAC"]
    assert got["back"] == [False, False, "IA"]


def test_the_pens_stay_while_the_owner_is_away() -> None:
    """구경하던 이웃이 잠깐 끊겨도 우리 · 동물이 그대로 서고, 다른 농장으로 가면 남지 않는다."""
    got = _play(
        r"""
  visit('nb', 0, H.encHerd(herdOf(BOTH))); frames(6);
  out.there = [over().fence, herdPics(g.frame()).length];
  g.leave('nb'); Sc.refarm(); frames(2);
  out.away = [over().fence, herdPics(g.frame()).length];
  visit('other', 0, null); frames(2);
  out.other = [over().fence, herdPics(g.frame()).length];
  return out;
""",
        "주인이 끊김",
    )
    assert got["there"] == [21, 6], "울타리 21칸 · 집 둘 · 먹이통 · 동물 셋"
    assert got["away"] == got["there"]
    assert got["other"] == [0, 0]


def test_first_pictures_are_spread_over_frames() -> None:
    """처음 보는 이웃의 가득 찬 2단계 농장(열한 마리) — 들어간 프레임에는 목장 그림을 굽지 않고, 그
    뒤 프레임마다 두 장까지만 굽고(거울 장도 한 장), 몇 프레임 뒤에는 모두 선다. 그 뒤 시계가 가
    걷는 동안에도 한 프레임도 빠지지 않는다. 내 농장은 마을에 있는 동안 미리 구워 들어간 첫
    프레임에 다 선다."""
    got = _play(
        r"""
  const full = [[0, 12, 0, 2], [0, 12, 3, 0], [0, 2, 0, 0], [0, 12, 0, 1], [0, 5, 0, 0],
    [0, 12, 9, 0], [1, 24, 0, 1], [1, 3, 0, 0], [1, 24, 20, 0], [2, 36, 0, 2], [2, 9, 0, 0]];
  const hd = H.encHerd(herdOf(full));
  g.peer('nb', g.presOf(g.save(2), { hd })); Sc.enter('f:nb', 1, 10, 3); g.stand(20, 6);
  Dr.snapCamera();
  const baked = [], drawn = [];
  for (let i = 0; i < 16; i++) {
    const n = R.herdBaked(); drawn.push(herdPics(g.frame()).length); baked.push(R.herdBaked() - n);
  }
  out.baked = baked; out.drawn = drawn; out.last = herdPics(g.frame()).length;
  const walking = [];
  for (let i = 0; i < 60; i++) { at(0.3 + i * 0.0002); walking.push(herdPics(g.frame()).length); }
  out.walking = [Math.min(...walking), Math.max(...walking)];
  // 내 농장 — 마을에서 느린 돌림을 몇 번 지나면 다 구워 둔다
  Sc.enter('v', 20, 14, 1); mine(2, full); slow(20);
  Sc.enter('f:me', 1, 10, 3); g.stand(20, 6); Dr.snapCamera();
  out.mine = herdPics(g.frame()).length;
  return out;
""",
        "첫 그림 나눠 굽기",
    )
    baked, drawn = got["baked"], got["drawn"]
    assert baked[0] == 0 and drawn[0] == 0, "들어간 프레임은 굽지 않는다"
    assert max(baked) <= 2 and sum(baked) >= 14, baked
    assert drawn == sorted(drawn), "한 번 선 것은 빠지지 않는다"
    assert got["last"] == 14, "집 둘 · 먹이통 · 열한 마리"
    assert got["walking"] == [14, 14], "걷는 동안 빠지는 동물이 없다"
    assert got["mine"] == 14
