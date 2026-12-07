// Purpose: 탭 오른쪽 누름 메뉴 — 「다른 탭 모두 닫기」 · 「모두 닫기」(개편 shell-03 · close-many (가)). role=menu · 화살표 · Home · End 로 옮기고, Esc · Tab 이면 닫고 연 탭 단추로 초점, 바깥 누름은 닫기만.
// 공용 작은 메뉴(ui/ContextMenu — grid-18)와 같은 계약(role=menu · 메뉴 키 · Shift+F10 · Esc → 연 단추)으로 shell/ 안 자리 부품으로 둔다 — 통합이 공용
// 부품으로 갈아 끼운다(이음매 S2 — 보이는 차이 0 이어야 함).
import { useEffect, useLayoutEffect, useRef, useState, type KeyboardEvent } from 'react'
import { createPortal } from 'react-dom'

export type TabMenuItem = { key: string; label: string; disabled: boolean; onPick: () => void }

/** 메뉴 자리 — 누른 자리(마우스) 또는 탭 아래 왼쪽 끝(키보드). 창 밖으로 나가면 안으로 들인다. */
export type MenuAt = { x: number; y: number }

const ITEM = '[role="menuitem"]:not([disabled])'

export function TabMenu(props: { label: string; at: MenuAt; items: readonly TabMenuItem[]; onClose: (refocus: boolean) => void }) {
  const box = useRef<HTMLDivElement>(null)
  const [place, setPlace] = useState(props.at)
  const closeRef = useRef(props.onClose)
  useEffect(() => {
    closeRef.current = props.onClose
  })
  // 잰 뒤 창 안으로 들인다(오른쪽 · 아래 끝 4px 틈).
  useLayoutEffect(() => {
    const node = box.current
    if (!node) return
    const rect = node.getBoundingClientRect()
    const x = Math.max(4, Math.min(props.at.x, window.innerWidth - rect.width - 4))
    const y = Math.max(4, Math.min(props.at.y, window.innerHeight - rect.height - 4))
    setPlace({ x, y })
  }, [props.at.x, props.at.y])
  // 열면 첫 항목에 초점(지금 브라우저 메뉴처럼 키보드로 곧바로 고름).
  useEffect(() => {
    box.current?.querySelector<HTMLElement>(ITEM)?.focus({ preventScroll: true })
  }, [])
  // 바깥 누름은 닫기만(누른 곳에 초점 — 브라우저 기본).
  useEffect(() => {
    const onDown = (event: PointerEvent) => {
      if (!box.current?.contains(event.target as Node)) closeRef.current(false)
    }
    document.addEventListener('pointerdown', onDown, true)
    return () => document.removeEventListener('pointerdown', onDown, true)
  }, [])
  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const items = [...(box.current?.querySelectorAll<HTMLElement>(ITEM) ?? [])]
    const at = items.indexOf(document.activeElement as HTMLElement)
    const go = (index: number) => {
      event.preventDefault()
      items[(index + items.length) % items.length]?.focus()
    }
    if (event.key === 'ArrowDown') go(at + 1)
    else if (event.key === 'ArrowUp') go(at < 0 ? items.length - 1 : at - 1)
    else if (event.key === 'Home') go(0)
    else if (event.key === 'End') go(items.length - 1)
    else if (event.key === 'Escape' || event.key === 'Tab') {
      event.preventDefault()
      event.stopPropagation()
      props.onClose(true)
    }
  }
  return createPortal(
    <div
      ref={box}
      role="menu"
      tabIndex={-1}
      aria-label={props.label}
      className="capa-tab-menu"
      data-testid="capa-tab-menu"
      lang="ko"
      style={{ left: `${place.x}px`, top: `${place.y}px` }}
      onKeyDown={onKeyDown}
      // 메뉴 키 · Shift+F10 이 연 뒤 브라우저가 초점 칸(첫 항목)에 쏘는 오른쪽 누름 · 메뉴 안 오른쪽 누름은 브라우저 메뉴를 띄우지 않는다.
      onContextMenu={(event) => event.preventDefault()}
    >
      {props.items.map((item) => (
        <button key={item.key} type="button" role="menuitem" tabIndex={-1} disabled={item.disabled} onClick={item.onPick}>
          {item.label}
        </button>
      ))}
    </div>,
    document.body,
  )
}
