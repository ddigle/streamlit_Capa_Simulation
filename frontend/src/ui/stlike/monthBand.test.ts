// Purpose: 시험 — 조회기간 달 판 띠가 줄 끝(1 · 3 · 4 · 6 … 월)에서 둥글게 끊긴다 — <fieldset> 맨 앞 <legend> 에 밀리지 않게 칸 단추끼리 센다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const css = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/monthRange.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
const tsx = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/MonthRangePicker.tsx`, 'utf8')

describe('달 판 띠 둥글기', () => {
  it('줄 첫 칸 · 끝 칸은 nth-of-type(3n + 1) · (3n) — 판 맨 앞 legend 를 세지 않는다', () => {
    expect(tsx).toContain('<legend')
    expect(css).toContain('.capa-month-cell.is-band:nth-of-type(3n + 1)')
    expect(css).toContain('.capa-month-cell.is-band:nth-of-type(3n)')
    expect(css).not.toMatch(/is-band:nth-child/)
  })
})
