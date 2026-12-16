// Purpose: 시험 — 200줄 넘는 내용 높이 읽기 표가 바깥 그릇(오른쪽 칸 · 본문)이 굴러도 끝 줄까지 그리고 찾기 이동이 바깥 그릇을 굴리며(찾기 상자는 그릇 위끝에 붙고 위로 옮긴 줄은 그 아래에 선다), 높이 상한 표는 그대로 자기 칸 스크롤로 줄을 고른다(D2 — UI-PRF-03 · G-14).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { DataTable, VIRTUAL_FROM } from './DataTable.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/ui/'))}/styles/screens.css`, 'utf8')

/** 선택자 하나가 든 규칙들의 선언(뒤 규칙이 앞을 덮음). 주석은 걷는다. */
function rule(selector: string): Record<string, string> {
  const text = CSS.replace(/\/\*[\s\S]*?\*\//g, '')
  const out: Record<string, string> = {}
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

const ROWS = 641
// 찾기 상자 — 붙는 자리 top(screens.css .capa-find) · 잰 높이(샘플 관측 1440 창 58px).
const FIND_TOP_PX = 8
const FIND_BOX_PX = 58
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

/** 찾기 상자를 열고 글을 친다 — 상자에 CSS 자리(top)와 잰 높이를 심는다(시험 판은 배치를 재지 않는다). */
function openFind(container: HTMLElement, text: string): HTMLInputElement {
  // 표는 닫힌 전체 화면 <dialog> 안이라 접근 트리 밖 — 이름으로 집는다.
  const open = container.querySelector<HTMLElement>('.capa-table-tools .capa-tool[aria-label="찾기"]')
  if (!open) throw new Error('찾기 단추 없음')
  fireEvent.click(open)
  const box = container.querySelector<HTMLElement>('.capa-find')
  const input = container.querySelector<HTMLInputElement>('input[aria-label="찾기"]')
  if (!box || !input) throw new Error('찾기 칸 없음')
  box.style.top = `${FIND_TOP_PX}px`
  Object.defineProperty(box, 'offsetHeight', { configurable: true, value: FIND_BOX_PX })
  fireEvent.change(input, { target: { value: text } })
  return input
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
    const input = openFind(view.container, '줄600')
    fireEvent.keyDown(input, { key: 'Enter' })
    const bandTop = TABLE_TOP - pane.scrollTop + HEAD_PX + 600 * ROW_PX
    expect(bandTop).toBeGreaterThanOrEqual(PANE_TOP)
    expect(bandTop + ROW_PX).toBeLessThanOrEqual(PANE_BOTTOM)
    act(() => {
      fireEvent.scroll(pane)
    })
    expect(drawn(view.container)).toContain('줄600')
  })

  it('찾기 상자는 표 칸을 덮는 누름 없는 띠 안에 서고, 내용 높이 표만 바깥 그릇 위끝에 붙는다(sticky — 이동 뒤에도 보임)', () => {
    const content = mount('content', 'page_rows_rail')
    openFind(content.view.container, '줄1')
    const rail = content.view.container.querySelector<HTMLElement>('.capa-table > .capa-find-rail')
    expect(rail?.firstElementChild?.classList.contains('capa-find')).toBe(true)
    expect(rail?.hasAttribute('data-stick')).toBe(true)
    // 띠는 표 칸 앞(DOM 차례)에 선다 — 표 칸(머리 고정 · 붙박이 칸)보다 위에 그린다.
    expect(rail?.nextElementSibling?.classList.contains('capa-table-scroll')).toBe(true)
    cleanup()
    vi.restoreAllMocks()
    const capped = mount(350, 'page_rows_rail_capped')
    openFind(capped.view.container, '줄1')
    expect(capped.view.container.querySelector('.capa-find-rail')?.hasAttribute('data-stick')).toBe(false)
    // 띠: 표 칸 전체(inset 0)를 덮고 누름은 상자만 받는다. 붙는 상자: 띠 안 흐름(오른쪽 8px)에 서서 바깥 그릇 위끝 8px 에 붙는다.
    expect(rule('.capa-find-rail')).toMatchObject({ position: 'absolute', inset: '0', 'pointer-events': 'none' })
    expect(rule('.capa-find-rail > .capa-find')).toMatchObject({ 'pointer-events': 'auto' })
    expect(rule('.capa-find-rail[data-stick] > .capa-find')).toMatchObject({ position: 'sticky', right: 'auto', margin: '8px 8px 0 auto' })
    expect(rule('.capa-find')).toMatchObject({ top: `${FIND_TOP_PX}px`, right: '8px' })
    // 지금 결과 칸을 덮을 때 비킨 자리 — 어느 쪽이든 붙는 자리 top 은 그대로다(위로 옮긴 줄이 비울 몫을 그 top 으로 센다).
    expect(rule(".capa-find[data-place='left']")).toEqual({ right: 'auto', left: '8px' })
    expect(rule(".capa-find-rail[data-stick] > .capa-find[data-place='left']")).toEqual({ left: 'auto', margin: '8px auto 0 8px' })
    expect(rule(".capa-find[data-place='below']")).toEqual({ transform: 'translateY(var(--capa-find-drop))' })
  })

  it('위로 옮긴 찾은 줄은 그릇 위끝에 붙은 찾기 상자 아래에 선다(상자 밑에 숨지 않음)', () => {
    const { view, pane, scrollPane } = mount('content', 'page_rows_find_up')
    // 표 끝까지 굴려 둔 뒤 위쪽 줄(줄600 — 창 위로 벗어남)로 옮긴다.
    scrollPane(TABLE_TOP - PANE_TOP + HEAD_PX + ROWS * ROW_PX - (PANE_BOTTOM - PANE_TOP))
    const input = openFind(view.container, '줄600')
    fireEvent.keyDown(input, { key: 'Enter' })
    const bandTop = TABLE_TOP - pane.scrollTop + HEAD_PX + 600 * ROW_PX
    expect(bandTop).toBeGreaterThanOrEqual(PANE_TOP + FIND_TOP_PX + FIND_BOX_PX)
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
