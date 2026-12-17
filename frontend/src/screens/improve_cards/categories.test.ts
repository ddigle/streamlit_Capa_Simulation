// Purpose: 시험 — 분류 목록 창 초안: 서버 차례로 펴기, 새 줄(40줄까지) · 위아래 옮기기 · 칸 고치기(이름 20자 · 글자 1자) · 바뀜 판정 · 저장 본문(차례 그대로 · 새 줄 id null).
import { describe, expect, it } from 'vitest'
import type { ImproveCategory } from '../../improve/types.ts'
import { addRow, CATEGORY_ITEMS, changed, draftOf, editRow, itemsOf, moveRow } from './categories.ts'

const ITEMS: ImproveCategory[] = [
  { id: 2, name: '분류 2', letter: '2', order: 1, retired: false, color: 'rose' },
  { id: 1, name: '분류 1', letter: '1', order: 0, retired: false, color: 'blue' },
  { id: 3, name: '분류 3', letter: '3', order: 2, retired: true, color: 'green' },
]

describe('분류 목록 초안', () => {
  it('서버 차례(order)로 펴고, 바뀐 것이 없으면 판정은 거짓', () => {
    const draft = draftOf(ITEMS)
    expect(draft.map((row) => row.id)).toEqual([1, 2, 3])
    expect(draft[2]).toMatchObject({ retired: true, color: 'green' })
    expect(changed(draft, ITEMS)).toBe(false)
  })

  it('새 줄은 끝에 id null 로 서고 40줄에서 멈춘다', () => {
    const draft = addRow(draftOf(ITEMS))
    expect(draft).toHaveLength(4)
    expect(draft[3]).toMatchObject({ id: null, name: '', letter: '', retired: false, color: null })
    expect(changed(draft, ITEMS)).toBe(true)
    let full = draftOf(ITEMS) as readonly ReturnType<typeof draftOf>[number][]
    while (full.length < CATEGORY_ITEMS) full = addRow(full)
    expect(addRow(full)).toBe(full)
    expect(new Set(full.map((row) => row.key)).size).toBe(CATEGORY_ITEMS)
  })

  it('위아래 옮기기 — 끝에 닿으면 그대로, 차례가 바뀌면 바뀜', () => {
    const draft = draftOf(ITEMS)
    expect(moveRow(draft, 0, -1)).toBe(draft)
    expect(moveRow(draft, 2, 1)).toBe(draft)
    const moved = moveRow(draft, 2, -1)
    expect(moved.map((row) => row.id)).toEqual([1, 3, 2])
    expect(changed(moved, ITEMS)).toBe(true)
  })

  it('칸 고치기 — 이름 20자 · 글자 1자까지, 숨김', () => {
    const draft = editRow(draftOf(ITEMS), 0, { name: '가'.repeat(25), letter: 'AB' })
    expect(draft[0]?.name).toBe('가'.repeat(20))
    expect(draft[0]?.letter).toBe('A')
    expect(editRow(draft, 9, { retired: true })).toBe(draft)
    const retired = editRow(draftOf(ITEMS), 1, { retired: true })
    expect(retired[1]?.retired).toBe(true)
  })

  it('저장 본문은 초안 차례 그대로(색 · 열쇠 없이)', () => {
    const draft = addRow(moveRow(draftOf(ITEMS), 1, -1))
    expect(itemsOf(editRow(draft, 3, { name: '분류 4', letter: '4' }))).toEqual([
      { id: 2, name: '분류 2', letter: '2', retired: false },
      { id: 1, name: '분류 1', letter: '1', retired: false },
      { id: 3, name: '분류 3', letter: '3', retired: true },
      { id: null, name: '분류 4', letter: '4', retired: false },
    ])
  })
})
