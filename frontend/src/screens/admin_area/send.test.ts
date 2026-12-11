// Purpose: 시험 — Admin 쓰기 send 가 200 + refused(고칠 수 있는 저장 거절)를 4xx 거절과 같은 갈래(ok 거짓 · 거절 글 · 본디 상태 코드)로 돌려주고, 답을 받지 못한 쓰기도 던지지 않고 같은 갈래(쉬운 한 문장)로 돌려주는지 본다.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { watchFetch } from '../../api/writeWatch.ts'
import { SESSION } from '../../text/gen/session.ts'
import { send } from './api.ts'

function answer(status: number, body: unknown): Response {
  const headers = new Headers({ 'Content-Type': 'application/json', 'X-Capa-Api': '1' })
  return new Response(JSON.stringify(body), { status, headers })
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('Admin 저장 거절', () => {
  it('200 + refused 는 ok 거짓 · 거절 글 · 본디 상태 코드(422) — 저장 줄 아래 거절 상자 갈래', async () => {
    const message = '표시명 `Top` · `TOP` 이 겹칩니다.'
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        answer(200, {
          data: { saved: false, message, refused: { code: 'invalid', message, status: 422 } },
          alerts: [],
          versions: {},
        }),
      ),
    )
    const got = await send('PUT', '/admin/process-rename', { rows: [], expected_version: 3 })
    expect(got.ok).toBe(false)
    expect(got.status).toBe(422)
    expect(got.message).toBe(message)
    expect(got.data?.saved).toBe(false)
  })

  it('바뀐 것 없음(200 · saved 거짓 · refused 없음)은 그대로 ok — 안내 줄 갈래', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => answer(200, { data: { saved: false, message: '바뀐 것이 없습니다.' }, alerts: [], versions: {} })))
    const got = await send('PUT', '/admin/process-group', {})
    expect(got.ok).toBe(true)
    expect(got.message).toBe('바뀐 것이 없습니다.')
  })

  it('낡은 판(409)은 4xx 그대로 — 거절 글 · 409(최신 저장본 다시 받기 갈래)', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => answer(409, { data: null, error: 'version_conflict', message: '그 사이 다른 판이 저장되었습니다.' })))
    const got = await send('PUT', '/admin/display-order', {})
    expect(got.ok).toBe(false)
    expect(got.status).toBe(409)
    expect(got.message).toBe('그 사이 다른 판이 저장되었습니다.')
  })
})

describe('Admin 쓰기의 답을 받지 못함', () => {
  /** 앱과 같은 fetch 감싸개를 씌운 가짜 망. */
  function network(reply: () => Promise<Response> | Response): void {
    vi.stubGlobal('fetch', watchFetch(vi.fn<typeof fetch>(async () => reply())))
  }

  it('망 끊김 · 앞단 502 — 던지지 않고 ok 거짓 · 쓰기 글(저장 여부를 단정하지 않음)로 돌려준다', async () => {
    network(() => Promise.reject(new TypeError('Failed to fetch')))
    expect(await send('POST', '/admin/route-exceptions', {})).toEqual({ ok: false, status: 0, message: SESSION.texts.lostWrite, data: null })
    network(() => new Response('<html>Bad Gateway</html>', { status: 502, headers: { 'Content-Type': 'text/html' } }))
    expect(await send('PUT', '/admin/bdq-login', {})).toEqual({ ok: false, status: 502, message: SESSION.texts.lostWrite, data: null })
  })

  it('읽기뿐인 POST(접속 명단 다시 읽기)는 읽기 글', async () => {
    network(() => Promise.reject(new TypeError('Failed to fetch')))
    expect((await send('POST', '/admin/access-list/reread', {})).message).toBe(SESSION.texts.lostRead)
  })

  it('읽기뿐인 POST 의 본문이 중간에 끊겨도(머리는 옴) 던지지 않고 읽기 글', async () => {
    network(() => {
      const body = new ReadableStream<Uint8Array>({
        start(controller) {
          controller.enqueue(new TextEncoder().encode('{"data": {'))
          controller.error(new TypeError('network error'))
        },
      })
      return new Response(body, { status: 200, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
    })
    expect(await send('POST', '/admin/access-list/reread', {})).toEqual({ ok: false, status: 0, message: SESSION.texts.lostRead, data: null })
  })

  it('감싸개를 지나지 않은 망 끊김도 브라우저 원문 대신 같은 글', async () => {
    vi.stubGlobal('fetch', vi.fn<typeof fetch>(async () => Promise.reject(new TypeError('Failed to fetch'))))
    expect(await send('DELETE', '/admin/bdq-login', {})).toMatchObject({ ok: false, message: SESSION.texts.lostWrite })
  })
})
