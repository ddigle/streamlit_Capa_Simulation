// Purpose: 시험 — 「적용 전 (n)」 서랍 카드 머리 칸 수가 서랍 줄이 CHANGES_LIMIT 로 잘려도 그 동작이 고친 칸 수(서버 카드 칸 수)로 서는지(grid-16).
import { describe, expect, it } from 'vitest'
import type { GridCard } from '../model/store.ts'
import { CHANGES_LIMIT, drawerCards, type DrawerEntry } from './GridToolbar.tsx'

const entry = (row: number, col: number, pending = false): DrawerEntry => ({ row, col, before: 1, after: 2, bad: null, pending }) as unknown as DrawerEntry

describe('서랍 카드 머리 칸 수(grid-16)', () => {
  it('30줄 × 24달 붙여넣기 한 번(720칸) — 서랍 줄이 앞 500줄로 잘려도 카드 머리 n 은 720', () => {
    const valueCount = 24
    const cells: [number, number][] = []
    for (let r = 0; r < 30; r += 1) for (let c = 0; c < valueCount; c += 1) cells.push([r, c])
    const cards: GridCard[] = [{ kind: 'paste', cells }]
    const entries = cells.slice(0, CHANGES_LIMIT).map(([row, col]) => entry(row, col))
    const out = drawerCards(entries, cards, valueCount, true)
    expect(out?.map((card) => [card.kind, card.count, card.entries.length])).toEqual([['paste', 720, CHANGES_LIMIT]])
  })

  it('잘린 뒤쪽 카드는 실린 줄이 없어도 머리가 선다 — 칸 수는 서버 카드 몫, 앞 고침도 서버 칸 수 + 카드 밖 줄', () => {
    const valueCount = 10
    const big: [number, number][] = []
    for (let r = 0; r < 60; r += 1) for (let c = 0; c < valueCount; c += 1) big.push([r, c])
    const cards: GridCard[] = [
      { kind: 'paste', cells: big },
      { kind: 'fill', cells: [[70, 0], [70, 1], [70, 2]] },
      { kind: 'earlier', cells: [[80, 0], [80, 1]] },
    ]
    const entries = big.slice(0, CHANGES_LIMIT).map(([row, col]) => entry(row, col))
    const out = drawerCards(entries, cards, valueCount, true)
    expect(out?.map((card) => [card.kind, card.count, card.entries.length])).toEqual([
      ['paste', 600, CHANGES_LIMIT],
      ['fill', 3, 0],
      ['earlier', 2, 0],
    ])
  })

  it('잘리지 않은 서랍은 지금 셈 그대로 — 머리 n 은 실린 줄 수(답을 기다리는 ✕ 되돌림이 곧바로 셈에 듦), 빈 카드는 서지 않음', () => {
    const cards: GridCard[] = [
      { kind: 'paste', cells: [[0, 0], [0, 1], [0, 2]] },
      { kind: 'fill', cells: [[1, 0]] },
    ]
    // (0,2) 칸은 ✕ 로 되돌려 답을 기다리는 중 — 서랍 줄에서 이미 빠짐 · (1,0) 카드도 되돌림 중.
    const out = drawerCards([entry(0, 0), entry(0, 1)], cards, 3)
    expect(out?.map((card) => [card.kind, card.count, card.entries.length])).toEqual([['paste', 2, 2]])
  })
})
