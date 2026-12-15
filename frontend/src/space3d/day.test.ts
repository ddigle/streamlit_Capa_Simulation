// Purpose: 시험 — 3D 보기 기준일 칸의 날짜 셈: 하루 옮김은 범위 끝에서 멈추고 달을 넘으며, 서는 조건(오늘 · 범위 꼴 · 고정)은 도면 페이더와 같다.
import { describe, expect, it } from 'vitest'
import { floorDays, nextDay, type FloorDays } from './day.ts'
import { demoFloor1FData } from './fixtures.ts'

const DAYS: FloorDays = { today: '2026-12-14', min: '2025-12-14', max: '2027-12-14', pinned: null }

describe('3D 기준일 셈', () => {
  it('옮긴 날은 범위 안 — 처음 · 마지막 날에서 멈추고 달을 넘어간다', () => {
    expect(nextDay('2026-12-14', 1, DAYS)).toBe('2026-12-15')
    expect(nextDay('2026-12-14', -1, DAYS)).toBe('2026-12-13')
    expect(nextDay(DAYS.min, -1, DAYS)).toBe(DAYS.min)
    expect(nextDay(DAYS.max, 1, DAYS)).toBe(DAYS.max)
    expect(nextDay('2027-01-31', 1, DAYS)).toBe('2027-02-01')
    expect(nextDay('2027-03-01', -1, DAYS)).toBe('2027-02-28')
  })

  it('서는 조건은 페이더와 같다 — 오늘 · 범위가 날짜 꼴이고 오늘이 범위 안일 때만', () => {
    const data = demoFloor1FData()
    expect(floorDays(data)).toEqual(DAYS)
    for (const name of ['today', 'asOfMin', 'asOfMax']) {
      const { [name]: _gone, ...rest } = data
      expect(floorDays(rest)).toBeNull()
      expect(floorDays({ ...data, [name]: '2026-12' })).toBeNull()
      expect(floorDays({ ...data, [name]: '2026-02-30' })).toBeNull()
      expect(floorDays({ ...data, [name]: null })).toBeNull()
    }
    expect(floorDays({ ...data, today: '2025-12-13' })).toBeNull()
    expect(floorDays({ ...data, today: '2027-12-15' })).toBeNull()
    expect(floorDays({ ...data, today: '2025-12-14' })?.today).toBe('2025-12-14')
  })

  it('필요 단축 보기의 고정 글은 비지 않은 글일 때만 실린다', () => {
    const data = demoFloor1FData()
    expect(floorDays({ ...data, asOfPinned: '필요 단축은 오늘 기준(DEMO)' })?.pinned).toBe('필요 단축은 오늘 기준(DEMO)')
    for (const blank of ['', null, undefined, 3]) expect(floorDays({ ...data, asOfPinned: blank })?.pinned).toBeNull()
  })
})
