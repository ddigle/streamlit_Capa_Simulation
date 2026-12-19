// Purpose: 시험 — 개선 보고 화면: 작업 줄(칠한 「PDF · 인쇄」 하나 · 「메일 글 복사」 · 「엑셀」) · 줄인 A4 미리 보기(쪽 셋 · 표 없음) · 사이드바 조건 셋(층은 답 floor_list 로 여럿 고름),
// 인쇄(일시 사진이 남으면 찍지 않고 IM-09 장 수 · 없는 사진은 마크로 찍고 IM-10 장 수 · 머리 띠 Print 도 같은 인쇄), 메일 글(복사되면 「복사함」 · 막히면 고른 읽기 전용 칸), 엑셀(같은 질의 + v · 409 알림 · 다시 읽기),
// 저장소 못 읽음(「데이터 Error」 · 단추 잠김) · 끈 서버 멈춤 · 글 못 읽은 카드(IM-08 한 줄), 엑셀은 보이는 보고의 질의, 쪽 재기 실패는 다시 누르면 다시 잼,
// 머리 띠 Print 는 읽는 중이면 알림 한 줄 · 멈춤 화면이면 갈고리 없음.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AlertNote } from '../../api/types.ts'
import type { ImproveCategory, ImproveReportCard, ImproveReportLine, ImproveReportView } from '../../improve/types.ts'
import { runScreenPrint } from '../../shell/printHook.ts'
import { PageConditionSlotContext } from '../../shell/slots.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { screenValues } from '../../state/screenValues.ts'
import { measureReport } from './frame.ts'
import ImproveReport from './index.tsx'
import { ACTION, NOTICE, SCREEN, SHEET } from './texts.ts'

const printed: Document[] = []
const printCalls = vi.fn<() => void>()
vi.mock('./frame.ts', async () => {
  const sheet = await import('./sheet.ts')
  return {
    measureReport: vi.fn<(sections: Parameters<typeof sheet.measureSections>[1], input: Parameters<typeof sheet.measureSections>[2]) => Promise<ReturnType<typeof sheet.measureSections>>>(async (sections, input) =>
      sheet.measureSections(document, sections, input),
    ),
    printReport: vi.fn<(build: (doc: Document) => void) => Promise<'printed' | 'failed'>>(async (build) => {
      printCalls()
      const doc = document.implementation.createHTMLDocument('print')
      build(doc)
      printed.push(doc)
      return 'printed' as const
    }),
  }
})
vi.mock('./photos.ts', async (load) => ({ ...(await load<typeof import('./photos.ts')>()), decodes: vi.fn<(url: string) => Promise<boolean>>(async () => true) }))

const CATEGORIES: ImproveCategory[] = [
  { id: 1, name: '분류 1', letter: '1', order: 1, retired: false, color: 'blue' },
  { id: 2, name: '분류 2', letter: '2', order: 2, retired: false, color: 'rose' },
]

function line(no: number, extra: Partial<ImproveReportLine> = {}): ImproveReportLine {
  return { no, title: `합성 카드 ${no}`, floor: 'C1-2F', floor_label: 'C1 2F', place: 'DEMO-EQP-01 곁', cat: 1, state: 'done', before: '2026-11-20', after: '2026-12-05', author: 'DEMO 사용자 A', ...extra }
}

function card(no: number, extra: Partial<ImproveReportCard> = {}): ImproveReportCard {
  return { ...line(no), text: '합성 글', cover: { before: `/improve/photos/${no}/1.t.jpg`, after: `/improve/photos/${no}/2.t.jpg` }, ...extra }
}

function view(extra: Partial<ImproveReportView> = {}): ImproveReportView {
  return {
    range: { from: '2026-11-18', to: '2026-12-18', view_day: '2026-12-18', made: '2026-12-18' },
    filter: { floors: [], cats: [], head: '공식 배치 · 층 모두' },
    tally: { total: 3, done: 2, doing: 1, started: 2, by_floor: [{ floor: 'C1-2F', label: 'C1 2F', count: 3 }], by_cat: [{ cat: 1, count: 3 }] },
    sketches: [],
    done: [card(3), card(5)],
    doing: [line(7, { state: 'doing', after: null })],
    listed: [line(3), line(5), line(7, { state: 'doing', after: null })],
    unreadable: [],
    mail: '개선 보고 26.11.18 ~ 26.12.18 (공식 배치 · 층 모두)\r\n자세한 내용은 붙임 PDF',
    categories: CATEGORIES,
    store: { state: 'ready', error: null, next: null, why: null },
    ver: 12,
    floor_list: [
      { floor: 'C1-1F', label: 'C1 1F' },
      { floor: 'C1-2F', label: 'C1 2F' },
    ],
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

const jpg = () => new Response(new Blob(['jpg']), { status: 200, headers: { 'Content-Type': 'image/jpeg', 'X-Capa-Api': '1' } })

type Route = (url: URL) => Response | Promise<Response | null> | null
let routes: Route[] = []
let asked: URL[] = []

function serve(...more: Route[]) {
  routes = more
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: string) => {
      const url = new URL(input, 'http://capa.test')
      asked.push(url)
      for (const route of routes) {
        const got = await route(url)
        if (got) return got
      }
      return answer({}, 404, { error: 'not_found', message: '없음' })
    }),
  )
}

const reportView = (data: () => ImproveReportView): Route => (url) => (url.pathname === '/api/v1/views/improve_report' ? answer(data()) : null)
const photosOk: Route = (url) => (url.pathname.startsWith('/api/v1/improve/photos/') ? jpg() : null)
const viewCalls = () => asked.filter((url) => url.pathname === '/api/v1/views/improve_report')

let slot: HTMLElement
function mount() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <PageConditionSlotContext.Provider value={slot}>
        <ImproveReport />
      </PageConditionSlotContext.Provider>
    </QueryClientProvider>,
  )
}

const button = (key: string) => document.querySelector<HTMLButtonElement>(`[data-key="${key}"]`)
const locked = (node: HTMLButtonElement | null) => Boolean(node && (node.disabled || node.getAttribute('aria-disabled') === 'true'))
const preview = () => document.querySelector('[data-testid="improve-report-preview"]')?.shadowRoot ?? null
const alerts = () => alertsStore.getState().rows

let objectUrls = 0
let saved: string[] = []
beforeEach(() => {
  asked = []
  saved = []
  printed.length = 0
  printCalls.mockClear()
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
  window.history.replaceState(null, '', '/improve_report')
})

afterEach(() => {
  cleanup()
  slot.remove()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  screenValues.setState({ values: {} })
})

describe('틀', () => {
  it('탭 줄 바로 아래 작업 줄 — 칠한 「PDF · 인쇄」 하나 → 「메일 글 복사」 → 「엑셀」, 그 아래 줄인 A4 미리 보기(쪽 셋 · 표 없음) · 조건 셋은 사이드바', async () => {
    serve(reportView(() => view()), photosOk)
    mount()
    await waitFor(() => expect(preview()?.querySelectorAll('.rp-page')).toHaveLength(3))
    const root = document.querySelector('[data-testid="improve-report"]')
    expect(root?.firstElementChild?.getAttribute('data-key')).toBe('improve_report_actions')
    const keys = [...(root?.firstElementChild?.querySelectorAll('[data-key^="improve_report_"]') ?? [])].map((node) => node.getAttribute('data-key'))
    expect(keys).toEqual(['improve_report_print', 'improve_report_mail', 'improve_report_xlsx'])
    expect(button('improve_report_print')?.getAttribute('data-kind')).toBe('primary')
    expect([button('improve_report_mail')?.getAttribute('data-kind'), button('improve_report_xlsx')?.getAttribute('data-kind')]).not.toContain('primary')
    expect([...(preview()?.querySelectorAll('.rp-page') ?? [])].map((page) => page.getAttribute('data-section'))).toEqual(['summary', 'done', 'lists'])
    expect(preview()?.querySelector('table')).toBeNull()
    const shadow = preview()
    const css = [...(shadow?.adoptedStyleSheets ?? []).flatMap((sheet) => [...sheet.cssRules].map((rule) => rule.cssText)), shadow?.querySelector('style')?.textContent ?? '']
    expect(css.join('\n')).toContain('.rp-page')
    expect(slot.querySelector('[data-slug="page_improve_report_range"]')).not.toBeNull()
    expect(slot.querySelector('[data-slug="page_improve_report_floors"]')).not.toBeNull()
    expect(slot.querySelector('[data-slug="page_improve_cats"]')).not.toBeNull()
    expect(viewCalls()[0]?.search).toBe('')
  })

  it('층 — 답 floor_list 로 여럿 고르고 「적용」 하면 floor 낱말을 되풀이해 다시 읽는다', async () => {
    serve(reportView(() => view()), photosOk)
    mount()
    await waitFor(() => expect(preview()?.querySelectorAll('.rp-page')).toHaveLength(3))
    fireEvent.click(slot.querySelector('[data-key="sidebar_page_improve_report_floors_field"]') as HTMLElement)
    const dialog = await waitFor(() => {
      const found = document.querySelector('[data-testid="improve-report-floors-window"]')
      if (!found) throw new Error('window')
      return found
    })
    fireEvent.click(dialog.querySelector('[data-key="C1-1F"]') as HTMLElement)
    fireEvent.click(dialog.querySelector('[data-key="C1-2F"]') as HTMLElement)
    fireEvent.click(document.querySelector('[data-key="improve_report_floors_apply"]') as HTMLElement)
    await waitFor(() => expect(viewCalls().at(-1)?.searchParams.getAll('floor')).toEqual(['C1-1F', 'C1-2F']))
    expect(slot.querySelector('[data-slug="page_improve_report_floors"] .capa-condition-value')?.textContent).toBe('2개')
  })
})

describe('인쇄', () => {
  it('일시 실패 사진이 남으면 한 번 더 받고도 남을 때 찍지 않는다 — IM-09 에 장 수', async () => {
    serve(reportView(() => view()), (url) =>
      url.pathname.startsWith('/api/v1/improve/photos/5/') ? new Response('', { status: 503, headers: { 'X-Capa-Api': '1', 'Retry-After': '0' } }) : photosOk(url),
    )
    mount()
    await waitFor(() => expect(locked(button('improve_report_print'))).toBe(false))
    fireEvent.click(button('improve_report_print') as HTMLButtonElement)
    await waitFor(() => expect(alerts().map((row) => row.code)).toContain('IM-09'), { timeout: 5000 })
    expect(alerts().find((row) => row.code === 'IM-09')?.short).toBe(NOTICE.later(2))
    expect(printCalls).not.toHaveBeenCalled()
    // 처음 받기 둘(503 · 다시) + 인쇄 전 한 번 더(503 · 다시) — 장마다 네 번.
    expect(asked.filter((url) => url.pathname === '/api/v1/improve/photos/5/1.t.jpg')).toHaveLength(4)
  })

  it('없는 사진(404)은 「사진 못 읽음」 마크로 찍고 IM-10 에 장 수 · 머리 띠 Print 도 같은 보고 인쇄', async () => {
    serve(reportView(() => view()), (url) => (url.pathname === '/api/v1/improve/photos/3/1.t.jpg' ? answer({}, 404, { error: 'gone', message: '없음' }) : photosOk(url)))
    mount()
    await waitFor(() => expect(locked(button('improve_report_print'))).toBe(false))
    fireEvent.click(button('improve_report_print') as HTMLButtonElement)
    await waitFor(() => expect(printCalls).toHaveBeenCalledTimes(1))
    const doc = printed[0]
    expect(doc?.querySelectorAll('.rp-page')).toHaveLength(3)
    expect([...(doc?.querySelectorAll('.rp-photo-box[data-mark="missing"]') ?? [])].map((box) => box.textContent)).toEqual([SHEET.photoMissing])
    expect(doc?.querySelectorAll('.rp-photo-box img')).toHaveLength(3)
    await waitFor(() => expect(alerts().find((row) => row.code === 'IM-10')?.short).toBe(NOTICE.missing(1)))
    await waitFor(() => expect(locked(button('improve_report_print'))).toBe(false))
    await waitFor(() => expect(button('improve_report_print')?.getAttribute('data-busy')).toBeNull())
    let ran = false
    act(() => {
      ran = runScreenPrint(SCREEN)
    })
    expect(ran).toBe(true)
    await waitFor(() => expect(printCalls).toHaveBeenCalledTimes(2))
    cleanup()
    expect(runScreenPrint(SCREEN)).toBe(false)
  })
})

describe('쪽 재기 실패 · 머리 띠 Print', () => {
  it('재기가 실패하면 그 보고 자리는 「데이터 Error」 이고 인쇄는 잠그지 않는다 — 누르면 다시 재고 찍는다', async () => {
    vi.mocked(measureReport).mockRejectedValueOnce(new Error('틀 마감'))
    serve(reportView(() => view()), photosOk)
    mount()
    await waitFor(() => expect(document.querySelector('[data-testid="improve-report-mark"]')).not.toBeNull())
    expect(alerts().find((row) => row.code === 'FL-04')?.short).toBe(NOTICE.printFailed)
    expect(locked(button('improve_report_print'))).toBe(false)
    fireEvent.click(button('improve_report_print') as HTMLButtonElement)
    await waitFor(() => expect(printCalls).toHaveBeenCalledTimes(1))
    expect(printed[0]?.querySelectorAll('.rp-page')).toHaveLength(3)
    await waitFor(() => expect(preview()?.querySelectorAll('.rp-page')).toHaveLength(3))
    expect(document.querySelector('[data-testid="improve-report-mark"]')).toBeNull()
  })

  it('보고를 받기 전 머리 띠 Print 는 찍지 않고 알림 한 줄, 끈 서버 멈춤 화면은 갈고리를 걸지 않는다', async () => {
    let release: (() => void) | null = null
    serve((url) => (url.pathname === '/api/v1/views/improve_report' ? new Promise<Response>((resolve) => (release = () => resolve(answer(view())))) : null), photosOk)
    mount()
    await waitFor(() => expect(viewCalls()).toHaveLength(1))
    let ran = false
    act(() => {
      ran = runScreenPrint(SCREEN)
    })
    expect(ran).toBe(true)
    expect(printCalls).not.toHaveBeenCalled()
    expect(alerts().map((row) => row.short)).toEqual([NOTICE.reading])
    act(() => release?.())
    await waitFor(() => expect(preview()?.querySelectorAll('.rp-page')).toHaveLength(3))
    cleanup()
    serve((url) => (url.pathname === '/api/v1/views/improve_report' ? answer(null, 404, { error: 'improve_off', message: '개선 카드를 쓰지 않는 서버입니다' }) : null))
    mount()
    await waitFor(() => expect(document.querySelector('[data-key="unfinished_stop"]')).not.toBeNull())
    expect(runScreenPrint(SCREEN)).toBe(false)
  })

  it('보고를 한 번도 받지 못한 채(「데이터 Error」) 누른 머리 띠 Print 는 읽는 중이 아니라 못 읽음 한 줄이다', async () => {
    serve((url) => (url.pathname === '/api/v1/views/improve_report' ? answer(null, 500, { error: 'internal', message: '합성 실패' }) : null))
    mount()
    await waitFor(() => expect(document.querySelector('[data-testid="improve-report-mark"]')).not.toBeNull())
    act(() => void runScreenPrint(SCREEN))
    expect(printCalls).not.toHaveBeenCalled()
    expect(alerts().map((row) => row.short)).toContain(NOTICE.unread)
    expect(alerts().map((row) => row.short)).not.toContain(NOTICE.reading)
  })
})

describe('메일 글 · 엑셀', () => {
  it('복사되면 단추 글이 잠깐 「복사함」 — 글은 서버 메일 글 그대로(CRLF)', async () => {
    const writeText = vi.fn<(text: string) => Promise<void>>(async () => undefined)
    vi.stubGlobal('isSecureContext', true)
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true })
    serve(reportView(() => view()), photosOk)
    mount()
    await waitFor(() => expect(locked(button('improve_report_mail'))).toBe(false))
    fireEvent.click(button('improve_report_mail') as HTMLButtonElement)
    await waitFor(() => expect(button('improve_report_mail')?.textContent).toContain(ACTION.copied))
    expect(writeText).toHaveBeenCalledWith(view().mail)
    expect(document.querySelector('[data-testid="improve-report-mail-window"]')).toBeNull()
  })

  it('복사가 막히면 글을 고른 읽기 전용 칸을 편다(UI-NTF-04)', async () => {
    vi.stubGlobal('isSecureContext', false)
    serve(reportView(() => view()), photosOk)
    mount()
    await waitFor(() => expect(locked(button('improve_report_mail'))).toBe(false))
    fireEvent.click(button('improve_report_mail') as HTMLButtonElement)
    const area = await waitFor(() => {
      const found = document.querySelector<HTMLTextAreaElement>('[data-testid="improve-report-mail-area"]')
      if (!found) throw new Error('area')
      return found
    })
    expect([area.readOnly, area.value]).toEqual([true, view().mail])
    expect(button('improve_report_mail')?.textContent).toContain(ACTION.mail)
  })

  it('엑셀 — 같은 질의 + v 로 받아 서버 이름으로 저장, 409 는 서버 알림(IM-07) · 보고를 다시 읽는다', async () => {
    const stale: AlertNote = { id: 'improve-stale', code: 'IM-07', kind: 'event', level: 'check', short: '그 사이 바뀌었습니다', full: '그 사이 바뀌었습니다' }
    let conflict = true
    serve(reportView(() => view()), photosOk, (url) => {
      if (url.pathname !== '/api/v1/improve/report.xlsx') return null
      if (conflict) return answer({ notices: [stale] }, 409, { error: 'stale', message: '그 사이 바뀌었습니다' })
      return new Response(new Blob(['xlsx']), { status: 200, headers: { 'X-Capa-Api': '1', 'Content-Disposition': 'attachment; filename="improve_report_20261218.xlsx"' } })
    })
    mount()
    await waitFor(() => expect(locked(button('improve_report_xlsx'))).toBe(false))
    const before = viewCalls().length
    fireEvent.click(button('improve_report_xlsx') as HTMLButtonElement)
    await waitFor(() => expect(alerts().map((row) => row.code)).toContain('IM-07'))
    await waitFor(() => expect(viewCalls().length).toBeGreaterThan(before))
    expect(saved).toEqual([])
    conflict = false
    fireEvent.click(button('improve_report_xlsx') as HTMLButtonElement)
    await waitFor(() => expect(saved).toEqual(['improve_report_20261218.xlsx']))
    const xlsx = asked.filter((url) => url.pathname === '/api/v1/improve/report.xlsx')
    expect(xlsx.at(-1)?.searchParams.get('v')).toBe('12')
  })

  it('엑셀은 보이는 보고를 지은 질의로 받는다 — 층을 바꾼 뒤 새 답이 오기 전에 눌러도 미리 보기 · 메일 글과 같은 조건', async () => {
    const held: (() => void)[] = []
    serve(
      (url) => {
        if (url.pathname !== '/api/v1/views/improve_report') return null
        if (!url.searchParams.has('floor')) return answer(view())
        return new Promise<Response>((resolve) => held.push(() => resolve(answer(view({ ver: 13 })))))
      },
      photosOk,
      (url) =>
        url.pathname === '/api/v1/improve/report.xlsx'
          ? new Response(new Blob(['xlsx']), { status: 200, headers: { 'X-Capa-Api': '1', 'Content-Disposition': 'attachment; filename="improve_report_20261218.xlsx"' } })
          : null,
    )
    mount()
    await waitFor(() => expect(preview()?.querySelectorAll('.rp-page')).toHaveLength(3))
    fireEvent.click(slot.querySelector('[data-key="sidebar_page_improve_report_floors_field"]') as HTMLElement)
    const dialog = await waitFor(() => {
      const found = document.querySelector('[data-testid="improve-report-floors-window"]')
      if (!found) throw new Error('window')
      return found
    })
    fireEvent.click(dialog.querySelector('[data-key="C1-1F"]') as HTMLElement)
    fireEvent.click(document.querySelector('[data-key="improve_report_floors_apply"]') as HTMLElement)
    await waitFor(() => expect(viewCalls().at(-1)?.searchParams.getAll('floor')).toEqual(['C1-1F']))
    fireEvent.click(button('improve_report_xlsx') as HTMLButtonElement)
    await waitFor(() => expect(saved).toEqual(['improve_report_20261218.xlsx']))
    const first = asked.filter((url) => url.pathname === '/api/v1/improve/report.xlsx').at(-1)
    expect([first?.searchParams.getAll('floor'), first?.searchParams.get('v')]).toEqual([[], '12'])
    act(() => held.shift()?.())
    await waitFor(() => expect(button('improve_report_xlsx')?.getAttribute('data-busy')).toBeNull())
    await waitFor(() => expect(document.querySelector('.imr-body')?.getAttribute('data-stale')).toBeNull())
    fireEvent.click(button('improve_report_xlsx') as HTMLButtonElement)
    await waitFor(() => expect(saved).toHaveLength(2))
    const next = asked.filter((url) => url.pathname === '/api/v1/improve/report.xlsx').at(-1)
    expect([next?.searchParams.getAll('floor'), next?.searchParams.get('v')]).toEqual([['C1-1F'], '13'])
  })
})

describe('멈춤 · 표지', () => {
  it('저장소를 못 읽으면 「데이터 Error」 표지 · 세 단추 잠김(까닭 풍선)', async () => {
    serve(reportView(() => view({ store: { state: 'ready', error: { code: 'unreadable', mark: '데이터 Error' }, next: 'Alarm 확인 필요', why: '개선 카드 저장소를 읽지 못했습니다' }, ver: null })))
    mount()
    await waitFor(() => expect(document.querySelector('[data-testid="improve-report-mark"]')).not.toBeNull())
    for (const key of ['improve_report_print', 'improve_report_mail', 'improve_report_xlsx']) expect(locked(button(key))).toBe(true)
    expect(document.querySelector('[data-testid="improve-report-preview"]')).toBeNull()
  })

  it('끈 서버(404 improve_off)는 멈춤 글 + 「HOME 으로」', async () => {
    serve((url) => (url.pathname === '/api/v1/views/improve_report' ? answer(null, 404, { error: 'improve_off', message: '개선 카드를 쓰지 않는 서버입니다' }) : null))
    mount()
    await waitFor(() => expect(document.querySelector('[data-key="unfinished_stop"]')?.textContent).toContain('개선 카드를 쓰지 않는 서버입니다'))
    expect(button('improve_report_print')).toBeNull()
  })

  it('글을 못 읽은 카드 — 쪽에 「글 못 읽음」 표지, IM-08 은 같은 보고면 한 줄', async () => {
    serve(reportView(() => view({ done: [card(3, { text: null }), card(5)], unreadable: [3] })), photosOk)
    const first = mount()
    await waitFor(() => expect(preview()?.querySelector('.rp-card-mark')?.textContent).toBe(SHEET.textMissing))
    await waitFor(() => expect(alerts().filter((row) => row.code === 'IM-08')).toHaveLength(1))
    expect(alerts().find((row) => row.code === 'IM-08')?.short).toBe(NOTICE.unreadable(1))
    first.rerender(
      <QueryClientProvider client={new QueryClient()}>
        <PageConditionSlotContext.Provider value={slot}>
          <ImproveReport />
        </PageConditionSlotContext.Provider>
      </QueryClientProvider>,
    )
    await waitFor(() => expect(preview()?.querySelector('.rp-card-mark')).not.toBeNull())
    expect(alerts().filter((row) => row.code === 'IM-08')).toHaveLength(1)
  })
})
