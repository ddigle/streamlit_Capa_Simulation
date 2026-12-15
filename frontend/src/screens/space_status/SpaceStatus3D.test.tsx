// Purpose: 시험 — Space 현황의 「3D 보기」 잇기(3D 칸은 흉내): 켜기 잠김 셋 · 섬 자리에 섬 · 「배치 편집」 켜기 자리 · 통로 옮김 · 쓸 수 없음 → 끔 + 알림 · 도면 전용 토글 잠김 · 도면 자리로 가는 길은 3D 를 끔 · 3D 에서 넘긴 기준일로 다시 물음 · 답을 기다리는 날 넘기기 · 칸이 멈추면 끔.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ComponentArgs, EditorModule } from '../../space/bridge.ts'
import type { Space3DViewProps } from '../../space3d/Space3DView.tsx'
import { SPACE3D_CODES, SPACE3D_TEXT } from '../../space3d/texts.ts'
import { readScreenValue, screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { SpaceStatusScreen, type LayerLink, type SpaceNotice } from './SpaceStatusScreen.tsx'

const hold = vi.hoisted(() => ({ props: null as Space3DViewProps | null, mounts: 0, crash: false }))

vi.mock('../../space3d/Space3DView.tsx', async () => {
  const { useEffect } = await import('react')
  return {
    default: function FakeSpace3D(props: Space3DViewProps) {
      if (hold.crash) throw new Error('3D 조각을 받지 못함(흉내)')
      hold.props = props
      useEffect(() => {
        hold.mounts += 1
      }, [])
      return (
        <div data-testid="capa-space3d" data-floor={String(props.data['floor'] ?? '')} data-arrival={props.arrivalFrom ?? ''}>
          {props.lead ? <span className="capa-space3d-lead">{props.lead}</span> : null}
          <input aria-label="3D 칸 안 글 칸(흉내)" />
        </div>
      )
    },
  }
})

const FLOORS = [
  { label: 'C1 1F', param: 'C1-1F', inactive: false, selectable: true },
  { label: 'C1 2F', param: 'C1-2F', inactive: false, selectable: true },
  { label: 'C5 6F', param: 'C5-6F', inactive: true, selectable: false },
]
const TOGGLES = {
  edit: { label: '배치 편집', help: '끌어 놓아 고칩니다', lock: null, visible: true },
  compare: { label: '공식과 견주기', help: '견줍니다', lock: '공식 배치를 보는 중입니다' },
  arrival: { label: '반입 일정', help: '반입 일정', lock: null },
}

function drawing(scope: 'fab' | 'floor', floor: string, kind: 'viewer' | 'editor') {
  const label = floor.replace('-', ' ')
  return {
    editor: {
      key: scope === 'fab' ? 'space_fab_viewer' : `space_layout_${kind}_${floor}`,
      data: { epoch: `${kind}|${floor}|1`, mode: kind === 'editor' ? 'edit' : 'view', scope, floor: scope === 'fab' ? '' : label },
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
    search: { label: '설비 찾기', targets: { 'DEMO-EQ-05': { floor: 'C1-2F', place: 'placed', focus: 'DEMO-EQ-05', message: null } } },
    card: { label: '색 기준', help: '도면 상자', options: ['공정구분', '투자Capa'], locked: {}, value: '공정구분', groups: [], capaEmpty: null },
    fabButton: { label: 'FAB 전체', help: 'FAB 전체 배치로' },
    exited: null,
  },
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

let requested: string[] = []

function envelope(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

beforeEach(() => {
  hold.props = null
  hold.mounts = 0
  hold.crash = false
  requested = []
  screenValues.setState({ values: {} })
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      requested.push(`${init?.method ?? 'GET'} ${url}`)
      if (url.includes('/equipment-scenarios/edits')) return Promise.resolve(envelope({ unsaved: false, discard: 'd', discard_help: 'h' }))
      if (url.includes('/space/stamp')) return Promise.resolve(envelope({ stamp: 'S-1' }))
      if (url.endsWith('/space/editor/assets')) return Promise.resolve(envelope({ html: '<div></div>', css: '', digest: 'd', module: '/m.js' }))
      if (url.includes('/views/space-status')) return Promise.resolve(envelope(SCREEN_VIEW))
      if (url.includes('/space/draft')) return Promise.resolve(envelope(IDLE))
      if (url.includes('/space/fab/view')) return Promise.resolve(envelope(drawing('fab', '', 'viewer')))
      const floor = /\/space\/floors\/([^/?]+)\/(view|editor)/.exec(url)
      if (floor) return Promise.resolve(envelope(drawing('floor', floor[1] ?? '', floor[2] === 'editor' ? 'editor' : 'viewer')))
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
  const toggle = () => view.getByTestId('capa-space-3d') as HTMLInputElement
  const relink = (link: LayerLink) => view.rerender(tree(link))
  return { view, notices, floors, toggle, calls, relink }
}

async function helpText(input: HTMLElement): Promise<string> {
  const mark = input.closest('label')?.querySelector('[data-help]')
  if (!(mark instanceof HTMLElement)) return ''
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

describe('Space 현황 「3D 보기」', () => {
  it('FAB 전체에서는 잠기고 풍선이 까닭을 말한다 — 층을 열면 켤 수 있다', async () => {
    const { view, toggle } = setup(null)
    await waitFor(() => expect(view.getByTestId('capa-space-3d')).toBeTruthy())
    expect(toggle().disabled).toBe(true)
    expect(toggle().closest('label')?.textContent).toContain(SPACE3D_TEXT.toggle)
    expect(await helpText(toggle())).toContain(SPACE3D_TEXT.lockFab)
    // 「반입 일정」 밑에 선다.
    const arrival = view.getByTestId('capa-space-arrival').closest('label')
    expect(arrival?.compareDocumentPosition(toggle().closest('label') as Node)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
  })

  it('층 보기에서 켜면 섬 자리에 3D 칸이 서고 「배치 편집」 켜기는 그 칸 머리 조각에 선다', async () => {
    const { view, toggle } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    expect(toggle().disabled).toBe(false)
    expect(await helpText(toggle())).toContain(SPACE3D_TEXT.toggleHelp)
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    expect(view.queryByTestId('capa-space-island')).toBeNull()
    expect(view.getByTestId('capa-space3d').dataset['floor']).toBe('C1 2F')
    expect(view.getByTestId('capa-space-edit').closest('.capa-space3d-lead')).toBeTruthy()
    expect(readScreenValue('space_status', 'view3d', false)).toBe(true)
    expect(hold.props?.floors.map((floor) => floor.param)).toEqual(['C1-1F', 'C1-2F', 'C5-6F'])
    expect(hold.props?.arrivalFrom).toBeNull()
  })

  it('배치 편집 중에는 값을 쥔 채 잠기고, 편집을 끄면 3D 칸이 돌아온다', async () => {
    const { view, toggle } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    expect(view.queryByTestId('capa-space3d')).toBeNull()
    expect(toggle().disabled).toBe(true)
    expect(toggle().checked).toBe(false)
    expect(await helpText(toggle())).toContain(SPACE3D_TEXT.lockEdit)
    expect(readScreenValue('space_status', 'view3d', false)).toBe(true)
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    expect(toggle().checked).toBe(true)
  })

  it('3D 통로로 옮기면 그 층을 열고, 닿은 층의 3D 칸에 떠나온 층을 넘긴다 — 다른 길로 연 층에는 넘기지 않는다', async () => {
    const { view, toggle, floors } = setup('C1-1F')
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space3d').dataset['floor']).toBe('C1 1F'))
    let taken: boolean | void = undefined
    act(() => {
      taken = hold.props?.onTravel('C1-2F', 'C1 1F')
    })
    expect(taken).toBe(true)
    await waitFor(() => expect(view.getByTestId('capa-space3d').dataset['floor']).toBe('C1 2F'))
    expect(view.getByTestId('capa-space3d').dataset['arrival']).toBe('C1 1F')
    expect(floors.at(-1)).toBe('C1-2F')
    expect(requested.some((line) => line.includes('/space/floors/C1-2F/view'))).toBe(true)

    // 비활성 층으로는 옮기지 않는다.
    act(() => {
      taken = hold.props?.onTravel('C5-6F', 'C1 2F')
    })
    expect(taken).toBe(false)
    expect(view.getByTestId('capa-space3d').dataset['floor']).toBe('C1 2F')

    // 편집을 켰다 끄고 다시 선 칸에는 떠나온 층을 넘기지 않는다(그 층에서 마지막에 선 자리로 선다).
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(view.queryByTestId('capa-space3d')).toBeNull())
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space3d').dataset['floor']).toBe('C1 2F'))
    expect(view.getByTestId('capa-space3d').dataset['arrival']).toBe('')

    // 다른 길(FAB → 층 목록)로 연 층은 마지막 자리에 선다(떠나온 층 없음).
    fireEvent.click(view.getByTestId('capa-space-fab'))
    await waitFor(() => expect(view.queryByTestId('capa-space3d')).toBeNull())
    expect(toggle().disabled).toBe(true)
  })

  it('3D 를 그릴 수 없으면 토글을 끄고 도면(섬)으로 돌아가며 경고 알림을 한 번 낸다 · 칸이 낸 알림은 그대로 알림창으로', async () => {
    const { view, toggle, notices } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    act(() => hold.props?.onNotice('info', SPACE3D_CODES.portal, SPACE3D_TEXT.portalLocked('C2 1F', '비활성 층')))
    expect(notices.at(-1)).toEqual({ kind: 'info', code: SPACE3D_CODES.portal, text: 'C2 1F · 비활성 층' })
    act(() => hold.props?.onUnavailable(SPACE3D_TEXT.unavailable))
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    expect(view.queryByTestId('capa-space3d')).toBeNull()
    expect(toggle().checked).toBe(false)
    expect(readScreenValue('space_status', 'view3d', true)).toBe(false)
    expect(notices.filter((notice) => notice.code === SPACE3D_CODES.off)).toEqual([{ kind: 'warning', code: SPACE3D_CODES.off, text: SPACE3D_TEXT.unavailable }])
  })

  it('3D 칸이 선 동안 「공식과 견주기」 · 「반입 일정」 은 값을 쥔 채 잠기고 풍선이 까닭을 말한다 — 3D 를 끄면 돌아온다', async () => {
    const { view, toggle } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    const arrival = () => view.getByTestId('capa-space-arrival') as HTMLInputElement
    const compare = () => view.getByTestId('capa-space-compare') as HTMLInputElement
    fireEvent.click(arrival())
    expect(arrival().checked).toBe(true)
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    expect(arrival().disabled).toBe(true)
    expect(await helpText(arrival())).toContain(SPACE3D_TEXT.lockIn3d)
    // 서버가 먼저 잠근 토글은 그 까닭을 그대로 말한다.
    expect(compare().disabled).toBe(true)
    expect(await helpText(compare())).toContain(TOGGLES.compare.lock)
    expect(readScreenValue('space_status', 'arrival', false)).toBe(true)
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    expect(arrival().disabled).toBe(false)
    expect(arrival().checked).toBe(true)
  })

  it('FAB 「설비 찾기」 로 층을 열면 3D 를 끄고 도면에서 그 호기를 맞춘다', async () => {
    writeScreenValue('space_status', 'view3d', true)
    const { view, calls, floors, toggle } = setup(null)
    await waitFor(() => expect(calls.at(-1)?.data['scope']).toBe('fab'))
    const epoch = calls.at(-1)?.data['epoch']
    await act(async () => {
      calls.at(-1)?.setTriggerValue('find', { epoch, name: 'DEMO-EQ-05', discard: false })
      await Promise.resolve()
    })
    await waitFor(() => expect(floors.at(-1)).toBe('C1-2F'))
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    expect(view.queryByTestId('capa-space3d')).toBeNull()
    expect(requested.some((line) => line.includes('focus=DEMO-EQ-05'))).toBe(true)
    expect(toggle().checked).toBe(false)
    expect(readScreenValue('space_status', 'view3d', true)).toBe(false)
  })

  it('필요 단축 일정 「도면에서 보기」 로 오면 3D 를 끄고 도면을 연다', async () => {
    const { view, toggle, relink } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    relink({ nonce: 1, floor: 'C1-1F', process: null, target: null })
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    expect(view.queryByTestId('capa-space3d')).toBeNull()
    expect(readScreenValue('space_status', 'view3d', true)).toBe(false)
  })

  it('3D 칸이 넘긴 기준일로 도면 · 화면 묶음을 다시 묻고 칸은 다시 서지 않는다 — 꼴이 틀린 날은 받지 않는다', async () => {
    const { view, toggle } = setup('C1-1F')
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    expect(hold.mounts).toBe(1)
    const before = requested.length
    act(() => hold.props?.onAsOf?.('2027-1-31'))
    await act(async () => {
      await Promise.resolve()
    })
    expect(requested.slice(before).filter((line) => line.includes('asOf'))).toEqual([])
    act(() => hold.props?.onAsOf?.('2027-01-31'))
    const asked = (path: string) => requested.filter((line) => line.includes(path) && line.includes('asOf=2027-01-31')).length
    await waitFor(() => expect(asked('/space/floors/C1-1F/view?')).toBe(1))
    await waitFor(() => expect(asked('/views/space-status?')).toBe(1))
    expect(view.getByTestId('capa-space3d').dataset['floor']).toBe('C1 1F')
    expect(hold.mounts).toBe(1)
  })

  it('도면 페이더로 고른 날의 답을 기다리는 동안 3D 를 켜면 그 날을 함께 넘기고, 답이 오면 걷는다', async () => {
    const { view, toggle, calls } = setup('C1-1F')
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    const answer = vi.mocked(fetch).getMockImplementation()
    if (!answer) throw new Error('흉내 답이 없다')
    let open: () => void = () => undefined
    const late = new Promise<void>((resolve) => (open = resolve))
    const held: string[] = []
    vi.mocked(fetch).mockImplementation((input, init) => {
      if (!String(input).includes('asOf=2027-01-31')) return answer(input, init)
      held.push(String(input))
      return late.then(() => answer(input, init))
    })
    act(() => calls.at(-1)?.setStateValue('asOf', '2027-01-31'))
    await waitFor(() => expect(held.some((url) => url.includes('/space/floors/C1-1F/view'))).toBe(true))
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    expect(hold.props?.asked).toBe('2027-01-31')
    act(() => open())
    await waitFor(() => expect(hold.props?.asked).toBeNull())
    expect(hold.mounts).toBe(1)
  })

  it('3D 에서 고른 날은 통로로 옮긴 층과 3D 를 끈 도면에도 실린다', async () => {
    const { view, toggle, calls } = setup('C1-1F')
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    const before = requested.length
    act(() => hold.props?.onAsOf?.('2027-01-31'))
    act(() => void hold.props?.onTravel('C1-2F', 'C1 1F'))
    await waitFor(() => expect(view.getByTestId('capa-space3d').dataset['floor']).toBe('C1 2F'))
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    // 3D 를 끈 도면은 3D 가 그리던 그 날의 답을 그대로 그린다 — 날을 되돌려 묻는 요청이 없다.
    const asked = requested.slice(before).filter((line) => /\/space\/floors\/[^/]+\/view/.test(line))
    expect(asked.some((line) => line.includes('/space/floors/C1-2F/view'))).toBe(true)
    expect(asked.filter((line) => !line.includes('asOf=2027-01-31'))).toEqual([])
    await waitFor(() => expect(calls.at(-1)?.data['floor']).toBe('C1 2F'))
  })

  it('3D 칸을 세우다 멈추면(조각을 못 받음 등) 화면은 그대로 두고 3D 를 끄며 경고 한 번 — 다시 켜면 다시 받는다', async () => {
    const { view, toggle, notices } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    hold.crash = true
    const quiet = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    fireEvent.click(toggle())
    await waitFor(() => expect(notices.some((notice) => notice.code === SPACE3D_CODES.off)).toBe(true))
    quiet.mockRestore()
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    expect(notices.filter((notice) => notice.code === SPACE3D_CODES.off)).toEqual([{ kind: 'warning', code: SPACE3D_CODES.off, text: SPACE3D_TEXT.loadFailed }])
    expect(toggle().checked).toBe(false)
    expect(view.getByTestId('capa-space-screen')).toBeTruthy()
    hold.crash = false
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
  })

  it('3D 칸 안에서 친 키(걷기 · 칸 안 글 칸)는 설비 세션 표지를 묻지 않는다', async () => {
    const { view, toggle } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    const asked = () => requested.filter((line) => line.includes('/space/stamp')).length
    const before = asked()
    fireEvent.keyDown(view.getByTestId('capa-space3d'), { code: 'KeyW', key: 'w' })
    fireEvent.keyDown(view.getByLabelText('3D 칸 안 글 칸(흉내)'), { code: 'KeyW', key: 'w' })
    expect(asked()).toBe(before)
    // 칸 밖 키는 그대로 묻는다.
    fireEvent.keyDown(toggle(), { code: 'Space', key: ' ' })
    await waitFor(() => expect(asked()).toBe(before + 1))
  })

  it('3D 칸 머리 조각의 「배치 편집」 켜기에 친 키는 설비 세션 표지를 묻는다', async () => {
    const { view, toggle } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    const asked = () => requested.filter((line) => line.includes('/space/stamp')).length
    const before = asked()
    const edit = view.getByTestId('capa-space-edit')
    expect(view.getByTestId('capa-space3d').contains(edit)).toBe(true)
    fireEvent.keyDown(edit, { code: 'Space', key: ' ' })
    await waitFor(() => expect(asked()).toBe(before + 1))
  })
})
