// Purpose: 시험 — 기준 정보 종류 단추 꼴이 지금 st.segmented_control 과 같다(단추마다 테두리 · 양 끝만 둥긂 · 고른 단추 청록 테두리 · 미적용 점은 글 뒤 줄 안 점).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/screens/reference_data/'))
const CSS = fs.readFileSync(`${repoRoot}/frontend/src/screens/reference_data/reference.css`, 'utf8')
const TAB_MARKS_PY = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/tab_marks.py`, 'utf8')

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

describe('기준 정보 종류 단추 — 지금 st.segmented_control 꼴', () => {
  it('미적용 점은 지금 tab_marks._dot_rule 과 같은 줄 안 점이다(절대 자리가 아님 — 그 단추가 12px 넓어진다)', () => {
    const dot = rule(CSS, '.capa-segment-dot')
    const body = /\{selectors\} \{\{([\s\S]*?)\}\}/.exec(TAB_MARKS_PY)?.[1] ?? ''
    const cur = Object.fromEntries(
      body
        .split(';')
        .map((line) => line.split(':').map((part) => part.trim()))
        .filter((pair) => pair.length === 2 && pair[0] !== 'content' && pair[0] !== 'background-color'),
    ) as Record<string, string>
    expect(Object.keys(cur).sort()).toEqual(['border-radius', 'display', 'flex', 'height', 'margin-left', 'vertical-align', 'width'])
    for (const [name, value] of Object.entries(cur)) expect({ [name]: dot[name] }).toEqual({ [name]: value })
    expect(dot.position).toBeUndefined()
    expect(dot.background).toBe('var(--capa-pending-mark)')
  })

  it('무리 테두리 없이 단추마다 1px 테두리를 겹쳐 잇고, 양 끝만 둥글며, 고른 단추는 청록 테두리 · 안쪽은 좌우 1rem · 높이는 작은 단추 높이 이름(틀 28 · iX 24 — 보드 NB-IX-HEIGHT 가)', () => {
    expect(rule(CSS, '.capa-segments').border).toBeUndefined()
    const button = rule(CSS, '.capa-segment')
    expect(button.padding).toBe('0 1rem')
    expect(button.height).toBe('var(--capa-control-h-sm)')
    expect(button.border).toBe('var(--capa-bar-outline-width) solid var(--capa-border)')
    expect(button['margin-left']).toBe('calc(-1 * var(--capa-bar-outline-width))')
    expect(rule(CSS, '.capa-segment:first-child')['border-radius']).toBe('var(--st-button-radius) 0 0 var(--st-button-radius)')
    expect(rule(CSS, '.capa-segment:last-child')['border-radius']).toBe('0 var(--st-button-radius) var(--st-button-radius) 0')
    expect(rule(CSS, '.capa-segment[data-active]')['border-color']).toBe('var(--st-primary-color)')
  })
})
