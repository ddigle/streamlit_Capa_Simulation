// Purpose: 시험 — 쓰기 · POST 읽기가 받은 처리 못 한 오류 봉투(500 unhandled)를 그 요청을 보낸 탭(지금 탭 · 다른 화면 몫 덮개)에 답을 넘기기 전에 적고, 읽기(GET)는 종류만 남긴다(T12 b51 · b55).
import { afterEach, describe, expect, it, vi } from 'vitest'
import { lastFailure, releaseScreenFailure, screenFailures } from '../state/screenFailures.ts'
import { sendFrom, setActiveTab, unhandledOf, watchFetch, watchesUnhandled } from './writeWatch.ts'

function envelope(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } })
}

const UNHANDLED = { data: null, alerts: [], versions: {}, error: 'unhandled', message: '이 화면에 오류가 났습니다', failure: { kind: 'CatalogException', line: '표 없음' } }

afterEach(() => {
  screenFailures.setState({ notes: {}, last: null, seq: 0 })
})

describe('처리 못 한 오류 봉투 → 그 화면 탭', () => {
  it('껍데기 창구 · 창구 밖은 보지 않는다', () => {
    expect(watchesUnhandled('/api/v1/scenario-mgmt/list')).toBe(true)
    expect(watchesUnhandled('/api/v1/shell/screen-failure')).toBe(false)
    expect(watchesUnhandled('/static/x')).toBe(false)
  })

  it('봉투만 읽는다 — 화면이 스스로 낸 500 · 다른 코드 · 판 머리 없는 답은 아님', async () => {
    expect(await unhandledOf(envelope(500, UNHANDLED))).toEqual({ kind: 'CatalogException', line: '표 없음' })
    expect(await unhandledOf(envelope(500, { data: null, error: 'own' }))).toBeNull()
    expect(await unhandledOf(envelope(409, UNHANDLED))).toBeNull()
    expect(await unhandledOf(new Response('Internal Server Error', { status: 500 }))).toBeNull()
  })

  it('쓰기(POST)는 요청이 나갈 때의 탭에 적고, 부른 쪽은 봉투를 그대로 읽는다', async () => {
    let active = 'scenario_management'
    const drop = setActiveTab(() => active)
    const wrapped = watchFetch(vi.fn<typeof fetch>(async () => {
      active = 'home'
      return envelope(500, UNHANDLED)
    }))
    const response = await wrapped('/api/v1/scenario-mgmt/list', { method: 'POST', body: '{}' })
    expect(screenFailures.getState().notes.scenario_management?.failure).toEqual({ kind: 'CatalogException', line: '표 없음' })
    expect(screenFailures.getState().notes.home).toBeUndefined()
    expect(((await response.json()) as { error: string }).error).toBe('unhandled')
    drop()
  })

  it('지금 탭이 아닌 화면 몫으로 보낸 쓰기(sendFrom — 머리 띠 VOC 팝업)는 그 화면 탭에 적고 보던 탭은 멈추지 않는다 — 부르는 동안만', async () => {
    const drop = setActiveTab(() => 'home')
    const wrapped = watchFetch(vi.fn<typeof fetch>(async () => envelope(500, UNHANDLED)))
    await sendFrom('voc', () => wrapped('/api/v1/voc/posts', { method: 'POST' }))
    expect(screenFailures.getState().notes.voc?.failure).toEqual({ kind: 'CatalogException', line: '표 없음' })
    expect(screenFailures.getState().notes.home).toBeUndefined()
    // 덮개는 부른 동안만이다 — 그 뒤 쓰기는 다시 지금 탭 몫.
    await wrapped('/api/v1/scenario-mgmt/list', { method: 'POST', body: '{}' })
    expect(screenFailures.getState().notes.home).toBeDefined()
    drop()
  })

  it('판이 선 탭은 다시 적지 않고, 다시 시도(걷기) 뒤에는 새로 적는다', async () => {
    const drop = setActiveTab(() => 'voc')
    const wrapped = watchFetch(vi.fn<typeof fetch>(async () => envelope(500, UNHANDLED)))
    await wrapped('/api/v1/voc/posts', { method: 'POST' })
    const first = screenFailures.getState().notes.voc?.seq
    await wrapped('/api/v1/voc/posts', { method: 'POST' })
    expect(screenFailures.getState().notes.voc?.seq).toBe(first)
    releaseScreenFailure('voc')
    await wrapped('/api/v1/voc/posts', { method: 'POST' })
    expect(screenFailures.getState().notes.voc?.seq).toBe((first ?? 0) + 1)
    drop()
  })

  it('읽기(GET)는 탭에 적지 않고 종류만 남긴다 — 질의 캐시가 판을 세운다', async () => {
    const drop = setActiveTab(() => 'voc')
    const wrapped = watchFetch(vi.fn<typeof fetch>(async () => envelope(500, UNHANDLED)))
    await wrapped('/api/v1/views/voc')
    expect(screenFailures.getState().notes).toEqual({})
    expect(lastFailure()).toEqual({ kind: 'CatalogException', line: '표 없음' })
    drop()
  })

  it('껍데기 창구(멈춤 판 적기)의 실패는 적지 않는다(판 고리 없음)', async () => {
    const drop = setActiveTab(() => 'voc')
    const wrapped = watchFetch(vi.fn<typeof fetch>(async () => envelope(500, UNHANDLED)))
    await wrapped('/api/v1/shell/screen-failure', { method: 'POST' })
    expect(screenFailures.getState().notes).toEqual({})
    drop()
  })
})
