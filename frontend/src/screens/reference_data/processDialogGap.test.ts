// Purpose: 시험 — 조회 조건 「공정」 판의 단추 줄 · 찾기 칸 · 공정 알약 사이 틈이 같다(단추 아래 테두리가 찾기 칸에 붙지 않는다).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/reference.css`, 'utf8')

function px(selector: string, name: string): string | undefined {
  const at = CSS.indexOf(`\n${selector} {`)
  if (at < 0) return undefined
  return new RegExp(`\\s${name}:\\s*([^;]+);`).exec(CSS.slice(at, CSS.indexOf('}', at)))?.[1]
}

describe('「공정」 판 세로 틈', () => {
  it('단추 줄 아래 = 찾기 칸 아래(공정 알약 위)', () => {
    expect(px('.capa-process-tiles', 'margin-top')).toBe('10px')
    expect(px("[data-key='sidebar_process_dialog'] .capa-action-row", 'margin-bottom')).toBe(px('.capa-process-tiles', 'margin-top'))
  })
})
