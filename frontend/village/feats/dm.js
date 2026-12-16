// Purpose: 텃밭마을 1:1 대화 이음 — 「사람들」 판 안 대화 쪽(머리 · 칩 · 줄 · 입력), 온 말 알림(단추의 수 · 알림창 · 아래 대화창 「1:1」 줄 · 머리 위 편지 표), 놀이 판 아래 한 줄 대화에 주는 줄 · 보내기, 공개 말 칸의 안내 글, 막기 · 1:1 과 놀이 청하기 받지 않기와 그것을 저장 · 허브에 맞추는 일을 맡는다.
import { $, bridgeCall, SAY_MAX, NAME_MAX } from '../base.js';
import { BRIDGE, NET, S, UI, cv } from '../state.js';
import { markDirty, markQuiet } from '../draw.js';
import { nameOf } from '../net.js';
import { el, btn, showSide } from '../ui.js';
import { cleanText } from '../rules/text.js';
import { MARK_MS, BLOCK_MAX, newBook, talkOf, talkBy, talkWith, readTalk, unreadOf, lastUnread, addSent, addHeard, ackLine, waitLines, lineNote, seeTalks, dropGone, dropUnread, foldName, holdsName, tiedTo, isShut, readKnown, writeKnown, followBlocked, forgetFreed, newDesk, putJob, dropBlocks, nextJob, sentJob, ackJob, againJobs } from '../rules/dm.js';

// 글 · 대화는 이 물건에만 있다 — 저장하지 않고 콘솔에도 적지 않는다(화면을 닫으면 사라진다). known: 막은 사람 열쇠(by) → 목록에 적힌 아이디 ·
// told: 이 허브에 맞춘 막은 목록 · 받지 않기 · ui: 화면이 서면 쥐는 자리(없으면 아무것도 그리지 않는다) · eat: 쓰던 대화 쪽이 저절로 사라진 뒤 첫 Enter 를 먹는 때의 끝 ·
// nearPaint: 놀이 판 아래 대화를 다시 그리는 함수(feats/play.js 가 건다)
const DM = { book: newBook(), desk: newDesk(), known: new Map(), told: { blk: [], off: null }, ui: null, shown: 0, eat: 0, nearPaint: null, from: null, whom: null };
const EAT_MS = 3000;
const OFFLINE = '연결이 끊겨 말을 보내지 못했어요 — 다시 이어지면 말해요';
const now = () => performance.now();
const blocked = () => (S.save && S.save.blk) || [];
const refusal = () => { const off = (S.save && S.save.off) || {}; return { dm: off.dm === true, play: off.play === true }; };
const can = (k) => !!BRIDGE && !!BRIDGE.room && typeof BRIDGE.room[k] === 'function';
const post = (k, to, body) => (can('send') ? bridgeCall(() => BRIDGE.room.send(k, to, body), null) : null);
const peerBy = (by) => { for (const e of NET.peers.values()) if (e.by === by) return e; return null; };
// 바깥 틀 · 허브가 모두 1:1 을 아는가 — 아니면(옛 허브 · 끄개 · 옛 바깥 틀) 1:1 단추 · 쪽을 숨긴다
export const dmOn = () => !!NET.feat && NET.feat.dm && can('send') && can('onMessage');
// 그 사람 화면이 1:1 을 아는가 — 허브가 찍은 이름표(cp)
export const hearsDm = (e) => e.cp.includes('dm');
export const isBlocked = (e) => DM.known.has(e.by);
export const shutOf = (by, name) => isShut(blocked(), DM.known, by, name);
// 놀이 청하기를 받지 않기로 했나
export const refusesPlay = () => refusal().play;
// 지금 서버를 내 사람 열쇠로 가른다(통로는 사람들을 알리기 앞에 나를 세운다). 바뀌었으면 쥐고 있던 남의 열쇠는 모두 옛것이라 저장이 이 서버에서 쓴 것만 읽는다
function atHub() {
  const me = BRIDGE && bridgeCall(() => BRIDGE.me(), null), by = me && typeof me.by === 'string' ? me.by : ''; if (!by || by === DM.book.hub || !S.save) return;
  DM.book.hub = by; DM.known = readKnown(S.save.blkBy, by, blocked());
}
// 막은 사람들의 열쇠를 저장에 남긴다 — 달라졌을 때만, 이어져 있는 창만(옛 서버의 열쇠를 쥔 채 멈춘 다른 창과 저장을 주고받으며 다시 쓰지 않게). 서버가 다시 뜨면
// 손대지 않아도 달라지므로 손댄 것으로 치지 않는다 — 열어만 본 PC 의 판이 다른 PC 에서 아직 못 올린 판을 이기지 않게
function keepKnown() {
  if (!NET.connected || !DM.book.hub || !S.save || (!DM.known.size && !S.save.blkBy)) return;
  const next = writeKnown(DM.known, DM.book.hub); if (JSON.stringify(next) === JSON.stringify(S.save.blkBy || null)) return;
  if (next) S.save.blkBy = next; else delete S.save.blkBy; markQuiet();
}

// ---- 허브에 맞추기 -------------------------------------------------------------
// 저장한 막은 목록 · 받지 않기를 다음 들어가기(join)에 실을 값으로 건네고, 이어져 있으면 지금 허브에 아직 맞추지 않은 만큼만 보낸다. 허브는 join 의 막은
// 목록을 더하기만 하므로 푼 것은 받음 확인을 받을 때까지 따로 보낸다. 게임이 서기 전에 바깥 틀이 먼저 들어가 있어 처음 이어졌을 때는 모두 보낸다
export function fitHub(first) {
  atHub(); const blk = blocked(), off = refusal(), was = DM.told;
  if (can('prefs')) bridgeCall(() => BRIDGE.room.prefs({ blk, off }));
  if (!NET.connected || !dmOn()) return;
  if (!was.off || was.off.dm !== off.dm || was.off.play !== off.play) putJob(DM.desk, 'set', 'set', null, off, first);
  for (const n of was.blk) if (!holdsName(blk, n)) tell(n, false, first);
  for (const n of blk) if (!holdsName(was.blk, n)) tell(n, true, first);
  DM.told = { blk, off }; pump();
}
// 아이디 하나를 막는다 · 푼다는 말 — 그 아이디로 막은 사람을 알면 사람마다 열쇠(to)를 함께 싣는다. 아이디만 보내면 허브는 그 아이디를 놓은 옛 임자로 읽을 수 있다
function tell(n, on, first) {
  const who = tiedTo(DM.known, n); if (!on) dropBlocks(DM.desk, n);
  for (const by of who.length ? who : [null]) putJob(DM.desk, 'blk:' + (by || foldName(n)), 'blk', by, { n, on }, first);
}
// 목록에서 빠진 아이디를 잊는다 — 열쇠를 잊기 앞에 허브에 풀 말을 넣는다
function letGo(names, first) { for (const n of names) tell(n, false, first); DM.told.blk = DM.told.blk.filter((n) => holdsName(blocked(), n)); forgetFreed(DM.known, blocked()); keepKnown(); }
function pump() {
  if (!NET.connected || !dmOn()) return;
  for (let job; (job = nextJob(DM.desk, now())); ) { const i = post(job.k, job.to, job.b); if (i === null) return; sentJob(DM.desk, job, i, now()); }
}
// 이어질 때마다(기능 이름표를 읽은 뒤) — 답을 못 받은 설정 말은 새로 보낸다
export function dmLinked() { againJobs(DM.desk); fitHub(); keepKnown(); dmPeople(); DM.book.cut = null; paint(); }
// 연결이 끊긴 때 — 다시 이어졌을 때 없는 사람은 이때 떠난 것으로 친다
export function dmCut() { if (DM.book.cut === null) DM.book.cut = now(); }
// 다른 창이 쓴 저장을 불러온 뒤 — 그 창에서 막고 푼 것을 이 화면 · 허브에 맞춘다
export function dmSaved() {
  atHub(); for (const [by, n] of readKnown(S.save.blkBy, DM.book.hub, blocked())) DM.known.set(by, n);
  letGo(DM.told.blk.filter((n) => !holdsName(blocked(), n)));
  knowPeople([...NET.peers.values()]); for (const e of NET.peers.values()) if (isBlocked(e)) hush(e.by, e.name); fitHub(); paint();
}
// 온 사람들을 막은 목록에 맞춘다 — 그들의 말을 읽기 전에 부른다
export function knowPeople(list) {
  atHub(); const people = list.filter((p) => p && typeof p.by === 'string' && p.by).map((p) => ({ by: p.by, name: cleanText(p.name, NAME_MAX).trim() }));
  const next = followBlocked(blocked(), DM.known, people); keepKnown(); if (!next) return;
  // 막은 사람이 스스로 바꾼 것이라 내가 손댄 것이 아니다(keepKnown 과 같은 까닭)
  S.save.blk = next; markQuiet();
  // 바뀐 아이디로만 다시 맞춘다 — 옛 아이디를 푸는 말은 허브가 쥔 그 사람까지 풀고, 아직 못 보낸 옛 아이디 막기는 그 아이디를 새로 가질 남을 막는다
  DM.told.blk = DM.told.blk.filter((n) => holdsName(next, n)); DM.desk.jobs = DM.desk.jobs.filter((j) => j.k !== 'blk' || !j.b.on || holdsName(next, j.b.n));
  fitHub();
}
// 사람들이 바뀐 뒤 — 대화 상대의 아이디 · 떠남을 맞춘다(그리기는 느린 박자에)
export function dmPeople() { atHub(); seeTalks(DM.book, [...NET.peers.values()].filter((e) => e.by).map((e) => ({ by: e.by, name: e.name })), now()); }

// ---- 온 말 · 받음 확인 ------------------------------------------------------------
export function onMail(items) {
  for (const it of Array.isArray(items) ? items : []) {
    if (!it || typeof it !== 'object') continue;
    if (it.k === 'ack') {
      if (ackJob(DM.desk, it.i, it.ok === true, it.code, now())) continue;
      const l = ackLine(DM.book, it.i, it.ok === true, it.code); if (l && l.st === 'fail') $('#sayLive').textContent = lineNote(l);
    } else if (it.k === 'dm') heard(it);
  }
  pump(); paint();
}
// 막은 사람 · 받지 않기는 허브가 거른다 — 여기서는 그 틈(막은 말이 허브에 닿기 전)에 온 것만 버린다
function heard(it) {
  const from = it.from && typeof it.from === 'object' ? it.from : {}, name = cleanText(from.name, NAME_MAX).trim(), m = cleanText(it.m, SAY_MAX).trim();
  if (typeof from.by !== 'string' || !from.by || !name || !m || from.by === S.sid || refusal().dm) return;
  if (shutOf(from.by, name)) return;
  const got = addHeard(DM.book, from.by, name, m, now(), !S.hidden), live = '1:1 ' + name + ': ' + m;
  // 아직 답하지 않은 첫 줄이 온 차례 — 공개 말 칸이 누구에게 말할지 물을 때 쓴다(펴 둔 대화 · 놀이 판 상대의 말도. 1:1 로 답하거나 「모두에게」 를 고르면 걷는다)
  if (got.talk.ask == null) got.talk.ask = got.talk.heard;
  // 놀이 판 아래에서 보고 있으면 그 판의 읽기 자리로 읽어 준다(좁은 창에서는 아래 대화창이 걷혀 있다)
  if (DM.book.near === from.by && !S.hidden) { $('#plLive').textContent = live; return; }
  if (DM.book.open === got.talk.id && !S.hidden) { $('#sayLive').textContent = live; return; }
  const e = peerBy(from.by); if (e) e.mail = now() + MARK_MS;
  UI.dmLog(name, m, from.by, () => openLine(got.talk.id, from.by)); $('#sayLive').textContent = live;
  if (got.toast) UI.toast(name + ' 님이 1:1 로 말했어요');
}

// ---- 막기 · 풀기 · 받지 않기 ---------------------------------------------------------
// 이미 뜬 그 사람의 말풍선 · 대화 줄 · 게시판 줄과 안 읽은 수를 걷는다
function hush(by, name) {
  const e = peerBy(by); if (e) { e.bubble = null; e.mail = 0; }
  const his = (b, n) => b === by || (!!n && foldName(n) === foldName(name));
  S.talk = S.talk.filter((x) => !his(x.by, x.name)); UI.hush(his); dropUnread(DM.book, shutOf);
}
function peopleChanged() { S.peopleDirty = true; UI.peopleTick(); paint(); }
export function block(by, name) {
  const list = blocked();
  if (!holdsName(list, name)) { if (list.length >= BLOCK_MAX) { UI.toast('막은 사람이 ' + BLOCK_MAX + '명이에요 — 「사람들」 판에서 먼저 풀어 주세요'); return; } S.save.blk = [...list, name]; markDirty(); }
  DM.known.set(by, name); keepKnown(); hush(by, name);
  // 그 아이디가 이미 목록에 있으면(다른 사람으로) 맞출 것이 없어 보이므로 이 사람을 막는 말을 직접 넣는다
  putJob(DM.desk, 'blk:' + by, 'blk', by, { n: name, on: true }, true); DM.told.blk = [...DM.told.blk.filter((n) => foldName(n) !== foldName(name)), name]; fitHub(true); peopleChanged(); UI.toast(name + ' 님을 막았어요');
}
export function unblock(name) {
  S.save.blk = blocked().filter((n) => foldName(n) !== foldName(name)); markDirty();
  letGo([name], true); fitHub(true); peopleChanged(); UI.toast(name + ' 님을 풀었어요');
}
function toggleTake(k) { S.save.off = Object.assign({}, S.save.off, { [k]: !refusal()[k] }); markDirty(); fitHub(true); paint(); }

// ---- 말 걸기 · 보내기 --------------------------------------------------------------
// 그 사람이 지금 마을에 있으면 then — 묻는 사이나 온 줄을 두고 떠났으면 알리기만 한다
function ifHere(by, then) { const e = peerBy(by); if (e) then(e); else UI.toast('마을에 없어요'); }
// 막은 사람이면 먼저 묻고 참 — 풀면 then(지금 그 사람)
export function freeFirst(e, then) { if (!isBlocked(e)) return false; askFree(DM.known.get(e.by), () => ifHere(e.by, then)); return true; }
const askFree = (name, then) => askFirst('막은 사람이에요 — 풀까요?', '풀기', () => unblock(name), then);
// 내 1:1 받기를 꺼 두었으면 먼저 묻고 참 — 꺼 둔 채 말하면 그 사람의 답이 막힌다. 켜면 then. 켠 것이 설정 줄로 먼저 나가므로 그 뒤의 말에 온 답은 닿는다
function takeFirst(then) {
  if (!refusal().dm) return false;
  askFirst('1:1 받기가 꺼져 있어요 — 켤까요?', '켜기', () => { if (refusal().dm) toggleTake('dm'); }, then); return true;
}
// 묻는 창 하나 — yes 를 누르면 act 를 하고 이어서 then, 그대로 두면 아무 일도 없다
function askFirst(title, yes, act, then) {
  UI.open(title, (card) => {
    const row = el('div', 'row');
    row.append(btn(yes, 'on', () => { act(); UI.close(); then(); }), btn('그대로 두기', 'ghost', UI.close)); card.append(row);
  });
}
export function talkTo(e) {
  if (!dmOn() || !e || !e.by || e.by === S.sid) return;
  if (freeFirst(e, talkTo) || !hearsDm(e) || takeFirst(() => ifHere(e.by, talkTo))) return;
  openTalk(talkWith(DM.book, e.by, nameOf(e), now()).id);
}
function openTalk(id) { DM.eat = 0; UI.cardClose(); readTalk(DM.book, id); DM.shown = 0; showSide(true); paint(); toInput(); }
// 안 읽은 1:1 이 있으면 가장 최근에 온 대화를 연다 — 열었으면 참. 온 말에 답하려고 누른 Enter 가 공개 말 칸으로 가면 둘만의 답이 모두에게 나간다
export function openUnread() { const t = dmOn() ? lastUnread(DM.book, shutOf) : null; if (t) openTalk(t.id); return !!t; }
// 대화창의 「1:1」 줄을 눌렀다 — 그 대화를 연다. 대화가 이미 걷혔으면 그 사람에게 말 걸기와 같고, 마을에 없으면 알리기만 한다
function openLine(id, by) {
  if (!dmOn()) return;
  const t = talkOf(DM.book, id) || talkBy(DM.book, by); if (t) openTalk(t.id); else ifHere(by, talkTo);
}
// ---- 공개 말 칸에 친 답 ---------------------------------------------------------------
// 공개 말 칸에 글을 쓰기 시작한 때까지 온 1:1 의 차례 — 칸이 비면 null(다음에 글자가 드는 때로 다시 적는다)
export function sayFrom(v) { if (!v.trim()) DM.from = null; else if (DM.from === null) DM.from = DM.book.heard; }
// 공개 말 칸의 글을 보내기 앞에 — 글을 쓰기 시작하기 앞에 와서 아직 답하지 않은 1:1 이 있으면 누구에게 말할지 한 번 묻고 참. 공개로 한마디 한 뒤 초점이 칸에
// 남은 채 온 1:1 에 곧바로 친 답이 모두에게 나가지 않게. 「모두에게」 면 go 로 보내고, 그때까지 온 말로는 다시 묻지 않는다(새로 오면 다시). 첫 초점은 창의 닫기
// 단추다 — 창이 뜬 줄 모르고 이어 친 Space · Enter 가 글을 옮기거나 보내지 않고 창만 닫는다
export function whomFirst(inp, go) {
  if (!dmOn()) return false;
  const from = DM.from === null ? DM.book.heard : DM.from;
  const list = DM.book.talks.filter((t) => t.ask != null && t.ask <= from && t.gone === null && !!peerBy(t.by) && !shutOf(t.by, t.name)); if (!list.length) return false;
  const t = list.reduce((a, b) => (b.heard > a.heard ? b : a));
  UI.open('누구에게 말할까요?', (card) => {
    const row = el('div', 'row'); DM.whom = card.querySelector('h2');
    row.append(btn(t.name + '에게만', 'on', () => { UI.close(); ifHere(t.by, () => toTalk(t, inp)); }), btn('모두에게', 'ghost', () => { for (const k of list) k.ask = null; UI.close(); go(); })); card.append(row);
  });
  return true;
}
// 공개 말 칸의 글을 그 대화 칸으로 옮긴다(보내지는 않는다) — 쓰다 만 1:1 글이 있으면 그 뒤에 잇는다
function toTalk(t, inp) {
  const v = inp.value.trim(); inp.value = ''; sayFrom('');
  if (v) t.draft = t.draft.trim() ? t.draft.trimEnd() + ' ' + v : v;
  openTalk(t.id);
}
// 입력 칸으로 — 창이 낮아 쪽 전체가 구르면 칸이 있는 맨 아래를 보인다
function toInput() { const u = DM.ui; u.side.scrollTop = u.side.scrollHeight; u.inp.focus({ preventScroll: true }); }
// 펼쳐 둔 대화 쪽의 칸으로 — 펼친 것이 없으면 거짓
export function toPane() { const u = DM.ui; if (u.side.hidden || u.pane.hidden) return false; toInput(); return true; }
// 1:1 칸에 초점이 온 뒤 아무것도 치지 않았는데 되풀이되는 Enter 인가 — 칸을 연 글쇠를 아직 누르고 있는 것이라, 남아 있던 쓰다 만 글을 보내지 않는다. 친 글이
// 있으면 되풀이로 온 것도 보낸다(한글 조합을 끝낸 Enter 가 되풀이로 올 수 있다)
export function heldEnter(inp) {
  let typed = false; inp.addEventListener('focus', () => { typed = false; }); inp.addEventListener('input', () => { typed = true; });
  return (ev) => ev.repeat && !typed;
}
// 사람들 쪽으로 돌아가면 초점은 그 사람 줄의 「고르기」(없으면 맨 위 단추)로
function backToPeople() {
  const t = talkOf(DM.book, DM.book.open), e = t && peerBy(t.by); readTalk(DM.book, 0); paint();
  const to = e && [...document.querySelectorAll('#whoList [data-card-for]')].find((b) => b.dataset.cardFor === e.peer); (to || DM.ui.take).focus({ preventScroll: true });
}
// 판을 닫으면 보던 대화도 닫는다 — 다시 열면 사람들 쪽이다
export function dmAway() { readTalk(DM.book, 0); paint(); }
const shutName = (t) => DM.known.get(t.by) || t.name;
// 지금 이 대화에 보낼 수 없는 까닭(보낼 수 있으면 빈 글)
function stopWhy(t) {
  if (shutOf(t.by, t.name)) return '막은 사람이에요';
  const e = peerBy(t.by); if (!e || t.gone !== null) return '마을에 없어요';
  return hearsDm(e) ? '' : '상대 화면이 옛 판이에요';
}
function sendLine() {
  const t = talkOf(DM.book, DM.book.open); if (!t || !dmOn()) return;
  sendFrom(DM.ui.inp, t, () => openTalk(t.id)); t.draft = DM.ui.inp.value;
}
// 칸의 글을 그 대화로 보낸다 — 칸을 비웠으면 참. 보내지 못한 글은 칸에 둔다. 막은 사람이거나 내 1:1 받기가 꺼져 있으면 하나씩 먼저 묻고, 풀거나 켜면 then
// 옮겨 이은 글이 한 번에 보낼 길이를 넘으면 앞만 보내고 나머지는 칸에 남는다
function sendFrom(inp, t, then) {
  const all = Array.from(inp.value), rest = all.slice(SAY_MAX).join('').trimStart();
  const m = cleanText(all.slice(0, SAY_MAX).join(''), SAY_MAX).trim(); if (!m) { inp.value = rest; return !rest; }
  if (shutOf(t.by, t.name)) { askFree(shutName(t), () => { if (stopWhy(t) || !takeFirst(then)) then(); }); return false; }
  const why = stopWhy(t); if (why) { UI.toast(why); return false; }
  if (takeFirst(then)) return false;
  const i = NET.connected ? post('dm', t.by, { m }) : null; if (i === null) { UI.toast(OFFLINE); return false; }
  addSent(t, i, m, now()); t.ask = null; inp.value = rest; paint(); return !rest;
}

// ---- 놀이 판 아래 한 줄 대화 ---------------------------------------------------------
// 놀이 판(feats/play.js)이 펴 둔 상대(by — 접거나 판이 걷히면 null)와 그 자리를 다시 그리는 함수. 펴 둔 동안 그 사람의 말은 읽은 것으로 치고 알림창을 띄우지 않는다
export function dmNear(by, repaint) {
  DM.nearPaint = repaint || null; if (DM.book.near === by) return; DM.book.near = by;
  const t = by && talkBy(DM.book, by); if (t) t.unread = 0; paint();
}
// 그 사람과 오간 마지막 줄 셋
export const nearLines = (by) => { const t = talkBy(DM.book, by); return t ? t.lines.slice(-3) : []; };
export const sendNear = (inp, by, name, then) => dmOn() && sendFrom(inp, talkWith(DM.book, by, name, now()), then);
// 둘만의 말을 쓰던 칸이 저절로 사라졌다 — 쓰던 이가 마저 누른 Enter 가 공개 말 칸을 열지 않게 잠깐 한 번 먹는다
export function eatEnter() { DM.eat = now() + EAT_MS; }
// 공개 말 칸의 안내 글 — 1:1 이 되는 허브에서는 Enter 가 온 1:1 이나 펼친 대화로도 가므로, 늘 모두에게 가는 칸임을 적는다. 대화창의 「1:1」 줄도 그때만 눌린다
function sayHint() {
  const on = dmOn(), n = $('#sayIn'), v = on ? '모두에게 말하기' : 'Enter 눌러 말하기';
  if (n.placeholder !== v) n.placeholder = v;
  $('#log').classList.toggle('talks', on);
}

// ---- 그리기 -------------------------------------------------------------------
// 바뀐 곳만 고친다 — 목록 · 입력 칸을 다시 짓지 않아 쓰던 글 · 한글 조합 · 초점이 남는다
export const setText = (n, v) => { if (n.textContent !== v) n.textContent = v; };
export const setHidden = (n, v) => { if (n.hidden !== v) n.hidden = v; };
// 목록(물건 → 자리)을 화면 자리와 맞춘다 — 걷힌 자리에 초점이 있었으면 캔버스로
export function fitList(box, held, list, make, fill) {
  for (const [it, n] of held) if (!list.includes(it)) { const had = n.contains(document.activeElement); n.remove(); held.delete(it); if (had) cv.focus({ preventScroll: true }); }
  for (const it of list) { let n = held.get(it); if (!n) { n = make(it); held.set(it, n); box.append(n); } fill(n, it); }
}
function paintChips(u, t, on) {
  const talks = on ? DM.book.talks : [];
  // 대화가 그 하나뿐인 대화 쪽에서는 머리 글과 같아 칩을 두지 않는다
  setHidden(u.chips, !talks.length || (!!t && talks.length === 1));
  fitList(u.chips, u.chipOf, talks, (k) => { const b = btn('', 'ghost chip', () => openTalk(k.id)); b.append(el('span', 'nm'), el('span', 'cnt')); return b; }, (b, k) => {
    const [nm, cnt] = b.children, here = !!t && t.id === k.id; setText(nm, k.name); setText(cnt, String(k.unread)); setHidden(cnt, !k.unread);
    b.classList.toggle('on', here); b.classList.toggle('gone', k.gone !== null); b.setAttribute('aria-pressed', String(here));
    b.setAttribute('aria-label', k.name + ' 1:1' + (k.unread ? ' 안 읽은 말 ' + k.unread : '') + (k.gone !== null ? ' 마을에 없어요' : ''));
  });
}
function paintLines(u, t) {
  // 대화를 새로 펼치면 줄을 다시 깔아 맨 아래를 보이고, 칩 줄도 그 칩이 보이게 굴린다
  if (DM.shown !== t.id) {
    DM.shown = t.id; u.log.textContent = ''; u.lineOf.clear(); u.inp.value = t.draft; u.log.setAttribute('aria-label', t.name + ' 1:1 대화');
    const c = u.chipOf.get(t); if (c) u.chips.scrollLeft = c.offsetLeft - u.chips.offsetLeft - 8;
  }
  const low = u.log.scrollHeight - u.log.scrollTop - u.log.clientHeight < 24, n = u.lineOf.size, last = t.lines[t.lines.length - 1], fresh = !!last && !u.lineOf.has(last);
  fitList(u.log, u.lineOf, t.lines, (l) => { const p = el('p', l.mine ? 'mine' : ''); p.append(el('span', 'm', l.m), el('i')); return p; }, (p, l) => setText(p.lastChild, lineNote(l)));
  if (!n || low || (fresh && last.mine)) u.log.scrollTop = u.log.scrollHeight;
}
function paintBlocked(u, on) {
  const list = on ? blocked() : [], sig = list.join('|'); if (u.shutSig === sig) return; u.shutSig = sig;
  const had = u.shutList.contains(document.activeElement); setHidden(u.shutPane, !list.length); u.shutList.textContent = '';
  for (const n of list) { const b = btn('풀기', '', () => unblock(n)); b.setAttribute('aria-label', n + ' 풀기'); u.shutList.append(el('span'), el('span', 'nm', n), b); }
  if (had) (u.shutList.querySelector('button') || u.take).focus({ preventScroll: true });
}
export function paint() { if (!DM.ui) return; paintSide(DM.ui); sayHint(); if (DM.nearPaint) DM.nearPaint(); }
function paintSide(u) {
  const on = dmOn(), t = on ? talkOf(DM.book, DM.book.open) : null, n = on ? unreadOf(DM.book) : 0;
  setText(u.num, String(n)); setHidden(u.badge, !n);
  if (u.side.hidden) return;
  // 1:1 이 꺼졌거나(되돌린 허브) 대화가 걷혀 대화 쪽이 사라지면 그 안의 초점은 캔버스로. 1:1 이 꺼져 쓰던 칸이 사라졌으면 마저 누른 Enter 를 먹는다(손으로 떠난 것은 아니다)
  const lost = !t && (u.pane.contains(document.activeElement) || u.head.contains(document.activeElement)), typed = !on && document.activeElement === u.inp;
  setHidden(u.top, !on || !!t); setHidden(u.head, !t); setHidden(u.pane, !t); setHidden(u.people, !!t); u.side.classList.toggle('talking', !!t);
  setText(u.take, '1:1 받기: ' + (refusal().dm ? '끔' : '켬')); setText(u.takePlay, '놀이 청하기 받기: ' + (refusesPlay() ? '끔' : '켬')); setHidden(u.takePlay, !(NET.feat && NET.feat.play));
  paintChips(u, t, on); paintBlocked(u, on);
  if (!t) { if (lost) { if (typed) eatEnter(); cv.focus({ preventScroll: true }); } return; }
  const why = stopWhy(t), shut = shutOf(t.by, t.name);
  setText(u.name, t.name); setText(u.shut, shut ? '풀기' : '막기'); setText(u.to, why ? t.name + ' · ' + why : t.name + '에게');
  u.inp.readOnly = !!why && !shut; paintLines(u, t);
  // 낮은 창에서 칩 · 줄이 늘어 쪽이 길어지면 쓰던 칸이 밀려나지 않게 맨 아래를 지킨다
  const tall = u.side.scrollHeight; if (u.tall !== tall) { u.tall = tall; if (document.activeElement === u.inp) u.side.scrollTop = tall; }
}
// 느린 박자(0.5초) — 6초 무답 · 떠난 대화 걷기 · 쉬던 설정 말, 다시 보이면 펼친 대화(놀이 판 아래의 것도)를 읽은 것으로
export function dmTick() {
  if (waitLines(DM.book, now())) $('#sayLive').textContent = '1:1 ' + lineNote({ st: 'dunno' });
  dropGone(DM.book, now()); if (DM.book.open) readTalk(DM.book, DM.book.open); const near = talkBy(DM.book, DM.book.near); if (near) near.unread = 0; pump(); paint();
}
// 글 칸 밖에서 누른 글쇠를 대화 쪽이 쓰는가 — 펼쳐 둔 동안 Enter 는 초점이 어디에 있든 1:1 입력 칸으로 간다(둘만의 말이 모두에게 나가지 않게 — 공개 말은 그 칸을
// 눌러서). 펼친 것이 없으면 안 읽은 1:1 을 연다. 대화 쪽 안의 다른 글쇠(화살표 · Space …)는 줄 목록을 굴리는 데 쓰고 걷기로 넘기지 않는다
function talkKey(ev) {
  const u = DM.ui; if (ev.code !== 'Enter') return ev.code !== 'Escape' && u.pane.contains(document.activeElement);
  const eat = now() < DM.eat; DM.eat = 0; if (!toPane() && !eat && !openUnread()) return false;
  ev.preventDefault(); return true;
}
export function dmInit() {
  UI.talkKey = talkKey;
  const u = DM.ui = { side: $('#side'), top: $('#dmTop'), take: $('#bDmTake'), takePlay: btn('', 'ghost', () => toggleTake('play')), head: $('#talkHead'), name: $('#talkName'), shut: $('#bTalkShut'), chips: $('#talkChips'), people: $('#peoplePane'), pane: $('#talkPane'), log: $('#talkLog'), to: $('#talkTo'), inp: $('#talkIn'), shutPane: $('#shutPane'), shutList: $('#shutList'), badge: $('#nDm'), num: $('#nDmNum'), chipOf: new Map(), lineOf: new Map(), shutSig: '' };
  u.take.onclick = () => toggleTake('dm'); u.takePlay.id = 'bPlayTake'; u.take.after(u.takePlay);
  $('#bTalkBack').onclick = () => backToPeople();
  // 묻는 창(whomFirst)을 연 Enter 를 아직 누르고 있으면 되풀이가 창의 단추를 누르지 않게 — 닫기를 눌러 칸으로 돌아가면 그 되풀이가 창을 다시 연다
  $('#card').addEventListener('keydown', (ev) => { if (ev.key === 'Enter' && ev.repeat && UI.modalOpen() && DM.whom && DM.whom.isConnected) ev.preventDefault(); });
  $('#bTalkEnd').onclick = () => { showSide(false); cv.focus({ preventScroll: true }); };
  u.shut.onclick = () => { const t = talkOf(DM.book, DM.book.open); if (!t) return; if (shutOf(t.by, t.name)) unblock(shutName(t)); else block(t.by, t.name); };
  const held = heldEnter(u.inp);
  // 공개 말 칸과 같은 꼴 — 한글 조합을 끝내는 Enter 는 보내지 않고, 이 칸의 Esc 는 칸에서 빠지는 데만 쓴다(창 · 바깥 틀로 넘기지 않음). 보낸 뒤에도 초점은
  // 이 칸에 둔다 — 이어서 쓰는 다음 줄이 걷기 · 도구 글쇠로 새지 않게
  u.inp.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); u.inp.blur(); cv.focus(); return; }
    if (ev.key !== 'Enter') return; ev.preventDefault(); if (ev.isComposing || ev.keyCode === 229 || held(ev)) return; sendLine();
  });
  u.inp.addEventListener('input', () => { const t = talkOf(DM.book, DM.book.open); if (t) t.draft = u.inp.value; });
  $('#talkForm').addEventListener('submit', (ev) => { ev.preventDefault(); sendLine(); if (!UI.modalOpen()) u.inp.focus({ preventScroll: true }); });
}
