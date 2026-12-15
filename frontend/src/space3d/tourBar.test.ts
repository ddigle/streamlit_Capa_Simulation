// Purpose: 시험 — 3D 순회 띠 폭 한 벌(space3d.css): 띠 폭은 글과 상관없이 발치 폭 상한이고 남는 폭을 설비명 칸이 쓴다 — 설비명 · 「없음 n대」 가 바뀌어도 단추 자리가 움직이지 않는다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const css = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/space3d.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

/** 고른 이름이 든 규칙들의 값(뒤 규칙이 이긴다). */
function rule(selector: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const match of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').some((part) => part.trim() === selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

describe('3D 순회 띠 폭', () => {
  it('띠는 발치 폭 상한만큼 늘 같은 폭이고 좁은 칸에서는 발치를 넘지 않는다', () => {
    const bar = rule('.capa-space3d-tour')
    const limit = /min\((\d+px),/.exec(rule('.capa-space3d-foot')['max-width'] ?? '')?.[1]
    expect(limit).toBe('410px')
    expect([bar['width'], bar['max-width'], bar['box-sizing'], bar['flex-wrap']]).toEqual([limit, '100%', 'border-box', 'nowrap'])
  })

  it('남는 폭은 설비명 칸이 모두 쓰고 단추 폭은 줄지도 늘지도 않는다', () => {
    expect([rule('.capa-space3d-tour-at')['flex'], rule('.capa-space3d-tour-at')['min-width']]).toEqual(['1 1 0', '0'])
    expect(rule('.capa-space3d-tour > .stl-tipwrap')['flex']).toBe('none')
  })
})
