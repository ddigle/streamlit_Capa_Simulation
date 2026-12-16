// Purpose: 텃밭마을 장면 — 마을(광장과 남쪽 놀이 마당)을 짓고(앉는 자리 표 포함 — 농장 · 집 안은 scenes/) 장면 짓기 도우미를 내고 땅을 굽고, 보이는 농장 · 집의 단계에 장면을 맞추고, 길 찾기 · 장면 옮기기 · 장면 안 쓸 거리(가게 · 게시판 · 우편함 · 출하 상자)를 맡는다.
import { PAL, RAMP } from './palette.js';
import { $, clamp, mulberry32 } from './base.js';
import { ART, bareOver, NET, S, SC, tellParts, UI } from './state.js';
import { snapCamera, ACT_KINDS } from './draw.js';
import { netTick, nameOf } from './net.js';
import { toggleSide } from './ui.js';
import { safeSpot, unstick, faceTo } from './input.js';
import { chk, kit, mk, R } from './art/kit.js';
import { SIZE } from './art/objects.js';
import { pFloor, pSide, pWall } from './art/furniture.js';
import { cancelHold } from './feats/deco.js';
import { checkSeat } from './feats/sit.js';
import { benchSeats, rimSeats, stoolSeats, swingSeats } from './rules/pose.js';
import { lookShirt } from './rules/look.js';
import { fieldOf } from './rules/farm.js';
import { doorFront, houseSolid } from './rules/house.js';
import { decHerd } from './rules/herd.js';
import { VILLAGE, FARM_WAYS } from './rules/stages.js';

import { buildFarm } from './scenes/farm.js';
import { buildHouse } from './scenes/house.js';

export { buildFarm, buildHouse };

// ---- 땅 칸 ----------------------------------------------------------------
export const G = { GRASS: 0, PATH: 1, STONE: 2, WATER: 3, FIELD: 4, FLOOR: 5, WALL: 6, SIDE: 7, VOID: 8, MAT: 9 };
const TURF = RAMP.grass, DIRT = RAMP.dirt, PAVE = RAMP.pave, POND = RAMP.water;
const r16 = (r) => (r() * 16) | 0;
// 한 칸(16×16)을 점마다 정한 색으로 — 같은 색이 이어지면 한 번에 칠한다. at(가로, 세로) 가 빈 값이면 그대로 둔다
function cell(x, px, py, at) {
  for (let j = 0; j < 16; j++) for (let i = 0, n = 1; i < 16; i += n, n = 1) {
    const col = at(i, j); if (!col) continue;
    while (i + n < 16 && at(i + n, j) === col) n++;
    R(x, px + i, py + j, n, 1, col);
  }
}
// 풀밭 바탕 — 장면 전체를 한 색으로 칠하고, 조금 밝거나 어두운 얼룩을 가장자리 바둑 섞기로 얹는다. 길 · 광장 · 물은 그 위에 칸마다 덮는다
// 얼룩 자리도 난수 차례가 줄 수에 묶여 있어, 마을은 광장 줄과 마당 줄에 따로 뿌린다
function pMeadow(x, sc) {
  R(x, 0, 0, sc.w * 16, sc.h * 16, TURF[2]);
  const cut = sc.id === 'v' ? VILLAGE.yard : sc.h;
  pShades(x, sc.w, 0, cut, sc.w * 613 + 29);
  if (cut < sc.h) pShades(x, sc.w, cut, sc.h - cut, sc.w * 613 + 31);
}
function pShades(x, w, y0, rows, seed) {
  const r = mulberry32(seed);
  for (let n = Math.round((w * rows) / 13); n > 0; n--) {
    const cx = (r() * w * 16) | 0, cy = y0 * 16 + ((r() * rows * 16) | 0), ry = 3 + ((r() * 6) | 0), rx = ry + 5 + ((r() * 9) | 0), col = r() < 0.6 ? PAL.grassSun : PAL.grassShade;
    for (let dy = -ry; dy <= ry; dy++) {
      const h = Math.floor(rx * Math.sqrt(1 - (dy / (ry + 0.5)) ** 2)), Y = cy + dy;
      R(x, cx - h + 3, Y, Math.max(0, h * 2 - 5), 1, col);
      for (const X of [cx - h, cx - h + 1, cx - h + 2, cx + h - 2, cx + h - 1, cx + h]) if (chk(X, Y)) R(x, X, Y, 1, 1, col);
    }
  }
}
// 풀 포기 — a 잎끝(밝음) · b 잎 · c 밑동
const TUFTS = [['.a...a.', '.ba.ab.', '..bcb..'], ['a.a', 'bcb'], ['..a..', 'a.b.a', '.bcb.']];
const TUFT_LEG = { a: 'grass.3', b: 'grass.1', c: 'grass.0' };
function pGrass(x, px, py, r, field) {
  if (field) { R(x, px, py, 16, 16, PAL.field); for (let i = 0; i < 3; i++) R(x, px + r16(r), py + r16(r), 1 + (i & 1), 1, PAL.brown42); }
  for (let i = 0; i < 4; i++) R(x, px + r16(r), py + r16(r), 1, 1, TURF[1]);
  for (let i = 0; i < 2; i++) R(x, px + r16(r), py + r16(r), 1, 1, TURF[3]);
  const tuft = TUFTS[(r() * 4) | 0]; // 넷째는 빈칸 — 네 칸에 셋 안팎만 풀 포기를 둔다
  if (tuft) kit(x).dots(px + ((r() * (16 - tuft[0].length)) | 0), py + 2 + ((r() * 10) | 0), tuft, TUFT_LEG);
}
const PETALS = [RAMP.cloth, RAMP.coin, RAMP.blossom, RAMP.berry];
function pFlowers(x, px, py, r) {
  const n = 1 + ((r() * 3) | 0);
  for (let i = 0; i < n; i++) {
    const fx = px + 3 + ((r() * 10) | 0), fy = py + 3 + ((r() * 8) | 0), c = PETALS[(r() * 4) | 0], hi = c === RAMP.berry ? 4 : 3;
    R(x, fx, fy + 2, 1, 3, RAMP.leaf[1]); R(x, fx + 1, fy + 3, 1, 1, RAMP.leaf[3]); R(x, fx - 1, fy + 4, 3, 1, TURF[0]);
    R(x, fx, fy - 1, 1, 1, c[hi]); R(x, fx - 1, fy, 1, 1, c[hi]); R(x, fx + 1, fy, 1, 1, c[2]); R(x, fx, fy + 1, 1, 1, c[2]);
    R(x, fx, fy, 1, 1, c === RAMP.coin ? RAMP.citrus[1] : PAL.yellow04);
  }
}
// 꽃밭 — 한 칸에 두 줄 · 세 송이씩, 줄마다 한 색이고 이웃 줄은 반 송이 어긋난다
const BLOOMS = [RAMP.apple, RAMP.coin, RAMP.blossom, RAMP.berry, RAMP.citrus, RAMP.violet];
const BLOOM = ['3.2', '432', '.1.'];
function pBlooms(x, px, py, r, ty) {
  for (let j = 0; j < 2; j++) {
    const row = ty * 2 + j, c = BLOOMS[row % BLOOMS.length], Y = py + 1 + j * 8;
    R(x, px, Y + 5, 16, 2, TURF[1]); for (let i = 0; i < 16; i++) if (chk(px + i, row)) R(x, px + i, Y + 4, 1, 1, RAMP.leaf[2]);
    for (let i = 0; i < 3; i++) {
      const X = px + i * 5 + (row & 1) * 2 + ((r() * 2) | 0), y = Y - ((r() * 2) | 0);
      R(x, X + 1, y + 3, 1, Y + 6 - y - 3, RAMP.leaf[0]); R(x, X, y + 4, 1, 2, RAMP.greens[2]); R(x, X + 2, y + 3, 1, 2, RAMP.leaf[3]);
      BLOOM.forEach((s, v) => { for (let h = 0; h < 3; h++) if (s[h] !== '.') R(x, X + h, y + v, 1, 1, c[+s[h]]); });
    }
  }
}
// 흙길 — 풀이 들쭉날쭉 넘어오고, 위 · 왼쪽 풀 아래에는 그늘, 아래 · 오른쪽 끝에는 빛
function pPath(x, px, py, r, nb) {
  R(x, px, py, 16, 16, DIRT[2]);
  for (let i = 0; i < 6; i++) R(x, px + r16(r), py + r16(r), 1, 1, DIRT[1]);
  for (let i = 0; i < 3; i++) R(x, px + ((r() * 14) | 0), py + r16(r), 2 + (i & 1), 1, DIRT[3]);
  const more = r(), a = px + 3 + ((r() * 8) | 0), b = py + 4 + ((r() * 8) | 0);
  if (more < 0.22) { R(x, a, b, 3, 2, RAMP.rock[2]); R(x, a, b, 2, 1, RAMP.rock[4]); R(x, a + 1, b + 2, 3, 1, DIRT[0]); }
  else if (more < 0.4) { R(x, a, b, 1, 1, RAMP.rock[3]); R(x, a + 3, b + 1, 2, 1, RAMP.rock[3]); R(x, a + 3, b + 2, 2, 1, DIRT[0]); }
  else if (more < 0.6) { R(x, a - 1, b, 5, 1, DIRT[1]); R(x, a, b + 1, 5, 1, DIRT[3]); }
  const soft = (t) => t === G.PATH || t === G.STONE || t === G.VOID;
  const N = !soft(nb(0, -1)), S2 = !soft(nb(0, 1)), W = !soft(nb(-1, 0)), E = !soft(nb(1, 0));
  // 한 변 — 깊이 1~3 을 조금씩 바꿔 가며 풀을 칠한다. put(자리, 깊이 시작, 깊이 길이, 색)
  const edge = (put, dark) => {
    let d = 2;
    for (let i = 0; i < 16; i += 2) {
      d = clamp(d + ((r() * 3) | 0) - 1, 1, 3);
      put(i, 0, d, TURF[2]); put(i, d, 1, dark ? DIRT[0] : DIRT[3]);
      if (r() < 0.4) put(i, d - 1, 1, TURF[dark ? 1 : 3]);
      if (dark && r() < 0.5) put(i, d + 1, 1, DIRT[1]);
    }
  };
  if (S2) edge((i, d, n, col) => R(x, px + i, py + 16 - d - n, 2, n, col), false);
  if (E) edge((i, d, n, col) => R(x, px + 16 - d - n, py + i, n, 2, col), false);
  if (N) edge((i, d, n, col) => R(x, px + i, py + d, 2, n, col), true);
  if (W) edge((i, d, n, col) => R(x, px + d, py + i, n, 2, col), true);
  // 바깥 모서리는 둥글게, 안쪽 모서리에는 풀 한 줌
  const corner = (on, sx, sy) => { if (on) for (let j = 0; j < 5; j++) { const w = 5 - j, X = sx ? px + 16 - w : px, Y = sy ? py + 15 - j : py + j; R(x, X, Y, w, 1, TURF[2]); } };
  corner(N && W, 0, 0); corner(N && E, 1, 0); corner(S2 && W, 0, 1); corner(S2 && E, 1, 1);
  for (const [dx, dy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) if (soft(nb(dx, 0)) && soft(nb(0, dy)) && !soft(nb(dx, dy))) {
    R(x, dx < 0 ? px : px + 13, dy < 0 ? py : py + 14, 3, 2, TURF[2]); R(x, dx < 0 ? px : px + 14, dy < 0 ? py + 2 : py + 13, 2, 1, TURF[2]);
  }
}
// 돌바닥 — 어긋나게 깐 판석(16×8). 판마다 밝기가 조금씩 다르고, 광장 둘레에는 갓돌을 두른다
function pStone(x, px, py, r, nb, tx, ty) {
  const slab = (X, Y, W, id, left, right) => {
    const h = mulberry32(id * 7349 + 11)(), base = h < 0.2 ? 2 : h < 0.86 ? 3 : 4, top = Math.min(4, base + 1);
    R(x, X, Y, W, 7, PAVE[base]); R(x, X, Y, W, 1, PAVE[top]); R(x, X, Y + 6, W, 1, PAVE[base - 1]);
    if (left) R(x, X, Y, 1, 6, PAVE[top]); if (right) R(x, X + W - 1, Y + 1, 1, 6, PAVE[base - 1]);
  };
  R(x, px, py, 16, 16, PAVE[0]);
  slab(px, py, 7, ty * 2 * 97 + tx, false, true); slab(px + 8, py, 8, ty * 2 * 97 + tx + 1, true, false);
  slab(px, py + 8, 15, (ty * 2 + 1) * 97 + tx, true, true);
  for (let i = 0; i < 3; i++) R(x, px + 1 + ((r() * 13) | 0), py + 2 + ((r() * 3) | 0) + (i & 1) * 8, 1 + (i & 1), 1, PAVE[i ? 2 : 4]);
  const more = r(), a = px + 2 + ((r() * 8) | 0); // 실금 · 이음에 난 풀
  if (more < 0.04) { R(x, a, py + 9, 1, 2, PAVE[0]); R(x, a + 1, py + 11, 1, 2, PAVE[0]); R(x, a + 2, py + 12, 2, 1, PAVE[0]); }
  else if (more < 0.2) { R(x, a, py + 7, 3, 1, TURF[1]); R(x, a + 1, py + 6, 1, 1, TURF[2]); }
  const st = (t) => t === G.STONE;
  const top = !st(nb(0, -1)), low = !st(nb(0, 1));
  if (top) { R(x, px, py, 16, 5, PAVE[0]); R(x, px, py + 1, 16, 3, PAVE[3]); R(x, px, py + 1, 16, 1, PAVE[4]); for (const i of [7, 15]) R(x, px + i, py + 1, 1, 3, PAVE[1]); }
  if (low) { // 아래쪽은 턱 앞면까지 보인다
    R(x, px, py + 10, 16, 1, PAVE[0]); R(x, px, py + 11, 16, 3, PAVE[3]); R(x, px, py + 11, 16, 1, PAVE[4]); for (const i of [7, 15]) R(x, px + i, py + 11, 1, 3, PAVE[1]);
    R(x, px, py + 14, 16, 1, RAMP.stone[1]); R(x, px, py + 15, 16, 1, RAMP.stone[0]);
  }
  // 옆 갓돌 — 바깥 줄 · 세 점 폭 돌 · 안쪽 이음(위 · 아래 갓돌과 만나는 데는 비운다)
  const y0 = py + (top ? 1 : 0), y1 = py + (low ? 14 : 16), in0 = py + (top ? 4 : 0), in1 = py + (low ? 11 : 16);
  const side = (edge, face, hi, seam, tone) => { R(x, edge, y0, 1, y1 - y0, PAVE[0]); R(x, face, y0, 3, y1 - y0, PAVE[3]); R(x, hi, y0, 1, y1 - y0, PAVE[tone]); R(x, seam, in0, 1, in1 - in0, PAVE[0]); R(x, face, py + 9, 3, 1, PAVE[1]); };
  if (!st(nb(-1, 0))) side(px, px + 1, px + 1, px + 4, 4);
  if (!st(nb(1, 0))) side(px + 15, px + 12, px + 14, px + 11, 1);
}
// 연잎 — a 밝음 · b 가운데 · c 그늘 · d 꽃
const LILY = ['.abbb.d.', 'aabbbddd', 'abbb.cdc', 'bbbbccc.', '.bcccc..'];
const LILY_LEG = { a: 'greens.3', b: 'leaf.3', c: 'leaf.1', d: 'blossom.3' };
// 물가가 네 점마다 조금 들쭉날쭉하게 드나드는 몫
const WOBBLE = [0, 0.6, -0.3, 0.3, 0.8, -0.4, 0.2, 0.5];
// 물 — 가장자리에서 잰 거리(e)로 풀 · 둑 · 물거품을 두르고 모서리를 둥글린다. 물결(f 0 ~ 2)만 장마다 다르다
function pWater(x, px, py, r, nb, f) {
  const land = (dx, dy) => nb(dx, dy) !== G.WATER;
  const N = land(0, -1), S2 = land(0, 1), W = land(-1, 0), E = land(1, 0);
  // 둘레 여덟 칸이 모두 물이면 깊은 칸 — 깊고 얕은 사이는 칸 가운데끼리 이은 값으로 둥글게 바둑 섞기 한다
  const deepAt = (dx, dy) => { for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) if (land(dx + i, dy + j)) return 0; return 1; };
  const D = [-1, 0, 1].map((dy) => [-1, 0, 1].map((dx) => deepAt(dx, dy))), deep = D[1][1], sum = D.flat().reduce((a, b) => a + b, 0);
  R(x, px, py, 16, 16, POND[sum === 9 ? 1 : 2]);
  if (sum && sum < 9) cell(x, px, py, (i, j) => {
    const u = (i + 8.5) / 16, v = (j + 8.5) / 16, a = u | 0, b = v | 0, fu = u - a, fv = v - b;
    const k = (D[b][a] * (1 - fu) + D[b][Math.min(2, a + 1)] * fu) * (1 - fv) + (D[Math.min(2, b + 1)][a] * (1 - fu) + D[Math.min(2, b + 1)][Math.min(2, a + 1)] * fu) * fv;
    return k > 0.6 || (k > 0.42 && chk(px + i, py + j)) ? POND[1] : null;
  });
  if (deep) for (let i = 0; i < 3; i++) R(x, px + 2 + ((r() * 9) | 0), py + 2 + ((r() * 12) | 0), 4, 1, POND[2]);
  // 잔물결 — 밝은 줄 아래 짙은 줄
  const s = r16(r);
  for (let k = 0; k < 2; k++) { const lx = (s + k * 7 + f * 3) % 12, ly = ((s * 3 + k * 6) % 12) + 2; R(x, px + lx, py + ly, 4, 1, POND[3]); R(x, px + lx + 1, py + ly, 2, 1, POND[4]); R(x, px + lx + 1, py + ly + 1, 3, 1, POND[deep ? 0 : 1]); }
  if (deep) { if (r() < 0.3) kit(x).dots(px + 1 + ((r() * 6) | 0), py + 4 + ((r() * 5) | 0), LILY, LILY_LEG); return; }
  const bay = [[-1, -1], [1, -1], [-1, 1], [1, 1]].filter(([dx, dy]) => !land(dx, 0) && !land(0, dy) && land(dx, dy));
  if (!N && !S2 && !W && !E && !bay.length) return;
  cell(x, px, py, (i, j) => {
    let e = 99, far = false; // far: 위쪽 둑(앞면이 보여 짙다)
    const take = (d, up) => { if (d < e) { e = d; far = up; } };
    if (N) take(j, true); if (S2) take(15 - j, false); if (W) take(i, j < 8 && N); if (E) take(15 - i, j < 8 && N);
    const u = i < 8 ? i : 15 - i, v = j < 8 ? j : 15 - j;
    if ((i < 8 ? W : E) && (j < 8 ? N : S2) && u < 8 && v < 8) { e = 13 - Math.hypot(12.5 - u, 12.5 - v); far = j < 8; }
    for (const [dx, dy] of bay) take(Math.hypot(dx < 0 ? i + 0.5 : 15.5 - i, dy < 0 ? j + 0.5 : 15.5 - j) - 0.5, dy < 0);
    e += WOBBLE[(((px + i) >> 2) * 3 + ((py + j) >> 2) * 5) & 7];
    if (e >= 5) return null;
    return e < 0.9 ? TURF[far ? 0 : 1] : e < 2.9 ? DIRT[far ? (e < 1.9 ? 1 : 0) : e < 1.9 ? 2 : 3] : e < 3.9 ? ((i + j + f * 2) % 5 < 3 ? POND[4] : POND[3]) : far ? POND[0] : null;
  });
  // 둥근 모서리 바깥은 풀
  if ((N || S2) && (W || E)) cell(x, px, py, (i, j) => {
    const u = i < 8 ? i : 15 - i, v = j < 8 ? j : 15 - j;
    return (i < 8 ? W : E) && (j < 8 ? N : S2) && Math.hypot(12.5 - u, 12.5 - v) > 13.2 ? TURF[2] : null;
  });
}

// ---- 장면 꼴과 짓기 도우미(농장 · 집 안은 scenes/ 의 파일이 이 도우미로 짓는다) · 마을 ----------------------------
// deco 는 풀밭에 핀 꽃(1 한두 송이 · 2 꽃밭)이다
// seats 는 앉는 자리 표(rules/pose.js 의 자리 꼴) — 물건을 놓는 줄이 물건과 함께 넣는다. 집 안 자리는 가구에서 따로 낸다(houseSeats)
export function Scene(id, w, h, name) {
  return { id, w, h, name, g: new Uint8Array(w * h).fill(G.GRASS), deco: new Uint8Array(w * h), solid: new Uint8Array(w * h), objs: [], exits: [], acts: [], lights: [], seats: [], fence: new Uint8Array(w * h), grounds: new Map() };
}
export const inb = (sc, x, y) => x >= 0 && y >= 0 && x < sc.w && y < sc.h;
const gAt = (sc, x, y) => (inb(sc, x, y) ? sc.g[y * sc.w + x] : G.VOID);
export function rectG(sc, x, y, w, h, t) { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) if (inb(sc, i, j)) sc.g[j * sc.w + i] = t; }
export function rectSolid(sc, x, y, w, h, v = 1) { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) if (inb(sc, i, j)) sc.solid[j * sc.w + i] = v; }
export function ellG(sc, cx, cy, rx, ry, t) { for (let j = 0; j < sc.h; j++) for (let i = 0; i < sc.w; i++) if (((i - cx) / rx) ** 2 + ((j - cy) / ry) ** 2 <= 1) sc.g[j * sc.w + i] = t; }
// 한 칸에 선 것은 그 칸 번호 at 을, 빛을 내는 것은 sc.lights 의 그 줄(같은 배열) lights 를 단다 — 농장에서 그 칸이 걷히면(S.farmOver.free) 그림 · 막힘 · 빛이 함께 빠진다
export function obj(sc, o) { sc.objs.push(o); return o; }
// 뒤에 사람이 들면 비쳐 보이는 물건(draw.js hidesFace)의 진하기 see — 나무는 줄지어 서서 둘 · 셋이 겹치므로 더 옅다. fade 는 지금 진하기, pad 는 그림 양 끝에서
// 얼굴을 가리지 않는 폭(가게는 차양보다 높은 간판만 가린다)
export const SEE = 0.4;
const SEE_LEAF = 0.2;
// low 면 잎을 낮춘 나무
function tree(sc, tx, ty, v, low = false) {
  obj(sc, { spr: ART.tree[low ? v + 3 : v], x: tx * 16 + 8 - 17, y: ty * 16 + 19 - SIZE.tree[1], sy: ty * 16 + 14, sh: [tx * 16 + 8, ty * 16 + 14, 11, 3], kind: 'tree', see: SEE_LEAF, fade: 1, at: ty * sc.w + tx });
  rectSolid(sc, tx, ty, 1, 1);
}
function freeAround(sc, x, y, r, ok) { for (let j = y - r; j <= y + r; j++) for (let i = x - r; i <= x + r; i++) { const t = gAt(sc, i, j); if (!ok(t) || (inb(sc, i, j) && sc.solid[j * sc.w + i])) return false; } return true; }
export const bush = (sc, x, y) => { obj(sc, { spr: ART.bush, x: x * 16 - 3, y: y * 16 + 17 - SIZE.bush[1], sy: y * 16 + 13, sh: [x * 16 + 8, y * 16 + 14, 9, 2], at: y * sc.w + x }); rectSolid(sc, x, y, 1, 1); };
const rock = (sc, x, y) => { obj(sc, { spr: ART.rock, x: x * 16 - 1, y: y * 16 + 17 - SIZE.rock[1], sy: y * 16 + 12, sh: [x * 16 + 8, y * 16 + 14, 8, 2], at: y * sc.w + x }); rectSolid(sc, x, y, 1, 1); };
export const lamp = (sc, x, y, r = 46) => { const light = [x * 16 + 8, y * 16 - 9, r]; obj(sc, { spr: ART.lamp, x: x * 16 + 2, y: y * 16 + 17 - SIZE.lamp[1], sy: y * 16 + 14, sh: [x * 16 + 8, y * 16 + 14, 5, 2], see: SEE, fade: 1, at: y * sc.w + x, lights: [light] }); rectSolid(sc, x, y, 1, 1); sc.lights.push(light); };
const bench = (sc, x, y) => { obj(sc, { spr: ART.bench, x: x * 16 - 1, y: y * 16 + 17 - SIZE.bench[1], sy: y * 16 + 14, sh: [x * 16 + 16, y * 16 + 14, 15, 2] }); rectSolid(sc, x, y, 2, 1); sc.seats.push(...benchSeats(x, y)); };
// 화단(가로 두 칸) — 쓸 거리
const bed = (sc, x, y) => { obj(sc, { spr: ART.bed, x: x * 16 - 1, y: y * 16 + 17 - SIZE.bed[1], sy: y * 16 + 14, sh: [x * 16 + 16, y * 16 + 14, 15, 2] }); rectSolid(sc, x, y, 2, 1); sc.acts.push({ kind: 'bed', x, y, w: 2, h: 1, label: '화단' }); };
// 놀이 탁자 — 맨 왼쪽 걸상이 x 이고 걸상 · 탁자 두 칸 · 걸상이 나란하다. no 는 탁자 번호(1부터)
function gameTable(sc, x, y, no) {
  for (const tx of [x, x + 3]) obj(sc, { spr: ART.stool, x: tx * 16, y: y * 16 + 17 - SIZE.stool[1], sy: y * 16 + 13, sh: [tx * 16 + 8, y * 16 + 14, 6, 2] });
  obj(sc, { spr: ART.table, x: (x + 1) * 16 - 2, y: y * 16 + 17 - SIZE.table[1], sy: y * 16 + 14, sh: [(x + 2) * 16, y * 16 + 14, 16, 2] });
  rectSolid(sc, x, y, 4, 1); sc.seats.push(...stoolSeats(x, y, no));
}
// 그네 — 가로 다섯 칸 틀에 그네 둘. 틀만 굽고 줄 · 앉는 판은 그릴 때마다 흔들린 자리에 그린다(draw.js drawSwing)
function swings(sc, x, y) {
  const seats = swingSeats(x, y), gx = x * 16, gy = y * 16;
  // 그림자 — 앞 기둥 둘 · 뒤 기둥 둘 · 자리 밑(사람 그림자와 같은 크기)
  const feet = [[gx + 2, gy + 14, 4, 1], [gx + 79, gy + 14, 4, 1], [gx + 9, gy + 7, 4, 1], [gx + 72, gy + 7, 4, 1], ...seats.map((s) => [s.px, gy + 14, 5, 2])];
  obj(sc, { spr: ART.swing, x: gx - 1, y: gy + 17 - SIZE.swing[1], sy: gy + 14, kind: 'swing', seats, feet });
  rectSolid(sc, x, y, 5, 1); sc.seats.push(...seats);
}
export function scatter(sc, seed, n, reserve) {
  const r = mulberry32(seed);
  for (let k = 0; k < n * 6 && n > 0; k++) {
    const x = 1 + Math.floor(r() * (sc.w - 2)), y = 1 + Math.floor(r() * (sc.h - 2));
    if (reserve(x, y) || !freeAround(sc, x, y, 1, (t) => t === G.GRASS)) continue;
    const roll = r();
    if (roll < 0.6) tree(sc, x, y, roll < 0.12 ? 1 : roll < 0.2 ? 2 : 0);
    else if (roll < 0.85) bush(sc, x, y);
    else rock(sc, x, y);
    n--;
  }
}
// 테두리 나무 — 출구 ex 의 칸과 그 위아래 한 칸은 틈으로 두고, 틈 바로 아래 나무는 잎을 낮춰 길 어귀를 덮지 않게 한다
export function borderTrees(sc, seed, ex) {
  const r = mulberry32(seed), gap = (x, y) => x === ex.x && y >= ex.y - 1 && y <= ex.y + ex.h;
  for (let x = 0; x < sc.w; x++) for (const y of [0, sc.h - 1]) if (!gap(x, y) && gAt(sc, x, y) === G.GRASS) tree(sc, x, y, r() < 0.15 ? 1 : 0);
  for (let y = 1; y < sc.h - 1; y++) for (const x of [0, sc.w - 1]) if (!gap(x, y) && gAt(sc, x, y) === G.GRASS) tree(sc, x, y, r() < 0.15 ? 2 : 0, x === ex.x && y === ex.y + ex.h + 1);
}
export function sprinkleFlowers(sc, seed, p, y0 = 0) { const r = mulberry32(seed); for (let i = y0 * sc.w; i < sc.w * sc.h; i++) if (sc.g[i] === G.GRASS && !sc.solid[i] && r() < p) sc.deco[i] = sc.deco[i] || 1; }
export function fence(sc, x, y) { sc.fence[y * sc.w + x] = 1; rectSolid(sc, x, y, 1, 1); }

// 마을은 광장(위 VILLAGE.yard 줄)을 제 크기로 먼저 다 지은 뒤 그 아래에 놀이 마당 줄을 잇는다 — 테두리 나무 · 흩뿌림 · 꽃은 난수 차례가 칸 수에 묶여
// 있어, 한꺼번에 지으면 광장의 물건이 모두 다른 자리로 밀린다
export function buildVillage() {
  const sq = buildSquare(), sc = Scene('v', VILLAGE.w, VILLAGE.h, sq.name);
  for (const k of ['g', 'deco', 'solid', 'fence']) sc[k].set(sq[k]);
  for (const k of ['objs', 'exits', 'acts', 'lights', 'seats', 'mailSlots']) sc[k] = sq[k];
  // 광장에 더한 것 — 분수 위 긴 의자 둘 · 네 귀퉁이 화단
  for (const x of [15, 23]) bench(sc, x, 9);
  for (const [x, y] of [[11, 7], [27, 7], [11, 15], [27, 15]]) bed(sc, x, y);
  // 마당으로 내려가는 길 — 길이 된 칸 위에 서 있던 것(아래 테두리 나무 둘)은 다 지은 뒤에 걷는다
  const inWay = (o) => o.sh && Math.floor(o.sh[0] / 16) >= 19 && Math.floor(o.sh[0] / 16) <= 20 && Math.floor(o.sh[1] / 16) >= 22 && Math.floor(o.sh[1] / 16) < VILLAGE.yard;
  sc.objs = sc.objs.filter((o) => !inWay(o));
  rectG(sc, 19, 22, 2, VILLAGE.yard - 22, G.PATH); rectSolid(sc, 19, 22, 2, VILLAGE.yard - 22, 0);
  for (let y = 22; y < VILLAGE.yard; y++) sc.deco[y * sc.w + 19] = sc.deco[y * sc.w + 20] = 0;
  buildYard(sc);
  return sc;
}
// 놀이 마당 — 서쪽 돌바닥에 놀이 탁자 넷, 동쪽에 긴 의자가 늘어선 산책 길과 그네 · 꽃밭. 옆 테두리는 광장과 같은 나무이고, 아래는 낮은 덤불이라
// 맨 아래 줄에 선 사람도 가리지 않는다
function buildYard(sc) {
  const y0 = VILLAGE.yard, low = sc.h - 1;
  rectG(sc, 3, 27, 14, 7, G.STONE);
  rectG(sc, 19, y0, 2, 5, G.PATH); rectG(sc, 17, 29, 21, 2, G.PATH);
  rectG(sc, 30, 31, 1, 4, G.PATH); rectG(sc, 37, 31, 1, 4, G.PATH); rectG(sc, 31, 34, 6, 1, G.PATH);
  for (let y = 31; y <= 33; y++) for (let x = 31; x <= 36; x++) sc.deco[y * sc.w + x] = 2;
  gameTable(sc, 4, 28, 1); gameTable(sc, 12, 28, 2); gameTable(sc, 4, 32, 3); gameTable(sc, 12, 32, 4);
  for (const [x, y] of [[9, 28], [23, 28], [28, 28], [33, 28]]) bench(sc, x, y);
  for (const [x, y] of [[3, 31], [16, 31], [31, 28], [27, 32]]) lamp(sc, x, y);
  swings(sc, 22, 33);
  obj(sc, { spr: ART.sign, x: 18 * 16 - SIZE.sign[0] / 2, y: 27 * 16 + 17 - SIZE.sign[1], sy: 27 * 16 + 14, sh: [18 * 16, 27 * 16 + 14, 15, 2], kind: 'sign', text: '놀이 마당' });
  rectSolid(sc, 17, 27, 2, 1);
  tree(sc, 19, 33, 1); bush(sc, 26, 28); rock(sc, 18, 33);
  const r = mulberry32(17);
  for (let y = y0; y <= low; y++) for (const x of [0, sc.w - 1]) tree(sc, x, y, r() < 0.15 ? 2 : 0);
  for (let x = 1; x < sc.w - 1; x++) bush(sc, x, low);
  sprinkleFlowers(sc, 19, 0.07, y0);
}
// 광장 — 물건 · 막힘 · 출구 · 우편함 · 빛 · 첫 자리가 이 줄 수(VILLAGE.yard)로 정해진다. 새로 더할 것은 여기 말고 buildVillage 에서 다 지은 뒤에 놓는다
function buildSquare() {
  const sc = Scene('v', VILLAGE.w, VILLAGE.yard, '마을 광장');
  rectG(sc, 13, 7, 14, 9, G.STONE);
  rectG(sc, 27, 11, 13, 2, G.PATH); rectG(sc, 19, 16, 2, 4, G.PATH); rectG(sc, 4, 20, 32, 2, G.PATH);
  rectG(sc, 16, 6, 2, 1, G.PATH); rectG(sc, 9, 11, 4, 2, G.PATH);
  ellG(sc, 4.6, 10, 4.3, 3.3, G.WATER);
  // 분수 · 가게 · 게시판 · 가로등 · 긴 의자
  obj(sc, { spr: ART.fountain, x: 18 * 16 - 1, y: 13 * 16 + 1 - SIZE.fountain[1], sy: 13 * 16 - 2, kind: 'fountain', sh: [20 * 16, 13 * 16 - 3, 30, 4] });
  rectSolid(sc, 18, 11, 4, 2); rectSolid(sc, 19, 10, 2, 1); sc.seats.push(...rimSeats(18, 11, 4, 2));
  obj(sc, { spr: ART.shop, x: 15 * 16 - 1, y: 6 * 16 + 1 - SIZE.shop[1], sy: 6 * 16 - 1, sh: [17 * 16, 6 * 16 - 2, 32, 3], see: SEE, fade: 1, pad: 14 });
  rectSolid(sc, 15, 3, 4, 3);
  sc.acts.push({ kind: 'shop', x: 15, y: 3, w: 4, h: 4, label: '씨앗 · 가구 가게' });
  obj(sc, { spr: ART.board, x: 23 * 16 - 1, y: 7 * 16 - SIZE.board[1], sy: 7 * 16 - 2, sh: [24 * 16, 7 * 16 - 2, 14, 2], see: SEE, fade: 1 });
  rectSolid(sc, 23, 6, 2, 1);
  sc.acts.push({ kind: 'board', x: 23, y: 5, w: 2, h: 3, label: '마을 게시판' });
  for (const [tx, ty] of [[13, 7], [26, 7], [13, 15], [26, 15], [30, 13], [8, 19]]) lamp(sc, tx, ty);
  for (const tx of [15, 23]) bench(sc, tx, 14);
  // 우편함 자리(이웃마다 하나 — 그릴 때 채운다)
  sc.mailSlots = [];
  for (const y of [19, 22]) for (const x of [6, 9, 12, 15, 23, 26, 29, 32]) sc.mailSlots.push([x, y]);
  sc.exits.push({ ...VILLAGE.toFarm, to: 'farm', label: '내 농장으로' });
  borderTrees(sc, 7, VILLAGE.toFarm);
  scatter(sc, 11, 30, (x, y) => (x >= 11 && x <= 28 && y >= 2 && y <= 17) || (y >= 17 && y <= 23) || (x >= 27 && y >= 9 && y <= 14));
  sprinkleFlowers(sc, 5, 0.07);
  return sc;
}

// 땅 그림은 장면마다 미리 한 장으로 굽고(물결 세 장) 그릴 때는 통째로 붙인다. 물결 둘째 · 셋째 장은 첫 장을 옮겨 물 칸만 다시 칠한다.
// 집 안은 벽지 · 바닥마다 한 장이라 장면마다 여섯 장까지만 쥐고, 오래 안 쓴 것부터 버린다
const ROOM_GROUNDS = 6;
export function bakeGround(sc, f, style) {
  const key = f + ':' + (style ? style.join('') : ''), cv = sc.grounds.get(key);
  if (cv) { if (style) { sc.grounds.delete(key); sc.grounds.set(key, cv); } return cv; }
  const [c, x] = mk(sc.w * 16, sc.h * 16);
  if (f) x.drawImage(bakeGround(sc, 0, style), 0, 0); else if (!sc.indoor) pMeadow(x, sc);
  for (let ty = 0; ty < sc.h; ty++) for (let tx = 0; tx < sc.w; tx++) {
    const t = sc.g[ty * sc.w + tx], px = tx * 16, py = ty * 16;
    if (f && t !== G.WATER) continue;
    const r = mulberry32(tx * 7919 + ty * 104729 + sc.w);
    const nb = (dx, dy) => gAt(sc, tx + dx, ty + dy);
    if (t === G.GRASS) { pGrass(x, px, py, r, false); const d = sc.deco[ty * sc.w + tx]; if (d === 2) pBlooms(x, px, py, r, ty); else if (d) pFlowers(x, px, py, r); }
    else if (t === G.FIELD) pGrass(x, px, py, r, true);
    else if (t === G.PATH) pPath(x, px, py, r, nb);
    else if (t === G.STONE) pStone(x, px, py, r, nb, tx, ty);
    else if (t === G.WATER) pWater(x, px, py, r, nb, f);
    else if (t === G.FLOOR) pFloor(x, px, py, tx, ty, style[1]);
    else if (t === G.WALL) pWall(x, px, py, tx, ty, style[0]);
    else if (t === G.SIDE) pSide(x, px, py, tx === 0 ? 1 : tx === sc.w - 1 ? -1 : 0, ty === sc.h - 1);
    else if (t === G.MAT) { R(x, px, py, 16, 16, PAL.brown05); R(x, px + 1, py + 2, 14, 12, PAL.brown27); for (let k = 4; k < 14; k += 3) R(x, px + 1, py + k, 14, 1, PAL.brown39); }
  }
  sc.grounds.set(key, c); if (style && sc.grounds.size > ROOM_GROUNDS) sc.grounds.delete(sc.grounds.keys().next().value);
  return c;
}

// 길 찾기(4방향 A*) — 장면이 작아 열린 목록은 그냥 훑는다.
export function findPath(sc, sx, sy, gx, gy, blocked) {
  const W = sc.w, N = W * sc.h; if (!inb(sc, gx, gy) || !inb(sc, sx, sy)) return null;
  const start = sy * W + sx, goal = gy * W + gx; if (start === goal) return [];
  const gs = new Float32Array(N).fill(1e9), came = new Int32Array(N).fill(-1), closed = new Uint8Array(N);
  const hh = (i) => Math.abs((i % W) - gx) + Math.abs(((i / W) | 0) - gy);
  const open = [start]; gs[start] = 0; let it = 0;
  while (open.length && it++ < 4000) {
    let bi = 0, bf = 1e9;
    for (let k = 0; k < open.length; k++) { const f = gs[open[k]] + hh(open[k]); if (f < bf) { bf = f; bi = k; } }
    const cur = open[bi]; open[bi] = open[open.length - 1]; open.pop();
    if (cur === goal) { const out = []; let c = cur; while (c !== start) { out.push([c % W, (c / W) | 0]); c = came[c]; } return out.reverse(); }
    closed[cur] = 1; const cx = cur % W, cy = (cur / W) | 0;
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const nx = cx + dx, ny = cy + dy; if (!inb(sc, nx, ny)) continue; const ni = ny * W + nx;
      if (closed[ni] || blocked(nx, ny)) continue;
      const g2 = gs[cur] + 1; if (g2 < gs[ni]) { if (gs[ni] >= 1e9) open.push(ni); gs[ni] = g2; came[ni] = cur; }
    }
  }
  return null;
}
export function sceneLabelOf(key) {
  if (key === 'v') return '마을 광장';
  const owner = key.slice(2), f = key[0] === 'f';
  if (owner === S.sid) return f ? '내 농장' : '내 집';
  const e = ownerEntry(owner);
  return (e ? nameOf(e) : '이웃') + (f ? '네 농장' : '네 집');
}
// 주인은 허브가 찍은 사람 열쇠(by)로만 찾는다 — 이웃이 스스로 적는 장면 열쇠로 남의 집 행세를 할 수 없다
export function ownerEntry(owner) {
  for (const e of NET.peers.values()) if (e.p && e.key === owner) return e;
  return null;
}
// 주인이 잠깐 안 보여도(다시 붙는 중) 마지막으로 받은 모습을 보여 준다. 농장은 { z, t }, 집은 { z, w, f, items } — z 는 넓힌 단계(없으면 0)
export function viewedFarm() { if (S.owner === S.sid) return S.save.farm; const e = ownerEntry(S.owner); if (e && e.farm) S.lastFarm = e.farm; return (e && e.farm) || S.lastFarm || null; }
export function viewedHouse() { if (S.owner === S.sid) return S.save.house; const e = ownerEntry(S.owner); if (e && e.house) S.lastHouse = e.house; return (e && e.house) || S.lastHouse || null; }
// 보이는 농장의 동물 목록 — 내 것은 저장의 줄, 남의 것은 받은 글을 푼 것(rules/herd.js openOf 가 둘 다 읽는다)
export function viewedHerd() {
  if (S.owner === S.sid) return (S.save.herd && S.save.herd.list) || [];
  const e = ownerEntry(S.owner); if (e) S.lastHerd = decHerd(e.p.hd, stageSeen('f')); return S.lastHerd || [];
}

// ---- 단계마다의 장면 ------------------------------------------------------------
// SC.f · SC.h 는 지금 보이는 단계의 장면이다 — 장면에 들 때(enter)와 선 채로 단계가 바뀐 때(restage)만 갈아 낀다. 단계는 적어 두지 않고 볼 때마다 보이는
// 농장 · 집에서 읽는다
export const sceneStage = (sc) => (sc && sc.z) || 0;
const PLACES = { f: [], h: [] };
const stageSeen = (k) => { const v = k === 'f' ? viewedFarm() : k === 'h' ? viewedHouse() : null; return (v && v.z) || 0; };
const kindHere = () => (!S.scene ? '' : S.scene === SC.f ? 'f' : S.scene === SC.h ? 'h' : 'v');
// 지금 보이는 장소의 단계 — 마을은 0
export const viewedStage = () => stageSeen(kindHere());
// 그 단계의 농장(k = 'f') · 집 안('h') 장면 — 지금 것이 그 단계면 지금 것, 아니면 처음 찾을 때 지어 쥐고 있는 것
export function placeOf(k, z) {
  if (SC[k] && sceneStage(SC[k]) === z) return SC[k];
  return PLACES[k][z] || (PLACES[k][z] = k === 'f' ? buildFarm(z) : buildHouse(z));
}
// 보이는 장면을 단계 z 의 것으로 — 물러난 장면은 쥐고 있되 땅 그림은 버린다(다시 들면 굽는다)
function swapPlace(k, z) {
  const was = SC[k], sc = placeOf(k, z);
  if (was && was !== sc) { PLACES[k][sceneStage(was)] = was; if (was.grounds) was.grounds.clear(); }
  return (SC[k] = sc);
}
// 보이는 집의 가구가 막는 칸을 지금 집 장면의 칸 번호로 다시 센다
export function solidHouse() { S.houseSolid = houseSolid(viewedHouse() || { items: [] }, sceneStage(S.scene)); }
// 선 채로 보이는 것이 바뀐 때 — 단계가 달라졌으면 장면을 갈아 끼우고, 막힌 칸을 다시 지어 비켜 선다. 카메라는 튀지 않고 따라간다. 마을이면 아무 일도 없다
export function restage() {
  const k = kindHere(); if (k !== 'f' && k !== 'h') return;
  const z = stageSeen(k); if (sceneStage(S.scene) !== z) S.scene = swapPlace(k, z);
  if (k === 'f') refarm(); else { solidHouse(); unstick(); }
}
// 농장에 선 채로 땅이 바뀐 때 — 덧땅을 다시 짓고, 막힌 칸에서 비켜 서고, 앉은 자리를 다시 본다
export function refarm() { if (kindHere() !== 'f') return; overlay(); unstick(); checkSeat(); }
// 덧땅(S.farmOver)을 비우고 보이는 농장의 것으로 다시 짓는다 — 다른 장면이면 비우기만
function overlay() { S.farmOver = bareOver(); if (S.scene === SC.f) tellParts('land', S.farmOver, sceneStage(SC.f)); }
// 농장의 그 칸이 막혔나 — 물은 늘, 장면 물건은 걷힌 칸이 아니면, 덧땅이 막는 칸은 늘
export const landShut = (sc, i, o) => sc.g[i] === G.WATER || o.solid.has(i) || (!!sc.solid[i] && !o.free.has(i));
export function blockedIn(sc, x, y) {
  if (!inb(sc, x, y)) return true;
  const i = y * sc.w + x; if (sc === SC.f) return landShut(sc, i, S.farmOver);
  if (sc.solid[i] || sc.g[i] === G.WATER) return true;
  if (sc === SC.v && S.mailSolid.has(i)) return true;
  if (sc === SC.h && S.houseSolid.has(i) && !onExit(sc, x, y)) return true;
  return false;
}
export const blocked = (x, y) => blockedIn(S.scene, x, y);
export function everyoneHere() {
  const out = [];
  for (const e of NET.peers.values()) if (e.p && e.p.sc === S.sceneKey) out.push(e);
  return out;
}

// ---- 장면 옮기기 -------------------------------------------------------------
export const DIRV = [[0, 1], [0, -1], [-1, 0], [1, 0]];
export const meTile = () => [Math.floor(S.me.x / 16), Math.floor((S.me.y - 4) / 16)];
export const inField = (tx, ty) => { const F = fieldOf(sceneStage(SC.f)); return tx >= F.x && ty >= F.y && tx < F.x + F.w && ty < F.y + F.h; };
export const reachTile = (tx, ty) => { const [mx, my] = meTile(); return Math.max(Math.abs(tx - mx), Math.abs(ty - my)) <= 1; };
export const onExit = (sc, x, y) => sc.exits.find((e) => x >= e.x && y >= e.y && x < e.x + e.w && y < e.y + e.h);
export function freeNear(sc, tx, ty) {
  const seen = new Set(); const q = [[clamp(tx, 0, sc.w - 1), clamp(ty, 0, sc.h - 1)]];
  while (q.length) {
    const [x, y] = q.shift(); const k = y * sc.w + x; if (seen.has(k)) continue; seen.add(k);
    if (!blockedIn(sc, x, y) && !onExit(sc, x, y)) return [x, y];
    for (const [dx, dy] of DIRV) if (inb(sc, x + dx, y + dy)) q.push([x + dx, y + dy]);
  }
  return [tx, ty];
}
function veil() {
  const f = $('#veil'); f.style.transition = 'none'; f.classList.add('on'); void f.offsetWidth; f.style.transition = '';
  requestAnimationFrame(() => requestAnimationFrame(() => f.classList.remove('on')));
}
// ent: 고른 이웃(사람 목록 · 우편함). 없으면 그 열쇠의 주인을 찾는다. tx 가 없으면 그 집의 문 앞 첫 칸에 선다(문 자리는 집 단계마다 다르다).
export function enter(key, tx, ty, dir, quiet, ent) {
  const kind = key[0], owner = kind === 'v' ? null : key.slice(2);
  if (owner && owner !== S.sid) {
    const e = ent && ent.key === owner ? ent : ownerEntry(owner);
    if (!e || (kind === 'f' ? !e.farm : !e.house)) { UI.toast('그 이웃의 ' + (kind === 'f' ? '농장' : '집') + ' 모습을 아직 못 받았어요'); return false; }
  }
  if (S.deco.hold) cancelHold(); S.deco.on = false;
  S.owner = owner; S.sceneKey = key; S.lastFarm = S.lastHouse = S.lastHerd = null; S.ownerGone = 0; S.deco.pan = [0, 0];
  S.scene = kind === 'v' ? SC.v : swapPlace(kind, stageSeen(kind));
  // 여기서 refarm 을 부르지 않는다 — 나는 아직 앞 장면의 자리 · 자세라, 비켜 서며 그 자리를 새 장면의 것으로 보내게 된다
  if (kind === 'h') solidHouse(); else S.houseSolid = new Set();
  tellParts('came'); overlay();
  if (tx == null) [tx, ty] = doorFront(sceneStage(S.scene))[0];
  const [fx, fy] = safeSpot(S.scene, tx, ty);
  // 장면을 옮기면 일어선다
  Object.assign(S.me, { x: fx * 16 + 8, y: fy * 16 + 11, dir, path: null, pending: null, moving: false, po: 0, seat: null });
  snapCamera(); veil(); UI.where(); UI.deco(); UI.sit(); S.peopleDirty = true; netTick();
  if (owner && owner !== S.sid && !quiet) UI.toast(sceneLabelOf(key) + ' 구경 중 — 둘러보기만 할 수 있어요');
  return true;
}
// 구경 중에 이웃의 다른 장면을 못 받았으면 마을로 — 문이 막다른 길이 되지 않게. 실패한 출구는 내려설 때까지 다시 안 본다.
export function takeExit(ex) {
  if (S.exitFail === ex) return; S.exitFail = null;
  const own = S.owner || S.sid; let ok = true;
  if (ex.to === 'farm') ok = enter('f:' + S.sid, ...FARM_WAYS.fromVillage);
  else if (ex.to === 'village') ok = enter('v', ...VILLAGE.fromFarm);
  else if (ex.to === 'house') ok = enter('h:' + own, null, null, 1);
  else if (ex.to === 'farmDoor') ok = enter('f:' + own, ...FARM_WAYS.fromHouse) || (own !== S.sid && enter('v', ...VILLAGE.fromFarm, true));
  if (!ok) S.exitFail = ex;
}
function closeSideNarrow() { if (matchMedia('(max-width:700px)').matches && !$('#side').hidden) toggleSide(); }
// 구경 — 장면 열쇠가 사람 열쇠(by)라 우편함이 없는 사람(번호 −1)에게도 간다
export function visitFarm(owner, ent) { if (UI.modalOpen()) UI.close(); if (enter('f:' + owner, ...FARM_WAYS.fromVillage, false, ent)) closeSideNarrow(); }
export function visitHouse(owner, ent) { if (enter('h:' + owner, null, null, 1, false, ent)) closeSideNarrow(); }
export function goToPeer(e) {
  if (!e.p) return; const tx = Math.floor(e.p.x / 16), ty = Math.floor((e.p.y - 4) / 16);
  // 그 이웃이 자기 농장 · 집에 있으면 그 사람으로 묶고, 남의 곳에 가 있으면 그곳 주인을 찾는다
  const ownPlace = e.p.sc !== 'v' && e.p.sc.slice(2) === e.key;
  if (enter(e.p.sc, tx + 1, ty, 2, false, ownPlace ? e : null)) closeSideNarrow();
}

// ---- 우편함: 사람마다 하나(허브가 찍은 번호 자리), 누르면 그 사람 농장으로 ------------------------
export function refreshMail() {
  const owners = [], used = new Set();
  if (S.sidNum >= 0) { owners.push({ slot: S.sidNum, sid: S.sid, label: '내 우편함', col: lookShirt(S.save.look) }); used.add(S.sidNum); }
  for (const e of NET.peers.values()) {
    if (!e.p || e.sid < 0 || used.has(e.sid)) continue; used.add(e.sid);
    owners.push({ slot: e.sid, sid: e.key, label: nameOf(e), col: lookShirt(e.p.lk), ent: e });
  }
  const slots = SC.v.mailSlots;
  S.mail = owners.filter((o) => o.slot < slots.length).map((o) => Object.assign(o, { x: slots[o.slot][0], y: slots[o.slot][1] }));
  S.mailSolid = new Set(S.mail.map((m) => m.y * SC.v.w + m.x));
  if (S.scene === SC.v) unstick();
}
function actsHere() {
  const out = S.scene.acts.slice();
  if (S.scene === SC.v) for (const mb of S.mail) out.push({ kind: 'mail', x: mb.x, y: mb.y, w: 1, h: 1, label: mb.sid === S.sid ? '내 농장 가기' : mb.label + '네 농장 구경', mb });
  tellParts('acts', out);
  return out;
}
export function actDist(a, mx, my) {
  const dx = mx < a.x ? a.x - mx : mx >= a.x + a.w ? mx - (a.x + a.w - 1) : 0;
  const dy = my < a.y ? a.y - my : my >= a.y + a.h ? my - (a.y + a.h - 1) : 0;
  return Math.max(dx, dy);
}
// 앉은 동안은 Space 가 일어서기라 가까운 것 안내를 띄우지 않는다
export function nearestAct() {
  if (!S.scene || S.deco.on || S.me.po) return null; const [mx, my] = meTile(); let best = null, bd = 2;
  for (const a of actsHere()) { const d = actDist(a, mx, my); if (d <= 1 && d < bd) { best = a; bd = d; } }
  if (!best) return null;
  return { label: best.label, pt: [(best.x + best.w / 2) * 16, best.y * 16 - (best.kind === 'mail' ? 26 : 6)], act: best };
}
export function actAt(tx, ty) { return actsHere().find((a) => tx >= a.x && ty >= a.y && tx < a.x + a.w && ty < a.y + a.h) || null; }
export function openAct(a) {
  faceTo(a.x + (a.w - 1) / 2, a.y + (a.h - 1) / 2);
  ACT_KINDS[a.kind].open(a);
}
