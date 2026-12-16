// Purpose: 텃밭마을 집 꾸미기 이음 — 꾸미기 판(DOM)과 가구 꺼내기 · 놓기 · 집기 · 창고에 넣기 · 취소를 맡는다.
import { PAL } from '../palette.js';
import { $ } from '../base.js';
import { S, SC, UI } from '../state.js';
import { measureInsets, burst, markDirty, houseChanged, furnDrawn } from '../draw.js';
import { el, thumb } from '../ui.js';
import { meBox } from '../input.js';
import { furnSprite } from '../art/furniture.js';
import { FLOORS, WALLS, FURN, FURN_BY, HOUSE_MAX, canPlace, itemAt, pickItem, holdTile, GRIP } from '../rules/house.js';

// 꾸미기 판은 꾸미는 동안만 펼친다 — 평소에는 「집 꾸미기」 단추 하나라 방을 가리지 않는다
UI.deco = () => {
  const mine = S.scene === SC.h && S.owner === S.sid, d = $('#deco'); d.hidden = !mine;
  const on = mine && S.deco.on; d.classList.toggle('open', on); $('#stage').classList.toggle('decoOpen', on); $('#decoBody').hidden = !on; $('#bTurn').hidden = !on; $('#bStow').hidden = !on;
  if (!on) { if (mine) { const bd = $('#bDeco'); bd.classList.remove('on'); bd.setAttribute('aria-pressed', 'false'); bd.textContent = '집 꾸미기'; } measureInsets(); return; }
  const h = S.save.house, hold = S.deco.hold;
  const bd = $('#bDeco'); bd.classList.add('on'); bd.setAttribute('aria-pressed', 'true'); bd.textContent = '꾸미기 끝';
  $('#bStow').disabled = !hold; $('#bTurn').disabled = !hold;
  const fl = $('#furnList'); fl.textContent = '';
  const ids = FURN.filter((f) => S.save.inv[f.id] || (hold && hold.t === f.id));
  for (const f of ids) {
    const b = el('button', 'fi' + (hold && hold.t === f.id ? ' on' : '')); b.type = 'button';
    b.append(thumb(furnSprite(f.id, 0), 34), el('span', null, f.n), el('span', 'n', String(S.save.inv[f.id] || 0)));
    b.onclick = () => takeFromInv(f.id);
    fl.append(b);
  }
  if (!ids.length) fl.append(el('p', 'note', '창고가 비었어요 — 마을 가게에서 가구를 사요'));
  const sw = (box, arr, cur, set) => { box.textContent = ''; arr.forEach((a, i) => { const b = el('button', i === cur ? 'on' : ''); b.type = 'button'; b.style.background = a.c; b.title = a.n; b.setAttribute('aria-label', a.n); b.setAttribute('aria-pressed', String(i === cur)); b.onclick = () => { set(i); houseChanged(); UI.deco(); }; box.append(b); }); };
  sw($('#wallSw'), WALLS, h.w, (i) => (h.w = i)); sw($('#floorSw'), FLOORS, h.f, (i) => (h.f = i));
  $('#decoHint').textContent = hold ? FURN_BY[hold.t].n + ' 들고 있어요 — 방바닥을 누르면 놓여요 · R 방향 · Del 창고 · Esc 취소' : '가구를 고르고 방바닥을 누르면 놓여요. 놓인 가구를 누르면 다시 집어요. 가구는 ' + HOUSE_MAX + '개까지 둘 수 있어요.';
  measureInsets();
};

// ---- 집 꾸미기 ----------------------------------------------------------------
export function setDeco(on) { if (!on && S.deco.hold) cancelHold(); S.deco.on = on; S.me.path = null; UI.deco(); }
function takeFromInv(id) {
  if (!S.save.inv[id]) return;
  if (S.deco.hold) cancelHold();
  S.deco.on = true; S.save.inv[id]--; if (!S.save.inv[id]) delete S.save.inv[id];
  S.deco.hold = { t: id, r: 0, from: 'inv' }; markDirty(); UI.deco();
}
export function cancelHold() {
  const h = S.deco.hold; if (!h) return; S.deco.hold = null;
  // 제자리에 그사이 내가 서 있으면 창고로
  const back = h.from === 'room' && canPlace(S.save.house, h.orig.t, h.orig.x, h.orig.y, null, S.scene === SC.h ? meBox() : null);
  if (back) { S.save.house.items.push(h.orig); houseChanged(); }
  else { S.save.inv[h.t] = (S.save.inv[h.t] || 0) + 1; markDirty(); if (h.from === 'room') UI.toast(FURN_BY[h.t].n + ' 창고에 넣었어요'); }
}
export function stow() {
  const h = S.deco.hold; if (!h) return; S.deco.hold = null;
  S.save.inv[h.t] = (S.save.inv[h.t] || 0) + 1; markDirty(); UI.toast(FURN_BY[h.t].n + ' 창고에 넣었어요'); UI.deco();
}
// 빈손이면 집는다 — 누른 세상 점 at 이 있으면 그 점에 보이는 가구를, 없으면(글쇠) 칸 (tx, ty) 의 가구를. 들었으면 놓는다(글쇠로는 놓지 않는다).
// 든 것(hold)은 집은 점 grip 과, 올린 자리가 없을 때 비쳐 보일 마지막 세상 점 last 를 함께 지닌다 — 창고에서 막 꺼낸 것에는 둘 다 없다
export function decoClick(tx, ty, at) {
  const h = S.save.house, hold = S.deco.hold;
  if (hold) {
    if (h.items.length >= HOUSE_MAX) { UI.toast('집에는 가구를 ' + HOUSE_MAX + '개까지 둘 수 있어요'); return; }
    const [x, y] = holdTile(hold.t, ...at, hold.grip);
    if (canPlace(h, hold.t, x, y, null, meBox())) {
      h.items.push({ t: hold.t, x, y, r: hold.r }); S.deco.hold = null; houseChanged();
      const f = FURN_BY[hold.t]; burst((x + f.w / 2) * 16, (y + f.h) * 16 - 4, PAL.sparkle, 8, true); UI.deco();
    } else UI.toast('여기엔 놓을 수 없어요');
    return;
  }
  const it = at ? pickItem(h, ...at, furnDrawn) : itemAt(h, tx, ty);
  if (!it) return;
  const grip = at ? [at[0] - it.x * 16, at[1] - it.y * 16] : GRIP;
  h.items.splice(h.items.indexOf(it), 1); S.deco.hold = { t: it.t, r: it.r, from: 'room', orig: it, grip, last: { x: it.x * 16 + grip[0], y: it.y * 16 + grip[1] } };
  S.hover = null; houseChanged(); UI.deco();
}
