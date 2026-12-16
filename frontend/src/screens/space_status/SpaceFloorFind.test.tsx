// Purpose: 시험 — 층 보기 도구 줄 「설비 찾기」(새 화면): 섬에 얹는 후보, 다른 층 열기 · 이 층의 도면 밖 설비 알림, 층 사용 초안 지킴(앱 안 확인창), 얹지 않는 도면.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ComponentArgs, EditorModule } from '../../space/bridge.ts'
import { screenValues } from '../../state/screenValues.ts'
import { SpaceStatusScreen, type LayerLink, type SpaceNotice } from './SpaceStatusScreen.tsx'

const FLOORS = [
  { label: 'C1 1F', param: 'C1-1F', inactive: false, selectable: true },
  { label: 'C1 2F', param: 'C1-2F', inactive: false, selectable: true },
]
const REFUSED = '저장하지 않은 층 사용 편집이 있어 「C1 1F」 층을 열지 않았습니다.'

function drawing(scope: 'fab' | 'floor', floor: string, kind: 'viewer' | 'editor', focus: { id: string; token: string } | null = null) {
  const key = scope === 'fab' ? 'space_fab_viewer' : `space_layout_${kind}_${floor}`
  return {
    editor: { key, data: { epoch: `${scope}|${floor}|${kind}`, scope, mode: kind === 'editor' ? 'edit' : 'view', ...(scope === 'fab' ? { find: { floors: [], units: [] } } : focus ? { focus } : {}) }, events: [] },
    meta: {
      today: '2026-12-02',
      asOf: '2026-12-02',
      asOfRange: ['2025-12-02', '2027-12-02'],
      basis: '공정구분',
      floors: FLOORS,
      floorJump: '층 바로 가기',
      toggles: {
        edit: { label: '배치 편집', help: '끌어 놓아 고칩니다', lock: null, visible: true },
        compare: { label: '공식과 견주기', help: '견줍니다', lock: null },
        arrival: { label: '반입 일정', help: '반입 일정', lock: null },
      },
      pending: false,
      draftId: null,
      generation: 1,
      rebuilt: null,
      stamp: 'S-1',
    },
  }
}

const TARGETS = {
  'DEMO-EQ-01': { floor: 'C1-2F', place: 'placed', focus: 'DEMO-EQ-01', message: null },
  'DEMO-EQ-07': { floor: 'C1-1F', place: 'placed', focus: 'DEMO-EQ-07', message: null },
  'DEMO-MOD-1C': { floor: 'C1-2F', place: 'excluded', focus: 'DEMO-MOD-1A', message: '「DEMO-MOD-1C」 C1 2F · 레이아웃 제외 · 묶음으로 맞춤' },
  'DEMO-TRAY': { floor: 'C1-2F', place: 'unplaced', focus: null, message: '「DEMO-TRAY」 C1 2F · 미배치(좌표 없음)' },
}
const FIND = { floors: ['C1 2F', 'C1 1F'], units: [['DEMO-EQ-01', 0], ['DEMO-EQ-07', 1], ['DEMO-MOD-1C', 0], ['DEMO-TRAY', 0]] }
const SCREEN_VIEW = {
  blocks: {},
  meta: { today: '2026-12-02', asOf: '2026-12-02', basis: '공정구분' },
  screen: {
    floorList: {
      label: '층 목록',
      help: 'h',
      toggle: { label: '사용 편집', visible: true, lock: null, help: '층마다 사용' },
      active: { columns: [{ name: '동', kind: 'text', help: null }], rows: [['C1'], ['C1']], floors: ['C1-1F', 'C1-2F'] },
      inactive: null,
      inactiveLabel: null,
    },
    search: { label: '설비 찾기', targets: TARGETS },
    card: { label: '색 기준', help: '도면 상자', options: ['공정구분', '투자Capa'], locked: {}, value: '공정구분', groups: [], capaEmpty: null },
    fabButton: { label: 'FAB 전체', help: 'FAB 전체 배치로' },
    exited: null,
  },
}
const EDITOR = {
  version: 1,
  rows: FLOORS.map((floor) => ({ floor: floor.param, 동: 'C1', 층: floor.label.slice(3), use: true, reason: null, units: 0, placed: 0, unplaced: 0 })),
  reasonMax: 20,
  buildings: ['C1'],
  bulk: [{ value: 'ACTIVE', label: '사용' }, { value: 'UNUSED', label: '사용 안 함' }],
  help: { save: 's', use: 'u', reason: 'r', units: 'n', placed: 'p', unplaced: 'q', confirm: 'c' },
  openLost: '적용하지 않은 편집이 사라집니다 — Space 현황 · 층 사용 편집',
  openDiscardLabel: '변경을 버리고 열기',
  openRefused: { 'C1-1F': REFUSED, 'C1-2F': REFUSED },
}
const IDLE = { pending: false, idle: { mark: '저장할 배치 변경 없음', detailsHelp: 'd', saveHelp: 's', discardHelp: 'x' }, notePlaceholder: 'm', noteLabel: '변경 메모', savedByLabel: '저장자(선택)', savedByPlaceholder: 'n', draftId: null, generation: 0, rebuilt: null }

let requested: string[] = []
// 화면 묶음 답을 붙든다(풀 함수들) — 후보가 도면보다 늦게 오는 장면.
let holdView = false
let heldViews: (() => void)[] = []

function envelope(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

beforeEach(() => {
  requested = []
  holdView = false
  heldViews = []
  screenValues.setState({ values: {} })
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input)
      requested.push(url)
      if (url.includes('/equipment-scenarios/edits')) return Promise.resolve(envelope({ unsaved: false, discard: 'd', discard_help: 'h' }))
      if (url.includes('/space/stamp')) return Promise.resolve(envelope({ stamp: 'S-1' }))
      if (url.endsWith('/space/editor/assets')) return Promise.resolve(envelope({ html: '<div></div>', css: '', digest: 'd', module: '/m.js' }))
      if (url.includes('/views/space-status')) {
        if (holdView) return new Promise<Response>((resolve) => heldViews.push(() => resolve(envelope(SCREEN_VIEW))))
        return Promise.resolve(envelope(SCREEN_VIEW))
      }
      if (url.includes('/space/floor-states')) return Promise.resolve(envelope(EDITOR))
      if (url.includes('/space/draft')) return Promise.resolve(envelope(IDLE))
      if (url.includes('/space/fab/view')) return Promise.resolve(envelope(drawing('fab', '', 'viewer')))
      const floor = /\/space\/floors\/([^/?]+)\/(view|editor)/.exec(url)
      if (floor) {
        const asked = new URL(url, 'http://localhost').searchParams
        const focus = asked.has('focus') ? { id: asked.get('focus') ?? '', token: asked.get('focusToken') ?? '' } : null
        return Promise.resolve(envelope(drawing('floor', floor[1] ?? '', floor[2] === 'editor' ? 'editor' : 'viewer', focus)))
      }
      return Promise.resolve(envelope(null, 404))
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function setup(initialFloor: string | null) {
  const calls: ComponentArgs[] = []
  const module: EditorModule = { default: (component) => void calls.push(component) }
  const notices: SpaceNotice[] = []
  const floors: (string | null)[] = []
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const tree = (link: LayerLink | null) => (
    <QueryClientProvider client={client}>
      <SpaceStatusScreen
        initialFloor={initialFloor}
        onFloorChange={(floor) => floors.push(floor)}
        onNotice={(notice) => notices.push(notice)}
        loadModule={() => Promise.resolve(module)}
        link={link}
      />
    </QueryClientProvider>
  )
  const view = render(tree(null))
  const data = () => calls.at(-1)?.data ?? {}
  const pick = async (name: string, discard = false) => {
    await act(async () => {
      calls.at(-1)?.setTriggerValue('find', { epoch: data()['epoch'], name, discard })
      await Promise.resolve()
    })
  }
  return { view, calls, notices, floors, data, pick, follow: (link: LayerLink) => view.rerender(tree(link)) }
}

describe('층 보기 설비 찾기', () => {
  it('층 보기 섬에 모든 층의 후보를 얹는다 — FAB 도면은 서버 data 그대로이고 층 배치 편집에는 없다', async () => {
    const { view, calls, data } = setup('C1-2F')
    await waitFor(() => expect(data()).toMatchObject({ epoch: 'floor|C1-2F|viewer', find: FIND }))
    expect('openConfirm' in data()).toBe(false)
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(data()['epoch']).toBe('floor|C1-2F|editor'))
    expect('find' in data()).toBe(false)
    fireEvent.click(view.getByTestId('capa-space-fab'))
    await waitFor(() => expect(data()['epoch']).toBe('fab||viewer'))
    expect(data()['find']).toEqual({ floors: [], units: [] })
    expect(calls.some((call) => call.data['scope'] === 'fab' && 'openConfirm' in call.data)).toBe(false)
  })

  it('후보가 도면보다 늦으면 null 을 얹어 칸을 잠근 채 세우고, 오면 같은 도면에 채운다', async () => {
    holdView = true
    const { data } = setup('C1-2F')
    await waitFor(() => expect(data()).toMatchObject({ epoch: 'floor|C1-2F|viewer', find: null }))
    await act(async () => {
      for (const release of heldViews) release()
      await Promise.resolve()
    })
    await waitFor(() => expect(data()['find']).toEqual(FIND))
  })

  it('다른 층 설비를 고르면 그 층을 맞춤과 함께 연다', async () => {
    const { data, pick, floors } = setup('C1-2F')
    await waitFor(() => expect(data()['find']).toEqual(FIND))
    await pick('DEMO-EQ-07')
    await waitFor(() => expect(floors.at(-1)).toBe('C1-1F'))
    await waitFor(() => expect(requested.some((url) => url.includes('/space/floors/C1-1F/view') && url.includes('focus=DEMO-EQ-07'))).toBe(true))
  })

  it('찾은 층에서 배치 편집을 켰다 끄면 앞서 찾은 설비로 다시 맞추지 않는다 — 맞춤은 찾은 때 한 번이고, 다시 찾으면 또 맞춘다', async () => {
    const { view, data, pick } = setup('C1-2F')
    await waitFor(() => expect(data()['find']).toEqual(FIND))
    await pick('DEMO-EQ-07')
    await waitFor(() => expect(data()).toMatchObject({ epoch: 'floor|C1-1F|viewer', focus: { id: 'DEMO-EQ-07' } }))
    // 그 층에서 또 찾은 호기는 섬이 제자리에서 맞춰 화면이 모른다 — 화면이 쥔 맞춤은 앞 설비의 것이다.
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(data()['epoch']).toBe('floor|C1-1F|editor'))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(data()['epoch']).toBe('floor|C1-1F|viewer'))
    expect('focus' in data()).toBe(false)
    await pick('DEMO-EQ-01')
    await waitFor(() => expect(data()).toMatchObject({ epoch: 'floor|C1-2F|viewer', focus: { id: 'DEMO-EQ-01' } }))
  })

  it('이 층의 도면 밖 설비 — 까닭을 알리고, 맞출 묶음이 없으면 도면을 다시 묻지 않고, 있으면 그 묶음으로 맞춘다', async () => {
    const { data, pick, floors, notices } = setup('C1-2F')
    await waitFor(() => expect(data()['find']).toEqual(FIND))
    const before = requested.filter((url) => url.includes('/space/floors/')).length
    await pick('DEMO-TRAY')
    expect(notices.at(-1)).toMatchObject({ code: 'SP-SEARCH', text: TARGETS['DEMO-TRAY'].message })
    expect(requested.filter((url) => url.includes('/space/floors/'))).toHaveLength(before)
    await pick('DEMO-MOD-1C')
    expect(notices.at(-1)?.text).toContain('묶음으로 맞춤')
    await waitFor(() => expect(requested.some((url) => url.includes('/space/floors/C1-2F/view') && url.includes('focus=DEMO-MOD-1A'))).toBe(true))
    expect(floors.filter((floor) => floor !== null && floor !== 'C1-2F')).toEqual([])
  })

  it('층 사용 초안을 든 채 온 층 — 섬에 확인 글을 얹지 않고, 이 층 설비는 묻지 않으며, 다른 층은 앱 안 확인창이 묻는다. 「확인」 한 것만 초안을 버리고 연다', async () => {
    const native = vi.fn<() => boolean>(() => true)
    vi.stubGlobal('confirm', native)
    const { view, calls, data, pick, floors, notices, follow } = setup(null)
    await waitFor(() => expect(view.getByTestId('capa-space-floor-edit')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space-floor-editor')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-editor').querySelector('tr[data-floor=C1-2F] input[type=checkbox]') as HTMLInputElement)
    await waitFor(() => expect(view.getByText('바뀐 층 1개')).toBeTruthy())
    // 필요 단축 일정 「도면에서 보기」 는 초안을 둔 채 층을 연다 — 층 보기에서 초안이 살아 있는 길이다.
    follow({ nonce: 1, floor: 'C1-2F', process: null, target: null })
    await waitFor(() => expect(data()).toMatchObject({ epoch: 'floor|C1-2F|viewer', find: FIND }))
    expect('openConfirm' in data()).toBe(false)
    const ask = () => document.querySelector<HTMLDialogElement>('dialog[data-key=space_floor_open]') as HTMLDialogElement
    // 섬이 받는 말 — 열지 않고 걷으면 섬이 적어 둔 「… 여는 중…」 을 걷으라고 한 번 알린다(act 'stay').
    const acts: string[] = []
    const root = calls.at(-1)?.parentElement as ShadowRoot
    root.addEventListener('capa-island-command', (sent) => acts.push((sent as CustomEvent<{ act: string }>).detail.act))
    await pick('DEMO-TRAY')
    expect(notices.at(-1)?.code).toBe('SP-SEARCH')
    expect(ask().open).toBe(false)
    await pick('DEMO-EQ-07')
    expect(ask().open).toBe(true)
    expect(ask().querySelector('h2')?.textContent).toBe('C1 1F 열기')
    fireEvent.click(ask().querySelector('[data-key=space_floor_open_cancel]') as HTMLElement)
    expect(ask().open).toBe(false)
    expect(acts).toEqual(['stay'])
    expect(floors.at(-1)).toBe('C1-2F')
    expect(screenValues.getState().values['space_status::floorState.draft']).not.toBeNull()
    await pick('DEMO-EQ-07')
    fireEvent.click(ask().querySelector('[data-key=space_floor_open_confirm]') as HTMLElement)
    await waitFor(() => expect(floors.at(-1)).toBe('C1-1F'))
    expect(screenValues.getState().values['space_status::floorState.draft']).toBeNull()
    expect(notices.filter((told) => told.text === REFUSED)).toEqual([])
    expect(native).not.toHaveBeenCalled()
  })
})
