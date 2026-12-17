// Purpose: 텃밭마을 강아지 · 고양이 그림 — 생김새 일곱 · 입은 것 셋으로 새끼와 어른의 서기 · 걷기 · 앉기 · 자기 · 먹기 도트 그림을 26×25 칸에 굽고, 밥그릇 · 하트 그림과 발 점에서 잰 자리(누르기 상자 · 이름표 높이 · 그릇 자리 · 그림자), 오래 안 쓴 것부터 지우는 캐시와 한 프레임 굽기 몫을 맡는다.
import { PAL, RAMP, FUR, PET } from '../palette.js';
import { clamp, hexRGB, shade } from '../base.js';
import { petLook } from '../rules/pet.js';
import { mk, kit, outline, rim, mirror, chk } from './kit.js';

// 그림 칸과 발 점 — 새끼 · 어른 · 모든 자세가 같다. 발 점은 그림의 왼쪽 위에서 (ox, oy)
export const PET_CELL = Object.freeze({ w: 26, h: 25, ox: 13, oy: 23 });
const GND = PET_CELL.oy - 2, INK = PAL.outline, PINK = FUR.rosy, RED = RAMP.apple; // GND 는 테두리 안 좌표의 발 줄

// ---- 부위 판 — 글자판을 부위로 쌓고, 부위마다 왼쪽 위 빛으로 한꺼번에 음영을 넣는다 ------------------
// 부위 = { r 사다리, hi 가장 밝은 단, lo 가장 어두운 단, b 밝기 치우침, tag 이름표(무늬 · 옷이 고르는 자리), halo 둘레 가르기 세기 }.
// 좌표는 테두리 1px 안이 (0, 0) 이다. 테두리 자리(-1)까지는 받아, 칸에 붙은 글자판이 조용히 잘리지 않고 그림 맨 가장자리에 드러난다
function cells() {
  const { w, h } = PET_CELL, a = new Array(w * h).fill(null), over = []; let z = 0;
  const inside = (X, Y) => X >= -1 && Y >= -1 && X < w - 1 && Y < h - 1, spot = (X, Y) => (Y + 1) * w + X + 1;
  const at = (X, Y) => (inside(X, Y) ? a[spot(X, Y)] : null);
  const each = (fn) => { for (let Y = -1; Y < h - 1; Y++) for (let X = -1; X < w - 1; X++) { const c = a[spot(X, Y)]; if (c) fn(X, Y, c); } };
  // 글자판을 (X, Y) 에 얹는다 — 범례 leg 는 글자 → 부위
  const put = (rows, X, Y, leg) => {
    z++; const parts = {};
    rows.forEach((row, j) => [...row].forEach((ch, i) => {
      const p = ch === '.' ? null : leg[ch], gx = X + i, gy = Y + j; if (!p || !inside(gx, gy)) return;
      const q = parts[ch] || (parts[ch] = { ...p, z, x0: 99, y0: 99, x1: -1, y1: -1 });
      a[spot(gx, gy)] = { p: q, r: q.r, d: 0 };
      q.x0 = Math.min(q.x0, gx); q.y0 = Math.min(q.y0, gy); q.x1 = Math.max(q.x1, gx); q.y1 = Math.max(q.y1, gy);
    }));
  };
  const block = (X, Y, W, H, p) => put(Array(H).fill('x'.repeat(W)), X, Y, { x: p });
  // 이미 있는 부위 위에만 덧칠 — fn(x, y, 부위 안 x, 부위 안 y, 부위) 이 사다리나 { r, d } 나 밝기 차이(수)를 내면 바꾼다
  const tint = (tags, fn) => {
    const want = [].concat(tags);
    each((X, Y, c) => {
      if (!want.includes(c.p.tag)) return;
      const v = fn(X, Y, X - c.p.x0, Y - c.p.y0, c.p); if (!v) return;
      if (Array.isArray(v)) c.r = v; else if (typeof v === 'number') c.d += v; else { if (v.r) c.r = v.r; c.d += v.d || 0; }
    });
  };
  const dot = (X, Y, W, H, col) => over.push([X, Y, W, H, col]);
  const bake = (k) => {
    each((X, Y, c) => {
      const p = c.p, cx = (p.x0 + p.x1) / 2, cy = (p.y0 + p.y1) / 2, rx = Math.max(1, (p.x1 - p.x0) / 2), ry = Math.max(1, (p.y1 - p.y0) / 2);
      const hi = p.hi ?? 4, lo = p.lo ?? 1, d = Math.hypot((X - (cx - rx * 0.4)) / (rx * 1.35 + 0.5), (Y - (cy - ry * 0.5)) / (ry * 1.35 + 0.5));
      let v = hi - (d / 1.12) * (hi - lo) + (chk(X, Y) ? 1 : -1) * 0.17 + (p.b || 0) + c.d;
      const above = (n) => n && n.p.z > p.z, ring = (n) => (above(n) ? n.p.halo || 0 : 0);
      if (above(at(X, Y - 1))) v -= 1.1; else if (above(at(X - 1, Y))) v -= 0.5; // 위에 얹힌 부위가 드리우는 그늘
      else v -= Math.max(ring(at(X, Y + 1)), ring(at(X + 1, Y))); // 얹힌 몸의 위쪽 · 왼쪽 둘레를 가른다
      if (!at(X, Y + 1)) v -= 0.6;
      k.px(X, Y, c.r[clamp(Math.round(v), 0, 4)]);
    });
    for (const q of over) k.P(...q);
  };
  return { put, block, tint, dot, bake, at };
}

// ---- 몸 비율 판 — 머리는 크고 둥글게, 몸은 짧고 통통하게, 발은 다리보다 한 점 넓게 동글게 ----------------
const wide = (w, list, ch = 'h') => list.map((n) => { const a = (w - n) >> 1; return '.'.repeat(a) + ch.repeat(n) + '.'.repeat(w - n - a); });
const turn = (rows) => { const w = Math.max(...rows.map((q) => q.length)); return rows.map((q) => [...q.padEnd(w, '.')].reverse().join('')); };
// front 앞 머리 · side 옆 머리 · snout 옆 주둥이(글자판, 머리에서 x · y) · muzzle 앞 주둥이 · body 옆 몸(글자판, x, y) · lw 다리 폭 ·
// at 보는 쪽마다 [머리 x, 머리 y](s 옆 · f 앞 · b 뒤, 앞에 s 가 붙으면 앉기, l 잠)
const BUILD = {
  dog: {
    front: wide(14, [6, 10, 12, 14, 14, 14, 14, 14, 12, 8]),
    side: ['...hhhhhh...', '..hhhhhhhh..', '.hhhhhhhhhh.', '.hhhhhhhhhhh', 'hhhhhhhhhhhh', 'hhhhhhhhhhhh', 'hhhhhhhhhhhh', 'hhhhhhhhhhh.', '.hhhhhhhhhh.', '...hhhhhh...'],
    snout: [['sssss', 'sssss', 'sssss', '.ssss'], -2, 5], muzzle: wide(6, [6, 6, 4], 's'),
    body: [['....bbbbbbbb..', '..bbbbbbbbbbb.', '.bbbbbbbbbbbbb', 'bbbbbbbbbbbbbb', 'bbbbbbbbbbbbbb', 'bbbbbbbbbbbbbb', '.bbbbbbbbbbbb.'], 6, 12],
    at: { s: [2, 4], f: [5, 5], b: [5, 5], sf: [5, 4], sb: [5, 4], ss: [3, 4], l: [2, 12] }, lw: 3,
  },
  cat: {
    front: wide(14, [8, 12, 14, 14, 14, 14, 14, 12, 8]),
    side: ['...hhhhhh...', '..hhhhhhhh..', '.hhhhhhhhhh.', 'hhhhhhhhhhhh', 'hhhhhhhhhhhh', 'hhhhhhhhhhhh', 'hhhhhhhhhhh.', '.hhhhhhhhhh.', '...hhhhhh...'],
    snout: [['.sss', 'ssss', '.sss'], -1, 5], muzzle: wide(6, [6, 4], 's'),
    body: [['...bbbbbbbb..', '.bbbbbbbbbbb.', 'bbbbbbbbbbbbb', 'bbbbbbbbbbbbb', 'bbbbbbbbbbbbb', '.bbbbbbbbbbb.'], 7, 13],
    at: { s: [2, 5], f: [5, 6], b: [5, 6], sf: [5, 5], sb: [5, 5], ss: [3, 4], l: [2, 13] }, lw: 2,
  },
  pup: {
    front: wide(12, [6, 10, 12, 12, 12, 12, 12, 10, 6]),
    side: ['..hhhhhh..', '.hhhhhhhh.', 'hhhhhhhhhh', 'hhhhhhhhhh', 'hhhhhhhhhh', 'hhhhhhhhhh', 'hhhhhhhhhh', '.hhhhhhhh.', '..hhhhhh..'],
    snout: [['ssss', 'ssss', '.sss'], -1, 5], muzzle: wide(4, [4, 4, 4], 's'),
    body: [['..bbbbbb.', '.bbbbbbbb', 'bbbbbbbbb', 'bbbbbbbbb', '.bbbbbbb.'], 8, 15],
    at: { s: [4, 8], f: [6, 8], b: [6, 8], sf: [6, 7], sb: [6, 7], ss: [5, 7], l: [3, 13] }, lw: 2,
  },
  kit: {
    front: wide(12, [6, 10, 12, 12, 12, 12, 12, 10]),
    side: ['..hhhhhh..', '.hhhhhhhh.', 'hhhhhhhhhh', 'hhhhhhhhhh', 'hhhhhhhhhh', 'hhhhhhhhhh', '.hhhhhhhh.', '..hhhhhh..'],
    snout: [['.ss', 'sss'], -1, 5], muzzle: wide(4, [4, 4], 's'),
    body: [['..bbbbbb.', '.bbbbbbbb', 'bbbbbbbbb', '.bbbbbbb.'], 8, 16],
    at: { s: [4, 9], f: [6, 9], b: [6, 9], sf: [6, 8], sb: [6, 8], ss: [5, 8], l: [3, 14] }, lw: 2,
  },
};
// 꼬리 — s 옆으로 설 때(글자판, x, y) · g 바닥에 앉을 때(옆 · 앞) · up 앉은 고양이(몸 옆에 세움) · gb 앉은 새끼 · gk 뒤에서 · gbk 새끼 뒤에서(k 는 그늘 줄). 차례는 PLOOK.tail
const TAIL = {
  s: {
    dog: [[['.ttt.', 'ttttt', 'tt.tt', '.tttt', '.ttt.'], 17, 8], [['...tt', '...tt', '..ttt', '.tttt', 'tttt.', 'ttt..'], 18, 8], [['.tt', 'ttt', 'ttt'], 18, 11], [['..ttt.', '.ttttt', 'tttttt', 'tttttt', '.ttttt', 'tttt..', 'ttt...'], 18, 8]],
    cat: [[['.ttt.', 'ttttt', 'tt.tt', '...tt', '..ttt', 'tttt.', 'ttt..'], 18, 8], [['.ttt.', 'tttt.', 'tt...', 'ttt..', '.ttt.', '..tt.', '..ttt', '.tttt', 'tttt.', 'ttt..'], 18, 5], [['.tt', 'ttt', 'ttt'], 18, 12], [['..ttt.', '.ttttt', 'tttttt', 'tttttt', '.ttttt', '.tttt.', '.tttt.', 'tttt..', 'ttt...'], 18, 6]],
    pup: [[['.tt.', 'tttt', 'tttt', '.tt.'], 15, 12], [['..tt', '.ttt', 'ttt.', 'tt..'], 16, 12], [['tt', 'tt'], 16, 14], [['..tt', '.ttt', 'tttt', 'tttt', 'ttt.'], 16, 11]],
    kit: [[['.tt.', 'tttt', '..tt', '.ttt', 'ttt.'], 16, 12], [['.tt', 'ttt', 'tt.', '.tt', '.tt', 'ttt', 'tt.'], 16, 10], [['tt', 'tt'], 16, 15], [['..tt', '.ttt', 'tttt', 'tttt', '.ttt', 'ttt.'], 16, 11]],
  },
  g: [['.ttt.', 'ttttt', 'tt.tt', '..ttt', 'tttt.'], ['...tt', '...tt', '.tttt', 'ttttt', 'tttt.'], ['.tt', 'ttt', 'ttt'], ['..ttt.', '.ttttt', 'tttttt', 'tttttt', 'ttttt.']],
  up: [['..ttt.', '.ttttt', '.tt.tt', '....tt', '....tt', '...ttt', '..ttt.', 'tttt..', 'ttt...'], ['...tt.', '..ttt.', '..ttt.', '..tt..', '..ttt.', '...ttt', '....tt', '..tttt', 'ttttt.', 'tttt..'], null, ['...tt.', '..tttt', '..tttt', '..tttt', '...ttt', '..tttt', '..tttt', '.tttt.', 'tttt..', 'ttt...']],
  gb: [['.tt.', 'tttt', '.ttt', 'ttt.'], ['..tt', '.ttt', 'ttt.'], ['tt', 'tt'], ['..tt', '.ttt', 'tttt', 'ttt.']],
  gk: [['.......ttt.', '......tt.tt', '.ktttt...tt', 'kttttttttt.', '.kkttttt...'], ['........tt', '........tt', '.ktttttttt', 'ktttttttt.', '.kkkttt...'], null, ['......tttt.', '....ttttttt', '.kttttttttt', 'ktttttttttt', '.kkttttttt.']],
  gbk: [['.....tt.', '....tttt', '.ktt.ttt', 'kttttt..'], ['......tt', '.ktttttt', 'ktttttt.'], null, ['....ttt.', '.kttttttt', 'ktttttttt', '.ktttttt.']],
};
// 귀(왼쪽 귀 기준 글자판 + 머리에서의 자리) — f 앞 · 뒤, s 옆(가까운 귀), far · farc 옆에서 먼 귀(강아지 · 고양이). 글자는 e 털 · p 속살 · d 접힌 자락 · k 그늘 줄. 차례는 PLOOK.ear
const EAR = {
  farc: [['.e.', '.ee', 'eee', 'eee'], null, ['eee', 'eee'], ['.ee', 'eee', 'eee', 'eee']],
  far: [['.e.', 'eee', 'eee'], null, ['eee', 'eee'], ['.ee', 'eee', 'eee', 'eee']],
  // 밀짚모자를 쓴 앞 · 뒤 — 챙 위로 나오는 귀 끝만. 모자 몸통과 한 칸 떨어져 같은 빛깔이어도 귀가 보인다
  straw: { dog: [['.e.', 'eee', 'epe', 'epe'], null, ['.ee', 'eee', 'ddd', 'dd.'], ['.ee.', 'eeee', 'eppe', 'eppe']], cat: [['e..', 'ee.', 'epe', 'epe'], null, ['.ee', 'eee', 'ddd', 'dd.'], ['ee..', 'eee.', 'eppe', 'eppe']] },
  f: {
    dog: [[['.ee..', 'eeee.', 'eppee', 'eppee', 'eeeee'], 0, -3], [['..eek', '.eeek', 'eeeek', 'eeeek', 'eeeek', 'eeek.', '.ee..'], -2, 2], [['.eee.', 'eeeee', 'eeeee', 'ddddd', 'dddd.', '.dd..'], -1, -2], [['.eee..', 'eeeee.', 'epeeee', 'eppeee', 'eppeee', '.epeee'], -1, -4]],
    cat: [[['.e...', '.ee..', 'epee.', 'eppee', 'eppee'], 0, -4], [['..eek', '.eeek', 'eeeek', 'eeeek', 'eeek.', '.ee..'], -2, 2], [['.eee.', 'eeeee', 'eeeee', 'dddd.', '.dd..'], -1, -2], [['.ee...', 'eeee..', 'epeee.', 'eppeee', 'epppee', '.eppee'], -1, -4]],
    pup: [[['.ee.', 'eeee', 'epee', 'epee'], 0, -2], [['..ek', '.eek', 'eeek', 'eeek', 'eeek', '.ee.'], -2, 2], [['.ee.', 'eeee', 'eeee', 'ddd.', '.d..'], -1, -1], [['.eee.', 'eeeee', 'eppee', 'eppee', '.epee'], -1, -3]],
    kit: [[['.e..', 'eee.', 'epee', 'eppe'], 0, -3], [['..ek', '.eek', 'eeek', 'eeek', '.ee.'], -2, 2], [['.ee.', 'eeee', 'eeee', 'ddd.', '.d..'], -1, -1], [['.ee..', 'eeee.', 'epeee', 'eppee', '.eppe'], -1, -3]],
  },
  s: {
    dog: [[['..ee.', '.eeee', '.eppe', 'eeppe', 'eeeee'], 5, -3], [['..eee.', '.keeee', 'keeeee', 'keeeee', 'keeeee', '.keee.', '..kk..'], 6, 2], [['.eee.', 'eeeee', 'ddddd', '.dddd', '..dd.'], 6, -2], [['..eee.', '.eeeee', '.epeee', 'eppeee', 'eppeee', 'eeeeee'], 6, -4]],
    cat: [[['...e.', '..eee', '.eppe', 'eeppe', 'eeeee'], 5, -4], [['..eee.', '.keeee', 'keeeee', 'keeeee', '.keee.', '..kk..'], 6, 2], [['.eee.', 'eeeee', 'ddddd', '.ddd.'], 6, -2], [['...ee.', '..eeee', '.epeee', 'eppeee', 'epppee', 'eeeeee'], 6, -4]],
    pup: [[['.ee.', 'eeee', 'eppe', 'eeee'], 4, -2], [['..ee.', '.keee', 'keeee', 'keeee', 'keeee', '.kkk.'], 5, 2], [['.ee.', 'eeee', 'dddd', '.dd.'], 5, -1], [['.eee.', 'eeeee', 'eppee', 'eppee', 'eeeee'], 5, -3]],
    kit: [[['..e.', '.eee', '.epe', 'eppe'], 4, -3], [['..ee.', '.keee', 'keeee', '.kee.', '..k..'], 5, 2], [['.ee.', 'eeee', 'dddd', '.dd.'], 5, -1], [['..ee.', '.eeee', 'eppee', 'eppee', 'eeeee'], 5, -3]],
  },
};

// ---- 입는 것 — 번호는 PWEAR 의 자리 안 차례(1 부터) ---------------------------------------
// 모자 — rows 글자판 · small 새끼 · slim 챙 위로 선 귀가 나올 때(몸통을 좁혀 귀와 한 칸 띄운다) · up 머리 위로 솟는 줄(없으면 마지막 두 줄만 머리에 걸친다)
const HAT = [
  null,
  { rows: ['rr...rr', 'rrrkrrr', 'rrrkrrr', 'rr...rr'], leg: { r: { r: PET.sky }, k: { r: PET.sky, b: -1.2 } }, up: 3 },
  {
    rows: ['.....ssssss.....', '....ssssssss....', '....bbbbbbbb....', 'ssssssssssssssss', '.ssssssssssssss.'], small: ['....ssssss....', '...ssssssss...', '...bbbbbbbb...', 'ssssssssssssss', '.ssssssssssss.'],
    slim: ['......ssss......', '.....ssssss.....', '.....bbbbbb.....', 'ssssssssssssssss', '.ssssssssssssss.'], slimSmall: ['.....ssss.....', '....ssssss....', '....bbbbbb....', 'ssssssssssssss', '.ssssssssssss.'],
    leg: { s: { r: PET.straw }, b: { r: PET.rose } }, up: 3,
  },
  { rows: ['.....pp.....', '....pppp....', '..kkkkkkkk..', '.kkkkkkkkkk.', '.kkkkkkkkkk.', 'cccccccccccc'], small: ['....pp....', '..kkkkkk..', '.kkkkkkkk.', '.kkkkkkkk.', 'cccccccccc'], leg: { p: { r: PET.cream }, k: { r: PET.rose }, c: { r: PET.cream, b: -0.3 } } },
  { rows: ['y..yy..y', 'yy.yy.yy', 'yyyyyyyy', 'yyyyyyyy'], leg: { y: { r: RAMP.coin, lo: 1.4 } }, up: 3 },
];
const RIBBON = 1, STRAW = 2, WOOL = 3, CROWN = 4;
function wearHat(g, look, cx, top, slim) {
  const h = HAT[look.hat]; if (!h) return;
  const rows = (slim && (look.baby ? h.slimSmall : h.slim)) || (look.baby && h.small) || h.rows, X = Math.round(cx - rows[0].length / 2), Y = top - (h.up || rows.length - 2);
  g.put(rows, X, Y, h.leg);
  if (look.hat === CROWN) { g.dot(X + 3, Y + 2, 2, 1, RED[2]); g.dot(X + 1, Y + 2, 1, 1, PET.sky[2]); g.dot(X + 6, Y + 2, 1, 1, PET.sky[2]); }
  if (look.hat === WOOL) for (let i = 0; i < rows[0].length; i += 2) g.dot(X + i, Y + rows.length - 1, 1, 1, PET.cream[1]);
}
// 목 — [x, y, 폭]. side 는 앞가슴이 왼쪽, 아니면 가운데. 뒤에서는 매듭만 보인다
const COLLAR = [null, RED, PET.sky, PET.violet, PET.moss], BELL = { o: { r: RAMP.coin } };
function wearNeck(g, look, [X, Y, W], side, back) {
  const n = look.neck, r = COLLAR[n], mid = side ? X + 1 : X + (W >> 1) - 1; if (!n) return;
  if (n === 1) { g.block(X, Y, W, 1, { r, b: -0.3 }); if (!back) g.put(['oo', 'oo'], mid, Y + 1, BELL); }
  if (n === 2) {
    g.block(X, Y, W, 1, { r }); if (back) { g.put(['nn', 'nn'], mid, Y, { n: { r, b: -0.5 } }); return; }
    g.put(side ? ['nnnnnn', '.nnnn.', '..nn..'] : ['nnnnnnnn', '.nnnnnn.', '..nnnn..', '...nn...'], side ? X - 1 : X + (W >> 1) - 4, Y, { n: { r } }); g.dot(mid, Y + 1, 1, 1, PAL.white); g.dot(mid + 2, Y + 1, 1, 1, PAL.white);
  }
  if (n === 3) { g.block(X, Y, W, 1, { r, b: -0.8 }); if (!back) g.put(['nn..nn', 'nnkknn', 'nn..nn'], mid - 2, Y, { n: { r }, k: { r, b: -1.4 } }); }
  if (n === 4) {
    g.block(X - 1, Y - 1, W + 2, 2, { r }); g.put(look.baby ? ['nnn', 'nnn', 'c.c'] : ['nnn', 'nnn', 'ccc', 'nnn', 'c.c'], side && !back ? X + 3 : X + W - 3, Y + 1, { n: { r, b: -0.2 }, c: { r: PET.cream } });
    for (let i = 0; i < W; i += 3) g.dot(X + i, Y - 1, 1, 2, PET.cream[3]);
  }
}
// 말고 잘 때 — 턱이 바닥에 닿으니 목 장식은 머리 뒤 옆으로 보인다
function sleepNeck(g, look, X) {
  const n = look.neck, r = COLLAR[n], Y = look.baby ? 15 : 14, H = GND - Y - 1; if (!n) return;
  g.block(X, Y, n === 4 ? 3 : 2, H, { r, b: n === 1 ? -0.3 : n === 3 ? -1.2 : 0 });
  if (n === 1) g.put(['oo', 'oo'], X + 1, GND - 2, BELL);
  if (n === 2) { g.put(['nnn..', 'nnnn.', 'nnnnn', '.nnnn', '..nn.'], X, Y + 1, { n: { r } }); g.dot(X + 1, Y + 2, 1, 1, PAL.white); g.dot(X + 3, Y + 3, 1, 1, PAL.white); } // 어깨에 펼쳐진 수건
  if (n === 3) g.put(['nn.nn', 'nnknn', 'nn.nn'], X + 1, Y + 1, { n: { r, b: 0.3 }, k: { r, b: -1.4 } });
  if (n === 4) { g.put(['nnn.', 'nnnn', '.ccc', '.nnn', '.c.c'], X + 1, GND - 4, { n: { r, b: -0.2 }, c: { r: PET.cream } }); for (let j = 1; j < H - 3; j += 2) g.dot(X, Y + j, 3, 1, PET.cream[3]); }
}
// 옷 — 이미 놓인 몸 위에 덧칠하고, 깃 · 자락만 더 얹는다(새끼는 petLook 이 벗긴다). view 는 BUILD 의 at 과 같은 이름, box 는 몸 상자 [x, y, w, h]
const CLOTH = [null, PET.teal, PET.rose, PET.rain, PET.violet];
function wearCloth(g, look, view, [bx, by, bw, bh]) {
  const c = look.cloth, main = CLOTH[c], side = view === 's' || view === 'l' || view === 'ss', front = view === 'f' || view === 'sf'; if (!c) return;
  if (c < 4) {
    const inCloth = (i, j) => (view === 's' ? i <= bw - 4 && j <= bh - 2 : view === 'l' ? j <= bh - 4 && i < bw - 3 : view === 'ss' ? j <= bh - 4 && i + j < 16 : front ? j <= 4 : j <= bh - 3);
    const paint = (X, Y) => {
      const i = X - bx, j = Y - by; if (!inCloth(i, j)) return undefined;
      const hem = !inCloth(i, j + 1) || (side && !inCloth(i + 1, j));
      if (c === 1) return (side ? i : j) % 4 < 2 ? { r: main, d: 0.2 } : { r: PET.cream, d: 0.1 };
      if (c === 2) return hem ? { r: PET.cream, d: -0.2 } : j === 2 ? { r: i % 2 ? PET.cream : main, d: 0 } : { r: main, d: i % 2 ? -0.7 : 0.3 };
      return hem ? { r: main, d: -1.2 } : { r: main, d: 0.2 };
    };
    g.tint('body', paint); if (front) g.tint('leg', paint);
    if (c === 3 && front) for (const j of [2, 4]) g.dot(bx + (bw >> 1) - 1, by + j, 1, 1, PET.rain[0]); // 단추
    if (c === 3 && view === 's') g.dot(bx + 8, by + 4, 1, 1, PET.rain[0]);
    return;
  }
  const cape = { r: main }, leg = { c: cape, o: { r: RAMP.coin, b: -0.3 } };
  if (view === 's') g.put(['..cccccccc..', '.cccccccccc.', 'cccccccccccc', 'cccccccccccc', 'cccccccccccc', '.ccccccccccc', '..oooooooooo'], bx + bw - 11, by - 1, leg);
  else if (view === 'l') g.put(['....ccccccc...', '..ccccccccccc.', '.ccccccccccccc', 'cccccccccccccc', 'cccccccccccccc', 'oooooooooooooo'], bx + 2, by - 1, leg);
  else if (view === 'ss') g.put(['.cccccccc.....', 'cccccccccc....', 'ccccccccccc...', '.ccccccccccc..', '..ccccccccccc.', '..ccccccccccc.', '...cccccccccc.', '...ccccccccccc', '....oooooooooo'], bx + 1, by - 1, leg);
  else if (!front) g.put(['.cccccccccc.', ...Array(bh - 4).fill('cccccccccccc'), 'oooooooooooo'], 6, by, leg);
  else {
    g.put(['.c', 'cc', 'cc', 'cc', 'oo'], bx - 1, by + 1, leg); g.put(['c.', 'cc', 'cc', 'cc', 'oo'], bx + bw - 1, by + 1, { ...leg, c: { ...cape, b: -0.8 } });
    g.put(['cccccccccc', '.ccc..ccc.'], bx + (bw >> 1) - 5, by, { c: cape }); g.dot(bx + (bw >> 1) - 1, by + 1, 2, 1, RAMP.coin[3]);
  }
}

// ---- 무늬 — 번호는 PLOOK.pat 의 차례 ---------------------------------------------------
const SOCKS = 1, SADDLE = 2, SPOTS = 3, STRIPES = 4, BELLY = 5, POINTS = 6, HALF = 7;
// 머리 무늬 — 머리 크기에 맞춰 u(왼 -1 ~ 오른 1) · v(위 -1 ~ 아래 1) 로 잰다. view 는 side · back · front
function headPattern(g, look, M, hx, hy, w, h, view) {
  const p = look.pat, side = view === 'side', back = view === 'back'; if (!p) return;
  g.tint('head', (X, Y) => {
    const i = X - hx, j = Y - hy, u = (i - (w - 1) / 2) / (w / 2), v = (j - (h - 1) / 2) / (h / 2), n = Math.min(i, w - 1 - i);
    if (p === SADDLE) return (side ? u > -0.2 && v < 0.3 : back ? v < 0.5 : Math.abs(u) > 0.28 && v < 0.3) ? M : undefined;
    if (p === SPOTS) return (side ? (u + 0.35) ** 2 + (v - 0.05) ** 2 <= 0.22 : back ? (u - 0.45) ** 2 + (v + 0.2) ** 2 <= 0.24 : (u - 0.52) ** 2 + (v - 0.05) ** 2 <= 0.2) ? M : undefined;
    if (p === STRIPES) return (side ? (j < 3 && (i === 3 || i === 5 || i === 7)) || (u > 0.5 && (j === 5 || j === 7)) : back ? (n === 2 || n === w / 2 - 2) && j < h * 0.6 : (j < 3 && n === w / 2 - 1) || (j < 2 && n === w / 2 - 3) || ((j === 5 || j === 7) && n < 1)) ? { r: M, d: -0.1 } : undefined;
    if (p === BELLY) return (side ? v > 0.28 && u < 0.5 : !back && v > 0.28 && Math.abs(u) < 0.95) ? M : undefined;
    if (p === POINTS) return (side ? u < -0.55 && v > -0.05 && v < 0.7 : !back && (u / (look.baby ? 0.38 : 0.46)) ** 2 + ((v - 0.64) / 0.4) ** 2 < 1) ? M : undefined;
    return p === HALF && (side ? u < 0.05 && v < 0.5 : back ? u < 0 : u > 0 && v < 0.6) ? M : undefined;
  });
}
// 몸 무늬 — flat 은 옆모습 · 잠, lie 는 잠, back 은 뒷모습
function bodyPattern(g, look, M, [bx, by, bw, bh], flat, lie, back) {
  const p = look.pat, mid = (X) => Math.abs(X - 11.5);
  if (p === SOCKS) {
    g.tint('leg', (X, Y) => (Y >= GND - 1 ? M : undefined));
    if (flat && !lie) g.tint('body', (X, Y) => (X < bx + 3 && Y - by > 2 ? M : undefined)); else if (!lie && !back) g.tint('body', (X, Y) => (mid(X) < 2.6 && Y < by + 5 ? M : undefined));
  }
  if (p === SADDLE) g.tint('body', (X, Y) => { const i = X - bx, j = Y - by; return (flat ? i > bw * 0.45 && i < bw - 1 && j < bh * 0.6 : back && mid(X) < bw * 0.36 && j < bh * 0.7) ? M : undefined; });
  if (p === SPOTS) g.tint('body', (X, Y) => { const i = X - bx, j = Y - by, s = (cx, cy, r) => (i - cx) ** 2 + (j - cy) ** 2 <= r; return s(bw - 4, 1, 5) || s(bw * 0.15, bh * 0.6, 3) || s(bw - 2, bh - 2, 2.5) ? M : undefined; });
  if (p === STRIPES) {
    g.tint('body', (X, Y) => { const i = X - bx, j = Y - by; return (flat ? i % 3 === 1 && j < bh * 0.62 - (i % 2) : j % 3 === 1 && mid(X) > 1.6) ? { r: M, d: -0.1 } : undefined; });
    g.tint('tail', (X, Y) => ((X + Y) % 4 < 2 ? { r: M, d: -0.1 } : undefined));
  }
  if (p === BELLY) {
    g.tint('body', (X, Y) => ((lie ? Y - by >= bh - 2 : flat ? Y - by >= bh - 2 || (X - bx < 3 && Y - by > 1) : !back && mid(X) < 3) ? M : undefined));
    g.tint('tail', (X, Y, i, j) => (j < 2 ? M : undefined)); g.tint('leg', (X, Y) => (Y > GND - 3 ? M : undefined));
  }
  if (p === POINTS) { g.tint('tail', () => M); g.tint('leg', (X, Y) => (Y >= GND - 2 ? M : undefined)); }
  if (p === HALF) g.tint('body', (X, Y) => { const i = X - bx, j = Y - by; return (flat ? i > bw - 7 && j < bh * 0.6 : X > 11 && j > 0) ? M : undefined; });
}

// ---- 한 장 ------------------------------------------------------------------------
const lum = (c) => { const [r, g, b] = hexRGB(c); return r * 0.3 + g * 0.59 + b * 0.11; };
const CAT = 1, BACK = 1, LEFT = 2, RIGHT = 3, BROWN = 4, SMILE = 5, HANG = 1, FOLD = 2, BOB = 2, BUSHY = 3; // 종류 · 보는 쪽 · 눈 · 귀 · 꼬리의 번호
// look 은 petLook 이 편 번호, dir 은 0 앞 · 1 뒤 · 2 왼쪽, fr 은 걸음(서기 0 ~ 2) · 꼬리 흔들기(앉기 0 · 1), pose 는 stand · sit · lie
function drawPet(g, look, dir, fr, pose) {
  const cat = look.kind === CAT, baby = look.baby === 1, kind = baby ? (cat ? 'kit' : 'pup') : cat ? 'cat' : 'dog', B = BUILD[kind];
  const lie = pose === 'lie', sit = pose === 'sit', side = dir === LEFT, back = dir === BACK && !lie, view = lie ? 'l' : (sit ? 's' : '') + (side ? 's' : back ? 'b' : 'f'), prof = side && !lie;
  const F = PET.fur[look.fur], M = PET.fur[look.patc], pat = look.pat, hang = look.ear === HANG, step = sit || lie ? 0 : fr, lw = B.lw, hx = B.at[view][0], hy = B.at[view][1] + (step ? 1 : 0);
  const pale = pat === BELLY || pat === SOCKS, mask = pat === BELLY || pat === POINTS, snoutR = pale || mask ? M : F; // 주둥이에 무늬 색이 오는 무늬
  const bodyP = { r: F, tag: 'body', hi: back ? 3.4 : 4, halo: back ? 1.5 : 0 }; // 뒷모습은 몸이 머리 앞이라 목선을 그어 머리와 몸을 가른다
  const headP = { r: F, tag: 'head', hi: 3.55 }, legN = { r: F, tag: 'leg', hi: 3.4, lo: 1 }, legF = { r: F, tag: 'leg', hi: 1.8, lo: 0.4 }, tailP = { r: F, tag: 'tail' };
  const snoutP = { r: pale ? M : F, tag: 'snout', b: pale ? 0 : 0.6 }, earP = { r: pat === POINTS || pat === SADDLE || pat === SPOTS ? M : F, tag: 'ear' }, innP = { r: PINK, b: -0.3, tag: 'in' };
  const noseC = cat ? PET.nose : INK, blush = lum(F[2]) < 90 ? PET.blush : PAL.red14;

  // 다리 — 발은 다리보다 한 점 넓다(out -1 왼쪽으로 · 1 오른쪽으로 · 0 그대로). lift 는 든 높이
  const leg = (X, top, lift, p, out = -1) => {
    const n = GND - top + 1 - lift, shin = (out < 0 ? '.' : '') + 'l'.repeat(lw) + (out > 0 ? '.' : '');
    g.put([...Array(n - 2).fill(shin), ...Array(2).fill('p'.repeat(shin.length))], out < 0 ? X - 1 : X, top, { l: p, p: { ...p, b: (p.b || 0) + 0.3 } });
  };
  // 뒤에서 본 꼬리 — 엉덩이에서 나와 몸 밖 오른쪽으로 휘어, 같은 털색이어도 꼬리가 보인다. 짧은 꼬리는 엉덩이 위 동그라미
  const tailBack = () => {
    const t = look.tail, ink = { t: { ...tailP, b: 0.1 }, k: { ...tailP, hi: 0.5, lo: 0.2 } }, wag = step === 1 || (sit && fr === 1) ? 1 : 0;
    if (t === BOB) g.put(baby ? ['.tt.', 'tttt', 'kttk'] : ['.kk.', 'kttk', 'kttk', '.kk.'], 10 + (step === 1 ? -1 : step ? 1 : 0), (baby ? 16 : 15) + (sit ? 2 : 0), ink);
    else g.put((baby ? TAIL.gbk : TAIL.gk)[t], baby ? 12 : 13, (baby ? 18 : sit ? 17 : 15) - wag, ink);
  };
  // 눈(왼쪽 위 X · Y) — 코 쪽(inner 1 오른쪽 · -1 왼쪽)이 까망, 바깥쪽이 하양이나 눈 색. 감은 눈 · 웃는 눈은 휜 줄
  const eye = (X, Y, inner, asleep) => {
    const c = g.at(X, Y + 1), r = c ? c.r : F, L = lum(r[2]), dark = L < 90, ink = dark ? PET.ink : INK, iris = PET.iris[look.eye];
    if (asleep || look.eye === SMILE) {
      // 감은 눈은 코에서 한 칸 떨어뜨리고, 강아지는 코가 높아 웃는 눈을 한 줄 올린다
      const lid = L < 62 ? shade(r[4], 0.4) : ink, x = X - 1 - (prof || baby || hang ? 0 : inner), y = asleep ? Y + 1 : Y - (cat || prof ? 0 : 1), end = asleep ? 0 : 1;
      g.dot(x, y + end, 1, 1, lid); g.dot(x + 1, y + 1 - end, 2, 1, lid); g.dot(x + 3, y + end, 1, 1, lid); return;
    }
    const white = !iris ? PET.white : look.eye === BROWN && !dark ? shade(iris, -0.35) : iris; // 밤색 눈은 갈색 털에 묻히지 않게 밝은 털에서 한 단 짙다
    g.dot(inner > 0 ? X : X + 1, Y + 1, 1, 2, white); g.dot(inner > 0 ? X + 1 : X, Y + 1, 1, 2, ink);
  };
  // 귀 — 범례의 e 털(치우침 b) · p 속살 · d 접힌 자락 · k 그늘 줄
  const earLeg = (b, p, d = -1, hi = 0.3, lo = 0) => ({ e: { ...earP, b }, p, d: { ...earP, b: d }, k: { ...earP, hi, lo } });
  const earPair = () => {
    const w = B.front[0].length, tip = look.hat === STRAW && EAR.straw[cat ? 'cat' : 'dog'][look.ear], [rows, ex, ey] = tip ? [tip, tip[0].length > 3 || baby ? -1 : 0, -4] : EAR.f[kind][look.ear], inn = back ? earP : innP;
    g.put(rows, hx + ex, hy + ey, earLeg(hang ? -0.7 : 0, inn)); g.put(turn(rows), hx + w - ex - rows[0].length, hy + ey, earLeg(hang ? -1.1 : -0.5, inn, -1.4, 0.6, 0.2));
  };
  const nearEar = () => { const [rows, ex, ey] = EAR.s[kind][look.ear]; g.put(rows, hx + ex, hy + ey, earLeg(hang ? -0.5 : 0, innP)); };
  const headFront = () => {
    const w = B.front[0].length, low = hang || look.ear === FOLD, nx = hx + (w >> 1) - 1, my = hy + (baby ? 6 : 7), ey = hy + 4, ex = baby ? 2 : 3, eu = lie && (baby || !cat) ? ey - 1 : ey;
    if (!low) earPair();
    g.put(B.front, hx, hy, { h: headP }); headPattern(g, look, M, hx, hy, w, B.front.length, back ? 'back' : 'front');
    if (!back) g.put(B.muzzle, hx + (w >> 1) - (B.muzzle[0].length >> 1), my, { s: snoutP });
    if (low) earPair();
    if (back) return;
    if (mask) g.tint('snout', () => M);
    eye(hx + ex, eu, 1, lie); eye(hx + w - ex - 2, eu, -1, lie);
    if (cat || baby) g.dot(nx, my, 2, 1, noseC); else { g.dot(nx, my - 1, 2, 2, noseC); g.dot(nx, my - 1, 1, 1, PET.shine); }
    if (!cat && sit && fr === 1) { g.dot(nx, my + 1, 2, 2, PINK[2]); g.dot(nx, my + 1, 2, 1, PINK[1]); } else if (!cat) { // 강아지는 웃는 입, 앉아서 꼬리를 흔들 때는 혀를 내민다
      const l = lum(snoutR[2]), lip = l < 90 ? snoutR[3] : l > 190 ? snoutR[0] : shade(snoutR[1], -0.15);
      g.dot(nx - 2, my + 1, 1, 1, lip); g.dot(nx + 3, my + 1, 1, 1, lip); g.dot(nx - 1, my + 2, 4, 1, lip);
    }
    g.dot(hx + 1, ey + 3, 2, 1, blush); g.dot(hx + w - 3, ey + 3, 2, 1, blush);
  };
  const headSide = () => {
    const [rows, sx, sy] = B.snout, X = hx + sx, Y = hy + sy;
    if (!hang) g.put((cat ? EAR.farc : EAR.far)[look.ear], hx + 2, hy + EAR.s[kind][look.ear][2] + (baby ? 0 : 1), { e: { ...earP, b: -0.6 } });
    g.put(B.side, hx, hy, { h: headP }); headPattern(g, look, M, hx, hy, B.side[0].length, B.side.length, 'side');
    g.put(rows, X, Y, { s: snoutP }); if (mask) g.tint('snout', () => M);
    nearEar(); eye(hx + 3, hy + 4, -1, false);
    if (cat) g.dot(X, Y + 1, 1, 1, noseC); else { g.dot(X, Y, 2, 2, noseC); g.dot(X + 1, Y, 1, 1, PET.shine); }
    g.dot(X + 2, Y + rows.length - 1, baby ? 1 : 2, 1, lum(snoutR[2]) < 90 ? snoutR[3] : snoutR[0]); g.dot(hx + (baby ? 4 : 5), hy + 7, 2, 1, blush);
  };

  // 몸 — 보는 쪽마다 꼬리 · 다리 · 몸을 놓고, 몸 상자(box [x, y, w, h])와 목 줄(neck [x, y, 폭])을 남긴다
  const t = look.tail, w0 = baby ? 8 : cat ? 10 : 12, x0 = 12 - w0 / 2, top = GND - (baby ? 2 : 4), up1 = step === 1 ? 1 : 0, up2 = step === 2 ? 1 : 0; let box, neck;
  const twoLegs = () => { leg(x0 + 1, top, up1, legN); leg(x0 + w0 - 1 - lw, top, up2, { ...legN, b: -0.5 }, 1); };
  if (view === 's') {
    const a = up1 - up2, [rows, x, y] = B.body, r = x + rows[0].length, [tr, tx, ty] = TAIL.s[kind][t], tuck = baby && !step ? 1 : 0; box = [x, y, rows[0].length, rows.length];
    g.put(tr, tx, ty + up1, { t: tailP });
    leg(x + (baby ? 2 : 3) - tuck + a, top, up1, legF, 0); leg(r - lw - 3 + tuck * 2 - a, top, up2, legF, 0); // tuck — 가만히 선 새끼는 먼 다리를 가까운 다리 뒤로 넣어 다리 사이가 트인다
    g.put(rows, x, y, { b: bodyP });
    leg(x + 1 - a, top, up2, legN); leg(r - lw - 1 + a, top, up1, legN);
    neck = baby ? [8, 17, 6] : [6, 14, 7];
  } else if (view === 'f') {
    const y = baby ? 16 : 14; box = [x0, y, w0, baby ? 4 : 6];
    if (!baby && t !== BOB) g.put(TAIL.g[t], cat ? 17 : 18, 15 - up1, { t: { ...tailP, b: -0.4 } }); // 새끼는 몸이 작아 꼬리가 귀에 뭉치니 앞에서는 그리지 않는다
    g.put(wide(w0, baby ? [6, 8, 8, 8] : cat ? [8, 10, 10, 10, 10, 8] : [8, 10, 12, 12, 12, 10], 'b'), x0, y, { b: bodyP });
    if (!baby) g.put(['.cccc.', 'cccccc', '.cccc.', '..cc..'], 9, y + 1, { c: { ...bodyP, b: 0.5 } });
    twoLegs(); neck = baby ? [x0, y + 1, 8] : [x0 + 1, y + 1, w0 - 2];
  } else if (view === 'b') {
    const y = baby ? 15 : 13; box = [x0, y, w0, baby ? 5 : 7]; headFront(); twoLegs();
    g.put(wide(w0, baby ? [6, 8, 8, 8, 6] : cat ? [6, 8, 10, 10, 10, 10, 8] : [8, 10, 12, 12, 12, 12, 10], 'b'), x0, y, { b: bodyP }); neck = [x0 + 1, y, w0 - 2];
  } else if (view === 'ss' && baby) {
    box = [8, 14, 10, 8]; g.put(TAIL.gb[t], 17, t === BOB ? 20 : 18 - fr, { t: tailP });
    g.put(['..bbbbb...', '.bbbbbbb..', 'bbbbbbbbb.', 'bbbbbbbbb.', 'bbbbbbbbbb', 'bbbbbbbbbb', '....bbbbbb', '....bbbbb.'], 8, 14, { b: bodyP });
    g.put(['.qqqq.', 'qqqqqq', 'qqqqqq', 'qqqqqq'], 12, 18, { q: { ...bodyP, tag: 'leg', b: 0.2 } }); leg(9, 17, 0, legN); neck = [8, 16, 6];
  } else if (view === 'ss') {
    box = [6, 11, 14, 11]; g.put(TAIL.g[t], 18, t === BOB ? 19 : 17 - fr, { t: tailP });
    g.put(['..bbbbbb......', '.bbbbbbbb.....', 'bbbbbbbbbb....', 'bbbbbbbbbbb...', 'bbbbbbbbbbbb..', 'bbbbbbbbbbbbb.', 'bbbbbbbbbbbbb.', '.bbbbbbbbbbbbb', '.bbbbbbbbbbbbb', '......bbbbbbbb', '......bbbbbbb.'], 6, 11, { b: bodyP });
    g.put(['..qqqq..', '.qqqqqq.', 'qqqqqqqq', 'qqqqqqqq', 'qqqqqqqq', '.qqqqqqq'], 12, 16, { q: { ...bodyP, b: 0.3 } }); g.put(['.ppp', 'pppp'], 12, GND - 1, { p: { ...legN, b: 0.3 } }); leg(8, 15, 0, legN); neck = [6, 13, 8];
  } else if (view === 'sb') {
    box = baby ? [7, 15, 10, 7] : [5, 13, 14, 9]; headFront();
    g.put(baby ? [...wide(10, [6, 8, 8, 10, 10, 10], 'b'), '.bbb..bbb.'] : [...wide(14, [8, 10, 10, 10, 12, 14, 14, 14], 'b'), '.bbbb....bbbb.'], box[0], box[1], { b: bodyP }); neck = baby ? [8, 15, 8] : cat ? [8, 13, 8] : [7, 13, 10];
  } else if (view === 'sf' && baby) {
    box = [7, 15, 10, 7]; if (t !== BOB) g.put(TAIL.gb[t], 16, 18 - fr, { t: { ...tailP, b: -0.3 } });
    g.put(wide(10, [6, 8, 8, 10, 10], 'b'), 7, 15, { b: bodyP });
    g.put(['.qq', 'qqq', 'ppp'], 6, GND - 2, { q: { ...legN, b: -0.4 }, p: { ...legN, b: 0.1 } }); g.put(['qq.', 'qqq', 'ppp'], 15, GND - 2, { q: { ...legN, b: -1 }, p: { ...legN, b: -0.4 } });
    const paw = Array(4).fill('ll'); g.put(paw, 9, 18, { l: legN }); g.put(paw, 13, 18, { l: { ...legN, b: -0.4 } }); g.put(['bb', 'bb'], 11, 18, { b: { ...bodyP, b: -0.6 } }); neck = [8, 16, 8];
  } else if (view === 'sf') {
    const rows = (cat ? TAIL.up : TAIL.g)[t], paw = Array(6).fill('l'.repeat(lw)), hip = cat ? [5, 15] : [4, 16]; box = [5, 13, 14, 9];
    if (t !== BOB) g.put(rows, cat ? 17 : 18, 22 - rows.length - fr, { t: { ...tailP, b: -0.3 } }); // 앉은 고양이는 꼬리를 몸 옆에 세운다
    g.put(wide(14, cat ? [6, 8, 8, 8, 10, 10, 10] : [8, 10, 10, 10, 12, 12, 12], 'b'), 5, 13, { b: bodyP }); g.put(['.cccc.', 'cccccc', '.cccc.', '..cc..'], 9, 14, { c: { ...bodyP, b: 0.5 } });
    g.put(['..qq', '.qqq', 'qqqq', 'qqqq', 'ppp.'], hip[0], 17, { q: { r: F, tag: 'leg', b: -0.1 }, p: { ...legN, b: 0.2 } }); g.put(['qq..', 'qqq.', 'qqqq', 'qqqq', '.ppp'], hip[1], 17, { q: { r: F, tag: 'leg', b: -0.8 }, p: { ...legN, b: -0.3 } });
    g.put(paw, cat ? 9 : 8, 16, { l: legN }); g.put(paw, 13, 16, { l: { ...legN, b: -0.4 } }); neck = cat ? [8, 14, 8] : [7, 14, 10];
  } else { // 몸을 말고 잔다
    const curl = { t: { ...tailP, b: 0.3 }, k: { ...tailP, hi: 0.8, lo: 0.2 } };
    if (baby) {
      box = [8, 13, 13, 9]; g.put(['....bbbbbb...', '..bbbbbbbbb..', '.bbbbbbbbbbb.', 'bbbbbbbbbbbb.', 'bbbbbbbbbbbbb', 'bbbbbbbbbbbbb', 'bbbbbbbbbbbbb', 'bbbbbbbbbbbb.', '.bbbbbbbbbb..'], 8, 13, { b: bodyP });
      if (t !== BOB) g.put(t === BUSHY ? ['....kkkkk.', '.kkkttttt', 'kttttttttt', 'ktttttttt.'] : ['......kkk', '.kkkkkttt', 'kttttttttt', 'ktttttttt.'], 11, 18, curl);
    } else {
      box = [6, 11, 17, 11]; g.put(['.....bbbbbbbb....', '...bbbbbbbbbbbb..', '..bbbbbbbbbbbbbb.', '.bbbbbbbbbbbbbbb.', 'bbbbbbbbbbbbbbbbb', 'bbbbbbbbbbbbbbbbb', 'bbbbbbbbbbbbbbbbb', 'bbbbbbbbbbbbbbbbb', 'bbbbbbbbbbbbbbbbb', 'bbbbbbbbbbbbbbbb.', '..bbbbbbbbbbbbb..'], 6, 11, { b: bodyP });
      if (t !== BOB) g.put([['..kkkk..kkkk.', '.kttttkkttttk', 'ktttttttttttt', 'kttkktttttttt', '.ktttttttttt.'], ['.........kkk.', '..kkkkkkktttk', '.kttttttttttt', 'kttttttttttt.'], null, ['.....kkkkkk.', '..kkkttttttk', '.kttttttttttt', 'ktttttttttttt', 'kttttttttttt.']][t], 10, t === 1 ? 18 : 17, curl);
    }
  }

  // 무늬 · 옷 · 목은 몸 위에, 머리는 그 위에(뒷모습의 머리는 이미 몸 밑에 있다), 모자는 맨 위에
  const flat = side || lie;
  bodyPattern(g, look, M, box, flat, lie, back);
  if (back) { tailBack(); if (mask) g.tint('tail', (X, Y, i, j) => (pat === POINTS || j < 2 ? M : undefined)); if (pat === STRIPES) g.tint('tail', (X, Y, i, j) => (j % 2 ? M : undefined)); }
  wearCloth(g, look, view, box);
  if (lie) sleepNeck(g, look, hx + B.front[0].length - (hang ? -1 : 1)); else wearNeck(g, look, neck, flat, back);
  if (prof) headSide(); else if (!back) headFront();

  // 겹친 자리의 그늘 · 털 결 · 정수리 빛
  const z = (X, Y) => { const c = g.at(X, Y); return c ? c.p.z : 0; }, lit = hx + (!prof && baby ? 3 : 4);
  g.tint(['body', 'leg', 'tail'], (X, Y, i, j, p) => (z(X, Y - 1) > p.z ? -0.9 : 0) + (z(X + 1, Y) > p.z ? -0.7 : 0) + (z(X - 1, Y) > p.z ? -0.3 : 0));
  g.tint(['head', 'ear', 'snout'], (X, Y) => (chk(X, Y) ? -0.17 : 0.17)); g.tint(['body', 'leg', 'tail'], (X, Y) => (chk(X, Y) ? -0.11 : 0.11));
  g.tint('head', (X, Y) => (Y === hy + 2 && (X === lit || X === lit + 1) ? 1 : 0));
  const fwd = prof && !hang && (look.hat === RIBBON || look.hat === CROWN) ? 2 : 0; wearHat(g, look, hx + (prof ? B.side : B.front)[0].length / 2 - fwd, hy, !prof && !hang);
  if (!hang && look.hat && prof) nearEar(); else if (!hang && look.hat === WOOL && EAR.f[kind][look.ear][2] > -4) earPair(); // 털모자에 다 덮일 낮은 귀는 모자 앞으로 낸다
}
// 먹는 모습 — 서 있는 옆모습(왼쪽)에서 다리는 두고 앞쪽을 낮춘다. fr 1 은 한 줄 더 숙인 장이라 번갈아 그리면 고개를 까딱인다
function bow(s, look, fr) {
  const { w, h } = PET_CELL, [c, x] = mk(w, h), legs = look.baby ? 20 : 18, low = (look.baby ? 2 : 4) + fr;
  x.drawImage(s, 0, legs, w, h - legs, 0, legs, w, h - legs);
  for (let X = 0; X < w; X++) x.drawImage(s, X, 0, 1, legs, X, Math.round(clamp((20 - X) / 5, 0, 1) * low), 1, legs);
  return c;
}
function petCanvas(look, dir, fr, pose) {
  if (pose === 'eat') return bow(petCanvas(look, LEFT, 0, 'stand'), look, fr);
  const [c, x] = mk(PET_CELL.w, PET_CELL.h), g = cells(); drawPet(g, look, dir, fr, pose); g.bake(kit(x)); return outline(c);
}
const paint = (look, dir, fr, pose) => (dir === RIGHT ? mirror(petCanvas(look, LEFT, fr, pose)) : petCanvas(look, dir, fr, pose));

// ---- 그림 꺼내기 — p 는 decPet 이 낸 것(또는 같은 꼴 { kind, baby, f, w }) -----------------------------
// 장 — 자세 이름(petPose 의 넷 + 먹기)에 방향 · 장 번호를 그 자세에 있는 것으로 접는다. 걷기와 서기는 같은 그림(0 이 선 장, 1 · 2 가 걸음)이고
// 자는 모습은 한 장, 먹는 모습은 두 장이고 둘 다 옆만 있다(오른쪽이 아니면 왼쪽)
function shot(dir, fr, pose) {
  const d = dir === BACK || dir === LEFT || dir === RIGHT ? dir : 0, n = fr === 1 || fr === 2 ? fr : 0;
  if (pose === 'lie' || pose === 'eat') return [d === RIGHT ? RIGHT : LEFT, pose === 'eat' ? n & 1 : 0, pose];
  return pose === 'sit' ? [d, n & 1, 'sit'] : [d, n, 'stand'];
}
// 생김새 열쇠 — 그림이 같으면 열쇠도 같다: 민무늬의 무늬 색과 얼굴(그림이 아직 하나다)은 열쇠에 넣지 않는다
const PARTS = ['kind', 'baby', 'fur', 'pat', 'ear', 'tail', 'eye', 'hat', 'neck', 'cloth'];
const whoOf = (look) => PARTS.map((k) => look[k]).join('') + (look.pat ? look.patc : 0);
const keyOf = (who, [d, n, pose]) => who + pose + d + n;
// 그림 캐시 — 오래 안 쓴 것부터 지우는 1,200칸. 꺼낸 그림은 맨 뒤로 옮긴다
const PETS_MAX = 1200, PETS = new Map();
export const petCached = () => PETS.size;
function recall(key) { const s = PETS.get(key); if (s) { PETS.delete(key); PETS.set(key, s); } return s; }
function bakePet(look, at, key) { const s = paint(look, ...at); if (PETS.size >= PETS_MAX) PETS.delete(PETS.keys().next().value); PETS.set(key, s); return s; }
// 굽기 몫과 상관없이 꺼내거나 굽는다(미리보기 · 카드)
export function petArt(p, dir = 0, fr = 0, pose = 'stand') { const look = petLook(p), at = shot(dir, fr, pose), key = keyOf(whoOf(look), at); return recall(key) || bakePet(look, at, key); }

// 한 프레임에 새로 굽는 것은 4장까지 — 프레임마다 petTurn 을 한 번 부른다
const BAKE_MAX = 4;
let left = BAKE_MAX;
export function petTurn() { left = BAKE_MAX; }
// 기본 모습(생김새 · 입은 것이 모두 0) — 종류 · 새끼마다 선 · 앉은 네 방향과 자는 두 방향(먹기는 선 장으로 갈음). 지우지 않고 몫도 쓰지 않는다.
// 그림을 세울 때 buildPets 로 미리 굽는다 — 안 구워 둔 장은 처음 쓰는 프레임에 그 한 장만 몫 밖으로 굽는다
const BASE = new Map();
function baseAt({ kind, baby }, [d, , pose]) {
  const as = pose === 'eat' ? 'stand' : pose, key = `${kind}${baby}${as}${d}`; let s = BASE.get(key);
  if (!s) BASE.set(key, (s = d === RIGHT ? mirror(baseAt({ kind, baby }, [LEFT, 0, as])) : petCanvas(petLook({ kind, baby, f: '', w: '' }), d, 0, as)));
  return s;
}
export function buildPets() {
  for (const kind of [0, 1]) for (const baby of [0, 1]) for (const d of [0, BACK, LEFT, RIGHT]) for (const pose of ['stand', 'sit', 'lie']) if (pose !== 'lie' || d >= LEFT) baseAt({ kind, baby }, [d, 0, pose]);
}
// 몫이 다 차면 그 동물의 구워 둔 그림(같은 자세 같은 방향 → 선 모습 같은 방향 → 선 모습 다른 방향), 그것도 없으면 기본 모습 — 다음 프레임에 다시 굽는다.
// 발 점이 모든 자세에서 같아 선 그림이 대신 서도 자리가 튀지 않는다
function heldOf(who, [d, , pose]) {
  const tries = [0, 1, 2].map((n) => [d, n, pose]); for (const e of [d, 0, BACK, LEFT, RIGHT]) for (const n of [0, 1, 2]) tries.push([e, n, 'stand']);
  for (const at of tries) { const s = PETS.get(keyOf(who, at)); if (s) return s; }
  return null;
}
// 그리기 돌림이 쓴다
export function petSprite(p, dir, fr, pose) {
  const look = petLook(p), at = shot(dir, fr, pose), who = whoOf(look), key = keyOf(who, at), s = recall(key); if (s) return s;
  if (left > 0) { left--; return bakePet(look, at, key); }
  return heldOf(who, at) || baseAt(look, at);
}

// ---- 자리 — 모두 발 점에서 잰다 ----------------------------------------------------
// 누르기 상자는 새끼도 어른 것 그대로라 누르기 쉽다(왼쪽 · 위 끝은 안, 오른쪽 · 아래 끝은 밖). up 은 발 점 위로 이 높이부터 그림에 안 닿는 자리 — 하트 · 이름의 아래 끝이 여기 선다
export const petBox = (p) => ({ x: -11, y: -23, w: 22, h: 26, up: p.baby ? 20 : 26 });
// 바닥 그림자 크기 — shadowSprite(rx, ry) 에 그대로 넘긴다
export const petShade = (p, pose) => (pose === 'lie' ? [9, 1] : [p.baby ? 5 : 7, 1]);

// ---- 밥그릇 · 하트 -----------------------------------------------------------------
const THINGS = new Map();
const once = (key, draw) => { let s = THINGS.get(key); if (!s) THINGS.set(key, (s = draw())); return s; };
// 밥이 담긴 그릇 한 장(18×14)을 위 · 아래로 갈라 낮춘 18×12 두 장으로 쓴다 — 주둥이가 그 사이로 들어간다. 그릇의 발 점은 그림의 왼쪽 위에서 (ox, oy)
export const DISH = Object.freeze({ w: 18, h: 12, ox: 9, oy: 10, shade: Object.freeze([7, 1]) });
const LIP = 5, CUT = 8; // 테두리 첫 줄 · 몸통에서 두 줄을 덜어 내는 줄
const bowl = () => once('bowl', () => {
  const [c, x] = mk(DISH.w, DISH.h + 2), k = kit(x), B = PET.dish, food = RAMP.wood;
  k.ball(7, 4, 5, 3, food, 1, 4, 3.6); k.px(5, 3, food[4]); k.px(9, 4, food[0]);
  k.P(1, 5, 14, 2, B[2]); k.P(1, 5, 14, 1, B[3]); k.P(2, 7, 12, 4, B[1]); k.P(2, 7, 1, 4, B[2]); k.P(13, 7, 1, 4, B[0]); k.P(2, 10, 12, 1, B[0]); k.P(6, 8, 4, 1, PAL.white); return rim(c);
});
// 동물 뒤에 그리는 밥과 그릇 안쪽 — food 2 가득 · 1 반 · 0 빔
export function dishBack(food) {
  const n = food === 1 || food === 2 ? food : 0, low = [4, 2, 0][n], rows = LIP - low + 1;
  return once('food' + n, () => { const [c, x] = mk(DISH.w, DISH.h); x.drawImage(bowl(), 0, 0, DISH.w, rows, 0, low, DISH.w, rows); return c; });
}
// 동물 앞에 그리는 그릇 앞면
export const dishFront = () => once('front', () => {
  const [c, x] = mk(DISH.w, DISH.h), tail = DISH.h - CUT; x.drawImage(bowl(), 0, LIP, DISH.w, CUT - LIP, 0, LIP, DISH.w, CUT - LIP); x.drawImage(bowl(), 0, CUT + 2, DISH.w, tail, 0, CUT, DISH.w, tail); return c;
});
// 동물의 발 점에서 그릇의 발 점까지 — way 는 1 오른쪽 · -1 왼쪽을 보고 먹을 때
export const dishAt = (p, way) => [way * (p.baby ? 13 : 15), 1];
export const heartSprite = () => once('heart', () => { const [c, x] = mk(9, 8); kit(x).dots(0, 0, ['.ab.ab.', 'abbbbbc', 'bbbbbbc', '.bbbbc.', '..bbc..', '...c...'], { a: 'apple.4', b: 'apple.2', c: 'apple.1' }); return outline(c); });
