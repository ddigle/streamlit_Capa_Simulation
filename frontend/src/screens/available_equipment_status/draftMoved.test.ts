// Purpose: 설비 편집본이 새 저장본에서 다시 섰을 때(옛 번호 요청의 답 200 draftMoved) — 창구 부름이 설비 마스터에 다시 열라는 신호를 내고 부른 자리는 알리지 않게 한다.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../../api/client.ts'
import { DRAFT_MOVED_EVENT, isDraftMoved, send } from './api.ts'
import { importContext, readDowntime, readFiles } from './tables.ts'

function reply(status: number, body: Record<string, unknown>): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
  })
}

let answer: Response
const heard = vi.fn<() => void>()

beforeEach(() => {
  heard.mockReset()
  window.addEventListener(DRAFT_MOVED_EVENT, heard)
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => answer),
  )
})

afterEach(() => {
  window.removeEventListener(DRAFT_MOVED_EVENT, heard)
  vi.unstubAllGlobals()
})

describe('send — 옛 번호 요청의 답(draftMoved)', () => {
  it('200 draftMoved 는 다시 열라는 신호를 한 번 내고 알리지 않을 오류(isDraftMoved)를 던진다', async () => {
    answer = reply(200, { data: { draftMoved: true }, alerts: [], versions: {} })
    const caught = await send('POST', '/equipment/drafts/d1/ops', { ops: [] }).catch((error: unknown) => error)
    expect(isDraftMoved(caught)).toBe(true)
    expect(caught).toBeInstanceOf(ApiError)
    expect(heard).toHaveBeenCalledTimes(1)
  })

  it('op 답의 옮김 지도(moved — 줄 id 사전)는 옛 번호 답으로 읽지 않는다', async () => {
    const data = { rev: 2, moved: { 'n:1': 's:EQ-1' }, rows: [], gone: [], order: [] }
    answer = reply(200, { data, alerts: [], versions: {} })
    await expect(send('POST', '/equipment/drafts/d1/ops', { ops: [] })).resolves.toEqual(data)
    expect(heard).not.toHaveBeenCalled()
  })

  it('409 거절(unsaved_elsewhere)은 신호 없이 서버 글을 실은 ApiError 다', async () => {
    answer = reply(409, { data: null, error: 'unsaved_elsewhere', message: '저장하지 않은 설비 편집이 있습니다' })
    const caught = await send('POST', '/equipment/drafts', {}).catch((error: unknown) => error)
    expect(isDraftMoved(caught)).toBe(false)
    expect(caught).toBeInstanceOf(ApiError)
    expect((caught as ApiError).detail).toBe('저장하지 않은 설비 편집이 있습니다')
    expect(heard).not.toHaveBeenCalled()
  })
})

describe('편집본 번호를 든 읽기 셋 — 남의 저장 뒤 첫 요청이 읽기여도(D2)', () => {
  const reads: [string, () => Promise<unknown>, string][] = [
    ['비가동 작은 편집표 고르기', () => readDowntime('d1'), '/api/v1/equipment/drafts/d1/tables/downtime'],
    ['「엑셀·CSV로 한꺼번에」 열기', () => importContext('d1'), '/api/v1/equipment/drafts/d1/import'],
    ['메뉴 「엑셀·CSV」 열기', () => readFiles('d1'), '/api/v1/equipment/files?draft=d1'],
  ]
  it.each(reads)('%s — 200 draftMoved 는 다시 열라는 신호를 한 번 내고 알리지 않을 오류를 던진다', async (_name, read, url) => {
    answer = reply(200, { data: { draftMoved: true }, alerts: [], versions: {} })
    const caught = await read().catch((error: unknown) => error)
    expect(isDraftMoved(caught)).toBe(true)
    expect(heard).toHaveBeenCalledTimes(1)
    const [called, init] = vi.mocked(fetch).mock.calls[0] ?? []
    expect(String(called)).toBe(url)
    expect(init?.method).toBe('GET')
  })
})
