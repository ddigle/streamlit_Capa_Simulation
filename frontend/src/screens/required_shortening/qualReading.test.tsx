// Purpose: 「Qual 마감 계산기」 — 입력을 바꿔 다시 계산하는 동안 결과 칸과 「지금 값은 예시입니다」 표지만 흐리고 입력 칸은 진하다(지금 앱 낡음 — 계산 뒤에 그리는 칸).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { QualDialog } from './qual.tsx'

const FIELD = { label: '칸', help: null }
const STATE = { cutoff: 20, year: 2027, base: 18, today: '2026-12-04', months: Array.from({ length: 12 }, () => ({ target: 18, units: '' })) }
const ANSWER = {
  state: STATE,
  notice: null,
  blocks: { 'required_shortening/qual.example': { items: ['예시'] } },
  texts: {
    intro: '계산기',
    fields: { cutoff: FIELD, year: FIELD, base: FIELD, today: FIELD, target: FIELD, units: FIELD },
    paste: { title: '붙여넣기', label: '글', help: '', apply: '넣기' },
    reset: '예시로 되돌리기',
    clear: '모두 비우기',
    exampleBadge: '지금 값은 예시입니다',
    headings: { inputs: '입력', results: '결과', units: '호기', checks: '월 점검' },
    limits: { cutoff: [1, 31], year: [2000, 2100], today: ['2000-01-01', '2100-12-31'] },
  },
}

function envelope(data: unknown): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

beforeAll(() => {
  // jsdom 에는 모달 여는 함수가 없다 — 열림 속성만 세운다.
  HTMLDialogElement.prototype.showModal ??= function showModal(this: HTMLDialogElement) {
    this.open = true
  }
  HTMLDialogElement.prototype.close ??= function close(this: HTMLDialogElement) {
    this.open = false
  }
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('Qual 마감 계산기 다시 계산', () => {
  it('계산하는 동안 결과 칸 · 예시 표지에 흐림 표지, 입력 칸은 없음', async () => {
    screenValues.setState({ values: {} })
    let release: (response: Response) => void = () => {}
    let computes = 0
    vi.stubGlobal(
      'fetch',
      vi.fn((_input: RequestInfo | URL, init?: RequestInit) => {
        if ((init?.method ?? 'GET') === 'POST') {
          computes += 1
          if (computes > 1) return new Promise<Response>((resolve) => (release = resolve))
        }
        return Promise.resolve(envelope(ANSWER))
      }),
    )
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const view = render(
      <QueryClientProvider client={client}>
        <QualDialog open title="Qual 마감 계산기" icon="calculate" onClose={() => {}} />
      </QueryClientProvider>,
    )
    const mark = (selector: string) => view.container.ownerDocument.querySelector(selector)?.getAttribute('data-stale') ?? null
    act(() => writeScreenValue('required_shortening', 'qual', STATE))
    await waitFor(() => expect(view.container.ownerDocument.querySelector('.qcalc-example')).not.toBeNull())
    await waitFor(() => expect(mark('[data-key=equipment_qualcalc_results_box]')).toBeNull())
    act(() => writeScreenValue('required_shortening', 'qual', { ...STATE, cutoff: 7 }))
    await waitFor(() => expect(mark('[data-key=equipment_qualcalc_results_box]')).toBe('true'))
    expect(mark('.qcalc-example')).toBe('true')
    expect(mark('[data-key=equipment_qualcalc_inputs_box]')).toBeNull()
    await act(async () => release(envelope(ANSWER)))
    await waitFor(() => expect(mark('.qcalc-example')).toBeNull())
  })
})
