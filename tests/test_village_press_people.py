# Purpose: 텃밭마을에서 사람을 누르면 그린 자세 · 자리의 사람이 골라지고 앉은 채 카드가 뜨는지 본다.

"""게임 문서의 누르기(`frontend/village/input.js` 의 `clickWorld`)를 node 에서 그대로 들여, 부모
다리를 흉내 내 이웃을 presence 로 넣고 세상 점을 눌러 본다. DOM 은 쓰지 않고(가구 그림만 점
캔버스에 굽는다), 사람 카드(`UI.card`)는 불린 사람만 적는다.

- **그린 것과 같은 사람**: 누르기 상자는 그리기와 같은 판정 자세 · 발 점(`feats/sit.js` 의
  `spotsOf`)에 놓인다. 자리에 앉은 이웃은 따라 그리는 자리가 아직 일어설 칸이어도 그 자리에서
  눌리고, 자리 표에 없는 칸을 적은 이웃 · 같은 자리 다툼에 진 이웃은 선 모습대로 눌린다.
- **앉은 채**: 앉은 나를 누르면 내 카드가 뜨고(카드에서 일어선다), 앉은 채 이웃을 눌러도
  일어서지 않는다. 빈 땅을 누르면 일어서서 걸어간다.
- **차례**: 꾸미기 · 밭이 사람보다 먼저이고, 사람은 자리 · 쓸 거리보다 먼저다.
- **내 몸이 덮은 것**: 선 몸은 바로 위 칸까지 덮는다 — 위 칸에 쓸 거리(가게 · 게시판 · 출하 상자 ·
  우편함) · 출구(집 문) · 자리가 있으면 내 카드 대신 그것을 쓰고, 그 자리에 앉아 보이는 이웃이
  있으면 그 사람이 눌린다. 아무것도 없는 위 칸과 내 발 칸은 내 카드다.
- **겹쳐 선 이웃**: 막 들어온 사람은 모두 첫 자리에 선다. 나와 겹쳐 선 이웃이 있으면 그 몸을 누를
  때 내 카드 대신 그 이웃의 카드가 뜬다.

상자 모양과 겹친 사람 고르기는 `test_village_hit.py` 벡터가, 실제 화면에서 카드가 뜨고 그 단추로
앉고 일어서는 것은 저장소 밖 하네스(`pcard.py` · `pcard_sit.py`)가 본다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"

# 마을 긴 의자 한 자리와 그 일어설 칸(`village_pose.json` 의 마을 자리 표), 집 소파 왼쪽 자리
BENCH = (15, 14)
BENCH_STAND = (15, 15)
SOFA = (1, 7)
# 바로 아래에 서면 내 몸이 덮는 것 — [장면, 선 칸, 누르는 칸]
UNDER = {
    "door": ["f:by-me", [5, 7], [5, 6]],
    "bin": ["f:by-me", [9, 7], [9, 6]],
    "shop": ["v", [16, 7], [16, 6]],
    "board": ["v", [24, 8], [24, 7]],
    "mail": ["v", [9, 20], [9, 19]],
    "seat": ["v", list(BENCH_STAND), list(BENCH)],
}

_RUNNER = (
    CANVAS_JS
    + r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const { ART, S, SC, NET, UI, holdStage } = await import(input.urls.state);
  const Scenes = await import(input.urls.scenes);
  const Net = await import(input.urls.net);
  const Sit = await import(input.urls.sit);
  const Input = await import(input.urls.input);
  const H = await import(input.urls.house);
  const F = await import(input.urls.farm);
  const P = await import(input.urls.pose);
  const quiet = ['sit', 'net', 'people', 'where', 'sys', 'log', 'deco', 'hud', 'hotbar', 'toast'];
  for (const k of quiet) UI[k] = () => {};
  let cards = [], cb = null;
  UI.card = (k, at) => { cards.push([k, at]); };
  holdStage(null, null, null, null, {
    me: () => ({ peer: 'p-me', by: 'by-me', name: '나', sid: 1 }),
    room: { presence: () => {}, onPeers: (f) => { cb = f; }, onConnection: (f) => { f(true); } },
    onHidden: () => {},
  });
  ART.tree = [null, null, null];
  SC.v = Scenes.buildVillage(); SC.f = Scenes.buildFarm(); SC.h = Scenes.buildHouse();
  S.save = { look: '00000', house: H.defaultHouse(), farm: { t: F.decFarm('') || [] } };
  Net.netInit();
  const go = (key) => {
    S.scene = SC[key[0]]; S.owner = key === 'v' ? null : key.slice(2); S.sceneKey = key;
    S.houseSolid = key[0] === 'h' ? H.houseSolid(S.save.house) : new Set();
  };
  const foot = ([x, y]) => [x * 16 + 8, y * 16 + 11];
  const stand = (t) => {
    const [x, y] = foot(t); Object.assign(S.me, { x, y, dir: 0, path: null, pending: null });
    Object.assign(S.me, { po: 0, seat: null });
  };
  const there = new Set();
  const peer = (id, sc, [x, y], extra = {}) => {
    const presence = { v: 1, lk: '00000', sc, x, y, d: 0, m: 0, fa: '', ho: '', ...extra };
    const p = { peer: 'p-' + id, by: 'by-' + id, name: id, sid: -1, presence };
    cb({ joined: there.has(id) ? [] : [p], updated: there.has(id) ? [p] : [], left: [] });
    there.add(id);
  };
  const leave = (id) => {
    cb({ joined: [], updated: [], left: [{ peer: 'p-' + id, by: 'by-' + id }] }); there.delete(id);
  };
  const press = (wx, wy) => {
    cards = []; S.me.path = null; Input.clickWorld(wx, wy);
    return { cards, po: S.me.po, walks: !!S.me.path };
  };
  const seat = (t) => P.seatFoot(Sit.seatAt(...t));
  const mid = ([x, y]) => [x * 16 + 8, y * 16 + 8];
  const out = {};

  // 마을 — 일어설 칸에 서 있던 이웃이 방금 앉음(따라 그리는 자리는 아직 일어설 칸)
  go('v'); stand([24, 18]);
  const [sx, sy] = seat(input.bench);
  peer('ann', 'v', foot(input.stand));
  peer('ann', 'v', [sx, sy], { po: 2, se: input.bench });
  out.seated = { top: press(sx, sy - 20), drawn: NET.peers.get('p-ann').ry !== sy };
  // 자리 표에 없는 칸을 적은 이웃은 선 모습
  leave('ann'); const off = [input.bench[0], input.bench[1] + 2];
  peer('bob', 'v', [sx, sy + 48], { po: 2, se: off });
  out.untrue = press(sx, sy + 48 - 25);
  leave('bob');
  // 같은 자리를 둘이 쥠 — 진 이웃은 제 발 점에 선 모습, 이긴 이웃은 자리에 앉은 모습
  const ids = ['cat', 'dan'], key = P.seatKey(...input.bench);
  const won = P.seatWinner(key, ids.map((id) => 'by-' + id)).slice(3);
  const lost = ids.find((id) => id !== won), at = [sx + 64, sy + 48];
  peer(lost, 'v', at, { po: 2, se: input.bench });
  peer(won, 'v', [sx, sy], { po: 2, se: input.bench });
  out.contest = {
    won, lost, loser: press(at[0], at[1] - 25), winner: press(sx, sy - 20),
  };
  leave(lost); leave(won);
  // 앉은 나 — 나를 누름 · 이웃을 누름 · 빈 땅을 누름
  const sit = () => Sit.sitSeat(Sit.seatAt(...input.bench));
  stand(input.stand); const took = sit();
  out.me = { took, press: press(S.me.x, S.me.y - 8) };
  peer('eve', 'v', foot([18, 15]));
  out.meNeighbour = press(foot([18, 15])[0], foot([18, 15])[1] - 13);
  out.meGround = press(...foot([21, 17]));
  leave('eve');
  stand([24, 18]); Sit.sitFloor();
  out.floor = press(S.me.x, S.me.y - 8);

  // 내 몸이 덮은 것 — 바로 아래에 서서 위 칸을 누름. 우편함은 그 농장을 못 받았다는 알림으로 본다
  let used = [];
  for (const k of ['shop', 'board', 'bin']) UI[k] = () => used.push(k);
  UI.modalOpen = () => false; UI.toast = (m) => used.push(m);
  out.under = {};
  for (const [name, [key, from, tile]] of Object.entries(input.under)) {
    go(key); stand(from); used = [];
    const box = { x: tile[0], y: tile[1], sid: 'by-gil', label: '길', ent: null };
    S.mail = name === 'mail' ? [box] : [];
    const got = press(...mid(tile)), path = S.me.path && S.me.path.at(-1);
    out.under[name] = { cards: got.cards, po: got.po, used, path };
  }
  S.mail = []; go('v'); stand([24, 18]);
  out.bare = { above: press(...mid([24, 17])), feet: press(...mid([24, 18])) };
  stand([16, 6]); out.ownTile = press(...mid([16, 6]));
  // 이웃이 앉은 자리 앞에 내가 서서 그 자리를 누름
  peer('hal', 'v', seat(input.bench), { po: 2, se: input.bench }); stand(input.stand);
  out.behind = press(...mid(input.bench));
  leave('hal');
  // 나와 겹쳐 선 이웃 — 첫 자리에 함께 선 이웃, 바로 옆 칸 이웃
  stand([24, 18]); const [px, py] = foot([24, 18]);
  peer('ivy', 'v', [px, py]); out.pile = press(px, py - 12); leave('ivy');
  peer('jan', 'v', foot([25, 18])); out.beside = press(px, py - 12); leave('jan');

  // 농장 — 밭 칸은 사람보다 먼저, 밭 밖은 사람
  go('f:by-me'); stand([4, 12]);
  const spot = [F.FIELD.x + 1, F.FIELD.y + 1], [fx, fy] = foot(spot);
  peer('fay', 'f:by-me', [fx, fy]);
  out.field = press(fx, fy - 6);
  peer('fay', 'f:by-me', foot([6, 12]));
  const e = NET.peers.get('p-fay'); [e.rx, e.ry] = foot([6, 12]);
  out.grass = press(foot([6, 12])[0], foot([6, 12])[1] - 13);
  leave('fay');

  // 내 집 — 소파에 앉은 이웃, 꾸미는 동안은 가구 집기가 먼저
  go('h:by-me'); stand([7, 4]);
  const [hx, hy] = seat(input.sofa);
  peer('gus', 'h:by-me', [hx, hy], { po: 2, se: input.sofa });
  out.sofa = press(hx, hy - 8);
  S.deco.on = true; out.deco = press(hx, hy - 8);
  out.lifted = !!S.deco.hold && S.deco.hold.t;
  return out;
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""
)


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 누르기를 해 본 값."""
    files = {"state": "state.js", "scenes": "scenes.js", "net": "net.js", "input": "input.js"}
    files |= {"sit": "feats/sit.js", "house": "rules/house.js", "farm": "rules/farm.js"}
    files["pose"] = "rules/pose.js"
    urls = {name: (GAME_DIR / path).as_uri() for name, path in files.items()}
    tiles = {"bench": BENCH, "stand": BENCH_STAND, "sofa": SOFA, "under": UNDER}
    stdin = json.dumps({"urls": urls, **tiles})
    got = run_js_json(_RUNNER, what="village press people", stdin=stdin)
    assert isinstance(got, dict)
    return got


def _card(who: str) -> list[list[str]]:
    return [["me" if who == "me" else f"p-{who}", "stage"]]


def test_a_seated_neighbour_is_pressed_on_the_seat(ran: dict[str, Any]) -> None:
    """자리에 앉은 이웃은 그린 자리(자리 발 점)에서 눌린다 — 따라 그리는 자리가 아직 일어설
    칸이어도."""
    assert ran["seated"]["drawn"], "따라 그리는 자리가 이미 자리 발 점이면 이 경우를 못 가른다"
    assert ran["seated"]["top"]["cards"] == _card("ann")


def test_a_wrong_seat_is_pressed_as_standing(ran: dict[str, Any]) -> None:
    """자리 표에 없는 칸을 적은 이웃은 선 모습으로 그리므로 선 머리 높이에서도 눌린다."""
    assert ran["untrue"]["cards"] == _card("bob")


def test_the_loser_of_a_seat_is_pressed_where_drawn(ran: dict[str, Any]) -> None:
    """같은 자리를 쥔 둘 — 진 이웃은 제 발 점에 선 모습으로, 이긴 이웃은 자리에서 눌린다."""
    contest = ran["contest"]
    assert contest["loser"]["cards"] == _card(contest["lost"])
    assert contest["winner"]["cards"] == _card(contest["won"])


def test_pressing_myself_while_seated(ran: dict[str, Any]) -> None:
    """앉은 나를 누르면 앉은 채 내 카드가 뜬다(자리 · 바닥)."""
    assert ran["me"]["took"] is True
    assert ran["me"]["press"] == {"cards": _card("me"), "po": 2, "walks": False}
    assert ran["floor"] == {"cards": _card("me"), "po": 1, "walks": False}


def test_pressing_others_while_seated(ran: dict[str, Any]) -> None:
    """앉은 채 이웃을 누르면 앉은 채 그 사람 카드, 빈 땅을 누르면 일어서서 걸어간다."""
    assert ran["meNeighbour"] == {"cards": _card("eve"), "po": 2, "walks": False}
    assert ran["meGround"] == {"cards": [], "po": 0, "walks": True}


def test_decorating_and_the_field_come_before_people(ran: dict[str, Any]) -> None:
    """밭 칸 위의 이웃을 누르면 밭 일이고 밭 밖에서는 카드, 집 소파에 앉은 이웃도 눌리되 꾸미는
    동안은 그 가구를 집는다."""
    assert ran["field"]["cards"] == []
    assert ran["grass"]["cards"] == _card("fay")
    assert ran["sofa"]["cards"] == _card("gus")
    assert (ran["deco"]["cards"], ran["lifted"]) == ([], "sofa")


def test_my_body_does_not_cover_what_is_above_me(ran: dict[str, Any]) -> None:
    """문 · 쓸 거리 · 자리 바로 아래에 서서 그것을 누르면 내 카드가 아니라 그것을 쓴다."""
    under = ran["under"]
    assert {name: got["cards"] for name, got in under.items()} == {name: [] for name in UNDER}
    assert under["door"]["path"] == UNDER["door"][2]
    for name in ("bin", "shop", "board"):
        assert under[name]["used"] == [name]
    assert "농장" in under["mail"]["used"][0]
    assert under["seat"]["po"] == 2


def test_bare_ground_above_me_is_still_me(ran: dict[str, Any]) -> None:
    """아무것도 없는 위 칸과 내 발 칸(쓸 거리 칸에 섰어도)을 누르면 내 카드다."""
    for got in (ran["bare"]["above"], ran["bare"]["feet"], ran["ownTile"]):
        assert got == {"cards": _card("me"), "po": 0, "walks": False}


def test_a_seated_neighbour_behind_me_is_pressed(ran: dict[str, Any]) -> None:
    """이웃이 앉은 자리 앞에 내가 서서 그 자리를 누르면 앉은 이웃의 카드다."""
    assert ran["behind"]["cards"] == _card("hal")


def test_a_neighbour_standing_on_my_spot_can_be_pressed(ran: dict[str, Any]) -> None:
    """나와 같은 자리에 선 이웃의 몸은 내 몸에 다 가린다 — 그 몸을 누르면 이웃의 카드다. 옆 칸에
    선 이웃은 내 몸을 누르는 데 끼어들지 않는다."""
    assert ran["pile"]["cards"] == _card("ivy")
    assert ran["beside"]["cards"] == _card("me")
