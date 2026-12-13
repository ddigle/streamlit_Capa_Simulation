// Purpose: 시험 — 필요 단축 일정 공정 카드 머리(제목 · 가로 손잡이)가 그 카드가 보이는 동안 붙고 달 머리가 그 밑에 붙는 표지를 다는지(보드 답 D3-FIT 줄 1 · UI-DAT-13 가칭), 붙은 손잡이가 세로 휠을 페이지로 넘기는지(휠 갇힘 — UI-PRF-03), 계획 · LOB 요약 머리는 그대로인지 본다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { PAGEHEAD_TRAVEL } from '../../ui/pageHead.ts'
import type { CardView } from './api.ts'
import { Lob, ProcessCard } from './parts.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const css = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/shortening.css`, 'utf8')

afterEach(() => cleanup())

const CARD: CardView = {
  process: 'DEMO 공정 A',
  name: 'DEMO 공정 A',
  original: null,
  cutoff: 'Cut-off 7일',
  badge: { status: 'shortage', text: '최대 부족 1.00대' },
  highlight: null,
  months: ['26.11', '26.12'],
  rows: [{ label: '가용대수', cells: [{ num: '1.00' }, { num: '2.00' }] }],
  units: { axis: [], lines: [], today: null, rows: [], empty: null },
  links: null,
} as unknown as CardView

function rule(selector: string): string {
  const at = css.indexOf(`${selector} {`)
  expect(at).toBeGreaterThanOrEqual(0)
  return css.slice(at, css.indexOf('}', at))
}

describe('공정 카드 머리 붙임', () => {
  it('카드 머리(제목 · 가로 손잡이)는 한 덩이, 카드는 굴림 거리를 적는 그릇, 달 머리 칸은 내려 붙는 칸이다', () => {
    const view = render(<ProcessCard card={CARD} />)
    const card = view.container.querySelector('.shk-card') as HTMLElement
    expect(card.classList.contains('capa-pagehead-box')).toBe(true)
    expect(card.style.getPropertyValue(PAGEHEAD_TRAVEL)).not.toBe('')
    const top = card.querySelector('.shk-card-top') as HTMLElement
    expect(top.querySelector('.shk-card-head')).not.toBeNull()
    expect(top.querySelector('[data-key=shk-card-scrollbar] [role=scrollbar]')).not.toBeNull()
    const heads = [...card.querySelectorAll('.shk-grid > .shk-head')]
    expect(heads).toHaveLength(3)
    expect(heads.every((cell) => cell.classList.contains('capa-pagehead-row'))).toBe(true)
  })

  it('붙은 카드 손잡이는 세로 휠을 막지 않아 페이지가 계속 내려간다(휠 갇힘 — UI-PRF-03) · 가로 휠은 달 표를 옮긴다', () => {
    const view = render(<ProcessCard card={CARD} />)
    const body = view.container.querySelector('.shk-card-body') as HTMLElement
    // happy-dom 은 배치를 하지 않는다 — 달 표가 넘치는 폭을 손으로 단다(넘치지 않으면 손잡이가 휠을 받지 않아 시험이 헛돈다).
    Object.defineProperty(body, 'clientWidth', { configurable: true, get: () => 400 })
    Object.defineProperty(body, 'scrollWidth', { configurable: true, get: () => 1600 })
    const track = view.container.querySelector('[data-key=shk-card-scrollbar] [role=scrollbar]') as HTMLElement
    const vertical = new WheelEvent('wheel', { bubbles: true, cancelable: true, deltaY: 120 })
    track.dispatchEvent(vertical)
    expect(vertical.defaultPrevented).toBe(false)
    expect(body.scrollLeft).toBe(0)
    const sideways = new WheelEvent('wheel', { bubbles: true, cancelable: true, deltaX: 120 })
    track.dispatchEvent(sideways)
    expect(sideways.defaultPrevented).toBe(true)
    expect(body.scrollLeft).toBe(120)
  })

  it('계획 · LOB 요약 머리는 붙이지 않는다(이 줄의 답 범위 밖)', () => {
    const view = render(<Lob lob={{ title: '계획 · LOB 요약', months: ['26.11'], rows: [], error: null }} />)
    expect(view.container.querySelector('.capa-pagehead-row')).toBeNull()
  })

  it('카드는 둥근 모서리를 clip 으로 잘라 붙박음이 화면 칸에 닿고, 카드 머리는 화면 칸 위 안쪽 여백만큼 올려 붙는다', () => {
    expect(rule('.shk-card')).toContain('overflow: clip;')
    const top = rule('.shk-card-top')
    expect(top).toContain('position: sticky;')
    expect(top).toContain('top: -1rem;')
  })
})
