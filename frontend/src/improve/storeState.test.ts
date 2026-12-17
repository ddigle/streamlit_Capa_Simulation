// Purpose: 시험 — 개선 카드 저장 상태 → 「데이터 Error」 표지(알림 코드 · 글)와 쓰기 잠금 까닭의 차례를 본다.
import { describe, expect, it } from 'vitest'
import { MARK_TEXT, storeMark, writeLocked } from './storeState.ts'
import type { ImproveCan, ImproveStore } from './types.ts'

const ready: ImproveStore = { state: 'ready', error: null }
const open: ImproveCan = { write: true, manage: false, categories: false, why: null }
const shut: ImproveCan = { write: false, manage: false, categories: false, why: 'DEMO 서버 까닭' }

describe('「데이터 Error」 표지', () => {
  it('읽기 실패 낱말마다 알림 코드가 정해지고 글은 서버 표지 글이다', () => {
    expect(storeMark({ state: 'ready', error: { code: 'unreadable', mark: MARK_TEXT } })).toEqual({ code: 'IM-08', text: MARK_TEXT, next: null })
    expect(storeMark({ state: 'read', error: { code: 'store_down', mark: 'DEMO 표지' } })).toEqual({ code: 'FL-04', text: 'DEMO 표지', next: null })
    expect(storeMark({ state: 'ready', error: { code: 'too_new', mark: MARK_TEXT } })?.code).toBe('FL-03')
  })

  it('자리가 정해지지 않으면 FL-04 · 「데이터 Error」, 그 밖은 표지가 없다', () => {
    expect(storeMark({ state: 'unset', error: null })).toEqual({ code: 'FL-04', text: '데이터 Error', next: null })
    expect(storeMark(ready)).toBeNull()
    expect(storeMark({ state: 'off', error: null })).toBeNull()
    expect(storeMark({ state: 'read', error: null })).toBeNull()
  })
})

describe('쓰기 잠금 까닭', () => {
  it('자리 없음 · 읽기 실패가 먼저이고 그 밖은 서버 까닭이다', () => {
    expect(writeLocked({ state: 'unset', error: null }, shut)).toBe(MARK_TEXT)
    expect(writeLocked({ state: 'ready', error: { code: 'unreadable', mark: MARK_TEXT } }, open)).toBe(MARK_TEXT)
    expect(writeLocked({ state: 'read', error: null }, shut)).toBe('DEMO 서버 까닭')
    expect(writeLocked(ready, open)).toBeNull()
  })
})
