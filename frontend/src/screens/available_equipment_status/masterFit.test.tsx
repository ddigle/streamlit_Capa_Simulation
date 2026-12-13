// Purpose: 설비 마스터 표 상자 높이 — 숫자로 박은 min(70vh, 640px) 대신 창 바닥까지(공용 창 끝 셈 ui/fitHeight · 보드 답 D3-FIT 줄 2), 보이는 줄 수도 그 높이를 따르고, 넓은 창 오른쪽 칸 몸통은 틀 높이(왼쪽 열)를 따르는지(3a654ce66) 본다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MasterGrid, ROW_PX } from './MasterGrid.tsx'
import type { GridPayload, MasterRow } from './masterTypes.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const css = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/master.css`, 'utf8')

afterEach(() => {
  cleanup()
  window.localStorage.clear()
})

const GRID: GridPayload = {
  base: 'b#1',
  columns: [
    { name: '설비명', kind: 'name', scope: 'common', width: 'name', help: '공통' },
    { name: '공정소분류', kind: 'text', scope: 'common', width: 'text', help: '공통' },
  ],
  colSets: [['basic', '기본', '공정', [1]]],
  lockSets: {},
  lockReasons: {},
  rows: [],
  counts: { loaded: 80, total: 80, limit: 1000 },
  newRowsLocked: false,
  deleteLock: null,
  scenario: { name: '운영 일정', official: true },
}

const ROWS: MasterRow[] = Array.from({ length: 80 }, (_row, index) => ({ id: `s:DEMO-E-${index}`, values: [`DEMO-E-${index}`, 'DEMO 공정 A'] }))

function mount() {
  const noop = vi.fn<(value: unknown) => void>()
  return render(<MasterGrid grid={GRID} rows={ROWS} onOps={noop} readOnly={false} openId={null} onOpen={noop} onUnload={noop} onRefuse={noop} />)
}

describe('설비 마스터 표 상자 창 끝 맞춤', () => {
  it('표 상자 높이 상한은 창 바닥까지 맞춘 값이다(화면 칸 밖 시험 문서 — 창 높이 − 위 끝 − 24)', () => {
    const view = mount()
    const box = view.container.querySelector('.eqm-grid-scroll') as HTMLElement
    expect(box.style.maxHeight).toBe(`${Math.max(window.innerHeight - 24, 360)}px`)
  })

  it('그리는 줄은 맞춘 높이에 보이는 줄 + 앞뒤 여유다(640px 상자 몫에 묶이지 않음)', () => {
    const view = mount()
    const drawn = view.container.querySelectorAll('.eqm-grid-table tbody tr:not([aria-hidden])').length
    expect(drawn).toBe(Math.min(ROWS.length, Math.ceil(Math.max(window.innerHeight - 24, 640) / ROW_PX) + 8))
  })

  it('넓은 창 오른쪽 칸 몸통은 틀 높이(왼쪽 열)를 따라 그 안에서만 구른다 — 긴 몸통이 틀을 늘려 페이지가 따로 구르지 않게(3a654ce66)', () => {
    const wide = css.slice(css.indexOf('@media (min-width: 641px) {'))
    const at = wide.indexOf('  .eqm-side-body {')
    expect(at).toBeGreaterThanOrEqual(0)
    const body = wide.slice(at, wide.indexOf('}', at))
    expect(body).toContain('contain: size;')
    expect(body).toContain('max-height: none;')
    const rows = wide.slice(wide.indexOf('  .eqm-right {'), wide.indexOf('}', wide.indexOf('  .eqm-right {')))
    expect(rows).toContain('grid-template-rows: auto minmax(0, 1fr);')
  })
})
