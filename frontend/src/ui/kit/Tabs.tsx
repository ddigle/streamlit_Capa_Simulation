// Purpose: 공용 탭 줄 부품(규격 K7) — 한 화면 · 한 팝업 안의 갈래를 밑줄 탭으로 바꾼다(그림 + 이름 + 적용 전 점). 몸(tabpanel)과 고른 탭 값은 부르는 쪽이 쥔다.
// 앱 탭 줄(shell/PageTabs)은 틀이고, 짧은 보기 · 종류는 고르기 묶음(Segmented)이다. look 은 옮기는 동안만 쓰는 옛 겉 이름이다(단추 선례 — Button.tsx).
import { useRef, type Ref } from 'react'
import { Icon } from '../Icon.tsx'
import './tabs.css'

export type LegacyTabsLook = 'stl' | 'calc' | 'eq' | 'hs' | 'lc'
/** 글쇠 — roving(규격): 줄에 한 번 닿고 ← → · Home · End 로 옮김. arrows · each 는 옮기는 동안만 — 화살표만 · 탭마다 Tab 으로 닿음. */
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
  look?: LegacyTabsLook | undefined
}

type Skin = {
  list: string
  tab: string
  keys: TabKeys
  /** 적용 전 점 — 요소로 두나(말까지), 표지만 다나(CSS 가 그림). */
  dot?: string
  mark?: boolean
  /** 줄 이름을 말하지 않는 겉(산출 결과). */
  unnamed?: boolean
  /** 탭에 값 글을 다나. */
  values?: boolean
}
const SKINS: Record<LegacyTabsLook, Skin> = {
  stl: { list: 'stl-tabs', tab: 'stl-tab', keys: 'roving' },
  calc: { list: 'calc-tabs', tab: 'calc-tab', keys: 'arrows', unnamed: true },
  eq: { list: 'eq-tabs', tab: 'eq-tab', keys: 'each', dot: 'eq-tab-dot', values: true },
  hs: { list: 'hs-tabs', tab: 'hs-tab', keys: 'each', dot: 'hs-tab-dot' },
  lc: { list: 'capa-st-tabs', tab: 'capa-st-tab', keys: 'each', mark: true },
}
const KIT: Skin = { list: 'kit-tabs', tab: 'kit-tab', keys: 'roving', dot: 'kit-tab-dot' }

/** 옛 겉 이름 목록(그물이 읽는다) — 겉을 걷으면(규격 ④) 준다. */
export const TABS_LOOKS = Object.keys(SKINS) as LegacyTabsLook[]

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

export function Tabs<K extends string = string>(props: TabsProps<K>) {
  const skin = props.look ? SKINS[props.look] : KIT
  const keys = props.keys ?? skin.keys
  const { items, value, onChange, listRef } = props
  const tabs = useRef<(HTMLButtonElement | null)[]>([])
  return (
    <div
      ref={listRef}
      className={skin.list}
      role="tablist"
      aria-label={skin.unnamed ? undefined : props.label}
      data-key={props.name}
      data-testid={props.testId}
      data-stale-slow={props.staleSlow}
      data-sticky={(skin === KIT && props.sticky) || undefined}
    >
      {items.map((item, index) => (
        <button
          key={item.key}
          ref={(element) => {
            tabs.current[index] = element
          }}
          type="button"
          role="tab"
          id={item.id}
          className={skin.tab}
          aria-selected={item.key === value}
          aria-controls={item.panel}
          tabIndex={keys === 'each' ? undefined : item.key === value ? 0 : -1}
          data-key={item.name}
          data-tab={skin.values ? item.key : undefined}
          data-pending={(skin.mark && Boolean(item.pending)) || undefined}
          onClick={() => onChange(item.key)}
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
          {skin.dot && item.pending ? <span className={skin.dot} aria-label={item.pending} /> : null}
        </button>
      ))}
    </div>
  )
}
