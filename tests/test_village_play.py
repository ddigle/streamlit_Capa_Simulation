# Purpose: 텃밭마을 놀이의 화면 쪽 셈(게이지 · 궤적 · 남은 초 · 오목 줄)을 허브 벡터로 본다.

"""`frontend/village/rules/play.js` 를 node 에서 ES 모듈로 들여 허브와 함께 읽는 벡터
(`tests/fixtures/community/village_play.json`)와 견준다.

- **한도**: 판 크기 · 보여 주는 초 · 각도 · 힘 · 헛디딤 · 바람이 허브와 같은 값이다.
- **오목 줄 · 남은 초**: 벡터 그대로.
- **궤적**: 끝점은 허브가 준 거리 그대로이고(숫자를 정하는 것은 허브뿐), 나는 동안 땅 밑으로
  내려가지 않으며, 바람이 없으면 가장 높은 곳이 가운데다.
- **게이지**: 각도 바늘은 2.4초에 10° → 80° → 10°, 힘 막대는 1.6초에 0 → 100 → 0 을 오간다 —
  두 끝과 가운데를 손으로 센 값으로 본다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RULES = PROJECT_ROOT / "frontend" / "village" / "rules" / "play.js"
VECTORS: dict[str, Any] = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "community" / "village_play.json").read_text(
        encoding="utf-8"
    )
)
SIZE: int = VECTORS["limits"]["size"]
# 게이지를 시작한 뒤 지난 ms → 값. 한 왕복이 끝나면 처음부터 되풀이한다
AIM = {0: 10, 300: 28, 600: 45, 1200: 80, 1800: 45, 2400: 10, 3600: 80, 24600: 45}
PUSH = {0: 0, 200: 25, 400: 50, 800: 100, 1200: 50, 1600: 0, 2400: 100, 16776: 97}
# 나는 길을 재는 자리(0 ~ 1)
STEPS = [round(i / 24, 4) for i in range(25)]
# 시간을 넘겨 던지지 못한 번
NO_THROW = {"a": None, "f": None, "w": 12, "d": 0}

_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
import(input.rules).then((P) => {
  const flight = (c) => input.steps.map((k) => P.flightAt(k, c));
  process.stdout.write(JSON.stringify({
    limits: P.PLAY,
    aim: input.aim.map(P.aimAt), push: input.push.map(P.pushAt),
    early: [P.aimAt(-5), P.pushAt(-5)],
    line: input.line.map((c) => P.fiveLine(c.bd, ...c.at)),
    left: input.left.map(P.secText), below: P.secText(-1),
    flight: input.flight.map(flight),
    past: P.flightAt(1.5, input.flight[0]),
  }));
}).catch((e) => { console.error(e); process.exit(1); });
"""


def _board(case: dict[str, Any]) -> str:
    cells = ["0"] * (SIZE * SIZE)
    for stone, side in (("1", "black"), ("2", "white")):
        for x, y in case[side]:
            cells[y * SIZE + x] = stone
    return "".join(cells)


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    data = {
        "rules": RULES.as_uri(),
        "steps": STEPS,
        "aim": list(AIM),
        "push": list(PUSH),
        "line": [{"bd": _board(case), "at": case["at"]} for case in VECTORS["line"]],
        "left": [case["ms"] for case in VECTORS["left"]],
        "flight": [*VECTORS["throw"], NO_THROW],
    }
    got: dict[str, Any] = run_js_json(_RUNNER, what="village play rules", stdin=json.dumps(data))
    return got


def test_the_screen_keeps_the_hub_limits(ran: dict[str, Any]) -> None:
    assert ran["limits"] == VECTORS["limits"]


def test_the_gauges_swing_between_their_ends(ran: dict[str, Any]) -> None:
    """각도 2.4초 · 힘 1.6초 왕복 — 처음은 낮은 끝이고 값은 정수다."""
    assert dict(zip(AIM, ran["aim"], strict=True)) == AIM
    assert dict(zip(PUSH, ran["push"], strict=True)) == PUSH
    assert ran["early"] == [10, 0]


def test_the_five_line_is_the_hub_line(ran: dict[str, Any]) -> None:
    for case, got in zip(VECTORS["line"], ran["line"], strict=True):
        assert got == case["want"], case["why"]


def test_the_seconds_left_round_up(ran: dict[str, Any]) -> None:
    assert ran["left"] == [case["text"] for case in VECTORS["left"]]
    assert ran["below"] == "0초"


def test_the_shoe_lands_on_the_hub_distance(ran: dict[str, Any]) -> None:
    """벡터의 모든 던지기가 던진 자리에서 나서 허브 거리 · 땅에 꼭 닿는다."""
    for case, path in zip(VECTORS["throw"], ran["flight"], strict=False):
        why = case["why"]
        assert path[0] == [0, 0], why
        assert path[-1] == [case["d"] / 10, 0], why
        assert all(height > 0 for _, height in path[1:-1]), why
        # 닿기 직전의 점이 끝점 바로 곁이라 마지막 프레임에 튀지 않는다
        assert abs(path[-2][0] - path[-1][0]) < 2.5, why
    assert ran["past"] == [VECTORS["throw"][0]["d"] / 10, 0]


def test_a_calm_flight_peaks_in_the_middle(ran: dict[str, Any]) -> None:
    for case, path in zip(VECTORS["throw"], ran["flight"], strict=False):
        heights = [height for _, height in path]
        assert heights.index(max(heights)) == len(path) // 2, case["why"]
        if case["w"] == 0:
            assert path[len(path) // 2][0] == pytest.approx(case["d"] / 20), case["why"]


def test_a_missed_throw_stays_put(ran: dict[str, Any]) -> None:
    assert ran["flight"][-1] == [[0, 0]] * len(STEPS)
