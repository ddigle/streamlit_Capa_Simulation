// Purpose: 텃밭마을 앉기 이음 — 자리(마을 긴 의자 · 분수 가장자리 · 걸상 · 그네 · 집 의자 · 소파 · 농장에 놓은 앉을 것) · 바닥에 앉기와 일어서기, 보이는 사람의 자세 · 발 점(그리기와 누르기가 함께 쓴다 — 같은 자리를 둘이 쥐면 하나만), 놀이 탁자 맞은편에 앉은 이웃, 감정 띠 끝 「앉기」 단추를 맡는다.
import { $ } from '../base.js';
import { S, SC, UI, cv } from '../state.js';
import { blockedIn, everyoneHere, meTile, sceneStage, viewedHouse } from '../scenes.js';
import { safeSpot } from '../input.js';
import { netTick } from '../net.js';
import { el } from '../ui.js';
import { SIZE } from '../art/objects.js';
import { PO, seatKey, seatFoot, findSeat, seatNear, readPose, floorOk, seatWinner, settleSeats, houseSeats, swingSway } from '../rules/pose.js';
import { fieldOf } from '../rules/farm.js';
import { doorFront, encHouse } from '../rules/house.js';
import { FARM_WAYS } from '../rules/stages.js';

const TAKEN = '먼저 앉은 사람이 있어요';
const NO_FLOOR = '여기에는 앉을 수 없어요';
const STAND = Object.freeze({ po: PO.STAND, seat: null });

// 지금 장면의 앉는 자리 표 — 마을은 지을 때 물건과 함께 넣은 자리, 집 안은 보이는 집(내 집 · 구경하는 집)의 의자 · 소파 자리(houseSeats)다. 농장은
// 덧땅에 든 자리(S.farmOver.seats)다. 집 자리 표는 가구 차림(벽지 · 바닥 빼고)이 바뀔 때만 다시 지어, 차림이 같으면 같은 자리 물건이다
let houseMemo = { key: null, seats: [] };
export function seatsHere() {
  if (S.scene === SC.v) return SC.v.seats;
  if (S.scene === SC.f) return S.farmOver.seats;
  const h = S.scene === SC.h ? viewedHouse() : null; if (!h) return [];
  const key = encHouse(h).slice(2);
  if (key !== houseMemo.key) houseMemo = { key, seats: houseSeats(h) };
  return houseMemo.seats;
}
export function seatAt(tx, ty) { return findSeat(seatsHere(), tx, ty); }
// 바닥 앉기 칸 판정에 넘기는 장면 — 출구 · 우편함 자리(마을) · 밭(농장) · 문 앞 칸(집 안은 들어서는 칸, 농장은 집 문 앞 칸)을 뺀다
function floorAt() {
  const sc = S.scene, z = sceneStage(sc);
  return {
    w: sc.w, h: sc.h, blocked: (x, y) => blockedIn(sc, x, y), exits: sc.exits, mail: sc === SC.v ? sc.mailSlots : [],
    field: sc === SC.f ? fieldOf(z) : null, door: sc === SC.h ? doorFront(z) : sc === SC.f ? [FARM_WAYS.fromHouse] : [],
  };
}

// 이 장면에 보이는 이웃마다 자세 — 받은 po · se 를 이 장면 자리 표로 판정한다. 한 자리를 둘 넘게 쥐었으면(나 포함) hash 로 남는 한 사람만 앉은
// 것으로 친다 — 진 사람은 곧 스스로 일어서고, 그때까지 이 화면에는 선 모습이다
function posesHere(people) {
  const seats = seatsHere(), out = new Map(), claims = [];
  if (S.me.seat) claims.push([S.sid, seatKey(S.me.seat.x, S.me.seat.y)]);
  for (const e of people) {
    const r = readPose(e.p.po, e.p.se, seats); out.set(e, r);
    if (r.seat) claims.push([e.key, seatKey(r.seat.x, r.seat.y)]);
  }
  if (claims.length > 1) {
    const won = settleSeats(claims);
    for (const [e, r] of out) if (r.seat && won.get(seatKey(r.seat.x, r.seat.y)) !== e.key) out.set(e, STAND);
  }
  return out;
}
// 그네 자리가 지금 흔들린 만큼(그 밖의 자리 · 서 있음은 0). 움직임을 줄인 브라우저에서는 흔들지 않는다
export const swayOf = (s) => (s && s.kind === 'swing' && !matchMedia('(prefers-reduced-motion: reduce)').matches ? swingSway(Date.now(), s.x) : 0);
// 보이는 사람마다 자세와 발 점 — 그리기 · 사람 누르기 · 사람 카드 자리가 모두 이것을 쓴다(그린 곳과 누르는 곳이 같게). 이웃은 받은 자세를 이 장면 자리
// 표로 판정한 것이고 자리에 앉았으면 그 자리 발 점, 아니면 따라 그리는 자리(rx · ry)다. 나(null)는 내 자세 그대로. y 는 그네가 흔들린 만큼 옮긴 값, y0 은
// 흔들기 앞의 발 줄(그리는 차례 · 그림자 · 카드 자리 · 이름표 벌리기가 쓴다), swings 는 그네에 앉았는가, stand 는 자리에 앉았을 때 일어설 칸이다(아니면 null). 흔들림은 여기서만 더하고 내 자리(S.me) · 보내는
// presence 에는 넣지 않는다
export function spotsOf(people) {
  const poses = posesHere(people), out = new Map();
  const spot = (po, seat, x, y0) => ({ po, x, y: y0 + swayOf(seat), y0, swings: !!seat && seat.kind === 'swing', stand: seat ? seat.stand : null });
  for (const e of people) { const r = poses.get(e); out.set(e, spot(r.po, r.seat, ...(r.seat ? seatFoot(r.seat) : [e.rx, e.ry]))); }
  const me = spot(S.me.po, S.me.seat, S.me.x, S.me.y);
  return (e) => (e ? out.get(e) : me);
}
// 놀이 탁자에 앉은 나의 맞은편(같은 탁자 번호의 다른 자리)에 앉아 보이는 이웃 — 없거나 내가 탁자에 앉지 않았으면 null
export function acrossFrom() {
  const s = S.me.seat; if (!s || !s.table) return null;
  for (const [e, r] of posesHere(everyoneHere())) if (r.seat && r.seat !== s && r.seat.table === s.table) return e;
  return null;
}
// 세상 점 (wx, wy) 이 내가 앉은 놀이 탁자의 그림 위인가 — 두 걸상 사이 두 칸과 그 위로 솟은 윗면
export function onTable(wx, wy) {
  const s = S.me.seat; if (!s || !s.table) return false;
  const x = (s.dir === 3 ? s.x + 1 : s.x - 2) * 16, y = (s.y + 1) * 16; return wx >= x && wx < x + 32 && wy >= y + 1 - SIZE.table[1] && wy < y;
}
// 내 화면에 이웃이 앉아 보이는 자리 열쇠들 — 그 자리에는 앉을 수 없다(누르면 앉은 사람의 카드가 뜬다)
function takenHere() {
  const out = new Set();
  for (const r of posesHere(everyoneHere()).values()) if (r.seat) out.add(seatKey(r.seat.x, r.seat.y));
  return out;
}
function posed() { UI.sit(); netTick(); }

// 자리에 앉는다 — 자리 칸 맨 아래 줄 발 점 · 자리가 보는 쪽. 이웃이 앉아 보이면 알림만. 걸어가는 사이 그 자리가 없어졌으면(집 주인이 가구를 옮김) 앉지 않는다
export function sitSeat(s) {
  s = findSeat(seatsHere(), s.x, s.y); if (!s) return false;
  if (S.me.seat === s) return true;
  if (takenHere().has(seatKey(s.x, s.y))) { UI.toast(TAKEN); return false; }
  const [x, y] = seatFoot(s);
  Object.assign(S.me, { x, y, dir: s.dir, po: PO.SEAT, seat: s, path: null, pending: null, moving: false, anim: 0 });
  posed(); return true;
}
// 서 있던 그 자리 바닥에 앉는다(발 점 · 보는 쪽 그대로)
export function sitFloor() {
  const [mx, my] = meTile();
  if (!floorOk(floorAt(), mx, my)) { UI.toast(NO_FLOOR); return false; }
  Object.assign(S.me, { po: PO.FLOOR, seat: null, path: null, pending: null, moving: false, anim: 0 });
  posed(); return true;
}
// 일어선다 — 자리에서는 일어설 칸(막혔으면 가장 가까운 빈칸)에, 바닥에서는 그 자리에 선다
export function standUp() {
  if (!S.me.po) return;
  const s = S.me.seat; S.me.po = PO.STAND; S.me.seat = null;
  if (s) { const [fx, fy] = safeSpot(S.scene, s.stand[0], s.stand[1]); S.me.x = fx * 16 + 8; S.me.y = fy * 16 + 11; }
  posed();
}
// X · 「앉기」 단추 — 앉아 있으면 일어서고, 서 있으면 그 자리 바닥에 앉는다. 꾸미는 동안은 꾸미기가 먼저라 아무것도 하지 않는다
export function toggleSit() { if (S.deco.on) return; if (S.me.po) standUp(); else sitFloor(); }
// 서서 Space · E — 보는 쪽 앞 칸, 없으면 둘레 한 칸 안의 빈 자리에 앉는다. 둘레 자리에 모두 이웃이 앉아 보이면 알림. 자리가 없으면 거짓
export function sitFront() {
  const seats = seatsHere(); if (!seats.length) return false;
  const [mx, my] = meTile(), s = seatNear(seats, mx, my, S.me.dir, takenHere());
  if (s) return sitSeat(s);
  if (seatNear(seats, mx, my, S.me.dir, null)) { UI.toast(TAKEN); return true; }
  return false;
}
// 같은 자리를 거의 같이 쥔 이웃이 보이면 hash 로 가른다 — 내가 지면 일어설 칸에 서고 알림. 이웃 화면도 같은 셈이라 허브 없이 한 사람만 남는다.
// back(다시 붙음 — 다른 화면에 다녀왔거나 끊겼던 사이 그 자리는 비어 보였다)이면 hash 를 보지 않고, 앉아 있는 이웃이 있으면 내가 일어선다
export function checkSeat(back) {
  const s = S.me.seat; if (!s) return;
  const key = seatKey(s.x, s.y), seats = seatsHere(), bys = [S.sid];
  for (const e of everyoneHere()) if (e.key !== S.sid) { const r = readPose(e.p.po, e.p.se, seats); if (r.seat && seatKey(r.seat.x, r.seat.y) === key) bys.push(e.key); }
  if (bys.length > 1 && (back || seatWinner(key, bys) !== S.sid)) { standUp(); UI.toast(TAKEN); }
}

// ---- 감정 띠 끝 「앉기」 단추 ------------------------------------------------------
// 내 자세가 바뀔 때마다 — 단추의 눌림 표지와, 떠 있는 내 사람 카드의 「앉기 · 일어서기」 글을 맞춘다
UI.sit = () => { const b = $('#bSit'); if (!b) return; const on = !!S.me.po; b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on)); UI.cardSit(); };
export function sitButton() {
  const b = el('button', 'sit', '앉기'); b.type = 'button'; b.id = 'bSit'; b.title = '앉기 · 일어서기 (X)';
  b.setAttribute('aria-pressed', 'false'); b.onclick = () => { toggleSit(); cv.focus(); };
  return b;
}
