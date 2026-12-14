// Purpose: 시험 — 공정 Capa 상세 판 안을 세로로 굴리면 붙는 달 머리 줄(보드 답 MA-FIT 줄 8 가): 서버 글(frame head — 라벨 칸 「구분 · 공정」 · 달 글)로 다시 세워 읽기 도구에는 숨기고, 달 칸은 월 칸 가로 자리를 따르며, 부족 달 띠 · 지금 보는 달 표지를 그림 머리와 같은 자리에 두고, 달 칸 누름은 그 달을 고르며, 판이 맨 위일 때는 숨는다 · 옛 응답은 그림 머리만.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { Frame } from './api.ts'
import { Canvas } from './Canvas.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const css = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/process_capa_detail.css`, 'utf8')

afterEach(() => cleanup())

const FRAME: Frame = {
  months: [202701, 202702, 202703],
  height: 1200,
  header_height: 36,
  head: { label: '구분 · DEMO 공정', months: ['27.01', '27.02', '27.03'], label_font: 13, font: 14, inset: 10, shortage: [1], strip_px: 4 },
  column_px: 100,
  label_px: 260,
  narrow_label_px: 150,
  visible_months: 6,
  scrollbar_px: 10,
  outer_px: 3.6,
  border_px: 2,
  underline_px: 1.5,
  colors: { accent: 'var(--capa-accent)', strong: 'var(--capa-border-strong)', shortage: 'var(--capa-status-shortage)' },
  hidden_units: 0,
  hidden_arrow_units: 0,
}

function draw(frame: Frame, month: number | null = 202703, onMonth: (month: number | null) => void = () => undefined) {
  return render(<Canvas labels={null} months={null} frame={frame} month={month} anchor="a" anchorPx={0} onMonth={onMonth} pressedMonth={() => null} />)
}

function rule(selector: string, text = css): string {
  const at = text.indexOf(`${selector} {`)
  expect(at).toBeGreaterThanOrEqual(0)
  return text.slice(at, text.indexOf('}', at))
}

describe('공정 Capa 상세 판 안 달 머리 줄', () => {
  it('라벨 칸 · 달 글을 서버 글 · 글 크기 · 들임으로 막대 밑에 다시 세우고 읽기 도구에는 숨긴다 — 부족 달은 머리 아래끝 띠, 지금 보는 달은 표지', () => {
    const view = draw(FRAME)
    const head = view.container.querySelector('[data-key=process_detail_stuck_head]') as HTMLElement
    expect(head.getAttribute('aria-hidden')).toBe('true')
    expect([head.style.height, head.style.marginTop, head.style.top]).toEqual(['36px', '10px', '10px'])
    const label = head.querySelector('.pcd-stuck-label') as HTMLElement
    expect([label.textContent, label.style.fontSize, label.style.paddingLeft]).toEqual(['구분 · DEMO 공정', '13px', '10px'])
    const cells = [...head.querySelectorAll('.pcd-stuck-cell')] as HTMLElement[]
    expect(cells.map((cell) => cell.textContent)).toEqual(['27.01', '27.02', '27.03'])
    expect(cells.map((cell) => [cell.style.width, cell.style.fontSize])).toEqual([
      ['100px', '14px'],
      ['100px', '14px'],
      ['100px', '14px'],
    ])
    expect(cells.map((cell) => cell.hasAttribute('data-shortage'))).toEqual([false, true, false])
    const strip = cells[1]?.querySelector('.pcd-stuck-shortage') as HTMLElement
    expect([strip.style.height, strip.style.background]).toEqual(['4px', 'var(--capa-status-shortage)'])
    expect(cells.map((cell) => cell.querySelector('.pcd-stuck-selected') !== null)).toEqual([false, false, true])
  })

  it('달 칸은 월 칸 가로 자리를 따른다', () => {
    const view = draw(FRAME)
    const scroll = view.container.querySelector('[data-key=process_detail_canvas_scroll]') as HTMLElement
    scroll.scrollLeft = 130
    fireEvent.scroll(scroll)
    expect((view.container.querySelector('.pcd-stuck-strip') as HTMLElement).style.transform).toBe('translateX(-130px)')
  })

  it('붙은 달 칸을 누르면 그림 머리 달 칸 누름과 같이 그 달을 고른다(판을 굴린 깊이와 상관없이)', () => {
    const picked: (number | null)[] = []
    const view = draw(FRAME, 202703, (month) => picked.push(month))
    const cells = [...view.container.querySelectorAll('[data-key=process_detail_stuck_head] .pcd-stuck-cell')] as HTMLElement[]
    fireEvent.click(cells[0] as HTMLElement)
    fireEvent.click(cells[1] as HTMLElement)
    expect(picked).toEqual([202701, 202702])
    expect(rule('.pcd-stuck-cell')).toContain('cursor: pointer;')
  })

  it('옛 응답(머리 글 없음)은 다시 세운 줄 없이 그림 머리만 · 고른 달이 없으면 표지 없음', () => {
    const { head: _head, ...old } = FRAME
    expect(draw(old).container.querySelector('[data-key=process_detail_stuck_head]')).toBeNull()
    cleanup()
    expect(draw(FRAME, null).container.querySelector('.pcd-stuck-selected')).toBeNull()
  })

  it('판의 두 칸 · 머리 줄은 같은 첫 줄에 서고, 머리 줄은 판이 맨 위일 때 숨는다 — 판 굴림 연동을 아는 브라우저에서만 굴린 동안 보인다', () => {
    expect(rule('.pcd-canvas-labels,\n.pcd-canvas-months,\n.pcd-stuck')).toContain('grid-row: 1;')
    const head = rule('*/\n.pcd-stuck')
    expect(head).toContain('grid-column: 1 / -1;')
    expect(head).toContain('position: sticky;')
    expect(head).toContain('visibility: hidden;')
    expect(head).not.toContain('pointer-events: none;')
    const supported = css.slice(css.indexOf('@supports (animation-timeline: scroll())'))
    expect(supported).toContain('scroll-timeline: --pcd-canvas block;')
    expect(supported).toContain('animation-timeline: --pcd-canvas;')
    expect(supported).toContain('animation-range: 0px 1px;')
    expect(css.slice(0, css.indexOf('@supports (animation-timeline: scroll())'))).not.toContain('animation: pcd-stuck')
  })
})
