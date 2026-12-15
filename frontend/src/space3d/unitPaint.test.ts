// Purpose: 시험 — 설비 면 색 · 덧표시 · 표지 판정(unitPaint.ts): 도면과 함께 읽는 경우 표(tests/fixtures/space_unit_paint_cases.json) · 두 테마의 푼 색 · 신호등 칸 · 갈고리 글.
import { describe, expect, it } from 'vitest'
import { LIVE_CODES } from '../space/live.ts'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { DEMO_FILLS, DEMO_FLOOR_PAINT, DEMO_FLOORS, demoFloorInput } from './fixtures.ts'
import { buildScene, unitState } from './scene.ts'
import { hexOrEmpty, lampOf, markTally, paintTally, type PaintKey, shortBucket, type UnitMark, unitPaint } from './unitPaint.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const root = here.slice(0, here.lastIndexOf('/frontend/'))

type Case = { name: string; item: Record<string, unknown>; asOf: string | null; pinned: boolean; paint: PaintKey; marks: UnitMark[] }
const CASES = JSON.parse(fs.readFileSync(`${root}/tests/fixtures/space_unit_paint_cases.json`, 'utf8')) as Case[]
const CALM = { delay: false, storage: false }

describe('설비 면 색 · 덧표시', () => {
  it.each(CASES)('도면과 같은 표 — $name', ({ item, asOf, pinned, paint, marks }) => {
    expect(unitPaint(item, unitState(item, asOf ?? ''), pinned, 'light').paint).toBe(paint)
    const data = {
      floor: 'C1 1F',
      canvas: { width: 20, height: 10 },
      asOf,
      ...(pinned ? { asOfPinned: '오늘 고정' } : {}),
      items: [{ id: 'DEMO-EQ-01', placed: true, x: 2, y: 2, w: 4, h: 2, ...item }],
    }
    const [unit, ...rest] = buildScene({ data, floors: DEMO_FLOORS }).units
    expect(rest).toEqual([])
    expect(unit?.paint).toBe(paint)
    expect(unit?.marks).toEqual(marks)
    expect([unit?.fill, unit?.ink].every((color) => hexOrEmpty(color) !== '')).toBe(true)
  })

  it.each(['light', 'dark'] as const)('%s 팔레트의 토큰으로 면과 글자색을 짝지어 푼다', (theme) => {
    const tokens = TOKENS.palettes[theme]
    const paint = (item: object, state = CALM) => unitPaint(item, state, false, theme)
    for (const layer of ['s', 'm', 'l', 'x'] as const) {
      expect(paint({ layer })).toEqual({ paint: `short-${layer}`, fill: tokens.SPACE_SHORT_FILLS[layer], ink: tokens.SPACE_SHORT_INKS[layer] })
    }
    expect(paint({}, { delay: true, storage: true })).toEqual({ paint: 'delay', fill: tokens.SPACE_UNIT_DELAY_FILL, ink: tokens.SPACE_UNIT_DELAY_INK })
    expect(paint({}, { delay: false, storage: true })).toEqual({ paint: 'storage', fill: tokens.SPACE_UNIT_STORAGE_FILL, ink: tokens.SPACE_UNIT_STORAGE_INK })
    expect(paint({})).toEqual({ paint: 'default', fill: tokens.SPACE_UNIT_DEFAULT_FILL, ink: tokens.SPACE_UNIT_DEFAULT_INK })
    // 서버가 정한 면은 그대로 — 글자색이 비었거나 hex 가 아니면 기본 글자색이다.
    const { groupA } = DEMO_FILLS
    const white = TOKENS.palettes.light.SPACE_UNIT_DELAY_INK
    expect(paint({ fill: groupA, ink: white })).toEqual({ paint: 'given', fill: groupA, ink: white })
    expect(paint({ fill: groupA, ink: 'red' })).toEqual({ paint: 'given', fill: groupA, ink: tokens.SPACE_UNIT_DEFAULT_INK })
    expect(paint({ fill: 'var(--x)' }).paint).toBe('default')
  })

  it('모르는 구간 글자 · 글 아닌 값은 구간이 아니다', () => {
    expect(['s', 'm', 'l', 'x'].map(shortBucket)).toEqual(['s', 'm', 'l', 'x'])
    for (const value of ['', 'S', 'xl', null, undefined, 1, ['s']]) expect(shortBucket(value)).toBeNull()
  })

  it('신호등은 위부터 고장 · 대기 · 가동 · PM 이고 그 밖의 판정 · 판정 없음은 켜지 않는다', () => {
    const lamps = Object.fromEntries(LIVE_CODES.map((code) => [code, lampOf({ code })]))
    expect(lamps).toEqual({ down: 0, idle: 1, run: 2, pm: 3, unknown: null, low2: null, low1: null, mid: null, high1: null, high2: null, none: null })
    expect(lampOf(null)).toBeNull()
  })

  it('갈고리 글은 면 색의 뜻과 덧표시마다 그린 설비 수를 센다', () => {
    const scene = buildScene(demoFloorInput(DEMO_FLOOR_PAINT))
    expect(paintTally(scene)).toBe('given:8 short-m:2 dim:1')
    expect(markTally(scene)).toBe('stopped:1 delay:1 offline:1 flag:1')
    expect(paintTally(buildScene(demoFloorInput()))).toBe('given:8 storage:1')
    expect(paintTally({ units: [] })).toBe('')
    expect(markTally({ units: [] })).toBe('')
  })
})
