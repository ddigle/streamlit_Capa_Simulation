// Purpose: Space 저장 줄 → 다음 칸(도면 · 알림 줄)은 지금 Streamlit 블록 간격 14px(1rem)에 못박혀 덩이 사이 이름(밀도 값 — iX 촘촘 8)을 따르지 않는다(검토 R4).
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

describe('Space 저장 줄 → 도면', () => {
  it('화면 칸 사이 0.5rem 에 모자란 몫을 1rem 기준으로 못박는다', () => {
    expect(declarations(read('screens/space_status/space_status.css'), '.st-widgets .capa-space-screen > .capa-space-unsaved')).toBe('margin-bottom: calc(1rem - 0.5rem);')
    expect(declarations(read('space/island.css'), '.capa-space-screen')).toContain('gap: 0.5rem;')
  })
})
