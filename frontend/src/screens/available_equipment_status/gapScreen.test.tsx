// Purpose: 시험 — 가용설비 화면째 「Static 대비 일정」 탭: 다른 화면에서 고른 공정 하나로 묻고(질의 process), 조회 조건 「공정」 줄이 출처를 달고 서며, 줄을 누르면 판이 떠 이 탭만 바꾸는 것.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appStore } from '../../state/app.ts'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { sharedProcessStore } from '../../state/sharedProcess.ts'
import { SCREEN } from './api.ts'
import AvailableEquipmentStatus from './index.tsx'

const OPTIONS = ['Saw', 'DA', 'Mold']
let asked: (string | null)[] = []

beforeEach(() => {
  asked = []
  sharedProcessStore.setState({ values: [], selected: [], origin: '', version: 0, labels: {}, drawn: {}, seen: {}, followed: {} })
  screenValues.setState({ values: {} })
  writeScreenValue(SCREEN, 'tab', 'summary')
  writeScreenValue(SCREEN, 'summaryTab', 'gap')
  appStore.setState({ revision: 'r1', period: [202611, 202701], resolved: true, screenConditions: {} })
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = new URL(String(input), 'http://x')
      const blocks: Record<string, unknown> = {}
      if (url.pathname.endsWith('/available-equipment/gap')) {
        const process = url.searchParams.get('process')
        asked.push(process)
        blocks[`${SCREEN}@Summary/gap.process`] = {
          slug: 'process',
          name: '공정',
          status: null,
          value: process ?? '전체 합계',
          pending: false,
          options: OPTIONS,
          texts: OPTIONS,
          selected: process === null ? [] : [process],
          whole: '전체 합계',
          from: '{origin} 에서',
        }
      }
      return new Response(JSON.stringify({ data: { blocks, meta: {} }, alerts: [], versions: {} }), {
        status: 200,
        headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
      })
    }),
  )
})

afterEach(() => {
  cleanup()
  document.body.replaceChildren()
  vi.unstubAllGlobals()
})

const row = () => appStore.getState().screenConditions[SCREEN]?.conditions.rows.find((item) => item.slug === 'process')

/** 사이드바 「공정」 칸(껍데기가 그리는 단추)을 누른다. */
function pressField() {
  const field = document.createElement('button')
  field.dataset.key = 'sidebar_process_field'
  document.body.append(field)
  fireEvent.click(field)
  field.remove()
}

describe('「Static 대비 일정」 탭 — 공용 공정 하나 받기', () => {
  it('그 공정으로 묻고 줄에 출처를 달며, 판에서 고른 공정은 이 탭만 바꾼다', async () => {
    act(() => sharedProcessStore.getState().publishFromHome(['Mold'], [...OPTIONS, 'PMC']))
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <AvailableEquipmentStatus />
      </QueryClientProvider>,
    )
    await waitFor(() => expect(row()).toMatchObject({ value: 'Mold', accent: true, status: { text: 'HOME 에서' } }))
    expect(asked.at(-1)).toBe('Mold')
    act(() => pressField())
    fireEvent.click(screen.getByRole('option', { name: /DA/ }))
    await waitFor(() => expect(row()).toMatchObject({ value: 'DA', accent: false, status: null }))
    expect(asked.at(-1)).toBe('DA')
    act(() => pressField())
    fireEvent.click(screen.getByRole('option', { name: /전체 합계/ }))
    // 처음 물은 「전체 합계」 답을 그대로 쓴다 — 다시 묻지 않을 수 있어 줄만 본다.
    await waitFor(() => expect(row()).toMatchObject({ value: '전체 합계' }))
    expect(sharedProcessStore.getState()).toMatchObject({ values: ['Mold'], origin: 'HOME' })
  })
})
