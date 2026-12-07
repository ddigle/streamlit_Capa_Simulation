// Purpose: 시험 — 공정 Capa 상세 캔버스 시작 위치를 보이는 폭에 맞추는 셈(fitScroll — grid-26 옆 판이 펼친 채 좁아진 폭에서도 고른 달 칸이 다 보임, 넓은 폭은 지금 시작 위치 그대로).
import { describe, expect, it } from 'vitest'
import { fitScroll, initialScroll } from './state.ts'

const MONTHS = Array.from({ length: 30 }, (_v, i) => 202601 + Math.floor(i / 12) * 100 + (i % 12))

describe('캔버스 시작 위치 — 보이는 폭에 맞춤', () => {
  it('폭이 두 칸 이상이면 지금 시작 위치 그대로(고른 달이 왼쪽에서 둘째 칸)', () => {
    const preferred = initialScroll(MONTHS, MONTHS[17], 100)
    expect(preferred).toBe(1600)
    for (const width of [200, 405, 429, 473, 845]) expect(fitScroll(preferred, 17, 100, width)).toBe(1600)
  })

  it('한 칸 이상 두 칸 미만(1024 창 141px · 700 창 127px)이면 고른 달이 오른쪽 끝에 붙어 칸 전체가 보인다', () => {
    expect(fitScroll(1600, 17, 100, 141)).toBe(1659)
    expect(fitScroll(1600, 17, 100, 127)).toBe(1673)
    for (const width of [141, 127, 100]) {
      const left = fitScroll(1600, 17, 100, width)
      expect(left).toBeLessThanOrEqual(1700)
      expect(left + width).toBeGreaterThanOrEqual(1800)
    }
  })

  it('한 칸보다 좁으면 고른 달 왼쪽 끝에서 시작 · 첫 달은 0 · 달을 모르거나 폭을 모르면 그대로', () => {
    expect(fitScroll(1600, 17, 100, 60)).toBe(1700)
    expect(fitScroll(0, 0, 100, 141)).toBe(0)
    expect(fitScroll(1600, -1, 100, 141)).toBe(1600)
    expect(fitScroll(1600, 17, 100, 0)).toBe(1600)
  })
})
