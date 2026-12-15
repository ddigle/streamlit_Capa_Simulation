// Purpose: 공용 메뉴(규격 K12) — 「<동사> ▾」 메뉴 Menu(고르면 닫힘)와 「내려받기 ▾」 메뉴 DownloadMenu(파일 고리 — 받아도 열린 채, 이어 다른 파일을 고름). 여는 단추 · 판 · 닫기는 공용 팝오버 한 벌이고 ↑ ↓ · Home · End 로 줄을 옮긴다.
// 드문 같은 갈래 동작 둘 이상은 이 메뉴 하나로 모은다(규칙집 UI-LAY-11). 내려받기 항목 그림은 파일 종류와 상관없이 내려받기 하나다(보드 D7-LOOK ③).
// look 은 옮기는 동안만 쓰는 옛 겉 이름 — 판은 팝오버 겉 표(Popover.tsx), 줄 꼴은 아래 표가 쥔다. 오른쪽 누름 메뉴는 ui/ContextMenu.
import { useRef, type KeyboardEvent } from 'react'
import { Icon } from '../Icon.tsx'
import { PopoverBox, type LegacyMenuLook } from './Popover.tsx'
import './menu.css'

/** 겉 — kit = 규격 겉. 나머지는 옮기는 동안만 쓰는 옛 겉(규격 ④ 에서 걷는다). */
export type MenuLook = 'kit' | LegacyMenuLook | 'shk' | 'pcd'

type Shell = {
  label: string
  icon?: string | null | undefined
  iconOnly?: boolean | undefined
  quiet?: boolean | undefined
  size?: 'sm' | 'md' | undefined
  name?: string | undefined
  disabled?: boolean | undefined
  help?: string | null | undefined
  align?: 'start' | 'end' | undefined
  /** 바깥이 쥔 열림 — 없으면 부품이 쥔다. */
  open?: boolean | undefined
  onOpenChange?: ((open: boolean) => void) | undefined
  look?: MenuLook | undefined
}
export type MenuItem = { label: string; icon?: string | null | undefined; name?: string | undefined; onPick: () => void }
export type DownloadItem = { label: string; href: string; file: string; name?: string | undefined }

/** 줄 꼴 — 클래스 · 메뉴 줄이라고 말하나(role) · 글을 <span> 으로 싸나. 줄 이름(data-key)은 준 것만 단다. */
const ROWS: Record<MenuLook, { className: string; role: boolean; span: boolean }> = {
  kit: { className: 'kit-menu-item', role: true, span: true },
  calc: { className: 'calc-button calc-download-item', role: true, span: true },
  gap: { className: 'eqg-download-item', role: true, span: true },
  plan: { className: 'capa-button capa-button-stretch', role: true, span: false },
  shk: { className: 'shk-menu-item', role: false, span: false },
  pcd: { className: 'pcd-secondary pcd-download', role: false, span: true },
}

/** 메뉴 줄 — 여는 단추(aria-expanded)를 뺀 고리 · 단추. */
const ITEM = 'a[href], button:not([aria-expanded])'

/** 열린 동안 ↑ ↓ · Home · End 로 줄을 옮긴다(오른쪽 누름 메뉴와 같은 걸음 — 끝에서 돈다). 여는 단추에 초점이 있으면 ↓ 첫 줄 · ↑ 끝 줄. */
function moveItem(event: KeyboardEvent<HTMLElement>): void {
  if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
  const items = [...event.currentTarget.querySelectorAll<HTMLElement>(ITEM)]
  if (!items.length) return
  const at = items.indexOf(document.activeElement as HTMLElement)
  let next: number
  if (event.key === 'ArrowDown') next = (at + 1) % items.length
  else if (event.key === 'ArrowUp') next = at <= 0 ? items.length - 1 : at - 1
  else if (event.key === 'Home') next = 0
  else if (event.key === 'End') next = items.length - 1
  else return
  event.preventDefault()
  items[next]?.focus()
}

/** 「<동사> ▾」 메뉴 — 고르면 닫고 그 일을 한다(초점은 여는 단추로 — 그 일이 팝업을 열면 닫힌 뒤 여는 단추로 돌아온다). */
export function Menu(props: Shell & { items: readonly MenuItem[] }) {
  const { items, look = 'kit', ...shell } = props
  const row = ROWS[look]
  const toggle = useRef<HTMLButtonElement>(null)
  return (
    <PopoverBox look={look} menu {...shell} toggleRef={toggle} onKeyDown={moveItem}>
      {(close) =>
        items.map((item, index) => (
          <button
            key={item.name ?? index}
            type="button"
            role={row.role ? 'menuitem' : undefined}
            className={row.className}
            data-key={item.name}
            onClick={() => {
              close()
              toggle.current?.focus()
              item.onPick()
            }}
          >
            <Icon name={item.icon} />
            {row.span ? <span>{item.label}</span> : item.label}
          </button>
        ))
      }
    </PopoverBox>
  )
}

/** 「내려받기 ▾」 — 파일마다 고리 한 줄. 항목을 눌러 받아도 판은 열린 채다(이어 다른 파일을 고른다 — 지금 st.popover 안 st.download_button). */
export function DownloadMenu(props: Shell & { items: readonly DownloadItem[] }) {
  const { items, look = 'kit', ...shell } = props
  const row = ROWS[look]
  return (
    <PopoverBox look={look} menu icon="download" {...shell} onKeyDown={moveItem}>
      {items.map((item) => (
        <a key={item.name ?? item.href} role={row.role ? 'menuitem' : undefined} className={row.className} href={item.href} download={item.file} data-key={item.name}>
          <Icon name="download" />
          {row.span ? <span>{item.label}</span> : item.label}
        </a>
      ))}
    </PopoverBox>
  )
}
