// Purpose: 텃밭마을 가게 · 출하 상자 창 — 가게 갈래와 출하 줄을 받는 자리, 물건 한 칸(card) · 사기(buy) · 두 번 눌러야 하는 단추(twice), 씨앗 · 가구 갈래와 작물 팔기를 맡는다.
import { PAL } from '../palette.js';
import { ART, S, UI } from '../state.js';
import { burst, float, markDirty, movedAway, writeSave } from '../draw.js';
import { el, btn, tabbed, thumb } from '../ui.js';
import { furnSprite } from '../art/furniture.js';
import { gain } from '../rules/econ.js';
import { CROPS } from '../rules/farm.js';
import { FURN } from '../rules/house.js';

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
// 씨앗 · 가구 — 한 번 눌러 산다
function fillBase(box, { upd }) {
  const refreshers = [], all = () => { upd(); refreshers.forEach((r) => r()); };
  const g1 = el('div', 'goods'), g2 = el('div', 'goods'); box.append(el('h3', null, '씨앗'), g1, el('h3', null, '가구'), g2);
  CROPS.forEach((c, ci) => {
    const have = el('span');
    const b = btn('사기', '', () => { if (S.save.coins < c.seed) return UI.toast('돈이 모자라요'); S.save.coins -= c.seed; S.save.seeds[ci]++; markDirty(); UI.hotbar(); all(); });
    refreshers.push(() => { have.textContent = '가진 것 ' + S.save.seeds[ci] + '개'; b.disabled = S.save.coins < c.seed; });
    g1.append(card(ART.icon['seed' + ci], 40, c.n + ' 씨앗', [c.seed + '원 · ' + c.days + '일 · 팔면 ' + c.sell + '원' + (c.regrow ? ' · 다시 열림' : ''), have], [b]));
  });
  for (const f of FURN) {
    const have = el('span');
    const b = btn('사기', '', () => { if (S.save.coins < f.price) return UI.toast('돈이 모자라요'); S.save.coins -= f.price; S.save.inv[f.id] = (S.save.inv[f.id] || 0) + 1; markDirty(); UI.toast(f.n + ' 샀어요 — 집 창고에 들어갔어요'); all(); });
    refreshers.push(() => { const placed = S.save.house.items.filter((it) => it.t === f.id).length; have.textContent = '창고 ' + (S.save.inv[f.id] || 0) + ' · 집에 ' + placed; b.disabled = S.save.coins < f.price; });
    g2.append(card(furnSprite(f.id, 0), 40, f.n, [f.price + '원 · ' + f.w + '×' + f.h + '칸' + (f.layer === 'wall' ? ' · 벽' : f.layer === 'floor' ? ' · 바닥' : ''), have], [b]));
  }
  all();
}
// tab 은 처음 펼 갈래의 id
UI.shop = (tab) => UI.open('씨앗 · 가구 가게', (win) => {
  const upd = coinLine(win), again = tabbed(win, 'sh', SHELVES.filter((s) => s.open()), tab, (s, box) => s.fill(box, { upd, again: () => again() }));
});

// ---- 출하 상자 -----------------------------------------------------------------
const saleRows = () => [...CROPS.map((c, ci) => ({ spr: ART.crop[ci][c.days], n: c.n, count: S.save.crops[ci], price: c.sell, clear: () => (S.save.crops[ci] = 0) })), ...SALES.flatMap((rows) => rows())];
const sumOf = (rows) => rows.reduce((n, r) => n + r.count * r.price, 0);
UI.bin = () => UI.open('출하 상자', (win) => {
  const upd = coinLine(win), more = SALES.length > 0, box = el('div', more ? 'sh-box' : ''); win.append(box);
  const redraw = () => {
    const rows = saleRows(), total = sumOf(rows), g = el('div', 'goods'); box.textContent = '';
    for (const r of rows) g.append(card(r.spr, 40, r.n + ' ' + r.count + '개', ['하나에 ' + r.price + '원']));
    // 창을 연 사이에도 생산품은 는다 — 누른 때의 줄로 다시 세어, 비운 만큼은 꼭 받는다. 돈이 상한이면 팔지 않고(물건만 사라진다), 팔다 상한에 걸리면 받은 만큼만 적는다
    const full = gain(S.save.coins, 1) === S.save.coins;
    const sell = btn(!total ? '팔 것이 없어요' : full ? '돈이 가득 찼어요' : '모두 팔기 · ' + total.toLocaleString('ko-KR') + '원', more ? 'sh-sell' : '', () => {
      const now = saleRows(), had = S.save.coins; S.save.coins = gain(had, sumOf(now)); now.forEach((r) => r.clear()); markDirty(); const got = S.save.coins - had;
      float(S.me.x, S.me.y - 30, '+' + got + '원'); burst(S.me.x, S.me.y - 20, PAL.gold, 14, true); UI.toast(got.toLocaleString('ko-KR') + '원 벌었어요'); upd(); redraw(); UI.hud();
    });
    sell.disabled = !total || full; sell.style.marginTop = '10px'; box.append(g, sell);
  };
  redraw();
});

export function shopInit() { addShelf({ id: 'seed', n: '씨앗 · 가구', open: () => true, fill: fillBase }); }
