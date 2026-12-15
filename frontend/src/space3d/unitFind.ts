// Purpose: 3D 큰 지도 「설비 찾기」 거름 — 이 층 장면 설비를 이름 · 공정 두 칸 각각 fzy 규칙(fuzzy.ts hasMatch · score 그대로)으로 걸러 맞음 점수 차례로 낸다.
// 빈 글이면 이름 자연 차례(FAB 「설비 찾기」 후보 차례와 같음)로 모두, 점수가 같아도 자연 차례다. 돌려주는 것은 장면의 설비 객체 그대로라 이름이
// 같은 두 설비도 id 로 갈린다.
import { compareNameKeys, nameKey } from '../grid/core/equip/sort.ts'
import { hasMatch, score } from '../screens/space_status/fuzzy.ts'
import type { UnitBox } from './types.ts'

/** 화면에 적는 설비 이름 — 라벨, 없으면 id. */
export function unitName(unit: Pick<UnitBox, 'id' | 'label'>): string {
  return unit.label || unit.id
}

/** 친 글로 거른 설비 — 이름 · 공정 어느 칸이든 친 글자가 차례대로 든 것만, 두 칸 가운데 큰 점수가 높은 차례. */
export function findUnits(units: readonly UnitBox[], query: string): UnitBox[] {
  const ordered = units
    .map((unit) => ({ unit, key: nameKey(unitName(unit)) }))
    .sort((left, right) => compareNameKeys(left.key, right.key))
    .map((item) => item.unit)
  const needle = query.trim()
  if (!needle) return ordered
  const hits: { unit: UnitBox; score: number }[] = []
  for (const unit of ordered) {
    const cells = [unitName(unit), unit.detail.trim()].filter((cell) => cell !== '' && hasMatch(needle, cell))
    if (cells.length) hits.push({ unit, score: Math.max(...cells.map((cell) => score(needle, cell))) })
  }
  return hits.sort((left, right) => byScore(left.score, right.score)).map((item) => item.unit)
}

/** 점수 내림 — 꼭 맞음(∞)끼리의 빼기는 수가 아니라서 견주기로 가른다. */
function byScore(left: number, right: number): number {
  if (left === right) return 0
  return left > right ? -1 : 1
}
