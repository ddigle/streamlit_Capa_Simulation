// Purpose: 텃밭마을 사람 그림 — 모습 글자로 선 · 앉은(의자 · 바닥) 사람 도트 그림을 24×36 칸에 굽고, 오래 안 쓴 것부터 지우는 캐시와 한 프레임 굽기 몫을 맡는다.
import { PAL } from '../palette.js';
import { shade } from '../base.js';
import { ART } from '../state.js';
import { mk, outline, mirror, pen } from './kit.js';
import { SKIN, HAIRC, SHIRT, PANTS, PERSON, SIT, FIT } from '../rules/look.js';

// ---- 사람 --------------------------------------------------------------
// 뒤에서 앞으로 네 겹 — 뒷머리 · 몸(다리 · 몸통 · 팔) · 얼굴 · 머리카락(또는 모자). 겹마다 함수 하나이고 놓이는 자리는 FIT(머리 · 목 · 몸 상자)다.
// po 는 자세(0 섬 · 1 바닥 · 2 자리 — rules/look.js 의 SIT). 앉으면 머리 쪽 겹은 drop 만큼 내린 펜(H)으로, 몸은 자세대로 그린다(펜 B)
const IN_W = 18, IN_H = 29;
// 칸 좌표 상자 → 그림 펜(테두리 1px 안) 좌표 [x, y, w, h]
const penBox = (b) => [b.x - (PERSON.w - IN_W) / 2 - 1, b.y - (PERSON.h - IN_H) - 1, b.w, b.h];
function tonesOf(lk) {
  const sk = SKIN[+lk[0]], hc = HAIRC[+lk[2]], sh = SHIRT[+lk[3]], pa = PANTS[+lk[4]], cap = shade(sh, -0.35);
  return {
    hs: +lk[1], sk, skD: shade(sk, -0.14), hc, hcL: shade(hc, 0.28), hcD: shade(hc, -0.14), sh, shL: shade(sh, 0.35), shD: shade(sh, -0.24),
    pa, paD: shade(pa, -0.28), cap, capL: shade(cap, 0.35), shoe: PAL.brown02,
  };
}
function charCanvas(lk, dir, fr, po = 0) {
  const [c, x] = mk(IN_W, IN_H); const { P: B } = pen(x); const k = tonesOf(lk), dy = po ? SIT[po].drop : 0, torso = penBox(FIT[po][dir].body);
  const H = dy ? (X, Y, W, h, col) => B(X, Y + dy, W, h, col) : B;
  backHair(H, dir, k);
  if (po) sitBody(B, po, dir, k, torso); else standBody(B, dir, fr, k, torso);
  face(H, dir, k);
  (k.hs === 3 ? hat : hair)(H, dir, k);
  return outline(c);
}
function backHair(H, dir, k) {
  if (k.hs !== 1) return;
  if (dir < 2) H(2, 4, 12, 11, k.hcD); else H(8, 4, 5, 11, k.hcD);
}
function torsoOn(B, dir, k, [x, y, w, h]) {
  B(x, y, w, h, k.sh); B(x + w - 1, y, 1, h, k.shD);
  if (dir === 0) B(x + 3, y, 2, 1, k.shL);
}
function standBody(B, dir, fr, k, torso) {
  const [tx, ty, tw, th] = torso;
  // 다리
  if (dir < 2) {
    const l = fr === 1 ? -1 : 0, rr = fr === 2 ? -1 : 0;
    B(5, 19 + l, 3, 5, k.pa); B(5, 24 + l, 3, 2, k.shoe); B(8, 19 + rr, 3, 5, k.paD); B(8, 24 + rr, 3, 2, k.shoe);
  } else if (fr === 0) { B(6, 19, 4, 5, k.pa); B(5, 24, 5, 2, k.shoe); }
  else { const a = fr === 1 ? 4 : 8, b = fr === 1 ? 8 : 4; B(b, 19, 3, 5, k.paD); B(b, 24, 3, 2, k.shoe); B(a, 19, 3, 5, k.pa); B(a - 1, 24, 4, 2, k.shoe); }
  // 몸통 · 팔
  torsoOn(B, dir, k, torso); B(tx, ty + th - 1, tw, 1, k.shD);
  if (dir < 2) {
    const a = fr === 1 ? 1 : fr === 2 ? -1 : 0;
    B(2, 12 - a, 2, 3, k.sh); B(2, 15 - a, 2, 2, k.sk); B(12, 12 + a, 2, 3, k.shD); B(12, 15 + a, 2, 2, k.skD);
  } else { const ax = fr === 1 ? 5 : fr === 2 ? 9 : 7; B(ax, 13, 2, 3, k.shD); B(ax, 16, 2, 2, k.sk); }
}
// 앉은 몸(몸통 · 팔 · 다리) — 몸통 윗줄과 팔은 선 그림보다 drop 만큼 아래라 목 · 어깨 둘레가 선 그림과 같다. 모두 발 점 줄(펜 25)까지 내려와 발 자리는 그대로다.
// 자리(2) — 앞: 무릎이 앞으로 나와 허벅지가 몸통 아래를 덮고 정강이가 늘어진다. 옆: 허벅지가 앞으로 뻗고 무릎에서 정강이가 내려온다. 허벅지 윗줄이 엉덩이(hip)
// 바닥(1) — 앞 · 뒤: 책상다리(무릎이 양옆으로). 옆: 다리를 앞으로 뻗고 발끝이 선다
function sitBody(B, po, dir, k, torso) {
  if (po === 2) {
    if (dir < 2) {
      B(5, 23, 3, 1, k.pa); B(8, 23, 3, 1, k.paD); B(5, 24, 3, 2, k.shoe); B(8, 24, 3, 2, k.shoe);
      torsoOn(B, dir, k, torso);
      B(4, 21, 4, 2, k.pa); B(8, 21, 4, 2, k.paD);
      B(2, 17, 2, 4, k.sh); B(3, 21, 2, 1, k.sk); B(12, 17, 2, 4, k.shD); B(11, 21, 2, 1, k.skD);
    } else {
      B(2, 23, 3, 1, k.pa); B(1, 24, 4, 2, k.shoe);
      torsoOn(B, dir, k, torso);
      B(2, 21, 9, 2, k.pa); B(2, 22, 9, 1, k.paD);
      B(7, 17, 2, 4, k.shD); B(6, 21, 2, 1, k.sk);
    }
    return;
  }
  if (dir < 2) {
    const up = dir === 1;
    torsoOn(B, dir, k, torso);
    B(1, 23, 7, 3, up ? k.paD : k.pa); B(8, 23, 7, 3, k.paD);
    if (!up) { B(5, 24, 3, 1, k.shoe); B(8, 25, 3, 1, k.shoe); }
    else B(4, 23, 8, 2, k.shD);
    B(2, 20, 2, 3, k.sh); B(2, 23, 2, 1, k.sk); B(12, 20, 2, 3, k.shD); B(12, 23, 2, 1, k.skD);
  } else {
    B(1, 24, 9, 2, k.pa); B(1, 25, 9, 1, k.paD); B(0, 22, 2, 3, k.shoe);
    torsoOn(B, dir, k, torso); B(5, 24, 6, 2, k.paD);
    B(7, 20, 2, 3, k.shD); B(6, 23, 2, 1, k.sk);
  }
}
function face(H, dir, k) {
  H(4, 2, 8, 10, k.sk); if (dir < 2) { H(3, 3, 1, 8, k.sk); H(12, 3, 1, 8, k.skD); } else H(3, 4, 1, 6, k.sk);
  H(4, 11, 8, 1, k.skD);
  if (dir !== 1) { H(5, 7, 1, 2, PAL.outline); H(dir ? 5 : 4, 9, 2, 1, PAL.red14); }
  if (dir === 0) { H(10, 7, 1, 2, PAL.outline); H(10, 9, 2, 1, PAL.red14); }
}
function hat(H, dir, k) {
  if (dir === 0) { H(3, 1, 10, 3, k.cap); H(2, 4, 12, 1, k.cap); H(3, 5, 1, 2, k.hc); H(12, 5, 1, 2, k.hc); H(5, 1, 3, 1, k.capL); }
  else if (dir === 1) { H(3, 1, 10, 4, k.cap); H(3, 5, 10, 5, k.hc); H(5, 1, 3, 1, k.capL); }
  else { H(4, 1, 8, 3, k.cap); H(1, 4, 6, 1, k.cap); H(9, 4, 3, 4, k.hc); H(5, 1, 3, 1, k.capL); }
}
function hair(H, dir, k) {
  const long = k.hs === 1;
  if (dir === 0) {
    H(3, 1, 10, 3, k.hc); H(3, 4, 1, long ? 8 : 3, k.hc); H(12, 4, 1, long ? 8 : 3, k.hc); H(4, 4, 4, 1, k.hc); H(5, 1, 4, 1, k.hcL);
  } else if (dir === 1) {
    H(3, 1, 10, long ? 13 : 10, k.hc); H(4, long ? 14 : 11, 8, 1, k.hcD); H(5, 2, 3, 1, k.hcL);
  } else {
    H(4, 1, 8, 3, k.hc); H(9, 4, long ? 4 : 3, long ? 10 : 5, k.hc); H(4, 4, 2, 1, k.hc); H(5, 1, 3, 1, k.hcL);
  }
  // 올림 머리 뭉치
  if (k.hs === 2) { if (dir >= 2) { H(10, -1, 3, 3, k.hc); H(11, -1, 1, 1, k.hcL); } else { H(6, -1, 4, 2, k.hc); H(7, -1, 2, 1, k.hcL); } }
}
// 다섯 자리 모습 그림(18×29 — 테두리까지 그 안에서 두름)을 사람 칸 가운데 아래(왼 3 · 위 7)에 놓는다 — 칸만 커지고 그림은 픽셀까지 같다
function cellOf(c) { const [k, x] = mk(PERSON.w, PERSON.h); x.drawImage(c, (PERSON.w - IN_W) / 2, PERSON.h - IN_H); return k; }

// 그림 열쇠 — 선 그림은 모습 + 방향 + 걸음(7자), 앉은 그림은 모습 + 방향 + 's' + 자세(8자)라 겹치지 않는다. 앉은 그림은 걸음이 없고,
// 그 자세에 그림이 없는 방향(자리 앉음의 뒤)은 앞 그림으로. 자세는 1 · 2 만 앉음이고 그 밖은 서 있음
const poOf = (po) => (po === 1 || po === 2 ? po : 0);
const sitDir = (po, dir) => (SIT[po].dirs.includes(dir) ? dir : 0);
const keyOf = (lk, dir, fr, po) => (po ? lk + dir + 's' + po : lk + dir + fr);

// 그림 캐시 — 오래 안 쓴 것부터 지우는 2,000칸(모습을 자꾸 바꾸는 이웃이 있어도). 꺼낸 그림은 맨 뒤로 옮긴다
const CH_MAX = 2000;
function recall(key) { const s = ART.ch.get(key); if (s) { ART.ch.delete(key); ART.ch.set(key, s); } return s; }
// 오른쪽(방향 3)은 왼쪽(2)을 뒤집어 굽는다
function bake(lk, dir, fr, po) {
  const s = dir === 3 ? mirror(recall(keyOf(lk, 2, fr, po)) || bake(lk, 2, fr, po)) : cellOf(charCanvas(lk, dir, fr, po));
  if (ART.ch.size >= CH_MAX) ART.ch.delete(ART.ch.keys().next().value);
  ART.ch.set(keyOf(lk, dir, fr, po), s); return s;
}
// 굽기 몫과 상관없이 꺼내거나 굽는다(모습 고르기 창)
export function charSprite(lk, dir, fr, po) {
  po = poOf(po); if (po) { dir = sitDir(po, dir); fr = 0; }
  return recall(keyOf(lk, dir, fr, po)) || bake(lk, dir, fr, po);
}

// 한 프레임에 새로 굽는 것은 6장까지 — 처음 들어간 광장에 사람이 몰려도 한 프레임이 길어지지 않게. 뒤집기도 한 장으로 센다
const BAKE_MAX = 6;
let left = BAKE_MAX;
export function bakeTurn() { left = BAKE_MAX; }
// 기본 모습(받는 쪽이 틀린 모습을 바꾸는 글과 같음) 한 벌 — 선 그림 12장과 앉은 그림(자세마다 그림이 있는 방향). 지우지 않고 몫도 쓰지 않는다.
// 그림을 세울 때 한 번 굽는다
const BASE_LOOK = '00000', BASE = [], BASE_SIT = { 1: [], 2: [] };
export function buildPeople() {
  for (let d = 0; d < 4; d++) for (let f = 0; f < 3; f++) BASE[d * 3 + f] = d === 3 ? mirror(BASE[6 + f]) : cellOf(charCanvas(BASE_LOOK, d, f));
  for (const po of [1, 2]) { const b = BASE_SIT[po]; for (const d of SIT[po].dirs) b[d] = d === 3 ? mirror(b[2]) : cellOf(charCanvas(BASE_LOOK, d, 0, po)); }
}
// 몫이 다 차면 그 모습의 있는 그림(같은 방향 다른 걸음 → 다른 방향), 그것도 없으면 기본 모습으로 그린다 — 다음 프레임에 다시 굽는다.
// 앉은 사람은 앉은 그림으로만(그 모습의 같은 자세 다른 방향 → 기본 모습의 같은 자세) — 선 그림으로 바뀌어 보이지 않게
function heldOf(lk, dir, fr) {
  for (const d of [dir, 0, 1, 2, 3]) for (const f of [fr, 0, 1, 2]) { const s = ART.ch.get(lk + d + f); if (s) return s; }
  return null;
}
function heldSit(lk, dir, po) {
  for (const d of [dir, ...SIT[po].dirs]) { const s = ART.ch.get(keyOf(lk, d, 0, po)); if (s) return s; }
  return null;
}
// 그리기 돌림이 쓴다
export function personSprite(lk, dir, fr, po) {
  po = poOf(po); if (po) { dir = sitDir(po, dir); fr = 0; }
  const s = recall(keyOf(lk, dir, fr, po)); if (s) return s;
  const need = dir === 3 && !ART.ch.has(keyOf(lk, 2, fr, po)) ? 2 : 1;
  if (left >= need) { left -= need; return bake(lk, dir, fr, po); }
  if (po) return heldSit(lk, dir, po) || BASE_SIT[po][dir];
  return heldOf(lk, dir, fr) || BASE[dir * 3 + fr];
}
