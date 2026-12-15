// Purpose: 시험 — 설비 마스터 표에 바로 붙인 글의 Excel 지킴 벗기기: 값 칸부터 편 여러 칸(onPaste)과 열린 칸 편집 입력의 한 칸(pasteWholeCell — 글 전체를 갈아 끼울 때만).
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MasterGrid } from './MasterGrid.tsx'
import type { GridPayload, MasterRow } from './masterTypes.ts'

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

const GRID: GridPayload = {
  base: 'b#1',
  columns: [
    { name: '설비명', kind: 'name', scope: 'common', width: 'name', help: '공통' },
    { name: '공정소분류', kind: 'text', scope: 'common', width: 'text', help: '공통' },
    { name: '담당자', kind: 'text', scope: 'common', width: 'text', help: '공통' },
  ],
  colSets: [['basic', '기본', '공정', [1, 2]]],
  lockSets: {},
  lockReasons: {},
  rows: [],
  counts: { loaded: 2, total: 2, limit: 1000 },
  newRowsLocked: false,
  deleteLock: null,
  scenario: { name: '운영 일정', official: true },
}
const ROWS: MasterRow[] = [
  { id: 's:DEMO-AVI-003', values: ['DEMO-AVI-003', 'AVI', ''] },
  { id: 's:DEMO-AVI-007', values: ['DEMO-AVI-007', 'AVI', 'DEMO 담당'] },
]

type Op = Record<string, unknown>

/** 담당자 칸을 눌러 편집 입력을 연 표 — `row` 는 보이는 줄 차례. */
function openManager(row: number) {
  const onOps = vi.fn<(ops: Op[]) => unknown>(() => undefined)
  const view = render(
    <MasterGrid
      grid={GRID}
      rows={ROWS}
      onOps={onOps}
      readOnly={false}
      openId={null}
      onOpen={vi.fn<(id: string) => void>()}
      onUnload={vi.fn<(ids: string[]) => void>()}
      onRefuse={vi.fn<(text: string) => void>()}
    />,
  )
  const cell = view.container.querySelectorAll('tbody tr[data-row]')[row]?.querySelectorAll('td')[3] as HTMLElement
  fireEvent.mouseDown(cell)
  fireEvent.click(cell)
  return { onOps, body: view.container.querySelector('tbody') as HTMLElement, input: screen.getByRole('textbox', { name: '담당자' }) as HTMLInputElement }
}

/** 붙인 뒤 표가 사건을 가져갔는가(거짓이면 브라우저 기본 붙여넣기). */
const paste = (target: HTMLElement, text: string) => !fireEvent.paste(target, { clipboardData: { getData: () => text } })

describe('설비 마스터 칸 붙여넣기 — 내려받은 CSV 를 Excel 로 열어 복사한 글', () => {
  it('값 칸부터 여러 줄을 붙이면 칸마다 한 겹 벗겨 보낸다', () => {
    const { onOps, body, input } = openManager(0)
    fireEvent.keyDown(input, { key: 'Escape' })
    expect(paste(body, "''=x\n'-DEMO\n")).toBe(true)
    expect(onOps.mock.calls.map(([ops]) => ops)).toEqual([[{ op: 'paste', ids: ['s:DEMO-AVI-003', 's:DEMO-AVI-007'], cols: ['담당자'], rows: [["'=x"], ['-DEMO']] }]])
  })

  it('빈 칸의 편집 입력에 한 칸을 붙이면 한 겹 벗긴 글이 들어가 그 글로 보낸다', () => {
    const { onOps, input } = openManager(0)
    expect(paste(input, "'-DEMO 편집칸\r\n")).toBe(true)
    expect(input.value).toBe('-DEMO 편집칸')
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(onOps.mock.calls.map(([ops]) => ops)).toEqual([[{ op: 'cell', id: 's:DEMO-AVI-003', col: '담당자', text: '-DEMO 편집칸' }]])
  })

  it('글이 있는 칸은 모두 고른 채 붙일 때만 벗긴다 — 글 가운데 끼우기와 벗길 것 없는 글은 브라우저 기본 그대로', () => {
    const { input } = openManager(1)
    input.setSelectionRange(input.value.length, input.value.length)
    expect(paste(input, "'-DEMO")).toBe(false)
    input.select()
    expect(paste(input, 'DEMO 보통')).toBe(false)
    expect(paste(input, "'-DEMO\tAVI")).toBe(false)
    expect(input.value).toBe('DEMO 담당')
    expect(paste(input, "'-DEMO")).toBe(true)
    expect(input.value).toBe('-DEMO')
  })
})
