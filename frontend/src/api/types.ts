// Purpose: 창구 응답 꼴(손으로 맞춘 타입 — 서버 꼴 타입 생성(frontend 5-6)이 서면 api/gen/ 으로 옮긴다).

/** 표 칸 하나 — 원래 값(정렬 · 찾기 · CSV 용)과 서버가 지은 보일 글. */
export type Cell = { value: string | number | null; text: string }

export type Column = {
  name: string
  label: string
  kind: string
  align: 'left' | 'right'
  width?: 'small' | 'medium' | 'large'
  /** 칸 폭(px) — 지금 앱 column_config 의 수 폭(있으면 width 보다 먼저). */
  px?: number
  /** 칸 설정 없는 칸 — 지금 st.dataframe(glide) 자동 폭처럼 화면이 공용 표 글꼴로 머리 · 칸 글 폭을 재어 잡는다
   *  (px 는 재기 전 · 잴 수 없을 때의 서버 어림). */
  auto?: boolean
  /** 칸 머리 풍선(숨은 데이터 안내 — UI-TXT-04). */
  help?: string
  /** 가로로 밀어도 왼쪽에 붙는 칸(지금 column_config 의 pinned=True). */
  pinned?: boolean
  /** 자료에는 있으나 그리지 않는 칸(지금 column_config 의 None) — 그리는 쪽이 걷는다. */
  hidden?: boolean
}

/** 표 CSV 자리 — 그 표를 낸 화면 값 창구(경로 · 질의, `/api/v1` 뒤)와 응답 `data` 안 표 자리(JSON Pointer), 화면이 든 표의 지문
 *  (`sum` — 서버가 실은 `csv_sum`, 누른 때 다시 지은 표와 다르면 서버가 409 `table_moved`). */
export type TableCsv = { src: string; ptr: string; sum?: string }

export type TableBlock = {
  columns: Column[]
  rows: Cell[][]
  /** 칸 안 막대 — 끝(max) · 값 막대 칠(tone). `bands` 는 줄마다(원래 줄 차례) [경고 경계, 확보 경계](그 달 판정 경계 —
   *  서버 boundary_for)이고, 있으면 막대 뒤에 판정 세 구간 띠 · 확보 기준 표지를 깐다(개편 views-32 — Static Capa). */
  bar?: { column: string; min: number; max: number; tone: 'shortage' | 'warning'; bands?: [number, number][] }
  height: 'content' | number
  /** 줄마다 갈 곳(원래 줄 차례 — 원본 공정 · 년월 YYYYMM) — 줄을 누르면 그 공정 · 그 달의 공정 Capa 상세(개편 views-23 — Static Capa). */
  links?: { process: string; month: number }[]
  /** 표 도구 막대 CSV — 서버가 원본 프레임을 건넨 표는 내려받기를 세우나(참 · 거짓, 화면 등급)를 싣고, `getJson` 이 참을 그 응답
   *  주소 · 자리로 바꾼다(`markTableCsv`). */
  csv?: boolean | TableCsv | null
  /** 화면 값 응답의 내려받기 표 지문(서버 table_csv.SUM) — `markTableCsv` 가 `csv.sum` 으로 옮긴다. */
  csv_sum?: string
  /** 프레임 색인(줄마다 {원래 값, 보일 글}) — 서버가 기본 0 ~ n-1 이 아닌 색인만 싣는다. 막대 「(index)」 를 켜면 앞 칸으로 선다. */
  frame_index?: Cell[]
  /** 표 CSV 칸 글(서버가 싸기까지 마친 칸마다 글 — 머리 · 줄) — 표 CSV 창구가 다시 부를 수 없는 표(POST 로 받는 Qual 계산기 결과)의
   *  내려받기. 화면이 보이는 칸 · 정렬 차례로 잇는다. */
  csv_cells?: { head: string[]; rows: string[][] }
}

export type Metric = { label: string; value: string; tone?: 'critical' | 'attention' | 'neutral' }

export type AlertTable = {
  title: string
  columns: string[]
  rows: (string | number | null)[][]
  total: number
  file: string
  shown: Record<string, Record<string, string>>
  help: Record<string, string>
  csv?: boolean
}

/** 「그 화면으로」 가 그 화면에 닿았을 때 그 화면 값 칸 `goto_target` 에 적는 대상 — 줄이 들고 다니고 누를 때만 간다(지금
 *  alerts.GotoTarget — kind 는 받는 쪽 이름, 예 check = 시나리오 관리 「점검」 칸의 리비전). */
export type GotoTarget = { kind: string; scenario: string; revision: string }

export type AlertNote = {
  /** 사건 알림 id — 같은 id 는 이 탭에서 한 번만 띄운다(화면 오류 page-… 등). */
  id?: string
  code: string
  kind: 'event' | 'state'
  level: 'info' | 'check' | 'action' | 'error'
  short: string
  full: string
  page?: string
  href?: string
  tab?: string
  scope?: string
  scope_label?: string
  fp?: string
  active?: boolean
  tables?: AlertTable[]
  /** 「그 화면으로」 가 그 화면에 닿은 뒤 넘길 대상(지금 alerts.GotoTarget — 종류 · 시나리오 · 리비전). */
  target?: GotoTarget
  /** 방금 누른 동작의 결과인가(지금 flash 칸 알림 — 알림창 넷째 칸). 없으면 사건 알림의 FL-01 ~ FL-04 코드로 가른다. */
  flash?: boolean
  /** Alarm 「로그」 의 계기 · 원본 오류(지금 note.cause · note.detail — 서버 알림 함수가 실은 그대로). */
  cause?: string
  detail?: string
}

export type ConditionRow = {
  slug: 'scenario' | 'period' | 'process' | 'equipment' | 'equipment_scenario' | 'space_target'
  name: string
  status: { text: string; color?: string; icon?: string } | null
  value: string
  icon?: string
  pending: boolean
  /** 다른 화면과 같이 쓰는 값이 이 화면에 걸린 칸(공용 공정 — 값 칸 테두리 강조, 지금 condition_field accent). */
  accent?: boolean
  /** 값 칸 풍선(둘 이상 고른 공용 공정의 전체 목록 — 없으면 값 글). */
  help?: string | null
  /** 잠긴 칸(고를 공정이 없음 · 계산 멈춤). */
  disabled?: boolean
  /** 줄 아래 표지 한 마디 + 풍선(공정 Capa 상세 HOME 칸 방문 「공식 고정」 — 지금 LOCK_REASON_MARK). */
  mark?: { text: string; help: string } | null
  /** 화면이 다시 읽는 동안 남긴 앞 줄을 흐린다(껍데기가 다는 표지 — 지금 앱 낡음, ui/stale.ts 「다시 읽는 중」). */
  stale?: boolean
}

export type Conditions = { items: string[]; rows: ConditionRow[]; selected: [number, number] }

export type Blocks = Record<string, unknown>

export type Meta = {
  today: string | null
  period: [number, number] | null
  revision: string | null
  source: string | null
}

export type ScreenDecl = {
  id: string
  href: string
  path: string
  title: string
  /** 탭 이름 — 사이드바 이름에서 「 (구현중)」 만 뗀 글(지금 page_tabs_state.tab_label). */
  tab_label: string
  /** 머리 툴바 Guide 가 서나(지금 화면은 가이드가 없는 화면에서 감춘다). */
  has_guide: boolean
  /** 따라하기 가이드(옆 창) 주소 — 서버가 사내판 → 예시판 차례로 고른 파일(지금 page_guide.find_howto_guide). 없으면 Guide 가 md 대화상자. */
  howto_href?: string | null
  icon: string | null
  default: boolean
  reads_scenario: boolean
  reads_period: boolean
  /** 설비 시나리오를 읽는 화면(지금 navigation `equipment_scenario`) — 머리 띠 아래 줄 끝에 설비 시나리오 꼬리를 붙인다. */
  equipment_scenario?: string | null
  has_condition_cards: boolean
  /** 공통 줄이 없어도 사이드바 조건 구역에 화면 칸(SidebarPageCondition)을 세우는 화면(navigation `has_page_conditions`). */
  has_page_conditions?: boolean
  implementing: boolean
  unfinished: boolean
  /** 「구현중」 표지 풍선(지금 page_tabs.wip_title — 「구현 중 — 생산이력 DB 미연결」). */
  wip_title?: string
}

/** 새 화면에만 있는 머리 없는 상자(navigation `REACT_GROUPS`) — `after` 상자 바로 뒤(null 이면 HOME 링크 바로 뒤)에 선다. */
export type ReactGroup = { slug: string; title: string; icon: string | null; after: string | null; pages: string[] }

export type Manifest = {
  home: string
  groups: { slug: string; main: string; subpages: string[] }[]
  /** 새 화면 전용 상자 — 옛 목록에는 없을 수 있다(없으면 빈 배열로 읽는다). */
  react_groups?: ReactGroup[]
  group_main_label: string
  support: { label: string; icon: string; pages: string[] }
  conditions_section: { title: string; hint: string }
  max_tabs: number
  /** 따라하기 가이드 옆 창 — 창 이름 · 폭(지금 page_guide.GUIDE_WINDOW_NAME · GUIDE_WINDOW_WIDTH). */
  howto?: { window: string; width: number }
  /** 알림창 규칙(지금 alerts.POPUP_SECONDS · POPUP_LIMIT · REPEAT_WINDOW_SECONDS · attention_payload) — 단계마다 떠 있는 시간(ms) ·
   *  한꺼번에 서는 칸 수 · 같은 알림의 반복 창(ms) · 반복 때 시선 끌기 값. */
  popups?: {
    ms: Record<string, number>
    limit: number
    repeat_ms?: number
    attention?: { attention_ms: number; easing: string; hit_ms: number; fade_ms: number; still_ms: number }
  }
  screens: ScreenDecl[]
  texts: {
    /** 탭 줄 글 — 지금 열쇠 여덟(page_tabs.TEXT)은 늘 있고, React 전용 새 글(api/shell_texts.py — 상한 닫을 후보 · 탭 메뉴 · 여럿
     *  닫기 · 닫기 확인창)은 옛 목록에 없을 수 있다(없으면 지금 글로 물러선다 — shell/tabTexts.ts). */
    tabs: Record<'nav' | 'close' | 'pin' | 'limit' | 'moved' | 'wip' | 'dirty' | 'leave', string> &
      Partial<Record<'limit_pick' | 'menu' | 'close_others' | 'close_all' | 'lost' | 'discard', string>>
    alarm: Record<string, string>
    levels: Record<string, string>
    missing: { code: string; level: AlertNote['level']; short: string; full: string }
    tab_limit: { code: string; level: AlertNote['level']; short_limit: number }
    /** 변경 칩 판 묶음 — [묶음, 머리 글] 차례(지금 change_summary.GROUPS). */
    change_groups?: [string, string][]
    /** 화면 탭 깔때기 풍선 글(지금 process_field.TAB_TITLE · FROM_TEXT · ABSENT_LINE). */
    process_tab?: { title: string; from: string; absent: string }
  }
  hide_unfinished: boolean
  admin_locked: boolean
}
