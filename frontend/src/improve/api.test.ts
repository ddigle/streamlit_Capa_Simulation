// Purpose: 시험 — 개선 카드 창구 부르기의 경로 · 방법 · 머리 꼴(사진 올리기 octet-stream · 나눔 자리 · 열쇠), 사진 받기의 동시 2장 · 503 한 번 다시 · 걷기 · 못 받은 까닭(없음 · 일시), 엑셀(목록 · 보고) 409 를 본다.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client.ts'
import {
  createCard,
  downloadCardsXlsx,
  downloadReportXlsx,
  editCard,
  fetchPhoto,
  hideCard,
  loadPhoto,
  PHOTO_PARALLEL,
  purgeCard,
  readAround,
  readCard,
  readCards,
  readCategories,
  readMapFab,
  readMapFloor,
  readPurgePreview,
  readReport,
  removePhoto,
  restoreCard,
  restorePhoto,
  saveCategories,
  uploadPhoto,
} from './api.ts'
import { SPLIT_HEADER } from './photoPrep.ts'

const API = { 'X-Capa-Api': '1', 'Content-Type': 'application/json' }
const ok = (data: unknown = {}) => new Response(JSON.stringify({ data, alerts: [], versions: {} }), { headers: API })

type Call = { url: string; method: string; headers: Record<string, string>; body: BodyInit | null | undefined }
let calls: Call[] = []

function serve(answer: (call: Call) => Response | Promise<Response>) {
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>(async (input, init) => {
      const call = {
        url: typeof input === 'string' ? input : input instanceof URL ? input.href : input.url,
        method: init?.method ?? 'GET',
        headers: Object.fromEntries(Object.entries((init?.headers ?? {}) as Record<string, string>).map(([name, value]) => [name.toLowerCase(), value])),
        body: init?.body,
      }
      calls.push(call)
      return answer(call)
    }),
  )
}

beforeEach(() => {
  calls = []
  vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:demo')
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('경로 · 방법', () => {
  it('읽기는 GET 이고 거절도 봉투로 받는다', async () => {
    serve(() => new Response(JSON.stringify({ data: null, error: 'unfinished_hidden', message: 'DEMO' }), { status: 403, headers: API }))
    const answer = await readCard(12)
    expect(answer).toMatchObject({ ok: false, status: 403, code: 'unfinished_hidden' })
    serve(() => ok())
    await readMapFab('asof=2026-03-01')
    await readMapFloor('C1-2F', '')
    await readCards('range=all')
    await readPurgePreview(5)
    await readCategories()
    await readAround('C1-2F', 3.5, 7, '2026-03-01')
    expect(calls.map((call) => `${call.method} ${call.url}`)).toEqual([
      'GET /api/v1/improve/cards/12',
      'GET /api/v1/views/improve_map/fab?asof=2026-03-01',
      'GET /api/v1/views/improve_map/floors/C1-2F',
      'GET /api/v1/views/improve_cards?range=all',
      'GET /api/v1/improve/cards/5/purge_preview',
      'GET /api/v1/improve/categories',
      'GET /api/v1/improve/around?floor=C1-2F&x=3.5&y=7&asof=2026-03-01',
    ])
  })

  it('보고 보기는 GET /views/improve_report + 질의 그대로다', async () => {
    serve(() => ok())
    await readReport('from=2026-11-18&to=2026-12-18&floor=C1-1F&floor=C1-2F&cats=none')
    await readReport('')
    expect(calls.map((call) => `${call.method} ${call.url}`)).toEqual([
      'GET /api/v1/views/improve_report?from=2026-11-18&to=2026-12-18&floor=C1-1F&floor=C1-2F&cats=none',
      'GET /api/v1/views/improve_report',
    ])
  })

  it('쓰기는 경로 · 방법 · 본문 · 열쇠 그대로다', async () => {
    serve(() => ok())
    await createCard({ floor: 'C1-2F', x: 1, y: 2, asof: '2026-03-01', title: 'DEMO', text: '', cat: null, before: '' }, 'k-1')
    await editCard(7, { rev: 3, title: 'DEMO' }, 'k-2')
    await hideCard(7, 'k-3')
    await restoreCard(7, 'k-4')
    await purgeCard(7, 4, 'k-5')
    await removePhoto(7, 9, 'k-6')
    await restorePhoto(7, 9, 'k-7')
    await saveCategories({ rev: 1, items: [] }, 'k-8')
    expect(calls.map((call) => [call.method, call.url, call.body ?? null, call.headers['idempotency-key']])).toEqual([
      ['POST', '/api/v1/improve/cards', JSON.stringify({ floor: 'C1-2F', x: 1, y: 2, asof: '2026-03-01', title: 'DEMO', text: '', cat: null, before: '' }), 'k-1'],
      ['PATCH', '/api/v1/improve/cards/7', JSON.stringify({ rev: 3, title: 'DEMO' }), 'k-2'],
      ['POST', '/api/v1/improve/cards/7/hide', '{}', 'k-3'],
      ['POST', '/api/v1/improve/cards/7/restore', null, 'k-4'],
      ['DELETE', '/api/v1/improve/cards/7?rev=4', null, 'k-5'],
      ['DELETE', '/api/v1/improve/cards/7/photos/9', null, 'k-6'],
      ['POST', '/api/v1/improve/cards/7/photos/9/restore', null, 'k-7'],
      ['PUT', '/api/v1/improve/categories', JSON.stringify({ rev: 1, items: [] }), 'k-8'],
    ])
  })
})

describe('사진 올리기', () => {
  it('octet-stream 본문 하나에 나눔 자리 · 열쇠 머리를 싣고 답을 쓰기 답으로 푼다', async () => {
    serve(() => ok({ card: null, refusal: { code: 'too_many', text: 'DEMO 거절' } }))
    const view = new Blob([new Uint8Array(5)])
    const thumb = new Blob([new Uint8Array(3)])
    const answer = await uploadPhoto(7, 'after', view, thumb, 'k-9')
    const [call] = calls
    expect(`${call!.method} ${call!.url}`).toBe('POST /api/v1/improve/cards/7/photos?side=after')
    expect(call!.headers['content-type']).toBe('application/octet-stream')
    expect(call!.headers['idempotency-key']).toBe('k-9')
    expect(call!.headers[SPLIT_HEADER.toLowerCase()]).toBe('5')
    expect(call!.headers['x-capa-tab']).toBeTruthy()
    expect((call!.body as Blob).size).toBe(8)
    expect(answer).toMatchObject({ ok: false, status: 200, code: 'too_many', message: 'DEMO 거절' })
  })

  it('판 머리가 없는 답은 「서버가 바뀌었다」 로 던진다', async () => {
    serve(() => new Response('<html></html>', { status: 200 }))
    await expect(uploadPhoto(7, 'before', new Blob([]), new Blob([]), 'k')).rejects.toMatchObject({ kind: 'not-api' })
  })
})

describe('사진 받기', () => {
  const jpeg = () => new Response(new Blob([new Uint8Array(2)]), { headers: { 'X-Capa-Api': '1', 'Content-Type': 'image/jpeg' } })
  const busy = (retry?: string) =>
    new Response(JSON.stringify({ data: null, error: 'busy', message: '' }), {
      status: 503,
      headers: retry === undefined ? API : { ...API, 'Retry-After': retry },
    })

  it(`동시에 ${PHOTO_PARALLEL} 장까지만 받고 끝난 칸에 다음 장이 들어간다`, async () => {
    const held: (() => void)[] = []
    serve(() => new Promise((resolve) => held.push(() => resolve(jpeg()))))
    const loads = [1, 2, 3, 4].map((pid) => loadPhoto(`/improve/photos/1/${pid}.t.jpg`))
    await vi.waitFor(() => expect(calls).toHaveLength(PHOTO_PARALLEL))
    held.shift()!()
    await vi.waitFor(() => expect(calls).toHaveLength(3))
    while (held.length) held.shift()!()
    await vi.waitFor(() => expect(calls).toHaveLength(4))
    held.shift()?.()
    while (held.length) held.shift()!()
    expect(await Promise.all(loads)).toEqual(['blob:demo', 'blob:demo', 'blob:demo', 'blob:demo'])
    expect(PHOTO_PARALLEL).toBe(2)
  })

  it('503 은 Retry-After 뒤 한 번 다시 받고, 그래도 못 받으면 null', async () => {
    vi.useFakeTimers()
    let left = 1
    serve(() => (left-- > 0 ? busy('2') : jpeg()))
    const once = loadPhoto('/improve/photos/1/1.v.jpg')
    await vi.advanceTimersByTimeAsync(1999)
    expect(calls).toHaveLength(1)
    await vi.advanceTimersByTimeAsync(1)
    expect(await once).toBe('blob:demo')
    expect(calls).toHaveLength(2)
    calls = []
    serve(() => busy())
    const twice = loadPhoto('/improve/photos/1/2.v.jpg')
    await vi.advanceTimersByTimeAsync(1000)
    expect(await twice).toBeNull()
    expect(calls).toHaveLength(2)
  })

  it('503 이 아닌 거절은 다시 받지 않고 null', async () => {
    serve(() => new Response(JSON.stringify({ data: null, error: 'gone', message: '' }), { status: 404, headers: API }))
    expect(await loadPhoto('/improve/photos/1/3.t.jpg')).toBeNull()
    expect(calls).toHaveLength(1)
  })

  it('줄에서 기다리다 걷으면 받지 않고 null, 칸은 다음 장에 넘어간다', async () => {
    const held: (() => void)[] = []
    serve(() => new Promise((resolve) => held.push(() => resolve(jpeg()))))
    const first = loadPhoto('/a')
    const second = loadPhoto('/b')
    const stop = new AbortController()
    const third = loadPhoto('/c', stop.signal)
    const fourth = loadPhoto('/d')
    await vi.waitFor(() => expect(calls).toHaveLength(2))
    stop.abort()
    expect(await third).toBeNull()
    held.shift()!()
    await vi.waitFor(() => expect(calls).toHaveLength(3))
    expect(calls.map((call) => call.url)).toEqual(['/api/v1/a', '/api/v1/b', '/api/v1/d'])
    while (held.length) held.shift()!()
    expect(await Promise.all([first, second, fourth])).toEqual(['blob:demo', 'blob:demo', 'blob:demo'])
  })

  it('fetchPhoto 는 못 받은 까닭을 가른다 — 4xx 는 없음, 503 두 번 · 그 밖은 일시, 걷으면 aborted', async () => {
    serve(() => new Response(JSON.stringify({ data: null, error: 'gone', message: '' }), { status: 404, headers: API }))
    expect(await fetchPhoto('/improve/photos/1/1.t.jpg')).toEqual({ kind: 'missing' })
    serve(() => busy('0'))
    expect(await fetchPhoto('/improve/photos/1/2.t.jpg')).toEqual({ kind: 'later' })
    serve(() => new Response('', { status: 500, headers: API }))
    expect(await fetchPhoto('/improve/photos/1/3.t.jpg')).toEqual({ kind: 'later' })
    serve(() => jpeg())
    expect(await fetchPhoto('/improve/photos/1/4.t.jpg')).toEqual({ kind: 'got', url: 'blob:demo' })
    const stop = new AbortController()
    stop.abort()
    expect(await fetchPhoto('/improve/photos/1/5.t.jpg', stop.signal)).toEqual({ kind: 'aborted' })
  })

  it('로그인이 끝난 401(앱 머리를 단 거절)은 없음이 아니라 일시다 — 400 · 403 · 410 은 없음 그대로', async () => {
    const refused = (status: number, code: string) => () => new Response(JSON.stringify({ data: null, error: code, message: '' }), { status, headers: API })
    serve(refused(401, 'login_required'))
    expect(await fetchPhoto('/improve/photos/1/6.t.jpg')).toEqual({ kind: 'later' })
    for (const [status, code] of [[400, 'bad_query'], [403, 'forbidden'], [410, 'gone']] as const) {
      serve(refused(status, code))
      expect(await fetchPhoto('/improve/photos/1/7.t.jpg')).toEqual({ kind: 'missing' })
    }
  })

  it('이미 걷은 신호면 부르지 않는다', async () => {
    serve(() => jpeg())
    const stop = new AbortController()
    stop.abort()
    expect(await loadPhoto('/a', stop.signal)).toBeNull()
    expect(calls).toHaveLength(0)
  })
})

describe('엑셀', () => {
  it('질의에 v 를 붙여 받고 파일 이름은 Content-Disposition 에서 읽는다', async () => {
    serve(
      () =>
        new Response(new Blob([new Uint8Array(4)]), {
          headers: { 'X-Capa-Api': '1', 'Content-Disposition': 'attachment; filename="improve_cards_20260301.xlsx"' },
        }),
    )
    const answer = await downloadCardsXlsx('range=all&cats=1&cats=none', 42)
    expect(calls[0]!.url).toBe('/api/v1/improve/cards.xlsx?range=all&cats=1&cats=none&v=42')
    expect(answer.ok && answer.name).toBe('improve_cards_20260301.xlsx')
    expect(answer.ok && answer.blob.size).toBe(4)
  })

  it('409 stale 은 ok=false 와 거절 답이다', async () => {
    serve(() => new Response(JSON.stringify({ data: { notices: [] }, error: 'stale', message: 'DEMO 바뀜' }), { status: 409, headers: API }))
    const answer = await downloadCardsXlsx('', 1)
    expect(answer.ok).toBe(false)
    expect(!answer.ok && answer.answer).toMatchObject({ ok: false, status: 409, code: 'stale', message: 'DEMO 바뀜' })
  })

  it('판 머리가 없는 답은 던진다', async () => {
    serve(() => new Response('x', { status: 200 }))
    await expect(downloadCardsXlsx('', 1)).rejects.toBeInstanceOf(ApiError)
  })

  it('보고 엑셀은 /improve/report.xlsx 에 보고 질의 + v — 이름이 없으면 improve_report.xlsx, 409 는 ok=false', async () => {
    serve(() => new Response(new Blob([new Uint8Array(3)]), { headers: { 'X-Capa-Api': '1' } }))
    const answer = await downloadReportXlsx('from=2026-11-18&floor=C1-2F', 7)
    expect(calls[0]!.url).toBe('/api/v1/improve/report.xlsx?from=2026-11-18&floor=C1-2F&v=7')
    expect(answer.ok && answer.name).toBe('improve_report.xlsx')
    serve(() => new Response(JSON.stringify({ data: { notices: [] }, error: 'stale', message: 'DEMO 바뀜' }), { status: 409, headers: API }))
    const stale = await downloadReportXlsx('', 8)
    expect(!stale.ok && stale.answer).toMatchObject({ ok: false, status: 409, code: 'stale' })
  })
})
