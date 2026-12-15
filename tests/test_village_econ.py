# Purpose: 텃밭마을의 「오늘」(한국 0시) · 이긴 보상 · 전적 · 출석 도장을 본다.

"""게임 문서의 동전 규칙(`frontend/village/rules/econ.js`)과 「오늘」(`base.js` 의 `today`)을
node 에서 그대로 들여 벡터(`tests/fixtures/community/village_econ.json`)와 견준다. 값 표가 바뀌면
벡터도 함께 고친다.

- **오늘**: 다리가 주는 서버 시각 → PC 시계 차례. 한국 0시에만 바뀐다. 서버 시각을 받은 자리에서는
  PC 시계를 돌려도 그대로다.
- **이긴 보상**: 하루 합 200원 · 보상 번호 하나에 한 번(날이 바뀌어도) · 진 사람이 잃는 것은 없다.
- **출석 도장**: 하루 한 번 · 모두 몇 번째인가로만 덤 · 쉬어도 이어짐 · 창 둘이 같은 날 저마다
  찍으면 하나만 남음.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

from capa_simulation.api import community_games as games
from capa_simulation.api import community_rooms as rooms

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
VECTORS: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "community" / "village_econ.json").read_text(
        encoding="utf-8"
    )
)
KST = timezone(timedelta(hours=9))
# 실제 날의 기준 — 2026-12-15 10:00(한국)
NOON = int(datetime(2026, 12, 15, 10, tzinfo=KST).timestamp() * 1000)

_PRELUDE = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const run = (main) => main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""

_RULES = (
    _PRELUDE
    + r"""
run(async () => {
  const E = await import(input.urls.econ), B = await import(input.urls.base);
  const Save = await import(input.urls.save);
  const V = input.v, DAY = 1000, realNow = Date.now;
  const out = {
    table: E.ECON, edge: input.edges.map(([a, b]) => [B.realDay(a), B.realDay(b)]),
    stamp_pay: V.stamp_pay.map((_, i) => E.stampPay(i + 1)),
    gain: V.gain.map((c) => E.gain(c.coins, c.n)),
    fix_att: V.fix_att.map((c) => E.fixAtt(c.raw, DAY)),
    fix_win: V.fix_win.map((c) => E.fixWin(c.raw, DAY)),
    fix_gs: V.fix_gs.map((c) => E.fixGs(c.raw)),
    days_ahead: V.days_ahead.map((c) => E.daysAhead(c.save, DAY)),
    pay: V.pay.map(({ save, steps }) => {
      const got = steps.map(([rw, g, day]) => E.payWin(save, { rw, g, day }));
      return [got, save.coins, save.win];
    }),
    count: V.count.map(({ gs, steps }) => {
      const save = { gs }; for (const [g, end] of steps) E.countGame(save, g, end); return save.gs;
    }),
    stamp: V.stamp.map(({ save, steps }) => {
      const ops = { take: (d) => E.takeStamp(save, d), shut: (d) => void E.shutStamp(save, d),
        show: (d) => E.stampShow(save.att, d), on: (d) => E.stampOn(save.att, d) };
      const got = steps.map(([k, d]) => ops[k](d) ?? null);
      return [got, save.coins, save.att];
    }),
  };
  // 번호는 마지막 30개
  { const save = { coins: 0 };
    for (let k = 0; k < 40; k++) E.payWin(save, { rw: 'r' + k, g: 'rp', day: DAY + k });
    out.ids = [save.win.ids.length, save.win.ids[0], save.win.ids[29], save.coins]; }

  // 오늘 — 서버 시각 → PC 시계. 던지거나 수가 아니면 PC 시계다
  Date.now = () => input.noon;
  const day = B.today(), reads = {};
  for (const [why, read] of Object.entries({
    server: () => input.noon + 3 * 864e5, none: () => null, nan: () => NaN, text: () => '1',
    boom: () => { throw new Error('막힘'); },
  })) { B.holdClock(read); reads[why] = B.today() - day; }
  B.holdClock(() => input.noon);
  Date.now = () => input.noon + 864e5; reads.pcAhead = B.today() - day;
  B.holdClock(null); reads.unplugged = B.today() - day;
  Date.now = () => input.noon;
  out.today = { day, reads, frame: B.dayNow() };

  // PC 시계가 하루 늦은 사람 — 서버 시각을 먼저 꽂으면 오늘 찍은 도장이 어제로 잘리지 않는다
  const kept = { v: 2, coins: 0, att: { n: 3, d: day, s: day } };
  Date.now = () => input.noon - 864e5;
  const late = (plugged) => {
    B.holdClock(plugged ? () => input.noon : null); const save = Save.fixSave(kept);
    B.holdClock(() => input.noon); return E.takeStamp(save, B.today());
  };
  out.late = [late(false), late(true)]; B.holdClock(null); Date.now = () => input.noon;

  // 저장을 거쳐도 남는다 · v1 에서 옮긴 판은 첫 도장부터 · 뒤 판의 맨 위 칸도 그대로
  const later = { v: 2, coins: 900, att: { n: 7, d: day, s: day }, herd: { day: 1 },
    win: { d: day, sum: 60, ids: ['a'] }, own: ['bow'], farm: { day: 1, t: [], herd: [1] } };
  const back = Save.parseSave(Save.saveText(Save.fixSave(later), 6), 2);
  out.through = { att: back.att, herd: back.herd, win: back.win, own: back.own,
    inner: 'herd' in back.farm, v1: Save.fixSave({ v: 1, coins: 10, att: { n: 3 } }).att };

  // 창 둘이 같은 날 저마다 찍음 — 실제 여는 길 · 쓰는 판정으로
  { const disk = new Map(), KEY = 'person_0001', at = Save.SAVE_PREFIX + KEY;
    const open = () => {
      const o = Save.openSave((k) => disk.get(k) ?? null, KEY); return { save: o.save, gen: o.gen };
    };
    const write = (w, moved) => {
      const cur = Save.parseSave(disk.get(at) ?? null, 2);
      const step = Save.saveStep(moved, Save.genOf(cur), w.gen);
      if (step === 'take') { w.save = Save.fixSave(cur); w.gen = Save.genOf(cur); }
      if (step !== 'write') return step;
      w.gen = Save.nextGen(w.gen, input.noon); disk.set(at, Save.saveText(w.save, w.gen));
      return step;
    };
    write(open(), false); const a = open(), b = open();
    const got = [E.takeStamp(a.save, day), write(a, false), E.takeStamp(b.save, day),
      write(b, false)];
    const c = open(), d = open(); E.takeStamp(c.save, day + 1); write(c, false);
    out.windows = { got, b: [b.save.coins, b.save.att.n], again: E.takeStamp(b.save, day),
      moved: [write(d, true), Save.pullStep(true, true, c.gen, d.gen)] }; }
  Date.now = realNow;
  return out;
});
"""
)


def _urls(**paths: str) -> dict[str, str]:
    return {name: (GAME_DIR / path).as_uri() for name, path in paths.items()}


def _ms(text: str) -> int:
    return round(datetime.fromisoformat(text).timestamp() * 1000)


@pytest.fixture(scope="module")
def rules() -> dict[str, Any]:
    data = {
        "urls": _urls(econ="rules/econ.js", base="base.js", save="rules/save.js"),
        "v": VECTORS,
        "edges": [[_ms(case["a"]), _ms(case["b"])] for case in VECTORS["day_edge"]],
        "noon": NOON,
    }
    got = run_js_json(_RULES, what="village econ", stdin=json.dumps(data, ensure_ascii=False))
    assert isinstance(got, dict)
    return got


def _differ(cases: list[dict[str, Any]], got: list[Any], *keys: str) -> str:
    """기대와 다른 벡터를 `why` 와 함께 한 줄씩 — keys 를 주면 그 칸들을 차례로 묶어 견준다."""
    assert len(got) == len(cases)
    wants = [[case[k] for k in keys] if keys else case["want"] for case in cases]
    return "\n".join(
        f"{case['why']}: 기대 {want!r} · 실제 {value!r}"
        for case, want, value in zip(cases, wants, got, strict=True)
        if value != want
    )


def test_the_value_table_is_one_place(rules: dict[str, Any]) -> None:
    """값 표는 벡터 그대로이고, 보상이 있는 놀이는 허브가 아는 놀이 넷과 같다."""
    assert rules["table"] == VECTORS["table"]
    assert set(rules["table"]["win"]) - {"day"} == set(games.GAMES)
    assert rules["stamp_pay"] == VECTORS["stamp_pay"]
    assert sum(VECTORS["stamp_pay"][:10]) == 1300


def test_the_real_day_turns_at_korean_midnight(rules: dict[str, Any]) -> None:
    start = date(1970, 1, 1)
    for case, (a, b) in zip(VECTORS["day_edge"], rules["edge"], strict=True):
        days = [(datetime.fromisoformat(case[k]).astimezone(KST).date() - start).days for k in "ab"]
        assert [a, b] == days, case["why"]
        assert (a == b) is case["same"], case["why"]


def test_today_asks_the_server_then_the_pc_clock(rules: dict[str, Any]) -> None:
    got = rules["today"]
    assert got["day"] == (date(2026, 12, 15) - date(1970, 1, 1)).days
    assert got["reads"] == {
        "server": 3,
        "none": 0,
        "nan": 0,
        "text": 0,
        "boom": 0,
        "pcAhead": 0,
        "unplugged": 1,
    }
    # 게임 하루(5분)는 이 시각을 보지 않는다
    assert got["frame"] == (NOON - 1767225600000) // 300000


def test_the_clock_is_plugged_before_the_save_is_read(rules: dict[str, Any]) -> None:
    """서버 시각 없이 판을 맞추면 PC 시계가 하루 늦은 사람이 같은 날 또 찍는다."""
    assert rules["late"] == [100, 0]
    entry = (GAME_DIR / "game.js").read_text(encoding="utf-8")
    assert 0 < entry.index("holdClock((") < entry.index("= loadSave()")


def test_broken_fields_go_back_one_by_one(rules: dict[str, Any]) -> None:
    for name in ("fix_att", "fix_win", "fix_gs", "days_ahead", "gain"):
        assert not _differ(VECTORS[name], rules[name]), name


def test_winning_pays_once_and_stops_at_the_day_sum(rules: dict[str, Any]) -> None:
    assert not _differ(VECTORS["pay"], rules["pay"], "want", "coins", "win")
    assert rules["ids"] == [30, "r10", "r39", 800]


def test_the_hub_reward_id_is_one_we_accept() -> None:
    made = rooms._mint()
    assert 1 <= len(made) <= 40
    assert made.isascii() and made.replace("-", "").replace("_", "").isalnum()


def test_games_are_tallied(rules: dict[str, Any]) -> None:
    assert not _differ(VECTORS["count"], rules["count"])


def test_one_stamp_a_day_and_nothing_is_lost_by_resting(rules: dict[str, Any]) -> None:
    assert not _differ(VECTORS["stamp"], rules["stamp"], "want", "coins", "att")


def test_stamps_survive_the_save(rules: dict[str, Any]) -> None:
    """맨 위 칸이라 다시 맞춰도 남는다(`farm` 안에 두면 사라진다). 옮긴 v1 판은 첫 도장부터."""
    got, day = rules["through"], rules["today"]["day"]
    assert got["att"] == {"n": 7, "d": day, "s": day}
    assert got["win"] == {"d": day, "sum": 60, "ids": ["a"]}
    assert (got["herd"], got["own"], got["inner"]) == ({"day": 1}, ["bow"], False)
    assert got["v1"] == {"n": 0, "d": 0, "s": 0}


def test_two_windows_leave_one_stamp(rules: dict[str, Any]) -> None:
    got = rules["windows"]
    assert got["got"] == [100, "write", 100, "take"]
    assert (got["b"], got["again"]) == ([250, 1], 0)
    assert got["moved"] == ["stay", True]
