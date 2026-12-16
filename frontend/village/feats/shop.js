// Purpose: 텃밭마을 가게 · 출하 상자 창 — 씨앗과 가구를 동전으로 사고, 거둔 작물을 모두 판다.
import { PAL } from '../palette.js';
import { ART, S, UI } from '../state.js';
import { burst, float, markDirty } from '../draw.js';
import { el, btn, thumb } from '../ui.js';
import { furnSprite } from '../art/furniture.js';
import { CROPS } from '../rules/farm.js';
import { FURN } from '../rules/house.js';

function coinLine(card) { const p = el('p', 'mark', ''); const upd = () => (p.textContent = '가진 돈 ' + S.save.coins.toLocaleString('ko-KR') + '원'); upd(); card.append(p); return upd; }
UI.shop = () => UI.open('씨앗 · 가구 가게', (card) => {
  const upd = coinLine(card); const refreshers = [];
  card.append(el('h3', null, '씨앗'));
  const g1 = el('div', 'goods'); card.append(g1);
  CROPS.forEach((c, ci) => {
    const g = el('div', 'good'); const info = el('div'); const have = el('span');
    info.append(el('b', null, c.n + ' 씨앗'), el('span', null, c.seed + '원 · ' + c.days + '일 · 팔면 ' + c.sell + '원' + (c.regrow ? ' · 다시 열림' : '')), el('br'), have);
    const b = btn('사기', '', () => { if (S.save.coins < c.seed) return UI.toast('돈이 모자라요'); S.save.coins -= c.seed; S.save.seeds[ci]++; markDirty(); UI.hotbar(); all(); });
    const r = () => { have.textContent = '가진 것 ' + S.save.seeds[ci] + '개'; b.disabled = S.save.coins < c.seed; }; refreshers.push(r);
    g.append(thumb(ART.icon['seed' + ci], 40), info, b); g1.append(g);
  });
  card.append(el('h3', null, '가구'));
  const g2 = el('div', 'goods'); card.append(g2);
  for (const f of FURN) {
    const g = el('div', 'good'); const info = el('div'); const have = el('span');
    info.append(el('b', null, f.n), el('span', null, f.price + '원 · ' + f.w + '×' + f.h + '칸' + (f.layer === 'wall' ? ' · 벽' : f.layer === 'floor' ? ' · 바닥' : '')), el('br'), have);
    const b = btn('사기', '', () => { if (S.save.coins < f.price) return UI.toast('돈이 모자라요'); S.save.coins -= f.price; S.save.inv[f.id] = (S.save.inv[f.id] || 0) + 1; markDirty(); UI.toast(f.n + ' 샀어요 — 집 창고에 들어갔어요'); all(); });
    const r = () => { const placed = S.save.house.items.filter((it) => it.t === f.id).length; have.textContent = '창고 ' + (S.save.inv[f.id] || 0) + ' · 집에 ' + placed; b.disabled = S.save.coins < f.price; }; refreshers.push(r);
    g.append(thumb(furnSprite(f.id, 0), 40), info, b); g2.append(g);
  }
  function all() { upd(); refreshers.forEach((r) => r()); }
  all();
});
UI.bin = () => UI.open('출하 상자', (card) => {
  const upd = coinLine(card); const box = el('div'); card.append(box);
  const redraw = () => {
    box.textContent = ''; let total = 0;
    const g = el('div', 'goods');
    CROPS.forEach((c, ci) => { const n = S.save.crops[ci]; total += n * c.sell; const it = el('div', 'good'); const info = el('div'); info.append(el('b', null, c.n + ' ' + n + '개'), el('span', null, '하나에 ' + c.sell + '원')); it.append(thumb(ART.crop[ci][c.days], 40), info); g.append(it); });
    box.append(g);
    const sell = btn(total ? '모두 팔기 · ' + total.toLocaleString('ko-KR') + '원' : '팔 것이 없어요', '', () => {
      S.save.coins += total; S.save.crops = [0, 0, 0]; markDirty(); float(S.me.x, S.me.y - 30, '+' + total + '원'); burst(S.me.x, S.me.y - 20, PAL.gold, 14, true); UI.toast(total.toLocaleString('ko-KR') + '원 벌었어요'); upd(); redraw(); UI.hud();
    });
    sell.disabled = !total; sell.style.marginTop = '10px'; box.append(sell);
  };
  redraw();
});
