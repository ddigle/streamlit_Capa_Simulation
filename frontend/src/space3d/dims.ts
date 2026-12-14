// Purpose: 3D 보기의 임의 치수 한 벌 — 정해지지 않은 길이 · 높이 · 빠르기를 한 곳에 두어 바꿀 때 여기만 고친다.
// 모두 임의 값이다(사용자 「정해지지 않은 치수들은 임의 값으로 반영해도 좋음」). 도면 한 칸의 실제 길이(추가 기능 5 「거리 m」)가 main 에
// 들면 CELL_M 은 그쪽 값을 따른다. 단위는 m · 초 · 라디안이다.

/** 도면 한 칸(편집기 좌표 1) = 1 m. */
export const CELL_M = 1

/** 바닥에서 천장 판까지. */
export const CEILING_M = 4.2
/** 벽 두께 · 도면 가장자리에서 이 거리 안의 문 · 반입구는 벽에 난 구멍으로 본다. */
export const WALL_THICK_M = 0.3
export const WALL_SNAP_M = 1.5
/** 문 · 반입구 구멍 높이. */
export const DOOR_HEIGHT_M = 2.4
export const SHUTTER_HEIGHT_M = 3.6

/** 설비 상자 높이 — 기본 · 보관 설비. 공정(detail)마다 ±UNIT_HEIGHT_SPREAD_M 안에서 정해진 값으로 흔든다(같은 공정은 같은 높이). */
export const UNIT_HEIGHT_M = 2.4
export const STORAGE_HEIGHT_M = 1.5
export const UNIT_HEIGHT_SPREAD_M = 0.4

/** 사람 — 눈높이 · 몸 반지름(부딪힘). */
export const EYE_M = 1.6
export const BODY_RADIUS_M = 0.35

/** 걷기 · 달리기(Shift) 빠르기, 방향키 돌기, 끌기 · 잠금 시선 감도, 고개 드는 한계. */
export const WALK_MPS = 3
export const RUN_MPS = 6
export const TURN_RAD_PER_S = 1.8
export const LOOK_RAD_PER_PX = 0.0025
export const PITCH_LIMIT_RAD = 1.2

/** 시선 — 이 거리 안에서 눈길 한가운데 줄이 먼저 닿은 설비, 닿은 것이 없으면 이 각도 안에서 가장 가운데 가까운 설비. */
export const GAZE_RANGE_M = 14
export const GAZE_CONE_RAD = 0.3

/** 통로 — 문 · 반입구 안쪽 이 깊이의 띠에 들어서면 연결 층으로 옮긴다. 닿은 층에서는 통로 앞 이 거리에 선다. */
export const PORTAL_DEPTH_M = 1
export const ARRIVE_OFFSET_M = 2.2

/** 둘러보기 — 처음 고개 각도 · 층 긴 변에 곱하는 거리. */
export const ORBIT_PITCH_RAD = 0.95
export const ORBIT_DISTANCE_FACTOR = 0.85

/** 층을 옮길 때 어둡게 덮는 시간(ms). */
export const FADE_MS = 280
