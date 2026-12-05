// Purpose: 쓰기 · POST 읽기가 받은 「창구가 처리 못 한 오류」 봉투(서버 UnhandledGate — code 'unhandled')를 그 요청을 보낸 화면 탭에 적어 둔다.
// 지금 앱은 화면 본문의 쓰기가 처리 못 한 오류도 그 화면 자리 카드(page_failure_card)로 세운다 — 화면마다 쓰기 함수가 따로라(공용 sendJson ·
// 화면 api) 한 곳(api/writeWatch 의 fetch 감싸개)이 봉투를 읽어 여기 적고, 화면 칸(shell/ScreenHost)이 그 탭의 기록을 보면 멈춤 판으로 바꾼다.
// 「다시 시도」 가 그 탭 기록을 걷는다. 읽기(GET)는 질의 캐시가 실패를 들고 있어 여기 적지 않고, 그 봉투의 오류 종류만 마지막 값으로 둔다 —
// 화면 api 가 봉투의 failure 를 ApiError 에 옮기지 않았을 때 판이 「Exception」 대신 그 종류를 적게(lastFailure).
import { createStore } from 'zustand'

export type UnhandledFailure = { kind: string; line: string }

export type ScreenFailureNote = { seq: number; failure: UnhandledFailure }

type State = { notes: Readonly<Record<string, ScreenFailureNote>>; last: UnhandledFailure | null; seq: number }

export const screenFailures = createStore<State>()(() => ({ notes: {}, last: null, seq: 0 }))

/** 탭 하나에 실패 하나 — 이미 적힌 탭(판이 선 동안)은 그대로 둔다(같은 판이 새 참고 번호로 다시 서지 않게). */
export function noteScreenFailure(tab: string, failure: UnhandledFailure): void {
  const state = screenFailures.getState()
  if (state.notes[tab]) return
  const seq = state.seq + 1
  screenFailures.setState({ notes: { ...state.notes, [tab]: { seq, failure } }, last: failure, seq })
}

/** 읽기(GET) 봉투의 오류 종류 — 판 꼴의 기본값으로만 쓴다. */
export function noteLastFailure(failure: UnhandledFailure): void {
  screenFailures.setState({ last: failure })
}

export function lastFailure(): UnhandledFailure | null {
  return screenFailures.getState().last
}

/** 「다시 시도」 — 그 탭 기록을 걷는다. */
export function releaseScreenFailure(tab: string): void {
  const state = screenFailures.getState()
  if (!state.notes[tab]) return
  const notes = { ...state.notes }
  delete notes[tab]
  screenFailures.setState({ notes })
}
