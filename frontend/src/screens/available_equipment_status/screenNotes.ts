// Purpose: 가용설비 현황이 알림창 · Alarm 에 넘길 상태 알림 차례를 고른다 — 보는 탭(몫)이 낸 차례를, 다 받은 답에서만.
// 지금 화면은 탭을 고른 회차에 그 탭을 다시 셈해 그때 상태로 알린다. 새 화면은 숨은 몫이 마지막 답을 들고 있다가(살려 둔 탭) 다시 보일 때
// 낡았으면 다시 묻는다 — 그 앞 답의 알림을 넘기면 그 사이 해소된 알림(다른 탭에서 Cut-off 를 저장해 풀린 EQ-12 등)이 되살아나 알림창이
// 다시 뜨고, 범위가 옮은 알림(설비 시나리오 쌍)이 앞 범위로 뒤집혔다 돌아온다. 그래서 고른 답을 다시 받는 동안은 넘기지 않는다(null).
import type { AlertNote } from '../../api/types.ts'
import { block, SCREEN, type ViewData } from './api.ts'
import type { TabId } from './text.ts'

/** 질의 하나의 답 — 든 값과 다시 받는 중인지(TanStack Query 결과의 일부). */
export type Answer = { data: ViewData | undefined; isFetching: boolean }

const ALERT_BLOCK: Record<TabId, string> = {
  master: `${SCREEN}/alerts`,
  summary: `${SCREEN}@Summary/alerts`,
  preference: `${SCREEN}@Preference/alerts`,
}

type Items = { items: AlertNote[] }

/** 넘길 알림 차례 — 「Static 대비 일정」 은 그 따로 창구, Main 의 가용대수 밖 볼 내용은 Main 따로 창구(그 덩이가 없으면 묶음), 나머지는
 *  보는 탭 몫 묶음. 고른 답을 다시 받는 중이면 null(아직 넘기지 않음 — 다 받으면 다시 부른다). */
export function screenNotes(input: { tab: TabId; gap: boolean; mainOn: boolean; view: Answer; gapView: Answer; mainView: Answer }): AlertNote[] | null {
  if (input.gap) {
    if (input.gapView.isFetching) return null
    return block<Items>(input.gapView.data, `${SCREEN}@Summary/gap.alerts`)?.items ?? []
  }
  if (input.mainOn) {
    if (input.mainView.isFetching) return null
    const main = block<Items>(input.mainView.data, `${SCREEN}@Summary/main.alerts`)?.items
    if (main) return main
  }
  if (input.view.isFetching) return null
  return block<Items>(input.view.data, ALERT_BLOCK[input.tab])?.items ?? []
}
