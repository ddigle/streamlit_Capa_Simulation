// Purpose: 텃밭마을 같이 놀기 흐름 — 놀이 고르기, 청하기 카드(받은 것 · 보낸 것), 허브가 준 판 장 따르기와 놀이 판(접으면 작은 단추) · 둔 수 보내기 · 놀이 글쇠, 다시 이어짐 · 끊김 · 나가기, 자리 비움 표지, 이긴 보상과 전적을 저장에 적는 일을 맡는다.
import { $, bridgeCall, NAME_MAX, today } from '../base.js';
import { BRIDGE, NET, S, UI, cv } from '../state.js';
import { float, markDirty, measureInsets, movedAway } from '../draw.js';
import { nameOf } from '../net.js';
import { el, btn, showSide } from '../ui.js';
import { setDeco } from './deco.js';
import { acrossFrom } from './sit.js';
import { dmNear, dmOn, eatEnter, fitList, freeFirst, heldEnter, isBlocked, nearLines, refusesPlay, sendNear, setHidden, setText, shutOf } from './dm.js';
import { cleanText } from '../rules/text.js';
import { lineNote } from '../rules/dm.js';
import { countGame, ECON, payWin, recountGame } from '../rules/econ.js';
import { aimAt, pushAt, secText } from '../rules/play.js';
import { FLY_MS, hitPlay, OPEN_MS, paintPlay, playMoves, playSize } from '../art/play.js';

// 판정은 허브 한 곳(api/community_games.py) — 여기서는 허브가 준 장을 그리고 낸 수를 보낼 뿐이다. 장은 사건이 아니라 매번 판 전체라 마지막 것만 있으면 된다.
// room: 지금 앉은 판의 마지막 장 · hub: 그 장을 준 서버를 가르는 내 사람 열쇠 · fold: 접음 · due · back · more: 차례 · 끊긴 상대 · 다시 하기의 남은 시간이 끝나는 때 ·
// shownAt: 새로 펼친 것이 온 때(움직임이 끝난 뒤에야 이긴 쪽 · 점수를 글로 알린다) · freeAt: 단추의 뜻이 바뀌어(판이 섬 · 새로 펼침 · 각도를 멈춤) 이때까지는 누름을 받지 않는다 · ended: 끝 글을 펼친 판에서 보였나 · news · bonus: 그때 읽어 줄 글 · 띄울 돈 · pick · cur · gauge · put: 화면만의 값(art/play.js 의 ui — 고르는 돌 · 글쇠 칸 · 게이지 · 낸 값) · pend: 답을 기다리는 내 수 ·
// asked · mine: 받은 청하기 · 보낸 청하기 · left: 내가 일어난 판(허브가 알 때까지 bye 를 다시 보낸다. lost: 나가며 전적에 짐으로 셌나) · seen: 두던 것을 이 창에서 본 판 · wait: 보낸 말 번호 → 답을 받을 곳 · after: 한 묶음을 다 읽은 뒤 할 일 ·
// look: 판을 다시 달라는 말 · eager: 방금 「받기」 를 누른 때 · aw: 탭 숨김 표지(한 번도 안 숨었으면 undefined)
const PL = {
  ui: null, room: null, hub: '', fold: false, due: 0, back: 0, more: 0, shownKey: '', shownAt: NaN, freeAt: -1e9, ended: false, looks: ['00000', '00000'], wears: ['', ''], paid: 0, news: '', bonus: 0, opening: false, rest: false,
  pick: null, cur: null, gauge: null, gaugeKey: '', put: null, pend: null, asked: [], mine: null, left: new Map(), seen: new Set(), wait: new Map(), after: [],
  look: null, lookAt: -1e9, eager: -1e9, aw: undefined,
};
const GAMES = { om: '오목', rp: '가위바위보', ho: '홀짝', sh: '신발 멀리 던지기' };
const HANDS = ['가위', '바위', '보'];
// TAP_MS: 막 바뀐 자리를 누르던 손(두 번 누름)은 이만큼 받지 않는다
const ASK_MS = 15000, LATE_MS = 5000, WAIT_MS = 6000, TAP_MS = 350, SIZE = 15;
// 판을 그림 왼쪽 · 나머지 오른쪽으로 세우는 창 — village.css 의 같은 조건과 함께 바꾼다
const LOW = '(min-width:701px) and (max-height:720px),(min-width:540px) and (max-height:600px)';
const OFFLINE = '연결이 끊겨 있어요 — 다시 이어지면 할 수 있어요', TOO_FAST = '너무 빨라요 — 다시 눌러 주세요';
const BUSY = '놀이 중이에요', NO_ROOM = '놀이 판이 다 찼어요';
// 청하지 못한 까닭(허브 코드) · 청하기가 끝난 까닭. 막음과 받지 않음은 허브가 한 코드(closed)로 준다
const ASK_WHY = { busy: BUSY, closed: '청하기를 받지 않아요', old: '상대 화면이 옛 판이에요', rate: '조금 뒤에 다시 청해요', away: '자리를 비웠어요', gone: '마을에 없어요', full: NO_ROOM };
const END_WHY = { no: '거절했어요', late: '응답이 없어요', gone: '마을에 없어요', busy: BUSY, full: NO_ROOM };
const now = () => performance.now();
const can = (k) => !!BRIDGE && !!BRIDGE.room && typeof BRIDGE.room[k] === 'function';
const num = (v) => (Number.isFinite(v) && v > 0 ? v : 0);
const slim = () => matchMedia('(max-width:700px)').matches;
// 편 놀이 판과 편 꾸미기 판이 함께 설 자리가 없는 창 — 좁거나, 낮아서 놀이 판이 옆으로 누운(LOW) 창이다(950 = village.css 의 두 판 폭 300 · 620 과
// 여백). 여기서는 둘 가운데 하나만 편다
const tight = () => matchMedia('(max-width:700px),(max-width:950px) and (max-height:720px)').matches;
const calm = () => typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
// 을 · 를
const eul = (w) => w + ((w.charCodeAt(w.length - 1) - 0xac00) % 28 ? '을' : '를');
const peerBy = (by) => { for (const e of NET.peers.values()) if (e.by === by) return e; return null; };
const hubKey = () => { const me = BRIDGE && bridgeCall(() => BRIDGE.me(), null); return me && typeof me.by === 'string' ? me.by : ''; };

// 바깥 틀 · 허브가 모두 놀이를 아는가 — 아니면(옛 허브 · 끄개 · 옛 바깥 틀) 놀이 단추가 없다. 그 사람 화면이 아는가는 허브가 찍은 이름표(cp)
export const playOn = () => !!NET.feat && NET.feat.play && can('send') && can('onMessage');
export const hearsPlay = (e) => e.cp.includes('play');
const playing = () => !!PL.room && !PL.room.done;
const myTurn = () => playing() && PL.room.turn;
const rival = () => PL.room.seats[1 - PL.room.me];
const rivalName = () => cleanText(rival().name, NAME_MAX).trim() || '이웃';
// 손을 흔들거나 신발이 날고 있나 — 펼치기(떨어지기) 전에는 점수 · 거리 · 이긴 쪽을 글로 먼저 알리지 않는다
const openMs = () => (PL.room.g === 'sh' ? FLY_MS : OPEN_MS);
const opening = () => !!PL.room && !calm() && now() - PL.shownAt < openMs();
// 낼 것을 받지 않는 동안 — 펼치는 중이거나, 단추의 뜻이 막 바뀌어 앞 것을 두 번 누른 손일 수 있다. 단추도 그동안 꺼진 표지다
const resting = () => opening() || now() < PL.freeAt;
const canAgain = () => !!PL.room && !!PL.room.again && now() < PL.more;
// 청하기 카드(받은 것 · 보낸 것)가 떠 있거나 판에 앉아 있다 — 접었어도, 끝난 판이 아직 떠 있어도
UI.playBusy = () => !!PL.room || !!PL.mine || PL.asked.length > 0;
// 놀이 탁자에 마주 앉아 지금 같이 놀자고 할 수 있는 이웃(머리 위 안내 · 앉은 채 Space 가 쓴다)
const asking = () => !!PL.mine || PL.asked.length > 0;
export function tableMate() {
  if (!playOn() || playing() || asking()) return null;
  const e = acrossFrom(); return e && e.by && hearsPlay(e) && !isBlocked(e) ? e : null;
}
// 놀이 탁자에 앉은 채 누른 Space · 탁자 — 맞은편에 같이 놀 이웃이 있으면 놀이를 고른다. 청하기 카드가 떠 있으면 아무것도 하지 않는다(답을 기다리며 누른 손이
// 걸상에서 일으키거나 고르기 창을 띄우지 않게). 둘 다 아니면 거짓
export function tableGo() { const e = tableMate(); if (e) askPlay(e); return !!e || (asking() && !!acrossFrom()); }

// ---- 허브에 말하기 ----------------------------------------------------------------
// 말 하나를 보내고 받음 확인(ok, 까닭)을 done 에 준다 — 6초 안에 안 오면 까닭 'dunno'. 끊겨 있어 못 보냈으면 거짓
function tell(k, to, b, done) {
  const i = NET.connected && can('send') ? bridgeCall(() => BRIDGE.room.send(k, to, b), null) : null; if (i === null) return false;
  PL.wait.set(i, { at: now(), done }); return true;
}
function answered(i, ok, code) { const w = PL.wait.get(i); if (!w) return; PL.wait.delete(i); w.done(ok, code); }
const tryAgain = (code) => code === 'rate' || code === 'dunno' || code === 'lost';
// 지금 앉은 판을 다시 달라 — 받을 때까지(통이 비었으면 다음 박자에 다시)
function askLook() { PL.look = { busy: false }; pumpLook(); }
function pumpLook() {
  const l = PL.look; if (!l || l.busy || !playOn()) return; PL.lookAt = now();
  l.busy = tell('look', null, null, (ok, code) => { l.busy = false; if (PL.look === l && (ok || !tryAgain(code))) PL.look = null; });
}
// 일어난 판을 허브에 알린다 — 허브가 모르면 상대는 내 차례를 끝까지 기다린다
function pumpLeft() {
  for (const [tb, l] of PL.left) if (!l.told && !l.busy) l.busy = tell('bye', null, { tb }, (ok, code) => { l.busy = false; l.told = ok || !tryAgain(code); });
  while (PL.left.size > 8) PL.left.delete(PL.left.keys().next().value);
}

// ---- 청하기 ---------------------------------------------------------------------
// 놀이 고르기 — 사람 카드 「같이 놀기」 와 놀이 탁자 Space 가 함께 쓴다. 막은 사람이면 먼저 묻는다
export function askPlay(e) {
  if (!playOn() || !e || !e.by || e.by === S.sid || freeFirst(e, askPlay) || !hearsPlay(e)) return;
  if (playing()) { UI.toast(BUSY); return; }
  const by = e.by, name = nameOf(e);
  UI.open(name + ' 님과 같이 놀기', (card) => {
    const box = el('div', 'games'); card.append(box);
    for (const [g, label] of Object.entries(GAMES)) box.append(btn(label, '', () => { UI.close(); invite(by, name, g); }));
  });
}
function invite(by, name, g) {
  if (playing() || PL.mine) { UI.toast(playing() ? BUSY : '먼저 청한 것의 답을 기다리고 있어요'); return; }
  const m = { by, name, g, id: null, due: now() + ASK_MS, drop: false };
  const sent = tell('inv', by, { g }, (ok, code) => { if (ok || code === 'dunno' || PL.mine !== m) return; PL.mine = null; UI.toast(name + ' 님 · ' + (Object.hasOwn(ASK_WHY, code) ? ASK_WHY[code] : '청하지 못했어요')); });
  if (!sent) { UI.toast(OFFLINE); return; }
  PL.mine = m; paint();
}
// 청하기를 거둔다 — 번호가 아직 안 왔으면 온 뒤에, 통이 비었으면 다음 박자에 다시
function withdraw() { const m = PL.mine; if (!m) return; m.drop = true; pumpDrop(); paint(); }
function pumpDrop() {
  const m = PL.mine; if (!m || !m.drop || !m.id || m.busy) return;
  m.busy = tell('cxl', null, { ask: m.id }, (ok, code) => { m.busy = false; if (PL.mine === m && !tryAgain(code)) PL.mine = null; });
}
// 막은 사람 · 「놀이 청하기 받기: 끔」 은 허브가 거른다 — 여기서는 그 틈(서버가 다시 떠 막은 목록이 아직 안 실린 때 · 카드가 뜬 뒤 막음)에 온 것을 조용히 거절한다
const unwanted = (a) => refusesPlay() || shutOf(a.by, a.name);
function dropAsk(a) { PL.asked = PL.asked.filter((x) => x !== a); }
function refuse(a) { dropAsk(a); tell('ans', null, { ask: a.id, yes: false }, () => {}); }
function accept(a) {
  if (a.busy) return; PL.eager = now();
  a.busy = tell('ans', null, { ask: a.id, yes: true }, (ok, code) => {
    a.busy = false; if (code === 'rate') { UI.toast(TOO_FAST); return; } dropAsk(a);
    // 서로 청하고 함께 받았으면 먼저 닿은 쪽의 판이 선다 — 그 사람과 이미 앉았으면 알리지 않는다
    if (!ok && code !== 'dunno') PL.after.push(() => { if (!playing() || rival().by !== a.by) UI.toast(a.name + ' 님 · ' + (code === 'full' ? NO_ROOM : '청하기가 이미 끝났어요')); });
  });
  if (!a.busy) UI.toast(OFFLINE);
}
function onAsked(it) {
  const who = it.to || it.from, name = cleanText(who && who.name, NAME_MAX).trim();
  if (typeof it.ask !== 'string' || !who || typeof who.by !== 'string' || !who.by || !name || !Object.hasOwn(GAMES, it.g)) return;
  const due = now() + num(it.ms);
  // 내가 보낸 청하기 — 거둘 번호와 남은 시간
  if (it.to) { PL.mine = Object.assign(PL.mine && PL.mine.by === who.by ? PL.mine : { by: who.by, name, g: it.g, drop: false }, { id: it.ask, due }); pumpDrop(); return; }
  const a = { id: it.ask, by: who.by, name, g: it.g, due, at: now(), busy: false };
  if (unwanted(a)) { refuse(a); return; }
  PL.asked = [...PL.asked.filter((x) => x.id !== a.id), a]; say(name + ' 님이 ' + eul(GAMES[a.g]) + ' 청해요');
}
// 끝난 청하기 — 한쪽이 다른 판에 앉아 끝난 것(busy)은 내가 앉은 것이면 알리지 않는다(판 장이 뒤따라 온다)
function onAskEnd(it) {
  PL.asked = PL.asked.filter((a) => a.id !== it.ask);
  const m = PL.mine; if (!m || m.id !== it.ask) return; PL.mine = null;
  if (!m.drop && Object.hasOwn(END_WHY, it.why)) PL.after.push(() => { if (it.why !== 'busy' || !playing()) UI.toast(m.name + ' 님 · ' + END_WHY[it.why]); });
}

// ---- 판 장 ----------------------------------------------------------------------
const isSheet = (r) => typeof r.tb === 'string' && Object.hasOwn(GAMES, r.g) && (r.me === 0 || r.me === 1) && Number.isInteger(r.n) && !!r.st && typeof r.st === 'object'
  && Array.isArray(r.seats) && r.seats.length === 2 && r.seats.every((s) => s && typeof s.by === 'string');
// 이긴 보상 — 번호(rw)는 끝난 판의 모든 장에 되풀이해 오고, 이미 받은 번호는 rules/econ.js 가 0 으로 거른다
function takePay(r) {
  if (typeof r.rw !== 'string' || !S.save) return 0;
  const n = payWin(S.save, { rw: r.rw, g: r.g, day: today() }); if (!(n > 0)) return 0;
  markDirty(); PL.bonus += n; return n;
}
// 받았지만 아직 화면에 알리지 않은 돈 — 지갑 글은 이만큼 뺀다(손을 펼치거나 신발이 떨어지기 앞에 지갑이 승부를 알리지 않게)
export const unseenPay = () => (S.save.coins < ECON.max ? PL.bonus : 0);
// 전적 — 두던 것을 이 창에서 본 판의 끝난 장이 처음 왔을 때만 센다
const endOf = (r) => (r.done.win === null ? 'draw' : r.done.win === r.me ? 'win' : 'lose');
function count(r) {
  if (!r.done) { PL.seen.add(r.tb); return; }
  if (PL.seen.delete(r.tb)) { countGame(S.save, r.g, endOf(r)); markDirty(); }
}
// 나가며 짐으로 센 판이 허브에서는 이미 끝나 있었다(그 장이 나가기와 엇갈려 온다) — 그 한 판을 끝난 대로 고쳐 센다
function recount(left, r) {
  if (!left.lost || !r.done) return; left.lost = false;
  const end = endOf(r); if (end !== 'lose') { recountGame(S.save, r.g, 'lose', end); markDirty(); }
}
function onRoom(r) {
  if (r.tb === null) { noRoom(); return; }
  if (!isSheet(r)) return;
  const paid = takePay(r), was = PL.room, same = !!was && was.tb === r.tb, left = PL.left.get(r.tb); if (left) { recount(left, r); tellNews(); return; }
  count(r);
  // 앞선 장은 버리고, 두는 판이 있으면 다른 판의 끝난 장을 따르지 않는다(새 판 장보다 옛 판의 끝난 장이 먼저 · 나중에 올 수 있다)
  if ((same && r.n < was.n) || (was && !same && r.done && !was.done)) return;
  const t = now(), start = !r.done && (!same || !!was.done), key = r.st.shown ? r.tb + '|' + (r.g === 'sh' ? r.st.far[0].length + r.st.far[1].length : r.st.past) : '';
  if (!same || start) { clearHand(); Object.assign(PL, { paid: 0, ended: false }); }
  if (!same) { PL.looks = ['00000', '00000']; PL.wears = ['', '']; }
  if (paid) PL.paid = paid;
  // 펼친 것이 새로 왔을 때만 움직인다 — 다시 열어 처음 받은 장의 것은 이미 지난 일이다
  const opened = key !== PL.shownKey && !!key && same; if (key !== PL.shownKey) { PL.shownKey = key; PL.shownAt = opened ? t : NaN; }
  if (start || opened) PL.freeAt = t + TAP_MS;
  const turned = r.turn && !r.done && (start || !same || !was.turn || (r.st.past !== undefined && r.st.past !== was.st.past));
  Object.assign(PL, { room: r, hub: hubKey(), due: t + num(r.ms), back: r.away === null ? 0 : t + num(r.away), more: r.again ? t + num(r.again.ms) : 0 });
  if (PL.pick && r.g === 'om' && r.st.bd[PL.pick[1] * SIZE + PL.pick[0]] !== '0') PL.pick = null;
  if (!same) begin(r);
  settle();
  const news = [opened ? roundText(r) : '', r.done && !(same && was.done) ? GAMES[r.g] + ' — ' + endText(r) : '', turned ? '내 차례예요' : ''].filter(Boolean); if (news.length) PL.news = news.join('. ');
  tellNews();
}
// 움직임이 끝났으면 읽어 주고 번 돈을 띄운다
function tellNews() {
  if (opening()) return; const { news, bonus } = PL; PL.news = ''; PL.bonus = 0;
  if (news) say(news); if (bonus) { UI.hud(); float(S.me.x, S.me.y - 30, '+' + bonus + '원'); }
}
// 화면만의 값을 장에 맞춘다 — 낸 값은 그 판이 펼쳐질 때까지만, 게이지는 던질 차례가 새로 올 때(날던 신발이 떨어진 뒤) 다시 움직인다
function settle() {
  const r = PL.room; if (!r) return;
  if (PL.put && (r.done || PL.put.past !== r.st.past || (r.turn && !PL.pend))) PL.put = null;
  const key = r.g === 'sh' && r.turn && !r.done && !PL.pend ? r.tb + '|' + r.st.far[0].length + '|' + r.st.far[1].length : '';
  if (key !== PL.gaugeKey) { PL.gaugeKey = key; PL.gauge = key ? { a: null, t0: opening() ? PL.shownAt + openMs() : Math.max(now(), PL.freeAt) } : null; }
}
function clearHand() { Object.assign(PL, { pick: null, cur: null, gauge: null, gaugeKey: '', put: null, pend: null }); }
// 새 판이 섰다 — 펼친다. 글을 쓰던 중이거나(말을 가로채지 않게) 좁거나 낮은 화면에서 꾸미는 중이면 접은 채 알린다. 방금 「받기」 를 눌렀으면 늘 펼친다
function begin(r) {
  const eager = now() - PL.eager < LATE_MS, u = PL.ui; PL.eager = -1e9; if (!u) return;
  const a = document.activeElement, typing = !!a && a.tagName === 'INPUT' && a !== u.inp;
  // 앞 상대에게 쓰던 글이 새 상대에게 가지 않게
  if (u.by !== rival().by) { u.by = rival().by; u.inp.value = ''; if (a === u.inp) { eatEnter(); cv.focus({ preventScroll: true }); } }
  if (eager && tight() && S.deco.on) setDeco(false);
  PL.fold = !eager && !r.done && (typing || (tight() && S.deco.on));
  if (eager && UI.modalOpen()) UI.close();
  if (PL.fold || UI.modalOpen()) UI.toast(rivalName() + ' 님과 ' + eul(GAMES[r.g]) + ' 시작해요');
}
// look 의 답 — 앉은 판이 없다. 두던 판이 있었으면 서버가 다시 떴거나(사람 열쇠가 바뀜) 끊긴 사이에 끝난 것이다. 끝난 판은 허브가 걷은 것이라 다시 하기만 걷힌다
function noRoom() {
  if (!PL.room) return; if (PL.room.done) { PL.more = 0; return; }
  const restarted = hubKey() !== PL.hub; PL.seen.delete(PL.room.tb); shut();
  UI.toast(restarted ? '마을이 다시 서서 판이 끝났어요' : '끊긴 사이 판이 끝났어요');
}
// 판을 화면에서 걷는다 — 쓰던 1:1 칸이 함께 사라지면 마저 누른 Enter 를 먹는다
function shut() {
  const u = PL.ui; if (u && document.activeElement === u.inp) eatEnter();
  Object.assign(PL, { room: null, fold: false, shownKey: '', shownAt: NaN }); tellNews(); clearHand(); paint();
}
export function onPlayMail(items) {
  for (const it of Array.isArray(items) ? items : []) {
    if (!it || typeof it !== 'object') continue;
    if (it.k === 'ack') answered(it.i, it.ok === true, it.code);
    else if (it.k === 'asked') onAsked(it);
    else if (it.k === 'ask_end') onAskEnd(it);
    else if (it.k === 'room') onRoom(it);
  }
  for (const f of PL.after.splice(0)) f();
  settle(); paint();
}

// ---- 이음 ----------------------------------------------------------------------
// 이어질 때마다 앉은 판을 묻는다 — 폴링 답 하나를 잃은 사람 · 다른 화면에 다녀온 사람의 판이 멈춰 있지 않게. 놀이를 모르는 허브로 바뀌었으면 판은 없다
export function playLinked() { if (playOn()) { askLook(); pumpLeft(); } else noRoom(); paint(); }
// 끊겼다 — 걸린 청하기는 허브가 끝낸다(다시 이어져도 되살아나지 않는다). 판은 쥐고 있되 낸 것의 답은 기다리지 않는다
export function playCut() {
  PL.wait.clear(); Object.assign(PL, { asked: [], mine: null, look: null, pend: null, put: null, gauge: null, gaugeKey: '' });
  for (const l of PL.left.values()) l.busy = false;
  paint();
}
// 다른 곳의 저장을 불러온 뒤 — 그 판에 이긴 돈이 없을 수 있다
export function playSaved() { PL.bonus = 0; for (const l of PL.left.values()) l.lost = false; if (PL.room) { takePay(PL.room); tellNews(); } UI.hud(); }
// 느린 박자(0.5초) — 이 창이 닫혔으면(다른 창 · 다른 PC 에서 들어옴) 판 · 카드를 걷는다(판은 허브가 새 창에 이어 준다). 답 없는 말 · 남은 초 · 다시 보낼 말도 여기서 본다
export function playTick(t) {
  if (UI.playBusy() && movedAway()) { playCut(); PL.left.clear(); PL.seen.clear(); shut(); return; }
  for (const [i, w] of [...PL.wait]) if (t - w.at >= WAIT_MS) answered(i, false, 'dunno');
  for (const a of PL.asked) if (unwanted(a)) refuse(a); else if (t > a.due + LATE_MS) dropAsk(a);
  const m = PL.mine, r = PL.room; if (m && t > m.due + LATE_MS) { PL.mine = null; if (!m.drop) UI.toast(m.name + ' 님 · ' + END_WHY.late); }
  pumpDrop(); pumpLeft(); pumpLook();
  // 차례가 한참 지났는데 새 장이 없다 — 장 하나를 잃었다
  if (playing() && !PL.back && !PL.look && t > PL.due + WAIT_MS && t - PL.lookAt > WAIT_MS) askLook();
  // 접어 둔 끝난 판은 다시 하기가 걷히면 저절로 닫는다 — 상대가 떠나 곧바로 닫히면 왜 없어졌는지 한 줄
  if (r && r.done && PL.fold && t >= PL.more && !opening()) { if (!r.again && !PL.ended) UI.toast(GAMES[r.g] + ' — ' + endText(r)); quit(); return; }
  if (r && !PL.fold && PL.ui && S.deco.on && tight()) fold(true);
  settle(); tellNews(); paint();
}

// ---- 자리 비움 -------------------------------------------------------------------
// 탭이 숨으면 그리기가 서므로 숨은 그 자리에서 곧바로 보낸다. 숨은 사람에게 온 청하기는 허브가 「자리를 비웠어요」 로 답한다. 한 번도 안 숨었으면 칸을 두지 않는다
export const awayField = () => (PL.aw === undefined || !playOn() ? {} : { aw: PL.aw });
export function seeHidden(hidden) {
  const aw = hidden ? 1 : null; if (aw === PL.aw || (!hidden && PL.aw === undefined)) return; PL.aw = aw;
  if (NET.connected && playOn()) bridgeCall(() => BRIDGE.room.presence({ aw }));
}

// ---- 내기 ----------------------------------------------------------------------
// 한 수 — 답이 올 때까지 또 내지 않는다. 물렸으면 낸 값을 거두고 판을 다시 받는다
function move(body, v = null) {
  const r = PL.room; if (!myTurn() || PL.pend) return;
  const p = {}, sent = tell('mv', null, { tb: r.tb, n: r.n, ...body }, (ok, code) => {
    if (PL.pend !== p) return; PL.pend = null; if (ok) return;
    PL.put = null; if (code === 'rate') UI.toast(TOO_FAST); else askLook();
  });
  if (!sent) { UI.toast(OFFLINE); return; }
  PL.pend = p; PL.put = v === null ? null : { v, past: r.st.past }; settle(); paint();
}
// 홀짝에서 내가 숨기는 쪽인가
const hiding = (r) => r.st.hide === r.me;
// 글쇠 · 단추가 함께 쓰는 낼 값 — 가위바위보 1~3, 홀짝 숨기기 1~10 · 맞히기 1 홀 2 짝. 판이 막 섰거나 앞 판을 펼치는 동안에는 받지 않는다(두 번 누른 손이 다음 판까지 내지 않게)
function choose(k) {
  const r = PL.room; if (!myTurn() || resting()) return;
  if (r.g === 'rp' && k >= 1 && k <= 3) move({ h: k - 1 }, k - 1);
  else if (r.g === 'ho' && hiding(r)) move({ c: k }, k);
  else if (r.g === 'ho' && (k === 1 || k === 2)) move({ p: k % 2 }, k % 2);
}
// 오목 — 처음 누르면 흐린 돌, 같은 칸을 다시 누르면(「여기 두기」 와 같음) 둔다
function tapCell(c) {
  const r = PL.room; if (!c || !myTurn() || PL.pend || r.st.bd[c[1] * SIZE + c[0]] !== '0') return;
  if (PL.pick && PL.pick[0] === c[0] && PL.pick[1] === c[1]) place(); else { PL.pick = c; paint(); }
}
function place() { if (PL.pick) move({ x: PL.pick[0], y: PL.pick[1] }); }
const ARROW = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
// 글쇠 칸 — 처음 누르면 고른 돌 · 마지막 수 · 한가운데에서 시작한다
function moveCur([dx, dy]) { const lim = (v) => Math.max(0, Math.min(SIZE - 1, v)), c = PL.cur; PL.cur = c ? [lim(c[0] + dx), lim(c[1] + dy)] : [...(PL.pick || PL.room.st.last || [7, 7])]; }
// 신발 — 첫 번째는 각도, 두 번째는 힘을 멈춘다. 힘 막대는 잠깐 뒤에 움직인다(두 번 누른 손이 힘까지 멈추지 않게)
function stopGauge() {
  const g = PL.gauge, t = now(); if (!myTurn() || PL.pend || !g || t < g.t0) return;
  if (g.a === null) { PL.freeAt = t + TAP_MS; PL.gauge = { a: aimAt(t - g.t0), t0: PL.freeAt }; paint(); } else move({ a: g.a, f: pushAt(t - g.t0) });
}
function again() {
  const r = PL.room; if (!r || !r.done || !canAgain() || r.again.did[r.me]) return;
  const sent = tell('re', null, { tb: r.tb }, (ok, code) => { if (ok || code === 'dunno') return; if (code === 'rate') UI.toast(TOO_FAST); else { PL.more = 0; UI.toast(code === 'full' ? NO_ROOM : '상대가 자리에서 일어났어요'); } });
  if (!sent) UI.toast(OFFLINE);
}
// 나가기 · 닫기 — 두는 중이면 진 것으로 센다(허브는 두다가 일어난 사람에게 끝난 장을 보내지 않는다. 이미 끝나 있던 판의 장은 온다 — recount)
export function quit() {
  const r = PL.room; if (!r) return;
  const lost = !r.done && PL.seen.delete(r.tb); if (lost) { countGame(S.save, r.g, 'lose'); markDirty(); }
  PL.left.set(r.tb, { told: false, busy: false, lost }); shut(); pumpLeft();
}
// 화면을 눌러 낸 뒤 · 물음을 닫은 뒤 초점이 설 자리 — 단추에 남으면 이어 누른 Space · Enter 가 그 단추를 다시 누른다. 오목은 판(아직 안 펼쳤으면 캔버스), 나머지는 캔버스
function stand() { (PL.room && PL.room.g === 'om' && !PL.ui.pane.hidden ? PL.ui.board : cv).focus({ preventScroll: true }); }
// 판을 펴 둔 동안 닫힌 창의 초점 자리 — 판이 없거나 접었으면 거짓
UI.playStand = () => { if (!PL.room || PL.fold || !PL.ui) return false; stand(); return true; };
function askQuit() {
  if (!playing()) { quit(); return; }
  const tb = PL.room.tb; stand();
  UI.open('나가면 이 판은 져요 — 나갈까요?', (card) => {
    const row = el('div', 'row'); card.append(row);
    row.append(btn('나가기', 'on', () => { UI.close(); if (PL.room && PL.room.tb === tb) quit(); }), btn('계속하기', 'ghost', UI.close));
  });
}

// ---- 글쇠 ----------------------------------------------------------------------
// 판 아래 1:1 칸으로 — 펴 둔 판이 없거나 1:1 이 안 되는 허브면 거짓
export function toNear() { const u = PL.ui; if (!PL.room || PL.fold || !u || !dmOn()) return false; u.inp.focus({ preventScroll: true }); return true; }
// 글 칸 · 단추 위의 글쇠는 여기까지 오지 않는다(input.js). 판을 펼쳐 둔 동안 Enter 는 판 아래 1:1 칸으로 간다 — 둘이 나누던 말이 모두에게 나가지 않게. 손 · 구슬 ·
// 게이지 글쇠는 내가 낼 차례면 초점과 상관없이 놀이가 쓰고(도구 바꾸기는 쉼), Space · E 는 상대 차례에도 먹는다 — 반 박자 먼저 누른 Space 가 가게를 열거나 걸상에서
// 일으키지 않게(일어서기는 걷기 키 · X). 오목의 방향키 · Enter 는 초점이 판 안일 때만이고, 방향키를 누르면 초점이 판으로 가 글쇠 칸이 보인다. 꾸미는 동안은 꾸미기가 먼저다
UI.playKey = (ev) => {
  const r = PL.room, u = PL.ui, k = ev.code; if (!r || PL.fold) return false;
  const inside = r.g === 'om' && !!u && u.pane.contains(document.activeElement);
  if (k === 'Enter') {
    const c = PL.cur || PL.pick; if (inside && c && myTurn()) { ev.preventDefault(); if (!ev.repeat) tapCell(c); return true; }
    if (!toNear()) return false;
    ev.preventDefault(); return true;
  }
  if (inside && Object.hasOwn(ARROW, k)) { if (document.activeElement === u.log) return true; ev.preventDefault(); u.board.focus({ preventScroll: true }); moveCur(ARROW[k]); return true; }
  const d = /^Digit(\d)$/.exec(k); if (S.deco.on || !(d || k === 'Space' || k === 'KeyE')) return false;
  if (d ? !myTurn() : !playing() && !opening()) return false;
  ev.preventDefault(); if (ev.repeat) return true;
  if (d) choose(+d[1] || 10); else if (r.g === 'sh' && k === 'Space') stopGauge();
  return true;
};
UI.playEsc = () => { if (!PL.room || PL.fold) return false; fold(true); return true; };

// ---- 펴고 접기 · 글 ------------------------------------------------------------------
// 접으면 판 안에 있던 초점은 작은 단추로(화면을 눌러 접었으면 캔버스 — Space 가 다시 펴지 않게). 글쇠로 펴면 오목은 판에, 나머지는 캔버스에 둔다
function fold(on, byHand) {
  const u = PL.ui; if (!PL.room || PL.fold === on || !u) return;
  const had = u.pane.contains(document.activeElement);
  if (!on && tight() && S.deco.on) setDeco(false);
  PL.fold = on; paint();
  if (on) { if (had) (byHand ? cv : u.chip).focus({ preventScroll: true }); } else if (byHand) cv.focus({ preventScroll: true }); else stand();
}
export const playFold = () => fold(true, true);
const secs = (at) => secText(at - now());
const meters = (far) => (far.length ? (Math.max(0, ...far) / 10).toFixed(1) + 'm' : '–');
const winText = (win, me) => (win === null ? '비겼어요' : win === me ? '이겼어요' : '졌어요');
function endText(r) {
  const q = r.done.why, won = r.done.win === r.me, how = r.done.win === null ? '' : q === 'time' ? (won ? ' · 상대가 시간을 넘겼어요' : ' · 시간을 넘겼어요') : q === 'quit' && won ? ' · 상대가 나갔어요' : '';
  return winText(r.done.win, r.me) + how + (won && PL.paid ? ' · +' + PL.paid + '원' : '');
}
// 신발 — 방금 던진 사람과 그 거리
const thrown = (r) => (r.st.shown.seat === r.me ? '나 ' : '상대 ') + meters([r.st.shown.d]);
// 방금 펼친 판 — 화면 읽기 프로그램에 읽어 준다(그림에는 글이 없다)
function roundText(r) {
  const s = r.st.shown; if (r.g === 'sh') return thrown(r);
  const end = ' — ' + winText(s.win, r.me);
  if (r.g === 'ho') return (s.c === null ? '구슬을 안 숨김' : '구슬 ' + s.c + '개') + end;
  const hand = (k) => (s.h[k] === null ? '안 냄' : HANDS[s.h[k]]); return '나 ' + hand(r.me) + ', 상대 ' + hand(1 - r.me) + end;
}
// 신발 — 방금 떨어진 거리. 점수 글은 가장 먼 한 번이라 그보다 짧게 던진 거리는 여기서만 보인다
const lastText = (r) => (r.g === 'sh' && r.st.shown && !opening() ? ' · 방금 ' + thrown(r) : '');
// 낸 것의 답을 기다리는 동안의 글(느린 연결에서는 몇 초다)
const sentText = (r) => (r.g === 'ho' ? (hiding(r) ? '숨겼어요' : '골랐어요') : { om: '두었어요', rp: '냈어요', sh: '던졌어요' }[r.g]);
function turnText(r) {
  const left = ' · ' + secs(PL.due) + lastText(r);
  if (!NET.connected) return '연결이 끊겼어요 — 다시 붙는 중';
  if (PL.pend) return sentText(r);
  if (PL.back) return '상대를 기다려요 · ' + secs(PL.back);
  if (r.g === 'ho') return (r.turn ? (hiding(r) ? '구슬을 숨겨요' : '홀일까 짝일까') : hiding(r) ? '상대가 맞히는 중' : '상대가 숨기는 중') + left;
  return (r.turn ? '내 차례' : r.g === 'rp' ? '냈어요 · 상대를 기다려요' : '상대 차례') + left;
}
function scoreText(r) {
  const me = r.me, you = 1 - me, early = opening(), s = r.st.shown; if (r.g === 'om') return ':';
  // 방금 얻은 점 · 나는 신발의 거리는 아직 뺀다
  if (r.g !== 'sh') { const p = (r.g === 'rp' ? r.st.wins : r.st.pts).map((v, k) => (early && s.win === k ? v - 1 : v)); return p[me] + ' : ' + p[you]; }
  const far = r.st.far.map((ds, k) => (early && s.seat === k ? ds.slice(0, -1) : ds)); return meters(far[me]) + ' : ' + meters(far[you]);
}
// 화면 읽기 프로그램에만 읽어 주는 글 — 판을 접었어도 · 창이 떠 있어도 들린다(같은 글이 이어지면 끝에 빈칸을 바꿔 다시 읽힌다)
function say(m) { const u = PL.ui; if (u) u.live.textContent = u.live.textContent === m ? m + ' ' : m; }

// ---- 그리기 -------------------------------------------------------------------
// 끈 단추도 초점을 쥘 수 있게 disabled 대신 표지만 바꾼다 — 차례가 오갈 때마다 초점이 문서 몸으로 떨어지지 않게
function setOff(b, off) { const v = String(off); if (b.getAttribute('aria-disabled') !== v) b.setAttribute('aria-disabled', v); }
function paint() { const u = PL.ui; if (!u) return; paintAsk(u); paintPane(u); }
function paintAsk(u) {
  const list = [...PL.asked, ...(PL.mine && !PL.mine.drop ? [PL.mine] : [])], had = u.ask.contains(document.activeElement);
  fitList(u.ask, u.askOf, list, (a) => {
    // 막 뜬 카드 자리를 누르던 손은 받지 않는다
    const n = el('div', 'askrow'), row = el('div', 'row'), on = (go) => () => { if (now() - a.at >= TAP_MS) go(); }; n.append(el('span', 'm'), row);
    if (a === PL.mine) row.append(btn('취소', 'ghost', withdraw)); else row.append(btn('받기', 'on', on(() => accept(a))), btn('거절', 'ghost', on(() => { refuse(a); paint(); })));
    return n;
  }, (n, a) => setText(n.firstChild, a.name + (a === PL.mine ? ' 님에게 ' + eul(GAMES[a.g]) + ' 청했어요 · ' : ' 님이 ' + eul(GAMES[a.g]) + ' 청해요 · ') + secs(a.due)));
  if (had && !u.ask.contains(document.activeElement)) ((UI.modalOpen() && $('#card .x')) || cv).focus({ preventScroll: true });
  setHidden(u.ask, !list.length);
  // 알림은 카드 아래로 내린다
  const h = (list.length ? u.ask.offsetHeight + 8 : 0) + 'px'; if (u.askH !== h) { u.askH = h; u.stage.style.setProperty('--askH', h); }
}
function paintPane(u) {
  const r = PL.room, open = !!r && !PL.fold, at = document.activeElement, near = open && dmOn() ? rival().by : null;
  setHidden(u.chip, !r || open); u.stage.classList.toggle('playChip', !u.chip.hidden);
  if (open === u.pane.hidden) {
    const had = u.pane.contains(at); setHidden(u.pane, !open); u.stage.classList.toggle('playOpen', open); u.fit = '';
    // 펴면 「사람들」 판이 닫히고 좁은 화면에서는 아래 띠가 걷힌다 — 거기 있던 초점은 캔버스로
    if (open) { showSide(false); if (at && at !== document.body && !at.offsetParent) cv.focus({ preventScroll: true }); } else if (had && !r) cv.focus({ preventScroll: true });
    measureInsets();
  }
  if (u.near !== near) {
    const typed = open && at === u.inp && !near; u.near = near; setHidden(u.talk, !near); dmNear(near, near ? () => paintTalk(u) : null); u.fit = '';
    if (typed) { eatEnter(); u.pane.focus({ preventScroll: true }); }
  }
  if (!r) return;
  const early = opening(), done = !!r.done && !early, hot = canAgain(), me = hot && r.again.did[r.me], other = hot && r.again.did[1 - r.me];
  // 끝난 판이 아직 펼쳐지는 중이면 앞 글을 그대로 둔다
  if (!r.done || done) { const [g, how] = u.chip.children; setText(g, GAMES[r.g] + ' · '); setText(how, done ? winText(r.done.win, r.me) : myTurn() ? '내 차례' : '상대 차례'); } u.chip.classList.toggle('on', myTurn() || (other && !me));
  if (!open) return;
  const stone = (seat) => (r.g !== 'om' ? '' : r.st.bk === seat ? '흑 ' : '백 ');
  u.pane.classList.toggle('om', r.g === 'om'); setText(u.name, GAMES[r.g]); setText(u.meName, stone(r.me) + '나'); setText(u.youName, stone(1 - r.me) + rivalName()); setText(u.score, scoreText(r)); setText(u.out, r.done ? '닫기' : '나가기');
  if (done) PL.ended = true;
  if (!r.done || done) setText(u.state, !done ? turnText(r) : endText(r) + (r.done.why === 'end' ? lastText(r) : '') + (me ? ' · 상대를 기다려요' : other ? ' · 상대가 다시 하재요' : ''));
  const had = u.acts.contains(document.activeElement), k = done ? 'done' : r.g === 'ho' ? (hiding(r) ? 'hide' : 'guess') : r.g, ready = myTurn() && !PL.pend && !resting() && NET.connected;
  for (const [name, box] of Object.entries(u.group)) setHidden(box, name !== k || (done && !hot));
  for (const [v, b] of u.vals[k] || []) { const on = !!PL.put && PL.put.v === v; setOff(b, !ready); b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on)); }
  setOff(u.put, !ready || !PL.pick); setOff(u.stop, !ready || !PL.gauge); setText(u.stop, PL.gauge && PL.gauge.a !== null ? '힘 멈춤' : '각도 멈춤');
  setOff(u.more, me || !NET.connected); setText(u.more, '다시 하기 · ' + secs(PL.more));
  if (had && !document.activeElement.offsetParent) u.pane.focus({ preventScroll: true });
  fitBoard(u, r); paintTalk(u);
}
function paintTalk(u) {
  if (u.pane.hidden || u.talk.hidden || !PL.room) return;
  const list = nearLines(rival().by), last = list[list.length - 1] || null, label = rivalName() + '에게 1:1 로 말하기';
  fitList(u.log, u.lineOf, list, (l) => { const p = el('p', l.mine ? 'mine' : ''); p.append(el('span', 'm', l.m), el('i')); return p; }, (p, l) => setText(p.lastChild, lineNote(l)));
  if (u.inp.getAttribute('aria-label') !== label) { u.inp.setAttribute('aria-label', label); u.log.setAttribute('aria-label', rivalName() + ' 1:1 대화'); }
  // 새 줄이 왔거나 줄 자리 · 줄 접힘이 바뀌면(창 크기 · 단추 줄 수) 맨 끝 줄로
  const fit = u.log.clientHeight + '|' + u.log.scrollHeight; if (u.last !== last || u.logFit !== fit) { u.last = last; u.logFit = fit; u.log.scrollTop = u.log.scrollHeight; }
}
// 판 그림 크기 — 판 자리의 폭에 맞추고, 오목은 창 높이도 본다: 머리 · 글 · 단추 · 1:1 칸이 굴리지 않고 함께 보이게. 낮은 창에서는 그림이 왼쪽(오목 밖의 놀이는 그 아래에
// 점수 · 차례 글 두 줄), 나머지가 오른쪽이다
function fitBoard(u, r) {
  const st = u.stage.getBoundingClientRect(), thin = slim(), side = matchMedia(LOW).matches, om = r.g === 'om', dpr = Math.min(window.devicePixelRatio || 1, 2), bot = parseFloat(u.stage.style.getPropertyValue('--botH')) || 0;
  const key = [r.g, Math.round(st.width), Math.round(st.height), thin, side, bot, dpr].join(); if (u.fit === key) return; u.fit = key; u.sig = '';
  const wide = u.pane.clientWidth - (thin ? 16 : 28) - (side ? 252 : 0), tall = st.height - (thin ? 12 : 20 + bot) - (side ? (thin ? 16 : 24) : (thin ? 245 : 264) - (u.talk.hidden ? 78 : 0));
  const z = u.size = playSize(r.g, Math.max(180, Math.floor(om ? Math.min(wide, tall) : side ? Math.min(wide, ((tall - 55) * 34) / 15) : wide)));
  u.dpr = dpr; u.board.width = Math.round(z.w * dpr); u.board.height = Math.round(z.h * dpr); u.board.style.width = z.w + 'px'; u.board.style.height = z.h + 'px';
  measureInsets();
}
// 그리기 돌림이 프레임마다 — 장이나 화면만의 값이 바뀌었거나 움직이는 동안(과 멈춘 뒤 한 번)만 판을 그린다
export function playFrame(t) {
  const u = PL.ui, r = PL.room; if (!u || !r) return;
  const early = opening(); if (early !== PL.opening) { PL.opening = early; if (!early) { settle(); tellNews(); paint(); } }
  const rest = resting(); if (rest !== PL.rest) { PL.rest = rest; if (!rest) paint(); }
  if (PL.fold || !u.size) return;
  const seen = r.seats.map((s, k) => { const e = k === r.me ? null : peerBy(s.by); return k === r.me ? [S.save.look, S.wearEnc] : e && e.p ? [e.p.lk, e.p.lx || ''] : [PL.looks[k], PL.wears[k]]; });
  PL.looks = seen.map((v) => v[0]); PL.wears = seen.map((v) => v[1]);
  const ui = { pick: PL.pick, cur: document.activeElement === u.board ? PL.cur : null, sent: PL.put ? PL.put.v : null, gauge: PL.gauge, shownAt: PL.shownAt, looks: PL.looks, wears: PL.wears, calm: calm() };
  const sig = [r.tb, r.n, ui.pick, ui.cur, ui.sent, ui.gauge && ui.gauge.t0, ui.shownAt, ui.looks, ui.wears, ui.calm].join('|'), moves = playMoves(r, ui, t);
  if (sig === u.sig && !moves && !u.moving) return; u.sig = sig; u.moving = moves;
  u.ctx.setTransform(u.dpr, 0, 0, u.dpr, 0, 0); u.ctx.imageSmoothingEnabled = false; paintPlay(u.ctx, u.size.w, u.size.h, r, ui, t);
}
export function playInit() {
  const board = $('#plCv'), acts = $('#plActs');
  const u = PL.ui = {
    stage: $('#stage'), ask: $('#ask'), pane: $('#play'), chip: $('#playChip'), live: $('#plLive'), name: $('#plName'), out: $('#bPlOut'), meName: $('#plMe'), youName: $('#plYou'), score: $('#plPts'), state: $('#plSt'),
    board, ctx: board.getContext('2d'), acts, talk: $('#plTalk'), log: $('#plLog'), inp: $('#plIn'), askOf: new Map(), lineOf: new Map(), group: {}, vals: {}, by: '', near: null, last: null, logFit: '', fit: '', size: null, dpr: 1, sig: '', moving: false, askH: '',
  };
  // 화면을 눌러 냈으면 초점을 옮기고, 글쇠로 눌렀으면 그대로 둔다
  const act = (label, go, key) => {
    const b = btn(label, '', (ev) => { if (ev.detail) stand(); if (b.getAttribute('aria-disabled') !== 'true') go(); });
    if (key) b.append(el('span', 'k', key)); return b;
  };
  const group = (k, ...list) => { const box = u.group[k] = el('div', 'plg ' + k); box.hidden = true; box.append(...list); acts.append(box); };
  const picks = (k, rows) => { u.vals[k] = rows.map(([v, label, n, key]) => [v, act(label, () => choose(n), key)]); group(k, ...u.vals[k].map(([, b]) => b)); };
  group('om', u.put = act('여기 두기', place)); group('sh', u.stop = act('각도 멈춤', stopGauge)); group('done', u.more = act('다시 하기', again));
  picks('rp', HANDS.map((h, i) => [i, h, i + 1, String(i + 1)])); picks('guess', [[1, '홀', 1, '1'], [0, '짝', 2, '2']]); picks('hide', Array.from({ length: 10 }, (_, i) => [i + 1, String(i + 1), i + 1]));
  for (const [v, b] of u.vals.hide) b.setAttribute('aria-label', '구슬 ' + v + '개');
  $('#bPlFold').onclick = (ev) => fold(true, ev.detail > 0); u.out.onclick = askQuit; u.chip.onclick = (ev) => fold(false, ev.detail > 0);
  board.addEventListener('click', (ev) => { const r = board.getBoundingClientRect(); if (!PL.room || !u.size) return; PL.cur = null; tapCell(hitPlay(u.size.w, u.size.h, PL.room, ev.clientX - r.left, ev.clientY - r.top)); });
  // 판 아래 1:1 — 「사람들」 판의 대화 칸과 같은 꼴(한글 조합 Enter 는 보내지 않음 · Esc 는 칸에서 빠지기만 · 보낸 뒤 초점은 이 칸)
  const held = heldEnter(u.inp), send = () => { if (PL.room) sendNear(u.inp, rival().by, rivalName(), () => u.inp.focus({ preventScroll: true })); };
  u.inp.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); u.inp.blur(); cv.focus({ preventScroll: true }); return; }
    if (ev.key !== 'Enter') return; ev.preventDefault(); if (ev.isComposing || ev.keyCode === 229 || held(ev)) return; send();
  });
  $('#plForm').addEventListener('submit', (ev) => { ev.preventDefault(); send(); if (!UI.modalOpen()) u.inp.focus({ preventScroll: true }); });
  document.addEventListener('visibilitychange', () => seeHidden(document.visibilityState === 'hidden'));
}
