// Purpose: 사이드바 접힘 상태 — 넓은 창에서 접은 것만 이 브라우저에 기억해 다음에 열어도 접힌 채로 시작한다(보드 답 D3-Q6 가 · UI-PRF-04 보기 상태는 서버로 보내지 않음).
// 좁은 창 서랍(열림 · 저절로)은 기억에 적지 않는다 — 처음 읽은 「접힘」 은 좁은 창에서 닫힌 서랍으로 그려지고, 서랍을 연 일이 넓은 창 접힘을 지우지 않는다.
// 좁은 창에서 넓은 창으로 바뀌면 그 자리 상태를 기억 값으로 맞춘다 — 서랍을 연 채 넓혀도 다음에 열 때와 같은 꼴(접힘 기억이면 접힘).
import { useCallback, useEffect, useState } from 'react'

export type SidebarFold = 'auto' | 'open' | 'closed'

/** 좁은 창(서랍) 매체 질의 — shell.css 의 767.98px 경계와 같다. */
export const SIDEBAR_NARROW = '(max-width: 767.98px)'
/** 이 브라우저에 적는 열쇠 — 값은 접힘일 때만 「closed」, 펼침이면 지운다. */
export const SIDEBAR_FOLD_KEY = 'capa-sidebar-fold'

function narrow(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia(SIDEBAR_NARROW).matches
}

/** 처음 값 — 넓은 창에서 접어 둔 적이 있으면 접힘, 아니면 저절로(넓은 창 펼침 · 좁은 창 접힌 서랍). */
export function readSidebarFold(): SidebarFold {
  try {
    return window.localStorage.getItem(SIDEBAR_FOLD_KEY) === 'closed' ? 'closed' : 'auto'
  } catch {
    return 'auto'
  }
}

function writeSidebarFold(closed: boolean): void {
  try {
    if (closed) window.localStorage.setItem(SIDEBAR_FOLD_KEY, 'closed')
    else window.localStorage.removeItem(SIDEBAR_FOLD_KEY)
  } catch {
    // 막힌 저장소 — 이 문서 동안만 남는다.
  }
}

/** 바깥 틀의 사이드바 상태 — 접기(«) · 펴기(») · 좁은 창 화면 고름 뒤 서랍 닫기. 넓은 창의 접기 · 펴기만 기억에 닿는다. */
export function useSidebarFold(): { fold: SidebarFold; collapse: () => void; expand: () => void; settle: () => void } {
  const [fold, setFold] = useState<SidebarFold>(readSidebarFold)
  const collapse = useCallback(() => {
    if (narrow()) {
      setFold('auto')
      return
    }
    writeSidebarFold(true)
    setFold('closed')
  }, [])
  const expand = useCallback(() => {
    if (!narrow()) writeSidebarFold(false)
    setFold('open')
  }, [])
  const settle = useCallback(() => {
    if (narrow()) setFold('auto')
  }, [])
  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return
    const list = window.matchMedia(SIDEBAR_NARROW)
    const onChange = () => {
      if (!list.matches) setFold(readSidebarFold())
    }
    list.addEventListener?.('change', onChange)
    return () => list.removeEventListener?.('change', onChange)
  }, [])
  return { fold, collapse, expand, settle }
}
