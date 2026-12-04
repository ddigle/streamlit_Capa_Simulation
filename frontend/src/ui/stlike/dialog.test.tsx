// Purpose: 시험 — st.dialog 꼴 팝업(stlike Dialog)의 폭이 지금 st.dialog 잰 값(small 437.5 · medium 750 · large 1120 · 좁은 창 양옆 14px)이다.
import { describe, expect, it } from 'vitest'
import { dialogWidth, DIALOG_WIDTH } from './stlike.tsx'

describe('st.dialog 꼴 팝업 폭', () => {
  it('small 437.5 · medium 750 · large 1120px 에서 멈추고 좁은 창은 창 − 28px', () => {
    expect(DIALOG_WIDTH).toEqual({ small: 437.5, medium: 750, large: 1120 })
    expect(dialogWidth('large')).toBe('min(1120px, calc(100vw - 28px))')
    expect(dialogWidth('medium')).toBe('min(750px, calc(100vw - 28px))')
    expect(dialogWidth('small')).toBe('min(437.5px, calc(100vw - 28px))')
  })
})
