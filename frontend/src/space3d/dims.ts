// Purpose: 3D 보기의 임의 치수 한 벌 — 정해지지 않은 길이 · 높이 · 빠르기를 한 곳에 두어 바꿀 때 여기만 고친다.
// 모두 임의 값이다(사용자 「정해지지 않은 치수들은 임의 값으로 반영해도 좋음」). 도면 한 칸의 실제 길이(추가 기능 5 「거리 m」)가 main 에
// 들면 CELL_M 은 그쪽 값을 따른다. 단위는 m · 초 · 라디안이다(이름 끝이 _DEG 면 도).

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

/** 큰 지도 누름 — 통로 앞은 이 거리에 서고, 막히거나 시선이 닿지 않으면 이만큼씩 STAND_STEPS 번 물러선다. 설비 앞은 STAND_VIEW_M 에서
 * 이 거리까지 STAND_STEP_M 씩 다가서 보고 그다음 물러선다(가까운 겉면이 화면을 채우고 데이터 창이 이름판을 가리지 않게 — 임의 값). */
export const STAND_OFF_M = 1.5
export const STAND_VIEW_M = 3
export const STAND_STEP_M = 0.5
export const STAND_STEPS = 3
/** 설비 앞 — 겉면 정면이 이 거리보다 좁으면 그 통로에서 비켜 서서 이름판을 비스듬히 본다(겉면 앞을 이 간격으로 훑어 고름 — 임의 값). */
export const STAND_CLEAR_M = 2.5
export const STAND_ASIDE_M = 0.25
/** 비켜 서며 면 끝을 지나쳐도 되는 거리 — 면이 짧은 작은 설비는 면 앞 안에서는 이름판이 좁은 칸에 다 들 만큼 비켜 설 수 없다. */
export const STAND_PAST_M = 1
/** 비켜 선 자리에서 이름판이 눈길 가운데에서 벗어나는 끝(가로 · 세로, 눈길 앞 1 m 에서의 m) — 폭 390 화면의 칸(반 폭 0.40)과 머리 조각 아래 · 발치 위에도 이름판이 다 든다. */
export const PLATE_ASIDE = 0.38
export const PLATE_RISE = 0.4
export const PLATE_FALL = 0.34
/** 이름판이 이만큼 넓게 보이면(눈길 앞 1 m 에서의 m) 글이 넉넉히 읽힌다 — 이보다 넓다고 더 좋은 자리는 아니다. */
export const PLATE_WIDE = 0.3
/** 큰 지도 누름 — 막힌 자리(벽 · 기둥 · 설비 · 도면 밖)에서 가까운 빈 자리를 이 간격의 격자로 이 거리 안에서 찾는다. */
export const SNAP_STEP_M = 0.25
export const SNAP_RADIUS_M = 6

/** 둘러보기 — 처음 고개 각도 · 첫 화면 둘레 여유 배수(층 바닥 · 낮춘 벽의 가장 바깥 모서리가 화면 가운데에서 가장자리까지의 1/배수 자리에 든다). */
export const ORBIT_PITCH_RAD = 0.95
export const ORBIT_DISTANCE_FACTOR = 1.1

/** 층을 옮길 때 어둡게 덮는 시간(ms). */
export const FADE_MS = 280

/** 둘러보기 처음 방향각 — π/2 면 도면 아래쪽(남)에서 위쪽(북)을 본다(도면 x 가 화면 오른쪽). */
export const ORBIT_START_AZ = Math.PI / 2
/** 둘러보기 카메라가 보는 도면 가운데 점의 높이. */
export const ORBIT_TARGET_M = 0.6
/** 둘러보기에서 벽 · 기둥 · 문틀을 누르는 높이(돌하우스). */
export const ORBIT_WALL_M = 1.2
/** 둘러보기 세로 화각(도). */
export const ORBIT_FOV_DEG = 45
/** 둘러보기 고개 각도의 아래 끝(거의 옆에서 봄). */
export const ORBIT_EL_MIN = 0.12
/** 둘러보기 고개 각도의 위 끝(거의 바로 위에서 봄). */
export const ORBIT_EL_MAX = 1.52
/** 둘러보기 끌기 감도(px 당 라디안). */
export const ORBIT_RAD_PER_PX = 0.006
/** 둘러보기 바퀴 한 눈금에 곱하는 거리 배율. */
export const ORBIT_ZOOM_STEP = 0.88
/** 둘러보기 카메라가 보는 점에 다가설 수 있는 가장 가까운 거리. */
export const ORBIT_NEAR_M = 3
/** 둘러보기 보는 곳을 옮겨 가는 시간(ms) — 앱 움직임 0.45초와 같다. */
export const ORBIT_GLIDE_MS = 450
/** 둘러보기에서 설비로 데려갈 때 이보다 멀면 여기까지 다가서는 거리(둘레 설비가 함께 보인다). */
export const ORBIT_FOCUS_M = 24
/** 둘러보기 밀기 — 낮게 본 고개에서 깊이 쪽 밀림을 1/sin(고개) 로 키우되 sin 을 이 값 아래로 치지 않는다. */
export const ORBIT_PAN_MIN_SIN = 0.35

/** 걷기 세로 화각(도) — 가로가 넓은 칸에서는 가로 화각이 WALK_HFOV_MAX_DEG 를 넘지 않게 줄인다. */
export const WALK_FOV_DEG = 70
/** 걷기 가로 화각의 끝(도). */
export const WALK_HFOV_MAX_DEG = 100
/** 걷기 안개가 끼기 시작하는 거리(둘러보기는 카메라 거리에 맞춰 민다). */
export const FOG_NEAR_M = 15
/** 걷기 안개가 배경색으로 다 덮는 거리. */
export const FOG_FAR_M = 90

/** 바닥 격자 가는 선 사이. */
export const FLOOR_MINOR_M = 1
/** 바닥 격자 굵은 선 사이. */
export const FLOOR_MAJOR_M = 6
/** 벽 판넬 한 장 폭(이음 줄 사이). */
export const PANEL_M = 1.2
/** 천장 FFU 판 한 변. */
export const FFU_M = 1.2
/** 천장 조명 띠 줄 사이(층 깊이를 고르게 나눈 칸의 목표 폭). */
export const LIGHT_ROW_M = 3.6
/** 벽 아래 걸레받이 높이. */
export const SKIRTING_M = 0.15
/** 설비 상자 아래 받침 높이. */
export const PLINTH_M = 0.12
/** 문 · 반입구 금속 틀 굵기. */
export const FRAME_M = 0.1
/** 가장자리 벽에 붙지 않은 안쪽 문의 문틀 깊이. */
export const INNER_DOOR_DEPTH_M = 0.16
/** 벽 구멍 바깥 짧은 복도의 깊이(구멍 너머로 빈 바깥이 보이지 않게). */
export const PASSAGE_M = 2.5
/** 셔터 살 한 칸 높이. */
export const SLAT_M = 0.3
/** 바닥 빗금 무늬 한 칸. */
export const HATCH_M = 1.2
/** 설비 빗금 무늬 한 칸 — 줄 사이는 이 반이다. 층 전체를 담은 첫 화면에서도 줄이 뭉개지지 않게 바닥보다 성기다. */
export const UNIT_HATCH_M = 1.8
/** 설비 빗금을 상자 면에서 띄우는 길이 — 모서리 선 · 이름판보다 안쪽이다. */
export const UNIT_HATCH_LIFT_M = 0.004
/** 시선 강조 고리가 설비 상자에서 떨어진 틈. */
export const RING_GAP_M = 0.3
/** 시선 강조 고리 띠 폭. */
export const RING_WIDTH_M = 0.14
/** 설비 테(반입 전 · 반출/이설 예정)가 설비 상자에서 떨어진 틈 — 테 띠는 시선 강조 고리(RING_GAP_M) 안쪽에 들어 겹치지 않는다. */
export const STATUS_RING_GAP_M = 0.04
/** 설비 테 띠 폭 — 반출/이설 예정 두 겹은 짙은 테두리 1/4 · 노랑 1/2 · 짙은 테두리 1/4(0.03 · 0.06 · 0.03)로 나눈다. */
export const STATUS_RING_W_M = 0.12
/** 둘러보기에서만 그리는 반출/이설 예정 윗면 테 띠 폭 — 층 전체를 담은 첫 화면에서도 노랑이 보일 만큼 넓고, 짧은 변의 TOP_RING_SHARE 를 넘지 않는다. 짙은
 * 테두리 1/6 · 노랑 2/3 · 짙은 테두리 1/6 으로 나눈다(임의 값). */
export const TOP_RING_W_M = 0.72
export const TOP_RING_SHARE = 0.18
/** 반입 전 바닥 점선의 마디 · 틈. */
export const PRE_DASH_M = 0.45
export const PRE_GAP_M = 0.25

/** 둘러보기에서 설비 위에 뜨는 표지의 높이(CSS px) — 윗면 화면 높이의 반을 이 사이로 묶는다(임의 값). */
export const SIGN_MIN_PX = 15
export const SIGN_MAX_PX = 26
/** 윗면 화면 폭이 이보다 좁거나 줄인 표지 높이가 이보다 낮으면 숨긴다(CSS px) — 도면도 작은 상자의 덧표시를 숨긴다. */
export const SIGN_WIDE_MIN_PX = 20
export const SIGN_HIDE_PX = 9
/** 표지 아래 끝을 윗면 먼 변에서 이 배(표지 높이)만큼 내린다 — 표지가 윗면 안쪽에 붙는다. */
export const SIGN_LIFT = 1.15
/** 납작하게 누운 윗면에서 표지 높이의 끝 — 윗면 가운데에서 먼 변까지 높이의 이 배. */
export const SIGN_FIT = 1.9
/** 걷기에서 옆면 이름판 아래에 서는 표지 판의 가장 큰 높이(m). */
export const SIGN_PANEL_M = 0.5

/** 설비 신호등(네 등) — 기둥 높이 · 등 하나의 높이 · 등 사이 틈 · 등 반지름. 걷기에서 앞줄 설비 윗면 너머로 솟아 보이면서 가장 높은 설비에서도 천장 조명 띠에
 * 닿지 않는 크기다(임의 값). */
export const TOWER_POLE_M = 0.6
export const TOWER_LAMP_M = 0.16
export const TOWER_LAMP_GAP_M = 0.015
export const TOWER_LAMP_R_M = 0.1
/** 신호등을 세우는 설비의 가장 작은 짧은 변. */
export const TOWER_SHORT_M = 0.6

/** 3D 개선 카드 핀 머리 높이 — 설비 상자(≤ 2.8) 위 · 신호등 꼭대기(4.085) 안 · 조명 띠(4.15) 아래. */
export const PIN_M = 3.3
/** 핀 머리 지름(CSS px — 거리와 상관없이 같은 크기, 도면 핀 IMPROVE_PIN_LOOK.ring × 2 둘레). */
export const PIN_HEAD_PX = 24
/** 핀 세로 줄 아래 끝(바닥 칠 위로 조금 띄움, m). */
export const PIN_FOOT_M = 0.02
/** 천장 조명 띠가 천장에서 내려온 깊이. */
export const LIGHT_DROP_M = 0.05
