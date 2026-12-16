// Purpose: 시나리오 관리 「월 머지」 · 「부대공정 얹기」 창구 부르기 — 미리보기(읽기)와 그 값 꼴(서버가 지은 글 · 표 칸 그대로).
import { useQuery } from '@tanstack/react-query'
import { getJson } from './client.ts'
import type { TableData } from './scenarioMgmt.ts'

/** 값 줄(지금 st.caption("**이름** :orange[값] · 꼬리", help=)). */
export type ValueLine = { label: string; value: string; tone?: 'orange' | 'red'; tail?: string; help?: string }

/** 저장 칸 — 등급 밖이면 서버가 싣지 않는다. 리비전 막힘 · 월 없음이면 `error` 만. */
export type DeriveSave = {
  error?: string
  provenance?: string
  default_name?: string
  virtual?: { label: string; table: TableData } | null
}

export type MergePolicy = 'reject' | 'base' | 'donor'

export type MergePreview = {
  locked: boolean
  error: string | null
  comparison?: TableData
  /** 덧붙일 쪽 리비전에 있는 달(오름차순 — 중간이 빌 수 있다). */
  months?: { value: number; label: string }[]
  /** 서버 업무 오늘 — 달 판의 「이번 달부터」. */
  today?: string
  start?: number
  end?: number
  overlap?: { count: number; options: { value: MergePolicy; label: string }[] }
  policy?: MergePolicy
  merge_error?: string
  sources?: TableData
  axis?: string
  /** 빈 달 값 줄(12개 월표 미리보기 위). */
  empty?: ValueLine
  preview?: TableData
  blocking?: string[]
  /** 막는 결손 아래 값 줄 — 계획 키 결손 · 부대공정 섞임 · 가상·실제 섞임 · 보존 안 함. */
  lines?: ValueLine[]
  save?: DeriveSave | null
}

export type MergeRequest = { base: string; donor: string; start: number | null; end: number | null; policy: MergePolicy }

function mergeQuery(request: MergeRequest): string {
  const params = new URLSearchParams({ base: request.base, donor: request.donor, policy: request.policy })
  if (request.start !== null) params.set('start', String(request.start))
  if (request.end !== null) params.set('end', String(request.end))
  return params.toString()
}

export function useMergePreview(request: MergeRequest | null) {
  return useQuery({
    queryKey: ['scenario_management', 'merge_preview', request],
    queryFn: () => getJson<MergePreview>(`/scenario-mgmt/merge/preview?${mergeQuery(request as MergeRequest)}`),
    enabled: request !== null,
    placeholderData: (previous) => previous,
  })
}

export type ExtraPreview = {
  active: number | null
  refusal?: string
  mixed?: TableData
  caption?: string
  outcomes?: TableData
  save?: DeriveSave | null
}

export function useExtraPreview(revision: string | null) {
  return useQuery({
    queryKey: ['scenario_management', 'extra_preview', revision],
    queryFn: () => getJson<ExtraPreview>(`/scenario-mgmt/extra/preview?revision=${encodeURIComponent(revision ?? '')}`),
    enabled: revision !== null,
  })
}
