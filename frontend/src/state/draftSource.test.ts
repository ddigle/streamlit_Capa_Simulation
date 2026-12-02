// Purpose: 시험 — 탭 편집본 표지.
import { QueryClient } from '@tanstack/react-query'
import { afterEach, describe, expect, it } from 'vitest'
import { draftStore, draftTicket, forgetDraft, noteDraftHeader, parseDraftMark, sourceText, watchDraftSource } from './draftSource.ts'

function reply(mark: string | null): Response {
  const headers = new Headers()
  if (mark !== null) headers.set('X-Capa-Draft', mark)
  return new Response('{}', { headers })
}

afterEach(() => draftStore.setState({ mark: null, seq: 0 }))

describe('탭 편집본 표지', () => {
  it('머리 글을 읽는다 — 「-」 는 편집 없음, 없거나 꼴 밖이면 모름', () => {
    expect(parseDraftMark('-')).toBeNull()
    expect(parseDraftMark(null)).toBeUndefined()
    expect(parseDraftMark('abc')).toBeUndefined()
    expect(parseDraftMark('d1.3.rev-1')).toEqual({ id: 'd1', epoch: 3, revision: 'rev-1' })
  })

  it('적용한 편집이 그 리비전 위에 있을 때만 계산 대상이 draft 다', () => {
    expect(sourceText('r1')).toBe('revision:r1')
    noteDraftHeader(reply('d1.1.r1'), draftTicket())
    expect(sourceText('r1')).toBe('draft:d1')
    // 다른 리비전을 불러온 뒤(편집본은 옛 리비전) — 저장된 리비전으로 묻는다.
    expect(sourceText('r2')).toBe('revision:r2')
    noteDraftHeader(reply('-'), draftTicket())
    expect(sourceText('r1')).toBe('revision:r1')
  })

  it('같은 편집본의 옛 판 · 먼저 보낸 요청의 다른 표지는 늦게 와도 되돌리지 않는다', () => {
    const early = draftTicket()
    const apply = draftTicket()
    noteDraftHeader(reply('d1.2.r1'), apply)
    noteDraftHeader(reply('d1.1.r1'), draftTicket())
    expect(draftStore.getState().mark).toEqual({ id: 'd1', epoch: 2, revision: 'r1' })
    // 버리기 뒤 — 그 앞에 보낸 요청의 옛 표지는 버린다.
    noteDraftHeader(reply('-'), draftTicket())
    noteDraftHeader(reply('d1.2.r1'), early)
    expect(draftStore.getState().mark).toBeNull()
    // 머리 없는 응답(탭 머리 없는 요청)은 표지를 그대로 둔다.
    noteDraftHeader(reply('d2.1.r1'), draftTicket())
    noteDraftHeader(reply(null), draftTicket())
    expect(draftStore.getState().mark?.id).toBe('d2')
    forgetDraft()
    expect(draftStore.getState().mark).toBeNull()
  })

  it('표지가 바뀌면 계산 질의를 낡히고 나 · Guide · 화면 목록은 두며, 같은 표지면 낡히지 않는다', async () => {
    const client = new QueryClient()
    const keys = [['me'], ['guide', 'home'], ['shell', 'manifest'], ['shell', 'status', 'r1', null], ['home', 'view', 'r1']]
    for (const key of keys) client.setQueryData(key, { ok: true })
    const stop = watchDraftSource(client)
    noteDraftHeader(reply('-'), draftTicket())
    expect(keys.map((key) => client.getQueryState(key)?.isInvalidated)).toEqual([false, false, false, false, false])
    noteDraftHeader(reply('d1.1.r1'), draftTicket())
    await Promise.resolve()
    expect(keys.map((key) => client.getQueryState(key)?.isInvalidated)).toEqual([false, false, false, true, true])
    stop()
  })

  it('기준 정보 화면 값은 같은 리비전 편집본의 새 판이면 다시 받고, 다른 리비전 · 편집본이 사라진 표지에는 다시 받지 않는다', async () => {
    const client = new QueryClient()
    const keys = [
      ['reference_data', 'view', 'r1', null, 'RQ_UPEH', '', 0],
      ['reference_data', 'view', 'r0', null, 'RQ_UPEH', '', 0],
    ]
    for (const key of keys) client.setQueryData(key, { ok: true })
    const stop = watchDraftSource(client)
    noteDraftHeader(reply('d5.1.r1'), draftTicket())
    await Promise.resolve()
    expect(keys.map((key) => client.getQueryState(key)?.isInvalidated)).toEqual([true, false])
    client.setQueryData(keys[0] ?? [], { ok: true })
    noteDraftHeader(reply('-'), draftTicket())
    await Promise.resolve()
    expect(keys.map((key) => client.getQueryState(key)?.isInvalidated)).toEqual([false, false])
    stop()
  })

  it('생산 계획 편집본 열기 · 사라진 편집본 번호 질의는 표지가 바뀌어도 다시 받지 않고, 같은 편집본의 새 판이면 다시 받는다', async () => {
    const client = new QueryClient()
    const keys = [
      ['load_conversion', 'ws', 'r1'],
      ['load_conversion', 'conversion', 'd1', 1],
      ['load_conversion', 'conversion', 'd0', 1],
    ]
    for (const key of keys) client.setQueryData(key, { ok: true })
    const stop = watchDraftSource(client)
    noteDraftHeader(reply('d1.2.r1'), draftTicket())
    await Promise.resolve()
    expect(keys.map((key) => client.getQueryState(key)?.isInvalidated)).toEqual([false, true, false])
    // 저장 · 버리기로 편집본이 사라지면(「-」) 그 번호 질의도 두고, 화면이 새 번호로 다시 연다.
    client.setQueryData(keys[1] ?? [], { ok: true })
    noteDraftHeader(reply('-'), draftTicket())
    await Promise.resolve()
    expect(keys.map((key) => client.getQueryState(key)?.isInvalidated)).toEqual([false, false, false])
    stop()
  })
})
