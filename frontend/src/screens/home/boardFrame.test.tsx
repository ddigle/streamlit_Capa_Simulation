// Purpose: 시험 — HOME 구획 제목 띠: 라벨 칸 200 에서 제목 · 단추 · 표지가 말줄임 없이 제 폭으로 서고 띠 자식이 붙는 띠 덮개 위에 그려지는지(home-frame 나), 띠 · 짝 빈 칸이 40px 이고 글줄이 위 10 · 아래 6 사이에 서는지(home-frame 라).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { HomeBoard } from './HomeBoard.tsx'
import type { BoardLayout, Sections } from './types.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const folder = here.slice(0, here.lastIndexOf('/'))
const frame = fs.readFileSync(`${folder}/board-frame.css`, 'utf8')
const home = fs.readFileSync(`${folder}/home.css`, 'utf8')
const boardSource = fs.readFileSync(`${folder}/HomeBoard.tsx`, 'utf8')
const index = fs.readFileSync(`${folder}/index.tsx`, 'utf8')
// 주석을 걷은 규칙 글.
const rules = frame.replace(/\/\*[\s\S]*?\*\//g, '')

const LAYOUT: BoardLayout = {
  label_width: 200,
  month_width: 100,
  title_band: 58,
  title_line: 24,
  scrollbar: 10,
  panel_gap: 16,
  section_gap: 24,
  title_sheet_gap: 10,
  scroll_threshold: 12,
}
const SECTIONS: Sections = {
  lob: 'Capa LOB 현황',
  plan_detail: '계획 세부수량',
  key_process: '주요공정 - DEMO 아주 긴 이름의 프리셋 마흔 글자를 채우는 시험용 제목',
  bottleneck: '상세 B/N 공정',
  bottleneck_mark: { caption: '계산 밖 1공정', help: 'DEMO 공정' },
}
const BAND = '.capa-home-labels > .capa-home-title-row[data-band]'

/** CSS 덩이 하나의 몸(같은 선택자 첫 덩이 — 없으면 빈 글). */
function body(css: string, selector: string): string {
  const at = css.indexOf(`${selector} {`)
  return at < 0 ? '' : css.slice(at + selector.length + 2, css.indexOf('}', at))
}

/** 단순 선택자 특이도(클래스 · 속성 · 가상 클래스 수 — 이 파일들의 꼴만 셈). */
function weight(selector: string): number {
  return (selector.match(/\.[\w-]+|\[[^\]]+\]|:(?!:)[\w-]+/g) ?? []).length
}

afterEach(() => cleanup())

describe('구획 제목 띠 넘침(라벨 칸 200)', () => {
  it('띠 제목 · 자식은 폭 상한이 없고 제목은 줄지 않는다 — 같은 자리 home.css 규칙을 특이도로 이긴다(이 파일이 먼저 깔림)', () => {
    expect(body(frame, `${BAND} *`)).toMatch(/max-width:\s*none/)
    expect(body(frame, `${BAND} .capa-home-title`)).toMatch(/flex:\s*none/)
    expect(body(home, '.capa-home-title-row[data-band] *')).toMatch(/max-width:\s*100%/)
    expect(body(home, '.capa-home-title')).toMatch(/flex:\s*1 1 auto/)
    expect(weight(`${BAND} *`)).toBeGreaterThan(weight('.capa-home-title-row[data-band] *'))
    expect(weight(`${BAND} .capa-home-title`)).toBeGreaterThan(weight('.capa-home-title'))
    expect(boardSource.indexOf("import './board-frame.css'")).toBeGreaterThan(-1)
    // HomeBoard.tsx(이 파일을 들여옴)가 index.tsx 의 home.css 보다 먼저 들어와 이 파일이 먼저 깔린다 — 특이도가 이기는 까닭.
    expect(index.indexOf("from './HomeBoard.tsx'")).toBeGreaterThan(-1)
    expect(index.indexOf("from './HomeBoard.tsx'")).toBeLessThan(index.indexOf("import './home.css'"))
  })

  it('띠 자식은 붙는 띠 덮개(::after — z 없음) 위에 그려진다 — 띠는 가로로 자르지 않는다(home.css 붙는 띠 규칙 그대로)', () => {
    const kids = body(frame, `${BAND} > *`)
    expect(kids).toMatch(/position:\s*relative/)
    expect(kids).toMatch(/z-index:\s*1/)
    expect(body(home, `${BAND}::after`)).not.toMatch(/z-index/)
    const band = body(home, BAND)
    expect(band).toMatch(/overflow-x:\s*visible/)
    expect(band).toMatch(/overflow-y:\s*clip/)
    // 이 파일은 home.css 붙는 띠 규칙(가로 넘침 · 쌓임 · 덮개)을 다시 쓰지 않는다.
    expect(rules).not.toMatch(/overflow|::after|z-index:\s*[2-9]/)
  })

  it('띠 제목 글에는 말줄임 class · 글 자르기가 따로 걸리지 않는다', () => {
    const view = render(<HomeBoard layout={LAYOUT} sections={SECTIONS} monthLabels={['26.01']} leadingPast={0} figures={{}} toggles={{}} sheet={null} />)
    const rows = [...view.container.querySelectorAll<HTMLElement>('.capa-home-labels > .capa-home-title-row[data-band]')]
    expect(rows.map((row) => row.dataset.key)).toEqual(['plan_detail_title_row', 'key_process_title_row', 'bottleneck_title_row'])
    for (const row of rows) {
      const text = row.querySelector('.capa-home-title-text') as HTMLElement
      expect(text.className).toBe('capa-home-title-text')
      expect(text.getAttribute('style')).toBeNull()
      expect(text.closest('h2')?.getAttribute('title')).toBe(text.textContent)
    }
    expect(rules).not.toMatch(/text-overflow|ellipsis/)
  })
})

describe('구획 제목 띠 40(위 10 · 아래 6)', () => {
  const BAND40: BoardLayout = { ...LAYOUT, title_band: 40, band_pad: [10, 6] }

  it('띠 줄 · 월 칸 짝 빈 칸이 같은 40px — 띠 높이 변수와 짝 빈 칸 인라인 높이가 서버 값이다', () => {
    const view = render(<HomeBoard layout={BAND40} sections={SECTIONS} monthLabels={['26.01']} leadingPast={0} figures={{}} toggles={{}} sheet={null} />)
    const board = view.container.querySelector('.capa-home-board') as HTMLElement
    expect(board.style.getPropertyValue('--home-title-band')).toBe('40px')
    expect([board.style.getPropertyValue('--home-band-top'), board.style.getPropertyValue('--home-band-bottom')]).toEqual(['10px', '6px'])
    const spacers = [...view.container.querySelectorAll<HTMLElement>('[data-key$=_title_spacer]')]
    expect(spacers.map((spacer) => spacer.style.height)).toEqual(['40px', '40px', '40px'])
    expect(body(home, '.capa-home-title-row[data-band]')).toMatch(/height:\s*var\(--home-title-band, 58px\)/)
  })

  it('띠 줄에만 위 · 아래 안쪽 여백을 새 변수로 — 글줄(title_line)이 띠 = 위 + 글줄 + 아래 에 꼭 맞아 위 10 · 아래 6 사이에 선다', () => {
    expect(BAND40.band_pad?.[0] ?? 0).toBe(10)
    expect((BAND40.band_pad?.[0] ?? 0) + BAND40.title_line + (BAND40.band_pad?.[1] ?? 0)).toBe(BAND40.title_band)
    const pad = body(frame, BAND)
    expect(pad).toMatch(/padding:\s*var\(--home-band-top, var\(--home-section-gap, 24px\)\) 0 var\(--home-band-bottom, var\(--home-title-sheet-gap, 10px\)\)/)
    // 같은 띠 줄의 home.css 규칙(붙는 띠 — 특이도 같음)은 여백을 쓰지 않아 이 파일 값이 선다 · 바탕 규칙(구획 사이 · 제목→시트)은 특이도가 낮다.
    expect(body(home, BAND)).not.toMatch(/padding/)
    expect(weight(BAND)).toBeGreaterThan(weight('.capa-home-title-row[data-band]'))
    expect(body(home, '.capa-home-title-row[data-band]')).toMatch(/box-sizing:\s*border-box/)
    // 구획 사이 · 제목→시트 변수는 그대로(다른 자리가 읽음) — 띠 줄 밖은 이 파일이 여백을 건드리지 않는다.
    expect(rules.match(/padding/g)?.length).toBe(1)
  })

  it('옛 응답(여백 값 없음)은 여백 변수를 싣지 않아 띠가 지금 여백(구획 사이 · 제목→시트)으로 선다', () => {
    const view = render(<HomeBoard layout={LAYOUT} sections={SECTIONS} monthLabels={['26.01']} leadingPast={0} figures={{}} toggles={{}} sheet={null} />)
    const board = view.container.querySelector('.capa-home-board') as HTMLElement
    expect(board.style.getPropertyValue('--home-band-top')).toBe('')
    expect(board.style.getPropertyValue('--home-band-bottom')).toBe('')
  })
})
