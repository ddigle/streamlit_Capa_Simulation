// Purpose: 놀이 넷의 판 그림 — 오목판 · 가위바위보 손 · 홀짝 구슬 손 · 신발 들판을 도트로 그리고, 판 크기 · 누른 칸 · 더 움직일지를 정한다.
import { PAL, RAMP } from '../palette.js';
import { clamp, mulberry32, shade } from '../base.js';
import { aimAt, flightAt, PLAY, pushAt } from '../rules/play.js';
import { SHIRT, SKIN, validLook } from '../rules/look.js';
import { charSprite } from './people.js';
import { chk, eachEll, kit, mk, R, rim } from './kit.js';

// 부르는 쪽(feats/play.js)은 장(room) · 화면만의 값(ui) · 지금(t)만 준다. 그리기는 두 걸음이다.
//   1) sceneOf — 장과 ui 와 t 를 「보이는 것」 만 담은 작은 물건으로 줄인다(움직임은 여기서 몇 단으로 끊는다). 그림은 이것 밖의 값을 보지 않는다
//   2) 그 물건이 앞 그림과 다를 때만 도트 판을 다시 그리고, 같으면 있는 판을 그대로 붙인다
// 왼쪽은 늘 나, 오른쪽은 늘 상대다(자리 번호가 무엇이든). 글은 없다 — 깃대의 m 숫자뿐이다.

// ---- 크기 · 때 ------------------------------------------------------------------
const Z = 2; // 도트 한 점이 화면의 몇 px 인가
const CELL_MAX = 26, WIDE = 340, TALL = 150, ROOM_MAX = 400, TALL_MIN = 146;
export const FLY_MS = 1200;
// 함께 내는 놀이의 손은 새 shown 이 온 뒤 이만큼 흔들고 펼친다 — 이긴 쪽 표지 · 점수는 펼친 뒤에 보인다
export const OPEN_MS = 480;
// 펼친 모습이 머무는 때 — 다음 판에 상대가 이미 냈으면 짧게, 내가 냈으면 더 짧게(낸 손이 곧 보이게)
const STAY_MS = 2600, STAY_SHORT_MS = 1400, STAY_SENT_MS = 900;
// 떨어진 자리에 먼지가 이는 때 · 다음 사람이 줄에 서기까지
const DUST_MS = 300, NEXT_MS = 600;

const even = (v) => 2 * Math.floor(v / 2);
// 쓸 수 있는 폭(CSS px) → 그릴 크기. 오목은 열다섯 칸이 꼭 맞게(칸은 짝수 px — 도트가 어긋나지 않게), 나머지는 340×150 꼴이되
// 손 · 깃발이 겹치지 않게 높이 146 아래로는 줄이지 않는다
export function playSize(g, room) {
  if (g === 'om') { const s = PLAY.size * Math.min(CELL_MAX, even(room / PLAY.size)); return { w: s, h: s }; }
  const w = even(Math.min(room, ROOM_MAX)); return { w, h: Math.max(TALL_MIN, even((w * TALL) / WIDE)) };
}
// 누른 자리 → 오목 칸. 그림도 같은 칸 폭(w ÷ 15)을 쓴다
export function hitPlay(w, h, room, x, y) {
  if (!room || room.g !== 'om') return null;
  const n = PLAY.size, X = Math.floor((x * n) / w), Y = Math.floor((y * n) / h);
  return X >= 0 && Y >= 0 && X < n && Y < n ? [X, Y] : null;
}

// ---- 보이는 것 --------------------------------------------------------------------
const lookOf = (ui, seat) => { const lk = ui.looks && ui.looks[seat]; return validLook(lk) ? lk : '00000'; };
// 차림 글(lx) — 신발 던지기의 사람만 입는다(손은 모습 글자 그대로). 없으면 빈 글
const lxOf = (ui, seat) => { const lx = ui.wears && ui.wears[seat]; return typeof lx === 'string' ? lx : ''; };
// 끝난 모습 — 'me' · 'you' · 'draw', 안 끝났으면 null
const endOf = (room) => (!room.done ? null : room.done.win === null ? 'draw' : room.done.win === room.me ? 'me' : 'you');
// 새 shown 뒤 지난 ms. 움직임 줄임이거나 온 때를 모르면 이미 끝까지 간 것이다
const since = (room, ui, t) => (room.st.shown && Number.isFinite(ui.shownAt) && !ui.calm ? Math.max(0, t - ui.shownAt) : Infinity);
const sentOf = (ui) => (ui.sent === undefined ? null : ui.sent);
// 펼친 모습을 아직 보여 주나 — 끝까지 간 판은 계속, 두는 중(과 그만둔 판)에는 머무는 때까지(움직임 줄임도 때는 센다)
const lasting = (room) => !!room.done && room.done.why !== 'quit';
function staying(room, ui, t) {
  const st = room.st; if (!st.shown) return false;
  if (lasting(room)) return true;
  const acted = room.g === 'rp' ? st.did.some(Boolean) : st.did, gone = Number.isFinite(ui.shownAt) ? t - ui.shownAt : Infinity;
  return gone < (sentOf(ui) !== null ? STAY_SENT_MS : acted ? STAY_SHORT_MS : STAY_MS);
}
const glint = (ui, t, on) => (on && !ui.calm ? Math.floor(t / 140) % 12 : on ? 2 : -1);
// 이긴 쪽이 있어야 반짝인다 — 비긴 판은 멈춘 그림이다
const cheer = (end) => end === 'me' || end === 'you';
const SHAKE = [0, -2, -4, -2, 0, -2, -4, -2];

function sceneOf(room, ui, t) {
  const g = room.g, st = room.st, me = room.me, end = endOf(room), away = room.away !== null && room.away !== undefined && !room.done;
  const s = { g, end, away, mine: !!room.turn && !away && !room.done, yours: !room.done && !away };
  if (g === 'om') {
    s.yours &&= !room.turn;
    s.bd = st.bd; s.last = st.last; s.line = st.line; s.ink = st.bk === me ? 1 : 2; s.won = room.done && room.done.win !== null ? (room.done.win === st.bk ? 1 : 2) : 0;
    s.pick = s.mine ? ui.pick || null : null; s.cur = s.mine ? ui.cur || null : null; s.glint = glint(ui, t, st.line.length > 0);
    return s;
  }
  s.looks = [lookOf(ui, me), lookOf(ui, 1 - me)]; s.wears = [lxOf(ui, me), lxOf(ui, 1 - me)];
  const gone = since(room, ui, t), mineYours = (pair) => [pair[me], pair[1 - me]];
  if (g === 'sh') return shoeScene(s, room, ui, t, gone);
  const open = staying(room, ui, t), shaking = open && gone < OPEN_MS;
  s.open = open && !shaking; s.shake = shaking; s.dy = shaking ? SHAKE[Math.floor(gone / 60) % SHAKE.length] : 0;
  if (shaking) s.end = null;
  const sent = sentOf(ui), win = open ? st.shown.win : null; s.mine &&= sent === null;
  s.won = win === null || !s.open ? null : win === me ? 'me' : 'you';
  // 흔드는 동안에는 방금 얻은 점을 아직 켜지 않는다
  s.pips = mineYours((g === 'rp' ? st.wins : st.pts).map((n, seat) => (shaking && win === seat ? n - 1 : n)));
  s.glint = glint(ui, t, !!s.won || cheer(s.end));
  if (g === 'rp') {
    s.yours &&= !st.did[1 - me]; s.did = open ? [false, false] : mineYours(st.did);
    s.hands = open ? mineYours(st.shown.h) : [sent, null];
    if (!open && sent !== null) s.did[0] = true; if (room.done) s.did = [false, false];
    return s;
  }
  const hide = open ? st.shown.hide : st.hide;
  s.yours &&= !room.turn; s.hide = hide === me ? 'me' : 'you'; s.did = open || st.did;
  s.c = open ? st.shown.c : null; s.p = open ? st.shown.p : null; s.mineC = null;
  if (!open && sent !== null) { if (hide === me) { s.mineC = sent; s.did = true; } else if (st.did) s.p = sent; }
  return s;
}
function shoeScene(s, room, ui, t, gone) {
  const st = room.st, me = room.me, shown = st.shown, flying = gone < FLY_MS, side = (seat) => (seat === me ? 0 : 1);
  if (flying) s.end = null;
  // 나는 동안에는 방금 던진 거리를 아직 깃발에 넣지 않는다
  const far = st.far.map((ds, seat) => (flying && shown.seat === seat ? ds.slice(0, -1) : ds));
  s.best = [me, 1 - me].map((seat) => far[seat].reduce((a, d) => (d === null ? a : Math.max(a ?? 0, d)), null));
  s.left = [me, 1 - me].map((seat) => PLAY.throws - far[seat].length);
  s.w = flying || st.w === null ? (shown ? shown.w : 0) : st.w;
  const won = room.done && room.done.win !== null ? side(room.done.win) : null;
  s.who = gone < NEXT_MS + FLY_MS ? side(shown.seat) : room.done ? won ?? 0 : room.turn ? 0 : 1;
  s.kick = gone < 260; s.both = !!s.end && won === null;
  s.yours &&= !room.turn; s.glint = glint(ui, t, cheer(s.end));
  s.shoe = null; s.path = null;
  if (shown) {
    s.path = { a: shown.a, f: shown.f, w: shown.w, d: shown.d, by: side(shown.seat), slip: shown.slip };
    s.shoe = flying ? Math.round((gone / FLY_MS) * 72) / 72 : 1;
    s.dust = gone >= FLY_MS && gone < FLY_MS + DUST_MS ? 1 + Math.floor((gone - FLY_MS) / 100) : 0;
  }
  const gauge = s.mine && !flying ? ui.gauge : null;
  s.aim = !gauge ? null : gauge.a === null || gauge.a === undefined ? aimAt(t - gauge.t0) : gauge.a;
  s.push = gauge && gauge.a !== null && gauge.a !== undefined ? pushAt(t - gauge.t0) : null;
  return s;
}
// 다음 프레임에도 그리나 — 도는 것(게이지 · 흔들기 · 날기 · 반짝)이 있거나, 지금 보일 것이 마지막에 그린 것과 다르다(끝 모습을 놓치지 않게)
export function playMoves(room, ui, t) {
  if (!room || !room.st) return false;
  const s = sceneOf(room, ui, t), gone = room.st.shown && Number.isFinite(ui.shownAt) ? t - ui.shownAt : Infinity;
  if (s.aim !== null && s.aim !== undefined) return true;
  if (room.g === 'sh' && gone < FLY_MS + NEXT_MS && !ui.calm) return true;
  if ((room.g === 'rp' || room.g === 'ho') && !lasting(room) && gone < STAY_MS) return true;
  if (!ui.calm && (s.glint >= 0 || gone < OPEN_MS)) return true;
  return JSON.stringify(s) !== FRAME.scene;
}

// ---- 붙이기 ------------------------------------------------------------------------
// 마지막에 그린 도트 판 하나 — 보이는 것(scene)과 크기가 같으면 다시 그리지 않는다
const FRAME = { scene: '', w: 0, h: 0, c: null, x: null, big: null, bx: null, n: 0 };
// 판마다 모든 점을 덮어 그리므로 크기가 같으면 캔버스를 다시 쓴다(그릴 때마다 새로 만들면 치우는 몫으로 가끔 늦다)
const sized = (c, w, h) => !!c && c.width === w && c.height === h;
const DRAW = { om: drawBoard, rp: drawHands, ho: drawMarbles, sh: drawField };
export function paintPlay(ctx, w, h, room, ui, t) {
  const s = sceneOf(room, ui, t), key = JSON.stringify(s), W = Math.round(w / Z), H = Math.round(h / Z);
  if (key !== FRAME.scene || W !== FRAME.w || H !== FRAME.h) {
    if (!sized(FRAME.c, W, H)) [FRAME.c, FRAME.x] = mk(W, H);
    FRAME.scene = ''; DRAW[room.g](FRAME.x, W, H, s); FRAME.scene = key; FRAME.w = W; FRAME.h = H; FRAME.n = 0;
  }
  blit(ctx, w, h);
}
// 도트 한 점이 기기 점의 정수 배가 아니면(배율 125% · 175%) 정수 배로 키운 뒤 부드럽게 줄인다 — 점 폭이 들쭉날쭉하지 않게.
// 키운 판도 도트 판이 바뀔 때만 다시 그린다(FRAME.n 0 이면 아직 안 키웠다)
function blit(ctx, w, h) {
  const k = Z * (ctx.getTransform ? ctx.getTransform().a : 1), whole = Math.abs(k - Math.round(k)) < 0.01, was = ctx.imageSmoothingEnabled;
  let src = FRAME.c;
  if (!whole) {
    const n = Math.ceil(k);
    if (FRAME.n !== n) { const W = src.width * n, H = src.height * n; if (!sized(FRAME.big, W, H)) [FRAME.big, FRAME.bx] = mk(W, H); FRAME.bx.drawImage(src, 0, 0, W, H); FRAME.n = n; }
    src = FRAME.big;
  }
  ctx.imageSmoothingEnabled = !whole; ctx.drawImage(src, 0, 0, w, h); ctx.imageSmoothingEnabled = was;
}

// ---- 구운 그림 ----------------------------------------------------------------------
const BAKED = new Map();
function baked(key, make) { let c = BAKED.get(key); if (!c) BAKED.set(key, (c = make())); return c; }
// 글자 도트판 하나를 색 테두리까지 구운 작은 그림(바깥 1px 여백)
const icon = (key, rows, leg) => baked('i' + key, () => { const [c, x] = mk(rows[0].length + 2, rows.length + 2); kit(x).dots(0, 0, rows, leg); return rim(c); });
const put = (x, c, X, Y) => x.drawImage(c, Math.round(X), Math.round(Y));
const mid = (x, c, X, Y) => put(x, c, X - (c.width - 1) / 2, Y - (c.height - 1) / 2);

// 동그라미 안의 점 — 반지름에 조금 더해 네 끝이 뾰족하지 않다
function round(cx, cy, r, fn) { const n = Math.ceil(r); for (let Y = -n; Y <= n; Y++) for (let X = -n; X <= n; X++) if (X * X + Y * Y <= r * r) fn(cx + X, cy + Y); }
// 둥근 것 하나(돌 · 구슬 · 금단추) — 손과 같은 빛으로 단을 고르고 왼쪽 위에 반짝 점을 찍는다
const fatOf = (r) => r + (r === 3 ? 0.65 : 0.35);
function beadCanvas(r, ramp, shine = true) {
  const n = r * 2 + 1, k = clay(n, n, false), fat = fatOf(r); k.cap(r, r, fat, r, r, fat, ramp);
  if (shine) { const q = r > 2 ? 2 : 1; k.px(r - q, r - q, PAL.white); if (r > 3) { k.px(r - 1, r - 2, ramp[4]); k.px(r - 2, r - 1, ramp[4]); } }
  return k.bake(0.6);
}
// 반짝 점 — 네 갈래 별. n 은 커졌다 작아지는 단(0 ~ 3)
function spark(x, X, Y, n) {
  if (n < 1) return;
  R(x, X, Y, 1, 1, PAL.white); if (n < 2) return;
  for (const [a, b] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) R(x, X + a, Y + b, 1, 1, PAL.sparkle);
  if (n > 2) for (const [a, b] of [[-2, 0], [2, 0], [0, -2], [0, 2]]) R(x, X + a, Y + b, 1, 1, RAMP.coin[3]);
}
const SPARK = [1, 2, 3, 3, 2, 1, 0, 0, 1, 2, 1, 0];
const sparks = (x, spots, phase) => { if (phase >= 0) spots.forEach(([X, Y], i) => spark(x, Math.round(X), Math.round(Y), SPARK[(phase + i * 5) % 12])); };

const CHECK = ['......a', '.....ab', 'a...ab.', 'ba.ab..', '.bab...', '..b....'];
const CHECK_LEG = { a: 'greens.2', b: 'greens.1' };
const GLASS = ['aaaaaaa', '.bcccb.', '.bdddb.', '..bdb..', '...d...', '..bdb..', '.bcdcb.', '.bdddb.', 'aaaaaaa'];
const GLASS_LEG = { a: 'wood.2', b: 'cloth.1', c: 'cloth.4', d: 'coin.2' };
const SAME = ['aaaaaaaaa', 'aaaaaaaaa', '.........', '.........', '.........', 'aaaaaaaaa', 'aaaaaaaaa'];
const SAME_LEG = { a: 'greens.2' };
const ROSE = ['...baaab...', '..baccdab..', '.baccccdab.', '.acccccdea.', '.acccccdea.', '.acccddeea.', '.baddeeeab.', '..baeeeab..', '...baaab...', '..rrb.brr..', '..rr...rr..', '.rrs...srr.', '.rs.....sr.', '.s.......s.'];
const ROSE_LEG = { a: 'apple.2', b: 'apple.1', c: 'coin.3', d: 'coin.2', e: 'coin.1', r: 'apple.2', s: 'apple.1' };
const rose = () => icon('rose', ROSE, ROSE_LEG);
// 종이 표 — 한가운데 그림 하나(모래시계 · 비김 · 이긴 돌)
function tile(x, X, Y, w, h, c) {
  const X0 = Math.round(X - w / 2), Y0 = Math.round(Y - h / 2), W = RAMP.wood;
  R(x, X0 + 1, Y0 + 2, w, h, PAL.blackA33);
  R(x, X0, Y0 + 1, w, h - 2, W[0]); R(x, X0 + 1, Y0, w - 2, h, W[0]); R(x, X0 + 1, Y0 + 1, w - 2, h - 2, W[2]); R(x, X0 + 1, Y0 + 1, w - 2, 1, W[3]);
  R(x, X0 + 2, Y0 + 2, w - 4, h - 4, PAL.paper); R(x, X0 + 2, Y0 + h - 3, w - 4, 1, PAL.slot);
  if (c) mid(x, c, X0 + (w - 1) / 2, Y0 + (h - 1) / 2);
}
// 낸 사람의 표 — 작은 종이에 초록 표시
function doneTag(x, X, Y) { tile(x, X, Y, 15, 13, icon('check', CHECK, CHECK_LEG)); }
// 끊긴 사람 쪽에 드리우는 그늘 — 밑의 그림은 그대로 읽힌다
const veil = (x, X, Y, w, h) => R(x, X, Y, w, h, PAL.blackA40);
const waiting = (x, X, Y) => tile(x, X, Y, 19, 21, icon('glass', GLASS, GLASS_LEG));

// ---- 오목판 ------------------------------------------------------------------------
const STARS = [[3, 3], [11, 3], [7, 7], [3, 11], [11, 11]];
const lineAt = (c, i) => i * c + Math.floor(c / 2);
function boardCanvas(c) {
  const n = PLAY.size, N = c * n, [b, x] = mk(N, N), K = RAMP.board, r = mulberry32(17);
  R(x, 0, 0, N, N, K[3]);
  // 나뭇결 — 느리게 휘는 긴 줄. 넓은 결 사이에 옅은 결이 드문드문 끊겨 이어진다
  for (let Y = 3; Y < N; Y += 3 + Math.floor(r() * 5)) {
    const sway = r() * 6.3, amp = 1 + r() * 2, col = r() < 0.75 ? K[2] : K[4], gap = 50 + Math.floor(r() * 70), off = Math.floor(r() * gap);
    for (let X = 0; X < N; X++) { if ((X + off) % gap < gap * 0.3) continue; R(x, X, clamp(Math.round(Y + Math.sin(X / 31 + sway) * amp), 0, N - 1), 1, 1, col); }
  }
  // 줄과 화점
  const a = lineAt(c, 0), len = lineAt(c, n - 1) - a + 1;
  for (let i = 0; i < n; i++) { const p = lineAt(c, i), col = i % (n - 1) ? K[1] : K[0]; R(x, a, p, len, 1, col); R(x, p, a, 1, len, col); }
  for (const [X, Y] of STARS) { const p = lineAt(c, X), q = lineAt(c, Y); R(x, p - 1, q - 1, 3, 3, K[0]); }
  // 가장자리 — 위 · 왼쪽 밝게, 아래 · 오른쪽 어둡게
  R(x, 0, 0, N, 1, K[4]); R(x, 0, 0, 1, N, K[4]); R(x, 0, N - 2, N, 2, K[1]); R(x, N - 2, 0, 2, N, K[1]); R(x, 0, N - 1, N, 1, K[0]); R(x, N - 1, 0, 1, N, K[0]);
  return b;
}
// 돌 — 왼쪽 위 빛과 반짝 점. ink 1 흑 · 2 백, way 는 '' 놓인 돌 · 'pick' 고르는 흐린 돌(비친다) · 'won' 이긴 줄의 금테 돌
const INK = { 1: [RAMP.iron[0], RAMP.iron[0], RAMP.iron[1], RAMP.iron[2], RAMP.iron[3]], 2: [RAMP.cloth[0], RAMP.cloth[0], RAMP.cloth[1], RAMP.cloth[3], PAL.white] };
// 이미 한 번 읽은 구운 그림을 다시 읽기 앞의 새 본 — 한 캔버스를 두 번 읽으면 브라우저가 느리다고 알린다
function fresh(c) { const [b, x] = mk(c.width, c.height); x.drawImage(c, 0, 0); return [b, x]; }
const stoneR = (c) => Math.max(2, Math.floor((c - 3) / 2));
function stoneCanvas(c, ink, way) {
  const [b, x] = fresh(beadCanvas(stoneR(c), INK[ink], ink === 1));
  if (way === 'won') { const r = stoneR(c), m = r + 1, d = x.getImageData(0, 0, b.width, b.height).data; for (let Y = 0; Y < b.height; Y++) for (let X = 0; X < b.width; X++) if (d[(Y * b.width + X) * 4 + 3] && Math.hypot(X - m, Y - m) > fatOf(r)) R(x, X, Y, 1, 1, RAMP.coin[X + Y < m * 2 ? 3 : 2]); }
  if (way === 'pick') { const d = x.getImageData(0, 0, b.width, b.height); for (let i = 3; i < d.data.length; i += 4) d.data[i] = Math.round(d.data[i] * 0.6); x.putImageData(d, 0, 0); }
  return b;
}
const stone = (c, ink, way = '') => baked('s' + c + ink + way, () => stoneCanvas(c, ink, way));
// 칸 귀 넷 — 고른 칸 · 키보드 칸(lo 는 안쪽에 겹치는 밝은 줄)
function corners(x, c, [X, Y], hi, lo = null) {
  const a = X * c, b = Y * c, e = c - 1, n = Math.max(2, Math.round(c / 4));
  for (const [p, q, sx, sy] of [[a, b, 1, 1], [a + e, b, -1, 1], [a, b + e, 1, -1], [a + e, b + e, -1, -1]]) {
    if (lo) for (let i = 0; i < n + 1; i++) { R(x, p + i * sx, q + sy, 1, 1, lo); R(x, p + sx, q + i * sy, 1, 1, lo); }
    for (let i = 0; i < n; i++) { R(x, p + i * sx, q, 1, 1, hi); R(x, p, q + i * sy, 1, 1, hi); }
  }
}
function drawBoard(x, W, H, s) {
  const n = PLAY.size, c = Math.round(W / n), at = ([X, Y]) => [lineAt(c, X), lineAt(c, Y)];
  put(x, baked('b' + c, () => boardCanvas(c)), 0, 0);
  const cells = [], won = new Set(s.line.map(([X, Y]) => Y * n + X)); for (let i = 0; i < n * n; i++) if (s.bd[i] !== '0') cells.push([i, at([i % n, Math.floor(i / n)]), +s.bd[i]]);
  for (const [, [X, Y]] of cells) mid(x, shadowOf(stone(c, 1)), X + 1, Y + 1);
  // 이긴 줄 — 돌 밑에 짙은 테를 두른 금빛 띠가 지나고 돌은 금테를 두른다
  const gold = band(s.line.map(at)); for (const [r, col] of [[3.4, RAMP.bark[0]], [2.4, RAMP.coin[2]]]) for (const [X, Y] of gold) round(X, Y, r, (a, b) => R(x, a, b, 1, 1, col));
  for (const [i, [X, Y], ink] of cells) mid(x, stone(c, ink, won.has(i) ? 'won' : ''), X, Y);
  if (s.line.length) sparks(x, s.line.map((p) => { const [X, Y] = at(p); return [X + 3, Y - 3]; }), s.glint);
  else if (s.last) { const [X, Y] = at(s.last); R(x, X - 1, Y - 1, 3, 3, RAMP.apple[1]); R(x, X - 1, Y - 1, 2, 2, RAMP.apple[3]); R(x, X, Y, 1, 1, RAMP.apple[2]); }
  if (s.pick) { mid(x, stone(c, s.ink, 'pick'), ...at(s.pick)); corners(x, c, s.pick, RAMP.apple[1]); }
  if (s.cur && !(s.pick && s.pick[0] === s.cur[0] && s.pick[1] === s.cur[1])) corners(x, c, s.cur, PAL.focus, PAL.white);
  if (s.away) { veil(x, 0, 0, W, H); waiting(x, W / 2, H / 2); } else if (s.end && !s.line.length) result(x, W / 2, H / 2, s.end === 'draw' ? null : stone(11, s.won), s.glint);
}
// 이긴 돌들의 가운데를 잇는 점들
function band(ps) {
  const out = [];
  for (let i = 1; i < ps.length; i++) { const [a, b] = ps[i - 1], [p, q] = ps[i], m = Math.max(Math.abs(p - a), Math.abs(q - b)); for (let j = 0; j <= m; j++) out.push([Math.round(a + ((p - a) * j) / m), Math.round(b + ((q - b) * j) / m)]); }
  return out;
}
// 줄 없이 끝난 판의 한가운데 표 — 비김은 같음표, 이긴 쪽이 있으면 그 돌에 꽃 리본
function result(x, X, Y, c, phase) {
  if (!c) { tile(x, X, Y, 23, 19, icon('same', SAME, SAME_LEG)); return; }
  tile(x, X, Y, 31, 23, null); mid(x, c, X - 6, Y); mid(x, rose(), X + 7, Y + 1); sparks(x, [[X + 4, Y - 5], [X + 12, Y + 2]], phase);
}

// ---- 손 ----------------------------------------------------------------------------
// 둥근 막대(두 끝 반지름이 다를 수 있다)를 뒤에서 앞으로 겹쳐 손을 짓는다. 단은 왼쪽 위 빛에서 고르고, 뒤의 것 위에 놓이는 가장자리에는 짙은 줄을 남긴다(soft 면 남기지 않는다).
// flip 이면 좌우를 바꾼 꼴이다 — 자리만 바꾸고 빛은 그대로라 왼손 · 오른손 모두 왼쪽 위가 밝다
function clay(W, H, flip) {
  const dots = new Array(W * H).fill(null), mx = (X) => (flip ? W - 1 - X : X);
  const cap = (x0, y0, ra, x1, y1, rb, r, soft = false) => {
    const ax = mx(x0), bx = mx(x1), dx = bx - ax, dy = y1 - y0, L = dx * dx + dy * dy || 1, R2 = Math.max(ra, rb) + 1;
    for (let Y = Math.max(0, Math.floor(Math.min(y0, y1) - R2)); Y <= Math.min(H - 1, Math.max(y0, y1) + R2); Y++) {
      for (let X = Math.max(0, Math.floor(Math.min(ax, bx) - R2)); X <= Math.min(W - 1, Math.max(ax, bx) + R2); X++) {
        const u = clamp(((X - ax) * dx + (Y - y0) * dy) / L, 0, 1), rr = ra + (rb - ra) * u, ox = X - ax - dx * u, oy = Y - y0 - dy * u, q = Math.hypot(ox, oy), i = Y * W + X;
        if (q <= rr) { const lit = (-0.5 * ox - 0.86 * oy) / rr; dots[i] = r[lit > 0.66 ? 4 : lit > 0.02 ? 3 : lit > -0.56 ? 2 : 1]; } else if (!soft && q <= rr + 0.95 && dots[i]) dots[i] = r[0];
      }
    }
  };
  const px = (X, Y, col) => { const a = mx(X); if (a >= 0 && a < W && Y >= 0 && Y < H && dots[Y * W + a]) dots[Y * W + a] = col; };
  const bake = (edge = 0.5) => { const [c, x] = mk(W + 2, H + 2); dots.forEach((col, i) => { if (col) R(x, 1 + (i % W), 1 + Math.floor(i / W), 1, 1, col); }); return rim(c, edge); };
  return { cap, px, bake };
}
// 모습 글자 → 살빛 · 소매 다섯 단(짙은 살빛일수록 빛을 여리게 — 사람 그림과 같은 까닭)
const ramp5 = (col, hi) => [shade(col, -0.52), shade(col, -0.27), shade(col, -0.11), col, shade(col, hi)];
const skinOf = (lk) => ramp5(SKIN[+lk[0]], 0.42 - 0.08 * +lk[0]);
const sleeveOf = (lk) => ramp5(SHIRT[+lk[3]], 0.34);
// 팔 — 소매 · 소맷단 · 손목. 손은 손목(reach + 24, 23)에서 이어진다
const HAND_H = 48;
function arm(k, S, C, reach) {
  k.cap(-8, 25, 9.4, reach + 13, 24, 8.6, C); k.cap(reach + 15, 17, 2.6, reach + 15, 31, 2.6, C);
  k.cap(reach + 19, 24, 6, reach + 30, 24, 7, S);
  for (let Y = 17; Y < 32; Y++) k.px(reach + 9, Y, C[Y < 20 ? 3 : 1]);
}
// 꼴마다 — 0 가위 · 1 바위 · 2 보. 손가락은 모두 안쪽(상대 쪽)을 본다
function handCanvas(pose, lk, flip, reach) {
  const W = reach + 68, S = skinOf(lk), C = sleeveOf(lk), k = clay(W, HAND_H, flip), o = reach;
  if (pose === 2) {
    // 보 — 엄지가 위로 벌어지고 네 손가락이 부챗살로 펴진다
    k.cap(o + 32, 17, 4.2, o + 40, 5.5, 3, S);
    k.cap(o + 40, 32.5, 3.4, o + 55, 38.5, 2.5, S); k.cap(o + 42, 27.5, 3.5, o + 61, 30, 2.7, S); k.cap(o + 42, 21.5, 3.5, o + 62.5, 20, 2.8, S); k.cap(o + 41, 16, 3.5, o + 58, 10, 2.7, S);
    arm(k, S, C, o); k.cap(o + 33, 20, 7.6, o + 35, 28, 8.6, S, true);
    for (const [a, b] of [[30, 17], [31, 18], [32, 19], [33, 20], [33, 21], [34, 22], [34, 23], [34, 24], [38, 20], [39, 20], [40, 19], [37, 27], [38, 27], [39, 27], [40, 28], [41, 28]]) k.px(o + a, b, S[2]);
    for (const [a, b] of [[60, 9], [64, 19], [62, 29], [57, 38]]) k.px(o + a - 2, b - 1, S[4]);
    return k.bake();
  }
  if (pose === 0) { k.cap(o + 38, 22, 3.6, o + 62, 28, 2.9, S); k.cap(o + 37, 17, 3.6, o + 59, 8, 2.9, S); }
  arm(k, S, C, o); k.cap(o + 33, 19.5, 8, o + 33, 28, 8.4, S, true);
  if (pose === 0) {
    k.cap(o + 36, 34.5, 2.9, o + 42, 34.5, 2.8, S); k.cap(o + 37, 29, 3.2, o + 44, 29.5, 3.1, S); k.cap(o + 31, 18, 3.6, o + 41, 26, 3, S);
    k.px(o + 42, 25, S[4]); k.px(o + 41, 24, S[4]);
  } else {
    k.cap(o + 36, 35, 3, o + 43, 34.5, 2.9, S); k.cap(o + 37, 29, 3.4, o + 46, 29, 3.2, S); k.cap(o + 37, 22.5, 3.5, o + 47.5, 22.5, 3.3, S); k.cap(o + 36, 16, 3.5, o + 46.5, 16.5, 3.3, S);
    k.cap(o + 30, 15.5, 3.8, o + 41, 22.5, 3.2, S); k.px(o + 42, 21, S[4]); k.px(o + 41, 20, S[4]);
  }
  return k.bake();
}
// 쥔 것을 보이는 큰 손바닥 — 손바닥이 위를 보고, 구슬이 놓일 자리가 가운데 있다
function palmCanvas(lk, flip, reach) {
  const W = reach + 84, S = skinOf(lk), C = sleeveOf(lk), k = clay(W, HAND_H, flip), o = reach;
  k.cap(o + 34, 13, 5, o + 47, 4.5, 3.4, S);
  k.cap(o + 62, 35, 4.2, o + 72, 37.5, 3.1, S); k.cap(o + 64, 28.5, 4.3, o + 78, 29.5, 3.3, S); k.cap(o + 64, 21, 4.3, o + 79, 20, 3.4, S); k.cap(o + 60, 14, 4.2, o + 74, 11, 3.2, S);
  arm(k, S, C, o); k.cap(o + 36, 24, 13.6, o + 55, 24.5, 14.6, S, true);
  // 오목한 손바닥 — 안쪽 위는 그늘, 아래는 빛
  for (let Y = 13; Y < 37; Y++) for (let X = 26; X < 66; X++) {
    const u = (X - 46) / 20, v = (Y - 24.5) / 11.5, q = u * u + v * v; if (q > 1) continue;
    const tone = v < -0.55 ? 1 : v < 0.1 ? 2 : 3; if (q < 0.82 || chk(X, Y)) k.px(o + X, Y, S[tone]);
  }
  return k.bake();
}
const hand = (pose, lk, flip, reach = REACH) => baked('h' + pose + lk[0] + lk[3] + flip + reach, () => (pose === 'palm' ? palmCanvas(lk, flip, reach) : handCanvas(pose, lk, flip, reach)));

// ---- 손을 놓는 자리 ------------------------------------------------------------------
// 나무 테를 두른 깔개 — 낼 사람 쪽에 빛이 든다
const EDGE = 4;
function matCanvas(W, H, lit) {
  const [c, x] = mk(W, H), F = RAMP.felt, T = RAMP.wood, r = mulberry32(5);
  R(x, 0, 0, W, H, T[2]); R(x, 0, 0, W, 1, T[4]); R(x, 0, 0, 1, H, T[4]); R(x, 1, 1, W - 2, 1, T[3]); R(x, 1, 1, 1, H - 2, T[3]); R(x, 0, H - 1, W, 1, T[0]); R(x, W - 1, 0, 1, H, T[0]); R(x, 1, H - 2, W - 2, 1, T[1]); R(x, W - 2, 1, 1, H - 2, T[1]);
  for (let i = 0; i < 26; i++) { const X = Math.floor(r() * W), w = 3 + Math.floor(r() * 7); R(x, X, r() < 0.5 ? 2 : H - 3, w, 1, r() < 0.5 ? T[1] : T[3]); }
  const a = EDGE, w = W - a * 2, h = H - a * 2;
  R(x, a - 1, a - 1, w + 2, h + 2, T[0]); R(x, a, a, w, h, F[1]);
  for (let Y = a; Y < a + h; Y++) for (let X = a; X < a + w; X++) {
    // 올 — 네 점마다 한 점, 낼 사람 쪽은 둥근 빛
    let v = 1 + ((X + Y * 3) % 8 === 0 ? 1 : 0);
    for (const [side, cx] of [[0, W * 0.27], [1, W * 0.73]]) if (lit[side]) { const q = Math.hypot((X - cx) / (W * 0.25), (Y - H * 0.52) / (H * 0.44)); if (q < 0.82 || (q < 1 && chk(X, Y))) v += 1; }
    R(x, X, Y, 1, 1, F[v]);
  }
  R(x, a, a, w, 2, F[0]); R(x, a, a, 1, h, F[0]);
  // 바느질 줄
  for (let X = a + 3; X < a + w - 3; X += 4) { R(x, X, a + 3, 2, 1, F[4]); R(x, X, a + h - 3, 2, 1, F[4]); }
  for (let Y = a + 5; Y < a + h - 4; Y += 4) { R(x, a + 2, Y, 1, 2, F[4]); R(x, a + w - 3, Y, 1, 2, F[4]); }
  return c;
}
// 점수 — 딴 만큼 켜지는 금단추. 나는 왼쪽 끝부터, 상대는 오른쪽 끝부터
function pips(x, W, got, of) {
  for (const side of [0, 1]) for (let i = 0; i < of; i++) {
    const X = side ? W - EDGE - 10 - i * 11 : EDGE + 10 + i * 11, on = i < got[side];
    mid(x, baked('p' + on, () => beadCanvas(3, on ? RAMP.coin : RAMP.felt.map(() => RAMP.felt[0]), on)), X, EDGE + 9);
  }
}
// 이긴 쪽 꽃 리본 · 비김 표
function prize(x, W, H, s) {
  if (s.end === 'draw') { tile(x, W / 2, H / 2 + 2, 19, 17, icon('same', SAME, SAME_LEG)); return; }
  if (!s.end) return;
  const X = s.end === 'me' ? EDGE + 13 : W - EDGE - 14, Y = H - EDGE - 13;
  mid(x, rose(), X, Y); sparks(x, [[X - 6, Y - 6], [X + 6, Y - 3]], s.glint);
}
// 한쪽 손 — side 0 은 왼쪽(나), 1 은 오른쪽(상대). out 은 안쪽으로 나온 점 수. 팔은 테 밖까지 REACH 만큼 길게 구워 손이 나와도 끊기지 않는다
const REACH = 12;
function putHand(x, W, side, c, out, dy, H) {
  const X = side ? W - EDGE - c.width + 1 + REACH - out : EDGE - 1 - REACH + out, Y = Math.round((H - c.height) / 2) + 3 + dy;
  // 깔개에 지는 그림자 — 손 모양을 두 점 아래로 겹친다
  put(x, shadowOf(c), X + 1, Y + 3); put(x, c, X, Y);
}
const SHADOW = new WeakMap();
function shadowOf(c) {
  let m = SHADOW.get(c); if (m) return m;
  const d = fresh(c)[1].getImageData(0, 0, c.width, c.height), [b, x] = mk(c.width, c.height);
  for (let Y = 0; Y < c.height; Y++) for (let X = 0; X < c.width; X++) if (d.data[(Y * c.width + X) * 4 + 3]) R(x, X, Y, 1, 1, PAL.blackA25);
  SHADOW.set(c, (m = b)); return m;
}
function table(x, W, H, s) { const lit = [s.mine, s.yours]; put(x, baked('m' + W + 'x' + H + lit, () => matCanvas(W, H, lit)), 0, 0); }
// 판의 안쪽(테 안)만 남기고 다시 테를 덮는다 — 팔이 테 밖으로 나오지 않게
function edges(x, W, H) {
  const c = baked('e' + W + 'x' + H, () => { const [b, y] = mk(W, H), m = matCanvas(W, H, [false, false]); y.drawImage(m, 0, 0); const d = y.getImageData(0, 0, W, H), a = EDGE; for (let Y = a; Y < H - a; Y++) for (let X = a; X < W - a; X++) d.data[(Y * W + X) * 4 + 3] = 0; y.putImageData(d, 0, 0); return b; });
  put(x, c, 0, 0);
}
function afterHands(x, W, H, s) { edges(x, W, H); if (s.away) { veil(x, Math.round(W / 2), EDGE, W - Math.round(W / 2) - EDGE, H - EDGE * 2); waiting(x, W * 0.74, H / 2 + 2); } prize(x, W, H, s); }

// 이긴 손 뒤로 퍼지는 빛살
function rays(x, X, Y) {
  for (let i = 0; i < 14; i++) { const a = ((i + 0.5) * Math.PI) / 7, long = i % 2 ? 36 : 33; for (let r = 28; r <= long; r++) R(x, Math.round(X + Math.cos(a) * r), Math.round(Y + Math.sin(a) * r * 0.84), r < long - 2 ? 2 : 1, 1, RAMP.coin[r < 31 ? 2 : 3]); }
}
function drawHands(x, W, H, s) {
  table(x, W, H, s); if (s.won) rays(x, s.won === 'me' ? EDGE + 42 : W - EDGE - 43, H / 2 + 3);
  for (const side of [0, 1]) {
    const v = s.hands[side], flip = side === 1, won = s.won && s.won === (side ? 'you' : 'me'), lost = s.won && !won;
    // 나란히 선 손 — 이긴 손은 앞으로, 진 손은 뒤로. 펼치기 전 상대 손은 늘 쥔 손이다
    const pose = v === null || s.shake || (!s.open && side) ? 1 : v, out = won ? 6 : lost ? -5 : 0;
    putHand(x, W, side, hand(pose, s.looks[side], flip), out, s.dy + (lost ? 2 : 0), H);
    const X = side ? W * 0.73 : W * 0.27;
    if (s.open && v === null) waiting(x, W / 2 + (side ? 13 : -13), H / 2 + 2);
    if (s.did[side]) doneTag(x, side ? W - EDGE - 14 : EDGE + 13, H - EDGE - 11);
    if (won) sparks(x, [[X - 22, H / 2 - 14], [X + 22, H / 2 - 18], [X + 27, H / 2 + 14], [X - 18, H / 2 + 22]], s.glint);
  }
  pips(x, W, s.pips, 2);
  if (s.open && !s.won && !s.end) tile(x, W / 2, H / 2 + 2, 17, 15, icon('same', SAME, SAME_LEG));
  afterHands(x, W, H, s);
}

// ---- 홀짝 ----------------------------------------------------------------------------
// 구슬 — 짝이 된 둘은 같은 색, 남은 하나는 금빛. 색 차례는 구슬 수와 상관없다
const GLASSES = ['berry', 'apple', 'greens', 'violet', 'citrus'];
const marble = (name, r = 2) => baked('g' + name + r, () => beadCanvas(r, RAMP[name]));
const marbleOf = (i, n) => marble(n % 2 && i === n - 1 ? 'coin' : GLASSES[Math.floor(i / 2) % GLASSES.length]);
// 짝 · 홀 표 — 짝은 둘이 나란히, 홀은 하나
function guessCard(x, X, Y, p, on) {
  tile(x, X, Y, 25, 19, null);
  if (p === 0) { mid(x, marble('berry', 3), X - 5, Y); mid(x, marble('berry', 3), X + 4, Y); } else mid(x, marble('coin', 3), X, Y);
  if (!on) R(x, Math.round(X - 12.5), Math.round(Y - 9.5), 25, 19, PAL.blackA47);
}
function drawMarbles(x, W, H, s) {
  table(x, W, H, s);
  const side = s.hide === 'me' ? 0 : 1, flip = side === 1, dir = flip ? -1 : 1, from = flip ? W - 1 - EDGE : EDGE, lk = s.looks[side];
  const palm = s.open || !s.did, X0 = (X) => from + dir * X;
  if (palm) {
    putHand(x, W, side, hand('palm', lk, flip), 0, 0, H);
    const n = s.c || 0, cols = Math.ceil(n / 2);
    for (let i = 0; i < n; i++) mid(x, marbleOf(i, n), X0(46 + (Math.floor(i / 2) - (cols - 1) / 2) * 8), H / 2 + 3 + (n % 2 && i === n - 1 ? 0 : i % 2 ? 4 : -4));
    if (s.open && s.c === null) waiting(x, X0(46), H / 2 + 2);
  } else {
    putHand(x, W, side, hand(1, lk, flip, REACH + 12), 0, s.dy, H);
    // 내가 숨긴 수 — 내 화면에만. 주먹 아래 종이에 짝지어 놓는다
    if (s.mineC) { const n = s.mineC, w = n * 7 + Math.floor((n - 1) / 2) * 2 + 6, left = EDGE + 5; tile(x, left + w / 2, H - EDGE - 10, w, 13, null); for (let i = 0; i < n; i++) mid(x, marbleOf(i, n), left + 6 + i * 7 + Math.floor(i / 2) * 2, H - EDGE - 10); }
    if (!s.shake && !s.mineC && !s.end) doneTag(x, X0(14), H - EDGE - 11);
  }
  // 맞히는 쪽 — 고르기 전에는 두 표, 고른 뒤에는 그 표만 밝게
  const gx = W - 1 - (X0(0) + dir * 27), right = s.open && s.p !== null ? s.won !== (side ? 'you' : 'me') : null;
  if (s.open) { if (s.p === null) { if (s.c !== null) waiting(x, gx, H / 2 + 2); } else { guessCard(x, gx, H / 2 + 2, s.p, right); if (right) sparks(x, [[gx - 10, H / 2 - 9], [gx + 11, H / 2 + 8]], s.glint); } }
  else [0, 1].forEach((p) => guessCard(x, gx, H / 2 + 2 + (p ? 12 : -10), p, s.did && (s.p === null ? !s.shake : s.p === p)));
  pips(x, W, s.pips, 3);
  afterHands(x, W, H, s);
}

// ---- 신발 들판 ------------------------------------------------------------------------
// 자리 셈 하나 — 들판 · 궤적 · 깃발 · 게이지가 모두 이것을 쓴다. x0 던지는 자리, m 은 1m 의 점 수, base 신발이 구르는 땅 줄, top 은 게이지 판의 윗줄
const FAR_M = 43.5;
// up 은 높이 1m 의 점 수 — 가장 높이 뜬 신발(약 15m)도 판 안에 들게 폭보다 조금 눌러 그린다
const fieldOf = (W, H) => ({ x0: 23, m: (W - 23 - 7) / FAR_M, up: (H - 34) / 15.2, base: H - 19, sky: H - 31, top: H - 12 });
const meterX = (f, m) => f.x0 + m * f.m;
// 깃대 숫자 — 3×5 점(1 ~ 4 와 0 만)
const DIGIT = { 0: ['aaa', 'a.a', 'a.a', 'a.a', 'aaa'], 1: ['.a.', 'aa.', '.a.', '.a.', 'aaa'], 2: ['aaa', '..a', 'aaa', 'a..', 'aaa'], 3: ['aaa', '..a', '.aa', '..a', 'aaa'], 4: ['a.a', 'a.a', 'aaa', '..a', '..a'] };
function digits(x, X, Y, text, col) { [...text].forEach((ch, n) => DIGIT[ch].forEach((row, j) => { for (let i = 0; i < 3; i++) if (row[i] === 'a') R(x, X + n * 4 + i, Y + j, 1, 1, col); })); }
function fieldCanvas(W, H) {
  const [c, x] = mk(W, H), f = fieldOf(W, H), G = RAMP.grass, L = RAMP.leaf, A = RAMP.water, C = RAMP.cloth, B = RAMP.bark, T = RAMP.wood, r = mulberry32(23);
  // 하늘 — 위가 짙고, 단 사이는 바둑으로 섞는다
  const bands = [A[2], PAL.blue10, PAL.blue13, A[3], PAL.blue21, PAL.blue25, A[4]];
  for (let Y = 0; Y < f.sky; Y++) { const v = (Y / f.sky) * bands.length, i = Math.min(bands.length - 1, Math.floor(v)); for (let X = 0; X < W; X++) R(x, X, Y, 1, 1, v - i > 0.6 && chk(X, Y) ? bands[Math.min(bands.length - 1, i + 1)] : bands[i]); }
  // 구름 — 아래가 납작하고 왼쪽 위가 밝다
  for (const [cx, cy, n] of [[0.3, 9, 1], [0.58, 16, 0], [0.9, 7, 1]]) {
    const X = Math.round(W * cx), parts = [[-7, 1, 5, 3], [0, -1, 6, 5], [7, 1, 6, 3], ...(n ? [[13, 2, 4, 2]] : [])];
    for (const [a, b, p, q] of parts) eachEll(X + a, cy + b, p, q, (i, j) => { if (j <= cy + 3) R(x, i, j, 1, 1, j > cy + 1 ? A[4] : C[4]); });
    for (const [a, b, p, q] of parts) eachEll(X + a - 1, cy + b - 1, p - 1, q - 1, (i, j) => { if (j <= cy + 1) R(x, i, j, 1, 1, PAL.white); });
  }
  // 먼 언덕 둘 · 나무 줄
  for (let X = 0; X < W; X++) {
    const a = Math.round(f.sky - 7 - 4 * Math.sin(X / 19 + 1) - 2 * Math.sin(X / 7)), b = Math.round(f.sky - 3 - 3 * Math.sin(X / 13 + 4));
    R(x, X, a, 1, f.sky - a, PAL.green19); R(x, X, a, 1, 1, PAL.green22); for (let Y = a + 1; Y < f.sky; Y++) if (chk(X, Y) && Y > a + 3) R(x, X, Y, 1, 1, PAL.green14);
    R(x, X, b, 1, f.sky - b, PAL.green16); R(x, X, b, 1, 1, PAL.green21);
  }
  const tk = kit(x); for (let X = -2; X < W; X += 5 + Math.floor(r() * 7)) { const q = 2 + Math.floor(r() * 3); tk.ball(X, f.sky - q + 1, q + 1, q, L, 1, 3); }
  // 풀밭 — 5m 마다 깎은 결이 갈려 거리가 눈에 들어온다
  for (let Y = f.sky; Y < f.top; Y++) for (let X = 0; X < W; X++) {
    const n = Math.floor((X - f.x0) / f.m / 5), odd = X >= f.x0 && n % 2 === 0; let v = odd ? 2 : 3;
    if (Y === f.sky) v = 1; else if (Y === f.sky + 1 && chk(X, Y)) v = 1;
    R(x, X, Y, 1, 1, G[v]);
  }
  for (let i = 0; i < 70; i++) { const X = Math.floor(r() * W), Y = f.sky + 3 + Math.floor(r() * (f.top - f.sky - 5)), hi = r() < 0.5; R(x, X, Y, 1, 2, hi ? G[4] : G[1]); R(x, X + 1, Y + 1, 1, 1, hi ? G[3] : G[1]); }
  for (let i = 0; i < 9; i++) { const X = Math.floor(f.x0 + 8 + r() * (W - f.x0 - 14)), Y = f.sky + 4 + Math.floor(r() * 12); R(x, X, Y, 1, 1, [PAL.white, RAMP.blossom[2], PAL.yellow05][i % 3]); R(x, X, Y + 1, 1, 1, L[1]); }
  // 던지는 줄
  for (let Y = f.sky + 3; Y < f.top - 1; Y++) { const X = Math.round(f.x0 - 3 - (Y - f.base) * 0.25); R(x, X, Y, 2, 1, C[3]); R(x, X + 2, Y, 1, 1, G[1]); }
  // 깃대 — 10m 마다 숫자 표, 5m 마다 낮은 말뚝
  for (let m = 5; m <= 40; m += 5) {
    const X = Math.round(meterX(f, m)), Y = f.sky + 5;
    if (m % 10) { R(x, X, Y - 1, 2, 4, C[1]); R(x, X, Y - 1, 1, 3, C[4]); R(x, X, Y + 3, 3, 1, G[0]); continue; }
    for (let i = 0; i < 20; i++) { const red = Math.floor(i / 4) % 2; R(x, X, Y + 2 - i, 1, 1, red ? RAMP.apple[2] : C[4]); R(x, X + 1, Y + 2 - i, 1, 1, red ? RAMP.apple[0] : C[1]); }
    R(x, X, Y + 3, 4, 1, G[0]);
    R(x, X - 5, Y - 25, 12, 10, B[0]); R(x, X - 4, Y - 24, 10, 8, PAL.paper); R(x, X - 4, Y - 24, 10, 1, C[4]); R(x, X - 4, Y - 17, 10, 1, PAL.slot);
    digits(x, X - 3, Y - 23, String(m), PAL.heading);
  }
  // 바람 깃대
  const wx = Math.round(meterX(f, 35)); R(x, wx, 8, 1, f.sky - 2, T[3]); R(x, wx + 1, 8, 1, f.sky - 2, T[1]); R(x, wx - 1, 6, 4, 2, RAMP.coin[2]); R(x, wx - 1, 6, 2, 1, RAMP.coin[4]); R(x, wx, f.sky + 6, 4, 1, G[0]);
  // 게이지 판 — 흙 위에 얹은 나무
  R(x, 0, f.top, W, H - f.top, T[1]); R(x, 0, f.top, W, 1, T[3]); R(x, 0, f.top + 1, W, 1, T[2]); R(x, 0, H - 1, W, 1, T[0]);
  for (let i = 0; i < 30; i++) R(x, Math.floor(r() * W), f.top + 2 + Math.floor(r() * 8), 3 + Math.floor(r() * 8), 1, r() < 0.5 ? T[0] : T[2]);
  R(x, 0, 0, W, 1, PAL.blue07); R(x, 0, 0, 1, H, T[0]); R(x, W - 1, 0, 1, H, T[0]); R(x, 0, 0, W, 1, T[0]);
  return c;
}
// 바람 깃발 — 세기 세 단으로 펴지고, 바람이 오는 쪽에 같은 수의 화살촉이 부는 쪽을 가리킨다. 바람이 없으면 축 늘어진다
function windFlag(x, f, w) {
  const X = Math.round(meterX(f, 35)), n = w === 0 ? 0 : Math.abs(w) <= 10 ? 1 : Math.abs(w) <= 20 ? 2 : 3, dir = w < 0 ? -1 : 1, K = RAMP.citrus, C = RAMP.cloth;
  const len = [4, 10, 13, 15][n], fall = [0, 0.7, 0.3, 0][n], out = (i) => (dir > 0 ? X + 2 + i : X - 1 - i);
  if (!n) { for (let j = 0; j < 13; j++) { const stripe = Math.floor(j / 4) % 2, q = 4 - Math.floor(j / 5); R(x, X + 2, 9 + j, q + 1, 1, K[0]); R(x, X + 2, 9 + j, q, 1, stripe ? C[3] : K[2]); R(x, X + 2, 9 + j, 1, 1, stripe ? C[1] : K[1]); } R(x, X + 2, 22, 3, 1, K[0]); return; }
  for (let i = 0; i < len; i++) {
    const top = 9 + Math.round(i * fall) + (n > 1 && i % 8 > 4 ? 1 : 0), h = Math.max(4, 8 - Math.floor(i * 0.3)), stripe = Math.floor(i / 4) % 2, a = out(i);
    R(x, a, top - 1, 1, h + 2, K[0]); R(x, a, top, 1, h, stripe ? C[2] : K[1]); R(x, a, top, 1, Math.ceil(h / 2), stripe ? C[4] : K[2]); R(x, a, top + h - 1, 1, 1, stripe ? C[0] : K[0]);
    if (i === len - 1) R(x, out(len), top, 1, h, K[0]);
  }
  for (let i = 0; i < n; i++) for (const [dx, dy, col] of [[0, 1, PAL.blue05], [0, 0, PAL.white]]) for (let j = 0; j < 5; j++) R(x, X - dir * (6 + i * 5) + dir * (2 - Math.abs(j - 2)) + dx, 10 + j + dy, 2, 1, col);
}
// 신발 — 옆모습(앞코가 오른쪽)을 열여섯 쪽으로 돌려 굽는다. 빛은 도는 것과 상관없이 왼쪽 위. 나는 빨강 · 상대는 파랑
const TONE = ['apple', 'berry'], TURNS = 16;
function shoeCanvas(side, turn) {
  const n = 19, [c, x] = mk(n + 2, n + 2), U = RAMP[TONE[side]], C = RAMP.cloth, o = (n - 1) / 2, th = (turn * 2 * Math.PI) / TURNS, cs = Math.cos(th), sn = Math.sin(th);
  for (let Y = 0; Y < n; Y++) for (let X = 0; X < n; X++) {
    const dx = X - o, dy = Y - o, u = dx * cs + dy * sn, v = dy * cs - dx * sn; // 신발 안 자리 — u 앞코 쪽, v 바닥 쪽
    const top = u < -1.5 ? -4.4 : u < 4 ? -4.4 + (u + 1.5) * 0.8 : 0 + (u - 4) ** 2 * 0.14, lit = -dx * 0.5 - dy;
    let col = null;
    if (Math.abs(u) <= 7.7 && v > 2.4 && v <= 3.9 && !(Math.abs(u) > 7 && v > 3.2)) col = C[lit > -2 ? 3 : 1];
    else if (u > -7.2 && u < 7.5 && v >= top && v <= 2.4) {
      col = U[lit > 4.5 ? 3 : lit > -1.5 ? 2 : 1];
      if (u > 5) col = C[lit > -1 ? 3 : 2]; else if (v < top + 1.4 && u > -5.6 && u < -1.6) col = PAL.outline; else if (u >= -1.2 && u < 3.8 && v > top + 0.2 && v < top + 1.5 && Math.round(u + 9) % 2) col = PAL.white; else if (u < -5.6 && v < top + 3) col = U[3];
    }
    if (col) R(x, X + 1, Y + 1, 1, 1, col);
  }
  return rim(c, 0.6);
}
const shoe = (side, turn) => baked('f' + side + (((turn % TURNS) + TURNS) % TURNS), () => shoeCanvas(side, ((turn % TURNS) + TURNS) % TURNS));
// 가장 먼 자리 깃발 — 내 것은 앞줄에 빨강, 상대 것은 뒷줄에 파랑. 천은 떨어진 신발보다 높고, 둘이 같은 자리여도 천끼리 겹치지 않는다
const POLE = 19;
function bestFlag(x, f, side, d) {
  const X = Math.round(meterX(f, d / 10)), Y = side ? f.base - 4 : f.base + 4, top = Y - POLE, U = RAMP[TONE[side]];
  R(x, X - 1, Y, 5, 1, RAMP.grass[0]); R(x, X, top, 2, POLE, RAMP.iron[1]); R(x, X, top, 1, POLE, RAMP.cloth[3]);
  for (let i = 0; i < 8; i++) { const h = 7 - Math.floor(i * 0.8); R(x, X + 2 + i, top - 1 + Math.floor(i * 0.4), 1, h + 2, U[0]); }
  for (let i = 0; i < 7; i++) { const h = 7 - Math.floor(i * 0.8), y = top + Math.floor(i * 0.4); R(x, X + 2 + i, y, 1, h, U[2]); R(x, X + 2 + i, y, 1, Math.max(1, Math.ceil(h / 3)), U[3]); R(x, X + 2 + i, y + h - 1, 1, 1, U[1]); }
  R(x, X + 2, top, 2, 1, U[4]); R(x, X, top - 1, 2, 1, RAMP.coin[3]);
}
// 각도 — 발끝의 부채 눈금과 바늘. 잡은 각도는 금빛으로 굳는다
function aimDial(x, f, aim, held) {
  const X0 = f.x0, Y0 = f.base - 1, at = (deg, r) => { const a = (deg * Math.PI) / 180; return [Math.round(X0 + Math.cos(a) * r), Math.round(Y0 - Math.sin(a) * r)]; };
  // 부채 — 점마다 거리와 각도를 재 빈 점 없이 칠한다. 10° 마다 눈금, 45° 는 초록
  for (let Y = Y0 - 30; Y <= Y0; Y++) for (let X = X0; X <= X0 + 30; X++) {
    const r = Math.hypot(X - X0, Y0 - Y), d = (Math.atan2(Y0 - Y, X - X0) * 180) / Math.PI, [lo, hi] = PLAY.angle; if (r < 21.5 || r > 28.5 || d < lo - 3 || d > hi + 3) continue;
    const edge = r < 22.5 || r > 27.5 || d < lo - 0.6 || d > hi + 0.6; R(x, X, Y, 1, 1, edge ? PAL.woodEdge : r > 26.4 ? PAL.slot : PAL.paper);
  }
  for (let d = 20; d < 80; d += 10) for (let r = 23; r <= 24; r++) R(x, ...at(d, r), 1, 1, RAMP.bark[2]);
  for (let r = 23; r <= 27; r++) R(x, ...at(45, r), 1, 1, RAMP.greens[1]);
  const A = held ? RAMP.coin : RAMP.apple;
  for (const [w, pick] of [[1.5, () => PAL.outline], [0.6, (r) => A[r > 18 ? 4 : r > 9 ? 3 : 2]]]) for (let r = 3; r <= 27; r++) { const [a, b] = at(aim, r); round(a, b, w, (i, j) => R(x, i, j, 1, 1, pick(r))); }
  const [a, b] = at(aim, 29); mid(x, baked('tip' + held, () => beadCanvas(2, A)), a, b);
}
// 힘 막대 — 0 ~ 100 이 막대의 두 끝이고, 헛디딤(97 이상)만 빨간 칸이다. push 가 null 이면 쉬는 막대
function pushBar(x, W, f, push) {
  const X = 14, w = W - X - 12, Y = f.top + 3, h = 6, at = (v) => Math.round((v / 100) * (w - 1)), red = at(PLAY.slip), on = push !== null;
  R(x, X - 2, Y - 1, w + 4, h + 2, RAMP.bark[0]); R(x, X - 2, Y + h + 1, w + 4, 1, RAMP.wood[2]); R(x, X - 1, Y, w + 2, h, PAL.outline);
  for (let i = 0; i < w; i++) {
    const U = i >= red ? RAMP.apple : i > w * 0.72 ? RAMP.citrus : i > w * 0.4 ? RAMP.coin : RAMP.greens, hot = i >= red, full = on && i <= at(push), tone = full || hot ? 2 : 0;
    R(x, X + i, Y, 1, h, U[tone]); if (full || hot) { R(x, X + i, Y, 1, 1, U[tone + 2]); R(x, X + i, Y + 1, 1, 1, U[tone + 1]); R(x, X + i, Y + h - 1, 1, 1, U[tone - 1]); } else if (chk(i, 0)) R(x, X + i, Y + 2, 1, 2, U[1]);
  }
  for (const q of [25, 50, 75]) R(x, X + at(q), Y + h - 2, 1, 2, PAL.outline);
  if (!on) return;
  const a = X + at(push);
  R(x, a - 2, Y - 3, 5, h + 5, PAL.outline); R(x, a - 1, Y - 2, 3, h + 3, PAL.white); R(x, a + 1, Y - 2, 1, h + 3, RAMP.cloth[1]); R(x, a - 1, Y + h, 3, 1, RAMP.cloth[0]);
}
// 던질 사람 — 마을에서 걷는 그 모습 · 차림이 던지는 줄 뒤에 선다. 차면 다리가 나간다
function thrower(x, f, lk, kick, X, lx) { const c = charSprite(lk, 3, kick ? 1 : 0, 0, lx); R(x, X - 6, f.base, 13, 2, PAL.groundShadow); put(x, c, X - 12, f.base - 33); }
// 먼지 — 떨어진 자리 · 헛디딘 발밑
function dust(x, X, Y, n) { for (const [a, b] of [[-5, 0], [-2, -2], [2, -3], [5, -1]]) { const p = X + Math.round(a * (0.6 + n * 0.35)), q = Y + Math.round(b * (0.6 + n * 0.5)); R(x, p, q, 3 - (n > 2 ? 1 : 0), 2, RAMP.dirt[4]); R(x, p, q + 1, 3 - (n > 2 ? 1 : 0), 1, RAMP.dirt[2]); } }

function drawField(x, W, H, s) {
  const f = fieldOf(W, H);
  put(x, baked('w' + W + 'x' + H, () => fieldCanvas(W, H)), 0, 0);
  windFlag(x, f, s.w);
  if (s.best[1] !== null) bestFlag(x, f, 1, s.best[1]);
  const at = (k) => { const [m, up] = flightAt(k, s.path); return [Math.round(meterX(f, m)), Math.round(f.base - 2 - up * f.up)]; };
  if (s.both) thrower(x, f, s.looks[1], false, 27, s.wears[1]);
  thrower(x, f, s.looks[s.who], s.kick && !!s.path && s.path.a !== null, 11, s.wears[s.who]);
  const thrown = s.path && s.path.a !== null;
  // 궤적 — 지나온 길의 점. 다음 번을 겨누는 동안에는 여리게 남는다
  if (thrown) for (let i = 1; i < 40; i++) { const k = i / 40; if (k > s.shoe) break; const [a, b] = at(k); if (b < 2) continue; if (i % 2 === 0) { R(x, a, b, 2, 2, PAL.blue05); R(x, a, b, 1, 1, PAL.white); } }
  if (s.best[0] !== null) bestFlag(x, f, 0, s.best[0]);
  if (thrown) {
    const [a, b] = at(s.shoe); if (s.shoe >= 1) R(x, a - 6, f.base + 2, 14, 2, PAL.groundShadow);
    mid(x, shoe(s.path.by, Math.round(s.shoe * TURNS * 2)), a, b - 1);
    if (s.dust) dust(x, a, f.base + 1, s.dust); if (s.path.slip && s.shoe < 0.35) dust(x, f.x0 - 4, f.base + 1, 1 + Math.floor(s.shoe * 8));
  }
  if (s.aim !== null) aimDial(x, f, s.aim, s.push !== null);
  pushBar(x, W, f, s.push);
  if (s.end === 'draw') result(x, W / 2 - 6, 12, null, -1); // 깃발 · 깃대 숫자를 가리지 않는 하늘
  else if (s.end) { const i = s.end === 'me' ? 0 : 1, none = s.best[i] === null, X = none ? f.x0 : meterX(f, s.best[i] / 10), Y = none ? f.base - 26 : (i ? f.base - 4 : f.base + 4) - POLE - 8; mid(x, rose(), clamp(X + 3, 10, W - 10), Y); sparks(x, [[X - 5, Y - 5], [X + 10, Y - 2]], s.glint); }
  if (s.away) { veil(x, 1, 1, W - 2, f.top - 1); waiting(x, W / 2, H / 2 - 6); }
}
