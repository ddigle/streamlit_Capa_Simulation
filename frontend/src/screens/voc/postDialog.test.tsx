// Purpose: 시험 — 머리 띠 「VOC」 단추가 여는 VOC 새 글 팝업(보드 MB-VOC 나): 처음 누를 때 받고 연다 · 닫으면 단추로 초점 · 거절은 팝업 안 곁 한 줄 · 처리 못 한 오류는 VOC 탭 몫(곁 줄은 팝업 전용 짧은 글) · 올리면 닫고 비우며 새 열쇠 · 열린 VOC 화면 목록도 다시 받음 · 재료는 열린 동안만 받음(실패 뒤 다시 누르면 다시 받음) · 처음 열 때 초안 되살림(VO-02).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { setActiveTab, watchFetch } from '../../api/writeWatch.ts'
import { alertsStore } from '../../state/alerts.ts'
import { screenFailures } from '../../state/screenFailures.ts'
import { screenValues } from '../../state/screenValues.ts'
import Voc from './index.tsx'
import { keptStore } from './kept.ts'
import VocPostDialog from './postDialog.tsx'

const TEXTS: Record<string, string> = {
  title: 'VOC',
  new_post: '새 글 쓰기',
  author: '작성자',
  author_placeholder: '예: 홍길동 / 제조기술',
  category: '분류',
  post_title: '제목',
  post_body: '내용',
  submit_post: '글 올리기',
  filter_card: 'VOC 필터',
  open_only: '미답변만',
}

let summary = '전체 1건 · 미답변 1건 · 지금 보는 글 1건'

function vocView() {
  return {
    texts: TEXTS,
    limits: { author: 40, title: 120, body: 4000, reply: 4000 },
    heights: { body: 140, reply: 100 },
    categories: ['질문', '개선 요청'],
    trailing_press_ms: 1000,
    can: { post: true, manage: false },
    draft: { storage_key: 'capa-voc-post-draft', restored: { code: 'VO-02', kind: 'event', level: 'info', short: '되살렸습니다', full: '되살렸습니다' } },
    filter: { category: [], open_only: false, q: '' },
    posts: [],
    error: null,
    blocks: { 'voc/title': { items: ['VOC'] }, 'voc/summary': { items: [summary] }, 'voc/alerts': { items: [] } },
    meta: { today: '2026-12-02', period: null, revision: null, source: null },
  }
}

function envelope(data: unknown): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

let calls: { method: string; url: string; key: string | null }[] = []
// 재료 받기(GET /views/voc) 갈음 — 없으면 늘 받는다.
let viewAnswer: (() => Promise<Response>) | null = null
let postAnswer: () => Response = () => envelope({ notices: [{ code: 'FL-01', kind: 'event', level: 'info', short: '글을 올렸습니다.', full: '글을 올렸습니다.' }], beside: null })

beforeEach(() => {
  calls = []
  viewAnswer = null
  summary = '전체 1건 · 미답변 1건 · 지금 보는 글 1건'
  postAnswer = () => envelope({ notices: [{ code: 'FL-01', kind: 'event', level: 'info', short: '글을 올렸습니다.', full: '글을 올렸습니다.' }], beside: null })
  screenValues.setState({ values: {} })
  keptStore.getState().clear()
  alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
  window.sessionStorage.clear()
  HTMLDialogElement.prototype.showModal ??= function showModal(this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close ??= function close(this: HTMLDialogElement) {
    this.removeAttribute('open')
    this.dispatchEvent(new Event('close'))
  }
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      calls.push({ method: init?.method ?? 'GET', url, key: new Headers(init?.headers).get('Idempotency-Key') })
      if (url.startsWith('/api/v1/views/voc')) return viewAnswer ? viewAnswer() : envelope(vocView())
      if (url === '/api/v1/voc/posts') return postAnswer()
      return envelope({ notices: [], beside: null })
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  screenFailures.setState({ notes: {}, last: null, seq: 0 })
})

/** 껍데기 꼴 — 머리 띠 단추가 처음 눌린 뒤에야 팝업 부품을 싣고, 그 뒤로 붙여 둔다(AppShell vocAsked). `screen` 이면 VOC 화면도 함께. */
function Harness(props: { screen: boolean }) {
  const [open, setOpen] = useState(false)
  const [asked, setAsked] = useState(false)
  return (
    <>
      <button
        type="button"
        data-key="voc_new_post_open"
        onClick={() => {
          setAsked(true)
          setOpen(true)
        }}
      >
        VOC
      </button>
      {asked ? <VocPostDialog open={open} onClose={() => setOpen(false)} /> : null}
      {props.screen ? <Voc /> : null}
    </>
  )
}

function mount(screen = false) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <Harness screen={screen} />
    </QueryClientProvider>,
  )
  const button = view.container.querySelector('[data-key=voc_new_post_open]') as HTMLButtonElement
  const dialog = () => view.container.querySelector('dialog[data-key=voc_new_post]') as HTMLDialogElement | null
  const title = () => view.container.querySelector('[data-key=voc_post_title] input') as HTMLInputElement | null
  const press = async () => {
    button.focus()
    fireEvent.click(button)
    await waitFor(() => expect(dialog()?.open).toBe(true))
  }
  return { view, client, button, dialog, title, press }
}

const viewGets = () => calls.filter((call) => call.method === 'GET' && call.url.startsWith('/api/v1/views/voc')).length

describe('VOC 새 글 팝업(머리 띠 「VOC」)', () => {
  it('처음 누르기 전에는 VOC 를 받지 않고, 누르면 받아 팝업(제목 「새 글 쓰기」)에 작성자 · 글쓰기 칸이 선다', async () => {
    const { dialog, press } = mount()
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 10))
    })
    expect(viewGets()).toBe(0)
    expect(dialog()).toBeNull()
    await press()
    expect(viewGets()).toBe(1)
    const box = dialog() as HTMLDialogElement
    expect(box.querySelector('.stl-dialog-title span:last-child')?.textContent).toBe('새 글 쓰기')
    expect(box.querySelector('[data-key=voc_author]')).not.toBeNull()
    expect(box.querySelector('[data-key=voc_post_form]')).not.toBeNull()
  })

  it('닫으면(Esc · 닫기 단추) 초점이 머리 띠 「VOC」 단추로 돌아간다', async () => {
    const { view, button, dialog, press } = mount()
    await press()
    expect(document.activeElement).toBe(dialog())
    // Esc — 브라우저가 팝업에 보내는 닫기 요청(cancel).
    fireEvent(dialog() as HTMLDialogElement, new Event('cancel', { cancelable: true }))
    await waitFor(() => expect(dialog()?.open ?? false).toBe(false))
    expect(document.activeElement).toBe(button)
    await press()
    fireEvent.click(view.container.querySelector('dialog[data-key=voc_new_post] .stl-dialog-close') as HTMLElement)
    await waitFor(() => expect(dialog()?.open ?? false).toBe(false))
    expect(document.activeElement).toBe(button)
  })

  it('거절된 글은 팝업 안 곁 한 줄로 서고 제목 · 내용을 지우지 않는다(팝업은 열린 채)', async () => {
    postAnswer = () =>
      envelope({
        refusal: { code: 'refused', text: '작성자를 입력하세요.' },
        notices: [{ code: 'FL-04', kind: 'event', level: 'error', short: '작성자를 입력하세요.', full: '작성자를 입력하세요.' }],
        beside: { kind: 'error', text: '작성자를 입력하세요.' },
      })
    const { view, dialog, title, press } = mount()
    await press()
    fireEvent.change(title() as HTMLInputElement, { target: { value: '제목 A' } })
    fireEvent.submit(view.container.querySelector('[data-key=voc_post_form]') as HTMLFormElement)
    await waitFor(() => expect(dialog()?.querySelector('[role=alert]')).not.toBeNull())
    expect(dialog()?.open).toBe(true)
    expect(title()?.value).toBe('제목 A')
    expect(alertsStore.getState().rows.some((row) => row.code === 'FL-04')).toBe(true)
  })

  it('글 올리기가 처리 못 한 오류(500)로 끝나면 보던 화면(HOME)이 아니라 VOC 탭에 적고, 팝업 곁 한 줄에는 봉투 글 대신 팝업 전용 짧은 글을 세운다(NB-VOC-1 나 · 열린 채 · 적은 글 그대로)', async () => {
    const headline = '이 화면에 오류가 났습니다 — 다른 화면은 그대로 쓸 수 있습니다'
    postAnswer = () =>
      new Response(
        JSON.stringify({ data: null, alerts: [], versions: {}, error: 'unhandled', message: headline, failure: { kind: 'RuntimeError', line: '합성 실패' } }),
        { status: 500, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } },
      )
    // 껍데기 꼴 — 감싸개(api/writeWatch)가 요청이 나갈 때의 탭을 묻는다. 지금 탭은 HOME.
    vi.stubGlobal('fetch', watchFetch(globalThis.fetch))
    const drop = setActiveTab(() => 'home')
    const { view, dialog, title, press } = mount()
    await press()
    fireEvent.change(title() as HTMLInputElement, { target: { value: '제목 E' } })
    fireEvent.submit(view.container.querySelector('[data-key=voc_post_form]') as HTMLFormElement)
    await waitFor(() => expect(dialog()?.querySelector('[data-key=voc_post_form_error] [role=alert]')?.textContent).toBe('글을 올리지 못했습니다 — VOC 화면에 오류 기록'))
    expect(dialog()?.textContent).not.toContain(headline)
    expect(screenFailures.getState().notes.home).toBeUndefined()
    expect(screenFailures.getState().notes.voc?.failure).toEqual({ kind: 'RuntimeError', line: '합성 실패' })
    expect(dialog()?.open).toBe(true)
    expect(title()?.value).toBe('제목 E')
    drop()
  })

  it('올리면 팝업을 닫고 폼을 비우며 세대가 올라 같은 글도 새 열쇠다', async () => {
    const { view, title, press } = mount()
    await press()
    fireEvent.change(title() as HTMLInputElement, { target: { value: '제목 B' } })
    fireEvent.submit(view.container.querySelector('[data-key=voc_post_form]') as HTMLFormElement)
    await waitFor(() => expect(title()).toBeNull())
    await press()
    expect(title()?.value).toBe('')
    fireEvent.change(title() as HTMLInputElement, { target: { value: '제목 B' } })
    fireEvent.submit(view.container.querySelector('[data-key=voc_post_form]') as HTMLFormElement)
    await waitFor(() => expect(calls.filter((call) => call.method === 'POST').length).toBe(2))
    const keys = calls.filter((call) => call.method === 'POST').map((call) => call.key)
    expect(keys[0]).not.toBe(keys[1])
  })

  it('열린 VOC 화면이 있으면 올린 뒤 그 목록 · 수 한 줄도 다시 받는다(같은 질의 키)', async () => {
    const { view, title, press } = mount(true)
    await view.findByText('전체 1건 · 미답변 1건 · 지금 보는 글 1건')
    await press()
    // 화면과 팝업은 같은 질의 키라 따로 받지 않는다(팝업이 붙을 때 한 번 다시 받음 — staleTime 0).
    const before = viewGets()
    summary = '전체 2건 · 미답변 2건 · 지금 보는 글 2건'
    fireEvent.change(title() as HTMLInputElement, { target: { value: '제목 C' } })
    fireEvent.submit(view.container.querySelector('[data-key=voc_post_form]') as HTMLFormElement)
    await view.findByText('전체 2건 · 미답변 2건 · 지금 보는 글 2건')
    expect(viewGets()).toBe(before + 1)
  })

  it('재료 받기가 실패한 뒤 닫고 다시 누르면 다시 받고 글쓰기 폼이 선다 — 다시 받는 동안 앞 실패 글은 서지 않는다', async () => {
    let release = (): void => undefined
    let tries = 0
    viewAnswer = () => {
      tries += 1
      if (tries === 1) return Promise.reject(new TypeError('Failed to fetch'))
      return new Promise<Response>((done) => {
        release = () => done(envelope(vocView()))
      })
    }
    const { view, dialog, title, press } = mount()
    await press()
    expect(dialog()?.querySelector('[role=alert]')?.textContent).toBe('불러오지 못했습니다')
    fireEvent(dialog() as HTMLDialogElement, new Event('cancel', { cancelable: true }))
    await waitFor(() => expect(dialog()?.open ?? false).toBe(false))
    fireEvent.click(view.container.querySelector('[data-key=voc_new_post_open]') as HTMLButtonElement)
    await waitFor(() => expect(viewGets()).toBe(2))
    // 다시 받는 동안 — 앞 실패 글로 다시 열리지 않는다.
    expect(dialog()?.open ?? false).toBe(false)
    act(() => release())
    await waitFor(() => expect(title()).not.toBeNull())
    expect(dialog()?.open).toBe(true)
    expect(dialog()?.querySelector('[role=alert]')).toBeNull()
  })

  it('VOC 저장소가 닿지 않아 까닭 한 줄로 연 뒤 다시 누르면, 다시 받는 동안은 앞 까닭으로 열지 않고 답이 오면 글쓰기 폼이 선다', async () => {
    let release = (): void => undefined
    let tries = 0
    viewAnswer = () => {
      tries += 1
      if (tries === 1) return Promise.resolve(envelope({ ...vocView(), error: { code: 'VO-01', mark: 'VOC 글을 읽지 못했습니다', next: null } }))
      return new Promise<Response>((done) => {
        release = () => done(envelope(vocView()))
      })
    }
    const { view, dialog, title, press } = mount()
    await press()
    expect(dialog()?.textContent).toContain('VOC 글을 읽지 못했습니다')
    fireEvent(dialog() as HTMLDialogElement, new Event('cancel', { cancelable: true }))
    await waitFor(() => expect(dialog()?.open ?? false).toBe(false))
    fireEvent.click(view.container.querySelector('[data-key=voc_new_post_open]') as HTMLButtonElement)
    await waitFor(() => expect(viewGets()).toBe(2))
    expect(dialog()?.open ?? false).toBe(false)
    act(() => release())
    await waitFor(() => expect(title()).not.toBeNull())
    expect(dialog()?.open).toBe(true)
  })

  it('닫힌 팝업은 다른 화면의 넓은 다시 받기에 끼지 않는다 — /views/voc 를 다시 받지 않는다', async () => {
    const { client, dialog, press } = mount()
    await press()
    fireEvent(dialog() as HTMLDialogElement, new Event('cancel', { cancelable: true }))
    await waitFor(() => expect(dialog()?.open ?? false).toBe(false))
    const before = viewGets()
    await act(async () => {
      await client.invalidateQueries()
      await new Promise((resolve) => setTimeout(resolve, 10))
    })
    expect(viewGets()).toBe(before)
  })

  it('새로고침 뒤 처음 열면 이 탭에 보관한 초안을 되살리고 VO-02 를 알린다 — 열기 전에는 알리지 않는다', async () => {
    window.sessionStorage.setItem('capa-voc-post-draft', JSON.stringify({ title: '적던 제목', body: '적던 내용' }))
    const { title, press } = mount()
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 10))
    })
    expect(alertsStore.getState().rows.some((row) => row.code === 'VO-02')).toBe(false)
    await press()
    await waitFor(() => expect(title()?.value).toBe('적던 제목'))
    expect(alertsStore.getState().rows.some((row) => row.code === 'VO-02')).toBe(true)
  })
})
