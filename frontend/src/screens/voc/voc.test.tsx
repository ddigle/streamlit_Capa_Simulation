// Purpose: 시험 — VOC 화면(첫 줄 수 한 줄 · 글 상자 · 답변 폼 위 작성자 칸 · 개발자 단추 · 적어 둔 답변 · 쓰기 열쇠 — 새 글 팝업은 postDialog.test).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { readScreenValue, screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { writeKey } from './api.ts'
import Voc from './index.tsx'
import { keptStore } from './kept.ts'

const TEXTS: Record<string, string> = {
  title: 'VOC',
  new_post: '새 글 쓰기',
  author: '작성자',
  author_placeholder: '예: 홍길동 / 제조기술',
  author_help: '작성자 칸은 로그인과 이어지지 않습니다.',
  category: '분류',
  post_title: '제목',
  post_title_placeholder: '한 줄로 요약해 주세요',
  post_body: '내용',
  post_body_placeholder: '어떤 화면에서',
  submit_post: '글 올리기',
  filter_card: 'VOC 필터',
  filter_category_placeholder: '미선택 시 전체',
  search: '검색',
  search_placeholder: '제목·내용·작성자',
  open_only: '미답변만',
  no_posts: '아직 올라온 글이 없습니다.',
  no_match: '조건에 맞는 글이 없습니다.',
  resolved_badge: '답변 완료',
  open_badge: '미답변',
  reply: '답변',
  reply_placeholder: '답변을 적어 주세요.',
  submit_reply: '답변 남기기',
  resolve: '답변 완료로 표시',
  unresolve: '미답변으로 되돌리기',
  delete_confirm: '삭제 확인 · 답글까지 함께 사라지며 되돌릴 수 없습니다',
  delete: '글 삭제',
  kept_caption: '적어 둔 답변',
  kept_close: '닫기',
  kept_close_help: '적어 둔 답변을 지웁니다. 되돌릴 수 없습니다.',
}

function view(manage: boolean) {
  return {
    texts: TEXTS,
    limits: { author: 40, title: 120, body: 4000, reply: 4000 },
    heights: { body: 140, reply: 100 },
    categories: ['질문', '개선 요청', '오류 신고', '공지'],
    trailing_press_ms: 1000,
    can: { post: true, manage },
    draft: { storage_key: 'capa-voc-post-draft', restored: { code: 'VO-02', kind: 'event', level: 'info', short: '되살렸습니다', full: '되살렸습니다' } },
    filter: { category: [], open_only: false, q: '' },
    posts: [
      {
        id: 'p1',
        summary: '[질문] 합성 제목 · 합성 A · 2026-12-01 22:20 · 답변 0',
        category: '질문',
        title: '합성 제목',
        author: '합성 A',
        created: '2026-12-01 22:20',
        resolved: false,
        badge: { text: '미답변', color: 'orange' },
        body: '본문 # 그대로',
        replies: [],
      },
    ],
    error: null,
    blocks: { 'voc/title': { items: ['VOC'] }, 'voc/summary': { items: ['전체 1건 · 미답변 1건 · 지금 보는 글 1건'] }, 'voc/alerts': { items: [] } },
    meta: { today: '2026-12-02', period: null, revision: null, source: null },
  }
}

function envelope(data: unknown, status = 200, extra: Record<string, unknown> = {}): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {}, ...extra }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

let calls: { method: string; url: string; key: string | null; body: unknown }[] = []
let manage = true
let postAnswer: () => Response = () => envelope({ notices: [{ code: 'FL-01', kind: 'event', level: 'info', short: '글을 올렸습니다.', full: '글을 올렸습니다.' }], beside: null })

beforeEach(() => {
  calls = []
  manage = true
  screenValues.setState({ values: {} })
  keptStore.getState().clear()
  window.sessionStorage.clear()
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      const headers = new Headers(init?.headers)
      calls.push({ method: init?.method ?? 'GET', url, key: headers.get('Idempotency-Key'), body: init?.body ? JSON.parse(String(init.body)) : null })
      if (url.startsWith('/api/v1/views/voc')) return envelope(view(manage))
      if (url === '/api/v1/voc/posts') return postAnswer()
      return envelope({ notices: [], beside: null })
    }),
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
      <Voc />
    </QueryClientProvider>,
  )
}

describe('VOC 화면', () => {
  it('글 상자 · 수 한 줄 · 본문은 글자 그대로', async () => {
    const screen = mount()
    await screen.findByText('전체 1건 · 미답변 1건 · 지금 보는 글 1건')
    expect(screen.getByText('[질문] 합성 제목 · 합성 A · 2026-12-01 22:20 · 답변 0')).toBeTruthy()
    expect(screen.getByText('본문 # 그대로').tagName).toBe('PRE')
  })

  it('첫 줄은 수 한 줄만 — 화면 안에는 「새 글 쓰기」 단추 · 글쓰기 칸이 없다(새 글은 머리 띠 「VOC」 팝업 — 보드 MB-VOC 나)', async () => {
    const screen = mount()
    await screen.findByText('전체 1건 · 미답변 1건 · 지금 보는 글 1건')
    const root = screen.getByTestId('voc')
    // 화면 이름(읽기 전용 h1) 다음 첫 줄이 수 한 줄이고, 그 줄에는 다른 것이 서지 않는다.
    const first = root.firstElementChild?.nextElementSibling as HTMLElement
    expect(first.getAttribute('data-key')).toBe('voc_summary')
    expect(first.children).toHaveLength(0)
    expect(screen.container.querySelector('[data-key=voc_new_post_open]')).toBeNull()
    expect(screen.container.querySelector('[data-key=voc_post_form]')).toBeNull()
    expect(screen.container.querySelector('dialog[data-key=voc_new_post]')).toBeNull()
  })

  it('답변 폼 바로 위(폼 밖)에 작성자 칸이 서고 새 글 팝업과 같은 칸 값이다 — 적은 작성자가 답변 요청에 실린다(지금 앱 화면 위 작성자 한 칸)', async () => {
    const screen = mount()
    await screen.findByText('전체 1건 · 미답변 1건 · 지금 보는 글 1건')
    act(() => writeScreenValue('voc', 'open.p1', true))
    const author = (await screen.findByText('작성자')).closest('[data-key=voc_reply_author_p1]')?.querySelector('input') as HTMLInputElement
    expect(author.value).toBe('')
    fireEvent.change(author, { target: { value: '합성 답변자' } })
    expect(readScreenValue('voc', 'author', '')).toBe('합성 답변자')
    const form = screen.container.querySelector('[data-key=voc_reply_form_p1]') as HTMLFormElement
    // 작성자 칸은 답변 폼 밖 바로 위다 — 그 칸의 Enter 는 답변을 보내지 않는다(지금 앱 화면 위 작성자 칸 · 새 글 팝업과 같은 꼴).
    expect(author.closest('form')).toBeNull()
    expect(form.previousElementSibling?.getAttribute('data-key')).toBe('voc_reply_author_p1')
    fireEvent.change(form.querySelector('textarea') as HTMLTextAreaElement, { target: { value: '합성 답변' } })
    fireEvent.submit(form)
    await waitFor(() => expect(calls.some((call) => call.method === 'POST' && call.url.includes('/voc/posts/p1/replies'))).toBe(true))
    const sent = calls.find((call) => call.method === 'POST' && call.url.includes('/voc/posts/p1/replies'))?.body as { author: string; body: string }
    expect([sent.author, sent.body]).toEqual(['합성 답변자', '합성 답변'])
  })

  it('답변 완료 · 삭제 확인은 개발자에게만 선다', async () => {
    manage = false
    const screen = mount()
    await screen.findByText('전체 1건 · 미답변 1건 · 지금 보는 글 1건')
    expect(screen.queryByText('답변 완료로 표시')).toBeNull()
    expect(screen.queryByText(TEXTS.delete_confirm ?? '')).toBeNull()
  })

  it('지운 글에 남긴 답변은 맨 위 칸에 「닫기」 까지 남는다', async () => {
    const screen = mount()
    await screen.findByText('전체 1건 · 미답변 1건 · 지금 보는 글 1건')
    act(() => keptStore.getState().keep('남지 못한 답변'))
    expect((await screen.findByText('남지 못한 답변')).tagName).toBe('PRE')
    act(() => keptStore.getState().keep('남지 못한 답변'))
    expect(keptStore.getState().items).toEqual(['남지 못한 답변'])
    fireEvent.click(screen.getByText('닫기'))
    expect(screen.queryByText('남지 못한 답변')).toBeNull()
  })
})

describe('쓰기 열쇠', () => {
  it('같은 세대 · 같은 입력이면 같은 열쇠, 다르면 다른 열쇠', () => {
    const one = writeKey('post', 0, { title: 'a' })
    expect(writeKey('post', 0, { title: 'a' })).toBe(one)
    expect(writeKey('post', 1, { title: 'a' })).not.toBe(one)
    expect(writeKey('post', 0, { title: 'b' })).not.toBe(one)
    expect(one).toMatch(/^[A-Za-z0-9_.:-]{8,128}$/)
  })

  it('새로 읽은 문서(새로고침)의 같은 세대 · 같은 입력은 다른 열쇠다', async () => {
    const one = writeKey('post', 0, { title: 'a' })
    vi.resetModules()
    const fresh = await import('./api.ts')
    expect(fresh.writeKey('post', 0, { title: 'a' })).not.toBe(one)
  })
})
