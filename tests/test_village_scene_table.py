# Purpose: 텃밭마을 장면 표(막힘 · 쓸 거리 · 빛 · 자리 · 물건 발 점)와 물건 그림 상자를 못박는다.

"""게임 문서의 장면 짓기(`frontend/village/scenes.js` 의 `buildVillage` · `buildFarm`)와 물건
그림(`art/objects.js` 의 `buildArt`)을 node 에서 그대로 돌려 `tests/fixtures/community/
village_scene_table.json` 과 견준다. 캔버스는 이 파일의 작은 점 캔버스가 대신한다(사각 · 점 자료
읽기 · 쓰기 · 붙이기만 있으면 그림이 그려진다).

그림을 다시 그려도 놀이는 그대로여야 한다 — 그래서 벡터에는 그림이 아니라 **자리**만 둔다.

- **장면**: 칸마다 땅 · 꽃 · 막힘 · 울타리, 나가는 칸, 쓸 거리(act), 빛, 앉는 자리, 우편함 자리.
- **광장**: 벡터의 `v` 는 놀이 마당을 잇기 앞 광장(위 26줄)이다. 마당을 이은 마을에서도 그 안의
  것은 하나도 움직이지 않는다 — 다른 것은 마당으로 내려가는 길 칸(`WAY`)과 더한 긴 의자 둘 ·
  화단 넷(`BENCHES` · `BEDS`)뿐이다. 이 벡터는 다시 짓지 않는다.
- **놀이 마당**(`yard`): 아래 열 줄의 칸 · 물건 · 빛. 첫 자리에서 마당 어디든 걸어갈 수 있다.
- **물건**: 놓은 차례대로 그림 이름 · 왼쪽 끝 · 아래 끝(그림을 놓은 y + 그림 높이) · 그리는 차례
  y · 바닥 그림자 · 갈래. 그림자 · 갈래가 없던 물건에 새로 다는 것은 된다.
- **그림 상자**: 폭은 그대로, 높이는 위로 8점까지만 는다. 맨 아래 불투명 줄은 그림 아래 끝에서
  같은 곳이라 발 자리가 밀리지 않는다.
- **가림**: 걸을 수 있는 칸(나가는 칸 빼고)에 선 사람의 얼굴은 어디서나 절반 넘게 보인다 —
  칸 가운데와, 아래가 막힌 칸에서는 더 내려갈 수 없는 줄에서도. 얼굴을 덮는 나무 · 가로등 ·
  게시판 · 가게 간판은 비쳐 그리고(`draw.js` 의 `hidesFace`), 비친 물건은 그 진하기(`see`)만큼
  가린 것으로 겹치는 대로 곱해 센다.
- **나가는 칸**: 장면 끝의 길 어귀는 잎에 덮이지 않아 길이 트여 보인다.
- **빛**: 그림을 바꿔도 빛 자리에는 불 켜진 가로등 유리 · 집 창이 있다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

PROJECT_ROOT = Path(__file__).resolve().parents[1]
GAME_DIR = PROJECT_ROOT / "frontend" / "village"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "community" / "village_scene_table.json"
# 그림 상자가 위로 자랄 수 있는 점 수
GROW_MAX = 8
# 놀이 마당이 시작하는 줄 — 그 위가 광장
YARD = 26
# 광장에서 마당으로 내려가는 길이 된 칸 · 그 위에서 걷은 테두리 나무 · 더한 긴 의자 · 화단
# (모두 [x, y])
WAY = {(x, y) for x in (19, 20) for y in range(22, YARD)}
CUT = [(19, 25), (20, 25)]
BENCHES = [(15, 9), (23, 9)]
BEDS = [(11, 7), (27, 7), (11, 15), (27, 15)]
# 그네 다리 바로 뒤 칸 — 기둥 사이가 비어 있어 비치지 않는다. 얼굴이 보이는 점 수(144 가운데)
SWING_LEGS = {(22, 32): 65, (26, 32): 65}
# 불 켜진 유리 · 창의 밝기(0~255) — 테 · 기둥은 이보다 어둡다
BRIGHT = 180

# 점 캔버스 — 칠하기(사각 · 색 글 #rrggbb · #rrggbbaa · rgba) · 점 자료 · 그림 붙이기 · 좌우 뒤집기
CANVAS_JS = r"""
class Dots {
  constructor(data, w, h) { this.data = data; this.width = w; this.height = h; }
}
globalThis.ImageData = Dots;
const colorCache = new Map();
function rgbaOf(col) {
  let c = colorCache.get(col);
  if (c) return c;
  const hex = /^#([0-9a-f]{6})([0-9a-f]{2})?$/i.exec(col);
  if (hex) {
    const n = parseInt(hex[1], 16);
    c = [(n >> 16) & 255, (n >> 8) & 255, n & 255, hex[2] ? parseInt(hex[2], 16) / 255 : 1];
  } else {
    const m = /^rgba\(([^)]*)\)$/.exec(col);
    if (!m) throw new Error('모르는 색 글: ' + col);
    c = m[1].split(',').map(Number);
  }
  colorCache.set(col, c);
  return c;
}
class Ctx {
  constructor(canvas) {
    this.c = canvas; this.fillStyle = '#' + '000000'; this.flip = 0;
    this.buf = null;
  }
  get d() {
    const n = this.c.width * this.c.height * 4;
    if (!this.buf || this.buf.length !== n) this.buf = new Uint8ClampedArray(n);
    return this.buf;
  }
  translate(x) { this.flip = x; }
  scale() {}
  put(X, Y, r, g, b, a) {
    if (X < 0 || Y < 0 || X >= this.c.width || Y >= this.c.height || a <= 0) return;
    const d = this.d, i = (Y * this.c.width + X) * 4, da = d[i + 3] / 255, oa = a + da * (1 - a);
    const mix = (s, t) => (s * a + t * da * (1 - a)) / oa;
    d[i] = mix(r, d[i]); d[i + 1] = mix(g, d[i + 1]); d[i + 2] = mix(b, d[i + 2]);
    d[i + 3] = oa * 255;
  }
  fillRect(X, Y, W, H) {
    const [r, g, b, a] = rgbaOf(this.fillStyle);
    for (let y = Y; y < Y + H; y++) for (let x = X; x < X + W; x++) this.put(x, y, r, g, b, a);
  }
  getImageData(X, Y, W, H) {
    if (X || Y || W !== this.c.width || H !== this.c.height) throw new Error('통째로만 읽는다');
    return new Dots(new Uint8ClampedArray(this.d), W, H);
  }
  putImageData(img) { this.d.set(img.data); }
  drawImage(src, X, Y) {
    const s = src.getContext('2d').d, w = src.width;
    for (let y = 0; y < src.height; y++) for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4;
      const at = this.flip ? this.flip - 1 - (X + x) : X + x;
      this.put(at, Y + y, s[i], s[i + 1], s[i + 2], s[i + 3] / 255);
    }
  }
}
globalThis.document = {
  createElement() {
    const c = { width: 0, height: 0 };
    const x = new Ctx(c);
    c.getContext = () => x;
    return c;
  },
};
"""

_RUNNER = (
    CANVAS_JS
    + r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const { ART, SC } = await import(input.state);
  const Objects = await import(input.objects);
  const Scenes = await import(input.scenes);
  const { hidesFace } = await import(input.draw);
  Objects.buildArt();
  SC.v = Scenes.buildVillage(); SC.f = Scenes.buildFarm();
  const names = new Map();
  ART.tree.slice(0, 3).forEach((s, i) => names.set(s, 'tree' + i));
  const plain = ['bush', 'rock', 'lamp', 'fountain', 'shop', 'board', 'bench', 'bin', 'house'];
  const yard = ['bed', 'table', 'stool', 'swing', 'swingSeat', 'sign'];
  for (const k of [...plain, ...yard]) names.set(ART[k], k);
  const sprites = { fence: Objects.fenceSprite(15), mail: Objects.mailSprite(input.mailColor) };
  for (const [s, name] of names) sprites[name] = s;
  const boxOf = (s) => {
    const d = s.getContext('2d').d, n = [1e9, 1e9, -1, -1];
    for (let y = 0; y < s.height; y++) for (let x = 0; x < s.width; x++) {
      if (!d[(y * s.width + x) * 4 + 3]) continue;
      n[0] = Math.min(n[0], x); n[1] = Math.min(n[1], y);
      n[2] = Math.max(n[2], x); n[3] = Math.max(n[3], y);
    }
    // 폭 · 높이 · 불투명 상자의 왼쪽 · 위 · 오른쪽 여백과 아래 여백(그림 끝에서 센다)
    return [s.width, s.height, n[0], n[1], s.width - 1 - n[2], s.height - 1 - n[3]];
  };
  const boxes = Object.fromEntries(Object.entries(sprites).map(([name, s]) => [name, boxOf(s)]));
  // 잎을 낮춘 나무는 같은 나무로 센다(상자 · 발 자리는 같고 위 여백만 는다)
  const low = ART.tree.slice(3).map(boxOf);
  ART.tree.slice(3).forEach((s, i) => names.set(s, 'tree' + i));
  const rows = (sc, a) => {
    const out = [];
    for (let y = 0; y < sc.h; y++) out.push(Array.from(a.slice(y * sc.w, (y + 1) * sc.w)).join(''));
    return out;
  };
  // 그 세상 점 둘레 두 점 안에서 물건 그림의 가장 밝은 점 — 그림이 없으면 0
  const glow = (sc) => sc.lights.map(([wx, wy]) => {
    let best = 0;
    for (const o of sc.objs) for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) {
      const x = wx + i - o.x, y = wy + j - o.y, s = o.spr;
      if (x < 0 || y < 0 || x >= s.width || y >= s.height) continue;
      const d = s.getContext('2d').d, k = (y * s.width + x) * 4;
      if (d[k + 3]) best = Math.max(best, 0.299 * d[k] + 0.587 * d[k + 1] + 0.114 * d[k + 2]);
    }
    return Math.round(best);
  });
  const table = (sc) => ({
    w: sc.w, h: sc.h, ground: rows(sc, sc.g), flowers: rows(sc, sc.deco),
    solid: rows(sc, sc.solid), fence: rows(sc, sc.fence),
    walk: rows(sc, sc.solid.map((_, i) => +!Scenes.blockedIn(sc, i % sc.w, (i / sc.w) | 0))),
    exits: sc.exits, acts: sc.acts, lights: sc.lights, seats: sc.seats, mail: sc.mailSlots || [],
    objs: sc.objs.map((o) => [
      names.get(o.spr), o.x, o.y + o.spr.height, o.sy, o.sh || null, o.kind || null,
    ]),
  });
  // 그 세상 점이 물건 그림에 덮이나
  const on = (o, x, y) => {
    const a = x - o.x, b = y - o.y, s = o.spr;
    if (a < 0 || b < 0 || a >= s.width || b >= s.height) return false;
    return s.getContext('2d').d[(b * s.width + a) * 4 + 3] > 0;
  };
  // 걸을 수 있는 칸마다 선 사람 얼굴(12×12)이 보이는 몫 — 앞의 물건마다 가린 만큼 곱한다
  const faces = (sc) => {
    const out = [], shut = (x, y) => Scenes.blockedIn(sc, x, y);
    for (let ty = 0; ty < sc.h; ty++) for (let tx = 0; tx < sc.w; tx++) {
      if (shut(tx, ty) || Scenes.onExit(sc, tx, ty)) continue;
      for (const down of shut(tx, ty + 1) ? [11, 16] : [11]) {
        const fx = tx * 16 + 8, fy = ty * 16 + down;
        const front = sc.objs.filter((o) => o.sy > fy).map((o) => [o, hidesFace(o, fx, fy)]);
        let seen = 0;
        for (let y = fy - 24; y < fy - 12; y++) for (let x = fx - 6; x < fx + 6; x++) {
          seen += front.reduce((k, [o, thin]) => (on(o, x, y) ? k * (thin ? 1 - o.see : 0) : k), 1);
        }
        if (seen < 72) out.push([tx, ty, down, Math.round(seen)]);
      }
    }
    return out;
  };
  const hidden = { v: faces(SC.v), f: faces(SC.f) };
  // 장면 끝의 나가는 칸(길 어귀)이 물건 그림에 덮이는 몫(%) — 집 문은 집 그림 안이라 뺀다
  const ways = (sc) => sc.exits.filter((e) => e.x === 0 || e.x === sc.w - 1).map((e) => {
    let n = 0;
    for (let y = e.y * 16; y < (e.y + e.h) * 16; y++) for (let x = 0; x < 16; x++) {
      if (sc.objs.some((o) => on(o, e.x * 16 + x, y))) n++;
    }
    return Math.round((100 * n) / (16 * 16 * e.h));
  });
  const exits = { v: ways(SC.v), f: ways(SC.f) };
  const glows = { v: glow(SC.v), f: glow(SC.f) };
  const tables = { v: table(SC.v), f: table(SC.f) };
  console.log(JSON.stringify({ boxes, ...tables, glow: glows, hidden, exits, low }));
}
main().catch((e) => { console.error(e); process.exit(1); });
"""
)


def scene_table(game_dir: Path) -> dict[str, Any]:
    """그 게임 원천으로 지은 마을 · 농장 장면 표와 물건 그림 상자."""
    data = {
        "state": (game_dir / "state.js").resolve().as_uri(),
        "objects": (game_dir / "art" / "objects.js").resolve().as_uri(),
        "scenes": (game_dir / "scenes.js").resolve().as_uri(),
        "draw": (game_dir / "draw.js").resolve().as_uri(),
        "mailColor": "#e76f51",
    }
    found = run_js_json(_RUNNER, what="장면 표", stdin=json.dumps(data))
    assert isinstance(found, dict)
    return found


@pytest.fixture(scope="module")
def now() -> dict[str, Any]:
    return scene_table(GAME_DIR)


@pytest.fixture(scope="module")
def want() -> dict[str, Any]:
    loaded = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


@pytest.mark.parametrize(
    "part",
    [
        "w",
        "h",
        "ground",
        "flowers",
        "solid",
        "fence",
        "exits",
        "acts",
        "lights",
        "seats",
        "mail",
    ],
)
def test_the_farm_table_does_not_move(now: dict[str, Any], want: dict[str, Any], part: str) -> None:
    assert now["f"][part] == want["f"][part]


def _same_spots(got: list[Any], old: list[Any]) -> None:
    """그림 이름 · 왼쪽 끝 · 아래 끝 · 그리는 차례 — 그림을 키워도 아래 끝은 그대로다."""
    assert len(got) == len(old)
    for mine, base in zip(got, old, strict=True):
        assert mine[:4] == base[:4]
        assert base[4] is None or mine[4] == base[4], base
        assert base[5] is None or mine[5] == base[5], base


def test_every_farm_object_stands_on_the_same_spot(
    now: dict[str, Any], want: dict[str, Any]
) -> None:
    _same_spots(now["f"]["objs"], want["f"]["objs"])


def _changed(got: list[str], old: list[str]) -> dict[tuple[int, int], str]:
    """광장 줄에서 값이 바뀐 칸과 지금 값."""
    rows = zip(got[:YARD], old, strict=True)
    return {
        (x, y): a
        for y, (mine, base) in enumerate(rows)
        for x, (a, b) in enumerate(zip(mine, base, strict=True))
        if a != b
    }


def test_the_square_keeps_every_cell(now: dict[str, Any], want: dict[str, Any]) -> None:
    """놀이 마당을 이어도 광장의 땅 · 꽃 · 막힘 · 울타리는 그대로 — 다른 것은 길이 된 칸(흙길 ·
    꽃 없음 · 막힘 없음)과 더한 긴 의자 · 화단 칸(막힘)뿐이다."""
    mine, old = now["v"], want["v"]
    assert (mine["w"], len(old["ground"])) == (old["w"], YARD)
    path = mine["ground"][17][19]
    assert set(_changed(mine["ground"], old["ground"]).items()) == {(c, path) for c in WAY}
    flowers = _changed(mine["flowers"], old["flowers"])
    assert set(flowers) <= WAY and set(flowers.values()) <= {"0"}
    assert {mine["flowers"][y][x] for x, y in WAY} == {"0"}
    solid = {cell: "0" for cell in CUT}
    solid |= {(x + i, y): "1" for x, y in BENCHES + BEDS for i in range(2)}
    assert _changed(mine["solid"], old["solid"]) == solid
    assert {mine["solid"][y][x] for x, y in WAY} == {"0"}
    assert _changed(mine["fence"], old["fence"]) == {}


def test_the_square_keeps_its_places(now: dict[str, Any], want: dict[str, Any]) -> None:
    """출구 · 우편함 자리는 그대로, 쓸 거리 · 빛 · 앉는 자리는 옛것이 앞에 그대로 있고 더한 것이
    뒤에 붙는다 — 광장에 더한 쓸 거리는 화단 넷, 자리는 긴 의자 둘의 넷뿐이다. 쓸 거리의 이름은
    가게만 창 이름(「가게」 — 씨앗 · 가구 말고도 꾸밈 · 넓히기 · 동물을 판다)을 따른다."""
    mine, old = now["v"], want["v"]
    assert mine["exits"] == old["exits"] and mine["mail"] == old["mail"]
    renamed = {"씨앗 · 가구 가게": "가게"}
    acts = [{**a, "label": renamed.get(a["label"], a["label"])} for a in old["acts"]]
    assert mine["acts"][: len(acts)] == acts
    for part in ("lights", "seats"):
        assert mine[part][: len(old[part])] == old[part], part
    assert mine["acts"][len(acts) :] == [
        {"kind": "bed", "x": x, "y": y, "w": 2, "h": 1, "label": "화단"} for x, y in BEDS
    ]
    assert all(light[1] >= YARD * 16 for light in mine["lights"][len(old["lights"]) :])
    added = [s for s in mine["seats"][len(old["seats"]) :] if s["y"] < YARD]
    assert [(s["kind"], s["x"], s["y"]) for s in added] == [
        ("bench", x + i, y) for x, y in BENCHES for i in range(2)
    ]


def test_every_square_object_stands_on_the_same_spot(
    now: dict[str, Any], want: dict[str, Any]
) -> None:
    """놓은 차례까지 그대로 — 길 위 테두리 나무 둘만 걷고, 더한 의자 · 화단은 그 뒤에 온다."""
    cut = {(x * 16 + 8, y * 16 + 14) for x, y in CUT}
    old = [o for o in want["v"]["objs"] if tuple((o[4] or [])[:2]) not in cut]
    assert len(old) == len(want["v"]["objs"]) - len(CUT)
    objs = now["v"]["objs"]
    _same_spots(objs[: len(old)], old)
    added = [(o[0], (o[1] + 1) // 16, (o[2] - 17) // 16) for o in objs[len(old) :]]
    new = [("bench", *cell) for cell in BENCHES] + [("bed", *cell) for cell in BEDS]
    assert added[: len(new)] == new
    assert all(y >= YARD for _, _, y in added[len(new) :])


def test_the_yard_is_pinned(now: dict[str, Any], want: dict[str, Any]) -> None:
    """놀이 마당 열 줄 — 칸 · 물건 · 빛. 놀이 탁자 넷(탁자 하나에 걸상 둘) · 그네 틀 하나 ·
    긴 의자 넷 · 가로등 넷 · 표지판 하나."""
    mine, yard = now["v"], want["yard"]
    assert mine["h"] == YARD + len(yard["ground"])
    for part in ("ground", "flowers", "solid", "fence"):
        assert mine[part][YARD:] == yard[part], part
    objs = [o for o in mine["objs"] if (o[2] - 17) // 16 >= YARD]
    _same_spots(objs, yard["objs"])
    assert [light for light in mine["lights"] if light[1] >= YARD * 16] == yard["lights"]
    count = {name: sum(o[0] == name for o in objs) for name in ("table", "stool", "swing")}
    count |= {name: sum(o[0] == name for o in objs) for name in ("bench", "lamp", "sign")}
    assert count == {"table": 4, "stool": 8, "swing": 1, "bench": 4, "lamp": 4, "sign": 1}


def test_everywhere_in_the_yard_can_be_walked_to(now: dict[str, Any]) -> None:
    """마을 첫 자리에서 걸어서 — 마당의 걸을 수 있는 칸은 모두 이어지고, 자리마다 일어설 칸 ·
    화단마다 곁 칸에 닿는다."""
    walk = now["v"]["walk"]
    stages = json.loads(FIXTURE.with_name("village_stages.json").read_text(encoding="utf-8"))
    x0, y0, _ = stages["table"]["VILLAGE"]["start"]
    seen, todo = {(x0, y0)}, [(x0, y0)]
    while todo:
        x, y = todo.pop()
        for cell in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            i, j = cell
            inside = 0 <= j < len(walk) and 0 <= i < len(walk[0])
            if inside and walk[j][i] == "1" and cell not in seen:
                seen.add(cell)
                todo.append(cell)
    rows = range(YARD, len(walk))
    cells = {(x, y) for y in rows for x in range(len(walk[0])) if walk[y][x] == "1"}
    assert cells and not cells - seen
    assert [s for s in now["v"]["seats"] if tuple(s["stand"]) not in seen] == []
    beds = [a for a in now["v"]["acts"] if a["kind"] == "bed"]
    assert all((a["x"] + i, a["y"] + 1) in seen for a in beds for i in range(2))


def test_sprites_grow_only_upward(now: dict[str, Any], want: dict[str, Any]) -> None:
    assert now["boxes"].keys() == want["boxes"].keys()
    for name, (w, h, _left, _top, _right, under) in want["boxes"].items():
        got = now["boxes"][name]
        assert got[0] == w, name
        assert h <= got[1] <= h + GROW_MAX, name
        assert got[5] == under, f"{name}: 맨 아래 줄이 밀림"


def test_a_low_tree_only_lowers_its_leaves(now: dict[str, Any]) -> None:
    """길 어귀의 잎을 낮춘 나무 셋 — 상자 · 양옆 · 맨 아래 줄은 보통 나무와 같고 위 끝만
    내려온다."""
    for i, (w, h, left, top, right, under) in enumerate(now["low"]):
        full = now["boxes"][f"tree{i}"]
        assert [w, h, left, right, under] == [*full[:3], *full[4:]], i
        assert top == full[3] + GROW_MAX, i
    assert len(now["low"]) == 3


def test_the_lights_still_shine_from_the_art(now: dict[str, Any]) -> None:
    """빛 자리마다 그 물건 그림의 불 켜진 유리 · 창이 있다."""
    for scene in ("v", "f"):
        assert now["glow"][scene], scene
        assert [v for v in now["glow"][scene] if v < BRIGHT] == [], scene


def test_a_face_never_disappears_behind_the_art(now: dict[str, Any]) -> None:
    """얼굴이 절반 넘게 덮이는 자리가 없다 — 남은 것은 [가로, 세로, 칸 안 발 줄, 보이는 점 수(144
    가운데)]이고 그네 다리 바로 뒤 두 칸뿐이다."""
    hidden = now["hidden"]
    assert hidden["f"] == []
    assert [row for row in hidden["v"] if row[3] < SWING_LEGS.get((row[0], row[1]), 72)] == []


def test_the_way_out_stays_open(now: dict[str, Any]) -> None:
    """마을 ↔ 농장 길 어귀 — 나가는 칸이 물건 그림에 덮이는 몫은 넷에 하나를 넘지 않는다."""
    for scene in ("v", "f"):
        assert len(now["exits"][scene]) == 1, scene
        assert now["exits"][scene][0] <= 25, scene
