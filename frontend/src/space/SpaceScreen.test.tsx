// Purpose: 시험 — Space 화면 덮개(SpaceScreen).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ComponentArgs, EditorModule } from './bridge.ts'
import { floorParam, SpaceScreen, type SpaceNotice } from './SpaceScreen.tsx'

const FLOORS = [
  { label: 'C1 1F', param: 'C1-1F', inactive: false, selectable: true },
  { label: 'C1 2F', param: 'C1-2F', inactive: false, selectable: true },
  { label: 'C1 3F', param: 'C1-3F', inactive: true, selectable: false },
]
let editToggle: { label: string; help: string; lock: string | null; visible: boolean } = {
  label: '배치 편집',
  help: '호기·반입구·문·영역을 끌어 놓아',
  lock: null,
  visible: true,
}

const COMPARE_LOCK = '공식 배치를 보는 중입니다 — 가정 설비 시나리오를 고르면 공식과 견줍니다.'
const ARRIVAL_HELP = '층 도면의 반입 전 호기에 반입 일정을 씁니다.'

function view(key: string, epoch: string, asOf: string) {
  const fab = key.startsWith('space_fab')
  const editing = key.includes('editor')
  return {
    editor: { key, data: { epoch, asOf, mode: editing ? 'edit' : 'view' }, events: ['asOf', 'navigate'] },
    meta: {
      today: '2026-12-02',
      asOf,
      asOfRange: ['2025-12-02', '2027-12-02'],
      basis: '공정구분',
      scenario: {},
      floors: FLOORS,
      floorJump: '층 바로 가기',
      toggles: {
        edit: editToggle,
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
let refuseApply = false
// 서버 `verdict_payload` 의 막힌 칸 한 줄 · `sheet_alerts` 의 EQ-25 꼴.
const BLOCKED = { id: 'U-1', col: '반입일정', text: '2026-08-01', rule: 'schedule_order', message: '제진대·물류·반입·Qual 일정 순서가 올바르지 않습니다' }
const EQ25 = { code: 'EQ-25', kind: 'event', level: 'check', short: 'U-1 반입일정 2026-08-01 — 제진대·물류·반입·Qual 일정 순서가 올바르지 않습니다' }

beforeEach(() => {
  requested = []
  refuseApply = false
  editToggle = { label: '배치 편집', help: '호기·반입구·문·영역을 끌어 놓아', lock: null, visible: true }
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      requested.push(`${init?.method ?? 'GET'} ${url}`)
      if (url.endsWith('/space/editor/assets')) return Promise.resolve(envelope({ html: '<div class="sle"></div>', css: '', digest: 'd', module: '/space/editor/module/d.js' }))
      if (url.includes('/space/fab/view')) return Promise.resolve(envelope(view('space_fab_viewer', 'fab|1', '2026-12-02')))
      if (url.includes('/space/fab/editor')) return Promise.resolve(envelope(view('space_fab_editor', 'fab-edit|1', '2026-12-02')))
      const floor = /\/space\/floors\/([^/]+)\/(view|editor)(?:\?asOf=([0-9-]+))?/.exec(url)
      if (floor) {
        const kind = floor[2] === 'editor' ? 'editor' : 'viewer'
        const key = `space_layout_${kind}_${String(floor[1]).replace('-', '_')}`
        return Promise.resolve(envelope(view(key, `${kind}|${floor[1]}`, floor[3] ?? '2026-12-02')))
      }
      if (url.includes('/sheet-check')) {
        const sent = JSON.parse(String(init?.body)) as { epoch: string; seq: number; mount?: string }
        return Promise.resolve(
          envelope({ verdict: { epoch: sent.epoch, mount: sent.mount ?? '', seq: sent.seq, blocked: [BLOCKED], follow: [] }, alerts: [{ ...EQ25, cause: '「호기 정보」 칸 확정' }] }),
        )
      }
      if (url.includes('/apply') && refuseApply) {
        const sent = JSON.parse(String(init?.body)) as { epoch: string }
        return Promise.resolve(envelope({ accepted: false, message: '', draft: null, sheetRefused: { epoch: sent.epoch, nonce: 'n-1', blocked: [BLOCKED], follow: [] }, alerts: [] }))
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
    const why = (input: HTMLInputElement) => document.getElementById(input.closest('label')?.getAttribute('aria-describedby') ?? '')?.textContent
    expect(compare.closest('label')?.getAttribute('title')).toBeNull()
    expect(why(compare)).toBe(COMPARE_LOCK)
    expect(arrival.disabled).toBe(false)
    expect(why(arrival)).toBe(ARRIVAL_HELP)
  })

  it('배치 편집은 층 · FAB 이 따로다 — FAB 편집 중 블록으로 연 층은 층 보기로 열린다', async () => {
    const { calls, screen } = setup()
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_fab_viewer'))
    act(() => (screen.getByTestId('capa-space-edit') as HTMLInputElement).click())
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_fab_editor'))
    act(() => calls.at(-1)?.setTriggerValue('navigate', { epoch: 'fab-edit|1', target: 'C1 2F', discard: false }))
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_viewer_C1_2F'))
    expect((screen.getByTestId('capa-space-edit') as HTMLInputElement).checked).toBe(false)
    expect(requested.some((line) => line.includes('/space/floors/C1-2F/editor'))).toBe(false)
  })

  it('층 바로 가기는 고를 수 있는 층만 싣고, FAB 에서는 비어 있다', async () => {
    const { calls, screen } = setup()
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_fab_viewer'))
    const select = screen.getByTestId('capa-space-floor') as HTMLSelectElement
    const options = Array.from(select.options).filter((option) => !option.hidden)
    expect(options.map((option) => option.textContent)).toEqual(['C1 1F', 'C1 2F'])
    expect(select.value).toBe('')
    expect(select.getAttribute('aria-label')).toBe('층 바로 가기')
  })

  it('저장 등급이 아니면 배치 편집을 세우지 않고, 잠기면 끈 채 꺼진 칸이다', async () => {
    editToggle = { ...editToggle, visible: false }
    const hidden = setup('C1-1F')
    await waitFor(() => expect(hidden.calls.at(-1)?.key).toBe('space_layout_viewer_C1_1F'))
    expect(hidden.screen.queryByTestId('capa-space-edit')).toBeNull()
    cleanup()
    editToggle = { ...editToggle, visible: true, lock: '최신 r3 을 불러온 뒤 고칩니다.' }
    const locked = setup('C1-1F')
    await waitFor(() => expect(locked.calls.at(-1)?.key).toBe('space_layout_viewer_C1_1F'))
    const edit = locked.screen.getByTestId('capa-space-edit') as HTMLInputElement
    expect(edit.disabled).toBe(true)
    expect(document.getElementById(edit.closest('label')?.getAttribute('aria-describedby') ?? '')?.textContent).toBe('최신 r3 을 불러온 뒤 고칩니다.')
  })

  it('placeControls 가 있으면 조건 칸을 그 자리에 놓고 맨 위 한 줄을 세우지 않는다', async () => {
    const calls: ComponentArgs[] = []
    const module: EditorModule = { default: (component) => void calls.push(component) }
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const screen = render(
      <QueryClientProvider client={client}>
        <SpaceScreen
          initialFloor="C1-1F"
          loadModule={() => Promise.resolve(module)}
          placeControls={({ box, conditions }) => (
            <>
              <aside data-testid="slot-box">{box}</aside>
              <aside data-testid="slot-card">{conditions}</aside>
            </>
          )}
        />
      </QueryClientProvider>,
    )
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_viewer_C1_1F'))
    expect(screen.container.querySelector('[role=toolbar]')).toBeNull()
    expect(screen.getByTestId('slot-box').querySelector('[data-testid=capa-space-edit]')).not.toBeNull()
    expect(screen.getByTestId('slot-card').querySelector('[data-testid=capa-space-basis]')).not.toBeNull()
  })

  it('색 기준 · 반입 일정 칸은 질의로 간다 — 반입 일정은 층 보기에서만 싣는다', async () => {
    const { calls, screen } = setup('C1-1F')
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_viewer_C1_1F'))
    const basis = screen.getByTestId('capa-space-basis') as HTMLSelectElement
    act(() => {
      basis.value = '투자Capa'
      basis.dispatchEvent(new Event('change', { bubbles: true }))
    })
    await waitFor(() =>
      expect(requested.some((line) => line.includes(`basis=${encodeURIComponent('투자Capa')}`))).toBe(true),
    )
    act(() => (screen.getByTestId('capa-space-arrival') as HTMLInputElement).click())
    await waitFor(() =>
      expect(requested.some((line) => /\/space\/floors\/C1-1F\/view\?.*arrival=1/.test(line))).toBe(true),
    )
    act(() => (screen.getByTestId('capa-space-edit') as HTMLInputElement).click())
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_editor_C1_1F'))
    expect(requested.filter((line) => line.includes('/editor')).every((line) => !line.includes('arrival='))).toBe(true)
  })

  it('pick 은 그린 epoch 의 것만 쥔다', async () => {
    const { calls, screen } = setup('C1-1F')
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_viewer_C1_1F'))
    const host = screen.getByTestId('capa-space-screen')
    act(() => calls.at(-1)?.setTriggerValue('pick', { epoch: 'old', id: 'DEMO-1' }))
    expect(host.dataset['picked']).toBeUndefined()
    act(() => calls.at(-1)?.setTriggerValue('pick', { epoch: 'viewer|C1-1F', id: 'DEMO-2' }))
    expect(host.dataset['picked']).toBe('DEMO-2')
  })

  it('「호기 정보」 창 칸 확인은 판정을 같은 epoch 섬 data(sheetVerdict)로 다시 부르고 EQ-25 를 알린다 — 막힌 칸 적용 거부는 sheetRefused 만(적용 거부 알림 없음)', async () => {
    refuseApply = true
    const { calls, notices } = setup('C1-1F')
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_viewer_C1_1F'))
    const cells = [{ id: 'U-1', col: '반입일정', text: '2026-08-01' }]
    // 옛 epoch 요청은 보내지 않는다.
    act(() => calls.at(-1)?.setTriggerValue('sheetCheck', { epoch: 'viewer|old', seq: 1, base: 0, mount: 'm1', cells }))
    expect(requested.some((line) => line.includes('/sheet-check'))).toBe(false)
    const before = calls.length
    act(() => calls.at(-1)?.setTriggerValue('sheetCheck', { epoch: 'viewer|C1-1F', seq: 1, base: 0, mount: 'm1', cells }))
    await waitFor(() => expect(calls.length).toBeGreaterThan(before))
    expect(calls.at(-1)?.data['sheetVerdict']).toEqual({ epoch: 'viewer|C1-1F', mount: 'm1', seq: 1, blocked: [BLOCKED], follow: [] })
    expect(notices.filter((notice) => notice.code === 'EQ-25').map((notice) => notice.text)).toEqual([EQ25.short])
    expect(requested.some((line) => line.startsWith('POST') && line.includes('/space/floors/C1-1F/sheet-check'))).toBe(true)
    const after = calls.length
    act(() => calls.at(-1)?.setTriggerValue('apply', { epoch: 'viewer|C1-1F', changes: [], cells }))
    await waitFor(() => expect(calls.length).toBeGreaterThan(after))
    expect(calls.at(-1)?.data['sheetRefused']).toEqual({ epoch: 'viewer|C1-1F', nonce: 'n-1', blocked: [BLOCKED], follow: [] })
    expect(notices.some((notice) => notice.code === 'space-apply')).toBe(false)
  })

  it('apply 는 적용 창구로 보내고 그 답을 알린다', async () => {
    const { calls, notices } = setup('C1-1F')
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_viewer_C1_1F'))
    act(() => calls.at(-1)?.setTriggerValue('apply', { epoch: 'view|C1-1F', changes: [] }))
    await waitFor(() => expect(notices.map((notice) => notice.code)).toContain('space-apply'))
    expect(requested.some((line) => line.startsWith('POST') && line.includes('/space/floors/C1-1F/apply'))).toBe(true)
  })
})
