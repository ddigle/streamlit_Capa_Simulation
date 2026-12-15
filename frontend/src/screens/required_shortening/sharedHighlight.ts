// Purpose: 필요 단축 일정이 공용 공정을 「하나 · 받기만」 으로 받아 강조로만 거는 규칙(공정 공유 2차).
// 공용 값이 바뀐 뒤 이 화면이 처음 보인 때 그 값이 맞댄 공정 하나면 그 공정을 강조한다(배지 「HOME 에서 고른 공정」). 카드를 거르지 않고
// 공정 선택 · KPI · CSV · 모두의 기본은 그대로다. 이 강조는 화면 값 칸에 적지 않고 공용 저장소의 「따라 연 공정」 에서 읽는다 — 여럿이
// 되거나 지워지거나 이 화면에 없어지면 저절로 걷히고, 다른 길로 건 강조(아래)는 남는다.
// 다른 화면에서 들고 온 강조(공정 Capa 상세 · Space — 화면 값 칸 `highlight` 에 새로 적힌 값)와 보드 줄 고르기가 이번 공용 값을 이긴다.
// 「강조 끄기」 는 이 화면만 끈다 — 공용 값은 그대로이고 같은 값으로 다시 강조하지 않는다. 이 화면은 공용 값을 보내지 않는다.
import { useCallback, useEffect, useMemo } from 'react'
import { useScreenValue } from '../../state/screenValues.ts'
import { FOLLOWERS, sharedProcessStore, useSharedProcess, type SharedProcessState } from '../../state/sharedProcess.ts'
import { readHighlight, type Highlight } from './api.ts'

const SCREEN = 'required_shortening'
/** 공용 공정 칸의 이 화면 이름(선언 한 곳 — FOLLOWERS). */
export const SHARED_NAME = FOLLOWERS[SCREEN]?.name ?? '필요 단축 일정'

/** 서버 덩이 `required_shortening/shared_process` — 강조할 수 있는 공정(맞댄 공정 · 원본). */
export type SharedBlock = { options: string[] }

/** 공용 값으로 건 강조 — 값이 하나이고, 이 화면이 그 공정을 따라 열었고, 지금 목록에 있을 때만. */
export function sharedHighlight(state: Pick<SharedProcessState, 'values' | 'origin' | 'followed' | 'drawn'>): Highlight | null {
  const only = state.values.length === 1 ? state.values[0] : undefined
  if (only === undefined || state.followed[SHARED_NAME] !== only) return null
  if (!state.drawn[SHARED_NAME]?.options.includes(only)) return null
  return { process: only, source: 'shared', origin: state.origin }
}

/** 다른 화면이 방금 적은 강조인가(들어온 길) — 이 화면이 한 번 받으면 `held` 를 달아 다시 적는다. 보드 줄 고르기는 이 화면 몫이다. */
export function enteredHighlight(raw: unknown): boolean {
  const read = readHighlight(raw)
  if (read === null || read.source === 'board') return false
  return !(typeof raw === 'object' && raw !== null && (raw as { held?: unknown }).held === true)
}

/** 이번 공용 값은 본 것으로 치고 따라 연 공정을 걷는다 — 「강조 끄기」 · 보드 줄 고르기. 공용 값은 그대로다. */
function release(): void {
  sharedProcessStore.getState().followSingle(SHARED_NAME, [], true)
}

/** 지금 강조 공정 — 화면 값 칸의 강조가 먼저, 없으면 공용 값으로 건 강조. */
export function useHighlight(): { highlight: Highlight | null; off: () => void; pickBoard: (process: string) => void } {
  const [raw, setRaw] = useScreenValue<unknown>(SCREEN, 'highlight', null)
  const values = useSharedProcess((state) => state.values)
  const origin = useSharedProcess((state) => state.origin)
  const followed = useSharedProcess((state) => state.followed)
  const drawn = useSharedProcess((state) => state.drawn)
  const highlight = useMemo(
    () => readHighlight(raw) ?? sharedHighlight({ values, origin, followed, drawn }),
    [raw, values, origin, followed, drawn],
  )
  const off = useCallback(() => {
    release()
    setRaw(null)
  }, [setRaw])
  const pickBoard = useCallback(
    (process: string) => {
      release()
      setRaw({ process, source: 'board' })
    },
    [setRaw],
  )
  return { highlight, off, pickBoard }
}

/** 공용 값 받기 — 답이 온 뒤(앞 답을 잠시 둔 동안은 빼고) 한 번. 바깥 틀 표지가 읽는 선택지 · 지금 강조 공정도 적는다. */
export function useReceiveShared(block: SharedBlock | undefined, placeholder: boolean, highlight: Highlight | null): void {
  const [raw, setRaw] = useScreenValue<unknown>(SCREEN, 'highlight', null)
  const version = useSharedProcess((state) => state.version)
  const process = highlight?.process ?? null
  useEffect(() => {
    const store = sharedProcessStore.getState()
    if (!block || placeholder || store.version !== version) return
    store.noteDrawn(SHARED_NAME, 'single', block.options, process)
    const entered = enteredHighlight(raw)
    const opened = store.followSingle(SHARED_NAME, block.options, entered)
    // 들어온 강조는 받은 것으로 적고, 새 공용 값을 따라 열면 앞서 다른 길로 건 강조를 걷는다.
    if (entered) setRaw({ ...readHighlight(raw), held: true })
    else if (opened !== null && raw !== null) setRaw(null)
  }, [block, placeholder, version, raw, process, setRaw])
}
