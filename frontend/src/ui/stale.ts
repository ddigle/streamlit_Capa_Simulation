// Purpose: 다시 읽는 동안 앞 내용을 흐리는 표지(data-stale) — 앞 답이 있는 채로 창구를 다시 받는 동안만 선다.
// 지금 앱은 회차가 시작되면 Streamlit 이 아직 다시 그리지 않은 요소에 낡음 표지(data-stale)를 달아 불투명도 0.33 으로 흐리고,
// 앱 규칙(components/sidebar_style.py STALE_DIM_DELAY)이 그 흐림을 0.3초 늦춰 그 안에 끝나는 짧은 회차는 흐리지 않는다. 새 앱은
// 화면이 다시 받는 칸(앞 답을 둔 채 조건을 바꿔 받기 · 같은 조건 다시 받기)에 같은 표지를 달고, 꼴은 styles/screens.css 한 곳이다.
// 처음 읽기(그릴 앞 내용이 없음)는 서지 않는다 — 지금 앱도 처음 여는 화면은 흐릴 것이 없이 빈 자리다(스피너 없음).
// 아래 「다시 읽는 중」 알림은 같은 표지를 바깥 틀(사이드바 조회 조건 칸)에 잇는다.
import { useLayoutEffect, useSyncExternalStore } from 'react'

/** 창구 질의에서 흐림에 쓰는 두 값(TanStack Query 결과의 일부). */
export type Reading = { isFetching: boolean; data?: unknown }

/** 앞 답을 보이는 채로 다시 받는 중이면 'true'(속성 값), 아니면 undefined(속성 없음). 여럿이면 하나라도 그러면 선다. */
export function staleMark(...readings: readonly Reading[]): 'true' | undefined {
  return readings.some((reading) => reading.isFetching && reading.data !== undefined) ? 'true' : undefined
}

// ---------------------------------------------------------------- 화면이 다시 읽는 중임을 바깥 틀(사이드바 조회 조건 칸)에 알림
// 지금 앱은 사이드바 조회 조건 패널의 시나리오 · 조회기간 줄을 화면보다 먼저 그려 회차 동안에도 진하고, 화면이 채우는 줄(공정 · 설비
// 시나리오 등)은 앞 회차 것이 그 자리에 남는다 — 화면이 그 줄을 계산 뒤에 그리면(기준 정보 · 산출 결과 · 공정 Capa 상세) 그 줄도 낡음으로
// 흐린다. 새 앱 껍데기는 화면이 알린 줄을 지금 리비전 · 조회기간과 맞을 때만 쓰므로, 다시 읽는 동안은 화면이 이 표지로 「앞 줄을
// 남겨라(keep) · 흐려라(dim)」 를 알린다. 숨은 화면(<Activity hidden>)은 효과가 걷혀 알리지 않는다.

/** 다시 읽는 동안 화면 줄을 어떻게 둘까 — keep: 앞 줄을 진하게 남김, dim: 앞 줄을 남기고 흐림. */
export type ReadingRows = 'keep' | 'dim'

const readingNotes = new Map<string, Map<object, ReadingRows>>()
const readingListeners = new Set<() => void>()

function emitReading(): void {
  for (const listener of readingListeners) listener()
}

/** 지금 그 화면이 다시 읽는 중이면 화면 줄을 둘 꼴, 아니면 null. */
export function screenReading(screen: string | null | undefined): ReadingRows | null {
  const held = screen ? readingNotes.get(screen) : undefined
  if (!held?.size) return null
  return [...held.values()].includes('dim') ? 'dim' : 'keep'
}

/** 화면 쪽 — 흐림 표지(staleMark)가 선 동안 그 화면이 다시 읽는 중이라고 알린다(그리기 전에 — 앞 줄이 한 장면도 사라지지 않게). */
export function useReadingNote(screen: string, mark: 'true' | undefined, rows: ReadingRows = 'keep'): void {
  useLayoutEffect(() => {
    if (!mark) return undefined
    const token = {}
    const held = readingNotes.get(screen) ?? new Map<object, ReadingRows>()
    readingNotes.set(screen, held)
    held.set(token, rows)
    emitReading()
    return () => {
      held.delete(token)
      if (!held.size) readingNotes.delete(screen)
      emitReading()
    }
  }, [screen, mark, rows])
}

function subscribeReading(listener: () => void): () => void {
  readingListeners.add(listener)
  return () => readingListeners.delete(listener)
}

/** 껍데기 쪽 — 지금 화면이 다시 읽는 중인지(화면 줄을 둘 꼴). */
export function useScreenReading(screen: string | null | undefined): ReadingRows | null {
  return useSyncExternalStore(subscribeReading, () => screenReading(screen))
}
