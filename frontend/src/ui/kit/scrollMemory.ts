// Purpose: 공용 팝업의 굴린 자리 기억 — 글이 다 선 뒤 그 이름의 마지막 자리로 한 번 굴리고, 열린 동안 굴리면 적는다(굴림 칸은 규격 겉이면 몸, 옛 겉이면 팝업 상자 자신).
import { useEffect, useRef, type RefObject } from 'react'

/** 굴린 자리 기억 — 어디에 적는지(저장소)는 부르는 쪽 몫이다. */
export type ScrollMemory = {
  /** 자리를 적는 이름(화면 id 등). 비면 닫힌 것. */
  id: string | null
  /** 글이 다 섰나 — 서기 전에는 되살리지도 적지도 않는다(빈 팝업 · 다른 글의 자리를 덮어쓰지 않게). */
  ready: boolean
  read: (id: string) => number
  note: (id: string, top: number) => void
}

const scroller = (dialog: HTMLDialogElement): HTMLElement => dialog.querySelector<HTMLElement>(':scope > .kit-dialog-body') ?? dialog

export function useScrollMemory(dialog: RefObject<HTMLDialogElement | null>, memory: ScrollMemory | undefined): void {
  const restored = useRef<string | null>(null)
  const id = memory?.id ?? null
  const ready = Boolean(memory?.ready)
  const held = useRef(memory)
  useEffect(() => {
    held.current = memory
  })
  useEffect(() => {
    if (!id) {
      restored.current = null
      return
    }
    const node = dialog.current
    if (!node || !ready || restored.current === id) return
    scroller(node).scrollTop = held.current?.read(id) ?? 0
    restored.current = id
  }, [dialog, id, ready])
  // 열린 동안 굴리면 적는다(닫힌 팝업은 굴림 칸이 없어 닫을 때 읽으면 맨 위가 됨).
  useEffect(() => {
    const node = dialog.current
    if (!node || !id) return
    const box = scroller(node)
    const onScroll = () => {
      if (!node.open || restored.current !== id) return
      held.current?.note(id, box.scrollTop)
    }
    box.addEventListener('scroll', onScroll, { passive: true })
    return () => box.removeEventListener('scroll', onScroll)
  }, [dialog, id])
}
