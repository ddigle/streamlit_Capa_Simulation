// Purpose: 생산 계획 — 공식버전이 없어 편집본을 못 열면(404 no_official) 거절 상자 대신 지금 화면처럼 탭 없이 회색 한 줄 · 조건 줄 · SC-01 알림을 세운다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { PlanApiError } from './api.ts'

const asked = vi.hoisted(() => ({ views: [] as string[] }))

// 편집본 열기(POST /plan/workspaces)는 서버처럼 404 no_official 로 답한다.
vi.stubGlobal(
  'fetch',
  vi.fn(() =>
    Promise.resolve(
      new Response(JSON.stringify({ error: 'no_official', message: '공식버전이 없습니다.' }), {
        status: 404,
        headers: { 'X-Capa-Api': '1', 'Content-Type': 'application/json' },
      }),
    ),
  ),
)
vi.mock('../../api/client.ts', async (load) => ({
  ...(await load<typeof import('../../api/client.ts')>()),
  getJson: (path: string) => {
    asked.views.push(path)
    return Promise.resolve({
      blocks: {
        'load_conversion/title': { items: ['생산 계획'] },
        'load_conversion/conditions': { items: ['올라온 리비전 없음', '선택 · 25.01–30.12'], rows: [], selected: [202501, 203012] },
        'load_conversion/error': { code: 'ST-20', message: '기준정보를 불러오지 못했습니다: …', mark: null, next: null, line: '공식버전 없음' },
        'load_conversion/alerts': { items: [{ code: 'SC-01', level: 'warning', text: '공식버전이 없습니다', scope: 'session' }] },
      },
      meta: { today: null, period: [202501, 203012], revision: null, source: '' },
    })
  },
}))

const { default: LoadConversion } = await import('./index.tsx')

afterEach(() => {
  cleanup()
  asked.views = []
  vi.mocked(fetch).mockClear()
})

describe('생산 계획 공식버전 없음', () => {
  it('falls back to the same scene when the workspace open is refused as no_official', async () => {
    appStore.setState({ revision: 'r-gone', period: [202501, 203012], resolved: true })
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const { container } = render(
      <QueryClientProvider client={client}>
        <LoadConversion />
      </QueryClientProvider>,
    )
    await waitFor(() => expect(container.querySelector('.capa-empty-line')?.textContent).toBe('공식버전 없음'))
    expect(fetch).toHaveBeenCalledTimes(1)
    expect(container.querySelector('.capa-data-error')).toBeNull()
  })

  it('is the reason the workspace did not open', async () => {
    const { isNoOfficial } = await import('./api.ts')
    expect(isNoOfficial(new PlanApiError(404, 'no_official', 'x'))).toBe(true)
    expect(isNoOfficial(new PlanApiError(404, 'revision_not_found', 'x'))).toBe(false)
    expect(isNoOfficial(new Error('x'))).toBe(false)
  })

  it('draws the grey line without tabs or a refusal box and notes the conditions and SC-01', async () => {
    appStore.setState({ revision: null, period: [202501, 203012], resolved: true })
    const noteConditions = vi.spyOn(appStore.getState(), 'noteConditions')
    const ingest = vi.spyOn(alertsStore.getState(), 'ingest')
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const { container } = render(
      <QueryClientProvider client={client}>
        <LoadConversion />
      </QueryClientProvider>,
    )
    await waitFor(() => expect(container.querySelector('.capa-empty-line')).not.toBeNull())
    expect(container.querySelector('.capa-empty-line')?.textContent).toBe('공식버전 없음')
    expect(container.querySelector('.capa-data-error')).toBeNull()
    expect(container.querySelector('[role=tablist]')).toBeNull()
    expect(asked.views).toEqual(['/views/load-conversion?from=202501&to=203012'])
    // 껍데기 상태가 리비전 없이 섰으면 편집본을 열지 않는다(404 콘솔 리소스 오류 없음).
    expect(fetch).not.toHaveBeenCalled()
    expect(noteConditions).toHaveBeenCalledWith('load_conversion', expect.objectContaining({ items: ['올라온 리비전 없음', '선택 · 25.01–30.12'] }))
    expect(ingest).toHaveBeenCalledWith([expect.objectContaining({ code: 'SC-01' })], { title: '생산 계획', href: 'load_conversion' })
    expect(container.querySelector('h1')?.textContent).toBe('생산 계획')
  })
})
