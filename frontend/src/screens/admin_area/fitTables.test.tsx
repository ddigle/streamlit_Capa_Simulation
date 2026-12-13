// Purpose: 숫자로 박은 편집 표 상자 높이(Proc Rename 420 · 표시순서 460 · 라인 그룹 상한 350 · Preference 350)를 창 바닥까지 맞추는지 본다(보드 답 D3-FIT 줄 3 — 못박은 표는 맞춘 높이로 못박고, 상한 표는 맞춘 높이를 상한으로).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { RowEditor, type EditColumn, type Row } from './RowEditor.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const screens = here.slice(0, here.lastIndexOf('/admin_area/'))

afterEach(() => cleanup())

const COLUMNS: EditColumn[] = [
  { name: '공정', label: '공정', kind: 'text' },
  { name: '표시명', label: '표시명', kind: 'text' },
]
const rowsOf = (n: number): Row[] => Array.from({ length: n }, (_row, index) => [`DEMO-P${index}`, ''])

function heightOf(n: number, extra: { height?: number; fit?: boolean }): string {
  const view = render(<RowEditor name="demo_fit_editor" label="데모" columns={COLUMNS} rows={rowsOf(n)} onChange={() => undefined} dynamic {...extra} />)
  return (view.container.querySelector('.cg-scroll') as HTMLElement).style.height
}

// 화면 칸 밖(시험 문서)의 맞춘 높이 — 창 높이 − 위 끝(0) − 24.
const FIT = () => `${Math.max(window.innerHeight - 24, 360)}px`

describe('Admin · Preference 편집 표 창 끝 맞춤', () => {
  it('높이를 준 표(Proc Rename 420 · 표시순서 460)는 fit 이면 맞춘 높이로 못박는다', () => {
    expect(heightOf(3, { height: 420 })).toBe('420px')
    expect(heightOf(3, { height: 420, fit: true })).toBe(FIT())
  })

  it('높이를 주지 않은 표(라인 그룹)는 fit 이면 상한이 맞춘 높이 — 줄이 많으면 창 끝까지, 적으면 내용 높이', () => {
    expect(heightOf(60, {})).toBe('350px')
    expect(heightOf(60, { fit: true })).toBe(FIT())
    expect(heightOf(3, { fit: true })).toBe(heightOf(3, {}))
  })

  it('Proc Rename · 표시순서 · 라인 그룹 · Preference 표가 창 끝 맞춤을 켠다', () => {
    const tabs = fs.readFileSync(`${screens}/admin_area/tabs.tsx`, 'utf8')
    for (const name of ['admin_area_process_rename_editor', 'display_order_editor::', 'home_process_group_editor']) {
      const at = tabs.indexOf(name)
      expect(at).toBeGreaterThan(0)
      const call = tabs.slice(tabs.lastIndexOf('<RowEditor', at), tabs.indexOf('/>', at))
      expect(call).toMatch(/\n\s+fit\n/)
    }
    const preference = fs.readFileSync(`${screens}/available_equipment_status/Preference.tsx`, 'utf8')
    expect(preference).toMatch(/<EditGrid [^>]*label=\{parts\.text\} height=\{420\} fitHeight /)
  })
})
