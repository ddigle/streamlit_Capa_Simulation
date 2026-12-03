// Purpose: 서버가 고른 설비 시나리오 쌍을 옮겼다는 응답 머리(X-Capa-Eq-Moved)를 읽어 이 탭의 쌍 · 알림으로 넘긴다.
// 지금 앱은 세션이 고정한 쌍이 남의 저장 뒤 지금 공통 대장과 합쳐지지 않으면 그 시나리오 최신(안 되면 공식)으로 세션을 옮기고
// 편집본을 버린 뒤 SB-14 를 낸다. 새 판은 쌍을 브라우저가 들어(결정 7) 서버는 그 요청만 옮긴 쌍으로 읽고 응답 머리로 알린다
// (api/pair_move.py). 이 모듈은 머리를 읽어 한 번만 사건을 낸다 — 바깥 틀(AppShell)이 받아 쌍을 들고 질의를 다시 받으며 알림을
// 띄운다(이 모듈은 앱 상태를 들이지 않는다 — client.ts 와 고리를 만들지 않게).
import type { AlertNote } from '../api/types.ts'

export const PAIR_MOVED_HEADER = 'X-Capa-Eq-Moved'
export const PAIR_MOVED_NOTE_HEADER = 'X-Capa-Eq-Moved-Note'
export const PAIR_MOVED_EVENT = 'capa-equipment-pair-moved'

export type PairMoved = { scenario: string; revision: string | null; note: AlertNote | null }

const handled = new Set<string>()

/** 머리 글 「시나리오:리비전」 · 표지 JSON(퍼센트 부호)을 읽는다 — 꼴 밖이면 null. */
export function parsePairMoved(pair: string | null, note: string | null): PairMoved | null {
  if (!pair) return null
  const at = pair.indexOf(':')
  const scenario = at < 0 ? pair : pair.slice(0, at)
  const revision = at < 0 ? '' : pair.slice(at + 1)
  if (!scenario) return null
  let parsed: AlertNote | null = null
  if (note) {
    try {
      parsed = JSON.parse(decodeURIComponent(note)) as AlertNote
    } catch {
      parsed = null
    }
  }
  return { scenario, revision: revision || null, note: parsed }
}

/** 응답 머리에 옮긴 쌍이 있으면 같은 옮김은 한 번만 사건(PAIR_MOVED_EVENT)으로 낸다. */
export function notePairMove(response: Response): void {
  const pair = response.headers.get(PAIR_MOVED_HEADER)
  if (!pair) return
  const note = response.headers.get(PAIR_MOVED_NOTE_HEADER)
  const moved = parsePairMoved(pair, note)
  if (!moved) return
  const key = `${pair}|${moved.note?.id ?? ''}`
  if (handled.has(key)) return
  handled.add(key)
  window.dispatchEvent(new CustomEvent<PairMoved>(PAIR_MOVED_EVENT, { detail: moved }))
}

/** 시험 — 받은 옮김을 잊는다. */
export function resetPairMovesForTest(): void {
  handled.clear()
}
