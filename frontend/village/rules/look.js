// Purpose: 모습 글자(5자리) 규칙 — 모습 팔레트 · 맞는지 보기 · 아무 모습 · 별명에서 정하는 첫 모습 · 윗옷 색 · 사람 그림 칸 · 앉은 자세 치수 · 얹을 자리(머리 · 목 · 몸 상자)와 사람 상자(personBox)(순수 — DOM · 캔버스 · 다리 0).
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
// 별명에서 정하는 모습 — 손대기 전에는 어디에도 남지 않는 새 판이 다시 열어도 · 다른 PC 에서도 같은 모습이게. 모습은 이웃에게 나가므로 이웃이 이미 아는
// 별명만 쓴다(저장 열쇠처럼 사람에게서 나온 것은 넣지 않는다)
export function lookFrom(name) {
  let h = 2166136261;
  return LOOK_MAX.map((m) => { for (let i = 0; i < name.length; i++) h = Math.imul(h ^ name.charCodeAt(i), 16777619); return (h >>> 16) % m; }).join('');
}
export const lookShirt = (lk) => SHIRT[+lk[3]] || SHIRT[0];

// 사람 그림 칸 — 24×36 을 발 점에서 (−ox, −oy) 에 그린다. 양옆 3px · 위 7px 은 귀 · 모자 자리이고 발 자리는 그대로다
export const PERSON = Object.freeze({ w: 24, h: 36, ox: 12, oy: 34 });
// 앉은 자세 — 번호는 presence po 와 같다(1 바닥 · 2 자리, 서 있으면 0). 같은 칸 · 같은 발 점에 그리고, 머리는 선 그림보다 drop 만큼 낮다
// (이름표 · 말풍선 · 감정 · 누르기 상자도 같이 내린다). hip 은 자리 앉음 그림의 엉덩이(허벅지 윗줄)가 발 점보다 위인 만큼이다.
// dirs 는 그림이 있는 방향 — 자리 앉음에는 뒤 그림이 없다(위를 보는 자리는 두지 않는다). 오른쪽(3)의 모양은 왼쪽을 뒤집은 것이다
export const SIT = Object.freeze({
  1: Object.freeze({ drop: 8, dirs: Object.freeze([0, 1, 2, 3]) }),
  2: Object.freeze({ drop: 5, hip: 5, dirs: Object.freeze([0, 2, 3]) }),
});
// 얹을 자리 — 사람 그림에서 머리(짧은 머리의 정수리 ~ 턱) · 목(턱 줄 ~ 옷깃 줄) · 몸(몸통만, 팔 · 다리 밖) 상자로 칸(24×36) 좌표다. FIT[자세][방향] 이고, 앉으면 셋 다
// drop 만큼 내려가고 몸은 허벅지 위까지로 짧아진다. 오른쪽(3)은 왼쪽을 뒤집은 자리. 긴 머리의 뒤판 · 올림 머리 뭉치 · 모자 챙은 머리 상자 밖으로 나간다.
// 사람 그림(art/people.js)의 몸통은 이 몸 상자에 그려지고, 얼굴 · 머리카락은 머리 상자에 맞춘 펜 자리로 적혀 있다
const fitBox = (x, y, w, h) => Object.freeze({ x, y, w, h });
function fitOf(po, dir) {
  const dy = po ? SIT[po].drop : 0, bh = po ? 4 : 7, side = dir >= 2, hw = side ? 9 : 10, bw = side ? 6 : 8;
  const at = (x, y, w, h) => fitBox(dir === 3 ? PERSON.w - x - w : x, y + dy, w, h), bx = side ? 9 : 8;
  return Object.freeze({ head: at(7, 9, hw, 11), neck: at(bx, 19, bw, 2), body: at(bx, 20, bw, bh) });
}
export const FIT = Object.freeze([0, 1, 2].map((po) => Object.freeze([0, 1, 2, 3].map((dir) => fitOf(po, dir)))));
// 사람 상자(발 점 기준) — 그 모습 · 자세의 모든 방향 · 걸음 그림을 합친 불투명 상자(테두리 포함)로, 누르기 판정이 쓴다. 머리 모양마다 다르다(올림 머리는 1px 위 · 모자는 챙만큼 옆).
// up 은 귀 · 모자가 다섯 자리 모습의 머리 줄 위로 올라간 만큼이고 이름표 · 말풍선 · 감정을 그만큼 올린다 — 다섯 자리 모습은 서면 0, 앉으면 −drop(그만큼 내림).
// 앉으면 머리 꼭대기가 drop 만큼 내려가고(올림 머리는 선 그림에서 칸 밖이라 잘린 위 테두리 한 줄이 생겨 1 더 위), 바닥 앉음은 다리가 양옆 · 앞으로 나와 넓다
const boxes = (rows, up) => rows.map(([x, y, w, h]) => Object.freeze({ x, y, w, h, up }));
const BOX = boxes([[-7, -26, 14, 27], [-7, -26, 14, 27], [-7, -27, 14, 28], [-8, -26, 16, 27]], 0);
const SIT_BOX = {
  1: boxes([[-9, -18, 18, 19], [-9, -18, 18, 19], [-9, -20, 18, 21], [-9, -18, 18, 19]], -SIT[1].drop),
  2: boxes([[-8, -21, 16, 22], [-8, -21, 16, 22], [-8, -23, 16, 24], [-8, -21, 16, 22]], -SIT[2].drop),
};
// 틀린 모습 글자는 기본 모습(받는 쪽이 바꾸는 것과 같음)으로 본다. 자세는 1 · 2 만 앉음이고 그 밖은 서 있음. 꾸밈(lx)은 아직 상자를 바꾸지 않는다
export function personBox(lk, _lx, pose) { return (pose === 1 || pose === 2 ? SIT_BOX[pose] : BOX)[validLook(lk) ? +lk[1] : 0]; }
