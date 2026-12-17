// Purpose: 밭 규칙 — 단계마다 밭 자리 · 작물 표 · 칸 비트 · 밭 부호 · 하루 자라기 · 기본 밭(순수 — DOM · 캔버스 · 다리 0).
import { B64, dayNow } from '../base.js';
import { FARM_STAGES } from './stages.js';

// 단계 z 의 밭 자리(장면 안 칸 사각형). FIELD · FW · FH · FN 은 단계 0 — 넓히기를 모르는 판이 아는 밭이다
export const fieldOf = (z) => FARM_STAGES[z].field;
export const FIELD = fieldOf(0);
export const CROPS = [
  { n: '무', days: 3, seed: 10, sell: 35 },
  { n: '딸기', days: 4, seed: 20, sell: 60, regrow: 3 },
  { n: '해바라기', days: 5, seed: 30, sell: 110 },
];
export const FW = FIELD.w, FH = FIELD.h, FN = FW * FH;
// 밭 한 칸 = 정수 하나: 1칸째 비트 갈림, 2칸째 물, 3 ~ 4칸째 작물(0 없음), 5 ~ 7칸째 자란 단계
export const tTill = (v) => v & 1, tWet = (v) => (v >> 1) & 1, tCrop = (v) => ((v >> 2) & 3) - 1, tStage = (v) => (v >> 4) & 7;
export const mkTile = (till, wet, crop, stage) => (till ? 1 : 0) | (wet ? 2 : 0) | ((crop + 1) << 2) | (stage << 4);
export const ripe = (v) => tCrop(v) >= 0 && tStage(v) >= CROPS[tCrop(v)].days;
export function encFarm(t) { let s = ''; for (const v of t) s += B64[v >> 6] + B64[v & 63]; return s; }
// 받은 밭 부호 n 칸 — 길이 · 글자 · 값이 하나라도 틀리면 통째로 버린다
export function decFarm(s, n = FN) {
  if (typeof s !== 'string' || s.length !== n * 2) return null;
  const out = new Array(n);
  for (let i = 0; i < n; i++) {
    const a = B64.indexOf(s[i * 2]), b = B64.indexOf(s[i * 2 + 1]); if (a < 0 || b < 0) return null;
    const v = a * 64 + b; if (v > 127) return null;
    const c = tCrop(v); if (c >= 0 && tStage(v) > CROPS[c].days) return null;
    out[i] = v;
  }
  return out;
}
export function growDay(t, rainy) {
  let n = 0;
  for (let i = 0; i < t.length; i++) {
    const v = t[i]; if (!tTill(v)) continue; const c = tCrop(v);
    if (c >= 0 && (tWet(v) || rainy) && tStage(v) < CROPS[c].days) { t[i] = mkTile(1, 0, c, tStage(v) + 1); n++; }
    else t[i] = v & ~2;
  }
  return n;
}
export function defaultFarm() {
  const t = new Array(FN).fill(0); const put = (x, y, v) => (t[y * FW + x] = v);
  for (let x = 1; x <= 4; x++) put(x, 1, mkTile(1, 0, 0, 3));
  for (let x = 1; x <= 3; x++) put(x, 3, mkTile(1, 1, 1, 2));
  put(4, 3, mkTile(1, 1, 1, 4));
  for (let x = 1; x <= 2; x++) put(x, 5, mkTile(1, 0, 2, 1));
  for (let x = 6; x <= 9; x++) put(x, 1, mkTile(1, 0, -1, 0));
  for (let x = 6; x <= 8; x++) put(x, 3, mkTile(1, 1, -1, 0));
  return { day: dayNow(), t };
}
