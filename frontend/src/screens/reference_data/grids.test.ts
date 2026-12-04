// Purpose: 기준 정보 편집 표 책 — 조회기간 · 리비전을 바꿔 다시 여는 동안 앞 그리드를 흐리게 남기고(지금 앱 낡음), 새 그리드가 서거나 못 열면 걷는다.
import { describe, expect, it, vi } from 'vitest'
import type { ReferenceDraft } from './api.ts'

const opened = vi.hoisted(() => ({ calls: [] as { table: string; resolve: (state: ReferenceDraft) => void; reject: (error: unknown) => void }[] }))

vi.mock('./api.ts', () => ({
  openReferenceGrid: (table: string) =>
    new Promise<ReferenceDraft>((resolve, reject) => {
      opened.calls.push({ table, resolve, reject })
    }),
}))

const { GridBook } = await import('./grids.ts')

const SHELL = {
  table: 'RQ_UPEH',
  title: 'UPEH',
  keyCols: [{ name: '공정' }],
  valueCols: ['202701'],
  fmt: { kind: 'sig' as const, digits: 6 },
  rows: 1,
  keys: ['A'],
  keyText: [['A']],
  values: [[1]],
}

function draft(id: string): ReferenceDraft {
  return {
    draft_id: id,
    rev: 0,
    gen: 'g1',
    applied: 0,
    draft: { cells: [], bad: [] },
    counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 },
    period: [202701, 202712],
    revision_id: 'r1',
    shell: SHELL,
    edit_id: 'e1',
    content_token: 't1',
  } as unknown as ReferenceDraft
}

const FIRST = { revision: 'r1', period: [202701, 202712] as [number, number] }
const NEXT = { revision: 'r1', period: [202612, 202811] as [number, number] }

describe('기준 정보 편집 표 책', () => {
  it('조회기간을 바꾸면 앞 그리드를 흐리게 남기고(편집 장치는 내주지 않음), 새 그리드가 서면 한 번에 갈아 끼운다', async () => {
    opened.calls.length = 0
    const book = new GridBook()
    book.follow(FIRST)
    const first = book.ensure('RQ_UPEH', FIRST, '실패')
    opened.calls[0]?.resolve(draft('d1'))
    const old = await first
    expect(book.get('RQ_UPEH')).toBe(old)
    expect(book.isHeld('RQ_UPEH')).toBe(false)

    book.follow(NEXT)
    // 다시 여는 동안: 앞 그리드는 세운 목록에 남고(흐림) 작업 줄 단추가 쓰는 살아 있는 그리드는 없다.
    expect(book.get('RQ_UPEH')).toBeUndefined()
    expect(book.isHeld('RQ_UPEH')).toBe(true)
    expect(book.all()).toEqual([old])
    expect(old && book.stale(old)).toBe(true)
    expect(book.pending().size).toBe(0)

    const next = book.ensure('RQ_UPEH', NEXT, '실패')
    opened.calls[1]?.resolve(draft('d2'))
    const fresh = await next
    expect(fresh?.draftId).toBe('d2')
    expect(book.all()).toEqual([fresh])
    expect(book.isHeld('RQ_UPEH')).toBe(false)
    expect(fresh && book.stale(fresh)).toBe(false)
  })

  it('새 그리드를 못 열면 앞 그리드를 걷고 오류를 든다 — 앞 기간 표가 새 기간 표처럼 남지 않는다', async () => {
    opened.calls.length = 0
    const book = new GridBook()
    book.follow(FIRST)
    const first = book.ensure('RQ_UPEH', FIRST, '실패')
    opened.calls[0]?.resolve(draft('d1'))
    await first
    book.follow(NEXT)
    const next = book.ensure('RQ_UPEH', NEXT, '실패')
    opened.calls[1]?.reject(new Error('닿지 않음'))
    await next
    expect(book.isHeld('RQ_UPEH')).toBe(false)
    expect(book.all()).toEqual([])
    expect(book.error('RQ_UPEH')).toBe('실패')
  })

  it('서버가 버린 표(drop — 붙여넣기 · STEP)는 앞 그리드도 남기지 않는다', async () => {
    opened.calls.length = 0
    const book = new GridBook()
    book.follow(FIRST)
    const first = book.ensure('RQ_UPEH', FIRST, '실패')
    opened.calls[0]?.resolve(draft('d1'))
    await first
    book.follow(NEXT)
    book.drop('RQ_UPEH')
    expect(book.isHeld('RQ_UPEH')).toBe(false)
    expect(book.all()).toEqual([])
  })
})
