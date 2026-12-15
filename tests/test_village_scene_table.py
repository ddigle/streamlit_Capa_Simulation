# Purpose: 텃밭마을 장면 표(막힘 · 쓸 거리 · 빛 · 자리 · 물건 발 점)와 물건 그림 상자를 못박는다.

"""게임 문서의 장면 짓기(`frontend/village/scenes.js` 의 `buildVillage` · `buildFarm`)와 물건
그림(`art/objects.js` 의 `buildArt`)을 node 에서 그대로 돌려 `tests/fixtures/community/
village_scene_table.json` 과 견준다. 캔버스는 이 파일의 작은 점 캔버스가 대신한다(사각 · 점 자료
읽기 · 쓰기 · 붙이기만 있으면 그림이 그려진다).

그림을 다시 그려도 놀이는 그대로여야 한다 — 그래서 벡터에는 그림이 아니라 **자리**만 둔다.

- **장면**: 칸마다 땅 · 꽃 · 막힘 · 울타리, 나가는 칸, 쓸 거리(act), 빛, 앉는 자리, 우편함 자리.
- **물건**: 놓은 차례대로 그림 이름 · 왼쪽 끝 · 아래 끝(그림을 놓은 y + 그림 높이) · 그리는 차례
  y · 바닥 그림자 · 갈래. 그림자 · 갈래가 없던 물건에 새로 다는 것은 된다.
- **그림 상자**: 폭은 그대로, 높이는 위로 8점까지만 는다. 맨 아래 불투명 줄은 그림 아래 끝에서
  같은 곳이라 발 자리가 밀리지 않는다.
- **가림**: 걸을 수 있는 칸(나가는 칸 빼고)에 선 사람의 얼굴은 어디서나 보인다 — 나무 잎에
  덮이는 칸에서는 그 나무가 비쳐 보여야(`draw.js` 의 `hidesFace`) 한다.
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
  ART.tree.forEach((s, i) => names.set(s, 'tree' + i));
  for (const k of ['bush', 'rock', 'lamp', 'fountain', 'shop', 'board', 'bench', 'bin', 'house']) {
    names.set(ART[k], k);
  }
  const sprites = { fence: Objects.fenceSprite(15), mail: Objects.mailSprite(input.mailColor) };
  for (const [s, name] of names) sprites[name] = s;
  const boxes = {};
  for (const [name, s] of Object.entries(sprites)) {
    const d = s.getContext('2d').d, n = [1e9, 1e9, -1, -1];
    for (let y = 0; y < s.height; y++) for (let x = 0; x < s.width; x++) {
      if (!d[(y * s.width + x) * 4 + 3]) continue;
      n[0] = Math.min(n[0], x); n[1] = Math.min(n[1], y);
      n[2] = Math.max(n[2], x); n[3] = Math.max(n[3], y);
    }
    // 폭 · 높이 · 불투명 상자의 왼쪽 · 위 · 오른쪽 여백과 아래 여백(그림 끝에서 센다)
    boxes[name] = [s.width, s.height, n[0], n[1], s.width - 1 - n[2], s.height - 1 - n[3]];
  }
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
    exits: sc.exits, acts: sc.acts, lights: sc.lights, seats: sc.seats, mail: sc.mailSlots || [],
    objs: sc.objs.map((o) => [
      names.get(o.spr), o.x, o.y + o.spr.height, o.sy, o.sh || null, o.kind || null,
    ]),
  });
  // 걸을 수 있는 칸마다 가운데에 선 사람 얼굴(12×12)이 보이는 몫 — 비쳐 보이는 나무는 안 가린 셈
  const faces = (sc) => {
    const out = [];
    for (let ty = 0; ty < sc.h; ty++) for (let tx = 0; tx < sc.w; tx++) {
      if (Scenes.blockedIn(sc, tx, ty) || Scenes.onExit(sc, tx, ty)) continue;
      const fx = tx * 16 + 8, fy = ty * 16 + 11;
      const clear = (o) => hidesFace && o.kind === 'tree' && hidesFace(o, fx, fy);
      const front = sc.objs.filter((o) => o.sy > fy && !clear(o));
      let seen = 0;
      for (let y = fy - 24; y < fy - 12; y++) for (let x = fx - 6; x < fx + 6; x++) {
        const hit = front.some((o) => {
          const a = x - o.x, b = y - o.y, s = o.spr;
          if (a < 0 || b < 0 || a >= s.width || b >= s.height) return false;
          return s.getContext('2d').d[(b * s.width + a) * 4 + 3] > 0;
        });
        if (!hit) seen++;
      }
      if (seen < 72) out.push([tx, ty, seen]);
    }
    return out;
  };
  const hidden = { v: faces(SC.v), f: faces(SC.f) };
  const glows = { v: glow(SC.v), f: glow(SC.f) };
  console.log(JSON.stringify({ boxes, v: table(SC.v), f: table(SC.f), glow: glows, hidden }));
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


@pytest.mark.parametrize("scene", ["v", "f"])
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
def test_the_scene_table_does_not_move(
    now: dict[str, Any], want: dict[str, Any], scene: str, part: str
) -> None:
    assert now[scene][part] == want[scene][part]


@pytest.mark.parametrize("scene", ["v", "f"])
def test_every_object_stands_on_the_same_spot(
    now: dict[str, Any], want: dict[str, Any], scene: str
) -> None:
    """그림 이름 · 왼쪽 끝 · 아래 끝 · 그리는 차례 — 그림을 키워도 아래 끝은 그대로다."""
    got, old = now[scene]["objs"], want[scene]["objs"]
    assert len(got) == len(old)
    for mine, base in zip(got, old, strict=True):
        assert mine[:4] == base[:4]
        assert base[4] is None or mine[4] == base[4], base
        assert base[5] is None or mine[5] == base[5], base


def test_sprites_grow_only_upward(now: dict[str, Any], want: dict[str, Any]) -> None:
    assert now["boxes"].keys() == want["boxes"].keys()
    for name, (w, h, _left, _top, _right, under) in want["boxes"].items():
        got = now["boxes"][name]
        assert got[0] == w, name
        assert h <= got[1] <= h + GROW_MAX, name
        assert got[5] == under, f"{name}: 맨 아래 줄이 밀림"


def test_the_lights_still_shine_from_the_art(now: dict[str, Any]) -> None:
    """빛 자리마다 그 물건 그림의 불 켜진 유리 · 창이 있다."""
    for scene in ("v", "f"):
        assert now["glow"][scene], scene
        assert [v for v in now["glow"][scene] if v < BRIGHT] == [], scene


def test_a_face_never_disappears_behind_the_art(now: dict[str, Any]) -> None:
    """얼굴이 절반 넘게 덮이는 칸이 없다 — 남은 칸은 [가로, 세로, 보이는 점 수(144 가운데)]."""
    assert now["hidden"] == {"v": [], "f": []}
