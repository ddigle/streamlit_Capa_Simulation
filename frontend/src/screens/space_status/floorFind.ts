// Purpose: 층 보기 도구 줄 「설비 찾기」 칸에 줄 섬 data — 화면 묶음의 후보(모든 동 · 층)를 FAB 도면 data `find` 와 같은 꼴로 바꾸고 열기 전 확인 글을 함께 싣는다.
import type { SearchTarget } from './api.ts'

/** 섬이 읽는 두 칸(editor.js `FLOOR_FIND` · `OPEN_CONFIRM`). 후보를 아직 받지 못했으면 find 가 null 이다 — 칸은 잠긴 채 선다. */
export type FloorFind = {
  find: { floors: string[]; units: [string, number][] } | null
  openConfirm: string
}

/** 설비명 → 열 층(받은 차례 그대로)과 층 이름(「C1 2F」) — 이름을 모르는 층은 주소 낱말을 푼다. */
export function floorFind(
  targets: Readonly<Record<string, Pick<SearchTarget, 'floor'>>> | undefined,
  floors: readonly { label: string; param: string }[],
  openConfirm: string,
): FloorFind {
  if (!targets) return { find: null, openConfirm }
  const labels = new Map(floors.map((floor) => [floor.param, floor.label]))
  const at = new Map<string, number>()
  const names: string[] = []
  const units = Object.entries(targets).map(([name, { floor }]): [string, number] => {
    let index = at.get(floor)
    if (index === undefined) {
      index = names.push(labels.get(floor) ?? floor.replace('-', ' ')) - 1
      at.set(floor, index)
    }
    return [name, index]
  })
  return { find: { floors: names, units }, openConfirm }
}
