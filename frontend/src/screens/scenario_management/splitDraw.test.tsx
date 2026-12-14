// Purpose: 시나리오 목록 두 칸은 기억한 왼쪽 몫이 하한(1 − 틀의 오른쪽 칸 상한 몫) 아래면 하한으로 그린다 — iX 테마 층 상한 0.5 에서 기억 몫 0.3 은 왼쪽 50%(보드 MA-NUM ③ 가).
import { cleanup, render } from '@testing-library/react'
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

/** 틀 CSS 이름 하나만 바꿔 읽는 getComputedStyle(나머지는 jsdom 값 그대로). */
function stubFrameValue(name: string, value: string): void {
  const real = window.getComputedStyle.bind(window)
  vi.stubGlobal('getComputedStyle', (node: Element, pseudo?: string | null) => {
    const style = real(node, pseudo)
    return new Proxy(style, {
      get(target, key) {
        if (key === 'getPropertyValue') return (asked: string) => (asked === name ? value : target.getPropertyValue(asked))
        const found = Reflect.get(target, key) as unknown
        return typeof found === 'function' ? (found as (...args: unknown[]) => unknown).bind(target) : found
      },
    })
  })
}

function drawnLeft(): string {
  const { container } = render(<ListManagement view={VIEW} listed={undefined} draft={EMPTY_DRAFT} setDraft={() => undefined} refresh={() => undefined} />)
  const frame = container.querySelector('[data-key=scenario_list_frame]') as HTMLElement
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
})
