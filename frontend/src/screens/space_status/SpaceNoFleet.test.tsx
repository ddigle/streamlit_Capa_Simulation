// Purpose: 시험 — 호기 없는 Space 현황(지금 「샘플 데이터」 끈 모습: 카드 값 한 마디 · 본문 연결 대기 · 남은 「필요 단축」 되돌림).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { EditorModule } from '../../space/bridge.ts'
import { readScreenValue, screenValues, writeScreenValue } from '../../state/screenValues.ts'
import { SpaceStatusScreen } from './SpaceStatusScreen.tsx'

// 새 앱 글(stale-texts (가) — 서버 space_no_fleet.NO_UNITS_HELP · SAMPLE_COMPARE_LOCK, 「샘플 데이터」 스위치 구절 없음).
const NO_UNITS_HELP =
  '가용설비 현황 「설비 마스터」 탭에서 호기를 입력하면 화면을 살펴볼 수 있습니다. 호기가 없어도 본문의 S.PKG FAB 전체 배치(층 블록·영역·글자)는 고치고 저장할 수 있습니다.'
const TOGGLES = {
  edit: { label: '배치 편집', help: '층 블록·영역·글자를 끌어 놓아', lock: null, visible: true },
  compare: { label: '공식과 견주기', help: '견줍니다', lock: '설비 저장본이 없어 공식과 견줄 배치가 없습니다.' },
  arrival: { label: '반입 일정', help: '반입 일정', lock: '층 도면에서 씁니다.' },
}
const FLOORS = [{ label: 'C1 1F', param: 'C1-1F', inactive: false, selectable: true }]
const VIEW = {
  blocks: {},
  process: null,
  meta: { today: '2026-12-05', asOf: '2026-12-05', basis: '공정구분' },
  screen: {
    floorList: {
      label: '층 목록',
      help: '행을 고르면 그 층이 열립니다.',
      toggle: { label: '사용 편집', visible: true, lock: null, help: '층마다 사용' },
      active: { columns: [{ name: '동', kind: 'text', help: null }], rows: [['C1']], floors: ['C1-1F'] },
      inactive: null,
      inactiveLabel: null,
    },
    search: { label: '설비 찾기', targets: {} },
    card: { label: '', help: '', options: [], locked: {}, value: '공정구분', groups: [], capaEmpty: null, noUnits: { text: '조회할 호기 없음', help: NO_UNITS_HELP } },
    fabButton: { label: 'FAB 전체', help: 'FAB 전체 배치로' },
    exited: null,
    layer: null,
    conditions: null,
    alerts: [],
    noFleet: true,
    pending: {
      heading: { icon: 'pending', text: 'Space 현황', help: '설비 운영 DB가 붙으면 아래 값이 이 자리에 들어옵니다.' },
      slot: { title: '설비 운영 DB 연결 대기', text: '', min_height: '72px', print_min_height: '72px' },
    },
  },
}
const IDLE = {
  pending: false,
  idle: { mark: '저장할 배치 변경 없음', detailsHelp: 'd', saveHelp: 's', discardHelp: 'x' },
  notePlaceholder: '변경 메모',
  noteLabel: '변경 메모',
  savedByLabel: '저장자(선택)',
  savedByPlaceholder: '저장자',
  draftId: 'D1',
  generation: 1,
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
  requested = []
  screenValues.setState({ values: {} })
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL) => {
      const url = String(input)
      requested.push(url)
      if (url.includes('/space/stamp')) return Promise.resolve(envelope({ stamp: 'S-1' }))
      if (url.endsWith('/space/editor/assets')) return Promise.resolve(envelope({ html: '<div></div>', css: '', digest: 'd', module: '/m.js' }))
      if (url.includes('/views/space-status')) return Promise.resolve(envelope(VIEW))
      if (url.includes('/space/draft')) return Promise.resolve(envelope(IDLE))
      if (url.includes('/space/fab/view'))
        return Promise.resolve(
          envelope({
            editor: { key: 'space_fab_viewer', data: { epoch: 'fab|1', mode: 'view' }, events: ['navigate'] },
            meta: {
              today: '2026-12-05',
              asOf: '2026-12-05',
              asOfRange: ['2025-12-05', '2027-12-05'],
              basis: '공정구분',
              floors: FLOORS,
              floorJump: '층 바로 가기',
              toggles: TOGGLES,
              pending: false,
              draftId: 'D1',
              generation: 1,
              rebuilt: null,
              rebuiltShort: null,
              stamp: 'S-1',
              session: { mark: null, action: null, official: null, discard: { label: '변경을 버리고 불러오기', help: 'h' } },
            },
          }),
        )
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
  return render(
    <QueryClientProvider client={client}>
      <SpaceStatusScreen loadModule={() => Promise.resolve(module)} />
    </QueryClientProvider>,
  )
}

describe('호기 없는 Space 현황(지금 「샘플 데이터」 끈 모습)', () => {
  it('「Space 조건」 은 값 한 마디 + 풍선만이고(색 기준 라디오 · 그룹 없음), 본문 머리에 제목 + 점선 「연결 대기」 가 도면 · 층 목록보다 먼저 선다', async () => {
    const view = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-no-units')).toBeTruthy())
    expect(view.getByTestId('capa-space-no-units').textContent).toContain('조회할 호기 없음')
    expect(view.queryByTestId('capa-space-basis')).toBeNull()
    expect(view.container.querySelector('[data-testid^="capa-space-group-"]')).toBeNull()
    const pending = view.getByTestId('capa-space-pending')
    expect(pending.querySelector('.st-heading')?.textContent).toContain('Space 현황')
    const slot = pending.querySelector('[data-key="pending-source-slot"]')
    expect(slot?.textContent).toContain('설비 운영 DB 연결 대기')
    expect((slot as HTMLElement | null)?.style.minHeight).toBe('72px')
    await waitFor(() => expect(view.getByTestId('capa-space-floor-list')).toBeTruthy())
    const list = view.getByTestId('capa-space-floor-list')
    expect(pending.compareDocumentPosition(list) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    // 견주기는 샘플 갈래 글로 잠긴다(서버 글 그대로).
    const compare = view.getByTestId('capa-space-compare') as HTMLInputElement
    expect(compare.disabled).toBe(true)
  })

  it('남은 색 기준 「필요 단축」 은 호기 없는 답을 받으면 기본으로 되돌려 공통 줄 질의를 끈다(지금 sidebar_rows_stale)', async () => {
    writeScreenValue('space_status', 'basis', '필요 단축')
    const view = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-no-units')).toBeTruthy())
    await waitFor(() => expect(readScreenValue<string | null>('space_status', 'basis', null)).toBeNull())
    const last = requested.filter((url) => url.includes('/views/space-status')).at(-1) ?? ''
    expect(new URL(last, 'http://x').searchParams.get('basis')).toBeNull()
  })

  it('다른 남은 색 기준(투자Capa)은 그대로 둔다(지금도 세션 값 그대로 — 다시 호기가 생기면 그 기준)', async () => {
    writeScreenValue('space_status', 'basis', '투자Capa')
    const view = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-no-units')).toBeTruthy())
    expect(readScreenValue<string | null>('space_status', 'basis', null)).toBe('투자Capa')
  })
})
