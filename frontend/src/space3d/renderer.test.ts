// Purpose: 3D 보기 그리는 쪽의 순수 도우미 시험 — 색 셈 · 글자판 짜임 · 카메라 방향 규약 · 둘러보기 첫 화면 맞춤 · 화면 자리 · 바닥 칠 돌림 · 설비 테 조각 · 설비 메시 가르기 · 문 · 반입구 틀 · DPR 낮춤(WebGL 없이).
import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { TOKENS } from '../tokens/gen/tokens.ts'
import {
  EYE_M,
  ORBIT_DISTANCE_FACTOR,
  ORBIT_EL_MAX,
  ORBIT_EL_MIN,
  ORBIT_FOV_DEG,
  ORBIT_NEAR_M,
  ORBIT_PITCH_RAD,
  ORBIT_START_AZ,
  ORBIT_WALL_M,
  RING_GAP_M,
  STATUS_RING_GAP_M,
  STATUS_RING_W_M,
  WALK_FOV_DEG,
  WALK_HFOV_MAX_DEG,
  WALL_THICK_M,
} from './dims.ts'
import {
  DECAL_LAYER,
  GHOST_OPACITY,
  atlasCell,
  edgeColor,
  fitFontPx,
  gridTilePx,
  labelAtlasPlan,
  luminance,
  mixHex,
  parseHex,
  patternPalette,
  scenePalette,
  seededRandom,
  shadeHex,
  tagInk,
  truncateToFit,
} from './materials.ts'
import {
  DprGovernor,
  GHOST_ORDER,
  IdleFrameWatch,
  OrbitView,
  dashSpans,
  decalFrame,
  decalPoint,
  framePoint,
  initialOrbit,
  lightRows,
  ndcToScreen,
  openingFrame,
  orbitBy,
  orbitEye,
  orbitFitDistance,
  orbitTarget,
  passageTone,
  placeOrbitCamera,
  placeWalkCamera,
  plateLayout,
  rectCorners,
  signText,
  statusStrips,
  topOrder,
  triggerReach,
  unitSlots,
  walkFov,
} from './renderer.ts'
import { DEMO_FLOORS } from './fixtures.ts'
import { buildScene } from './scene.ts'
import type { Opening, Portal, Rect } from './types.ts'

const near = (a: number, b: number, eps = 1e-6) => Math.abs(a - b) < eps

function must<T>(value: T | null | undefined): T {
  if (value === null || value === undefined) throw new Error('값이 없다')
  return value
}

function portal(over: Partial<Portal> = {}): Portal {
  return {
    markId: 'DEMO-MK-1',
    kind: 'shutter',
    label: '',
    center: { x: 10, y: 0 },
    normal: { x: 0, y: 1 },
    width: 4,
    trigger: { x: 8, y: 0, w: 4, h: 1 },
    target: 'C1 2F',
    targetParam: 'C1-2F',
    locked: null,
    ...over,
  }
}

describe('색 셈', () => {
  // 시험의 색은 모두 토큰에서 읽는다 — 흰색 · 검정은 3D 무늬의 밝힘 · 그늘 토큰, 섞어 볼 색은 강조색 · 「가용」 단계 색이다.
  const palette = scenePalette('light')
  const white = palette.sheen
  const black = palette.shade
  const accent = TOKENS.palettes.light.ACCENT
  const green = TOKENS.palettes.light.EQUIPMENT_STAGE_COLORS['가용']
  /** 두 자리씩 같은 숫자인 토큰 색의 줄임 꼴(세 자리) — 줄임 꼴 입력을 토큰에서 짓는다. */
  const shortForm = (hex: string): string => {
    expect([hex[1], hex[3], hex[5]]).toEqual([hex[2], hex[4], hex[6]])
    return `#${hex[1]}${hex[3]}${hex[5]}`
  }

  it('hex 글을 #RRGGBB 로 맞추고 틀린 글은 대체 색으로 둔다', () => {
    expect(white).toBe(white.toUpperCase())
    expect(parseHex(shortForm(white).toLowerCase(), black)).toBe(white)
    expect(parseHex(` ${accent.toLowerCase()} `, black)).toBe(accent)
    expect(parseHex('', accent)).toBe(accent)
    expect(parseHex('red', accent)).toBe(accent)
    expect(parseHex(12, accent)).toBe(accent)
    expect(parseHex(accent.slice(0, -1), black)).toBe(black)
  })

  it('밝히기 · 어둡게 · 섞기는 끝을 넘지 않는다', () => {
    const mid = shadeHex(black, 0.5)
    expect(shadeHex(white, -0.5)).toBe(mid)
    expect(mixHex(black, white, 0.5)).toBe(mid)
    // 가운데 회색은 채널 128 — sRGB 128 의 상대 밝기(127 · 129 와 0.003 넘게 갈린다).
    expect(luminance(mid)).toBeCloseTo(0.2159, 3)
    expect(shadeHex(accent, 0)).toBe(accent)
    expect(shadeHex(accent, 5)).toBe(white)
    expect(shadeHex(accent, -5)).toBe(black)
    expect(mixHex(black, white, 2)).toBe(white)
    expect(mixHex(accent, white, 0)).toBe(accent)
  })

  it('밝기는 검정 0 · 흰색 1 이고 밝힐수록 는다 — 읽지 못한 글은 검정으로 본다', () => {
    expect(luminance(black)).toBe(0)
    expect(near(luminance(white), 1)).toBe(true)
    expect(luminance(shadeHex(green, 0.3))).toBeGreaterThan(luminance(green))
    expect(luminance('')).toBe(0)
  })

  it('모서리 선은 채움을 어둡게, 아주 어두운 채움(보관 설비)은 글자 색 — 틀린 글은 팔레트 값', () => {
    for (const theme of ['light', 'dark'] as const) {
      const p = scenePalette(theme)
      const storage = TOKENS.palettes[theme].SPACE_UNIT_STORAGE_FILL
      expect(p.storageInk).toBe(TOKENS.palettes[theme].SPACE_UNIT_STORAGE_INK)
      expect(edgeColor(storage, p.storageInk, p)).toBe(p.storageInk)
      expect(edgeColor(storage, '', p)).toBe(p.storageInk)
    }
    const ink = TOKENS.palettes.light.SPACE_UNIT_DEFAULT_INK
    expect(luminance(edgeColor(green, ink, palette))).toBeLessThan(luminance(green))
    expect(edgeColor('', ink, palette)).toBe(shadeHex(palette.decalDefault, -0.55))
  })

  it('칠한 꼬리표 글은 밝은 바탕에 짙게 · 어두운 바탕에 희게(두 벌은 테마를 타지 않는다)', () => {
    expect(tagInk(TOKENS.palettes.dark.ACCENT, palette)).toBe(palette.tagInkDark)
    expect(tagInk(TOKENS.palettes.light.ACCENT, palette)).toBe(palette.tagInkLight)
    expect(palette.tagInkDark).toBe(TOKENS.palettes.dark.ACCENT_TEXT)
    expect(palette.tagInkLight).toBe(TOKENS.palettes.light.ACCENT_TEXT)
    expect(scenePalette('dark').tagInkDark).toBe(palette.tagInkDark)
    // 잠긴 통로 안내판의 회색 위 글자는 두 테마 모두 흰 글이다.
    for (const theme of ['light', 'dark'] as const) expect(tagInk(scenePalette(theme).locked, palette)).toBe(palette.tagInkLight)
  })

  it('3D 색 표는 두 테마가 같은 이름이고 강조 · 글자 색은 앱 토큰을 따른다', () => {
    const light = scenePalette('light')
    const dark = scenePalette('dark')
    expect(Object.keys(light).sort()).toEqual(Object.keys(dark).sort())
    expect(light.accent).toBe(TOKENS.palettes.light.ACCENT)
    expect(dark.accent).toBe(TOKENS.palettes.dark.ACCENT)
    expect(dark.text).toBe(TOKENS.palettes.dark.SPACE_TEXT)
    expect(light.floor).toBe(TOKENS.palettes.light.SPACE3D_FLOOR)
    expect(dark.background).toBe(TOKENS.palettes.dark.SPACE3D_BACKGROUND)
    for (const value of [...Object.values(light), ...Object.values(dark)]) expect(value).toMatch(/^#[0-9A-Fa-f]{6}$/)
    expect(light.floor).not.toBe(dark.floor)
    expect(luminance(dark.background)).toBeLessThan(luminance(light.background))
    // 설비 테는 도면과 같은 토큰이다.
    for (const theme of ['light', 'dark'] as const) {
      const p = scenePalette(theme)
      const t = TOKENS.palettes[theme]
      expect([p.ringPre, p.ringExit, p.ringExitOutline]).toEqual([t.SPACE_RING_PRE_ARRIVAL, t.SPACE_RING_EXIT, t.SPACE_RING_EXIT_OUTLINE])
    }
  })

  it('무늬 칠은 테마를 타지 않고 모두 #RRGGBB, 통로 빛 결만 위로 옅어지는 세 마디', () => {
    const light = patternPalette('light')
    expect(patternPalette('dark')).toEqual(light)
    const { glowStops, ...surfaces } = light
    for (const group of Object.values(surfaces)) {
      for (const value of Object.values(group)) expect(value).toMatch(/^#[0-9A-Fa-f]{6}$/)
    }
    expect(glowStops).toEqual(TOKENS.palettes.light.SPACE3D_PORTAL_GLOW_STOPS)
    expect(glowStops).toHaveLength(3)
  })
})

describe('무늬 · 글자판 짜임', () => {
  it('바닥 격자 한 판은 굵은 선 한 칸의 px 이다', () => {
    expect(gridTilePx(64, 6)).toBe(384)
    expect(gridTilePx(1, 1)).toBe(16)
  })

  it('글자판 수가 많으면 칸을 줄이고 쪽을 나눈다', () => {
    const few = labelAtlasPlan(9, 16384)
    expect([few.cellW, few.cellH, few.cols, few.rows, few.pages]).toEqual([256, 64, 8, 2, 1])
    expect([few.pageW, few.pageH]).toEqual([2048, 128])
    const many = labelAtlasPlan(1000, 2048)
    expect([many.cellW, many.cellH, many.pages]).toEqual([128, 32, 1])
    expect(labelAtlasPlan(3000, 2048).pages).toBe(3)
    expect(labelAtlasPlan(0, 4096).pages).toBe(0)
    expect(labelAtlasPlan(300, 1024).pageW).toBeLessThanOrEqual(1024)
  })

  it('칸 UV 는 0 ~ 1 안이고 캔버스 첫 줄이 위(v = 1)다', () => {
    const plan = labelAtlasPlan(9, 4096)
    const first = atlasCell(plan, 0)
    const tenth = atlasCell(plan, 9)
    expect([first.page, first.px, first.py]).toEqual([0, 0, 0])
    expect([tenth.page, tenth.px, tenth.py]).toEqual([0, 256, 64])
    for (const cell of [first, tenth]) {
      expect(cell.u0).toBeGreaterThanOrEqual(0)
      expect(cell.u1).toBeLessThanOrEqual(1)
      expect(cell.v0).toBeGreaterThanOrEqual(0)
      expect(cell.v1).toBeLessThanOrEqual(1)
      expect(cell.u1).toBeGreaterThan(cell.u0)
      expect(cell.v1).toBeGreaterThan(cell.v0)
    }
    expect(first.v1).toBeGreaterThan(tenth.v1)
    const paged = labelAtlasPlan(3000, 2048)
    expect(atlasCell(paged, paged.perPage).page).toBe(1)
  })

  it('글자 크기는 칸 높이 · 폭 안에서 고르고, 긴 글은 끝을 줄인다', () => {
    expect(fitFontPx(100, 256, 64)).toBeCloseTo(64 * 0.56)
    expect(fitFontPx(2000, 256, 64)).toBeLessThan(64 * 0.56)
    expect(fitFontPx(0, 256, 64)).toBeCloseTo(64 * 0.56)
    const measure = (value: string) => Array.from(value).length * 10
    expect(truncateToFit('ABCDEFGHIJ', measure, 55)).toBe('ABCD…')
    expect(truncateToFit('ABC', measure, 55)).toBe('ABC')
    expect(truncateToFit('ABC', measure, 5)).toBe('…')
  })

  it('무늬 난수는 씨앗이 같으면 같다', () => {
    const a = seededRandom(7)
    const b = seededRandom(7)
    const first = [a(), a(), a()]
    expect([b(), b(), b()]).toEqual(first)
    for (const v of first) expect(v >= 0 && v < 1).toBe(true)
  })
})

describe('카메라 방향 규약(motion.ts 와 같음)', () => {
  it('걷기 카메라는 눈높이에서 yaw 쪽을 보고 화면 오른쪽이 (−sin yaw, 0, cos yaw)', () => {
    const camera = new THREE.PerspectiveCamera(70, 1.5, 0.05, 100)
    for (const yaw of [0, Math.PI / 2, -2.3, 1]) {
      placeWalkCamera(camera, { x: 3, y: 7, yaw, pitch: 0 })
      expect([camera.position.x, camera.position.y, camera.position.z]).toEqual([3, EYE_M, 7])
      const dir = camera.getWorldDirection(new THREE.Vector3())
      expect(near(dir.x, Math.cos(yaw)) && near(dir.z, Math.sin(yaw)) && near(dir.y, 0)).toBe(true)
      const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0)
      expect(near(right.x, -Math.sin(yaw)) && near(right.y, 0) && near(right.z, Math.cos(yaw))).toBe(true)
    }
    placeWalkCamera(camera, { x: 0, y: 0, yaw: 0, pitch: 0.5 })
    expect(camera.getWorldDirection(new THREE.Vector3()).y).toBeCloseTo(Math.sin(0.5))
  })

  it('걷기 화각은 넓은 칸에서 가로 화각이 끝을 넘지 않게 줄인다', () => {
    expect(walkFov(1.5)).toBe(WALK_FOV_DEG)
    expect(walkFov(0)).toBe(WALK_FOV_DEG)
    const wide = walkFov(2.2)
    expect(wide).toBeLessThan(WALK_FOV_DEG)
    const hfov = (2 * Math.atan(Math.tan((wide * Math.PI) / 360) * 2.2) * 180) / Math.PI
    expect(hfov).toBeCloseTo(WALK_HFOV_MAX_DEG)
  })

  it('둘러보기는 처음에 도면 아래쪽(남)에서 내려다보아 도면 x 가 화면 오른쪽이다', () => {
    const orbit = initialOrbit({ w: 60, h: 40 }, 1.5)
    expect(orbit.az).toBe(ORBIT_START_AZ)
    expect(orbit.el).toBe(ORBIT_PITCH_RAD)
    const target = { x: 30, y: 0, z: 20 }
    const eye = orbitEye(target, orbit)
    expect(eye.z).toBeGreaterThan(target.z)
    expect(near(eye.x, target.x)).toBe(true)
    expect(eye.y).toBeCloseTo(Math.sin(ORBIT_PITCH_RAD) * orbit.dist)
    const camera = new THREE.PerspectiveCamera(45, 1.5, 0.1, 500)
    placeOrbitCamera(camera, target, orbit)
    const right = new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0)
    expect(near(right.x, 1) && near(right.z, 0)).toBe(true)
  })

  /** 층 바닥(벽 바깥 끝까지) 네 모서리와 낮춘 벽 위 네 모서리를 진짜 three 카메라로 비춘 NDC. */
  function cornersNdc(size: { w: number; h: number }, orbit: { az: number; el: number; dist: number }, aspect: number): THREE.Vector3[] {
    const camera = new THREE.PerspectiveCamera(ORBIT_FOV_DEG, aspect, 0.1, 10000)
    placeOrbitCamera(camera, orbitTarget(size), orbit)
    camera.updateProjectionMatrix()
    const T = WALL_THICK_M
    const out: THREE.Vector3[] = []
    for (const x of [-T, size.w + T]) {
      for (const z of [-T, size.h + T]) {
        for (const y of [0, ORBIT_WALL_M]) out.push(new THREE.Vector3(x, y, z).project(camera))
      }
    }
    return out
  }
  /** 가장 바깥 모서리의 NDC 자리(가로 · 세로 가운데 큰 쪽 — 1 이면 화면 가장자리). */
  const reach = (ndc: readonly THREE.Vector3[]) => Math.max(...ndc.map((p) => Math.max(Math.abs(p.x), Math.abs(p.y))))

  it('첫 화면은 층 바닥 네 모서리와 낮춘 벽이 화면 안에 들고, 가장 바깥 모서리가 둘레 여유만큼 안쪽에 선다', () => {
    const cases: [{ w: number; h: number }, number][] = [
      [{ w: 60, h: 40 }, 16 / 9],
      [{ w: 160, h: 100 }, 16 / 9],
      [{ w: 160, h: 100 }, 2.6],
      [{ w: 160, h: 100 }, 0.45],
      [{ w: 60, h: 40 }, 0.6],
      [{ w: 40, h: 120 }, 1.2],
    ]
    for (const [size, aspect] of cases) {
      const orbit = initialOrbit(size, aspect)
      const ndc = cornersNdc(size, orbit, aspect)
      for (const p of ndc) {
        expect(Math.abs(p.x)).toBeLessThanOrEqual(1)
        expect(Math.abs(p.y)).toBeLessThanOrEqual(1)
        expect(p.z).toBeLessThan(1)
      }
      expect(reach(ndc)).toBeCloseTo(1 / ORBIT_DISTANCE_FACTOR, 6)
      // 둘레 여유 없이 맞춘 거리는 가장 바깥 모서리가 꼭 가장자리이고, 3% 만 다가서도 어느 모서리가 화면 밖이다.
      const tight = orbitFitDistance(size, orbit, aspect, 1)
      expect(reach(cornersNdc(size, { ...orbit, dist: tight }, aspect))).toBeCloseTo(1, 6)
      expect(reach(cornersNdc(size, { ...orbit, dist: tight * 0.97 }, aspect))).toBeGreaterThan(1)
    }
  })

  it('첫 화면 거리는 좁은 세로 칸일수록 멀고, 아무리 작은 층도 가장 가까운 거리보다 멀다', () => {
    const size = { w: 160, h: 100 }
    const wide = initialOrbit(size, 16 / 9).dist
    const narrow = initialOrbit(size, 0.45).dist
    expect(narrow).toBeGreaterThan(wide)
    expect(initialOrbit(size, 0).dist).toBe(initialOrbit(size, 1).dist)
    expect(initialOrbit(size, Number.NaN).dist).toBe(initialOrbit(size, 1).dist)
    expect(initialOrbit({ w: 0.5, h: 0.5 }, 1).dist).toBeGreaterThanOrEqual(ORBIT_NEAR_M)
  })

  it('끌기 · 바퀴는 돌리고 · 들고 · 가깝게 하며 끝에서 멈춘다', () => {
    const start = initialOrbit({ w: 60, h: 40 }, 1.5)
    const turned = orbitBy(start, 100, 0, 0, 60)
    expect(turned.az).toBeGreaterThan(start.az)
    expect(orbitBy(start, 0, 50, 0, 60).el).toBeGreaterThan(start.el)
    expect(orbitBy(start, 0, 99999, 0, 60).el).toBe(ORBIT_EL_MAX)
    expect(orbitBy(start, 0, -99999, 0, 60).el).toBe(ORBIT_EL_MIN)
    expect(orbitBy(start, 0, 0, 2, 60).dist).toBeLessThan(start.dist)
    expect(orbitBy(start, 0, 0, -2, 60).dist).toBeGreaterThan(start.dist)
    expect(orbitBy(start, 0, 0, 500, 60).dist).toBe(ORBIT_NEAR_M)
    expect(orbitBy(start, 0, 0, -500, 60).dist).toBe(60 * 3)
    // 첫 화면 거리가 긴 변의 세 배보다 멀면(좁은 칸) 그 거리까지 물러설 수 있다.
    expect(orbitBy(start, 0, 0, -500, 60, 400).dist).toBe(400)
  })

  it('둘러보기 자리는 움직이기 전에는 크기를 따라 다시 맞추고, 움직인 뒤에는 쥐며, 다른 층이면 처음부터', () => {
    const size = { w: 160, h: 100 }
    const view = new OrbitView(size, 16 / 9)
    expect(view.state).toEqual(initialOrbit(size, 16 / 9))
    view.refit(size, 0.5)
    expect(view.state).toEqual(initialOrbit(size, 0.5))
    view.move(0, 0, 0, size, 0.5)
    view.refit(size, 1.2)
    expect(view.state).toEqual(initialOrbit(size, 1.2))
    view.move(40, 0, 1, size, 1.2)
    const moved = view.state
    expect(moved).not.toEqual(initialOrbit(size, 1.2))
    view.refit(size, 2)
    expect(view.state).toEqual(moved)
    const next = { w: 40, h: 30 }
    view.refit(next, 2, true)
    expect(view.state).toEqual(initialOrbit(next, 2))
    view.refit(next, 0.8)
    expect(view.state).toEqual(initialOrbit(next, 0.8))
  })
})

describe('화면 자리', () => {
  it('NDC 를 캔버스 px 로 — 가운데 · 모서리 · 화면 밖', () => {
    expect(ndcToScreen(0, 0, 0.5, false, 800, 400)).toEqual({ x: 400, y: 200, visible: true })
    expect(ndcToScreen(1, 1, 0.5, false, 800, 400)).toEqual({ x: 800, y: 0, visible: true })
    expect(ndcToScreen(1.5, 0, 0.5, false, 800, 400).visible).toBe(false)
    expect(ndcToScreen(0, 0, 1.2, false, 800, 400).visible).toBe(false)
  })

  it('카메라 뒤는 방향을 되돌려 화면 밖 가장자리로 낸다', () => {
    const back = ndcToScreen(0.2, 0, 0.5, true, 800, 400)
    expect(back.visible).toBe(false)
    expect(back.x).toBeLessThan(0)
    const straight = ndcToScreen(0, 0, 0.5, true, 800, 400)
    expect(straight.visible).toBe(false)
    expect(straight.y).toBeGreaterThan(400)
  })
})

describe('바닥 칠 · 이름판 · 조명 줄', () => {
  it('바닥 다각형은 위에서 본 앞면 차례로 맞춘다', () => {
    const rect = rectCorners(0, 0, 2, 1)
    expect(topOrder(rect)).toEqual(rect)
    expect(topOrder([...rect].reverse())).toEqual(rect)
  })

  it('돌림은 도면에서 시계 방향 — 0° 동선 끝은 오른쪽, 90° 는 아래, 180° 왼쪽, 270° 위', () => {
    const rect = { x: 10, y: 10, w: 8, h: 2 }
    const f0 = decalFrame(rect, 0)
    expect(decalPoint(f0, f0.lw, f0.lh / 2)).toEqual({ x: 18, y: 11 })
    const tall = { x: 10, y: 10, w: 2, h: 8 }
    const f90 = decalFrame(tall, 90)
    expect([f90.lw, f90.lh]).toEqual([8, 2])
    const tip90 = decalPoint(f90, f90.lw, f90.lh / 2)
    expect(near(tip90.x, 11) && near(tip90.y, 18)).toBe(true)
    const f180 = decalFrame(rect, 180)
    const tip180 = decalPoint(f180, f180.lw, f180.lh / 2)
    expect(near(tip180.x, 10) && near(tip180.y, 11)).toBe(true)
    const f270 = decalFrame(tall, 270)
    const tip270 = decalPoint(f270, f270.lw, f270.lh / 2)
    expect(near(tip270.x, 11) && near(tip270.y, 10)).toBe(true)
    const corner = decalPoint(f90, 0, 0)
    expect(near(corner.x, 12) && near(corner.y, 10)).toBe(true)
  })

  it('조명 줄은 깊이를 고르게 나눈 칸 가운데', () => {
    const rows = lightRows(36)
    expect(rows).toHaveLength(10)
    expect(rows[0]).toBeCloseTo(1.8)
    expect(rows[9]).toBeCloseTo(34.2)
    expect(lightRows(0)).toEqual([])
    expect(lightRows(1)).toEqual([0.5])
  })

  it('윗면 이름판은 4:1 로 상자 안에 들고 세로로 긴 상자에서는 돌린다', () => {
    const wide = plateLayout({ x: 0, y: 0, w: 12, h: 7 })
    expect(wide.turned).toBe(false)
    expect(wide.w / wide.h).toBeCloseTo(4)
    expect(wide.w).toBeLessThanOrEqual(12 * 0.82)
    const tall = plateLayout({ x: 0, y: 0, w: 2, h: 9 })
    expect(tall.turned).toBe(true)
    expect(tall.h).toBeLessThanOrEqual(2)
  })
})

describe('설비 테 · 반입 전 상자', () => {
  const rect: Rect = { x: 10, y: 20, w: 3, h: 1.5 }
  const area = (r: Rect) => r.w * r.h
  const overlap = (a: Rect, b: Rect) => Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y))
  /** 조각 [바깥 끝, 안쪽 끝] — 상자 변에서 잰 거리(조각은 한 변 바깥에만 있거나 모서리를 감싼다). */
  const reach = (r: Rect): [number, number] => {
    const out = Math.max(rect.x - r.x, r.x + r.w - (rect.x + rect.w), rect.y - r.y, r.y + r.h - (rect.y + rect.h))
    const inner = Math.max(rect.x - (r.x + r.w), r.x - (rect.x + rect.w), rect.y - (r.y + r.h), r.y - (rect.y + rect.h))
    return [out, inner]
  }

  it('점선 마디 — 0 에서 시작해 마디 · 틈을 되풀이하고 끝 마디는 길이에서 자른다(길이 0 이면 없음)', () => {
    const spans = dashSpans(2, 0.45, 0.25)
    expect(spans[0]).toEqual([0, 0.45])
    for (const [from, to] of spans) {
      expect(to - from).toBeLessThanOrEqual(0.45 + 1e-9)
      expect(to).toBeLessThanOrEqual(2)
    }
    spans.slice(1).forEach(([from], i) => expect(from - (spans[i]?.[1] ?? Number.NaN)).toBeCloseTo(0.25, 9))
    expect(spans.at(-1)?.[0]).toBeLessThan(2)
    expect(dashSpans(0.3, 0.45, 0.25)).toEqual([[0, 0.3]])
    expect(dashSpans(0, 0.45, 0.25)).toEqual([])
    expect(dashSpans(Number.NaN, 0.45, 0.25)).toEqual([])
  })

  it('테 조각은 모두 상자 밖 띠 안에 있고 서로 겹치지 않으며 시선 고리 안쪽이다', () => {
    expect(STATUS_RING_GAP_M + STATUS_RING_W_M).toBeLessThan(RING_GAP_M)
    for (const ring of ['pre', 'exit'] as const) {
      const strips = statusStrips(rect, ring).map((strip) => strip.rect)
      expect(strips.length).toBeGreaterThan(4)
      for (const strip of strips) {
        const [out, inner] = reach(strip)
        expect(inner).toBeGreaterThanOrEqual(STATUS_RING_GAP_M - 1e-9)
        expect(out).toBeLessThanOrEqual(STATUS_RING_GAP_M + STATUS_RING_W_M + 1e-9)
      }
      strips.forEach((a, i) => strips.slice(i + 1).forEach((b) => expect(overlap(a, b)).toBeLessThan(1e-9)))
    }
    expect(statusStrips(rect, null)).toEqual([])
  })

  it('반출/이설 예정은 바깥부터 짙은 테두리 · 노랑 · 짙은 테두리이고 합친 넓이가 둘레 띠와 같다', () => {
    const strips = statusStrips(rect, 'exit')
    const outs = { outline: [] as number[], exit: [] as number[], pre: [] as number[] }
    for (const strip of strips) outs[strip.tone].push(Math.round(reach(strip.rect)[0] * 1000) / 1000)
    const far = STATUS_RING_GAP_M + STATUS_RING_W_M
    expect([...new Set(outs.outline)]).toEqual([far, Math.round((STATUS_RING_GAP_M + STATUS_RING_W_M / 4) * 1000) / 1000])
    expect([...new Set(outs.exit)]).toEqual([Math.round((far - STATUS_RING_W_M / 4) * 1000) / 1000])
    expect(outs.pre).toEqual([])
    const grown = (d: number) => (rect.w + d * 2) * (rect.h + d * 2)
    expect(strips.reduce((sum, strip) => sum + area(strip.rect), 0)).toBeCloseTo(grown(far) - grown(STATUS_RING_GAP_M), 9)
  })

  it('반입 전은 네 모서리 칸을 늘 채운 점선이라 띠 넓이보다 좁다', () => {
    const strips = statusStrips(rect, 'pre')
    expect(new Set(strips.map((strip) => strip.tone))).toEqual(new Set(['pre']))
    const far = STATUS_RING_GAP_M + STATUS_RING_W_M
    for (const cx of [rect.x - far + STATUS_RING_W_M / 2, rect.x + rect.w + far - STATUS_RING_W_M / 2]) {
      for (const cy of [rect.y - far + STATUS_RING_W_M / 2, rect.y + rect.h + far - STATUS_RING_W_M / 2]) {
        expect(strips.some(({ rect: r }) => cx > r.x && cx < r.x + r.w && cy > r.y && cy < r.y + r.h)).toBe(true)
      }
    }
    const grown = (d: number) => (rect.w + d * 2) * (rect.h + d * 2)
    expect(strips.reduce((sum, strip) => sum + area(strip.rect), 0)).toBeLessThan((grown(far) - grown(STATUS_RING_GAP_M)) * 0.9)
  })

  it('설비를 실물 · 반입 전 두 메시로 가르면 설비 차례와 인스턴스 차례가 서로 되짚는다(한쪽이 비어도)', () => {
    const real = { pre: false, exitPlan: false }
    const leaving = { pre: false, exitPlan: true }
    const pre = { pre: true, exitPlan: false }
    const both = { pre: true, exitPlan: true }
    const mixed = unitSlots([real, pre, leaving, both, real])
    expect(mixed.bodyUnits).toEqual([0, 2, 4])
    expect(mixed.ghostUnits).toEqual([1, 3])
    mixed.slots.forEach((slot, i) => expect((slot.mesh === 'ghost' ? mixed.ghostUnits : mixed.bodyUnits)[slot.at]).toBe(i))
    expect(mixed.slots).toHaveLength(5)
    expect(unitSlots([pre, both])).toEqual({ slots: [{ mesh: 'ghost', at: 0 }, { mesh: 'ghost', at: 1 }], bodyUnits: [], ghostUnits: [0, 1] })
    expect(unitSlots([real, leaving]).ghostUnits).toEqual([])
    expect(unitSlots([])).toEqual({ slots: [], bodyUnits: [], ghostUnits: [] })
  })

  it('반입 전 상자는 바닥 칠 · 테 · 시선 고리 뒤, 천장 번짐 · 통로 빛 앞에 비치게 그린다', () => {
    expect(DECAL_LAYER.status).toBeGreaterThan(DECAL_LAYER.portal)
    expect(DECAL_LAYER.status).toBeLessThan(DECAL_LAYER.ring)
    expect(GHOST_ORDER).toBeGreaterThan(DECAL_LAYER.ring)
    expect(GHOST_ORDER).toBeLessThan(9)
    expect(GHOST_OPACITY).toBeGreaterThan(0)
    expect(GHOST_OPACITY).toBeLessThan(1)
  })
})

describe('문 · 반입구 틀', () => {
  const size = { w: 60, h: 40 }
  const opening = (over: Partial<Opening>): Opening => ({ markId: 'DEMO-MK-1', kind: 'shutter', rect: { x: 8, y: 0, w: 4, h: 2 }, side: 'n', height: 3.6, ...over })

  it('벽 구멍은 그 벽 가운데 선에 서고 안쪽이 방 쪽이다', () => {
    const n = must(openingFrame(opening({}), null, size, WALL_THICK_M))
    expect([n.s0, n.s1, n.inward.x, n.inward.y, n.onWall]).toEqual([8, 12, 0, 1, true])
    expect(framePoint(n, 9, 0).y).toBeCloseTo(-WALL_THICK_M / 2)
    const e = must(openingFrame(opening({ side: 'e', rect: { x: 59, y: 5, w: 1, h: 3 } }), null, size, WALL_THICK_M))
    expect([e.s0, e.s1, e.inward.x]).toEqual([5, 8, -1])
    expect(framePoint(e, 6, 0).x).toBeCloseTo(60 + WALL_THICK_M / 2)
    const s = must(openingFrame(opening({ side: 's', rect: { x: 58, y: 38, w: 6, h: 2 } }), null, size, WALL_THICK_M))
    expect([s.s0, s.s1, s.inward.y]).toEqual([58, 60, -1])
    const w = must(openingFrame(opening({ side: 'w', rect: { x: 0, y: 3, w: 1, h: 2 } }), null, size, WALL_THICK_M))
    expect([w.inward.x, w.inward.y]).toEqual([1, 0])
    expect(openingFrame(opening({ rect: { x: 70, y: 0, w: 4, h: 2 } }), null, size, WALL_THICK_M)).toBeNull()
  })

  it('안쪽 문은 통로 normal 에 맞선 면, 통로가 없으면 상자의 긴 변을 따른다', () => {
    const inner = opening({ kind: 'door', side: null, rect: { x: 20, y: 10, w: 2, h: 4 } })
    const byNormal = must(openingFrame(inner, portal({ normal: { x: 0, y: -1 } }), size, WALL_THICK_M))
    expect([byNormal.along.x, byNormal.inward.y, byNormal.s0, byNormal.s1, byNormal.onWall]).toEqual([1, -1, 20, 22, false])
    const byShape = must(openingFrame(inner, null, size, WALL_THICK_M))
    expect([byShape.along.y, byShape.s0, byShape.s1]).toEqual([1, 10, 14])
  })

  it('안쪽 문은 장면이 준 통로 normal 로 그려도 연결 없는 문과 같은 면 · 같은 폭에 선다', () => {
    for (const box of [
      { x: 50, y: 20, w: 2, h: 0.4 },
      { x: 50, y: 25, w: 0.4, h: 2 },
      { x: 10, y: 30, w: 3, h: 0.5 },
      { x: 30, y: 20, w: 1, h: 1 },
    ]) {
      const marks = [{ id: 'X', kind: 'door', rot: 0, label: '', ...box }]
      const data = (extra: Record<string, unknown>) => ({ floor: 'C1 1F', canvas: { width: 60, height: 40 }, items: [], marks: [{ ...marks[0], ...extra }] })
      const plain = buildScene({ data: data({}), floors: DEMO_FLOORS })
      const linked = buildScene({ data: data({ link: 'C1 2F' }), floors: DEMO_FLOORS })
      const a = must(openingFrame(must(plain.openings[0]), null, size, WALL_THICK_M))
      const b = must(openingFrame(must(linked.openings[0]), must(linked.portals[0]), size, WALL_THICK_M))
      expect([b.along, b.s0, b.s1]).toEqual([a.along, a.s0, a.s1])
      expect(b.s1 - b.s0).toBeCloseTo(must(linked.portals[0]).width)
    }
  })

  it('통로 띠의 방 쪽 끝은 틀 가운데 선에서 안쪽으로 잰 거리다', () => {
    const f = must(openingFrame(opening({ rect: { x: 8, y: 0, w: 4, h: 0.5 } }), null, size, WALL_THICK_M))
    expect(triggerReach({ x: 8, y: 0, w: 4, h: 1 }, f)).toBeCloseTo(1 + WALL_THICK_M / 2)
    expect(triggerReach({ x: 0, y: 0, w: 0, h: 0 }, f)).toBeCloseTo(WALL_THICK_M / 2 + 1)
    const e = must(openingFrame(opening({ side: 'e', rect: { x: 59, y: 5, w: 1, h: 3 } }), null, size, WALL_THICK_M))
    expect(triggerReach({ x: 59, y: 5, w: 1, h: 3 }, e)).toBeCloseTo(1 + WALL_THICK_M / 2)
  })

  it('안내판 글 — 이어진 통로는 「→ 층」, 잠긴 통로는 「층 · 까닭」, 이름이 없으면 종류', () => {
    expect(signText(portal())).toEqual({ main: '→ C1 2F', sub: '반입구' })
    expect(signText(portal({ kind: 'door', label: '동쪽 문', target: 'C2 1F', locked: '비활성 층' }))).toEqual({ main: 'C2 1F · 비활성 층', sub: '동쪽 문' })
    expect(signText(portal({ kind: 'door' })).sub).toBe('문')
  })

  it('통로 너머 복도는 이어지면 강조색, 잠기면 회색을 어둡게 한다', () => {
    const palette = scenePalette('light')
    const open = passageTone({ locked: null }, palette)
    const shut = passageTone({ locked: '없는 층' }, palette)
    expect(open).not.toBe(shut)
    expect(luminance(open)).toBeLessThan(luminance(palette.accent))
    expect(luminance(shut)).toBeLessThan(luminance(palette.locked))
  })
})

describe('DPR 낮추기', () => {
  /** 가짜 화면 틀 — 건 차례대로 다음 틀에 돈다. */
  function fakeFrames() {
    let queue: { id: number; run: () => void }[] = []
    let seq = 0
    return {
      schedule: (run: () => void) => {
        seq += 1
        queue.push({ id: seq, run })
        return seq
      },
      cancel: (id: number) => {
        queue = queue.filter((item) => item.id !== id)
      },
      /** 한 틀 — 앞서 건 것을 돌린 뒤 draw(그 틀의 부르는 쪽 고리)를 돈다. */
      tick(draw?: () => void) {
        const due = queue
        queue = []
        for (const item of due) item.run()
        draw?.()
      },
    }
  }

  it('쉰 틀 보기 — 틀마다 그리면 이어진 틈, 그리지 않은 틀이 끼면 쉰 틈', () => {
    const frames = fakeFrames()
    const watch = new IdleFrameWatch(frames.schedule, frames.cancel)
    const seen: boolean[] = []
    frames.tick(() => seen.push(watch.rendered()))
    for (let i = 0; i < 5; i += 1) frames.tick(() => seen.push(watch.rendered()))
    expect(seen).toEqual([false, false, false, false, false, false])
    // 한 틀을 쉬고 그리면 쉰 틈이다 — 그다음 틀마다 그리면 다시 이어진다.
    frames.tick()
    frames.tick(() => seen.push(watch.rendered()))
    frames.tick(() => seen.push(watch.rendered()))
    expect(seen.slice(-2)).toEqual([true, false])
    watch.stop()
  })

  it('띄엄띄엄 그린 틈(휠 눈금 70 ms)은 몇 번이어도 낮추지 않고, 틀마다 느리게 그린 것만 센다', () => {
    const gov = new DprGovernor(34, 30, 500)
    for (let i = 0; i < 100; i += 1) expect(gov.note(70, false)).toBe(false)
    for (let i = 0; i < 29; i += 1) expect(gov.note(70)).toBe(false)
    expect(gov.note(70, false)).toBe(false)
    for (let i = 0; i < 29; i += 1) expect(gov.note(70)).toBe(false)
    expect(gov.note(70)).toBe(true)
  })

  it('느린 틀이 30번 이어지면 한 번 알리고 다시 센다', () => {
    const gov = new DprGovernor(34, 30, 500)
    for (let i = 0; i < 29; i += 1) expect(gov.note(40)).toBe(false)
    expect(gov.note(40)).toBe(true)
    expect(gov.note(40)).toBe(false)
  })

  it('빠른 틀 · 멈췄다 돌아온 긴 틈은 셈을 처음부터', () => {
    const gov = new DprGovernor(34, 3, 500)
    gov.note(40)
    gov.note(40)
    expect(gov.note(16)).toBe(false)
    gov.note(40)
    gov.note(40)
    expect(gov.note(2000)).toBe(false)
    expect(gov.note(40)).toBe(false)
    expect(gov.note(40)).toBe(false)
    expect(gov.note(40)).toBe(true)
    expect(gov.note(Number.NaN)).toBe(false)
  })
})
