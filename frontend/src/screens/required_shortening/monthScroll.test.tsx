// Purpose: 시험 — 필요 단축 일정 달 표 가로 굴림 한 값(D3-Q3 가 · UI-DAT-13 가칭): 계획 · LOB 요약과 공정 카드 달 표가 한 무리(shk-months)로 함께 구르고, 붙은 카드 머리 손잡이로 굴리면 다른 카드 몸 · 손잡이도 같은 자리로 오며, 호기 일정 줄(날짜 축)은 무리 밖이다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { useRef } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { SCROLL_X_ATTR, useSharedScrollX } from '../../ui/sharedScrollX.ts'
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

  it('붙은 카드 머리 손잡이(→ · End)로 굴리면 같은 무리 다른 카드의 몸과 그 손잡이도 같은 자리로 온다', () => {
    function Cards() {
      const root = useRef<HTMLDivElement>(null)
      useSharedScrollX(root, MONTHS_GROUP)
      return (
        <div ref={root}>
          <ProcessCard card={CARD} />
          <ProcessCard card={{ ...CARD, process: 'DEMO 공정 B', name: 'DEMO 공정 B' }} />
        </div>
      )
    }
    const view = render(<Cards />)
    const bodies = [...view.container.querySelectorAll<HTMLElement>('.shk-card-body')]
    const tracks = [...view.container.querySelectorAll<HTMLElement>('[data-key=shk-card-scrollbar] [role=scrollbar]')]
    expect([bodies.length, tracks.length]).toEqual([2, 2])
    // happy-dom 은 배치도 굴림 알림도 없다 — 몸은 보이는 폭 400 · 내용 1600(끝 1200), 바꾼 가로 자리는 브라우저처럼 끝에서 멈추고
    // 굴림 알림을 낸다. 손잡이 길 폭도 단다(폭 0 이면 손잡이 자리 값이 늘 0 이라 시험이 헛돈다).
    for (const body of bodies) {
      let left = 0
      Object.defineProperty(body, 'clientWidth', { configurable: true, get: () => 400 })
      Object.defineProperty(body, 'scrollWidth', { configurable: true, get: () => 1600 })
      Object.defineProperty(body, 'scrollLeft', {
        configurable: true,
        get: () => left,
        set: (value: number) => {
          const next = Math.min(Math.max(value, 0), 1200)
          if (next === left) return
          left = next
          body.dispatchEvent(new Event('scroll'))
        },
      })
      fireEvent.scroll(body)
    }
    for (const track of tracks) Object.defineProperty(track, 'clientWidth', { configurable: true, get: () => 380 })
    for (const body of bodies) fireEvent.scroll(body)
    const [first, second] = tracks as [HTMLElement, HTMLElement]
    fireEvent.keyDown(first, { key: 'ArrowRight' })
    expect(bodies.map((body) => body.scrollLeft)).toEqual([80, 80])
    expect(tracks.map((track) => track.getAttribute('aria-valuenow'))).toEqual(['7', '7'])
    fireEvent.keyDown(first, { key: 'End' })
    expect(bodies.map((body) => body.scrollLeft)).toEqual([1200, 1200])
    expect(tracks.map((track) => track.getAttribute('aria-valuenow'))).toEqual(['100', '100'])
    // 둘째 카드 손잡이로 굴려도 첫 카드가 따라온다.
    fireEvent.keyDown(second, { key: 'ArrowLeft' })
    expect(bodies.map((body) => body.scrollLeft)).toEqual([1120, 1120])
    expect(tracks.map((track) => track.getAttribute('aria-valuenow'))).toEqual(['93', '93'])
  })
})
