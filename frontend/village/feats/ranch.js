// Purpose: 텃밭마을 목장 — 보이는 농장의 우리 · 닭장 · 외양간 · 먹이통과 가축을 덧땅 · 그림으로 잇고, 가축 누르기(거두기 · 쓰다듬기) · 「목장」 창(모두 거두기 · 먹이 채우기 · 종류마다 다음 일) · 가게 「동물」 갈래(새끼 들이기) · 출하 상자의 생산품 줄 · 이웃에게 가는 hd 를 맡는다(첫 그림은 나눠 굽는다).
import { addPart, S, SC, UI, V } from '../state.js';
import { dayNow, nowMs } from '../base.js';
import { ACT_KINDS, float, markDirty, markQuiet } from '../draw.js';
import { around, faceTo, walkTo } from '../input.js';
import { addPres } from '../net.js';
import { btn, el } from '../ui.js';
import { meTile, placeOf, refarm, restage, sceneStage, viewedHerd } from '../scenes.js';
import { standUp } from './sit.js';
import { addSale, addShelf, buy, card, twice } from './shop.js';
import { penLoss, settleMine } from './deco_farm.js';
import { mk } from '../art/kit.js';
import { goodSprite, herdBox, herdSpot, herdSprite, penHouseSpot, penHouseSprite, troughSprite, troughSpot } from '../art/animals.js';
import { heartSprite } from '../art/pets.js';
import { ECON } from '../rules/econ.js';
import { OPEN } from '../rules/open.js';
import { buy as addBaby, costOf, countOf, DAY_MS, daysLeft, decHerd, encHerd, feed, FEED_MAX, grown, herdDays, inPens, KINDS, maxOf, msLeft, newHerd, openOf, pens, penCells, room as roomFor, SLOTS, take, TROUGH, walk } from '../rules/herd.js';

// scenes.js · draw.js · input.js · ui.js 와 서로 들인다 — 그 이름은 이 파일의 맨 위가 아니라 함수 안에서만 쓴다

// ---- 내 가축의 hd — 이웃에게 가는 글이자 내 농장을 그리는 목록. 켤 때 · 날 넘김 · 다른 판을 받은 때 · 거둔 뒤 · 느린 돌림마다 다시 짓는다 ----------
let myHd = '', myOpen = '';
const hasHerd = () => !!S.save.herd && Array.isArray(S.save.herd.list);
const onMyFarm = () => S.scene === SC.f && S.owner === S.sid;
// 가축이 바뀐 뒤 부른다(가게의 사기도) — hd 를 다시 짓고, 내 농장에 서 있는데 선 우리가 달라졌으면 땅을 다시 짓는다
export function herdChanged() {
  myHd = hasHerd() ? encHerd(S.save.herd) : '';
  const o = openOf(hasHerd() ? S.save.herd.list : []), key = (o.hen ? 'h' : '') + (o.big ? 'b' : '');
  if (key !== myOpen) { myOpen = key; if (onMyFarm()) refarm(); }
}

// ---- 덧땅 — 그 동물이 있는 우리만 선다. 울타리 · 집 · 먹이통이 막고, 우리 자리(울타리 줄까지)의 장면 물건은 걷힌다. 저장은 안 고친다 ----------
// 농장 꾸미기의 land 가 뒤에서 o.open 을 읽는다(우리 안에는 막는 꾸밈을 못 놓는다)
function land(o) {
  const sc = SC.f, w = sc.w, open = openOf(viewedHerd()); o.open = open;
  if (!open.hen && !open.big) return;
  const cells = penCells(w, open);
  for (const i of cells.solid) o.solid.add(i);
  o.fence.push(...cells.fence);
  for (let y = 0; y < sc.h; y++) for (let x = 0; x < w; x++) if (sc.solid[y * w + x] && inPens(w, open, x, y)) o.free.add(y * w + x);
}

// ---- 굽기 몫 — 처음 그리는 장은 한 프레임에 둘까지만 굽고, 장면에 든 프레임(땅 그림을 굽는 프레임)에는 굽지 않는다 --------------------
// 그림 쪽(art/animals.js)과 같은 열쇠로 구운 장을 센다. 몫이 모자라면 그 동물이 앞서 그린 장을 그 자리에 그리고, 그린 적이 없으면 그 프레임에는 건너뛴다
const BAKE_FRAME = 2, BAKE_SLOW = 2;
const made = new Set();
let left = 0, skip = false;
export const herdBaked = () => made.size; // 구운 장 수(시험이 프레임마다의 몫을 센다)
const lookOf = (id, st) => (!st ? 'baby' : id === 'sheep' && st === 1 ? 'thin' : 'full');
const viewOf = (dir, pose) => (pose === 'eat' || pose === 'rest' ? pose : dir === 0 ? 'front' : dir === 1 ? 'back' : 'walk');
function herdKeys(a) {
  const { dir, frame, pose } = a.p, id = KINDS[a.kind].id, po = viewOf(dir, pose), fr = po !== 'eat' && po !== 'rest' && (frame === 1 || frame === 2) ? frame : 0;
  const k = id + '.' + lookOf(id, a.st) + '.' + po + fr;
  return dir === 3 ? [k, k + 'r'] : [k];
}
// 다 구웠거나 몫 안이면 make() 의 그림, 아니면 null
function grab(keys, make) {
  let n = 0; for (const k of keys) if (!made.has(k)) n++;
  if (n > left) return null;
  left -= n; for (const k of keys) made.add(k);
  return make();
}
const houseOf = (id) => grab(['house.' + id], () => penHouseSprite(id));
const fillOf = (n) => (n <= 0 ? 0 : n < 20 ? 1 : 2); // 먹이통 그림 — 빔 · 조금(20끼 아래) · 가득
const troughOf = (fill) => grab(['trough' + fill], () => troughSprite(fill));
const goodOf = (kind) => grab(['good' + kind], () => goodSprite(kind));
const heartOf = () => grab(['heart'], heartSprite);
// 주인 · 몇 번째마다 앞서 그린 장 { spr, st } — 걷다 새 장이 몫에 밀려도 깜빡이지 않게
const held = new Map();
function herdPic(owner, a) {
  const k = owner + ':' + a.slot, spr = grab(herdKeys(a), () => herdSprite(a.kind, a.st, a.p.dir, a.p.frame, a.p.pose));
  if (spr) held.set(k, { spr, st: a.st });
  return held.get(k) || null;
}

// ---- 보이는 가축 — 내 농장은 내 hd 를, 남의 농장은 받은 hd 를 같은 길로 푼다. 자리는 시계 · 주인 열쇠 · 몇 번째로만 정한다 ----------
const herdHere = () => (S.owner === S.sid ? decHerd(myHd, sceneStage(SC.f)) : viewedHerd());
function spotsOf(owner, list, w, ms) {
  const out = [];
  list.forEach((a, slot) => {
    if (!a) return; const p = walk(owner, slot, a.kind, ms, w); if (!p) return;
    p.x = Math.round(p.x); p.y = Math.round(p.y);
    out.push({ slot, kind: a.kind, st: a.st, p, box: herdBox(a.kind, a.st, p.dir, p.pose) });
  });
  return out;
}
const here = () => spotsOf(S.owner, herdHere(), SC.f.w, nowMs());
const tileOf = (p) => [Math.floor(p.x / 16), Math.floor((p.y - 4) / 16)];

// ---- 그리기 -------------------------------------------------------------------
let shown = [];
const inView = (q) => q.x + q.spr.width > V.camX - 4 && q.x < V.camX + V.vw + 4 && q.y + q.spr.height > V.camY - 4 && q.y < V.camY + V.vh + 4;
function put(L, shadows, q, sh) { if (!q.spr || !inView(q)) return; L.push(q); if (sh) shadows.push(sh); }
function drawList(L, shadows) {
  const sc = SC.f, open = S.farmOver.open, P = pens(sc.w); shown = [];
  for (const id of ['hen', 'big']) {
    if (!open[id]) continue; const q = penHouseSpot(id, P[id].house);
    put(L, shadows, { spr: houseOf(id), x: q.x, y: q.y, sy: q.sy }, q.sh);
  }
  if (open.hen || open.big) {
    // 이웃 화면의 먹이통은 늘 담긴 그림이다(남이 굶긴 것처럼 안 보이게)
    const q = troughSpot(), fill = S.owner === S.sid && hasHerd() ? fillOf(S.save.herd.feed) : 2;
    put(L, shadows, { spr: troughOf(fill), x: q.x, y: q.y, sy: q.sy }, q.sh);
  }
  for (const a of here()) {
    const h = herdPic(S.owner, a); if (!h) continue;
    const q = herdSpot(a.kind, h.st, a.p);
    put(L, shadows, { spr: h.spr, x: q.x, y: q.y, sy: q.sy }, q.sh); shown.push(a);
  }
}
// 머리 위 — 내 농장에서 거둘 것이 있는 동물의 생산품(통통 뜬다)과 쓰다듬은 하트(내 화면에만). 맨 윗줄 동물의 것은 장면 위 끝에서 멈춘다(잘리지 않게)
const HEART_MS = 1600;
let hearts = [];
function over(ctx, t) {
  const now = performance.now(); hearts = hearts.filter((h) => now - h.t0 < HEART_MS);
  for (const a of shown) {
    const top = a.p.y + a.box.y;
    if (S.owner === S.sid && a.st === 2) { const spr = goodOf(a.kind); if (spr) ctx.drawImage(spr, a.p.x - 9, Math.max(0, top - 19 + Math.round(Math.sin(t / 240 + a.slot) * 1.5))); }
    const h = hearts.find((q) => q.slot === a.slot), spr = h && heartOf(); if (!spr) continue;
    const k = (now - h.t0) / HEART_MS;
    ctx.globalAlpha = k < 0.7 ? 1 : (1 - k) / 0.3; ctx.drawImage(spr, a.p.x - 4, Math.round(Math.max(8, top - 10) - k * 8)); ctx.globalAlpha = 1;
  }
}

// ---- 누르기 — 그린 몸(herdBox)으로 고른다. 겹치면 아래에 선(앞에 그려진) 동물 ----------------------------------
function pick(wx, wy) {
  let best = null;
  for (const a of here()) {
    const x = a.p.x + a.box.x, y = a.p.y + a.box.y;
    if (wx >= x && wx < x + a.box.w && wy >= y && wy < y + a.box.h && (!best || a.p.y >= best.p.y)) best = a;
  }
  return best;
}
// 내 동물이고 거둘 것이 있으면 거두고, 아니면 쓰다듬는다. 남의 농장에서는 늘 쓰다듬기다. 걸어가는 동안 동물이 움직였어도 누른 그 동물에게 한다
function touch(owner, slot) {
  if (S.scene !== SC.f || S.owner !== owner) return;
  const a = here().find((q) => q.slot === slot); if (a) faceTo(...tileOf(a.p));
  if (owner === S.sid && hasHerd()) {
    const row = S.save.herd.list[slot], n = take(S.save.herd, slot);
    if (n) { markDirty(); herdChanged(); if (a) float(a.p.x, a.p.y + a.box.y - 4, '+' + KINDS[row[0]].good + ' ' + n); return; }
  }
  hearts = hearts.filter((h) => h.slot !== slot); hearts.push({ slot, t0: performance.now() });
}
// 곁(여덟 칸)이면 바로, 멀면 일어서서 걸어가 한다 — 앉은 채 발치의 동물은 앉은 채로
function press(wx, wy) {
  const a = pick(wx, wy); if (!a) return false;
  const owner = S.owner, [tx, ty] = tileOf(a.p), [mx, my] = meTile();
  if (Math.max(Math.abs(tx - mx), Math.abs(ty - my)) <= 1) { touch(owner, a.slot); return true; }
  standUp(); walkTo(around(tx, ty, 1, 1), { run: () => touch(owner, a.slot) });
  return true;
}

// ---- 먹이통 — 내 농장에서만 쓸 거리다(남의 먹이통은 누르면 그 곁으로 걸어가기만 한다) ---------------------------------------
// 빈 끼만큼, 돈이 모자라면 되는 만큼 채운다 — 한 끼 ECON.feed 원. 채웠으면 참
export function fillTrough() {
  if (!hasHerd()) return false;
  const h = S.save.herd; if (herdDays(h, dayNow())) markQuiet();
  const room = FEED_MAX - h.feed; if (room <= 0) { UI.toast('먹이통이 가득 찼어요'); return false; }
  const n = Math.min(room, Math.floor(S.save.coins / ECON.feed)); if (n <= 0) { UI.toast('돈이 모자라요'); return false; }
  return buy(n * ECON.feed, () => feed(S.save.herd, n));
}
// 지닌 것을 모두 거둔다 — 거둔 수를 낸다(밀린 날을 먼저 센다)
export function takeAll() {
  if (!hasHerd()) return 0;
  const h = S.save.herd, got = KINDS.map(() => 0); if (herdDays(h, dayNow())) markQuiet();
  h.list.slice(0, SLOTS).forEach((a, i) => { if (KINDS[a[0]]) got[a[0]] += take(h, i); });
  const n = got.reduce((a, b) => a + b, 0); if (!n) return 0;
  markDirty(); herdChanged();
  UI.toast(got.flatMap((c, i) => (c ? [KINDS[i].good + ' ' + c + '개'] : [])).join(' · ') + ' 거뒀어요');
  return n;
}

// ---- 글 — 실제 시간 · 값 ----------------------------------------------------------
const won = (n) => n.toLocaleString('ko-KR') + '원';
const HOURS = ['', '한', '두', '세', '네', '다섯', '여섯', '일곱', '여덟'];
const hours = (h) => (HOURS[h] || h) + ' 시간';
// 남은 실제 시간 — 「곧」 · 「n분쯤 뒤」(5분 단위) · 「한 시간 반쯤 뒤」(30분 단위)
function soon(ms) {
  const m = ms / 60000; if (m < 2) return '곧';
  if (m < 55) return Math.max(5, Math.round(m / 5) * 5) + '분쯤 뒤';
  const h = Math.round(m / 30) / 2, w = Math.floor(h);
  return hours(w) + (h > w ? ' 반' : '') + '쯤 뒤';
}
// 한 번 만드는 데 드는 시간 — 「두 시간에」 · 「90분에」
const perTime = (days) => { const m = (days * DAY_MS) / 60000; return (m % 60 ? m + '분' : hours(m / 60)) + '에'; };
// 받침이 있으면 이 · 없으면 가
const ga = (w) => { const c = w.charCodeAt(w.length - 1) - 0xac00; return c >= 0 && c < 11172 && c % 28 ? '이' : '가'; };
const houseName = (k) => (k.pen === 'hen' ? '닭장' : '외양간');
const houseCost = (k) => ECON.herd[k.pen === 'hen' ? 'coop' : 'barn'];

// ---- 창의 그림 — 새끼(오른쪽을 봄)와 다 자란 것(왼쪽을 봄)을 발 줄을 맞춰 한 장에. 셋 모두 같은 칸이라 같은 배로 커진다 --------------------
const PAIR_W = 64, PAIR_H = 30, pairs = new Map();
function pairPic(kind) {
  let c = pairs.get(kind); if (c) return c;
  const baby = herdSprite(kind, 0, 3, 0, 'stand'), big = herdSprite(kind, 2, 2, 0, 'stand'), x0 = Math.floor((PAIR_W - baby.width - 2 - big.width) / 2);
  const [cv, x] = mk(PAIR_W, PAIR_H); x.drawImage(baby, x0, PAIR_H - baby.height); x.drawImage(big, x0 + baby.width + 2, PAIR_H - big.height);
  pairs.set(kind, (c = cv)); return c;
}
const PIC = 128; // 그림 상자 — 두 배
// 「목장」 창의 그림 — 다 자란 것 하나를 젖소 크기 칸에 발을 맞춰(셋 모두 같은 배)
const ONE_W = 36, ONE_H = 30, ones = new Map();
function onePic(kind) {
  let c = ones.get(kind); if (c) return c;
  const big = herdSprite(kind, 2, 2, 0, 'stand'), [cv, x] = mk(ONE_W, ONE_H); x.drawImage(big, Math.floor((ONE_W - big.width) / 2), ONE_H - big.height);
  ones.set(kind, (c = cv)); return c;
}

// ---- 들이기 — 가게 「동물」 갈래 · 「목장」 창의 「동물 더 들이기」 ----------------------------------------------
const zNow = () => S.save.farm.z || 0;
// 새끼 한 마리를 산다. 밀린 날을 먼저 세고(새 새끼가 밀린 날만큼 자라지 않게), 사면 그 우리의 첫 마리일 때 우리가 서며 그 자리 꾸밈은 창고로 간다 — 이 모두를 buy 가 한 번에 적는다
export function buyAnimal(kind) {
  const k = KINDS[kind]; if (!k || !(OPEN.herd > 0)) return false;
  if (S.save.herd && herdDays(S.save.herd, dayNow())) markQuiet();
  const h = S.save.herd || newHerd(dayNow()), z = zNow(), first = !openOf(h.list)[k.pen];
  if (!roomFor(h, kind, z)) { UI.toast('더 들일 자리가 없어요'); return false; }
  const ok = buy(costOf(h, kind, ECON.herd), () => {
    addBaby(S.save.herd || (S.save.herd = newHerd(dayNow())), kind, z);
    settleMine(); herdChanged(); restage();
  });
  if (ok) UI.toast(first ? '농장 북쪽에 ' + houseName(k) + ga(houseName(k)) + ' 섰어요' : k.baby + ga(k.baby) + ' 왔어요');
  return ok;
}
// 상한일 때 단추 글 — 살 수 있는 더 큰 단계에서 더 키울 수 있으면 넓히기를 알린다
function fullText(kind, z) { for (let s = z + 1; s <= OPEN.stage; s++) if (maxOf(s, kind) > maxOf(z, kind)) return '농장을 넓히면 더 키워요'; return '다 찼어요'; }
// 가게 「동물」 갈래 — 종류마다 한 칸. 산 뒤에는 값(첫 마리 집값) · 마리 수 · 단추가 새 판으로 다시 선다
function fillHerd(box, { upd, again }) {
  const g = el('div', 'goods rn-goods'), h = S.save.herd || newHerd(dayNow()), z = zNow(), open = openOf(h.list); box.append(g);
  KINDS.forEach((k, kind) => {
    const fresh = !open[k.pen], cost = costOf(h, kind, ECON.herd), lost = fresh ? penLoss(kind) : 0, full = !roomFor(h, kind, z);
    const lines = [won(cost) + (fresh ? ' · ' + houseName(k) + ' ' + won(houseCost(k)) + ' 함께' : ''), perTime(k.every) + ' ' + k.good + ' 하나 · 하나 ' + won(ECON.goods[kind]),
      countOf(h, kind) + ' / ' + maxOf(z, kind) + '마리', ...(lost ? ['그 자리 꾸밈 ' + lost + '개는 창고로 가요'] : [])];
    const b = full ? btn(fullText(kind, z)) : twice(['사기', '한 번 더 누르기'], '', () => { if (buyAnimal(kind)) { upd(); again(); } });
    b.disabled = full || S.save.coins < cost;
    g.append(card(pairPic(kind), PIC, k.n, lines, [b]));
  });
}

// ---- 「목장」 창 — 가진 돈 · 먹이 막대 · 모두 거두기 · 먹이 채우기 · 종류마다 마리 수와 다음 일 · 동물 더 들이기 ----------------
// 그 종류의 줄 — 거둘 것이 있으면 그 수, 없으면 다음 하나가 언제쯤인지(먹이가 모자라 쉬면 그 말), 새끼가 있으면 다 자라는 때
function kindLines(h, kind, z) {
  const k = KINDS[kind], rows = h.list.slice(0, SLOTS).filter((a) => a[0] === kind), now = nowMs(), when = (list) => soon(msLeft(Math.min(...list), now));
  const big = rows.filter(grown), babies = rows.filter((a) => !grown(a)), has = big.reduce((n, a) => n + a[3], 0), next = big.map((a) => daysLeft(h, a)).filter((n) => n > 0);
  return [rows.length + ' / ' + maxOf(z, kind) + '마리',
    ...(has ? [k.good + ' ' + has + '개 있어요'] : big.length ? [next.length ? '다음 ' + k.good + ' · ' + when(next) : '먹이가 없어요'] : []),
    ...(babies.length ? [k.baby + ' · ' + when(babies.map((a) => daysLeft(h, a))) + ' 다 자라요'] : [])];
}
// 열린 「목장」 창을 지금 판으로 다시 그린다 — 날이 넘어 지닌 것 · 먹이 · 남은 때가 바뀐 때 부른다. 창을 닫았거나 다른 창이 섰으면 아무것도 안 하고 놓는다
let ranchLive = null;
function openRanch() {
  if (hasHerd() && herdDays(S.save.herd, dayNow())) markQuiet();
  UI.open('목장', (win) => {
    const coins = el('p', 'mark'), line = el('p', 'mark'), bar = el('div', 'rn-bar'), fill = el('i'), row = el('div', 'rn-acts'), list = el('div', 'goods rn-goods');
    const reap = btn('', '', () => { takeAll(); upd(); }), go = btn('', '', () => { fillTrough(); upd(); });
    const upd = () => {
      const has = hasHerd(), h = has ? S.save.herd : newHerd(dayNow()), fed = h.feed, space = FEED_MAX - fed, n = Math.min(space, Math.floor(S.save.coins / ECON.feed));
      const ready = h.list.slice(0, SLOTS).reduce((c, a) => c + (KINDS[a[0]] && grown(a) ? a[3] : 0), 0), z = zNow();
      coins.textContent = '가진 돈 ' + won(S.save.coins); line.textContent = '먹이 ' + fed + ' / ' + FEED_MAX + '끼'; fill.style.width = Math.round((fed / FEED_MAX) * 100) + '%';
      reap.textContent = ready ? '모두 거두기 · ' + ready + '개' : '거둘 것이 없어요'; reap.disabled = !ready;
      go.textContent = !has || space <= 0 ? '먹이통이 가득 찼어요' : n <= 0 ? '돈이 모자라요' : '먹이 채우기 · ' + n + '끼 ' + n * ECON.feed + '원';
      go.disabled = !has || space <= 0 || n <= 0;
      list.textContent = '';
      KINDS.forEach((k, kind) => { if (countOf(h, kind)) list.append(card(onePic(kind), ONE_W * 2, k.n, kindLines(h, kind, z))); });
    };
    bar.setAttribute('aria-hidden', 'true'); bar.append(fill); row.append(reap, go); upd();
    ranchLive = () => { if (UI.modalOpen() && row.isConnected) upd(); else ranchLive = null; };
    win.append(coins, line, bar, row, list);
    if (OPEN.herd > 0) win.append(btn('동물 더 들이기', 'ghost rn-more', () => UI.shop('herd')));
  });
}
function acts(out) {
  const o = S.farmOver.open;
  if (S.owner === S.sid && (o.hen || o.big)) out.push({ kind: 'trough', x: TROUGH.x, y: TROUGH.y, w: 1, h: 1, label: '먹이통' });
}

// ---- 미리 굽기 — 어디에 있든 내 가축의 지금 장 · 우리 집 · 먹이통 · 생산품을 느린 돌림마다 조금씩(내 농장에 든 첫 프레임에 다 서게) ----------
function warm() {
  if (!myHd) return;
  const z = S.save.farm.z || 0, list = decHerd(myHd, z), open = openOf(list);
  left = BAKE_SLOW;
  for (const id of ['hen', 'big']) if (open[id]) houseOf(id);
  if (open.hen || open.big) troughOf(fillOf(S.save.herd.feed));
  for (const a of spotsOf(S.sid, list, placeOf('f', z).w, nowMs())) { herdPic(S.sid, a); if (a.st === 2) goodOf(a.kind); }
  left = 0;
}

// 입구가 저장을 읽고 창을 세운 뒤, 첫 장면에 들고 첫 보냄이 나가기 앞에 한 번 부른다. 농장 꾸미기보다 먼저 걸어 우리가 선 칸을 덧땅에 먼저 넣는다
export function ranchInit() {
  ACT_KINDS.trough = { open: openRanch };
  // 가게 「동물」 갈래(가게 갈래 넷 뒤)와 출하 상자의 생산품 줄 — 가축을 들인 적 없으면 줄이 없다. 문(OPEN.herd)은 사는 자리만 닫는다
  addShelf({ id: 'herd', n: '동물', open: () => OPEN.herd > 0, fill: fillHerd });
  addSale(() => (hasHerd() ? KINDS.map((k, i) => ({ spr: goodSprite(i), n: k.good, count: S.save.herd.goods[i], price: ECON.goods[i], clear: () => { S.save.herd.goods[i] = 0; } })) : []));
  herdChanged();
  // 이웃에게 — 가축이 없으면 빈 글이라 칸째 안 나간다. 받은 글은 꼴만 자르고 구경할 때 그 농장 단계로 푼다
  addPres('hd', { put: () => myHd, take: (s) => (typeof s === 'string' ? s.slice(0, SLOTS) : null), land: 1 });
  addPart({
    at: 'f', land, list: drawList, over, acts, press,
    hit: (wx, wy) => !!pick(wx, wy),
    came() { hearts = []; shown = []; skip = true; for (const k of held.keys()) if (!k.startsWith(S.sid + ':')) held.delete(k); },
    frame() { left = skip ? 0 : BAKE_FRAME; skip = false; },
    slow() { herdChanged(); warm(); },
    day() { herdChanged(); if (ranchLive) ranchLive(); },
    taken: herdChanged,
  });
}
