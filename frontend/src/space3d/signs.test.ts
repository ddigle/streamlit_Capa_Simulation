// Purpose: 설비 표지 시험 — 글자판 짜임(같은 꼴 한 칸 · 덧표시와 글의 차례 · 칸 사이 틈 · 넘치면 반으로) · 화면 크기와 자리(윗면 안 · 작으면 숨김 · 좁으면 글만 · 돌려 봐도 이름판 위) · 걷기 옆면 판 자리 · 표지가 없으면 묶음 없음(WebGL 없이).
import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { ORBIT_FOV_DEG, ORBIT_PITCH_RAD, ORBIT_START_AZ, ORBIT_TARGET_M, PLINTH_M, SIGN_FIT, SIGN_HIDE_PX, SIGN_LIFT, SIGN_MAX_PX, SIGN_MIN_PX, SIGN_PANEL_M, SIGN_WIDE_MIN_PX } from './dims.ts'
import { DEMO_FLOORS, DEMO_IDS, demoFloor1FData, demoFloorPaintData } from './fixtures.ts'
import { sidePlate, signPanel, signRatio, unitFaces, unitTopM } from './plates.ts'
import { placeOrbitCamera } from './renderer.ts'
import { buildScene } from './scene.ts'
import { CELL_GAP, planSigns, plateLayout, plateRise, signBox, signGeometry, signMaterial, signShape } from './signs.ts'
import type { UnitBox, Vec2 } from './types.ts'

const t = TOKENS.palettes.light
type SignUnit = Pick<UnitBox, 'marks' | 'sign' | 'fill' | 'ink'>
const unit = (of: Partial<SignUnit>): SignUnit => ({ marks: [], sign: null, fill: t.SPACE_SHORT_FILLS.s, ink: t.SPACE_SHORT_INKS.s, ...of })
const sign = (text: string, strong = false) => ({ text, strong })
/** 글자마다 24px 인 가짜 글꼴. */
const measure = (text: string) => Array.from(text).length * 24

describe('표지 글자판 짜임', () => {
  it('같은 꼴은 설비가 여럿이어도 글자판 한 칸이고, 색 · 굵은 테가 다르면 다른 칸이다', () => {
    const plan = planSigns([unit({ sign: sign('고장') }), unit({ sign: sign('고장') }), unit({ sign: sign('고장', true) }), unit({ sign: sign('고장'), fill: t.SPACE_SHORT_FILLS.m }), unit({})], measure)
    expect(plan?.of).toEqual([0, 0, 1, 2, null])
    expect(plan?.cells).toHaveLength(3)
    // 글 없는 덧표시는 면 색과 상관없이 같은 그림이라 한 칸이다.
    const marks = planSigns([unit({ marks: ['flag'] }), unit({ marks: ['flag'], fill: t.SPACE_SHORT_FILLS.m })], measure)
    expect(marks?.of).toEqual([0, 0])
  })

  it('덧표시는 「II」 · 「!」 · 글 차례로 서고, 정지 중 · 지연 · 보관은 표지로 달지 않는다', () => {
    const plan = planSigns([unit({ marks: ['stopped', 'delay', 'storage', 'offline', 'flag'], sign: sign('−10일') }), unit({ marks: ['flag', 'offline'] })], measure)
    expect(plan?.cells.map((cell) => [cell.marks, cell.text])).toEqual([
      [['offline', 'flag'], '−10일'],
      [['offline', 'flag'], ''],
    ])
    const cell = plan?.cells[0]
    if (!plan || !cell) throw new Error('칸 없음')
    const shape = signShape(plan, cell)
    // 글은 덧표시 둘의 오른쪽에서 시작해 칸 끝에 닿는다.
    expect(shape.textU).toBeGreaterThan(shape.uv.u0 + (shape.uv.u1 - shape.uv.u0) * 0.4)
    expect(shape.textRatio).toBeLessThan(shape.ratio)
    expect(shape.textRatio).toBeGreaterThan(1)
  })

  it('표지가 하나도 없으면 글자판도 묶음도 만들지 않는다', () => {
    expect(planSigns([], measure)).toBeNull()
    expect(planSigns([unit({}), unit({ marks: ['stopped'] }), unit({ marks: ['delay', 'storage'] })], measure)).toBeNull()
  })

  it('표지 판의 비 어림은 글자판과 같은 칸 치수를 쓴다 — 같은 글 폭이면 같은 비이고, 표지가 없으면 0 이다', () => {
    for (const one of [unit({ sign: sign('고장') }), unit({ marks: ['offline', 'flag'] }), unit({ marks: ['stopped', 'flag'], sign: sign('대기') })]) {
      const plan = planSigns([one], (text) => Array.from(text).length * 40)
      const cell = plan?.cells[0]
      if (!plan || !cell) throw new Error('칸 없음')
      expect(signRatio(one)).toBe(signShape(plan, cell).ratio)
    }
    expect(signRatio(unit({ sign: sign('−14%') }))).toBeLessThan(signRatio(unit({ sign: sign('−4주간') })))
    expect(signRatio(unit({ marks: ['stopped', 'delay'] }))).toBe(0)
  })

  it('칸은 왼쪽부터 놓여 서로 겹치지 않고, 글자판이 너무 길어지면 반으로 줄인다', () => {
    const few = planSigns(Array.from({ length: 30 }, (_, i) => unit({ sign: sign(`−${i}일`) })), measure)
    const many = planSigns(Array.from({ length: 400 }, (_, i) => unit({ sign: sign(`−${1000 + i}일`) })), measure)
    expect(few?.scale).toBe(1)
    expect(many?.scale).toBe(0.5)
    for (const plan of [few, many]) {
      if (!plan) throw new Error('글자판 없음')
      expect(Math.log2(plan.pageH) % 1).toBe(0)
      for (const [i, a] of plan.cells.entries()) {
        expect((a.x + a.w) * plan.scale).toBeLessThanOrEqual(plan.pageW)
        expect((a.y + 64) * plan.scale).toBeLessThanOrEqual(plan.pageH)
        for (const b of plan.cells.slice(i + 1)) expect(a.y === b.y && a.x < b.x + b.w && b.x < a.x + a.w).toBe(false)
      }
    }
  })

  it('칸은 옆 칸 · 아랫줄 칸과 틈을 두고 놓인다 — 굵은 테가 이웃 표지로 번지지 않는다', () => {
    const plan = planSigns(Array.from({ length: 60 }, (_, i) => unit({ sign: sign(`−${i}일`, true), marks: i % 2 ? ['flag'] : [] })), measure)
    const cells = plan?.cells ?? []
    const rows = [...new Set(cells.map((cell) => cell.y))]
    expect(rows.length).toBeGreaterThan(3)
    expect(CELL_GAP).toBeGreaterThanOrEqual(8)
    rows.slice(1).forEach((y, i) => expect(y - (rows[i] ?? 0)).toBe(64 + CELL_GAP))
    const gaps = cells.slice(1).flatMap((cell, i) => (cells[i]?.y === cell.y ? [cell.x - (cells[i]?.x ?? 0) - (cells[i]?.w ?? 0)] : []))
    expect(new Set(gaps)).toEqual(new Set([CELL_GAP]))
  })
})

describe('뜬 표지의 화면 크기(signBox)', () => {
  const ratio = 2.2

  it('표지는 윗면 먼 변 안쪽에 들고 높이가 두 끝 사이다', () => {
    for (const up of [20, 40, 90, 300]) {
      const box = signBox(up, 400, ratio, 0)
      expect(box.height).toBeGreaterThanOrEqual(SIGN_MIN_PX)
      expect(box.height).toBeLessThanOrEqual(SIGN_MAX_PX)
      expect(box.bottom + box.height).toBeLessThanOrEqual(up)
      expect(box.bottom).toBe(Math.max(up - SIGN_LIFT * box.height, -0.5 * box.height))
    }
  })

  it('윗면 폭이 좁거나 줄인 높이가 낮으면 숨긴다', () => {
    expect(signBox(40, SIGN_WIDE_MIN_PX - 0.1, 0.5, 0).height).toBe(0)
    expect(signBox(40, SIGN_WIDE_MIN_PX, 0.5, 0).height).toBeGreaterThan(0)
    // 폭에 맞추면 높이가 SIGN_HIDE_PX 아래로 줄어든다.
    expect(signBox(40, SIGN_HIDE_PX * 4 - 1, 4, 0).height).toBe(0)
    expect(signBox(40, SIGN_HIDE_PX * 4 + 1, 4, 0).height).toBeGreaterThan(SIGN_HIDE_PX)
    // 거의 누운 윗면도 그 높이에 맞춰 줄이다 숨긴다.
    expect(signBox(6, 400, 1, 0).height).toBeCloseTo(6 * SIGN_FIT)
    expect(signBox(4, 400, 1, 0).height).toBe(0)
  })

  it('긴 표지는 윗면 폭에 맞춰 줄고, 덧표시까지 들지 않으면 글만 남는다', () => {
    const long = signBox(60, 60, 3, 0)
    expect(long.height).toBe(20)
    expect(long.textOnly).toBe(false)
    const lone = signBox(60, 60, 4, 2.2)
    expect(lone.textOnly).toBe(true)
    expect(lone.height).toBeCloseTo(Math.min(SIGN_MAX_PX, 60 / 2.2))
    expect(lone.height * 2.2).toBeLessThanOrEqual(60 + 1e-9)
    // 다 들면 덧표시도 남는다.
    expect(signBox(60, 400, 4, 2.2).textOnly).toBe(false)
  })
})

describe('뜬 표지와 윗면 이름판', () => {
  /** 칸 반 크기(px). */
  const half = { x: 652, y: 390 }
  const rect = { x: 12, y: 18, w: 5, h: 3.4 }
  const top = unitTopM({ height: 2.4 })

  /** 둘러보기 카메라로 본 윗면 — signBox 가 받는 값(셰이더가 화면에서 재는 것과 같은 자리)과 이름판 네 귀퉁이. */
  function seen(az: number, el: number, dist: number) {
    const camera = new THREE.PerspectiveCamera(ORBIT_FOV_DEG, half.x / half.y, 0.1, 300)
    placeOrbitCamera(camera, { x: rect.x + rect.w / 2, y: ORBIT_TARGET_M, z: rect.y + rect.h / 2 }, { az, el, dist })
    camera.updateMatrixWorld(true)
    const px = (dx: number, dz: number): Vec2 => {
      const v = new THREE.Vector3(rect.x + rect.w / 2 + dx, top, rect.y + rect.h / 2 + dz).project(camera)
      return { x: v.x * half.x, y: v.y * half.y }
    }
    const mid = px(0, 0)
    const at = (dx: number, dz: number): Vec2 => ({ x: px(dx, dz).x - mid.x, y: px(dx, dz).y - mid.y })
    const corners = (w: number, h: number) => [at(-w / 2, -h / 2), at(-w / 2, h / 2), at(w / 2, h / 2), at(w / 2, -h / 2)]
    const [east, west, south, north] = [at(rect.w / 2, 0), at(-rect.w / 2, 0), at(0, rect.h / 2), at(0, -rect.h / 2)]
    const name = plateLayout(rect)
    return {
      up: Math.max(east.y, west.y, south.y, north.y),
      wide: Math.min(Math.max(Math.abs(east.x), Math.abs(south.x)), Math.max(Math.abs(west.x), Math.abs(north.x))) * 2,
      top: { plate: corners(name.w, name.h), far: Math.max(...corners(rect.w, rect.h).map((p) => p.y)) },
    }
  }
  /** 표지가 이름판에 파고든 깊이(px — 0 이면 닿지 않는다). */
  const sunk = (view: ReturnType<typeof seen>, ratio: number, avoid: boolean) => {
    const box = signBox(view.up, view.wide, ratio, 0, avoid ? view.top : null)
    return Math.max(0, plateRise(view.top.plate, (box.height * ratio) / 2) - box.bottom)
  }
  const around = Array.from({ length: 72 }, (_, i) => (i * Math.PI) / 36)

  it('이름이 읽히는 거리에서는 어느 쪽으로 돌려 봐도 표지가 이름판을 덮지 않는다', () => {
    // 표지 하나 · 글 하나 · 「II」 「!」 글 한 줄.
    for (const ratio of [1, 1.8, 3.7]) {
      for (const dist of [8, 12, 18]) for (const az of around) expect(sunk(seen(az, ORBIT_PITCH_RAD, dist), ratio, true)).toBeLessThan(2)
    }
    // 이름판을 보지 않고 자리를 잡으면 돌린 자세의 절반에서 덮는다.
    const blind = around.filter((az) => sunk(seen(az, ORBIT_PITCH_RAD, 18), 3.7, false) > 2)
    expect(blind.length).toBeGreaterThan(36)
  })

  it('처음 보는 쪽에서는 이름판을 피하느라 자리가 바뀌지 않고, 멀리서는 표지가 윗면 밖으로 나가지 않는다', () => {
    for (const dist of [12, 18, 24, 35]) {
      const view = seen(ORBIT_START_AZ, ORBIT_PITCH_RAD, dist)
      expect(signBox(view.up, view.wide, 1.8, 0, view.top)).toEqual(signBox(view.up, view.wide, 1.8, 0))
    }
    for (const az of around) {
      const view = seen(az, ORBIT_PITCH_RAD, 80)
      const [plain, box] = [signBox(view.up, view.wide, 1.8, 0), signBox(view.up, view.wide, 1.8, 0, view.top)]
      if (box.height === 0) continue
      expect(box.bottom + box.height).toBeLessThanOrEqual(Math.max(view.top.far, plain.bottom + plain.height) + 1e-9)
    }
  })

  it('다가서서 올린 표지도 먼 귀퉁이 위로 내미는 것은 가장 큰 표지와 가장 작은 표지의 차이까지다', () => {
    for (const el of [0.5, ORBIT_PITCH_RAD, 1.3]) {
      for (const dist of [8, 18, 30]) {
        for (const az of around) {
          const view = seen(az, el, dist)
          const box = signBox(view.up, view.wide, 3.7, 0, view.top)
          expect(box.bottom + box.height - view.top.far).toBeLessThanOrEqual(SIGN_MAX_PX - SIGN_MIN_PX + 1e-9)
        }
      }
    }
  })
})

describe('걷기 옆면 표지 판', () => {
  it('이름판 바로 아래에 서고 면 폭을 넘지 않으며 받침에 닿지 않는다', () => {
    for (const [len, height] of [
      [1, 2.4],
      [2, 2.4],
      [6, 2.4],
      [6, 1.4],
    ] as const) {
      const name = sidePlate(len, height)
      const panel = signPanel(len, height, 2.6)
      if (!name || !panel) throw new Error('판 없음')
      expect(panel.y + panel.h / 2).toBeLessThan(name.y - name.h / 2)
      expect(panel.w).toBeLessThanOrEqual(len * 0.94 + 1e-9)
      expect(panel.h).toBeLessThanOrEqual(SIGN_PANEL_M)
      expect(panel.y - panel.h / 2).toBeGreaterThanOrEqual(PLINTH_M + 0.05 - 1e-9)
    }
  })

  it('이름판이 없는 좁은 면은 그 자리에 서고, 60 cm 미만 면에는 없다', () => {
    expect(sidePlate(0.8, 2.4)).toBeNull()
    const panel = signPanel(0.8, 2.4, 1)
    expect((panel?.y ?? 0) + (panel?.h ?? 0) / 2).toBeCloseTo(2.2)
    expect(signPanel(0.59, 2.4, 1)).toBeNull()
  })

  it('옆면 넷의 길이는 법선과 엇갈린 변이다', () => {
    expect(unitFaces({ x: 1, y: 2, w: 3, h: 5 }).map((face) => [face.n.x, face.n.y, face.len])).toEqual([
      [0, 1, 3],
      [0, -1, 3],
      [1, 0, 5],
      [-1, 0, 5],
    ])
  })
})

describe('뜬 표지 묶음', () => {
  it('설비가 몇이든 기하 하나이고, 네 꼭짓점이 모두 윗면 가운데에 있다', () => {
    const units = buildScene({ data: demoFloorPaintData(), floors: DEMO_FLOORS }).units
    const plan = planSigns(units, measure)
    if (!plan) throw new Error('표지 없음')
    const geo = signGeometry(units, plan)
    const shown = units.filter((_, i) => plan.of[i] !== null)
    expect(shown.length).toBeGreaterThan(3)
    const position = geo.getAttribute('position')
    expect(position.count).toBe(shown.length * 4)
    shown.forEach((item, i) => {
      for (let k = 0; k < 4; k += 1) {
        expect(position.getX(i * 4 + k)).toBeCloseTo(item.rect.x + item.rect.w / 2, 4)
        expect(position.getY(i * 4 + k)).toBeCloseTo(unitTopM(item) + 0.05, 4)
        expect(position.getZ(i * 4 + k)).toBeCloseTo(item.rect.y + item.rect.h / 2, 4)
      }
    })
    // 비켜 설 이름판의 반 폭(동서 · 남북) — 돌린 이름판이면 두 값도 바뀐다.
    const turned = signGeometry([{ rect: { x: 0, y: 0, w: 2, h: 9 }, height: 2.4 }], { ...plan, of: [0] }).getAttribute('signPlate')
    expect(turned.getY(0)).toBeCloseTo(turned.getX(0) * 4)
    const first = shown[0]
    if (!first) throw new Error('표지 없음')
    expect(geo.getAttribute('signPlate').getX(0)).toBeCloseTo(plateLayout(first.rect).w / 2)
    // 비가동 + 미확인 설비는 덧표시 둘이 한 칸이다.
    const marked = units.findIndex((item) => item.id === DEMO_IDS.markedUnit)
    expect(plan.cells[plan.of[marked] ?? -1]?.marks).toEqual(['offline', 'flag'])
  })

  it('셰이더는 three 의 꼭짓점 글에서 끼울 자리를 모두 찾는다', () => {
    const material = signMaterial(new THREE.Texture(), { value: new THREE.Vector2(400, 300) })
    const shader = { uniforms: {} as Record<string, unknown>, vertexShader: THREE.ShaderLib.basic.vertexShader, fragmentShader: '' }
    material.onBeforeCompile(shader as unknown as THREE.WebGLProgramParametersWithUniforms, null as unknown as THREE.WebGLRenderer)
    expect(shader.uniforms['viewHalf']).toEqual({ value: new THREE.Vector2(400, 300) })
    expect(shader.vertexShader).toContain('attribute vec3 signBox;')
    expect(shader.vertexShader).toContain('attribute vec2 signPlate;')
    expect(shader.vertexShader).toContain('gl_Position.xy += reach / viewHalf * gl_Position.w;')
    expect(shader.vertexShader).not.toContain('#include <project_vertex>')
    // 상수는 dims 에서 온다.
    for (const value of [SIGN_MIN_PX, SIGN_MAX_PX, SIGN_WIDE_MIN_PX, SIGN_HIDE_PX, SIGN_LIFT, SIGN_FIT]) expect(shader.vertexShader).toContain(value.toFixed(4))
  })

  it('새 기준을 켠 장면만 「켜짐」 이고, 덧표시가 없는 층은 표지 짜임이 없다', () => {
    const plain = buildScene({ data: demoFloor1FData(), floors: DEMO_FLOORS })
    expect(plain.live).toBe(false)
    expect(buildScene({ data: demoFloorPaintData(), floors: DEMO_FLOORS }).live).toBe(true)
    expect(planSigns(plain.units.map((item) => ({ ...item, marks: [], sign: null })), measure)).toBeNull()
  })
})
