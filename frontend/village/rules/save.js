// Purpose: 저장 규칙 — 저장 열쇠 꼴 · gen 읽기 · 기본 판 · 저장된 판을 하나씩 다시 맞추기(순수 — DOM · 캔버스 · 다리 0).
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
export const genOf = (r) => (r && typeof r === 'object' && r.v === 1 && Number.isInteger(r.gen) && r.gen >= 0 ? r.gen : 0);
