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
