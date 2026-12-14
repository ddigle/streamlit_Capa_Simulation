// Purpose: Preference 테두리 상자의 저장 줄 → 표 간격은 사용자 값 14px(1rem)이라 공용 테두리 칸의 덩이 사이(밀도 값 — iX 촘촘 8)를 따르지 않고, 저장 줄 글 칸은 단추와 한 높이 이름을 읽는다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/screens/'))
const read = (path: string) => fs.readFileSync(`${src}/${path}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

function declarations(css: string, selector: string): string {
  for (const match of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if ((match[1] ?? '').trim() === selector) return (match[2] ?? '').replace(/\s+/g, ' ').trim()
  }
  return ''
}

describe('Preference 저장 줄 → 표', () => {
  it('테두리 상자 간격은 1rem 으로 못박고(공용 .st-box 보다 무거운 선택자), 공용 칸은 덩이 사이 이름을 읽는다', () => {
    expect(declarations(read('screens/available_equipment_status/equipment.css'), '.st-box.eq-pref-box')).toBe('gap: 1rem;')
    expect(declarations(read('ui/controls.css'), '.st-box')).toContain('gap: var(--capa-block-gap);')
    expect(fs.readFileSync(`${src}/screens/available_equipment_status/Preference.tsx`, 'utf8')).toContain('<Box className="eq-pref-box"')
  })

  it('저장 줄 두 글 칸은 같은 줄 단추와 한 높이 이름을 읽는다 — 테마 층이 단추를 32 로 낮춰도 칸 35 와 섞이지 않는다(검토 R3)', () => {
    expect(declarations(read('screens/available_equipment_status/equipment.css'), '.eq-pref-field .stl-input')).toBe(
      'min-height: var(--st-min-element-height); height: var(--st-min-element-height);',
    )
    expect(declarations(read('ui/stlike/stlike.css'), '.stl-button')).toContain('min-height: var(--st-min-element-height);')
    expect(/--st-min-element-height:\s*([^;]+);/.exec(read('tokens/gen/tokens.css'))?.[1]?.trim()).toBe('2.5rem')
  })
})
