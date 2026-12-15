// Purpose: 시험 — 설비 마스터 설비명 칸에 붙인 덩이의 없는 이름(views-18 paste-new-unit (가)): 마스터 어디에도 없는 이름은 새 줄 op(paste_new) · 맞는 이름은 그 줄에 펴고, 불러오지 않은 마스터 이름은 지금 거절 한 줄 그대로, 새 줄은 처음 차례면 설비명 자연 차례 자리.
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
    { name: 'Area Code', kind: 'text', scope: 'common', width: 'text', help: '공통' },
    { name: 'Model', kind: 'text', scope: 'common', width: 'text', help: '공통' },
  ],
  colSets: [['basic', '기본', '공정', [1, 2, 3]]],
  lockSets: {},
  lockReasons: {},
  rows: [],
  counts: { loaded: 3, total: 4, limit: 1000 },
  newRowsLocked: false,
  deleteLock: null,
  scenario: { name: '운영 일정', official: true },
}

// 불러온 줄 셋(DEMO-AVI-003 · 007 · 010) — 마스터에는 불러오지 않은 DEMO-AVI-012 도 있다(카드 「자세히」 열린 점의 예).
const ROWS: MasterRow[] = [
  { id: 's:DEMO-AVI-003', values: ['DEMO-AVI-003', 'AVI', 'Main', 'DEMO-MDL-50'] },
  { id: 's:DEMO-AVI-007', values: ['DEMO-AVI-007', 'AVI', 'Main', 'DEMO-MDL-50'] },
  { id: 's:DEMO-AVI-010', values: ['DEMO-AVI-010', 'AVI', 'Main', 'DEMO-MDL-50'] },
]
const MASTER = ['DEMO-AVI-003', 'DEMO-AVI-007', 'DEMO-AVI-010', 'DEMO-AVI-012']

type Op = Record<string, unknown>

function mount(rows: MasterRow[] = ROWS, masterNames: readonly string[] | null = MASTER) {
  const onOps = vi.fn<(ops: Op[]) => unknown>(() => undefined)
  const view = render(
    <MasterGrid
      grid={GRID}
      rows={rows}
      onOps={onOps}
      readOnly={false}
      openId={null}
      onOpen={vi.fn<(id: string) => void>()}
      onUnload={vi.fn<(ids: string[]) => void>()}
      onRefuse={vi.fn<(text: string) => void>()}
      masterNames={masterNames ?? undefined}
    />,
  )
  return { onOps, view }
}

function pasteOnName(name: string, text: string): boolean {
  const button = screen.getByRole('button', { name: `${name} 상세 열기` })
  fireEvent.click(button)
  return !fireEvent.paste(button, { clipboardData: { getData: () => text } })
}

const note = () => document.querySelector('[data-testid="equipment_grid_note"]')?.textContent ?? ''

describe('설비명 칸 붙여넣기 — 없는 이름은 새 줄(views-18)', () => {
  it('DEMO-AVI-007 · DEMO-AVI-099 두 줄을 붙이면 007 은 맞대 펴고 099 는 새 줄 op 하나(39칸 초안 — 붙인 칸은 설비명 열부터)', () => {
    const { onOps } = mount()
    expect(pasteOnName('DEMO-AVI-007', 'DEMO-AVI-007\tAVI\tSub\nDEMO-AVI-099\t\tMain\n')).toBe(true)
    expect(onOps).toHaveBeenCalledTimes(1)
    const ops = onOps.mock.calls[0]?.[0] ?? []
    // 새 줄 op 는 뒤에 — 한 답의 결과 글(끝 op)이 「새 호기 n대를 붙여 넣었습니다」.
    expect(ops.map((op) => op['op'])).toEqual(['paste', 'paste_new'])
    expect(ops[1]).toEqual({ op: 'paste_new', drafts: [['DEMO-AVI-099', '', 'Main', '']] })
    expect(ops[0]).toMatchObject({ op: 'paste', ids: ['s:DEMO-AVI-007'], cols: ['공정소분류', 'Area Code'], rows: [['AVI', 'Sub']] })
    // 거절 한 줄은 서지 않는다.
    expect(note()).not.toContain('찾지 못해')
  })

  it('내려받은 CSV 를 Excel 로 열어 복사한 글은 수식 막기 표지를 한 겹 벗겨 붙인다', () => {
    const { onOps } = mount()
    pasteOnName('DEMO-AVI-007', "DEMO-AVI-007\tAVI\tMain\t'-MDL 예비\n")
    expect(onOps.mock.calls[0]?.[0]?.[0]).toMatchObject({ op: 'paste', ids: ['s:DEMO-AVI-007'], rows: [['AVI', 'Main', '-MDL 예비']] })
  })

  it('붙인 이름이 모두 새 이름이면 새 줄 op 만', () => {
    const { onOps } = mount()
    pasteOnName('DEMO-AVI-003', 'DEMO-AVI-098\tAVI\tMain\nDEMO-AVI-099\tAVI\tSub\n')
    const ops = onOps.mock.calls[0]?.[0] ?? []
    expect(ops).toEqual([
      {
        op: 'paste_new',
        drafts: [
          ['DEMO-AVI-098', 'AVI', 'Main', ''],
          ['DEMO-AVI-099', 'AVI', 'Sub', ''],
        ],
      },
    ])
  })

  it('마스터에는 있으나 불러오지 않은 이름(DEMO-AVI-012)은 지금 거절 한 줄 그대로 — 보내지 않음(held_part)', () => {
    const { onOps } = mount()
    pasteOnName('DEMO-AVI-007', 'DEMO-AVI-007\tAVI\tSub\nDEMO-AVI-012\tAVI\tMain\n')
    expect(onOps).not.toHaveBeenCalled()
    expect(note()).toContain('붙인 설비명 1개를 표에서 찾지 못해 붙이지 않았습니다 — DEMO-AVI-012')
  })

  it('마스터 이름 목록이 없으면(재료 전) 지금처럼 없는 이름을 모두 거절', () => {
    const { onOps } = mount(ROWS, null)
    pasteOnName('DEMO-AVI-007', 'DEMO-AVI-007\tAVI\tSub\nDEMO-AVI-099\t\tMain\n')
    expect(onOps).not.toHaveBeenCalled()
    expect(note()).toContain('DEMO-AVI-099')
  })

  it('들어온 새 줄은 처음 차례면 설비명 자연 차례 자리(DEMO-AVI-099 가 DEMO-AVI-010 뒤) · 「새 호기」 알약', () => {
    const { view } = mount()
    view.rerender(
      <MasterGrid
        grid={GRID}
        rows={[{ id: 'n:1', values: ['DEMO-AVI-099', '', 'Main', ''], tag: 'new' } as MasterRow, ...ROWS]}
        onOps={vi.fn<(ops: Op[]) => unknown>()}
        readOnly={false}
        openId={null}
        onOpen={vi.fn<(id: string) => void>()}
        onUnload={vi.fn<(ids: string[]) => void>()}
        onRefuse={vi.fn<(text: string) => void>()}
        masterNames={[...MASTER, 'DEMO-AVI-099']}
      />,
    )
    const names = screen.getAllByRole('button', { name: /상세 열기/ }).map((button) => button.textContent ?? '')
    expect(names).toEqual(['DEMO-AVI-003', 'DEMO-AVI-007', 'DEMO-AVI-010', 'DEMO-AVI-099새 호기'])
    expect(document.querySelector('tr[data-row="n:1"]')?.getAttribute('data-tag')).toBe('new')
  })
})
