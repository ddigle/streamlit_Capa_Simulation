// Purpose: 시험 — 개선 지도 화면(넣기 손짓 · 풀림 · 점선 핀이 저장 · 취소까지 · 핀 → 카드 창 · 카드 창 머리 줄이 옆 판 머리(접기 단추 줄) · 잠김 풍선 · 「데이터 Error」 · 저장소 없음 상태 알림과 해소 · 목록에서 넘어옴 · 도면에 없는 층 · 기간 칩 따라감 ↔ 멈춤 · 화면 칸 조건 · 보기 종류 상자 · 섬에 넘기는 분류 재료 · 도면 밖 표지 → 카드 목록 · 떠날 때 한 번 묻기 · 끔 멈춤).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ImproveCard, ImproveCan, ImproveStore } from '../../improve/types.ts'
import { PageBoxSlotContext, PageConditionSlotContext } from '../../shell/slots.tsx'
import type { ComponentArgs, EditorModule } from '../../space/bridge.ts'
import { alertsStore } from '../../state/alerts.ts'
import { localEditsStore } from '../../state/localEdits.ts'
import { readScreenValue, screenValues, writeScreenValue } from '../../state/screenValues.ts'
import ImproveMap from './index.tsx'
import { FIRST_VIEW, type MapView } from './mapState.ts'

const TODAY = '2026-12-18'
// 분류 색은 서버 꼴 그대로 색 열쇠(improve_gate MARK_COLOR_KEYS)다 — 화면이 토큰으로 푼다.
const CATS = [
  { id: 1, name: '분류 1', letter: '1', order: 1, retired: false, color: 'blue' },
  { id: 2, name: '분류 2', letter: '2', order: 2, retired: true, color: 'rose' },
  { id: 3, name: '분류 3', letter: '3', order: 3, retired: false, color: 'green' },
]
const LIMITS = { title: 120, text: 4000, photos_per_side: 3, original_bytes: 15728640, original_pixels: 50000000, view_edge: 1600, thumb_edge: 400, view_bytes: 1500000, thumb_bytes: 200000 }
const note = (code: string, text: string) => ({ id: `n-${code}`, code, kind: 'event', level: 'error', short: text, full: text })
const NOTICES = {
  heic: note('IM-01', 'HEIC'),
  format: note('IM-02', '꼴'),
  unreadable: note('IM-02', '꼴'),
  size: note('IM-03', '크기'),
  pixels: note('IM-03', '화소'),
  too_large_after: note('IM-03', '줄임'),
  partial: note('IM-06', '사진 {n}장을 올리지 못했습니다'),
}
const OFF_TEXT = '개선 카드 저장소가 없는 서버입니다'
const FLOOR_LIST = [
  { floor: 'C1-1F', label: 'C1 1F' },
  { floor: 'C1-2F', label: 'C1 2F' },
  { floor: 'C1-3F', label: 'C1 3F' },
]

function pin(no: number, x: number, y: number, state: 'doing' | 'done', cat: number | null) {
  return { no, x, y, state, cat, title: `합성 카드 ${no}`, place: 'DEMO-EQP-01 곁', before: '2026-12-01', after: state === 'done' ? '2026-12-05' : null, cover: { before: null, after: null }, mine: false }
}

function shift(day: string, days: number): string {
  const at = new Date(`${day}T00:00:00Z`)
  at.setUTCDate(at.getUTCDate() + days)
  return at.toISOString().slice(0, 10)
}

/** 보기 답 — 질의의 asof · from · to 를 되돌려 준다(서버 echo 와 같은 셈). */
function echoOf(url: string) {
  const query = new URL(url, 'http://x').searchParams
  const asof = query.get('asof') ?? TODAY
  return { asof, from: query.get('from') ?? shift(asof, -30), to: query.get('to') ?? asof }
}

let store: ImproveStore = { state: 'ready', error: null, next: null, why: null }
let can: ImproveCan = { write: true, manage: false, categories: false, why: null }
let viewStatus: { status: number; error: string; message: string; data: unknown } | null = null

function floorAnswer(url: string, floor: string) {
  return {
    editor: { key: `improve|${floor}|1`, data: { epoch: 'e-1', mode: 'view' }, events: ['improvePoint', 'improvePin', 'improveCancel', 'navigate'] },
    improve: {
      ...echoOf(url),
      floor,
      label: floor.replace('-', ' '),
      pins: [pin(3, 12.5, 4.0, 'doing', 1), pin(4, 12.7, 4.1, 'done', null), pin(9, 40.0, 20.0, 'done', 2)],
      off_plan: [
        { no: 11, x: -3.0, y: 5.0, title: '합성 카드 11', reason: 'canvas' },
        { no: 12, x: 5.0, y: 5.0, title: '합성 카드 12', reason: 'floor_off' },
      ],
      cells: [
        { col: 1, row: 0, count: 2 },
        { col: 4, row: 2, count: 1 },
      ],
      zones: { zones: [{ name: 'DEMO-Z1', count: 3, x: 0, y: 0, w: 50, h: 30 }], outside: 0 },
      cell_size: 10,
      tally: { total: 3, done: 2, doing: 1 },
    },
    floor_list: FLOOR_LIST,
    categories: CATS,
    store,
    can,
    notices: NOTICES,
    limits: LIMITS,
    ver: 7,
    meta: { today: TODAY, period: null, revision: null, source: null },
  }
}
function fabAnswer(url: string) {
  return {
    editor: { key: 'improve|fab|1', data: { epoch: 'e-fab', mode: 'view' }, events: ['navigate'] },
    improve: { ...echoOf(url), floors: [{ floor: 'C1-2F', label: 'C1 2F', count: 3 }], tally: { total: 3, done: 2, doing: 1 } },
    floor_list: FLOOR_LIST,
    categories: CATS,
    store,
    can,
    notices: NOTICES,
    limits: LIMITS,
    ver: 7,
    meta: { today: TODAY, period: null, revision: null, source: null },
  }
}
function cardOf(no: number, over: Partial<ImproveCard> = {}): ImproveCard {
  return {
    no,
    rev: 2,
    floor: 'C1-2F',
    floor_label: 'C1 2F',
    x: 40,
    y: 20,
    canvas: { w: 100, h: 50 },
    around: { zones: [], bays: [], units: ['DEMO-EQP-01'], columns: [] },
    around_day: TODAY,
    place: 'DEMO-EQP-01 곁',
    title: `합성 카드 ${no}`,
    text: '합성 글',
    cat: 2,
    before: '2026-12-01',
    after: '2026-12-05',
    state: 'done',
    photos: { before: [], after: [] },
    removed: [],
    author: 'DEMO 사용자 A',
    mine: false,
    at: '2026-12-01T00:00:00Z',
    hidden: null,
    can: { edit: false, hide: false, restore: false, purge: false, photo: false, restore_photo: false },
    ...over,
  }
}

function envelope(data: unknown, status = 200, extra: Record<string, unknown> = {}): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {}, ...extra }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

let requested: string[] = []
let cards: Record<number, ImproveCard> = {}

beforeEach(() => {
  requested = []
  store = { state: 'ready', error: null, next: null, why: null }
  can = { write: true, manage: false, categories: false, why: null }
  viewStatus = null
  cards = { 9: cardOf(9), 12: cardOf(12, { floor: 'C9-9F', floor_label: 'C9 9F', hidden: { at: '2026-12-10T00:00:00Z' }, state: null }) }
  screenValues.setState({ values: {} })
  localEditsStore.setState({ edits: {} })
  alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
  window.localStorage.clear()
  window.history.replaceState(null, '', '/improve_map')
  vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: vi.fn<(blob: Blob) => string>(() => 'blob:demo'), revokeObjectURL: vi.fn<(url: string) => void>() }))
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input).replace(/^\/api\/v1/, '')
      const method = init?.method ?? 'GET'
      requested.push(`${method} ${url}`)
      const path = url.split('?')[0] ?? ''
      if (path === '/space/editor/assets') return Promise.resolve(envelope({ html: '<div></div>', css: '', digest: 'd', module: '/m.js' }))
      if (path.startsWith('/views/improve_map/')) {
        if (viewStatus) return Promise.resolve(envelope(viewStatus.data, viewStatus.status, { error: viewStatus.error, message: viewStatus.message }))
        if (path === '/views/improve_map/fab') return Promise.resolve(envelope(fabAnswer(url)))
        const floor = decodeURIComponent(path.split('/').at(-1) ?? '')
        if (floor === 'C9-9F') return Promise.resolve(envelope(null, 422, { error: 'bad_query', message: '질의 꼴이 맞지 않습니다' }))
        return Promise.resolve(envelope(floorAnswer(url, floor)))
      }
      if (path === '/improve/around') return Promise.resolve(envelope({ around: { zones: [], bays: [], units: [], columns: [] }, place: 'DEMO-EQP-01 곁', around_day: TODAY, off_plan: null }))
      if (method === 'POST' && path === '/improve/cards') {
        const body = JSON.parse(String(init?.body)) as { title: string }
        cards[13] = cardOf(13, { title: body.title, state: 'doing', after: null, mine: true })
        return Promise.resolve(envelope({ card: cards[13], ver: 8, notices: [note('IM-05', '개선 카드를 저장했습니다')], beside: null }))
      }
      if (path === '/improve/cards/9/purge_preview') return Promise.resolve(envelope({ no: 9, rev: 2, objects: 1, photos: 0, line: '카드 9를 영구히 지웁니다 — 객체 1개 · 사진 0장' }))
      if (method === 'DELETE' && path === '/improve/cards/9') {
        delete cards[9]
        return Promise.resolve(envelope({ no: 9, objects: 1, ver: 9, notices: [note('IM-05', '카드 9를 영구히 지웠습니다')], beside: null }))
      }
      if (method === 'POST' && path === '/space/floors/C1-2F/print-note') {
        const body = JSON.parse(String(init?.body)) as { failed?: boolean; hidden?: number }
        if (body.failed) return Promise.resolve(envelope({ text: 'C1 2F 레이아웃 인쇄 · 인쇄 문서를 만들지 못했습니다 — 다시 눌러 봅니다', kind: 'error', code: 'SY-ERR' }))
        if (body.hidden) return Promise.resolve(envelope({ text: `C1 2F 레이아웃 인쇄 · 설비명 ${body.hidden}개를 빼고 찍었습니다`, kind: 'info', code: 'SY-INFO' }))
        return Promise.resolve(envelope({ text: null, kind: 'info', code: null }))
      }
      const no = /^\/improve\/cards\/(\d+)$/.exec(path)?.[1]
      const found = no ? cards[Number(no)] : undefined
      if (method === 'GET' && found) return Promise.resolve(envelope({ card: found, ver: 7 }))
      return Promise.resolve(envelope(null, 404, { error: 'gone', message: '없는 카드입니다' }))
    }),
  )
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function setup(view: Partial<MapView> = {}) {
  writeScreenValue('improve_map', 'view', { ...FIRST_VIEW, ...view })
  const calls: ComponentArgs[] = []
  const module: EditorModule = { default: (component) => void calls.push(component) }
  const slot = document.createElement('div')
  document.body.appendChild(slot)
  const box = document.createElement('div')
  document.body.appendChild(box)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const rendered = render(
    <QueryClientProvider client={client}>
      <PageBoxSlotContext.Provider value={box}>
        <PageConditionSlotContext.Provider value={slot}>
          <ImproveMap loadModule={() => Promise.resolve(module)} />
        </PageConditionSlotContext.Provider>
      </PageBoxSlotContext.Provider>
    </QueryClientProvider>,
  )
  const latest = () => calls.at(-1) as ComponentArgs
  const improve = () => latest().data['improve'] as Record<string, unknown>
  return { view: rendered, calls, latest, improve, slot, box, client }
}

const add = () => document.querySelector('[data-testid="improve-map-add"]') as HTMLButtonElement
const tipOf = (element: Element) => document.getElementById(element.getAttribute('aria-describedby') ?? '')?.textContent ?? null
const floorReads = () => requested.filter((line) => line.startsWith('GET /views/improve_map/floors/'))
const im11 = () => alertsStore.getState().rows.find((row) => row.code === 'IM-11')

describe('개선 지도 — 카드 넣기', () => {
  it('누르면 넣는 꼴(눌린 단추)이고, 점 사건이면 점선 핀과 카드 창 넣기 꼴이 서며 취소까지 남는다', async () => {
    const { view, calls, latest, improve } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    expect(add().getAttribute('aria-pressed')).toBe('false')
    fireEvent.click(add())
    await waitFor(() => expect(improve()['placing']).toBe(true))
    expect(add().getAttribute('aria-pressed')).toBe('true')
    act(() => latest().setTriggerValue('improvePoint', { epoch: 'e-1', x: 21.3, y: 7.0 }))
    await waitFor(() => expect(view.getByTestId('improve-card-window').dataset.mode).toBe('new'))
    expect([improve()['placing'], improve()['draft']]).toEqual([false, { x: 21.3, y: 7.0 }])
    await waitFor(() => expect(requested).toContain('GET /improve/around?floor=C1-2F&x=21.3&y=7&asof=2026-12-18'))
    // 쓰는 동안 점선 핀은 그대로 — 저장하지 않은 초안은 떠나기 확인 칸에 실린다.
    fireEvent.change(view.getByLabelText('제목'), { target: { value: '합성 카드 새' } })
    await waitFor(() => expect(Object.keys(localEditsStore.getState().edits)).toEqual(['improve_map']))
    expect(improve()['draft']).toEqual({ x: 21.3, y: 7.0 })
    fireEvent.click(view.getByRole('button', { name: '취소' }))
    await waitFor(() => expect(improve()['draft']).toBeNull())
    expect([view.getByTestId('improve-map-no-card').textContent, Object.keys(localEditsStore.getState().edits)]).toEqual(['고른 카드 없음', []])
  })

  it('단추 다시 누름 · 단추의 Esc · 섬 Esc(improveCancel)로 풀리고, 옛 epoch 사건은 버린다', async () => {
    const { view, calls, latest, improve } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(add())
    fireEvent.click(add())
    await waitFor(() => expect(add().getAttribute('aria-pressed')).toBe('false'))
    fireEvent.click(add())
    fireEvent.keyDown(add(), { key: 'Escape' })
    await waitFor(() => expect(add().getAttribute('aria-pressed')).toBe('false'))
    fireEvent.click(add())
    act(() => latest().setTriggerValue('improveCancel', { epoch: 'e-0' }))
    act(() => latest().setTriggerValue('improvePoint', { epoch: 'e-0', x: 1, y: 1 }))
    expect([improve()['placing'], view.queryByTestId('improve-card-window')]).toEqual([true, null])
    act(() => latest().setTriggerValue('improveCancel', { epoch: 'e-1' }))
    await waitFor(() => expect(improve()['placing']).toBe(false))
  })

  it('핀 → 카드 창(R1) · 섬 data 의 연 카드가 그 번호다', async () => {
    const { view, calls, latest, improve } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    act(() => latest().setTriggerValue('improvePin', { epoch: 'e-1', no: 9 }))
    await waitFor(() => expect(view.getByRole('heading', { name: '합성 카드 9' })).toBeTruthy())
    expect([improve()['open'], requested.includes('GET /improve/cards/9')]).toEqual([9, true])
  })

  it.each([
    ['저장소 없음(off)', { state: 'off', error: null, next: null, why: null } as ImproveStore, { write: false, manage: false, categories: false, why: OFF_TEXT }, OFF_TEXT],
    ['읽기만(read)', { state: 'read', error: null, next: null, why: null } as ImproveStore, { write: false, manage: false, categories: false, why: '읽기만 여는 서버입니다' }, '읽기만 여는 서버입니다'],
    ['신원 없음', { state: 'ready', error: null, next: null, why: null } as ImproveStore, { write: false, manage: false, categories: false, why: '로그인한 사람만 씁니다' }, '로그인한 사람만 씁니다'],
  ])('%s — 「카드 넣기」 는 잠기고 풍선이 서버 까닭이다', async (_name, held, given, why) => {
    store = held
    can = given
    const { calls } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    expect([add().getAttribute('aria-disabled'), tipOf(add())]).toEqual(['true', why])
    fireEvent.click(add())
    expect(add().getAttribute('aria-pressed')).toBe('false')
  })

  it('FAB 에서는 늘 잠기고 풍선은 「층을 열어 넣습니다」, FAB 블록 사건은 그 층을 연다', async () => {
    const { calls, latest } = setup()
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    expect([add().getAttribute('aria-disabled'), tipOf(add())]).toEqual(['true', '층을 열어 넣습니다'])
    act(() => latest().setTriggerValue('navigate', { epoch: 'e-fab', target: 'C1 2F', discard: false }))
    await waitFor(() => expect(floorReads()).toHaveLength(1))
    expect(readScreenValue<MapView>('improve_map', 'view', FIRST_VIEW).floor).toBe('C1-2F')
  })
})

describe('개선 지도 — 저장소 상태', () => {
  it('저장소 없음(off)은 Alarm 상태 한 줄(IM-11)이고 화면 자리에는 아무것도 없다 — off 가 아니면 같은 열쇠로 해소한다', async () => {
    store = { state: 'off', error: null, next: null, why: null }
    can = { write: false, manage: false, categories: false, why: OFF_TEXT }
    const { view, calls } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect([im11()?.short, calls.length > 0]).toEqual([OFF_TEXT, true]))
    // 섬은 선다(핀 없음은 서버 답) — 화면 자리에 표지 · 글이 없다.
    expect([im11()?.kind, im11()?.resolvedAt, view.container.querySelector('.capa-data-error-mark')]).toEqual(['state', null, null])
    store = { state: 'ready', error: null, next: null, why: null }
    can = { write: true, manage: false, categories: false, why: null }
    act(() => writeScreenValue('improve_map', 'view', { ...FIRST_VIEW, floor: 'C1-2F', state: 'done' }))
    await waitFor(() => expect(im11()?.resolvedAt).not.toBeNull())
  })

  it.each([
    ['unset', { state: 'unset', error: null, next: 'Alarm 확인 필요', why: '개선 카드 저장소 설정이 맞지 않습니다' } as ImproveStore, 'FL-04'],
    ['읽지 못함', { state: 'ready', error: { code: 'unreadable', mark: '데이터 Error' }, next: 'Alarm 확인 필요', why: '개선 카드 저장소를 읽지 못했습니다' } as ImproveStore, 'IM-08'],
  ])('%s — 섬 위 「데이터 Error」 표지(둘째 칸 「Alarm 확인 필요」) · 까닭 오류 사건 알림 · 「카드 넣기」 잠김(풍선은 까닭)', async (_name, held, code) => {
    store = held
    const { view, calls } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    const mark = view.container.querySelector('.capa-data-error-mark') as HTMLElement
    expect([mark.dataset.code, mark.textContent?.includes('데이터 Error'), mark.textContent?.includes('Alarm 확인 필요'), add().getAttribute('aria-disabled'), tipOf(add())]).toEqual([
      code,
      true,
      true,
      'true',
      held.why,
    ])
    const alarm = alertsStore.getState().rows.find((row) => row.kind === 'event' && row.code === code)
    expect([alarm?.short, alarm?.level]).toEqual([held.why, 'error'])
  })
})

describe('개선 지도 — 카드 창과 지도', () => {
  const openDialogs = () => [...document.querySelectorAll('dialog[open]')]

  it('쓰던 초안에서 × 닫기는 한 번만 묻고(카드 창 물음 하나), 버리면 점선 핀 · 떠나기 확인 칸이 걷힌다', async () => {
    const { view, calls, latest, improve } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(add())
    act(() => latest().setTriggerValue('improvePoint', { epoch: 'e-1', x: 21.3, y: 7.0 }))
    fireEvent.change(await view.findByLabelText('제목'), { target: { value: '합성 카드 새' } })
    await waitFor(() => expect(Object.keys(localEditsStore.getState().edits)).toEqual(['improve_map']))
    fireEvent.click(view.getByRole('button', { name: '닫기' }))
    expect(openDialogs().map((dialog) => dialog.querySelector('[data-key$="_confirm"]')?.getAttribute('data-key'))).toEqual(['improve_card_leave_confirm'])
    fireEvent.click(document.querySelector('[data-key="improve_card_leave_confirm"]') as Element)
    await waitFor(() => expect(improve()['draft']).toBeNull())
    expect([openDialogs().length, Object.keys(localEditsStore.getState().edits), view.getByTestId('improve-map-no-card').textContent]).toEqual([0, [], '고른 카드 없음'])
  })

  it('넣기 저장이면 점선 핀이 걷히고 창은 저장한 카드(R1)로 서며 지도 답을 다시 읽는다', async () => {
    const { view, calls, latest, improve } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(add())
    act(() => latest().setTriggerValue('improvePoint', { epoch: 'e-1', x: 21.3, y: 7.0 }))
    fireEvent.change(await view.findByLabelText('제목'), { target: { value: '합성 카드 새' } })
    const cat = view.container.querySelector('[data-key="improve_card_cat"]') as HTMLElement
    fireEvent.click(cat.querySelector('.st-select-button') as Element)
    fireEvent.click([...cat.querySelectorAll('.st-option')].find((option) => option.textContent === '1 분류 1') as Element)
    const reads = floorReads().length
    fireEvent.click(view.getByRole('button', { name: /저장/ }))
    await waitFor(() => expect(view.getByRole('heading', { name: '합성 카드 새' })).toBeTruthy())
    await waitFor(() => expect(floorReads().length).toBeGreaterThan(reads))
    expect([improve()['draft'], improve()['open'], view.getByTestId('improve-card-window').dataset.mode, Object.keys(localEditsStore.getState().edits)]).toEqual([null, 13, 'view', []])
    expect(requested).toContain('GET /improve/cards/13')
  })

  it('영구 지우기면 창을 닫고 지도 답을 다시 읽는다', async () => {
    cards[9] = cardOf(9, { hidden: { at: '2026-12-10T00:00:00Z' }, state: null, can: { edit: false, hide: false, restore: true, purge: true, photo: false, restore_photo: false } })
    const { view, calls, latest, improve } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    act(() => latest().setTriggerValue('improvePin', { epoch: 'e-1', no: 9 }))
    fireEvent.click(await view.findByRole('button', { name: '영구 지우기' }))
    await waitFor(() => expect(document.querySelector('[data-testid="improve-purge-line"]')).not.toBeNull())
    const reads = floorReads().length
    fireEvent.click(document.querySelector('[data-key="improve_card_purge_confirm"]') as Element)
    await waitFor(() => expect(view.getByTestId('improve-map-no-card')).toBeTruthy())
    await waitFor(() => expect(floorReads().length).toBeGreaterThan(reads))
    expect(improve()['open']).toBeNull()
  })
})

describe('개선 지도 — 넘어옴 · 조건', () => {
  it('목록 주소(층 · 카드 · 범위 · 분류)를 받아 그 층 · 그 카드 창을 열고 맞춤 토큰을 싣고, 주소에서 걷는다', async () => {
    window.history.replaceState(null, '', '/improve_map?floor=C1-2F&card=9&from=2026-11-01&to=2026-11-30&cats=1,none')
    const { view, calls, improve } = setup()
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    expect(floorReads()[0]).toBe('GET /views/improve_map/floors/C1-2F?from=2026-11-01&to=2026-11-30&cats=1&cats=none')
    await waitFor(() => expect(view.getByRole('heading', { name: '합성 카드 9' })).toBeTruthy())
    const focus = improve()['focus'] as { no: number; token: string }
    expect([focus.no, typeof focus.token, improve()['open'], window.location.search]).toEqual([9, 'string', 9, ''])
  })

  it('숨긴 카드도 R1 로 서고, 도면에 없는 층이면 FAB 로 서며 카드 창은 연다', async () => {
    window.history.replaceState(null, '', '/improve_map?floor=C9-9F&card=12')
    const { view } = setup()
    await waitFor(() => expect(requested).toContain('GET /views/improve_map/fab'))
    await waitFor(() => expect(view.getByText('숨긴 카드')).toBeTruthy())
    expect(readScreenValue<MapView>('improve_map', 'view', FIRST_VIEW).floor).toBeNull()
  })

  it('화면 칸 조건(기간 · 층 · 분류 · 상태)이 공통 줄 없이 서고, 첫 답 앞에도 같은 차례다(기간 칸은 잠김)', async () => {
    let release: () => void = () => undefined
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    const fetched = globalThis.fetch
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        if (String(input).includes('/views/improve_map/')) await gate
        return fetched(input, init)
      }),
    )
    const { slot, calls } = setup({ floor: 'C1-2F' })
    const slugs = () => [...slot.querySelectorAll('[data-slug]')].map((row) => row.getAttribute('data-slug'))
    const rangeLocked = () => (slot.querySelector('[data-testid="improve-map-range"] .capa-date-field') as HTMLButtonElement).disabled
    expect([slugs(), rangeLocked()]).toEqual([['page_improve_range', 'page_improve_floor', 'page_improve_cats', 'page_improve_state'], true])
    release()
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    expect([slugs(), rangeLocked()]).toEqual([['page_improve_range', 'page_improve_floor', 'page_improve_cats', 'page_improve_state'], false])
  })

  it('사이드바 「층」 — 값은 지금 보는 곳이고, 판에서 FAB · 다른 층을 고르면 옮긴다(쓰던 초안이 있으면 먼저 묻는다)', async () => {
    const { view, slot, calls, latest } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    const field = () => slot.querySelector('[data-key="sidebar_page_improve_floor_field"]') as HTMLButtonElement
    expect(field().textContent).toContain('C1 2F')
    fireEvent.click(field())
    fireEvent.click(document.querySelector('[data-key="improve_floor_C1-3F"]') as Element)
    await waitFor(() => expect(floorReads().at(-1)).toBe('GET /views/improve_map/floors/C1-3F'))
    await waitFor(() => expect(field().textContent).toContain('C1 3F'))
    // 쓰던 카드 초안이 있으면 FAB 로 가기 앞에서 묻는다.
    fireEvent.click(add())
    act(() => latest().setTriggerValue('improvePoint', { epoch: 'e-1', x: 21.3, y: 7.0 }))
    fireEvent.change(await view.findByLabelText('제목'), { target: { value: '합성 카드 새' } })
    fireEvent.click(field())
    fireEvent.click(document.querySelector('[data-key="improve_floor_fab"]') as Element)
    const ask = () => document.querySelector('[data-key="improve_map_leave_confirm"]') as HTMLButtonElement | null
    await waitFor(() => expect(ask()).not.toBeNull())
    expect(readScreenValue<MapView>('improve_map', 'view', FIRST_VIEW).floor).toBe('C1-3F')
    fireEvent.click(ask() as Element)
    await waitFor(() => expect(requested.at(-1)).toMatch(/^GET \/views\/improve_map\/fab/))
    expect([readScreenValue<MapView>('improve_map', 'view', FIRST_VIEW).floor, field().textContent?.includes('FAB')]).toEqual([null, true])
  })

  it('다시 읽기가 거절(503)이면 마지막 보기로 섬 · 쓰던 카드 창을 둔 채 알림과 낡음 표지만 낸다', async () => {
    const { view, calls, latest, client } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(add())
    act(() => latest().setTriggerValue('improvePoint', { epoch: 'e-1', x: 21.3, y: 7.0 }))
    fireEvent.change(await view.findByLabelText('제목'), { target: { value: '합성 카드 새' } })
    await waitFor(() => expect(Object.keys(localEditsStore.getState().edits)).toEqual(['improve_map']))
    viewStatus = { status: 503, error: 'busy', message: '개선 카드 창구가 붐빕니다', data: null }
    await act(async () => {
      await client.invalidateQueries({ queryKey: ['improve'] })
    })
    await waitFor(() => expect(alertsStore.getState().rows.map((row) => row.code)).toContain('FL-04'))
    expect([
      view.getByTestId('improve-card-window').dataset.mode,
      (view.getByLabelText('제목') as HTMLInputElement).value,
      Boolean(document.querySelector('[data-testid="capa-space-island"]')),
      Object.keys(localEditsStore.getState().edits),
      view.container.querySelector('.imp-map-left')?.getAttribute('data-stale'),
      view.container.querySelector('.capa-data-error-mark'),
    ]).toEqual(['new', '합성 카드 새', true, ['improve_map'], 'true', null])
    viewStatus = null
    await act(async () => {
      await client.invalidateQueries({ queryKey: ['improve'] })
    })
    await waitFor(() => expect(view.container.querySelector('.imp-map-left')?.getAttribute('data-stale')).toBeNull())
    expect((view.getByLabelText('제목') as HTMLInputElement).value).toBe('합성 카드 새')
  })

  it('한 번도 받지 못한 채 실패면 「데이터 Error」 표지다', async () => {
    viewStatus = { status: 503, error: 'busy', message: '개선 카드 창구가 붐빕니다', data: null }
    const { view } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(view.container.querySelector('.capa-data-error-mark')).not.toBeNull())
  })

  it('접힌 카드 창 펴기 단추는 섬 첫 줄 「카드 넣기」 곁에 서고 틀 위 자리를 비우지 않는다(UI-LAY-13)', async () => {
    const { view, calls } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    const frame = view.container.querySelector('[data-key="improve_map_frame"]') as HTMLElement
    const rail = await view.findByRole('button', { name: '오른쪽 칸 펼치기 — 카드 창' })
    expect([frame.hasAttribute('data-folded'), frame.hasAttribute('data-rail-out'), rail.closest('[data-testid="improve-map-rail-slot"]') !== null]).toEqual([true, true, true])
    fireEvent.click(rail)
    await waitFor(() => expect(frame.hasAttribute('data-folded')).toBe(false))
    expect(view.getByRole('button', { name: '오른쪽 칸 접기' }).closest('[data-testid="improve-map-rail-slot"]')).toBeNull()
  })

  it('편 카드 창의 머리 줄(제목 · 닫기)과 빈 옆 판 값 한 줄은 옆 판 머리에 서고 접기 단추가 그 줄 끝이다(혼자 한 줄 없음 — UI-LAY-13)', async () => {
    const { view, calls, latest } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(await view.findByRole('button', { name: '오른쪽 칸 펼치기 — 카드 창' }))
    const top = () => view.container.querySelector('[data-key="improve_map_right"] .capa-side-top') as HTMLElement
    await waitFor(() => expect(top().querySelector('[data-testid="improve-map-no-card"]')?.textContent).toBe('고른 카드 없음'))
    expect(top().lastElementChild?.getAttribute('aria-label')).toBe('오른쪽 칸 접기')
    act(() => latest().setTriggerValue('improvePin', { epoch: 'e-1', no: 9 }))
    await waitFor(() => expect(top().querySelector('h2')?.textContent).toBe('합성 카드 9'))
    expect([top().querySelector('[data-testid="improve-map-no-card"]'), [...top().querySelectorAll('button')].map((button) => button.getAttribute('aria-label'))]).toEqual([
      null,
      ['닫기', '오른쪽 칸 접기'],
    ])
    expect(view.getByTestId('improve-card-window').querySelector('[data-testid="improve-card-head"]')).toBeNull()
    // 카드를 연 채 접었다 펴도 머리 줄(제목 · 닫기)이 다시 선 머리 칸으로 돌아온다.
    fireEvent.click(view.getByRole('button', { name: '오른쪽 칸 접기' }))
    fireEvent.click(await view.findByRole('button', { name: '오른쪽 칸 펼치기 — 카드 창' }))
    await waitFor(() => expect(top().querySelector('h2')?.textContent).toBe('합성 카드 9'))
    expect([...top().querySelectorAll('button')].map((button) => button.getAttribute('aria-label'))).toEqual(['닫기', '오른쪽 칸 접기'])
  })

  it('기간 칩 — 「보는 날까지 30일」 이면 따라가고(질의에 범위 없음), 고른 범위면 멈춘다 · 따라가는 동안 기준일을 따라간다', async () => {
    const { calls, latest, slot } = setup({ floor: 'C1-2F', range: { start: '2026-11-01', end: '2026-11-30' } })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    expect(floorReads().at(-1)).toBe('GET /views/improve_map/floors/C1-2F?from=2026-11-01&to=2026-11-30')
    const field = () => slot.querySelector('[data-testid="improve-map-range"]') as HTMLElement
    const apply = () => field().querySelector('.capa-date-apply') as HTMLButtonElement
    fireEvent.click(field().querySelector('.capa-date-field') as Element)
    fireEvent.click(field().querySelector('[aria-label="보는 날까지 30일"]') as Element)
    fireEvent.click(apply())
    await waitFor(() => expect(floorReads().at(-1)).toBe('GET /views/improve_map/floors/C1-2F'))
    expect(readScreenValue<MapView>('improve_map', 'view', FIRST_VIEW).range).toBeNull()
    act(() => latest().setStateValue('asOf', '2026-12-10'))
    await waitFor(() => expect(floorReads().at(-1)).toBe('GET /views/improve_map/floors/C1-2F?asof=2026-12-10'))
    fireEvent.click(field().querySelector('.capa-date-field') as Element)
    // 판은 지금 값(따라간 범위 26.11.10 → 26.12.10)의 첫 달을 연다.
    fireEvent.click(field().querySelector('[data-day="2026-11-20"]') as Element)
    fireEvent.click(field().querySelector('[data-day="2026-11-25"]') as Element)
    fireEvent.click(apply())
    await waitFor(() => expect(floorReads().at(-1)).toBe('GET /views/improve_map/floors/C1-2F?asof=2026-12-10&from=2026-11-20&to=2026-11-25'))
    expect(readScreenValue<MapView>('improve_map', 'view', FIRST_VIEW).range).toEqual({ start: '2026-11-20', end: '2026-11-25' })
  })

  it('쓰던 카드 초안이 있으면 다른 핀 앞에서 한 번 묻고, 버리면 그 핀을 연다(취소면 초안을 둔다)', async () => {
    const { view, calls, latest } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    fireEvent.click(add())
    act(() => latest().setTriggerValue('improvePoint', { epoch: 'e-1', x: 21.3, y: 7.0 }))
    fireEvent.change(await view.findByLabelText('제목'), { target: { value: '합성 카드 새' } })
    act(() => latest().setTriggerValue('improvePin', { epoch: 'e-1', no: 9 }))
    const ask = () => document.querySelector('[data-key="improve_map_leave_confirm"]') as HTMLButtonElement | null
    await waitFor(() => expect(ask()).not.toBeNull())
    expect(requested.includes('GET /improve/cards/9')).toBe(false)
    fireEvent.click(document.querySelector('[data-key="improve_map_leave_cancel"]') as Element)
    expect((view.getByLabelText('제목') as HTMLInputElement).value).toBe('합성 카드 새')
    act(() => latest().setTriggerValue('improvePin', { epoch: 'e-1', no: 9 }))
    await waitFor(() => expect(ask()).not.toBeNull())
    fireEvent.click(ask() as Element)
    await waitFor(() => expect(view.getByRole('heading', { name: '합성 카드 9' })).toBeTruthy())
    expect(document.querySelectorAll('dialog[open]')).toHaveLength(0)
  })

  it.each([
    [404, 'improve_off', null, '개선 카드를 끈 서버입니다'],
  ])('%s %s — 멈춤 글과 「HOME 으로」 만', async (status, error, data, text) => {
    viewStatus = { status, error, message: text, data }
    const { view } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(view.container.querySelector('[data-key="unfinished_stop"]')?.textContent).toContain(text))
    expect([view.getByText('HOME 으로'), view.container.querySelector('[data-key="improve_map_frame"]')]).toEqual([expect.anything(), null])
  })
})

describe('개선 지도 — 보기 종류 · 도면 밖', () => {
  const modeBox = (box: HTMLElement) => box.querySelector('[data-key="sidebar_page_box_improve_view"]')
  const modeButton = (box: HTMLElement, label: string) =>
    [...box.querySelectorAll<HTMLElement>('[data-testid="improve-map-mode"] button, [data-testid="improve-map-mode"] [role="radio"]')].find((item) => item.textContent?.includes(label)) ?? null

  it('층 보기에서만 상자 「개선 지도」 · 보기 종류(핀 · 밀도 · 구역)가 서고, 고른 갈래가 섬 data 에 실린다 — 다시 읽지 않는다', async () => {
    const { calls, improve, box } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    await waitFor(() => expect(modeBox(box)).not.toBeNull())
    expect(modeBox(box)?.textContent).toContain('개선 지도')
    expect(['핀', '밀도', '구역'].map((label) => modeButton(box, label) !== null)).toEqual([true, true, true])
    expect([improve()['mode'], improve()['cellSize'], (improve()['edges'] as { no: number }[]).map((edge) => edge.no)]).toEqual(['pin', 10, [11]])
    const reads = floorReads().length
    fireEvent.click(modeButton(box, '밀도') as HTMLElement)
    await waitFor(() => expect(improve()['mode']).toBe('density'))
    expect(readScreenValue<MapView>('improve_map', 'view', FIRST_VIEW).mode).toBe('density')
    expect(floorReads().length).toBe(reads)
    fireEvent.click(modeButton(box, '구역') as HTMLElement)
    await waitFor(() => expect(improve()['mode']).toBe('zone'))
    expect(improve()['zones']).toEqual({ zones: [{ name: 'DEMO-Z1', count: 3, x: 0, y: 0, w: 50, h: 30 }], outside: 0 })
  })

  // 섬은 이 시험에서 가짜 모듈이라 핀 그림은 node 시험(tests/test_space_improve_hooks_js.py — 화면 핀 · 범례 견본에 분류 글자 없음, 읽기
  // 이름에 분류 이름)이 본다. 여기서는 화면이 섬에 넘기는 재료만 본다.
  it('섬에 넘기는 분류는 이름(읽기 이름 · 범례)과 글자(종이 몫)를 함께 싣고, 핀은 분류 번호만 싣는다 — 화면 핀은 색만(UI-ACC-03 예외)', async () => {
    const { calls, improve } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    await waitFor(() => expect(improve()['pins']).toHaveLength(3))
    const cats = improve()['cats'] as { id: number; name: string; letter: string; color: string }[]
    expect(cats.map((cat) => [cat.id, cat.name, cat.letter, cat.color])).toEqual([
      [1, '분류 1', '1', 'blue'],
      [2, '분류 2', '2', 'rose'],
      [3, '분류 3', '3', 'green'],
    ])
    const pins = improve()['pins'] as Record<string, unknown>[]
    expect(pins.map((one) => [one['no'], one['cat'], Object.keys(one).sort()])).toEqual([
      [3, 1, ['cat', 'no', 'state', 'title', 'x', 'y']],
      [4, null, ['cat', 'no', 'state', 'title', 'x', 'y']],
      [9, 2, ['cat', 'no', 'state', 'title', 'x', 'y']],
    ])
  })

  it('FAB 에서는 상자가 서지 않는다', async () => {
    const { calls, box } = setup()
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    expect(modeBox(box)).toBeNull()
  })

  it('목록에서 카드를 띄우러 오면 핀 갈래로 선다', async () => {
    window.history.replaceState(null, '', '/improve_map?floor=C1-2F&card=9')
    const { calls, improve } = setup({ floor: 'C1-2F', mode: 'zone' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    await waitFor(() => expect(improve()['mode']).toBe('pin'))
  })

  it('가장자리 표지 사건(improveOff)이면 카드 목록을 그 번호 · 층 · 보는 범위로 연다 — 옛 epoch 는 버린다', async () => {
    const { calls, latest } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    act(() => latest().setTriggerValue('improveOff', { epoch: 'e-0', no: 11 }))
    expect(window.location.pathname).toBe('/improve_map')
    act(() => latest().setTriggerValue('improveOff', { epoch: 'e-1', no: 11 }))
    await waitFor(() => expect(window.location.pathname).toBe('/improve_cards'))
    expect(Object.fromEntries(new URLSearchParams(window.location.search))).toEqual({ find: '11', floor: 'C1-2F', from: '2026-11-18', to: TODAY })
  })
})

describe('개선 지도 — 레이아웃 인쇄 알림', () => {
  const notes = () => alertsStore.getState().rows.map((row) => [row.code, row.level, row.full])
  const asked = () => requested.filter((line) => line.startsWith('POST /space/floors/'))

  it('인쇄 문서를 짓지 못함(failed) · 빠진 설비명(hidden)은 Space 현황과 같은 창구 글로 알림창 한 줄씩이다 — 옛 epoch · 알릴 것 없음은 조용하다', async () => {
    const { calls, latest } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(calls.length).toBeGreaterThan(0))
    await waitFor(() => expect(latest().data['epoch']).toBe('e-1'))
    act(() => latest().setTriggerValue('printNote', { epoch: 'e-0', failed: true }))
    act(() => latest().setTriggerValue('printNote', { epoch: 'e-1', failed: true }))
    await waitFor(() => expect(notes()).toEqual([['SY-ERR', 'error', 'C1 2F 레이아웃 인쇄 · 인쇄 문서를 만들지 못했습니다 — 다시 눌러 봅니다']]))
    act(() => latest().setTriggerValue('printNote', { epoch: 'e-1', hidden: 3, minPt: 3 }))
    await waitFor(() => expect(notes()).toHaveLength(2))
    expect(notes()).toContainEqual(['SY-INFO', 'info', 'C1 2F 레이아웃 인쇄 · 설비명 3개를 빼고 찍었습니다'])
    act(() => latest().setTriggerValue('printNote', { epoch: 'e-1', hidden: 0 }))
    await waitFor(() => expect(asked()).toHaveLength(3))
    expect(asked().every((line) => line === 'POST /space/floors/C1-2F/print-note')).toBe(true)
    expect(notes()).toHaveLength(2)
  })

  it('창구가 실패하면 FL-04 한 줄이고, FAB(층 보기 아님)에서는 묻지 않는다', async () => {
    const { latest } = setup({ floor: 'C1-2F' })
    await waitFor(() => expect(latest()?.data['epoch']).toBe('e-1'))
    const fetched = globalThis.fetch
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => (String(input).includes('/print-note') ? Promise.reject(new Error('끊김')) : fetched(input, init))))
    act(() => latest().setTriggerValue('printNote', { epoch: 'e-1', failed: true }))
    await waitFor(() => expect(notes().map((row) => row[0])).toEqual(['FL-04']))
    cleanup()
    vi.stubGlobal('fetch', fetched)
    const fab = setup()
    await waitFor(() => expect(fab.latest()?.data['epoch']).toBe('e-fab'))
    act(() => fab.latest().setTriggerValue('printNote', { epoch: 'e-fab', failed: true }))
    await act(async () => Promise.resolve())
    expect(asked()).toEqual([])
    expect(notes().map((row) => row[0])).toEqual(['FL-04'])
  })
})
