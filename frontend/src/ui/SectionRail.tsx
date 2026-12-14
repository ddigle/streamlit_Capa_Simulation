// Purpose: 공용 구획 차례 레일 — 긴 화면 본문 오른쪽에 구획마다 한 줄(이름 · 점 · 값)을 두고 지금 보는 구획을 짚으며, 누르면 그 구획 머리로 데려간다. 처음엔 접힌 채(28px) 서고 펴거나 접은 뜻은 이 브라우저에 기억한다(D3-Q4 가 · MA-RAIL 나 · UI-NAV-05 가칭 · UI-LAY-09 · UI-PRF-04).
// 본문을 굴리는 그릇은 화면 탭 칸(.capa-screen)이다 — 레일은 그 그릇 위에 붙어(sticky) 안에서만 구르고, 구획 자리는 그 그릇 기준으로 잰다.
// 줄 글 · 값은 부르는 화면이 서버 덩이 그대로 넘긴다(결정 4). 도착은 굴림 하나뿐 — 깜빡임 · 테 빛은 두지 않는다(UI-NAV-02: 같은 화면 안
// 이동은 시선 끌기 자리가 아니다), 움직임 줄이기면 곧바로 옮긴다. 좁은 창 · 인쇄에서는 레일이 서지 않는다(sectionRail.css).
// 구획 머리가 판을 내리면 그릇 위에 붙는(sticky) 꼴이면 붙은 자리를 재지 않도록 같은 높이에 선 붙지 않는 짝(anchor)을 재고, 도착 자리 ·
// 짚음 문턱은 그 머리가 붙는 선만큼 함께 내린다 — 머리가 붙지 않으면 기본 틈 그대로다.
import { useCallback, useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import './sectionRail.css'

export type RailItem = {
  key: string
  label: string
  /** 그 구획 머리를 찾는 고르개(레일 틀 안) — 화면이 data-key · data-process 로 준다. */
  target: string
  /** 머리가 붙는(sticky) 꼴일 때 같은 높이에 선 붙지 않는 짝의 고르개 — 레일은 이 자리를 잰다(없으면 머리를 잰다). */
  anchor?: string | undefined
  /** 표지 점 — 부족 · 충족(서버 판정 이름). */
  dot?: 'shortage' | 'secure' | null | undefined
  /** 줄 끝 값 하나(서버 글 — 「−27일」 · 「충족」). */
  value?: string | null | undefined
  /** 공정이 아닌 구획 머리(계획 · LOB 요약 등) — 옅은 글. */
  section?: boolean | undefined
}

/** 구획 머리가 본문 그릇 위끝에서 이만큼 안으로 들어오면 그 구획을 지금 구획으로 본다(px — 머리가 붙는 꼴이면 붙는 선만큼 더 아래). */
const SPY_LINE = 48
/** 구획 머리로 데려갈 때 그릇 위끝과 머리 사이 틈(px) — 머리가 붙는 꼴이면 그 붙는 선이 대신한다(landing). */
const LAND_GAP = 8

/** 구획 머리를 데려다 놓을 자리(그릇 위끝에서 px) — 머리가 붙는(sticky) 꼴이면 붙는 선(그릇 위 안 여백 + 머리 top — 붙은 머리는 그릇
 *  안 여백 안쪽에서 잰다)에 꼭 맞춰 놓아 붙는 머리 · 앞 구획 띠가 그 머리를 덮지 않게 하고, 아니면 기본 틈. */
export function landing(box: Element, head: Element | null): number {
  if (!head) return LAND_GAP
  const style = getComputedStyle(head)
  if (style.position !== 'sticky') return LAND_GAP
  const top = parseFloat(style.top)
  if (!Number.isFinite(top)) return LAND_GAP
  const inner = parseFloat(getComputedStyle(box).paddingTop)
  return Math.max(0, (Number.isFinite(inner) ? inner : 0) + top)
}

const storeOf = (name: string) => `capa-rail-${name}-v1`

/** 접힘 기억 — 적어 둔 값이 없으면(처음 · 막힌 저장소 · 깨진 값) 접힌 채 연다(보드 답 MA-RAIL 나 — 처음엔 28px 접힘으로 달 칸이 지금과
 *  거의 같고, 펴면 그 뜻을 기억한다). */
export function readRailFolded(name: string): boolean {
  try {
    const raw = window.localStorage.getItem(storeOf(name))
    return raw ? (JSON.parse(raw) as { folded?: unknown }).folded !== false : true
  } catch {
    return true
  }
}

function writeRailFolded(name: string, folded: boolean): void {
  try {
    window.localStorage.setItem(storeOf(name), JSON.stringify({ folded }))
  } catch {
    // 막힌 저장소 — 이 문서 동안만 남는다.
  }
}

/** 지금 구획 — 그릇 위끝 기준 머리 자리(`null` 은 없는 구획) 가운데 문턱 안으로 들어온 마지막 것, 아무것도 들지 않았으면 첫 구획.
 *  그릇을 끝까지 굴렸으면(`atEnd`) 머리가 문턱에 닿지 못하는 끝 구획(짧은 마지막 카드)도 있으니 마지막 구획이다. */
export function currentIndex(tops: readonly (number | null)[], threshold: number, atEnd = false): number {
  let found = -1
  let first = -1
  let last = -1
  tops.forEach((top, index) => {
    if (top === null) return
    if (first < 0) first = index
    last = index
    if (top <= threshold) found = index
  })
  if (atEnd && last >= 0) return last
  return found >= 0 ? found : first
}

/** 그릇이 구를 만큼 길고 끝까지 굴렸나. */
function scrolledToEnd(box: HTMLElement): boolean {
  return box.scrollHeight > box.clientHeight && box.scrollTop + box.clientHeight >= box.scrollHeight - 2
}

/** 데려가는 굴림이 멎었다고 보는 틈(ms) — 그 뒤의 굴림은 사람이 굴린 것으로 보고 다시 잰다. */
const SETTLE_MS = 300

function calm(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

export function RailFrame(props: {
  /** 접힘 기억 칸 이름(화면마다 하나). */
  name: string
  /** 레일 머리 글(「공정 12」 · 「구획 2」). */
  title: string
  /** 레일 접근성 이름. */
  label: string
  items: readonly RailItem[]
  children: ReactNode
}) {
  const frame = useRef<HTMLDivElement>(null)
  const [folded, setFolded] = useState(() => readRailFolded(props.name))
  const [current, setCurrent] = useState(0)
  const [height, setHeight] = useState<number | null>(null)
  // 누른 줄 — 데려가는 굴림이 멎을 때까지(그리고 사람이 다시 굴리기 전까지) 그 줄을 짚는다. 끝에 막혀 머리가 문턱에 닿지 못하는 카드도
  // 누른 줄이 짚인 채 남는다.
  const held = useRef<{ index: number; settled: boolean; timer: number | null } | null>(null)
  const { items } = props

  const owner = useCallback(() => frame.current?.closest<HTMLElement>('.capa-screen') ?? null, [])
  // 구획마다 잴 자리 · 데려다 놓을 자리 — 붙는 머리는 그 짝(anchor)을 재고 붙는 선에 놓는다.
  const place = useCallback(
    (item: RailItem) => {
      const box = owner()
      const root = frame.current
      if (!box || !root) return null
      const head = root.querySelector(item.target)
      const mark = item.anchor ? root.querySelector(item.anchor) : head
      if (!mark) return null
      return { box, top: mark.getBoundingClientRect().top - box.getBoundingClientRect().top, land: landing(box, head) }
    },
    [owner],
  )
  // 짚음 — 머리 자리를 그 구획 도착 자리 기준으로 고쳐(붙는 머리면 붙는 선만큼 뺌) 한 문턱으로 잰다.
  const tops = useCallback(() => items.map((item) => {
    const at = place(item)
    return at ? at.top - (at.land - LAND_GAP) : null
  }), [items, place])

  // 지금 구획 — 본문 그릇을 굴릴 때마다(그리고 처음 · 줄이 바뀔 때) 다시 잰다.
  useEffect(() => {
    const box = owner()
    if (!box || !items.length) return undefined
    const spy = () => {
      const hold = held.current
      if (hold && !hold.settled) {
        if (hold.timer !== null) window.clearTimeout(hold.timer)
        hold.timer = window.setTimeout(() => {
          hold.settled = true
          hold.timer = null
        }, SETTLE_MS)
        return
      }
      held.current = null
      setCurrent(Math.max(0, currentIndex(tops(), SPY_LINE, scrolledToEnd(box))))
    }
    spy()
    box.addEventListener('scroll', spy, { passive: true })
    return () => box.removeEventListener('scroll', spy)
  }, [items, owner, tops])

  // 레일 높이 — 본문 그릇의 보이는 높이(위 · 아래 안 여백 뺌)만큼, 붙은 채 아래끝이 창 안에 든다.
  useEffect(() => {
    const box = owner()
    if (!box || typeof ResizeObserver === 'undefined') return undefined
    const measure = () => {
      const style = getComputedStyle(box)
      const inner = box.clientHeight - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom)
      setHeight(inner > 0 ? Math.round(inner) : null)
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(box)
    return () => observer.disconnect()
  }, [owner])

  const go = (index: number) => {
    const item = items[index]
    const at = item ? place(item) : null
    if (!at) return
    const { box } = at
    const top = box.scrollTop + at.top - at.land
    const previous = held.current
    if (previous?.timer != null) window.clearTimeout(previous.timer)
    const hold = { index, settled: false, timer: null as number | null }
    // 굴림 알림이 하나도 오지 않으면(이미 그 자리) 곧 멎은 것으로 본다.
    hold.timer = window.setTimeout(() => {
      hold.settled = true
      hold.timer = null
    }, SETTLE_MS)
    held.current = hold
    setCurrent(index)
    box.scrollTo({ top: Math.max(0, top), behavior: calm() ? 'auto' : 'smooth' })
  }

  const fold = (next: boolean) => {
    setFolded(next)
    writeRailFolded(props.name, next)
  }

  const style = height !== null ? ({ '--capa-rail-h': `${height}px` } as CSSProperties) : undefined
  return (
    <div className="capa-rail-frame" ref={frame} data-rail-folded={(items.length > 0 && folded) || undefined}>
      <div className="capa-rail-main">{props.children}</div>
      {items.length ? (
        <nav className="capa-rail" aria-label={props.label} data-key={`${props.name}_rail`} style={style}>
          <div className="capa-rail-head">
            {!folded ? <span className="capa-rail-title">{props.title}</span> : null}
            <button
              type="button"
              className="capa-rail-fold"
              aria-label={folded ? '차례 펼치기' : '차례 접기'}
              title={folded ? '차례 펼치기' : '차례 접기'}
              aria-expanded={!folded}
              onClick={() => fold(!folded)}
            >
              {folded ? '‹' : '›'}
            </button>
          </div>
          {!folded ? (
            <ol className="capa-rail-list">
              {items.map((item, index) => (
                <li key={item.key}>
                  <button
                    type="button"
                    className="capa-rail-item"
                    data-section={item.section || undefined}
                    aria-current={index === current ? 'true' : undefined}
                    onClick={() => go(index)}
                  >
                    {item.section ? null : <span className="capa-rail-dot" data-status={item.dot ?? undefined} aria-hidden="true" />}
                    <span className="capa-rail-name">{item.label}</span>
                    {item.value ? <span className="capa-rail-value">{item.value}</span> : null}
                  </button>
                </li>
              ))}
            </ol>
          ) : null}
        </nav>
      ) : null}
    </div>
  )
}
