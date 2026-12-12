// Purpose: 시험 — 200줄 넘는 내용 높이 읽기 표가 바깥 그릇(오른쪽 칸 · 본문)이 굴러도 끝 줄까지 그리고 찾기 이동이 바깥 그릇을 굴리며, 높이 상한 표는 그대로 자기 칸 스크롤로 줄을 고른다(D2 — UI-PRF-03 · G-14).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { DataTable, VIRTUAL_FROM } from './DataTable.tsx'

const ROWS = 641
const ROW_PX = 31
const HEAD_PX = 32
const PANE_TOP = 100
const PANE_BOTTOM = 700
const TABLE_TOP = 200

function table(height: TableBlock['height']): TableBlock {
  return {
    columns: [
      { name: '이름', label: '이름', kind: 'text', align: 'left' },
      { name: '수', label: '수', kind: 'number', align: 'right' },
    ],
    rows: Array.from({ length: ROWS }, (_, index) => [
      { value: `줄${index}`, text: `줄${index}` },
      { value: index, text: String(index) },
    ]),
    height,
  }
}

/** 표를 바깥 그릇(오른쪽 칸 꼴 — 세로로 구름) 안에 놓고, 그릇 scrollTop 을 따라 표 칸 자리를 돌려주는 잰 값을 심는다. */
function mount(height: TableBlock['height'], screen: string) {
  const view = render(
    <div data-testid="pane" style={{ overflowY: 'auto', height: PANE_BOTTOM - PANE_TOP }}>
      <DataTable screen={screen} name="history" table={table(height)} csv={null} />
    </div>,
  )
  const pane = view.getByTestId('pane')
  Object.defineProperty(pane, 'clientHeight', { configurable: true, value: PANE_BOTTOM - PANE_TOP })
  Object.defineProperty(pane, 'scrollHeight', { configurable: true, value: TABLE_TOP - PANE_TOP + HEAD_PX + ROWS * ROW_PX })
  const rect = (top: number, bottom: number) => ({ top, bottom, left: 0, right: 300, width: 300, height: bottom - top, x: 0, y: top, toJSON: () => ({}) }) as DOMRect
  const original = Element.prototype.getBoundingClientRect
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
    if (this === pane) return rect(PANE_TOP, PANE_BOTTOM)
    if (this.classList.contains('capa-table-scroll')) {
      const top = TABLE_TOP - pane.scrollTop
      return rect(top, top + HEAD_PX + ROWS * ROW_PX)
    }
    return original.call(this)
  })
  const scrollPane = (top: number) => {
    pane.scrollTop = top
    act(() => {
      fireEvent.scroll(pane)
    })
  }
  return { view, pane, scrollPane }
}

/** 그린 줄 이름(빈 자리 줄 뺌). */
function drawn(container: HTMLElement): string[] {
  return [...container.querySelectorAll('tbody tr:not([aria-hidden])')].map((row) => row.querySelector('td')?.textContent ?? '')
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('내용 높이 읽기 표 — 바깥 그릇 기준 줄 고르기', () => {
  it('바깥 그릇을 끝까지 굴리면 끝 줄이 그려지고, 처음에는 보이는 줄만 그린다', () => {
    expect(ROWS).toBeGreaterThan(VIRTUAL_FROM)
    const { view, scrollPane } = mount('content', 'page_rows_end')
    const first = drawn(view.container)
    expect(first[0]).toBe('줄0')
    expect(first).not.toContain(`줄${ROWS - 1}`)
    expect(first.length).toBeLessThan(100)

    scrollPane(TABLE_TOP - PANE_TOP + HEAD_PX + ROWS * ROW_PX - (PANE_BOTTOM - PANE_TOP))
    const last = drawn(view.container)
    expect(last).toContain(`줄${ROWS - 1}`)
    expect(last).not.toContain('줄0')
    expect(last.length).toBeLessThan(100)
    // 빈 자리 줄 높이 + 그린 줄 = 전체 줄(표 높이가 그대로다).
    const spacer = view.container.querySelector<HTMLElement>('tbody tr[aria-hidden]')
    expect(Number.parseFloat(spacer?.style.height ?? '0') / ROW_PX + last.length).toBe(ROWS)
  })

  it('가운데로 굴리면 그 자리 줄을 그린다', () => {
    const { view, scrollPane } = mount('content', 'page_rows_mid')
    scrollPane(TABLE_TOP - PANE_TOP + HEAD_PX + 320 * ROW_PX)
    expect(drawn(view.container)).toContain('줄320')
  })

  it('찾기 이동은 바깥 그릇을 굴려 찾은 줄을 보이고 그 줄을 그린다', () => {
    const { view, pane } = mount('content', 'page_rows_find')
    // 표는 닫힌 전체 화면 <dialog> 안이라 접근 트리 밖 — 이름으로 집는다.
    const open = view.container.querySelector<HTMLElement>('.capa-table-tools .capa-tool[aria-label="찾기"]')
    if (!open) throw new Error('찾기 단추 없음')
    fireEvent.click(open)
    const input = view.container.querySelector<HTMLInputElement>('input[aria-label="찾기"]')
    if (!input) throw new Error('찾기 칸 없음')
    fireEvent.change(input, { target: { value: '줄600' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    const bandTop = TABLE_TOP - pane.scrollTop + HEAD_PX + 600 * ROW_PX
    expect(bandTop).toBeGreaterThanOrEqual(PANE_TOP)
    expect(bandTop + ROW_PX).toBeLessThanOrEqual(PANE_BOTTOM)
    act(() => {
      fireEvent.scroll(pane)
    })
    expect(drawn(view.container)).toContain('줄600')
  })

  it('높이 상한 표는 그대로 자기 칸 스크롤로 줄을 고른다(바깥 그릇이 굴러도 그 칸 몫만)', () => {
    const { view, scrollPane } = mount(350, 'page_rows_capped')
    const first = drawn(view.container)
    expect(first[0]).toBe('줄0')
    expect(first.length).toBeLessThan(40)
    scrollPane(5000)
    expect(drawn(view.container)).toEqual(first)
    const own = view.container.querySelector<HTMLElement>('.capa-table-scroll')
    if (!own) throw new Error('표 칸 없음')
    own.scrollTop = (ROWS - 5) * ROW_PX
    act(() => {
      fireEvent.scroll(own)
    })
    expect(drawn(view.container)).toContain(`줄${ROWS - 1}`)
  })
})
