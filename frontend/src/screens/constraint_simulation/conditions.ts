// Purpose: 제약 시뮬레이션 조건 — 브라우저가 든다(결정 7 · 「이 세션만」 — 저장소 · 주소에 남기지 않고 화면 값 칸(메모리)에만).
// 빠진 칸은 서버가 지금 화면의 기본값 규칙으로 채워 meta.resolved 로 되돌려 준다 — 화면은 사용자가 고친 칸만 보낸다
// (기간은 고친 뒤에만 · 고른 달은 누른 뒤에만). 보유 호기 고름은 공정마다 따로 기억한다(지금 constraint_sim_held_units).
import { sourceText } from '../../state/draftSource.ts'

export type General = number | 'home'

export type Conditions = {
  readonly process?: string
  readonly product?: string
  /** 사용자가 고친 제약 기간(고치기 전에는 비움 — 서버가 그 제품의 첫 소요 달 ~ 마지막 달을 따라간다). */
  readonly start?: number
  readonly end?: number
  readonly target?: number
  readonly general?: General
  readonly modify?: boolean
  readonly modDays?: number
  /** 공정 → 고른 보유 호기(고른 차례). */
  readonly held: Readonly<Record<string, readonly string[]>>
  readonly owned?: number
  readonly newUnits?: boolean
  readonly newSince?: string
  readonly proportional?: boolean
  /** 그래프 · 계산표 칸을 눌러 고른 달(누르기 전에는 비움 — 서버가 영향 시작 달을 고른다). */
  readonly month?: number
  /** 모드 「제약 영향 | 개조 일정」(비우면 제약 영향). 공정 · 기준 확보율은 두 모드가 나눈다. */
  readonly mode?: 'constraint' | 'schedule'
  readonly sUnits?: number
  readonly sDays?: number
  /** 동시 개조 상한 — 'none' 은 「없음」. */
  readonly sConcurrent?: number | 'none'
  /** 시작 · 기한 달(0 = 내일 · 없음). */
  readonly sStart?: number
  readonly sDeadline?: number
  readonly sAligned?: boolean
  readonly sMargin?: number
  readonly sObjective?: 'earliest' | 'even'
}

export const EMPTY_CONDITIONS: Conditions = { held: {} }

export type Source = { revision: string | null; period: readonly [number, number] | null }

/** 주소로 넘겨받은 공정의 방문(공정 Capa 상세 머리 링크 `?process=`). `token` 은 그 방문 표지 — 넘겨받은 공정이 선택지에 없으면
 *  서버가 이 표지로 사건 알림(CS-02)을 한 번 낸다. `locked` 는 HOME 칸으로 연 상세(설비 「공식 고정」)에서 넘어온 방문(CS-03). */
export type Arrival = { process: string; token: string; locked: boolean; visit: number }

/** 이 화면 주소면 넘겨받은 공정(`?process=`), 아니면 null. */
export function handedProcess(address: string, path: string): string | null {
  const [where, query = ''] = address.split('?')
  if ((where ?? '').replace(/\/+$/, '') !== path) return null
  const value = new URLSearchParams(query).get('process')
  return value && value.trim() ? value.trim() : null
}

/** 창구 질의 — 빠진 칸은 싣지 않는다. 차례가 같아야 질의 키가 같다(키는 이 글로 짓는다). 넘겨받은 방문이 살아 있으면(그 방문 ·
 *  그 공정) 방문 표지 · 공식 고정 표지를 싣는다. */
export function conditionSearch(
  source: Source,
  conditions: Conditions,
  theme: string,
  process: string | null,
  arrival: Arrival | null = null,
  upeh: number | null = null,
): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  params.set('theme', theme)
  const set = (name: string, value: string | number | boolean | undefined) => {
    if (value === undefined) return
    params.set(name, typeof value === 'boolean' ? (value ? '1' : '0') : String(value))
  }
  set('process', conditions.process)
  set('product', conditions.product)
  set('start', conditions.start)
  set('end', conditions.end)
  set('target', conditions.target)
  set('general', conditions.general)
  set('modify', conditions.modify)
  set('mod_days', conditions.modDays)
  set('owned', conditions.owned)
  set('new_units', conditions.newUnits)
  set('new_since', conditions.newSince)
  set('proportional', conditions.proportional)
  set('month', conditions.month)
  set('mode', conditions.mode)
  set('s_units', conditions.sUnits)
  set('s_days', conditions.sDays)
  set('s_concurrent', conditions.sConcurrent)
  set('s_start', conditions.sStart)
  set('s_deadline', conditions.sDeadline)
  set('s_aligned', conditions.sAligned)
  set('s_margin', conditions.sMargin)
  set('s_objective', conditions.sObjective)
  const held = process ? conditions.held[process] : undefined
  if (held) for (const unit of held) params.append('held', unit)
  if (arrival) {
    params.set('handed', arrival.token)
    if (arrival.locked) params.set('locked', '1')
  }
  // 앱 전체 UPEH 가정 %(공정 Capa 상세 · 필요 단축 일정이 함께 쓰는 값) — 두 모드는 걸지 않고 상태 알림(CS-06)만 낸다.
  if (upeh !== null && upeh !== 100) params.set('upeh', String(upeh))
  return params.toString()
}

/** 「제약 시작」 을 고름 — 시작을 끝 뒤로 고르면 끝이 따라온다(지금 follow_period_start). 고친 표지가 선다. */
export function pickStart(conditions: Conditions, start: number, currentEnd: number): Conditions {
  return { ...conditions, start, end: start > currentEnd ? start : currentEnd }
}

/** 「제약 끝」 을 고름 — 끝을 시작 앞으로 고르면 시작이 따라온다(지금 follow_period_end). */
export function pickEnd(conditions: Conditions, end: number, currentStart: number): Conditions {
  return { ...conditions, end, start: end < currentStart ? end : currentStart }
}

/** 공정마다의 보유 호기 고름을 바꾼다 — 다른 공정의 고름은 그대로다. */
export function pickHeld(conditions: Conditions, process: string, units: readonly string[]): Conditions {
  return { ...conditions, held: { ...conditions.held, [process]: [...units] } }
}

/** 누른 달 — 보이는 달 밖으로 나가 서버가 「누른 달 아님」 으로 돌려주면 걷는다(지금 settle_selected_month). */
export function settleMonth(conditions: Conditions, picked: boolean): Conditions {
  if (conditions.month === undefined || picked) return conditions
  const { month: _dropped, ...rest } = conditions
  return rest
}

/** 확보율 · 기간 칸 숫자 — 반 올림(108.5 → 109, 지금 preset_number_field 의 정수 칸). */
export function halfUp(value: number): number {
  return Math.floor(value + 0.5)
}

/** 그림 점의 달 — customdata 첫 칸(지금 chart_point_month · canvas_point 와 같은 자리). 달이 아니면 null. */
export function pointMonth(customdata: unknown): number | null {
  if (!Array.isArray(customdata) || customdata.length === 0) return null
  const month = customdata[0]
  if (typeof month !== 'number' || !Number.isInteger(month)) return null
  const part = month % 100
  return month >= 100_001 && part >= 1 && part <= 12 ? month : null
}

export type Patch = { [K in keyof Conditions]?: Conditions[K] | undefined }

/** 칸 몇을 바꾼다 — undefined 는 「보내지 않음(서버 기본값을 따라감)」 이라 칸을 지운다. */
export function applyPatch(conditions: Conditions, patch: Patch): Conditions {
  const next: Record<string, unknown> = { ...conditions }
  for (const [name, value] of Object.entries(patch)) {
    if (value === undefined) delete next[name]
    else next[name] = value
  }
  return next as Conditions
}
