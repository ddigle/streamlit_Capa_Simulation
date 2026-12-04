// Purpose: 시험 — 지표 카드(.capa-metric)와 결과 상자(.capa-result-box)가 지금 st.metric(border=True) · st.container(border=True) 잰 꼴(바탕 없음 · 안쪽 calc(1rem - 1px) · 줄 높이)과 같다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/styles/'))
const CSS = fs.readFileSync(`${repoRoot}/frontend/src/styles/screens.css`, 'utf8')
const STATUS_METRIC_PY = fs.readFileSync(`${repoRoot}/src/capa_simulation/components/status_metric.py`, 'utf8')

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

describe('지표 카드 · 결과 상자 — 지금 st.metric(border=True) 꼴', () => {
  it('바탕이 없다(페이지 바탕이 비친다 — 지금 stMetric · 테두리 칸은 투명)', () => {
    expect(rule(CSS, '.capa-metric').background).toBe('transparent')
    expect(rule(CSS, '.capa-result-box').background).toBe('transparent')
  })

  it('안쪽은 calc(1rem - 테두리)이고 border-box 라 상태색 띠(4px)가 있어도 카드 폭이 같다', () => {
    const card = rule(CSS, '.capa-metric')
    expect(card.padding).toBe('calc(1rem - var(--capa-bar-outline-width))')
    expect(card['box-sizing']).toBe('border-box')
    expect(rule(CSS, '.capa-result-box').padding).toBe('calc(1rem - var(--capa-bar-outline-width))')
  })

  it('상태색 띠는 테두리 1px + 안 그림자 3px 이고 안 칸을 3px 민다 — 띠가 flex 바탕 크기를 키우지 않아 띠 있는 카드도 같은 폭', () => {
    const stripe = rule(CSS, '.capa-metric[data-tone=\'critical\']')
    expect(stripe['border-left-color']).toBe('var(--capa-metric-stripe)')
    expect(stripe['box-shadow']).toBe('inset 3px 0 0 var(--capa-metric-stripe)')
    expect(stripe['border-left']).toBeUndefined()
    expect(rule(CSS, '.capa-metric[data-tone=\'critical\'] > *')['margin-left']).toBe('3px')
  })

  it('값 · 회색 줄의 줄 높이는 지금 status_metric 의 VALUE_LINE_HEIGHT · DELTA_LINE_HEIGHT 이다', () => {
    const value = /^VALUE_LINE_HEIGHT = ([\d.]+)$/m.exec(STATUS_METRIC_PY)?.[1]
    const delta = /^DELTA_LINE_HEIGHT = ([\d.]+)$/m.exec(STATUS_METRIC_PY)?.[1]
    expect(rule(CSS, '.capa-metric-value')['line-height']).toBe(value)
    expect(rule(CSS, '.capa-metric-value ~ .capa-metric-note')['line-height']).toBe(delta)
    expect(rule(CSS, '.capa-metric-value')['padding-bottom']).toBe('0.25rem')
    expect(rule(CSS, '.capa-metric-label')['min-height']).toBe('1.5rem')
  })
})
