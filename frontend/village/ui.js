// Purpose: 텃밭마을 화면 둘레 — 머리 띠 · 알림 · 대화창(1:1 줄 포함) · 사람들 판(놀이 판과 한 번에 하나) · 사람 카드 · 도구 띠 · 창(가게 · 출하 상자 · 게시판 · 내 모습 · 도움말)을 맡는다.
import { PAL } from './palette.js';
import { $, clamp, dayNow, clockText, weatherOf, WEATHER_KO, dayLabel, bridgeCall, SAY_MAX } from './base.js';
import { ART, BRIDGE, NET, S, TOOLS, cv, V, UI, store } from './state.js';
import { sceneLabelOf, everyoneHere, goToPeer, visitFarm, visitHouse, refreshMail } from './scenes.js';
import { burst, float, markDirty } from './draw.js';
import { netTick, nameOf, myName, say, emote } from './net.js';
import { keys, setTool } from './input.js';
import { charSprite } from './art/people.js';
import { EMOTES } from './art/objects.js';
import { furnSprite } from './art/furniture.js';
import { setDeco, stow } from './feats/deco.js';
import { dmInit, dmOn, dmAway, hearsDm, isBlocked, openUnread, talkTo, toPane, block, unblock, sayFrom, whomFirst, paint as dmPaint } from './feats/dm.js';
import { askPlay, hearsPlay, playFold, playInit, playOn, toNear, unseenPay } from './feats/play.js';
import { sitButton, spotsOf } from './feats/sit.js';
import { cleanText } from './rules/text.js';
import { SKIN, HAIRS, HAIRC, SHIRT, PANTS, PERSON, randomLook, lookShirt } from './rules/look.js';
import { CROPS } from './rules/farm.js';
import { FURN } from './rules/house.js';
import { stampInit, stampBoard } from './feats/stamp.js';

// ---- 화면 둘레: 머리 띠 · 알림 · 대화 · 도구 · 창 ------------------------------------
export function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
export function btn(text, cls, on) { const b = el('button', 'btn' + (cls ? ' ' + cls : ''), text); b.type = 'button'; if (on) b.onclick = on; return b; }
// 도트 그림을 DOM 에 붙일 때는 새 캔버스에 옮겨 그리고 정수 배로 키운다.
export function thumb(spr, box) {
  const c = document.createElement('canvas'); c.width = spr.width; c.height = spr.height; c.getContext('2d').drawImage(spr, 0, 0);
  let k = Math.min(box / spr.width, box / spr.height); if (k >= 1) k = Math.floor(k);
  c.style.width = Math.round(spr.width * k) + 'px'; c.style.height = Math.round(spr.height * k) + 'px'; c.style.imageRendering = 'pixelated';
  return c;
}
UI.toast = (m) => {
  const box = $('#toasts'); const t = el('div', 'toast', m); box.append(t);
  const max = matchMedia('(max-width:700px)').matches ? 2 : 3; // 좁은 화면에서는 둘까지 — 시계 · 장소 판을 오래 가리지 않게
  while (box.children.length > max) box.firstChild.remove();
  setTimeout(() => t.remove(), 2800);
};
function addLog(p) { const L = $('#log'); L.append(p); while (L.children.length > 40) L.firstChild.remove(); L.scrollTop = L.scrollHeight; }
// 말한 사람이 있는 줄에는 그 사람 열쇠 · 아이디를 달아 둔다 — 막으면 그 줄을 찾아 걷는다
function sayLine(name, m, by) { const p = el('p'); p.append(el('b', null, name), document.createTextNode(m)); if (by) { p.dataset.by = by; p.dataset.name = name; } return p; }
// 화면 읽기 프로그램에는 남의 말을 읽어 준다(내 말은 대화창에만)
UI.log = (name, m, where, announce, by) => {
  const p = sayLine(name, m, by); if (where) p.append(el('i', null, where)); addLog(p);
  S.talk.push({ name, m, t: Date.now(), by: by || null }); if (S.talk.length > 12) S.talk.shift();
  if (announce) $('#sayLive').textContent = name + ': ' + m;
};
// 1:1 로 온 말 — 앞에 「1:1」 표를 달고, 누르면 go(그 대화를 연다). 게시판 「최근 이야기」(S.talk)에는 넣지 않는다
UI.dmLog = (name, m, by, go) => { const p = sayLine(name, m, by); p.classList.add('dm'); p.prepend(el('span', 'tag', '1:1')); p.onclick = go; addLog(p); };
// 막은 사람의 줄을 걷는다 — his(사람 열쇠, 아이디) 가 참인 줄
UI.hush = (his) => { for (const p of document.querySelectorAll('#log p[data-by]')) if (his(p.dataset.by, p.dataset.name)) p.remove(); };
UI.sys = (m) => { addLog(el('p', 'sys', m)); $('#sayLive').textContent = m; };
// 연결 표지는 부모 화면의 표지 값(status)을 작게 옮긴다
// 낱말은 부모 화면 가운데 판과 같다(한 상태 한 글). 서버 저장이면 닫힘 낱말이 다르고, 아직 안 닿은 판이 남아 있는 동안 「저장 대기」 를 붙인다
const NET_WORDS = { live: '실시간', slow: '느린 연결', retry: '다시 붙는 중', moved: '다른 창에서 들어왔어요', full: '마을이 꽉 찼어요', off: '꺼짐' };
UI.net = () => {
  const st = bridgeCall(() => String(BRIDGE.status()), '');
  const known = Object.prototype.hasOwnProperty.call(NET_WORDS, st);
  const key = known ? st : NET.connected ? 'live' : 'wait', base = S.srv && st === 'moved' ? '다른 곳에서 들어왔어요' : known ? NET_WORDS[st] : NET.connected ? '연결됨' : '연결 중';
  const word = S.srv && bridgeCall(() => S.srv.state(), '') === 'wait' ? base + ' · 저장 대기' : base;
  const n = $('#net'); if (n.dataset.st !== key) n.dataset.st = key;
  const t = $('#netTxt'); if (t.textContent !== word) t.textContent = word;
};
UI.people = () => { S.peopleDirty = true; };
function realPeers() { return [...NET.peers.values()].filter((e) => e.p); }
function peopleSig() {
  const r = realPeers().map((e) => e.peer + '|' + nameOf(e) + '|' + e.p.sc + '|' + e.sid + (e.farm ? 1 : 0) + (hearsDm(e) ? 1 : 0) + (hearsPlay(e) ? 1 : 0) + (isBlocked(e) ? 1 : 0)).join('#');
  return r + '#' + dmOn() + playOn() + '#' + S.sceneKey + '#' + myName() + '#' + S.sidNum;
}
UI.peopleTick = () => {
  if (!S.peopleDirty) return; S.peopleDirty = false;
  const sig = peopleSig(); if (sig === S.peopleSig) return; S.peopleSig = sig;
  refreshMail();
  $('#nPeople').textContent = String(1 + realPeers().length);
  if (!$('#side').hidden) renderWho();
};
function whoRow(list, col, name, at, button) {
  const d = el('span', 'dot'); d.style.background = col; const nm = el('span', 'nm', name); nm.append(el('span', 'at', at));
  list.append(d, nm, button || el('span'));
}
// 이웃 줄의 「고르기」 는 그 줄 바로 아래에 사람 카드를 펼친다(다시 누르면 접음) — 키보드만으로 Tab → 고르기 → 찾아가기.
// 목록을 다시 지어도 펼친 카드는 그 사람 줄 아래에 다시 두고, 카드 안 · 「고르기」 · 「내 모습」 에 있던 초점은 같은 단추로 돌려준다(그 사람이 떠났으면 캔버스)
function renderWho() {
  const L = $('#whoList'), c = CARD.el, side = CARD.at === 'side', had = document.activeElement;
  const focusAct = side && c.contains(had) ? had.dataset.act : null, focusRow = !focusAct && L.contains(had) ? had.dataset.cardFor || 'me' : null;
  L.textContent = '';
  whoRow(L, lookShirt(S.save.look), myName() + ' · 나', sceneLabelOf(S.sceneKey), btn('내 모습', 'ghost', () => UI.avatar()));
  for (const e of realPeers()) {
    const b = btn('고르기', '', () => (CARD.at === 'side' && CARD.k === e.peer ? UI.cardClose(true) : UI.card(e.peer, 'side', b)));
    b.dataset.cardFor = e.peer; b.setAttribute('aria-controls', 'pmenu'); b.setAttribute('aria-expanded', 'false'); b.setAttribute('aria-label', nameOf(e) + ' 고르기');
    whoRow(L, lookShirt(e.p.lk), nameOf(e), sceneLabelOf(e.p.sc) + (dmOn() && isBlocked(e) ? ' · 막은 사람' : ''), b);
  }
  if (focusRow) ((focusRow === 'me' ? L.querySelector('button') : pickBtn(focusRow)) || cv).focus({ preventScroll: true });
  if (!side) return;
  const at = pickBtn(CARD.k);
  if (!at) { UI.cardClose(); if (focusAct) cv.focus({ preventScroll: true }); return; }
  fillCard(CARD.k); at.after(c); markPicked();
  // 그사이 꺼진 단추(말 걸기)는 초점을 받지 못한다 — 그 줄의 「고르기」 로
  const f = focusAct && [...c.querySelectorAll('button')].find((x) => x.dataset.act === focusAct); if (focusAct) (f && !f.disabled ? f : at).focus({ preventScroll: true });
}
UI.hotbar = () => {
  const hb = $('#hotbar'); hb.textContent = '';
  TOOLS.forEach((t, i) => {
    const b = el('button', 'slot' + (S.tool === i ? ' on' : '')); b.type = 'button'; b.title = t.n + ' (' + (i + 1) + ')';
    const cnt = t.seed != null ? S.save.seeds[t.seed] : null;
    b.setAttribute('aria-label', t.n + (cnt != null ? ' ' + cnt + '개' : '')); b.setAttribute('aria-pressed', String(S.tool === i));
    b.append(thumb(ART.icon[t.k], 36), el('span', 'k', String(i + 1))); if (cnt != null) b.append(el('span', 'n', String(cnt)));
    b.onclick = () => { setTool(i); cv.focus(); };
    hb.append(b);
  });
};
UI.emotes = () => {
  const box = $('#emos'); box.textContent = '';
  for (const e of EMOTES) { const b = el('button'); b.type = 'button'; b.title = e.n; b.setAttribute('aria-label', e.n); b.append(thumb(ART.emo[e.k], 28)); b.onclick = () => { emote(e.k); cv.focus(); }; box.append(b); }
  box.append(sitButton());
};
UI.hud = () => {
  const d = dayNow(); $('#hClock').textContent = clockText();
  $('#hDay').textContent = dayLabel(d) + '일 · ' + WEATHER_KO[weatherOf(d)];
  $('#hCoin').textContent = (S.save.coins - unseenPay()).toLocaleString('ko-KR') + '원';
};
UI.where = () => { const visit = S.owner && S.owner !== S.sid; $('#hWhere').textContent = sceneLabelOf(S.sceneKey) + (visit ? ' · 구경 중' : ''); };
// 사람들 판 열고 닫기 — 닫으면 보던 1:1 대화도 닫혀, 단추로 다시 열면 사람들 쪽이다. 열면 펼친 놀이 판은 접힌다(곁 판은 한 번에 하나)
export function showSide(open) {
  const side = $('#side'); if (side.hidden === !open) return; side.hidden = !open;
  if (!open) { if (CARD.at === 'side') UI.cardClose(); dmAway(); }
  $('#bPeople').classList.toggle('on', open); $('#bPeople').setAttribute('aria-pressed', String(open));
  if (open) { playFold(); S.peopleSig = ''; S.peopleDirty = true; UI.peopleTick(); renderWho(); dmPaint(); }
}
export function toggleSide() { showSide($('#side').hidden); }

// ---- 사람 카드(#pmenu) ---------------------------------------------------------------
// 사람을 누르거나 「사람들」 판 줄에서 고르면 뜨는 카드 하나 — 창(모달)이 아니라 걷기 · 그리기는 그대로 돈다. 자리는 둘이다:
// stage(캔버스에서 누름 — 그 사람 곁에 띄우고 무대 안으로 당김, 사람을 따라 옮김) · side(사람들 판 줄의 「고르기」 — 그 줄 바로 아래에 펼침).
// 열쇠 k 는 이웃의 peer 또는 'me'. 닫힘 — Esc · 다른 곳 누르기 · 걷기 · 창 열기 · 상대가 장면을 떠남(stage) · 상대가 마을을 떠남(side) · 사람들 판 닫기
const CARD = { el: null, k: null, at: null, sc: '', t: 0, w: 0, h: 0, room: '', left: NaN, top: NaN };
const cardPeer = (k) => (k === 'me' ? null : NET.peers.get(k) || null);
const pickBtn = (k) => [...document.querySelectorAll('#whoList [data-card-for]')].find((b) => b.dataset.cardFor === k) || null;
function markPicked() { for (const b of document.querySelectorAll('#whoList [data-card-for]')) { const on = CARD.at === 'side' && b.dataset.cardFor === CARD.k; b.classList.toggle('on', on); b.setAttribute('aria-expanded', String(on)); } }
// 단추 [표지, 글, 하는 일, 끈 까닭] — 이웃: 찾아가기 · 농장 구경 · 집 구경, 1:1 이 되는 허브면 말 걸기 · 막기(풀기)까지, 놀이가 되는 허브이고 그 사람 화면도 알면 같이 놀기, 나: 바닥 앉기 · 일어서기(감정 띠 끝 「앉기」 단추를 눌러 같은 동작을 한다) · 내 모습
const sitLabel = () => (S.me.po ? '일어서기' : '앉기');
function cardActs(k) {
  if (k === 'me') return [['sit', sitLabel(), () => $('#bSit').click()], ['look', '내 모습', () => UI.avatar()]];
  const e = cardPeer(k);
  const acts = [['go', '찾아가기', () => goToPeer(e)], ['farm', '농장 구경', () => visitFarm(e.key, e)], ['house', '집 구경', () => visitHouse(e.key, e)]];
  if (!e.by || !e.name) return acts;
  if (dmOn()) acts.push(['talk', '말 걸기', () => talkTo(e), hearsDm(e) ? '' : '상대 화면이 옛 판이에요']);
  if (playOn() && hearsPlay(e)) acts.push(['play', '같이 놀기', () => askPlay(e)]);
  if (dmOn()) acts.push(isBlocked(e) ? ['free', '풀기', () => unblock(e.name)] : ['block', '막기', () => block(e.by, e.name)]);
  return acts;
}
function fillCard(k) {
  const c = CARD.el, e = cardPeer(k), name = k === 'me' ? myName() : nameOf(e);
  c.textContent = '';
  const head = el('p', 'pn', k === 'me' ? name + ' · 나' : name); head.append(el('span', 'at', sceneLabelOf(k === 'me' ? S.sceneKey : e.p.sc)));
  const acts = el('div', 'acts');
  for (const [a, label, run, why] of cardActs(k)) {
    const b = btn(label, '', () => { UI.cardClose(); cv.focus({ preventScroll: true }); run(); }); b.dataset.act = a; acts.append(b);
    if (why) { const w = el('span', 'why', why); w.id = 'cardWhy'; b.disabled = true; b.setAttribute('aria-describedby', w.id); acts.append(w); }
  }
  c.append(head, acts); c.setAttribute('aria-label', name + ' 사람 카드');
}
UI.cardOpen = () => CARD.k !== null;
// 내 카드를 띄운 채 자세가 바뀌면(X · Space · 다툼에 져 일어섬 · 앉은 가구가 옮겨짐) 단추 글도 따라간다 — 「앉기」 를 눌렀는데 일어서지 않게
UI.cardSit = () => { const b = CARD.k === 'me' && CARD.el.querySelector('[data-act="sit"]'); if (b) { b.textContent = sitLabel(); measureCard(); } };
// 사람들 판 줄 아래에 편 카드가 판 아래로 잘리면 판만 굴려 다 보이게 한다(판보다 크면 카드 위 끝까지). scrollIntoView 는 무대 · 바깥 문서까지 굴릴 수 있어 쓰지 않는다
function showInSide(c) {
  const side = $('#side'), top = side.getBoundingClientRect().top + side.clientTop, r = c.getBoundingClientRect(), gap = 12;
  const below = r.bottom + gap - (top + side.clientHeight);
  if (below > 0) side.scrollTop += Math.min(below, r.top - gap - top);
}
// at 'stage' 는 누른 사람 곁에, 'side' 는 from(그 줄의 「고르기」) 바로 뒤에 — 고르면 첫 단추로 초점을 옮긴다
UI.card = (k, at, from) => {
  const e = cardPeer(k); if (k !== 'me' && !(e && e.p)) return;
  const c = CARD.el;
  Object.assign(CARD, { k, at, sc: S.sceneKey, left: NaN, top: NaN });
  // 터치 · 펜으로 누른 사람이 카드를 띄웠을 때는 손가락을 뗄 때 오는 click 이 카드 단추 위에 떨어질 수 있다 — 연 직후 잠깐은 버린다(창과 같은 길)
  CARD.t = at === 'stage' && S.ptrType && S.ptrType !== 'mouse' && performance.now() - (S.ptrT || 0) < 150 ? performance.now() : 0;
  fillCard(k); c.hidden = false;
  if (at === 'side') { from.after(c); markPicked(); const first = c.querySelector('button'); if (first) first.focus({ preventScroll: true }); showInSide(c); return; }
  $('#stage').append(c); markPicked(); S.me.path = null; S.me.pending = null;
  measureCard(); placeCard();
};
// back(Esc)이면 초점을 연 자리로 — 사람들 판 줄의 「고르기」, 캔버스에서 띄운 것은 캔버스. 그 밖에 카드 안에 있던 초점은 캔버스로
UI.cardClose = (back) => {
  if (CARD.k === null) return;
  const c = CARD.el, had = c.contains(document.activeElement), at = CARD.at, k = CARD.k;
  CARD.k = null; CARD.at = null; c.hidden = true; markPicked();
  if (had) ((back && at === 'side' && pickBtn(k)) || cv).focus({ preventScroll: true });
};
const cardRoom = () => V.cw + 'x' + V.ch; // 단추 줄 수는 창의 폭 · 높이로 바뀐다(village.css)
function measureCard() { const c = CARD.el; CARD.w = c.offsetWidth; CARD.h = c.offsetHeight; CARD.room = cardRoom(); }
// 그 사람(그린 발 점 — 자리에 앉았으면 그 자리) 오른쪽(모자라면 왼쪽)에 머리 높이로 놓고, 무대(아래 띠가 가린 만큼은 뺌) 안으로 당긴다. 바뀐 때만 자리를 쓴다
function placeCard() {
  if (CARD.room !== cardRoom()) measureCard();
  const { x: fx, y0: fy } = spotsOf(everyoneHere())(cardPeer(CARD.k));
  const W = V.cw / V.dpr, H = V.ch / V.dpr, bot = (V.insB * V.S) / V.dpr;
  const sx = (wx) => (wx * V.S - Math.round(V.camX * V.S)) / V.dpr, sy = (wy) => (wy * V.S - Math.round(V.camY * V.S)) / V.dpr;
  let left = sx(fx + 10) + 6; if (left + CARD.w > W - 8) left = sx(fx - 10) - 6 - CARD.w;
  left = Math.round(clamp(left, 8, Math.max(8, W - CARD.w - 8)));
  const top = Math.round(clamp(sy(fy - 20) - CARD.h / 2, 8, Math.max(8, H - bot - CARD.h - 8)));
  if (left === CARD.left && top === CARD.top) return;
  CARD.left = left; CARD.top = top; CARD.el.style.left = left + 'px'; CARD.el.style.top = top + 'px';
}
// 그리기 돌림이 프레임마다 — 상대가 떠났거나(장면 · 마을) 내가 장면을 옮겼으면 닫고, 아니면 사람을 따라 옮긴다
UI.cardTick = () => {
  if (CARD.k === null) return;
  const e = cardPeer(CARD.k);
  if (CARD.k !== 'me' && (!e || !e.p || (CARD.at === 'stage' && e.p.sc !== S.sceneKey))) { UI.cardClose(); return; }
  if (CARD.at !== 'stage') return;
  if (S.sceneKey !== CARD.sc || UI.modalOpen()) { UI.cardClose(); return; }
  placeCard();
};

// ---- 창 ---------------------------------------------------------------------
UI.modalOpen = () => $('#modal').classList.contains('on');
UI.open = (title, build) => {
  UI.cardClose();
  if (!UI.modalOpen()) S.modalRet = document.activeElement;
  // 터치 · 펜으로 방금 누른 것이 창을 열었을 때만 잠깐 click 을 버린다(마우스 click 은 창에 떨어지지 않는다)
  S.modalT = S.ptrType && S.ptrType !== 'mouse' && performance.now() - (S.ptrT || 0) < 150 ? performance.now() : 0;
  const card = $('#card'); card.textContent = '';
  card.append(btn('닫기', 'ghost x', UI.close), el('h2', null, title)); build(card);
  $('#modal').classList.add('on'); card.setAttribute('aria-label', title); setInert(true);
  card.scrollTop = 0; // 늘 맨 위부터 — 앞 창을 굴려 둔 자리가 남는다(감춘 동안에는 고쳐지지 않아 띄운 뒤에 적는다)
  // 첫 초점은 닫기 단추 — 입력 칸에 주면 터치 화면에서 자판이 바로 올라온다
  const first = card.querySelector('.x'); if (first) first.focus({ preventScroll: true });
  keys.clear(); S.me.path = null;
};
// 닫으면 연 단추로 초점을 돌려준다(없으면 게임 화면). 놀이 판을 펴 둔 채 머리 띠 단추로 연 창이면 놀이가 초점을 쥔다 — 단추에 돌아가면 이어 누른 Space 가
// 신발을 멈추지 않고 그 창을 다시 연다
// 창이 열린 동안 뒤의 단추들은 누를 수도 Tab 으로 갈 수도 없게
function setInert(on) { for (const q of ['header.top', '.bottom', '#side', '#deco', '#cv', '#play', '#playChip', '#stampCard']) { const e = $(q); if (e) e.inert = on; } }
UI.close = () => { $('#modal').classList.remove('on'); setInert(false); const r = S.modalRet; S.modalRet = null; if (r && r.closest('header.top') && UI.playStand()) return; (r && r.isConnected && r !== document.body && !r.closest('#modal') ? r : cv).focus({ preventScroll: true }); };
// 창이 열려 있는 동안 Tab 은 놀이 청하기 카드(창 위에 떠도 누를 수 있다 — 문서 차례도 창보다 앞)와 창 안에서만 돈다
UI.trapTab = (ev) => {
  const card = $('#card'); const list = ['#ask', '#card'].flatMap((q) => [...$(q).querySelectorAll('button:not([disabled]),input,[tabindex]:not([tabindex="-1"])')]).filter((x) => x.offsetParent);
  if (!list.length) return; const first = list[0], last = list[list.length - 1], a = document.activeElement;
  if (!card.contains(a) && !$('#ask').contains(a)) { ev.preventDefault(); first.focus(); }
  else if (ev.shiftKey && a === first) { ev.preventDefault(); last.focus(); }
  else if (!ev.shiftKey && a === last) { ev.preventDefault(); first.focus(); }
};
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
UI.board = () => UI.open('마을 게시판', (card) => {
  stampBoard(card);
  card.append(el('h3', null, '날씨'));
  const w = el('div', 'board'); const d0 = dayNow();
  for (let k = 0; k < 4; k++) { const d = d0 + k; w.append(el('p', null, (k === 0 ? '오늘' : k === 1 ? '내일' : k + '일 뒤') + ' · ' + dayLabel(d) + '일 · ' + WEATHER_KO[weatherOf(d)])); }
  card.append(w, el('h3', null, '최근 이야기'));
  const t = el('div', 'board');
  if (!S.talk.length) t.append(el('p', null, '아직 아무 말도 없어요'));
  for (const m of S.talk.slice().reverse()) { const p = el('p'); p.append(el('b', null, m.name + '  '), document.createTextNode(m.m)); t.append(p); }
  card.append(t, el('p', 'mark', '최근 이야기는 이 화면을 연 뒤에 오간 말만 보여요. 어디에도 남지 않아요.'));
});
UI.avatar = () => UI.open('내 모습', (card) => {
  const look = S.save.look.split('').map(Number); let dir = 0, fr = 0;
  const wrap = el('div', 'av'); const pv = document.createElement('canvas'); pv.width = 30; pv.height = 45; const px = pv.getContext('2d'); px.imageSmoothingEnabled = false;
  const right = el('div'); wrap.append(pv, right); card.append(wrap);
  const drawPv = () => { px.clearRect(0, 0, 30, 45); px.fillStyle = PAL.blackA13; px.beginPath(); px.ellipse(15, 37, 6, 2, 0, 0, Math.PI * 2); px.fill(); px.drawImage(charSprite(look.join(''), dir, fr), 15 - PERSON.ox, 36 - PERSON.oy); };
  const id = el('p', 'field'); id.append(el('span', null, '아이디 '), el('b', null, myName())); right.append(id);
  const rows = [['피부', SKIN.map((c) => ({ c }))], ['머리 모양', HAIRS.map((n) => ({ n }))], ['머리 색', HAIRC.map((c) => ({ c }))], ['윗옷', SHIRT.map((c) => ({ c }))], ['바지', PANTS.map((c) => ({ c }))]];
  const pickers = [];
  rows.forEach(([name, opts], ri2) => {
    right.append(el('h3', null, name)); const box = el('div', 'pick'); right.append(box);
    const paint = () => { box.textContent = ''; opts.forEach((o, i) => { const b = el('button', look[ri2] === i ? 'on' : '', o.n ? o.n[0] : ''); b.type = 'button'; b.title = o.n || name + ' ' + (i + 1); b.setAttribute('aria-label', b.title); b.setAttribute('aria-pressed', String(look[ri2] === i)); b.style.background = o.c || PAL.slot; b.onclick = () => { look[ri2] = i; paint(); drawPv(); }; box.append(b); }); };
    pickers.push(paint); paint();
  });
  const DIRS = [0, 3, 1, 2];
  const row = el('div', 'row'); row.style.marginTop = '14px';
  row.append(btn('돌려 보기', 'ghost', () => { dir = DIRS[(DIRS.indexOf(dir) + 1) % 4]; drawPv(); }),
    btn('아무렇게나', 'ghost', () => { randomLook().split('').forEach((v, i) => (look[i] = +v)); pickers.forEach((d) => d()); drawPv(); }),
    btn('이대로 하기', 'on', () => { S.save.look = look.join(''); markDirty(); S.peopleDirty = true; netTick(); UI.close(); UI.toast('모습을 바꿨어요'); }));
  card.append(row);
  drawPv(); let n = 0; const iv = setInterval(() => { if (!UI.modalOpen() || !pv.isConnected) return clearInterval(iv); fr = [1, 0, 2, 0][n++ % 4]; drawPv(); }, 180);
});
UI.help = () => UI.open('도움말', (card) => {
  const k = el('div', 'keys'), dm = dmOn(), play = playOn();
  // 1:1 · 놀이가 꺼진 서버(끄개 · 옛 허브)에서는 그 글쇠도 말하지 않는다
  [['방향키 · WASD', '걷기'], ['화면 누르기', '그 자리로 걸어가기 · 가까우면 바로 쓰기'], ['Space · E', '앞에 있는 것 쓰기(밭 · 가게 · 게시판 · 우편함 · 출하 상자 · 의자) · 앉아 있으면 일어서기' + (play ? '(놀이 탁자에 마주 앉았으면 같이 놀기)' : '') + ' · 집 꾸미는 동안은 앞 가구 집기'], ['X', '바닥에 앉기 · 일어서기'], ['1 ~ 6', '도구 고르기'],
    ['Enter', '말하기(말풍선 · 대화창)' + (dm ? ' · 안 읽은 1:1 이 있거나 1:1 ' + (play ? '이나 놀이 판을 ' : '쪽을 ') + '펼쳐 두면 1:1 로' : '')], ...(play ? [['1 ~ 9 · 0 · Space', '같이 놀기에서 내 차례면: 손(1 가위 · 2 바위 · 3 보) · 구슬 수(0 은 열 개) · 홀 1 · 짝 2 · 신발은 Space 두 번']] : []), ['R · Del · Esc', '집 꾸미기: 방향 바꾸기 · 창고에 넣기 · 취소']]
    .forEach(([a, b]) => { const kb = el('kbd', null, a); k.append(kb, el('span', null, b)); });
  card.append(el('h3', null, '조작'), k);
  card.append(el('h3', null, '마을'));
  for (const s of ['마을에 들어온 사람끼리 위치 · 말 · 감정 표현이 바로 오가요. 우편함이나 사람 카드(사람을 누르거나 「사람들」 판에서 고르기)로 이웃을 찾아가고 농장과 집을 구경할 수 있어요.',
    S.srv ? '말은 어디에도 남지 않아요. 내 농장 · 집 · 돈과 아이디는 서버에 저장돼서 다른 PC 에서도 이어져요.' : store.ok ? '말은 어디에도 남지 않아요. 내 농장 · 집 · 돈은 이 브라우저에만 남아요.' : '말은 어디에도 남지 않아요. 이 브라우저에서는 농장 · 집 · 돈도 저장이 안 돼서 화면을 닫으면 처음부터 다시 시작해요.'])
    card.append(el('p', null, s));
  if (dm) card.append(el('p', null, '사람 카드의 「말 걸기」 로 둘이서만 말할 수 있어요(1:1). 「막기」 를 누른 사람의 1:1 과 말은 보이지 않아요.'));
  if (play) card.append(el('p', null, '사람 카드의 「같이 놀기」 로 오목 · 가위바위보 · 홀짝 · 신발 멀리 던지기를 둘이 할 수 있어요. 이기면 동전을 받고, 져도 잃는 것은 없어요.'));
  card.append(el('h3', null, '하루'));
  card.append(el('p', null, '하루는 실제 5분이에요(06:00 ~ 02:00). 물 준 날이나 비 온 날 지나면 작물이 한 단계 자라요. 모든 사람이 같은 시계 · 같은 날씨를 봐요.'));
});
UI.init = () => {
  stampInit();
  $('#bPeople').onclick = () => toggleSide();
  $('#bMe').onclick = () => UI.avatar();
  // 아이디는 커뮤니티 화면의 아이디 폼이 바꾼다
  $('#bRename').onclick = () => bridgeCall(() => BRIDGE.rename());
  $('#bHelp').onclick = () => UI.help();
  // 사람 카드 — 터치로 띄운 직후의 click 은 버리고(UI.card), 카드 밖을 누르면 닫는다(사람을 누른 것이면 캔버스가 곧바로 다시 띄운다 · 「고르기」 는 스스로 접고 편다)
  const card = el('div', 'pmenu panel'); card.id = 'pmenu'; card.hidden = true; card.setAttribute('role', 'group'); CARD.el = card; $('#stage').append(card);
  card.addEventListener('click', (ev) => { if (CARD.t && performance.now() - CARD.t < 450) { ev.stopImmediatePropagation(); ev.preventDefault(); } }, true);
  document.addEventListener('pointerdown', (ev) => { const t = ev.target; if (CARD.k !== null && !card.contains(t) && !(t instanceof Element && t.closest('[data-card-for]'))) UI.cardClose(); }, true);
  // 바깥을 눌러 닫기는 click 에서 — pointerdown 이면 그 뒤 브라우저가 초점을 body 로 옮겨 버린다
  // 터치로 연 창은 손가락을 뗄 때 오는 click 이 창 위에 떨어진다 — 연 직후 잠깐은 그 click 을 버린다(바로 닫힘 · 단추 눌림 막기)
  $('#modal').addEventListener('click', (ev) => { if (S.modalT && performance.now() - S.modalT < 450) { ev.stopImmediatePropagation(); ev.preventDefault(); } }, true);
  $('#modal').addEventListener('click', (ev) => { if (ev.target === $('#modal')) UI.close(); });
  // 누른 뒤 초점은 게임 화면으로 — 단추에 남으면 의자 앞 Space 가 가구 집기가 아니라 이 단추를 다시 눌러 꾸미기를 끈다
  $('#bDeco').onclick = () => { setDeco(!S.deco.on); cv.focus(); };
  $('#bStow').onclick = () => stow();
  $('#bTurn').onclick = () => { if (S.deco.hold) S.deco.hold.r ^= 1; };
  const inp = $('#sayIn');
  // 말 칸의 Esc 는 말 칸에서 빠지는 데만 쓴다 — 창 처리기까지 오르면 초점이 캔버스로 옮겨진 뒤라 들고 있던 가구 · 꾸미기까지 닫는다(Esc 는 맨 위 하나만).
  // 막음(preventDefault)은 바깥 틀이 이 Esc 를 바깥 판에 넘기지 않게 하는 표지다
  inp.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); inp.blur(); cv.focus(); return; }
    // 말 칸의 Enter 도 여기서 끝난다 — 오르면 창 처리기가 한 번 더 세어, 1:1 쪽이나 놀이 판을 펼쳐 둔 동안 초점이 1:1 칸으로 옮겨 가 다음 공개 말이 둘만의 말로
    // 나간다. 보낸 뒤에도 초점은 이 칸에 둔다(이어서 쓴다)
    if (ev.key !== 'Enter') return; ev.preventDefault(); ev.stopPropagation(); if (ev.isComposing || ev.keyCode === 229) return; if (!sendSay(ev.repeat)) inp.focus({ preventScroll: true });
  });
  inp.addEventListener('input', () => sayFrom(inp.value));
  $('#sayForm').addEventListener('submit', (ev) => { ev.preventDefault(); sendSay(); });
  dmInit();
  playInit();
  UI.hotbar(); UI.emotes(); UI.net(); UI.hud();
};
// 1:1 칸으로 옮겨 갔으면 참 — 공개 말을 보낸 뒤 초점이 이 칸에 남으므로, 빈 칸의 Enter 는 온 1:1 에 답하려는 것이다. 안 읽은 대화를 열고, 없으면 무대의 Enter 처럼
// 펴 둔 놀이 판 · 대화 쪽의 칸으로 간다 — 펴 둔 상대의 말은 오자마자 읽은 것이 되어 안 읽은 수로는 모른다(held: 보낸 Enter 를 누른 채면 옮기지 않는다)
// 글을 쓰기 시작하기 앞에 온 안 읽은 1:1 이 있으면 누구에게 말할지 먼저 묻는다(창이 떠 있는 동안 같은 Enter 의 submit 은 다시 세지 않는다)
function sendSay(held) {
  if (UI.modalOpen()) return true;
  const inp = $('#sayIn'); const m = cleanText(inp.value, SAY_MAX).trim();
  if (!m && !held && (openUnread() || toNear() || toPane())) { inp.value = ''; sayFrom(''); return true; }
  if (m && whomFirst(inp, sayAll)) return true;
  // 너무 빨리 말하면 글을 그대로 둔다(허브가 받지 않는다)
  if (m && !say(m)) return false;
  inp.value = ''; sayFrom(''); inp.blur(); cv.focus(); return false;
}
// 묻는 창에서 「모두에게」 — 그 사이 칸에 든 글까지 보내고 초점은 칸에 남는다(창을 닫으며 돌아와 있다)
function sayAll() {
  const inp = $('#sayIn'), m = cleanText(inp.value, SAY_MAX).trim();
  if (m && !say(m)) return; inp.value = ''; sayFrom('');
}
