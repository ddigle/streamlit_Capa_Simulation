// Purpose: 텃밭마을 사람 그림 — 모습 글자로 사람 도트 그림을 그리고 캐시한다.
import { PAL } from '../palette.js';
import { shade } from '../base.js';
import { ART } from '../state.js';
import { mk, outline, mirror, pen } from './kit.js';
import { SKIN, HAIRC, SHIRT, PANTS } from '../rules/look.js';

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
export function charSprite(lk, dir, fr) {
  const key = lk + dir + fr; let s = ART.ch.get(key);
  if (!s) { s = dir === 3 ? mirror(charSprite(lk, 2, fr)) : charCanvas(lk, dir, fr); if (ART.ch.size > 800) ART.ch.delete(ART.ch.keys().next().value); ART.ch.set(key, s); } // 모습을 자꾸 바꾸는 이웃이 있어도 그림 칸은 800개까지만
  return s;
}
