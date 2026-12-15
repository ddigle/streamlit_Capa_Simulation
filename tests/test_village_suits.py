# Purpose: 텃밭마을 동물 탈(머리탈 · 전신탈) 그림이 걷고 앉아도 맞는지, 보이는 것만 굽는지 본다.

"""사람 그림(`frontend/village/art/people.js` 의 `charSprite`)에 탈을 씌워 node 의 점 캔버스
(`test_village_scene_table.py` 의 `CANVAS_JS`)로 굽고 점을 읽는다. 장마다 열아홉 — 선 그림 네
방향 × 걸음 셋, 자리 앉음 셋, 바닥 앉음 넷.

- **그림**: 칸 밖으로 잘린 점 0 · 맨 아래는 발 점 줄 · 둘레는 테두리 색 · 오른쪽은 왼쪽을 뒤집은
  모양 · 어느 쪽을 보든 왼쪽이 밝음 · `personBox` 가 세 자세 모두 딱 맞음. 같은 자리의 탈끼리는
  어느 방향에서도 멀다(옆 칸과 헷갈리지 않게).
- **움직임**: 걸어도 머리와 귀는 안 흔들리고, 앉으면 자세의 높이만큼만 통째로 내려간다. 전신탈의
  턱 아래는 걸음 셋이 서로 다르고, 뒷모습에는 꼬리가 있고, 다리 · 꼬리 사이에 바닥이 비치는
  갇힌 점이 없다(비치는 점은 바닥 색이 바뀔 때마다 얼룩으로 보인다).
- **덮는 것**: 머리탈은 머리카락 · 모자 · 소품을 덮고 얼굴 구멍으로 피부와 고른 눈이 보인다.
  전신탈은 모두를 덮는다. 덮인 것은 그림 열쇠에 없고(`seenAs`) 보이는 것은 모두 열쇠에 있다.
- **굽기 몫**: 광장이 가득 차 모두 탈을 쓰고 걷고 앉아도 캐시 상한 아래이고 한 프레임에 새로
  굽는 것은 여섯 장까지다.
- **닮은 꼴 표**(`LOOKALIKES`): 동물마다 이미 널리 알려진 꾸밈새로 읽히는 색 · 생김의 짝을 특성
  말로만 적어 두고, 특성 표(`ANIMALS`)가 거기에 걸리지 않는지 본다.
"""

from __future__ import annotations

import colorsys
import json
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
SHOTS = json.loads(
    (
        Path(__file__).resolve().parent / "fixtures" / "community" / "village_person_art.json"
    ).read_text(encoding="utf-8")
)["shots"]
HEADS = ["bear", "cat", "dog", "rabbit", "chick", "frog", "panda", "fox"]
SUITS = ["bear", "rabbit", "cat", "penguin", "sheep", "dino"]
NAMES = {
    "bear": "곰",
    "cat": "고양이",
    "dog": "강아지",
    "rabbit": "토끼",
    "chick": "병아리",
    "frog": "개구리",
    "panda": "판다",
    "fox": "여우",
    "penguin": "펭귄",
    "sheep": "양",
    "dino": "공룡",
}
# 캐시 칸 수(art/people.js 의 CH_MAX)와 한 자리에 모이는 가장 많은 사람
CACHE, CROWD = 2000, 61
# 동물 → 피할 짝 [(특성, 색 갈래), …]. 짝이 모두 맞으면 걸린다
LOOKALIKES: dict[str, list[list[tuple[str, str]]]] = {
    # 갈색 곰에 흰 배나 흰 주둥이 · 노란 곰 · 흰 곰에 분홍 귀
    "bear": [
        [("fur", "brown"), ("alt", "white")],
        [("fur", "yellow")],
        [("fur", "white"), ("inn", "pink")],
    ],
    # 흰 고양이(얼굴만 둥근 것) · 파란 고양이 · 주황 줄무늬 · 검은 바탕에 흰 얼굴
    "cat": [
        [("fur", "white")],
        [("fur", "blue")],
        [("fur", "orange")],
        [("fur", "black"), ("alt", "white")],
    ],
    # 흰 개에 검은 귀 · 노란 개
    "dog": [[("fur", "white"), ("tone", "black")], [("fur", "yellow")]],
    # 회색 토끼에 흰 배 · 노란 토끼 · 흰 토끼에 검은 귀
    "rabbit": [
        [("fur", "gray"), ("alt", "white")],
        [("fur", "yellow")],
        [("fur", "white"), ("tone", "black")],
    ],
    # 흰 새에 노란 부리 · 노란 새에 붉은 부리
    "chick": [[("fur", "white")], [("limb", "red")]],
    # 초록 개구리에 붉은 입 안 · 파란 개구리
    "frog": [[("alt", "red")], [("fur", "blue")]],
    # 초록 눈두덩 · 붉은 털의 판다
    "panda": [[("limb", "green")], [("fur", "red")], [("fur", "brown")]],
    # 노란 여우에 검은 귀 끝 · 파란 여우
    "fox": [[("fur", "yellow"), ("limb", "black")], [("fur", "blue")]],
    # 파란 펭귄 · 검은 펭귄에 검은 부리
    "penguin": [[("fur", "blue")], [("limb", "black")]],
    # 흰 양에 검은 얼굴
    "sheep": [[("alt", "black")], [("alt", "gray")]],
    # 초록 공룡에 붉은 돌기나 주황 돌기 · 보라 공룡 · 초록 배
    "dino": [
        [("fur", "green"), ("tone", "red")],
        [("fur", "green"), ("tone", "orange")],
        [("fur", "purple")],
        [("alt", "green")],
    ],
}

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
  const { ANIMALS } = await load('art/suits.js');
  const { w: W, h: H, ox: OX, oy: OY } = L.PERSON;
  const key = (hex) => rgbaOf(hex).slice(0, 3).join();
  const ink = key(PAL.outline);
  const px = (s, x, y) => {
    if (x < 0 || y < 0 || x >= W || y >= H) return null;
    const d = s.getContext('2d').d, i = (y * W + x) * 4;
    return d[i + 3] ? [d[i], d[i + 1], d[i + 2]].join() : null;
  };
  const luma = (p) => p.split(',').reduce((s, v, i) => s + v * [0.299, 0.587, 0.114][i], 0);
  const lxOf = (o) => Object.entries(o).reduce((t, [slot, n]) => L.setWear(t, slot, n), '');
  const shots = input.shots, at = ([d, f, po]) => d + '/' + f + '/' + po;
  const wear = (lk, lx) => shots.map(([d, f, po]) => charSprite(lk, d, f, po, lx));
  const diff = (a, b) => {
    let n = 0;
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (px(a, x, y) !== px(b, x, y)) n++;
    return n;
  };
  // 갇힌 점 — 칸 둘레에서 빈 점만 밟아 닿지 못하는 빈 점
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
    const holes = [];
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      if (!px(s, x, y) && !seen.has(y * W + x)) holes.push([x, y]);
    }
    return holes;
  };
  const below = (a, b, y0) => {
    let n = 0;
    for (let y = y0; y < H; y++) for (let x = 0; x < W; x++) if (px(a, x, y) !== px(b, x, y)) n++;
    return n;
  };
  const count = (s, set, y1 = H, y0 = 0) => {
    let n = 0;
    for (let y = y0; y < y1; y++) for (let x = 0; x < W; x++) if (set.has(px(s, x, y))) n++;
    return n;
  };
  const out = { rows: [], apart: {}, animals: ANIMALS, names: {} };

  // 1) 탈마다 열아홉 장
  for (const slot of input.slots) {
    const fronts = [];
    out.names[slot] = L.WEAR[slot].slice(1).map(({ id, n }) => [id, n]);
    L.WEAR[slot].forEach((row, n) => {
      if (!n) return;
      const id = row.id.slice(slot.length + 1), lx = lxOf({ [slot]: n }), lk = '00000';
      const set = wear(lk, lx), got = { slot, id, lean: [], fur: 0, box: [] };
      for (const k of ['low', 'open', 'shape', 'walk', 'sit']) got[k] = [];
      const furs = new Set(ANIMALS[id].fur.map(key)), u = [0, 1, 2].map(() => [99, 99, -99, -99]);
      set.forEach((s, i) => {
        const [d, f, po] = shots[i], b = u[po], drop = po ? L.SIT[po].drop : 0;
        let low = -1, open = 0, shape = 0, moved = 0;
        const left = d === 3 && charSprite(lk, 2, f, po, lx), still = charSprite(lk, d, 0, 0, lx);
        const chin = L.FIT[0][d].neck.y - 1;
        for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
          const p = px(s, x, y);
          if (left && !p !== !px(left, W - 1 - x, y)) shape++;
          // 머리와 귀 — 선 그림의 턱 줄 위를 그 자세의 높이만큼 내린 자리와
          // 견준다(테두리는 꼬리와 이어져 뺀다)
          const was = y < chin ? px(still, x, y) : null;
          if (was && was !== ink && px(s, x, y + drop) !== was) moved++;
          if (!p) continue;
          low = y;
          b[0] = Math.min(b[0], x - OX); b[1] = Math.min(b[1], y - OY);
          b[2] = Math.max(b[2], x - OX + 1); b[3] = Math.max(b[3], y - OY + 1);
          if (p === ink) continue;
          for (const [a, c] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) if (!px(s, x + a, y + c)) open++;
        }
        if (low !== OY) got.low.push(at(shots[i]));
        if (open) got.open.push([at(shots[i]), open]);
        if (shape) got.shape.push(at(shots[i]));
        if (moved) got[po ? 'sit' : 'walk'].push([at(shots[i]), moved]);
        // 빛 — 얼굴보다 위인 이마 네 줄에서 털의 왼쪽 끝과 오른쪽 끝의 밝기 차이
        if (!f && !po) {
          let lean = 0;
          for (let y = input.brow[0]; y < input.brow[1]; y++) {
            const line = []; for (let x = 0; x < W; x++) line.push(px(s, x, y));
            const lit = line.filter((p) => furs.has(p)).map(luma);
            if (lit.length) lean += lit[0] - lit.at(-1);
          }
          got.lean.push(Math.round(lean));
        }
      });
      got.fur = count(set[3], furs);
      got.trap = set.map((s, i) => [at(shots[i]), trapped(s)]).filter(([, t]) => t.length);
      // 턱 아래에서 걸음끼리 다른 점 — 방향마다 [0 · 1, 0 · 2, 1 · 2]
      got.steps = [0, 1, 2, 3].map((d) => {
        const y = L.FIT[0][d].neck.y + 1;
        const [a, b, c] = [0, 1, 2].map((f) => charSprite(lk, d, f, 0, lx));
        return [below(a, b, y), below(a, c, y), below(b, c, y)];
      });
      // 뒷모습 — 꼬리 둘레에 두른 가장 짙은 털 점
      const tip = new Set([key(ANIMALS[id].fur[0])]), hip = L.FIT[0][1].neck.y + 1;
      got.tail = [0, 1, 2].map((f) => count(charSprite(lk, 1, f, 0, lx), tip, OY - 1, hip));
      got.box = u.map((art, po) => {
        const p = L.personBox(lk, lx, po); return [art, [p.x, p.y, p.x + p.w, p.y + p.h]];
      });
      fronts.push([id, set]); out.rows.push(got);
    });
    // 같은 자리의 탈끼리 — 선 그림 네 방향에서 다른 점의 수
    out.apart[slot] = fronts.flatMap(([a, x], i) => fronts.slice(i + 1).map(([b, y]) => (
      [a, b, ...[0, 3, 6, 9].map((k) => diff(x[k], y[k]))])));
  }

  // 2) 머리탈이 덮는 것 · 보여 주는 것. 머리 색은 다른 재료와 안 겹치는 하늘색
  const hue = LOOK_X.hair[3], steps = [0, 0.6, 0.28, 0.14, -0.14, -0.28];
  const hairs = new Set(steps.map((f) => key(f ? shade(hue, f) : hue)));
  out.mask = L.WEAR.head.slice(1).map((row, i) => {
    const head = i + 1, plain = lxOf({ head }), got = { id: row.id, hair: [], other: [], face: [] };
    for (let hs = 0; hs < 4; hs++) for (let more = 0; more < 4; more++) {
      const lk = '0' + hs + '000', hat = 1 + (hs + more) % 6;
      const over = lxOf({ head, hair: more, hairc: 3, hat, item: 1 + more });
      shots.forEach(([d, f, po]) => {
        const s = charSprite(lk, d, f, po, over);
        if (count(s, hairs)) got.hair.push([lk, more, at([d, f, po])]);
        if (s !== charSprite('00000', d, f, po, plain)) got.other.push([lk, more, at([d, f, po])]);
      });
    }
    // 피부 넷 · 눈 넷 · 옷은 저마다 다른 그림. 뒤에서는 얼굴이 안 보인다
    const kinds = (list) => [0, 1, 2, 3].map((d) => {
      const set = list.map(([lk, lx]) => charSprite(lk, d, 0, 0, lx));
      return set.filter((s, j) => set.findIndex((t) => !diff(s, t)) === j).length;
    });
    got.skin = kinds([0, 1, 2, 3].map((n) => [n + '0000', plain]));
    got.eye = kinds([0, 1, 2, 3].map((n) => ['00000', lxOf({ head, eye: n })]));
    got.cloth = kinds([
      ['00000', plain], ['00010', plain], ['00001', plain],
      ['00000', lxOf({ head, top: 1 })], ['00000', lxOf({ head, shoes: 1 })],
    ]);
    const skin = new Set([key(L.SKIN[0])]), chin = L.FIT[0][0].neck.y - 1;
    got.face = [0, 1, 2, 3].map((d) => count(charSprite('00000', d, 0, 0, plain), skin, chin));
    return got;
  });

  // 3) 열쇠 — 보이는 것만 남긴 [모습, 차림]
  out.seen = input.seen.map(([lk, lx]) => L.seenAs(lk, lx));
  const people = [];
  for (let i = 0; i < input.crowd; i++) {
    people.push('' + i % 4 + (i >> 2) % 4 + i % 6 + i % 8 + i % 5);
  }
  const under = (i) => ({ eye: i % 4, top: i % 4, hat: 1 + i % 6, item: i % 5, hair: i % 4 });
  const dressed = {
    head: (i) => lxOf({ ...under(i), head: 1 + i % 8 }),
    suit: (i) => lxOf({ ...under(i), head: i % 9, suit: 1 + i % 6 }),
  };

  // 4) 가득 찬 자리 — 모두 걷고 앉으며 돌아볼 때 캐시 칸 수와 프레임마다 새로 굽는 장수
  buildPeople(); out.crowd = {};
  for (const slot of input.slots) {
    ART.ch.clear(); let most = 0, blank = 0;
    for (let step = 0; step < shots.length; step++) for (let again = 0; again < 60; again++) {
      bakeTurn(); const before = ART.ch.size;
      people.forEach((lk, i) => {
        const [d, f, po] = shots[(step + i) % shots.length];
        const s = personSprite(lk, d, f, po, dressed[slot](i)); if (!s || s.width !== W) blank++;
      });
      most = Math.max(most, ART.ch.size - before); if (ART.ch.size === before) break;
    }
    out.crowd[slot] = { cells: ART.ch.size, most, blank };
  }
  out.outside = outside;
  return out;
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""
)

# [모습, 차림] → 보이는 것만
SEEN = [
    (("31452", ""), ("31452", "")),
    (("31452", "AAAAAAAAAA"), ("31452", "")),
    (("31452", "BCDBBBCDAA"), ("31452", "BCDBBBCDAA")),
    (("31452", "BCDBBBCDCA"), ("30052", "BAABBBAACA")),
    (("31452", "BCDBBBCDzA"), ("31452", "BCDBBBCDAA")),
    (("31452", "BCDBBBCDCD"), ("00000", "AAAAAAAAAD")),
    (("31452", "AAAAAAAAAD"), ("00000", "AAAAAAAAAD")),
]


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 탈을 구운 값."""
    payload = {
        "game": GAME_DIR.as_uri() + "/",
        "shots": SHOTS,
        "slots": ["head", "suit"],
        "seen": [given for given, _ in SEEN],
        "crowd": CROWD,
        "brow": [8, 12],
    }
    got = run_js_json(_RUNNER, what="village suits", stdin=json.dumps(payload), timeout=120)
    assert isinstance(got, dict)
    return got


def _wrong(rows: list[dict[str, Any]], name: str) -> list[Any]:
    return [[row.get("slot"), row["id"], row[name]] for row in rows if row[name]]


def test_the_rows_are_the_animals_in_the_wear_table(ran: dict[str, Any]) -> None:
    """그림의 줄 차례가 옷 표의 줄 차례다 — 뒤통수에 그 동물의 털이 칠해져 있다."""
    assert [(r["slot"], r["id"]) for r in ran["rows"]] == [
        *(("head", a) for a in HEADS),
        *(("suit", a) for a in SUITS),
    ]
    assert len(SHOTS) == 19
    thin = [(r["slot"], r["id"], r["fur"]) for r in ran["rows"] if r["fur"] < 100]
    assert thin == []


def test_nothing_is_cut_off_or_left_open(ran: dict[str, Any]) -> None:
    """칸 밖에 놓인 점 0 · 맨 아래는 발 점 줄 · 둘레는 테두리 색 · 오른쪽은 왼쪽을 뒤집은 모양."""
    assert ran["outside"] == 0
    for name in ("low", "open", "shape"):
        assert _wrong(ran["rows"], name) == [], name


def test_ears_and_head_hold_still_while_walking_and_drop_when_sitting(ran: dict[str, Any]) -> None:
    for name in ("walk", "sit"):
        assert _wrong(ran["rows"], name) == [], name


def test_the_ground_never_shows_through_a_suit(ran: dict[str, Any]) -> None:
    """전신탈의 다리 사이 · 팔 밑 · 꼬리 밑에 갇힌 빈 점 0.

    머리탈만 쓴 사람은 세지 않는다 — 바닥에 앉으면 뻗은 발과 윗옷 사이가 탈의 턱에 덮여
    둘러싸이고, 거기는 안 걸친 사람도 바닥이 보이는 자리다.
    """
    assert _wrong([r for r in ran["rows"] if r["slot"] == "suit"], "trap") == []


def test_a_suit_walks_with_its_whole_body(ran: dict[str, Any]) -> None:
    """전신탈의 턱 아래는 어느 쪽을 보든 걸음 셋이 서로 열두 점 넘게 다르다."""
    suits = [r for r in ran["rows"] if r["slot"] == "suit"]
    assert len(suits) == len(SUITS)
    stiff = [(r["id"], d, n) for r in suits for d, n in enumerate(r["steps"]) if min(n) <= 12]
    assert stiff == []


def test_every_suit_has_a_tail_behind(ran: dict[str, Any]) -> None:
    bald = [(r["id"], r["tail"]) for r in ran["rows"] if r["slot"] == "suit" and min(r["tail"]) < 4]
    assert bald == []


def test_suits_are_lit_from_the_left_whichever_way_one_faces(ran: dict[str, Any]) -> None:
    dark = [(r["slot"], r["id"], r["lean"]) for r in ran["rows"] if min(r["lean"]) <= 0]
    assert dark == []


def test_animals_stand_apart_from_every_side(ran: dict[str, Any]) -> None:
    """같은 자리의 두 탈은 앞 · 뒤 · 옆 어디서도 50 점 넘게 다르다(머리 하나가 200 점 안팎)."""
    for slot, count in (("head", len(HEADS)), ("suit", len(SUITS))):
        pairs = ran["apart"][slot]
        assert len(pairs) == count * (count - 1) // 2
        near = [pair for pair in pairs if min(pair[2:]) <= 50]
        assert near == []


def test_the_person_box_hugs_every_suit(ran: dict[str, Any]) -> None:
    off = [
        (r["slot"], r["id"], po, art, box)
        for r in ran["rows"]
        for po, (art, box) in enumerate(r["box"])
        if art != box
    ]
    assert off == []


def test_a_head_mask_hides_hair_hats_and_things_but_shows_the_face(ran: dict[str, Any]) -> None:
    """머리카락이 탈 밖으로 새지 않고, 모자 · 소품을 걸쳐도 같은 그림이다."""
    assert [m["id"] for m in ran["mask"]] == [f"head_{a}" for a in HEADS]
    for mask in ran["mask"]:
        assert mask["hair"] == [] and mask["other"] == [], mask["id"]
        # 앞 · 뒤 · 왼쪽 · 오른쪽 — 얼굴은 뒤에서만 안 보인다(손은 뒤에서도 보인다)
        assert mask["skin"] == [4, 4, 4, 4] and mask["eye"] == [4, 1, 4, 4], mask["id"]
        assert mask["cloth"] == [5, 5, 5, 5], mask["id"]
        front, back, left, right = mask["face"]
        assert front >= 20 and back == 0 and left == right >= 10, (mask["id"], mask["face"])


def test_only_what_shows_is_in_the_key(ran: dict[str, Any]) -> None:
    assert [tuple(got) for got in ran["seen"]] == [want for _, want in SEEN]


def test_a_full_plaza_in_suits_stays_under_the_cache(ran: dict[str, Any]) -> None:
    """모두 탈을 쓰고 열아홉 장을 다 돌아도 상한 아래 — 같은 전신탈은 누가 입어도 한 벌이다."""
    head, suit = ran["crowd"]["head"], ran["crowd"]["suit"]
    assert suit == {"cells": len(SUITS) * len(SHOTS), "most": 6, "blank": 0}
    assert head["cells"] <= CROWD * len(SHOTS) < CACHE
    assert (head["most"], head["blank"]) == (6, 0)


def _family(color: str) -> str:
    """색 갈래 — 사다리의 가운데 단 하나를 사람이 부르는 말로."""
    red, green, blue = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    hue, light, sat = colorsys.rgb_to_hls(red, green, blue)
    chroma = max(red, green, blue) - min(red, green, blue)
    if light < 0.27 and chroma < 0.12:
        return "black"
    if chroma < 0.12:
        return "white" if light > 0.82 else "gray"
    degree = hue * 360
    if 20 < degree < 66 and light > 0.78:
        return "cream"
    if degree < 12 or degree >= 320:
        return "pink" if light > 0.68 else "red"
    if degree < 46 and light < 0.72 and sat < 0.65:
        return "brown"
    names = ((34, "orange"), (66, "yellow"), (160, "green"), (190, "teal"), (250, "blue"))
    return next((name for top, name in names if degree < top), "purple")


def test_the_colour_words_mean_what_they_say() -> None:
    """닮은 꼴 표가 쓰는 갈래마다 하나씩 — 갈래를 못 알아보면 표가 늘 초록이 된다."""
    for color, name in {
        "#ffffff": "white",
        "#9aa0a9": "gray",
        "#2a2a30": "black",
        "#a9693a": "brown",
        "#e28b3d": "orange",
        "#f9cd45": "yellow",
        "#ecd9b4": "cream",
        "#4f9d3a": "green",
        "#3aa0a0": "teal",
        "#3a6fd0": "blue",
        "#7a3ac0": "purple",
        "#f2a0b0": "pink",
        "#d03030": "red",
    }.items():
        assert _family(color) == name, color


def test_no_animal_reads_as_somebody_elses(ran: dict[str, Any]) -> None:
    """특성 표가 닮은 꼴 짝에 안 걸리고, 이름은 동물 이름뿐이다. 동물끼리도 같은 줄이 없다."""
    animals = ran["animals"]
    assert set(animals) == set(LOOKALIKES) == set(NAMES) == {*HEADS, *SUITS}
    caught = []
    for animal, pairs in LOOKALIKES.items():
        traits = animals[animal]
        steps = {"tone": traits["fur"], **traits}
        family = {name: _family(steps[name][2]) for name in ("fur", "alt", "limb", "tone")}
        family["inn"] = _family(traits["inn"][0])
        caught += [(animal, pair) for pair in pairs if all(family[k] == v for k, v in pair)]
    assert caught == []
    for slot, rows in ran["names"].items():
        assert [name for _, name in rows] == [NAMES[i.removeprefix(f"{slot}_")] for i, _ in rows]
    same = [(a, b) for a, b in combinations(animals, 2) if animals[a] == animals[b]]
    assert same == []
