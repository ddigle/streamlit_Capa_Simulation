// Purpose: 텃밭마을 게임의 바탕 — 작은 도구 · 난수 · B64 · 색 밝기 · 게임 하루 시계와 날씨 · 실제 날 · 부모 다리 부르기 · 허브 한도 값을 둔다.

// ---- 바탕: 상수 · 작은 도구 -----------------------------------------------
export const $ = (s, r = document) => r.querySelector(s);
export const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
export function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
export const rand = mulberry32((Date.now() ^ (Math.random() * 1e9)) | 0);
export const ri = (n) => Math.floor(rand() * n);
export const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
// 글꼴은 바깥에서 받지 않는다 — 앱 글꼴 줄과 같은 시스템 글꼴
export const FONT = "'Noto Sans KR', 'Malgun Gothic', 'Apple SD Gothic Neo', system-ui, sans-serif";
export function hexRGB(c) { const n = parseInt(c.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
export function shade(col, f) {
  const k = (v) => clamp(Math.round(f > 0 ? v + (255 - v) * f : v * (1 + f)), 0, 255);
  return '#' + hexRGB(col).map((v) => k(v).toString(16).padStart(2, '0')).join('');
}

// 하루 · 날씨 — 모든 사람이 같은 시계를 본다(하루 = 실제 5분, 06:00 ~ 02:00).
const DAY_MS = 5 * 60 * 1000;
const EPOCH = Date.UTC(2026, 0, 1);
// 그 시계의 지금 — 서버 시각이 있으면 그것이라 PC 시계를 돌려도 밭 · 가축이 안 자란다. 서버의 답을 받을 때마다 조금 앞뒤로 다시 맞으니, 1분 안쪽으로 뒤면 앞 값에
// 머문다(하루의 경계에서 흔들려 같은 날이 두 번 자라지 않게). 더 뒤면 그 값을 따른다 — 앞서 있던 PC 시계로 세다 서버 시각이 와도 시계가 서 있지 않는다
let lastMs = 0;
export function nowMs() { const ms = wallMs(); if (!(ms < lastMs && lastMs - ms < 60e3)) lastMs = ms; return lastMs; }
export const dayNow = () => Math.floor((nowMs() - EPOCH) / DAY_MS);
const dayFrac = () => ((nowMs() - EPOCH) % DAY_MS) / DAY_MS;
export const gameHour = () => 6 + dayFrac() * 20;
export function clockText() {
  const h = gameHour(); const hh = Math.floor(h) % 24; const mm = Math.floor((h % 1) * 6) * 10;
  return String(hh).padStart(2, '0') + ':' + String(mm).padStart(2, '0');
}
export function weatherOf(day) { const r = mulberry32(day * 9973 + 17)(); return r < 0.25 ? 'rain' : r < 0.5 ? 'cloud' : 'sun'; }
export const WEATHER_KO = { sun: '맑음', cloud: '흐림', rain: '비' };
export function darknessAt(h) {
  if (h < 17) return 0;
  if (h < 19) return ((h - 17) / 2) * 0.35;
  if (h < 21) return 0.35 + ((h - 19) / 2) * 0.4;
  return 0.75;
}
export const dayLabel = (d) => (((d % 28) + 28) % 28) + 1;
// 실제 날 — 한국 0시에 바뀌는 정수(UTC 밀리초에 9시간을 더해 하루로 나눈 몫). 하루에 한 번 · 하루 몇 원까지를 재는 곳은 모두 today() 하나를 본다.
// 서버 시각을 읽는 함수를 입구가 저장을 읽기 앞에 한 번 꽂고(holdClock) 부를 때마다 읽는다. 안 꽂혔거나 시각이 없으면(브라우저 저장 서버 · 옛 바깥 틀) PC 시계다
let serverMs = null;
export const realDay = (ms) => Math.floor((ms + 9 * 3600e3) / 864e5);
export function holdClock(read) { serverMs = typeof read === 'function' ? read : null; }
function wallMs() { const ms = serverMs ? bridgeCall(serverMs, null) : null; return Number.isFinite(ms) ? ms : Date.now(); }
export function today() { return realDay(wallMs()); }
// 부모 쪽이 던져도 게임은 돈다
export function bridgeCall(fn, fallback) { try { return fn(); } catch { return fallback; } }
// 허브 한도: 합친 상태 4096 바이트 · 보내기 초당 12 아래(100ms 간격) · 새 말은 통 셋에 0.7초마다 하나 · 말 한 줄 80자
export const PRES_MAX = 4096, SEND_GAP = 100, SAY_TOKENS = 3, SAY_REFILL = 700, SAY_MAX = 80, NAME_MAX = 12, MAIL_SLOTS = 16;
