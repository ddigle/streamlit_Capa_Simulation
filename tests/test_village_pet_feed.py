# Purpose: 텃밭마을 강아지 · 고양이의 하루 한 번 밥(먹는 모습 · 이웃 화면 · 카드)을 지킨다.

"""게임 문서를 node 에서 그대로 들여(`test_village_places.py` 의 화면 · 다리 흉내와
`test_village_pet_walk.py` 의 동물 판 심기) 밥을 주고 받고 프레임을 돌린다. 그린 밥그릇은
그리기 목록에서 그릇 그림(`art/pets.js` 의 `dishBack` · `dishFront`)으로 읽는다.

- **먹는 모습**: 밥을 주면 동물이 주인 반대쪽 옆을 보고(그 자리를 못 쓰면 다른 쪽) 코앞에
  그릇이 놓인다 — 그릇 안쪽은 동물 뒤(sy − 0.2), 앞면은 동물 앞(sy + 0.2). 2.5초 동안 먹는 장
  둘을 번갈아 밥이 가득 → 반 → 빔, 그 뒤 그릇이 사라지고 하트 · 이름. 새 타이머는 없다.
  그릇은 주인 다리 · 신(발 점에서 양옆 6점)에 걸리지 않는다 — 주인 반대쪽이 막히고 주인 쪽이
  주인 발치면 그릇 없이 곧바로 하트 · 이름이다. 곧바로 아래 · 위에 쉰 새끼(그릇 13점 옆)는
  다리와 겹치지 않아 그릇이 그대로 선다.
- **걸으면**: 주인이 걷기 시작하면 그 자리에서 끝나고 따라온다. 밥은 준 것으로 남는다.
- **이웃 화면**: `pa` 의 `k: 1` 이면 그 사람의 동물이 같은 모습으로 먹는다. 처음 본 사람의
  지난 밥 · 막은 사람의 밥 · 남의 주인 열쇠가 붙은 밥(`k: 1` + `o`) · 모르는 동작은 없고,
  먹는 동안 또 온 밥은 받지 않는다. 받아 그리는 길은 밥 문을 보지 않는다.
- **카드**: 쓰다듬기 · 밥 주기 · 꾸미기. 오늘 먹었으면 흐린 「밥 주기」 와 「<요일> 밥은
  먹었어요」. 안 준 날(어제 · 오래전 · 앞날)의 카드는 한 번도 안 준 카드와 같은 글 · 같은 단추다.
- **다른 PC**: 같은 날 다른 창(PC)에서 준 판을 받으면 먹던 모습을 끊고 카드는 먹었어요.
- **자라기**: 먹는 동안은 자라지 않고, 다 먹은 뒤에 자란다.
- **반려 글**: 벌주는 말(「배고 · 굶 · 아프 · 연속 · 놓쳤」)이 없다.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_pet_walk import _PETS, PET_FILES
from test_village_places import _STAGE, GAME_DIR

FEED_FILES = {**PET_FILES, "dm": "feats/dm.js"}

# 그릇 · 먹는 장 · 하트 · 이름 읽기와 동물 카드 · 글쇠 · 0.5초 돌림 — 아래 장면들이 함께 쓴다
_EAT = r"""
  const P = g.pet, In = g.input, Dm = g.dm, B = g.base;
  In.bindInput();
  const heart = A.heartSprite(), front = A.dishFront(), backs = [0, 1, 2].map((n) => A.dishBack(n));
  let bowls = [];
  const begin = () => {
    start();
    St.addPart({ at: '*', list: (L) => {
      bowls = L.filter((d) => d.spr === front || backs.includes(d.spr)).map((d) => ({
        part: d.spr === front ? 'front' : 'back', food: backs.indexOf(d.spr), sy: d.sy,
        foot: [d.x + A.DISH.ox, d.y + A.DISH.oy] }));
    } });
  };
  const at = (x, y) => ({ x: x * 16 + 8, y: y * 16 + 11 });
  // 그 동물 그림이 무슨 장인가 — 먹는 장은 쪽과 장 번호까지(eat20 · eat21 · eat30 · eat31)
  const shotOf = (spr, code) => {
    const p = R.decPet(code);
    for (const d of [2, 3]) {
      for (const f of [0, 1]) if (A.petArt(p, d, f, 'eat') === spr) return 'eat' + d + f;
    }
    return which(spr, code);
  };
  // 한 프레임 — k 의 동물(발 점 · 그린 장 · 그린 차례), 그 둘레 그릇, 하트 수 · 쓴 글
  const view = (k, code) => {
    const L = g.frame(), spot = P.petSpot(k);
    const pet = spot && seen.find((p) => p.x === spot.x && p.y === spot.y);
    const near = bowls.filter((b) => spot && Math.abs(b.foot[0] - spot.x) <= 20
      && Math.abs(b.foot[1] - spot.y) <= 2);
    const ix = (spr) => L.findIndex((l) => l[1] === 'drawImage' && l[2] === spr);
    const back = near.find((b) => b.part === 'back');
    const order = pet ? [ix(backs[back ? back.food : 0]), ix(pet.spr), ix(front)] : [];
    return { foot: pet ? [pet.x, pet.y] : null, shot: pet ? shotOf(pet.spr, code) : '', bowls: near,
      all: bowls.length, order,
      hearts: L.filter((l) => l[1] === 'drawImage' && l[2] === heart).length,
      names: L.filter((l) => l[0] === 'c' && l[1] === 'fillText').map((l) => l[2]) };
  };
  // 지금부터 ms 동안 프레임마다 본 것을 줄인다 — 그릇이 선 동안의 장 · 밥 차례, 그릇이 걷힌 때,
  // 하트 · 이름이 처음 뜬 때(t0 — 밥을 준 때 — 부터 잰 ms)
  const watch = (k, code, ms, name, t0 = now) => {
    const from = now, rows = [];
    while (now - from < ms) rows.push({ t: now - t0, ...view(k, code) });
    const eat = rows.filter((r) => r.bowls.length), foods = [];
    for (const r of eat) {
      const f = r.bowls.find((b) => b.part === 'back').food; if (foods.at(-1) !== f) foods.push(f);
    }
    const when = (f) => { const r = rows.find(f); return r ? r.t : -1; };
    return { first: rows[0], shots: [...new Set(eat.map((r) => r.shot))].sort(), foods,
      end: when((r) => !r.bowls.length), heart: when((r) => r.hearts > 0),
      name: when((r) => r.names.includes(name)) };
  };
  const card = (k) => {
    const d = P.petCard(k);
    return d && { head: d.head, line: d.line, acts: d.acts.map((a) => [a[0], a[1], a[3] || '']) };
  };
  const SHIFT = { code: 'ShiftLeft', key: 'Shift', preventDefault() {} };
  const press = () => { for (const f of heard.keydown) f(SHIFT); };
  const slow = () => St.tellAll('slow', now);
"""

_MINE = r"""
  const out = {};
  begin();
  plant({ k: 0, out: 1, hi: 1, a: [one({ g: 1 }), null] });
  g.stand(20, 17); S.me.dir = 3; run(240);
  S.dirty = S.hand = false; full();
  out.card = card('me');
  // 타이머 — 밥을 주고 다 먹을 때까지 새로 서는 것이 없다
  let timers = 0; const si = globalThis.setInterval, st = globalThis.setTimeout;
  globalThis.setInterval = (...a) => { timers++; return si(...a); };
  globalThis.setTimeout = (...a) => { timers++; return st(...a); };
  out.fed = P.feedNow(); out.pa = g.tick().pa; out.hand = !!S.hand;
  const code = R.encPet(S.save.pet);
  out.eat = watch('me', code, 4400, '콩이');
  out.timers = timers; globalThis.setInterval = si; globalThis.setTimeout = st;
  out.me = [Math.round(S.me.x), Math.round(S.me.y)];
  out.after = { card: card('me'), can: P.canFeed(), again: P.feedNow(),
    m: S.save.pet.a[0].m === today, shot: view('me', code).shot };
  // 왼쪽을 본 주인 — 동물이 오른쪽에 쉬니 오른쪽을 보고 먹는다(고양이는 밥 날이 따로다)
  plant({ k: 1, out: 1, hi: 1, a: [one({ g: 1 }), one({ n: '나비', g: 1 })] });
  g.stand(20, 17); S.me.dir = 2; run(240);
  P.feedNow();
  const meAt = () => [Math.round(S.me.x), Math.round(S.me.y)];
  out.right = { me: meAt(), eat: watch('me', R.encPet(S.save.pet), 600, '나비') };
  // 주인 반대쪽 그릇 자리가 막혔으면 주인 쪽을 본다 — 오른쪽을 본 주인 왼쪽에 쉬는 동물의
  // 왼쪽이 막힌 칸
  let wall = null;
  for (let ty = 2; ty < 34 && !wall; ty++) for (let tx = 2; tx < 38 && !wall; tx++) {
    const me = at(tx, ty); if (!free(me.x, me.y)) continue;
    const [x, y] = R.restSpot({ ...me, d: 3, stand: null }, free);
    if (x < me.x - 16 && !free(x - 15, y + 1) && free(x + 15, y + 1)) wall = [tx, ty];
  }
  out.wall = !!wall;
  if (wall) {
    plant({ k: 0, out: 1, hi: 1, a: [one({ g: 1 }), null] });
    g.stand(...wall); S.me.dir = 3; Dr.snapCamera(); run(240);
    P.feedNow(); out.blocked = { me: meAt(), eat: watch('me', R.encPet(S.save.pet), 300, '콩이'),
      m: S.save.pet.a[0].m === today };
  }
  // 곧바로 아래 · 위에 쉰 새끼(그릇 13점 옆) — 오른쪽이 막혀 왼쪽을 본 주인의 동물은 발 아래 9 ·
  // 위 10 에 쉰다. 그릇 위 끝이 주인 발 줄이거나 주인이 그릇 앞이라 다리에 안 걸려 그대로 선다
  for (const [name, dy] of [['under', 9], ['over', -10]]) {
    let spot = null;
    for (let ty = 2; ty < 34 && !spot; ty++) for (let tx = 2; tx < 38 && !spot; tx++) {
      const me = at(tx, ty); if (!free(me.x, me.y)) continue;
      const [x, y] = R.restSpot({ ...me, d: 2, stand: null }, free);
      if (x === me.x && y === me.y + dy && free(x + 13, y + 1)) spot = [tx, ty];
    }
    out[name] = null;
    if (spot) {
      plant({ k: 0, out: 1, hi: 1, a: [one(), null] });
      g.stand(...spot); S.me.dir = 2; Dr.snapCamera(); run(240);
      P.feedNow(); out[name] = { me: meAt(), eat: watch('me', R.encPet(S.save.pet), 300, '콩이') };
    }
  }
  return out;
"""

_WALK = r"""
  const out = {};
  begin();
  plant({ k: 0, out: 1, hi: 1, a: [one(), null] });
  g.stand(20, 17); S.me.dir = 3; run(240);
  const code = R.encPet(S.save.pet);
  P.feedNow(); run(30);
  out.eating = view('me', code).bowls.length;
  // 걷기 시작 — 그 프레임부터 그릇이 없고 동물이 따라 걷는다. 하트도 없다
  S.me.path = [[21, 17], [22, 17], [23, 17], [24, 17]];
  const rows = []; for (let i = 0; i < 200; i++) rows.push(view('me', code));
  out.walk = { firstBowls: rows[0].bowls.length, bowls: Math.max(...rows.map((r) => r.all)),
    hearts: Math.max(...rows.map((r) => r.hearts)),
    shots: [...new Set(rows.map((r) => r.shot))].sort(),
    gap: Math.round(Math.hypot(rows.at(-1).foot[0] - S.me.x, rows.at(-1).foot[1] - S.me.y)) };
  out.kept = { m: S.save.pet.a[0].m === today, can: P.canFeed() };
  return out;
"""

_PEER = r"""
  const out = {};
  begin();
  plant({ k: 0, out: 1, hi: 1, a: [one({ g: 1 }), null] });
  g.stand(20, 17); S.me.dir = 0;
  const kitten = R.encPet({ k: 1, out: 1, a: [null, one({ n: '나비' })] });
  const pup = R.encPet({ k: 0, out: 1, a: [one({ n: '보리', g: 1 }), null] });
  const kidSays = (pa) => g.peer('kid',
    g.presOf(g.save(), { ...at(24, 18), pt: kitten, ...(pa ? { pa } : {}) }));
  kidSays(); run(240);
  const mine = R.encPet(S.save.pet);
  const none = () => {
    const v = view('me', mine); return { all: v.all, mine: v.bowls.length, shot: v.shot };
  };
  // 이웃의 밥 — 그 사람의 새끼 고양이가 먹는다. 0.7초 뒤 또 온 밥은 먹는 동안이라 받지
  // 않는다(끝나는 때 그대로)
  const t0 = now; kidSays({ i: 1, k: 1 }); out.first = view('p-kid', kitten);
  out.me = none(); now = t0 + 700;
  kidSays({ i: 2, k: 1 });
  out.kid = watch('p-kid', kitten, 3000, '나비', t0);
  // 남의 주인 열쇠가 붙은 밥(내 열쇠 · 다른 이웃 열쇠) · 모르는 동작 — 아무도 먹지 않는다
  g.peer('pup', g.presOf(g.save(), { ...at(15, 18), pt: pup })); run(240);
  out.foreign = [{ i: 3, k: 1, o: S.sid }, { i: 4, k: 1, o: 'pup' }, { i: 5, k: 2 }].map((pa) => {
    now += 3000; kidSays(pa); const v = [view('p-kid', kitten), view('p-pup', pup)];
    return { all: v[0].all, kid: v[0].shot, pup: v[1].shot, mine: none().shot };
  });
  // 처음 본 사람의 지난 밥은 안 보인다
  g.peer('late', g.presOf(g.save(), { ...at(27, 20), pt: pup, pa: { i: 9, k: 1 } })); run(2);
  out.late = view('p-late', pup);
  // 막은 사람의 밥은 안 보인다 · 먹는 동안 막으면 그 자리에서 걷히고 하트도 없다
  now += 3000; Dm.block('kid', 'kid'); kidSays({ i: 6, k: 1 });
  out.blocked = watch('p-kid', kitten, 3000, '나비');
  g.peer('late', g.presOf(g.save(), { ...at(27, 20), pt: pup, pa: { i: 10, k: 1 } }));
  out.lateEats = view('p-late', pup).bowls.length;
  Dm.block('late', 'late');
  out.cut = watch('p-late', pup, 3000, '보리');
  return out;
"""

_CARD = r"""
  const out = {};
  begin(); g.stand(20, 17);
  const cardOf = (m, b = today - 3) => {
    plant({ k: 0, out: 1, hi: 1, a: [one({ g: 1, b, m }), null] }); run(30);
    return { ...card('me'), can: P.canFeed() };
  };
  out.never = cardOf(0); out.yesterday = cardOf(today - 1); out.long = cardOf(today - 9);
  out.ahead = cardOf(today + 1); out.adopt = cardOf(0, today); out.fed = cardOf(today);
  out.week = R.weekOf(today);
  return out;
"""

_TAKEN = r"""
  const out = {};
  begin();
  plant({ k: 0, out: 1, hi: 1, a: [one({ g: 1 }), null] });
  g.stand(20, 17); S.me.dir = 3; run(240);
  P.feedNow(); run(20);
  out.eating = view('me', R.encPet(S.save.pet)).bowls.length;
  // 다른 PC 에서 같은 날 밥을 준 판이 들어옴(먹던 판은 아직 저장 전) — 먹던 모습을 끊고
  // 하트도 없다. 카드는 먹었어요
  plant({ k: 0, out: 1, hi: 1, a: [one({ g: 1, m: today }), null] });
  out.cut = watch('me', R.encPet(S.save.pet), 3000, '콩이');
  out.card = card('me'); out.can = P.canFeed(); out.again = P.feedNow();
  return out;
"""

_GROW = r"""
  const out = {};
  begin();
  plant({ k: 0, out: 1, hi: 1, a: [one({ b: today - 5 }), null] });
  g.stand(20, 17); S.me.dir = 3; run(240);
  press(); P.feedNow(); run(2); slow();
  out.eating = { g: S.save.pet.a[0].g, bowls: view('me', R.encPet(S.save.pet)).bowls.length };
  for (let i = 0; i < 70; i++) { run(2); slow(); }
  out.stillEating = S.save.pet.a[0].g;
  run(120); press(); slow();
  out.after = S.save.pet.a[0].g;
  return out;
"""

_GATE = r"""
  const out = {};
  begin();
  plant({ k: 0, out: 1, hi: 1, a: [one({ g: 1 }), null] });
  g.stand(20, 17); S.me.dir = 0; full();
  const pup = R.encPet({ k: 0, out: 1, a: [one({ n: '보리', g: 1 }), null] });
  g.peer('pup', g.presOf(g.save(), { ...at(24, 18), pt: pup })); run(240);
  out.card = card('me'); out.feed = [P.canFeed(), P.feedNow(), 'pa' in g.tick()];
  g.peer('pup', g.presOf(g.save(), { ...at(24, 18), pt: pup, pa: { i: 1, k: 1 } }));
  out.peer = watch('p-pup', pup, 3200, '보리');
  return out;
"""


def _play(body: str, what: str, root: Path = GAME_DIR) -> Any:
    urls = {name: (root / path).as_uri() for name, path in FEED_FILES.items()}
    prelude = "const { UI } = g, Dr = g.draw;\n" + _PETS + _EAT
    source = f"{_STAGE}\ndone(async () => {{ const g = await setup();\n{prelude}\n{body}\n}});"
    return run_js_json(source, what=what, stdin=json.dumps({"urls": urls}), timeout=180)


@pytest.fixture(scope="module")
def mine() -> Any:
    return _play(_MINE, "village pet feed mine")


@pytest.fixture(scope="module")
def peer() -> Any:
    return _play(_PEER, "village pet feed peer")


@pytest.fixture(scope="module")
def cards() -> Any:
    return _play(_CARD, "village pet feed card")


FED = ["feed", "밥 주기"]


def test_the_card_offers_a_meal(mine: Any) -> None:
    """카드 — 쓰다듬기 · 밥 주기 · 꾸미기(밥 주기에 끈 까닭 없음)."""
    assert mine["card"]["acts"] == [["pet", "쓰다듬기", ""], [*FED, ""], ["dress", "꾸미기", ""]]


def test_feeding_sends_one_meal_and_marks_the_save(mine: Any) -> None:
    """밥을 주면 보내는 칸 pa 에 밥 동작 하나, 사람이 한 일로 적는다."""
    assert mine["fed"] is True and mine["hand"] is True
    assert set(mine["pa"]) == {"i", "k"} and mine["pa"]["k"] == 1


def test_the_pet_turns_away_and_eats_from_a_bowl_at_its_nose(mine: Any) -> None:
    """오른쪽을 본 주인의 왼쪽에 쉰 동물 — 왼쪽(주인 반대쪽)을 보고, 그릇은 코앞(발 점에서
    왼쪽 15 · 아래 1). 그릇 안쪽 → 동물 → 앞면 차례로, sy 는 동물 sy ± 0.2."""
    first = mine["eat"]["first"]
    fx, fy = first["foot"]
    assert fx < mine["me"][0]
    assert first["shot"].startswith("eat2")
    back = next(b for b in first["bowls"] if b["part"] == "back")
    front = next(b for b in first["bowls"] if b["part"] == "front")
    assert back["foot"] == front["foot"] == [fx - 15, fy + 1]
    assert back["sy"] == pytest.approx(fy + 0.01 - 0.2)
    assert front["sy"] == pytest.approx(fy + 0.01 + 0.2)
    a, b, c = first["order"]
    assert -1 < a < b < c


def test_eating_bobs_and_empties_the_bowl_then_shows_a_heart(mine: Any) -> None:
    """먹는 장 둘을 번갈아, 밥은 가득 → 반 → 빔. 2.5초에 그릇이 걷히고 하트 · 이름이 뜬다."""
    eat = mine["eat"]
    assert eat["shots"] == ["eat20", "eat21"]
    assert eat["foods"] == [2, 1, 0]
    assert 2480 <= eat["end"] <= 2560
    assert eat["heart"] == eat["end"] and eat["name"] == eat["end"]


def test_after_the_meal_the_card_says_it_ate_today(mine: Any) -> None:
    """같은 날 두 번째 — 흐린 「밥 주기」 와 「<요일> 밥은 먹었어요」. 주어도 아무 일 없다.
    동물은 쉬던 모습으로 돌아간다."""
    after = mine["after"]
    assert after["card"]["acts"][1][:2] == FED
    assert re.fullmatch(r"[일월화수목금토]요일 밥은 먹었어요", after["card"]["acts"][1][2])
    assert after["can"] is False and after["again"] is False and after["m"] is True
    assert not after["shot"].startswith("eat")


def test_no_new_timer_runs_the_meal(mine: Any) -> None:
    """먹는 동안의 때는 그리기 돌림이 본다 — setInterval · setTimeout 을 새로 세우지 않는다."""
    assert mine["timers"] == 0


def test_a_pet_on_the_right_eats_facing_right(mine: Any) -> None:
    right = mine["right"]
    first = right["eat"]["first"]
    assert first["foot"][0] > right["me"][0]
    assert first["shot"].startswith("eat3")
    assert first["bowls"][0]["foot"] == [first["foot"][0] + 15, first["foot"][1] + 1]


def test_a_bowl_never_stands_on_its_owners_legs(mine: Any) -> None:
    """주인 반대쪽 그릇 자리가 막힌 칸이고 주인 쪽 그릇 자리는 주인 발치(쉬는 거리 21 의 동물
    코앞 — 주인 발 점에서 6점)라 다리 · 신에 걸리면 그릇을 놓지 않고 곧바로 하트 · 이름이 뜬다.
    밥은 준 것으로 남는다. 그릇이 선 장면(주인 반대쪽)의 그릇은 주인 발 점에서 그릇 반폭 9 +
    다리 반폭 6 넘게 떨어진다."""
    assert mine["wall"] is True
    blocked = mine["blocked"]
    eat = blocked["eat"]
    assert eat["first"]["foot"][0] < blocked["me"][0]
    assert eat["first"]["all"] == 0 and eat["shots"] == [] and eat["foods"] == []
    assert not eat["first"]["shot"].startswith("eat")
    assert eat["heart"] == 0 and eat["name"] == 0
    assert blocked["m"] is True
    for got, me in (
        (mine["eat"]["first"], mine["me"]),
        (mine["right"]["eat"]["first"], mine["right"]["me"]),
    ):
        for bowl in got["bowls"]:
            assert abs(bowl["foot"][0] - me[0]) >= 9 + 6


@pytest.mark.parametrize("name", ["under", "over"])
def test_a_baby_resting_right_below_or_above_still_gets_its_bowl(mine: Any, name: str) -> None:
    """곧바로 아래(발 점 + 9) · 위(− 10)에 쉰 새끼는 그릇이 주인 발 점에서 13점 옆이어도 그대로
    놓인다 — 아래면 그릇 위 끝이 주인 발 줄(다리와 안 겹침), 위면 주인이 그릇 앞에 그려진다."""
    got = mine[name]
    assert got is not None
    me, first = got["me"], got["eat"]["first"]
    assert first["foot"][0] == me[0] and first["shot"].startswith("eat")
    assert len(first["bowls"]) == 2
    assert all(b["foot"] == [me[0] + 13, first["foot"][1] + 1] for b in first["bowls"])


def test_walking_off_ends_the_meal_and_the_pet_follows() -> None:
    """먹다가 주인이 걸으면 그 프레임부터 그릇이 없고(하트도 없음) 동물은 따라 걷는다. 밥은
    준 것으로 남는다."""
    got = _play(_WALK, "village pet feed walk")
    assert got["eating"] == 2
    walk = got["walk"]
    assert walk["firstBowls"] == 0 and walk["bowls"] == 0 and walk["hearts"] == 0
    assert not any(s.startswith("eat") for s in walk["shots"])
    assert any(s.startswith("stand") for s in walk["shots"])
    assert walk["gap"] <= 30
    assert got["kept"] == {"m": True, "can": False}


def test_a_neighbours_meal_shows_on_my_screen(peer: Any) -> None:
    """이웃이 준 밥 — 그 사람의 동물이 같은 모습으로 먹고 2.5초 뒤 하트 · 이름. 내 동물은 그대로."""
    first = peer["first"]
    assert first["shot"].startswith("eat") and len(first["bowls"]) == 2
    assert peer["me"] == {"all": 2, "mine": 0, "shot": peer["me"]["shot"]}
    assert not peer["me"]["shot"].startswith("eat")
    kid = peer["kid"]
    assert kid["foods"] == [2, 1, 0]


def test_a_second_meal_while_eating_is_not_taken(peer: Any) -> None:
    """먹는 동안 또 온 밥은 받지 않는다 — 처음 밥에서 2.5초에 끝난다(새로 2.5초가 아니다)."""
    kid = peer["kid"]
    assert 2480 <= kid["end"] <= 2560
    assert kid["heart"] == kid["end"]


def test_meals_with_another_owner_or_unknown_acts_are_dropped(peer: Any) -> None:
    """남의 주인 열쇠가 붙은 밥(`k: 1` + `o` — 내 열쇠든 이웃 열쇠든) · 모르는 동작은 아무
    동물도 먹지 않는다."""
    for got in peer["foreign"]:
        assert got["all"] == 0
        assert not any(got[k].startswith("eat") for k in ("kid", "pup", "mine"))


def test_a_newcomer_does_not_see_an_old_meal(peer: Any) -> None:
    """처음 본 사람의 지난 밥은 그리지 않는다."""
    assert peer["late"]["bowls"] == [] and not peer["late"]["shot"].startswith("eat")


def test_a_blocked_owners_meal_is_hidden(peer: Any) -> None:
    """막은 사람의 밥은 안 보이고, 먹는 동안 막으면 그 프레임부터 그릇 · 하트가 없다."""
    blocked = peer["blocked"]
    assert blocked["end"] == 0 and blocked["shots"] == [] and blocked["heart"] == -1
    assert peer["lateEats"] == 2
    cut = peer["cut"]
    assert cut["end"] == 0 and cut["heart"] == -1


def test_a_day_without_a_meal_looks_like_the_first_day(cards: Any) -> None:
    """안 준 날(어제 · 아흐레 전 · 앞날에 준 판)의 카드는 한 번도 안 준 카드와 글 · 단추가
    모두 같고, 처음 데려온 날과도 「함께한 날」 줄 말고 같다 — 벌주는 말 · 표시가 없다."""
    never = cards["never"]
    assert never["acts"] == [["pet", "쓰다듬기", ""], [*FED, ""], ["dress", "꾸미기", ""]]
    assert never["can"] is True
    for day in ("yesterday", "long", "ahead"):
        assert cards[day] == never
    adopt = cards["adopt"]
    assert {**adopt, "line": never["line"]} == never
    assert adopt["line"] == "함께한 지 1일째" and never["line"] == "함께한 지 4일째"


def test_a_meal_given_today_greys_the_button(cards: Any) -> None:
    fed = cards["fed"]
    assert fed["can"] is False
    assert fed["acts"][1] == [*FED, cards["week"] + " 밥은 먹었어요"]
    assert {**fed, "acts": cards["never"]["acts"], "can": True} == cards["never"]


def test_a_meal_from_another_pc_stops_the_bowl_and_says_it_ate() -> None:
    """같은 날 다른 PC 에서 준 판이 들어오면 먹던 그릇이 그 자리에서 걷히고(하트 없음) 카드는
    먹었어요 — 또 줄 수 없다."""
    got = _play(_TAKEN, "village pet feed taken")
    assert got["eating"] == 2
    assert got["cut"]["end"] == 0 and got["cut"]["heart"] == -1
    assert got["card"]["acts"][1][:2] == FED and got["card"]["acts"][1][2].endswith("밥은 먹었어요")
    assert got["can"] is False and got["again"] is False


def test_a_pet_does_not_grow_while_eating() -> None:
    """다섯 밤 지난 새끼 — 보고 있어도 먹는 동안은 자라지 않고 다 먹은 뒤 자란다."""
    got = _play(_GROW, "village pet feed grow")
    assert got["eating"] == {"g": 0, "bowls": 2}
    assert got["stillEating"] == 0
    assert got["after"] == 1


def test_a_shut_feed_gate_keeps_drawing_neighbours_meals(tmp_path: Path) -> None:
    """밥 문을 닫은 사본 — 카드에 「밥 주기」 가 없고 줄 수 없지만, 이웃의 밥은 받아 그린다."""
    root = tmp_path / "village"
    shutil.copytree(GAME_DIR, root)
    gate = root / "rules" / "open.js"
    shut, count = re.subn(r"\bfeed: 1", "feed: 0", gate.read_text(encoding="utf-8"))
    assert count == 1
    gate.write_text(shut, encoding="utf-8")
    got = _play(_GATE, "village pet feed gate", root)
    assert [a[1] for a in got["card"]["acts"]] == ["쓰다듬기", "꾸미기"]
    assert got["feed"] == [False, False, False]
    assert got["peer"]["foods"] == [2, 1, 0] and got["peer"]["heart"] > 0


PUNISH = ("배고", "굶", "아프", "연속", "놓쳤")


@pytest.mark.parametrize("path", ["feats/pet.js", "rules/pet.js", "art/pets.js"])
def test_pet_words_never_punish(path: str) -> None:
    """반려 글 · 주석에 벌주는 말이 없다 — 안 줬다는 표시 · 횟수 · 이어 주기가 없다."""
    text = (GAME_DIR / path).read_text(encoding="utf-8")
    assert [w for w in PUNISH if w in text] == []
