// Purpose: 사이드바 조회 조건 줄을 고른다 — 화면이 알린 줄(그 화면 계산에 쓴 조건)과 껍데기 상태 줄(지금 리비전 · 조회기간) 가운데.
// 화면이 알린 줄은 알린 때의 리비전 · 조회기간이 지금과 같을 때만 쓴다 — 숨은 탭(생산 계획 PKG PLAN 탭에서 신규 리비전
// 저장 · 다른 화면에서 불러오기)은 다시 알리지 않으므로 옛 리비전 줄이 남는다. 시나리오 줄은 앱 전체 값이라 지금 앱처럼
// 껍데기 줄(사이드바가 활성 시나리오로 그리는 줄)을 늘 앞세운다. 화면이 다시 읽는 동안(ui/stale.ts 「다시 읽는 중」)은 지금 앱처럼
// 시나리오 · 조회기간은 껍데기 줄(새 값)로, 화면 줄(공정 · 설비 시나리오 등)은 알린 앞 줄을 그 자리에 남기고, 화면이 흐리라 하면 흐린다.
// 껍데기 조회기간 줄의 표지는 중립 「선택 · …」 이지만, 지금 앱이 계산 앞에 「✓ 적용 · …」 을 먼저 적는 화면(서버 period_early —
// resolve_effective_months 를 계산 앞에서 부르는 페이지)은 그 표지로 바꿔 둔다(지금 회차 중 글).
// 「Stop」 으로 새 계산을 멈춘 화면(stopped — 누른 때의 값 그대로)은 화면에 남은 앞 결과의 줄을 시나리오 줄까지 그대로 보인다 — 사이드바
// 「✓ 적용」 기간 · 리비전이 화면 결과와 맞는다(개편 progress-stop (가) ⑥ — 지금 앱은 멈춘 회차의 화면과 사이드바가 같음). 다시 읽는 동안은 지금처럼.
import type { ConditionRow, Conditions } from '../api/types.ts'
import type { ReadingRows } from '../ui/stale.ts'

export type NotedConditions = {
  conditions: Conditions
  revision: string | null
  period: readonly [number, number] | null
}

type Decl = { reads_scenario: boolean; reads_period: boolean; equipment_scenario?: string | null }
/** 화면이 지금 탭 · 보기에서 공통 줄(시나리오 · 조회기간)을 읽는가 — 지금 navigation ConditionTabs(가용설비 현황 「Static 대비
 *  일정」 · 「Preference」, Space 현황 색 기준 「필요 단축」). 화면이 알리지 않으면 화면 표 선언 그대로. */
export type CommonRows = { scenario: boolean; period: boolean }

function samePeriod(a: readonly [number, number] | null, b: readonly [number, number] | null): boolean {
  if (a === null || b === null) return a === b
  return a[0] === b[0] && a[1] === b[1]
}

/** 설비 시나리오 줄은 시나리오 · 조회기간 줄 뒤 · 화면 줄(공정 등) 앞이다(지금 패널 차례). 화면이 제 조건 줄에 설비 시나리오
 *  줄을 이미 실었으면(공정 Capa 상세 · 필요 단축 일정 · 제약 시뮬레이션 — slug equipment_scenario) 더하지 않는다. */
function withEquipment(conditions: Conditions, row: ConditionRow | null | undefined, decl: Decl | undefined): Conditions {
  const has = conditions.rows.some((item) => item.slug === 'equipment' || item.slug === 'equipment_scenario')
  if (!row || !decl?.equipment_scenario || has) return conditions
  const at = conditions.rows.filter((item) => item.slug === 'scenario' || item.slug === 'period').length
  return { ...conditions, rows: [...conditions.rows.slice(0, at), row, ...conditions.rows.slice(at)] }
}

export function shownConditions(
  noted: NotedConditions | undefined,
  base: Conditions | undefined,
  decl: Decl | undefined,
  revision: string | null,
  period: readonly [number, number] | null,
  equipment?: ConditionRow | null,
  common?: CommonRows,
  reading?: ReadingRows | null,
  early?: ConditionRow['status'],
  stopped?: boolean,
): Conditions | undefined {
  const fresh = noted && noted.revision === revision && samePeriod(noted.period, period) ? noted.conditions : undefined
  const shared = (slug: ConditionRow['slug']): boolean => slug === 'scenario' || slug === 'period'
  const dimmed = (rows: ConditionRow[]): ConditionRow[] =>
    reading === 'dim' ? rows.map((row) => (shared(row.slug) ? row : { ...row, stale: true })) : rows
  const reads = (slug: ConditionRow['slug']): boolean => {
    if (slug === 'scenario') return common ? common.scenario : (decl?.reads_scenario ?? false)
    if (slug === 'period') return common ? common.period : (decl?.reads_period ?? false)
    return true
  }
  if (!fresh && stopped && noted && !reading) {
    const rows = noted.conditions.rows.filter((row) => !common || reads(row.slug))
    return withEquipment({ ...noted.conditions, rows }, equipment, decl)
  }
  if (!fresh) {
    if (!base || !decl) return undefined
    const own = base.rows
      .filter((row) => reads(row.slug))
      .map((row) => (row.slug === 'period' && early ? { ...row, status: early } : row))
    // 다시 읽는 동안: 화면이 앞서 알린 화면 줄을 껍데기 줄 뒤 그 자리에 남긴다(앞 회차 줄 — 다 읽으면 화면이 새로 알린다).
    const kept = reading && noted ? noted.conditions.rows.filter((row) => !shared(row.slug) && (!common || reads(row.slug))) : []
    return withEquipment({ ...base, rows: [...own, ...dimmed(kept)] }, equipment, decl)
  }
  const shellScenario: ConditionRow | undefined = base?.rows.find((row) => row.slug === 'scenario')
  // 화면이 제 줄(공정)만 알린 탭 — 그 탭이 읽는 공통 줄은 껍데기 줄을 그 앞에 세운다(가용설비 「Static 대비 일정」).
  const lacking = common
    ? (base?.rows ?? [])
        .filter((row) => shared(row.slug) && reads(row.slug) && !fresh.rows.some((item) => item.slug === row.slug))
        .map((row) => (row.slug === 'period' && early ? { ...row, status: early } : row))
    : []
  const rows = [...lacking, ...fresh.rows]
    .map((row) => (row.slug === 'scenario' && shellScenario ? shellScenario : row))
    .filter((row) => !common || reads(row.slug))
  return withEquipment({ ...fresh, rows: dimmed(rows) }, equipment, decl)
}
