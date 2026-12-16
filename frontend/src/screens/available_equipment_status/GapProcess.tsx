// Purpose: 「Static 대비 일정」 탭의 공정 고르기(공정 공유 2차 — 하나 · 받기만) — 조회 조건 패널 「공정」 줄, 다른 화면에서 고른 공정 하나 따라 열기, 줄을 누르면 뜨는 하나 고름 판.
// 같은 화면의 Main 탭(여러 개 따라감 「가용설비」)과 섞이지 않게 이 탭은 따로 이름 「Static 대비 일정」 으로 본 판 · 따라 연 공정만 적는다 — 화면 탭의
// 깔때기 표지는 Main 갈래 그대로다. 공용 값이 바뀐 뒤 이 탭을 처음 볼 때 그 값이 하나이고 이 탭에 있으면 그 공정을 열고, 여럿이면 보던 공정을 둔다.
// 여기서 고른 공정과 「전체 합계」 는 이 탭만 바꾼다 — 공용 값에 보내지도 지우지도 않는다(모든 화면 해제는 머리 칩 판).
import { useEffect, useMemo } from 'react'
import type { ConditionRow } from '../../api/types.ts'
import { sharedProcessStore, singleMarks, useSharedProcess } from '../../state/sharedProcess.ts'
import { SingleProcessPicker } from '../../shell/processField.tsx'
import type { GapPicks } from './api.ts'

/** 공용 공정 칸의 이 탭 이름(서버 availability_gap_view.SHARED_PROCESS_SCREEN — 화면 선언 FOLLOWERS 밖). */
export const GAP_NAME = 'Static 대비 일정'

/** 서버 덩이 `gap.process` — 선택지(원본) · 글자 · 지금 공정 · 공정 아닌 선택지 「전체 합계」. 멈춘 회차는 잠긴 채 선택지가 없다. */
export type GapProcessRow = ConditionRow & { options: string[]; texts: string[]; selected: string[]; whole?: string | null; from: string }

/** 공용 값 하나 따라 열기 — 이 탭이 보이고 지금 조건의 답이 온 뒤 한 번. */
export function useFollowGap(
  row: GapProcessRow | undefined,
  ready: boolean,
  picks: GapPicks,
  setPicks: (next: GapPicks) => void,
): void {
  const version = useSharedProcess((state) => state.version)
  useEffect(() => {
    const store = sharedProcessStore.getState()
    if (!ready || !row?.options.length || store.version !== version) return
    const followed = store.followSingle(GAP_NAME, row.options, false)
    if (followed !== null && followed !== picks.process) setPicks({ ...picks, process: followed, cell: null })
  }, [row, ready, version, picks, setPicks])
}

/** 껍데기에 알릴 줄 — 강조 · 「HOME 에서」 출처 · 없는 공정 아이콘은 공용 값을 따라 연 것을 아는 여기서 단다. */
export function useGapProcessRow(row: GapProcessRow | undefined): GapProcessRow | undefined {
  const values = useSharedProcess((state) => state.values)
  const origin = useSharedProcess((state) => state.origin)
  const followed = useSharedProcess((state) => state.followed)
  return useMemo(() => {
    if (!row?.options.length) return row
    const marks = singleMarks({ values, origin, followed }, GAP_NAME, row.options, row.selected[0] ?? null)
    return {
      ...row,
      accent: marks.on,
      status: marks.origin ? { text: row.from.replace('{origin}', marks.origin) } : row.status,
      icon: marks.gone ? 'filter_alt_off' : 'filter_alt',
    }
  }, [row, values, origin, followed])
}

export function GapProcessPicker(props: { row: GapProcessRow | undefined; picks: GapPicks; setPicks: (next: GapPicks) => void }) {
  const { row, picks, setPicks } = props
  if (!row?.options.length) return null
  const whole = row.whole ?? null
  return (
    <SingleProcessPicker
      options={row.options.map((value, index) => [value, row.texts[index] ?? value])}
      whole={whole}
      current={row.selected[0] ?? whole}
      onPick={(process) => setPicks({ ...picks, process: process === whole ? null : process, cell: null })}
    />
  )
}
