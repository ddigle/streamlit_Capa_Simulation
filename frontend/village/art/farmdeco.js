// Purpose: 텃밭마을 농장 꾸밈 그림 — 칸 꾸밈(길 · 데크 · 꽃밭 · 울타리 · 돌담 · 생울타리)의 이웃 이음 열여섯 꼴과 농장 물건 열둘을 그려 캐시하고(처음부터 있던 등 · 덤불은 장면 그림 그대로), 놓을 자리 · 바닥 그림자 · 밤 빛 자리를 낸다.
import { FARM, PAL, RAMP } from '../palette.js';
import { clamp, mulberry32 } from '../base.js';
import { chk, kit, mirror, mk, rim } from './kit.js';
import { ART } from '../state.js';
import { SIZE } from './objects.js';
import { FDECO_BY, FTILE_BY } from '../rules/decor.js';

// 글자 도트판 — 범례가 색을 바로 준다(사다리는 digits 로 0 ~ 4 를 한 번에). flip 이면 좌우로 뒤집어 찍는다
function stamp(k, X, Y, rows, leg, flip = 0) {
  rows.forEach((row, j) => { const n = row.length; for (let i = 0; i < n; i++) { const c = row[flip ? n - 1 - i : i]; if (c !== '.') k.px(X + i, Y + j, leg[c]); } });
}
const digits = (r, more) => ({ 0: r[0], 1: r[1], 2: r[2], 3: r[3], 4: r[4], ...more });

// ---- 칸 꾸밈 ---------------------------------------------------------------
// m 은 같은 종류 이웃 이음(왼쪽 1 · 오른쪽 2 · 위 4 · 아래 8 — rules/decor.js joinMask), v 는 칸마다 조금 다른 무늬(0 ~ 3 — tileVar).
// 밟는 칸은 칸과 꼭 같은 16×16 이고 테두리 줄 없이 빈 점에 풀이 비친다(땅 위에 바로 굽는다). 막는 칸은 양옆 · 위아래 한 점 여백이 있는 상자로 서고,
// 이어지는 쪽은 여백까지 무늬를 채워 이음에 테두리 줄이 서지 않는다. q 는 네 칸이 모두 찬 모서리(왼위 1 · 오른위 2 · 왼아래 4 · 오른아래 8 — rules/decor.js nookMask) — 담을 두 줄로 놓으면 윗면이 가운데까지 찬다
const FLAT = 16, STAND = Object.freeze({ w: 18, h: 24, up: 6 });
const isFlat = (id) => !FTILE_BY[id].solid;
export const tileVar = (x, y) => (Math.imul(x * 7 + y * 13 + 5, 2654435761) >>> 28) & 3;
// 칸 (x, y) 에 놓는 왼쪽 위 점. 서는 칸은 그리는 차례 sy 와 바닥 그림자 sh([가운데 x, y, 반지름 rx, ry])가 함께 온다
export function tileSpot(id, x, y) {
  if (isFlat(id)) return { x: x * 16, y: y * 16 };
  return { x: x * 16 - 1, y: y * 16 + 17 - STAND.h, sy: y * 16 + 12, sh: [x * 16 + 8, y * 16 + 14, id === 'fence' ? 4 : 7, 1] };
}
const TILES = new Map();
export function tileSprite(id, m, v = 0, q = 0) {
  const key = id + '.' + m + '.' + v + (q ? '.' + q : ''); let s = TILES.get(key); if (s) return s;
  const flat = isFlat(id), [c, x] = flat ? mk(FLAT, FLAT) : mk(STAND.w, STAND.h);
  PAINT[id](flat ? flatPen(x) : kit(x), m, v, q); if (!flat) rim(c);
  TILES.set(key, c); return c;
}
const flatPen = (x) => { const P = (X, Y, w, h, col) => { x.fillStyle = col; x.fillRect(X, Y, w, h); }; return { P, px: (X, Y, col) => P(X, Y, 1, 1, col) }; };

// 열린 변에서 풀이 들쭉날쭉 넘어오는 깊이 — 칸마다 같은 물결이라 이웃 칸과 끊기지 않는다
const WAVE = [1, 1, 2, 2, 1, 1, 2, 3, 2, 1, 1, 2, 2, 1, 2, 2];
// 칸 안 점 (X, Y) 가 열린 변에서 얼마나 안쪽인가 — 음수면 풀. far 는 가장 가까운 변이 위 · 왼쪽인가(그늘이 지는 쪽)
function inset(m, X, Y, cut = 4) {
  let e = 99, far = false; const take = (d, up) => { if (d < e) { e = d; far = up; } };
  if (!(m & 1)) take(X - WAVE[Y], true); if (!(m & 2)) take(15 - X - WAVE[(Y + 5) & 15], false);
  if (!(m & 4)) take(Y - WAVE[(X + 9) & 15], true); if (!(m & 8)) take(15 - Y - WAVE[(X + 3) & 15], false);
  for (const [a, b, u, w] of [[1, 4, X, Y], [2, 4, 15 - X, Y], [1, 8, X, 15 - Y], [2, 8, 15 - X, 15 - Y]]) if (!(m & a) && !(m & b)) take(u + w - cut - 1, b === 4);
  return [e, far];
}
const each = (fn) => { for (let Y = 0; Y < 16; Y++) for (let X = 0; X < 16; X++) fn(X, Y); };
// 흙길 — 다져진 흙에 바큇자국 같은 밝은 결 · 잔돌
function dirtTile(k, m, v) {
  const D = RAMP.dirt, r = mulberry32(v * 97 + 5);
  each((X, Y) => { const [e, far] = inset(m, X, Y); if (e >= 0) k.px(X, Y, e < 1 ? D[far ? 0 : 3] : e < 2 && chk(X, Y) ? D[far ? 1 : 3] : D[2]); });
  for (let i = 0; i < 5; i++) { const X = 3 + ((r() * 9) | 0), Y = 3 + ((r() * 10) | 0); k.P(X, Y, 2 + (i & 1), 1, D[i & 1 ? 1 : 3]); }
  const a = 4 + ((r() * 6) | 0), b = 5 + ((r() * 5) | 0);
  if (v & 1) { k.P(a, b, 3, 2, RAMP.rock[2]); k.P(a, b, 2, 1, RAMP.rock[4]); k.P(a + 1, b + 2, 2, 1, D[0]); } else { k.P(a, b, 1, 1, RAMP.rock[3]); k.P(a + 4, b + 2, 2, 1, RAMP.rock[3]); k.P(a + 4, b + 3, 2, 1, D[0]); }
}
// 돌길 — 칸마다 되풀이되는 조각돌 일곱을 잔디 낀 이음으로 가른다. 열린 변에서는 돌 끝이 풀에 묻힌다
const STONES = [[2, 2], [8, 1], [13, 4], [4, 7], [10, 8], [1, 12], [7, 13], [14, 12]];
const stoneAt = (X, Y) => {
  let a = 99, b = 99, id = 0;
  STONES.forEach(([p, q], i) => { const dx = Math.min(Math.abs(X - p), 16 - Math.abs(X - p)), dy = Math.min(Math.abs(Y - q), 16 - Math.abs(Y - q)), d = Math.hypot(dx, dy * 1.15); if (d < a) { b = a; a = d; id = i; } else if (d < b) b = d; });
  return b - a < 1.1 ? -1 : id;
};
function stoneTile(k, m, v) {
  const T = RAMP.stone, on = (X, Y) => { const i = stoneAt((X + 16) & 15, (Y + 16) & 15); return i >= 0 && (X < 0 || Y < 0 || X > 15 || Y > 15 || inset(m, X, Y)[0] >= 0) ? i : -1; };
  each((X, Y) => {
    const [e] = inset(m, X, Y), i = on(X, Y); if (e < -1) return;
    if (i < 0) { if (e >= 0) k.px(X, Y, (X * 5 + Y * 3) % 7 < 2 ? RAMP.leaf[1] : RAMP.leaf[2]); return; }
    const tone = (i * 5 + v * 3) % 4 === 0 ? 2 : 3, hi = on(X, Y - 1) !== i || on(X - 1, Y) !== i, lo = on(X, Y + 1) !== i || on(X + 1, Y) !== i;
    k.px(X, Y, T[clamp(hi && !lo ? tone + 1 : lo && !hi ? tone - 1 : tone, 0, 4)]);
  });
  const r = mulberry32(v * 31 + 9); for (let i = 0; i < 3; i++) { const X = 3 + ((r() * 10) | 0), Y = 3 + ((r() * 10) | 0), s = on(X, Y); if (s >= 0 && on(X + 1, Y) === s) k.P(X, Y, 2, 1, T[i ? 2 : 4]); }
}
// 나무 데크 — 가로 널 넷. 아래가 열리면 앞면 두께와 받침이 보인다
function deckTile(k, m, v) {
  const W = RAMP.plank, B = RAMP.bark, L = !(m & 1), Rt = !(m & 2), low = !(m & 8), end = low ? 13 : 16;
  for (let n = 0; n < 4; n++) {
    const Y = n * 4, h = Math.min(4, end - Y), t = (n * 3 + v) % 4 === 1 ? 1 : 2; if (h <= 0) continue;
    k.P(0, Y, 16, h, W[t]); k.P(0, Y, 16, 1, W[t + 1]); if (Y + 3 < end) k.P(0, Y + 3, 16, 1, W[0]);
    const cut = [4, 12, 8, 1][(n + v * 2) % 4]; k.P(cut, Y, 1, Math.min(3, h), W[0]); k.px(cut + 1, Y, W[4]); k.px((cut + 2) & 15, Y + 1, W[0]);
    const knot = (cut + 5) & 15; k.P(knot > 11 ? 5 : knot, Y + 2, 4, 1, W[t - 1]);
  }
  if (!(m & 4)) { k.P(0, 0, 16, 1, W[4]); k.P(0, 1, 16, 1, W[3]); }
  if (low) { k.P(0, 12, 16, 1, W[3]); k.P(0, 13, 16, 2, B[2]); k.P(0, 13, 16, 1, B[1]); k.P(0, 15, 16, 1, B[0]); for (const X of [3, 11]) { k.P(X, 13, 2, 3, B[0]); k.px(X, 13, B[2]); } }
  if (L) { k.P(0, 0, 1, 16, W[0]); k.P(1, 0, 1, end, W[4]); } if (Rt) { k.P(15, 0, 1, 16, W[0]); k.P(14, 0, 1, end, W[1]); }
}
// 꽃밭 — 짙은 잎 무더기에 어긋나게 핀 꽃. 색마다 꽃 꼴이 다르다(분홍 겹꽃 · 노랑 들국화 · 보라 이삭꽃). 열린 변에서 잘릴 꽃은 안쪽으로 비켜 핀다
const LEAFTEX = ['.+..-.+-', '+++-.++.', '.+-..+--', '-..+.-..', '.-+++-.+', '+.-+-..+', '++-..+.-', '+-.-+++-'];
const FLOWER = {
  bloom_pink: { r: RAMP.blossom, rows: ['.34.', '34y3', '2y32', '.21.'] },
  bloom_yellow: { r: RAMP.coin, rows: ['.43.', '4yo3', '3oo2', '.21.'] },
  bloom_violet: { r: RAMP.violet, rows: ['.4.', '332', '221', '121', '.0.'] },
};
const PLOT = [[[1, 1], [6, 2], [11, 0], [3, 6], [9, 7], [0, 11], [6, 11], [12, 10]], [[2, 0], [7, 1], [12, 2], [0, 6], [5, 6], [11, 6], [2, 11], [8, 11]], [[0, 2], [5, 0], [10, 2], [2, 7], [8, 6], [12, 8], [4, 12], [9, 11]], [[3, 1], [8, 0], [12, 3], [1, 5], [6, 6], [10, 8], [1, 11], [6, 12]]];
const NUDGE = [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, -1], [2, 0], [-2, 0], [0, 2], [0, -2]];
function bloomTile(id) {
  const { r, rows } = FLOWER[id], leg = digits(r, { y: RAMP.citrus[id === 'bloom_yellow' ? 2 : 3], o: RAMP.citrus[id === 'bloom_yellow' ? 0 : 1] }), w = rows[0].length;
  return (k, m, v) => {
    const L = RAMP.leaf, at = [], inside = (X, Y) => X >= 0 && Y >= 0 && X < 16 && Y < 16 && inset(m, X, Y, 3)[0] >= 0;
    each((X, Y) => { const [e, far] = inset(m, X, Y, 3), q = LEAFTEX[(Y + v * 3) & 7][(X + v) & 7]; if (e >= 0) k.px(X, Y, e < 1 ? L[far ? 2 : 0] : L[q === '+' ? 2 : q === '-' ? 0 : 1]); });
    for (const [a, b] of PLOT[v]) for (const [dx, dy] of NUDGE) {
      const X = a + dx, Y = b + dy;
      if (!rows.every((row, j) => [...row].every((c, i) => c === '.' || inside(X + i, Y + j))) || at.some(([p, q]) => Math.abs(p - X) <= w - 1 && Math.abs(q - Y) < rows.length)) continue;
      at.push([X, Y]); if (inside(X + 1, Y + rows.length)) k.P(X, Y + rows.length, w - 1, 1, L[0]); stamp(k, X, Y, rows, leg); break;
    }
  };
}

// 서는 칸 — 세로는 칸 안 줄 ty(−7 ~ 16)로 생각한다(그림 줄 = ty + STAND.up). 이음 꼴은 가로 몸(왼 · 오른팔)과 세로 몸(위 · 아래팔)을 합친 것
const U = STAND.up;
// 나무 울타리 — 흰 칠한 뾰족 널. 끝 · 모퉁이 · 갈림에만 둥근 머리 기둥이 서고, 세로로 뻗으면 널 끝이 가로와 같은 네 점 간격으로 앞뒤로 겹쳐 보인다(칸이 바뀌어도 고르다)
function picket(k, X, base, h, w = 3) {
  const Z = RAMP.plaster; k.P(X, base - h + 1, w, h, Z[3]); k.P(X, base - h + 1, 1, h, Z[4]); k.P(X + w - 1, base - h + 1, 1, h, Z[2]); k.P(X, base - 1, w, 2, Z[1]);
  k.P(X + 1, base - h, w - 2, 1, Z[4]);
}
function deep(k, y0, y1) { // 세로 줄 — 네 점마다 널 하나: 뾰족한 끝 두 줄과 몸 두 줄. 끝의 양옆으로 뒤 널에 진 그늘이 보인다
  const Z = RAMP.plaster;
  for (let y = y0; y <= y1; y++) {
    const j = (y + 12) & 3; if (j < 2) { k.P(5, y, 5, 1, RAMP.bark[2]); k.P(7 - j, y, 1 + j * 2, 1, Z[4 - j]); continue; }
    k.P(5, y, 5, 1, Z[j === 3 ? 2 : 3]); k.px(5, y, Z[4]); k.px(8, y, Z[2]); k.px(9, y, Z[1]);
  }
}
function fenceTile(k, m) {
  const Z = RAMP.plaster, base = 13 + U, rail = (X, w) => { for (const Y of [base - 9, base - 4]) { k.P(X, Y, w, 1, Z[3]); k.P(X, Y + 1, w, 1, Z[1]); } };
  if (m === 12) { deep(k, -1, 22); return; }
  if (m & 4) deep(k, -1, 3);
  if (m & 8) deep(k, base + 1, 22);
  if (m === 3) { rail(-1, 18); for (const X of [0, 4, 8, 12]) picket(k, X, base, 11); return; }
  if (m & 1) { rail(-1, 8); picket(k, 0, base, 11); } if (m & 2) { rail(9, 8); picket(k, 12, base, 11); }
  // 기둥 — 둥근 머리
  k.P(5, base - 12, 5, 13, Z[3]); k.P(5, base - 12, 1, 13, Z[4]); k.P(9, base - 12, 1, 13, Z[1]); k.P(8, base - 12, 1, 13, Z[2]); k.P(5, base - 1, 5, 2, Z[1]); k.P(5, base, 5, 1, Z[0]);
  k.P(4, base - 13, 7, 1, Z[1]); k.P(4, base - 14, 7, 1, Z[4]); k.P(5, base - 16, 5, 2, Z[3]); k.px(6, base - 16, Z[4]); k.px(9, base - 15, Z[1]); k.P(5, base - 11, 5, 1, Z[1]);
}
// 두께가 있는 담의 꼴 — 윗면(top)과 앞면(front). 돌담 · 생울타리가 함께 쓴다. face(ty, 옆 몸이 비었나)
function thick(m, t0, t1, b1, x0, x1, q) {
  const nook = (X, t) => (t > t1 ? (X < x0 && q & 4) || (X > x1 && q & 8) : t < t0 && ((X < x0 && q & 1) || (X > x1 && q & 2)));
  const top = (X, t) => nook(X, t) || (t >= t0 && t <= t1 && X >= (m & 1 ? -1 : x0) && X <= (m & 2 ? 16 : x1)) || (X >= x0 && X <= x1 && ((m & 4 && t < t0) || (m & 8 && t > t1)));
  const front = (X, t) => t > t1 && t <= b1 && X >= (m & 1 ? -1 : x0) && X <= (m & 2 ? 16 : x1) && !top(X, t);
  return { top, front };
}
const eachStand = (fn) => { for (let t = -1 - U; t <= STAND.h - 2 - U; t++) for (let X = -1; X <= 16; X++) fn(X, t); };
// 돌담 — 윗면은 넓적한 갓돌, 앞면은 두 줄로 어긋난 돌. 틈에 이끼
function wallTile(k, m, v, q4) {
  const T = RAMP.stone, K = RAMP.rock, { top, front } = thick(m, -3, 2, 13, 3, 12, q4);
  eachStand((X, t) => {
    const x = (X + 16) & 15, put = (col) => k.px(X, t + U, col);
    if (top(X, t)) {
      const edge = !top(X - 1, t) || !top(X, t - 1), dark = !top(X + 1, t) || (!top(X, t + 1) && !(m & 8 && X >= 3 && X <= 12)), across = t >= -3 && t <= 2;
      const wide = q4 && !across && x === ((t + 29) & 8 ? 3 : 11), seam = wide || (across && (X < 3 || X > 12 || !(m & 12)) ? x === 7 || x === 15 : (t + 32) % 8 === 3);
      put(edge ? T[4] : seam ? T[1] : dark ? T[2] : T[3]);
    } else if (front(X, t)) {
      const row = t < 8 ? 0 : 1, y = t - (row ? 8 : 3), q = (x + (row ? 5 : 0)) % 8;
      put(t === 3 ? T[0] : y === 4 || q === 7 || t === 13 ? K[0] : y === 0 || q === 0 ? K[3] : (X * 3 + row * 5) % 11 === 4 ? K[1] : K[2]);
    }
  });
  const L = RAMP.leaf, moss = [[4, 4], [9, 9], [6, 12], [10, 3]][v];
  if (front(moss[0], moss[1])) { k.P(moss[0], moss[1] + U, 3, 1, L[2]); k.px(moss[0], moss[1] + U, L[3]); k.P(moss[0] + 1, moss[1] + 1 + U, 1, 1, L[1]); }
  if (v === 2 && top(5, 0)) { k.P(5, U, 2, 1, L[3]); k.px(6, U + 1, L[2]); }
}
// 생울타리 — 네모로 다듬은 잎 덩어리. 8점마다 되풀이되는 잎결이라 이음이 안 보이고, 칸마다 꽃이 조금 다르게 핀다
function hedgeTile(k, m, v, q4) {
  const L = RAMP.leaf, { top, front } = thick(m, -5, 3, 13, 1, 14, q4);
  eachStand((X, t) => {
    const up = top(X, t), face = front(X, t); if (!up && !face) return;
    const any = (a, b) => top(a, b) || front(a, b);
    if (!any(X - 1, t) && !any(X, t - 1)) return; if (!any(X + 1, t) && !any(X, t - 1)) return; if (face && t === 13 && (!any(X - 1, t) || !any(X + 1, t))) return; // 둥근 모서리
    const tex = LEAFTEX[(t + 32) & 7][(X + 16) & 7], bump = tex === '+' ? 1 : tex === '-' ? -1 : 0;
    let base = up ? 3 : t < 7 ? 2 : 1; if (up && !top(X, t - 1)) base = 4; else if (!any(X - 1, t)) base += 1; else if (!any(X + 1, t)) base -= 1; if (face && t >= 12) base = 0;
    k.px(X, t + U, L[clamp(base + (base === 4 && bump > 0 ? 0 : bump), 0, 4)]);
  });
  const q = [RAMP.blossom, RAMP.cloth][v & 1];
  for (const [X, t] of [[[5, -2], [10, 6], [3, 8]], [[9, -3], [4, 5], [11, 9]], [[6, 0], [11, 5]], [[4, -1], [10, 1], [6, 9]]][v]) if (top(X, t) || front(X, t)) { k.P(X, t + U, 2, 2, q[2]); k.px(X, t + U, PAL.white); k.px(X + 1, t + 1 + U, RAMP.blossom[v & 1 ? 2 : 1]); }
}
const PAINT = { dirt: dirtTile, stone: stoneTile, deck: deckTile, bloom_pink: bloomTile('bloom_pink'), bloom_yellow: bloomTile('bloom_yellow'), bloom_violet: bloomTile('bloom_violet'), fence: fenceTile, wall: wallTile, hedge: hedgeTile };

// ---- 농장 물건 ---------------------------------------------------------------
// 상자는 가구와 같은 셈(폭 w × 16 + 2, 높이 h × 16 + up + 2)에 양옆으로 SIDE 만큼 더 넓다(차양 · 팔이 칸 밖으로 나온다 — 막힌 칸 · 발 자리는 표 그대로).
// 좌우 돌리기(r = 1)는 다 그린 그림을 뒤집지 않고, 한쪽에만 있는 것(새 · 등 · 손잡이 · 버섯 …)의 자리만 옮긴다 — 빛은 돌려도 왼쪽 위에서 온다.
// f 는 장 번호 — 정원 등은 1 이 꺼진 그림(빛 상한을 넘은 등), 풍차는 날개가 도는 0 ~ 2
const SIDE = Object.freeze({ scarecrow: 3, parasol: 8, woodpile: 1, haybale: 1, signpost: 1, garden_chair: 3, swing: 4 });
export const DECO_FRAMES = Object.freeze({ lantern: 2, windmill: 3 });
const sideOf = (id) => SIDE[id] || 0;
const SHADE = { lantern: 4, birdhouse: 4, planter: 5, parasol: 9, signpost: 4, scarecrow: 5, garden_chair: 7 };
// 놓인 물건 it({ t, x, y, r })의 그림 왼쪽 위 점 · 그리는 차례 · 바닥 그림자
export function decoSpot(it) {
  const f = FDECO_BY[it.t], foot = (it.y + f.h) * 16, at = BORN[it.t];
  if (at) { const [, dx, dy] = at; return { x: it.x * 16 + dx, y: foot + 1 - SIZE[at[0]][1], sy: foot - 2 - dy, sh: [it.x * 16 + 8, foot - 2, at[3], 2] }; }
  return { x: it.x * 16 - 1 - sideOf(it.t), y: foot - f.h * 16 - f.up - 1, sy: foot - 2, sh: [it.x * 16 + f.w * 8, foot - 2, SHADE[it.t] || f.w * 8 - 1, 2] };
}
// 밤 빛 [가로, 세로, 반지름] — 켠 정원 등의 유리 가운데. 빛이 없는 물건은 null. 농장 등은 장면의 등과 같은 자리 · 반지름이다(돌리면 유리를 따라 한 점)
const LANTERN = [10, 10];
export function decoLight(it) {
  if (!FDECO_BY[it.t].light) return null;
  if (it.t === 'farm_lamp') return [it.x * 16 + (it.r ? 7 : 8), it.y * 16 - 9, 40];
  return [it.x * 16 + (it.r ? 15 - LANTERN[0] : LANTERN[0]), (it.y + 1) * 16 - 16 - FDECO_BY[it.t].up + LANTERN[1], 42];
}
// 처음부터 서 있던 것(표의 start) — 장면의 등 · 덤불 그림(ART.lamp · ART.bush) 그대로를 장면과 같은 자리에 세운다. [그림, 칸 왼쪽에서 x, sy 를 발 줄
// 위로 더 올림, 그림자 반지름]. 꺼진 그림이 따로 없어 장 번호(f)는 안 본다
const BORN = Object.freeze({ farm_lamp: ['lamp', 2, 0, 5], farm_bush: ['bush', -3, 1, 9] });
const DECOS = new Map();
// 캐시에 든 칸 꾸밈 · 물건 그림 수 — 미리 굽기(feats/deco_farm.js)가 한 번에 구운 장을 세고, 시험이 들어서는 프레임에 구운 장을 센다
export const decoBaked = () => TILES.size + DECOS.size;
export function decoSprite(id, r = 0, f = 0) {
  const s = r ? 1 : 0, born = BORN[id], key = id + s + (born ? 0 : f); let c = DECOS.get(key); if (c) return c;
  if (born) { const base = ART[born[0]]; if (!base) throw new Error('장면 그림을 아직 안 구웠다 ' + id); DECOS.set(key, (c = s ? mirror(base) : base)); return c; }
  const o = FDECO_BY[id], W = o.w * 16 + sideOf(id) * 2, H = o.h * 16 + o.up, [cv, x] = mk(W + 2, H + 2);
  THING[id](kit(x), s, f, W, H); DECOS.set(key, (c = rim(cv))); return c;
}
// 짚 몇 가닥
const straw = (k, list) => { const S = FARM.hay; for (const [X, Y, w, c] of list) k.P(X, Y, w, 1, S[c]); };
const BIRD = ['..33.', '.3e3o', '3332.', '1221.', '.1.1.'];
const THING = {
  // 허수아비 — 밀짚모자에 해바라기 한 송이, 단추 눈 · 꿰맨 입, 체크 셔츠. 팔에 작은 새
  scarecrow(k, s) {
    const S = FARM.hay, B = RAMP.bark, N = RAMP.dirt, Q = RAMP.berry, A = RAMP.apple;
    k.P(10, 22, 2, 9, B[2]); k.P(10, 22, 1, 9, B[3]); k.P(11, 24, 1, 7, B[1]); k.P(1, 17, 20, 1, B[2]);
    // 셔츠 — 몸통과 벌린 소매, 체크 줄
    const shirt = (X, Y, w, h) => { for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const a = X + i, b = Y + j, line = a % 4 === 1 || b % 4 === 0; k.px(a, b, Q[clamp((line ? 1 : 2) + (i === 0 || j === 0 ? 1 : 0) - (i === w - 1 || j === h - 1 ? 1 : 0), 0, 4)]); } };
    shirt(3, 15, 5, 4); shirt(14, 15, 5, 4); shirt(6, 14, 10, 10);
    straw(k, [[0, 16, 3, 3], [1, 17, 2, 2], [0, 18, 3, 1], [1, 19, 1, 2], [19, 16, 3, 3], [19, 17, 2, 1], [19, 18, 3, 2], [20, 19, 1, 1], [7, 24, 2, 3], [6, 25, 1, 2], [9, 25, 1, 3], [13, 24, 2, 2], [12, 25, 1, 1], [15, 25, 1, 2], [7, 14, 8, 3], [8, 15, 2, 2], [12, 15, 1, 2]]);
    k.P(s ? 7 : 12, 19, 3, 3, A[2]); k.px(s ? 7 : 12, 19, A[3]); k.P(s ? 7 : 12, 21, 3, 1, A[1]); k.px(10, 17, RAMP.coin[2]); k.px(10, 20, RAMP.coin[2]);
    // 얼굴
    k.ball(10, 9, 5, 4, N, 2, 4, 3.4); k.P(8, 9, 1, 2, RAMP.iron[0]); k.P(12, 9, 1, 2, RAMP.iron[0]); 
    k.P(7, 11, 1, 1, RAMP.blossom[2]); k.P(13, 11, 1, 1, RAMP.blossom[2]); for (const [X, Y] of [[9, 11], [10, 12], [11, 11]]) k.px(X, Y, B[0]);
    // 모자
    k.P(7, 1, 7, 4, S[2]); k.P(8, 0, 5, 1, S[3]); k.P(7, 1, 2, 3, S[3]); k.P(12, 1, 2, 4, S[1]); k.px(9, 1, S[4]); k.P(7, 4, 7, 1, A[2]); k.P(12, 4, 2, 1, A[1]);
    k.P(3, 5, 15, 1, S[3]); k.P(2, 6, 17, 1, S[2]); k.P(3, 7, 15, 1, S[0]); k.P(3, 5, 4, 1, S[4]); k.px(16, 6, S[1]); k.px(5, 6, S[1]); k.px(9, 6, S[3]); k.px(13, 6, S[1]);
    k.dots(s ? 7 : 12, 2, ['.b.', 'bob', '.b.'], { b: 'coin.3', o: 'bark.1' });
    stamp(k, s ? 0 : 17, 12, BIRD, digits(RAMP.glass, { 3: PAL.blue11, 2: PAL.blue07, 1: PAL.blue05, e: RAMP.iron[0], o: RAMP.citrus[1] }), s);
  },
  // 새집 — 박하색 지붕에 작은 하트, 둥근 구멍 밑 횃대에 노란 새
  birdhouse(k, s) {
    const M = FARM.mint, Z = RAMP.plaster, B = RAMP.bark, L = RAMP.leaf;
    k.P(7, 19, 2, 12, B[2]); k.P(7, 19, 1, 12, B[3]); k.P(8, 19, 1, 12, B[1]); k.P(6, 19, 4, 1, B[0]);
    k.box(3, 8, 10, 11, Z, 2); for (const Y of [11, 15]) k.P(4, Y, 8, 1, Z[1]); k.P(12, 8, 1, 11, Z[0]); k.P(3, 18, 10, 1, B[2]); k.P(2, 19, 12, 1, B[1]);
    for (let j = 0; j < 8; j++) { const n = j + 1; k.P(8 - n, 1 + j, n, 1, M[j % 3 === 2 ? 2 : 3]); k.P(8, 1 + j, n, 1, M[j % 3 === 2 ? 1 : 2]); k.px(8 - n, 1 + j, M[4]); k.px(7 + n, 1 + j, M[0]); }
    k.P(0, 9, 16, 1, M[0]); k.P(0, 8, 5, 1, M[4]); k.P(7, 0, 2, 1, M[4]);
    k.dots(6, 4, ['a..a', 'aaaa', '.aa.'], { a: 'plaster.4' });
    k.dots(6, 11, ['.bb.', 'baaa', 'baaa', '.aac'], { a: 'bark.0', b: 'bark.1', c: 'plaster.4' }); k.P(6, 16, 4, 1, B[3]); k.px(6, 16, RAMP.wood[4]); k.P(6, 17, 4, 1, Z[0]);
    stamp(k, s ? 1 : 10, 13, BIRD, digits(RAMP.coin, { e: RAMP.iron[0], o: RAMP.citrus[1] }), s);
    for (const [X, Y, c] of [[6, 22, 2], [5, 23, 3], [8, 25, 3], [9, 26, 1], [6, 28, 3], [5, 29, 1], [4, 30, 2], [10, 29, 2], [10, 30, 1], [5, 30, 2], [9, 30, 3]]) k.P(X, Y, 2, 1, L[c]); k.px(6, 23, RAMP.blossom[2]); k.px(9, 25, RAMP.blossom[3]);
  },
  // 정원 등 — 굽은 쇠막대에 매달린 등. f 1 은 꺼진 그림
  lantern(k, s, f) {
    const I = RAMP.iron, G = f ? [I[1], I[2], RAMP.glass[0], I[3], I[4]] : RAMP.glow, T = RAMP.stone, L = RAMP.leaf, at = (X, w = 1) => (s ? 16 - X - w : X), P = (X, Y, w, h, c) => k.P(at(X, w), Y, w, h, c);
    P(3, 4, 2, 23, I[2]); k.P(at(3, 2), 4, 1, 23, I[3]); k.P(at(3, 2) + 1, 6, 1, 21, I[1]);
    P(4, 2, 2, 2, I[2]); P(5, 1, 5, 1, I[3]); P(5, 2, 5, 1, I[1]); P(9, 2, 2, 2, I[2]); P(1, 12, 2, 1, I[3]); P(2, 11, 1, 1, I[3]); P(2, 13, 2, 1, I[1]);
    // 등 — 유리 가운데가 LANTERN
    P(9, 4, 2, 1, I[3]); const X = at(7, 7);
    k.P(X + 2, 5, 3, 1, I[3]); k.P(X + 1, 6, 5, 1, I[2]); k.P(X, 7, 7, 1, I[1]); k.px(X + 1, 6, I[4]); k.px(X, 7, I[3]);
    k.P(X + 1, 8, 5, 6, G[2]); k.P(X + 1, 8, 1, 6, I[2]); k.P(X + 5, 8, 1, 6, I[0]); k.P(X + 2, 8, 3, 1, G[1]); k.P(X + 2, 9, 2, 3, G[f ? 3 : 4]); k.P(X + 3, 10, 1, 3, G[f ? 2 : 4]); k.P(X + 2, 13, 3, 1, G[0]);
    k.P(X, 14, 7, 1, I[2]); k.px(X, 14, I[4]); k.P(X + 2, 15, 3, 1, I[0]);
    // 돌 받침 · 풀꽃
    k.P(at(1, 7), 26, 7, 1, T[4]); k.P(at(0, 9), 27, 9, 2, T[2]); k.P(at(0, 9), 27, 4, 1, T[3]); k.P(at(0, 9), 28, 9, 1, T[0]); k.px(at(3), 27, T[1]);
    for (const [a, h, c] of [[9, 3, 2], [10, 4, 3], [11, 2, 1], [12, 3, 2]]) P(a, 29 - h, 1, h, L[c]); P(10, 24, 1, 1, RAMP.blossom[3]); P(12, 25, 1, 1, RAMP.coin[3]); P(9, 25, 1, 1, RAMP.blossom[2]);
  },
  // 건초더미 — 네모로 묶은 짚. 윗면은 밝고 앞면은 누운 짚 결, 노끈 둘
  haybale(k, s, f, W) {
    const S = FARM.hay, top = 3, mid = 8, low = 18, n = W - 2;
    k.P(2, top, n - 2, 1, S[4]); k.P(1, top + 1, n, mid - top, S[3]); k.P(1, mid, n, 1, S[4]); k.P(1, mid + 1, n, low - mid - 1, S[2]); k.P(2, low, n - 2, 1, S[0]); k.P(1, mid + 1, 1, low - mid - 1, S[3]); k.P(n - 1, mid + 1, 2, low - mid - 1, S[1]);
    straw(k, [[3, 5, 4, 2], [9, 4, 3, 4], [11, 6, 5, 2], [2, 7, 3, 4], [7, 7, 3, 2], [2, 10, 4, 3], [8, 10, 5, 1], [4, 12, 5, 1], [12, 12, 4, 3], [2, 14, 4, 1], [8, 14, 4, 3], [3, 16, 5, 3], [10, 16, 5, 1], [6, 17, 3, 1], [13, 14, 3, 1], [1, 12, 1, 4]]);
    for (const X of [5, W - 6]) { k.P(X, top, 1, mid - top + 1, RAMP.apple[2]); k.P(X, mid + 1, 1, low - mid, RAMP.apple[1]); k.P(X + 1, mid + 1, 1, low - mid, S[0]); k.px(X, mid, RAMP.apple[3]); }
    straw(k, [[0, 13, 1, 3], [0, 16, 1, 1], [W - 1, 11, 1, 2], [W - 1, 15, 1, 1], [s ? W - 5 : 2, 2, 3, 3], [s ? W - 4 : 3, 1, 1, 4], [s ? 2 : W - 5, 19, 3, 2], [9, 19, 2, 1]]);
  },
  // 화분 — 테라코타 화분에 넘치는 꽃
  planter(k, s) {
    const C = FARM.clay, L = RAMP.leaf;
    k.ball(8, 9, 7, 5, L, 0, 4, 4.4); k.ball(4, 12, 4, 2, L, 0, 3); k.ball(12, 12, 3, 2, L, 0, 3);
    k.P(2, 13, 12, 2, C[3]); k.P(2, 13, 12, 1, C[4]); k.P(12, 13, 2, 2, C[1]); k.P(2, 15, 12, 1, C[0]);
    for (let j = 0; j < 6; j++) { const n = j < 3 ? 0 : 1; k.P(3 + n, 16 + j, 10 - n * 2, 1, C[2]); k.px(3 + n, 16 + j, C[3]); k.P(11 - n, 16 + j, 2, 1, C[1]); } k.P(4, 21, 8, 1, C[0]); k.P(5, 17, 1, 3, C[4]);
    const kinds = [RAMP.blossom, RAMP.coin, RAMP.apple, RAMP.violet, RAMP.blossom, RAMP.coin];
    [[6, 2], [2, 6], [11, 5], [7, 7], [4, 10], [11, 10]].forEach(([X, Y], i) => { const q = kinds[(i + s * 2) % 6]; k.px(X + 1, Y + 3, L[0]); stamp(k, s ? 13 - X : X, Y, ['.a.', 'ayb', '.c.'], { a: q[4], b: q[2], c: q[q === RAMP.apple ? 1 : 2], y: q === RAMP.coin ? RAMP.citrus[1] : RAMP.coin[2] }); });
    k.P(s ? 12 : 3, 14, 1, 4, L[2]); k.px(s ? 13 : 2, 16, L[3]); k.px(s ? 11 : 4, 17, L[1]);
  },
  // 장작더미 — 톱으로 켠 둥근 마구리가 두 줄, 맨 앞에 긴 통나무 하나. 이끼와 버섯 하나
  woodpile(k, s) {
    const B = RAMP.bark, K = RAMP.plank, leg = { b: B[3], d: B[1], L: K[4], K: K[3], k: K[2], o: B[2] };
    const BIG = ['..bbb..', '.bLLLd.', 'bLkkKKd', 'bLkokKd', 'bLKkkKd', '.dKKKd.', '..ddd..'], SMALL = ['.bbb.', 'bLLKd', 'bLoKd', 'bKKKd', '.ddd.'];
    k.P(3, 6, 12, 8, B[0]); k.P(1, 10, 16, 4, B[0]);
    for (const [X, Y, small] of [[s ? 8 : 3, 1, 0], [s ? 4 : 9, 3, 1], [0, 7, 0], [11, 7, 0], [6, 8, 1]]) stamp(k, X, Y, small ? SMALL : BIG, leg);
    // 앞에 누운 통나무 — 껍질 결과 한쪽 마구리
    const X = s ? 0 : 5, e = s ? 12 : 0; k.P(X, 14, 13, 1, B[3]); k.P(X, 15, 13, 2, B[2]); k.P(X, 17, 13, 1, B[1]); k.P(X, 18, 13, 1, B[0]); for (const [a, b, w, c] of [[2, 15, 4, 3], [8, 15, 3, 1], [4, 16, 5, 1], [10, 16, 2, 3]]) k.P(X + a, b, w, 1, B[c]);
    stamp(k, e, 14, SMALL.map((row) => row[0] + row), leg);
    k.P(s ? 11 : 5, 1, 4, 1, RAMP.leaf[1]); k.P(s ? 11 : 5, 0, 3, 1, RAMP.leaf[2]); k.px(s ? 12 : 6, 0, RAMP.leaf[3]);
    stamp(k, s ? 1 : 12, 9, ['.aaa.', 'awaab', 'aabwb', '.sst.', '.sst.'], { a: RAMP.apple[2], b: RAMP.apple[1], w: PAL.white, s: RAMP.cloth[4], t: RAMP.cloth[1] });
  },
  // 정원 의자 — 조개처럼 편 등받이 널 다섯. 탈 쓴 머리보다도 넓어 머리 양옆으로, 탈을 안 쓰면 위로도 보인다. 팔걸이는 등받이보다 안쪽이고, 담요를 왼쪽에 걸쳐 나란히 놓으면
  // 오른쪽 의자가 덮는 자리를 비킨다. 앉는 판은 앉은 사람 엉덩이 줄(up + 10)에 온다
  garden_chair(k, s, f, W) {
    const M = FARM.mint, cx = (W - 1) / 2;
    for (let Y = 0; Y < 16; Y++) {
      const half = 11.5 - Math.max(0, Y - 6) * 0.6, slat = (X) => (Math.abs(X - cx) >= half ? -1 : Math.floor(((X - cx) / half + 1) * 2.5));
      for (let X = 0; X < W; X++) {
        const i = slat(X); if (i < 0) continue; const l = slat(X - 1) !== i, r = slat(X + 1) !== i && i < 4, t = Y - Math.round(((X - cx) / 11) ** 4 * 5) - (r ? 1 : 0); if (t < 0) continue;
        k.px(X, Y, M[r ? 1 : t < 2 ? 4 : l && i < 3 ? 4 : i === 4 && X > cx + half - 2 ? 2 : 3]);
      }
    }
    k.P(4, 10, W - 8, 1, M[1]); k.P(4, 16, W - 8, 1, M[0]); k.dots((W >> 1) - 2, 4, ['a.a.', 'aaa.', '.a..'], { a: 'bark.0' });
    // 앉는 판 · 팔걸이
    k.P(3, 17, W - 6, 1, M[4]); k.P(3, 18, W - 6, 1, M[3]); k.P(3, 19, W - 6, 1, M[1]); k.P(3, 20, W - 6, 1, M[0]); for (const X of [7, 11, 14]) k.P(X, 17, 1, 2, M[2]);
    for (const X of [1, W - 5]) { const p = X + 1; k.P(X, 12, 4, 1, M[4]); k.P(X, 13, 4, 1, M[2]); k.P(p, 14, 2, 9, M[2]); k.P(p, 14, 1, 9, M[3]); k.P(p + 1, 14, 1, 9, M[1]); }
    const a = s ? W - 5 : 1, A = RAMP.blossom; k.P(a, 12, 4, 6, A[2]); for (const Y of [12, 14, 16]) k.P(a, Y, 4, 1, A[4]); k.P(a + 3, 13, 1, 5, A[1]); k.px(a, 18, A[3]); k.px(a + 2, 18, A[3]); // 팔걸이에 걸친 담요
  },
  // 파라솔 탁자 — 흰 둥근 탁자에 마실 것과 케이크. 차양은 칸 밖으로 넓게 편다
  parasol(k, s) {
    const C = RAMP.cloth, Q = RAMP.citrus, W = RAMP.wood, cx = 15.5;
    // 탁자
    k.P(15, 24, 2, 10, W[2]); k.P(15, 24, 1, 10, W[3]); k.P(11, 33, 10, 1, W[2]); k.P(11, 34, 10, 1, W[0]); k.P(12, 33, 3, 1, W[3]);
    for (let Y = 20; Y <= 24; Y++) { const n = [5, 7, 8, 7, 5][Y - 20]; k.P(16 - n, Y, n * 2, 1, C[Y === 20 ? 4 : 3]); } k.P(8, 23, 16, 1, C[2]); k.P(9, 24, 14, 1, C[1]); k.P(10, 25, 12, 1, C[0]);
    const g = s ? 19 : 10, p = s ? 10 : 18; k.P(g, 17, 3, 5, PAL.yellow08); k.P(g, 17, 1, 5, PAL.sparkle); k.P(g + 2, 18, 1, 4, RAMP.coin[2]); k.P(g, 16, 3, 1, RAMP.glass[3]); k.px(g + 2, 15, RAMP.apple[2]); k.px(g + 1, 16, RAMP.leaf[3]);
    k.P(p - 1, 22, 6, 1, RAMP.glass[2]); k.P(p, 19, 4, 3, RAMP.blossom[3]); k.P(p, 20, 4, 1, RAMP.apple[3]); k.P(p, 18, 4, 1, C[4]); k.px(p + 1, 17, RAMP.apple[2]); k.P(p + 3, 19, 1, 3, RAMP.blossom[2]);
    // 기둥 · 차양 — 살마다 색이 바뀌고 아래 끝은 물결
    k.P(15, 11, 2, 10, W[3]); k.P(16, 11, 1, 10, W[1]); k.P(7, 12, 18, 1, Q[0]);
    for (let Y = 1; Y <= 12; Y++) {
      const hw = 15.5 * Math.sqrt(1 - ((12 - Y) / 12.2) ** 2);
      for (let X = 0; X < 32; X++) {
        const u = (X - cx) / (hw + 0.5); if (Math.abs(u) >= 1) continue; const a = (Math.asin(u) / Math.PI + 0.5) * 7, seg = Math.floor(a), fr = a - seg; if (Y === 12 && (fr < 0.2 || fr > 0.8)) continue;
        const r = seg % 2 ? C : Q, v = (seg % 2 ? 3 : 2) + (u + (Y < 5 ? -0.5 : 0) < -0.3 ? 1 : 0) - (u > 0.45 ? 1 : 0) - (Y > 10 ? 1 : 0) - (fr < 0.12 && Y > 3 ? 1 : 0); k.px(X, Y, r[clamp(v, 0, 4)]);
      }
    }
    k.P(15, 0, 2, 1, W[3]); k.P(10, 3, 3, 1, Q[4]); k.P(8, 5, 2, 1, Q[4]);
  },
  // 우물 — 둥근 돌담에 기와 지붕, 물 위에 두레박. 손잡이는 돌리면 반대쪽
  well(k, s) {
    const T = RAMP.stone, F = RAMP.roof, W = RAMP.wood, Q = RAMP.water, cx = 15.5, cy = 27, ry = 5;
    const oval = (y, rx, r, fn) => { for (let Y = Math.ceil(y - r); Y <= y + r; Y++) for (let X = 0; X < 32; X++) if (((X - cx) / (rx + 0.5)) ** 2 + ((Y - y) / (r + 0.3)) ** 2 <= 1) fn(X, Y); };
    // 돌담 — 어긋난 돌 세 줄
    for (let d = 13; d >= 1; d--) oval(cy + d, 14, ry, (X, Y) => {
      const u = (X - cx) / 14.5, a = Math.asin(clamp(u, -1, 1)) * 6, row = Math.floor((Y - cy - 4) / 4), j = (((Y - cy - 4) % 4) + 4) % 4, q = (((a + (row & 1 ? 1 : 0)) % 2) + 2) % 2;
      k.px(X, Y, T[clamp((u < -0.55 ? 3 : u < 0.35 ? 2 : 1) - (j === 3 || q < 0.26 ? 1 : 0) + (j === 0 && q > 0.4 && q < 1.2 ? 1 : 0), 0, 4)]);
    });
    oval(cy, 14, ry, (X, Y) => k.px(X, Y, T[X + (Y - cy) * 2 < 11 ? 4 : X > 22 ? 2 : 3])); for (const [X, Y] of [[6, 24], [13, 31], [22, 30], [27, 25], [3, 28]]) k.px(X, Y, T[1]);
    oval(cy, 10, ry - 2, (X, Y) => k.px(X, Y, Y < cy - 1 ? T[0] : Q[X + Y > 45 ? 0 : 1])); k.P(9, cy + 1, 5, 1, Q[4]); k.P(18, cy + 2, 4, 1, Q[3]); k.P(11, cy + 2, 3, 1, Q[2]);
    // 기둥 · 가로대 · 줄 · 두레박
    for (const X of [2, 27]) { k.P(X, 9, 3, 21, W[2]); k.P(X, 9, 1, 21, W[3]); k.P(X + 2, 9, 1, 21, W[1]); k.P(X, 29, 3, 2, W[0]); k.px(X + 1, 15, W[1]); k.px(X + 1, 22, W[3]); }
    k.P(5, 15, 22, 2, W[2]); k.P(5, 15, 22, 1, W[3]); k.P(5, 17, 22, 1, W[0]); k.P(13, 14, 6, 4, RAMP.dirt[3]); for (let X = 13; X < 19; X += 2) k.P(X, 14, 1, 4, RAMP.dirt[1]);
    const h = s ? 0 : 30; k.P(s ? 1 : 30, 16, 1, 1, RAMP.iron[3]); k.P(h, 16, 2, 1, RAMP.iron[3]); k.P(s ? 0 : 31, 16, 1, 5, RAMP.iron[2]); k.P(s ? 0 : 30, 20, 2, 1, W[4]);
    k.P(15, 18, 1, 3, RAMP.dirt[2]); k.P(13, 21, 6, 5, W[2]); k.P(13, 21, 1, 5, W[4]); k.P(18, 21, 1, 5, W[0]); k.P(13, 21, 6, 1, W[4]); k.P(13, 23, 6, 1, RAMP.iron[3]); k.P(14, 20, 4, 1, RAMP.iron[2]);
    // 지붕
    for (let Y = 1; Y <= 11; Y++) { const n = Math.round(5 - Y * 0.45), row = Math.floor((Y - 1) / 4), j = (Y - 1) % 4; for (let X = n; X < 32 - n; X++) { const q = (X + (row & 1) * 3) % 6; k.px(X, Y, F[clamp((j === 0 ? 3 : j === 3 || q === 5 ? 1 : 2) - (X > 25 ? 1 : 0), 0, 4)]); } k.px(n, Y, F[4]); k.px(31 - n, Y, F[0]); }
    k.P(5, 0, 22, 1, F[4]); k.P(0, 11, 32, 1, F[3]); k.P(0, 12, 32, 1, F[0]);
    for (const [X, Y] of [[3, 37], [4, 40], [26, 41], [23, 36]]) { k.P(X, Y, 3, 1, RAMP.leaf[2]); k.P(X + 1, Y - 1, 1, 1, RAMP.leaf[3]); }
  },
  // 그네 — 벌어진 두 다리에 들보 하나, 거기 밧줄 두 가닥으로 매단 긴 널. 널은 다리에 닿지 않고 바닥에서 떠 있어 사방으로 땅이 보이고,
  // 둘이 앉아도 사이로 보이게 도톰하다. 앉는 판은 엉덩이 줄(up + 10), 두 칸에 한 사람씩
  swing(k, s, f, W) {
    const B = RAMP.wood, N = RAMP.dirt, L = RAMP.leaf, A = RAMP.awning, Q = RAMP.blossom;
    for (let Y = 3; Y < 33; Y++) { const d = Math.round(((33 - Y) / 30) * 4); for (const [X, hi, lo] of [[d, 4, 1], [W - 3 - d, 3, 0]]) { k.P(X, Y, 3, 1, B[2]); k.px(X, Y, B[hi]); k.px(X + 2, Y, B[lo]); } }
    k.P(0, 32, 3, 1, B[0]); k.P(W - 3, 32, 3, 1, B[0]); k.px(2, 22, B[0]); k.px(W - 4, 17, B[1]);
    k.P(2, 1, W - 4, 4, B[2]); k.P(2, 1, W - 4, 1, B[4]); k.P(2, 4, W - 4, 1, B[0]); k.P(2, 2, 1, 2, B[3]); k.P(W - 3, 2, 1, 2, B[1]); k.P(16, 3, 5, 1, B[1]); k.P(24, 2, 4, 1, B[3]);
    // 밧줄 — 들보에 감은 고리부터 널 밑 매듭까지
    const ropes = [10, W - 12];
    for (const X of ropes) { k.P(X - 1, 1, 4, 4, N[3]); k.P(X - 1, 1, 4, 1, N[4]); k.P(X + 2, 2, 1, 2, N[2]); k.P(X - 1, 4, 4, 1, N[1]); for (let Y = 5; Y < 26; Y++) { const j = Y % 4; k.px(X, Y, N[j === 3 ? 2 : 4]); k.px(X + 1, Y, N[j === 1 ? 2 : j === 2 ? 1 : 3]); } }
    // 널
    k.P(8, 26, W - 16, 1, A[4]); k.P(8, 27, W - 16, 1, A[3]); k.P(8, 28, W - 16, 1, A[2]); k.P(8, 29, W - 16, 1, A[1]);
    for (const X of ropes) { k.P(X - 1, 25, 4, 1, N[4]); k.P(X, 26, 2, 3, N[3]); k.P(X, 29, 2, 1, N[1]); }
    // 한쪽 다리를 타고 오른 덩굴과 꽃
    const at = (X, w = 1) => (s ? W - X - w : X);
    for (const [X, Y, w, c] of [[1, 3, 4, 2], [2, 2, 5, 3], [7, 3, 2, 1], [2, 8, 2, 3], [3, 9, 2, 2], [1, 21, 2, 3], [2, 22, 2, 2], [0, 31, 2, 3], [0, 32, 4, 1]]) k.P(at(X, w), Y, w, 1, L[c]);
    for (const [X, Y, r] of [[1, 1, Q], [5, 0, RAMP.coin], [2, 14, Q]]) stamp(k, at(X, 3), Y, ['.a.', 'ayb', '.b.'], { a: r[r === RAMP.coin ? 3 : 4], b: r[2], y: r === RAMP.coin ? RAMP.citrus[1] : RAMP.coin[2] });
  },
  // 작은 풍차 — 아래로 벌어진 흰 탑에 돌 주춧돌 · 문 · 창, 박하색 모자. 날개 넷이 f 마다 30도씩 돈다
  windmill(k, s, f) {
    const Z = RAMP.plaster, T = RAMP.stone, M = FARM.mint, W = RAMP.wood, B = RAMP.bark, C = RAMP.cloth, L = RAMP.leaf, G = RAMP.glass, hx = 15.5, hy = 16.5;
    for (let Y = 20; Y < 58; Y++) { const n = 6.5 + (Y - 20) * 0.155; for (let X = 0; X < 32; X++) { const u = (X - hx) / (n + 0.5); if (Math.abs(u) > 1) continue; const base = Y > 51, v = base ? (u < -0.5 ? 3 : u < 0.4 ? 2 : 1) : u < -0.72 ? 4 : u < 0.35 ? 3 : u < 0.72 ? 2 : 1; k.px(X, Y, base ? T[clamp(v - ((Y - 52) % 3 === 2 || (X + (Y > 54 ? 3 : 0)) % 6 === 0 ? 1 : 0), 0, 4)] : Z[clamp(v - (Y < 24 ? 1 : 0) - ((X * 7 + Y * 3) % 29 === 0 ? 1 : 0), 0, 4)]); } }
    k.P(6, 51, 20, 1, T[4]); for (const [X, Y] of [[11, 33], [19, 42], [10, 45]]) { k.P(X, Y, 3, 1, Z[1]); k.px(X + 1, Y + 1, Z[1]); }
    // 문 · 창
    const d = s ? 15 : 10; k.P(d + 1, 44, 6, 1, W[3]); k.P(d, 45, 8, 13, W[1]); k.P(d + 1, 45, 6, 13, B[2]); k.P(d + 1, 45, 1, 13, B[3]); k.P(d + 4, 46, 1, 12, B[1]); k.px(d + 5, 52, RAMP.coin[3]); k.P(d - 1, 57, 10, 1, T[4]); k.P(d - 1, 58, 10, 1, T[0]);
    const w = s ? 11 : 17; k.P(w, 35, 5, 6, W[2]); k.P(w + 1, 36, 3, 4, G[2]); k.px(w + 1, 36, G[4]); k.P(w + 1, 39, 3, 1, G[1]); k.P(w - 1, 41, 7, 1, W[3]); k.P(w, 40, 5, 1, L[2]); k.px(w + 1, 40, RAMP.apple[2]); k.px(w + 3, 40, RAMP.coin[3]);
    // 모자
    for (let Y = 8; Y < 21; Y++) { const n = Y < 18 ? 8.5 * Math.sqrt(1 - ((18 - Y) / 10.6) ** 2) : 9; for (let X = 0; X < 32; X++) { const u = (X - hx) / (n + 0.5); if (Math.abs(u) <= 1) k.px(X, Y, M[clamp((u + (Y - 12) * 0.05 < -0.35 ? 3 : u < 0.4 ? 2 : 1) + (Y % 4 === 1 ? 1 : 0) - (Y === 20 ? 2 : 0), 0, 4)]); } } k.P(15, 7, 2, 1, M[4]);
    // 날개 — 살 하나에 격자 천
    for (let Y = 0; Y < 34; Y++) for (let X = 0; X < 32; X++) for (let b = 0; b < 4; b++) {
      const t = ((b * 90 + f * 30 + 12) * Math.PI) / 180, a = (X - hx) * Math.cos(t) + (Y - hy) * Math.sin(t), q = (Y - hy) * Math.cos(t) - (X - hx) * Math.sin(t); if (a < 1 || a > 15.2) continue;
      if (q > -0.8 && q <= 0.6) k.px(X, Y, B[q < 0 ? 3 : 1]); else if (a > 4 && q > 0.6 && q < 5) k.px(X, Y, q > 4 || a > 14.3 || a < 4.9 ? W[2] : C[q > 2.6 ? 2 : 4]);
    }
    k.ball(15.5 | 0, 16, 2, 2, W, 1, 4); k.px(15, 15, W[4]);
  },
  // 그림 표지판 — 글 없이 텃밭 그림 한 장
  signpost(k, s) {
    const W = RAMP.wood, B = RAMP.bark, C = RAMP.cloth, L = RAMP.leaf, G = RAMP.glass;
    k.P(7, 14, 4, 9, B[2]); k.P(7, 14, 1, 9, B[3]); k.P(10, 14, 1, 9, B[1]); k.P(7, 14, 4, 1, B[0]);
    k.P(0, 1, 18, 13, W[2]); k.P(0, 1, 18, 1, W[4]); k.P(0, 1, 1, 13, W[3]); k.P(0, 13, 18, 1, W[0]); k.P(17, 1, 1, 13, W[1]); k.P(2, 3, 14, 9, G[3]); k.P(2, 3, 14, 1, W[1]); k.P(2, 3, 1, 9, W[1]); k.P(3, 9, 13, 3, L[3]); k.P(3, 10, 13, 2, L[2]); k.P(15, 4, 1, 8, G[2]);
    stamp(k, s ? 10 : 3, 4, ['.l.l.', '..m..', '.aab.', '.abb.', '..b..'], { l: L[2], m: L[1], a: C[4], b: C[2] }, s); stamp(k, s ? 4 : 10, 4, ['.aa.', 'aoob', 'aoob', '.bb.', '.lm.', '..m.'], { a: RAMP.coin[3], b: RAMP.coin[1], o: B[1], l: L[3], m: L[1] }, s);
    for (const [a, b] of [[1, 2], [16, 2], [1, 12], [16, 12]]) k.px(a, b, RAMP.iron[4]);
    for (const [X, h, c] of [[4, 2, 1], [5, 3, 2], [6, 2, 3], [11, 3, 2], [12, 4, 3], [13, 2, 1]]) k.P(X, 23 - h, 1, h, L[c]); k.px(s ? 5 : 12, 18 + (s ? 1 : 0), RAMP.blossom[2]);
  },
};
