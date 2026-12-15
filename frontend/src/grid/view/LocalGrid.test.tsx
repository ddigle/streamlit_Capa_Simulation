// Purpose: 편집 표 바닥 — 로컬 편집 꾸러미 꼴(EditGrid local — st.data_editor 짝)을 happy-dom 위에서 본다: 줄 31 · 높이 상한 · 줄 표지 칸 · 끝 줄 · 고른 줄 지우기 · 막대 넷 · 막대 칸 판(여는 초점 판 자체 · 판 끝 Tab 돎 · 판 자체 Esc · 팝오버 판과 늘 하나만) · 감춘 칸 · 정렬 없음 · 상태 줄 없음.
// 실제 그리기(화소)는 머리 없는 브라우저 짝 확인(w10-grid-local cut_probe) 몫이다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { LocalTable } from '../model/local.ts'
import { Popover } from '../../ui/stlike/stlike.tsx'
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
    ...(options.fixedHeight ? { fixedHeight: options.fixedHeight } : {}),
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
  it('한 칸 붙이기 — 고른 칸이든 열린 편집 칸(글 전체를 갈아 끼울 때)이든 Excel 지킴을 한 겹 벗긴다', async () => {
    const { table, input } = setup(2)
    const paste = (text: string) => !fireEvent.paste(input, { clipboardData: { getData: () => text } })
    expect(paste("'-DEMO 이름\r\n")).toBe(true)
    await settle()
    expect(table.store.rawText(0, 0)).toBe('-DEMO 이름')
    fireEvent.keyDown(input, { key: 'F2' })
    expect(input.className).toContain('is-editing')
    // 글 끝에 끼우는 붙여넣기는 브라우저 기본 그대로다.
    expect(paste("'=x")).toBe(false)
    input.select()
    expect(paste("''=x")).toBe(true)
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(table.store.rawText(0, 0)).toBe("'=x")
  })

  it('줄 31px(머리 32 아래) · 높이는 내용(머리 + 줄 + 끝 줄 + 둘레 − 1 — glide 는 끝 줄 아래 선이 둘레 선)과 350 가운데 작은 쪽 · 상태 줄 없음', () => {
    const small = setup(3)
    const scroll = small.view.container.querySelector('.cg-scroll') as HTMLElement
    expect(rows(small.view.container).slice(0, 2).map((row) => row.style.top)).toEqual(['32px', '63px'])
    // 지금 glide 상자 = 31 × (줄 + 끝 줄 + 머리) + 2(잰 값 188 · 95 · 64) — 머리 32(선 포함) + 줄 31 × 4 + 둘레 2 − 1.
    expect(scroll.style.height).toBe(`${31 * 5 + 2}px`)
    // 끝 줄(줄 더하기)이 맨 끝 줄 — 한 줄 − 1px · 아래 선 없음(is-last), 바닥 높이도 1px 짧다.
    const append = small.view.container.querySelector('.cg-append') as HTMLElement
    expect(append.classList.contains('is-last')).toBe(true)
    expect(append.style.height).toBe('30px')
    expect((small.view.container.querySelector('.cg-sizer') as HTMLElement).style.height).toBe(`${32 + 4 * 31 - 1}px`)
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
    // 지금 st.data_editor(hide_index=True)도 판에 「(index)」 줄이 있다(두 앱 잰 값).
    expect([...menu.querySelectorAll('.capa-table-pick-text')].map((node) => node.textContent)).toEqual(['모두 고르기', '(index)', '공정', 'Cutoff일수'])
    fireEvent.click(menu.querySelectorAll('input')[3] as HTMLInputElement)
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
    // 모두 고르기 · (index) · 칸 셋 — 색인 칸은 처음 숨어 「모두 고르기」 는 가로줄(일부만 고름, 칠은 섬).
    expect(menu.querySelectorAll('.capa-table-pick-list .capa-table-pick-input')).toHaveLength(5)
    expect(menu.querySelectorAll('.capa-table-pick-box[data-on]')).toHaveLength(4)
    const all = menu.querySelectorAll('input')[0] as HTMLInputElement
    expect(all.indeterminate).toBe(true)
    fireEvent.click(menu.querySelectorAll('input')[4] as HTMLInputElement)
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

  it('막대 칸 판을 열면 초점이 판 자체에 서고 판 끝 Tab 은 돈다(지금 st.data_editor 칸 판 — 읽기 표 칸 판과 같은 걸음), 판 자체 Esc 는 판만 닫는다', () => {
    const { view } = setup(2)
    const toggle = view.container.querySelector('[data-key="demo_columns"]') as HTMLButtonElement
    toggle.focus()
    fireEvent.click(toggle)
    const menu = view.container.querySelector('[data-key="demo_columns_menu"]') as HTMLElement
    expect(document.activeElement).toBe(menu)
    // 판(fieldset)은 tabindex -1 이어야 Chrome 이 초점을 준다 — happy-dom 은 tabindex 없는 fieldset 에도 초점을 주어 위 줄만으로는 못 잡는다.
    expect(menu.getAttribute('tabindex')).toBe('-1')
    const boxes = [...menu.querySelectorAll<HTMLInputElement>('input')]
    const first = boxes[0] as HTMLInputElement
    const last = boxes[boxes.length - 1] as HTMLInputElement
    // 판 자체에서 Tab 은 첫 칸, Shift+Tab 은 끝 칸.
    expect(fireEvent.keyDown(menu, { key: 'Tab' })).toBe(false)
    expect(document.activeElement).toBe(first)
    menu.focus()
    expect(fireEvent.keyDown(menu, { key: 'Tab', shiftKey: true })).toBe(false)
    expect(document.activeElement).toBe(last)
    // 끝 칸 Tab 은 첫 칸, 첫 칸 Shift+Tab 은 끝 칸 — 판 밖(막대 CSV · 찾기)으로 나가지 않는다.
    expect(fireEvent.keyDown(last, { key: 'Tab' })).toBe(false)
    expect(document.activeElement).toBe(first)
    expect(fireEvent.keyDown(first, { key: 'Tab', shiftKey: true })).toBe(false)
    expect(document.activeElement).toBe(last)
    menu.focus()
    expect(fireEvent.keyDown(menu, { key: 'Escape' })).toBe(false)
    expect(view.container.querySelector('[data-key="demo_columns_menu"]')).toBeNull()
    expect(document.activeElement).toBe(toggle)
  })

  it('둘레 판 안 칸 판 — 판 자체 Esc 는 칸 판만 닫고 둘레 판은 남는다', () => {
    const table = new LocalTable({ table: 'DEMO_CUTOFF', title: '공정별 Cut-off', columns: COLUMNS, rows: [['DEMO-P0', 0.5, '']] })
    const local: LocalGridOptions = { dynamic: false, csv: null, name: 'demo' }
    const view = render(
      <Popover label="둘레">
        <EditGrid store={table.store} sender={table.sender} readOnly={false} label="데모" local={local} hiddenCols={[]} />
      </Popover>,
    )
    fireEvent.click(view.getByRole('button', { name: '둘레' }))
    const toggle = view.container.querySelector('[data-key="demo_columns"]') as HTMLButtonElement
    toggle.focus()
    fireEvent.click(toggle)
    const menu = view.container.querySelector('[data-key="demo_columns_menu"]') as HTMLElement
    expect(fireEvent.keyDown(menu, { key: 'Escape' })).toBe(false)
    expect(view.container.querySelector('[data-key="demo_columns_menu"]')).toBeNull()
    expect(document.activeElement).toBe(toggle)
    // 둘레 판은 열린 채 — 막대 단추가 남아 있다.
    expect(view.container.querySelector('[data-key="demo_columns"]')).toBe(toggle)
  })

  it('칸 판은 팝오버 판과 늘 하나만 — 칸 판을 연 채 다른 판 단추를 키보드로 가 열면 칸 판이 닫힌다(지금 st.popover · 보드 D7-KEYS ⑤)', () => {
    const table = new LocalTable({ table: 'DEMO_CUTOFF', title: '공정별 Cut-off', columns: COLUMNS, rows: [['DEMO-P0', 0.5, '']] })
    const local: LocalGridOptions = { dynamic: false, csv: null, name: 'demo' }
    const view = render(
      <div>
        <EditGrid store={table.store} sender={table.sender} readOnly={false} label="데모" local={local} hiddenCols={[]} />
        <Popover label="다른 판">
          <button type="button">다른 판 칸</button>
        </Popover>
      </div>,
    )
    const toggle = view.container.querySelector('[data-key="demo_columns"]') as HTMLButtonElement
    toggle.focus()
    fireEvent.click(toggle)
    expect(view.container.querySelector('[data-key="demo_columns_menu"]')).not.toBeNull()
    const other = view.getByRole('button', { name: '다른 판' })
    other.focus()
    fireEvent.click(other)
    expect(view.container.querySelector('[data-key="demo_columns_menu"]')).toBeNull()
    expect(view.getByRole('button', { name: '다른 판 칸' })).toBeTruthy()
  })

  it('높이를 못박은 표(지금 height=)는 내용 아래 빈자리에 31px 마다 빈 줄(줄 표지 칸 · 칸)을 그리고 끝 줄 아래 선을 남긴다 — 지금 glide 빈 줄', () => {
    const { view } = setup(2, { fixedHeight: 420 })
    const scroll = view.container.querySelector('.cg-scroll') as HTMLElement
    expect(scroll.style.height).toBe('420px')
    const filler = view.container.querySelector('.cg-filler') as HTMLElement
    // 내용 = 머리 32 + (줄 2 + 끝 줄) × 31 = 125 → 빈자리 418 − 125 = 293 → 빈 줄 10(끝 줄은 잘림).
    expect(filler.style.top).toBe('125px')
    expect(filler.style.height).toBe('293px')
    const blanks = [...filler.querySelectorAll<HTMLElement>('.cg-blank')]
    expect(blanks).toHaveLength(10)
    expect(blanks.map((row) => row.style.top).slice(0, 2)).toEqual(['0px', '31px'])
    expect(blanks[0]?.querySelectorAll('.cg-marker')).toHaveLength(1)
    expect(blanks[0]?.querySelectorAll('.cg-cell')).toHaveLength(3)
    expect(view.container.querySelector('.is-last')).toBeNull()
    expect((view.container.querySelector('.cg-sizer') as HTMLElement).style.height).toBe('125px')
  })

  it('칸 판 「(index)」 를 켜면 줄 표지 칸 뒤에 원본 줄 번호 칸(머리 빈칸 · 44px)이 서고 끄면 걷힌다', () => {
    const { view } = setup(3)
    expect(view.container.querySelector('.cg-index')).toBeNull()
    fireEvent.click(view.container.querySelector('[data-key="demo_columns"]') as HTMLElement)
    const menu = view.container.querySelector('[data-key="demo_columns_menu"]') as HTMLElement
    fireEvent.click(menu.querySelectorAll('input')[1] as HTMLInputElement)
    expect((menu.querySelectorAll('input')[0] as HTMLInputElement).checked).toBe(true)
    const cells = [...view.container.querySelectorAll<HTMLElement>('.cg-row:not(.cg-append) .cg-index')]
    expect(cells.map((cell) => cell.textContent)).toEqual(['0', '1', '2'])
    expect(cells[0]?.style.width).toBe('44px')
    expect(view.container.querySelectorAll('.cg-head .cg-index')).toHaveLength(1)
    fireEvent.click(menu.querySelectorAll('input')[1] as HTMLInputElement)
    expect(view.container.querySelector('.cg-index')).toBeNull()
  })

  it('Ctrl+Z · Ctrl+Y · Ctrl+Shift+Z 는 칸을 되돌리지 않는다 — 지금 st.data_editor(glide)는 되돌리기가 없다', async () => {
    const { input, table } = setup(2)
    // 첫 줄 셋째 칸으로(처음 고른 칸은 첫 줄 첫 칸).
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.keyDown(input, { key: 'Enter' })
    fireEvent.input(input, { target: { value: 'DEMO 고침' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(table.values()[0]?.[2]).toBe('DEMO 고침')
    for (const keys of [{ key: 'z', ctrlKey: true }, { key: 'y', ctrlKey: true }, { key: 'z', ctrlKey: true, shiftKey: true }]) {
      fireEvent.keyDown(input, keys)
      await settle()
      expect(table.values()[0]?.[2]).toBe('DEMO 고침')
    }
  })

  it('마지막 줄에서 Enter 확정 · ↓ 는 고른 칸이 끝 줄 같은 칸으로 가고, 거기서 글쇠는 받지 않고 Enter 는 줄을 더해 그 칸 편집기를 연다 — 지금 glide', async () => {
    const { view, input, table } = setup(2)
    // 마지막 줄(둘째) 둘째 칸으로.
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.keyDown(input, { key: 'Enter' })
    fireEvent.input(input, { target: { value: '7' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(table.values()[1]?.[1]).toBe(7)
    // 끝 줄 같은 칸(둘째 칸)만 칠하고 마지막 줄 지금 칸 선은 걷힌다.
    expect(view.container.querySelector('.cg-append-sel')).not.toBeNull()
    expect(view.container.querySelector('.cg-row:not(.cg-append) .is-active')).toBeNull()
    fireEvent.input(input, { target: { value: 'x' } })
    expect(input.className).not.toContain('is-editing')
    expect(table.store.rows).toBe(2)
    fireEvent.keyDown(input, { key: 'ArrowUp' })
    expect(view.container.querySelector('.cg-append-sel')).toBeNull()
    expect(rows(view.container)[1]?.querySelector('.is-active')).not.toBeNull()
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    expect(view.container.querySelector('.cg-append-sel')).not.toBeNull()
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(table.store.rows).toBe(3)
    expect(input.className).toContain('is-editing')
    fireEvent.input(input, { target: { value: '3' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(table.values()[2]).toEqual([null, 3, null])
  })

  it('끝 줄을 고른 동안 Delete · Backspace · F2 · 붙여넣기는 가려진 마지막 줄 칸을 고치지 않는다', async () => {
    const { input, table } = setup(2)
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    for (const key of ['Delete', 'Backspace', 'F2']) fireEvent.keyDown(input, { key })
    fireEvent.paste(input, { clipboardData: { getData: () => '9' } })
    await settle()
    expect(input.className).not.toContain('is-editing')
    expect(table.values()[1]?.[1]).toBe(1.5)
    expect(table.store.rows).toBe(2)
  })
})
