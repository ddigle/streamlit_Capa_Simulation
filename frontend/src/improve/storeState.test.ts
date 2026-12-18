// Purpose: 시험 — 개선 카드 저장 상태 → 「데이터 Error」 표지(알림 코드 · 글 · 둘째 칸)와 짝 오류 사건 알림(같은 코드 · 글은 탭에 한 번), 쓰기 잠금 까닭의 차례를 본다.
import { renderHook } from '@testing-library/react'
import { beforeEach, describe, expect, it } from 'vitest'
import { alertsStore } from '../state/alerts.ts'
import { MARK_TEXT, storeMark, useStoreAlarm, writeLocked } from './storeState.ts'
import type { ImproveCan, ImproveStore } from './types.ts'

const NEXT = 'Alarm 확인 필요'
const ready: ImproveStore = { state: 'ready', error: null, next: null, why: null }
const unreadable: ImproveStore = { state: 'ready', error: { code: 'unreadable', mark: MARK_TEXT }, next: NEXT, why: '개선 카드 저장소를 읽지 못했습니다' }
const unset: ImproveStore = { state: 'unset', error: null, next: NEXT, why: '개선 카드 저장소 설정이 맞지 않습니다' }
const open: ImproveCan = { write: true, manage: false, categories: false, why: null }
const shut: ImproveCan = { write: false, manage: false, categories: false, why: 'DEMO 서버 까닭' }
const PAGE = { title: '개선 지도', href: 'improve_map' }

beforeEach(() => {
  alertsStore.setState({ rows: [], toasts: [], result: null, seen: {} })
})

describe('「데이터 Error」 표지', () => {
  it('읽기 실패 낱말마다 알림 코드가 정해지고 글은 서버 표지 글 · 둘째 칸은 서버 next 다', () => {
    expect(storeMark(unreadable)).toEqual({ code: 'IM-08', text: MARK_TEXT, next: NEXT })
    expect(storeMark({ state: 'read', error: { code: 'store_down', mark: 'DEMO 표지' }, next: NEXT, why: 'DEMO' })).toEqual({ code: 'FL-04', text: 'DEMO 표지', next: NEXT })
    expect(storeMark({ ...unreadable, error: { code: 'too_new', mark: MARK_TEXT } })?.code).toBe('FL-03')
  })

  it('자리가 정해지지 않으면 FL-04 · 「데이터 Error」, 그 밖은 표지가 없다', () => {
    expect(storeMark(unset)).toEqual({ code: 'FL-04', text: '데이터 Error', next: NEXT })
    expect(storeMark(ready)).toBeNull()
    expect(storeMark({ ...ready, state: 'off' })).toBeNull()
    expect(storeMark({ ...ready, state: 'read' })).toBeNull()
  })
})

describe('짝 오류 사건 알림', () => {
  const rows = () => alertsStore.getState().rows.map((row) => [row.code, row.kind, row.level, row.short]).sort((a, b) => String(a[0]).localeCompare(String(b[0])))

  it('표지가 서면 까닭을 그 코드의 오류 사건 알림으로 내고, 같은 코드 · 글은 다시 그리거나 다른 화면이 열어도 한 번이다', () => {
    const hook = renderHook(({ store }: { store: ImproveStore | null }) => useStoreAlarm(store, PAGE), { initialProps: { store: unreadable as ImproveStore | null } })
    expect(rows()).toEqual([['IM-08', 'event', 'error', '개선 카드 저장소를 읽지 못했습니다']])
    hook.rerender({ store: { ...unreadable } })
    hook.rerender({ store: null })
    renderHook(() => useStoreAlarm(unreadable, { title: '카드 목록', href: 'improve_cards' }))
    expect(rows()).toHaveLength(1)
    hook.rerender({ store: unset })
    expect(rows()).toEqual([
      ['FL-04', 'event', 'error', '개선 카드 저장소 설정이 맞지 않습니다'],
      ['IM-08', 'event', 'error', '개선 카드 저장소를 읽지 못했습니다'],
    ])
  })

  it('표지가 없으면(ready · off · read) 알림을 내지 않는다', () => {
    renderHook(() => useStoreAlarm(ready, PAGE))
    renderHook(() => useStoreAlarm({ ...ready, state: 'off' }, PAGE))
    renderHook(() => useStoreAlarm(null, PAGE))
    expect(rows()).toEqual([])
  })
})

describe('쓰기 잠금 까닭', () => {
  it('자리 없음 · 읽기 실패가 먼저(까닭은 서버 store.why — 없으면 표지 글)이고 그 밖은 서버 까닭이다', () => {
    expect(writeLocked(unset, shut)).toBe('개선 카드 저장소 설정이 맞지 않습니다')
    expect(writeLocked(unreadable, open)).toBe('개선 카드 저장소를 읽지 못했습니다')
    expect(writeLocked({ ...unreadable, why: null }, open)).toBe(MARK_TEXT)
    expect(writeLocked({ ...ready, state: 'read' }, shut)).toBe('DEMO 서버 까닭')
    expect(writeLocked(ready, open)).toBeNull()
  })
})
