// Purpose: 고른 줄 띠 공용 부품(views-04) — 「고른 n줄」 · 동작 단추 · 「선택 풀기」, Esc 는 풀기, 꼴은 설비 마스터 띠(.eqm-band)와 같은 선언(최소 높이 42 · 2px 강조 테두리 · 단추 안 여백 0 12px).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SelectionBand } from './SelectionBand.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))
const read = (name: string) => fs.readFileSync(`${src}/${name}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

function decls(css: string, selector: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const match of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

afterEach(() => cleanup())

describe('고른 줄 띠', () => {
  it('고른 수 · 동작 단추 · 선택 풀기, Esc 는 풀기', () => {
    const onClear = vi.fn<() => void>()
    const view = render(
      <SelectionBand countText="고른 3줄" clearLabel="선택 풀기" onClear={onClear} dataKey="demo">
        <button type="button" className="capa-button">
          고른 줄 지우기
        </button>
      </SelectionBand>,
    )
    const band = view.getByTestId('capa-sel-band')
    expect(band.getAttribute('role')).toBe('toolbar')
    expect([...band.querySelectorAll('button')].map((node) => node.textContent)).toEqual(['고른 줄 지우기', '선택 풀기'])
    expect(band.querySelector('.capa-sel-band-count')?.textContent).toBe('고른 3줄')
    fireEvent.keyDown(band, { key: 'Escape' })
    expect(onClear).toHaveBeenCalledTimes(1)
    fireEvent.click(view.getByRole('button', { name: '선택 풀기' }))
    expect(onClear).toHaveBeenCalledTimes(2)
  })

  it('꼴은 설비 마스터 띠와 같은 선언(자리 칸 밖) — 최소 높이 · 테두리 · 바탕 · 단추 안 여백', () => {
    const band = decls(read('ui/selectionBand.css'), '.capa-sel-band')
    const master = decls(read('screens/available_equipment_status/master.css'), '.eqm-band')
    for (const name of ['min-height', 'border', 'border-radius', 'background', 'padding', 'gap', 'font-size']) expect([name, band[name]]).toEqual([name, master[name]])
    expect(decls(read('ui/selectionBand.css'), '.capa-sel-band .capa-button').padding).toBe(decls(read('screens/available_equipment_status/master.css'), '.eqm-band .capa-button').padding)
  })
})
