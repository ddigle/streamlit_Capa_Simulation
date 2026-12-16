// Purpose: 공용 탭 줄 부품(규격 K7) — 한 화면 · 한 팝업 안의 갈래를 밑줄 탭으로 바꾼다(그림 + 이름 + 적용 전 점). 글쇠는 고르기 묶음과 한 벌(roving)이다. 몸(tabpanel)과 고른 탭 값은 부르는 쪽이 쥔다.
// 앱 탭 줄(shell/PageTabs)은 틀이고, 짧은 보기 · 종류는 고르기 묶음(Segmented)이다.
import { useImperativeHandle, useLayoutEffect, useRef, useState, type Ref } from 'react'
import { Icon } from '../Icon.tsx'
import { EDGE_PX, moreOf, revealScroll, type StripMore } from '../stripScroll.ts'
import { useRoving } from './roving.ts'
import './tabs.css'

export type TabItem<K extends string = string> = {
  key: K
  label: string
  icon?: string | null | undefined
  /** 남은 편집이 있는 탭 — 점과 함께 이 말을 읽는다. */
  pending?: string | undefined
  /** 탭 단추 id · 그 탭의 몸 id. */
  id?: string | undefined
  panel?: string | undefined
  name?: string | undefined
}
export type TabsProps<K extends string = string> = {
  label: string
  items: readonly TabItem<K>[]
  value: K
  onChange: (key: K) => void
  name?: string | undefined
  testId?: string | undefined
  /** 화면이 다시 읽는 동안 줄을 천천히 흐린다(ui/stale.ts). */
  staleSlow?: 'true' | undefined
  /** 구르는 칸(팝업 몸) 위끝에 붙박는다. */
  sticky?: boolean | undefined
  listRef?: Ref<HTMLDivElement> | undefined
  /** 손 고르기 — 화살표는 초점만 옮기고 Enter · Space 로 고른다(roving). 고르면 편집 표가 열려 초점을 받는 줄만. */
  manual?: boolean | undefined
}

/** 고른 탭 옆에 남기는 폭 — 가장자리 흐림 + 탭 안 여백. 고른 탭은 흐림 밖이고 이웃 탭은 그림이 비쳐 이어서 누를 수 있다. */
const ROOM_PX = EDGE_PX + 24

/** 줄의 몇째 탭. */
const tabAt = (list: HTMLElement, index: number) => (index < 0 ? null : (list.children[index] as HTMLElement | undefined))

/** 그 탭이 다 보이게 줄만 옆으로 민다(화면은 구르지 않는다). 줄이 아직 안 보이면(닫힌 팝업) 잴 것이 없다. */
function reveal(list: HTMLElement, tab: HTMLElement | null | undefined): void {
  const box = list.getBoundingClientRect()
  if (!tab || !box.width) return
  const own = tab.getBoundingClientRect()
  const left = own.left - box.left + list.scrollLeft
  // 줄이 탭보다 조금만 넓으면 양쪽을 같은 폭으로 — 왼쪽 · 오른쪽 어긋남이 번갈아 서지 않는다.
  const room = Math.min(ROOM_PX, Math.max(0, (box.width - own.width) / 2))
  const next = revealScroll(left, left + own.width, list.scrollLeft, box.width, room)
  if (next !== list.scrollLeft) list.scrollLeft = next
}

export function Tabs<K extends string = string>(props: TabsProps<K>) {
  const { items, value, onChange, listRef } = props
  const list = useRef<HTMLDivElement>(null)
  const roving = useRoving<K>({ keys: items.map((item) => item.key), value, onPick: onChange, manual: props.manual })
  const at = items.findIndex((item) => item.key === value)
  const count = items.length
  const [more, setMore] = useState<StripMore>('')
  useImperativeHandle(listRef, () => list.current as HTMLDivElement)
  // 고른 탭은 늘 다 보인다 — 탭을 옮길 때와, 줄 · 탭 폭이 바뀔 때(창 · 사이드바 · 세로 손잡이 · 점, 폭 0 이던 팝업이 열릴 때).
  useLayoutEffect(() => {
    const row = list.current
    if (!row) return
    const fit = () => {
      reveal(row, tabAt(row, at))
      setMore(moreOf(row))
    }
    fit()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(fit)
    for (const part of [row, ...[...row.children].slice(0, count)]) observer.observe(part)
    return () => observer.disconnect()
  }, [at, count])
  return (
    <div className="kit-tabs-row" data-more={more || undefined} data-stale-slow={props.staleSlow} data-sticky={props.sticky || undefined}>
      <div ref={list} className="kit-tabs" role="tablist" aria-label={props.label} data-key={props.name} data-testid={props.testId} onScroll={(event) => setMore(moreOf(event.currentTarget))}>
        {items.map((item, index) => (
          <button
            key={item.key}
            ref={roving.item(index).ref}
            type="button"
            role="tab"
            id={item.id}
            className="kit-tab"
            aria-selected={item.key === roving.shown}
            aria-controls={item.panel}
            tabIndex={roving.tabIndex(index)}
            data-key={item.name}
            onClick={() => {
              roving.cancel()
              onChange(item.key)
            }}
            // 글쇠로 온 초점만 — 마우스로 누르는 사이 줄이 밀리면 뗀 자리가 다른 탭이다.
            onFocus={(event) => {
              roving.item(index).onFocus()
              if (list.current && event.currentTarget.matches(':focus-visible')) reveal(list.current, event.currentTarget)
            }}
            onBlur={roving.item(index).onBlur}
            onKeyDown={roving.item(index).onKeyDown}
          >
            <Icon name={item.icon} />
            <span>{item.label}</span>
            {item.pending ? <span className="kit-tab-dot" aria-label={item.pending} /> : null}
          </button>
        ))}
      </div>
    </div>
  )
}
