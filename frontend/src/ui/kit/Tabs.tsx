// Purpose: 공용 탭 줄 부품(규격 K7) — 한 화면 · 한 팝업 안의 갈래를 밑줄 탭으로 바꾼다(그림 + 이름 + 적용 전 점). 몸(tabpanel)과 고른 탭 값은 부르는 쪽이 쥔다.
// 앱 탭 줄(shell/PageTabs)은 틀이고, 짧은 보기 · 종류는 고르기 묶음(Segmented)이다.
import { useImperativeHandle, useLayoutEffect, useRef, useState, type Ref } from 'react'
import { Icon } from '../Icon.tsx'
import { EDGE_PX, revealScroll, stripMore, type StripMore } from '../stripScroll.ts'
import './tabs.css'

/** 글쇠 — roving(규격): 줄에 한 번 닿고 ← → · Home · End 로 옮김. arrows · each 는 글쇠를 한 꼴로 맞추기 전 자리만(장부) — 화살표만 · 탭마다 Tab 으로 닿음. */
export type TabKeys = 'roving' | 'arrows' | 'each'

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
  keys?: TabKeys | undefined
}

/** 누른 글쇠가 가리키는 탭 차례 — 옮기지 않는 글쇠면 null. */
function stepTo(key: string, at: number, count: number, keys: TabKeys): number | null {
  if (keys === 'each') return null
  if (key === 'ArrowRight') return (at + 1) % count
  if (key === 'ArrowLeft') return (at - 1 + count) % count
  if (keys === 'arrows') return null
  if (key === 'Home') return 0
  if (key === 'End') return count - 1
  return null
}

/** 고른 탭 옆에 남기는 폭 — 가장자리 흐림 + 탭 안 여백. 고른 탭은 흐림 밖이고 이웃 탭은 그림이 비쳐 이어서 누를 수 있다. */
const ROOM_PX = EDGE_PX + 24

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

/** 줄의 어느 쪽에 탭이 더 있나. */
const moreOf = (list: HTMLElement) => stripMore(list.scrollLeft, list.scrollWidth, list.clientWidth)

export function Tabs<K extends string = string>(props: TabsProps<K>) {
  const { items, value, onChange, listRef, keys = 'roving' } = props
  const list = useRef<HTMLDivElement>(null)
  const tabs = useRef<(HTMLButtonElement | null)[]>([])
  const at = items.findIndex((item) => item.key === value)
  const count = items.length
  const [more, setMore] = useState<StripMore>('')
  useImperativeHandle(listRef, () => list.current as HTMLDivElement)
  // 고른 탭은 늘 다 보인다 — 탭을 옮길 때와, 줄 · 탭 폭이 바뀔 때(창 · 사이드바 · 세로 손잡이 · 점, 폭 0 이던 팝업이 열릴 때).
  useLayoutEffect(() => {
    const row = list.current
    if (!row) return
    const fit = () => {
      reveal(row, tabs.current[at])
      setMore(moreOf(row))
    }
    fit()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(fit)
    for (const part of [row, ...tabs.current.slice(0, count)]) if (part) observer.observe(part)
    return () => observer.disconnect()
  }, [at, count])
  return (
    <div className="kit-tabs-row" data-more={more || undefined} data-stale-slow={props.staleSlow} data-sticky={props.sticky || undefined}>
      <div ref={list} className="kit-tabs" role="tablist" aria-label={props.label} data-key={props.name} data-testid={props.testId} onScroll={(event) => setMore(moreOf(event.currentTarget))}>
        {items.map((item, index) => (
          <button
            key={item.key}
            ref={(element) => {
              tabs.current[index] = element
            }}
            type="button"
            role="tab"
            id={item.id}
            className="kit-tab"
            aria-selected={item.key === value}
            aria-controls={item.panel}
            tabIndex={keys === 'each' ? undefined : item.key === value ? 0 : -1}
            data-key={item.name}
            onClick={() => onChange(item.key)}
            // 글쇠로 온 초점만 — 마우스로 누르는 사이 줄이 밀리면 뗀 자리가 다른 탭이다.
            onFocus={(event) => {
              if (list.current && event.currentTarget.matches(':focus-visible')) reveal(list.current, event.currentTarget)
            }}
            onKeyDown={(event) => {
              const next = stepTo(event.key, index, items.length, keys)
              const target = next === null ? undefined : items[next]
              if (next === null || !target) return
              event.preventDefault()
              onChange(target.key)
              tabs.current[next]?.focus()
            }}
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
