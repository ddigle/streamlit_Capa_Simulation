// Purpose: 텃밭마을 농장 장면 — 농장을 짓고(집 바깥 · 출하 상자 · 밭 울타리 · 테두리 나무 · 흩뿌린 것) 밭 흙 · 작물 · 울타리를 그린다.
import { ART } from '../state.js';
import { borderTrees, bush, ellG, fence, G, inb, lamp, obj, rectG, rectSolid, Scene, scatter, sprinkleFlowers, viewedFarm } from '../scenes.js';
import { fenceSprite, SIZE } from '../art/objects.js';
import { FIELD, FH, FW, tCrop, tTill, tStage, tWet, ripe } from '../rules/farm.js';
import { FARM_STAGES, FARM_WAYS } from '../rules/stages.js';

// scenes.js 와 서로 들인다 — 그 이름은 이 파일의 맨 위(모듈이 읽히는 때)가 아니라 함수 안에서만 쓴다

export function buildFarm() {
  // 밭 F 는 울타리 한 줄이 둘러싸고, 마을 쪽 출구 줄(gate)에서 밭 울타리 틈까지 길이 난다
  const st = FARM_STAGES[0], F = st.field, gate = FARM_WAYS.toVillage, door = FARM_WAYS.toHouse;
  const sc = Scene('f', st.w, st.h, '농장');
  rectG(sc, F.x, F.y, F.w, F.h, G.FIELD);
  rectG(sc, 0, gate.y, F.x - 1, gate.h, G.PATH); rectG(sc, 5, 7, 2, 3, G.PATH);
  ellG(sc, 4.5, 15.6, 3.4, 2.4, G.WATER);
  obj(sc, { spr: ART.house, x: 3 * 16 - 1, y: 7 * 16 + 9 - SIZE.house[1], sy: 7 * 16 - 1, kind: 'house', sh: [6 * 16, 7 * 16, 46, 3] });
  rectSolid(sc, 3, 2, 6, 5); sc.solid[door.y * sc.w + door.x] = 0;
  sc.lights.push([3 * 16 + 19, 2 * 16 + 58, 30], [3 * 16 + 71, 2 * 16 + 58, 30]);
  obj(sc, { spr: ART.bin, x: 9 * 16 - 5, y: 7 * 16 - 21, sy: 7 * 16 - 2, sh: [9 * 16 + 8, 7 * 16 - 2, 11, 2] });
  rectSolid(sc, 9, 6, 1, 1);
  sc.acts.push({ kind: 'bin', x: 9, y: 6, w: 1, h: 1, label: '출하 상자' });
  for (let x = F.x - 1; x <= F.x + F.w; x++) { fence(sc, x, F.y - 1); fence(sc, x, F.y + F.h); }
  for (let y = F.y; y < F.y + F.h; y++) { fence(sc, F.x + F.w, y); if (y < gate.y || y >= gate.y + gate.h) fence(sc, F.x - 1, y); }
  sc.exits.push({ ...gate, to: 'village', label: '마을로' });
  sc.exits.push({ ...door, to: 'house', label: '집 안으로' });
  lamp(sc, 7, 8, 40);
  for (const [x, y] of [[2, 7], [9, 3], [10, 4]]) bush(sc, x, y);
  borderTrees(sc, 3, gate);
  scatter(sc, 9, 10, (x, y) => (x >= 1 && x <= 11 && y >= 1 && y <= 12) || (x >= F.x - 2 && x <= F.x + F.w + 1 && y >= F.y - 2 && y <= F.y + F.h + 1));
  sprinkleFlowers(sc, 13, 0.05);
  return sc;
}

// 밭 흙은 바닥에 바로 그리고, 작물 · 울타리는 그리는 목록 L 에(울타리 그림자는 shadows 에) 이 차례로 넣는다. rain 이면 간 땅이 모두 젖어 보인다
export function drawFarm(ctx, sc, L, shadows, rain) {
  const farm = viewedFarm();
  if (farm) for (let j = 0; j < FH; j++) for (let i = 0; i < FW; i++) {
    const v = farm[j * FW + i]; if (!tTill(v)) continue; const px = (FIELD.x + i) * 16, py = (FIELD.y + j) * 16;
    ctx.drawImage(ART.soil[tWet(v) || rain ? 1 : 0], px, py);
    const c = tCrop(v); if (c >= 0) L.push({ sy: py + 13, spr: ART.crop[c][tStage(v)], x: px - 1, y: py - 18, glow: ripe(v) });
  }
  for (let ty = 0; ty < sc.h; ty++) for (let tx = 0; tx < sc.w; tx++) if (sc.fence[ty * sc.w + tx]) {
    const f = (dx, dy) => inb(sc, tx + dx, ty + dy) && sc.fence[(ty + dy) * sc.w + tx + dx];
    const m = (f(-1, 0) ? 1 : 0) | (f(1, 0) ? 2 : 0) | (f(0, -1) ? 4 : 0) | (f(0, 1) ? 8 : 0);
    L.push({ sy: ty * 16 + 12, spr: fenceSprite(m), x: tx * 16 - 1, y: ty * 16 + 17 - SIZE.fence[1] }); shadows.push([tx * 16 + 8, ty * 16 + 14, 3, 1]);
  }
}
