// Purpose: 표준 목표 화면 값 칸 — 브라우저(이 탭)가 든다(결정 7).
// 연 리비전이 바뀌면 그 리비전 프리셋에서 다시 출발한다(지금
// apply_pending_scenario_preset 이 여섯 칸을 세션에 맞추는 것과 같은 출발점). 화면 밖 저장소라 탭을 닫았다 열어도 남는다.
//
// 리비전 저장(사이드바 — 이 갈래 밖)은 `readStandardTargetPreset` 으로 지금 화면이 쓰는 여섯 칸(조회일 둘 · 공정 필터 ·
// 상세 · 분류 수준 · 표시 항목)을 받아 프리셋에 싣는다(calc Q1 권장 가). 이 화면을 한 번도 열지 않았으면 null — 그때는
// 연 리비전의 프리셋 값을 그대로 싣는다(지금 「한 번도 열지 않은 세션이 저장해도 직전 설정이 날아가지 않게」).
import { useCallback } from 'react'
import { useStore } from 'zustand'
import { screenValueKey, screenValues } from '../../state/screenValues.ts'
import type { DayRange } from '../../ui/newColumns.ts'
import { EMPTY_CONDITIONS, SCREEN, type Conditions, type PresetFields } from './api.ts'

type Held = { revision: string | null; values: Conditions; resolved: PresetFields | null }

const KEY = screenValueKey(SCREEN, 'conditions')

function held(): Held | undefined {
  return screenValues.getState().values[KEY] as Held | undefined
}

/** 지금 리비전의 화면 값 — 다른 리비전에서 든 값이면 버리고 프리셋에서 출발한다. */
export function useConditions(revision: string | null): [Conditions, (patch: Partial<Conditions>) => void] {
  const stored = useStore(screenValues, (state) => state.values[KEY] as Held | undefined)
  const values = stored && stored.revision === revision ? stored.values : EMPTY_CONDITIONS
  const update = useCallback(
    (patch: Partial<Conditions>) => {
      const before = held()
      const base = before && before.revision === revision ? before : { revision, values: EMPTY_CONDITIONS, resolved: null }
      screenValues.getState().set(KEY, { ...base, values: { ...base.values, ...patch } })
    },
    [revision],
  )
  return [values, update]
}

/** 서버가 푼 여섯 칸(화면이 지금 보이는 값)을 적어 둔다 — 리비전 저장이 읽는다. */
export function noteResolved(revision: string | null, resolved: PresetFields): void {
  const before = held()
  const base = before && before.revision === revision ? before : { revision, values: EMPTY_CONDITIONS, resolved: null }
  if (JSON.stringify(base.resolved) === JSON.stringify(resolved)) return
  screenValues.getState().set(KEY, { ...base, resolved })
}

/** 리비전 저장에 실을 표준 목표 여섯 칸 — 이 리비전에서 화면을 연 적이 없으면 null(리비전 프리셋 그대로). */
export function readStandardTargetPreset(revision: string | null): PresetFields | null {
  const value = held()
  return value && value.revision === revision ? value.resolved : null
}

const pad = (value: number) => String(value).padStart(2, '0')
const monthOf = (day: string) => Number(day.slice(0, 4)) * 100 + Number(day.slice(5, 7))
const firstDay = (month: number) => `${Math.floor(month / 100)}-${pad(month % 100)}-01`
const lastDay = (month: number) => `${Math.floor(month / 100)}-${pad(month % 100)}-${pad(new Date(Date.UTC(Math.floor(month / 100), month % 100, 0)).getUTCDate())}`

/** 다시 받는 동안 이번 요청의 조회일을 가늠할 재료 — 지금 앱 조회기간(`period` — 이번 요청이 싣는 값), 지금 표가 그린 답이 쓴 조회기간
 *  (`answered` — 답의 meta.period, 모르면 null), 그 리비전 프리셋 조회일(`preset` — 답의 view.preset), 자료 달 범위(`data` — 답의
 *  view.data_months, RQ_UPEH). */
export type WeekContext = {
  period: readonly [number, number] | null | undefined
  answered: readonly [number, number] | null | undefined
  preset?: { start: string | null; end: string | null } | null | undefined
  data?: readonly [number, number] | null | undefined
}

/** 이번 요청의 조회일 범위 끝(서버 open_view 의 lower · upper = 조회기간 ∩ 자료 달) — 조회기간이 그대로면 지금 답의 min · max, 바뀌었으면
 *  새 조회기간 ∩ 자료 달 범위(`data`). 자료 달 범위를 모르면(옛 답) 지금 답이 자료 달로 잘려 있던 쪽(답의 min · max 가 그 답 조회기간 끝
 *  안쪽)만 그 끝에서 멈추고 나머지는 조회기간 끝까지. 범위가 비면 null(서버도 표를 짓지 않음). */
function nextBounds(dates: { min: string; max: string }, context: WeekContext | undefined): { bounds: DayRange | null; moved: boolean } {
  const period = context?.period
  const answered = context?.answered
  const kept: DayRange = [dates.min, dates.max]
  if (!period || !answered || (period[0] === answered[0] && period[1] === answered[1])) return { bounds: kept, moved: false }
  const data = context?.data
  const shownLow = monthOf(dates.min)
  const shownHigh = monthOf(dates.max)
  const low = data ? Math.max(period[0], data[0]) : shownLow > answered[0] ? Math.max(period[0], shownLow) : period[0]
  const high = data ? Math.min(period[1], data[1]) : shownHigh < answered[1] ? Math.min(period[1], shownHigh) : period[1]
  return { bounds: low <= high ? [firstDay(low), lastDay(high)] : null, moved: true }
}

/** 주차 표 새 열 뼈대 판정의 화면 조회일(리드 L21 D9 · grid-04) — 이번 요청이 쓸 조회일(asked)을 서버와 같은 길로 가늠한다: 고른 값, 없으면
 *  (조회기간이 그대로면) 지금 답 값 · (조회기간이 바뀌었으면) 프리셋 값 → 범위 끝 차례로 고르고, 범위 끝(`nextBounds`) 안으로 맞춘다
 *  (서버 fit_dates — 양쪽을 범위 안으로, 시작이 끝보다 늦으면 끝 = 시작). 지금 표가 그린 답의 조회일(shown) · 범위 끝(bounds — 귀속 달이 그
 *  밖인 주는 뼈대를 세우지 않음)과 함께 넘긴다. 답이 없으면 판정하지 않는다. `context` 를 주지 않으면 조회기간이 그대로인 판정이다. */
export function weekDates(
  values: Pick<Conditions, 'start' | 'end'>,
  dates: { start: string; end: string; min: string; max: string } | undefined,
  context?: WeekContext,
): { asked: DayRange | null; shown: DayRange | null; bounds: DayRange } | undefined {
  if (!dates) return undefined
  const shown: DayRange = [dates.start, dates.end]
  const { bounds, moved } = nextBounds(dates, context)
  if (!bounds) return { asked: null, shown, bounds: [dates.min, dates.max] }
  const preset = moved ? context?.preset : null
  const start = values.start ?? (moved ? (preset?.start ?? bounds[0]) : dates.start)
  const end = values.end ?? (moved ? (preset?.end ?? bounds[1]) : dates.end)
  const fit = (day: string) => (day < bounds[0] ? bounds[0] : day > bounds[1] ? bounds[1] : day)
  const low = fit(start)
  const high = fit(end)
  return { asked: [low, high < low ? low : high], shown, bounds }
}
