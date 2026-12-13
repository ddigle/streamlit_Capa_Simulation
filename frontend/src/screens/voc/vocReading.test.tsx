// Purpose: VOC — 거르기를 바꿔 앞 목록을 둔 채 다시 받는 동안 새 글 상자 · 요약 줄에 흐림 표지가 서고(지금 앱 낡음), 글 펼침 머리는 천천히 흐린다(st.expander 기본 낡음).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import Voc from './index.tsx'

function view() {
  return {
    texts: { title: 'VOC', new_post: '새 글 쓰기', submit_post: '글 올리기', filter_card: 'VOC 필터', open_only: '미답변만' },
    limits: { author: 40, title: 120, body: 4000, reply: 4000 },
    heights: { body: 140, reply: 100 },
    categories: ['질문'],
    trailing_press_ms: 1000,
    can: { post: true, manage: false },
    draft: { storage_key: 'capa-voc-post-draft-reading', restored: null },
    filter: { category: [], open_only: false, q: '' },
    posts: [
      {
        id: 'p1',
        summary: '[질문] 합성 제목',
        category: '질문',
        title: '합성 제목',
        author: '합성 A',
        created: '2026-12-01 22:20',
        resolved: false,
        badge: { text: '미답변', color: 'orange' },
        body: '본문',
        replies: [],
      },
    ],
    error: null,
    blocks: { 'voc/title': { items: ['VOC'] }, 'voc/summary': { items: ['전체 1건'] }, 'voc/alerts': { items: [] } },
    meta: { today: '2026-12-02', period: null, revision: null, source: null },
  }
}

function envelope(data: unknown): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('VOC 다시 읽는 동안', () => {
  it('거르기를 바꿔 받는 동안 요약 줄은 흐리고(머리 줄 「새 글 쓰기」 단추는 진함) 글 펼침 머리는 천천히 흐리며, 다 받으면 걷는다', async () => {
    screenValues.setState({ values: {} })
    let release: (response: Response) => void = () => {}
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) => {
        const url = String(input)
        if (url.includes('open_only=1')) return new Promise<Response>((resolve) => (release = resolve))
        return Promise.resolve(envelope(view()))
      }),
    )
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const screen = render(
      <QueryClientProvider client={client}>
        <Voc />
      </QueryClientProvider>,
    )
    await screen.findByText('전체 1건')
    const mark = (key: string) => screen.container.querySelector(`[data-key=${key}]`)?.getAttribute('data-stale') ?? null
    expect(mark('voc_summary')).toBeNull()
    act(() => writeScreenValue('voc', 'filter', { category: [], openOnly: true, q: '' }))
    await waitFor(() => expect(mark('voc_summary')).toBe('true'))
    expect(mark('voc_new_post_open')).toBeNull()
    expect(mark('voc_head')).toBeNull()
    // 글 펼침 상자 자체는 0.3초 흐림 표지가 없고, 머리만 천천히 흐린다(지금 앱 글 머리 0.93초부터 1.58초에 0.33 — 두 앱 장면 wait-s8late).
    expect(mark('voc_post_expander_p1')).toBeNull()
    const head = () => screen.container.querySelector('[data-key=voc_post_expander_p1] .capa-exp-head')?.getAttribute('data-stale-slow') ?? null
    expect(head()).toBe('true')
    await act(async () => release(envelope(view())))
    await waitFor(() => expect(mark('voc_summary')).toBeNull())
    expect(head()).toBeNull()
  })
})
