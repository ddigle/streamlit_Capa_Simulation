// Purpose: 시험 — 공용 풍선 부품으로 모은 두 갈래(표 부품 잠긴 단추 GridTip · HOME 공정 타일)가 지금 꼴 · 여는 길 그대로인지(개편 shell-13).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { createElement } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { GridTip } from '../screens/available_equipment_status/GridTip.tsx'
import type { HomeView } from '../screens/home/api.ts'
import { ProcessFilterDialog } from '../screens/home/HomeDialogs.tsx'
import type { PickerItem, ProcessFilter } from '../screens/home/types.ts'
import { HOME_TOGGLE_DEFAULTS } from '../state/home.ts'
import { Help as TipHelp, TIP_DELAY_FALLBACK_MS } from './Tip.tsx'

let systemTime = Date.now()
beforeEach(() => {
  vi.useFakeTimers()
  systemTime += 3_600_000
  vi.setSystemTime(systemTime)
})
afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

const shown = (root: ParentNode = document) => [...root.querySelectorAll<HTMLElement>('[role="tooltip"]')].filter((node) => !node.hidden)

function advance(ms: number) {
  act(() => {
    vi.advanceTimersByTime(ms)
  })
}

function keyboardFocus(node: HTMLElement) {
  fireEvent.keyDown(document.body, { key: 'Tab' })
  act(() => node.focus())
}

function pressFocus(node: HTMLElement) {
  fireEvent.pointerDown(node, { pointerType: 'mouse' })
  act(() => node.focus())
}

describe('표 부품 잠긴 단추 풍선(GridTip — 공용 부품 grid 갈래)', () => {
  function draw(reason = '설비명을 치면 누를 수 있습니다') {
    render(
      <GridTip reason={reason} testId="demo_tip">
        <button type="button" disabled>
          불러오기
        </button>
      </GridTip>,
    )
    return screen.getByTestId('demo_tip')
  }

  it('지금 꼴 그대로 — 감싼 칸 안 .eqm-tip 글 상자(늘 글을 지님) · 꺼진 동안 감싼 칸이 탭 자리 · 닫힌 동안 hidden', () => {
    const host = draw()
    expect(host.className).toBe('eqm-tip-host')
    expect(host.getAttribute('tabindex')).toBe('0')
    const bubble = host.querySelector('[role="tooltip"]') as HTMLElement
    expect(bubble.className).toBe('eqm-tip')
    expect(bubble.textContent).toBe('설비명을 치면 누를 수 있습니다')
    expect(bubble.hidden).toBe(true)
    expect(host.getAttribute('aria-describedby')).toBe(bubble.id)
    // 창 고정 자리를 재지 않는다 — 자리는 gridTip.css(단추 오른쪽 끝 · 위 6px).
    expect(bubble.style.left).toBe('')
  })

  it('마우스는 앱 전체 지연 뒤에 뜨고(0.999초엔 없음) 떼면 곧바로 닫힌다 — 지금 :hover 꼴', () => {
    const host = draw()
    fireEvent.pointerEnter(host, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS - 1)
    expect(shown()).toHaveLength(0)
    advance(1)
    expect(shown().map((node) => node.textContent)).toEqual(['설비명을 치면 누를 수 있습니다'])
    fireEvent.pointerLeave(host, { pointerType: 'mouse' })
    expect(shown()).toHaveLength(0)
  })

  it('키보드 초점은 곧바로 뜨고 마우스가 지나가도 남으며, 초점을 잃으면 닫힌다 · 누른 초점은 열지 않는다(지금 :focus-visible)', () => {
    const host = draw()
    keyboardFocus(host)
    expect(shown()).toHaveLength(1)
    fireEvent.pointerEnter(host, { pointerType: 'mouse' })
    fireEvent.pointerLeave(host, { pointerType: 'mouse' })
    expect(shown()).toHaveLength(1)
    act(() => host.blur())
    expect(shown()).toHaveLength(0)
    pressFocus(host)
    advance(2000)
    expect(shown()).toHaveLength(0)
  })

  it('Esc · 한 번에 하나와 무관 — 공용 ⓘ 풍선이 떠도 열린 표 부품 풍선은 남는다', () => {
    const host = draw()
    render(<TipHelp text="DEMO 도움말" markdown={false} />)
    keyboardFocus(host)
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(shown()).toHaveLength(1)
    fireEvent.pointerEnter(screen.getByRole('button', { name: '도움말' }), { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS)
    expect(shown().map((node) => node.textContent)).toEqual(['설비명을 치면 누를 수 있습니다', 'DEMO 도움말'])
  })
})

describe('HOME 공정 타일 풍선(공용 부품 tile 갈래)', () => {
  const item = (process: string, rate: string): PickerItem => ({
    process,
    label: process,
    group: 'shortfall',
    rate,
    mark: null,
    tip_on: `${process}\n확보율 ${rate} · 켜짐`,
    tip_off: `${process}\n확보율 ${rate} · 꺼짐`,
  })
  const filter: ProcessFilter = {
    title: '공정 필터',
    help: '도움말',
    apply_help: '적용',
    options: ['DEMO_A', 'DEMO_B'],
    applied: ['DEMO_A', 'DEMO_B'],
    included: ['DEMO_A', 'DEMO_B'],
    sections: [{ group: 'shortfall', title: '부족' }],
    no_shortfall: null,
    items: [item('DEMO_A', '91%'), item('DEMO_B', '88%')],
    group_buttons: [],
    labels: { DEMO_A: 'DEMO_A', DEMO_B: 'DEMO_B' },
  }
  const view: HomeView = { toggles: { ...HOME_TOGGLE_DEFAULTS }, basis: null, preset: null, include: null, seen: null, comparison: null, theme: 'light' }

  async function drawTiles() {
    HTMLDialogElement.prototype.showModal ??= function showModal(this: HTMLDialogElement) {
      this.setAttribute('open', '')
    }
    const body = { data: { blocks: { 'home/process_filter': filter }, meta: { period: [202601, 202612], revision: 'r1', source: 'revision:r1' } } }
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } }))),
    )
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(createElement(QueryClientProvider, { client }, createElement(ProcessFilterDialog, { open: true, source: { revision: 'r1', period: [202601, 202612] }, view })))
    await act(async () => {
      await vi.runAllTimersAsync()
    })
    return [...document.querySelectorAll<HTMLButtonElement>('.capa-home-tile')]
  }

  it('마우스만 — 앱 전체 지연 뒤 타일 안에 지금 꼴 상자(여러 줄 글)가 서고 떼면 곧바로 사라지며, 닫힌 동안 글이 없다', async () => {
    const [first] = await drawTiles()
    if (!first) throw new Error('타일 없음')
    expect(first.hasAttribute('data-tip')).toBe(false)
    expect(first.querySelector('[role="tooltip"]')).toBeNull()
    fireEvent.pointerEnter(first, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS - 1)
    expect(first.querySelector('[role="tooltip"]')).toBeNull()
    advance(1)
    const bubble = first.querySelector('[role="tooltip"]') as HTMLElement
    expect(bubble.className).toBe('capa-home-tile-tip')
    expect(bubble.textContent).toBe('DEMO_A\n확보율 91% · 켜짐')
    // 눌러 끄면 같은 자리 글이 바뀐다(마우스가 남은 동안 열린 채).
    fireEvent.click(first)
    expect(first.querySelector('[role="tooltip"]')?.textContent).toBe('DEMO_A\n확보율 91% · 꺼짐')
    fireEvent.pointerLeave(first, { pointerType: 'mouse' })
    expect(first.querySelector('[role="tooltip"]')).toBeNull()
  })

  it('초점 · Esc 와 무관 — 키보드로 닿아도 뜨지 않고 이웃 타일은 늘 앱 전체 지연(이어 가기 밖)', async () => {
    const [first, second] = await drawTiles()
    if (!first || !second) throw new Error('타일 없음')
    keyboardFocus(first)
    advance(2000)
    expect(first.querySelector('[role="tooltip"]')).toBeNull()
    fireEvent.pointerEnter(first, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS)
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(first.querySelector('[role="tooltip"]')).not.toBeNull()
    fireEvent.pointerLeave(first, { pointerType: 'mouse' })
    fireEvent.pointerEnter(second, { pointerType: 'mouse' })
    advance(TIP_DELAY_FALLBACK_MS - 1)
    expect(second.querySelector('[role="tooltip"]')).toBeNull()
    advance(1)
    expect(second.querySelector('[role="tooltip"]')?.textContent).toBe('DEMO_B\n확보율 88% · 켜짐')
  })
})
