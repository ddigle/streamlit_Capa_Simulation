# Purpose: 텃밭마을 농장 그림(칸 꾸밈 · 물건 · 작물 · 흙 · 넓힌 집)의 상자 · 이음 · 빛 자리를 본다.

"""게임 문서의 농장 꾸밈 그림(`frontend/village/art/farmdeco.js`)과 작물 · 흙 · 집 그림
(`art/objects.js`)을 node 의 점 캔버스(`test_village_scene_table.py`)에서 그대로 그려 본다.

- **빠짐없이**: `rules/decor.js` 의 칸 꾸밈 아홉 × 이음 열여섯 × 무늬 넷, 물건 열넷 × 좌우 ×
  장마다 그림이 있고 비지 않는다. 표에 줄이 늘면 그림 없이는 이 시험이 멈춘다.
- **처음부터 있던 등 · 덤불**(표의 `start`): 장면의 그림(`ART.lamp` · `ART.bush`) 그대로이고 놓는
  자리 · 그리는 차례 · 그림자 · 빛이 장면(`scenes.js` 의 `lamp` · `bush`)과 점까지 같다.
- **잘리지 않음**: 그림 상자 밖으로 찍는 점이 없고, 이어지지 않는 변에는 테두리 자리(1점)가
  남는다 — 이어진 변은 거꾸로 상자 끝까지 무늬가 차서 이웃 칸과 끊기지 않는다.
- **두 줄로 놓은 담**: 돌담 · 생울타리를 두 칸 × 두 칸으로 놓고 찬 모서리를 알려 주면 가운데가
  윗면으로 차서 앞면 돌이나 테두리 점이 구멍처럼 남지 않는다.
- **같은 부름 같은 그림**: 다시 부르면 구워 둔 그림이 그대로 오고, 새로 구워도 점이 같다.
- **빛**: 켠 정원 등의 빛 자리에는 불 켜진 유리가, 넓힌 집의 빛 자리에는 창유리가 있다.
- **작물 · 흙 · 집**: 작물 그림 상자는 모든 단계가 같고 밑줄은 1점 안에서 같다(놓는 자리를 안
  옮긴다). 넓힌 집은 아래층을 그대로 둔 채 위로만 자라고, 안 넓힌 집은 한 점도 안 바뀐다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
FLAT = {"dirt", "stone", "deck", "bloom_pink", "bloom_yellow", "bloom_violet"}
STAND = {"fence", "wall", "hedge"}
# 이웃 이음 비트 — 왼쪽 · 오른쪽 · 위 · 아래
SIDES = {"left": 1, "right": 2, "top": 4, "bottom": 8}
# 안 넓힌 집의 지문 — 농장을 안 고친 사람의 집은 늘 이 그림이다
HOUSE0 = -177973543
# 불 켜진 유리로 보는 밝기(0 ~ 255)와, 꺼진 유리의 위 끝
BRIGHT, DIM = 180, 150

_RUNNER = (
    CANVAS_JS
    + r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
// 그리는 동안 상자 밖 · 상자 끝 줄에 찍는 점을 센다(테두리는 점 자료로 둘러 안 걸린다)
let seen = null;
const put = Ctx.prototype.put;
Ctx.prototype.put = function (X, Y, r, g, b, a) {
  const { width: w, height: h } = this.c;
  if (seen && a > 0) {
    if (X < 0 || Y < 0 || X >= w || Y >= h) seen.out++;
    if (X === 0) seen.left++; if (X === w - 1) seen.right++;
    if (Y === 0) seen.top++; if (Y === h - 1) seen.bottom++;
  }
  put.call(this, X, Y, r, g, b, a);
};
const dots = (s) => s.getContext('2d').d;
const inkOf = (s) => {
  const d = dots(s); let n = 0, low = -1;
  for (let i = 3; i < d.length; i += 4) if (d[i]) { n++; low = ((i >> 2) / s.width) | 0; }
  return { n, low };
};
const glow = (s, x, y) => {
  const d = dots(s), i = (y * s.width + x) * 4;
  return d[i + 3] ? Math.round(d[i] * 0.3 + d[i + 1] * 0.59 + d[i + 2] * 0.11) : 0;
};
const hash = (s) => {
  let h = 7;
  for (const v of dots(s)) h = (Math.imul(h, 31) + v) | 0;
  return h;
};
const card = (s) => ({ w: s.width, h: s.height, ...inkOf(s), hash: hash(s) });
const draw = (fn) => {
  seen = { out: 0, left: 0, right: 0, top: 0, bottom: 0 };
  const s = fn(), at = seen; seen = null;
  return { ...card(s), at, again: fn() === s };
};
async function main() {
  const D = await import(input.decor), A = await import(input.art);
  const fresh = await import(input.art + '?again');
  const { ART } = await import(input.state), O = await import(input.objects);
  // 처음부터 있던 등 · 덤불은 장면 그림을 쓰므로 장면 그림을 먼저 굽는다
  O.buildArt();
  const { CROPS } = await import(input.farm);
  const { PAL, RAMP } = await import(input.palette);
  // 그 점 둘레 두 점 안의 가장 밝은 점(장면 표 시험이 빛을 재는 셈과 같다)과 창유리 점 수
  const panes = new Set(RAMP.glass.map((c) => parseInt(c.slice(1), 16)));
  const paneNear = (s, x, y) => {
    const d = dots(s); let n = 0, best = 0;
    for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) {
      const k = ((y + j) * s.width + x + i) * 4;
      if (panes.has((d[k] << 16) | (d[k + 1] << 8) | d[k + 2])) n++;
      if (d[k + 3]) best = Math.max(best, 0.299 * d[k] + 0.587 * d[k + 1] + 0.114 * d[k + 2]);
    }
    return [n, Math.round(best)];
  };
  const tiles = [], items = [];
  for (const t of D.FTILE) for (let m = 0; m < 16; m++) for (let v = 0; v < 4; v++) {
    const spot = A.tileSpot(t.id, 3, 5);
    tiles.push({ id: t.id, solid: !!t.solid, m, v, spot, ...draw(() => A.tileSprite(t.id, m, v)),
      same: hash(fresh.tileSprite(t.id, m, v)) === hash(A.tileSprite(t.id, m, v)) });
  }
  const turns = D.FDECO.flatMap((o) => [0, 1].map((r) => [o, r, A.DECO_FRAMES[o.id] || 1]));
  for (const [o, r, frames] of turns) for (let f = 0; f < frames; f++) {
    const it = { t: o.id, x: 4, y: 6, r }, spot = A.decoSpot(it), light = A.decoLight(it);
    const got = draw(() => A.decoSprite(o.id, r, f)), s = A.decoSprite(o.id, r, f);
    items.push({ id: o.id, w0: o.w, h0: o.h, up: o.up, lit: !!o.light, start: !!o.start, r, f,
      spot, light, ...got,
      glow: light && glow(s, light[0] - spot.x, light[1] - spot.y),
      same: hash(fresh.decoSprite(o.id, r, f)) === hash(s) });
  }
  // 두 칸 × 두 칸으로 놓은 담의 한가운데 열두 점 사방에서 윗면 재료가 아닌 점의 수 —
  // [모서리를 안 채움, 채움]. 이끼 · 꽃은 윗면에 얹힌 것으로 본다
  const face = { wall: [RAMP.stone], hedge: [RAMP.blossom, RAMP.cloth, [PAL.white]] };
  const nook = Object.entries(face).map(([id, ramps]) => {
    const n = D.FTILE.findIndex((t) => t.id === id), c3 = (c) => rgbaOf(c).slice(0, 3).join();
    const tiles = [[n, 0, 0], [n, 1, 0], [n, 0, 1], [n, 1, 1]], d = { tiles, items: [] };
    const top = new Set([...ramps, RAMP.leaf].flat().map(c3));
    return [id, ...[0, 1].map((fill) => {
      const c = document.createElement('canvas'); c.width = 40; c.height = 48;
      const x = c.getContext('2d'); let hit = 0;
      for (const [, a, b] of tiles) {
        const at = A.tileSpot(id, a, b), q = fill ? D.nookMask(d, a, b) : 0;
        x.drawImage(A.tileSprite(id, D.joinMask(d, a, b), 1, q), at.x + 2, at.y + 10);
      }
      const p = dots(c);
      for (let Y = 13; Y < 25; Y++) for (let X = 12; X < 24; X++) {
        const k = (Y * 40 + X) * 4;
        if (!p[k + 3] || !top.has([p[k], p[k + 1], p[k + 2]].join())) hit++;
      }
      return hit;
    })];
  });
  const vars = new Set();
  for (let y = 0; y < 20; y++) for (let x = 0; x < 36; x++) vars.add(A.tileVar(x, y));
  // 장면에 세운 등 · 덤불 — 칸 (4, 6) 에 세운 장면 물건과 같은 칸에 놓은 물건
  const Sc = await import(input.scenes), sc = Sc.Scene('f', 12, 12, '');
  Sc.lamp(sc, 4, 6, 40); Sc.bush(sc, 4, 6);
  const born = sc.objs.map((o, k) => {
    const id = k ? 'farm_bush' : 'farm_lamp', it = { t: id, x: 4, y: 6, r: 0 }, p = A.decoSpot(it);
    const art = ART[k ? 'bush' : 'lamp'];
    return { id, scene: [o.spr === art, o.x, o.y, o.sy, o.sh, o.lights ? o.lights[0] : null],
      deco: [A.decoSprite(id) === art, p.x, p.y, p.sy, p.sh, A.decoLight(it)] };
  });
  const crops = ART.crop.map((row) => row.map(card));
  const soil = ART.soil.map(card);
  // 집 — 아래층 [상자 아래 끝에서 잰 줄]의 창 · 문 자리 점이 세 단계에서 같은가
  const houses = [0, 1, 2].map((z) => {
    const s = O.houseSprite(z), d = dots(s), low = [];
    for (let up = 12; up < 38; up++) for (let x = 34; x < 85; x++) {
      if (x > 48 && x < 64) continue;
      const i = ((s.height - up) * s.width + x) * 4; low.push(d[i], d[i + 1], d[i + 2], d[i + 3]);
    }
    // 빛은 집 첫 칸(3, 2) 왼쪽 위에서 잰 것, 그림은 아래 끝이 일곱째 줄 + 9점이다
    const top = 7 * 16 + 9 - s.height;
    const lights = O.HOUSE_LIGHTS[z].map(([x, y]) => paneNear(s, x + 1, y + 32 - top));
    return { ...card(s), low, lights, again: O.houseSprite(z) === s };
  });
  const days = CROPS.map((c) => c.days), house0 = ART.house === O.houseSprite(0);
  console.log(JSON.stringify({
    tiles, items, nook, vars: [...vars].sort(), crops, days, soil, houses, house0, born,
  }));
}
main().catch((e) => { console.error(e.stack || e); process.exit(1); });
"""
)


def farm_art(game_dir: Path) -> dict[str, Any]:
    files = {
        "art": "art/farmdeco.js",
        "objects": "art/objects.js",
        "palette": "palette.js",
        "decor": "rules/decor.js",
        "farm": "rules/farm.js",
        "state": "state.js",
        "scenes": "scenes.js",
    }
    urls = {name: (game_dir / path).as_uri() for name, path in files.items()}
    found = run_js_json(_RUNNER, what="농장 그림", stdin=json.dumps(urls))
    assert isinstance(found, dict)
    return found


@pytest.fixture(scope="module")
def art() -> dict[str, Any]:
    return farm_art(GAME_DIR)


def _name(row: dict[str, Any]) -> str:
    return f"{row['id']} " + " ".join(f"{k}{row[k]}" for k in ("m", "v", "r", "f") if k in row)


def test_every_row_of_the_table_has_a_picture(art: dict[str, Any]) -> None:
    assert {row["id"] for row in art["tiles"]} == FLAT | STAND
    assert {row["id"] for row in art["tiles"] if row["solid"]} == STAND
    assert len(art["tiles"]) == 9 * 16 * 4
    assert len({row["id"] for row in art["items"]}) == 14
    assert [_name(r) for r in art["tiles"] + art["items"] if r["n"] < 40] == []


def test_nothing_is_drawn_outside_its_box(art: dict[str, Any]) -> None:
    assert [_name(r) for r in art["tiles"] + art["items"] if r["at"]["out"]] == []
    # 처음부터 있던 등 · 덤불은 장면 그림 그대로라 상자 끝까지 찬다
    rows = [r for r in art["items"] if not r["start"]]
    tight = [_name(r) for r in rows if any(r["at"][side] for side in SIDES)]
    assert tight == [], "물건 둘레에 테두리 자리가 없다"


@pytest.mark.parametrize("tile", sorted(FLAT | STAND))
def test_a_tile_reaches_exactly_the_joined_sides(art: dict[str, Any], tile: str) -> None:
    """이어진 변은 상자 끝까지 차고, 열린 변은 비운다(데크만 열린 변에 제 가장자리를 세운다)."""
    for row in (r for r in art["tiles"] if r["id"] == tile):
        for side, bit in SIDES.items():
            joined = bool(row["m"] & bit)
            if joined or tile == "deck":
                assert row["at"][side] > 0, (_name(row), side)
            else:
                assert row["at"][side] == 0, (_name(row), side)


def test_joined_shapes_are_all_different(art: dict[str, Any]) -> None:
    for tile in FLAT | STAND:
        shapes = {r["hash"] for r in art["tiles"] if r["id"] == tile and r["v"] == 1}
        assert len(shapes) == 16, tile
    full = [r for r in art["tiles"] if r["id"] in FLAT and r["m"] == 15]
    assert {r["n"] for r in full} == {256}, "사방이 이어진 밟는 칸은 빈 점이 없다"


def test_a_wall_two_tiles_deep_has_no_hole_in_the_middle(art: dict[str, Any]) -> None:
    """찬 모서리(`nookMask`)를 주면 가운데가 윗면 재료로만 찬다 — 안 주면 구멍이 남는다."""
    assert [tile for tile, _, _ in art["nook"]] == ["wall", "hedge"]
    for tile, bare, filled in art["nook"]:
        assert bare > 0 and filled == 0, (tile, bare, filled)


def test_the_same_call_gives_the_same_picture(art: dict[str, Any]) -> None:
    rows = art["tiles"] + art["items"]
    assert [_name(r) for r in rows if not r["again"]] == [], "구워 둔 그림을 다시 쓰지 않는다"
    assert [_name(r) for r in rows if not r["same"]] == [], "새로 구우면 점이 다르다"
    assert art["vars"] == [0, 1, 2, 3]


def test_boxes_stand_on_their_cells(art: dict[str, Any]) -> None:
    for row in art["tiles"]:  # 칸 (3, 5)
        spot = row["spot"]
        if row["solid"]:
            assert (row["w"], row["h"]) == (18, 24)
            assert (spot["x"], spot["y"] + row["h"]) == (47, 97)
            assert spot["sy"] == 5 * 16 + 12
        else:
            assert (row["w"], row["h"]) == (16, 16)
            assert spot == {"x": 48, "y": 80}
    for row in art["items"]:  # 첫 칸 (4, 6)
        if row["start"]:
            continue  # 장면과 같은 자리 — 아래 시험이 본다
        spot, foot = row["spot"], (6 + row["h0"]) * 16
        assert row["h"] == row["h0"] * 16 + row["up"] + 2
        assert spot["y"] + row["h"] == foot + 1
        assert spot["sy"] == foot - 2
        side = (row["w"] - 2 - row["w0"] * 16) // 2
        assert 0 <= side <= 8
        assert spot["x"] == 4 * 16 - 1 - side, "칸 가운데에 서지 않는다"
        assert row["low"] >= row["h"] - 3, (_name(row), "발이 땅에서 떠 있다")


def test_start_things_stand_where_the_scene_put_them(art: dict[str, Any]) -> None:
    """처음부터 있던 등 · 덤불을 같은 칸에 물건으로 놓으면 그림 · 자리 · 그리는 차례 · 그림자 · 빛이
    장면에 세운 것과 같다 — 집어 옮겨도 다른 것으로 보이지 않는다."""
    assert [b["id"] for b in art["born"]] == ["farm_lamp", "farm_bush"]
    for b in art["born"]:
        assert b["scene"][0] is True and b["scene"] == b["deco"], b["id"]
    assert [r["id"] for r in art["items"] if r["start"]] == ["farm_lamp"] * 2 + ["farm_bush"] * 2


def test_turning_and_frames_change_the_picture(art: dict[str, Any]) -> None:
    by = {(r["id"], r["r"], r["f"]): r["hash"] for r in art["items"]}
    for name in {r["id"] for r in art["items"]}:
        assert by[name, 0, 0] != by[name, 1, 0], name
    assert len({by["windmill", 0, f] for f in (0, 1, 2)}) == 3
    assert by["lantern", 0, 0] != by["lantern", 0, 1]


def test_a_lit_lantern_shines_where_its_light_is(art: dict[str, Any]) -> None:
    for row in art["items"]:
        assert bool(row["light"]) == row["lit"], row["id"]
        if not row["lit"]:
            continue
        if row["f"] == 0:
            assert row["glow"] >= BRIGHT, _name(row)
        else:
            assert 0 < row["glow"] <= DIM, _name(row)


def test_crops_keep_their_box_and_grow(art: dict[str, Any]) -> None:
    assert [len(row) for row in art["crops"]] == [days + 1 for days in art["days"]]
    for row in art["crops"]:
        assert {(s["w"], s["h"]) for s in row} == {(18, 34)}
        assert len({s["hash"] for s in row}) == len(row), "자란 단계가 같은 그림이다"
        assert {s["low"] for s in row} <= {31, 32}, "밑줄이 1점 넘게 다르다"
        assert row[-1]["n"] > row[0]["n"] * 2
    dry, wet = art["soil"]
    assert (dry["w"], dry["h"], dry["n"], wet["n"]) == (16, 16, 256, 256)
    assert dry["hash"] != wet["hash"]


def test_a_wider_house_grows_upward_from_the_same_floor(art: dict[str, Any]) -> None:
    small, mid, tall = art["houses"]
    assert art["house0"]
    assert small["hash"] == HOUSE0, "안 넓힌 집의 그림이 바뀌었다"
    assert (small["w"], small["h"]) == (98, 98)
    assert small["w"] == mid["w"] == tall["w"]
    assert small["h"] < mid["h"] < tall["h"] <= 7 * 16 + 9, "장면 맨 위에서 잘린다"
    assert small["low"] == mid["low"] == tall["low"]
    for house in art["houses"]:
        assert house["again"]
        assert [n for n, _ in house["lights"] if n < 5] == [], "빛 자리에 창유리가 없다"
        assert [v for _, v in house["lights"] if v < BRIGHT] == [], "빛 자리가 어둡다"
    assert [len(h["lights"]) for h in art["houses"]] == [2, 3, 5]
