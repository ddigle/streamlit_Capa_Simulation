// Purpose: 가용설비 현황 창구 — 화면 값 묶음(세 탭 덩이 한 번에) · Cut-off 팝업 재료 · 저장 · 입력 비가동 서버 편집본 · 저장.
// 질의 키는 [화면, 무엇, 인자](frontend 5-2). 화면 값 묶음 키에는 쓴 조건(리비전 · 조회기간 · 조회일 · 거름 · 테마)을 싣는다 —
// 그림 색이 테마마다 구워져 오므로 테마도 키에 든다(8-3). 저장 뒤에는 이 화면 키 앞머리를 비운다(남의 화면 공용 값도 이 키다).
import { useQuery } from '@tanstack/react-query'
import { API_PREFIX, ApiError, capaHeaders, equipmentPairParam, type Envelope, getJson } from '../../api/client.ts'
import type { Source } from '../../api/queries.ts'
import type { Blocks, Meta } from '../../api/types.ts'
import { sourceText } from '../../state/draftSource.ts'
import { notePairMove } from '../../state/pairMove.ts'

export const SCREEN = 'available_equipment_status'
export const RECHECK_MS = 30_000

export type ExploreQuery = {
  start: string | null
  end: string | null
  processes: readonly string[]
  filters: Readonly<Record<string, readonly string[]>>
  /** 기준일(지금 AS_OF_KEY) — 비우면 서버 업무 오늘. */
  asOf?: string | null
  /** 단계 전환 거름(지금 카드 칸 셋 — 전환단계 · 일정상태 · Qual상태). */
  stages?: readonly string[]
  schedule?: string
  confirmations?: readonly string[]
}

export type ViewData = { blocks: Blocks; meta: Meta & { equipment?: Record<string, unknown> } }

function search(source: Source, explore: ExploreQuery, theme: string, question: string): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  if (explore.start) params.set('start', explore.start)
  if (explore.end) params.set('end', explore.end)
  if (explore.processes.length) params.set('processes', JSON.stringify(explore.processes))
  for (const [column, values] of Object.entries(explore.filters)) {
    if (values.length) params.set(`f.${column}`, JSON.stringify(values))
  }
  // 볼 내용(첫 「가용대수」 는 싣지 않음 — 기본 응답 그대로) · 기준일 · 단계 전환 거름(지금 탐색기 위젯 값).
  if (question !== FIRST_QUESTION) params.set('question', question)
  if (explore.asOf) params.set('as_of', explore.asOf)
  if (explore.stages?.length) params.set('stages', JSON.stringify(explore.stages))
  if (explore.schedule && explore.schedule !== '전체') params.set('schedule', explore.schedule)
  if (explore.confirmations?.length) params.set('confirmations', JSON.stringify(explore.confirmations))
  params.set('theme', theme)
  return `?${params.toString()}`
}

const FIRST_QUESTION = '가용대수'

export function viewKey(source: Source, explore: ExploreQuery, theme: string, question: string = FIRST_QUESTION) {
  return [SCREEN, 'view', { revision: source.revision, period: source.period, explore, theme, question }] as const
}

export function useEquipmentView(source: Source, explore: ExploreQuery, theme: string, enabled: boolean, question: string = FIRST_QUESTION) {
  return useQuery({
    queryKey: viewKey(source, explore, theme, question),
    queryFn: () => getJson<ViewData>(`/views/available-equipment${search(source, explore, theme, question)}`),
    staleTime: RECHECK_MS,
    placeholderData: (previous) => previous,
    enabled,
  })
}

export type CutoffRow = { 공정: string; Cutoff일수: number | null; 비고: string }

export type CutoffPayload = {
  title: string
  help: string
  heading: string
  save_help: string
  fill_help: string
  rows: CutoffRow[]
  /** 표 머리 풍선(열 이름 → 글) — 지금 편집 표 칸 설정의 help(「Cutoff일수」). */
  column_help?: Record<string, string>
  fingerprint: string
  missing: string[]
  processes: string[]
  locked: string | null
  can_save: boolean
  labels: Record<string, string>
  /** 「표 보기」 공정 거름 선택지 글자(원본 → 보이는 글자 — 겹친 표시명은 「표시명 (원본)」). 표시명이 없으면 빈 사전. */
  filter_labels?: Record<string, string>
  missing_text: string | null
}

export function useCutoff(open: boolean) {
  return useQuery({
    queryKey: [SCREEN, 'cutoff'],
    queryFn: () => getJson<CutoffPayload>('/equipment/cutoff'),
    staleTime: 0,
    enabled: open,
  })
}

/** 쓰기 창구 — 봉투를 풀고, 거절이면 서버가 지은 글을 실은 ApiError. */
// 같은 탭의 다른 요청(Space 화면 · 확인한 불러오기)이 설비 편집본을 새 저장본에서 다시 세워 옛 번호의 요청이 거절됐다(409
// draft_moved) — 설비 마스터가 편집본을 다시 연다(작은 편집표 · 상세 · 가져오기 창구의 거절도 이 한 줄로 모은다).
export const DRAFT_MOVED_EVENT = 'capa-equipment-draft-moved'

export async function send<T>(method: string, path: string, body?: unknown, query = '', extra: Record<string, string> = {}): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}${query}`, {
    method,
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders(), ...extra },
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  notePairMove(response)
  const payload = (await response.json()) as Envelope<T> & { error?: string; message?: string }
  if (!response.ok) {
    if (response.status === 409 && payload.error === 'draft_moved') window.dispatchEvent(new Event(DRAFT_MOVED_EVENT))
    throw new ApiError(response.status, 'http', payload.error ?? null, payload.message ?? null)
  }
  return payload.data
}

export type SaveAnswer = { saved: boolean; message: string; version?: number }

export function saveCutoff(rows: CutoffRow[], fingerprint: string): Promise<SaveAnswer> {
  return send<SaveAnswer>('PUT', '/equipment/cutoff', { rows, fingerprint })
}

export function periodQuery(source: Source): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  const text = params.toString()
  return text ? `?${text}` : ''
}

export function saveManual(source: Source, body: { draft_id: string; expected_rev: number; saved_by: string; note: string }) {
  return send<SaveAnswer>('PUT', '/equipment/manual-downtime', body, periodQuery(source))
}

export function block<T>(data: ViewData | undefined, name: string): T | undefined {
  return data?.blocks[name] as T | undefined
}

/** 「Static 대비 일정」 고른 값(지금 패널 세션 칸 — 공정 · 조회 결과 · 표시 · 호기 필터 · 분류 · 고른 칸). 화면 값 칸에 둔다. */
export type GapPicks = {
  process: string | null
  result: string
  detail: string
  ucols: readonly string[]
  uvals: Readonly<Record<string, readonly string[]>>
  cats: readonly string[]
  /** 고른 칸 — (범위 지문, 달, 행 id). 지문이 지금 범위와 다르면 서버가 버린다(지금 open_sheet_cell). */
  cell: readonly [string, number, string] | null
}

export const GAP_EMPTY: GapPicks = {
  process: null,
  result: '가용대수 비교',
  detail: '시트',
  ucols: [],
  uvals: {},
  cats: [],
  cell: null,
}

export function gapSearch(source: Source, explore: ExploreQuery, picks: GapPicks, theme: string): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  if (explore.start) params.set('start', explore.start)
  if (explore.end) params.set('end', explore.end)
  if (picks.process) params.set('process', picks.process)
  params.set('result', picks.result)
  params.set('detail', picks.detail)
  if (picks.ucols.length) {
    params.set('ucols', JSON.stringify(picks.ucols))
    for (const column of picks.ucols) {
      const values = picks.uvals[column] ?? []
      if (values.length) params.set(`u.${column}`, JSON.stringify(values))
    }
  }
  if (picks.cats.length) params.set('cats', JSON.stringify(picks.cats))
  if (picks.cell) params.set('cell', picks.cell.join('|'))
  params.set('theme', theme)
  return `?${params.toString()}`
}

/** 「Static 대비 일정」 덩이 — 이 탭을 볼 때만 부른다(시뮬레이션 DB 를 읽는 탭). 조건을 바꾸는 동안 앞 결과를 둔다. */
export function useGapView(query: string, enabled: boolean) {
  return useQuery({
    queryKey: [SCREEN, 'gap', query],
    queryFn: () => getJson<ViewData>(`/views/available-equipment/gap${query}`),
    staleTime: RECHECK_MS,
    placeholderData: (previous) => previous,
    enabled,
  })
}

/** 시트 · 호기 목록 내려받기 주소 — 그림 테마는 빼고 고른 설비 쌍을 싣는다(내려받기는 머리를 못 실음). */
export function gapFileHref(name: 'sheet.csv' | 'sheet.xlsx' | 'units.csv' | 'units.xlsx', query: string): string {
  const params = new URLSearchParams(query)
  params.delete('theme')
  params.delete('cell')
  const pair = equipmentPairParam()
  if (pair) params.set('eq_pair', pair)
  return `${API_PREFIX}/views/available-equipment/gap/${name}?${params.toString()}`
}
