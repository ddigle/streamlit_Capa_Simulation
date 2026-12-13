// Purpose: 시험 — 알림 칸 — 상태 알림은 지문이 바뀔 때만 · 같은 사건 알림은 한 줄 · 한 칸 「×n」(T7).
import { describe, expect, it } from 'vitest'
import type { AlertNote } from '../api/types.ts'
import { createAlertsStore, eventKey, kept, LOG_LIMIT, NO_FILTER, unreadLevel, visibleRows, type AlarmRow } from './alerts.ts'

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

  it('표지가 같은 사건 알림은 한 번만, 표지 없는 사건은 매번 — 같은 코드 + 짧은 글이면 한 줄에 횟수를 올린다', () => {
    const store = createAlertsStore(false)
    const told: AlertNote = { code: 'FL-02', kind: 'event', level: 'info', short: 's', full: 'f', scope: 'missing:x' }
    store.getState().ingest([told], page)
    store.getState().ingest([told], page)
    expect(store.getState().rows).toHaveLength(1)
    const plain: AlertNote = { code: 'FL-01', kind: 'event', level: 'info', short: 's', full: 'f' }
    store.getState().ingest([plain], page)
    store.getState().ingest([plain], page)
    expect(store.getState().rows.map((row) => [row.code, row.n])).toEqual([
      ['FL-02', 1],
      ['FL-01', 2],
    ])
    const paged: AlertNote = { id: 'page-abc', code: 'ST-20', kind: 'event', level: 'error', short: 's', full: 'f' }
    store.getState().ingest([paged], page)
    store.getState().ingest([paged], page)
    expect(store.getState().rows.map((row) => [row.code, row.n])).toEqual([
      ['FL-02', 1],
      ['FL-01', 2],
      ['ST-20', 1],
    ])
  })

  it('한 상태 코드는 알림창 한 칸 — 같은 코드 + 범위가 새 지문으로 오면 앞 칸을 걷고 새 칸이 구석에 선다(지금 showPopup 의 같은 열쇠)', () => {
    const store = createAlertsStore(false)
    const other: AlertNote = { code: 'ST-02', kind: 'state', level: 'check', short: '다른 코드', full: 'f', scope: 'scope-a', fp: 'z', active: true }
    store.getState().ingest([state('a'), other], page, 1000)
    const [first, second] = store.getState().rows.map((row) => row.id)
    expect(store.getState().toasts).toEqual([first, second])
    store.getState().ingest([state('b')], page, 2000)
    const fresh = store.getState().rows.at(-1)?.id
    expect(store.getState().toasts).toEqual([second, fresh])
    // 해소 뒤 다시 서도(새 지문) 떠 있던 앞 칸은 걷힌다 — 범위 열쇠 하나에 칸 하나.
    store.getState().ingest([state('', false)], page, 3000)
    store.getState().ingest([state('c')], page, 4000)
    expect(store.getState().toasts).toEqual([second, store.getState().rows.at(-1)?.id])
    // 줄이 선 까닭(로그 계기 기본 글) — 처음 · 해소 뒤 다시는 new, 같은 범위 새 지문은 change.
    expect(store.getState().rows.filter((row) => row.code === 'ST-01').map((row) => row.opened)).toEqual(['new', 'change', 'new'])
  })

  it('보관은 12시간 · 200줄', () => {
    const now = 100 * 3600_000
    const rows = Array.from({ length: 250 }, (_v, index) => ({ id: String(index), at: now - index * 1000 }) as AlarmRow)
    expect(kept(rows, now)).toHaveLength(LOG_LIMIT)
    expect(kept([{ id: 'old', at: now - 13 * 3600_000 } as AlarmRow], now)).toHaveLength(0)
  })
})

describe('같은 사건 알림 묶기 — 지금 alert_center eventKey · isRepeat · writeEventRow(T7 · shell-05)', () => {
  const event = (short: string, extra: Partial<AlertNote> = {}): AlertNote => ({ code: 'TAB-01', kind: 'event', level: 'action', short, full: `${short} 전문`, ...extra })

  it('Alarm 줄은 시간 창 없이 코드 + 짧은 글로 묶이고, 마지막 시각 · 안 읽음 · 글 · 자리는 새 알림의 것, 줄은 가장 새 것 자리로 간다', () => {
    const store = createAlertsStore(false)
    store.getState().ingest([event('상한')], { title: 'HOME', href: '' }, 1000)
    store.getState().ingest([event('다른 글')], page, 2000)
    store.getState().readAll()
    store.getState().ingest([event('상한', { full: '새 전문', target: { kind: 'check', scenario: 'S', revision: 'R' } })], page, 5 * 3600_000)
    const rows = store.getState().rows
    expect(rows.map((row) => [row.short, row.n, row.at, row.first, row.read])).toEqual([
      ['다른 글', 1, 2000, 2000, true],
      ['상한', 2, 5 * 3600_000, 1000, false],
    ])
    expect(rows[1]).toMatchObject({ full: '새 전문', page: 'Static Capa', href: 'static_capa', target: { kind: 'check', scenario: 'S', revision: 'R' } })
    // 대상 · 표가 없는 같은 알림은 앞 대상을 지우지 않는다(지금 freshenEventRow).
    store.getState().ingest([event('상한')], page, 5 * 3600_000 + 1)
    expect(store.getState().rows[1]?.target).toEqual({ kind: 'check', scenario: 'S', revision: 'R' })
    // 짧은 글이 다르면 다른 알림이다.
    expect(store.getState().rows.map((row) => row.short)).toEqual(['다른 글', '상한'])
  })

  it('알림창 「×n」 은 앞 칸이 떠 있거나 보인 뒤 걷힌 지 반복 창(60초) 안일 때만 이어지고, 그 밖이면 새 칸(×1)이다', () => {
    const store = createAlertsStore(false)
    store.getState().ingest([event('상한')], page, 0)
    const id = store.getState().rows[0]?.id ?? ''
    store.getState().ingest([event('상한')], page, 1000)
    expect(store.getState().live[id]).toMatchObject({ burst: 2, repeat: true, serial: 2 })
    store.getState().dismiss(id, true, 16_000)
    store.getState().ingest([event('상한')], page, 16_000 + 60_000)
    expect(store.getState().live[id]).toMatchObject({ burst: 3, repeat: true })
    expect(store.getState().toasts).toEqual([id])
    store.getState().dismiss(id, true, 100_000)
    store.getState().ingest([event('상한')], page, 100_000 + 60_001)
    expect(store.getState().live[id]).toMatchObject({ burst: 1, repeat: false })
    // Alarm 줄 횟수는 창과 무관하게 오른다.
    expect(store.getState().rows[0]?.n).toBe(4)
  })

  it('반복 창은 서버 값을 따른다(configure)', () => {
    const store = createAlertsStore(false)
    store.getState().configure(5000)
    store.getState().ingest([event('상한')], page, 0)
    const id = store.getState().rows[0]?.id ?? ''
    store.getState().dismiss(id, true, 1000)
    store.getState().ingest([event('상한')], page, 6001)
    expect(store.getState().live[id]).toMatchObject({ burst: 1, repeat: false })
  })

  it('다시 선 칸은 구석(맨 끝)으로 옮고, 넘침이 곧바로 걷은(보인 적 없는) 칸은 반복 창을 열지 않는다', () => {
    const store = createAlertsStore(false)
    store.getState().ingest([event('상한'), event('둘'), event('셋')], page, 0)
    const [first] = store.getState().toasts
    store.getState().ingest([event('상한')], page, 500)
    expect(store.getState().toasts.at(-1)).toBe(first)
    expect(store.getState().toasts).toHaveLength(3)
    // 보인 적 없이 걷힘(seen 거짓) — 걷힌 시각을 적지 않아 다음 같은 알림은 새 칸이다.
    store.getState().ingest([event('넷')], page, 600)
    const fourth = store.getState().placed ?? ''
    store.getState().dismiss(fourth, false, 600)
    store.getState().ingest([event('넷')], page, 700)
    expect(store.getState().live[fourth]).toMatchObject({ burst: 1, repeat: false })
  })

  it('넘침은 알림마다 걷는다 — 한 번에 들어온 앞 알림이 다음 알림의 넘침으로 걷히면 보였던 칸(반복 창 엶), 들어오며 곧바로 걷힌 칸은 보인 적 없음(지금 showPopup · hidePopup 의 seen)', () => {
    const store = createAlertsStore(false)
    const check = (short: string): AlertNote => ({ code: 'CK-01', kind: 'event', level: 'check', short, full: short })
    const info = (short: string): AlertNote => ({ code: 'IN-01', kind: 'event', level: 'info', short, full: short })
    store.getState().ingest([check('하나'), check('둘'), check('셋')], page, 0)
    // 안내 하나는 들어오자마자 가장 낮은 단계라 걷히고(보인 적 없음), 뒤 확인 필요는 가장 먼저 선 확인 필요 칸을 걷는다(보였음).
    store.getState().ingest([info('안내'), check('넷')], page, 100)
    const byShort = (short: string) => store.getState().rows.find((row) => row.short === short)?.id ?? ''
    expect(store.getState().toasts).toEqual([byShort('둘'), byShort('셋'), byShort('넷')])
    expect(store.getState().live[byShort('안내')]?.goneAt).toBeNull()
    expect(store.getState().live[byShort('하나')]?.goneAt).toBe(100)
    // 보인 적 없는 칸의 같은 알림은 새 칸(×1), 보였던 칸의 같은 알림은 반복 창 안이라 「×2」.
    store.getState().ingest([info('안내')], page, 200)
    expect(store.getState().live[byShort('안내')]).toMatchObject({ burst: 1, repeat: false })
    store.getState().ingest([check('하나')], page, 300)
    expect(store.getState().live[byShort('하나')]).toMatchObject({ burst: 2, repeat: true })
  })

  it('상한은 서버 값을 따른다(configure)', () => {
    const store = createAlertsStore(false)
    store.getState().configure(undefined, 2)
    store.getState().ingest([event('하나'), event('둘'), event('셋')], page, 0)
    expect(store.getState().toasts.map((id) => store.getState().rows.find((row) => row.id === id)?.short)).toEqual(['둘', '셋'])
  })

  it('결과 칸(FL-0n)이 결과 아닌 같은 알림으로 다시 서면 보통 칸이다(지금 showPopup 의 resultKey)', () => {
    const store = createAlertsStore(false)
    store.getState().ingest([{ code: 'FL-01', kind: 'event', level: 'info', short: '저장', full: '저장' }], page, 0)
    const id = store.getState().result
    expect(id).not.toBeNull()
    store.getState().ingest([{ code: 'FL-01', kind: 'event', level: 'info', short: '저장', full: '저장', flash: false }], page, 100)
    expect(store.getState().result).toBeNull()
  })

  it('저장본의 옛 줄(횟수 · 처음 시각 없음)은 1 · 마지막 시각으로 읽는다', () => {
    const at = Date.now() - 1000
    window.sessionStorage.setItem('capa-alarm-log-v1', JSON.stringify([{ id: 'old', code: 'X', kind: 'event', level: 'info', short: 's', full: 's', at, read: true }]))
    try {
      const store = createAlertsStore(true)
      expect(store.getState().rows[0]).toMatchObject({ id: 'old', n: 1, first: at })
    } finally {
      window.sessionStorage.removeItem('capa-alarm-log-v1')
    }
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

describe('사건 알림을 풀린 것으로 걷기 — settle(Space 「호기 정보」 칸 막음을 버림, 2026-12-13 보드 D6-BULK ② 나)', () => {
  const cell = (short: string, id: string): AlertNote => ({ id, code: 'EQ-25', kind: 'event', level: 'check', short, full: `${short} 전문` })

  it('그 사건 열쇠의 열린 줄에 해소(조건이 사라짐)를 달고 읽음으로 두며 알림창 칸을 걷는다 — 다른 줄 · 상태 줄은 그대로', () => {
    const store = createAlertsStore(false)
    store.getState().ingest([cell('U-1 반입일정 zz? — 날짜 형식', 'a'), cell('U-2 Qual일정 x — 날짜 형식', 'b'), state('fp1')], page, 1000)
    expect(store.getState().toasts).toHaveLength(3)
    const rev = store.getState().rev
    store.getState().settle([eventKey({ code: 'EQ-25', short: 'U-1 반입일정 zz? — 날짜 형식' })], 2000)
    const [first, second, held] = store.getState().rows
    expect(first).toMatchObject({ resolvedAt: 2000, resolvedWhy: 'gone', read: true })
    expect(second).toMatchObject({ resolvedAt: null, read: false })
    expect(held).toMatchObject({ kind: 'state', resolvedAt: null })
    expect(store.getState().toasts).toEqual([second?.id, held?.id])
    expect(store.getState().rev).toBe(rev + 1)
    // 이미 걷은 줄 · 없는 열쇠는 아무것도 바꾸지 않는다.
    store.getState().settle([eventKey({ code: 'EQ-25', short: 'U-1 반입일정 zz? — 날짜 형식' }), eventKey({ code: 'EQ-25', short: '없음' })], 3000)
    expect(store.getState().rows[0]?.resolvedAt).toBe(2000)
    expect(store.getState().rev).toBe(rev + 1)
  })

  it('같은 사건이 다시 나면(같은 값을 다시 침) 걷은 줄이 다시 열리고 안 읽음 · 새 알림창 칸이다', () => {
    const store = createAlertsStore(false)
    store.getState().ingest([cell('U-1 반입일정 zz? — 날짜 형식', 'a')], page, 1000)
    store.getState().settle([eventKey({ code: 'EQ-25', short: 'U-1 반입일정 zz? — 날짜 형식' })], 2000)
    store.getState().ingest([cell('U-1 반입일정 zz? — 날짜 형식', 'b')], page, 3000)
    const row = store.getState().rows[0]
    expect(row).toMatchObject({ resolvedAt: null, read: false, n: 2 })
    expect(row && 'resolvedWhy' in row).toBe(false)
    expect(store.getState().toasts).toEqual([row?.id])
  })

  it('「닫힌 것 숨김」 은 걷은 사건 줄도 감춘다(닫힌 상태 줄과 같이)', () => {
    const store = createAlertsStore(false)
    store.getState().ingest([cell('U-1 반입일정 zz? — 날짜 형식', 'a'), cell('U-2 Qual일정 x — 날짜 형식', 'b')], page, 1000)
    store.getState().settle([eventKey({ code: 'EQ-25', short: 'U-1 반입일정 zz? — 날짜 형식' })], 2000)
    const shown = visibleRows(store.getState().rows, { ...NO_FILTER, hideResolved: true })
    expect(shown.map((row) => row.short)).toEqual(['U-2 Qual일정 x — 날짜 형식'])
    expect(visibleRows(store.getState().rows, NO_FILTER)).toHaveLength(2)
  })
})
