# Purpose: 텃밭마을 가게 갈래 넷(씨앗 · 집 가구 · 농장 꾸밈 · 꾸밈)을 가짜 DOM 위에서 써 보고 사기 · 두 번 누르기 · 가진 수 · 모자람 · 밀린 창 · 다른 판 · 상한 · 새로 고쳐도 남음을 본다.
# ruff: noqa: E501

"""가게(`frontend/village/feats/shop.js`)는 제 갈래 넷을 세운다. 갈래를 더하는 자리 · `buy` · `twice`
자체는 `test_village_open.py` 가, 갈래가 없을 때의 창 글은 `test_village_windows.py` 가 보고 여기서는
**실제 갈래 넷**을 사람이 쓰듯 누른다.

- 씨앗은 첫 갈래이고 한 번 눌러 산다.
- 값이 `TWICE_AT`(200원)부터는 두 번 눌러야 사고, 빨리 세 번 눌러도 하나만 산다.
- 가진 수(「창고 n · 집에 n」 · 「창고 n칸 · 농장에 n칸」)는 산 그 자리에서 고쳐지고 초점은 누른 단추에 남는다.
- 모자란 돈 · 밀린 창 · 그사이 들어온 다른 창의 판에서는 물건도 돈도 그대로다.
- 산 것은 바로 적혀 새로 열어도(저장을 다시 읽고 붙였다 나눠도) 남는다.
- 처음부터 농장에 서 있던 물건(`FDECO` 의 `start` 줄)과 값 0 인 줄은 팔지 않는다.
- 「꾸밈」 은 옷장의 미리보기 하나를 쓰고, 산 뒤에도 미리보기 · 입어 보던 것이 그대로다.
- 갈래를 바꾸면 앞 갈래의 단추는 하나도 남지 않는다.

폭 · 글 잘림 · 누르는 자리는 저장소 밖 하네스(`shop_tabs.py`)가 진짜 브라우저로 본다.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_open import DOM_JS, GAME_DIR

OWN = ["씨앗", "집 가구", "농장 꾸밈", "꾸밈"]
KINDS: list[list[Any]] = [
    ["침실", 6],
    ["거실", 9],
    ["부엌", 5],
    ["벽에 거는 것", 6],
    ["깔개", 5],
    ["불 켜는 것", 5],
]
FARM: list[list[Any]] = [["놓는 것", 12], ["까는 것", 6], ["두르는 것", 3]]

_SHOP = (
    DOM_JS
    + r"""
run(async () => {
  const g = await game(input.root), { S, UI, Shop } = g, out = {};
  const [Wide, Decor, Base] = await Promise.all(['rules/wide.js', 'rules/decor.js', 'base.js'].map((p) => import(input.root + p)));
  Shop.shopInit();
  const goods = () => win.querySelectorAll('.good');
  const cell = (name) => goods().find((q) => q.childNodes[1].childNodes[0].textContent === name);
  const say = (name) => { const c = cell(name); if (!c) return null; const b = c.querySelector('button');
    return [c.childNodes[1].childNodes.filter((k) => k.tag === 'span').map((k) => k.textContent.replace(/ /g, ' ')), b.textContent, b.disabled]; };
  const press = (name) => { const b = cell(name).querySelector('button'); b.focus(); b.click(); return document.activeElement === b; };
  const buys = () => win.querySelectorAll('button').filter((b) => ['사기', '한 번 더 누르기'].includes(b.textContent)).length;
  const groups = () => { const box = win.querySelector('.sh-box').childNodes, out = [];
    for (let i = 0; i < box.length; i++) if (box[i].tag === 'h3') out.push([box[i].textContent, box[i + 1].childNodes.length]); return out; };
  const prices = () => goods().map((q) => q.childNodes[1].childNodes[1].textContent);
  const tabs = () => [texts('.tabs button'), win.querySelectorAll('.tabs button').map((b) => b.attrs['aria-pressed'])];

  // 처음 열면 — 창 이름 · 갈래 넷 · 첫 갈래 씨앗
  out.TWICE_AT = Shop.TWICE_AT;
  g.fresh(); UI.shop();
  out.open = { title: texts('h2'), tabs: tabs(), heads: texts('h3'), seeds: ['무 씨앗', '딸기 씨앗', '해바라기 씨앗'].map(say), buys: buys() };

  // 씨앗 — 한 번 누르면 산다. 가진 수는 그 자리에서, 초점은 그 단추에
  const kept = press('무 씨앗');
  out.seed = { kept, cell: say('무 씨앗'), seeds: S.save.seeds, disk: [g.disk().coins, g.disk().seeds], mark: texts('.mark'), toasts: toasts(),
    bar: document.querySelector('#hotbar').childNodes.map((b) => b.attrs['aria-label']).filter((t) => t.includes('씨앗')) };

  // 집 가구 — 묶음 여섯, 한 번 · 두 번 누르기의 문턱
  button('집 가구').click();
  out.furn = { tabs: tabs()[1], groups: groups(), heads: texts('h3'), n: goods().length, buys: buys(), bed: say('침대'), chair: say('의자'), zero: prices().filter((t) => t.startsWith('0원')) };
  press('의자'); out.furn.cheap = [say('의자'), g.disk().inv.chair];
  press('촛대'); out.furn.under = [say('촛대'), g.disk().inv.candles ?? 0];
  press('종이 등'); const armed = [say('종이 등'), g.disk().inv.paper_lamp ?? 0, g.disk().coins];
  press('종이 등'); const got = [say('종이 등'), g.disk().inv.paper_lamp ?? 0, g.disk().coins], told = toasts();
  press('종이 등'); const third = [say('종이 등'), g.disk().inv.paper_lamp ?? 0];
  pass(3100); out.furn.twice = { armed, got, third, after: say('종이 등'), toasts: told };

  // 갈래를 바꾸면 앞 갈래 단추는 하나도 안 남는다
  button('씨앗').click(); out.swap = [buys(), goods().length, texts('h3')];

  // 모자람 — 꺼진 단추 · 돈이 닿는 데까지 사면 그 자리에서 꺼짐 · 그사이 돈이 줄었으면 알림만
  g.fresh({ coins: 100 }); UI.shop('furn');
  out.poor = { fire: say('벽난로'), chair: say('의자') };
  for (let i = 0; i < 5; i++) press('의자');
  out.poor.after = [say('의자'), say('곰 인형'), g.disk().coins, g.disk().inv.chair, texts('.mark')];
  g.fresh({ coins: 1000 }); UI.shop('furn'); document.querySelector('#toasts').textContent = ''; S.save.coins = 10; press('의자');
  out.poor.late = [S.save.coins, S.save.inv.chair, toasts()];

  // 밀린 창 — 사지 않고 저장도 그대로
  g.fresh(); UI.shop(); g.status = 'moved'; press('무 씨앗');
  out.moved = [say('무 씨앗'), S.save.seeds, g.disk().coins, toasts()]; g.status = 'live';

  // 다른 창의 판이 그사이 들어옴 — 그 판이 이기고 창은 닫힌다
  g.fresh(); UI.shop('furn'); shelf.set(g.at, g.Save.saveText({ ...S.save, coins: 77 }, S.saveGen + 1)); press('의자');
  out.other = [UI.modalOpen(), S.save.coins, S.save.inv.chair, toasts()];

  // 농장 꾸밈 — 놓인 것을 세고, 칸 꾸밈은 열 칸 묶음 · 물건은 하나씩
  const deco = Decor.writeDeco({ tiles: [[1, 0, 0], [1, 1, 0], [6, 3, 3]], items: [{ t: 'well', x: 5, y: 5, r: 0 }] });
  g.fresh({ farm: { deco }, coins: 5000 }); UI.shop('farm');
  out.farm = { groups: groups(), heads: texts('h3'), n: goods().length, stone: say('돌길'), fence: say('나무 울타리'), well: say('우물'), zero: prices().filter((t) => t.startsWith('0원')) };
  press('돌길'); press('우물'); press('우물');
  out.farm.bought = [say('돌길'), say('우물'), g.disk().tiles, g.disk().inv.well, g.disk().coins, toasts()];

  // 새로 열어도 남는다 — 저장을 다시 읽고(openSave) 붙였다 나눠 다시 읽어도
  { const back = g.Save.openSave((k) => shelf.get(k) ?? null, KEY), joined = Wide.joinSave(back.save, Base.dayNow());
    const again = g.Save.fixSave(JSON.parse(JSON.stringify(Wide.splitSave(joined))));
    out.reload = [back.from, joined.tiles, joined.inv.well, again.tiles, again.inv.well, again.coins];
    S.save = joined; UI.shop('farm'); out.reload.push(say('돌길')[0], say('우물')[0]); }

  // 꾸밈 — 미리보기 하나, 입어 보던 것은 산 뒤에도 그대로, 산 것은 다시 못 삼
  g.fresh({ coins: 1000 }); UI.close(); const t0 = beats.size; UI.shop('wear');
  { const list = win.querySelector('.wd-av'), pv = win.querySelector('.wd-view'), wcell = (name) => goods().find((q) => q.childNodes[1].childNodes[0].textContent === name);
    const btns = (name) => wcell(name).querySelectorAll('button').map((b) => b.textContent);
    wcell('꽃핀').querySelectorAll('button')[0].click();
    const buy = wcell('리본').querySelectorAll('button')[1]; buy.focus(); buy.click(); const mid = buy.textContent; buy.click();
    out.wear = { av: !!list, timers: beats.size - t0, mid, ribbon: btns('리본'), pin: btns('꽃핀'), same: win.querySelector('.wd-view') === pv, views: win.querySelectorAll('.wd-view').length,
      own: S.save.own, coins: g.disk().coins, mark: texts('.mark'), toasts: toasts(), focus: document.activeElement.textContent, open: UI.modalOpen() }; }

  // 출하 상자 — 상한
  g.fresh({ coins: 999999 }); UI.bin(); { const b = win.querySelector('.sh-sell'); out.bin = [b.textContent, b.disabled, texts('.mark')]; }
  return out;
});
"""
)

_START = (
    DOM_JS
    + r"""
run(async () => {
  const g = await game(input.root); g.Shop.shopInit(); g.UI.shop('farm');
  return texts('.good b');
});
"""
)


@pytest.fixture(scope="module")
def shop() -> dict[str, Any]:
    got = run_js_json(
        _SHOP, what="village shop", stdin=json.dumps({"root": GAME_DIR.as_uri() + "/"}), timeout=120
    )
    assert isinstance(got, dict)
    return got


def test_the_shop_opens_on_seeds(shop: dict[str, Any]) -> None:
    got = shop["open"]
    assert got["title"] == ["가게"]
    assert got["tabs"] == [OWN, ["true", "false", "false", "false"]]
    assert got["heads"] == []
    assert got["seeds"] == [
        [["10원 · 3일 · 팔면 35원", "가진 것 5개"], "사기", False],
        [["20원 · 4일 · 팔면 60원 · 다시 열림", "가진 것 3개"], "사기", False],
        [["30원 · 5일 · 팔면 110원", "가진 것 2개"], "사기", False],
    ]
    assert got["buys"] == 3


def test_a_seed_takes_one_press(shop: dict[str, Any]) -> None:
    """씨앗은 한 번 눌러 사고, 도구 띠의 수도 그 자리에서 바뀐다."""
    got = shop["seed"]
    assert got["kept"] is True
    assert got["cell"] == [["10원 · 3일 · 팔면 35원", "가진 것 6개"], "사기", False]
    assert got["seeds"] == [6, 3, 2]
    assert got["disk"] == [890, [6, 3, 2]]
    assert got["mark"] == ["가진 돈 890원"]
    assert got["toasts"] == []
    assert got["bar"] == ["무 씨앗 6개", "딸기 씨앗 3개", "해바라기 씨앗 2개"]


def test_house_goods_stand_in_their_six_groups(shop: dict[str, Any]) -> None:
    got = shop["furn"]
    assert got["tabs"] == ["false", "true", "false", "false"]
    assert got["groups"] == KINDS
    assert got["n"] == got["buys"] == sum(n for _, n in KINDS)
    assert got["bed"] == [["120원 · 2×2칸", "창고 0 · 집에 1"], "사기", False]
    assert got["chair"] == [["25원 · 1×1칸", "창고 1 · 집에 0"], "사기", False]
    assert got["zero"] == []


def test_dear_goods_take_two_presses(shop: dict[str, Any]) -> None:
    """200원 아래는 한 번, 200원부터는 두 번. 빨리 세 번 눌러도 하나만 산다."""
    assert shop["TWICE_AT"] == 200
    got = shop["furn"]
    assert got["cheap"] == [[["25원 · 1×1칸", "창고 2 · 집에 0"], "사기", False], 2]
    assert got["under"] == [[["150원 · 1×1칸", "창고 1 · 집에 0"], "사기", False], 1]
    twice = got["twice"]
    assert twice["armed"] == [
        [["200원 · 1×1칸", "창고 0 · 집에 0"], "한 번 더 누르기", False],
        0,
        715,
    ]
    assert twice["got"] == [[["200원 · 1×1칸", "창고 1 · 집에 0"], "사기", False], 1, 515]
    assert twice["third"] == [[["200원 · 1×1칸", "창고 1 · 집에 0"], "한 번 더 누르기", False], 1]
    assert twice["after"][1] == "사기"
    assert twice["toasts"][-1] == "종이 등 샀어요 — 집 창고에 들어갔어요"


def test_a_new_tab_leaves_no_old_button(shop: dict[str, Any]) -> None:
    assert shop["swap"] == [3, 3, []]


def test_short_money_buys_nothing(shop: dict[str, Any]) -> None:
    got = shop["poor"]
    assert got["fire"] == [["1,500원 · 2×1칸", "창고 0 · 집에 0"], "사기", True]
    assert got["chair"][2] is False
    # 25원짜리 넷으로 돈이 0 — 그 자리에서 모든 단추가 꺼지고 다섯째 누름은 아무것도 안 한다
    assert got["after"] == [
        [["25원 · 1×1칸", "창고 5 · 집에 0"], "사기", True],
        [["20원 · 1×1칸", "창고 0 · 집에 0"], "사기", True],
        0,
        5,
        ["가진 돈 0원"],
    ]
    # 창을 연 뒤 다른 데서 돈이 줄었으면 — 알림만, 물건도 돈도 그대로
    assert got["late"] == [10, 1, ["돈이 모자라요"]]


def test_a_moved_window_buys_nothing(shop: dict[str, Any]) -> None:
    assert shop["moved"] == [
        [["10원 · 3일 · 팔면 35원", "가진 것 5개"], "사기", False],
        [5, 3, 2],
        900,
        [],
    ]


def test_a_newer_save_wins_over_the_press(shop: dict[str, Any]) -> None:
    # 샀다는 알림 없이 들어온 판을 알리는 한 줄만
    assert shop["other"] == [False, 77, 1, ["다른 창에서 바뀐 것을 불러왔어요"]]


def test_farm_goods_count_what_is_laid(shop: dict[str, Any]) -> None:
    got = shop["farm"]
    assert got["groups"] == FARM
    assert got["n"] == sum(n for _, n in FARM)
    assert got["stone"] == [["50원 · 10칸", "창고 0칸 · 농장에 2칸"], "사기", False]
    assert got["fence"] == [["60원 · 10칸", "창고 0칸 · 농장에 1칸"], "사기", False]
    assert got["well"] == [["900원 · 2×2칸", "창고 0 · 농장에 1"], "사기", False]
    assert got["zero"] == []
    stone, well, tiles, inv_well, coins, toasts = got["bought"]
    assert stone == [["50원 · 10칸", "창고 10칸 · 농장에 2칸"], "사기", False]
    assert well == [["900원 · 2×2칸", "창고 1 · 농장에 1"], "사기", False]
    assert (tiles, inv_well, coins) == ({"stone": 10}, 1, 4050)
    assert toasts == [
        "돌길 10칸 샀어요 — 농장 창고에 들어갔어요",
        "우물 샀어요 — 농장 창고에 들어갔어요",
    ]


def test_bought_things_stay_after_a_reload(shop: dict[str, Any]) -> None:
    got = shop["reload"]
    assert got[0] == "v2"
    assert got[1:6] == [{"stone": 10}, 1, {"stone": 10}, 1, 4050]
    assert got[6:] == [
        ["50원 · 10칸", "창고 10칸 · 농장에 2칸"],
        ["900원 · 2×2칸", "창고 1 · 농장에 1"],
    ]


def test_looks_keep_one_preview_and_the_tried_wear(shop: dict[str, Any]) -> None:
    got = shop["wear"]
    assert (got["av"], got["timers"], got["same"], got["views"], got["open"]) == (
        True,
        1,
        True,
        1,
        True,
    )
    assert got["mid"] == "한 번 더 누르기"
    # 산 리본은 사기 단추가 없어 다시 못 사고, 입어 보던 꽃핀은 그대로 「벗기」
    assert got["ribbon"] == ["입어 보기"]
    assert got["pin"] == ["벗기", "사기"]
    assert (got["own"], got["coins"], got["mark"]) == (["hat_ribbon"], 700, ["가진 돈 700원"])
    assert got["toasts"] == ["리본 샀어요"]


def test_the_bin_stops_at_the_cap(shop: dict[str, Any]) -> None:
    assert shop["bin"] == ["돈이 가득 찼어요", True, ["가진 돈 999,999원"]]


def test_farm_pieces_that_stood_from_the_start_are_not_sold(tmp_path: Path) -> None:
    """`FDECO` 끝에 처음부터 서 있던 물건(start · 값 0)이 더해져도 가게에는 안 나온다."""
    root = tmp_path / "village"
    shutil.copytree(GAME_DIR, root)
    decor = root / "rules" / "decor.js"
    extra = "  { id: 'farm_lamp', n: '농장 등', w: 1, h: 1, up: 30, price: 0, layer: 'solid', start: 1 },\n  { id: 'farm_bush', n: '덤불', w: 1, h: 1, up: 4, price: 0, layer: 'solid', start: 1 },\n];\nexport const FDECO_BY"
    text, count = re.subn(
        r"\n\];\nexport const FDECO_BY", "\n" + extra, decor.read_text(encoding="utf-8")
    )
    assert count == 1
    decor.write_text(text, encoding="utf-8")
    got = run_js_json(
        _START, what="village shop start rows", stdin=json.dumps({"root": root.as_uri() + "/"})
    )
    assert isinstance(got, list)
    assert "농장 등" not in got and "덤불" not in got
    assert len(got) == sum(n for _, n in FARM)
