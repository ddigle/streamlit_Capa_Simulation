// Purpose: 시험 — 붙는 머리 줄 색(charts/figureHead)이 그림에 구운 팔레트 값(HEADER_BACKGROUND · TEXT · BORDER_STRONG · BORDER)을 그림 테마대로 싣고, 다시 세운 머리 줄 셋(HOME · 생산 계획 환산 · 공정 Capa 상세)의 CSS 가 그 이름을 읽는다.
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { figureHeadStyle, useFigureHeadStyle } from './figureHead.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/charts/'))
const css = (path: string) => fs.readFileSync(`${src}/${path}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

/** 선택자 규칙 몸(@ 묶음 밖 첫 것). */
function body(text: string, selector: string): string {
  return [...text.matchAll(/([^{}]+)\{([^{}]*)\}/g)].find((match) => (match[1] ?? '').trim() === selector)?.[2] ?? ''
}

function Shown() {
  return <div data-testid="head" style={useFigureHeadStyle()} />
}

afterEach(() => {
  cleanup()
  document.documentElement.removeAttribute('data-theme')
})

describe('붙는 머리 줄 색 = 그림 머리에 구운 값', () => {
  it('테마마다 파이썬 팔레트의 표 머리 바탕 · 글 · 바깥 선 · 칸 사이 선', () => {
    for (const theme of ['light', 'dark'] as const) {
      const palette = TOKENS.palettes[theme]
      expect(figureHeadStyle(theme)).toEqual({
        '--capa-figure-head-bg': palette.HEADER_BACKGROUND,
        '--capa-figure-head-ink': palette.TEXT,
        '--capa-figure-head-line': palette.BORDER_STRONG,
        '--capa-figure-head-grid': palette.BORDER,
      })
    }
  })

  it('그림 테마(<html data-theme>)를 바꾸면 새로고침 없이 따라간다', async () => {
    document.documentElement.setAttribute('data-theme', 'light')
    const view = render(<Shown />)
    const head = () => view.getByTestId('head').style.getPropertyValue('--capa-figure-head-bg')
    expect(head()).toBe(TOKENS.palettes.light.HEADER_BACKGROUND)
    await act(async () => {
      document.documentElement.setAttribute('data-theme', 'dark')
      await Promise.resolve()
    })
    expect(head()).toBe(TOKENS.palettes.dark.HEADER_BACKGROUND)
  })

  it('다시 세운 머리 줄 셋은 겉 층 이름 대신 이 이름을 읽는다(없으면 겉 층 이름)', () => {
    const sites = [
      ['screens/process_capa_detail/process_capa_detail.css', '.pcd-stuck'],
      ['screens/load_conversion/load_conversion.css', '.capa-split-head'],
      ['screens/home/home.css', '.capa-home-head'],
    ] as const
    for (const [path, selector] of sites) {
      const rule = body(css(path), selector)
      expect({ path, background: /background:\s*var\(--capa-figure-head-bg, var\(--capa-header-background\)\)/.test(rule) }).toEqual({ path, background: true })
      expect({ path, ink: /color:\s*var\(--capa-figure-head-ink, var\(--capa-text\)\)/.test(rule) }).toEqual({ path, ink: true })
      expect({ path, line: /border-top:[^;]*var\(--capa-figure-head-line, var\(--capa-border-strong\)\)/.test(rule) }).toEqual({ path, line: true })
    }
  })
})
