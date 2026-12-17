# Purpose: 텃밭마을 가축을 들이고 거두고 파는 길(가게 「동물」 · 「목장」 창 · 출하 상자)을 사람이 쓰듯 눌러, 사기 → 시계 넘기기 → 모두 거두기 → 모두 팔기 · 마리 상한 · 돈 상한 · 모자란 돈 · 문을 본다.
# ruff: noqa: E501

"""가축을 들이는 길(`frontend/village/feats/ranch.js` 의 가게 「동물」 갈래 · 「목장」 창 · 출하 줄)을 본다.

- **가게 「동물」**: 닭 · 양 · 젖소 셋. 그 우리의 첫 마리면 집값(닭장 · 외양간)이 얹혀 보이고, 그 우리가 서면
  창고로 갈 꾸밈 수를 사기 앞에 보인다. 두 번 눌러 사고, 산 뒤에는 값 · 마리 수 · 단추가 새 판으로 다시 선다.
  상한이면 단추가 흐리게 「농장을 넓히면 더 키워요」(더 넓힐 단계가 있을 때) · 「다 찼어요」.
- **사기**: 새끼 한 마리가 들고 첫 동물이면 먹이 20끼가 함께 온다. 그 자리 꾸밈은 창고로 가고 우리가 곧바로
  선다(내 농장에 서 있으면 땅이 바로 바뀜). 사기 앞에 밀린 날을 먼저 세어 새 새끼가 밀린 날만큼 자라지 않는다.
- **「목장」 창**: 가진 돈 · 먹이 · 「모두 거두기」 · 「먹이 채우기」 · 종류마다 마리 수와 다음 일 · 「동물 더 들이기」.
  연 채 게임 날이 넘으면 닫았다 열지 않아도 새 날의 판으로 다시 선다.
- **출하 상자**: 달걀 · 양털 · 우유 줄이 작물과 함께 팔린다(가축을 들인 적 없으면 줄이 없다). 돈은 상한에서 잘린다.
- **문**(`rules/open.js` 의 `herd`): 닫으면 「동물」 갈래와 「동물 더 들이기」 만 빠지고, 이미 있는 가축은 거두고 판다.

폭 · 글 잘림 · 누르는 자리 · 진짜 시계는 저장소 밖 하네스(`herd_shop.py`)가 진짜 브라우저로 본다.
"""

from __future__ import annotations

import json
import re
import shutil
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_open import DOM_JS, GAME_DIR
from test_village_ranch import _play

# 가짜 DOM 위의 가게 · 목장 창 · 출하 상자. 시계는 못박고(하루의 30%) 손으로 민다
_FLOW = (
    DOM_JS
    + r"""
run(async () => {
  const g = await game(input.root), { S, UI, Shop, Draw } = g, out = {};
  const [R, H, Decor] = await Promise.all(['feats/ranch.js', 'rules/herd.js', 'rules/decor.js'].map((p) => import(input.root + p)));
  Shop.shopInit(); R.ranchInit();
  let T = Date.UTC(2026, 0, 1) + 20000 * H.DAY_MS + Math.round(0.3 * H.DAY_MS); Date.now = () => T;
  const goods = () => win.querySelectorAll('.good');
  const cell = (name) => goods().find((q) => q.childNodes[1].childNodes[0].textContent === name);
  const say = (name) => { const c = cell(name); if (!c) return null; const b = c.querySelector('button');
    return [c.childNodes[1].childNodes.filter((k) => k.tag === 'span').map((k) => k.textContent), b ? b.textContent + (b.disabled ? ' (흐림)' : '') : null]; };
  const press = (name) => { const b = cell(name).querySelector('button'); b.focus(); b.click(); };
  const tabs = () => [texts('.tabs button'), win.querySelectorAll('.tabs button').filter((b) => b.attrs['aria-pressed'] === 'true').map((b) => b.textContent)];
  const btns = () => win.querySelectorAll('button').filter((b) => !b.classList.contains('x') && !b.up.classList.contains('good') && !b.up.classList.contains('tabs')).map((b) => b.textContent + (b.disabled ? ' (흐림)' : ''));
  const ranch = () => Draw.ACT_KINDS.trough.open();
  const disk = () => g.disk(), copy = (o) => JSON.parse(JSON.stringify(o ?? null));

  // 1) 처음 — 「동물」 갈래 셋. 닭 우리 자리에 허수아비가 서 있다
  const deco = Decor.writeDeco({ tiles: [], items: [{ t: 'scarecrow', x: 14, y: 2, r: 0 }] });
  g.fresh({ coins: 3000, farm: { deco } }); UI.shop('herd');
  out.open = { title: texts('h2'), tabs: tabs(), cells: ['닭', '양', '젖소'].map(say), marks: texts('.mark'), herd: copy(S.save.herd) };

  // 2) 닭을 산다 — 첫 누름은 글만, 둘째 누름에 산다. 허수아비는 창고로, 먹이 20끼가 함께 온다
  press('닭'); const armed = [say('닭'), S.save.coins, copy(S.save.herd)]; press('닭');
  out.hen = { armed, after: say('닭'), sheep: say('양'), coins: S.save.coins, herd: copy(S.save.herd), inv: S.save.inv.scarecrow ?? 0, items: Decor.readDeco(S.save.farm.deco).items.length,
    disk: [disk().coins, copy(disk().herd), disk().inv.scarecrow ?? 0], mark: texts('.mark'), toasts: toasts(), focus: document.activeElement.textContent };
  press('닭'); press('닭'); out.hen2 = [say('닭'), S.save.coins, toasts().slice(-1)];
  press('젖소'); press('젖소'); out.cow = [say('젖소'), say('양'), S.save.coins, toasts().slice(-1), copy(S.save.herd.list)];
  pass(3100);

  // 3) 시계를 61날(실제 다섯 시간 남짓) 넘기고 「목장」 창 — 밀린 날을 세어 다 자라 지닌 것이 보인다
  UI.close(); T += 61 * H.DAY_MS; ranch();
  out.ranch = { title: texts('h2'), marks: texts('.mark'), btns: btns(), cells: ['닭', '양', '젖소'].map(say), bar: win.querySelector('.rn-bar') && win.querySelector('.rn-bar').childNodes[0].style.width, herd: copy(S.save.herd) };
  Draw.writeSave(); button(btns()[0]).click(); const dirty = S.dirty; Draw.writeSave();
  out.took = { btns: btns(), cells: ['닭', '젖소'].map(say), goods: copy(S.save.herd.goods), list: copy(S.save.herd.list), toasts: toasts().slice(-1), disk: [dirty, disk().herd.goods] };
  button(btns()[1]).click(); out.fed = [texts('.mark'), btns(), S.save.herd.feed, S.save.coins];

  // 4) 출하 상자 — 작물 셋 + 달걀 · 양털 · 우유, 한 번에 판다
  UI.close(); UI.bin(); const sell = () => win.querySelector('.sh-sell');
  out.bin = { rows: texts('.good b'), sell: sell().textContent }; Draw.writeSave(); sell().click(); const sold = S.dirty; Draw.writeSave();
  out.bin.after = [S.save.coins, S.save.crops, copy(S.save.herd.goods), sold, disk().coins, disk().herd.goods, sell().textContent, toasts().slice(-1)];

  // 5) 「동물 더 들이기」 — 가게가 「동물」 갈래로 열린다. 닭을 넷까지 채우면 단추가 흐려진다
  UI.close(); ranch(); button('동물 더 들이기').click();
  out.more = { title: texts('h2'), tabs: tabs()[1] };
  for (let i = 0; i < 4; i++) { press('닭'); press('닭'); pass(3100); }
  out.more.full = [say('닭'), S.save.herd.list.filter((a) => a[0] === 0).length, S.save.coins];

  // 6) 상한 — 2단계에 젖소 둘이면 더 넓힐 데가 없다
  g.fresh({ coins: 9000, farm: { z: 2 }, herd: { day: 1, feed: 0, list: [[2, 36, 0, 0], [2, 36, 0, 0]], goods: [0, 0, 0] } }); UI.shop('herd');
  out.top = ['닭', '양', '젖소'].map(say);

  // 7) 돈이 모자라면 단추가 꺼지고, 누르는 길로 불러도 안 산다
  g.fresh({ coins: 500 }); UI.shop('herd'); out.poor = [say('닭'), say('양'), R.buyAnimal(0), S.save.coins, copy(S.save.herd), toasts().slice(-1)];

  // 8) 돈 상한 — 999,990원에 양털 하나(90원)를 팔면 9원만 받고 양털은 비운다
  g.fresh({ coins: 999990, crops: [0, 0, 0], herd: { day: 1, feed: 0, list: [[1, 24, 0, 0]], goods: [0, 1, 0] } }); UI.bin();
  out.cap = { rows: texts('.good b'), sell: sell().textContent }; sell().click();
  out.cap.after = [S.save.coins, copy(S.save.herd.goods), S.floats.map((f) => f.text).slice(-1), toasts().slice(-1)];

  // 9) 가축을 들인 적 없으면 출하 상자에 작물 줄만
  g.fresh(); UI.bin(); out.bare = texts('.good b');
  return out;
});
"""
)


@pytest.fixture(scope="module")
def flow() -> dict[str, Any]:
    got = run_js_json(
        _FLOW,
        what="village herd shop",
        stdin=json.dumps({"root": GAME_DIR.as_uri() + "/"}),
        timeout=120,
    )
    assert isinstance(got, dict)
    return got


def test_the_animal_shelf_shows_three_with_the_pen_on_the_first(flow: dict[str, Any]) -> None:
    """「동물」 갈래는 가게 갈래 넷 뒤에 서고, 닭 · 양 · 젖소의 첫 마리 값에 집값이 얹혀 보인다. 닭 우리가 서면 창고로 갈
    꾸밈(허수아비)을 닭 칸에만 보인다."""
    got = flow["open"]
    assert got["title"] == ["가게"]
    assert got["tabs"] == [["씨앗", "집 가구", "농장 꾸밈", "꾸밈", "넓히기", "동물"], ["동물"]]
    assert got["marks"] == ["가진 돈 3,000원"]
    assert got["cells"] == [
        [
            [
                "600원 · 닭장 200원 함께",
                "두 시간에 달걀 하나 · 하나 25원",
                "0 / 4마리",
                "그 자리 꾸밈 1개는 창고로 가요",
            ],
            "사기",
        ],
        [["1,100원 · 외양간 400원 함께", "네 시간에 양털 하나 · 하나 90원", "0 / 2마리"], "사기"],
        [["1,400원 · 외양간 400원 함께", "두 시간에 우유 하나 · 하나 60원", "0 / 1마리"], "사기"],
    ]
    assert got["herd"] is None


def test_buying_brings_a_baby_with_feed_and_moves_the_decor_away(flow: dict[str, Any]) -> None:
    """두 번 눌러 사면 병아리 하나 · 먹이 20끼가 들고, 닭 우리 자리의 허수아비는 창고로 간다. 저장에 바로 적힌다.
    둘째 닭부터는 닭장 값이 없고, 첫 외양간 동물(젖소)을 사면 양 값에서도 외양간 값이 빠진다."""
    got = flow["hen"]
    assert got["armed"] == [
        [
            [
                "600원 · 닭장 200원 함께",
                "두 시간에 달걀 하나 · 하나 25원",
                "0 / 4마리",
                "그 자리 꾸밈 1개는 창고로 가요",
            ],
            "한 번 더 누르기",
        ],
        3000,
        None,
    ]
    assert got["after"] == [["400원", "두 시간에 달걀 하나 · 하나 25원", "1 / 4마리"], "사기"]
    assert got["sheep"][0][0] == "1,100원 · 외양간 400원 함께"
    assert got["coins"] == 2400
    assert (
        got["herd"]["feed"] == 20
        and got["herd"]["list"] == [[0, 0, 0, 0]]
        and got["herd"]["goods"] == [0, 0, 0]
    )
    assert (got["inv"], got["items"]) == (1, 0)
    assert got["disk"] == [2400, got["herd"], 1]
    assert got["mark"] == ["가진 돈 2,400원"]
    assert got["toasts"] == ["농장 북쪽에 닭장이 섰어요"]
    assert got["focus"] == "사기"
    assert flow["hen2"] == [
        [["400원", "두 시간에 달걀 하나 · 하나 25원", "2 / 4마리"], "사기"],
        2000,
        ["병아리가 왔어요"],
    ]
    cow, sheep, coins, told, rows = flow["cow"]
    assert cow == [
        ["1,000원", "두 시간에 우유 하나 · 하나 60원", "1 / 1마리"],
        "농장을 넓히면 더 키워요 (흐림)",
    ]
    assert sheep == [["700원", "네 시간에 양털 하나 · 하나 90원", "0 / 2마리"], "사기 (흐림)"], (
        "600원으로는 700원짜리 양을 못 산다"
    )
    assert (coins, told) == (600, ["농장 북쪽에 외양간이 섰어요"])
    assert rows == [[0, 0, 0, 0], [0, 0, 0, 0], [2, 0, 0, 0]]


def test_the_ranch_window_after_the_clock_moves_on(flow: dict[str, Any]) -> None:
    """61날 뒤 — 병아리 둘은 다 자라 달걀을 둘씩(지니는 수만큼), 송아지는 다 자라 우유 하나를 지녔다. 먹이는 닭이
    두 번씩 · 젖소가 두 번 먹어 12끼 남았다."""
    got = flow["ranch"]
    assert got["title"] == ["목장"]
    assert got["marks"] == ["가진 돈 600원", "먹이 12 / 60끼"]
    assert got["bar"] == "20%"
    assert got["btns"] == ["모두 거두기 · 5개", "먹이 채우기 · 48끼 192원", "동물 더 들이기"]
    assert got["cells"] == [
        [["2 / 4마리", "달걀 4개 있어요"], None],
        None,
        [["1 / 1마리", "우유 1개 있어요"], None],
    ]
    assert got["herd"]["list"] == [[0, 12, 0, 2], [0, 12, 0, 2], [2, 36, 23, 1]]


def test_take_all_then_feed(flow: dict[str, Any]) -> None:
    """「모두 거두기」 는 지닌 것을 모두 거둬 생산품 칸에 쌓고 저장할 것으로 표시한다. 그 뒤 칸마다 다음 일이 언제쯤인지 보인다.
    「먹이 채우기」 는 빈 끼만큼 한 끼 4원."""
    got = flow["took"]
    assert got["btns"] == ["거둘 것이 없어요 (흐림)", "먹이 채우기 · 48끼 192원", "동물 더 들이기"]
    assert got["cells"] == [
        [["2 / 4마리", "다음 달걀 · 두 시간쯤 뒤"], None],
        [["1 / 1마리", "다음 우유 · 두 시간쯤 뒤"], None],
    ]
    assert got["goods"] == [4, 0, 1] and got["disk"] == [True, [4, 0, 1]]
    assert got["list"] == [[0, 12, 0, 0], [0, 12, 0, 0], [2, 36, 23, 0]]
    assert got["toasts"] == ["달걀 4개 · 우유 1개 거뒀어요"]
    marks, btns, feed, coins = flow["fed"]
    assert marks == ["가진 돈 408원", "먹이 60 / 60끼"]
    assert btns[1] == "먹이통이 가득 찼어요 (흐림)"
    assert (feed, coins) == (60, 408)


def test_the_bin_sells_goods_with_the_crops(flow: dict[str, Any]) -> None:
    """출하 상자에 달걀 · 양털 · 우유 줄이 더해지고 「모두 팔기」 가 작물과 함께 판다(작물 360원 + 달걀 넷 100원 + 우유 60원).
    판 것은 저장할 것으로 표시된다(다음 저장에 생산품 0 · 돈이 적힌다)."""
    got = flow["bin"]
    assert got["rows"] == ["무 4개", "딸기 0개", "해바라기 2개", "달걀 4개", "양털 0개", "우유 1개"]
    assert got["sell"] == "모두 팔기 · 520원"
    coins, crops, goods, dirty, disk_coins, disk_goods, sell, told = got["after"]
    assert (coins, crops, goods, dirty) == (928, [0, 0, 0], [0, 0, 0], True)
    assert (disk_coins, disk_goods) == (928, [0, 0, 0])
    assert (sell, told) == ("팔 것이 없어요", ["520원 벌었어요"])
    assert flow["bare"] == ["무 4개", "딸기 0개", "해바라기 2개"]


def test_more_animals_opens_the_shelf_and_stops_at_the_cap(flow: dict[str, Any]) -> None:
    """「목장」 창의 「동물 더 들이기」 는 가게를 「동물」 갈래로 연다. 0단계 닭은 넷까지 — 다섯째부터 단추가 흐리다."""
    got = flow["more"]
    assert got["title"] == ["가게"] and got["tabs"] == ["동물"]
    cell, hens, coins = got["full"]
    assert cell == [
        ["400원", "두 시간에 달걀 하나 · 하나 25원", "4 / 4마리"],
        "농장을 넓히면 더 키워요 (흐림)",
    ]
    assert (hens, coins) == (4, 128)
    assert flow["top"][2] == [
        ["1,000원", "두 시간에 우유 하나 · 하나 60원", "2 / 2마리"],
        "다 찼어요 (흐림)",
    ]
    assert flow["top"][0][1] == "사기"


def test_short_money_buys_nothing(flow: dict[str, Any]) -> None:
    hen, sheep, bought, coins, herd, told = flow["poor"]
    assert hen == [
        ["600원 · 닭장 200원 함께", "두 시간에 달걀 하나 · 하나 25원", "0 / 4마리"],
        "사기 (흐림)",
    ]
    assert sheep[1] == "사기 (흐림)"
    assert (bought, coins, herd, told) == (False, 500, None, ["돈이 모자라요"])


def test_selling_stops_at_the_coin_limit(flow: dict[str, Any]) -> None:
    got = flow["cap"]
    assert got["rows"] == ["무 0개", "딸기 0개", "해바라기 0개", "달걀 0개", "양털 1개", "우유 0개"]
    assert got["sell"] == "모두 팔기 · 90원"
    assert got["after"] == [999999, [0, 0, 0], ["+9원"], ["9원 벌었어요"]]


# ---- 내 농장에 선 채 사기 — 우리가 곧바로 서고 그 자리 꾸밈은 창고로 ----------------------------------


def test_buying_on_my_farm_raises_the_pen_at_once() -> None:
    """내 농장(0단계)에 선 채 「동물」 의 사기 길로 닭을 들이면 닭 우리가 곧바로 서고(울타리가 막음), 우리 자리의 허수아비는
    창고로 가며, 이웃에게 가는 hd 가 병아리 하나다. 마을에 있는 동안 산 젖소의 외양간은 농장에 들어설 때 선다."""
    got = _play(
        r"""
  const { decor: Dc } = g;
  home(0, null, { coins: 3000 });
  S.save.farm.deco = Dc.writeDeco({ tiles: [], items: [{ t: 'scarecrow', x: 14, y: 2, r: 0 }] }); Dr.encSave(); St.tellAll('taken'); Sc.refarm();
  out.before = [over().open, blocked(11, 2), blocked(14, 2), S.save.inv.scarecrow ?? 0];
  out.bought = R.buyAnimal(0);
  out.after = [over().open, blocked(11, 2), blocked(14, 2), S.save.inv.scarecrow ?? 0, Dc.readDeco(S.save.farm.deco).items.length, S.save.herd.feed, g.tick().hd, S.hand];
  Sc.enter('v', 20, 14, 1); out.cow = R.buyAnimal(2); out.village = [S.scene === SC.v, S.save.herd.list.length, g.tick().hd];
  Sc.enter('f:me', 1, 10, 3); g.stand(20, 6); out.back = [over().open, blocked(18, 1)];
  return out;
""",
        "농장에서 사기",
    )
    assert got["before"] == [{"hen": False, "big": False}, False, True, 0]
    assert got["bought"] is True
    assert got["after"] == [{"hen": True, "big": False}, True, False, 1, 0, 20, "A", True]
    assert got["cow"] is True
    assert got["village"] == [True, 2, "AC"]
    assert got["back"] == [{"hen": True, "big": True}, True]


def test_days_are_counted_before_a_baby_comes() -> None:
    """하루 밀린 판에서 사면, 밀린 날을 먼저 세어 있던 병아리만 자라고 새로 온 병아리는 0일에서 시작한다."""
    got = _play(
        r"""
  home(0, [[0, 11, 0, 0]], { coins: 3000 }); S.save.herd.day -= 1;
  out.bought = R.buyAnimal(0); out.list = S.save.herd.list; out.day = S.save.herd.day === g.base.dayNow();
  return out;
""",
        "사기 앞 날 세기",
    )
    assert got == {"bought": True, "list": [[0, 12, 0, 0], [0, 0, 0, 0]], "day": True}


# ---- 연 채 날이 넘음 — 「목장」 창이 새 날의 판으로 다시 선다 ------------------------------------------

_OPEN_DAY = (
    DOM_JS
    + r"""
run(async () => {
  const g = await game(input.root), { S, UI, Shop, Draw } = g, out = {};
  const [R, H, B] = await Promise.all(['feats/ranch.js', 'rules/herd.js', 'base.js'].map((p) => import(input.root + p)));
  Shop.shopInit(); R.ranchInit();
  let T = Date.UTC(2026, 0, 1) + 20000 * H.DAY_MS + Math.round(0.9 * H.DAY_MS); Date.now = () => T;
  // 다 자란 닭 둘 — 달걀까지 하루 남음
  g.fresh({ coins: 3000, herd: { day: B.dayNow(), feed: 30, list: [[0, 12, 1, 0], [0, 12, 1, 0]], goods: [0, 0, 0] } });
  Draw.checkDay();
  const look = () => ({ title: texts('h2'), marks: texts('.mark'),
    btns: win.querySelectorAll('button').filter((b) => !b.classList.contains('x') && !b.classList.contains('rn-more')).map((b) => b.textContent + (b.disabled ? ' (흐림)' : '')),
    lines: win.querySelectorAll('.good span').map((s) => s.textContent) });
  Draw.ACT_KINDS.trough.open(); out.before = look();
  // 창을 연 채 게임 날이 넘어간다 — 느린 돌림의 날 셈(checkDay)이 부품에 날을 알린다
  T += H.DAY_MS; Draw.checkDay(); out.after = [look(), JSON.parse(JSON.stringify(S.save.herd.list))];
  // 다시 그린 창의 단추로 거둔다
  const reap = win.querySelectorAll('button').find((b) => b.textContent.startsWith('모두 거두기')); if (reap) reap.click(); out.took = [look(), S.save.herd.goods];
  // 닫은 뒤 · 다른 창이 선 뒤에 날이 넘어도 그 창을 건드리지 않는다
  UI.close(); UI.bin(); const bin = texts('.good b'); T += H.DAY_MS; Draw.checkDay();
  out.bin = [texts('h2'), texts('.good b').length === bin.length, texts('.rn-acts').length];
  return out;
});
"""
)


def test_an_open_ranch_window_follows_the_new_day() -> None:
    """「목장」 창을 연 채 게임 날이 넘어 닭이 달걀을 지니면, 창이 닫았다 다시 열지 않아도 「모두 거두기 · 2개」 와 「달걀 2개 있어요」
    로 다시 서고 그 단추로 거둔다. 창을 닫거나 다른 창이 선 뒤에는 날이 넘어도 그 창을 건드리지 않는다."""
    got = run_js_json(
        _OPEN_DAY,
        what="village ranch new day",
        stdin=json.dumps({"root": GAME_DIR.as_uri() + "/"}),
        timeout=120,
    )
    before = got["before"]
    assert before["title"] == ["목장"]
    assert before["btns"][0] == "거둘 것이 없어요 (흐림)"
    assert before["lines"][:2] == ["2 / 4마리", "다음 달걀 · 곧"]
    after, rows = got["after"]
    assert rows == [[0, 12, 0, 1], [0, 12, 0, 1]]
    assert after["btns"][0] == "모두 거두기 · 2개"
    assert after["lines"][:2] == ["2 / 4마리", "달걀 2개 있어요"]
    took, goods = got["took"]
    assert goods == [2, 0, 0] and took["btns"][0] == "거둘 것이 없어요 (흐림)"
    assert got["bin"] == [["출하 상자"], True, 0]


# ---- 문 — herd 를 닫은 사본 --------------------------------------------------------------------------

_SHUT = (
    DOM_JS
    + r"""
run(async () => {
  const g = await game(input.root), { S, UI, Shop, Draw } = g, out = {};
  const R = await import(input.root + 'feats/ranch.js');
  Shop.shopInit(); R.ranchInit();
  g.fresh({ coins: 3000, crops: [0, 0, 0], herd: { day: 1, feed: 30, list: [[0, 12, 0, 2]], goods: [0, 0, 0] } });
  UI.shop(); out.tabs = texts('.tabs button'); UI.shop('herd'); out.named = texts('h3').concat(texts('.good b'));
  out.buy = [R.buyAnimal(1), S.save.coins, S.save.herd.list.length];
  Draw.ACT_KINDS.trough.open(); out.btns = win.querySelectorAll('button').filter((b) => !b.classList.contains('x')).map((b) => b.textContent);
  win.querySelectorAll('button').find((b) => b.textContent.startsWith('모두 거두기')).click(); out.goods = S.save.herd.goods;
  UI.bin(); out.rows = texts('.good b');
  return out;
});
"""
)


@pytest.mark.parametrize("gate", ["", "herd"])
def test_a_shut_herd_gate_drops_only_the_buying(tmp_path: Any, gate: str) -> None:
    """`herd` 문을 닫으면 「동물」 갈래와 「동물 더 들이기」 만 빠지고 사기 길이 안 산다. 이미 있는 닭은 거두고 출하 상자에서 판다."""
    root = GAME_DIR
    if gate:
        root = tmp_path / "game"
        shutil.copytree(GAME_DIR, root)
        source = (root / "rules" / "open.js").read_text(encoding="utf-8")
        shut, count = re.subn(r"\bherd: 1\b", "herd: 0", source)
        assert count == 1
        (root / "rules" / "open.js").write_text(shut, encoding="utf-8")
    got = run_js_json(
        _SHUT,
        what="village herd gate",
        stdin=json.dumps({"root": root.as_uri() + "/"}),
        timeout=120,
    )
    own = ["씨앗", "집 가구", "농장 꾸밈", "꾸밈", "넓히기"]
    if gate:
        assert got["tabs"] == own
        assert got["named"] == ["무 씨앗", "딸기 씨앗", "해바라기 씨앗"], (
            "닫힌 갈래 이름으로 열면 첫 갈래"
        )
        assert got["buy"] == [False, 3000, 1]
        assert not [b for b in got["btns"] if b == "동물 더 들이기"]
    else:
        assert got["tabs"] == [*own, "동물"]
        assert got["buy"] == [True, 1900, 2]
        assert "동물 더 들이기" in got["btns"]
    assert got["goods"] == [2, 0, 0]
    assert got["rows"][3:] == ["달걀 2개", "양털 0개", "우유 0개"]
