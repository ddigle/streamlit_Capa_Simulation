// Purpose: 설비 편집본이 같은 탭의 다른 요청으로 새 저장본에서 다시 섰을 때(409 draft_moved) — 창구 부름이 설비 마스터에 다시 열라는 신호를 낸다.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../../api/client.ts'
import { DRAFT_MOVED_EVENT, send } from './api.ts'

function refusal(status: number, error: string): Response {
  return new Response(JSON.stringify({ data: null, error, message: '설비 편집본이 새 저장본에서 다시 섰습니다' }), {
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

describe('send — draft_moved', () => {
  it('409 draft_moved 는 다시 열라는 신호를 한 번 내고 거절을 그대로 던진다', async () => {
    answer = refusal(409, 'draft_moved')
    await expect(send('POST', '/equipment/drafts/d1/ops', { ops: [] })).rejects.toBeInstanceOf(ApiError)
    expect(heard).toHaveBeenCalledTimes(1)
  })

  it('다른 409 거절(unsaved_elsewhere)은 신호를 내지 않는다', async () => {
    answer = refusal(409, 'unsaved_elsewhere')
    await expect(send('POST', '/equipment/drafts', {})).rejects.toBeInstanceOf(ApiError)
    expect(heard).not.toHaveBeenCalled()
  })
})
