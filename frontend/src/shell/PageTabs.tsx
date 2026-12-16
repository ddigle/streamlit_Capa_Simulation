// Purpose: 화면 탭 줄 — 머리 띠 아래.
// 탭마다 화면 아이콘 · 이름 · 고정 단추 · 닫기(고정 탭은 없음). 고정하지 않은
// 탭은 끌거나 Ctrl+Shift+←/→ 로 차례를 바꾼다. 탭을 옮길 때는 묻지 않는다(살려 두어 잃을 것이 없다 —
// UI-STA-02). 상한(10)에 걸린 화면은 열지 않고 알림 칸에 TAB-01 을 낸다(바깥 틀 — 지금 탭 줄 flash('limit')).
// 글은 지금 탭 줄 글 표(page_tabs.TEXT) — 탭 메뉴 글은 React 전용 새 글 표(api/shell_texts.py).
// 탭을 오른쪽 누르면(탭 줄 안만 — 밖은 브라우저 메뉴 그대로) 탭 메뉴 「다른 탭 모두 닫기」 · 「모두 닫기」, 키보드는 탭 이름 단추에서 메뉴 키 ·
// Shift+F10(개편 shell-03 · close-many (가)). 고정 탭은 남고 「다른 탭」 은 누른 탭도 남는다 — 닫을지 묻는 것은 바깥 틀 몫.
// 메뉴는 공용 작은 메뉴(ui/ContextMenu — 이음매 S2)에 탭 메뉴 꼴(.capa-tab-menu · 흐린 줄 · body 포털 · 바깥 누름은 닫기만)을 준다.
import { useEffect, useRef, useState, type CSSProperties } from 'react'
import type { Manifest } from '../api/types.ts'
import { ContextMenu } from '../ui/ContextMenu.tsx'
import { Icon } from '../ui/Icon.tsx'
import { focusLost } from '../ui/modal.ts'
import { moreOf, revealScroll, type StripMore } from '../ui/stripScroll.ts'
import { Funnel } from './HeaderChips.tsx'

/** 메뉴 자리 — 누른 자리(마우스) 또는 탭 아래 왼쪽 끝(키보드). 창 밖으로 나가면 부품이 안으로 들인다. */
type MenuAt = { x: number; y: number }

export type TabView = {
  key: string
  label: string
  icon: string | null
  pinned: boolean
  implementing: boolean
  /** 「구현중」 표지 풍선(지금 wip_title). */
  wipTitle?: string | undefined
  /** 탭 풍선의 화면 제목(사이드바 이름 — 지금 _tooltip 의 spec.title). 없으면 이름. */
  title?: string | undefined
  /** 저장 · 적용하지 않은 것(풍선 꼬리 — 「적어 둔 답변 2건」). 있으면 주황 점(지금 is-dirty). */
  dirty?: string | undefined
  /** 공용 공정 깔때기 표지(지금 process_field.tab_mark — 없는 공정이 있으면 주황). */
  proc?: { miss: boolean; title: string } | null
}

export type TabTexts = Record<'nav' | 'close' | 'pin' | 'limit' | 'moved' | 'wip' | 'dirty' | 'leave', string>

export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (_whole, name: string) => String(values[name] ?? ''))
}

/** 알림창 짧은 글 — 빈칸을 하나로 접고 길면 끝을 말줄임(지금 탭 줄 shortText · alerts.SHORT_LIMIT). */
export function shortText(value: string, limit: number): string {
  const flat = value.split(/\s+/).filter(Boolean).join(' ')
  return flat.length <= limit ? flat : `${flat.slice(0, limit - 1).trimEnd()}…`
}

/** 초점 둘 곳이 사라졌으면(닫은 탭의 단추가 함께 걷혀 문서나 닫힌 확인창 칸에 남음) 지금 탭 단추에 초점을 둔다 — 사용자가 다른 곳에 둔 초점은 그대로. */
export function focusActiveTab(): void {
  if (!focusLost()) return
  document.querySelector<HTMLElement>('[data-testid="capa-shell-tabs"] [data-active] .capa-page-tab-label')?.focus({ preventScroll: true })
}

/** 탭 메뉴 여럿 닫기 — 「다른 탭 모두 닫기」(누른 탭 · 고정 탭 남음) · 「모두 닫기」(고정 탭 남음). */
export type CloseManyMode = 'others' | 'all'

/** 줄 시작 쪽을 끝으로 볼 가린 폭 — 첫 탭의 왼 테 1px · 안 여백 0.625rem(8.75px)과 그림 글자 옆 틈(머티리얼 그림 2/24em, 1px 남짓)까지는
 * 가려도 첫 탭 그림이 잘리지 않는다. 지금 탭을 보이려고 줄 끝까지 굴려도 이 안쪽이면(배율 화면의 소수 위치 포함) 시작 쪽 표지가 첫 탭 그림을 덮지 않는다. */
export const PAGE_TAB_START_SLACK_PX = 11

/** 그 탭이 가장자리 흐림 밖에 다 보이게 목록만 옆으로 민다. */
function reveal(list: HTMLElement, key: string): void {
  const item = list.querySelector<HTMLElement>(`[data-tab="${CSS.escape(key)}"]`)
  if (!item) return
  const left = item.offsetLeft - list.offsetLeft
  const next = revealScroll(left, left + item.offsetWidth, list.scrollLeft, list.clientWidth)
  if (next !== list.scrollLeft) list.scrollLeft = next
}

export function PageTabs(props: {
  tabs: readonly TabView[]
  active: string
  texts: TabTexts | Manifest['texts']['tabs']
  onGo: (key: string) => void
  onClose: (key: string) => void
  onPin: (key: string) => void
  onMove: (key: string, index: number) => number | null
  /** 탭 메뉴의 여럿 닫기(개편 shell-03). 없거나 메뉴 글이 없으면 탭 메뉴를 세우지 않는다(브라우저 메뉴 그대로). */
  onCloseMany?: (key: string, mode: CloseManyMode) => void
}) {
  const [dragging, setDragging] = useState<string | null>(null)
  const [announce, setAnnounce] = useState('')
  const list = useRef<HTMLDivElement>(null)
  // 탭이 더 있는 쪽 — 그 가장자리를 흐리고 화살표 표지를 단다(화면 안 탭 줄 ui/kit/Tabs 와 같은 꼴, shell.css). 넘쳐 선 얇은 손잡이의 두께는 탭 높이 · 표지
  // 자리가 쓴다(표지 · 탭이 손잡이와 겹치지 않게).
  const [more, setMore] = useState<StripMore>('')
  const [bar, setBar] = useState(0)
  // 지금 탭이 늘 보이게 목록의 가로 위치만 맞춘다(scrollIntoView 는 본문 세로 스크롤까지 움직인다) — 탭을 옮길 때와
  // 목록 폭이 바뀔 때(창 · 사이드바). 지금 탭 줄 S.reveal 과 같다. 탭 폭만 바뀌면(가리킴 · 점) 굴리지 않고 표지만 다시 본다.
  useEffect(() => {
    const element = list.current
    if (!element) return
    const mark = () => {
      setMore(moreOf(element, PAGE_TAB_START_SLACK_PX))
      setBar(element.offsetHeight - element.clientHeight)
    }
    const fit = () => {
      if (props.tabs.some((tab) => tab.key === props.active)) reveal(element, props.active)
      mark()
    }
    fit()
    if (typeof ResizeObserver === 'undefined') return
    const row = new ResizeObserver(fit)
    row.observe(element)
    const items = new ResizeObserver(mark)
    for (const item of element.children) items.observe(item)
    return () => {
      row.disconnect()
      items.disconnect()
    }
  }, [props.active, props.tabs])

  const texts: Manifest['texts']['tabs'] = props.texts
  const menuOn = Boolean(props.onCloseMany && texts.close_others && texts.close_all)
  // 열린 탭 메뉴 — 누른 탭과 자리. 같은 탭에 거듭 열려도(키 · 오른쪽 누름 둘 다 오는 브라우저) 한 번만 선다.
  const [menu, setMenu] = useState<{ key: string; at: MenuAt } | null>(null)
  const openMenu = (key: string, at: MenuAt | null) => {
    if (!menuOn) return
    if (menu?.key === key) return
    const item = list.current?.querySelector<HTMLElement>(`[data-tab="${CSS.escape(key)}"]`)
    const box = item?.getBoundingClientRect()
    setMenu({ key, at: at ?? { x: box?.left ?? 0, y: box?.bottom ?? 0 } })
  }
  const labelButton = (key: string) =>
    list.current?.querySelector<HTMLElement>(`[data-tab="${CSS.escape(key)}"] .capa-page-tab-label`) ?? null
  const closeMenu = (refocus: boolean) => {
    const opener = menu?.key ?? null
    setMenu(null)
    if (refocus && opener !== null) labelButton(opener)?.focus({ preventScroll: true })
  }

  const moved = (label: string, target: number | null) => {
    if (target !== null) setAnnounce(fill(props.texts.moved, { label, index: target + 1 }))
  }

  const menuTab = menu ? props.tabs.find((tab) => tab.key === menu.key) : undefined
  const closable = (key: string) => props.tabs.some((tab) => tab.key !== key && !tab.pinned)
  return (
    // 글자 언어 ko — 지금 탭 줄 부품 뿌리(page_tabs.html <nav class="capa-tabs" lang="ko">)와 같다(문서는 en).
    <div className="capa-page-tabs" lang="ko" data-more={more || undefined} data-testid="capa-shell-tabs" style={bar ? ({ '--page-tab-bar': `${bar}px` } as CSSProperties) : undefined}>
      <div role="tablist" aria-label={props.texts.nav} className="capa-page-tab-list" ref={list} onScroll={(event) => setMore(moreOf(event.currentTarget, PAGE_TAB_START_SLACK_PX))}>
        {props.tabs.map((tab, index) => (
          <div
            key={tab.key}
            className="capa-page-tab"
            data-tab={tab.key}
            data-pinned={tab.pinned || undefined}
            data-active={props.active === tab.key || undefined}
            data-dragging={dragging === tab.key || undefined}
            draggable={!tab.pinned}
            // 글쇠로 온 초점(이름 · 핀 · 닫기)은 흐림 밖에 다 보인다 — 마우스로 누르는 사이에는 밀지 않는다.
            onFocus={(event) => {
              if (list.current && event.target.matches(':focus-visible')) reveal(list.current, tab.key)
            }}
            onDragStart={(event) => {
              setDragging(tab.key)
              event.dataTransfer.effectAllowed = 'move'
              event.dataTransfer.setData('text/plain', tab.key)
            }}
            onDragEnd={() => setDragging(null)}
            // 탭 위 오른쪽 누름만 가로챈다 — 탭 줄 빈 곳 · 탭 줄 밖은 브라우저 메뉴 그대로. 키보드가 쏜 오른쪽 누름(자리 0 · 0)은 탭 아래에 연다.
            onContextMenu={(event) => {
              if (!menuOn) return
              event.preventDefault()
              const pointed = event.clientX !== 0 || event.clientY !== 0
              openMenu(tab.key, pointed ? { x: event.clientX, y: event.clientY } : null)
            }}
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
              title={tab.dirty ? `${tab.title ?? tab.label} — ${tab.dirty}` : (tab.title ?? tab.label)}
              data-dirty={tab.dirty ? true : undefined}
              onClick={() => props.onGo(tab.key)}
              onKeyDown={(event) => {
                // 메뉴 키 · Shift+F10 — 탭 메뉴(UI-INP-02 마우스 대안).
                if (event.key === 'ContextMenu' || (event.key === 'F10' && event.shiftKey && !event.ctrlKey && !event.altKey && !event.metaKey)) {
                  if (!menuOn) return
                  event.preventDefault()
                  openMenu(tab.key, null)
                  return
                }
                if (!event.ctrlKey || !event.shiftKey || tab.pinned) return
                if (event.code !== 'ArrowLeft' && event.code !== 'ArrowRight') return
                event.preventDefault()
                moved(tab.label, props.onMove(tab.key, index + (event.code === 'ArrowLeft' ? -1 : 1)))
              }}
            >
              <Icon name={tab.icon} />
              <span className="capa-page-tab-name">{tab.label}</span>
              {tab.proc ? (
                <span className="capa-page-tab-proc" data-miss={tab.proc.miss || undefined} title={tab.proc.title}>
                  <Funnel className="capa-page-tab-funnel" />
                  <span className="capa-sr-only"> {tab.proc.title}</span>
                </span>
              ) : null}
              {tab.implementing ? (
                <span className="capa-wip" title={tab.wipTitle || undefined}>
                  {props.texts.wip}
                </span>
              ) : null}
              {tab.dirty ? (
                <>
                  <span className="capa-page-tab-dot" aria-hidden="true" />
                  <span className="capa-sr-only"> {props.texts.dirty}</span>
                </>
              ) : null}
            </button>
            <button
              type="button"
              className="capa-page-tab-pin"
              aria-label={fill(props.texts.pin, { label: tab.label })}
              title={fill(props.texts.pin, { label: tab.label })}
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
                title={fill(props.texts.close, { label: tab.label })}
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
      {menu && menuTab && props.onCloseMany ? (
        <ContextMenu
          label={fill(texts.menu ?? '{label}', { label: menuTab.label })}
          at={menu.at}
          className="capa-tab-menu"
          itemClassName=""
          testId="capa-tab-menu"
          lang="ko"
          portal
          // 고른 줄은 onPick 이 닫고 초점을 옮긴다 — 여기는 Esc · Tab(연 탭 단추로)만, 바깥 누름은 닫기만(누른 곳 초점 그대로).
          onClose={(picked) => {
            if (!picked) closeMenu(true)
          }}
          onOutside={() => closeMenu(false)}
          items={(['others', 'all'] as const).map((mode) => ({
            key: mode,
            label: (mode === 'others' ? texts.close_others : texts.close_all) ?? '',
            // 닫을 탭이 없으면 흐린 항목(고정 · 누른 탭만 남은 줄).
            disabled: mode === 'others' ? !closable(menu.key) : !props.tabs.some((tab) => !tab.pinned),
            onPick: () => {
              const key = menu.key
              // 초점은 누른 탭 단추로 먼저 — 확인창이 서면 그곳이 연 자리라 닫을 때 돌아온다. 그 탭이 닫혔으면 지금 탭 단추로.
              labelButton(key)?.focus({ preventScroll: true })
              setMenu(null)
              props.onCloseMany?.(key, mode)
              window.requestAnimationFrame(focusActiveTab)
            },
          }))}
        />
      ) : null}
    </div>
  )
}
