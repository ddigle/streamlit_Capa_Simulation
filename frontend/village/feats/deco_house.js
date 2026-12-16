// Purpose: 텃밭마을 집 꾸미기의 집 몫 — 가구 목록 · 벽지와 바닥 단추 · 안내 글, 가구 놓기 · 집기 · 제자리나 창고로 되돌리기(저장할 사본에도), 올린 가구의 테와 든 가구의 비친 그림을 맡는다.
import { PAL } from '../palette.js';
import { $ } from '../base.js';
import { S, SC, UI } from '../state.js';
import { drawnIn, furnSpot } from '../scenes/house.js';
import { burst, markDirty, houseChanged } from '../draw.js';
import { el, thumb } from '../ui.js';
import { frontSpot, meBox } from '../input.js';
import { takeFromInv } from './deco.js';
import { furnSprite } from '../art/furniture.js';
import { FLOORS, WALLS, FURN_ALL, FURN_BY, houseMax, bodyBox, canPlace, itemAt, pickItem, holdTile } from '../rules/house.js';

// 내 집에 둘 수 있는 가구 수 — 집 단계마다 다르다
const most = () => houseMax(S.save.house.z || 0);
// 든 가구가 놓일 왼쪽 위 칸 — 세상 점 at 을 누르거나 가리켰으면 집은 점(grip)이 그 점에 오는 칸, 글쇠면(at 없음) 보는 쪽 바로 앞
function landing(hold, at) { const f = FURN_BY[hold.t]; return at ? holdTile(hold.t, ...at, hold.grip, S.save.house.z || 0) : frontSpot(f.w, f.h); }
// 공통(feats/deco.js)이 부르는 한 벌(꼴은 그 파일 머리에) — 남의 집은 꾸밀 수 없으니 집은 늘 내 집(S.save.house)이다. 서로 들이는 파일의 이름은 함수 안에서만 쓴다
export const houseOps = {
  label: '집 꾸미기',
  tabs: () => [{ id: 'furn', n: '가구' }],
  // 목록 fl 에 창고의 가구(든 것도)를 늘어놓고, 벽지 · 바닥 단추를 새로 짓는다
  fill(tab, fl) {
    const h = S.save.house, hold = S.deco.hold;
    const ids = FURN_ALL.filter((f) => S.save.inv[f.id] || (hold && hold.t === f.id));
    for (const f of ids) {
      const b = el('button', 'fi' + (hold && hold.t === f.id ? ' on' : '')); b.type = 'button';
      b.append(thumb(furnSprite(f.id, 0), 34), el('span', null, f.n), el('span', 'n', String(S.save.inv[f.id] || 0)));
      b.onclick = (ev) => takeFromInv(f.id, !!ev && ev.detail === 0);
      fl.append(b);
    }
    if (!ids.length) fl.append(el('p', 'note', '창고가 비었어요 — 마을 가게에서 가구를 사요'));
    const sw = (box, arr, cur, set) => { box.textContent = ''; arr.forEach((a, i) => { const b = el('button', i === cur ? 'on' : ''); b.type = 'button'; b.style.background = a.c; b.title = a.n; b.setAttribute('aria-label', a.n); b.setAttribute('aria-pressed', String(i === cur)); b.onclick = () => { set(i); houseChanged(); UI.deco(); }; box.append(b); }); };
    sw($('#wallSw'), WALLS, h.w, (i) => (h.w = i)); sw($('#floorSw'), FLOORS, h.f, (i) => (h.f = i));
  },
  hint() {
    const hold = S.deco.hold;
    return hold ? FURN_BY[hold.t].n + ' 들고 있어요 — 방바닥을 누르면 놓여요 · R 방향 · Del 창고 · Esc 취소' : '가구를 고르고 방바닥을 누르면 놓여요. 놓인 가구를 누르면 다시 집어요. 가구는 ' + most() + '개까지 둘 수 있어요.';
  },
  // 빈손이면 집는다 — 누른 세상 점 at 이 있으면 그 점에 보이는 가구를, 없으면(글쇠) 칸 (tx, ty) 의 가구를. 들었으면 놓는다. 집었거나 놓았으면 참.
  // 든 것(hold)은 집은 점 grip(눌러 집었을 때만)과, 올린 자리가 없을 때 비쳐 보일 마지막 세상 점 last 를 함께 지닌다 — 창고에서 막 꺼낸 것에는 둘 다 없다
  press(tx, ty, at) {
    const h = S.save.house, hold = S.deco.hold;
    if (hold) {
      if (h.items.length >= most()) { UI.toast('집에는 가구를 ' + most() + '개까지 둘 수 있어요'); return false; }
      const [x, y] = landing(hold, at);
      if (!canPlace(h, hold.t, x, y, null, meBox(), h.z)) { UI.toast('여기엔 놓을 수 없어요'); return false; }
      h.items.push({ t: hold.t, x, y, r: hold.r }); S.deco.hold = null; houseChanged();
      const f = FURN_BY[hold.t]; burst((x + f.w / 2) * 16, (y + f.h) * 16 - 4, PAL.sparkle, 8, true); UI.deco(); return true;
    }
    const it = at ? pickItem(h, ...at, drawnIn(h)) : itemAt(h, tx, ty);
    if (!it) return false;
    const [x, y] = at || [it.x * 16 + 8, it.y * 16 + 8];
    h.items.splice(h.items.indexOf(it), 1); S.deco.hold = { t: it.t, r: it.r, from: 'room', orig: it, grip: at && [x - it.x * 16, y - it.y * 16], last: { x, y } };
    if (!at) S.hover = null; // 글쇠로 집으면 놓아둔 마우스 자리에 비치지 않게
    houseChanged(); UI.deco(); return true;
  },
  // 들던 것 h 를 온 데로 — 창고에서 꺼낸 것은 창고로 조용히, 집은 것은 제자리로. 제자리에 그사이 내가 서 있으면 되돌리지 않고 거짓(그때는 stow)
  back(h) {
    if (h.from !== 'room') { toInv(h); return true; }
    const house = S.save.house; if (!canPlace(house, h.orig.t, h.orig.x, h.orig.y, null, S.scene === SC.h ? meBox() : null, house.z)) return false;
    house.items.push(h.orig); houseChanged(); return true;
  },
  // 들던 것 h 를 창고에 넣고 알린다
  stow(h) { toInv(h); UI.toast(FURN_BY[h.t].n + ' 창고에 넣었어요'); },
  // 저장할 사본 c 에는 든 것이 제자리(또는 창고)에 있는 것으로 센다
  keep(c, h) { if (h.from === 'room') c.house.items.push(h.orig); else c.inv[h.t] = (c.inv[h.t] || 0) + 1; },
  // 빈손이면 올린 가구에 테를, 들었으면 놓일 칸에 비친 그림과 놓을 수 있는지의 테를 그린다
  cursor(ctx) {
    // 든 가구는 집은 점이 마우스에 붙은 채 따라오고, 올린 자리가 없으면(손가락을 뗌) 마지막 자리(hold.last)에 비쳐 보인다. 글쇠로 집거나 놓던 중이면 앞 칸을 본다
    const house = S.save.house, hold = S.deco.hold, h = S.hover || (hold && hold.last), at = S.deco.keys ? null : h && [h.x, h.y]; if (!S.deco.keys && !at) return;
    if (hold) {
      const f = FURN_BY[hold.t], [tx, ty] = landing(hold, at); const ok = canPlace(house, hold.t, tx, ty, null, meBox(), house.z);
      ctx.globalAlpha = 0.75; ctx.drawImage(furnSprite(hold.t, hold.r), ...furnSpot({ t: hold.t, x: tx, y: ty })); ctx.globalAlpha = 1;
      ctx.strokeStyle = ok ? PAL.placeOk : PAL.placeBad; ctx.lineWidth = 1; ctx.strokeRect(tx * 16 + 0.5, ty * 16 + 0.5, f.w * 16 - 1, f.h * 16 - 1);
    } else { const it = at ? pickItem(house, ...at, drawnIn(house)) : itemAt(house, ...frontSpot()); if (it) { const b = bodyBox(it); ctx.strokeStyle = PAL.gold; ctx.lineWidth = 1; ctx.strokeRect(b.x + 0.5, b.y + 0.5, b.w - 1, b.h - 1); } }
  },
};
function toInv(h) { S.save.inv[h.t] = (S.save.inv[h.t] || 0) + 1; markDirty(); }
