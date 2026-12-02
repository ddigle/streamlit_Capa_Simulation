// Purpose: 시험 — 자리 상자 화면.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { pathFor } from '../../shell/navigate.ts'
import { PendingScreen } from './index.tsx'

function envelope(data: unknown, status = 200, extra: Record<string, unknown> = {}): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {}, ...extra }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

let answer: () => Response = () => envelope({})

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(async () => answer()))
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function mount(screen: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <PendingScreen screen={screen} />
    </QueryClientProvider>,
  )
}

describe('자리 상자 화면', () => {
  it('원천 미연결 — 제목 · 연결 대기 점선', async () => {
    answer = () =>
      envelope({
        screen: 'wip_status',
        title: '표준 대비 재공 현황',
        kind: 'pending_source',
        heading: { icon: 'pending', text: '표준 대비 재공 현황', help: '재공 실적 DB가 붙으면' },
        slot: { title: '재공 실적 DB 연결 대기', text: '', min_height: '72px' },
        blocks: {},
        meta: {},
      })
    const view = mount('wip_status')
    expect(await view.findByText('재공 실적 DB 연결 대기')).toBeTruthy()
    expect(view.container.querySelector('.st-heading')?.textContent).toContain('표준 대비 재공 현황')
    expect(view.container.querySelector('[data-key=pending-source-slot]')).not.toBeNull()
  })

  it('숨긴 구현 중 화면 — 서버 403 이면 멈춤 글 + HOME 으로만', async () => {
    answer = () =>
      envelope({ screen: 'capa_chatbot', stop: { text: '개발자만 여는 화면입니다', home: 'HOME 으로' } }, 403, {
        error: 'unfinished_hidden',
        message: '개발자만 여는 화면입니다',
      })
    const view = mount('capa_chatbot')
    expect(await view.findByText('개발자만 여는 화면입니다')).toBeTruthy()
    expect(view.getByText('HOME 으로').closest('a')?.getAttribute('href')).toBe('/')
    expect(view.container.querySelector('.st-slot')).toBeNull()
  })

  it('화면 안 링크 주소 — 화면 id · 모듈 주소', () => {
    expect(pathFor('voc')).toBe('/voc')
    expect(pathFor('reference_integrity')).toBe('/dynamic_capa')
    expect(pathFor('mod-demo_ok-main')).toBe('/mod-demo_ok-main')
    expect(pathFor('nope')).toBeNull()
  })
})
