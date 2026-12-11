// Purpose: 쓰기 지켜보기 — 창구 쓰기만 센다(읽기 · 변경 목록 창구 · 창구 밖 요청은 세지 않는다).
import { describe, expect, it, vi } from 'vitest'
import {
  carriesDraftId,
  countsAsWrite,
  installWriteWatch,
  lightsRun,
  noteExpiredSeen,
  setWriteGate,
  watchFetch,
  writeStore,
  type GateExpired,
} from './writeWatch.ts'

/** 앱의 답(창구 머리 — 앱이 아닌 쪽의 답은 감싸개가 쉬운 글 오류로 던진다, api/lostAnswer). */
const appAnswer = () => new Response('{}', { headers: { 'X-Capa-Api': '1' } })

describe('쓰기 지켜보기', () => {
  it('창구 쓰기만 센다', () => {
    expect(countsAsWrite('POST', '/api/v1/grid-drafts/abc/ops')).toBe(true)
    expect(countsAsWrite('delete', 'http://x/api/v1/voc/posts/1')).toBe(true)
    expect(countsAsWrite('GET', '/api/v1/views/home')).toBe(false)
    expect(countsAsWrite('POST', '/api/v1/shell/changes')).toBe(false)
    expect(countsAsWrite('POST', '/static/x')).toBe(false)
  })

  it('답을 받은 쓰기마다 수를 올린다', async () => {
    const fake = { fetch: vi.fn<typeof fetch>(async () => appAnswer()) } as unknown as Window
    installWriteWatch(fake)
    const before = writeStore.getState().count
    await fake.fetch('/api/v1/views/home')
    await fake.fetch('/api/v1/space/apply', { method: 'POST' })
    expect(writeStore.getState().count).toBe(before + 1)
  })

  it('도는 쓰기 수 — 편집 표 칸 고침(op)은 회차 표지를 켜지 않는다(지금 편집기 구역 회차)', async () => {
    expect(lightsRun('POST', '/api/v1/space/apply')).toBe(true)
    expect(lightsRun('POST', '/api/v1/grid-drafts/abc/ops')).toBe(false)
    expect(lightsRun('GET', '/api/v1/views/home')).toBe(false)
    const waiting: (() => void)[] = []
    const wrapped = watchFetch(
      vi.fn<typeof fetch>(
        () =>
          new Promise<Response>((resolve) => {
            waiting.push(() => resolve(appAnswer()))
          }),
      ),
    )
    writeStore.setState({ pending: 0 })
    const save = wrapped('/api/v1/space/apply', { method: 'POST' })
    const op = wrapped('/api/v1/grid-drafts/abc/ops', { method: 'POST' })
    expect(writeStore.getState().pending).toBe(1)
    for (const done of waiting) done()
    await Promise.all([save, op])
    expect(writeStore.getState().pending).toBe(0)
  })

  it('오래 둔 탭의 첫 쓰기 — 껍데기 상태 답이 새 버린 기록을 실었으면 그 기록의 버린 편집본 번호를 실은 쓰기는 망에 내지 않고 404 봉투(R3 틈)', async () => {
    const network = vi.fn<typeof fetch>(async () => appAnswer())
    const wrapped = watchFetch(network)
    const id = 'f7c4575ba27e4efd9c131a14ec30eaf3'
    const dropped = [id]
    expect(carriesDraftId(`/api/v1/grid-drafts/${id}/ops`, null, dropped)).toBe(true)
    expect(carriesDraftId('/api/v1/plan/save', JSON.stringify({ draft_id: id }), dropped)).toBe(true)
    expect(carriesDraftId('/api/v1/voc/posts', JSON.stringify({ text: '72137feb-8ade-40c4-ab04-03db3f99a2d2' }), dropped)).toBe(false)
    let carried: GateExpired | null | undefined = { id: 'drafts-expired-aaa', drafts: dropped }
    const release = setWriteGate(async () => carried)
    const stale = await wrapped(`/api/v1/grid-drafts/${id}/ops`, { method: 'POST', body: '{}' })
    expect(stale.status).toBe(404)
    expect(stale.headers.get('X-Capa-Api')).toBe('1')
    expect(((await stale.json()) as { error: string }).error).toBe('draft_not_found')
    expect(network).not.toHaveBeenCalled()
    // 같은 기록을 한 번 본 뒤의 쓰기(새 편집본 번호)는 보낸다.
    await wrapped(`/api/v1/grid-drafts/${id}/ops`, { method: 'POST', body: '{}' })
    expect(network).toHaveBeenCalledTimes(1)
    // 편집본 번호가 없는 쓰기 · 껍데기가 이미 처리한 기록 · 받는 중이 아님(undefined)은 그냥 보낸다.
    carried = { id: 'drafts-expired-bbb', drafts: dropped }
    await wrapped('/api/v1/voc/posts', { method: 'POST', body: '{"text":"글"}' })
    noteExpiredSeen('drafts-expired-ccc')
    carried = { id: 'drafts-expired-ccc', drafts: dropped }
    await wrapped(`/api/v1/grid-drafts/${id}/ops`, { method: 'POST', body: '{}' })
    carried = undefined
    await wrapped(`/api/v1/grid-drafts/${id}/ops`, { method: 'POST', body: '{}' })
    expect(network).toHaveBeenCalledTimes(4)
    release()
  })

  it('편집본이 아닌 같은 꼴 번호(VOC 글 id — uuid4 16진 32자리)를 실은 첫 쓰기는 새 버린 기록이 있어도 망에 나간다(답글 · 처리 상태)', async () => {
    const network = vi.fn<typeof fetch>(async () => appAnswer())
    const wrapped = watchFetch(network)
    const post = '0123456789abcdef0123456789abcdef'
    expect(carriesDraftId(`/api/v1/voc/posts/${post}/replies`, '{"text":"답"}', ['f7c4575ba27e4efd9c131a14ec30eaf3'])).toBe(false)
    let carried: GateExpired | null | undefined = { id: 'drafts-expired-voc1', drafts: ['f7c4575ba27e4efd9c131a14ec30eaf3'] }
    const release = setWriteGate(async () => carried)
    const reply = await wrapped(`/api/v1/voc/posts/${post}/replies`, { method: 'POST', body: '{"text":"답"}' })
    expect(reply.status).toBe(200)
    carried = { id: 'drafts-expired-voc2', drafts: ['f7c4575ba27e4efd9c131a14ec30eaf3'] }
    const patch = await wrapped(`/api/v1/voc/posts/${post}`, { method: 'PATCH', body: '{"status":"done"}' })
    expect(patch.status).toBe(200)
    expect(network).toHaveBeenCalledTimes(2)
    // 버린 기록에 번호 목록이 없으면(목록 밖) 막지 않는다 — 서버 404 한 번으로 물러선다.
    carried = { id: 'drafts-expired-voc3' }
    await wrapped('/api/v1/grid-drafts/f7c4575ba27e4efd9c131a14ec30eaf3/ops', { method: 'POST', body: '{}' })
    expect(network).toHaveBeenCalledTimes(3)
    release()
  })

  it('문을 지나는 쓰기는 들어온 차례대로 망에 나간다(앞 기다림이 길어도 뒤 쓰기가 앞지르지 않음)', async () => {
    const order: string[] = []
    const network = vi.fn<typeof fetch>(async (input) => {
      order.push(String(input))
      return appAnswer()
    })
    const wrapped = watchFetch(network)
    const waits = [60, 0]
    const release = setWriteGate(
      () =>
        new Promise((done) => {
          window.setTimeout(() => done(undefined), waits.shift() ?? 0)
        }),
    )
    await Promise.all([
      wrapped('/api/v1/voc/posts/1', { method: 'POST', body: '{}' }),
      wrapped('/api/v1/voc/posts/2', { method: 'POST', body: '{}' }),
    ])
    expect(order).toEqual(['/api/v1/voc/posts/1', '/api/v1/voc/posts/2'])
    release()
  })
})
