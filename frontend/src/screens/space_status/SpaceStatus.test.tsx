import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ComponentArgs, EditorModule } from '../../space/bridge.ts'
import { screenValues } from '../../state/screenValues.ts'
import type { FloorStateEditor } from './api.ts'
import { buildingState, cellText, changedCount, savedDraft } from './FloorList.tsx'
import { fuzzyFilter, hasMatch } from './fuzzy.ts'
import { SpaceStatusScreen, type SpaceNotice } from './SpaceStatusScreen.tsx'

const FLOORS = [
  { label: 'C1 1F', param: 'C1-1F', inactive: false, selectable: true },
  { label: 'C1 2F', param: 'C1-2F', inactive: false, selectable: true },
  { label: 'C5 6F', param: 'C5-6F', inactive: true, selectable: false },
]
const TOGGLES = {
  edit: { label: '배치 편집', help: '끌어 놓아 고칩니다', lock: null, visible: true },
  compare: { label: '공식과 견주기', help: '견줍니다', lock: '공식 배치를 보는 중입니다' },
  arrival: { label: '반입 일정', help: '반입 일정', lock: '층 도면에서 씁니다.' },
}

function drawing(key: string, epoch: string) {
  return {
    editor: { key, data: { epoch, mode: key.includes('editor') ? 'edit' : 'view' }, events: ['apply', 'navigate'] },
    meta: {
      today: '2026-12-02',
      asOf: '2026-12-02',
      asOfRange: ['2025-12-02', '2027-12-02'],
      basis: '공정구분',
      floors: FLOORS,
      floorJump: '층 바로 가기',
      toggles: TOGGLES,
      pending: pending,
      draftId: null,
      generation: 1,
      rebuilt: null,
    },
  }
}

const COLUMNS = [
  { name: '동', kind: 'text', help: null },
  { name: '층', kind: 'text', help: null },
  { name: '사용', kind: 'checkbox', help: '끈 층' },
  { name: '배치대수', kind: 'number', help: null },
  { name: '점유율', kind: 'percent', help: null },
]

const SCREEN_VIEW = {
  blocks: {},
  meta: { today: '2026-12-02', asOf: '2026-12-02', basis: '공정구분' },
  screen: {
    floorList: {
      label: '층 목록',
      help: '행을 고르면 그 층이 열립니다.',
      toggle: { label: '사용 편집', visible: true, lock: null, help: '층마다 사용' },
      active: { columns: COLUMNS, rows: [['C1', '1F', true, 74, 0.111], ['C1', '2F', true, 117, 0.1755]], floors: ['C1-1F', 'C1-2F'] },
      inactive: { columns: COLUMNS, rows: [['C5', '6F', false, 0, 0]], floors: ['C5-6F'] },
      inactiveLabel: '비활성 층 1개',
    },
    search: {
      label: '설비 찾기',
      targets: {
        'DEMO-AVI-001': { floor: 'C4-2F', place: 'unplaced', focus: null, message: '「DEMO-AVI-001」 C4 2F · 미배치(좌표 없음)' },
        'DEMO-AVI-003': { floor: 'C4-2F', place: 'placed', focus: 'DEMO-AVI-003', message: null },
        'DEMO-LGR-002': { floor: 'C1-2F', place: 'placed', focus: 'DEMO-LGR-002', message: null },
      },
    },
    card: {
      label: '색 기준',
      help: '도면 상자를 무엇으로 칠할지',
      options: ['공정구분', '투자Capa', '필요 단축'],
      locked: { '필요 단축': '시험 빌드는 아직' },
      value: '공정구분',
      groups: [
        { name: 'PKG', on: true, fill: 'var(--capa-pkg-fill)' },
        { name: 'TEST', on: true, fill: 'var(--capa-test-fill)' },
      ],
      capaEmpty: null,
    },
    fabButton: { label: 'FAB 전체', help: 'FAB 전체 배치로' },
    exited: { icon: 'logout', text: '반출/이설 마침 2대 제외', help: '기준일' },
  },
}

const PRINT_WHERE = 'C1 2F 레이아웃 인쇄'
let pending = false
let requested: string[] = []
let bodies: Record<string, unknown> = {}

function envelope(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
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

beforeEach(() => {
  pending = false
  requested = []
  bodies = {}
  screenValues.setState({ values: {} })
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input)
      const method = init?.method ?? 'GET'
      requested.push(`${method} ${url}`)
      if (init?.body) bodies[url.split('?')[0] ?? url] = JSON.parse(String(init.body))
      if (url.endsWith('/space/editor/assets'))
        return Promise.resolve(envelope({ html: '<div></div>', css: '', digest: 'd', module: '/m.js' }))
      if (url.includes('/views/space-status')) return Promise.resolve(envelope(SCREEN_VIEW))
      if (url.includes('/space/draft/save')) return Promise.resolve(envelope({ saved: true, message: '설비 데이터를 저장했습니다 — 공통 대장 r4.' }))
      if (url.includes('/space/draft')) {
        return Promise.resolve(
          envelope(
            pending
              ? { ...IDLE, pending: true, title: '저장 안 한 배치 변경', parts: ['호기 배치 1건'], fabOnly: false, saveHelp: '저장', discardAllHelp: '버림' }
              : IDLE,
          ),
        )
      }
      if (url.includes('/space/fab/view')) return Promise.resolve(envelope(drawing('space_fab_viewer', 'fab|1')))
      const floor = /\/space\/floors\/([^/?]+)\/(view|editor)/.exec(url)
      if (floor) {
        const kind = floor[2] === 'editor' ? 'editor' : 'viewer'
        return Promise.resolve(envelope(drawing(`space_layout_${kind}_${floor[1]}`, `${kind}|${floor[1]}|${pending ? 2 : 1}`)))
      }
      if (url.includes('/apply')) {
        pending = true
        return Promise.resolve(envelope({ accepted: true, message: 'C1 2F 배치를 편집본에 적용했습니다.', draft: {}, generation: 2 }))
      }
      if (url.includes('/space/floor-states') && method === 'GET') return Promise.resolve(envelope(EDITOR))
      if (url.includes('/space/floor-states')) return Promise.resolve(envelope({ saved: true, message: '층 사용 설정을 저장했습니다 — 비활성 2개', version: 2 }))
      if (url.includes('/print-note')) {
        const sent = JSON.parse(String(init?.body)) as { hidden?: number; failed?: boolean }
        if (sent.failed) return Promise.resolve(envelope({ text: `${PRINT_WHERE} · 인쇄 문서를 만들지 못했습니다 — 다시 눌러 봅니다`, kind: 'error', code: 'FL-04' }))
        return Promise.resolve(
          envelope(
            sent.hidden
              ? { text: `${PRINT_WHERE} · 최소 글자로 들어가지 않은 설비명 ${sent.hidden}개를 빼고 찍었습니다(최소 6pt)`, kind: 'info', code: 'FL-02' }
              : { text: null, kind: 'info', code: null },
          ),
        )
      }
      return Promise.resolve(envelope(null, 404))
    }),
  )
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const EDITOR: FloorStateEditor = {
  version: 1,
  rows: [
    { floor: 'C1-1F', 동: 'C1', 층: '1F', use: true, reason: null, units: 74, placed: 74, unplaced: 0 },
    { floor: 'C1-2F', 동: 'C1', 층: '2F', use: true, reason: null, units: 0, placed: 0, unplaced: 0 },
    { floor: 'C5-6F', 동: 'C5', 층: '6F', use: false, reason: '창고 전환', units: 0, placed: 0, unplaced: 0 },
  ],
  reasonMax: 20,
  buildings: ['C1', 'C5'],
  bulk: [
    { value: 'ACTIVE', label: '사용' },
    { value: 'UNUSED', label: '사용 안 함' },
    { value: 'NOT_LINE', label: '생산라인 아님' },
  ],
  help: { save: 's', use: 'u', reason: 'r', units: 'n', placed: 'p', unplaced: 'q', confirm: 'c' },
  openConfirm: '열까요?',
  openDiscardLabel: '변경을 버리고 열기',
}

function setup(initialFloor: string | null = null) {
  const calls: ComponentArgs[] = []
  const module: EditorModule = { default: (component) => void calls.push(component) }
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
  return { view, calls, notices, floors }
}

describe('Space 현황 화면', () => {
  it('FAB 전체에 층 목록 · 반출/이설 · 설비 찾기 · 색 기준이 서고, 「필요 단축」 은 까닭 풍선과 함께 꺼진다', async () => {
    const { view } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-table')).toBeTruthy())
    const rows = view.getByTestId('capa-space-floor-table').querySelectorAll('tbody tr')
    expect(rows).toHaveLength(2)
    expect(rows[0]?.textContent).toContain('11.10%')
    expect(view.getByTestId('capa-space-exited').textContent).toContain('반출/이설 마침 2대 제외')
    const shortening = view.getByTestId('capa-space-basis').querySelector('[data-disabled]')
    expect(shortening?.getAttribute('title')).toBe('시험 빌드는 아직')
    expect(view.getByTestId('capa-space-fab').className).toContain('st-button-primary')
  })

  it('층 목록 행을 누르면 그 층을 열고 주소 낱말을 고친다 · 비활성 층 펼침에서도 연다', async () => {
    const { view, floors } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-table')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-table').querySelector('tr[data-floor=C1-2F]') as Element)
    await waitFor(() => expect(floors.at(-1)).toBe('C1-2F'))
    await waitFor(() => expect(requested.some((line) => line.includes('/space/floors/C1-2F/view'))).toBe(true))
  })

  it('설비 찾기 — 퍼지 거름으로 고르면 그 층을 맞춤(focus)과 함께 열고, 도면 밖 호기면 알림 한 마디를 낸다', async () => {
    const { view, floors, notices } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-search')).toBeTruthy())
    const search = view.getByTestId('capa-space-search')
    fireEvent.mouseDown(search)
    fireEvent.change(search, { target: { value: 'avi1' } })
    fireEvent.keyDown(search, { key: 'Enter' })
    await waitFor(() => expect(floors.at(-1)).toBe('C4-2F'))
    expect(notices.at(-1)?.text).toContain('미배치(좌표 없음)')
    fireEvent.click(view.getByTestId('capa-space-fab'))
    await waitFor(() => expect(view.getByTestId('capa-space-search')).toBeTruthy())
    const again = view.getByTestId('capa-space-search')
    fireEvent.mouseDown(again)
    fireEvent.change(again, { target: { value: 'lgr2' } })
    fireEvent.keyDown(again, { key: 'Enter' })
    await waitFor(() => expect(requested.some((line) => line.includes('focus=DEMO-LGR-002'))).toBe(true))
  })

  it('적용하면 서버 편집본에 얹고 다시 받아 저장 안 한 배치 상자가 서며, 「배치 저장」 이 저장 글을 알린다', async () => {
    const { view, calls, notices } = setup('C1-2F')
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space-unsaved')).toBeTruthy())
    const editor = calls.at(-1)
    await act(async () => {
      editor?.setTriggerValue('apply', { epoch: 'editor|C1-2F|1', changes: [] })
      await Promise.resolve()
    })
    await waitFor(() => expect(view.getByTestId('capa-space-unsaved-title').textContent).toContain('호기 배치 1건'))
    expect(notices.some((notice) => notice.code === 'FL-01')).toBe(true)
    fireEvent.click(view.getByTestId('capa-space-save'))
    await waitFor(() => expect(notices.some((notice) => notice.code === 'SP-SAVE')).toBe(true))
    expect(bodies['/api/v1/space/draft/save']).toEqual({ note: '', savedBy: '' })
  })

  it('층 보기 「레이아웃 인쇄」 알림 — 그린 epoch 값만 보내 서버가 지은 글로 알리고, 옛 epoch · 알릴 것 없는 값은 알리지 않는다', async () => {
    const { calls, notices } = setup('C1-2F')
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    const viewer = calls.at(-1)
    const printed = () => notices.filter((notice) => notice.text.startsWith(PRINT_WHERE))
    await act(async () => {
      viewer?.setTriggerValue('printNote', { epoch: 'viewer|C1-1F|1', hidden: 3, minPt: 6 })
      viewer?.setTriggerValue('printNote', { epoch: 'viewer|C1-2F|1', hidden: 0, minPt: 6 })
      await Promise.resolve()
    })
    await waitFor(() => expect(requested.filter((line) => line.includes('/print-note'))).toHaveLength(1))
    expect(requested.find((line) => line.includes('/print-note'))).toContain('POST /api/v1/space/floors/C1-2F/print-note')
    expect(printed()).toHaveLength(0)
    await act(async () => {
      viewer?.setTriggerValue('printNote', { epoch: 'viewer|C1-2F|1', hidden: 2, minPt: 6 })
      await Promise.resolve()
    })
    await waitFor(() => expect(printed()).toHaveLength(1))
    expect(bodies['/api/v1/space/floors/C1-2F/print-note']).toEqual({ epoch: 'viewer|C1-2F|1', hidden: 2, minPt: 6 })
    expect(printed()[0]).toMatchObject({ kind: 'info', code: 'FL-02' })
    expect(printed()[0]?.text).toContain('설비명 2개를 빼고 찍었습니다(최소 6pt)')
    await act(async () => {
      viewer?.setTriggerValue('printNote', { epoch: 'viewer|C1-2F|1', failed: true })
      await Promise.resolve()
    })
    await waitFor(() => expect(printed()).toHaveLength(2))
    expect(printed()[1]).toMatchObject({ kind: 'error', code: 'FL-04' })
  })

  it('층 사용 편집 — 체크를 끄면 바뀐 층 수가 오르고 저장은 초안 · 출발 version 을 싣는다', async () => {
    const { view, notices } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-edit')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space-floor-editor')).toBeTruthy())
    const box = view.getByTestId('capa-space-floor-editor').querySelector('tr[data-floor=C1-2F] input[type=checkbox]') as HTMLInputElement
    fireEvent.click(box)
    await waitFor(() => expect(view.getByText('바뀐 층 1개')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-save'))
    await waitFor(() => expect(notices.some((notice) => notice.code === 'SP-FLOOR')).toBe(true))
    expect(bodies['/api/v1/space/floor-states']).toEqual({
      floors: { 'C1-2F': 'UNUSED', 'C5-6F': '창고 전환' },
      expectedVersion: 1,
      confirmed: null,
    })
  })
})

describe('층 사용 편집 규칙 · 표 글', () => {
  it('저장본 초안 · 바뀐 층 수 · 동 머리 값', () => {
    const saved = savedDraft(EDITOR)
    expect(saved).toEqual({ 'C5-6F': '창고 전환' })
    expect(changedCount({ ...saved, 'C1-1F': 'UNUSED' }, saved, EDITOR)).toBe(1)
    expect(buildingState({}, 'C1', EDITOR)).toBe('ACTIVE')
    expect(buildingState({ 'C1-1F': 'UNUSED', 'C1-2F': 'UNUSED' }, 'C1', EDITOR)).toBe('UNUSED')
    expect(buildingState({ 'C1-1F': 'UNUSED' }, 'C1', EDITOR)).toBeNull()
    expect(buildingState(saved, 'C5', EDITOR)).toBeNull()
  })

  it('표 칸 글 — % 소수 둘째 자리 고정 · 대수 localized', () => {
    expect(cellText({ name: '점유율', kind: 'percent', help: null }, 0.1755)).toBe('17.55%')
    expect(cellText({ name: '배치대수', kind: 'number', help: null }, 1234)).toBe('1,234')
    expect(cellText({ name: '배치대수', kind: 'number', help: null }, 0.25)).toBe('0.25')
    expect(cellText({ name: '동', kind: 'text', help: null }, null)).toBe('')
  })
})

describe('고르기 칸 퍼지 거름(fzy)', () => {
  it('친 글자가 차례대로 든 것만 · 붙어 맞을수록 앞', () => {
    expect(hasMatch('avi3', 'DEMO-AVI-003')).toBe(true)
    expect(hasMatch('3iva', 'DEMO-AVI-003')).toBe(false)
    const names = ['DEMO-AVI-013', 'DEMO-AVI-003', 'DEMO-LGR-003']
    expect(fuzzyFilter(names, 'avi003')[0]).toBe('DEMO-AVI-003')
    expect(fuzzyFilter(names, 'lgr')).toEqual(['DEMO-LGR-003'])
    expect(fuzzyFilter(names, '')).toEqual(names)
  })
})
