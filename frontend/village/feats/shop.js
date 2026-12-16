// Purpose: 텃밭마을 가게 · 출하 상자 창 — 가게 갈래 넷(씨앗 · 집 가구 · 농장 꾸밈 · 꾸밈)과 밖에서 더하는 갈래 · 출하 줄을 받는 자리, 물건 한 칸(card) · 사기(buy — 값이 높은 것은 두 번 눌러) · 작물 팔기를 맡는다.
import { $ } from '../base.js';
import { PAL } from '../palette.js';
import { ART, S, UI } from '../state.js';
import { burst, float, markDirty, movedAway, writeSave } from '../draw.js';
import { el, btn, tabbed, thumb } from '../ui.js';
import { furnSprite } from '../art/furniture.js';
import { decoSprite, tileSprite } from '../art/farmdeco.js';
import { gain } from '../rules/econ.js';
import { CROPS } from '../rules/farm.js';
import { FURN_ALL } from '../rules/house.js';
import { FDECO, FTILE, PACK, readDeco } from '../rules/decor.js';
import { fillWear, wearView } from './wardrobe.js';

// 등록은 시작 함수에서 한 번씩 — 줄의 차례는 등록한 차례다
const SHELVES = [], SALES = [];
// 가게 갈래 { id, n, open(), fill(box, ctx) } — open() 이 거짓이면 줄이 빠진다. ctx.upd() 는 「가진 돈」 을 다시 적고 ctx.again() 은 이 갈래를 다시 채운다
export function addShelf(shelf) { SHELVES.push(shelf); }
// 출하 상자에 함께 설 줄 — rows() 가 [{ spr, n, count, price, clear() }] 를 낸다. 팔면 그때의 count 만큼 받고 clear() 로 비운다
export function addSale(rows) { SALES.push(rows); }

function coinLine(win) { const p = el('p', 'mark', ''); const upd = () => (p.textContent = '가진 돈 ' + S.save.coins.toLocaleString('ko-KR') + '원'); upd(); win.append(p); return upd; }
// 물건 한 칸(.good) — 그림 spr 을 한 변 size 점의 상자에 맞추고 이름 · 글 줄 · 단추를 단다. 글 줄은 글이거나 이미 만든 요소(값이 바뀌는 칸)다
export function card(spr, size, title, lines, buttons = []) {
  const g = el('div', 'good'), info = el('div'); if (size !== 40) g.style.gridTemplateColumns = size + 'px minmax(0,1fr)';
  info.append(el('b', null, title)); lines.forEach((t, i) => info.append(...(i ? [el('br')] : []), typeof t === 'string' ? el('span', null, t) : t));
  g.append(thumb(spr, size), info, ...buttons); return g;
}
// 산다 — 값을 빼고 give() 로 물건을 준 뒤 2초 저장을 기다리지 않고 바로 적는다(창 둘이 엇갈릴 틈을 줄인다). 밀린 창이나 모자란 돈이면 안 산다. 적다가 다른 창의 더 새 판이
// 들어왔으면 이번에 산 것은 없던 일이라 거짓이다 — 샀다는 알림은 참일 때만 띄운다
export function buy(cost, give) {
  if (movedAway()) return false;
  if (!(S.save.coins >= cost)) { UI.toast('돈이 모자라요'); return false; }
  const mine = S.save; mine.coins -= cost; give();
  markDirty(); writeSave(); if (S.save !== mine) return false;
  UI.hud(); return true;
}
// 두 번 눌러야 하는 단추 — 첫 누름은 글과 빛깔만 바꾸고, 3초 안에 다시 눌러야 go() 를 부른다. text 는 [처음 글, 다시 누를 글](글 하나면 글은 그대로)
const TWICE_MS = 3000;
export function twice(text, cls, go) {
  const [first, again] = typeof text === 'string' ? [text, text] : text; let until = 0;
  const arm = (t) => { until = t; b.textContent = t ? again : first; b.classList.toggle('on', !!t); };
  const b = btn(first, cls, () => {
    const now = performance.now(); if (now < until) { arm(0); go(); return; }
    const mine = now + TWICE_MS; arm(mine); setTimeout(() => { if (until === mine) arm(0); }, TWICE_MS);
  });
  return b;
}

// ---- 가게 ---------------------------------------------------------------------
// 값이 이만큼부터는 두 번 눌러 산다(되팔기 · 무르기가 없다). 씨앗 · 120원까지의 가구 · 칸 꾸밈 묶음은 한 번 눌러 산다
export const TWICE_AT = 200;
const won = (n) => n.toLocaleString('ko-KR') + '원';
const count = (v) => (Number.isSafeInteger(v) && v > 0 ? v : 0);
// 가진 수 글 「창고 n · 집에 n」 — 좁은 칸에서도 낱말과 수가 갈라지지 않게 ' · ' 에서만 줄이 꺾인다
const held = (kept, where, placed, unit = '') => '창고\u00a0' + count(kept) + unit + ' · ' + where + '\u00a0' + placed + unit;
// 한 갈래의 물건 칸들 — 사고 나면 가진 수 · 단추를 그 자리에서 고친다(다시 짓지 않아 초점이 누른 단추에 남는다). row 의 have() 는 가진 수 글,
// give() 는 물건을 주고 got() 은 산 뒤의 일이다. 지금 돈보다 비싸면 단추가 꺼진다
function stock(upd) {
  const marks = [], all = () => { upd(); marks.forEach((m) => m()); };
  const row = (spr, size, title, line, cost, have, give, got) => {
    const own = el('span'), go = () => { if (buy(cost, give)) { got(); all(); } };
    const b = cost >= TWICE_AT ? twice(['사기', '한 번 더 누르기'], '', go) : btn('사기', '', go);
    marks.push(() => { own.textContent = have(); b.disabled = S.save.coins < cost; });
    return card(spr, size, title, [line, own], [b]);
  };
  return { row, all };
}
// 씨앗 — 첫 갈래. 그림 상자 40, 한 번 눌러 산다
function fillSeeds(box, { upd }) {
  const { row, all } = stock(upd), g = el('div', 'goods'); box.append(g);
  CROPS.forEach((c, ci) => g.append(row(ART.icon['seed' + ci], 40, c.n + ' 씨앗', c.seed + '원 · ' + c.days + '일 · 팔면 ' + c.sell + '원' + (c.regrow ? ' · 다시 열림' : ''), c.seed,
    () => '가진 것 ' + S.save.seeds[ci] + '개', () => { S.save.seeds[ci]++; }, () => UI.hotbar())));
  all();
}
// 집 가구 — 고르는 갈래(rules/house.js 의 kind)마다 한 묶음. 키 큰 가구가 뭉개지지 않게 그림 상자는 54
const KINDS = [['bed', '침실'], ['living', '거실'], ['kitchen', '부엌'], ['wall', '벽에 거는 것'], ['floor', '깔개'], ['light', '불 켜는 것']];
const LAYER = { wall: ' · 벽', floor: ' · 바닥' };
function fillFurn(box, { upd }) {
  const { row, all } = stock(upd), home = S.save.house.items;
  for (const [kind, name] of KINDS) {
    const g = el('div', 'goods'); box.append(el('h3', null, name), g);
    for (const f of FURN_ALL) if (f.kind === kind) g.append(row(furnSprite(f.id, 0), 54, f.n, won(f.price) + ' · ' + f.w + '×' + f.h + '칸' + (LAYER[f.layer] || ''), f.price,
      () => held(S.save.inv[f.id], '집에', home.filter((it) => it.t === f.id).length),
      () => { S.save.inv[f.id] = count(S.save.inv[f.id]) + 1; }, () => UI.toast(f.n + ' 샀어요 — 집 창고에 들어갔어요')));
  }
  all();
}
// 농장 꾸밈 — 놓는 것(농장 물건) · 까는 것(밟는 칸 꾸밈) · 두르는 것(막는 칸 꾸밈). 칸 꾸밈은 PACK 칸 묶음으로 판다. 처음부터 농장에 서 있던 것(start)은
// 팔지 않는다. 놓인 수는 창을 연 동안 안 바뀐다(꾸미는 판이 창 뒤에 있다)
function fillFarm(box, { upd }) {
  const { row, all } = stock(upd), laid = readDeco(S.save.farm.deco), into = ' 샀어요 — 농장 창고에 들어갔어요';
  const things = el('div', 'goods'); box.append(el('h3', null, '놓는 것'), things);
  for (const f of FDECO) if (!f.start) things.append(row(decoSprite(f.id), 54, f.n, won(f.price) + ' · ' + f.w + '×' + f.h + '칸', f.price,
    () => held(S.save.inv[f.id], '농장에', laid.items.filter((it) => it.t === f.id).length),
    () => { S.save.inv[f.id] = count(S.save.inv[f.id]) + 1; }, () => UI.toast(f.n + into)));
  for (const [solid, name] of [[0, '까는 것'], [1, '두르는 것']]) {
    const g = el('div', 'goods'); box.append(el('h3', null, name), g);
    for (const t of FTILE) if (!t.solid === !solid) g.append(row(tileSprite(t.id, solid ? 3 : 0), 54, t.n, won(t.price) + ' · ' + PACK + '칸', t.price,
      () => held(S.save.tiles[t.id], '농장에', laid.tiles.filter(([n]) => FTILE[n] === t).length, '칸'),
      () => { S.save.tiles[t.id] = count(S.save.tiles[t.id]) + PACK; }, () => UI.toast(t.n + ' ' + PACK + '칸' + into)));
  }
  all();
}
// 꾸밈 — 옷장의 걷는 미리보기와 사서 입는 것의 목록(feats/wardrobe.js)에 사기 단추를 붙인다. 산 뒤에는 목록만 다시 채운다 — 갈래를 통째로 다시 채우면
// 미리보기가 새로 서서 입어 보던 것이 벗겨진다. 초점은 같은 차례의 단추로(꺼졌으면 닫기 단추로)
function fillLooks(box, { upd }) {
  const wrap = el('div', 'wd-av'), list = el('div'), view = wearView(wrap); wrap.append(list); box.append(wrap);
  const fill = () => {
    const at = [...list.querySelectorAll('button')].indexOf(document.activeElement);
    list.textContent = ''; fillWear(list, Object.assign(view, { buy: true, upd, again: fill })); if (at < 0) return;
    const b = list.querySelectorAll('button')[at]; (b && !b.disabled ? b : $('#card .x')).focus({ preventScroll: true });
  };
  fill();
}
// tab 은 처음 펼 갈래의 id
UI.shop = (tab) => UI.open('가게', (win) => {
  const upd = coinLine(win), again = tabbed(win, 'sh', SHELVES.filter((s) => s.open()), tab, (s, box) => s.fill(box, { upd, again: () => again() }));
});

// ---- 출하 상자 -----------------------------------------------------------------
const saleRows = () => [...CROPS.map((c, ci) => ({ spr: ART.crop[ci][c.days], n: c.n, count: S.save.crops[ci], price: c.sell, clear: () => (S.save.crops[ci] = 0) })), ...SALES.flatMap((rows) => rows())];
const sumOf = (rows) => rows.reduce((n, r) => n + r.count * r.price, 0);
// 「모두 팔기」 는 줄이 늘어도 굴리지 않고 보이게 창 아래에 붙박는다
UI.bin = () => UI.open('출하 상자', (win) => {
  const upd = coinLine(win), box = el('div', 'sh-box'); win.append(box);
  const redraw = () => {
    const rows = saleRows(), total = sumOf(rows), g = el('div', 'goods'); box.textContent = '';
    for (const r of rows) g.append(card(r.spr, 40, r.n + ' ' + r.count + '개', ['하나에 ' + r.price + '원']));
    // 창을 연 사이에도 생산품은 는다 — 누른 때의 줄로 다시 세어, 비운 만큼은 꼭 받는다. 돈이 상한이면 팔지 않고(물건만 사라진다), 팔다 상한에 걸리면 받은 만큼만 적는다
    const full = gain(S.save.coins, 1) === S.save.coins;
    const sell = btn(!total ? '팔 것이 없어요' : full ? '돈이 가득 찼어요' : '모두 팔기 · ' + total.toLocaleString('ko-KR') + '원', 'sh-sell', () => {
      const now = saleRows(), had = S.save.coins; S.save.coins = gain(had, sumOf(now)); now.forEach((r) => r.clear()); markDirty(); const got = S.save.coins - had;
      float(S.me.x, S.me.y - 30, '+' + got + '원'); burst(S.me.x, S.me.y - 20, PAL.gold, 14, true); UI.toast(got.toLocaleString('ko-KR') + '원 벌었어요'); upd(); redraw(); UI.hud();
    });
    sell.disabled = !total || full; sell.style.marginTop = '10px'; box.append(g, sell);
  };
  redraw();
});

export function shopInit() {
  addShelf({ id: 'seed', n: '씨앗', open: () => true, fill: fillSeeds });
  addShelf({ id: 'furn', n: '집 가구', open: () => true, fill: fillFurn });
  addShelf({ id: 'farm', n: '농장 꾸밈', open: () => true, fill: fillFarm });
  addShelf({ id: 'wear', n: '꾸밈', open: () => true, fill: fillLooks });
}
