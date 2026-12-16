// Purpose: 텃밭마을 옷장 — 「내 모습」 창과 그 갈래를 받는 자리, 걷는 미리보기(wearView — 가게와 함께 씀), 사서 입는 것의 목록(fillWear)을 맡는다.
import { PAL } from '../palette.js';
import { S, UI } from '../state.js';
import { markDirty } from '../draw.js';
import { netTick, myName } from '../net.js';
import { el, btn, tabbed } from '../ui.js';
import { charSprite } from '../art/people.js';
import { ECON } from '../rules/econ.js';
import { SKIN, HAIRS, HAIRC, SHIRT, PANTS, PERSON, LX, WEAR, addOwn, fixWear, hasWear, randomLook, readLx, setWear } from '../rules/look.js';
import { OPEN } from '../rules/open.js';
import { buy, card, twice } from './shop.js';

// 등록은 시작 함수에서 한 번씩 — 줄의 차례는 등록한 차례다
const TABS = [], EXTRA = [];
// 「내 모습」 갈래 { id, n, open(), fill(box, ctx) } — 하나뿐이면 갈래 줄이 안 선다. ctx 는 미리보기(wearView 가 낸 물건) 그것에 done()(저장하고 닫기) · again()(이 갈래를 다시 채움)을 단 것이다
export function addTab(tab) { TABS.push(tab); }
// 미리보기에 함께 그릴 것 — draw(px, view, n). n 은 미리보기가 움직인 횟수(180ms 마다 하나)
export function addPreview(draw) { EXTRA.push(draw); }

// ---- 미리보기 -------------------------------------------------------------------
// box 에 걷는 내 모습을 달고 { look 다섯 번호 열, wear 차림 글, dir 보는 쪽, paint() } 를 돌려준다. 고르는 쪽은 이 물건의 값을 바로 고치고 paint() 를 부른다 — 펼쳐서 베낀
// 사본({ ...view })을 고치면 그림이 안 바뀐다. 움직이는 타이머는 창이 몇이든 하나이고, 제 캔버스가 문서에서 빠지거나 창이 닫히면 스스로 멎는다
let beat = 0;
export function wearView(box) {
  const pv = document.createElement('canvas'); pv.width = 30; pv.height = 45; const px = pv.getContext('2d'); px.imageSmoothingEnabled = false; let fr = 0, n = 0;
  if (!box.classList.contains('av')) pv.className = 'wd-view';
  const view = { look: S.save.look.split('').map(Number), wear: fixWear(S.save.wear, S.save.own), dir: 0, paint() {
    px.clearRect(0, 0, 30, 45); px.fillStyle = PAL.blackA13; px.beginPath(); px.ellipse(15, 37, 6, 2, 0, 0, Math.PI * 2); px.fill();
    px.drawImage(charSprite(view.look.join(''), view.dir, fr, 0, view.wear), 15 - PERSON.ox, 36 - PERSON.oy); for (const draw of EXTRA) draw(px, view, n);
  } };
  box.append(pv); view.paint(); clearInterval(beat);
  beat = setInterval(() => { if (!UI.modalOpen() || !pv.isConnected) { clearInterval(beat); return; } fr = [1, 0, 2, 0][n++ % 4]; view.paint(); }, 180);
  return view;
}

// ---- 사서 입는 것 ----------------------------------------------------------------
// 모자 · 소품 · 머리탈 · 전신탈 — 칸마다 입어 보기, buy 가 참이면 안 가진 것에 사기. 문이 닫힌 자리는 이미 가진 것만 남는다. ctx 는 미리보기 물건 그것에 buy · upd() · again() 을 단 것
const RACKS = [['hat', '모자', () => true], ['item', '소품', () => true], ['head', '머리탈', () => true], ['suit', '전신탈', () => !!OPEN.suit]];
export function fillWear(box, ctx) {
  const marks = [], look = S.save.look;
  for (const [slot, name, open] of RACKS) {
    const at = LX.indexOf(slot), g = el('div', 'goods');
    WEAR[slot].forEach((w, n) => {
      const own = hasWear(S.save.own, slot, n), cost = ECON.wear[w.id]; if (!n || !(own || open())) return;
      const on = () => readLx(ctx.wear)[at] === n, put = btn('', '', () => { ctx.wear = setWear(ctx.wear, slot, on() ? 0 : n); ctx.paint(); marks.forEach((m) => m()); });
      marks.push(() => { put.textContent = on() ? '벗기' : '입어 보기'; put.classList.toggle('on', on()); put.setAttribute('aria-pressed', String(on())); });
      const got = twice(['사기', '한 번 더 누르기'], '', () => { if (!buy(cost, () => { S.save.own = addOwn(S.save.own, w.id); })) return; UI.toast(w.n + ' 샀어요'); ctx.upd(); ctx.again(); });
      got.disabled = S.save.coins < cost;
      g.append(card(charSprite(look, 0, 0, 0, setWear('', slot, n)), 40, w.n, [own ? '가진 것' : cost.toLocaleString('ko-KR') + '원'], ctx.buy && !own ? [put, got] : [put]));
    });
    if (g.childNodes.length) box.append(el('h3', null, name), g);
  }
  marks.forEach((m) => m());
}

// ---- 「내 모습」 창 -----------------------------------------------------------------
// 모습 — 아이디 줄과 다섯 자리 고르기
function fillLook(box, ctx) {
  const id = el('p', 'field'); id.append(el('span', null, '아이디 '), el('b', null, myName())); box.append(id);
  const rows = [['피부', SKIN.map((c) => ({ c }))], ['머리 모양', HAIRS.map((n) => ({ n }))], ['머리 색', HAIRC.map((c) => ({ c }))], ['윗옷', SHIRT.map((c) => ({ c }))], ['바지', PANTS.map((c) => ({ c }))]];
  rows.forEach(([name, opts], at) => {
    const pick = el('div', 'pick'); box.append(el('h3', null, name), pick);
    const paint = () => { pick.textContent = ''; opts.forEach((o, i) => { const b = el('button', ctx.look[at] === i ? 'on' : '', o.n ? o.n[0] : ''); b.type = 'button'; b.title = o.n || name + ' ' + (i + 1); b.setAttribute('aria-label', b.title); b.setAttribute('aria-pressed', String(ctx.look[at] === i)); b.style.background = o.c || PAL.slot; b.onclick = () => { ctx.look[at] = i; paint(); ctx.paint(); }; pick.append(b); }); };
    paint();
  });
}
const DIRS = [0, 3, 1, 2];
// tab 은 처음 펼 갈래의 id. 갈래가 둘부터면 미리보기가 창에 붙박인다(.wd-av) — 갈래 안의 그림 칸이 미리보기의 꼴(.av canvas)을 물려받지 않게 이름을 가른다
UI.avatar = (tab) => UI.open('내 모습', (win) => {
  const list = TABS.filter((t) => t.open()), wrap = el('div', list.length > 1 ? 'wd-av' : 'av'), right = el('div');
  const ctx = Object.assign(wearView(wrap), { done() { S.save.look = ctx.look.join(''); markDirty(); S.peopleDirty = true; netTick(); UI.close(); UI.toast('모습을 바꿨어요'); }, again: () => again() });
  wrap.append(right); win.append(wrap); const again = tabbed(right, 'wd', list, tab, (t, box) => t.fill(box, ctx));
  const row = el('div', 'row'); row.style.marginTop = '14px';
  row.append(btn('돌려 보기', 'ghost', () => { ctx.dir = DIRS[(DIRS.indexOf(ctx.dir) + 1) % 4]; ctx.paint(); }),
    btn('아무렇게나', 'ghost', () => { randomLook().split('').forEach((v, i) => (ctx.look[i] = +v)); again(); ctx.paint(); }),
    btn('이대로 하기', 'on', () => ctx.done()));
  win.append(row);
});

export function wardrobeInit() { addTab({ id: 'look', n: '모습', open: () => true, fill: fillLook }); }
