# Purpose: 텃밭마을 집 의자 · 소파에 앉은 사람이 주인이 가구를 옮긴 뒤 어디에 서는지 본다.

"""게임 문서의 집 자리 이음(`frontend/village/feats/sit.js` · `input.js` · `net.js`)을 node 에서
그대로 들여, 부모 다리를 흉내 내 이웃(주인)의 집 모습을 presence 로 넣고 본다. 캔버스 · DOM 은
쓰지 않는다(화면 알림 자리만 비워 둔다).

- **집 자리**: 보이는 집의 의자 · 소파가 그 장면의 자리 표다. 자리를 누르면 앉고 `po` 2 · `se` 를
  보낸다.
- **주인이 옮김**: 앉은 자리가 없어지면 일어서 `po` · `se` 를 지우고, 문 앞까지 걸어갈 수 있는
  칸에 선다 — 가장 가까운 빈칸이 가구로 둘러막혔으면 문 앞 첫 칸이다. 다른 가구를 옮겼거나 같은
  칸에 다른 의자가 오면 앉은 채다.
- **걸어가는 사이**: 없어진 자리에는 앉지 않는다.
- **내 집**: 내가 앉은 의자를 내가 꾸미기로 집어도 같다.

두 창에서 실제로 걸어가 앉고 그린 모습까지 보는 것은 저장소 밖 하네스(`sit_house.py`)가 한다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"

# 가구 한 줄 — [이름, x, y, 뒤집음]
Item = list[Any]
DOOR = (5, 7)
SIZE = {"table": (2, 1), "chair": (1, 1), "plant": (1, 1), "shelf": (2, 1), "sofa": (2, 1)}
SOFA: Item = ["sofa", 1, 7, 0]
CHAIR: Item = ["chair", 6, 5, 0]
TABLE: Item = ["table", 4, 5, 0]

# 앉기 전 집 · 앉는 자리 · 주인이 고친 집 · 고친 뒤에도 앉은 자리가 남는지 · 못박는 선 칸(없으면
# 「문까지 걸어갈 수 있는 빈칸」 만 본다)
CASES: list[dict[str, Any]] = [
    {
        "why": "소파를 집음",
        "house": [TABLE, CHAIR, SOFA],
        "seat": [1, 7],
        "next": [TABLE, CHAIR],
        "stays": False,
        "tile": None,
    },
    {
        "why": "소파를 다른 곳으로",
        "house": [TABLE, CHAIR, SOFA],
        "seat": [2, 7],
        "next": [TABLE, CHAIR, ["sofa", 1, 4, 0]],
        "stays": False,
        "tile": None,
    },
    {
        "why": "의자를 집고 일어설 칸에 화분을 놓음",
        "house": [TABLE, CHAIR, SOFA],
        "seat": [6, 5],
        "next": [TABLE, SOFA, ["plant", 6, 6, 0]],
        "stays": False,
        "tile": None,
    },
    {
        "why": "소파가 있던 구석이 책장 · 화분으로 둘러막힘 — 문 앞 첫 칸",
        "house": [TABLE, ["shelf", 1, 6, 0], ["plant", 3, 7, 0], SOFA],
        "seat": [2, 7],
        "next": [TABLE, ["shelf", 1, 6, 0], ["plant", 3, 7, 0]],
        "stays": False,
        "tile": list(DOOR),
    },
    {
        "why": "다른 가구(탁자)만 옮김",
        "house": [TABLE, CHAIR, SOFA],
        "seat": [1, 7],
        "next": [CHAIR, SOFA, ["table", 4, 3, 0]],
        "stays": True,
        "tile": None,
    },
    {
        "why": "같은 칸에 의자 대신 소파가 옴",
        "house": [TABLE, CHAIR],
        "seat": [6, 5],
        "next": [TABLE, ["sofa", 6, 5, 0]],
        "stays": True,
        "tile": None,
    },
]

_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const { S, SC, NET, UI, holdStage } = await import(input.urls.state);
  const Scenes = await import(input.urls.scenes);
  const Draw = await import(input.urls.draw);
  const Net = await import(input.urls.net);
  const Sit = await import(input.urls.sit);
  const H = await import(input.urls.house);
  const quiet = ['sit', 'net', 'people', 'where', 'sys', 'log', 'deco', 'hud', 'hotbar', 'toast'];
  for (const k of quiet) UI[k] = () => {};
  const house = (rows) => ({ w: 0, f: 0, items: rows.map(([t, x, y, r]) => ({ t, x, y, r })) });
  // 부모 다리 흉내 — 방이 주는 이웃 바뀜(cb)과 내가 보낸 칸(room)을 쥔다
  let cb = null, room = {};
  const put = (patch) => {
    for (const [k, v] of Object.entries(patch)) {
      if (v === null) delete room[k]; else room[k] = v;
    }
  };
  holdStage(null, null, null, null, {
    me: () => ({ peer: 'p-me', by: 'by-me', name: '손님', sid: 1 }),
    room: { presence: put, onPeers: (f) => { cb = f; }, onConnection: (f) => { f(true); } },
    onHidden: () => {},
  });
  SC.h = Scenes.buildHouse();
  S.save = { look: '00000', house: house([]) };
  Net.netInit();
  let joined = false;
  const host = (rows) => {
    const ho = H.encHouse(house(rows));
    const presence = { v: 1, sc: 'h:by-host', x: 168, y: 60, d: 0, m: 0, fa: '', ho };
    const peer = { peer: 'p-host', by: 'by-host', name: '주인', sid: 2, presence };
    NET.lastSendT = -1e9;
    cb({ joined: joined ? [] : [peer], updated: joined ? [peer] : [], left: [] });
    joined = true;
  };
  const come = (owner) => {
    S.scene = SC.h; S.owner = owner; S.sceneKey = 'h:' + owner;
    S.houseSolid = H.houseSolid(Scenes.viewedHouse());
    Object.assign(S.me, { x: 5 * 16 + 8, y: 7 * 16 + 11, po: 0, seat: null });
  };
  const look = () => {
    NET.lastSendT = -1e9; Net.netTick();
    return {
      po: S.me.po, seat: S.me.seat && [S.me.seat.x, S.me.seat.y], tile: Scenes.meTile(),
      sent: { po: room.po ?? null, se: room.se ?? null },
    };
  };
  const visits = input.cases.map((c) => {
    host(c.house); come('by-host');
    const table = Sit.seatsHere().map((s) => [s.x, s.y]);
    const seat = Sit.seatAt(...c.seat), sat = !!seat && Sit.sitSeat(seat) && look();
    host(c.next);
    return { table, sat, after: look() };
  });
  // 걸어가는 사이 없어진 자리
  host(input.cases[0].house); come('by-host');
  const gone = Sit.seatAt(1, 7); host(input.cases[0].next);
  const late = { sat: gone ? Sit.sitSeat(gone) : null, after: look() };
  // 내 집 — 앉은 의자를 꾸미기로 집음(가구 목록에서 빼고 houseChanged)
  S.save.house = house(input.cases[0].house); come('by-me');
  const chair = Sit.seatAt(6, 5), own = { sat: !!chair && Sit.sitSeat(chair) };
  S.save.house.items.splice(1, 1); Draw.houseChanged(); own.after = look();
  return { visits, late, own };
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 경우를 돌린 값."""
    files = {"state": "state.js", "scenes": "scenes.js", "draw": "draw.js", "net": "net.js"}
    files |= {"sit": "feats/sit.js", "house": "rules/house.js"}
    urls = {name: (GAME_DIR / path).as_uri() for name, path in files.items()}
    stdin = json.dumps({"urls": urls, "cases": CASES}, ensure_ascii=False)
    got = run_js_json(_RUNNER, what="village house sit", stdin=stdin)
    assert isinstance(got, dict)
    return got


def _reach(house: list[Item]) -> set[tuple[int, int]]:
    """문 앞 첫 칸에서 걸어서 갈 수 있는 방 안 빈칸(방은 x 1~10 · y 2~7) — 게임과 따로 셈한다."""
    solid = set()
    for name, x, y, _ in house:
        w, h = SIZE[name]
        solid |= {(x + i, y + j) for i in range(w) for j in range(h)}
    seen, todo = {DOOR}, [DOOR]
    while todo:
        x, y = todo.pop()
        for cell in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            inside = 1 <= cell[0] <= 10 and 2 <= cell[1] <= 7
            if inside and cell not in solid and cell not in seen:
                seen.add(cell)
                todo.append(cell)
    return seen


def _pairs(ran: dict[str, Any]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    return list(zip(CASES, ran["visits"], strict=True))


def test_the_shown_house_gives_its_seats(ran: dict[str, Any]) -> None:
    """구경하는 집의 의자(한 자리) · 소파(두 자리)가 자리 표이고, 앉으면 po 2 · se 를 보낸다."""
    first = ran["visits"][0]
    assert first["table"] == [[6, 5], [1, 7], [2, 7]]
    for case, got in _pairs(ran):
        want = {"po": 2, "seat": case["seat"], "tile": case["seat"]}
        assert got["sat"] == {**want, "sent": {"po": 2, "se": case["seat"]}}, case["why"]


def test_a_visitor_stands_where_the_door_is_reachable(ran: dict[str, Any]) -> None:
    """앉은 의자 · 소파를 주인이 옮기면 일어서(po · se 지움) 문까지 걸어갈 수 있는 빈칸에
    선다."""
    for case, got in _pairs(ran):
        if case["stays"]:
            continue
        after = got["after"]
        assert (after["po"], after["seat"]) == (0, None), case["why"]
        assert after["sent"] == {"po": None, "se": None}, case["why"]
        assert tuple(after["tile"]) in _reach(case["next"]), case["why"]
        if case["tile"]:
            assert after["tile"] == case["tile"], case["why"]


def test_the_sealed_corner_is_really_sealed() -> None:
    """둘러막힌 경우의 소파 자리 두 칸은 빈칸이지만 문에서 걸어갈 수 없다(가장 가까운 빈칸에
    세우면 갇히는 꼴)."""
    case = CASES[3]
    assert not {(1, 7), (2, 7)} & _reach(case["next"])


def test_other_changes_keep_the_visitor_seated(ran: dict[str, Any]) -> None:
    """다른 가구를 옮기거나 같은 칸에 다른 의자가 오면 앉은 채다."""
    for case, got in _pairs(ran):
        if case["stays"]:
            sent = {"po": 2, "se": case["seat"]}
            want = {"po": 2, "seat": case["seat"], "tile": case["seat"], "sent": sent}
            assert got["after"] == want, case["why"]


def test_a_seat_gone_while_walking_is_not_taken(ran: dict[str, Any]) -> None:
    """걸어가는 사이 주인이 치운 자리에는 앉지 않는다."""
    assert ran["late"]["sat"] is False
    assert ran["late"]["after"]["po"] == 0


def test_my_own_chair_lifted_while_seated(ran: dict[str, Any]) -> None:
    """내가 앉은 의자를 꾸미기로 집으면 일어서 의자 앞 칸에 선다."""
    own = ran["own"]
    assert own["sat"] is True
    assert (own["after"]["po"], own["after"]["tile"]) == (0, [6, 6])
