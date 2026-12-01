// 화면 탭 줄 — 머리 띠 아래. 탭마다 화면 아이콘 · 이름 · 고정 단추 · 닫기(고정 탭은 없음). 고정하지 않은
// 탭은 끌거나 Ctrl+Shift+←/→ 로 차례를 바꾼다. 탭을 옮길 때는 묻지 않는다(살려 두어 잃을 것이 없다 —
// UI-STA-02). 상한(10)에 걸린 화면은 열지 않고 알림 칸에 TAB-01 을 낸다(바깥 틀 — 지금 탭 줄 flash('limit')).
// 글은 지금 탭 줄 글 표(page_tabs.TEXT).
import { useEffect, useRef, useState } from 'react'
import { Icon } from '../ui/Icon.tsx'

export type TabView = { key: string; label: string; icon: string | null; pinned: boolean; implementing: boolean }

export type TabTexts = Record<'nav' | 'close' | 'pin' | 'limit' | 'moved' | 'wip', string>

export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_whole, name: string) => String(values[name] ?? ''))
}

/** 알림창 짧은 글 — 빈칸을 하나로 접고 길면 끝을 말줄임(지금 탭 줄 shortText · alerts.SHORT_LIMIT). */
export function shortText(value: string, limit: number): string {
  const flat = value.split(/\s+/).filter(Boolean).join(' ')
  return flat.length <= limit ? flat : `${flat.slice(0, limit - 1).trimEnd()}…`
}

/** 가장자리 흐림 폭(지금 탭 줄 EDGE_PX — 2rem). */
export const EDGE_PX = 32

/** 지금 탭이 보이게 할 가로 위치 — 보이면 그대로, 왼쪽 · 오른쪽으로 벗어나면 가장자리 폭만큼 들인다(지금 revealScroll). */
export function revealScroll(left: number, right: number, scrollLeft: number, clientWidth: number, edge = EDGE_PX): number {
  if (left < scrollLeft + edge) return Math.max(0, left - edge)
  if (right > scrollLeft + clientWidth - edge) return right - clientWidth + edge
  return scrollLeft
}

export function PageTabs(props: {
  tabs: readonly TabView[]
  active: string
  texts: TabTexts
  onGo: (key: string) => void
  onClose: (key: string) => void
  onPin: (key: string) => void
  onMove: (key: string, index: number) => number | null
}) {
  const [dragging, setDragging] = useState<string | null>(null)
  const [announce, setAnnounce] = useState('')
  const list = useRef<HTMLDivElement>(null)

  // 지금 탭이 늘 보이게 목록의 가로 위치만 맞춘다(scrollIntoView 는 본문 세로 스크롤까지 움직인다) — 탭을 옮길 때와
  // 목록 폭이 바뀔 때(창 · 사이드바). 지금 탭 줄 S.reveal 과 같다.
  useEffect(() => {
    const element = list.current
    if (!element || !props.tabs.some((tab) => tab.key === props.active)) return
    const reveal = () => {
      const item = element.querySelector<HTMLElement>(`[data-tab="${CSS.escape(props.active)}"]`)
      if (!item) return
      const left = item.offsetLeft - element.offsetLeft
      const next = revealScroll(left, left + item.offsetWidth, element.scrollLeft, element.clientWidth)
      if (next !== element.scrollLeft) element.scrollLeft = next
    }
    reveal()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(reveal)
    observer.observe(element)
    return () => observer.disconnect()
  }, [props.active, props.tabs])

  const moved = (label: string, target: number | null) => {
    if (target !== null) setAnnounce(fill(props.texts.moved, { label, index: target + 1 }))
  }

  return (
    <div className="capa-page-tabs" data-testid="capa-shell-tabs">
      <div role="tablist" aria-label={props.texts.nav} className="capa-page-tab-list" ref={list}>
        {props.tabs.map((tab, index) => (
          <div
            key={tab.key}
            className="capa-page-tab"
            data-tab={tab.key}
            data-pinned={tab.pinned || undefined}
            data-active={props.active === tab.key || undefined}
            data-dragging={dragging === tab.key || undefined}
            draggable={!tab.pinned}
            onDragStart={(event) => {
              setDragging(tab.key)
              event.dataTransfer.effectAllowed = 'move'
              event.dataTransfer.setData('text/plain', tab.key)
            }}
            onDragEnd={() => setDragging(null)}
            onDragOver={(event) => {
              if (dragging && dragging !== tab.key) event.preventDefault()
            }}
            onDrop={(event) => {
              event.preventDefault()
              if (dragging) {
                const label = props.tabs.find((item) => item.key === dragging)?.label ?? ''
                moved(label, props.onMove(dragging, index))
              }
              setDragging(null)
            }}
          >
            <button
              type="button"
              role="tab"
              aria-selected={props.active === tab.key}
              className="capa-page-tab-label"
              onClick={() => props.onGo(tab.key)}
              onKeyDown={(event) => {
                if (!event.ctrlKey || !event.shiftKey || tab.pinned) return
                if (event.code !== 'ArrowLeft' && event.code !== 'ArrowRight') return
                event.preventDefault()
                moved(tab.label, props.onMove(tab.key, index + (event.code === 'ArrowLeft' ? -1 : 1)))
              }}
            >
              <Icon name={tab.icon} />
              <span className="capa-page-tab-name" title={tab.label}>
                {tab.label}
              </span>
              {tab.implementing ? <span className="capa-wip">{props.texts.wip}</span> : null}
            </button>
            <button
              type="button"
              className="capa-page-tab-pin"
              aria-label={fill(props.texts.pin, { label: tab.label })}
              aria-pressed={tab.pinned}
              onClick={() => props.onPin(tab.key)}
            >
              <Icon name="keep" />
            </button>
            {tab.pinned ? null : (
              <button
                type="button"
                className="capa-page-tab-close"
                aria-label={fill(props.texts.close, { label: tab.label })}
                onClick={() => props.onClose(tab.key)}
              >
                <Icon name="close" />
              </button>
            )}
          </div>
        ))}
      </div>
      <div className="capa-sr-only" aria-live="polite">
        {announce}
      </div>
    </div>
  )
}
