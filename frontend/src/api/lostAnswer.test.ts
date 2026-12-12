// Purpose: 시험 — 서버 답을 받지 못한 요청은 브라우저 원문 대신 쉬운 한 문장을 싣고, 쓰기는 저장 여부를 단정하지 않으며, 서버가 보낸 답 · 받기 취소는 건드리지 않는다.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { OpSender } from '../grid/history/sender.ts'
import { draftTransport } from '../grid/model/server.ts'
import { GridStore } from '../grid/model/store.ts'
import { refusalText, sendJson as sendSpace } from '../screens/space_status/api.ts'
import { postApply, type SpaceQuery } from '../space/api.ts'
import { write } from '../screens/required_shortening/dialogs.tsx'
import { sendJson as sendShortening } from '../screens/required_shortening/api.ts'
import { SESSION } from '../text/gen/session.ts'
import { ApiError, getJson } from './client.ts'
import { LostAnswerError, loginEndedText, onlyReads } from './lostAnswer.ts'
import { saveScenarioRevision } from './scenarioEdits.ts'
import { bandStore } from './sessionBand.ts'
import { newIdempotencyKey, sendJson } from './write.ts'
import { watchFetch, writeStore } from './writeWatch.ts'

const { lostRead, lostWrite } = SESSION.texts
const SPACE_QUERY = { target: { scope: 'floor', floor: 'C1-2F' } } as unknown as SpaceQuery

/** 화면이 부르는 fetch — 앱과 같은 감싸개를 씌운 가짜 망. */
function network(answer: () => Promise<Response> | Response): void {
  vi.stubGlobal('fetch', watchFetch(vi.fn<typeof fetch>(async () => answer())))
}

function envelope(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

/** 머리는 왔는데 본문이 중간에 끊긴 답. */
function cutBody(status = 200): Response {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(new TextEncoder().encode('{"data": {'))
      controller.error(new TypeError('network error'))
    },
  })
  return new Response(body, { status, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

async function failure(run: () => Promise<unknown>): Promise<unknown> {
  try {
    await run()
  } catch (error) {
    return error
  }
  throw new Error('오류가 나야 한다')
}

const save = () => sendJson('POST', '/voc/posts', {}, newIdempotencyKey())

beforeEach(() => {
  bandStore.setState({ band: { kind: 'none' }, suspect: null, silentSince: null, serial: 0 })
})

describe('서버 답을 받지 못한 요청의 글', () => {
  it.each([
    ['Chrome', new TypeError('Failed to fetch')],
    ['Firefox', new TypeError('NetworkError when attempting to fetch resource.')],
    ['Safari', new TypeError('Load failed')],
    ['시간 초과', new DOMException('signal timed out', 'TimeoutError')],
  ])('망 끊김(%s) — 원문 대신 읽기 글 · 쓰기 글이고 세션 띠 표지는 그대로 선다', async (_name, raw) => {
    network(() => Promise.reject(raw))
    const read = (await failure(() => getJson('/views/home'))) as LostAnswerError
    expect([read.detail, read.message, read.status, read.cause]).toEqual([lostRead, lostRead, 0, raw])
    expect(bandStore.getState().suspect).toBe('network')
    const wrote = (await failure(save)) as LostAnswerError
    expect(wrote).toBeInstanceOf(ApiError)
    expect([wrote.detail, wrote.message, wrote.status]).toEqual([lostWrite, lostWrite, 0])
    expect(refusalText(wrote)).toBe(lostWrite)
  })

  it.each([502, 503, 504])('앞단이 대신 답한 %i(창구 머리 없음) — 코드 글 대신 같은 글, 쓰기 수 · 띠 표지는 지금처럼', async (status) => {
    network(() => new Response('<html>Bad Gateway</html>', { status, headers: { 'Content-Type': 'text/html' } }))
    expect(refusalText(await failure(() => getJson('/views/home')))).toBe(lostRead)
    const before = writeStore.getState().count
    const wrote = (await failure(save)) as LostAnswerError
    expect([wrote.detail, wrote.status]).toEqual([lostWrite, status])
    expect(writeStore.getState().count).toBe(before + 1)
    expect(bandStore.getState().suspect).toBe('5xx')
  })

  it.each([200, 501, 503])('서버가 다시 서는 동안 시작 임시 응답이 대신 답한 %i — 읽기 글 · 쓰기 글이고 재시작 띠는 지금처럼 선다', async (status) => {
    network(() => new Response('<!doctype html><title>앱을 시작하는 중입니다</title>', { status, headers: { 'Content-Type': 'text/html; charset=utf-8', [SESSION.headers.stage]: '1' } }))
    const read = (await failure(() => getJson('/views/home'))) as LostAnswerError
    expect([refusalText(read), read.kind, read.status]).toEqual([lostRead, 'lost', status >= 500 ? status : 0])
    expect(bandStore.getState().band.kind).toBe('stage')
    const wrote = (await failure(save)) as LostAnswerError
    expect([wrote.detail, wrote.message, wrote.status]).toEqual([lostWrite, lostWrite, status >= 500 ? status : 0])
    const fields = { name: '', note: '', saved_by: '' } as unknown as Parameters<typeof saveScenarioRevision>[2]
    expect(refusalText(await failure(() => saveScenarioRevision(null, null, fields)))).toBe(lostWrite)
  })

  it('표 없는 200 HTML(되돌린 날의 다른 서버)은 지금처럼 「서버가 바뀌었다」 갈래 — 글은 코드(not-api:200) 대신 읽기 글 · 쓰기 글', async () => {
    network(() => new Response('<html>', { status: 200, headers: { 'Content-Type': 'text/html' } }))
    const read = (await failure(() => getJson('/views/home'))) as ApiError
    expect([read.kind, read.status, bandStore.getState().suspect]).toEqual(['not-api', 200, 'other'])
    expect([refusalText(read), read.message]).toEqual([lostRead, lostRead])
    const wrote = (await failure(() => postApply(SPACE_QUERY, {}))) as ApiError
    expect([wrote.kind, wrote.status, wrote.message]).toEqual(['not-api', 200, lostWrite])
  })

  it.each([403, 404, 405])('창구 머리도 시작 표도 없는 %i(앞단 · 다른 서버) — 상태 코드는 그대로, 글은 읽기 글 · 쓰기 글', async (status) => {
    network(() => new Response('<html>Not here</html>', { status, headers: { 'Content-Type': 'text/html' } }))
    const read = (await failure(() => getJson('/views/home'))) as ApiError
    expect([read.kind, read.status, refusalText(read), read.message]).toEqual(['not-api', status, lostRead, lostRead])
    expect(bandStore.getState().suspect).toBe('other')
    const wrote = (await failure(() => sendSpace('POST', '/space/floor-states', {}))) as ApiError
    expect([wrote.status, refusalText(wrote), wrote.message]).toEqual([status, lostWrite, lostWrite])
    // 서버 거절(입력 탓 — 경고 색)이 아니라 실패라 오류 색이다.
    const done = await write(() => sendShortening('PUT', '/shortening/cumulative/goal', null, {}), () => {})
    expect(done).toEqual({ ok: false, flash: { kind: 'error', text: lostWrite }, code: null })
  })

  it.each([
    ['other', SESSION.bands.other],
    ['denied', SESSION.bands.denied],
    [null, SESSION.bands.legacy],
  ])('문지기의 401(까닭 %s · 창구 머리 없음) — 「not-api:401」 대신 띠의 그 까닭 단추를 가리키는 짧은 한 줄(긴 글은 띠에만)', async (reason, band) => {
    const short = SESSION.texts.loginEnded.replace('{label}', band.label)
    expect(short).toContain(`「${band.label}」`)
    expect(short).not.toContain(band.notice)
    const headers: Record<string, string> = { 'Content-Type': 'text/plain' }
    if (reason) headers[SESSION.headers.reason] = reason
    network(() => new Response('login required', { status: 401, headers }))
    const read = (await failure(() => getJson('/views/space'))) as ApiError
    expect([read.kind, read.status, refusalText(read), read.message]).toEqual(['not-api', 401, short, short])
    expect(bandStore.getState().band).toEqual({ kind: 'login', reason: reason ?? 'legacy' })
    const wrote = (await failure(() => postApply(SPACE_QUERY, {}))) as ApiError
    expect([wrote.status, wrote.message]).toEqual([401, short])
  })

  it('로그인 끝 한 줄은 띠의 「다시 로그인」 단추를 가리킨다', () => {
    expect(loginEndedText('other')).toBe('로그인이 끝났습니다 — 위 띠의 「다시 로그인」 단추를 누르세요.')
  })

  it('편집 표 칸 고침이 문지기의 401 을 받으면 지금처럼 멈추고(다시 보내지 않음) 로그인 끝 한 줄을 보인다', async () => {
    network(() => new Response('login required', { status: 401, headers: { [SESSION.headers.reason]: 'other' } }))
    const store = new GridStore({
      table: 'RQ_DEMO',
      title: '데모',
      keyCols: [{ name: '공정' }],
      valueCols: ['202701'],
      fmt: { kind: 'sig', digits: 6 },
      rows: 1,
      keys: ['A'],
      keyText: [['A']],
      values: [[1]],
    })
    const sender = new OpSender(store, draftTransport('d1'), { rev: 1, gen: 'g', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } })
    sender.queue({ op: 'write', rows: ['A'], cols: ['202701'], values: [['2']] }, [{ r: 0, vc: 0, value: 2, bad: null }])
    await vi.waitFor(() => expect(sender.snapshot().state).toBe('refused'))
    expect(sender.snapshot().toast).toBe(loginEndedText('other'))
  })

  it('본문이 중간에 끊긴 쓰기 답 — 본문 실패를 삼키던 자리도 「저장하지 못했습니다」 로 읽지 않는다', async () => {
    network(() => cutBody())
    const fields = { name: '', note: '', saved_by: '' } as unknown as Parameters<typeof saveScenarioRevision>[2]
    const saved = (await failure(() => saveScenarioRevision(null, null, fields))) as LostAnswerError
    expect([saved.detail, saved.status]).toEqual([lostWrite, 0])
    const done = await write(() => sendShortening('PUT', '/shortening/cumulative/goal', null, {}), () => {})
    expect(done).toEqual({ ok: false, flash: { kind: 'error', text: lostWrite }, code: null })
    expect(refusalText(await failure(() => getJson('/views/home')))).toBe(lostRead)
  })

  it('쓰기 글은 저장 안 됨이라고 단정하지 않고, 버리기 · 지우기 · 되돌리기도 덮는 한 낱말 「반영」 이다', () => {
    expect(lostWrite).toContain('알 수 없습니다')
    expect(lostWrite).not.toMatch(/못했습니다|않았습니다/)
    expect(lostWrite).toContain('반영됐는지')
    expect(lostWrite).not.toMatch(/저장|적용/)
  })

  it('읽기 · 열기뿐인 POST 는 읽기 글, 모르는 쓰기는 쓰기 글', () => {
    expect(onlyReads('post', '/api/v1/scenario-mgmt/list')).toBe(true)
    expect(onlyReads('POST', '/api/v1/scenario-mgmt/list/save')).toBe(false)
    expect(onlyReads('POST', 'http://x/app/api/v1/space/floors/C1-2F/sheet-check?eq=1')).toBe(true)
    expect(onlyReads('POST', '/api/v1/space/floors/C1-2F/apply')).toBe(false)
    expect(onlyReads('POST', '/api/v1/grid-drafts')).toBe(true)
    expect(onlyReads('DELETE', '/api/v1/grid-drafts/abc')).toBe(false)
    expect(onlyReads('POST', '/api/v1/grid-drafts/abc/apply')).toBe(false)
    expect(onlyReads('PUT', '/api/v1/space/floor-states')).toBe(false)
  })

  it('서버가 보낸 거절 · 바쁨 · 처리 못 한 오류 글은 그대로', async () => {
    network(() => envelope(409, { data: null, error: 'conflict', message: '다른 사용자가 먼저 저장했습니다.' }))
    expect(await save()).toMatchObject({ ok: false, status: 409, code: 'conflict', message: '다른 사용자가 먼저 저장했습니다.' })
    network(() => envelope(503, { data: null, error: 'busy', message: '요청이 몰려 잠시 기다립니다.' }))
    const busy = (await failure(() => getJson('/views/home'))) as ApiError
    expect([busy.status, busy.code, busy.detail]).toEqual([503, 'busy', '요청이 몰려 잠시 기다립니다.'])
    network(() => envelope(500, { data: null, error: 'unhandled', message: '이 화면에 오류가 났습니다' }))
    expect(await save()).toMatchObject({ ok: false, status: 500, code: 'unhandled', message: '이 화면에 오류가 났습니다' })
  })

  it('받기 취소와 창구 밖 요청은 원래 오류 · 답 그대로', async () => {
    const stopped = new DOMException('stopped', 'AbortError')
    network(() => Promise.reject(stopped))
    expect(await failure(() => fetch('/api/v1/views/home'))).toBe(stopped)
    const raw = new TypeError('Failed to fetch')
    network(() => Promise.reject(raw))
    expect(await failure(() => fetch('/capa/notice'))).toBe(raw)
    network(() => new Response('down', { status: 502 }))
    expect((await fetch('/capa/notice')).status).toBe(502)
  })

  it('편집 표 칸 고침은 답을 받지 못해도(시작 임시 응답 포함) 초안을 걷지 않고 다시 보낸다', async () => {
    vi.useFakeTimers()
    try {
      let calls = 0
      network(() => {
        calls += 1
        if (calls === 1) return Promise.reject(new TypeError('Failed to fetch'))
        if (calls === 2) return new Response('x', { status: 502 })
        return calls === 3 ? new Response('<html>', { status: 200, headers: { [SESSION.headers.stage]: '1' } }) : cutBody()
      })
      const store = new GridStore({
        table: 'RQ_DEMO',
        title: '데모',
        keyCols: [{ name: '공정' }],
        valueCols: ['202701'],
        fmt: { kind: 'sig', digits: 6 },
        rows: 1,
        keys: ['A'],
        keyText: [['A']],
        values: [[1]],
      })
      const counts = { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 }
      const sender = new OpSender(store, draftTransport('d1'), { rev: 1, gen: 'g', counts })
      sender.queue({ op: 'write', rows: ['A'], cols: ['202701'], values: [['2']] }, [{ r: 0, vc: 0, value: 2, bad: null }])
      for (let turn = 1; turn <= 4; turn += 1) {
        await vi.advanceTimersByTimeAsync(0)
        expect([calls, sender.snapshot().state, sender.snapshot().pending, store.value(0, 0)]).toEqual([turn, 'retrying', 1, 2])
        await vi.advanceTimersByTimeAsync(1_000)
      }
    } finally {
      vi.useRealTimers()
    }
  })
})
