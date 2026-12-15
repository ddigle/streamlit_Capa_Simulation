// Purpose: 시험 — st.dialog 꼴 팝업 닫기 × 가 지금 Streamlit 그림(10px 판 · 획 2 · 둥근 끝)이고, 제목 바로 아래 점선 자리는 지금 제목 → 자리 간격(32.2px)으로 2.2px 당기며, 안쪽 <dialog>(표 전체 화면 · 기간 판)를 닫아도 바깥 팝업은 닫히지 않는다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { TableBlock } from '../../api/types.ts'
import { DataTable } from '../DataTable.tsx'
import { Dialog } from '../kit/Dialog.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const ui = here.slice(0, here.lastIndexOf('/stlike/'))

afterEach(() => cleanup())

describe('st.dialog 꼴 닫기 · 제목 아래 자리', () => {
  it('닫기 × 는 아이콘 글꼴이 아니라 지금 번들 그림 — 10 × 10 · 경로 · 획 2 · 둥근 끝', () => {
    render(
      <Dialog look="stl" size="md" title="데모" open onClose={() => undefined}>
        <p>본문</p>
      </Dialog>,
    )
    const close = document.querySelector('.stl-dialog-close') as HTMLElement
    expect(close.querySelector('.capa-icon')).toBeNull()
    const path = close.querySelector('svg.stl-dialog-x path') as SVGPathElement
    expect(close.querySelector('svg')?.getAttribute('viewBox')).toBe('0 0 10 10')
    expect(path.getAttribute('d')).toBe('M9 1L5 5M1 9L5 5M5 5L1 1M5 5L9 9')
    expect(path.getAttribute('stroke-width')).toBe('2')
    expect(path.getAttribute('stroke-linecap')).toBe('round')
  })

  it('공용 Heading 바로 뒤 점선 자리는 위로 2.2px(제목 글자 → 자리 34.4 → 32.2)', () => {
    const css = fs.readFileSync(`${ui}/controls.css`, 'utf8')
    expect(css).toMatch(/\.st-heading \+ \.st-slot \{\s*margin-top: -2\.2px;\s*\}/)
  })

  it('안쪽 <dialog> 의 close · cancel 은 바깥 팝업을 닫지 않고(React 나무로 번진 것은 무시) 바깥 자신의 것만 닫는다', () => {
    const onClose = vi.fn<() => void>()
    const table = {
      columns: [{ name: 'id', label: '설비명' }],
      rows: [[{ value: 'DEMO-E-001', text: 'DEMO-E-001' }]],
      height: 'content',
    } as unknown as TableBlock
    render(
      <Dialog look="stl" size="md" title="데모" open onClose={onClose} name="demo_dialog">
        <DataTable screen="demo" name="inside" table={table} label="데모 표" />
        <dialog data-testid="inner-panel" />
      </Dialog>,
    )
    const outer = document.querySelector('[data-key=demo_dialog]') as HTMLDialogElement
    const tableDialog = outer.querySelector('dialog.capa-table-dialog') as HTMLDialogElement
    const panel = outer.querySelector('[data-testid=inner-panel]') as HTMLDialogElement
    expect(tableDialog).not.toBeNull()
    // 표 전체 화면 닫기 · Esc(cancel), 기간 판처럼 손으로 단 안쪽 판 닫기 — 브라우저 close · cancel 은 번지지 않는 사건이다.
    for (const inner of [tableDialog, panel]) {
      fireEvent(inner, new Event('close'))
      fireEvent(inner, new Event('cancel', { cancelable: true }))
    }
    // 안쪽 판(손 판)의 Esc 기본 동작은 바깥 팝업이 막지 않는다.
    const panelCancel = new Event('cancel', { cancelable: true })
    fireEvent(panel, panelCancel)
    expect(panelCancel.defaultPrevented).toBe(false)
    expect(onClose).not.toHaveBeenCalled()
    const own = new Event('cancel', { cancelable: true })
    fireEvent(outer, own)
    expect(own.defaultPrevented).toBe(true)
    expect(onClose).toHaveBeenCalledTimes(1)
    fireEvent(outer, new Event('close'))
    expect(onClose).toHaveBeenCalledTimes(2)
  })
})
