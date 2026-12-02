// Purpose: 편집 표 바닥 — 고른 칸 요약(엑셀 상태 표시줄 — 개수 · 합계 · 평균).
// 지금 범용 그리드 eg_toolbar.js `<eg-summary>` 와 쌍둥이(공용 사례 파일로 맞댄다).
// 문장 틀은 서버가 준다(결정 4) — texts 가 없을 때만 지금 기본 틀.
import { formatValue, groupedText, stripZeros, type Fmt } from './format.ts'

export interface SummaryAcc {
  count: number
  nums: number
  sum: number
}

export function summaryStart(): SummaryAcc {
  return { count: 0, nums: 0, sum: 0 }
}

/** 값 칸 하나를 센다 — 개수 = 비지 않은 칸(못 읽은 글 포함), 합계 · 평균 = 수 칸만. */
export function summaryAdd(acc: SummaryAcc, value: unknown): void {
  if (value === null || value === undefined || value === '') return
  if (typeof value === 'number' && Number.isNaN(value)) return
  acc.count += 1
  if (typeof value === 'number' && Number.isFinite(value)) {
    acc.nums += 1
    acc.sum += value
  }
}

/** 합계 · 평균 글 — 표 형식 그대로. 고정 소수 표 평균은 둘째 자리까지, 유효숫자 표의 큰 수는 천 단위 + 둘째 자리. */
export function summaryNumber(value: number, fmt: Fmt, average: boolean): string {
  const digits = Number(fmt.digits) || 0
  if (fmt.kind === 'fixed' && average) return groupedText(stripZeros(value.toFixed(Math.max(digits, 2))))
  if (fmt.kind === 'sig' && Math.abs(value) >= Math.pow(10, Math.max(digits, 1))) return groupedText(stripZeros(value.toFixed(2)))
  return formatValue(value, fmt)
}

export type SummaryTexts = Readonly<Record<string, unknown>> | null | undefined

/** 요약 글. 한 칸이면 빈 글, 값 칸이 없으면 「칸 n개」, 수가 없으면 「개수 n」, 그 밖은 「개수 · 합계 · 평균」. */
export function summaryText(acc: SummaryAcc, cells: number, valueCells: number, fmt: Fmt, texts: SummaryTexts): string {
  const pick = (name: string, fallback: string) => {
    const value = texts ? texts[name] : undefined
    return typeof value === 'string' ? value : fallback
  }
  const count = (n: number) => Number(n).toLocaleString('ko-KR')
  if (cells <= 1) return ''
  if (!valueCells) return pick('summaryCells', '칸 {n}개').replace('{n}', count(cells))
  if (!acc.nums) return pick('summaryCount', '개수 {count}').replace('{count}', count(acc.count))
  return pick('summary', '개수 {count} · 합계 {sum} · 평균 {avg}')
    .replace('{count}', count(acc.count))
    .replace('{sum}', summaryNumber(acc.sum, fmt, false))
    .replace('{avg}', summaryNumber(acc.sum / acc.nums, fmt, true))
}
