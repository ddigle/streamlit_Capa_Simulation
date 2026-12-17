// Purpose: 앉기 규칙 — 자리 표(물건마다 앉는 칸 · 엉덩이 점 · 일어설 칸) · 그네 흔들림 · 자리 찾기 · presence 칸 po · se 짓기와 받은 자세 거름 · 판정 · 바닥 앉기 칸 판정 · 같은 자리 다툼(순수 — DOM · 캔버스 · 다리 0).
import { FURN_BY } from './house.js';
import { SIT } from './look.js';

// 자세 번호 — presence po 와 같다(서 있으면 칸 없음 = 0). 자리(2)에 앉으면 presence se 에 자리 칸 [x, y] 를 싣는다
export const PO = Object.freeze({ STAND: 0, FLOOR: 1, SEAT: 2 });
// 자리 갈래 — 긴 의자 · 분수 가장자리 · 걸상 · 그네 · 의자(집 의자 · 소파). 모두 자리 앉음 그림(SIT[2])을 쓴다
export const SEAT_KINDS = Object.freeze(['bench', 'rim', 'stool', 'swing', 'chair']);
// 방향(0 아래 · 1 위 · 2 왼쪽 · 3 오른쪽)마다 한 칸
const STEP = [[0, 1], [0, -1], [-1, 0], [1, 0]];
// 자리 열쇠는 칸 좌표다
export const seatKey = (x, y) => x + ',' + y;

// 자리 하나 — 칸 (x, y)(막힌 물건 칸), dir 은 앉아서 보는 쪽, (px, py) 는 엉덩이 점(칸 가운데 · 칸 맨 아래 줄에서 hip 만큼 위), stand 는 일어설 칸
// (보는 쪽 앞 칸 — 앞이 막힌 자리는 stand 로 따로 준다), table 은 놀이 탁자 번호(1부터, 탁자 곁 걸상만 — 그 밖은 null)
export function makeSeat(x, y, dir, kind, table = null, stand = null) {
  const [dx, dy] = STEP[dir];
  return Object.freeze({ x, y, dir, kind, px: x * 16 + 8, py: y * 16 + 15 - SIT[PO.SEAT].hip, stand: Object.freeze(stand || [x + dx, y + dy]), table });
}
// 앉은 그림을 놓는 발 점 — 엉덩이 점에서 hip 만큼 아래, 곧 자리 칸 맨 아래 줄이다. 자리 물건(그리는 차례 y 가 칸 맨 아래 줄 위)보다 늦게 그려 앞에 보인다
export const seatFoot = (s) => [s.px, s.py + SIT[PO.SEAT].hip];

// ---- 자리 표: 물건을 놓는 함수가 물건과 함께 넣는다 ----------------------------------
// 긴 의자(가로 w 칸) — 칸마다 한 자리, 앞(아래)을 본다
export function benchSeats(x, y, w = 2) {
  const out = [];
  for (let i = 0; i < w; i++) out.push(makeSeat(x + i, y, 0, 'bench'));
  return out;
}
// 분수 가장자리 — 분수가 막는 사각형(x, y, w, h)의 아래 줄에서 양 끝 한 칸씩(둥글게 올라가는 테)을 뺀 칸마다 한 자리, 앞(아래)을 본다
export function rimSeats(x, y, w, h) {
  const out = [];
  for (let i = 1; i < w - 1; i++) out.push(makeSeat(x + i, y + h - 1, 0, 'rim'));
  return out;
}
// 놀이 탁자(걸상 · 탁자 두 칸 · 걸상, 맨 왼쪽 걸상이 x) — 두 걸상이 탁자를 사이에 두고 마주 본다. 같은 탁자 번호가 맞은편이다. 앞이 탁자라 아래 칸에 일어선다
export function stoolSeats(x, y, table) {
  return [makeSeat(x, y, 3, 'stool', table, [x, y + 1]), makeSeat(x + 3, y, 2, 'stool', table, [x + 3, y + 1])];
}
// 그네 틀(가로 다섯 칸, 맨 왼쪽 기둥이 x) — 기둥 사이 둘째 · 넷째 칸에 한 자리씩, 앞(아래)을 본다
export function swingSeats(x, y) { return [makeSeat(x + 1, y, 0, 'swing'), makeSeat(x + 3, y, 0, 'swing')]; }
// 그네가 앞(아래, +) · 뒤(위, −)로 흔들린 만큼(점) — 모두가 같은 때에 같은 만큼 보도록 시계(now — Date.now())와 자리 칸으로만 정한다. 나란한 두 그네는 엇갈린다
export const SWING = Object.freeze({ ms: 2400, px: 4 });
export function swingSway(now, x) { return Math.round(SWING.px * Math.sin(((now % SWING.ms) / SWING.ms + ((x >> 1) & 1) / 2) * Math.PI * 2)); }
// 집 자리 — 가구 표에 seat([[dx, dy, 보는 쪽]])가 있는 가구마다(가구 차례 · 자리 차례). 뒤집은 가구(r 1)는 칸과 옆 방향도 뒤집는다. 놓인 물건의 표는 by 로
// 준다 — 농장의 정원 의자 · 그네는 houseSeats(꾸밈, FDECO_BY)(rules/decor.js)이고, 농장 그네도 흔들리지 않는 자리다.
// 일어설 칸은 앞 칸이라 벽 · 다른 가구일 수 있다 — 일어설 때 그 둘레에서 문까지 갈 수 있는 칸을 찾는다
export function houseSeats(house, by = FURN_BY) {
  const out = [];
  for (const it of house.items) {
    const f = Object.prototype.hasOwnProperty.call(by, it.t) ? by[it.t] : null;
    if (!f || !f.seat) continue;
    for (const [dx, dy, dir] of f.seat) out.push(makeSeat(it.x + (it.r ? f.w - 1 - dx : dx), it.y + dy, it.r && dir >= 2 ? 5 - dir : dir, 'chair'));
  }
  return out;
}

// ---- 자리 찾기 · 받은 자세 ---------------------------------------------------------
export function findSeat(seats, x, y) { return seats.find((s) => s.x === x && s.y === y) || null; }
// 서 있는 칸 (mx, my) 에서 Space · E 로 앉을 자리 — 보는 쪽 앞 칸의 자리가 먼저, 없으면 둘레 한 칸 안에서 가장 가까운 자리(같으면 표 차례).
// taken(자리 열쇠 모음 — 내 화면에 사람이 앉아 보이는 자리)은 고르지 않는다
export function seatNear(seats, mx, my, dir, taken) {
  const free = (s) => !(taken && taken.has(seatKey(s.x, s.y)));
  const [dx, dy] = STEP[dir] || STEP[0];
  const front = findSeat(seats, mx + dx, my + dy);
  if (front && free(front)) return front;
  let best = null, bd = 3;
  for (const s of seats) {
    if (!free(s) || Math.max(Math.abs(s.x - mx), Math.abs(s.y - my)) > 1) continue;
    const d = Math.abs(s.x - mx) + Math.abs(s.y - my);
    if (d < bd) { best = s; bd = d; }
  }
  return best;
}
// 받은 자세(po · se)를 그 장면 자리 표로 판정 — 바닥(1)은 그대로, 자리(2)는 se 가 표에 있는 칸일 때만, 그 밖은 모두 서 있음
export function readPose(po, se, seats) {
  if (po === PO.FLOOR) return { po: PO.FLOOR, seat: null };
  if (po === PO.SEAT && Array.isArray(se) && se.length === 2 && Number.isInteger(se[0]) && Number.isInteger(se[1])) {
    const s = findSeat(seats, se[0], se[1]);
    if (s) return { po: PO.SEAT, seat: s };
  }
  return { po: PO.STAND, seat: null };
}

// ---- presence 칸 po · se ---------------------------------------------------------
// 내 자세 → presence 칸. 서 있으면 둘 다 null 이라 허브 · 통로가 그 칸을 지운다(서 있으면 칸 없음), 바닥은 po 1 만, 자리는 po 2 와 자리 칸 se
export function poseFields(po, seat) {
  if (po === PO.SEAT && seat) return { po: PO.SEAT, se: [seat.x, seat.y] };
  if (po === PO.FLOOR) return { po: PO.FLOOR, se: null };
  return { po: null, se: null };
}
// 받은 presence 의 po · se 거름 — po 는 1 · 2 만(칸 없음 · 그 밖 · po 를 모르는 옛 판 presence 는 서 있음 0), se 는 po 2 일 때 장면(w × h 칸) 안의
// 정수 칸 둘만. 자리 표에 있는 칸인지는 그릴 때 그 장면 자리 표로 본다(readPose)
export function poseIn(r, w, h) {
  const po = r && (r.po === PO.FLOOR || r.po === PO.SEAT) ? r.po : PO.STAND;
  const inScene = (v, i) => Number.isInteger(v) && v >= 0 && v < (i ? h : w);
  const se = po === PO.SEAT && Array.isArray(r.se) && r.se.length === 2 && r.se.every(inScene) ? [r.se[0], r.se[1]] : null;
  return { po, se };
}

// ---- 바닥 앉기 -------------------------------------------------------------------
// 바닥에 앉을 수 있는 칸 — 걸을 수 있는 칸(at.blocked 가 아님 — 물 · 막힘 · 사람 있는 우편함 · 가구)에서 출구 · 우편함 자리 · 밭 칸 · 집 문 앞 칸을 뺀다.
// at = { w, h, blocked(x, y), exits: [{ x, y, w, h }], mail: [[x, y]], field: { x, y, w, h } | null, door: [[x, y]] } — 장면이 채워 준다
export function floorOk(at, x, y) {
  if (!Number.isInteger(x) || !Number.isInteger(y) || x < 0 || y < 0 || x >= at.w || y >= at.h || at.blocked(x, y)) return false;
  const inRect = (r) => x >= r.x && y >= r.y && x < r.x + r.w && y < r.y + r.h;
  const hit = (cells) => cells.some(([cx, cy]) => cx === x && cy === y);
  return !at.exits.some(inRect) && !hit(at.mail || []) && !(at.field && inRect(at.field)) && !hit(at.door || []);
}

// ---- 같은 자리 다툼 ---------------------------------------------------------------
// 거의 같이 둘 넘게 쥐면 hash(by + 자리 열쇠)가 가장 작은 사람이 남는다(같으면 by 글자 차례) — by 글자 차례만으로 가르면 한 프로세스 동안 같은 사람이
// 늘 이긴다. 모든 손님이 같은 셈을 하니 허브 없이 같은 답이 난다. 셈은 FNV-1a 32비트(UTF-16 단위), by 와 열쇠 사이에 '|'
export function seatHash(by, key) {
  const s = by + '|' + key;
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193); }
  return h >>> 0;
}
// 그 자리를 쥔 사람들(by) 가운데 남는 한 사람 — 빈 글 · 글 아닌 것은 버린다. 아무도 없으면 null
export function seatWinner(key, bys) {
  let win = null, wh = 0;
  for (const by of bys) {
    if (typeof by !== 'string' || !by) continue;
    const h = seatHash(by, key);
    if (win === null || h < wh || (h === wh && by < win)) { win = by; wh = h; }
  }
  return win;
}
// 쥔 것들([by, 자리 열쇠]) → 자리 열쇠마다 남는 사람(Map). 한 사람은 처음 쥔 자리 하나만 친다. 꼴이 틀린 것은 버린다
export function settleSeats(claims) {
  const seen = new Set(), at = new Map();
  for (const c of claims) {
    if (!Array.isArray(c) || typeof c[0] !== 'string' || !c[0] || typeof c[1] !== 'string' || !c[1] || seen.has(c[0])) continue;
    seen.add(c[0]);
    if (!at.has(c[1])) at.set(c[1], []);
    at.get(c[1]).push(c[0]);
  }
  const out = new Map();
  for (const [key, bys] of at) out.set(key, seatWinner(key, bys));
  return out;
}
