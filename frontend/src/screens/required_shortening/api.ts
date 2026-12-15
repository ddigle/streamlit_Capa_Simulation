// Purpose: 필요 단축 일정 창구 받기 · 보내기 — 질의 키는 여기 한 곳에서 짓는다(빠뜨리면 낡은 결과가 조용히 보인다 — state 9-3).
// 화면 값(목표 · 기준 · 달 · 공정 · 진척 비교 · 차례 · 날수 · UPEH 가정)은 브라우저가 들고(결정 7) 요청마다 싣는다.
// 빈 값은 질의에 싣지 않는다 — 서버가 새 세션 첫 화면 값(공용 조회 조건 심기)으로 채운다.
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { API_PREFIX, ApiError, capaHeaders, equipmentPairParam, getJson, tabMark } from '../../api/client.ts'
import { RECHECK_MS, type Source } from '../../api/queries.ts'
import type { AlertNote, Blocks, Conditions, Meta, TableBlock } from '../../api/types.ts'
import type { FigureSlot } from '../../charts/types.ts'
import { sourceText } from '../../state/draftSource.ts'
import { clampPercent, DEFAULT_UPEH, type Upeh } from '../process_capa_detail/state.ts'

export const VIEW_PATH = '/views/required-shortening'

export type Ask = {
  level: number | null
  basis: string | null
  start: number | null
  end: number | null
  processes: readonly string[] | null
  compare: string | null
  /** 고른 기준선 이름 — 남이 지웠을 때 서버가 RS-06 알림 글에 싣는다(지운 기준선은 서버가 더 읽을 수 없다). */
  compareName?: string | null
  order: string | null
  due: number | null
}

export const FIRST_ASK: Ask = {
  level: null,
  basis: null,
  start: null,
  end: null,
  processes: null,
  compare: null,
  order: null,
  due: null,
}

/** 강조 공정 — 공정 Capa 상세 · 진척 보드 · Space 도면이 이 화면 값 칸(`highlight`)에 적는다. 공정 필터는 건드리지 않는다.
 *  공정 Capa 상세는 공정 이름 글만 적는다(그 화면 판 그대로) — 글이면 「공정 Capa 상세에서」 로 읽는다. 공용 공정(shared — 값을 고른
 *  화면 이름 `origin` 과 함께)은 칸에 적지 않고 공용 저장소에서 읽는다(sharedHighlight.ts). */
export type HighlightSource = 'detail' | 'board' | 'space' | 'shared'
export type Highlight = { process: string; source: HighlightSource; origin?: string }

export function readHighlight(raw: unknown): Highlight | null {
  if (typeof raw === 'string') return raw ? { process: raw, source: 'detail' } : null
  if (raw && typeof raw === 'object') {
    const value = raw as { process?: unknown; source?: unknown }
    if (typeof value.process === 'string' && value.process && (value.source === 'detail' || value.source === 'board' || value.source === 'space')) {
      return { process: value.process, source: value.source }
    }
  }
  return null
}

/** 화면 값 밖에서 오는 두 값 — UPEH 가정(공정 Capa 상세와 나눠 쓰는 앱 값)과 강조 공정. */
export type Extra = { upeh: Upeh; highlight: Highlight | null }
export const NO_EXTRA: Extra = { upeh: DEFAULT_UPEH, highlight: null }

export function askParams(source: Source, ask: Ask, extra: Extra = NO_EXTRA): URLSearchParams {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  if (ask.level !== null) params.set('level', String(Math.round(ask.level * 100)))
  if (ask.basis) params.set('basis', ask.basis)
  if (ask.start !== null) params.set('start', String(ask.start))
  if (ask.end !== null) params.set('end', String(ask.end))
  if (ask.processes !== null) params.set('processes', JSON.stringify(ask.processes))
  if (ask.compare) {
    params.set('compare', ask.compare)
    if (ask.compareName) params.set('compare_name', ask.compareName)
  }
  if (ask.order) params.set('order', ask.order)
  if (ask.due !== null) params.set('due', String(ask.due))
  const percent = clampPercent(extra.upeh.percent)
  if (percent !== 100) params.set('upeh', String(percent))
  if (extra.upeh.start !== null) params.set('upeh_from', String(extra.upeh.start))
  if (extra.upeh.end !== null) params.set('upeh_to', String(extra.upeh.end))
  if (extra.highlight) {
    params.set('highlight', extra.highlight.process)
    if (extra.highlight.source !== 'detail') params.set('highlight_from', extra.highlight.source)
    if (extra.highlight.origin) params.set('highlight_origin', extra.highlight.origin)
  }
  return params
}

function search(params: URLSearchParams): string {
  const text = params.toString()
  return text ? `?${text}` : ''
}

export type Cell = { num?: string; subs?: string[]; short?: boolean; pad?: boolean; title?: string; chip?: Chip | null } | null
export type Chip = { text: string; status: 'secure' | 'warning' | 'shortage' }
export type GridRow = { label: string; cells: Cell[]; bn?: boolean }
export type LobCell = { num?: string; chip?: Chip | null; name?: string } | null
export type UnitRow = {
  name: string
  title: string
  kind: 'cut' | 'new' | 'spare'
  result: string
  dates: [string, string][]
  marks: { target?: number; current?: number; width?: number; need?: number; other?: number }
}
export type Units = {
  axis: { text: string; left: number }[]
  lines: number[]
  today: number | null
  rows: UnitRow[]
  empty: string | null
}
export type CardView = {
  process: string
  name: string
  original: string | null
  cutoff: string
  badge: { status: 'shortage' | 'secure'; text: string }
  /** 오른쪽 차례 줄 값(서버 — 「충족」 · 「−N일」 · 「신규 N대」 · 「부족」). */
  rail?: string | null
  highlight: string | null
  months: string[]
  rows: { label: string; cells: Cell[] }[]
  units: Units
  links: { detail: Record<string, string>; space: Record<string, string> } | null
}
export type BoardView =
  | { shown: false; title: string; order: string[] }
  | {
      shown: true
      title: string
      order: string[]
      orderName: string
      orders: string[]
      orderFallback: { text: string; help: string } | null
      dueDays: number
      dueMax: number
      table: TableBlock
      imminent: { title: string; empty: string | null; table: TableBlock | null; kindHelp: string }
      delayed: { text: string; help: string } | { title: string; empty: string | null; table: TableBlock | null }
      rowProcesses?: [string, string][]
    }
export type Strip = {
  label: string
  spark: { points: [number, number][]; goal: number | null; alt: string } | null
  latest: { days: string; week: string } | null
  change: { text: string; tone: 'down' | 'up' | 'same' } | null
  goal: {
    target: string
    route: { from: string; share: number; left: { text: string; note: string | null; tone: 'reached' | 'overdue' | 'plain' } } | null
  } | null
  weeksDisabled: boolean
  weeksHelp: string | null
  /** 「주차별」 그림 자리(높이 · 빈 글 · 마크 글 — 서버가 그림과 따로 먼저 싣는다, views-25). */
  weeksSlot?: FigureSlot
}
export type Cumulative = {
  title: string
  help: string
  canLog: boolean
  canGoal: boolean
  daysMax: number
  error: string | null
  /** 기록을 못 읽은 회차의 「데이터 Error」 마크 두 칸 글(서버 MARK_LABEL · MARK_NEXT). */
  mark?: string
  next?: string
  strip?: Strip
  records?: { week: string; days: number; daysText: string; change: string | null; savedBy: string | null }[]
  thisWeek?: string
  weeks?: { week: string; days: number | null }[]
  goal?: { days: number; week: string } | null
  goalText?: string
  goalVersion?: number
  goalWeeks?: string[]
  fill?: { locked: boolean; help: string; days: number | null; token: string | null }
}
export type CardValues =
  | { mark: { text: string; help: string | null }; basis?: string; bases?: string[]; basisHelp?: string }
  | {
      basis: string
      bases: string[]
      basisHelp: string
      sharedHelp: string
      /** 「모두의 기본으로 저장」 단추가 서나(관리자부터 — grades shortening.filter_default). */
      canShare: boolean
      /** 그 단추 글(서버 글 — 결정 4). */
      shareLabel: string
      monthsLabel: string
      monthOptions: { value: number; label: string }[]
      start: number | null
      end: number | null
      swapped: boolean
      processName: string
      processEmpty: string
      processClear: string
      processes: { value: string; label: string }[]
      selected: string[]
      absent: { text: string; help: string } | null
      upeh: UpehField
    }

/** 「이 세션만」 UPEH 가정 칸 — 글 · 선택지 · 갈래는 서버가 짓는다(지금 render_upeh_assumption_controls(applied_here=False)). */
export type UpehField = {
  group: { text: string; help: string }
  label: string
  help: string
  percent: number
  options: [number, string][]
  /** 적용 구간 값 칸의 이름 · 100% 라 잠긴 까닭. */
  monthsLabel: string
  lockedHelp: string
  start: number | null
  end: number | null
  none: string | null
  swapped: string | null
  notApplied: { text: string; help: string } | null
  reset: { label: string; help: string } | null
}

export type HighlightNotice = {
  process: string
  matched: boolean
  inScope: boolean
  icon: string | null
  text: string | null
  off: string
} | null
export type Baselines = {
  read: boolean
  gone: AlertNote | null
  options: { id: string; label: string; name?: string }[]
  compare: string
  compareHelp: string
  selected: { id: string; name: string } | null
  canSave: boolean
  defaultName: string
  nameMax: number
  savedByMax: number
  saveHelp: string
  nameHelp: string
}

export type ShorteningMeta = Meta & { level: number; basis: string; months: number[] }
export type ViewData = { blocks: Blocks; meta: ShorteningMeta }

export function useShorteningView(source: Source, ask: Ask, extra: Extra, enabled: boolean) {
  return useQuery({
    queryKey: ['required_shortening', 'view', source.revision, source.period, ask, extra] as const,
    queryFn: () => getJson<ViewData>(`${VIEW_PATH}${search(askParams(source, ask, extra))}`),
    staleTime: RECHECK_MS,
    enabled,
    placeholderData: (previous) => previous,
  })
}

export function useWeeklyFigure(theme: 'light' | 'dark', enabled: boolean, stamp: string) {
  return useQuery({
    queryKey: ['required_shortening', 'weekly', theme, stamp] as const,
    queryFn: () => getJson<{ blocks: Blocks }>(`${VIEW_PATH}/weekly?theme=${theme}`),
    enabled,
    staleTime: RECHECK_MS,
    // 테마 · 기록이 바뀌어 다시 받는 동안 앞 그림을 둔다 — 그림 칸이 높이 0 으로 접혔다 다시 서지 않게(T12, 지금 앱 낡음 흐림).
    placeholderData: keepPreviousData,
  })
}

/** 내려받기 주소 — 누를 때 서버가 지금 화면 값으로 짓는다. */
export function fileHref(source: Source, ask: Ask, key: string): string {
  const params = askParams(source, ask)
  const pair = equipmentPairParam()
  if (pair) params.set('eq_pair', pair)
  // <a download> 는 탭 머리를 싣지 못한다 — 「진척 보고」 조건 표지가 이 탭의 설비 편집본을 보도록 탭 표지를 질의로 싣는다.
  params.set('tab', tabMark())
  return `${API_PREFIX}${VIEW_PATH}/files/${encodeURIComponent(key)}${search(params)}`
}

export type WriteResult = { result: string; message: string; alerts?: AlertNote[]; refusal?: { code: string; text: string } }

/** 거절 — 서버가 봉투 맨 위 `alerts` 에 실은 결과 알림을 함께 든다. */
export class WriteError extends ApiError {
  readonly alerts: AlertNote[]

  constructor(status: number, code: string | null, detail: string | null, alerts: AlertNote[]) {
    super(status, 'http', code, detail)
    this.alerts = alerts
  }
}

/** 쓰기 하나 — 거절은 WriteError(글은 서버가 지음). 업무 규칙 거절은 200 답의 `data.refusal`, 낡은 판 · 겹침 · 꼴 · 등급은
 *  4xx 봉투다 — 둘 다 WriteError 로 던진다. 질의는 화면 값(서버가 같은 계획을 다시 세운다). */
export async function sendJson(
  method: 'POST' | 'PUT' | 'DELETE',
  path: string,
  query: URLSearchParams | null,
  body: unknown,
): Promise<WriteResult> {
  const response = await fetch(`${API_PREFIX}${path}${query ? search(query) : ''}`, {
    method,
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders() },
    body: JSON.stringify(body ?? {}),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  let parsed: { data?: WriteResult | null; alerts?: AlertNote[]; error?: unknown; message?: unknown } = {}
  try {
    parsed = (await response.json()) as typeof parsed
  } catch {
    // 본문이 JSON 이 아니면 코드 없이.
  }
  const alerts = Array.isArray(parsed.alerts) ? parsed.alerts : []
  const refusal = parsed.data?.refusal
  if (response.ok && refusal) throw new WriteError(response.status, refusal.code, refusal.text, alerts)
  if (!response.ok || !parsed.data) {
    throw new WriteError(
      response.status,
      typeof parsed.error === 'string' ? parsed.error : null,
      typeof parsed.message === 'string' ? parsed.message : null,
      alerts,
    )
  }
  return { ...parsed.data, alerts }
}

export function block<T>(data: ViewData | undefined, name: string): T | undefined {
  return data?.blocks[`required_shortening/${name}`] as T | undefined
}

export type { AlertNote, Conditions }
