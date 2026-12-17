// Purpose: 텃밭마을 조작 — 걷기 · 부딪힘 · 길 따라가기 · 도구 쓰기(농사) · 누르기(사람 누르기 포함) · 꾸미는 동안의 끌기 · 키와 조작 모드 차례(꾸미기 > 놀이에서 내 차례 > 앉음 > 걷기)를 맡는다.
import { PAL } from './palette.js';
import { $, clamp, bridgeCall } from './base.js';
import { askParts, BRIDGE, S, TOOLS, SC, cv, V, UI, wearOf } from './state.js';
import { findPath, blockedIn, blocked, DIRV, meTile, inField, reachTile, onExit, freeNear, takeExit, actDist, nearestAct, actAt, openAct, everyoneHere, sceneStage } from './scenes.js';
import { resize, burst, float, writeSave, farmChanged, panAxes, snapCamera } from './draw.js';
import { netClose } from './net.js';
import { setDeco, cancelHold, stow, decoClick, decoOps } from './feats/deco.js';
import { tableGo } from './feats/play.js';
import { acrossFrom, onTable, seatAt, sitSeat, sitFront, spotsOf, standUp, toggleSit } from './feats/sit.js';
import { fieldOf, CROPS, tCrop, tTill, tStage, tWet, mkTile, ripe } from './rules/farm.js';
import { doorFront } from './rules/house.js';
import { PO } from './rules/pose.js';
import { FARM_WAYS } from './rules/stages.js';
import { pickPerson } from './rules/hit.js';

// ---- 걷기 -------------------------------------------------------------------
export const keys = new Set();
const MOVE = { ArrowLeft: [-1, 0], KeyA: [-1, 0], ArrowRight: [1, 0], KeyD: [1, 0], ArrowUp: [0, -1], KeyW: [0, -1], ArrowDown: [0, 1], KeyS: [0, 1] };
const typing = () => { const a = document.activeElement; return !!a && (a.tagName === 'INPUT' || a.tagName === 'TEXTAREA'); };
// 발 상자(10×6)가 걸친 칸들
function boxTiles(x, y) {
  const out = [], x0 = Math.floor((x - 5) / 16), x1 = Math.floor((x + 4.99) / 16), y0 = Math.floor((y - 6) / 16), y1 = Math.floor((y - 0.01) / 16);
  for (let ty = y0; ty <= y1; ty++) for (let tx = x0; tx <= x1; tx++) out.push([tx, ty]);
  return out;
}
export const meBox = () => boxTiles(S.me.x, S.me.y);
const boxHits = (x, y) => boxTiles(x, y).filter(([tx, ty]) => blocked(tx, ty)).map(([tx, ty]) => tx + ',' + ty);
function boxFree(x, y) { return !boxHits(x, y).length; }
// 막힌 칸에 새로 들어가는 걸음은 막는다. 이미 걸친 칸 안에서 빠져나가는 걸음만 허용 — 벽을 뚫고 지나가지 못하게.
function tryMove(dx, dy) {
  const nx = S.me.x + dx, ny = S.me.y + dy, nb = boxHits(nx, ny);
  if (nb.length) { const ob = boxHits(S.me.x, S.me.y); if (!nb.every((k) => ob.includes(k))) return false; }
  S.me.x = nx; S.me.y = ny; return true;
}
// 발밑에 무엇이 새로 생기면(이웃이 가구 · 울타리를 놓음 · 우편함 자리 바뀜) 가장 가까운 빈칸으로 비켜 선다
// 집에서는 문 앞 첫 칸(doorFront — 집 단계마다 다르다), 농장에서는 마을에서 들어서는 칸까지 걸어갈 수 있는 칸만 — 둘러막힌 구석에 서거나 갇히지 않게(두 칸은 늘 비어
// 있다). 마을에는 둘러막힌 데가 없다(null)
const doorOf = (sc) => (sc === SC.h ? doorFront(sceneStage(sc))[0] : sc === SC.f ? FARM_WAYS.fromVillage : null);
function doorReach(sc, x, y) { const d = doorOf(sc); return !d || (x === d[0] && y === d[1]) || !!findPath(sc, x, y, d[0], d[1], (a, b) => blockedIn(sc, a, b)); }
export function safeSpot(sc, tx, ty) { const [fx, fy] = freeNear(sc, tx, ty); return doorReach(sc, fx, fy) ? [fx, fy] : doorOf(sc).slice(0, 2); }
// 자리에 앉은 동안은 자리 칸이 막힌 물건 칸이라도 밀려나지 않는다 — 집 가구가 바뀌면 같은 칸 자리로 잇고, 앉은 자리가 없어졌으면(주인이 그 의자 · 소파를
// 옮김) 일어서서 문까지 갈 수 있는 칸에 선다(standUp → safeSpot). 바닥에 앉은 채 비켜 서게 되면 일어선다
export function unstick() {
  if (!S.scene) return;
  if (S.me.po === PO.SEAT) {
    const s = S.me.seat && seatAt(S.me.seat.x, S.me.seat.y);
    if (s) { if (s !== S.me.seat) { S.me.seat = s; S.me.dir = s.dir; } return; }
    standUp();
  }
  const [mx, my] = meTile();
  if (boxFree(S.me.x, S.me.y) && doorReach(S.scene, mx, my)) return;
  const [fx, fy] = safeSpot(S.scene, mx, my);
  Object.assign(S.me, { x: fx * 16 + 8, y: fy * 16 + 11, path: null, pending: null, po: PO.STAND, seat: null }); UI.sit();
}
export function faceTo(tx, ty) { const [mx, my] = meTile(); const dx = tx - mx, dy = ty - my; if (!dx && !dy) return; S.me.dir = Math.abs(dx) > Math.abs(dy) ? (dx < 0 ? 2 : 3) : dy < 0 ? 1 : 0; }
// 칸들(goals) 가운데 가장 가까운 데로 걸어가 닿으면 pending 을 한다 — { tile } 그 칸에 도구 · { act } 쓸 거리 · { seat } 앉기 · { run } 그때 부를 함수
export function walkTo(goals, pending) {
  const [sx, sy] = meTile(); let best = null;
  for (const [gx, gy] of goals) {
    if (blocked(gx, gy) && !(gx === sx && gy === sy)) continue;
    if (gx === sx && gy === sy) { best = []; break; }
    const p = findPath(S.scene, sx, sy, gx, gy, blocked); if (p && (!best || p.length < best.length)) best = p;
  }
  if (!best) { UI.toast('거기로는 못 가요'); return; }
  const cx = sx * 16 + 8, cy = sy * 16 + 11;
  if (Math.hypot(S.me.x - cx, S.me.y - cy) > 3) best.unshift([sx, sy]);
  S.me.path = best; S.me.pending = pending || null; S.me.stuck = 0;
  if (!best.length) arrive();
}
// 칸 상자 둘레의 설 수 있는 칸(내가 선 칸도) 가운데 내게 가까운 여섯
export function around(x, y, w, h) {
  const out = [], [mx, my] = meTile(), free = (i, j) => (i === mx && j === my) || !blocked(i, j);
  for (let i = x - 1; i <= x + w; i++) for (let j = y - 1; j <= y + h; j++) if ((i < x || j < y || i >= x + w || j >= y + h) && free(i, j)) out.push([i, j]);
  return out.sort((a, b) => Math.abs(a[0] - mx) + Math.abs(a[1] - my) - Math.abs(b[0] - mx) - Math.abs(b[1] - my)).slice(0, 6);
}
function arrive() {
  const p = S.me.pending; S.me.pending = null; if (!p) return;
  if (p.tile) { faceTo(p.tile[0], p.tile[1]); doTool(p.tile[0], p.tile[1]); }
  else if (p.act) openAct(p.act);
  else if (p.seat) sitSeat(p.seat);
  else if (p.run) p.run();
}
export function moveMe(dt) {
  if (UI.modalOpen()) { S.me.moving = false; return; }
  let ix = 0, iy = 0;
  if (!typing()) for (const k of keys) { const v = MOVE[k]; if (v) { ix += v[0]; iy += v[1]; } }
  if (ix || iy) { S.me.path = null; S.me.pending = null; UI.cardClose(); if (S.me.po) standUp(); }
  let vx = ix, vy = iy;
  if (!ix && !iy && S.me.path) {
    if (!S.me.path.length) { S.me.path = null; arrive(); }
    else {
      const [tx, ty] = S.me.path[0]; const gx = tx * 16 + 8, gy = ty * 16 + 11, dx = gx - S.me.x, dy = gy - S.me.y, d = Math.hypot(dx, dy);
      if (d <= Math.max(80 * dt, 0.5)) { S.me.x = gx; S.me.y = gy; S.me.path.shift(); if (!S.me.path.length) { S.me.path = null; arrive(); } }
      else { vx = dx / d; vy = dy / d; }
    }
  }
  const moving = !!(vx || vy);
  if (moving) {
    const len = Math.hypot(vx, vy); vx /= len; vy /= len; const sp = 80 * dt, ox = S.me.x, oy = S.me.y;
    tryMove(vx * sp, 0); tryMove(0, vy * sp);
    S.me.dir = Math.abs(vx) > Math.abs(vy) ? (vx < 0 ? 2 : 3) : vy < 0 ? 1 : 0; S.me.anim += dt * 8;
    if (S.me.path && Math.hypot(S.me.x - ox, S.me.y - oy) < sp * 0.2) { S.me.stuck += dt; if (S.me.stuck > 0.4) { S.me.path = null; S.me.pending = null; } } else S.me.stuck = 0;
  } else S.me.anim = 0;
  S.me.moving = moving;
  const [mx, my] = meTile(); const ex = onExit(S.scene, mx, my); if (ex) takeExit(ex); else S.exitFail = null;
}

// ---- 농사 · 말 · 감정 ----------------------------------------------------------
export function setTool(i) { S.tool = clamp(i, 0, TOOLS.length - 1); UI.hotbar(); }
function swing() { const t = performance.now(); S.me.act = { k: S.tool, until: t + 260 }; S.ac = { i: ++S.acId, k: S.tool }; }
export function cursorTile() {
  const h = S.hover; if (h) { const tx = Math.floor(h.x / 16), ty = Math.floor(h.y / 16); if (reachTile(tx, ty)) return [tx, ty]; }
  const [mx, my] = meTile(); const v = DIRV[S.me.dir]; return [mx + v[0], my + v[1]];
}
function doTool(tx, ty) {
  if (S.scene !== SC.f || !inField(tx, ty)) return false;
  if (S.owner !== S.sid) { UI.toast('남의 밭은 구경만 할 수 있어요'); return true; }
  const now = performance.now(); if (now < S.cool) return true; S.cool = now + 200;
  const F = fieldOf(sceneStage(SC.f)), i = (ty - F.y) * F.w + (tx - F.x), t = S.save.farm.t, v = t[i], tool = TOOLS[S.tool], c = tCrop(v);
  const px = tx * 16 + 8, py = ty * 16 + 9;
  faceTo(tx, ty); swing();
  if (tool.k === 'hand') {
    if (ripe(v)) {
      S.save.crops[c]++; const reg = CROPS[c].regrow; t[i] = reg ? mkTile(1, 0, c, CROPS[c].days - reg) : mkTile(1, 0, -1, 0);
      burst(px, py - 6, [PAL.white, PAL.red07, PAL.gold][c], 10, true); float(px, py - 14, CROPS[c].n + ' +1'); farmChanged();
    } else if (c >= 0) UI.toast(CROPS[c].n + ' — ' + (CROPS[c].days - tStage(v)) + '일 더 자라야 해요');
    else if (!tTill(v)) UI.toast('괭이(2)로 땅을 갈아 보세요');
  } else if (tool.k === 'hoe') {
    if (!tTill(v)) { t[i] = mkTile(1, 0, -1, 0); burst(px, py, PAL.brown26, 8, false); farmChanged(); }
    else if (c < 0) UI.toast('이미 갈아 둔 땅이에요 — 씨앗(4 ~ 6)을 심어요');
  } else if (tool.k === 'can') {
    if (!tTill(v)) UI.toast('먼저 괭이로 땅을 갈아요');
    else if (!tWet(v)) { t[i] = v | 2; burst(px, py - 4, PAL.sky, 9, false); farmChanged(); }
  } else if (tool.seed != null) {
    const sd = tool.seed;
    if (!tTill(v)) UI.toast('먼저 괭이로 땅을 갈아요');
    else if (c >= 0) UI.toast('이미 ' + CROPS[c].n + '가 심겨 있어요');
    else if (S.save.seeds[sd] <= 0) UI.toast(CROPS[sd].n + ' 씨앗이 없어요 — 마을 가게에서 사요');
    else { t[i] = mkTile(1, tWet(v), sd, 0); S.save.seeds[sd]--; burst(px, py, PAL.yellow10, 5, false); farmChanged(); UI.hotbar(); }
  }
  return true;
}
// 조작 모드 차례 — 꾸미기 > 놀이(판을 펼쳐 두고 두는 중 — 그 글쇠는 feats/play.js 의 UI.playKey 가 먼저 쓴다. 숫자는 내가 낼 차례에만) > 앉음 > 걷기. Space · E 는
// 꾸미는 동안 보는 쪽 앞 칸의 것을 집거나 든 것을 그 앞에 놓고(의자 앞이어도 앉지 않음), 앉은 동안은 놀이 탁자 맞은편에 사람이 있으면 같이 놀기(청하기
// 카드가 떠 있는 동안은 아무것도 하지 않음), 없으면 일어서고, 서 있으면 밭 · 쓸 거리 · 자리 차례로 앞의 것을 쓴다
// 폭 w · 깊이 h 인 것을 보는 쪽 바로 앞에 둘 왼쪽 위 칸 — 왼쪽 · 위를 볼 때는 내 몸 칸과 겹치지 않게 그만큼 물린다
export function frontSpot(w = 1, h = 1) { const [mx, my] = meTile(), [dx, dy] = DIRV[S.me.dir]; return [mx + (dx < 0 ? -w : dx), my + (dy < 0 ? -h : dy)]; }
const mode = () => (S.deco.on ? 'deco' : S.me.po ? 'sit' : 'walk');
function actFront() {
  const m = mode();
  if (m === 'deco') { S.deco.keys = true; decoClick(...frontSpot()); return; }
  if (m === 'sit') { if (!tableGo()) standUp(); return; }
  const [tx, ty] = cursorTile();
  if (doTool(tx, ty)) return;
  const a = nearestAct(); if (a) { openAct(a.act); return; }
  if (!sitFront()) askParts('space');
}

// ---- 누르기 · 키 --------------------------------------------------------------
function worldAt(cx, cy) {
  const r = cv.getBoundingClientRect();
  return [((cx - r.left) * V.dpr + Math.round(V.camX * V.S)) / V.S, ((cy - r.top) * V.dpr + Math.round(V.camY * V.S)) / V.S];
}
const toWorld = (ev) => worldAt(ev.clientX, ev.clientY);
// 올린 점의 세상 좌표를 지금 카메라로 다시 셈한다 — 꾸미는 동안 걷거나 화면을 밀어도 비친 그림이 마우스 아래에 남게
export function hoverNow() { const h = S.hover; if (h && h.cx !== undefined) [h.x, h.y] = worldAt(h.cx, h.cy); return h; }
// 누르기 판정에 넣는 사람 — 그리기와 같은 차례(이 장면 이웃들 · 맨 끝에 나)와 같은 판정 자세 · 발 점(feats/sit.js spotsOf)
function peopleHere() {
  const people = everyoneHere(), at = spotsOf(people);
  const row = (k, lk, e, o = at(e)) => ({ k, x: o.x, y: o.y, lk, lx: wearOf(e), po: o.po });
  return [...people.map((e) => row(e.peer, e.p.lk, e)), row('me', S.save.look, null)];
}
// 누른 사람 — 내 몸은 바로 위 칸까지 덮으므로, 내가 골렸어도 누른 칸이 내 발 칸이 아니고 쓸 거리 · 출구 · 자리 · 부품이 그린 것이 있으면 나를 빼고 다시 고른다(문 앞에
// 서서 문을, 가게 앞에 서서 가게를 누를 수 있게). 아무것도 없는 칸이면 그대로 나다. 나와 겹쳐 선 이웃(막 들어와 첫 자리에 함께 선 사람들)이 있으면 그 이웃이
// 먼저다 — 나는 맨 끝에 그려져 늘 그 위라, 그러지 않으면 그 이웃을 누를 수 없다
function personAt(wx, wy, tx, ty) {
  const list = peopleHere(), who = pickPerson(list, wx, wy); if (who !== 'me') return who;
  const me = list.pop(), under = pickPerson(list.filter((p) => Math.hypot(p.x - me.x, p.y - me.y) < 8), wx, wy); if (under) return under;
  const [mx, my] = meTile(); if (tx === mx && ty === my) return who;
  return actAt(tx, ty) || onExit(S.scene, tx, ty) || seatAt(tx, ty) || askParts('hit', wx, wy) ? pickPerson(list, wx, wy) : who;
}
// 손가락으로 사람을 눌러 띄운 카드의 「막기」 — 묻지 않고 막는 단추라, 잇달아 누른 손가락이 카드 위에 떨어져도 막히지 않게 연 뒤 이만큼(ms)은 버린다.
// 다른 단추는 ui.js 의 짧은 잠금 그대로다. cardT 는 그 카드를 연 때(마우스 · 글쇠면 0)
const BLOCK_HOLD = 1200;
let cardT = 0;
// 차례 — 꾸미기 · 밭 다음에 사람(사람 카드 — 앉은 채 누르면 앉은 채로 뜬다), 그다음 장면 안 쓸 거리 · 자리 · 부품(press) · 걷기. 부품에는 한 번의 누름에 한 번만 묻는다
export function clickWorld(wx, wy) {
  let asked = false; const tx = Math.floor(wx / 16), ty = Math.floor(wy / 16);
  if (S.deco.on && decoOps()) { decoClick(tx, ty, [wx, wy]); return; }
  if (S.scene === SC.f && inField(tx, ty)) {
    standUp(); // 앉은 채 밭을 누르면 일어서서 도구를 쓴다
    if (reachTile(tx, ty)) { doTool(tx, ty); return; }
    walkTo(around(tx, ty, 1, 1), { tile: [tx, ty] }); return;
  }
  const who = personAt(wx, wy, tx, ty);
  if (who) { cardT = S.ptrType && S.ptrType !== 'mouse' ? performance.now() : 0; UI.card(who, 'stage'); return; }
  // 앉은 동안 — 앉은 칸을 다시 누르면 그대로, 마주 앉은 놀이 탁자를 누르면 Space 와 같고(두는 중이면 아무것도 하지 않는다), 닿는 쓸 거리(가게 · 게시판 …)는 앉은 채로 쓰고, 다른 곳을 누르면 일어서서 간다
  if (mode() === 'sit') {
    const [mx, my] = meTile(); if (tx === mx && ty === my) return;
    if (onTable(wx, wy) && (tableGo() || (UI.playBusy() && acrossFrom()))) return;
    const a = actAt(tx, ty); if (a && actDist(a, mx, my) <= 1) { openAct(a); return; }
    // 쓸 거리도 자리도 없는 칸이면 일어서기 앞에 부품에 묻는다 — 발치의 것은 앉은 채로 만진다
    if (!a && !seatAt(tx, ty)) { asked = true; if (askParts('press', wx, wy)) return; }
    standUp();
  }
  const a = actAt(tx, ty);
  if (a) { const [mx, my] = meTile(); if (actDist(a, mx, my) <= 1) openAct(a); else walkTo(around(a.x, a.y, a.w, a.h), { act: a }); return; }
  // 자리를 누르면 — 닿으면 바로 앉고, 멀면 일어설 칸(없으면 둘레)으로 걸어가 앉는다
  const s = seatAt(tx, ty);
  if (s) { if (reachTile(tx, ty)) sitSeat(s); else walkTo([s.stand, ...around(tx, ty, 1, 1)], { seat: s }); return; }
  if (!asked && askParts('press', wx, wy)) return;
  if (!blocked(tx, ty)) walkTo([[tx, ty]]); else walkTo(around(tx, ty, 1, 1));
}

// ---- 꾸미는 동안의 끌기 -----------------------------------------------------------
// 한 번의 누름은 누를 때 정한 갈래로 뗄 때까지 간다(그사이 화면 밖으로 나가도 — 잡아 둔다)
//   carry 빈손으로 누른 점에 집을 것이 있다 — 누른 순간 집고, 움직임은 그것을 옮기기다. 손가락은 한 칸(세상 점) 넘게 끌었다 떼면 놓고, 마우스는 떼어도 든 채다
//   slide 이미 든 채 눌렀거나, 빈손으로 빈 곳을 눌렀다 — 화면 점 8 넘게 움직이면 화면을 밀고, 아니면 든 것을 뗀 자리에 놓는다. 밀 수 있는 축의 움직임만 센다
//   paint 칸 꾸밈 붓을 들고 눌렀다 — 지나는 칸마다 깐다. 붓이 떨어져도 뗄 때까지는 이 갈래다
// 못 놓는 자리면 든 채다. 판 위에서 떼거나, 누를 때 쥔 것이 그사이 손을 떠났으면(Esc · Del · 다른 창의 판) 놓지 않는다
const SLIP = 8;
let hand = null;
const onStage = (ev) => document.elementFromPoint(ev.clientX, ev.clientY) === cv;
const secondFinger = (ev) => !!hand && hand.id !== ev.pointerId && ev.isPrimary === false;
const dropAt = (at) => decoClick(Math.floor(at[0] / 16), Math.floor(at[1] / 16), at);
function handDown(ev, at) {
  try { cv.setPointerCapture(ev.pointerId); } catch { /* 그사이 뗀 손가락 */ }
  const had = S.deco.hold, kind = had ? (had.tile != null ? 'paint' : 'slide') : dropAt(at) ? 'carry' : 'slide';
  hand = { kind, id: ev.pointerId, ops: decoOps(), hold: S.deco.hold, at, x: ev.clientX, y: ev.clientY, px: ev.clientX, py: ev.clientY, slid: false, tile: null };
  if (kind === 'paint') paintTo(ev);
}
function handMove(ev) {
  const h = hand; if (h.kind === 'paint') { paintTo(ev); return; }
  if (h.kind !== 'slide' || !S.deco.on) return;
  const [px, py] = panAxes(); if (!h.slid && Math.hypot(px ? ev.clientX - h.x : 0, py ? ev.clientY - h.y : 0) <= SLIP) return;
  const k = V.dpr / V.S; S.deco.pan[0] -= (ev.clientX - h.px) * k; S.deco.pan[1] -= (ev.clientY - h.py) * k;
  h.slid = true; h.px = ev.clientX; h.py = ev.clientY; snapCamera();
}
function handUp(ev) {
  const h = hand; hand = null; if (h.kind === 'paint') { h.ops.dragEnd(); return; }
  if (!h.hold || S.deco.hold !== h.hold || !onStage(ev)) return;
  const at = toWorld(ev), far = () => Math.hypot(at[0] - h.at[0], at[1] - h.at[1]) >= 16;
  if (h.kind === 'slide' ? !h.slid : ev.pointerType !== 'mouse' && far()) dropAt(at);
}
// 앞 칸에서 지금 칸까지 네 방향으로 이어 깐다(빨리 그어도 담이 끊기지 않게). 판 뒤의 칸은 깔지 않고, 판에서 나온 칸부터 새로 잇는다
function paintTo(ev) {
  const h = hand, put = (x, y) => { if (S.deco.hold === h.hold) h.ops.drag(x, y); }; if (!onStage(ev)) { h.tile = null; return; }
  const [tx, ty] = toWorld(ev).map((v) => Math.floor(v / 16)); if (!h.tile) { put(tx, ty); h.tile = [tx, ty]; return; }
  let [x, y] = h.tile; const nx = Math.abs(tx - x), ny = Math.abs(ty - y), sx = Math.sign(tx - x), sy = Math.sign(ty - y); h.tile = [tx, ty];
  for (let i = 0, j = 0; i < nx || j < ny; ) { if ((2 * i + 1) * ny < (2 * j + 1) * nx) { i++; x += sx; } else { j++; y += sy; } put(x, y); }
}
// 마우스 · 손가락이 있는 자리를 적고 그 세상 점을 낸다. 글쇠로 하던 꾸미기는 여기서 마우스로 돌아온다
function pointAt(ev) { const [x, y] = toWorld(ev); S.hover = { x, y, cx: ev.clientX, cy: ev.clientY }; S.deco.keys = false; return [x, y]; }
export function bindInput() {
  cv.addEventListener('pointerdown', (ev) => {
    if (ev.button !== 0 || secondFinger(ev)) return; cv.focus({ preventScroll: true }); S.ptrType = ev.pointerType; S.ptrT = performance.now();
    const at = pointAt(ev); hand = null; if (S.deco.on && decoOps()) handDown(ev, at); else clickWorld(...at);
  });
  cv.addEventListener('pointerup', (ev) => { if (hand && hand.id === ev.pointerId) handUp(ev); });
  cv.addEventListener('pointercancel', (ev) => { if (!hand || hand.id !== ev.pointerId) return; const h = hand; hand = null; if (h.kind === 'paint') h.ops.dragEnd(); });
  cv.addEventListener('pointermove', (ev) => { if (secondFinger(ev)) return; if (hand && hand.id === ev.pointerId) handMove(ev); pointAt(ev); });
  // 손가락을 떼면 올린 자리가 없어진다 — 아직 든 것은 뗀 자리에 비쳐 보이게 그 자리를 넘겨준다
  cv.addEventListener('pointerleave', (ev) => {
    if (secondFinger(ev)) return; const h = hoverNow();
    if (S.deco.hold && h && ev.pointerType !== 'mouse' && onStage(ev)) S.deco.hold.last = { x: h.x, y: h.y }; S.hover = null;
  });
  cv.addEventListener('contextmenu', (ev) => ev.preventDefault());
  addEventListener('click', (ev) => {
    const t = ev.target;
    if (cardT && performance.now() - cardT < BLOCK_HOLD && t instanceof Element && t.closest('#stage > #pmenu [data-act="block"]')) { ev.stopImmediatePropagation(); ev.preventDefault(); }
  }, true);
  addEventListener('keydown', (ev) => {
    if (UI.modalOpen()) { if (ev.key === 'Escape') { ev.preventDefault(); UI.close(); } else if (ev.key === 'Tab') UI.trapTab(ev); return; }
    if (typing()) return;
    const tag = ev.target && ev.target.tagName;
    if (tag === 'BUTTON' && (ev.code === 'Space' || ev.code === 'Enter')) return;
    if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
    if (UI.playKey(ev)) return;
    if (UI.talkKey(ev)) return;
    const k = ev.code;
    if (MOVE[k]) { keys.add(k); ev.preventDefault(); }
    else if (k === 'Space' || k === 'KeyE') { ev.preventDefault(); if (!ev.repeat) actFront(); }
    else if (k === 'KeyX') { if (!ev.repeat) toggleSit(); }
    else if (k === 'Enter') { ev.preventDefault(); $('#sayIn').focus(); }
    else if (/^Digit[1-6]$/.test(k)) setTool(+k.slice(5) - 1);
    else if (k === 'KeyR' && S.deco.hold) S.deco.hold.r ^= 1;
    else if ((k === 'Delete' || k === 'Backspace') && S.deco.hold) { ev.preventDefault(); stow(); }
    // Esc 는 맨 위 하나만 — 사람 카드 → 놀이 판 접기 → 들기 취소 → 꾸미기 끔 → 출석 카드. 쓴 Esc 만 막는다 — 닫을 것이 없을 때의 Esc 는 바깥 틀이 받아 떠 있는 판을 닫는다
    else if (k === 'Escape') { if (UI.cardOpen()) { ev.preventDefault(); UI.cardClose(true); } else if (UI.playEsc()) ev.preventDefault(); else if (S.deco.hold) { ev.preventDefault(); cancelHold(); UI.deco(); } else if (S.deco.on) { ev.preventDefault(); setDeco(false); } else if (UI.stampEsc && UI.stampEsc()) ev.preventDefault(); }
  });
  addEventListener('keyup', (ev) => keys.delete(ev.code));
  addEventListener('blur', () => keys.clear());
  // 게임 안 입력은 부모에게 알린다(로그인 늘리기 입력으로 센다) — 5초에 한 번까지
  const poke = () => { const t = performance.now(); if (t - S.actT < 5000) return; S.actT = t; bridgeCall(() => BRIDGE.activity()); };
  for (const type of ['pointerdown', 'keydown', 'wheel']) addEventListener(type, poke, { capture: true, passive: true });
  new ResizeObserver(() => resize()).observe($('#stage'));
  addEventListener('pagehide', onPageHide);
}
// 문서가 닫힌다. 앞뒤로 가기에 쥐이는 때(persisted)는 되살아날 수 있어 듣기를 걷지 않는다 — 걷으면 되살아난 게임이 다른 곳의 판을 못 듣고 낡은 판으로 덮는다
export function onPageHide(ev) { if (S.dirty) writeSave(); if (!ev.persisted) netClose(); }
