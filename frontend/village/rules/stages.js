// Purpose: 장면 단계 표 — 마을 크기와 농장 · 집의 단계마다 장면 크기 · 밭 · 방 · 문 · 가구 한도, 출구 · 도착 칸을 한 곳에 둔다(순수 — DOM · 캔버스 · 다리 0).

// 크기는 칸 수 w · h, 칸 사각형은 { x, y, w, h }, 도착 칸은 [x, y, 서는 방향(0 아래 · 1 위 · 2 왼쪽 · 3 오른쪽)].
// 마을 광장은 단계가 없다 — 크기 · 첫 자리 · 농장 가는 출구 · 농장에서 오면 서는 칸
export const VILLAGE = { w: 40, h: 26, start: [20, 14, 1], toFarm: { x: 39, y: 11, w: 1, h: 2 }, fromFarm: [38, 11, 2] };
// 농장 · 집은 원점을 두고 오른쪽 · 아래로만 키운다 — 그래서 농장의 출구 · 도착 칸(FARM_WAYS)은 단계와 상관없이 같다.
// 밭은 울타리 한 줄이 둘러싸고, 마을 쪽 출구 줄에 울타리 틈(들어가는 길)이 난다
export const FARM_STAGES = [{ w: 28, h: 20, field: { x: 12, y: 8, w: 12, h: 7 } }];
export const FARM_WAYS = { toVillage: { x: 0, y: 10, w: 1, h: 2 }, toHouse: { x: 5, y: 6, w: 1, h: 1 }, fromVillage: [1, 10, 3], fromHouse: [5, 7, 0] };
// 집: 방 위 두 줄은 벽(가구 벽 줄은 방 바로 위 한 줄), 문은 맨 아래 줄 — 들어오면 문 앞 첫 칸에 위를 보고 선다. max 는 집 하나에 둘 가구 수
export const HOUSE_STAGES = [{ w: 12, h: 9, room: { x: 1, y: 2, w: 10, h: 6 }, door: { x: 5, y: 8, w: 2 }, max: 60 }];
