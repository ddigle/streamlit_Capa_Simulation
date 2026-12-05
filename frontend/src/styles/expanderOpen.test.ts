// Purpose: 시험 — 공용 펼침 열림 꼴 한 벌(지금 st.expander 열림 잰 값): 펼친 머리 바탕 둘째 바탕색 50%, 몸은 위 1px 가름줄 · 안쪽 1rem — 화면마다 다른 몸 부품을 머리 바로 뒤 형제로 고른다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/styles/'))
const read = (path: string) => fs.readFileSync(`${src}/${path}`, 'utf8')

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

describe('공용 펼침 열림 꼴', () => {
  const css = read('styles/screens.css')
  it('펼친 머리(단추 aria-expanded · details[open])는 둘째 바탕색 50% — 지금 밝게 251, 252, 253', () => {
    for (const selector of [".capa-exp-head[aria-expanded='true']", 'details[open] > .capa-exp-head']) {
      expect(rule(css, selector)['background']).toBe('color-mix(in srgb, var(--st-secondary-background-color) 50%, transparent)')
    }
  })
  it('몸(머리 바로 뒤 형제)은 위 1px 가름줄 · 안쪽 1rem 사방 — 화면 몸 규칙(한 클래스)보다 먼저 선다', () => {
    const body = rule(css, '.capa-exp > .capa-exp-head + *')
    expect(body['padding']).toBe('1rem')
    expect(body['border-top']).toBe('1px solid var(--st-border-color)')
  })
  it('올림 바탕 규칙이 펼친 머리 바탕 뒤에 서서 펼친 머리에 올려도 올림 바탕이 이긴다(지금 st.expander)', () => {
    const text = css.replace(/\/\*[\s\S]*?\*\//g, '')
    expect(text.indexOf('.capa-exp-head:hover {')).toBeGreaterThan(text.indexOf("details[open] > .capa-exp-head {\n  background"))
  })
})
