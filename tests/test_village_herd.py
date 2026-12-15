# Purpose: 텃밭마을 가축 규칙(하루 셈 · 저장 · 사기 · 거두기 · hd 부호 · 우리 · 걸음 · 벌이)을 본다.

"""게임 문서의 가축 규칙(`frontend/village/rules/herd.js` — DOM · 캔버스 · 다리 0, 시각은 인자)을
node 에서 ES 모듈로 들여 벡터(`tests/fixtures/community/village_herd.json`)와 견준다. 기대값은
손으로 셈해 적은 것이고(걸음 자리와 벌이 수는 이 파일 밖에서 따로 셈한 값), 동작이 바뀌면
여기서 빨강이 된다.

- **표**: 종류 차례 · 만드는 날 · 지니는 수 · 먹는 끼 · 단계마다의 상한. 번호가 곧 저장 · 부호다.
- **하루 셈**: 자라기 · 먹기 · 지니는 수 · 쉬기 · 먹이 떨어짐 · 시계 뒤로. 한꺼번에 n일과 하루씩
  n번이 같고(288일까지, 그 뒤로는 바뀔 것이 없음), 날이 지나는 것만으로는 마리 · 자란 날 · 지닌
  것 · 거둔 것이 줄지 않는다.
- **저장 다시 맞추기**: 틀린 칸만 되돌리고 모르는 종류 · 칸은 지킨다. 두 번 해도 같고 받은 것을
  안 고친다.
- **사기 · 거두기 · 팔기**: 단계 상한 · 첫 마리의 집값 · 먹이통에 들어간 끼 · 거둔 수.
- **이웃 칸 `hd`**: 글자 예순넷과 그 밖 글자 · 차례 지킴 · 단계 상한 · 주인과 이웃이 같은 우리.
- **우리 자리**: 농장 폭 셋 × 우리 꼴의 지도를 칸마다.
- **걸음**: 정한 시각의 자리를 못박고(판이 달라도 같은 자리), 게임 하루 치를 0.1초마다 돌려 제 우리
  빈칸만 밟는지 · 튀지 않는지 · 밤에 멈추는지 · 보는 쪽으로 가는지 본다. 이 시험은 PC 시계와 난수를
  부르면 멈추게 해 두고 돈다.
- **시계**: 하루가 바뀌는 때 · 밤이 바탕(`base.js`)의 게임 하루와 같다.
- **벌이**: 벌이 설계가 낸 들르는 꼴 다섯 × 단계 셋의 하루 순벌이와 실제 하루 셈이 1원 안으로 같다.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

from capa_simulation.api.community_rules import presence_bytes

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
VECTORS = Path(__file__).resolve().parent / "fixtures" / "community" / "village_herd.json"
# 농장 북쪽 띠가 시작하는 칸 — 지도의 첫 글자 자리
MAP_X = 11

_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const B = await import(input.urls.base);
  const H = await import(input.urls.herd);
  const V = input.vectors, KIND = H.KINDS.length;
  const copy = (o) => JSON.parse(JSON.stringify(o));
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const stop = (name) => () => { throw new Error(name + ' 을 불렀다'); };
  // 규칙은 시각을 인자로만 받는다 — PC 시계 · 난수 · 기계마다 다를 수 있는 셈을 부르면 멈춘다
  Date.now = stop('Date.now');
  for (const f of ['random', 'sin', 'cos', 'hypot', 'sqrt']) Math[f] = stop('Math.' + f);
  const EPOCH = Date.UTC(2026, 0, 1), DAY = 5 * 60 * 1000;

  const out = {
    kinds: H.KINDS,
    limits: {
      HERD_MAX: H.HERD_MAX, SLOTS: H.SLOTS, FEED_MAX: H.FEED_MAX, FEED_GIFT: H.FEED_GIFT,
      CATCH_UP: H.CATCH_UP, TROUGH: H.TROUGH,
    },
    fresh: H.newHerd(77),
  };
  out.days = V.days.map((c) => {
    const h = copy(c.herd);
    return c.steps.map((s) => ({
      changed: H.herdDays(h, s.to),
      day: h.day, feed: h.feed, list: copy(h.list), goods: [...h.goods],
    }));
  });
  out.fix = V.fix.map((c) => {
    const raw = copy(c.raw), got = H.fixHerd(raw, c.today);
    const herd = copy(got);
    H.herdDays(got, c.today + 300);
    return {
      herd, again: same(H.fixHerd(copy(herd), c.today), herd), kept: same(raw, c.raw),
      root: Object.getPrototypeOf(got) === Object.prototype,
    };
  });

  // 아무 판 — 자란 날 · 남은 날 · 지닌 수 · 먹이가 저마다 다르고 모르는 종류가 섞인다
  const r = B.mulberry32(41), ri = (n) => Math.floor(r() * n);
  const anyHerd = () => {
    const list = Array.from({ length: 1 + ri(11) }, () => {
      const kind = ri(KIND + 1), k = H.KINDS[kind];
      if (!k) return [kind, ri(9), ri(9), ri(9)];
      if (r() < 0.4) return [kind, ri(k.grow), 0, 0];
      const held = ri(k.hold + 1);
      return [kind, k.grow, ri(k.every + 1), held];
    });
    return { day: 0, feed: ri(H.FEED_MAX + 1), list, goods: [ri(5), ri(5), ri(5)] };
  };
  const lump = { herds: 0, longest: 0, differ: 0, shrank: 0, over: 0, strange: 0 };
  const trial = (h, n) => {
    const at_once = copy(h), by_day = copy(h);
    H.herdDays(at_once, n);
    for (let d = 1; d <= n; d++) {
      const was = copy(by_day);
      H.herdDays(by_day, d);
      if (by_day.list.length !== was.list.length || !same(by_day.goods, was.goods)
        || by_day.feed > was.feed || by_day.feed < 0) lump.shrank++;
      by_day.list.forEach((a, i) => {
        const b = was.list[i], k = H.KINDS[b[0]];
        if (!k) { if (!same(a, b)) lump.strange++; return; }
        if (a[0] !== b[0] || a[1] < b[1] || a[3] < b[3]) lump.shrank++;
        if (a[1] > k.grow || a[3] > k.hold || a[2] < 0) lump.over++;
      });
    }
    lump.herds++; lump.longest = Math.max(lump.longest, n);
    if (!same(at_once, by_day)) lump.differ++;
  };
  for (let i = 0; i < 400; i++) trial(anyHerd(), ri(H.CATCH_UP + 1));
  for (let i = 0; i < 40; i++) trial(anyHerd(), H.CATCH_UP + 1 + ri(600));
  out.lump = lump;

  // 사기 · 먹이 · 거두기 · 팔기
  const S = V.shop;
  const fill = (z) => H.KINDS.map((_, kind) => {
    const h = H.newHerd(0);
    let n = 0; while (n < 30 && H.buy(h, kind, z)) n++;
    return { n, room: H.room(h, kind, z), count: H.countOf(h, kind), last: h.list[n - 1] };
  });
  out.stages = S.stages.map((c) => fill(c.z));
  {
    const h = H.newHerd(3), first = H.buy(h, 2, 0), gift = h.feed;
    h.feed = 4; const second = H.buy(h, 0, 0);
    out.gift = { first, gift, second, after: h.feed, list: h.list };
    const bad = copy(h);
    out.bad = { bought: S.bad_kinds.map((k) => H.buy(bad, k, 0)), kept: same(bad, h) };
    const full = { ...H.newHerd(0), list: Array.from({ length: H.SLOTS }, () => [9]) };
    out.full = [H.room(full, 0, 2), H.buy(full, 0, 2), full.list.length];
  }
  out.cost = S.cost.map((c) => (
    H.KINDS.map((_, kind) => H.costOf({ ...H.newHerd(0), list: c.list }, kind, S.price))
  ));
  out.gifts = S.gift.map((c) => {
    const h = { ...H.newHerd(0), feed: c.have, list: copy(c.list) };
    return H.buy(h, 0, 0) && h.feed;
  });
  out.feed = S.feed.map((c) => {
    const h = { ...H.newHerd(0), feed: c.have }, put = H.feed(h, c.n);
    return { put, left: h.feed };
  });
  {
    const h = copy(S.take.herd), got = S.take.at.map((i) => H.take(h, i)), after = copy(h);
    out.take = { got, after, won: H.sellAll(h, S.take.sells), goods: [...h.goods] };
    out.take.again = H.sellAll(h, S.take.sells);
  }

  // 한 마리 보기 — 새끼 · 다 자람 · 지님 · 모르는 종류(뒤 판이 더한 것이라 늘 거짓)
  out.state = [[0, 11, 0, 0], [0, 12, 0, 0], [0, 12, 0, 1], [7, 99, 0, 9]].map((a) => (
    [H.grown(a), H.ready(a)]
  ));

  // hd
  const pair = (list) => list.map((a) => (a === null ? null : [a.kind, a.st]));
  const letters = {};
  const chars = [...B.B64, '!', ' ', '=', '가', '\u0000', '\ud83d'];
  for (const c of chars) {
    const got = H.decHerd(c, 2);
    if (got.length !== 1) throw new Error('한 글자가 한 마리가 아니다');
    if (got[0]) letters[c] = [got[0].kind, got[0].st];
  }
  out.letters = letters;
  out.encode = V.hd.encode.map((c) => H.encHerd({ ...H.newHerd(0), list: c.list }));
  out.decode = V.hd.decode.map((c) => pair(H.decHerd(c.s, c.z)));
  out.open = V.hd.open.map((c) => {
    const mine = H.openOf(c.list), theirs = H.openOf(H.decHerd(H.encHerd({ list: c.list }), 2));
    return { mine: [mine.hen, mine.big], theirs: [theirs.hen, theirs.big] };
  });
  out.round = H.HERD_MAX.map((max, z) => {
    const list = max.flatMap((m, kind) => Array.from({ length: m }, () => [kind, 99, 0, 1]));
    const s = H.encHerd({ list });
    return { s, back: pair(H.decHerd(s, z)), kinds: list.map((a) => a[0]) };
  });

  // 우리 자리 — 칸마다 한 글자
  const shape = (names) => ({ hen: names.includes('hen'), big: names.includes('big') });
  const at = (q, x, y) => x >= q.x && x < q.x + q.w && y >= q.y && y < q.y + q.h;
  out.maps = V.maps.rows.map((c) => {
    const { w } = c, open = shape(c.open), P = H.pens(w), cells = H.penCells(w, open);
    const isGate = (x, y) => ['hen', 'big'].some((id) => at({ ...P[id].gate, w: 1, h: 1 }, x, y));
    const fence = new Set(cells.fence.map(([x, y]) => y * w + x)), rows = [], odd = [];
    for (let y = 0; y < 8; y++) {
      let row = '';
      for (let x = 0; x < w; x++) {
        const i = y * w + x, solid = cells.solid.has(i), inside = H.inPens(w, open, x, y);
        if (solid && !inside) odd.push([x, y]);
        if (fence.has(i) && !solid) odd.push([x, y]);
        const house = at(P.hen.house, x, y) ? 'C' : at(P.big.house, x, y) ? 'O' : '?';
        const trough = x === H.TROUGH.x && y === H.TROUGH.y;
        if (fence.has(i)) row += '+';
        else if (solid) row += trough ? 'U' : house;
        else if (!inside) row += '.';
        else row += isGate(x, y) ? '=' : 'o';
      }
      rows.push(row);
    }
    const low = [...cells.solid].filter((i) => i >= 8 * w || i < 0).length;
    return { rows, odd, low, fences: cells.fence.length, distinct: fence.size };
  });

  // 걸음
  out.walk = V.walk.map((c) => H.walk(c.owner, c.slot, c.kind, c.ms, c.w));
  out.walk_unknown = V.walk_unknown.map((kind) => {
    try { return H.walk('by-1', 0, kind, V.walk[0].ms, 28); } catch (e) { return String(e); }
  });
  const STEP = 100, t0 = Date.UTC(2026, 11, 16, 1);
  out.roam = V.maps.rows.filter((c) => c.open.length).map((c) => {
    const { w } = c, z = V.widths.indexOf(w), open = shape(c.open);
    const solid = H.penCells(w, open).solid, P = H.pens(w);
    const n = { points: 0, blocked: 0, outside: 0, jump: 0, night: 0, stirred: 0, turned: 0 };
    const pose = {}, seen = new Set();
    for (let o = 0; o < 10; o++) H.HERD_MAX[z].forEach((max, kind) => {
      const k = H.KINDS[kind]; if (!open[k.pen]) return;
      for (let i = 0; i < max; i++) {
        let p = null;
        for (let ms = t0 + o * 777000; ms <= t0 + o * 777000 + DAY; ms += STEP) {
          const a = H.walk('by-' + o, kind * 6 + i, kind, ms, w);
          // 발 점이 선 칸 — 발은 칸 위에서 11 아래에 놓인다
          const x = Math.floor(a.x / 16), y = Math.floor((a.y - 4) / 16);
          const { night } = H.awakeClock(ms);
          n.points++; pose[a.pose] = (pose[a.pose] || 0) + 1;
          if (kind === 0 && o === 0 && i === 0) seen.add(y * w + x);
          if (solid.has(y * w + x)) n.blocked++;
          if (!at(P[k.pen].in, x, y)) n.outside++;
          if (night) n.night++;
          if (p) {
            const dx = a.x - p.x, dy = a.y - p.y, far = Math.abs(dx) + Math.abs(dy);
            if (far > (k.speed * STEP) / 1000 + 1e-6) n.jump++;
            if (night && p.night && (far > 0 || a.dir !== p.dir)) n.stirred++;
            const right = [dy >= 0 && !dx, dy <= 0 && !dx, dx <= 0 && !dy, dx >= 0 && !dy];
            const on = a.pose === 'walk' && p.pose === 'walk' && a.dir === p.dir;
            if (on && !right[a.dir]) n.turned++;
          }
          if (night && a.pose !== 'rest') n.stirred++;
          p = { ...a, night };
        }
      }
    });
    return { ...n, pose, seen: seen.size };
  });

  // 시계 — 바탕의 게임 하루와 견준다
  out.clock = V.clock.map((c) => H.awakeClock(EPOCH + c.after));
  out.clock_differ = [];
  out.clock_seen = 0;
  for (const day of [0, 1, 37, 288, 100000, 123457]) {
    for (const f of [0, 1, 60000, 149999, 224999, 225000, 225001, 299999]) {
      const ms = EPOCH + day * DAY + f;
      Date.now = () => ms;
      const a = H.awakeClock(ms);
      out.clock_seen++;
      if (a.day !== B.dayNow() || a.day !== day || a.night !== (B.gameHour() >= 21)) {
        out.clock_differ.push([day, f]);
      }
    }
  }
  Date.now = stop('Date.now');

  // 벌이 — 들르는 꼴마다 평일에 머문 게임 날을 짓고 그날마다 거두고 팔고 먹이통을 채운다
  const E = V.econ, HOUR = 3600e3, KST = 9 * HOUR;
  const every20 = Array.from({ length: 27 }, (_, i) => [9 + i / 3, 0.05, 1]);
  const visits = (sit) => {
    const rnd = B.mulberry32(E.seed), days = [];
    for (let i = 0, wd = 0; wd < E.days; i++) {
      const base = Date.UTC(2027, 0, 4) - KST + i * 24 * HOUR;
      const dow = new Date(base + KST).getUTCDay();
      if (dow === 0 || dow === 6) continue;
      wd++;
      for (const [h, sway, min] of sit) {
        const from = base + (h + (rnd() - 0.5) * 2 * sway) * HOUR, to = from + min * 60e3;
        for (let d = H.awakeClock(from).day; EPOCH + d * DAY < to; d++) days.push(d);
      }
    }
    return days;
  };
  const earn = (days, max) => {
    const h = H.newHerd(days[0]);
    max.forEach((m, kind) => {
      for (let i = 0; i < m; i++) h.list.push([kind, H.KINDS[kind].grow, 0, 0]);
    });
    H.feed(h, H.FEED_MAX);
    let gross = 0, meals = 0;
    for (const d of days) {
      H.herdDays(h, d);
      h.list.forEach((_, i) => H.take(h, i));
      gross += H.sellAll(h, E.sells); meals += H.feed(h, H.FEED_MAX);
    }
    return { gross, meals, won: gross - meals * E.meal };
  };
  out.econ = E.who.map((c) => {
    const days = visits(c.sit === 'every20' ? every20 : c.sit);
    return E.full.map((max) => earn(days, max).won / E.days);
  });
  out.all_day = earn(Array.from({ length: H.CATCH_UP + 1 }, (_, d) => d), E.full[0]);
  return out;
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""


def _read() -> dict[str, Any]:
    data = json.loads(VECTORS.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    # 단계마다의 농장 장면 폭 — 지도의 차례(0 · 1 · 2단계)
    data["widths"] = sorted({row["w"] for row in data["maps"]["rows"]})
    return data


HERD = _read()


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    urls = {
        "base": (GAME_DIR / "base.js").as_uri(),
        "herd": (GAME_DIR / "rules" / "herd.js").as_uri(),
    }
    out = run_js_json(
        _RUNNER,
        what="텃밭마을 가축 규칙",
        stdin=json.dumps({"urls": urls, "vectors": HERD}),
    )
    assert isinstance(out, dict)
    return out


def _each(cases: list[dict[str, Any]], got: list[Any], key: str = "want") -> None:
    assert len(got) == len(cases) > 0
    wrong = [
        f"{case['why']}: {value!r} ≠ {case[key]!r}"
        for case, value in zip(cases, got, strict=True)
        if value != case[key]
    ]
    assert not wrong, wrong


def test_the_table_is_the_agreed_one(ran: dict[str, Any]) -> None:
    """번호가 곧 저장 · 부호라 차례가 바뀌면 남의 양이 닭이 된다. 값(돈)은 이 표에 없다."""
    assert ran["kinds"] == HERD["kinds"]
    assert ran["limits"] == HERD["limits"]
    assert ran["fresh"] == {"day": 77, "feed": 0, "list": [], "goods": [0, 0, 0]}
    assert ran["state"] == [[False, False], [True, False], [True, True], [False, False]]


def test_a_day_grows_feeds_and_rests(ran: dict[str, Any]) -> None:
    for case, steps in zip(HERD["days"], ran["days"], strict=True):
        for want, got in zip(case["steps"], steps, strict=True):
            label = f"{case['why']} — {want['to']}일"
            full = {
                "changed": want["changed"],
                "day": want["to"],
                "feed": want["feed"],
                "list": want["list"],
                "goods": case["herd"]["goods"],
            }
            assert got == full, label


def test_many_days_at_once_equal_day_by_day(ran: dict[str, Any]) -> None:
    lump = ran["lump"]
    assert lump["herds"] == 440
    # 한 번에 따라잡는 날(288)을 넘긴 판도 하루씩 센 것과 같다 — 그 앞에서 이미 바뀔 것이 없다
    assert lump["longest"] > HERD["limits"]["CATCH_UP"]
    assert lump["differ"] == 0


def test_passing_days_never_take_anything_away(ran: dict[str, Any]) -> None:
    """죽음 · 줄어듦 · 벌이 없다 — 날이 지나 주는 것은 먹이통의 끼뿐이다."""
    lump = ran["lump"]
    assert (lump["shrank"], lump["over"], lump["strange"]) == (0, 0, 0)


def test_a_saved_herd_is_put_right_cell_by_cell(ran: dict[str, Any]) -> None:
    _each(HERD["fix"], [got["herd"] for got in ran["fix"]])
    for case, got in zip(HERD["fix"], ran["fix"], strict=True):
        assert got["again"], f"두 번 맞추면 달라짐: {case['why']}"
        assert got["kept"], f"받은 판을 고침: {case['why']}"
        assert got["root"], f"물건 뿌리가 바뀜: {case['why']}"


def test_a_stage_limits_how_many_can_be_bought(ran: dict[str, Any]) -> None:
    for case, rows in zip(HERD["shop"]["stages"], ran["stages"], strict=True):
        assert [row["n"] for row in rows] == case["max"], case["z"]
        for kind, row in enumerate(rows):
            assert row["room"] is False
            assert row["count"] == row["n"]
            assert row["last"] == [kind, 0, 0, 0]
    assert ran["full"] == [False, False, HERD["limits"]["SLOTS"]]
    assert ran["bad"] == {"bought": [False] * len(HERD["shop"]["bad_kinds"]), "kept": True}


def test_the_first_animal_brings_feed_and_the_pen_price(ran: dict[str, Any]) -> None:
    gift = HERD["limits"]["FEED_GIFT"]
    assert ran["gift"] == {
        "first": True,
        "gift": gift,
        "second": True,
        "after": 4,
        "list": [[2, 0, 0, 0], [0, 0, 0, 0]],
    }
    _each(HERD["shop"]["cost"], ran["cost"])


def test_the_gift_only_tops_up_the_trough(ran: dict[str, Any]) -> None:
    """첫 동물의 먹이 선물은 그만큼까지 채울 뿐 이미 든 것에 더하지 않는다."""
    _each(HERD["shop"]["gift"], ran["gifts"], "left")


def test_feed_goes_in_up_to_the_trough(ran: dict[str, Any]) -> None:
    cases = HERD["shop"]["feed"]
    want = [{"put": case["put"], "left": case["left"]} for case in cases]
    assert ran["feed"] == want


def test_taking_and_selling_moves_everything_once(ran: dict[str, Any]) -> None:
    case = HERD["shop"]["take"]
    assert ran["take"] == {
        "got": case["got"],
        "after": case["after"],
        "won": case["won"],
        "goods": case["goods"],
        "again": 0,
    }


def test_neighbours_read_one_letter_per_animal(ran: dict[str, Any]) -> None:
    hd = HERD["hd"]
    assert ran["letters"] == hd["letters"]
    _each(hd["encode"], ran["encode"])
    _each(hd["decode"], ran["decode"])
    for max_by_kind, row in zip(HERD["limits"]["HERD_MAX"], ran["round"], strict=True):
        assert len(row["s"]) == sum(max_by_kind)
        assert row["back"] == [[kind, 2] for kind in row["kinds"]]
    # 가득(열한 마리)이어도 이웃에게 더 가는 것은 스무 바이트 아래
    most = ran["round"][-1]["s"]
    assert presence_bytes({"x": 1, "hd": most}) - presence_bytes({"x": 1}) < 20


def test_owner_and_neighbour_see_the_same_pens(ran: dict[str, Any]) -> None:
    cases = HERD["hd"]["open"]
    _each(cases, [row["mine"] for row in ran["open"]])
    _each(cases, [row["theirs"] for row in ran["open"]])


def test_the_pens_stand_where_the_map_says(ran: dict[str, Any]) -> None:
    for case, got in zip(HERD["maps"]["rows"], ran["maps"], strict=True):
        w, label = case["w"], f"폭 {case['w']} · {case['open']}"
        empty = "." * w
        want = [empty]
        want += ["." * MAP_X + row + "." for row in case["rows"]]
        want += [empty, empty]
        assert got["rows"] == want, label
        assert (got["odd"], got["low"]) == ([], 0), label
        assert got["fences"] == got["distinct"] == "".join(case["rows"]).count("+"), label


def test_every_screen_puts_an_animal_at_the_same_place(ran: dict[str, Any]) -> None:
    for case, got in zip(HERD["walk"], ran["walk"], strict=True):
        want = copy.deepcopy(case["want"])
        assert got.pop("x") == pytest.approx(want.pop("x"), abs=1e-9), case["why"]
        assert got.pop("y") == pytest.approx(want.pop("y"), abs=1e-9), case["why"]
        assert got == want, case["why"]


def test_an_unknown_kind_has_no_place(ran: dict[str, Any]) -> None:
    """뒤 판이 더한 종류는 목록에 남는다 — 걸음을 물으면 멈추지 않고 자리가 없다(null)."""
    assert ran["walk_unknown"] == [None] * len(HERD["walk_unknown"])


def test_animals_walk_only_on_free_cells_of_their_pen(ran: dict[str, Any]) -> None:
    shapes = [row for row in HERD["maps"]["rows"] if row["open"]]
    assert len(shapes) == 9
    for shape, got in zip(shapes, ran["roam"], strict=True):
        label = f"폭 {shape['w']} · {shape['open']}"
        assert got["points"] > 20_000, label
        bad = {key: got[key] for key in ("blocked", "outside", "jump", "stirred", "turned")}
        assert bad == {"blocked": 0, "outside": 0, "jump": 0, "stirred": 0, "turned": 0}, label
        # 하루의 4분의 1은 밤이고, 깨어서는 걷고 · 서고 · 뜯고 · 엎드린다
        assert got["night"] / got["points"] == pytest.approx(0.25, abs=0.01), label
        assert set(got["pose"]) == {"walk", "stand", "eat", "rest"}, label
        assert got["pose"]["walk"] / got["points"] > 0.05, label
        if "hen" in shape["open"]:
            assert got["seen"] >= 8, label


def test_the_day_turns_with_the_game_clock(ran: dict[str, Any]) -> None:
    _each(HERD["clock"], ran["clock"])
    assert ran["clock_seen"] == 48
    assert ran["clock_differ"] == []


def test_the_income_is_the_planned_one(ran: dict[str, Any]) -> None:
    econ = HERD["econ"]
    assert econ["full"] == HERD["limits"]["HERD_MAX"]
    for case, got in zip(econ["who"], ran["econ"], strict=True):
        for stage, (want, won) in enumerate(zip(case["won"], got, strict=True)):
            assert won == pytest.approx(want, abs=1), f"{case['who']} · {stage}단계"
    assert ran["all_day"] == econ["all_day"]
