// Purpose: 공지 끝 시각 칸 심기 판정(staleSeed · seedOf)이 지금 notice_admin.stale_seed 와 같은 갈래로 서는지 본다.
import { describe, expect, it } from 'vitest'
import { seedOf, staleSeed } from './noticeSeed.ts'

const SEED = '2026-11-17T11:00:00+09:00'

describe('staleSeed', () => {
  it('손대지 않은 기본값이 지났으면 참 — 10:00 에 심은 11:00 을 14:00 에 본다', () => {
    expect(staleSeed('11:00', SEED, '2026-11-17T14:00:00+09:00')).toBe(true)
    // 끝과 같은 순간도 지난 것(지금 target <= moment).
    expect(staleSeed('11:00', SEED, '2026-11-17T11:00:00+09:00')).toBe(true)
  })
  it('아직 오지 않은 기본값은 그대로', () => {
    expect(staleSeed('11:00', SEED, '2026-11-17T10:30:00+09:00')).toBe(false)
  })
  it('사람이 고른 시각(심은 시각과 다름)은 지났어도 그대로 — 「내일 그 시각」', () => {
    expect(staleSeed('12:30', SEED, '2026-11-17T14:20:00+09:00')).toBe(false)
  })
  it('읽지 못하는 값 · 시각대 없는 심은 끝은 거짓', () => {
    expect(staleSeed(null, SEED, '2026-11-17T14:00:00+09:00')).toBe(false)
    expect(staleSeed('11:00', null, '2026-11-17T14:00:00+09:00')).toBe(false)
    expect(staleSeed('11:00', '2026-11-17T11:00:00', '2026-11-17T14:00:00+09:00')).toBe(false)
    expect(staleSeed('11:00', 'x', '2026-11-17T14:00:00+09:00')).toBe(false)
    expect(staleSeed('11:00', SEED, undefined)).toBe(false)
  })
})

describe('seedOf', () => {
  it('{until, seed} 꼴만 받는다', () => {
    expect(seedOf({ until: '15:00', seed: '2026-11-17T15:00:00+09:00' })).toEqual({ until: '15:00', seed: '2026-11-17T15:00:00+09:00' })
    expect(seedOf(null)).toBeNull()
    expect(seedOf({ until: '15:00' })).toBeNull()
  })
})
