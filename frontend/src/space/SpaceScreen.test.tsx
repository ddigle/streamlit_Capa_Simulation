import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ComponentArgs, EditorModule } from './bridge.ts'
import { floorParam, SpaceScreen, type SpaceNotice } from './SpaceScreen.tsx'

const FLOORS = [
  { label: 'C1 1F', param: 'C1-1F', inactive: false },
  { label: 'C1 2F', param: 'C1-2F', inactive: false },
  { label: 'C1 3F', param: 'C1-3F', inactive: true },
]

const COMPARE_LOCK = '공식 배치를 보는 중입니다 — 가정 설비 시나리오를 고르면 공식과 견줍니다.'
const ARRIVAL_HELP = '층 도면의 반입 전 호기에 반입 일정을 씁니다.'

function view(key: string, epoch: string, asOf: string) {
  const fab = key.startsWith('space_fab')
  return {
    editor: { key, data: { epoch, asOf, mode: 'view' }, events: ['asOf', 'navigate'] },
    meta: {
      today: '2026-12-02',
      asOf,
      asOfRange: ['2025-12-02', '2027-12-02'],
      basis: '공정구분',
      scenario: {},
      floors: FLOORS,
      toggles: {
        compare: { label: '공식과 견주기', help: '옮긴 호기의 공식 자리', lock: COMPARE_LOCK },
        arrival: { label: '반입 일정', help: ARRIVAL_HELP, lock: fab ? '층 도면에서 씁니다.' : null },
      },
    },
  }
}

function envelope(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

let requested: string[] = []

beforeEach(() => {
  requested = []
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      requested.push(`${init?.method ?? 'GET'} ${url}`)
      if (url.endsWith('/space/editor/assets')) return Promise.resolve(envelope({ html: '<div class="sle"></div>', css: '', digest: 'd', module: '/space/editor/module/d.js' }))
      if (url.includes('/space/fab/view')) return Promise.resolve(envelope(view('space_fab_viewer', 'fab|1', '2026-12-02')))
      const floor = /\/space\/floors\/([^/]+)\/view(?:\?asOf=([0-9-]+))?/.exec(url)
      if (floor) {
        const key = `space_layout_viewer_${String(floor[1]).replace('-', '_')}`
        return Promise.resolve(envelope(view(key, `view|${floor[1]}`, floor[2] ?? '2026-12-02')))
      }
      if (url.includes('/apply')) return Promise.resolve(envelope({ accepted: true, message: '편집본에 담았습니다(쓰지 않음)', draft: { changes: 1 } }))
      return Promise.resolve(envelope(null, 404))
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function setup(initialFloor: string | null = null) {
  const calls: ComponentArgs[] = []
  const module: EditorModule = { default: (component) => void calls.push(component) }
  const notices: SpaceNotice[] = []
  const floors: (string | null)[] = []
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const screen = render(
    <QueryClientProvider client={client}>
      <SpaceScreen
        initialFloor={initialFloor}
        loadModule={() => Promise.resolve(module)}
        onNotice={(notice) => notices.push(notice)}
        onFloorChange={(floor) => floors.push(floor)}
      />
    </QueryClientProvider>,
  )
  return { calls, notices, floors, screen }
}

describe('SpaceScreen', () => {
  it('층 낱말을 주소 꼴로 바꾼다', () => {
    expect(floorParam('C1 3F')).toBe('C1-3F')
  })

  it('FAB 블록 navigate(그린 epoch) 로 그 층을 열고, 비활성 · 옛 epoch 는 열지 않는다', async () => {
    const { calls, floors } = setup()
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_fab_viewer'))
    const fab = calls.at(-1)
    act(() => fab?.setTriggerValue('navigate', { epoch: 'old', target: 'C1 2F', discard: false }))
    act(() => fab?.setTriggerValue('navigate', { epoch: 'fab|1', target: 'C1 3F', discard: false }))
    expect(floors).toEqual([])
    act(() => fab?.setTriggerValue('navigate', { epoch: 'fab|1', target: 'C1 2F', discard: false }))
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_viewer_C1_2F'))
    expect(floors).toEqual(['C1-2F'])
  })

  it('페이더를 놓은 asOf 로 같은 층을 다시 묻고 섬을 내리지 않는다', async () => {
    const { calls } = setup('C1-1F')
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_viewer_C1_1F'))
    const first = calls.at(-1)
    act(() => first?.setStateValue('asOf', '2026-12-20'))
    await waitFor(() => expect(calls.at(-1)?.data['asOf']).toBe('2026-12-20'))
    expect(requested.some((line) => line.includes('/space/floors/C1-1F/view?asOf=2026-12-20'))).toBe(true)
    expect(calls.at(-1)?.parentElement).toBe(first?.parentElement)
  })

  it('잠긴 토글은 끈 채 꺼진 칸이고 풍선이 까닭이다 — 풀린 토글은 풍선이 설명이다', async () => {
    const { calls, screen } = setup('C1-1F')
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_viewer_C1_1F'))
    const compare = screen.getByTestId('capa-space-compare') as HTMLInputElement
    const arrival = screen.getByTestId('capa-space-arrival') as HTMLInputElement
    expect(compare.disabled).toBe(true)
    expect(compare.checked).toBe(false)
    expect(compare.closest('label')?.getAttribute('title')).toBe(COMPARE_LOCK)
    expect(arrival.disabled).toBe(false)
    expect(arrival.closest('label')?.getAttribute('title')).toBe(ARRIVAL_HELP)
  })

  it('apply 는 적용 창구로 보내고 그 답을 알린다', async () => {
    const { calls, notices } = setup('C1-1F')
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_viewer_C1_1F'))
    act(() => calls.at(-1)?.setTriggerValue('apply', { epoch: 'view|C1-1F', changes: [] }))
    await waitFor(() => expect(notices.map((notice) => notice.code)).toContain('space-apply'))
    expect(requested.some((line) => line.startsWith('POST') && line.includes('/space/floors/C1-1F/apply'))).toBe(true)
  })
})
