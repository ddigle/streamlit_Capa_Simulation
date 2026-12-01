// 사이드바 조회 조건 줄을 고른다 — 화면이 알린 줄(그 화면 계산에 쓴 조건)과 껍데기 상태 줄(지금 리비전 · 조회기간) 가운데.
// 화면이 알린 줄은 알린 때의 리비전 · 조회기간이 지금과 같을 때만 쓴다 — 숨은 탭(생산 계획 PKG PLAN 탭에서 신규 리비전
// 저장 · 다른 화면에서 불러오기)은 다시 알리지 않으므로 옛 리비전 줄이 남는다. 시나리오 줄은 앱 전체 값이라 지금 앱처럼
// 껍데기 줄(사이드바가 활성 시나리오로 그리는 줄)을 늘 앞세운다.
import type { ConditionRow, Conditions } from '../api/types.ts'

export type NotedConditions = {
  conditions: Conditions
  revision: string | null
  period: readonly [number, number] | null
}

type Decl = { reads_scenario: boolean; reads_period: boolean }

function samePeriod(a: readonly [number, number] | null, b: readonly [number, number] | null): boolean {
  if (a === null || b === null) return a === b
  return a[0] === b[0] && a[1] === b[1]
}

export function shownConditions(
  noted: NotedConditions | undefined,
  base: Conditions | undefined,
  decl: Decl | undefined,
  revision: string | null,
  period: readonly [number, number] | null,
): Conditions | undefined {
  const fresh = noted && noted.revision === revision && samePeriod(noted.period, period) ? noted.conditions : undefined
  if (!fresh) {
    if (!base || !decl) return undefined
    return { ...base, rows: base.rows.filter((row) => (row.slug === 'scenario' ? decl.reads_scenario : decl.reads_period)) }
  }
  const shellScenario: ConditionRow | undefined = base?.rows.find((row) => row.slug === 'scenario')
  if (!shellScenario) return fresh
  return { ...fresh, rows: fresh.rows.map((row) => (row.slug === 'scenario' ? shellScenario : row)) }
}
