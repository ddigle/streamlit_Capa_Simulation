// Purpose: 일하는 면(편집 표 상자 · 판) 높이를 창 바닥까지 맞추는 공용 셈 — 상자 위끝(화면 칸이 맨 위일 때)부터 창 바닥 위 24px 까지에서 상자 열 아래에 이어지는 글(상태 줄 · 저장 줄 · 카드 아래 여백 — 옆 칸 길이는 넣지 않음)을 빼고, 최소 360px(UI-LAY-14 가칭 · 보드 답 D3-FIT 줄 2).
// 맞춘 상자가 보이는 동안 그 화면 칸(.capa-screen)에 data-fit 을 달아 칸 아래 여백(40px)을 걷는다 — 상자 · 그 아래 글이 창 바닥 위 24px 에서 끝나 페이지가 따로 구르지 않는다(스크롤 주인 하나).
// 숨은 탭 · 숨은 화면(크기 0)은 재지 않고 표지에서도 빠진다. 전체 화면 · 팝업 안 상자는 켜지 않는다(부르는 쪽 몫).
import { useLayoutEffect, useState, type RefObject } from 'react'

/** 창 바닥과 맞춘 면(그 아래 글 포함) 사이 틈 — 지금 기준 정보 격자 egLayout 과 같은 값. */
export const FIT_BOTTOM_GAP = 24
/** 맞춘 높이의 바닥 — 좁은 창에서도 이 밑으로는 줄이지 않는다(페이지가 구른다). */
export const FIT_MIN_HEIGHT = 360
/** 화면 칸(.capa-screen) 명목 아래 여백(styles/shell.css) — data-fit 이 선 동안 걷히는 값. 표지와 상관없이 늘 같은 아래 끝에 서는
 *  칸(Admin 왼쪽 목록)이 걷힌 여백 대신 이 값을 뺀다. */
export const SCREEN_BOTTOM_PAD = 40

const visible = new Map<HTMLElement, Set<HTMLElement>>()

function mark(screen: HTMLElement, node: HTMLElement, on: boolean): void {
  const held = visible.get(screen) ?? new Set<HTMLElement>()
  if (on) held.add(node)
  else held.delete(node)
  if (held.size) {
    visible.set(screen, held)
    screen.dataset['fit'] = ''
  } else {
    visible.delete(screen)
    delete screen.dataset['fit']
  }
}

/** 아이를 위에서 아래로 쌓는 그릇인가(블록 · 세로 flex · 한 칸 grid) — 옆으로 놓는 그릇(가로 flex · 여러 칸 grid)의 이웃은 상자 아래 글이 아니다. */
function stacks(style: CSSStyleDeclaration): boolean {
  if (style.display === 'flex' || style.display === 'inline-flex') return style.flexDirection.startsWith('column')
  if (style.display === 'grid' || style.display === 'inline-grid') return style.gridTemplateColumns.trim().split(/\s+/).length <= 1
  return style.display === 'block' || style.display === 'flow-root' || style.display === 'list-item'
}

/**
 * 상자 아래에 이어지는 글의 높이(px) — 상자에서 화면 칸까지 조상마다, 위아래로 쌓는 그릇이면 상자 쪽 아이 뒤에 오는 흐름 이웃의 몫과 그릇
 * 아래 안 여백 · 테를 더한다. 옆 칸(오른쪽 칸 · 산출 근거 같은 이웃 열)이 더 길어도 상자 열의 아래 글만 센다 — 옆 칸 길이로 상자가 줄지 않는다.
 */
function belowOf(node: HTMLElement, screen: HTMLElement): number {
  let below = 0
  let child: HTMLElement = node
  while (child.parentElement && child.parentElement !== screen) {
    const parent = child.parentElement
    const style = getComputedStyle(parent)
    if (stacks(style)) {
      const from = child.getBoundingClientRect().bottom
      let last = from
      for (let next = child.nextElementSibling; next; next = next.nextElementSibling) {
        if (!(next instanceof HTMLElement)) continue
        const place = getComputedStyle(next).position
        if (place === 'absolute' || place === 'fixed') continue
        const rect = next.getBoundingClientRect()
        if (rect.height > 0) last = Math.max(last, rect.bottom)
      }
      below += last - from
    }
    below += (Number.parseFloat(style.paddingBottom) || 0) + (Number.parseFloat(style.borderBottomWidth) || 0)
    child = parent
  }
  return Math.max(below, 0)
}

/**
 * 맞춘 높이(px) — 상자 위끝 · 화면 칸 아래끝 · 상자 아래 흐름 글에서 셈한다. 화면 칸 밖(팝업 · 개발 쪽)이면 창 높이로 센다.
 * `node` 는 높이를 받을 상자(스크롤 그릇)다 — 그 아래에 이어지는 글은 지금 높이 그대로 재어 뺀다.
 */
export function fitHeightOf(node: HTMLElement, gap = FIT_BOTTOM_GAP, min = FIT_MIN_HEIGHT): number {
  const screen = node.closest<HTMLElement>('.capa-screen')
  const box = node.getBoundingClientRect()
  if (!screen) return Math.max(Math.round(window.innerHeight - box.top - gap), min)
  const frame = screen.getBoundingClientRect()
  const top = box.top + screen.scrollTop
  const below = belowOf(node, screen)
  const floor = frame.top + screen.clientHeight
  return Math.max(Math.round(floor - top - below - gap), min)
}

/**
 * 상자 높이를 창 바닥까지 맞춘다 — 켜면 재기 전에는 `initial`(없으면 null — 부르는 쪽 기본 높이)을 돌려주고, 창 크기 · 화면 칸 글이
 * 바뀌면(위 글이 늘고 줄거나 숨은 탭이 다시 보임) 다시 잰다. 끄면 null.
 */
export function useFitHeight(target: RefObject<HTMLElement | null>, on: boolean, initial: number | null = null): number | null {
  const [height, setHeight] = useState<number | null>(initial)
  useLayoutEffect(() => {
    const node = target.current
    if (!on || !node || typeof window === 'undefined') return
    const screen = node.closest<HTMLElement>('.capa-screen')
    // 처음 한 번은 숨어 있어도 잰다(지금 egLayout 처럼 첫 그림에 값을 건다) — 숨은 동안 잰 값은 다시 보일 때(크기 바뀜) 고쳐진다.
    const fit = (first = false) => {
      const shown = node.clientWidth > 0
      if (screen) mark(screen, node, shown)
      if (!shown && !first) return
      const next = fitHeightOf(node)
      setHeight((held) => (held === next ? held : next))
    }
    const refit = () => fit()
    fit(true)
    window.addEventListener('resize', refit)
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(refit)
    if (observer) {
      observer.observe(node)
      if (screen) {
        observer.observe(screen)
        for (const child of Array.from(screen.children)) observer.observe(child)
      }
    }
    return () => {
      window.removeEventListener('resize', refit)
      observer?.disconnect()
      if (screen) mark(screen, node, false)
    }
  }, [target, on])
  return on ? height : null
}
