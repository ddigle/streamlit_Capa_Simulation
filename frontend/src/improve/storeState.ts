// Purpose: 개선 카드 저장 상태 → 화면 표지 한 벌 — 「데이터 Error」 표지(알림 코드 · 글)와 쓰기를 잠글 까닭을 두 화면이 같은 셈으로 읽는다.
import type { ImproveCan, ImproveStore } from './types.ts'

/** 칠한 표지 글 — 서버 components/data_error_mark.MARK_LABEL 과 같다(tests/test_improve_front_constants.py 맞댐). */
export const MARK_TEXT = '데이터 Error'

/** 저장 읽기 실패 낱말 → 알림 코드(바닥 계약 6-1 거절 표). */
const ERROR_CODES: Record<NonNullable<ImproveStore['error']>['code'], string> = {
  unreadable: 'IM-08',
  store_down: 'FL-04',
  too_new: 'FL-03',
}
/** 저장 자리가 정해지지 않은 서버(개발 · 사본)의 표지 코드. */
const UNSET_CODE = 'FL-04'

/** 「데이터 Error」 표지(FE/ui/DataErrorMark.tsx 인자 꼴) — 그릴 것이 없으면 null. store.error 가 있으면 그 코드 · 글, state 가
 *  'unset' 이면 FL-04 · MARK_TEXT. next 는 둘 다 null(서버가 MARK_NEXT 를 싣지 않는다). */
export function storeMark(store: ImproveStore): { code: string; text: string; next: null } | null {
  if (store.error) return { code: ERROR_CODES[store.error.code], text: store.error.mark, next: null }
  if (store.state === 'unset') return { code: UNSET_CODE, text: MARK_TEXT, next: null }
  return null
}

/** 쓰기(넣기 · 고치기 · 분류 목록)를 잠글 까닭 — 열려 있으면 null. 차례: unset · error → MARK_TEXT, 그 밖 → can.why(서버 글). */
export function writeLocked(store: ImproveStore, can: ImproveCan): string | null {
  if (store.state === 'unset' || store.error) return MARK_TEXT
  return can.why
}
