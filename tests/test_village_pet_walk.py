# Purpose: 텃밭마을 강아지 · 고양이가 주인을 따라 걷고 곁에 쉬는 이음과 보내는 동물 글(pt)을 지킨다.

"""게임 문서를 node 에서 그대로 들여(`test_village_places.py` 의 화면 · 다리 흉내) 동물을
데려온 판을 심고 프레임을 돌린다. 그린 동물은 그리기 목록의 26×25 그림과 발 점으로 읽는다.

- **보냄**: 동물이 없는 사람의 presence 에는 새 칸이 없다. 데려온 사람은 `pt`(주인이 정한
  새끼 · 어른 그대로), 숨기거나 다른 판을 받아 없어지면 null 로 지운다.
- **따라가기**: 걷는 동안 발자국 뒤를 따르고, 멈추면 규칙(`restSpot`)이 낸 곁에 서서 앉고
  엎드린다. 멈춘 뒤 쉬는 자리로 맞추는 짧은 걸음에서 깜빡 뒤를 보지 않는다.
- **자리**: 장면을 옮기면(같은 칸 [5, 7] 을 지나는 농장 ↔ 집 포함) 새 장면의 곁에 곧바로
  서고, 주인이 자리에 앉으면 일어설 칸에 앉는다.
- **이웃**: 받은 `pt` 의 동물을 그 사람 곁에 그린다. 글이 없거나 틀리면 동물 없음이다.
- **비쳐 보임**: 동물이 비쳐 보이는 물건(see) 바로 뒤에 들면 사람 얼굴을 가릴 때처럼 그
  물건이 옅어진다.
- **문**: 자라기 문(`rules/open.js` 의 grow)을 닫으면 새끼도 다 자란 모습으로 그리고
  보내되 저장은 그대로다.
- **동작**: 밥 주기(하루 한 번 · `pa` 에 `k: 1`)와 다 자라게 하기(걸쇠 · `pt` 다시 지음)는
  저장을 고치고 사람이 한 일로 적는다. 문이 닫혔거나 동물이 없으면 아무 일도 없다.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_places import _STAGE, FILES, GAME_DIR

PET_FILES = {
    **FILES,
    "pet": "feats/pet.js",
    "petRules": "rules/pet.js",
    "petArt": "art/pets.js",
    "stages": "rules/stages.js",
    "open": "rules/open.js",
}

# 동물 판 심기와 그린 동물 읽기 — 아래 장면들이 함께 쓴다
_PETS = r"""
  const { S, SC, NET, state: St, petRules: R, petArt: A, scenes: Sc } = g;
  const today = g.base.today();
  const one = (more = {}) => ({ n: '콩이', f: 'BCDBBBA', w: 'BAA', b: today - 1, g: 0, m: 0,
    ...more });
  const plant = (pet, own = ['pet_h_ribbon']) => {
    S.save.pet = pet; S.save.own = own; St.tellAll('taken');
  };
  // 그리기 목록에서 동물(26×25 · 발 줄 바로 앞)만 — 발 점과 그림
  let seen = [];
  const isPet = (d) => d.spr && d.spr.width === 26 && d.spr.height === 25
    && Math.abs(d.sy - 0.01 - (d.y + 23)) <= 0.5;
  const start = () => {
    g.pet.petInit();
    St.addPart({ at: '*', list: (L) => {
      seen = L.filter(isPet).map((d) => ({ x: d.x + 13, y: d.y + 23, spr: d.spr }));
    } });
  };
  const SHOTS = [];
  for (const pose of ['stand', 'sit', 'lie']) {
    for (const d of [0, 1, 2, 3]) for (const f of [0, 1, 2]) SHOTS.push([pose, d, f]);
  }
  // 그 그림이 동물 글 code 의 어느 자세 · 쪽인가(걷는 장은 선 장의 1 · 2)
  const which = (spr, code) => {
    const p = R.decPet(code);
    for (const [pose, d, f] of SHOTS) if (A.petArt(p, d, f, pose) === spr) return pose + d;
    return '?';
  };
  const step = (ms = 16) => { now += ms - 16; return g.frame(); };
  const run = (n, ms = 16) => { for (let i = 0; i < n; i++) step(ms); return seen; };
  const meT = () => ({ x: Math.round(S.me.x), y: Math.round(S.me.y), d: S.me.dir, stand: null });
  const free = (x, y) => {
    const tx = Math.floor(x / 16), ty = Math.floor((y - 4) / 16);
    return !Sc.blockedIn(S.scene, tx, ty) && !Sc.onExit(S.scene, tx, ty);
  };
  const full = () => { NET.last = {}; return g.tick(); };
  const gap = (p, x, y) => Math.hypot(p.x - x, p.y - y);
"""

_WALK = r"""
  const out = {};
  // 동물이 없는 사람 — 부품을 걸어도 보내는 칸 · 그림이 그대로
  const bare = JSON.stringify(Object.keys(full()).sort());
  start();
  const after = JSON.stringify(Object.keys(full()).sort());
  out.none = { same: after === bare, pt: 'pt' in full(), drawn: run(3).length };
  // 새끼 강아지를 데려온 판 — 보내는 글 · 그린 모습(오른쪽을 본 주인의 왼쪽 뒤)
  g.stand(16, 17); S.me.dir = 3; plant({ k: 0, out: 1, hi: 1, a: [one(), null] });
  const code = R.encPet(S.save.pet);
  out.code = { sent: full().pt, code, head: code[0] };
  let s = run(2);
  out.first = { n: s.length, at: [s[0].x, s[0].y], rest: R.restSpot(meT(), free),
    shot: which(s[0].spr, code) };
  out.sits = which(run(200)[0].spr, code);
  // 탁 트인 줄을 오른쪽으로 여섯 칸 걷고 멈춤 — 걷는 동안 사이 · 보는 쪽, 멈춘 뒤 자리
  S.me.path = [[17, 17], [18, 17], [19, 17], [20, 17], [21, 17], [22, 17]];
  const trail = [];
  for (let i = 0; i < 330; i++) {
    const p = run(1)[0];
    trail.push({ walk: !!S.me.path, gap: Math.round(gap(p, S.me.x, S.me.y)),
      shot: which(p.spr, code), at: [p.x, p.y] });
  }
  const gaps = trail.filter((r) => r.walk).slice(20).map((r) => r.gap);
  out.walk = { gaps: [Math.min(...gaps), Math.max(...gaps)],
    shots: [...new Set(trail.map((r) => r.shot))].sort(),
    end: trail[trail.length - 1].at, rest: R.restSpot(meT(), free) };
  out.later = [which(run(60)[0].spr, code), which(run(900, 50)[0].spr, code)];
  // 자리 — 한 칸 걷고 분수 가장자리 자리에 앉으면 일어설 칸에 앉는다
  const seat = SC.v.seats.find((q) => q.kind === 'rim');
  S.me.path = [[21, 17]]; run(60); g.sit.sitSeat(seat); s = run(240);
  out.seat = { at: [s[0].x, s[0].y], want: R.restSpot({ ...meT(), stand: seat.stand }, free),
    shot: which(s[0].spr, code), dir: seat.dir };
  g.sit.standUp();
  // 좁은 곳 — 양옆이 막힌 칸(5, 16)에서 위를 보고 서면 곁 넷이 다 막혀 발치(아래)에 선다
  g.stand(5, 16); S.me.dir = 1; s = run(240);
  const tight = R.restSpot(meT(), free), [nx, ny] = [s[0].x, s[0].y];
  out.tight = { at: [nx, ny], rest: tight, free: free(nx, ny),
    walls: [free(4 * 16 + 8, 16 * 16 + 11), free(6 * 16 + 8, 16 * 16 + 11)] };
  // 장면 옮기기 — 마을 → 농장 → 집 → 농장(집 문 앞 [5, 7] 과 집 안 첫 칸이 같은 칸)
  const W = g.stages.FARM_WAYS, mine = 'f:' + S.sid, hops = [];
  const ways = [() => Sc.enter(mine, ...W.fromVillage), () => Sc.enter('h:' + S.sid, null, null, 1),
    () => Sc.enter(mine, ...W.fromHouse), () => Sc.enter('v', ...g.stages.VILLAGE.fromFarm)];
  for (const go of ways) {
    run(30); go();
    const p = run(1)[0], r = R.restSpot(meT(), free);
    let far = 0;
    for (let i = 0; i < 40; i++) far = Math.max(far, gap(run(1)[0], S.me.x, S.me.y));
    hops.push({ key: S.sceneKey.replace(S.sid, 'me'), first: [p.x, p.y], rest: r,
      far: Math.round(far) });
  }
  out.hops = hops;
  return out;
"""

_PEERS = r"""
  const out = {};
  start();
  plant({ k: 1, out: 1, hi: 1, a: [null, one({ g: 1, w: 'ABB' })] });
  const mine = R.encPet(S.save.pet);
  const cat = R.encPet({ k: 1, out: 1, a: [null, one({ g: 1, f: 'HHHBBBB' })] });
  const puppy = R.encPet({ k: 0, out: 1, a: [one(), null] });
  const at = (x, y) => ({ x: x * 16 + 8, y: y * 16 + 11 });
  g.peer('cat', g.presOf(g.save(), { ...at(14, 18), pt: cat }));
  g.peer('pup', g.presOf(g.save(), { ...at(24, 18), pt: puppy, d: 3 }));
  g.peer('plain', g.presOf(g.save(), { ...at(20, 21) }));
  const odd = [['odd1', 'Z' + cat.slice(1)], ['odd2', cat.replace(':', '')], ['odd3', 12],
    ['odd4', cat + 'x'.repeat(40)]];
  for (const [by, pt] of odd) g.peer(by, g.presOf(g.save(), { ...at(28, 20), pt }));
  const s = run(300);
  const by = (x, y) => s.filter((p) => gap(p, x * 16 + 8, y * 16 + 11) < 30);
  const kept = Object.fromEntries([...NET.peers.values()].map((e) => [e.key, e.p.pt ?? null]));
  const pup = by(24, 18)[0];
  out.peers = { drawn: s.length, kept, err: !!S.err,
    near: [by(14, 18).length, by(24, 18).length, by(20, 21).length, by(28, 20).length],
    pupAt: [pup.x, pup.y], pupRest: R.restSpot({ ...at(24, 18), d: 3, stand: null }, free),
    pupShot: which(pup.spr, puppy), catShot: which(by(14, 18)[0].spr, cat),
    mineShot: which(s.find((p) => gap(p, S.me.x, S.me.y) < 30).spr, mine) };
  // 이웃이 다른 장면으로 가면 그 동물도 이 장면에서 빠진다
  g.peer('cat', g.presOf(g.save(), { ...at(14, 18), pt: cat, sc: 'f:cat' }));
  out.left = run(2).length;
  // 숨기기 · 동물이 없는 판을 받음 — 보낸 칸을 null 로 지운다
  full();
  plant({ ...S.save.pet, out: 0 });
  out.hidden = { pt: g.tick().pt, drawn: run(2).filter((p) => gap(p, S.me.x, S.me.y) < 30).length };
  plant({ ...S.save.pet, out: 1 }); full();
  plant(undefined, []);
  out.gone = { pt: g.tick().pt };
  return out;
"""

_GATE = r"""
  start();
  plant({ k: 0, out: 1, hi: 1, a: [one(), null] });
  const s = run(3), sent = full().pt;
  const acts = { grow: g.pet.growNow(), feed: [g.pet.canFeed(), g.pet.feedNow()] };
  return { open: g.open.OPEN.grow, sent, saved: S.save.pet.a[0].g, look: R.decPet(sent),
    shot: which(s[0].spr, sent), baby: which(s[0].spr, R.encPet(S.save.pet)), acts,
    after: S.save.pet.a[0] };
"""

_ACTS = r"""
  const out = {}, P = g.pet;
  start();
  const ask = () => ({ can: P.canFeed(), dirty: !!S.dirty, hand: !!S.hand });
  // 동물이 없으면 아무 일도 없다
  S.dirty = S.hand = false;
  out.none = [P.canFeed(), P.feedNow(), P.growNow(), !!S.dirty, 'pa' in full()];
  // 새끼 강아지 — 밥은 하루 한 번, 보냄 칸 pa 에 밥 동작
  plant({ k: 0, out: 1, hi: 1, a: [one(), one({ g: 1 })] });
  S.dirty = S.hand = false; full();
  const before = ask(), fed = P.feedNow(), pa = g.tick().pa, after = ask();
  out.feed = { before, fed, pa, after, m: S.save.pet.a[0].m === today, again: P.feedNow(),
    sentAgain: 'pa' in g.tick() };
  // 바꾼 고양이는 밥 날이 따로다
  S.save.pet.k = 1; P.petChanged();
  const second = [P.canFeed(), P.feedNow()], pa2 = g.tick().pa;
  out.cat = { second, next: pa2.i === pa.i + 1 && pa2.k === 1 };
  // 다 자라게 — 새끼면 걸쇠를 세우고 보내는 첫 글자가 다 자란 것으로(다 자랐으면 아무 일 없음)
  S.save.pet.k = 0; P.petChanged(); full();
  S.dirty = S.hand = false;
  const grew = P.growNow(), pt = g.tick().pt;
  out.grow = { grew, g: S.save.pet.a[0].g, head: pt && pt[0], hand: !!S.hand,
    again: P.growNow(), shot: which(run(3)[0].spr, pt) };
  // petChanged — 저장을 손으로 고친 뒤 부르면 보내는 글이 따라온다
  S.save.pet.a[0].w = 'BBA'; P.petChanged();
  out.changed = g.tick().pt === R.encPet(S.save.pet);
  return out;
"""


# 61명 + 61마리 — 생김새 · 옷 · 종류 · 새끼가 저마다 다른 이웃 60이 서 있다가 오간다
_CROWD = r"""
  start();
  plant({ k: 0, out: 1, hi: 1, a: [one({ g: 1 }), null] });
  const B = g.base.B64, codes = [];
  const put = (i, r, m) => {
    const x = 4 + (i % 15) * 2 + (r % 2), y = 4 + Math.floor(i / 15) * 3;
    g.peer('n' + i, g.presOf(g.save(), { x: x * 16 + 8, y: y * 16 + 11, d: m ? 3 - (r % 2) : i % 4,
      m, pt: codes[i] }));
  };
  for (let i = 0; i < 60; i++) {
    const f = [8, 8, 8, 4, 4, 6, 4].map((m, j) => B[(i * (j + 3)) % m]).join('');
    const w = [5, 5, 5].map((m, j) => B[(i + j * 2) % m]).join('');
    codes.push(B[(i % 2) + 2 * ((i >> 1) % 2)] + f + w + ':');
    put(i, 0, 0);
  }
  const cached = [];
  const still = run(300).length; cached.push(A.petCached());
  for (let r = 1; r <= 6; r++) {
    for (let i = 0; i < 60; i++) put(i, r, 1);
    run(40); cached.push(A.petCached());
  }
  return { still, walking: run(1).length, cached, err: !!S.err };
"""


# 비쳐 보이는 물건 — 데려온 동물(다 자란 강아지 · 새끼 고양이)이 쉬는 자리 바로 앞에
# 폭 16 · 키 40 의 see 물건을 세운다(주인의 얼굴은 그 밖). 그 물건은 사람 얼굴을 가린
# 나무 · 키 큰 가구처럼 옅어지고, 곁(48점 옆)에 세운 같은 물건은 그대로다
_VEIL = r"""
  start();
  const veils = [0, 48].map((dx) => ({ see: 0.4, fade: 1, spr: { width: 16, height: 40 },
    x: 0, y: 0, sy: 0, dx }));
  St.addPart({ at: '*', list: (L) => {
    const p = seen.find((q) => gap(q, S.me.x, S.me.y) < 30); if (!p) return;
    for (const v of veils) { v.x = p.x - 8 + v.dx; v.y = p.y - 30; v.sy = p.y + 1; L.push(v); }
  } });
  const out = {};
  const pets = [['dog', { k: 0, out: 1, hi: 1, a: [one({ g: 1 }), null] }],
    ['kitten', { k: 1, out: 1, hi: 1, a: [null, one()] }]];
  for (const [name, pet] of pets) {
    g.stand(16, 17); S.me.dir = 3; plant(pet); run(240);
    const p = seen[0];
    for (const v of veils) v.fade = 1;
    run(90);
    out[name] = { fade: veils.map((v) => Math.round(v.fade * 100) / 100),
      meInside: g.draw.hidesFace({ ...veils[0], see: 0.4 }, S.me.x, S.me.y),
      at: [p.x, p.y], me: [S.me.x, S.me.y] };
  }
  return out;
"""


def _play(body: str, what: str, root: Path = GAME_DIR) -> Any:
    urls = {name: (root / path).as_uri() for name, path in PET_FILES.items()}
    source = f"{_STAGE}\ndone(async () => {{ const g = await setup();\n{_PETS}\n{body}\n}});"
    return run_js_json(source, what=what, stdin=json.dumps({"urls": urls}), timeout=180)


@pytest.fixture(scope="module")
def walk() -> Any:
    return _play(_WALK, "village pet walk")


@pytest.fixture(scope="module")
def peers() -> Any:
    return _play(_PEERS, "village pet peers")


@pytest.fixture(scope="module")
def acts() -> Any:
    return _play(_ACTS, "village pet acts")


def test_a_pet_behind_a_see_through_thing_thins_it() -> None:
    """동물이 나무 · 키 큰 가구 같은 비쳐 보이는 물건 바로 뒤에 들면, 주인 얼굴이 그 밖이어도
    그 물건이 정한 진하기(0.4)까지 옅어진다(새끼 고양이처럼 키가 낮아도). 곁의 같은 물건은
    그대로다."""
    got = _play(_VEIL, "village pet veil")
    for name in ("dog", "kitten"):
        assert got[name]["meInside"] is False, (name, got[name])
        assert got[name]["fade"] == [0.4, 1], (name, got[name])


def test_a_crowd_of_pets_keeps_drawing() -> None:
    """61명 + 61마리가 서 있다가 오가도 멈추지 않고, 구운 그림은 그림 쪽 상한(1,200장) 안이다."""
    got = _play(_CROWD, "village pet crowd")
    assert got["err"] is False
    assert got["still"] >= 40 and got["walking"] >= 40
    assert max(got["cached"]) <= 1200


def test_no_pet_sends_and_draws_nothing_new(walk: Any) -> None:
    """동물을 데려온 적 없는 사람 — 부품을 걸어도 presence 의 칸이 그대로고 그리는 것도 없다."""
    assert walk["none"] == {"same": True, "pt": False, "drawn": 0}


def test_a_pet_sends_its_text(walk: Any) -> None:
    """데려온 새끼 강아지 — 보내는 글은 규칙의 부호 그대로(첫 글자 = 종류 + 2 × 새끼)."""
    assert walk["code"]["sent"] == walk["code"]["code"]
    assert walk["code"]["head"] == "C"


def test_a_pet_stands_beside_and_sits(walk: Any) -> None:
    """처음 보이는 자리는 규칙의 쉬는 자리, 막 놓인 동물은 곧 앉는다."""
    first = walk["first"]
    assert first["n"] == 1
    assert first["at"] == first["rest"]
    assert first["shot"] in ("stand3", "sit3")
    assert walk["sits"] == "sit3"


def test_a_pet_follows_and_never_flicks_back(walk: Any) -> None:
    """오른쪽으로 걷는 동안 발자국 뒤를 따르고, 멈추면 쉬는 자리에 선다. 오른쪽으로 걷고
    멈춘 주인의 동물은 한 번도 왼쪽(2)을 보지 않는다 — 쉬는 자리로 물러나는 걸음에서도."""
    w = walk["walk"]
    assert 14 <= w["gaps"][0] and w["gaps"][1] <= 30
    assert w["end"] == w["rest"]
    assert w["shots"] == ["sit3", "stand3"]


def test_a_resting_pet_sits_then_lies(walk: Any) -> None:
    """3초 뒤 앉고 40초 뒤 엎드린다(엎드린 그림은 옆만 — 오른쪽을 본 주인 곁이면 오른쪽)."""
    assert walk["later"] == ["sit3", "lie3"]


def test_a_pet_sits_where_its_owner_would_stand_up(walk: Any) -> None:
    """주인이 자리에 앉으면 동물은 그 자리의 일어설 칸에 앉아 자리가 보는 쪽을 본다."""
    seat = walk["seat"]
    assert seat["at"] == seat["want"]
    assert seat["shot"] == f"sit{seat['dir']}"


def test_a_pet_finds_room_in_a_tight_spot(walk: Any) -> None:
    """양옆이 막힌 칸에 선 주인 — 동물은 담을 넘지 않고 규칙이 낸 빈 칸(발치)에 선다."""
    tight = walk["tight"]
    assert tight["walls"] == [False, False]
    assert tight["at"] == tight["rest"] and tight["free"] is True


def test_a_pet_comes_along_to_each_place(walk: Any) -> None:
    """농장 · 집 · 다시 농장(같은 칸 [5, 7]) · 마을 — 들어선 첫 프레임부터 새 장면의 쉬는
    자리에 있고, 앞 장면의 발자국을 따라 멀리서 걸어오지 않는다."""
    assert [h["key"] for h in walk["hops"]] == ["f:me", "h:me", "f:me", "v"]
    for hop in walk["hops"]:
        assert hop["first"] == hop["rest"], hop
        assert hop["far"] <= 30, hop


def test_neighbours_walk_their_own_pets(peers: Any) -> None:
    """받은 글의 동물만 그 사람 곁에 — 글이 없거나 틀리면(첫 글자 · ':' · 글이 아님 · 너무
    김) 받는 자리에서 버려 동물 없음이다. 새끼 · 어른 · 생김새는 받은 글 그대로다."""
    p = peers["peers"]
    assert p["err"] is False
    assert p["near"] == [1, 1, 0, 0]
    assert p["drawn"] == 3
    assert {k: v for k, v in p["kept"].items() if k not in ("cat", "pup")} == dict.fromkeys(
        ("plain", "odd1", "odd2", "odd3", "odd4")
    )
    assert p["pupAt"] == p["pupRest"]
    assert p["pupShot"] == "sit3"
    assert p["catShot"] == "sit0"
    assert p["mineShot"] == "sit1"


def test_a_pet_leaves_with_its_owner(peers: Any) -> None:
    assert peers["left"] == 2


def test_a_hidden_or_gone_pet_is_wiped_from_the_room(peers: Any) -> None:
    """숨기면 보낸 칸을 null 로 지우고 내 곁에서도 사라진다. 동물이 없는 판을 받아도 지운다."""
    assert peers["hidden"] == {"pt": None, "drawn": 0}
    assert peers["gone"] == {"pt": None}


def test_a_shut_grow_gate_shows_a_grown_pet(tmp_path: Path) -> None:
    """자라기 문을 닫은 판 — 새끼를 다 자란 모습으로 그리고 보낸다. 저장의 걸쇠는 그대로라
    다시 열면 새끼로 이어진다."""
    root = tmp_path / "village"
    shutil.copytree(GAME_DIR, root)
    gate = root / "rules" / "open.js"
    shut, count = re.subn(r"\bgrow: 1", "grow: 0", gate.read_text(encoding="utf-8"))
    assert count == 1
    gate.write_text(shut, encoding="utf-8")
    got = _play(_GATE, "village pet grow gate", root)
    assert got["open"] == 0
    assert got["sent"][0] == "A" and got["look"]["baby"] == 0
    assert got["saved"] == 0
    assert got["shot"] in ("stand1", "sit1") and got["baby"] == "?"
    assert got["acts"] == {"grow": False, "feed": [True, True]}
    assert got["after"]["g"] == 0
    opened = _play(_GATE, "village pet grow gate open")
    assert opened["open"] == 1 and opened["sent"][0] == "C" and opened["look"]["baby"] == 1
    assert opened["acts"]["grow"] is True and opened["after"]["g"] == 1


def test_a_shut_feed_gate_feeds_nothing(tmp_path: Path) -> None:
    """밥 문을 닫은 판 — 줄 수 없고 주어도 아무 일이 없다. 자라기는 그대로 된다."""
    root = tmp_path / "village"
    shutil.copytree(GAME_DIR, root)
    gate = root / "rules" / "open.js"
    shut, count = re.subn(r"\bfeed: 1", "feed: 0", gate.read_text(encoding="utf-8"))
    assert count == 1
    gate.write_text(shut, encoding="utf-8")
    got = _play(_GATE, "village pet feed gate", root)
    assert got["acts"] == {"grow": True, "feed": [False, False]}
    assert got["after"]["m"] == 0 and got["after"]["g"] == 1


def test_acts_without_a_pet_do_nothing(acts: Any) -> None:
    """[줄 수 있나, 밥, 다 자람, 저장 표시, pa 칸]."""
    assert acts["none"] == [False, False, False, False, False]


def test_feeding_is_once_a_day_and_told_once(acts: Any) -> None:
    """밥은 오늘(실제 날)을 적고 사람이 한 일로 표시한다. 같은 날 둘째는 아무 일 없고 다시
    보내지도 않는다. 이웃에게는 pa = { i, k: 1 } 한 번."""
    feed = acts["feed"]
    assert feed["before"] == {"can": True, "dirty": False, "hand": False}
    assert feed["fed"] is True
    assert set(feed["pa"]) == {"i", "k"} and feed["pa"]["k"] == 1
    assert feed["after"] == {"can": False, "dirty": True, "hand": True}
    assert feed["m"] is True
    assert feed["again"] is False and feed["sentAgain"] is False


def test_each_pet_has_its_own_meal_day(acts: Any) -> None:
    assert acts["cat"] == {"second": [True, True], "next": True}


def test_growing_now_sets_the_latch_and_the_look(acts: Any) -> None:
    """새끼 → 다 자람: 걸쇠가 서고 보내는 글의 첫 글자가 바뀌고(C → A) 내 화면도 다 자란
    모습이다. 이미 다 자랐으면 아무 일 없다."""
    grow = acts["grow"]
    assert grow["grew"] is True and grow["g"] == 1 and grow["head"] == "A"
    assert grow["hand"] is True and grow["again"] is False
    assert grow["shot"] != "?"
    assert acts["changed"] is True
