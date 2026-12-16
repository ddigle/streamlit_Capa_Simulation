// Purpose: 시험 — 「가용설비 설정」 팝업이 처음 받는 동안만 공용 뼈대를 세운다 — 답이 오면 제목 · 표, 못 받으면 실패 글이고 뼈대는 남지 않는다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import type { CutoffPayload } from './api.ts'
import { CutoffDialog } from './CutoffDialog.tsx'
import { TEXT } from './text.ts'

const PAYLOAD: CutoffPayload = {
  title: '가용설비 설정',
  help: '도움말',
  heading: '#### :material/schedule: 공정별 Cut-off',
  save_help: '저장 풍선',
  fill_help: '채우기 풍선',
  rows: [{ 공정: 'AVI', Cutoff일수: 20.8, 비고: 'DEMO 기준' }],
  fingerprint: 'fp',
  missing: [],
  processes: ['AVI'],
  locked: null,
  can_save: true,
  labels: {},
  filter_labels: {},
  missing_text: null,
  csv: null,
}

const HEADERS = { 'Content-Type': 'application/json', 'X-Capa-Api': '1' }

beforeAll(() => {
  // happy-dom 의 <dialog> 는 showModal 이 없을 수 있다 — 열림 표지만 세운다.
  const proto = HTMLDialogElement.prototype as unknown as { showModal?: () => void; close?: () => void }
  if (!proto.showModal) proto.showModal = function (this: HTMLDialogElement) { this.setAttribute('open', '') }
  if (!proto.close) proto.close = function (this: HTMLDialogElement) { this.removeAttribute('open') }
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

/** 답을 붙잡은 채 팝업을 연다 — 돌려준 함수로 답을 보낸다. */
function held() {
  let answer: (response: Response) => void = () => undefined
  vi.stubGlobal(
    'fetch',
    vi.fn(() => new Promise<Response>((resolve) => (answer = resolve))),
  )
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <CutoffDialog open onClose={vi.fn<() => void>()} />
    </QueryClientProvider>,
  )
  return (response: Response) => answer(response)
}

const bones = () => document.querySelectorAll('.kit-loading').length

describe('가용설비 설정 팝업 — 처음 받는 동안', () => {
  it('받는 동안은 뼈대, 답이 오면 뼈대 대신 제목 · 표다', async () => {
    const answer = held()
    expect(bones()).toBe(1)
    expect(document.querySelector('.eq-heading')).toBeNull()
    answer(new Response(JSON.stringify({ data: PAYLOAD, alerts: [], versions: {} }), { status: 200, headers: HEADERS }))
    await waitFor(() => expect(document.querySelector('[data-testid="equipment_cutoff_table"]')).not.toBeNull())
    expect(bones()).toBe(0)
    expect(document.querySelector('.eq-heading')?.textContent).toContain('공정별 Cut-off')
  })

  it('못 받으면 뼈대 없이 실패 글이다', async () => {
    const answer = held()
    expect(bones()).toBe(1)
    answer(new Response(JSON.stringify({ data: null, alerts: [], versions: {}, error: 'broken', message: '못 읽음' }), { status: 500, headers: HEADERS }))
    await waitFor(() => expect(document.querySelector('.eq-error')?.textContent).toBe(TEXT.failed))
    expect(bones()).toBe(0)
  })
})
