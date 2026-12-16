// Purpose: 텃밭마을 집 안 그림 — 벽지 · 바닥 칸과 가구 그림(뒤집기 · 캐시)을 그린다.
import { PAL } from '../palette.js';
import { ART } from '../state.js';
import { mk, R, outline, mirror, pen } from './kit.js';
import { WALLS, FURN_BY } from '../rules/house.js';

export function pFloor(x, px, py, tx, ty, st) {
  if (st === 0 || st === 2) {
    const base = st ? PAL.brown22 : PAL.tan07, ln = st ? PAL.brown09 : PAL.brown37, hi = st ? PAL.brown29 : PAL.tan15;
    R(x, px, py, 16, 16, base);
    for (let k = 0; k < 4; k++) { R(x, px, py + k * 4 + 3, 16, 1, ln); R(x, px, py + k * 4, 16, 1, hi); }
    const off = (ty * 5 + tx * 7) % 16;
    for (let k = 0; k < 4; k++) R(x, px + ((off + k * 9) % 16), py + k * 4, 1, 3, ln);
  } else if (st === 1) {
    R(x, px, py, 16, 16, PAL.cream08); R(x, px, py, 8, 8, PAL.tan24); R(x, px + 8, py + 8, 8, 8, PAL.tan24);
    R(x, px + 1, py + 1, 2, 1, PAL.cream15);
  } else {
    R(x, px, py, 16, 16, PAL.pink03);
    for (let yy = 1; yy < 16; yy += 4) for (let xx = ((yy >> 2) & 1) * 2 + 1; xx < 16; xx += 4) R(x, px + xx, py + yy, 1, 1, PAL.pink09);
  }
}
export function pWall(x, px, py, tx, ty, st) {
  const W = WALLS[st].c;
  R(x, px, py, 16, 16, W);
  if (st === 0) { for (let yy = 4; yy < 16; yy += 6) for (let xx = ((yy / 6) & 1) * 4 + 2; xx < 16; xx += 8) { R(x, px + xx, py + yy, 1, 1, PAL.red11); R(x, px + xx - 1, py + yy + 1, 1, 1, PAL.green20); } }
  else if (st === 1) { for (let xx = 0; xx < 16; xx += 8) R(x, px + xx, py, 4, 16, PAL.green22); }
  else if (st === 2) { for (let xx = 4; xx < 16; xx += 5) R(x, px + xx, py, 1, 16, PAL.brown25); R(x, px, py, 16, 1, PAL.tan06); }
  else { for (let yy = 3; yy < 16; yy += 6) for (let xx = ((yy / 6) & 1) * 4 + 2; xx < 16; xx += 8) R(x, px + xx, py + yy, 2, 2, PAL.blue29); }
  if (ty === 0) { R(x, px, py, 16, 3, PAL.brown13); R(x, px, py + 3, 16, 1, PAL.brown30); }
  if (ty === 1) { R(x, px, py + 12, 16, 3, PAL.brown13); R(x, px, py + 12, 16, 1, PAL.brown30); R(x, px, py + 15, 16, 1, PAL.brown04); }
}

// ---- 가구 -------------------------------------------------------------------
function furnCanvas(f) {
  const W = f.w * 16, H = f.h * 16 + f.up; const [c, x] = mk(W + 2, H + 2); const { P, E } = pen(x);
  switch (f.id) {
    case 'bed': P(0, 0, 32, 9, PAL.woodDeep); P(2, 2, 28, 2, PAL.brown41); P(1, 7, 30, 30, PAL.cream12); P(5, 9, 22, 7, PAL.white); P(5, 15, 22, 1, PAL.cream01); P(1, 18, 30, 17, PAL.blue12); P(1, 18, 30, 2, PAL.blue18); for (let i = 4; i < 30; i += 8) P(i, 24, 3, 3, PAL.blue08); P(0, 34, 32, 4, PAL.woodDeep); break;
    case 'table': P(0, 4, 32, 9, PAL.wood); P(0, 4, 32, 2, PAL.tan12); P(0, 12, 32, 2, PAL.woodDeep); P(2, 14, 3, 8, PAL.brown20); P(27, 14, 3, 8, PAL.brown20); P(13, 0, 5, 5, PAL.cream13); P(14, 1, 3, 1, PAL.blue20); P(21, 2, 3, 3, PAL.tomato); break;
    case 'chair': P(3, 0, 10, 10, PAL.brown36); P(5, 2, 6, 6, PAL.wood); P(2, 10, 12, 5, PAL.wood); P(2, 10, 12, 1, PAL.tan12); P(3, 15, 2, 8, PAL.brown20); P(11, 15, 2, 8, PAL.brown20); break;
    case 'plant': E(8, 7, 6, 5, PAL.green07); E(5, 4, 3, 3, PAL.green12); E(11, 3, 3, 4, PAL.green11); P(7, 1, 2, 3, PAL.green17); P(3, 16, 10, 9, PAL.orange02); P(2, 15, 12, 3, PAL.orange03); P(4, 22, 8, 3, PAL.brown31); break;
    case 'shelf': P(0, 0, 32, 33, PAL.brown20); P(2, 2, 28, 29, PAL.brown06); for (let r = 0; r < 3; r++) { const y = 2 + r * 10; P(2, y + 8, 28, 2, PAL.woodDeep); let bx = 3; [PAL.tomato, PAL.blue06, PAL.yellow06, PAL.teal02, PAL.pink06, PAL.violet01, PAL.green24].forEach((col, i) => { const bw = 2 + ((i + r) % 3); if (bx + bw < 29) P(bx, y + 1 + ((i * 3 + r) % 3), bw, 7 - ((i * 3 + r) % 3), col); bx += bw + 1; }); } break;
    case 'rug': P(0, 0, 48, 32, PAL.orange01); P(2, 2, 44, 28, PAL.yellow06); P(4, 4, 40, 24, PAL.orange01); for (let i = 8; i < 44; i += 8) { P(i, 14, 4, 4, PAL.cream14); P(i + 1, 12, 2, 8, PAL.cream14); } P(-1, 2, 1, 28, PAL.cream14); P(48, 2, 1, 28, PAL.cream14); break;
    case 'lamp': P(2, 0, 12, 8, PAL.yellow09); P(3, 1, 10, 2, PAL.cream10); P(2, 7, 12, 2, PAL.tan11); P(7, 9, 2, 12, PAL.brown13); P(4, 21, 8, 4, PAL.brown13); break;
    case 'sofa': P(0, 0, 32, 11, PAL.green09); P(2, 2, 28, 3, PAL.green14); P(0, 9, 32, 10, PAL.green14); P(0, 9, 32, 2, PAL.green19); P(0, 6, 5, 15, PAL.green03); P(27, 6, 5, 15, PAL.green03); P(15, 10, 1, 8, PAL.green03); P(2, 21, 3, 3, PAL.brown07); P(27, 21, 3, 3, PAL.brown07); break;
    case 'frame': P(2, 1, 12, 10, PAL.woodDeep); P(3, 2, 10, 8, PAL.blue19); P(3, 7, 10, 3, PAL.green08); P(9, 3, 2, 2, PAL.gold); P(4, 6, 4, 1, PAL.green16); break;
    case 'teddy': E(8, 13, 5, 6, PAL.brown33); E(8, 7, 5, 4, PAL.tan01); E(4, 3, 2, 2, PAL.brown33); E(12, 3, 2, 2, PAL.brown33); P(6, 6, 1, 1, PAL.outline); P(10, 6, 1, 1, PAL.outline); E(8, 9, 2, 1, PAL.tan29); E(8, 14, 3, 3, PAL.tan29); break;
    case 'bowl': E(8, 7, 7, 6, PAL.blue24); E(8, 9, 6, 4, PAL.blue11); P(6, 8, 4, 3, PAL.yellow03); P(10, 9, 2, 1, PAL.yellow03); P(5, 3, 2, 2, PAL.blue31); P(3, 14, 10, 3, PAL.woodDeep); P(5, 17, 2, 8, PAL.brown13); P(9, 17, 2, 8, PAL.brown13); break;
    case 'clock': E(8, 6, 6, 6, PAL.woodDeep); E(8, 6, 5, 5, PAL.cream19); P(8, 2, 1, 5, PAL.outline); P(8, 6, 3, 1, PAL.outline); P(8, 1, 1, 1, PAL.tomato); break;
  }
  return outline(c);
}
export function furnSprite(id, r) {
  const key = id + r; let s = ART.furn.get(key);
  if (!s) { s = r ? mirror(furnSprite(id, 0)) : furnCanvas(FURN_BY[id]); ART.furn.set(key, s); }
  return s;
}
