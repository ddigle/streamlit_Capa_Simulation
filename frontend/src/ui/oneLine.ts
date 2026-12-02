// Purpose: 표 위 단추 줄과 표 도구 막대를 한 줄로 — 지금 edit_grid.one_line_style 과 같은 규칙(설계 규칙 UI-LAY-11 · UI-ACC-02).
// 창 폭이
// 문턱(minWindow — 서버가 지금 상수 그대로 싣는다) 이상이고 단추 줄 뒤에 표지 · 거부 칸이 없으면 그리드 칸을 단추 줄 높이 + 칸 사이만큼
// 끌어올리고, 막대를 단추 줄 높이 · 같은 꼴로 맞춰 오른쪽에 세우며 왼쪽 reserve 를 비워 넘쳐도 단추를 덮지 않게 한다. 그보다 좁으면
// 막대가 표 바로 위 제 줄로 내려앉는다. 단추 줄 높이는 그려진 단추 줄을 잰다(Streamlit 단추 2.5rem 대신 이 화면 단추).
import { useCallback, useEffect, useState, useSyncExternalStore, type CSSProperties } from 'react'

export type OneLineLayout = { minWindow: number; reserve: number }

function useMedia(query: string | null): boolean {
  const subscribe = useCallback(
    (listener: () => void) => {
      if (!query || typeof window === 'undefined' || typeof window.matchMedia !== 'function') return () => {}
      const list = window.matchMedia(query)
      list.addEventListener('change', listener)
      return () => list.removeEventListener('change', listener)
    },
    [query],
  )
  return useSyncExternalStore(
    subscribe,
    () => (query && typeof window !== 'undefined' && typeof window.matchMedia === 'function' ? window.matchMedia(query).matches : false),
    () => false,
  )
}

/**
 * 단추 줄에 달 ref 와 그리드 칸에 줄 꼴(끌어올림 · 막대 칸 변수 — 한 줄이 서지 않으면 undefined).
 * layout: 서버 문턱 · enabled: 단추 줄이 작업 칸의 끝 칸인가(표지 · 거부 칸이 서면 풀림) · gap: 작업 칸과 그리드 칸 사이(px).
 */
export function useOneLine(layout: OneLineLayout | null | undefined, enabled: boolean, gap: number): [(node: HTMLElement | null) => void, CSSProperties | undefined] {
  const wide = useMedia(layout ? `screen and (min-width: ${layout.minWindow}px)` : null)
  const [row, setRow] = useState<HTMLElement | null>(null)
  const [height, setHeight] = useState(0)
  useEffect(() => {
    if (!row || typeof ResizeObserver === 'undefined') return
    // 처음 관찰에도 한 번 알린다 — 단추 줄이 접히거나 늘면 다시 잰다.
    const observer = new ResizeObserver(() => setHeight(row.offsetHeight))
    observer.observe(row)
    return () => observer.disconnect()
  }, [row])
  const style =
    layout && enabled && wide && height && row
      ? ({
          marginTop: -(height + gap),
          '--cg-toolbar-justify': 'flex-end',
          '--cg-toolbar-reserve': `${layout.reserve}px`,
          '--cg-tb-height': `${height}px`,
          '--cg-tb-radius': '8px',
          '--cg-tb-font': '0.875rem',
        } as CSSProperties)
      : undefined
  return [setRow, style]
}
