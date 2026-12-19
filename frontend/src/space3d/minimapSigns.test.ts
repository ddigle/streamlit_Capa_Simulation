// Purpose: 지도의 빗금 · 흐림 · 표지 글 · 덧표시 · 굵은 테 시험 — 자리 셈(기운 쪽 · 작은 상자에서 숨김 · 이름 아래 줄 · 글과 겹치는 덧표시 빠짐 · 순회 번호에 자리를 내줌)과, 부른 일을 적는 가짜 그림판으로 본 실제 그림(큰 지도 개선 카드 핀은 분류 색 동그라미만 — 글자 없음).
import { cleanup, render } from '@testing-library/react'
import { createElement } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { bareFace, BigMap, bigMapSize, hatchLines, MAP_HATCH_MIN_PX, MAP_LABEL_PX, MAP_PIN_R_PX, MAP_RING_MIN_PX, markDots, Minimap, nameBoxes, signBoxes, strongRing, type MapPin } from './Minimap.tsx'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { PIN_M } from './dims.ts'
import { DEMO_FLOORS, DEMO_IDS, demoFloorPaintData } from './fixtures.ts'
import { buildScene } from './scene.ts'
import type { TourMark } from './tour.ts'
import type { FloorScene, UnitBox } from './types.ts'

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

  it('상태 낱말은 좁은 상자에서 함께 숨고(짧은 「?」 만 남아 「고장」 보다 튀지 않음) 수는 저마다 제 폭으로 가른다', () => {
    const pair = (texts: string[], w: number) => {
      const units = texts.map((text, i) => unit({ id: text, sign: sign(text), rect: { x: i * 20, y: 0, w, h: 4 } }))
      return signBoxes({ units }, 10, measure, []).map((box) => box.text)
    }
    const need = (text: string) => (measure(text) + 2) / 10
    expect(pair(['고장고장', '?'], need('고장고장'))).toEqual(['고장고장', '?'])
    expect(pair(['고장고장', '?'], need('고장고장') - 0.01)).toEqual([])
    // 유난히 긴 일수 하나가 층의 나머지 일수를 지우지 않는다.
    expect(pair(['−121일', '−10일'], need('−121일') - 0.01)).toEqual(['−10일'])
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

  it('순회 번호가 찍힌 자리에서는 표지 글이 상자 안에서 비키고, 비킬 자리가 없으면 글이 빠진다', () => {
    const at = (w: number, h: number, text: string, dots: { x: number; y: number; r: number }[]) => signBoxes({ units: [unit({ sign: sign(text), rect: { x: 0, y: 0, w, h } })] }, 10, measure, [], dots)
    const dot = { x: 0, y: 0, r: 9 }
    const gap = (box: { left: number; top: number } | undefined, of = dot) => Math.hypot(Math.max(0, (box?.left ?? 0) - of.x), Math.max(0, (box?.top ?? 0) - of.y))
    // 넉넉한 상자는 가운데 그대로다.
    expect(at(6, 4, '고장', [dot])).toEqual(at(6, 4, '고장', []))
    // 왼쪽 위 번호에 닿는 작은 상자는 번호에서 벗어난 자리로 가되 상자 안이다.
    const [plain] = at(2.4, 1.7, '고장', [])
    const [moved] = at(2.4, 1.7, '고장', [dot])
    expect(gap(plain)).toBeLessThan(dot.r)
    expect(gap(moved)).toBeGreaterThanOrEqual(dot.r)
    expect([(moved?.left ?? -1) >= 0, (moved?.left ?? 99) + (moved?.w ?? 0) <= 24, (moved?.top ?? -1) >= 0, (moved?.top ?? 99) + MAP_LABEL_PX <= 17]).toEqual([true, true, true, true])
    // 글이 상자를 꽉 채우면 빠진다 — 번호는 남는다.
    expect(at(2.7, 1.7, '−14%', [dot])).toEqual([])
    // 이웃 설비의 번호가 오른쪽 위 모서리에 걸쳐도 같다.
    const right = { x: 25, y: 0, r: 9 }
    const [left] = at(2.4, 1.7, '고장', [right])
    expect(Math.hypot(right.x - (left?.left ?? 0) - (left?.w ?? 0), left?.top ?? 0)).toBeGreaterThanOrEqual(right.r)
    // 이름 아래 줄에 선 글은 위로 올라가 이름과 겹치지 않는다.
    const tall = { units: [unit({ sign: sign('고장') })] }
    const names = nameBoxes(tall, 12, measure)
    for (const box of signBoxes(tall, 12, measure, names, [{ x: 42, y: 45, r: 9 }])) expect(box.top).toBeGreaterThanOrEqual((names[0]?.top ?? 0) + MAP_LABEL_PX)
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

  it('순회 번호에 닿는 덧표시만 빠진다 — 왼쪽 「II」 가 먼저 빠지고 오른쪽 「!」 는 남는다', () => {
    const small = { units: [unit({ rect: { x: 0, y: 0, w: 2.9, h: 1.9 }, marks: ['offline', 'flag'] })] }
    expect(markDots(small, 10, []).map((dot) => dot.kind)).toEqual(['flag', 'offline'])
    expect(markDots(small, 10, [], [{ x: 0, y: 0, r: 9 }]).map((dot) => dot.kind)).toEqual(['flag'])
    // 오른쪽 이웃 설비의 번호가 덮으면 「!」 도 빠진다.
    expect(markDots(small, 10, [], [{ x: 0, y: 0, r: 9 }, { x: 33, y: 0, r: 9 }])).toEqual([])
  })
})

describe('굵은 테(strongRing)', () => {
  const rect = { x: 0, y: 0, w: 3, h: 2 }
  const strong = { text: '−14%', strong: true }

  it('들여다볼 설비 · 임박에만 상자 바깥으로 두르고, 이미 선 테가 있으면 그 바깥이다', () => {
    const plain = strongRing(unit({ rect, sign: strong }), 10)
    expect(plain?.from).toBe(0)
    expect(plain?.width).toBeGreaterThanOrEqual(1.5)
    expect(strongRing(unit({ rect, sign: strong, exitPlan: true }), 10)?.from).toBe(2)
    expect(strongRing(unit({ rect, sign: strong, pre: true }), 10)?.from).toBeGreaterThan(1)
    expect(strongRing(unit({ rect, sign: sign('−14%') }), 10)).toBeNull()
    expect(strongRing(unit({ rect }), 10)).toBeNull()
  })

  it('글이 숨는 작은 상자에도 서고, 다른 테를 접는 크기에서 함께 접힌다', () => {
    const small = unit({ rect: { x: 0, y: 0, w: 4, h: 2 }, sign: strong })
    expect(signBoxes({ units: [small] }, 5, measure, [])).toEqual([])
    expect(strongRing(small, 5)?.width).toBe(1.5)
    expect(strongRing(small, (MAP_RING_MIN_PX - 0.1) / 2)).toBeNull()
  })
})

/** 부른 일 하나 — 이름 · 값 · 그때의 칠 · 선 색 · 불투명도. */
type Act = { op: string; args: unknown[]; fill: unknown; stroke: unknown; alpha: number; width: number }

/** 부른 일을 캔버스마다 적는 가짜 그림판 — 색은 토큰 변수 이름 그대로 읽히게 한다(글자 폭은 부르는 쪽이 정한다). */
function pads(measureText: (text: string) => number): Map<HTMLCanvasElement, Act[]> {
  const logs = new Map<HTMLCanvasElement, Act[]>()
  vi.spyOn(window, 'getComputedStyle').mockImplementation((() => ({ getPropertyValue: (name: string) => (name.endsWith('dim-opacity') ? '0.4' : name) })) as unknown as typeof window.getComputedStyle)
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation(function (this: HTMLCanvasElement) {
    const log: Act[] = logs.get(this) ?? []
    logs.set(this, log)
    const state: Record<string, unknown> = { fillStyle: '', strokeStyle: '', globalAlpha: 1, lineWidth: 1 }
    const held: Record<string, unknown>[] = []
    return new Proxy(state, {
      set: (target, name, value) => Reflect.set(target, name, value),
      get: (target, name) => {
        const op = String(name)
        if (op in target) return target[op]
        if (op === 'measureText') return (text: string) => ({ width: measureText(text) })
        return (...args: unknown[]) => {
          if (op === 'save') held.push({ ...target })
          if (op === 'restore') Object.assign(target, held.pop())
          if (op === 'clearRect') log.length = 0
          log.push({ op, args, fill: target['fillStyle'], stroke: target['strokeStyle'], alpha: Number(target['globalAlpha']), width: Number(target['lineWidth']) })
        }
      },
    }) as unknown as CanvasRenderingContext2D
  } as unknown as HTMLCanvasElement['getContext'])
  return logs
}

describe('지도에 실제로 그린 것', () => {
  afterEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })
  const scene = buildScene({ data: demoFloorPaintData(), floors: DEMO_FLOORS })
  const find = (id: string) => {
    const found = scene.units.find((item) => item.id === id)
    if (!found) throw new Error(`${id} 없음`)
    return found
  }
  const base = (of: FloorScene) => ({ scene: of, theme: 'light' as const, label: '지도', drawRef: { current: null }, poseRef: { current: { x: 1, y: 1, yaw: 0, pitch: 0 } }, onPick: () => undefined })
  const room = { w: 0, h: 0, top: 0, bottom: 0 }
  const fit = bigMapSize(scene.size, room)
  /** 큰 지도를 그리고 캔버스마다 적힌 일을 모은다(이름은 안 들고 표지 글은 드는 글꼴). */
  const big = (tour?: readonly TourMark[], at: typeof room = room) => {
    const logs = pads((text) => (text.startsWith('DEMO') ? 4000 : text.length * 6))
    const held = { ...base(scene), room: at, onClose: () => undefined }
    const view = render(createElement(BigMap, { ...held, tour }))
    return { view, acts: () => [...logs.values()].flat(), turn: (next: readonly TourMark[]) => view.rerender(createElement(BigMap, { ...held, tour: next })) }
  }
  /** 그 설비 상자에 친 빗금 — 상자를 자른 뒤 그은 선. */
  const hatchAt = (acts: readonly Act[], of: UnitBox, scale: number) => {
    const at = acts.findIndex((act, i) => act.op === 'rect' && acts[i + 1]?.op === 'clip' && Math.abs(Number(act.args[0]) - of.rect.x * scale) < 0.01 && Math.abs(Number(act.args[1]) - of.rect.y * scale) < 0.01)
    return at < 0 ? null : (acts.slice(at).find((act) => act.op === 'stroke') ?? null)
  }
  const faceOf = (acts: readonly Act[], of: UnitBox, scale: number) => acts.find((act) => act.op === 'fillRect' && act.fill === of.fill && Math.abs(Number(act.args[0]) - of.rect.x * scale) < 0.01 && Math.abs(Number(act.args[1]) - of.rect.y * scale) < 0.01)

  it('두 지도 모두 판정 · 정지 빗금을 글자색으로 치고, 단축 없는 설비의 면을 흐리게 칠한다', () => {
    const little = (() => {
      const logs = pads((text) => text.length * 6)
      render(createElement(Minimap, base(scene)))
      return [...logs.values()].flat()
    })()
    const small = Math.min(200 / scene.size.w, 140 / scene.size.h)
    cleanup()
    vi.restoreAllMocks()
    for (const [acts, scale] of [[little, small], [big().acts(), fit.scale]] as const) {
      for (const id of [DEMO_IDS.liveUnknown, DEMO_IDS.liveMixed, DEMO_IDS.liveNone]) expect(hatchAt(acts, find(id), scale)?.stroke).toBe(find(id).ink)
      expect(hatchAt(acts, find(DEMO_IDS.liveDown), scale)).toBeNull()
      expect(faceOf(acts, find(DEMO_IDS.dimUnit), scale)?.alpha).toBeCloseTo(0.4)
      expect(faceOf(acts, find(DEMO_IDS.liveDown), scale)?.alpha).toBe(1)
    }
  })

  it('큰 지도에 표지 글 · 덧표시가 서고, 들여다볼 설비와 임박은 바탕색 위에 굵은 테를 두른다', () => {
    const acts = big().acts()
    const words = acts.filter((act) => act.op === 'fillText').map((act) => String(act.args[0]))
    for (const word of ['고장', '?', '−14%', '−10일', '!']) expect(words).toContain(word)
    // 테의 안쪽 끝이 상자 변이다(상자 안을 가리지 않는다). 바로 앞에 바탕색 한 겹이 먼저 깔린다.
    const rings = acts.filter((act) => act.op === 'strokeRect' && act.stroke === '--capa-space-short-imminent')
    expect(rings).toHaveLength(scene.units.filter((item) => item.sign?.strong).length)
    expect(rings.length).toBeGreaterThanOrEqual(3)
    const watch = find(DEMO_IDS.liveWatch)
    const ring = rings.find((act) => Math.abs(Number(act.args[1]) + act.width / 2 - watch.rect.y * fit.scale) < 0.01 && Math.abs(Number(act.args[0]) + act.width / 2 - watch.rect.x * fit.scale) < 0.01)
    if (!ring) throw new Error('들여다볼 설비의 테 없음')
    const under = acts[acts.indexOf(ring) - 1]
    expect([under?.op, under?.stroke, under?.args]).toEqual(['strokeRect', '--capa-surface', ring.args])
    expect(under?.width ?? 0).toBeGreaterThan(ring.width)
  })

  it('순회 번호는 표지가 있는 설비에도 모두 찍히고, 차례가 바뀌면 표지 층을 다시 그려도 글이 두 벌이 되지 않는다', () => {
    const ids = [DEMO_IDS.liveDown, DEMO_IDS.liveUnknown, DEMO_IDS.liveWatch, DEMO_IDS.markedUnit]
    const tour = (at: number): TourMark[] => ids.map((id, index) => ({ id, n: index + 1, current: index === at }))
    // 상자가 글로 거의 차는 작은 칸이다.
    const { view, acts, turn } = big(tour(0), { ...room, w: 300, h: 220 })
    const plan = () => view.getByLabelText('지도', { selector: 'canvas' })
    /** 지금 차례로 칠한 번호. */
    const current = () => acts().filter((act) => act.op === 'fillText' && act.fill === '--capa-accent-text').map((act) => act.args[0])
    const count = (word: string) => acts().filter((act) => act.op === 'fillText' && act.args[0] === word).length
    expect(plan().dataset['tourDots']).toBe('1,2,3,4')
    expect([count('고장'), count('−14%'), count('1')]).toEqual([1, 1, 1])
    expect(current()).toEqual(['1'])
    turn(tour(2))
    expect(current()).toEqual(['3'])
    expect(plan().dataset['tourDots']).toBe('1,2,3,4')
    expect([count('고장'), count('−14%')]).toEqual([1, 1])
  })

  it('큰 지도 개선 카드 핀은 분류 색 동그라미(진행 중 빈 · 완료 찬)만 그리고 글자를 쓰지 않는다 — 분류 이름은 읽기 이름(label)이 맡는다', () => {
    const pins: MapPin[] = [
      { no: 1, base: { x: 3, y: 3 }, top: PIN_M, state: 'doing', color: 'blue', label: '1 DEMO 카드 1 · 진행 중 · 안전' },
      { no: 2, base: { x: 9, y: 3 }, top: PIN_M, state: 'done', color: 'green', label: '2 DEMO 카드 2 · 완료 · 5S' },
      { no: 3, base: { x: 15, y: 3 }, top: PIN_M, state: 'done', color: '', label: '3 DEMO 카드 3 · 완료' },
    ]
    const draw = (with_: readonly MapPin[] | undefined) => {
      const logs = pads((text) => text.length * 6)
      render(createElement(BigMap, { ...base(scene), room, onClose: () => undefined, pins: with_ }))
      const acts = [...logs.values()].flat()
      cleanup()
      vi.restoreAllMocks()
      return acts
    }
    const plain = draw(undefined)
    const marked = draw(pins)
    const words = (acts: readonly Act[]) => acts.filter((act) => act.op === 'fillText' || act.op === 'strokeText').map((act) => String(act.args[0]))
    // 핀을 얹어도 쓰는 글은 같다 — 핀은 글자를 더하지 않는다.
    expect(words(marked)).toEqual(words(plain))
    const heads = marked.filter((act) => act.op === 'arc' && act.args[2] === MAP_PIN_R_PX)
    expect(heads.map((act) => [act.args[0], act.args[1]])).toEqual(pins.map((pin) => [pin.base.x * fit.scale, pin.base.y * fit.scale]))
    // 머리마다 동그라미 뒤 칠 · 테 — 진행 중은 겉면 바탕 · 분류 색 테, 완료는 분류 색으로 참, 분류 없음은 흐린 글자색.
    const paintOf = (head: Act) => {
      const after = marked.slice(marked.indexOf(head) + 1)
      return [after.find((act) => act.op === 'fill')?.fill, after.find((act) => act.op === 'stroke')?.stroke]
    }
    const blue = t.SPACE_MARK_TEXT_COLORS.blue
    const green = t.SPACE_MARK_TEXT_COLORS.green
    expect(heads.map(paintOf)).toEqual([
      [t.SURFACE, blue],
      [green, green],
      [t.TEXT_MUTED, t.TEXT_MUTED],
    ])
  })
})
