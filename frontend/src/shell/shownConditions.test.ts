// Purpose: 사이드바 조회 조건 줄 고르기 — 숨은 탭이 알린 옛 리비전 줄이 남지 않는다(B1: PKG PLAN 탭에서 신규 리비전 저장).
import { describe, expect, it } from 'vitest'
import type { ConditionRow, Conditions } from '../api/types.ts'
import { createAppStore } from '../state/app.ts'
import { shownConditions, type NotedConditions } from './shownConditions.ts'

function row(slug: ConditionRow['slug'], value: string): ConditionRow {
  return { slug, name: slug, status: null, value, pending: false }
}

function block(scenario: string, period: string): Conditions {
  return { items: [scenario, period], rows: [row('scenario', scenario), row('period', period)], selected: [202611, 202710] }
}

const decl = { reads_scenario: true, reads_period: true }
const P: readonly [number, number] = [202611, 202710]

describe('사이드바 조회 조건 줄', () => {
  it('리비전이 바뀐 뒤 다시 알리지 않은 화면 줄 대신 껍데기 줄을 쓴다', () => {
    const noted: NotedConditions = { conditions: block('검토 · r3', '✓ 적용'), revision: 'r3', period: P }
    const base = block('검토 · r4', '선택')
    const shown = shownConditions(noted, base, decl, 'r4', P)
    expect(shown?.rows.map((item) => item.value)).toEqual(['검토 · r4', '선택'])
  })

  it('조회기간이 바뀐 뒤에도 옛 화면 줄을 쓰지 않는다', () => {
    const noted: NotedConditions = { conditions: block('검토 · r3', '✓ 적용 · 옛'), revision: 'r3', period: P }
    const shown = shownConditions(noted, block('검토 · r3', '선택 · 새'), decl, 'r3', [202612, 202711])
    expect(shown?.rows[1]?.value).toBe('선택 · 새')
  })

  it('같은 리비전 · 조회기간이면 화면 줄(적용 표지)을 쓰고 시나리오 줄만 껍데기 것으로', () => {
    const noted: NotedConditions = { conditions: block('검토 · r3(화면)', '✓ 적용'), revision: 'r3', period: P }
    const shown = shownConditions(noted, block('검토 · r3', '선택'), decl, 'r3', P)
    expect(shown?.rows.map((item) => item.value)).toEqual(['검토 · r3', '✓ 적용'])
  })

  it('껍데기 줄은 화면이 읽는 칸만 남긴다', () => {
    const shown = shownConditions(undefined, block('검토 · r3', '선택'), { reads_scenario: true, reads_period: false }, 'r3', P)
    expect(shown?.rows.map((item) => item.slug)).toEqual(['scenario'])
  })

  it('저장소는 알린 때의 리비전 · 조회기간을 함께 든다', () => {
    const store = createAppStore()
    store.getState().resolve('r3', P)
    store.getState().noteConditions('load_conversion', block('검토 · r3', '✓ 적용'))
    store.getState().resolve('r4', P)
    const noted = store.getState().screenConditions.load_conversion
    expect(noted?.revision).toBe('r3')
    expect(shownConditions(noted, block('검토 · r4', '선택'), decl, 'r4', P)?.rows[0]?.value).toBe('검토 · r4')
  })

  it('설비 시나리오를 읽는 화면은 시나리오 · 조회기간 뒤 · 화면 줄 앞에 설비 시나리오 줄(B7)', () => {
    const equipment = row('equipment', '운영 일정 · r3')
    const space = { reads_scenario: true, reads_period: true, equipment_scenario: 'session' }
    const shown = shownConditions(undefined, block('검토 · r3', '선택'), space, 'r3', P, equipment)
    expect(shown?.rows.map((item) => item.slug)).toEqual(['scenario', 'period', 'equipment'])
    const noted: NotedConditions = {
      conditions: { items: [], rows: [row('scenario', 's'), row('period', 'p'), row('process', '공정')], selected: [202611, 202710] },
      revision: 'r3',
      period: P,
    }
    const fresh = shownConditions(noted, block('검토 · r3', '선택'), space, 'r3', P, equipment)
    expect(fresh?.rows.map((item) => item.slug)).toEqual(['scenario', 'period', 'equipment', 'process'])
    // 화면이 제 설비 시나리오 줄(equipment_scenario)을 실었으면 더하지 않는다.
    const own: NotedConditions = {
      conditions: { items: [], rows: [row('scenario', 's'), row('equipment_scenario', '운영 일정 · r3'), row('process', '공정')], selected: [202611, 202710] },
      revision: 'r3',
      period: P,
    }
    expect(shownConditions(own, block('검토 · r3', '선택'), space, 'r3', P, equipment)?.rows.map((item) => item.slug)).toEqual([
      'scenario',
      'equipment_scenario',
      'process',
    ])
    // 설비 시나리오를 읽지 않는 화면에는 서지 않는다.
    expect(shownConditions(undefined, block('검토 · r3', '선택'), decl, 'r3', P, equipment)?.rows).toHaveLength(2)
  })

  it('화면이 알린 공통 줄 여부(ConditionTabs)를 따른다 — Space 기본 색 기준은 설비 시나리오 줄만', () => {
    const equipment = row('equipment', '운영 일정 · r3')
    const space = { reads_scenario: true, reads_period: true, equipment_scenario: 'session' }
    const off = shownConditions(undefined, block('검토 · r3', '선택'), space, 'r3', P, equipment, { scenario: false, period: false })
    expect(off?.rows.map((item) => item.slug)).toEqual(['equipment'])
    const periodOnly = shownConditions(undefined, block('검토 · r3', '선택'), space, 'r3', P, equipment, { scenario: false, period: true })
    expect(periodOnly?.rows.map((item) => item.slug)).toEqual(['period', 'equipment'])
  })

  it('화면이 제 줄(공정)만 알린 탭은 그 탭이 읽는 공통 줄을 껍데기 줄로 앞에 세운다 — 읽지 않는 탭은 세우지 않는다', () => {
    const equipment = row('equipment', '운영 일정 · r3')
    const decl2 = { reads_scenario: false, reads_period: false, equipment_scenario: 'session' }
    const noted: NotedConditions = { conditions: { items: [], rows: [row('process', 'Mold')], selected: [202611, 202710] }, revision: 'r3', period: P }
    const base = block('검토 · r3', '선택')
    const gap = shownConditions(noted, base, decl2, 'r3', P, equipment, { scenario: true, period: true })
    expect(gap?.rows.map((item) => item.slug)).toEqual(['scenario', 'period', 'equipment', 'process'])
    const main = shownConditions(noted, base, decl2, 'r3', P, equipment, { scenario: false, period: false })
    expect(main?.rows.map((item) => item.slug)).toEqual(['equipment', 'process'])
    // 화면이 공통 줄까지 알렸으면 그 줄(적용 표지)을 쓴다 — 두 번 세우지 않는다.
    const own: NotedConditions = { ...noted, conditions: { ...noted.conditions, rows: [row('period', '✓ 적용'), row('process', 'Mold')] } }
    const both = shownConditions(own, base, decl2, 'r3', P, equipment, { scenario: true, period: true })
    expect(both?.rows.map((item) => item.value)).toEqual(['검토 · r3', '✓ 적용', '운영 일정 · r3', 'Mold'])
  })

  it('다시 읽는 동안(조회기간을 바꿔 받는 중)은 화면 줄을 앞 줄 그대로 남긴다 — 시나리오 · 조회기간은 껍데기 줄(새 값)', () => {
    const noted: NotedConditions = {
      conditions: { items: [], rows: [row('scenario', 's · 화면'), row('period', '✓ 적용 · 옛'), row('process', '전체 24공정')], selected: [202611, 202710] },
      revision: 'r3',
      period: P,
    }
    const next: readonly [number, number] = [202612, 202711]
    // 다 읽은 뒤(알림 없음)에는 앞 줄을 쓰지 않는다 — 숨은 탭이 남긴 옛 줄이 서지 않게(B1 그대로).
    expect(shownConditions(noted, block('검토 · r3', '선택 · 새'), decl, 'r3', next)?.rows.map((item) => item.slug)).toEqual(['scenario', 'period'])
    const keep = shownConditions(noted, block('검토 · r3', '선택 · 새'), decl, 'r3', next, null, undefined, 'keep')
    expect(keep?.rows.map((item) => [item.value, item.stale ?? false])).toEqual([
      ['검토 · r3', false],
      ['선택 · 새', false],
      ['전체 24공정', false],
    ])
    // 화면이 흐리라 하면(지금 앱이 계산 뒤에 그리는 칸) 화면 줄만 흐린다.
    const dim = shownConditions(noted, block('검토 · r3', '선택 · 새'), decl, 'r3', next, null, undefined, 'dim')
    expect(dim?.rows.map((item) => item.stale ?? false)).toEqual([false, false, true])
  })

  it('같은 조건으로 다시 읽는 동안(흐리라 할 때)도 화면 줄만 흐린다', () => {
    const noted: NotedConditions = {
      conditions: { items: [], rows: [row('scenario', 's'), row('period', '✓ 적용'), row('process', '공정'), row('equipment_scenario', '운영 일정')], selected: [202611, 202710] },
      revision: 'r3',
      period: P,
    }
    const dim = shownConditions(noted, block('검토 · r3', '선택'), decl, 'r3', P, null, undefined, 'dim')
    expect(dim?.rows.map((item) => [item.slug, item.stale ?? false])).toEqual([
      ['scenario', false],
      ['period', false],
      ['process', true],
      ['equipment_scenario', true],
    ])
    expect(shownConditions(noted, block('검토 · r3', '선택'), decl, 'r3', P, null, undefined, null)?.rows.some((item) => item.stale)).toBe(false)
  })

  it('계산 앞에 조회기간을 정하는 화면은 다시 읽는 동안 껍데기 조회기간 줄 표지를 「✓ 적용 · …」 으로(지금 회차 중 글 — 10차)', () => {
    const noted: NotedConditions = { conditions: block('검토 · r3', '✓ 적용 · 옛'), revision: 'r3', period: P }
    const early = { icon: 'check_circle', text: '적용 · 26.12–28.11' }
    const base = block('검토 · r3', '선택 · 새')
    const next: readonly [number, number] = [202612, 202811]
    const shown = shownConditions(noted, base, decl, 'r3', next, null, undefined, 'keep', early)
    expect(shown?.rows.find((item) => item.slug === 'period')?.status).toEqual(early)
    // 알린 줄이 맞으면(다 읽음) 화면 줄 그대로 — 계산 앞 표지는 쓰지 않는다.
    const settled = shownConditions(noted, base, decl, 'r3', P, null, undefined, null, early)
    expect(settled?.rows[1]?.status).toBeNull()
    expect(settled?.rows[1]?.value).toBe('✓ 적용 · 옛')
  })
})
