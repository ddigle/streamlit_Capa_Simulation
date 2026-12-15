// Purpose: 시험 — stlike 칸 이름표와 칸 사이 틈이 칸(.stl-field gap)과 고르기 줄(fieldset 이름표 margin-bottom)에서 같다 — 같은 줄에 선 이름표가 어긋나지 않는다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/stlike.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

function value(selector: string, name: string): string | undefined {
  const at = CSS.indexOf(`\n${selector} {`)
  if (at < 0) return undefined
  const body = CSS.slice(CSS.indexOf('{', at) + 1, CSS.indexOf('}', at))
  return new RegExp(`(?:^|;)\\s*${name}:\\s*([^;]+);`).exec(body)?.[1]?.trim()
}

describe('stlike 칸 이름표 틈', () => {
  it('고르기 줄 이름표(legend)는 칸 사이 틈을 받지 않으므로 같은 값을 아래 여백으로 갖는다', () => {
    expect(value('.stl-field', 'gap')).toBe('4px')
    expect(value('.stl-fieldset > .stl-label', 'margin-bottom')).toBe(value('.stl-field', 'gap'))
  })
})
