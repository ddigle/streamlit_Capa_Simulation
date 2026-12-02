// Purpose: 창구 받기 — 거절 본문(error · message)을 ApiError 에 실어 화면이 그 글을 그린다(api 거절 꼴).
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createAppStore } from '../state/app.ts'
import { ApiError, getJson } from './client.ts'

function answer(status: number, body: unknown, api = true): Response {
  const headers = new Headers({ 'Content-Type': 'application/json' })
  if (api) headers.set('X-Capa-Api', '1')
  return new Response(JSON.stringify(body), { status, headers })
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('창구 거절', () => {
  it('거절 본문의 코드 · 글을 ApiError 에 싣는다', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => answer(422, { data: null, error: 'bad_month', message: '달 꼴이 아닙니다: 2026-13' })))
    const caught = await getJson('/views/static-capa?from=2026-13').catch((error: unknown) => error)
    expect(caught).toBeInstanceOf(ApiError)
    expect((caught as ApiError).code).toBe('bad_month')
    expect((caught as ApiError).detail).toBe('달 꼴이 아닙니다: 2026-13')
  })

  it('판 머리가 없으면 본문을 읽지 않고 「서버가 바뀌었다」 로 본다', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => answer(200, '<html>', false)))
    const caught = (await getJson('/me').catch((error: unknown) => error)) as ApiError
    expect(caught.kind).toBe('not-api')
    expect(caught.detail).toBeNull()
  })
})

describe('리비전 세우기', () => {
  it('공식버전이 없으면 리비전은 null 인 채 세운 것으로 친다(화면이 그 장면을 받아 그린다)', () => {
    const store = createAppStore()
    expect(store.getState().resolved).toBe(false)
    store.getState().resolve(null, [202501, 203012])
    expect(store.getState().resolved).toBe(true)
    expect(store.getState().revision).toBeNull()
    expect(store.getState().period).toEqual([202501, 203012])
  })
})
