// Purpose: 편집 표 줄의 짧은 이름 — 첫 「식별」 분류 칸(이름이 「구분」 으로 끝나는 칸은 건너뜀) 글 하나(리드 L21 D8 — 서랍 거름 표지 · 상태 줄 활성 칸 이름이 함께 씀).
// 생산 계획 PKG PLAN 처럼 첫 분류 칸이 양산구분이면 줄마다 「양산」 으로 같아져 가려지지 않는다 — 그 칸을 건너뛰고 제품정보(「DEMO-PKG-C」)를
// 쓴다. 칸 글은 편집 표가 그리는 글 그대로(기준 정보 공정은 표시명). 서버 적용 기록 칸 줄 글(api/grid_drafts.applied_cells)도 같은 규칙이다.
import type { GridStore } from '../model/store.ts'

/** 이름이 「구분」 으로 끝나는 분류 칸 — 양산구분 · 수율 구분 · WF 구분(같은 값이 많은 갈래 칸이라 줄을 가리지 못함). */
export function isKindColumn(name: string): boolean {
  return name.trim().endsWith('구분')
}

/** 첫 식별 분류 칸의 자리 — 모든 분류 칸이 「구분」 이면 첫 칸, 분류 칸이 없으면 -1. */
export function idKeyIndex(names: readonly string[]): number {
  if (!names.length) return -1
  const found = names.findIndex((name) => !isKindColumn(name))
  return found < 0 ? 0 : found
}

/** 그 줄의 짧은 이름 — 첫 식별 분류 칸 글. 분류 칸이 없거나 그 칸이 비면 빈 글(부르는 쪽이 물러섬). */
export function shortRowName(store: GridStore, row: number): string {
  // 원본 칸 이름(name — 「양산구분」)으로 가른다 — 머리 글(label)은 짧은 이름(「양산」)일 수 있다.
  const names = store.shell.keyCols.slice(0, store.keyCount).map((column) => column.name)
  const at = idKeyIndex(names)
  return at < 0 ? '' : store.keyText(row, at)
}
