// Purpose: 동전 규칙 — 값 표(ECON) · 동전 더하기 · 이긴 보상(하루 합 · 보상 번호 하나에 한 번) · 놀이 전적 · 출석 도장(액수 · 하루 한 번)과 그 저장 칸(win · gs · att)을 하나씩 다시 맞추기(순수 — 날은 부르는 쪽이 today() 로 준다).

// 값은 이 표 한 곳 — 화면은 여기서 읽어 적는다. max 동전 상한 · win 놀이마다 이긴 보상(om 오목 · sh 신발 · rp 가위바위보 · ho 홀짝)과 하루 합 ·
// stamp 도장판 칸 수와 액수(보통 · 다섯째 · 열째) · wear 사서 입는 것(열쇠는 rules/look.js WEAR 의 id) · stage 넓히기(0 → 1 · 1 → 2단계) · herd 새끼 한 마리와 첫 마리에
// 얹는 우리 · goods 생산품을 파는 값(rules/herd.js KINDS 의 차례 — 달걀 · 양털 · 우유) · feed 먹이 한 끼 · petWear 강아지 고양이 옷(열쇠는 rules/pet.js PWEAR 의 id).
// 씨앗 · 가구 · 농장 물건 · 칸 꾸밈의 값은 제 표(rules/farm.js · house.js · decor.js)에 있다
export const ECON = {
  max: 999999,
  win: { om: 60, sh: 40, rp: 20, ho: 20, day: 200 },
  stamp: { card: 10, pay: 100, five: 200, ten: 300 },
  wear: { hat_ribbon: 300, hat_flower: 300, hat_straw: 500, hat_wool: 500, hat_chef: 800, hat_crown: 1500, item_blush: 300, item_glasses: 500, item_scarf: 500, item_shades: 700,
    head_bear: 2000, head_cat: 2000, head_dog: 2000, head_rabbit: 2500, head_chick: 2500, head_frog: 2500, head_panda: 3000, head_fox: 3000,
    suit_bear: 6000, suit_rabbit: 7000, suit_cat: 7000, suit_penguin: 8000, suit_sheep: 8000, suit_dino: 9000 },
  stage: { farm: [4000, 10000], house: [3500, 9000] },
  herd: { hen: 400, sheep: 700, cow: 1000, coop: 200, barn: 400 }, goods: [25, 90, 60], feed: 4,
  petWear: { pet_h_ribbon: 200, pet_h_straw: 400, pet_h_wool: 400, pet_h_crown: 1200, pet_n_bell: 150, pet_n_bandana: 200, pet_n_bow: 250, pet_n_scarf: 300, pet_c_stripe: 500, pet_c_knit: 600, pet_c_rain: 700, pet_c_cape: 800 },
};
const GAMES = ['om', 'rp', 'ho', 'sh'], ENDS = ['win', 'lose', 'draw'];
const COUNT_MAX = 99999, IDS_KEEP = 30;
const isObj = (o) => !!o && typeof o === 'object' && !Array.isArray(o);
const int = (v, max) => (Number.isSafeInteger(v) && v > 0 ? Math.min(v, max) : 0);
// 보상 번호는 허브가 짓는 글이다(길이 · 꼴은 허브가 바꿀 수 있어 글자만 본다)
const isRw = (v) => typeof v === 'string' && /^[A-Za-z0-9_-]{1,40}$/.test(v);

// 동전을 더한다 — 상한에서 자르되, 작물을 팔아 이미 상한을 넘긴 사람의 돈은 줄이지 않는다
export const gain = (coins, n) => (coins >= ECON.max ? coins : Math.min(ECON.max, coins + n));

// ---- 저장 칸 -------------------------------------------------------------------
// 깨진 값은 그 값만 기본값으로 · 앞날로 적힌 날(앞서간 시계가 적은 것)은 오늘로. 앞날을 읽을 때만 자르면 날마다 다시 「오늘」 이 되어 그 앞날이 올 때까지
// 못 받으므로, 고친 값을 판에 적게 daysAhead 로 알린다(settleDays · draw.js 의 loadSave · takeSave)
export function fixWin(o, day) { const w = isObj(o) ? o : {}; return { d: int(w.d, day), sum: int(w.sum, ECON.win.day), ids: (Array.isArray(w.ids) ? w.ids : []).filter(isRw).slice(-IDS_KEEP) }; }
export function fixAtt(o, day) { const a = isObj(o) ? o : {}; return { n: int(a.n, COUNT_MAX), d: int(a.d, day), s: int(a.s, day) }; }
const isTally = (v) => Array.isArray(v) && v.length === 3 && v.every((n) => Number.isSafeInteger(n) && n >= 0);
// 넷 밖의 놀이(뒤 판이 늘린 것)도 꼴이 맞으면 지킨다
export function fixGs(o) {
  const src = isObj(o) ? o : {}, more = Object.keys(src).filter((g) => /^[a-z]{1,8}$/.test(g) && !GAMES.includes(g) && isTally(src[g]));
  return Object.fromEntries([...GAMES, ...more].map((g) => [g, isTally(src[g]) ? src[g].map((n) => Math.min(n, COUNT_MAX)) : [0, 0, 0]]));
}
export const daysAhead = (save, day) => [[save.att, 'd'], [save.att, 's'], [save.win, 'd']].some(([o, k]) => isObj(o) && o[k] > day);
export function settleDays(save, day) { if (!daysAhead(save, day)) return false; save.att = fixAtt(save.att, day); save.win = fixWin(save.win, day); return true; }

// ---- 놀이 ---------------------------------------------------------------------
// 이긴 보상 — 이번에 받은 원을 돌려준다. 같은 번호는 한 번만이고, 하루 합을 넘는 몫은 잘린다. 합이 차서 못 받은 번호도 기억한다(끝난 판의 장은 되풀이해
// 오므로 자정을 넘긴 장이 다음 날 몫으로 들어오지 않게). 번호는 날이 바뀌어도 남는다
export function payWin(save, { rw, g, day }) {
  if (!GAMES.includes(g) || !isRw(rw)) return 0;
  const w = fixWin(save.win, day); if (w.ids.includes(rw)) return 0;
  if (w.d !== day) { w.d = day; w.sum = 0; }
  const pay = Math.min(ECON.win[g], ECON.win.day - w.sum);
  save.win = { d: day, sum: w.sum + pay, ids: [...w.ids, rw].slice(-IDS_KEEP) }; save.coins = gain(save.coins, pay);
  return pay;
}
// 전적 — end 는 'win' · 'lose' · 'draw'
export function countGame(save, g, end) {
  const k = ENDS.indexOf(end); if (k < 0 || !GAMES.includes(g)) return;
  save.gs = fixGs(save.gs); save.gs[g][k] = Math.min(COUNT_MAX, save.gs[g][k] + 1);
}
// 앞서 was 로 센 한 판을 end 로 고쳐 센다
export function recountGame(save, g, was, end) {
  const k = ENDS.indexOf(was); if (k < 0 || !ENDS.includes(end) || !GAMES.includes(g)) return;
  save.gs = fixGs(save.gs); save.gs[g][k] = Math.max(0, save.gs[g][k] - 1); countGame(save, g, end);
}

// ---- 출석 도장 -------------------------------------------------------------------
// att — n 모두 찍은 수 · d 마지막으로 찍은 날 · s 마지막으로 카드를 닫거나 찍은 날. 덤은 「모두 몇 번째인가」 로만 정해져 며칠 쉬어도 잃는 것이 없다
export const stampPay = (k) => (k % ECON.stamp.card === 0 ? ECON.stamp.ten : k % 5 === 0 ? ECON.stamp.five : ECON.stamp.pay);
export const stampShow = (att, day) => { const a = fixAtt(att, day); return a.d < day && a.s < day; };
// 지금 도장판에 찍힌 칸 수 — 열째를 찍은 날은 꽉 찬 판을 보이고 다음 날부터 새 판이다
export const stampOn = (att, day) => { const a = fixAtt(att, day); return a.n % ECON.stamp.card || (a.n && a.d === day ? ECON.stamp.card : 0); };
// 찍는다 — 받은 원(0 = 오늘은 이미 찍음)
export function takeStamp(save, day) {
  const a = save.att = fixAtt(save.att, day); if (a.d >= day) return 0;
  const pay = stampPay(a.n + 1); save.att = { n: a.n + 1, d: day, s: day }; save.coins = gain(save.coins, pay); return pay;
}
// 카드를 닫는다 — 그날은 다시 안 뜨고, 게시판에서는 찍을 수 있다
export function shutStamp(save, day) { save.att = Object.assign(fixAtt(save.att, day), { s: day }); }
