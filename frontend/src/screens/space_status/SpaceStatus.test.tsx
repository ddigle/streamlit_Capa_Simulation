// Purpose: 시험 — Space 현황 화면.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { watchFetch } from '../../api/writeWatch.ts'
import type { ComponentArgs, EditorModule } from '../../space/bridge.ts'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { screenValues } from '../../state/screenValues.ts'
import { SESSION } from '../../text/gen/session.ts'
import type { FloorStateEditor } from './api.ts'
import { buildingState, cellText, changedCount, savedDraft } from './FloorList.tsx'
import { fuzzyFilter, hasMatch } from './fuzzy.ts'
import { SpaceStatusScreen, type LayerLink, type SpaceNotice } from './SpaceStatusScreen.tsx'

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
      draftId: rebuilt ? 'D-rebuilt' : null,
      generation: 1,
      rebuilt: rebuilt ? REBUILT_NOTE : null,
      rebuiltShort: rebuilt ? REBUILT_SHORT : null,
      stamp: drawnStamp,
    },
  }
}

const REBUILT_NOTE = '다른 사용자가 공통 대장 r2를 저장해 저장하지 않은 설비 편집을 버렸습니다 — 가정 배치 편집 1대(호기 위치)는 그 위에 다시 얹었습니다.'
const REBUILT_SHORT = '다른 사용자가 공통 대장 r2를 저장해 내 설비 편집을 버렸습니다'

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
        'DEMO-OFF-001': { floor: 'C5-6F', place: 'placed', focus: 'DEMO-OFF-001', message: null },
      },
    },
    card: {
      label: '색 기준',
      help: '도면 상자를 무엇으로 칠할지',
      options: ['공정구분', '투자Capa', '필요 단축'],
      locked: {},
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

const SHORT = '필요 단축'
const LAYER = {
  card: {
    switch: { label: '현재 일정 기준', options: ['Static', '설비 마스터'], value: 'Static', help: '현재 일정을 무엇으로' },
    dim: { label: '단축 없는 호기 흐리게', value: true },
    line: { icon: 'grid_view', text: '2026-12~2027-11', help: '필요 단축 · 설비 시나리오 「운영 일정」 기준' },
  },
  level: {
    label: '목표 확보율',
    value: 1.1,
    text: '110%',
    options: [1.0, 1.1, 1.2].map((value) => ({ value, text: `${Math.round(value * 100)}%` })),
    preset: 1.1,
    entryLabel: '% (50 ~ 300)',
    entry: 110,
    resting: false,
    restHelp: '배치 편집 중에는',
  },
  summary: { icon: 'event_upcoming', text: '목표 110% · 단축 16대(도면 16 · 자리 없음 0) · 최대 −194일 · 기한 지남 0 · 추가 호기 6대', help: '추가N 은' },
  virtuals: { label: '도면에 자리가 없는 추가 호기 1대', table: { columns: ['공정', '이름', '필요 Qual', '대상 월'], rows: [['Mold', '추가1', '2027-04-25', '2027-05']] } },
  stop: null,
  resting: false,
  restNote: null,
}
const CONDITIONS = {
  items: [],
  rows: [
    { slug: 'scenario', name: '시나리오 · r3', status: null, value: '정기 검토 · r3', icon: 'layers', pending: false },
    { slug: 'space_target', name: '목표 확보율', status: null, value: '110%', icon: 'flag', pending: false },
  ],
  selected: [202601, 202812],
}
const PANEL = {
  key: 'C1_2F',
  head: { icon: 'event_upcoming', text: '이 층 · 목표 110% · 단축 6대 · 최대 −55일', help: null },
  chips: {
    label: '이 층 공정',
    help: '고르면 다른 공정의 호기',
    options: [
      { value: 'Pre B/D', text: 'Pre B/D · 6대 최대 −55일' },
      { value: 'Wafer Grinding', text: 'Wafer Grinding · 단축 없음' },
    ],
    value: null,
  },
  picked: null,
  empty: null,
  rows: { title: '이 층에서 단축할 호기', table: { columns: ['호기', '공정', '단축(일)'], rows: [['DEMO-PBD-035', 'Pre B/D', 24]] }, pick: ['DEMO-PBD-035'] },
  loose: null,
}

const PRINT_WHERE = 'C1 2F 레이아웃 인쇄'
let pending = false
let stale = false
// 남의 저장으로 다시 세운 편집본(도면 답 meta.rebuilt — 다음 적용 · 저장 · 버리기까지 모든 답이 싣는다).
let rebuilt = false
// 낡은 세션 — 층 편집기 답이 새 호기 폼을 끈 까닭을 싣는다(지금 편집기 위 lock_clock 캡션).
let newUnitLock: string | null = null
// 설비 세션 표지 — 도면 답이 싣는 것과 /space/stamp 가 지금 답하는 것(남이 발행하면 바뀐다).
let drawnStamp = 'S-1'
let liveStamp = 'S-1'
let requested: string[] = []
let bodies: Record<string, unknown> = {}
// 남이 그 시나리오에 다른 배치를 저장해 잠긴 쌍 위에 저장 안 한 배치 변경을 든 편집본(한 단계 불러오기 장면).
let lockedDraft = false
// 층 사용을 고칠 수 없게 된 화면(등급이 내려감) — 층 목록 「사용 편집」 토글이 서지 않는다.
let floorLocked = false
// 그 탭에 저장하지 않은 설비 편집이 있다(「변경을 버리고 불러오기」 확인 창구).
let editsUnsaved = false
// 층 편집기 창구가 그 사이 잠긴 쌍이라 편집기 없이 잠김 까닭을 싣는다.
let editorLocked = false
// 적용 답이 싣는 겹침 상태 알림(EQ-17)과, 붙든 화면 묶음 답(적용 뒤 다시 받기가 저장 답보다 늦는 장면)을 풀 함수들.
let applyNotes: unknown[] | null = null
let saveNotes: unknown[] | null = null
let viewOverlap = false
let overlapNow = false
// 필요 단축 묶음 답의 상태 알림(없으면 빈 목록).
let shortAlerts: unknown[] = []
// 묶음 답이 싣는 켜진 겹침 표지(남의 저장 뒤 범위가 바뀐 표지로 갈아 끼운다).
let overlapAlert: unknown = null
let holdViews = false
let heldViews: (() => void)[] = []
// 「호기 정보」 창 칸이 막혀 거부되는 적용(답이 막힌 칸 판정 · EQ-25 를 싣는다).
let applyRefused = false
// 칸 확인 답을 붙든다(풀 함수들) — 확인이 닿기 전에 누른 「적용」 장면.
let holdChecks = false
// 층 사용 저장 답을 바꿔 줄 때(충돌 경고 · 「바뀐 층이 없습니다.」 안내 · Error 면 요청이 닿지 못함) — 비면 저장됨.
let floorAnswers: unknown[] = []
let heldChecks: (() => void)[] = []

function envelope(data: unknown, status = 200): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {} }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

// 서버 `report_layout_warnings` 가 내는 꼴(겹침이 있으면 켜짐 · 지문, 없으면 꺼짐).
const OVERLAP_ON = {
  code: 'EQ-17',
  kind: 'state',
  level: 'check',
  short: '겹친 호기 1건(C3 1F) — 목록: Alarm › 이 줄',
  full: 'Space 편집본 · 겹친 호기 1건(C3 1F) — 저장은 막지 않습니다.',
  scope: 'eq:S1|R3',
  fp: 'fp-overlap-1',
  active: true,
  tables: [{ title: '겹침', columns: ['종류', '층', '호기', '상대'], rows: [['겹친 호기', 'C3 1F', 'U-1', 'U-2']] }],
}
// 서버 `verdict_payload` 의 막힌 칸 한 줄 · `sheet_alerts` 가 내는 EQ-25 사건 알림 꼴.
const BLOCKED_CELL = { id: 'U-1', col: '반입일정', text: '2026-08-01', rule: 'schedule_order', message: '제진대·물류·반입·Qual 일정 순서가 올바르지 않습니다' }
const SHEET_ALERT = {
  id: 'eq25-check',
  code: 'EQ-25',
  kind: 'event',
  level: 'check',
  short: 'U-1 반입일정 2026-08-01 — 제진대·물류·반입·Qual 일정 순서가 올바르지 않습니다',
  full: '「호기 정보」 창에서 고친 칸을 막았습니다.\nU-1 반입일정 2026-08-01 — 제진대·물류·반입·Qual 일정 순서가 올바르지 않습니다',
  cause: '「호기 정보」 칸 확정',
  detail: 'schedule_order',
  page: 'Space 현황',
  href: 'space_status',
}
const OVERLAP_OFF = { ...OVERLAP_ON, short: 'Space — 편집본의 겹친 호기 · 가린 요소 · 중복 층 블록', fp: '', active: false, tables: [] }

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
  stale = false
  rebuilt = false
  newUnitLock = null
  drawnStamp = 'S-1'
  liveStamp = 'S-1'
  lockedDraft = false
  floorLocked = false
  editsUnsaved = false
  editorLocked = false
  applyNotes = null
  saveNotes = null
  viewOverlap = false
  overlapNow = false
  shortAlerts = []
  overlapAlert = null
  holdViews = false
  heldViews = []
  applyRefused = false
  holdChecks = false
  heldChecks = []
  floorAnswers = []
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
      if (url.includes('/equipment-scenarios/activation'))
        return Promise.resolve(envelope({ scenario_id: 'S1', schedule_revision_id: 'R3', label: '셋업 가속안 · r3', notices: [] }))
      if (url.includes('/equipment-scenarios/edits/discard')) return Promise.resolve(envelope({ discarded: true }))
      if (url.includes('/equipment-scenarios/edits')) return Promise.resolve(envelope({ unsaved: editsUnsaved, discard: 'd', discard_help: 'h' }))
      if (url.includes('/space/stamp')) return Promise.resolve(envelope({ stamp: liveStamp }))
      if (url.endsWith('/space/editor/assets'))
        return Promise.resolve(envelope({ html: '<div></div>', css: '', digest: 'd', module: '/m.js' }))
      if (url.includes('/views/space-status')) {
        const short = new URL(url, 'http://x').searchParams.get('basis') === SHORT
        const view = floorLocked
          ? {
              ...SCREEN_VIEW,
              screen: {
                ...SCREEN_VIEW.screen,
                floorList: {
                  ...SCREEN_VIEW.screen.floorList,
                  toggle: { ...SCREEN_VIEW.screen.floorList.toggle, visible: false, dropped: '층 사용을 고칠 수 없게 되어 저장하지 않은 층 {count}개의 편집을 버렸습니다.' },
                },
              },
            }
          : SCREEN_VIEW
        const overlapView = viewOverlap ? { ...view, screen: { ...view.screen, alerts: [overlapNow ? (overlapAlert ?? OVERLAP_ON) : OVERLAP_OFF] } } : view
        const answer = () =>
          envelope(short ? { ...SCREEN_VIEW, screen: { ...SCREEN_VIEW.screen, card: { ...SCREEN_VIEW.screen.card, value: SHORT, groups: [] }, layer: LAYER, conditions: CONDITIONS, alerts: shortAlerts } } : overlapView)
        if (holdViews) return new Promise<Response>((resolve) => heldViews.push(() => resolve(answer())))
        return Promise.resolve(answer())
      }
      if (url.includes('/space/draft/save')) {
        overlapNow = false
        return Promise.resolve(
          envelope({
            saved: true,
            message: '설비 데이터를 저장했습니다 — 공통 대장 r4.',
            follow: { scenario_id: 'S1', schedule_revision_id: 'R5' },
            ...(saveNotes ? { alerts: saveNotes } : {}),
          }),
        )
      }
      if (url.includes('/space/draft/discard')) {
        const scope = (JSON.parse(String(init?.body)) as { scope: string }).scope
        lockedDraft = false
        return Promise.resolve(
          envelope(
            scope === 'layout_latest'
              ? { message: null, load: { target: { scenario: 'S1', revision: 'R3' }, done: '배치 변경을 버리고 최신 r3을 불러왔습니다 — 배치 편집을 할 수 있습니다.' } }
              : { message: '배치 변경만 버렸습니다 — 저장 안 한 설비 편집은 이제 없습니다.' },
          ),
        )
      }
      if (url.includes('/space/draft') && lockedDraft) {
        return Promise.resolve(
          envelope({
            ...IDLE,
            pending: true,
            title: '저장 안 한 배치 변경',
            parts: ['호기 배치 1건'],
            fabOnly: false,
            saveHelp: '배치 편집이 잠겨 저장하지 않습니다 — 「배치 변경만 버리기」 를 쓰세요.',
            saveDisabled: true,
            layoutLocked: true,
            discardAllHelp: '버림',
            lockedMark: { icon: 'lock', text: '배치 저장 잠김', help: '배치 편집이 잠겨 이 배치 변경은 저장하지 않습니다 — r3에 다른 배치가 저장됐습니다' },
            discardLayoutHelp: '배치 변경만 버립니다.',
            loadLatest: { label: '배치 변경 버리고 최신 r3 불러오기', help: '곧바로 최신을 불러옵니다.', target: { scenario: 'S1', revision: 'R3' } },
          }),
        )
      }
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
        const made = drawing(`space_layout_${kind}_${floor[1]}`, `${kind}|${floor[1]}|${pending ? 2 : 1}`)
        if (kind === 'editor' && newUnitLock) Object.assign(made.meta, { newUnitLock })
        if (kind === 'editor' && editorLocked)
          return Promise.resolve(envelope({ editor: null, meta: { ...made.meta, editLocked: '「셋업 가속안」 r4에 다른 배치가 저장됐습니다' } }))
        if (stale) {
          Object.assign(made.meta, {
            session: {
              mark: { icon: 'lock', text: '배치 잠김', help: '「셋업 가속안」 r3에 다른 배치가 저장됐습니다' },
              action: { label: '최신 r3 불러오기', help: '최신 r3으로 옮깁니다.', target: { scenario: 'S1', revision: 'R3' }, done: '최신 r3을 불러왔습니다' },
              official: null,
              discard: { label: '변경을 버리고 불러오기', help: '체크하면 풀립니다.' },
            },
          })
        }
        const short = new URL(url, 'http://x').searchParams.get('basis') === SHORT && kind === 'viewer'
        return Promise.resolve(envelope(short ? { ...made, meta: { ...made.meta, layer: { panel: PANEL, released: false, picked: null, stop: null } } } : made))
      }
      if (url.includes('/sheet-check')) {
        const sent = JSON.parse(String(init?.body)) as { epoch: string; seq: number; mount?: string }
        const answer = () =>
          envelope({
            verdict: { epoch: sent.epoch, mount: sent.mount ?? '', seq: sent.seq, blocked: [BLOCKED_CELL], follow: [] },
            alerts: sent.seq === 1 ? [SHEET_ALERT] : [],
          })
        if (holdChecks) return new Promise<Response>((resolve) => heldChecks.push(() => resolve(answer())))
        return Promise.resolve(answer())
      }
      if (url.includes('/apply') && applyRefused) {
        const sent = JSON.parse(String(init?.body)) as { epoch: string }
        return Promise.resolve(
          envelope({
            accepted: false,
            message: '',
            draft: null,
            sheetRefused: { epoch: sent.epoch, nonce: 'n-1', blocked: [BLOCKED_CELL], follow: [] },
            alerts: [{ ...SHEET_ALERT, id: 'eq25-apply', cause: '「적용」 누름' }],
          }),
        )
      }
      if (url.includes('/apply')) {
        pending = true
        overlapNow = viewOverlap
        return Promise.resolve(
          envelope({ accepted: true, message: 'C1 2F 배치를 편집본에 적용했습니다.', draft: {}, generation: 2, ...(applyNotes ? { alerts: applyNotes } : {}) }),
        )
      }
      if (url.includes('/space/floor-states') && method === 'GET') return Promise.resolve(envelope(EDITOR))
      if (url.includes('/space/floor-states') && floorAnswers.length > 0) {
        const next = floorAnswers.shift()
        return next instanceof Error ? Promise.reject(next) : Promise.resolve(envelope(next))
      }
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
  openLost: '적용하지 않은 편집이 사라집니다 — Space 현황 · 층 사용 편집',
  openDiscardLabel: '변경을 버리고 열기',
  openRefused: {
    'C1-1F': '저장하지 않은 층 사용 편집이 있어 「C1 1F」 층을 열지 않았습니다.',
    'C1-2F': '저장하지 않은 층 사용 편집이 있어 「C1 2F」 층을 열지 않았습니다.',
    'C5-6F': '저장하지 않은 층 사용 편집이 있어 「C5 6F」 층을 열지 않았습니다.',
  },
}

function setup(initialFloor: string | null = null, link: LayerLink | null = null) {
  const calls: ComponentArgs[] = []
  const module: EditorModule = { default: (component) => void calls.push(component) }
  const notices: SpaceNotice[] = []
  const floors: (string | null)[] = []
  const taken: (string | null)[] = []
  const opened: { path: string; params: Record<string, string> }[] = []
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <SpaceStatusScreen
        initialFloor={initialFloor}
        onFloorChange={(floor) => floors.push(floor)}
        onNotice={(notice) => notices.push(notice)}
        loadModule={() => Promise.resolve(module)}
        link={link}
        onLinkTaken={(floor) => taken.push(floor)}
        onOpenScreen={(path, params) => opened.push({ path, params })}
      />
    </QueryClientProvider>,
  )
  return { view, calls, notices, floors, taken, opened }
}

describe('Space 현황 화면', () => {
  it('FAB 전체에 층 목록 · 반출/이설 · 설비 찾기 · 색 기준이 서고, 「필요 단축」 도 고를 수 있다', async () => {
    const { view } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-table')).toBeTruthy())
    const rows = view.getByTestId('capa-space-floor-table').querySelectorAll('tbody tr')
    expect(rows).toHaveLength(2)
    expect(rows[0]?.textContent).toContain('11.10%')
    expect(view.getByTestId('capa-space-exited').textContent).toContain('반출/이설 마침 2대 제외')
    expect(view.getByTestId('capa-space-basis').querySelector('[data-disabled]')).toBeNull()
    expect(view.getByTestId('capa-space-fab').className).toContain('st-button-primary')
  })

  it('층 목록 머리 칸 풍선은 브라우저 title 이 아니라 공용 풍선이다 — 마우스를 올리면 그 칸 help 글이 선다(지금 st.dataframe 칸 help)', async () => {
    const { view } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-table')).toBeTruthy())
    const head = [...view.getByTestId('capa-space-floor-table').querySelectorAll('th')].find((cell) => cell.textContent === '사용') as HTMLElement
    expect(head.getAttribute('title')).toBeNull()
    fireEvent.pointerEnter(head, { pointerType: 'mouse' })
    await waitFor(() => expect(head.querySelector('[role=tooltip]')?.textContent).toBe('끈 층'), { timeout: 2500 })
    expect(head.getAttribute('aria-describedby')).toBe(head.querySelector('[role=tooltip]')?.id)
  })

  it('「필요 단축」 을 고르면 카드에 현재 일정 기준 · 흐리게 · 기준 달 줄, FAB 아래 요약 · 추가 호기가 서고 그 값을 실어 다시 받는다', async () => {
    const { view } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-basis')).toBeTruthy())
    fireEvent.click(view.getByLabelText(SHORT))
    await waitFor(() => expect(view.getByTestId('capa-space-layer-summary')).toBeTruthy())
    expect(view.getByTestId('capa-space-layer-summary').textContent).toContain('단축 16대')
    expect(view.getByTestId('capa-space-layer-line').textContent).toContain('2026-12~2027-11')
    expect(view.queryByTestId('capa-space-group-PKG')).toBeNull()
    fireEvent.click(view.getByText('설비 마스터'))
    await waitFor(() => expect(requested.some((line) => line.includes('sbasis=') && line.includes('/views/space-status'))).toBe(true))
    await waitFor(() => expect(view.getByTestId('capa-space-layer-dim')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-layer-dim'))
    await waitFor(() => expect(requested.some((line) => line.includes('dim=0') && line.includes('/space/fab/view'))).toBe(true))
    fireEvent.click(view.getByText('도면에 자리가 없는 추가 호기 1대'))
    await waitFor(() => expect(view.getByText('추가1')).toBeTruthy())
  })

  it('층 칸 — 칩을 고르면 그 공정을 싣고, 목록 줄을 누르면 그 호기를 이번 누름으로 싣는다', async () => {
    screenValues.getState().set('space_status::basis', SHORT)
    const { view } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-layer-panel')).toBeTruthy())
    expect(view.getByTestId('capa-space-layer-panel').textContent).toContain('이 층 · 목표 110% · 단축 6대')
    fireEvent.click(view.getByText('Pre B/D · 6대 최대 −55일'))
    await waitFor(() => expect(requested.some((line) => line.includes('chip=Pre+B%2FD') && line.includes('chipLevel=110'))).toBe(true))
    fireEvent.click(view.getByTestId('capa-space-layer-rows').querySelector('tbody tr') as Element)
    await waitFor(() => expect(requested.some((line) => line.includes('picked=DEMO-PBD-035') && line.includes('pickedNow=1'))).toBe(true))
  })

  it('잠긴 세션 — 「배치 잠김」 표지와 「최신 rM 불러오기」 가 서고, 누르면 그 쌍을 모든 요청에 싣고 알린다', async () => {
    stale = true
    const { view, notices } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-session-mark')).toBeTruthy())
    expect(view.getByTestId('capa-space-session-mark').textContent).toContain('배치 잠김')
    await waitFor(() => expect(requested.some((line) => line.includes('/equipment-scenarios/edits'))).toBe(true))
    fireEvent.click(view.getByTestId('capa-space-load-latest'))
    await waitFor(() => expect(notices.some((notice) => notice.code === 'SP-SWITCH' && notice.kind === 'success')).toBe(true))
    expect(requested.some((line) => line.includes('/equipment-scenarios/activation?scenario=S1&revision=R3'))).toBe(true)
    expect(appStore.getState().equipment).toEqual({ scenario: 'S1', revision: 'R3' })
  })

  it('잠긴 쌍의 배치 변경 — 「배치 저장 잠김」 표지 · 「배치 변경 버리고 최신 r3 불러오기」 한 번으로 배치 변경만 버리고 그 쌍을 싣는다(편집본째 버리지 않음)', async () => {
    stale = true
    lockedDraft = true
    appStore.getState().setEquipment({ scenario: 'S1', revision: 'R2' })
    const { view, notices } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-save-locked').textContent).toContain('배치 저장 잠김'))
    expect((view.getByTestId('capa-space-save') as HTMLButtonElement).disabled).toBe(true)
    expect(view.getByTestId('capa-space-discard-layout')).toBeTruthy()
    fireEvent.click(view.getByTestId('capa-space-discard-load-latest'))
    await waitFor(() => expect(notices.some((notice) => notice.code === 'SP-SWITCH' && notice.text.startsWith('배치 변경을 버리고 최신 r3'))).toBe(true))
    expect(bodies['/api/v1/space/draft/discard']).toEqual({ scope: 'layout_latest' })
    expect(requested.some((line) => line.includes('/equipment-scenarios/activation?scenario=S1&revision=R3'))).toBe(true)
    expect(requested.some((line) => line.includes('/equipment-scenarios/edits/discard'))).toBe(false)
    expect(appStore.getState().equipment).toEqual({ scenario: 'S1', revision: 'R3' })
  })

  it('도면 답이 다시 세운 편집본을 실으면 알림창 · Alarm 에 EQ-05 를 편집본마다 한 번 낸다(지금 앱 — 다시 세운 회차의 사건 알림)', async () => {
    rebuilt = true
    const { view, notices } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-rebuilt')).toBeTruthy())
    await waitFor(() => expect(notices.filter((notice) => notice.code === 'EQ-05')).toHaveLength(1))
    const told = notices.find((notice) => notice.code === 'EQ-05')
    expect(told).toEqual({ kind: 'warning', code: 'EQ-05', text: REBUILT_NOTE, short: REBUILT_SHORT, id: 'EQ-05:D-rebuilt' })
    // 다른 층 · FAB 답도 같은 편집본의 알림을 싣는다 — 같은 id 라 알림 칸이 한 번만 띄운다.
    fireEvent.click(view.getByTestId('capa-space-fab'))
    await waitFor(() => expect(requested.some((line) => line.includes('/space/fab/view'))).toBe(true))
    const ids = new Set(notices.filter((notice) => notice.code === 'EQ-05').map((notice) => notice.id))
    expect([...ids]).toEqual(['EQ-05:D-rebuilt'])
  })

  it('층 사용을 고칠 수 없게 되면 편집을 끄고 남은 초안을 버린 뒤 버린 층 수를 알림창(FL-03)에만 한 번 알린다 — 층 목록 곁 상자는 서지 않는다', async () => {
    floorLocked = true
    screenValues.setState({
      values: { 'space_status::floorState.editing': true, 'space_status::floorState.draft': { 'C1-1F': 'UNUSED', 'C1-2F': 'NOT_LINE' } },
    })
    const { view, notices } = setup()
    // 저장본(C5 6F 비활성)과 견준 바뀐 층 — C1 1F · C1 2F 를 끄고 C5 6F 를 켠 셋.
    const dropped = '층 사용을 고칠 수 없게 되어 저장하지 않은 층 3개의 편집을 버렸습니다.'
    await waitFor(() => expect(notices.some((notice) => notice.code === 'FL-03')).toBe(true))
    expect(view.queryByTestId('capa-space-floor-notice')).toBeNull()
    expect(screenValues.getState().values['space_status::floorState.draft']).toBeNull()
    expect(screenValues.getState().values['space_status::floorState.editing']).toBe(false)
    expect(view.queryByTestId('capa-space-floor-edit')).toBeNull()
    expect(notices.filter((notice) => notice.code === 'FL-03').map((notice) => [notice.kind, notice.text])).toEqual([['warning', dropped]])
    // 알림은 효과 자리라 — 같은 화면을 다시 그려도(「공식과 견주기」 를 켜 도면을 다시 물음) 또 내지 않는다.
    act(() => screenValues.getState().set('space_status::compare', true))
    await waitFor(() => expect(requested.some((line) => line.includes('/space/fab/view') && line.includes('compare=1'))).toBe(true))
    expect(notices.filter((notice) => notice.code === 'FL-03')).toHaveLength(1)
    expect(view.queryByTestId('capa-space-floor-notice')).toBeNull()
  })

  it('잃을 것이 있는 잠긴 세션 — 「최신 rM 불러오기」 는 팝오버 안 체크 뒤이고, 잠긴 동안 풍선이 체크가 푼다고 말한다', async () => {
    stale = true
    editsUnsaved = true
    const { view, notices } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-load-latest-popover')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-load-latest-popover'))
    const locked = view.getByTestId('capa-space-load-latest') as HTMLButtonElement
    expect(locked.disabled).toBe(true)
    // 까닭은 브라우저 title 이 아니라 공용 풍선(aria-describedby — 지금 st.button(help=) 의 Streamlit 풍선, Markdown 이라 뜬 동안만 선다)이다.
    expect(locked.title).toBe('')
    const tipText = (button: HTMLButtonElement) => document.getElementById(button.getAttribute('aria-describedby') ?? '')?.textContent ?? ''
    fireEvent.pointerEnter(locked, { pointerType: 'mouse' })
    await waitFor(() => expect(tipText(locked).startsWith('체크하면 풀립니다.')).toBe(true), { timeout: 2500 })
    fireEvent.pointerLeave(locked, { pointerType: 'mouse' })
    const box = view.getByTestId('capa-space-load-latest-popover').parentElement?.querySelector('input[type=checkbox]') as HTMLInputElement
    fireEvent.click(box)
    const open = view.getByTestId('capa-space-load-latest') as HTMLButtonElement
    expect(open.disabled).toBe(false)
    fireEvent.pointerEnter(open, { pointerType: 'mouse' })
    await waitFor(() => expect(tipText(open)).toBe('최신 r3으로 옮깁니다.'), { timeout: 2500 })
    fireEvent.pointerLeave(open, { pointerType: 'mouse' })
    fireEvent.click(open)
    await waitFor(() => expect(notices.some((notice) => notice.code === 'SP-SWITCH' && notice.kind === 'success')).toBe(true))
    expect(requested.some((line) => line.includes('POST') && line.includes('/equipment-scenarios/edits/discard?scenario=S1'))).toBe(true)
  })

  it('배치 편집을 켠 채 그 사이 잠긴 쌍 — 편집기 창구가 잠김 까닭을 실으면 편집을 끄고 보기로 다시 받는다', async () => {
    const { view } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-edit')).toBeTruthy())
    editorLocked = true
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(requested.some((line) => line.includes('/space/floors/C1-2F/editor'))).toBe(true))
    // 편집이 꺼져 보기(살려 둔 질의)로 돌아온다 — 오류 상자 없이.
    await waitFor(() => expect((view.getByTestId('capa-space-edit') as HTMLInputElement).checked).toBe(false))
    expect(view.queryByRole('alert')).toBeNull()
  })

  it('낡은 세션의 층 배치 편집 — 편집기 위에 새 호기를 넣지 않는 까닭 한 줄이 서고(이름 맨 글), 보기로 돌아오면 걷힌다', async () => {
    newUnitLock = '「가정~R3~X」 r3보다 최신 일정이 새로워 새 호기를 넣지 않습니다'
    const { view } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-edit')).toBeTruthy())
    expect(view.queryByTestId('capa-space-new-unit-lock')).toBeNull()
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space-new-unit-lock')).toBeTruthy())
    expect(view.getByTestId('capa-space-new-unit-lock').textContent).toContain('「가정~R3~X」 r3보다')
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(view.queryByTestId('capa-space-new-unit-lock')).toBeNull())
  })

  it('남의 발행 뒤 다음 누름 — 화면 안 누름이 설비 세션 표지를 묻고, 다르면 Space 를 다시 받는다(지금 앱 — 회차마다 목록을 다시 읽음)', async () => {
    const { view } = setup('C1-2F')
    await waitFor(() => expect(view.getByTestId('capa-space-edit')).toBeTruthy())
    const drawings = () => requested.filter((line) => line.includes('/space/floors/C1-2F/view')).length
    const stamps = () => requested.filter((line) => line.includes('/space/stamp')).length
    const before = drawings()
    // 표지가 같으면 묻기만 하고 다시 받지 않는다.
    fireEvent.pointerDown(view.getByTestId('capa-space-screen'))
    await waitFor(() => expect(stamps()).toBe(1))
    await new Promise((resolve) => setTimeout(resolve, 50))
    expect(drawings()).toBe(before)
    // 남이 발행해 표지가 바뀜 — 1초 안 누름은 묶고, 그 뒤 누름이 물어 다시 받는다.
    liveStamp = 'S-2'
    drawnStamp = 'S-2'
    fireEvent.pointerDown(view.getByTestId('capa-space-screen'))
    expect(stamps()).toBe(1)
    await new Promise((resolve) => setTimeout(resolve, 1_050))
    fireEvent.keyDown(view.getByTestId('capa-space-screen'), { key: 'a' })
    await waitFor(() => expect(stamps()).toBe(2))
    await waitFor(() => expect(drawings()).toBeGreaterThan(before))
  })

  it('FAB 블록 누름 — 도면이 다시 서기 전 옛 epoch 의 누름은 열지 않고, 지금 epoch 누름만 그 층을 연다', async () => {
    const { calls, floors } = setup()
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    const fab = calls.at(-1)
    await act(async () => {
      fab?.setTriggerValue('navigate', { epoch: 'fab|old', target: 'C1 2F' })
      await Promise.resolve()
    })
    expect(floors).not.toContain('C1-2F')
    expect(requested.some((line) => line.includes('/space/floors/C1-2F/'))).toBe(false)
    await act(async () => {
      fab?.setTriggerValue('navigate', { epoch: 'fab|1', target: 'C1 2F' })
      await Promise.resolve()
    })
    await waitFor(() => expect(floors.at(-1)).toBe('C1-2F'))
  })

  it('필요 단축 일정 「도면에서 보기」 도착 — 색 기준 · 목표 · 칩 · 층을 한 번 적고 주소 인자를 걷는다', async () => {
    const { taken } = setup(null, { nonce: 1, floor: 'C1-2F', process: 'Pre B/D', target: 1.2 })
    await waitFor(() =>
      expect(requested.some((line) => line.includes('/space/floors/C1-2F/view') && line.includes('level=120') && line.includes('chip=Pre+B%2FD'))).toBe(true),
    )
    expect(taken).toEqual(['C1-2F'])
  })

  it('층 목록 행을 누르면 그 층을 열고 주소 낱말을 고친다 · 비활성 층 펼침에서도 연다', async () => {
    const { view, floors } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-table')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-table').querySelector('tr[data-floor=C1-2F]') as Element)
    await waitFor(() => expect(floors.at(-1)).toBe('C1-2F'))
    await waitFor(() => expect(requested.some((line) => line.includes('/space/floors/C1-2F/view'))).toBe(true))
  })

  // FAB 도면 도구 줄 「설비 찾기」 칸은 섬(editor.js)의 것이다 — 시험은 섬이 보내는 `find`({epoch, name, discard})를 대역으로 쏜다.
  async function find(calls: ComponentArgs[], value: Record<string, unknown>) {
    await act(async () => {
      calls.at(-1)?.setTriggerValue('find', value)
      await Promise.resolve()
    })
  }
  // 「FAB 전체」 로 돌아가 FAB 섬이 다시 설 때까지 — 층에서 돌아오면 섬이 새로 서므로(앞 섬의 다리는 닫힘) 새 부름을 기다린다.
  async function backToFab(view: ReturnType<typeof setup>['view'], calls: ComponentArgs[]) {
    const before = calls.length
    fireEvent.click(view.getByTestId('capa-space-fab'))
    await waitFor(() => expect(calls.length).toBeGreaterThan(before))
    await waitFor(() => expect(calls.at(-1)?.data['epoch']).toBe('fab|1'))
  }

  it('설비 찾기 — 사이드바 상자에는 칸이 없고, FAB 도면 섬이 보낸 find 로 그 층을 맞춤(focus)과 함께 열며 도면 밖 호기면 알림 한 마디를 낸다', async () => {
    const { view, calls, floors, notices } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-table')).toBeTruthy())
    await waitFor(() => expect(calls.at(-1)?.data['epoch']).toBe('fab|1'))
    expect(view.queryByTestId('capa-space-search')).toBeNull()
    expect(view.queryByText('설비 찾기')).toBeNull()
    await find(calls, { epoch: 'fab|1', name: 'DEMO-AVI-001', discard: false })
    await waitFor(() => expect(floors.at(-1)).toBe('C4-2F'))
    expect(notices.at(-1)?.text).toContain('미배치(좌표 없음)')
    await backToFab(view, calls)
    await find(calls, { epoch: 'fab|1', name: 'DEMO-LGR-002', discard: false })
    await waitFor(() => expect(requested.some((line) => line.includes('focus=DEMO-LGR-002'))).toBe(true))
    // 비활성 층도 연다(블록 누름 navigate 와 다름 — 지금 `_find_unit` 이 배너와 함께 연다).
    await backToFab(view, calls)
    await find(calls, { epoch: 'fab|1', name: 'DEMO-OFF-001', discard: false })
    await waitFor(() => expect(floors.at(-1)).toBe('C5-6F'))
  })

  it('설비 찾기 — 그린 epoch 와 다른 값(옛 칸) · 후보 밖 이름 · 빈 이름은 층을 열지 않는다(지금 `_dispatch_find` · `_find_unit`)', async () => {
    const { view, calls, floors, notices } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-table')).toBeTruthy())
    await waitFor(() => expect(calls.at(-1)?.data['epoch']).toBe('fab|1'))
    await find(calls, { epoch: 'fab|old', name: 'DEMO-LGR-002', discard: false })
    await find(calls, { epoch: 'fab|1', name: 'NOT-A-UNIT', discard: false })
    await find(calls, { epoch: 'fab|1', name: '', discard: false })
    await find(calls, { epoch: 'fab|1' })
    await new Promise((resolve) => setTimeout(resolve, 30))
    expect(floors.filter((floor) => floor !== null)).toEqual([])
    expect(notices.some((notice) => notice.code === 'SP-SEARCH')).toBe(false)
    expect(requested.some((line) => line.includes('/space/floors/'))).toBe(false)
  })

  // 층 사용 초안이 있는 동안 FAB 도면에서 층을 여는 두 길 — 섬은 묻지 않고(브라우저 확인 글을 받지 않음) 화면의 앱 안 확인창이 묻는다.
  it.each([
    ['블록 누름', 'navigate', { epoch: 'fab|1', target: 'C1 2F', discard: false }],
    ['설비 찾기', 'find', { epoch: 'fab|1', name: 'DEMO-LGR-002', discard: false }],
  ] as const)('%s — 층 사용 초안이 있으면 앱 안 확인창이 한 번 묻는다: 취소 · Esc 면 열지 않고 초안을 두고, 확인하면 초안을 버리고 그 층을 연다', async (_name, event, value) => {
    const native = vi.fn<() => boolean>(() => true)
    vi.stubGlobal('confirm', native)
    const { view, calls, floors, notices } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-edit')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space-floor-editor')).toBeTruthy())
    const row = view.getByTestId('capa-space-floor-editor').querySelector('tr[data-floor=C1-2F] input[type=checkbox]') as HTMLInputElement
    fireEvent.click(row)
    await waitFor(() => expect(view.getByText('바뀐 층 1개')).toBeTruthy())
    const ask = () => document.querySelector<HTMLDialogElement>('dialog[data-key=space_floor_open]') as HTMLDialogElement
    const send = async () => {
      await act(async () => {
        calls.at(-1)?.setTriggerValue(event, value)
        await Promise.resolve()
      })
      expect(ask().open).toBe(true)
      expect(ask().querySelector('h2')?.textContent).toBe('C1 2F 열기')
      expect(ask().querySelector('.kit-dialog-body')?.textContent).toBe(EDITOR.openLost)
    }
    for (const leave of [
      () => fireEvent.click(ask().querySelector('[data-key=space_floor_open_cancel]') as HTMLElement),
      () => fireEvent(ask(), new Event('cancel', { cancelable: true })),
    ]) {
      await send()
      leave()
      expect(ask().open).toBe(false)
      // 열지 않고 초안을 둔다 — 맞춤 대상도 남기지 않는다.
      expect(floors.filter((floor) => floor !== null)).toEqual([])
      expect(requested.some((line) => line.includes('focus='))).toBe(false)
      expect(view.getByText('바뀐 층 1개')).toBeTruthy()
    }
    await send()
    expect(ask().querySelector('[data-key=space_floor_open_confirm]')?.textContent).toBe('변경을 버리고 열기')
    fireEvent.click(ask().querySelector('[data-key=space_floor_open_confirm]') as HTMLElement)
    await waitFor(() => expect(floors.at(-1)).toBe('C1-2F'))
    expect(screenValues.getState().values['space_status::floorState.draft']).toBeNull()
    expect(ask().open).toBe(false)
    expect(notices.filter((told) => told.code === 'FL-03')).toEqual([])
    expect(requested.some((line) => line.includes('openConfirm'))).toBe(false)
    expect(native).not.toHaveBeenCalled()
  })

  it('「설비 찾기」 물음을 걷으면(취소 · Esc) 초점이 찾기 칸으로 돌아간다 — 섬이 고른 뒤 칸을 놓아 돌아갈 연 자리가 없다. 도면 블록 물음 · 확인은 찾기 칸에 두지 않는다', async () => {
    const { view, calls, floors } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-edit')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space-floor-editor')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-editor').querySelector('tr[data-floor=C1-2F] input[type=checkbox]') as HTMLInputElement)
    await waitFor(() => expect(view.getByText('바뀐 층 1개')).toBeTruthy())
    const root = calls.at(-1)?.parentElement as ShadowRoot
    const input = document.createElement('input')
    input.className = 'sle-find-input'
    root.append(input)
    const focused = vi.spyOn(input, 'focus')
    // 섬이 받는 말 — 열지 않고 걷으면 섬이 적어 둔 「… 여는 중…」 을 걷으라고 한 번 알린다(act 'stay').
    const told: string[] = []
    root.addEventListener('capa-island-command', (sent) => told.push((sent as CustomEvent<{ act: string }>).detail.act))
    const ask = () => document.querySelector<HTMLDialogElement>('dialog[data-key=space_floor_open]') as HTMLDialogElement
    const send = async (event: string, value: Record<string, unknown>) => {
      // 섬은 보내기 전에 찾기 칸을 놓는다(editor.js pickFind).
      input.blur()
      ;(document.activeElement as HTMLElement | null)?.blur()
      await act(async () => {
        calls.at(-1)?.setTriggerValue(event, value)
        await Promise.resolve()
      })
      expect(ask().open).toBe(true)
    }
    const found = { epoch: 'fab|1', name: 'DEMO-LGR-002', discard: false }
    for (const [times, leave] of [
      () => fireEvent.click(ask().querySelector('[data-key=space_floor_open_cancel]') as HTMLElement),
      () => fireEvent(ask(), new Event('cancel', { cancelable: true })),
    ].entries()) {
      await send('find', found)
      expect(told).toHaveLength(times)
      leave()
      expect([ask().open, focused.mock.calls.length]).toEqual([false, times + 1])
      expect(told).toEqual(Array.from({ length: times + 1 }, () => 'stay'))
    }
    await send('navigate', { epoch: 'fab|1', target: 'C1 2F', discard: false })
    fireEvent.click(ask().querySelector('[data-key=space_floor_open_cancel]') as HTMLElement)
    expect([ask().open, focused.mock.calls.length]).toEqual([false, 2])
    expect(told).toEqual(['stay', 'stay', 'stay'])
    await send('find', found)
    fireEvent.click(ask().querySelector('[data-key=space_floor_open_confirm]') as HTMLElement)
    await waitFor(() => expect(floors.at(-1)).toBe('C1-2F'))
    expect(focused).toHaveBeenCalledTimes(2)
    // 확인하면 그 층이 열리는 중이다 — 글을 걷으라고 하지 않는다.
    expect(told).toEqual(['stay', 'stay', 'stay'])
  })

  it('층 목록 알림 칸 — 층 사용 저장 충돌 경고는 곁에 남기고 알림창(FL-03)에도 한 번, 「바뀐 층이 없습니다.」 안내는 알림창(FL-02)으로만 낸다', async () => {
    const conflict = '다른 사용자가 먼저 저장했습니다. 편집표를 최신 저장본으로 다시 세웠습니다 — 다시 고친 뒤 저장하세요.'
    floorAnswers = [
      { saved: false, kind: 'warning', message: conflict },
      { saved: false, kind: 'info', message: '바뀐 층이 없습니다.' },
    ]
    const { view, notices } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-edit')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space-floor-editor')).toBeTruthy())
    const box = view.getByTestId('capa-space-floor-editor').querySelector('tr[data-floor=C1-2F] input[type=checkbox]') as HTMLInputElement
    fireEvent.click(box)
    await waitFor(() => expect(view.getByText('바뀐 층 1개')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-save'))
    await waitFor(() => expect(view.getByTestId('capa-space-floor-notice').textContent).toContain(conflict))
    expect(notices.filter((notice) => notice.code === 'FL-03').map((notice) => [notice.kind, notice.text])).toEqual([['warning', conflict]])
    fireEvent.click(view.getByTestId('capa-space-floor-save'))
    await waitFor(() => expect(notices.some((notice) => notice.code === 'FL-02')).toBe(true))
    expect(notices.filter((notice) => notice.code === 'FL-02').map((notice) => [notice.kind, notice.text])).toEqual([['info', '바뀐 층이 없습니다.']])
    expect(view.queryByTestId('capa-space-floor-notice')).toBeNull()
    expect(notices.filter((notice) => notice.code === 'FL-03')).toHaveLength(1)
  })

  it('층 목록 알림 칸 — 층 사용 저장 요청이 답을 받지 못하면 브라우저 원문 대신 저장 여부를 모른다는 글을 곁에 남기고 알림창(FL-04)에도 한 번만 낸다', async () => {
    floorAnswers = [new TypeError('Failed to fetch')]
    // 앱은 fetch 를 감싸 둔다(main.tsx installWriteWatch) — 글은 그 한 곳이 바꾼다(api/lostAnswer).
    vi.stubGlobal('fetch', watchFetch(window.fetch))
    const lost = SESSION.texts.lostWrite
    const { view, notices } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-edit')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space-floor-editor')).toBeTruthy())
    const box = view.getByTestId('capa-space-floor-editor').querySelector('tr[data-floor=C1-2F] input[type=checkbox]') as HTMLInputElement
    fireEvent.click(box)
    await waitFor(() => expect(view.getByText('바뀐 층 1개')).toBeTruthy())
    const before = notices.length
    fireEvent.click(view.getByTestId('capa-space-floor-save'))
    await waitFor(() => expect(view.getByTestId('capa-space-floor-notice').textContent).toContain(lost))
    expect(notices.slice(before).map((notice) => [notice.code, notice.kind, notice.text])).toEqual([['FL-04', 'error', lost]])
    expect(view.getByText('바뀐 층 1개')).toBeTruthy()
  })

  it('색 기준 「필요 단축」 에서 설비 찾기 — 맞춘 호기를 그 층 칸의 누른 호기(이번 누름)로도 쥔다(지금 _pick_unit)', async () => {
    screenValues.getState().set('space_status::basis', SHORT)
    const { view, calls, floors } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-table')).toBeTruthy())
    await waitFor(() => expect(calls.at(-1)?.data['epoch']).toBe('fab|1'))
    await find(calls, { epoch: 'fab|1', name: 'DEMO-LGR-002', discard: false })
    await waitFor(() => expect(floors.at(-1)).toBe('C1-2F'))
    await waitFor(() =>
      expect(requested.some((line) => line.includes('/space/floors/C1-2F/view') && line.includes('picked=DEMO-LGR-002') && line.includes('pickedNow=1'))).toBe(true),
    )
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
    await waitFor(() => expect(notices.some((notice) => notice.code === 'FL-01')).toBe(true))
    expect(bodies['/api/v1/space/draft/save']).toEqual({ note: '', savedBy: '' })
    // 든 쌍의 시나리오에 새 일정 리비전을 쓴 저장 — 그 리비전으로 옮긴다(제 저장으로 쌍이 낡지 않게).
    await waitFor(() => expect(appStore.getState().equipment).toEqual({ scenario: 'S1', revision: 'R5' }))
  })

  it('「배치 편집」 켜기 — 보기 · 저장할 변경 없음은 도면 첫 줄 칸(lead), 켜면 저장 줄 왼쪽 끝(사이드바 상자에는 없다)', async () => {
    const { view, calls } = setup('C1-2F')
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    const toggle = () => view.getByTestId('capa-space-edit')
    expect(toggle().closest('[slot="lead"]')?.parentElement?.classList.contains('capa-space-island-host')).toBe(true)
    expect(view.queryByTestId('capa-space-unsaved')).toBeNull()
    expect(view.getByTestId('capa-space-screen').querySelector('.capa-space-controls [data-testid="capa-space-edit"]')).toBeNull()
    fireEvent.click(toggle())
    await waitFor(() => expect(view.getByTestId('capa-space-unsaved')).toBeTruthy())
    const row = view.getByTestId('capa-space-unsaved').querySelector('.capa-space-saverow')
    expect(row?.firstElementChild?.contains(toggle())).toBe(true)
    expect(view.getByTestId('capa-space-screen').querySelector('[slot="lead"]')).toBeNull()
    fireEvent.click(toggle())
    await waitFor(() => expect(view.queryByTestId('capa-space-unsaved')).toBeNull())
    expect(toggle().closest('[slot="lead"]')).toBeTruthy()
  })

  it('저장 줄 「적용」 · 「편집 취소」 는 섬 그림자 뿌리에 누름을 보내고, 섬이 알린 그린 epoch 의 적용 전 상태만 쓴다', async () => {
    const { view, calls } = setup('C1-2F')
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_editor_C1-2F'))
    const editor = calls.at(-1)
    const sent: unknown[] = []
    editor?.parentElement.addEventListener('capa-island-command', (event) => sent.push((event as CustomEvent).detail))
    const apply = () => view.getByTestId('capa-space-apply') as HTMLButtonElement
    expect(apply().disabled).toBe(true)
    // 옛 epoch 의 알림은 버린다.
    act(() => editor?.setStateValue('edits', { epoch: 'editor|C1-2F|0', changed: 2, applyLock: '', resetLock: '', cell: false }))
    expect(apply().disabled).toBe(true)
    act(() => editor?.setStateValue('edits', { epoch: 'editor|C1-2F|1', changed: 2, applyLock: '', resetLock: '', cell: false }))
    await waitFor(() => expect(apply().disabled).toBe(false))
    expect(apply().classList.contains('st-button-primary')).toBe(true)
    fireEvent.click(apply())
    fireEvent.click(view.getByTestId('capa-space-discard'))
    fireEvent.click(view.getByTestId('capa-space-cancel'))
    expect(sent).toEqual([{ act: 'apply' }, { act: 'reset' }])
  })

  it('「호기 정보」 창 칸 「확인만」 은 서버 판정을 같은 epoch 편집기 data(sheetVerdict)로 다시 부르고, 새로 막힌 칸 EQ-25 만 Alarm 에 선다', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const sheetRows = () => alertsStore.getState().rows.filter((row) => row.code === 'EQ-25')
    const { view, calls } = setup('C1-2F')
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_editor_C1-2F'))
    const editor = calls.at(-1)
    const before = calls.length
    // 다시 서기 전에 보낸 옛 epoch 요청은 보내지 않는다.
    await act(async () => {
      editor?.setTriggerValue('sheetCheck', { epoch: 'editor|C1-2F|0', seq: 1, base: 0, mount: 'm1', cells: [] })
      await Promise.resolve()
    })
    expect(requested.some((line) => line.includes('/sheet-check'))).toBe(false)
    const cells = [{ id: 'U-1', col: '반입일정', text: '2026-08-01' }]
    await act(async () => {
      editor?.setTriggerValue('sheetCheck', { epoch: 'editor|C1-2F|1', seq: 1, base: 0, mount: 'm1', cells })
      await Promise.resolve()
    })
    await waitFor(() => expect(calls.length).toBeGreaterThan(before))
    const rerun = calls.at(-1)
    expect(rerun?.key).toBe('space_layout_editor_C1-2F')
    expect(rerun?.data['epoch']).toBe('editor|C1-2F|1')
    expect(rerun?.data['sheetVerdict']).toEqual({ epoch: 'editor|C1-2F|1', mount: 'm1', seq: 1, blocked: [BLOCKED_CELL], follow: [] })
    expect(requested.some((line) => line.startsWith('POST /api/v1/space/floors/C1-2F/sheet-check'))).toBe(true)
    expect(bodies['/api/v1/space/floors/C1-2F/sheet-check']).toEqual({ epoch: 'editor|C1-2F|1', seq: 1, base: 0, mount: 'm1', cells })
    await waitFor(() => expect(sheetRows()).toHaveLength(1))
    expect(sheetRows()[0]).toMatchObject({ short: SHEET_ALERT.short, cause: '「호기 정보」 칸 확정', page: 'Space 현황' })
    // 둘째 확인(같은 칸 — 서버가 알림을 싣지 않음)은 판정만 바꾼다.
    await act(async () => {
      editor?.setTriggerValue('sheetCheck', { epoch: 'editor|C1-2F|1', seq: 2, base: 0, mount: 'm1', cells })
      await Promise.resolve()
    })
    await waitFor(() => expect((calls.at(-1)?.data['sheetVerdict'] as { seq: number } | undefined)?.seq).toBe(2))
    expect(sheetRows()).toHaveLength(1)
  })

  it('「호기 정보」 창 칸이 막혀 거부된 적용은 적용 거부 글(FL-04) 없이 막힌 칸 판정(sheetRefused)을 같은 epoch 편집기에 싣고 EQ-25 를 알린다', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    applyRefused = true
    const { view, calls, notices } = setup('C1-2F')
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_editor_C1-2F'))
    const editor = calls.at(-1)
    const before = calls.length
    await act(async () => {
      editor?.setTriggerValue('apply', { epoch: 'editor|C1-2F|1', changes: [], cells: [{ id: 'U-1', col: '반입일정', text: '2026-08-01' }] })
      await Promise.resolve()
    })
    await waitFor(() => expect(calls.length).toBeGreaterThan(before))
    expect(calls.at(-1)?.data['sheetRefused']).toEqual({ epoch: 'editor|C1-2F|1', nonce: 'n-1', blocked: [BLOCKED_CELL], follow: [] })
    expect(calls.at(-1)?.data['epoch']).toBe('editor|C1-2F|1')
    await waitFor(() => expect(alertsStore.getState().rows.filter((row) => row.code === 'EQ-25')).toHaveLength(1))
    expect(alertsStore.getState().rows.find((row) => row.code === 'EQ-25')).toMatchObject({ cause: '「적용」 누름' })
    expect(notices.some((notice) => notice.code === 'FL-04' || notice.code === 'FL-01')).toBe(false)
    expect(view.queryByTestId('capa-space-unsaved-title')).toBeNull()
  })

  it('칸 확인 답을 받기 전에 누른 「적용」 은 그 확인 답 뒤에 보낸다 — 확인 알림은 붙들고, 막힌 칸 거부가 「「적용」 누름」 한 줄로 알린다(지금 화면 회차 합침)', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    holdChecks = true
    applyRefused = true
    const { view, calls } = setup('C1-2F')
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_editor_C1-2F'))
    const editor = calls.at(-1)
    const cells = [{ id: 'U-1', col: '반입일정', text: '2026-08-01' }]
    await act(async () => {
      editor?.setTriggerValue('sheetCheck', { epoch: 'editor|C1-2F|1', seq: 1, base: 0, mount: 'm1', cells })
      editor?.setTriggerValue('apply', { epoch: 'editor|C1-2F|1', changes: [], cells })
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    const posts = () => requested.filter((line) => line.startsWith('POST')).map((line) => line.split('?')[0])
    expect(posts()).toEqual(['POST /api/v1/space/floors/C1-2F/sheet-check'])
    await act(async () => {
      for (const release of heldChecks.splice(0)) release()
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    await waitFor(() => expect(posts()).toEqual(['POST /api/v1/space/floors/C1-2F/sheet-check', 'POST /api/v1/space/floors/C1-2F/apply']))
    await waitFor(() => expect(calls.at(-1)?.data['sheetRefused']).toBeTruthy())
    expect(calls.at(-1)?.data['sheetVerdict']).toMatchObject({ seq: 1 })
    // 적용 길이 붙든 확인(마운트 · seq)을 싣는다 — 서버가 그 확인이 처음 알린 칸을 거부 알림으로 낸다.
    expect(requested.find((line) => line.startsWith('POST /api/v1/space/floors/C1-2F/apply'))).toContain('heldSeq=1&heldMount=m1')
    await waitFor(() => expect(alertsStore.getState().rows.filter((row) => row.code === 'EQ-25')).toHaveLength(1))
    expect(alertsStore.getState().rows.find((row) => row.code === 'EQ-25')).toMatchObject({ cause: '「적용」 누름', n: 1 })
  })

  it('확인 답을 기다린 「적용」 이 막힌 칸 거부가 아니면 붙든 확인 알림을 그대로 낸다(지금 화면은 다시 보낸 확인이 알림)', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    holdChecks = true
    const { view, calls, notices } = setup('C1-2F')
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_editor_C1-2F'))
    const editor = calls.at(-1)
    const cells = [{ id: 'U-1', col: '반입일정', text: '2026-08-01' }]
    await act(async () => {
      editor?.setTriggerValue('sheetCheck', { epoch: 'editor|C1-2F|1', seq: 1, base: 0, mount: 'm1', cells })
      editor?.setTriggerValue('apply', { epoch: 'editor|C1-2F|1', changes: [], cells })
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    await act(async () => {
      for (const release of heldChecks.splice(0)) release()
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    await waitFor(() => expect(notices.some((notice) => notice.code === 'FL-01')).toBe(true))
    await waitFor(() => expect(alertsStore.getState().rows.filter((row) => row.code === 'EQ-25')).toHaveLength(1))
    expect(alertsStore.getState().rows.find((row) => row.code === 'EQ-25')).toMatchObject({ cause: '「호기 정보」 칸 확정', n: 1 })
  })

  // 2026-12-13 보드 D6-BULK ② 나 — 막힌 값을 친 칸을 저장 줄로 버리면 그 칸의 막음 알림(EQ-25)을 풀린 것으로 걷는다.
  const openCellAlarm = async (view: ReturnType<typeof setup>['view'], calls: ComponentArgs[]) => {
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_editor_C1-2F'))
    const editor = calls.at(-1)
    const epoch = String(editor?.data['epoch'])
    act(() => editor?.setStateValue('edits', { epoch, changed: 1, applyLock: '', resetLock: '', cell: false }))
    const cells = [{ id: 'U-1', col: '반입일정', text: '2026-08-01' }]
    await act(async () => {
      editor?.setTriggerValue('sheetCheck', { epoch, seq: 1, base: 0, mount: 'm1', cells })
      await Promise.resolve()
    })
    return editor
  }
  const cellRow = () => alertsStore.getState().rows.find((row) => row.code === 'EQ-25')

  it('「호기 정보」 칸 막음 알림(EQ-25)은 「버리기 ▾ → 편집 취소」 로 그 값을 버리면 풀린 것으로 걷힌다 — 알림창 칸 걷힘 · Alarm 줄 해소 · 읽음', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const { view, calls } = setup('C1-2F')
    const editor = await openCellAlarm(view, calls)
    const sent: unknown[] = []
    editor?.parentElement.addEventListener('capa-island-command', (event) => sent.push((event as CustomEvent).detail))
    await waitFor(() => expect(cellRow()).toMatchObject({ resolvedAt: null, read: false }))
    expect(alertsStore.getState().toasts).toContain(cellRow()?.id)
    fireEvent.click(view.getByTestId('capa-space-discard'))
    fireEvent.click(view.getByTestId('capa-space-cancel'))
    expect(sent).toEqual([{ act: 'reset' }])
    expect(cellRow()).toMatchObject({ resolvedWhy: 'gone', read: true })
    expect(cellRow()?.resolvedAt).not.toBeNull()
    expect(alertsStore.getState().toasts).not.toContain(cellRow()?.id)
  })

  it('「버리기 ▾」 누름이 확정한 칸의 확인 답이 「편집 취소」 뒤에 닿아도 그 알림은 닿자마자 걷힌다(알림창 칸 없음)', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    holdChecks = true
    const { view, calls } = setup('C1-2F')
    await openCellAlarm(view, calls)
    await waitFor(() => expect(heldChecks).toHaveLength(1))
    fireEvent.click(view.getByTestId('capa-space-discard'))
    fireEvent.click(view.getByTestId('capa-space-cancel'))
    expect(cellRow()).toBeUndefined()
    await act(async () => {
      for (const release of heldChecks.splice(0)) release()
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    await waitFor(() => expect(cellRow()).toBeTruthy())
    expect(cellRow()).toMatchObject({ resolvedWhy: 'gone', read: true })
    expect(alertsStore.getState().toasts).not.toContain(cellRow()?.id)
  })

  it('「버리기 ▾ → 모두 버리기」 도 적용 전 칸 값을 함께 버려 그 칸의 막음 알림을 풀린 것으로 걷는다', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    pending = true
    const { view, calls } = setup('C1-2F')
    await openCellAlarm(view, calls)
    await waitFor(() => expect(cellRow()).toMatchObject({ resolvedAt: null }))
    fireEvent.click(view.getByTestId('capa-space-discard'))
    fireEvent.click(view.getByTestId('capa-space-discard-all'))
    await waitFor(() => expect(requested.some((line) => line.startsWith('POST /api/v1/space/draft/discard'))).toBe(true))
    await waitFor(() => expect(cellRow()).toMatchObject({ resolvedWhy: 'gone', read: true }))
    expect(alertsStore.getState().toasts).not.toContain(cellRow()?.id)
  })

  it('버리지 않은 칸의 막음 알림은 그대로다 — 받아들여진 적용 뒤 「편집 취소」 는 앞 알림을 걷지 않는다', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const { view, calls } = setup('C1-2F')
    const editor = await openCellAlarm(view, calls)
    await waitFor(() => expect(cellRow()).toMatchObject({ resolvedAt: null }))
    await act(async () => {
      editor?.setTriggerValue('apply', { epoch: 'editor|C1-2F|1', changes: [], cells: [] })
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    await waitFor(() => expect(requested.some((line) => line.startsWith('POST /api/v1/space/floors/C1-2F/apply'))).toBe(true))
    await waitFor(() => expect(calls.at(-1)?.data['epoch']).toBe('editor|C1-2F|2'))
    const live = calls.at(-1)
    act(() => live?.setStateValue('edits', { epoch: String(live?.data['epoch']), changed: 1, applyLock: '', resetLock: '', cell: false }))
    fireEvent.click(view.getByTestId('capa-space-discard'))
    fireEvent.click(view.getByTestId('capa-space-cancel'))
    expect(cellRow()).toMatchObject({ resolvedAt: null })
  })

  // 편집기를 떠나면(다른 층 · 「배치 편집」 끔) 그 편집기에서 적용하지 않은 칸 값은 버려진다 — 그 칸의 막음 알림도 풀린 것으로 걷는다
  // (2026-12-14 보드 MB-ALERT 나). 열쇠는 지금 그린 편집기의 것만 쥔다 — 새 층의 「편집 취소」 는 앞 층 알림을 다시 건드리지 않는다.
  const moveToFirstFloor = async (calls: ComponentArgs[], from: ComponentArgs | undefined) => {
    act(() => from?.setTriggerValue('navigate', { epoch: String(from?.data['epoch']), target: 'C1 1F' }))
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_editor_C1-1F'))
    const next = calls.at(-1)
    act(() => next?.setStateValue('edits', { epoch: String(next?.data['epoch']), changed: 1, applyLock: '', resetLock: '', cell: false }))
  }
  const editOff = async (view: ReturnType<typeof setup>['view'], calls: ComponentArgs[]) => {
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_viewer_C1-2F'))
  }
  const settled = () => {
    expect(cellRow()).toMatchObject({ resolvedWhy: 'gone', read: true })
    expect(cellRow()?.resolvedAt).not.toBeNull()
    expect(alertsStore.getState().toasts).not.toContain(cellRow()?.id)
  }

  it('다른 층으로 옮기면 앞 층 칸에 친 막힌 값이 버려져 그 막음 알림(EQ-25)이 풀린 것으로 걷힌다 — 새 층의 「편집 취소」 를 누르기 전에', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const { view, calls } = setup('C1-2F')
    const editor = await openCellAlarm(view, calls)
    await waitFor(() => expect(cellRow()).toMatchObject({ resolvedAt: null, read: false }))
    await moveToFirstFloor(calls, editor)
    settled()
    fireEvent.click(view.getByTestId('capa-space-discard'))
    fireEvent.click(view.getByTestId('capa-space-cancel'))
    expect(alertsStore.getState().rows.filter((row) => row.code === 'EQ-25')).toHaveLength(1)
    settled()
  })

  it('층을 옮긴 뒤 닿은 앞 층 칸의 확인 답 알림은 닿자마자 걷힌다(알림창 칸 없음)', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    holdChecks = true
    const { view, calls } = setup('C1-2F')
    const editor = await openCellAlarm(view, calls)
    await waitFor(() => expect(heldChecks).toHaveLength(1))
    await moveToFirstFloor(calls, editor)
    expect(cellRow()).toBeUndefined()
    await act(async () => {
      for (const release of heldChecks.splice(0)) release()
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    await waitFor(() => expect(cellRow()).toBeTruthy())
    settled()
  })

  it('「배치 편집」 을 끄면 그 칸에 친 막힌 값이 버려져 막음 알림(EQ-25)이 풀린 것으로 걷힌다', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const { view, calls } = setup('C1-2F')
    await openCellAlarm(view, calls)
    await waitFor(() => expect(cellRow()).toMatchObject({ resolvedAt: null, read: false }))
    expect(alertsStore.getState().toasts).toContain(cellRow()?.id)
    await editOff(view, calls)
    settled()
  })

  it('「배치 편집」 을 끈 뒤 닿은 확인 답(끄기 누름이 확정한 칸)의 알림도 닿자마자 걷힌다', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    holdChecks = true
    const { view, calls } = setup('C1-2F')
    await openCellAlarm(view, calls)
    await waitFor(() => expect(heldChecks).toHaveLength(1))
    await editOff(view, calls)
    expect(cellRow()).toBeUndefined()
    await act(async () => {
      for (const release of heldChecks.splice(0)) release()
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    await waitFor(() => expect(cellRow()).toBeTruthy())
    settled()
  })

  it('「FAB 전체」 로 옮겨도 앞 층 칸에 친 막힌 값이 버려져 그 막음 알림(EQ-25)이 풀린 것으로 걷힌다', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const { view, calls } = setup('C1-2F')
    await openCellAlarm(view, calls)
    await waitFor(() => expect(cellRow()).toMatchObject({ resolvedAt: null, read: false }))
    fireEvent.click(view.getByTestId('capa-space-fab'))
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_fab_viewer'))
    settled()
  })

  it('배치 편집을 켠 채 그 사이 잠겨(편집기 답 editLocked) 편집이 꺼져도 그 칸의 막음 알림(EQ-25)이 풀린 것으로 걷힌다', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const { view, calls } = setup('C1-2F')
    await openCellAlarm(view, calls)
    await waitFor(() => expect(cellRow()).toMatchObject({ resolvedAt: null, read: false }))
    // 남이 그 시나리오에 다른 배치를 저장했다 — 다음 누름이 표지를 묻고 다시 받은 편집기 답이 잠김 까닭을 싣는다.
    editorLocked = true
    liveStamp = 'S-2'
    fireEvent.pointerDown(view.getByTestId('capa-space-screen'))
    await waitFor(() => expect((view.getByTestId('capa-space-edit') as HTMLInputElement).checked).toBe(false))
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_viewer_C1-2F'))
    settled()
  })

  const leaveAfterApply = async (leave: 'move' | 'off') => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const { view, calls } = setup('C1-2F')
    const editor = await openCellAlarm(view, calls)
    await waitFor(() => expect(cellRow()).toMatchObject({ resolvedAt: null }))
    await act(async () => {
      editor?.setTriggerValue('apply', { epoch: 'editor|C1-2F|1', changes: [], cells: [] })
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    await waitFor(() => expect(requested.some((line) => line.startsWith('POST /api/v1/space/floors/C1-2F/apply'))).toBe(true))
    await waitFor(() => expect(calls.at(-1)?.data['epoch']).toBe('editor|C1-2F|2'))
    if (leave === 'move') await moveToFirstFloor(calls, calls.at(-1))
    else await editOff(view, calls)
    return cellRow()
  }

  it('받아들여진 적용 뒤에는 층을 옮겨도 앞 알림을 걷지 않는다 — 버린 값의 알림만 걷는다', async () => {
    expect(await leaveAfterApply('move')).toMatchObject({ resolvedAt: null })
  })

  it('받아들여진 적용 뒤에는 「배치 편집」 을 꺼도 앞 알림을 걷지 않는다', async () => {
    expect(await leaveAfterApply('off')).toMatchObject({ resolvedAt: null })
  })

  it('배치 편집본이 미저장 ↔ 저장됨으로 바뀌면 머리 띠 변경 칩 · 탭 점(껍데기 변경 목록)도 다시 묻는다 — 남의 저장이 편집을 버린 회차에도 걷힌다', async () => {
    const asked = vi.spyOn(QueryClient.prototype, 'invalidateQueries')
    const changesAsked = () => asked.mock.calls.filter(([filters]) => JSON.stringify(filters?.queryKey) === JSON.stringify(['shell-changes'])).length
    const { view, calls } = setup('C1-2F')
    await waitFor(() => expect(changesAsked()).toBe(1))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(calls.at(-1)?.key).toBe('space_layout_editor_C1-2F'))
    await act(async () => {
      calls.at(-1)?.setTriggerValue('apply', { epoch: 'editor|C1-2F|1', changes: [{ id: 'U-1', x: 5, y: 5, w: 4, h: 4 }] })
      await Promise.resolve()
    })
    await waitFor(() => expect(view.getByTestId('capa-space-unsaved-title')).toBeTruthy())
    expect(changesAsked()).toBe(2)
    asked.mockRestore()
  })

  it('적용 답이 실은 겹침 표지(EQ-17)는 화면 묶음 다시 받기를 기다리지 않고 Alarm 에 선다 — 바로 뒤 저장 답이 묶음 답을 앞질러도', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const overlapRows = () => alertsStore.getState().rows.filter((row) => row.code === 'EQ-17')
    const before = overlapRows().length
    viewOverlap = true
    applyNotes = [OVERLAP_ON]
    const { view, calls, notices } = setup('C1-2F')
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space-unsaved')).toBeTruthy())
    // 편집을 켠 묶음 답까지 받은 뒤(적용 앞 화면이 가라앉음) 적용 뒤 다시 받기를 붙든다 — 그 답은 저장 답보다 늦게 와 버려지는 장면.
    await waitFor(() => expect(requested.some((line) => line.includes('/views/space-status') && line.includes('editing=1'))).toBe(true))
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    holdViews = true
    const editor = calls.at(-1)
    await act(async () => {
      editor?.setTriggerValue('apply', { epoch: 'editor|C1-2F|1', changes: [] })
      await Promise.resolve()
    })
    await waitFor(() => expect(view.getByTestId('capa-space-unsaved-title').textContent).toContain('호기 배치 1건'))
    expect(heldViews.length).toBeGreaterThan(0)
    // 묶음 답 없이 이미 섰다 — 적용 글(FL-01) 뒤 · 저장 앞.
    expect(overlapRows()).toHaveLength(before + 1)
    expect(overlapRows().at(-1)).toMatchObject({ short: OVERLAP_ON.short, resolvedAt: null, page: 'Space 현황', href: 'space_status' })
    expect(notices.some((notice) => notice.code === 'FL-01')).toBe(true)
    fireEvent.click(view.getByTestId('capa-space-save'))
    await waitFor(() => expect(notices.some((notice) => notice.code === 'FL-01')).toBe(true))
    // 저장 뒤 다시 받은 묶음은 꺼진 표지 — 그 줄을 해소로 닫고 새 줄은 세우지 않는다.
    holdViews = false
    await act(async () => {
      for (const release of heldViews.splice(0)) release()
      await Promise.resolve()
    })
    await waitFor(() => expect(overlapRows().at(-1)?.resolvedAt).not.toBeNull())
    expect(overlapRows()).toHaveLength(before + 1)
  })

  it('적용 뒤 FAB 으로 옮기면 캐시의 옛 묶음 답(편집 앞 꺼진 겹침 표지)은 싣지 않는다 — EQ-17 줄은 하나로 남는다(반박 B6 · 지금 앱 회차마다 그 회차 표지)', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const overlapRows = () => alertsStore.getState().rows.filter((row) => row.code === 'EQ-17')
    viewOverlap = true
    applyNotes = [OVERLAP_ON]
    const { view, calls } = setup('C1-2F')
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    // 편집 앞 묶음 답(꺼진 표지 — 편집 없음)이 캐시에 남는다(편집을 켜지 않은 열쇠).
    await waitFor(() => expect(requested.some((line) => line.includes('/views/space-status') && !line.includes('editing=1'))).toBe(true))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(requested.some((line) => line.includes('/views/space-status') && line.includes('editing=1'))).toBe(true))
    const editor = calls.at(-1)
    await act(async () => {
      editor?.setTriggerValue('apply', { epoch: 'editor|C1-2F|1', changes: [] })
      await Promise.resolve()
    })
    await waitFor(() => expect(view.getByTestId('capa-space-unsaved-title').textContent).toContain('호기 배치 1건'))
    await waitFor(() => expect(overlapRows()).toHaveLength(1))
    // FAB 전체 — 배치 편집이 꺼진 열쇠로 돌아가 캐시의 옛 답이 먼저 서고, 새 답이 뒤따른다.
    fireEvent.click(view.getByTestId('capa-space-fab'))
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 60))
    })
    await waitFor(() => expect(requested.filter((line) => line.includes('/views/space-status') && !line.includes('editing=1')).length).toBeGreaterThan(1))
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 60))
    })
    expect(overlapRows()).toHaveLength(1)
    expect(overlapRows()[0]?.resolvedAt).toBeNull()
  })

  it('색 기준을 바꿨다 30초 안에 돌아오면(캐시 답 — 다시 받지 않음) 그 화면 답의 상태 표지를 다시 싣는다 — 쓰기 앞 답만 거른다(지금 앱 회차마다 그 화면 표지)', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const overlapRows = () => alertsStore.getState().rows.filter((row) => row.code === 'EQ-17')
    viewOverlap = true
    overlapNow = true
    shortAlerts = [OVERLAP_OFF]
    const { view } = setup()
    await waitFor(() => expect(overlapRows()).toHaveLength(1))
    fireEvent.click(view.getByLabelText(SHORT))
    await waitFor(() => expect(overlapRows()[0]?.resolvedAt).not.toBeNull())
    const plain = () => requested.filter((line) => line.includes('/views/space-status') && !line.includes('basis=')).length
    const before = plain()
    fireEvent.click(view.getByLabelText('공정구분'))
    await waitFor(() => expect(overlapRows()).toHaveLength(2))
    expect(overlapRows().at(-1)?.resolvedAt).toBeNull()
    // 캐시 답으로 섰다(30초 문턱 안 — 다시 묻지 않음).
    expect(plain()).toBe(before)
  })

  it('남의 저장으로 표지가 바뀐 뒤에는 그 앞에 받은 다른 열쇠의 캐시 답(옛 범위 표지)을 싣지 않는다 — 새 범위 줄을 닫고 또 세우지 않는다(반박 B6 · 두 앱 장면 b6-a)', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const overlapRows = () => alertsStore.getState().rows.filter((row) => row.code === 'EQ-17')
    viewOverlap = true
    overlapNow = true
    shortAlerts = [OVERLAP_ON]
    const { view } = setup()
    await waitFor(() => expect(overlapRows()).toHaveLength(1))
    // 필요 단축 열쇠의 답(옛 범위)을 캐시에 남기고 처음 색 기준으로 돌아온다.
    fireEvent.click(view.getByLabelText(SHORT))
    await waitFor(() => expect(requested.some((line) => line.includes('/views/space-status') && line.includes('basis='))).toBe(true))
    fireEvent.click(view.getByLabelText('공정구분'))
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 30))
    })
    expect(overlapRows()).toHaveLength(1)
    // 남이 공통을 저장 — 세션 표지 · 겹침 표지의 범위가 바뀐다. 화면 안 누름이 표지를 물어 Space 를 다시 받는다.
    const moved = { ...OVERLAP_ON, scope: 'eq:S1|R4', fp: 'fp-overlap-2' }
    overlapAlert = moved
    shortAlerts = [moved]
    liveStamp = 'S-2'
    drawnStamp = 'S-2'
    fireEvent.pointerDown(view.getByTestId('capa-space-screen'))
    await waitFor(() => expect(overlapRows()).toHaveLength(2))
    expect(overlapRows()[0]?.resolvedWhy).toBe('scope')
    // 필요 단축으로 옮김 — 캐시의 옛 범위 답이 먼저 서도 싣지 않고, 새로 받은 답은 같은 지문이라 줄은 그대로다.
    fireEvent.click(view.getByLabelText(SHORT))
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 60))
    })
    await waitFor(() => expect(requested.filter((line) => line.includes('/views/space-status') && line.includes('basis=')).length).toBeGreaterThan(1))
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 30))
    })
    expect(overlapRows()).toHaveLength(2)
    expect(overlapRows().at(-1)?.resolvedAt).toBeNull()
  })

  it('저장 답이 실은 꺼진 겹침 표지가 앞 줄을 닫아, 묶음 답보다 먼저 온 바로 뒤 적용의 같은 지문 표지도 새 줄로 선다', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const overlapRows = () => alertsStore.getState().rows.filter((row) => row.code === 'EQ-17')
    viewOverlap = true
    applyNotes = [OVERLAP_ON]
    saveNotes = [OVERLAP_OFF]
    const { view, calls, notices } = setup('C1-2F')
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space-unsaved')).toBeTruthy())
    await waitFor(() => expect(requested.some((line) => line.includes('/views/space-status') && line.includes('editing=1'))).toBe(true))
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    holdViews = true
    const applyOnce = async () => {
      const editor = calls.at(-1)
      await act(async () => {
        editor?.setTriggerValue('apply', { epoch: 'editor|C1-2F|1', changes: [] })
        await Promise.resolve()
      })
    }
    await applyOnce()
    await waitFor(() => expect(overlapRows()).toHaveLength(1))
    await waitFor(() => expect(view.getByTestId('capa-space-unsaved-title').textContent).toContain('호기 배치 1건'))
    fireEvent.click(view.getByTestId('capa-space-save'))
    await waitFor(() => expect(notices.some((notice) => notice.code === 'FL-01')).toBe(true))
    // 저장 뒤 묶음 답은 아직 붙들려 있다 — 저장 답의 꺼진 표지가 앞 줄을 닫았다.
    await waitFor(() => expect(overlapRows()[0]?.resolvedAt).not.toBeNull())
    await applyOnce()
    await waitFor(() => expect(overlapRows()).toHaveLength(2))
    expect(overlapRows()[1]?.resolvedAt).toBeNull()
    holdViews = false
    await act(async () => {
      for (const release of heldViews.splice(0)) release()
      await Promise.resolve()
    })
  })

  it('적용 답과 뒤 화면 묶음 답이 같은 겹침 표지(같은 지문)를 실으면 Alarm 줄은 하나다', async () => {
    alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
    const overlapRows = () => alertsStore.getState().rows.filter((row) => row.code === 'EQ-17')
    const before = overlapRows().length
    viewOverlap = true
    applyNotes = [OVERLAP_ON]
    const { view, calls } = setup('C1-2F')
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(view.getByTestId('capa-space-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space-unsaved')).toBeTruthy())
    await waitFor(() => expect(requested.some((line) => line.includes('/views/space-status') && line.includes('editing=1'))).toBe(true))
    await act(async () => {
      await new Promise((resolve) => setTimeout(resolve, 20))
    })
    const editor = calls.at(-1)
    const asked = requested.filter((line) => line.includes('/views/space-status')).length
    await act(async () => {
      editor?.setTriggerValue('apply', { epoch: 'editor|C1-2F|1', changes: [] })
      await Promise.resolve()
    })
    await waitFor(() => expect(requested.filter((line) => line.includes('/views/space-status')).length).toBeGreaterThan(asked))
    await waitFor(() => expect(view.getByTestId('capa-space-unsaved-title').textContent).toContain('호기 배치 1건'))
    expect(overlapRows()).toHaveLength(before + 1)
    expect(overlapRows().at(-1)?.resolvedAt).toBeNull()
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
    await waitFor(() => expect(notices.some((notice) => notice.code === 'FL-01' && notice.kind === 'success')).toBe(true))
    expect(bodies['/api/v1/space/floor-states']).toEqual({
      floors: { 'C1-2F': 'UNUSED', 'C5-6F': '창고 전환' },
      expectedVersion: 1,
      confirmed: null,
    })
  })

  it('호기가 남은 층 끄기 — 앱 안 확인창이 한 번 묻는다: 취소 · Esc 면 저장하지 않고 초안을 두고, 「끄고 저장」 은 본 층 · 호기 수를 실어 보내며, 거절되면 확인창을 걷고 까닭을 층 목록 알림 칸에 낸다', async () => {
    const risky = { saved: false, confirm: { floors: [['C1 2F', 3]], line: '끌 층 C1 2F — 호기 3대', overlays: ['DEMO 시나리오 배치 호기 1대'], help: '호기는 그대로 남습니다.' } }
    floorAnswers = [risky, risky, risky, new TypeError('Failed to fetch'), risky]
    const { view, notices } = setup()
    await waitFor(() => expect(view.getByTestId('capa-space-floor-edit')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-edit'))
    await waitFor(() => expect(view.getByTestId('capa-space-floor-editor')).toBeTruthy())
    fireEvent.click(view.getByTestId('capa-space-floor-editor').querySelector('tr[data-floor=C1-2F] input[type=checkbox]') as HTMLInputElement)
    await waitFor(() => expect(view.getByText('바뀐 층 1개')).toBeTruthy())
    const ask = () => view.getByTestId('capa-space-floor-confirm') as HTMLDialogElement
    const press = async () => {
      const save = view.getByTestId('capa-space-floor-save')
      save.focus()
      fireEvent.click(save)
      await waitFor(() => expect(ask().open).toBe(true))
    }
    await press()
    expect([ask().className, ask().querySelector('h2')?.textContent]).toEqual(['kit-dialog', '층 끄기'])
    expect([...ask().querySelectorAll('.kit-dialog-body p')].map((node) => node.textContent)).toEqual([risky.confirm.line, ...risky.confirm.overlays])
    fireEvent.click(ask().querySelector('[data-key=space_floor_off_cancel]') as HTMLElement)
    expect(ask().open).toBe(false)
    expect(document.activeElement).toBe(view.getByTestId('capa-space-floor-save'))
    await press()
    fireEvent(ask(), new Event('cancel', { cancelable: true }))
    expect(ask().open).toBe(false)
    expect(view.getByText('바뀐 층 1개')).toBeTruthy()
    expect((bodies['/api/v1/space/floor-states'] as { confirmed: unknown }).confirmed).toBeNull()
    // 보내지 못한 확인 — 까닭이 확인창 뒤에 묻히지 않는다.
    await press()
    fireEvent.click(view.getByTestId('capa-space-floor-confirm-save'))
    await waitFor(() => expect(view.getByTestId('capa-space-floor-notice')).toBeTruthy())
    expect(ask().open).toBe(false)
    await press()
    fireEvent.click(view.getByTestId('capa-space-floor-confirm-save'))
    await waitFor(() => expect(notices.some((notice) => notice.code === 'FL-01' && notice.kind === 'success')).toBe(true))
    expect((bodies['/api/v1/space/floor-states'] as { confirmed: unknown }).confirmed).toEqual([['C1 2F', 3]])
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

describe('색 기준 「필요 단축」 — 도면에서 누른 호기', () => {
  /** 필요 단축을 고른 층 보기에 선 섬(흉내) — 누름은 실제 섬과 같이 사건(setTriggerValue)으로만 온다. */
  async function shortFloor() {
    screenValues.setState({ values: { 'space_status::basis': SHORT } })
    // 서버는 그린 층을 도면 data 에 싣고, 실어 보낸 누른 호기를 그대로 답한다(그 층에 있는 호기라 풀지 않는다). `hold` 한 층의 답은 붙든다.
    const answer = vi.mocked(fetch).getMockImplementation()
    if (!answer) throw new Error('흉내 답이 없다')
    const late = new Map<string, Promise<void>>()
    vi.mocked(fetch).mockImplementation(async (input, init) => {
      const floor = /\/space\/floors\/([^/?]+)\/view/.exec(String(input))?.[1]
      const response = await answer(input, init)
      if (!floor) return response
      await late.get(floor)
      const picked = new URL(String(input), 'http://x').searchParams.get('picked')
      const body = (await response.json()) as { data: { editor: { data: Record<string, unknown> }; meta: { layer?: Record<string, unknown> } } }
      Object.assign(body.data.editor.data, { scope: 'floor', floor: floor.replace('-', ' ') })
      if (picked && body.data.meta.layer) body.data.meta.layer['picked'] = picked
      return envelope(body.data)
    })
    /** 그 층의 답을 붙든다 — 돌려준 함수를 부르면 온다. */
    const hold = (floor: string) => {
      let open: () => void = () => undefined
      late.set(floor, new Promise<void>((resolve) => (open = resolve)))
      return open
    }
    const made = setup('C1-2F')
    await waitFor(() => expect(made.view.getByTestId('capa-space-layer-panel')).toBeTruthy())
    await waitFor(() => expect(made.calls.at(-1)?.data['epoch']).toBe('viewer|C1-2F|1'))
    const press = (value: Record<string, unknown>) =>
      act(async () => {
        made.calls.at(-1)?.setTriggerValue('pick', value)
        await Promise.resolve()
      })
    const asked = () => requested.filter((line) => line.includes('/space/floors/C1-2F/view') && line.includes('picked='))
    const held = () => screenValues.getState().values['space_status::layer.picked'] ?? null
    /** 층 고르기 칸으로 그 층을 연다(답은 기다리지 않는다). */
    const jump = async (label: string) => {
      fireEvent.mouseDown(made.view.getByTestId('capa-space-floor'))
      fireEvent.mouseDown(await waitFor(() => made.view.getByRole('button', { name: label })))
    }
    return { ...made, press, asked, held, hold, jump }
  }

  it('도면의 호기를 누르면 그 호기를 이번 누름으로 싣고, 빈 곳을 누르면 푼다', async () => {
    const { press, asked, held } = await shortFloor()
    expect(asked()).toEqual([])
    await press({ epoch: 'viewer|C1-2F|1', id: 'DEMO-PBD-035' })
    await waitFor(() => expect(asked().some((line) => line.includes('picked=DEMO-PBD-035') && line.includes('pickedNow=1'))).toBe(true))
    // 이번 누름 표지는 한 번만 싣고, 누른 호기는 쥔다.
    await waitFor(() => expect(held()).toEqual({ floor: 'C1-2F', unit: 'DEMO-PBD-035', now: false }))
    await press({ epoch: 'viewer|C1-2F|1', id: null })
    expect(held()).toEqual({ floor: 'C1-2F', unit: null, now: false })
  })

  it('다시 서기 전 옛 epoch 의 누름은 버린다', async () => {
    const { press, asked, held } = await shortFloor()
    await press({ epoch: 'viewer|C1-2F|0', id: 'DEMO-PBD-035' })
    await new Promise((resolve) => setTimeout(resolve, 30))
    expect(asked()).toEqual([])
    expect(held()).toBeNull()
  })

  it('다른 색 기준이나 배치 편집으로 보기가 쉬면 누른 호기를 푼다 — 다시 켠 물음에 옛 호기가 실리지 않는다', async () => {
    const { view, calls, press, asked, held } = await shortFloor()
    const pressed = async () => {
      await press({ epoch: 'viewer|C1-2F|1', id: 'DEMO-PBD-035' })
      await waitFor(() => expect(held()).toEqual({ floor: 'C1-2F', unit: 'DEMO-PBD-035', now: false }))
    }
    // 색 기준 왕복.
    await pressed()
    let before = asked().length
    fireEvent.click(view.getByLabelText('공정구분'))
    await waitFor(() => expect(held()).toBeNull())
    fireEvent.click(view.getByLabelText(SHORT))
    await waitFor(() => expect(view.getByTestId('capa-space-layer-panel')).toBeTruthy())
    expect(asked()).toHaveLength(before)
    expect(held()).toBeNull()
    // 배치 편집 왕복.
    await pressed()
    before = asked().length
    for (const mode of ['edit', 'view']) {
      fireEvent.click(view.getByTestId('capa-space-edit'))
      await waitFor(() => expect(calls.at(-1)?.data['mode']).toBe(mode))
      expect(held()).toBeNull()
    }
    await waitFor(() => expect(view.getByTestId('capa-space-layer-panel')).toBeTruthy())
    expect(asked()).toHaveLength(before)
  })

  it('층을 옮기는 동안 떠나온 층의 도면 · 목록에서 누른 호기는 그 층의 것으로 쥔다 — 새 층 물음에 섞이지 않는다', async () => {
    const { view, calls, press, held, hold, jump } = await shortFloor()
    const asked = () => requested.filter((line) => line.includes('/space/floors/C1-1F/view'))
    const open = hold('C1-1F')
    await jump('C1 1F')
    await waitFor(() => expect(asked()).toHaveLength(1))
    expect(calls.at(-1)?.data['floor']).toBe('C1 2F')
    await press({ epoch: 'viewer|C1-2F|1', id: 'DEMO-PBD-047' })
    expect(held()).toMatchObject({ floor: 'C1-2F', unit: 'DEMO-PBD-047' })
    fireEvent.click(within(view.getByTestId('capa-space-layer-rows')).getByText('DEMO-PBD-035'))
    expect(held()).toMatchObject({ floor: 'C1-2F', unit: 'DEMO-PBD-035' })
    act(() => open())
    await waitFor(() => expect(calls.at(-1)?.data['floor']).toBe('C1 1F'))
    expect(asked()).toHaveLength(1)
    expect(asked()[0]).not.toContain('picked=')
  })

  it('층을 옮기는 중에 누르고 답이 오기 전에 돌아오면 그 호기를 이번 누름으로 묻는다 — 도면의 고름과 아래 칸이 갈리지 않는다', async () => {
    const { calls, press, asked, held, hold, jump } = await shortFloor()
    const open = hold('C1-1F')
    await jump('C1 1F')
    await waitFor(() => expect(requested.some((line) => line.includes('/space/floors/C1-1F/view'))).toBe(true))
    await press({ epoch: 'viewer|C1-2F|1', id: 'DEMO-PBD-047' })
    expect(asked()).toEqual([])
    await jump('C1 2F')
    await waitFor(() => expect(held()).toEqual({ floor: 'C1-2F', unit: 'DEMO-PBD-047', now: false }))
    expect(asked()[0]).toContain('picked=DEMO-PBD-047')
    expect(asked()[0]).toContain('pickedNow=1')
    act(() => open())
    expect(calls.at(-1)?.data['floor']).toBe('C1 2F')
  })
})
