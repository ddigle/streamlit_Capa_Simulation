// Purpose: 시험 — Admin 쓰기 send 가 200 + refused(고칠 수 있는 저장 거절)를 4xx 거절과 같은 갈래(ok 거짓 · 거절 글 · 본디 상태 코드)로 돌려주는지 본다.
import { afterEach, describe, expect, it, vi } from 'vitest'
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
