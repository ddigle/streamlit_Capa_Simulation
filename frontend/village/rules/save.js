// Purpose: 저장 규칙 — 저장 열쇠 꼴 · gen 읽기 · 다음 gen · 쓰기 · 불러오기 판정 · 기본 판 · 저장된 판을 하나씩 다시 맞추기(순수 — DOM · 캔버스 · 다리 0).
import { dayNow } from '../base.js';
import { validLook, randomLook } from './look.js';
import { FN, encFarm, decFarm, defaultFarm } from './farm.js';
import { FLOORS, WALLS, FURN, FURN_BY, settleItems, defaultHouse } from './house.js';

function defaultSave() {
  return { v: 1, look: randomLook(), coins: 150, seeds: [5, 3, 2], crops: [0, 0, 0], inv: { chair: 1, teddy: 1 }, house: defaultHouse(), farm: defaultFarm() };
}
// 저장된 것을 믿지 않고 하나씩 다시 맞춘다.
export function fixSave(s) {
  const d = defaultSave(); if (!s || typeof s !== 'object' || s.v !== 1) return d;
  const num = (v, def) => (Number.isFinite(v) && v >= 0 ? Math.floor(v) : def);
  const out = { v: 1, look: validLook(s.look) ? s.look : d.look, coins: num(s.coins, d.coins) };
  out.seeds = [0, 1, 2].map((i) => num(s.seeds && s.seeds[i], d.seeds[i]));
  out.crops = [0, 1, 2].map((i) => num(s.crops && s.crops[i], 0));
  out.inv = {}; if (s.inv && typeof s.inv === 'object') for (const f of FURN) { const n = num(s.inv[f.id], 0); if (n) out.inv[f.id] = n; }
  out.house = fixHouse(s.house, out.inv) || d.house;
  const ft = s.farm && Array.isArray(s.farm.t) && decFarm(encFarmSafe(s.farm.t));
  out.farm = ft ? { day: Math.min(num(s.farm.day, dayNow()), dayNow()), t: ft } : d.farm;
  return out;
}
// 내 저장의 집: 벽지 · 바닥이 틀리면 기본 집, 가구는 하나씩 — 규칙에 안 맞거나 개수를 넘는 것은 창고로 돌려준다
function fixHouse(h, inv) {
  if (!h || typeof h !== 'object' || !Array.isArray(h.items)) return null;
  if (!Number.isInteger(h.w) || h.w < 0 || h.w >= WALLS.length || !Number.isInteger(h.f) || h.f < 0 || h.f >= FLOORS.length) return null;
  const ok = (it) => it && typeof it === 'object' && Object.prototype.hasOwnProperty.call(FURN_BY, it.t) && Number.isInteger(it.x) && Number.isInteger(it.y) && (it.r === 0 || it.r === 1);
  const list = h.items.filter(ok).map((it) => ({ t: it.t, x: it.x, y: it.y, r: it.r }));
  const items = settleItems(list, (it) => (inv[it.t] = (inv[it.t] || 0) + 1));
  return { w: h.w, f: h.f, items };
}
function encFarmSafe(t) { try { return t.length === FN && t.every((v) => Number.isInteger(v) && v >= 0 && v < 128) ? encFarm(t) : ''; } catch { return ''; } }
export const SAVE_PREFIX = 'tbm.save.v1:';
export const SAVE_KEY_RE = /^[A-Za-z0-9_-]{8,64}$/;
// 같은 사람의 창 둘은 한 열쇠를 함께 쓴다 — 쓸 때마다 gen 을 늘려, 쓰기 전에 저장된 gen 이 쥔 것보다 크면 그사이 다른 창이 쓴 것으로 본다.
// 옛 판 게임은 gen 을 모르는 칸이라 지우고 쓴다 — 없거나 틀리면(안전 정수 밖 포함) 0.
export const genOf = (r) => (r && typeof r === 'object' && r.v === 1 && Number.isSafeInteger(r.gen) && r.gen >= 0 ? r.gen : 0);
// 다음에 쓸 gen — 쥔 gen 이 있으면 하나 늘린다. 0(처음 · 옛 판 탭이 지운 판을 읽음)이면 시계 ms 에서 다시 센다 — 0 부터 세면 앞 gen 을 쥔
// 낡은 창이 더 새 판을 덮는다. 같은 브라우저의 창끼리는 시계가 같고, 2초 저장으로 하나씩 느는 수는 시계보다 한참 느리다
export const nextGen = (gen, now) => (gen > 0 ? gen + 1 : Number.isFinite(now) ? Math.max(1, Math.floor(now)) : 1);
// 쓰기 판정 — 'stay' 밀린 창(다른 창에서 들어옴)은 쓰지 않는다 · 'take' 저장된 판이 더 새것이면 덮지 않고 불러온다 · 'write'
export function saveStep(moved, storedGen, myGen) { return moved ? 'stay' : storedGen > myGen ? 'take' : 'write'; }
// 불러오기 판정(storage 사건 · 다시 보일 때) — 손대지 않은 창, 또는 밀린 창은 손댄 채여도(어차피 쓰지 않는다) 더 새 판을 불러온다
export function pullStep(moved, dirty, storedGen, myGen) { return (!dirty || moved) && storedGen > myGen; }
