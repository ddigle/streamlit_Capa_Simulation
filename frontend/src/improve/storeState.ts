// Purpose: 개선 카드 저장 상태 → 화면 표지 한 벌 — 「데이터 Error」 표지(알림 코드 · 글 · 둘째 칸)와 짝 Alarm 상태 줄, 쓰기를 잠글 까닭을 두 화면이 같은 셈으로 읽는다.
import { useEffect, useRef } from 'react'
import { alertsStore } from '../state/alerts.ts'
import type { ImproveCan, ImproveStore } from './types.ts'

/** 칠한 표지 글 — 서버 components/data_error_mark.MARK_LABEL 과 같다(tests/test_improve_front_constants.py 맞댐). */
export const MARK_TEXT = '데이터 Error'

/** 끈 서버(보기 404 improve_off) 멈춤의 HOME 링크 글 — 서버 api/pending_view.HOME_LINK_LABEL 과 같다(tests/test_improve_front_constants.py 맞댐). 숨긴 구현 중 멈춤은 서버가 글을 싣는다. */
export const HOME_TEXT = 'HOME 으로'

/** 저장 읽기 실패 낱말 → 알림 코드(서버 api/improve_gate.error_parts 의 거절 코드와 같은 짝). */
const ERROR_CODES: Record<NonNullable<ImproveStore['error']>['code'], string> = {
  unreadable: 'IM-08',
  store_down: 'FL-04',
  too_new: 'FL-03',
}
/** 저장 자리가 정해지지 않은 서버(개발 · 사본)의 표지 코드. */
const UNSET_CODE = 'FL-04'
/** 짝 Alarm 상태 줄의 범위 — 두 화면이 같은 줄을 본다. */
const ALARM_SCOPE = 'improve_store'

/** 「데이터 Error」 표지(FE/ui/DataErrorMark.tsx 인자 꼴) — 그릴 것이 없으면 null. store.error 가 있으면 그 코드 · 글, state 가
 *  'unset' 이면 FL-04 · MARK_TEXT. 둘째 칸은 서버가 실은 store.next(MARK_NEXT 「Alarm 확인 필요」). */
export function storeMark(store: ImproveStore): { code: string; text: string; next: string | null } | null {
  if (store.error) return { code: ERROR_CODES[store.error.code], text: store.error.mark, next: store.next }
  if (store.state === 'unset') return { code: UNSET_CODE, text: MARK_TEXT, next: store.next }
  return null
}

/** 쓰기(넣기 · 고치기 · 분류 목록)를 잠글 까닭 — 열려 있으면 null. 차례: unset · error → 서버 까닭(store.why — 없으면 MARK_TEXT), 그 밖 → can.why(서버 글). */
export function writeLocked(store: ImproveStore, can: ImproveCan): string | null {
  if (store.state === 'unset' || store.error) return store.why ?? MARK_TEXT
  return can.why
}

/** 「데이터 Error」 표지의 짝 알림(UI-NTF-08) — 표지가 서면 까닭(store.why)을 Alarm 상태 한 줄(그 표지 코드)로 올리고, 같은 글은 한 번만이다.
 *  표지가 걷히거나 코드가 바뀌면 앞 줄을 해소한다. 답이 없는 동안(store null)은 지금 줄을 둔다. */
export function useStoreAlarm(store: ImproveStore | null, page: { title: string; href: string }): void {
  const raised = useRef<string | null>(null)
  const known = store !== null
  const mark = store ? storeMark(store) : null
  const code = mark?.code ?? null
  const why = store?.why ?? null
  const title = page.title
  const href = page.href
  useEffect(() => {
    if (!known) return
    const where = { title, href }
    const { ingest } = alertsStore.getState()
    const before = raised.current
    const next = code && why ? code : null
    if (before && before !== next) {
      ingest([{ code: before, kind: 'state', level: 'error', short: '', full: '', scope: ALARM_SCOPE, fp: '', active: false }], where)
    }
    if (code && why) ingest([{ code, kind: 'state', level: 'error', short: why, full: why, scope: ALARM_SCOPE, fp: why, active: true }], where)
    raised.current = next
  }, [known, code, why, title, href])
}
