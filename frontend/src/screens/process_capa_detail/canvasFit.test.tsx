// Purpose: 공정 Capa 상세 판(라벨 칸 + 월 칸)이 일하는 면으로 창 바닥까지 맞춰 판 안에서 세로로 구르고, 손수 가로 막대가 판 위에 붙고, 곁 산출 근거가 판 높이를 따르며, 인쇄는 판을 창 끝 높이로 자르지 않는지 본다(보드 답 D3-BULK 줄 2).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { Frame } from './api.ts'
import { Canvas } from './Canvas.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const dir = here.slice(0, here.lastIndexOf('/'))

afterEach(() => cleanup())

const FRAME: Frame = {
  months: [202701, 202702, 202703],
  height: 1200,
  header_height: 44,
  column_px: 100,
  label_px: 260,
  narrow_label_px: 150,
  visible_months: 6,
  scrollbar_px: 10,
  outer_px: 2,
  border_px: 2,
  underline_px: 3,
  colors: { accent: 'var(--capa-accent)', strong: 'var(--capa-border-strong)' },
  hidden_units: 0,
  hidden_arrow_units: 0,
}

function rule(css: string, selector: string): string {
  const at = css.indexOf(`${selector} {`)
  expect(at).toBeGreaterThanOrEqual(0)
  return css.slice(at, css.indexOf('}', at))
}

describe('공정 Capa 상세 판 창 끝', () => {
  it('판 높이 상한은 창 바닥까지 맞춘 값이다(화면 칸 밖 시험 문서 — 창 높이 − 위 끝 − 24)', () => {
    const view = render(<Canvas labels={null} months={null} frame={FRAME} month={null} anchor="a" anchorPx={0} onMonth={() => undefined} pressedMonth={() => null} />)
    const board = view.container.querySelector('[data-key=process_detail_canvas_frame]') as HTMLElement
    expect(board.style.maxHeight).toBe(`${Math.max(window.innerHeight - 24, 360)}px`)
  })

  it('판은 안에서 세로로 구르고 손수 가로 막대는 판 위에 붙는다 · 넓은 창 산출 근거 몸통은 판 높이를 따른다', () => {
    const css = fs.readFileSync(`${dir}/process_capa_detail.css`, 'utf8')
    expect(rule(css, '.pcd-canvas')).toContain('overflow-y: auto;')
    const bar = rule(css, '.pcd-canvas-months > .capa-hscroll')
    expect(bar).toContain('position: sticky;')
    expect(bar).toContain('top: 0;')
    const wide = css.slice(css.indexOf('@media (min-width: 641px) {'))
    expect(rule(wide, '  .pcd-screen .capa-side-body')).toContain('contain: size;')
  })

  it('인쇄는 판을 창 끝 높이로 자르지 않는다(380649ac3)', () => {
    const css = fs.readFileSync(`${dir}/process_capa_detail.css`, 'utf8')
    const print = css.slice(css.indexOf('@media print {'))
    const block = print.slice(0, print.indexOf('}') + 1)
    expect(block).toContain('.pcd-canvas {')
    expect(block).toContain('max-height: none !important;')
  })
})
