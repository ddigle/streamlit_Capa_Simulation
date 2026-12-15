// Purpose: 시험 — HOME 판을 내렸을 때 붙는 띠(보드 답 D3-FIT 줄 1 · D3-BULK 줄 1): 가로 손잡이 · 다시 세운 달 머리 줄(서버 layout.head 글 · 읽기 도구에는 숨김 · 월 칸 가로 자리를 따름) · 구획 제목 띠가 붙고(띠는 스크롤 연동을 아는 브라우저에서만 달 머리 줄 몫을 비움), 「Capa LOB 현황」 제목 줄은 붙지 않는다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { HomeBoard } from './HomeBoard.tsx'
import type { BoardLayout } from './types.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const css = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/home.css`, 'utf8')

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
  head: { label: '구분', height: 45, font: 21 },
}
const SECTIONS = { lob: 'Capa LOB 현황', plan_detail: '계획 세부수량', key_process: '주요공정', bottleneck: '상세 B/N 공정', bottleneck_mark: null }
const MONTHS = ['26.11', '26.12', '26년', '27.01']

function rule(selector: string): string {
  const at = css.indexOf(`${selector} {`)
  expect(at).toBeGreaterThanOrEqual(0)
  return css.slice(at, css.indexOf('}', at))
}

afterEach(() => cleanup())

describe('HOME 판 붙는 띠', () => {
  it('달 머리 줄을 서버 글 · 높이 · 글 크기로 다시 세우고 읽기 도구에는 숨기며, 월 칸 가로 자리를 따른다', () => {
    const view = render(<HomeBoard layout={LAYOUT} sections={SECTIONS} monthLabels={MONTHS} leadingPast={0} figures={{}} toggles={{}} sheet={null} />)
    const head = view.container.querySelector('[data-key=home_lob_stuck_head]') as HTMLElement
    expect(head.getAttribute('aria-hidden')).toBe('true')
    expect([...head.querySelectorAll('.capa-home-head-label, .capa-home-head-cell')].map((cell) => cell.textContent)).toEqual(['구분', ...MONTHS])
    const label = head.querySelector('.capa-home-head-label') as HTMLElement
    expect([label.style.height, label.style.fontSize]).toEqual(['45px', '21px'])
    const scroll = view.container.querySelector('[data-key=production_lob_month_scroll]') as HTMLElement
    scroll.scrollLeft = 130
    fireEvent.scroll(scroll)
    expect((head.querySelector('.capa-home-head-strip') as HTMLElement).style.transform).toBe('translateX(-130px)')
  })

  it('옛 응답(머리 값 없음)은 다시 세운 머리 줄 없이 그림 머리만', () => {
    const { head: _head, ...old } = LAYOUT
    const view = render(<HomeBoard layout={old} sections={SECTIONS} monthLabels={MONTHS} leadingPast={0} figures={{}} toggles={{}} sheet={null} />)
    expect(view.container.querySelector('[data-key=home_lob_stuck_head]')).toBeNull()
  })

  it('손잡이 · 달 머리 줄 · 구획 제목 띠가 차례로 탭 줄 밑에 붙고, 제목 줄은 붙지 않는다 — 판은 가로만 잘라 붙박음이 화면 칸에 닿는다', () => {
    expect(rule('.capa-home-board')).toContain('overflow-x: clip;')
    const bar = css.slice(css.lastIndexOf('.capa-home-scrollbar {'))
    expect(bar.slice(0, bar.indexOf('}'))).toContain('top: -1rem;')
    const head = rule('.capa-home-head')
    expect(head).toContain('position: sticky;')
    expect(head).toContain('top: calc(var(--home-scrollbar, 10px) - 1rem);')
    expect(head).toContain('visibility: hidden;')
    // 띠 — 기본(스크롤 연동을 모르는 브라우저 — 다시 세운 머리 줄이 늘 숨음)은 손잡이 바로 밑, 아는 브라우저만 머리 줄 몫을 더 비운다.
    const band = rule('.capa-home-label-part > .capa-home-title-row[data-band]')
    expect(band).toContain('top: calc(var(--home-scrollbar, 10px) - 1rem);')
    const supportedBand = css.slice(css.indexOf('@supports (animation-timeline: view())'))
    const at = supportedBand.indexOf('.capa-home-label-part > .capa-home-title-row[data-band] {')
    expect(at).toBeGreaterThanOrEqual(0)
    expect(supportedBand.slice(at, supportedBand.indexOf('}', at))).toContain('top: calc(var(--home-scrollbar, 10px) + var(--home-head, 0px) - 1rem);')
    // 붙은 띠 · 머리 줄은 누름을 받는다(밑에 지나가는 그림 칸을 누르지 않게) — 띠 오른쪽은 그림자가 아니라 덮개.
    expect(rule('.capa-home-label-part > .capa-home-title-row[data-band]::after')).toContain('left: 100%;')
    expect(head).not.toContain('pointer-events: none;')
    expect(css).not.toMatch(/\.capa-home-title-row:not\(\[data-band\]\)[^{]*\{[^}]*position: sticky/)
    const supported = css.slice(css.indexOf('@supports (animation-timeline: view())'))
    expect(supported).toContain('animation-timeline: --capa-home-board;')
  })

  it('앞 구획 띠는 제 구획 칸 끝에서 밀려 올라간다 — 구획마다 띠 + 그림을 한 칸에 두고, 밀리는 띠의 글은 잘리기 전에 사라진다', () => {
    const view = render(<HomeBoard layout={LAYOUT} sections={SECTIONS} monthLabels={MONTHS} leadingPast={0} figures={{}} toggles={{}} sheet={null} />)
    const parts = [...view.container.querySelectorAll<HTMLElement>('.capa-home-labels > .capa-home-label-part')]
    expect(parts.map((part) => (part.firstElementChild as HTMLElement).dataset.key)).toEqual(['plan_detail_title_row', 'key_process_title_row', 'bottleneck_title_row'])
    expect(parts.every((part) => part.children.length > 1)).toBe(true)
    const supported = css.slice(css.indexOf('@supports (animation-timeline: view())'))
    expect(supported).toContain('view-timeline: --capa-home-part block;')
    expect(supported).toContain('animation-timeline: --capa-home-part;')
    // 밀려 사라진 띠의 보기 단추는 빈 자리에서 눌리지 않는다.
    expect(css.slice(css.indexOf('@keyframes capa-home-band-out {')).split('\n}')[0]).toContain('visibility: hidden;')
    expect(supported).toContain('--home-band-end: calc(var(--home-scrollbar, 10px) + var(--home-head, 0px) + var(--home-title-band, 58px));')
  })

  it('달 넘기기 단추는 손잡이 줄이 붙을 때 줄 위로 삐져나온 몫만큼 내려 화면 칸 위끝에 잘리지 않는다', () => {
    const overlay = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/overlay.css`, 'utf8')
    const supported = overlay.slice(overlay.indexOf('@supports (animation-timeline: view())'))
    expect(supported).toContain('--home-step-over: calc((18px - var(--home-scrollbar, 10px)) / 2);')
    expect(supported).toContain('animation-range: exit-crossing calc(-1 * var(--home-step-over)) exit-crossing 0px;')
    expect(supported).toContain('translate: 0 var(--home-step-over);')
    expect(overlay).toMatch(/\.capa-home-month-step-key \{[^}]*height: 18px;/)
  })
})
