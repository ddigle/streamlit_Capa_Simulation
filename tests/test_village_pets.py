# Purpose: 텃밭마을 강아지 · 고양이 그림이 고른 그림과 점 하나까지 같고 잘린 장이 없는지 본다.

"""반려동물 그림(`frontend/village/art/pets.js`)을 node 의 점 캔버스로 굽고 점을 읽는다(캔버스는
`test_village_scene_table.py` 의 `CANVAS_JS`). 한 벌은 스물여섯 장 — 선 그림 네 방향 × 걸음 셋,
앉은 그림 네 방향 × 꼬리 둘, 자는 그림 두 방향, 먹는 그림 두 방향 × 고개 둘.

- **고른 그림과 같음**: 지문(`village_pets_art.json`)은 사용자가 고른 그리기 코드를 같은 점
  캔버스로 구워 자세마다 하나로 줄인 것이다. 생김새 열쇠는 보내는 글(`rules/pet.js` 의 pt)의 앞
  열한 글자이고, 종류 · 새끼마다 생김새 · 입은 것의 모든 값 짝(무늬 × 귀, 모자 × 귀, 털 × 눈 …)이
  한 번은 나온다.
- **칸**: 칸 맨 가장자리에는 테두리 색만 오고, 맨 아래 줄은 늘 발 점 줄이고, 둘레는 모두 테두리
  색이고(먹는 장은 빼고 — 앞쪽을 줄마다 내려 그려 털 점이 몇 개 바로 드러난다, 고른 그림이 그렇다),
  오른쪽은 왼쪽을 뒤집은 것이다.
- **새끼**: 무늬 여덟 × 귀 넷이 서로 다르게 보이고, 발 점이 어른과 같고, 어른보다 작다.
- **밥그릇 · 자리**: 먹는 장의 주둥이가 밥에 닿고 더 숙인 장은 그릇 안으로 들어간다(선 장은
  아니다). 하트 · 이름의 아래 끝(`petBox` 의 up)에는 어떤 모자도 안 닿는다.
- **표의 줄마다**: `rules/pet.js` 의 표(생김새 · 입은 것)에 있는 모든 값을 한 칸씩 바꿔 그린다 —
  표에 줄이 늘면 그림 없이는 멈춘다. 먼저 구운 이웃과 한 칸만 달라도 그 이웃의 그림을 받지
  않는다(빈 캐시에서 구운 그림과 견준다).
- **캐시**: 예순하나가 저마다 열일곱 장(걷기 열둘 · 앉기 둘 · 잠 하나 · 먹기 둘)을 쓰면 1,200칸
  아래라 다시 굽지 않는다. 더 쓰면 오래 안 쓴 것부터 지운다. 한 프레임에 새로 굽는 것은 넉 장이고,
  모르는 글자 · 얼굴 · 민무늬의 무늬 색으로 열쇠가 늘지 않는다. 기본 모습을 미리 안 구워 두어도
  몫이 찬 프레임에 던지지 않는다.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "community" / "village_pets_art.json"
POSES = ["stand", "sit", "lie", "eat"]
SHOTS = 26  # 한 생김새의 장 수

# 점 캔버스에 「한 조각만 옮겨 붙이기」(아홉 칸 drawImage — 크기 그대로)를 더한다
PET_CANVAS_JS = (
    CANVAS_JS
    + r"""
const whole = Ctx.prototype.drawImage;
Ctx.prototype.drawImage = function (src, ...at) {
  if (at.length === 2) { whole.call(this, src, ...at); return; }
  const [sx, sy, sw, sh, dx, dy, dw, dh] = at, s = src.getContext('2d').d;
  if (at.length !== 8 || sw !== dw || sh !== dh || this.flip) throw new Error('모르는 그림 붙이기');
  for (let y = 0; y < sh; y++) for (let x = 0; x < sw; x++) {
    if (sx + x >= src.width || sy + y >= src.height) continue;
    const i = ((sy + y) * src.width + sx + x) * 4;
    this.put(dx + x, dy + y, s[i], s[i + 1], s[i + 2], s[i + 3] / 255);
  }
};
"""
)

_RUNNER = (
    PET_CANVAS_JS
    + r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const four = [0, 1, 2, 3], cross = (a, b) => a.flatMap((x) => b.map((y) => [x, y]));
const SHOTS = {
  stand: cross(four, [0, 1, 2]), sit: cross(four, [0, 1]),
  lie: [[2, 0], [3, 0]], eat: cross([2, 3], [0, 1]),
};
const EACH = Object.entries(SHOTS).flatMap(([pose, list]) => list.map(([d, f]) => [d, f, pose]));
// 새로 굽는 장의 수 — 한 장을 구울 때마다 테두리를 한 번 두르며 점을 한 번 읽는다
let bakes = 0;
const read = Ctx.prototype.getImageData;
Ctx.prototype.getImageData = function (...a) { bakes++; return read.apply(this, a); };

// 색이 있는 점의 글(없으면 null) · 있는 점마다 부르기 · 점 수 · 지문
const dataOf = (s) => s.getContext('2d').d;
const at = (s, x, y) => {
  if (x < 0 || y < 0 || x >= s.width || y >= s.height) return null;
  const d = dataOf(s), i = (y * s.width + x) * 4;
  return d[i + 3] ? [d[i], d[i + 1], d[i + 2]].join() : null;
};
const dots = (s, fn) => {
  for (let y = 0; y < s.height; y++) for (let x = 0; x < s.width; x++) {
    const c = at(s, x, y); if (c) fn(x, y, c);
  }
};
const size = (s) => { let n = 0; dots(s, () => { n++; }); return n; };
const mark = (...list) => {
  let h = 2166136261;
  for (const s of list) for (const v of dataOf(s)) h = Math.imul(h ^ v, 16777619);
  return (h >>> 0).toString(16).padStart(8, '0');
};

async function main() {
  const load = (name) => import(input.game + name);
  const { PAL } = await load('palette.js'), { decPet, PLOOK, PWEAR } = await load('rules/pet.js');
  const A = await load('art/pets.js'), { w: W, h: H, ox: OX, oy: OY } = A.PET_CELL;
  const ink = rgbaOf(PAL.outline).slice(0, 3).join();
  // 칸마다 값의 수 — 규칙의 표에서 읽는다
  const racks = [0, 1, 2].map((slot) => 1 + PWEAR.filter((w) => w.slot === slot).length);
  const sizes = [...Object.values(PLOOK).map((list) => list.length), ...racks];
  const looks = input.codes.map((code) => [code, decPet(code + ':')]);

  const CASES = {
    marks() {
      const row = (p) => Object.entries(SHOTS)
        .map(([pose, list]) => mark(...list.map(([d, f]) => A.petArt(p, d, f, pose)))).join(' ');
      const back = [0, 1, 2].map((n) => mark(A.dishBack(n)));
      const things = { heart: mark(A.heartSprite()), back, front: mark(A.dishFront()) };
      return { looks: Object.fromEntries(looks.map(([code, p]) => [code, row(p)])), things };
    },

    frame() {
      const bad = [], high = [0, 0], sides = [[1, 0], [-1, 0], [0, 1], [0, -1]]; let n = 0;
      for (const [code, p] of looks) for (const [d, f, pose] of EACH) {
        const s = A.petArt(p, d, f, pose), id = `${code} ${pose}${d}${f}`; n++;
        let foot = 0, top = H, edge = 0, bare = 0;
        dots(s, (x, y, c) => {
          foot = Math.max(foot, y); top = Math.min(top, y); if (c === ink) return;
          if (x === 0 || y === 0 || x === W - 1 || y === H - 1) edge++;
          if (pose !== 'eat' && sides.some(([a, b]) => !at(s, x + a, y + b))) bare++;
        });
        high[p.baby] = Math.max(high[p.baby], OY - top);
        if (s.width !== W || s.height !== H || size(s) < 120) bad.push(`${id} 크기`);
        if (foot !== OY) bad.push(`${id} 발 ${foot}`);
        if (edge || bare) bad.push(`${id} 가장자리 ${edge} 빈 둘레 ${bare}`);
        if (d !== 3) continue;
        const left = A.petArt(p, 2, f, pose); let odd = 0;
        for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
          if (at(s, x, y) !== at(left, W - 1 - x, y)) odd++;
        }
        if (odd) bad.push(`${id} 왼쪽을 뒤집은 것과 다른 점 ${odd}`);
      }
      return { bad, n, high, foot: [OX, OY] };
    },

    pups() {
      const views = [[0, 'stand'], [1, 'stand'], [2, 'stand'], [0, 'sit'], [2, 'lie']];
      const same = [], big = []; let n = 0;
      for (const kind of [0, 1]) for (const ear of four) for (const [d, pose] of views) {
        const marks = new Map();
        for (let pat = 0; pat < 8; pat++) {
          const f = 'E' + 'ABCDEFGH'[pat] + 'F' + 'ABCD'[ear] + 'BAA';
          const art = (baby) => A.petArt({ kind, baby, f, w: 'AAA' }, d, 0, pose);
          const pup = art(1), old = art(0), m = mark(pup);
          const id = `${kind} 귀 ${ear} 무늬 ${pat} ${pose}${d}`; n++;
          if (marks.has(m)) same.push(`${id} = ${marks.get(m)}`);
          if (size(pup) >= size(old) * 0.95) big.push(`${id} ${size(pup)} / ${size(old)}`);
          marks.set(m, pat);
        }
      }
      return { same, big, n };
    },

    dish() {
      // 그릇을 제자리에 놓고 동물과 겹치는 점을 센다 — deep 은 그릇 앞면에 가려지는 점(주둥이가
      // 그릇 안), food 는 밥 위에 오는 점, past 는 그릇 너머로 나간 점
      const front = A.dishFront(), full = A.dishBack(2);
      const touch = (p, d, f, pose) => {
        const [dx, dy] = A.dishAt(p, d === 3 ? 1 : -1), out = { deep: 0, food: 0, past: 0 };
        const X = OX + dx - A.DISH.ox, Y = OY + dy - A.DISH.oy;
        dots(A.petArt(p, d, f, pose), (x, y) => {
          if (at(front, x - X, y - Y)) out.deep++;
          if (at(full, x - X, y - Y)) out.food++;
          if (d === 3 ? x - X > 14 : x - X < 3) out.past++;
        });
        return out;
      };
      const eat = [], still = []; let n = 0;
      for (const [code, p] of looks) for (const d of [2, 3]) {
        const a = touch(p, d, 0, 'eat'), b = touch(p, d, 1, 'eat'), s = touch(p, d, 0, 'stand');
        n++;
        const ok = a.food >= 3 && b.deep >= 2 && b.deep > a.deep && !a.past && !b.past;
        if (!ok) eat.push(`${code} ${d} ${JSON.stringify([a, b])}`);
        if (s.deep > 1) still.push(`${code} ${d} ${JSON.stringify(s)}`);
      }
      const parts = [0, 1, 2].map((k) => size(A.dishBack(k)));
      const cells = [front, full].map((s) => [s.width, s.height]);
      return { eat, still, n, parts, size: cells, cell: [A.DISH.w, A.DISH.h] };
    },

    spots() {
      const sizes = (pose) => [0, 1].map((baby) => A.petShade({ baby }, pose));
      const shade = ['walk', 'stand', 'sit', 'lie'].map(sizes);
      const kinds = new Set(looks.map(([, p]) => JSON.stringify(A.petBox(p)))).size;
      return { adult: A.petBox({ baby: 0 }), pup: A.petBox({ baby: 1 }), kinds, shade };
    },

    cache() {
      const crowd = looks.slice(0, 61).map(([, p]) => p), out = { most: 0, empty: 0 };
      A.buildPets(); bakes = 0;
      // 한 프레임 — 모두가 제 장을 하나씩 그린다. 모두 제 그림이 될 때까지 프레임을 넘긴다
      const frame = (shotOf) => {
        const was = bakes; A.petTurn();
        crowd.forEach((p, i) => { if (A.petSprite(p, ...shotOf(i))?.width !== W) out.empty++; });
        out.most = Math.max(out.most, bakes - was); return bakes - was;
      };
      const settle = (shotOf) => { for (let k = 0; k < 100 && frame(shotOf); k++); };
      const walk = () => { for (const [d, f] of SHOTS.stand) settle(() => [d, f, 'walk']); };
      const rest = () => {
        for (const f of [0, 1]) settle((i) => [i % 4, f, 'sit']);
        settle((i) => [2 + (i % 2), 0, 'lie']);
        for (const f of [0, 1]) settle((i) => [2 + (i % 2), f, 'eat']);
      };
      walk(); out.walk = A.petCached(); rest(); out.all = A.petCached();
      const was = bakes; walk(); rest(); out.again = bakes - was;
      // 온갖 장을 다 꺼내도 상한을 안 넘는다
      for (const [, p] of looks.slice(0, 80)) for (const shot of EACH) A.petArt(p, ...shot);
      out.cap = A.petCached(); return out;
    },

    sizes: () => sizes,

    async parts() {
      // 한 칸만 다른 이웃 — 첫 글자는 종류 · 새끼 넷, 이어 생김새 일곱 · 입은 것 셋
      const views = [[0, 0, 'sit'], [2, 1, 'stand'], [1, 0, 'stand'], [2, 0, 'lie']];
      const wrong = [], alike = []; let n = 0;
      for (const head of 'ABCD') {
        const home = head + 'CBDABBABCC', of = (art, code) => views.map((v) => (
          mark(art(decPet(code + ':'), ...v)))).join();
        const base = of(A.petArt, home);
        for (let i = 0; i < sizes.length; i++) for (let v = 0; v < sizes[i]; v++) {
          const code = home.slice(0, i + 1) + 'ABCDEFGHIJKLMNOP'[v] + home.slice(i + 2); n++;
          if (code === home) continue;
          const alone = await load('art/pets.js?' + code), got = of(A.petArt, code);
          if (got !== of(alone.petArt, code)) wrong.push(code);
          if (got === base) alike.push(head + i);
        }
      }
      return { wrong, alike, n };
    },

    oldest() {
      // 상한까지 채운 뒤 가장 먼저 구운 장을 꺼내고 하나 더 굽는다 — 둘째로 구운 장이 지워진다
      const fresh = (q) => { const was = bakes; A.petArt(...q); return bakes > was; }, kept = [];
      for (const [, p] of looks) for (const shot of EACH) {
        if (kept.length === 1200) break;
        if (fresh([p, ...shot])) kept.push([p, ...shot]);
      }
      const full = A.petCached(), [first, second, third] = kept, again = fresh(first);
      const more = fresh([{ kind: 0, baby: 0, f: 'HHHDDFA', w: 'EEE' }, 0, 0, 'stand']);
      return { full, again, more, after: [first, third, second].map(fresh), end: A.petCached() };
    },

    async cold() {
      // 기본 모습을 미리 안 구운 판 — 몫이 찬 프레임에 처음 본 동물도 그 자세의 기본 모습으로 선다
      const plain = (await load('art/pets.js?cold')).petArt, off = []; let n = 0;
      const far = (kind, baby, c) => ({ kind, baby, f: c + 'EBCCAA', w: 'BBA' });
      A.petTurn(); for (const c of 'ABCD') A.petSprite(far(0, 0, c), 0, 0, 'stand');
      const draw = (kind, baby, shot) => A.petSprite(far(kind, baby, 'F'), ...shot);
      for (const kind of [0, 1]) for (const baby of [0, 1]) for (const [d, f, pose] of EACH) {
        if (f || pose === 'eat') continue;
        const want = mark(plain({ kind, baby, f: '', w: '' }, d, 0, pose)), was = bakes; n++;
        const s = draw(kind, baby, [d, 0, pose]);
        if (mark(s) !== want || bakes - was > 1) off.push(`${kind}${baby} ${pose}${d}`);
        if (draw(kind, baby, [d, 0, pose]) !== s) off.push(`${kind}${baby} ${pose}${d} 다시`);
      }
      const ate = draw(0, 0, [2, 1, 'eat']) === draw(0, 0, [2, 0, 'stand']), was = bakes;
      A.buildPets(); return { off, n, ate, built: bakes - was, cached: A.petCached() };
    },

    keys() {
      const p = { kind: 0, baby: 0, f: 'CABBBBA', w: 'AAA' }, pup = { ...p, baby: 1 }, alike = {};
      const one = A.petArt(p, 0, 0, 'stand'), n0 = A.petCached();
      const same = (name, s, like = one) => { alike[name] = s === like; };
      same('얼굴 번호', A.petArt({ ...p, f: 'CABBBBD' }, 0, 0, 'stand'));
      same('민무늬의 무늬 색', A.petArt({ ...p, f: 'CAHBBBA' }, 0, 0, 'stand'));
      same('걷기의 선 장', A.petArt(p, 0, 0, 'walk'));
      same('모르는 자세', A.petArt(p, 0, 0, 'fly'));
      same('모르는 방향', A.petArt(p, 9, 0, 'stand'));
      same('모르는 걸음', A.petArt(p, 0, 7, 'stand'));
      same('모르는 글자', A.petArt({ ...p, w: '__?' }, 0, 0, 'stand'));
      same('뒤 판의 글자', A.petArt({ ...p, f: p.f + 'ZZ' }, 0, 0, 'stand'));
      const grown = A.petCached() - n0, lie = A.petArt(p, 2, 0, 'lie');
      for (const d of [0, 1, 2]) same('자는 모습 방향 ' + d, A.petArt(p, d, 1, 'lie'), lie);
      alike['자는 모습 오른쪽'] = A.petArt(p, 3, 1, 'lie') !== lie;
      same('앞을 보고 먹기', A.petArt(p, 0, 2, 'eat'), A.petArt(p, 2, 0, 'eat'));
      same('새끼의 옷', A.petArt({ ...pup, w: 'AAC' }, 0, 0), A.petArt(pup, 0, 0, 'stand'));
      return { alike, grown };
    },

    spent() {
      // 몫 넷을 다 쓴 프레임 — 구워 둔 장이 있으면 그 동물의 다른 장, 처음 본 동물은 기본 모습
      const cat = { kind: 1, baby: 0, f: 'HEBAABA', w: 'AAA' }, held = A.petArt(cat, 2, 0, 'stand');
      const far = (c) => ({ kind: 1, baby: 0, f: c + 'EBCCAA', w: 'BBD' });
      const plain = mark(A.petArt({ kind: 1, baby: 0, f: '', w: '' }, 2, 0, 'lie'));
      A.buildPets(); A.petTurn(); for (const c of 'ABCD') A.petSprite(far(c), 0, 0, 'stand');
      const was = bakes, shots = [[2, 1, 'walk'], [0, 0, 'sit'], [2, 0, 'lie']];
      const stood = shots.map((shot) => A.petSprite(cat, ...shot) === held);
      const base = mark(A.petSprite(far('E'), 2, 0, 'lie')) === plain, spent = bakes - was;
      A.petTurn(); return { stood, base, spent, later: A.petSprite(cat, 2, 1, 'walk') !== held };
    },
  };
  return CASES[input.what]();
}
main().then((out) => console.log(JSON.stringify(out)));
"""
)


def _fixture() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return data


def _run(what: str, codes: list[str] | None = None) -> Any:
    case = {
        "game": GAME_DIR.as_uri() + "/",
        "what": what,
        "codes": list(_fixture()["looks"]) if codes is None else codes,
    }
    return run_js_json(
        _RUNNER, what="강아지 · 고양이 그림 시험", stdin=json.dumps(case), timeout=240
    )


def test_every_look_is_the_chosen_picture() -> None:
    want = _fixture()
    got = _run("marks")
    off = [
        f"{code} {pose}"
        for code, marks in want["looks"].items()
        for pose, a, b in zip(POSES, marks.split(), got["looks"][code].split(), strict=True)
        if a != b
    ]
    assert off == [], f"다른 자세 {len(off)}"
    assert got["things"] == want["things"]


def test_fixture_meets_every_pair_of_choices() -> None:
    """종류 · 새끼마다 두 칸의 값 짝이 모두 나온다 — 얽히는 갈래를 건너뛰지 않는다."""
    sizes = _run("sizes", [])
    letters = "ABCDEFGHIJKLMNOP"
    pairs = [(i, j) for i in range(len(sizes)) for j in range(i + 1, len(sizes))]
    seen = {(c[0], i, c[1 + i], j, c[1 + j]) for c in _fixture()["looks"] for i, j in pairs}
    want = {
        (head, i, letters[m], j, letters[n])
        for head in "ABCD"
        for i, j in pairs
        for m in range(sizes[i])
        for n in range(sizes[j])
    }
    assert want - seen == set()


def test_every_row_of_the_table_has_its_own_picture() -> None:
    """규칙의 표에 있는 값마다 그림이 있고, 한 칸만 다른 이웃이 먼저 구운 그림을 받지 않는다."""
    out, sizes = _run("parts", []), _run("sizes", [])
    assert out["n"] == 4 * sum(sizes)
    assert out["wrong"] == []
    # 안 갈리는 것은 얼굴(6번 칸 — 그림이 아직 하나다)과 새끼가 안 입는 옷(9번 칸)뿐이다
    faces = [head + "6" for head in "ABCD" for _ in range(sizes[6] - 1)]
    cloth = [head + "9" for head in "CD" for _ in range(sizes[9] - 1)]
    assert sorted(out["alike"]) == sorted(faces + cloth)


def test_no_picture_is_cut_or_off_its_foot() -> None:
    out = _run("frame")
    assert out["bad"] == []
    assert out["n"] == len(_fixture()["looks"]) * SHOTS
    assert out["foot"] == [13, 23]
    box = _run("spots", [])
    assert out["high"][0] <= box["adult"]["up"]
    assert out["high"][1] <= box["pup"]["up"]


def test_pups_show_every_pattern_with_every_ear() -> None:
    out = _run("pups", [])
    assert out["n"] == 2 * 4 * 5 * 8
    assert out["same"] == []
    assert out["big"] == []


def test_snout_reaches_into_the_dish() -> None:
    out = _run("dish")
    assert out["eat"] == []
    assert out["still"] == []
    assert out["n"] == len(_fixture()["looks"]) * 2
    assert out["size"] == [out["cell"], out["cell"]]
    empty, half, full = out["parts"]
    assert empty < half < full


def test_spots_are_measured_from_one_foot_point() -> None:
    out = _run("spots")
    assert out["adult"] == {"x": -11, "y": -23, "w": 22, "h": 26, "up": 26}
    assert out["pup"] == {**out["adult"], "up": 20}
    assert out["kinds"] == 2
    assert out["shade"] == [[[7, 1], [5, 1]]] * 3 + [[[9, 1], [9, 1]]]


def test_sixty_one_pets_fit_the_cache() -> None:
    out = _run("cache")
    assert out["walk"] == 61 * 12
    assert out["all"] == 61 * 17 < 1200
    assert out["again"] == 0
    assert out["most"] == 4
    assert out["empty"] == 0
    assert out["cap"] == 1200


def test_the_longest_unseen_picture_goes_first() -> None:
    out = _run("oldest")
    assert (out["full"], out["again"], out["more"]) == (1200, False, True)
    assert out["after"] == [False, False, True], "꺼낸 장은 남고 그다음 오래된 장이 지워진다"
    assert out["end"] == 1200


def test_an_unbuilt_set_does_not_throw() -> None:
    out = _run("cold", [])
    assert out["off"] == []
    assert (out["n"], out["ate"], out["cached"]) == (2 * 2 * 10, True, 4)
    assert out["built"] == 0, "이미 구운 기본 모습을 다시 굽지 않는다"


def test_keys_do_not_grow_for_the_same_picture() -> None:
    out = _run("keys", [])
    assert [name for name, ok in out["alike"].items() if not ok] == []
    assert out["grown"] == 0


def test_a_spent_turn_shows_the_same_pet_first() -> None:
    out = _run("spent", [])
    assert out == {"stood": [True, True, True], "base": True, "spent": 0, "later": True}
