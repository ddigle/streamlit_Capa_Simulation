// Purpose: 시험 — 설비 마스터 표 보기 자리 잇기(gridCarry): 쌍 옮김으로 다시 선 표만 앞 표의 굴림 · 고른 칸을 받고, 같은 쌍에서 다시 선 표는 받지 않는다(9차 B5 두 앱 장면).
import { afterEach, describe, expect, it } from 'vitest'
import { clearGridView, keepGridView, noteTableSwitch, takeGridView } from './gridCarry.ts'

afterEach(clearGridView)

describe('설비 마스터 표 보기 자리 잇기', () => {
  it('다른 쌍으로 다시 선 표는 앞 표의 굴림 · 고른 칸을 한 번 받는다', () => {
    keepGridView({ pair: 'operations:r3', left: 773, top: 62, rowId: 's:DEMO-AVI-002', col: 12 })
    expect(takeGridView('operations:r4')).toEqual({ pair: 'operations:r3', left: 773, top: 62, rowId: 's:DEMO-AVI-002', col: 12 })
    expect(takeGridView('operations:r4')).toBeNull()
  })

  it('같은 쌍에서 다시 선 표(표 고르기를 바꿨다 돌아옴 · 버리고 불러오기)는 받지 않는다 — 지금 앱도 처음으로', () => {
    keepGridView({ pair: 'operations:r3', left: 773, top: 0, rowId: null, col: -1 })
    expect(takeGridView('operations:r3')).toBeNull()
    // 한 번 물으면 걷혀 다음 표에 남지 않는다.
    expect(takeGridView('operations:r4')).toBeNull()
  })

  it('표 고르기로 내려간 표는 적지 않는다 — 그 사이 쌍이 옮겨져도 돌아오면 처음으로(지금 앱 장면)', () => {
    noteTableSwitch()
    keepGridView({ pair: 'operations:r3', left: 773, top: 0, rowId: 's:DEMO-AVI-001', col: 12 })
    expect(takeGridView('operations:r4')).toBeNull()
    // 표지는 한 번만 — 다음 내려감(쌍 옮김)은 적는다.
    keepGridView({ pair: 'operations:r3', left: 300, top: 0, rowId: null, col: -1 })
    expect(takeGridView('operations:r4')?.left).toBe(300)
  })
})
