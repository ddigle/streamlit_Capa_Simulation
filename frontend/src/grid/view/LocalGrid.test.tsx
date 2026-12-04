// Purpose: 편집 표 바닥 — 로컬 편집 꾸러미 꼴(EditGrid local — st.data_editor 짝)을 happy-dom 위에서 본다: 줄 31 · 높이 상한 · 줄 표지 칸 · 끝 줄 · 고른 줄 지우기 · 막대 넷 · 감춘 칸 · 정렬 없음 · 상태 줄 없음.
// 실제 그리기(화소)는 머리 없는 브라우저 짝 확인(w10-grid-local cut_probe) 몫이다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { LocalTable } from '../model/local.ts'
import { EditGrid, type LocalGridOptions } from './EditGrid.tsx'

const COLUMNS = [
  { name: '공정', fmt: { kind: 'text' } },
  { name: 'Cutoff일수', fmt: { kind: 'fixed', digits: 1, min: 0 }, help: '표준 납기 일수' },
  { name: '비고', fmt: { kind: 'text' } },
] as const

function setup(rows = 3, options: Partial<LocalGridOptions> & { readOnly?: boolean; hiddenCols?: number[] } = {}) {
  const table = new LocalTable({
    table: 'DEMO_CUTOFF',
    title: '공정별 Cut-off',
    columns: COLUMNS,
    rows: Array.from({ length: rows }, (_row, r) => [`DEMO-P${r}`, r + 0.5, r % 2 ? '' : 'DEMO 기준']),
  })
  const csvs: string[] = []
  const local: LocalGridOptions = {
    dynamic: options.dynamic ?? true,
    onAddRow: () => table.addRow(),
    onDeleteRows: (picked) => table.deleteRows(picked),
    csv: (shown) => {
      const text = table.csv(shown)
      csvs.push(text)
      return text
    },
    name: 'demo',
  }
  const view = render(<EditGrid store={table.store} sender={table.sender} readOnly={options.readOnly ?? false} label="데모" local={local} hiddenCols={options.hiddenCols ?? []} />)
  const input = view.container.querySelector('textarea') as HTMLTextAreaElement
  return { table, view, input, csvs }
}

const rows = (root: HTMLElement) => [...root.querySelectorAll<HTMLElement>('.cg-row:not(.cg-append)')]
const texts = (row: HTMLElement | undefined) => [...(row?.querySelectorAll('[role="gridcell"]') ?? [])].map((cell) => cell.textContent ?? '')

async function settle() {
  await act(async () => {
    for (let k = 0; k < 6; k += 1) await Promise.resolve()
  })
}

afterEach(() => cleanup())

describe('로컬 편집 꾸러미 꼴(EditGrid local)', () => {
  it('줄 31px(머리 32 아래) · 높이는 내용(머리 + 줄 + 끝 줄 + 둘레)과 350 가운데 작은 쪽 · 상태 줄 없음', () => {
    const small = setup(3)
    const scroll = small.view.container.querySelector('.cg-scroll') as HTMLElement
    expect(rows(small.view.container).slice(0, 2).map((row) => row.style.top)).toEqual(['32px', '63px'])
    expect(scroll.style.height).toBe(`${32 + 4 * 31 + 2}px`)
    expect((small.view.container.querySelector('.cg-status') as HTMLElement).hidden).toBe(true)
    cleanup()
    const big = setup(40)
    expect((big.view.container.querySelector('.cg-scroll') as HTMLElement).style.height).toBe('350px')
  })

  it('머리는 편집 표지 + 글(정렬 풍선 title 없음), 글 칸 왼쪽 · 수 칸 오른쪽, 처음엔 고른 칸을 그리지 않는다', () => {
    const { view } = setup(2)
    const heads = [...view.container.querySelectorAll('[role="columnheader"]')]
    expect(heads.map((head) => head.textContent)).toEqual(['공정', 'Cutoff일수', '비고'])
    expect(heads.every((head) => head.querySelector('.cg-edit-mark') && !head.getAttribute('title'))).toBe(true)
    const first = rows(view.container)[0]?.querySelectorAll('[role="gridcell"]') ?? []
    expect([...first].map((cell) => cell.className.split(' ')[1])).toEqual(['cg-text', 'cg-num', 'cg-text'])
    expect(view.container.querySelector('.is-active')).toBeNull()
    expect(view.container.querySelector('.cg-head-cell.is-sel')).toBeNull()
  })

  it('막대 차례 — 줄 더하기 · 칸 보이기 · CSV · 찾기(이름은 aria-label · 공용 풍선), 막대 「줄 더하기」 는 줄만 더하고 편집기를 열지 않는다', () => {
    const { view, input, table } = setup(2)
    const bar = view.container.querySelector('[data-testid="cg-local-bar"]') as HTMLElement
    const labels = () => [...bar.querySelectorAll('button')].map((button) => button.getAttribute('aria-label'))
    expect(labels()).toEqual(['줄 더하기', '칸 보이기 · 숨기기', 'CSV 내려받기', '찾기'])
    fireEvent.click(bar.querySelector('[data-key="demo_add"]') as HTMLElement)
    expect(table.store.rows).toBe(3)
    expect(input.className).not.toContain('is-editing')
  })

  it('끝 줄을 누르면 줄을 더하고 새 줄 첫 칸 편집기를 연다 — 친 글이 새 줄 첫 칸에 든다', async () => {
    const { view, input, table } = setup(2)
    fireEvent.pointerDown(view.container.querySelector('.cg-append-cell') as HTMLElement, { button: 0 })
    expect(table.store.rows).toBe(3)
    expect(input.className).toContain('is-editing')
    fireEvent.input(input, { target: { value: '새 공정' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(table.values()[2]).toEqual(['새 공정', null, null])
  })

  it('줄 표지를 눌러 고른 줄은 막대 「고른 줄 지우기」 · Delete 로 지워지고, Esc 는 고름을 푼다', () => {
    const { view, input, table } = setup(4)
    const marker = (r: number) => rows(view.container)[r]?.querySelector('.cg-marker') as HTMLElement
    fireEvent.pointerDown(marker(1), { button: 0, clientX: 5, clientY: 32 + 31 + 10 })
    expect(rows(view.container).filter((row) => row.classList.contains('is-marked'))).toHaveLength(1)
    fireEvent.keyDown(input, { key: 'Escape' })
    expect(view.container.querySelector('.cg-row.is-marked')).toBeNull()
    fireEvent.pointerDown(marker(1), { button: 0, clientX: 5, clientY: 32 + 31 + 10 })
    fireEvent.pointerDown(marker(2), { button: 0, clientX: 5, clientY: 32 + 62 + 10 })
    const bar = view.container.querySelector('[data-testid="cg-local-bar"]') as HTMLElement
    expect(bar.querySelector('button')?.getAttribute('aria-label')).toBe('고른 줄 지우기')
    fireEvent.click(bar.querySelector('[data-key="demo_remove"]') as HTMLElement)
    expect(table.values().map((row) => row[0])).toEqual(['DEMO-P0', 'DEMO-P3'])
    fireEvent.pointerDown(marker(0), { button: 0, clientX: 5, clientY: 32 + 10 })
    fireEvent.keyDown(input, { key: 'Delete' })
    expect(table.values().map((row) => row[0])).toEqual(['DEMO-P3'])
  })

  it('줄을 더하고 지울 수 없는 표(거른 보기 · 읽기 전용)는 줄 표지 · 끝 줄 · 막대 더하기가 없고 머리를 누르면 정렬한다', () => {
    const { view } = setup(3, { dynamic: false })
    expect(view.container.querySelector('.cg-marker')).toBeNull()
    expect(view.container.querySelector('.cg-append')).toBeNull()
    expect(view.container.querySelector('[data-key="demo_add"]')).toBeNull()
    fireEvent.pointerDown(view.container.querySelector('[role="columnheader"][aria-colindex="2"]') as HTMLElement, { button: 0 })
    expect(view.container.querySelector('[aria-sort="ascending"]')).not.toBeNull()
    cleanup()
    const dyn = setup(3)
    fireEvent.pointerDown(dyn.view.container.querySelector('[role="columnheader"][aria-colindex="2"]') as HTMLElement, { button: 0 })
    expect(dyn.view.container.querySelector('[aria-sort]')).toBeNull()
  })

  it('감춘 칸은 그리지 않고 CSV 에서도 빠진다 — 막대 칸 보이기 판으로 감추고 다시 보인다', () => {
    const { view, csvs } = setup(2, { hiddenCols: [2] })
    expect([...view.container.querySelectorAll('[role="columnheader"]')].map((head) => head.textContent)).toEqual(['공정', 'Cutoff일수'])
    expect(texts(rows(view.container)[0])).toEqual(['DEMO-P0', '0.5'])
    fireEvent.click(view.container.querySelector('[data-key="demo_csv"]') as HTMLElement)
    expect(csvs[0]).toBe('﻿공정,Cutoff일수\nDEMO-P0,0.5\nDEMO-P1,1.5\n')
    fireEvent.click(view.container.querySelector('[data-key="demo_columns"]') as HTMLElement)
    const menu = view.container.querySelector('[data-key="demo_columns_menu"]') as HTMLElement
    // 부르는 쪽이 감춘 칸(표 보기)은 판에 없다 — 막대 판은 남은 칸만.
    expect([...menu.querySelectorAll('.capa-table-pick-text')].map((node) => node.textContent)).toEqual(['모두 고르기', '공정', 'Cutoff일수'])
    fireEvent.click(menu.querySelectorAll('input')[2] as HTMLInputElement)
    expect([...view.container.querySelectorAll('[role="columnheader"]')].map((head) => head.textContent)).toEqual(['공정'])
  })

  it('막대 칸 판은 공용 읽기 표 칸 판 — 창에 고정한 자리(top · left)를 받고 줄은 공용 줄(숨은 입력 + 체크 상자, 일부만 고르면 「모두 고르기」 가로줄), Esc 는 판만 닫는다', () => {
    const { view } = setup(2)
    const toggle = view.container.querySelector('[data-key="demo_columns"]') as HTMLButtonElement
    fireEvent.click(toggle)
    const menu = view.container.querySelector('[data-key="demo_columns_menu"]') as HTMLElement
    // 판 꼴(.capa-table-pick-menu)은 창에 고정(position fixed)이라 자리를 받지 않으면 창 왼쪽 위(팝업 밖)에 선다.
    expect(menu.style.top).not.toBe('')
    expect(menu.style.left).not.toBe('')
    expect(menu.querySelectorAll('.capa-table-pick-list .capa-table-pick-input')).toHaveLength(4)
    expect(menu.querySelectorAll('.capa-table-pick-box[data-on]')).toHaveLength(4)
    fireEvent.click(menu.querySelectorAll('input')[3] as HTMLInputElement)
    const all = menu.querySelectorAll('input')[0] as HTMLInputElement
    expect(all.indeterminate).toBe(true)
    expect(menu.querySelector('.capa-table-pick-box svg line')).not.toBeNull()
    const escape = new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true })
    const outer = { reached: false }
    const listen = () => {
      outer.reached = true
    }
    document.addEventListener('keydown', listen)
    act(() => {
      all.dispatchEvent(escape)
    })
    document.removeEventListener('keydown', listen)
    expect(view.container.querySelector('[data-key="demo_columns_menu"]')).toBeNull()
    expect(outer.reached).toBe(false)
    expect(document.activeElement).toBe(toggle)
  })
})
