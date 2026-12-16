// Purpose: 텃밭마을 집 안 장면 — 방을 짓고, 놓인 가구의 그림 자리 · 그리기 · 빛을 맡는다.
import { G, rectG, rectSolid, Scene } from '../scenes.js';
import { inked } from '../art/kit.js';
import { furnSprite } from '../art/furniture.js';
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
// 놓인 가구의 몸이 세상 점 (wx, wy) 에 그려져 있나 — 꾸미기에서 누른 가구(feats/deco_house.js)와 마우스를 올린 테가 함께 쓴다
export function furnDrawn(it, wx, wy) { const [x, y] = furnSpot(it); return inked(furnSprite(it.t, it.r), Math.floor(wx) - x, Math.floor(wy) - y); }
// 벽에 건 것 · 깔개는 바닥에 바로 그리고, 단단한 가구는 그리는 목록 L 에 넣는다
export function drawRoom(ctx, house, L) {
  for (const it of house.items) { const f = FURN_BY[it.t]; if (f.layer !== 'solid') ctx.drawImage(furnSprite(it.t, it.r), ...furnSpot(it)); }
  for (const it of house.items) { const f = FURN_BY[it.t]; if (f.layer !== 'solid') continue; const [x, y] = furnSpot(it); L.push({ sy: (it.y + f.h) * 16 - 2, spr: furnSprite(it.t, it.r), x, y }); }
}
// 빛 나는 가구의 빛을 out 에 더한다
export function roomLights(house, out) {
  for (const it of house.items) if (FURN_BY[it.t].light) out.push([it.x * 16 + 8, it.y * 16 + 2, 44]);
}
