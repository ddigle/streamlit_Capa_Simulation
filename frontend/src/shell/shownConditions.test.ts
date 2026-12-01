// 사이드바 조회 조건 줄 고르기 — 숨은 탭이 알린 옛 리비전 줄이 남지 않는다(B1: PKG PLAN 탭에서 신규 리비전 저장).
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
})
