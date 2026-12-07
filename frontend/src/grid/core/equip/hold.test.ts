// Purpose: 시험 — 설비 마스터 정렬 붙듦 합치기(holdOrder — grid-25): 붙든 줄끼리 차례 그대로 · 새 줄은 정렬 자리 · 빠진 줄은 걷음.
import { describe, expect, it } from 'vitest'
import { holdOrder } from './hold.ts'

describe('holdOrder — 붙든 차례 + 정렬 자리에 끼운 새 줄', () => {
  it('칸을 고쳐 정렬 값이 바뀌어도 붙든 차례 그대로(DEMO-AVI-016 2번째에 남음)', () => {
    const held = ['s:DEMO-BIN-016', 's:DEMO-AVI-016', 's:DEMO-SNG-006', 's:DEMO-PLC-008']
    // 다시 셈하면 DEMO-AVI-016 이 끝으로 감(반입일정을 늦춤).
    const fresh = ['s:DEMO-BIN-016', 's:DEMO-SNG-006', 's:DEMO-PLC-008', 's:DEMO-AVI-016']
    expect(holdOrder(held, fresh)).toEqual(held)
  })

  it('붙든 차례에 없는 새 줄은 정렬로 셈한 자리(바로 앞 줄 뒤 · 앞이 없으면 맨 앞)에 끼운다', () => {
    const held = ['s:B', 's:D', 's:F']
    const fresh = ['n:A', 's:B', 'n:C', 's:D', 's:F', 'n:G']
    expect(holdOrder(held, fresh)).toEqual(['n:A', 's:B', 'n:C', 's:D', 's:F', 'n:G'])
    // 붙든 줄 차례가 정렬과 달라도 새 줄은 그 정렬에서 바로 앞에 선 줄 뒤.
    expect(holdOrder(['s:D', 's:B', 's:F'], fresh)).toEqual(['n:A', 's:D', 's:B', 'n:C', 's:F', 'n:G'])
  })

  it('이름을 바꿔 id 가 바뀐 줄은 새 줄처럼 정렬 자리 · 표에서 빠진 줄은 걷는다', () => {
    const held = ['s:A', 's:B', 's:C']
    const fresh = ['s:A', 's:C', 's:B2']
    expect(holdOrder(held, fresh)).toEqual(['s:A', 's:C', 's:B2'])
  })

  it('붙든 차례가 비면 다시 셈한 차례 그대로', () => {
    expect(holdOrder([], ['s:A', 's:B'])).toEqual(['s:A', 's:B'])
  })
})
