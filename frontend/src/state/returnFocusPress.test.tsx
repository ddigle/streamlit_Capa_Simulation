// Purpose: 시험 — 앞 답(흐림) 따라가기에서 「누름이 초점을 뺐을 때만 사용자가 옮긴 것」: 누름 표지는 그 누름 일 안에서만 살아, 초점이 다른 요소로 간 길 · 그 요소와 줄이 함께 빠지는 길(누름 있음 · 없음) · 초점을 옮기지 않는 누름 · 다른 요소로 들어온 초점을 가른다(개편 views-23 · 장부 F38).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { ScreenHost } from '../shell/ScreenHost.tsx'
import { DataTable } from '../ui/DataTable.tsx'
import { askReturn, takeReturn } from './returnFocus.ts'

type Row = { month: string; process: string; raw: number }

/** 합성 Static Capa 경고 표 — 줄마다 갈 곳(원본 공정 · 년월). */
function table(picked: Row[]): TableBlock {
  return {
    columns: [
      { name: '년월', label: '년월', kind: 'text', align: 'left' },
      { name: '공정', label: '공정', kind: 'process', align: 'left' },
    ],
    rows: picked.map((row) => [
      { value: row.month, text: row.month },
      { value: row.process, text: row.process },
    ]),
    links: picked.map((row) => ({ process: row.process, month: row.raw })),
    height: 'content',
  }
}

const A: Row = { month: '26.12', process: 'DEMO-공정 A', raw: 202612 }
const B: Row = { month: '27.01', process: 'DEMO-공정 B', raw: 202701 }
const C: Row = { month: '28.02', process: 'DEMO-공정 C', raw: 202802 }
const A_NAME = '26.12 · DEMO-공정 A'

let outside: HTMLButtonElement

beforeEach(() => {
  window.history.replaceState(null, '', '/static_capa')
  outside = document.createElement('button')
  document.body.append(outside)
})

afterEach(() => {
  cleanup()
  outside.remove()
  askReturn('static_capa')
  takeReturn('static_capa')
})

/** Static Capa 칸 — 표를 흐림 표지(data-stale) 그릇에 담고, 흐림 동안만 그 그릇 안에 초점 받는 단추 X 가 선다(받는 중 표지 · 펼침 단추 같은
 *  것 — 새 답이 서면 줄 요소와 함께 빠진다). */
function host(first: TableBlock) {
  const client = new QueryClient()
  const tree = (block: TableBlock, active: boolean, stale = false): ReactNode => (
    <QueryClientProvider client={client}>
      <ScreenHost tabKey="static_capa" label="static_capa" active={active}>
        <div data-stale={stale ? 'true' : undefined}>
          {stale ? (
            <button type="button" data-x="x">
              X
            </button>
          ) : null}
          <DataTable
            screen="static_capa"
            name="warning_shortfalls"
            table={block}
            rowLink={() => () => undefined}
            rowLinkLabel={(row) => block.rows[row]?.map((cell) => cell.text).join(' · ') ?? ''}
          />
        </div>
      </ScreenHost>
    </QueryClientProvider>
  )
  const view = render(tree(first, true))
  const draw = (block: TableBlock, active: boolean, stale = false) => act(() => view.rerender(tree(block, active, stale)))
  return { view, draw }
}

function rows(container: HTMLElement): HTMLTableRowElement[] {
  return [...container.querySelectorAll<HTMLTableRowElement>('tbody tr:not([aria-hidden])')]
}

function focusedName(): string {
  return (document.activeElement as HTMLElement | null)?.getAttribute('aria-label') ?? 'none'
}

/** 브라우저에서 따로 도는 일(task)의 경계 — 누름 일에 걸린 다음 일(setTimeout 0)이 먼저 돈다. */
async function nextTask() {
  await act(() => new Promise<void>((resolve) => setTimeout(resolve, 0)))
}

/** 빈 자리 누름 — pointerdown · mousedown 뒤 초점 쥔 요소는 남은 채 초점이 body 로(한 일 안). */
function pressEmpty() {
  fireEvent.pointerDown(document.body)
  fireEvent.mouseDown(document.body)
  ;(document.activeElement as HTMLElement).blur()
}

/** 화면 칸 스크롤 막대 누름 — pointerdown · mousedown 은 화면 칸에 오고 초점은 옮기지 않는다. */
function pressScrollbar(container: HTMLElement) {
  const screen = container.querySelector('section.capa-screen') as HTMLElement
  fireEvent.pointerDown(screen)
  fireEvent.mouseDown(screen)
}

/** DEMO-공정 A 줄(차례 1)에서 떠나 앞 답(흐림)을 보이며 돌아옴 — 초점은 흐림 A 줄. */
async function staleReturn(picked: Row[]) {
  const before = table(picked)
  const { view, draw } = host(before)
  const left = rows(view.container)[1] as HTMLTableRowElement
  expect(left.getAttribute('aria-label')).toBe(A_NAME)
  fireEvent.click(left.querySelector('td') as HTMLElement)
  await draw(before, false)
  outside.focus()
  askReturn('static_capa')
  await draw(before, true, true)
  expect(document.activeElement).toBe(rows(view.container)[1])
  await nextTask()
  const x = view.container.querySelector<HTMLButtonElement>('[data-x]') as HTMLButtonElement
  return { view, draw, x }
}

/** 새 답 [A] — 흐림 그릇과 X 가 걷히고 A 줄은 차례 0 으로, 떠난 차례(1) · 그 뒤 줄 요소는 빠진다. */
async function settle(draw: Awaited<ReturnType<typeof staleReturn>>['draw']) {
  await draw(table([A]), true, false)
  await act(async () => undefined)
}

describe('앞 답(흐림) 따라가기 — 초점이 다른 요소로 간 길', () => {
  it('받는 중 단추 X 를 눌러 초점이 X 로 갔고 새 답이 X 와 그 줄 요소를 함께 떼면 다시 찾지 않는다(누름이 초점을 뺌)', async () => {
    const { view, draw, x } = await staleReturn([C, A])
    fireEvent.pointerDown(x)
    fireEvent.mouseDown(x)
    x.focus()
    await nextTask()
    expect(document.activeElement).toBe(x)
    await settle(draw)
    expect(view.container.querySelector('[data-x]')).toBeNull()
    expect(rows(view.container)[0]?.getAttribute('aria-label')).toBe(A_NAME)
    expect(document.activeElement).toBe(document.body)
  })

  it('키보드로 X 에 간 뒤(누름 없음) 새 답이 X 와 그 줄 요소를 함께 떼면 초점이 떨어진 것이라 옮겨 간 같은 줄을 다시 찾는다', async () => {
    const { view, draw, x } = await staleReturn([C, A])
    fireEvent.keyDown(rows(view.container)[1] as HTMLElement, { key: 'Tab' })
    x.focus()
    await nextTask()
    expect(document.activeElement).toBe(x)
    await settle(draw)
    expect(view.container.querySelector('[data-x]')).toBeNull()
    expect(focusedName()).toBe(A_NAME)
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('빈 자리를 눌러 초점을 뺀 뒤 키보드로 X 에 들어왔어도(다른 요소로 들어온 초점은 「빼지 않음」 으로 되돌리지 않음) X 와 줄이 함께 빠지면 다시 찾지 않는다', async () => {
    const { draw, x } = await staleReturn([C, A])
    pressEmpty()
    await nextTask()
    expect(document.activeElement).toBe(document.body)
    x.focus()
    await nextTask()
    expect(document.activeElement).toBe(x)
    await settle(draw)
    expect(document.activeElement).toBe(document.body)
  })

  it('키보드로 다른 줄(B)에 간 뒤 빈 자리를 눌러 그 줄이 초점을 잃었으면 — 누름이 뺀 초점 — 두 줄이 함께 빠져도 다시 찾지 않는다', async () => {
    const { view, draw } = await staleReturn([C, A, B])
    const b = rows(view.container)[2] as HTMLTableRowElement
    b.focus()
    await nextTask()
    pressEmpty()
    await nextTask()
    expect(document.activeElement).toBe(document.body)
    await settle(draw)
    expect(document.activeElement).toBe(document.body)
  })
})

describe('앞 답(흐림) 따라가기 — 누름 표지는 그 누름 일 안에서만', () => {
  it('키보드로 다른 줄(B)에 간 뒤 초점을 옮기지 않는 누름(스크롤 막대)이 한 번 끼어도 두 줄이 함께 빠지면 옮겨 간 A 줄을 다시 찾는다', async () => {
    const { view, draw } = await staleReturn([C, A, B])
    const b = rows(view.container)[2] as HTMLTableRowElement
    b.focus()
    await nextTask()
    pressScrollbar(view.container)
    await nextTask()
    expect(document.activeElement).toBe(b)
    await settle(draw)
    expect(focusedName()).toBe(A_NAME)
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('스크롤 막대를 누른 뒤 그 일이 지나 키보드로 다른 줄(B)에 갔으면 — 앞 누름은 세지 않음 — 두 줄이 함께 빠질 때 옮겨 간 A 줄을 다시 찾는다', async () => {
    const { view, draw } = await staleReturn([C, A, B])
    pressScrollbar(view.container)
    await nextTask()
    const b = rows(view.container)[2] as HTMLTableRowElement
    b.focus()
    await nextTask()
    expect(document.activeElement).toBe(b)
    await settle(draw)
    expect(focusedName()).toBe(A_NAME)
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('빈 자리 누름으로 초점을 뺐다가 A 줄로 돌아온 뒤 키보드로 B 줄에 갔으면(그 뒤 누름 없음) 두 줄이 함께 빠질 때 A 줄을 다시 찾는다', async () => {
    const { view, draw } = await staleReturn([C, A, B])
    pressEmpty()
    await nextTask()
    ;(rows(view.container)[1] as HTMLTableRowElement).focus()
    await nextTask()
    ;(rows(view.container)[2] as HTMLTableRowElement).focus()
    await nextTask()
    await settle(draw)
    expect(focusedName()).toBe(A_NAME)
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('터치 누름 — 초점은 pointerdown 뒤 다른 일의 mousedown 에서 옮겨 가도 누름이 뺀 초점으로 세어 다시 찾지 않는다', async () => {
    const { draw } = await staleReturn([C, A])
    fireEvent.pointerDown(document.body, { pointerType: 'touch' })
    await nextTask()
    fireEvent.mouseDown(document.body)
    ;(document.activeElement as HTMLElement).blur()
    await nextTask()
    expect(document.activeElement).toBe(document.body)
    await settle(draw)
    expect(document.activeElement).toBe(document.body)
  })

  it('지켜보기가 끝나면 mousedown 누름 듣기도 단 때와 같은 함수 · capture 로 걷는다', async () => {
    const added = vi.spyOn(document, 'addEventListener')
    const removed = vi.spyOn(document, 'removeEventListener')
    const captured = (options: unknown) => (typeof options === 'boolean' ? options : (options as { capture?: boolean } | undefined)?.capture === true)
    const downs = (calls: unknown[][]) => calls.filter((call) => call[0] === 'mousedown' && captured(call[2])).map((call) => call[1])
    try {
      const { draw } = await staleReturn([C, A])
      expect(downs(added.mock.calls)).toHaveLength(1)
      expect(downs(removed.mock.calls)).toHaveLength(0)
      await settle(draw)
      expect(downs(removed.mock.calls)).toEqual(downs(added.mock.calls))
    } finally {
      added.mockRestore()
      removed.mockRestore()
    }
  })
})
