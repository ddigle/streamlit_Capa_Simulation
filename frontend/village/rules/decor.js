// Purpose: 농장 꾸밈 규칙 — 칸 꾸밈 · 농장 물건 표, 놓기 판정(자리 · 한도 · 길막), 이웃과 저장에 쓰는 부호, 저장 다시 맞추기, 받은 꾸밈 거르기, 울타리 이음 · 막힌 칸(순수 — DOM · 캔버스 · 다리 0).
import { B64 } from '../base.js';

// 두 표 모두 번호(차례)가 곧 부호라 끝에만 덧붙인다. 농장 물건 id 는 가구(rules/house.js)와 창고 inv 를 함께 쓰므로 서로 겹치지 않는다
const index = (list) => Object.fromEntries(list.map((f, i) => [f.id, Object.assign(f, { i })]));
const own = (by, id) => (Object.prototype.hasOwnProperty.call(by, id) ? by[id] : null);
// 칸 꾸밈 — price 는 PACK 칸 묶음 값, solid 는 막힘(0 이면 밟고 다님), join 은 이웃 칸의 같은 종류와 이어지는 그림
export const PACK = 10;
export const FTILE = [
  { id: 'dirt', n: '흙길', price: 30, solid: 0, join: 0 },
  { id: 'stone', n: '돌길', price: 50, solid: 0, join: 0 },
  { id: 'deck', n: '나무 데크', price: 80, solid: 0, join: 0 },
  { id: 'bloom_pink', n: '분홍 꽃밭', price: 60, solid: 0, join: 0 },
  { id: 'bloom_yellow', n: '노랑 꽃밭', price: 60, solid: 0, join: 0 },
  { id: 'bloom_violet', n: '보라 꽃밭', price: 60, solid: 0, join: 0 },
  { id: 'fence', n: '나무 울타리', price: 60, solid: 1, join: 1 },
  { id: 'wall', n: '돌담', price: 100, solid: 1, join: 1 },
  { id: 'hedge', n: '생울타리', price: 120, solid: 1, join: 1 },
];
export const FTILE_BY = index(FTILE);
// 농장 물건 — 칸은 가구 표와 같다(w · h 바닥 칸 수, up 칸 위로 솟는 높이(px), light 밤에 빛남, seat 앉는 자리 [[물건 안 dx, dy, 보는 쪽]], start 처음부터 있던 것). 모두 막힌다(solid)
export const FDECO = [
  { id: 'scarecrow', n: '허수아비', w: 1, h: 1, up: 16, price: 200, layer: 'solid' },
  { id: 'birdhouse', n: '새집', w: 1, h: 1, up: 16, price: 150, layer: 'solid' },
  { id: 'lantern', n: '정원 등', w: 1, h: 1, up: 14, price: 300, layer: 'solid', light: 1 },
  { id: 'haybale', n: '건초더미', w: 1, h: 1, up: 4, price: 100, layer: 'solid' },
  { id: 'planter', n: '꽃 화분', w: 1, h: 1, up: 8, price: 100, layer: 'solid' },
  { id: 'woodpile', n: '장작더미', w: 1, h: 1, up: 4, price: 120, layer: 'solid' },
  { id: 'garden_chair', n: '정원 의자', w: 1, h: 1, up: 8, price: 180, layer: 'solid', seat: [[0, 0, 0]] },
  { id: 'parasol', n: '파라솔 탁자', w: 1, h: 1, up: 20, price: 450, layer: 'solid' },
  { id: 'well', n: '우물', w: 2, h: 2, up: 14, price: 900, layer: 'solid' },
  { id: 'swing', n: '그네', w: 2, h: 1, up: 18, price: 700, layer: 'solid', seat: [[0, 0, 0], [1, 0, 0]] },
  { id: 'windmill', n: '작은 풍차', w: 2, h: 2, up: 28, price: 1500, layer: 'solid' },
  { id: 'signpost', n: '그림 표지판', w: 1, h: 1, up: 8, price: 150, layer: 'solid' },
  // 처음부터 농장에 서 있던 등 · 덤불을 집어 옮긴 것(scenes/farm.js START) — 값 0 이고 가게에 안 나온다(start)
  { id: 'farm_lamp', n: '농장 등', w: 1, h: 1, up: 22, price: 0, layer: 'solid', light: 1, start: 1 },
  { id: 'farm_bush', n: '덤불', w: 1, h: 1, up: 4, price: 0, layer: 'solid', start: 1 },
];
export const FDECO_BY = index(FDECO);
// 농장 단계(0 · 1 · 2)마다 놓을 수 있는 칸 꾸밈 · 물건 수
export const DECO_MAX = [{ tiles: 80, items: 20 }, { tiles: 120, items: 30 }, { tiles: 160, items: 40 }];

// 꾸밈 한 벌 d = { tiles: [[번호, x, y] …], items: [{ t: id, x, y, r }…], more? } — 한 칸에 칸 꾸밈 하나, 물건은 밟는 칸 꾸밈 위에도 선다.
// 땅 land = { w, h, solid(x, y), field(x, y), keep(x, y), from: [x, y], goals: [[x, y] …] } 는 장면을 아는 쪽이 짓는다 —
// solid 장면이 이미 막은 칸 · field 밭(아무것도 못 놓음) · keep 막는 것만 못 놓는 칸(출구 · 도착 칸 · 문 앞 · 우리 안) · from 마을 출구 · goals 걸어서 닿아야 하는 칸

// ---- 부호: 칸 꾸밈은 칸마다 3자(번호 · x · y), 물건은 하나마다 4자(번호 · x · y · r). 이웃 칸 fk · fo 와 저장 farm.deco 의 k · o 가 같은 글이다 ----
// (y, x) 차례로 적어, 놓은 차례가 달라도 같은 지도면 같은 글이다. 모르는 종류는 뺀다
export function encTiles(tiles) {
  const list = tiles.filter(([n]) => FTILE[n]).sort((a, b) => a[2] - b[2] || a[1] - b[1] || a[0] - b[0]);
  return list.map(([n, x, y]) => B64[n] + B64[x] + B64[y]).join('');
}
export function encItems(items) {
  const list = items.filter((it) => own(FDECO_BY, it.t)).sort((a, b) => a.y - b.y || a.x - b.x || FDECO_BY[a.t].i - FDECO_BY[b.t].i || a.r - b.r);
  return list.map((it) => B64[FDECO_BY[it.t].i] + B64[it.x] + B64[it.y] + B64[it.r]).join('');
}
// 글을 size 자 토막으로 — B64 밖 글자가 든 토막과 끝의 자투리는 그것만 버린다
function pieces(s, size) {
  const out = [];
  for (let k = 0; k + size <= s.length; k += size) {
    const v = []; for (let i = k; i < k + size; i++) v.push(B64.indexOf(s[i]));
    if (!v.includes(-1)) out.push([s.slice(k, k + size), ...v]);
  }
  return out;
}
// 자리는 안 본다(장면을 아는 쪽이 맞춘다). 방향 r 은 0 · 1 밖이면 0, 모르는 번호는 글 그대로 more 에
function decode(k, o) {
  const d = { tiles: [], items: [], more: { k: '', o: '' } };
  for (const [s, n, x, y] of pieces(k, 3)) if (FTILE[n]) d.tiles.push([n, x, y]); else d.more.k += s;
  for (const [s, n, x, y, r] of pieces(o, 4)) if (FDECO[n]) d.items.push({ t: FDECO[n].id, x, y, r: r === 1 ? 1 : 0 }); else d.more.o += s;
  return d;
}
// 저장 farm.deco 를 푼다. 뒤 판이 쓴 모르는 번호와 모르는 칸은 more 에 남겨 writeDeco 가 되돌려 적는다 — 그리지도 보내지도 않고 한도에도 안 센다
export function readDeco(deco) {
  const { k, o, ...rest } = deco && typeof deco === 'object' && !Array.isArray(deco) ? deco : {};
  const d = decode(typeof k === 'string' ? k : '', typeof o === 'string' ? o : '');
  return { ...d, more: { ...rest, ...d.more } };
}
// 저장할 꼴로 — 빈 칸은 안 적는다(아무것도 없으면 {})
export function writeDeco(d) {
  const { k = '', o = '', ...rest } = d.more || {}, ks = encTiles(d.tiles) + k, os = encItems(d.items) + o;
  return { ...rest, ...(ks && { k: ks }), ...(os && { o: os }) };
}

// ---- 놓기 ----------------------------------------------------------------
const inside = (land, x, y) => Number.isInteger(x) && Number.isInteger(y) && x >= 0 && y >= 0 && x < land.w && y < land.h;
const bare = (land, x, y, solid) => inside(land, x, y) && !land.solid(x, y) && !land.field(x, y) && !(solid && land.keep(x, y));
const covers = (it, x, y) => { const f = FDECO_BY[it.t]; return x >= it.x && y >= it.y && x < it.x + f.w && y < it.y + f.h; };
function tileSpot(d, n, x, y, land) {
  const f = FTILE[n]; if (!f || !bare(land, x, y, f.solid) || d.tiles.some((t) => t[1] === x && t[2] === y)) return false;
  return !f.solid || !d.items.some((it) => covers(it, x, y));
}
function itemSpot(d, id, x, y, land) {
  const f = own(FDECO_BY, id); if (!f) return false;
  for (let b = y; b < y + f.h; b++) for (let a = x; a < x + f.w; a++) {
    if (!bare(land, a, b, 1) || d.tiles.some((t) => t[1] === a && t[2] === b && FTILE[t[0]].solid) || d.items.some((it) => covers(it, a, b))) return false;
  }
  return true;
}
// 막힌 칸 번호(y × 장면 폭 w + x)
export function decoSolid(d, w) {
  const out = new Set();
  for (const [n, x, y] of d.tiles) if (FTILE[n].solid) out.add(y * w + x);
  for (const it of d.items) { const f = FDECO_BY[it.t]; for (let j = 0; j < f.h; j++) for (let i = 0; i < f.w; i++) out.add((it.y + j) * w + it.x + i); }
  return out;
}
// 마을 출구에서 네 방향으로 걸어 본다 — 장면을 한 번 훑고, 칸 [x, y] 에 닿나를 답하는 함수를 낸다
function walkFrom(d, land) {
  const { w, h, from } = land, shut = decoSolid(d, w), seen = new Uint8Array(w * h), open = []; // seen: 1 막힌 칸 · 2 닿은 칸
  const visit = (x, y) => {
    if (!inside(land, x, y)) return;
    const i = y * w + x; if (seen[i]) return;
    seen[i] = shut.has(i) || land.solid(x, y) ? 1 : 2; if (seen[i] === 2) open.push(i);
  };
  visit(...from);
  while (open.length) { const i = open.pop(), x = i % w, y = (i - x) / w; visit(x - 1, y); visit(x + 1, y); visit(x, y - 1); visit(x, y + 1); }
  return ([x, y]) => inside(land, x, y) && seen[y * w + x] === 2;
}
// 출구에서 목표 칸 모두에 닿나
export const roadOpen = (d, land) => land.goals.every(walkFrom(d, land));
// before 에 더 놓아 after 가 되면 길이 막히나 — 놓기 앞에도 안 닿던 목표는 이 꾸밈 탓이 아니라 세지 않는다. 앞은 안 닿는 목표가 있을 때만 훑는다
function shuts(before, after, land) {
  const open = walkFrom(after, land), miss = land.goals.filter((g) => !open(g));
  return miss.length > 0 && miss.some(walkFrom(before, land));
}
// 사람이 선 칸 pbox([[x, y] …])를 땅에 더한다 — 그 칸에는 막는 것을 못 놓고, 놓은 뒤에도 출구까지 걸어 나갈 수 있어야 한다. 손으로 놓을 때만 쓴다 —
// 저장 · 받은 꾸밈을 맞출 때 보면 선 자리에 따라 꾸밈이 사라진다
const standing = (land, pbox) => (pbox ? { ...land, keep: (x, y) => land.keep(x, y) || pbox.some(([a, b]) => a === x && b === y), goals: [...land.goals, ...pbox] } : land);
// 놓을 수 없는 까닭 — '' 이면 놓을 수 있다. 자리('spot') → 단계 한도('max') → 길('road') 차례로 보고, 밟는 칸은 길을 안 본다(끌어 칠할 때 장면을 훑지 않게)
function tileWhy(d, n, x, y, z, land, road) {
  if (!tileSpot(d, n, x, y, land)) return 'spot';
  if (d.tiles.length >= DECO_MAX[z].tiles) return 'max';
  return road && FTILE[n].solid && shuts(d, { tiles: [...d.tiles, [n, x, y]], items: d.items }, land) ? 'road' : '';
}
function itemWhy(d, id, x, y, z, land, road) {
  if (!itemSpot(d, id, x, y, land)) return 'spot';
  if (d.items.length >= DECO_MAX[z].items) return 'max';
  return road && shuts(d, { tiles: d.tiles, items: [...d.items, { t: id, x, y, r: 0 }] }, land) ? 'road' : '';
}
export const tileFits = (d, n, x, y, z, land, pbox) => tileWhy(d, n, x, y, z, standing(land, pbox), true);
// skip 은 옮기려고 집은 물건 — 없는 셈 치고 본다
export const itemFits = (d, id, x, y, z, land, skip, pbox) => itemWhy(skip ? { tiles: d.tiles, items: d.items.filter((it) => it !== skip) } : d, id, x, y, z, standing(land, pbox), true);

// 빈 땅에 차례대로 다시 놓아 본다(칸 꾸밈 먼저, 그다음 물건). 못 서는 것은 lost 에 [갈래, id] 로
function lay(d, z, land, road) {
  const out = { tiles: [], items: [] }, lost = [];
  for (const [n, x, y] of d.tiles) if (tileWhy(out, n, x, y, z, land, road)) lost.push(['tile', FTILE[n].id]); else out.tiles.push([n, x, y]);
  for (const it of d.items) if (itemWhy(out, it.t, it.x, it.y, z, land, road)) lost.push(['item', it.t]); else out.items.push(it);
  return { out, lost };
}
const NONE = { tiles: [], items: [] };
// 내 저장의 꾸밈을 지금 장면에 다시 맞춘다 — 못 서는 것은 하나씩 back('tile' | 'item', id) 로(창고로 돌려준다). 다 놓아도 길이 안 막히면 하나씩 놓을 때도
// 안 막히니, 막힐 때만 놓을 때마다 길을 본다(길을 막는 그것만 돌아간다)
export function settleDeco(d, z, land, back) {
  let r = lay(d, z, land, false); if (shuts(NONE, r.out, land)) r = lay(d, z, land, true);
  if (back) for (const [kind, id] of r.lost) back(kind, id);
  return { ...r.out, more: d.more };
}
// 이웃이 보낸 꾸밈(fk · fo) — 길이가 안 맞는 글은 그 칸째, 모르는 번호 · 못 서는 것은 그 하나만 뺀다. 그래도 길이 막히면 막는 것을 모두 빼고
// 밟는 칸만 남긴다(놀러 온 사람이 갇히지 않게)
export function seenDeco(fk, fo, z, land) {
  const whole = (s, size) => (typeof s === 'string' && s.length % size === 0 ? s : '');
  const { out } = lay(decode(whole(fk, 3), whole(fo, 4)), z, land, false);
  return !shuts(NONE, out, land) ? out : { tiles: out.tiles.filter(([n]) => !FTILE[n].solid), items: [] };
}
// (x, y) 의 칸 꾸밈이 같은 종류 이웃과 이어지는 쪽 — 왼쪽 1 · 오른쪽 2 · 위 4 · 아래 8. 지도가 바뀔 때 한 번 센다(그리기마다 부르지 않는다)
export function joinMask(d, x, y) {
  const me = d.tiles.find((t) => t[1] === x && t[2] === y); let m = 0;
  if (me) for (const [n, a, b] of d.tiles) if (n === me[0]) {
    if (b === y) m |= a === x - 1 ? 1 : a === x + 1 ? 2 : 0;
    else if (a === x) m |= b === y - 1 ? 4 : b === y + 1 ? 8 : 0;
  }
  return m;
}
// 그 칸을 낀 두 줄 네 칸이 모두 같은 종류인 모서리 — 왼위 1 · 오른위 2 · 왼아래 4 · 오른아래 8. 담을 두 줄로 놓으면 윗면이 가운데까지 찬다
export function nookMask(d, x, y) {
  const me = d.tiles.find((t) => t[1] === x && t[2] === y), has = (a, b) => d.tiles.some((t) => t[0] === me[0] && t[1] === a && t[2] === b); let q = 0;
  if (me) [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([i, j], n) => { if (has(x + i, y) && has(x, y + j) && has(x + i, y + j)) q |= 1 << n; });
  return q;
}
