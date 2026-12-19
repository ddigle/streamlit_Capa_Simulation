// Purpose: 시험 — 3D 개선 카드 핀 겹(renderer.ts buildPins · PinShelf · projectPins · pins.ts pinPaint): 머리 칠 · 칸 짜임 · 머리에 글자 없음(분류는 색만) · 기하 하나 · 줄 하나 · 깊이 시험(걷기 켬 · 둘러보기 끔) · 다시 지어도 남음 · 풀기 · 화면 자리(WebGL 없이 — 캔버스는 가짜).
import * as THREE from 'three'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { PIN_FOOT_M, PIN_M } from './dims.ts'
import { pinHex, pinPaint } from './pins.ts'
import { buildPins, PIN_LINE_ORDER, PIN_ORDER, PinShelf, pinCellUv, planPinCells, projectPins, type PinLayer } from './renderer.ts'
import type { ViewerPin } from './types.ts'

const light = TOKENS.palettes.light
const dark = TOKENS.palettes.dark

function pin(no: number, over: Partial<ViewerPin> = {}): ViewerPin {
  return { no, base: { x: no * 2, y: 3 }, top: PIN_M, state: 'doing', color: 'blue', ...over }
}

const viewHalf = () => ({ value: new THREE.Vector2(400, 300) })

function must<T>(value: T | null | undefined): T {
  if (value === null || value === undefined) throw new Error('값이 없다')
  return value
}

/** 머리 그림판에 부른 그리기 이름(차례대로). */
let drawn: string[] = []

beforeEach(() => {
  // 머리 그림판 캔버스를 흉내 낸다 — 그리기는 이름만 적는다.
  drawn = []
  const pad = new Proxy({} as Record<string, unknown>, {
    get: (held, name) =>
      name === 'measureText' ? () => ({ width: 10 }) : (held[String(name)] ?? ((..._args: unknown[]) => void drawn.push(String(name)))),
    set: (held, name, value) => Reflect.set(held, name, value),
  })
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation((() => pad) as unknown as HTMLCanvasElement['getContext'])
})
afterEach(() => void vi.restoreAllMocks())

describe('핀 머리 칠', () => {
  it('색 열쇠는 그 테마의 표지 글 색, #RRGGBB 는 그대로, 모르는 열쇠 · 빈 글은 분류 없음(빈 글)', () => {
    expect(pinHex('blue', 'light')).toBe(light.SPACE_MARK_TEXT_COLORS.blue)
    expect(pinHex('blue', 'dark')).toBe(dark.SPACE_MARK_TEXT_COLORS.blue)
    // #rrggbb 는 대문자로 그대로(테마를 타지 않음).
    const given = dark.SPACE_MARK_TEXT_COLORS.green
    expect(pinHex(given.toLowerCase(), 'light')).toBe(given.toUpperCase())
    expect(pinHex('toString', 'light')).toBe('')
    expect(pinHex('', 'light')).toBe('')
  })

  it('진행 중은 빈 머리(바탕 겉면 · 테 분류 색), 완료는 찬 머리(바탕 · 테 분류 색), 분류가 없으면 흐린 글자색', () => {
    const tone = light.SPACE_MARK_TEXT_COLORS.rose
    expect(pinPaint({ state: 'doing', color: 'rose' }, 'light')).toEqual({ ring: tone, fill: light.SURFACE })
    expect(pinPaint({ state: 'done', color: 'rose' }, 'light')).toEqual({ ring: tone, fill: tone })
    expect(pinPaint({ state: 'done', color: '' }, 'dark')).toEqual({ ring: dark.TEXT_MUTED, fill: dark.TEXT_MUTED })
  })

  it('같은 칠의 핀은 한 칸을 나누고, 상태 · 색이 다르면 칸이 갈린다 — 칸은 칠뿐이다(분류 글자 없음)', () => {
    const plan = planPinCells([pin(1), pin(2), pin(3, { state: 'done' }), pin(4, { color: 'green' }), pin(5)], 'light')
    expect(plan.cells).toHaveLength(3)
    expect(plan.of).toEqual([0, 0, 1, 2, 0])
    expect(plan.cells[1]).toEqual({ ring: light.SPACE_MARK_TEXT_COLORS.blue, fill: light.SPACE_MARK_TEXT_COLORS.blue })
  })

  it('머리 그림판은 동그라미(바탕 · 테)만 그리고 글자를 쓰지 않는다 — 분류는 색만(화면 핀)', () => {
    must(buildPins([pin(1), pin(2, { state: 'done' }), pin(3, { color: 'green' })], 'light', 'walk', viewHalf(), 1))
    expect(drawn.filter((name) => name === 'arc')).toHaveLength(3)
    expect(drawn.filter((name) => name === 'fill')).toHaveLength(3)
    expect(drawn.filter((name) => name === 'stroke')).toHaveLength(3)
    expect(drawn).not.toContain('fillText')
    expect(drawn).not.toContain('strokeText')
  })

  it('칸 UV 는 한 줄 여덟 칸 · 높이는 두 제곱', () => {
    expect(pinCellUv(0, 1)).toEqual({ u0: 0, u1: 1 / 8, v0: 0, v1: 1 })
    const ninth = pinCellUv(8, 9)
    expect(ninth.u0).toBe(0)
    expect(ninth.v1).toBeCloseTo(1 - 64 / 128, 9)
    expect(ninth.v0).toBeCloseTo(0, 9)
  })
})

describe('핀 겹 짓기', () => {
  it('핀이 없으면 겹이 없다', () => {
    expect(buildPins([], 'light', 'walk', viewHalf(), 1)).toBeNull()
  })

  it('머리는 기하 하나(핀마다 네 꼭짓점이 머리 점 하나에) · 줄은 LineSegments 하나(바닥 위 → 머리)', () => {
    const layer = must(buildPins([pin(1), pin(2, { state: 'done' }), pin(3)], 'light', 'walk', viewHalf(), 1))
    const meshes: THREE.Mesh[] = []
    const lines: THREE.LineSegments[] = []
    layer.root.traverse((node) => {
      if (node instanceof THREE.LineSegments) lines.push(node)
      else if (node instanceof THREE.Mesh) meshes.push(node)
    })
    expect(meshes).toEqual([layer.head])
    expect(lines).toEqual([layer.line])
    const head = layer.head.geometry
    expect(head.getAttribute('position').count).toBe(12)
    expect(head.getAttribute('pinCorner').count).toBe(12)
    expect(must(head.getIndex()).count).toBe(18)
    const at = head.getAttribute('position')
    for (let i = 0; i < 4; i += 1) {
      expect([at.getX(i), at.getZ(i)]).toEqual([2, 3])
      expect(at.getY(i)).toBeCloseTo(PIN_M, 5)
    }
    const line = layer.line.geometry.getAttribute('position')
    expect(line.count).toBe(6)
    expect(line.getY(0)).toBeCloseTo(PIN_FOOT_M, 5)
    expect(line.getY(1)).toBeCloseTo(PIN_M, 5)
    expect([line.getX(2), line.getZ(2)]).toEqual([4, 3])
    expect(layer.head.renderOrder).toBe(PIN_ORDER)
    expect(layer.head.frustumCulled).toBe(false)
  })

  it('머리 깊이 시험은 걷기만 켜고 둘러보기는 끈다 — 줄은 늘 켠다', () => {
    const walk = must(buildPins([pin(1)], 'light', 'walk', viewHalf(), 1))
    const orbit = must(buildPins([pin(1)], 'light', 'orbit', viewHalf(), 1))
    expect((walk.head.material as THREE.Material).depthTest).toBe(true)
    expect((orbit.head.material as THREE.Material).depthTest).toBe(false)
    expect((orbit.line.material as THREE.Material).depthTest).toBe(true)
    expect((orbit.head.material as THREE.Material).depthWrite).toBe(false)
  })

  it('줄은 깊이를 쓰지 않고 머리 앞 차례에 그린다 — 걷기에서 머리가 제 줄에 가리지 않는다', () => {
    for (const mode of ['walk', 'orbit'] as const) {
      const layer = must(buildPins([pin(1)], 'light', mode, viewHalf(), 1))
      const lineMat = layer.line.material as THREE.Material
      expect([lineMat.depthTest, lineMat.depthWrite, lineMat.transparent]).toEqual([true, false, true])
      expect(layer.line.renderOrder).toBe(PIN_LINE_ORDER)
      expect(layer.line.renderOrder).toBeLessThan(layer.head.renderOrder)
    }
  })

  it('줄 색은 머리 테 색(분류 색 — 테마를 따른다)', () => {
    const color = (layer: PinLayer) => {
      const tone = layer.line.geometry.getAttribute('color')
      return `#${new THREE.Color(tone.getX(0), tone.getY(0), tone.getZ(0)).getHexString()}`.toUpperCase()
    }
    expect(color(must(buildPins([pin(1)], 'light', 'walk', viewHalf(), 1)))).toBe(light.SPACE_MARK_TEXT_COLORS.blue)
    expect(color(must(buildPins([pin(1)], 'dark', 'walk', viewHalf(), 1)))).toBe(dark.SPACE_MARK_TEXT_COLORS.blue)
  })

  it('겹이 만든 기하 · 재료 · 그림은 disposables 로 모두 풀린다', () => {
    const layer = must(buildPins([pin(1), pin(2)], 'light', 'walk', viewHalf(), 1))
    const made = new Set<{ dispose(): void }>([
      layer.head.geometry,
      layer.head.material as THREE.Material,
      must((layer.head.material as THREE.MeshBasicMaterial).map),
      layer.line.geometry,
      layer.line.material as THREE.Material,
    ])
    expect(new Set(layer.disposables)).toEqual(made)
  })
})

describe('핀 선반 — 다시 지어도 남음 · 풀기 · 보는 법', () => {
  function layerOf(root: THREE.Object3D): THREE.Object3D | undefined {
    return root.children.find((child) => child.name === 'improve-pins')
  }

  it('얹은 핀은 새 뿌리(다시 지은 장면)에 다시 얹히고 옛 겹은 풀린다', () => {
    const shelf = new PinShelf(viewHalf(), 1)
    const first = new THREE.Group()
    shelf.attach(first, 'light', 'walk')
    shelf.set([pin(1), pin(2)], 'light', 'walk')
    const old = must(shelf.layer)
    expect(layerOf(first)).toBe(old.root)
    let freed = 0
    for (const item of old.disposables) (item as unknown as THREE.EventDispatcher<{ dispose: object }>).addEventListener('dispose', () => void (freed += 1))
    shelf.attach(null, 'light', 'walk')
    expect(layerOf(first)).toBeUndefined()
    expect(freed).toBe(old.disposables.length)
    const second = new THREE.Group()
    shelf.attach(second, 'dark', 'walk')
    expect(layerOf(second)).toBe(must(shelf.layer).root)
    expect(must(shelf.layer).head.geometry.getAttribute('position').count).toBe(8)
  })

  it('빈 배열이면 겹을 걷고, 보는 법을 바꾸면 머리 깊이 시험만 고친다', () => {
    const shelf = new PinShelf(viewHalf(), 1)
    const root = new THREE.Group()
    shelf.attach(root, 'light', 'walk')
    shelf.set([pin(1)], 'light', 'walk')
    const layer = must(shelf.layer)
    shelf.setMode('orbit')
    expect(shelf.layer).toBe(layer)
    expect((layer.head.material as THREE.Material).depthTest).toBe(false)
    shelf.setMode('walk')
    expect((layer.head.material as THREE.Material).depthTest).toBe(true)
    shelf.set([], 'light', 'walk')
    expect(shelf.layer).toBeNull()
    expect(layerOf(root)).toBeUndefined()
  })

  it('뿌리가 없을 때 받은 핀은 쥐었다가 뿌리가 서면 얹는다', () => {
    const shelf = new PinShelf(viewHalf(), 1)
    shelf.set([pin(1)], 'light', 'orbit')
    expect(shelf.layer).toBeNull()
    const root = new THREE.Group()
    shelf.attach(root, 'light', 'orbit')
    expect((must(shelf.layer).head.material as THREE.Material).depthTest).toBe(false)
  })
})

describe('핀 화면 자리', () => {
  it('카메라 앞 핀은 화면 안 · 거리를 싣고, 카메라 뒤 핀은 hidden', () => {
    const camera = new THREE.PerspectiveCamera(60, 800 / 600, 0.05, 300)
    camera.position.set(2, PIN_M, 13)
    camera.lookAt(2, PIN_M, 3)
    camera.updateMatrixWorld(true)
    const [front, back] = projectPins([pin(1), pin(2, { base: { x: 2, y: 20 } })], camera, 800, 600)
    expect(front).toMatchObject({ no: 1, hidden: false })
    expect(must(front).sx).toBeCloseTo(400, 3)
    expect(must(front).sy).toBeCloseTo(300, 3)
    expect(must(front).depth).toBeCloseTo(10, 6)
    expect(back).toMatchObject({ no: 2, hidden: true })
  })
})
