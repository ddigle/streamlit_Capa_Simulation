// Purpose: 머리 띠 설비 시나리오 꼬리 — 설비 시나리오를 읽는 화면만 아래 줄 끝에 붙고 좁은 창 줄은 꼬리 먼저다(B6).
import { describe, expect, it } from 'vitest'
import { headerLines } from './headerLines.ts'

describe('머리 띠 설비 시나리오 꼬리', () => {
  const lines = { top: '검토 · r3', bottom: 'DEMO-SIM · 적용 26.11–28.12' }
  it('꼬리가 있으면 아래 줄 끝에 「 · 」 로 잇는다', () => {
    expect(headerLines(lines, '설비 시나리오 · 운영 일정 · r3 · 공식 v3')?.bottom).toBe(
      'DEMO-SIM · 적용 26.11–28.12 · 설비 시나리오 · 운영 일정 · r3 · 공식 v3',
    )
  })
  it('좁은 창 줄은 꼬리 먼저(지금 _EQUIPMENT_TAIL_FIRST_RULE) — 아래 줄이 비면 꼬리만', () => {
    expect(headerLines(lines, '설비 시나리오 · 운영 일정 · r3')?.narrow).toBe('설비 시나리오 · 운영 일정 · r3 · DEMO-SIM · 적용 26.11–28.12')
    expect(headerLines({ top: '검토', bottom: '' }, '설비 시나리오 · 운영 일정')?.narrow).toBe('설비 시나리오 · 운영 일정')
  })
  it('설비 시나리오를 읽지 않는 화면(꼬리 없음)은 그대로', () => {
    expect(headerLines(lines, null)).toBe(lines)
    expect(headerLines(undefined, '설비 시나리오 · 운영 일정')).toBeUndefined()
  })
})
