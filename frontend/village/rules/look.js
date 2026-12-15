// Purpose: 모습 글자(5자리) 규칙 — 모습 팔레트 · 맞는지 보기 · 아무 모습 · 윗옷 색 · 사람 그림 칸과 사람 상자(personBox)(순수 — DOM · 캔버스 · 다리 0).
import { LOOK } from '../palette.js';
import { ri } from '../base.js';

// 모습 팔레트 — 모습 글자(5자리)는 피부 · 머리 모양 · 머리 색 · 윗옷 · 바지 번호다.
export const SKIN = LOOK.skin;
export const HAIRS = ['짧은 머리', '긴 머리', '올림 머리', '모자'];
export const HAIRC = LOOK.hair;
export const SHIRT = LOOK.shirt;
export const PANTS = LOOK.pants;
const LOOK_MAX = [SKIN.length, HAIRS.length, HAIRC.length, SHIRT.length, PANTS.length];
export function validLook(s) {
  if (typeof s !== 'string' || !/^[0-9]{5}$/.test(s)) return false;
  for (let i = 0; i < 5; i++) if (+s[i] >= LOOK_MAX[i]) return false;
  return true;
}
export function randomLook() { return LOOK_MAX.map((m) => ri(m)).join(''); }
export const lookShirt = (lk) => SHIRT[+lk[3]] || SHIRT[0];

// 사람 그림 칸 — 24×36 을 발 점에서 (−ox, −oy) 에 그린다. 양옆 3px · 위 7px 은 귀 · 모자 자리이고 발 자리는 그대로다
export const PERSON = Object.freeze({ w: 24, h: 36, ox: 12, oy: 34 });
// 사람 상자(발 점 기준) — 그 모습의 모든 방향 · 걸음 그림을 합친 불투명 상자(테두리 포함)로, 누르기 판정이 쓴다. 머리 모양마다 다르다(올림 머리는 1px 위 · 모자는 챙만큼 옆).
// up 은 귀 · 모자가 다섯 자리 모습의 머리 줄 위로 올라간 만큼이고 이름표 · 말풍선 · 감정을 그만큼 올린다 — 다섯 자리 모습은 모두 0
const BOX = [[-7, -26, 14, 27], [-7, -26, 14, 27], [-7, -27, 14, 28], [-8, -26, 16, 27]].map(([x, y, w, h]) => Object.freeze({ x, y, w, h, up: 0 }));
// 틀린 모습 글자는 기본 모습(받는 쪽이 바꾸는 것과 같음)으로 본다. 꾸밈(lx) · 자세(pose)는 아직 상자를 바꾸지 않는다
export function personBox(lk, _lx, _pose) { return BOX[validLook(lk) ? +lk[1] : 0]; }
