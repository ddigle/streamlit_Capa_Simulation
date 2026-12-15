// Purpose: 표준 목표의 공용 공정(공정 공유 2차 — 여러 개 따라감) — 질의에 실을 값, 사이드바 「공정」 줄 알림 · 표지 선택지, 줄을 누르면 뜨는 판.
// 공용 공정은 주차 표 · CSV 만 좁힌다 — 카드 「공정 필터」(모두의 기본 · 리비전 저장 값)에는 넣지 않으므로 화면 값 묶음(Conditions)과 따로 든다.
// 판은 산출 결과와 같은 여러 개 고름 판이고 「적용」 은 다른 화면으로도 간다(선택지는 카드가 고른 공정, 여기 없는 공정은 그대로 남는다). 카드가
// 일부만 골랐으면 판의 공정을 모두 켜도 그 공정을 고른 것이다 — 「전체」(거름 없음)는 이 화면 공정을 모두 켰을 때뿐이다.
import { useEffect, useMemo, useState } from 'react'
import type { ConditionRow, Conditions as ShellConditions } from '../../api/types.ts'
import { appStore } from '../../state/app.ts'
import { FOLLOWERS, sharedProcessStore, useSharedProcess } from '../../state/sharedProcess.ts'
import '../calculation_result/calc.css'
import { ProcessPicker, type PickerTexts } from '../calculation_result/ProcessPicker.tsx'
import { SCREEN, type SharedAsk } from './api.ts'

/** 공용 공정 칸의 이 화면 이름(선언 한 곳 — FOLLOWERS). */
export const SHARED_NAME = FOLLOWERS[SCREEN]?.name ?? '표준 목표'

/** 서버 `view.process` — 사이드바 줄 · 바깥 틀 표지가 읽는 선택지 · 판 글. 줄은 주차 표가 선 회차에만 서고(로직 분석 · 가용대수 없음은 null), 멈춘
 *  회차의 줄은 잠긴 채 선택지가 없다. */
export type ProcessView = {
  row: (ConditionRow & { options: string[]; texts: string[]; selected: string[] }) | null
  options: string[]
  picker: PickerTexts
}

/** 질의에 실을 공용 공정 — 값과 그 값을 고른 화면 이름. */
export function useSharedAsk(): SharedAsk {
  const processes = useSharedProcess((state) => state.values)
  const origin = useSharedProcess((state) => state.origin)
  return useMemo(() => ({ processes, origin }), [processes, origin])
}

/** 조회 조건 줄(시나리오 · 조회기간 + 공정)을 껍데기에 알리고, 바깥 틀 표지가 읽는 선택지를 적는다(멈춘 줄은 적지 않는다). */
export function noteProcessRow(conditions: ShellConditions | undefined, process: ProcessView | undefined): void {
  if (!conditions) return
  const row = process?.row
  appStore.getState().noteConditions(SCREEN, row ? { ...conditions, rows: [...conditions.rows, row], items: [...conditions.items, row.name, row.value] } : conditions)
  if (process?.options.length) sharedProcessStore.getState().noteDrawn(SHARED_NAME, 'multi', process.options)
}

/** 사이드바 「공정」 칸(껍데기가 그린 단추)을 누르면 뜨는 판 — 이 화면이 보일 때만(숨으면 <Activity> 가 effect 를 걷는다). */
export function SharedProcessPicker(props: {
  process: ProcessView | undefined
  /** 이 화면의 전체 공정(카드 「공정 필터」 선택지). */
  whole: readonly string[]
}) {
  const [open, setOpen] = useState(false)
  const held = useSharedProcess((state) => state.values.length > 0)
  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      if (!(event.target as Element | null)?.closest?.('[data-key="sidebar_process_field"]')) return
      event.preventDefault()
      setOpen(true)
    }
    document.addEventListener('click', onClick)
    return () => document.removeEventListener('click', onClick)
  }, [])
  const row = props.process?.row
  if (!open || !props.process || !row || row.disabled) return null
  const { whole } = props
  return (
    <ProcessPicker
      texts={props.process.picker}
      options={row.options}
      labels={row.texts}
      selected={row.selected}
      hasShared={held}
      wholeIsAll={whole.every((value) => row.options.includes(value))}
      onClear={() => sharedProcessStore.getState().clear()}
      onApply={(chosen) =>
        sharedProcessStore
          .getState()
          .applyFromScreen(
            chosen,
            row.options,
            SHARED_NAME,
            Object.fromEntries(row.options.map((option, index) => [option, row.texts[index] ?? option])),
            whole,
          )
      }
      onClose={() => setOpen(false)}
    />
  )
}
