// Purpose: 시험 — 껍데기 머리 띠 「VOC」 배선(보드 MB-VOC 나): VOC 화면이 있는 앱이면 보던 화면이 무엇이든 단추가 서고(숨긴 구현 중 VOC 면 안 섬), 처음 누르기 전에는 /views/voc 를 받지 않으며, 누르면 새 글 팝업이 열리고, 팝업 글 올리기의 처리 못 한 오류는 보던 화면이 아니라 VOC 탭에 적힌다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { forgetAccount } from '../api/client.ts'
import { bandStore } from '../api/sessionBand.ts'
import { watchFetch } from '../api/writeWatch.ts'
import { screenFailures } from '../state/screenFailures.ts'
import { screenValues } from '../state/screenValues.ts'
import { createShellStore } from '../state/shell.ts'
import { AppShell } from './AppShell.tsx'

const API = { 'X-Capa-Api': '1', 'Content-Type': 'application/json' }
const HEADLINE = '이 화면에 오류가 났습니다 — 다른 화면은 그대로 쓸 수 있습니다'
/** 팝업 곁 한 줄(NB-VOC-1 나) — 봉투 글 대신 무엇이 안 됐는지와 오류 기록을 볼 자리. */
const POPUP_FAILED = '글을 올리지 못했습니다 — VOC 화면에 오류 기록'

function envelope(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status, headers: API })
}

const ME = {
  signed_in: true,
  loginid: 'demo_user',
  name: '데모 사용자',
  dept: null,
  grade: 'editor',
  grade_label: '실무자',
  unrestricted: false,
  sign_in_ended: null,
  sso: 'on',
  operational: false,
  tab: null,
}

function decl(id: string, title: string, extra: Record<string, unknown> = {}) {
  return {
    id,
    href: id === 'home' ? '' : id,
    path: id === 'home' ? '/' : `/${id}`,
    title,
    tab_label: title,
    has_guide: false,
    icon: null,
    default: id === 'home',
    reads_scenario: false,
    reads_period: false,
    has_condition_cards: false,
    implementing: false,
    unfinished: false,
    ...extra,
  }
}

/** 껍데기 목록 — HOME · VOC 두 화면만(합성). `vocUnfinished` 면 VOC 는 숨긴 구현 중 화면이다. `voc` 가 거짓이면 VOC 화면이 없는 앱. */
function manifest(options: { voc?: boolean; hideUnfinished?: boolean; vocUnfinished?: boolean } = {}) {
  const voc = options.voc ?? true
  return {
    home: 'home',
    groups: [],
    group_main_label: '현황 요약',
    support: { label: 'Support', icon: 'support', pages: voc ? ['voc'] : [] },
    conditions_section: { title: '조회 조건', hint: '이 화면에 적용' },
    max_tabs: 10,
    screens: [decl('home', 'HOME'), ...(voc ? [decl('voc', 'VOC', { unfinished: options.vocUnfinished ?? false })] : [])],
    texts: {
      tabs: { nav: '열린 화면', close: '{label} 닫기', pin: '{label} 고정', limit: '', moved: '', wip: '구현중', dirty: '', leave: '' },
      alarm: { alarm: 'Alarm', alarm_aria: 'Alarm — 안 읽음 {n}건', close: '닫기' },
      levels: { info: '정보', check: '확인', action: '조치', error: '오류' },
      missing: { code: 'GL-04', level: 'check', short: '없는 화면', full: '없는 화면' },
      tab_limit: { code: 'GL-05', level: 'check', short_limit: 10 },
    },
    hide_unfinished: options.hideUnfinished ?? false,
    admin_locked: false,
    blocks: {},
    meta: { today: '2026-12-14', period: null, revision: null, source: null },
  }
}

function vocView() {
  return {
    texts: { title: 'VOC', new_post: '새 글 쓰기', author: '작성자', category: '분류', post_title: '제목', post_body: '내용', submit_post: '글 올리기' },
    limits: { author: 40, title: 120, body: 4000, reply: 4000 },
    heights: { body: 140, reply: 100 },
    categories: ['질문'],
    trailing_press_ms: 1000,
    can: { post: true, manage: false },
    draft: { storage_key: 'capa-voc-post-draft', restored: { code: 'VO-02', kind: 'event', level: 'info', short: '', full: '' } },
    filter: { category: [], open_only: false, q: '' },
    posts: [],
    error: null,
    blocks: {},
    meta: { today: '2026-12-14', period: null, revision: null, source: null },
  }
}

let calls: { method: string; url: string }[] = []

/** 「나」 · 껍데기 목록 · VOC 재료 · VOC 글 올리기(처리 못 한 오류 500)만 답하고 껍데기 상태는 거절하는 시험 서버 — 나머지는 답하지 않아 받는 중에 머문다.
 *  껍데기와 같이 감싸개(api/writeWatch)를 씌운다(요청이 나갈 때의 탭을 바깥 틀이 꽂은 문으로 묻는다). */
function serve(shape: Parameters<typeof manifest>[0] = {}) {
  const raw = vi.fn<typeof fetch>(async (input, init) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    const method = init?.method ?? 'GET'
    calls.push({ method, url })
    if (url.startsWith('/api/v1/me')) return envelope(ME)
    if (url.startsWith('/api/v1/shell/manifest')) return envelope(manifest(shape))
    if (url.startsWith('/api/v1/views/voc')) return envelope(vocView())
    // 껍데기 상태는 곧바로 거절한다 — 받는 중이면 첫 쓰기가 그 답을 기다린다(오래 둔 탭의 첫 쓰기 문 · WRITE_GATE_MS).
    if (url.startsWith('/api/v1/shell/status')) return new Response(JSON.stringify({ data: null, error: 'not_found', message: '' }), { status: 404, headers: API })
    if (url === '/api/v1/voc/posts' && method === 'POST') {
      return new Response(
        JSON.stringify({ data: null, alerts: [], versions: {}, error: 'unhandled', message: HEADLINE, failure: { kind: 'RuntimeError', line: '합성 실패' } }),
        { status: 500, headers: API },
      )
    }
    return new Promise<Response>(() => undefined)
  })
  vi.stubGlobal('fetch', watchFetch(raw))
}

function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <AppShell store={createShellStore('home')} />
    </QueryClientProvider>,
  )
  const button = () => view.container.querySelector<HTMLButtonElement>('[data-key=voc_new_post_open]')
  const dialog = () => document.querySelector<HTMLDialogElement>('dialog[data-key=voc_new_post]')
  return { view, button, dialog }
}

const vocGets = () => calls.filter((call) => call.method === 'GET' && call.url.startsWith('/api/v1/views/voc')).length

beforeEach(() => {
  calls = []
  forgetAccount()
  bandStore.setState({ band: { kind: 'none' }, suspect: null, silentSince: null, serial: 0 })
  screenValues.setState({ values: {} })
  window.sessionStorage.clear()
  HTMLDialogElement.prototype.showModal ??= function showModal(this: HTMLDialogElement) {
    this.setAttribute('open', '')
  }
  HTMLDialogElement.prototype.close ??= function close(this: HTMLDialogElement) {
    this.removeAttribute('open')
    this.dispatchEvent(new Event('close'))
  }
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  screenFailures.setState({ notes: {}, last: null, seq: 0 })
})

describe('머리 띠 「VOC」 — 껍데기 배선(보드 MB-VOC 나)', () => {
  it('VOC 화면이 있는 앱이면 HOME 에서도 단추가 서고, 처음 누르기 전에는 VOC 를 받지 않으며, 누르면 새 글 팝업이 열린다', async () => {
    serve()
    const { button, dialog } = mount()
    await waitFor(() => expect(button()).not.toBeNull())
    expect(vocGets()).toBe(0)
    expect(dialog()).toBeNull()
    fireEvent.click(button() as HTMLButtonElement)
    await waitFor(() => expect(dialog()?.open).toBe(true))
    expect(vocGets()).toBe(1)
    expect(dialog()?.querySelector('[data-key=voc_post_form]')).not.toBeNull()
  })

  it('숨긴 구현 중 VOC 화면이면 단추가 서지 않는다 — 숨기지 않는 앱이면 구현 중이어도 선다', async () => {
    serve({ hideUnfinished: true, vocUnfinished: true })
    const first = mount()
    await waitFor(() => expect(first.view.container.querySelector('[data-testid=capa-screen-home]')).not.toBeNull())
    expect(first.button()).toBeNull()
    cleanup()
    serve({ hideUnfinished: false, vocUnfinished: true })
    const second = mount()
    await waitFor(() => expect(second.button()).not.toBeNull())
  })

  it('VOC 화면이 없는 앱이면 단추가 서지 않는다', async () => {
    serve({ voc: false })
    const { view, button } = mount()
    await waitFor(() => expect(view.container.querySelector('[data-testid=capa-screen-home]')).not.toBeNull())
    expect(button()).toBeNull()
  })

  it('HOME 에서 연 팝업의 글 올리기가 처리 못 한 오류(500)로 끝나면 HOME 은 멈추지 않고 VOC 탭에 적힌다', async () => {
    serve()
    const { view, button, dialog } = mount()
    await waitFor(() => expect(button()).not.toBeNull())
    fireEvent.click(button() as HTMLButtonElement)
    await waitFor(() => expect(dialog()?.querySelector('[data-key=voc_post_form]')).not.toBeNull())
    fireEvent.change(dialog()?.querySelector('[data-key=voc_post_title] input') as HTMLInputElement, { target: { value: '합성 제목' } })
    fireEvent.submit(dialog()?.querySelector('[data-key=voc_post_form]') as HTMLFormElement)
    await waitFor(() => expect(dialog()?.querySelector('[data-key=voc_post_form_error] [role=alert]')?.textContent).toBe(POPUP_FAILED))
    expect(screenFailures.getState().notes.home).toBeUndefined()
    expect(screenFailures.getState().notes.voc?.failure.kind).toBe('RuntimeError')
    expect(view.container.querySelector('[data-testid=capa-screen-home] [data-key=capa_page_failure]')).toBeNull()
  })
})
