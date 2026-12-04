// Purpose: 시험 — 위젯 help ⓘ 자리 · 크기가 지금 Streamlit 1.63 과 같다: 입력형 위젯(글 칸 · 고르기 · 여럿 고르기 · 숫자 · 날짜) 라벨 줄은 오른쪽 끝, 토글 · 알약은 글 뒤 5px, 크기 14px.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))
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

describe('위젯 help ⓘ — 지금 stWidgetLabel 자리', () => {
  it('입력형 위젯 라벨 줄의 ⓘ 는 줄 오른쪽 끝(margin-left auto) — 공용 · 필요 단축 · 제약 시뮬레이션', () => {
    expect(rule(read('ui/controls.css'), '.st-label > .st-help')['margin-left']).toBe('auto')
    expect(rule(read('screens/required_shortening/shortening.css'), '.shk-field-label > .shk-help')['margin-left']).toBe('auto')
    expect(rule(read('screens/constraint_simulation/constraint.css'), '.cs-label-end > .cs-help')['margin-left']).toBe('auto')
    expect(read('screens/constraint_simulation/widgets.tsx')).toContain('cs-label cs-label-end')
  })

  it('토글 · 알약 · 전환 단추 라벨의 ⓘ 는 글 뒤 5px — 제약(기본 5px) · Space 토글(칸 틈 7px − 2px)', () => {
    expect(rule(read('screens/constraint_simulation/constraint.css'), '.cs-help')['margin-left']).toBe('5px')
    expect(rule(read('screens/space_status/space_status.css'), '.st-widgets .st-toggle')['gap']).toBe('7px')
    expect(rule(read('screens/space_status/space_status.css'), '.st-widgets .st-toggle > .st-help')['margin-left']).toBe('-2px')
  })

  it('ⓘ 크기는 14px(지금 14 × 14)', () => {
    expect(rule(read('ui/controls.css'), '.st-help .capa-icon')['font-size']).toBe('14px')
    expect(rule(read('screens/required_shortening/shortening.css'), '.shk-help')['font-size']).toBe('14px')
    expect(rule(read('screens/constraint_simulation/constraint.css'), '.cs-help .capa-icon')['font-size']).toBe('14px')
  })
})
