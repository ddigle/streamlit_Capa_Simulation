// Purpose: 그림 누름 — plotly_click 의 점에서 이동 정보를 읽는다.
// HOME 칸 누름은 customdata 끝 일곱 칸(공정 · 달 · 보이는 확보율 · 원 확보율 ·
// 가용 · 소요 · 보정 증감)을 끝에서 센다 — 파이썬 process_detail_state.HOME_CELL_LINK_FIELDS · parse_home_cell_link 와 같은 규칙
// (tests/test_web_figures.py 가 칸 이름 차례를 묶는다). 앞의 hover 칸 수와 무관하다.
import { hrefFor } from '../router/router.ts'
import type { ChartPoint } from './types.ts'

export const HOME_CELL_LINK_FIELDS = [
  'process',
  'month',
  'displayed_rate',
  'raw_rate',
  'available',
  'required',
  'execution_delta',
] as const

/** HOME 칸 하나가 싣는 이동 정보. 확보율은 비율(1.05 = 105%), 보정 증감은 퍼센트포인트. */
export type HomeCellLink = {
  process: string
  month: number
  displayedRate: number | null
  rawRate: number | null
  available: number | null
  required: number | null
  executionDelta: number
}

/** 파이썬 `_finite` — 유한한 수(수 글자 포함)면 수, 아니면(빈 값 · 참거짓 · NaN · 무한대) null. */
export function finite(value: unknown): number | null {
  if (typeof value === 'boolean' || value === null || value === undefined) return null
  let number: number
  if (typeof value === 'number') number = value
  else if (typeof value === 'string') {
    const text = value.trim()
    if (text === '') return null
    number = Number(text)
  } else return null
  return Number.isFinite(number) ? number : null
}

/** 파이썬 `_month` — 정수 YYYYMM, 달 1 ~ 12. */
export function monthOf(value: unknown): number | null {
  const number = finite(value)
  if (number === null || !Number.isInteger(number)) return null
  const month = number % 100
  return number >= 100_001 && number <= 999_912 && month >= 1 && month <= 12 ? number : null
}

/** 점의 customdata 꼬리를 읽는다. 공정 · 달이 없으면(과거 실적 칸 등) null. */
export function homeCellLink(customdata: unknown): HomeCellLink | null {
  if (!Array.isArray(customdata)) return null
  const width = HOME_CELL_LINK_FIELDS.length
  if (customdata.length < width) return null
  const [process, month, displayed, raw, available, required, delta] = customdata.slice(-width) as unknown[]
  if (typeof process !== 'string' || process.trim() === '') return null
  const parsedMonth = monthOf(month)
  if (parsedMonth === null) return null
  return {
    process: process.trim(),
    month: parsedMonth,
    displayedRate: finite(displayed),
    rawRate: finite(raw),
    available: finite(available),
    required: finite(required),
    executionDelta: finite(delta) || 0,
  }
}

/** 누른 점들 가운데 이동할 첫 칸(파이썬 first_home_cell_link). */
export function firstHomeCellLink(points: readonly ChartPoint[]): HomeCellLink | null {
  for (const point of points) {
    const link = homeCellLink(point.customdata)
    if (link) return link
  }
  return null
}

/** HOME 칸 → 공정 Capa 상세 주소. 누른 칸의 나머지 값(확보율 · 가용 · 소요 · 보정)은 라우터 상태로 넘긴다. */
export function processDetailHref(link: HomeCellLink): string {
  return hrefFor('process_capa_detail', { process: link.process, month: String(link.month), from: 'home' })
}
