// Purpose: 저장 규칙 — 저장 열쇠 꼴(v2 · 옮길 때만 읽는 v1) · 처음 열 때 고를 판 · gen 읽기 · 다음 gen · 쓰기 · 불러오기 판정 · 64KB 상한 · 기본 판 · 저장된 판을 하나씩 다시 맞추기(넓힌 몫 · 가축 · 반려동물은 제 규칙을 부름)(순수 — DOM · 캔버스 · 다리 0).
import { dayNow } from '../base.js';
import { validLook, randomLook } from './look.js';
import { FN, encFarm, decFarm, defaultFarm } from './farm.js';
import { FLOORS, WALLS, FURN_ALL, FURN_BY, settleItems, defaultHouse } from './house.js';
import { fixWide } from './wide.js';
import { fixHerd } from './herd.js';
import { fixPet } from './pet.js';
import { fixBlocked } from './dm.js';

// 저장은 사람마다 열쇠 하나(v2). 옛 판(12-14 · F0) 게임은 v1 열쇠를 쓴다 — 옛 fixSave 는 v 가 1 이 아니면 기본 판으로 덮으니 v1 열쇠에는
// 쓰지도 지우지도 않고, 처음 열 때 v2 가 없거나 못 읽으면 한 번 읽어 옮기기만 한다(openSave)
export const SAVE_PREFIX = 'tbm.save.v2:';
export const OLD_PREFIX = 'tbm.save.v1:';
export const SAVE_KEY_RE = /^[A-Za-z0-9_-]{8,64}$/;
// 이 판이 아는 칸 차례 — 쓸 때마다 이 수를 적는다(뒤 판이 「낮은 판 탭이 마지막으로 썼다」 를 알게)
export const SAVE_REV = 2;
// 한 사람 저장 상한(바이트) — localStorage 를 업무 앱과 같은 출처로 나눠 쓴다. 브라우저가 세는 꼴(UTF-16 글자 × 2)로 잰다
export const SAVE_MAX = 65536;
// 판이 아는 맨 위 칸 — 이 밖의 칸은 v2 판에서 그대로 옮겨 적는다(뒤 판 탭이 더한 칸을 낮은 판 탭이 지우지 않게). gen 은 쓸 때 새로 붙인다
const KNOWN = new Set(['v', 'rev', 'gen', 'look', 'wear', 'own', 'coins', 'seeds', 'crops', 'inv', 'tiles', 'house', 'farm', 'blk', 'off', 'win', 'gs', 'wide', 'herd', 'pet']);

function defaultSave() {
  return { v: 2, rev: SAVE_REV, look: randomLook(), wear: '', own: [], coins: 150, seeds: [5, 3, 2], crops: [0, 0, 0], inv: { chair: 1, teddy: 1 }, tiles: {},
    house: Object.assign({ z: 0 }, defaultHouse()), farm: Object.assign({ z: 0 }, defaultFarm(), { deco: {} }), blk: [], off: {}, win: {}, gs: {} };
}
const isObj = (o) => !!o && typeof o === 'object' && !Array.isArray(o);
// 뒤 단계 칸(이 판은 쓰지 않음) — 꼴만 보고, 맞으면 그대로 두고 없거나 틀리면 기본값(뒤 판이 쓴 값을 이 판이 지우지 않게). 받지 않기 off 도 꼴만 본다 —
// dm 이 참일 때만 1:1 을 받지 않고, 놀이 칸(play)은 그대로 둔다. 막은 아이디 blk 는 하나씩 다시 맞춘다(fixBlocked).
// 막은 사람들의 열쇠 blkBy 는 1:1 이음(feats/dm.js)이 쓰고 읽을 때 본다 — 여기서는 모르는 칸과 같이 옮긴다.
// 넓힌 밭 · 집의 나머지 wide · 가축 herd · 반려동물 pet 은 있을 때만 싣는다(꼴이 깨졌으면 칸째 없음). fixSave 는 나눠 쓴 꼴을 그대로 내고,
// 한 밭 · 한 집으로 붙이고 나누는 것은 부르는 쪽이 한다(rules/wide.js 의 joinSave · splitSave)
const objOr = (o) => (isObj(o) ? o : {});
const listOr = (o) => (Array.isArray(o) ? o : []);
const textOr = (o) => (typeof o === 'string' ? o : '');
const stageOr = (z) => (Number.isInteger(z) && z >= 0 && z <= 2 ? z : 0);
// 모르는 가구 id — 가구를 늘린 뒤 판 탭에서 산 것이라 v2 판에서는 버리지 않고 창고에 지킨다. 물건 뿌리의 이름(__proto__ · constructor 등)은 뺀다
const laterFurn = (t) => typeof t === 'string' && /^[A-Za-z0-9_-]{1,32}$/.test(t) && !(t in FURN_BY);
// 저장된 것을 믿지 않고 하나씩 다시 맞춘다. v2 는 그대로, v1(옮길 때)은 v1 칸만 읽어 v2 꼴로 — 뒤 단계 칸은 기본값, 모르는 칸 · 가구 · gen 은 옮기지 않는다
export function fixSave(s) {
  const d = defaultSave(), v = isObj(s) ? s.v : 0; if (v !== 1 && v !== 2) return d;
  const later = v === 2 ? s : {}, h = objOr(later.house), f = objOr(later.farm);
  const num = (n, def) => (Number.isFinite(n) && n >= 0 ? Math.floor(n) : def);
  const out = { v: 2, rev: SAVE_REV, look: validLook(s.look) ? s.look : d.look, wear: textOr(later.wear), own: listOr(later.own), coins: num(s.coins, d.coins) };
  out.seeds = [0, 1, 2].map((i) => num(s.seeds && s.seeds[i], d.seeds[i]));
  out.crops = [0, 1, 2].map((i) => num(s.crops && s.crops[i], 0));
  out.inv = {}; if (s.inv && typeof s.inv === 'object') for (const fu of FURN_ALL) { const n = num(s.inv[fu.id], 0); if (n) out.inv[fu.id] = n; }
  if (v === 2 && isObj(s.inv)) for (const id of Object.keys(s.inv)) if (laterFurn(id) && Number.isSafeInteger(s.inv[id]) && s.inv[id] > 0) out.inv[id] = s.inv[id];
  out.tiles = objOr(later.tiles);
  out.house = Object.assign({ z: stageOr(h.z) }, fixHouse(s.house, out.inv, v === 2) || defaultHouse());
  const ft = s.farm && Array.isArray(s.farm.t) && decFarm(encFarmSafe(s.farm.t));
  out.farm = Object.assign({ z: stageOr(f.z) }, ft ? { day: Math.min(num(s.farm.day, dayNow()), dayNow()), t: ft } : defaultFarm(), { deco: objOr(f.deco) });
  out.blk = fixBlocked(later.blk); out.off = objOr(later.off); out.win = objOr(later.win); out.gs = objOr(later.gs);
  const back = (id) => { out.inv[id] = (out.inv[id] || 0) + 1; };
  const wide = isObj(later.wide) ? fixWide(later.wide, out.farm.z, dayNow(), back) : null; if (wide) out.wide = wide;
  if (isObj(later.herd)) out.herd = fixHerd(later.herd, dayNow());
  if (isObj(later.pet)) out.pet = fixPet(later.pet, out.own);
  // __proto__ 는 옮겨 적으면 물건 뿌리를 바꾸므로 뺀다
  if (v === 2) for (const k of Object.keys(s)) if (!KNOWN.has(k) && k !== '__proto__') out[k] = s[k];
  return out;
}
// 내 저장의 집: 가구는 하나씩 — 규칙에 안 맞거나 개수를 넘는 것은 창고로 돌려준다. 벽지 · 바닥 번호가 틀리면 v1 은 기본 집, v2(keep)는 그 칸만 0 이고
// 놓인 모르는 가구도 창고로 센다 — 벽지 · 가구를 늘린 뒤 판 탭에서 꾸민 집을 이 판 탭이 지우지 않게
function fixHouse(h, inv, keep) {
  if (!h || typeof h !== 'object' || !Array.isArray(h.items)) return null;
  const num = (n, list) => (Number.isInteger(n) && n >= 0 && n < list.length ? n : keep ? 0 : -1), w = num(h.w, WALLS), f = num(h.f, FLOORS);
  if (w < 0 || f < 0) return null;
  if (keep) for (const it of h.items) if (isObj(it) && laterFurn(it.t)) inv[it.t] = (inv[it.t] || 0) + 1;
  const ok = (it) => it && typeof it === 'object' && Object.prototype.hasOwnProperty.call(FURN_BY, it.t) && Number.isInteger(it.x) && Number.isInteger(it.y) && (it.r === 0 || it.r === 1);
  const list = h.items.filter(ok).map((it) => ({ t: it.t, x: it.x, y: it.y, r: it.r }));
  const items = settleItems(list, (it) => (inv[it.t] = (inv[it.t] || 0) + 1));
  return { w, f, items };
}
function encFarmSafe(t) { try { return t.length === FN && t.every((v) => Number.isInteger(v) && v >= 0 && v < 128) ? encFarm(t) : ''; } catch { return ''; } }
// 저장소 글 하나를 판으로 — 없거나 못 읽거나(JSON 아님 · 물건 아님) v 가 다르면 null
export function parseSave(text, v) {
  if (typeof text !== 'string') return null;
  try { const r = JSON.parse(text); return isObj(r) && r.v === v ? r : null; } catch { return null; }
}
// 처음 열 때 고를 판 — get(열쇠) 는 저장소 글(없으면 null). v2 를 읽고, 없거나 못 읽을 때만 v1 을 읽어 옮긴다(v1 은 읽기만).
// from: 'v2' · 'v1'(옮김 — 그 창이 v2 에 한 번 쓴다) · 'none'(새 사람). gen 은 v2 에서 읽은 것이라 옮긴 판은 0 — 첫 쓰기에서 시계 ms 로 센다(nextGen)
export function openSave(get, key) {
  const r2 = parseSave(get(SAVE_PREFIX + key), 2); if (r2) return { from: 'v2', save: fixSave(r2), gen: genOf(r2) };
  const r1 = parseSave(get(OLD_PREFIX + key), 1); if (r1) return { from: 'v1', save: fixSave(r1), gen: 0 };
  return { from: 'none', save: fixSave(null), gen: 0 };
}
export const saveBytes = (text) => text.length * 2;
// 쓸 글 — 판에 gen 을 붙인다. 64KB(SAVE_MAX)를 넘으면 null — 쓰지 않고 알린다
export function saveText(save, gen) { const t = JSON.stringify(Object.assign({}, save, { gen })); return saveBytes(t) <= SAVE_MAX ? t : null; }
// 같은 사람의 창 둘은 한 열쇠를 함께 쓴다 — 쓸 때마다 gen 을 늘려, 쓰기 전에 저장된 gen 이 쥔 것보다 크면 그사이 다른 창이 쓴 것으로 본다.
// 없거나 틀리면(안전 정수 밖 포함 · v2 가 아님) 0.
export const genOf = (r) => (isObj(r) && r.v === 2 && Number.isSafeInteger(r.gen) && r.gen >= 0 ? r.gen : 0);
// 다음에 쓸 gen — 쥔 gen 이 있으면 하나 늘린다. 0(처음 · 옮긴 판 · gen 없는 판을 읽음)이면 시계 ms 에서 다시 센다 — 0 부터 세면 앞 gen 을 쥔
// 낡은 창이 더 새 판을 덮는다. 같은 브라우저의 창끼리는 시계가 같고, 2초 저장으로 하나씩 느는 수는 시계보다 한참 느리다
export const nextGen = (gen, now) => (gen > 0 ? gen + 1 : Number.isFinite(now) ? Math.max(1, Math.floor(now)) : 1);
// 쓰기 판정 — 'stay' 밀린 창(다른 창에서 들어옴)은 쓰지 않는다 · 'take' 저장된 판이 더 새것이면 덮지 않고 불러온다 · 'write'
export function saveStep(moved, storedGen, myGen) { return moved ? 'stay' : storedGen > myGen ? 'take' : 'write'; }
// 불러오기 판정(storage 사건 · 다시 보일 때) — 손대지 않은 창, 또는 밀린 창은 손댄 채여도(어차피 쓰지 않는다) 더 새 판을 불러온다
export function pullStep(moved, dirty, storedGen, myGen) { return (!dirty || moved) && storedGen > myGen; }
