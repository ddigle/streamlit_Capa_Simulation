// Purpose: 지도의 빗금 · 표지 글 · 덧표시 자리 시험 — 기운 쪽 · 작은 상자에서 숨김 · 이름 아래 줄 · 글과 겹치는 덧표시 빠짐 · 순회 번호가 글을 피함(캔버스 없이).
import { describe, expect, it } from 'vitest'
import { bareFace, hatchLines, MAP_HATCH_MIN_PX, MAP_LABEL_PX, markDots, nameBoxes, signBoxes } from './Minimap.tsx'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { tourDots } from './tour.ts'
import type { UnitBox } from './types.ts'

const t = TOKENS.palettes.light
const unit = (of: Partial<UnitBox>): UnitBox => ({
  id: 'DEMO-EQ-1',
  label: 'DEMO-EQ-1',
  rect: { x: 1, y: 1, w: 6, h: 4 },
  height: 2.4,
  fill: t.SPACE_UNIT_DEFAULT_FILL,
  ink: t.SPACE_UNIT_DEFAULT_INK,
  paint: 'given',
  dim: false,
  marks: [],
  sign: null,
  live: null,
  stage: '',
  detail: '',
  storage: false,
  pre: false,
  exitPlan: false,
  legend: null,
  facts: [],
  lead: [],
  ...of,
})
/** 글자마다 6px 인 가짜 글꼴. */
const measure = (text: string) => Array.from(text).length * 6
const sign = (text: string) => ({ text, strong: false })

describe('지도 빗금(hatchLines)', () => {
  it('정지 중은 `/` 로, 판정은 `\\\\` 로 기울고 상자를 고르게 덮는다', () => {
    const box = { left: 10, top: 20, w: 30, h: 12 }
    for (const big of [false, true]) {
      const stop = hatchLines(box, '/', big)
      const judged = hatchLines(box, '\\', big)
      expect(stop.length).toBeGreaterThan(5)
      expect(judged).toHaveLength(stop.length)
      // 화면 y 는 아래로 — 오른쪽으로 갈 때 위로 가면 `/`.
      for (const [x0, y0, x1, y1] of stop) expect([x1 > x0, y1 < y0]).toEqual([true, true])
      for (const [x0, y0, x1, y1] of judged) expect([x1 > x0, y1 > y0]).toEqual([true, true])
    }
    // 작은 지도가 더 촘촘하다.
    expect(hatchLines(box, '/', false).length).toBeGreaterThan(hatchLines(box, '/', true).length)
  })

  it('짧은 변이 4 px 미만인 상자에는 치지 않는다', () => {
    expect(hatchLines({ left: 0, top: 0, w: 30, h: MAP_HATCH_MIN_PX - 0.1 }, '/', false)).toEqual([])
    expect(hatchLines({ left: 0, top: 0, w: 30, h: MAP_HATCH_MIN_PX }, '/', false).length).toBeGreaterThan(0)
  })
})

describe('지도 빈 면의 테(bareFace)', () => {
  it('새 색 기준에서 판정이 없는 설비에만 얇은 테를 두른다 — 빈 면이 지도 바닥과 같은 색이다', () => {
    const live = { code: 'run' as const, name: '가동', lines: [], mark: '' }
    expect(bareFace({ live: true }, unit({}))).toBe(true)
    expect(bareFace({ live: true }, unit({ live }))).toBe(false)
    expect(bareFace({}, unit({}))).toBe(false)
  })
})

describe('큰 지도 표지 글(signBoxes)', () => {
  it('글은 상자 가운데에 서고, 폭이나 높이가 모자라면 없다', () => {
    const scene = { units: [unit({ sign: sign('−10일') })] }
    const [box] = signBoxes(scene, 10, measure, [])
    expect(box).toMatchObject({ text: '−10일', x: 40, y: 30, w: 24, h: MAP_LABEL_PX })
    // 글 폭 24 에 양옆 1 px 씩이 상자 폭에 들어야 한다.
    const wide = (w: number) => signBoxes({ units: [unit({ sign: sign('−10일'), rect: { x: 0, y: 0, w, h: 4 } })] }, 10, measure, [])
    expect([wide(2.6).length, wide(2.59).length]).toEqual([1, 0])
    expect(signBoxes({ units: [unit({ sign: sign('−1'), rect: { x: 0, y: 0, w: 6, h: 1.2 } })] }, 10, measure, [])).toEqual([])
    expect(signBoxes({ units: [unit({})] }, 10, measure, [])).toEqual([])
  })

  it('이름이 그려진 상자는 이름 아래 줄에 들 때만 글이 선다', () => {
    const tall = { units: [unit({ sign: sign('고장') })] }
    const names = nameBoxes(tall, 12, measure)
    expect(names).toHaveLength(1)
    const [box] = signBoxes(tall, 12, measure, names)
    expect(box?.top ?? 0).toBeGreaterThanOrEqual((names[0]?.top ?? 0) + MAP_LABEL_PX)
    expect((box?.top ?? 0) + MAP_LABEL_PX).toBeLessThan(5 * 12)
    const flat = { units: [unit({ sign: sign('고장'), rect: { x: 1, y: 1, w: 6, h: 2 } })] }
    const flatNames = nameBoxes(flat, 12, measure)
    expect(flatNames).toHaveLength(1)
    expect(signBoxes(flat, 12, measure, flatNames)).toEqual([])
    expect(signBoxes(flat, 12, measure, [])).toHaveLength(1)
  })

  it('순회 번호는 표지 글자리를 피해 숨는다', () => {
    const scene = { units: [unit({ sign: sign('고장'), rect: { x: 0, y: 0, w: 3, h: 2 } })] }
    const texts = signBoxes(scene, 10, measure, [])
    expect(texts).toHaveLength(1)
    const dot = { mark: { id: 'DEMO-EQ-1', n: 3, current: false }, x: 10, y: 10, r: 9, short: 20 }
    expect(tourDots([dot], [])).toHaveLength(1)
    expect(tourDots([dot], texts)).toEqual([])
  })
})

describe('큰 지도 덧표시(markDots)', () => {
  it('오른쪽 위에서 왼쪽으로 「!」 · 「II」 차례로 상자 안에 선다', () => {
    const rect = { x: 1, y: 1, w: 6, h: 4 }
    const dots = markDots({ units: [unit({ rect, marks: ['stopped', 'delay', 'offline', 'flag'] })] }, 10, [])
    expect(dots.map((dot) => dot.kind)).toEqual(['flag', 'offline'])
    expect(dots[0]?.x ?? 0).toBeGreaterThan((dots[1]?.x ?? 0) + (dots[1]?.r ?? 0) * 2)
    for (const dot of dots) {
      expect(dot.r).toBe(7)
      expect([dot.x - dot.r >= 10, dot.x + dot.r <= 70, dot.y - dot.r >= 10, dot.y + dot.r <= 50]).toEqual([true, true, true, true])
    }
  })

  it('상자가 작으면 줄어들다 숨고, 글과 겹치는 덧표시는 빠진다', () => {
    const small = unit({ rect: { x: 0, y: 0, w: 1.5, h: 1.2 }, marks: ['flag'] })
    expect(markDots({ units: [small] }, 10, [])[0]?.r).toBeCloseTo(3.6)
    expect(markDots({ units: [small] }, 8, [])).toEqual([])
    const tight = unit({ rect: { x: 0, y: 0, w: 3.7, h: 2 }, marks: ['flag'], sign: sign('상태글') })
    const texts = signBoxes({ units: [tight] }, 10, measure, [])
    expect(texts).toHaveLength(1)
    expect(markDots({ units: [tight] }, 10, [])).toHaveLength(1)
    expect(markDots({ units: [tight] }, 10, texts)).toEqual([])
  })
})
