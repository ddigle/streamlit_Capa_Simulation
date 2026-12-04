// Purpose: 시험 — 생산 계획 help ⓘ 둘(환산 조건 집계 기준 알약 · 환산 표 머리 부가 설명)이 브라우저 title 이 아니라 공용 Help(지금 st.segmented_control · st.caption(help=) Streamlit 풍선)이고, 부가 설명 ⓘ 는 글 끝 약 5.7px 뒤(0.36rem)다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const dir = here.slice(0, here.lastIndexOf('/'))
const read = (name: string) => fs.readFileSync(`${dir}/${name}`, 'utf8')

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

describe('생산 계획 help ⓘ — 공용 풍선(두 앱 장면 w10-scr-a tips-a4 · a4b)', () => {
  it('집계 기준 · 부가 설명 ⓘ 는 공용 Help 이고 title 풍선이 없다', () => {
    const tab = read('ConversionTab.tsx')
    expect(tab).toContain("import { Help } from '../../ui/Tip.tsx'")
    expect(tab).toContain('<Help text={card.aggregation.help}')
    expect(tab).toContain('<Help text={heading.help}')
    expect(tab).not.toMatch(/title=\{card\.aggregation\.help\}|title=\{heading\.help/)
  })

  it('부가 설명 ⓘ 는 글 끝 0.36rem 뒤(지금 st.caption(help=) 5.7px)', () => {
    expect(rule(read('load_conversion.css'), '.capa-plan-heading-text .capa-st-caption > .st-help')['margin-left']).toBe('0.36rem')
  })
})
