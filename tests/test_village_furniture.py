# Purpose: 텃밭마을 집 안 그림(가구 · 벽지 · 바닥)의 크기 · 잘림 · 빛 쪽 · 빛 자리를 본다.

"""집 안 그림(`frontend/village/art/furniture.js`)을 node 에서 점 캔버스
(`test_village_scene_table.py` 의 `CANVAS_JS`)로 구워 읽는다. 예쁜지는
사람이 그림판으로 보고, 여기서는 그림이 바뀌어도 지켜야 할 것만 본다.

- **상자**: 표의 가구 모두 그림이 있고, 크기는 칸 수와 솟는 높이(`up`)에 테두리 한 점을 더한 것이다.
  앞 열둘은 솟는 높이가 처음 판보다 여덟 점 넘게 자라지 않는다.
- **잘림**: 불투명한 점은 캔버스 맨 바깥 한 줄(테두리 자리) 안에만 찍는다. 바닥 그늘도 캔버스 밖으로
  나가지 않는다.
- **자리**: 벽 물건은 걸레받이 위에서 끝나고, 서는 물건은 칸 아래 끝 가까이에 발을 딛는다.
  둘 다 그늘을 드리우고 깔개는 안 드리운다.
- **뒤집기**: 뒤집은 그림의 꼴은 거울로 본 꼴과 같고, 빛은 뒤집어도 왼쪽이 밝다.
- **빛**: 표에서 빛나는 가구만 빛 자리가 있고, 그 자리의 점은 켜면 밝고 끄면 어둡다. 끈 그림의 꼴은
  켠 그림 안에 든다(불꽃만 사라진다). 인자를 둘만 주면 켠 그림이다.
- **벽지 · 바닥**: 표의 줄마다 칸을 빈틈없이 채우고 서로 다르며, 평균 색이 표의 견본 색 둘레다.
  칸 하나는 몇 번의 칠(줄마다 이은 칠 · 구워 둔 칸 한 장)로 끝난다 — 집 땅 굽기가 무겁지 않게.
- **같은 인자 같은 그림**: 캐시를 비우고 다시 구워도 점 하나 다르지 않다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
# 앞 열두 가구가 처음 솟던 높이 — 그림 상자는 여기서 위로 GROW_MAX 점까지만 자란다
FIRST_UP = dict(bed=6, table=6, chair=8, plant=12, shelf=18, rug=0, lamp=14, sofa=9, frame=0)
FIRST_UP |= dict(teddy=4, bowl=10, clock=0)
GROW_MAX = 8
# 방 바로 위 벽 칸(열여섯 점)에서 걸레받이가 시작하는 줄
SKIRTING = 11
# 켜진 불의 밝기(0 ~ 255)와 끄면 적어도 이만큼 어두워지는 정도
BRIGHT, DIMMER = 200, 12
# 견본 색과 칸 평균 색의 채널 차이 위 끝 — 무늬가 견본과 딴 색으로 보이지 않게
TINT = 24
# 벽지 · 바닥 칸 하나를 칠하는 수의 위 끝(점 256 개를 하나씩 칠하면 넘는다)
STROKES = 128

_RUNNER = (
    CANVAS_JS
    + r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const load = (name) => import(input.game + name);
  const { ART } = await load('state.js'), H = await load('rules/house.js');
  const Art = await load('art/furniture.js');
  // 칠한 자리 — 불투명한 칠은 테두리 자리 안쪽만, 비치는 칠(그늘)은 캔버스 안이면 된다
  let out = 0;
  const proto = Object.getPrototypeOf(document.createElement('canvas').getContext('2d'));
  const fill = proto.fillRect;
  // 칸 한 장(16×16 — 칸마다 같은 바닥 무늬를 구워 둔 것)은 테두리 자리 없이 꽉 채운다.
  // 칠 수는 벽지 · 바닥 칸을 받는 캔버스(one)에 칠하고 붙인 것만 센다(구워 두는 칸 한 장은
  // 무늬마다 처음 한 번이라 빼고)
  let calls = 0;
  const inBox = (X, Y, W, HH, width, height, m) => [X, Y, W, HH].every(Number.isInteger)
    && W > 0 && HH > 0 && X >= m && Y >= m && X + W <= width - m && Y + HH <= height - m;
  let one = null;
  proto.fillRect = function (X, Y, W, HH) {
    const { width, height } = this.c, tile = width === 16 && height === 16;
    const solid = rgbaOf(this.fillStyle)[3] === 1 && !tile ? 1 : 0;
    if (!inBox(X, Y, W, HH, width, height, solid)) out += 1;
    if (this.c === one) calls += 1;
    return fill.call(this, X, Y, W, HH);
  };
  // 벽지 · 바닥 칸을 재는 동안은 붙이기도 — 칸 밖으로 안 나가고 칠 수에 든다
  const draw = proto.drawImage; let papers = false;
  proto.drawImage = function (src, X, Y) {
    if (papers && !inBox(X, Y, src.width, src.height, this.c.width, this.c.height, 0)) out += 1;
    if (this.c === one) calls += 1;
    return draw.call(this, src, X, Y);
  };
  const luma = (r, g, b) => 0.299 * r + 0.587 * g + 0.114 * b;
  const alphaAt = (s, x, y) => s.getContext('2d').d[(y * s.width + x) * 4 + 3];
  const lumaAt = (s, x, y) => {
    const d = s.getContext('2d').d, i = (y * s.width + x) * 4;
    return luma(d[i], d[i + 1], d[i + 2]);
  };
  const copy = (s) => [...s.getContext('2d').d].join();
  // 줄마다 테두리 안쪽의 왼쪽 끝 점과 오른쪽 끝 점의 밝기 차 — 왼쪽이 밝은 줄과 어두운 줄의 수
  const lean = (s) => {
    let left = 0, right = 0;
    for (let y = 0; y < s.height; y++) {
      const row = []; for (let x = 0; x < s.width; x++) if (alphaAt(s, x, y) === 255) row.push(x);
      if (row.length < 5) continue;
      const d = lumaAt(s, row[1], y) - lumaAt(s, row[row.length - 2], y);
      if (d > 4) left += 1; else if (d < -4) right += 1;
    }
    return [left, right];
  };
  const things = H.FURN_ALL.map((f) => {
    out = 0;
    const s = Art.furnSprite(f.id, 0), m = Art.furnSprite(f.id, 1), cut = out;
    const off = Art.furnSprite(f.id, 0, true);
    let ink = 0, shade = 0, shape = 0, bottom = -1, extra = 0;
    for (let y = 0; y < s.height; y++) for (let x = 0; x < s.width; x++) {
      const a = alphaAt(s, x, y), full = a === 255;
      if (full) { ink += 1; bottom = y; } else if (a > 0) shade += 1;
      if (full !== (alphaAt(m, s.width - 1 - x, y) === 255)) shape += 1;
      if (alphaAt(off, x, y) === 255 && !full) extra += 1;
    }
    const light = [0, 1].map((r) => {
      const at = Art.furnLight(f.id, r); if (!at) return null;
      const spot = (pic) => {
        let best = 0;
        for (let y = -1; y < 2; y++) for (let x = -1; x < 2; x++) {
          best = Math.max(best, lumaAt(pic, at[0] + 1 + x, at[1] + f.up + 1 + y));
        }
        return Math.round(best);
      };
      return { at, on: spot(Art.furnSprite(f.id, r)), off: spot(Art.furnSprite(f.id, r, true)) };
    });
    const before = [s, m, off].map(copy); ART.furn.clear();
    const after = [[0], [1], [0, true]].map((a) => copy(Art.furnSprite(f.id, ...a)));
    return {
      id: f.id, layer: f.layer, light: !!f.light, up: f.up, w: f.w, h: f.h,
      size: [s.width, s.height], cut, ink, shade, shape, extra, spot: light,
      bottom: s.height - 1 - bottom, lean: [lean(s), lean(m)],
      same: before.join('|') === after.join('|'), differs: before[0] !== before[2],
      kept: Art.furnSprite(f.id, 0) === Art.furnSprite(f.id, 0, false),
    };
  });
  // 벽지 · 바닥 — 칸을 여럿 채워 빈 점과, from ~ to 줄(몰딩 · 걸레받이 뺀 자리)의 평균 색을 본다
  const paper = (paint, rows, cols, from, to) => (row, i) => {
    out = 0;
    const c = document.createElement('canvas'); c.width = cols * 16; c.height = rows.length * 16;
    // 불투명한 칠이 칸 밖으로 나가지 않는지는 칸마다 따로 본다
    let most = 0;
    rows.forEach((ty, j) => { for (let tx = 0; tx < cols; tx++) {
      one = document.createElement('canvas'); one.width = one.height = 18;
      calls = 0; papers = true; paint(one.getContext('2d'), 1, 1, tx + 1, ty, i); papers = false;
      most = Math.max(most, calls);
      c.getContext('2d').drawImage(one, tx * 16 - 1, j * 16 - 1);
    } });
    const d = c.getContext('2d').d, sum = [0, 0, 0]; let empty = 0, n = 0;
    for (let k = 0; k < d.length; k += 4) {
      const y = Math.floor(k / 4 / c.width);
      if (d[k + 3] !== 255) empty += 1;
      if (y < from || y >= to) continue;
      n += 1; for (let q = 0; q < 3; q++) sum[q] += d[k + q];
    }
    const want = rgbaOf(row.c).slice(0, 3);
    const off = want.map((v, q) => Math.abs(Math.round(sum[q] / n - v)));
    return { empty, out, off, most, text: copy(c) };
  };
  const walls = H.WALLS_ALL.map(paper(Art.pWall, [0, 1], 6, 6, 27));
  const floors = H.FLOORS_ALL.map(paper(Art.pFloor, [3, 4, 5], 6, 0, 48));
  const strip = (list) => {
    const kinds = new Set(list.map((p) => p.text)).size;
    const rows = list.map(({ empty, out: cut, off, most }) => ({ empty, out: cut, off, most }));
    return { kinds, rows };
  };
  return { things, walls: strip(walls), floors: strip(floors) };
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""
)


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 가구 · 벽지 · 바닥을 구운 값."""
    stdin = json.dumps({"game": GAME_DIR.as_uri() + "/"}, ensure_ascii=False)
    got = run_js_json(_RUNNER, what="village furniture art", stdin=stdin)
    assert isinstance(got, dict)
    return got


def test_every_piece_fills_its_box(ran: dict[str, Any]) -> None:
    """서른여섯 가구 — 크기가 표와 맞고 칸 넓이의 셋에 하나 넘게 차 있다."""
    assert len(ran["things"]) == 36
    for t in ran["things"]:
        assert t["size"] == [t["w"] * 16 + 2, t["h"] * 16 + t["up"] + 2], t["id"]
        assert t["ink"] > t["w"] * t["h"] * 256 / 3 or t["id"] == "string_lights", t["id"]
        assert t["same"] and t["kept"], t["id"]


def test_the_first_twelve_grow_only_a_little(ran: dict[str, Any]) -> None:
    ups = {t["id"]: t["up"] for t in ran["things"] if t["id"] in FIRST_UP}
    assert ups.keys() == FIRST_UP.keys()
    assert {k: v for k, v in ups.items() if not 0 <= v - FIRST_UP[k] <= GROW_MAX} == {}


def test_nothing_is_cut_off(ran: dict[str, Any]) -> None:
    """불투명한 칠은 바깥 한 점을 남기고, 그늘은 캔버스 안에, 모두 정수 점이다."""
    assert {t["id"]: t["cut"] for t in ran["things"] if t["cut"]} == {}
    for name in ("walls", "floors"):
        assert [row["out"] for row in ran[name]["rows"]] == [0] * 8, name


def test_things_stand_on_the_floor_and_hang_above_the_skirting(ran: dict[str, Any]) -> None:
    for t in ran["things"]:
        if t["layer"] == "wall":
            # 그림 맨 아래에서 테두리 자리 하나와 걸레받이 줄을 뺀 위
            assert t["bottom"] >= 16 - SKIRTING, t["id"]
        elif t["layer"] == "solid":
            assert 1 <= t["bottom"] <= 3, t["id"]
        # 깔개는 바닥에 붙어 있어 그늘이 없다
        assert (t["shade"] > 0) == (t["layer"] != "floor"), t["id"]


def test_flipping_keeps_the_shape_and_the_light(ran: dict[str, Any]) -> None:
    """뒤집은 그림 — 불투명한 점은 거울과 같고, 두 쪽 모두 왼쪽이 밝은 줄이 많다."""
    assert {t["id"]: t["shape"] for t in ran["things"] if t["shape"]} == {}
    for t in (t for t in ran["things"] if t["layer"] != "floor"):
        for left, right in t["lean"]:
            # 좌우가 똑같은 벽 물건(커튼)은 비길 수 있다
            assert left > right or (t["layer"] == "wall" and left == right), (t["id"], t["lean"])


def test_lights_sit_where_the_picture_glows(ran: dict[str, Any]) -> None:
    for t in ran["things"]:
        here, flipped = t["spot"]
        assert (here is not None) == t["light"] == t["differs"], t["id"]
        if here is None:
            assert flipped is None
            continue
        assert here["at"][0] + flipped["at"][0] == t["w"] * 16, t["id"]
        assert here["at"][1:] == flipped["at"][1:] and 30 <= here["at"][2] <= 64, t["id"]
        for spot in (here, flipped):
            assert spot["on"] >= BRIGHT and spot["on"] - spot["off"] >= DIMMER, (t["id"], spot)
        assert t["extra"] == 0, t["id"]


def test_a_paper_or_floor_tile_is_painted_in_few_strokes(ran: dict[str, Any]) -> None:
    """벽지 · 바닥 칸 하나를 칠하는 수(칠하기 · 붙이기) — 점마다 칠하지 않고 줄마다 이은 칠이나
    구워 둔 칸 한 장이라, 2단계 집 땅 한 장을 처음 굽는 프레임이 무겁지 않다."""
    most = {name: [row["most"] for row in ran[name]["rows"]] for name in ("walls", "floors")}
    assert max(most["walls"] + most["floors"]) <= STROKES, most


def test_papers_and_floors_cover_their_tiles(ran: dict[str, Any]) -> None:
    for name in ("walls", "floors"):
        assert ran[name]["kinds"] == 8, name
        for i, row in enumerate(ran[name]["rows"]):
            assert row["empty"] == 0, (name, i)
            assert max(row["off"]) <= TINT, (name, i, row["off"])
