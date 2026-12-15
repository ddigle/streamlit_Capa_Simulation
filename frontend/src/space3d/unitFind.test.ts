// Purpose: 시험 — 3D 큰 지도 「설비 찾기」 거름(unitFind.ts): 빈 글 자연 차례 · 이름 · 공정 두 칸 거름 · 점수 차례 · 맞는 것 없음 · 같은 이름 다른 설비 · 장면에 없는 호기.
import { describe, expect, it } from 'vitest'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { DEMO_FLOORS, DEMO_IDS, demoFloor1FData } from './fixtures.ts'
import { buildScene } from './scene.ts'
import type { UnitBox } from './types.ts'
import { findUnits, unitName } from './unitFind.ts'

function unit(id: string, label = id, detail = ''): UnitBox {
  const tokens = TOKENS.palettes.light
  return {
    id,
    label,
    rect: { x: 0, y: 0, w: 2, h: 2 },
    height: 2.4,
    fill: tokens.SPACE_UNIT_DEFAULT_FILL,
    ink: tokens.SPACE_UNIT_DEFAULT_INK,
    paint: 'default',
    dim: false,
    marks: [],
    sign: null,
    live: null,
    stage: '가용',
    detail,
    storage: false,
    pre: false,
    exitPlan: false,
    legend: null,
    facts: [],
    lead: [],
  }
}

const ids = (units: readonly UnitBox[]) => units.map((item) => item.id)
const SCENE = buildScene({ data: demoFloor1FData(), floors: DEMO_FLOORS })

describe('3D 설비 찾기 거름', () => {
  it('빈 글 · 빈칸만 친 글이면 모두를 이름 자연 차례로 낸다', () => {
    const units = [unit('DEMO-EQ-10'), unit('DEMO-EQ-2'), unit('c', 'DEMO-EQ-1')]
    expect(ids(findUnits(units, ''))).toEqual(['c', 'DEMO-EQ-2', 'DEMO-EQ-10'])
    expect(ids(findUnits(units, '  '))).toEqual(['c', 'DEMO-EQ-2', 'DEMO-EQ-10'])
    expect(ids(findUnits(SCENE.units, '')).sort()).toEqual(ids(SCENE.units).sort())
    // 받은 목록은 건드리지 않는다.
    expect(ids(units)).toEqual(['DEMO-EQ-10', 'DEMO-EQ-2', 'c'])
  })

  it('이름 · 공정 어느 칸이든 친 글자가 차례대로 든 설비만 남는다 — 대소문자는 가리지 않는다', () => {
    const processB = ids(SCENE.units.filter((item) => item.detail === 'DEMO-공정B'))
    expect(processB.length).toBeGreaterThan(0)
    expect(ids(findUnits(SCENE.units, 'demo-공정b')).sort()).toEqual(processB.sort())
    expect(ids(findUnits(SCENE.units, '공b')).sort()).toEqual(processB.sort())
    expect(ids(findUnits(SCENE.units, '보관'))).toEqual([DEMO_IDS.storageUnit])
    expect(ids(findUnits(SCENE.units, ' eq-02 '))).toEqual([DEMO_IDS.delayedUnit])
  })

  it('잘 맞는 차례로 낸다 — 이름이 꼭 같은 설비가 앞이고, 점수가 같으면 자연 차례, 두 칸이 다 맞으면 큰 점수를 쓴다', () => {
    expect(ids(findUnits([unit('EQ-10'), unit('EQ-1')], 'EQ-1'))).toEqual(['EQ-1', 'EQ-10'])
    expect(ids(findUnits([unit('a', 'EQ-10', 'WET'), unit('b', 'EQ-9', 'WET')], 'wet'))).toEqual(['b', 'a'])
    // 공정이 꼭 같은 설비(큰 점수)가 이름으로만 듬성듬성 맞는 설비보다 앞이다. 꼭 맞음끼리도 자연 차례다.
    const mixed = [unit('loose', 'A-W-E-T'), unit('both', 'Z-W-E-T', 'WET'), unit('only', 'Z-9', 'WET')]
    expect(ids(findUnits(mixed, 'wet'))).toEqual(['only', 'both', 'loose'])
  })

  it('차례를 바꾼 글 · 없는 글자 · 한글 초성은 맞는 것이 없다', () => {
    for (const query of ['B공정', 'zz', 'ㄱㅈ']) expect([query, ids(findUnits(SCENE.units, query))]).toEqual([query, []])
  })

  it('이름이 같은 두 설비는 둘 다 나온다 — 장면의 설비 객체 그대로다', () => {
    const left = unit('left', 'DEMO-SAME')
    const right = unit('right', 'DEMO-SAME')
    const found = findUnits([left, right], 'same')
    expect(found).toHaveLength(2)
    expect(found[0]).toBe(left)
    expect(found[1]).toBe(right)
    expect(unitName(unit('DEMO-ID', ''))).toBe('DEMO-ID')
  })

  it('장면에 없는 호기(놓지 않음 · 도면 없음 · 기준일 전에 반출)는 어떤 글로도 나오지 않는다', () => {
    for (const hidden of [DEMO_IDS.unplacedUnit, DEMO_IDS.floorlessUnit, DEMO_IDS.exitedUnit]) {
      for (const query of ['', hidden, 'DEMO', '공정C']) expect(ids(findUnits(SCENE.units, query))).not.toContain(hidden)
    }
  })
})
