# Purpose: 텃밭마을 사람이 어느 쪽을 보든 모양은 같고 빛은 왼쪽 위에서 오는지 본다.

"""사람 그림(`frontend/village/art/people.js` 의 `charSprite`)을 node 에서 점 캔버스
(`test_village_scene_table.py` 의 `CANVAS_JS`)로 구워 읽는다.

- **모양**: 오른쪽(방향 3)의 불투명한 점은 왼쪽(방향 2)을 좌우로 뒤집은 것과 같다 — 발 자리 ·
  누르기 상자 · 얹을 자리가 그대로다.
- **빛**: 곁의 가로등 · 나무처럼 왼쪽 위가 밝다. 왼쪽을 보든 오른쪽을 보든 몸통과 선 바지는 왼쪽
  끝이 오른쪽 끝보다 밝고, 앉은 허벅지의 밝은 줄은 허벅지 가운데보다, 머리의 가장 밝은 점은 머리
  가운데보다 왼쪽에 있다.
- **굽기 몫**: 한 프레임에 새로 굽는 것은 방향과 상관없이 여섯 장이다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
# 머리 모양 넷을 피부 · 머리 색 · 윗옷 · 바지를 바꿔 가며
LOOKS = ["00000", "11131", "22342", "33453", "01564", "12270", "23061", "30013"]
# 앉은 허벅지의 밝은 줄이 가운데에서 치우친 만큼(왼쪽이 음수)의 위 끝 — 자세(1 바닥 · 2 자리)마다.
# 바닥 앉음은 몸에 덮이지 않은 윗면 석 점이 모두 밝아 치우침이 없다
THIGH = {1: 0, 2: -1}

_RUNNER = (
    CANVAS_JS
    + r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const load = (name) => import(input.game + name);
  const { PAL } = await load('palette.js'), { ART } = await load('state.js');
  const { FIT, PANTS } = await load('rules/look.js'), { shade } = await load('base.js');
  const People = await load('art/people.js');
  const ink = rgbaOf(PAL.outline).slice(0, 3).join();
  const px = (s, x, y) => {
    const d = s.getContext('2d').d, i = (y * s.width + x) * 4;
    return d[i + 3] ? [d[i], d[i + 1], d[i + 2]] : null;
  };
  const luma = ([r, g, b]) => 0.299 * r + 0.587 * g + 0.114 * b;
  // 상자의 줄마다 왼쪽 끝 점과 오른쪽 끝 점(테두리 빼고)의 밝기 차를 더한 것 — 양수면 왼쪽이
  // 밝다
  const lean = (s, x0, x1, y0, y1) => {
    let sum = 0;
    for (let y = y0; y < y1; y++) {
      const row = [];
      for (let x = x0; x < x1; x++) {
        const p = px(s, x, y); if (p && p.join() !== ink) row.push(luma(p));
      }
      if (row.length) sum += row[0] - row.at(-1);
    }
    return Math.round(sum);
  };
  // 앉은 허벅지 — 바지의 밝은 색 점이 바지 점들의 가운데에서 왼쪽(음수)으로 얼마나 치우쳤나
  const thigh = (s, lk, y) => {
    const hue = PANTS[+lk[4]], same = (c, p) => rgbaOf(c).slice(0, 3).join() === p.join();
    const all = [], lit = [];
    for (let x = 0; x < s.width; x++) {
      const p = px(s, x, y); if (!p) continue;
      if (same(shade(hue, 0.24), p)) lit.push(x);
      if (same(shade(hue, 0.24), p) || same(hue, p)) all.push(x);
    }
    const mid = (row) => (row[0] + row.at(-1)) / 2;
    return lit.length ? mid(lit) - mid(all) : null;
  };
  const cases = [];
  for (const lk of input.looks) for (const po of [0, 1, 2]) {
    for (const fr of po ? [0] : [0, 1, 2]) {
      const two = People.charSprite(lk, 2, fr, po), three = People.charSprite(lk, 3, fr, po);
      let shape = 0;
      for (let y = 0; y < two.height; y++) for (let x = 0; x < two.width; x++) {
        if (!px(two, x, y) !== !px(three, two.width - 1 - x, y)) shape++;
      }
      const row = { lk, po, fr, shape };
      if (!fr) for (const [dir, s] of [[2, two], [3, three]]) {
        const { body, head } = FIT[po][dir];
        let best = -1, at = 0;
        for (let y = head.y - 1; y < head.y + 3; y++) {
          for (let x = head.x; x < head.x + head.w; x++) {
            const p = px(s, x, y); if (p && luma(p) > best) { best = luma(p); at = x; }
          }
        }
        // 몸통은 긴 머리가 덮는 위 두 줄을 빼고 본다
        row['d' + dir] = {
          body: lean(s, body.x, body.x + body.w, body.y + 2, body.y + body.h),
          legs: po ? null : lean(s, 0, s.width, 27, 32),
          thigh: po ? thigh(s, lk, po === 2 ? 29 : 32) : null,
          shine: at - (head.x + (head.w - 1) / 2),
        };
      }
      cases.push(row);
    }
  }
  // 한 프레임 몫 — 처음 보는 모습 열을 오른쪽으로 청한다
  ART.ch.clear(); People.buildPeople(); People.bakeTurn();
  for (let i = 0; i < 10; i++) People.personSprite('0' + (i % 4) + '1' + (i % 8) + '1', 3, 0, 0);
  return { cases, baked: ART.ch.size };
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""
)


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 모습을 구운 값."""
    stdin = json.dumps({"game": GAME_DIR.as_uri() + "/", "looks": LOOKS}, ensure_ascii=False)
    got = run_js_json(_RUNNER, what="village people art", stdin=stdin)
    assert isinstance(got, dict)
    return got


def test_facing_right_keeps_the_mirrored_shape(ran: dict[str, Any]) -> None:
    """선 걸음 셋 · 바닥 · 자리 — 뒤집은 왼쪽과 불투명한 점이 하나도 다르지 않다."""
    assert len(ran["cases"]) == len(LOOKS) * 5
    assert [c for c in ran["cases"] if c["shape"]] == []


def test_light_comes_from_the_left_whichever_way_one_faces(ran: dict[str, Any]) -> None:
    """두 쪽 모두 왼쪽이 밝고, 몸통 · 선 바지는 밝은 만큼까지 같다."""
    for case in (c for c in ran["cases"] if c["fr"] == 0):
        who, left, right = (case["lk"], case["po"]), case["d2"], case["d3"]
        assert right["body"] == left["body"] > 0, who
        assert right["legs"] == left["legs"], who
        for got in (left, right):
            assert got["shine"] < 0, who
            if case["po"]:
                assert got["thigh"] is not None and got["thigh"] <= THIGH[case["po"]], who
            else:
                assert got["legs"] > 0, who


def test_a_frame_bakes_six_whichever_way_they_face(ran: dict[str, Any]) -> None:
    assert ran["baked"] == 6
