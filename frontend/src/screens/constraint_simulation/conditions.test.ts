// Purpose: 시험 — 제약 시뮬레이션 조건.
import { describe, expect, it } from 'vitest'
import {
  EMPTY_CONDITIONS,
  applyPatch,
  conditionSearch,
  halfUp,
  handedProcess,
  pickEnd,
  pickHeld,
  pickStart,
  pointMonth,
  settleMonth,
} from './conditions.ts'

const SOURCE = { revision: 'r1', period: [202601, 202812] as const }

describe('제약 시뮬레이션 조건', () => {
  it('보내지 않은 칸은 싣지 않는다 — 서버가 기본값을 따라간다', () => {
    const search = new URLSearchParams(conditionSearch(SOURCE, EMPTY_CONDITIONS, 'light', null))
    expect([...search.keys()]).toEqual(['source', 'from', 'to', 'theme'])
    expect(search.get('source')).toBe('revision:r1')
  })

  it('보유 호기는 지금 공정 몫만 싣고 다른 공정의 고름은 남는다', () => {
    let conditions = pickHeld(EMPTY_CONDITIONS, 'A', ['U1', 'U2'])
    conditions = pickHeld(conditions, 'B', ['X'])
    const search = new URLSearchParams(conditionSearch(SOURCE, conditions, 'dark', 'A'))
    expect(search.getAll('held')).toEqual(['U1', 'U2'])
    expect(search.get('theme')).toBe('dark')
    expect(conditions.held.B).toEqual(['X'])
  })

  it('참거짓은 1 · 0, 기준 「HOME」 은 home 으로 싣는다', () => {
    const conditions = applyPatch(EMPTY_CONDITIONS, { modify: false, proportional: true, general: 'home' })
    const search = new URLSearchParams(conditionSearch(SOURCE, conditions, 'light', null))
    expect(search.get('modify')).toBe('0')
    expect(search.get('proportional')).toBe('1')
    expect(search.get('general')).toBe('home')
  })

  it('undefined 는 칸을 지워 기본값으로 되돌린다', () => {
    const conditions = applyPatch({ ...EMPTY_CONDITIONS, product: 'P', month: 202701 }, { product: undefined, month: undefined })
    expect(conditions).toEqual(EMPTY_CONDITIONS)
  })

  it('시작을 끝 뒤로 고르면 끝이 따라오고, 끝을 시작 앞으로 고르면 시작이 따라온다', () => {
    expect(pickStart(EMPTY_CONDITIONS, 202705, 202703)).toMatchObject({ start: 202705, end: 202705 })
    expect(pickStart(EMPTY_CONDITIONS, 202702, 202703)).toMatchObject({ start: 202702, end: 202703 })
    expect(pickEnd(EMPTY_CONDITIONS, 202701, 202703)).toMatchObject({ start: 202701, end: 202701 })
  })

  it('누른 달이 보이는 달 밖이라 서버가 「누른 달 아님」 이면 걷는다', () => {
    expect(settleMonth({ ...EMPTY_CONDITIONS, month: 202901 }, false)).toEqual(EMPTY_CONDITIONS)
    expect(settleMonth({ ...EMPTY_CONDITIONS, month: 202701 }, true).month).toBe(202701)
  })

  it('그림 점의 달은 customdata 첫 칸이다', () => {
    expect(pointMonth([202705, 'existing'])).toBe(202705)
    expect(pointMonth(['x'])).toBeNull()
    expect(pointMonth([202713])).toBeNull()
    expect(pointMonth(null)).toBeNull()
  })

  it('반 올림은 숫자 칸과 같다', () => {
    expect(halfUp(109.5)).toBe(110)
    expect(halfUp(108.49)).toBe(108)
  })
})

describe('주소 넘겨받기', () => {
  it('이 화면 주소의 ?process= 만 넘겨받은 공정이다', () => {
    expect(handedProcess('/constraint_simulation?process=A%20B', '/constraint_simulation')).toBe('A B')
    expect(handedProcess('/constraint_simulation/?process=A', '/constraint_simulation')).toBe('A')
    expect(handedProcess('/constraint_simulation', '/constraint_simulation')).toBeNull()
    expect(handedProcess('/process_capa_detail?process=A', '/constraint_simulation')).toBeNull()
  })
  it('살아 있는 방문이면 방문 표지와 공식 고정 표지를 싣는다', () => {
    const arrival = { process: 'A', token: 't1', locked: true, visit: 1 }
    const search = new URLSearchParams(conditionSearch(SOURCE, { ...EMPTY_CONDITIONS, process: 'A' }, 'light', 'A', arrival))
    expect(search.get('handed')).toBe('t1')
    expect(search.get('locked')).toBe('1')
    const plain = new URLSearchParams(conditionSearch(SOURCE, { ...EMPTY_CONDITIONS, process: 'A' }, 'light', 'A', { ...arrival, locked: false }))
    expect(plain.get('handed')).toBe('t1')
    expect(plain.has('locked')).toBe(false)
    expect(new URLSearchParams(conditionSearch(SOURCE, EMPTY_CONDITIONS, 'light', null)).has('handed')).toBe(false)
  })
})

describe('UPEH 가정', () => {
  it('앱 전체 UPEH 가정 % 가 100 이 아니면 싣는다(CS-06 — 두 모드는 걸지 않음)', () => {
    expect(new URLSearchParams(conditionSearch(SOURCE, EMPTY_CONDITIONS, 'light', null, null, 120)).get('upeh')).toBe('120')
    expect(new URLSearchParams(conditionSearch(SOURCE, EMPTY_CONDITIONS, 'light', null, null, 100)).has('upeh')).toBe(false)
    expect(new URLSearchParams(conditionSearch(SOURCE, EMPTY_CONDITIONS, 'light', null, null, null)).has('upeh')).toBe(false)
  })
})
