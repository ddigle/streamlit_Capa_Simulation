// Purpose: 텃밭마을 사람 그림 — 모습 · 차림 글자로 선 · 앉은(의자 · 바닥) 사람 도트 그림을 24×36 칸에 굽고, 오래 안 쓴 것부터 지우는 캐시와 한 프레임 굽기 몫을 맡는다.
import { PAL, LOOK_X } from '../palette.js';
import { shade } from '../base.js';
import { ART } from '../state.js';
import { mk, outline, mirror, pen } from './kit.js';
import { SKIN, HAIRS, HAIRC, SHIRT, PANTS, PERSON, SIT, FIT, LX, BASE_LOOK, readLx, seenAs, hairUnder } from '../rules/look.js';
import { cheekRow, eyesOn, hairOn, hatOn, hatRest, itemOn, lensOn, dressOn } from './wear.js';
import { maskOn, suitOn } from './suits.js';

// ---- 사람 --------------------------------------------------------------
// 뒤에서 앞으로 네 겹 — 뒷머리 · 몸(다리 · 몸통 · 팔) · 얼굴 · 머리카락(또는 모자 · 머리탈). 전신탈은 네 겹을 통째로 갈음한다.
// 겹마다 함수 하나이고 몸통은 FIT 의 몸 상자에 놓는다(머리 · 목 상자는 얹는 것이 쓸 자리).
// po 는 자세(0 섬 · 1 바닥 · 2 자리 — rules/look.js 의 SIT). 앉으면 머리 쪽 겹은 drop 만큼 내린 펜(H)으로, 몸은 자세대로 그린다(펜 B)
const IN_W = 18, IN_H = 29, IN_X = (PERSON.w - IN_W) / 2, IN_Y = PERSON.h - IN_H, STRIPE = 1;
// 칸 좌표 상자 → 그림 펜(테두리 1px 안) 좌표 [x, y, w, h]
const penBox = (b) => [b.x - IN_X - 1, b.y - IN_Y - 1, b.w, b.h];
// 차림 글자 → 자리 이름마다 줄 번호
const wornOf = (lx) => Object.fromEntries(readLx(lx).map((n, i) => [LX[i], n]));
// 모습 글자 → 색 사다리. 끝 글자 G 반짝 점 · L 빛 · M 여린 빛 · D 그늘 · DD 짙은 그늘(빛은 왼쪽 위). 피부 빛은 짙은 피부일수록 여리다(흰 쪽으로 밝혀 회색 줄로 보이지 않게)
// flip 이면 뒤집어 쓸(오른쪽 보는) 옆모습이다 — on(x0, w0, x, w) 은 폭 w0 조각(왼쪽 끝 x0) 안에서 왼쪽 · 오른쪽 빛 · 그늘 줄의 x 를 맞바꿔, 뒤집은 뒤에도 빛이 왼쪽에서
// 온다. 위 · 아래에서 생기는 빛 · 그늘(정수리 · 앞머리 밑 · 턱 · 밑단)은 그대로다
function tonesOf(lk, lx, flip) {
  const w = wornOf(lx), hs = hairUnder(lk, lx), [shoe, shoeL] = LOOK_X.shoes[w.shoes] || [PAL.brown02, shade(PAL.brown02, 0.4)];
  const sk = SKIN[+lk[0]], hc = LOOK_X.hair[w.hairc] || HAIRC[+lk[2]], sh = SHIRT[+lk[3]], pa = PANTS[+lk[4]], capC = shade(sh, -0.35);
  const st = sh === PAL.green24 ? PAL.blue06 : PAL.cream14;
  return {
    ...w, more: Math.max(0, hs - HAIRS.length + 1), rest: hatRest(w.hat), st: w.top === STRIPE ? st : '', stD: shade(st, -0.14),
    flip, on: (x0, w0, x, w1) => (flip ? 2 * x0 + w0 - x - w1 : x), hs, sk, skL: shade(sk, 0.28 - 0.05 * +lk[0]), skD: shade(sk, -0.14),
    hc, hcG: shade(hc, 0.6), hcL: shade(hc, 0.28), hcM: shade(hc, 0.14), hcD: shade(hc, -0.14), hcDD: shade(hc, -0.28),
    sh, shG: shade(sh, 0.35), shL: shade(sh, 0.22), shD: shade(sh, -0.24), shDD: shade(sh, -0.4),
    pa, paL: shade(pa, 0.24), paD: shade(pa, -0.28), paDD: shade(pa, -0.45),
    cap: capC, capG: PAL.white, capL: shade(capC, 0.35), capD: shade(capC, -0.2), shoe, shoeL,
  };
}
function charCanvas(lk, dir, fr, po, flip, lx) {
  const dy = po ? SIT[po].drop : 0, torso = penBox(FIT[po][dir].body), k = { ...tonesOf(lk, lx, flip), ty: torso[1] };
  // 모자 · 더 고른 머리 · 탈은 둘레 여백까지 나가므로 사람 칸 통째로, 나머지는 18×29 안에 그린다(올림 머리 뭉치의 위 테두리가 잘린 모양까지 그대로)
  const full = k.hat || k.more || k.head || k.suit, [c, x] = full ? mk(PERSON.w, PERSON.h) : mk(IN_W, IN_H), { P } = pen(x);
  const B = full ? (X, Y, W, h, col) => P(X + IN_X, Y + IN_Y, W, h, col) : P;
  const H = dy ? (X, Y, W, h, col) => B(X, Y + dy, W, h, col) : B, U = k.rest ? under(H, k) : H;
  if (k.suit) { suitOn(H, B, po, dir, fr, k); return outline(c); }
  backHair(U, dir, k);
  if (po) sitBody(B, po, dir, k, torso); else standBody(B, dir, fr, k, torso);
  face(U, dir, k);
  if (k.head) { maskOn(H, dir, k); return outline(c); }
  (k.more ? hairOn : k.hs === 3 ? cap : hair)(U, dir, k);
  if (k.hat) hatOn(H, dir, k);
  if (k.item) itemOn(H, dir, k, fr);
  return full ? outline(c) : cellOf(outline(c));
}
// 덮는 모자 밑 — 모자가 앉는 줄(rest)보다 위는 그리지 않고, 그 줄에 닿는 점은 한 단 어둡게 그린다
function under(H, k) {
  const dim = { [k.sk]: k.skD, [k.skL]: k.skD, [k.hcG]: k.hcD, [k.hcL]: k.hcD, [k.hcM]: k.hcD, [k.hc]: k.hcD, [k.hcD]: k.hcDD };
  return (X, Y, W, h, col) => { for (let y = Math.max(Y, k.rest); y < Y + h; y++) H(X, y, W, 1, y === k.rest ? dim[col] || col : col); };
}
// 긴 머리의 어깨 뒤로 넘어간 판
function backHair(H, dir, k) {
  if (k.hs !== 1) return;
  if (dir < 2) { H(2, 4, 12, 11, k.hcD); H(2, 5, 1, 6, k.hc); H(13, 4, 1, 11, k.hcDD); } else { H(8, 4, 5, 11, k.hcD); H(8, 14, 5, 1, k.hcDD); }
}
// 몸통 — 왼쪽 두 줄 빛 · 오른쪽 그늘 · 밑단. 앞은 옷깃, 뒤는 머리 밑 그늘
function torsoOn(B, dir, k, [x, y, w, h]) {
  B(x, y, w, h, k.sh); B(k.on(x, w, x, 2), y, 2, h - 1, k.shL); B(k.on(x, w, x + w - 1, 1), y, 1, h, k.shD);
  if (dir < 2) B(x + w - 2, y + 1, 1, h - 2, k.shD);
  if (h > 4) { B(x, y + h - 2, w, 1, k.shD); B(x, y + h - 1, w, 1, k.shDD); } else B(x, y + h - 1, w, 1, k.shD);
  if (dir === 0) B(x + 3, y, 2, 1, k.shG); else if (dir === 1) B(x + 2, y, w - 3, 1, k.shD);
}
function standBody(B, dir, fr, k, torso) {
  // 다리
  if (dir < 2) {
    const l = fr === 1 ? -1 : 0, rr = fr === 2 ? -1 : 0;
    B(5, 19 + l, 3, 5, k.pa); B(5, 19 + l, 1, 5, k.paL); B(6, 20 + l, 1, 1, k.paL); B(7, 19 + l, 1, 5, k.paD); B(5, 24 + l, 3, 2, k.shoe); B(5, 24 + l, 2, 1, k.shoeL);
    B(8, 19 + rr, 3, 5, k.paD); B(10, 19 + rr, 1, 5, k.paDD); B(8, 24 + rr, 3, 2, k.shoe); B(8, 24 + rr, 1, 1, k.shoeL);
  } else if (fr === 0) { B(6, 19, 4, 5, k.pa); B(k.on(6, 4, 6, 1), 19, 1, 5, k.paL); B(k.on(6, 4, 9, 1), 19, 1, 5, k.paD); B(5, 24, 5, 2, k.shoe); B(k.on(5, 5, 5, 2), 24, 2, 1, k.shoeL); }
  else {
    const a = fr === 1 ? 4 : 8, b = fr === 1 ? 8 : 4;
    B(b, 19, 3, 5, k.paD); B(k.on(b, 3, b + 2, 1), 19, 1, 5, k.paDD); B(b, 24, 3, 2, k.shoe);
    B(a, 19, 3, 5, k.pa); B(k.on(a, 3, a, 1), 19, 1, 5, k.paL); B(k.on(a, 3, a + 2, 1), 19, 1, 5, k.paD); B(a - 1, 24, 4, 2, k.shoe); B(k.on(a - 1, 4, a - 1, 2), 24, 2, 1, k.shoeL);
  }
  // 몸통 · 팔
  torsoOn(B, dir, k, torso); dressOn(B, 0, dir, fr, k, torso);
  if (dir < 2) {
    const a = fr === 1 ? 1 : fr === 2 ? -1 : 0;
    armL(B, 2, 12 - a, 3, k); B(2, 15 - a, 2, 2, k.sk); B(2, 15 - a, 1, 1, k.skL);
    armR(B, 12, 12 + a, 3, k); B(12, 15 + a, 2, 2, k.skD);
  } else { const ax = fr === 1 ? 5 : fr === 2 ? 9 : 7; armR(B, ax, 13, 3, k); B(ax, 16, 2, 2, k.sk); B(k.on(ax, 2, ax, 1), 16, 1, 1, k.skL); }
}
// 소매 — 빛 쪽(왼팔) · 그늘 쪽(오른팔 · 옆모습 팔). 끝 줄은 소맷단
function armL(B, x, y, h, k) { B(x, y, 2, h, k.sh); B(x, y, 1, h - 1, k.shL); B(x, y + h - 1, 2, 1, k.shD); if (k.st) sleeve(B, x, y, h, k.st, k); }
function armR(B, x, y, h, k) { B(x, y, 2, h, k.shD); B(x, y + h - 1, 2, 1, k.shDD); if (k.st) sleeve(B, x, y, h, k.stD, k); }
// 줄무늬 소매 — 몸통 윗줄(ty)에서 센 줄이 몸통의 줄과 이어지게
function sleeve(B, x, y, h, col, k) { for (let Y = y; Y < y + h; Y++) if ((Y - k.ty) & 1) B(x, Y, 2, 1, col); }
// 앉은 몸(몸통 · 팔 · 다리) — 몸통 윗줄과 팔은 선 그림보다 drop 만큼 아래라 목 · 어깨 둘레가 선 그림과 같다. 모두 발 점 줄(펜 25)까지 내려와 발 자리는 그대로다.
// 자리(2) — 앞: 무릎이 앞으로 나와 허벅지가 몸통 아래를 덮고 정강이가 늘어진다. 옆: 허벅지가 앞으로 뻗고 무릎에서 정강이가 내려온다. 허벅지 윗줄이 엉덩이(hip)
// 바닥(1) — 앞 · 뒤: 책상다리(무릎이 양옆으로). 옆: 다리를 앞으로 뻗고 발끝이 선다. 허벅지 윗면이 빛을 받고 정강이 · 바닥 쪽이 그늘이다
function sitBody(B, po, dir, k, torso) {
  if (po === 2) {
    if (dir < 2) {
      B(5, 23, 3, 1, k.paD); B(8, 23, 3, 1, k.paDD); B(5, 24, 3, 2, k.shoe); B(5, 24, 2, 1, k.shoeL); B(8, 24, 3, 2, k.shoe); B(8, 24, 1, 1, k.shoeL);
      torsoOn(B, dir, k, torso);
      B(4, 21, 4, 2, k.pa); B(5, 21, 2, 1, k.paL); B(8, 21, 4, 2, k.paD); B(8, 21, 3, 1, k.pa); dressOn(B, po, dir, 0, k, torso);
      armL(B, 2, 17, 4, k); B(3, 21, 2, 1, k.sk); armR(B, 12, 17, 4, k); B(11, 21, 2, 1, k.skD);
    } else {
      B(2, 23, 3, 1, k.paD); B(1, 24, 4, 2, k.shoe); B(k.on(1, 4, 1, 2), 24, 2, 1, k.shoeL);
      torsoOn(B, dir, k, torso);
      B(2, 21, 9, 2, k.pa); B(k.on(2, 9, 2, 3), 21, 3, 1, k.paL); B(2, 22, 9, 1, k.paD); dressOn(B, po, dir, 0, k, torso);
      armR(B, 7, 17, 4, k); B(6, 21, 2, 1, k.sk); B(k.on(6, 2, 6, 1), 21, 1, 1, k.skL);
    }
    return;
  }
  if (dir < 2) {
    const up = dir === 1;
    torsoOn(B, dir, k, torso);
    B(1, 23, 7, 3, up ? k.paD : k.pa); B(8, 23, 7, 3, k.paD); B(1, 25, 7, 1, k.paD); B(8, 25, 7, 1, k.paDD);
    if (!up) { B(4, 23, 3, 1, k.paL); B(1, 24, 1, 1, k.paL); B(9, 23, 3, 1, k.pa); B(5, 24, 3, 1, k.shoe); B(5, 24, 1, 1, k.shoeL); B(8, 25, 3, 1, k.shoe); }
    else { B(1, 24, 2, 1, k.pa); B(4, 23, 8, 1, k.shD); B(4, 24, 8, 1, k.shDD); }
    dressOn(B, po, dir, 0, k, torso);
    armL(B, 2, 20, 3, k); B(2, 23, 2, 1, k.sk); B(2, 23, 1, 1, k.skL); armR(B, 12, 20, 3, k); B(12, 23, 2, 1, k.skD);
  } else {
    B(1, 24, 9, 2, k.pa); B(2, 24, 3, 1, k.paL); B(1, 25, 9, 1, k.paD); B(0, 22, 2, 3, k.shoe); B(k.on(0, 2, 0, 1), 22, 1, 1, k.shoeL);
    torsoOn(B, dir, k, torso); B(5, 24, 6, 1, k.paD); B(5, 25, 6, 1, k.paDD); dressOn(B, po, dir, 0, k, torso);
    armR(B, 7, 20, 3, k); B(6, 23, 2, 1, k.sk); B(k.on(6, 2, 6, 1), 23, 1, 1, k.skL);
  }
}
// 얼굴 — 왼쪽 볼 빛 · 오른쪽과 턱 그늘 · 앞머리(모자 챙) 밑 그늘. 눈은 테두리 색 그대로라 작은 크기에서도 보는 쪽이 읽힌다
function face(H, dir, k) {
  H(4, 2, 8, 10, k.sk); if (dir < 2) { H(3, 3, 1, 8, k.skL); H(12, 3, 1, 8, k.skD); } else H(3, 4, 1, 6, k.flip ? k.skD : k.skL);
  H(4, 11, 8, 1, k.skD);
  if (dir === 1) return;
  const brim = k.hs === 3;
  if (dir === 0) H(4, 5, brim ? 8 : 4, 1, k.skD); else if (brim) { H(3, 5, 4, 1, k.skD); H(7, 4, 2, 1, k.skD); } else { H(4, 5, 2, 1, k.skD); H(6, 4, 3, 1, k.skD); }
  const pink = cheekRow(k); if (pink) { H(dir ? 5 : 4, pink, 2, 1, PAL.red14); if (dir === 0) H(10, pink, 2, 1, PAL.red14); }
  if (k.item) lensOn(H, dir, k);
  if (k.eye) { eyesOn(H, dir, k); return; }
  H(5, 7, 1, 2, PAL.outline); if (dir === 0) H(10, 7, 1, 2, PAL.outline);
}
// 모자 — 왼쪽 위 빛과 반짝 점 · 오른쪽 그늘 · 짙은 챙. 밑으로 나온 머리카락은 챙 밑 그늘부터
function cap(H, dir, k) {
  if (dir === 0) {
    H(3, 1, 10, 3, k.cap); H(11, 2, 2, 2, k.capD); H(4, 1, 4, 1, k.capL); H(4, 2, 1, 1, k.capL); H(5, 1, 1, 1, k.capG); H(2, 4, 12, 1, k.capD);
    H(3, 5, 1, 2, k.hc); H(12, 5, 1, 2, k.hcD);
  } else if (dir === 1) {
    H(3, 1, 10, 4, k.cap); H(11, 2, 2, 2, k.capD); H(3, 4, 10, 1, k.capD); H(4, 1, 4, 1, k.capL); H(4, 2, 1, 1, k.capL); H(5, 1, 1, 1, k.capG);
    H(3, 5, 10, 5, k.hc); H(3, 5, 10, 1, k.hcD); H(11, 5, 2, 5, k.hcD); H(5, 7, 1, 3, k.hcD); H(8, 6, 1, 4, k.hcD);
  } else {
    const t = (a, w) => k.on(4, 8, a, w);
    H(4, 1, 8, 3, k.cap); H(t(10, 2), 2, 2, 2, k.capD); H(t(4, 4), 1, 4, 1, k.capL); H(t(4, 1), 2, 1, 1, k.capL); H(t(5, 1), 1, 1, 1, k.capG); H(1, 4, 6, 1, k.capD);
    H(9, 4, 3, 4, k.hc); H(9, 4, 3, 1, k.hcD); H(k.on(9, 3, 11, 1), 4, 1, 4, k.hcD);
  }
}
// 머리카락 — 정수리 왼쪽 빛과 반짝 점 · 오른쪽 그늘. 긴 머리는 옆 가닥과 윤기 띠, 올림 머리는 뭉치와 뭉치 밑 그늘이 더 있다
function hair(H, dir, k) {
  const long = k.hs === 1, bun = k.hs === 2, t = (a, w) => k.on(4, 8, a, w);
  if (dir === 0) {
    H(3, 1, 10, 3, k.hc); H(10, 2, 3, 2, k.hcD); H(3, 4, 1, long ? 8 : 3, k.hc); H(12, 4, 1, long ? 8 : 3, k.hcD); H(4, 4, 4, 1, k.hcD); H(3, 3, 1, 1, k.hcD);
    if (long) { H(2, 6, 2, 1, k.hcM); H(3, 7, 1, 1, k.hcM); H(3, 9, 1, 3, k.hcD); }
  } else if (dir === 1) {
    const h = long ? 13 : 10;
    H(3, 1, 10, h, k.hc); H(11, 2, 2, h - 1, k.hcD); H(4, long ? 14 : 11, 8, 1, k.hcD);
    H(5, long ? 8 : 6, 1, long ? 6 : 5, k.hcD); H(8, long ? 7 : 5, 1, long ? 7 : 6, k.hcD);
    if (long) { H(4, 5, 7, 1, k.hcM); H(3, 6, 1, 1, k.hcM); }
  } else {
    const w = long ? 4 : 3, h = long ? 10 : 5, s = (a, n) => k.on(9, w, a, n); // 뒷머리 가닥의 폭 · 길이
    H(4, 1, 8, 3, k.hc); H(9, 4, w, h, k.hc); H(t(9, 3), 2, 3, 2, k.hcD); H(s(11, w - 2), 4, w - 2, h, k.hcD); H(4, 4, 2, 1, k.hcD);
    if (long) { H(s(9, 2), 6, 2, 1, k.hcM); H(s(9, 2), 12, 2, 2, k.hcD); }
  }
  if (!bun) { const n = dir < 2 ? 6 : 5; H(t(4, n), 1, n, 1, k.hcL); if (dir < 2) H(4, 2, 2, 1, k.hcL); H(t(5, 1), 1, 1, 1, k.hcG); return; }
  // 올림 머리 뭉치
  if (dir < 2) { H(4, 1, 2, 1, k.hcL); H(4, 2, 2, 1, k.hcL); H(6, 1, 4, 1, k.hcD); H(6, -1, 4, 2, k.hc); H(9, -1, 1, 2, k.hcD); H(6, -1, 3, 1, k.hcL); H(7, -1, 1, 1, k.hcG); }
  else { H(k.flip ? 6 : 4, 1, 4, 1, k.hcL); H(k.flip ? 8 : 5, 1, 1, 1, k.hcG); H(10, -1, 3, 3, k.hc); H(k.on(10, 3, 12, 1), -1, 1, 3, k.hcD); H(10, 1, 3, 1, k.hcD); H(k.on(10, 3, 10, 2), -1, 2, 1, k.hcL); }
}
// 다섯 자리 모습 그림(18×29 — 테두리까지 그 안에서 두름)을 사람 칸 가운데 아래(왼 3 · 위 7)에 놓는다 — 둘레 여백은 비어 있고, 얹는 것이 쓸 자리다
function cellOf(c) { const [k, x] = mk(PERSON.w, PERSON.h); x.drawImage(c, IN_X, IN_Y); return k; }
// 한 장을 굽는다 — 오른쪽(방향 3)은 빛 자리만 바꿔 그린 왼쪽(2)을 뒤집는다(모양은 왼쪽을 뒤집은 것과 같다)
const paint = (lk, dir, fr, po, lx) => (dir === 3 ? mirror(charCanvas(lk, 2, fr, po, true, lx)) : charCanvas(lk, dir, fr, po, false, lx));

// 그림 열쇠 — 선 그림은 모습 + 방향 + 걸음(7자), 앉은 그림은 모습 + 방향 + 's' + 자세(8자)라 겹치지 않는다. 앉은 그림은 걸음이 없고,
// 그 자세에 그림이 없는 방향(자리 앉음의 뒤)은 앞 그림으로. 자세는 1 · 2 만 앉음이고 그 밖은 서 있음
const poOf = (po) => (po === 1 || po === 2 ? po : 0);
const sitDir = (po, dir) => (SIT[po].dirs.includes(dir) ? dir : 0);
const keyOf = (who, dir, fr, po) => (po ? who + dir + 's' + po : who + dir + fr);

// 모습 · 차림 글자를 보이는 것만 남긴다 — 이웃이 보낸 글의 모르는 글자와 탈이 덮은 것은 떨어져 나가 열쇠가 늘지 않고, 아무것도 안 걸쳤으면 빈 글이라 열쇠도 그림도
// 다섯 자리 모습 그대로다
const shown = (lk, lx) => (lx ? seenAs(lk, lx) : [lk, '']);
// 그림 캐시 — 오래 안 쓴 것부터 지우는 2,000칸(모습을 자꾸 바꾸는 이웃이 있어도). 꺼낸 그림은 맨 뒤로 옮긴다
const CH_MAX = 2000;
function recall(key) { const s = ART.ch.get(key); if (s) { ART.ch.delete(key); ART.ch.set(key, s); } return s; }
function bake(who, lk, dir, fr, po, lx) {
  const s = paint(lk, dir, fr, po, lx);
  if (ART.ch.size >= CH_MAX) ART.ch.delete(ART.ch.keys().next().value);
  ART.ch.set(keyOf(who, dir, fr, po), s); return s;
}
// 굽기 몫과 상관없이 꺼내거나 굽는다(모습 고르기 창)
export function charSprite(lk, dir, fr, po, lx) {
  po = poOf(po); if (po) { dir = sitDir(po, dir); fr = 0; }
  const [look, w] = shown(lk, lx), who = look + w;
  return recall(keyOf(who, dir, fr, po)) || bake(who, look, dir, fr, po, w);
}

// 한 프레임에 새로 굽는 것은 6장까지 — 처음 들어간 광장에 사람이 몰려도 한 프레임이 길어지지 않게
const BAKE_MAX = 6;
let left = BAKE_MAX;
export function bakeTurn() { left = BAKE_MAX; }
// 기본 모습(받는 쪽이 틀린 모습을 바꾸는 글과 같음) 한 벌 — 선 그림 12장과 앉은 그림(자세마다 그림이 있는 방향). 지우지 않고 몫도 쓰지 않는다.
// 그림을 세울 때 한 번 굽는다
const BASE = [], BASE_SIT = { 1: [], 2: [] };
export function buildPeople() {
  for (let d = 0; d < 4; d++) for (let f = 0; f < 3; f++) BASE[d * 3 + f] = paint(BASE_LOOK, d, f, 0, '');
  for (const po of [1, 2]) { const b = BASE_SIT[po]; for (const d of SIT[po].dirs) b[d] = paint(BASE_LOOK, d, 0, po, ''); }
}
// 몫이 다 차면 그 모습의 있는 그림(같은 방향 다른 걸음 → 다른 방향), 그것도 없으면 기본 모습으로 그린다 — 다음 프레임에 다시 굽는다.
// 앉은 사람은 앉은 그림으로만(그 모습의 같은 자세 다른 방향 → 기본 모습의 같은 자세) — 선 그림으로 바뀌어 보이지 않게
function heldOf(who, dir, fr) {
  for (const d of [dir, 0, 1, 2, 3]) for (const f of [fr, 0, 1, 2]) { const s = ART.ch.get(who + d + f); if (s) return s; }
  return null;
}
function heldSit(who, dir, po) {
  for (const d of [dir, ...SIT[po].dirs]) { const s = ART.ch.get(keyOf(who, d, 0, po)); if (s) return s; }
  return null;
}
// 그리기 돌림이 쓴다
export function personSprite(lk, dir, fr, po, lx) {
  po = poOf(po); if (po) { dir = sitDir(po, dir); fr = 0; }
  const [look, w] = shown(lk, lx), who = look + w;
  const s = recall(keyOf(who, dir, fr, po)); if (s) return s;
  if (left > 0) { left--; return bake(who, look, dir, fr, po, w); }
  if (po) return heldSit(who, dir, po) || BASE_SIT[po][dir];
  return heldOf(who, dir, fr) || BASE[dir * 3 + fr];
}
