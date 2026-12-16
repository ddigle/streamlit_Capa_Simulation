// Purpose: 텃밭마을 옷장 — 「내 모습」 창(모습 · 옷 · 모자 · 소품 · 탈 갈래와 더 받는 갈래), 걷는 미리보기(wearView — 가게와 함께 씀), 사서 입는 것의 목록(fillWear), 내 차림 글(S.wearEnc)과 이웃에게 가는 차림 칸(lx)을 맡는다.
import { PAL, LOOK_X } from '../palette.js';
import { ri } from '../base.js';
import { S, UI, addPart } from '../state.js';
import { markDirty } from '../draw.js';
import { addPres, netTick, myName } from '../net.js';
import { el, btn, tabbed, thumb } from '../ui.js';
import { charSprite } from '../art/people.js';
import { ECON } from '../rules/econ.js';
import { SKIN, HAIRS, HAIRC, SHIRT, PANTS, PERSON, LX, WEAR, addOwn, fixWear, hasWear, readLx, setWear, writeLx } from '../rules/look.js';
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

// ---- 내 차림 ------------------------------------------------------------------------
// 보내고 그릴 내 차림 — 저장의 차림에서 안 가진 것 · 모르는 번호를 벗긴 글. 켤 때 · 다른 판을 받은 때 · 「이대로 하기」 · 산 뒤에 다시 짓는다
function wearNow() { if (!S.save) return; S.wearEnc = fixWear(S.save.wear, S.save.own); S.peopleDirty = true; }
// 차림이 모두 가진 것인가 — 아니면 입어 보기만 되고 「이대로 하기」 는 막힌다
const ownsAll = (wear) => readLx(wear).every((n, i) => hasWear(S.save.own, LX[i], n));

// ---- 사서 입는 것 ----------------------------------------------------------------
// 모자 · 소품 · 머리탈 · 전신탈 — 칸마다 입어 보기, buy 가 참이면 안 가진 것에 사기. 문이 닫힌 자리는 이미 가진 것만 남는다. ctx 는 미리보기 물건 그것에 buy · upd() · again() 을 단 것이고,
// slots(자리 이름 열)가 있으면 그 자리의 줄만 선다(옷장의 갈래 — 없으면 넷 모두)
// 칸의 그림 — 사람 칸(24×36)에서 얹은 것이 보이는 자리 [x, y, w, h] 와 그 상자 크기(두 배). 모자 · 소품 · 머리탈은 머리와 목, 전신탈은 온몸
const HEAD_SEE = [[2, 0, 20, 23], 46], RACK_SEE = { hat: HEAD_SEE, item: HEAD_SEE, head: HEAD_SEE, suit: [[0, 0, 24, 36], 72] };
function cut(spr, [x, y, w, h]) { const c = document.createElement('canvas'); c.width = w; c.height = h; c.getContext('2d').drawImage(spr, -x, -y); return c; }
// [자리, 제목, 열렸나, 입는 「내 모습」 갈래 id] — 사면 입지 않고 가진 것에만 드므로 산 알림이 입는 갈래(등록한 이름)를 말한다
const RACKS = [['hat', '모자', () => true, 'hat'], ['item', '소품', () => true, 'item'], ['head', '머리탈', () => true, 'mask'], ['suit', '전신탈', () => !!OPEN.suit, 'mask']];
const boughtText = (n, tab) => { const t = TABS.find((q) => q.id === tab); return n + ' 샀어요' + (t ? ' — 「내 모습」 의 「' + t.n + '」 에서 입어요' : ''); };
export function fillWear(box, ctx) {
  const marks = [], look = S.save.look;
  for (const [slot, name, open, tab] of RACKS) {
    if (ctx.slots && !ctx.slots.includes(slot)) continue;
    const at = LX.indexOf(slot), g = el('div', 'goods');
    WEAR[slot].forEach((w, n) => {
      const own = hasWear(S.save.own, slot, n), cost = ECON.wear[w.id]; if (!n || !(own || open())) return;
      const on = () => readLx(ctx.wear)[at] === n, put = btn('', '', () => { ctx.wear = setWear(ctx.wear, slot, on() ? 0 : n); ctx.paint(); marks.forEach((m) => m()); });
      marks.push(() => { put.textContent = on() ? '벗기' : '입어 보기'; put.classList.toggle('on', on()); put.setAttribute('aria-pressed', String(on())); });
      const got = twice(['사기', '한 번 더 누르기'], '', () => { if (!buy(cost, () => { S.save.own = addOwn(S.save.own, w.id); })) return; wearNow(); UI.toast(boughtText(w.n, tab)); ctx.upd(); ctx.again(); });
      got.disabled = S.save.coins < cost;
      const [box2, size] = RACK_SEE[slot];
      g.append(card(cut(charSprite(look, 0, 0, 0, setWear('', slot, n)), box2), size, w.n, [own ? '가진 것' : cost.toLocaleString('ko-KR') + '원'], ctx.buy && !own ? [put, got] : [put]));
    });
    if (g.childNodes.length) box.append(el('h3', null, name), g);
  }
  marks.forEach((m) => m());
}
// 옷장의 갈래가 부르는 꼴 — 사기 단추 없이 그 자리의 줄만. 미리보기 물건은 그대로 넘겨 고른 것이 미리보기에 바로 선다
const rack = (slots) => (box, ctx) => fillWear(box, { slots, buy: false, upd() {}, again: ctx.again,
  get look() { return ctx.look; }, get dir() { return ctx.dir; }, get wear() { return ctx.wear; }, set wear(v) { ctx.wear = v; }, paint: () => ctx.paint() });

// ---- 공짜로 고르는 것 -----------------------------------------------------------------
// 한 줄은 { name, opts: [{ n 이름, c 바탕색, see(ctx) 작은 그림 }], at(ctx) 고른 줄, put(ctx, i) }. 다섯 자리 모습(lk)과 차림(lx)의 공짜 자리를 한 줄에서 고른다.
// 머리 모양 · 머리 색은 옛 줄(lk) 뒤에 새 줄(lx)이 이어 선다 — 새 줄을 고르면 lx 의 그 자리를 적고 lk 에는 차림을 모르는 앞 판 이웃이 볼 가장 가까운 옛 줄을 적는다
// (단발 · 양 갈래 → 긴 머리, 곱슬 → 짧은 머리 / 은색 → 금빛, 분홍 → 붉은 갈색, 하늘 · 보라 → 남색). 옛 줄을 고르면 lx 의 그 자리를 비운다(lx 가 lk 보다 앞서 그려진다)
const NEAR_HAIR = [0, 1, 1, 0], NEAR_HAIRC = [0, 3, 5, 4, 4];
// 줄 0(다섯 자리 모습 그대로)의 이름 — 표의 「그대로」 대신 무엇인지 말한다
const BASE_N = { eye: '기본 눈', top: '기본 윗옷', bottom: '바지', shoes: '갈색' };
const wearAt = (ctx, slot) => readLx(ctx.wear)[LX.indexOf(slot)];
// 작은 그림이 보일 자리(사람 칸 24×36 에서 [x, y, w, h])와 배율 — 얼굴 · 머리 · 몸
const CROP = { face: [[6, 8, 13, 13], 3], head: [[2, 3, 20, 18], 2], body: [[3, 15, 18, 21], 2] };
// 고르는 줄의 작은 그림은 덮는 것(모자 · 소품 · 탈)을 벗긴 지금 모습에 그 줄만 바꿔 입힌 것이다
const COVER = ['hat', 'item', 'head', 'suit'].map((slot) => LX.indexOf(slot));
const bare = (wear) => writeLx(readLx(wear).map((n, i) => (COVER.includes(i) ? 0 : n)));
function seeOf(ctx, kind, change) {
  const [look, wear] = change(ctx.look.slice(), bare(ctx.wear)), [at, k] = CROP[kind];
  const t = thumb(cut(charSprite(look.join(''), 0, 0, 0, wear), at), Math.max(at[2], at[3]) * k); t.className = 'wd-see'; return t;
}
const slotRow = (name, slot, kind) => ({
  name, opts: WEAR[slot].map((w, n) => ({ n: n ? w.n : BASE_N[slot], c: slot === 'shoes' ? (LOOK_X.shoes[n] || [PAL.brown02])[0] : null,
    see: kind ? (ctx) => seeOf(ctx, kind, (lk, lx) => [lk, setWear(lx, slot, n)]) : null })),
  at: (ctx) => wearAt(ctx, slot), put: (ctx, n) => { ctx.wear = setWear(ctx.wear, slot, n); },
});
const lookRow = (name, at, colors) => ({ name, opts: colors.map((c, i) => ({ c, n: name + ' ' + (i + 1) })), at: (ctx) => ctx.look[at], put: (ctx, i) => { ctx.look[at] = i; } });
// 옛 줄 old(lk 의 at 자리) 뒤에 새 줄(lx 의 slot 자리 줄 1 부터)이 잇는 한 줄. optOf(옛 것이면 글 · 새 것이면 표의 줄, 줄 번호, 그 줄을 입히는 함수) → 칸
function bothRow(name, at, slot, old, near, optOf) {
  const k = old.length, lkOf = (i) => (i < k ? i : near[i - k + 1]), lxOf = (i) => (i < k ? 0 : i - k + 1);
  return { name, opts: [...old, ...WEAR[slot].slice(1)].map((o, i) => optOf(o, i, (lk, lx) => { lk[at] = lkOf(i); return [lk, setWear(lx, slot, lxOf(i))]; })),
    at: (ctx) => { const n = wearAt(ctx, slot); return n ? k - 1 + n : ctx.look[at]; },
    put: (ctx, i) => { ctx.look[at] = lkOf(i); ctx.wear = setWear(ctx.wear, slot, lxOf(i)); } };
}
const ROWS = {
  skin: lookRow('피부', 0, SKIN),
  eye: slotRow('눈', 'eye', 'face'),
  hair: bothRow('머리 모양', 1, 'hair', HAIRS, NEAR_HAIR, (o, i, change) => ({ n: typeof o === 'string' ? o : o.n, see: (ctx) => seeOf(ctx, 'head', change) })),
  hairc: bothRow('머리 색', 2, 'hairc', HAIRC, NEAR_HAIRC, (o, i) => (typeof o === 'string' ? { c: o, n: '머리 색 ' + (i + 1) } : { c: LOOK_X.hair[i - HAIRC.length + 1], n: o.n })),
  shirt: lookRow('윗옷', 3, SHIRT),
  top: slotRow('윗옷 꼴', 'top', 'body'),
  pants: lookRow('아랫도리', 4, PANTS),
  bottom: slotRow('아랫도리 꼴', 'bottom', 'body'),
  shoes: slotRow('신발', 'shoes', null),
};
// 줄들을 box 에 단다. 하나를 고르면 미리보기와 모든 줄의 눌림 · 작은 그림이 함께 바뀐다(단추는 그대로라 초점이 남는다)
function fillRows(box, ctx, keys) {
  const marks = [];
  for (const key of keys) {
    const row = ROWS[key], pick = el('div', 'pick'); box.append(el('h3', null, row.name), pick);
    const bs = row.opts.map((o, i) => {
      const b = el('button', '', o.see || o.c ? null : o.n[0]); b.type = 'button'; b.title = o.n; b.setAttribute('aria-label', o.n); b.style.background = o.c || PAL.slot;
      b.onclick = () => { row.put(ctx, i); ctx.paint(); marks.forEach((m) => m()); }; pick.append(b); return b;
    });
    marks.push(() => bs.forEach((b, i) => {
      const on = row.at(ctx) === i, see = row.opts[i].see; b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on));
      if (see) { b.textContent = ''; b.append(see(ctx)); }
    }));
  }
  marks.forEach((m) => m());
}

// ---- 「내 모습」 창 -----------------------------------------------------------------
function fillLook(box, ctx) {
  const id = el('p', 'field'); id.append(el('span', null, '아이디 '), el('b', null, myName())); box.append(id);
  fillRows(box, ctx, ['skin', 'eye', 'hair', 'hairc']);
}
const FREE = Object.keys(ROWS);
const DIRS = [0, 3, 1, 2];
// tab 은 처음 펼 갈래의 id. 갈래가 둘부터면 미리보기가 창에 붙박인다(.wd-av) — 갈래 안의 그림 칸이 미리보기의 꼴(.av canvas)을 물려받지 않게 이름을 가른다
UI.avatar = (tab) => UI.open('내 모습', (win) => {
  const list = TABS.filter((t) => t.open()), wrap = el('div', list.length > 1 ? 'wd-av' : 'av'), right = el('div');
  const ctx = Object.assign(wearView(wrap), { done() {
    // 안 산 것을 입어 보는 중이면 저장하지 않는다. 바꾼 자리만 저장의 차림에 적는다 — 열째 뒤 글자와 이 판이 모르는 번호는 손대지 않은 자리에 남는다
    if (!ownsAll(ctx.wear)) { UI.toast('안 산 것은 입어 보기만 돼요 — 가게에서 살 수 있어요'); return; }
    const was = readLx(start), now = readLx(ctx.wear); let wear = typeof S.save.wear === 'string' ? S.save.wear : '';
    LX.forEach((slot, i) => { if (now[i] !== was[i]) wear = setWear(wear, slot, now[i]); });
    S.save.look = ctx.look.join(''); S.save.wear = wear; wearNow(); markDirty(); netTick(); UI.close(); UI.toast('모습을 바꿨어요');
  }, again: () => again() });
  const start = ctx.wear, draw = ctx.paint, save = btn('이대로 하기', 'on', () => ctx.done());
  // 그릴 때마다 「이대로 하기」 가 막혔는지도 적는다(눌러도 까닭만 알린다)
  ctx.paint = () => { draw(); const off = !ownsAll(ctx.wear); save.classList.toggle('wd-off', off); save.setAttribute('aria-disabled', String(off)); };
  wrap.append(right); win.append(wrap); const again = tabbed(right, 'wd', list, tab, (t, box) => t.fill(box, ctx));
  const row = el('div', 'row wd-act');
  row.append(btn('돌려 보기', 'ghost', () => { ctx.dir = DIRS[(DIRS.indexOf(ctx.dir) + 1) % 4]; ctx.paint(); }),
    btn('아무렇게나', 'ghost', () => { for (const key of FREE) ROWS[key].put(ctx, ri(ROWS[key].opts.length)); again(); ctx.paint(); }), save);
  win.append(row); ctx.paint();
});

export function wardrobeInit() {
  addTab({ id: 'look', n: '모습', open: () => true, fill: fillLook });
  addTab({ id: 'cloth', n: '옷', open: () => true, fill: (box, ctx) => fillRows(box, ctx, ['shirt', 'top', 'pants', 'bottom', 'shoes']) });
  addTab({ id: 'hat', n: '모자', open: () => true, fill: rack(['hat']) });
  addTab({ id: 'item', n: '소품', open: () => true, fill: rack(['item']) });
  addTab({ id: 'mask', n: '탈', open: () => true, fill: rack(['head', 'suit']) });
  // 차림 칸 — 받는 쪽은 꼴만 본다(16자 넘는 글 · 표 밖 번호는 그 자리만 0, 모두 0 이면 없는 칸). 산 것인지는 볼 길이 없다
  addPres('lx', { put: () => S.wearEnc, take: (v) => (typeof v === 'string' ? writeLx(readLx(v)) || null : null) });
  addPart({ at: '*', taken: wearNow });
  wearNow();
}
