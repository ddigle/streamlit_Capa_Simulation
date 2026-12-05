// Purpose: 시험 — st.dialog 꼴 팝업 닫기 × 가 지금 Streamlit 그림(10px 판 · 획 2 · 둥근 끝)이고, 제목 바로 아래 점선 자리는 지금 제목 → 자리 간격(32.2px)으로 2.2px 당긴다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { Dialog } from './stlike.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const ui = here.slice(0, here.lastIndexOf('/stlike/'))

afterEach(() => cleanup())

describe('st.dialog 꼴 닫기 · 제목 아래 자리', () => {
  it('닫기 × 는 아이콘 글꼴이 아니라 지금 번들 그림 — 10 × 10 · 경로 · 획 2 · 둥근 끝', () => {
    render(
      <Dialog title="데모" open onClose={() => undefined}>
        <p>본문</p>
      </Dialog>,
    )
    const close = document.querySelector('.stl-dialog-close') as HTMLElement
    expect(close.querySelector('.capa-icon')).toBeNull()
    const path = close.querySelector('svg.stl-dialog-x path') as SVGPathElement
    expect(close.querySelector('svg')?.getAttribute('viewBox')).toBe('0 0 10 10')
    expect(path.getAttribute('d')).toBe('M9 1L5 5M1 9L5 5M5 5L1 1M5 5L9 9')
    expect(path.getAttribute('stroke-width')).toBe('2')
    expect(path.getAttribute('stroke-linecap')).toBe('round')
  })

  it('공용 Heading 바로 뒤 점선 자리는 위로 2.2px(제목 글자 → 자리 34.4 → 32.2)', () => {
    const css = fs.readFileSync(`${ui}/controls.css`, 'utf8')
    expect(css).toMatch(/\.st-heading \+ \.st-slot \{\s*margin-top: -2\.2px;\s*\}/)
  })
})
