// Purpose: 열 숨김(grid-21 toolbar-lang (가)) — 범용 편집 그리드 작업 줄 「열 n개 숨김」 판으로 분류 칸 셋을 숨기면 달 칸이 곁에 오고 다시 그려도(이 브라우저 기억) 그대로 · 다른 표는 모두 보임, 읽기 표 · 로컬 편집 표 눈 단추에 숨긴 수(덩이가 처음 숨긴 칸이 있으면 첫 그림부터), 판 끝 Tab 은 읽기 표 칸 판처럼 돎(D7-KEYS ④) · 열 때 판 자체 초점(MB-KEYS 가).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { TableBlock } from '../../api/types.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { LocalTransport } from '../demo/localTransport.ts'
import { OpSender } from '../history/sender.ts'
import { LocalTable } from '../model/local.ts'
import { GridStore, type GridShell } from '../model/store.ts'
import { EditGrid } from './EditGrid.tsx'
import { forgetHiddenMemory, HideColumnsButton, useHiddenColumns } from './HideColumns.tsx'

const TEXTS = { hideCols: '열 {n}개 숨김', hideColsTitle: '열 보이기 · 숨기기', hideColsAll: '모두 고르기', changesButton: '적용 전' }

function shell(table: string): GridShell {
  return {
    table,
    title: '효율',
    keyCols: [{ name: '공정' }, { name: 'Area' }, { name: '소요기준' }, { name: '양산' }],
    valueCols: ['202611', '202612'],
    fmt: { kind: 'percent', digits: 2, int: false, min: 0, max: 1, blankZero: false },
    rows: 2,
    keys: ['A\u001fMI\u001fWF\u001f양산', 'B\u001fMI\u001fWF\u001f양산'],
    keyText: [['DEMO-공정 A', 'DEMO-공정 B'], ['MI', 'MI'], ['WF', 'WF'], ['양산', '양산']],
    values: [
      [0.9, 0.8],
      [0.7, 0.6],
    ],
    texts: TEXTS,
  }
}

function Harness(props: { store: GridStore; sender: OpSender }) {
  const columns = useHiddenColumns('demo_host', props.store)
  return (
    <>
      <HideColumnsButton store={props.store} texts={TEXTS} columns={columns} dataKey="demo_hide" />
      <EditGrid store={props.store} sender={props.sender} label="효율" height={200} toolbar widthHost="demo_host" hiddenCols={columns.hidden} />
    </>
  )
}

function mount(table = 'RQ_RUN_RATE') {
  const store = new GridStore(shell(table))
  const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
  const view = render(<Harness store={store} sender={sender} />)
  act(() => undefined)
  return view
}

const heads = (root: HTMLElement) => [...root.querySelectorAll('.cg-head-cell')].map((cell) => cell.textContent?.trim())

afterEach(() => {
  cleanup()
  window.localStorage.clear()
  forgetHiddenMemory()
})

describe('범용 편집 그리드 열 숨김', () => {
  it('분류 칸 셋을 숨기면 작업 줄 「열 3개 숨김」 · 달 칸이 곁에 오고, 다시 그려도 그대로, 다른 표 열쇠는 모두 보임', () => {
    const view = mount()
    const button = view.container.querySelector('[data-key="demo_hide"]') as HTMLButtonElement
    expect(button.textContent).toContain('열 0개 숨김')
    fireEvent.click(button)
    const menu = view.container.querySelector('[data-key="demo_hide_menu"]') as HTMLElement
    const boxes = [...menu.querySelectorAll('input[type="checkbox"]')] as HTMLInputElement[]
    // 「모두 고르기」 + 칸 여섯(분류 넷 · 달 둘).
    expect(boxes).toHaveLength(7)
    for (const at of [2, 3, 4]) fireEvent.click(boxes[at] as HTMLInputElement)
    expect(button.textContent).toContain('열 3개 숨김')
    expect(heads(view.container)).toEqual(['공정', '202611', '202612'])
    cleanup()
    forgetHiddenMemory()
    const again = mount()
    expect((again.container.querySelector('[data-key="demo_hide"]') as HTMLElement).textContent).toContain('열 3개 숨김')
    expect(heads(again.container)).toEqual(['공정', '202611', '202612'])
    cleanup()
    const other = mount('RQ_LOT_RATIO')
    expect(heads(other.container)).toEqual(['공정', 'Area', '소요기준', '양산', '202611', '202612'])
  })

  it('판 끝 칸 Tab 은 첫 칸으로, 첫 칸 Shift+Tab 은 끝 칸으로 돈다 — 겉이 같은 읽기 표 칸 판과 같은 걸음(보드 D7-KEYS ④)', () => {
    const view = mount()
    const button = view.container.querySelector('[data-key="demo_hide"]') as HTMLButtonElement
    button.focus()
    fireEvent.click(button)
    const menu = view.container.querySelector('[data-key="demo_hide_menu"]') as HTMLElement
    const stops = [...menu.querySelectorAll<HTMLElement>('input:not([disabled]), [tabindex]:not([tabindex="-1"])')]
    const first = stops[0] as HTMLElement
    const last = stops[stops.length - 1] as HTMLElement
    expect(stops.length).toBeGreaterThan(2)
    last.focus()
    // 막았으면 false(happy-dom 은 Tab 으로 초점을 옮기지 않으므로 막음 여부와 초점 자리로 잰다).
    expect(fireEvent.keyDown(last, { key: 'Tab' })).toBe(false)
    expect(document.activeElement).toBe(first)
    expect(fireEvent.keyDown(first, { key: 'Tab', shiftKey: true })).toBe(false)
    expect(document.activeElement).toBe(last)
    // 판은 열린 채다.
    expect(view.container.querySelector('[data-key="demo_hide_menu"]')).not.toBeNull()
  })

  it('판을 열면 초점이 판 자체에 서고, 판 자체에서 Tab 은 첫 칸 · Shift+Tab 은 끝 칸, Esc 는 판만 닫고 단추로 — 다른 칸 판과 같은 걸음(보드 MB-KEYS 가)', () => {
    const view = mount()
    const button = view.container.querySelector('[data-key="demo_hide"]') as HTMLButtonElement
    button.focus()
    fireEvent.click(button)
    const menu = view.container.querySelector('[data-key="demo_hide_menu"]') as HTMLElement
    expect(document.activeElement).toBe(menu)
    // 판(fieldset)은 tabindex -1 이어야 Chrome 이 초점을 준다 — happy-dom 은 tabindex 없는 fieldset 에도 초점을 주어 위 줄만으로는 못 잡는다.
    expect(menu.getAttribute('tabindex')).toBe('-1')
    const stops = [...menu.querySelectorAll<HTMLElement>('input:not([disabled]), [tabindex]:not([tabindex="-1"])')]
    const first = stops[0] as HTMLElement
    const last = stops[stops.length - 1] as HTMLElement
    // 막았으면 false — 판 자체에서 Tab · Shift+Tab 은 판 밖으로 나가지 않는다.
    expect(fireEvent.keyDown(menu, { key: 'Tab' })).toBe(false)
    expect(document.activeElement).toBe(first)
    menu.focus()
    expect(fireEvent.keyDown(menu, { key: 'Tab', shiftKey: true })).toBe(false)
    expect(document.activeElement).toBe(last)
    menu.focus()
    expect(fireEvent.keyDown(menu, { key: 'Escape' })).toBe(false)
    expect(view.container.querySelector('[data-key="demo_hide_menu"]')).toBeNull()
    expect(document.activeElement).toBe(button)
  })
})

describe('읽기 표 · 로컬 편집 표 눈 단추의 숨긴 수', () => {
  it('읽기 표 — 덩이가 처음 숨긴 칸이 있으면 첫 그림부터 수가 서고, 숨긴 것이 없으면 수 없음', () => {
    const table: TableBlock = {
      columns: [
        { name: '설비', label: '설비', kind: 'text', align: 'left' },
        { name: '메모', label: '메모', kind: 'text', align: 'left', hidden: true },
        { name: '수', label: '수', kind: 'number', align: 'right' },
      ],
      rows: [
        [
          { value: 'DEMO-설비 A', text: 'DEMO-설비 A' },
          { value: '', text: '' },
          { value: 1, text: '1' },
        ],
      ],
      height: 'content',
    }
    const view = render(<DataTable screen="s" name="h" table={table} csv={null} />)
    expect(view.getByTestId('capa-tool-count').textContent).toBe('1')
    cleanup()
    const plain = render(<DataTable screen="s" name="p" table={{ ...table, columns: table.columns.map((column) => ({ ...column, hidden: false })) }} csv={null} />)
    expect(plain.queryByTestId('capa-tool-count')).toBeNull()
  })

  it('로컬 편집 표 — 막대 칸 판으로 숨기면 눈 단추에 수', () => {
    const table = new LocalTable({
      table: 'DEMO_LOCAL',
      title: '데모',
      columns: [
        { name: '공정', fmt: { kind: 'text' } },
        { name: '비고', fmt: { kind: 'text' } },
      ],
      rows: [['DEMO-공정 A', '']],
    } as never)
    const view = render(<EditGrid store={table.store} sender={table.sender} label="데모" local={{ name: 'demo' }} />)
    expect(view.queryByTestId('capa-tool-count')).toBeNull()
    fireEvent.click(view.container.querySelector('[data-key="demo_columns"]') as HTMLElement)
    const menu = view.container.querySelector('[data-key="demo_columns_menu"]') as HTMLElement
    const rows = [...menu.querySelectorAll('label')]
    const memo = rows.find((row) => row.textContent?.includes('비고'))?.querySelector('input') as HTMLInputElement
    fireEvent.click(memo)
    expect(view.getByTestId('capa-tool-count').textContent).toBe('1')
  })
})
