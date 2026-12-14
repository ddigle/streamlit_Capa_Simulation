// Purpose: HOME 「Capa LOB 현황」 판 화면 자리 잇기 — 갈래 짓개(slotsL0a · slotsL1 · slotsL3)가 낸 자리를 같은 키끼리 차례대로 잇고, 짓개가 받는 맥락 꼴을 둔다.
// 짓개는 훅을 부르지 않고 요소만 돌려준다(상태는 그 요소 부품 안). 자리가 없으면 판 DOM 은 자리 없는 판과 같다 — 빈 짓개를 이은 것도 빈 자리다.
import { createElement, Fragment, type ReactNode } from 'react'
import type { HomeStore } from '../../state/home.ts'
import type { BoardFigures } from './HomeBoard.tsx'
import type { BoardLayout, BoardSlots } from './types.ts'

/** 짓개가 받는 맥락 — 응답 덩이 읽기(`home/` 뒤 이름 — `marks` 등) · 판 치수 · 월 이름 · 그림 덩이 · 보는 조건 저장소(바꾸면 HOME 을 다시 받는다). */
export type SlotContext = {
  block: <T>(name: string) => T | undefined
  layout: BoardLayout
  monthLabels: string[]
  figures: BoardFigures
  home: HomeStore
}

/** 자리 값이 있나 — undefined · null · false 는 빈 자리(감싸개를 세우지 않는다). */
export function filled(node: ReactNode): boolean {
  return node !== undefined && node !== null && node !== false
}

/** 같은 키를 이어 붙이는 자리(짓개 차례대로 한 묶음). 범례 · 상세 B/N 접기는 하나만이라 따로 본다. */
const JOINED = ['lobLabel', 'lobMonths', 'planMonths', 'keyLabel', 'keyMonths', 'bnLabel', 'bnMonths', 'canvas', 'head', 'scrollEnd'] as const

/** 짓개 자리들을 잇는다 — 같은 키는 차례대로 한 Fragment 로, 빈 자리는 키를 두지 않는다. 손잡이 줄 끝 폭(scrollEndWidth)은 더한다. 범례(legend) ·
 *  올림 귀(keyHover · bnHover) · 상세 B/N 접기(bnFold)를 둘이 내면 멈춘다. */
export function mergeSlots(...parts: Partial<BoardSlots>[]): BoardSlots {
  const merged: BoardSlots = {}
  for (const key of JOINED) {
    const nodes = parts.map((part) => part[key]).filter(filled)
    if (nodes.length === 1) merged[key] = nodes[0]
    else if (nodes.length > 1) merged[key] = createElement(Fragment, null, ...nodes)
  }
  const reserve = parts.reduce((sum, part) => sum + (part.scrollEndWidth ?? 0), 0)
  if (reserve > 0) merged.scrollEndWidth = reserve
  const legends = parts.map((part) => part.legend).filter(filled)
  if (legends.length > 1) throw new Error('HOME 판 범례 자리는 하나만 둔다 — 짓개 둘이 legend 를 냈다')
  if (legends.length === 1) merged.legend = legends[0]
  for (const key of ['keyHover', 'bnHover'] as const) {
    const hovers = parts.flatMap((part) => (part[key] ? [part[key]] : []))
    if (hovers.length > 1) throw new Error(`HOME 판 그림 올림 귀는 하나만 둔다 — 짓개 둘이 ${key} 를 냈다`)
    const [hover] = hovers
    if (hover) merged[key] = hover
  }
  const folds = parts.flatMap((part) => (part.bnFold ? [part.bnFold] : []))
  if (folds.length > 1) throw new Error('HOME 판 상세 B/N 접기 자리는 하나만 둔다 — 짓개 둘이 bnFold 를 냈다')
  const [fold] = folds
  if (fold) merged.bnFold = fold
  return merged
}
