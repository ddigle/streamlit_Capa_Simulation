// Purpose: 시나리오 목록 표 규칙 — 줄 옮기기(파이썬 services/scenario_list_edits.move_before 쌍둥이).
// 지금 list.js `<list-move>` 와 쌍둥이(공용 사례 파일로 맞댄다).

export function moveBefore(order: readonly string[], id: string, before: string | null | undefined): string[] {
  if (!order.includes(id)) return order.slice()
  const rest = order.filter((item) => item !== id)
  if (before === null || before === undefined || !rest.includes(before)) return rest.concat([id])
  const at = rest.indexOf(before)
  return rest.slice(0, at).concat([id], rest.slice(at))
}

export function applyMoves(order: readonly string[], moves: readonly { id: string; before: string | null }[]): string[] {
  return moves.reduce<string[]>((ids, op) => moveBefore(ids, op.id, op.before), order.slice())
}

/** 자리 번호(1부터)로 끼워 넣을 때의 before. 끝 밖 번호는 끝(null). */
export function beforeForPlace(order: readonly string[], id: string, place: number): string | null {
  const rest = order.filter((item) => item !== id)
  const at = Math.min(Math.max(Math.trunc(place) - 1, 0), rest.length)
  return at < rest.length ? (rest[at] as string) : null
}

/** 위로 · 아래로(step ±1) · 맨 위로(step null)의 before. 끝에 닿아 움직일 수 없으면 undefined(null = 끝으로와 다르다). */
export function beforeForStep(order: readonly string[], id: string, step: number | null): string | null | undefined {
  const index = order.indexOf(id)
  if (index < 0) return undefined
  if (step === null) return index === 0 ? undefined : order[0]
  const target = index + step
  if (target < 0 || target >= order.length) return undefined
  return beforeForPlace(order, id, target + 1)
}

/** 줄 높이가 고정이라 놓을 자리(줄 사이 0..n)는 산수 하나다. */
export function slotFromY(y: unknown, top: unknown, rowHeight: number, count: number): number {
  return Math.max(0, Math.min(count, Math.round((Number(y) - Number(top)) / rowHeight)))
}

export function beforeForSlot(order: readonly string[], id: string, slot: number): string | null {
  let at = slot
  while (at < order.length && order[at] === id) at += 1
  return at < order.length ? (order[at] as string) : null
}

export function parsePlace(text: unknown): number | null {
  const value = String(text == null ? '' : text).trim()
  return /^\d+$/.test(value) ? Number(value) : null
}
