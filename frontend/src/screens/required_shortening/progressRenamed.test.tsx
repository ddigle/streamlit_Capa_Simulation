// Purpose: 시험 — 진척 비교 카드의 「이름 바꿈」 표지: 기준선 뒤에 이름이 바뀐 호기 줄만 상태 배지 바로 뒤에 표지 하나가 서고, 기준선 때 이름은 줄 풍선(서버 글)에만 있다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { ProgressCard, type ProgressCardView } from './progress.tsx'

afterEach(cleanup)

const row = (name: string, renamed: string | null, title: string) => ({
  name,
  title,
  badge: { text: '개선', tone: 'accent' as const },
  renamed,
  late: null,
  movement: '필요 +5일',
  manager: null,
  lanes: [null, null] as [null, null],
  past: { text: '03.16 → 03.02 ', bold: '−14일' },
  now: { text: '03.16 → 03.07 ', bold: '−9일' },
})

const CARD: ProgressCardView = {
  process: 'DEMO_P03',
  name: 'DEMO_P03',
  original: null,
  cutoff: null,
  units: {
    axis: [],
    lines: [],
    today: null,
    empty: null,
    rows: [row('EQ-D31', '이름 바꿈', 'EQ-D31 · 기준선 때 이름 EQ-D07 · 상태 개선'), row('EQ-D08', null, 'EQ-D08 · 상태 개선')],
  },
  outside: false,
}

describe('진척 비교 카드 「이름 바꿈」 표지', () => {
  it('이름이 바뀐 줄만 상태 배지 뒤에 표지가 서고 그때 이름은 풍선에만 있다', () => {
    const { container } = render(<ProgressCard card={CARD} />)
    const [renamed, same] = [...container.querySelectorAll<HTMLElement>('.shk-prog-unit[title]')]
    const badges = [...(renamed?.querySelectorAll('.shk-prog-meta .shk-prog-badge') ?? [])]
    expect(badges.map((badge) => badge.textContent)).toEqual(['개선', '이름 바꿈'])
    expect(badges[1]?.getAttribute('data-tone')).toBe('muted')
    expect(renamed?.title).toContain('기준선 때 이름 EQ-D07')
    expect(container.textContent).not.toContain('EQ-D07')
    expect(same?.querySelectorAll('.shk-prog-badge')).toHaveLength(1)
  })
})
