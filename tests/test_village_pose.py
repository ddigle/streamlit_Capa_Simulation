# Purpose: 텃밭마을 앉기 규칙(자리 표 · 찾기 · 자세 po · se · 바닥 칸 · 다툼)과 마을 자리 표를 본다.

"""게임 문서의 앉기 규칙(`frontend/village/rules/pose.js` — DOM · 캔버스 · 다리 0)을 node 에서
ES 모듈로 들여 벡터(`tests/fixtures/community/village_pose.json`)와 견준다. 기대값은 JS 와 따로
셈해 적은 것이라 동작이 바뀌면 여기서 빨강이 된다(고친 동작이 맞으면 저장소 밖 하네스 곁
`gen_pose_vectors.py` 로 벡터를 다시 짓는다 — 마을 자리 표 · 가구 자리는 그 스크립트에 손으로
적은 기대값이다). 지은 마을 장면의 자리가 물건 위 · 걸을 수 있는 칸 앞에 있는지도 본다.

- **자리 표**: 자리 꼴(칸 · 보는 쪽 · 갈래 · 엉덩이 점 · 일어설 칸 · 탁자 번호) · 긴 의자 ·
  분수 가장자리 · 놀이 탁자의 걸상 · 그네 · 집 가구(가구 표의 `seat` — 뒤집은 가구 포함)
  자리와 앉은 그림을 놓는 발 점.
- **놀이 탁자**: 같은 탁자 번호를 단 걸상은 둘이고 서로 마주 본다 — 맞은편은 번호로 찾는다.
- **그네 흔들림**: 시각(`Date.now()`)과 자리 칸으로만 정해져 모두에게 같은 때 같은 만큼이다.
- **마을 자리 표**: `scenes.js` 의 `buildVillage` 를 node 에서 지어(그림은 빈 자리) 나온 자리
  표를 못박고, 자리마다 칸이 막힌 물건 칸 · 일어설 칸이 걸을 수 있고 출구 · 우편함 자리가
  아니며 바닥 앉기도 되는 칸인지, 갈래 · 보는 쪽이 앉은 그림이 있는 것인지 본다.
- **자리 찾기 · 받은 자세**: 누른 칸 · 둘레 칸에서 자리 찾기(앉아 보이는 자리 빼기)와 받은
  `po` · `se` 판정(꼴이 틀리거나 표에 없는 칸이면 서 있음).
- **presence 칸 po · se**: 보낼 칸(`poseFields` — 서 있으면 둘 다 null 로 받는 쪽 칸을 지움)과
  받은 칸 거름(`poseIn` — 모르는 po 는 서 있음, se 는 장면 안 정수 칸 둘일 때만). 12-14 판 손님의
  presence(칸 열셋 — po · se 없음)는 서 있음이다.
- **바닥 앉기 칸**: 걸을 수 있는 칸에서 출구 · 우편함 자리 · 밭 칸 · 집 문 앞 칸을 뺀다.
- **다툼**: `hash(by | 자리 열쇠)` 가 가장 작은 사람 하나 — 셋이 쥐면 차례와 상관없이 하나만,
  같은 셋이라도 자리마다 남는 사람이 바뀐다, 꼴이 틀린 것은 버린다.

앉은 그림의 사람 상자(`personBox` 의 자세)는 `test_village_rules.py` 의 사람 상자 벡터에 있고,
그림이 실제로 맞는지(모든 모습 × 자세 × 방향)는 저장소 밖 하네스(`people_sit.py`)가 본다.
"""

from __future__ import annotations

import itertools
import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

PROJECT_ROOT = Path(__file__).resolve().parents[1]
GAME_DIR = PROJECT_ROOT / "frontend" / "village"
VECTORS = Path(__file__).resolve().parent / "fixtures" / "community" / "village_pose.json"

_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const Q = await import(input.urls.pose);
  const L = await import(input.urls.look);
  const H = await import(input.urls.house);
  const { ART } = await import(input.urls.state);
  const SC = await import(input.urls.scenes);
  const V = input.vectors;
  const plain = (s) => (s === null ? null : JSON.parse(JSON.stringify(s)));
  const items = (rows) => rows.map(([t, x, y, r]) => ({ t, x, y, r }));
  const keyOf = (s) => (s === null ? null : Q.seatKey(s.x, s.y));
  // 마을을 짓는다 — 그림은 쓰지 않으니 나무 그림 자리만 채운다
  ART.tree = [null, null, null];
  const village = SC.buildVillage();
  const vat = {
    w: village.w, h: village.h, blocked: (x, y) => SC.blockedIn(village, x, y),
    exits: village.exits, mail: village.mailSlots, field: null, door: [],
  };
  const mail = (x, y) => village.mailSlots.some(([a, b]) => a === x && b === y);
  const named = (seats) => (
    seats === 'village' ? village.seats : seats.map((a) => Q.makeSeat(...a))
  );
  const grid = (f) => {
    const blocked = new Set(f.blocked.map(([x, y]) => x + ',' + y));
    return {
      w: f.w, h: f.h, blocked: (x, y) => blocked.has(x + ',' + y),
      exits: f.exits, mail: f.mail, field: f.field, door: f.door,
    };
  };
  const at = grid(V.floor.at);
  return {
    consts: { PO: Q.PO, SEAT_KINDS: Q.SEAT_KINDS, SIT: L.SIT },
    make: V.make.map((c) => plain(Q.makeSeat(...c.args))),
    foot: V.make.map((c) => Q.seatFoot(Q.makeSeat(...c.args))),
    bench: V.bench.map((c) => plain(Q.benchSeats(...c.args))),
    rim: V.rim.map((c) => plain(Q.rimSeats(...c.args))),
    stool: V.stool.map((c) => plain(Q.stoolSeats(...c.args))),
    swing: V.swing.map((c) => plain(Q.swingSeats(...c.args))),
    sway: V.sway.map((c) => Q.swingSway(c.now, c.x)),
    house: V.house.map((c) => plain(Q.houseSeats({ items: items(c.items) }))),
    default_house: plain(Q.houseSeats(H.defaultHouse())),
    furniture: H.FURN.filter((f) => f.seat).map((f) => [f.id, f.w, f.h, f.seat]),
    village: {
      seats: plain(village.seats),
      fit: village.seats.map((s) => ({
        key: Q.seatKey(s.x, s.y),
        solid: !!village.solid[s.y * village.w + s.x],
        stand_walk: !SC.blockedIn(village, ...s.stand),
        stand_near: Math.abs(s.stand[0] - s.x) + Math.abs(s.stand[1] - s.y) === 1,
        stand_exit: !!SC.onExit(village, ...s.stand),
        stand_mail: mail(...s.stand),
        stand_floor: Q.floorOk(vat, ...s.stand),
        art: L.SIT[Q.PO.SEAT].dirs.includes(s.dir),
      })),
      kinds_known: village.seats.every((s) => Q.SEAT_KINDS.includes(s.kind)),
    },
    find: V.find.map((c) => keyOf(Q.findSeat(named(c.seats), c.x, c.y))),
    near: V.near.map((c) => {
      const taken = c.taken === null ? undefined : new Set(c.taken);
      return keyOf(Q.seatNear(named(c.seats), c.mx, c.my, c.dir, taken));
    }),
    read: V.read.map((c) => {
      const r = Q.readPose(c.po, c.se, named(c.seats));
      return { po: r.po, seat: keyOf(r.seat) };
    }),
    floor: V.floor.cases.map((c) => Q.floorOk(at, c.x, c.y)),
    pose_fields: V.pose_fields.map((c) => Q.poseFields(c.po, c.seat && Q.makeSeat(...c.seat))),
    pose_in: V.pose_in.map((c) => Q.poseIn(c.r, c.w, c.h)),
    pose_round: V.pose_fields.map((c) => Q.poseIn(c.want, 40, 30)),
    hash: V.hash.map((c) => Q.seatHash(c.by, c.key)),
    winner: V.winner.map((c) => Q.seatWinner(c.key, c.bys)),
    settle: V.settle.map((c) => Object.fromEntries(Q.settleSeats(c.claims))),
    orders: V.orders.map((c) => c.perms.map((bys) => Q.seatWinner(c.key, bys))),
    spread: V.spread.keys.map((key) => Q.seatWinner(key, V.spread.bys)),
  };
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""


def _read() -> dict[str, Any]:
    data = json.loads(VECTORS.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    # 차례 바꿈 셋 — 같은 사람 셋의 모든 차례(벡터에는 사람만 적는다)
    for case in data["orders"]:
        case["perms"] = [list(p) for p in itertools.permutations(case["bys"])]
    return data


POSE = _read()


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 벡터를 지금 규칙 · 지은 마을에 돌린 값."""
    urls = {
        "pose": (GAME_DIR / "rules" / "pose.js").as_uri(),
        "look": (GAME_DIR / "rules" / "look.js").as_uri(),
        "house": (GAME_DIR / "rules" / "house.js").as_uri(),
        "state": (GAME_DIR / "state.js").as_uri(),
        "scenes": (GAME_DIR / "scenes.js").as_uri(),
    }
    stdin = {"urls": urls, "vectors": POSE}
    got = run_js_json(_RUNNER, what="village pose", stdin=json.dumps(stdin, ensure_ascii=False))
    assert isinstance(got, dict)
    return got


def _differ(cases: list[dict[str, Any]], got: list[Any]) -> str:
    """기대와 다른 벡터를 `why` 와 함께 한 줄씩."""
    assert len(got) == len(cases)
    return "\n".join(
        f"{case['why']}: 기대 {case['want']!r} · 실제 {value!r}"
        for case, value in zip(cases, got, strict=True)
        if value != case["want"]
    )


def test_pose_numbers_and_sitting_art_are_pinned(ran: dict[str, Any]) -> None:
    """자세 번호(presence po) · 자리 갈래 · 앉은 그림 치수(머리 내림 · 엉덩이 높이 · 그림이
    있는 방향)."""
    assert ran["consts"] == POSE["consts"]


def test_a_seat_record(ran: dict[str, Any]) -> None:
    """자리 꼴 — 엉덩이 점은 칸 가운데 · 칸 맨 아래 줄에서 hip 만큼 위, 일어설 칸은 보는 쪽 앞
    칸(앞이 막힌 걸상은 따로 준 칸), 그림을 놓는 발 점은 칸 맨 아래 줄(자리 물건이 그리는
    차례 y 보다 1 아래 — 물건보다 앞에 보임)."""
    assert not _differ(POSE["make"], ran["make"])
    hip = POSE["consts"]["SIT"]["2"]["hip"]
    for case, foot in zip(POSE["make"], ran["foot"], strict=True):
        seat = case["want"]
        bottom = [seat["x"] * 16 + 8, seat["y"] * 16 + 15]
        assert foot == [seat["px"], seat["py"] + hip] == bottom, case["why"]


def test_bench_rim_and_house_seats(ran: dict[str, Any]) -> None:
    """긴 의자 · 분수 가장자리 · 집 가구 자리 — 가구 표의 seat(의자 하나 · 소파 둘), 뒤집은
    소파는 자리 차례가 바뀌고, seat 가 없거나 모르는 가구는 자리 없음. 놀이 탁자 걸상 둘은
    탁자를 사이에 두고 마주 보고, 그네는 기둥 사이 두 칸이다."""
    assert not _differ(POSE["bench"], ran["bench"])
    assert not _differ(POSE["rim"], ran["rim"])
    assert not _differ(POSE["stool"], ran["stool"])
    assert not _differ(POSE["swing"], ran["swing"])
    assert not _differ(POSE["house"], ran["house"])
    assert ran["furniture"] == POSE["furniture"]
    assert ran["default_house"] == POSE["default_house"]


def test_the_village_seat_table(ran: dict[str, Any]) -> None:
    """지은 마을의 자리 표 — 광장(분수 가장자리 둘 · 긴 의자 넷의 여덟) · 놀이 마당(걸상 여덟 ·
    긴 의자 넷의 여덟 · 그네 둘). 자리 칸은 막힌 물건 칸이고, 일어설 칸은 바로 곁이며 걸을 수
    있고 출구 · 우편함 자리가 아니며 바닥 앉기도 되는 칸, 갈래 · 보는 쪽은
    앉은 그림이 있는 것, 자리 열쇠는 겹치지 않는다."""
    village = ran["village"]
    assert village["seats"] == POSE["village"]
    assert village["kinds_known"]
    keys = [fit["key"] for fit in village["fit"]]
    assert len(set(keys)) == len(keys)
    bad = [
        fit
        for fit in village["fit"]
        if not (fit["solid"] and fit["stand_walk"] and fit["art"] and fit["stand_floor"])
        or not fit["stand_near"]
        or fit["stand_exit"]
        or fit["stand_mail"]
    ]
    assert not bad, bad
    kinds = [s["kind"] for s in village["seats"]]
    assert {k: kinds.count(k) for k in kinds} == {"rim": 2, "bench": 16, "stool": 8, "swing": 2}


def test_stools_of_one_table_face_each_other(ran: dict[str, Any]) -> None:
    """놀이 탁자 번호는 1부터 하나씩이고 걸상에만 있다 — 한 번호의 자리는 꼭 둘이며, 같은 줄에서
    탁자 두 칸을 사이에 두고 왼쪽은 오른쪽을 · 오른쪽은 왼쪽을 본다."""
    tables: dict[int, list[dict[str, Any]]] = {}
    for seat in ran["village"]["seats"]:
        assert (seat["table"] is not None) == (seat["kind"] == "stool"), seat
        if seat["table"] is not None:
            tables.setdefault(seat["table"], []).append(seat)
    assert sorted(tables) == [1, 2, 3, 4]
    for pair in tables.values():
        left, right = sorted(pair, key=lambda s: int(s["x"]))
        assert (left["dir"], right["dir"]) == (3, 2)
        assert (right["x"] - left["x"], left["y"]) == (3, right["y"])


def test_a_swing_moves_by_the_clock(ran: dict[str, Any]) -> None:
    """그네가 흔들린 점 — 시각과 자리 칸으로만 정해져 누가 언제 들어와도 같다. 나란한 두 그네는
    같은 때 반대쪽에 있다."""
    assert not _differ(POSE["sway"], ran["sway"])


def test_finding_a_seat(ran: dict[str, Any]) -> None:
    """누른 칸의 자리 · Space · E 로 앉을 자리(보는 쪽 앞 칸 먼저, 둘레 한 칸 안 가장 가까운
    자리, 앉아 보이는 자리 빼기)."""
    assert not _differ(POSE["find"], ran["find"])
    assert not _differ(POSE["near"], ran["near"])


def test_a_received_pose_is_checked(ran: dict[str, Any]) -> None:
    """받은 po · se — 바닥은 그대로, 자리는 se 가 그 장면 자리 표의 칸일 때만, 꼴이 틀리면
    서 있음."""
    assert not _differ(POSE["read"], ran["read"])


def test_presence_pose_fields(ran: dict[str, Any]) -> None:
    """보낼 po · se — 자리면 po 2 · se 자리 칸, 바닥이면 po 1 · se 지움, 서 있으면(자리가 없는 자리
    앉음 포함) 둘 다 null 로 지움. 보낸 칸을 받는 쪽이 거르면 같은 자세가 된다."""
    assert not _differ(POSE["pose_fields"], ran["pose_fields"])
    for case, back in zip(POSE["pose_fields"], ran["pose_round"], strict=True):
        assert back == {"po": case["want"]["po"] or 0, "se": case["want"]["se"]}, case["why"]


def test_a_received_presence_pose_is_filtered(ran: dict[str, Any]) -> None:
    """받은 presence 의 po · se — 12-14 판(칸 열셋) · 모르는 po 는 서 있음, se 는 po 2 이고 장면 안
    정수 칸 둘일 때만(자리 표 대조는 그릴 때 `readPose`)."""
    assert not _differ(POSE["pose_in"], ran["pose_in"])
    legacy = POSE["pose_in"][0]
    assert "po" not in legacy["r"] and "se" not in legacy["r"] and len(legacy["r"]) == 13
    assert legacy["want"] == {"po": 0, "se": None}


def test_floor_sitting_cells(ran: dict[str, Any]) -> None:
    """바닥 앉기 — 걸을 수 있는 칸에서 출구 · 우편함 자리 · 밭 칸 · 집 문 앞 칸 · 장면 밖 ·
    정수 아닌 칸을 뺀다."""
    assert not _differ(POSE["floor"]["cases"], ran["floor"])


def test_seat_contention(ran: dict[str, Any]) -> None:
    """다툼 — hash(by | 자리 열쇠)(FNV-1a 32비트) 못박음, 남는 사람 하나 · 꼴이 틀린 by 는
    버림, 한 사람은 처음 쥔 자리 하나만."""
    assert not _differ(POSE["hash"], ran["hash"])
    assert not _differ(POSE["winner"], ran["winner"])
    assert not _differ(POSE["settle"], ran["settle"])


def test_three_on_one_seat_leave_one_whatever_the_order(ran: dict[str, Any]) -> None:
    """셋이 한 자리를 쥐면 쥔 차례(모든 차례 바꿈)와 상관없이 같은 한 사람만 남는다 — 손님마다
    받은 차례가 달라도 같은 답."""
    for case, winners in zip(POSE["orders"], ran["orders"], strict=True):
        assert len(winners) == 6
        assert set(winners) == {case["want"]}, case["why"]
        assert case["want"] in case["bys"]


def test_the_same_people_do_not_always_win(ran: dict[str, Any]) -> None:
    """같은 셋이 여러 자리를 다투면 자리마다 남는 사람이 바뀐다 — by 차례만으로 가르면 늘 같은
    사람이 이긴다."""
    spread = POSE["spread"]
    assert ran["spread"] == spread["want"]
    assert len(set(ran["spread"])) > 1
    assert set(ran["spread"]) <= set(spread["bys"])
