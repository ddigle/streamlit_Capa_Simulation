// Purpose: 시나리오 목록 두 칸은 기억한 왼쪽 몫이 하한(1 − 틀의 오른쪽 칸 상한 몫) 아래면 하한으로 그리고, ← → 는 오른쪽 칸 상한 폭(iX 760)까지 넣은 하한에서 걷는다 — 보드 MA-NUM ③ 가.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { EMPTY_DRAFT, type ScenarioView } from '../../api/scenarioMgmt.ts'
import { ListManagement } from './ListManagement.tsx'

vi.mock('./DetailPanel.tsx', () => ({ DetailPanel: () => null }))
vi.mock('./CheckPanel.tsx', () => ({ CheckPanel: () => null }))
vi.mock('./SidePanels.tsx', () => ({ ChangesPanel: () => null, HistoryPanel: () => null, ArchivePanel: () => null }))

const SPLIT_KEY = 'capa-scenario-list-side-react-v1'

const VIEW = {
  blocks: {},
  official_lock: null,
  ui: { sides: ['상세'], can: { list_edit: false }, texts: { list_empty: 'DEMO 빈 목록' } },
} as unknown as ScenarioView

/** 틀 CSS 이름 몇만 바꿔 읽는 getComputedStyle(나머지는 jsdom 값 그대로). */
function stubFrameValue(name: string, value: string, more: Record<string, string> = {}): void {
  const real = window.getComputedStyle.bind(window)
  const values: Record<string, string> = { [name]: value, ...more }
  vi.stubGlobal('getComputedStyle', (node: Element, pseudo?: string | null) => {
    const style = real(node, pseudo)
    return new Proxy(style, {
      get(target, key) {
        if (key === 'getPropertyValue') return (asked: string) => (asked in values ? (values[asked] ?? '') : target.getPropertyValue(asked))
        const found = Reflect.get(target, key) as unknown
        return typeof found === 'function' ? (found as (...args: unknown[]) => unknown).bind(target) : found
      },
    })
  })
}

function mount(): HTMLElement {
  const { container } = render(<ListManagement view={VIEW} listed={undefined} draft={EMPTY_DRAFT} setDraft={() => undefined} refresh={() => undefined} />)
  return container.querySelector('[data-key=scenario_list_frame]') as HTMLElement
}

function drawnLeft(): string {
  return mount().style.getPropertyValue('--smg-left')
}

/** 칸막이 ← → 한 번 뒤 그린 왼쪽 몫 — 틀 안 폭(jsdom 은 안 여백 0)을 주고 누른다. */
function stepped(width: number, key: 'ArrowLeft' | 'ArrowRight'): string {
  // 한 걸음도 이 브라우저에 남는다 — 걸음마다 기억 몫 0.3 에서 시작한다.
  window.localStorage.setItem(SPLIT_KEY, '0.3')
  const frame = mount()
  Object.defineProperty(frame, 'clientWidth', { configurable: true, value: width })
  const grip = frame.querySelector('.smg-splitter-grip') as HTMLElement
  fireEvent.keyDown(grip, { key })
  return frame.style.getPropertyValue('--smg-left')
}

afterEach(() => {
  cleanup()
  window.localStorage.clear()
  vi.unstubAllGlobals()
})

describe('시나리오 목록 두 칸 — 그리는 왼쪽 몫', () => {
  it('기억 몫 0.3 은 틀 상한 0.5 에서 왼쪽 50% 로 그린다', () => {
    window.localStorage.setItem(SPLIT_KEY, '0.3')
    stubFrameValue('--capa-split-right-max', '0.5')
    expect(drawnLeft()).toBe('50.00%')
  })

  it('지금 상한 0.75 에서는 기억 몫 0.3 그대로다', () => {
    window.localStorage.setItem(SPLIT_KEY, '0.3')
    stubFrameValue('--capa-split-right-max', '0.75')
    expect(drawnLeft()).toBe('30.00%')
  })

  it('← → 는 오른쪽 칸 상한 폭 760(iX)까지의 하한에서 걷는다 — 넓은 틀(안 폭 1594)은 왼쪽 51.57%, 좁은 틀(1100)은 몫 하한 50%(검토 R6)', () => {
    window.localStorage.setItem(SPLIT_KEY, '0.3')
    stubFrameValue('--capa-split-right-max', '0.5', { '--capa-split-right-cap': '760px' })
    // 오른쪽 칸 = 1594 × (1 − 몫) − 12 = 760 → 몫 = 1 − 772 / 1594.
    expect(stepped(1594, 'ArrowLeft')).toBe(`${((1 - 772 / 1594) * 100).toFixed(2)}%`)
    cleanup()
    expect(stepped(1594, 'ArrowRight')).toBe(`${((1 - 772 / 1594 + 0.02) * 100).toFixed(2)}%`)
    cleanup()
    expect(stepped(1100, 'ArrowLeft')).toBe('50.00%')
  })

  it('지금 겉(상한 폭 창 폭 — px 아님)에서는 몫 하한만 — 기억 몫 0.3 에서 한 걸음', () => {
    window.localStorage.setItem(SPLIT_KEY, '0.3')
    stubFrameValue('--capa-split-right-max', '0.75', { '--capa-split-right-cap': '100vw' })
    expect(stepped(1594, 'ArrowLeft')).toBe('28.00%')
  })

  it('← → 한 걸음도 끌기처럼 이 브라우저에 남는다(공용 칸막이 손잡이 — UI-PRF-04)', () => {
    stubFrameValue('--capa-split-right-max', '0.75', { '--capa-split-right-cap': '100vw' })
    const drawn = stepped(1200, 'ArrowRight')
    expect(`${(Number(window.localStorage.getItem(SPLIT_KEY)) * 100).toFixed(2)}%`).toBe(drawn)
  })
})
