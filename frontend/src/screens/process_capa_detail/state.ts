// Purpose: 공정 Capa 상세 브라우저 값(결정 7) — 무엇을 열지(ask) · 보기 조건(구획 · 고르기 · 펼침 · 거르기) · UPEH 가정.
// 창구 질의는 이 파일 한 곳에서 짓는다(키 빠뜨림 방지 — state 9-3). 보는 달은 질의에 넣지 않는다 — 근거 카드는
// 모든 달 몫이 한 응답에 오고, 지금 보는 달 표지는 그림 밖 덧칠이다(지금 앱 selected_month_style 과 같은 까닭).
import type { Theme } from '../../charts/types.ts'
import { sourceText } from '../../state/draftSource.ts'
import type { HomeToggles } from '../../state/home.ts'

export const SCREEN = 'process_capa_detail'
export const TITLE = '공정 Capa 상세'
export const SECTION_IDS = ['summary', 'dynamic', 'downtime_effect', 'units', 'downtime'] as const
/** 밖에서 들어온 길이 다시 펴는 구획(process_capa_view.ENTRY_SECTIONS — 서버가 entry.reopen 으로 싣는다). static(Static Capa 줄 —
 *  개편 views-23) · calc(산출 결과 「미달 첫 달」 칸 — views-08)은 새 서버 쪽 길(process_detail_view.ROUTE_BANDS)이다. */
export const ENTRY_WORDS = ['home', 'gap', 'shortening', 'static', 'calc'] as const
const CARD_WORDS = ['target', 'period', 'shortened', 'new', 'eq'] as const

/** 무엇을 열지 — 지금 앱의 전달 칸 · 주소 인자 · 공정 칸 고름 몫. 빈 값이면 서버 기본값(최저 확보율 공정). */
export type Ask = {
  process?: string
  month?: number
  /** 공정 칸으로 바꾼 회차 — 그 공정의 첫 미달 달, 미달이 없으면 이 달(보던 달). */
  keep?: number
  entry?: string
  card?: Readonly<Record<string, string>>
  home?: Readonly<Record<string, string>>
}

export type ViewState = {
  opened: readonly string[]
  basis: string
  unitsView: string
  expand: boolean
  split: string
  products: readonly string[]
  showAllUnits: boolean
  showAllArrows: boolean
}

export const DEFAULT_VIEW: ViewState = {
  opened: SECTION_IDS,
  basis: 'static',
  unitsView: 'all',
  expand: false,
  split: '제품정보',
  products: [],
  showAllUnits: false,
  showAllArrows: false,
}

/** UPEH 가정 — 필요 단축 일정과 나눠 쓰는 브라우저 값(지금 같은 세션 칸 셋). 100 이면 꺼짐. */
export type Upeh = { percent: number; start: number | null; end: number | null }
export const DEFAULT_UPEH: Upeh = { percent: 100, start: null, end: null }
export const UPEH_SCREEN = 'shared'
export const UPEH_NAME = 'upeh_assumption'
export const UPEH_MIN = 80
export const UPEH_MAX = 150

export type Source = { revision: string | null; period: readonly [number, number] | null }

function monthOf(raw: string | null | undefined): number | undefined {
  const text = (raw ?? '').replace('-', '').trim()
  if (!/^\d{6}$/.test(text)) return undefined
  const month = Number(text) % 100
  return month >= 1 && month <= 12 ? Number(text) : undefined
}

/** 주소 인자(지금 앱 링크 낱말 그대로)에서 들어온 길을 읽는다. 공정도 달도 없으면 null(새 길 아님). */
export function askFromSearch(search: string): Ask | null {
  const query = new URLSearchParams(search)
  const process = (query.get('process') ?? '').trim() || undefined
  const month = monthOf(query.get('month'))
  if (process === undefined && month === undefined) return null
  const word = (query.get('from') ?? '').trim()
  const card: Record<string, string> = {}
  for (const name of CARD_WORDS) {
    const value = query.get(name)
    if (value) card[name] = value
  }
  const ask: Ask = {}
  if (process !== undefined) ask.process = process
  if (month !== undefined) ask.month = month
  if (word) ask.entry = word
  if (Object.keys(card).length) ask.card = card
  return ask
}

/** HOME 토글 → 질의 이름(서버 _home_flags · h_past — 지금 home_view_flags 가 읽는 HOME 세션 칸). */
export const HOME_FLAG_PARAMS = {
  h_exec: 'home_show_execution',
  h_adv: 'home_show_advance',
  h_edp: 'home_preference_include_edp',
  h_past: 'home_preference_include_past',
} as const satisfies Record<string, keyof HomeToggles>

function numberText(value: unknown): string | null {
  return typeof value === 'number' && Number.isFinite(value) ? String(value) : null
}

/** HOME 칸으로 온 길의 라우터 상태(HomeBoard — homeCell · homeToggles · homeSection) → 질의 h_*(지금 ProcessDetailRequest 칸 —
 *  구획 · 표시 확보율 · 원 확보율 · 가용 · 소요 · 확보율 보정 · 누른 그때의 토글). HOME 칸 길이 아니면 undefined. */
export function homeAsk(state: unknown): Record<string, string> | undefined {
  if (!state || typeof state !== 'object') return undefined
  const { homeCell, homeToggles, homeSection } = state as { homeCell?: unknown; homeToggles?: unknown; homeSection?: unknown }
  if (!homeCell || typeof homeCell !== 'object') return undefined
  const cell = homeCell as Record<string, unknown>
  const out: Record<string, string> = {}
  if (typeof homeSection === 'string' && homeSection) out.h_section = homeSection
  const fields: [string, unknown][] = [
    ['h_rate', cell.displayedRate],
    ['h_raw', cell.rawRate],
    ['h_avail', cell.available],
    ['h_req', cell.required],
    ['h_delta', cell.executionDelta],
  ]
  for (const [name, value] of fields) {
    const text = numberText(value)
    if (text !== null) out[name] = text
  }
  if (homeToggles && typeof homeToggles === 'object') {
    const toggles = homeToggles as Record<string, unknown>
    for (const [name, key] of Object.entries(HOME_FLAG_PARAMS)) {
      if (typeof toggles[key] === 'boolean') out[name] = toggles[key] ? '1' : '0'
    }
  }
  return out
}

export function clampPercent(value: number): number {
  if (!Number.isFinite(value)) return 100
  return Math.max(UPEH_MIN, Math.min(UPEH_MAX, Math.trunc(value)))
}

/** 창구 질의 — 조회기간(`from` · `to`) · 리비전 · 테마 · 무엇을 열지 · 보기 조건 · UPEH 가정 · HOME 토글(HOME 칸으로 왔으면 누른
 *  그때의 값, 아니면 지금 HOME 토글 — 지금 home_view_flags · HOME 표시 확보율 줄). */
export function viewSearch(
  source: Source,
  ask: Ask | null,
  view: ViewState,
  upeh: Upeh,
  theme: Theme,
  home?: Readonly<Partial<HomeToggles>>,
): URLSearchParams {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  params.set('theme', theme)
  if (ask?.process) params.set('process', ask.process)
  if (ask?.month !== undefined) params.set('month', String(ask.month))
  if (ask?.keep !== undefined) params.set('keep', String(ask.keep))
  if (ask?.entry) params.set('entry', ask.entry)
  for (const [name, value] of Object.entries(ask?.card ?? {})) params.set(name, value)
  for (const [name, value] of Object.entries(ask?.home ?? {})) params.set(name, value)
  if (home) {
    for (const [name, key] of Object.entries(HOME_FLAG_PARAMS)) {
      const value = home[key]
      if (!params.has(name) && typeof value === 'boolean') params.set(name, value ? '1' : '0')
    }
  }
  const collapsed = SECTION_IDS.filter((section) => !view.opened.includes(section))
  if (collapsed.length) params.set('collapsed', collapsed.join(','))
  if (view.basis !== DEFAULT_VIEW.basis) params.set('basis', view.basis)
  if (view.unitsView !== DEFAULT_VIEW.unitsView) params.set('units_view', view.unitsView)
  if (view.expand) params.set('expand', '1')
  if (view.split !== DEFAULT_VIEW.split) params.set('split', view.split)
  for (const product of view.products) params.append('product', product)
  if (view.showAllUnits) params.set('show_all_units', '1')
  if (view.showAllArrows) params.set('show_all_arrows', '1')
  const percent = clampPercent(upeh.percent)
  if (percent !== 100) params.set('upeh', String(percent))
  if (upeh.start !== null) params.set('upeh_from', String(upeh.start))
  if (upeh.end !== null) params.set('upeh_to', String(upeh.end))
  return params
}

/** 들어온 길이 가리키는 구획을 다시 편다(다른 구획의 접힘은 둔다 — reopen_entry_section). */
export function reopened(opened: readonly string[], section: string | null | undefined): readonly string[] {
  if (!section || opened.includes(section)) return opened
  const next = new Set([...opened, section])
  return SECTION_IDS.filter((id) => next.has(id))
}

/** 칩 고름(차례는 늘 구획 차례). */
export function toggledSection(opened: readonly string[], section: string): readonly string[] {
  const next = new Set(opened)
  if (next.has(section)) next.delete(section)
  else next.add(section)
  return SECTION_IDS.filter((id) => next.has(id))
}

/** 근거 패널 ◀▶ — 축 끝이면 그대로(step_month). */
export function steppedMonth(months: readonly number[], current: number | null, step: 1 | -1): number | null {
  if (!months.length) return null
  const index = current === null ? 0 : Math.max(0, months.indexOf(current))
  const target = index + step
  return target >= 0 && target < months.length ? (months[target] ?? null) : (months[index] ?? null)
}

/** 화면을 연 달이 왼쪽에서 둘째 칸쯤 서게 하는 시작 위치(px) — initial_scroll_px. */
export function initialScroll(months: readonly number[], month: number | null | undefined, columnPx: number): number {
  if (month === null || month === undefined) return 0
  const index = months.indexOf(month)
  return index < 0 ? 0 : Math.max(0, index - 1) * columnPx
}

/**
 * 시작 위치를 보이는 폭에 맞춘다(grid-26 — 산출 근거 옆 판이 펼친 채 서면 좁은 창에서 달 칸 폭이 두 칸보다 좁아진다). 고른 달 칸 전체가
 * 보이는 범위 [(index + 1) · 칸 − 폭, index · 칸] 안으로 `preferred` 를 당긴다 — 폭이 두 칸 이상이면 범위가 `preferred` 를 품어 그대로(넓은
 * 캔버스 시작 위치 그대로), 한 칸 이상 두 칸 미만이면 고른 달이 오른쪽 끝에 붙고, 한 칸보다 좁으면 고른 달 왼쪽 끝에서 시작한다.
 * 달을 모르거나(index < 0) 폭을 모르면(0) `preferred` 그대로.
 */
export function fitScroll(preferred: number, index: number, columnPx: number, width: number): number {
  if (index < 0 || width <= 0) return preferred
  const start = index * columnPx
  const low = start + columnPx - width
  if (low > start) return Math.max(0, start)
  return Math.max(0, Math.min(Math.max(preferred, low), start))
}

/** 월 그림 누름 — 표적 막대 customdata 의 (달, 행 id) 가운데 첫 점의 달(month_sheet_canvas.canvas_point). 축 밖 · 표적이
 *  아닌 점이면 null(보던 달 그대로). */
export function pressedMonth(points: readonly { customdata?: unknown }[], months: readonly number[]): number | null {
  for (const point of points) {
    const data = point.customdata
    if (!Array.isArray(data) || data.length < 2) continue
    const [month, row] = data as unknown[]
    if (typeof month !== 'number' || typeof row !== 'string') continue
    const value = Math.trunc(month)
    return months.includes(value) ? value : null
  }
  return null
}
