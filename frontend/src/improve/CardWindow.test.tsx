// Purpose: 시험 — 개선 카드 창(넣기 저장과 사진 차례 올리기 · HEIC 머리 거절 · 일부 실패 장 수 · 칸 곁 거부 글 · 분류 목록이 있으면 고를 때까지 보내지 않음 · 자리 줄 · 바깥 머리 자리 · 409 다시 읽기 · 등급 밖 단추 숨김 · 되돌리기 어려운 것의 풍선 · 영구 지우기 값 줄 · 떠날 때 한 번 묻기 · 없는 카드 · 보기 전용).
import { act, cleanup, fireEvent, render, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AlertNote } from '../api/types.ts'
import { alertsStore } from '../state/alerts.ts'
import { SHELL_TEXT } from '../text/shell.ts'
import { CardWindow, type CardWindowProps } from './CardWindow.tsx'
import type { MapLink } from './link.ts'
import type { PrepDeps } from './photoPrep.ts'
import type { ImproveCard, ImproveCardCan, ImprovePhotoNotices } from './types.ts'

// 분류 색은 서버 꼴 그대로 색 열쇠(improve_gate MARK_COLOR_KEYS)다 — 화면이 토큰으로 푼다.
const CATS = [
  { id: 1, name: '분류 1', letter: '1', order: 1, retired: false, color: 'blue' },
  { id: 2, name: '분류 2', letter: '2', order: 2, retired: true, color: 'rose' },
  { id: 3, name: '분류 3', letter: '3', order: 3, retired: false, color: 'green' },
]
const LIMITS = {
  title: 120,
  text: 4000,
  photos_per_side: 3,
  original_bytes: 15 * 1024 * 1024,
  original_pixels: 50_000_000,
  view_edge: 1600,
  thumb_edge: 400,
  view_bytes: 1_500_000,
  thumb_bytes: 200_000,
}
function note(code: string, level: AlertNote['level'], text: string): AlertNote {
  return { id: `n-${code}`, code, kind: 'event', level, short: text, full: text }
}
const NOTICES: ImprovePhotoNotices = {
  heic: note('IM-01', 'error', 'HEIC 사진은 올리지 않습니다 — JPG · PNG 로 바꿔 올리세요'),
  format: note('IM-02', 'error', 'JPG · PNG 로 읽히지 않는 파일입니다(DRM · 파일 깨짐)'),
  unreadable: note('IM-02', 'error', 'JPG · PNG 로 읽히지 않는 파일입니다(DRM · 파일 깨짐)'),
  size: note('IM-03', 'error', '사진 한 장은 15MB 까지입니다'),
  pixels: note('IM-03', 'error', '사진 한 장은 5천만 화소까지입니다'),
  too_large_after: note('IM-03', 'error', '줄인 사진이 너무 큽니다 — 다른 사진을 고르세요'),
  partial: note('IM-06', 'check', '사진 {n}장을 올리지 못했습니다'),
}
const PAGE = { title: '개선 지도', href: 'improve_map' }
const PREP: PrepDeps = {
  decode: () => Promise.resolve({ width: 800, height: 600 }),
  encode: () => Promise.resolve(new Blob([new Uint8Array(16)], { type: 'image/jpeg' })),
}
const ALL_CAN: ImproveCardCan = { edit: true, hide: true, restore: false, purge: false, photo: true, restore_photo: false }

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
    around_day: '2026-12-18',
    place: 'DEMO-EQP-01 곁',
    title: `합성 카드 ${no}`,
    text: '합성 글',
    cat: 1,
    before: '2026-12-01',
    after: null,
    state: 'doing',
    photos: { before: [], after: [] },
    removed: [],
    author: 'DEMO 사용자 A',
    mine: true,
    at: '2026-12-01T00:00:00Z',
    hidden: null,
    can: ALL_CAN,
    ...over,
  }
}

function envelope(data: unknown, status = 200, extra: Record<string, unknown> = {}): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {}, ...extra }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

type Sent = { method: string; url: string; body: unknown; headers: Headers }
let sent: Sent[] = []
let route: (call: Sent) => Response | null = () => null
let card: ImproveCard = cardOf(9)

function base(call: Sent): Response {
  const path = call.url.replace(/^\/api\/v1/, '').split('?')[0] ?? ''
  if (path === '/improve/around') return envelope({ around: card.around, place: 'DEMO-EQP-01 곁', around_day: '2026-12-18', off_plan: null })
  if (path.startsWith('/improve/photos/')) return new Response(new Blob([new Uint8Array(4)]), { status: 200, headers: { 'X-Capa-Api': '1' } })
  if (call.method === 'GET' && /^\/improve\/cards\/\d+$/.test(path)) return envelope({ card, ver: 7 })
  return envelope(null, 404, { error: 'gone', message: '없는 카드입니다' })
}

const jpeg = (name = 'a.jpg') => new File([new Uint8Array([0xff, 0xd8, 0xff, 0xe0, 0, 0, 0, 0, 0, 0, 0, 0])], name, { type: 'image/jpeg' })
const heic = () => {
  const bytes = new Uint8Array(32)
  bytes.set([0, 0, 0, 24], 0)
  bytes.set([...'ftypheic'].map((letter) => letter.charCodeAt(0)), 4)
  return new File([bytes], 'b.heic', { type: '' })
}
const other = (name = 'c.bin') => new File([new Uint8Array([1, 2, 3, 4, 5, 6, 7, 8])], name)

beforeEach(() => {
  sent = []
  route = () => null
  card = cardOf(9)
  alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const raw = init?.body
      const call: Sent = {
        method: init?.method ?? 'GET',
        url: String(input),
        body: typeof raw === 'string' ? (JSON.parse(raw) as unknown) : (raw ?? null),
        headers: new Headers(init?.headers),
      }
      sent.push(call)
      return Promise.resolve(route(call) ?? base(call))
    }),
  )
  vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: vi.fn<(blob: Blob) => string>(() => 'blob:demo'), revokeObjectURL: vi.fn<(url: string) => void>() }))
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function mount(over: Partial<CardWindowProps> = {}) {
  const onClose = vi.fn<() => void>()
  const onSaved = vi.fn<CardWindowProps['onSaved']>()
  const onDirty = vi.fn<(dirty: boolean) => void>()
  const view = render(
    <CardWindow
      categories={CATS}
      can={{ write: true, manage: false, categories: false, why: null }}
      limits={LIMITS}
      notices={NOTICES}
      today="2026-12-18"
      page={PAGE}
      onClose={onClose}
      onSaved={onSaved}
      onDirty={onDirty}
      prep={PREP}
      {...over}
    />,
  )
  return { view, onClose, onSaved, onDirty }
}

const DRAFT = { floor: 'C1-2F', x: 21.3, y: 7.0, asof: '2026-12-18' }
const rows = () => alertsStore.getState().rows.map((row) => [row.code, row.short])
const tipOf = (element: HTMLElement) => document.getElementById(element.getAttribute('aria-describedby') ?? '')?.textContent ?? null
const pick = (view: ReturnType<typeof render>, side: 'before' | 'after', files: File[]) =>
  fireEvent.change(view.getByTestId(`improve-photo-input-${side}`), { target: { files } })
/** 분류 칸 — 지금 값 단추 · 펼친 선택지 글. */
const catBox = (view: ReturnType<typeof render>) => view.container.querySelector('[data-key="improve_card_cat"]') as HTMLElement
const catChoices = (view: ReturnType<typeof render>) => {
  fireEvent.click(catBox(view).querySelector('.st-select-button') as Element)
  const shown = [...catBox(view).querySelectorAll('.st-option')].map((option) => option.textContent)
  fireEvent.click(catBox(view).querySelector('.st-select-button') as Element)
  return shown
}
const chooseCat = (view: ReturnType<typeof render>, label: string) => {
  fireEvent.click(catBox(view).querySelector('.st-select-button') as Element)
  fireEvent.click([...catBox(view).querySelectorAll('.st-option')].find((option) => option.textContent === label) as Element)
}

describe('개선 카드 창 — 넣기', () => {
  it('그때 이름을 미리 보이고, 저장하면 R2 뒤 고른 사진을 차례로 올린다(두 벌 본문 · 나눔 머리 · 열쇠)', async () => {
    route = (call) => {
      if (call.method === 'POST' && call.url.endsWith('/improve/cards')) return envelope({ card: cardOf(12), ver: 8, notices: [note('IM-05', 'info', '개선 카드를 저장했습니다')], beside: null })
      if (call.method === 'POST' && call.url.includes('/improve/cards/12/photos')) {
        return envelope({ card: cardOf(12, { rev: 3, photos: { before: [{ pid: 1, view: '/improve/photos/12/1.v.jpg', thumb: '/improve/photos/12/1.t.jpg' }], after: [] } }), ver: 9, notices: [] })
      }
      return null
    }
    const { view, onSaved, onDirty } = mount({ draft: DRAFT })
    await waitFor(() => expect(view.getByTestId('improve-card-place').textContent).toBe('C1 2F · DEMO-EQP-01 곁'))
    const save = view.getByRole('button', { name: /저장/ })
    expect([save.getAttribute('aria-disabled'), tipOf(save)]).toEqual(['true', '제목을 적으세요'])
    fireEvent.change(view.getByLabelText('제목'), { target: { value: '합성 카드 새' } })
    chooseCat(view, '3 분류 3')
    pick(view, 'before', [jpeg()])
    await waitFor(() => expect(within(view.getByTestId('improve-photos-before')).getAllByRole('img')).toHaveLength(1))
    expect(onDirty).toHaveBeenLastCalledWith(true)
    fireEvent.click(view.getByRole('button', { name: /저장/ }))
    await waitFor(() => expect(onSaved).toHaveBeenCalledTimes(1))
    const create = sent.find((call) => call.method === 'POST' && call.url.endsWith('/improve/cards'))
    expect(create?.body).toEqual({ floor: 'C1-2F', x: 21.3, y: 7.0, asof: '2026-12-18', title: '합성 카드 새', text: '', cat: 3, before: '2026-12-18' })
    const upload = sent.find((call) => call.url.includes('/improve/cards/12/photos?side=before'))
    expect([upload?.headers.get('Content-Type'), Boolean(upload?.headers.get('X-Capa-Split')), Boolean(upload?.headers.get('Idempotency-Key'))]).toEqual([
      'application/octet-stream',
      true,
      true,
    ])
    // 마지막 쓰기 답(R8)의 판 번호를 넘긴다.
    expect(onSaved.mock.calls[0]?.[0]).toMatchObject({ no: 12, ver: 9 })
    expect(rows()).toEqual([['IM-05', '개선 카드를 저장했습니다']])
  })

  it('후 날짜는 후 사진을 올린 뒤 마지막 R8 답의 판(rev)으로 R3 에 싣는다', async () => {
    const afterPhoto = { pid: 2, view: '/improve/photos/12/2.v.jpg', thumb: '/improve/photos/12/2.t.jpg' }
    route = (call) => {
      if (call.method === 'POST' && call.url.endsWith('/improve/cards')) return envelope({ card: cardOf(12, { before: '2026-12-10' }), ver: 8, notices: [], beside: null })
      if (call.method === 'POST' && call.url.includes('/improve/cards/12/photos?side=after')) {
        return envelope({ card: cardOf(12, { rev: 3, before: '2026-12-10', after: '2026-12-18', state: 'done', photos: { before: [], after: [afterPhoto] } }), ver: 9, notices: [] })
      }
      if (call.method === 'PATCH') return envelope({ card: cardOf(12, { rev: 4, before: '2026-12-10', after: '2026-12-15', state: 'done', photos: { before: [], after: [afterPhoto] } }), ver: 10, notices: [], beside: null })
      return null
    }
    // 분류 목록이 비면 분류 칸은 「분류 없음」 하나이고 null 로 보낸다(서버 판정과 같다).
    const { view, onSaved } = mount({ draft: DRAFT, categories: [] })
    expect(catChoices(view)).toEqual(['분류 없음'])
    fireEvent.change(view.getByLabelText('제목'), { target: { value: '합성 카드 새' } })
    const choose = (testId: string, day: string) => {
      const field = view.getByTestId(testId)
      fireEvent.click(field.querySelector('.capa-date-field') as Element)
      fireEvent.click(field.querySelector(`[data-day="${day}"]`) as Element)
      fireEvent.click(field.querySelector('.capa-date-apply') as Element)
    }
    choose('improve-card-before', '2026-12-10')
    pick(view, 'after', [jpeg()])
    await waitFor(() => expect((view.getByTestId('improve-card-after').querySelector('.capa-date-field') as HTMLButtonElement).disabled).toBe(false))
    choose('improve-card-after', '2026-12-15')
    fireEvent.click(view.getByRole('button', { name: /저장/ }))
    await waitFor(() => expect(onSaved).toHaveBeenCalledTimes(1))
    const writes = sent.filter((call) => call.method !== 'GET').map((call) => `${call.method} ${call.url.replace(/^\/api\/v1/, '').split('?')[0]}`)
    expect(writes).toEqual(['POST /improve/cards', 'POST /improve/cards/12/photos', 'PATCH /improve/cards/12'])
    expect([sent.find((call) => call.method === 'POST' && call.url.endsWith('/improve/cards'))?.body, sent.find((call) => call.method === 'PATCH')?.body]).toEqual([
      { floor: 'C1-2F', x: 21.3, y: 7.0, asof: '2026-12-18', title: '합성 카드 새', text: '', cat: null, before: '2026-12-10' },
      { rev: 3, after: '2026-12-15' },
    ])
    expect(onSaved.mock.calls[0]?.[0]).toMatchObject({ no: 12, ver: 10, card: { rev: 4, after: '2026-12-15' } })
  })

  it('만든 뒤 후 날짜 R3 가 던져도 만든 카드로 넘어간다 — 다시 저장해 카드가 둘 생기지 않는다', async () => {
    const afterPhoto = { pid: 2, view: '/improve/photos/12/2.v.jpg', thumb: '/improve/photos/12/2.t.jpg' }
    route = (call) => {
      if (call.method === 'POST' && call.url.endsWith('/improve/cards')) return envelope({ card: cardOf(12), ver: 8, notices: [], beside: null })
      if (call.method === 'POST' && call.url.includes('/improve/cards/12/photos?side=after')) {
        return envelope({ card: cardOf(12, { rev: 3, after: '2026-12-18', state: 'done', photos: { before: [], after: [afterPhoto] } }), ver: 9, notices: [] })
      }
      if (call.method === 'PATCH') throw new TypeError('network')
      return null
    }
    const { view, onSaved } = mount({ draft: DRAFT })
    fireEvent.change(view.getByLabelText('제목'), { target: { value: '합성 카드 새' } })
    chooseCat(view, '1 분류 1')
    const choose = (testId: string, day: string) => {
      const field = view.getByTestId(testId)
      fireEvent.click(field.querySelector('.capa-date-field') as Element)
      fireEvent.click(field.querySelector(`[data-day="${day}"]`) as Element)
      fireEvent.click(field.querySelector('.capa-date-apply') as Element)
    }
    choose('improve-card-before', '2026-12-10')
    pick(view, 'after', [jpeg()])
    await waitFor(() => expect((view.getByTestId('improve-card-after').querySelector('.capa-date-field') as HTMLButtonElement).disabled).toBe(false))
    choose('improve-card-after', '2026-12-15')
    fireEvent.click(view.getByRole('button', { name: /저장/ }))
    await waitFor(() => expect(onSaved).toHaveBeenCalledTimes(1))
    expect(onSaved.mock.calls[0]?.[0]).toMatchObject({ no: 12, ver: 9, card: { rev: 3 } })
    expect(sent.filter((call) => call.method === 'PATCH')).toHaveLength(1)
    expect(sent.filter((call) => call.method === 'POST' && call.url.endsWith('/improve/cards'))).toHaveLength(1)
    expect(rows()).toContainEqual(['FL-04', SHELL_TEXT.failed])
  })

  it('HEIC 머리는 올리기 전에 거절 알림(IM-01) 하나, 여럿 가운데 일부 실패는 장 수를 채운 한 줄(IM-06)이다', async () => {
    const { view } = mount({ draft: DRAFT })
    pick(view, 'before', [heic()])
    await waitFor(() => expect(rows()).toEqual([['IM-01', NOTICES.heic.short]]))
    expect(within(view.getByTestId('improve-card-window')).queryAllByRole('img')).toHaveLength(0)
    pick(view, 'before', [jpeg(), other(), heic()])
    await waitFor(() => expect(rows()).toContainEqual(['IM-06', '사진 2장을 올리지 못했습니다']))
    expect(rows()).toHaveLength(2)
    expect(within(view.getByTestId('improve-photos-before')).getAllByRole('img')).toHaveLength(1)
    // 같은 거절을 다시 내도 알림이 선다(서버 꼴의 id 를 걷는다).
    pick(view, 'before', [heic()])
    await waitFor(() => expect(alertsStore.getState().rows.filter((row) => row.code === 'IM-01')[0]?.n).toBe(2))
  })

  it('서버 날짜 거부는 그 칸(beside.field) 곁 한 줄이고, 칸을 고치면 걷힌다', async () => {
    const text = '전 날짜는 오늘보다 뒤일 수 없습니다'
    route = (call) =>
      call.method === 'POST' && call.url.endsWith('/improve/cards')
        ? envelope({ refusal: { code: 'before_future', text }, notices: [note('IM-04', 'error', text)], beside: { kind: 'error', text, field: 'before', index: null } })
        : null
    const { view, onSaved } = mount({ draft: DRAFT })
    fireEvent.change(view.getByLabelText('제목'), { target: { value: '합성 카드 새' } })
    chooseCat(view, '1 분류 1')
    fireEvent.click(view.getByRole('button', { name: /저장/ }))
    await waitFor(() => expect(view.container.querySelector('[data-field="before"]')?.textContent).toBe(text))
    expect([onSaved.mock.calls.length, rows()]).toEqual([0, [['IM-04', text]]])
    fireEvent.change(view.getByLabelText('제목'), { target: { value: '합성 카드 새2' } })
    expect(view.container.querySelector('[data-field="before"]')).toBeNull()
  })

  it('후 날짜는 후 사진이 있어야 열린다', async () => {
    const { view } = mount({ draft: DRAFT })
    const after = () => view.getByTestId('improve-card-after').querySelector('.capa-date-field') as HTMLButtonElement
    expect(after().disabled).toBe(true)
    pick(view, 'after', [jpeg()])
    await waitFor(() => expect(after().disabled).toBe(false))
  })

  it('분류 목록이 있으면 「분류 없음」 이 없고 고른 값 없이 시작한다 — 고르지 않고 저장하면 보내지 않고 칸 곁 거부 글만, 고르면 걷힌다', async () => {
    const { view, onSaved } = mount({ draft: DRAFT })
    // 숨긴 분류(2)는 고르기에 없다.
    expect([catChoices(view), catBox(view).querySelector('.st-select-value')?.textContent]).toEqual([['1 분류 1', '3 분류 3'], ''])
    fireEvent.change(view.getByLabelText('제목'), { target: { value: '합성 카드 새' } })
    const save = view.getByRole('button', { name: /저장/ })
    expect(save.getAttribute('aria-disabled')).not.toBe('true')
    fireEvent.click(save)
    expect(view.container.querySelector('[data-field="cat"]')?.textContent).toBe('분류를 고르세요')
    await act(() => Promise.resolve())
    expect([sent.filter((call) => call.method !== 'GET'), rows(), alertsStore.getState().toasts, onSaved.mock.calls.length]).toEqual([[], [], [], 0])
    chooseCat(view, '1 분류 1')
    expect(view.container.querySelector('[data-field="cat"]')).toBeNull()
  })

  it('숨긴 분류뿐이면 목록이 빈 것과 같다 — 「분류 없음」 으로 서고 null 로 보낸다', async () => {
    route = (call) => (call.method === 'POST' && call.url.endsWith('/improve/cards') ? envelope({ card: cardOf(12, { cat: null }), ver: 8, notices: [], beside: null }) : null)
    const { view, onSaved } = mount({ draft: DRAFT, categories: [{ id: 2, name: '분류 2', letter: '2', order: 2, retired: true, color: 'rose' }] })
    expect([catChoices(view), catBox(view).querySelector('.st-select-value')?.textContent]).toEqual([['분류 없음'], '분류 없음'])
    fireEvent.change(view.getByLabelText('제목'), { target: { value: '합성 카드 새' } })
    fireEvent.click(view.getByRole('button', { name: /저장/ }))
    await waitFor(() => expect(onSaved).toHaveBeenCalledTimes(1))
    expect(sent.find((call) => call.method === 'POST')?.body).toMatchObject({ cat: null })
  })

  it('자리 줄은 그때 이름이 비면 층 이름만이다(끝 구분점 없음)', async () => {
    route = (call) => (call.url.includes('/improve/around') ? envelope({ around: { zones: [], bays: [], units: [], columns: [] }, place: '', around_day: '2026-12-18', off_plan: null }) : null)
    const { view } = mount({ draft: DRAFT })
    await waitFor(() => expect(sent.some((call) => call.url.includes('/improve/around'))).toBe(true))
    await act(() => Promise.resolve())
    expect(view.getByTestId('improve-card-place').textContent).toBe('C1 2F')
  })

  it('바깥 머리 자리를 주면 머리 줄(자리 · 닫기)은 그리로 서고, 자리가 서기 전(null)에는 그리지 않는다', async () => {
    const slot = document.createElement('div')
    document.body.append(slot)
    const early = mount({ draft: DRAFT, headSlot: null })
    expect(early.view.queryByTestId('improve-card-head')).toBeNull()
    cleanup()
    const { view } = mount({ draft: DRAFT, headSlot: slot })
    await waitFor(() => expect(slot.querySelector('[data-testid="improve-card-place"]')?.textContent).toBe('C1 2F · DEMO-EQP-01 곁'))
    expect([view.getByTestId('improve-card-window').querySelector('[data-testid="improve-card-head"]'), slot.querySelectorAll('button[aria-label="닫기"]').length]).toEqual([null, 1])
    slot.remove()
  })
})

describe('개선 카드 창 — 보기 · 고치기', () => {
  it('분류 없는 옛 카드는 분류를 건드리지 않으면 고르지 않고 고친다 — 자리 줄은 그때 이름이 비면 층 이름만', async () => {
    card = cardOf(9, { cat: null, place: '' })
    route = (call) => (call.method === 'PATCH' ? envelope({ card: cardOf(9, { cat: null, place: '', rev: 3, title: '합성 카드 9 고침' }), ver: 8, notices: [], beside: null }) : null)
    const { view, onSaved } = mount({ no: 9 })
    await waitFor(() => expect(view.getByRole('heading', { name: '합성 카드 9' })).toBeTruthy())
    expect(view.container.querySelector('.imp-card-facts dd')?.textContent).toBe('C1 2F')
    fireEvent.click(view.getByRole('button', { name: '고치기' }))
    expect([view.getByTestId('improve-card-place').textContent, catBox(view).querySelector('.st-select-value')?.textContent]).toEqual(['C1 2F', ''])
    fireEvent.change(view.getByLabelText('제목'), { target: { value: '합성 카드 9 고침' } })
    fireEvent.click(view.getByRole('button', { name: /저장/ }))
    await waitFor(() => expect(onSaved).toHaveBeenCalledTimes(1))
    expect(sent.find((call) => call.method === 'PATCH')?.body).toEqual({ rev: 2, title: '합성 카드 9 고침' })
  })

  it('등급 밖 단추는 숨기고, 숨기기 · 사진 빼기 풍선은 「관리자만 30일 안 되살림」 이다', async () => {
    card = cardOf(9, { can: { edit: false, hide: false, restore: false, purge: false, photo: false, restore_photo: false } })
    const first = mount({ no: 9 })
    await waitFor(() => expect(first.view.getByRole('heading', { name: '합성 카드 9' })).toBeTruthy())
    // 분류 색 점은 서버 색 열쇠를 표지로 달고(토큰은 catColors.css), 칠을 손으로 꽂지 않는다.
    const dot = first.view.container.querySelector('.imp-cat-dot') as HTMLElement
    expect([dot.dataset.catColor, dot.getAttribute('style')]).toEqual(['blue', null])
    for (const name of ['고치기', '숨기기', '되살리기', '영구 지우기']) expect(first.view.queryByRole('button', { name })).toBeNull()
    expect(first.view.getByText('DEMO 사용자 A')).toBeTruthy()
    cleanup()
    card = cardOf(9, { photos: { before: [{ pid: 5, view: '/improve/photos/9/5.v.jpg', thumb: '/improve/photos/9/5.t.jpg' }], after: [] } })
    const second = mount({ no: 9 })
    const hide = await second.view.findByRole('button', { name: '숨기기' })
    expect(tipOf(hide)).toBe('관리자만 30일 안 되살림')
    fireEvent.click(second.view.getByRole('button', { name: '고치기' }))
    expect(tipOf(second.view.getByRole('button', { name: '사진 빼기' }))).toBe('관리자만 30일 안 되살림')
  })

  it('숨긴 카드(관리자)는 「숨긴 카드」 표지와 되살리기 · 영구 지우기 — 영구 지우기는 서버 값 줄을 보인 뒤 판(rev)을 실어 지운다', async () => {
    card = cardOf(12, { hidden: { at: '2026-12-10T00:00:00Z' }, state: null, can: { edit: false, hide: false, restore: true, purge: true, photo: false, restore_photo: true }, removed: [{ pid: 3, view: '/improve/photos/12/3.v.jpg', thumb: '/improve/photos/12/3.t.jpg', side: 'before', rev: 2 }] })
    route = (call) => {
      if (call.url.endsWith('/improve/cards/12/purge_preview')) return envelope({ no: 12, rev: 4, objects: 5, photos: 4, line: '카드 12를 영구히 지웁니다 — 객체 5개 · 사진 4장' })
      if (call.method === 'DELETE') return envelope({ no: 12, objects: 5, ver: 9, notices: [note('IM-05', 'info', '카드 12를 영구히 지웠습니다')], beside: null })
      return null
    }
    const { view, onSaved } = mount({ no: 12 })
    await waitFor(() => expect(view.getByText('숨긴 카드')).toBeTruthy())
    expect(view.getByTestId('improve-removed-photos')).toBeTruthy()
    // 카드 되살리기 · 뺀 사진 되살리기 둘.
    expect(view.getAllByRole('button', { name: '되살리기' })).toHaveLength(2)
    fireEvent.click(view.getByRole('button', { name: '영구 지우기' }))
    await waitFor(() => expect(document.querySelector('[data-testid="improve-purge-line"]')?.textContent).toBe('카드 12를 영구히 지웁니다 — 객체 5개 · 사진 4장'))
    const confirm = document.querySelector('[data-key="improve_card_purge_confirm"]') as HTMLButtonElement
    fireEvent.click(confirm)
    await waitFor(() => expect(onSaved).toHaveBeenCalledWith({ no: 12, card: null, ver: 9, purged: true }))
    expect(sent.find((call) => call.method === 'DELETE')?.url).toMatch(/\/improve\/cards\/12\?rev=4$/)
  })

  it('판이 달라(409) 저장이 막히면 IM-07 알림 · 카드를 다시 읽고 쓰던 칸은 그대로 둔다', async () => {
    route = (call) =>
      call.method === 'PATCH'
        ? envelope({ notices: [note('IM-07', 'check', '그 사이 다른 사람이 고쳤습니다')] }, 409, { error: 'conflict', message: '그 사이 다른 사람이 고쳤습니다' })
        : null
    const { view, onSaved } = mount({ no: 9 })
    fireEvent.click(await view.findByRole('button', { name: '고치기' }))
    fireEvent.change(view.getByLabelText('제목'), { target: { value: '고친 제목' } })
    card = cardOf(9, { rev: 3, title: '남이 고친 제목' })
    fireEvent.click(view.getByRole('button', { name: /저장/ }))
    await waitFor(() => expect(sent.filter((call) => call.method === 'GET' && call.url.endsWith('/improve/cards/9'))).toHaveLength(2))
    // 쓰던 제목을 남도 고쳤으면 어느 칸인지 한 줄 더 — 다시 저장하면 쓰던 값이 덮는 것을 안다.
    await waitFor(() =>
      expect(rows()).toEqual([
        ['IM-07', '그 사이 다른 사람이 고쳤습니다'],
        ['IM-07', '다른 사람도 고친 칸: 제목 — 지금 값을 보고 다시 저장하세요'],
      ]),
    )
    expect([(view.getByLabelText('제목') as HTMLInputElement).value, onSaved.mock.calls.length]).toEqual(['고친 제목', 0])
    expect(sent.find((call) => call.method === 'PATCH')?.body).toEqual({ rev: 2, title: '고친 제목' })
  })

  it('409 뒤 다시 저장은 손댄 칸만 싣는다 — 다시 읽은 카드의 남의 고침(손대지 않은 칸)을 덮지 않고 칸도 새 값을 보인다', async () => {
    let patches = 0
    route = (call) => {
      if (call.method !== 'PATCH') return null
      patches += 1
      if (patches === 1) {
        card = cardOf(9, { rev: 3, title: '남이 고친 제목' })
        return envelope({ notices: [note('IM-07', 'check', '그 사이 다른 사람이 고쳤습니다')] }, 409, { error: 'conflict', message: '그 사이 다른 사람이 고쳤습니다' })
      }
      return envelope({ card: cardOf(9, { rev: 4, title: '남이 고친 제목', text: '내가 고친 글' }), ver: 10, notices: [], beside: null })
    }
    const { view } = mount({ no: 9 })
    fireEvent.click(await view.findByRole('button', { name: '고치기' }))
    fireEvent.change(view.getByLabelText('글'), { target: { value: '내가 고친 글' } })
    fireEvent.click(view.getByRole('button', { name: /저장/ }))
    await waitFor(() => expect((view.getByLabelText('제목') as HTMLInputElement).value).toBe('남이 고친 제목'))
    expect((view.getByLabelText('글') as HTMLTextAreaElement).value).toBe('내가 고친 글')
    // 겹친 칸이 없으면 서버 IM-07 한 줄뿐이다.
    expect(rows()).toEqual([['IM-07', '그 사이 다른 사람이 고쳤습니다']])
    fireEvent.click(view.getByRole('button', { name: /저장/ }))
    await waitFor(() => expect(patches).toBe(2))
    expect(sent.filter((call) => call.method === 'PATCH').map((call) => call.body)).toEqual([
      { rev: 2, text: '내가 고친 글' },
      { rev: 3, text: '내가 고친 글' },
    ])
  })

  it('고치기에서 후 사진을 붙이면 후 날짜 칸이 서버가 채운 날을 보이고, 아무것도 고치지 않은 저장은 PATCH 를 보내지 않는다', async () => {
    const afterPhoto = { pid: 2, view: '/improve/photos/9/2.v.jpg', thumb: '/improve/photos/9/2.t.jpg' }
    route = (call) =>
      call.method === 'POST' && call.url.includes('/improve/cards/9/photos?side=after')
        ? envelope({ card: cardOf(9, { rev: 3, after: '2026-12-18', state: 'done', photos: { before: [], after: [afterPhoto] } }), ver: 9, notices: [] })
        : null
    const { view } = mount({ no: 9 })
    fireEvent.click(await view.findByRole('button', { name: '고치기' }))
    pick(view, 'after', [jpeg()])
    const field = () => view.getByTestId('improve-card-after').querySelector('.capa-date-field') as HTMLButtonElement
    await waitFor(() => expect(field().disabled).toBe(false))
    expect(field().textContent).toContain('26.12.18')
    fireEvent.click(view.getByRole('button', { name: /저장/ }))
    await waitFor(() => expect(view.getByRole('button', { name: '고치기' })).toBeTruthy())
    expect(sent.filter((call) => call.method === 'PATCH')).toHaveLength(0)
  })

  it('고치기에서 마지막 후 사진을 빼면 후 날짜 칸이 비고, 고친 제목은 그대로 저장된다', async () => {
    const afterPhoto = { pid: 2, view: '/improve/photos/9/2.v.jpg', thumb: '/improve/photos/9/2.t.jpg' }
    card = cardOf(9, { rev: 3, after: '2026-12-18', state: 'done', photos: { before: [], after: [afterPhoto] } })
    route = (call) => {
      if (call.method === 'DELETE' && call.url.includes('/improve/cards/9/photos/2')) {
        return envelope({ card: cardOf(9, { rev: 4, after: null, state: 'doing', photos: { before: [], after: [] } }), ver: 9, notices: [] })
      }
      if (call.method === 'PATCH') return envelope({ card: cardOf(9, { rev: 5, title: '합성 카드 고침' }), ver: 10, notices: [], beside: null })
      return null
    }
    const { view } = mount({ no: 9 })
    fireEvent.click(await view.findByRole('button', { name: '고치기' }))
    // 후 날짜를 먼저 손대고 사진을 빼도 칸이 비어 저장이 잠기지 않는다.
    const after = view.getByTestId('improve-card-after')
    fireEvent.click(after.querySelector('.capa-date-field') as Element)
    fireEvent.click(after.querySelector('[data-day="2026-12-17"]') as Element)
    fireEvent.click(after.querySelector('.capa-date-apply') as Element)
    fireEvent.click(within(view.getByTestId('improve-photos-after')).getByRole('button', { name: '사진 빼기' }))
    await waitFor(() => expect(view.queryByTestId('improve-photos-after')).toBeNull())
    fireEvent.change(view.getByLabelText('제목'), { target: { value: '합성 카드 고침' } })
    const save = view.getByRole('button', { name: /저장/ })
    expect([save.getAttribute('aria-disabled'), tipOf(save)]).toEqual([null, null])
    expect(view.getByTestId('improve-card-after').querySelector('.capa-date-field')?.textContent).not.toContain('26.12.1')
    fireEvent.click(save)
    await waitFor(() => expect(sent.filter((call) => call.method === 'PATCH')).toHaveLength(1))
    expect(sent.find((call) => call.method === 'PATCH')?.body).toEqual({ rev: 4, title: '합성 카드 고침' })
  })

  it('고치기 꼴의 사진 거부는 그 사진(index) 곁 한 줄이다', async () => {
    card = cardOf(9, { photos: { before: [{ pid: 5, view: '/improve/photos/9/5.v.jpg', thumb: '/improve/photos/9/5.t.jpg' }], after: [] } })
    const text = '그쪽 사진은 3장까지입니다'
    route = (call) =>
      call.method === 'POST' && call.url.includes('/photos?side=before')
        ? envelope({ refusal: { code: 'photos_full', text }, notices: [note('FL-04', 'error', text)], beside: { kind: 'error', text, field: 'photo', index: 0 } })
        : null
    const { view } = mount({ no: 9 })
    fireEvent.click(await view.findByRole('button', { name: '고치기' }))
    pick(view, 'before', [jpeg()])
    await waitFor(() => expect(view.container.querySelector('[data-pid="5"] .imp-card-refuse')?.textContent).toBe(text))
    expect(rows()).toEqual([['FL-04', text]])
  })

  it('쓰던 초안이 있으면 닫기에서 한 번 묻고, 없으면 묻지 않는다', async () => {
    const clean = mount({ no: 9 })
    fireEvent.click(await clean.view.findByRole('button', { name: '닫기' }))
    expect(clean.onClose).toHaveBeenCalledTimes(1)
    cleanup()
    const { view, onClose } = mount({ draft: DRAFT })
    fireEvent.change(view.getByLabelText('제목'), { target: { value: '합성 카드 새' } })
    fireEvent.click(view.getByRole('button', { name: '닫기' }))
    expect(onClose).not.toHaveBeenCalled()
    const confirm = document.querySelector('[data-key="improve_card_leave_confirm"]') as HTMLButtonElement
    expect(confirm.textContent).toContain('버리고 닫기')
    fireEvent.click(confirm)
    expect(onClose).toHaveBeenCalledTimes(1)
  })

  it('없는 카드(404 gone)는 서버 글로 경고(FL-03) 하나를 내고 창을 닫는다', async () => {
    route = (call) => (call.url.endsWith('/improve/cards/77') ? envelope(null, 404, { error: 'gone', message: '없는 카드입니다' }) : null)
    const { onClose } = mount({ no: 77 })
    await waitFor(() => expect(onClose).toHaveBeenCalledTimes(1))
    expect(rows()).toEqual([['FL-03', '없는 카드입니다']])
  })

  it('보기 전용(3D)은 쓰기 단추 없이 「개선 지도에서 열기」 만 그 카드 주소를 넘긴다', async () => {
    const onOpenMap = vi.fn<(link: MapLink) => void>()
    const { view } = mount({ no: 9, readOnly: true, onOpenMap })
    fireEvent.click(await view.findByRole('button', { name: '개선 지도에서 열기' }))
    expect(onOpenMap).toHaveBeenCalledWith({ floor: 'C1-2F', card: 9, range: null, cats: [] })
    for (const name of ['고치기', '숨기기']) expect(view.queryByRole('button', { name })).toBeNull()
  })

  it('숨기기는 한 번 누름 쓰기 — 답 카드로 창을 고치고 화면에 알린다', async () => {
    route = (call) =>
      call.method === 'POST' && call.url.endsWith('/hide')
        ? envelope({ card: cardOf(9, { hidden: { at: '2026-12-18T00:00:00Z' }, state: null, can: { ...ALL_CAN, edit: false, hide: false } }), ver: 8, notices: [note('IM-05', 'info', '숨겼습니다')], beside: null })
        : null
    const { view, onSaved } = mount({ no: 9 })
    fireEvent.click(await view.findByRole('button', { name: '숨기기' }))
    await waitFor(() => expect(view.getByText('숨긴 카드')).toBeTruthy())
    await act(() => Promise.resolve())
    expect([onSaved.mock.calls[0]?.[0].no, rows()]).toEqual([9, [['IM-05', '숨겼습니다']]])
    expect(Boolean(sent.find((call) => call.url.endsWith('/hide'))?.headers.get('Idempotency-Key'))).toBe(true)
  })
})
