// Purpose: 텃밭마을 출석 도장 이음 — 그날 처음 광장에 서면 뜨는 작은 카드(#stampCard)와 게시판 맨 위 도장판을 그리고, 찍기 · 닫기를 저장에 적는다.
import { $, today } from '../base.js';
import { PAL } from '../palette.js';
import { S, SC, UI, cv } from '../state.js';
import { burst, float, markDirty, markQuiet, movedAway, writeSave } from '../draw.js';
import { el, btn, thumb } from '../ui.js';
import { stampSprite } from '../art/stamp.js';
import { ECON, settleDays, shutStamp, stampOn, stampPay, stampShow, takeStamp } from '../rules/econ.js';

// 카드는 창이 아니다 — 걷기 · 말하기를 막지 않고 초점을 빼앗지 않는다. 띄우고 걷는 것은 느린 박자(stampTick) 하나가 정해서, 들어왔을 때 · 농장에서
// 돌아왔을 때 · 켜 둔 채 날이 바뀌었을 때가 모두 같은 길이다. from: 이때부터 띄운다 · until: 찍은 뒤 걷을 때 · day: 앞 박자에 본 오늘 · drawn: 카드에
// 그린 것 · told: 화면 읽기 프로그램에 알린 날 · board: 펼친 게시판의 도장판 다시 그리기
const ST = { card: null, row: null, go: null, from: 0, until: 0, day: 0, drawn: '', told: 0, board: null };
const STAY_MS = 700;

// 도장판 — 찍은 칸은 도장 그림, money 면 빈 칸에 받을 돈. hit 이면 마지막에 찍은 칸이 눌리는 움직임
function fill(box, scale, money, hit) {
  const on = stampOn(S.save.att, today()), spr = stampSprite(); box.textContent = '';
  for (let i = 1; i <= ECON.stamp.card; i++) {
    const c = el('span', i > on ? (stampPay(i) > ECON.stamp.pay ? 'more' : '') : hit && i === on ? 'on hit' : 'on', i > on && money ? stampPay(i) + '원' : null);
    if (i <= on) c.append(thumb(spr, spr.width * scale));
    box.append(c);
  }
  return on;
}
const done = () => S.save.att.d >= today();
// 앞날로 적힌 날이 있으면 오늘로 고쳐 적게 한다(시계가 뒤로 갔을 때)
const settle = () => { if (settleDays(S.save, today())) markQuiet(); };
const payText = () => ' · +' + stampPay(S.save.att.n + 1) + '원';
// 찍는다 — 찍었으면 참. 도장과 동전을 함께 바꾸고 2초 저장을 기다리지 않고 바로 적는다(창 둘이 엇갈릴 틈을 줄인다). 적다가 다른 창의 더 새 판이
// 들어왔으면 이 도장은 없던 것이 되므로 알리지 않는다
function press() {
  if (movedAway()) return false;
  settle(); const mine = S.save, pay = takeStamp(mine, today()); if (!pay) return false;
  markDirty(); writeSave(); if (S.save !== mine) return false;
  UI.hud(); float(S.me.x, S.me.y - 30, '+' + pay + '원'); burst(S.me.x, S.me.y - 20, PAL.gold, 14, true);
  $('#sayLive').textContent = '출석 도장을 찍었어요 · +' + pay + '원';
  return true;
}

// ---- 카드 ---------------------------------------------------------------------
function paintCard(hit) {
  const was = done(); ST.drawn = S.save.att.n + '|' + today();
  fill(ST.row, 1, false, hit); ST.go.disabled = was; ST.go.textContent = was ? '오늘은 찍었어요' : '출석 도장' + payText();
}
function showCard(on) {
  const c = ST.card, day = today();
  if (on && (c.hidden || ST.drawn !== S.save.att.n + '|' + day)) paintCard(false);
  if (c.hidden === !on) return;
  const had = c.contains(document.activeElement); c.hidden = !on;
  if (!on && had) cv.focus({ preventScroll: true });
  if (on && ST.told !== day) { ST.told = day; $('#sayLive').textContent = '오늘 출석 도장을 찍을 수 있어요'; }
}
// 카드가 설 자리인가 — 광장 · 열린 창 없음 · 청하기 카드나 놀이 판 없음 · 좁은 화면에서는 「사람들」 판 닫힘 · 밀린 창 아님
const clear = () => S.scene === SC.v && !UI.modalOpen() && !(UI.playBusy && UI.playBusy()) && !(!$('#side').hidden && matchMedia('(max-width:700px)').matches) && !movedAway();
export function stampTick(now) {
  if (!ST.card) return;
  const day = today();
  if (day !== ST.day) { ST.day = day; settle(); if (ST.board) ST.board(); }
  showCard((now < ST.until || (now >= ST.from && stampShow(S.save.att, day))) && clear());
}
// 이만큼 뒤부터 띄운다
export function stampWait(ms) { ST.from = performance.now() + ms; }
// 다른 창 · 다른 곳의 판을 불러온 뒤 — 거기서 찍었거나 닫았으면 걷는다(펼친 게시판은 부르는 쪽이 닫는다)
export function stampSaved() { if (!ST.card) return; ST.until = 0; stampTick(performance.now()); }
// × · Esc — 그날은 다시 안 뜬다(찍은 뒤 사라지기를 기다리던 카드면 걷기만)
function shut() {
  const day = today(); if (stampShow(S.save.att, day)) { shutStamp(S.save, day); markDirty(); }
  ST.until = 0; showCard(false);
}
export function stampInit() {
  const c = ST.card = $('#stampCard'), bar = el('div', 'stampDo'), x = btn('×', 'ghost', shut); x.setAttribute('aria-label', '닫기');
  ST.row = el('div', 'stampRow'); ST.row.setAttribute('aria-hidden', 'true');
  // 누르면 초점은 캔버스로 — 곧 사라질 단추에 남으면 초점이 문서 몸으로 떨어진다
  ST.go = btn('', 'on', () => { const hit = press(); cv.focus({ preventScroll: true }); if (!hit) { stampTick(performance.now()); return; } ST.until = performance.now() + STAY_MS; paintCard(true); });
  bar.append(ST.go, x); c.append(ST.row, bar);
  UI.stampEsc = () => { if (c.hidden) return false; shut(); return true; };
}

// ---- 게시판 -------------------------------------------------------------------
export function stampBoard(card) {
  const box = el('div', 'stampGrid'); box.setAttribute('role', 'img');
  const go = btn('', 'on', () => { const hit = press(); if (box.isConnected) { $('.x', card).focus({ preventScroll: true }); paint(hit); } });
  const paint = (hit) => {
    const on = fill(box, 2, true, hit); box.setAttribute('aria-label', '도장 ' + ECON.stamp.card + '칸 가운데 ' + on + '칸 찍음');
    go.disabled = done(); go.textContent = done() ? '오늘은 찍었어요' : '도장 찍기' + payText();
  };
  ST.board = () => { if (box.isConnected) paint(false); };
  card.append(el('h3', null, '출석 도장'), box, go); paint(false);
}
