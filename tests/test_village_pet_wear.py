# Purpose: 텃밭마을 강아지 · 고양이 옷 열두 벌 — 가게 「꾸밈」 의 입어 보기 · 두 번 눌러 사기 · 모자람과, 옷장 「반려」 갈래의 입히기 · 새끼 옷 · 다른 PC · 이웃 글 · 문을 지킨다.
# ruff: noqa: E501

"""강아지 · 고양이 옷(PE6 — `frontend/village/feats/wardrobe.js` 의 `fillWear` · 「반려」 갈래)을 `test_village_open.py`
의 작은 가짜 DOM 위에서 실제로 눌러 본다. 동물 이음(`feats/pet.js`)도 함께 걸어 보내는 칸(pt)을 받는다.

- **가게 「꾸밈」**: 데려온 동물이 있는 사람에게만 사람 줄 뒤에 「반려 · 모자 / 목 / 옷」 이 선다(동물 없는 사람의 창은
  그대로). 입어 보면 미리보기가 사람 대신 그 동물이고(새끼가 옷을 입어 보면 다 자란 모습), 사람 것을 입어 보면 다시 사람이다.
  입어 보고 닫으면 저장 · 보내는 칸 · 손댄 표시가 그대로다.
- **두 번 눌러 사기**: 첫 누름은 글만 바뀌고 둘째에 사며 바로 적힌다. 산 것은 「가진 것」 이 되어 다시 못 사고, 입어 보던 것은
  그대로이며, 사기만 해서는 입히지 않는다. 지금 돈보다 비싸면 단추가 꺼지고, 그사이 돈이 줄었으면 알림만 뜨고 그대로다.
- **개로 사서 고양이에 입힘**: 강아지를 데리고 산 옷을 옷장에서 고양이로 바꿔 입히고 「이대로 하기」 하면 고양이의 그
  글자만 바뀌고 보내는 동물 글에 실린다. 안 산 옷은 입어 보기만 되고 저장하지 않는다.
- **새끼 때 고른 옷**: 옷 줄 이름이 「옷 · 다 자라면 입어요」 이고, 고른 옷은 저장 · 보내는 글에 실리되 새끼 그림에는 없다가
  다 자라면 이웃 그림에도 보인다.
- **다른 PC**: 적힌 저장을 다시 읽어(붙였다 나눠도) 산 것 · 입은 것 · 돈이 그대로이고 보내는 글도 같다.
- **문**(`rules/open.js`): pwear 를 닫으면 가진 옷만 남고(사기 0) 입히기는 된다. grow 를 닫으면 「다 자라면 입어요」 가 없고
  고른 옷이 바로 보인다.

폭 · 붙박이 미리보기 · 진짜 브라우저의 이웃 화면은 저장소 밖 하네스(`pet_wear.py`), 서버 저장의 다른 PC 는 `e2e/pet_store.py` 가 본다.
"""

from __future__ import annotations

import json
import re
import shutil
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_open import DOM_JS, GAME_DIR

# 장면 — 가게 「꾸밈」 과 옷장 「반려」 갈래를 누르며 저장 · 보내는 칸 · 창 글을 모은다
_COMMON = r"""
  const g = await game(input.root), { S, UI, Shop, Ward } = g;
  const [St, Pet, Net, R, Base, Art, People, Look, Wide] = await Promise.all(['state.js', 'feats/pet.js', 'net.js', 'rules/pet.js', 'base.js', 'art/pets.js',
    'art/people.js', 'rules/look.js', 'rules/wide.js'].map((p) => import(input.root + p)));
  Shop.shopInit(); Ward.wardrobeInit(); Pet.petInit();
  const sent = []; St.BRIDGE.room.presence = (p) => sent.push(JSON.parse(JSON.stringify(p))); St.NET.connected = true;
  // 보내는 칸 — 다 다시 보낸 꼴의 열쇠와 동물 글
  const full = () => { St.NET.last = {}; pass(300); Net.netTick(); const p = sent[sent.length - 1] || {}; return { keys: Object.keys(p).sort(), pt: p.pt ?? null }; };
  const today = Base.today();
  const hash = (c) => c.getContext('2d').d.reduce((h, v) => (h * 31 + v) >>> 0, 7);
  const view = () => hash(win.querySelector('.wd-view'));
  // 미리보기가 그 동물 · 그 사람을 그렸을 때의 그림 — wearView 의 자리 그대로(가짜 캔버스는 그림자를 안 그린다)
  const canvas = () => { const c = document.createElement('canvas'); c.width = 30; c.height = 45; return c; };
  const petView = (p) => { const c = canvas(); c.getContext('2d').drawImage(Art.petArt(p, 0, 0, 'stand'), 15 - Art.PET_CELL.ox, 38 - Art.PET_CELL.oy); return hash(c); };
  const manView = (look, wear) => { const c = canvas(); c.getContext('2d').drawImage(People.charSprite(look, 0, 0, 0, wear), 15 - Look.PERSON.ox, 36 - Look.PERSON.oy); return hash(c); };
  // 묶음 이름의 칸들 — [이름, 글 줄, 단추 글(꺼졌으면 「꺼짐」)]
  const after = (h) => { const p = h.up.childNodes; return p[p.indexOf(h) + 1]; };
  const head = (name) => win.querySelectorAll('h3').find((h) => h.textContent === name);
  const cells = (name) => (head(name) ? after(head(name)).childNodes : []);
  const rack = (name) => cells(name).map((q) => [q.childNodes[1].childNodes[0].textContent, q.childNodes[1].childNodes[1].textContent, ...q.childNodes.slice(2).map((b) => b.textContent + (b.disabled ? ' 꺼짐' : ''))]);
  const wearHeads = () => win.querySelectorAll('h3').filter((h) => after(h) && after(h).classList.contains('goods')).map((h) => h.textContent);
  const cell = (name, thing) => cells(name).find((q) => q.childNodes[1].childNodes[0].textContent === thing);
  const tryOn = (name, thing) => cell(name, thing).childNodes[2].click();
  const pressed = (name, thing) => cell(name, thing).childNodes[2].attrs['aria-pressed'];
  const buy = (name, thing) => { const b = cell(name, thing).childNodes[3]; b.click(); b.click(); };
  const last = () => toasts().slice(-1)[0] ?? null;
  const save = () => button('이대로 하기'), off = () => [save().className.includes('wd-off'), save().attrs['aria-disabled']];
  const grow = () => win.querySelectorAll('button').find((b) => b.textContent === '기다리지 않고 다 자라게' || b.textContent === '한 번 더 누르기');
  // 새끼 강아지(꼬리 뒤 판 글자 xy)와 다 자란 고양이
  const PET = (k) => ({ k, out: 1, hi: 1, a: [{ n: '콩이', f: 'BAAAAAA', w: 'AAAxy', b: today - 1, g: 0, m: 0 }, { n: '나비', f: 'CAAAAAA', w: 'AAA', b: today - 9, g: 1, m: 0 }] });
  const fresh = (more) => { g.fresh(more); St.tellAll('taken'); S.dirty = false; S.hand = false; };
"""

_WEAR = (
    DOM_JS
    + r"""
run(async () => {
"""
    + _COMMON
    + r"""
  const out = {};
  // 동물 없는 사람의 꾸밈 — 반려 묶음이 없다
  fresh({ coins: 1000 }); UI.shop('wear'); out.none = texts('h3'); UI.close();

  // 가게 — 새끼 강아지를 데리고 있는 사람. 입어 보고 닫으면 아무것도 안 바뀐다
  fresh({ coins: 1000, pet: PET(0) }); const disk0 = shelf.get(g.at), sent0 = full();
  UI.shop('wear');
  out.shop = { heads: texts('h3'), racks: ['반려 · 모자', '반려 · 목', '반려 · 옷 · 다 자라면 입어요'].map(rack), man: view() === manView('01234', '') };
  tryOn('반려 · 모자', '털모자');
  out.shop.hat = [view() === petView({ kind: 0, baby: 1, f: 'BAAAAAA', w: 'DAA' }), pressed('반려 · 모자', '털모자')];
  tryOn('반려 · 옷 · 다 자라면 입어요', '스웨터');
  out.shop.knit = [view() === petView({ kind: 0, baby: 0, f: 'BAAAAAA', w: 'DAC' }), pressed('반려 · 모자', '털모자'), pressed('반려 · 옷 · 다 자라면 입어요', '스웨터')];
  tryOn('반려 · 모자', '털모자');
  out.shop.hatOff = [view() === petView({ kind: 0, baby: 0, f: 'BAAAAAA', w: 'AAC' }), pressed('반려 · 모자', '털모자')];
  tryOn('모자', '리본');
  out.shop.ribbon = view() === manView('01234', Look.setWear('', 'hat', 1));
  UI.close(); pass(3000);
  out.shop.after = [shelf.get(g.at) === disk0, JSON.stringify(full()) === JSON.stringify(sent0), S.dirty, S.hand];

  // 두 번 눌러 산다 — 방울 목걸이 150원. 입어 보던 스웨터 · 미리보기는 산 뒤에도 그대로, 사도 입히지는 않는다
  UI.shop('wear'); tryOn('반려 · 옷 · 다 자라면 입어요', '스웨터'); const v0 = view();
  const b = cell('반려 · 목', '방울 목걸이').childNodes[3]; b.click();
  const once = [b.textContent, S.save.own.slice(), S.save.coins]; b.click();
  out.buy = { once, twice: [S.save.own, S.save.coins, g.disk().own, g.disk().coins, last()], row: rack('반려 · 목')[0],
    kept: [view() === v0, pressed('반려 · 옷 · 다 자라면 입어요', '스웨터'), win.querySelectorAll('.wd-view').length], w: [S.save.pet.a[0].w, g.disk().pet.a[0].w], pt: full().pt };
  UI.close();

  // 모자람 — 지금 돈보다 비싼 것은 단추가 꺼지고, 그사이 돈이 줄었으면 알림만 뜨고 그대로
  fresh({ coins: 300, pet: PET(0) }); UI.shop('wear');
  out.poor = { crown: rack('반려 · 모자').find((r) => r[0] === '작은 왕관'), scarf: rack('반려 · 목').find((r) => r[0] === '목도리') };
  S.save.coins = 100; buy('반려 · 목', '목도리'); out.poor.late = [S.save.coins, S.save.own, g.disk().own, last()];
  UI.close();

  // 개로 사서 고양이에 입힘 — 강아지를 데리고 가게에서 산 뒤 옷장에서 고양이로 바꿔 입힌다
  fresh({ coins: 2000, pet: PET(0) }); UI.shop('wear'); buy('반려 · 목', '방울 목걸이'); buy('반려 · 옷 · 다 자라면 입어요', '스웨터'); UI.close();
  out.cat = { bought: [S.save.own, S.save.pet.k, S.save.pet.a[0].w, S.save.pet.a[1].w] };
  UI.avatar('pet');
  out.cat.dogHeads = texts('h3').slice(-3);
  button('고양이').click();
  out.cat.heads = texts('h3').slice(-3); out.cat.racks = ['모자', '목', '옷'].map(rack);
  tryOn('목', '방울 목걸이'); out.cat.view = view() === petView({ kind: 1, baby: 0, f: 'CAAAAAA', w: 'ABA' }); out.cat.off = off();
  save().click(); out.cat.saved = [S.save.pet.a[1].w, S.save.pet.a[0].w, full().pt, UI.modalOpen(), last()];

  // 안 산 옷 — 입어 보기만, 「이대로 하기」 는 흐리고 눌러도 저장하지 않는다. 벗으면 다시 된다
  UI.avatar('pet'); tryOn('모자', '작은 왕관');
  const tried = off(); save().click(); out.refuse = [tried, S.save.pet.a[1].w, UI.modalOpen(), last()];
  tryOn('모자', '작은 왕관'); out.refuse.push(off()); UI.close();

  // 새끼 때 고른 옷 — 저장 · 보내는 글에는 실리고 새끼 그림에는 없다가 다 자라면 보인다
  UI.avatar('pet'); button('강아지').click();
  tryOn('옷 · 다 자라면 입어요', '스웨터');
  out.baby = { view: view() === petView({ kind: 0, baby: 0, f: 'BAAAAAA', w: 'AAC' }) };
  save().click(); const pt1 = full().pt, see1 = R.petLook(R.decPet(pt1));
  out.baby.saved = [S.save.pet.a[0].w, pt1, see1.baby, see1.cloth, hash(Art.petArt(R.decPet(pt1))) === hash(Art.petArt({ ...R.decPet(pt1), w: 'AAA' }))];
  UI.avatar('pet'); S.hand = false; grow().click(); grow().click(); UI.close();
  const pt2 = full().pt, see2 = R.petLook(R.decPet(pt2));
  out.baby.grown = [pt2, see2.baby, see2.cloth, hash(Art.petArt(R.decPet(pt2))) === hash(Art.petArt({ ...R.decPet(pt2), w: 'AAA' })), S.hand];

  // 다른 PC — 2초 저장이 적은 판을 다시 읽어(붙였다 나눠도) 그대로, 그 판으로 지은 보내는 글도 같다
  g.Draw.writeSave();
  { const back = g.Save.openSave((k) => shelf.get(k) ?? null, KEY), joined = Wide.joinSave(back.save, Base.dayNow());
    const again = g.Save.fixSave(JSON.parse(JSON.stringify(Wide.splitSave(joined))));
    out.other = [back.from, again.own, again.coins, again.pet.k, again.pet.a[0].w, again.pet.a[1].w];
    S.save = again; St.tellAll('taken'); out.other.push(full().pt === pt2); }

  // 옷장에서 입어 보고 닫으면 저장 · 보내는 칸 · 손댄 표시가 그대로
  S.dirty = false; S.hand = false; pass(3000); const disk1 = shelf.get(g.at), sent1 = full();
  UI.avatar('pet'); tryOn('모자', '작은 왕관'); tryOn('목', '방울 목걸이'); UI.close(); pass(3000);
  out.look = [shelf.get(g.at) === disk1, JSON.stringify(full()) === JSON.stringify(sent1), S.dirty, S.hand];
  return out;
});
"""
)


@pytest.fixture(scope="module")
def wear() -> dict[str, Any]:
    root = json.dumps({"root": GAME_DIR.as_uri() + "/"})
    got = run_js_json(_WEAR, what="village pet wear", stdin=root, timeout=120)
    assert isinstance(got, dict)
    return got


HATS = [["리본", "200원"], ["밀짚모자", "400원"], ["털모자", "400원"], ["작은 왕관", "1,200원"]]
NECKS = [
    ["방울 목걸이", "150원"],
    ["목수건", "200원"],
    ["나비 넥타이", "250원"],
    ["목도리", "300원"],
]
CLOTHES = [["줄무늬 옷", "500원"], ["스웨터", "600원"], ["비옷", "700원"], ["망토", "800원"]]
PERSON = ["모자", "소품", "머리탈", "전신탈"]


def test_the_shop_shows_pet_wear_only_to_a_keeper(wear: dict[str, Any]) -> None:
    """동물 없는 사람의 꾸밈은 사람 줄 넷 그대로, 데려온 사람에게는 그 뒤에 반려 옷 묶음 셋(새끼면 옷 줄에 「다 자라면 입어요」)."""
    assert wear["none"] == PERSON
    got = wear["shop"]
    assert got["heads"] == [*PERSON, "반려 · 모자", "반려 · 목", "반려 · 옷 · 다 자라면 입어요"]
    # 가진 돈 1,000원 — 작은 왕관(1,200원)만 단추가 꺼진다
    for rows, table in zip(got["racks"], (HATS, NECKS, CLOTHES), strict=True):
        assert rows == [
            [name, price, "입어 보기", "사기 꺼짐" if name == "작은 왕관" else "사기"]
            for name, price in table
        ]
    assert got["man"] is True


def test_trying_pet_wear_shows_the_pet(wear: dict[str, Any]) -> None:
    """입어 보면 미리보기가 그 동물이고, 새끼도 옷 자리에 입어 보는 것이 있는 동안은 다 자란 모습(모자를 벗어도 옷이 보임) · 사람 것을 입어 보면 다시 사람이다."""
    got = wear["shop"]
    assert got["hat"] == [True, "true"]
    assert got["knit"] == [True, "true", "true"]
    assert got["hatOff"] == [True, "false"]
    assert got["ribbon"] is True


def test_trying_then_closing_changes_nothing(wear: dict[str, Any]) -> None:
    assert wear["shop"]["after"] == [True, True, False, False]
    assert wear["look"] == [True, True, False, False]


def test_buying_takes_two_presses_and_is_written_at_once(wear: dict[str, Any]) -> None:
    got = wear["buy"]
    assert got["once"] == ["한 번 더 누르기", [], 1000]
    assert got["twice"] == [
        ["pet_n_bell"],
        850,
        ["pet_n_bell"],
        850,
        "방울 목걸이 샀어요 — 「내 모습」 의 「반려」 에서 입어요",
    ]
    # 산 것은 다시 못 산다
    assert got["row"] == ["방울 목걸이", "가진 것", "입어 보기"]
    # 입어 보던 스웨터 · 미리보기 그대로, 미리보기는 하나
    assert got["kept"] == [True, "true", 1]
    # 사기만 해서는 입히지 않는다
    assert got["w"] == ["AAAxy", "AAAxy"]
    assert got["pt"] == "CBAAAAAAAAA:콩이"


def test_short_money_buys_nothing(wear: dict[str, Any]) -> None:
    got = wear["poor"]
    assert got["crown"] == ["작은 왕관", "1,200원", "입어 보기", "사기 꺼짐"]
    assert got["scarf"] == ["목도리", "300원", "입어 보기", "사기"]
    assert got["late"] == [100, [], [], "돈이 모자라요"]


def test_wear_bought_with_the_dog_dresses_the_cat(wear: dict[str, Any]) -> None:
    got = wear["cat"]
    assert got["bought"] == [["pet_n_bell", "pet_c_knit"], 0, "AAAxy", "AAA"]
    assert got["dogHeads"] == ["모자", "목", "옷 · 다 자라면 입어요"]
    assert got["heads"] == ["모자", "목", "옷"]
    hats, necks, clothes = got["racks"]
    assert hats == [[name, price, "입어 보기"] for name, price in HATS]
    assert necks == [
        ["방울 목걸이", "가진 것", "입어 보기"],
        *[[name, price, "입어 보기"] for name, price in NECKS[1:]],
    ]
    assert clothes[1] == ["스웨터", "가진 것", "입어 보기"]
    assert got["view"] is True and got["off"] == [False, "false"]
    # 고양이의 목 글자만 바뀌고 강아지는 그대로, 다 자란 고양이(첫 글자 B)의 글에 실린다
    assert got["saved"] == ["ABA", "AAAxy", "BCAAAAAAABA:나비", False, "모습을 바꿨어요"]


def test_unbought_wear_is_only_tried(wear: dict[str, Any]) -> None:
    tried, w, still, toast, untried = wear["refuse"]
    assert tried == [True, "true"]
    assert (w, still, toast) == ("ABA", True, "안 산 것은 입어 보기만 돼요 — 가게에서 살 수 있어요")
    assert untried == [False, "false"]


def test_clothes_picked_for_a_baby_show_when_grown(wear: dict[str, Any]) -> None:
    got = wear["baby"]
    assert got["view"] is True
    # 옷 글자만 바뀌고(뒤 판 글자 xy 그대로) 새끼 글(C)에 실리지만, 새끼 그림에는 옷이 없다
    assert got["saved"] == ["AACxy", "CBAAAAAAAAC:콩이", 1, 0, True]
    # 다 자라면 같은 글자로 이웃 그림에도 옷이 선다
    assert got["grown"] == ["ABAAAAAAAAC:콩이", 0, 2, False, True]


def test_bought_and_worn_wear_stays_on_another_pc(wear: dict[str, Any]) -> None:
    assert wear["other"] == ["v2", ["pet_n_bell", "pet_c_knit"], 1250, 0, "AACxy", "ABA", True]


_GATES = (
    DOM_JS
    + r"""
run(async () => {
  const out = {};
  for (const [name, root] of Object.entries(input.roots)) {
    input.root = root;
    const o = out[name] = {};
"""
    + _COMMON.replace("\n  ", "\n    ")
    + r"""
    // 방울 목걸이 · 스웨터를 가진 사람 — 가게의 반려 묶음, 옷장의 옷 줄, 새끼 강아지에게 스웨터 · 고양이에게 방울 목걸이
    fresh({ coins: 2000, own: ['pet_n_bell', 'pet_c_knit'], pet: PET(0) });
    UI.shop('wear'); o.shop = wearHeads().filter((h) => h.startsWith('반려')).map((h) => [h, rack(h)]); UI.close();
    UI.avatar('pet'); o.ward = wearHeads().map((h) => [h, rack(h)]);
    tryOn(wearHeads().find((h) => h.startsWith('옷')), '스웨터'); save().click(); o.dog = full().pt;
    const see = R.petLook(R.decPet(o.dog)); o.see = [see.baby, see.cloth];
    UI.avatar('pet'); button('고양이').click(); tryOn('목', '방울 목걸이'); save().click(); o.pt = full().pt;
  }
  return out;
});
"""
)
GATES = ("pwear", "grow")


@pytest.fixture(scope="module")
def gates(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """문을 하나씩 닫은 사본 둘과 다 연 지금 판."""
    roots = {"": GAME_DIR}
    source = (GAME_DIR / "rules" / "open.js").read_text(encoding="utf-8")
    for gate in GATES:
        shut, count = re.subn(rf"(\b{gate}): [1-9]", r"\1: 0", source)
        assert count == 1, gate
        roots[gate] = tmp_path_factory.mktemp("petwear") / gate
        shutil.copytree(GAME_DIR, roots[gate])
        (roots[gate] / "rules" / "open.js").write_text(shut, encoding="utf-8")
    data = {"roots": {name: path.as_uri() + "/" for name, path in roots.items()}}
    got = run_js_json(_GATES, what="village pet wear gates", stdin=json.dumps(data), timeout=240)
    assert isinstance(got, dict)
    return got


BELL = ["방울 목걸이", "가진 것", "입어 보기"]
KNIT = ["스웨터", "가진 것", "입어 보기"]


def test_open_gates_sell_every_pet_wear(gates: dict[str, Any]) -> None:
    got = gates[""]
    assert [h for h, _ in got["shop"]] == [
        "반려 · 모자",
        "반려 · 목",
        "반려 · 옷 · 다 자라면 입어요",
    ]
    assert sum(len(rows) for _, rows in got["shop"]) == 12
    assert [h for h, _ in got["ward"]] == ["모자", "목", "옷 · 다 자라면 입어요"]
    assert (got["dog"], got["see"]) == ("CBAAAAAAAAC:콩이", [1, 0])
    assert got["pt"] == "BCAAAAAAABA:나비"


def test_a_shut_pwear_gate_keeps_only_held_wear(gates: dict[str, Any]) -> None:
    """사는 자리만 빠진다 — 가진 방울 목걸이 · 스웨터는 가게 · 옷장에 남아 입어 보고 입힐 수 있다."""
    got = gates["pwear"]
    assert got["shop"] == [["반려 · 목", [BELL]], ["반려 · 옷 · 다 자라면 입어요", [KNIT]]]
    assert got["ward"] == [["목", [BELL]], ["옷 · 다 자라면 입어요", [KNIT]]]
    assert (got["dog"], got["see"]) == ("CBAAAAAAAAC:콩이", [1, 0])
    assert got["pt"] == "BCAAAAAAABA:나비"


def test_a_shut_grow_gate_shows_clothes_at_once(gates: dict[str, Any]) -> None:
    """자라기 문이 닫히면 새끼도 다 자란 모습으로 보내고 그리므로 「다 자라면 입어요」 가 없고 고른 옷이 바로 보인다."""
    got = gates["grow"]
    assert [h for h, _ in got["shop"]] == ["반려 · 모자", "반려 · 목", "반려 · 옷"]
    assert [h for h, _ in got["ward"]] == ["모자", "목", "옷"]
    assert (got["dog"], got["see"]) == ("ABAAAAAAAAC:콩이", [0, 2])
    assert got["pt"] == "BCAAAAAAABA:나비"
