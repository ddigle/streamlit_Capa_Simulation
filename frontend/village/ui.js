// Purpose: 텃밭마을 화면 둘레 — 머리 띠 · 알림 · 대화창 · 사람들 판 · 도구 띠 · 창(가게 · 출하 상자 · 게시판 · 내 모습 · 도움말)을 맡는다.
import { PAL } from './palette.js';
import { $, dayNow, clockText, weatherOf, WEATHER_KO, dayLabel, bridgeCall, SAY_MAX } from './base.js';
import { ART, BRIDGE, NET, S, TOOLS, cv, UI, store } from './state.js';
import { sceneLabelOf, goToPeer, refreshMail } from './scenes.js';
import { burst, float, markDirty } from './draw.js';
import { netTick, nameOf, myName, say, emote } from './net.js';
import { keys, setTool } from './input.js';
import { charSprite } from './art/people.js';
import { EMOTES } from './art/objects.js';
import { furnSprite } from './art/furniture.js';
import { setDeco, stow } from './feats/deco.js';
import { sitButton } from './feats/sit.js';
import { cleanText } from './rules/text.js';
import { SKIN, HAIRS, HAIRC, SHIRT, PANTS, PERSON, randomLook, lookShirt } from './rules/look.js';
import { CROPS } from './rules/farm.js';
import { FURN } from './rules/house.js';

// ---- 화면 둘레: 머리 띠 · 알림 · 대화 · 도구 · 창 ------------------------------------
export function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function btn(text, cls, on) { const b = el('button', 'btn' + (cls ? ' ' + cls : ''), text); b.type = 'button'; if (on) b.onclick = on; return b; }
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
// 화면 읽기 프로그램에는 남의 말을 읽어 준다(내 말은 대화창에만)
UI.log = (name, m, where, announce) => {
  const p = el('p'); p.append(el('b', null, name), document.createTextNode(m)); if (where) p.append(el('i', null, where)); addLog(p);
  S.talk.push({ name, m, t: Date.now() }); if (S.talk.length > 12) S.talk.shift();
  if (announce) $('#sayLive').textContent = name + ': ' + m;
};
UI.sys = (m) => { addLog(el('p', 'sys', m)); $('#sayLive').textContent = m; };
// 연결 표지는 부모 화면의 표지 값(status)을 작게 옮긴다
// 낱말은 부모 화면 가운데 판과 같다(한 상태 한 글)
const NET_WORDS = { live: '실시간', slow: '느린 연결', retry: '다시 붙는 중', moved: '다른 창에서 들어왔어요', full: '마을이 꽉 찼어요', off: '꺼짐' };
UI.net = () => {
  const st = bridgeCall(() => String(BRIDGE.status()), '');
  const known = Object.prototype.hasOwnProperty.call(NET_WORDS, st);
  const key = known ? st : NET.connected ? 'live' : 'wait', word = known ? NET_WORDS[st] : NET.connected ? '연결됨' : '연결 중';
  const n = $('#net'); if (n.dataset.st !== key) n.dataset.st = key;
  const t = $('#netTxt'); if (t.textContent !== word) t.textContent = word;
};
UI.people = () => { S.peopleDirty = true; };
function realPeers() { return [...NET.peers.values()].filter((e) => e.p); }
function peopleSig() {
  const r = realPeers().map((e) => e.peer + '|' + nameOf(e) + '|' + e.p.sc + '|' + e.sid + (e.farm ? 1 : 0)).join('#');
  return r + '#' + S.sceneKey + '#' + myName() + '#' + S.sidNum;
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
function renderWho() {
  const L = $('#whoList'); L.textContent = '';
  whoRow(L, lookShirt(S.save.look), myName() + ' · 나', sceneLabelOf(S.sceneKey), btn('내 모습', 'ghost', () => UI.avatar()));
  for (const e of realPeers()) whoRow(L, lookShirt(e.p.lk), nameOf(e), sceneLabelOf(e.p.sc), btn('찾아가기', '', () => goToPeer(e)));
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
  $('#hCoin').textContent = S.save.coins.toLocaleString('ko-KR') + '원';
};
UI.where = () => { const visit = S.owner && S.owner !== S.sid; $('#hWhere').textContent = sceneLabelOf(S.sceneKey) + (visit ? ' · 구경 중' : ''); };
// 사람들 판 열고 닫기
export function toggleSide() {
  const side = $('#side'), open = side.hidden; side.hidden = !open;
  $('#bPeople').classList.toggle('on', open); $('#bPeople').setAttribute('aria-pressed', String(open));
  if (open) { S.peopleSig = ''; S.peopleDirty = true; UI.peopleTick(); renderWho(); }
}

// ---- 창 ---------------------------------------------------------------------
UI.modalOpen = () => $('#modal').classList.contains('on');
UI.open = (title, build) => {
  if (!UI.modalOpen()) S.modalRet = document.activeElement;
  // 터치 · 펜으로 방금 누른 것이 창을 열었을 때만 잠깐 click 을 버린다(마우스 click 은 창에 떨어지지 않는다)
  S.modalT = S.ptrType && S.ptrType !== 'mouse' && performance.now() - (S.ptrT || 0) < 150 ? performance.now() : 0;
  const card = $('#card'); card.textContent = '';
  card.append(btn('닫기', 'ghost x', UI.close), el('h2', null, title)); build(card);
  $('#modal').classList.add('on'); card.setAttribute('aria-label', title); setInert(true);
  // 첫 초점은 닫기 단추 — 입력 칸에 주면 터치 화면에서 자판이 바로 올라온다
  const first = card.querySelector('.x'); if (first) first.focus({ preventScroll: true });
  keys.clear(); S.me.path = null;
};
// 닫으면 연 단추로 초점을 돌려준다(없으면 게임 화면)
// 창이 열린 동안 뒤의 단추들은 누를 수도 Tab 으로 갈 수도 없게
function setInert(on) { for (const q of ['header.top', '.bottom', '#side', '#deco', '#cv']) { const e = $(q); if (e) e.inert = on; } }
UI.close = () => { $('#modal').classList.remove('on'); setInert(false); const r = S.modalRet; S.modalRet = null; (r && r.isConnected && r !== document.body && !r.closest('#modal') ? r : cv).focus({ preventScroll: true }); };
// 창이 열려 있는 동안 Tab 은 창 안에서만 돈다
UI.trapTab = (ev) => {
  const card = $('#card'); const list = [...card.querySelectorAll('button:not([disabled]),input,[tabindex]:not([tabindex="-1"])')].filter((x) => x.offsetParent);
  if (!list.length) return; const first = list[0], last = list[list.length - 1], a = document.activeElement;
  if (!card.contains(a)) { ev.preventDefault(); first.focus(); }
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
  const k = el('div', 'keys');
  [['방향키 · WASD', '걷기'], ['화면 누르기', '그 자리로 걸어가기 · 가까우면 바로 쓰기'], ['Space · E', '앞에 있는 것 쓰기(밭 · 가게 · 게시판 · 우편함 · 출하 상자 · 의자) · 앉아 있으면 일어서기 · 집 꾸미는 동안은 앞 가구 집기'], ['X', '바닥에 앉기 · 일어서기'], ['1 ~ 6', '도구 고르기'], ['Enter', '말하기(말풍선 · 대화창)'], ['R · Del · Esc', '집 꾸미기: 방향 바꾸기 · 창고에 넣기 · 취소']]
    .forEach(([a, b]) => { const kb = el('kbd', null, a); k.append(kb, el('span', null, b)); });
  card.append(el('h3', null, '조작'), k);
  card.append(el('h3', null, '마을'));
  for (const s of ['마을에 들어온 사람끼리 위치 · 말 · 감정 표현이 바로 오가요. 우편함이나 「찾아가기」로 이웃의 농장과 집을 구경할 수 있어요.',
    store.ok ? '말은 어디에도 남지 않아요. 내 농장 · 집 · 돈은 이 브라우저에만 남아요.' : '말은 어디에도 남지 않아요. 이 브라우저에서는 농장 · 집 · 돈도 저장이 안 돼서 화면을 닫으면 처음부터 다시 시작해요.'])
    card.append(el('p', null, s));
  card.append(el('h3', null, '하루'));
  card.append(el('p', null, '하루는 실제 5분이에요(06:00 ~ 02:00). 물 준 날이나 비 온 날 지나면 작물이 한 단계 자라요. 모든 사람이 같은 시계 · 같은 날씨를 봐요.'));
});
UI.init = () => {
  $('#bPeople').onclick = () => toggleSide();
  $('#bMe').onclick = () => UI.avatar();
  // 아이디는 커뮤니티 화면의 아이디 폼이 바꾼다
  $('#bRename').onclick = () => bridgeCall(() => BRIDGE.rename());
  $('#bHelp').onclick = () => UI.help();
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
    if (ev.key !== 'Enter') return; ev.preventDefault(); if (ev.isComposing || ev.keyCode === 229) return; sendSay();
  });
  $('#sayForm').addEventListener('submit', (ev) => { ev.preventDefault(); sendSay(); });
  UI.hotbar(); UI.emotes(); UI.net(); UI.hud();
};
function sendSay() {
  const inp = $('#sayIn'); const m = cleanText(inp.value, SAY_MAX).trim();
  // 너무 빨리 말하면 글을 그대로 둔다(허브가 받지 않는다)
  if (m && !say(m)) return;
  inp.value = ''; inp.blur(); cv.focus();
}
