# Purpose: 텃밭마을 옷장의 갈래 · 입어 보기 · 「이대로 하기」 막힘 · 가까운 옛 줄 · 이웃에게 가는 차림 칸(lx) · 신발 던지기의 차림을 본다.
# ruff: noqa: E501

"""「내 모습」 창(`frontend/village/feats/wardrobe.js`)을 `test_village_open.py` 의 작은 가짜 DOM 위에서
실제로 눌러 보고, 차림 칸(lx)은 `test_village_places.py` 의 판(진짜 net.js · 흉내 낸 방)으로 주고받는다.

- **갈래**: 모습 · 옷 · 모자 · 소품 · 탈 · 반려 여섯이고 갈래마다 제 줄만 선다. 옷장 갈래에는 사기 단추가 없다.
- **입어 보기**: 안 산 것을 입고 있는 동안 「이대로 하기」 는 흐리고, 눌러도 저장하지 않고 까닭만 알린다.
  전신탈 · 머리탈에 덮이는 것을 입어 보면 무엇을 벗으면 보이는지 알린다.
- **가까운 옛 줄**: 새 머리 모양 · 색을 고르면 차림 글자의 그 자리와 함께 다섯 자리 모습에는 차림을 모르는
  앞 판 이웃이 볼 가까운 옛 줄이 적힌다. 옛 줄을 다시 고르면 차림 글자의 그 자리가 빈다.
- **바꾼 자리만**: 저장의 차림은 바꾼 자리만 고친다 — 모르는 번호 · 열째 뒤 글자 · 안 가진 것이 남는다.
- **아무렇게나**: 공짜 줄(차림 글자의 앞 여섯 자리 포함)만 고르고 산 것은 그대로 둔다.
- **차림 칸**: 보낼 것이 없으면 칸째 없고, 받는 쪽은 꼴만 본다(긴 글 · 표 밖 번호는 그 자리만 0).
  다른 창의 판을 받으면 내 차림 글을 다시 짓는다.
- **신발 던지기**: 던지는 사람은 차림을 입고, 손 놀이의 손은 모습 글자 그대로다.

진짜 브라우저의 세 크기 · 이웃 화면은 저장소 밖 하네스(`wear.py`)가 본다.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
import test_village_places as places
from js_runner import run_js_json
from test_village_open import DOM_JS, GAME_DIR
from test_village_play_art import NOW, _case, _changed, _inks, _play, _run, _start

from capa_simulation.api import community_games as games

_WINDOW = (
    DOM_JS
    + r"""
run(async () => {
  const g = await game(input.root), { S, UI, Shop, Ward } = g, St = await import(input.root + 'state.js'), out = {};
  Shop.shopInit(); Ward.wardrobeInit();
  const pick = (name) => win.querySelectorAll('.pick button').find((b) => b.title === name);
  const on = (...names) => names.map((n) => pick(n).attrs['aria-pressed']);
  const save = () => button('이대로 하기'), said = () => [save().className.includes('wd-off'), save().attrs['aria-disabled']];
  const cell = (name) => win.querySelectorAll('.good').find((q) => q.childNodes[1].childNodes[0].textContent === name);
  const last = () => toasts().slice(-1);

  // 갈래마다 선 줄 · 사기 단추 수 · 작은 그림 칸 수
  UI.avatar(); out.tabs = texts('.tabs button'); out.heads = {};
  for (const n of out.tabs) { button(n).click(); out.heads[n] = [texts('h3'), texts('button').filter((t) => t === '사기').length, win.querySelectorAll('.wd-see').length]; }

  // 입어 보기 — 안 산 리본
  button('모자').click(); const before = said(); cell('리본').childNodes[2].click(); const tried = said();
  save().click(); out.tryon = { before, tried, kept: [UI.modalOpen(), S.save.wear, S.save.look, last()] };
  cell('리본').childNodes[2].click(); out.tryon.off = said(); UI.close();

  // 새 머리 · 새 색 → 가까운 옛 줄, 다시 옛 줄
  UI.avatar(); button('모습').click(); pick('단발머리').click(); pick('분홍').click();
  out.near = on('단발머리', '긴 머리', '분홍', '머리 색 3'); save().click();
  out.saved = [S.save.look, S.save.wear, S.wearEnc, UI.modalOpen(), last()];
  UI.avatar(); button('모습').click(); out.reopen = on('단발머리', '분홍'); pick('짧은 머리').click(); pick('머리 색 1').click(); save().click();
  out.back = [S.save.look, S.save.wear, S.wearEnc];

  // 바꾼 자리만 — 표 밖 모자 번호(Z) · 안 가진 전신탈(B) · 열째 뒤 글자는 남는다
  g.fresh({ wear: 'AAAAAAZAABxyz', own: ['suit_rabbit'] }); St.tellAll('taken');
  UI.avatar(); button('모습').click(); const shown = [S.wearEnc, on('기본 눈')[0], said()];
  pick('동그란 눈').click(); save().click(); out.kept = [shown, S.save.wear, S.wearEnc, UI.modalOpen()];

  // 아무렇게나 — 산 리본을 쓴 채로 여러 번
  g.fresh({ own: ['hat_ribbon'], wear: 'AAAAAAB' }); St.tellAll('taken'); UI.avatar();
  const rolls = []; for (let i = 0; i < 40; i++) { button('아무렇게나').click(); save().click(); rolls.push([S.save.look, S.save.wear]); UI.avatar(); }
  out.rolls = rolls; UI.close();

  // 덮인 자리 입어 보기 — 공룡 전신탈 · 여우 머리탈을 입은 채 그 아래 것을 입어 보면 무엇을 벗어야 보이는지 알린다(벗기 · 덮는 것 없음은 조용)
  g.fresh({ own: ['suit_dino', 'head_fox', 'hat_straw', 'hat_ribbon', 'hat_wool'], wear: 'AAAAAAAAAG' }); St.tellAll('taken'); UI.avatar();
  const tell = (tab, name) => { document.querySelector('#toasts').textContent = ''; button(tab).click(); cell(name).childNodes[2].click(); return toasts(); };
  out.covered = [tell('탈', '여우'), tell('모자', '밀짚모자'), tell('탈', '공룡'), tell('모자', '리본'), tell('탈', '여우'), tell('모자', '털모자')];
  UI.close();

  // 다른 창의 판을 받으면 내 차림 글을 다시 짓는다
  g.fresh({ wear: 'AAAAAAB', own: [] }); St.tellAll('taken'); const none = S.wearEnc;
  S.save.own = ['hat_ribbon']; St.tellAll('taken'); out.taken = [none, S.wearEnc];
  return out;
});
"""
)


@pytest.fixture(scope="module")
def window() -> dict[str, Any]:
    root = json.dumps({"root": GAME_DIR.as_uri() + "/"})
    got = run_js_json(_WINDOW, what="village wardrobe", stdin=root)
    assert isinstance(got, dict)
    return got


def test_six_tabs_each_with_their_own_rows(window: dict[str, Any]) -> None:
    assert window["tabs"] == ["모습", "옷", "모자", "소품", "탈", "반려"]
    assert window["heads"] == {
        # 눈 넷 · 머리 모양 일곱은 작은 그림, 피부 · 머리 색은 색 칸
        "모습": [["피부", "눈", "머리 모양", "머리 색"], 0, 11],
        # 윗옷 꼴 넷 · 아랫도리 꼴 셋은 작은 그림, 윗옷 · 아랫도리 · 신발은 색 칸
        "옷": [["윗옷", "윗옷 꼴", "아랫도리", "아랫도리 꼴", "신발"], 0, 7],
        "모자": [["모자"], 0, 0],
        "소품": [["소품"], 0, 0],
        "탈": [["머리탈", "전신탈"], 0, 0],
        # 동물이 없으면 종류 · 이름 · 데려오기만(줄 이름 없음) — 속은 test_village_pet_adopt.py
        "반려": [[], 0, 0],
    }


def test_trying_on_what_is_not_bought_does_not_save(window: dict[str, Any]) -> None:
    got = window["tryon"]
    assert got["before"] == [False, "false"]
    assert got["tried"] == [True, "true"]
    refused = "안 산 것은 입어 보기만 돼요 — 가게에서 살 수 있어요"
    assert got["kept"] == [True, "", "01234", [refused]]
    assert got["off"] == [False, "false"]


def test_trying_on_under_a_suit_or_head_tells_what_to_take_off(window: dict[str, Any]) -> None:
    """전신탈을 입은 채 머리탈 · 모자를, 머리탈을 쓴 채 모자를 입어 보면 미리보기에 안 보이니
    무엇을 벗으면 보이는지 알린다. 벗기 · 덮는 것이 없을 때는 알림이 없다."""
    suit, head = ["전신탈을 벗으면 보여요"], ["머리탈을 벗으면 보여요"]
    assert window["covered"] == [suit, suit, [], head, [], []]


def test_a_new_hair_leaves_the_nearest_old_row(window: dict[str, Any]) -> None:
    """단발머리 → 긴 머리(1), 분홍 → 붉은 갈색(5). 차림 글자에는 머리 모양 1 · 머리 색 2."""
    assert window["near"] == ["true", "false", "true", "false"]
    assert window["saved"] == ["01534", "ABCAAAAAAA", "ABCAAAAAAA", False, ["모습을 바꿨어요"]]
    assert window["reopen"] == ["true", "true"]
    assert window["back"] == ["00034", "", ""]


def test_only_the_changed_slot_is_written(window: dict[str, Any]) -> None:
    shown, wear, sent, open_ = window["kept"]
    assert shown == ["", "true", [False, "false"]]
    assert (wear, sent, open_) == ("BAAAAAZAABxyz", "BAAAAAAAAA", False)


def test_any_look_picks_free_rows_only(window: dict[str, Any]) -> None:
    b64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    near_hair, near_color = [0, 1, 1, 0], [0, 3, 5, 4, 4]
    for look, wear in window["rolls"]:
        lx = [b64.index(c) for c in wear.ljust(10, "A")]
        assert lx[6:] == [1, 0, 0, 0], wear
        if lx[1]:
            assert int(look[1]) == near_hair[lx[1]], (look, wear)
        if lx[2]:
            assert int(look[2]) == near_color[lx[2]], (look, wear)
    # 마흔 번이면 새 줄(차림 글자의 앞 여섯 자리)도 고른다
    assert any(wear[:6] != "AAAAAA" for _look, wear in window["rolls"])


def test_a_taken_save_rebuilds_my_wear(window: dict[str, Any]) -> None:
    assert window["taken"] == ["", "AAAAAABAAA"]


_NET = r"""
  const { S, NET } = g; g.ward.wardrobeInit();
  const sent = [];
  // 보내는 쪽 — 없으면 칸째 없고, 한 번 보낸 칸은 벗으면 null 로 지운다
  S.wearEnc = ''; sent.push('lx' in g.tick()); S.wearEnc = 'AAAAAABAAA'; sent.push(g.tick().lx ?? 'none');
  S.wearEnc = ''; sent.push(g.tick().lx);
  // 받는 쪽 — 꼴만 본다
  const seen = [];
  for (const lx of ['AAAAAAB', 'AAAAAAB/AAxyz', 'AAAAAA/AAA', 'A'.repeat(17), 5, '', 'BCDEFGHIJ']) {
    g.peer('pal', g.presOf(g.save(0), { lx })); const e = [...NET.peers.values()].find((p) => p.by === 'pal');
    seen.push(e.p.lx ?? null);
  }
  g.peer('pal', g.presOf(g.save(0))); seen.push([...NET.peers.values()].find((p) => p.by === 'pal').p.lx ?? null);
  return { sent, seen };
"""


@pytest.fixture(scope="module")
def lx() -> Any:
    files = {**places.FILES, "ward": "feats/wardrobe.js"}
    urls = {name: (places.GAME_DIR / path).as_uri() for name, path in files.items()}
    source = f"{places._STAGE}\ndone(async () => {{ const g = await setup();\n{_NET}\n}});"
    return run_js_json(source, what="village wear field", stdin=json.dumps({"urls": urls}))


def test_the_wear_field_is_sent_only_when_worn(lx: dict[str, Any]) -> None:
    assert lx["sent"] == [False, "AAAAAABAAA", None]


def test_the_wear_field_is_read_by_its_form(lx: dict[str, Any]) -> None:
    assert lx["seen"] == [
        "AAAAAABAAA",
        "AAAAAABAAA",  # 소품 자리의 표 밖 글자만 0, 열째 뒤는 보지 않는다
        None,  # 모두 0
        None,  # 너무 긴 글
        None,  # 글이 아님
        None,
        "BCDAAAAAAA",  # 눈 · 머리 모양 · 머리 색만 표 안이고 나머지는 표 밖 번호라 그 자리만 0
        None,  # 칸이 없는 앞 판
    ]


def test_the_shoe_thrower_wears_the_wear() -> None:
    """자리 0 이 한 번 던진 뒤라 자리 1 의 차례다 — 던지는 줄 뒤에는 자리 1 만 선다. 차림 열은 자리 차례다."""
    thrown = _play(_start("sh", 0, 18 + games.WIND_MAX), (0, {"a": 45, "f": 80}))
    hands = _play(_start("rp"), (0, {"h": 2}), (1, {"h": 1}))
    suit, hat = "AAAAAAAAAB", "AAAAAAF"
    wears = (None, ["", ""], ["", suit], ["", hat], [suit, ""])
    got = _run([_case(thrown, me, wears=w) for me in (0, 1) for w in wears])["cases"]
    for me, (plain, none, dressed, capped, waiting) in enumerate((got[:5], got[5:])):
        # 차림이 없으면 앞 판 그림 그대로, 던지는 사람(자리 1)이 입으면 그 사람만 바뀐다(판의 왼쪽 — 사람이 선 자리)
        assert none["ink"] == plain["ink"] == waiting["ink"], me
        assert len({plain["ink"], dressed["ink"], capped["ink"]}) == 3, me
        assert _changed(plain, dressed)[2] < plain["w"] // 4, me
    # 모르는 차림은 차림 없음
    odd = [None, [None, 5], ["x" * 20, ""], [5, 5], ["", "x" * 20]]
    assert set(_inks([_case(thrown, wears=w) for w in odd])) == {got[0]["ink"]}
    # 손 놀이의 손은 모습 글자 그대로다
    bare, worn = _inks([_case(hands, shownAt=NOW - 900, wears=w) for w in (None, [suit, hat])])
    assert bare == worn
