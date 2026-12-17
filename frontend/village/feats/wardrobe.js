// Purpose: 텃밭마을 옷장 — 「내 모습」 창(모습 · 옷 · 모자 · 소품 · 탈 · 반려 갈래와 더 받는 갈래), 걷는 미리보기(wearView — 가게와 함께 씀), 사서 입는 것의 목록(fillWear — 사람 차림과 강아지 · 고양이 옷), 내 차림 글(S.wearEnc)과 이웃에게 가는 차림 칸(lx), 강아지 · 고양이 데려오기 · 이름 · 생김새 · 옷 · 숨기기와 밥 · 다 자라게 단추를 맡는다.
import { PAL, LOOK_X, PET } from '../palette.js';
import { B64, ri, today } from '../base.js';
import { S, UI, addPart } from '../state.js';
import { markDirty, markQuiet } from '../draw.js';
import { addPres, netTick, myName } from '../net.js';
import { el, btn, tabbed, thumb } from '../ui.js';
import { charSprite } from '../art/people.js';
import { PET_CELL, petArt, petShade } from '../art/pets.js';
import { ECON } from '../rules/econ.js';
import { SKIN, HAIRS, HAIRC, SHIRT, PANTS, PERSON, LX, WEAR, addOwn, fixWear, hasWear, readLx, setWear, writeLx } from '../rules/look.js';
import { OPEN } from '../rules/open.js';
import { PET_GROW, PET_NAME_MAX, PLOOK, PWEAR, RESERVED, bringPet, growPet, isBaby, newPet, petName, petOf, weekOf } from '../rules/pet.js';
import { buy, card, twice } from './shop.js';
import { canFeed, feedNow, growNow, petChanged } from './pet.js';

// 등록은 시작 함수에서 한 번씩 — 줄의 차례는 등록한 차례다
const TABS = [], EXTRA = [];
// 「내 모습」 갈래 { id, n, open(), fill(box, ctx) } — 하나뿐이면 갈래 줄이 안 선다. ctx 는 미리보기(wearView 가 낸 물건) 그것에 done()(저장하고 닫기) · again()(이 갈래를 다시 채움)을 단 것이다
export function addTab(tab) { TABS.push(tab); }
// 미리보기에 함께 그릴 것 — draw(px, view, n). n 은 미리보기가 움직인 횟수(180ms 마다 하나)
export function addPreview(draw) { EXTRA.push(draw); }

// ---- 미리보기 -------------------------------------------------------------------
// box 에 걷는 내 모습을 달고 { look 다섯 번호 열, wear 차림 글, dir 보는 쪽, pet 그릴 동물, paint() } 를 돌려준다. 고르는 쪽은 이 물건의 값을 바로 고치고 paint() 를 부른다 — 펼쳐서 베낀
// 사본({ ...view })을 고치면 그림이 안 바뀐다. pet 에 동물({ kind, baby, f, w } — rules/pet.js 의 decPet 꼴)을 두면 사람 대신 그 동물이 제자리걸음한다(반려 갈래).
// 움직이는 타이머는 창이 몇이든 하나이고, 제 캔버스가 문서에서 빠지거나 창이 닫히면 스스로 멎는다
let beat = 0;
export function wearView(box) {
  const pv = document.createElement('canvas'); pv.width = 30; pv.height = 45; const px = pv.getContext('2d'); px.imageSmoothingEnabled = false; let fr = 0, n = 0;
  if (!box.classList.contains('av')) pv.className = 'wd-view';
  const view = { look: S.save.look.split('').map(Number), wear: fixWear(S.save.wear, S.save.own), dir: 0, pet: null, paint() {
    const pet = view.pet, rx = pet ? petShade(pet, 'stand')[0] : 6;
    px.clearRect(0, 0, 30, 45); px.fillStyle = PAL.blackA13; px.beginPath(); px.ellipse(15, 37, rx, 2, 0, 0, Math.PI * 2); px.fill();
    if (pet) px.drawImage(petArt(pet, view.dir, fr, 'stand'), 15 - PET_CELL.ox, 38 - PET_CELL.oy);
    else px.drawImage(charSprite(view.look.join(''), view.dir, fr, 0, view.wear), 15 - PERSON.ox, 36 - PERSON.oy);
    for (const draw of EXTRA) draw(px, view, n);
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
// 입어 본 자리를 덮는 것을 입고 있으면 그 이름(덮는 차례 — 전신탈 > 머리탈 > 모자 · 소품) — 미리보기에 안 보이니 입어 볼 때 알린다
const coverOf = (wear, slot) => { const w = readLx(wear); return slot !== 'suit' && w[LX.indexOf('suit')] ? '전신탈' : (slot === 'hat' || slot === 'item') && w[LX.indexOf('head')] ? '머리탈' : null; };
export function fillWear(box, ctx) {
  const marks = [], look = S.save.look;
  for (const [slot, name, open, tab] of RACKS) {
    if (ctx.slots && !ctx.slots.includes(slot)) continue;
    const at = LX.indexOf(slot), g = el('div', 'goods');
    WEAR[slot].forEach((w, n) => {
      const own = hasWear(S.save.own, slot, n), cost = ECON.wear[w.id]; if (!n || !(own || open())) return;
      const on = () => readLx(ctx.wear)[at] === n, put = btn('', '', () => {
        ctx.wear = setWear(ctx.wear, slot, on() ? 0 : n); ctx.pet = null; ctx.paint(); marks.forEach((m) => m());
        const hid = on() && coverOf(ctx.wear, slot); if (hid) UI.toast(hid + '을 벗으면 보여요');
      });
      marks.push(() => { put.textContent = on() ? '벗기' : '입어 보기'; put.classList.toggle('on', on()); put.setAttribute('aria-pressed', String(on())); });
      const got = twice(['사기', '한 번 더 누르기'], '', () => { if (!buy(cost, () => { S.save.own = addOwn(S.save.own, w.id); })) return; wearNow(); UI.toast(boughtText(w.n, tab)); ctx.upd(); ctx.again(); });
      got.disabled = S.save.coins < cost;
      const [box2, size] = RACK_SEE[slot];
      g.append(card(cut(charSprite(look, 0, 0, 0, setWear('', slot, n)), box2), size, w.n, [own ? '가진 것' : cost.toLocaleString('ko-KR') + '원'], ctx.buy && !own ? [put, got] : [put]));
    });
    if (g.childNodes.length) box.append(el('h3', null, name), g);
  }
  // 강아지 · 고양이 옷 — 데려온 동물이 있을 때만(지금 데리고 있는 종류에 입혀 본다). 입어 보는 옷은 미리보기 물건마다 따로 쥐어 산 뒤 다시 채워도 그대로다. 사도 입히지는 않는다
  const pet = S.save.pet, one = petOf(pet);
  if (one && !ctx.slots) {
    const base = { kind: pet.k, baby: OPEN.grow && isBaby(one) ? 1 : 0, f: one.f };
    if (!TRY.has(ctx)) TRY.set(ctx, one.w);
    petRacks(box, ctx, marks, { base, get: () => TRY.get(ctx), head: (j) => '반려 · ' + rackName(j, base.baby),
      set(w) { TRY.set(ctx, w); ctx.pet = { ...base, baby: letter(w, CLOTH) ? 0 : base.baby, w }; ctx.paint(); } });
  }
  marks.forEach((m) => m());
}
// 강아지 · 고양이 옷 — 자리(0 모자 · 1 목 · 2 옷)마다 그 자리의 줄. 줄 안 차례(1 부터)가 저장 · pt 의 글자다. 산 옷은 두 종류가 함께 쓴다
const PRACK = [0, 1, 2].map((s) => PWEAR.filter((w) => w.slot === s)), PSLOT = ['모자', '목', '옷'], CLOTH = 2;
// 옷 자리 이름 — 새끼(자라기 문이 열린 때)에게 옷은 고른 채로 두었다가 다 자라면 보인다
const rackName = (j, baby) => (j === CLOTH && baby ? '옷 · 다 자라면 입어요' : PSLOT[j]);
// 입은 옷 글자가 모두 가진 것인가 — 이 판이 모르는 번호(뒤 판이 입힌 것)는 따지지 않는다
const petOwns = (w) => PRACK.every((list, j) => { const it = list[letter(w, j) - 1]; return !it || S.save.own.includes(it.id); });
// 가게 「꾸밈」 에서 입어 보는 강아지 · 고양이 옷 — 미리보기 물건 → 옷 글자
const TRY = new WeakMap();
// 옷 칸의 작은 그림 — 동물 칸(26×25)에서 두 종류 × 귀 넷 × 꼬리 넷 × 그 자리 옷 넷을 모두 입혀 그림이 닿는 상자(돌려서 잼)와 그림 상자 크기. 새끼는 세 배로 서게 상자를 키운다
const PET_SEE = [[[3, 1, 23, 23], 54], [[4, 4, 18, 20], 60]];
// 옷 줄 셋을 box 에 단다 — 칸마다 입어 보기, ctx.buy 가 참이면 안 가진 것에 사기(두 번 눌러). 문(pwear)이 닫히면 이미 가진 것만 남는다.
// pet = { base 그릴 동물({ kind, baby, f }), get() 입어 보는 옷 글자, set(w) 입어 본 뒤(미리보기를 고친다), head(j) 묶음 이름 }. 작은 그림은 그 옷 하나만 입힌 그 동물이고, 옷은 다 자란 몸에
function petRacks(box, ctx, marks, pet) {
  PRACK.forEach((list, j) => {
    const g = el('div', 'goods');
    list.forEach((w, i) => {
      const n = i + 1, own = S.save.own.includes(w.id), cost = ECON.petWear[w.id]; if (!(own || OPEN.pwear)) return;
      const on = () => letter(pet.get(), j) === n, put = btn('', '', () => { pet.set(putLetter(pet.get(), j, on() ? 0 : n)); marks.forEach((m) => m()); });
      marks.push(() => { put.textContent = on() ? '벗기' : '입어 보기'; put.classList.toggle('on', on()); put.setAttribute('aria-pressed', String(on())); });
      const got = twice(['사기', '한 번 더 누르기'], '', () => { if (!buy(cost, () => { S.save.own = addOwn(S.save.own, w.id); })) return; UI.toast(boughtText(w.n, 'pet')); ctx.upd(); ctx.again(); });
      got.disabled = S.save.coins < cost;
      const baby = j === CLOTH ? 0 : pet.base.baby, [at, size] = PET_SEE[baby];
      g.append(card(cut(petArt({ ...pet.base, baby, w: putLetter('', j, n) }, 0, 0, 'stand'), at), size, w.n, [own ? '가진 것' : cost.toLocaleString('ko-KR') + '원'], ctx.buy && !own ? [put, got] : [put]));
    });
    if (g.childNodes.length) box.append(el('h3', null, pet.head(j)), g);
  });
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

// ---- 반려 갈래 -------------------------------------------------------------------
// 데려오기 · 개 ↔ 고양이 · 데리고 다니기 · 숨기기와 밥 · 다 자라게는 누른 자리에서 바로 적는다 — 밥과 다 자라게가 저장에서 지금 데리고 있는 동물에 하므로,
// 보이는 종류가 저장과 어긋나지 않게. 이름 · 생김새 · 옷은 창 안에서 고르고 「이대로 하기」 가 바꾼 글자만 적는다(뒤 판이 덧붙인 글자는 그대로). 안 산 옷은 입어 보기만 된다
const KIND_N = ['강아지', '고양이'], PET_NAMES = ['콩이', '보리', '호두', '감자', '두부', '구름'];
const LOOKS = Object.keys(PLOOK);
const letter = (f, i) => Math.max(0, B64.indexOf(f[i] || 'A'));
const putLetter = (f, i, v) => f.padEnd(i, 'A').slice(0, i) + B64[v] + f.slice(i + 1);
// 고르는 줄 — [자리, 줄 이름, 단추 이름, 작은 그림]. 털 · 무늬 색은 색 칸이고, 나머지는 그 칸만 바꾼 모습(입은 것 없이)을 [보는 쪽, 다 자란 몸에서 자를 자리, 새끼에서 자를 자리, 배율]
// 로 잘라 키운다(동물 칸 26×25 의 [x, y, w, h] — 바뀌는 점이 다 들고 44 칸 안에 42 까지). 무늬는 온몸 · 귀는 머리 · 꼬리는 옆모습 뒤쪽 · 눈은 얼굴.
// 얼굴은 그림이 아직 하나라 줄을 두지 않고(저장의 글자는 그대로), 무늬 색은 무늬가 있을 때만 선다. 눈 모양은 하나뿐이라 고르는 줄은 눈 색이다
const PET_ROWS = [
  ['fur', '털 색', (n) => '털 ' + n, null],
  ['pat', '무늬', (n) => n, [0, [5, 3, 20, 21], [5, 5, 16, 19], 2]],
  ['patc', '무늬 색', (n) => '무늬 ' + n, null],
  ['ear', '귀', (n) => n, [0, [3, 1, 20, 17], [4, 4, 18, 15], 2]],
  ['tail', '꼬리', (n) => n, [2, [6, 2, 20, 21], [5, 5, 17, 19], 2]],
  ['eye', '눈', (n) => n, [0, [6, 6, 14, 10], [6, 9, 14, 10], 3]],
];
// 창 하나의 초안 — sel 보이는 종류, a 종류마다 { n 이름, f 생김새 글자, w 옷 글자, n0 · f0 · w0 연 때 값 }(저장에 있는 종류만), name 아직 없는 종류에 적어 둔 이름
const PETD = new WeakMap();
function petDraft(ctx) {
  const pet = S.save.pet; let d = PETD.get(ctx);
  if (!d) PETD.set(ctx, (d = { sel: petOf(pet) ? pet.k : 0, a: [null, null], name: [0, 1].map(() => PET_NAMES[ri(PET_NAMES.length)]) }));
  for (const k of [0, 1]) { const one = pet && pet.a[k]; if (one && !d.a[k]) d.a[k] = { n: one.n, f: one.f, w: one.w, n0: one.n, f0: one.f, w0: one.w }; }
  return d;
}
// 종류 k 의 그릴 모습 — 아직 안 데려온 종류는 처음 오는 새끼. 자라기 문이 닫히면 새끼도 다 자란 모습(feats/pet.js 가 보내는 글과 같다)
function petLookOf(d, k, f) {
  const one = S.save.pet && S.save.pet.a[k], q = d.a[k];
  return { kind: k, baby: OPEN.grow && (!one || isBaby(one)) ? 1 : 0, f: f ?? (q ? q.f : ''), w: q ? q.w : '' };
}
// 이름이 안 되는 까닭(되면 빈 글) — 규칙은 rules/pet.js 의 petName 그대로
function nameWhy(s) {
  const n = String(s ?? '').normalize('NFC').trim();
  if (!n) return '이름을 적어 주세요';
  if (RESERVED.some((w) => n.toLowerCase().includes(w))) return '쓸 수 없는 낱말이 들어 있어요';
  if (n.length > PET_NAME_MAX) return '이름은 ' + PET_NAME_MAX + '자까지예요';
  return petName(n) ? '' : '한글 · 영문 · 숫자 · _ · - 만 써요';
}
// 바로 적는 것 — 저장의 동물을 고치고(사람이 한 일) 보내는 글을 다시 지어 바로 보낸다
function petPut(change) { change(S.save.pet); markDirty(); petChanged(); netTick(); }
function petBring(ctx, k, name) {
  const why = nameWhy(name); if (why) { UI.toast(why); return; }
  if (!OPEN.pet) return;
  const pet = S.save.pet || (S.save.pet = newPet()); if (!bringPet(pet, k, name, today())) return;
  if (!OPEN.grow) pet.a[k].g = 1;
  petDraft(ctx).sel = k; markDirty(); petChanged(); netTick(); UI.toast(pet.a[k].n + ' · 데려왔어요'); ctx.again();
}
// 이름 칸 — 이름 글과 입력(적을 때마다 put)
function nameField(value, put) {
  const f = el('label', 'field'), inp = el('input'); inp.type = 'text'; inp.value = value; inp.maxLength = PET_NAME_MAX; inp.autocomplete = 'off'; inp.spellcheck = false;
  inp.oninput = () => put(inp.value); f.append(el('span', null, '이름'), inp); return [f, inp];
}
function petSee(d, key, i, [dir, grown, young, k]) {
  const look = petLookOf(d, d.sel), at = look.baby ? young : grown; look.w = ''; look.f = putLetter(look.f, LOOKS.indexOf(key), i);
  const t = thumb(cut(petArt(look, dir, 0, 'stand'), at), Math.max(at[2], at[3]) * k); t.className = 'wd-see'; return t;
}
// 생김새 줄 — 하나를 고르면 미리보기와 모든 줄의 눌림 · 작은 그림이 함께 바뀐다. 무늬를 민무늬로 · 민무늬에서 바꾸면 무늬 색 줄이 서거나 걷혀 갈래를 다시 채운다
function fillPetRows(box, ctx, d) {
  const q = d.a[d.sel], marks = [], get = (key) => letter(q.f, LOOKS.indexOf(key));
  for (const [key, name, title, see] of PET_ROWS) {
    if (key === 'patc' && !get('pat')) continue;
    const pick = el('div', 'pick'); box.append(el('h3', null, name), pick);
    const bs = PLOOK[key].map((n, i) => {
      const b = el('button'); b.type = 'button'; b.title = title(n); b.setAttribute('aria-label', title(n)); b.style.background = see ? PAL.slot : PET.fur[i][2];
      b.onclick = () => {
        const plain = !get('pat'); q.f = putLetter(q.f, LOOKS.indexOf(key), i); ctx.pet = petLookOf(d, d.sel); ctx.paint();
        if (key === 'pat' && plain !== !i) ctx.again(); else marks.forEach((m) => m());
      };
      pick.append(b); return b;
    });
    marks.push(() => bs.forEach((b, i) => {
      const on = get(key) === i; b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on));
      if (see) { b.textContent = ''; b.append(petSee(d, key, i, see)); }
    }));
  }
  marks.forEach((m) => m());
}
function fillPet(box, ctx) {
  const pet = S.save.pet, d = petDraft(ctx), now = today();
  // 숨겨 둔 동안 때가 지난 새끼는 갈래를 여는 자리에서 자란다 — 사람이 손댄 것이 아니라 조용히 적는다
  const cur = petOf(pet); if (cur && OPEN.grow && growPet(cur, now)) { markQuiet(); petChanged(); }
  const has = (k) => !!(pet && pet.a[k]), kinds = [0, 1].filter((k) => has(k) || OPEN.pet);
  if (!kinds.includes(d.sel)) d.sel = kinds[0];
  // 종류 — 데려온 종류를 누르면 바로 바꾸고, 아직 없는 종류는 이름을 지어 데려온다(문이 닫히면 없는 종류는 안 선다)
  if (kinds.length > 1) {
    const row = el('div', 'wd-kinds');
    for (const k of kinds) {
      const b = btn('', 'ghost wd-kind', () => { if (has(k) && S.save.pet.k !== k) petPut((p) => bringPet(p, k)); d.sel = k; ctx.again(); });
      b.append(thumb(petArt(petLookOf(d, k), 0, 0, 'stand'), 52), el('span', null, KIND_N[k]));
      b.classList.toggle('on', d.sel === k); b.setAttribute('aria-pressed', String(d.sel === k)); row.append(b);
    }
    box.append(row);
  }
  ctx.pet = petLookOf(d, d.sel);
  const one = has(d.sel) ? pet.a[d.sel] : null;
  if (!one) {
    const k = d.sel, [f, inp] = nameField(d.name[k], (v) => { d.name[k] = v; }), go = btn('데려오기', 'on', () => petBring(ctx, k, inp.value));
    inp.onkeydown = (ev) => { if (ev.key === 'Enter' && !ev.isComposing) { ev.preventDefault(); go.click(); } };
    box.append(f, go); return;
  }
  const q = d.a[d.sel]; box.append(nameField(q.n, (v) => { q.n = v; })[0]);
  // 데리고 다니기 · 숨기기 — 숨기면 어디에도 안 보이고 저장에는 그대로
  const outs = el('div', 'row wd-line'), sides = [[1, '데리고 다니기'], [0, '숨기기']].map(([v, n]) => [v, btn(n, 'ghost', () => { petPut((p) => { p.out = v; }); mark(); })]);
  const mark = () => sides.forEach(([v, b]) => { const on = S.save.pet.out === v; b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on)); });
  outs.append(...sides.map(([, b]) => b)); mark(); box.append(outs);
  // 밥 — 하루에 한 번(실제 날). 먹은 날은 요일로 적는다
  if (OPEN.feed) {
    const row = el('div', 'row wd-line'), b = btn('밥 주기', '', () => { if (feedNow()) { netTick(); ctx.again(); } });
    b.disabled = !canFeed(); row.append(b); if (b.disabled) row.append(el('span', 'mark', weekOf(now) + ' 밥은 먹었어요')); box.append(row);
  }
  // 새끼일 때 — 자라는 날을 요일로, 기다리지 않으려면 두 번 눌러 다 자라게
  if (OPEN.grow && isBaby(one)) {
    const row = el('div', 'row wd-line');
    row.append(el('span', 'mark', weekOf(one.b + PET_GROW) + '에 다 자라요'), twice(['기다리지 않고 다 자라게', '한 번 더 누르기'], 'ghost', () => { if (growNow()) { netTick(); ctx.again(); } }));
    box.append(row);
  }
  fillPetRows(box, ctx, d);
  // 옷 — 입어 보면 미리보기에 서고(새끼도 옷 자리에 고른 것이 있으면 다 자란 모습 — 모자 · 목만 바꿔도 옷이 보이게), 「이대로 하기」 는 가진 것만 적는다. 사는 곳은 가게 「꾸밈」 이다
  const marks = [], baby = petLookOf(d, d.sel).baby;
  petRacks(box, ctx, marks, { base: { kind: d.sel, baby, f: q.f }, get: () => q.w, head: (j) => rackName(j, baby),
    set(w) { q.w = w; ctx.pet = petLookOf(d, d.sel); if (letter(w, CLOTH)) ctx.pet.baby = 0; ctx.paint(); } });
  marks.forEach((m) => m());
}
// 「아무렇게나」 — 데려온 동물이면 생김새 여섯 줄을, 아직이면 이름(동물이 하나도 없으면 종류도)을 고른다
function rollPet(ctx) {
  const d = petDraft(ctx), q = d.a[d.sel], pet = S.save.pet;
  if (q) { for (const [key] of PET_ROWS) q.f = putLetter(q.f, LOOKS.indexOf(key), ri(PLOOK[key].length)); return; }
  if (OPEN.pet && !(pet && (pet.a[0] || pet.a[1]))) d.sel = ri(2);
  d.name[d.sel] = PET_NAMES[ri(PET_NAMES.length)];
}
// 「이대로 하기」 앞 — 바꾼 이름이 안 되면 그 까닭(되면 빈 글)
function petWhy(ctx) { const d = PETD.get(ctx); for (const q of d ? d.a : []) if (q && q.n !== q.n0) { const why = nameWhy(q.n); if (why) return why; } return ''; }
// 「이대로 하기」 앞 — 입어 보는 옷이 모두 가진 것인가
const petOwnsAll = (ctx) => { const d = PETD.get(ctx); return !d || d.a.every((q) => !q || petOwns(q.w)); };
// 「이대로 하기」 — 바꾼 이름과 바꾼 생김새 · 옷 글자만 저장의 동물에 적는다
function petKeep(ctx) {
  const d = PETD.get(ctx), pet = S.save.pet; if (!d || !pet) return;
  let moved = false;
  d.a.forEach((q, k) => {
    const one = pet.a[k]; if (!q || !one) return;
    if (q.n !== q.n0) { one.n = petName(q.n); moved = true; }
    LOOKS.forEach((_, i) => { if (q.f[i] !== q.f0[i]) { one.f = putLetter(one.f, i, letter(q.f, i)); moved = true; } });
    PSLOT.forEach((_, j) => { if (q.w[j] !== q.w0[j]) { one.w = putLetter(one.w, j, letter(q.w, j)); moved = true; } });
  });
  if (moved) petChanged();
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
    if (!ownsAll(ctx.wear) || !petOwnsAll(ctx)) { UI.toast('안 산 것은 입어 보기만 돼요 — 가게에서 살 수 있어요'); return; }
    const why = petWhy(ctx); if (why) { UI.toast(why); return; }
    const was = readLx(start), now = readLx(ctx.wear); let wear = typeof S.save.wear === 'string' ? S.save.wear : '';
    LX.forEach((slot, i) => { if (now[i] !== was[i]) wear = setWear(wear, slot, now[i]); });
    S.save.look = ctx.look.join(''); S.save.wear = wear; wearNow(); petKeep(ctx); markDirty(); netTick(); UI.close(); UI.toast('모습을 바꿨어요');
  }, again: () => again() });
  const start = ctx.wear, draw = ctx.paint, save = btn('이대로 하기', 'on', () => ctx.done());
  // 그릴 때마다 「이대로 하기」 가 막혔는지도 적는다(눌러도 까닭만 알린다)
  ctx.paint = () => { draw(); const off = !ownsAll(ctx.wear) || !petOwnsAll(ctx); save.classList.toggle('wd-off', off); save.setAttribute('aria-disabled', String(off)); };
  // 갈래를 채울 때마다 미리보기를 사람으로 되돌린다 — 반려 갈래는 채우며 동물을 다시 둔다. 「아무렇게나」 는 지금 갈래에 제 고르기(roll)가 있으면 그것을 쓴다
  let cur = null;
  wrap.append(right); win.append(wrap); const again = tabbed(right, 'wd', list, tab, (t, box) => { cur = t; ctx.pet = null; t.fill(box, ctx); ctx.paint(); });
  const row = el('div', 'row wd-act');
  row.append(btn('돌려 보기', 'ghost', () => { ctx.dir = DIRS[(DIRS.indexOf(ctx.dir) + 1) % 4]; ctx.paint(); }),
    btn('아무렇게나', 'ghost', () => { if (cur && cur.roll) cur.roll(ctx); else for (const key of FREE) ROWS[key].put(ctx, ri(ROWS[key].opts.length)); again(); ctx.paint(); }), save);
  win.append(row); ctx.paint();
});

export function wardrobeInit() {
  addTab({ id: 'look', n: '모습', open: () => true, fill: fillLook });
  addTab({ id: 'cloth', n: '옷', open: () => true, fill: (box, ctx) => fillRows(box, ctx, ['shirt', 'top', 'pants', 'bottom', 'shoes']) });
  addTab({ id: 'hat', n: '모자', open: () => true, fill: rack(['hat']) });
  addTab({ id: 'item', n: '소품', open: () => true, fill: rack(['item']) });
  addTab({ id: 'mask', n: '탈', open: () => true, fill: rack(['head', 'suit']) });
  // 반려 — 데려오는 자리는 문(pet)이 닫히면 없어지고, 이미 데려온 사람에게는 숨기기 · 이름 · 생김새가 남는다
  addTab({ id: 'pet', n: '반려', open: () => !!OPEN.pet || !!(S.save.pet && (S.save.pet.a[0] || S.save.pet.a[1])), fill: fillPet, roll: rollPet });
  // 차림 칸 — 받는 쪽은 꼴만 본다(16자 넘는 글 · 표 밖 번호는 그 자리만 0, 모두 0 이면 없는 칸). 산 것인지는 볼 길이 없다
  addPres('lx', { put: () => S.wearEnc, take: (v) => (typeof v === 'string' ? writeLx(readLx(v)) || null : null) });
  addPart({ at: '*', taken: wearNow });
  wearNow();
}
