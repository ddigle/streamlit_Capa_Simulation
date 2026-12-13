// Purpose: HOME 오른쪽 차례 줄(D3-Q4 가 home same) — Capa LOB 현황 · 계획 세부수량 · 주요공정 확보율 · 상세 B/N 공정 구획 제목 줄마다 한 줄(서버 구획 이름 그대로 — 결정 4).
import type { RailItem } from '../../ui/SectionRail.tsx'
import type { Sections } from './types.ts'

const ROWS = [
  ['lob', 'lob_title_row'],
  ['plan_detail', 'plan_detail_title_row'],
  ['key_process', 'key_process_title_row'],
  ['bottleneck', 'bottleneck_title_row'],
] as const

export function homeRail(sections: Sections | undefined): RailItem[] {
  if (!sections) return []
  return ROWS.map(([name, row]) => ({ key: name, label: sections[name], target: `[data-key="${row}"]`, section: true }))
}
