// Purpose: F8 — 어느 화면에서든 Alarm 판을 열고 가장 새 줄에 초점을 두며, F8 로 연 판을 Esc 로 닫으면 F8 앞 초점 자리로 돌아간다(개편 shell-15 · f8 (가)).
// 판이 열려 있으면 줄 초점만 옮긴다(돌아갈 자리는 처음 F8 앞 그대로). × · 판 끝 Tab · Alarm 단추로 연 판의 Esc 는 지금처럼 Alarm 단추로.
// 한글 조합 중 · 모달 팝업이나 전체 화면 표가 열린 동안은 무시한다 — 모달 동안 F8 갈 곳은 정하지 않았다(f8 카드 「함께 정할 몫」 — held_part).
import { useCallback, useEffect, useRef } from 'react'
import { ALARM_BUTTON } from './AlertCenter.tsx'

/** F8 한 번(조합 · 덧키 없음)인가. */
export function isAlarmKey(event: Pick<KeyboardEvent, 'key' | 'code' | 'isComposing' | 'keyCode' | 'ctrlKey' | 'altKey' | 'metaKey' | 'shiftKey'>): boolean {
  if (event.key !== 'F8' && event.code !== 'F8') return false
  if (event.isComposing || event.keyCode === 229) return false
  return !(event.ctrlKey || event.altKey || event.metaKey || event.shiftKey)
}

/** 모달이 열려 있나 — 공용 팝업 · 전체 화면 표는 모두 showModal 로 여는 열린 <dialog> 다. 모달이 아닌 떠 있는 판(Alarm 판 · 머리 칩
 *  판 — <dialog open>)은 빼고 센다. */
export function modalOpen(root: ParentNode = document): boolean {
  return root.querySelector('dialog[open]:not(.capa-alarm-panel):not(.capa-chip-panel)') !== null
}

/** F8 을 듣는다 — `show` 는 판을 열고 `focusRow` 는 가장 새 줄 초점을 청한다(열려 있으면 줄 초점만). 돌려주는 `closed` 는 판이 닫힐 때
 *  부른다: `refocus` 면 초점을 돌리는데, F8 로 연 판을 Esc 로 닫았으면 F8 앞 자리, 아니면 Alarm 단추로 간다. */
export function useAlarmKey(open: boolean, show: () => void, focusRow: () => void): (refocus: boolean, escape: boolean) => void {
  // F8 로 판을 연 때 초점이 있던 자리 — 판이 닫히면(어느 길로든) 버린다.
  const back = useRef<HTMLElement | null>(null)
  const openRef = useRef(open)
  useEffect(() => {
    openRef.current = open
    if (!open) back.current = null
  }, [open])
  const showRef = useRef(show)
  const rowRef = useRef(focusRow)
  useEffect(() => {
    showRef.current = show
    rowRef.current = focusRow
  })
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.defaultPrevented || !isAlarmKey(event) || modalOpen()) return
      event.preventDefault()
      if (!openRef.current) {
        const active = document.activeElement
        back.current = active instanceof HTMLElement && active !== document.body ? active : null
        showRef.current()
      }
      rowRef.current()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])
  return useCallback((refocus: boolean, escape: boolean) => {
    const saved = back.current
    back.current = null
    if (!refocus) return
    const target = escape && saved?.isConnected ? saved : document.querySelector<HTMLElement>(ALARM_BUTTON)
    target?.focus({ preventScroll: true })
  }, [])
}
