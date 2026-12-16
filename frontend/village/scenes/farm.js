// Purpose: 텃밭마을 농장 장면 — 단계마다 농장을 짓고(집 바깥 · 출하 상자 · 밭 울타리 · 테두리 나무 · 흩뿌린 것) 밭 흙 · 작물 · 울타리를 그리고, 주인의 집 단계에 맞춘 집 그림 · 빛과 꾸밈이 묻는 땅 표를 낸다.
import { ART, S } from '../state.js';
import { borderTrees, bush, ellG, fence, G, inb, lamp, landShut, obj, onExit, placeOf, rectG, rectSolid, Scene, scatter, SEE, sprinkleFlowers, viewedFarm, viewedHouse } from '../scenes.js';
import { fenceSprite, houseSprite, HOUSE_LIGHTS, HOUSE_SIZE, SIZE } from '../art/objects.js';
import { fieldOf, tCrop, tTill, tStage, tWet, ripe } from '../rules/farm.js';
import { inPens, pens, TROUGH } from '../rules/herd.js';
import { FARM_STAGES, FARM_WAYS } from '../rules/stages.js';

// scenes.js 와 서로 들인다 — 그 이름은 이 파일의 맨 위(모듈이 읽히는 때)가 아니라 함수 안에서만 쓴다

// 처음부터 서 있는 등 · 덤불 [갈래, x, y, 그 단계에만] — 줄 번호가 곧 옮긴 것을 적는 번호라 끝에만 덧붙인다. 앞 넷은 세 단계 모두에 서고, 뒤 넷은 흩뿌린 덤불이 실제로
// 선 자리라 그 단계에만 있다(buildFarm 의 scatter 가 세운다)
export const START = [['lamp', 7, 8], ['bush', 2, 7], ['bush', 9, 3], ['bush', 10, 4], ['bush', 13, 2, 0], ['bush', 29, 6, 1], ['bush', 28, 12, 1], ['bush', 32, 7, 2]];

// 단계 z 의 농장 — 넓힌 것은 오른쪽 · 아래로만 커져 집 · 출구 · 연못이 제자리다
export function buildFarm(z = 0) {
  // 밭 F 는 울타리 한 줄이 둘러싸고, 마을 쪽 출구 줄(gate)에서 밭 울타리 틈까지 길이 난다
  const st = FARM_STAGES[z], F = st.field, gate = FARM_WAYS.toVillage, door = FARM_WAYS.toHouse;
  const sc = Scene('f', st.w, st.h, '농장'); sc.z = z;
  rectG(sc, F.x, F.y, F.w, F.h, G.FIELD);
  rectG(sc, 0, gate.y, F.x - 1, gate.h, G.PATH); rectG(sc, 5, 7, 2, 3, G.PATH);
  ellG(sc, 4.5, 15.6, 3.4, 2.4, G.WATER);
  const home = obj(sc, { spr: ART.house, x: 3 * 16 - 1, y: 7 * 16 + 9 - SIZE.house[1], sy: 7 * 16 - 1, kind: 'house', sh: [6 * 16, 7 * 16, 46, 3] });
  rectSolid(sc, 3, 2, 6, 5); sc.solid[door.y * sc.w + door.x] = 0;
  home.lights = HOUSE_LIGHTS[0].map(atHome); sc.lights.push(...home.lights);
  obj(sc, { spr: ART.bin, x: 9 * 16 - 5, y: 7 * 16 - 21, sy: 7 * 16 - 2, sh: [9 * 16 + 8, 7 * 16 - 2, 11, 2], at: 6 * sc.w + 9 });
  rectSolid(sc, 9, 6, 1, 1);
  sc.acts.push({ kind: 'bin', x: 9, y: 6, w: 1, h: 1, label: '출하 상자' });
  for (let x = F.x - 1; x <= F.x + F.w; x++) { fence(sc, x, F.y - 1); fence(sc, x, F.y + F.h); }
  for (let y = F.y; y < F.y + F.h; y++) { fence(sc, F.x + F.w, y); if (y < gate.y || y >= gate.y + gate.h) fence(sc, F.x - 1, y); }
  sc.exits.push({ ...gate, to: 'village', label: '마을로' });
  sc.exits.push({ ...door, to: 'house', label: '집 안으로' });
  for (const [k, x, y, only] of START) if (only === undefined) { if (k === 'lamp') lamp(sc, x, y, 40); else bush(sc, x, y); }
  borderTrees(sc, 3, gate);
  // 넓힌 농장의 북쪽 띠(우리가 설 자리)에는 흩뿌리지 않는다
  scatter(sc, 9, 10, (x, y) => (z > 0 && x >= 11 && y >= 1 && y <= 5) || (x >= 1 && x <= 11 && y >= 1 && y <= 12) || (x >= F.x - 2 && x <= F.x + F.w + 1 && y >= F.y - 2 && y <= F.y + F.h + 1));
  sprinkleFlowers(sc, 13, 0.05);
  return sc;
}

// 집 첫 칸 (3, 2) 에서 잰 빛 → 세상 점
const atHome = ([x, y, r]) => [3 * 16 + x, 2 * 16 + y, r];
// 농장의 집 바깥은 농장 단계가 아니라 주인의 집 단계다 — 장면에는 처음 집과 그 창 빛 두 줄을 두고, 그릴 때 그 단계의 그림과 빛으로 갈아 낀다. 그림은 아래 끝을
// 맞춰 위로만 커진다. 2단계는 지붕이 집 뒤에 선 사람의 얼굴까지 덮어 비쳐 그린다
const homeStage = () => { const h = viewedHouse(); return (h && h.z) || 0; }, FRONTS = []; // 단계마다 한 번 짓는다 — 집 자리는 세 농장이 같다
export function homeFront(o) {
  const z = homeStage(); if (!z) return o;
  return FRONTS[z] || (FRONTS[z] = { ...o, spr: houseSprite(z), y: o.y + SIZE.house[1] - HOUSE_SIZE[z][1], ...(z > 1 && { see: SEE, fade: 1 }) });
}
// 지금 농장의 빛 — 집 창의 것은 주인의 집 단계 것으로 바꾸고, 걷힌 물건의 것은 뺀다. 나머지는 장면 그대로
export function farmLights(sc) {
  const gone = new Set(); for (const o of sc.objs) if (o.lights && (o.kind === 'house' || S.farmOver.free.has(o.at))) for (const l of o.lights) gone.add(l);
  return [...HOUSE_LIGHTS[homeStage()].map(atHome), ...sc.lights.filter((l) => !gone.has(l))];
}

// 단계 z 의 농장에 덧땅 o 를 얹은 땅 — 꾸밈 규칙(rules/decor.js)이 묻는 꼴. solid 막힌 칸 · field 밭 · keep 걸을 수는 있으나 막는 것을 못 놓는 칸(출구 · 도착 칸 · 집 문 앞 ·
// 선 우리) · from 에서 걸어 goals(도착 칸 · 집 문 앞 · 출하 상자 앞 · 밭 들머리, 우리가 서면 먹이통 앞과 그 우리의 문 앞)에 모두 닿아야 한다
export function farmLand(o, z) {
  const sc = placeOf('f', z), F = fieldOf(z), { open } = o, P = pens(sc.w), come = [FARM_WAYS.fromVillage, FARM_WAYS.fromHouse].map(([x, y]) => [x, y]);
  const front = (at) => [at.x, at.y + 1], gate = FARM_WAYS.toVillage;
  return {
    w: sc.w, h: sc.h, solid: (x, y) => landShut(sc, y * sc.w + x, o), field: (x, y) => x >= F.x && y >= F.y && x < F.x + F.w && y < F.y + F.h,
    keep: (x, y) => !!onExit(sc, x, y) || come.some(([a, b]) => a === x && b === y) || inPens(sc.w, open, x, y), from: [gate.x, gate.y],
    goals: [...come, [9, 7], [F.x - 1, gate.y], ...(open.hen || open.big ? [front(TROUGH)] : []), ...(open.hen ? [front(P.hen.gate)] : []), ...(open.big ? [front(P.big.gate)] : [])],
  };
}

// 밭 흙은 바닥에 바로 그리고, 작물 · 울타리는 그리는 목록 L 에(울타리 그림자는 shadows 에) 이 차례로 넣는다. rain 이면 간 땅이 모두 젖어 보인다
export function drawFarm(ctx, sc, L, shadows, rain) {
  const farm = viewedFarm();
  const F = fieldOf((farm && farm.z) || 0);
  if (farm) for (let j = 0; j < F.h; j++) for (let i = 0; i < F.w; i++) {
    const v = farm.t[j * F.w + i]; if (!tTill(v)) continue; const px = (F.x + i) * 16, py = (F.y + j) * 16;
    ctx.drawImage(ART.soil[tWet(v) || rain ? 1 : 0], px, py);
    const c = tCrop(v); if (c >= 0) L.push({ sy: py + 13, spr: ART.crop[c][tStage(v)], x: px - 1, y: py - 18, glow: ripe(v) });
  }
  const pen = new Set(S.farmOver.fence.map(([x, y]) => y * sc.w + x)), fenced = (x, y) => inb(sc, x, y) && (sc.fence[y * sc.w + x] || pen.has(y * sc.w + x));
  for (let ty = 0; ty < sc.h; ty++) for (let tx = 0; tx < sc.w; tx++) if (fenced(tx, ty)) {
    const f = (dx, dy) => fenced(tx + dx, ty + dy);
    const m = (f(-1, 0) ? 1 : 0) | (f(1, 0) ? 2 : 0) | (f(0, -1) ? 4 : 0) | (f(0, 1) ? 8 : 0);
    L.push({ sy: ty * 16 + 12, spr: fenceSprite(m), x: tx * 16 - 1, y: ty * 16 + 17 - SIZE.fence[1] }); shadows.push([tx * 16 + 8, ty * 16 + 14, 3, 1]);
  }
}
