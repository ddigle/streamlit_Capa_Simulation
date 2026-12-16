// Purpose: 달 · 주차 표와 월 시트의 폭 · 경계 셈 — 이름 칸 폭이 좁은 본문에서 같은 비율로 줄고 달 칸에 바닥 폭을 남기는 식, 묶음 경계 선 굵기, 분기 열쇠. 공용 달 · 주차 표(PeriodTable)와 생산 계획 환산 월 시트가 함께 읽는다.
import { TOKENS } from '../../tokens/gen/tokens.ts'

/** 달 · 주차 칸 하나의 폭(px). */
export const PERIOD_COLUMN_PX = TOKENS.constants.MONTH_COLUMN_WIDTH_PX
// 본문이 좁아도 달 칸에 남기는 폭(지금 monthly_table_base.MONTH_FLOOR_PX).
export const MONTH_FLOOR_PX = 80
// 본문이 분류 폭 + 이 몫보다 좁으면 분류 · 달 칸이 같은 비율로 준다(지금 MONTH_ROOM_COLUMNS × MONTH_COLUMN_WIDTH_PX).
export const MONTH_ROOM_PX = 2 * PERIOD_COLUMN_PX
/** 분류 칸 막대 이름(지금 render_split_scroll_table 의 aria_label — 달 쪽은 기본 「월별 데이터 가로 스크롤」). */
export const LABEL_SCROLL_LABEL = '분류 칸 가로 스크롤'
const OUTER_BORDER_PX = 1.8

/** 분기 열쇠(연 2자리, 0-기준 분기) — 지금 monthly_table_base.quarter_key. YYYYMM 이 아니면 null. */
export function quarterKey(name: string): string | null {
  const text = name.trim()
  if (text.length !== 6 || !/^\d{6}$/.test(text)) return null
  return `${text.slice(2, 4)}:${Math.floor((Number(text.slice(4, 6)) - 1) / 3)}`
}

/** 앞 칸과 분기가 갈리는 칸인가 — 그 칸 앞에 굵은 선이 선다. 맨 앞 칸 · 달이 아닌 칸은 아니다. */
export function quarterEdge(names: readonly string[], index: number): boolean {
  const here = quarterKey(names[index] ?? '')
  const before = quarterKey(names[index - 1] ?? '')
  return here !== null && before !== null && here !== before
}

/** 묶음 경계 선 굵기 — 지금 _add_table_grid: max(1, 바깥 테두리 − 바뀐 칸 × 0.16). */
export function boundaryWidth(changedColumn: number): number {
  return Math.max(1, OUTER_BORDER_PX - changedColumn * 0.16)
}

/** 분류 칸이 글을 자르지 않고 줄 수 있는 가장 좁은 합계 폭 — 지금 classification_floor_px. */
export function classificationFloorPx(widths: readonly number[]): number {
  if (!widths.length) return 0
  const widest = Math.max(...widths)
  const share = (widest - TOKENS.constants.CLASSIFICATION_HORIZONTAL_PADDING_PX) / widest
  return Math.ceil(widths.reduce((sum, width) => sum + width, 0) * share)
}

/** 분류 칸 폭 CSS — 지금 split_scroll_columns_style(month_room_px · label_floor_px · month_floor_px 를 준 갈래). */
export function labelColumnCss(widths: readonly number[]): string {
  const label = widths.reduce((sum, width) => sum + width, 0)
  const share = (label / (label + MONTH_ROOM_PX)) * 100
  const kept = `clamp(${classificationFloorPx(widths)}px, ${share.toFixed(3)}%, ${label}px)`
  return `min(${kept}, calc(100% - ${MONTH_FLOOR_PX}px))`
}
