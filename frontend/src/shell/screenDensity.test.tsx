// Purpose: 화면 칸 여백 밀도가 원칙 문서 3장 화면 종류 표의 여백 열과 같고(보는 화면만 한 단계 덜), 화면 칸이 그 표지(data-density)를 단다 — 보드 MA-NUM ① 가.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { SCREENS } from '../router/links.gen.ts'
import { ScreenHost } from './ScreenHost.tsx'
import { screenDensity } from './screenDensity.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/shell/'))

/** 원칙 문서 3장 표 — 화면 이름(「 — 탭」 · 「(색인)」 꼬리를 뗀 앱 화면 제목) → 여백 열. */
function tableRows(): { name: string; margin: string }[] {
  const text = fs.readFileSync(`${repoRoot}/docs/design_principles.md`, 'utf8')
  const start = text.indexOf('## 3. 화면 종류 표')
  const end = text.indexOf('\n## ', start + 1)
  return text
    .slice(start, end)
    .split('\n')
    .filter((line) => /^\|\s*\d+\s*\|/.test(line))
    .map((line) => {
      const cells = line.split('|').map((cell) => cell.trim())
      const name = (cells[2] ?? '').split(' — ')[0]?.replace(/\(.*\)$/, '').trim() ?? ''
      return { name, margin: cells[4] ?? '' }
    })
}

afterEach(cleanup)

describe('화면 칸 여백 밀도', () => {
  it('원칙 문서 3장 표의 여백 열 그대로 — 「한 단계 덜」 은 view, 촘촘 · 표에 없는 화면은 work', () => {
    const rows = tableRows()
    expect(rows.length).toBeGreaterThan(0)
    const titles = new Map<string, string>(SCREENS.map((item) => [item.title, item.id]))
    // 앱 화면 제목이 아닌 줄(자리 상자 · 입장 · 틀 · 팝업 · 사이드바)은 촘촘이나 규칙 밖이다 — 「한 단계 덜」 줄은 모두 화면 제목에 닿는다.
    expect(rows.filter((row) => !titles.has(row.name) && row.margin.startsWith('한 단계 덜'))).toEqual([])
    const want = new Map<string, Set<string>>()
    for (const row of rows) {
      const id = titles.get(row.name)
      if (!id) continue
      want.set(id, (want.get(id) ?? new Set()).add(row.margin.startsWith('한 단계 덜') ? 'view' : 'work'))
    }
    // 한 화면 안에서는 탭 · 모드가 달라도 한 값.
    expect([...want].filter(([, steps]) => steps.size !== 1)).toEqual([])
    const expected = Object.fromEntries(SCREENS.map((item) => [item.id, [...(want.get(item.id) ?? ['work'])][0]]))
    const actual = Object.fromEntries(SCREENS.map((item) => [item.id, screenDensity(item.id)]))
    expect(actual).toEqual(expected)
    expect(Object.values(actual).filter((step) => step === 'view').length).toBeGreaterThan(0)
  })

  it('화면 칸이 제 밀도 표지를 단다', () => {
    const client = new QueryClient()
    render(
      <QueryClientProvider client={client}>
        <ScreenHost tabKey="home" label="HOME" active>
          <p>본문</p>
        </ScreenHost>
        <ScreenHost tabKey="reference_data" label="기준 정보" active={false}>
          <p>본문</p>
        </ScreenHost>
      </QueryClientProvider>,
    )
    expect(screen.getByTestId('capa-screen-home').dataset.density).toBe('view')
    expect(screen.getByTestId('capa-screen-reference_data').dataset.density).toBe('work')
  })
})
