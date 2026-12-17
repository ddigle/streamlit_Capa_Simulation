// Purpose: 가축 규칙 — 닭 · 양 · 젖소 표와 농장 단계마다의 마리 상한 · 사기 · 하루 셈 · 먹이 · 거두기 · 팔기 · 저장 다시 맞추기 · 이웃에게 보내는 hd 부호 · 우리 자리 · 시계와 씨앗으로만 정하는 걸음(순수 — DOM · 캔버스 · 다리 0).
import { B64 } from '../base.js';

// ---- 표(끝에만 덧붙인다 — 번호가 곧 저장 · hd 의 종류) ----------------------------------
// 날은 게임 하루(실제 5분 — 12 가 한 시간)다. grow 다 자라는 날 · every 하나 만드는 날 · hold 몸에 지니는 수 · eat 하나 만들 때 먹는 끼 ·
// pen 사는 우리(hen 닭 마당 · big 풀밭) · speed 걸음(px/초) · leg 한 번 걷고 쉬는 묶음(ms). 돈(사는 값 · 집값 · 파는 값 · 먹이 값)은 여기 두지 않고 부르는 쪽이 준다
export const KINDS = [
  { id: 'hen', n: '닭', baby: '병아리', good: '달걀', pen: 'hen', grow: 12, every: 24, hold: 2, eat: 1, speed: 26, leg: 7000 },
  { id: 'sheep', n: '양', baby: '새끼 양', good: '양털', pen: 'big', grow: 24, every: 48, hold: 1, eat: 4, speed: 18, leg: 14000 },
  { id: 'cow', n: '젖소', baby: '송아지', good: '우유', pen: 'big', grow: 36, every: 24, hold: 2, eat: 2, speed: 16, leg: 15000 },
];
export const HERD_MAX = [[4, 2, 1], [5, 3, 1], [6, 3, 2]]; // 농장 단계마다 종류별 마리 상한
// SLOTS 셈하고 보내는 마리 수(목록 앞에서부터) · FEED_MAX 먹이통에 드는 끼 · FEED_GIFT 첫 동물과 함께 담겨 오는 끼 ·
// CATCH_UP 한 번에 따라잡는 날(실제 하루) — 새끼가 다 자라 가득 지니기까지 많아야 84일이라 그 뒤로는 바뀔 것이 없다
export const SLOTS = 16, FEED_MAX = 60, FEED_GIFT = 20, CATCH_UP = 288;
const GOODS_MAX = 1e6;
// 저장 herd = { day 마지막으로 센 날, feed 먹이통의 끼, list: [[종류, 자란 날, 만들 남은 날(0 은 쉬는 중), 지닌 수]…], goods: [달걀, 양털, 우유] }.
// 목록 차례가 곧 몇 번째 동물이고 hd · 걸음 씨앗이 이 차례를 쓰니, 이 판이 모르는 종류(뒤 판이 더한 것)도 빼지 않고 제자리에 둔 채 셈에서만 뺀다
const KNOWN = new Set(['day', 'feed', 'list', 'goods']);
export const newHerd = (day) => ({ day, feed: 0, list: [], goods: KINDS.map(() => 0) });
const isRow = (a) => Array.isArray(a) && Number.isInteger(a[0]) && a[0] >= 0;
export const grown = (a) => !!KINDS[a[0]] && a[1] >= KINDS[a[0]].grow;
export const ready = (a) => !!KINDS[a[0]] && a[3] > 0;
export const countOf = (h, kind) => h.list.filter((a) => a[0] === kind).length;

// 저장된 것을 믿지 않고 칸마다 다시 맞춘다(받은 것은 안 고친다). 수가 아니거나 0 아래면 0, 윗선을 넘으면 윗선 — 윗선을 올린 뒤 판이 쓴 것을 0 으로
// 되돌리면 동물이 새끼로 돌아가고 지닌 것이 사라진다. 앞날이면 오늘로. 모르는 종류의 줄 · 줄과 goods 의 뒤 칸 · 모르는 칸은 그대로 둔다
export function fixHerd(h, today) {
  if (!h || typeof h !== 'object' || Array.isArray(h)) return newHerd(today);
  const num = (n, max) => (Number.isInteger(n) && n > 0 ? Math.min(n, max) : 0), goods = Array.isArray(h.goods) ? h.goods : [];
  const fixRow = (a) => { const k = KINDS[a[0]]; return k ? [a[0], num(a[1], k.grow), num(a[2], k.every), num(a[3], k.hold), ...a.slice(4)] : a; };
  const out = {
    day: Number.isInteger(h.day) && h.day >= 0 ? Math.min(h.day, today) : today, feed: num(h.feed, FEED_MAX),
    list: (Array.isArray(h.list) ? h.list : []).filter(isRow).map(fixRow),
    goods: [...KINDS.map((_, i) => num(goods[i], GOODS_MAX)), ...goods.slice(KINDS.length)],
  };
  // __proto__ 는 옮겨 적으면 물건 뿌리를 바꾸므로 뺀다
  for (const k of Object.keys(h)) if (!KNOWN.has(k) && k !== '__proto__') out[k] = h[k];
  return out;
}
// 오늘까지 세고, 날이 바뀌었나를 낸다(사기 · 먹이 채우기는 오늘까지 센 판에 한다). 자라는 데는 시간만 든다. 다 자라면 먹이를 먹고 하나를 만들기
// 시작해 every 일 뒤 지닌다. 먹이가 모자라거나 다 지녔으면 쉰다 — 먹지도 줄지도 않는다. 먹이가 모자라면 목록 앞부터 먹는다
export function herdDays(h, today) {
  if (today === h.day) return false;
  const n = Math.min(today - h.day, CATCH_UP), known = h.list.slice(0, SLOTS).filter((a) => KINDS[a[0]]);
  h.day = today; // 시계가 뒤로 갔으면(n 이 0 아래) 세지 않고 오늘부터 다시
  for (let d = 0; d < n; d++) for (const a of known) {
    const k = KINDS[a[0]];
    if (!grown(a)) { a[1]++; continue; }
    if (a[3] >= k.hold) continue; // 만들던 중이면(윗선을 되돌린 판) 거둘 때까지 멈춘다 — 윗선을 넘겨 지니지 않는다
    if (!a[2]) { if (h.feed < k.eat) continue; h.feed -= k.eat; a[2] = k.every; }
    if (--a[2] === 0) a[3]++;
  }
  return true;
}

// 그 동물의 다음 일까지 남은 날 — 새끼는 다 자랄 때까지, 다 자란 것은 다음 하나를 지닐 때까지(쉬는 중이면 먹이를 먹고 처음부터). 다 지녔거나
// 먹이가 모자라 쉬면 0 — 기다리는 것이 날이 아니다. 모르는 종류도 0
export function daysLeft(h, a) {
  const k = KINDS[a[0]]; if (!k) return 0;
  if (!grown(a)) return k.grow - a[1];
  if (a[3] >= k.hold) return 0;
  return a[2] || (h.feed >= k.eat ? k.every : 0);
}

// ---- 사기 · 먹이 · 거두기 · 팔기 — 돈은 만지지 않는다(낼 값 · 받을 값만 낸다) -----------------
export const maxOf = (z, kind) => (HERD_MAX[z] || HERD_MAX[0])[kind] || 0; // 틀린 단계는 0단계로
export const room = (h, kind, z) => h.list.length < SLOTS && countOf(h, kind) < maxOf(z, kind);
// 새끼 하나를 들인다. 첫 동물이면 먹이가 함께 온다
export function buy(h, kind, z) {
  if (!room(h, kind, z)) return false;
  if (!h.list.length) h.feed = Math.max(h.feed, FEED_GIFT);
  h.list.push([kind, 0, 0, 0]);
  return true;
}
// 낼 값 — 닭장 · 외양간은 따로 팔지 않고 그 우리의 첫 마리 값에 얹는다. price = { hen, sheep, cow, coop, barn }
export function costOf(h, kind, price) {
  const { id, pen } = KINDS[kind], first = !h.list.some((a) => KINDS[a[0]] && KINDS[a[0]].pen === pen);
  return price[id] + (first ? price[pen === 'hen' ? 'coop' : 'barn'] : 0);
}
// 먹이통에 n 끼를 채운다 — 실제로 들어간 끼를 낸다
export function feed(h, n) {
  const add = Math.max(0, Math.min(Math.floor(n) || 0, FEED_MAX - h.feed));
  h.feed += add;
  return add;
}
// i 번째 동물이 지닌 것을 모두 거둔다 — 거둔 수를 낸다
export function take(h, i) {
  const a = h.list[i]; if (!a || !ready(a)) return 0;
  const n = a[3]; h.goods[a[0]] += n; a[3] = 0;
  return n;
}
// 거둔 것을 모두 판다 — sells 는 종류마다 하나 값. 받을 돈을 낸다
export function sellAll(h, sells) {
  let won = 0;
  KINDS.forEach((_, i) => { won += h.goods[i] * sells[i]; h.goods[i] = 0; });
  return won;
}

// ---- 이웃에게 보내는 칸 hd — 한 마리 한 글자: 종류(아래 2비트) + 꼴(위 2비트 — 0 새끼 · 1 다 자람 · 2 거둘 것 있음) --------
// 모르는 종류는 '_' 로 자리만 채운다 — 저장의 차례와 글자의 차례가 늘 같다. 아무도 없으면 빈 글(부르는 쪽이 칸을 지운다)
const look = (a) => (grown(a) ? (ready(a) ? 2 : 1) : 0);
export const encHerd = (h) => h.list.slice(0, SLOTS).map((a) => (KINDS[a[0]] ? B64[a[0] | (look(a) << 2)] : '_')).join('');
// 받은 글 → [{ kind, st } 또는 null …]. 모르는 글자 · 그 농장 단계의 상한을 넘는 마리는 그 자리만 null
export function decHerd(s, z) {
  if (typeof s !== 'string') return [];
  const n = KINDS.map(() => 0);
  return s.slice(0, SLOTS).split('').map((c) => {
    const v = B64.indexOf(c), kind = v & 3, st = v >> 2;
    if (v < 0 || st > 2 || !KINDS[kind] || ++n[kind] > maxOf(z, kind)) return null;
    return { kind, st };
  });
}

// ---- 우리 자리 — 농장 북쪽 띠(x 11 ~ 오른쪽 끝, y 1 ~ 5). 농장이 넓어지면 풀밭만 오른쪽으로 길어진다 ----------------
// w 는 농장 장면 폭, open 은 선 우리 { hen, big }. 위와 풀밭 오른쪽은 장면 테두리가 막는다
export const TROUGH = { x: 17, y: 5 }; // 먹이통 — 두 우리 사이 남쪽 모서리, 우리가 하나라도 서면 선다
// 그 동물이 있는 우리만 선다 — 저장의 list 와 decHerd 가 낸 목록을 모두 받는다
export function openOf(list) {
  const has = (pen) => list.slice(0, SLOTS).some((a) => { const k = a && KINDS[Array.isArray(a) ? a[0] : a.kind]; return !!k && k.pen === pen; });
  return { hen: has('hen'), big: has('big') };
}
// in 안쪽 칸 · house 집(왼쪽 위, 막힘) · gate 울타리 틈 · roam 걷는 칸(네 줄 — 위 두 줄은 집 오른쪽 top ~ x1, 아래 두 줄은 x0 ~ x1)
export function pens(w) {
  return {
    hen: { in: { x: 12, y: 1, w: 5, h: 4 }, house: { x: 12, y: 1, w: 2, h: 2 }, gate: { x: 14, y: 5 }, roam: { x0: 12, x1: 16, top: 14, y: 1 } },
    big: { in: { x: 18, y: 1, w: w - 19, h: 4 }, house: { x: 18, y: 1, w: 4, h: 2 }, gate: { x: 22, y: 5 }, roam: { x0: 19, x1: w - 3, top: 23, y: 1 } },
  };
}
// 선 우리의 울타리 칸 [x, y] 목록과 막힌 칸(y × w + x) — 막힌 칸은 울타리 · 집 · 먹이통
export function penCells(w, open) {
  const P = pens(w), fence = new Map(), solid = new Set(), key = (x, y) => y * w + x;
  const put = (x, y) => { if (x === TROUGH.x && y === TROUGH.y) return; fence.set(key(x, y), [x, y]); solid.add(key(x, y)); };
  for (const id of ['hen', 'big']) {
    if (!open[id]) continue;
    const { in: q, house, gate } = P[id], x0 = q.x - 1, x1 = id === 'hen' ? q.x + q.w : q.x + q.w - 1;
    for (let y = q.y; y < q.y + q.h; y++) { put(x0, y); if (id === 'hen') put(x1, y); }
    for (let x = x0; x <= x1; x++) if (x !== gate.x) put(x, gate.y);
    for (let j = 0; j < house.h; j++) for (let i = 0; i < house.w; i++) solid.add(key(house.x + i, house.y + j));
  }
  if (open.hen || open.big) solid.add(key(TROUGH.x, TROUGH.y));
  return { fence: [...fence.values()], solid };
}
// 선 우리의 자리(울타리 줄까지)인가 — 그 자리에 있던 장면 물건은 걷힌다
export function inPens(w, open, x, y) {
  const P = pens(w), right = { hen: 1, big: 0 };
  return ['hen', 'big'].some((id) => { const q = P[id].in; return !!open[id] && x >= q.x - 1 && x < q.x + q.w + right[id] && y >= 1 && y <= P[id].gate.y; });
}

// ---- 걸음 — 시각 · 주인 열쇠 · 몇 번째 동물인가로만 정한다(모든 화면이 같은 자리 · 통신 0). 씨앗 섞기는 정수 셈뿐이다 ----------
// 하루 길이와 기원은 base.js 의 게임 하루와 같은 값이다. 밤(21시 ~ 02시 — 하루의 뒤 4분의 1)에는 걸음 시계가 멈춰 그 자리에서 잔다
export const DAY_MS = 5 * 60 * 1000;
const EPOCH = Date.UTC(2026, 0, 1), AWAKE = DAY_MS * 0.75;
export function awakeClock(ms) {
  const day = Math.floor((ms - EPOCH) / DAY_MS), f = ms - EPOCH - day * DAY_MS;
  return { day, t: day * AWAKE + Math.min(f, AWAKE), night: f >= AWAKE };
}
// 시각 ms 에서 n 날이 더 바뀌기까지의 실제 시간(ms) — 첫 날은 지금 날이 끝날 때까지만 남았다
export const msLeft = (n, ms) => (n - 1) * DAY_MS + DAY_MS - (ms - EPOCH - Math.floor((ms - EPOCH) / DAY_MS) * DAY_MS);
function hash(s) { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
function mix(a, b) {
  let h = (a ^ Math.imul(b | 0, 0x9e3779b1)) >>> 0;
  h = Math.imul(h ^ (h >>> 16), 0x45d9f3b); h = Math.imul(h ^ (h >>> 16), 0x45d9f3b);
  return (h ^ (h >>> 16)) >>> 0;
}
const ZONE = 7; // 한 마리가 노니는 가로 칸 수 — 넓은 풀밭에서도 한 묶음 안에 걸어 닿는다
// 묶음 leg 가 끝날 때 서 있을 칸
function spot(seed, leg, roam) {
  const n = roam.x1 - roam.x0 + 1, z0 = roam.x0 + (n > ZONE ? seed % (n - ZONE + 1) : 0), z1 = Math.min(roam.x1, z0 + ZONE - 1);
  const h = mix(seed, leg), row = h & 3, lo = row < 2 ? Math.max(z0, roam.top) : z0;
  return lo > z1 ? [z0 + ((h >>> 2) % (z1 - z0 + 1)), roam.y + 2] : [lo + ((h >>> 2) % (z1 - lo + 1)), roam.y + row];
}
// (x, y) 는 발 점(px — 칸 가운데, 칸 위에서 11), dir 은 0 아래 · 1 위 · 2 왼쪽 · 3 오른쪽, frame 은 걸음 0 ~ 2, pose 는 walk · stand · eat · rest.
// 앞 묶음의 칸에서 이 묶음의 칸까지 걷고 남은 동안 쉰다. 올라갈 때는 가로 먼저, 내려갈 때는 세로 먼저 걸어 왼쪽 위 집을 지나지 않는다.
// 모르는 종류(뒤 판이 더한 것 — 목록에는 남는다)는 우리가 없어 null
export function walk(ownerKey, slot, kind, ms, w) {
  const k = KINDS[kind]; if (!k) return null;
  const roam = pens(w)[k.pen].roam, seed = hash(ownerKey + ':' + slot), { t, night } = awakeClock(ms), T = t + (seed % k.leg);
  const leg = Math.floor(T / k.leg), sec = (T - leg * k.leg) / 1000, [ax, ay] = spot(seed, leg - 1, roam), [bx, by] = spot(seed, leg, roam);
  const dx = (bx - ax) * 16, dy = (by - ay) * 16, up = dy < 0, len = Math.abs(dx) + Math.abs(dy), go = Math.min(len, sec * k.speed);
  const first = up ? Math.abs(dx) : Math.abs(dy), a = Math.min(go, first), b = go - a, X = up ? a : b, Y = up ? b : a;
  const x = ax * 16 + 8 + Math.sign(dx) * X, y = ay * 16 + 11 + Math.sign(dy) * Y, moving = go < len && !night;
  const side = go < len ? (up ? go < first : go >= first) : dx !== 0; // 옆을 보나 — 쉴 때는 옆으로 온 묶음이면 옆
  const dir = side ? (dx < 0 ? 2 : 3) : dy < 0 ? 1 : dy > 0 ? 0 : seed & 1 ? 2 : 3;
  const r = mix(seed ^ 0x5bd1, leg) % 10, idle = r < 4 ? 'stand' : r < 8 ? 'eat' : 'rest';
  return { x, y, dir, frame: moving ? [1, 0, 2, 0][Math.floor(go / 4) % 4] : 0, pose: night ? 'rest' : moving ? 'walk' : idle };
}
