# Purpose: 텃밭마을 차림 그림이 어느 방향 · 걸음 · 자세에서도 어긋나지 않는지 본다.

"""사람 그림(`frontend/village/art/people.js` 의 `charSprite`)에 차림 글자(lx)를 주어 node 의 점
캔버스(`test_village_scene_table.py` 의 `CANVAS_JS`)로 굽고 점을 읽는다. 장마다 열아홉 —
선 그림 네 방향 × 걸음 셋, 자리 앉음 셋, 바닥 앉음 넷.

- **그대로**: 아무것도 안 걸치면(줄 0 · 빈 글 · 모르는 글자) 다섯 자리 모습 그림과 한 점도 같다
  (`village_person_art.json` 의 지문).
- **줄마다**: 자리마다 모든 줄이 안 걸친 그림과도, 서로도 다르다. 모양은 오른쪽이 왼쪽을 뒤집은
  것이고, 칸 밖으로 잘린 점이 없고, 맨 아래 줄은 늘 발 점 줄이고, 둘레는 모두 테두리 색이다.
- **모자 밑 머리**: 머리 모양 일곱(옛 넷 + 더 고른 셋) × 모자 여섯 × 방향 · 걸음 · 자세 —
  덮는 모자는 앉는 줄 위로 머리카락이 안 나오고 그 아래는 모자 없는 그림과 똑같다. 얹는 모자는
  올림 머리 뭉치를 가리지 않는다.
- **움직임**: 걸어도 머리 쪽은 안 흔들리고, 앉으면 머리 쪽이 자세의 높이만큼만 내려간다. 옷을
  갈아입어도 얼굴은 그대로고, 어느 아랫도리를 입어도 다리는 걷는다. 머리 모양이 어깨와 사이에
  바닥이 비치는 갇힌 점을 만들지 않는다.
- **빛 · 상자 · 캐시**: 모자는 어느 쪽을 보든 왼쪽이 밝고, `personBox` 는 그림을 딱 감싸고,
  그림 열쇠는 모르는 글자로 늘지 않고 한 프레임에 새로 굽는 것은 여섯 장이다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "community" / "village_person_art.json"
# 걸치는 자리마다의 줄 수(줄 0 까지). 탈은 그림이 따로다
ROWS = dict(eye=4, hair=4, hairc=5, top=4, bottom=3, shoes=5, hat=7, item=5)
# 모든 줄을 입혀 볼 모습 — 피부 · 머리 모양 · 윗옷 · 바지를 바꿔 가며(흰 옷 7 은 줄무늬 색이 다르다)
LOOKS = ["00000", "11131", "22342", "33453", "01474"]
COVERS = {"hat_straw", "hat_wool", "hat_chef"}

_RUNNER = (
    CANVAS_JS
    + r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
// 칸 밖에 놓인 점 — 조용히 사라지므로 센다
let outside = 0;
const put = Ctx.prototype.put;
Ctx.prototype.put = function (X, Y, ...rest) {
  if (X < 0 || Y < 0 || X >= this.c.width || Y >= this.c.height) outside++;
  return put.call(this, X, Y, ...rest);
};
async function main() {
  const load = (name) => import(input.game + name);
  const { PAL, LOOK_X } = await load('palette.js'), { ART } = await load('state.js');
  const L = await load('rules/look.js'), { shade } = await load('base.js');
  const { charSprite, personSprite, bakeTurn, buildPeople } = await load('art/people.js');
  const { hatRest } = await load('art/wear.js');
  const { w: W, h: H, ox: OX, oy: OY } = L.PERSON;
  const key = (hex) => rgbaOf(hex).slice(0, 3).join();
  const ink = key(PAL.outline);
  const dataOf = (s) => s.getContext('2d').d;
  const px = (s, x, y) => {
    if (x < 0 || y < 0 || x >= W || y >= H) return null;
    const d = dataOf(s), i = (y * W + x) * 4;
    return d[i + 3] ? [d[i], d[i + 1], d[i + 2]].join() : null;
  };
  const luma = (p) => p.split(',').reduce((s, v, i) => s + v * [0.299, 0.587, 0.114][i], 0);
  const mark = (s) => {
    let h = 2166136261;
    for (const v of dataOf(s)) h = Math.imul(h ^ v, 16777619);
    return (h >>> 0).toString(16).padStart(8, '0');
  };
  // 갇힌 점 — 칸 둘레에서 빈 점만 밟아 닿지 못하는 빈 점의 수
  const trapped = (s) => {
    const seen = new Set(), todo = [];
    const step = (x, y) => {
      const at = y * W + x; if (x < 0 || y < 0 || x >= W || y >= H || seen.has(at)) return;
      if (!px(s, x, y)) { seen.add(at); todo.push([x, y]); }
    };
    for (let x = 0; x < W; x++) { step(x, 0); step(x, H - 1); }
    for (let y = 0; y < H; y++) { step(0, y); step(W - 1, y); }
    while (todo.length) {
      const [x, y] = todo.pop(); step(x + 1, y); step(x - 1, y); step(x, y + 1); step(x, y - 1);
    }
    let n = 0;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      if (!px(s, x, y) && !seen.has(y * W + x)) n++;
    }
    return n;
  };
  const lxOf = (o) => Object.entries(o).reduce((t, [slot, n]) => L.setWear(t, slot, n), '');
  const shots = input.shots, at = ([d, f, po]) => d + '/' + f + '/' + po;
  const wear = (lk, lx) => shots.map(([d, f, po]) => charSprite(lk, d, f, po, lx));
  const out = {};

  // 1) 안 걸친 사람 — 빈 글 · 모르는 글자 · 너무 긴 글도 같은 그림이고 열쇠가 늘지 않는다
  const none = [undefined, null, '', 'AAAAAAAAAA', 'zzzzzzzzzz', 'BBBBBBBBBBBBBBBBB', 7];
  out.plain = {};
  for (const lk of input.frozen) {
    const marks = none.map((lx) => wear(lk, lx).map(mark).join(' '));
    out.plain[lk] = [...new Set(marks)].map((s) => s.split(' '));
  }
  out.plainKeys = ART.ch.size;
  ART.ch.clear();

  // 2) 자리마다 모든 줄
  out.rows = [];
  for (const slot of input.slots) for (const lk of input.looks) {
    const seen = new Map();
    L.WEAR[slot].forEach((row, n) => {
      const lx = lxOf({ [slot]: n }), set = wear(lk, lx), got = { slot, lk, id: row.id };
      const face = mark(set[0]);
      got.same = seen.has(face) ? seen.get(face) : null; seen.set(face, row.id);
      got.low = []; got.open = []; got.shape = []; got.head = []; got.wide = [];
      got.trap = slot === 'hair' ? set.map((s, i) => [at(shots[i]), trapped(s)])
        .filter(([, t]) => t) : [];
      // 선 앞 · 뒤에서 걸음 1 · 2 가 걸음 0 과 다른 점 — 윗옷 밑단(엉덩이)보다 아래만
      got.stride = slot !== 'bottom' ? [] : [0, 1].flatMap((d) => [1, 2].map((f) => {
        const a = charSprite(lk, d, 0, 0, lx), b = charSprite(lk, d, f, 0, lx);
        let n = 0;
        for (let y = OY - 5; y <= OY; y++) for (let x = 0; x < W; x++) {
          if (px(a, x, y) !== px(b, x, y)) n++;
        }
        return n;
      }));
      set.forEach((s, i) => {
        const [d, f, po] = shots[i];
        let low = -1, open = 0, shape = 0, wide = 0;
        for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
          const p = px(s, x, y); if (!p) continue;
          low = y;
          const b = L.personBox(lk, lx, po), X = x - OX - b.x, Y = y - OY - b.y;
          if (X < 0 || Y < 0 || X >= b.w || Y >= b.h) wide++;
          if (p === ink) continue;
          for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) if (!px(s, x + a, y + b)) open++;
        }
        if (low !== OY) got.low.push(at(shots[i]));
        if (open) got.open.push([at(shots[i]), open]);
        if (wide) got.wide.push([at(shots[i]), wide]);
        if (d === 3) {
          const left = charSprite(lk, 2, f, po, lx);
          for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
            if (!px(s, x, y) !== !px(left, W - 1 - x, y)) shape++;
          }
          if (shape) got.shape.push(at(shots[i]));
        }
        // 옷 · 신발은 얼굴(턱 줄 위)을 안 건드린다
        if (['top', 'bottom', 'shoes'].includes(slot)) {
          const bare = charSprite(lk, d, f, po), chin = L.FIT[po][d].neck.y;
          for (let y = 0; y < chin; y++) for (let x = 5; x < W - 5; x++) {
            if (px(s, x, y) !== px(bare, x, y)) { got.head.push(at(shots[i])); y = chin; break; }
          }
        }
      });
      out.rows.push(got);
    });
  }

  // 3) 모자 밑 머리 — 머리 색은 다른 재료와 안 겹치는 하늘색
  const hue = LOOK_X.hair[3], steps = [0, 0.6, 0.28, 0.14, -0.14, -0.28];
  const hairs = new Set(steps.map((f) => key(f ? shade(hue, f) : hue)));
  const heads = [0, 1, 2, 3, 4, 5, 6].map((n) => ({
    lk: '0' + (n < 4 ? n : 0) + '000', more: n < 4 ? 0 : n - 3,
  }));
  const hairAt = (s, y0, y1) => {
    let n = 0;
    for (let y = Math.max(0, y0); y < y1; y++) for (let x = 0; x < W; x++) {
      if (hairs.has(px(s, x, y))) n++;
    }
    return n;
  };
  out.hats = [];
  heads.forEach(({ lk, more }, head) => L.WEAR.hat.forEach((hat, n) => {
    if (!n) return;
    const lx = lxOf({ hair: more, hairc: 3, hat: n }), drawn = L.hairUnder(lk, lx);
    // 모자를 벗은 같은 머리 — 옛 모자 · 숨긴 올림 머리는 짧은 머리
    const bareLk = drawn < 4 ? '0' + drawn + '000' : lk, bareLx = lxOf({ hair: more, hairc: 3 });
    const rest = hatRest(n), got = { head, hat: hat.id, drawn, rest };
    Object.assign(got, { hair: [], above: [], below: [], bun: [], walk: [], sit: [], lean: [] });
    const u = { 0: null, 1: null, 2: null };
    shots.forEach((shot, i) => {
      const [d, f, po] = shot, drop = po ? L.SIT[po].drop : 0, s = charSprite(lk, d, f, po, lx);
      const bare = charSprite(bareLk, d, f, po, bareLx), brim = rest + 8 + drop;
      if (!hairAt(s, 0, H)) got.hair.push(at(shot));
      if (rest) {
        if (hairAt(s, 0, brim)) got.above.push(at(shot));
        // 그늘 줄 하나 아래부터는 모자 없는 그림과 한 점도 같다
        let off = 0;
        for (let y = brim + 1; y < H; y++) for (let x = 0; x < W; x++) {
          if (px(s, x, y) !== px(bare, x, y)) off++;
        }
        if (off) got.below.push([at(shot), off]);
      } else if (drawn === 2) {
        // 뭉치는 정수리(칸 y 9)보다 위 두 줄
        if (hairAt(s, 7 + drop, 9 + drop) !== hairAt(bare, 7 + drop, 9 + drop)) {
          got.bun.push(at(shot));
        }
      }
      const chin = L.FIT[po][d].neck.y - 1;
      const still = charSprite(lk, d, 0, 0, lx);
      for (let y = 0; y < chin; y++) for (let x = 0; x < W; x++) {
        if (y - drop >= 0 && px(s, x, y) !== px(still, x, y - drop)) {
          got[po ? 'sit' : 'walk'].push(at(shot)); y = chin; break;
        }
      }
      if (rest && !f && !po && d > 1) {
        let lean = 0;
        for (let y = 0; y < brim; y++) {
          const row = []; for (let x = 0; x < W; x++) row.push(px(s, x, y));
          const lit = row.filter((p) => p && p !== ink).map(luma);
          if (lit.length) lean += lit[0] - lit.at(-1);
        }
        got.lean.push(Math.round(lean));
      }
      const b = (u[po] ||= [99, 99, -99, -99]);
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (px(s, x, y)) {
        b[0] = Math.min(b[0], x - OX); b[1] = Math.min(b[1], y - OY);
        b[2] = Math.max(b[2], x - OX + 1); b[3] = Math.max(b[3], y - OY + 1);
      }
    });
    got.box = [0, 1, 2].map((po) => {
      const p = L.personBox(lk, lx, po); return [u[po], [p.x, p.y, p.x + p.w, p.y + p.h]];
    });
    out.hats.push(got);
  }));

  // 4) 열쇠 · 굽기 몫 — 그림이 아는 만큼만 새 열쇠
  ART.ch.clear();
  const junk = ['AAAAAAD', 'AAAAAADAAAz', 'AAAAAADAAAqq', 'zAAAAADAAA'];
  const one = junk.map((lx) => charSprite('00000', 0, 0, 0, lx));
  out.keys = { junk: ART.ch.size, same: one.every((s) => s === one[0]) };
  ART.ch.clear(); buildPeople(); bakeTurn();
  const crowd = [];
  for (let i = 0; i < 10; i++) {
    crowd.push(personSprite('00000', 0, 0, 0, lxOf({ hat: 1 + (i % 6), hair: i % 4 })));
  }
  out.keys.baked = ART.ch.size; out.keys.drawn = crowd.every((s) => s && s.width === W);
  out.outside = outside;
  return out;
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""
)


def _frozen() -> dict[str, Any]:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


FROZEN = _frozen()


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 차림을 구운 값."""
    payload = {
        "game": GAME_DIR.as_uri() + "/",
        "shots": FROZEN["shots"],
        "frozen": list(FROZEN["looks"]),
        "looks": LOOKS,
        "slots": list(ROWS),
    }
    got = run_js_json(_RUNNER, what="village wear art", stdin=json.dumps(payload), timeout=120)
    assert isinstance(got, dict)
    return got


def _wrong(rows: list[dict[str, Any]], name: str, who: tuple[str, ...]) -> list[Any]:
    return [[*(row[k] for k in who), row[name]] for row in rows if row[name]]


def test_a_person_who_wears_nothing_is_untouched(ran: dict[str, Any]) -> None:
    """모르는 글자 · 너무 긴 글도 안 걸친 것 — 그림도 열쇠도 다섯 자리 모습의 것 하나뿐이다."""
    assert len(FROZEN["shots"]) == 19 and len(FROZEN["looks"]) == 40
    digits = list(zip(*FROZEN["looks"], strict=True))
    assert [len(set(column)) for column in digits] == [4, 4, 6, 8, 5]
    off = {
        lk: [
            shot
            for shot, a, b in zip(FROZEN["shots"], want, ran["plain"][lk][0], strict=True)
            if a != b
        ]
        for lk, want in FROZEN["looks"].items()
        if ran["plain"][lk] != [want]
    }
    assert not off, off
    assert ran["plainKeys"] == len(FROZEN["looks"]) * 19


def test_every_row_is_drawn_and_stands_apart(ran: dict[str, Any]) -> None:
    """앞모습이 안 걸친 그림과도, 같은 자리의 다른 줄과도 다르다(빈 그림 0)."""
    assert len(ran["rows"]) == len(LOOKS) * sum(ROWS.values())
    same = [r for r in ran["rows"] if r["same"] is not None]
    assert [(r["slot"], r["lk"], r["id"], r["same"]) for r in same] == []


def test_nothing_is_cut_off_or_left_open(ran: dict[str, Any]) -> None:
    """칸 밖에 놓인 점 0 · 맨 아래는 발 점 줄 · 둘레는 테두리 색 · 오른쪽은 왼쪽을 뒤집은 모양."""
    assert ran["outside"] == 0
    who = ("slot", "lk", "id")
    assert _wrong(ran["rows"], "low", who) == []
    # 모자도 다른 머리도 안 고른 선 올림 머리는 다섯 자리 그림대로 뭉치의 위 테두리가 잘려 있다
    covered = [
        r for r in ran["rows"] if r["lk"][1] != "2" or r["slot"] in ("hair", "hat") and r["id"]
    ]
    assert _wrong(covered, "open", who) == []
    assert _wrong(ran["rows"], "shape", who) == []


def test_clothes_leave_the_face_alone(ran: dict[str, Any]) -> None:
    assert _wrong(ran["rows"], "head", ("slot", "lk", "id")) == []


def test_legs_walk_in_every_bottom(ran: dict[str, Any]) -> None:
    """반바지 · 치마도 앞 · 뒤에서 긴 바지만큼 다리를 든다(무릎 밑이 굳으면 신발만 움직인다)."""
    rows = [r for r in ran["rows"] if r["slot"] == "bottom"]
    assert len(rows) == len(LOOKS) * ROWS["bottom"]
    long = {r["lk"]: r["stride"] for r in rows if not r["id"]}
    assert all(min(stride) > 5 for stride in long.values())
    stiff = [
        (r["lk"], r["id"], r["stride"])
        for r in rows
        if any(a < b for a, b in zip(r["stride"], long[r["lk"]], strict=True))
    ]
    assert stiff == []


def test_hair_never_frames_a_dot_of_ground(ran: dict[str, Any]) -> None:
    """양 갈래 · 긴 머리와 어깨 사이에 갇힌 빈 점 0."""
    assert _wrong(ran["rows"], "trap", ("slot", "lk", "id")) == []


def test_hair_under_every_hat(ran: dict[str, Any]) -> None:
    """머리 모양 일곱 × 모자 여섯 — 머리카락이 사라지지도, 모자를 뚫고 나오지도 않는다."""
    hats = ran["hats"]
    assert len(hats) == 7 * 6
    assert {h["hat"] for h in hats if h["rest"]} == COVERS
    who = ("head", "hat")
    assert _wrong(hats, "hair", who) == []
    assert _wrong(hats, "above", who) == []
    assert _wrong(hats, "below", who) == []
    assert _wrong(hats, "bun", who) == []
    # 옛 머리 모양 「챙 모자」 는 어느 모자 밑에서도 짧은 머리, 올림 머리는 덮는 모자 밑에서만
    want = {(head, h["hat"]): head for head in range(7) for h in hats}
    want |= {(3, hat): 0 for _, hat in want} | {(2, hat): 0 for hat in COVERS}
    assert {(h["head"], h["hat"]): h["drawn"] for h in hats} == want


def test_the_head_holds_still_while_walking_and_drops_when_sitting(ran: dict[str, Any]) -> None:
    for name in ("walk", "sit"):
        assert _wrong(ran["hats"], name, ("head", "hat")) == []


def test_hats_are_lit_from_the_left_whichever_way_one_faces(ran: dict[str, Any]) -> None:
    for hat in (h for h in ran["hats"] if h["rest"]):
        left, right = hat["lean"]
        assert left == right > 0, (hat["head"], hat["hat"])


def test_the_person_box_hugs_hats_and_hair(ran: dict[str, Any]) -> None:
    """옷 · 소품은 상자 안에 들고 모자는 세 자세 모두 딱 맞는다.

    리본만 자리 앉음에 뒤 그림이 없어 왼쪽이 한 점 남는다.
    """
    assert _wrong(ran["rows"], "wide", ("slot", "lk", "id")) == []
    for hat in ran["hats"]:
        for po, (art, box) in enumerate(hat["box"]):
            spare = [int(hat["hat"] == "hat_ribbon" and po == 2 and hat["head"] != 5), 0, 0, 0]
            got = [a - b for a, b in zip(art, box, strict=True)]
            assert got == spare, (hat["head"], hat["hat"], po, art, box)


def test_unknown_letters_do_not_grow_the_cache(ran: dict[str, Any]) -> None:
    assert ran["keys"] == {"junk": 1, "same": True, "baked": 6, "drawn": True}
