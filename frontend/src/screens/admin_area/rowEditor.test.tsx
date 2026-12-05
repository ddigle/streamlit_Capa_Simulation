// Purpose: Admin 줄 편집 표(RowEditor)가 로컬 편집 꾸러미(지금 st.data_editor 꼴)로 서는지 — 줄 표지 · 끝 줄 · 막대(전체 화면까지) · 줄 고침이 화면 값으로 가고 되돌아오는지 · 잠긴 칸 원본 값 · 수 칸 가장 작은 값 · 필수 칸 빈 새 줄은 보내지 않음.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { RowEditor, sendableRows, type EditColumn, type Row } from './RowEditor.tsx'

afterEach(() => cleanup())

async function settle() {
  await act(async () => {
    for (let k = 0; k < 6; k += 1) await Promise.resolve()
  })
}

function Harness(props: { columns: EditColumn[]; initial: Row[]; dynamic?: boolean; seen: Row[][] }) {
  const [rows, setRows] = useState<Row[]>(props.initial)
  return (
    <RowEditor
      name="demo_editor::page::tab"
      label="데모"
      columns={props.columns}
      rows={rows}
      dynamic={props.dynamic ?? false}
      onChange={(next) => {
        props.seen.push(next)
        setRows(next)
      }}
    />
  )
}

const RENAME: EditColumn[] = [
  { name: '공정', label: '공정 (원본)', kind: 'text' },
  { name: '표시명', label: '표시명 (화면 표기)', kind: 'text' },
]

describe('Admin 줄 편집 표 — 로컬 편집 꾸러미(B13)', () => {
  it('줄을 더하고 지우는 표는 줄 표지 · 끝 줄 · 막대(줄 더하기 · 칸 보이기 · CSV · 찾기 · 전체 화면) — 끝 줄로 더한 줄의 친 글이 화면 값에 간다', async () => {
    const seen: Row[][] = []
    const view = render(<Harness columns={RENAME} initial={[['DEMO_A', 'DEMO A']]} dynamic seen={seen} />)
    const root = view.container
    expect([...root.querySelectorAll('[role="columnheader"]')].map((head) => head.textContent)).toEqual(['공정 (원본)', '표시명 (화면 표기)'])
    expect(root.querySelectorAll('.cg-row .cg-marker').length).toBeGreaterThan(0)
    expect([...root.querySelectorAll('[data-testid="cg-local-bar"] button')].map((button) => button.getAttribute('aria-label'))).toEqual(['줄 더하기', '칸 보이기 · 숨기기', 'CSV 내려받기', '찾기', '전체 화면'])
    fireEvent.pointerDown(root.querySelector('.cg-append-cell') as HTMLElement, { button: 0 })
    const input = root.querySelector('textarea') as HTMLTextAreaElement
    fireEvent.input(input, { target: { value: 'DEMO_B' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(seen.at(-1)).toEqual([
      ['DEMO_A', 'DEMO A'],
      ['DEMO_B', null],
    ])
    // 줄 표지로 고른 줄을 Delete 로 지운다.
    fireEvent.pointerDown(root.querySelectorAll('.cg-row:not(.cg-append) .cg-marker')[0] as HTMLElement, { button: 0, clientX: 5, clientY: 32 + 10 })
    fireEvent.keyDown(input, { key: 'Delete' })
    await settle()
    expect(seen.at(-1)).toEqual([['DEMO_B', null]])
  })

  it('잠긴 칸(라인 그룹 「공정」)은 보일 글을 그리고 화면 값에는 원본을 둔다 — 줄 표지 · 끝 줄 없음, 고르기 칸은 선택지 판', async () => {
    const seen: Row[][] = []
    const columns: EditColumn[] = [
      { name: '공정', label: '공정', kind: 'text', readOnly: true, texts: ['DEMO A · 보유 공정 밖'] },
      { name: '공정그룹', label: '라인 그룹', kind: 'select', options: ['FRONT', 'PKG'] },
    ]
    const view = render(<Harness columns={columns} initial={[['DEMO_A', null]]} seen={seen} />)
    const root = view.container
    expect([...root.querySelectorAll('.cg-row [role="gridcell"]')].map((cell) => cell.textContent)).toEqual(['DEMO A · 보유 공정 밖', ''])
    expect(root.querySelector('.cg-marker')).toBeNull()
    const input = root.querySelector('textarea') as HTMLTextAreaElement
    fireEvent.keyDown(input, { key: 'ArrowRight' })
    fireEvent.keyDown(input, { key: 'Enter' })
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(seen.at(-1)).toEqual([['DEMO_A', 'PKG']])
  })

  it('표시순서 표(11차 반박 D2) — 수 칸은 지금 NumberColumn(min_value=1) 처럼 0 을 받지 않고, 필수 칸(정렬방식 · 활성여부)을 비운 새 줄은 저장 본문에서 빠진다(표에는 남음)', async () => {
    const seen: Row[][] = []
    const columns: EditColumn[] = [
      { name: '정렬우선순위', label: '정렬우선순위', kind: 'number', min: 1 },
      { name: '정렬방식', label: '정렬방식', kind: 'select', options: ['사용자지정', '오름차순', '내림차순'], required: true },
      { name: '활성여부', label: '활성여부', kind: 'select', options: ['Y', 'N'], required: true },
    ]
    const view = render(<Harness columns={columns} initial={[[1, '오름차순', 'Y']]} dynamic seen={seen} />)
    const root = view.container
    // 끝 줄을 눌러 새 줄을 더하고 정렬우선순위에 0 을 친다 — 칸에 남지 않는다(앞 값 빈칸).
    fireEvent.pointerDown(root.querySelector('.cg-append-cell') as HTMLElement, { button: 0 })
    const input = root.querySelector('textarea') as HTMLTextAreaElement
    fireEvent.input(input, { target: { value: '0' } })
    fireEvent.keyDown(input, { key: 'Enter' })
    await settle()
    expect(seen.at(-1)).toEqual([
      [1, '오름차순', 'Y'],
      [null, null, null],
    ])
    cleanup()
    // 1 은 받는다 — 그래도 필수 칸이 비어 저장 본문에는 받은 줄만.
    const again = render(<Harness columns={columns} initial={[[1, '오름차순', 'Y']]} dynamic seen={seen} />).container
    fireEvent.pointerDown(again.querySelector('.cg-append-cell') as HTMLElement, { button: 0 })
    const typed = again.querySelector('textarea') as HTMLTextAreaElement
    fireEvent.input(typed, { target: { value: '1' } })
    fireEvent.keyDown(typed, { key: 'Enter' })
    await settle()
    const shown = seen.at(-1) ?? []
    expect(shown[1]).toEqual([1, null, null])
    expect(sendableRows(columns, shown)).toEqual([[1, '오름차순', 'Y']])
    expect(sendableRows(columns, [...shown.slice(0, 1), [1, '사용자지정', 'N']])).toEqual([
      [1, '오름차순', 'Y'],
      [1, '사용자지정', 'N'],
    ])
  })
})
