// Purpose: 시험 — 공용 한 줄 값 띠(ui/ValueBand — D3-Q5 줄 1 다 · 줄 2): 칸마다 이름 · 값(서버 글 그대로) · 판정 낱말(「■ 부족」 — 네모는 꾸밈) · 알약 · 내역 ⓘ(글이 있을 때만), 작업 단추는 띠 오른쪽 끝, 띠 높이는 48px 이하.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { bandHelp, ValueBand } from './ValueBand.tsx'

afterEach(cleanup)

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/valueBand.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

function rule(selector: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const match of CSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

describe('한 줄 값 띠', () => {
  it('칸마다 이름 · 값 · 판정 낱말 · 알약 · 내역 ⓘ — 작업 단추는 오른쪽 끝', () => {
    const view = render(
      <ValueBand
        label="DEMO 요약"
        dataKey="demo_band"
        items={[
          { label: '최저 확보율', value: '76.0%', tone: 'critical', verdict: { text: '부족', tone: 'shortage' }, chip: '28.05', help: '앞 달 대비 ▼ −12.0%' },
          { label: '대책', value: '목표 충족' },
        ]}
        actions={<button type="button">내려받기</button>}
      />,
    )
    const band = view.container.querySelector('[data-key=demo_band]') as HTMLElement
    expect(band.getAttribute('aria-label')).toBe('DEMO 요약')
    const items = [...band.querySelectorAll('.capa-band-item')]
    expect(items.map((item) => item.querySelector('dt')?.textContent)).toEqual(['최저 확보율', '대책'])
    expect(items[0]?.getAttribute('data-tone')).toBe('critical')
    expect(items[0]?.querySelector('.capa-band-number')?.textContent).toBe('76.0%')
    expect(items[0]?.querySelector('.capa-band-verdict')?.textContent).toBe('■부족')
    expect(items[0]?.querySelector('.capa-band-verdict-mark')?.getAttribute('aria-hidden')).toBe('true')
    expect(items[0]?.querySelector('.capa-band-chip')?.textContent).toBe('28.05')
    expect(items[0]?.querySelector('button[aria-label="최저 확보율 내역"]')).not.toBeNull()
    expect(items[1]?.querySelector('button')).toBeNull()
    expect(band.lastElementChild?.className).toBe('capa-band-actions')
    expect(rule('.capa-band-actions')['margin-left']).toBe('auto')
  })

  it('띠는 한 줄 — 높이 48px 이하, 좁은 창에서는 칸이 내려앉는다', () => {
    expect(rule('.capa-band')['flex-wrap']).toBe('wrap')
    expect(Number.parseFloat(rule('.capa-band')['min-height'] ?? '99')).toBeLessThanOrEqual(48)
    expect(Number.parseFloat(rule('.capa-band-item')['min-height'] ?? '99')).toBeLessThanOrEqual(42)
  })

  it('내역 글은 받은 조각을 단락으로 잇고 빈 조각은 건너뛴다', () => {
    expect(bandHelp([null, ' 월 최대 −3대 ', '', '- 앞 달 대비 ▼ −12.0%'])).toBe('월 최대 −3대\n\n- 앞 달 대비 ▼ −12.0%')
    expect(bandHelp([null, ''])).toBeNull()
  })
})
