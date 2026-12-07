// Purpose: 시험 — 필요 단축 일정 요약 넷이 공용 KPI 칸(.capa-metric — 바탕 없음)으로 그려도 칸 바탕은 이 화면 꼴(surface 토큰 — 어두운 테마에서 페이지보다 밝은 칸 바탕)을 지킨다(개편 views-19 · 리드 L21 D2).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { Kpis } from './parts.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/screens/'))
const SHORTENING_CSS = fs.readFileSync(`${repoRoot}/frontend/src/screens/required_shortening/shortening.css`, 'utf8')
const SCREENS_CSS = fs.readFileSync(`${repoRoot}/frontend/src/styles/screens.css`, 'utf8')

function rule(css: string, selector: string): Record<string, string> {
  const text = css.replace(/\/\*[\s\S]*?\*\//g, '')
  const out: Record<string, string> = {}
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

afterEach(() => cleanup())

describe('필요 단축 요약 넷 바탕', () => {
  it('요약 칸은 .shk-kpis 바로 아래 공용 .capa-metric 이다', () => {
    const view = render(<Kpis items={[{ label: '부족 공정', value: '6 / 12' }, { label: '최대 단축', value: '194일' }]} />)
    const cards = view.container.querySelectorAll('.shk-kpis > .capa-metric')
    expect(cards).toHaveLength(2)
  })

  it('공용 칸은 바탕 없음 그대로이고 이 화면 요약 칸만 surface 바탕(옛 .shk-kpi 와 같은 토큰)이다', () => {
    expect(rule(SCREENS_CSS, '.capa-metric').background).toBe('transparent')
    expect(rule(SHORTENING_CSS, '.shk-kpis > .capa-metric').background).toBe('var(--capa-surface)')
    expect(rule(SHORTENING_CSS, '.shk-kpi').background).toBe('var(--capa-surface)')
  })
})
