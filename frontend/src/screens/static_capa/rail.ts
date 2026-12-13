// Purpose: Static Capa 현황 요약 오른쪽 차례 줄(D3-Q4 가 static same) — 두 결과 상자(경고 기준 미달 · 확보 기준 추가 확보)마다 한 줄: 상자 제목 · 첫 지표 값(서버 글 그대로 — 결정 4).
import type { ViewData } from '../../api/queries.ts'
import type { Metric } from '../../api/types.ts'
import type { RailItem } from '../../ui/SectionRail.tsx'

export const SECTIONS = ['warning', 'secure'] as const

export function staticRail(data: ViewData | undefined): RailItem[] {
  if (!data) return []
  return SECTIONS.flatMap((section) => {
    const heading = data.blocks[`static_capa/${section}.heading`] as { text: string } | undefined
    if (!heading) return []
    const first = (data.blocks[`static_capa/${section}.metrics`] as { items: Metric[] } | undefined)?.items[0]
    return [{ key: section, label: heading.text, target: `[data-key="static_capa_${section}"]`, value: first?.value ?? null }]
  })
}
