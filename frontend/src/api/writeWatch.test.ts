// Purpose: 쓰기 지켜보기 — 창구 쓰기만 센다(읽기 · 변경 목록 창구 · 창구 밖 요청은 세지 않는다).
import { describe, expect, it, vi } from 'vitest'
import { countsAsWrite, installWriteWatch, writeStore } from './writeWatch.ts'

describe('쓰기 지켜보기', () => {
  it('창구 쓰기만 센다', () => {
    expect(countsAsWrite('POST', '/api/v1/grid-drafts/abc/ops')).toBe(true)
    expect(countsAsWrite('delete', 'http://x/api/v1/voc/posts/1')).toBe(true)
    expect(countsAsWrite('GET', '/api/v1/views/home')).toBe(false)
    expect(countsAsWrite('POST', '/api/v1/shell/changes')).toBe(false)
    expect(countsAsWrite('POST', '/static/x')).toBe(false)
  })

  it('답을 받은 쓰기마다 수를 올린다', async () => {
    const fake = { fetch: vi.fn<typeof fetch>(async () => new Response('{}')) } as unknown as Window
    installWriteWatch(fake)
    const before = writeStore.getState().count
    await fake.fetch('/api/v1/views/home')
    await fake.fetch('/api/v1/space/apply', { method: 'POST' })
    expect(writeStore.getState().count).toBe(before + 1)
  })
})
