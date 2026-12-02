// Purpose: 「표 보기 ▾」 팝오버(지금 components/table_view_controls) 한 곳 — 단추 글 · 아이콘 · 거름이 걸린 동안의 표지와 잠김 풍선 · 거름 판정 · 선택지 상한.
// 부르는 쪽(설비 작은 편집표 — 기존 보유대수 · 비가동 일정)은 고름(요청 보기)과 적용(적용 보기)을
// 가르고, 표지 · 풍선은 적용 보기가 실제로 행을 줄였는지(`narrowed`)를 따른다 — 모든 값을 고른 거름은 표지가 없다(지금
// view_of 「보이는 행 수 ≠ 전체 행 수」). 글은 지금 상수 그대로다(table_view_controls.VIEW_LABEL · VIEW_FILTERED_MARK ·
// FILTERED_NOTICE — 파이썬 시험이 맞댄다).
export const TABLE_VIEW = {
  label: '표 보기',
  mark: '필터',
  icon: 'view_column',
  filteredIcon: 'filter_alt',
  notice:
    '필터가 걸려 있어 행 추가·삭제를 잠갔습니다. 보이지 않는 행도 저장에는 그대로 들어갑니다. 행을 더하거나 지우려면 필터를 비우세요.',
  // 선택지가 이보다 많은 칸은 여러 고름을 세우지 않는다(지금 MAX_FILTER_OPTIONS).
  maxOptions: 200,
} as const

/** 적용 보기가 행을 줄였나 — 보이는 행 수가 전체 행 수와 다르면 참(지금 view_of 의 filtered). */
export function narrowed(visibleCount: number, totalCount: number): boolean {
  return visibleCount !== totalCount
}

/** 「표 보기」 단추 — 거름이 걸린 동안은 글 끝 표지 「필터」 · 거름 아이콘 · 잠김 풍선(지금 팝오버 help). */
export function viewButton(filtered: boolean): { label: string; icon: string; help: string | null } {
  return filtered
    ? { label: `${TABLE_VIEW.label} · ${TABLE_VIEW.mark}`, icon: TABLE_VIEW.filteredIcon, help: TABLE_VIEW.notice }
    : { label: TABLE_VIEW.label, icon: TABLE_VIEW.icon, help: null }
}

/** 거름 칸 선택지 — 상한을 넘는 칸은 여러 고름을 세우지 않되, 다른 자리가 적어 둔 값(「비가동 일정 표에서 고치기」 의
 *  설비명)은 그 값만으로 세워 거른다. 그 값도 없으면 null(칸을 세우지 않음 — 지우면 칸이 사라진다). */
export function filterChoices(values: readonly string[], chosen: readonly string[]): readonly string[] | null {
  if (values.length <= TABLE_VIEW.maxOptions) return values
  return chosen.length ? chosen : null
}

/** 보이는 행 — 거름이 읽어 온 표(`read`)의 행을 줄였을 때만 거르고, 줄이지 않으면 모든 행(새로 더한 빈 행 포함)을 그대로
 *  보인다(지금 view_of 가 원본을 그대로 쓴다 — 모든 값을 고른 거름이 새 행을 숨기지 않게). */
export function viewRows<T>(rows: readonly T[], read: readonly T[], keeps: (row: T) => boolean): { filtered: boolean; visible: readonly T[] } {
  const filtered = narrowed(read.filter(keeps).length, read.length)
  return { filtered, visible: filtered ? rows.filter(keeps) : rows }
}
