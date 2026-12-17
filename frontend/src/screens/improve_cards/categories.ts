// Purpose: 분류 목록 창 초안(순수) — 받은 분류 판을 줄 초안으로 펴고, 줄 더하기 · 차례 옮기기 · 칸 고치기 · 바뀜 판정과 저장 본문(R13 — 차례 그대로 · 새 줄 id null)을 짓는다.
import type { ImproveCategory } from '../../improve/types.ts'

/** 분류 판 상한 — 서버 improve_store CATEGORY_ITEMS · CATEGORY_NAME_MAX · CATEGORY_LETTER_MAX 와 같다. */
export const CATEGORY_ITEMS = 40
export const NAME_MAX = 20
export const LETTER_MAX = 1

/** 초안 한 줄 — key 는 화면 안 열쇠(있는 분류는 id, 새 줄은 「new-n」), color 는 서버 색 열쇠(새 줄은 저장 뒤 서버가 준다). */
export type DraftRow = { key: string; id: number | null; name: string; letter: string; retired: boolean; color: string | null }
export type CategoryItemBody = { id: number | null; name: string; letter: string; retired: boolean }

/** 받은 분류 → 초안(서버 차례 order 대로). */
export function draftOf(items: readonly ImproveCategory[]): DraftRow[] {
  return [...items]
    .sort((a, b) => a.order - b.order || a.id - b.id)
    .map((item) => ({ key: `id-${item.id}`, id: item.id, name: item.name, letter: item.letter, retired: item.retired, color: item.color }))
}

/** 끝에 빈 새 줄 하나 — 상한이면 그대로. */
export function addRow(draft: readonly DraftRow[]): readonly DraftRow[] {
  if (draft.length >= CATEGORY_ITEMS) return draft
  const used = new Set(draft.map((row) => row.key))
  let n = draft.length + 1
  while (used.has(`new-${n}`)) n += 1
  return [...draft, { key: `new-${n}`, id: null, name: '', letter: '', retired: false, color: null }]
}

/** 줄 하나를 위(-1) · 아래(+1)로 — 끝에 닿으면 그대로. */
export function moveRow(draft: readonly DraftRow[], index: number, step: -1 | 1): readonly DraftRow[] {
  const target = index + step
  if (index < 0 || index >= draft.length || target < 0 || target >= draft.length) return draft
  const next = [...draft]
  const [row] = next.splice(index, 1)
  if (row) next.splice(target, 0, row)
  return next
}

/** 줄 하나의 칸을 고친다 — 이름 · 글자는 상한까지 자른다. */
export function editRow(draft: readonly DraftRow[], index: number, patch: Partial<Pick<DraftRow, 'name' | 'letter' | 'retired'>>): readonly DraftRow[] {
  const row = draft[index]
  if (!row) return draft
  const next = [...draft]
  next[index] = {
    ...row,
    ...patch,
    name: [...(patch.name ?? row.name)].slice(0, NAME_MAX).join(''),
    letter: [...(patch.letter ?? row.letter)].slice(0, LETTER_MAX).join(''),
  }
  return next
}

/** 저장 본문 — 초안 차례가 곧 분류 차례다. */
export function itemsOf(draft: readonly DraftRow[]): CategoryItemBody[] {
  return draft.map((row) => ({ id: row.id, name: row.name, letter: row.letter, retired: row.retired }))
}

/** 받은 판과 견주어 바뀐 것이 있나(줄 수 · 차례 · 칸). */
export function changed(draft: readonly DraftRow[], items: readonly ImproveCategory[]): boolean {
  return JSON.stringify(itemsOf(draft)) !== JSON.stringify(itemsOf(draftOf(items)))
}
