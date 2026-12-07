// Purpose: 열 숨김 판 첫 고정 칸 잠금(grid-23 — R10 ② 첫 칸 고정 · 숨김 금지) — 편집 그리드 판 · pinned 칸이 있는 읽기 표 판 · pinned 가 있는 로컬 편집 표 판에서 첫 고정 칸 줄은 켜진 채 잠기고 까닭 풍선, 「모두 고르기」 를 꺼도 남음, 고정 칸이 없는 읽기 표 판은 그대로.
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

const TEXTS = { hideCols: '열 {n}개 숨김', hideColsAll: '모두 고르기', hideColsLocked: '첫 고정 칸은 줄을 읽는 기준이라 숨기지 않습니다', changesButton: '적용 전' }

function shell(): GridShell {
  return {
    table: 'RQ_RUN_RATE',
    title: '효율',
    keyCols: [{ name: '공정' }, { name: '양산' }],
    valueCols: ['202611', '202612'],
    fmt: { kind: 'percent', digits: 2, int: false, min: 0, max: 1, blankZero: false },
    rows: 1,
    keys: ['A\u001f양산'],
    keyText: [['DEMO-공정 A'], ['양산']],
    values: [[0.9, 0.8]],
    texts: TEXTS,
  }
}

function Harness(props: { store: GridStore; sender: OpSender }) {
  const columns = useHiddenColumns('demo_pin', props.store)
  return (
    <>
      <HideColumnsButton store={props.store} texts={TEXTS} columns={columns} dataKey="demo_hide" />
      <EditGrid store={props.store} sender={props.sender} label="효율" height={200} toolbar widthHost="demo_pin" hiddenCols={columns.hidden} />
    </>
  )
}

const lockedRows = (root: ParentNode) => [...root.querySelectorAll('.capa-table-pick-row[data-locked]')].map((row) => row.textContent?.trim())

afterEach(() => {
  cleanup()
  window.localStorage.clear()
  forgetHiddenMemory()
})

describe('첫 고정 칸 잠금', () => {
  it('편집 그리드 판 — 첫 열쇠 칸 줄은 켜진 채 잠기고 까닭 풍선, 「모두 고르기」 를 꺼도 남는다', () => {
    const store = new GridStore(shell())
    const sender = new OpSender(store, new LocalTransport(store.shell), { rev: 0, gen: 'g', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
    const view = render(<Harness store={store} sender={sender} />)
    act(() => undefined)
    fireEvent.click(view.container.querySelector('[data-key="demo_hide"]') as HTMLElement)
    const menu = view.container.querySelector('[data-key="demo_hide_menu"]') as HTMLElement
    expect(lockedRows(menu)).toEqual(['공정'])
    const lockedBox = menu.querySelector('.capa-table-pick-row[data-locked] input') as HTMLInputElement
    expect(lockedBox.disabled).toBe(true)
    expect(lockedBox.checked).toBe(true)
    // 까닭 풍선 — 공용 풍선(title 없이) · 꺼진 상자 대신 감싼 칸이 키보드 자리.
    const wrap = menu.querySelector('[data-key="capa-table-pick-lock"]') as HTMLElement
    expect(wrap.getAttribute('tabindex')).toBe('0')
    expect(menu.querySelector('[title]')).toBeNull()
    fireEvent.click(menu.querySelectorAll('input[type="checkbox"]')[0] as HTMLInputElement)
    expect((view.container.querySelector('[data-key="demo_hide"]') as HTMLElement).textContent).toContain('열 3개 숨김')
    expect([...view.container.querySelectorAll('.cg-head-cell')].map((cell) => cell.textContent?.trim())).toEqual(['공정'])
  })

  it('읽기 표 — pinned 칸이 있으면 그 첫 칸 줄이 잠기고 「모두 고르기」 를 꺼도 남음, 고정 칸이 없는 표 판은 그대로', () => {
    const table: TableBlock = {
      columns: [
        { name: '단계', label: '단계', kind: 'text', align: 'left' },
        { name: '설비 ID', label: '설비 ID', kind: 'text', align: 'left', pinned: true },
        { name: '대수', label: '대수', kind: 'number', align: 'right' },
      ],
      rows: [
        [
          { value: 'DEMO-단계', text: 'DEMO-단계' },
          { value: 'DEMO-EQ-01', text: 'DEMO-EQ-01' },
          { value: 1, text: '1' },
        ],
      ],
      height: 'content',
    }
    const view = render(<DataTable screen="s" name="pin" table={table} csv={null} />)
    fireEvent.click(view.container.querySelector('[data-key="s_pin_columns"]') as HTMLElement)
    const menu = view.container.querySelector('[data-key="s_pin_columns_menu"]') as HTMLElement
    expect(lockedRows(menu)).toEqual(['설비 ID'])
    // 색인 칸이 꺼진 표는 「모두 고르기」 가 가로줄(일부) — 한 번 누르면 모두 켜고, 다시 누르면 끈다.
    const all = () => (view.container.querySelector('[data-key="s_pin_columns_menu"]') as HTMLElement).querySelectorAll('input[type="checkbox"]')[0] as HTMLInputElement
    if (!all().checked) fireEvent.click(all())
    fireEvent.click(all())
    expect([...view.container.querySelectorAll('thead th')].map((cell) => cell.textContent?.trim()).filter(Boolean)).toEqual(['설비 ID'])
    cleanup()
    const plain = render(<DataTable screen="s" name="plain" table={{ ...table, columns: table.columns.map((column) => ({ ...column, pinned: false })) }} csv={null} />)
    fireEvent.click(plain.container.querySelector('[data-key="s_plain_columns"]') as HTMLElement)
    expect(lockedRows(plain.container.querySelector('[data-key="s_plain_columns_menu"]') as HTMLElement)).toEqual([])
  })

  it('로컬 편집 표 — spec.pinned 앞 칸 가운데 첫 칸이 잠김(고정이 없으면 그대로)', () => {
    const make = (pinned: number) =>
      new LocalTable({
        table: 'DEMO_DOWNTIME',
        title: '비가동 일정',
        columns: [
          { name: '설비명', fmt: { kind: 'text' } },
          { name: '시작', fmt: { kind: 'text' } },
          { name: '비고', fmt: { kind: 'text' } },
        ],
        pinned,
        rows: [['DEMO-설비 A', '2026-11-02', '']],
      } as never)
    const pinnedTable = make(1)
    const view = render(<EditGrid store={pinnedTable.store} sender={pinnedTable.sender} label="데모" local={{ name: 'demo' }} />)
    fireEvent.click(view.container.querySelector('[data-key="demo_columns"]') as HTMLElement)
    expect(lockedRows(view.container.querySelector('[data-key="demo_columns_menu"]') as HTMLElement)).toEqual(['설비명'])
    cleanup()
    const free = make(0)
    const plain = render(<EditGrid store={free.store} sender={free.sender} label="데모" local={{ name: 'demo' }} />)
    fireEvent.click(plain.container.querySelector('[data-key="demo_columns"]') as HTMLElement)
    expect(lockedRows(plain.container.querySelector('[data-key="demo_columns_menu"]') as HTMLElement)).toEqual([])
  })
})
