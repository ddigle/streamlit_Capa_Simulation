// Purpose: 시험 — 읽기 표 칸 안 막대의 판정 세 구간 띠 · 확보 기준 표지(개편 views-32 · static-bar-band (가)): 띠 경계는 서버가 줄마다 실은 그 달 판정 경계 자리, 띠 색은 판정 토큰 옅은 색(새 색 없음), 값 글자 · 막대 끝은 그대로, 띠를 싣지 않은 표는 지금 꼴.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { TableBlock } from '../api/types.ts'
import { DataTable } from './DataTable.tsx'

afterEach(cleanup)

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/ui/'))}/styles/screens.css`, 'utf8')

function rule(selector: string): Record<string, string> {
  const text = CSS.replace(/\/\*[\s\S]*?\*\//g, '')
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

// 합성 Static Capa 경고 표 두 줄 — DEMO-공정 E 87.50%(28.04 — 확보 110 · 경고 100), DEMO-공정 C 95.00%(28.02 — 달별 기준 120 · 105).
function table(bands?: [number, number][]): TableBlock {
  return {
    columns: [
      { name: '공정', label: '공정', kind: 'process', align: 'left' },
      { name: '확보율', label: '확보율', kind: 'percent', align: 'right' },
    ],
    rows: [
      [
        { value: 'DEMO-공정 E', text: 'DEMO-공정 E' },
        { value: 0.875, text: '87.50%' },
      ],
      [
        { value: 'DEMO-공정 C', text: 'DEMO-공정 C' },
        { value: 0.95, text: '95.00%' },
      ],
    ],
    bar: { column: '확보율', min: 0, max: 1.2, tone: 'shortage', ...(bands ? { bands } : {}) },
    height: 'content',
  }
}

describe('칸 안 막대 — 판정 세 구간 띠 + 확보 기준 표지', () => {
  it('87.50% 막대 끝이 부족 띠 안에 서고 확보 기준 표지까지 거리가 보인다 · 글자는 그대로', () => {
    const view = render(<DataTable screen="static_capa" name="warning_shortfalls" table={table([[0.995, 1.095], [1.045, 1.195]])} />)
    const cell = view.container.querySelectorAll('td.capa-bar-cell')[0] as HTMLElement
    const bands = [...cell.querySelectorAll<HTMLElement>('.capa-bar-band')]
    expect(bands.map((band) => band.dataset.band)).toEqual(['shortage', 'warning', 'secure'])
    const warnAt = (0.995 / 1.2) * 100
    const secureAt = (1.095 / 1.2) * 100
    expect(bands[0]?.style.width).toBe(`${warnAt.toFixed(2)}%`)
    expect(bands[1]?.style.left).toBe(`${warnAt.toFixed(2)}%`)
    expect(bands[2]?.style.left).toBe(`${secureAt.toFixed(2)}%`)
    const fill = Number.parseFloat((cell.querySelector('.capa-bar-fill') as HTMLElement).style.width)
    expect(fill).toBeLessThan(warnAt)
    const mark = cell.querySelector('.capa-bar-mark') as HTMLElement
    expect(Number.parseFloat(mark.style.left) - fill).toBeGreaterThan(10)
    expect(cell.querySelector('.capa-bar-text')?.textContent).toBe('87.50%')
  })

  it('기준이 다른 달의 줄은 그 달 경계를 따른다(서버가 줄마다 실은 자리)', () => {
    const view = render(<DataTable screen="static_capa" name="warning_shortfalls" table={table([[0.995, 1.095], [1.045, 1.195]])} />)
    const second = view.container.querySelectorAll('td.capa-bar-cell')[1] as HTMLElement
    expect((second.querySelector('[data-band=secure]') as HTMLElement).style.left).toBe(`${((1.195 / 1.2) * 100).toFixed(2)}%`)
    expect((second.querySelector('.capa-bar-mark') as HTMLElement).style.left).toBe(`${((1.195 / 1.2) * 100).toFixed(2)}%`)
  })

  it('띠 색은 판정 토큰의 옅은 색이다 — 새 판정 색 없음, 부족이 가장 짙고 확보가 가장 옅음', () => {
    const share = (band: string, token: string) => {
      const match = new RegExp(`color-mix\\(in srgb, var\\(--capa-status-${token}\\) (\\d+)%, var\\(--capa-surface\\)\\)`).exec(rule(`.capa-bar-band[data-band='${band}']`).background ?? '')
      return Number(match?.[1])
    }
    const shortage = share('shortage', 'shortage')
    const warning = share('warning', 'warning')
    const secure = share('secure', 'secure')
    expect(shortage).toBeGreaterThan(warning)
    expect(warning).toBeGreaterThan(secure)
    expect(secure).toBeGreaterThan(0)
  })

  it('띠를 싣지 않은 표는 지금 꼴 그대로(한 tone 막대만)', () => {
    const view = render(<DataTable screen="x" name="plain" table={table()} />)
    const cell = view.container.querySelector('td.capa-bar-cell') as HTMLElement
    expect(cell.querySelector('.capa-bar-band')).toBeNull()
    expect(cell.querySelector('.capa-bar-mark')).toBeNull()
    expect(cell.querySelector('.capa-bar')?.hasAttribute('data-banded')).toBe(false)
  })
})
