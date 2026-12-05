// Purpose: 편집 표 바닥 — 로컬 편집 꾸러미 칸 꼴 넷(불 · 날짜 · 고르기 글 · 단위 수)과 잠긴 칸 · 고정 칸 · 분류 칸 · 전체 화면을 happy-dom 위에서 본다(지금 st.data_editor CheckboxColumn · DateColumn · SelectboxColumn · NumberColumn "%.2f 대" · disabled · pinned).
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { formatValue, parseInput } from '../core/format.ts'
import { dateText } from '../core/localKinds.ts'
import { LocalTable, type LocalColumn, type LocalTableSpec } from '../model/local.ts'
import { EditGrid, type LocalGridOptions } from './EditGrid.tsx'

const COLUMNS: LocalColumn[] = [
  { name: '선택', fmt: { kind: 'bool' } },
  { name: '설비명', fmt: { kind: 'text' }, faded: true },
  { name: '비가동유형', fmt: { kind: 'pick', options: ['고장', '공사', '기타'] } },
  { name: '시작일', fmt: { kind: 'date' } },
  { name: '대수', fmt: { kind: 'unit', digits: 2, min: 0, suffix: ' 대' } },
]

function setup(options: { locked?: boolean; local?: Partial<LocalGridOptions>; spec?: Partial<LocalTableSpec> } = {}) {
  const columns = COLUMNS.map((column, c) => (options.locked && c === 1 ? { ...column, locked: true } : column))
  const table = new LocalTable({
    table: 'DEMO_DT',
    title: '데모 비가동',
    columns,
    pinned: 2,
    rows: [
      [0, 'DEMO-EQ-001', '고장', '2026-10-20', 6],
      [1, 'DEMO-EQ-002', '공사', '2026-12-04', 1 / 3],
    ],
    ...options.spec,
  })
  const local: LocalGridOptions = { dynamic: true, onAddRow: () => table.addRow(), onDeleteRows: (picked) => table.deleteRows(picked), csv: (shown) => table.csv(shown), name: 'demo', ...options.local }
  const view = render(<EditGrid store={table.store} sender={table.sender} label="데모" local={local} />)
  const input = view.container.querySelector('textarea') as HTMLTextAreaElement
  return { table, view, input }
}

async function settle() {
  await act(async () => {
    for (let k = 0; k < 6; k += 1) await Promise.resolve()
  })
}

const cells = (root: HTMLElement, r: number) => [...(root.querySelectorAll('.cg-row:not(.cg-append)')[r]?.querySelectorAll<HTMLElement>('[role="gridcell"]') ?? [])]

afterEach(() => cleanup())

describe('로컬 칸 형식(localKinds)', () => {
  it('불 · 날짜 · 고르기 글 · 단위 수를 지금 st.data_editor 칸처럼 읽고 보인다', () => {
    expect(parseInput('TRUE', { kind: 'bool' }).value).toBe(1)
    expect(parseInput('', { kind: 'bool' }).value).toBe(0)
    expect(parseInput('maybe', { kind: 'bool' }).error).toBe('bool')
    expect(dateText('2026/1/5')).toBe('2026-01-05')
    expect(dateText('20260230')).toBeNull()
    expect(parseInput('2026.12.04', { kind: 'date' }).value).toBe('2026-12-04')
    expect(parseInput('12/04/2026', { kind: 'date' }).error).toBe('date')
    const pick = { kind: 'pick', options: ['고장', '공사'] }
    expect(parseInput(' 공사 ', pick).value).toBe('공사')
    expect(parseInput('정지', pick).error).toBe('choice')
    // 전부터 든 목록 밖 값(양식 값)은 그대로 둔다.
    expect(parseInput('정지', pick, '정지').value).toBe('정지')
    const unit = { kind: 'unit', digits: 2, min: 0, suffix: ' 대' }
    expect(formatValue(1 / 3, unit)).toBe('0.33 대')
    expect(parseInput('4.33 대', unit).value).toBe(4.33)
    expect(parseInput('-1', unit).error).toBe('min')
  })
})

describe('로컬 편집 표 칸 꼴(EditGrid local)', () => {
  it('불 칸은 체크 동그라미 — 누르면 바뀌고 Space 도 바꾼다(편집기를 열지 않는다), CSV 는 true/false', async () => {
    const { view, input, table } = setup()
    const box = cells(view.container, 0)[0]?.querySelector('.cg-bool-box') as HTMLElement
    expect(box).not.toBeNull()
    expect(box.hasAttribute('data-on')).toBe(false)
    fireEvent.pointerDown(box, { button: 0, clientX: 33 + 10, clientY: 32 + 10 })
    await settle()
    expect(table.values()[0]?.[0]).toBe(1)
    expect(input.className).not.toContain('is-editing')
    fireEvent.keyDown(input, { key: ' ' })
    await settle()
    expect(table.values()[0]?.[0]).toBe(0)
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(table.values()[0]?.[0]).toBe(1)
    expect(input.className).not.toContain('is-editing')
    expect(table.csv().split('\n')[1]).toBe('true,DEMO-EQ-001,고장,2026-10-20,6')
  })

  it('고르기 글 칸 편집기는 선택지 판 — 친 글로 거르고 화살표 · Enter 로 고른다, 목록 밖 글은 칸에 남지 않는다', async () => {
    const { input, table } = setup()
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.keyDown(input, { key: 'Enter' })
    const menu = () => document.querySelector('[data-testid="cg-pick-menu"]') as HTMLElement | null
    expect([...(menu()?.querySelectorAll('[role="option"]') ?? [])].map((node) => node.textContent)).toEqual(['고장', '공사', '기타'])
    expect(menu()?.querySelector('[aria-selected="true"]')?.textContent).toBe('고장')
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(table.values()[0]?.[2]).toBe('기타')
    expect(menu()).toBeNull()
    // 친 글로 거른다 — 「공」 이면 공사만.
    fireEvent.keyDown(input, { key: 'Enter' })
    fireEvent.input(input, { target: { value: '공' } })
    expect([...(menu()?.querySelectorAll('[role="option"]') ?? [])].map((node) => node.textContent)).toEqual(['공사'])
    fireEvent.pointerDown(menu()?.querySelector('[role="option"]') as HTMLElement)
    await settle()
    expect(table.values()[1]?.[2]).toBe('공사')
    // 목록 밖 글은 거절(앞 값 그대로).
    fireEvent.keyDown(input, { key: 'ArrowUp' })
    fireEvent.input(input, { target: { value: '정지' } })
    fireEvent.input(input, { target: { value: '정지' } })
    fireEvent.keyDown(input, { key: 'Escape' })
    fireEvent.keyDown(input, { key: 'Escape' })
    expect(table.values()[0]?.[2]).toBe('기타')
  })

  it('잠긴 칸은 머리 편집 표지가 없고 편집 · 붙여 넣기 · 지우기를 건너뛴다, 흐린 칸은 is-faded, 앞 두 칸은 고정 칸', async () => {
    const { view, input, table } = setup({ locked: true })
    const heads = [...view.container.querySelectorAll('[role="columnheader"]')]
    expect(heads.map((head) => Boolean(head.querySelector('.cg-edit-mark')))).toEqual([true, false, true, true, true])
    expect(cells(view.container, 0)[1]?.className).toContain('is-faded')
    expect(cells(view.container, 0)[0]?.className).toContain('cg-frozen')
    expect(cells(view.container, 0)[1]?.className).toContain('cg-frozen-last')
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(input.className).not.toContain('is-editing')
    fireEvent.keyDown(input, { key: 'Delete' })
    await settle()
    expect(table.values()[0]?.[1]).toBe('DEMO-EQ-001')
  })

  it('날짜 칸은 YYYY-MM-DD 로 맞춰 넣고 없는 날은 받지 않는다, 단위 수 편집기는 원값', async () => {
    const { input, table } = setup()
    for (let k = 0; k < 3; k += 1) fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.input(input, { target: { value: '2027/3/1' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(table.values()[0]?.[3]).toBe('2027-03-01')
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(input.value).toBe(String(1 / 3))
    fireEvent.keyDown(input, { key: 'Escape' })
    fireEvent.keyDown(input, { key: 'ArrowLeft' })
    fireEvent.input(input, { target: { value: '2027-02-30' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(table.values()[1]?.[3]).toBe('2026-12-04')
  })

  it('분류 칸(줄 수 고정 표)은 앞에 고칠 수 없게 서고 CSV 앞에 든다 · 막대 끝 「전체 화면」 은 켠 표만', () => {
    const table = new LocalTable({
      table: 'DEMO_GROUP',
      title: '라인 그룹',
      columns: [{ name: '라인 그룹', fmt: { kind: 'pick', options: ['DEMO-A', 'DEMO-B'] } }],
      keyColumns: [{ name: '공정', texts: ['DEMO-P1', 'DEMO-P2 · 보유 공정 밖'] }],
      rows: [['DEMO-A'], [null]],
    })
    const view = render(<EditGrid store={table.store} sender={table.sender} label="라인 그룹" local={{ dynamic: false, csv: (shown) => table.csv(shown), name: 'grp', fullscreen: true }} />)
    expect(cells(view.container, 1).map((cell) => cell.textContent)).toEqual(['DEMO-P2 · 보유 공정 밖', ''])
    expect(table.csv()).toBe('﻿공정,라인 그룹\nDEMO-P1,DEMO-A\nDEMO-P2 · 보유 공정 밖,\n')
    const labels = [...view.container.querySelectorAll('[data-testid="cg-local-bar"] button')].map((button) => button.getAttribute('aria-label'))
    expect(labels).toEqual(['칸 보이기 · 숨기기', 'CSV 내려받기', '찾기', '전체 화면'])
    cleanup()
    const plain = setup()
    expect(plain.view.container.querySelector('[data-key="demo_full"]')).toBeNull()
  })
})
