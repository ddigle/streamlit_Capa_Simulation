// Purpose: 「이 등급으로 보기」 — 이 탭 메모리 값 · 요청 머리 · 팝오버 「보기」 · 카드 「끝내기」 · 새로고침 · 탭 복제(R4 · C20 — 지금 access_list_admin · app_credits).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { capaHeaders, type MePreview } from '../api/client.ts'
import { GradePreviewPopover } from '../screens/admin_area/GradePreview.tsx'
import { CreditSsoLine } from '../shell/Sidebar.tsx'
import AdminArea from '../screens/admin_area/index.tsx'
import { endPreview, endPreviewOnTheme, gradePreviewStore, PREVIEW_HEADER, previewGrade, startPreview } from './gradePreview.ts'

// 탭 저장소의 이 열쇠 — 미리 보기 값은 여기에 적지도 읽지도 않는다(그 자리에 값이 있어도 — C20 (가)).
const STORED_KEY = 'capa-grade-preview'

const PREVIEW: MePreview = {
  available: true,
  grade: null,
  options: [
    { value: 'viewer', label: '열람' },
    { value: 'editor', label: '실무자' },
    { value: 'manager', label: '관리자' },
  ],
  texts: {
    label: '이 등급으로 보기',
    icon: 'visibility',
    help: '이 창만 고른 등급의 화면으로 봅니다 — 저장은 내 실제 등급이고, 창을 닫거나 앱 정보 카드의 「끝내기」 로 끝납니다',
    start: '보기',
    end: '끝내기',
    locked: '개발자만 여는 화면입니다',
  },
}

const ME = {
  signed_in: true,
  loginid: 'dev.user',
  name: '개발 사용자',
  dept: '개발부서',
  grade: 'developer',
  grade_label: '개발자',
  preview: PREVIEW,
  unrestricted: false,
  sign_in_ended: null,
  sso: 'on',
  operational: true,
  tab: null,
}

function withClient(client: QueryClient, node: ReactNode) {
  return <QueryClientProvider client={client}>{node}</QueryClientProvider>
}

afterEach(() => {
  cleanup()
  gradePreviewStore.setState({ grade: null })
  window.sessionStorage.clear()
})

describe('이 탭의 미리 보기 값', () => {
  it('고른 등급만 이 탭 메모리에 두고 모든 창구 요청 머리에 싣는다 · 끝내면 걷는다', () => {
    const client = new QueryClient()
    const invalidate = vi.spyOn(client, 'invalidateQueries')
    expect(capaHeaders()[PREVIEW_HEADER]).toBeUndefined()

    startPreview(client, 'developer')
    expect(previewGrade()).toBeNull()
    expect(invalidate).not.toHaveBeenCalled()

    startPreview(client, 'editor')
    expect(previewGrade()).toBe('editor')
    expect(window.sessionStorage.getItem(STORED_KEY)).toBeNull()
    expect(capaHeaders()[PREVIEW_HEADER]).toBe('editor')
    expect(invalidate).toHaveBeenCalledTimes(1)
    expect(invalidate.mock.calls[0]).toEqual([])

    endPreview(client)
    expect(previewGrade()).toBeNull()
    expect(window.sessionStorage.getItem(STORED_KEY)).toBeNull()
    expect(capaHeaders()[PREVIEW_HEADER]).toBeUndefined()
    expect(invalidate).toHaveBeenCalledTimes(2)
  })

  it('테마 단추가 미리 보기를 끝낸다 — 지금 앱 테마 단추는 새로고침(새 세션)이다(D4 · C20 (가)) · 보지 않는 동안은 아무 일 없다', () => {
    const client = new QueryClient()
    const invalidate = vi.spyOn(client, 'invalidateQueries')
    endPreviewOnTheme(client)
    expect(invalidate).not.toHaveBeenCalled()
    startPreview(client, 'viewer')
    expect(previewGrade()).toBe('viewer')
    endPreviewOnTheme(client)
    expect(previewGrade()).toBeNull()
    expect(capaHeaders()[PREVIEW_HEADER]).toBeUndefined()
    expect(invalidate).toHaveBeenCalledTimes(2)
  })

  it('새로고침하면 끝난다 — 다시 읽은 앱은 이 탭 저장소를 보지 않고 실제 등급으로 연다(지금 앱은 새 세션)', async () => {
    startPreview(new QueryClient(), 'editor')
    // 탭 저장소에 값이 있어도 읽지 않는다.
    window.sessionStorage.setItem(STORED_KEY, 'editor')
    vi.resetModules()
    const fresh = await import('./gradePreview.ts')
    const freshClient = await import('../api/client.ts')
    expect(fresh.previewGrade()).toBeNull()
    expect(freshClient.capaHeaders()[PREVIEW_HEADER]).toBeUndefined()
  })

  it('복제한 탭은 새 창이라 표지를 새로 짓고 미리 보기 없이 연다 · 원래 탭은 이어 본다', async () => {
    window.sessionStorage.setItem('capa-tab-id', 'dup-preview')
    startPreview(new QueryClient(), 'manager')
    // 브라우저의 탭 복제는 sessionStorage 를 베낀다 — 그 열쇠에 값이 있어도 새 창은 읽지 않는다.
    window.sessionStorage.setItem(STORED_KEY, 'manager')
    vi.resetModules()
    const fresh = await import('./gradePreview.ts')
    const freshClient = await import('../api/client.ts')
    const other = new BroadcastChannel('capa-tab-mark')
    other.onmessage = (event: MessageEvent<{ kind: string; mark: string; from: string }>) => {
      if (event.data.kind === 'who' && event.data.mark === 'dup-preview') other.postMessage({ kind: 'mine', mark: 'dup-preview', from: 'other' })
    }
    await freshClient.settleTabMark(60)
    other.close()
    expect(freshClient.tabMark()).not.toBe('dup-preview')
    expect(fresh.previewGrade()).toBeNull()
    expect(freshClient.capaHeaders()[PREVIEW_HEADER]).toBeUndefined()
    expect(previewGrade()).toBe('manager')
  })
})

describe('Admin Area 「이 등급으로 보기」 팝오버', () => {
  it('풍선 단 단추 · 라벨 접은 라디오(처음 값 열람) · primary 「보기」 가 고른 등급으로 다시 그리게 한다', () => {
    const client = new QueryClient()
    const invalidate = vi.spyOn(client, 'invalidateQueries')
    const view = render(withClient(client, <GradePreviewPopover preview={PREVIEW} />))
    const opener = view.getByRole('button', { name: /이 등급으로 보기/ })
    // 단추 풍선은 공용 풍선 부품(지금 st.popover(help=) — 브라우저 title 이 아니다).
    expect(opener.hasAttribute('title')).toBe(false)
    expect(document.getElementById(opener.getAttribute('aria-describedby') ?? '')?.textContent).toBe(PREVIEW.texts.help)
    expect(opener.textContent).toContain('visibility')
    fireEvent.click(opener)

    const radios = view.getAllByRole('radio') as HTMLInputElement[]
    expect(radios.map((radio) => radio.closest('label')?.textContent)).toEqual(['열람', '실무자', '관리자'])
    expect(radios[0]?.checked).toBe(true)
    expect(view.container.querySelector('.stl-label')).toBeNull()
    fireEvent.click(radios[1] as HTMLInputElement)

    const start = view.getByRole('button', { name: '보기' })
    expect(start.getAttribute('data-kind')).toBe('primary')
    fireEvent.click(start)
    expect(previewGrade()).toBe('editor')
    expect(invalidate).toHaveBeenCalledTimes(1)
  })
})

describe('보는 동안의 Admin Area', () => {
  it('시작해도 Admin 창구를 보는 등급으로 다시 묻지 않고(403 없음) 잠김 글을 세운다 · 끝내면 다시 묻는다', async () => {
    const asked: string[] = []
    const fetcher = vi.fn<(input: RequestInfo | URL) => Promise<Response>>(async (input) => {
      const url = String(input)
      asked.push(url)
      const body = url.endsWith('/me') ? { data: ME } : { data: { blocks: {}, meta: { today: null } } }
      return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
    })
    vi.stubGlobal('fetch', fetcher)
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    client.setQueryData(['me'], ME)
    client.setQueryData(['admin_area', 'view'], { blocks: { 'admin_area/tabs': { items: [] } }, meta: { today: null } })
    const hidden = { visible: false }
    client.setQueryData(['admin_area', 'diag'], { blocks: { 'admin_area/diag': { audit: hidden, bdq: hidden, sync: hidden, modules: hidden } } })
    const view = render(withClient(client, <AdminArea />))
    expect(view.container.querySelector('[data-key="admin_area_locked"]')).toBeNull()

    act(() => startPreview(client, 'editor'))
    await act(async () => {
      await Promise.resolve()
    })
    expect(asked.filter((url) => url.includes('/views/admin-area') || url.includes('/admin/diag'))).toEqual([])
    expect(view.container.querySelector('[data-key="admin_area_locked"]')?.textContent).toContain(PREVIEW.texts.locked)

    act(() => endPreview(client))
    await act(async () => {
      await Promise.resolve()
    })
    expect(asked.some((url) => url.includes('/views/admin-area'))).toBe(true)
    vi.unstubAllGlobals()
  })
})

describe('앱 정보 카드 셋째 줄', () => {
  it('보는 동안 표지와 「끝내기」 — 누르면 실제 등급의 화면으로 돌아온다', () => {
    const client = new QueryClient()
    startPreview(client, 'editor')
    const line = {
      parts: ['개발 사용자', '개발부서', '실무자 화면으로 보는 중'],
      logout: { label: '로그아웃', href: 'https://capa.example/auth/sso/logout' },
      suffix: null,
      end: '끝내기',
    }
    const view = render(withClient(client, <CreditSsoLine line={line} />))
    const text = view.container.querySelector('[data-key="sidebar_app_credits_sso"]')?.textContent
    expect(text).toBe('개발 사용자 · 개발부서 · 실무자 화면으로 보는 중 · 로그아웃')
    const logout = view.getByRole('link', { name: '로그아웃' })
    expect(logout.getAttribute('target')).toBe('_self')
    expect(logout.getAttribute('href')).toBe('https://capa.example/auth/sso/logout')
    fireEvent.click(view.getByRole('button', { name: '끝내기' }))
    expect(previewGrade()).toBeNull()
  })

  it('보지 않는 동안은 끝내기가 없고, 사람 글은 글로만 그린다', () => {
    const line = {
      parts: ['<b>이름</b>'],
      logout: { label: '로그아웃', href: '/auth/sso/logout' },
      suffix: ' · 로그인 5분 남음',
      end: null,
    }
    const view = render(withClient(new QueryClient(), <CreditSsoLine line={line} />))
    expect(view.queryByRole('button', { name: '끝내기' })).toBeNull()
    expect(view.container.querySelector('b')).toBeNull()
    expect(view.container.textContent).toBe('<b>이름</b> · 로그아웃 · 로그인 5분 남음')
  })
})
