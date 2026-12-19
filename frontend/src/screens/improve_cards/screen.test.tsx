// Purpose: 시험 — 카드 목록 화면: 표 칸 · 대표 미리보기(동시 2 · 503 한 번 다시), 빈 표 셋(없음 · 저장소 없음 · 데이터 Error) · 멈춤(끈 서버), 줄 누름 → 개선 지도 주소(숨긴 · 도면 밖 포함), 지도 가장자리에서 넘어온 찾기(번호 · 층 · 기간), 엑셀(서버 이름 저장 · 409 알림 · 다시 읽기 · 판 없음 잠김), 관리자만 「분류 목록」(저장 · 거부 알림과 그 줄 초점 · 409 다시 읽기) · 「숨긴 카드」.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AlertNote } from '../../api/types.ts'
import type { ImproveCan, ImproveCardsView, ImproveCategory, ImproveListRow } from '../../improve/types.ts'
import { PageConditionSlotContext } from '../../shell/slots.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { screenValues, writeScreenValue } from '../../state/screenValues.ts'
import ImproveCards from './index.tsx'
import { EMPTY, SCREEN } from './texts.ts'

const CATEGORIES: ImproveCategory[] = [
  { id: 1, name: '분류 1', letter: '1', order: 1, retired: false, color: 'blue' },
  { id: 2, name: '분류 2', letter: '2', order: 2, retired: false, color: 'rose' },
]
const USER: ImproveCan = { write: true, manage: false, categories: false, why: null }
const MANAGER: ImproveCan = { write: true, manage: true, categories: true, why: null }

function row(no: number, extra: Partial<ImproveListRow> = {}): ImproveListRow {
  return {
    no,
    title: `합성 카드 ${no}`,
    floor: 'C1-2F',
    floor_label: 'C1 2F',
    place: 'DEMO-EQP-01 곁',
    cat: 1,
    state: 'doing',
    before: '2026-12-01',
    after: null,
    author: 'DEMO 사용자 A',
    thumb: null,
    off_plan: null,
    hidden: false,
    mine: false,
    ...extra,
  }
}

function view(extra: Partial<ImproveCardsView> = {}): ImproveCardsView {
  return {
    filter: { from: '2026-11-18', to: '2026-12-18', floors: [], cats: [], state: null, q: '', hidden: false },
    rows: [row(3), row(7)],
    categories: CATEGORIES,
    store: { state: 'ready', error: null, next: null, why: null },
    can: USER,
    ver: 12,
    meta: { today: '2026-12-18', period: null, revision: null, source: null },
    ...extra,
  }
}

function answer(data: unknown, status = 200, extra: Record<string, unknown> = {}): Response {
  return new Response(JSON.stringify({ data, alerts: [], versions: {}, ...extra }), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

type Route = (url: URL, init: RequestInit | undefined) => Response | Promise<Response | null> | null
let routes: Route[] = []
let asked: { url: URL; init: RequestInit | undefined }[] = []

function serve(...more: Route[]) {
  routes = more
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: string, init?: RequestInit) => {
      const url = new URL(input, 'http://capa.test')
      asked.push({ url, init })
      for (const route of routes) {
        const got = await route(url, init)
        if (got) return got
      }
      return answer({}, 404, { error: 'not_found', message: '없음' })
    }),
  )
}

const cardsView = (data: () => ImproveCardsView): Route => (url) => (url.pathname === '/api/v1/views/improve_cards' ? answer(data()) : null)
const viewCalls = () => asked.filter((item) => item.url.pathname === '/api/v1/views/improve_cards')

let slot: HTMLElement
function mount(node: ReactNode = <ImproveCards />) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <PageConditionSlotContext.Provider value={slot}>{node}</PageConditionSlotContext.Provider>
    </QueryClientProvider>,
  )
}

const bodyRows = () => [...document.querySelectorAll<HTMLTableRowElement>('[data-testid="improve-cards"] tbody tr:not([aria-hidden])')]
const xlsxButton = () => document.querySelector<HTMLButtonElement>('[data-key="improve_cards_xlsx"]')
const categoriesButton = () => document.querySelector<HTMLButtonElement>('[data-key="improve_cards_categories"]')
/** 잠김 — 까닭 풍선이 있으면 초점을 받는 잠금(aria-disabled), 없으면 disabled(kit Button UI-INP-07). */
const locked = (button: HTMLButtonElement | null) => Boolean(button && (button.disabled || button.getAttribute('aria-disabled') === 'true'))
const alertCodes = () => alertsStore.getState().rows.map((item) => item.code)

let saved: string[] = []
let objectUrls = 0
beforeEach(() => {
  asked = []
  saved = []
  objectUrls = 0
  alertsStore.setState({ rows: [], toasts: [] })
  slot = document.createElement('div')
  document.body.append(slot)
  vi.spyOn(URL, 'createObjectURL').mockImplementation(() => {
    objectUrls += 1
    return `blob:capa-test-${objectUrls}`
  })
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined)
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    saved.push(this.download)
  })
  window.history.replaceState(null, '', '/improve_cards')
})

afterEach(() => {
  cleanup()
  slot.remove()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  screenValues.setState({ values: {} })
})

describe('카드 목록 표', () => {
  it('칸 열하나를 그리고 분류 칸에 색 열쇠 · 숨긴 줄 표지를 단다 — 표 막대 CSV 는 없다', async () => {
    serve(cardsView(() => view({ rows: [row(3), row(7, { cat: null, state: 'done', after: '2026-12-10', off_plan: 'floor_off' })] })))
    mount()
    await waitFor(() => expect(bodyRows()).toHaveLength(2))
    const head = [...document.querySelectorAll('[data-testid="improve-cards"] thead th')].map((cell) => cell.textContent?.trim())
    expect(head.join('|')).toContain('사진')
    for (const name of ['번호', '제목', '층', '자리', '분류', '상태', '전 날짜', '후 날짜', '쓴 사람', '도면 밖']) expect(head.join('|')).toContain(name)
    const [first, second] = bodyRows()
    expect(first?.textContent).toContain('1 분류 1')
    expect(first?.querySelector('[data-cat-color="blue"]')).not.toBeNull()
    expect(second?.textContent).toContain('분류 없음')
    expect(second?.textContent).toContain('완료')
    expect(second?.textContent).toContain('도면 밖')
    expect(document.querySelector('[data-testid="improve-cards"] [data-key$="_csv"]')).toBeNull()
    // 조건 칸은 사이드바 화면 칸 자리에 선다(관리자가 아니면 「숨긴 카드」 없음).
    expect(slot.querySelector('[data-slug="page_improve_range"]')).not.toBeNull()
    expect(slot.querySelector('[data-slug="page_improve_floors"]')).not.toBeNull()
    expect(slot.querySelector('[data-slug="page_improve_q"]')).not.toBeNull()
    expect(slot.querySelector('[data-slug="page_improve_hidden"]')).toBeNull()
    expect(categoriesButton()).toBeNull()
  })

  it('대표 미리보기 — 동시 두 장까지 받고, 503 은 한 번 다시 받아 그림을 세운다', async () => {
    let running = 0
    let most = 0
    const tries = new Map<string, number>()
    serve(cardsView(() => view({ rows: [1, 2, 3, 4].map((no) => row(no, { thumb: `/improve/photos/${no}/1.t.jpg` })) })), async (url) => {
      if (!url.pathname.startsWith('/api/v1/improve/photos/')) return null
      running += 1
      most = Math.max(most, running)
      const count = (tries.get(url.pathname) ?? 0) + 1
      tries.set(url.pathname, count)
      await new Promise((done) => setTimeout(done, 5))
      running -= 1
      if (url.pathname.includes('/2/') && count === 1) return new Response('', { status: 503, headers: { 'X-Capa-Api': '1', 'Retry-After': '0' } })
      return new Response(new Blob(['jpg']), { status: 200, headers: { 'Content-Type': 'image/jpeg', 'X-Capa-Api': '1' } })
    })
    mount()
    await waitFor(() => expect(document.querySelectorAll('[data-testid="improve-cards"] img.capa-cell-picture')).toHaveLength(4), { timeout: 3000 })
    expect(most).toBe(2)
    expect(tries.get('/api/v1/improve/photos/2/1.t.jpg')).toBe(2)
    expect(document.querySelector('img.capa-cell-picture')?.getAttribute('alt')).toBe('1 합성 카드 1')
    expect(alertCodes()).not.toContain('IM-09')
  })

  it('미리보기를 못 받으면 칸은 비고 IM-09 알림 하나다', async () => {
    serve(cardsView(() => view({ rows: [row(5, { thumb: '/improve/photos/5/1.t.jpg' }), row(6, { thumb: '/improve/photos/6/1.t.jpg' })] })), (url) =>
      url.pathname.startsWith('/api/v1/improve/photos/') ? answer({}, 404, { error: 'gone', message: '없음' }) : null,
    )
    mount()
    await waitFor(() => expect(alertCodes()).toContain('IM-09'))
    await waitFor(() => expect(asked.filter((item) => item.url.pathname.startsWith('/api/v1/improve/photos/'))).toHaveLength(2))
    expect(alertCodes().filter((code) => code === 'IM-09')).toHaveLength(1)
    expect(document.querySelector('img.capa-cell-picture')).toBeNull()
  })
})

describe('빈 표 셋', () => {
  it('조건에 맞는 카드가 없으면 「개선 카드 없음」 한 줄', async () => {
    serve(cardsView(() => view({ rows: [] })))
    mount()
    await waitFor(() => expect(document.querySelector('[data-testid="improve-cards-empty"]')?.textContent).toBe(EMPTY.none))
    expect(locked(xlsxButton())).toBe(false)
  })

  it('저장소가 없는 서버는 「개선 카드 저장소 없음」 · 엑셀 잠김(까닭 풍선)', async () => {
    serve(cardsView(() => view({ rows: [], store: { state: 'off', error: null, next: null, why: null }, can: { ...USER, write: false, why: '개선 카드 저장소가 없는 서버입니다' } })))
    mount()
    await waitFor(() => expect(document.querySelector('[data-testid="improve-cards-empty"]')?.textContent).toBe(EMPTY.off))
    expect(locked(xlsxButton())).toBe(true)
  })

  it('저장 자리가 정해지지 않은 서버는 표 자리에 「데이터 Error」 표지 · 엑셀 잠김', async () => {
    serve(cardsView(() => view({ rows: [], store: { state: 'unset', error: null, next: 'Alarm 확인 필요', why: '개선 카드 저장소 설정이 맞지 않습니다' } })))
    mount()
    await waitFor(() => expect(document.querySelector('[data-testid="improve-cards-mark"]')).not.toBeNull())
    expect(document.querySelector('[data-testid="improve-cards-mark"]')?.textContent).toContain('데이터 Error')
    expect(document.querySelector('[data-testid="improve-cards-mark"]')?.textContent).toContain('Alarm 확인 필요')
    expect(document.querySelector('[data-testid="improve-cards"] table')).toBeNull()
    expect(locked(xlsxButton())).toBe(true)
    // 까닭은 오류 사건 알림(UI-NTF-08).
    const alarm = alertsStore.getState().rows.find((item) => item.kind === 'event' && item.code === 'FL-04')
    expect([alarm?.short, alarm?.level]).toEqual(['개선 카드 저장소 설정이 맞지 않습니다', 'error'])
  })

  it('저장소를 읽지 못하면(판은 메모리에 남아도) 「데이터 Error」 표지 · 엑셀 잠김', async () => {
    serve(cardsView(() => view({ store: { state: 'ready', error: { code: 'store_down', mark: '데이터 Error' }, next: 'Alarm 확인 필요', why: '개선 카드 저장소가 지금 되지 않습니다 — 잠시 뒤 다시 시도하세요' } })))
    mount()
    await waitFor(() => expect(document.querySelector('[data-testid="improve-cards-mark"]')).not.toBeNull())
    expect(document.querySelector('[data-testid="improve-cards"] table')).toBeNull()
    expect(locked(xlsxButton())).toBe(true)
  })
})

describe('멈춤', () => {
  it('개선 카드를 끈 서버(404)는 서버 글을 멈춤 꼴로 그린다 — 사이드바 칸 · 알림 없이', async () => {
    serve((url) => (url.pathname === '/api/v1/views/improve_cards' ? answer(null, 404, { error: 'improve_off', message: '개선 카드를 끈 서버입니다' }) : null))
    mount()
    await waitFor(() => expect(document.querySelector('[data-key="unfinished_stop"]')?.textContent).toContain('개선 카드를 끈 서버입니다'))
    expect(document.querySelector('[data-key="unfinished_stop"]')?.textContent).toContain('HOME 으로')
    expect(xlsxButton()).toBeNull()
    expect(slot.querySelector('[data-slug]')).toBeNull()
    expect(alertsStore.getState().rows).toEqual([])
  })
})

describe('줄 누름 → 개선 지도', () => {
  it('그 층 · 그 카드로 간다 — 숨긴 카드 · 도면 밖 카드도 같은 길이고, 서버 기본 범위는 싣지 않는다', async () => {
    serve(cardsView(() => view({ rows: [row(9, { off_plan: 'floor_off' }), row(4, { hidden: true, floor: 'C2-3F', floor_label: 'C2 3F' })] })))
    mount()
    await waitFor(() => expect(bodyRows()).toHaveLength(2))
    fireEvent.click(bodyRows()[0]!.querySelectorAll('td')[2]!)
    expect(window.location.pathname + window.location.search).toMatch(/floor=C1-2F/)
    expect(window.location.search).toContain('card=9')
    expect(window.location.search).not.toContain('from=')
    window.history.replaceState(null, '', '/improve_cards')
    fireEvent.click(bodyRows()[1]!.querySelectorAll('td')[2]!)
    expect(window.location.search).toContain('floor=C2-3F')
    expect(window.location.search).toContain('card=4')
  })

  it('고른 범위 · 분류를 함께 싣는다', async () => {
    writeScreenValue(SCREEN, 'filter', { range: { start: '2026-10-01', end: '2026-10-31' }, all: false, floors: [], cats: [2, null], state: null, q: '', hidden: false })
    serve(cardsView(() => view()))
    mount()
    await waitFor(() => expect(bodyRows()).toHaveLength(2))
    expect(viewCalls()[0]?.url.search).toBe('?from=2026-10-01&to=2026-10-31&cats=2&cats=none')
    fireEvent.click(bodyRows()[0]!.querySelectorAll('td')[2]!)
    expect(window.location.search).toContain('from=2026-10-01')
    expect(window.location.search).toContain('to=2026-10-31')
    expect(decodeURIComponent(window.location.search)).toContain('cats=2,none')
  })
})

describe('지도 가장자리에서 넘어옴', () => {
  it('찾기 = 「#번호」(그 카드만) · 층 · 기간으로 서고 주소에서 네 낱말을 걷는다 — 분류 · 상태는 처음 값', async () => {
    writeScreenValue(SCREEN, 'filter', { range: null, all: true, floors: ['C2-3F'], cats: [2], state: 'done', q: '배관', hidden: false })
    window.history.replaceState(null, '', '/improve_cards?find=11&floor=C1-2F&from=2026-11-18&to=2026-12-18&tab=x')
    serve(cardsView(() => view({ rows: [row(11)] })))
    mount()
    await waitFor(() => expect(viewCalls().at(-1)?.url.search).toBe('?from=2026-11-18&to=2026-12-18&floor=C1-2F&q=%2311'))
    expect(window.location.search).toBe('?tab=x')
    await waitFor(() => expect(bodyRows()).toHaveLength(1))
    const words = slot.querySelector<HTMLInputElement>('[data-slug="page_improve_q"] input')
    expect(words?.value).toBe('#11')
  })

  it('번호가 틀린 주소는 조건을 바꾸지 않고 걷지도 않는다', async () => {
    window.history.replaceState(null, '', '/improve_cards?find=0&floor=C1-2F')
    serve(cardsView(() => view()))
    mount()
    await waitFor(() => expect(bodyRows()).toHaveLength(2))
    expect(viewCalls().every((call) => call.url.search === '')).toBe(true)
    expect(window.location.search).toBe('?find=0&floor=C1-2F')
  })
})

describe('엑셀', () => {
  it('지금 질의 + 판으로 받아 서버 이름으로 저장한다', async () => {
    serve(cardsView(() => view()), (url) =>
      url.pathname === '/api/v1/improve/cards.xlsx'
        ? new Response(new Blob(['xlsx']), {
            status: 200,
            headers: { 'X-Capa-Api': '1', 'Content-Disposition': 'attachment; filename="improve_cards_20261218.xlsx"' },
          })
        : null,
    )
    mount()
    await waitFor(() => expect(locked(xlsxButton())).toBe(false))
    await act(async () => {
      fireEvent.click(xlsxButton()!)
    })
    await waitFor(() => expect(saved).toEqual(['improve_cards_20261218.xlsx']))
    const sent = asked.find((item) => item.url.pathname === '/api/v1/improve/cards.xlsx')
    expect(sent?.url.searchParams.get('v')).toBe('12')
  })

  it('그 사이 카드가 바뀌면(409) 서버 알림(IM-07)을 내고 목록을 다시 읽는다 — 파일은 없다', async () => {
    const stale: AlertNote = { id: 'improve-stale', code: 'IM-07', kind: 'event', level: 'check', short: '그 사이 바뀌었습니다', full: '그 사이 바뀌었습니다' }
    serve(cardsView(() => view()), (url) =>
      url.pathname === '/api/v1/improve/cards.xlsx' ? answer({ notices: [stale] }, 409, { error: 'stale', message: '그 사이 바뀌었습니다' }) : null,
    )
    mount()
    await waitFor(() => expect(locked(xlsxButton())).toBe(false))
    const before = viewCalls().length
    await act(async () => {
      fireEvent.click(xlsxButton()!)
    })
    await waitFor(() => expect(alertCodes()).toContain('IM-07'))
    await waitFor(() => expect(viewCalls().length).toBeGreaterThan(before))
    expect(saved).toEqual([])
  })

  it('판이 없으면(ver null) 잠그고 서버 까닭을 풍선에 단다', async () => {
    serve(cardsView(() => view({ ver: null, can: { ...USER, why: '개선 카드를 아직 읽지 못했습니다' } })))
    mount()
    await waitFor(() => expect(bodyRows()).toHaveLength(2))
    // 까닭이 있는 잠금만 초점을 받는다(aria-disabled) — 풍선이 그 글을 연다.
    expect(xlsxButton()?.getAttribute('aria-disabled')).toBe('true')
  })
})

describe('관리자 몫', () => {
  const book = (rev: number, items = CATEGORIES) => ({ rev, items, can: { edit: true } })

  it('「숨긴 카드」 는 관리자에게만 서고, 켜면 숨긴 카드만 묻는다(hidden=1)', async () => {
    serve(cardsView(() => view({ can: MANAGER })))
    mount()
    await waitFor(() => expect(slot.querySelector('[data-slug="page_improve_hidden"]')).not.toBeNull())
    const toggle = slot.querySelector<HTMLInputElement>('[data-slug="page_improve_hidden"] input, [data-slug="page_improve_hidden"] [role="switch"]')!
    await act(async () => {
      fireEvent.click(toggle)
    })
    await waitFor(() => expect(viewCalls().some((item) => item.url.searchParams.get('hidden') === '1')).toBe(true))
  })

  it('「분류 목록」 — 고친 줄을 판과 함께 저장하고 창을 닫는다', async () => {
    const puts: unknown[] = []
    serve(cardsView(() => view({ can: MANAGER })), (url, init) => {
      if (url.pathname !== '/api/v1/improve/categories') return null
      if (init?.method === 'PUT') {
        puts.push(JSON.parse(String(init.body)))
        return answer({ categories: book(5) })
      }
      return answer(book(4))
    })
    mount()
    await waitFor(() => expect(categoriesButton()).not.toBeNull())
    await act(async () => {
      fireEvent.click(categoriesButton()!)
    })
    const apply = () => document.querySelector<HTMLButtonElement>('[data-key="improve_categories_apply"]')!
    await waitFor(() => expect(document.querySelector('[data-key="improve_category_0_name"]')).not.toBeNull())
    expect(locked(apply())).toBe(true)
    fireEvent.change(document.querySelector('[data-key="improve_category_0_name"]')!, { target: { value: '분류 1 고침' } })
    expect(locked(apply())).toBe(false)
    await act(async () => {
      fireEvent.click(apply())
    })
    await waitFor(() => expect(puts).toHaveLength(1))
    expect(puts[0]).toEqual({
      rev: 4,
      items: [
        { id: 1, name: '분류 1 고침', letter: '1', retired: false },
        { id: 2, name: '분류 2', letter: '2', retired: false },
      ],
    })
    await waitFor(() => expect(document.querySelector('[data-testid="improve-categories-window"]')).toBeNull())
  })

  it('거부는 알림창에 내고 그 줄 칸에 초점을 둔다 · 판이 어긋나면(409) 창을 다시 읽는다', async () => {
    let gets = 0
    let puts = 0
    const conflict: AlertNote = { id: 'improve-categories-stale', code: 'IM-07', kind: 'event', level: 'check', short: '그 사이 바뀌었습니다', full: '그 사이 바뀌었습니다' }
    serve(cardsView(() => view({ can: MANAGER })), (url, init) => {
      if (url.pathname !== '/api/v1/improve/categories') return null
      if (init?.method === 'PUT') {
        puts += 1
        if (puts === 1)
          return answer({
            refusal: { code: 'letter_needed', text: '글자는 한 자입니다' },
            notices: [{ id: 'improve-refused', code: 'FL-04', kind: 'event', level: 'error', short: '글자는 한 자입니다', full: '글자는 한 자입니다' }],
            beside: { kind: 'error', text: '글자는 한 자입니다', field: 'letter', index: 1 },
          })
        return answer({ notices: [conflict] }, 409, { error: 'conflict', message: '그 사이 바뀌었습니다' })
      }
      gets += 1
      return answer(book(gets))
    })
    mount()
    await waitFor(() => expect(categoriesButton()).not.toBeNull())
    await act(async () => {
      fireEvent.click(categoriesButton()!)
    })
    await waitFor(() => expect(document.querySelector('[data-key="improve_category_1_letter"]')).not.toBeNull())
    fireEvent.change(document.querySelector('[data-key="improve_category_1_name"]')!, { target: { value: '분류 2 고침' } })
    const apply = () => document.querySelector<HTMLButtonElement>('[data-key="improve_categories_apply"]')!
    await act(async () => {
      fireEvent.click(apply())
    })
    await waitFor(() => expect(alertCodes()).toContain('FL-04'))
    expect(alertsStore.getState().rows.map((item) => item.full)).toContain('글자는 한 자입니다')
    expect(document.activeElement).toBe(document.querySelector('[data-key="improve_category_1_letter"]'))
    await act(async () => {
      fireEvent.click(apply())
    })
    await waitFor(() => expect(alertCodes()).toContain('IM-07'))
    await waitFor(() => expect(gets).toBe(2))
    expect(document.querySelector('[data-testid="improve-categories-window"]')).not.toBeNull()
  })
})
