// Purpose: 편집 표 칸 꼴을 지금 그리드 CSS(edit_grid_assets/eg_core.css)와 맞댄다 — 바뀐 칸(칠 + 왼쪽 위 세모)과 분류 칸 바탕(잠긴 칸 한 토큰)이 같은 선언이다(결정 9).
// 지금 그리드의 --eg-* 칠 이름은 서버 팔레트(components/edit_grid.palette)가 같은 파이썬 토큰으로 채우므로 --capa-grid-* 로 옮겨 견준다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/grid/view/'))
const NEW_CSS = fs.readFileSync(`${repoRoot}/frontend/src/grid/view/grid.css`, 'utf8')
const CUR_CSS = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/edit_grid_assets/eg_core.css`, 'utf8')

// 지금 그리드 팔레트 이름 → 토큰 생성물 이름(edit_grid.palette 의 changed-fill · changed-mark · lock-fill).
const PALETTE: Readonly<Record<string, string>> = {
  '--eg-changed-fill': '--capa-grid-changed-fill',
  '--eg-changed-mark': '--capa-grid-changed-mark',
  '--eg-lock-fill': '--capa-grid-lock-fill',
}

/** 선택자 하나가 든 규칙들의 선언(뒤 규칙이 앞을 덮음). 주석은 걷는다. */
function rule(css: string, selector: string): Record<string, string> {
  const text = css.replace(/\/\*[\s\S]*?\*\//g, '')
  const out: Record<string, string> = {}
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const heads = (match[1] ?? '').split(',').map((part) => part.trim())
    if (!heads.includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at < 0) continue
      out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

function asNew(decls: Record<string, string>): Record<string, string> {
  return Object.fromEntries(
    Object.entries(decls).map(([name, value]) => [name, value.replace(/--eg-[\w-]+/g, (token) => PALETTE[token] ?? token)]),
  )
}

describe('편집 표 칸 꼴 — 지금 그리드와 같음', () => {
  it('바뀐 칸은 칠 + 왼쪽 위 6px 세모(지금 .eg-c.is-changed · ::before)이고 왼쪽 막대(그림자)는 없다', () => {
    const fill = rule(NEW_CSS, '.cg-cell.is-dirty')
    expect(fill).toEqual(asNew(rule(CUR_CSS, '.eg-c.is-changed')))
    expect(fill['box-shadow']).toBeUndefined()
    const mark = rule(NEW_CSS, '.cg-cell.is-dirty::before')
    expect(mark).toEqual(asNew(rule(CUR_CSS, '.eg-c.is-changed::before')))
    expect(mark['border-color']).toBe('var(--capa-grid-changed-mark) transparent transparent transparent')
    // 세모가 칸 모서리에 서도록 고정 칸이 아닌 바뀐 칸은 제 자리를 잡는다(지금 .eg-c 는 늘 relative).
    expect(rule(NEW_CSS, '.cg-cell.is-dirty:not(.cg-frozen)')['position']).toBe('relative')
    expect(rule(CUR_CSS, '.eg-c')['position']).toBe('relative')
  })
})
