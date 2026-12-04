// Purpose: 저장 결과 칸(저장 단추 바로 아래)에 까닭이 서면 그 칸이 화면 밖일 때만 본문을 옮겨 보이게 한다(지금 REVEAL_NOTICE_SCRIPT).
// 지금 bigdataquery_registration 은 두 원천 길(DB 조회 · CSV 파일)이 같은 칸 · 같은 스크립트를 쓴다 — 칸에 알림을 그린 회차마다 칸의
// 마지막 알림을 scrollIntoView({block: "nearest"}) 로(이미 보이면 움직이지 않음). 단추를 화면 맨 아래에 두고 누르면 그 아래 까닭이
// 화면 밖이라 보이지 않던 자리(2026-11-01 E2E — 1920×1080).
import { useEffect, useRef } from 'react'

/** 칸에 새 까닭(`notice` — 같은 글이 다시 서도 `stamp` 가 바뀌면 다시)이 서면 다음 그림 틀에서 칸의 마지막 알림을 보이게 한다. */
export function useRevealNotice<T extends HTMLElement>(notice: string | null, stamp: number = 0) {
  const slot = useRef<T>(null)
  useEffect(() => {
    if (!notice) return
    const frame = requestAnimationFrame(() => {
      const box = slot.current
      if (!box) return
      // 어느 누름의 까닭을 보였는지 칸에 적는다(같은 글이 다시 서도 누름마다 다시 — 지금 스크립트 앞머리 일회 표지).
      box.dataset.revealed = String(stamp)
      const notes = box.querySelectorAll('.stl-notice')
      const last = notes.length ? notes[notes.length - 1] : null
      last?.scrollIntoView({ block: 'nearest' })
    })
    return () => cancelAnimationFrame(frame)
  }, [notice, stamp])
  return slot
}
