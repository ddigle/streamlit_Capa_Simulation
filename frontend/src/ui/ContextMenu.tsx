// Purpose: 공용 작은 메뉴 — 오른쪽 누름 · 메뉴 키 · Shift+F10 이 여는 한 줄짜리 메뉴(role=menu)를 화면 · 편집 표가 함께 쓴다(grid-18 · 이음매 S2).
// 계약: 열면 첫 줄에 초점, ↑ ↓ · Home · End 로 줄 옮김, Enter · Space 로 고름, Esc · 바깥 누름 · Tab 이면 닫히고 초점은 연 자리(onClose 가
// 돌려줌)로. 메뉴 줄은 잠그지 않는다(UI-INP-07 — 고른 때 판정은 부르는 쪽). 자리는 연 점(마우스 자리 · 고른 칸 아래)에 화면 안으로 맞춘다.
// 탭 줄 메뉴(shell-03 — 다른 갈래 자리 부품)는 통합이 이 부품으로 갈아 끼운다(같은 계약 · 보이는 차이 0).
import { useEffect, useLayoutEffect, useRef, type KeyboardEvent as ReactKeyboardEvent } from 'react'

export interface ContextMenuItem {
  key: string
  label: string
  onPick: () => void
}

export interface ContextMenuProps {
  /** 메뉴 이름(접근성 이름). */
  label: string
  items: readonly ContextMenuItem[]
  /** 연 점(창 좌표). */
  at: { x: number; y: number }
  /** 닫힘 — picked 면 줄을 고른 뒤(초점은 부르는 쪽이 옮김), 아니면 Esc · 바깥 · Tab(연 자리로 초점을 돌린다). */
  onClose: (picked: boolean) => void
  dataKey?: string | undefined
}

const EDGE_PX = 4

export function ContextMenu(props: ContextMenuProps) {
  const box = useRef<HTMLDivElement>(null)
  const { onClose } = props

  // 화면 안으로 맞추고 첫 줄에 초점.
  useLayoutEffect(() => {
    const menu = box.current
    if (!menu) return
    const rect = menu.getBoundingClientRect()
    const left = Math.max(EDGE_PX, Math.min(props.at.x, window.innerWidth - rect.width - EDGE_PX))
    const top = props.at.y + rect.height > window.innerHeight - EDGE_PX ? Math.max(EDGE_PX, props.at.y - rect.height) : props.at.y
    menu.style.left = `${left}px`
    menu.style.top = `${top}px`
    menu.querySelector<HTMLElement>('[role="menuitem"]')?.focus({ preventScroll: true })
  }, [props.at.x, props.at.y])

  // 바깥 누름은 닫는다(초점은 연 자리로).
  useEffect(() => {
    const onDown = (event: MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) onClose(false)
    }
    document.addEventListener('mousedown', onDown, true)
    return () => document.removeEventListener('mousedown', onDown, true)
  }, [onClose])

  const onKeyDown = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    const items = [...(box.current?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? [])]
    const at = items.indexOf(document.activeElement as HTMLElement)
    if (event.key === 'Escape' || event.key === 'Tab') {
      event.preventDefault()
      event.stopPropagation()
      onClose(false)
    } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      const step = event.key === 'ArrowDown' ? 1 : -1
      items[(at + step + items.length) % Math.max(items.length, 1)]?.focus()
    } else if (event.key === 'Home' || event.key === 'End') {
      event.preventDefault()
      items[event.key === 'Home' ? 0 : items.length - 1]?.focus()
    }
  }

  return (
    // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 메뉴 그릇(role=menu · 메뉴 줄 role=menuitem — ARIA 메뉴 꼴)
    <div ref={box} className="capa-context-menu" role="menu" aria-label={props.label} data-key={props.dataKey} tabIndex={-1} onKeyDown={onKeyDown} onContextMenu={(event) => event.preventDefault()}>
      {props.items.map((item) => (
        <button
          key={item.key}
          type="button"
          role="menuitem"
          className="capa-context-menu-item"
          data-key={item.key}
          onClick={() => {
            onClose(true)
            item.onPick()
          }}
        >
          {item.label}
        </button>
      ))}
    </div>
  )
}
