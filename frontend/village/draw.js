// Purpose: 텃밭마을 그리기 돌림 — 카메라 · 장면 · 빛 · 이름표 · 말풍선을 그리고, rAF · 느린 타이머 · 숨음과 그 박자의 저장(서버 저장 다리나 이 브라우저) · 하루 넘김을 맡는다.
import { PAL, RAMP, withAlpha } from './palette.js';
import { $, clamp, rand, FONT, dayNow, gameHour, weatherOf, WEATHER_KO, darknessAt, dayLabel, bridgeCall } from './base.js';
import { ctx, lx, ART, BRIDGE, NET, S, TOOLS, SC, cv, V, LC, UI, store, tellAll, tellParts, wearOf } from './state.js';
import { bakeGround, ownerEntry, viewedHouse, everyoneHere, inField, enter, refreshMail, nearestAct, restage, solidHouse, visitFarm } from './scenes.js';
import { drawFarm, farmLights, homeFront } from './scenes/farm.js';
import { drawRoom, roomLights } from './scenes/house.js';
import { netTick, forgetHeard, nameOf, myName, emote, ownerDue } from './net.js';
import { keys, unstick, moveMe, cursorTile, hoverNow } from './input.js';
import { personSprite, bakeTurn } from './art/people.js';
import { shadowSprite } from './art/kit.js';
import { SIZE, mailSprite } from './art/objects.js';
import { decoOps, keepHold, letGo } from './feats/deco.js';
import { spotsOf, swayOf } from './feats/sit.js';
import { dmSaved, dmTick } from './feats/dm.js';
import { playFrame, playSaved, playTick, tableMate } from './feats/play.js';
import { petSpread, petTags } from './feats/pet.js';
import { growDay } from './rules/farm.js';
import { fixSave, SAVE_PREFIX, openSave, parseSave, saveText, genOf, nextGen, saveStep, pullStep } from './rules/save.js';
import { VILLAGE, FARM_WAYS } from './rules/stages.js';
import { joinSave, sendFarm, sendHouse, splitSave } from './rules/wide.js';
import { herdDays } from './rules/herd.js';
import { PERSON, personBox, lookFrom } from './rules/look.js';
import { SWING } from './rules/pose.js';
import { stampSaved, stampTick } from './feats/stamp.js';
import { daysAhead } from './rules/econ.js';
import { today } from './base.js';

export { furnDrawn } from './scenes/house.js';

// ---- 그리기 ----------------------------------------------------------------
export function resize() {
  const r = cv.getBoundingClientRect(); V.dpr = Math.min(window.devicePixelRatio || 1, 2);
  V.cw = Math.max(1, Math.round(r.width * V.dpr)); V.ch = Math.max(1, Math.round(r.height * V.dpr));
  cv.width = V.cw; cv.height = V.ch;
  const css = clamp(Math.floor(Math.min(r.width / 300, r.height / 190)), 2, 4);
  V.S = Math.max(2, Math.round(css * V.dpr));
  LC.width = Math.ceil(V.cw / 4); LC.height = Math.ceil(V.ch / 4);
  measureInsets(); snapCamera();
}
// 아래 띠(말하기 · 도구)와 펼친 꾸미기 판, 꾸미는 동안 오른쪽에 편 놀이 판이 가리는 만큼을 빼고 그 나머지 가운데에 장면을 둔다
export function measureInsets() {
  const st = $('#stage').getBoundingClientRect(); let top = st.bottom, right = st.left, left = st.right;
  for (const id of ['#hotbar', '#sayForm']) { const r = $(id).getBoundingClientRect(); if (r.height) top = Math.min(top, r.top); }
  $('#stage').style.setProperty('--botH', Math.max(0, st.bottom - top) + 'px');
  // 좁은 화면에서 펼친 놀이 판은 아래 띠 자리에 붙는다(띠는 걷힌다)
  const p = $('#play'); if (!p.hidden && matchMedia('(max-width:700px)').matches) top = Math.min(top, p.getBoundingClientRect().top);
  // 꾸미는 동안 넓은 창에서 오른쪽에 펼친 놀이 판은 그만큼 왼쪽으로
  else if (!p.hidden && S.deco.on) { const r = p.getBoundingClientRect(); if (r.width && r.left > st.left + st.width / 2) left = Math.min(left, r.left - 8); }
  // 펼친 꾸미기 판은 좁은 화면에서 폭을 다 차지해 아래 띠 위에 붙고(그만큼 위로), 넓거나 낮으면 왼쪽에 선다(그만큼 오른쪽으로)
  const d = $('#deco');
  if (!d.hidden && d.classList.contains('open')) { const r = d.getBoundingClientRect(); if (st.right - r.right < 24) top = Math.min(top, r.top); else right = Math.max(right, r.right + 8); }
  const k = V.dpr / V.S; V.insB = Math.max(0, st.bottom - top) * k; V.insL = Math.max(0, right - st.left) * k; V.insR = Math.max(0, st.right - left) * k;
  cv.dataset.ins = V.insL.toFixed(2) + ',' + V.insB.toFixed(2);
}
// 벽 줄 ~ 문 앞 줄(왼쪽 · 오른쪽 벽 사이)은 장면의 양 끝 한 칸씩을 뺀 n - 2 칸이다 — 가장자리 칸이 반 넘게 보이면 방이 들어온 것으로 친다
const roomFits = (n, room) => room >= (n - 3) * 16;
// 판 · 띠에 가리지 않은 창의 크기(세상 점)
const openView = () => [Math.max(16, V.cw / V.S - V.insL - V.insR), Math.max(16, V.ch / V.S - V.insB)];
// 꾸미는 동안 화면을 밀 수 있는 축 [가로, 세로] — 땅이나 방이 창에 다 들어온 축은 밀 데가 없다
export function panAxes() {
  const sc = S.scene, [aw, ah] = openView(), can = (n, room) => S.deco.on && n * 16 > room && !(sc === SC.h && roomFits(n, room));
  return [can(sc.w, aw), can(sc.h, ah)];
}
function camTarget() {
  const sc = S.scene; V.vw = V.cw / V.S; V.vh = V.ch / V.S; const W = sc.w * 16, H = sc.h * 16, [aw, ah] = openView();
  // 꾸미는 동안은 사람 대신 방 안(벽 줄 ~ 문 앞 줄) 가운데를 본다 — 누르는 대로 놓이니 카메라가 따라 움직일 일이 없어서. 방이 다 안 들어오면
  // 걷는 대로 나를 따라간다. 벽 줄은 맨 위 다음 줄, 문 앞 줄은 맨 아래 앞 줄이라 그 가운데는 장면 높이의 가운데다(+12 는 아래 ty 가 빼는 발 자리 몫).
  // 벽에 건 그림은 벽 줄 위로 반 칸 솟는다 — 그 위 끝이 잘리는 낮은 창에서는 잘리는 만큼(많아야 4점, 위아래가 똑같이 잘리는 데까지) 올려 본다
  const deco = S.deco.on && sc === SC.h, fx = deco && roomFits(sc.w, aw) ? sc.w * 8 : S.me.x, fy = deco && roomFits(sc.h, ah) ? sc.h * 8 + 12 - clamp((sc.h * 16 - 16 - ah) / 2, 0, 4) : S.me.y;
  const tx = W > aw ? clamp(fx - V.insL - aw / 2, -V.insL, W - V.vw + V.insR) : (W - aw) / 2 - V.insL;
  const ty = H > ah ? clamp(fy - 12 - ah / 2, 0, H - ah) : (H - ah) / 2;
  // 꾸미는 동안 민 만큼 더 — 끝에서 자르고 자른 값을 되적는다(끝을 넘겨 끈 몫이 쌓이면 되돌려 끌 때 한참 안 움직인다)
  const pan = S.deco.pan, [px, py] = panAxes(), x = px ? clamp(tx + pan[0], -V.insL, W - V.vw + V.insR) : tx, y = py ? clamp(ty + pan[1], 0, H - ah) : ty;
  pan[0] = x - tx; pan[1] = y - ty;
  return [x, y];
}
export function snapCamera() { if (!S.scene) return; const [x, y] = camTarget(); V.camX = x; V.camY = y; }
const toScreen = (wx, wy) => [(wx - V.camX) * V.S, (wy - V.camY) * V.S];
function frameOf(e) { return e.m || e.moving ? [1, 0, 2, 0][Math.floor(e.anim || 0) % 4] : 0; }
const FACE_DX = [0, 0, -12, 12], FACE_DY = [5, -19, -6, -6];
// 머리 위 글(이름표 · 말풍선 · 감정)을 올릴 만큼 — 귀 · 모자 높이, 앉으면 머리를 내린 만큼 내린다. 옆 사람과 겹친 이름표를 올렸으면 셋 다 그만큼 더(spreadTags)
const headUp = (e, po) => personBox(e ? e.p.lk : S.save.look, wearOf(e), po).up;
const upOf = (e, po) => headUp(e, po) + ((e && e.rise) || 0);

// 발 점 (x, y) 에 선 사람의 얼굴이 물건 o 뒤에 드는가 — 비쳐 보이는 물건(see)이 사람보다 앞에 그려질 때만. 얼굴 가운데가 그림 폭에서 양 끝 pad 를 뺀
// 안에 있고, 위 끝보다 내려오고, 밑동(맨 아래 12점)보다는 위일 때다. up 은 발 점에서 얼굴까지(사람 17 — 키 낮은 동물은 그 몸 가운데)
export function hidesFace(o, x, y, up = 17) {
  const pad = o.pad || 0, fx = x - o.x, fy = y - up - o.y;
  return !!o.see && o.sy > y && fx > pad && fx < o.spr.width - pad && fy >= 0 && fy < o.spr.height - 12;
}
// 뒤에 사람이 들면 그 물건만 see 까지 서서히 옅어진다(사람이 나가면 되돌아온다)
let fadeT = 0;
function seeAlpha(o, spots, k) { o.fade += ((spots.some((p) => hidesFace(o, p.x, p.y, p.up)) ? o.see : 1) - o.fade) * k; return o.fade > 0.99 ? 1 : o.fade; }

function draw(t) {
  const sc = S.scene; const Sx = V.S; bakeTurn();
  ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.imageSmoothingEnabled = false;
  ctx.fillStyle = sc.indoor ? PAL.indoorBg : PAL.outdoorBg; ctx.fillRect(0, 0, V.cw, V.ch);
  const ox = Math.round(V.camX * Sx), oy = Math.round(V.camY * Sx);
  ctx.setTransform(Sx, 0, 0, Sx, -ox, -oy);
  const house = sc.indoor ? viewedHouse() || { w: 0, f: 0, items: [] } : null;
  const wf = Math.floor(t / 420) % 3;
  ctx.drawImage(bakeGround(sc, sc.indoor ? 0 : wf, house ? [house.w, house.f] : null), 0, 0);
  tellParts('under', ctx, sc, t);
  const vx0 = V.camX - 48, vx1 = V.camX + V.vw + 48, vy0 = V.camY - 64, vy1 = V.camY + V.vh + 64;
  const vis = (x, y) => x > vx0 && x < vx1 && y > vy0 && y < vy1;
  // 물건은 그림 상자가 화면에 걸치는 동안 그린다(4점은 그림 밖으로 나온 그림자 몫)
  const inView = (o) => o.x + o.spr.width > V.camX - 4 && o.x < V.camX + V.vw + 4 && o.y + o.spr.height > V.camY - 4 && o.y < V.camY + V.vh + 4;
  // L 에 넣는 차례 — 작물 · 울타리 · 가구 · 장면 물건 · 우편함 · 사람 · 부품의 것. 같은 줄(sy)에 선 것은 먼저 넣은 것이 뒤에 그려진다
  const L = [], shadows = [], feet = [], rain = isRaining();
  if (sc === SC.f) drawFarm(ctx, sc, L, shadows, rain);
  if (house) drawRoom(ctx, house, L);
  for (const q of sc.objs) {
    if (sc === SC.f && S.farmOver.free.has(q.at)) continue; // 걷힌 칸의 물건
    const o = q.kind === 'house' ? homeFront(q) : q;
    if (inView(o)) { L.push(o); if (o.sh) shadows.push(o.sh); if (o.feet) feet.push(...o.feet); }
  }
  if (sc === SC.v) for (const mb of S.mail) { L.push({ sy: mb.y * 16 + 13, spr: mailSprite(mb.col), x: mb.x * 16, y: mb.y * 16 + 17 - SIZE.mail[1] }); shadows.push([mb.x * 16 + 8, mb.y * 16 + 14, 4, 1]); }
  // 사람
  const people = everyoneHere(), at = spotsOf(people);
  for (const e of people) { const o = at(e); if (vis(o.x, o.y)) { L.push({ sy: o.y0, who: e }); shadows.push([o.x, o.y0 - 1, 5, 2]); } }
  L.push({ sy: S.me.y, who: null }); shadows.push([S.me.x, S.me.y - 1, 5, 2]);
  tellParts('list', L, shadows, t, people, at);
  // 발이 여럿인 물건(그네) — 앉은 사람의 그림자가 이미 있는 자리는 뺀다
  for (const f of feet) if (!shadows.some((q) => q[0] === f[0] && q[1] === f[1])) shadows.push(f);
  for (const [x, y, rx, ry] of shadows) ctx.drawImage(shadowSprite(rx, ry), Math.round(x) - rx - 1, Math.round(y) - ry - 1);
  L.sort((a, b) => a.sy - b.sy); S.drawn = L.length;
  // 비쳐 보이는 물건을 옅게 하는 점 — 사람의 발 점과, 부품이 그린 것 가운데 face([발 x, 발 y, 얼굴까지 높이])를 단 것(강아지 · 고양이)
  const spots = [...[null, ...people].map(at), ...L.filter((d) => d.face).map(({ face: [x, y, up] }) => ({ x, y, up }))], ease = 1 - Math.exp(-clamp(t - fadeT, 0, 100) / 80); fadeT = t;
  const act = actHint(at(null)); spreadTags(people, at, ease, act);
  for (const d of L) {
    if (d.who !== undefined) { drawPerson(d.who, t, at(d.who)); continue; }
    ctx.globalAlpha = d.see ? seeAlpha(d, spots, ease) : 1;
    ctx.drawImage(d.spr, Math.round(d.x), Math.round(d.y)); ctx.globalAlpha = 1;
    const k = ACT_KINDS[d.kind]; if (k && k.draw) k.draw(d, t);
    if (d.glow && Math.floor(t / 500) % 2) { ctx.fillStyle = PAL.sparkle; ctx.fillRect(d.x + 14, d.y + 14, 1, 1); ctx.fillRect(d.x + 3, d.y + 20, 1, 1); }
  }
  // 손에 든 칸 · 꾸미기 그림자
  drawCursor(sc, t);
  // 튀는 알갱이
  for (const p of S.fx) { ctx.globalAlpha = clamp(p.life / p.max, 0, 1); ctx.fillStyle = p.col; ctx.fillRect(Math.round(p.x), Math.round(p.y), p.s, p.s); }
  ctx.globalAlpha = 1;
  tellParts('over', ctx, t);
  // 머리 위 한 자리 — 감정, 없으면 내게 1:1 을 보낸 사람의 편지 표(내 화면에만)
  for (const e of [null, ...people]) { const o = e || S.me, w = at(e), emo = o.emo && o.emo.until > t ? o.emo : o.mail > t ? { k: 'mail', until: o.mail } : null; if (emo) { const x = Math.round(w.x - 8), y = Math.round(w.y - 46 - upOf(e, w.po) - Math.sin((emo.until - t) / 150) * 1.5); ctx.fillStyle = PAL.bubble; ctx.fillRect(x, y, 16, 15); ctx.fillRect(x + 6, y + 15, 4, 2); ctx.fillStyle = PAL.outline; ctx.fillRect(x, y - 1, 16, 1); ctx.fillRect(x, y + 15, 6, 1); ctx.fillRect(x + 10, y + 15, 6, 1); ctx.fillRect(x - 1, y, 1, 15); ctx.fillRect(x + 16, y, 1, 15); ctx.drawImage(ART.emo[emo.k], x - 1, y - 1); } }
  // 화면 좌표로: 빛 · 비 · 이름 · 말풍선
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  drawWeatherLight(sc, house, t, rain);
  drawLabels(people, t, at, act);
}
function drawPerson(e, t, o) {
  const me = !e; const p = me ? null : e.p;
  const x = Math.round(o.x), y = Math.round(o.y);
  const lk = me ? S.save.look : p.lk, dir = me ? S.me.dir : p.d;
  const fr = me ? frameOf(S.me) : p.m ? [1, 0, 2, 0][Math.floor(t / 120) % 4] : 0;
  ctx.drawImage(personSprite(lk, dir, fr, o.po, wearOf(e)), x - PERSON.ox, y - PERSON.oy);
  const act = me ? S.me.act : e.act;
  if (act && act.until > t) {
    const k = TOOLS[act.k].k; const ic = ART.icon[k]; const sw = Math.sin(((act.until - t) / 260) * Math.PI) * 3;
    ctx.drawImage(ic, x - 6 + FACE_DX[dir] * 0.7, y - 16 + FACE_DY[dir] * 0.35 - sw, 12, 12);
  }
}
// ---- 물건 동작 표 -------------------------------------------------------------
// 물건 갈래(kind)마다 — open(a): 장면 쓸 거리(acts)를 쓰면(Space · 누르기) 하는 일, draw(o, t): 장면 물건(objs)의 구운 그림 위에 더 그리는 움직임 · 글.
// 나무(비쳐 보임) · 집처럼 표에 없는 갈래는 구운 그림만 그린다
export const ACT_KINDS = {
  shop: { open: () => UI.shop() },
  board: { open: () => UI.board() },
  bin: { open: () => UI.bin() },
  mail: { open: ({ mb }) => { if (mb.sid === S.sid) enter('f:' + S.sid, ...FARM_WAYS.fromVillage); else visitFarm(mb.sid, mb.ent); } },
  bed: { open: (a) => openBed(a) },
  fountain: { draw: (o, t) => drawSpray(o, t) },
  swing: { draw: (o) => drawSwing(o) },
  sign: { draw: (o) => drawSign(o) },
};
// 화단 — 꽃잎 여섯이 날리고 내 감정 「좋아요」 를 낸다(이웃에게도 보인다). 한 번 하면 1.5초 동안은 다시 하지 않는다
const BED_WAIT = 1500;
let bedT = -1e9;
function openBed(a) {
  const now = performance.now(); if (now - bedT < BED_WAIT) return; bedT = now;
  for (let i = 0; i < 6; i++) burst((a.x + ((i + 0.5) * a.w) / 6) * 16, a.y * 16 + 2, [RAMP.blossom[2], RAMP.coin[3], RAMP.apple[3]][i % 3], 1, true);
  emote('heart');
}
// 그네의 쇠줄 · 앉는 판 — 틀의 가로대(맨 위)에서 흔들린 자리까지. 앉은 사람도 같은 만큼 옮겨 그린다(feats/sit.js spotsOf)
function drawSwing(o) {
  const spr = ART.swingSeat, w = spr.width, top = o.y + 6;
  for (const s of o.seats) { const n = s.py + 4 + swayOf(s) - top; ctx.drawImage(spr, 0, spr.height - n, w, n, s.px - w / 2, top, w, n); }
}
// 표지판 글 — 우리 글이라 그대로 쓴다. 판 그림 위 가운데
function drawSign(o) {
  ctx.font = `700 8px ${FONT}`; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillStyle = RAMP.bark[0];
  ctx.fillText(o.text, o.x + o.spr.width / 2, o.y + 9.5);
}
function drawSpray(d, t) {
  const cx = d.x + 33, top = d.y + 6;
  for (let k = 0; k < 14; k++) {
    const ph = ((t / 1100) + k / 14) % 1, side = k % 2 ? 1 : -1, sp = 8 + (k % 5) * 3;
    const x = cx + side * ph * sp, y = top + ph * -6 + ph * ph * (sp > 12 ? 38 : 20); // 가까운 것은 큰 받침에, 먼 것은 아래 물에 떨어진다
    ctx.fillStyle = k % 3 ? PAL.blue25 : PAL.white; ctx.fillRect(Math.round(x), Math.round(y), 1, 1);
  }
}
function drawCursor(sc, t) {
  const ops = S.deco.on && decoOps(); if (ops) { ops.cursor(ctx, sc, t); return; }
  if (sc === SC.f && S.owner === S.sid) {
    const [tx, ty] = cursorTile(); if (!inField(tx, ty)) return;
    const a = 0.55 + 0.35 * Math.sin(t / 180);
    ctx.strokeStyle = withAlpha(PAL.white, a); ctx.lineWidth = 1; ctx.strokeRect(tx * 16 + 0.5, ty * 16 + 0.5, 15, 15);
  }
}
function isRaining() { return weatherOf(dayNow()) === 'rain'; }
function lightsNow(sc, house) {
  const out = sc === SC.f ? farmLights(sc) : sc.lights.slice();
  tellParts('lights', out);
  if (house) roomLights(house, out);
  out.push([S.me.x, S.me.y - 12, sc.indoor ? 26 : 30]);
  return out;
}
function drawWeatherLight(sc, house, t, rain) {
  const hr = gameHour(); let dark = darknessAt(hr);
  if (sc.indoor) dark *= 0.55;
  if (!sc.indoor && hr > 16.5 && hr < 19.5) { const k = 1 - Math.abs(hr - 18) / 1.5; ctx.fillStyle = withAlpha(PAL.dusk, 0.13 * k); ctx.fillRect(0, 0, V.cw, V.ch); }
  if (rain && !sc.indoor) { ctx.fillStyle = PAL.rainVeil; ctx.fillRect(0, 0, V.cw, V.ch); }
  if (dark > 0.01) {
    const w = LC.width, h = LC.height, lights = lightsNow(sc, house);
    lx.globalCompositeOperation = 'source-over'; lx.clearRect(0, 0, w, h);
    lx.fillStyle = withAlpha(PAL.night, dark); lx.fillRect(0, 0, w, h);
    lx.globalCompositeOperation = 'destination-out';
    for (const [wx, wy, r] of lights) {
      const [sx, sy] = toScreen(wx, wy); const qx = sx / 4, qy = sy / 4, rr = (r * V.S / 4) * (1 + 0.04 * Math.sin(t / 260 + wx));
      if (qx < -rr || qy < -rr || qx > w + rr || qy > h + rr) continue;
      const g = lx.createRadialGradient(qx, qy, 0, qx, qy, rr); g.addColorStop(0, PAL.maskFull); g.addColorStop(0.55, PAL.maskSoft); g.addColorStop(1, PAL.maskNone);
      lx.fillStyle = g; lx.fillRect(qx - rr, qy - rr, rr * 2, rr * 2);
    }
    lx.globalCompositeOperation = 'source-over';
    ctx.imageSmoothingEnabled = true; ctx.drawImage(LC, 0, 0, V.cw, V.ch); ctx.imageSmoothingEnabled = false;
    ctx.globalCompositeOperation = 'lighter';
    for (const [wx, wy, r] of lights) {
      const [sx, sy] = toScreen(wx, wy); const rr = r * V.S * 0.55; if (sx < -rr || sy < -rr || sx > V.cw + rr || sy > V.ch + rr) continue;
      const g = ctx.createRadialGradient(sx, sy, 0, sx, sy, rr); g.addColorStop(0, withAlpha(PAL.lampLight, 0.22 * dark)); g.addColorStop(1, withAlpha(PAL.lampLight, 0));
      ctx.fillStyle = g; ctx.fillRect(sx - rr, sy - rr, rr * 2, rr * 2);
    }
    ctx.globalCompositeOperation = 'source-over';
  }
  if (rain && !sc.indoor && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    ctx.strokeStyle = PAL.rainStreak; ctx.lineWidth = Math.max(1, V.dpr); ctx.beginPath();
    const n = Math.floor((V.cw * V.ch) / 9000), L2 = 9 * V.dpr;
    for (let i = 0; i < n; i++) { const sp = 0.55 + ((i * 37) % 10) / 20; const x = (i * 193.7 + t * 0.06 * sp) % (V.cw + 40) - 20; const y = (i * 91.3 + t * 0.6 * sp) % (V.ch + 20) - 10; ctx.moveTo(x, y); ctx.lineTo(x - 2 * V.dpr, y + L2); }
    ctx.stroke();
  }
}
function wrapText(text, maxW) {
  const out = []; let line = '', over = false;
  const push = (l) => { if (out.length < 3) out.push(l); else over = true; };
  for (const word of text.split(/\s+/).filter(Boolean)) {
    const nl = line ? line + ' ' + word : word;
    if (ctx.measureText(nl).width <= maxW) { line = nl; continue; }
    if (line) { push(line); line = ''; }
    if (ctx.measureText(word).width <= maxW) { line = word; continue; }
    for (const ch of word) { const n2 = line + ch; if (ctx.measureText(n2).width > maxW && line) { push(line); line = ch; } else line = n2; }
  }
  if (line) push(line);
  if (over) out[2] = out[2].slice(0, -1) + '…';
  return out;
}
function rrect(x, y, w, h, r) { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); }
// 이름표 치수(화면 점) — 높이 · 양옆 여백 합 · 이름표끼리와 화면 끝에서 띄움 · 이웃 이름표를 올리는 끝
const TAG = { h: 18, pad: 10, gap: 1, edge: 4, most: 80 };
const tagFont = () => `700 ${13 * V.dpr}px ${FONT}`;
// 놀이 탁자에 마주 앉았으면 내 이름표 위에 서는 안내 — [글, 장면 점 x, y](아니면 null). my 는 내 자리(at(null))
const playHint = (my) => (tableMate() ? ['같이 놀기 · Space', my.x, my.y0 - 45 - headUp(null, my.po)] : null);
// 이름표 상자(캔버스 점 — 가운데 x · y, rawX · rawY 는 당기기 앞). 화면 가장자리에 걸친 것만 안으로 당긴다 — 멀리 화면 밖에 있는 사람 이름은 없다(null)
function tagBox(name, wx, wy) {
  const d = V.dpr, [rawX, rawY] = toScreen(wx, wy), w = ctx.measureText(name).width + TAG.pad * d, h = TAG.h * d, edge = TAG.edge * d;
  if (rawX < -w / 2 || rawX > V.cw + w / 2 || rawY < -40 * V.S || rawY > V.ch + h) return null;
  return { x: clamp(rawX, w / 2 + edge, V.cw - w / 2 - edge), y: clamp(rawY, h / 2 + edge, V.ch - h / 2 - edge), rawX, rawY, w, h };
}
// 가까운 쓸 거리 안내 — [글, 장면 점 x, y, 올렸나](없으면 null). 물건 위 끝에 서되, 그 자리가 내 이름표를 덮으면(물건 대각선 아래 칸) 놀이 탁자의 안내처럼 내 이름표
// 위로 올린다 — 올린 것은 이웃 이름표가 비킨다(spreadTags). 화면 위 끝이라 올려도 덮으면 제자리
function actHint(my) {
  const a = nearestAct(); if (!a) return null;
  const text = a.label + ' · Space', [x, y] = a.pt; ctx.font = tagFont();
  const mine = tagBox(myName(), my.x, my.y - 33 - upOf(null, my.po)), up = my.y0 - 45 - headUp(null, my.po);
  const hits = (b) => !!(mine && b) && Math.abs(mine.x - b.x) < (mine.w + b.w) / 2 && Math.abs(mine.y - b.y) < (mine.h + b.h) / 2;
  return hits(tagBox(text, x, y)) && !hits(tagBox(text, x, up)) ? [text, x, up, true] : [text, x, y, false];
}
// 겹친 이름표를 벌린다 — 내 이름표(놀이 탁자의 안내 글도)는 제자리이고, 이웃은 앞에 선 사람부터 자리를 잡아 겹친 이름표 바로 위로 올라간다(rise — 장면 점,
// 말풍선 · 감정도 함께).
// 화면 위 끝이라 못 올라가면 겹친 이름표의 가까운 옆(막혔으면 반대쪽)으로 비키고(aside), 한곳에 많이 뭉쳐 둘 다 안 되면 제자리다. 옮길 때는 서서히 간다.
// 그네에 앉은 사람은 쉬는 줄에서 재고 흔들리는 폭까지 상자로 쳐서, 흔들리는 동안 이름표가 오르내리지 않는다. 사람을 다 놓은 뒤 쓰다듬은 동물의 이름 · 하트도
// 같은 셈으로 놓는다(feats/pet.js petSpread — 사람 이름표는 그 때문에 움직이지 않는다)
function spreadTags(people, at, ease, act) {
  const d = V.dpr, gap = TAG.gap * d, edge = TAG.edge * d; ctx.font = tagFont();
  const boxOf = (e) => { const o = at(e), b = tagBox(e ? nameOf(e) : myName(), o.x, o.y0 - 33 - headUp(e, o.po)); if (b && o.swings) b.h += 2 * SWING.px * V.S; return b && { ...b, e }; };
  const hint = playHint(at(null)), taken = [boxOf(null), hint && tagBox(...hint), act && act[3] && tagBox(act[0], act[1], act[2])].filter(Boolean);
  const hitBy = (b, x, y) => taken.find((r) => Math.abs(r.x - x) < (r.w + b.w) / 2 && Math.abs(r.y - y) < (r.h + b.h) / 2);
  const glide = (v, to) => (v === undefined || Math.abs(to - v) < 0.1 ? to : v + (to - v) * ease);
  // 상자 하나의 자리 [x, y](캔버스 점 가운데) — 잡은 자리는 다음 상자가 비킨다
  const place = (b) => {
    const first = hitBy(b, b.x, b.y); let { x, y } = b;
    for (let hit = first; hit; hit = hitBy(b, x, y)) {
      y = hit.y - (hit.h + b.h) / 2 - gap; if (y - b.h / 2 >= edge && b.y - y <= TAG.most * d) continue;
      y = b.y; const far = (b.x < first.x ? -1 : 1) * ((first.w + b.w) / 2 + gap);
      x = [first.x + far, first.x - far].find((v) => v - b.w / 2 >= edge && v + b.w / 2 <= V.cw - edge && !hitBy(b, v, y)) ?? b.x;
      break;
    }
    taken.push({ ...b, x, y }); return [x, y];
  };
  for (const b of people.map(boxOf).filter(Boolean).sort((p, q) => q.y - p.y)) {
    const [x, y] = place(b);
    b.e.rise = glide(b.e.rise, y === b.y ? 0 : (b.rawY - y) / V.S); b.e.aside = glide(b.e.aside, x === b.x ? 0 : (x - b.rawX) / V.S);
  }
  petSpread(tagBox, place, glide);
}
function drawLabels(people, t, at, act) {
  const d = V.dpr; const near = (x, y, r) => Math.hypot(x - S.me.x, y - S.me.y) < r;
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  // 이름표
  ctx.font = tagFont();
  const tag = (name, wx, wy, col, dim) => {
    const b = tagBox(name, wx, wy); if (!b) return null; const { x: sx, y: sy, w, h } = b;
    ctx.globalAlpha = dim ? 0.8 : 1; ctx.fillStyle = PAL.tagBack; rrect(sx - w / 2, sy - h / 2, w, h, 6 * d); ctx.fill();
    ctx.fillStyle = col; ctx.fillText(name, sx, sy + d); ctx.globalAlpha = 1; return b;
  };
  for (const e of people) { const o = at(e); tag(nameOf(e), o.x + (e.aside || 0), o.y - 33 - upOf(e, o.po), PAL.nameTag, false); }
  const my = at(null); tag(myName(), my.x, my.y - 33 - upOf(null, my.po), PAL.gold, false);
  petTags(tag); // 쓰다듬은 동물의 이름 · 하트(feats/pet.js — 막은 사람의 것은 없다 · 자리는 spreadTags 가 벌린 대로)
  if (S.scene === SC.v) for (const mb of S.mail) if (near(mb.x * 16 + 8, mb.y * 16, 16 * 3.2)) tag(mb.label, mb.x * 16 + 8, mb.y * 16 - 8, PAL.inkLight, false);
  // 가까운 것 안내
  if (act) tag(act[0], act[1], act[2], PAL.white, false);
  const hint = playHint(my); if (hint) tag(...hint, PAL.white, false);
  // 말풍선
  ctx.font = `${15 * d}px ${FONT}`;
  const bub = (o, wx, fy, up) => {
    if (!o.bubble || o.bubble.until < t) return;
    const lines = wrapText(o.bubble.m, 170 * d); const lh = 19 * d; let w = 0; for (const l of lines) w = Math.max(w, ctx.measureText(l).width);
    w += 18 * d; const h = lines.length * lh + 12 * d; const [sx1, sy0] = toScreen(wx, fy - 44 - up);
    if (sx1 < -w / 2 || sx1 > V.cw + w / 2 || sy0 < -44 * V.S || sy0 > V.ch + h) return; // 화면 밖 사람의 말풍선은 그리지 않는다(대화창에는 남음)
    const sx = clamp(sx1, w / 2 + 4 * d, V.cw - w / 2 - 4 * d);
    // 위가 모자라면 발밑에 꼬리 없이 — 머리와 이름표를 가리지 않게
    const below = sy0 - h < 4 * d, sy = below ? sy0 + (52 + up) * V.S : sy0 - h;
    const fade = clamp((o.bubble.until - t) / 400, 0, 1); ctx.globalAlpha = fade;
    ctx.fillStyle = PAL.bubble; ctx.strokeStyle = PAL.outline; ctx.lineWidth = 2 * d; rrect(sx - w / 2, sy, w, h, 9 * d); ctx.fill(); ctx.stroke();
    if (!below) {
      ctx.beginPath(); ctx.moveTo(sx - 6 * d, sy + h - 1); ctx.lineTo(sx, sy + h + 8 * d); ctx.lineTo(sx + 6 * d, sy + h - 1); ctx.fill(); ctx.stroke();
      ctx.fillStyle = PAL.bubble; ctx.fillRect(sx - 5 * d, sy + h - 3 * d, 10 * d, 3 * d);
    }
    ctx.fillStyle = PAL.outline; lines.forEach((l, i) => ctx.fillText(l, sx, sy + 6 * d + lh * i + lh / 2 + d));
    ctx.globalAlpha = 1;
  };
  for (const e of people) { const o = at(e); bub(e, o.x, o.y, upOf(e, o.po)); }
  bub(S.me, my.x, my.y, upOf(null, my.po));
  // 떠오르는 글
  ctx.font = `700 ${16 * d}px ${FONT}`;
  for (const f of S.floats) { const k = (t - f.t0) / 1300; if (k > 1) continue; const [sx, sy] = toScreen(f.x, f.y - k * 18); ctx.globalAlpha = 1 - k * k; ctx.fillStyle = PAL.outline; ctx.fillText(f.text, sx + d, sy + d); ctx.fillStyle = f.col; ctx.fillText(f.text, sx, sy); }
  ctx.globalAlpha = 1;
}
export function burst(x, y, col, n, up) { for (let i = 0; i < n; i++) S.fx.push({ x: x + (rand() - 0.5) * 8, y: y + (rand() - 0.5) * 4, vx: (rand() - 0.5) * 50, vy: -rand() * (up ? 70 : 40) - 10, g: 160, life: 0.5 + rand() * 0.4, max: 0.9, col, s: rand() < 0.3 ? 2 : 1 }); }
export function float(x, y, text, col) { S.floats.push({ x, y, text, col: col || PAL.gold, t0: performance.now() }); }
function stepFx(dt) {
  for (const p of S.fx) { p.vy += p.g * dt; p.x += p.vx * dt; p.y += p.vy * dt; p.life -= dt; }
  S.fx = S.fx.filter((p) => p.life > 0); const t = performance.now(); S.floats = S.floats.filter((f) => t - f.t0 < 1300);
}

// ---- 저장: 서버(다리의 store)나 이 브라우저에 남기기 · 다른 곳 · 다른 창의 판 불러오기 ------
// 다리에 서버 저장이 있으면(S.srv) 판을 다리에서 읽고 다리에만 적는다 — 보내기 · 사본 · 번호 · 창 옮김은 바깥 화면(store.ts)이 맡는다. 적을 때 사람이
// 손댄 바뀜인지(S.hand)를 함께 준다: 날 넘김만으로는 서버의 판을 바꾸지 않는다. 서버에 판이 없으면 이 브라우저의 v2 · v1 을 읽어 옮기고(손댄 것으로 친다),
// 그것도 없으면 새 판으로 시작하되(모습은 별명에서) 손대기 전에는 어디에도 남기지 않는다. 아래 v2 쓰기 · gen 견주기는 서버 저장이 없을 때만이다.
// 저장은 이 브라우저에 사람별 열쇠 하나(v2 — tbm.save.v2:<saveKey>)로(앞사람의 농장이 뜨지 않게). 열쇠는 부모가 신원에서 지은 saveKey.
// 처음 열 때 v2 가 없거나 못 읽으면 옛 판의 v1 열쇠를 읽어 옮기고(그 판을 손댄 것으로 쳐 2초 저장으로 v2 에 한 번 쓴다), v1 열쇠는 다시 쓰지도
// 지우지도 않는다 — 옛 판 탭이 v1 에 써도 v2 는 그대로다. 열쇠 · 판 꼴 · 옮기기 · 64KB 상한은 rules/save.js
// 같은 사람의 창 둘은 한 열쇠를 함께 쓴다 — 쓸 때마다 gen 을 늘리고(nextGen), 다른 창에서 들어와 밀린 창(표지 moved)은 쓰지 않는다.
// 쓰기 전에 저장된 gen 이 내가 마지막으로 읽거나 쓴 것보다 크면 그사이 다른 창이 쓴 것이다 — 덮지 않고 그 판을 불러온다(잠든 옛 창이 깨어나도).
// gen 이 없거나 틀린 판은 0 으로 쳐서 불러오지 않는다. 0 을 쥔 창(처음 · 옮긴 판 · gen 없는 판을 읽음)은 다음 쓰기에서 gen 을 시계에서
// 다시 세므로, 그 앞 gen 을 쥔 낡은 창이 그 뒤의 판을 덮지 않는다. 판정은 rules/save.js(saveStep · pullStep)
export function loadSave() {
  const held = S.srv ? bridgeCall(() => S.srv.read(), null) : null;
  if (held) { S.save = joinSave(fixSave(held), dayNow()); if (daysAhead(held, today())) markQuiet(); return false; }
  const o = S.saveKey ? openSave((k) => store.get(k), S.saveKey) : { from: 'none', save: fixSave(null), gen: 0 };
  S.save = joinSave(o.save, dayNow()); S.saveGen = o.gen; if (o.ahead) markQuiet();
  if (o.from === 'v1' || (S.srv && o.from === 'v2')) markDirty();
  if (S.srv && S.name && o.from === 'none') S.save.look = lookFrom(S.name);
  return o.from === 'none';
}
// 지금 저장소에 든 판 — 없거나 못 읽거나 v2 가 아니면 null(그때는 불러오지 않고 내 판을 쓴다)
function storedSave() { return parseSave(store.get(SAVE_PREFIX + S.saveKey), 2); }
export const movedAway = () => bridgeCall(() => String(BRIDGE.status()), '') === 'moved';
// 적을 판 — 들고 있는 것은 제자리(또는 창고)에 있는 것으로 치고, 넓힌 밭 · 집은 앞 판이 아는 몫과 나머지로 나눈다. 읽을 때는 거꾸로
// 붙인다(rules/wide.js 의 splitSave · joinSave)
function saveView() {
  if (!S.deco.hold) return splitSave(S.save);
  const c = JSON.parse(JSON.stringify(S.save)); keepHold(c); return splitSave(c);
}
// 2초 저장 · 숨음 · pagehide 가 모두 여기로 온다. 밀린 창은 쓰지 않고 손댄 표시를 남긴다(다시 들어오면 그때 쓴다 — 그사이 다른 창이 썼으면
// gen 비교가 막는다). 64KB 를 넘는 판도 쓰지 않고 손댄 표시를 남긴다 — 알림은 넘을 때 한 번(줄어 다시 쓰면 다음에 넘을 때 또)
export function writeSave() {
  if (S.srv) { sendSave(); return; }
  if (!S.saveKey || !store.ok) { S.dirty = false; return; }
  const cur = storedSave(), step = saveStep(movedAway(), genOf(cur), S.saveGen);
  if (step === 'stay') return;
  if (step === 'take') { takeSave(cur, OTHER_WINDOW); return; }
  const gen = nextGen(S.saveGen, Date.now()), text = saveText(saveView(), gen);
  if (text === null) { if (!S.saveBig) { S.saveBig = true; UI.sys('저장할 것이 너무 많아 이 브라우저에 남기지 못했어요 — 화면을 닫으면 마지막으로 남긴 데까지만 남아요.'); } return; }
  S.saveBig = false;
  store.set(SAVE_PREFIX + S.saveKey, text);
  if (store.ok) S.saveGen = gen;
  S.dirty = false;
}
// 서버 저장에 넘긴다 — 이 브라우저의 저장이 막혔어도 · 밀린 창이어도 부르고, 닫혀서 안 받았으면(거짓) 표시를 남겨 다시 열린 뒤에 쓴다
function sendSave() {
  const view = saveView();
  if (saveText(view, 0) === null) { if (!S.saveBig) { S.saveBig = true; UI.sys('저장할 것이 너무 많아 저장하지 못했어요 — 화면을 닫으면 마지막으로 저장한 데까지만 남아요.'); } return; }
  S.saveBig = false;
  if (bridgeCall(() => S.srv.write(view, S.hand), false) === true) { S.dirty = false; S.hand = false; }
}
// 다른 창 · 다른 곳이 쓴 판으로 바꾼다(note 는 띄울 알림 글 — 없으면 조용히). 들고 있던 가구는 손만 놓는다 — 불러온 판이 그 가구를 제자리 · 창고에 이미 셌다(cancelHold 는 한 번 더 넣는다).
// 열린 창은 닫는다(창이 쥔 옛 값으로 다시 쓰지 않게). 표시 · 부호 · 부딪힘만 다시 짓고 손댄 표시는 남기지 않는다 — 두 창이 다시 읽고 쓰기를 주고받지 않게
const OTHER_WINDOW = '다른 창에서 바뀐 것을 불러왔어요';
function takeSave(raw, note) {
  S.save = joinSave(fixSave(raw), dayNow()); S.saveGen = genOf(raw); S.dirty = false; S.hand = false; letGo();
  growHerd(dayNow()); encSave(); tellAll('taken'); if (S.owner === S.sid) restage();
  if (UI.modalOpen()) UI.close();
  if (daysAhead(raw, today())) markQuiet(); stampSaved();
  UI.hud(); UI.hotbar(); UI.deco(); refreshMail(); S.peopleSig = ''; S.peopleDirty = true; dmSaved();
  playSaved();
  if (note) UI.toast(note);
}
// 다른 창이 쓴 더 새 판(gen 큼)을 불러온다 — storage 사건 · 다시 보일 때. 손대지 않은 동안만, 밀린 창은 손댄 채여도(어차피 쓰지 않고, 날 넘김이
// 날마다 손댄다 — 막으면 낡은 판을 쥔 채 다시 들어와 이웃에게 먼저 보낸다). 밀린 창에서는 알림 없이
function pullSave() {
  if (S.srv || !S.saveKey || !store.ok) return;
  const moved = movedAway(), cur = storedSave();
  if (pullStep(moved, S.dirty, genOf(cur), S.saveGen)) takeSave(cur, moved ? '' : OTHER_WINDOW);
}
export function watchSave() {
  if (S.srv) {
    // 이 브라우저에서 처음 서버의 판으로 열었고 가려진 옛 판(v2 · v1)이 있으면 한 줄 — 그 농장을 잃은 줄 알지 않게
    if (S.saveKey && bridgeCall(() => S.srv.first(), false) === true && openSave((k) => store.get(k), S.saveKey).from !== 'none') UI.sys('저장된 농장을 불러왔어요 — 이 브라우저에 있던 옛 농장은 지우지 않고 남겨 두었어요.');
    // 다른 곳에서 이어 한 판이 오면 바꾸고, 떠나거나 닫히기 앞에는 그 자리에서 적는다
    const load = (raw) => { if (S.srv) takeSave(raw, '다른 곳에서 이어 한 판을 불러왔어요'); }, last = () => { if (S.dirty) writeSave(); };
    for (const off of [bridgeCall(() => S.srv.onLoad(load), null), bridgeCall(() => S.srv.onLast(last), null)]) if (typeof off === 'function') NET.unsub.push(off);
    return;
  }
  addEventListener('storage', (ev) => { if (S.saveKey && ev.key === SAVE_PREFIX + S.saveKey && ev.newValue != null) pullSave(); });
}
// 사람이 바꾼 것 · 저절로 바뀐 것(날 넘김 · 막은 사람 열쇠를 지금 서버의 것으로 · 막은 사람이 바꾼 아이디 · 앞날로 적힌 보상 · 출석의 날을 오늘로 고쳐 적기)
export function markDirty() { S.dirty = true; S.hand = true; }
export function markQuiet() { S.dirty = true; }
// 내 밭 · 집을 이웃에게 보낼 글로 — 판을 읽은 뒤와 밭 · 집이 바뀔 때마다 짓고, 보내기는 지어 둔 글만 싣는다
export function encSave() {
  const { farm: mine, house: home } = S.save, { fa, ...farm } = mine ? sendFarm(S.save) : { fa: '' }, { ho, ...house } = home ? sendHouse(S.save) : { ho: '' };
  S.farmEnc = fa; S.houseEnc = ho; S.wideEnc = { ...farm, ...house };
}
export function farmChanged() { encSave(); markDirty(); }
export function houseChanged() { encSave(); if (S.scene === SC.h && S.owner === S.sid) { solidHouse(); unstick(); } markDirty(); }
// 날 넘김 — 밭 · 가축이 자란 뒤 부품에 한 번. 0.5초마다 불리므로 알린 날을 쥐고 달라진 때만 알린다(시계가 뒤로 간 날도)
let dayTold = null;
export function checkDay() {
  const d = dayNow(); growFarm(d); growHerd(d);
  if (d !== dayTold) { const was = dayTold; dayTold = d; tellAll('day', d, was); }
}
// 가축도 오늘까지 센다 — 사람이 손댄 것이 아니다(열어만 둔 PC 가 다른 PC 의 농장을 덮지 않게)
function growHerd(d) { if (S.save.herd && herdDays(S.save.herd, d)) markQuiet(); }
function growFarm(d) {
  const f = S.save.farm;
  if (d < f.day) { f.day = d; markQuiet(); return; } // 기기 시계가 뒤로 갔으면 오늘부터 다시 센다
  if (d === f.day) return;
  const days = Math.min(d - f.day, 7); let n = 0;
  for (let k = 0; k < days; k++) n += growDay(f.t, weatherOf(f.day + k) === 'rain');
  f.day = d; encSave(); markQuiet();
  UI.sys(dayLabel(d) + '일 아침 · ' + WEATHER_KO[weatherOf(d)] + (n ? ' · 내 밭 ' + n + '칸이 자랐어요' : ''));
  if (n) UI.toast('새 날이에요 — 내 밭 ' + n + '칸이 자랐어요');
}

// ---- 돌림 --------------------------------------------------------------------
let lastT = performance.now();
function update(dt) {
  moveMe(dt);
  const k = 1 - Math.exp(-dt * 12);
  for (const e of NET.peers.values()) if (e.p) { e.rx += (e.p.x - e.rx) * k; e.ry += (e.p.y - e.ry) * k; }
  tellParts('frame', dt, performance.now());
  if (S.deco.on) hoverNow(); // 카메라를 옮기기 앞에 — 마우스는 방금까지 보인 화면을 가리킨다
  const [cx, cy] = camTarget(); const ck = 1 - Math.exp(-dt * 9); V.camX += (cx - V.camX) * ck; V.camY += (cy - V.camY) * ck;
  if (Math.abs(cx - V.camX) < 0.05) V.camX = cx; if (Math.abs(cy - V.camY) < 0.05) V.camY = cy;
  UI.cardTick();
  playFrame(performance.now());
  stepFx(dt); netTick();
}
function frame(t) {
  S.raf = 0; if (S.hidden) return;
  const dt = Math.min(0.05, Math.max(0, (t - lastT) / 1000)); lastT = t;
  try { update(dt); draw(t); } catch (err) { if (!S.err) { S.err = 1; console.error(err); UI.toast('화면을 그리다 문제가 생겼어요 — 커뮤니티 화면을 다시 열어 주세요'); } }
  S.raf = requestAnimationFrame(frame);
}
function slowTick() {
  const now = performance.now();
  UI.hud(); UI.net(); UI.peopleTick(); checkDay(); measureInsets(); forgetHeard(); dmTick();
  playTick(now); tellAll('slow', now);
  // 주인이 5초 넘게 안 보이면 마을로(다시 붙는 몇 초는 기다린다). 서버가 다시 떠 주인이 늦게 붙는 중이면 그때까지(ownerDue)
  if (S.owner && S.owner !== S.sid) {
    if (ownerEntry(S.owner)) S.ownerGone = 0;
    else if (!S.ownerGone) S.ownerGone = now;
    else if (now - S.ownerGone > 5000 && !ownerDue()) { UI.toast('이웃이 나가서 마을로 돌아왔어요'); enter('v', ...VILLAGE.fromFarm, true); }
  }
  stampTick(now);
  if (S.dirty && now - (S.savedAt || 0) > 2000) { S.savedAt = now; writeSave(); }
}
// 화면이 숨으면(다른 탭 · 다른 화면) 그리기 · 타이머를 멈추고 저장한다. 다시 보이면 숨은 동안 다른 창이 쓴 판을 먼저 불러오고(사건을 못 들었어도) 잇는다
export function startLoops() {
  if (!S.slowT) { S.slowT = setInterval(slowTick, 500); slowTick(); }
  if (!S.raf) S.raf = requestAnimationFrame((t) => { lastT = t; frame(t); });
}
function stopLoops() {
  if (S.slowT) { clearInterval(S.slowT); S.slowT = 0; }
  if (S.raf) { cancelAnimationFrame(S.raf); S.raf = 0; }
}
export function onHidden(h) {
  h = !!h; if (h === S.hidden) return; S.hidden = h;
  if (h) { if (UI.modalOpen()) UI.close(); keys.clear(); S.me.path = null; S.me.pending = null; if (S.dirty) writeSave(); stopLoops(); }
  else { pullSave(); startLoops(); }
}
