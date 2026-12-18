// 생성물 — 손대지 않음 · 짓는 곳 scripts/export_screen_links.py · 값 지문 b0d1270907917c1e
export const SCREENS = [
  {
    "id": "home",
    "href": "home",
    "path": "/",
    "title": "HOME",
    "default": true
  },
  {
    "id": "capa_chatbot",
    "href": "capa_chatbot",
    "path": "/capa_chatbot",
    "title": "Capa Chatbot (구현중)",
    "default": false
  },
  {
    "id": "scenario_management",
    "href": "scenario_management",
    "path": "/scenario_management",
    "title": "시나리오 관리",
    "default": false
  },
  {
    "id": "static_capa",
    "href": "static_capa",
    "path": "/static_capa",
    "title": "Static Capa",
    "default": false
  },
  {
    "id": "load_conversion",
    "href": "load_conversion",
    "path": "/load_conversion",
    "title": "생산 계획",
    "default": false
  },
  {
    "id": "reference_data",
    "href": "reference_data",
    "path": "/reference_data",
    "title": "기준 정보",
    "default": false
  },
  {
    "id": "calculation_result",
    "href": "calculation_result",
    "path": "/calculation_result",
    "title": "산출 결과",
    "default": false
  },
  {
    "id": "standard_target_capa",
    "href": "standard_target_capa",
    "path": "/standard_target_capa",
    "title": "표준 목표",
    "default": false
  },
  {
    "id": "execution_management",
    "href": "execution_management",
    "path": "/execution_management",
    "title": "실행 관리",
    "default": false
  },
  {
    "id": "process_capa_detail",
    "href": "process_capa_detail",
    "path": "/process_capa_detail",
    "title": "공정 Capa 상세",
    "default": false
  },
  {
    "id": "required_shortening",
    "href": "required_shortening",
    "path": "/required_shortening",
    "title": "필요 단축 일정",
    "default": false
  },
  {
    "id": "constraint_simulation",
    "href": "constraint_simulation",
    "path": "/constraint_simulation",
    "title": "제약 시뮬레이션",
    "default": false
  },
  {
    "id": "available_equipment_status",
    "href": "available_equipment_status",
    "path": "/available_equipment_status",
    "title": "가용설비 현황",
    "default": false
  },
  {
    "id": "space_status",
    "href": "space_status",
    "path": "/space_status",
    "title": "Space 현황",
    "default": false
  },
  {
    "id": "actual_efficiency",
    "href": "actual_efficiency",
    "path": "/actual_efficiency",
    "title": "효율 실적 (구현중)",
    "default": false
  },
  {
    "id": "actual_upeh",
    "href": "actual_upeh",
    "path": "/actual_upeh",
    "title": "UPEH 실적 (구현중)",
    "default": false
  },
  {
    "id": "yield_actual",
    "href": "yield_actual",
    "path": "/yield_actual",
    "title": "수율 실적 (구현중)",
    "default": false
  },
  {
    "id": "production_progress",
    "href": "production_progress",
    "path": "/production_progress",
    "title": "생산 진도",
    "default": false
  },
  {
    "id": "production_sample_1",
    "href": "production_sample_1",
    "path": "/production_sample_1",
    "title": "샘플 페이지 1",
    "default": false
  },
  {
    "id": "production_sample_2",
    "href": "production_sample_2",
    "path": "/production_sample_2",
    "title": "샘플 페이지 2",
    "default": false
  },
  {
    "id": "production_sample_3",
    "href": "production_sample_3",
    "path": "/production_sample_3",
    "title": "샘플 페이지 3",
    "default": false
  },
  {
    "id": "reference_integrity",
    "href": "dynamic_capa",
    "path": "/dynamic_capa",
    "title": "Dynamic Capa",
    "default": false
  },
  {
    "id": "wip_status",
    "href": "wip_status",
    "path": "/wip_status",
    "title": "표준 대비 재공 현황 (구현중)",
    "default": false
  },
  {
    "id": "internal_modules",
    "href": "internal_modules",
    "path": "/internal_modules",
    "title": "모듈",
    "default": false
  },
  {
    "id": "admin_area",
    "href": "admin_area",
    "path": "/admin_area",
    "title": "Admin Area",
    "default": false
  },
  {
    "id": "voc",
    "href": "voc",
    "path": "/voc",
    "title": "VOC",
    "default": false
  },
  {
    "id": "improve_map",
    "href": "improve_map",
    "path": "/improve_map",
    "title": "개선 지도",
    "default": false
  },
  {
    "id": "improve_cards",
    "href": "improve_cards",
    "path": "/improve_cards",
    "title": "카드 목록",
    "default": false
  },
  {
    "id": "improve_report",
    "href": "improve_report",
    "path": "/improve_report",
    "title": "개선 보고",
    "default": false
  }
] as const

export type ScreenId = (typeof SCREENS)[number]['id']

export const LINK_PARAMS = {
  "process_capa_detail": [
    "process",
    "month",
    "from",
    "target",
    "period",
    "shortened",
    "new",
    "eq"
  ],
  "constraint_simulation": [
    "process"
  ],
  "space_status": [
    "layer",
    "proc",
    "target",
    "floor"
  ],
  "improve_map": [
    "floor",
    "card",
    "from",
    "to",
    "cats"
  ],
  "improve_cards": [
    "find",
    "floor",
    "from",
    "to"
  ]
} as const

export type LinkScreen = keyof typeof LINK_PARAMS
export type LinkParamsOf<S extends LinkScreen> = Partial<
  Record<(typeof LINK_PARAMS)[S][number], string>
>

export const LINK_VALUES = {
  "process_capa_detail.from": [
    "home",
    "gap",
    "shortening"
  ],
  "space_status.layer": [
    "short"
  ]
} as const

export const SAME_WORDS = [
  [
    "proc",
    "process"
  ]
] as const

export const DROPPED_PARAMS = [
  "theme"
] as const

export const MODULE_ADDRESS = new RegExp("^mod-([a-z][a-z0-9]*(?:_[a-z0-9]+)*)-([a-z][a-z0-9]*(?:_[a-z0-9]+)*)$")
