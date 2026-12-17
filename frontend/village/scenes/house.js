// Purpose: 텃밭마을 집 안 장면 — 방을 짓고, 놓인 가구의 그림 자리 · 그리기(키 큰 가구 뒤에 든 얼굴은 비쳐 보이게)와 켜 둘 빛 고르기를 맡는다.
import { G, rectG, rectSolid, Scene, SEE } from '../scenes.js';
import { inked } from '../art/kit.js';
import { furnLight, furnSprite } from '../art/furniture.js';
import { bodyBox, FURN_BY } from '../rules/house.js';
import { HOUSE_STAGES } from '../rules/stages.js';

// scenes.js 와 서로 들인다 — 그 이름은 이 파일의 맨 위(모듈이 읽히는 때)가 아니라 함수 안에서만 쓴다

// 단계 z 의 집 안
export function buildHouse(z = 0) {
  // 방 rm 위는 벽, 양옆 한 줄과 맨 아래 줄은 벽 옆면, 맨 아래 줄 가운데 문 dr 에 발판
  const st = HOUSE_STAGES[z], rm = st.room, dr = st.door, W = st.w, H = st.h;
  const sc = Scene('h', W, H, '집 안'); sc.z = z;
  sc.g.fill(G.FLOOR); rectG(sc, rm.x, 0, rm.w, rm.y, G.WALL);
  rectG(sc, 0, 0, 1, H, G.SIDE); rectG(sc, W - 1, 0, 1, H, G.SIDE); rectG(sc, rm.x, dr.y, rm.w, 1, G.SIDE); rectG(sc, dr.x, dr.y, dr.w, 1, G.MAT);
  rectSolid(sc, 0, 0, W, rm.y); rectSolid(sc, 0, 0, 1, H); rectSolid(sc, W - 1, 0, 1, H); rectSolid(sc, rm.x, dr.y, dr.x - rm.x, 1); rectSolid(sc, dr.x + dr.w, dr.y, rm.x + rm.w - dr.x - dr.w, 1);
  sc.exits.push({ x: dr.x, y: dr.y, w: dr.w, h: 1, to: 'farmDoor', label: '밖으로' });
  sc.indoor = true;
  return sc;
}

// 놓인 가구의 그림 왼쪽 위 점 — 몸 상자에서 테두리 한 점만큼 밖이다
export const furnSpot = (it) => { const b = bodyBox(it); return [b.x - 1, b.y - 1]; };
// 켜 둘 빛 — 놓인 것 가운데 빛나는 것(shines(it))을 장면 하나에 여덟까지, (y, x) 차례로 앞의 것부터. 저장 · 전송이 목록의 차례를 바꾸므로 놓은 차례로 고르면 주인과
// 이웃에게 켜진 등이 다르다. 넘는 것은 꺼진 그림으로 서고 빛을 내지 않는다
const LIT_MAX = 8;
export function litOf(items, shines) { return new Set(items.filter(shines).sort((a, b) => a.y - b.y || a.x - b.x).slice(0, LIT_MAX)); }
const roomLit = (house) => litOf(house.items, (it) => !!FURN_BY[it.t].light);
// 놓인 가구의 그림 — 빛나는 가구가 켠 것들(lit)에 안 들었으면 꺼진 그림. lit 이 없으면 켠 그림
const furnPic = (it, lit) => furnSprite(it.t, it.r, !!lit && !lit.has(it));
// 놓인 가구의 몸이 세상 점 (wx, wy) 에 그려져 있나
export function furnDrawn(it, wx, wy, lit) { const [x, y] = furnSpot(it); return inked(furnPic(it, lit), Math.floor(wx) - x, Math.floor(wy) - y); }
// 그 집에 지금 그려진 그림으로 보는 furnDrawn — 꾸미기에서 누른 가구와 마우스를 올린 테(feats/deco_house.js)가 함께 쓴다
export function drawnIn(house) { const lit = roomLit(house); return (it, wx, wy) => furnDrawn(it, wx, wy, lit); }
// 단단한 가구가 그리는 목록에 서는 물건 — 뒤에 사람의 얼굴이 들면 그 가구만 see 까지 옅어진다(draw.js hidesFace · seeAlpha). 목록은 프레임마다 새로 짓지만
// 지금 진하기(fade)는 가구가 기억해야 서서히 옅어지므로 가구마다 한 물건을 두고 자리 · 그림만 고쳐 쓴다. 키가 낮은 가구는 얼굴이 그림 위로 나와 옅어질 일이 없다
const STAND = new WeakMap();
function standOf(it, f, lit) {
  let o = STAND.get(it); if (!o) STAND.set(it, (o = { see: SEE, fade: 1 }));
  const [x, y] = furnSpot(it); o.sy = (it.y + f.h) * 16 - 2; o.spr = furnPic(it, lit); o.x = x; o.y = y; return o;
}
// 벽에 건 것 · 깔개는 바닥에 바로 그리고, 단단한 가구는 그리는 목록 L 에 넣는다
export function drawRoom(ctx, house, L) {
  const lit = roomLit(house);
  for (const it of house.items) { const f = FURN_BY[it.t]; if (f.layer !== 'solid') ctx.drawImage(furnPic(it, lit), ...furnSpot(it)); }
  for (const it of house.items) { const f = FURN_BY[it.t]; if (f.layer === 'solid') L.push(standOf(it, f, lit)); }
}
// 켠 가구의 빛을 out 에 더한다 — 자리와 반지름은 그림 안 불꽃 · 갓에서(furnLight)
export function roomLights(house, out) {
  for (const it of roomLit(house)) { const [dx, dy, r] = furnLight(it.t, it.r); out.push([it.x * 16 + dx, it.y * 16 + dy, r]); }
}
