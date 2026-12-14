// Purpose: 시험 — Space 현황의 「3D 보기」 잇기(3D 칸은 흉내): 켜기 잠김 셋 · 섬 자리에 섬 · 「배치 편집」 켜기 자리 · 통로 옮김 · 쓸 수 없음 → 끔 + 알림.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { EditorModule } from '../../space/bridge.ts'
import type { Space3DViewProps } from '../../space3d/Space3DView.tsx'
import { SPACE3D_CODES, SPACE3D_TEXT } from '../../space3d/texts.ts'
import { readScreenValue, screenValues } from '../../state/screenValues.ts'
import { SpaceStatusScreen, type SpaceNotice } from './SpaceStatusScreen.tsx'

const hold = vi.hoisted(() => ({ props: null as Space3DViewProps | null, mounts: 0 }))

vi.mock('../../space3d/Space3DView.tsx', async () => {
  const { useEffect } = await import('react')
  return {
    default: function FakeSpace3D(props: Space3DViewProps) {
      hold.props = props
      useEffect(() => {
        hold.mounts += 1
      }, [])
      return (
        <div data-testid="capa-space3d" data-floor={String(props.data['floor'] ?? '')} data-arrival={props.arrivalFrom ?? ''}>
          {props.lead ? <span className="capa-space3d-lead">{props.lead}</span> : null}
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
    search: { label: '설비 찾기', targets: {} },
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
  const module: EditorModule = { default: () => undefined }
  const notices: SpaceNotice[] = []
  const floors: (string | null)[] = []
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <SpaceStatusScreen
        initialFloor={initialFloor}
        onFloorChange={(floor) => floors.push(floor)}
        onNotice={(notice) => notices.push(notice)}
        loadModule={() => Promise.resolve(module)}
      />
    </QueryClientProvider>,
  )
  const toggle = () => view.getByTestId('capa-space-3d') as HTMLInputElement
  return { view, notices, floors, toggle }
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

  it('3D 칸 안에서 친 걷기 키는 설비 세션 표지를 묻지 않는다', async () => {
    const { view, toggle } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-island')).toBeTruthy())
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space3d')).toBeTruthy())
    const asked = () => requested.filter((line) => line.includes('/space/stamp')).length
    const before = asked()
    fireEvent.keyDown(view.getByTestId('capa-space3d'), { code: 'KeyW', key: 'w' })
    expect(asked()).toBe(before)
    // 칸 밖 키는 그대로 묻는다.
    fireEvent.keyDown(toggle(), { code: 'Space', key: ' ' })
    await waitFor(() => expect(asked()).toBe(before + 1))
  })
})
