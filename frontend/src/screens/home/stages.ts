// Purpose: HOME 계산 단계 받기 — HOME 이 화면 값 묶음을 받는 동안 새 서버 단계 창구(같은 질의)를 짧게 거듭 물어 머리 띠 단계 막대 값(state/app.ts homeStage)을 세운다(개편 progress-stop (가)).
// 단계 글 · 퍼센트는 서버가 지금 HOME 진행 막대(home_rendering.HOME_LOADING_STAGES) 그대로 준다 — 화면은 그리기만. 받기가 끝나면(또는 화면이 숨으면) 걷는다.
// 단계 창구가 막혀도 화면 받기는 그대로다(막대만 서지 않음).
import { useEffect } from 'react'
import { getJson } from '../../api/client.ts'
import { appStore } from '../../state/app.ts'

/** 단계 창구를 다시 묻는 간격(ms) — 합성 표본은 막대가 0.4초 안팎이라 짧게. */
export const STAGE_POLL_MS = 120

export type StageAnswer = { stage: { index: number; label: string; percent: number } | null }

/** `search` 는 화면 값 묶음 질의 그대로(`homeSearch`), `fetching` 은 그 질의를 받는 중인가. */
export function useHomeStages(search: string, fetching: boolean): void {
  useEffect(() => {
    if (!fetching) {
      appStore.getState().setHomeStage(null)
      return
    }
    let live = true
    let timer = 0
    const ask = async () => {
      try {
        const answer = await getJson<StageAnswer>(`/views/home/progress${search}`)
        if (live && answer.stage) appStore.getState().setHomeStage({ label: answer.stage.label, percent: answer.stage.percent })
      } catch {
        // 단계 창구가 막혀도 화면 받기는 그대로 — 막대만 서지 않는다.
      }
      if (live) timer = window.setTimeout(() => void ask(), STAGE_POLL_MS)
    }
    void ask()
    return () => {
      live = false
      window.clearTimeout(timer)
      appStore.getState().setHomeStage(null)
    }
  }, [search, fetching])
}
