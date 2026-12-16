// Purpose: 공정 Capa 상세 창구(api/process_detail_view.py) — 화면 값 묶음 · 경로 인자 · 내려받기 주소.
// 질의 키는 state.ts 의
// viewSearch 한 곳에서 지은 글을 그대로 싣는다(테마 · 공정 · 보기 조건 · UPEH 가 모두 든다).
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { API_PREFIX, equipmentPairParam, getJson } from '../../api/client.ts'
import type { AlertNote, Conditions, Meta, TableBlock } from '../../api/types.ts'
import type { FigurePayload } from '../../charts/types.ts'
import type { KpiCompare, KpiSpark, KpiVerdict } from '../../ui/kit/KpiCard.tsx'
import { SCREEN } from './state.ts'

const BASE = '/views/process-capa-detail'
export const RECHECK_MS = 30_000

export type Badge = { color: string; text: string }
export type Step = { label: string; help: string; disabled: boolean; process?: string; month?: number | null; name?: string }
export type KpiItem = {
  label: string
  value: string
  tone: string
  note: string | null
  help: string | null
  /** 개편 views-19 · 21 · 20 — 최저 확보율 칸의 판정 글자 · 비교 셋(앞 달 ▲▼ · 확보 기준 · 경고 기준) · 뒤 꺾은선. */
  verdict?: KpiVerdict | null
  compare?: KpiCompare[] | null
  spark?: KpiSpark | null
}
export type Picker = { label: string; options: [string, string][]; value: string; help: string | null }
export type EvidenceCard = { title: string; formula: string; notes: string[]; reference: boolean }
export type EvidenceMonth = {
  heading: string
  previous: string
  next: string
  cards: EvidenceCard[]
  next_screens: { owned: string | null; mismatch: string | null; schedule: string | null }
}
/** 판 안을 세로로 굴리는 동안 판 위에 다시 세우는 머리 줄 — 그림 머리 줄과 같은 글(라벨 칸 「구분 · 공정」 · 달 글) · 글 크기 · 라벨 왼쪽
 *  들임, 부족 달 자리(머리 아래끝 띠)와 그 띠 높이(px). 옛 응답은 없다. */
export type FrameHead = { label: string; months: string[]; label_font: number; font: number; inset: number; shortage: number[]; strip_px: number }
export type Frame = {
  months: number[]
  height: number
  header_height: number
  head?: FrameHead
  column_px: number
  label_px: number
  narrow_label_px: number
  visible_months: number
  scrollbar_px: number
  outer_px: number
  border_px: number
  underline_px: number
  colors: { accent: string; strong: string; shortage?: string }
  hidden_units: number
  hidden_arrow_units: number
}
export type Tools = {
  sections: { caption: string; options: [string, string][]; opened: string[]; help: string }
  basis: Picker | null
  units_view: Picker | null
  expand: { label: string; on: boolean; disabled: boolean; help: string }
  split: { caption: string; options: string[]; value: string } | null
  downloads: {
    menu: string
    csv: { label: string; file_name: string } | null
    xlsx: { label: string; file_name: string }
  }
  more: { key: 'show_all_units' | 'show_all_arrows'; label: string; on: boolean }[]
}
export type Inverse = { key: string; text: string; help: string; value?: number | null; up?: boolean }
export type CardBlock = {
  items: string[]
  label: string
  icon: string
  products?: { label: string; options: [string, string][]; chosen: string[]; placeholder: string; help: string }
  group?: { icon: string; strong: string; text: string; help: string }
  upeh?: {
    label: string
    help: string
    options?: [number, string][]
    percent?: number
    /** 적용 구간 값 칸의 이름 · 100% 라 잠긴 까닭. */
    monthsLabel: string
    lockedHelp: string
    start?: number | null
    end?: number | null
    swapped?: string | null
    none?: string
  }
  inverse?: Inverse[]
}
export type Entry = {
  process: string
  month: number
  scroll_month: number | null
  source: string | null
  reopen: string | null
  options: [string, string][]
  shortening_link_help: string | null
}

export type Blocks = {
  title?: { items: string[] }
  conditions?: Conditions
  alerts?: { items: AlertNote[] }
  error?: { code: string; message: string | null; mark: string | null; next: string | null; line: string | null }
  empty?: { items: string[] }
  'card.condition'?: CardBlock
  header?: { items: string[]; label: string; badges: Badge[] }
  steps?: { previous: Step; following: Step; position: string; help: string }
  links?: {
    constraint: { label: string; icon: string; disabled: boolean; help: string | null; process: string; locked?: boolean }
    home: { label: string; icon: string }
  }
  effect?: { icon: string; text: string; help: string }
  bands?: {
    origin: { icon: string; text: string } | null
    card: { icon: string; text: string; help: string; back: { label: string; help: string } } | null
    /** 목록에서 들어온 길(개편 views-23 Static Capa · views-08 산출 결과) — 출처 띠 + 돌아가기(그 화면 id). */
    route?: { icon: string; text: string; back: { label: string; screen: 'static_capa' | 'calculation_result'; help: string } }
  }
  kpis?: { items: KpiItem[] }
  tools?: Tools
  'canvas.labels'?: FigurePayload
  'canvas.months'?: FigurePayload
  'canvas.frame'?: Frame
  absent?: { mark: string | null; next: string | null; line: string | null; help: string | null }
  'evidence.months'?: Record<string, EvidenceMonth>
  entry?: Entry
  closing?: {
    marks: { icon: string; text: string; help: string }[]
    link: { label: string; help: string | null } | null
  }
}

export type ViewBundle = { blocks: Record<string, unknown>; meta: Meta & { applied?: [number, number] } }

/** 덩이 id 의 화면 머리를 뗀 이름으로 읽는다(`process_capa_detail/kpis` → `kpis`). */
export function screenBlocks(bundle: ViewBundle | undefined): Blocks {
  const out: Record<string, unknown> = {}
  for (const [id, value] of Object.entries(bundle?.blocks ?? {})) {
    if (id.startsWith(`${SCREEN}/`)) out[id.slice(SCREEN.length + 1)] = value
  }
  return out as Blocks
}

export function useProcessDetail(search: string, enabled: boolean) {
  return useQuery({
    queryKey: [SCREEN, 'view', search],
    queryFn: () => getJson<ViewBundle>(`${BASE}?${search}`),
    staleTime: RECHECK_MS,
    enabled,
    placeholderData: keepPreviousData,
  })
}

export type RouteFactors = {
  table: TableBlock | null
  meta: {
    month: number
    upeh: { text: string; help: string } | null
    error?: string
    /** 「데이터 Error」 마크 두 칸 글(서버 MARK_LABEL · MARK_NEXT). */
    mark?: string
    next?: string
    empty?: string
    common: string | null
    excluded?: { caption: string; table: TableBlock }
  } | null
}

/** 「경로별 인자」 — 펼칠 때만 받는다(그 달 하나). 같은 화면 질의에 달(`at`)만 더한다. */
export function useRouteFactors(search: string, month: number | null, enabled: boolean) {
  return useQuery({
    queryKey: [SCREEN, 'route-factors', search, month],
    queryFn: async (): Promise<RouteFactors> => {
      const params = new URLSearchParams(search)
      params.delete('theme')
      if (month !== null) params.set('at', String(month))
      const bundle = await getJson<ViewBundle>(`${BASE}/route-factors?${params.toString()}`)
      return {
        table: (bundle.blocks[`${SCREEN}/route_factors`] as TableBlock | undefined) ?? null,
        meta: (bundle.blocks[`${SCREEN}/route_factors.meta`] as RouteFactors['meta']) ?? null,
      }
    },
    staleTime: RECHECK_MS,
    enabled: enabled && month !== null,
  })
}

/** 내려받기 주소 — 서버가 누를 때 짓는다(가정 계획이면 첫 열 · 이름에 표지). 테마는 싣지 않는다. */
export function fileHref(kind: 'units.csv' | 'sheet.xlsx', search: string): string {
  const params = new URLSearchParams(search)
  params.delete('theme')
  const pair = equipmentPairParam()
  if (pair) params.set('eq_pair', pair)
  return `${API_PREFIX}${BASE}/${kind}?${params.toString()}`
}
