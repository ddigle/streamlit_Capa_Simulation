// Purpose: 시험 — Space 현황 3D 개선 카드 잇기(3D 칸은 흉내): 개선 지도 상자가 없으면 단추 없음, 켤 때만 핀을 물음(질의 · 보는 날), 가정 잠김 · 범위 · 설비 시나리오 쌍 → 다시 물음,
// 기준일 칸이 없는 칸은 기본 범위, 저장을 못 읽으면 IM-08 알림, 「자세히」 → 보기 전용 카드 창, 핀 질의 짓기(improvePins.ts).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ImprovePin, ImprovePins, ImproveStore } from '../../improve/types.ts'
import type { EditorModule } from '../../space/bridge.ts'
import type { Space3DViewProps } from '../../space3d/Space3DView.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { islandAssumed, LOCKED_TEXT, pinsKey, pinsQuery, pinsRangeAfter, pinsShown } from './improvePins.ts'
import { SpaceStatusScreen } from './SpaceStatusScreen.tsx'

const hold = vi.hoisted(() => ({ props: null as Space3DViewProps | null }))

vi.mock('../../space3d/Space3DView.tsx', () => ({
  default: function FakeSpace3D(props: Space3DViewProps) {
    hold.props = props
    return <div data-testid="capa-space3d" data-floor={String(props.data['floor'] ?? '')} />
  },
}))

const TOGGLES = {
  edit: { label: '배치 편집', help: '끌어 놓아 고칩니다', lock: null, visible: true },
  compare: { label: '공식과 견주기', help: '견줍니다', lock: '공식 배치를 보는 중입니다' },
  arrival: { label: '반입 일정', help: '반입 일정', lock: null },
}
const FLOORS = [
  { label: 'C1 1F', param: 'C1-1F', inactive: false, selectable: true },
  { label: 'C1 2F', param: 'C1-2F', inactive: false, selectable: true },
]

/** 층 보기 도면 답 — days 가 참이면 3D 기준일 칸이 서는 data(오늘 · 범위)를 싣는다. */
function drawing(floor: string, days: boolean) {
  const label = floor.replace('-', ' ')
  return {
    editor: {
      key: `space_layout_viewer_${floor}`,
      data: {
        epoch: `viewer|${floor}|1`,
        mode: 'view',
        scope: 'floor',
        floor: label,
        asOf: '2026-12-02',
        ...(days ? { today: '2026-12-02', asOfMin: '2025-12-02', asOfMax: '2027-12-02' } : {}),
        print: { assumption: appStore.getState().equipment?.scenario === 'DEMO-가정' },
      },
      events: ['apply', 'navigate'],
    },
    meta: {
      today: '2026-12-02',
      asOf: '2026-12-02',
      asOfRange: ['2025-12-02', '2027-12-02'],
      basis: '공정구분',
      floors: FLOORS,
      floorJump: '층 바로 가기',
      toggles: TOGGLES,
      pending: false,
      draftId: null,
      generation: 1,
      rebuilt: null,
      stamp: 'S-1',
    },
  }
}

const SCREEN_VIEW = {
  blocks: {},
  meta: { today: '2026-12-02', asOf: '2026-12-02', basis: '공정구분' },
  screen: {
    floorList: {
      label: '층 목록',
      help: '행을 고르면 그 층이 열립니다.',
      toggle: { label: '사용 편집', visible: true, lock: null, help: '층마다 사용' },
      active: { columns: [{ name: '동', kind: 'text', help: null }], rows: [['C1'], ['C1']], floors: ['C1-1F', 'C1-2F'] },
      inactive: null,
      inactiveLabel: null,
    },
    search: { label: '설비 찾기', targets: {} },
    card: { label: '색 기준', help: '도면 상자', options: ['공정구분'], locked: {}, value: '공정구분', groups: [], capaEmpty: null },
    fabButton: { label: 'FAB 전체', help: 'FAB 전체 배치로' },
    exited: null,
  },
}

const IDLE = {
  pending: false,
  idle: { mark: '저장할 배치 변경 없음', detailsHelp: 'd', saveHelp: 's', discardHelp: 'x' },
  notePlaceholder: '변경 메모',
  noteLabel: '변경 메모',
  savedByLabel: '저장자(선택)',
  savedByPlaceholder: '저장자',
  draftId: null,
  generation: 0,
  rebuilt: null,
}

const READY: ImproveStore = { state: 'ready', error: null, next: null, why: null }
const PIN: ImprovePin = {
  no: 7,
  x: 12,
  y: 9,
  state: 'doing',
  cat: 1,
  title: 'DEMO 통로 정리',
  place: 'DEMO 베이 A',
  before: '2026-11-20',
  after: null,
  cover: { before: null, after: null },
  mine: true,
}
const LOCKED_WHY = '가정 배치에서는 개선 카드를 보이지 않습니다'

/** 핀 답 — 질의의 from · to 를 그대로 되돌리고(없으면 보는 날까지 30일), 가정 쌍이면 잠근다. */
function pinsAnswer(url: URL): ImprovePins {
  const asof = url.searchParams.get('asof') ?? '2026-12-02'
  const locked = appStore.getState().equipment?.scenario === 'DEMO-가정'
  return {
    floor: url.searchParams.get('floor') ?? '',
    asof,
    from: url.searchParams.get('from') ?? '2026-11-02',
    to: url.searchParams.get('to') ?? asof,
    locked: locked ? { why: LOCKED_WHY } : null,
    pins: locked ? [] : [PIN],
    categories: [{ id: 1, name: '안전', letter: '안', order: 1, retired: false, color: 'blue' }],
    store: state.store,
    ver: 1,
  }
}

/** 시험마다 바꾸는 서버 쪽 — 껍데기 상자 · 층 data 의 기준일 칸 · 저장 상태. */
const state = {
  groups: [] as { slug: string; title: string; icon: null; after: null; pages: string[] }[],
  days: true,
  store: READY,
}

let requested: string[] = []

function envelope(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), { status, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

const pinAsks = () => requested.filter((line) => line.includes('/improve/pins'))

beforeEach(() => {
  hold.props = null
  state.store = READY
  state.groups = [{ slug: 'improve', title: '개선', icon: null, after: null, pages: ['improve_map', 'improve_cards'] }]
  state.days = true
  requested = []
  screenValues.setState({ values: {} })
  alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
  appStore.setState({ equipment: { scenario: 'DEMO-공통', revision: 'R1' } })
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      requested.push(`${init?.method ?? 'GET'} ${url}`)
      if (url.includes('/shell/manifest')) return Promise.resolve(envelope({ react_groups: state.groups }))
      if (url.includes('/improve/pins')) return Promise.resolve(envelope(pinsAnswer(new URL(url, 'http://demo.invalid'))))
      if (url.includes('/equipment-scenarios/edits')) return Promise.resolve(envelope({ unsaved: false, discard: 'd', discard_help: 'h' }))
      if (url.includes('/space/stamp')) return Promise.resolve(envelope({ stamp: 'S-1' }))
      if (url.endsWith('/space/editor/assets')) return Promise.resolve(envelope({ html: '<div></div>', css: '', digest: 'd', module: '/m.js' }))
      if (url.includes('/views/space-status')) return Promise.resolve(envelope(SCREEN_VIEW))
      if (url.includes('/space/draft')) return Promise.resolve(envelope(IDLE))
      const floor = /\/space\/floors\/([^/?]+)\/view/.exec(url)
      if (floor) return Promise.resolve(envelope(drawing(floor[1] ?? '', state.days)))
      return Promise.resolve(envelope(null, 404))
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function setup() {
  const module: EditorModule = { default: () => undefined }
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  // 3D 를 켠 채 층을 연다(켬은 화면 값).
  writeScreenValue('space_status', 'view3d', true)
  const view = render(
    <QueryClientProvider client={client}>
      <SpaceStatusScreen initialFloor="C1-2F" onFloorChange={() => undefined} onNotice={() => undefined} loadModule={() => Promise.resolve(module)} link={null} />
    </QueryClientProvider>,
  )
  return { view }
}

const improve = () => hold.props?.improve

describe('Space 현황 3D 개선 카드', () => {
  it('개선 지도 상자가 없는 사람(끄개 off · 숨긴 화면)은 단추가 없고 핀을 묻지 않는다', async () => {
    state.groups = [{ slug: 'space', title: 'Space', icon: null, after: null, pages: ['space_status'] }]
    const { view } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    await waitFor(() => expect(requested.some((line) => line.includes('/shell/manifest'))).toBe(true))
    expect(improve()).toBeUndefined()
    expect(pinAsks()).toEqual([])
  })

  it('켤 때만 그린 층 · 그린 날로 묻고(범위는 따라감이라 싣지 않음), 핀 · 분류 · 범위 칸을 3D 칸에 넘긴다', async () => {
    const { view } = setup()
    await waitFor(() => expect(improve()?.on).toBe(false))
    expect(pinAsks()).toEqual([])
    act(() => improve()?.onToggle(true))
    await waitFor(() => expect(improve()?.pins.map((pin) => pin.no)).toEqual([7]))
    expect(pinAsks()).toEqual(['GET /api/v1/improve/pins?floor=C1-2F&asof=2026-12-02'])
    expect(improve()?.on).toBe(true)
    expect(improve()?.locked).toBeNull()
    expect(improve()?.categories.map((cat) => cat.letter)).toEqual(['안'])
    expect(improve()?.rangeField).toBeTruthy()
    expect(view.getByTestId('capa-space3d')).toBeTruthy()
  })

  it('범위를 멈추면 그 범위로, 설비 시나리오 쌍이 바뀌면 다시 묻고 — 가정 배치면 핀을 숨기고 까닭으로 잠근다', async () => {
    setup()
    await waitFor(() => expect(improve()).toBeTruthy())
    act(() => improve()?.onToggle(true))
    await waitFor(() => expect(improve()?.pins).toHaveLength(1))
    act(() => writeScreenValue('space_status', 'improve.range', { start: '2026-10-01', end: '2026-11-30' }))
    await waitFor(() => expect(pinAsks().at(-1)).toBe('GET /api/v1/improve/pins?floor=C1-2F&asof=2026-12-02&from=2026-10-01&to=2026-11-30'))
    act(() => appStore.setState({ equipment: { scenario: 'DEMO-가정', revision: 'R2' } }))
    await waitFor(() => expect(improve()?.locked).toBe(LOCKED_WHY))
    expect(improve()?.pins).toEqual([])
    expect(pinAsks()).toHaveLength(3)
  })

  it('가정 배치로 연 층은 켜기 전에도 잠긴다(층 보기 가정 표지 — 핀은 묻지 않음), 까닭은 서버 잠김 글과 같다', async () => {
    appStore.setState({ equipment: { scenario: 'DEMO-가정', revision: 'R2' } })
    setup()
    await waitFor(() => expect(improve()?.locked).toBe(LOCKED_WHY))
    expect(LOCKED_TEXT).toBe(LOCKED_WHY)
    expect(improve()?.on).toBe(false)
    expect(pinAsks()).toEqual([])
    expect(islandAssumed({ print: { assumption: true } })).toBe(true)
    expect([islandAssumed({ print: { assumption: false } }), islandAssumed({}), islandAssumed(null)]).toEqual([false, false, false])
  })

  it('기준일 칸이 서지 않는 층은 범위 칸이 없어 멈춘 범위가 있어도 기본 범위로 묻는다', async () => {
    state.days = false
    setup()
    act(() => writeScreenValue('space_status', 'improve.range', { start: '2026-10-01', end: '2026-11-30' }))
    await waitFor(() => expect(improve()).toBeTruthy())
    act(() => improve()?.onToggle(true))
    await waitFor(() => expect(improve()?.pins).toHaveLength(1))
    expect(pinAsks()).toEqual(['GET /api/v1/improve/pins?floor=C1-2F&asof=2026-12-02'])
  })

  it('저장을 읽지 못하면 IM-08 사건 알림을 한 번 낸다(새 코드 없음)', async () => {
    state.store = { state: 'ready', error: { code: 'unreadable', mark: '데이터 Error' }, next: 'Alarm 확인 필요', why: '개선 카드 저장소를 읽지 못했습니다' }
    setup()
    await waitFor(() => expect(improve()).toBeTruthy())
    act(() => improve()?.onToggle(true))
    await waitFor(() => expect(alertsStore.getState().rows.map((row) => [row.code, row.level])).toEqual([['IM-08', 'error']]))
  })

  it('「자세히」 는 보기 전용 카드 창(팝업)을 그 핀 제목으로 연다', async () => {
    const { view } = setup()
    await waitFor(() => expect(improve()).toBeTruthy())
    act(() => improve()?.onToggle(true))
    await waitFor(() => expect(improve()?.pins).toHaveLength(1))
    act(() => improve()?.onDetail(PIN))
    const dialog = await view.findByTestId('improve-card-dialog')
    expect(dialog.textContent).toContain(PIN.title)
    await waitFor(() => expect(requested.some((line) => line.includes('/improve/cards/7'))).toBe(true))
  })
})

describe('핀 질의 짓기', () => {
  it('asof · from · to 차례로 싣고, 범위 한 끝이라도 비면 범위를 싣지 않는다', () => {
    expect(pinsQuery({ asof: '2026-12-02', range: null })).toBe('asof=2026-12-02')
    expect(pinsQuery({ asof: null, range: { start: '2026-10-01', end: '2026-11-30' } })).toBe('from=2026-10-01&to=2026-11-30')
    expect(pinsQuery({ asof: '2026-12-02', range: { start: '2026-10-01', end: null } })).toBe('asof=2026-12-02')
  })

  it('적용한 범위가 보는 날까지 30일이면 따라감(null), 아니면 그 범위다', () => {
    expect(pinsRangeAfter({ start: '2026-11-02', end: '2026-12-02' }, '2026-12-02')).toBeNull()
    expect(pinsRangeAfter({ start: '2026-11-01', end: '2026-12-02' }, '2026-12-02')).toEqual({ start: '2026-11-01', end: '2026-12-02' })
  })

  it('열쇠는 개선 머리 아래 층 · 질의 · 시나리오 쌍이고, 거절 답은 빈 꼴이다', () => {
    expect(pinsKey('C1-2F', 'asof=2026-12-02', { scenario: 'DEMO-공통', revision: null })).toEqual(['improve', 'pins', 'C1-2F', 'asof=2026-12-02', 'DEMO-공통', ''])
    expect(pinsShown(undefined)).toEqual({ locked: null, pins: [], categories: [], store: null, echo: null })
    expect(pinsShown({ ok: false, status: 404, data: null as unknown as ImprovePins, code: 'improve_off', message: null }).pins).toEqual([])
  })
})
