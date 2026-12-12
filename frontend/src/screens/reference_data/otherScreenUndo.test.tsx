// Purpose: 시험 — 기준 정보를 살려 둔 채 다른 화면(생산 계획)이 적용을 되돌려 편집본이 리비전과 같아지면(표지 「-」 · 판 오름) 화면이 다시 보일 때 화면 값을 다시 받는지 본다.
// 표지 「-」 는 저장 · 버리기로 편집본이 사라진 때와 같아 화면 값 질의가 낡혀지지 않는다(draftSource keepsEditQuery) — 받은 화면 값이 아직 적용한
// 편집을 든 편집본이면 다시 받아 내용 토큰이 바뀐 것을 보고 열린 편집 표를 다시 연다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, waitFor } from '@testing-library/react'
import { Activity, type ReactElement } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { appStore } from '../../state/app.ts'
import { draftStore, draftTicket, noteDraftHeader } from '../../state/draftSource.ts'

const { default: ReferenceData } = await import('./index.tsx')

const PERIOD: [number, number] = [202701, 202712]

/** 탭 편집본 하나(판 epoch · 적용한 표 changed)만 흉내 낸 서버 — 화면 값 받기 수를 센다. */
class FakeServer {
  epoch = 0
  changed: string[] = []
  views = 0

  applied(): void {
    this.epoch += 1
    this.changed = ['RQ_PKG_PLAN']
  }

  undone(): void {
    this.epoch += 1
    this.changed = []
  }

  mark(): string {
    return this.changed.length ? `e1.${this.epoch}.r3` : '-'
  }

  answer(method: string, path: string): unknown {
    if (method === 'GET' && path.startsWith('/views/reference-data/')) {
      this.views += 1
      return {
        blocks: {},
        meta: {},
        table: null,
        step: null,
        edit: {
          edit_id: 'e1',
          content_token: this.changed.length ? `t${this.epoch}` : 'pristine-1',
          order_digest: 'o',
          epoch: this.epoch,
          changed: [...this.changed],
        },
      }
    }
    return { blocks: {}, meta: {} }
  }
}

let server: FakeServer
let client: QueryClient

beforeEach(() => {
  server = new FakeServer()
  client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  vi.stubGlobal('fetch', async (input: string, init?: RequestInit) => {
    const url = new URL(input, 'http://capa.test')
    const data = server.answer(init?.method ?? 'GET', url.pathname.replace('/api/v1', ''))
    const headers = { 'X-Capa-Api': '1', 'X-Capa-Draft': server.mark(), 'Content-Type': 'application/json' }
    return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { headers })
  })
  draftStore.setState({ mark: null, seq: 0 })
  appStore.setState({ revision: 'r3', period: PERIOD, resolved: true, editsGen: 0, loads: 0 })
})

afterEach(() => {
  cleanup()
  client.clear()
  vi.unstubAllGlobals()
})

function screen(mode: 'visible' | 'hidden'): ReactElement {
  return (
    <QueryClientProvider client={client}>
      <Activity mode={mode}>
        <ReferenceData />
      </Activity>
    </QueryClientProvider>
  )
}

function heard(): void {
  noteDraftHeader(new Response(null, { headers: { 'X-Capa-Draft': server.mark() } }), draftTicket())
}

describe('다른 화면의 적용 되돌리기 뒤 기준 정보', () => {
  it('표지가 「-」 가 돼도 받은 화면 값이 적용한 편집을 들었으면 다시 보일 때 다시 받는다', async () => {
    server.applied()
    heard()
    const view = render(screen('visible'))
    await waitFor(() => expect(server.views).toBe(1))
    view.rerender(screen('hidden'))
    server.undone()
    heard()
    expect(draftStore.getState().mark).toBeNull()
    view.rerender(screen('visible'))
    await waitFor(() => expect(server.views).toBe(2))
  })

  it('적용한 편집이 없던 편집본이면 다시 보여도 다시 받지 않는다', async () => {
    const view = render(screen('visible'))
    await waitFor(() => expect(server.views).toBe(1))
    view.rerender(screen('hidden'))
    view.rerender(screen('visible'))
    await new Promise((done) => window.setTimeout(done, 50))
    expect(server.views).toBe(1)
  })
})
