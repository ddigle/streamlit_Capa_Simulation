// Purpose: HOME 제품 비중 범례 눌러 한 제품 따라 보기 — 범례 칸마다 보이지 않는 단추(서버 home/share.legend 자리)를 얹고, 누르면 모든 달 도넛에서 그 제품 조각만 색을 남긴 월 그림 덩이로 다시 그린다.
// 다시 누르거나 Esc 로 풀면 받은 덩이 객체 그대로로 돌아간다. HOME 을 떠나거나 화면이 숨으면(<Activity hidden>) 풀린다. % 글은 그 제품 조각에 원래 글이
// 있을 때만(20% 문턱 그대로 — UI-DAT-04) 남기고 값은 그대로다. 흐린 색은 서버 덩이(muted — 토큰)에서 읽는다(화면 색 글자 0).
// 단추는 Top 5 키보드 단추와 같은 꼴(Tab · Enter · Space · aria-pressed)이고 공용 풍선에 온전한 이름을 띄운다(줄인 범례 이름의 풍선 몫).
import { useEffect } from 'react'
import { createStore, useStore } from 'zustand'
import type { FigurePayload } from '../../charts/index.ts'
import { TipBubble, useTip } from '../../ui/Tip.tsx'
import type { MarkBox } from './types.ts'

/** 서버 새 덩이 home/share.legend 꼴(api/home_touch.share_legend) — 범례 항목(온전한 제품 이름 · 칸 번호 — 「기타」 는 null · 라벨 그림
 *  기준 칸 상자)과 흐린 색. */
export type ShareLegend = { items: { product: string; slot: number | null; box: MarkBox }[]; muted: string }

/** 따라 보는 제품(이 탭 — 화면 숨김 · 떠남에 풀림). 짓개(slotsL1)의 단추와 그림 덩이를 짓는 HOME 화면이 함께 읽는다. */
export const shareFocusStore = createStore<{ product: string | null; toggle: (product: string) => void; clear: () => void }>()((set, get) => ({
  product: null,
  toggle: (product) => set({ product: get().product === product ? null : product }),
  clear: () => {
    if (get().product !== null) set({ product: null })
  },
}))

const focused = new WeakMap<FigurePayload, Map<string, FigurePayload>>()

/** 월 그림 덩이에서 모든 도넛(pie)의 조각 색만 그 제품 말고 `muted` 로, % 글은 그 제품 조각 것만 남긴 새 덩이. 같은 덩이 · 제품 · 색이면 같은
 *  객체를 돌려준다(그림 그릇이 같은 객체는 다시 그리지 않는다). 제품이 없거나 도넛에 그 제품이 없으면 받은 덩이 그대로다. */
export function focusShare(figure: FigurePayload | undefined, product: string | null, muted: string | undefined): FigurePayload | undefined {
  if (!figure || product === null || !muted) return figure
  const key = `${product}\u0000${muted}`
  let byKey = focused.get(figure)
  const held = byKey?.get(key)
  if (held) return held
  let found = false
  const data = figure.data.map((trace) => {
    if (trace.type !== 'pie') return trace
    const labels = Array.isArray(trace.labels) ? (trace.labels as unknown[]) : []
    const marker = (trace.marker ?? {}) as { colors?: unknown[] }
    const mine = labels.map((label) => label === product)
    if (mine.some(Boolean)) found = true
    const colors = (marker.colors ?? []).map((color, index) => (mine[index] ? color : muted))
    const text = Array.isArray(trace.text) ? (trace.text as unknown[]).map((value, index) => (mine[index] ? value : '')) : trace.text
    return { ...trace, marker: { ...marker, colors }, text }
  })
  const out = found ? { ...figure, data } : figure
  byKey ??= new Map()
  byKey.set(key, out)
  focused.set(figure, byKey)
  return out
}

/** HOME 화면 몫 — 받은 월 그림 덩이를 따라 보는 제품으로 바꾼 덩이(풀면 받은 덩이 그대로). */
export function useShareFocused(figure: FigurePayload | undefined, legend: ShareLegend | undefined): FigurePayload | undefined {
  const product = useStore(shareFocusStore, (state) => state.product)
  return focusShare(figure, legend?.items.some((item) => item.product === product) ? product : null, legend?.muted)
}

function ShareKey(props: { item: ShareLegend['items'][number]; pressed: boolean; index: number }) {
  const tip = useTip('center')
  const { box, product } = props.item
  return (
    <>
      <button
        type="button"
        className="capa-home-share-key"
        data-index={props.index}
        aria-label={product}
        aria-pressed={props.pressed}
        aria-describedby={tip.open ? tip.id : undefined}
        style={{ left: box.x, top: box.y, width: box.w, height: box.h }}
        {...tip.handlers}
        onClick={() => shareFocusStore.getState().toggle(product)}
      />
      <TipBubble tip={tip} text={product} />
    </>
  )
}

/** 범례 위 단추 판 — 라벨 그림 감싸개(capa-home-fig) 안에 그림 크기로 선다(누름은 단추만 받는다). */
export function ShareFocus(props: { legend: ShareLegend }) {
  const product = useStore(shareFocusStore, (state) => state.product)
  // 화면이 숨거나(<Activity hidden> — effect 정리) 걷히면 푼다.
  useEffect(() => () => shareFocusStore.getState().clear(), [])
  useEffect(() => {
    if (product === null) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') shareFocusStore.getState().clear()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [product])
  return (
    <div className="capa-home-share-focus" data-key="home_share_focus">
      {props.legend.items.map((item, index) => (
        <ShareKey key={`${item.product}-${index}`} item={item} index={index} pressed={item.product === product} />
      ))}
    </div>
  )
}
