// Purpose: 편집 표 바닥 — 지금 glide(st.data_editor · st.dataframe) 칸 폭 셈 한 벌: 자동 폭(머리 글 + 편집 표지 자리 · 표본 줄 글, 튀는 값 뺌)과 남는 폭 고루 나눔(width="stretch").
// 로컬 편집 표(EditGrid local)와 표 꼴 작은 편집표(기존 보유대수 · 비가동 일정)가 함께 쓴다. 글 폭은 지금 glide 처럼 본문 글꼴(--st-font) 400 sm(12.25px)로
// 잰다(캔버스를 못 쓰는 흉내 환경은 글자 수로 어림).
import { useEffect, useLayoutEffect, useRef, useState, type RefObject } from 'react'

// glide 자동 칸 폭 — 칸 안 여백 0.5rem 둘(14) · 머리 편집 표지 자리 28 · 최소 3.125rem · 최대 31.25rem(뿌리 14px).
export const GLIDE_PAD = 14
export const GLIDE_ICON = 28
export const GLIDE_MIN = 44
export const GLIDE_MAX = 438

let measureText: ((text: string) => number) | null | undefined

/** 표 글 폭 — 지금 glide 표 글꼴(400 sm). */
export function glideTextWidth(text: string): number {
  if (measureText === undefined) {
    measureText = null
    try {
      const context = typeof document !== 'undefined' ? document.createElement('canvas').getContext('2d') : null
      if (context) {
        const root = getComputedStyle(document.documentElement)
        // glide 표 글꼴 = Streamlit 본문 글꼴(--st-font — Source Sans, 한글은 대체 글꼴).
        const family = root.getPropertyValue('--st-font').trim() || 'sans-serif'
        const size = root.getPropertyValue('--st-font-sizes-sm').trim() || '12.25px'
        context.font = `400 ${size} ${family}`
        measureText = (value) => context.measureText(value).width
      }
    } catch {
      measureText = null
    }
  }
  return measureText ? measureText(text) : text.length * 7
}

/** 웹글꼴이 다 실렸나 — 처음 그림은 대체 글꼴로 재므로 글꼴이 실린 뒤 한 번 더 재게(읽기 표 DataTable 과 같은 몫). */
export function useFontsReady(): number {
  // 웹글꼴이 실릴 때마다 오르는 세대 — 칸 폭은 이 값이 바뀌면 다시 잰다. 한글 글꼴은 글자 범위(unicode-range)마다 처음 그릴 때 실려
  // 첫 그림 때 document.fonts.status 가 이미 loaded 여도 뒤에 실린다(loadingdone 사건을 듣는다 — 앞 판은 첫 판정 하나만 봐 첫 폭이 대체
  // 글꼴 폭에 머물렀다: 비가동 일정 표 742 ↔ 그릇 700).
  const [generation, setGeneration] = useState(0)
  useEffect(() => {
    if (typeof document === 'undefined' || !document.fonts) return
    let alive = true
    const bump = () => {
      if (alive) setGeneration((held) => held + 1)
    }
    const fonts = document.fonts as FontFaceSet & { addEventListener?: (name: string, listener: () => void) => void; removeEventListener?: (name: string, listener: () => void) => void }
    fonts.addEventListener?.('loadingdone', bump)
    void fonts.ready.then(bump)
    return () => {
      alive = false
      fonts.removeEventListener?.('loadingdone', bump)
    }
  }, [])
  return generation
}

/** glide 가 재는 줄 — 열 줄 이하면 모두, 넘으면 첫 아홉 + 끝 줄. */
export function glideSample<T>(rows: readonly T[]): T[] {
  return rows.length <= 10 ? [...rows] : [...rows.slice(0, 9), rows[rows.length - 1] as T]
}

/** glide 자동 폭(measureColumn) — 표본 칸 폭(글 + 여백)이 다섯을 넘으면 평균 두 배 이상(튀는 값)을 빼고 머리 폭(글 + 여백 + 편집 표지)과 견준
 *  가장 넓은 것, 최소 · 최대 사이. */
export function glideAutoWidth(label: string, texts: readonly string[], icon: boolean): number {
  const cells = glideSample(texts).map((text) => glideTextWidth(text) + GLIDE_PAD)
  let kept = cells
  if (cells.length > 5) {
    const mean = cells.reduce((sum, width) => sum + width, 0) / cells.length
    kept = cells.filter((width) => width < mean * 2)
  }
  const head = glideTextWidth(label) + GLIDE_PAD + (icon ? GLIDE_ICON : 0)
  const widest = kept.reduce((most, width) => Math.max(most, width), head)
  return Math.max(GLIDE_MIN, Math.min(GLIDE_MAX, Math.ceil(widest)))
}

/** 남는 폭을 칸마다 고루 더한다(glide grow — 칸마다 내림, 끝 칸이 나머지). 폭 0 칸(감춘 칸) · grow 가 거짓인 칸(고정 칸 · pinned)은 더하지
 *  않는다. `shrink` 면 자동 폭 합이 그릇보다 넓을 때 끝 늘림 칸을 그릇에 맞게 줄인다(잰 근거는 비가동 일정 표 하나 — 비고 칸 109 = 그릇 −
 *  앞 칸 합, 최소 3.125rem — 표 꼴 작은 편집표만 켠다. 달 칸이 넘치는 편집 표(Preference · HOME 월별)는 넘친 채 굴린다). */
export function growWidths(widths: readonly number[], room: number, grow?: readonly boolean[], shrink = false): number[] {
  const shown = widths.map((width, c) => (width > 0 && (grow?.[c] ?? true) ? c : -1)).filter((c) => c >= 0)
  const used = widths.reduce((sum, width) => sum + width, 0)
  if (!shown.length || used === room || room <= 0) return widths.slice()
  if (used > room) {
    if (!shrink) return widths.slice()
    const last = shown[shown.length - 1] as number
    const out = widths.slice()
    out[last] = Math.max(GLIDE_MIN, (out[last] ?? 0) - (used - room))
    return out
  }
  const extra = room - used
  let left = extra
  const out = widths.slice()
  shown.forEach((c, k) => {
    const add = k === shown.length - 1 ? left : Math.min(left, Math.floor(extra / shown.length))
    out[c] = (out[c] ?? 0) + add
    left -= add
  })
  return out
}

export interface GlideColumn {
  label: string
  texts: readonly string[]
  /** 머리 편집 표지가 서나(고칠 수 있는 칸). */
  icon: boolean
  /** 고정 폭(glide 밖 칸 — 줄 끝 휴지통 등). 주면 재지도 늘리지도 않는다. */
  fixed?: number
  /** 고정 칸(지금 column_config pinned) — 남는 폭을 받지 않는다. */
  pinned?: boolean
}

/** 표 꼴 작은 편집표 칸 폭 — 그릇(굴림 칸) 안 폭을 재어 glide 자동 폭 + 남는 폭 고루 나눔. 그릇 폭을 모르는 첫 그림은 자동 폭만. */
export function useGlideWidths(box: RefObject<HTMLElement | null>, columns: readonly GlideColumn[]): number[] {
  const [room, setRoom] = useState(0)
  // 그릇은 표가 서는 그림(읽은 뒤)에 처음 생긴다 — 그림마다 그릇이 바뀌었는지 보고 그때 한 번 관찰을 건다.
  const watched = useRef<{ node: HTMLElement; observer: ResizeObserver | null } | null>(null)
  useLayoutEffect(() => {
    const node = box.current
    if (watched.current?.node === node) return
    watched.current?.observer?.disconnect()
    watched.current = null
    if (!node) return
    const measure = () => {
      if (node.clientWidth > 0) setRoom(node.clientWidth)
    }
    measure()
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(measure)
    observer?.observe(node)
    watched.current = { node, observer }
  })
  useLayoutEffect(
    () => () => {
      watched.current?.observer?.disconnect()
      watched.current = null
    },
    [],
  )
  // 웹글꼴이 실린 뒤 다시 잰다(그림마다 재므로 실림 상태만 읽어 다시 그리게 한다).
  useFontsReady()
  const base = columns.map((column) => column.fixed ?? glideAutoWidth(column.label, column.texts, column.icon))
  return growWidths(
    base,
    room,
    columns.map((column) => column.fixed === undefined && !column.pinned),
    true,
  )
}
