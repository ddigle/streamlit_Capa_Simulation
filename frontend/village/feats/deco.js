// Purpose: 텃밭마을 꾸미기의 공통 — 내 집 · 내 농장의 꾸미기 몫 고르기, 꾸미기 판(DOM) 펴고 접기 · 갈래 줄, 손에 들기 · 들기 취소 · 창고에 넣기와 누르기 넘기기를 맡는다(무엇을 어떻게 놓고 집는지는 feats/deco_house.js · deco_farm.js).
import { $ } from '../base.js';
import { S, SC, UI } from '../state.js';
import { measureInsets, markDirty } from '../draw.js';
import { btn } from '../ui.js';
import { houseOps } from './deco_house.js';

// 장면마다의 몫 — 집은 바로 들이고, 농장은 그 시작 함수가 addDeco('f', ops) 로 건다(걸리지 않으면 내 농장에 꾸미기 판이 안 뜬다). ops 는 다음을 갖춘다:
//   label 단추 · 판의 이름 · tabs() → [{ id, n, has? }] 목록의 갈래(하나뿐이면 갈래 줄이 안 선다. has 는 고를 것이 있는 갈래 — 처음 펼 때 그리로) · fill(tab, list) 고른 갈래의 목록
//   (벽지 · 바닥 칸 #decoWalls · #decoFloors 는 접어 두고 넘긴다 — 펼 몫이 fill 에서 편다) · hint() 판 아래 한 줄
//   press(tx, ty, at) → 집었거나 놓았으면 참. at 은 누른 세상 점이고, 없으면 글쇠다(보는 쪽 앞 칸 — input.js frontSpot)
//   drag(tx, ty) · dragEnd() 칸 꾸밈 붓(hold.tile)을 든 채 누르고 지나는 칸마다 한 번 · 뗀 때 한 번
//   back(hold) → 온 데로 되돌렸나 · stow(hold) 창고에 넣고 알림 · keep(copy, hold) 든 것을 저장할 사본에 되돌려 셈 · cursor(ctx, sc, t) 올린 테 · 비친 그림
// 손에 든 것 hold = { t: id, r: 방향, from: 'inv' | 'room', orig: 집은 것, grip?: 집은 점, last?: 비칠 세상 점, tile?: 칸 꾸밈 붓의 번호, pin?: 공통이 적음 }
const farm = { ops: null };
export function addDeco(at, ops) { if (at === 'f') farm.ops = ops; }
// 지금 장면이 내 집 · 내 농장이면 그 몫, 아니면 null — 꾸밀 수 있는 곳인가를 가르는 자리는 이것 하나다
export function decoOps() {
  if (!S.scene || S.owner !== S.sid) return null;
  return S.scene === SC.h ? houseOps : S.scene === SC.f ? farm.ops : null;
}
// 든 것의 임자
const holder = () => decoOps() || houseOps;

// 꾸미기 판은 꾸미는 동안만 펼친다 — 평소에는 단추 하나라 방을 가리지 않는다
UI.deco = () => {
  const ops = decoOps(), d = $('#deco'); d.hidden = !ops;
  const on = !!ops && S.deco.on; d.classList.toggle('open', on); $('#stage').classList.toggle('decoOpen', on); $('#decoBody').hidden = !on; $('#bTurn').hidden = !on; $('#bStow').hidden = !on;
  if (ops) { d.setAttribute('aria-label', ops.label); const bd = $('#bDeco'); bd.classList.toggle('on', on); bd.setAttribute('aria-pressed', String(on)); bd.textContent = on ? '꾸미기 끝' : ops.label; }
  if (!on) { measureInsets(); return; }
  const hold = S.deco.hold; $('#bStow').disabled = !hold; $('#bTurn').disabled = !hold;
  fillTabs(ops.tabs());
  const fl = $('#furnList'); fl.textContent = ''; ops.fill(S.deco.tab, fl);
  $('#decoHint').textContent = ops.hint();
  measureInsets();
};
// 갈래 줄 — 고른 갈래가 이 장면에 없으면 고를 것이 있는 첫 갈래, 그것도 없으면 첫 갈래. 벽지 · 바닥 칸은 접어 두고 그 몫의 fill 이 편다.
// 줄의 갈래 수(data-n)로 몇 칸씩 설지를 village.css 의 꾸미기 판 칸(.dk-)이 정한다
function fillTabs(tabs) {
  if (!tabs.some((t) => t.id === S.deco.tab)) S.deco.tab = (tabs.find((t) => t.has) || tabs[0] || { id: '' }).id;
  for (const id of ['#decoWalls', '#decoFloors']) { const e = $(id); if (e) e.hidden = true; }
  const row = $('#decoTabs'); if (!row) return;
  row.textContent = ''; row.hidden = tabs.length < 2; if (row.hidden) return;
  row.setAttribute('data-n', String(tabs.length));
  let on = null;
  for (const { id, n } of tabs) {
    const b = btn(n, 'ghost', (ev) => { S.deco.tab = id; UI.deco(); if (ev && ev.detail === 0) { const now = $('#decoTabs .on'); if (now) now.focus(); } });
    b.classList.toggle('on', id === S.deco.tab); b.setAttribute('aria-pressed', String(id === S.deco.tab)); row.append(b);
    if (id === S.deco.tab) on = b;
  }
  // 옆으로 미는 줄(좁은 창)에서 켜진 갈래가 줄 밖이면 가운데로 민다 — 처음 펼 때 뒤쪽 갈래가 골라져도 보이게
  if (on && row.scrollWidth > row.clientWidth) {
    const a = row.getBoundingClientRect(), b = on.getBoundingClientRect();
    if (b.left < a.left || b.right > a.right) row.scrollLeft += b.left - a.left - (a.width - b.width) / 2;
  }
}

export function setDeco(on) {
  if (!on && S.deco.hold) cancelHold();
  if (on) { S.deco.pan = [0, 0]; S.deco.keys = false; }
  S.deco.on = on; S.me.path = null; UI.deco();
}
// 손에 든다 — 들고 있던 것은 온 데로 돌린다. byKey 는 목록 단추를 글쇠로 눌렀나(그러면 앞 칸에 비친다)
export function takeUp(hold, byKey) {
  if (S.deco.hold) cancelHold();
  S.deco.on = true; S.deco.keys = !!byKey; S.deco.hold = hold; UI.deco();
}
export function takeFromInv(id, byKey) {
  if (!S.save.inv[id]) return;
  if (S.deco.hold) cancelHold();
  S.save.inv[id]--; if (!S.save.inv[id]) delete S.save.inv[id];
  markDirty(); takeUp({ t: id, r: 0, from: 'inv' }, byKey);
}
// 눌러 집은 때 올려 둔 마우스 자리는 든 것이 쥔다(pin) — 들고 있는 동안은 비친 그림이 그 마우스를 따라가고, 손을 놓았을 때 마우스가 그대로면
// 그 자리를 걷는다. 집기 앞처럼 마우스를 움직여야 그 아래 가구에 테가 선다
const unpin = (h) => { if (h && h.pin && S.hover === h.pin) S.hover = null; };
// 손을 비운다 — 놓은 것을 낸다(온 데로 돌리는 일은 부르는 쪽이)
export function letGo() { const h = S.deco.hold; S.deco.hold = null; unpin(h); return h; }
// 들기 취소 — 온 데로 되돌리고, 제자리에 못 돌아가면 창고에
export function cancelHold() {
  if (!S.deco.hold) return; const ops = holder(), h = letGo();
  if (!ops.back(h)) ops.stow(h);
}
export function stow() {
  if (!S.deco.hold) return; const ops = holder(), h = letGo();
  ops.stow(h); UI.deco();
}
// 든 것을 저장할 사본 copy 에 제자리(또는 창고)에 있는 것으로 되돌려 센다 — 화면을 닫아도 잃지 않게
export function keepHold(copy) { const h = S.deco.hold; if (h) holder().keep(copy, h); }
// 꾸미는 동안 칸 (tx, ty) 를 눌렀다 — at 은 누른 세상 점(글쇠면 없음). 집었거나 놓았으면 참
export function decoClick(tx, ty, at) {
  const ops = decoOps(), had = S.deco.hold; if (!ops || !ops.press(tx, ty, at)) return false;
  const now = S.deco.hold; if (!had && now && at) now.pin = S.hover; else if (had && !now) unpin(had);
  return true;
}
