// Purpose: 시험 — HOME 「Capa LOB 현황」 제목 줄의 표 보기 단추 줄이 제목과 한 묶음(넓은 창 상자 없음 · 640 이하 첫 줄)이라 좁은 창에서 범례 · 요약 엑셀이 셋째 줄로 밀리지 않는지(views-11).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { HomeBoard } from './HomeBoard.tsx'
import type { BoardLayout, Sections, TableViewsBlock } from './types.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const folder = here.slice(0, here.lastIndexOf('/'))

const OPEN: TableViewsBlock = {
  options: [
    { value: 'value', label: '값' },
    { value: 'diff', label: '차이' },
    { value: 'pct', label: '% 차이' },
  ],
  lob: 'value',
  plan: 'value',
  locked: false,
  help: null,
  stopped: false,
}
const LAYOUT: BoardLayout = {
  label_width: 260,
  month_width: 100,
  title_band: 58,
  title_line: 24,
  scrollbar: 10,
  panel_gap: 16,
  section_gap: 24,
  title_sheet_gap: 10,
  scroll_threshold: 12,
}
const SECTIONS: Sections = { lob: 'Capa LOB 현황', plan_detail: '계획 세부수량', key_process: '주요공정 확보율', bottleneck: '상세 B/N 공정', bottleneck_mark: null }

afterEach(() => cleanup())

function board(withViews: boolean) {
  return render(
    <HomeBoard
      layout={LAYOUT}
      sections={SECTIONS}
      monthLabels={['26.01', '26.02']}
      leadingPast={0}
      figures={{}}
      toggles={{}}
      sheet={<button type="button" data-key="home_summary_make">요약 엑셀 만들기</button>}
      views={withViews ? { block: OPEN, lob: 'value', plan: 'value', onChange: () => undefined } : undefined}
    />,
  )
}

/** CSS 덩이 하나의 몸(같은 선택자 첫 덩이). */
function ruleBody(css: string, selector: string): string {
  const at = css.indexOf(`${selector} {`)
  return at < 0 ? '' : css.slice(at + selector.length + 2, css.indexOf('}', at))
}

describe('제목 + 표 보기 단추 줄 묶음(views-11)', () => {
  it('단추 줄은 제목 바로 뒤 묶음 안 — 범례 · 요약 엑셀은 묶음 밖 제목 줄 칸 그대로', () => {
    const view = board(true)
    const row = view.container.querySelector('[data-key=lob_title_row]') as HTMLElement
    const head = row.querySelector(':scope > .capa-home-title-head') as HTMLElement
    expect(head).not.toBeNull()
    expect([...head.children].map((child) => child.tagName === 'H2' || child.getAttribute('data-key'))).toEqual([true, 'home_lob_view'])
    expect(row.querySelector(':scope > [data-key=home_summary_make]')).not.toBeNull()
    expect(row.querySelector(':scope > .capa-status-legend')).not.toBeNull()
  })

  it('단추 줄이 없으면 묶음 상자도 없다(제목 줄 차례 그대로)', () => {
    const view = board(false)
    const row = view.container.querySelector('[data-key=lob_title_row]') as HTMLElement
    expect(row.querySelector('.capa-home-title-head')).toBeNull()
    expect(row.querySelector(':scope > h2')).not.toBeNull()
  })

  it('넓은 창은 묶음 상자 없이(display: contents) · 640 이하는 묶음이 한 줄을 다 차지하는 flex 줄', () => {
    const css = fs.readFileSync(`${folder}/home.css`, 'utf8')
    expect(ruleBody(css, '.capa-home-title-head')).toMatch(/display:\s*contents/)
    const narrow = css.slice(css.indexOf('@media (max-width: 640px)'))
    const body = ruleBody(narrow, '.capa-home-title-row:not([data-band]) .capa-home-title-head')
    expect(body).toMatch(/display:\s*flex/)
    expect(body).toMatch(/flex:\s*1 0 100%/)
    expect(ruleBody(narrow, '.capa-home-title-row:not([data-band]) .capa-home-title-head .capa-home-title')).toMatch(/flex:\s*0 1 auto/)
  })
})
