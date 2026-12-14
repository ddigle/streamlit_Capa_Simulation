// Purpose: 바깥 그릇이 구르는 로컬 편집 표(EditGrid local.pageHead — HOME 설정 팝업 「라인 그룹」, 보드 답 MA-FIT 줄 9)가 높이 상한 없이 내용 높이로 서고, 머리 줄을 바깥 굴림에 붙이며(ui/pageHead 표지 · 굴림 거리 · 상자 테두리 몫 늦춤 — 탭 줄에 딱 닿음), 세로 휠은 바깥 그릇으로 넘기고, 키로 옮긴 칸은 바깥 그릇에서 붙은 머리 밑에 숨지 않게 보이는지 본다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { PAGEHEAD_TRAVEL } from '../../ui/pageHead.ts'
import { LocalTable } from '../model/local.ts'
import { EditGrid, type LocalGridOptions } from './EditGrid.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const dir = here.slice(0, here.lastIndexOf('/'))
const src = here.slice(0, here.lastIndexOf('/grid/'))

const COLUMNS = [
  { name: '공정', fmt: { kind: 'text' } },
  { name: '라인 그룹', fmt: { kind: 'text' } },
] as const

function draw(rows: number, options: Partial<LocalGridOptions> = {}) {
  const table = new LocalTable({ table: 'DEMO_GROUP', title: '데모', columns: COLUMNS, rows: Array.from({ length: rows }, (_row, r) => [`DEMO-P${r}`, '']) })
  const local: LocalGridOptions = { dynamic: false, name: 'demo_group', ...options }
  return render(<EditGrid store={table.store} sender={table.sender} label="데모" local={local} />)
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('바깥 그릇이 구르는 로컬 편집 표', () => {
  it('줄이 많아도 높이 상한(350) 없이 내용 높이로 서고, 그릇 · 머리 줄에 붙임 표지를 단다', () => {
    const plain = draw(40).container.querySelector('.cg-scroll') as HTMLElement
    expect(plain.style.height).toBe('350px')
    expect(plain.classList.contains('capa-pagehead-box')).toBe(false)
    expect(plain.style.getPropertyValue(PAGEHEAD_TRAVEL)).toBe('')
    cleanup()
    const view = draw(40, { pageHead: true })
    const box = view.container.querySelector('.cg-scroll') as HTMLElement
    // glide 꼴 내용 높이 — 머리 32 + 줄 31 × 40 − 끝 줄 1 + 둘레 2.
    expect(box.style.height).toBe(`${32 + 31 * 40 - 1 + 2}px`)
    expect(box.classList.contains('capa-pagehead-box')).toBe(true)
    expect(box.querySelector(':scope > .cg-sizer > .cg-head')?.classList.contains('capa-pagehead-row')).toBe(true)
    expect(box.style.getPropertyValue(PAGEHEAD_TRAVEL)).not.toBe('')
  })

  it('세로 휠은 바깥 그릇으로 넘긴다(표 위 휠이 팝업을 굴림) — 다른 표는 지금처럼 가둔다', () => {
    const css = fs.readFileSync(`${dir}/grid.css`, 'utf8')
    const at = css.indexOf('.cg-scroll.capa-pagehead-box {')
    expect(at).toBeGreaterThanOrEqual(0)
    expect(css.slice(at, css.indexOf('}', at))).toContain('overscroll-behavior-y: auto;')
    const base = css.slice(css.indexOf('.cg-scroll {'), css.indexOf('}', css.indexOf('.cg-scroll {')))
    expect(base).toContain('overscroll-behavior: contain;')
  })

  it('키로 옮긴 칸은 바깥 그릇에서 보이게 굴린다 — 붙은 머리(+ 위 몫) 밑에 숨지 않게', () => {
    const table = new LocalTable({ table: 'DEMO_GROUP', title: '데모', columns: COLUMNS, rows: Array.from({ length: 40 }, (_row, r) => [`DEMO-P${r}`, '']) })
    const view = render(
      <div data-testid="owner" style={{ overflowY: 'auto' }}>
        <EditGrid store={table.store} sender={table.sender} label="데모" local={{ dynamic: false, name: 'demo_group', pageHead: true }} />
      </div>,
    )
    const owner = view.getByTestId('owner')
    const box = view.container.querySelector('.cg-scroll') as HTMLElement
    Object.defineProperty(owner, 'scrollHeight', { configurable: true, value: 2000 })
    Object.defineProperty(owner, 'clientHeight', { configurable: true, value: 400 })
    vi.spyOn(owner, 'getBoundingClientRect').mockReturnValue({ top: 0, bottom: 400, left: 0, right: 500, width: 500, height: 400, x: 0, y: 0, toJSON: () => ({}) })
    vi.spyOn(box, 'getBoundingClientRect').mockImplementation(() => {
      const top = -owner.scrollTop
      return { top, bottom: top + 1273, left: 0, right: 500, width: 500, height: 1273, x: 0, y: top, toJSON: () => ({}) }
    })
    const input = view.container.querySelector('textarea') as HTMLTextAreaElement
    for (let step = 0; step < 39; step += 1) fireEvent.keyDown(input, { key: 'ArrowDown' })
    // 끝 줄(39) 띠 아래끝 = 머리 32 + 31 × 40 — 바깥 그릇 아래끝(400)에 맞춰 굴린다.
    expect(owner.scrollTop).toBe(32 + 31 * 40 - 400)
    // 다시 맨 위 줄로 — 붙은 머리(그릇에 적은 머리 높이 + 위 몫 10) 밑에 숨지 않게 그 몫만큼 비우고 굴린다.
    box.style.setProperty('--capa-pagehead-inset', '10px')
    for (let step = 0; step < 39; step += 1) fireEvent.keyDown(input, { key: 'ArrowUp' })
    const cover = Number.parseFloat(box.style.getPropertyValue('--capa-pagehead-head')) + 10
    expect(owner.scrollTop).toBe(32 - cover)
  })

  it('HOME 설정 「라인 그룹」 표가 켜고, 팝업은 붙박이 탭 줄 높이를 안 표에 물려준다', () => {
    expect(fs.readFileSync(`${src}/screens/home_settings/DisplayTab.tsx`, 'utf8')).toContain("name: 'home_process_group_table', pageHead: true")
    const dialog = fs.readFileSync(`${src}/screens/home_settings/index.tsx`, 'utf8')
    // 탭 줄 높이는 소수 그대로(정수로 반올림하면 붙은 머리 줄이 탭 줄 밑에서 뜬다).
    expect(dialog).toContain("box.style.setProperty('--capa-pagehead-inset', `${row.getBoundingClientRect().height}px`)")
    // 머리 줄은 표 상자 위 테두리 안에 서므로 그 몫만큼 늦게 내려 탭 줄 아래끝에 딱 닿는다.
    const grid = fs.readFileSync(`${src}/grid/view/grid.css`, 'utf8')
    const rule = grid.slice(grid.indexOf('.cg-scroll.capa-pagehead-box {'), grid.indexOf('}', grid.indexOf('.cg-scroll.capa-pagehead-box {')))
    expect(rule).toContain('--capa-pagehead-start: max(var(--capa-grid-line-width), 1px);')
    expect(dialog).toContain('<div ref={tabRow} className="hs-tabs" role="tablist"')
  })
})
