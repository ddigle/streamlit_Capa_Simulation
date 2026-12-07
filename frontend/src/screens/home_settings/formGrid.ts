// Purpose: 팝업 안 월별 표(판정 기준 · 선행 B/O · 선행 입고 실적)를 편집 표 바닥(EditGrid)에 얹는 폼 표.
// 이 표들은 계산에 쓰는 편집본이 아니라
// 폼 초안이라(결정 7 의 서버 편집본 밖 — 지금 Streamlit 폼과 같다) 서버 편집본 대신 편집 표 바닥의 로컬 편집 꾸러미(grid/model/local
// LocalTable — 구분 칸은 분류 칸, 달 칸은 값 칸, glide 꼴 거절)가 고침 · 되돌리기 · 막대 CSV 를 받는다(지금 st.data_editor num_rows="fixed" —
// 막대 칸 보이기 · CSV · 찾기). 저장 단추가 표의 지금 값(`readRows`)을 모아 창구로 보낸다.
import { useMemo, useRef } from 'react'
import type { Fmt } from '../../grid/core/format.ts'
import type { OpSender } from '../../grid/history/sender.ts'
import { LocalTable } from '../../grid/model/local.ts'
import type { GridStore } from '../../grid/model/store.ts'
import { EDITOR_HEAD_H, EDITOR_ROW_H } from '../../grid/view/EditGrid.tsx'

// 칸 글 — 지금 그리드 글 표(services/edit_grid_texts)의 머리 몇 줄. 표 도구가 없어 요약 · 오류 글만 쓴다.
const TEXTS = {
  summary: '개수 {count} · 합계 {sum} · 평균 {avg}',
  summaryCells: '칸 {n}개',
  summaryCount: '개수 {count}',
  changesButton: '고친 칸',
  errorCount: '못 읽은 칸 {n}',
  errors: { num: '수로 적습니다', finite: '수로 적습니다', min: '범위 밖입니다', max: '범위 밖입니다', int: '정수로 적습니다' },
} as const

export type FormGrid = { store: GridStore; sender: OpSender; table: LocalTable }

/** 행 이름(구분) × 달 칸 표 하나 — `identity` 가 바뀌면(저장본 version · 달) 표를 저장본으로 다시 세운다. */
export function useFormGrid(args: {
  table: string
  title: string
  dimension: string
  rowLabels: string[]
  months: string[]
  values: (number | null)[][]
  fmt: Fmt
  identity: string
}): FormGrid {
  const made = useRef<{ identity: string; grid: FormGrid } | null>(null)
  return useMemo(() => {
    if (made.current?.identity === args.identity) return made.current.grid
    const table = new LocalTable({
      table: args.table,
      title: args.title,
      keyColumns: [{ name: args.dimension, texts: args.rowLabels, width: 120 }],
      columns: args.months.map((month) => ({ name: month, fmt: args.fmt })),
      rows: args.values,
      texts: TEXTS,
    })
    const grid = { store: table.store, sender: table.sender, table }
    made.current = { identity: args.identity, grid }
    return grid
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [args.identity])
}

/** 표의 지금 값(못 읽은 칸이 있으면 null 대신 표지). */
export function readRows(grid: FormGrid): { rows: (number | null)[][]; bad: number } {
  const { store } = grid
  let bad = 0
  const rows: (number | null)[][] = []
  for (let r = 0; r < store.rows; r += 1) {
    const line: (number | null)[] = []
    for (let vc = 0; vc < store.valueCount; vc += 1) {
      if (store.badOf(r, vc)) bad += 1
      const value = store.value(r, vc)
      line.push(typeof value === 'number' && Number.isFinite(value) ? value : null)
    }
    rows.push(line)
  }
  return { rows, bad }
}

/** 표 높이 — 지금 glide 월별 표(머리 32 + 줄 31 + 둘레 2 — 잰 상자 95 ~ 96px). 편집 표 glide 꼴(editorLook)은 이 높이를 내용 높이와
 *  상한 350 으로 스스로 셈한다. */
export function gridHeight(rows: number): number {
  return EDITOR_HEAD_H + EDITOR_ROW_H * rows + 2
}
