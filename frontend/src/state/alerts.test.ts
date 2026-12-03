// Purpose: 시험 — 알림 칸 — 상태 알림은 지문이 바뀔 때만.
import { describe, expect, it } from 'vitest'
import type { AlertNote } from '../api/types.ts'
import { createAlertsStore, kept, LOG_LIMIT, unreadLevel, type AlarmRow } from './alerts.ts'

const page = { title: 'Static Capa', href: 'static_capa' }
const state = (fp: string, active = true): AlertNote => ({
  code: 'ST-01',
  kind: 'state',
  level: 'check',
  short: `짧은 글 ${fp}`,
  full: '전문',
  scope: 'scope-a',
  fp: active ? fp : '',
  active,
})

describe('알림 칸 — 상태 알림은 지문이 바뀔 때만', () => {
  it('같은 지문은 다시 띄우지 않고, 바뀌면 새 줄 · 앞 줄은 닫힘, 사라지면 해소', () => {
    const store = createAlertsStore(false)
    store.getState().ingest([state('a')], page, 1000)
    store.getState().ingest([state('a')], page, 2000)
    expect(store.getState().rows).toHaveLength(1)
    expect(store.getState().toasts).toHaveLength(1)
    store.getState().ingest([state('b')], page, 3000)
    const rows = store.getState().rows
    expect(rows).toHaveLength(2)
    expect(rows[0]?.resolvedAt).toBe(3000)
    store.getState().ingest([state('', false)], page, 4000)
    expect(store.getState().rows[1]?.resolvedAt).toBe(4000)
    store.getState().ingest([state('', false)], page, 5000)
    expect(store.getState().rows).toHaveLength(2)
    // 닫힌 까닭 — 내용 바뀜(같은 범위 새 지문) · 해소(조건이 사라짐)(지금 alert_center resolvedWhy).
    expect(store.getState().rows.map((row) => row.resolvedWhy)).toEqual(['changed', 'gone'])
  })

  it('범위가 바뀌어 닫힌 줄은 까닭이 범위 바뀜이다(패널 「범위 바뀜」 — 지금 alert_center)', () => {
    const store = createAlertsStore(false)
    store.getState().ingest([state('a')], page, 1000)
    store.getState().ingest([{ ...state('', false), scope: 'scope-b' }], page, 2000)
    expect(store.getState().rows.map((row) => [row.resolvedAt, row.resolvedWhy])).toEqual([[2000, 'scope']])
    expect(store.getState().toasts).toEqual([])
  })

  it('같은 코드의 다른 범위가 오면 앞 범위의 열린 줄은 닫히고 그 알림창 칸이 걷힌다(지금 alert_center 「범위가 바뀜」)', () => {
    const store = createAlertsStore(false)
    const other: AlertNote = { code: 'ST-02', kind: 'state', level: 'check', short: '다른 코드', full: 'f', scope: 'scope-a', fp: 'z', active: true }
    store.getState().ingest([state('a'), other], page, 1000)
    expect(store.getState().toasts).toHaveLength(2)
    // 저장으로 리비전 쌍이 옮아 범위가 바뀐 꺼진 표지 — 앞 범위 줄을 닫는다(같은 범위 표지가 오지 않아도).
    store.getState().ingest([{ ...state('', false), scope: 'scope-b' }], page, 2000)
    const [first, stays] = store.getState().rows
    expect(first?.resolvedAt).toBe(2000)
    expect(stays?.resolvedAt).toBeNull()
    expect(store.getState().toasts).toEqual([stays?.id])
    // 앞 범위가 다시 같은 지문으로 서면 새 줄이다(닫힌 범위는 지문을 쥐지 않는다).
    store.getState().ingest([state('a')], page, 3000)
    expect(store.getState().rows).toHaveLength(3)
    expect(store.getState().rows[2]?.resolvedAt).toBeNull()
  })

  it('표지가 같은 사건 알림은 한 번만, 표지 없는 사건은 매번', () => {
    const store = createAlertsStore(false)
    const told: AlertNote = { code: 'FL-02', kind: 'event', level: 'info', short: 's', full: 'f', scope: 'missing:x' }
    store.getState().ingest([told], page)
    store.getState().ingest([told], page)
    expect(store.getState().rows).toHaveLength(1)
    const plain: AlertNote = { code: 'FL-01', kind: 'event', level: 'info', short: 's', full: 'f' }
    store.getState().ingest([plain], page)
    store.getState().ingest([plain], page)
    expect(store.getState().rows).toHaveLength(3)
    const paged: AlertNote = { id: 'page-abc', code: 'ST-20', kind: 'event', level: 'error', short: 's', full: 'f' }
    store.getState().ingest([paged], page)
    store.getState().ingest([paged], page)
    expect(store.getState().rows).toHaveLength(4)
  })

  it('보관은 12시간 · 200줄', () => {
    const now = 100 * 3600_000
    const rows = Array.from({ length: 250 }, (_v, index) => ({ id: String(index), at: now - index * 1000 }) as AlarmRow)
    expect(kept(rows, now)).toHaveLength(LOG_LIMIT)
    expect(kept([{ id: 'old', at: now - 13 * 3600_000 } as AlarmRow], now)).toHaveLength(0)
  })
})

describe('Alarm 배지 색 — 안 읽은 줄 가운데 가장 무거운 단계(지금 badgeOf)', () => {
  it('조치 필요만 안 읽었으면 action, 오류가 섞이면 error, 읽은 줄은 세지 않고 없으면 null', () => {
    expect(unreadLevel([{ level: 'action' }, { level: 'info', read: true }])).toBe('action')
    expect(unreadLevel([{ level: 'check' }, { level: 'error' }, { level: 'action' }])).toBe('error')
    expect(unreadLevel([{ level: 'error', read: true }, { level: 'check' }])).toBe('check')
    expect(unreadLevel([{ level: 'error', read: true }])).toBeNull()
  })
})
