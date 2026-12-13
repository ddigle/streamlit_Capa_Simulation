// Purpose: 시험 — 필요 단축 일정 달 표 가로 굴림 한 값(D3-Q3 가 · UI-DAT-13 가칭): 계획 · LOB 요약과 공정 카드 달 표가 한 무리(shk-months)로 함께 구르고, 호기 일정 줄(날짜 축)은 무리 밖이다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { SCROLL_X_ATTR } from '../../ui/sharedScrollX.ts'
import type { CardView } from './api.ts'
import { Lob, MONTHS_GROUP, ProcessCard } from './parts.tsx'

afterEach(cleanup)

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const INDEX = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/index.tsx`, 'utf8')

const CARD: CardView = {
  process: 'DEMO 공정 A',
  name: 'DEMO 공정 A',
  original: null,
  cutoff: 'Cut-off 7일',
  badge: { status: 'shortage', text: '최대 부족 1.00대 · 단축 1대 · 신규 0대' },
  highlight: null,
  months: ['26.11', '26.12'],
  rows: [{ label: '가용대수', cells: [{ num: '1.00' }, { num: '2.00' }] }],
  units: {
    axis: [{ text: '26.11', left: 0 }],
    lines: [],
    today: null,
    rows: [{ name: 'DEMO-E-A01', title: 'DEMO-E-A01', kind: 'cut', result: '−3일', dates: [['현재', '12.01']], marks: { target: 10, current: 20, width: 10 } }],
    empty: null,
  },
  links: null,
}

describe('달 표 가로 굴림 한 값', () => {
  it('계획 · LOB 요약과 공정 카드 달 표는 한 무리 — 호기 일정 줄은 무리 밖', () => {
    const lob = render(<Lob lob={{ title: '계획 · LOB 요약', months: ['26.11', '26.12'], rows: [], error: null }} />)
    expect(lob.container.querySelectorAll(`[${SCROLL_X_ATTR}="${MONTHS_GROUP}"]`)).toHaveLength(1)
    cleanup()
    const card = render(<ProcessCard card={CARD} />)
    const grouped = [...card.container.querySelectorAll(`[${SCROLL_X_ATTR}]`)]
    expect(grouped.map((element) => element.getAttribute(SCROLL_X_ATTR))).toEqual([MONTHS_GROUP])
    expect(grouped[0]?.querySelector('.shk-grid')).not.toBeNull()
    expect(card.container.querySelector(`.shk-units [${SCROLL_X_ATTR}]`)).toBeNull()
  })

  it('화면 뿌리가 그 무리를 한 값으로 묶는다', () => {
    expect(INDEX).toContain('useSharedScrollX(rootRef, MONTHS_GROUP)')
  })
})
