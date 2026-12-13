// Purpose: 시험 — Admin 왼쪽 목록의 위 몫(--adm-list-offset)은 화면 칸(굴림 칸) 안쪽 높이로 재어 넣고, 위 높이가 바뀌어 칸이 달라지면 다시 잰다.
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AdminList } from './AdminList.tsx'

let observed: (() => void) | null = null

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  observed = null
})

function mount() {
  vi.stubGlobal(
    'ResizeObserver',
    class {
      constructor(callback: () => void) {
        observed = callback
      }
      observe() {}
      disconnect() {}
    },
  )
  const view = render(
    <div data-testid="host" style={{ overflowY: 'auto', paddingTop: '14px', paddingBottom: '40px' }}>
      <AdminList groups={[{ label: '공용 설정', items: [{ id: 'Proc Rename', label: 'Proc Rename' }] }]} active="Proc Rename" onPick={() => {}} folded={false} onFold={() => {}} />
    </div>,
  )
  return view
}

describe('Admin 왼쪽 목록 높이의 위 몫', () => {
  it('창 높이 − 화면 칸 안쪽 높이(위아래 여백을 뺀 것, 내림) — 머리 띠가 두 줄이 되어 칸이 줄면 다시 잰다', () => {
    const height = { value: 811.5 }
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      const h = this.getAttribute('data-testid') === 'host' ? height.value : 0
      return { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: h, width: 0, height: h, toJSON: () => ({}) } as DOMRect
    })
    vi.stubGlobal('innerHeight', 900)
    const view = mount()
    const nav = view.container.querySelector('.adm-list') as HTMLElement
    // 900 − floor(811.5 − 14 − 40) = 900 − 757 = 143(1280 · 1440 × 900 잰 값과 같다).
    expect(nav.style.getPropertyValue('--adm-list-offset')).toBe('143px')
    height.value = 771.5
    act(() => observed?.())
    expect(nav.style.getPropertyValue('--adm-list-offset')).toBe('183px')
    vi.restoreAllMocks()
  })
})
