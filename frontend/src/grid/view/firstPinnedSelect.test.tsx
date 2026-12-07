// Purpose: 시험 — 로컬 편집 표 열 숨김 판의 첫 고정 칸 잠금(grid-23)이 앞에 붙는 「선택」 체크 칸을 건너뛰어 그 다음 고정 칸(비가동 일정 설비명 · 기존 보유대수 공정)을 잠그는지.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { LocalTable } from '../model/local.ts'
import { EditGrid } from './EditGrid.tsx'

const lockedRows = (root: ParentNode) => [...root.querySelectorAll('.capa-table-pick-row[data-locked]')].map((row) => row.textContent?.trim())
const pickRows = (root: ParentNode) => [...root.querySelectorAll('.capa-table-pick-row')].map((row) => row.textContent?.trim())

afterEach(() => cleanup())

function open(table: LocalTable): HTMLElement {
  const view = render(<EditGrid store={table.store} sender={table.sender} label="데모" local={{ name: 'demo' }} />)
  fireEvent.click(view.container.querySelector('[data-key="demo_columns"]') as HTMLElement)
  return view.container.querySelector('[data-key="demo_columns_menu"]') as HTMLElement
}

describe('첫 고정 칸 잠금 — 「선택」 칸이 앞에 붙은 로컬 편집 표', () => {
  it('비가동 일정 꼴(선택 + 고정 설비명) — 선택 칸은 잠기지 않고 설비명이 잠김, 「모두 고르기」 를 꺼도 설비명은 남음', () => {
    const table = new LocalTable({
      table: 'DEMO_DOWNTIME',
      title: '비가동 일정',
      columns: [
        { name: '선택', fmt: { kind: 'bool' } },
        { name: '설비명', fmt: { kind: 'text' } },
        { name: '비가동유형', fmt: { kind: 'text' } },
        { name: '시작', fmt: { kind: 'text' } },
      ],
      pinned: 2,
      rows: [[0, 'DEMO-설비 A', 'PM', '2026-11-02']],
    } as never)
    const menu = open(table)
    expect(lockedRows(menu)).toEqual(['설비명'])
    expect(pickRows(menu)).toContain('선택')
    const all = menu.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')[0] as HTMLInputElement
    if (!all.checked) fireEvent.click(all)
    fireEvent.click(menu.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')[0] as HTMLInputElement)
    const lockedBox = menu.querySelector('.capa-table-pick-row[data-locked] input') as HTMLInputElement
    expect(lockedBox.checked).toBe(true)
  })

  it('기존 보유대수 꼴(선택 + 고정 공정) — 공정이 잠김, 읽기 등급(선택 칸 없음)도 공정', () => {
    const editable = new LocalTable({
      table: 'DEMO_BASELINE',
      title: '기존 보유대수',
      columns: [
        { name: '선택', fmt: { kind: 'bool' } },
        { name: '공정', fmt: { kind: 'text' } },
        { name: '분류', fmt: { kind: 'text' } },
      ],
      pinned: 2,
      rows: [[0, 'DEMO-공정 A', 'DEMO-분류']],
    } as never)
    expect(lockedRows(open(editable))).toEqual(['공정'])
    cleanup()
    const readOnly = new LocalTable({
      table: 'DEMO_BASELINE',
      title: '기존 보유대수',
      columns: [
        { name: '공정', fmt: { kind: 'text' } },
        { name: '분류', fmt: { kind: 'text' } },
      ],
      pinned: 1,
      rows: [['DEMO-공정 A', 'DEMO-분류']],
    } as never)
    expect(lockedRows(open(readOnly))).toEqual(['공정'])
  })

  it('고정이 선택 칸 하나뿐인 표는 잠글 칸이 없다', () => {
    const table = new LocalTable({
      table: 'DEMO_ONLY_PICK',
      title: '데모',
      columns: [
        { name: '선택', fmt: { kind: 'bool' } },
        { name: '설비명', fmt: { kind: 'text' } },
      ],
      pinned: 1,
      rows: [[0, 'DEMO-설비 A']],
    } as never)
    expect(lockedRows(open(table))).toEqual([])
  })
})
