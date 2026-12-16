// Purpose: 텃밭마을 가축 그림 — 닭 · 양 · 젖소와 새끼의 걸음 · 먹기 · 쉬기 · 앞뒤 모습, 닭장 · 외양간 · 먹이통, 달걀 · 양털 · 우유 · 먹이를 그려 캐시하고 놓을 자리 · 누르기 상자를 낸다(순수 — 상태를 안 읽는다).
import { FUR, HERD, PAL, PET, RAMP, ROOM } from '../palette.js';
import { clamp, shade } from '../base.js';
import { chk, kit, mirror, mk, outline, rim } from './kit.js';
import { KINDS, TROUGH } from '../rules/herd.js';

// 빛은 왼쪽 위. 움직이는 동물은 사람과 같은 짙은 테두리(outline), 서 있는 것은 색 테두리(rim)를 두른다
const INK = PAL.outline;
const COAT = { white: FUR.snow, wool: FUR.wool, skin: FUR.skin, coal: HERD.spot, pink: FUR.rosy, horn: HERD.horn, red: RAMP.apple, beak: FUR.beak, shorn: HERD.shorn, chick: FUR.chick };

// 글자판 여럿을 한 장으로 잇는다 — [글자판, X, Y] 를 차례로 덮어 { rows, x, y }. 목과 몸통처럼 이음매가 없어야 하는 곳에 쓴다
function weld(list) {
  const x0 = Math.min(...list.map((q) => q[1])), y0 = Math.min(...list.map((q) => q[2])), out = [];
  for (const [rows, X, Y] of list) rows.forEach((row, j) => { const L = (out[Y - y0 + j] = out[Y - y0 + j] || []); [...row].forEach((ch, i) => { if (ch !== '.') L[X - x0 + i] = ch; }); });
  return { rows: Array.from(out, (L) => Array.from(L || [], (ch) => ch || '.').join('')), x: x0, y: y0 };
}
// 실루엣 빛 — 통처럼 둥근 몸: 등줄기에서 배까지 어두워지고(0 → 1), 앞 끝은 한 결 밝고 뒤 끝은 한 결 어둡다. 이어 붙인 부위가 한 덩이로 보인다
function roll(S, X, Y) {
  let t = 0, b = 0, n = 0; for (let i = -2; i <= 2; i++) if (S.top[X + i] !== undefined) { t += S.top[X + i]; b += S.bot[X + i]; n++; }
  t /= n; b /= n; const u = clamp((Y - t) / Math.max(5, b - t), 0, 1), l = X - S.lf[Y], r = S.rt[Y] - X;
  return clamp(u * 0.92 + (l < 1 ? -0.1 : 0) + (r < 1 ? 0.26 : r < 3 ? 0.12 : 0), 0, 1);
}

// ---- 부위 판 — 글자판을 부위로 쌓고, 부위마다 왼쪽 위 빛으로 한꺼번에 음영을 넣는다 ---------------------
// 부위 = { r 사다리, hi 가장 밝은 단, lo 가장 어두운 단, b 밝기 치우침, tag 이름표(무늬 · 옷이 고르는 자리),
//          sil 실루엣 빛, dz 바둑 섞기 세기, cast 아래 부위에 드리우는 그늘 세기, halo 둘레 가르기 세기 }
function cells(w, h) {
  const a = new Array(w * h).fill(null), over = []; let z = 0;
  const at = (X, Y) => (X >= 0 && Y >= 0 && X < w && Y < h ? a[Y * w + X] : null);
  // 글자판을 (X, Y) 에 얹는다
  const put = (rows, X, Y, leg) => {
    z++; const parts = {}, S = { top: {}, bot: {}, lf: {}, rt: {} };
    for (let j = 0; j < rows.length; j++) for (let i = 0; i < rows[j].length; i++) {
      const ch = rows[j][i], p = ch !== '.' ? leg[ch] : null; if (!p) continue;
      const gx = X + i, gy = Y + j; if (gx < 0 || gy < 0 || gx >= w || gy >= h) continue;
      const q = parts[ch] || (parts[ch] = { ...p, z, x0: 99, y0: 99, x1: -1, y1: -1 });
      a[gy * w + gx] = { p: q, r: q.r, d: 0 };
      q.x0 = Math.min(q.x0, gx); q.y0 = Math.min(q.y0, gy); q.x1 = Math.max(q.x1, gx); q.y1 = Math.max(q.y1, gy);
      if (p.sil) { q.S = S; S.top[gx] = Math.min(S.top[gx] ?? 99, gy); S.bot[gx] = Math.max(S.bot[gx] ?? -1, gy); S.lf[gy] = Math.min(S.lf[gy] ?? 99, gx); S.rt[gy] = Math.max(S.rt[gy] ?? -1, gx); }
    }
  };
  const block = (X, Y, W, H, p) => put(Array.from({ length: H }, () => 'x'.repeat(W)), X, Y, { x: p });
  // 이미 있는 부위 위에만 덧칠 — fn(x, y, 부위 안 x, 부위 안 y, 부위) 이 사다리나 { r, d } 나 밝기 차이(수)를 내면 바꾼다
  const tint = (tags, fn) => {
    const want = [].concat(tags);
    for (let Y = 0; Y < h; Y++) for (let X = 0; X < w; X++) {
      const c = a[Y * w + X]; if (!c || !want.includes(c.p.tag)) continue;
      const v = fn(X, Y, X - c.p.x0, Y - c.p.y0, c.p); if (v === undefined || v === null || v === 0) continue;
      if (Array.isArray(v)) c.r = v; else if (typeof v === 'number') c.d += v; else { if (v.r) c.r = v.r; c.d += v.d || 0; }
    }
  };
  const dot = (X, Y, W, H, col) => over.push([X, Y, W, H, col]);
  const bake = (k) => {
    for (let Y = 0; Y < h; Y++) for (let X = 0; X < w; X++) {
      const c = a[Y * w + X]; if (!c) continue; const p = c.p;
      const cx = (p.x0 + p.x1) / 2, cy = (p.y0 + p.y1) / 2, rx = Math.max(1, (p.x1 - p.x0) / 2), ry = Math.max(1, (p.y1 - p.y0) / 2);
      const hi = p.hi ?? 4, lo = p.lo ?? 1; const d = Math.hypot((X - (cx - rx * 0.4)) / (rx * 1.35 + 0.5), (Y - (cy - ry * 0.5)) / (ry * 1.35 + 0.5));
      let v = hi - (p.S ? roll(p.S, X, Y) : d / 1.12) * (hi - lo) + (chk(X, Y) ? 1 : -1) * (p.dz ?? 0.17) + (p.b || 0) + c.d;
      const up = at(X, Y - 1), lf = at(X - 1, Y);
      if (up && up.p.z > p.z) v -= up.p.cast ?? 1.1; else if (lf && lf.p.z > p.z) v -= lf.p.cast === undefined ? 0.5 : lf.p.cast * 0.45; // 위에 얹힌 부위가 드리우는 그늘
      else { const edgeOf = (n) => (n && n.p.z > p.z ? n.p.halo || 0 : 0); v -= Math.max(edgeOf(at(X, Y + 1)), edgeOf(at(X + 1, Y))); } // halo — 얹힌 머리 · 뿔의 위쪽 · 왼쪽 둘레를 가른다
      if (!at(X, Y + 1)) v -= 0.6;
      k.px(X, Y, c.r[clamp(Math.round(v), 0, 4)]);
    }
    for (const [X, Y, W, H, col] of over) k.P(X, Y, W, H, col);
  };
  return { put, block, tint, dot, bake, at };
}
function sprite(w, h, draw, edge = outline) { const [c, x] = mk(w, h); const k = kit(x), g = cells(w - 2, h - 2); draw(g, k); g.bake(k); return edge(c); }

// ---- 가축이 함께 쓰는 도우미 ------------------------------------------------------
// 눈(너비 2, 높이 n) — inner = 코가 있는 쪽(1 오른쪽 · -1 왼쪽). 큰 까만 알에 흰 점 하나가 순해 보인다. 젖소는 눈이 까만 얼룩 안이라
// 얼룩에 닿는 둘레 한 줄을 밝게 둘러 까만 알이 따로 서게 한다(흰자를 크게 두면 알은 얼룩에 묻히고 하얀 세로 줄만 남는다)
const cowEye = (g, X, Y, inner, n = 3) => {
  for (let y = Y - 1; y <= Y + n; y++) for (let x = X - 1; x <= X + 2; x++) { const c = g.at(x, y); if ((x >= X && x < X + 2) !== (y >= Y && y < Y + n) && c && c.p.tag === 'head' && c.r === COAT.coal) g.dot(x, y, 1, 1, shade(COAT.coal[4], -0.15)); }
  g.dot(X, Y, 2, n, PET.ink); g.dot(inner > 0 ? X : X + 1, Y + 1, 1, 1, PAL.white);
};
const sheepEye = (g, X, Y, inner) => { g.dot(X, Y, 2, 3, INK); g.dot(inner > 0 ? X : X + 1, Y, 1, 1, PAL.white); };
// 숙인 머리가 같은 빛깔 몸에 묻히지 않게, 머리(tag head) 둘레의 몸 한 줄을 어둡게
const napeShade = (g, tag) => g.tint(tag, (X, Y) => (g.at(X - 1, Y)?.p.tag === 'head' || g.at(X, Y + 1)?.p.tag === 'head' ? -1 : 0));
// 감은 눈 — 아래로 휜 선
const shut = (g, X, Y, w, col = INK) => { g.dot(X, Y, 1, 1, col); g.dot(X + 1, Y + 1, w - 2, 1, col); g.dot(X + w - 1, Y, 1, 1, col); };
// 털 결 물결 점 — 양털 뭉치가 쓴다
const curl = (x, y) => { const row = Math.floor(y / 4), j = ((y % 4) + 4) % 4, i = (((x + (row & 1) * 3) % 6) + 6) % 6; return j === 2 && (i === 1 || i === 2) ? -1.5 : j === 1 && (i === 0 || i === 3) ? -1.2 : j === 1 && (i === 1 || i === 2) ? 0.8 : 0.1; };

// ---- 닭(18×20 · 병아리 14×14) ------------------------------------------------------
// 닭은 동그란 공 하나에 작은 볏 · 세 갈래 꼬리 · 날개. 병아리는 머리와 몸이 한 덩이
const HEN = {
  body: ['..........t.t.', '.........tttt.', '.........ttttt', '..bbbbbbbttttt', '.bbbbbbbbbbttt', 'bbbbbbbbbbbbb.', 'bbbbbbbbbbbbb.', 'bbbbbbbbbbbbb.', '.bbbbbbbbbbb..', '..bbbbbbbbb...'],
  head: ['..hhhh.', '.hhhhhh', 'hhhhhhh', 'hhhhhhh', 'hhhhhhh', 'hhhhhhh', '.hhhhh.'],
  wing: ['.wwww.', 'wwwwww', 'wwwwww', '.ww.w.'],
  // 앉은 몸 — 다리를 덮고 밑이 넓다
  nest: ['..........t.t.', '.........tttt.', '.........ttttt', '..bbbbbbbttttt', '.bbbbbbbbbbttt', 'bbbbbbbbbbbbbb', 'bbbbbbbbbbbbbb', 'bbbbbbbbbbbbbb', 'bbbbbbbbbbbbbb', '.bbbbbbbbbbbb.'],
  front: ['....bbbbbb....', '..bbbbbbbbbb..', '.bbbbbbbbbbbb.', 'bbbbbbbbbbbbbb', 'bbbbbbbbbbbbbb', 'bbbbbbbbbbbbbb', '.bbbbbbbbbbbb.', '..bbbbbbbbbb..'],
  // 뒤에서 본 꼬리 — 끝이 셋으로 솟고 둘레에 옅은 선(k)이 있다
  fan: ['....kk....', '.kkkttkkk.', 'kttttttttk', 'kttttttttk', '.kttttttk.', '..kttttk..', '...kkkk...'],
  face: ['..hhhhhh..', '.hhhhhhhh.', 'hhhhhhhhhh', 'hhhhhhhhhh', 'hhhhhhhhhh', 'hhhhhhhhhh', '.hhhhhhhh.'],
};
const CHICK = {
  side: [
    '..hhhhh....',
    '.hhhhhhh...',
    '.hhhhhhh...',
    '.hhhhhhh..b',
    '.hhhhhhhbbb',
    '.bbbbbbbbbb',
    '.bbbbbbbbbb',
    '.bbbbbbbbb.',
    '..bbbbbbb..'],
  // 쪼기 — 동그란 몸(b)과 숙인 머리(h)를 따로 얹어 목선이 보인다
  peck: [
    '..bbbb..',
    '.bbbbbbb',
    'bbbbbbbb',
    'bbbbbbbb',
    'bbbbbbb.',
    'bbbbbbb.',
    '.bbbbb..'],
  bowed: ['.hhhh.', 'hhhhhh', 'hhhhhh', 'hhhhhh', '.hhhh.'],
  front: [
    '..hhhhhh..',
    '.hhhhhhhh.',
    '.hhhhhhhh.',
    '.hhhhhhhh.',
    '.hhhhhhhh.',
    '.bbbbbbbb.',
    'bbbbbbbbbb',
    'bbbbbbbbbb',
    '.bbbbbbbb.',
    '..bbbbbb..'],
};
// 닭 눈 2×2 — 하얀 얼굴이라 반짝임은 옅은 보랏빛 회색
const henEye = (g, X, Y) => { g.dot(X, Y, 2, 2, INK); g.dot(X, Y, 1, 1, HERD.glint[0]); };
// 세 동물이 함께 쓰는 인자 — baby 새끼 · thin 털 깎은 양 · fr 걸음 0 ~ 2 · po 는 walk(왼쪽 옆) · front · back(걸음이 있다) · eat · rest(왼쪽 옆 한 장)
function henArt(o) {
  const po = o.po, fr = o.fr || 0, rest = po === 'rest', back = po === 'back', eat = po === 'eat', W = o.baby ? COAT.chick : COAT.white, B = COAT.beak, hop = fr === 2 ? -1 : 0;
  const claw = { r: B, hi: 3, lo: 1.8 }, clawF = { r: B, hi: 1.2, lo: 0.8 }, down = { r: W, sil: 1, lo: 1.1, dz: 0.1 }, edge = { r: W, hi: 0.4, lo: 0.4, dz: 0 }, seam = { r: W, hi: 1.1, lo: 0.8, dz: 0 };
  const bodyP = { r: W, lo: 1.4, dz: 0.1 }, headP = { r: W, lo: 2, dz: 0.1 }, comb = { r: COAT.red, hi: 3.4 }, wingP = o.baby ? { r: W, hi: 4, lo: 2.7, dz: 0.05, cast: 0.2 } : { r: W, hi: 2.8, lo: 1.2, dz: 0.1 };
  if (o.baby) return sprite(14, 14, (g) => {
    if (po === 'front' || back) {
      [4, 7].forEach((X, i) => g.block(X, 10, 1, fr === i + 1 ? 1 : 2, claw));
      g.put(CHICK.front, 1, 1, { h: down, b: down }); g.put(['w', 'w', 'w'], 1, 7, { w: { ...wingP, b: -0.6 } }); g.put(['w', 'w', 'w'], 10, 7, { w: { ...wingP, b: -1 } }); g.dot(5, 0, 1, 1, W[3]); g.dot(6, 1, 1, 1, W[4]);
      if (back) { g.put(['.kk.', 'kttk', 'kttk', '.kk.'], 4, 6, { t: { r: W, hi: 4, lo: 2.6, dz: 0.05 }, k: { ...seam, cast: 0.3 } }); return; }
      g.dot(3, 4, 1, 2, PAL.white); g.dot(4, 4, 1, 2, INK); g.dot(8, 4, 1, 2, PAL.white); g.dot(7, 4, 1, 2, INK); g.dot(5, 5, 2, 1, B[2]); g.dot(5, 6, 2, 1, B[1]); g.dot(2, 6, 1, 1, PAL.red14); g.dot(9, 6, 1, 1, PAL.red14); return;
    }
    const lx = eat ? [6, 9] : fr === 1 ? [4, 8] : fr === 2 ? [6, 7] : [5, 8];
    const low = rest ? 1 : hop;
    if (!rest) for (const X of lx) g.block(X, 10, 1, 2, claw);
    if (eat) { g.put(CHICK.peck, 4, 3, { b: down }); g.put(['wwww', 'wwwk', '.kk.'], 7, 5, { w: wingP, k: edge }); g.put(CHICK.bowed, 1, 6, { h: { ...bodyP, lo: 2, halo: 1.6 } }); g.dot(3, 7, 1, 2, PAL.white); g.dot(4, 7, 1, 2, INK); g.dot(0, 9, 2, 1, B[2]); g.dot(0, 10, 1, 1, B[1]); g.dot(5, 9, 1, 1, PAL.red14); return; }
    g.put(CHICK.side, 1, 2 + low, { h: down, b: down }); g.put(['wwww', 'wwwk', '.kk.'], 6, 6 + low, { w: wingP, k: edge }); g.dot(5, 1 + low, 1, 1, W[3]);
    if (rest) shut(g, 2, 4 + low, 4); else { g.dot(3, 4 + low, 1, 2, PAL.white); g.dot(4, 4 + low, 1, 2, INK); }
    g.dot(0, 5 + low, 2, 1, B[2]); g.dot(1, 6 + low, 1, 1, B[1]); g.dot(5, 6 + low, 1, 1, PAL.red14);
  });
  return sprite(18, 20, (g) => {
    if (po === 'front' || back) {
      [5, 10].forEach((X, i) => { const up = fr === i + 1 ? 1 : 0; g.block(X, 15, 1, 2 - up, claw); g.block(X - 1, 17 - up, 3, 1, claw); });
      if (back) {
        g.put(['.rr.r.', 'rrrrrr'], 5, 0, { r: comb }); g.put(HEN.face, 3, 2, { h: headP }); g.put(HEN.front, 1, 8, { b: bodyP });
        g.put(['ww', 'ww', 'ww', '.w'], 1, 10, { w: wingP }); g.put(['ww', 'ww', 'ww', 'w.'], 13, 10, { w: { ...wingP, b: -0.6 } }); g.put(HEN.fan, 3, 7, { t: { r: W, lo: 2.6, dz: 0.1 }, k: seam });
        return;
      }
      g.put(HEN.front, 1, 8, { b: bodyP }); g.put(['ww', 'ww', 'ww', '.w'], 1, 10, { w: wingP }); g.put(['ww', 'ww', 'ww', 'w.'], 13, 10, { w: { ...wingP, b: -0.6 } });
      g.put(['.rr.r.', 'rrrrrr'], 5, 0, { r: comb }); g.put(HEN.face, 3, 2, { h: headP });
      henEye(g, 4, 5); henEye(g, 10, 5); g.dot(7, 6, 2, 1, COAT.beak[3]); g.dot(7, 7, 2, 1, COAT.beak[1]); g.dot(7, 8, 2, 2, COAT.red[2]); g.dot(7, 8, 1, 1, COAT.red[3]);
      g.dot(4, 7, 2, 1, COAT.pink[2]); g.dot(10, 7, 2, 1, COAT.pink[2]);
      return;
    }
    if (rest) {
      g.put(HEN.nest, 2, 8, { b: bodyP, t: { r: W, b: -0.3 } }); g.put(HEN.wing, 7, 12, { w: wingP });
      g.put(['.r.rr', 'rrrrr'], 3, 4, { r: comb }); g.put(HEN.head, 2, 6, { h: headP });
      shut(g, 3, 8, 4); g.dot(6, 10, 2, 1, COAT.pink[2]); g.dot(0, 9, 2, 1, COAT.beak[3]); g.dot(1, 10, 1, 1, COAT.beak[1]); g.dot(2, 11, 2, 2, COAT.red[2]); g.dot(2, 11, 1, 1, COAT.red[3]);
      return;
    }
    const lx = fr === 1 ? [10, 5] : fr === 2 ? [6, 9] : [9, 6];
    lx.forEach((X, i) => { const up = !i && fr ? 1 : 0, q = i ? claw : clawF; g.block(X, 14, 1, 4 - up, q); g.block(X - 1, 17 - up, 2, 1, q); });
    g.put(HEN.body, 2, 5, { b: bodyP, t: { r: W, b: -0.3 } });
    g.put(HEN.wing, 7, 9, { w: wingP });
    const hx = eat ? 0 : fr === 1 ? 1 : 2, hy = eat ? 9 : 2;
    g.put(['.r.rr', 'rrrrr'], hx + 1, hy - 2, { r: comb }); g.put(HEN.head, hx, hy, { h: headP });
    henEye(g, hx + 2, hy + 2); g.dot(hx + 4, hy + 4, 2, 1, COAT.pink[2]);
    if (eat) { g.dot(hx, hy + 6, 1, 2, COAT.beak[2]); g.dot(hx + 1, hy + 6, 1, 2, COAT.beak[1]); g.dot(hx + 3, hy + 6, 2, 1, COAT.red[2]); }
    else { g.dot(Math.max(0, hx - 2), hy + 3, 2, 1, COAT.beak[3]); g.dot(hx - 1, hy + 4, 1, 1, COAT.beak[1]); g.dot(hx, hy + 5, 2, 2, COAT.red[2]); g.dot(hx, hy + 5, 1, 1, COAT.red[3]); }
  });
}

// ---- 양(26×24 · 새끼 20×18) --------------------------------------------------------
// 구름 — 가장자리를 물결로 파면 테두리가 골마다 들어가 몽글몽글해진다. 속은 물결 몇 줄만
const SHEEP = {
  wool: ['.....wwww..wwww....', '...wwwwwwwwwwwwww..', '.wwwwwwwwwwwwwwwww.', 'wwwwwwwwwwwwwwwwww.', 'wwwwwwwwwwwwwwwwwww', 'wwwwwwwwwwwwwwwwwww', '.wwwwwwwwwwwwwwwwww', 'wwwwwwwwwwwwwwwwww.', 'wwwwwwwwwwwwwwwwww.', 'wwwwwwwwwwwwwwwwww.', '.wwwwwwwwwwwwwwwww.', '.wwwwwwwwwwwwwwww..', '...wwww.wwww.www...'],
  curls: [[16, 7], [11, 10], [18, 12], [13, 14]],
  // 털 깎은 몸 — 목까지 한 장
  thin: [
    '..bbb.............',
    '.bbbbb............',
    '.bbbbbbbbbbbbbbb..',
    '.bbbbbbbbbbbbbbbbb',
    '.bbbbbbbbbbbbbbbbb',
    '..bbbbbbbbbbbbbbbb',
    '..bbbbbbbbbbbbbbbb',
    '..bbbbbbbbbbbbbbbb',
    '...bbbbbbbbbbbbbbb',
    '....bbbbbbbbbbbbb.'],
  thinDown: [
    '......bbbbbbbbbbb.',
    '....bbbbbbbbbbbbbb',
    '...bbbbbbbbbbbbbbb',
    '..bbbbbbbbbbbbbbbb',
    '.bbbbbbbbbbbbbbbbb',
    '.bbbbbbbbbbbbbbbbb',
    '.bbbbbbbbbbbbbbbbb',
    '.bbbbbbbbbbbbbbbb.'],
  tail: ['.w.', 'www', 'www', '.w.'],
  face: ['..fffff', '.ffffff', 'fffffff', 'fffffff', 'fffffff', 'ffffff.', '.ffff..'],
  cap: ['..wwww..', '.wwwwwww', 'wwwwwwww', 'wwwwwwww', '.w..wwww'],
  ear: ['ee..', 'eee.', 'eeee', '.eee', '..e.'],
  front: ['....wwww..wwww....', '..wwwwwwwwwwwwww..', '.wwwwwwwwwwwwwwww.', 'wwwwwwwwwwwwwwwwww', 'wwwwwwwwwwwwwwwwww', '.wwwwwwwwwwwwwwww.', 'wwwwwwwwwwwwwwwwww', 'wwwwwwwwwwwwwwwwww', 'wwwwwwwwwwwwwwwwww', '.wwwwwwwwwwwwwwww.', 'wwwwwwwwwwwwwwwwww', 'wwwwwwwwwwwwwwwwww', '.wwwwwwwwwwwwwwww.', '...wwww.ww.wwww...'],
  fthin: ['..wwwwwwwwww..', '.wwwwwwwwwwww.', 'wwwwwwwwwwwwww', 'wwwwwwwwwwwwww', 'wwwwwwwwwwwwww', '.wwwwwwwwwwww.', '..wwwwwwwwww..'],
  fcurls: [[4, 14], [16, 14], [10, 16]],
  fface: ['.ffffffff.', 'ffffffffff', 'ffffffffff', 'ffffffffff', 'ffffffffff', '.ffffffff.', '..ffffff..'],
  fcap: ['...www.www..', '.wwwwwwwwww.', 'wwwwwwwwwwww', '.www.ww.www.'],
  // 뒤통수 · 뒤에서 본 꼬리
  nape: ['...www.www..', '.wwwwwwwwww.', 'wwwwwwwwwwww', 'wwwwwwwwwwww', '.wwwwwwwwww.', 'wwwwwwwwwwww', 'wwwwwwwwwwww', '.wwwwwwwwww.', '..wwwwwwww..'],
  rump: ['.kkkk.', 'kwwwwk', 'kwwwwk', 'kwwwwk', '.kwwk.', '..kk..'],
};
// 새끼 양 — 머리는 어른만 하고 몸은 짧은 뭉치 하나
const LAMB = {
  wool: ['...www.www..', '.wwwwwwwwww.', 'wwwwwwwwwwww', 'wwwwwwwwwwww', '.wwwwwwwwwww', 'wwwwwwwwwww.', 'wwwwwwwwwww.', '.www.www.ww.'],
  curls: [[10, 8], [12, 10]],
  fbody: ['.wwwwwwwwww.', 'wwwwwwwwwwww', 'wwwwwwwwwwww', '.wwwwwwwwww.', 'wwwwwwwwwwww', '.www.ww.www.'],
};
const CUT = new Set(['12,12', '13,12', '18,12', '19,12', '9,14', '10,14', '15,14', '16,14']); // 가위가 지나간 자국
function sheepArt(o) {
  const baby = !!o.baby, thin = !!o.thin, po = o.po, fr = o.fr || 0, rest = po === 'rest', back = po === 'back';
  const woolP = { r: COAT.wool, tag: 'wool', lo: 1.6, dz: 0.1 }, shorn = { r: COAT.shorn, tag: 'wool', sil: 1, lo: 1.3, dz: 0.08 }, capP = { r: COAT.wool, lo: 2.2, tag: 'head', dz: 0.1 }, skinP = { r: COAT.skin, hi: 3.6, lo: 1.7 }, earP = { r: COAT.skin, hi: 2, lo: 1 }, legN = { r: COAT.skin, hi: 2.6, lo: 1.4 }, legF = { r: COAT.skin, hi: 1.1, lo: 0.8 };
  const W = baby ? 20 : 26, H = baby ? 18 : 24, G = H - 3;
  return sprite(W, H, (g) => {
    const eat = po === 'eat', lh = baby ? 4 : 5;
    const leg = (X, far, up = 0) => { up = Math.min(up, 1); g.block(X, G - lh + 1, 2, lh - up, far ? legF : legN); g.dot(X, G - up, 2, 1, far ? HERD.hoof[0] : HERD.hoof[1]); };
    const curls = (list, dy = 0) => list.forEach(([X, y]) => { const Y = y + dy; g.dot(X, Y, 1, 1, COAT.wool[1]); g.dot(X + 1, Y + 1, 2, 1, COAT.wool[1]); g.dot(X + 3, Y, 1, 1, COAT.wool[1]); });
    if (po === 'front' || back) {
      const c = W / 2 - 1, fy = baby ? 3 : 6;
      (baby ? [c - 4, c + 2] : [c - 6, c + 4]).forEach((X, i) => leg(X, 0, fr === i + 1 ? 1 : 0));
      if (back) {
        const top = baby ? 0 : thin ? 3 : 2, by = baby ? 8 : thin ? 11 : 4, out = baby || thin ? 0 : 1, ey = top + (out ? 1 : 4); // 북슬북슬한 몸은 어깨 위로 나온 귀 끝만 보인다
        g.put(['..ee', 'eeee', 'eee.', '.e..'], c - 8 - out, ey, { e: { ...earP, hi: 3 } }); g.put(['ee..', 'eeee', '.eee', '..e.'], c + 4 + out, ey, { e: earP }); g.put(SHEEP.nape, c - 6, top, { w: capP });
        if (baby) g.put(LAMB.fbody, c - 6, by, { w: woolP }); else if (thin) g.put(SHEEP.fthin, c - 7, by, { w: shorn }); else { g.put(SHEEP.front, c - 9, by, { w: woolP }); curls(SHEEP.fcurls); }
        g.put(SHEEP.rump, c - 3, baby ? 9 : thin ? 11 : 10, { w: { r: COAT.wool, lo: 2.6, dz: 0.1 }, k: { r: COAT.wool, hi: 1.2, lo: 0.8, dz: 0, cast: 0.4 } });
        return;
      }
      if (baby) g.put(LAMB.fbody, c - 6, 8, { w: woolP }); else if (thin) g.put(SHEEP.fthin, c - 7, 11, { w: shorn }); else { g.put(SHEEP.front, c - 9, 4, { w: woolP }); curls(SHEEP.fcurls); }
      g.put(['..ee', 'eeee', 'eee.', '.e..'], c - 8, fy + 1, { e: { ...earP, hi: 3 } }); g.put(['ee..', 'eeee', '.eee', '..e.'], c + 4, fy + 1, { e: earP });
      g.put(SHEEP.fface, c - 5, fy, { f: skinP }); g.put(SHEEP.fcap, c - 6, fy - 3, { w: capP });
      sheepEye(g, c - 4, fy + 2, 1); sheepEye(g, c + 2, fy + 2, -1); g.dot(c - 1, fy + 4, 2, 1, COAT.skin[0]); g.dot(c - 5, fy + 5, 1, 1, PAL.red14); g.dot(c - 4, fy + 5, 1, 1, PAL.red14); g.dot(c + 3, fy + 5, 2, 1, PAL.red14);
      return;
    }
    // 다리 넷이 따로 보이게 — 먼 다리는 안쪽에 어둡게, 걸을 때 가까운 다리와 엇갈린다
    const s = fr === 1 ? 1 : fr === 2 ? -1 : 0, bob = fr === 1 ? 1 : 0;
    const low = rest ? (baby ? 3 : thin ? 5 : 4) : 0, dy = bob + low;
    if (rest) { /* 다리는 몸 밑에 접는다 */ } else if (baby) { if (s > 0) leg(10, 1); leg(7 - s, 0); leg(13 + s, 0); } else { leg(11 + s, 1); leg(16 - s, 1); leg(8 - s, 0); leg(19 + s, 0); }
    if (baby) { g.put(SHEEP.tail.slice(1), 15, 6 + low, { w: woolP }); g.put(LAMB.wool, 5, 5 + low, { w: woolP }); curls(LAMB.curls, low); }
    else if (thin) { g.put(SHEEP.tail, 21, 8 + dy, { w: woolP }); g.put(eat ? SHEEP.thinDown : SHEEP.thin, 5, eat ? 9 : 7 + dy, { b: shorn }); g.tint('wool', (X, Y) => (CUT.has(X + ',' + (Y - dy)) ? -0.8 : 0)); }
    else { g.put(SHEEP.wool, 5, 5 + low, { w: woolP }); curls(SHEEP.curls, low); }
    if (rest) {
      if (thin) g.put(['..bbbb..', '.bbbbbb.', 'bbbbbbbb', 'bbbbbbbb', 'bbbbbbbb'], 14, G - 4, { b: { r: COAT.shorn, lo: 1.6, dz: 0.08, halo: 1.2, cast: 0.6 } }); // 접은 넓적다리
      g.put(['ffff'], 6, G, { f: legN }); g.dot(5, G, 2, 1, HERD.hoof[1]);
    }
    const hx = 0, hy = eat ? G - 6 : (baby ? 4 : thin ? 5 : 6) + dy;
    g.put(SHEEP.face, hx, hy, { f: skinP }); g.put(SHEEP.ear, hx + 6, hy, { e: earP }); g.dot(hx + 7, hy + 2, 1, 2, COAT.pink[1]); g.put(SHEEP.cap, hx, hy - 3, { w: capP }); if (eat) napeShade(g, 'wool');
    if (rest) shut(g, hx + 1, hy + 2, 4); else sheepEye(g, hx + 2, hy + 2, -1);
    g.dot(hx, hy + 4, 1, 1, COAT.skin[0]); g.dot(hx + 4, hy + 5, 2, 1, PAL.red14);
  });
}

// ---- 젖소(36×30 · 송아지 26×22) ------------------------------------------------------
// 뼈대 — 어깨에서 비스듬히 올라가는 목, 턱밑 처진 살, 머리. 목과 몸통은 한 장으로 이어(weld) 이음매가 없다.
const COW = {
  // 몸통(13, 8) — 어깨 · 곧은 등 · 각진 엉덩이 · 앞가슴 · 배
  body: [
    '..bbbbbbbbbbbbbbb..',
    'bbbbbbbbbbbbbbbbbb.',
    'bbbbbbbbbbbbbbbbbbb',
    'bbbbbbbbbbbbbbbbbbb',
    'bbbbbbbbbbbbbbbbbbb',
    'bbbbbbbbbbbbbbbbbbb',
    'bbbbbbbbbbbbbbbbbbb',
    'bbbbbbbbbbbbbbbbbbb',
    'bbbbbbbbbbbbbbbbbbb',
    'bbbbbbbbbbbbbbbbbbb',
    'bbbbbbbbbbbbbbbbbb.',
    '.bbbbbbbbbbbbbbbbb.',
    '...bbbbbbbbbbbbb...'],
  // 든 목(9, 4) — 뒤통수에서 어깨로 흘러내리고, 밑은 턱에서 앞가슴으로 늘어진다
  neck: [
    '..nnn.......',
    '..nnnnn.....',
    '..nnnnnn....',
    '..nnnnnnnn..',
    '..nnnnnnnnnn',
    '..nnnnnnnnnn',
    '..nnnnnnnnnn',
    '..nnnnnnnnnn',
    '.nnnnnnnnnnn',
    'nnnnnnnnnnnn',
    'nnnnnnnnnnnn',
    '.nnnnnnnnnnn',
    '.nnnnnnnnnnn',
    '..nnnnnnnnnn',
    '..nnnnnnnnnn',
    '...nnnnnnnnn'],
  // 숙인 목(5, 9) — 어깨에서 땅 쪽으로 휘어 내려간다
  down: [
    '.......nnnnnn.',
    '.....nnnnnnnnn',
    '....nnnnnnnnnn',
    '...nnnnnnnnnnn',
    '..nnnnnnnnnnnn',
    '.nnnnnnnnnnnnn',
    '.nnnnnnnnnnnnn',
    'nnnnnnnnnnnnnn',
    'nnnnnnnnnnnnnn',
    'nnnnnnnnnnnnn.',
    'nnnnnnnnnnnn..',
    'nnnnnnnnnn....'],
  // 얼룩(10, 5) — 어깨 얼룩은 목까지 걸친다
  spots: [
    '......................',
    '......................',
    '......xxx.............',
    '.....xxxxxx......xx...',
    '.....xxxxxxxx...xxxxx.',
    '.....xxxxxxxx..xxxxxxx',
    '......xxxxxxx..xxxxxxx',
    '.......xxxxx...xxxxxxx',
    '........xx......xxxxxx',
    '.................xxxxx',
    '..................xxx.',
    '...........xxx........',
    '..........xxxxx.......',
    '..........xxxxxx......',
    '...........xxxx.......'],
  head: [
    '...hhhhhh...',
    '..hhhhhhhhh.',
    '.hhhhhhhhhhh',
    '.hhhhhhhhhhh',
    '.hhhhhhhhhhh',
    '.hhhhhhhhhhh',
    '.hhhhhhhhhhh',
    '.hhhhhhhhhhh',
    '..hhhhhhhhh.',
    '..hhhhhhhhh.',
    '...hhhhhh...'],
  patch: [
    '......xxx...',
    '.....xxxxxx.',
    '....xxxxxxxx',
    '....xxxxxxxx',
    '....xxxxxxxx',
    '....xxxxxxxx',
    '....xxxxxxxx',
    '.....xxxxxxx',
    '......xxxx..'],
  muzzle: ['.mmmmm.', 'mmmmmmm', 'mmmmmmm', 'mmmmmmm', '.mmmmm.'],
  // 숙인 머리 — 이마가 왼쪽 위, 코가 땅
  graze: [
    '....hhhhhh..',
    '..hhhhhhhhh.',
    '.hhhhhhhhhhh',
    '.hhhhhhhhhhh',
    'hhhhhhhhhhhh',
    'hhhhhhhhhhh.',
    'hhhhhhhhhhh.',
    'hhhhhhhhhh..',
    '.hhhhhhhhh..',
    '.hhhhhhhh...'],
  grazeP: [
    '......xxxx..',
    '.....xxxxxx.',
    '....xxxxxxxx',
    '....xxxxxxxx',
    '....xxxxxxxx',
    '....xxxxxxx.',
    '.....xxxxxx.',
    '......xxxx..'],
  front: [
    '.....bbbbbbbb.....',
    '...bbbbbbbbbbbb...',
    '..bbbbbbbbbbbbbb..',
    '.bbbbbbbbbbbbbbbb.',
    'bbbbbbbbbbbbbbbbbb',
    'bbbbbbbbbbbbbbbbbb',
    'bbbbbbbbbbbbbbbbbb',
    'bbbbbbbbbbbbbbbbbb',
    'bbbbbbbbbbbbbbbbbb',
    '.bbbbbbbbbbbbbbbb.',
    '.bbbbbbbbbbbbbbbb.',
    '..bbbbbbbbbbbbbb..',
    '....bbbbbbbbbb....'],
  frontP: [
    '.....xxxx.........',
    '...xxxxxx.........',
    '..xxxxx...........',
    '.xxxxx............',
    'xxxxx.............',
    'xxxxx.............',
    'xxxx............xx',
    'xxx............xxx',
    '..............xxxx',
    '..............xxx.',
    '..............xxx.'],
  backP: [
    '..................',
    '..........xxxx....',
    '..........xxxxxx..',
    '.xx.......xxxxxxx.',
    'xxxx.......xxxxxxx',
    'xxxxx.......xxxxx.',
    'xxxxx.............',
    'xxxx..............',
    '.xx...............'],
  face: [
    '...hhhhhh...',
    '.hhhhhhhhhh.',
    'hhhhhhhhhhhh',
    'hhhhhhhhhhhh',
    'hhhhhhhhhhhh',
    'hhhhhhhhhhhh',
    'hhhhhhhhhhhh',
    'hhhhhhhhhhhh',
    '.hhhhhhhhhh.',
    '.hhhhhhhhhh.'],
  faceP: [
    '...x....x...',
    '.xxx....xxx.',
    'xxxxx..xxxxx',
    'xxxxx..xxxxx',
    'xxxxx..xxxxx',
    'xxxxx..xxxxx',
    'xxxx....xxxx',
    'xxx......xxx'],
  nose: ['.mmmmmmmm.', 'mmmmmmmmmm', 'mmmmmmmmmm', 'mmmmmmmmmm', '.mmmmmmmm.'],
};
// 송아지 — 머리가 크고 몸이 짧고 다리가 길쭉하다
const CALF = {
  body: [
    '.bbbbbbbbbb..',
    'bbbbbbbbbbbb.',
    'bbbbbbbbbbbbb',
    'bbbbbbbbbbbbb',
    'bbbbbbbbbbbbb',
    'bbbbbbbbbbbbb',
    '.bbbbbbbbbbb.',
    '..bbbbbbbbb..'],
  neck: [
    '...nn..',
    '..nnnn.',
    '..nnnnn',
    '.nnnnnn',
    '.nnnnnn',
    '.nnnnnn',
    '..nnnnn',
    '..nnnnn'],
  down: [
    '.....nnnn',
    '...nnnnnn',
    '..nnnnnnn',
    '.nnnnnnnn',
    'nnnnnnnn.',
    'nnnnnnn..',
    'nnnnnn...'],
  spots: [
    '...xxxx......',
    '...xxxxx..xx.',
    '...xxxxx.xxxx',
    '....xxx..xxxx',
    '.........xxxx',
    '..........xx.'],
  head: [
    '...hhhhh...',
    '.hhhhhhhhh.',
    '.hhhhhhhhhh',
    'hhhhhhhhhhh',
    'hhhhhhhhhhh',
    'hhhhhhhhhhh',
    'hhhhhhhhhhh',
    '.hhhhhhhhh.',
    '..hhhhhhh..'],
  patch: [
    '.....xxx...',
    '....xxxxxx.',
    '....xxxxxxx',
    '....xxxxxxx',
    '....xxxxxxx',
    '....xxxxxxx',
    '.....xxxxxx',
    '......xxxx.'],
  muzzle: ['.mmmm.', 'mmmmmm', 'mmmmmm', '.mmmm.'],
  // 숙인 머리 — 어른처럼 이마가 왼쪽 위, 코가 땅
  graze: [
    '...hhhhh..',
    '.hhhhhhhh.',
    '.hhhhhhhhh',
    'hhhhhhhhhh',
    'hhhhhhhhhh',
    'hhhhhhhhh.',
    '.hhhhhhh..'],
  grazeP: [
    '....xxxx..',
    '...xxxxxx.',
    '...xxxxxxx',
    '...xxxxxxx',
    '...xxxxxx.',
    '....xxxx..'],
  front: ['..bbbbbbbb..', '.bbbbbbbbbb.', 'bbbbbbbbbbbb', 'bbbbbbbbbbbb', 'bbbbbbbbbbbb', 'bbbbbbbbbbbb', 'bbbbbbbbbbbb', 'bbbbbbbbbbbb', '.bbbbbbbbbb.', '...bbbbbb...'],
};
const spotOn = (map, sx, sy) => (X, Y) => ((map[Y - sy] || '')[X - sx] === 'x' ? { r: COAT.coal, d: -0.5 } : undefined);
const FORM = new Set(['17,14', '18,15', '18,16', '18,17', '17,18', '26,15', '25,16', '25,17', '25,18', '26,19']);
function cowArt(o) {
  const baby = !!o.baby, po = o.po, fr = o.fr || 0, coal = COAT.coal, eat = po === 'eat', rest = po === 'rest', back = po === 'back';
  const W = baby ? 26 : 36, H = baby ? 22 : 30, G = H - 3;
  const hide = { r: COAT.white, tag: 'body', sil: 1, lo: 1.2, dz: 0.1 }, headP = { r: COAT.white, tag: 'head', lo: 1.6, dz: 0.1, halo: 1.2 }, nose = { r: COAT.pink, hi: 3.8, lo: 1.4, dz: 0.08 }, horn = { r: COAT.horn, lo: 2, cast: 0.4, halo: 1.4 }, legN = { r: COAT.white, hi: 3.2, lo: 1.4, dz: 0.1 }, legF = { r: COAT.white, hi: 1.4, lo: 0, dz: 0.1 };
  const strap = { r: COAT.red, hi: 2.6, lo: 1 }, earB = { r: coal, hi: 3.6, lo: 1.6, cast: 0.8 }, a = fr === 1 ? 1 : fr === 2 ? -1 : 0, bob = fr === 1 ? 1 : 0;
  return sprite(W, H, (g) => {
    // 다리 — 위는 몸에 묻히고 아래는 발굽
    const leg = (X, w, top, p, up = 0) => { g.block(X, top, w, G - top + 1 - up, p); g.dot(X, G - up, w, 1, coal[p === legF ? 1 : 2]); };
    const torso = (list, map, sx, sy) => { const t = weld(list); g.put(t.rows, t.x, t.y, { b: hide, n: hide }); g.tint('body', spotOn(map, sx, sy)); };
    if (po === 'front' || back) {
      const L = W / 2 - 2, R2 = W / 2 - 1, u1 = fr === 1 ? 1 : 0, u2 = fr === 2 ? 1 : 0; // 가운데 두 칸 · 드는 다리
      const tail = (y, n) => { g.put(['.qq.', ...Array(n - 1).fill('kqqk')], L - 1, y, { q: { r: COAT.white, lo: 2.6, dz: 0, cast: 0 }, k: { r: COAT.white, hi: 0.9, lo: 0.4, dz: 0, cast: 0 } }); g.put(['.xx.', 'xxxx', 'xxxx', '.xx.'], L - 1 + u2 - u1, y + n, { x: { r: coal, hi: 3 } }); };
      if (baby) {
        leg(L - 4, 3, 14, legN, u1); leg(R2 + 2, 3, 14, legN, u2);
        if (back) {
          g.put(['eee.', 'eeee', '.eee'], L - 9, 3, { e: earB }); g.put(['.eee', 'eeee', 'eee.'], R2 + 6, 3, { e: earB });
          g.put(COW.face.slice(0, 9), L - 5, 0, { h: headP }); g.tint('head', spotOn(COW.faceP, L - 5, 0));
          g.put(CALF.front, L - 5, 7, { b: hide }); g.tint('body', (X, Y, i, j) => ((i < 3 && j > 4 && j < 8) || (i > 7 && j > 1 && j < 5) ? { r: coal, d: -0.5 } : undefined));
          tail(9, 4); return;
        }
        g.put(CALF.front, L - 5, 7, { b: hide }); g.tint('body', (X, Y, i, j) => ((i < 3 && j > 2 && j < 7) || (i > 8 && j > 5 && j < 9) ? { r: coal, d: -0.5 } : undefined));
        g.put(['eee.', 'eeee', '.eee'], L - 9, 3, { e: earB }); g.put(['.eee', 'eeee', 'eee.'], R2 + 6, 3, { e: earB }); g.dot(L - 8, 4, 2, 1, COAT.pink[2]); g.dot(R2 + 7, 4, 2, 1, COAT.pink[2]);
        g.put(COW.face.slice(0, 9), L - 5, 0, { h: headP }); g.tint('head', spotOn(COW.faceP, L - 5, 0));
        g.put(['.mmmmmm.', 'mmmmmmmm', 'mmmmmmmm', '.mmmmmm.'], L - 3, 6, { m: nose });
        cowEye(g, L - 3, 3, 1, 3); cowEye(g, R2 + 2, 3, -1, 3); g.dot(L - 1, 7, 1, 1, COAT.pink[0]); g.dot(R2 + 1, 7, 1, 1, COAT.pink[0]);
        return;
      }
      leg(L - 3, 2, 20, legF, u2); leg(R2 + 2, 2, 20, legF, u1); leg(L - 7, 3, 18, legN, u1); leg(R2 + 5, 3, 18, legN, u2);
      if (back) {
        g.put(['uuuuuu', 'uuuuuu', '.u..u.'], L - 2, 20, { u: nose });
        g.put(['oo.', 'oo.', '.oo'], L - 6, 1, { o: horn }); g.put(['.oo', '.oo', 'oo.'], R2 + 4, 1, { o: { ...horn, b: -0.6 } });
        g.put(['eeee.', 'eeeee', '.eeee', '..ee.'], L - 10, 5, { e: earB }); g.put(['.eeee', 'eeeee', 'eeee.', '.ee..'], R2 + 6, 5, { e: earB });
        g.put(COW.face, L - 5, 3, { h: headP }); g.tint('head', spotOn(COW.faceP, L - 5, 3));
        g.put(COW.front, L - 8, 8, { b: hide }); g.tint('body', spotOn(COW.backP, L - 8, 8)); tail(10, 7);
        return;
      }
      g.put(COW.front, L - 8, 8, { b: hide }); g.tint('body', spotOn(COW.frontP, L - 8, 8));
      g.put(['eeee.', 'eeeee', '.eeee', '..ee.'], L - 10, 5, { e: earB }); g.put(['.eeee', 'eeeee', 'eeee.', '.ee..'], R2 + 6, 5, { e: earB }); g.dot(L - 9, 6, 3, 1, COAT.pink[2]); g.dot(R2 + 7, 6, 3, 1, COAT.pink[2]);
      g.put(['oo.', 'oo.', '.oo'], L - 6, 1, { o: horn }); g.put(['.oo', '.oo', 'oo.'], R2 + 4, 1, { o: { ...horn, b: -0.6 } });
      g.put(COW.face, L - 5, 3, { h: headP }); g.tint('head', spotOn(COW.faceP, L - 5, 3));
      g.put(COW.nose, L - 4, 11, { m: nose });
      cowEye(g, L - 3, 6, 1, 4); cowEye(g, R2 + 2, 6, -1, 4); g.dot(L - 2, 12, 1, 2, COAT.pink[0]); g.dot(R2 + 2, 12, 1, 2, COAT.pink[0]);
      g.dot(L - 3, 16, 8, 1, COAT.red[1]); g.put(['cc', 'cc'], L, 17, { c: { r: RAMP.coin, cast: 0 } });
      return;
    }
    // 접은 앞다리 — 발굽이 앞으로 나온다. 엎드리면 몸이 low 만큼 내려온다
    const lid = COAT.white[2], low = rest ? (baby ? 4 : 7) : 0;
    const fold = (X, w) => { g.put(['.' + 'l'.repeat(w), 'l'.repeat(w + 1)], X, G - 1, { l: { ...legN, halo: 1 } }); g.dot(X, G, 2, 1, coal[2]); };
    if (baby) {
      g.put(['qq', '.q', '.q', '.q', '.q'], 21, 9 + low, { q: { r: COAT.white, hi: 2.6, lo: 1 } }); g.put(['x', 'x'], 22, 14 + low, { x: { r: coal, hi: 3 } });
      if (!rest) { leg(12 + a, 2, 13, legF); leg(17 - a, 2, 13, legF); leg(10 - a, 2, 13, legN); leg(19 + a, 2, 12, legN); }
      torso(eat ? [[CALF.down, 4, 8], [CALF.body, 9, 8]] : [[CALF.neck, 6, 5 + bob + low], [CALF.body, 9, 8 + low]], CALF.spots, 9, 8 + low);
      if (rest) fold(6, 6);
      if (eat) {
        const hx = 0, hy = 11;
        g.put(['eee.', 'eeee', '.eee'], hx + 8, hy + 1, { e: earB }); g.dot(hx + 9, hy + 2, 2, 1, COAT.pink[2]);
        g.put(CALF.graze, hx, hy, { h: headP }); g.tint('head', spotOn(CALF.grazeP, hx, hy));
        g.put(CALF.muzzle, hx, hy + 5, { m: nose }); g.dot(hx + 1, hy + 6, 1, 1, COAT.pink[0]); g.dot(hx + 4, hy + 6, 1, 1, COAT.pink[0]);
        cowEye(g, hx + 5, hy + 2, -1, 3);
        return;
      }
      const hx = 0, hy = 1 + bob + low;
      g.put(['eee.', 'eeee', '.eee'], hx + 9, hy + 2, { e: earB }); g.dot(hx + 10, hy + 3, 2, 1, COAT.pink[2]);
      g.put(CALF.head, hx, hy, { h: headP }); g.tint('head', spotOn(CALF.patch, hx, hy));
      g.put(CALF.muzzle, hx, hy + 6, { m: nose }); g.dot(hx + 1, hy + 7, 1, 1, COAT.pink[0]); g.dot(hx + 4, hy + 7, 1, 1, COAT.pink[0]);
      if (rest) shut(g, hx + 4, hy + 4, 4, lid); else cowEye(g, hx + 5, hy + 3, -1, 3);
      return;
    }
    // 꼬리
    g.put(['qq', '.q', '.q', '.q', '.q', '.q', '.q', '.q'], 32, 9 + low, { q: { r: COAT.white, hi: 2.6, lo: 1 } }); g.put(['xx', 'xx', 'xx', '.x'], 32, (fr === 2 ? 16 : 17) + low, { x: { r: coal, hi: 3 } });
    if (!rest) {
      leg(17 + a, 3, 19, legF); leg(23 - a, 3, 19, legF);
      g.put(['uuuuu', '.u.u.'], 20, 21, { u: nose });
      leg(13 - a, 3, 19, legN); g.put(['ttttt', '.tttt', '..ttt', '..ttt', '..ttt', '..ttt', '..ttt', '..ttt', '..ttt'], 26 + a, 19, { t: legN }); g.dot(28 + a, G, 3, 1, coal[2]);
    }
    torso(eat ? [[COW.down, 5, 9], [COW.body, 13, 8]] : [[COW.neck, 9, 4 + bob + low], [COW.body, 13, 8 + low]], COW.spots, 10, 5 + low);
    // 어깨 · 넓적다리 선 — 큰 흰 배가 밋밋하지 않게
    g.tint('body', (X, Y) => (FORM.has(X + ',' + (Y - low)) ? -1 : 0));
    if (rest) fold(8, 9);
    if (eat) {
      const hx = 0, hy = 15;
      g.put(['.rr.....', '.rrr....', '...rrr..', '.....rr.', '......rr', '......rr', '......rr', '......rr', '.....rr.'], 8, 11, { r: strap }); g.put(['cc', 'cc'], 13, 20, { c: { r: RAMP.coin } });
      g.put(COW.graze, hx, hy, { h: headP }); g.tint('head', spotOn(COW.grazeP, hx, hy));
      g.put(COW.muzzle, hx, hy + 8, { m: nose }); g.dot(hx + 1, hy + 9, 1, 1, COAT.pink[0]); g.dot(hx + 4, hy + 9, 1, 1, COAT.pink[0]);
      g.put(['.oo', 'oo.'], hx + 6, hy - 1, { o: horn }); g.put(['eeee.', 'eeeee', '.eeee'], hx + 10, hy + 1, { e: earB }); g.dot(hx + 12, hy + 2, 2, 1, COAT.pink[2]);
      cowEye(g, hx + 6, hy + 3, -1, 4);
      return;
    }
    const hx = 0, hy = 2 + bob + low;
    g.put(['..rr', '..rr', '..rr', '..rr', '.rr.', '.rr.', 'rr..', 'rr..'], 11, 7 + bob + low, { r: strap }); g.put(['cc', 'cc'], 10, 14 + bob + low, { c: { r: RAMP.coin } });
    g.put(['.oo', '.oo', 'oo.'], hx + 8, hy - 2, { o: horn }); g.put(['oo', 'oo'], hx + 4, hy - 1, { o: { ...horn, b: -0.9 } });
    g.put(COW.head, hx, hy, { h: headP }); g.tint('head', spotOn(COW.patch, hx, hy));
    g.put(COW.muzzle, hx, hy + 7, { m: nose }); g.dot(hx + 2, hy + 10, 3, 1, COAT.pink[1]);
    g.put(['eeee.', 'eeeee', '.eeee'], hx + 10, hy + 2, { e: earB }); g.dot(hx + 12, hy + 3, 2, 1, COAT.pink[2]);
    g.dot(hx + 1, hy + 8, 1, 1, COAT.pink[0]); g.dot(hx + 4, hy + 8, 1, 1, COAT.pink[0]);
    if (rest) shut(g, hx + 5, hy + 5, 4, lid); else cowEye(g, hx + 6, hy + 3, -1, 4);
  });
}

// ---- 서 있는 것 · 생산품 -----------------------------------------------------------
// 널 지붕 — 줄마다 어긋난 널, 위가 밝다. 위로 갈수록 양끝이 좁아진다(맨 윗줄 inset)
function shingles(k, X, Y, W, H, r, inset) {
  for (let j = 0; j < H; j++) {
    const row = Math.floor(j / 4), jj = j % 4, cut = Math.max(0, Math.round(inset * (1 - j / H)));
    for (let i = cut; i < W - cut; i++) {
      const ii = (i + (row & 1) * 3) % 6; let v = 3.1 - (j / H) * 1.5 - (i / W) * 0.6 + (chk(X + i, Y + j) ? 0.15 : -0.15);
      if (jj === 3) v -= 1.2; else if (jj === 0) v += 0.4; if (ii === 5 && jj !== 0) v -= 0.8;
      k.px(X + i, Y + j, r[clamp(Math.round(v), 0, 4)]);
    }
  }
}
function planks(k, X, Y, W, H, r, gap = 5) {
  for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) { let v = 2.6 - (i / W) * 0.9 - (j / H) * 0.5 + (chk(X + i, Y + j) ? 0.14 : -0.14); if (i % gap === gap - 1) v -= 1.3; else if (i % gap === 0) v += 0.5; k.px(X + i, Y + j, r[clamp(Math.round(v), 0, 4)]); }
}
function coopArt() { // 닭장 34×48(칸 둘 폭)
  const [c, x] = mk(34, 48), k = kit(x), W = RAMP.plank, B = RAMP.bark;
  for (const X of [4, 25]) { k.P(X, 38, 3, 8, B[2]); k.P(X, 38, 1, 8, B[3]); k.P(X + 2, 38, 1, 8, B[1]); }
  k.P(7, 40, 18, 2, B[0]);
  planks(k, 3, 18, 26, 21, W); k.P(3, 37, 26, 2, W[1]); k.P(3, 38, 26, 1, W[0]);
  // 문 · 둥근 윗변
  k.P(7, 24, 9, 14, B[0]); k.P(8, 23, 7, 1, B[0]); k.P(8, 25, 7, 13, HERD.hole[0]); k.P(9, 24, 5, 1, HERD.hole[0]); k.P(6, 24, 1, 14, W[4]); k.P(16, 24, 1, 14, W[1]); k.P(8, 22, 7, 1, W[4]); k.px(7, 23, W[4]); k.px(15, 23, W[2]);
  k.P(8, 34, 7, 4, HERD.hay[2]); k.D(8, 34, 7, 2, HERD.hay[3]); k.P(8, 37, 7, 1, HERD.hay[0]); k.px(9, 33, HERD.hay[3]); k.px(12, 33, HERD.hay[2]);
  // 창(철망)
  k.box(19, 24, 8, 8, RAMP.wood, 2); k.P(20, 25, 6, 6, HERD.hole[2]); for (let i = 0; i < 6; i++) for (let j = 0; j < 6; j++) if ((i + j) % 3 === 0) k.px(20 + i, 25 + j, RAMP.wood[4]);
  // 사다리 판
  for (let j = 0; j < 8; j++) { k.P(8 - (j >> 2), 38 + j, 8, 1, j % 2 ? W[3] : W[1]); }
  shingles(k, 0, 5, 32, 16, HERD.moss, 8); k.P(8, 4, 16, 1, HERD.moss[4]); k.P(0, 21, 32, 1, HERD.moss[0]);
  k.P(19, 0, 1, 5, B[1]); k.dots(16, 0, ['.aa..', 'abbaa', '.bb..'], { a: 'apple.3', b: 'apple.2' });
  return rim(c);
}
function barnArt() { // 외양간 66×54(칸 넷 폭)
  const [c, x] = mk(66, 54), k = kit(x), W = RAMP.wood, C = RAMP.cloth;
  planks(k, 4, 22, 56, 30, RAMP.plank, 7); k.P(4, 50, 56, 2, RAMP.plank[1]); k.P(4, 51, 56, 1, RAMP.plank[0]);
  // 큰 문 둘 — 가새
  for (const X of [19, 32]) {
    k.box(X, 28, 13, 23, W, 2); k.P(X + 2, 30, 9, 19, W[1]);
    for (let j = 0; j < 19; j++) { const i = Math.round(j * 8 / 18); k.px(X + 2 + i, 30 + j, W[4]); k.px(X + 2 + i, 31 + j > 48 ? 48 : 31 + j, W[3]); k.px(X + 10 - i, 30 + j, W[3]); }
  }
  k.P(18, 27, 28, 1, C[3]); k.P(31, 28, 2, 23, RAMP.bark[0]); k.P(29, 39, 1, 3, RAMP.coin[2]); k.P(34, 39, 1, 3, RAMP.coin[2]);
  // 작은 창 둘
  for (const X of [8, 50]) { k.box(X, 32, 7, 8, W, 3); k.P(X + 1, 33, 5, 6, HERD.pane[0]); k.P(X + 1, 33, 2, 2, PAL.white); k.P(X + 3, 33, 1, 6, W[1]); k.P(X + 1, 36, 5, 1, W[1]); }
  shingles(k, 0, 5, 64, 20, HERD.clay, 15); k.P(15, 4, 34, 1, HERD.clay[4]); k.P(0, 25, 64, 1, HERD.clay[0]);
  // 지붕 밑 건초 창
  k.box(26, 10, 12, 11, C, 2); k.P(27, 11, 10, 9, HERD.hole[1]); k.P(27, 15, 10, 5, HERD.hay[2]); k.D(27, 15, 10, 2, HERD.hay[3]); k.px(28, 14, HERD.hay[3]); k.px(31, 14, HERD.hay[2]); k.px(34, 14, HERD.hay[3]); k.P(27, 19, 10, 1, HERD.hay[0]); k.P(31, 11, 1, 3, W[2]);
  return rim(c);
}
function troughArt(fill) { // 먹이통 18×20 — 0 빔 · 1 조금 · 2 가득
  const [c, x] = mk(18, 20), k = kit(x), W = RAMP.wood;
  k.P(2, 14, 2, 4, RAMP.bark[2]); k.P(12, 14, 2, 4, RAMP.bark[1]);
  if (fill > 1) { k.ball(7, 7, 6, 3, HERD.hay, 1, 4, 3.4); for (const [a, b] of [[3, 6], [6, 4], [10, 6], [8, 8]]) k.px(a, b, HERD.hay[4]); }
  else {
    k.P(0, 5, 16, 3, W[1]); k.P(0, 5, 16, 1, W[3]); k.P(1, 6, 14, 2, RAMP.bark[0]);
    if (fill) { k.P(2, 7, 12, 1, HERD.hay[2]); k.P(4, 6, 6, 1, HERD.hay[3]); k.px(5, 6, HERD.hay[4]); k.px(12, 7, HERD.hay[1]); k.px(3, 7, HERD.hay[3]); }
  }
  k.box(0, 8, 16, 7, W, 2); k.P(1, 11, 14, 1, W[1]); k.px(2, 9, RAMP.bark[0]); k.px(13, 9, RAMP.bark[0]);
  return rim(c);
}
// 생산품 · 작은 그림 18×18
function eggArt() { const [c, x] = mk(18, 18), k = kit(x); const g = cells(16, 16); g.put(['...eeee...', '..eeeeee..', '..eeeeee..', '.eeeeeeee.', '.eeeeeeee.', 'eeeeeeeeee', 'eeeeeeeeee', 'eeeeeeeeee', 'eeeeeeeeee', '.eeeeeeee.', '.eeeeeeee.', '...eeee...'], 3, 3, { e: { r: HERD.egg, lo: 1.3 } }); g.bake(k); return rim(c); }
function woolArt() {
  return sprite(18, 18, (g) => { g.put(['....www...', '..wwwwwww.', '.wwwwwwwww', 'wwwwwwwwww', 'wwwwwwwwww', '.wwwwwwwww', 'wwwwwwwwww', '.wwwwwwww.', '...www....'].map((r) => r + '..'), 3, 4, { w: { r: COAT.wool, tag: 'w', lo: 1.3 } }); g.tint('w', curl); g.put(['ssssssssss'], 3, 8, { s: { r: PET.rose } }); g.put(['s.s', 's.s'], 6, 9, { s: { r: PET.rose } }); }, rim);
}
function milkArt() {
  const [c, x] = mk(18, 18), k = kit(x), C = HERD.milk;
  k.P(6, 0, 4, 2, ROOM.quilt[2]); k.P(6, 0, 4, 1, PET.dish[3]); k.P(6, 2, 4, 2, C[2]); k.P(6, 2, 1, 2, C[4]); k.P(5, 4, 6, 1, C[2]);
  for (let j = 0; j < 11; j++) for (let i = 0; i < 8; i++) k.px(4 + i, 5 + j, C[clamp(Math.round(3.4 - 1.6 * (j / 10) + (i === 0 ? 1 : i === 7 ? -1 : 0) + (chk(4 + i, 5 + j) ? 0.18 : -0.18)), 0, 4)]);
  k.P(4, 9, 8, 4, ROOM.quilt[3]); k.P(4, 9, 1, 4, PET.dish[3]); k.P(11, 9, 1, 4, ROOM.quilt[2]); k.P(7, 10, 2, 2, C[4]); k.px(5, 6, PAL.white);
  return rim(c);
}
function feedArt() { // 먹이 자루 — 목을 묶고 이름표 띠에 낟알을 그렸다
  const [c, x] = mk(18, 18), k = kit(x), S = RAMP.plank, M = HERD.moss, g = cells(16, 16);
  g.put(['..ssssssss..', '.ssssssssss.', 'ssssssssssss', 'ssssssssssss', 'ssssssssssss', 'ssssssssssss', 'ssssssssssss', 'ssssssssssss', 'ssssssssssss', 'ssssssssssss', '.ssssssssss.'], 2, 5, { s: { r: S, hi: 4, lo: 1 } });
  g.put(['.s..ss..s.', '.ssssssss.', '..ssssss..'], 3, 1, { s: { r: S, hi: 4, lo: 1.6 } });
  g.bake(k); k.P(5, 4, 6, 1, RAMP.bark[1]); k.P(4, 5, 8, 1, S[1]);
  k.P(2, 9, 12, 4, M[2]); k.P(2, 9, 1, 4, M[3]); k.P(13, 9, 1, 4, M[1]); k.P(5, 10, 2, 2, HERD.hay[3]); k.P(9, 10, 2, 2, HERD.hay[3]); k.px(6, 11, HERD.hay[1]); k.px(10, 11, HERD.hay[1]); k.px(7, 9, HERD.hay[3]); k.px(8, 9, HERD.hay[2]);
  return rim(c);
}

// ---- 내보내는 것 -----------------------------------------------------------------
// 동물 — kind 는 rules/herd.js KINDS 의 줄, st 는 decHerd 의 꼴(0 새끼 · 1 다 자람 · 2 거둘 것 있음), dir · frame · pose 는 walk 가 낸 그대로다. 모르는 종류(뒤 판이 더한 것)는
// walk 처럼 null 을 낸다. 걸음이 1 · 2 가 아니면 선 장이다. 양만 거둘 것이 차면 북슬북슬하고 아니면 홀쭉하다. 먹기 · 쉬기는 옆 모습뿐이라 앞 · 뒤로 온 동물은 왼쪽을 보고 먹고 쉰다
const PAINT = { hen: henArt, sheep: sheepArt, cow: cowArt };
const BAKED = new Map();
const baked = (key, fn) => { let s = BAKED.get(key); if (!s) BAKED.set(key, (s = fn())); return s; };
const lookOf = (id, st) => (!st ? 'baby' : id === 'sheep' && st === 1 ? 'thin' : 'full');
const viewOf = (dir, pose) => (pose === 'eat' || pose === 'rest' ? pose : dir === 0 ? 'front' : dir === 1 ? 'back' : 'walk');
export function herdSprite(kind, st, dir, frame, pose) {
  const k = KINDS[kind]; if (!k) return null;
  const look = lookOf(k.id, st), po = viewOf(dir, pose), fr = po !== 'eat' && po !== 'rest' && (frame === 1 || frame === 2) ? frame : 0, key = k.id + '.' + look + '.' + po + fr;
  const left = baked(key, () => PAINT[k.id]({ [look]: 1, po, fr }));
  return dir === 3 ? baked(key + 'r', () => mirror(left)) : left;
}
// 우리 집 — id 는 pens 의 우리(hen 닭장 · big 외양간). 모르는 우리는 null
const HOUSES = { hen: coopArt, big: barnArt };
export const penHouseSprite = (id) => (Object.hasOwn(HOUSES, id) ? baked('house.' + id, HOUSES[id]) : null);
// 먹이통 — fill 0 아래 빔 · 2 아래 조금 · 2 부터 가득(그림은 셋뿐이다)
export const troughSprite = (fill) => { const n = fill >= 2 ? 2 : fill > 0 ? 1 : 0; return baked('trough' + n, () => troughArt(n)); };
// 생산품 — KINDS 의 줄(달걀 · 양털 · 우유) · 먹이
const GOODS = { hen: eggArt, sheep: woolArt, cow: milkArt };
export const goodSprite = (kind) => (KINDS[kind] ? baked('good' + kind, GOODS[KINDS[kind].id]) : null);
export const feedSprite = () => baked('feed', feedArt);
// 꼴마다 — w · h 그림 칸(발 점은 가운데 · 맨 아랫줄) · fw 앞뒤에서 본 폭 · up 보이는 높이 [옆, 앞, 뒤, 먹기, 쉬기] · sh 바닥 그림자 [옆 반너비, 반높이, 몸이 머리 반대쪽으로 치우친 만큼, 앞뒤 반너비]
const CARD = {
  hen: { baby: { w: 14, h: 14, fw: 12, up: [14, 14, 14, 11, 12], sh: [4, 1, 0, 4] }, full: { w: 18, h: 20, fw: 16, up: [20, 20, 20, 15, 16], sh: [5, 1, 0, 5] } },
  sheep: { baby: { w: 20, h: 18, fw: 18, up: [17, 18, 18, 13, 14], sh: [6, 1, 1, 5] }, thin: { w: 26, h: 24, fw: 18, up: [22, 21, 21, 16, 17], sh: [9, 2, 2, 7] }, full: { w: 26, h: 24, fw: 20, up: [21, 21, 22, 19, 17], sh: [9, 2, 2, 8] } },
  cow: { baby: { w: 26, h: 22, fw: 22, up: [21, 22, 22, 14, 17], sh: [7, 1, 2, 6] }, full: { w: 36, h: 30, fw: 24, up: [30, 29, 29, 22, 23], sh: [13, 2, 4, 9] } },
};
const VIEWS = ['walk', 'front', 'back', 'eat', 'rest'];
// walk 가 낸 { x, y, dir, pose } 에 놓을 왼쪽 위 점 · 그리는 차례 · 바닥 그림자
export function herdSpot(kind, st, p) {
  const k = KINDS[kind]; if (!k) return null;
  const { w, h, sh: [rx, ry, off, frx] } = CARD[k.id][lookOf(k.id, st)], po = viewOf(p.dir, p.pose), side = po !== 'front' && po !== 'back';
  return { x: p.x - w / 2, y: p.y - h + 1, sy: p.y, sh: side ? [p.x + (p.dir === 3 ? -off : off), p.y - 1, rx, ry] : [p.x, p.y - 1, frx, ry] };
}
// 누르기 상자 — 발 점에서 잰 { x, y, w, h }(사람 상자 personBox 와 같은 꼴, 위 끝 y 가 머리 위에 무엇을 띄울 높이다). 걸음마다 흔들리지 않게 세 걸음을 함께 감싼다
export function herdBox(kind, st, dir, pose) {
  const k = KINDS[kind]; if (!k) return null;
  const { w, fw, up } = CARD[k.id][lookOf(k.id, st)], v = VIEWS.indexOf(viewOf(dir, pose)), W = v === 1 || v === 2 ? fw : w;
  return { x: -W / 2, y: 1 - up[v], w: W, h: up[v] };
}
// 우리 집 · 먹이통을 놓을 자리 — house 는 pens 가 낸 네모. 외양간은 지붕 끝이 장면 위로 나가지 않게 한 점 내려 선다
export function penHouseSpot(id, house) {
  const foot = (house.y + house.h) * 16, hen = id === 'hen';
  return { x: house.x * 16 - 1, y: foot + (hen ? 1 - 48 : 2 - 54), sy: foot - 2, sh: [house.x * 16 + house.w * 8, foot - 2, house.w * 8 - 1, 2] };
}
export const troughSpot = () => ({ x: TROUGH.x * 16 - 1, y: TROUGH.y * 16 - 3, sy: TROUGH.y * 16 + 12, sh: [TROUGH.x * 16 + 8, TROUGH.y * 16 + 14, 7, 1] });
