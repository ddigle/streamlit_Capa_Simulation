// Purpose: 집 규칙 — 벽지 · 바닥 · 가구 표(앉는 자리 포함) · 집 부호 · 단계마다 놓기 규칙 · 그림 상자 · 누른 가구 찾기 · 든 가구가 놓일 칸 · 부딪힘 칸 · 기본 집(순수 — DOM · 캔버스 · 다리 0).
import { PAL } from '../palette.js';
import { B64, clamp } from '../base.js';
import { HOUSE_STAGES } from './stages.js';

// FLOORS · WALLS · FURN 은 앞 판(꾸미기를 늘리기 전)이 아는 몫이다 — 저장의 옛 자리 · 이웃에게 보내는 ho 에는 이 번호만 싣는다(rules/wide.js 가 나눈다).
// *_ALL 은 이 판의 표 전부다. 번호가 곧 부호라 끝에만 덧붙인다. old 는 앞 판에 대신 보일 가까운 번호(0 ~ 3)
export const FLOORS = [{ n: '밝은 나무', c: PAL.tan07, old: 0 }, { n: '체크 타일', c: PAL.cream05, old: 1 }, { n: '짙은 나무', c: PAL.brown22, old: 2 }, { n: '분홍 카펫', c: PAL.pink03, old: 3 }];
export const WALLS = [{ n: '크림 꽃무늬', c: PAL.cream06, old: 0 }, { n: '민트 줄무늬', c: PAL.green23, old: 1 }, { n: '나무 판자', c: PAL.wood, old: 2 }, { n: '하늘 물방울', c: PAL.blue23, old: 3 }];
export const FLOORS_ALL = [...FLOORS, { n: '하얀 나무', c: PAL.cream12, old: 0 }, { n: '하늘 타일', c: PAL.blue28, old: 1 }, { n: '빗살 나무', c: PAL.brown36, old: 2 }, { n: '초록 카펫', c: PAL.green14, old: 3 }];
export const WALLS_ALL = [...WALLS, { n: '분홍 잔꽃', c: PAL.pink08, old: 0 }, { n: '연두 세로줄', c: PAL.green21, old: 1 }, { n: '붉은 벽돌', c: PAL.brown39, old: 2 }, { n: '밤하늘 별', c: PAL.blue01, old: 3 }];
// w · h 는 바닥 칸 수, up 은 칸 위로 솟는 높이(px), layer 는 solid(부딪힘) · floor(밟고 다님) · wall(벽에 걺 — 벽 한 줄이라 h 는 1).
// kind 는 고르는 갈래(bed 침실 · living 거실 · kitchen 부엌 · wall 벽 · floor 바닥 · light 빛), light 는 밤에 빛남.
// seat 는 앉는 자리 [[가구 안 dx, dy, 보는 쪽(0 아래 · 2 왼쪽 · 3 오른쪽)]] — 자리 표는 rules/pose.js 의 houseSeats
export const FURN = [
  { id: 'bed', n: '침대', w: 2, h: 2, up: 14, price: 120, layer: 'solid', kind: 'bed' },
  { id: 'table', n: '탁자', w: 2, h: 1, up: 8, price: 60, layer: 'solid', kind: 'kitchen' },
  { id: 'chair', n: '의자', w: 1, h: 1, up: 12, price: 25, layer: 'solid', kind: 'living', seat: [[0, 0, 0]] },
  { id: 'plant', n: '화분', w: 1, h: 1, up: 18, price: 30, layer: 'solid', kind: 'living' },
  { id: 'shelf', n: '책장', w: 2, h: 1, up: 20, price: 80, layer: 'solid', kind: 'living' },
  { id: 'rug', n: '러그', w: 3, h: 2, up: 0, price: 50, layer: 'floor', kind: 'floor' },
  { id: 'lamp', n: '스탠드', w: 1, h: 1, up: 20, price: 40, layer: 'solid', kind: 'light', light: 1 },
  { id: 'sofa', n: '소파', w: 2, h: 1, up: 12, price: 100, layer: 'solid', kind: 'living', seat: [[0, 0, 0], [1, 0, 0]] },
  { id: 'frame', n: '그림 액자', w: 1, h: 1, up: 8, price: 35, layer: 'wall', kind: 'wall' },
  { id: 'teddy', n: '곰 인형', w: 1, h: 1, up: 6, price: 20, layer: 'solid', kind: 'bed' },
  { id: 'bowl', n: '어항', w: 1, h: 1, up: 12, price: 70, layer: 'solid', kind: 'living' },
  { id: 'clock', n: '벽시계', w: 1, h: 1, up: 8, price: 45, layer: 'wall', kind: 'wall' },
];
export const FURN_ALL = [...FURN,
  { id: 'bunk', n: '이층 침대', w: 2, h: 2, up: 20, price: 520, layer: 'solid', kind: 'bed' },
  { id: 'nightstand', n: '등 놓인 협탁', w: 1, h: 1, up: 12, price: 160, layer: 'solid', kind: 'bed', light: 1 },
  { id: 'closet', n: '옷장', w: 2, h: 1, up: 22, price: 420, layer: 'solid', kind: 'bed' },
  { id: 'dresser', n: '화장대', w: 2, h: 1, up: 18, price: 380, layer: 'solid', kind: 'bed' },
  { id: 'armchair', n: '안락의자', w: 1, h: 1, up: 12, price: 240, layer: 'solid', kind: 'living', seat: [[0, 0, 0]] },
  { id: 'fireplace', n: '벽난로', w: 2, h: 1, up: 22, price: 1500, layer: 'solid', kind: 'living', light: 1 },
  { id: 'cabinet', n: '큰 장식장', w: 3, h: 1, up: 22, price: 1200, layer: 'solid', kind: 'living' },
  { id: 'gramophone', n: '축음기', w: 1, h: 1, up: 14, price: 450, layer: 'solid', kind: 'living' },
  { id: 'sink', n: '싱크대', w: 2, h: 1, up: 10, price: 340, layer: 'solid', kind: 'kitchen' },
  { id: 'cooktop', n: '가스레인지', w: 1, h: 1, up: 10, price: 300, layer: 'solid', kind: 'kitchen' },
  { id: 'fridge', n: '냉장고', w: 1, h: 1, up: 20, price: 600, layer: 'solid', kind: 'kitchen' },
  { id: 'dining_chair', n: '식탁 의자', w: 1, h: 1, up: 12, price: 100, layer: 'solid', kind: 'kitchen', seat: [[0, 0, 0]] },
  { id: 'curtain', n: '커튼 창', w: 2, h: 1, up: 10, price: 260, layer: 'wall', kind: 'wall' },
  { id: 'mirror', n: '벽거울', w: 1, h: 1, up: 9, price: 180, layer: 'wall', kind: 'wall' },
  { id: 'wreath', n: '꽃 화환', w: 1, h: 1, up: 7, price: 140, layer: 'wall', kind: 'wall' },
  { id: 'string_lights', n: '줄 전구', w: 2, h: 1, up: 8, price: 220, layer: 'wall', kind: 'wall', light: 1 },
  { id: 'round_rug', n: '둥근 러그', w: 2, h: 2, up: 0, price: 120, layer: 'floor', kind: 'floor' },
  { id: 'runner', n: '긴 깔개', w: 4, h: 1, up: 0, price: 130, layer: 'floor', kind: 'floor' },
  { id: 'checker_mat', n: '체크 깔개', w: 2, h: 2, up: 0, price: 150, layer: 'floor', kind: 'floor' },
  { id: 'big_rug', n: '큰 러그', w: 4, h: 3, up: 0, price: 360, layer: 'floor', kind: 'floor' },
  { id: 'moon_lamp', n: '달 조명', w: 1, h: 1, up: 8, price: 280, layer: 'solid', kind: 'light', light: 1 },
  { id: 'paper_lamp', n: '종이 등', w: 1, h: 1, up: 12, price: 200, layer: 'solid', kind: 'light', light: 1 },
  { id: 'candles', n: '촛대', w: 1, h: 1, up: 10, price: 150, layer: 'solid', kind: 'light', light: 1 },
  { id: 'wall_lamp', n: '벽등', w: 1, h: 1, up: 8, price: 170, layer: 'wall', kind: 'light', light: 1 },
];
// 가구 id 로 찾는 표 — i 는 FURN_ALL 차례(부호의 가구 번호)
export const FURN_BY = Object.fromEntries(FURN_ALL.map((f, i) => [f.id, Object.assign(f, { i })]));
// 단계 z 의 집 하나에 둘 수 있는 가구 수 — 놓기 · 보내기 · 받기 · 저장 모두 이 한 값을 쓴다. HOUSE_MAX 는 단계 0
export const houseMax = (z) => HOUSE_STAGES[z].max;
export const HOUSE_MAX = houseMax(0);
export function encHouse(h) { return B64[h.w] + B64[h.f] + h.items.map((it) => B64[FURN_BY[it.t].i] + B64[it.x] + B64[it.y] + B64[it.r]).join(''); }
// 단계 z 의 놓기 규칙(방 안 · 같은 층 겹침 · 문 앞 · 개수)을 하나씩 다시 적용해 통과한 것만 남긴다. 떨어진 것은 drop 으로.
export function settleItems(list, drop, z = 0) {
  const house = { items: [] };
  for (const it of list) {
    if (house.items.length < houseMax(z) && canPlace(house, it.t, it.x, it.y, null, null, z)) house.items.push(it); else if (drop) drop(it);
  }
  return house.items;
}
// 남이 보낸 집 모습(옛 자리 ho — 앞 판이 아는 몫)은 믿지 않는다. 꼴(길이 · 글자 · 칸 · 방향)이 틀리면 통째로 버리고, 꼴이 맞으면 모르는 번호는 그 하나만
// (벽지 · 바닥은 0, 가구는 뺌 — 표를 늘린 뒤 판의 집이 사라지지 않게), 규칙에 안 맞는 가구도 그것만 뺀다.
export function decHouse(s) {
  if (typeof s !== 'string' || s.length < 2 || (s.length - 2) % 4 || s.length > 2 + 4 * HOUSE_MAX) return null;
  const w = B64.indexOf(s[0]), f = B64.indexOf(s[1]), { w: W, h: H } = HOUSE_STAGES[0];
  if (w < 0 || f < 0) return null;
  const items = [];
  for (let k = 2; k < s.length; k += 4) {
    const t = B64.indexOf(s[k]), x = B64.indexOf(s[k + 1]), y = B64.indexOf(s[k + 2]), r = B64.indexOf(s[k + 3]);
    if (t < 0 || x < 0 || x >= W || y < 0 || y >= H || (r !== 0 && r !== 1)) return null;
    if (t < FURN.length) items.push({ t: FURN[t].id, x, y, r });
  }
  return { w: w < WALLS.length ? w : 0, f: f < FLOORS.length ? f : 0, items: settleItems(items) };
}
function inRoom(f, x, y, room) {
  if (f.layer === 'wall') return y === room.y - 1 && x >= room.x && x + f.w <= room.x + room.w;
  return x >= room.x && y >= room.y && x + f.w <= room.x + room.w && y + f.h <= room.y + room.h;
}
// 문 앞 칸 — 단단한 가구를 두지 않아 늘 비어 있다(들어오면 첫 칸에 선다). DOOR_FRONT 는 단계 0
const FRONTS = HOUSE_STAGES.map(({ door }) => Array.from({ length: door.w }, (_, i) => [door.x + i, door.y - 1]));
export const doorFront = (z) => FRONTS[z];
export const DOOR_FRONT = doorFront(0);
export function canPlace(house, id, x, y, skip, pbox, z = 0) {
  const f = Object.prototype.hasOwnProperty.call(FURN_BY, id) ? FURN_BY[id] : null; if (!f || !inRoom(f, x, y, HOUSE_STAGES[z].room)) return false;
  const hit = (ax, ay, aw, ah, bx, by, bw, bh) => ax < bx + bw && bx < ax + aw && ay < by + bh && by < ay + ah;
  for (const it of house.items) {
    if (it === skip) continue; const g = FURN_BY[it.t];
    if (g.layer === f.layer && hit(x, y, f.w, f.h, it.x, it.y, g.w, g.h)) return false;
  }
  if (f.layer === 'solid') {
    for (const [dx, dy] of doorFront(z)) if (hit(x, y, f.w, f.h, dx, dy, 1, 1)) return false;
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
// 방바닥을 눌렀으면 몸이 벽에 걸리지 않게 단계 z 의 방 안으로 민다. grip 이 없으면(창고에서 꺼냄 · 글쇠로 집음) 누른 칸이 그대로 왼쪽 위 칸이다
export function holdTile(id, wx, wy, grip, z = 0) {
  const f = FURN_BY[id], rm = HOUSE_STAGES[z].room, cell = (v) => Math.floor(v / 16), tx = cell(wx), ty = cell(wy); if (!grip) return [tx, ty];
  const x = cell(wx - grip[0] + 8), y = cell(wy - grip[1] + 8);
  if (f.layer === 'wall' || tx < rm.x || ty < rm.y || tx >= rm.x + rm.w || ty >= rm.y + rm.h) return [x, y];
  return [clamp(x, rm.x, rm.x + rm.w - f.w), clamp(y, rm.y, rm.y + rm.h - f.h)];
}
// 단단한 가구가 막는 칸 — 칸 번호는 y × 단계 z 장면의 폭 + x
export function houseSolid(house, z = 0) {
  const s = new Set(), W = HOUSE_STAGES[z].w;
  for (const it of house.items) { const f = FURN_BY[it.t]; if (f.layer !== 'solid') continue; for (let j = 0; j < f.h; j++) for (let i = 0; i < f.w; i++) s.add((it.y + j) * W + it.x + i); }
  return s;
}
export function defaultHouse() {
  return { w: 0, f: 0, items: [
    { t: 'rug', x: 4, y: 4, r: 0 }, { t: 'bed', x: 8, y: 2, r: 0 }, { t: 'shelf', x: 1, y: 2, r: 0 }, { t: 'table', x: 4, y: 5, r: 0 },
    { t: 'chair', x: 6, y: 5, r: 1 }, { t: 'lamp', x: 7, y: 2, r: 0 }, { t: 'sofa', x: 1, y: 7, r: 0 }, { t: 'frame', x: 3, y: 1, r: 0 }, { t: 'plant', x: 10, y: 7, r: 0 },
  ] };
}
