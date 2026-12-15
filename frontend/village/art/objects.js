// Purpose: 텃밭마을 광장 · 농장 물건 그림 — 작물 · 나무 · 가게 · 집 · 울타리 · 흙과 도구 · 감정 아이콘을 그리고 미리 굽는다.
import { PAL } from '../palette.js';
import { shade } from '../base.js';
import { ART } from '../state.js';
import { mk, R, outline, pen } from './kit.js';

// ---- 작물 ----------------------------------------------------------------
function cropCanvas(ci, s) {
  const [c, x] = mk(18, 34); const { P, E } = pen(x);
  const LG = PAL.green11, LD = PAL.green02, LL = PAL.green18, ST = PAL.green06, b = 29;
  if (s === 0) { P(5, b - 1, 6, 2, PAL.brown14); P(6, b - 2, 4, 1, PAL.brown23); P(6, b - 2, 1, 1, PAL.yellow10); P(9, b - 1, 1, 1, PAL.yellow10); return outline(c); }
  if (s === 1) { P(7, b - 4, 2, 4, ST); E(5, b - 5, 2, 1, LG); E(10, b - 6, 2, 1, LL); return outline(c); }
  if (ci === 0) {
    if (s === 2) { P(7, b - 6, 2, 6, ST); E(5, b - 6, 3, 2, LG); E(11, b - 7, 3, 2, LG); E(8, b - 9, 2, 3, LL); }
    else { E(8, b - 1, 4, 3, PAL.cream16); P(5, b - 4, 7, 1, PAL.pink04); P(6, b - 2, 2, 1, PAL.white); E(4, b - 8, 3, 3, LG); E(12, b - 9, 3, 3, LG); E(8, b - 12, 3, 4, LL); P(8, b - 12, 1, 7, LD); }
  } else if (ci === 1) {
    E(8, b - 3, s >= 3 ? 6 : 4, s >= 3 ? 4 : 3, LG); E(7, b - 5, s >= 3 ? 4 : 3, 2, LL); P(5, b - 2, 6, 1, LD);
    if (s === 3) [[4, b - 5], [11, b - 4], [8, b - 7]].forEach(([a, y]) => { P(a - 1, y, 3, 1, PAL.bubble); P(a, y - 1, 1, 3, PAL.bubble); P(a, y, 1, 1, PAL.yellow05); });
    if (s >= 4) [[4, b - 4], [11, b - 3], [8, b - 6], [13, b - 6]].forEach(([a, y]) => { P(a - 1, y, 3, 3, PAL.red07); P(a - 1, y, 1, 1, PAL.red13); P(a, y + 1, 1, 1, PAL.yellow05); P(a, y - 1, 1, 1, LD); });
  } else {
    const h = [0, 0, 7, 13, 19, 21][s];
    P(7, b - h, 2, h, ST); P(8, b - h, 1, h, LD);
    E(4, b - Math.floor(h * 0.35) - 1, 3, 2, LG); E(12, b - Math.floor(h * 0.55) - 1, 3, 2, LG);
    if (s >= 4) E(4, b - Math.floor(h * 0.75), 3, 2, LL);
    if (s === 4) { E(8, b - h - 1, 3, 3, PAL.green13); P(7, b - h - 2, 2, 1, LL); }
    if (s === 5) { E(8, b - h - 2, 6, 6, PAL.gold); E(8, b - h - 2, 5, 5, PAL.yellow02); E(8, b - h - 2, 3, 3, PAL.brown10); P(7, b - h - 3, 1, 1, PAL.slotEdge); P(9, b - h - 1, 1, 1, PAL.slotEdge); P(3, b - h - 4, 1, 1, PAL.yellow08); }
  }
  return outline(c);
}

// ---- 놓을 것 ---------------------------------------------------------------
function treeCanvas(v) {
  const [c, x] = mk(34, 46); const { P, E } = pen(x);
  P(13, 30, 6, 12, PAL.post); P(17, 30, 2, 12, PAL.brown07); P(11, 40, 10, 2, PAL.brown07);
  E(16, 19, 15, 13, PAL.green01); E(15, 17, 13, 11, PAL.green07); E(12, 13, 7, 6, PAL.green12); E(10, 10, 3, 2, PAL.green17);
  E(22, 22, 5, 3, PAL.green05);
  if (v === 1) [[7, 20], [20, 12], [24, 21], [13, 25], [17, 18]].forEach(([a, b]) => { P(a, b, 2, 2, PAL.red08); P(a, b, 1, 1, PAL.red12); });
  if (v === 2) [[7, 18], [20, 11], [25, 20], [12, 24], [16, 15], [22, 26]].forEach(([a, b]) => { P(a, b, 2, 2, PAL.pink08); P(a, b, 1, 1, PAL.white); });
  return outline(c);
}
function bushCanvas() { const [c, x] = mk(22, 18); const { P, E } = pen(x); E(10, 10, 9, 6, PAL.green05); E(9, 8, 7, 5, PAL.green10); E(6, 6, 3, 2, PAL.green15); P(12, 7, 2, 2, PAL.violet02); P(5, 11, 2, 2, PAL.violet02); return outline(c); }
function rockCanvas() { const [c, x] = mk(18, 14); const { P, E } = pen(x); E(8, 7, 7, 5, PAL.gray06); E(7, 6, 6, 4, PAL.gray09); P(4, 4, 3, 1, PAL.gray10); P(10, 9, 3, 1, PAL.gray04); return outline(c); }
function lampCanvas() { const [c, x] = mk(12, 34); const { P } = pen(x); P(4, 10, 2, 20, PAL.gray02); P(2, 29, 6, 3, PAL.gray01); P(0, 1, 10, 2, PAL.gray01); P(1, 3, 8, 7, PAL.gray01); P(2, 4, 6, 5, PAL.yellow11); P(3, 5, 2, 2, PAL.cream17); return outline(c); }
function fountainCanvas() {
  const [c, x] = mk(66, 52); const { P, E } = pen(x);
  E(32, 34, 31, 15, PAL.gray08); E(32, 33, 29, 13, PAL.tan25); E(32, 33, 26, 10, PAL.blue10); E(32, 35, 22, 7, PAL.blue07);
  P(29, 12, 6, 22, PAL.tan20); P(33, 12, 2, 22, PAL.gray08); E(32, 12, 10, 4, PAL.tan25); E(32, 11, 8, 2, PAL.blue13);
  P(31, 4, 2, 7, PAL.tan20); P(10, 30, 6, 1, PAL.blue21); P(44, 37, 7, 1, PAL.blue21);
  return outline(c);
}
function shopCanvas() {
  const [c, x] = mk(66, 60); const { P } = pen(x);
  P(2, 16, 4, 40, PAL.post); P(58, 16, 4, 40, PAL.post);
  P(0, 34, 64, 22, PAL.wood); P(0, 34, 64, 3, PAL.woodLight); P(0, 52, 64, 4, PAL.woodDeep);
  for (let i = 0; i < 4; i++) { const bx = 6 + i * 14; P(bx, 26, 11, 9, [PAL.yellow06, PAL.orange05, PAL.green21, PAL.blue20][i]); P(bx, 26, 11, 2, PAL.blackA13); P(bx + 3, 29, 5, 4, PAL.whiteA53); }
  for (let i = 0; i < 8; i++) P(i * 8, 4, 8, 13, i % 2 ? PAL.cream14 : PAL.red06);
  for (let i = 0; i < 8; i++) P(i * 8 + 1, 17, 6, 2, i % 2 ? PAL.cream14 : PAL.red06);
  P(0, 2, 64, 3, PAL.red02); P(24, 40, 16, 8, PAL.cream14); P(26, 42, 12, 1, PAL.woodDeep); P(26, 45, 9, 1, PAL.woodDeep);
  return outline(c);
}
function boardCanvas() {
  const [c, x] = mk(34, 36); const { P } = pen(x);
  P(4, 14, 3, 20, PAL.post); P(25, 14, 3, 20, PAL.post); P(0, 0, 32, 22, PAL.brown36); P(2, 2, 28, 18, PAL.tan10);
  P(4, 4, 9, 7, PAL.cream19); P(15, 5, 12, 6, PAL.cream11); P(6, 13, 10, 5, PAL.blue27); P(19, 13, 8, 5, PAL.cream19);
  P(8, 4, 1, 1, PAL.tomato); P(20, 5, 1, 1, PAL.teal02); P(10, 13, 1, 1, PAL.yellow06);
  P(0, 0, 32, 2, PAL.post);
  return outline(c);
}
function mailCanvas(col) {
  const [c, x] = mk(16, 28); const { P } = pen(x);
  P(6, 12, 3, 14, PAL.post); P(1, 4, 13, 9, col); P(2, 3, 11, 1, col); P(1, 4, 13, 1, shade(col, 0.3)); P(1, 11, 13, 2, shade(col, -0.25));
  P(4, 7, 7, 1, PAL.outline); P(13, 1, 1, 7, PAL.red05); P(13, 1, 3, 3, PAL.red10);
  return outline(c);
}
function benchCanvas() { const [c, x] = mk(34, 22); const { P } = pen(x); P(0, 2, 32, 5, PAL.wood); P(0, 9, 32, 4, PAL.tan05); P(0, 13, 32, 1, PAL.woodDeep); P(2, 13, 3, 6, PAL.brown07); P(27, 13, 3, 6, PAL.brown07); P(2, 6, 2, 4, PAL.brown07); P(28, 6, 2, 4, PAL.brown07); return outline(c); }
function binCanvas() { const [c, x] = mk(26, 22); const { P } = pen(x); P(0, 6, 24, 14, PAL.brown32); P(0, 6, 24, 2, PAL.tan05); P(0, 2, 24, 5, PAL.brown21); P(0, 2, 24, 1, PAL.brown36); P(5, 6, 2, 14, PAL.brown21); P(17, 6, 2, 14, PAL.brown21); P(9, 11, 6, 4, PAL.gold); P(10, 12, 4, 2, PAL.yellow01); return outline(c); }
function houseCanvas() {
  const [c, x] = mk(98, 90); const { P } = pen(x);
  P(70, 2, 9, 16, PAL.brown36); P(68, 0, 13, 3, PAL.brown19);
  for (let y = 0; y < 36; y++) { const inset = Math.max(0, Math.round(15 - y * 0.45)); P(inset, 4 + y, 96 - inset * 2, 1, y % 6 === 5 ? PAL.red03 : (y % 6 === 0 ? PAL.red09 : PAL.red04)); }
  for (let y = 4; y < 40; y += 6) for (let xx = (y / 6) % 2 ? 4 : 10; xx < 92; xx += 12) P(xx, y + 1, 1, 4, PAL.red03);
  P(0, 39, 96, 2, PAL.red01);
  P(4, 41, 88, 40, PAL.cream02); for (let y = 46; y < 80; y += 6) P(4, y, 88, 1, PAL.tan22);
  P(4, 41, 3, 40, PAL.woodDeep); P(89, 41, 3, 40, PAL.woodDeep); P(4, 77, 88, 4, PAL.tan04); P(4, 77, 88, 1, PAL.tan16);
  const win = (wx) => { P(wx, 50, 18, 16, PAL.woodDeep); P(wx + 2, 52, 14, 12, PAL.blue19); P(wx + 8, 52, 2, 12, PAL.woodDeep); P(wx + 2, 57, 14, 2, PAL.woodDeep); P(wx + 3, 53, 3, 2, PAL.blue30); P(wx - 1, 66, 20, 3, PAL.brown16); };
  win(10); win(62);
  [[62, 66], [66, 65], [71, 66], [75, 65], [79, 66]].forEach(([a, b], i) => P(a, b - 2, 3, 3, [PAL.pink05, PAL.yellow05, PAL.tomato, PAL.blue22, PAL.pink05][i]));
  P(34, 54, 12, 27, PAL.brown16); P(35, 55, 4, 10, PAL.brown11); P(41, 55, 4, 10, PAL.brown11); P(35, 68, 4, 10, PAL.brown11); P(41, 68, 4, 10, PAL.brown11); P(43, 66, 2, 2, PAL.gold);
  P(31, 81, 18, 3, PAL.tan16);
  return outline(c);
}
function fenceCanvas(m) {
  const [c, x] = mk(18, 20); const { P } = pen(x); const W = PAL.tan10, D = PAL.brown35, L = PAL.tan21;
  if (m & 1) { P(0, 6, 7, 2, W); P(0, 11, 7, 2, W); }
  if (m & 2) { P(9, 6, 7, 2, W); P(9, 11, 7, 2, W); }
  if (m & 4) P(7, -1, 2, 4, D);
  if (m & 8) P(7, 15, 2, 3, D);
  P(6, 3, 4, 13, W); P(9, 3, 1, 13, D); P(6, 2, 4, 1, L);
  return outline(c);
}
export const fenceSprite = (m) => { let s = ART.fence.get(m); if (!s) { s = fenceCanvas(m); ART.fence.set(m, s); } return s; };
export const mailSprite = (col) => { let s = ART.mail.get(col); if (!s) { s = mailCanvas(col); ART.mail.set(col, s); } return s; };
function soilCanvas(w) {
  const [c, x] = mk(16, 16); const b = w ? PAL.brown08 : PAL.brown26, l = w ? PAL.brown03 : PAL.brown15, h = w ? PAL.brown18 : PAL.brown38;
  R(x, 1, 1, 14, 14, b); R(x, 1, 1, 14, 1, h); for (let k = 4; k < 15; k += 4) R(x, 1, k, 14, 1, l);
  R(x, 0, 2, 1, 12, l); R(x, 15, 2, 1, 12, l); R(x, 2, 0, 12, 1, l); R(x, 2, 15, 12, 1, l);
  if (w) { R(x, 4, 6, 2, 1, PAL.brown34); R(x, 10, 10, 2, 1, PAL.brown34); R(x, 7, 2, 1, 1, PAL.brown34); }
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
  ART.tree = [treeCanvas(0), treeCanvas(1), treeCanvas(2)];
  ART.bush = bushCanvas(); ART.rock = rockCanvas(); ART.lamp = lampCanvas(); ART.fountain = fountainCanvas();
  ART.shop = shopCanvas(); ART.board = boardCanvas(); ART.bench = benchCanvas(); ART.bin = binCanvas(); ART.house = houseCanvas();
  ART.soil = [soilCanvas(false), soilCanvas(true)];
  for (let ci = 0; ci < 3; ci++) { ART.crop[ci] = []; for (let s = 0; s <= [3, 4, 5][ci]; s++) ART.crop[ci][s] = cropCanvas(ci, s); }
  ['hand', 'hoe', 'can', 'seed0', 'seed1', 'seed2'].forEach((k) => (ART.icon[k] = iconCanvas(k)));
  [...EMOTES.map((e) => e.k), 'zzz', 'mail'].forEach((k) => (ART.emo[k] = iconCanvas(k)));
}
