// Purpose: 시험 — UPEH 적용 기간(공정 Capa 상세 · 필요 단축 일정 두 카드)이 달 값 칸 하나이고, 「적용」 이 시작 · 끝을 한 번에 앱 값에만 적으며, 100% 면 까닭과 함께 잠기는 것.
import { cleanup, fireEvent, render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CardSlotContext } from '../../shell/slots.tsx'
import { screenValueKey, screenValues } from '../../state/screenValues.ts'
import type { UpehField } from '../required_shortening/api.ts'
import { UpehControls } from '../required_shortening/upeh.tsx'
import type { CardBlock } from './api.ts'
import { ConditionCard } from './ConditionCard.tsx'
import { SCREEN, type Upeh } from './state.ts'

const OPTIONS: [number, string][] = [
  [202611, '26.11'],
  [202612, '26.12'],
  [202701, '27.01'],
]
const MONTHS = { monthsLabel: 'UPEH 적용 기간', lockedHelp: '100% 라 고르지 않습니다.', options: OPTIONS }
const FIELD: UpehField = { group: { text: '이 세션만', help: '' }, label: 'UPEH 가정 (%)', help: '', percent: 110, start: 202611, end: 202701, none: null, swapped: null, notApplied: null, reset: null, ...MONTHS }
const BLOCK: CardBlock = { items: [], label: '공정 상세 조건', icon: 'tune', upeh: { label: 'UPEH 가정 (%)', help: '', start: 202611, end: 202701, ...MONTHS } }

const SCREENS: [string, (upeh: Upeh, setUpeh: (next: Upeh) => void) => ReactElement][] = [
  ['필요 단축 일정', (upeh, setUpeh) => <UpehControls field={FIELD} upeh={upeh} setUpeh={setUpeh} today="2026-12-15" />],
  ['공정 Capa 상세', (upeh, setUpeh) => <ConditionCard block={BLOCK} products={[]} setProducts={() => undefined} upeh={upeh} setUpeh={setUpeh} today="2026-12-15" />],
]

let slot: HTMLElement
beforeEach(() => {
  screenValues.setState({ values: { [screenValueKey(SCREEN, 'card.process_capa_detail')]: true } })
  slot = document.createElement('div')
  document.body.append(slot)
})
afterEach(() => {
  cleanup()
  document.body.replaceChildren()
  vi.unstubAllGlobals()
})

const cell = () => document.querySelector<HTMLButtonElement>('[data-key="upeh_assumption_months"] .capa-date-field') as HTMLButtonElement

describe.each(SCREENS)('%s — UPEH 적용 기간', (_name, draw) => {
  it('값 칸 하나에서 두 달을 골라 「적용」 하면 앱 값 한 번만 바뀌고 창구를 부르지 않는다', () => {
    const fetched = vi.fn<() => void>()
    vi.stubGlobal('fetch', fetched)
    const setUpeh = vi.fn<(next: Upeh) => void>()
    render(<CardSlotContext.Provider value={slot}>{draw({ percent: 110, start: null, end: null }, setUpeh)}</CardSlotContext.Provider>)
    expect(cell().textContent).toBe('26.11 → 27.01')
    fireEvent.click(cell())
    for (const month of ['2026-11', '2026-12']) fireEvent.click(document.querySelector(`[data-month-text="${month}"]`) as Element)
    expect(setUpeh).not.toHaveBeenCalled()
    fireEvent.click(document.querySelector('.capa-month-apply') as Element)
    expect(setUpeh.mock.calls).toEqual([[{ percent: 110, start: 202611, end: 202612 }]])
    expect(fetched).not.toHaveBeenCalled()
  })

  it('100% 면 잠기고 까닭 풍선 자리가 선다', () => {
    render(<CardSlotContext.Provider value={slot}>{draw({ percent: 100, start: null, end: null }, () => undefined)}</CardSlotContext.Provider>)
    expect(cell().disabled).toBe(true)
    expect(cell().closest('.capa-month-locked')).not.toBeNull()
  })
})
