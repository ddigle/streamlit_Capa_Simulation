// Purpose: HOME 오른쪽 차례 줄(D3-Q4 가 home same) — Capa LOB 현황 · 계획 세부수량 · 주요공정 확보율 · 상세 B/N 공정 구획 제목 줄마다 한 줄(서버 구획 이름 그대로 — 결정 4), 판을 내리면 붙는 구획 제목 띠는 같은 높이 월 칸 쪽 빈 칸(붙지 않음)을 잰다.
import type { RailItem } from '../../ui/SectionRail.tsx'
import type { Sections } from './types.ts'

// 구획 제목 띠 셋은 라벨 칸 안이라 판을 내리면 탭 줄 밑에 붙을 수 있다(HomeBoard — 붙으면 붙은 자리를 재게 된다). 월 칸 쪽에 같은 높이로
// 선 빈 칸(HomeBoard *_title_spacer — 붙지 않음)을 대신 잰다. 「Capa LOB 현황」 제목 줄은 판 밖 상자 머리라 붙지 않는다.
const ROWS = [
  ['lob', 'lob_title_row', null],
  ['plan_detail', 'plan_detail_title_row', 'plan_detail_title_spacer'],
  ['key_process', 'key_process_title_row', 'key_process_title_spacer'],
  ['bottleneck', 'bottleneck_title_row', 'bottleneck_title_spacer'],
] as const

export function homeRail(sections: Sections | undefined): RailItem[] {
  if (!sections) return []
  return ROWS.map(([name, row, spacer]) => ({
    key: name,
    label: sections[name],
    target: `[data-key="${row}"]`,
    anchor: spacer ? `[data-key="${spacer}"]` : undefined,
    section: true,
  }))
}
