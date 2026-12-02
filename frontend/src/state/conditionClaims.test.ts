// Purpose: 시험 — 조회 조건 칸 맡기.
import { describe, expect, it } from 'vitest'
import { claimCondition, conditionClaimed } from './conditionClaims.ts'

describe('조회 조건 칸 맡기', () => {
  it('맡은 동안만 맡은 칸이고, 둘이 맡으면 둘 다 놓아야 풀린다', () => {
    expect(conditionClaimed('scenario')).toBe(false)
    const first = claimCondition('scenario')
    const second = claimCondition('scenario')
    expect(conditionClaimed('scenario')).toBe(true)
    expect(conditionClaimed('period')).toBe(false)
    first()
    expect(conditionClaimed('scenario')).toBe(true)
    second()
    expect(conditionClaimed('scenario')).toBe(false)
  })
})
