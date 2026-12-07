// Purpose: 설비 마스터 정렬 붙듦(grid-25 master-row-hold (가)) — 머리를 누른 때 지은 줄 차례를 칸을 고쳐도 지키고, 붙든 차례에 없는 줄만 그 정렬 자리에 끼운다.

/**
 * 붙든 차례(`held` — 머리를 누른 때 · 불러오기 · 저장 때 지은 줄 id 차례)와 지금 줄로 다시 셈한 정렬 차례(`fresh`)를 합친다.
 * - 붙든 줄끼리는 붙든 차례 그대로(칸을 고쳐 정렬 값이 바뀌어도 그 자리에 남음).
 * - 붙든 차례에 없는 줄(새 호기 · 붙여 넣은 새 줄 · 이름을 바꿔 id 가 바뀐 줄)은 `fresh` 에서 바로 앞에 선 줄 뒤에 끼운다(앞에 줄이
 *   없으면 맨 앞) — 지금 정렬로 셈한 자리.
 * - `fresh` 에 없는 붙든 id(표에서 빠진 줄)는 걷는다. 지운 줄(표지만 바뀜)은 `fresh` 에 남아 그 자리 그대로다.
 */
export function holdOrder(held: readonly string[], fresh: readonly string[]): string[] {
  const live = new Set(fresh)
  const kept = held.filter((id) => live.has(id))
  const heldSet = new Set(kept)
  // 붙든 줄마다 그 뒤에 끼울 새 줄들(fresh 차례 그대로) — 앞에 붙든 줄이 없으면 맨 앞 묶음.
  const front: string[] = []
  const after = new Map<string, string[]>()
  let anchor: string | null = null
  for (const id of fresh) {
    if (heldSet.has(id)) {
      anchor = id
      continue
    }
    if (anchor === null) front.push(id)
    else {
      const list = after.get(anchor)
      if (list) list.push(id)
      else after.set(anchor, [id])
    }
  }
  const out = [...front]
  for (const id of kept) {
    out.push(id)
    const list = after.get(id)
    if (list) out.push(...list)
  }
  return out
}
