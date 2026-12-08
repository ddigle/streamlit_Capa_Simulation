// Purpose: 시험 — 「← 그 화면」 으로 돌아올 때 떠난 자리를 열쇠(표 이름:줄 차례)와 갈 곳(줄 정체 — Static Capa 는 공정 · 달, 산출 결과 「미달 첫 달」 은 공정)으로 함께 찾는다: 상세에 있는 동안 표가 새 답으로 바뀌어도 같은 차례의 다른 줄에 초점을 주지 않고, 옮겨 간 그 줄이나(없으면) 아무 데도 주지 않는다 — 앞 답(흐림)을 보이다 새 답이 서는 길 포함(개편 views-23 · 장부 F38 — 고침 3바퀴 Δ2-3 · 보드 뒤 고침 Δ3-1).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { MonthTable, type MonthTableBlock } from '../screens/calculation_result/MonthTable.tsx'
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

let outside: HTMLButtonElement

beforeEach(() => {
  window.history.replaceState(null, '', '/static_capa')
  outside = document.createElement('button')
  document.body.append(outside)
})

afterEach(() => {
  cleanup()
  outside.remove()
  for (const screen of ['static_capa', 'calculation_result']) {
    askReturn(screen)
    takeReturn(screen)
  }
})

/** Static Capa 칸 — 화면처럼 표를 흐림 표지(data-stale) 그릇에 담고, 줄 이름은 첫 두 칸(static_capa/index.tsx 와 같은 꼴). */
function staticHost(first: TableBlock) {
  const client = new QueryClient()
  const tree = (block: TableBlock, active: boolean, stale = false): ReactNode => (
    <QueryClientProvider client={client}>
      <ScreenHost tabKey="static_capa" label="static_capa" active={active}>
        <div data-stale={stale ? 'true' : undefined}>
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

/** DEMO-공정 A 줄(차례 1)을 눌러 상세로 떠나고(숨김), 초점은 바깥 단추로. */
async function leaveFromA(view: ReturnType<typeof staticHost>['view'], draw: ReturnType<typeof staticHost>['draw'], block: TableBlock) {
  const second = rows(view.container)[1] as HTMLTableRowElement
  expect(second.getAttribute('aria-label')).toBe('26.12 · DEMO-공정 A')
  expect(second.dataset.returnTo).toBe('DEMO-공정 A|202612')
  fireEvent.click(second.querySelector('td') as HTMLElement)
  await draw(block, false)
  outside.focus()
}

describe('떠난 자리 = 열쇠 + 갈 곳 — 표가 새 답으로 바뀌었을 때', () => {
  it('숨은 동안 표 차례가 바뀌면(A 가 차례 0 으로) 돌아올 때 같은 차례의 C 가 아니라 옮겨 간 A 줄에 초점', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    await draw(table([A, C]), false)
    askReturn('static_capa')
    await draw(table([A, C]), true)
    expect(focusedName()).toBe('26.12 · DEMO-공정 A')
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('새 답에 떠난 줄이 없으면(C · B) 초점을 옮기지 않는다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    await draw(table([C, B]), false)
    askReturn('static_capa')
    await draw(table([C, B]), true)
    expect(document.activeElement).toBe(outside)
  })

  it('앞 답(흐림)을 보이며 돌아와 그 줄에 초점을 준 뒤 새 답이 서면, 같은 칸이 C 를 그린 채 초점을 쥐지 않고 옮겨 간 A 줄로 따라간다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    // 다시 보일 때 앞 답을 흐린 채 보이고(placeholder) 새 답을 받는 중.
    await draw(before, true, true)
    expect(document.activeElement).toBe(rows(view.container)[1])
    await draw(table([A, C]), true, false)
    await waitFor(() => expect(focusedName()).toBe('26.12 · DEMO-공정 A'))
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('앞 답(흐림)에 준 초점 — 받는 중에 누름(초점은 그 줄에 남음)이 있었어도 같은 칸이 C 를 그리게 되면 옮겨 간 A 줄로 따라간다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    const row = rows(view.container)[1]
    expect(document.activeElement).toBe(row)
    const screen = view.container.querySelector('section.capa-screen') as HTMLElement
    fireEvent.pointerDown(screen)
    fireEvent.mouseDown(screen)
    await act(async () => undefined)
    expect(document.activeElement).toBe(row)
    await draw(table([A, C]), true, false)
    // 떠난 차례(1)의 요소는 남아 C 를 그린다 — 누름 판정은 요소가 빠진 길에만 걸려, 여기서는 C 줄이 초점을 쥐지 않고 A 줄로 따라간다.
    expect(rows(view.container)[1]).toBe(row)
    await waitFor(() => expect(focusedName()).toBe('26.12 · DEMO-공정 A'))
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('앞 답(흐림)에 준 초점 — 새 답에 그 줄이 없으면 초점을 놓는다(다른 공정 줄에 남지 않음)', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    expect(document.activeElement).toBe(rows(view.container)[1])
    await draw(table([C, B]), true, false)
    await waitFor(() => expect(document.activeElement).not.toBe(rows(view.container)[1]))
    expect(rows(view.container).includes(document.activeElement as HTMLTableRowElement)).toBe(false)
  })

  it('같은 답을 다시 받는 동안(흐림) 준 초점은 새 답이 같으면 그대로, 그 사이 사용자가 옮긴 초점은 건드리지 않는다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    await draw(table([C, A]), true, false)
    expect(document.activeElement).toBe(rows(view.container)[1])
    // 다시: 흐림 동안 사용자가 바깥으로 옮김 → 새 답이 바뀌어도 그대로.
    fireEvent.click(rows(view.container)[1]?.querySelector('td') as HTMLElement)
    await draw(before, false)
    askReturn('static_capa')
    await draw(before, true, true)
    outside.focus()
    await draw(table([A, C]), true, false)
    await act(async () => undefined)
    expect(document.activeElement).toBe(outside)
  })
})

describe('앞 답(흐림) 따라가기 — 새 답의 표가 줄어 떠난 차례의 줄 요소가 빠지면', () => {
  it('초점이 body 로 떨어진 것이라 옮겨 간 같은 줄을 다시 찾는다 — 흐림 [C, A] 의 A 줄 → 새 답 [A] 의 A 줄(차례 0)', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    expect(document.activeElement).toBe(rows(view.container)[1])
    await draw(table([A]), true, false)
    await waitFor(() => expect(focusedName()).toBe('26.12 · DEMO-공정 A'))
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('새 답에 그 줄이 없으면(C 만) 남은 다른 공정 줄에 주지 않는다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    expect(document.activeElement).toBe(rows(view.container)[1])
    await draw(table([C]), true, false)
    await act(async () => undefined)
    expect(rows(view.container).includes(document.activeElement as HTMLTableRowElement)).toBe(false)
  })

  it('흐림 동안 사용자가 초점을 옮겼으면 줄 요소가 빠져도 건드리지 않는다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    outside.focus()
    await draw(table([A]), true, false)
    await act(async () => undefined)
    expect(document.activeElement).toBe(outside)
  })

  it('흐림 중에 화면을 숨기면 지켜보기를 걷는다 — 숨은 동안 새 답이 서고 탭 줄로 돌아와도 초점을 옮기지 않는다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    expect(document.activeElement).toBe(rows(view.container)[1])
    // 받는 중에 다른 탭으로 — 숨은 칸의 초점은 body 로 떨어진다(브라우저가 숨은 요소의 초점을 놓음).
    await draw(before, false, true)
    ;(document.activeElement as HTMLElement).blur()
    await draw(table([A]), false, false)
    await act(async () => undefined)
    expect(document.activeElement).toBe(document.body)
    // 탭 줄로 돌아옴(「←」 청 없음) — 숨은 동안 선 새 답이 초점을 옮기지 않았고 지금도 옮기지 않는다.
    await draw(table([A]), true, false)
    await act(async () => undefined)
    expect(document.activeElement).toBe(document.body)
  })

  it('흐림 동안 그 줄에서 키로 스크롤만 했으면(PageDown — 누름으로 세지 않음) 줄 요소가 빠질 때 옮겨 간 같은 줄을 다시 찾는다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    const row = rows(view.container)[1] as HTMLTableRowElement
    expect(document.activeElement).toBe(row)
    fireEvent.keyDown(row, { key: 'PageDown' })
    fireEvent.keyUp(row, { key: 'PageDown' })
    await act(async () => undefined)
    expect(document.activeElement).toBe(row)
    await draw(table([A]), true, false)
    await waitFor(() => expect(focusedName()).toBe('26.12 · DEMO-공정 A'))
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('흐림 동안 키 입력 뒤 누름 없이 초점이 body 로 떨어졌으면 키를 누름으로 세지 않아 줄 요소가 빠질 때 옮겨 간 같은 줄을 다시 찾는다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    const row = rows(view.container)[1] as HTMLTableRowElement
    expect(document.activeElement).toBe(row)
    fireEvent.keyDown(row, { key: 'PageDown' })
    fireEvent.keyUp(row, { key: 'PageDown' })
    row.blur()
    await act(async () => undefined)
    expect(document.activeElement).toBe(document.body)
    await draw(table([A]), true, false)
    await waitFor(() => expect(focusedName()).toBe('26.12 · DEMO-공정 A'))
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('흐림 동안 사용자가 빈 자리를 눌러 초점이 body 로 갔으면 줄 요소가 빠져도 다시 찾지 않는다(누름 없이 떨어진 초점과 가름)', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    expect(document.activeElement).toBe(rows(view.container)[1])
    // 브라우저에서 빈 자리를 누르면 — pointerdown · mousedown 뒤 요소는 남은 채 초점이 body 로.
    fireEvent.pointerDown(document.body)
    fireEvent.mouseDown(document.body)
    ;(document.activeElement as HTMLElement).blur()
    expect(document.activeElement).toBe(document.body)
    // 누름과 새 답은 브라우저에서 따로 도는 일이라 그 사이 미세과제가 돈다 — 그 경계를 한 번 기다린다.
    await act(async () => undefined)
    await draw(table([A]), true, false)
    await act(async () => undefined)
    expect(rows(view.container)[0]?.getAttribute('aria-label')).toBe('26.12 · DEMO-공정 A')
    expect(document.activeElement).toBe(document.body)
  })

  it('흐림 동안 초점을 옮기지 않는 누름(스크롤 막대 끌기 — 초점은 그 줄에 남음)만 있었으면 줄 요소가 빠질 때 옮겨 간 같은 줄을 다시 찾는다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    const row = rows(view.container)[1]
    expect(document.activeElement).toBe(row)
    // 브라우저에서 화면 칸 스크롤 막대를 누르면 — pointerdown · mousedown 은 화면 칸에 오고 초점은 그 줄에 남는다.
    const screen = view.container.querySelector('section.capa-screen') as HTMLElement
    fireEvent.pointerDown(screen)
    fireEvent.mouseDown(screen)
    await act(async () => undefined)
    expect(document.activeElement).toBe(row)
    await draw(table([A]), true, false)
    await waitFor(() => expect(focusedName()).toBe('26.12 · DEMO-공정 A'))
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('흐림 동안 스크롤 막대를 누른 뒤 새 답이 그 줄 요소를 떼며 blur · focusout 을 내도(떼는 도중 아직 붙은 채) 옮겨 간 같은 줄을 다시 찾는다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    const row = rows(view.container)[1] as HTMLTableRowElement
    expect(document.activeElement).toBe(row)
    const screen = view.container.querySelector('section.capa-screen') as HTMLElement
    fireEvent.pointerDown(screen)
    fireEvent.mouseDown(screen)
    await act(async () => undefined)
    // Chrome 은 초점 쥔 요소를 뗄 때 같은 일 안에서 그 요소가 아직 붙은 채 blur · focusout 을 낸다 — 그 꼴: 기다림 없이 blur 뒤 곧바로 새 답.
    row.blur()
    await draw(table([A]), true, false)
    await waitFor(() => expect(focusedName()).toBe('26.12 · DEMO-공정 A'))
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('흐림 동안 누름 없이 초점이 body 로 떨어졌으면(사용자가 옮긴 것이 아님) 줄 요소가 빠질 때 옮겨 간 같은 줄을 다시 찾는다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    expect(document.activeElement).toBe(rows(view.container)[1])
    ;(document.activeElement as HTMLElement).blur()
    await act(async () => undefined)
    expect(document.activeElement).toBe(document.body)
    await draw(table([A]), true, false)
    await waitFor(() => expect(focusedName()).toBe('26.12 · DEMO-공정 A'))
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('흐림 동안 누른 뒤 창을 떠나 그 줄이 focusout 을 받아도(activeElement 는 그 줄에 남음) 줄 요소가 빠질 때 옮겨 간 같은 줄을 다시 찾는다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    const row = rows(view.container)[1] as HTMLTableRowElement
    expect(document.activeElement).toBe(row)
    const screen = view.container.querySelector('section.capa-screen') as HTMLElement
    fireEvent.pointerDown(screen)
    fireEvent.mouseDown(screen)
    // 브라우저에서 다른 창으로 가면 — 초점 쥔 요소가 blur · focusout 을 받지만 document.activeElement 는 그 요소로 남는다.
    fireEvent.blur(row)
    fireEvent.focusOut(row)
    await act(async () => undefined)
    expect(document.activeElement).toBe(row)
    await draw(table([A]), true, false)
    await waitFor(() => expect(focusedName()).toBe('26.12 · DEMO-공정 A'))
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('흐림 동안 빈 자리를 눌러 초점을 뺐다가 그 줄로 다시 돌아왔으면 줄 요소가 빠질 때 옮겨 간 같은 줄을 다시 찾는다', async () => {
    const before = table([C, A])
    const { view, draw } = staticHost(before)
    await leaveFromA(view, draw, before)
    askReturn('static_capa')
    await draw(before, true, true)
    const row = rows(view.container)[1] as HTMLTableRowElement
    expect(document.activeElement).toBe(row)
    fireEvent.pointerDown(document.body)
    fireEvent.mouseDown(document.body)
    row.blur()
    await act(async () => undefined)
    expect(document.activeElement).toBe(document.body)
    // 키보드로 그 줄에 다시 옴(Shift+Tab 등).
    row.focus()
    await act(async () => undefined)
    expect(document.activeElement).toBe(row)
    await draw(table([A]), true, false)
    await waitFor(() => expect(focusedName()).toBe('26.12 · DEMO-공정 A'))
    expect(document.activeElement).toBe(rows(view.container)[0])
  })

  it('지켜보기가 끝나면(새 답이 섬 · 흐림 중에 숨김) 화면 누름 · 초점 듣기도 단 때와 같은 capture 로 걷는다', async () => {
    const added = vi.spyOn(document, 'addEventListener')
    const removed = vi.spyOn(document, 'removeEventListener')
    const presses = (calls: unknown[][]) => calls.filter((call) => call[0] === 'pointerdown').map((call) => call[1])
    // 단 듣기마다 걷었는가(정리 함수가 끝난 지켜보기를 한 번 더 걷어도 해 없음 — 같은 듣기를 두 번 걷는 것은 셈에서 뺀다).
    const lingering = () => presses(added.mock.calls).filter((onPress) => !presses(removed.mock.calls).includes(onPress))
    // 지켜보기가 다는 듣기 셋(누름 · 초점 잃음 · 초점 돌아옴) — 브라우저는 종류 · 함수 · capture 가 모두 같아야 걷으므로(capture 를 빼고 걷으면
    // capture 로 단 듣기가 남음) 셋을 함께 맞댄다.
    const kinds = ['pointerdown', 'focusout', 'focusin']
    const captured = (options: unknown) => (typeof options === 'boolean' ? options : (options as { capture?: boolean } | undefined)?.capture === true)
    const watching = (calls: unknown[][]) => calls.filter((call) => kinds.includes(call[0] as string))
    const unremoved = () =>
      watching(added.mock.calls).filter(
        ([kind, listener, options]) =>
          !watching(removed.mock.calls).some(([k, l, o]) => k === kind && l === listener && captured(o) === captured(options)),
      )
    try {
      const before = table([C, A])
      const { view, draw } = staticHost(before)
      await leaveFromA(view, draw, before)
      askReturn('static_capa')
      await draw(before, true, true)
      expect(presses(added.mock.calls)).toHaveLength(1)
      expect(lingering()).toHaveLength(1)
      expect(watching(added.mock.calls).map((call) => call[0])).toEqual(kinds)
      expect(watching(added.mock.calls).every((call) => captured(call[2]))).toBe(true)
      expect(unremoved()).toHaveLength(3)
      // 새 답이 서서 지켜보기가 스스로 끝남.
      await draw(table([A]), true, false)
      await act(async () => undefined)
      expect(lingering()).toHaveLength(0)
      expect(unremoved()).toHaveLength(0)
      // 다시 떠나 흐림으로 돌아온 뒤 받는 중에 숨김 — 정리 함수가 끝냄.
      fireEvent.click(rows(view.container)[0]?.querySelector('td') as HTMLElement)
      await draw(table([A]), false)
      askReturn('static_capa')
      await draw(table([A]), true, true)
      expect(presses(added.mock.calls)).toHaveLength(2)
      expect(lingering()).toHaveLength(1)
      expect(unremoved()).toHaveLength(3)
      await draw(table([A]), false, true)
      expect(lingering()).toHaveLength(0)
      expect(unremoved()).toHaveLength(0)
    } finally {
      added.mockRestore()
      removed.mockRestore()
    }
  })
})

// 합성 확보율 표 — 미달 첫 달 링크(DEMO-공정 B 27.01 · DEMO-공정 D 27.02).
function months(order: [string, string, number][]): MonthTableBlock {
  return {
    columns: [
      { name: '공정', label: '공정', kind: 'class' },
      { name: '202701', label: '27.01', kind: 'month' },
    ],
    rows: order.map(([process]) => [
      { value: process, text: process },
      { value: 0.98, text: '98.00%' },
    ]),
    classes: 1,
    widths: [120],
    groups: order.map((_, index) => index),
    bounds: [],
    format: { decimals: 2, kind: 'percent' },
    page: null,
    tail: {
      label: '미달 첫 달',
      kind: 'first_short',
      px: 84,
      cells: order.map(([, text]) => ({ value: null, text })),
      links: order.map(([process, , month]) => ({ process, month })),
    },
  }
}

describe('산출 결과 「미달 첫 달」 칸 — 같은 꼴', () => {
  it('숨은 동안 줄 차례가 바뀌면 떠난 공정의 단추에 초점(같은 차례의 다른 공정 단추가 아님)', async () => {
    window.history.replaceState(null, '', '/calculation_result')
    const client = new QueryClient()
    const tree = (block: MonthTableBlock, active: boolean) => (
      <QueryClientProvider client={client}>
        <ScreenHost tabKey="calculation_result" label="calculation_result" active={active}>
          <MonthTable screen="calculation_result" name="확보율_monthly_table" table={block} />
        </ScreenHost>
      </QueryClientProvider>
    )
    const before = months([
      ['DEMO-공정 D', '27.02', 202702],
      ['DEMO-공정 B', '27.01', 202701],
    ])
    const after = months([
      ['DEMO-공정 B', '27.01', 202701],
      ['DEMO-공정 D', '27.02', 202702],
    ])
    const view = render(tree(before, true))
    const links = () => [...view.container.querySelectorAll<HTMLButtonElement>('button[data-key=calc_first_short_link]')]
    expect(links()[1]?.dataset.returnTo).toBe('DEMO-공정 B')
    fireEvent.click(links()[1] as HTMLButtonElement)
    await act(() => view.rerender(tree(before, false)))
    outside.focus()
    await act(() => view.rerender(tree(after, false)))
    askReturn('calculation_result')
    await act(() => view.rerender(tree(after, true)))
    expect(document.activeElement).toBe(links()[0])
    expect(links()[0]?.dataset.returnTo).toBe('DEMO-공정 B')
  })
})

/** 산출 결과 칸 — 화면처럼 표를 흐림 표지(data-stale='parts') 그릇(calc-body)에 담는다. */
function calcHost(first: MonthTableBlock) {
  window.history.replaceState(null, '', '/calculation_result')
  const client = new QueryClient()
  const tree = (block: MonthTableBlock, active: boolean, stale = false): ReactNode => (
    <QueryClientProvider client={client}>
      <ScreenHost tabKey="calculation_result" label="calculation_result" active={active}>
        <section data-stale={stale ? 'parts' : undefined}>
          <MonthTable screen="calculation_result" name="확보율_monthly_table" table={block} />
        </section>
      </ScreenHost>
    </QueryClientProvider>
  )
  const view = render(tree(first, true))
  const draw = (block: MonthTableBlock, active: boolean, stale = false) => act(() => view.rerender(tree(block, active, stale)))
  const links = () => [...view.container.querySelectorAll<HTMLButtonElement>('button[data-key=calc_first_short_link]')]
  return { draw, links }
}

describe('산출 결과 「미달 첫 달」 칸 — 갈 곳은 줄 정체(공정)만: 같은 공정 줄에서 미달 첫 달만 바뀌어도 그 줄 단추에 초점', () => {
  // 상세에 있는 동안 조회기간이 바뀌어 DEMO-공정 B 의 미달 첫 달이 27.01 → 27.03(줄 차례 그대로).
  const before = months([
    ['DEMO-공정 D', '27.02', 202702],
    ['DEMO-공정 B', '27.01', 202701],
  ])
  const after = months([
    ['DEMO-공정 D', '27.02', 202702],
    ['DEMO-공정 B', '27.03', 202703],
  ])

  it('숨은 동안 새 답이 서면 — 돌아올 때 B 줄 단추에 초점(달이 바뀌어도 같은 줄)', async () => {
    const { draw, links } = calcHost(before)
    expect(links()[1]?.dataset.returnTo).toBe('DEMO-공정 B')
    fireEvent.click(links()[1] as HTMLButtonElement)
    await draw(before, false)
    outside.focus()
    await draw(after, false)
    askReturn('calculation_result')
    await draw(after, true)
    expect(links()[1]?.textContent).toBe('27.03')
    expect(document.activeElement).toBe(links()[1])
  })

  it('앞 답(흐림)을 보이며 돌아와 B 단추에 준 초점 — 새 답에서 B 의 미달 첫 달만 바뀌면 놓지 않고 그대로', async () => {
    const { draw, links } = calcHost(before)
    fireEvent.click(links()[1] as HTMLButtonElement)
    await draw(before, false)
    outside.focus()
    askReturn('calculation_result')
    await draw(before, true, true)
    expect(document.activeElement).toBe(links()[1])
    await draw(after, true, false)
    await act(async () => undefined)
    expect(links()[1]?.textContent).toBe('27.03')
    expect(document.activeElement).toBe(links()[1])
  })

  it('새 답에서 그 차례에 다른 공정이 서면(B 가 빠짐) 그 단추에는 주지 않는다', async () => {
    const { draw, links } = calcHost(before)
    fireEvent.click(links()[1] as HTMLButtonElement)
    await draw(before, false)
    outside.focus()
    await draw(
      months([
        ['DEMO-공정 D', '27.02', 202702],
        ['DEMO-공정 E', '27.01', 202701],
      ]),
      false,
    )
    askReturn('calculation_result')
    await draw(
      months([
        ['DEMO-공정 D', '27.02', 202702],
        ['DEMO-공정 E', '27.01', 202701],
      ]),
      true,
    )
    expect(document.activeElement).toBe(outside)
  })

  // 흐림 길 × 표가 줄거나 차례가 바뀜 — 갈 곳 = 공정과 빠진 요소 다시 찾기가 겹치는 길.
  it('앞 답(흐림)에서 B 단추(차례 1)에 준 초점 — 새 답의 표가 줄어 [B] 가 되고 그 차례 단추가 빠지면 B 단추(차례 0)에 다시 준다', async () => {
    const { draw, links } = calcHost(before)
    fireEvent.click(links()[1] as HTMLButtonElement)
    await draw(before, false)
    outside.focus()
    askReturn('calculation_result')
    await draw(before, true, true)
    expect(document.activeElement).toBe(links()[1])
    await draw(months([['DEMO-공정 B', '27.03', 202703]]), true, false)
    await act(async () => undefined)
    expect(links()).toHaveLength(1)
    expect(links()[0]?.dataset.returnTo).toBe('DEMO-공정 B')
    expect(document.activeElement).toBe(links()[0])
  })

  it('앞 답(흐림)에서 B 단추(차례 1)에 준 초점 — 새 답이 [B, D] 로 차례가 바뀌면 같은 차례의 D 가 아니라 B 단추로 따라간다', async () => {
    const { draw, links } = calcHost(before)
    fireEvent.click(links()[1] as HTMLButtonElement)
    await draw(before, false)
    outside.focus()
    askReturn('calculation_result')
    await draw(before, true, true)
    expect(document.activeElement).toBe(links()[1])
    await draw(
      months([
        ['DEMO-공정 B', '27.03', 202703],
        ['DEMO-공정 D', '27.02', 202702],
      ]),
      true,
      false,
    )
    await act(async () => undefined)
    expect(links()[1]?.dataset.returnTo).toBe('DEMO-공정 D')
    expect(links()[0]?.dataset.returnTo).toBe('DEMO-공정 B')
    expect(document.activeElement).toBe(links()[0])
  })
})
