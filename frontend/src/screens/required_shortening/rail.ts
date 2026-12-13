// Purpose: 필요 단축 일정 오른쪽 차례 줄(D3-Q4 가 rs same) — 계획 · LOB 요약 머리 한 줄 + 공정 카드마다 한 줄(이름 · 부족 점 · 서버 값). 진척 비교 회차는 진척 카드 이름(지연이면 부족 점)이다.
// 줄 글 · 값은 서버 덩이 그대로(카드 name · badge.status · rail — 결정 4). 고르개는 카드 자리(.shk-card-slot[data-process]) — 보드 줄 누름 굴림과 같은 자리.
import type { RailItem } from '../../ui/SectionRail.tsx'
import type { CardView } from './api.ts'
import type { ProgressCardView } from './progress.tsx'

function slot(process: string): string {
  return `.shk-card-slot[data-process="${process.replace(/["\\]/g, '\\$&')}"]`
}

export function shorteningRail(lobTitle: string | null | undefined, cards: readonly CardView[] | undefined, progress: readonly ProgressCardView[] | undefined): RailItem[] {
  const items: RailItem[] = []
  if (lobTitle) items.push({ key: 'lob', label: lobTitle, target: '[data-key="shk-lob"]', section: true })
  for (const card of cards ?? []) {
    items.push({ key: card.process, label: card.name, target: slot(card.process), dot: card.badge.status, value: card.rail ?? null })
  }
  for (const card of progress ?? []) {
    items.push({ key: card.process, label: card.name, target: slot(card.process), dot: card.late ? 'shortage' : null })
  }
  return items
}
