// Purpose: 탭 상한 사건 알림 — 지금 탭 줄 shortText 와 같은 짧은 글, 알림 칸에 TAB-01 한 줄(B3) · 거듭 누르면 「×n」 한 칸(T7).
import { describe, expect, it } from 'vitest'
import { createAlertsStore } from '../state/alerts.ts'
import { fill, shortText } from './PageTabs.tsx'

describe('탭 상한 알림', () => {
  it('짧은 글은 빈칸을 접고 길면 말줄임으로 끊는다', () => {
    expect(shortText('탭은  10개까지\n엽니다', 60)).toBe('탭은 10개까지 엽니다')
    const long = '가'.repeat(70)
    expect(shortText(long, 60)).toBe(`${'가'.repeat(59)}…`)
  })

  it('같은 상한 알림을 거듭 누르면 알림 칸 한 줄 · 알림창 한 칸에 「×2」 로 묶인다(지금 alert_center — shell-05)', () => {
    const store = createAlertsStore(false)
    const full = fill('탭은 {max}개까지 엽니다 — 「{label}」 화면을 열려면 안 쓰는 탭을 닫아 주세요.', { max: 10, label: 'Dynamic Capa' })
    const note = { code: 'TAB-01', kind: 'event' as const, level: 'action' as const, short: shortText(full, 60), full }
    store.getState().ingest([note], { title: '생산 진도', href: 'production_progress' }, 1000)
    store.getState().ingest([note], { title: '생산 진도', href: 'production_progress' }, 2500)
    const rows = store.getState().rows
    expect(rows.map((row) => [row.code, row.level, row.page, row.n])).toEqual([['TAB-01', 'action', '생산 진도', 2]])
    const id = rows[0]?.id ?? ''
    expect(store.getState().toasts).toEqual([id])
    expect(store.getState().live[id]).toMatchObject({ burst: 2, repeat: true })
  })
})
