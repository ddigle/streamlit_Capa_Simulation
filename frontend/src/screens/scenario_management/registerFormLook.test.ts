// Purpose: 시험 — 「DB 등록」 등록 칸(st.form) 꼴 값이 지금 st.text_input · st.text_area 잰 값이다(이름표 21 · 아래 3.5 · 입력 상자는 보통 단추 높이 이름 · 칸 사이 1rem · 글 상자 62 · 폼 안 여백 13 + 테 1).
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

describe('「DB 등록」 등록 칸 — 지금 st.form 안 칸 잰 값(두 앱 장면 w12-fx12-1 dbform — 칸 간격 73.5)', () => {
  it('폼 상자는 칸 사이 1rem · 위 아래 안 여백 calc(1rem - 1px), 칸은 이름표 21 · 이름표 아래 3.5 · 입력 상자는 보통 단추 높이(틀 35 · iX 32 — 보드 NB-IX-HEIGHT 가)', () => {
    const css = read('scenario.css')
    expect(rule(css, '.smg-reg-form')['gap']).toBe('1rem')
    expect(rule(css, '.smg-reg-form')['padding']).toBe('calc(1rem - 1px) 14px')
    expect(rule(css, '.smg-reg-form .stl-field')['gap']).toBe('3.5px')
    expect(rule(css, '.smg-reg-form .stl-label')['min-height']).toBe('21px')
    expect(rule(css, '.smg-reg-form .stl-input:not(.stl-textarea)')['height']).toBe('var(--st-min-element-height)')
  })

  it('등록 메모 글 상자는 테두리까지 62px(지금 st.text_area(height=90) 가 그린 상자)', () => {
    expect(read('RegisterTab.tsx')).toContain('height={62} name={`${props.name}_note`}')
  })
})
