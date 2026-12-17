// Purpose: 모습 글자(5자리) 규칙 — 모습 팔레트 · 맞는지 보기 · 아무 모습 · 별명에서 정하는 첫 모습 · 윗옷 색 · 사람 그림 칸 · 앉은 자세 치수 · 얹을 자리(머리 · 목 · 몸 상자)와 사람 상자(personBox) · 차림 글자(lx — 자리 열 · 표 WEAR · 안 가진 것 벗기기 · 산 것 목록 · 모자 밑 머리 · 탈이 덮고 남은 것)(순수 — DOM · 캔버스 · 다리 0).
import { LOOK } from '../palette.js';
import { B64, ri } from '../base.js';

// 모습 팔레트 — 모습 글자(5자리)는 피부 · 머리 모양 · 머리 색 · 윗옷 · 바지 번호다.
export const SKIN = LOOK.skin;
export const HAIRS = ['짧은 머리', '긴 머리', '올림 머리', '챙 모자'];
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
// 차림(lx)의 머리 모양 · 모자가 넓히는 만큼 — [발 점에서 양옆, 위 끝](선 그림, 테두리 포함)이고 WEAR.hair · WEAR.hat 의 줄 차례다. 옷 · 신발 · 소품은 상자 안에 든다.
// 모자와 함께 쓴 올림 머리는 뭉치의 위 테두리까지 그려 한 줄 더 위이고, 뭉치를 두는 모자는 뭉치 밑으로 내려 쓰므로 위 끝은 늘 뭉치다
const HAIR_REACH = [[7, -26], [7, -26], [10, -26], [8, -27]], HAT_REACH = [[7, -26], [9, -28], [7, -26], [9, -30], [7, -31], [8, -32], [7, -29]], BUN_TOP = -28;
// 탈이 넓히는 만큼 — WEAR.head · WEAR.suit 의 줄 차례(전신탈은 꼬리까지). 탈 밑의 머리 모양 · 모자는 안 보이므로 세지 않고, 앉은 다리도 이 안에 든다
const HEAD_REACH = [null, [9, -31], [9, -32], [11, -28], [9, -34], [10, -31], [9, -31], [9, -31], [10, -34]];
const SUIT_REACH = [null, [11, -31], [10, -34], [11, -32], [11, -28], [11, -28], [12, -30]];
// 틀린 모습 글자는 기본 모습(받는 쪽이 바꾸는 것과 같음)으로 본다. 자세는 1 · 2 만 앉음이고 그 밖은 서 있음. 머리 모양 · 모자를 더 고르지 않았으면 다섯 자리 모습의 상자 그대로
export function personBox(lk, lx, pose) {
  const po = pose === 1 || pose === 2 ? pose : 0, rows = po ? SIT_BOX[po] : BOX, w = lx ? readLx(lx) : [], drop = po ? SIT[po].drop : 0, more = w[HAIR_AT] || 0, hat = w[HAT_AT] || 0;
  const worn = SUIT_REACH[w[SUIT_AT]] || HEAD_REACH[w[HEAD_AT]];
  if (worn) return { x: -worn[0], y: worn[1] + drop, w: worn[0] * 2, h: 1 - worn[1] - drop, up: BOX[0].y - worn[1] - drop };
  if (!more && !hat) return rows[validLook(lk) ? +lk[1] : 0];
  const bun = hairUnder(lk, lx) === BUN, half = Math.max(-rows[0].x, HAIR_REACH[more][0], HAT_REACH[hat][0]);
  const top = bun ? BUN_TOP : Math.min(HAIR_REACH[more][1], HAT_REACH[hat][1]), y = top + drop;
  return { x: -half, y, w: half * 2, h: 1 - y, up: (bun ? 0 : BOX[0].y - top) - drop };
}

// 차림(lx) — 다섯 자리 모습 위에 더 고르는 꾸밈. 자리 열에 B64 한 글자씩이고 글자는 그 자리 표(WEAR)의 줄 번호다. 줄 0 은 다섯 자리 모습 그대로 · 안 씀.
// 번호가 곧 부호라 자리도 줄도 끝에만 덧붙인다. 앞 여섯 자리와 줄 0 은 공짜(free)이고 나머지는 산 것 목록(own)에 그 id 가 있어야 입는다
export const LX = Object.freeze(['eye', 'hair', 'hairc', 'top', 'bottom', 'shoes', 'hat', 'item', 'head', 'suit']);
const HAIR_AT = LX.indexOf('hair'), HAT_AT = LX.indexOf('hat'), HEAD_AT = LX.indexOf('head'), SUIT_AT = LX.indexOf('suit');
const wearRows = (zero, rows, more = {}) => Object.freeze([{ id: '', n: zero, free: true }, ...rows.map(([id, n, hair]) => ({ id, n, ...more, ...(hair && { hair }) }))].map(Object.freeze));
const FREE = { free: true };
// 모자의 hair — 올림 머리의 위 뭉치를 숨기나(hide) 두나(keep)
export const WEAR = Object.freeze({
  eye: wearRows('그대로', [['eye_round', '동그란 눈'], ['eye_shine', '반짝이는 눈'], ['eye_smile', '웃는 눈']], FREE),
  hair: wearRows('그대로', [['hair_bob', '단발머리'], ['hair_twin', '양 갈래 머리'], ['hair_curl', '곱슬머리']], FREE),
  hairc: wearRows('그대로', [['hairc_silver', '은색'], ['hairc_rose', '분홍'], ['hairc_sky', '하늘'], ['hairc_violet', '보라']], FREE),
  top: wearRows('그대로', [['top_stripe', '줄무늬 옷'], ['top_hood', '후드 옷'], ['top_apron', '앞치마']], FREE),
  bottom: wearRows('그대로', [['bottom_short', '반바지'], ['bottom_skirt', '치마']], FREE),
  shoes: wearRows('그대로', [['shoes_red', '빨강'], ['shoes_white', '하양'], ['shoes_black', '까망'], ['shoes_yellow', '노랑']], FREE),
  hat: wearRows('없음', [['hat_ribbon', '리본', 'keep'], ['hat_flower', '꽃핀', 'keep'], ['hat_straw', '밀짚모자', 'hide'], ['hat_wool', '털모자', 'hide'], ['hat_chef', '요리사 모자', 'hide'], ['hat_crown', '작은 왕관', 'keep']]),
  item: wearRows('없음', [['item_blush', '볼 하트'], ['item_glasses', '동그란 안경'], ['item_scarf', '목도리'], ['item_shades', '까만 안경']]),
  head: wearRows('없음', [['head_bear', '곰'], ['head_cat', '고양이'], ['head_dog', '강아지'], ['head_rabbit', '토끼'], ['head_chick', '병아리'], ['head_frog', '개구리'], ['head_panda', '판다'], ['head_fox', '여우']]),
  suit: wearRows('없음', [['suit_bear', '곰'], ['suit_rabbit', '토끼'], ['suit_cat', '고양이'], ['suit_penguin', '펭귄'], ['suit_sheep', '양'], ['suit_dino', '공룡']]),
});
// 받는 글의 길이 상한 — 자리를 늘린 뒤 판의 글도 이 안이다
const LX_MAX = 16;
const wearRow = (slot, n) => (LX.includes(slot) && Number.isInteger(n) && WEAR[slot][n]) || null;
// 받은 글 → 줄 번호 열. 글이 아니거나 너무 길면 모두 0, B64 밖 글자 · 표 밖 번호 · 모자란 자리는 그 자리만 0 이고 열째 뒤 글자는 보지 않는다
export function readLx(s) {
  const t = typeof s === 'string' && s.length <= LX_MAX ? s : '';
  return LX.map((slot, i) => { const n = i < t.length ? B64.indexOf(t[i]) : 0; return wearRow(slot, n) ? n : 0; });
}
// 줄 번호 열 → 보낼 글. 표 밖 번호는 0, 모두 0 이면 빈 글(부르는 쪽이 칸을 지운다)
export function writeLx(list) {
  const out = LX.map((slot, i) => (wearRow(slot, list[i]) ? list[i] : 0));
  return out.some((n) => n > 0) ? out.map((n) => B64[n]).join('') : '';
}
// 산 것 목록(own)에 있거나 공짜인가. 표에 없는 줄은 아니다
export function hasWear(own, slot, n) {
  const row = wearRow(slot, n);
  return !!row && (!!row.free || (Array.isArray(own) && own.includes(row.id)));
}
// 산 것 하나를 더한 새 목록 — 앞엣것은 모르는 id 까지 차례 그대로 남고, 이미 있으면 늘지 않는다
export function addOwn(own, id) {
  const list = Array.isArray(own) ? own.slice() : [];
  if (typeof id === 'string' && id && !list.includes(id)) list.push(id);
  return list;
}
// 내 저장의 차림(wear) → 보내고 그릴 글 — 안 가진 것 · 모르는 번호는 그 자리만 벗는다. 저장은 고치지 않는다(뒤 판이 입힌 것이 남게)
export function fixWear(wear, own) {
  const list = readLx(typeof wear === 'string' ? wear.slice(0, LX.length) : '');
  return writeLx(list.map((n, i) => (hasWear(own, LX[i], n) ? n : 0)));
}
// 탈이 덮고 남은 것 — 보이는 것만 적은 [모습 글자, 차림 글자]. 전신탈은 모두를 덮어 누가 입어도 같은 그림이고(그 탈 번호만 남음), 머리탈은 머리카락 · 모자 · 소품을
// 덮고 얼굴(피부 · 눈)과 옷은 남긴다. 탈이 없으면 모습은 그대로이고 차림은 아는 글자만 남는다. 그림과 그림 열쇠가 이것 하나를 쓴다
export const BASE_LOOK = '00000';
const HIDDEN = ['hair', 'hairc', 'hat', 'item'].map((slot) => LX.indexOf(slot));
export function seenAs(lk, lx) {
  const w = readLx(lx), face = validLook(lk) ? lk : BASE_LOOK;
  if (w[SUIT_AT]) return [BASE_LOOK, writeLx(w.map((n, i) => (i === SUIT_AT ? n : 0)))];
  if (w[HEAD_AT]) return [face[0] + '00' + face.slice(3), writeLx(w.map((n, i) => (HIDDEN.includes(i) ? 0 : n)))];
  return [lk, writeLx(w)];
}
// 저장할 차림 글 — 그 자리만 바꾸고 다른 자리와 열째 뒤 글자는 모르는 것도 그대로 둔다. 표에 없는 자리 · 줄이면 안 바꾼다. 다 벗으면 빈 글
export function setWear(wear, slot, n) {
  const t = typeof wear === 'string' ? wear : ''; if (!wearRow(slot, n)) return t;
  const i = LX.indexOf(slot), full = t.padEnd(LX.length, B64[0]), out = full.slice(0, i) + B64[n] + full.slice(i + 1);
  return /^A*$/.test(out) ? '' : out;
}
// 그릴 머리 모양 번호 — 0 ~ 3 은 HAIRS, 4 부터는 더 고른 머리(WEAR.hair 의 줄 1 부터). 모자를 쓰면 옛 머리 모양 「챙 모자」 는 짧은 머리로,
// 올림 머리는 뭉치를 숨기는 모자 밑에서 짧은 머리로 바뀐다
const BUN = 2, CAP = 3;
export function hairUnder(lk, lx) {
  const w = readLx(lx), more = w[HAIR_AT], hat = w[HAT_AT];
  const n = more ? HAIRS.length - 1 + more : validLook(lk) ? +lk[1] : 0;
  return hat && (n === CAP || (n === BUN && WEAR.hat[hat].hair === 'hide')) ? 0 : n;
}
