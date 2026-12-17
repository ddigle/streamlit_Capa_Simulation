# Purpose: 텃밭마을 동물 카드 · 쓰다듬기 · 이웃 화면 하트 · 막은 사람 · 첫 안내를 지킨다.

"""게임 문서를 node 에서 그대로 들여(`test_village_places.py` 의 화면 · 다리 흉내와
`test_village_pet_walk.py` 의 동물 판 심기) 누르고 Space 를 치고 이웃의 `pa` 를 받는다.

- **누르는 차례**: 사람 · 쓸 거리 · 자리 뒤에 동물이다 — 가게 앞에 선 동물을 가게 칸에서
  누르면 가게다. 동물만 있는 곳을 누르면 동물 카드(걷지 않는다).
- **Space**: 앞에 쓸 것이 있으면 그것, 없을 때만 앞 칸의 동물 · 곁의 내 동물을 쓰다듬는다.
  보내는 쪽은 1초 쉰다. 멀리 있는 동물은 걸어가서 쓰다듬는다.
- **셋째 화면**: 이웃이 남의 동물(`o` = 주인 열쇠) · 내 동물 · 제 동물을 쓰다듬으면 그 동물의
  이름표와 하트가 뜬다. 처음 본 사람의 지난 동작 · 0.7초 안의 또 한 번은 없고, 밥(`k: 1`)은
  곧바로 하트가 뜨지 않는다(다 먹은 뒤 — `test_village_pet_feed.py`).
- **막은 사람**: 그 사람이 한 것 · 그 사람 동물에 한 것은 이름 · 하트가 없고, 카드에는
  주인 카드만 선다. 쓰다듬을 수 없다.
- **이름표 벌리기**: 배율 2 화면에서 쓰다듬은 동물의 이름과 그 위 하트가 주인 · 이웃 이름표를
  덮으면 사람 이름표처럼 비켜 선다(주인 이름표는 혼자일 때 그 자리). 하트가 사라져도 이름은
  제자리다.
- **카드 글**: 새끼 · 어른 · 내 것 · 남의 것에서 다르다.
- **첫 안내**: 데려온 적 없는 사람에게 대화창에 한 번(화면 읽기 자리는 안 덮음), 저장 표시는 없다.
- **문**(`rules/open.js` 의 `pet` · `herd`): 닫아도 이미 데려온 동물의 카드에는 「꾸미기」 가
  남고(옷장 「반려」 갈래와 같은 조건), 도움말은 가진 사람에게 동물 카드 · 곁의 동물 쓰다듬기 ·
  먹이통 줄을 그대로 말한다. 가진 것이 없으면 그 줄이 없다.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_open import DOM_JS
from test_village_pet_walk import _PETS, PET_FILES
from test_village_places import _STAGE, GAME_DIR

CARD_FILES = {**PET_FILES, "dm": "feats/dm.js"}

# 누르기 · Space 흉내와 그린 이름 · 하트 읽기 — 아래 장면들이 함께 쓴다
_HANDS = r"""
  const P = g.pet, In = g.input, Dm = g.dm, cards = [], pets = []; let shops = 0;
  UI.card = (k) => cards.push(k); UI.petCard = (k) => pets.push(k); UI.shop = () => { shops++; };
  In.bindInput();
  const tap = (wx, wy) => {
    cards.length = 0; pets.length = 0; S.me.path = null; const s0 = shops; In.clickWorld(wx, wy);
    return { cards: [...cards], pets: [...pets], walks: !!S.me.path, shop: shops - s0 };
  };
  const key = () => {
    const s0 = shops, ev = { code: 'Space', key: 'Space', preventDefault() {} };
    for (const f of heard.keydown) f(ev);
    return shops - s0;
  };
  const sent = () => { NET.last = {}; const pa = g.tick().pa; return pa ?? null; };
  const heart = A.heartSprite();
  const drawn = () => {
    const L = g.frame();
    return { names: L.filter((l) => l[0] === 'c' && l[1] === 'fillText').map((l) => l[2]),
      hearts: L.filter((l) => l[1] === 'drawImage' && l[2] === heart).length };
  };
  const at = (x, y) => ({ x: x * 16 + 8, y: y * 16 + 11 });
  const pup = R.encPet({ k: 0, out: 1, a: [one({ n: '보리', g: 1 }), null] });
  const kitten = R.encPet({ k: 1, out: 1, a: [null, one({ n: '나비' })] });
"""

_ORDER = r"""
  const out = {};
  start(); plant({ k: 0, out: 1, hi: 1, a: [one({ g: 1 }), null] });
  // 가게 앞 — 위를 본 나의 오른쪽에 선 동물의 몸이 가게 칸에 걸친다
  const shop = SC.v.acts.find((a) => a.kind === 'shop');
  g.stand(shop.x, shop.y + shop.h); S.me.dir = 1; run(240);
  const spot = P.petSpot('me'), top = (shop.y + shop.h - 1) * 16 + 12;
  out.overShop = { tile: [Math.floor(spot.x / 16), Math.floor(top / 16)],
    shopTiles: [shop.x, shop.x + shop.w - 1, shop.y + shop.h - 1], hit: P.petSpot('me') !== null };
  out.shopTap = tap(spot.x, top);
  out.petTap = tap(spot.x, spot.y - 4);
  out.shopKey = [key(), sent()];
  // 탁 트인 줄 — 앞에 아무것도 없으면 곁의 내 동물, 앞 칸에 이웃 동물이 서 있으면 그 동물
  g.stand(16, 17); S.me.dir = 3; run(240); now += 2000;
  out.mineKey = [key(), sent()];
  out.again = [key(), sent()];
  now += 1000; out.later = [key(), sent()];
  g.peer('pup', g.presOf(g.save(), { ...at(19, 17), pt: pup, d: 3 }));
  g.stand(17, 17); S.me.dir = 3; run(240); now += 1000;
  const front = P.petSpot('p-pup');
  out.front = { tile: [Math.floor(front.x / 16), Math.floor((front.y - 4) / 16)],
    key: [key(), sent()] };
  // 막은 사람의 동물은 앞 칸이어도 지나치고 곁의 내 동물을 쓰다듬는다
  Dm.block('pup', 'pup'); now += 1000;
  out.blockedKey = [key(), sent()];
  // 멀리 있는 이웃 동물 — 카드의 「쓰다듬기」 는 일어서 걸어가서 하고, 닿으면 보낸다
  g.peer('cat', g.presOf(g.save(), { ...at(28, 20), pt: kitten, d: 0 })); run(240); now += 1000;
  g.stand(16, 17); g.sit.sitFloor(); const before = sent();
  P.petTouch('p-cat');
  out.walk = { po: S.me.po, walks: !!S.me.path, sentAtOnce: sent() === before };
  for (let i = 0; i < 400 && S.me.path; i++) run(1);
  out.walk.arrived = sent();
  return out;
"""

_SEEN = r"""
  const out = {};
  start(); plant({ k: 0, out: 1, hi: 1, a: [one({ g: 1 }), null] });
  g.stand(20, 17); S.me.dir = 0;
  g.peer('pup', g.presOf(g.save(), { ...at(14, 18), pt: pup }));
  g.peer('kid', g.presOf(g.save(), { ...at(24, 18), pt: kitten }));
  run(240);
  const kidSays = (pa) => g.peer('kid', g.presOf(g.save(), { ...at(24, 18), pt: kitten, pa }));
  out.quiet = drawn();
  // 아이가 이웃 강아지를 — 셋째 화면(나)에도 그 이름 · 하트
  kidSays({ i: 1, o: 'pup' }); out.other = drawn();
  now += 1700; out.nameOnly = drawn(); now += 1000; out.over = drawn();
  // 아이가 내 동물을 · 제 동물을
  kidSays({ i: 2, o: S.sid }); out.mine = drawn(); now += 3000;
  kidSays({ i: 3 }); out.own = drawn();
  // 0.7초 안의 또 한 번은 없다
  now += 3000; kidSays({ i: 4, o: 'pup' }); now += 300; kidSays({ i: 5, o: S.sid });
  out.soon = drawn();
  // 처음 본 사람의 지난 동작은 그리지 않는다
  now += 3000; g.peer('late', g.presOf(g.save(), { ...at(22, 20), pa: { i: 9, o: 'pup' } }));
  out.first = drawn();
  // 막은 사람 — 그 사람 동물에 한 것도, 그 사람이 한 것도 없다
  Dm.block('pup', 'pup'); now += 1000;
  kidSays({ i: 7, o: 'pup' }); out.toBlocked = drawn(); now += 1000;
  g.peer('pup', g.presOf(g.save(), { ...at(14, 18), pt: pup, pa: { i: 8, o: S.sid } }));
  out.byBlocked = drawn();
  // 내가 막은 사람 동물을 쓰다듬으려 해도 아무 일 없다
  now += 2000; const was = sent(); P.petTouch('p-pup');
  out.touchBlocked = [sent() === was, drawn()];
  // 밥은 쓰다듬기와 달리 곧바로 하트가 뜨지 않는다 — 다 먹은 뒤에 뜬다
  now += 3000; kidSays({ i: 10, k: 1 }); out.food = drawn();
  return out;
"""

# 이름표 벌리기 — 배율 2 화면(이름표 높이 36점 · 양옆 10점씩, 글자 폭은 흉내 펜의 13점)에서
# 주인 곁에 쉰 동물을 쓰다듬은 뒤 이름표 · 하트 상자를 읽는다. 상자는 [가운데 x, 가운데 y, 폭, 높이]
# (화면 점)
_TAGS = r"""
  const out = {};
  Object.assign(g.V, { dpr: 2, S: 4, cw: 1600, ch: 1200, vw: 400, vh: 300 });
  S.name = '감자언덕의대장님';
  const look = () => {
    const L = g.frame(), r = { hearts: [] };
    for (const l of L) {
      const [pen, call, what, x, y, w, h] = l;
      if (pen === 'c' && call === 'fillText') r[what] = [x, y - 2, what.length * 13 + 20, 36];
      if (call === 'drawImage' && what === heart) r.hearts.push([x + w / 2, y + h / 2, w, h]);
    }
    return r;
  };
  start(); plant({ k: 0, out: 1, hi: 1, a: [one({ n: '콩이랑보리', g: 1 }), null] });
  out.mine = [0, 1, 2, 3].map((d) => {
    g.stand(20, 17); S.me.dir = d; run(300); now += 2000;
    const alone = look(); P.petTouch('me');
    const first = look(); now += 800; const mid = look(); now += 1000; const late = look();
    return { d, alone: alone[S.name], frames: [first, mid, late] };
  });
  // 이웃 화면 — 곁에 선 이웃이 제 동물을 쓰다듬는다(나는 멀리)
  plant({ k: -1, out: 1, hi: 1, a: [null, null] });
  const dog = R.encPet({ k: 0, out: 1, a: [one({ n: '콩이랑보리', g: 1 }), null] });
  g.stand(14, 22); S.me.dir = 0;
  const who = '해바라기언덕지기';
  out.theirs = [0, 3].map((d) => {
    g.peer(who, g.presOf(g.save(), { ...at(24, 18), pt: dog, d })); run(300); now += 2000;
    const alone = look();
    g.peer(who, g.presOf(g.save(), { ...at(24, 18), pt: dog, d, pa: { i: d + 1 } }));
    const first = look(); now += 800; const mid = look(); now += 1000; const late = look();
    return { d, alone: alone[who], frames: [first, mid, late] };
  });
  return out;
"""

_CARD = r"""
  const out = {};
  start(); plant({ k: 0, out: 1, hi: 1, a: [one(), null] });
  g.stand(20, 17);
  g.peer('cat', g.presOf(g.save(), { ...at(24, 18), pt: kitten }));
  run(240);
  const card = (k) => {
    const d = P.petCard(k);
    return d && { head: d.head, line: d.line, acts: d.acts.map((a) => a[1]) };
  };
  out.babyMine = card('me'); out.babyCat = card('p-cat');
  plant({ k: 0, out: 1, hi: 1, a: [one({ g: 1 }), null] });
  const cat = R.encPet({ k: 1, out: 1, a: [null, one({ n: '나비', g: 1 })] });
  g.peer('cat', g.presOf(g.save(), { ...at(24, 18), pt: cat }));
  run(30); out.grownMine = card('me'); out.grownCat = card('p-cat');
  Dm.block('cat', 'cat'); out.blocked = card('p-cat');
  out.nobody = card('p-none');
  // 누르기 — 이웃 동물을 누르면 동물 카드(주인 카드가 아니다)
  const c = P.petSpot('p-cat'); out.tap = tap(c.x, c.y - 6);
  return out;
"""

_HINT = r"""
  const sys = []; UI.sys = (m, quiet) => sys.push([m, !!quiet]);
  if (input.pet === null) delete S.save.pet; else S.save.pet = input.pet;
  S.dirty = false; S.hand = false;
  start(); run(3);
  const after = sys.length; run(30);
  const hi = S.save.pet ? S.save.pet.hi : null;
  // 다른 창의 판(안내 표가 아직 안 실린)을 받음 — 이 화면에서 적었으면 표를 다시 세운다
  delete S.save.pet; St.tellAll('taken'); run(3);
  return { sys, again: sys.length - after, hi, retaken: S.save.pet ? S.save.pet.hi : null,
    dirty: !!S.dirty, hand: !!S.hand };
"""


def _play(body: str, what: str, root: Path = GAME_DIR, pet: Any = None) -> Any:
    urls = {name: (root / path).as_uri() for name, path in CARD_FILES.items()}
    prelude = "const { UI } = g;\n" + _PETS + _HANDS
    source = f"{_STAGE}\ndone(async () => {{ const g = await setup();\n{prelude}\n{body}\n}});"
    stdin = json.dumps({"urls": urls, "pet": pet})
    return run_js_json(source, what=what, stdin=stdin, timeout=180)


@pytest.fixture(scope="module")
def order() -> Any:
    return _play(_ORDER, "village pet order")


@pytest.fixture(scope="module")
def seen() -> Any:
    return _play(_SEEN, "village pet seen")


@pytest.fixture(scope="module")
def card() -> Any:
    return _play(_CARD, "village pet card")


@pytest.fixture(scope="module")
def tags() -> Any:
    return _play(_TAGS, "village pet tags")


def test_a_pet_in_front_of_the_shop_does_not_take_the_shop(order: Any) -> None:
    """가게 칸에 걸친 동물의 몸을 눌러도 가게다 — 동물은 쓸 거리 · 자리 뒤에 묻는다."""
    o = order["overShop"]
    assert o["shopTiles"][0] <= o["tile"][0] <= o["shopTiles"][1]
    assert o["tile"][1] == o["shopTiles"][2]
    assert order["shopTap"] == {"cards": [], "pets": [], "walks": False, "shop": 1}


def test_pressing_a_pet_opens_its_card_without_walking(order: Any) -> None:
    """동물만 있는 곳을 누르면 동물 카드 — 걷지 않고 사람 카드도 아니다."""
    assert order["petTap"] == {"cards": [], "pets": ["me"], "walks": False, "shop": 0}


def test_space_pets_only_when_nothing_is_in_front(order: Any) -> None:
    """가게 앞 Space 는 가게(쓰다듬기 없음), 앞에 아무것도 없으면 곁의 내 동물을 쓰다듬는다."""
    assert order["shopKey"] == [1, None]
    assert order["mineKey"] == [0, {"i": 1}]


def test_petting_rests_a_second(order: Any) -> None:
    """보내는 쪽은 1초 쉰다 — 그 안의 Space 는 아무 일도 없다."""
    assert order["again"] == [0, {"i": 1}]
    assert order["later"] == [0, {"i": 2}]


def test_space_pets_the_neighbours_pet_in_front(order: Any) -> None:
    """앞 칸에 선 이웃 동물이 내 동물보다 먼저 — 보내는 동작에 주인 열쇠가 실린다."""
    assert order["front"]["tile"] == [18, 17]
    assert order["front"]["key"] == [0, {"i": 3, "o": "pup"}]


def test_space_passes_a_blocked_owners_pet(order: Any) -> None:
    """막은 사람의 동물은 앞 칸이어도 쓰다듬지 않는다 — 곁의 내 동물로 간다."""
    assert order["blockedKey"] == [0, {"i": 4}]


def test_petting_a_far_pet_walks_there_first(order: Any) -> None:
    """멀리 있는 동물 — 일어서 걸어가고, 닿은 뒤에야 보낸다."""
    w = order["walk"]
    assert w["po"] == 0 and w["walks"] is True and w["sentAtOnce"] is True
    assert w["arrived"] == {"i": 5, "o": "cat"}


def test_nothing_is_drawn_before_anyone_pets(seen: Any) -> None:
    """쓰다듬은 것이 없으면 동물 이름 · 하트가 없다."""
    assert seen["quiet"]["hearts"] == 0
    assert not {"보리", "콩이", "나비"} & set(seen["quiet"]["names"])


def test_a_third_screen_sees_the_heart(seen: Any) -> None:
    """이웃이 다른 이웃의 동물을 쓰다듬으면 나에게도 그 동물 이름과 하트가 뜬다. 하트는 1.6초,
    이름은 2.6초."""
    assert "보리" in seen["other"]["names"] and seen["other"]["hearts"] == 1
    assert "보리" in seen["nameOnly"]["names"] and seen["nameOnly"]["hearts"] == 0
    assert "보리" not in seen["over"]["names"]


def test_my_pet_and_their_own_pet(seen: Any) -> None:
    """`o` 가 내 열쇠면 내 동물, `o` 가 없으면 그 사람의 동물."""
    assert "콩이" in seen["mine"]["names"] and seen["mine"]["hearts"] == 1
    assert "나비" in seen["own"]["names"] and seen["own"]["hearts"] == 1


def test_no_heart_too_soon_for_food_or_on_first_sight(seen: Any) -> None:
    """한 사람의 동작은 0.7초에 하나, 밥(`k: 1`)은 곧바로 하트가 뜨지 않고(다 먹은 뒤), 처음 본
    사람의 지난 동작도 없다."""
    assert seen["soon"]["hearts"] == 1 and "보리" in seen["soon"]["names"]
    assert "콩이" not in seen["soon"]["names"]
    assert seen["food"]["hearts"] == 0
    assert seen["first"]["hearts"] == 0


def test_a_blocked_owner_shows_no_name_or_heart(seen: Any) -> None:
    """막은 사람 동물에 한 것 · 막은 사람이 한 것 모두 이름 · 하트가 없고, 내가 쓰다듬어도
    아무 일 없다."""
    assert seen["toBlocked"]["hearts"] == 0 and "보리" not in seen["toBlocked"]["names"]
    assert seen["byBlocked"]["hearts"] == 0 and "콩이" not in seen["byBlocked"]["names"]
    sent_same, after = seen["touchBlocked"]
    assert sent_same is True and after["hearts"] == 0 and "보리" not in after["names"]


def _covers(a: list[float], b: list[float]) -> bool:
    """[가운데 x, 가운데 y, 폭, 높이] 두 상자가 겹치나."""
    return abs(a[0] - b[0]) < (a[2] + b[2]) / 2 and abs(a[1] - b[1]) < (a[3] + b[3]) / 2


@pytest.mark.parametrize("whose", ["mine", "theirs"])
def test_a_petted_pets_name_and_heart_step_aside_from_name_tags(tags: Any, whose: str) -> None:
    """배율 2 화면 — 주인 곁에 쉰 동물을 쓰다듬으면 그 이름과 하트가 주인 이름표(이웃 화면이면
    이웃 이름표와 내 이름표)를 덮지 않고, 주인 이름표는 혼자일 때 그 자리다. 하트가 떠오르는
    동안과 사라진 뒤에도 동물 이름은 같은 자리다."""
    me, them = "감자언덕의대장님", "해바라기언덕지기"
    owner = me if whose == "mine" else them
    for case in tags[whose]:
        first, mid, late = case["frames"]
        for frame in (first, mid, late):
            assert "콩이랑보리" in frame, case["d"]
            assert frame[owner] == case["alone"], case["d"]
            people = [frame[name] for name in (me, them) if name in frame]
            for box in [frame["콩이랑보리"], *frame["hearts"]]:
                assert not any(_covers(box, tag) for tag in people), (case["d"], box, people)
        assert len(first["hearts"]) == len(mid["hearts"]) == 1 and late["hearts"] == []
        assert first["콩이랑보리"] == mid["콩이랑보리"] == late["콩이랑보리"], case["d"]


def test_card_words_differ_for_a_baby_and_a_grown_pet(card: Any) -> None:
    """새끼면 「아기 …」, 내 동물엔 함께한 날과 밥 주기 · 꾸미기, 이웃 동물엔 주인 카드."""
    assert card["babyMine"] == {
        "head": "콩이 · 내 아기 강아지",
        "line": "함께한 지 2일째",
        "acts": ["쓰다듬기", "밥 주기", "꾸미기"],
    }
    assert card["grownMine"]["head"] == "콩이 · 내 강아지"
    assert card["babyCat"] == {
        "head": "나비 · cat네 아기 고양이",
        "line": "",
        "acts": ["쓰다듬기", "cat 카드"],
    }
    assert card["grownCat"]["head"] == "나비 · cat네 고양이"


def test_a_blocked_owners_pet_card_has_no_name(card: Any) -> None:
    """막은 사람의 동물 — 동물 이름 없이 주인 카드만."""
    assert card["blocked"] == {"head": "cat네 고양이", "line": "", "acts": ["cat 카드"]}
    assert card["nobody"] is None


def test_pressing_a_neighbours_pet_opens_the_pet_card(card: Any) -> None:
    assert card["tap"] == {"cards": [], "pets": ["p-cat"], "walks": False, "shop": 0}


@pytest.mark.parametrize(
    ("pet", "told"),
    [
        (None, 1),
        ({"k": -1, "out": 1, "hi": 0, "a": [None, None]}, 1),
        ({"k": -1, "out": 1, "hi": 1, "a": [None, None]}, 0),
        (
            {
                "k": -1,
                "out": 1,
                "hi": 0,
                "a": [None, {"n": "나비", "f": "BCDBBBA", "w": "BAA", "b": 1, "g": 1, "m": 0}],
            },
            0,
        ),
    ],
)
def test_the_adopt_hint_is_told_once_without_a_save_mark(pet: Any, told: int) -> None:
    """데려온 적 없고 안내도 안 한 사람에게만 한 번, 대화창에만(화면 읽기 자리는 출석 도장 알림
    몫) — 적었다는 것은 저장에 두되 저장 표시는 하지 않는다(손대기 전에는 쓰지 않는다).
    다른 창의 판을 받아도 이 화면에서 적었으면 표를 다시 세운다."""
    got = _play(_HINT, "village pet hint", pet=pet)
    assert got["sys"] == [["강아지나 고양이를 데려올 수 있어요 — 내 모습 → 반려", True]] * told
    assert got["again"] == 0
    assert got["dirty"] is False and got["hand"] is False
    assert got["retaken"] == (1 if told else None)
    if told:
        assert got["hi"] == 1


def test_the_help_names_the_pet_keys() -> None:
    """도움말 글쇠 표 — 동물 누르기 · 곁의 동물 쓰다듬기 · 먹이통."""
    ui = (GAME_DIR / "ui.js").read_text(encoding="utf-8")
    assert "동물을 누르면 동물 카드" in ui
    assert "앞에 쓸 것이 없으면 곁의 동물 쓰다듬기" in ui
    assert "먹이통 · " in ui


# ---- 문 — pet · herd 를 닫은 사본 ----------------------------------------------------


def _shut(tmp_path: Path, *gates: str) -> Path:
    root = tmp_path / "game"
    shutil.copytree(GAME_DIR, root)
    source = (root / "rules" / "open.js").read_text(encoding="utf-8")
    for gate in gates:
        source, count = re.subn(rf"(\b{gate}): [1-9]", r"\1: 0", source)
        assert count == 1, gate
    (root / "rules" / "open.js").write_text(source, encoding="utf-8")
    return root


def test_a_shut_pet_gate_keeps_dress_on_a_held_pets_card(tmp_path: Path) -> None:
    """pet 문을 닫아도 이미 데려온 내 동물의 카드에는 「꾸미기」 가 선다 — 옷장 「반려」 갈래가
    열려 있는 것과 같다."""
    got = _play(
        r"""
  start(); plant({ k: 0, out: 1, hi: 1, a: [one({ g: 1 }), null] }); g.stand(20, 17); run(240);
  const d = P.petCard('me'); return d && d.acts.map((a) => a[1]);
""",
        "village pet card shut",
        root=_shut(tmp_path, "pet"),
    )
    assert got == ["쓰다듬기", "밥 주기", "꾸미기"]


_HELP = (
    DOM_JS
    + r"""
run(async () => {
  const g = await game(input.root), { UI } = g, out = {};
  const rows = () => { UI.help(); return texts('.keys span'); };
  g.fresh(); out.none = rows();
  const dog = { n: '콩이', f: 'BCDBBBA', w: 'AAA', b: 1, g: 1, m: 0 };
  g.fresh({ pet: { k: 0, out: 1, hi: 1, a: [dog, null] },
    herd: { day: 1, feed: 20, list: [[0, 12, 0, 0]], goods: [0, 0, 0] } });
  out.held = rows();
  return out;
});
"""
)


@pytest.mark.parametrize("shut", [False, True])
def test_the_help_names_pet_and_trough_keys_for_who_holds_them(tmp_path: Path, shut: bool) -> None:
    """문이 열린 판은 누구에게나, pet · herd 문을 닫은 판은 이미 데려온 동물 · 들인 가축이
    있는 사람에게만 도움말이 동물 카드 · 곁의 동물 쓰다듬기 · 먹이통을 말한다."""
    root = _shut(tmp_path, "pet", "herd") if shut else GAME_DIR
    stdin = json.dumps({"root": root.as_uri() + "/"})
    got = run_js_json(_HELP, what="village pet help", stdin=stdin, timeout=120)
    for who, has in (("none", not shut), ("held", True)):
        text = " ".join(got[who])
        assert ("동물을 누르면 동물 카드" in text) is has, who
        assert ("앞에 쓸 것이 없으면 곁의 동물 쓰다듬기" in text) is has, who
        assert ("먹이통 · " in text) is has, who
