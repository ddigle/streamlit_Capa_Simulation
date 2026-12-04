// Purpose: 시험 — 표준 목표가 공정 선택지 전에 멈춘 회차(ST-20)는 결과 상자 없이 「데이터 Error」 마크만 본문에 세운다(지금 render_data_error — 결과 상자를 짓기 전 멈춤).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appStore } from '../../state/app.ts'
import { readScreenValue } from '../../state/screenValues.ts'
import StandardTarget from './index.tsx'

const ERROR = { message: '시뮬레이션 DB 를 열지 못했습니다.', code: 'ST-20', mark: '데이터 Error', next: 'Alarm 확인 필요' }

let extra: Record<string, unknown> = {}

function reply(view: Record<string, unknown>): Response {
  const body = {
    blocks: { 'standard_target_capa/error': ERROR, 'standard_target_capa/alerts': { items: [] }, ...extra },
    view,
    meta: {},
  }
  return new Response(JSON.stringify({ data: body, alerts: [], versions: {} }), {
    status: 200,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

let view: Record<string, unknown> = {}

beforeEach(() => {
  extra = {}
  appStore.setState({ revision: 'r1', period: [202601, 202612], resolved: true })
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => reply(view)),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <StandardTarget />
    </QueryClientProvider>,
  )
}

describe('멈춘 회차의 「데이터 Error」 마크 자리', () => {
  it('표시 항목 줄 전에 멈추면 결과 상자(테두리 · 안쪽 16px)를 짓지 않고 마크만 선다', async () => {
    view = { body: { kind: 'error' } }
    const shown = mount()
    await waitFor(() => expect(shown.container.querySelector('[data-key="capa-data-error-mark"]')).not.toBeNull())
    expect(shown.container.querySelector('[data-testid="stc-result"]')).toBeNull()
  })

  it('표시 항목 줄이 선 뒤 멈추면 결과 상자는 그 줄만 들고, 마크는 상자 밖 아래에 선다', async () => {
    view = {
      body: { kind: 'error' },
      output: { label: '표시 항목', options: ['가용대수', '로직 분석'], value: '가용대수', help: null },
    }
    const shown = mount()
    await waitFor(() => expect(shown.container.querySelector('[data-key="capa-data-error-mark"]')).not.toBeNull())
    const box = shown.container.querySelector('[data-testid="stc-result"]')
    expect(box).not.toBeNull()
    expect(box?.querySelector('[data-key="capa-data-error-mark"]')).toBeNull()
  })
})

describe('「예외 처리 공정」 펼침', () => {
  it('화면이 숨으면(다른 화면 — Activity hidden) 접힌다 — 지금 키 없는 st.expander 는 다른 화면에 다녀오면 새로 서 접힌 채', async () => {
    view = { body: { kind: 'error' }, exceptions: { label: '예외 처리 공정' } }
    extra = { 'standard_target_capa/exceptions': { columns: [{ name: '공정', label: '공정' }], rows: [['Mold']] } }
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const tree = (mode: 'visible' | 'hidden') => (
      <QueryClientProvider client={client}>
        <Activity mode={mode}>
          <StandardTarget />
        </Activity>
      </QueryClientProvider>
    )
    const shown = render(tree('visible'))
    const head = await waitFor(() => {
      const button = shown.container.querySelector('[data-testid=stc-exceptions] button[aria-expanded]')
      expect(button).not.toBeNull()
      return button as HTMLButtonElement
    })
    fireEvent.click(head)
    expect(readScreenValue('standard_target_capa', 'exceptions.open', false)).toBe(true)
    await act(async () => shown.rerender(tree('hidden')))
    expect(readScreenValue('standard_target_capa', 'exceptions.open', true)).toBe(false)
  })
})
