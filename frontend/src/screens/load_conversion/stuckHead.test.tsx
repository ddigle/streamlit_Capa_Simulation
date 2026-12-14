// Purpose: 시험 — 생산 계획 환산 표를 내렸을 때 붙는 자리(보드 답 MA-FIT 줄 7 가): 두 칸 손잡이는 붙박이 줄, 머리 줄은 서버 글(table.layout head)로 칸마다 다시 세워 읽기 도구에는 숨기고 글은 서버 기준선(그림 머리 글자와 같은 셈)에 놓으며 그 칸 가로 자리를 따르며, 표가 제자리일 때는 숨는다(스크롤 연동을 아는 브라우저에서만 보임) · 옛 응답은 그림 머리만.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SplitTable, type Layout } from './ConversionTab.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const css = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/load_conversion.css`, 'utf8')

const LAYOUT: Layout = {
  widths: [120, 160, 80],
  floor_px: 300,
  month_count: 4,
  head: { labels: ['양산', '제품', 'Stack'], months: ['26.11', '26.12', '27.01', '27.02'], strong: [2], height: 30, font: 14 },
}

function rule(selector: string, text = css): string {
  const at = text.indexOf(`${selector} {`)
  expect(at).toBeGreaterThanOrEqual(0)
  return text.slice(at, text.indexOf('}', at))
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('생산 계획 환산 표 붙는 머리 줄', () => {
  it('분류 · 달 머리 글을 서버 글 · 높이 · 글 크기로 칸마다 다시 세우고 읽기 도구에는 숨긴다 — 분류 칸은 칸 폭 비율 · 바닥 폭, 달 칸은 100px · 분기 앞 굵은 선', () => {
    const view = render(<SplitTable labels={null} months={null} layout={LAYOUT} name="환산" />)
    const labels = view.container.querySelector('[data-key=conversion_volume_stuck_head_labels]') as HTMLElement
    const months = view.container.querySelector('[data-key=conversion_volume_stuck_head_months]') as HTMLElement
    for (const head of [labels, months]) {
      expect(head.getAttribute('aria-hidden')).toBe('true')
      expect([head.style.height, head.style.fontSize]).toEqual(['30px', '14px'])
    }
    expect([...labels.querySelectorAll('.capa-split-head-cell')].map((cell) => cell.textContent)).toEqual(['양산', '제품', 'Stack'])
    const labelStrip = labels.querySelector('.capa-split-head-strip') as HTMLElement
    expect([labelStrip.style.gridTemplateColumns, labelStrip.style.minWidth]).toEqual(['120fr 160fr 80fr', '300px'])
    const cells = [...months.querySelectorAll('.capa-split-head-cell')]
    expect(cells.map((cell) => cell.textContent)).toEqual(['26.11', '26.12', '27.01', '27.02'])
    expect(cells.map((cell) => cell.hasAttribute('data-strong'))).toEqual([false, false, true, false])
    const monthStrip = months.querySelector('.capa-split-head-strip') as HTMLElement
    expect([monthStrip.style.gridTemplateColumns, monthStrip.style.width]).toEqual(['repeat(4, 100px)', '400px'])
  })

  it('서버가 글 기준선을 주면 글을 그 기준선(표 위끝에서 px — 그림 머리 글자와 같은 셈)에 놓는다 · 없으면 칸 가운데 글', () => {
    const view = render(<SplitTable labels={null} months={null} layout={{ ...LAYOUT, head: { ...LAYOUT.head!, baseline: 23.12 } }} name="환산" />)
    const months = view.container.querySelector('[data-key=conversion_volume_stuck_head_months]') as HTMLElement
    const texts = [...months.querySelectorAll('.capa-split-head-cell > svg.capa-split-head-text > text')]
    expect(texts.map((text) => [text.textContent, text.getAttribute('y'), text.getAttribute('x'), text.getAttribute('text-anchor')])).toEqual([
      ['26.11', '23.12', '50%', 'middle'],
      ['26.12', '23.12', '50%', 'middle'],
      ['27.01', '23.12', '50%', 'middle'],
      ['27.02', '23.12', '50%', 'middle'],
    ])
    expect(months.querySelector('svg.capa-split-head-text')?.getAttribute('height')).toBe('30')
    const label = view.container.querySelector('[data-key=conversion_volume_stuck_head_labels] .capa-split-head-cell text') as SVGTextElement
    expect([label.textContent, label.getAttribute('y')]).toEqual(['양산', '23.12'])
    // 그림은 머리 줄 위끝(위 테두리 바깥)부터 잡는다 — 표 위끝에서 잰 기준선이 그대로 맞게.
    const svg = rule('.capa-split-head-text')
    expect(svg).toContain('position: absolute;')
    expect(svg).toContain('top: calc(-1 * var(--capa-split-head-inset, var(--capa-outer-border-width)));')
    // 그린 위 테두리 굵기(칸 위끝 − 머리 줄 위끝)를 재어 적는다 — 크기가 0 인(숨은 탭) 줄은 적지 않고 보일 때 잰다.
    expect(months.style.getPropertyValue('--capa-split-head-inset')).toBe('')
    expect(rule('.capa-split-head-text text')).toContain('fill: currentColor;')
    cleanup()
    const plain = render(<SplitTable labels={null} months={null} layout={LAYOUT} name="환산" />)
    expect(plain.container.querySelector('.capa-split-head-text')).toBeNull()
  })

  it('보이는 머리 줄은 그린 위 테두리 굵기(칸 위끝 − 머리 줄 위끝)를 재어 적는다', () => {
    const rect = (top: number, height: number) => ({ top, bottom: top + height, left: 0, right: 100, width: 100, height, x: 0, y: top, toJSON: () => ({}) })
    vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      if (this.classList.contains('capa-split-head')) return rect(200, 30)
      if (this.classList.contains('capa-split-head-strip')) return rect(201, 28)
      return rect(0, 0)
    })
    const view = render(<SplitTable labels={null} months={null} layout={{ ...LAYOUT, head: { ...LAYOUT.head!, baseline: 23.12 } }} name="환산" />)
    const months = view.container.querySelector('[data-key=conversion_volume_stuck_head_months]') as HTMLElement
    expect(months.style.getPropertyValue('--capa-split-head-inset')).toBe('1px')
  })

  it('다시 세운 머리 줄은 그 칸 가로 자리를 따른다(분류 칸 · 달 칸 따로)', () => {
    const view = render(<SplitTable labels={null} months={null} layout={LAYOUT} name="환산" />)
    const monthBox = view.container.querySelector('[data-key=conversion_volume_table_month_scroll]') as HTMLElement
    monthBox.scrollLeft = 130
    fireEvent.scroll(monthBox)
    const labelBox = view.container.querySelector('[data-key=conversion_volume_table_label_scroll]') as HTMLElement
    labelBox.scrollLeft = 40
    fireEvent.scroll(labelBox)
    const strip = (side: string) => view.container.querySelector(`[data-key=conversion_volume_stuck_head_${side}] .capa-split-head-strip`) as HTMLElement
    expect(strip('months').style.transform).toBe('translateX(-130px)')
    expect(strip('labels').style.transform).toBe('translateX(-40px)')
  })

  it('옛 응답(머리 글 없음)은 다시 세운 머리 줄 없이 그림 머리만 — 손잡이는 둘 다 붙박이 줄', () => {
    const { head: _head, ...old } = LAYOUT
    const view = render(<SplitTable labels={null} months={null} layout={old} name="환산" />)
    expect(view.container.querySelector('.capa-split-head')).toBeNull()
    // 두 칸이 가로로 넘친다(happy-dom 은 배치를 하지 않는다 — 폭을 손으로 단다).
    for (const box of view.container.querySelectorAll<HTMLElement>('.capa-hscroll-target')) {
      Object.defineProperty(box, 'clientWidth', { configurable: true, get: () => 300 })
      Object.defineProperty(box, 'scrollWidth', { configurable: true, get: () => 900 })
    }
    const bars = [...view.container.querySelectorAll<HTMLElement>('.capa-hscroll')]
    expect(bars).toHaveLength(2)
    for (const bar of bars) {
      expect(bar.classList.contains('capa-pagehead-bar')).toBe(true)
      // 붙은 손잡이 위 세로 휠은 막지 않는다(페이지로 넘김 — 휠 갇힘 막음).
      const event = new WheelEvent('wheel', { bubbles: true, cancelable: true, deltaY: 120 })
      ;(bar.querySelector('.capa-hscroll-track') as HTMLElement).dispatchEvent(event)
      expect(event.defaultPrevented).toBe(false)
    }
  })

  it('머리 줄은 그림과 같은 칸(둘째 줄)에 겹쳐 손잡이 밑에 붙고, 제자리일 때는 숨는다 — 스크롤 연동을 아는 브라우저에서만 표가 위끝을 지나는 동안 보인다', () => {
    const head = rule('.capa-split-head')
    expect(head).toContain('position: sticky;')
    expect(head).toContain('top: calc(var(--capa-split-scrollbar, 10px) - 1rem);')
    expect(head).toContain('visibility: hidden;')
    expect(head).not.toContain('pointer-events: none;')
    const placed = rule('.capa-split-labels > .capa-split-head,\n.capa-split-months > .capa-split-head,\n.capa-split-lscroll,\n.capa-split-mscroll')
    expect(placed).toContain('grid-row: 2;')
    expect(placed).toContain('grid-column: 1;')
    const supported = css.slice(css.indexOf('@supports (animation-timeline: view())'))
    expect(supported).toContain('view-timeline: --capa-split block;')
    expect(supported).toContain('animation-timeline: --capa-split;')
    expect(supported).toContain('animation-range: exit-crossing 0px exit-crossing 1px;')
    const before = css.slice(0, css.indexOf('@supports (animation-timeline: view())'))
    expect(before).not.toContain('animation: capa-split-head')
    const print = css.slice(css.lastIndexOf('@media print {'))
    expect(rule('  .capa-split-head', print)).toContain('display: none;')
  })
})
