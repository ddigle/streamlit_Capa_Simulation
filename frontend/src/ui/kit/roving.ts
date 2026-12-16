// Purpose: 한 줄에 선 고르는 칸(탭 줄 · 고르기 묶음)의 글쇠 한 벌 — 줄에 Tab 한 번으로 닿고 ← → · Home · End 로 옮긴다(끝에서 돎). 화살표는 곧바로 고르되 잇달아 누르면 보이는 고름만 따라가고 멈춘 뒤 마지막 고름을 한 번 알린다(UI-PRF-02 · UI-ACC-05). 손 고르기 줄은 초점만 옮기고 Enter · Space 로 고른다.
import { useCallback, useEffect, useRef, useState, type FocusEvent, type KeyboardEvent } from 'react'

/** 화살표를 멈춘 뒤 마지막 고름을 알리기까지 — 줄을 지나가는 동안 칸마다 다시 받거나 셈하지 않게. */
export const PICK_SETTLE_MS = 300
/** 알린 고름을 값보다 먼저 보이는 동안 — 그 안에 값이 따라오지 않으면(서버가 되쓴 고름) 다시 값을 보인다. */
export const PICK_HOLD_MS = 3000

export type RovingOptions<K> = {
  /** 줄에 선 차례대로의 값. */
  keys: readonly K[]
  value: K | null
  onPick: (key: K) => void
  /** 초점을 받는 칸인가(잠겨 초점을 못 받는 칸은 건너뛴다). */
  stops?: ((index: number) => boolean) | undefined
  /** 고를 수 있는 칸인가(까닭 풍선을 여는 잠긴 칸은 초점만 받는다). */
  picks?: ((index: number) => boolean) | undefined
  /** 손 고르기 — 고르면 무거운 계산이 돌거나, 편집 표가 열려 초점을 받거나, 하던 것이 바뀌는 줄. */
  manual?: boolean | undefined
  /** ↑ ↓ 로도 옮긴다(라디오). */
  vertical?: boolean | undefined
}

const always = () => true

export function useRoving<K>(options: RovingOptions<K>) {
  const { keys, value, onPick, stops = always, picks = always, manual, vertical } = options
  const items = useRef<(HTMLElement | null)[]>([])
  // 초점이 선 칸 — 없으면 Tab 은 고른 칸에 닿는다.
  const [at, setAt] = useState<number | null>(null)
  // 화살표로 옮긴 고름 — 값이 따라올 때까지 보이는 고름이다. sent: 알렸고 값을 기다린다.
  const [held, setHeld] = useState<{ key: K; sent: boolean } | null>(null)
  const pending = useRef<{ key: K; timer: ReturnType<typeof setTimeout> } | null>(null)
  const hold = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const latest = useRef({ value, onPick })
  useEffect(() => {
    latest.current = { value, onPick }
  })
  const [seen, setSeen] = useState(value)
  if (!Object.is(seen, value)) {
    setSeen(value)
    if (held?.sent) setHeld(null)
  }

  /** 기다리던 고름을 버린다(누름이 대신한다). */
  const cancel = useCallback(() => {
    if (pending.current) clearTimeout(pending.current.timer)
    pending.current = null
    setHeld(null)
  }, [])
  /** 기다리던 고름을 지금 알린다. */
  const flush = useCallback(() => {
    const wait = pending.current
    if (!wait) return
    clearTimeout(wait.timer)
    pending.current = null
    if (Object.is(wait.key, latest.current.value)) {
      setHeld(null)
      return
    }
    setHeld({ key: wait.key, sent: true })
    clearTimeout(hold.current)
    hold.current = setTimeout(() => setHeld((now) => (now?.sent ? null : now)), PICK_HOLD_MS)
    latest.current.onPick(wait.key)
  }, [])
  // 줄이 걷히거나 화면이 숨으면 고르던 것을 잃지 않게 바로 알린다.
  useEffect(
    () => () => {
      flush()
      clearTimeout(hold.current)
    },
    [flush],
  )

  const stepTo = (key: string, from: number): number | null => {
    const count = keys.length
    const walk = (start: number, by: 1 | -1): number => {
      for (let tried = 0, index = start; tried < count; tried += 1, index += by) {
        const next = ((index % count) + count) % count
        if (stops(next)) return next
      }
      return from
    }
    if (key === 'ArrowRight' || (vertical && key === 'ArrowDown')) return walk(from + 1, 1)
    if (key === 'ArrowLeft' || (vertical && key === 'ArrowUp')) return walk(from - 1, -1)
    if (key === 'Home') return walk(0, 1)
    if (key === 'End') return walk(count - 1, -1)
    return null
  }

  const shown = held ? held.key : value
  const chosen = keys.findIndex((key) => Object.is(key, shown))
  const home = at !== null && at < keys.length && stops(at) ? at : chosen >= 0 && stops(chosen) ? chosen : keys.findIndex((_key, index) => stops(index))

  return {
    /** 보이는 고름 — 값이 따라오기 전에도 화살표를 곧바로 따른다. */
    shown,
    cancel,
    /** Tab 이 닿는 칸은 줄에 하나다. */
    tabIndex: (index: number): 0 | -1 => (index === home ? 0 : -1),
    item: (index: number) => ({
      ref: (element: HTMLElement | null) => {
        items.current[index] = element
      },
      onFocus: () => setAt(index),
      // 줄 밖으로 나가면 기다리던 고름을 바로 알린다.
      onBlur: (event: FocusEvent<HTMLElement>) => {
        if (event.relatedTarget && items.current.includes(event.relatedTarget as HTMLElement)) return
        flush()
        setHeld(null)
        setAt(null)
      },
      onKeyDown: (event: KeyboardEvent<HTMLElement>) => {
        if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return
        const next = stepTo(event.key, index)
        if (next === null) return
        event.preventDefault()
        if (next === index) return
        items.current[next]?.focus()
        const key = keys[next]
        if (manual || key === undefined || !picks(next)) return
        if (pending.current) clearTimeout(pending.current.timer)
        pending.current = { key, timer: setTimeout(flush, PICK_SETTLE_MS) }
        setHeld({ key, sent: false })
      },
    }),
  }
}
