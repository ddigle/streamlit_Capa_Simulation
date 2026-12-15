// Purpose: 텃밭마을 사람 그림 — 모습 글자로 사람 도트 그림을 24×36 칸에 굽고, 오래 안 쓴 것부터 지우는 캐시와 한 프레임 굽기 몫을 맡는다.
import { PAL } from '../palette.js';
import { shade } from '../base.js';
import { ART } from '../state.js';
import { mk, outline, mirror, pen } from './kit.js';
import { SKIN, HAIRC, SHIRT, PANTS, PERSON } from '../rules/look.js';

// ---- 사람 --------------------------------------------------------------
function charCanvas(lk, dir, fr) {
  const [c, x] = mk(18, 29); const { P } = pen(x);
  const sk = SKIN[+lk[0]], hs = +lk[1], hc = HAIRC[+lk[2]], sh = SHIRT[+lk[3]], pa = PANTS[+lk[4]];
  const skD = shade(sk, -0.14), shD = shade(sh, -0.24), paD = shade(pa, -0.28), hcL = shade(hc, 0.28), hcD = shade(hc, -0.14), shoe = PAL.brown02;
  const capC = shade(sh, -0.35), capL = shade(capC, 0.35);
  const side = dir >= 2, up = dir === 1;
  if (hs === 1) { if (!side) P(2, 4, 12, 11, hcD); else P(8, 4, 5, 11, hcD); }
  // 다리
  if (!side) {
    const l = fr === 1 ? -1 : 0, rr = fr === 2 ? -1 : 0;
    P(5, 19 + l, 3, 5, pa); P(5, 24 + l, 3, 2, shoe); P(8, 19 + rr, 3, 5, paD); P(8, 24 + rr, 3, 2, shoe);
  } else if (fr === 0) { P(6, 19, 4, 5, pa); P(5, 24, 5, 2, shoe); }
  else { const a = fr === 1 ? 4 : 8, b = fr === 1 ? 8 : 4; P(b, 19, 3, 5, paD); P(b, 24, 3, 2, shoe); P(a, 19, 3, 5, pa); P(a - 1, 24, 4, 2, shoe); }
  // 몸 · 팔
  if (!side) {
    P(4, 12, 8, 7, sh); P(11, 12, 1, 7, shD); P(4, 18, 8, 1, shD); if (!up) P(7, 12, 2, 1, shade(sh, 0.35));
    const a = fr === 1 ? 1 : fr === 2 ? -1 : 0;
    P(2, 12 - a, 2, 3, sh); P(2, 15 - a, 2, 2, sk); P(12, 12 + a, 2, 3, shD); P(12, 15 + a, 2, 2, skD);
  } else {
    P(5, 12, 6, 7, sh); P(10, 12, 1, 7, shD); P(5, 18, 6, 1, shD);
    const ax = fr === 1 ? 5 : fr === 2 ? 9 : 7; P(ax, 13, 2, 3, shD); P(ax, 16, 2, 2, sk);
  }
  // 얼굴
  P(4, 2, 8, 10, sk); if (!side) { P(3, 3, 1, 8, sk); P(12, 3, 1, 8, skD); } else P(3, 4, 1, 6, sk);
  P(4, 11, 8, 1, skD);
  if (dir === 0) { P(5, 7, 1, 2, PAL.outline); P(10, 7, 1, 2, PAL.outline); P(4, 9, 2, 1, PAL.red14); P(10, 9, 2, 1, PAL.red14); }
  if (side) { P(5, 7, 1, 2, PAL.outline); P(5, 9, 2, 1, PAL.red14); }
  // 머리카락 · 모자
  if (hs === 3) {
    if (dir === 0) { P(3, 1, 10, 3, capC); P(2, 4, 12, 1, capC); P(3, 5, 1, 2, hc); P(12, 5, 1, 2, hc); P(5, 1, 3, 1, capL); }
    else if (up) { P(3, 1, 10, 4, capC); P(3, 5, 10, 5, hc); P(5, 1, 3, 1, capL); }
    else { P(4, 1, 8, 3, capC); P(1, 4, 6, 1, capC); P(9, 4, 3, 4, hc); P(5, 1, 3, 1, capL); }
  } else {
    if (dir === 0) {
      P(3, 1, 10, 3, hc); P(3, 4, 1, hs === 1 ? 8 : 3, hc); P(12, 4, 1, hs === 1 ? 8 : 3, hc); P(4, 4, 4, 1, hc); P(5, 1, 4, 1, hcL);
    } else if (up) {
      P(3, 1, 10, hs === 1 ? 13 : 10, hc); P(4, hs === 1 ? 14 : 11, 8, 1, hcD); P(5, 2, 3, 1, hcL);
    } else {
      P(4, 1, 8, 3, hc); P(9, 4, hs === 1 ? 4 : 3, hs === 1 ? 10 : 5, hc); P(4, 4, 2, 1, hc); P(5, 1, 3, 1, hcL);
    }
    if (hs === 2) { if (side) { P(10, -1, 3, 3, hc); P(11, -1, 1, 1, hcL); } else { P(6, -1, 4, 2, hc); P(7, -1, 2, 1, hcL); } }
  }
  return outline(c);
}
// 다섯 자리 모습 그림(18×29 — 테두리까지 그 안에서 두름)을 사람 칸 가운데 아래(왼 3 · 위 7)에 놓는다 — 칸만 커지고 그림은 픽셀까지 같다
const IN_W = 18, IN_H = 29;
function cellOf(c) { const [k, x] = mk(PERSON.w, PERSON.h); x.drawImage(c, (PERSON.w - IN_W) / 2, PERSON.h - IN_H); return k; }

// 그림 캐시 — 오래 안 쓴 것부터 지우는 2,000칸(모습을 자꾸 바꾸는 이웃이 있어도). 꺼낸 그림은 맨 뒤로 옮긴다
const CH_MAX = 2000;
function recall(key) { const s = ART.ch.get(key); if (s) { ART.ch.delete(key); ART.ch.set(key, s); } return s; }
// 오른쪽(방향 3)은 왼쪽(2)을 뒤집어 굽는다
function bake(lk, dir, fr) {
  const s = dir === 3 ? mirror(recall(lk + 2 + fr) || bake(lk, 2, fr)) : cellOf(charCanvas(lk, dir, fr));
  if (ART.ch.size >= CH_MAX) ART.ch.delete(ART.ch.keys().next().value);
  ART.ch.set(lk + dir + fr, s); return s;
}
// 굽기 몫과 상관없이 꺼내거나 굽는다(모습 고르기 창)
export function charSprite(lk, dir, fr) { return recall(lk + dir + fr) || bake(lk, dir, fr); }

// 한 프레임에 새로 굽는 것은 6장까지 — 처음 들어간 광장에 사람이 몰려도 한 프레임이 길어지지 않게. 뒤집기도 한 장으로 센다
const BAKE_MAX = 6;
let left = BAKE_MAX;
export function bakeTurn() { left = BAKE_MAX; }
// 기본 모습(받는 쪽이 틀린 모습을 바꾸는 글과 같음) 한 벌 — 지우지 않고 몫도 쓰지 않는다. 그림을 세울 때 한 번 굽는다
const BASE_LOOK = '00000', BASE = [];
export function buildPeople() { for (let d = 0; d < 4; d++) for (let f = 0; f < 3; f++) BASE[d * 3 + f] = d === 3 ? mirror(BASE[6 + f]) : cellOf(charCanvas(BASE_LOOK, d, f)); }
// 몫이 다 차면 그 모습의 있는 그림(같은 방향 다른 걸음 → 다른 방향), 그것도 없으면 기본 모습으로 그린다 — 다음 프레임에 다시 굽는다
function heldOf(lk, dir, fr) {
  for (const d of [dir, 0, 1, 2, 3]) for (const f of [fr, 0, 1, 2]) { const s = ART.ch.get(lk + d + f); if (s) return s; }
  return null;
}
// 그리기 돌림이 쓴다
export function personSprite(lk, dir, fr) {
  const s = recall(lk + dir + fr); if (s) return s;
  const need = dir === 3 && !ART.ch.has(lk + 2 + fr) ? 2 : 1;
  if (left >= need) { left -= need; return bake(lk, dir, fr); }
  return heldOf(lk, dir, fr) || BASE[dir * 3 + fr];
}
