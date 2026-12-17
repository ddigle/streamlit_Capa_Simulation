# Purpose: 텃밭마을 옷장 「반려」 갈래의 데려오기 · 이름 · 생김새 · 숨기기 · 밥 · 다 자라게 단추와 그 문을 지킨다.
# ruff: noqa: E501

"""「내 모습」 창의 여섯째 갈래 「반려」(`frontend/village/feats/wardrobe.js`)를 `test_village_open.py` 의
작은 가짜 DOM 위에서 실제로 눌러 본다. 동물 이음(`feats/pet.js`)도 함께 걸어 보내는 칸(pt · pa)을 받는다.

- **안 데려오면 그대로**: 갈래를 열고 종류를 고르고 이름을 적고 닫아도 저장 글과 보내는 칸이 한 글자도
  안 바뀐다. 고르는 동안 미리보기는 늘 그 종류의 새끼를 그린다(사람 그림과 다르다).
- **데려오기**: 이름은 1 ~ 8자 · 아이디와 같은 글자 · 사칭 낱말 0 — 어긋나면 데려오지 않고 까닭만 알린다.
  데려오면 바로 적고(사람이 한 일) 보내는 칸에 새끼 글이 실린다.
- **이대로 하기**: 이름과 생김새는 창 안에서 고르고 「이대로 하기」 가 바꾼 글자만 적는다(뒤 판 글자 · 고르지
  않은 칸은 그대로).
- **개 ↔ 고양이**: 둘째 종류도 이름을 지어 새끼로 데려오고, 바꿨다 되돌려도 이름 · 생김새 · 데려온 날이 그대로다.
- **숨기기 · 밥 · 다 자라게**: 숨기면 보내는 동물 글이 지워진다. 밥은 하루 한 번(먹은 날은 요일 글, 안 먹은 날은
  처음 데려온 날과 같은 글 · 같은 단추), 다 자라게는 두 번 눌러야 서고 「…요일에 다 자라요」 줄이 걷힌다.
  「3일 뒤 · 내일」 같은 게임 하루 글과 벌주는 말은 없다.
- **때가 지난 새끼**: 갈래를 여는 자리에서 자란다(사람이 손댄 것이 아니라 조용히 적음).
- **문**(`rules/open.js`): pet 을 닫으면 동물 없는 사람에게 갈래가 없고, 있는 사람은 숨기기 · 꾸미기만 남는다.
  grow 를 닫으면 데려온 동물이 처음부터 다 자란 모습이고 자라기 줄이 없다. feed 를 닫으면 밥 단추가 없다.

폭 · 붙박이 미리보기 · 진짜 브라우저의 이웃 화면은 저장소 밖 하네스(`pet_pick.py`)가 본다.
"""

from __future__ import annotations

import json
import re
import shutil
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_open import DOM_JS, GAME_DIR

# 장면 — 갈래 하나를 고르고 단추를 누르며 저장 · 보내는 칸 · 창 글을 모은다
_COMMON = r"""
  const g = await game(input.root), { S, UI, Shop, Ward, Draw } = g;
  const [St, Pet, Net, R, Base] = await Promise.all(['state.js', 'feats/pet.js', 'net.js', 'rules/pet.js', 'base.js'].map((p) => import(input.root + p)));
  Shop.shopInit(); Ward.wardrobeInit(); Pet.petInit();
  const sent = []; St.BRIDGE.room.presence = (p) => sent.push(JSON.parse(JSON.stringify(p))); St.NET.connected = true;
  // 보내는 칸 — 다 다시 보낸 꼴의 열쇠와 동물 칸
  const full = () => { St.NET.last = {}; pass(300); Net.netTick(); const p = sent[sent.length - 1] || {}; return { keys: Object.keys(p).sort(), pt: p.pt ?? null, pa: p.pa ?? null }; };
  const tick = () => { pass(300); const n = sent.length; Net.netTick(); return sent.slice(n); };
  const today = Base.today();
  const tabs = () => texts('.tabs button');
  const view = () => win.querySelector('.wd-view').getContext('2d').d.reduce((h, v) => (h * 31 + v) >>> 0, 7);
  const pick = (title) => win.querySelectorAll('.pick button').find((b) => b.title === title);
  const named = (v) => { const i = win.querySelector('input'); i.value = v; if (i.oninput) i.oninput(); };
  const pet = () => JSON.parse(JSON.stringify(S.save.pet ?? null));
  const words = () => [...texts('h3'), ...texts('button'), ...texts('.mark'), ...texts('p'), ...toasts()].join(' ');
  const last = () => toasts().slice(-1)[0] ?? null;
"""

_ADOPT = (
    DOM_JS
    + r"""
run(async () => {
"""
    + _COMMON
    + r"""
  const out = {}, said = [];
  // 동물 없는 사람 — 갈래를 열고 고르고 이름을 적고 닫는다
  const disk0 = shelf.get(g.at), sent0 = full();
  UI.avatar(); const person = view(); button('반려').click();
  out.none = { tabs: tabs(), heads: texts('h3'), buttons: texts('button').filter((t) => !['닫기', '모습', '옷', '모자', '소품', '탈', '반려'].includes(t)),
    name: win.querySelector('input') ? win.querySelector('input').value : null, pressed: ['강아지', '고양이'].map((k) => button(k).attrs['aria-pressed']) };
  const dog = view(); button('고양이').click(); const cat = view(); button('강아지').click();
  out.none.views = [dog !== person, cat !== dog, view() === dog];
  said.push(words()); named('바둑이'); UI.close(); pass(3000);
  out.none.after = [shelf.get(g.at) === disk0, JSON.stringify(full()) === JSON.stringify(sent0), S.save.pet === undefined, S.dirty];

  // 데려오기 — 어긋난 이름 셋은 안 데려온다
  UI.avatar('pet'); S.hand = false;
  const why = []; for (const bad of ['', '운영자', '가나다라마바사아자', '콩 이']) { named(bad); button('데려오기').click(); why.push(last()); }
  out.refuse = [why, S.save.pet === undefined, S.dirty];
  named(' 콩이 '); button('데려오기').click(); said.push(words());
  out.adopt = { pet: pet(), hand: [S.dirty, S.hand], pt: full().pt, open: UI.modalOpen(), last: last(), tabs: tabs(),
    heads: texts('h3'), pressed: ['강아지', '고양이'].map((k) => button(k).attrs['aria-pressed']), out: ['데리고 다니기', '숨기기'].map((k) => button(k).attrs['aria-pressed']),
    grow: texts('.mark').filter((t) => t.includes('자라요')), name: win.querySelector('input').value };

  // 생김새 · 이름을 고르고 이대로 하기 — 바꾼 글자만. 뒤 판 글자 · 얼굴 자리는 남는다
  S.save.pet.a[0].f = 'AAAAAACxyz'; S.save.pet.a[0].n = '콩이'; UI.close(); UI.avatar('pet');
  const v0 = view(); pick('털 밤색').click(); pick('등 안장').click(); pick('처진 귀').click(); const v1 = view();
  out.rows = { heads: texts('h3'), patc: !!pick('무늬 밤색'), on: ['털 밤색', '등 안장', '처진 귀', '털 크림'].map((t) => pick(t).attrs['aria-pressed']),
    changed: v0 !== v1, before: S.save.pet.a[0].f };
  named('보리'); button('이대로 하기').click();
  out.rows.saved = [S.save.pet.a[0].f, S.save.pet.a[0].n, UI.modalOpen(), last(), full().pt];
  UI.avatar('pet'); out.rows.reopen = [win.querySelector('input').value, pick('털 밤색').attrs['aria-pressed'], pick('등 안장').attrs['aria-pressed']];
  // 민무늬로 되돌리면 무늬 색 줄이 걷힌다
  pick('민무늬').click(); out.rows.plain = [texts('h3'), !!pick('무늬 밤색')];
  // 어긋난 새 이름은 저장하지 않고 창이 남는다
  named('admin'); button('이대로 하기').click(); out.rows.badName = [S.save.pet.a[0].n, S.save.pet.a[0].f, UI.modalOpen(), last()];
  UI.close();

  // 고양이도 데려온다 — 새끼로 오고, 개 ↔ 고양이를 바꿨다 되돌려도 그대로
  UI.avatar('pet'); button('고양이').click();
  out.cat = { asks: [texts('button').includes('데려오기'), !!win.querySelector('input'), S.save.pet.k] };
  named('나비'); button('데려오기').click(); S.hand = false;
  const dogNow = JSON.stringify(S.save.pet.a[0]), catNow = JSON.stringify(S.save.pet.a[1]);
  out.cat.pet = pet(); out.cat.pt = full().pt;
  button('강아지').click(); out.cat.back = [S.save.pet.k, JSON.stringify(S.save.pet.a[0]) === dogNow, JSON.stringify(S.save.pet.a[1]) === catNow, full().pt, win.querySelector('input').value, S.hand];
  button('고양이').click(); out.cat.again = [S.save.pet.k, JSON.stringify(S.save.pet.a[1]) === catNow, full().pt, win.querySelector('input').value];
  // 바꾸는 동안 고르기만 한 생김새도 종류마다 남는다
  pick('털 회색').click(); button('강아지').click(); const dogOn = pick('털 밤색').attrs['aria-pressed']; button('고양이').click();
  out.cat.draft = [dogOn, pick('털 회색').attrs['aria-pressed'], S.save.pet.a[1].f];
  UI.close();

  // 숨기기 — 보내는 동물 글이 지워지고 저장에는 남는다. 다시 데리고 다니면 돌아온다
  UI.avatar('pet'); let n0 = sent.length; button('숨기기').click(); tick();
  out.hide = { out: S.save.pet.out, sent: sent.slice(n0).map((p) => ('pt' in p ? p.pt : 'none')), full: full().pt, pressed: ['데리고 다니기', '숨기기'].map((k) => button(k).attrs['aria-pressed']) };
  button('데리고 다니기').click(); out.hide.back = [S.save.pet.out, full().pt];

  // 밥 — 하루 한 번. 먹은 날은 요일 글, 보내는 칸에 밥 동작
  const feed = () => button('밥 주기');
  out.feed = { before: [feed().disabled, texts('.mark').filter((t) => t.includes('밥'))] };
  // 안 준 날은 처음 날과 같다 — 어제 · 아흐레 전 · 앞날에 먹은 판의 갈래가 아직 한 번도 안 먹은 판(m 0)과 같은 글 · 같은 단추
  const looks = () => { UI.close(); UI.avatar('pet'); return JSON.stringify([texts('h3'), texts('button'), texts('.mark'), win.querySelectorAll('button').map((b) => !!b.disabled)]); };
  const m0 = S.save.pet.a[1].m, first = looks();
  out.feed.days = [today - 1, today - 9, today + 3].map((m) => { S.save.pet.a[1].m = m; return looks() === first; });
  S.save.pet.a[1].m = m0; looks();
  feed().click(); said.push(words());
  out.feed.after = [feed().disabled, texts('.mark').filter((t) => t.includes('밥')), S.save.pet.a[1].m === today, full().pa];
  feed().click(); out.feed.twice = [S.save.pet.a[1].m === today, feed().disabled];

  // 다 자라게 — 한 번은 글만 바뀌고 두 번째에 자란다
  const grow = () => win.querySelectorAll('button').find((b) => b.textContent === '기다리지 않고 다 자라게' || b.textContent === '한 번 더 누르기');
  const line = () => texts('.mark').filter((t) => t.includes('자라요'));
  out.grow = { line: line(), want: R.weekOf(S.save.pet.a[1].b + R.PET_GROW) + '에 다 자라요' };
  S.hand = false; grow().click(); out.grow.once = [grow().textContent, S.save.pet.a[1].g, full().pt[0]];
  grow().click(); said.push(words());
  out.grow.twice = [S.save.pet.a[1].g, !!grow(), line(), full().pt[0], S.hand];
  UI.close();

  // 아무렇게나 — 반려 갈래에서는 동물 생김새만 고른다(얼굴 자리 · 사람 모습은 그대로)
  S.save.pet.a[1].f = 'AAAAAADxy'; const look0 = S.save.look; UI.avatar('pet');
  const rolls = new Set(); for (let i = 0; i < 12; i++) { button('아무렇게나').click(); button('이대로 하기').click(); rolls.add(S.save.pet.a[1].f); UI.avatar('pet'); }
  out.roll = { n: rolls.size, faces: [...rolls].map((f) => f.slice(6)), look: S.save.look === look0 };
  UI.close();

  // 때가 지난 숨긴 새끼 — 갈래를 여는 자리에서 자란다(조용히 적음)
  g.fresh({ pet: { k: 0, out: 0, hi: 1, a: [{ n: '콩이', f: 'BAAAAAA', w: 'AAA', b: today - 6, g: 0, m: 0 }, null] } }); St.tellAll('taken'); S.hand = false; S.dirty = false;
  UI.avatar(); const quiet0 = [S.dirty, S.save.pet.a[0].g]; button('반려').click();
  out.due = { before: quiet0, after: [S.save.pet.a[0].g, S.dirty, S.hand], line: line(), grow: !!grow() };
  UI.close();
  out.said = said;
  return out;
});
"""
)


# 생김새 줄 뒤의 옷 줄 셋 — 새끼라 옷 줄에 「다 자라면 입어요」(속은 test_village_pet_wear.py)
WEAR = ["모자", "목", "옷 · 다 자라면 입어요"]


@pytest.fixture(scope="module")
def adopt() -> dict[str, Any]:
    root = json.dumps({"root": GAME_DIR.as_uri() + "/"})
    got = run_js_json(_ADOPT, what="village pet tab", stdin=root, timeout=120)
    assert isinstance(got, dict)
    return got


def test_looking_without_bringing_changes_nothing(adopt: dict[str, Any]) -> None:
    """갈래를 열어 고르고 이름까지 적고 닫아도 저장 글 · 보내는 칸 · 손댄 표시가 그대로다."""
    got = adopt["none"]
    assert got["tabs"] == ["모습", "옷", "모자", "소품", "탈", "반려"]
    assert got["heads"] == []
    assert got["buttons"] == [
        "강아지",
        "고양이",
        "데려오기",
        "돌려 보기",
        "아무렇게나",
        "이대로 하기",
    ]
    assert got["name"] in {"콩이", "보리", "호두", "감자", "두부", "구름"}
    assert got["pressed"] == ["true", "false"]
    assert got["after"] == [True, True, True, False]


def test_the_preview_shows_the_kind_being_chosen(adopt: dict[str, Any]) -> None:
    """고르는 동안 미리보기는 사람이 아니라 고른 종류의 동물이고, 종류를 바꾸면 그림이 바뀐다."""
    assert adopt["none"]["views"] == [True, True, True]


def test_a_name_off_the_rules_brings_nothing(adopt: dict[str, Any]) -> None:
    toasts, absent, dirty = adopt["refuse"]
    assert toasts == [
        "이름을 적어 주세요",
        "쓸 수 없는 낱말이 들어 있어요",
        "이름은 8자까지예요",
        "한글 · 영문 · 숫자 · _ · - 만 써요",
    ]
    assert (absent, dirty) == (True, False)


def test_bringing_writes_at_once_and_sends_a_puppy(adopt: dict[str, Any]) -> None:
    got = adopt["adopt"]
    one = got["pet"]["a"][0]
    assert got["pet"]["k"] == 0 and got["pet"]["out"] == 1 and got["pet"]["a"][1] is None
    assert (one["n"], one["f"], one["g"], one["m"]) == ("콩이", "AAAAAAA", 0, 0)
    assert got["hand"] == [True, True]
    # 새끼 강아지(첫 글자 C) · 생김새 일곱 · 입은 것 셋 · 이름
    assert got["pt"] == "CAAAAAAAAAA:콩이"
    assert (got["open"], got["last"], got["tabs"][-1]) == (True, "콩이 · 데려왔어요", "반려")
    assert got["heads"] == ["털 색", "무늬", "귀", "꼬리", "눈", *WEAR]
    assert (got["pressed"], got["out"]) == (["true", "false"], ["true", "false"])
    assert len(got["grow"]) == 1 and got["grow"][0].endswith("요일에 다 자라요")
    assert got["name"] == "콩이"


def test_save_writes_only_the_changed_letters(adopt: dict[str, Any]) -> None:
    """털 밤색(3) · 등 안장(2) · 처진 귀(1). 무늬 색 · 꼬리 · 눈 · 얼굴 자리와 뒤 판 글자 xyz 는 그대로다."""
    got = adopt["rows"]
    assert got["heads"] == ["털 색", "무늬", "무늬 색", "귀", "꼬리", "눈", *WEAR] and got["patc"]
    assert got["on"] == ["true", "true", "true", "false"]
    assert got["changed"] is True
    # 고르는 동안은 저장이 그대로
    assert got["before"] == "AAAAAACxyz"
    assert got["saved"] == ["DCABAACxyz", "보리", False, "모습을 바꿨어요", "CDCABAACAAA:보리"]
    assert got["reopen"] == ["보리", "true", "true"]
    assert got["plain"] == [["털 색", "무늬", "귀", "꼬리", "눈", *WEAR], False]
    assert got["badName"] == ["보리", "DCABAACxyz", True, "쓸 수 없는 낱말이 들어 있어요"]


def test_dog_and_cat_wait_for_each_other(adopt: dict[str, Any]) -> None:
    got = adopt["cat"]
    assert got["asks"] == [True, True, 0]
    cat = got["pet"]["a"][1]
    assert got["pet"]["k"] == 1 and (cat["n"], cat["f"], cat["g"]) == ("나비", "AAAAAAA", 0)
    assert got["pt"] == "DAAAAAAAAAA:나비"
    assert got["back"] == [0, True, True, "CDCABAACAAA:보리", "보리", True]
    assert got["again"] == [1, True, "DAAAAAAAAAA:나비", "나비"]
    # 고르기만 한 털 회색(고양이)과 저장된 밤색(강아지)이 저마다 남고, 저장은 아직 그대로
    assert got["draft"] == ["true", "true", "AAAAAAA"]


def test_hiding_takes_the_pet_off_the_wire(adopt: dict[str, Any]) -> None:
    got = adopt["hide"]
    assert got["out"] == 0
    assert got["sent"] == [None]
    assert got["full"] is None
    assert got["pressed"] == ["false", "true"]
    assert got["back"] == [1, "DAAAAAAAAAA:나비"]


def test_feeding_is_once_a_day(adopt: dict[str, Any]) -> None:
    got = adopt["feed"]
    assert got["before"] == [False, []]
    disabled, marks, today, pa = got["after"]
    assert (
        disabled is True
        and len(marks) == 1
        and re.fullmatch(r"[일월화수목금토]요일 밥은 먹었어요", marks[0])
    )
    assert today is True and pa == {"i": 1, "k": 1}
    assert got["twice"] == [True, True]


def test_a_day_without_food_looks_like_the_first_day(adopt: dict[str, Any]) -> None:
    """어제 · 아흐레 전 · 앞날에 먹은 판의 갈래는 아직 한 번도 안 먹은 판(데려온 날 m 0)과 같은 글 · 같은 단추다."""
    assert adopt["feed"]["days"] == [True, True, True]


def test_growing_needs_the_second_press(adopt: dict[str, Any]) -> None:
    got = adopt["grow"]
    assert got["line"] == [got["want"]]
    assert got["once"] == ["한 번 더 누르기", 0, "D"]
    assert got["twice"] == [1, False, [], "B", True]


def test_no_game_day_words_and_no_scolding(adopt: dict[str, Any]) -> None:
    """반려 갈래의 글에 게임 하루(「3일 뒤」 · 「내일」)도, 벌주는 말도 없다."""
    for text in adopt["said"]:
        assert not re.search(r"\d+일 뒤|내일|배고|굶|아프|연속|놓쳤", text), text


def test_any_look_picks_the_pets_look_only(adopt: dict[str, Any]) -> None:
    got = adopt["roll"]
    assert got["n"] >= 3
    assert set(got["faces"]) == {"Dxy"}
    assert got["look"] is True


def test_a_due_puppy_grows_when_the_tab_opens(adopt: dict[str, Any]) -> None:
    got = adopt["due"]
    assert got["before"] == [False, 0]
    assert got["after"] == [1, True, False]
    assert (got["line"], got["grow"]) == ([], False)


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
    UI.avatar(); o.none = tabs(); UI.close();
    // 새끼 강아지를 가진 사람
    g.fresh({ pet: { k: 0, out: 1, hi: 1, a: [{ n: '콩이', f: 'BAAAAAA', w: 'AAA', b: today - 1, g: 0, m: 0 }, null] } }); St.tellAll('taken');
    UI.avatar('pet'); o.held = { tabs: tabs(), buttons: texts('button'), line: texts('.mark'), pt: full().pt };
    o.held.hide = (button('숨기기') && (button('숨기기').click(), S.save.pet.out)) ?? null;
    UI.close();
    // 아무것도 없는 사람이 데려온다
    g.fresh(); St.tellAll('taken'); UI.avatar('pet');
    if (texts('button').includes('데려오기')) { named('콩이'); button('데려오기').click(); o.brought = [pet(), full().pt, texts('.mark')]; } else o.brought = null;
    UI.close();
  }
  return out;
});
"""
)
GATES = ("pet", "grow", "feed")


@pytest.fixture(scope="module")
def gates(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """문을 하나씩 닫은 사본 셋과 다 연 지금 판."""
    roots = {"": GAME_DIR}
    source = (GAME_DIR / "rules" / "open.js").read_text(encoding="utf-8")
    for gate in GATES:
        shut, count = re.subn(rf"(\b{gate}): [1-9]", r"\1: 0", source)
        assert count == 1, gate
        roots[gate] = tmp_path_factory.mktemp("petgate") / gate
        shutil.copytree(GAME_DIR, roots[gate])
        (roots[gate] / "rules" / "open.js").write_text(shut, encoding="utf-8")
    data = {"roots": {name: path.as_uri() + "/" for name, path in roots.items()}}
    got = run_js_json(_GATES, what="village pet gates", stdin=json.dumps(data), timeout=240)
    assert isinstance(got, dict)
    return got


def test_open_gates_offer_everything(gates: dict[str, Any]) -> None:
    got = gates[""]
    assert got["none"][-1] == "반려"
    assert {
        "강아지",
        "고양이",
        "밥 주기",
        "데리고 다니기",
        "숨기기",
        "기다리지 않고 다 자라게",
    } <= set(got["held"]["buttons"])
    assert got["held"]["pt"][0] == "C"
    assert got["brought"][0]["a"][0]["g"] == 0 and got["brought"][1][0] == "C"


def test_a_shut_pet_gate_keeps_only_what_is_held(gates: dict[str, Any]) -> None:
    """데려오는 자리만 빠진다 — 가진 사람은 숨기기 · 이름 · 생김새가 그대로다."""
    got = gates["pet"]
    assert "반려" not in got["none"]
    assert got["held"]["tabs"][-1] == "반려"
    assert "데려오기" not in got["held"]["buttons"] and "고양이" not in got["held"]["buttons"]
    assert got["held"]["hide"] == 0
    assert got["brought"] is None


def test_a_shut_grow_gate_brings_a_grown_pet(gates: dict[str, Any]) -> None:
    got = gates["grow"]
    assert "기다리지 않고 다 자라게" not in got["held"]["buttons"]
    assert not [t for t in got["held"]["line"] if "자라요" in t]
    assert got["held"]["pt"][0] == "A"
    pet, pt, marks = got["brought"]
    assert pet["a"][0]["g"] == 1 and pt[0] == "A" and not [t for t in marks if "자라요" in t]


def test_a_shut_feed_gate_drops_the_feed_button(gates: dict[str, Any]) -> None:
    got = gates["feed"]
    assert "밥 주기" not in got["held"]["buttons"]
    assert "기다리지 않고 다 자라게" in got["held"]["buttons"]
