// Purpose: 텃밭마을 농장 꾸미기의 농장 몫 — 칸 꾸밈 붓과 농장 물건(처음부터 있던 등 · 덤불 포함)을 놓고 집고 되돌리고, 보이는 농장의 꾸밈을 덧땅 · 그림 · 빛 · 앉는 자리로 잇고, 이웃에게 fk · fo · fb 를 보내며, 내 저장의 꾸밈을 단계 · 우리에 맞춘다.
import { PAL } from '../palette.js';
import { addPart, bareOver, S, SC, UI, V } from '../state.js';
import { burst, markDirty, markQuiet } from '../draw.js';
import { frontSpot, meBox } from '../input.js';
import { addPres } from '../net.js';
import { el, thumb } from '../ui.js';
import { ownerEntry, placeOf, refarm, SEE } from '../scenes.js';
import { farmLand, START } from '../scenes/farm.js';
import { litOf } from '../scenes/house.js';
import { addDeco, letGo, takeFromInv, takeUp } from './deco.js';
import { inked, mk } from '../art/kit.js';
import { DECO_FRAMES, decoBaked, decoLight, decoSpot, decoSprite, tileSpot, tileSprite, tileVar } from '../art/farmdeco.js';
import { DECO_MAX, FDECO, FDECO_BY, FTILE, decoSolid, encItems, encTiles, itemFits, joinMask, nookMask, readDeco, seenDeco, settleDeco, tileFits, writeDeco } from '../rules/decor.js';
import { pickItem } from '../rules/house.js';
import { houseSeats } from '../rules/pose.js';
import { inPens, KINDS, openOf, penCells } from '../rules/herd.js';

// scenes.js · draw.js · ui.js 와 서로 들인다 — 그 이름은 이 파일의 맨 위가 아니라 함수 안에서만 쓴다

// ---- 내 저장의 꾸밈 -----------------------------------------------------------------
// 저장 farm.deco = { k 칸 꾸밈, o 물건, b 치운 처음 물건 번호(START 의 줄 번호 글 — '0' ~ '7'), 뒤 판의 모르는 칸 … }. b 는 readDeco 의 more 에 넣지 않고
// 따로 쥔다(이웃에게는 fb). 저장이 바뀐 때만 다시 푼다 — 같은 글이면 같은 물건이다
let mine = null;
const ver = { n: 0 };
const readGone = (s) => new Set(typeof s === 'string' ? [...s].filter((c) => c >= '0' && c <= '9').map(Number) : []);
const goneText = (gone, known) => [...gone].filter((i) => !known || i < START.length).sort((a, b) => a - b).join('');
// 이웃에게 보낼 글 — 모르는 번호 · 모르는 칸(more)은 안 나간다. 비었으면 빈 글(칸째 안 실린다)
const codesOf = (m) => ({ fk: encTiles(m.d.tiles), fo: encItems(m.d.items), fb: goneText(m.gone, true) });
function myDeco() {
  const raw = S.save.farm.deco || {};
  if (mine && mine.raw === raw && mine.k === raw.k && mine.o === raw.o && mine.b === raw.b) return mine;
  const { b, ...rest } = typeof raw === 'object' && !Array.isArray(raw) ? raw : {};
  mine = { raw, k: raw.k, o: raw.o, b: raw.b, d: readDeco(rest), gone: readGone(b) }; Object.assign(mine, codesOf(mine)); ver.n++;
  return mine;
}
// 고친 꾸밈을 저장에 적는다 — quiet 면 사람이 손대지 않은 바뀜(맞추기)
function writeMine(m, quiet) {
  const b = goneText(m.gone), raw = { ...writeDeco(m.d), ...(b && { b }) };
  S.save.farm.deco = raw; Object.assign(m, { raw, k: raw.k, o: raw.o, b: raw.b }, codesOf(m)); ver.n++;
  if (quiet) markQuiet(); else markDirty();
}
// 손으로 고친 뒤 — 적고 땅을 다시 짓는다(내 농장에 서 있으면 막힘 · 그림이 곧 바뀐다)
function changed(m) { writeMine(m); refarm(); }
const zNow = () => S.save.farm.z || 0;
const tilesBox = () => (S.save.tiles && typeof S.save.tiles === 'object' ? S.save.tiles : (S.save.tiles = {}));
const myOpen = () => openOf((S.save.herd && Array.isArray(S.save.herd.list) && S.save.herd.list) || []);

// ---- 덧땅 -----------------------------------------------------------------------
// 치운 처음 물건의 칸을 걷는다 — 그 단계에 없는 번호는 지나간다(넓히면 0단계에만 있던 덤불 번호가 남는다)
function freeStart(o, z, gone, w) { for (const i of gone) { const s = START[i]; if (s && (s[3] === undefined || s[3] === z)) o.free.add(s[2] * w + s[1]); } }
// 내 농장의 꾸밈 밑 땅을 서 있는 곳과 상관없이 — 단계 z 의 장면, 우리 open(울타리 · 집 · 먹이통이 막고 그 자리의 장면 물건은 걷힘), 치운 처음 물건
function myBase(z, gone, open) {
  const sc = placeOf('f', z), o = bareOver(); o.open = open;
  for (const i of penCells(sc.w, open).solid) o.solid.add(i);
  for (let y = 0; y < sc.h; y++) for (let x = 0; x < sc.w; x++) if (sc.solid[y * sc.w + x] && inPens(sc.w, open, x, y)) o.free.add(y * sc.w + x);
  freeStart(o, z, gone, sc.w);
  return o;
}
// 내 꾸밈을 단계 z · 우리 open 에 다시 놓아 본다 — 못 서는 것마다 lost(갈래, id)
const trySettle = (m, z, open, lost) => settleDeco(m.d, z, farmLand(myBase(z, m.gone, open), z), lost);

// 내 저장의 꾸밈을 내 단계와 우리에 맞춘다 — 못 서는 것은 창고로(칸 꾸밈은 tiles, 물건은 inv) 돌리고, 바뀌었으면 조용히 적는다(맞춘 판은 다시 돌려도 안
// 바뀐다). 켤 때 · 다른 판을 받은 때 · 단계나 첫 마리를 사는 때 부른다. 돌려보낸 수를 낸다
export function settleMine() {
  if (!S.save || !S.save.farm) return 0;
  const m = myDeco(), lost = [], out = trySettle(m, zNow(), myOpen(), (kind, id) => lost.push([kind, id]));
  if (!lost.length) return 0;
  for (const [kind, id] of lost) { const box = kind === 'tile' ? tilesBox() : S.save.inv; box[id] = (box[id] || 0) + 1; }
  m.d = out; writeMine(m, true);
  return lost.length;
}
const lossOf = (z, open) => { let n = 0; trySettle(myDeco(), z, open, () => n++); return n; };
// 그 동물(rules/herd.js KINDS 번호)의 우리가 새로 서면 창고로 돌아갈 꾸밈 수 — 이미 선 우리면 0
export function penLoss(kind) {
  const open = myOpen(), pen = KINDS[kind] && KINDS[kind].pen; if (!pen || open[pen]) return 0;
  return lossOf(zNow(), { ...open, [pen]: true });
}
// 농장을 단계 z 로 넓히면 창고로 돌아갈 꾸밈 수(넓힌 땅 안쪽에 새로 서는 나무 · 넓어진 밭)
export const stageLoss = (z) => lossOf(z, myOpen());

// ---- 보이는 농장의 꾸밈 ----------------------------------------------------------------
// 내 농장이면 내 저장, 이웃이면 받은 fk · fo · fb — 주인이 잠깐 안 보여도 마지막 것을 쥔다(다른 농장에 들면 비운다)
const NONE = Object.freeze({ fk: '', fo: '', fb: '' });
let heard = { owner: null, ...NONE };
function shown() {
  if (S.owner === S.sid) return myDeco();
  const e = ownerEntry(S.owner);
  if (e) heard = { owner: S.owner, fk: e.p.fk || '', fo: e.p.fo || '', fb: e.p.fb || '' };
  return heard.owner === S.owner ? heard : NONE;
}
// 칸 꾸밈 (tx, ty) 의 그림 — 같은 종류 이웃 이음 · 칸 무늬, 막는 칸은 두 줄 담의 모서리까지. 놓인 물건의 그림 — 켜진 등(lit)에 못 든 등은 꺼진 그림.
// 그리기(build · bakeFlat)와 미리 굽기(warm)가 같은 것을 부른다
const tilePic = (d, n, tx, ty) => tileSprite(FTILE[n].id, joinMask(d, tx, ty), tileVar(tx, ty), FTILE[n].solid ? nookMask(d, tx, ty) : 0);
const itemPic = (it, lit) => decoSprite(it.t, it.r, FDECO_BY[it.t].light && !lit.has(it) ? 1 : 0);
const litIn = (items) => litOf(items, (it) => !!FDECO_BY[it.t].light);
// 밟는 칸 꾸밈은 장면만 한 덧판 한 장에 굽는다 — 칸마다 그린 그림을 쥐고, 다시 지을 때 그림이 달라진 칸(놓거나 걷은 칸과 그 이웃의 이음)만 지우고
// 다시 그린다. 장면 크기가 바뀌면 새 판. 깔린 칸이 없으면 null
let sheet = null, sheetCells = new Map();
function bakeFlat(d, sc) {
  const want = new Map(), at = (i) => [(i % sc.w) * 16, Math.floor(i / sc.w) * 16];
  for (const [n, tx, ty] of d.tiles) if (!FTILE[n].solid) want.set(ty * sc.w + tx, tilePic(d, n, tx, ty));
  if (!sheet || sheet.width !== sc.w * 16 || sheet.height !== sc.h * 16) { if (!want.size) return null; sheet = mk(sc.w * 16, sc.h * 16)[0]; sheetCells = new Map(); }
  const x = sheet.getContext('2d');
  for (const [i, spr] of sheetCells) if (want.get(i) !== spr) { x.clearRect(...at(i), 16, 16); sheetCells.delete(i); }
  for (const [i, spr] of want) if (!sheetCells.has(i)) { x.drawImage(spr, ...at(i)); sheetCells.set(i, spr); }
  return want.size ? sheet : null;
}
// 지은 그림 · 막힘 · 빛 — 받은 꾸밈과 그 밑 땅이 같으면 다시 짓지 않는다. base 는 꾸밈이 막기 앞의 덧땅(놓을 수 있나를 볼 때 쓴다)
let view = null, base = null;
function build(key, d, sc) {
  const things = [], lit = litIn(d.items);
  for (const [n, tx, ty] of d.tiles) {
    if (!FTILE[n].solid) continue; const p = tileSpot(FTILE[n].id, tx, ty);
    things.push({ spr: tilePic(d, n, tx, ty), x: p.x, y: p.y, sy: p.sy, sh: p.sh });
  }
  // 같은 줄(sy)에 선 물건은 (y, x) 차례로 넣는다 — 그리기는 같은 sy 를 넣은 차례로 그린다. 켜진 여덟에 못 든 등은 꺼진 그림
  for (const it of [...d.items].sort((a, b) => a.y - b.y || a.x - b.x)) {
    const p = decoSpot(it);
    things.push({ it, spr: itemPic(it, lit), x: p.x, y: p.y, sy: p.sy, sh: p.sh, spin: DECO_FRAMES[it.t] > 2, ...(it.t === 'farm_lamp' && { see: SEE, fade: 1 }) });
  }
  return { key, sheet: bakeFlat(d, sc), things, lights: [...lit].map(decoLight), solid: decoSolid(d, sc.w), seats: houseSeats({ items: d.items }, FDECO_BY) };
}
// 덧땅 채우기 — 치운 처음 물건을 걷고, 그 땅에서 받은 꾸밈을 거른 것(seenDeco — 내 농장도 같은 길)을 막힘 · 앉는 자리로 더한다. 저장은 안 고친다
function land(o, z) {
  const sc = SC.f, c = shown();
  freeStart(o, z, readGone(c.fb), sc.w);
  base = { solid: new Set(o.solid), free: new Set(o.free), open: o.open };
  const key = [z, sc.w, o.open.hen ? 1 : 0, o.open.big ? 1 : 0, o.solid.size, o.free.size, c.fk, c.fo, c.fb].join('|');
  if (!view || view.key !== key) view = build(key, seenDeco(c.fk, c.fo, z, farmLand(base, z)), sc);
  for (const i of view.solid) o.solid.add(i);
  o.seats.push(...view.seats);
}
// ---- 미리 굽기 — 내 농장의 꾸밈 그림을 켤 때 모두, 그 뒤 바뀌면 느린 돌림마다 WARM_SLOW 장까지 굽는다(내 농장에 처음 들어서는 프레임이 굽지 않게) ----------
// 들어설 때 짓는 꾸밈(land — 받은 글을 내 땅에 거른 것)과 같은 판을 같은 함수로 부른다. 내 농장에 서 있는 동안은 그리기가 구우니 쉰다
const WARM_SLOW = 8;
let warmKey = null, warmTodo = [];
function warm(most) {
  if (!S.save || !S.save.farm || (S.scene === SC.f && S.owner === S.sid)) return;
  const m = myDeco(), z = zNow(), open = myOpen(), key = [ver.n, z, open.hen ? 1 : 0, open.big ? 1 : 0].join('|');
  if (key !== warmKey) {
    const d = seenDeco(m.fk, m.fo, z, farmLand(myBase(z, m.gone, open), z)), lit = litIn(d.items);
    warmKey = key; warmTodo = [...d.tiles.map(([n, tx, ty]) => () => tilePic(d, n, tx, ty)), ...d.items.map((it) => () => itemPic(it, lit))];
    // 풍차 날개 — 그리기가 시계로 돌려 쓰는 장
    for (const it of d.items) for (let f = 1; DECO_FRAMES[it.t] > 2 && f < DECO_FRAMES[it.t]; f++) warmTodo.push(() => decoSprite(it.t, it.r, f));
  }
  const n0 = decoBaked();
  while (warmTodo.length && decoBaked() - n0 < most) warmTodo.pop()();
}

// 물건은 그림 상자가 화면에 걸치는 동안 그린다. 풍차 날개는 구운 세 장을 돌려 쓴다
const SPIN_MS = 260;
const inView = (q) => q.x + q.spr.width > V.camX - 4 && q.x < V.camX + V.vw + 4 && q.y + q.spr.height > V.camY - 4 && q.y < V.camY + V.vh + 4;
function drawList(L, shadows, t) {
  if (!view) return;
  for (const q of view.things) {
    if (q.spin) q.spr = decoSprite(q.it.t, q.it.r, Math.floor(t / SPIN_MS) % DECO_FRAMES[q.it.t]);
    if (!inView(q)) continue; L.push(q); if (q.sh) shadows.push(q.sh);
  }
}

// ---- 꾸미기 판의 농장 몫 -----------------------------------------------------------------
// 놓을 수 있나는 꾸밈이 막기 앞의 덧땅(base)으로 본다 — 꾸밈이 막은 칸까지 넣으면 놓인 것이 제 칸에 못 선다
const landNow = () => farmLand(base || myBase(zNow(), myDeco().gone, myOpen()), zNow());
const onMyFarm = () => S.scene === SC.f && S.owner === S.sid;
const cellOf = (v) => Math.floor(v / 16);
// 든 물건이 놓일 왼쪽 위 칸 — 누르거나 가리킨 점 at 이 있으면 집은 점(grip)이 그 점에 오는 칸, 글쇠면 보는 쪽 바로 앞
function landing(h, at) { const f = FDECO_BY[h.t]; if (!at) return frontSpot(f.w, f.h); return h.grip ? [cellOf(at[0] - h.grip[0] + 8), cellOf(at[1] - h.grip[1] + 8)] : at.map(cellOf); }
// 집을 수 있는 물건 — 놓인 물건과, 지금 단계에 서 있고 우리가 걷지 않은 처음 물건(start 에 그 줄 번호)
function pickable(m) {
  const sc = SC.f, z = zNow(), out = [...m.d.items];
  START.forEach(([k, x, y, only], i) => {
    if ((only !== undefined && only !== z) || m.gone.has(i) || (base && base.free.has(y * sc.w + x))) return;
    out.push({ t: k === 'lamp' ? 'farm_lamp' : 'farm_bush', x, y, r: 0, start: i });
  });
  return out;
}
const drawn = (it, wx, wy) => { const p = decoSpot(it); return inked(decoSprite(it.t, it.r), Math.floor(wx) - p.x, Math.floor(wy) - p.y); };
const covers = (it, x, y) => { const f = FDECO_BY[it.t]; return x >= it.x && y >= it.y && x < it.x + f.w && y < it.y + f.h; };
const itemOn = (list, x, y) => [...list].reverse().find((it) => covers(it, x, y)) || null;
const tileOn = (d, x, y) => d.tiles.find((t) => t[1] === x && t[2] === y) || null;
const standsOn = (x, y) => meBox().some(([a, b]) => a === x && b === y);
// 못 놓는 까닭 → 알림 글
function whyText(why, tile) {
  const most = DECO_MAX[zNow()];
  if (why === 'road') return '길을 막아요';
  if (why === 'max') return tile ? '칸 꾸밈은 ' + most.tiles + '칸까지 깔 수 있어요' : '농장에는 물건을 ' + most.items + '개까지 둘 수 있어요';
  return tile ? '여기엔 깔 수 없어요' : '여기엔 놓을 수 없어요';
}
// 붓으로 한 칸 — 깔았으면 참. 못 깔면 그 까닭을 알린다(끄는 동안은 뗄 때까지 한 번 — 같은 칸 꾸밈이 이미 깔린 칸은 조용히). 다 쓰면 손을 놓는다.
// 깔린 칸을 집어 든 붓은 한 칸 깔면 옮긴 것이다 — 그 뒤로는 창고의 붓이라 취소 · 든 채 저장이 제자리에 다시 깔지 않는다(손에 든 것은 그대로 — 끌기가 같은 것인지 본다)
const paint = { said: false };
function layTile(m, h, x, y) {
  const tiles = tilesBox(), why = (tiles[h.t] || 0) > 0 ? tileFits(m.d, h.tile, x, y, zNow(), landNow(), meBox()) : 'none';
  if (why) {
    const same = why === 'spot' && (tileOn(m.d, x, y) || [])[0] === h.tile;
    if (!same && !paint.said) { paint.said = true; UI.toast(why === 'none' ? '남은 칸 꾸밈이 없어요' : whyText(why, true)); }
    return false;
  }
  m.d.tiles.push([h.tile, x, y]); if (!--tiles[h.t]) delete tiles[h.t];
  if (h.from === 'room') { h.from = 'inv'; delete h.orig; }
  changed(m); if (!tiles[h.t]) letGo();
  return true;
}
function toInv(id) { S.save.inv[id] = (S.save.inv[id] || 0) + 1; markDirty(); }
// 놓을 수 있나를 그릴 때마다 길을 훑지 않게 — 꾸밈 · 덧땅 · 든 것 · 칸 · 내 자리가 같으면 앞 답을 쓴다
let fitMemo = { key: null, ok: false };
function fitsHere(h, x, y) {
  const m = myDeco(), key = [ver.n, view && view.key, h.t, h.tile, x, y, meBox().join(';')].join('|'); if (fitMemo.key === key) return fitMemo.ok;
  const why = h.tile != null ? tileFits(m.d, h.tile, x, y, zNow(), landNow(), meBox()) : itemFits(m.d, h.t, x, y, zNow(), landNow(), null, meBox());
  fitMemo = { key, ok: !why }; return !why;
}
// 공통(feats/deco.js)이 부르는 한 벌 — 꼴은 그 파일 머리에. 남의 농장은 꾸밀 수 없으니 늘 내 농장(S.save.farm)이다
const ops = {
  label: '농장 꾸미기',
  tabs: () => [{ id: 'floor', n: '바닥' }, { id: 'fence', n: '울타리' }, { id: 'thing', n: '물건' }],
  // 고른 갈래의 창고 — 바닥 · 울타리는 칸 꾸밈 붓(남은 칸 수), 물건은 창고의 농장 물건(든 것도)
  fill(tab, fl) {
    const hold = S.deco.hold, tiles = S.save.tiles || {}, inv = S.save.inv; let any = 0;
    const one = (on, spr, n, count, take) => {
      const b = el('button', 'fi' + (on ? ' on' : '')); b.type = 'button'; any++;
      b.append(thumb(spr, 34), el('span', null, n), el('span', 'n', String(count))); b.onclick = (ev) => take(!!ev && ev.detail === 0); fl.append(b);
    };
    if (tab === 'thing') {
      for (const f of FDECO) { const on = !!hold && hold.tile == null && hold.t === f.id; if (inv[f.id] || on) one(on, decoSprite(f.id, 0), f.n, inv[f.id] || 0, (key) => takeFromInv(f.id, key)); }
    } else {
      FTILE.forEach((f, i) => {
        const on = !!hold && hold.tile === i; if (!f.solid !== (tab === 'floor') || !(tiles[f.id] || on)) return;
        one(on, tileSprite(f.id, 0, 1), f.n, tiles[f.id] || 0, (key) => { paint.said = false; takeUp({ t: f.id, r: 0, from: 'inv', tile: i }, key); });
      });
    }
    if (!any) fl.append(el('p', 'note', '창고가 비었어요'));
  },
  hint() {
    const h = S.deco.hold, most = DECO_MAX[zNow()];
    if (!h) return '고른 것을 땅에 놓아요. 놓인 것을 누르면 다시 집어요. 칸 꾸밈은 ' + most.tiles + '칸, 물건은 ' + most.items + '개까지 둘 수 있어요.';
    if (h.tile != null) return FTILE[h.tile].n + ' 들고 있어요(' + ((S.save.tiles || {})[h.t] || 0) + '칸) — 땅을 누르거나 끌면 깔려요 · Esc 내려놓기';
    return FDECO_BY[h.t].n + ' 들고 있어요 — 땅을 누르면 놓여요 · R 방향 · Del 창고 · Esc 취소';
  },
  // 붓이면 한 칸 깔고, 물건을 들었으면 놓는다. 빈손이면 누른 점에 보이는 물건(처음 물건 포함)을, 없으면 그 칸의 칸 꾸밈을 집는다 — 칸 꾸밈은 창고로
  // 돌아가고 그 붓이 손에 든다. 글쇠면(at 없음) 칸 (tx, ty) 를 본다
  press(tx, ty, at) {
    const h = S.deco.hold, m = myDeco();
    if (h && h.tile != null) { paint.said = false; const ok = layTile(m, h, tx, ty); UI.deco(); return ok; }
    if (h) {
      const f = FDECO_BY[h.t], [x, y] = landing(h, at), why = itemFits(m.d, h.t, x, y, zNow(), landNow(), null, meBox());
      if (why) { UI.toast(whyText(why, false)); return false; }
      m.d.items.push({ t: h.t, x, y, r: h.r }); S.deco.hold = null; changed(m);
      burst((x + f.w / 2) * 16, (y + f.h) * 16 - 4, PAL.sparkle, 8, true); UI.deco(); return true;
    }
    const list = pickable(m), it = at ? pickItem({ items: list }, ...at, drawn, FDECO_BY) : itemOn(list, tx, ty);
    const [px, py] = at || [tx * 16 + 8, ty * 16 + 8];
    if (it) {
      if (it.start != null) m.gone.add(it.start); else m.d.items.splice(m.d.items.indexOf(it), 1);
      S.deco.hold = { t: it.t, r: it.r, from: 'room', orig: it, grip: at && [px - it.x * 16, py - it.y * 16], last: { x: px, y: py } };
    } else {
      const t = tileOn(m.d, tx, ty); if (!t) return false;
      const id = FTILE[t[0]].id, tiles = tilesBox(); m.d.tiles.splice(m.d.tiles.indexOf(t), 1); tiles[id] = (tiles[id] || 0) + 1;
      paint.said = false; S.deco.hold = { t: id, r: 0, from: 'room', orig: t, tile: t[0], last: { x: px, y: py } };
    }
    if (!at) S.hover = null; // 글쇠로 집으면 놓아둔 마우스 자리에 비치지 않게
    changed(m); UI.deco(); return true;
  },
  drag(x, y) { const h = S.deco.hold; if (h && h.tile != null && layTile(myDeco(), h, x, y)) UI.deco(); },
  dragEnd() { paint.said = false; UI.deco(); },
  // 온 데로 — 창고에서 꺼낸 물건은 창고로, 붓은 할 일이 없다. 집은 것은 제자리로(처음 물건은 걷은 번호를 뺀다). 제자리에 그사이 내가 서 있으면 거짓(그때는 stow)
  back(h) {
    const m = myDeco(), me = onMyFarm() ? meBox() : null;
    if (h.from !== 'room') { if (h.tile == null) toInv(h.t); return true; }
    if (h.tile != null) {
      const [n, x, y] = h.orig, tiles = tilesBox(); if (!tiles[h.t] || tileFits(m.d, n, x, y, zNow(), landNow(), me)) return false;
      m.d.tiles.push(h.orig); if (!--tiles[h.t]) delete tiles[h.t];
    } else if (h.orig.start != null) { if (me && standsOn(h.orig.x, h.orig.y)) return false; m.gone.delete(h.orig.start); }
    else { if (itemFits(m.d, h.t, h.orig.x, h.orig.y, zNow(), landNow(), null, me)) return false; m.d.items.push(h.orig); }
    changed(m); return true;
  },
  // 창고에 넣고 알린다 — 칸 꾸밈은 집을 때 이미 창고로 갔고, 창고에서 든 붓은 내려놓기만 한다
  stow(h) {
    if (h.tile != null) { if (h.from === 'room') UI.toast(FTILE[h.tile].n + ' 창고에 넣었어요'); return; }
    toInv(h.t); UI.toast(FDECO_BY[h.t].n + ' 창고에 넣었어요');
  },
  // 저장할 사본 c 에는 든 것이 제자리(창고에서 든 물건은 창고)에 있는 것으로 센다
  keep(c, h) {
    if (h.from !== 'room') { if (h.tile == null) c.inv[h.t] = (c.inv[h.t] || 0) + 1; return; }
    const m = myDeco(), d = { tiles: [...m.d.tiles], items: [...m.d.items], more: m.d.more }, gone = new Set(m.gone);
    if (h.tile != null) { d.tiles.push(h.orig); c.tiles[h.t]--; if (!c.tiles[h.t]) delete c.tiles[h.t]; }
    else if (h.orig.start != null) gone.delete(h.orig.start); else d.items.push(h.orig);
    const b = goneText(gone); c.farm.deco = { ...writeDeco(d), ...(b && { b }) };
  },
  // 빈손이면 올린 물건 · 칸 꾸밈에 테를, 들었으면 놓일 칸에 비친 그림과 놓을 수 있는지의 테를 그린다. 글쇠로 하던 중이면 앞 칸을 본다
  cursor(ctx) {
    const h = S.deco.hold, p = S.hover || (h && h.last), at = S.deco.keys ? null : p && [p.x, p.y]; if (!S.deco.keys && !at) return;
    const rect = (x, y, w, hh, col) => { ctx.strokeStyle = col; ctx.lineWidth = 1; ctx.strokeRect(x + 0.5, y + 0.5, w - 1, hh - 1); };
    if (h && h.tile != null) {
      const [x, y] = at ? at.map(cellOf) : frontSpot(), q = tileSpot(h.t, x, y);
      ctx.globalAlpha = 0.75; ctx.drawImage(tileSprite(h.t, 0, tileVar(x, y)), q.x, q.y); ctx.globalAlpha = 1;
      rect(x * 16, y * 16, 16, 16, fitsHere(h, x, y) ? PAL.placeOk : PAL.placeBad); return;
    }
    if (h) {
      const f = FDECO_BY[h.t], [x, y] = landing(h, at), q = decoSpot({ t: h.t, x, y, r: h.r });
      ctx.globalAlpha = 0.75; ctx.drawImage(decoSprite(h.t, h.r), q.x, q.y); ctx.globalAlpha = 1;
      rect(x * 16, y * 16, f.w * 16, f.h * 16, fitsHere(h, x, y) ? PAL.placeOk : PAL.placeBad); return;
    }
    const m = myDeco(), list = pickable(m), [tx, ty] = at ? at.map(cellOf) : frontSpot(), it = at ? pickItem({ items: list }, ...at, drawn, FDECO_BY) : itemOn(list, tx, ty);
    if (it) { const f = FDECO_BY[it.t]; rect(it.x * 16, it.y * 16 - f.up, f.w * 16, f.h * 16 + f.up, PAL.gold); }
    else if (tileOn(m.d, tx, ty)) rect(tx * 16, ty * 16, 16, 16, PAL.gold);
  },
};

// 입구가 저장을 읽고 창을 세운 뒤, 첫 장면에 들고 첫 보냄이 나가기 앞에 한 번 부른다. 목장(ranchInit)이 먼저 걸어 우리가 선 칸을 덧땅에 먼저 넣는다
export function decoFarmInit() {
  settleMine(); warm(Infinity);
  addDeco('f', ops);
  // 이웃에게 — 내 꾸밈이 없으면 빈 글이라 칸째 안 나간다. 받은 글은 꼴(길이 · 글자)만 보고 구경할 때 장면에 맞춰 푼다
  const most = DECO_MAX[DECO_MAX.length - 1], text = (max) => (s) => (typeof s === 'string' ? s.slice(0, max) : null);
  addPres('fk', { put: () => myDeco().fk, take: text(most.tiles * 3), land: 1 });
  addPres('fo', { put: () => myDeco().fo, take: text(most.items * 4), land: 1 });
  addPres('fb', { put: () => myDeco().fb, take: (s) => (typeof s === 'string' ? goneText(readGone(s.slice(0, START.length)), true) : null), land: 1 });
  addPart({
    at: 'f', land, list: drawList,
    under(ctx) { if (view && view.sheet) ctx.drawImage(view.sheet, 0, 0); },
    lights(out) { if (view) out.push(...view.lights); },
    came() { heard = { owner: null, ...NONE }; base = null; },
    slow() { warm(WARM_SLOW); },
    taken() { settleMine(); },
  });
}
