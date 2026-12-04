// Purpose: 시험 — 화면마다 짓는 토글(st.toggle 짝)이 모두 한 벌 값(길 28 × 14px · 꺼진 길 테두리 색 · 손잡이 11px · 밝게 페이지 바탕 / 어둡게 글자색)을 쓴다 — 지금 앱 잰 값.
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

// [파일, 길, 손잡이, 켠 손잡이]
const TOGGLES: [string, string, string, string][] = [
  ['ui/controls.css', '.st-toggle-track', '.st-toggle-track::after', '.st-toggle input:checked + .st-toggle-track::after'],
  ['screens/home/home.css', '.capa-toggle-track', '.capa-toggle-thumb', '.capa-toggle input:checked + .capa-toggle-track .capa-toggle-thumb'],
  ['screens/standard_target_capa/standard_target.css', '.stc-toggle-track', '.stc-toggle-thumb', '.stc-toggle input:checked + .stc-toggle-track .stc-toggle-thumb'],
  ['screens/constraint_simulation/constraint.css', '.cs-toggle', '.cs-toggle-knob', ".cs-toggle[aria-checked='true'] .cs-toggle-knob"],
  ['screens/space_status/space_status.css', '.st-widgets .st-toggle-track', '.st-widgets .st-toggle-knob', '.st-widgets .st-toggle-input:checked + .st-toggle-track .st-toggle-knob'],
  ['screens/calculation_result/calc.css', '.calc-toggle-track', '.calc-toggle-thumb', '.calc-toggle input:checked + .calc-toggle-track .calc-toggle-thumb'],
  ['screens/load_conversion/load_conversion.css', '.capa-st-toggle-track', '.capa-st-toggle-track::after', '.capa-st-toggle input:checked + .capa-st-toggle-track::after'],
  ['screens/process_capa_detail/process_capa_detail.css', '.pcd-switch', '.pcd-switch::after', '.pcd-toggle input:checked + .pcd-switch::after'],
]

describe('토글 한 벌 — 지금 st.toggle 잰 값', () => {
  it('한 벌 값은 길 28 × 14px · 손잡이 11px(위 1.5 · 왼쪽 1.75 · 켜면 13.5px) · 꺼진 길 테두리 색 · 손잡이 밝게 페이지 바탕 / 어둡게 글자색', () => {
    const shell = read('styles/shell.css')
    const root = rule(shell, ':root')
    expect([root['--capa-toggle-width'], root['--capa-toggle-height'], root['--capa-toggle-knob-size']]).toEqual(['28px', '14px', '11px'])
    expect([root['--capa-toggle-knob-top'], root['--capa-toggle-knob-left'], root['--capa-toggle-knob-shift']]).toEqual(['1.5px', '1.75px', '13.5px'])
    expect(root['--capa-toggle-off']).toBe('var(--capa-border)')
    expect(root['--capa-toggle-knob']).toBe('var(--st-background-color)')
    expect(rule(shell, ":root[data-theme='dark']")['--capa-toggle-knob']).toBe('var(--st-text-color)')
  })

  it('사이드바 토글은 밝게 꺼진 길 사이드바 테두리 색 · 손잡이 사이드바 바탕, 어둡게 손잡이 글자색(지금 HOME 사이드바 잰 값)', () => {
    const shell = read('styles/shell.css')
    const side = rule(shell, '.capa-sidebar')
    expect([side['--capa-toggle-off'], side['--capa-toggle-knob']]).toEqual(['var(--st-sidebar-border-color)', 'var(--st-sidebar-background-color)'])
    expect(rule(shell, ":root[data-theme='dark'] .capa-sidebar")['--capa-toggle-knob']).toBe('var(--st-text-color)')
  })

  it.each(TOGGLES)('%s 의 토글이 한 벌 값을 쓰고, 사이드바 조건 카드 안 꺼진 길에 1px 윤곽(지금 condition_switch_off)', (file, track, knob, on) => {
    const css = read(file)
    const tail = track.split(' ').pop() ?? ''
    const ringRule = css
      .replace(/\/\*[\s\S]*?\*\//g, '')
      .split('}')
      .find((chunk) => chunk.includes("[data-key^='condition_card_']") && chunk.includes(tail))
    expect(ringRule).toContain('box-shadow: inset 0 0 0 1px var(--capa-text-muted)')
    const t = rule(css, track)
    expect([t.width, t.height, t.background]).toEqual(['var(--capa-toggle-width)', 'var(--capa-toggle-height)', 'var(--capa-toggle-off)'])
    const k = rule(css, knob)
    expect([k.width, k.top, k.left, k.background]).toEqual(['var(--capa-toggle-knob-size)', 'var(--capa-toggle-knob-top)', 'var(--capa-toggle-knob-left)', 'var(--capa-toggle-knob)'])
    expect(rule(css, on).transform).toBe('translateX(var(--capa-toggle-knob-shift))')
  })
})
