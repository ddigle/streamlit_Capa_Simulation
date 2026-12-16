// Purpose: 시험 — Space 현황의 새 색 기준(「설비 상태」 · 「효율 차이」) 잇기: 라디오에 이어 섬 · 표지 줄과 「다시 만들기」(시드) · 막히거나 카드에서 사라지면 기본 색 기준으로 · 때에 매인 기준만 다시 묻기 · 배치 편집 중 쉼 · 3D 를 켠 채 막혀도 3D 칸은 그대로.
import { focusManager, QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../../api/client.ts'
import type { ComponentArgs, EditorModule } from '../../space/bridge.ts'
import { isLiveBasis } from '../../space/live.ts'
import { appStore } from '../../state/app.ts'
import { readScreenValue, screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { TOKENS } from '../../tokens/gen/tokens.ts'
import { applyPath, BASIS_HIDDEN, type Drawing, drawingPath, type DrawingQuery, liveDelay, screenPath, sheetCheckPath } from './api.ts'
import { SpaceStatusScreen } from './SpaceStatusScreen.tsx'

vi.mock('../../space3d/Space3DView.tsx', () => ({
  default: function FakeSpace3D(props: { data: Record<string, unknown> }) {
    return <div data-testid="capa-space3d" data-floor={String(props.data['floor'] ?? '')} />
  },
}))

const FLOORS = [
  { label: 'C1 1F', param: 'C1-1F', inactive: false, selectable: true },
  { label: 'C1 2F', param: 'C1-2F', inactive: false, selectable: true },
]
const TOGGLES = {
  edit: { label: '배치 편집', help: '끌어 놓아 고칩니다', lock: null, visible: true },
  compare: { label: '공식과 견주기', help: '견줍니다', lock: '공식 배치를 보는 중입니다' },
  arrival: { label: '반입 일정', help: '반입 일정', lock: null },
}
const STATE = '설비 상태'
const EFFICIENCY = '효율 차이'
const MARK_HELP = '상태 · 효율 값은 앱이 지어낸 것입니다.'
const REST_HELP = '배치 편집 중에는 쉽니다 — 편집을 끄면 다시 칠합니다.'
const REFUSED = '이 색 기준은 볼 수 없습니다.'

/** 흉내 서버 — 새 기준을 세울지 · 막을지 · 끊을지 · 세션이 끝났는지 · 다음 시각 칸까지의 시간 · 답을 붙들지. */
const server = {
  card: true,
  blocked: false,
  broken: false,
  ended: false,
  refreshMs: null as number | null,
  gate: null as Promise<void> | null,
}

type Asked = { path: string; params: URLSearchParams }
let requested: Asked[] = []

function respond(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

function envelope(data: unknown, status = 200): Response {
  return respond({ data, alerts: [], versions: {} }, status)
}

function drawing(scope: 'fab' | 'floor', floor: string, kind: 'viewer' | 'editor', params: URLSearchParams) {
  const basis = params.get('basis') ?? '공정구분'
  return {
    editor: {
      key: scope === 'fab' ? 'space_fab_viewer' : `space_layout_${kind}_${floor}`,
      data: {
        epoch: `${kind}|${floor}|1`,
        mode: kind === 'editor' ? 'edit' : 'view',
        scope,
        floor: scope === 'fab' ? '' : floor.replace('-', ' '),
        painted: `${basis}|${params.get('seed') ?? '0'}`,
      },
      events: ['apply', 'navigate'],
    },
    meta: {
      today: '2026-12-02',
      asOf: '2026-12-02',
      asOfRange: ['2025-12-02', '2027-12-02'],
      basis,
      floors: FLOORS,
      floorJump: '층 바로 가기',
      toggles: TOGGLES,
      pending: false,
      draftId: null,
      generation: 1,
      rebuilt: null,
      stamp: 'S-1',
      live: kind === 'viewer' && isLiveBasis(basis) ? { refreshMs: basis === STATE ? server.refreshMs : null } : null,
    },
  }
}

function screenView(params: URLSearchParams) {
  const basis = params.get('basis') ?? '공정구분'
  const editing = params.has('editing')
  const picked = isLiveBasis(basis)
    ? {
        mark: editing ? null : { icon: 'science', text: '가상 데이터', help: MARK_HELP },
        remake: { label: '다시 만들기', help: '가상 값을 새로 지어 다시 칠합니다.', lock: editing ? REST_HELP : null },
      }
    : null
  return {
    blocks: {},
    meta: { today: '2026-12-02', asOf: '2026-12-02', basis },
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
      card: {
        label: '색 기준',
        help: '도면 상자를 칠하는 기준입니다.',
        options: ['공정구분', '투자Capa', '필요 단축'],
        locked: {},
        value: basis,
        groups: isLiveBasis(basis) ? [] : [{ name: 'D/A', on: true, fill: TOKENS.palettes.light.SPACE_UNIT_DEFAULT_FILL }],
        capaEmpty: null,
        live: server.card && !server.blocked ? { options: [STATE, EFFICIENCY], help: '「설비 상태」 는 지금 상태를 칠합니다.', picked } : null,
      },
      fabButton: { label: 'FAB 전체', help: 'FAB 전체 배치로' },
      exited: null,
    },
  }
}

const IDLE = {
  pending: false,
  idle: { mark: '저장할 배치 변경 없음', detailsHelp: 'd', saveHelp: 's', discardHelp: 'x' },
  notePlaceholder: '변경 메모 · 예: …',
  noteLabel: '변경 메모',
  savedByLabel: '저장자(선택)',
  savedByPlaceholder: '저장자 · 예: 홍길동',
  draftId: null,
  generation: 0,
  rebuilt: null,
}

async function answer(url: URL): Promise<Response> {
  const path = decodeURIComponent(url.pathname)
  const params = url.searchParams
  if (path.includes('/equipment-scenarios/edits')) return envelope({ unsaved: false, discard: 'd', discard_help: 'h' })
  if (path.includes('/space/stamp')) return envelope({ stamp: 'S-1' })
  if (path.endsWith('/space/editor/assets')) return envelope({ html: '<div></div>', css: '', digest: 'd', module: '/m.js' })
  if (path.includes('/space/draft')) return envelope(IDLE)
  const view = path.includes('/views/space-status')
  const floor = /\/space\/floors\/([^/]+)\/(view|editor)$/.exec(path)
  if (!view && !floor && !path.endsWith('/space/fab/view')) return envelope(null, 404)
  if (isLiveBasis(params.get('basis'))) {
    if (server.gate) await server.gate
    if (server.broken && !view) throw new TypeError('끊김(흉내)')
    if (server.ended) return respond({ error: 'session', message: '세션' }, 401)
    if (server.blocked && !params.has('editing') && floor?.[2] !== 'editor') return respond({ error: BASIS_HIDDEN, message: REFUSED }, 403)
  }
  if (view) return envelope(screenView(params))
  return envelope(floor ? drawing('floor', floor[1] ?? '', floor[2] === 'editor' ? 'editor' : 'viewer', params) : drawing('fab', '', 'viewer', params))
}

beforeEach(() => {
  Object.assign(server, { card: true, blocked: false, broken: false, ended: false, refreshMs: null, gate: null })
  requested = []
  screenValues.setState({ values: {} })
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) => {
      const url = new URL(String(input), 'http://capa.test')
      requested.push({ path: decodeURIComponent(url.pathname), params: url.searchParams })
      return answer(url)
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
  focusManager.setFocused(undefined)
})

/** 화면을 세운다 — `wrongs` 는 한 번이라도 선 거절 글(지나가며 선 것까지 센다). */
function setup(initialFloor: string | null = 'C1-2F') {
  const calls: ComponentArgs[] = []
  const module: EditorModule = { default: (component) => void calls.push(component) }
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <SpaceStatusScreen initialFloor={initialFloor} loadModule={() => Promise.resolve(module)} />
    </QueryClientProvider>,
  )
  const wrongs: string[] = []
  const watch = new MutationObserver((records) => {
    for (const node of records.flatMap((record) => [...record.addedNodes])) {
      if (node instanceof HTMLElement && node.classList.contains('capa-space-island-error')) wrongs.push(node.textContent ?? '')
    }
  })
  watch.observe(view.container, { childList: true, subtree: true })
  const radio = (name: string) => view.getByTestId('capa-space-basis').querySelector<HTMLInputElement>(`input[value="${name}"]`)
  const painted = () => calls.at(-1)?.data['painted']
  const pick = async (name: string) => {
    await waitFor(() => expect(radio(name)).toBeTruthy())
    fireEvent.click(radio(name) as HTMLInputElement)
  }
  /** 등급이 바뀌면 화면은 모든 질의를 낡힌다(「이 등급으로 보기」 와 같은 길). */
  const regrade = () => act(() => client.invalidateQueries())
  return { view, radio, painted, pick, regrade, wrongs }
}

/** 도면 물음(보기 창구) 가운데 그 기준의 것. */
function drawings(basis: string): Asked[] {
  return requested.filter((asked) => /\/space\/(floors\/[^/]+|fab)\/view$/.test(asked.path) && asked.params.get('basis') === basis)
}

async function openBubble(mark: HTMLElement | null | undefined): Promise<string> {
  if (!mark) return ''
  fireEvent.click(mark)
  const bubble = await waitFor(() => {
    const found = document.querySelector('[role="tooltip"]:not([hidden])')
    if (!found) throw new Error('풍선이 서지 않았다')
    return found
  })
  const text = bubble.textContent ?? ''
  fireEvent.click(mark)
  return text
}

describe('Space 현황 — 새 색 기준', () => {
  it('라디오에 새 기준 둘이 이어 서고, 고르면 그 기준으로 묻고 그룹 자리에 표지 줄이 선다 — 공통 줄은 서지 않는다', async () => {
    const { view, radio, pick, painted } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    await waitFor(() => expect(radio(STATE)).toBeTruthy())
    const options = [...view.getByTestId('capa-space-basis').querySelectorAll<HTMLInputElement>('input[type="radio"]')].map((input) => input.value)
    expect(options).toEqual(['공정구분', '투자Capa', '필요 단축', STATE, EFFICIENCY])
    expect(view.queryByTestId('capa-space-live')).toBeNull()
    const help = await openBubble(view.getByTestId('capa-space-basis').querySelector<HTMLElement>('[data-help]'))
    expect(help).toContain('도면 상자를 칠하는 기준입니다.')
    expect(help).toContain('「설비 상태」 는 지금 상태를 칠합니다.')

    await pick(STATE)
    await waitFor(() => expect(view.getByTestId('capa-space-live')).toBeTruthy())
    expect(view.getByTestId('capa-space-live-mark').textContent).toContain('가상 데이터')
    expect(await openBubble(view.getByTestId('capa-space-live-mark').querySelector<HTMLElement>('[data-help]'))).toContain(MARK_HELP)
    expect((view.getByTestId('capa-space-live-remake') as HTMLButtonElement).disabled).toBe(false)
    expect(view.queryByTestId('capa-space-group-D/A')).toBeNull()
    await waitFor(() => expect(painted()).toBe(`${STATE}|0`))
    expect(drawings(STATE).map((asked) => asked.params.has('seed'))).toEqual([false])
    expect(appStore.getState().screenCommon['space_status']).toEqual({ scenario: false, period: false })
  })

  it('「다시 만들기」 는 시드를 하나 올려 다시 묻고 섬은 다시 서지 않는다 — 두 기준이 시드를 나눈다', async () => {
    const { view, pick, painted } = setup()
    await pick(STATE)
    await waitFor(() => expect(painted()).toBe(`${STATE}|0`))
    const island = view.getByTestId('capa-space-island')
    fireEvent.click(view.getByTestId('capa-space-live-remake'))
    await waitFor(() => expect(painted()).toBe(`${STATE}|1`))
    expect(view.getByTestId('capa-space-island')).toBe(island)
    expect(drawings(STATE).at(-1)?.params.get('seed')).toBe('1')
    await pick(EFFICIENCY)
    await waitFor(() => expect(painted()).toBe(`${EFFICIENCY}|1`))
    // 있던 기준은 시드를 모른다.
    await pick('투자Capa')
    await waitFor(() => expect(painted()).toBe('투자Capa|0'))
    expect(drawings('투자Capa').at(-1)?.params.has('seed')).toBe(false)
    // 9999 다음은 처음으로 — 0 은 싣지 않는다.
    act(() => writeScreenValue('space_status', 'live.seed', 9_999))
    await pick(STATE)
    await waitFor(() => expect(painted()).toBe(`${STATE}|9999`))
    fireEvent.click(view.getByTestId('capa-space-live-remake'))
    await waitFor(() => expect(painted()).toBe(`${STATE}|0`))
    expect(readScreenValue('space_status', 'live.seed', -1)).toBe(0)
  })

  it('고른 채 막히면 기본 색 기준으로 되돌아가고, 거절 글도 섬 다시 서기도 없다', async () => {
    const { view, radio, pick, painted, regrade, wrongs } = setup()
    await pick(STATE)
    await waitFor(() => expect(painted()).toBe(`${STATE}|0`))
    const island = view.getByTestId('capa-space-island')
    server.blocked = true
    await regrade()
    await waitFor(() => expect(painted()).toBe('공정구분|0'))
    await waitFor(() => expect(radio(STATE)).toBeNull())
    expect(radio('공정구분')?.checked).toBe(true)
    expect(readScreenValue<string | null>('space_status', 'basis', 'x')).toBeNull()
    expect(view.getByTestId('capa-space-island')).toBe(island)
    expect(view.queryByTestId('capa-space-live')).toBeNull()
    expect(wrongs).toEqual([])
  })

  it('쓰는 도중 막히면 방금 받아 둔 카드도 다시 물어 선택지가 함께 사라진다', async () => {
    const { view, radio, pick, painted } = setup()
    await pick(STATE)
    await waitFor(() => expect(painted()).toBe(`${STATE}|0`))
    // 등급이 바뀐 것을 화면은 모른다 — 「다시 만들기」 의 거절로 처음 안다.
    server.blocked = true
    fireEvent.click(view.getByTestId('capa-space-live-remake'))
    await waitFor(() => expect(radio('공정구분')?.checked).toBe(true))
    await waitFor(() => expect(radio(STATE)).toBeNull())
    expect(view.queryByTestId('capa-space-live')).toBeNull()
  })

  it('막혔다가 풀린 뒤 같은 기준을 다시 고르면 첫 누름에 그대로 선다', async () => {
    const { view, radio, pick, painted, regrade } = setup()
    await pick(STATE)
    await waitFor(() => expect(painted()).toBe(`${STATE}|0`))
    server.blocked = true
    await regrade()
    await waitFor(() => expect(radio(STATE)).toBeNull())
    server.blocked = false
    await regrade()
    let open = () => {}
    server.gate = new Promise((resolve) => {
      open = resolve
    })
    await pick(STATE)
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
    expect(radio(STATE)?.checked).toBe(true)
    open()
    await waitFor(() => expect(view.getByTestId('capa-space-live')).toBeTruthy())
    await waitFor(() => expect(painted()).toBe(`${STATE}|0`))
    expect(radio(STATE)?.checked).toBe(true)
  })

  it('카드에 새 기준이 없는 묶음이 오면 기본으로 되돌아간다 — 앞 묶음이 자리를 채우는 동안은 그대로 둔다', async () => {
    server.card = false
    const { view, radio, painted, regrade } = setup()
    await waitFor(() => expect(radio('공정구분')).toBeTruthy())
    expect(radio(STATE)).toBeNull()
    let open = () => {}
    server.gate = new Promise((resolve) => {
      open = resolve
    })
    act(() => writeScreenValue('space_status', 'basis', STATE))
    await act(() => new Promise((resolve) => setTimeout(resolve, 20)))
    expect(readScreenValue<string | null>('space_status', 'basis', null)).toBe(STATE)
    server.card = true
    open()
    await waitFor(() => expect(radio(STATE)?.checked).toBe(true))
    await waitFor(() => expect(painted()).toBe(`${STATE}|0`))
    server.card = false
    await regrade()
    await waitFor(() => expect(radio('공정구분')?.checked).toBe(true))
    expect(radio(STATE)).toBeNull()
    expect(view.queryByTestId('capa-space-live')).toBeNull()
  })

  it('배치 편집을 켜면 시드를 싣지 않고, 표지 줄은 없고 단추만 잠긴다', async () => {
    writeScreenValue('space_status', 'live.seed', 4)
    const { view, pick, painted } = setup()
    await pick(STATE)
    await waitFor(() => expect(painted()).toBe(`${STATE}|4`))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(requested.some((asked) => asked.path.endsWith('/space/floors/C1-2F/editor'))).toBe(true))
    await waitFor(() => expect((view.getByTestId('capa-space-live-remake') as HTMLButtonElement).disabled).toBe(true))
    expect(view.queryByTestId('capa-space-live-mark')).toBeNull()
    const editing = requested.filter((asked) => asked.path.endsWith('/editor') || asked.params.has('editing'))
    expect(editing.length).toBeGreaterThanOrEqual(2)
    expect(editing.map((asked) => asked.params.has('seed'))).toEqual(editing.map(() => false))
    fireEvent.pointerEnter(view.getByTestId('capa-space-live-remake'), { pointerType: 'mouse' })
    await waitFor(() => expect(document.querySelector('[role="tooltip"]:not([hidden])')?.textContent ?? '').toContain(REST_HELP), { timeout: 3_000 })
    // 편집을 끄면 그 시드로 다시 칠한다.
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(painted()).toBe(`${STATE}|4`))
    await waitFor(() => expect(view.getByTestId('capa-space-live-mark')).toBeTruthy())
  })

  it('3D 를 켠 채 막히면 기준만 되돌고 3D 칸은 그대로다', async () => {
    const { view, radio, pick, regrade } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-3d'))
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    await pick(STATE)
    await waitFor(() => expect(view.getByTestId('capa-space-live')).toBeTruthy())
    const room = view.getByTestId('capa-space3d')
    server.blocked = true
    await regrade()
    await waitFor(() => expect(radio('공정구분')?.checked).toBe(true))
    await waitFor(() => expect(radio(STATE)).toBeNull())
    expect(view.getByTestId('capa-space3d')).toBe(room)
    expect((view.getByTestId('capa-space-3d') as HTMLInputElement).checked).toBe(true)
    expect(view.queryByTestId('capa-space-island')).toBeNull()
  })
})

describe('새 색 기준 — 다시 묻기', () => {
  /** 가짜 시계를 흘린다 — 물음의 답(마이크로 일)까지 함께 풀린다. */
  const flow = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms))

  async function started(basis: string) {
    vi.useFakeTimers()
    const parts = setup()
    await flow(50)
    fireEvent.click(parts.radio(basis) as HTMLInputElement)
    await flow(50)
    expect(parts.painted()).toBe(`${basis}|0`)
    return parts
  }

  it('서버가 준 시간 뒤에 한 번 다시 묻는다 — 때에 매이지 않는 기준 · 있던 기준은 묻지 않는다', async () => {
    server.refreshMs = 120_000
    const { radio, painted } = await started(STATE)
    expect(drawings(STATE)).toHaveLength(1)
    await flow(118_000)
    expect(drawings(STATE)).toHaveLength(1)
    server.refreshMs = 300_000
    await flow(3_000)
    expect(drawings(STATE)).toHaveLength(2)
    await flow(290_000)
    expect(drawings(STATE)).toHaveLength(2)
    await flow(12_000)
    expect(drawings(STATE)).toHaveLength(3)

    fireEvent.click(radio(EFFICIENCY) as HTMLInputElement)
    await flow(50)
    expect(painted()).toBe(`${EFFICIENCY}|0`)
    await flow(1_800_000)
    expect(drawings(EFFICIENCY)).toHaveLength(1)
    expect(drawings(STATE)).toHaveLength(3)
  })

  it('창에 돌아오면 때에 매인 기준만 곧 다시 묻는다(30초 문턱 안이어도)', async () => {
    server.refreshMs = 300_000
    const { radio } = await started(STATE)
    await flow(5_000)
    act(() => focusManager.setFocused(false))
    act(() => focusManager.setFocused(true))
    await flow(50)
    expect(drawings(STATE)).toHaveLength(2)
    fireEvent.click(radio(EFFICIENCY) as HTMLInputElement)
    await flow(5_000)
    act(() => focusManager.setFocused(false))
    act(() => focusManager.setFocused(true))
    await flow(50)
    expect(drawings(EFFICIENCY)).toHaveLength(1)
  })

  it('막히면 다시 묻기가 멈춘다', async () => {
    server.refreshMs = 60_000
    const { radio, wrongs } = await started(STATE)
    server.blocked = true
    await flow(62_000)
    expect(drawings(STATE)).toHaveLength(2)
    expect(radio('공정구분')?.checked).toBe(true)
    await flow(1_800_000)
    expect(drawings(STATE)).toHaveLength(2)
    expect(wrongs).toEqual([])

    const state = { data: { meta: { live: { refreshMs: 60_000 } } } as unknown as Drawing, dataUpdatedAt: Date.now(), errorUpdatedAt: Date.now() }
    const ask = (part: object) => liveDelay({ state: { ...state, ...part } } as Parameters<typeof liveDelay>[0])
    expect(ask({ status: 'success', error: null })).toBe(60_000)
    expect(ask({ status: 'error', error: new ApiError(403, 'http', BASIS_HIDDEN, REFUSED) })).toBeNull()
    expect(ask({ status: 'error', error: new ApiError(401, 'not-api') })).toBeNull()
    expect(ask({ status: 'error', error: new ApiError(500, 'http', null, null) })).toBe(60_000)
    expect(ask({ status: 'success', error: null, dataUpdatedAt: Date.now() - 90_000 })).toBe(1_000)
    expect(ask({ status: 'success', error: null, data: undefined })).toBeNull()
  })

  it('세션이 끝난 탭은 다시 묻기가 멈추고, 창에 돌아와도 묻지 않는다', async () => {
    server.refreshMs = 60_000
    await started(STATE)
    server.ended = true
    await flow(62_000)
    expect(drawings(STATE)).toHaveLength(2)
    await flow(1_800_000)
    act(() => focusManager.setFocused(false))
    act(() => focusManager.setFocused(true))
    await flow(5_000)
    expect(drawings(STATE)).toHaveLength(2)
  })

  it('통신이 한 번 끊기면 1분 뒤 다시 묻고 값이 돌아온다', async () => {
    server.refreshMs = 300_000
    const { view, wrongs } = await started(STATE)
    const island = view.getByTestId('capa-space-island')
    server.broken = true
    await flow(301_000)
    expect(drawings(STATE)).toHaveLength(2)
    expect(view.container.querySelector('.capa-space-island-error')).toBeTruthy()
    server.broken = false
    await flow(57_000)
    expect(drawings(STATE)).toHaveLength(2)
    await flow(5_000)
    expect(drawings(STATE)).toHaveLength(3)
    expect(view.container.querySelector('.capa-space-island-error')).toBeNull()
    expect(view.getByTestId('capa-space-island')).toBe(island)
    expect(wrongs.length).toBeGreaterThan(0)
    // 돌아온 뒤에는 다시 서버가 준 시간을 따른다.
    await flow(290_000)
    expect(drawings(STATE)).toHaveLength(3)
    await flow(12_000)
    expect(drawings(STATE)).toHaveLength(4)
  })
})

describe('새 색 기준 — 주소', () => {
  const query: DrawingQuery = {
    target: { scope: 'floor', floor: 'C1-2F' },
    mode: 'view',
    asOf: null,
    basis: STATE,
    off: [],
    compare: false,
    arrival: false,
    openConfirm: false,
    seed: 3,
  }

  it('시드는 새 기준을 고른 보기에만 실린다', () => {
    expect(drawingPath(query)).toContain('seed=3')
    expect(screenPath(query)).toContain('seed=3')
    expect(drawingPath({ ...query, seed: 0 })).not.toContain('seed')
    expect(screenPath({ ...query, editing: true })).not.toContain('seed')
    for (const basis of [null, '투자Capa', '필요 단축']) expect(drawingPath({ ...query, basis })).not.toContain('seed')
  })

  it('편집기의 쓰기 길에는 시드가 없다(화면은 편집 중에 0 을 넘긴다)', () => {
    const editing: DrawingQuery = { ...query, mode: 'edit', seed: 0 }
    expect([drawingPath(editing), applyPath(editing), sheetCheckPath(editing, 'C1-2F')].join(' ')).not.toContain('seed')
  })
})
