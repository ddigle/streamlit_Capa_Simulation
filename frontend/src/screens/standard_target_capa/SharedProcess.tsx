// Purpose: 표준 목표의 공용 공정(공정 공유 2차 — 여러 개 따라감) — 질의에 실을 값, 사이드바 「공정」 줄 알림 · 표지 선택지.
// 공용 공정은 주차 표 · CSV 만 좁힌다 — 카드 「공정 필터」(모두의 기본 · 리비전 저장 값)에는 넣지 않으므로 화면 값 묶음(Conditions)과 따로 든다.
// 줄을 누르면 뜨는 판은 공용 판(shell/processField)이다 — 선택지는 카드가 고른 공정이고, 카드가 일부만 골랐으면 판의 공정을 모두 켜도 그 공정을 고른
// 것이다(「전체」 거름 없음은 이 화면 공정을 모두 켰을 때뿐).
import { useMemo } from 'react'
import type { ConditionRow, Conditions as ShellConditions } from '../../api/types.ts'
import { appStore } from '../../state/app.ts'
import { FOLLOWERS, sharedProcessStore, useSharedProcess } from '../../state/sharedProcess.ts'
import { SCREEN, type SharedAsk } from './api.ts'

/** 공용 공정 칸의 이 화면 이름(선언 한 곳 — FOLLOWERS). */
export const SHARED_NAME = FOLLOWERS[SCREEN]?.name ?? '표준 목표'

/** 서버 `view.process` — 사이드바 줄 · 바깥 틀 표지가 읽는 선택지. 줄은 주차 표가 선 회차에만 서고(로직 분석 · 가용대수 없음은 null), 멈춘
 *  회차의 줄은 잠긴 채 선택지가 없다. */
export type ProcessView = {
  row: (ConditionRow & { options: string[]; texts: string[]; selected: string[] }) | null
  options: string[]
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
