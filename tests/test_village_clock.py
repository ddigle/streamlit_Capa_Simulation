# Purpose: 텃밭마을의 게임 하루가 서버 시각으로 가고, 시계가 흔들려도 한 번만 넘어가는지 지킨다.

"""게임 문서(`frontend/village/`)를 node 에서 그대로 들여 PC 시계와 서버 시각을 따로 돌려 본다.
화면 · 부모 다리의 흉내와 가짜 부품은 `test_village_places.py` 의 것이다.

- **읽는 시계**(`base.js` `nowMs`): 서버 시각이 있으면 그것, 없거나 못 읽으면 PC 시계다. 없을 때의
  날 · 시각은 벽시계로 셈한 것과 같다.
- **흔들림**: 서버의 답마다 시각이 조금 앞뒤로 맞는다. 1분 안쪽으로 뒤로 가면 멈춰 기다려 하루의
  경계에서 밭 · 가축이 두 번 자라지 않고, 더 뒤로 가면(하루 앞서 있던 PC) 곧바로 따른다.
- **PC 시계를 돌려도**: 서버 시각이 있으면 밭도 가축도 안 자라고, 늦은 PC 로 열어도 판의 날이 안
  깎인다.
- 출석 · 보상의 날(`today`)과 그네는 이 멈춤을 안 탄다 — `today` 의 시각 고르기는
  `test_village_econ.py` 가 본다.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest
from test_village_places import _SPIES, _play

EPOCH = int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
DAY_MS = 300_000

# PC 시계(pc)와 서버 시각(srv — 함수면 부른 값)을 손으로 돌린다. at(날, 밀리초) 는 그 게임 하루의 때
_HANDS = (
    _SPIES
    + r"""
  const { base: B } = g, E = Date.UTC(2026, 0, 1), D = 700, out = {};
  const at = (day, ms = 0) => E + day * 3e5 + ms, pc = (ms) => { wall = ms; };
  let srv = null; const plug = () => B.holdClock(() => (typeof srv === 'function' ? srv() : srv));
  const seen = () => [B.nowMs(), B.dayNow(), B.clockText(), B.gameHour()];
"""
)

_READS = (
    _HANDS
    + r"""
  // 서버 시각이 없을 때 — 꽂지 않음 · 값 없음 · 수가 아님 · 던짐
  const times = [at(D), at(D, 1), at(D, 149999), at(D, 299999), at(D + 1), at(D + 40, 77777)];
  const asPc = (ms) => { pc(ms); return seen(); }; let shift = 0; out.bare = {};
  for (const [why, v] of Object.entries({ unplugged: undefined, none: null, nan: NaN, text: '1',
    boom: () => { throw new Error('막힘'); } })) {
    if (v === undefined) B.holdClock(null); else { srv = v; plug(); }
    out.bare[why] = times.map((ms) => asPc(ms + shift * 3e5)); shift += 100;
  }
  // 있을 때 — PC 시계는 안 본다
  plug(); const T = at(D + 1000, 60000), DAY = 864e5;
  out.plugged = [0, DAY, -DAY, 3e5, 7].map((off) => { pc(T + off); srv = T; return seen(); });
  // 하루의 경계에서 0.3초 흔들림 → 멈췄다 따라잡음
  const step = (ms) => { srv = at(D + 1001, ms); const s = seen(); return [s[0] - at(D + 1001),
    s[1] - D, s[2]]; };
  out.wobble = [-100, 100, -200, 50, 101, 4000].map(step);
  // 어디까지 멈추나
  out.edge = [[2e5, 2e5 - 59999], [3e5, 3e5 - 60000]].map(([a, b]) => [step(a)[0], step(b)[0]]);
  // 하루 앞선 PC 로 세다 서버 시각이 온다 → 바로 그 시각이고, 서 있지 않는다
  srv = null; pc(at(D + 2000) + DAY); const ahead = B.dayNow() - D;
  srv = at(D + 2000, 1000); const came = [B.dayNow() - D, B.nowMs() - at(D + 2000)];
  srv += 1500; out.late = [ahead, ...came, B.nowMs() - at(D + 2000)];
  // 출석의 날은 멈추지 않고, 그네는 PC 시계로 흔들린다
  const noon = Date.UTC(2031, 5, 1, 15); srv = noon; const day = B.today(), was = B.dayNow();
  srv = noon - 1; out.today = [B.today() - day, B.dayNow() - was];
  const sway = (ms) => { pc(ms); return g.sit.swayOf({ kind: 'swing', x: 4 }); };
  out.sway = new Set([0, 300, 600, 900, 1200, 1500].map((ms) => sway(at(D, ms)))).size;
  return out;
"""
)

_GROWS = (
    _HANDS
    + r"""
  const { farm: Fa, saves: Sv } = g, morning = [];
  UI.sys = (t) => { if (t.includes('아침')) morning.push(t); };
  // 비가 이틀 이어지는 때 — 하루를 두 번 세면 젖은 칸이 한 번 더 자란다
  let R = D; while (![0, 1, 2].every((k) => B.weatherOf(R + k) === 'rain')) R++;
  const plant = (day) => {
    S.save = g.save(0, { herd: { day, feed: 5, list: [[0, 1, 0, 0]], goods: [0, 0, 0] } });
    Object.assign(S.save.farm, { day, t: S.save.farm.t.map((_, i) => (i ? 0 : Fa.mkTile(1, 1, 0,
      0))) });
    S.dirty = S.hand = false; log = []; morning.length = 0;
  };
  const grown = () => [S.save.farm.day - R, Fa.tStage(S.save.farm.t[0]),
    S.save.herd.list[0][1], morning.length, called('day').filter((a) => a === 'f').length,
    S.dirty, S.hand];
  plug(); srv = at(R, 299000); pc(srv); plant(R); Dr.checkDay(); out.eve = grown();
  // 경계를 넘자마자 서버의 답이 0.3초 앞 시각으로 맞춘다 — 0.5초마다 세는 동안
  log = []; for (const ms of [100, -200, -50, 99, 300, 4000]) {
    srv = at(R + 1, ms); Dr.checkDay();
  }
  out.once = grown();
  // PC 시계만 돌린다 — 앞으로 하루 · 게임 하루 · 뒤로 하루
  plant(R + 1); for (const off of [864e5, 3e5, 6e5, -864e5, 0]) { pc(srv + off); Dr.checkDay(); }
  out.turned = grown();
  srv += 3e5; Dr.checkDay(); out.next = grown();
  // 늦은 PC · 앞선 PC 로 연 판의 날 — 서버의 오늘까지
  const open = (off, day) => {
    pc(srv + off); const f = Sv.fixSave({ ...S.save, v: 2, farm: { ...S.save.farm, day } });
    return [f.farm.day - R, f.herd.day - R];
  };
  out.open = [open(-6e5, R + 2), open(864e5, R + 2), open(864e5, R + 9)];
  return out;
"""
)


@pytest.fixture(scope="module")
def reads() -> Any:
    return _play(_READS, "village clock reads")


@pytest.fixture(scope="module")
def grows() -> Any:
    return _play(_GROWS, "village clock grows")


def _face(ms: int) -> list[Any]:
    """벽시계 ms 로 셈한 [지금, 게임 하루, 시계 글, 시각] — 하루 5분에 06:00 ~ 다음 날 02:00."""
    day, rest = divmod(ms - EPOCH, DAY_MS)
    hour = 6 + rest / DAY_MS * 20
    text = f"{int(hour) % 24:02d}:{int(hour % 1 * 6) * 10:02d}"
    return [ms, day, text, pytest.approx(hour)]


def test_without_a_server_time_the_day_is_the_pc_clock(reads: Any) -> None:
    offs = [0, 1, 149_999, 299_999, DAY_MS, 40 * DAY_MS + 77_777]
    ways = ["unplugged", "none", "nan", "text", "boom"]
    assert list(reads["bare"]) == ways
    for k, why in enumerate(ways):
        want = [_face(EPOCH + (700 + 100 * k) * DAY_MS + off) for off in offs]
        assert reads["bare"][why] == want, why


def test_with_a_server_time_the_pc_clock_does_not_matter(reads: Any) -> None:
    assert reads["plugged"] == [_face(EPOCH + 1700 * DAY_MS + 60_000)] * 5


def test_a_small_step_back_waits(reads: Any) -> None:
    """[하루의 첫머리부터 밀리초, 날, 시계 글] — 06:00 을 넘긴 시계가 앞 날로 안 돌아간다."""
    assert reads["wobble"] == [
        [-100, 1000, "01:50"],
        [100, 1001, "06:00"],
        [100, 1001, "06:00"],
        [100, 1001, "06:00"],
        [101, 1001, "06:00"],
        [4000, 1001, "06:10"],
    ]


def test_a_minute_back_or_more_is_followed(reads: Any) -> None:
    assert reads["edge"] == [[200_000, 200_000], [300_000, 240_000]]


def test_a_pc_a_day_ahead_takes_the_server_time_at_once(reads: Any) -> None:
    assert reads["late"] == [2288, 2000, 1000, 2500]


def test_the_real_day_and_the_swing_keep_their_own_clocks(reads: Any) -> None:
    """한국 0시에서 1밀리초 뒤로 — 출석의 날은 어제, 게임 하루는 그대로."""
    assert reads["today"] == [-1, 0]
    assert reads["sway"] > 2


def test_a_trembling_midnight_grows_once(grows: Any) -> None:
    """[판의 날, 작물 단계, 병아리가 자란 날, 아침 알림, 부품이 들은 수, 저장할 것, 손댄 것]"""
    assert grows["eve"] == [0, 0, 1, 0, 1, False, False]
    assert grows["once"] == [1, 1, 2, 1, 1, True, False]


def test_turning_the_pc_clock_grows_nothing(grows: Any) -> None:
    assert grows["turned"] == [1, 0, 1, 0, 0, False, False]
    assert grows["next"] == [2, 1, 2, 1, 1, True, False]


def test_a_save_opens_on_the_servers_day(grows: Any) -> None:
    """늦은 PC 로 열어도 판의 날이 안 깎이고(다시 자라지 않게), 앞날로 적힌 판은 오늘로 온다."""
    assert grows["open"] == [[2, 2], [2, 2], [2, 2]]
