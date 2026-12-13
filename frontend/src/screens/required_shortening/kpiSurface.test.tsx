// Purpose: 시험 — 필요 단축 일정 요약 넷 · 작업 단추는 한 줄 값 띠(D3-Q5 줄 2 move · 줄 3 move — UI-LAY-13 · UI-TXT-04 · UI-LAY-11): 띠 칸은 이름 · 값만(서버 글 그대로), 내려받기 ▾ · 기준선 저장 ▾ · 지우기는 띠 오른쪽 끝, 「Static 역산 가용(환산) · 오늘 …」 글은 계획 · LOB 요약 제목 줄 끝 작은 글, 띠 바탕은 surface 토큰(어두운 테마에서 페이지보다 밝은 칸).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { Lob } from './parts.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/screens/'))
const SHORTENING_CSS = fs.readFileSync(`${repoRoot}/frontend/src/screens/required_shortening/shortening.css`, 'utf8')
const BAND_CSS = fs.readFileSync(`${repoRoot}/frontend/src/ui/valueBand.css`, 'utf8')
const INDEX = fs.readFileSync(`${repoRoot}/frontend/src/screens/required_shortening/index.tsx`, 'utf8')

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

describe('필요 단축 요약 값 띠', () => {
  it('요약 넷과 작업 단추는 값 띠 하나 — 옛 KPI 카드 줄 · 작업 줄은 서지 않는다', () => {
    const band = INDEX.slice(INDEX.indexOf('<ValueBand'), INDEX.indexOf('{progressNote ?'))
    expect(band).toContain('items={kpis?.items ?? []}')
    expect(band).toContain('<Downloads')
    expect(band).toContain('<BaselineSave')
    expect(band).toContain('<BaselineDelete')
    expect(INDEX).not.toContain('<Kpis')
    expect(INDEX).not.toContain('data-key="shk-toolbar"')
    // 다시 읽는 동안 단추는 진하고(지금 앱은 그 줄을 계산 앞에 다시 그림) 값만 흐린다.
    expect(INDEX).toMatch(/className="shk-band capa-stale-keep"[\s\S]*?stale=\{staleMark\(view\)\}/)
  })

  it('기준 값 글은 계획 · LOB 요약 제목 줄 끝 작은 글이다', () => {
    const view = render(<Lob lob={{ title: '계획 · LOB 요약', months: ['26.11'], rows: [], error: null }} basis="Static 역산 가용(환산) · 오늘 2026-12-13" />)
    const row = view.container.querySelector('.shk-title-row') as HTMLElement
    expect(row.querySelector('h2')?.textContent).toBe('계획 · LOB 요약')
    expect(row.lastElementChild?.className).toBe('shk-basis')
    expect(row.lastElementChild?.textContent).toBe('Static 역산 가용(환산) · 오늘 2026-12-13')
    expect(INDEX).toContain('<Lob lob={lob} basis={basis?.text ?? null} />')
  })

  it('띠 바탕은 surface 토큰 — 옛 요약 칸 규칙은 걷었다', () => {
    expect(rule(BAND_CSS, '.capa-band').background).toBe('var(--capa-surface)')
    expect(rule(SHORTENING_CSS, '.shk-kpis > .capa-metric')).toEqual({})
    expect(rule(SHORTENING_CSS, '.shk-title-row').display).toBe('flex')
  })
})
