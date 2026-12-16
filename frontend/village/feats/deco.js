// Purpose: 텃밭마을 꾸미기의 공통 — 꾸미기 판(DOM) 펴고 접기 · 창고에서 꺼내기 · 들기 취소 · 창고에 넣기와 누르기 넘기기를 맡는다(무엇을 어떻게 놓고 집는지는 feats/deco_house.js).
import { $ } from '../base.js';
import { S, SC, UI } from '../state.js';
import { measureInsets, markDirty } from '../draw.js';
import { houseOps } from './deco_house.js';

// 꾸미기 판은 꾸미는 동안만 펼친다 — 평소에는 「집 꾸미기」 단추 하나라 방을 가리지 않는다
UI.deco = () => {
  const mine = S.scene === SC.h && S.owner === S.sid, d = $('#deco'); d.hidden = !mine;
  const on = mine && S.deco.on; d.classList.toggle('open', on); $('#stage').classList.toggle('decoOpen', on); $('#decoBody').hidden = !on; $('#bTurn').hidden = !on; $('#bStow').hidden = !on;
  if (!on) { if (mine) { const bd = $('#bDeco'); bd.classList.remove('on'); bd.setAttribute('aria-pressed', 'false'); bd.textContent = '집 꾸미기'; } measureInsets(); return; }
  const hold = S.deco.hold;
  const bd = $('#bDeco'); bd.classList.add('on'); bd.setAttribute('aria-pressed', 'true'); bd.textContent = '꾸미기 끝';
  $('#bStow').disabled = !hold; $('#bTurn').disabled = !hold;
  const fl = $('#furnList'); fl.textContent = ''; houseOps.fill(fl);
  $('#decoHint').textContent = houseOps.hint();
  measureInsets();
};

export function setDeco(on) { if (!on && S.deco.hold) cancelHold(); S.deco.on = on; S.me.path = null; UI.deco(); }
export function takeFromInv(id) {
  if (!S.save.inv[id]) return;
  if (S.deco.hold) cancelHold();
  S.deco.on = true; S.save.inv[id]--; if (!S.save.inv[id]) delete S.save.inv[id];
  S.deco.hold = { t: id, r: 0, from: 'inv' }; markDirty(); UI.deco();
}
// 들기 취소 — 온 데로 되돌리고, 제자리에 못 돌아가면 창고에
export function cancelHold() {
  const h = S.deco.hold; if (!h) return; S.deco.hold = null;
  if (!houseOps.back(h)) houseOps.stow(h);
}
export function stow() {
  const h = S.deco.hold; if (!h) return; S.deco.hold = null;
  houseOps.stow(h); UI.deco();
}
// 꾸미는 동안 칸 (tx, ty) 를 눌렀다 — at 은 누른 세상 점(글쇠면 없음)
export function decoClick(tx, ty, at) { houseOps.press(tx, ty, at); }
