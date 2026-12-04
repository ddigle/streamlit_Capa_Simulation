// Purpose: 시험 — 가용설비 Main 공정소분류가 지금처럼 조회 조건 패널의 공용 공정 칸(따라감 화면 「가용설비」 · 여러 개)인지: 따라감 표 · 알린 줄 걷기 · 패널 차례.
import { describe, expect, it } from 'vitest'
import type { ConditionRow, Conditions } from '../../api/types.ts'
import { shownConditions } from '../../shell/shownConditions.ts'
import { createAppStore } from '../../state/app.ts'
import { FOLLOWERS, nextValues } from '../../state/sharedProcess.ts'

function row(slug: ConditionRow['slug'], value: string): ConditionRow {
  return { slug, name: slug, status: null, value, pending: false }
}

const P: readonly [number, number] = [202611, 202710]
const BASE: Conditions = { items: [], rows: [row('scenario', '검토 · r3'), row('period', '선택')], selected: [202611, 202710] }
const DECL = { reads_scenario: false, reads_period: false, equipment_scenario: '설비 시나리오' }

describe('가용설비 — 공용 공정 따라감(지금 shared_process.FOLLOWERS)', () => {
  it('출처 이름 「가용설비」 · 여러 개 고름', () => {
    expect(FOLLOWERS.available_equipment_status).toEqual({ name: '가용설비', mode: 'multi' })
  })

  it('판 「적용」 은 지금 apply_from_screen — 이 화면에 없는 값은 남기고, 모두 켜면 이 화면 몫은 전체', () => {
    expect(nextValues(['Saw', '없는 공정'], ['Mold'], ['Saw', 'Mold', 'DA'])).toEqual(['Mold', '없는 공정'])
    expect(nextValues([], ['Saw', 'Mold', 'DA'], ['Saw', 'Mold', 'DA'])).toEqual([])
  })
})

describe('가용설비 — 조회 조건 패널 공정 줄은 Summary › Main 을 볼 때만', () => {
  it('Main 이 알린 공정 줄은 설비 시나리오 줄 뒤에 선다(지금 패널 차례 — 설비 시나리오 → 공정)', () => {
    const store = createAppStore()
    store.getState().resolve('r3', P)
    store.getState().noteConditions('available_equipment_status', {
      items: ['공정', '전체 24공정'],
      rows: [row('process', '전체 24공정')],
      selected: [202611, 202710],
    })
    const noted = store.getState().screenConditions.available_equipment_status
    const equipment = row('equipment', '운영 일정 · r3')
    const shown = shownConditions(noted, BASE, DECL, 'r3', P, equipment, { scenario: false, period: false })
    expect(shown?.rows.map((item) => item.slug)).toEqual(['equipment', 'process'])
  })

  it('다른 탭으로 가면 알린 줄을 걷어 껍데기 줄(탭마다 공통 줄)로 돌아간다 — 공정 줄 없음', () => {
    const store = createAppStore()
    store.getState().resolve('r3', P)
    store.getState().noteConditions('available_equipment_status', { items: [], rows: [row('process', 'Mold')], selected: [202611, 202710] })
    store.getState().forgetConditions('available_equipment_status')
    expect(store.getState().screenConditions.available_equipment_status).toBeUndefined()
    const shown = shownConditions(
      store.getState().screenConditions.available_equipment_status,
      BASE,
      DECL,
      'r3',
      P,
      row('equipment', '운영 일정 · r3'),
      { scenario: true, period: true },
    )
    expect(shown?.rows.map((item) => item.slug)).toEqual(['scenario', 'period', 'equipment'])
    // 없는 화면을 걷어도 그대로(같은 객체).
    const before = store.getState().screenConditions
    store.getState().forgetConditions('available_equipment_status')
    expect(store.getState().screenConditions).toBe(before)
  })
})
