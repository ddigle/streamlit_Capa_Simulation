// Purpose: 시험 — Admin 「공지」 빈 글 「보내기」 가 200 + refused 로 와도 지금 화면처럼 글 상자 아래 거절 상자만 세우고(확인 팝업 없음) 봉투의 새 기본값(renewed)을 끝 시각 칸에 심는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Blocks } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { NoticeTab } from './tabs.tsx'

const BLANK = '공지 글을 적으세요.'
const BLOCKS: Blocks = {
  'admin_area/notice': {
    standing: null,
    default_until: '11:00',
    default_seed: '2026-11-17T11:00:00+09:00',
    now: '2026-11-17T10:00:00+09:00',
    limit: 200,
    step_minutes: 10,
    text_label: '공지 글',
    until_label: '끝 시각',
    send: '보내기',
    withdraw: '거두기',
    confirm_title: '공지 보내기',
    cancel: '취소',
  },
}

function reply(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

const fetchMock = vi.fn<() => Promise<Response>>(async () =>
  reply({
    data: {
      saved: false,
      message: BLANK,
      level: 'error',
      refused: { code: 'invalid', message: BLANK, status: 422 },
      renewed: { until: '15:00', seed: '2026-11-17T15:00:00+09:00' },
    },
    alerts: [],
    versions: {},
  }),
)

beforeEach(() => {
  alertsStore.setState({ rows: [], toasts: [] })
  fetchMock.mockClear()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('Admin 「공지」 빈 글 거절', () => {
  it('200 + refused 는 글 상자 아래 거절 상자 · 확인 팝업 없음 · 알림창 없음 · 새 기본값을 칸에 심음', async () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const view = render(
      <QueryClientProvider client={client}>
        <NoticeTab blocks={BLOCKS} />
      </QueryClientProvider>,
    )
    fireEvent.click(view.getByRole('button', { name: '보내기' }))
    await waitFor(() => expect(view.container.querySelector('.adm-notice[data-kind="error"]')?.textContent).toContain(BLANK))
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(view.container.querySelector('dialog.adm-dialog')).toBeNull()
    expect(alertsStore.getState().rows).toHaveLength(0)
    expect((view.container.querySelector('input[type=time]') as HTMLInputElement).value).toBe('15:00')
  })
})
