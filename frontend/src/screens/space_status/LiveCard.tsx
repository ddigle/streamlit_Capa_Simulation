// Purpose: 「Space 조건」 카드의 새 색 기준 줄 — 원천 표지(풍선)와 「다시 만들기」. 배치 편집 중에는 표지 없이 단추만 잠긴 채 서고 까닭은 풍선이다.
import type { CardLive } from './api.ts'
import { StButton, StCaption } from './widgets.tsx'

export function LiveCard(props: { view: NonNullable<CardLive['picked']>; onRemake: () => void }) {
  const { mark, remake } = props.view
  return (
    <div className="capa-space-row" data-testid="capa-space-live">
      {mark ? <StCaption icon={mark.icon} text={mark.text} help={mark.help} testId="capa-space-live-mark" /> : null}
      <StButton
        label={remake.label}
        icon="refresh"
        disabled={remake.lock !== null}
        help={remake.lock ?? remake.help}
        onClick={props.onRemake}
        testId="capa-space-live-remake"
      />
    </div>
  )
}
