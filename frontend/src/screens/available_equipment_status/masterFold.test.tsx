// Purpose: 시험 — 설비 마스터 오른쪽 칸 접기 · 펴기 단추가 지금 side_panel splitter.js 꼴(「›」 접기 · 접힌 동안 「<칸 이름>」 펴기 단추)과 같다.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { rule } from './masterLook.test.ts'
import { MasterFrame, STACK_MEDIA } from './MasterSide.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/screens/available_equipment_status/'))
const CUR_JS = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/side_panel_assets/splitter.js`, 'utf8')
const CUR_CSS = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/side_panel_assets/splitter.css`, 'utf8')
const MASTER_CSS = fs.readFileSync(`${repoRoot}/frontend/src/screens/available_equipment_status/master.css`, 'utf8')
const CUR_SIDE = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/side_panel.py`, 'utf8')

afterEach(() => {
  cleanup()
  window.localStorage.clear()
  vi.unstubAllGlobals()
})

function Frame(props: { folded?: boolean }) {
  const [folded, setFolded] = useState(props.folded ?? false)
  return (
    <MasterFrame left={<p>표</p>} sides={['호기 상세', '새 호기']} side="새 호기" onSide={() => {}} folded={folded} onFold={setFolded}>
      <p>본문</p>
    </MasterFrame>
  )
}

describe('오른쪽 칸 접기 · 펴기 — 지금 splitter.js', () => {
  it('편 동안 「›」 접기 단추, 누르면 접히고 지금 칸 이름을 단 펴기 단추가 선다(접힌 동안 본문 없음)', () => {
    expect(CUR_JS).toContain("const toggle = el('button', 'ess-toggle', '›')")
    expect(CUR_JS).toContain("S.rail.setAttribute('aria-label', '오른쪽 칸 펼치기 — ' + S.label)")
    render(<Frame />)
    const fold = screen.getByRole('button', { name: '오른쪽 칸 접기' })
    expect(fold.textContent).toBe('›')
    expect(fold.getAttribute('aria-expanded')).toBe('true')
    fireEvent.click(fold)
    const rail = screen.getByRole('button', { name: '오른쪽 칸 펼치기 — 새 호기' })
    expect(rail.textContent).toBe('새 호기')
    expect(rail.getAttribute('title')).toBe('오른쪽 칸 펼치기')
    expect(rail.getAttribute('aria-expanded')).toBe('false')
    expect(screen.queryByText('본문')).toBeNull()
    fireEvent.click(rail)
    expect(screen.getByText('본문')).toBeTruthy()
  })

  it('단추 꼴은 지금 .ess-toggle · .ess-rail 값이다', () => {
    const toggle = rule(CUR_CSS, '.ess-toggle')
    const mine = rule(MASTER_CSS, '.eqm-fold')
    // 네모 크기는 작은 단추 높이 이름(틀 28 = 지금 .ess-toggle · iX 24 — 보드 NB-IX-HEIGHT 가).
    for (const name of ['width', 'height']) expect([name, toggle[name], mine[name]]).toEqual([name, '28px', 'var(--capa-control-h-sm)'])
    expect(mine['border-radius']).toBe(toggle['border-radius'])
    expect(toggle['font']).toBe('700 16px/1 var(--ess-font)')
    expect(mine['font']).toBe('700 16px/1 var(--capa-font-family)')
    const rail = rule(CUR_CSS, '.ess-rail')
    const mineRail = rule(MASTER_CSS, '.eqm-frame[data-folded] .eqm-rail')
    for (const name of ['height', 'padding', 'white-space']) expect([name, mineRail[name]]).toEqual([name, rail[name]])
    expect(rail['font']).toBe('600 13px/1 var(--ess-font)')
    expect(mineRail['font']).toBe('600 13px/1 var(--capa-font-family)')
    expect(rail['top']).toBe('-5px')
    expect(mineRail['top']).toBe('8px')
  })

  it('쌓인 좁은 창에는 접기 단추가 없다(지금 좁은 창 칸막이 마운트 숨김)', () => {
    expect(CUR_SIDE).toMatch(/f"\{splitter\} \{\{ display: none; \}\} ",/)
    const narrow = [...MASTER_CSS.matchAll(/@media \(max-width: 640px\) \{([\s\S]*?)\n\}/g)].map((match) => match[1] ?? '').join('\n')
    expect(rule(narrow, '.eqm-fold')['display']).toBe('none')
  })

  it('넓은 창에서 접어 둔 채(기억한 값) 쌓인 좁은 창이면 펼친 꼴로 그린다 — 좁은 창에는 펴기 단추가 없어 칸이 막히지 않게', () => {
    const media = (query: string) => ({ matches: query === STACK_MEDIA, media: query, addEventListener: () => undefined, removeEventListener: () => undefined })
    vi.stubGlobal('matchMedia', media)
    const { container } = render(<Frame folded />)
    expect(container.querySelector('.eqm-frame')?.hasAttribute('data-folded')).toBe(false)
    expect(screen.getByText('본문')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /오른쪽 칸 펼치기/ })).toBeNull()
  })
})

describe('두 칸이 쌓이는 창 폭 — 지금 앱처럼 640px 아래(개편 master-stack-width (가))', () => {
  it('쌓임 문턱은 지금 side_panel SIDE_STACK_MAX_PX 와 같은 값 — CSS · 화면 판정 둘 다', () => {
    const stack = /^SIDE_STACK_MAX_PX: Final = (\d+)$/m.exec(CUR_SIDE)?.[1]
    expect(stack).toBe('640')
    expect(STACK_MEDIA).toBe(`(max-width: ${stack}px)`)
    const blocks = [...MASTER_CSS.matchAll(/@media \(max-width: (\d+(?:\.\d+)?)px\) \{([\s\S]*?)\n\}/g)]
    const stacking = blocks.filter((match) => rule(match[2] ?? '', '.eqm-frame')['flex-direction'] === 'column')
    expect(stacking.map((match) => match[1])).toEqual([stack])
    expect(MASTER_CSS.includes('767.98')).toBe(false)
  })

  it('641 ~ 767px 창(예 700px)에서는 두 칸 나란히 · 접기 단추가 선다', () => {
    const media = (query: string) => ({ matches: query === '(max-width: 767.98px)', media: query, addEventListener: () => undefined, removeEventListener: () => undefined })
    vi.stubGlobal('matchMedia', media)
    const { container } = render(<Frame folded />)
    expect(container.querySelector('.eqm-frame')?.hasAttribute('data-folded')).toBe(true)
    expect(screen.getByRole('button', { name: /오른쪽 칸 펼치기/ })).toBeTruthy()
  })
})
