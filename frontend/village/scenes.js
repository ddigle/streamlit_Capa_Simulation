// Purpose: 텃밭마을 장면 — 광장 · 농장 · 집 안을 짓고(앉는 자리 표 포함) 땅을 굽고, 길 찾기 · 장면 옮기기 · 장면 안 쓸 거리(가게 · 게시판 · 우편함 · 출하 상자)를 맡는다.
import { PAL } from './palette.js';
import { $, clamp, mulberry32 } from './base.js';
import { ART, NET, S, SC, UI } from './state.js';
import { snapCamera } from './draw.js';
import { netTick, nameOf } from './net.js';
import { toggleSide } from './ui.js';
import { safeSpot, unstick, faceTo } from './input.js';
import { mk, R } from './art/kit.js';
import { SIZE } from './art/objects.js';
import { pFloor, pWall } from './art/furniture.js';
import { cancelHold } from './feats/deco.js';
import { benchSeats, rimSeats } from './rules/pose.js';
import { lookShirt } from './rules/look.js';
import { FIELD } from './rules/farm.js';
import { houseSolid, DOOR_FRONT } from './rules/house.js';
import { VILLAGE, FARM_STAGES, FARM_WAYS, HOUSE_STAGES } from './rules/stages.js';

// ---- 땅 칸 ----------------------------------------------------------------
const G = { GRASS: 0, PATH: 1, STONE: 2, WATER: 3, FIELD: 4, FLOOR: 5, WALL: 6, SIDE: 7, VOID: 8, MAT: 9 };
const GRASS = [PAL.grass, PAL.grassDark, PAL.grassLight];
const r16 = (r) => (r() * 16) | 0;
function pGrass(x, px, py, r, field) {
  R(x, px, py, 16, 16, field ? PAL.field : GRASS[0]);
  for (let i = 0; i < 7; i++) R(x, px + r16(r), py + r16(r), 1, 1, GRASS[1]);
  for (let i = 0; i < 4; i++) R(x, px + r16(r), py + r16(r), 1, 1, GRASS[2]);
  if (field) for (let i = 0; i < 3; i++) R(x, px + r16(r), py + r16(r), 1, 1, PAL.brown42);
  if (r() < 0.35) {
    const tx = px + 2 + ((r() * 11) | 0), ty = py + 4 + ((r() * 9) | 0);
    R(x, tx, ty, 1, 2, GRASS[1]); R(x, tx + 1, ty - 1, 1, 3, GRASS[2]); R(x, tx + 2, ty + 1, 1, 1, GRASS[1]);
  }
}
function pFlowers(x, px, py, r) {
  const cols = [PAL.cream18, PAL.yellow05, PAL.pink05, PAL.blue22];
  const n = 1 + ((r() * 3) | 0);
  for (let i = 0; i < n; i++) {
    const fx = px + 3 + ((r() * 10) | 0), fy = py + 3 + ((r() * 9) | 0), c = cols[(r() * 4) | 0];
    R(x, fx, fy + 1, 1, 3, PAL.green04); R(x, fx - 1, fy, 3, 1, c); R(x, fx, fy - 1, 1, 3, c); R(x, fx, fy, 1, 1, PAL.yellow04);
  }
}
function pPath(x, px, py, r, nb) {
  R(x, px, py, 16, 16, PAL.tan17);
  for (let i = 0; i < 6; i++) R(x, px + r16(r), py + r16(r), 1, 1, PAL.tan08);
  for (let i = 0; i < 3; i++) R(x, px + r16(r), py + r16(r), 2, 1, PAL.tan26);
  if (r() < 0.4) { const a = px + 3 + ((r() * 9) | 0), b = py + 3 + ((r() * 9) | 0); R(x, a, b, 2, 2, PAL.tan13); R(x, a, b, 1, 1, PAL.tan30); }
  const soft = (t) => t === G.PATH || t === G.STONE || t === G.VOID;
  const jag = (vertical, X, Y) => { for (let i = 0; i < 16; i += 3) { if (vertical) R(x, X, Y + i, 1, 1, GRASS[0]); else R(x, X + i, Y, 1, 1, GRASS[0]); } };
  if (!soft(nb(0, -1))) { R(x, px, py, 16, 2, GRASS[0]); jag(false, px + 1, py + 2); }
  if (!soft(nb(0, 1))) { R(x, px, py + 14, 16, 2, GRASS[0]); jag(false, px, py + 13); }
  if (!soft(nb(-1, 0))) { R(x, px, py, 2, 16, GRASS[0]); jag(true, px + 2, py + 1); }
  if (!soft(nb(1, 0))) { R(x, px + 14, py, 2, 16, GRASS[0]); jag(true, px + 13, py); }
}
function pStone(x, px, py, r, nb) {
  R(x, px, py, 16, 16, PAL.tan28);
  const gr = PAL.tan14;
  R(x, px, py + 7, 16, 1, gr); R(x, px, py + 15, 16, 1, gr);
  R(x, px + 7, py, 1, 7, gr); R(x, px + 3, py + 8, 1, 7, gr); R(x, px + 11, py + 8, 1, 7, gr);
  for (let i = 0; i < 4; i++) R(x, px + r16(r), py + r16(r), 1, 1, PAL.cream07);
  for (let i = 0; i < 2; i++) R(x, px + r16(r), py + r16(r), 1, 1, PAL.tan19);
  const st = (t) => t === G.STONE;
  if (!st(nb(0, -1))) R(x, px, py, 16, 1, PAL.tan03);
  if (!st(nb(0, 1))) R(x, px, py + 15, 16, 1, PAL.gray05);
  if (!st(nb(-1, 0))) R(x, px, py, 1, 16, PAL.tan03);
  if (!st(nb(1, 0))) R(x, px + 15, py, 1, 16, PAL.gray05);
}
function pWater(x, px, py, r, nb, f) {
  R(x, px, py, 16, 16, PAL.blue09); R(x, px, py + 9, 16, 7, PAL.blue07);
  const s = (r() * 16) | 0;
  for (let k = 0; k < 2; k++) {
    const lx = (s + k * 7 + f * 3) % 13, ly = ((s * 3 + k * 6) % 12) + 2;
    R(x, px + lx, py + ly, 3, 1, PAL.blue21);
  }
  const land = (t) => t !== G.WATER;
  if (land(nb(0, -1))) { R(x, px, py, 16, 2, PAL.tan27); R(x, px, py + 2, 16, 1, PAL.blue26); }
  if (land(nb(0, 1))) { R(x, px, py + 14, 16, 2, PAL.tan27); R(x, px, py + 13, 16, 1, PAL.blue26); }
  if (land(nb(-1, 0))) { R(x, px, py, 2, 16, PAL.tan27); R(x, px + 2, py, 1, 16, PAL.blue26); }
  if (land(nb(1, 0))) { R(x, px + 14, py, 2, 16, PAL.tan27); R(x, px + 13, py, 1, 16, PAL.blue26); }
}

// ---- 장면: 마을 광장 · 농장 · 집 안 -----------------------------------------------
// seats 는 앉는 자리 표(rules/pose.js 의 자리 꼴) — 물건을 놓는 줄이 물건과 함께 넣는다. 집 안 자리는 가구에서 따로 낸다(houseSeats)
function Scene(id, w, h, name) {
  return { id, w, h, name, g: new Uint8Array(w * h).fill(G.GRASS), deco: new Uint8Array(w * h), solid: new Uint8Array(w * h), objs: [], exits: [], acts: [], lights: [], seats: [], fence: new Uint8Array(w * h), grounds: new Map() };
}
export const inb = (sc, x, y) => x >= 0 && y >= 0 && x < sc.w && y < sc.h;
const gAt = (sc, x, y) => (inb(sc, x, y) ? sc.g[y * sc.w + x] : G.VOID);
function rectG(sc, x, y, w, h, t) { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) if (inb(sc, i, j)) sc.g[j * sc.w + i] = t; }
function rectSolid(sc, x, y, w, h, v = 1) { for (let j = y; j < y + h; j++) for (let i = x; i < x + w; i++) if (inb(sc, i, j)) sc.solid[j * sc.w + i] = v; }
function ellG(sc, cx, cy, rx, ry, t) { for (let j = 0; j < sc.h; j++) for (let i = 0; i < sc.w; i++) if (((i - cx) / rx) ** 2 + ((j - cy) / ry) ** 2 <= 1) sc.g[j * sc.w + i] = t; }
function obj(sc, o) { sc.objs.push(o); return o; }
function tree(sc, tx, ty, v) {
  obj(sc, { spr: ART.tree[v], x: tx * 16 + 8 - 17, y: ty * 16 + 19 - SIZE.tree[1], sy: ty * 16 + 14, sh: [tx * 16 + 8, ty * 16 + 14, 11, 3], kind: 'tree', fade: 1 });
  rectSolid(sc, tx, ty, 1, 1);
}
function freeAround(sc, x, y, r, ok) { for (let j = y - r; j <= y + r; j++) for (let i = x - r; i <= x + r; i++) { const t = gAt(sc, i, j); if (!ok(t) || (inb(sc, i, j) && sc.solid[j * sc.w + i])) return false; } return true; }
function scatter(sc, seed, n, reserve) {
  const r = mulberry32(seed);
  for (let k = 0; k < n * 6 && n > 0; k++) {
    const x = 1 + Math.floor(r() * (sc.w - 2)), y = 1 + Math.floor(r() * (sc.h - 2));
    if (reserve(x, y) || !freeAround(sc, x, y, 1, (t) => t === G.GRASS)) continue;
    const roll = r();
    if (roll < 0.6) tree(sc, x, y, roll < 0.12 ? 1 : roll < 0.2 ? 2 : 0);
    else if (roll < 0.85) { obj(sc, { spr: ART.bush, x: x * 16 - 3, y: y * 16 + 17 - SIZE.bush[1], sy: y * 16 + 13, sh: [x * 16 + 8, y * 16 + 14, 9, 2] }); rectSolid(sc, x, y, 1, 1); }
    else { obj(sc, { spr: ART.rock, x: x * 16 - 1, y: y * 16 + 17 - SIZE.rock[1], sy: y * 16 + 12, sh: [x * 16 + 8, y * 16 + 14, 8, 2] }); rectSolid(sc, x, y, 1, 1); }
    n--;
  }
}
function borderTrees(sc, seed, gap) {
  const r = mulberry32(seed);
  for (let x = 0; x < sc.w; x++) for (const y of [0, sc.h - 1]) if (!gap(x, y) && gAt(sc, x, y) === G.GRASS) tree(sc, x, y, r() < 0.15 ? 1 : 0);
  for (let y = 1; y < sc.h - 1; y++) for (const x of [0, sc.w - 1]) if (!gap(x, y) && gAt(sc, x, y) === G.GRASS) tree(sc, x, y, r() < 0.15 ? 2 : 0);
}
// 테두리 나무의 틈 — 출구 칸과 그 위아래 한 칸
const exitGap = (ex) => (x, y) => x === ex.x && y >= ex.y - 1 && y <= ex.y + ex.h;
function sprinkleFlowers(sc, seed, p) { const r = mulberry32(seed); for (let i = 0; i < sc.w * sc.h; i++) if (sc.g[i] === G.GRASS && !sc.solid[i] && r() < p) sc.deco[i] = 1; }
function fence(sc, x, y) { sc.fence[y * sc.w + x] = 1; rectSolid(sc, x, y, 1, 1); }

export function buildVillage() {
  const sc = Scene('v', VILLAGE.w, VILLAGE.h, '마을 광장');
  rectG(sc, 13, 7, 14, 9, G.STONE);
  rectG(sc, 27, 11, 13, 2, G.PATH); rectG(sc, 19, 16, 2, 4, G.PATH); rectG(sc, 4, 20, 32, 2, G.PATH);
  rectG(sc, 16, 6, 2, 1, G.PATH); rectG(sc, 9, 11, 4, 2, G.PATH);
  ellG(sc, 4.6, 10, 4.3, 3.3, G.WATER);
  // 분수 · 가게 · 게시판 · 가로등 · 긴 의자
  obj(sc, { spr: ART.fountain, x: 18 * 16 - 1, y: 13 * 16 + 1 - SIZE.fountain[1], sy: 13 * 16 - 2, kind: 'fountain', sh: [20 * 16, 13 * 16 - 3, 30, 4] });
  rectSolid(sc, 18, 11, 4, 2); rectSolid(sc, 19, 10, 2, 1); sc.seats.push(...rimSeats(18, 11, 4, 2));
  obj(sc, { spr: ART.shop, x: 15 * 16 - 1, y: 6 * 16 + 1 - SIZE.shop[1], sy: 6 * 16 - 1, sh: [17 * 16, 6 * 16 - 2, 32, 3] });
  rectSolid(sc, 15, 3, 4, 3);
  sc.acts.push({ kind: 'shop', x: 15, y: 3, w: 4, h: 4, label: '씨앗 · 가구 가게' });
  obj(sc, { spr: ART.board, x: 23 * 16 - 1, y: 7 * 16 - SIZE.board[1], sy: 7 * 16 - 2, sh: [24 * 16, 7 * 16 - 2, 14, 2] });
  rectSolid(sc, 23, 6, 2, 1);
  sc.acts.push({ kind: 'board', x: 23, y: 5, w: 2, h: 3, label: '마을 게시판' });
  for (const [tx, ty] of [[13, 7], [26, 7], [13, 15], [26, 15], [30, 13], [8, 19]]) {
    obj(sc, { spr: ART.lamp, x: tx * 16 + 2, y: ty * 16 + 17 - SIZE.lamp[1], sy: ty * 16 + 14, sh: [tx * 16 + 8, ty * 16 + 14, 5, 2] });
    rectSolid(sc, tx, ty, 1, 1); sc.lights.push([tx * 16 + 8, ty * 16 - 9, 46]);
  }
  for (const tx of [15, 23]) { obj(sc, { spr: ART.bench, x: tx * 16 - 1, y: 14 * 16 + 17 - SIZE.bench[1], sy: 14 * 16 + 14, sh: [tx * 16 + 16, 14 * 16 + 14, 15, 2] }); rectSolid(sc, tx, 14, 2, 1); sc.seats.push(...benchSeats(tx, 14)); }
  // 우편함 자리(이웃마다 하나 — 그릴 때 채운다)
  sc.mailSlots = [];
  for (const y of [19, 22]) for (const x of [6, 9, 12, 15, 23, 26, 29, 32]) sc.mailSlots.push([x, y]);
  sc.exits.push({ ...VILLAGE.toFarm, to: 'farm', label: '내 농장으로' });
  borderTrees(sc, 7, exitGap(VILLAGE.toFarm));
  scatter(sc, 11, 30, (x, y) => (x >= 11 && x <= 28 && y >= 2 && y <= 17) || (y >= 17 && y <= 23) || (x >= 27 && y >= 9 && y <= 14));
  sprinkleFlowers(sc, 5, 0.07);
  return sc;
}
export function buildFarm() {
  // 밭 F 는 울타리 한 줄이 둘러싸고, 마을 쪽 출구 줄(gate)에서 밭 울타리 틈까지 길이 난다
  const st = FARM_STAGES[0], F = st.field, gate = FARM_WAYS.toVillage, door = FARM_WAYS.toHouse;
  const sc = Scene('f', st.w, st.h, '농장');
  rectG(sc, F.x, F.y, F.w, F.h, G.FIELD);
  rectG(sc, 0, gate.y, F.x - 1, gate.h, G.PATH); rectG(sc, 5, 7, 2, 3, G.PATH);
  ellG(sc, 4.5, 15.6, 3.4, 2.4, G.WATER);
  obj(sc, { spr: ART.house, x: 3 * 16 - 1, y: 7 * 16 + 9 - SIZE.house[1], sy: 7 * 16 - 1, kind: 'house', sh: [6 * 16, 7 * 16, 46, 3] });
  rectSolid(sc, 3, 2, 6, 5); sc.solid[door.y * sc.w + door.x] = 0;
  sc.lights.push([3 * 16 + 19, 2 * 16 + 58, 30], [3 * 16 + 71, 2 * 16 + 58, 30]);
  obj(sc, { spr: ART.bin, x: 9 * 16 - 5, y: 7 * 16 - 21, sy: 7 * 16 - 2, sh: [9 * 16 + 8, 7 * 16 - 2, 11, 2] });
  rectSolid(sc, 9, 6, 1, 1);
  sc.acts.push({ kind: 'bin', x: 9, y: 6, w: 1, h: 1, label: '출하 상자' });
  for (let x = F.x - 1; x <= F.x + F.w; x++) { fence(sc, x, F.y - 1); fence(sc, x, F.y + F.h); }
  for (let y = F.y; y < F.y + F.h; y++) { fence(sc, F.x + F.w, y); if (y < gate.y || y >= gate.y + gate.h) fence(sc, F.x - 1, y); }
  sc.exits.push({ ...gate, to: 'village', label: '마을로' });
  sc.exits.push({ ...door, to: 'house', label: '집 안으로' });
  obj(sc, { spr: ART.lamp, x: 7 * 16 + 2, y: 8 * 16 + 17 - SIZE.lamp[1], sy: 8 * 16 + 14, sh: [7 * 16 + 8, 8 * 16 + 14, 5, 2] }); rectSolid(sc, 7, 8, 1, 1); sc.lights.push([7 * 16 + 8, 8 * 16 - 9, 40]);
  for (const [x, y] of [[2, 7], [9, 3], [10, 4]]) { obj(sc, { spr: ART.bush, x: x * 16 - 3, y: y * 16 + 17 - SIZE.bush[1], sy: y * 16 + 13, sh: [x * 16 + 8, y * 16 + 14, 9, 2] }); rectSolid(sc, x, y, 1, 1); }
  borderTrees(sc, 3, exitGap(gate));
  scatter(sc, 9, 10, (x, y) => (x >= 1 && x <= 11 && y >= 1 && y <= 12) || (x >= F.x - 2 && x <= F.x + F.w + 1 && y >= F.y - 2 && y <= F.y + F.h + 1));
  sprinkleFlowers(sc, 13, 0.05);
  return sc;
}
export function buildHouse() {
  // 방 rm 위는 벽, 양옆 한 줄과 맨 아래 줄은 벽 옆면, 맨 아래 줄 가운데 문 dr 에 발판
  const st = HOUSE_STAGES[0], rm = st.room, dr = st.door, W = st.w, H = st.h;
  const sc = Scene('h', W, H, '집 안');
  sc.g.fill(G.FLOOR); rectG(sc, rm.x, 0, rm.w, rm.y, G.WALL);
  rectG(sc, 0, 0, 1, H, G.SIDE); rectG(sc, W - 1, 0, 1, H, G.SIDE); rectG(sc, rm.x, dr.y, rm.w, 1, G.SIDE); rectG(sc, dr.x, dr.y, dr.w, 1, G.MAT);
  rectSolid(sc, 0, 0, W, rm.y); rectSolid(sc, 0, 0, 1, H); rectSolid(sc, W - 1, 0, 1, H); rectSolid(sc, rm.x, dr.y, dr.x - rm.x, 1); rectSolid(sc, dr.x + dr.w, dr.y, rm.x + rm.w - dr.x - dr.w, 1);
  sc.exits.push({ x: dr.x, y: dr.y, w: dr.w, h: 1, to: 'farmDoor', label: '밖으로' });
  sc.indoor = true;
  return sc;
}

// 땅 그림은 장면마다 미리 한 장으로 굽고(물결 세 장) 그릴 때는 통째로 붙인다.
export function bakeGround(sc, f, style) {
  const key = f + ':' + (style ? style.join('') : '');
  let cv = sc.grounds.get(key); if (cv) return cv;
  const [c, x] = mk(sc.w * 16, sc.h * 16);
  for (let ty = 0; ty < sc.h; ty++) for (let tx = 0; tx < sc.w; tx++) {
    const t = sc.g[ty * sc.w + tx], px = tx * 16, py = ty * 16;
    const r = mulberry32(tx * 7919 + ty * 104729 + sc.w);
    const nb = (dx, dy) => gAt(sc, tx + dx, ty + dy);
    if (t === G.GRASS) { pGrass(x, px, py, r, false); if (sc.deco[ty * sc.w + tx]) pFlowers(x, px, py, r); }
    else if (t === G.FIELD) pGrass(x, px, py, r, true);
    else if (t === G.PATH) pPath(x, px, py, r, nb);
    else if (t === G.STONE) pStone(x, px, py, r, nb);
    else if (t === G.WATER) pWater(x, px, py, r, nb, f);
    else if (t === G.FLOOR) pFloor(x, px, py, tx, ty, style[1]);
    else if (t === G.WALL) pWall(x, px, py, tx, ty, style[0]);
    else if (t === G.SIDE) { R(x, px, py, 16, 16, PAL.brown05); R(x, px, py, 16, 2, PAL.brown17); if (tx === 0) R(x, px + 14, py, 2, 16, PAL.brown17); if (tx === sc.w - 1) R(x, px, py, 2, 16, PAL.brown17); }
    else if (t === G.MAT) { R(x, px, py, 16, 16, PAL.brown05); R(x, px + 1, py + 2, 14, 12, PAL.brown27); for (let k = 4; k < 14; k += 3) R(x, px + 1, py + k, 14, 1, PAL.brown39); }
  }
  sc.grounds.set(key, c); return c;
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
// 주인이 잠깐 안 보여도(다시 붙는 중) 마지막으로 받은 모습을 보여 준다
export function viewedFarm() { if (S.owner === S.sid) return S.save.farm.t; const e = ownerEntry(S.owner); if (e && e.farm) S.lastFarm = e.farm; return (e && e.farm) || S.lastFarm || null; }
export function viewedHouse() { if (S.owner === S.sid) return S.save.house; const e = ownerEntry(S.owner); if (e && e.house) S.lastHouse = e.house; return (e && e.house) || S.lastHouse || null; }
export function blockedIn(sc, x, y) {
  if (!inb(sc, x, y)) return true;
  const i = y * sc.w + x; if (sc.solid[i] || sc.g[i] === G.WATER) return true;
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
export const inField = (tx, ty) => tx >= FIELD.x && ty >= FIELD.y && tx < FIELD.x + FIELD.w && ty < FIELD.y + FIELD.h;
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
// ent: 고른 이웃(사람 목록 · 우편함). 없으면 그 열쇠의 주인을 찾는다.
export function enter(key, tx, ty, dir, quiet, ent) {
  const kind = key[0], owner = kind === 'v' ? null : key.slice(2);
  if (owner && owner !== S.sid) {
    const e = ent && ent.key === owner ? ent : ownerEntry(owner);
    if (!e || (kind === 'f' ? !e.farm : !e.house)) { UI.toast('그 이웃의 ' + (kind === 'f' ? '농장' : '집') + ' 모습을 아직 못 받았어요'); return false; }
  }
  if (S.deco.hold) cancelHold(); S.deco.on = false;
  S.scene = kind === 'v' ? SC.v : kind === 'f' ? SC.f : SC.h; S.owner = owner; S.sceneKey = key; S.lastFarm = S.lastHouse = null; S.ownerGone = 0;
  S.houseSolid = kind === 'h' ? houseSolid(viewedHouse()) : new Set();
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
  else if (ex.to === 'house') ok = enter('h:' + own, ...DOOR_FRONT[0], 1);
  else if (ex.to === 'farmDoor') ok = enter('f:' + own, ...FARM_WAYS.fromHouse) || (own !== S.sid && enter('v', ...VILLAGE.fromFarm, true));
  if (!ok) S.exitFail = ex;
}
function closeSideNarrow() { if (matchMedia('(max-width:700px)').matches && !$('#side').hidden) toggleSide(); }
// 구경 — 장면 열쇠가 사람 열쇠(by)라 우편함이 없는 사람(번호 −1)에게도 간다
export function visitFarm(owner, ent) { if (UI.modalOpen()) UI.close(); if (enter('f:' + owner, ...FARM_WAYS.fromVillage, false, ent)) closeSideNarrow(); }
export function visitHouse(owner, ent) { if (enter('h:' + owner, ...DOOR_FRONT[0], 1, false, ent)) closeSideNarrow(); }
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
  if (a.kind === 'shop') UI.shop(); else if (a.kind === 'board') UI.board(); else if (a.kind === 'bin') UI.bin();
  else if (a.kind === 'mail') { if (a.mb.sid === S.sid) enter('f:' + S.sid, ...FARM_WAYS.fromVillage); else visitFarm(a.mb.sid, a.mb.ent); }
}
