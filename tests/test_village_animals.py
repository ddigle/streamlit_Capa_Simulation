# Purpose: 텃밭마을 가축 그림이 보드에서 고른 그림과 점까지 같고 자리 · 상자가 맞는지 본다.

"""게임 문서의 가축 그림(`frontend/village/art/animals.js`)을 node 의 점 캔버스
(`test_village_scene_table.py`)에서 그대로 그려 본다.

- **고른 그림 그대로**: 보드에서 고른 그림 41장의 지문(`village_herd_art.json` — 게임 코드를 안
  거치고 구운 것)과 크기 · 점이 하나도 다르지 않다.
- **새로 그린 그림 그대로**: 보드에 없는 45장(뒷모습 · 앞으로 걷는 두 걸음 · 쉬기 · 빈 먹이통 ·
  조금 남은 먹이통 · 먹이 자루)의 지문(`village_herd_own.json`)은 정본이 없어 이 코드가 낸 점이다.
  지문 없는 그림은 하나도 없다.
- **빠짐없이**: `rules/herd.js` 의 종류 × 꼴 셋 × 방향 넷 × 걸음 셋 × 자세 넷에 그림이 있다. 표에
  줄이 늘면 그림 없이는 이 시험이 멈추고, 모르는 종류는 `walk` 처럼 null 이다.
- **잘리지 않음**: 그림 상자 밖으로 찍는 점이 없고 둘레에 테두리 자리(1점)가 남는다.
- **자리 · 상자**: 발 점이 그림 가운데 맨 아랫줄에 오고, 누르기 상자는 세 걸음의 점을 딱 감싼다.
  우리 집은 제 네모 위에 서고 지붕이 장면 위로 나가지 않는다.
- **구운 그림 한 벌**: 다시 부르면 같은 그림이 오고 다 구워도 1MB 아래다. 없는 걸음 · 먹이 양은 있는
  그림으로 접혀 새로 굽지 않고, 모르는 우리는 null 이다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "community"
SHOTS: dict[str, dict[str, Any]] = json.loads(
    (FIXTURES / "village_herd_art.json").read_text(encoding="utf-8")
)["shots"]
KINDS = ("hen", "sheep", "cow")
POSES = ("walk", "stand", "eat", "rest")
# 방향 — rules/herd.js 의 walk 가 내는 번호
DOWN, UP, LEFT, RIGHT = range(4)
THINGS = {
    "coop": "house.hen",
    "barn": "house.big",
    "trough": "trough.2",
    "egg": "good.0",
    "wool": "good.1",
    "milk": "good.2",
    "trough-empty": "trough.0",
    "trough-low": "trough.1",
    "feed": "feed",
}
HERD = ("hen", "hen-baby", "sheep", "sheep-thin", "sheep-baby", "cow", "cow-baby")
# 보드에 없어 새로 그린 장의 이름
OWN_NAMES = [
    f"{who}/{view}"
    for who in HERD
    for view in ("front1", "front2", "back0", "back1", "back2", "rest")
] + ["trough-empty", "trough-low", "feed"]

_RUNNER = (
    CANVAS_JS
    + r"""
const { createHash } = require('crypto');
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
// 처음 굽는 동안 상자 밖 · 상자 끝 줄에 찍는 점을 센다(테두리는 점 자료로 둘러 안 걸린다)
let seen = null;
const put = Ctx.prototype.put;
Ctx.prototype.put = function (X, Y, r, g, b, a) {
  const { width: w, height: h } = this.c;
  if (seen && a > 0) {
    if (X < 0 || Y < 0 || X >= w || Y >= h) seen.out++;
    else if (X === 0 || Y === 0 || X === w - 1 || Y === h - 1) seen.edge++;
  }
  put.call(this, X, Y, r, g, b, a);
};
const dots = (s) => s.getContext('2d').d;
const ids = new Map();
const card = (fn) => {
  seen = { out: 0, edge: 0 };
  const s = fn(), at = seen; seen = null;
  if (!s) return null;
  const d = dots(s), w = s.width, box = [w, s.height, -1, -1]; let n = 0;
  for (let i = 3; i < d.length; i += 4) if (d[i]) {
    const x = (i >> 2) % w, y = ((i >> 2) / w) | 0; n++;
    box[0] = Math.min(box[0], x); box[1] = Math.min(box[1], y);
    box[2] = Math.max(box[2], x); box[3] = Math.max(box[3], y);
  }
  if (!ids.has(s)) ids.set(s, ids.size);
  const px = createHash('sha256').update(d).digest('hex').slice(0, 16);
  return { w, h: s.height, px, n, box, at, one: ids.get(s), again: fn() === s };
};
const flips = (a, b) => {
  const p = dots(a), q = dots(b), w = a.width;
  for (let i = 0; i < p.length; i++) {
    const c = i >> 2, x = c % w; if (p[i] !== q[(c - x + w - 1 - x) * 4 + (i & 3)]) return false;
  }
  return true;
};
async function main() {
  const A = await import(input.art), H = await import(input.herd);
  const beasts = {}, boxes = {}, flip = {}, things = {}, walks = [];
  H.KINDS.forEach((k, kind) => {
    for (let st = 0; st < 3; st++) for (const dir of [2, 0, 1, 3]) for (const pose of input.poses) {
      for (let f = 0; f < 3; f++) {
        beasts[[k.id, st, dir, pose, f]] = card(() => A.herdSprite(kind, st, dir, f, pose));
        if (dir === 3) {
          const [left, right] = [2, 3].map((d) => A.herdSprite(kind, st, d, f, pose));
          flip[[k.id, st, pose, f]] = flips(left, right);
        }
      }
      boxes[[k.id, st, dir, pose]] = A.herdBox(kind, st, dir, pose);
    }
    for (let i = 0; i < 400; i++) {
      const st = i % 3, ms = Date.UTC(2026, 5, 1) + i * 7919;
      const p = H.walk('주인' + (i % 7), i % 5, kind, ms, 37);
      const s = A.herdSprite(kind, st, p.dir, p.frame, p.pose), at = A.herdSpot(kind, st, p);
      walks.push({ kind: k.id, p, at, w: s.width, h: s.height });
    }
  });
  for (const id of ['hen', 'big']) things['house.' + id] = card(() => A.penHouseSprite(id));
  for (const n of [0, 1, 2]) things['trough.' + n] = card(() => A.troughSprite(n));
  H.KINDS.forEach((_, i) => { things['good.' + i] = card(() => A.goodSprite(i)); });
  things.feed = card(() => A.feedSprite());
  let bytes = 0; for (const s of ids.keys()) bytes += s.width * s.height * 4;
  const P = H.pens(37), p = { x: 200, y: 60, dir: 2, frame: 0, pose: 'walk' };
  const strange = [H.KINDS.length, 9, -1].map((k) => [
    A.herdSprite(k, 1, 2, 0, 'walk'), A.goodSprite(k),
    A.herdSpot(k, 1, p), A.herdBox(k, 1, 2, 'walk'),
  ]);
  // 표에 없는 걸음 · 먹이 양 — 새로 굽지 않고 있는 그림이 온다
  const step = (f) => A.herdSprite(0, 1, 2, f, 'walk'), fill = (n) => A.troughSprite(n);
  const folds = {
    steps: [3, -1, 0.5, undefined].map((f) => step(f) === step(0)),
    fills: [-1, undefined, 0.5, 5].map((n) => [0, 1, 2].findIndex((k) => fill(n) === fill(k))),
    houses: ['sheep', 'toString', undefined].map((id) => A.penHouseSprite(id)),
  };
  const houses = ['hen', 'big'].map((id) => (
    { id, rect: P[id].house, spot: A.penHouseSpot(id, P[id].house) }));
  console.log(JSON.stringify({
    kinds: H.KINDS.map((k) => k.id), beasts, boxes, flip, things, walks, bytes, strange, houses,
    trough: { cell: H.TROUGH, spot: A.troughSpot() }, folds,
  }));
}
main().catch((e) => { console.error(e.stack || e); process.exit(1); });
"""
)


@pytest.fixture(scope="module")
def art() -> dict[str, Any]:
    urls = {
        "art": (GAME_DIR / "art/animals.js").as_uri(),
        "herd": (GAME_DIR / "rules/herd.js").as_uri(),
        "poses": POSES,
    }
    found = run_js_json(_RUNNER, what="가축 그림", stdin=json.dumps(urls))
    assert isinstance(found, dict)
    return found


def _beast(art: dict[str, Any], kind: str, st: int, way: int, pose: str, fr: int = 0) -> Any:
    return art["beasts"][f"{kind},{st},{way},{pose},{fr}"]


def _shot(art: dict[str, Any], name: str) -> Any:
    """그림의 이름(`sheep-thin/walk1` · `cow/back2` · `barn`)에 맞는 게임의 부름."""
    who, _, view = name.partition("/")
    if not view:
        return art["things"][THINGS[who]]
    kind, _, look = who.partition("-")
    st = {"baby": 0, "thin": 1, "": 2}[look]
    side = view.rstrip("012")
    way = {"front": DOWN, "back": UP}.get(side, LEFT)
    pose = side if side in ("eat", "rest") else "walk"
    return _beast(art, kind, st, way, pose, int(view[len(side) :] or 0))


def _off(art: dict[str, Any], shots: dict[str, dict[str, Any]]) -> list[str]:
    got = {name: {k: _shot(art, name)[k] for k in ("w", "h", "px")} for name in shots}
    return [name for name in shots if got[name] != shots[name]]


def test_the_chosen_pictures_are_kept_to_the_dot(art: dict[str, Any]) -> None:
    assert len(SHOTS) == 41
    assert len({shot["px"] for shot in SHOTS.values()}) == 41
    assert _off(art, SHOTS) == []


def test_the_pictures_drawn_here_are_kept_to_the_dot(art: dict[str, Any]) -> None:
    own = json.loads((FIXTURES / "village_herd_own.json").read_text(encoding="utf-8"))["shots"]
    assert list(own) == OWN_NAMES
    assert _off(art, own) == []
    # 오른쪽(왼쪽을 뒤집은 것)을 빼고 나오는 모든 그림에 지문이 있다
    kept = {shot["px"] for shot in [*SHOTS.values(), *own.values()]}
    beasts = [s for name, s in art["beasts"].items() if name.split(",")[2] != str(RIGHT)]
    shown = {s["px"] for s in [*beasts, *art["things"].values()]}
    assert len(kept) == 41 + 45 and shown == kept


def test_every_kind_has_a_picture_for_every_step(art: dict[str, Any]) -> None:
    assert art["kinds"] == list(KINDS)
    assert len(art["beasts"]) == 3 * 3 * 4 * 4 * 3
    assert [name for name, s in art["beasts"].items() if not s or s["n"] < 80] == []
    assert [name for name, s in art["things"].items() if not s or s["n"] < 60] == []
    assert art["strange"] == [[None] * 4] * 3, "모르는 종류는 그림도 자리도 없다"


def test_nothing_is_drawn_outside_its_box(art: dict[str, Any]) -> None:
    rows = {**art["beasts"], **art["things"]}
    assert [name for name, s in rows.items() if s["at"]["out"]] == []
    # 오른쪽은 왼쪽 그림을 통째로 뒤집어 찍는다 — 테두리까지 찍히니 왼쪽에서 본다
    whole = {name for name in art["beasts"] if name.split(",")[2] == str(RIGHT)}
    tight = [name for name, s in rows.items() if s["at"]["edge"] and name not in whole]
    assert tight == [], "둘레에 테두리 자리가 없다"


def test_baked_once_and_light(art: dict[str, Any]) -> None:
    rows = [*art["beasts"].values(), *art["things"].values()]
    assert all(s["again"] for s in rows), "구워 둔 그림을 다시 쓰지 않는다"
    assert art["bytes"] < 1024 * 1024
    assert art["folds"] == {
        "steps": [True] * 4,
        "fills": [0, 0, 1, 2],
        "houses": [None] * 3,
    }


@pytest.mark.parametrize("kind", KINDS)
def test_steps_turns_and_looks_differ(art: dict[str, Any], kind: str) -> None:
    for st in range(3):
        for way in range(4):
            steps = {_beast(art, kind, st, way, "walk", f)["px"] for f in range(3)}
            assert len(steps) == 3, (kind, st, way, "걸음이 안 보인다")
            still, walking = (_beast(art, kind, st, way, pose) for pose in ("stand", "walk"))
            assert still["one"] == walking["one"], "선 모습은 걸음 0 이다"
        views = {_beast(art, kind, st, way, "stand")["px"] for way in range(4)}
        assert len(views) == 4, (kind, st, "방향이 안 보인다")
        for pose in ("eat", "rest"):
            # 옆 모습뿐 — 앞 · 뒤로 온 동물은 왼쪽을 본다
            poses = {
                _beast(art, kind, st, w, pose, f)["one"] for w in (DOWN, UP, LEFT) for f in range(3)
            }
            assert len(poses) == 1, (kind, st, pose)
            top = _beast(art, kind, st, LEFT, pose)["box"][1]
            assert top > _beast(art, kind, st, LEFT, "stand")["box"][1], "몸을 낮추지 않는다"
    looks = [_beast(art, kind, st, LEFT, "stand")["px"] for st in range(3)]
    assert looks[0] not in looks[1:]
    assert (looks[1] != looks[2]) == (kind == "sheep"), "거둘 것이 찬 양만 북슬북슬하다"


def test_right_is_left_turned_over(art: dict[str, Any]) -> None:
    assert len(art["flip"]) == 3 * 3 * 4 * 3
    assert [name for name, ok in art["flip"].items() if not ok] == []


def test_the_press_box_wraps_the_three_steps(art: dict[str, Any]) -> None:
    for name, box in art["boxes"].items():
        steps = [art["beasts"][f"{name},{f}"] for f in range(3)]
        w, h = steps[0]["w"], steps[0]["h"]
        assert all((s["w"], s["h"]) == (w, h) and s["box"][3] == h - 1 for s in steps), name
        x0, y0 = (min(s["box"][i] for s in steps) for i in (0, 1))
        x1 = max(s["box"][2] for s in steps)
        # 발 점은 그림 가운데 · 맨 아랫줄
        ink = {"x": x0 - w / 2, "y": y0 - h + 1, "w": x1 - x0 + 1, "h": h - y0}
        spare = box["w"] - ink["w"]
        assert (box["y"], box["h"]) == (ink["y"], ink["h"]), name
        assert 0 <= spare <= 1 and 0 <= ink["x"] - box["x"] <= spare, (name, box, ink)


def test_a_walking_animal_stands_on_its_foot_dot(art: dict[str, Any]) -> None:
    seen = set()
    for row in art["walks"]:
        p, at = row["p"], row["at"]
        assert at["x"] + row["w"] / 2 == pytest.approx(p["x"])
        assert at["y"] + row["h"] - 1 == pytest.approx(p["y"])
        assert at["sy"] == p["y"]
        x, y, rx, ry = at["sh"]
        assert y == p["y"] - 1 and abs(x - p["x"]) + rx <= row["w"] / 2 + 1 and ry in (1, 2)
        seen.add((row["kind"], p["dir"], p["pose"]))
    assert {(k, w) for k, w, _ in seen} == {(k, w) for k in KINDS for w in range(4)}
    assert {(k, pose) for k, _, pose in seen} == {(k, pose) for k in KINDS for pose in POSES}


def test_houses_and_trough_stand_on_their_cells(art: dict[str, Any]) -> None:
    for house in art["houses"]:
        rect, spot, s = house["rect"], house["spot"], art["things"]["house." + house["id"]]
        assert (spot["x"], s["w"]) == (rect["x"] * 16 - 1, rect["w"] * 16 + 2)
        foot = (rect["y"] + rect["h"]) * 16
        assert spot["y"] + s["h"] - foot in (1, 2)
        assert spot["y"] + s["box"][1] >= 0, "지붕이 장면 위에서 잘린다"
        # 앞줄을 걷는 동물(발 점은 칸 위에서 11)보다 먼저 그려 가려진다
        assert foot - 16 < spot["sy"] < foot + 11
    cell, spot = art["trough"]["cell"], art["trough"]["spot"]
    for fill in range(3):
        s = art["things"][f"trough.{fill}"]
        assert (s["w"], spot["x"]) == (18, cell["x"] * 16 - 1)
        assert spot["y"] + s["h"] == (cell["y"] + 1) * 16 + 1
    assert len({art["things"][f"trough.{fill}"]["px"] for fill in range(3)}) == 3


def test_goods_are_icon_sized_and_all_different(art: dict[str, Any]) -> None:
    goods = [art["things"][name] for name in ("good.0", "good.1", "good.2", "feed")]
    assert {(s["w"], s["h"]) for s in goods} == {(18, 18)}
    assert len({s["px"] for s in goods}) == 4
