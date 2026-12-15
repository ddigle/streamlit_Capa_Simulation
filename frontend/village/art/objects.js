// Purpose: 텃밭마을 마을 · 농장 물건 그림 — 물건 그림 크기 표(SIZE)를 두고 작물 · 나무 · 가게 · 집 · 울타리 · 놀이 마당 물건 · 흙과 도구 · 감정 아이콘을 그려 미리 굽는다.
import { FARM, PAL, RAMP } from '../palette.js';
import { clamp, mulberry32, shade } from '../base.js';
import { ART } from '../state.js';
import { chk, eachOval, inEll, inOval, kit, mk, R, outline, pen, rim } from './kit.js';

// ---- 작물 ----------------------------------------------------------------
// 상자는 18×34, 밑동 줄은 b(칸 맨 아래에서 세 줄 위) — 그리기(draw.js)가 칸 왼쪽 위에서 (−1, −18) 자리에 놓고, 다 익은 것에는 (14, 14) · (3, 20) 에 반짝 점을 얹는다.
// 범례 — 0 ~ 4 는 잎(leaf 의 단), 나머지는 작물마다
const LEAFY = { 0: 'leaf.0', 1: 'leaf.1', 2: 'leaf.2', 3: 'leaf.3', 4: 'leaf.4' };
const CROP_B = 29;
// 밑동을 덮은 흙더미 — 테두리를 두른 뒤에 얹어 밭 흙에 스며든다
function mound(k, X, w) { const E = FARM.soil, y = CROP_B; k.P(X + 2, y - 1, w - 4, 1, E[3]); k.P(X, y, w, 1, E[2]); k.P(X + 1, y, w - 5, 1, E[3]); k.P(X + 1, y + 1, w - 2, 1, E[0]); k.px(X + 3, y - 1, E[4]); k.px(X + w - 4, y, E[1]); }
// 새싹 — 떡잎 둘. 해바라기만 잎이 크고 줄기가 굵다
const SEEDLING = [['.33....34.', '3432..3443', '.2321.232.', '...121....', '....2.....', '....1.....'], ['.34....34.', '3443..3443', '33321.2332', '.22.212.1.', '....21....', '....21....']];
const RADISH = [
  ['.....34.........', '....3432..34....', '.34.2321.3432...', '3432.121.2321...', '23321.1.1221.34.', '.22.21112..23432', '..1..1211.12321.', '......21..1.1...', '.....pabq.......', '....paabbr......'],
  ['......33........', '.....3443..33...', '.33..3442.3443..', '3443.2342.2443..', '34432.242.24332.', '234432342244322.', '.1234423242321..', '...12332332211..', '.....1232321....', '......12221.....', '.....pqqqqr.....', '....ppqqqqrr....', '...appqqqqrrd...', '..aaabpqqrbccd..', '..aaabbbbbbccd..', '..aabbbbbbbcdd..', '..addbbbbbbccd..', '..abbbbbbddcde..', '...bbbbbbbcde...', '....bbcccdde....'],
];
const ROOT_LEG = { ...LEAFY, a: 'white', b: 'cloth.3', c: 'cloth.2', d: 'cloth.1', e: 'cloth.0', p: 'greens.4', q: 'greens.3', r: 'greens.2' };
// 딸기 — 세 잎 포기를 뒤에서 앞으로 겹친다(작은 포기 다섯 · 큰 포기 여덟), 꽃 · 열매는 그 위
const TRIO = ['..34..', '.3443.', '343432', '233321', '.2121.'];
const BUSH_S = [[2, 21], [8, 21], [0, 24], [10, 24], [5, 23]], BUSH_L = [[1, 18], [9, 18], [5, 16], [0, 22], [10, 22], [5, 20], [1, 25], [9, 25], [5, 24]];
const BERRY_BLOOM = ['.aa.', 'aybc', 'bycc', '.bc.'], BERRY_BLOOM_LEG = { a: 'white', b: 'cloth.3', c: 'cloth.1', y: 'yellow05' };
const BERRY = ['.343.', 'p212c', 'abyac', 'bybcd', '.bcd.', '..d..'], BERRY_LEG = { ...LEAFY, p: 'apple.4', a: 'apple.3', b: 'apple.2', c: 'apple.1', d: 'apple.0', y: 'yellow08' };
function strawberry(k, s) {
  const L = RAMP.leaf, big = s > 2;
  if (big) k.E(7, 24, 7, 5, L[0]); else k.E(7, 26, 5, 3, L[0]);
  for (const [X, Y] of big ? BUSH_L : BUSH_S) k.dots(X, Y, TRIO, LEAFY);
  if (s === 3) for (const [X, Y] of [[2, 19], [9, 17], [6, 23], [12, 23], [0, 25]]) k.dots(X, Y, BERRY_BLOOM, BERRY_BLOOM_LEG);
  if (s === 4) { k.dots(6, 16, BERRY_BLOOM, BERRY_BLOOM_LEG); for (const [X, Y] of [[1, 19], [10, 18], [5, 22], [0, 25], [11, 24]]) k.dots(X, Y, BERRY, BERRY_LEG); }
}
// 해바라기 — 두 점 폭 줄기에 하트꼴 잎이 어긋나게 달리고, 꽃은 꽃잎 열여섯 장을 둘레로 편다
const BLADE_L = ['...333..', '.3444332', '34433221', '4332211.', '211.....'], BLADE_R = ['..333...', '2344433.', '12334432', '.1122332', '.....112'];
// 꽃 — a ~ d 꽃잎(밝음 → 그늘) · o 꽃잎 밑 그늘 · k · m · n 씨
const SUN = ['.....bb.bb.....', '..bb.abcbc.bb..', '..abbabcbcbbc..', '...abbccccbc...', '.bbabcooocbbcb.', 'aabbcokkkocbccc', '.bbcokmnmkocbc.', '..bcoknmnkocc..', '.bbcokmnmkocbc.', 'bbcccokkkoccccd', '.cbbccooocccbd.', '...bccbcbcbc...', '..bcdbcdbcdcc..', '..cd.bcdcd.dd..', '.....cd.dd.....'];
const SUN_LEG = { a: 'coin.4', b: 'coin.3', c: 'coin.2', d: 'coin.1', o: 'citrus.1', k: 'bark.0', m: 'bark.2', n: 'bark.3' };
const SUN_BUD = ['....y.....', '..yyzyy...', '.4yzyzy3..', '.34yzy32..', '344323221.', '334432221.', '.3343221..', '..33221...', '...121....'];
function sunflower(k, s) {
  const b = CROP_B, h = [0, 0, 7, 13, 18, 20][s], G = RAMP.leaf;
  for (let j = 0; j < h; j++) { k.px(7, b - 1 - j, G[j % 5 === 4 ? 2 : 3]); k.px(8, b - 1 - j, G[1]); }
  const at = { 2: [[0, 23], [8, 21]], 3: [[0, 22], [8, 20], [0, 16], [8, 14]], 4: [[0, 22], [8, 20], [0, 15], [8, 12]], 5: [[0, 21], [8, 18], [0, 15]] }[s];
  at.forEach(([X, Y], i) => k.dots(X, Y, i % 2 ? BLADE_R : BLADE_L, LEAFY));
  if (s === 3) k.dots(5, 12, ['..34..', '.3443.', '.2332.', '..21..'], LEAFY);
  if (s === 4) k.dots(3, 3, SUN_BUD, { ...LEAFY, y: 'yellow05', z: 'yellow08' });
  if (s === 5) k.dots(0, 0, SUN, SUN_LEG);
}
const MOUND = [[[3, 10], [3, 10], [2, 12]], [[3, 10], [4, 8], [4, 8], [4, 8]], [[3, 10], [3, 10], [3, 10], [3, 10], [3, 10]]]; // 작물 · 싹부터 단계마다 흙더미 [x, 폭]
function cropCanvas(ci, s) {
  const [c, x] = mk(18, 34), k = kit(x), b = CROP_B;
  if (s === 1) k.dots(3, b - 6, SEEDLING[ci === 2 ? 1 : 0], LEAFY);
  else if (s && ci === 0) { const g = RADISH[s - 2]; k.dots(0, b + 1 - g.length, g, ROOT_LEG); }
  else if (s) (ci === 1 ? strawberry : sunflower)(k, s);
  if (s) rim(c);
  if (s) mound(k, ...MOUND[ci][s - 1]);
  else { // 씨 — 봉긋한 흙더미에 세 알(해바라기 씨는 눈으로 안 보이게 높이를 엇갈린다)
    const E = FARM.soil, seed = [RAMP.citrus, RAMP.coin][ci];
    k.P(3, b + 1, 11, 1, FARM.mud[2]); k.P(2, b, 12, 1, E[1]); k.P(12, b - 2, 1, 2, E[0]); k.px(13, b, FARM.mud[2]); k.px(2, b - 1, E[0]); k.P(3, b - 1, 9, 1, E[2]); k.P(3, b - 2, 8, 1, E[3]); k.P(4, b - 3, 7, 1, E[3]); k.P(4, b - 3, 4, 1, E[4]); k.P(3, b - 1, 1, 1, E[4]); k.px(11, b - 3, E[1]); k.px(3, b - 3, E[1]);
    if (ci === 2) for (const [X, Y] of [[4, b - 1], [8, b - 3], [10, b]]) k.dots(X, Y - 1, ['.w', 'kk', '.d'], { k: 'iron.2', w: 'cloth.2', d: 'bark.1' }); else for (const [X, Y] of [[5, b - 1], [8, b - 3], [10, b - 1]]) { k.P(X, Y, 2, 1, seed[ci === 1 ? 1 : 3]); k.px(X, Y, seed[ci === 1 ? 3 : 4]); k.P(X, Y + 1, 2, 1, E[0]); }
  }
  return c;
}

// ---- 놓을 것 ---------------------------------------------------------------
// 그림 상자 [폭, 높이] — 장면 짓기(scenes.js)와 그리기(draw.js)가 이 높이로 아래 끝을 맞춘다. 물건의 발 자리 · 막힌 칸은 상자와 상관없다.
export const SIZE = Object.freeze({
  tree: [34, 54], bush: [22, 22], rock: [18, 16], lamp: [12, 40], fountain: [66, 58], shop: [66, 68], board: [34, 38],
  mail: [16, 30], bench: [34, 24], house: [98, 98], fence: [18, 24],
  bed: [34, 26], table: [36, 28], stool: [16, 14], swing: [82, 55], sign: [46, 34],
});
// 나무 — v 0 잎만 · 1 열매 · 2 꽃. 잎 덩어리 넷은 뒤에서 앞으로. low 는 줄기 위 잎을 통째로 그만큼 낮춘 꼴이다(길 어귀 — 상자 · 발 자리는 같다)
const CLUMPS = [[16, 30, 15, 9], [22, 21, 8, 7], [8, 22, 8, 7], [15, 11, 10, 8]];
const APPLE = ['.s.', 'abc', 'bcd'];
const APPLE_LEG = { a: 'apple.4', b: 'apple.3', c: 'apple.2', d: 'apple.1', s: 'bark.0' };
const BLOOM = ['.a.', 'abc', '.c.'];
const BLOOM_LEG = { a: 'blossom.4', b: 'coin.3', c: 'blossom.2' };
function treeCanvas(v, low = 0) {
  const [c, x] = mk(...SIZE.tree); trunk(kit(x)); x.drawImage(crownCanvas(v), 0, low); return rim(c);
}
function trunk(k) {
  const B = RAMP.bark, o = 8;
  k.P(13, 30 + o, 6, 12, B[2]); k.P(13, 30 + o, 1, 12, B[3]); k.D(16, 30 + o, 1, 12, B[1]); k.P(17, 30 + o, 2, 12, B[1]);
  k.P(15, 33 + o, 1, 3, B[1]); k.P(14, 37 + o, 1, 3, B[1]); k.px(14, 36 + o, B[3]); k.P(16, 40 + o, 1, 2, B[3]);
  k.P(15, 35 + o, 2, 1, B[0]); k.P(15, 34 + o, 2, 1, B[3]);
  k.P(11, 40 + o, 10, 2, B[1]); k.P(11, 40 + o, 4, 1, B[2]); k.px(11, 40 + o, B[3]);
  k.P(9, 41 + o, 3, 1, B[1]); k.P(20, 41 + o, 3, 1, B[0]);
  k.P(13, 31 + o, 6, 1, B[0]); k.D(13, 32 + o, 6, 1, B[0]);
}
function crownCanvas(v) {
  const [c, x] = mk(...SIZE.tree); const k = kit(x); const L = RAMP.leaf;
  // 위 덩어리마다 아래 덩어리에 그늘을 먼저 드리운다
  CLUMPS.forEach(([cx, cy, rx, ry], i) => {
    if (i) k.E(cx + 1, cy + 1, rx, ry, L[0]);
    k.ball(cx, cy, rx, ry, L, 0, 4, i ? 4.0 : 4.6);
  });
  // 잎 무늬 — 밝은 쪽엔 밝은 잎결, 어두운 쪽엔 짙은 잎결
  const r = mulberry32(31);
  for (let n = 0; n < 60; n++) {
    const [cx, cy, rx, ry] = CLUMPS[n % CLUMPS.length];
    const X = Math.round(cx + (r() * 2 - 1) * rx * 0.8), Y = Math.round(cy + (r() * 2 - 1) * ry * 0.8);
    if (!inEll(X, Y, cx, cy, rx - 2, ry - 2)) continue;
    const t = (X - cx) / rx + (Y - cy) / ry;
    if (t < -0.5) { k.px(X, Y, L[4]); k.px(X + 1, Y, L[3]); } else if (t > 0.7) { k.px(X, Y, L[0]); k.px(X + 1, Y, L[1]); }
  }
  for (const [a, b] of [[11, 7], [12, 9], [5, 18], [19, 6]]) k.px(a, b, PAL.sparkle);
  if (v === 1) for (const [a, b] of [[16, 8], [9, 12], [4, 21], [23, 18], [12, 25], [26, 27], [19, 32], [6, 31]]) { k.P(a + 1, b + 3, 3, 1, L[0]); k.dots(a, b, APPLE, APPLE_LEG); }
  if (v === 2) {
    const q = mulberry32(8);
    for (let n = 0; n < 70; n++) {
      const [cx, cy, rx, ry] = CLUMPS[n % CLUMPS.length]; const X = Math.round(cx + (q() * 2 - 1) * rx), Y = Math.round(cy + (q() * 2 - 1) * ry);
      if (inEll(X, Y, cx, cy, rx - 1, ry - 1)) k.px(X, Y, RAMP.blossom[(X - cx) / rx + (Y - cy) / ry < 0.2 ? 3 : 1]);
    }
    for (const [a, b] of [[17, 6], [9, 9], [3, 19], [10, 23], [22, 17], [25, 25], [5, 31], [15, 33], [23, 33], [14, 14]]) { k.px(a + 2, b + 2, RAMP.blossom[0]); k.dots(a, b, BLOOM, BLOOM_LEG); }
  }
  return c;
}
const BUD = ['ab', 'bc'];
const BUD_LEG = { a: 'violet.4', b: 'violet.2', c: 'violet.1' };
function bushCanvas() {
  const [c, x] = mk(...SIZE.bush); const k = kit(x); const L = RAMP.leaf;
  const clumps = [[10, 14, 9, 5], [14, 9, 5, 5], [6, 10, 5, 5], [10, 6, 5, 4]];
  clumps.forEach(([cx, cy, rx, ry], i) => { if (i) k.E(cx + 1, cy + 1, rx, ry, L[i === 1 ? 0 : 1]); k.ball(cx, cy, rx, ry, L, 0, 4, i ? 4.0 : 4.8); });
  for (const [a, b] of [[4, 8], [8, 4], [12, 7], [5, 13]]) { k.px(a, b, L[4]); k.px(a + 1, b, L[3]); }
  for (const [a, b] of [[12, 16], [8, 17], [16, 13], [10, 11]]) { k.px(a, b, L[0]); k.px(a + 1, b, L[1]); }
  for (const [a, b] of [[10, 4], [4, 11], [14, 9], [10, 14], [16, 15]]) k.dots(a, b, BUD, BUD_LEG);
  k.P(6, 19, 9, 1, L[0]); k.P(8, 2, 5, 1, L[3]); k.px(8, 2, L[4]); k.px(7, 4, PAL.sparkle);
  return rim(c);
}
// 바위 — a 가장 밝음 ~ e 가장 짙음, m · n 은 이끼
const ROCK = [
  '.....aaab.......',
  '...aaabbbbcc....',
  '..aabbbbbbccd...',
  '.aabbbcbbbbcdd..',
  '.abbbccbbbcccd..',
  'abbbbcdbbcccddd.',
  'abbbccdcccccddd.',
  'bbbcccdcccdcddee',
  'bbcccddccdddddee',
  'mncccddcdddddeee',
  'mmnccdddddddeeee',
  'mmnnddddddeeeee.',
  '.mnndddeeeeeee..',
];
const ROCK_LEG = { a: 'rock.4', b: 'rock.3', c: 'rock.2', d: 'rock.1', e: 'rock.0', m: 'leaf.2', n: 'leaf.1' };
function rockCanvas() { const [c, x] = mk(...SIZE.rock); const k = kit(x); k.dots(0, 1, ROCK, ROCK_LEG); return rim(c); }
// 가로등 — 유리는 빛 자리(칸 위 9점)에 그대로 있고, 위로 키운 몫은 갓 · 꼭지다
function lampCanvas() {
  const [c, x] = mk(...SIZE.lamp); const k = kit(x); const I = RAMP.iron, G = RAMP.glow;
  k.px(4, 1, I[4]); k.px(5, 1, I[2]); k.P(4, 2, 2, 1, I[1]); k.P(3, 3, 4, 1, I[3]); k.px(6, 3, I[1]);
  k.P(2, 4, 6, 1, I[3]); k.P(5, 4, 3, 1, I[2]); k.P(1, 5, 8, 1, I[2]); k.px(1, 5, I[4]); k.P(0, 6, 10, 1, I[2]); k.px(0, 6, I[3]); k.P(0, 7, 10, 1, I[0]);
  k.P(1, 8, 8, 8, I[1]); k.P(1, 8, 1, 8, I[3]); k.P(8, 8, 1, 8, I[0]);
  k.P(2, 9, 6, 6, G[2]); k.P(2, 9, 6, 1, G[1]); k.P(3, 10, 3, 3, G[3]); k.P(3, 10, 2, 2, G[4]); k.P(7, 10, 1, 5, G[1]); k.P(2, 14, 6, 1, G[1]); k.px(7, 14, G[0]);
  k.P(1, 16, 8, 1, I[2]); k.px(1, 16, I[4]); k.P(2, 17, 6, 1, I[1]); k.P(3, 18, 4, 1, I[0]);
  k.P(4, 19, 1, 15, I[3]); k.P(5, 19, 1, 15, I[1]);
  k.P(3, 22, 4, 1, I[3]); k.P(3, 23, 4, 1, I[0]); k.px(3, 22, I[4]);
  k.P(3, 32, 4, 2, I[2]); k.px(3, 32, I[4]); k.P(6, 32, 1, 2, I[1]);
  k.P(2, 34, 6, 1, I[3]); k.P(2, 35, 6, 3, I[1]); k.P(2, 35, 1, 3, I[2]); k.P(7, 35, 1, 3, I[0]); k.px(2, 34, I[4]);
  return rim(c);
}
// 분수 — 둥근 돌 벽(앞 테는 앉는 자리), 안쪽 물, 가운데 기둥에 물 받침 둘
function fountainCanvas() {
  const [c, x] = mk(...SIZE.fountain); const k = kit(x); const T = RAMP.stone, Q = RAMP.water; const cx = 32, top = 37;
  const oval = (cy, rx, ry, col) => eachOval(cx, cy, rx, ry, (X, Y) => k.px(X, Y, typeof col === 'string' ? col : col(X, Y)));
  // 바깥 벽 — 테를 아래로 다섯 줄 민 몫. 옆으로 갈수록 어두워지고(왼쪽이 빛) 돌 이음을 넣는다
  for (let d = 5; d >= 1; d--) oval(top + d, 31, 13, (X) => {
    const t = (X - cx) / 31, v = t < -0.6 ? 3 : t < 0.25 ? 2 : t < 0.75 ? 1 : 0;
    return T[clamp(v - (d === 3 || (Math.abs(X - cx) + (d < 3 ? 0 : 5)) % 10 === 0 ? 1 : 0) - (d === 5 ? 1 : 0), 0, 4)];
  });
  // 테 윗면 — 넓은 돌판을 이음으로 가른다. 왼쪽 위 끝에 빛 한 줄
  oval(top, 31, 13, (X, Y) => {
    if (X < cx + 14 && !inOval(X - 1, Y - 1, cx, top, 31, 13)) return T[4];
    const cut = Math.abs(((Math.atan2((Y - top) * 2.4, X - cx) / Math.PI) * 8 + 16.35) % 1) < 0.07;
    return T[(X > cx + 16 && Y > top - 2 ? 2 : 3) - (cut ? 1 : 0)];
  });
  // 안쪽 벽(뒤쪽이 보인다) · 물
  oval(top, 26, 10, (X, Y) => T[Y < top - 4 && X < cx + 12 && chk(X, Y) ? 0 : 1]);
  oval(top + 2, 26, 9, (X, Y) => {
    if (!inOval(X, Y, cx, top, 26, 10)) return T[2];
    const d = Math.hypot((X - cx) / 26, (Y - top - 2) / 9);
    return Q[d > 0.95 ? 3 : d > 0.8 ? (chk(X, Y) ? 2 : 3) : d > 0.42 ? 2 : chk(X, Y) ? 2 : 1];
  });
  for (const [a, b, w] of [[10, 35, 5], [13, 41, 6], [45, 34, 5], [41, 43, 5], [50, 39, 4], [20, 45, 4]]) { k.P(a, b, w, 1, Q[4]); k.P(a + 1, b + 1, w - 2, 1, Q[1]); }
  // 기둥 — 물거품 · 발 · 목 · 띠
  oval(41, 8, 2, Q[4]); oval(40, 6, 2, T[0]); oval(39, 6, 2, T[2]); k.P(27, 38, 5, 1, T[4]);
  for (let X = 28; X <= 36; X++) k.P(X, 24, 1, 14, T[X < 30 ? 3 : X < 33 ? 2 : X < 35 ? 1 : 0]);
  k.P(28, 24, 9, 2, T[0]); k.P(27, 31, 11, 1, T[3]); k.P(27, 32, 11, 1, T[0]); k.px(27, 31, T[4]);
  // 큰 물 받침 · 떨어지는 물줄기 · 작은 받침 · 꼭지
  oval(21, 13, 3, (X, Y) => T[clamp((X < 24 ? 3 : X < 36 ? 2 : 1) - (Y > 22 ? 1 : 0), 0, 4)]);
  oval(19, 13, 2, (X) => T[X < 36 ? 4 : 3]); oval(19, 11, 1, Q[2]); k.P(24, 18, 6, 1, Q[4]); k.P(35, 20, 5, 1, Q[3]);
  for (const [a, n] of [[21, 13], [24, 17], [40, 17], [43, 13]]) for (let j = 0; j < n; j++) if ((j + a) % 5 !== 4) k.px(a, 24 + j, Q[j % 5 < 2 ? 4 : 3]);
  for (const a of [21, 24, 40, 43]) k.P(a - 1, a > 22 && a < 42 ? 41 : 37, 3, 1, Q[4]);
  k.P(30, 11, 2, 8, T[3]); k.P(32, 11, 1, 8, T[2]); k.P(33, 11, 1, 8, T[1]);
  oval(11, 6, 1, (X, Y) => T[clamp((X < 30 ? 3 : X < 34 ? 2 : 1) - (Y > 11 ? 1 : 0), 0, 4)]); k.P(27, 10, 10, 1, T[4]); k.P(28, 10, 8, 1, Q[3]); k.P(29, 10, 3, 1, Q[4]);
  k.P(31, 6, 2, 4, T[3]); k.P(32, 6, 1, 4, T[1]); k.px(31, 5, T[4]); k.px(32, 5, T[2]);
  return rim(c);
}

// ---- 가게 ----------------------------------------------------------------
// 차양 줄마다 밝기 단(위 두 줄 밝게 · 한 줄 섞기 · 가운데 · 한 줄 섞기 · 아래 세 줄 어둡게)
const AWNING = [1, 1, 0.5, 0, 0, 0, 0, 0, 0, -0.5, -1, -1, -1];
function awningStripes(k, o) {
  const A = RAMP.awning, C = RAMP.cloth;
  for (let i = 0; i < 8; i++) {
    const r = i % 2 === 0 ? A : C;
    for (let j = 0; j < 13; j++) for (let q = 0; q < 8; q++) {
      let v = 3 + AWNING[j];
      if (v % 1) v = chk(i * 8 + q, j) ? Math.ceil(v) : Math.floor(v);
      if (q === 0) v += 1; else if (q === 7) v -= 1;
      k.px(i * 8 + q, 4 + o + j, r[clamp(v, 0, 4)]);
    }
    k.P(i * 8, 17 + o, 8, 1, r[2]); k.P(i * 8 + 1, 18 + o, 6, 1, r[2]); k.P(i * 8 + 2, 19 + o, 4, 1, r[1]); k.px(i * 8 + 1, 17 + o, r[3]); k.P(i * 8 + 7, 4 + o, 1, 13, r[1]);
  }
}
// 과일(a 가장 밝음 · b · c 가운데 · d 그늘 · e 가장 짙음 · s 꼭지 · l 잎)
const FRUIT = {
  round: ['..sl.', '.abcc', 'abccd', 'bccdd', '.cdde'],
  leafy: ['.lab.', 'labcc', 'abccd', 'bcccd', '.cdde'],
  berry: ['.ab.', 'abcd', 'bccd', '.dd.'],
};
const fruitLeg = (r) => ({ a: r + '.4', b: r + '.3', c: r + '.2', d: r + '.1', e: r + '.0', s: 'bark.1', l: 'leaf.3' });
const SPROUT = ['.ab...bc.', 'abbc.bccd', '.bccdccd.', '....e....', '...fef...'];
const SPROUT_LEG = { a: 'greens.4', b: 'greens.3', c: 'greens.2', d: 'greens.1', e: 'greens.0', f: 'bark.1' };
function shopCanvas() {
  const [c, x] = mk(...SIZE.shop); const k = kit(x); const W = RAMP.wood, B = RAMP.bark, A = RAMP.awning, C = RAMP.cloth; const o = 8;
  // 지붕 위 간판(새싹 그림)
  k.P(18, 8, 1, 3, B[1]); k.P(45, 8, 1, 3, B[1]);
  k.box(14, 0, 36, 9, W, 1); k.P(16, 2, 32, 5, C[3]); k.P(16, 6, 32, 1, C[1]); k.P(47, 2, 1, 5, C[1]); k.px(16, 2, C[4]);
  k.dots(27, 2, SPROUT, SPROUT_LEG);
  k.px(19, 4, RAMP.apple[2]); k.px(20, 4, RAMP.apple[1]); k.px(43, 4, RAMP.citrus[2]); k.px(44, 4, RAMP.citrus[1]);
  // 기둥
  for (const p of [2, 58]) { k.P(p, 16 + o, 4, 40, B[2]); k.P(p, 16 + o, 1, 40, B[3]); k.P(p + 3, 16 + o, 1, 40, B[1]); k.P(p, 19 + o, 4, 3, B[1]); k.D(p, 22 + o, 4, 2, B[1]); k.px(p + 1, 30 + o, B[1]); k.px(p + 2, 33 + o, B[3]); }
  // 판매대 — 판자 셋 · 못
  k.P(0, 34 + o, 64, 1, W[4]); k.P(0, 35 + o, 64, 2, W[3]); k.P(0, 37 + o, 64, 1, W[1]);
  for (let pl = 0; pl < 3; pl++) {
    const y = 38 + o + pl * 5;
    k.P(0, y, 64, 4, W[2]); k.P(0, y, 64, 1, W[3]); k.P(0, y, 1, 4, W[3]); k.P(63, y, 1, 4, W[1]); k.P(0, y + 4, 64, 1, W[1]);
    k.px(2, y + 2, B[0]); k.px(61, y + 2, B[0]);
    for (let s = 7 + pl * 9; s < 58; s += 23) k.P(s, y + 2, 4, 1, W[1]);
  }
  k.P(0, 53 + o, 64, 3, W[1]); k.P(0, 55 + o, 64, 1, W[0]);
  // 과일 상자 — 나무 상자 + 쌓인 과일
  [['citrus', 'round'], ['apple', 'round'], ['greens', 'leafy'], ['berry', 'berry']].forEach(([rn, shape], i) => {
    const bx = 6 + i * 14, g = FRUIT[shape], leg = fruitLeg(rn);
    const spots = shape === 'berry' ? [[0, 26], [3, 25], [6, 26], [2, 28], [5, 28]] : [[0, 27], [6, 27], [3, 25]];
    for (const [dx, dy] of spots) k.dots(bx + dx, dy + o, g, leg);
    k.px(bx + spots[spots.length - 1][0] + 1, spots[spots.length - 1][1] + o + 1, PAL.white);
    k.box(bx, 30 + o, 11, 5, W, 2); k.P(bx + 1, 32 + o, 9, 1, W[1]); k.px(bx + 1, 31 + o, W[4]);
  });
  // 차양
  awningStripes(k, o);
  k.P(0, 2 + o, 64, 1, A[3]); k.P(0, 3 + o, 64, 1, A[2]); k.P(0, 4 + o, 64, 1, A[1]); k.px(1, 2 + o, A[4]); k.px(2, 2 + o, A[4]);
  for (let i = 0; i < 8; i++) k.px(i * 8 + 4, 2 + o, i % 2 ? C[4] : A[4]);
  // 값 쪽지(동전 그림)
  k.P(26, 38 + o, 1, 2, B[1]); k.P(37, 38 + o, 1, 2, B[1]);
  k.box(24, 40 + o, 16, 8, C, 3); k.ball(29, 44 + o, 2, 2, RAMP.coin, 1, 4); k.P(33, 42 + o, 5, 1, W[1]); k.P(33, 45 + o, 4, 1, W[1]); k.px(28, 43 + o, PAL.white);
  return rim(c);
}
// 게시판 — 작은 지붕 · 나무 틀 · 코르크 판에 쪽지
function boardCanvas() {
  const [c, x] = mk(...SIZE.board); const k = kit(x); const W = RAMP.wood, B = RAMP.bark, K = RAMP.plank, C = RAMP.cloth, N = RAMP.coin, G = RAMP.glass; const o = 2;
  for (const p of [4, 25]) { k.P(p, 22 + o, 3, 12, B[2]); k.P(p, 22 + o, 1, 12, B[3]); k.P(p + 2, 22 + o, 1, 12, B[1]); k.P(p, 22 + o, 3, 2, B[0]); k.P(p - 1, 32 + o, 5, 2, B[1]); k.px(p - 1, 32 + o, B[2]); }
  k.P(7, 28 + o, 18, 1, B[2]); k.P(7, 29 + o, 18, 1, B[0]);
  k.box(1, 2 + o, 30, 20, W, 1); k.P(2, 3 + o, 28, 1, W[2]); k.P(3, 5 + o, 26, 15, K[2]); k.P(3, 5 + o, 26, 1, K[0]); k.D(3, 6 + o, 26, 1, K[1]); k.P(3, 5 + o, 1, 15, K[1]);
  for (const [a, b] of [[14, 8], [27, 9], [5, 18], [16, 17], [26, 18], [13, 12], [28, 13]]) k.px(a, b + o, K[1]);
  for (const [a, b] of [[14, 10], [17, 12], [28, 17], [15, 19]]) k.px(a, b + o, K[3]);
  // 쪽지 — 아래 · 오른쪽에 그늘, 핀은 위 가운데
  const note = (X, Y, w, h, hi, mid, lo, pin) => {
    k.P(X + 1, Y + h, w, 1, K[0]); k.P(X + w, Y + 1, 1, h, K[0]); k.P(X, Y, w, h, mid); k.P(X, Y, w, 1, hi); k.P(X, Y, 1, h, hi);
    k.P(X, Y + h - 1, w, 1, lo); k.px(X + (w >> 1), Y, pin[2]); k.px(X + (w >> 1), Y + 1, pin[0]);
  };
  note(5, 7 + o, 8, 6, C[4], C[3], C[2], RAMP.apple); k.P(6, 10 + o, 6, 1, K[1]); k.P(6, 11 + o, 4, 1, K[1]);
  note(16, 7 + o, 10, 5, N[4], PAL.cream10, PAL.yellow09, RAMP.leaf); k.P(17, 10 + o, 8, 1, K[1]);
  note(6, 15 + o, 8, 5, PAL.blue30, PAL.blue27, G[2], RAMP.citrus); k.px(8, 17 + o, G[1]); k.P(9, 16 + o, 2, 2, N[2]); k.P(7, 18 + o, 6, 1, RAMP.greens[2]);
  note(19, 14 + o, 8, 5, C[4], C[3], C[2], RAMP.berry); k.P(20, 17 + o, 5, 1, K[1]);
  // 지붕 — 위는 좁고 처마는 넓게, 그 아래 그늘
  k.P(3, 0, 26, 1, W[4]); k.P(1, 1, 30, 1, W[2]); k.P(0, 2, 32, 1, W[3]); k.P(0, 3, 32, 1, W[2]); k.P(0, 4, 32, 1, W[0]); k.P(2, 5, 28, 1, W[0]);
  for (let i = 5; i < 31; i += 6) { k.px(i, 1, W[1]); k.P(i - 3, 2, 1, 2, W[1]); }
  k.px(3, 0, PAL.white);
  return rim(c);
}
const rampOf = (col) => [shade(col, -0.45), shade(col, -0.24), col, shade(col, 0.3), shade(col, 0.62)];
function mailCanvas(col) {
  const [c, x] = mk(...SIZE.mail); const k = kit(x); const M = rampOf(col), B = RAMP.bark, A = RAMP.apple; const o = 2;
  k.P(6, 12 + o, 3, 14, B[2]); k.P(6, 12 + o, 1, 14, B[3]); k.P(8, 12 + o, 1, 14, B[1]); k.P(6, 13 + o, 3, 1, B[0]); k.px(7, 18 + o, B[1]); k.px(7, 19 + o, B[1]); k.px(7, 22 + o, B[3]);
  k.P(5, 24 + o, 5, 2, B[1]); k.px(5, 24 + o, B[2]);
  // 둥근 지붕 통 — 위는 밝게, 아래 · 오른쪽은 그늘
  k.P(3, 1 + o, 9, 1, M[4]); k.P(2, 2 + o, 11, 1, M[3]); k.P(1, 3 + o, 13, 1, M[3]); k.P(1, 4 + o, 13, 6, M[2]); k.D(1, 9 + o, 13, 1, M[1]); k.P(1, 10 + o, 13, 2, M[1]); k.P(1, 12 + o, 13, 1, M[0]);
  k.P(1, 3 + o, 1, 8, M[3]); k.P(12, 3 + o, 2, 9, M[1]); k.px(2, 3 + o, M[4]); k.px(3, 2 + o, PAL.white);
  // 편지 넣는 틈 · 이름판
  k.P(4, 6 + o, 7, 1, M[0]); k.P(4, 7 + o, 7, 1, M[3]); k.P(5, 9 + o, 5, 1, M[4]);
  // 깃발
  k.P(13, 0, 1, 9, A[1]); k.px(13, 8, A[0]); k.P(9, 0, 4, 3, A[2]); k.P(9, 0, 3, 1, A[3]); k.px(9, 0, A[4]); k.P(10, 2, 3, 1, A[1]);
  return rim(c);
}
// 긴 의자 — 앉는 판은 앉은 사람 엉덩이 줄에 그대로, 위로 키운 몫은 등받이 윗살이다
function benchCanvas() {
  const [c, x] = mk(...SIZE.bench); const k = kit(x); const W = RAMP.wood, I = RAMP.iron; const o = 2;
  for (const p of [2, 27]) { k.P(p, 0, 3, 11 + o, I[1]); k.P(p, 0, 1, 11 + o, I[3]); }
  const slat = (Y, h, hi) => {
    k.P(0, Y, 32, h, W[hi]); k.P(0, Y, 32, 1, W[hi + 1]); k.P(0, Y + h - 1, 32, 1, W[hi - 1]); k.P(0, Y, 1, h, W[hi + 1]); k.P(31, Y, 1, h, W[hi - 1]);
    for (const a of [3, 28]) k.px(a, Y + (h >> 1), I[4]);
  };
  slat(1, 3, 2); slat(5, 4, 2);
  for (const [a, b] of [[8, 2], [17, 2], [11, 6], [21, 7], [14, 7]]) k.P(a, b, 4, 1, W[1]);
  // 앉는 판 — 윗면 두 살(밝게)과 앞 옆면
  k.P(0, 8 + o, 32, 1, W[0]); k.P(0, 9 + o, 32, 2, W[3]); k.P(0, 9 + o, 32, 1, W[4]); k.P(0, 11 + o, 32, 1, W[1]); k.P(0, 12 + o, 32, 1, W[3]); k.P(0, 13 + o, 32, 1, W[1]); k.P(31, 9 + o, 1, 4, W[2]);
  for (const a of [6, 15, 24]) k.P(a, 10 + o, 5, 1, W[2]);
  // 다리 · 팔걸이
  for (const p of [2, 27]) { k.P(p, 14 + o, 3, 5, I[1]); k.P(p, 14 + o, 1, 5, I[3]); k.P(p, 14 + o, 3, 1, I[0]); k.P(p + (p > 9 ? 0 : -1), 18 + o, 4, 1, I[1]); }
  for (const p of [0, 30]) { k.P(p, 6 + o, 2, 1, I[4]); k.P(p, 7 + o, 2, 1, I[2]); k.P(p, 8 + o, 1, 4, I[3]); k.P(p + 1, 8 + o, 1, 4, I[1]); }
  return rim(c);
}
// 화단 — 돌 테 안 흙에 꽃 세 줄. 뒤에서 앞으로 겹쳐 그린다
const TULIP = ['a.b', 'abb', 'bbc', '.d.'];
const DAISY = ['.a.', 'aya', '.b.', '.d.'];
function bedCanvas() {
  const [c, x] = mk(...SIZE.bed); const k = kit(x); const T = RAMP.stone, G = RAMP.greens, L = RAMP.leaf;
  // 뒤 테 · 흙 · 옆 테
  k.P(0, 8, 32, 9, T[3]); k.P(0, 8, 32, 1, T[4]); k.P(2, 10, 28, 8, RAMP.bark[0]); k.D(2, 11, 28, 6, RAMP.bark[1]); k.P(0, 9, 1, 9, T[4]); k.P(31, 9, 1, 9, T[1]);
  // 잎 — 뒤는 짙고 앞은 밝다
  for (let i = 0; i < 14; i++) { const X = 2 + i * 2, h = 4 + ((i * 5) % 3); k.P(X, 13 - h, 1, h, L[1]); k.P(X + 1, 14 - h, 1, h, L[2]); }
  const r = mulberry32(23), kinds = [RAMP.apple, RAMP.coin, RAMP.blossom, RAMP.berry, RAMP.citrus];
  // 꽃 — 세 줄, 줄마다 어긋나게. 짝수 송이는 봉오리, 홀수 송이는 활짝 핀 꽃
  [[3, 1, 6], [1, 5, 7], [3, 9, 6]].forEach(([X0, Y0, n], row) => {
    for (let i = 0; i < n; i++) {
      const X = X0 + Math.round((i * 28) / n), Y = Y0 + ((r() * 2) | 0), q = kinds[(i * 2 + row * 3) % 5], tulip = (i + row) % 2 === 0;
      k.P(X + 1, Y + 3, 1, 15 - Y - 3, G[1]); k.px(X, Y + 5, G[2]); k.px(X + 2, Y + 6, G[3]); k.px(X + 1, Y + 4, G[0]);
      (tulip ? TULIP : DAISY).forEach((s, j) => { for (let m = 0; m < 3; m++) { const ch = s[m]; if (ch !== '.') k.px(X + m, Y + j, ch === 'a' ? q[4] : ch === 'b' ? q[3] : ch === 'c' ? q[1] : ch === 'y' ? (q === RAMP.coin ? RAMP.citrus[1] : RAMP.coin[2]) : G[0]); } });
      if (!tulip) k.px(X + 1, Y + 2, q[2]);
    }
  });
  for (let X = 2; X < 30; X += 3) { k.P(X, 15, 1, 2, G[(X >> 1) % 3 + 1]); k.px(X + 1, 16, G[2]); }
  // 앞 테 — 윗면과 돌 이음이 난 앞면
  k.P(0, 17, 32, 2, T[3]); k.P(0, 17, 32, 1, T[4]); k.P(0, 19, 32, 5, T[2]); k.P(0, 19, 32, 1, T[1]); k.P(0, 23, 32, 1, T[0]); k.P(0, 19, 1, 4, T[3]); k.P(31, 18, 1, 6, T[0]);
  for (const X of [7, 15, 23]) { k.P(X, 17, 1, 2, T[2]); k.P(X, 20, 1, 3, T[0]); k.P(X + 1, 20, 1, 3, T[3]); }
  k.P(3, 21, 2, 1, T[3]); k.P(18, 22, 3, 1, T[1]); k.P(27, 21, 2, 1, T[1]);
  return rim(c);
}
// 놀이 탁자 — 줄 친 판이 새겨진 윗면과 두꺼운 다리. 판 위에 두다 만 돌, 판 곁에 돌 그릇 둘
function tableCanvas() {
  const [c, x] = mk(...SIZE.table); const k = kit(x); const W = RAMP.wood, K = RAMP.plank, B = RAMP.bark, I = RAMP.iron, C = RAMP.cloth;
  // 다리 · 밑 그늘
  k.P(4, 17, 26, 4, B[0]); for (const p of [2, 27]) { k.P(p, 16, 5, 10, B[2]); k.P(p, 16, 1, 10, B[3]); k.P(p + 4, 16, 1, 10, B[1]); k.P(p, 16, 5, 2, B[0]); k.P(p, 25, 5, 1, B[1]); }
  k.P(7, 20, 20, 2, B[1]); k.P(7, 20, 20, 1, B[2]);
  // 윗면 — 모서리를 깎고 나뭇결을 넣는다
  k.P(1, 0, 32, 14, W[3]); k.P(0, 1, 34, 12, W[3]); k.P(1, 0, 32, 1, W[4]); k.P(0, 1, 1, 12, W[4]); k.P(33, 1, 1, 12, W[2]);
  for (const [a, b, w] of [[2, 3, 4], [1, 8, 5], [28, 5, 4], [27, 10, 5], [3, 11, 3]]) k.P(a, b, w, 1, W[2]);
  // 앞 옆면
  k.P(0, 13, 34, 3, W[1]); k.P(1, 13, 32, 1, W[2]); k.P(1, 15, 32, 1, W[0]);
  // 판 — 가로 넷 · 세로 여섯 줄
  k.P(7, 1, 20, 12, K[1]); k.P(7, 1, 20, 1, K[3]); k.P(8, 2, 18, 10, K[3]); k.P(8, 11, 18, 1, K[2]); k.P(26, 2, 1, 10, K[0]);
  for (let i = 0; i < 4; i++) k.P(9, 3 + i * 2 + (i > 1 ? 1 : 0), 16, 1, K[1]); for (let i = 0; i < 6; i++) k.P(9 + i * 3, 3, 1, 8, K[1]);
  // 돌 — 검은 것 둘 · 흰 것 둘(두 점 폭, 아래에 그늘)
  const stone = (X, Y, r, hi, lo) => { k.P(X, Y + 1, 2, 1, K[0]); k.P(X, Y - 1, 2, 2, r[hi]); k.px(X, Y - 1, r[4]); k.px(X + 1, Y, r[lo]); };
  for (const [X, Y] of [[11, 5], [20, 8]]) stone(X, Y, I, 1, 0);
  for (const [X, Y] of [[14, 8], [20, 4]]) stone(X, Y, C, 3, 0);
  // 돌 그릇 — 왼쪽은 흰 돌, 오른쪽은 검은 돌
  for (const [X, q] of [[2, C], [29, I]]) { k.P(X, 5, 4, 4, B[1]); k.P(X, 5, 4, 1, B[3]); k.P(X, 8, 4, 1, B[0]); k.P(X + 1, 5, 2, 2, q[2]); k.px(X + 1, 5, q[4]); }
  return rim(c);
}
// 걸상 — 앉는 윗면은 앉은 사람 엉덩이 줄에 온다
function stoolCanvas() {
  const [c, x] = mk(...SIZE.stool); const k = kit(x); const W = RAMP.wood, B = RAMP.bark;
  for (const p of [2, 10]) { k.P(p, 6, 2, 6, B[2]); k.P(p, 6, 1, 6, B[3]); k.P(p + 1, 7, 1, 5, B[1]); }
  k.P(6, 7, 2, 4, B[1]); k.P(4, 9, 6, 1, B[1]);
  k.P(2, 0, 10, 1, W[4]); k.P(1, 1, 12, 1, W[4]); k.P(0, 2, 14, 2, W[3]); k.P(1, 4, 12, 1, W[3]); k.P(0, 4, 1, 1, W[2]); k.P(13, 4, 1, 1, W[1]);
  k.P(0, 5, 14, 1, W[2]); k.P(1, 6, 12, 1, W[1]); k.P(2, 7, 10, 1, W[0]); k.P(4, 2, 5, 1, W[2]); k.P(7, 3, 4, 1, W[2]); k.P(3, 1, 3, 1, PAL.sparkle);
  return rim(c);
}
// 그네 틀 — 양 끝에 벌어진 두 다리, 위에 가로대. 줄과 앉는 판은 흔들리므로 따로 굽는다(swingSeatCanvas)
function swingCanvas() {
  const [c, x] = mk(...SIZE.swing); const k = kit(x); const W = RAMP.wood, B = RAMP.bark, I = RAMP.iron, A = RAMP.awning;
  const leg = (x0, dx, y1, r, hi) => { for (let Y = 3; Y < y1; Y++) { const X = Math.round(x0 + (dx * (Y - 3)) / (y1 - 3)); k.P(X, Y, 3, 1, r[2]); k.px(X, Y, r[hi]); k.px(X + 2, Y, r[1]); } };
  // 뒤 다리(안쪽 · 짙음) → 앞 다리(바깥쪽)
  leg(3, 4, 46, B, 2); leg(74, -4, 46, B, 2); leg(3, -3, 53, W, 4); leg(74, 3, 53, W, 4);
  for (const [X, w] of [[3, 6], [71, 6]]) { k.P(X, 31, w, 2, W[2]); k.P(X, 31, w, 1, W[3]); k.P(X, 33, w, 1, W[0]); }
  // 가로대 — 줄무늬 감은 양 끝 · 줄 고리
  k.P(2, 1, 76, 4, W[2]); k.P(2, 1, 76, 1, W[4]); k.P(2, 2, 76, 1, W[3]); k.P(2, 4, 76, 1, W[0]);
  for (const X of [14, 40, 58]) k.P(X, 3, 7, 1, W[1]);
  for (const X0 of [2, 70]) for (let i = 0; i < 8; i += 4) { k.P(X0 + i, 1, 2, 4, A[2]); k.P(X0 + i, 1, 2, 1, A[4]); k.P(X0 + i, 4, 2, 1, A[0]); }
  for (const s of [24, 56]) for (const d of [-10, 9]) { k.P(s + d - 1, 1, 3, 5, I[1]); k.P(s + d - 1, 1, 3, 1, I[4]); k.px(s + d, 3, I[3]); }
  return rim(c);
}
// 그네의 쇠줄 둘과 앉는 판 — 줄은 넉넉히 길게 굽고, 그릴 때 가로대에서 흔들린 자리까지만 위를 잘라 붙인다
function swingSeatCanvas() {
  const [c, x] = mk(24, 56); const k = kit(x); const W = RAMP.wood, I = RAMP.iron;
  for (const X of [1, 20]) for (let Y = 0; Y < 51; Y++) k.px(X, Y, I[Y % 3 === 2 ? 1 : Y % 3 ? 3 : 4]);
  k.P(0, 50, 22, 1, W[4]); k.P(0, 51, 22, 1, W[3]); k.P(0, 52, 22, 1, W[1]); k.P(5, 51, 4, 1, W[2]); k.P(13, 51, 5, 1, W[2]);
  for (const X of [1, 20]) { k.px(X, 50, I[4]); k.px(X, 51, I[1]); }
  return rim(c);
}
// 표지판 — 기둥 둘에 판 하나. 글은 그릴 때 쓴다(draw.js drawSign)
function signCanvas() {
  const [c, x] = mk(...SIZE.sign); const k = kit(x); const W = RAMP.wood, B = RAMP.bark, K = RAMP.plank, L = RAMP.leaf, G = RAMP.greens;
  for (const p of [8, 32]) { k.P(p, 15, 4, 17, B[2]); k.P(p, 15, 1, 17, B[3]); k.P(p + 3, 15, 1, 17, B[1]); k.P(p, 16, 4, 2, B[0]); k.px(p + 1, 22, B[1]); k.px(p + 2, 26, B[3]); }
  k.P(1, 0, 42, 16, W[1]); k.P(0, 1, 44, 14, W[1]); k.P(1, 0, 42, 1, W[3]); k.P(0, 1, 1, 14, W[2]); k.P(1, 15, 42, 1, W[0]); k.P(43, 1, 1, 14, W[0]);
  k.P(2, 2, 40, 12, K[3]); k.P(2, 2, 40, 1, K[1]); k.P(2, 3, 1, 11, K[2]); k.P(3, 13, 39, 1, K[4]);
  for (const [a, b, w] of [[5, 4, 4], [30, 12, 6], [12, 12, 5], [35, 5, 4]]) k.P(a, b, w, 1, K[2]);
  for (const [a, b] of [[1, 1], [42, 1], [1, 14], [42, 14]]) k.px(a, b, W[4]);
  // 기둥 밑 풀
  for (const [a, h] of [[5, 2], [6, 4], [12, 3], [13, 2], [30, 3], [31, 2], [36, 4], [37, 2]]) { k.P(a, 32 - h, 1, h, L[1]); k.px(a, 32 - h, G[2]); }
  return rim(c);
}
// 출하 상자 — 뚜껑 · 판자 둘 · 쇠띠 둘에 동전 무늬
function binCanvas() {
  const [c, x] = mk(26, 22); const k = kit(x); const W = RAMP.wood, I = RAMP.iron;
  // 뚜껑 윗면과 앞 턱
  k.P(1, 2, 22, 1, W[4]); k.P(0, 3, 24, 2, W[3]); k.P(0, 3, 1, 2, W[4]); k.P(23, 3, 1, 2, W[2]); k.P(8, 3, 5, 1, W[2]); k.P(13, 4, 4, 1, W[2]);
  k.P(0, 5, 24, 2, W[2]); k.P(0, 5, 24, 1, W[3]); k.P(0, 7, 24, 1, W[0]);
  // 앞면 판자 — 결 · 이음 · 바닥 그늘, 오른쪽 끝이 어둡다
  for (const y of [8, 14]) { k.P(0, y, 24, 5, W[2]); k.P(0, y, 24, 1, y === 8 ? W[1] : W[3]); k.P(0, y, 1, 5, W[3]); k.P(23, y, 1, 5, W[1]); k.P(0, y + 5, 24, 1, y === 8 ? W[1] : W[0]); }
  for (const [a, b, w] of [[7, 10, 3], [14, 17, 3], [1, 16, 2], [21, 11, 2]]) k.P(a, b, w, 1, W[1]);
  // 쇠띠 · 못
  for (const a of [4, 18]) { k.P(a, 2, 2, 18, I[2]); k.P(a, 2, 1, 17, I[3]); k.px(a, 2, I[4]); k.P(a, 7, 2, 1, I[0]); k.P(a, 19, 2, 1, I[0]); k.px(a, 10, I[4]); k.px(a, 16, I[4]); }
  k.ball(12, 12, 3, 3, RAMP.coin, 1, 4); k.P(11, 11, 1, 3, RAMP.coin[1]); k.px(10, 10, PAL.white);
  return rim(c);
}
// 집(바깥) — z 는 집 단계. 아래층의 창 둘 · 문은 세 단계가 같은 자리(빛 자리 · 들어가는 칸)라 그림 아래 끝에 맞춰 두고, 넓힌 몫은 위로 자란다 —
// 0 작은 다락창 · 1 지붕을 올려 큰 다락방(박공)과 문 앞 화분 · 2 한 층을 더 올려 창 둘과 발코니. HOUSE_LIGHTS 는 집 첫 칸(왼쪽 위) 왼쪽 위 점에서 잰 빛 [x, y, 반지름]
export const HOUSE_SIZE = Object.freeze([SIZE.house, [98, 104], [98, 120]]);
export const HOUSE_LIGHTS = Object.freeze([[[19, 58, 30], [71, 58, 30]], [[19, 58, 30], [71, 58, 30], [48, 16, 22]], [[19, 58, 30], [71, 58, 30], [48, 0, 22], [19, 28, 24], [71, 28, 24]]]);
function houseCanvas(z) {
  const [c, x] = mk(...HOUSE_SIZE[z]); const k = kit(x), o = 8 + HOUSE_SIZE[z][1] - SIZE.house[1], eave = z === 2 ? 46 : 38 + o; // o 아래층이 내려온 만큼 · eave 처마 줄
  if (z === 2) smokestack(k, 18, 2, 16);
  smokestack(k, 70, 0, 27);
  roof(k, 8, eave); if (z) gable(k, 48, 12, eave, z); else dormer(k);
  if (z === 2) upstairs(k, eave + 3, 41 + o);
  ground(k, o, z);
  return rim(c);
}
const HOUSES = [];
export const houseSprite = (z) => HOUSES[z] || (HOUSES[z] = houseCanvas(z));
// 굴뚝 — 벽돌 · 돌 갓(갓 위 끝이 Y)
function smokestack(k, X, Y, h) {
  const F = RAMP.roof, T = RAMP.stone;
  k.P(X, Y + 3, 9, h - 3, F[2]);
  for (let j = 0; j < (h - 3) / 3; j++) { k.P(X, Y + 5 + j * 3, 9, 1, F[1]); k.P(X + 2 + (j % 2) * 3, Y + 3 + j * 3, 1, 2, F[1]); k.P(X + 7 - (j % 2) * 2, Y + 3 + j * 3, 1, 2, F[1]); }
  k.P(X, Y + 3, 1, h - 3, F[3]); k.P(X + 7, Y + 3, 2, h - 3, F[0]); k.P(X - 2, Y, 13, 1, T[4]); k.P(X - 2, Y + 1, 13, 1, T[3]); k.P(X - 2, Y + 2, 13, 1, T[1]); k.P(X + 10, Y, 1, 2, T[2]); k.P(X, Y + 3, 9, 1, F[0]);
}
// 지붕(top 마루 · eave 처마) — 기와 줄마다 아래 끝이 짙고, 왼쪽이 밝다
function roof(k, top, eave) {
  const F = RAMP.roof, tone = new Map(), r = mulberry32(5); // 기와 한 장마다 조금 밝거나 어둡게
  for (let Y = top; Y <= eave; Y++) {
    const n = Math.max(0, Math.round(16 - (Y - top) * 0.42)), row = Math.floor((Y - top - 2) / 5), j = (Y - top - 2) - row * 5;
    for (let X = n; X < 96 - n; X++) {
      const at = X + (row & 1 ? 4 : 0), q = at % 8, id = row * 16 + (at >> 3);
      if (!tone.has(id)) { const t = r(); tone.set(id, t < 0.16 ? 1 : t > 0.86 ? -1 : 0); }
      let v = 2 + (j > 0 && j < 4 ? tone.get(id) : 0);
      if (j === 0) v += 1; else if (j === 4 || q === 7) v = 1;
      const under = 95 - n - X; if (under < 6 || (under < 11 && chk(X, Y))) v -= 1; // 오른쪽 비탈 쪽은 그늘
      k.px(X, Y, F[clamp(v, 0, 4)]);
    }
    k.px(n, Y, F[4]); k.px(95 - n, Y, F[0]);
  }
  k.P(16, top, 64, 1, F[4]); k.P(16, top + 1, 64, 1, F[3]); k.P(16, top + 2, 64, 1, F[0]); for (let X = 22; X < 80; X += 8) k.P(X, top, 1, 2, F[1]);
  k.P(0, eave, 96, 1, F[3]); k.P(0, eave + 1, 96, 2, F[0]); k.px(0, eave, F[4]);
}
// 작은 다락창(단계 0)
function dormer(k) {
  const F = RAMP.roof, W = RAMP.wood, Z = RAMP.plaster, G = RAMP.glass;
  k.P(41, 21, 14, 15, Z[2]); k.P(41, 21, 1, 15, Z[3]); k.P(53, 21, 2, 15, Z[1]); k.P(40, 35, 16, 1, F[0]);
  for (let j = 0; j < 8; j++) { k.P(47 - j, 14 + j, 2 + j * 2, 1, j < 2 ? F[2] : Z[1]); k.P(46 - j, 14 + j, 2, 1, F[4]); k.P(46 - j, 15 + j, 2, 1, F[3]); k.P(48 + j, 14 + j, 2, 1, F[3]); k.P(48 + j, 15 + j, 2, 1, F[1]); }
  k.P(44, 25, 8, 9, W[1]); k.P(45, 26, 6, 7, G[2]); k.P(45, 26, 3, 3, G[3]); k.px(45, 26, G[4]); k.P(48, 30, 3, 3, G[1]); k.P(47, 26, 1, 7, W[2]); k.P(45, 29, 6, 1, W[2]); k.P(43, 34, 10, 1, W[3]);
}
// 큰 다락방(단계 1 · 2) — 앞으로 나온 박공 벽에 둥근 창과 꽃 상자. 꼭대기 (cx, top) 에서 처마까지 벌어진다
function gable(k, cx, top, eave, z) {
  const F = RAMP.roof, W = RAMP.wood, Z = RAMP.plaster, G = RAMP.glass, h = eave - top, half = (j) => Math.round(2 + j * 0.78);
  for (let j = 0; j <= h; j++) {
    const n = half(j), Y = top + j;
    k.P(cx - n, Y, n * 2, 1, Z[j < 9 ? 1 : 2]); if (j > 8 && j % 6 === 2) { k.P(cx - n, Y, n * 2, 1, Z[1]); } if (j > 8 && j % 6 === 3) k.P(cx - n, Y, n * 2, 1, Z[3]);
    for (let i = 3; i < 7; i++) if (i < 5 || chk(i, j)) k.px(cx + n - i, Y, Z[1]);
  }
  for (let j = 0; j <= h + 1; j++) { const n = half(j), Y = top + j; k.P(cx - n - 3, Y, 2, 1, F[4]); k.P(cx - n - 1, Y, 2, 1, F[3]); k.P(cx - n + 1, Y, 1, 1, Z[0]); k.P(cx + n - 2, Y, 1, 1, Z[0]); k.P(cx + n - 1, Y, 2, 1, F[2]); k.P(cx + n + 1, Y, 2, 1, F[1]); k.px(cx + n + 3, Y, F[0]); }
  k.P(cx - 3, top - 2, 6, 1, F[4]); k.P(cx - 4, top - 1, 8, 1, F[3]); k.P(cx - 1, top - 1, 2, 3, F[2]);
  // 들보 — 양 끝이 기와 밑으로 들어간다
  const beam = half(8); k.P(cx - beam + 2, top + 8, beam * 2 - 4, 2, W[1]); k.P(cx - beam + 2, top + 8, beam * 2 - 4, 1, W[3]); k.P(cx - 1, top + 4, 2, 4, W[1]); k.px(cx - 1, top + 4, W[3]);
  // 둥근 머리 창
  const y = top + 12, b = y + 13; k.P(cx - 7, y + 1, 14, 12, W[1]); k.P(cx - 5, y, 10, 1, W[2]); k.P(cx - 7, y + 1, 1, 12, W[3]); k.P(cx + 6, y + 1, 1, 12, W[0]);
  k.P(cx - 5, y + 2, 10, 11, G[2]); k.P(cx - 4, y + 1, 8, 1, G[2]); k.P(cx - 5, y + 8, 10, 5, G[1]); k.D(cx - 5, y + 7, 10, 1, G[1]);
  for (const [dx, dy, n] of [[-3, 2, 2], [-4, 3, 2], [3, 3, 2], [2, 4, 2], [1, 5, 2]]) k.P(cx + dx, y + dy, n, 1, G[4]);
  k.P(cx - 1, y + 1, 2, 12, W[2]); k.P(cx, y + 1, 1, 12, W[1]); k.P(cx - 5, y + 6, 10, 1, W[2]);
  planterBox(k, cx - 8, b, 16, z === 1 ? [RAMP.coin, RAMP.apple, RAMP.blossom, RAMP.coin] : [RAMP.violet, RAMP.coin, RAMP.blossom, RAMP.apple]);
}
// 창 아래 꽃 상자 — 폭 w, 윗줄 Y 에서 잎이 넘친다
function planterBox(k, X, Y, w, buds) {
  const W = RAMP.wood, L = RAMP.leaf;
  k.P(X, Y + 2, w, 1, W[3]); k.P(X, Y + 3, w, 2, W[1]); k.P(X, Y + 5, w, 1, W[0]); k.px(X, Y + 2, W[4]);
  for (let i = 0; i < w - 2; i++) k.P(X + 1 + i, Y + (i % 3 ? 0 : 1), 1, 2, L[i % 4 === 1 ? 3 : i % 4 === 3 ? 1 : 2]);
  buds.forEach((q, i) => { const b = X + 2 + Math.round((i * (w - 4)) / buds.length); k.px(b + 1, Y + 1, L[0]); k.P(b, Y - 1, 2, 2, q[2]); k.px(b, Y - 1, q[4]); k.px(b + 1, Y, q[1]); });
}
// 벽 한 층(Y 부터 h 줄) — 판자 결, 처마 그늘, 양끝 기둥. 오른쪽이 어둡다
function wall(k, Y, h) {
  const W = RAMP.wood, Z = RAMP.plaster;
  k.P(4, Y, 88, h, Z[2]);
  for (let j = Y + 5; j < Y + Math.min(h, 35); j += 6) { k.P(4, j, 88, 1, Z[1]); k.P(4, j + 1, 88, 1, Z[3]); }
  k.P(4, Y, 88, 2, Z[0]); k.D(4, Y + 2, 88, 1, Z[0]); k.D(4, Y + 3, 88, 1, Z[1]); k.D(86, Y, 3, Math.min(h, 36), Z[1]);
  for (const [p, hi, lo] of [[4, 3, 1], [89, 2, 0]]) { const n = Math.min(h, 36); k.P(p, Y, 3, n, W[hi - 1]); k.P(p, Y, 1, n, W[hi]); k.P(p + 2, Y, 1, n, W[lo]); k.P(p, Y, 3, 2, W[0]); }
}
// 창(틀 왼쪽 위 (a, Y), 폭 18) — 유리 · 커튼 · 꽃 상자
function casement(k, a, Y, buds) {
  const W = RAMP.wood, G = RAMP.glass, L = RAMP.leaf;
  k.P(a - 1, Y - 1, 20, 1, W[3]); k.P(a, Y, 18, 16, W[1]); k.P(a, Y, 1, 16, W[2]); k.P(a + 17, Y, 1, 16, W[0]);
  k.P(a + 2, Y + 2, 14, 12, G[2]); k.P(a + 2, Y + 10, 14, 4, G[1]); k.D(a + 2, Y + 9, 14, 1, G[1]);
  for (const [dx, dy, n] of [[5, 2, 3], [4, 3, 3], [12, 2, 3], [11, 3, 3], [10, 4, 3]]) k.P(a + dx, Y + 1 + dy, n, 1, G[4]);
  k.P(a + 2, Y + 2, 3, 4, RAMP.cloth[4]); k.P(a + 2, Y + 6, 2, 3, RAMP.cloth[3]); k.P(a + 13, Y + 2, 3, 4, RAMP.cloth[3]); k.P(a + 14, Y + 6, 2, 3, RAMP.cloth[1]);
  k.P(a + 8, Y + 2, 2, 12, W[2]); k.P(a + 9, Y + 2, 1, 12, W[1]); k.P(a + 2, Y + 7, 14, 1, W[2]); k.P(a + 2, Y + 8, 14, 1, W[1]); k.P(a + 2, Y + 2, 14, 1, G[1]);
  k.P(a - 1, Y + 16, 20, 1, W[3]); k.P(a - 1, Y + 17, 20, 2, W[1]); k.P(a - 1, Y + 19, 20, 1, W[0]); k.px(a - 1, Y + 16, W[4]);
  for (let i = 0; i < 18; i++) k.P(a + i, Y + 14 + (i % 3 ? 0 : 1), 1, 2, L[i % 4 === 1 ? 3 : i % 4 === 3 ? 1 : 2]);
  buds.forEach((q, i) => { const b = a + 1 + i * 4; k.px(b + 1, Y + 15, L[0]); k.P(b, Y + 13, 2, 2, q[2]); k.px(b, Y + 13, q[4]); k.px(b + 1, Y + 14, q[1]); });
}
// 아래층 — 벽 · 주춧돌 · 창 둘 · 문 · 디딤돌. 넓힌 집은 문 앞 화분 · 벽을 타는 덩굴이 더해진다
function ground(k, o, z) {
  const F = RAMP.roof, W = RAMP.wood, B = RAMP.bark, Z = RAMP.plaster, T = RAMP.stone;
  wall(k, 41 + o, 40);
  // 주춧돌
  k.P(4, 76 + o, 88, 5, T[2]); k.P(4, 76 + o, 88, 1, T[4]); k.P(4, 80 + o, 88, 1, T[0]); k.P(4, 78 + o, 88, 1, T[1]);
  for (let X = 10; X < 92; X += 11) { k.P(X, 77 + o, 1, 1, T[1]); k.P(X - 5, 79 + o, 1, 1, T[0]); k.px(X + 2, 77 + o, T[3]); }
  casement(k, 10, 50 + o, [RAMP.apple, RAMP.coin, RAMP.blossom, RAMP.apple]); casement(k, 62, 50 + o, [RAMP.blossom, RAMP.coin, RAMP.apple, RAMP.violet]);
  // 문 — 판자 · 쪽창 · 손잡이, 위에 작은 차양
  k.P(33, 53 + o, 14, 28, W[0]); k.P(34, 54 + o, 12, 27, B[2]); k.P(34, 54 + o, 1, 27, B[3]); k.P(45, 54 + o, 1, 27, B[1]);
  for (const a of [37, 41]) { k.P(a, 55 + o, 1, 26, B[1]); k.P(a + 1, 55 + o, 1, 26, B[3]); }
  k.P(37, 56 + o, 6, 6, W[0]); k.P(38, 57 + o, 4, 4, RAMP.glow[1]); k.P(38, 57 + o, 2, 2, RAMP.glow[3]);
  for (const b of [64, 76]) { k.P(34, b + o, 12, 2, B[1]); k.P(34, b + o, 12, 1, B[3]); }
  k.P(43, 69 + o, 2, 2, RAMP.coin[2]); k.px(43, 69 + o, RAMP.coin[4]); k.px(44, 70 + o, RAMP.coin[1]);
  k.P(30, 49 + o, 20, 1, F[4]); k.P(29, 50 + o, 22, 2, F[3]); k.P(28, 52 + o, 24, 1, F[1]); k.P(29, 53 + o, 22, 1, Z[0]); for (let X = 32; X < 50; X += 5) k.P(X, 50 + o, 1, 2, F[1]);
  if (z) { ivy(k, 5, 41 + o + (z === 1 ? 2 : -20), 78 + o); potted(k, 24, 72 + o, RAMP.blossom); potted(k, 49, 72 + o, RAMP.coin); }
  // 디딤돌
  k.P(31, 81 + o, 18, 1, T[4]); k.P(31, 82 + o, 18, 1, T[2]); k.P(31, 83 + o, 18, 1, T[0]); k.px(40, 82 + o, T[1]);
}
// 문 곁 화분 — 둥근 나무 하나
function potted(k, X, Y, q) {
  const C = FARM.clay; k.ball(X + 3, Y, 3, 3, RAMP.leaf, 1, 4); k.px(X + 2, Y - 2, q[3]); k.px(X + 5, Y - 1, q[2]); k.px(X + 1, Y + 1, q[3]); k.px(X + 4, Y + 1, q[4]);
  k.P(X, Y + 4, 7, 1, C[4]); k.P(X, Y + 5, 7, 1, C[2]); k.P(X + 1, Y + 6, 5, 3, C[2]); k.P(X + 1, Y + 6, 1, 3, C[3]); k.P(X + 5, Y + 6, 1, 3, C[0]);
}
// 벽 모서리를 타고 오르는 덩굴 — 잎 세 장짜리 뭉치를 아래는 넓게, 위로 갈수록 성기게 얹는다
const IVY = [['.34.', '3321', '.21.'], ['.3..', '4321', '.211']];
function ivy(k, X, y0, y1) {
  const r = mulberry32(21), n = Math.round((y1 - y0) / 2.6);
  for (let i = 0; i <= n; i++) {
    const t = i / n, Y = Math.round(y1 - 2 - t * (y1 - y0)), wide = (1 - t) * 7 * (0.5 + r() * 0.5);
    if (i % 5 !== 3) k.dots(X - 2 + ((r() * 2) | 0), Y, IVY[i % 2], LEAFY);
    if (wide > 2) k.dots(X + Math.round(wide), Y + 1, IVY[(i + 1) % 2], LEAFY);
    if (i % 4 === 1) { const a = X + ((r() * 3) | 0); k.P(a, Y, 2, 2, RAMP.blossom[3]); k.px(a + 1, Y + 1, RAMP.blossom[1]); }
  }
}
// 위층(단계 2) — 벽 · 창 둘 · 문 위 발코니(아래층과는 들보 한 줄로 가른다)
function upstairs(k, Y, base) {
  const W = RAMP.wood, G = RAMP.glass, C = RAMP.cloth, T = RAMP.stone;
  wall(k, Y, base - Y);
  casement(k, 10, Y + 2, [RAMP.coin, RAMP.blossom, RAMP.apple, RAMP.coin]); casement(k, 62, Y + 2, [RAMP.apple, RAMP.violet, RAMP.coin, RAMP.blossom]);
  // 발코니 문 · 난간
  k.P(32, Y + 2, 16, 20, W[1]); k.P(32, Y + 2, 1, 20, W[3]); k.P(47, Y + 2, 1, 20, W[0]); k.P(34, Y + 4, 12, 16, G[2]); k.P(34, Y + 12, 12, 8, G[1]); k.P(39, Y + 3, 2, 18, W[2]); k.P(40, Y + 3, 1, 18, W[1]);
  k.P(35, Y + 4, 3, 1, G[4]); k.P(35, Y + 5, 2, 1, G[4]); k.P(43, Y + 5, 2, 1, G[4]); k.P(42, Y + 6, 2, 1, G[4]);
  k.P(27, Y + 12, 26, 1, C[4]); k.P(27, Y + 13, 26, 1, C[2]); for (let X = 27; X < 53; X += 4) { k.P(X, Y + 13, 2, 7, C[3]); k.P(X + 1, Y + 14, 1, 6, C[1]); }
  k.P(26, Y + 20, 28, 1, T[4]); k.P(26, Y + 21, 28, 2, T[2]); k.P(26, Y + 23, 28, 1, T[0]);
}
// 울타리 — m 은 이웃 이음 표지(1 왼쪽 · 2 오른쪽 · 4 위 · 8 아래)
function fenceCanvas(m) {
  const [c, x] = mk(...SIZE.fence); const k = kit(x); const F = RAMP.plank; const o = 4;
  const rail = (X, Y, left) => {
    k.P(X, Y, 7, 1, F[3]); k.P(X, Y + 1, 7, 1, F[1]);
    k.P(X + (left ? 1 : 3), Y, 2, 1, F[4]); k.px(X + (left ? 5 : 1), Y + 1, F[0]);
  };
  if (m & 1) { rail(0, 6 + o, true); rail(0, 11 + o, true); }
  if (m & 2) { rail(9, 6 + o, false); rail(9, 11 + o, false); }
  if (m & 4) { k.P(7, -1 + o, 2, 4, F[1]); k.P(7, -1 + o, 1, 4, F[2]); }
  if (m & 8) { k.P(7, 15 + o, 2, 3, F[1]); k.P(7, 15 + o, 1, 3, F[2]); }
  // 기둥 — 뾰족한 머리 · 나뭇결 · 못
  k.P(7, 0 + o, 2, 1, F[4]); k.P(6, 1 + o, 4, 1, F[3]); k.px(9, 1 + o, F[2]);
  k.P(6, 2 + o, 4, 14, F[2]); k.P(6, 2 + o, 1, 14, F[3]); k.D(8, 2 + o, 1, 14, F[1]); k.P(9, 2 + o, 1, 14, F[1]); k.P(6, 15 + o, 4, 1, F[1]);
  k.P(7, 4 + o, 1, 3, F[1]); k.px(8, 12 + o, F[0]); k.px(8, 11 + o, F[3]);
  if (m & 3) { k.px(7, 6 + o, PAL.gray04); k.px(7, 11 + o, PAL.gray04); }
  k.px(7, 0 + o, PAL.white);
  return rim(c);
}
export const fenceSprite = (m) => { let s = ART.fence.get(m); if (!s) { s = fenceCanvas(m); ART.fence.set(m, s); } return s; };
export const mailSprite = (col) => { let s = ART.mail.get(col); if (!s) { s = mailCanvas(col); ART.mail.set(col, s); } return s; };
// 흙 — 세 이랑을 양 끝까지 이어 그려, 나란한 칸이 한 줄 이랑으로 보인다. w 는 물 준 흙(더 짙고 물기가 반짝인다)
const FURROW = [0, 0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0];
const CLODS = [[2, 1], [9, 2], [13, 5], [4, 7], [11, 10], [6, 12], [1, 11]];
function soilCanvas(w) {
  const [c, x] = mk(16, 16), E = w ? FARM.mud : FARM.soil, px = (X, Y, col) => R(x, X, Y, 1, 1, col);
  for (let Y = 0; Y < 16; Y++) for (let X = 0; X < 16; X++) {
    px(X, Y, E[Y === 15 ? 0 : [3, 2, 2, 1, 0][(Y + FURROW[X]) % 5]]);
  }
  for (const [X, Y] of CLODS) { R(x, X, Y, 2, 1, E[3]); px(X, Y, E[w ? 3 : 4]); px(X + 1, Y + 1, E[1]); }
  if (w) for (const [X, Y] of [[5, 0], [11, 5], [3, 10]]) R(x, X, Y, 2, 1, E[4]);
  return c;
}

// ---- 아이콘(도구 · 감정) --------------------------------------------------------
function iconCanvas(kind) {
  const [c, x] = mk(18, 18); const { P, E } = pen(x);
  if (kind === 'hand') { P(4, 6, 8, 8, PAL.hand); P(4, 2, 2, 6, PAL.hand); P(6, 1, 2, 6, PAL.hand); P(8, 1, 2, 6, PAL.hand); P(10, 2, 2, 6, PAL.hand); P(12, 6, 2, 4, PAL.hand); P(4, 13, 8, 2, PAL.tan18); P(5, 14, 6, 2, PAL.green09); }
  else if (kind === 'hoe') { P(9, 2, 2, 13, PAL.brown36); P(10, 2, 1, 13, PAL.brown20); P(3, 1, 8, 3, PAL.blue17); P(3, 4, 3, 2, PAL.gray07); P(3, 1, 8, 1, PAL.blue28); }
  else if (kind === 'can') { P(3, 6, 9, 8, PAL.teal04); P(3, 6, 9, 2, PAL.teal05); P(12, 7, 3, 2, PAL.teal03); P(14, 4, 2, 3, PAL.teal03); P(5, 3, 5, 3, PAL.teal03); P(6, 4, 3, 1, PAL.teal04); P(3, 13, 9, 1, PAL.teal01); }
  else if (kind.startsWith('seed')) {
    const ci = +kind[4]; const bag = [PAL.cream09, PAL.red15, PAL.cream04][ci];
    P(3, 4, 10, 11, bag); P(4, 2, 8, 3, shade(bag, -0.12)); P(3, 14, 10, 1, shade(bag, -0.2));
    if (ci === 0) { E(8, 10, 2, 2, PAL.white); P(7, 6, 2, 3, PAL.green11); }
    if (ci === 1) { P(6, 8, 4, 4, PAL.red07); P(7, 7, 2, 1, PAL.green11); }
    if (ci === 2) { E(8, 9, 3, 3, PAL.gold); P(7, 8, 2, 2, PAL.brown10); }
  }
  else if (kind === 'heart') { P(3, 4, 4, 5, PAL.pink02); P(9, 4, 4, 5, PAL.pink02); P(4, 3, 2, 1, PAL.pink02); P(10, 3, 2, 1, PAL.pink02); P(3, 8, 10, 2, PAL.pink02); P(4, 10, 8, 2, PAL.pink02); P(6, 12, 4, 1, PAL.pink02); P(7, 13, 2, 1, PAL.pink02); P(4, 4, 2, 2, PAL.pink07); }
  else if (kind === 'note') { P(5, 11, 4, 3, PAL.blue05); P(8, 3, 2, 10, PAL.blue05); P(8, 3, 5, 2, PAL.blue05); P(12, 3, 1, 4, PAL.blue05); P(6, 11, 1, 1, PAL.blue15); }
  else if (kind === 'wow') { P(7, 2, 3, 8, PAL.brown40); P(7, 12, 3, 3, PAL.brown40); P(8, 2, 1, 6, PAL.yellow07); }
  else if (kind === 'what') { P(5, 3, 6, 2, PAL.teal02); P(10, 4, 2, 4, PAL.teal02); P(7, 8, 3, 2, PAL.teal02); P(7, 12, 3, 3, PAL.teal02); P(4, 4, 2, 2, PAL.teal02); }
  else if (kind === 'wave') { P(5, 6, 7, 7, PAL.hand); P(5, 2, 2, 6, PAL.hand); P(7, 1, 2, 6, PAL.hand); P(9, 2, 2, 5, PAL.hand); P(11, 4, 2, 4, PAL.hand); P(2, 7, 3, 2, PAL.hand); P(13, 1, 1, 3, PAL.gold); P(14, 5, 2, 1, PAL.gold); }
  else if (kind === 'zzz') { P(3, 9, 6, 1, PAL.blue14); P(7, 10, 1, 1, PAL.blue14); P(6, 11, 1, 1, PAL.blue14); P(5, 12, 1, 1, PAL.blue14); P(4, 13, 1, 1, PAL.blue14); P(3, 14, 6, 1, PAL.blue14); P(9, 3, 5, 1, PAL.blue16); P(12, 4, 1, 1, PAL.blue16); P(11, 5, 1, 1, PAL.blue16); P(10, 6, 1, 1, PAL.blue16); P(9, 7, 5, 1, PAL.blue16); }
  else if (kind === 'mail') { P(3, 3, 12, 8, PAL.cream04); P(3, 10, 12, 1, PAL.tan18); for (let i = 0; i < 4; i++) { P(3 + i, 3 + i, 2, 1, PAL.brown36); P(13 - i, 3 + i, 2, 1, PAL.brown36); } P(8, 6, 2, 2, PAL.tomato); }
  return outline(c);
}
export const EMOTES = [{ k: 'wave', n: '손 흔들기' }, { k: 'heart', n: '좋아요' }, { k: 'note', n: '흥얼흥얼' }, { k: 'wow', n: '놀람' }, { k: 'what', n: '궁금' }];
export function buildArt() {
  ART.tree = [0, 8].flatMap((low) => [0, 1, 2].map((v) => treeCanvas(v, low))); // 뒤의 셋은 잎을 낮춘 꼴
  ART.bush = bushCanvas(); ART.rock = rockCanvas(); ART.lamp = lampCanvas(); ART.fountain = fountainCanvas();
  ART.shop = shopCanvas(); ART.board = boardCanvas(); ART.bench = benchCanvas(); ART.bin = binCanvas(); ART.house = houseSprite(0);
  ART.bed = bedCanvas(); ART.table = tableCanvas(); ART.stool = stoolCanvas(); ART.swing = swingCanvas(); ART.swingSeat = swingSeatCanvas(); ART.sign = signCanvas();
  ART.soil = [soilCanvas(false), soilCanvas(true)];
  for (let ci = 0; ci < 3; ci++) { ART.crop[ci] = []; for (let s = 0; s <= [3, 4, 5][ci]; s++) ART.crop[ci][s] = cropCanvas(ci, s); }
  ['hand', 'hoe', 'can', 'seed0', 'seed1', 'seed2'].forEach((k) => (ART.icon[k] = iconCanvas(k)));
  [...EMOTES.map((e) => e.k), 'zzz', 'mail'].forEach((k) => (ART.emo[k] = iconCanvas(k)));
}
