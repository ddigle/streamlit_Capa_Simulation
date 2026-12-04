// Purpose: 시험 — 「저장 이력」 펼침(조회 조건 · 공통 저장)은 칸이 숨거나(<Activity hidden>) 걷히면 접히고, 고른 조회 조건 값은 남는다(지금 앱 — 다시 그린 st.expander 는 접힘).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { SCREEN } from './api.ts'
import { SaveHistory } from './SaveHistory.tsx'

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn(
      async () =>
        new Response(JSON.stringify({ data: { choices: [] }, alerts: [], versions: {} }), {
          status: 200,
          headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
        }),
    ),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function view(mode: 'visible' | 'hidden') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return (
    <QueryClientProvider client={client}>
      <Activity mode={mode}>
        <SaveHistory draftId="d1" />
      </Activity>
    </QueryClientProvider>
  )
}

describe('저장 이력 펼침', () => {
  it('다른 탭으로 숨으면 접히고 고른 조회 조건 값은 남는다', async () => {
    writeScreenValue(SCREEN, 'history.filtersOpen', true)
    writeScreenValue(SCREEN, 'history.commonOpen', true)
    writeScreenValue(SCREEN, 'history.filters', { 공정소분류: ['AVI'] })
    const shown = render(view('visible'))
    expect(readScreenValue(SCREEN, 'history.filtersOpen', false)).toBe(true)
    await act(async () => {
      shown.rerender(view('hidden'))
    })
    expect(readScreenValue(SCREEN, 'history.filtersOpen', true)).toBe(false)
    expect(readScreenValue(SCREEN, 'history.commonOpen', true)).toBe(false)
    expect(readScreenValue(SCREEN, 'history.filters', {})).toEqual({ 공정소분류: ['AVI'] })
  })
})
