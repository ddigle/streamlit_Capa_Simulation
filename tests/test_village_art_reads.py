# Purpose: 텃밭마을의 그네 · 의자 · 벽등 · 벽지 · 옆벽 · 동그란 눈이 그것으로 읽히는 꼴인지 본다.

"""그림을 node 의 점 캔버스(`test_village_scene_table.py` 의 `CANVAS_JS`)로 굽고, 그것으로 읽히게
하는 꼴만 점으로 잰다. 크기 · 잘림 · 빛은 그림마다의 시험(`test_village_farmdeco.py` ·
`test_village_furniture.py` · `test_village_wear_art.py`)이 본다.

- **그네**: 위에서 아래로 들보 하나 → 다리 · 밧줄 네 토막 → 다리 사이에 뜬 널 → 다리 둘. 널이
  다리에 닿거나 바닥 틀과 이어지면 선반으로 보인다. 둘이 앉아도 사이로 널이 보이고, 덩굴이 감긴
  다리는 나무가 먼저 보인다.
- **정원 의자**: 사람이 앉아도 등받이가 머리 양옆으로(탈을 안 쓰면 위로도), 팔걸이가 몸 양옆으로
  보인다. 나란히 놓으면 담요가 의자마다 보여 긴 의자 하나로 이어지지 않는다.
- **벽등**: 테두리를 벗긴 속이 거의 다 밝은 한 덩이이고(어두운 쇠판이 따로 놀지 않는다), 벽지 여덟
  어디에서나 둘레가 벽과 갈린다.
- **물방울 벽지**: 무늬마다 세 점 넘게 크고 모서리가 깎여 네모가 아니며, 줄마다 엇갈린다. 꼭지는
  한 줄만 뾰족하고(길면 병 목으로 보인다) 맨 아랫줄도 걸레받이에서 떨어진다.
- **집 옆벽**: 방을 보는 테가 맨 위부터 바닥 줄까지 끊기지 않고, 칸마다 되풀이하는 가로줄이 없다.
- **동그란 눈**: 세 점 폭 · 네 점 높이에 네 모서리가 먹색이 아니고 피부보다 탁하지 않으며, 왼쪽 위에
  빛 한 점이 있다. 기본 눈이 선 줄에 서고, 다른 눈 셋과 여러 점이 다르며, 안경을 쓰면 안경알에 들게
  작아진다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
# 앉혀 볼 사람 — 짧은 머리 · 긴 머리 · 곰 머리탈 · 토끼 머리탈 · 곰 전신탈 · 공룡 전신탈 · 밀짚모자
SITTERS: list[list[Any]] = [["10030", {}], ["01251", {}]]
SITTERS += [["00000", {"head": 1}], ["00000", {"head": 4}]]
SITTERS += [["00000", {"suit": 1}], ["00000", {"suit": 6}], ["00000", {"hat": 3}]]
FACES = ["00000", "20110", "30241"]
# 앉은 사람의 머리 위 · 머리 양옆 · 몸 양옆에 남아 보여야 하는 의자 점 수. 얼굴보다 넓은 탈 · 챙은
# 위를 가린다
SHOWS = {"bare": (20, 50, 34), "head": (0, 24, 40), "suit": (0, 20, 14), "hat": (0, 45, 40)}
# 벽과 갈린다고 보는 밝기 차(0 ~ 255)와 둘레 점 가운데 그래야 하는 몫, 밝은 점으로 보는 밝기
APART, SHARE, LIT = 50, 0.95, 100

_RUNNER = (
    CANVAS_JS
    + r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const load = (name) => import(input.game + name);
  const F = await load('art/furniture.js'), A = await load('art/farmdeco.js');
  const { charSprite } = await load('art/people.js'), L = await load('rules/look.js');
  const H = await load('rules/house.js'), D = await load('rules/decor.js');
  const Po = await load('rules/pose.js'), Sc = await load('scenes.js');
  const { PAL, RAMP } = await load('palette.js');
  const key = (hex) => rgbaOf(hex).slice(0, 3).join();
  const dotAt = (s, x, y) => {
    if (x < 0 || y < 0 || x >= s.width || y >= s.height) return null;
    const d = s.getContext('2d').d, i = (y * s.width + x) * 4;
    return d[i + 3] === 255 ? [d[i], d[i + 1], d[i + 2]] : null;
  };
  const luma = ([r, g, b]) => 0.299 * r + 0.587 * g + 0.114 * b;
  const near = [[1, 0], [-1, 0], [0, 1], [0, -1]];
  // 이어진 덩이 — has(x, y) 가 참인 점을 상하좌우로 잇는다
  const blobs = (w, h, has) => {
    const seen = new Set(), out = [];
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      if (seen.has(y * w + x) || !has(x, y)) continue;
      const one = [], todo = [[x, y]]; seen.add(y * w + x);
      while (todo.length) {
        const [a, b] = todo.pop(); one.push([a, b]);
        for (const [i, j] of near) {
          const X = a + i, Y = b + j, at = Y * w + X;
          if (X < 0 || Y < 0 || X >= w || Y >= h || seen.has(at) || !has(X, Y)) continue;
          seen.add(at); todo.push([X, Y]);
        }
      }
      out.push(one);
    }
    return out;
  };
  const out = {};

  // 1) 그네 — 줄마다 불투명한 토막 [시작, 끝]
  out.swing = [0, 1].map((r) => {
    const s = A.decoSprite('swing', r), rows = [];
    for (let y = 0; y < s.height; y++) {
      const row = [];
      for (let x = 0; x < s.width; x++) if (dotAt(s, x, y)) {
        if (row.length && row.at(-1)[1] === x - 1) row.at(-1)[1] = x; else row.push([x, x]);
      }
      if (row.length) rows.push(row);
    }
    return { w: s.width, rows };
  });

  // 칸에 놓고 앉힌 그림에서 사다리 하나의 색이 남아 보이는 점들 — 물건은 준 차례대로 겹친다
  const shows = (items, folk, ramp) => {
    const c = document.createElement('canvas'), x = c.getContext('2d'); c.width = 96; c.height = 64;
    for (const it of items) {
      const p = A.decoSpot(it); x.drawImage(A.decoSprite(it.t, it.r), p.x, p.y);
    }
    Po.houseSeats({ items }, D.FDECO_BY).forEach((seat, i) => {
      if (!folk[i]) return; const [fx, fy] = Po.seatFoot(seat);
      const man = charSprite(folk[i], seat.dir, 0, 2, '');
      x.drawImage(man, fx - L.PERSON.ox, fy - L.PERSON.oy);
    });
    const want = new Set(ramp.map(key)), out = [];
    for (let Y = 0; Y < 64; Y++) for (let X = 0; X < 96; X++) {
      const p = dotAt(c, X, Y); if (p && want.has(p.join())) out.push([X, Y]);
    }
    return out;
  };
  // 둘이 앉은 그네의 널, 덩굴이 감긴 다리(들보 밑 ~ 풀 위)의 나무 점과 잎 · 꽃 점
  out.seated = [0, 1].map((r) => (
    shows([{ t: 'swing', x: 1, y: 2, r }], ['10030', '21143'], RAMP.awning).length));
  out.leg = [0, 1].map((r) => {
    const s = A.decoSprite('swing', r), wood = new Set(RAMP.wood.map(key)); let n = 0, leaf = 0;
    const green = new Set([...RAMP.leaf, ...RAMP.blossom, ...RAMP.cloth].map(key));
    for (let y = 8; y < 31; y++) for (let x = 0; x < 9; x++) {
      const p = dotAt(s, r ? s.width - 1 - x : x, y); if (!p) continue;
      if (wood.has(p.join())) n++; else if (green.has(p.join())) leaf++;
    }
    return { wood: n, leaf };
  });
  // 나란히 놓은 의자 셋의 담요 — 하나만 놓았을 때에 견준 보이는 점의 몫. 오른쪽부터 놓아도
  // 저장하고 보내는 글은 왼쪽부터라, 다시 열면 오른쪽 의자가 앞에 온다
  const put = [3, 2, 1].map((x) => ({ t: 'garden_chair', x, y: 2, r: 0 }));
  const trio = D.readDeco({ k: '', o: D.encItems(put) }).items;
  const [all, one] = [trio, trio.slice(0, 1)].map((list) => shows(list, [], RAMP.blossom).length);
  out.blankets = all / one;

  // 2) 정원 의자 — 앉은 사람 둘레에 남아 보이는 의자 점
  out.chair = [0, 1].flatMap((r) => input.sitters.map(([lk, wear]) => {
    const it = { t: 'garden_chair', x: 0, y: 0, r }, spot = A.decoSpot(it);
    const s = A.decoSprite(it.t, r), [seat] = Po.houseSeats({ items: [it] }, D.FDECO_BY);
    const [fx, fy] = Po.seatFoot(seat);
    const lx = Object.entries(wear).reduce((t, [slot, n]) => L.setWear(t, slot, n), '');
    const p = charSprite(lk, seat.dir, 0, 2, lx);
    const man = (x, y) => dotAt(p, x + spot.x - fx + L.PERSON.ox, y + spot.y - fy + L.PERSON.oy);
    let top = 0; while (![...Array(s.width).keys()].some((x) => man(x, top))) top++;
    const chin = top + 13, got = { r, lk, wear, above: 0, left: 0, right: 0, arms: [0, 0] };
    for (let y = 0; y < s.height; y++) {
      const body = []; for (let x = 0; x < s.width; x++) if (man(x, y)) body.push(x);
      for (let x = 0; x < s.width; x++) {
        if (!dotAt(s, x, y) || man(x, y)) continue;
        if (y < top) got.above++;
        else if (body.length && x < body[0]) { if (y < chin) got.left++; else got.arms[0]++; }
        else if (body.length && x > body.at(-1)) { if (y < chin) got.right++; else got.arms[1]++; }
      }
    }
    return got;
  }));

  // 3) 벽등 — 테두리를 벗긴 속의 덩이 수, 벽지마다 둘레가 벽과 갈리는 몫
  const papers = H.WALLS_ALL.map((_, st) => {
    const c = document.createElement('canvas'); c.width = 96; c.height = 32;
    for (let ty = 0; ty < 2; ty++) for (let tx = 0; tx < 6; tx++) {
      F.pWall(c.getContext('2d'), tx * 16, ty * 16, tx, ty, st);
    }
    return c;
  });
  const mean = papers.map((c) => {
    let sum = 0, n = 0;
    for (let y = 6; y < 27; y++) for (let x = 0; x < 96; x++) { sum += luma(dotAt(c, x, y)); n++; }
    return sum / n;
  });
  out.lamp = [false, true].map((dark) => {
    const s = F.furnSprite('wall_lamp', 0, dark);
    const rim = (x, y) => dotAt(s, x, y) && near.some(([i, j]) => !dotAt(s, x + i, y + j));
    const inside = (x, y) => !!dotAt(s, x, y) && !rim(x, y);
    const clear = mean.map((wall) => {
      let n = 0, ok = 0;
      for (let y = 0; y < s.height; y++) for (let x = 0; x < s.width; x++) {
        if (!rim(x, y)) continue;
        const by = near.filter(([i, j]) => inside(x + i, y + j));
        if (!by.length) continue;
        const seen = [[0, 0], ...by].map(([i, j]) => Math.abs(luma(dotAt(s, x + i, y + j)) - wall));
        n++; if (Math.max(...seen) >= input.apart) ok++;
      }
      return Math.round((ok / n) * 100) / 100;
    });
    let all = 0;
    for (let y = 0; y < s.height; y++) for (let x = 0; x < s.width; x++) if (inside(x, y)) all++;
    const bright = (x, y) => inside(x, y) && luma(dotAt(s, x, y)) >= input.lit;
    const lit = blobs(s.width, s.height, bright);
    return { one: Math.max(...lit.map((b) => b.length)) / all, clear };
  });

  // 4) 물방울 벽지 — 바탕색이 아닌 점의 덩이(몰딩 · 걸레받이 · 가장자리에 걸친 것은 뺀다)
  const blue = H.WALLS_ALL.findIndex((w) => w.n === '하늘 물방울'), base = key(H.WALLS_ALL[blue].c);
  const ink = (x, y) => y > 5 && y < 27 && dotAt(papers[blue], x, y).join() !== base;
  out.drops = blobs(96, 32, ink).map((b) => {
    const xs = b.map((d) => d[0]), ys = b.map((d) => d[1]);
    const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
    const corners = [[x0, y0], [x1, y0], [x0, y1], [x1, y1]];
    const cut = corners.filter(([a, c]) => !b.some(([x, y]) => x === a && y === c)).length;
    const whole = x0 > 0 && x1 < 95 && y1 < 26;
    const wide = [...Array(y1 - y0 + 1).keys()].map((j) => ys.filter((y) => y === y0 + j).length);
    return { x: x0, y: y0, w: x1 - x0 + 1, h: y1 - y0 + 1, cut, whole, wide };
  });

  // 5) 집 옆벽 — 양옆 열여섯 점 폭의 줄마다의 색 글, 맨 아래 줄의 세로 줄마다의 색 글
  const sc = Sc.buildHouse(), g = Sc.bakeGround(sc, 0, [0, 0]), foot = (sc.h - 1) * 16;
  const row = (x0, x1, y) => {
    const t = []; for (let x = x0; x < x1; x++) t.push(dotAt(g, x, y).join()); return t;
  };
  const W = sc.w * 16, door = sc.exits[0], bottom = [];
  const left = [], right = []; for (let y = 0; y < foot; y++) {
    left.push(row(0, 16, y)); right.push(row(W - 16, W, y).reverse());
  }
  for (let x = 16; x < W - 16; x++) if (x < door.x * 16 || x >= (door.x + door.w) * 16) {
    const t = []; for (let y = foot; y < foot + 16; y++) t.push(dotAt(g, x, y).join());
    bottom.push(t);
  }
  const corner = (flip) => [...Array(16).keys()].map((j) => {
    const t = flip ? row(W - 16, W, foot + j).reverse() : row(0, 16, foot + j); return t;
  });
  out.side = { left, right, bottom, corners: [corner(false), corner(true)] };

  // 6) 눈 — 먹색 · 흰 점의 자리와 눈끼리 다른 점의 수
  out.eyes = input.faces.flatMap((lk) => [0, 2, 3].map((dir) => {
    const round = L.WEAR.eye.findIndex((w) => w.id === 'eye_round');
    const glass = L.setWear('', 'item', L.WEAR.item.findIndex((w) => w.id === 'item_glasses'));
    const pics = L.WEAR.eye.map((_, n) => charSprite(lk, dir, 0, 0, L.setWear('', 'eye', n)));
    // 얼굴 안(눈이 서는 여덟 칸 × 다섯 줄)의 색 글 — 얼굴 테두리는 이 밖이다
    const at = (s) => {
      const d = []; for (let y = 13; y < 18; y++) for (let x = 8; x < 16; x++) {
        const p = dotAt(s, x, y); d.push(p ? p.join() : '');
      }
      return d;
    };
    const find = (d, hex) => d.flatMap((c, i) => (
      c === key(hex) ? [[8 + (i % 8), 13 + (i >> 3)]] : []));
    const dots = pics.map(at), eye = dots.map((d) => find(d, PAL.outline));
    const apart = dots.filter((_, n) => n !== round)
      .map((d) => d.filter((c, i) => c !== dots[round][i]).length);
    const white = find(dots[round], PAL.white);
    const glassy = charSprite(lk, dir, 0, 0, L.setWear(glass, 'eye', round));
    const behind = find(at(glassy), PAL.outline).length;
    // 네 모서리와 그 사람 피부의 채도
    const vivid = (c) => {
      const p = c.split(',').map(Number); return 1 - Math.min(...p) / Math.max(...p);
    };
    const edge = eye[0].filter(([, y]) => y === eye[0][0][1]).flatMap(([x, y]) => (
      [[x - 1, y - 1], [x + 1, y - 1], [x - 1, y + 2], [x + 1, y + 2]].map(([a, b]) => (
        vivid(dots[round][(b - 13) * 8 + a - 8])))));
    const skin = vivid(key(L.SKIN[+lk[0]]));
    return { lk, dir, plain: eye[0], round: eye[round], white, apart, behind, edge, skin };
  }));
  return out;
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""
)


def read_art(game_dir: Path) -> dict[str, Any]:
    payload = {
        "game": game_dir.as_uri() + "/",
        "sitters": SITTERS,
        "faces": FACES,
        "apart": APART,
        "lit": LIT,
    }
    got = run_js_json(_RUNNER, what="village art reads", stdin=json.dumps(payload))
    assert isinstance(got, dict)
    return got


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 여섯 그림을 구워 잰 값."""
    return read_art(GAME_DIR)


def test_a_swing_hangs_from_two_ropes(ran: dict[str, Any]) -> None:
    for swing in ran["swing"]:
        rows = swing["rows"]
        counts = [len(row) for row in rows]
        steps = [n for i, n in enumerate(counts) if i == 0 or counts[i - 1] != n]
        assert steps == [1, 4, 3, 2], "들보 · 다리와 밧줄 · 뜬 널 · 다리 차례가 아니다"
        assert counts.count(4) >= 12 and counts.count(2) >= 3, counts
        for left, plank, right in (row for row in rows if len(row) == 3):
            assert plank[1] - plank[0] + 1 >= swing["w"] / 2, "널이 두 사람이 앉기에 좁다"
            assert min(plank[0] - left[1], right[0] - plank[1]) >= 2, "널이 다리에 닿는다"
    assert min(ran["seated"]) >= 12, "둘이 앉으면 널이 안 보인다"
    for leg in ran["leg"]:
        assert leg["leaf"] * 4 <= leg["wood"], "덩굴이 다리를 덮는다"


def test_a_garden_chair_shows_around_whoever_sits(ran: dict[str, Any]) -> None:
    assert len(ran["chair"]) == 2 * len(SITTERS)
    for seat in ran["chair"]:
        above, beside, arms = SHOWS[next(iter(seat["wear"]), "bare")]
        assert seat["above"] >= above, seat
        assert min(seat["left"], seat["right"]) >= beside, seat
        assert min(seat["arms"]) >= arms, seat
    assert ran["blankets"] == 3, "나란히 놓은 의자의 담요가 덮인다"


def test_a_wall_lamp_is_one_bright_piece_on_every_paper(ran: dict[str, Any]) -> None:
    for lamp in ran["lamp"]:  # 켠 것 · 끈 것
        assert lamp["one"] >= 0.8, lamp
        assert len(lamp["clear"]) == 8 and min(lamp["clear"]) >= SHARE, lamp


def test_the_drop_paper_has_drops_not_squares(ran: dict[str, Any]) -> None:
    drops = [d for d in ran["drops"] if d["whole"]]
    assert len(drops) >= 8
    assert [d for d in drops if min(d["w"], d["h"]) < 3 or d["cut"] < 4] == []
    first, second = sorted({d["y"] for d in drops})[:2]
    by = [{d["x"] % 16 for d in drops if d["y"] == y} for y in (first, second)]
    assert by[0].isdisjoint(by[1]), "위아래 줄이 나란하다"
    assert {tuple(d["wide"][:2]) for d in drops} == {(1, 3)}, "꼭지가 길거나 뭉툭하다"
    # 걸레받이는 27줄부터 — 그 앞에 빈 줄이 하나는 있다
    assert max(d["y"] + d["h"] for d in ran["drops"]) <= 26, "방울이 걸레받이에 얹힌다"


def test_the_side_walls_run_without_rungs(ran: dict[str, Any]) -> None:
    side = ran["side"]
    base, edge = side["left"][0][0], side["left"][0][-1]
    assert base != edge
    line = [base] * 14 + [edge] * 2
    # 왼쪽 벽 · 거울로 본 오른쪽 벽은 모든 줄이 같고, 바닥 줄은 모든 세로 줄이 같다
    assert [y for y, row in enumerate(side["left"]) if row != line] == []
    assert [y for y, row in enumerate(side["right"]) if row != line] == []
    assert {tuple(col) for col in side["bottom"]} == {(edge,) * 2 + (base,) * 14}
    # 두 모서리 — 옆 테가 바닥 테를 만나 꺾이고 그 아래로 더 내려가지 않는다
    for corner in side["corners"]:
        assert corner == [line] * 2 + [[base] * 16] * 14


def test_round_eyes_are_round(ran: dict[str, Any]) -> None:
    assert len(ran["eyes"]) == 3 * len(FACES)
    for face in ran["eyes"]:
        centers = sorted({x for x, _ in face["plain"]})
        ink = {tuple(dot) for dot in face["round"]} | {tuple(dot) for dot in face["white"]}
        for at, mid in enumerate(centers):
            eye = {(x - mid, y) for x, y in ink if abs(x - mid) <= 2}
            top = min(y for _, y in eye)
            # 가운데가 부르고 네 모서리가 빈 세 점 × 네 점
            want = {(0, 0), (0, 3)} | {(x, y) for x in (-1, 0, 1) for y in (1, 2)}
            assert {(x, y - top) for x, y in eye} == want, face
            assert face["white"][at] == [mid - 1, top + 1], "빛이 왼쪽 위에 없다"
            assert top + 1 == min(y for _, y in face["plain"]), "기본 눈 줄에서 벗어난다"
        assert len(face["white"]) == len(centers)
        assert min(face["apart"]) >= 8 * len(centers), "다른 눈과 갈리지 않는다"
        assert face["behind"] < len(face["round"]) / 2, "안경알이 까맣게 찬다"
        assert min(face["edge"]) >= face["skin"] + 0.02, "눈가가 피부보다 탁하다"
