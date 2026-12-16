// Purpose: 집 규칙 — 벽지 · 바닥 · 가구 표(앉는 자리 포함) · 집 부호 · 놓기 규칙 · 그림 상자 · 누른 가구 찾기 · 든 가구가 놓일 칸 · 부딪힘 칸 · 기본 집(순수 — DOM · 캔버스 · 다리 0).
import { PAL } from '../palette.js';
import { B64, clamp } from '../base.js';
import { HOUSE_STAGES } from './stages.js';

export const FLOORS = [{ n: '밝은 나무', c: PAL.tan07 }, { n: '체크 타일', c: PAL.cream05 }, { n: '짙은 나무', c: PAL.brown22 }, { n: '분홍 카펫', c: PAL.pink03 }];
export const WALLS = [{ n: '크림 꽃무늬', c: PAL.cream06 }, { n: '민트 줄무늬', c: PAL.green23 }, { n: '나무 판자', c: PAL.wood }, { n: '하늘 물방울', c: PAL.blue23 }];
// w · h 는 바닥 칸 수, up 은 칸 위로 솟는 높이(px), layer 는 solid(부딪힘) · floor(밟고 다님) · wall(벽에 걺).
// seat 는 앉는 자리 [[가구 안 dx, dy, 보는 쪽(0 아래 · 2 왼쪽 · 3 오른쪽)]] — 자리 표는 rules/pose.js 의 houseSeats
export const FURN = [
  { id: 'bed', n: '침대', w: 2, h: 2, up: 6, price: 120, layer: 'solid' },
  { id: 'table', n: '탁자', w: 2, h: 1, up: 6, price: 60, layer: 'solid' },
  { id: 'chair', n: '의자', w: 1, h: 1, up: 8, price: 25, layer: 'solid', seat: [[0, 0, 0]] },
  { id: 'plant', n: '화분', w: 1, h: 1, up: 12, price: 30, layer: 'solid' },
  { id: 'shelf', n: '책장', w: 2, h: 1, up: 18, price: 80, layer: 'solid' },
  { id: 'rug', n: '러그', w: 3, h: 2, up: 0, price: 50, layer: 'floor' },
  { id: 'lamp', n: '스탠드', w: 1, h: 1, up: 14, price: 40, layer: 'solid', light: 1 },
  { id: 'sofa', n: '소파', w: 2, h: 1, up: 9, price: 100, layer: 'solid', seat: [[0, 0, 0], [1, 0, 0]] },
  { id: 'frame', n: '그림 액자', w: 1, h: 1, up: 0, price: 35, layer: 'wall' },
  { id: 'teddy', n: '곰 인형', w: 1, h: 1, up: 4, price: 20, layer: 'solid' },
  { id: 'bowl', n: '어항', w: 1, h: 1, up: 10, price: 70, layer: 'solid' },
  { id: 'clock', n: '벽시계', w: 1, h: 1, up: 0, price: 45, layer: 'wall' },
];
export const FURN_BY = Object.fromEntries(FURN.map((f, i) => [f.id, Object.assign(f, { i })]));
const HOUSE = HOUSE_STAGES[0], ROOM = HOUSE.room;
// 집 하나에 둘 수 있는 가구 수 — 놓기 · 보내기 · 받기 · 저장 모두 이 한 값을 쓴다
export const HOUSE_MAX = HOUSE.max;
export function encHouse(h) { return B64[h.w] + B64[h.f] + h.items.map((it) => B64[FURN_BY[it.t].i] + B64[it.x] + B64[it.y] + B64[it.r]).join(''); }
// 놓기 규칙(방 안 · 같은 층 겹침 · 문 앞 · 개수)을 하나씩 다시 적용해 통과한 것만 남긴다. 떨어진 것은 drop 으로.
export function settleItems(list, drop) {
  const house = { items: [] };
  for (const it of list) {
    if (house.items.length < HOUSE_MAX && canPlace(house, it.t, it.x, it.y)) house.items.push(it); else if (drop) drop(it);
  }
  return house.items;
}
// 남이 보낸 집 모습은 믿지 않는다 — 꼴이 틀리면 통째로 버리고, 꼴이 맞으면 규칙에 안 맞는 가구만 뺀다.
export function decHouse(s) {
  if (typeof s !== 'string' || s.length < 2 || (s.length - 2) % 4 || s.length > 2 + 4 * HOUSE_MAX) return null;
  const w = B64.indexOf(s[0]), f = B64.indexOf(s[1]);
  if (w < 0 || w >= WALLS.length || f < 0 || f >= FLOORS.length) return null;
  const items = [];
  for (let k = 2; k < s.length; k += 4) {
    const t = B64.indexOf(s[k]), x = B64.indexOf(s[k + 1]), y = B64.indexOf(s[k + 2]), r = B64.indexOf(s[k + 3]);
    if (t < 0 || t >= FURN.length || x < 0 || x >= HOUSE.w || y < 0 || y >= HOUSE.h || (r !== 0 && r !== 1)) return null;
    items.push({ t: FURN[t].id, x, y, r });
  }
  return { w, f, items: settleItems(items) };
}
function inRoom(f, x, y) {
  if (f.layer === 'wall') return y === ROOM.y - 1 && x >= ROOM.x && x + f.w <= ROOM.x + ROOM.w;
  return x >= ROOM.x && y >= ROOM.y && x + f.w <= ROOM.x + ROOM.w && y + f.h <= ROOM.y + ROOM.h;
}
// 문 앞 칸 — 단단한 가구를 두지 않아 늘 비어 있다(들어오면 첫 칸에 선다)
export const DOOR_FRONT = Array.from({ length: HOUSE.door.w }, (_, i) => [HOUSE.door.x + i, HOUSE.door.y - 1]);
export function canPlace(house, id, x, y, skip, pbox) {
  const f = Object.prototype.hasOwnProperty.call(FURN_BY, id) ? FURN_BY[id] : null; if (!f || !inRoom(f, x, y)) return false;
  const hit = (ax, ay, aw, ah, bx, by, bw, bh) => ax < bx + bw && bx < ax + aw && ay < by + bh && by < ay + ah;
  for (const it of house.items) {
    if (it === skip) continue; const g = FURN_BY[it.t];
    if (g.layer === f.layer && hit(x, y, f.w, f.h, it.x, it.y, g.w, g.h)) return false;
  }
  if (f.layer === 'solid') {
    for (const [dx, dy] of DOOR_FRONT) if (hit(x, y, f.w, f.h, dx, dy, 1, 1)) return false;
    if (pbox) for (const [px, py] of pbox) if (hit(x, y, f.w, f.h, px, py, 1, 1)) return false;
  }
  return true;
}
// 놓인 가구의 몸 상자(세상 점, 둘레 테두리 한 점은 뺀 크기) — 바닥 칸에서 up 만큼 위로 솟는다. 그리기 · 누르기 · 마우스를 올린 테가 이 한 자리를 쓴다
export function bodyBox(it) { const f = FURN_BY[it.t]; return { x: it.x * 16, y: it.y * 16 - f.up, w: f.w * 16, h: f.h * 16 + f.up }; }
// 켜 차례 — 단단한 것 · 벽에 건 것 · 깔개. 한 칸에 켜마다 하나씩 겹쳐 놓인다
const LAYERS = ['solid', 'wall', 'floor'];
const onTile = (it, f, tx, ty) => tx >= it.x && tx < it.x + f.w && ty >= it.y && ty < it.y + f.h;
// 칸 (tx, ty) 의 가구 — 글쇠로 앞 칸을 집을 때
export function itemAt(house, tx, ty) {
  for (const layer of LAYERS) for (let k = house.items.length - 1; k >= 0; k--) {
    const it = house.items[k], f = FURN_BY[it.t]; if (f.layer === layer && onTile(it, f, tx, ty)) return it;
  }
  return null;
}
// 누른 세상 점 (wx, wy) 의 가구 — 켜마다 그 점에 몸이 그려진(drawn(it, wx, wy) — 투명한 점은 거짓) 것을 먼저, 없으면 그 칸에 놓인 것을 고른다. 몸이 겹치면
// 앞에 그려진 것 — 단단한 것은 밑동 줄이 아래인 것, 같은 줄과 벽 · 깔개는 목록에서 뒤에 든 것(그리기와 같은 차례). 칸도 켜마다 보므로 깔개 위 의자의 다리 사이를 눌러도 의자다.
// by 는 가구 표 — 같은 꼴(w · h · layer)의 다른 표를 줄 수 있다
export function pickItem(house, wx, wy, drawn, by = FURN_BY) {
  const tx = Math.floor(wx / 16), ty = Math.floor(wy / 16), foot = (it) => (by[it.t].layer === 'solid' ? it.y + by[it.t].h : 0);
  for (const layer of LAYERS) {
    let body = null, tile = null;
    for (const it of house.items) {
      const f = by[it.t]; if (f.layer !== layer) continue;
      if ((!body || foot(it) >= foot(body)) && drawn(it, wx, wy)) body = it;
      if (onTile(it, f, tx, ty)) tile = it;
    }
    if (body || tile) return body || tile;
  }
  return null;
}
// 든 가구 id 로 세상 점 (wx, wy) 를 눌렀을 때 놓일 왼쪽 위 칸 — 집은 점 grip(가구의 왼쪽 위 칸 모서리에서 잰 [dx, dy])이 누른 점에 오게 가장 가까운 칸으로 맞추고,
// 방바닥을 눌렀으면 몸이 벽에 걸리지 않게 방 안으로 민다. grip 이 없으면(창고에서 꺼냄 · 글쇠로 집음) 누른 칸이 그대로 왼쪽 위 칸이다
export function holdTile(id, wx, wy, grip) {
  const f = FURN_BY[id], cell = (v) => Math.floor(v / 16), tx = cell(wx), ty = cell(wy); if (!grip) return [tx, ty];
  const x = cell(wx - grip[0] + 8), y = cell(wy - grip[1] + 8);
  if (f.layer === 'wall' || tx < ROOM.x || ty < ROOM.y || tx >= ROOM.x + ROOM.w || ty >= ROOM.y + ROOM.h) return [x, y];
  return [clamp(x, ROOM.x, ROOM.x + ROOM.w - f.w), clamp(y, ROOM.y, ROOM.y + ROOM.h - f.h)];
}
export function houseSolid(house) {
  const s = new Set();
  for (const it of house.items) { const f = FURN_BY[it.t]; if (f.layer !== 'solid') continue; for (let j = 0; j < f.h; j++) for (let i = 0; i < f.w; i++) s.add((it.y + j) * HOUSE.w + it.x + i); }
  return s;
}
export function defaultHouse() {
  return { w: 0, f: 0, items: [
    { t: 'rug', x: 4, y: 4, r: 0 }, { t: 'bed', x: 8, y: 2, r: 0 }, { t: 'shelf', x: 1, y: 2, r: 0 }, { t: 'table', x: 4, y: 5, r: 0 },
    { t: 'chair', x: 6, y: 5, r: 1 }, { t: 'lamp', x: 7, y: 2, r: 0 }, { t: 'sofa', x: 1, y: 7, r: 0 }, { t: 'frame', x: 3, y: 1, r: 0 }, { t: 'plant', x: 10, y: 7, r: 0 },
  ] };
}
