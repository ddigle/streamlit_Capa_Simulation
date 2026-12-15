// Purpose: 넓힌 땅 규칙 — 밭 · 집을 앞 판이 아는 몫과 나머지로 나누고 붙인다. 저장(farm · house 와 wide 칸)과 이웃에게 보내는 칸(fa · fz · fx / ho · hz · hx)이 같은 나누기를 쓴다(순수 — DOM · 캔버스 · 다리 0).
import { B64, weatherOf } from '../base.js';
import { FARM_STAGES, HOUSE_STAGES } from './stages.js';
import { FW, FH, FN, encFarm, decFarm, growDay } from './farm.js';
import { WALLS, FLOORS, FURN, WALLS_ALL, FLOORS_ALL, FURN_ALL, FURN_BY, encHouse, decHouse, settleItems } from './house.js';

// 앞 판은 밭 84칸 · 옛 벽지 · 옛 가구 · 단계 0 방만 알고, 모르는 꼴이면 첫 밭 · 첫 집으로 되돌린다. 그래서 옛 자리(farm · house / fa · ho)에는 앞 판이 아는
// 몫만 두고 나머지는 따로 둔다 — 저장은 wide = { farm: { day, t: 나머지 칸 }, house: { w, f, items: 나머지 가구 } }. 앞 판은 wide 를 모르는 칸으로 그대로 나른다.
// 게임 안에서는 한 밭 · 한 집이다 — 열 때 joinSave(fixSave(…)), 쓸 때 splitSave(…). wide 바로 아래의 모르는 칸은 지키지만 farm · house 는 붙이고 나눌 때마다
// 새로 지으므로 그 안의 모르는 칸은 남지 않는다 — 칸을 더할 때는 wide 바로 아래에 새 칸으로 둔다
const isObj = (o) => !!o && typeof o === 'object' && !Array.isArray(o);
const stageIn = (z, list) => (Number.isInteger(z) && z > 0 && z < list.length ? z : 0);

// ---- 밭 -------------------------------------------------------------------
// 단계마다 밭 칸 번호를 옛 12×7 과 그 밖으로 가른 것 — 둘 다 줄 차례(y, x)
const PARTS = FARM_STAGES.map(({ field: { w, h } }) => {
  const old = [], rest = [];
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) (x < FW && y < FH ? old : rest).push(y * w + x);
  return { n: w * h, old, rest };
});
// 단계 z 의 밭 → [옛 84칸, 나머지]
export const splitField = (t, z) => [PARTS[z].old.map((i) => t[i]), PARTS[z].rest.map((i) => t[i])];
// 거꾸로 — 나머지의 칸 수가 단계와 다르면 나머지는 모두 빈 땅(0)
export function joinField(old, rest, z) {
  const P = PARTS[z], t = new Array(P.n).fill(0);
  P.old.forEach((i, k) => (t[i] = old[k]));
  if (Array.isArray(rest) && rest.length === P.rest.length) P.rest.forEach((i, k) => (t[i] = rest[k]));
  return t;
}
// 밭을 넓힌다 — 심은 것이 제 칸(x, y)에 남는다
export function widenField(t, from, to) {
  const a = FARM_STAGES[from].field, b = FARM_STAGES[to].field, out = new Array(b.w * b.h).fill(0);
  for (let y = 0; y < a.h; y++) for (let x = 0; x < a.w; x++) out[y * b.w + x] = t[y * a.w + x];
  return out;
}
// 칸 수 n 이 말하는 넓힌 단계(size 는 한 밭인가 나머지인가) — 어느 단계의 것도 아니면 0
const stageBy = (size, n) => Math.max(0, PARTS.findIndex((P, z) => z > 0 && size(P) === n));
// 아직 안 나눈 넓힌 밭 → { z, old 옛 84칸, rest 나머지 }. 이미 나눈 84칸이거나 틀린 칸 수 · 목록이 아니면 null. 적힌 단계와 칸 수가 어긋나면(한쪽만 넓힘) 큰 단계로 맞춰
// 심은 것이 제 칸에 남는다
function cutField(t, z) {
  const from = Array.isArray(t) ? stageBy((P) => P.n, t.length) : 0; if (!from) return null;
  const to = Math.max(from, stageIn(z, PARTS)), [old, rest] = splitField(from < to ? widenField(t, from, to) : t, to);
  return { z: to, old, rest };
}

// ---- 집 -------------------------------------------------------------------
// 붙인 집 → [앞 판이 아는 집(가까운 옛 벽지 · 바닥 번호 + 단계 0 방에 차례대로 서는 옛 가구), 나머지 { 진짜 벽지 · 바닥, 남은 가구 }]. 나머지가 없으면 null
export function splitHouse(h) {
  const items = settleItems(h.items.filter((it) => FURN_BY[it.t].i < FURN.length)), stand = new Set(items), rest = h.items.filter((it) => !stand.has(it));
  const old = { w: WALLS_ALL[h.w].old, f: FLOORS_ALL[h.f].old, items };
  return [old, rest.length || h.w >= WALLS.length || h.f >= FLOORS.length ? { w: h.w, f: h.f, items: rest } : null];
}
// 옛 자리의 번호가 나머지 자리 번호의 가까운 옛 번호 그대로면 나머지 자리를 쓴다. 다르면 앞 판에서 바꾼 것이니 옛 자리를 쓴다
// (앞 판에서 마침 그 가까운 번호로 바꾼 것은 가리지 못한다 — 나머지 자리 것이 그대로 보인다)
const pick = (list, old, n) => (list[n] && list[n].old === old ? n : old);
// 단계 z 의 집 하나로 — 겹치면 옛 자리의 가구가 먼저고, 못 서거나 한도를 넘은 것은 drop 으로
export function joinHouse(old, rest, z, drop) {
  if (!rest) return { w: old.w, f: old.f, items: settleItems(old.items, drop, z) };
  return { w: pick(WALLS_ALL, old.w, rest.w), f: pick(FLOORS_ALL, old.f, rest.f), items: settleItems([...old.items, ...rest.items], drop, z) };
}

// ---- 저장 -----------------------------------------------------------------
const num = (n, len) => (Number.isInteger(n) && n >= 0 && n < len ? n : 0);
// 뒤 판이 wide 에 더한 칸 — 그대로 나른다(__proto__ 는 물건 뿌리를 바꾸므로 뺀다)
const others = (o) => Object.fromEntries(Object.entries(o).filter(([k]) => k !== 'farm' && k !== 'house' && k !== '__proto__'));
// 모르는 가구 id — 가구를 늘린 뒤 판 탭에서 산 것이라 버리지 않고 창고에 지킨다. 물건 뿌리의 이름(__proto__ · constructor 등)은 뺀다
export const laterFurn = (t) => typeof t === 'string' && /^[A-Za-z0-9_-]{1,32}$/.test(t) && !(t in FURN_BY);
// 저장된 가구 목록을 하나씩 — 아는 가구이고 자리 · 방향의 꼴이 맞는 것만 남긴다(방 안인지 · 겹치는지는 안 봄). 모르는 가구와 자리나 방향이 깨진 가구는
// back(id) 로 돌려준다
export function readItems(list, back) {
  const out = [];
  for (const it of list) {
    if (!isObj(it) || typeof it.t !== 'string') continue;
    const known = Object.prototype.hasOwnProperty.call(FURN_BY, it.t);
    if (known && Number.isInteger(it.x) && Number.isInteger(it.y) && (it.r === 0 || it.r === 1)) out.push({ t: it.t, x: it.x, y: it.y, r: it.r });
    else if (back && (known || laterFurn(it.t))) back(it.t);
  }
  return out;
}
const fixTile = (v) => (Number.isInteger(v) && v >= 0 && v < 128 && decFarm(encFarm([v]), 1) ? v : 0);
// 저장된 판(v2)을 다시 맞추기 앞에 밭을 나눈 꼴로 놓는다 — 나누지 않고 적힌 넓힌 밭은 나누고, 단계 값이 깨졌으면 나머지 칸 수가 말하는 단계로 고친다(맞는 단계는
// 나머지 칸 수가 달라도 그대로). 고칠 것이 없으면 받은 물건 그대로다. 집은 옛 자리의 글로만 읽으므로(rules/save.js) 여기서 안 본다
export function mendField(save) {
  const f = isObj(save.farm) ? save.farm : {}, w = isObj(save.wide) ? save.wide : {}, ok = Number.isInteger(f.z) && f.z >= 0 && f.z < PARTS.length;
  const z = ok ? f.z : stageBy((P) => P.rest.length, isObj(w.farm) && Array.isArray(w.farm.t) ? w.farm.t.length : 0);
  const cut = cutField(f.t, z);
  if (cut) return { ...save, farm: { ...f, z: cut.z, t: cut.old }, wide: { ...w, farm: { day: f.day, t: cut.rest } } };
  return ok || !z ? save : { ...save, farm: { ...f, z } };
}
// 저장된 wide 를 하나씩 다시 맞춘다(z 는 밭 단계) — 나머지 칸 수가 단계와 다르면 밭 몫을 버리고, 틀린 칸은 그 칸만 빈 땅, 앞날이면 오늘, 표 밖 벽지 · 바닥은 0,
// 모르는 가구와 자리가 깨진 가구는 back(id) 로 돌려준다(readItems). 방 안인지 · 겹치는지는 붙일 때(joinHouse) 본다. 남는 것이 없으면 null
export function fixWide(o, z, today, back) {
  if (!isObj(o)) return null;
  const out = others(o), f = o.farm, h = o.house;
  if (z > 0 && isObj(f) && Array.isArray(f.t) && f.t.length === PARTS[z].rest.length) {
    out.farm = { day: Number.isFinite(f.day) && f.day >= 0 ? Math.min(Math.floor(f.day), today) : today, t: Array.from(f.t, fixTile) };
  }
  if (isObj(h)) {
    const w = num(h.w, WALLS_ALL.length), fl = num(h.f, FLOORS_ALL.length), items = readItems(Array.isArray(h.items) ? h.items : [], back);
    if (items.length || w >= WALLS.length || fl >= FLOORS.length) out.house = { w, f: fl, items };
  }
  return Object.keys(out).length ? out : null;
}
// 밭 따라잡기는 이레까지다(하루 넘김과 같은 수)
const CATCH_UP = 7;
// 두 몫의 날이 다르면(앞 판에서 지낸 동안 옛 84칸만 자란다) 이른 쪽을 늦은 쪽의 날까지 자라게 해 한 밭으로 붙인다. 거기서 오늘까지는 하루 넘김이 이어 세고,
// 둘을 더해도 이레를 넘지 않는다
function joinFarm(f, rest, today) {
  if (f.z === 0 || f.t.length !== FN) return Object.assign({}, f, { t: [...f.t] }); // 단계 0 이거나 이미 붙인 밭
  const a = Math.min(f.day, today), b = rest ? rest.day : a, top = Math.max(a, b);
  const upTo = (t, day) => {
    const c = [...t], n = Math.min(CATCH_UP, today - day) - Math.min(CATCH_UP, today - top);
    for (let k = 0; k < n; k++) growDay(c, weatherOf(day + k) === 'rain');
    return c;
  };
  return Object.assign({}, f, { day: top, t: joinField(upTo(f.t, a), rest && upTo(rest.t, b), f.z) });
}
// 저장된 판(fixSave 가 낸 것) → 게임이 쓰는 한 밭 · 한 집. 받은 것은 고치지 않는다. 못 선 가구는 창고로 가고, wide 에는 모르는 칸만 남는다
export function joinSave(save, today) {
  if (!isObj(save) || !isObj(save.farm) || !isObj(save.house)) return save;
  const inv = Object.assign({}, save.inv), add = (id) => (inv[id] = (inv[id] || 0) + 1);
  const wide = fixWide(save.wide, save.farm.z, today, add) || {}, left = others(wide);
  const out = Object.assign({}, save, { inv, farm: joinFarm(save.farm, wide.farm, today) });
  out.house = Object.assign({}, save.house, joinHouse(save.house, wide.house, save.house.z, (it) => add(it.t)));
  if (Object.keys(left).length) out.wide = left; else delete out.wide;
  return out;
}
// 게임의 판 → 저장할 판. 나눌 것이 없으면(단계 0 · 옛 벽지 · 옛 가구) 받은 물건 그대로라 저장 글이 한 글자도 안 바뀐다. 이미 나눈 판도 더 나눌 것이 없어
// 그대로다. 옛 자리 farm.t 에 84칸보다 넓은 밭은 적지 않는다
export function splitSave(save) {
  if (!isObj(save) || !isObj(save.farm) || !isObj(save.house)) return save;
  const { farm, house } = save, wide = {}, out = Object.assign({}, save);
  const cut = cutField(farm.t, farm.z);
  if (cut) { out.farm = Object.assign({}, farm, { z: cut.z, t: cut.old }); wide.farm = { day: farm.day, t: cut.rest }; }
  const [old, rest] = splitHouse(house);
  if (rest) { out.house = Object.assign({}, house, old); wide.house = rest; }
  if (!wide.farm && !wide.house) return save;
  out.wide = Object.assign({}, save.wide, wide);
  return out;
}

// ---- 이웃에게 보내는 칸 ------------------------------------------------------
// 붙인 판 → 밭 칸 { fa 옛 84칸, fz 단계, fx 나머지 칸 } · 집 칸 { ho 앞 판이 아는 집, hz 단계, hx 진짜 벽지 · 바닥 + 나머지 가구 }. 나눌 것이 없으면 새 칸이 없다
export function sendFarm(save) {
  const { z, t } = save.farm; if (!z) return { fa: encFarm(t) };
  const [old, rest] = splitField(t, z);
  return { fa: encFarm(old), fz: z, fx: encFarm(rest) };
}
export function sendHouse(save) {
  const [old, rest] = splitHouse(save.house), out = { ho: encHouse(old) };
  if (save.house.z) out.hz = save.house.z;
  if (rest) out.hx = encHouse(rest);
  return out;
}
// 받은 칸 → 한 밭 · 한 집. 옛 칸(fa · ho)이 틀리면 null 이고, 새 칸은 틀린 그것만 없던 것으로 친다
export function readFarm(p) {
  const old = decFarm(p.fa); if (!old) return null;
  const z = stageIn(p.fz, FARM_STAGES);
  return { z, t: joinField(old, decFarm(p.fx, PARTS[z].rest.length), z) };
}
export function readHouse(p) {
  const old = decHouse(p.ho); if (!old) return null;
  const z = stageIn(p.hz, HOUSE_STAGES);
  return Object.assign({ z }, joinHouse(old, decRest(p.hx), z));
}
// hx — 모르는 번호 · 글자는 그 하나만 버린다(벽지 · 바닥은 옛 칸의 것). 네 글자로 안 끊기면 통째로 없던 것으로. 가장 넓은 집의 한도까지만 읽는다
function decRest(s) {
  if (typeof s !== 'string' || s.length < 2 || (s.length - 2) % 4) return null;
  const at = (k) => B64.indexOf(s[k]), items = [], end = Math.min(s.length, 2 + 4 * HOUSE_STAGES[HOUSE_STAGES.length - 1].max);
  for (let k = 2; k < end; k += 4) {
    const t = at(k), x = at(k + 1), y = at(k + 2), r = at(k + 3);
    if (t >= 0 && t < FURN_ALL.length && x >= 0 && y >= 0 && (r === 0 || r === 1)) items.push({ t: FURN_ALL[t].id, x, y, r });
  }
  return { w: at(0), f: at(1), items };
}
