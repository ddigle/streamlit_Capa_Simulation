// Purpose: 3D 큰 지도 「설비 찾기」 줄 — FAB 도면 머리 칸과 같은 꼴(combobox + 펼침 후보 목록)로 이 층 설비를 거르고 짚어 고르며, 거른 목록을 그대로 차례로 삼아 순회를 시작한다.
// 목록은 칸을 누르거나 글을 치거나 ↓ 일 때 열리고(초점만으로는 열리지 않음), 초점을 잃으면 닫힌다. 목록 상자 어디를 눌러도 초점은 칸에 남는다.
// Esc 는 글과 목록을 함께 걷고, 걷을 것이 없으면 흘려 보내 3D 칸이 큰 지도를 닫는다. 한글 조합 중 키는 받지도 흘리지도 않는다.
// 「순회 시작」 은 글을 쳐 두 대 이상 걸렸을 때만 켜진다 — 목록이 닫혀 있어도 친 글로 거른 차례를 쓴다.
// 장면이 다시 서면 짚은 줄을 id 로 이어 쥔다. 친 글 · 짚은 줄은 이 칸이 서 있는 동안만 남는다(UI-PRF-04).
import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent as ReactKeyboardEvent, type RefObject } from 'react'
import { composingKey } from '../grid/core/list/ime.ts'
import { Icon } from '../ui/Icon.tsx'
import { StButton } from '../ui/stlike/stlike.tsx'
import { Tipped } from '../ui/Tip.tsx'
import { SPACE3D_TEXT } from './texts.ts'
import { TOUR_MIN } from './tour.ts'
import type { UnitBox } from './types.ts'
import { findUnits, unitName } from './unitFind.ts'

/** 목록 상자를 눌러도 칸이 초점을 잃지 않게 — 잃으면 목록이 닫힌다. */
const keepFocus = (event: { preventDefault(): void }) => event.preventDefault()

export function MapFind(props: {
  units: readonly UnitBox[]
  /** 찾기 줄 폭 · 목록 가장 큰 높이(px). */
  width: number
  listMaxPx: number
  inputRef: RefObject<HTMLInputElement | null>
  /** 도면에 테두리로 짚을 것 — 글로 거른 후보(글이 없거나 닫혔으면 null) · 짚은 설비. */
  onMarks: (ids: ReadonlySet<string> | null, active: string | null) => void
  /** 고른 설비로 간다 — 가지 못했으면(설 자리 없음) 거짓. */
  onGo: (unit: UnitBox) => boolean
  /** 거른 설비를 보이는 차례 그대로 순회로 삼는다 — 없으면 「순회 시작」 을 세우지 않는다. */
  onTour?: ((units: readonly UnitBox[]) => void) | undefined
  /** 친 글로 후보가 없게 된 때 그 글을 읽어 준다. */
  onSay?: ((text: string) => void) | undefined
}) {
  const { units, width, listMaxPx, inputRef, onMarks, onGo, onTour, onSay } = props
  const listId = useId()
  const listRef = useRef<HTMLDivElement>(null)
  // 마우스로 짚은 줄은 이미 보이는 자리라 목록을 굴리지 않는다.
  const pointedRef = useRef(false)
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [activeId, setActiveId] = useState<string | null>(null)
  const shown = useMemo(() => findUnits(units, query), [units, query])
  const held = activeId === null ? -1 : shown.findIndex((unit) => unit.id === activeId)
  const at = !open || !shown.length ? -1 : Math.max(0, held)
  const active = shown[at] ?? null
  const none = open && !shown.length
  const tourable = query.trim() !== '' && shown.length >= TOUR_MIN

  useEffect(() => {
    onMarks(open && query.trim() ? new Set(shown.map((unit) => unit.id)) : null, active?.id ?? null)
  }, [open, query, shown, active, onMarks])

  // 짚은 줄이 보이게 목록 안에서만 굴린다(scrollIntoView 는 페이지까지 굴린다).
  useLayoutEffect(() => {
    const pointed = pointedRef.current
    pointedRef.current = false
    const list = listRef.current
    const row = shown[at] ? list?.children[at] : null
    if (pointed || !list || !(row instanceof HTMLElement)) return
    if (row.offsetTop < list.scrollTop) list.scrollTop = row.offsetTop
    else if (row.offsetTop + row.offsetHeight > list.scrollTop + list.clientHeight) list.scrollTop = row.offsetTop + row.offsetHeight - list.clientHeight
  }, [at, shown])

  const clear = () => {
    setQuery('')
    setOpen(false)
    setActiveId(null)
  }

  const go = (unit: UnitBox) => {
    if (onGo(unit)) clear()
  }

  const onKeyDown = (event: ReactKeyboardEvent<HTMLInputElement>) => {
    if (composingKey(event.nativeEvent)) {
      event.stopPropagation()
      return
    }
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      event.stopPropagation()
      if (!open) {
        if (event.key === 'ArrowDown') setOpen(true)
        return
      }
      const next = shown[Math.min(shown.length - 1, Math.max(0, at + (event.key === 'ArrowDown' ? 1 : -1)))]
      if (next) setActiveId(next.id)
      return
    }
    if (event.key === 'Enter') {
      if (!active) return
      event.preventDefault()
      event.stopPropagation()
      go(active)
      return
    }
    if (event.key === 'Escape') {
      if (!open && !query) return
      event.preventDefault()
      event.stopPropagation()
      clear()
    }
  }

  const locked = !units.length
  const input = (
    <input
      ref={inputRef}
      type="text"
      className="stl-input capa-space3d-find-input"
      data-testid="capa-space3d-find"
      role="combobox"
      value={query}
      placeholder={SPACE3D_TEXT.find}
      aria-label={SPACE3D_TEXT.find}
      aria-autocomplete="list"
      aria-expanded={open}
      aria-controls={listId}
      aria-activedescendant={at >= 0 ? `${listId}-${at}` : undefined}
      aria-describedby={none ? `${listId}-none` : undefined}
      aria-keyshortcuts="F"
      autoComplete="off"
      spellCheck={false}
      disabled={locked}
      onChange={(event) => {
        const text = event.currentTarget.value
        if (shown.length && !findUnits(units, text).length) onSay?.(SPACE3D_TEXT.findNone)
        setQuery(text)
        setActiveId(null)
        setOpen(true)
      }}
      onClick={() => setOpen(true)}
      onBlur={() => {
        setOpen(false)
        setActiveId(null)
      }}
      onKeyDown={onKeyDown}
    />
  )

  return (
    <div className="capa-space3d-find" data-testid="capa-space3d-find-row" style={{ width: `${width}px` }}>
      <Icon name="search" />
      {locked ? (
        <Tipped text={SPACE3D_TEXT.findLock} focusable className="capa-space3d-find-lock">
          {input}
        </Tipped>
      ) : (
        input
      )}
      {onTour ? (
        <StButton
          testId="capa-space3d-tour-start"
          disabled={!tourable}
          help={tourable ? SPACE3D_TEXT.tourStartHelp(shown.length) : SPACE3D_TEXT.tourNeedTwo}
          onClick={() => {
            onTour(shown)
            clear()
          }}
        >
          {SPACE3D_TEXT.tourStart}
        </StButton>
      ) : null}
      {open && !locked ? (
        <div
          ref={listRef}
          id={listId}
          className="capa-space3d-find-list"
          data-testid="capa-space3d-find-list"
          // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 찾기 칸 후보 목록(FAB 도면 머리 칸과 같은 listbox — 위아래 키로 짚음)
          role="listbox"
          aria-label={SPACE3D_TEXT.findList}
          // 굴러가는 상자가 Tab 차례에 들지 않게 — 키는 찾기 칸이 받는다.
          tabIndex={-1}
          style={{ maxHeight: `${listMaxPx}px` }}
          onPointerDown={keepFocus}
          onMouseDown={keepFocus}
        >
          {shown.map((unit, index) => (
            <button
              key={unit.id}
              type="button"
              tabIndex={-1}
              // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 후보 한 줄(누르면 그 설비로 감)
              role="option"
              id={`${listId}-${index}`}
              aria-selected={index === at}
              data-unit={unit.id}
              className="capa-space3d-find-opt"
              onPointerMove={() => {
                if (index === at) return
                pointedRef.current = true
                setActiveId(unit.id)
              }}
              onClick={() => go(unit)}
            >
              <span className="capa-space3d-find-name">{unitName(unit)}</span>
              {unit.detail.trim() ? <span className="capa-space3d-find-detail">{unit.detail.trim()}</span> : null}
            </button>
          ))}
          {shown.length ? null : (
            // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 맞는 설비가 없음을 말하는 고를 수 없는 한 줄
            <div role="option" aria-selected="false" aria-disabled="true" id={`${listId}-none`} data-none="" className="capa-space3d-find-opt">
              {SPACE3D_TEXT.findNone}
            </div>
          )}
        </div>
      ) : null}
    </div>
  )
}
