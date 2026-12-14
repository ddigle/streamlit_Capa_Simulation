// Purpose: 모습 글자(5자리) 규칙 — 모습 팔레트 · 맞는지 보기 · 아무 모습 · 윗옷 색(순수 — DOM · 캔버스 · 다리 0).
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
