// Purpose: 시험 — 공정 Capa 상세 산출 근거 옆 판(개편 grid-26): 머리는 근거 제목(그 달) · ◀ ▶ 로 달 옮김, 본문은 근거 카드(① 소요 · ② 가용 · ③ 판정 — 서버 글 그대로) · 다음 화면, 화면은 공용 옆 판 그릇을 부르고 달 칸 누름이 접힌 옆 판을 편다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { EvidenceMonth } from './api.ts'
import { EvidenceBody, EvidenceHead } from './Evidence.tsx'

afterEach(cleanup)

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const INDEX = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/index.tsx`, 'utf8')

// 합성 근거(DEMO 값) — 26.03 달.
const MONTH = {
  heading: '산출 근거 · 26.03 · DEMO-공정 B',
  previous: '◀ 26.02',
  next: '26.04 ▶',
  cards: [
    { title: '① 소요', formula: '= 7.9 대', notes: ['DEMO-H8A 2.8'], reference: false },
    { title: '② 가용', formula: '= 6.0', notes: [], reference: false },
    { title: '③ 판정', formula: '확보율 = 76.0% → 부족', notes: [], reference: false },
  ],
  next_screens: { owned: null, mismatch: null, schedule: null },
} as unknown as EvidenceMonth

describe('산출 근거 옆 판', () => {
  it('머리 — 근거 제목(그 달) · ◀ ▶ 로 달 옮김', () => {
    const onStep = vi.fn<(step: 1 | -1) => void>()
    render(<EvidenceHead data={MONTH} onStep={onStep} />)
    expect(screen.getByText('산출 근거 · 26.03 · DEMO-공정 B')).toBeTruthy()
    fireEvent.click(screen.getByText('◀ 26.02'))
    fireEvent.click(screen.getByText('26.04 ▶'))
    expect(onStep.mock.calls.map(([step]) => step)).toEqual([-1, 1])
  })

  it('본문 — 근거 카드 ① · ② · ③ 서버 글 그대로', () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false, enabled: false } } })
    const { container } = render(
      <QueryClientProvider client={client}>
        <EvidenceBody month={202603} data={MONTH} search="" shorteningHelp={null} onGo={() => {}} onShortening={() => {}} onGap={() => {}} />
      </QueryClientProvider>,
    )
    const titles = [...container.querySelectorAll('.pcd-card h5')].map((title) => title.textContent)
    expect(titles).toEqual(['① 소요', '② 가용', '③ 판정'])
    expect(container.querySelector('[data-key=process_detail_evidence]')).not.toBeNull()
  })

  it('화면은 공용 옆 판 그릇을 부르고(캔버스는 왼쪽) 달 칸 누름 · ◀ ▶ 가 접힌 옆 판을 편다 — 640 쌓임', () => {
    expect(INDEX).toMatch(/<SidePane[\s\S]*?left=\{left\}[\s\S]*?head=\{<EvidenceHead/)
    expect(INDEX).toContain("const SIDE_STACK_MEDIA = '(max-width: 640px)'")
    expect(INDEX).toMatch(/onMonth=\{\(picked\) => \{[\s\S]*?unfoldSide\(\)/)
    expect(INDEX).not.toContain('<Evidence\n')
  })

  it('산출 근거 옆 판은 처음(이 브라우저에 기억 없음) 접혀 선다 — 펼친 뒤 접힘 · 폭은 기억(D3-Q5 줄 5 fold)', () => {
    expect(INDEX).toMatch(/useState\(\(\) => readSideHeld\(SIDE_STORE, true\)\.folded\)/)
    expect(INDEX).toMatch(/writeSideHeld\(SIDE_STORE, \{ \.\.\.readSideHeld\(SIDE_STORE, true\), folded: false \}\)/)
  })
})
