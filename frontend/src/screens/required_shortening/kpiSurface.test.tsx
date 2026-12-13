// Purpose: 시험 — 필요 단축 일정 요약 넷 · 작업 단추는 한 줄 값 띠(D3-Q5 줄 2 move · 줄 3 move — UI-LAY-13 · UI-TXT-04 · UI-LAY-11): 띠 칸은 이름 · 값만(서버 글 그대로), 내려받기 ▾ · 기준선 저장 ▾ · 지우기는 띠 오른쪽 끝, 「Static 역산 가용(환산) · 오늘 …」 글은 계획 · LOB 요약 제목 줄 끝 작은 글(요약이 없는 회차만 띠 끝 — 두 번 서지 않음), 띠 바탕은 surface 토큰(어두운 테마에서 페이지보다 밝은 칸).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render, waitFor } from '@testing-library/react'
import { createElement } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CardSlotContext } from '../../shell/slots.tsx'
import { appStore } from '../../state/app.ts'
import { screenValues } from '../../state/screenValues.ts'
import RequiredShortening from './index.tsx'
import { Lob } from './parts.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/screens/'))
const SHORTENING_CSS = fs.readFileSync(`${repoRoot}/frontend/src/screens/required_shortening/shortening.css`, 'utf8')
const BAND_CSS = fs.readFileSync(`${repoRoot}/frontend/src/ui/valueBand.css`, 'utf8')
const INDEX = fs.readFileSync(`${repoRoot}/frontend/src/screens/required_shortening/index.tsx`, 'utf8')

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

beforeEach(() => {
  screenValues.setState({ values: {} })
})

afterEach(() => {
  cleanup()
  document.body.innerHTML = ''
  vi.unstubAllGlobals()
})

const BASIS = 'Static 역산 가용(환산) · 오늘 2026-12-13'

/** 화면 한 회차 — 요약 넷 · 내려받기 · 기준 값 글이 오고, `lob` 이면 계획 · LOB 요약도 온다(값 띠 끝 단추 칸은 내려받기 덩이가 있을 때만 선다). */
async function mountScreen(lob: boolean): Promise<HTMLElement> {
  const blocks: Record<string, unknown> = {
    'required_shortening/title': { items: ['필요 단축 일정'] },
    'required_shortening/kpis': { items: [{ label: '부족 공정', value: '2' }] },
    'required_shortening/downloads': { label: '내려받기', items: [{ key: 'xlsx', label: 'Excel', fileName: 'demo.xlsx' }] },
    'required_shortening/basis': { text: BASIS },
  }
  if (lob) blocks['required_shortening/lob'] = { title: '계획 · LOB 요약', months: ['26.11'], rows: [], error: null }
  vi.stubGlobal(
    'fetch',
    vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(() =>
      Promise.resolve(
        new Response(JSON.stringify({ data: { blocks, meta: { revision: 'r1', level: 1.1, basis: 'Static', months: [] } }, alerts: [], versions: {} }), {
          status: 200,
          headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
        }),
      ),
    ),
  )
  act(() => appStore.getState().resolve('r1', [202611, 202701]))
  const slot = document.createElement('div')
  document.body.appendChild(slot)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      {createElement(CardSlotContext.Provider, { value: slot }, <RequiredShortening />)}
    </QueryClientProvider>,
  )
  return waitFor(() => {
    const band = view.container.querySelector<HTMLElement>('[data-key="shk-band"]')
    expect(band?.textContent).toContain('내려받기')
    return band as HTMLElement
  })
}

describe('필요 단축 요약 값 띠', () => {
  it('요약 넷과 작업 단추는 값 띠 하나 — 옛 KPI 카드 줄 · 작업 줄은 서지 않는다', () => {
    const band = INDEX.slice(INDEX.indexOf('<ValueBand'), INDEX.indexOf('{progressNote ?'))
    expect(band).toContain('items={kpis?.items ?? []}')
    expect(band).toContain('<Downloads')
    expect(band).toContain('<BaselineSave')
    expect(band).toContain('<BaselineDelete')
    expect(INDEX).not.toContain('<Kpis')
    expect(INDEX).not.toContain('data-key="shk-toolbar"')
    // 다시 읽는 동안 단추는 진하고(지금 앱은 그 줄을 계산 앞에 다시 그림) 값만 흐린다.
    expect(INDEX).toMatch(/className="shk-band capa-stale-keep"[\s\S]*?stale=\{staleMark\(view\)\}/)
  })

  it('기준 값 글은 계획 · LOB 요약 제목 줄 끝 작은 글이다', () => {
    const view = render(<Lob lob={{ title: '계획 · LOB 요약', months: ['26.11'], rows: [], error: null }} basis="Static 역산 가용(환산) · 오늘 2026-12-13" />)
    const row = view.container.querySelector('.shk-title-row') as HTMLElement
    expect(row.querySelector('h2')?.textContent).toBe('계획 · LOB 요약')
    expect(row.lastElementChild?.className).toBe('shk-basis')
    expect(row.lastElementChild?.textContent).toBe('Static 역산 가용(환산) · 오늘 2026-12-13')
    expect(INDEX).toContain('<Lob lob={lob} basis={basis?.text ?? null} />')
  })

  it('계획 · LOB 요약이 오는 회차는 기준 값 글이 그 제목 줄 끝 한 곳뿐 — 값 띠 끝에는 서지 않는다', async () => {
    const band = await mountScreen(true)
    expect(band.querySelectorAll('.shk-basis')).toHaveLength(0)
    const shown = [...document.querySelectorAll('.shk-basis')]
    expect(shown.map((item) => [item.textContent, item.parentElement?.className])).toEqual([[BASIS, 'shk-title-row']])
  })

  it('계획 · LOB 요약이 없는 회차는 기준 값 글이 값 띠 끝에 선다', async () => {
    const band = await mountScreen(false)
    expect([...band.querySelectorAll('.shk-basis')].map((item) => item.textContent)).toEqual([BASIS])
    expect(document.querySelectorAll('.shk-basis')).toHaveLength(1)
  })

  it('띠 바탕은 surface 토큰 — 옛 요약 칸 규칙은 걷었다', () => {
    expect(rule(BAND_CSS, '.capa-band').background).toBe('var(--capa-surface)')
    expect(rule(SHORTENING_CSS, '.shk-kpis > .capa-metric')).toEqual({})
    expect(rule(SHORTENING_CSS, '.shk-title-row').display).toBe('flex')
  })
})
