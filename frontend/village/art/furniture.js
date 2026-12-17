// Purpose: 텃밭마을 집 안 그림 — 벽지 · 바닥 · 벽 옆면 칸과 가구 그림(뒤집기 · 꺼진 등 · 바닥 그늘 · 캐시), 밤에 빛나는 가구의 빛 자리를 둔다.
import { PAL, RAMP, ROOM } from '../palette.js';
import { clamp, hexRGB, mulberry32, shade } from '../base.js';
import { ART } from '../state.js';
import { chk, mk, R, rim } from './kit.js';
import { WALLS_ALL, FLOORS_ALL, FURN_BY } from '../rules/house.js';

// ---- 벽지 · 바닥 ----------------------------------------------------------------
// 칸 하나(16×16)를 채운다. 바탕색은 표의 c 이고 무늬는 그 색의 여린 단(d1 · d2 그늘 · l1 · l2 빛)으로만 그려 가구보다 조용하게 둔다.
// 나무 · 벽돌은 빛을 흰색 대신 크림색 쪽으로 밝힌다(잿빛 널이 섞여 보이지 않게)
const toward = (c, d, f) => { const a = hexRGB(c), b = hexRGB(d); return shadeOf(a.map((v, i) => v + (b[i] - v) * f)); };
const shadeOf = (rgb) => '#' + rgb.map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');
const tonesOf = (c, warm, deep = -0.2) => ({ c, d2: shade(c, deep), d1: shade(c, deep * 0.4), l1: warm ? toward(c, PAL.tan21, 0.16) : shade(c, 0.14), l2: warm ? toward(c, PAL.tan21, 0.34) : shade(c, 0.32) });
const FLOOR_T = FLOORS_ALL.map((f, i) => tonesOf(f.c, i === 0 || i === 2 || i === 6, i === 4 ? -0.13 : -0.2)), WALL_T = WALLS_ALL.map((w, i) => tonesOf(w.c, i === 2 || i === 6));
// 점마다 색이 다른 칸(널마루 · 빗살 나무 · 벽지)은 칸 하나의 점 색을 CELL(줄마다 16)에 다 정한 뒤, 같은 색이 이어진 만큼 한 번에 칠한다 — 가로줄 · 세로줄
// 가운데 칠하는 수가 적은 쪽으로, base 가 있으면 칸을 그 색으로 한 번 칠하고 나머지 점만. 색은 모두 불투명이라 점마다 칠한 그림과 같고, 칠하는 수가 줄어
// 집 땅 굽기가 가볍다
const CELL = new Array(256);
function runs(across, base) {
  const out = [];
  for (let a = 0; a < 16; a++) for (let b = 0; b < 16;) {
    const at = (k) => CELL[across ? a * 16 + k : k * 16 + a], c = at(b); let n = 1;
    while (b + n < 16 && at(b + n) === c) n++;
    if (c !== base) out.push(across ? [b, a, n, 1, c] : [a, b, 1, n, c]);
    b += n;
  }
  return out;
}
function paint(x, px, py, base = null) {
  const row = runs(true, base), col = runs(false, base);
  let was = base; if (base) R(x, px, py, 16, 16, base);
  for (const [i, j, w, h, c] of col.length < row.length ? col : row) { if (c !== was) { x.fillStyle = c; was = c; } x.fillRect(px + i, py + j, w, h); }
}
// 널마루 — 널 한 줄이 네 점, 이음은 줄마다 엇갈리고 널마다 밝기와 결이 조금씩 다르다
function boards(x, px, py, tx, ty, t) {
  for (let k = 0; k < 4; k++) {
    const row = ty * 4 + k, cut = (row * 13 + 5) % 27;
    for (let i = 0; i < 16; i++) {
      const X = tx * 16 + i + cut, n = Math.floor(X / 27), at = X % 27, q = mulberry32(row * 131 + n * 17)();
      const base = q < 0.25 ? t.d1 : q > 0.78 ? t.l1 : t.c, o = k * 64 + i;
      CELL[o] = at === 0 ? t.d1 : q > 0.78 ? t.l2 : t.l1;
      CELL[o + 16] = CELL[o + 32] = at === 0 ? t.d2 : base;
      CELL[o + 48] = t.d2;
      if ((at > 5 && at < 12 && q > 0.3 && q < 0.6) || at === 2 || at === 25) CELL[o + 32] = t.d1;
    }
  }
  paint(x, px, py);
}
// 타일 — 여덟 점 두 색 바둑, 줄눈과 왼쪽 위 빛
function tiles(x, px, py, t, other) {
  for (const [a, b, o] of [[0, 0, 1], [8, 0, 0], [0, 8, 0], [8, 8, 1]]) {
    const u = o ? other : t;
    R(x, px + a, py + b, 8, 8, t.d1); R(x, px + a, py + b, 7, 7, u.c); R(x, px + a, py + b, 7, 1, u.l1); R(x, px + a, py + b, 1, 7, u.l1); R(x, px + a + 1, py + b + 1, 2, 1, u.l2);
  }
}
// 빗살 나무 — 널이 ㄱ 꼴로 엇물린다
function parquet(x, px, py, t) {
  for (let j = 0; j < 16; j++) for (let i = 0; i < 16; i++) {
    const a = (i + j) % 16, b = (i - j + 32) % 16, left = (Math.floor((i + 16) / 8) & 1) === 0, u = left ? a : b;
    const n = Math.floor(u / 4), e = u % 4;
    CELL[j * 16 + i] = i % 8 === 0 || e === 3 ? t.d2 : e === 0 ? t.l1 : n === 1 ? t.d1 : t.c;
  }
  paint(x, px, py, t.c);
}
// 카펫 — 짧은 털결, 작은 무늬 넷에 하나
function carpet(x, px, py, tx, ty, t) {
  R(x, px, py, 16, 16, t.c);
  for (let j = 0; j < 16; j += 2) for (let i = (j >> 1) & 1 ? 2 : 0; i < 16; i += 4) { R(x, px + i, py + j, 2, 1, t.l1); R(x, px + i, py + j + 1, 1, 1, t.d1); }
  for (const [a, b] of [[4, 4], [12, 12]]) { R(x, px + a - 1, py + b, 3, 1, t.l2); R(x, px + a, py + b - 1, 1, 3, t.l2); R(x, px + a, py + b, 1, 1, t.c); }
}
// 칸마다 같은 바닥(타일 · 빗살 나무 · 카펫 — 칸을 빈틈없이 불투명하게 채운다)은 무늬마다 한 장을 구워 두고 붙인다
const SAME = new Map();
function sameFloor(st, t) {
  let c = SAME.get(st); if (c) return c;
  const [cv, x] = mk(16, 16);
  if (st === 1) tiles(x, 0, 0, t, tonesOf(PAL.tan30));
  else if (st === 5) tiles(x, 0, 0, t, tonesOf(PAL.blue23));
  else if (st === 6) parquet(x, 0, 0, t);
  else carpet(x, 0, 0, 0, 0, t);
  SAME.set(st, (c = cv)); return c;
}
export function pFloor(x, px, py, tx, ty, st) {
  const t = FLOOR_T[st];
  if (st === 0 || st === 2 || st === 4) boards(x, px, py, tx, ty, t);
  else x.drawImage(sameFloor(st, t), px, py);
  // 벽 바로 아래 — 걸레받이가 드리운 그늘
  if (ty === 2) { R(x, px, py, 16, 2, PAL.blackA20); for (let i = 0; i < 16; i += 2) R(x, px + i, py + 2, 1, 1, PAL.blackA20); }
}
// 물방울 하나 — 위가 뾰족하고 아래가 둥글며, 왼쪽 위가 반짝이고 오른쪽 아래에 그늘이 진다(st 3)
const DROP = ['..a..', '.aaa.', 'awaaa', 'awaab', '.abb.'];
// 벽지 무늬(16×32 — 두 줄을 한 장으로 본다). y 는 벽 맨 위에서 센 줄
function paper(st, i, y, tx, t) {
  if (st === 0 || st === 4) {
    // 잔꽃 — 여덟 점마다 엇갈려 꽃 하나 · 잎 둘, 사이에 점 하나
    const a = (i + (Math.floor(y / 8) & 1 ? 4 : 0)) % 8, b = y % 8, petal = st ? t.l2 : PAL.red11, heart = st ? PAL.yellow07 : PAL.yellow09;
    if (b === 3 && a === 3) return heart;
    if ((b === 3 && (a === 2 || a === 4)) || (a === 3 && (b === 2 || b === 4))) return petal;
    if (b === 5 && (a === 2 || a === 4)) return st ? PAL.pink06 : PAL.green20;
    if (b === 7 && a === 7) return t.d1;
    return null;
  }
  if (st === 1 || st === 5) { const a = i % 8; return a < 4 ? (a === 0 ? t.l2 : t.l1) : a === 4 ? t.d1 : null; }
  if (st === 2) { const a = (i + tx * 16) % 8, n = Math.floor((i + tx * 16) / 8); return a === 0 ? t.d2 : a === 1 ? t.l1 : (a === 4 && (y + n * 5) % 11 < 5) || (a === 6 && (y + n * 3) % 13 < 4) ? t.d1 : null; }
  if (st === 3) { const r = Math.floor(y / 7), a = (i + (r & 1 ? 13 : 5)) % 16, q = r && (DROP[y % 7] || '')[a]; return { a: PAL.blue18, w: PAL.white, b: PAL.blue12 }[q] || null; }
  if (st === 6) {
    const r = Math.floor(y / 4), b = y % 4, a = (i + tx * 16 + (r & 1 ? 5 : 0)) % 10, n = Math.floor((i + tx * 16 + (r & 1 ? 5 : 0)) / 10), q = mulberry32(r * 57 + n * 13)();
    return b === 3 || a === 9 ? t.d2 : b === 0 ? t.l1 : q < 0.25 ? t.d1 : q > 0.85 ? t.l1 : null;
  }
  // 밤하늘 — 큰 별 하나 · 잔별 몇, 칸마다 자리가 다르다
  const q = mulberry32(tx * 37 + 5), sx = 3 + Math.floor(q() * 10), sy = 7 + Math.floor(q() * 14), d = Math.abs(i - sx) + Math.abs(y - sy);
  if (d === 0) return PAL.cream17; if (d === 1) return PAL.yellow09;
  for (let n = 0; n < 4; n++) if (i === Math.floor(q() * 16) && y === 5 + Math.floor(q() * 22)) return n ? PAL.blue12 : PAL.blue18;
  return y > 20 && chk(i, y) ? t.l1 : null;
}
// 테두리 나무(천장 몰딩 · 걸레받이) — 밝은 칠 벽지는 흰 칠, 나머지는 짙은 나무
const TRIM = [ROOM.walnut, RAMP.plaster, ROOM.walnut, RAMP.cloth, RAMP.cloth, RAMP.plaster, ROOM.walnut, ROOM.walnut];
export function pWall(x, px, py, tx, ty, st) {
  const t = WALL_T[st], w = TRIM[st], top = ty * 16;
  for (let j = 0; j < 16; j++) for (let i = 0; i < 16; i++) CELL[j * 16 + i] = paper(st, i, top + j, tx, t) || t.c;
  paint(x, px, py, t.c);
  if (ty === 0) {
    R(x, px, py, 16, 1, w[3]); R(x, px, py + 1, 16, 2, w[2]); R(x, px, py + 3, 16, 1, w[0]);
    R(x, px, py + 4, 16, 1, PAL.blackA20); for (let i = 0; i < 16; i += 2) R(x, px + i, py + 5, 1, 1, PAL.blackA20);
  } else {
    R(x, px, py + 11, 16, 1, w[0]); R(x, px, py + 12, 16, 1, w[4]); R(x, px, py + 13, 16, 2, w[2]); R(x, px, py + 15, 16, 1, w[0]);
  }
}
// 방을 두른 벽의 옆면 — 방을 보는 가장자리에만 밝은 테를 두 점 두른다. face 는 방이 있는 쪽(1 오른쪽 · -1 왼쪽 · 0 위), foot 은 맨 아래 줄 —
// 거기 두 모서리에서는 테가 방 쪽으로 꺾여 옆 · 아래가 한 줄로 이어진다
export function pSide(x, px, py, face, foot) {
  R(x, px, py, 16, 16, PAL.brown05);
  if (face) R(x, face > 0 ? px + 14 : px, py, 2, foot ? 2 : 16, PAL.brown17); else R(x, px, py, 16, 2, PAL.brown17);
}

// ---- 가구 붓 -------------------------------------------------------------------
// 좌표는 뒤집지 않은 그림의 자리(0 이 가구 왼쪽 끝 · 맨 위, 바깥 1점은 테두리 자리)다. r 이 1 이면 자리만 좌우로 바꾸고 명암은 늘 화면 왼쪽 위에서 온다 —
// 그래서 빛이 드는 쪽은 붓이 스스로 칠하고(box · grad · post · puff · orb), 그리는 함수는 빛 쪽 줄을 손으로 긋지 않는다.
function brush(x, W, r) {
  const at = (X, w) => (r ? W - X - w : X);
  const raw = (X, Y, col) => { x.fillStyle = col; x.fillRect(X + 1, Y + 1, 1, 1); };
  const P = (X, Y, w, h, col) => R(x, at(X, w) + 1, Y + 1, w, h, col);
  const px = (X, Y, col) => P(X, Y, 1, 1, col);
  const step = (ramp, v) => ramp[clamp(Math.round(v), 0, ramp.length - 1)];
  // 칸마다 밝기를 셈해 칠한다 — fn(i, j) 는 화면 왼쪽 위에서 센 자리, 값은 사다리 단(소수면 바둑 섞기), null 은 빈칸
  const fill = (X, Y, w, h, ramp, fn, amp = 0.14) => { const X0 = at(X, w); for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const v = fn(i, j); if (v !== null) raw(X0 + i, Y + j, step(ramp, v + (chk(X0 + i, Y + j) ? amp : -amp))); } };
  const D = (X, Y, w, h, col, par = 0) => { const X0 = at(X, w); for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) if (chk(X0 + i, Y + j) === !par) raw(X0 + i, Y + j, col); };
  // 판 — 위 · 왼쪽 한 단 밝게, 아래 · 오른쪽 한 단 어둡게
  const box = (X, Y, w, h, ramp, v = 2) => { const X0 = at(X, w), c = (d) => step(ramp, v + d); R(x, X0 + 1, Y + 1, w, h, c(0)); R(x, X0 + w, Y + 1, 1, h, c(-1)); R(x, X0 + 1, Y + h, w, 1, c(-1)); R(x, X0 + 1, Y + 1, w, 1, c(1)); R(x, X0 + 1, Y + 1, 1, h, c(1)); };
  // 파낸 판 — box 를 뒤집은 것(왼쪽 위가 그늘)
  const well = (X, Y, w, h, ramp, v = 1) => { const X0 = at(X, w), c = (d) => step(ramp, v + d); R(x, X0 + 1, Y + 1, w, h, c(0)); R(x, X0 + w, Y + 1, 1, h, c(1)); R(x, X0 + 1, Y + h, w, 1, c(1)); R(x, X0 + 1, Y + 1, w, 1, c(-1)); R(x, X0 + 1, Y + 1, 1, h, c(-1)); };
  // 위에서 아래로 어두워지는 판
  const grad = (X, Y, w, h, ramp, top, bot, side = 1) => fill(X, Y, w, h, ramp, (i, j) => top + (bot - top) * (h > 1 ? j / (h - 1) : 0) + (side && i === 0 ? 1 : side && i === w - 1 ? -1 : 0));
  // 둥근 기둥 — 왼쪽이 밝다
  const post = (X, Y, w, h, ramp, hi = 3, lo = 1) => fill(X, Y, w, h, ramp, (i) => hi + (lo - hi) * (w > 1 ? i / (w - 1) : 0));
  // 타원(상자에 꽉 참) — 안이면 fn 에 화면 쪽 (i, j) 와 가운데에서 -1 ~ 1 자리를 준다
  const disc = (X, Y, w, h, ramp, fn) => { const f = typeof fn === 'function' ? fn : () => fn; fill(X, Y, w, h, ramp, (i, j) => { const u = (i + 0.5 - w / 2) / (w / 2), v = (j + 0.5 - h / 2) / (h / 2); return u * u + v * v <= 1.02 ? f(u, v, i, j) : null; }); };
  // 공 — 왼쪽 위에서 빛
  const orb = (X, Y, w, h, ramp, hi = 4, lo = 0.4) => disc(X, Y, w, h, ramp, (u, v) => hi - (hi - lo) * clamp(Math.hypot(u + 0.42, v + 0.46) / 1.5, 0, 1));
  // 폭신한 천 — 모서리를 cut 만큼 깎고 위 · 왼쪽이 부풀어 밝다
  const puff = (X, Y, w, h, ramp, v = 2, cut = 2) => fill(X, Y, w, h, ramp, (i, j) => {
    const a = Math.min(i, w - 1 - i), b = Math.min(j, h - 1 - j); if (a + b < cut) return null;
    return v + (j === 0 || (a + b === cut && j < h / 2) ? 1 : j === h - 1 ? -1 : 0) + (i === 0 ? 0.6 : i === w - 1 ? -1 : 0) + 0.45 - (0.9 * j) / h - (0.4 * i) / w;
  }, 0.05);
  // 글자 도트판 — 글자마다 범례의 색. still 이면 자리만 옮기고 판은 안 뒤집는다(빛이 든 작은 물건)
  const dots = (X, Y, rows, leg, still = 0) => { const w = rows[0].length, X0 = at(X, w); rows.forEach((row, j) => { for (let i = 0; i < w; i++) { const q = row[r && !still ? w - 1 - i : i]; if (q !== '.') raw(X0 + i, Y + j, leg[q]); } }); };
  // 화면 왼쪽 끝 줄 · 오른쪽 끝 줄
  const sides = (X, Y, w, h, a, b) => { const X0 = at(X, w); R(x, X0 + 1, Y + 1, 1, h, a); R(x, X0 + w, Y + 1, 1, h, b); };
  // 나뭇결 — 짧은 줄 몇
  const grain = (list, col) => { for (const [X, Y, w] of list) P(X, Y, w, 1, col); };
  return { x, W, r, at, raw, P, px, step, fill, D, box, well, grad, post, disc, orb, puff, dots, sides, grain, late: [], under: [] };
}
// 바닥 그늘 — 맨 아래 zone 줄에 선 것의 오른쪽 · 아래 빈칸에 두 점 폭으로, 다리 사이(under)는 짙게. 벽 물건은 통째로 벽에 드리운다.
// 테두리를 두르며 이미 한 번 읽은 캔버스라 새 본에 옮겨 읽는다(한 캔버스를 두 번 읽으면 브라우저가 느리다고 알린다)
function ground(c, zone, under) {
  const w = c.width, h = c.height, [n, x] = mk(w, h); x.drawImage(c, 0, 0); const a = x.getImageData(0, 0, w, h).data;
  const full = (X, Y) => X >= 0 && Y >= h - zone && X < w && Y < h && a[(Y * w + X) * 4 + 3] > 0;
  const deep = (X, Y) => under.some(([X0, Y0, uw, uh]) => X >= X0 && Y >= Y0 && X < X0 + uw && Y < Y0 + uh);
  for (let Y = 0; Y < h; Y++) for (let X = 0; X < w; X++) {
    if (a[(Y * w + X) * 4 + 3] > 0) continue;
    const near = full(X - 1, Y - 1) || full(X, Y - 1), far = full(X - 2, Y - 1) || full(X - 1, Y - 2) || full(X - 2, Y - 2);
    if (deep(X, Y)) R(x, X, Y, 1, 1, PAL.blackA33); else if (near || (far && chk(X, Y))) R(x, X, Y, 1, 1, PAL.blackA20);
  }
  return n;
}

// 짠 천 — 한 줄씩 번갈아 여린 결
function weave(k, X, Y, w, h, ramp, v) { k.fill(X, Y, w, h, ramp, (i, j) => v + (j & 1 ? 0.25 : -0.15)); }
// 양 끝의 술 — 테두리를 두른 뒤에 긋는다(가닥 사이가 먹색으로 메워지지 않게)
function fringe(k, W, Y, h) { k.late.push(() => { for (let j = Y; j < Y + h; j++) { const c = RAMP.cloth; if ((j - Y) & 1) { k.px(0, j, c[1]); k.px(W - 1, j, c[1]); } else { k.P(0, j, 2, 1, c[3]); k.P(W - 2, j, 2, 1, c[3]); } } }); }

// ---- 가구 그림 -------------------------------------------------------------------
// 하나에 함수 하나 — k 붓, H 그림 높이(칸 높이 + 솟는 높이 up), on 불이 켜졌나. 맨 아래 두 줄은 테두리와 그늘 자리라 비우고, 벽 물건은 걸레받이 위(H - 5 줄 위)에서 끝난다.
const HEART = ['.ab.bc.', 'abbbccd', '.bbccd.', '..ccd..', '...d...'];
const heartOf = (r) => ({ a: r[4], b: r[3], c: r[2], d: r[1] });
const FISH = ['..bb...', '.bbbb.b', 'babbbbc', '.ddbb.c', '..cc...'];
const APPLE = ['abbc', 'bbcd', '.cd.'];
const appleOn = (k, X, Y, r) => { k.px(X + 2, Y, RAMP.bark[1]); k.dots(X, Y + 1, APPLE, { a: r[4], b: r[3], c: r[2], d: r[1] }, 1); };
const LEAF = RAMP.leaf;
// 잎 하나 — 짙은 둘레 위에 둥근 잎과 잎맥
function leafOn(k, X, Y, w, h, vein) { k.disc(X - 1, Y, w + 2, h + 1, LEAF, 0); k.orb(X, Y, w, h, LEAF, 3.9, 0.9); for (const [a, b] of vein) k.px(X + a, Y + b, LEAF[4]); }
// 길쭉한 잎 하나 — 뿌리 (cx, cy) 에서 a 도 쪽으로 n 점 뻗는다. 짙은 둘레 · 잎 · 잎맥, 빛은 화면 왼쪽 위
function bladeOn(k, cx, cy, a, n, w, dark) {
  const t = (a / 180) * Math.PI, ca = Math.cos(t), sa = Math.sin(t), lean = k.r ? -1 : 1, hit = [[], []];
  for (let Y = 0; Y < 20; Y++) for (let X = 0; X < 16; X++) {
    const u = ((X - cx) * ca + (Y - cy) * sa) / n, v = -(X - cx) * sa + (Y - cy) * ca; if (u < 0 || u > 1.06) continue;
    const half = w * Math.sin(Math.PI * Math.min(1, u) ** 0.8) ** 0.7, side = (-v * sa * lean + v * ca) / (half || 1);
    if (Math.abs(v) <= half) hit[1].push([X, Y, Math.abs(v) < 0.5 && u > 0.25 && u < 0.9 ? 4 : clamp(Math.round(2.3 - side * 0.9 - dark), 1, 3)]); else if (Math.abs(v) <= half + 1 && X > 0 && X < 15 && Y > 0) hit[0].push([X, Y, 0]);
  }
  for (const row of hit) for (const [X, Y, v] of row) k.px(X, Y, LEAF[v]);
}
// 쿠션 하나 — 둘레를 짙은 천 색으로 눌러 뒤 물건과 가른다
function pillowOn(k, X, Y, w, h, ramp, edge, v = 2.7) { k.P(X, Y - 1, w, h + 2, edge); k.P(X - 1, Y, w + 2, h, edge); k.puff(X, Y, w, h, ramp, v, 1); }
// 손잡이 달린 서랍 · 문짝 하나
function drawerOn(k, X, Y, w, h, ramp, v, knob) { k.well(X, Y, w, h, ramp, v - 1); k.box(X + 1, Y + 1, w - 2, h - 2, ramp, v); if (knob) { k.px(knob[0], knob[1], ROOM.brass[4]); k.px(knob[0], knob[1] + 1, ROOM.brass[1]); } }
// 갓 — 위가 좁은 사다리꼴(widths 는 줄마다 폭). 켜지면 가운데가 환하다
function shadeOn(k, cx, Y, widths, on) {
  const S = on ? RAMP.glow : ROOM.paper;
  widths.forEach((w, j) => k.fill(cx - w / 2, Y + j, w, 1, S, (i) => { const u = (i + 0.5) / w; return on ? 4 - 4.2 * Math.abs(u - 0.42) - (j > widths.length - 3 ? 0.6 : 0) : 2.7 - 2.6 * u - (j > widths.length - 3 ? 0.4 : 0); }));
  const a = widths[0], b = widths[widths.length - 1]; k.P(cx - a / 2, Y, a, 1, ROOM.brass[2]); k.P(cx - b / 2, Y + widths.length - 1, b, 1, ROOM.brass[on ? 3 : 1]);
}
// 부엌 세간의 아랫몸 — 상판(top) 아래 문짝. 싱크대 · 가스레인지가 나란히 서면 한 줄로 이어진다
function counterOn(k, w, body) { k.P(1, 11, w - 2, 1, body[0]); k.box(1, 12, w - 2, 10, body, 2); k.P(2, 22, w - 4, 2, RAMP.iron[1]); }
const BOOKS = [ROOM.clay, ROOM.quilt, ROOM.honey, ROOM.sage, ROOM.rose, RAMP.plank, RAMP.berry];
const DRAW = {
  bed(k) {
    const W = RAMP.wood, C = RAMP.cloth, Q = ROOM.quilt;
    for (let X = 4; X <= 27; X++) { const t = (X - 15.5) / 12, y = 2 + Math.round(3 * t * t); k.grad(X, y, 1, 15 - y, W, 2.6, 1.2, 0); k.px(X, y, W[4]); }
    for (let X = 6; X <= 25; X++) { const t = (X - 15.5) / 10, y = 5 + Math.round(3 * t * t); k.px(X, y, W[0]); k.P(X, y + 1, 1, 13 - y, W[1]); }
    k.dots(12, 7, HEART, heartOf(W), 1);
    for (const p of [1, 28]) { k.post(p, 4, 3, 13, W, 3.2, 1); k.P(p, 3, 3, 1, W[0]); k.orb(p, 0, 3, 3, W, 4.4, 1.2); }
    k.P(1, 15, 30, 14, C[2]); k.P(2, 15, 28, 1, C[0]);
    for (const p of [4, 17]) { k.P(p + 1, 22, 10, 2, C[0]); k.puff(p, 15, 11, 8, C, 3.2); k.P(p + 4, 19, 3, 1, C[2]); }
    k.P(1, 25, 30, 1, C[4]); k.P(1, 26, 30, 1, C[3]); k.P(1, 27, 30, 1, C[0]);
    k.fill(1, 28, 30, 13, Q, (i, j) => ((Math.floor(i / 6) + Math.floor(j / 4)) & 1 ? 2 : 3) + (i === 0 ? 1 : i === 29 ? -1 : 0) - (j > 10 ? 1 : 0) - (j === 0 ? 1 : 0));
    for (let a = 0; a < 5; a++) for (let b = 0; b < 3; b++) { const X = 3 + a * 6, Y = 29 + b * 4, odd = (a + b) & 1; k.P(X, Y, 2, 1, odd ? Q[3] : Q[4]); k.P(X, Y + 1, 2, 1, odd ? Q[1] : Q[2]); }
    // 발치에 접어 둔 담요
    k.P(17, 31, 13, 7, Q[0]); k.puff(18, 30, 12, 8, ROOM.rose, 2.6, 1); for (const y of [32, 36]) k.P(18, y, 12, 1, C[4]); k.P(18, 34, 12, 1, ROOM.rose[1]);
    k.box(1, 40, 30, 4, W, 2); k.grain([[7, 42, 6], [17, 42, 5]], W[1]);
    for (const p of [1, 28]) { k.post(p, 38, 3, 6, W, 3.2, 1); k.px(p + 1, 37, W[3]); }
  },
  table(k, H) {
    const W = RAMP.wood, C = RAMP.cloth, Q = ROOM.quilt;
    for (const p of [2, 27]) k.post(p, 14, 3, H - 16, W, 2, 0.4);
    k.grad(1, 4, 30, 8, W, 3, 2.7); k.P(1, 4, 30, 1, W[4]); k.grain([[3, 6, 5], [22, 10, 6], [4, 10, 4]], W[2]); k.P(1, 12, 30, 1, W[1]); k.P(1, 13, 30, 1, W[2]); k.P(1, 14, 30, 1, W[0]);
    // 가운데 깔개 · 과일 그릇 · 찻잔
    k.P(11, 4, 10, 8, C[3]); k.P(11, 12, 10, 3, C[1]); for (let i = 11; i < 21; i += 2) { k.px(i, 10, ROOM.rose[2]); k.px(i, 13, ROOM.rose[2]); k.px(i, 15, C[2]); }
    appleOn(k, 12, 0, RAMP.apple); appleOn(k, 16, 0, RAMP.citrus);
    k.P(11, 4, 10, 1, Q[4]); k.grad(12, 5, 8, 2, Q, 2.7, 2); k.P(13, 7, 6, 1, Q[1]); k.P(14, 8, 4, 1, Q[0]);
    k.disc(22, 6, 8, 4, C, 1); k.disc(22, 5, 8, 4, C, 4); k.P(23, 6, 6, 1, C[2]); k.post(24, 3, 4, 4, ROOM.rose, 3.4, 2); k.P(24, 2, 4, 1, ROOM.rose[4]); k.P(25, 2, 2, 1, RAMP.bark[2]); k.px(28, 4, ROOM.rose[2]); k.px(28, 5, ROOM.rose[1]);
    k.under.push([5, 15, 22, H - 17]);
  },
  chair(k, H) {
    const W = RAMP.wood, Q = ROOM.quilt;
    for (const p of [2, 12]) { k.post(p, 1, 2, H - 4, W, 3, 1); k.px(p, 0, W[4]); k.px(p + 1, 0, W[2]); }
    k.box(4, 1, 8, 4, W, 2); k.P(4, 5, 8, 1, W[0]); k.box(4, 7, 8, 3, W, 2); k.P(4, 10, 8, 1, W[0]); k.box(4, 12, 8, 2, W, 2);
    k.dots(6, 1, ['a.b.', 'bbbc', '.cc.'], { a: ROOM.rose[3], b: ROOM.rose[2], c: ROOM.rose[1] }, 1);
    k.P(1, 15, 14, 7, W[1]); k.puff(1, 14, 14, 7, Q, 2.8, 2); k.P(7, 16, 2, 1, Q[1]); k.px(7, 15, Q[4]); for (const [a, w] of [[2, 3], [6, 4], [11, 3]]) k.P(a, 19, w, 1, Q[4]);
    k.box(1, 21, 14, 2, W, 2); for (const p of [1, 12]) k.post(p, 22, 3, H - 24, W, 2.6, 0.8);
    k.under.push([4, 23, 8, H - 25]);
  },
  plant(k, H) {
    const P = ROOM.clay;
    k.P(3, 18, 10, 2, RAMP.bark[0]);
    // 뒤에서 앞으로 벌어지는 긴 잎
    for (const [a, n, w, d] of [[-90, 17, 2.6, 0.6], [-128, 13, 2.5, 0.5], [-52, 13, 2.5, 0.9], [-158, 9.5, 2.3, 0.2], [-22, 9.5, 2.3, 0.6], [-110, 10, 2.4, -0.1], [-66, 10, 2.4, 0.2]]) bladeOn(k, 7.5, 18.5, a, n, w, d);
    k.fill(3, 22, 10, H - 25, P, (i, j) => 2.7 - (2 * i) / 9 - (j === 0 ? 1 : 0)); k.box(2, 19, 12, 3, P, 2); k.P(2, 19, 12, 1, P[3]); k.P(4, H - 3, 8, 1, P[0]);
    for (const a of [4, 7, 10]) k.P(a, 25, 2, 1, P[4]);
  },
  shelf(k, H) {
    const W = RAMP.wood, N = ROOM.walnut;
    k.P(1, 0, 30, H - 2, W[1]); k.P(1, 0, 30, 1, W[4]); k.P(1, 1, 30, 1, W[3]); k.P(1, 2, 30, 1, W[0]); k.sides(1, 3, 30, H - 5, W[2], W[0]);
    for (let r = 0; r < 3; r++) {
      const y = 3 + r * 10; k.P(3, y, 26, 9, N[0]); k.P(3, y, 26, 1, RAMP.bark[0]); k.P(2, y + 9, 28, 1, W[3]); k.P(2, y + 10, 28, 1, W[0]);
      let X = 4; const end = r === 1 ? 19 : 28;
      for (let i = 0; X < end - 1; i++) { const B = BOOKS[(i * 3 + r * 5) % 7], w = Math.min(end - X, 2 + ((i + r) % 2)), h = 6 + ((i * 5 + r * 3) % 3); k.post(X, y + 9 - h, w, h, B, 2.6, 1); k.P(X, y + 11 - h, w, 1, B[3]); if (w > 2) k.px(X + 1, y + 6, B[4]); X += w + (i % 4 === 3 ? 1 : 0); }
      if (r === 1) { leafOn(k, 21, y + 1, 4, 4, [[1, 1]]); leafOn(k, 24, y + 2, 4, 4, [[2, 1]]); k.box(22, y + 5, 5, 4, ROOM.mint, 2); }
    }
    k.box(1, H - 4, 30, 2, W, 2);
  },
  rug(k) {
    const A = ROOM.clay, C = RAMP.cloth, G = ROOM.honey;
    weave(k, 2, 1, 44, 29, A, 1.2); weave(k, 4, 3, 40, 25, C, 3); weave(k, 5, 4, 38, 23, A, 1.2); weave(k, 8, 7, 32, 17, G, 2.4); weave(k, 9, 8, 30, 15, A, 1.7);
    for (const p of [9, 19, 29]) for (let j = 0; j < 11; j++) { const n = 5 - Math.abs(j - 5); k.P(p + 4 - n, 10 + j, 2 * n + 2, 1, n > 2 ? G[3] : C[3]); if (n > 3) k.P(p + 8 - n, 10 + j, 2 * n - 6, 1, A[1]); }
    for (let i = 7; i < 41; i += 4) { k.P(i, 5, 2, 1, G[2]); k.P(i, 25, 2, 1, G[2]); }
    fringe(k, 48, 1, 29);
  },
  lamp(k, H, on) {
    const B = ROOM.brass;
    k.P(7, 0, 2, 2, B[3]); shadeOn(k, 8, 2, [8, 8, 10, 10, 10, 12, 12, 12, 14, 14, 14], on);
    k.post(7, 13, 2, 17, B, 3, 1); k.P(6, 18, 4, 1, B[3]); k.P(6, 19, 4, 1, B[0]);
    k.disc(3, H - 7, 10, 5, B, (u, v) => 2.6 - u - v * 1.2); k.P(6, H - 6, 4, 1, B[1]); k.post(7, H - 9, 2, 3, B, 3, 1);
  },
  sofa(k, H) {
    const S = ROOM.sage, C = RAMP.cloth;
    k.puff(2, 1, 28, 16, S, 2, 3);
    for (const p of [4, 16]) { k.P(p, 4, 12, 11, S[1]); k.puff(p, 3, 12, 11, S, 2.8, 2); k.P(p + 5, 8, 2, 1, S[1]); k.px(p + 5, 7, S[4]); }
    k.P(15, 5, 2, 9, S[1]);
    // 등받이에 걸친 뜨개 담요
    k.P(5, 1, 10, 11, S[0]); k.grad(6, 1, 8, 10, C, 3.4, 2.2); k.P(6, 0, 8, 1, C[4]); for (const y of [3, 4, 8]) k.P(6, y, 8, 1, ROOM.rose[y === 4 ? 1 : 2]); for (let i = 6; i < 14; i += 2) k.px(i, 11, C[3]);
    k.P(4, 14, 24, 1, S[0]);
    for (const p of [4, 16]) { k.puff(p, 15, 12, 6, S, 3.1, 1); k.P(p, 20, 12, 1, S[1]); k.grad(p, 21, 12, 3, S, 2.2, 1.2); } k.P(15, 16, 1, 8, S[1]); k.P(16, 16, 1, 8, S[1]);
    pillowOn(k, 19, 8, 8, 7, ROOM.honey, S[0]); k.D(21, 10, 4, 3, ROOM.honey[1]);
    for (const p of [1, 27]) { k.P(p, 10, 4, 14, S[1]); k.puff(p, 8, 4, 15, S, 2.6, 1); k.P(p + 1, 8, 2, 1, S[4]); k.P(p, 12, 4, 1, S[1]); }
    k.P(2, 23, 28, 1, S[0]); for (const p of [3, 27]) k.box(p, 24, 2, H - 26, ROOM.walnut, 2);
    k.under.push([5, 24, 22, H - 26]);
  },
  frame(k) {
    const W = RAMP.wood, G = RAMP.greens;
    k.late.push(() => { k.px(7, 0, RAMP.iron[1]); k.px(8, 0, RAMP.iron[2]); for (const [a, b] of [[6, 1], [5, 2], [4, 3], [9, 1], [10, 2], [11, 3]]) k.px(a, b, ROOM.walnut[1]); });
    k.box(0, 4, 16, 12, W, 2); k.well(2, 6, 12, 8, W, 1);
    k.P(3, 7, 10, 3, PAL.blue19); k.P(3, 9, 10, 1, PAL.blue26); k.P(4, 7, 3, 1, PAL.white); k.P(10, 7, 2, 2, PAL.gold);
    k.P(3, 10, 10, 3, G[2]); k.P(7, 10, 6, 1, G[3]); k.P(3, 10, 3, 1, LEAF[1]); k.P(4, 12, 9, 1, G[1]);
    k.P(7, 8, 3, 1, PAL.tomato); k.P(7, 9, 3, 2, PAL.cream15); k.px(8, 10, RAMP.bark[1]);
  },
  teddy(k, H) {
    const F = ROOM.fur, O = PAL.outline, G = ROOM.rose;
    const part = (X, Y, w, h, hi = 2.9, lo = 1.2) => { k.disc(X - 1, Y, w + 2, h + 1, F, 0); k.orb(X, Y, w, h, F, hi, lo); };
    for (const p of [1, 10]) { part(p, 0, 5, 5); k.P(p === 1 ? 2 : 12, 2, 2, 2, G[2]); }
    part(3, 9, 10, H - 12, 2.4, 1); k.disc(5, 12, 6, 5, F, 4); for (const p of [1, 11]) part(p, 10, 4, 6, 2.8, 1);
    k.disc(1, 1, 14, 11, F, 0); k.disc(2, 1, 12, 10, F, (u, v) => (Math.hypot(u + 0.45, v + 0.6) < 0.36 ? 3 : Math.hypot(u + 0.3, v + 0.35) > 1.15 ? 1 : 2)); k.disc(5, 6, 6, 5, F, 4); k.P(7, 6, 2, 1, O); k.px(6, 8, F[0]); k.px(9, 8, F[0]); k.P(7, 9, 2, 1, F[0]);
    for (const p of [3, 11]) { k.P(p, 4, 2, 3, O); k.raw(k.at(p, 2), 4, PAL.white); k.P(p - (p < 8 ? 1 : 0), 7, 3, 1, G[2]); }
    for (const p of [1, 10]) { part(p, H - 7, 5, 5); k.P(p + 1, H - 5, 3, 2, G[3]); }
    // 목 리본
    k.P(5, 11, 6, 1, RAMP.awning[3]); k.dots(8, 10, ['a.b', 'bbc', 'b.c'], { a: RAMP.awning[4], b: RAMP.awning[3], c: RAMP.awning[1] });
  },
  bowl(k, H) {
    const G = RAMP.glass, Q = RAMP.water, N = RAMP.wood;
    for (const p of [3, 11]) k.post(p, 17, 2, H - 19, N, 2, 0.6); k.P(4, 21, 8, 1, N[1]); k.box(1, 14, 14, 3, N, 2); k.P(2, 14, 12, 1, N[4]);
    k.disc(1, 1, 14, 14, Q, (u, v) => (v < -0.45 ? 4 : u + v > 0.75 ? 2 : 3)); k.P(2, 4, 12, 1, PAL.white);
    k.P(4, 12, 8, 1, RAMP.plank[3]); k.P(4, 13, 8, 1, RAMP.plank[2]); k.px(6, 12, RAMP.plank[4]); k.px(9, 12, RAMP.plank[1]);
    k.P(12, 7, 1, 5, LEAF[2]); k.px(11, 8, LEAF[3]); k.px(13, 9, LEAF[1]); k.px(11, 10, LEAF[2]);
    k.dots(3, 6, FISH, { a: PAL.outline, b: RAMP.citrus[2], c: RAMP.citrus[1], d: RAMP.citrus[4] }); k.px(4, 10, Q[4]); k.px(5, 5, Q[4]);
    k.disc(3, 0, 10, 3, G, (u, v) => (v > 0.2 ? 4 : 3)); k.P(5, 1, 6, 1, G[2]); k.raw(2, 6, PAL.white); k.raw(2, 7, PAL.white); k.raw(3, 5, PAL.white);
  },
  clock(k) {
    const W = RAMP.wood, C = RAMP.cloth, O = PAL.outline;
    k.P(7, 0, 2, 1, ROOM.brass[3]); k.orb(1, 1, 14, 15, W, 4, 0.8); k.disc(2, 2, 12, 13, W, 0); k.disc(3, 3, 10, 11, C, (u, v) => (v < -0.6 ? 1 : 4));
    for (const [a, b] of [[7, 4], [8, 4], [7, 12], [8, 12], [4, 8], [11, 8]]) k.px(a, b, W[1]);
    k.P(7, 5, 1, 4, O); k.P(8, 8, 2, 1, O); k.px(6, 9, RAMP.apple[2]); k.px(5, 10, RAMP.apple[2]);
  },
  bunk(k, H) {
    const W = RAMP.wood, C = RAMP.cloth, L = RAMP.plank;
    k.P(2, 3, 28, H - 8, W[0]); k.box(3, 2, 26, 3, W, 2);
    // 위 침대 · 아래 침대 — 베개는 한쪽 끝, 이불은 나머지
    for (const [y, Q, low] of [[5, ROOM.rose, 0], [28, ROOM.quilt, 1]]) {
      k.P(3, y, 26, 12, C[low ? 1 : 2]); k.puff(4, y + 2, 7, 8, C, low ? 2.2 : 3.2); k.P(5, y + 10, 6, 1, C[0]);
      k.P(13, y, 16, 12, Q[2]); k.P(13, y, 2, 12, C[low ? 2 : 4]); k.P(15, y, 1, 12, Q[1]); for (let i = 17; i < 29; i += 4) for (let j = 1; j < 11; j += 4) { k.P(i, y + j, 2, 2, Q[3]); k.px(i, y + j, Q[low ? 3 : 4]); }
      if (low) k.P(3, y, 26, 2, Q[0]);
      k.box(2, y + 12, 28, 4, W, 2); k.grain([[5, y + 14, 6], [15, y + 13, 5]], W[1]); k.P(2, y + 16, 28, 1, W[0]);
    }
    k.P(3, 22, 26, 6, ROOM.walnut[0]); k.P(3, 22, 26, 1, RAMP.bark[0]);
    for (const p of [1, 28]) { k.post(p, 1, 3, H - 3, W, 3.2, 1); k.orb(p, 0, 3, 3, W, 4.4, 1.4); }
    // 사다리 — 살 사이로 침대가 비친다
    for (const p of [18, 25]) { k.P(p - 1, 14, 4, H - 17, W[0]); k.post(p, 13, 2, H - 16, L, 3.2, 2); }
    for (const y of [17, 23, 29, 35, 41]) { k.P(20, y, 5, 1, L[4]); k.P(20, y + 1, 5, 1, L[2]); k.P(20, y + 2, 5, 1, W[0]); }
    k.under.push([4, 45, 24, 4]);
  },
  nightstand(k, H, on) {
    const W = RAMP.wood;
    for (const p of [2, 12]) k.post(p, 23, 2, H - 25, W, 2, 0.6);
    k.grad(1, 12, 14, 4, W, 4, 2.8); k.P(1, 16, 14, 1, W[0]); k.box(1, 17, 14, 7, W, 2); drawerOn(k, 2, 18, 12, 5, W, 2, [7, 19]);
    k.disc(2, 11, 7, 3, W, 1); k.orb(3, 8, 5, 5, ROOM.mint, 4, 1); shadeOn(k, 5.5, 1, [5, 5, 7, 7, 7, 9, 9], on);
    // 읽다 둔 책
    k.P(10, 12, 4, 1, ROOM.clay[3]); k.P(10, 13, 4, 1, RAMP.cloth[3]); k.P(10, 14, 4, 1, ROOM.clay[1]);
    k.under.push([4, 24, 8, H - 26]);
  },
  closet(k, H) {
    const W = RAMP.plank, G = ROOM.rose;
    // 위에 얹은 모자 상자 · 개어 둔 이불
    k.box(4, 1, 9, 5, G, 2); k.P(4, 1, 9, 2, G[3]); k.P(8, 1, 2, 5, RAMP.cloth[4]); k.puff(17, 1, 11, 3, ROOM.quilt, 3, 1); k.puff(16, 3, 13, 3, ROOM.sage, 2.6, 1);
    k.box(0, 5, 32, 4, W, 3); k.P(1, 9, 30, 1, W[0]); k.box(1, 10, 30, H - 14, W, 2);
    for (const p of [2, 16]) { k.P(p, 11, 14, 15, W[1]); k.box(p, 11, 14, 15, W, 3); k.well(p + 2, 13, 10, 11, W, 2); k.dots(p + 4, 15, ['.a..b.', 'aabbbc', '.abbc.', '..bc..'], { a: G[4], b: G[3], c: G[2] }, 1); k.P(p + 4, 20, 6, 1, W[1]); k.P(p + 5, 22, 4, 1, W[1]); }
    for (const p of [14, 17]) { k.px(p, 18, ROOM.brass[3]); k.px(p, 19, ROOM.brass[2]); k.px(p, 20, ROOM.brass[0]); }
    drawerOn(k, 2, 26, 14, 7, W, 3, [8, 29]); drawerOn(k, 16, 26, 14, 7, W, 3, [23, 29]);
    for (const p of [2, 27]) k.P(p, H - 4, 3, 2, W[0]); k.under.push([5, H - 4, 22, 2]);
  },
  dresser(k, H) {
    const W = RAMP.cloth, B = ROOM.brass, G = RAMP.glass;
    k.disc(8, 0, 16, 18, B, (u, v) => 3.2 - u - v); k.disc(10, 2, 12, 14, G, (u, v) => (u + v > 0.65 ? 2 : 3)); for (let j = 0; j < 7; j++) { k.raw(k.at(10, 12) + 8 - j, 4 + j, G[4]); if (j < 6) k.raw(k.at(10, 12) + 7 - j, 4 + j, G[4]); if (j > 1) k.raw(k.at(10, 12) + 11 - j, 6 + j, G[4]); } k.dots(13, 0, HEART.slice(0, 3), heartOf(ROOM.rose), 1);
    for (const p of [2, 27]) k.post(p, 26, 3, H - 28, W, 3, 0.6);
    k.grad(1, 15, 30, 4, W, 4, 3); k.P(1, 19, 30, 1, W[0]); k.box(1, 20, 30, 7, W, 3); for (const p of [2, 22]) drawerOn(k, p, 20, 8, 7, W, 3, [p + 4, 22]); drawerOn(k, 10, 20, 12, 5, W, 3, [15, 22]);
    // 향수병 · 꽃병 · 보석 상자
    k.px(4, 10, B[3]); k.P(3, 11, 3, 5, ROOM.rose[2]); k.px(3, 12, ROOM.rose[4]); k.P(6, 13, 2, 3, ROOM.quilt[3]); k.px(6, 12, B[2]);
    k.box(24, 12, 6, 4, RAMP.wood, 2); k.P(24, 13, 6, 1, RAMP.wood[0]); k.px(27, 13, B[4]);
    k.under.push([5, 27, 22, H - 29]);
  },
  armchair(k, H) {
    const S = ROOM.rose;
    k.puff(1, 0, 14, 17, S, 1.6, 4); k.P(3, 4, 10, 10, S[1]); k.puff(3, 2, 10, 12, S, 2.6, 3); for (const p of [5, 10]) { k.px(p, 6, S[1]); k.px(p, 5, S[4]); } k.P(7, 9, 2, 1, S[1]); k.P(7, 8, 2, 1, S[4]);
    k.P(3, 14, 10, 1, S[0]); k.puff(3, 15, 10, 6, S, 3, 1); k.P(3, 20, 10, 1, S[1]); k.grad(3, 21, 10, 3, S, 2, 1.8);
    for (const p of [0, 12]) { k.P(p, 11, 4, 13, S[0]); k.puff(p, 9, 4, 15, S, 2.1, 1); k.P(p + 1, 9, 2, 1, S[4]); k.P(p, 13, 4, 1, S[1]); }
    k.P(1, 23, 14, 1, S[0]); for (const p of [2, 12]) k.box(p, 24, 2, H - 26, ROOM.walnut, 2);
    k.under.push([4, 24, 8, H - 26]);
  },
  fireplace(k, H, on) {
    const B = ROOM.clay, N = RAMP.wood, T = RAMP.stone, E = ROOM.walnut;
    // 벽돌 몸
    k.P(1, 8, 30, H - 12, B[0]);
    for (let r = 0; r < 7; r++) for (let X = 1 - (r & 1 ? 3 : 0); X < 31; X += 6) { const a = Math.max(1, X), b = Math.min(31, X + 5), q = (r * 5 + X * 3 + 60) % 7; if (b > a) { k.P(a, 9 + r * 4, b - a, 3, B[q < 2 ? 2 : 1]); k.P(a, 9 + r * 4, b - a, 1, B[q < 2 ? 3 : 2]); } }
    // 아궁이 — 돌 아치 안이 어둡다
    for (let X = 7; X < 25; X++) { const t = (X - 15.5) / 9, y = 14 + Math.round(4 * t * t); k.P(X, y - 2, 1, H - 2 - y, T[X % 4 ? 2 : 1]); k.px(X, y - 2, T[3]); if (X > 8 && X < 23) k.P(X, y + 1, 1, H - 7 - y, PAL.brown01); }
    if (on) {
      k.disc(9, 18, 14, 16, B, (u, v) => (v > -0.2 ? 1.2 - Math.abs(u) : 0));
      const Fl = ['.....a.....', '..a..b..a..', '..b.bbb.b..', '.bb.bcb.bb.', '.bcbcccbcb.', 'bbcccdcccbb', 'bccdddddccb', 'bccddedddcb', '.bcdeeedcb.'], F = { a: RAMP.citrus[1], b: RAMP.citrus[2], c: RAMP.coin[2], d: RAMP.coin[3], e: RAMP.coin[4] };
      k.dots(10, 21, Fl, F);
    }
    for (const [X, Y, w] of on ? [[10, 30, 12]] : [[10, 30, 12], [11, 27, 5], [16, 27, 5], [13, 24, 5]]) { k.P(X, Y, w, 3, E[1]); k.P(X, Y, w, 1, E[on ? 4 : 3]); k.P(X, Y + 2, w, 1, E[0]); k.px(X, Y + 1, N[3]); k.px(X + w - 1, Y + 1, N[2]); }
    if (on) for (const a of [12, 15, 19]) k.px(a, 31, RAMP.citrus[2]);
    k.box(0, H - 5, 32, 3, T, 2); for (const a of [8, 16, 24]) k.P(a, H - 4, 1, 2, T[0]);
    // 선반 — 화분 · 액자 · 촛대
    k.grad(0, 4, 32, 3, N, 4, 2.6); k.P(0, 7, 32, 1, N[1]); k.P(1, 8, 30, 1, N[0]);
    leafOn(k, 3, 0, 5, 3, [[2, 1]]); k.box(4, 2, 3, 3, ROOM.mint, 2); k.box(13, 0, 6, 5, ROOM.brass, 2); k.P(14, 1, 4, 3, RAMP.cloth[3]); k.px(15, 2, ROOM.rose[1]); k.px(16, 2, ROOM.rose[1]);
    k.P(25, 1, 2, 3, RAMP.cloth[3]); k.P(24, 4, 4, 1, ROOM.brass[3]); k.px(25, 0, on ? RAMP.coin[3] : E[0]);
  },
  cabinet(k, H) {
    const N = ROOM.walnut, C = RAMP.cloth, Q = ROOM.quilt, B = ROOM.brass;
    k.box(0, 1, 48, 3, N, 3); k.P(1, 4, 46, 1, N[0]); k.box(1, 5, 46, H - 9, N, 2);
    for (let d = 0; d < 3; d++) {
      const X = 2 + d * 15; k.P(X, 6, 14, 15, N[3]); k.P(X + 1, 7, 12, 13, PAL.brown01); k.P(X + 1, 13, 12, 1, N[3]); k.P(X + 1, 19, 12, 1, N[2]);
      if (d !== 1) for (const a of [X + 1, X + 8]) k.dots(a, 8, ['.aaa.', 'aaeab', 'aeqeb', 'aaeab', '.bbb.'], { a: C[3], b: C[1], e: Q[2], q: ROOM.honey[2] }, 1);
      else { k.orb(X + 3, 8, 7, 5, ROOM.rose, 3.8, 1.6); k.P(X + 6, 7, 2, 1, B[3]); k.px(X + 2, 9, ROOM.rose[2]); k.px(X + 1, 8, ROOM.rose[2]); k.px(X + 10, 9, ROOM.rose[1]); k.px(X + 11, 10, ROOM.rose[1]); k.px(X + 10, 11, ROOM.rose[1]); }
      for (const a of [2, 6, 10]) { const V = [ROOM.honey, ROOM.sage, C][((a - 2) / 4 + d) % 3]; k.P(X + a, 16, 3, 3, V[2]); k.sides(X + a, 16, 3, 3, V[3], V[1]); k.P(X + a, 15, 3, 1, V[4]); }
      drawerOn(k, X, 24, 14, H - 29, N, 2, [X + (d === 0 ? 11 : d === 2 ? 2 : 7), 27]);
    }
    k.grad(0, 21, 48, 2, N, 4, 3); k.P(1, 23, 46, 1, N[0]);
    for (const p of [2, 43]) k.P(p, H - 4, 3, 2, N[1]); k.under.push([5, H - 4, 38, 2]);
  },
  gramophone(k, H) {
    const B = ROOM.brass, W = RAMP.wood, I = RAMP.iron;
    for (const p of [2, 12]) k.post(p, 24, 2, H - 26, W, 2, 0.6);
    k.box(1, 18, 14, 7, W, 2); k.well(3, 20, 10, 4, W, 2); k.P(7, 21, 2, 2, B[3]); k.grad(1, 15, 14, 3, W, 4, 2.8); k.disc(2, 14, 9, 4, I, 1); k.P(4, 15, 3, 1, I[3]); k.P(6, 16, 2, 1, ROOM.clay[2]);
    // 나팔 — 한쪽으로 벌어진 놋쇠 나팔과 굽은 목
    k.P(13, 11, 2, 5, B[2]); k.sides(13, 11, 2, 5, B[3], B[1]); k.P(10, 14, 3, 1, B[1]);
    for (let X = 4; X < 15; X++) { const n = (X - 4) / 10, c = 6 + n * 4.4, a = 6.4 * (1 - n) ** 1.6 + 1.1; for (let Y = Math.max(0, Math.ceil(c - a)); Y <= c + a; Y++) { const q = (Y - c) / a; k.px(X, Y, B[q < -0.55 ? 4 : q < 0.05 ? 3 : q < 0.6 ? 2 : 1]); } }
    for (const [X, Y, n] of [[6, 3, 4], [7, 6, 5], [6, 10, 4]]) k.P(X, Y, n, 1, B[1]);
    k.disc(0, 0, 7, 13, B, (u, v, i, j) => (v > 0.6 ? 2 : 4) - (j % 3 === 2 ? 1 : 0)); k.disc(1, 1, 5, 11, B, (u, v) => (v > 0.2 ? 2 : 1)); k.disc(2, 2, 3, 9, B, 0); k.P(3, 4, 1, 5, PAL.outline);
    k.px(15, 21, B[2]); k.px(15, 20, B[3]);
  },
  sink(k) {
    const C = RAMP.plaster, S = ROOM.steel, M = ROOM.mint;
    counterOn(k, 32, M); for (const p of [2, 16]) drawerOn(k, p, 12, 14, 10, M, 2, [p === 2 ? 13 : 18, 14]);
    k.grad(0, 4, 32, 6, C, 3.7, 3); k.P(0, 10, 32, 1, C[1]); k.P(0, 4, 32, 1, C[4]);
    k.P(3, 5, 13, 5, S[1]); k.grad(4, 6, 11, 3, S, 1, 2.4, 0); k.P(4, 9, 11, 1, S[3]); k.P(6, 7, 4, 1, RAMP.water[4]); k.px(11, 7, PAL.white); k.px(12, 8, RAMP.water[4]);
    k.P(11, 1, 3, 5, S[2]); k.sides(11, 1, 3, 5, S[4], S[1]); k.P(8, 0, 5, 1, S[4]); k.P(7, 1, 4, 1, S[2]); k.P(7, 2, 2, 1, S[1]); k.late.push(() => { k.P(7, 3, 1, 4, RAMP.water[4]); k.P(8, 3, 1, 3, RAMP.water[3]); }); k.P(14, 3, 2, 1, ROOM.clay[2]);
    // 그릇 걸이 · 행주
    k.P(19, 7, 11, 2, RAMP.wood[1]); k.P(19, 7, 11, 1, RAMP.wood[3]); for (const p of [20, 23, 26]) { k.disc(p, 1, 4, 7, RAMP.cloth, (u) => 3.4 - u); k.P(p + 1, 3, 1, 3, ROOM.quilt[3]); }
    k.P(6, 12, 5, 6, RAMP.cloth[3]); k.P(6, 15, 5, 1, ROOM.clay[2]); k.P(6, 17, 5, 1, ROOM.clay[2]); k.P(10, 12, 1, 6, RAMP.cloth[1]);
  },
  cooktop(k) {
    const I = RAMP.iron, S = ROOM.steel, P = ROOM.clay;
    counterOn(k, 16, S); k.P(1, 12, 14, 3, S[3]); for (const a of [3, 6, 9, 12]) { k.px(a, 13, I[1]); k.px(a, 12, I[3]); }
    k.box(2, 15, 12, 7, I, 2); k.P(3, 15, 10, 1, S[4]); k.P(4, 17, 8, 4, I[0]); k.P(5, 18, 3, 1, I[3]); k.px(5, 19, I[3]);
    k.grad(0, 4, 16, 6, I, 2.6, 1.8); k.P(0, 10, 16, 1, I[0]); k.disc(1, 5, 6, 4, I, 0); k.P(2, 6, 4, 2, RAMP.citrus[1]); k.P(3, 6, 2, 1, RAMP.citrus[2]);
    // 냄비
    k.P(7, 3, 8, 6, P[0]); k.post(7, 3, 8, 6, P, 3, 0.8); k.P(6, 4, 10, 1, P[0]); k.P(7, 1, 8, 1, P[3]); k.P(7, 2, 8, 1, P[2]); k.P(10, 0, 2, 1, I[1]); k.P(7, 3, 8, 1, P[0]);
  },
  fridge(k, H) {
    const M = ROOM.mint, S = ROOM.steel;
    k.puff(1, 0, 14, H - 3, M, 2, 2); k.P(2, 1, 12, 2, M[4]); k.P(1, 4, 14, 1, M[1]);
    k.box(1, 5, 14, 9, M, 2); k.P(1, 14, 14, 1, M[0]); k.box(1, 15, 14, H - 19, M, 2); k.P(2, H - 4, 12, 1, M[0]); for (const p of [2, 11]) k.P(p, H - 3, 3, 1, RAMP.iron[1]);
    k.P(12, 8, 1, 5, S[4]); k.P(13, 8, 1, 5, S[0]); k.P(12, 17, 1, 8, S[4]); k.P(13, 17, 1, 8, S[0]);
    // 붙여 둔 쪽지 · 자석
    k.P(3, 18, 5, 6, RAMP.cloth[4]); k.P(3, 23, 5, 1, RAMP.cloth[1]); k.P(4, 20, 3, 1, ROOM.quilt[2]); k.P(4, 22, 2, 1, ROOM.quilt[2]); k.px(5, 18, RAMP.apple[2]);
    k.px(4, 8, RAMP.apple[2]); k.px(5, 8, RAMP.apple[1]); k.px(7, 10, RAMP.coin[2]); k.px(4, 11, ROOM.quilt[1]); k.P(8, 7, 2, 2, ROOM.rose[2]);
  },
  dining_chair(k, H) {
    const W = RAMP.plank;
    for (const p of [2, 12]) { k.post(p, 1, 2, H - 4, W, 3.2, 1.4); k.px(p, 0, W[4]); k.px(p + 1, 0, W[3]); }
    for (let i = 4; i < 12; i++) k.post(i, 2, 1, 12, W, i % 3 === 1 ? 2.6 : i % 3 === 2 ? 1 : 0, 0); k.P(4, 4, 8, 9, W[0]); for (const p of [5, 8, 11]) k.P(p - 1, 4, 1, 9, W[3]);
    k.box(3, 1, 10, 3, W, 3); k.box(3, 12, 10, 2, W, 2);
    k.P(1, 15, 14, 7, W[1]); k.puff(1, 14, 14, 7, RAMP.cloth, 3, 2); k.P(1, 18, 14, 1, ROOM.clay[2]); k.P(2, 20, 12, 1, ROOM.clay[2]); k.P(1, 19, 14, 1, ROOM.clay[4]); for (const a of [3, 7, 11]) k.P(a, 19, 2, 1, ROOM.clay[2]);
    k.box(1, 21, 14, 2, W, 2); for (const p of [1, 12]) k.post(p, 22, 3, H - 24, W, 3, 1);
    k.under.push([4, 23, 8, H - 25]);
  },
  curtain(k) {
    const W = RAMP.cloth, S = ROOM.rose, B = ROOM.brass;
    k.box(6, 3, 20, 17, W, 3); k.P(8, 5, 16, 12, PAL.blue19); k.P(8, 11, 16, 3, PAL.blue26); k.P(10, 7, 5, 1, PAL.white); k.P(9, 8, 7, 1, PAL.white); k.P(19, 9, 4, 1, PAL.white); k.P(8, 14, 16, 3, RAMP.greens[2]); k.P(8, 14, 5, 1, RAMP.greens[3]); k.P(17, 14, 5, 1, RAMP.greens[3]);
    k.P(15, 4, 2, 14, W[3]); k.P(8, 10, 16, 1, W[3]); k.P(8, 11, 16, 1, W[0]); k.P(5, 18, 22, 2, W[3]); k.P(5, 20, 22, 1, W[0]);
    // 양쪽으로 묶은 천 — 주름은 세로줄
    for (const [X, inner] of [[0, 1], [23, 0]]) for (let y = 2; y < 21; y++) { const w = y < 13 ? 9 - Math.round(((y - 2) / 11) * 4) : y === 13 ? 4 : 5 + Math.round((y - 13) / 4), x0 = inner ? X : X + 9 - w; for (let i = 0; i < w; i++) k.px(x0 + i, y, S[clamp([2, 3, 2, 1][(i + (inner ? 0 : 1)) % 4] + (y < 4 ? -1 : 0), 0, 4)]); if (y === 13) k.P(x0, y, w, 1, B[3]); }
    k.P(0, 1, 32, 1, B[3]); k.P(0, 2, 32, 1, B[0]); for (const p of [0, 30]) k.orb(p, 0, 2, 3, B, 4, 1.6);
  },
  mirror(k) {
    const B = ROOM.brass, G = RAMP.glass;
    k.disc(1, 0, 14, 18, B, (u, v) => (u + v < -0.3 ? 4 : u + v < 0.7 ? 3 : 2)); k.disc(3, 2, 10, 14, G, (u, v) => (u + v > 0.55 ? 2 : 3));
    for (let j = 0; j < 7; j++) { k.raw(9 - j, 5 + j, G[4]); if (j < 6) k.raw(10 - j, 5 + j, G[4]); if (j > 1) k.raw(13 - j, 7 + j, G[4]); }
    k.dots(5, 0, ['.a.ab.', 'abbabc', '.bc.c.'], { a: ROOM.rose[3], b: ROOM.rose[2], c: ROOM.rose[1] }, 1);
  },
  wreath(k) {
    // 잎으로 엮은 고리 — 잎마다 밝은 끝과 짙은 뿌리
    k.disc(0, 0, 16, 15, LEAF, (u, v) => (Math.hypot(u, v) > 0.42 ? (u + v < -0.2 ? 2 : u + v < 0.6 ? 1 : 0) : null));
    for (let a = 0; a < 22; a++) { const t = (a / 22) * Math.PI * 2, n = a & 1 ? 6.2 : 4.4, X = Math.round(7.5 + Math.cos(t) * n), Y = Math.round(7 + Math.sin(t) * n), v = Math.cos(t) * (k.r ? -1 : 1) + Math.sin(t) < 0.3 ? 1 : 0; k.P(X - 1, Y, 2, 1, LEAF[2 + v]); k.px(X, Y - 1, LEAF[3 + v]); k.px(X, Y + 1, LEAF[0]); }
    const BL = ['.a.', 'aya', '.a.'];
    for (const [X, Y, c] of [[2, 1, ROOM.rose[2]], [11, 2, RAMP.cloth[4]], [12, 8, ROOM.rose[2]], [0, 7, RAMP.cloth[4]]]) k.dots(X, Y, BL, { a: c, y: RAMP.coin[2] });
    const A = RAMP.awning; k.dots(4, 11, ['aab.bbc', 'abbkbbc', '.bb.cc.', '.b...c.'], { a: A[4], b: A[3], c: A[1], k: A[0] });
  },
  string_lights(k, H, on) {
    const at = (X) => 1 + Math.round(5 * Math.sin((((X % 16) + 0.5) / 16) * Math.PI)), T = [ROOM.rose, ROOM.mint, ROOM.honey];
    [2, 7, 12, 17, 22, 27].forEach((X, i) => {
      const y = at(X + 1) + 1, C = T[i % 3], [a, b, c, d] = on ? [PAL.white, C[4], C[3], C[2]] : [C[3], C[1], C[1], C[0]];
      k.P(X + 1, y, 1, 1, ROOM.brass[1]); k.dots(X, y + 1, ['.b.', 'abc', 'bbc', 'bcd'], { a, b, c, d }, 1);
    });
    k.late.push(() => { for (let X = 0; X < 32; X++) k.px(X, at(X), ROOM.walnut[1]); for (const p of [0, 15, 16, 31]) k.px(p, 0, ROOM.brass[2]); });
  },
  round_rug(k) {
    const A = ROOM.sage, C = RAMP.cloth, B = ROOM.rose;
    k.disc(1, 1, 30, 29, A, 1);
    k.disc(1, 1, 30, 29, A, (u, v) => { const n = Math.hypot(u, v); return n > 0.88 ? ((Math.floor(Math.atan2(v, u) * 9) & 1) ? 1 : 2) : null; });
    k.disc(3, 3, 26, 25, C, (u, v, i, j) => 2.8 + (j & 1 ? 0.25 : -0.2)); k.disc(7, 7, 18, 17, A, (u, v, i, j) => 2.4 + (j & 1 ? 0.3 : -0.2)); k.disc(9, 9, 14, 13, C, (u, v, i, j) => 2.9 + (j & 1 ? 0.25 : -0.2));
    k.disc(12, 12, 8, 7, B, 2); k.disc(14, 14, 4, 3, ROOM.honey, 3); for (let a = 0; a < 12; a++) { const t = (a / 12) * Math.PI * 2; k.P(Math.round(15 + Math.cos(t) * 10.4), Math.round(15 + Math.sin(t) * 10), 2, 1, B[a & 1 ? 2 : 1]); }
  },
  runner(k) {
    const A = ROOM.quilt, C = RAMP.cloth;
    weave(k, 2, 2, 60, 11, A, 1.1); weave(k, 4, 3, 56, 9, C, 3); weave(k, 5, 4, 54, 7, A, 1.8);
    for (let p = 8; p < 57; p += 8) { k.P(p - 1, 6, 2, 3, C[3]); k.P(p - 2, 7, 4, 1, C[4]); if (p < 56) k.P(p + 3, 5, 2, 5, A[3]); }
    fringe(k, 64, 2, 11);
  },
  checker_mat(k) {
    const A = ROOM.honey, C = RAMP.cloth;
    k.fill(1, 1, 30, 29, A, (i, j) => 1.8 + (i === 0 || j === 0 ? 0.8 : 0) - (i === 29 || j === 28 ? 0.8 : 0));
    for (let a = 0; a < 7; a++) for (let b = 0; b < 7; b++) { const R3 = (a + b) & 1 ? A : C; k.fill(2 + a * 4, 2 + b * 4, 4, b > 5 ? 3 : 4, R3, (i, j) => ((a + b) & 1 ? 2.2 : 3) + (j & 1 ? 0.25 : -0.15)); }
  },
  big_rug(k) {
    const A = ROOM.rose, C = RAMP.cloth, G = ROOM.honey;
    weave(k, 2, 1, 60, 45, A, 1.1); weave(k, 4, 3, 56, 41, C, 3); weave(k, 5, 4, 54, 39, A, 1.9); weave(k, 9, 8, 46, 31, C, 2.7); weave(k, 10, 9, 44, 29, C, 2);
    for (let i = 6; i < 58; i += 4) { k.P(i, 6, 2, 1, C[3]); k.P(i, 40, 2, 1, C[3]); } for (let j = 10; j < 38; j += 4) { k.P(7, j, 1, 2, C[3]); k.P(56, j, 1, 2, C[3]); }
    k.disc(17, 12, 30, 23, A, (u, v, i, j) => 1.9 + (j & 1 ? 0.2 : -0.2)); k.disc(19, 14, 26, 19, C, (u, v, i, j) => 2.8 + (j & 1 ? 0.2 : -0.2)); k.disc(23, 16, 18, 15, A, (u, v, i, j) => 1.9 + (j & 1 ? 0.2 : -0.2)); k.disc(27, 19, 10, 9, G, 3); k.dots(29, 21, HEART, heartOf(A), 1);
    for (const [a, b] of [[12, 11], [47, 11], [12, 32], [47, 32]]) { k.P(a + 1, b, 3, 5, A[2]); k.P(a, b + 1, 5, 3, A[2]); k.P(a + 1, b + 1, 3, 3, G[3]); k.px(a + 2, b + 2, A[1]); }
    fringe(k, 64, 1, 45);
  },
  moon_lamp(k, H, on) {
    const W = RAMP.wood, S = on ? RAMP.glow : RAMP.cloth, m = on ? 1 : 0;
    k.disc(2, H - 7, 12, 5, W, (u) => (u < -0.3 ? 3 : u < 0.5 ? 2 : 1)); k.disc(4, H - 7, 8, 3, W, (u) => (u < 0 ? 4 : 3)); k.P(7, 14, 2, 4, W[1]);
    k.disc(0, 2, 16, 14, W, (u, v) => (v > 0.3 ? (u < 0 ? 2 : 1) : null));
    // 둥근 달 — 왼쪽 위가 밝고 오른쪽 아래로 초승 그늘, 크기 다른 분화구 넷
    k.disc(1, 0, 14, 14, S, (u, v) => (u * u + v * v > 0.98 ? null : Math.hypot(u + 0.34, v + 0.34) > 1.06 ? 1 + m : Math.hypot(u - 0.24, v - 0.24) > 1.02 ? 3 + m : 2 + m));
    for (const [a, b, w, h] of [[8, 3, 4, 4], [3, 7, 3, 3], [8, 10, 2, 2], [5, 4, 2, 2]]) k.disc(a, b, w, h, S, 1 + m);
  },
  paper_lamp(k, H, on) {
    const N = ROOM.walnut, S = on ? RAMP.glow : ROOM.paper;
    k.P(3, 1, 10, 22, N[1]); k.fill(4, 3, 8, 18, S, (i, j) => (on ? 4.2 - Math.hypot((i - 3.2) / 4, (j - 8) / 8) * 1.7 : 3.2 - i * 0.2 - j * 0.04));
    // 종이에 그린 가지와 꽃
    for (const [a, b] of [[5, 19], [5, 18], [6, 17], [6, 16], [7, 15], [7, 14], [8, 13], [8, 12], [9, 11], [6, 14], [5, 13]]) k.px(a, b, N[2]);
    for (const [a, b] of [[9, 9], [4, 11], [9, 14]]) { k.P(a, b, 2, 2, ROOM.rose[1]); k.px(a, b, ROOM.rose[2]); }
    for (const y of [2, 21]) { k.P(2, y, 12, 1, N[3]); k.P(2, y + 1, 12, 1, N[1]); } for (const p of [3, 12]) k.post(p, 1, 1, H - 3, N, 3, 3); k.P(5, 0, 6, 2, N[2]); k.P(5, 0, 6, 1, N[3]); k.P(4, 6, 8, 1, N[2]); k.P(7, 3, 1, 3, N[2]); k.P(8, 3, 1, 3, N[2]);
    k.under.push([4, 23, 8, H - 25]);
  },
  candles(k, H, on) {
    const B = ROOM.brass, C = RAMP.cloth;
    k.disc(3, H - 6, 10, 4, B, (u) => (u < -0.2 ? 3 : u < 0.5 ? 2 : 1)); k.disc(5, H - 7, 6, 3, B, (u) => (u < 0 ? 4 : 2)); k.post(7, 10, 2, H - 16, B, 3.4, 1.4); k.P(6, 17, 4, 1, B[3]); k.P(6, 18, 4, 1, B[0]);
    k.P(3, 14, 10, 1, B[2]); k.P(3, 15, 10, 1, B[0]); for (const p of [2, 12]) { k.P(p, 12, 2, 3, B[2]); k.P(p - 1, 12, 4, 1, B[3]); } k.P(6, 10, 4, 1, B[3]);
    for (const [X, y, h] of [[2, 7, 5], [7, 4, 6], [12, 7, 5]]) {
      k.P(X, y, 2, h, C[3]); k.sides(X, y, 2, h, C[4], C[1]);
      k.late.push(() => { if (!on) { k.px(X, y - 1, RAMP.iron[2]); return; } k.P(X, y - 2, 2, 2, RAMP.citrus[2]); k.raw(k.at(X, 2), y - 2, RAMP.coin[4]); k.raw(k.at(X, 2), y - 1, RAMP.coin[3]); k.px(X, y - 3, RAMP.citrus[3]); });
    }
  },
  wall_lamp(k, H, on) {
    const B = ROOM.brass, S = on ? RAMP.glow : RAMP.cloth;
    // 벽에 박은 놋쇠 판에서 굽은 팔이 나와 종 모양 갓을 받친다 — 판 · 팔 · 갓 테가 한 재료로 이어진다
    k.fill(12, 4, 4, 12, B, (i, j) => ((i === 0 || i === 3) && (j === 0 || j === 11) ? null : i === 0 ? 4 : j === 11 || i === 3 ? 1 : j === 0 ? 3 : 2), 0); k.px(13, 6, B[0]); k.px(13, 13, B[0]);
    k.dots(3, 9, ['ddddd....', '.aab.....', '.ab....ee', '.ab...eec', '.aab.eec.', '..eeeec..', '...ccd...'], { a: B[k.r ? 3 : 4], b: B[k.r ? 4 : 3], e: B[4], c: B[3], d: B[1] });
    k.fill(0, 1, 11, 7, S, (i, j) => { const h = [2, 3, 3, 4, 4, 5, 5][j]; if (Math.abs(i - 5) > h) return null; return on ? 4.5 - Math.hypot((i - 4) / 5, (j - 3.6) / 5) * 2.4 : 3.4 - i * 0.16 - j * 0.05; }, 0.05);
    for (const [X, Y, w] of [[3, 0, 5], [0, 8, 11]]) { k.P(X, Y, w, 1, B[3]); k.sides(X, Y, w, 1, B[4], B[2]); }
  },
};
// 그림 굽기 — 그리기 → 테두리 → 술(late) → 그늘. 꺼진 그림(off)은 빛나는 가구에만 따로 있다
function furnCanvas(f, r, off) {
  const W = f.w * 16, H = f.h * 16 + f.up, [c, x] = mk(W + 2, H + 2), k = brush(x, W, r);
  DRAW[f.id](k, H, !off);
  rim(c); for (const fn of k.late) fn();
  return ground(c, f.layer === 'floor' ? 2 : f.layer === 'wall' ? H : 7, k.under.map(([X, Y, w, h]) => [k.at(X, w) + 1, Y + 1, w, h]));
}
// 밤에 빛나는 것 — 그림 안 불꽃 · 갓 가운데 [x, y](붓 좌표)와 번지는 반지름
const GLOW = {
  lamp: [8, 7, 46], nightstand: [6, 4, 38], fireplace: [16, 26, 60], string_lights: [19, 7, 42],
  moon_lamp: [8, 7, 44], paper_lamp: [8, 11, 44], candles: [8, 2, 38], wall_lamp: [5, 5, 40],
};
// 빛 자리 [dx, dy, 반지름] — 가구 왼쪽 위 칸의 모서리에서 잰 점(px). 안 빛나는 가구는 null
export function furnLight(id, r) { const g = GLOW[id], f = FURN_BY[id]; return g ? [r ? f.w * 16 - g[0] : g[0], g[1] - f.up, g[2]] : null; }
export function furnSprite(id, r, off = false) {
  const dark = off && id in GLOW, key = id + (r ? 1 : 0) + (dark ? 'x' : ''); let s = ART.furn.get(key);
  if (!s) { s = furnCanvas(FURN_BY[id], r ? 1 : 0, dark); ART.furn.set(key, s); }
  return s;
}
