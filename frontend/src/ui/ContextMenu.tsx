// Purpose: 공용 작은 메뉴 — 오른쪽 누름 · 메뉴 키 · Shift+F10 이 여는 한 줄짜리 메뉴(role=menu)를 화면 · 편집 표가 함께 쓴다(grid-18 · 이음매 S2).
// 계약: 열면 첫 줄에 초점, ↑ ↓ · Home · End 로 줄 옮김, Enter · Space 로 고름, Esc · 바깥 누름 · Tab 이면 닫히고 초점은 연 자리(onClose 가
// 돌려줌)로. 메뉴 줄은 잠그지 않는다(UI-INP-07 — 고른 때 판정은 부르는 쪽). 자리는 연 점(마우스 자리 · 고른 칸 아래)에 화면 안으로 맞춘다.
// 탭 줄 메뉴(shell-03)도 이 부품을 쓴다(이음매 S2) — 꼴(className · 줄 클래스 · lang)과 흐린 줄 · body 포털 · 바깥 누름 갈래(onOutside)만 부르는 쪽이
// 고르고, 기본값은 편집 표 칸 메뉴 꼴 그대로다.
import { useEffect, useLayoutEffect, useRef, type KeyboardEvent as ReactKeyboardEvent } from 'react'
import { createPortal } from 'react-dom'

export interface ContextMenuItem {
  key: string
  label: string
  onPick: () => void
  /** 흐린 줄(고를 수 없음 — 초점 · 화살표가 건너뜀). 기본 꺼짐 — 편집 표 칸 메뉴는 잠그지 않는다(UI-INP-07 — 고른 때 판정). */
  disabled?: boolean | undefined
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
  /** 바깥 누름 — 주면 onClose(false) 대신 이것만 부른다(초점은 누른 곳 그대로 — 탭 메뉴). 없으면 onClose(false). */
  onOutside?: (() => void) | undefined
  /** 메뉴 그릇 클래스(기본 capa-context-menu) · 줄 클래스(기본 capa-context-menu-item — 빈 글이면 없음). */
  className?: string | undefined
  itemClassName?: string | undefined
  testId?: string | undefined
  lang?: string | undefined
  /** body 로 포털(탭 줄처럼 쌓임 맥락 안에서 여는 쪽). 기본 꺼짐 — 연 자리에 그린다. */
  portal?: boolean | undefined
}

const EDGE_PX = 4
const ITEM = '[role="menuitem"]:not([disabled])'

export function ContextMenu(props: ContextMenuProps) {
  const box = useRef<HTMLDivElement>(null)
  const { onClose, onOutside } = props

  // 화면 안으로 맞추고 첫 줄에 초점.
  useLayoutEffect(() => {
    const menu = box.current
    if (!menu) return
    const rect = menu.getBoundingClientRect()
    const left = Math.max(EDGE_PX, Math.min(props.at.x, window.innerWidth - rect.width - EDGE_PX))
    const top = props.at.y + rect.height > window.innerHeight - EDGE_PX ? Math.max(EDGE_PX, props.at.y - rect.height) : props.at.y
    menu.style.left = `${left}px`
    menu.style.top = `${top}px`
    menu.querySelector<HTMLElement>(ITEM)?.focus({ preventScroll: true })
  }, [props.at.x, props.at.y])

  // 바깥 누름은 닫는다(초점은 연 자리로 — onOutside 를 주면 그것만). pointerdown · mousedown 가운데 먼저 온 것 한 번.
  useEffect(() => {
    let done = false
    const onDown = (event: Event) => {
      if (done || !box.current || box.current.contains(event.target as Node)) return
      done = true
      if (onOutside) onOutside()
      else onClose(false)
    }
    document.addEventListener('pointerdown', onDown, true)
    document.addEventListener('mousedown', onDown, true)
    return () => {
      document.removeEventListener('pointerdown', onDown, true)
      document.removeEventListener('mousedown', onDown, true)
    }
  }, [onClose, onOutside])

  const onKeyDown = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    const items = [...(box.current?.querySelectorAll<HTMLElement>(ITEM) ?? [])]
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

  const itemClass = props.itemClassName ?? 'capa-context-menu-item'
  const menu = (
    // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 메뉴 그릇(role=menu · 메뉴 줄 role=menuitem — ARIA 메뉴 꼴)
    <div
      ref={box}
      className={props.className ?? 'capa-context-menu'}
      role="menu"
      aria-label={props.label}
      data-key={props.dataKey}
      data-testid={props.testId}
      lang={props.lang}
      tabIndex={-1}
      onKeyDown={onKeyDown}
      onContextMenu={(event) => event.preventDefault()}
    >
      {props.items.map((item) => (
        <button
          key={item.key}
          type="button"
          role="menuitem"
          className={itemClass || undefined}
          data-key={item.key}
          disabled={item.disabled}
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
  return props.portal ? createPortal(menu, document.body) : menu
}
