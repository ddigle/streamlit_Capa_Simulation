// Purpose: 시험 — 3D 보기 화면(그리는 쪽은 가짜 Viewer): 첫 그림 갈고리 · 명령 · 시선 데이터 창 · 통로 옮김 · 잠긴 통로 알림 · 자리 고르기 · 둘러보기 · 작은 지도 · 큰 지도 · 큰 지도 설비 찾기 · 순회 · 좁은 칸 · 테(반입 전 · 반출/이설 예정) · 기준일 넘기기 · 순회와 기준일의 이음 · 쓸 수 없음 · 둘러보기 보는 점(밀기 · 옮겨 가기 · 전체 보기) · 화면 읽기 · 누름 확정 · 데이터 창 자리와 높이 · 도면과 잇기(고른 설비로 서기 · 보던 설비 돌려주기).
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { Activity, StrictMode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { shortDay } from '../ui/stlike/dateRange.ts'
import { tipDelayMs, TIP_CHAIN_MS } from '../ui/Tip.tsx'
import { distanceText, panelClear, panelFacts, panelMarks, panelPlace, PANEL_EDGE_PX, PANEL_LIFT_PX, PANEL_PLATE_PX, PANEL_ROWS, unitWords, type PanelReserve } from './DataPanel.tsx'
import { nextDay } from './day.ts'
import { FADE_MS, ORBIT_GLIDE_MS, SNAP_RADIUS_M } from './dims.ts'
import { DEMO_FILLS, DEMO_FLOORS, DEMO_IDS, demoFloor1FData, demoFloor2FData, demoFloorPaintData } from './fixtures.ts'
import { MapFind } from './MapFind.tsx'
import { frontOfPortal, frontOfUnit, mapHit } from './mapPick.ts'
import { luminance, mixHex, scenePalette } from './materials.ts'
import {
  bigMapSize,
  bufferStretch,
  MAP_FIND_GAP_PX,
  MAP_FIND_ROW_MIN_PX,
  MAP_FIND_ROW_PX,
  mapHitText,
  mapRingStyle,
  mapToFloor,
  MAP_PRE_ALPHA,
  MAP_RING_MIN_PX,
  minimapSize,
  nameBoxes,
  PRESS_SLOP_PX,
  tagBoxes,
  tagPlace,
  TAG_MAX_PX,
  TAG_ROOM_PX,
} from './Minimap.tsx'
import { gazeTarget, isFree } from './motion.ts'
import { arrivalPose, buildScene } from './scene.ts'
import Space3DView, { DAY_COMMIT_MS, forgetSpace3DPoses, MINIMAP_NARROW_PX, poseText, SAY_SETTLE_MS, SPACE3D_COMMAND, type Space3DViewProps } from './Space3DView.tsx'
import { SPACE3D_CODES, SPACE3D_TEXT } from './texts.ts'
import { Space3DUnavailable, type FloorScene, type OrbitGoal, type OrbitPose, type Pose, type ScreenPoint, type UnitBox, type ViewMode } from './types.ts'
import { findUnits, unitName } from './unitFind.ts'
import { plateOnScreen, wordsOnScreen } from './walkView.ts'

type FakeViewer = {
  canvas: HTMLCanvasElement
  scenes: FloorScene[]
  modes: ViewMode[]
  poses: Pose[]
  highlights: (string | null)[]
  orbits: [number, number, number][]
  /** 둘러보기 지금 자리(data-orbit 로 나간다) · 옮겨 가기 청함 · 밀기 · 가는 중 · 카메라가 더 움직일 회차 수. */
  orbit: OrbitPose
  glides: [OrbitGoal, number][]
  /** 그림 내리기 청함(설비 · 윗면이 와야 하는 높이). */
  lowered: [string, number][]
  pans: [number, number][]
  gliding: boolean
  moving: number
  picks: [number, number][]
  renders: number
  disposed: boolean
}

const hold = vi.hoisted(() => ({
  made: [] as FakeViewer[],
  fail: null as Error | null,
  pick: null as string | null,
  /** 설 자리가 없다고 흉내 낼 설비 id(비면 진짜 셈 그대로). */
  noStand: null as string | null,
  point: { x: 200, y: 150, visible: true } as ScreenPoint,
}))

vi.mock('./renderer.ts', () => ({
  createViewer: (canvas: HTMLCanvasElement) => {
    if (hold.fail) throw hold.fail
    const fake: FakeViewer = {
      canvas,
      scenes: [],
      modes: [],
      poses: [],
      highlights: [],
      orbits: [],
      orbit: { x: 30, y: 20, az: 1.5708, el: 0.95, dist: 60 },
      glides: [],
      lowered: [],
      pans: [],
      gliding: false,
      moving: 0,
      picks: [],
      renders: 0,
      disposed: false,
    }
    hold.made.push(fake)
    return {
      setScene: (scene: FloorScene) => void fake.scenes.push(scene),
      setTheme: () => undefined,
      setMode: (mode: ViewMode) => void fake.modes.push(mode),
      setPose: (pose: Pose) => void fake.poses.push(pose),
      orbit: (dx: number, dy: number, zoom: number) => void fake.orbits.push([dx, dy, zoom]),
      orbitPose: () => fake.orbit,
      glideOrbit: (goal: OrbitGoal, ms: number) => void fake.glides.push([goal, ms]),
      lowerOrbit: (id: string, topPx: number) => void fake.lowered.push([id, topPx]),
      pan: (dx: number, dy: number) => void fake.pans.push([dx, dy]),
      step: () => {
        if (fake.moving <= 0) return false
        fake.moving -= 1
        return true
      },
      get gliding() {
        return fake.gliding
      },
      setHighlight: (id: string | null) => void fake.highlights.push(id),
      project: () => hold.point,
      pickAt: (x: number, y: number) => {
        fake.picks.push([x, y])
        return hold.pick
      },
      setPins: () => undefined,
      pinScreens: () => [],
      resize: () => undefined,
      render: () => {
        fake.renders += 1
      },
      info: { drawCalls: 7, triangles: 1234, frameMs: 1 },
      dispose: () => {
        fake.disposed = true
      },
    }
  },
}))

vi.mock('./mapPick.ts', async (importOriginal) => {
  const real = await importOriginal<typeof import('./mapPick.ts')>()
  const standIn: typeof real.frontOfUnit = (unit, from, scene) => (hold.noStand === unit.id ? null : real.frontOfUnit(unit, from, scene))
  return { ...real, frontOfUnit: standIn }
})

const SCENE_1F = buildScene({ data: demoFloor1FData(), floors: DEMO_FLOORS })
const SCENE_2F = buildScene({ data: demoFloor2FData(), floors: DEMO_FLOORS })

function mount(overrides: Partial<Space3DViewProps> = {}) {
  const travels: [string, string][] = []
  const notices: [string, string, string][] = []
  const offs: string[] = []
  const props: Space3DViewProps = {
    data: demoFloor1FData(),
    floors: DEMO_FLOORS,
    theme: 'light',
    arrivalFrom: null,
    onTravel: (param, from) => void travels.push([param, from]),
    onNotice: (kind, code, text) => void notices.push([kind, code, text]),
    onUnavailable: (text) => void offs.push(text),
    ...overrides,
  }
  const view = render(<Space3DView {...props} />)
  const box = () => view.getByTestId('capa-space3d')
  const send = (detail: Record<string, unknown>) => act(() => void box().dispatchEvent(new CustomEvent(SPACE3D_COMMAND, { detail })))
  return { view, box, send, travels, notices, offs, props }
}

/** 상태 줄이 접기 수를 넘는 설비 하나를 둔 합성 층. */
function manyFacts() {
  // 합성 층에서 줄이 가장 많고 비가동 구간이 없는 설비에 비가동 구간을 하나 실어 줄을 하나 늘린다(단계 줄은 칩과 겹쳐 걸러짐).
  const data = demoFloor1FData()
  const base = [...SCENE_1F.units].filter((item) => !item.facts.some((fact) => fact.name === '비가동')).sort((a, b) => panelFacts(b).length - panelFacts(a).length)[0]
  const item = (data['items'] as Record<string, unknown>[]).find((row) => row['id'] === base?.id)
  if (!item) throw new Error('늘릴 설비가 없다')
  item['offline'] = [['2026-12-05', null]]
  const scene = buildScene({ data, floors: DEMO_FLOORS })
  const many = scene.units.find((unit) => unit.id === item['id'])
  const manyRows = many ? panelFacts(many).length : 0
  if (!many || manyRows <= PANEL_ROWS) throw new Error(`합성 층에 상태 줄이 ${PANEL_ROWS}줄 넘는 설비가 없다`)
  return { data, scene, many, manyRows }
}

/** 통로 앞 · 안쪽으로 d m 들어온 자리에서 통로를 바라봄. */
function facing(portalCenter: { x: number; y: number }, normal: { x: number; y: number }, d: number): Pose {
  return { x: portalCenter.x + normal.x * d, y: portalCenter.y + normal.y * d, yaw: Math.atan2(-normal.y, -normal.x), pitch: 0 }
}

/** 설비 하나를 d m(기본 3 m) 앞에서 바라보는 빈 자리(네 쪽 가운데 처음 빈 곳). */
function lookingAt(scene: FloorScene, d = 3): { id: string; pose: Pose } {
  for (const unit of scene.units) {
    const { x, y, w, h } = unit.rect
    const tries: Pose[] = [
      { x: x + w / 2, y: y - d, yaw: Math.PI / 2, pitch: 0 },
      { x: x + w / 2, y: y + h + d, yaw: -Math.PI / 2, pitch: 0 },
      { x: x - d, y: y + h / 2, yaw: 0, pitch: 0 },
      { x: x + w + d, y: y + h / 2, yaw: Math.PI, pitch: 0 },
    ]
    const pose = tries.find((item) => isFree(item.x, item.y, scene))
    if (pose) return { id: unit.id, pose }
  }
  throw new Error('바라볼 설비가 없다')
}

/** 합성 층의 설비 하나. */
function unitOf(scene: FloorScene, id: string): UnitBox {
  const unit = scene.units.find((item) => item.id === id)
  if (!unit) throw new Error(`${id} 가 없다`)
  return unit
}

/** 도면 자리(tx, ty)에서 가까운 차례로 훑은 빈 바닥 — 큰 지도에서도 통로 · 설비가 아닌 바닥으로 짚히는 곳. */
function farFree(scene: FloorScene, tx: number, ty: number): { x: number; y: number } {
  for (let r = 0; r < 30; r += 0.25) {
    for (let a = 0; a < 16; a += 1) {
      const x = tx + r * Math.cos((a * Math.PI) / 8)
      const y = ty + r * Math.sin((a * Math.PI) / 8)
      if (isFree(x, y, scene) && mapHit(x, y, scene, 1)?.kind === 'floor') return { x, y }
    }
  }
  throw new Error('빈 바닥이 없다')
}

beforeEach(() => {
  hold.made = []
  hold.fail = null
  hold.pick = null
  hold.noStand = null
  hold.point = { x: 200, y: 150, visible: true }
  forgetSpace3DPoses()
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

/** 지도 캔버스(fit 크기 내용 칸을 도면이 꽉 채움)의 도면 m 자리 → 누를 화면 자리. */
function fitPoint(scene: FloorScene, fit: { w: number; h: number }, x: number, y: number): { clientX: number; clientY: number } {
  return { clientX: (x * fit.w) / scene.size.w, clientY: (y * fit.h) / scene.size.h }
}

/** 큰 지도 — 시험 창은 칸을 재지 못해 BIG_MAP_FALLBACK 자리에 맞춘다. */
function bigMapPoint(scene: FloorScene, x: number, y: number): { clientX: number; clientY: number } {
  return fitPoint(scene, bigMapSize(scene.size, { w: 0, h: 0, top: 0 }), x, y)
}

/** 누르고 뗀다 — 같은 손 · 같은 자리. */
function press(node: Element, init: Record<string, unknown>): void {
  const hand = { pointerId: 9, button: 0, ...init }
  fireEvent.pointerDown(node, hand)
  fireEvent.pointerUp(node, hand)
}

/** 브라우저의 누름 한 번 — mousedown 이 막히지 않았을 때만 눌린 것에 초점을 주고, 같은 자리에서 떼면 누름(click)이 온다. */
function pressBy(node: HTMLElement, pointerType: 'mouse' | 'touch'): void {
  fireEvent.pointerDown(node, { button: 0, pointerId: 3, pointerType })
  const free = fireEvent.mouseDown(node, { button: 0 })
  if (free) act(() => node.focus())
  fireEvent.pointerUp(node, { button: 0, pointerId: 3, pointerType })
  fireEvent.click(node)
}

describe('3D 보기 화면', () => {
  it('처음 서면 그리는 쪽을 늦게 불러 장면 · 보는 법을 걸고, 첫 그림 뒤 탐침 갈고리를 단다', async () => {
    const { box } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const viewer = hold.made[0]
    expect(viewer?.scenes.at(-1)?.floorLabel).toBe('C1 1F')
    expect(viewer?.modes).toContain('walk')
    expect(viewer?.canvas.isConnected).toBe(true)
    expect(box().dataset['floor']).toBe('C1 1F')
    expect(box().dataset['mode']).toBe('walk')
    expect(box().dataset['portals']).toBe(String(SCENE_1F.portals.length))
    expect(box().dataset['info']).toBe('7,1234')
    expect(box().dataset['pose']).toBe(poseText(SCENE_1F.spawn))
    expect(box().getAttribute('tabindex')).toBe('0')
    expect(box().querySelector('[data-testid="capa-space3d-minimap"]')).toBeTruthy()
  })

  it('명령 pose 로 선 자리에서 시선이 향한 설비 위에 데이터 창이 뜬다 — 이름 · 단계 칩 · 상태 줄 · 거리', async () => {
    const { view, box, send } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const { id, pose } = lookingAt(SCENE_1F)
    send({ act: 'pose', ...pose })
    await waitFor(() => expect(box().dataset['gaze']).toBe(id))
    expect(box().dataset['pose']).toBe(poseText(pose))
    const unit = SCENE_1F.units.find((item) => item.id === id)
    const panel = view.getByTestId('capa-space3d-panel')
    expect(panel.dataset['unit']).toBe(id)
    expect(panel.textContent).toContain(unit?.label || id)
    expect(panel.textContent).toContain(unit?.stage ?? '')
    expect(panel.textContent).toContain('3 m')
    const shown = Math.min(PANEL_ROWS, unit ? panelFacts(unit).length : 0)
    expect(panel.querySelectorAll('.capa-space3d-fact')).toHaveLength(shown)
    // 단계는 머리 칩 하나로만 선다(같은 값의 「단계」 줄을 거름).
    expect([...panel.querySelectorAll('.capa-space3d-fact dt')].map((cell) => cell.textContent)).not.toContain('단계')
    expect(hold.made[0]?.highlights.at(-1)).toBe(id)
    // 창 자리는 그림 자리(project)를 따라간다.
    expect(panel.style.transform).toMatch(/^translate\(/)
  })

  it('상태 줄이 10줄을 넘으면 10줄까지 보이고 나머지는 「n줄 더 보기」 로 편다', async () => {
    const { data, scene, many, manyRows } = manyFacts()
    const { view, box, send } = mount({ data })
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const target = lookingAt({ ...scene, units: [many] })
    send({ act: 'pose', ...target.pose })
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(many.id))
    expect(view.getByTestId('capa-space3d-panel').querySelectorAll('.capa-space3d-fact')).toHaveLength(PANEL_ROWS)
    fireEvent.click(view.getByText(SPACE3D_TEXT.more(manyRows - PANEL_ROWS)))
    expect(view.getByTestId('capa-space3d-panel').querySelectorAll('.capa-space3d-fact')).toHaveLength(manyRows)
    expect(view.getByText(SPACE3D_TEXT.less)).toBeTruthy()
  })

  it('걸어서 연결된 통로 띠에 들면 덮개를 덮은 뒤 옮김을 한 번 청한다(떠나는 층 이름과 함께)', async () => {
    const { box, send, travels } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const open = SCENE_1F.portals.find((portal) => portal.locked === null)
    if (!open) throw new Error('열린 통로가 없다')
    send({ act: 'pose', ...facing(open.center, open.normal, 4) })
    send({ act: 'walk', forward: 1, ms: 3000 })
    expect(box().querySelector('.capa-space3d-fade')?.hasAttribute('data-on')).toBe(true)
    await waitFor(() => expect(travels).toEqual([[open.targetParam, 'C1 1F']]))
    // 덮인 동안은 더 걷지 않고, 다시 청하지 않는다.
    send({ act: 'walk', forward: -1, ms: 1000 })
    send({ act: 'walk', forward: 1, ms: 1000 })
    await new Promise((resolve) => setTimeout(resolve, 350))
    expect(travels).toHaveLength(1)
  })

  it('옮기지 않았다고 답하면 덮개를 곧바로 걷고, 띠를 벗어났다 다시 들 때 또 청한다', async () => {
    const travels: string[] = []
    const { box, send } = mount({
      onTravel: (param) => {
        travels.push(param)
        return false
      },
    })
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const open = SCENE_1F.portals.find((portal) => portal.locked === null)
    if (!open) throw new Error('열린 통로가 없다')
    send({ act: 'pose', ...facing(open.center, open.normal, 4) })
    send({ act: 'walk', forward: 1, ms: 3000 })
    await waitFor(() => expect(travels).toHaveLength(1))
    await waitFor(() => expect(box().querySelector('.capa-space3d-fade')?.hasAttribute('data-on')).toBe(false))
    send({ act: 'walk', forward: 1, ms: 500 })
    expect(travels).toHaveLength(1)
    send({ act: 'walk', forward: -1, ms: 1500 })
    send({ act: 'walk', forward: 1, ms: 2000 })
    await waitFor(() => expect(travels).toHaveLength(2))
  })

  it('잠긴 통로는 옮기지 않고 알림을 한 번 낸다 — 띠를 벗어날 때까지 다시 내지 않는다', async () => {
    const { box, send, travels, notices } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const locked = SCENE_1F.portals.find((portal) => portal.locked !== null && portal.markId === 'DEMO-MK-DR1') ?? SCENE_1F.portals.find((portal) => portal.locked !== null)
    if (!locked) throw new Error('잠긴 통로가 없다')
    send({ act: 'pose', ...facing(locked.center, locked.normal, 4) })
    send({ act: 'walk', forward: 1, ms: 3000 })
    expect(notices).toEqual([['info', SPACE3D_CODES.portal, SPACE3D_TEXT.portalLocked(locked.target, locked.locked ?? '')]])
    send({ act: 'walk', forward: 1, ms: 500 })
    expect(notices).toHaveLength(1)
    send({ act: 'walk', forward: -1, ms: 2000 })
    send({ act: 'walk', forward: 1, ms: 2500 })
    expect(notices).toHaveLength(2)
    expect(box().querySelector('.capa-space3d-fade')?.hasAttribute('data-on')).toBe(false)
    expect(travels).toEqual([])
  })

  it('통로로 닿은 층은 떠나온 층의 통로 앞에 서고, 다른 길로 연 층은 그 층에서 마지막에 선 자리에 선다', async () => {
    const first = mount({ data: demoFloor2FData(), arrivalFrom: 'C1 1F' })
    await waitFor(() => expect(first.box().dataset['ready']).toBe('1'))
    expect(first.box().dataset['pose']).toBe(poseText(arrivalPose(SCENE_2F, 'C1 1F')))
    const { pose } = lookingAt(SCENE_2F)
    first.send({ act: 'pose', ...pose })
    first.view.unmount()
    expect(hold.made[0]?.disposed).toBe(true)

    const again = mount({ data: demoFloor2FData() })
    await waitFor(() => expect(again.box().dataset['ready']).toBe('1'))
    expect(again.box().dataset['pose']).toBe(poseText(pose))
  })

  it('같은 층의 새 답(색 기준 등)은 장면을 다시 걸되 선 자리를 지킨다', async () => {
    const { view, box, send, props } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const { pose } = lookingAt(SCENE_1F)
    send({ act: 'pose', ...pose })
    view.rerender(<Space3DView {...props} data={{ ...demoFloor1FData(), epoch: 'demo-c1-1f|2' }} />)
    await waitFor(() => expect(hold.made[0]?.scenes.length).toBeGreaterThan(1))
    expect(box().dataset['pose']).toBe(poseText(pose))
  })

  it('둘러보기 — 보는 법을 바꾸면 그리는 쪽에 걸고, 누른 설비에 데이터 창 · 빈 곳 누름과 Esc 로 닫는다', async () => {
    const { view, box, send } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    expect(box().dataset['mode']).toBe('orbit')
    expect(hold.made[0]?.modes.at(-1)).toBe('orbit')
    expect(box().querySelector('.capa-space3d-aim')).toBeNull()

    const target = SCENE_1F.units[0]?.id ?? ''
    hold.pick = target
    const stage = box().querySelector('.capa-space3d-stage') as HTMLElement
    fireEvent.pointerDown(stage, { button: 0, pointerId: 1, clientX: 50, clientY: 60 })
    fireEvent.pointerUp(stage, { button: 0, pointerId: 1, clientX: 51, clientY: 60 })
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(target))
    expect(box().dataset['gaze']).toBe(target)
    expect(hold.made[0]?.picks.at(-1)).toEqual([51, 60])

    // 끌기는 돌리기다(누름이 아니다).
    fireEvent.pointerDown(stage, { button: 0, pointerId: 2, clientX: 50, clientY: 60 })
    fireEvent.pointerMove(stage, { button: 0, pointerId: 2, clientX: 80, clientY: 70 })
    fireEvent.pointerUp(stage, { button: 0, pointerId: 2, clientX: 80, clientY: 70 })
    expect(hold.made[0]?.orbits.at(-1)).toEqual([30, 10, 0])
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(target)

    fireEvent.keyDown(box(), { key: 'Escape', code: 'Escape' })
    await waitFor(() => expect(view.queryByTestId('capa-space3d-panel')).toBeNull())

    send({ act: 'pick', id: target })
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(target))
    hold.pick = null
    fireEvent.pointerDown(stage, { button: 0, pointerId: 3, clientX: 10, clientY: 10 })
    fireEvent.pointerUp(stage, { button: 0, pointerId: 3, clientX: 10, clientY: 10 })
    await waitFor(() => expect(view.queryByTestId('capa-space3d-panel')).toBeNull())

    send({ act: 'mode', mode: 'walk' })
    expect(box().dataset['mode']).toBe('walk')
  })

  it('키는 칸에 초점이 있을 때만 받는다 — 페이지에 친 키로는 걷지 않는다', async () => {
    const { box } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const before = box().dataset['pose']
    fireEvent.keyDown(document.body, { code: 'KeyW', key: 'w' })
    await new Promise((resolve) => setTimeout(resolve, 120))
    expect(box().dataset['pose']).toBe(before)
    fireEvent.keyUp(document.body, { code: 'KeyW', key: 'w' })

    box().focus()
    fireEvent.keyDown(box(), { code: 'KeyW', key: 'w' })
    await waitFor(() => expect(box().dataset['pose']).not.toBe(before))
    fireEvent.keyUp(box(), { code: 'KeyW', key: 'w' })
  })

  it('통로로 옮겨 칸이 새로 서면 떠나온 칸의 초점을 이어받아 곧바로 키로 걷는다', async () => {
    const travels: string[] = []
    const props: Space3DViewProps = {
      data: demoFloor1FData(),
      floors: DEMO_FLOORS,
      theme: 'light',
      arrivalFrom: null,
      onTravel: (param) => {
        travels.push(param)
        return true
      },
      onNotice: () => undefined,
      onUnavailable: () => undefined,
    }
    const view = render(<Space3DView key="C1-1F" {...props} />)
    const box = () => view.getByTestId('capa-space3d')
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const open = SCENE_1F.portals.find((portal) => portal.locked === null)
    if (!open) throw new Error('열린 통로가 없다')
    act(() => box().focus())
    act(() => void box().dispatchEvent(new CustomEvent(SPACE3D_COMMAND, { detail: { act: 'pose', ...facing(open.center, open.normal, 4) } })))
    act(() => void box().dispatchEvent(new CustomEvent(SPACE3D_COMMAND, { detail: { act: 'walk', forward: 1, ms: 3000 } })))
    await waitFor(() => expect(travels).toEqual([open.targetParam]))
    view.rerender(<Space3DView key="C1-2F" {...props} data={demoFloor2FData()} arrivalFrom="C1 1F" />)
    await waitFor(() => expect(box().dataset['floor']).toBe('C1 2F'))
    expect(document.activeElement).toBe(box())
    const before = box().dataset['pose']
    fireEvent.keyDown(box(), { code: 'KeyW', key: 'w' })
    await waitFor(() => expect(box().dataset['pose']).not.toBe(before))
    fireEvent.keyUp(box(), { code: 'KeyW', key: 'w' })
    // 다른 길로 연 층(통로가 아님)은 초점을 빼앗지 않는다.
    act(() => (document.activeElement as HTMLElement | null)?.blur())
    view.rerender(<Space3DView key="C1-1F-again" {...props} />)
    await waitFor(() => expect(box().dataset['floor']).toBe('C1 1F'))
    expect(document.activeElement).not.toBe(box())
  })

  it('보는 법 두 칸을 마우스로 바꾸면 초점이 칸으로 돌아와 걷고, 키로 고르면 그 칸에 둔다', async () => {
    const { view, box } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const orbit = view.getByLabelText(SPACE3D_TEXT.orbit)
    const walk = view.getByLabelText(SPACE3D_TEXT.walk)
    fireEvent.pointerDown(orbit)
    act(() => orbit.focus())
    fireEvent.click(orbit)
    expect(box().dataset['mode']).toBe('orbit')
    fireEvent.pointerDown(walk)
    act(() => walk.focus())
    fireEvent.click(walk)
    expect(box().dataset['mode']).toBe('walk')
    expect(document.activeElement).toBe(box())
    const before = box().dataset['pose']
    fireEvent.keyDown(box(), { code: 'KeyW', key: 'w' })
    await waitFor(() => expect(box().dataset['pose']).not.toBe(before))
    fireEvent.keyUp(box(), { code: 'KeyW', key: 'w' })
    // 키로 고른 것(radio 묶음 이동)은 초점을 옮기지 않는다.
    act(() => walk.focus())
    fireEvent.keyDown(walk, { code: 'ArrowRight', key: 'ArrowRight' })
    await waitFor(() => expect(box().dataset['mode']).toBe('orbit'))
    expect(document.activeElement).toBe(orbit)
    // 이미 고른 칸을 다시 눌러도(값이 그대로라 바뀜 사건이 없음) 마우스면 칸으로 돌아오고, 키면 그 칸에 둔다.
    fireEvent.keyDown(orbit, { code: 'Space', key: ' ' })
    fireEvent.click(orbit)
    expect(document.activeElement).toBe(orbit)
    pressBy(orbit, 'mouse')
    expect(box().dataset['mode']).toBe('orbit')
    expect(document.activeElement).toBe(box())
  })

  it('덮개 도중 화면이 숨었다 돌아오면(Activity) 덮개를 걷고 다시 걷는다 — 옮김은 띠를 벗어났다 다시 들 때 청한다', async () => {
    const travels: string[] = []
    const props: Space3DViewProps = {
      data: demoFloor1FData(),
      floors: DEMO_FLOORS,
      theme: 'light',
      arrivalFrom: null,
      onTravel: (param) => {
        travels.push(param)
        return true
      },
      onNotice: () => undefined,
      onUnavailable: () => undefined,
    }
    const tree = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <Space3DView {...props} />
      </Activity>
    )
    const view = render(tree('visible'))
    const box = () => view.getByTestId('capa-space3d')
    const send = (detail: Record<string, unknown>) => act(() => void box().dispatchEvent(new CustomEvent(SPACE3D_COMMAND, { detail })))
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const open = SCENE_1F.portals.find((portal) => portal.locked === null)
    if (!open) throw new Error('열린 통로가 없다')
    send({ act: 'pose', ...facing(open.center, open.normal, 4) })
    send({ act: 'walk', forward: 1, ms: 3000 })
    const fade = () => view.container.querySelector('.capa-space3d-fade')?.hasAttribute('data-on')
    expect(fade()).toBe(true)
    view.rerender(tree('hidden'))
    view.rerender(tree('visible'))
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    await new Promise((resolve) => setTimeout(resolve, FADE_MS + 100))
    expect(travels).toEqual([])
    expect(fade()).toBe(false)
    const before = box().dataset['pose']
    send({ act: 'walk', forward: -1, ms: 1500 })
    expect(box().dataset['pose']).not.toBe(before)
    send({ act: 'walk', forward: 1, ms: 2500 })
    await waitFor(() => expect(travels).toEqual([open.targetParam]))
  })

  it('작은 지도 — 누르고 뗀 자리로 옮기고, 끈 누름 · 취소된 누름 · 누르기만 · 다른 손 · 오른쪽 단추는 옮기지 않으며, 설비 위는 옮기지 않는다', async () => {
    const { view, box } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const map = view.getByTestId('capa-space3d-minimap')
    const fit = minimapSize(SCENE_1F.size)
    const free = lookingAt(SCENE_1F).pose
    const at = fitPoint(SCENE_1F, fit, free.x, free.y)
    const start = box().dataset['pose']
    const down = (init: Record<string, unknown> = {}) => fireEvent.pointerDown(map, { pointerId: 1, button: 0, ...at, ...init })
    const move = (dx: number) => fireEvent.pointerMove(map, { pointerId: 1, clientX: at.clientX + dx, clientY: at.clientY })
    const up = (init: Record<string, unknown> = {}) => fireEvent.pointerUp(map, { pointerId: 1, button: 0, ...at, ...init })

    // 누르기만 — 떼기 전에는 그대로다.
    down()
    expect(box().dataset['pose']).toBe(start)
    // 끌면(오간 거리를 더해 문턱 이상) 제자리로 돌아와 떼도 고르지 않는다.
    move(10)
    move(0)
    up()
    expect(box().dataset['pose']).toBe(start)
    down()
    move(PRESS_SLOP_PX / 2)
    move(0)
    up()
    expect(box().dataset['pose']).toBe(start)
    // 취소된 누름(손가락으로 쓸면 브라우저가 페이지를 굴리며 낸다)은 뒤따라온 뗌으로도 고르지 않는다.
    down()
    fireEvent.pointerCancel(map, { pointerId: 1 })
    up()
    expect(box().dataset['pose']).toBe(start)
    // 다른 손의 뗌 · 오른쪽 단추.
    down()
    up({ pointerId: 2 })
    expect(box().dataset['pose']).toBe(start)
    fireEvent.pointerCancel(map, { pointerId: 1 })
    down({ button: 2 })
    up({ button: 2 })
    expect(box().dataset['pose']).toBe(start)
    // 문턱 아래로 움직인 누름은 뗀 자리로 간다.
    down({ clientX: at.clientX - PRESS_SLOP_PX + 1 })
    fireEvent.pointerMove(map, { pointerId: 1, ...at })
    up()
    expect(box().dataset['pose']?.startsWith(`${free.x.toFixed(2)},${free.y.toFixed(2)},`)).toBe(true)

    const busy = SCENE_1F.units[0]
    if (!busy) throw new Error('설비가 없다')
    const before = box().dataset['pose']
    press(map, fitPoint(SCENE_1F, fit, busy.rect.x + busy.rect.w / 2, busy.rect.y + busy.rect.h / 2))
    expect(box().dataset['pose']).toBe(before)
  })

  it.each([
    ['테두리가 내용 칸을 줄인 꼴(border-box — 내용 칸 = style - 2)', -2],
    ['내용 칸이 style 과 같은 꼴(content-box)', 0],
  ])('작은 지도 · 큰 지도 누름은 보이는 그림 자리(내용 칸 기준)에 선다, 먼 구석까지 — %s', async (_name, shrink) => {
    // 시험 창은 크기를 재지 못한다 — 두 지도 캔버스만 테두리 1px · 내용 칸 크기 · 뷰 자리를 흉내 낸다.
    const isMap = (node: Element) => node.classList.contains('capa-space3d-minimap') || node.classList.contains('capa-space3d-map-plan')
    const styled = (node: HTMLElement, side: 'width' | 'height') => Number.parseFloat(node.style[side]) || 0
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(function (this: HTMLElement) {
      return isMap(this) ? styled(this, 'width') + shrink : 0
    })
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return isMap(this) ? styled(this, 'height') + shrink : 0
    })
    vi.spyOn(HTMLElement.prototype, 'clientLeft', 'get').mockImplementation(function (this: HTMLElement) {
      return isMap(this) ? 1 : 0
    })
    vi.spyOn(HTMLElement.prototype, 'clientTop', 'get').mockImplementation(function (this: HTMLElement) {
      return isMap(this) ? 1 : 0
    })
    const at = { left: 30, top: 40 }
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
      const left = isMap(this) ? at.left : 0
      const top = isMap(this) ? at.top : 0
      return { left, top, right: left, bottom: top, width: 0, height: 0, x: left, y: top, toJSON: () => ({}) } as DOMRect
    })
    /** 내용 칸이 보이는 그림 — 도면 m 자리를 그 칸에서 누를 뷰 자리로. */
    const aim = (canvas: HTMLElement, x: number, y: number) => ({
      clientX: at.left + 1 + (x * canvas.clientWidth) / SCENE_1F.size.w,
      clientY: at.top + 1 + (y * canvas.clientHeight) / SCENE_1F.size.h,
    })
    const near = (pose: string | undefined, x: number, y: number) => {
      const [px, py] = (pose ?? '').split(',').map(Number)
      return Math.hypot((px ?? Number.NaN) - x, (py ?? Number.NaN) - y)
    }
    const corner = farFree(SCENE_1F, SCENE_1F.size.w * 0.93, SCENE_1F.size.h * 0.9)
    const { view, box, send } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const mini = view.getByTestId('capa-space3d-minimap')
    press(mini, aim(mini, corner.x, corner.y))
    await waitFor(() => expect(near(box().dataset['pose'], corner.x, corner.y)).toBeLessThan(0.01))

    const middle = farFree(SCENE_1F, SCENE_1F.size.w * 0.5, SCENE_1F.size.h * 0.5)
    send({ act: 'pose', x: middle.x, y: middle.y, yaw: 0.4, pitch: 0 })
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const plan = view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    press(plan, aim(plan, corner.x, corner.y))
    await waitFor(() => expect(near(box().dataset['pose'], corner.x, corner.y)).toBeLessThan(0.01))
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
  })

  it('WebGL 을 열 수 없거나 문맥을 잃으면 쉬운 말 한 문장으로 알리고, 스스로 내려갈 때는 알리지 않는다', async () => {
    hold.fail = new Space3DUnavailable('WebGL 없음')
    const failed = mount()
    await waitFor(() => expect(failed.offs).toEqual([SPACE3D_TEXT.unavailable]))
    failed.view.unmount()

    hold.fail = null
    const lost = mount()
    await waitFor(() => expect(lost.box().dataset['ready']).toBe('1'))
    act(() => void hold.made[0]?.canvas.dispatchEvent(new Event('webglcontextlost', { cancelable: true })))
    expect(lost.offs).toEqual([SPACE3D_TEXT.contextLost])
    lost.view.unmount()

    const quiet = mount()
    await waitFor(() => expect(quiet.box().dataset['ready']).toBe('1'))
    const canvas = hold.made.at(-1)?.canvas
    quiet.view.unmount()
    expect(hold.made.at(-1)?.disposed).toBe(true)
    expect(canvas?.isConnected).toBe(false)
    canvas?.dispatchEvent(new Event('webglcontextlost', { cancelable: true }))
    expect(quiet.offs).toEqual([])
  })

  it('「지도」 단추 · M 으로 큰 지도를 열고 닫는다 — 연 동안 작은 지도는 걷히고 걷기 키는 쉬며, Esc 는 큰 지도부터 닫는다', async () => {
    const { view, box, send } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const toggle = view.getByTestId('capa-space3d-map-toggle')
    expect(toggle.getAttribute('aria-pressed')).toBe('false')
    expect(toggle.textContent).toContain(SPACE3D_TEXT.map)
    expect(box().querySelector('.capa-space3d-head')?.contains(toggle)).toBe(true)

    // 마우스로 누르면 열리고 초점이 칸으로 돌아온다.
    fireEvent.pointerDown(toggle)
    fireEvent.click(toggle)
    expect(toggle.getAttribute('aria-pressed')).toBe('true')
    expect(box().dataset['map']).toBe('1')
    expect(view.getByTestId('capa-space3d-map')).toBeTruthy()
    expect(view.queryByTestId('capa-space3d-minimap')).toBeNull()
    expect(document.activeElement).toBe(box())

    // 연 동안 걷기 키는 받지 않는다.
    const before = box().dataset['pose']
    fireEvent.keyDown(box(), { code: 'KeyW', key: 'w' })
    await new Promise((resolve) => setTimeout(resolve, 120))
    expect(box().dataset['pose']).toBe(before)
    fireEvent.keyUp(box(), { code: 'KeyW', key: 'w' })

    // M 으로 닫고 다시 연다(Ctrl · Alt 와 함께면 받지 않고, 누르고 있는 되풀이는 한 번).
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    expect(box().dataset['map']).toBeUndefined()
    expect(view.getByTestId('capa-space3d-minimap')).toBeTruthy()
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm', ctrlKey: true })
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm', altKey: true })
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'ㅡ' })
    expect(view.getByTestId('capa-space3d-map')).toBeTruthy()
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm', repeat: true })
    expect(view.getByTestId('capa-space3d-map')).toBeTruthy()

    // 둘러보기에서 누른 데이터 창이 있어도 Esc 는 큰 지도부터 닫고, 다음 Esc 가 데이터 창을 닫는다.
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    const target = SCENE_1F.units[0]?.id ?? ''
    send({ act: 'pick', id: target })
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(target))
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    expect(view.getByTestId('capa-space3d-map')).toBeTruthy()
    fireEvent.keyDown(box(), { key: 'Escape', code: 'Escape' })
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(target)
    fireEvent.keyDown(box(), { key: 'Escape', code: 'Escape' })
    await waitFor(() => expect(view.queryByTestId('capa-space3d-panel')).toBeNull())

    // 키로 누른 단추는 초점을 그 자리에 두고, 단추 위의 M · Esc 도 받는다. 칸 밖에서 친 M 은 받지 않는다.
    act(() => toggle.focus())
    fireEvent.keyDown(toggle, { code: 'Enter', key: 'Enter' })
    fireEvent.click(toggle)
    expect(view.getByTestId('capa-space3d-map')).toBeTruthy()
    expect(document.activeElement).toBe(toggle)
    fireEvent.keyDown(toggle, { code: 'KeyM', key: 'm' })
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    fireEvent.keyDown(toggle, { code: 'KeyM', key: 'm' })
    fireEvent.keyDown(toggle, { key: 'Escape', code: 'Escape' })
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    fireEvent.keyDown(document.body, { code: 'KeyM', key: 'm' })
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
  })

  it('Esc 는 초점이 머리 조각 · 데이터 창 단추에 있어도 큰 지도 → 데이터 창 차례로 닫는다 — 사라진 칸에 있던 초점은 3D 칸으로 돌아온다', async () => {
    const { data, many, manyRows } = manyFacts()
    const { view, box, send } = mount({ data })
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const target = SCENE_1F.units[0]?.id ?? ''
    send({ act: 'pick', id: target })
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(target))
    const toggle = view.getByTestId('capa-space3d-map-toggle')
    act(() => toggle.focus())
    fireEvent.click(toggle)
    fireEvent.keyDown(toggle, { key: 'Escape', code: 'Escape' })
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(target)
    expect(document.activeElement).toBe(toggle)
    fireEvent.keyDown(toggle, { key: 'Escape', code: 'Escape' })
    await waitFor(() => expect(view.queryByTestId('capa-space3d-panel')).toBeNull())

    send({ act: 'pick', id: many.id })
    const more = await view.findByText(SPACE3D_TEXT.more(manyRows - PANEL_ROWS))
    act(() => more.focus())
    fireEvent.keyDown(more, { key: 'Escape', code: 'Escape' })
    await waitFor(() => expect(view.queryByTestId('capa-space3d-panel')).toBeNull())
    expect(document.activeElement).toBe(box())
  })

  it('M 은 초점이 머리 조각(보는 법)에 있어도 큰 지도를 열고 닫는다 — 머리에 끼운 글 칸에 친 m 은 글자로 둔다', async () => {
    const { view, box } = mount({ lead: <input aria-label="DEMO 글 칸" /> })
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const radio = view.getByLabelText(SPACE3D_TEXT.orbit)
    act(() => radio.focus())
    fireEvent.keyDown(radio, { code: 'KeyM', key: 'm' })
    expect(view.getByTestId('capa-space3d-map')).toBeTruthy()
    fireEvent.keyDown(radio, { code: 'KeyM', key: 'm' })
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    fireEvent.keyDown(view.getByLabelText('DEMO 글 칸'), { code: 'KeyM', key: 'm' })
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
  })

  it('F · [ · ] · 0 도 M 과 같이 초점이 머리 조각(보는 법)에 있어도 듣고, 머리에 끼운 글 칸에 친 글자는 글자로 둔다', async () => {
    const days: string[] = []
    const data = { ...demoFloor1FData(), asOf: '2026-12-15', today: '2026-12-15', asOfMin: '2025-12-15', asOfMax: '2027-12-15' }
    const { view, box } = mount({ data, onAsOf: (day) => void days.push(day), lead: <input aria-label="DEMO 글 칸" /> })
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const field = view.getByLabelText('DEMO 글 칸')
    for (const [code, key] of [['KeyF', 'f'], ['BracketRight', ']'], ['Digit0', '0']] as const) expect(fireEvent.keyDown(field, { code, key })).toBe(true)
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    expect(box().dataset['asof']).toBe('2026-12-15')

    const radio = view.getByLabelText(SPACE3D_TEXT.orbit)
    act(() => radio.focus())
    fireEvent.click(radio)
    expect(box().dataset['mode']).toBe('orbit')
    expect(fireEvent.keyDown(radio, { code: 'Digit0', key: '0' })).toBe(false)
    expect(fireEvent.keyDown(radio, { code: 'BracketRight', key: ']' })).toBe(false)
    expect(box().dataset['asof']).toBe('2026-12-16')
    expect(fireEvent.keyDown(radio, { code: 'KeyF', key: 'f' })).toBe(false)
    expect(view.getByTestId('capa-space3d-map')).toBeTruthy()
    expect(document.activeElement).toBe(view.getByLabelText(SPACE3D_TEXT.find))
  })

  it('발치 단추에 초점이 있을 때 Esc 로 큰 지도를 닫아도 초점은 그 단추에 남는다', async () => {
    const data = { ...demoFloor1FData(), asOf: '2026-12-15', today: '2026-12-15', asOfMin: '2025-12-15', asOfMax: '2027-12-15' }
    const { view, box } = mount({ data, onAsOf: () => undefined })
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const next = view.getByTestId('capa-space3d-day-next')
    const button = next.matches('button') ? next : next.querySelector('button')
    if (!button) throw new Error('다음 날 단추가 없다')
    act(() => button.focus())
    fireEvent.keyDown(button, { code: 'KeyM', key: 'm' })
    expect(view.getByTestId('capa-space3d-map')).toBeTruthy()
    fireEvent.keyDown(button, { code: 'Escape', key: 'Escape' })
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    expect(document.activeElement).toBe(button)
  })

  it('걷기 큰 지도에서 설비를 누르면 그 앞에 서서 시선 데이터 창이 뜨고, 지도를 닫고 칸에 초점을 돌린다(보는 곳은 옮겨 가지 않는다)', async () => {
    const { view, box } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const plan = view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    const unit = SCENE_1F.units.find((item) => item.id === DEMO_IDS.storageUnit) ?? SCENE_1F.units[0]
    if (!unit) throw new Error('설비가 없다')
    const from = poseText(SCENE_1F.spawn)
    expect(box().dataset['pose']).toBe(from)
    press(plan, bigMapPoint(SCENE_1F, unit.rect.x + unit.rect.w / 2, unit.rect.y + unit.rect.h / 2))
    const want = frontOfUnit(unit, SCENE_1F.spawn, SCENE_1F)
    if (!want) throw new Error('설 자리가 없다')
    expect(gazeTarget(want, SCENE_1F)?.id).toBe(unit.id)
    await waitFor(() => expect(box().dataset['pose']).toBe(poseText(want)))
    expect(box().dataset['mode']).toBe('walk')
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    expect(box().dataset['map']).toBeUndefined()
    expect(document.activeElement).toBe(box())
    await waitFor(() => expect(box().dataset['gaze']).toBe(unit.id))
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(unit.id)

    // 통로를 누르면 그 앞에 서되 옮기지 않는다.
    const open = SCENE_1F.portals.find((portal) => portal.locked === null)
    if (!open) throw new Error('열린 통로가 없다')
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const plan2 = view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    press(plan2, bigMapPoint(SCENE_1F, open.center.x + open.normal.x * 0.3, open.center.y + open.normal.y * 0.3))
    const door = frontOfPortal(open, SCENE_1F)
    if (!door) throw new Error('통로 앞 자리가 없다')
    await waitFor(() => expect(box().dataset['pose']).toBe(poseText(door)))
    await new Promise((resolve) => setTimeout(resolve, FADE_MS + 100))
    expect(box().querySelector('.capa-space3d-fade')?.hasAttribute('data-on')).toBe(false)

    // 빈 바닥은 그 자리에 방향 그대로, 도면 밖 덮개 누름은 옮기지 않고 닫는다.
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const free = lookingAt(SCENE_1F).pose
    press(view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' }), bigMapPoint(SCENE_1F, free.x, free.y))
    await waitFor(() => expect(box().dataset['pose']).toBe(poseText({ ...door, x: free.x, y: free.y })))
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const before = box().dataset['pose']
    press(view.getByTestId('capa-space3d-map'), {})
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    expect(box().dataset['pose']).toBe(before)
    expect(box().dataset['mode']).toBe('walk')
    expect(hold.made[0]?.glides).toEqual([])
  })

  it('큰 지도에 마우스를 올리면 그 설비 · 통로를 짚고, 앱 풍선 지연 뒤 이름 · 범례 · 단계 · 갈 층 풍선이 선다', async () => {
    const { view, box } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const plan = view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    const unit = SCENE_1F.units[0]
    if (!unit) throw new Error('설비가 없다')
    fireEvent.pointerEnter(plan)
    fireEvent.pointerMove(plan, bigMapPoint(SCENE_1F, unit.rect.x + unit.rect.w / 2, unit.rect.y + unit.rect.h / 2))
    expect(plan.dataset['hover']).toBe(unit.id)
    expect(view.queryByRole('tooltip')).toBeNull()
    await waitFor(() => expect(view.getByRole('tooltip').textContent).toBe(SPACE3D_TEXT.unitTag(unit.label || unit.id, unitWords(unit))), { timeout: 2500 })
    expect(view.getByRole('tooltip').parentElement?.style.maxWidth).toBe(`${TAG_MAX_PX}px`)
    // 그 안에서 옮기면 곧바로 따라간다.
    const locked = SCENE_1F.portals.find((portal) => portal.locked !== null)
    if (!locked) throw new Error('잠긴 통로가 없다')
    fireEvent.pointerMove(plan, bigMapPoint(SCENE_1F, locked.center.x + locked.normal.x * 0.3, locked.center.y + locked.normal.y * 0.3))
    expect(plan.dataset['hover']).toBe(locked.markId)
    expect(view.getByRole('tooltip').textContent).toBe(SPACE3D_TEXT.portalLocked(locked.target, locked.locked ?? ''))
    fireEvent.pointerLeave(plan)
    expect(view.queryByRole('tooltip')).toBeNull()
    expect(plan.dataset['hover']).toBe('')
  })

  it(`칸 폭이 ${MINIMAP_NARROW_PX}px 보다 좁으면 작은 지도를 걷고 「지도」 단추는 남는다`, async () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? MINIMAP_NARROW_PX - 90 : 0
    })
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? 600 : 0
    })
    const { view, box } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    expect(view.queryByTestId('capa-space3d-minimap')).toBeNull()
    expect(view.getByTestId('capa-space3d-map-toggle')).toBeTruthy()
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const plan = view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    const fit = bigMapSize(SCENE_1F.size, { w: MINIMAP_NARROW_PX - 90, h: 600 - MAP_FIND_ROW_PX - MAP_FIND_GAP_PX, top: 0 })
    expect(plan.style.width).toBe(`${fit.w}px`)
    expect(fit.w).toBeLessThanOrEqual(Math.round((MINIMAP_NARROW_PX - 90) * 0.92))
  })

  it('머리 조각에 층 이름 · 보는 법 · 풍선, 그리고 넘겨준 켜기(lead)가 칸 안에 선다', async () => {
    const { view, box } = mount({ lead: <button type="button">켜기</button> })
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const head = box().querySelector('.capa-space3d-head') as HTMLElement
    expect(head.textContent).toContain('C1 1F')
    expect(head.querySelector('.capa-space3d-lead button')?.textContent).toBe('켜기')
    expect(view.getByLabelText(SPACE3D_TEXT.walk)).toBeTruthy()
    expect(head.querySelector('[data-help]')).toBeTruthy()
  })
})

describe('3D 설비 찾기', () => {
  type Mounted = ReturnType<typeof mount>
  /** 3D 가 선 칸. */
  const ready = async (overrides: Partial<Space3DViewProps> = {}): Promise<Mounted> => {
    const made = mount(overrides)
    await waitFor(() => expect(made.box().dataset['ready']).toBe('1'))
    return made
  }
  const findBox = ({ view }: Mounted) => view.getByTestId('capa-space3d-find') as HTMLInputElement
  /** 「지도」 단추(마우스)로 큰 지도를 열고 찾기 칸을 낸다. */
  const openMap = (made: Mounted): HTMLInputElement => {
    const toggle = made.view.getByTestId('capa-space3d-map-toggle')
    fireEvent.pointerDown(toggle)
    fireEvent.click(toggle)
    return findBox(made)
  }
  const type = (input: HTMLInputElement, text: string) => {
    act(() => input.focus())
    fireEvent.change(input, { target: { value: text } })
  }
  const list = ({ view }: Mounted) => view.queryByTestId('capa-space3d-find-list')
  const rows = (made: Mounted) => [...(list(made)?.querySelectorAll<HTMLElement>('[data-unit]') ?? [])]
  const picked = (made: Mounted) => rows(made).filter((row) => row.getAttribute('aria-selected') === 'true')
  const plan = ({ view }: Mounted) => view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
  const inScene = (id: string): UnitBox => {
    const found = SCENE_1F.units.find((unit) => unit.id === id)
    if (!found) throw new Error(`${id} 가 장면에 없다`)
    return found
  }
  /** 「공정」 으로 거른 앞 둘 — 같은 점수라 이름 자연 차례다. */
  const [FIRST, SECOND] = findUnits(SCENE_1F.units, '공정') as [UnitBox, UnitBox]

  it('큰 지도를 열면 도면 위에 「설비 찾기」 칸만 서고, 글을 치면 거른 후보가 펼쳐져 첫 줄과 도면 테두리가 짚힌다', async () => {
    const made = await ready()
    const input = openMap(made)
    expect(input.getAttribute('role')).toBe('combobox')
    expect(input.getAttribute('aria-label')).toBe(SPACE3D_TEXT.find)
    expect(input.placeholder).toBe(SPACE3D_TEXT.find)
    expect(input.getAttribute('aria-keyshortcuts')).toBe('F')
    expect(input.getAttribute('aria-expanded')).toBe('false')
    expect(list(made)).toBeNull()
    expect(plan(made).dataset['active']).toBe('')

    type(input, '공정b')
    const want = findUnits(SCENE_1F.units, '공정b').map((unit) => unit.id)
    expect(want.length).toBeGreaterThan(1)
    expect(input.getAttribute('aria-expanded')).toBe('true')
    expect(list(made)?.getAttribute('aria-label')).toBe(SPACE3D_TEXT.findList)
    expect(rows(made).map((row) => row.dataset['unit'])).toEqual(want)
    expect(rows(made)[0]?.textContent).toBe(`${unitName(inScene(want[0] ?? ''))}${inScene(want[0] ?? '').detail}`)
    expect(picked(made)).toEqual([rows(made)[0]])
    expect(input.getAttribute('aria-activedescendant')).toBe(rows(made)[0]?.id)
    expect(input.getAttribute('aria-controls')).toBe(list(made)?.id)
    expect(plan(made).dataset['active']).toBe(want[0])
    expect(plan(made).dataset['marks']).toBe(String(want.length))

    // 초점을 잃으면 닫히고 도면 테두리도 걷힌다. 다시 누르면 친 글 그대로 첫 줄부터 펼친다.
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    act(() => input.blur())
    expect(list(made)).toBeNull()
    expect(plan(made).dataset['active']).toBe('')
    expect(plan(made).dataset['marks']).toBe('')
    fireEvent.click(input)
    expect(plan(made).dataset['active']).toBe(want[0])

    // 지도를 닫았다 열면 글이 비어 있고, 빈 칸을 누르면 이 층 설비 전부가 펼쳐지되 도면에는 짚은 것만 선다.
    act(() => made.box().focus())
    fireEvent.keyDown(made.box(), { code: 'KeyM', key: 'm' })
    const again = openMap(made)
    expect(again.value).toBe('')
    fireEvent.click(again)
    expect(rows(made)).toHaveLength(SCENE_1F.units.length)
    expect(plan(made).dataset['marks']).toBe('')
    expect(plan(made).dataset['active']).toBe(findUnits(SCENE_1F.units, '')[0]?.id)
  })

  it('↑ ↓ 로 짚고 Enter 로 고르면 그 설비 앞에 서서 데이터 창이 뜨고, 지도를 닫고 칸에 초점을 돌린다', async () => {
    const made = await ready()
    const { view, box, send } = made
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    const input = openMap(made)
    act(() => input.focus())
    // 닫힌 목록에서 ↓ 는 열기만 한다.
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    expect(plan(made).dataset['active']).toBe(findUnits(SCENE_1F.units, '')[0]?.id)
    type(input, '공정')
    fireEvent.keyDown(input, { key: 'ArrowUp' })
    expect(plan(made).dataset['active']).toBe(FIRST.id)
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    expect(plan(made).dataset['active']).toBe(SECOND.id)
    fireEvent.keyDown(input, { key: 'ArrowUp' })
    expect(plan(made).dataset['active']).toBe(FIRST.id)
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    expect(picked(made).map((row) => row.dataset['unit'])).toEqual([SECOND.id])
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    expect(document.activeElement).toBe(box())
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(SECOND.id))

    // 걷기 — 지금 자리에서 가까운 겉면 앞에 서서 걷기로 남는다.
    send({ act: 'mode', mode: 'walk' })
    send({ act: 'pose', ...SCENE_1F.spawn })
    const front = frontOfUnit(SECOND, SCENE_1F.spawn, SCENE_1F)
    if (!front) throw new Error('설 자리가 없다')
    const last = openMap(made)
    type(last, '공정')
    for (let step = 0; step < SCENE_1F.units.length + 2; step += 1) fireEvent.keyDown(last, { key: 'ArrowDown' })
    expect(picked(made)).toEqual([rows(made).at(-1)])
    type(last, '공정 ')
    fireEvent.keyDown(last, { key: 'ArrowDown' })
    fireEvent.keyDown(last, { key: 'Enter' })
    await waitFor(() => expect(box().dataset['pose']).toBe(poseText(front)))
    expect(box().dataset['mode']).toBe('walk')
    expect(made.notices).toEqual([])
  })

  it('둘러보기에서 찾아 고르면 보는 법 그대로 그 설비를 보고(다가섬) 데이터 창이 뜨며, 지도를 닫고 칸에 초점을 돌린다 — 설 자리가 없는 설비도 본다', async () => {
    const made = await ready()
    const { view, box, notices } = made
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    const glides = () => hold.made[0]?.glides.map(([goal]) => goal)
    const look = ({ rect }: UnitBox) => ({ kind: 'look', x: rect.x + rect.w / 2, y: rect.y + rect.h / 2, close: true })
    const input = openMap(made)
    type(input, '공정')
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(box().dataset['mode']).toBe('orbit')
    expect(box().dataset['map']).toBeUndefined()
    expect(document.activeElement).toBe(box())
    expect(glides()).toEqual([look(SECOND)])
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(SECOND.id)
    expect(box().dataset['pose']).toBe(poseText(frontOfUnit(SECOND, SCENE_1F.spawn, SCENE_1F) as Pose))
    hold.noStand = FIRST.id
    const again = openMap(made)
    type(again, '공정')
    const row = rows(made)[0]
    if (!row) throw new Error('후보가 없다')
    fireEvent.click(row)
    expect(glides()).toEqual([look(SECOND), look(FIRST)])
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(FIRST.id)
    expect(box().dataset['mode']).toBe('orbit')
    expect(notices).toEqual([])
  })

  it('한글 조합 중에 친 Enter · ↓ · Esc 는 고르지도 짚지도 닫지도 않는다', async () => {
    const made = await ready()
    const input = openMap(made)
    const before = made.box().dataset['pose']
    type(input, '공정')
    for (const composing of [{ isComposing: true }, { keyCode: 229 }]) {
      for (const key of ['Enter', 'ArrowDown', 'Escape']) fireEvent.keyDown(input, { key, ...composing })
      expect(made.box().dataset['map']).toBe('1')
      expect(input.value).toBe('공정')
      expect(plan(made).dataset['active']).toBe(FIRST.id)
    }
    expect(made.box().dataset['pose']).toBe(before)
  })

  it('Esc 는 친 글과 목록을 먼저 걷고, 빈 칸에서 친 Esc 가 큰 지도를 닫으며 초점을 칸으로 돌린다', async () => {
    const made = await ready()
    const input = openMap(made)
    type(input, 'eq')
    fireEvent.keyDown(input, { key: 'Escape' })
    expect(input.value).toBe('')
    expect(list(made)).toBeNull()
    expect(made.box().dataset['map']).toBe('1')
    expect(document.activeElement).toBe(input)
    fireEvent.keyDown(input, { key: 'Escape' })
    expect(made.box().dataset['map']).toBeUndefined()
    expect(document.activeElement).toBe(made.box())
  })

  it('후보 줄을 누르면 그 설비 앞에 서서 데이터 창을 열고, 줄 위로 마우스를 옮기면 짚기만 옮긴다', async () => {
    const made = await ready()
    const input = openMap(made)
    type(input, '공정')
    const row = rows(made)[1]
    if (!row) throw new Error('둘째 줄이 없다')
    const before = made.box().dataset['pose']
    fireEvent.pointerMove(row)
    expect(plan(made).dataset['active']).toBe(SECOND.id)
    expect(made.box().dataset['pose']).toBe(before)
    expect(made.box().dataset['map']).toBe('1')
    fireEvent.pointerDown(row, { button: 0, pointerId: 7 })
    fireEvent.pointerUp(row, { button: 0, pointerId: 7 })
    fireEvent.click(row)
    expect(made.box().dataset['map']).toBeUndefined()
    expect(document.activeElement).toBe(made.box())
    await waitFor(() => expect(made.view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(SECOND.id))
  })

  it('맞는 설비가 없으면 고를 수 없는 「결과 없음」 한 줄뿐이고, 목록 상자를 눌러도 초점 · 목록이 남는다', async () => {
    const made = await ready()
    const input = openMap(made)
    const before = made.box().dataset['pose']
    type(input, 'zzzzz')
    const options = [...(list(made)?.querySelectorAll('[role="option"]') ?? [])]
    expect(options.map((option) => option.textContent)).toEqual([SPACE3D_TEXT.findNone])
    expect(options[0]?.getAttribute('aria-disabled')).toBe('true')
    expect(input.getAttribute('aria-describedby')).toBe(options[0]?.id)
    expect(input.getAttribute('aria-activedescendant')).toBeNull()
    expect(plan(made).dataset['marks']).toBe('0')
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(made.box().dataset['map']).toBe('1')
    expect(made.box().dataset['pose']).toBe(before)
    // 막은 누름(fireEvent 는 막히면 거짓)은 초점을 옮기지 않는다 — 흐림이 없어 목록이 닫히지 않는다.
    for (const node of [options[0], list(made)]) {
      if (!node) throw new Error('목록이 없다')
      expect(fireEvent.pointerDown(node, { button: 0, pointerId: 8 })).toBe(false)
      expect(fireEvent.mouseDown(node, { button: 0 })).toBe(false)
    }
    expect(list(made)).toBeTruthy()
    expect(made.box().dataset['map']).toBe('1')
  })

  it('F 는 큰 지도를 열고 찾기 칸으로 간다 — 열려 있으면 찾기 칸으로, 조합 키 · 되풀이 · 칸 밖에서는 받지 않는다', async () => {
    const made = await ready()
    const { view, box } = made
    const pressF = (node: Element, extra: Record<string, unknown> = {}) => fireEvent.keyDown(node, { code: 'KeyF', key: 'ㄹ', ...extra })
    act(() => box().focus())
    for (const extra of [{ ctrlKey: true }, { altKey: true }, { metaKey: true }, { repeat: true }]) pressF(box(), extra)
    pressF(document.body)
    expect(box().dataset['map']).toBeUndefined()
    // 막힌 키는 글이 되지 않는다(초점이 옮겨 간 찾기 칸에 새지 않음).
    expect(pressF(box())).toBe(false)
    expect(box().dataset['map']).toBe('1')
    expect(document.activeElement).toBe(findBox(made))
    expect(list(made)).toBeNull()
    act(() => box().focus())
    pressF(box())
    expect(document.activeElement).toBe(findBox(made))

    const toggle = view.getByTestId('capa-space3d-map-toggle')
    fireEvent.keyDown(findBox(made), { key: 'Escape' })
    act(() => toggle.focus())
    pressF(toggle)
    expect(document.activeElement).toBe(findBox(made))

    // 찾기 칸 안에서 친 글자는 글이 된다 — 지도를 닫거나 걷지 않는다.
    const pose = box().dataset['pose']
    for (const [code, key] of [['KeyM', 'm'], ['KeyF', 'f'], ['KeyN', 'n'], ['KeyP', 'p'], ['KeyW', 'w'], ['BracketLeft', '['], ['BracketRight', ']'], ['Digit0', '0']] as const) {
      expect([code, fireEvent.keyDown(findBox(made), { code, key })]).toEqual([code, true])
      fireEvent.keyUp(findBox(made), { code, key })
    }
    expect(box().dataset['map']).toBe('1')
    expect(document.activeElement).toBe(findBox(made))
    await new Promise((resolve) => setTimeout(resolve, 120))
    expect(box().dataset['pose']).toBe(pose)
  })

  it('F 를 누르고 있는 동안의 되풀이는 찾기 칸의 글이 되지 않고, 놓은 뒤 찾기 칸에서 누르고 있는 f 는 글이 된다', async () => {
    const made = await ready()
    const { box } = made
    const pressF = (node: Element, repeat: boolean) => fireEvent.keyDown(node, { code: 'KeyF', key: 'f', repeat })
    act(() => box().focus())
    pressF(box(), false)
    const input = findBox(made)
    expect(document.activeElement).toBe(input)
    // 막힌 키(false)는 초점이 옮겨 간 찾기 칸에 글로 새지 않는다.
    expect([pressF(input, true), pressF(input, true)]).toEqual([false, false])
    fireEvent.keyUp(input, { code: 'KeyF', key: 'f' })
    expect([pressF(input, false), pressF(input, true)]).toEqual([true, true])
    fireEvent.keyUp(input, { code: 'KeyF', key: 'f' })

    // 놓은 것을 칸이 못 본 채(다른 창으로 감) 돌아와도 다시 친 f 는 글이다.
    act(() => box().focus())
    pressF(box(), false)
    act(() => input.blur())
    act(() => input.focus())
    expect([pressF(input, true), pressF(input, false), pressF(input, true)]).toEqual([true, true, true])
  })

  it('찾기 칸에 초점을 둔 채 새 답으로 설비가 없어지거나 다시 생겨도 초점이 찾기 칸에 남는다', async () => {
    const made = await ready()
    const { view, box, props } = made
    act(() => box().focus())
    fireEvent.keyDown(box(), { code: 'KeyF', key: 'f' })
    const input = findBox(made)
    expect(document.activeElement).toBe(input)
    view.rerender(<Space3DView {...props} data={{ ...demoFloor1FData(), items: [] }} />)
    const lock = findBox(made).closest('.capa-space3d-find-lock')
    expect(lock).not.toBeNull()
    expect(document.activeElement).toBe(lock)
    view.rerender(<Space3DView {...props} data={demoFloor1FData()} />)
    expect(findBox(made).disabled).toBe(false)
    expect(document.activeElement).toBe(findBox(made))

    // 칸 밖에 둔 초점은 가져오지 않는다.
    const outside = document.body.appendChild(document.createElement('button'))
    act(() => outside.focus())
    view.rerender(<Space3DView {...props} data={{ ...demoFloor1FData(), items: [] }} />)
    expect(document.activeElement).toBe(outside)
    outside.remove()
  })

  it('층을 옮기는 덮개가 덮인 동안 친 F 는 지도를 열지 않고, 그 뒤 M 으로 연 지도의 초점도 칸에 둔다', async () => {
    const made = await ready({ onTravel: () => false })
    const { box, send } = made
    const open = SCENE_1F.portals.find((portal) => portal.locked === null)
    if (!open) throw new Error('열린 통로가 없다')
    act(() => box().focus())
    send({ act: 'pose', ...facing(open.center, open.normal, 4) })
    send({ act: 'walk', forward: 1, ms: 3000 })
    const covered = () => box().querySelector('.capa-space3d-fade')?.hasAttribute('data-on')
    expect(covered()).toBe(true)
    fireEvent.keyDown(box(), { code: 'KeyF', key: 'f' })
    expect(box().dataset['map']).toBeUndefined()
    await waitFor(() => expect(covered()).toBe(false))
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    expect(box().dataset['map']).toBe('1')
    expect(document.activeElement).toBe(box())
  })

  it('설비가 없는 층은 찾기 칸이 잠기고, 감싼 칸이 초점을 받아 까닭 풍선을 연다', async () => {
    const made = await ready({ data: { ...demoFloor1FData(), items: [] } })
    const { view, box } = made
    act(() => box().focus())
    fireEvent.keyDown(box(), { code: 'KeyF', key: 'f' })
    const input = findBox(made)
    const lock = input.closest<HTMLElement>('.capa-space3d-find-lock')
    expect(input.disabled).toBe(true)
    expect(lock?.tabIndex).toBe(0)
    expect(document.activeElement).toBe(lock)
    await waitFor(() => expect(view.getByRole('tooltip').textContent).toBe(SPACE3D_TEXT.findLock))
    fireEvent.click(input)
    expect(list(made)).toBeNull()
    act(() => box().focus())
    fireEvent.keyDown(box(), { code: 'KeyF', key: 'f' })
    expect(document.activeElement).toBe(lock)
  })

  it('설 빈 자리가 없는 설비는 찾기 · 도면 누름 모두 지도를 연 채 옮기지 않고 알림을 한 번 낸다', async () => {
    const made = await ready()
    const before = made.box().dataset['pose']
    hold.noStand = SECOND.id
    const told = ['info', SPACE3D_CODES.stand, SPACE3D_TEXT.noStand(unitName(SECOND))]
    const input = openMap(made)
    type(input, SECOND.label)
    fireEvent.keyDown(input, { key: 'Enter' })
    expect(made.notices).toEqual([told])
    expect(made.box().dataset['map']).toBe('1')
    expect(input.value).toBe(SECOND.label)
    expect(list(made)).toBeTruthy()
    const { x, y, w, h } = SECOND.rect
    const at = { button: 0, pointerId: 9, ...bigMapPoint(SCENE_1F, x + w / 2, y + h / 2) }
    fireEvent.pointerDown(plan(made), at)
    fireEvent.pointerUp(plan(made), at)
    expect(made.notices).toEqual([told, told])
    expect(made.box().dataset['map']).toBe('1')
    expect(made.box().dataset['pose']).toBe(before)
  })

  it('찾기 줄은 도면만큼 넓고, 도면이 좁게 선 층에서는 정한 폭(칸이 더 좁으면 칸 안쪽)까지 넓힌다', async () => {
    let stage = { w: 900, h: 600 }
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? stage.w : 0
    })
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? stage.h : 0
    })
    const widths = async (data: Space3DViewProps['data']) => {
      const made = await ready({ data })
      openMap(made)
      const got = { row: made.view.getByTestId('capa-space3d-find-row').style.width, plan: plan(made).style.width }
      made.view.unmount()
      return got
    }
    const floor = demoFloor1FData()
    const tall = { ...floor, canvas: { width: 20, height: 60 }, marks: [], items: (floor['items'] as { id: string }[]).filter((item) => item.id === 'DEMO-EQ-01') }
    const wide = await widths(floor)
    const fit = bigMapSize(SCENE_1F.size, { w: stage.w, h: stage.h - MAP_FIND_ROW_PX - MAP_FIND_GAP_PX, top: 0 })
    expect(fit.w).toBeGreaterThan(MAP_FIND_ROW_MIN_PX)
    expect(wide).toEqual({ row: `${fit.w}px`, plan: `${fit.w}px` })
    const slim = await widths(tall)
    expect(Number.parseFloat(slim.plan)).toBeLessThan(MAP_FIND_ROW_MIN_PX)
    expect(slim.row).toBe(`${MAP_FIND_ROW_MIN_PX}px`)
    stage = { w: 300, h: 600 }
    expect((await widths(tall)).row).toBe('284px')
  })

  it('장면이 같은 층 새 답으로 다시 서면 열린 목록의 짚은 줄을 설비 id 로 이어 쥔다', async () => {
    const made = await ready()
    const input = openMap(made)
    type(input, '공정')
    fireEvent.keyDown(input, { key: 'ArrowDown' })
    expect(plan(made).dataset['active']).toBe(SECOND.id)
    const next = demoFloor1FData()
    const items = (next['items'] as { id: string }[]).filter((item) => item.id !== FIRST.id)
    made.view.rerender(<Space3DView {...made.props} data={{ ...next, epoch: 'demo-c1-1f|2', items }} />)
    expect(rows(made)[0]?.dataset['unit']).toBe(SECOND.id)
    expect(picked(made).map((row) => row.dataset['unit'])).toEqual([SECOND.id])
    expect(plan(made).dataset['active']).toBe(SECOND.id)
    expect(input.value).toBe('공정')
  })

  it('친 글로 후보가 없게 된 때 그 글을 한 번 읽어 준다(읽기 길을 받은 칸)', () => {
    const says: string[] = []
    const marks: (string | null)[] = []
    const inputRef = { current: null as HTMLInputElement | null }
    const view = render(
      <MapFind units={SCENE_1F.units} width={400} listMaxPx={200} inputRef={inputRef} onMarks={(_ids, active) => void marks.push(active)} onGo={() => true} onSay={(text) => void says.push(text)} />,
    )
    const input = view.getByTestId('capa-space3d-find') as HTMLInputElement
    expect(inputRef.current).toBe(input)
    for (const text of ['공', '공z', '공zz']) type(input, text)
    expect(says).toEqual([SPACE3D_TEXT.findNone])
    type(input, '공')
    expect(marks.at(-1)).toBe(FIRST.id)
    type(input, 'zz')
    expect(says).toHaveLength(2)
  })
})

describe('3D 순회', () => {
  type Mounted = ReturnType<typeof mount>
  const STOPS = ['DEMO-EQ-01', 'DEMO-EQ-04', 'DEMO-EQ-07'] as const
  const ready = async (overrides: Partial<Space3DViewProps> = {}): Promise<Mounted> => {
    const made = mount(overrides)
    await waitFor(() => expect(made.box().dataset['ready']).toBe('1'))
    return made
  }
  /** 세 대 순회가 선 칸 — 첫 설비 앞. */
  const touring = async (overrides: Partial<Space3DViewProps> = {}, ids: readonly string[] = STOPS): Promise<Mounted> => {
    const made = await ready(overrides)
    made.send({ act: 'tour', ids })
    return made
  }
  const inScene = (id: string): UnitBox => {
    const found = SCENE_1F.units.find((unit) => unit.id === id)
    if (!found) throw new Error(`${id} 가 장면에 없다`)
    return found
  }
  const at = ({ box }: Mounted) => [box().dataset['tour'], box().dataset['tourId']]
  const bar = ({ view }: Mounted) => view.queryByTestId('capa-space3d-tour')
  const button = ({ view }: Mounted, name: 'prev' | 'next' | 'end' | 'start') => view.getByTestId(`capa-space3d-tour-${name}`)
  const locked = (node: HTMLElement) => node.getAttribute('aria-disabled') === 'true'
  /** 조작에 단 풍선 글 — 뜨기를 기다리지 않고 aria-describedby 가 가리키는 글을 읽는다. */
  const tipOf = (node: Element | null) => document.getElementById(node?.getAttribute('aria-describedby') ?? '')?.textContent
  const named = (made: Mounted) => bar(made)?.querySelector<HTMLElement>('.capa-space3d-tour-name') ?? null
  const missing = (made: Mounted) => bar(made)?.querySelector<HTMLElement>('.capa-space3d-tour-missing') ?? null
  const shownName = (made: Mounted) => named(made)?.firstElementChild?.textContent
  const key = (node: Element, code: 'KeyN' | 'KeyP', extra: Record<string, unknown> = {}) =>
    fireEvent.keyDown(node, { code, key: code === 'KeyN' ? 'ㅜ' : 'ㅔ', ...extra })
  /** 마우스 누름 — 눌림에서 단추가 초점을 쥔다. */
  const clickBy = (node: HTMLElement) => {
    fireEvent.pointerDown(node, { button: 0, pointerId: 3 })
    act(() => node.focus())
    fireEvent.pointerUp(node, { button: 0, pointerId: 3 })
    fireEvent.click(node)
  }
  /** 키로 누름 — 초점을 쥔 단추에서 Enter(브라우저가 누름을 낸다). */
  const enter = (node: HTMLElement) => {
    act(() => node.focus())
    fireEvent.keyDown(node, { code: 'Enter', key: 'Enter' })
    fireEvent.click(node)
  }
  const openMap = (made: Mounted) => {
    const toggle = made.view.getByTestId('capa-space3d-map-toggle')
    fireEvent.pointerDown(toggle)
    fireEvent.click(toggle)
  }
  const plan = ({ view }: Mounted) => view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
  const clickPlan = (made: Mounted, unit: UnitBox) => {
    const { x, y, w, h } = unit.rect
    const spot = { button: 0, pointerId: 5, ...bigMapPoint(SCENE_1F, x + w / 2, y + h / 2) }
    const canvas = plan(made)
    fireEvent.pointerDown(canvas, spot)
    fireEvent.pointerUp(canvas, spot)
  }
  const type = (made: Mounted, text: string) => {
    const input = made.view.getByTestId('capa-space3d-find')
    act(() => input.focus())
    fireEvent.change(input, { target: { value: text } })
  }
  /** 1F data 에서 몇 대를 도면에서 뺀 새 답. */
  const without = (...ids: string[]) => {
    const data = demoFloor1FData()
    for (const item of data['items'] as Record<string, unknown>[]) if (ids.includes(String(item['id']))) item['placed'] = false
    return { ...data, epoch: `demo-c1-1f|${ids.join(',')}` }
  }

  it('순회를 세우면 왼쪽 아래 띠가 서고 첫 설비 앞에 서서 데이터 창을 본다', async () => {
    const made = await ready()
    expect(bar(made)).toBeNull()
    expect(made.box().hasAttribute('data-tour')).toBe(false)
    const front = frontOfUnit(inScene(STOPS[0]), SCENE_1F.spawn, SCENE_1F)
    if (!front) throw new Error('설 자리가 없다')
    made.send({ act: 'tour', ids: STOPS })
    expect(at(made)).toEqual(['1/3', STOPS[0]])
    expect(made.box().dataset['pose']).toBe(poseText(front))
    await waitFor(() => expect(made.box().dataset['gaze']).toBe(STOPS[0]))
    expect(made.view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(STOPS[0])
    const foot = made.view.getByTestId('capa-space3d-foot')
    expect(foot.firstElementChild).toBe(bar(made))
    expect(bar(made)?.getAttribute('role')).toBe('group')
    expect(bar(made)?.getAttribute('aria-label')).toBe(SPACE3D_TEXT.tour)
    expect(bar(made)?.querySelector('.capa-space3d-tour-count')?.textContent).toBe(SPACE3D_TEXT.tourCount(1, 3))
    expect(shownName(made)).toBe(unitName(inScene(STOPS[0])))
    expect(missing(made)).toBeNull()
    expect([...foot.querySelectorAll('button')].map((node) => node.textContent)).toEqual([SPACE3D_TEXT.tourPrev, SPACE3D_TEXT.tourNext, SPACE3D_TEXT.tourEnd])
    expect([tipOf(button(made, 'next')), tipOf(button(made, 'end'))]).toEqual([SPACE3D_TEXT.tourNextHelp, SPACE3D_TEXT.tourEndHelp])
  })

  it('N 은 다음 · P 는 앞 설비로 간다 — 조합 키 · 되풀이 · 찾기 칸에서 친 글자는 받지 않고, 「지도」 · 띠 단추 위에서는 받는다', async () => {
    const made = await touring()
    const { view, box } = made
    const second = frontOfUnit(inScene(STOPS[1]), frontOfUnit(inScene(STOPS[0]), SCENE_1F.spawn, SCENE_1F) ?? SCENE_1F.spawn, SCENE_1F)
    if (!second) throw new Error('설 자리가 없다')
    for (const extra of [{ ctrlKey: true }, { altKey: true }, { metaKey: true }]) expect(key(box(), 'KeyN', extra)).toBe(true)
    key(box(), 'KeyN', { repeat: true })
    key(document.body, 'KeyN')
    expect(at(made)).toEqual(['1/3', STOPS[0]])
    expect(key(box(), 'KeyN')).toBe(false)
    expect(at(made)).toEqual(['2/3', STOPS[1]])
    expect(box().dataset['pose']).toBe(poseText(second))
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(STOPS[1]))
    key(box(), 'KeyP')
    expect(at(made)).toEqual(['1/3', STOPS[0]])

    const toggle = view.getByTestId('capa-space3d-map-toggle')
    act(() => toggle.focus())
    key(toggle, 'KeyN')
    expect(at(made)[0]).toBe('2/3')
    const next = button(made, 'next')
    act(() => next.focus())
    key(next, 'KeyN')
    expect(at(made)[0]).toBe('3/3')
    expect(document.activeElement).toBe(next)
    openMap(made)
    const input = view.getByTestId('capa-space3d-find')
    act(() => input.focus())
    expect(key(input, 'KeyP')).toBe(true)
    expect(at(made)[0]).toBe('3/3')
    expect(box().dataset['map']).toBe('1')
  })

  it('첫 · 마지막 차례에서는 「앞」 · 「다음」 이 잠기고 까닭 풍선을 달며, 키로 끝까지 눌러 가도 초점을 잃지 않고 처음으로 돌지 않는다', async () => {
    const made = await touring()
    expect(locked(button(made, 'prev'))).toBe(true)
    expect(tipOf(button(made, 'prev'))).toBe(SPACE3D_TEXT.tourFirst)
    clickBy(button(made, 'prev'))
    key(made.box(), 'KeyP')
    expect(at(made)[0]).toBe('1/3')
    const next = button(made, 'next')
    expect(locked(next)).toBe(false)
    enter(next)
    enter(next)
    expect(at(made)).toEqual(['3/3', STOPS[2]])
    expect(tipOf(button(made, 'prev'))).toBe(SPACE3D_TEXT.tourPrevHelp)
    expect(button(made, 'next')).toBe(next)
    expect(locked(next)).toBe(true)
    expect(tipOf(next)).toBe(SPACE3D_TEXT.tourLast)
    expect(document.activeElement).toBe(next)
    const pose = made.box().dataset['pose']
    enter(next)
    key(next, 'KeyN')
    expect(at(made)[0]).toBe('3/3')
    expect(made.box().dataset['pose']).toBe(pose)
  })

  it('그 쪽 설비가 모두 지금 도면에 없어 잠긴 「앞」 · 「다음」 은 첫 · 마지막이라 하지 않고 없는 설비를 말한다', async () => {
    const gone = SPACE3D_TEXT.tourMissingHelp([unitName(inScene(STOPS[0]))])
    const full = await touring()
    key(full.box(), 'KeyN')
    expect(at(full)).toEqual(['2/3', STOPS[1]])
    full.view.rerender(<Space3DView {...full.props} data={without(STOPS[0], STOPS[2])} />)
    expect([locked(button(full, 'prev')), locked(button(full, 'next'))]).toEqual([true, true])
    expect(tipOf(button(full, 'prev'))).toBe(gone)
    expect(tipOf(button(full, 'next'))).toBe(SPACE3D_TEXT.tourMissingHelp([unitName(inScene(STOPS[2]))]))
    // 다시 생기면 키 안내로 돌아온다.
    full.view.rerender(<Space3DView {...full.props} data={demoFloor1FData()} />)
    expect([tipOf(button(full, 'prev')), tipOf(button(full, 'next'))]).toEqual([SPACE3D_TEXT.tourPrevHelp, SPACE3D_TEXT.tourNextHelp])
  })

  it('「끝내기」 를 마우스로 두 번 누르면 둘째 누름은 띠 밑 그림을 고르지도 마우스를 잡지도 않고, 잠시 뒤 · 키로 끝낸 뒤의 누름은 그대로 받는다', async () => {
    let late = 0
    const clock = performance.now.bind(performance)
    vi.spyOn(performance, 'now').mockImplementation(() => clock() + late)
    const made = await touring()
    const { view, box, send } = made
    const stage = box().querySelector('.capa-space3d-stage') as HTMLElement
    const grabs: number[] = []
    Object.assign(stage, { requestPointerLock: () => void grabs.push(1) })
    clickBy(button(made, 'end'))
    press(stage, { pointerType: 'mouse' })
    expect(grabs).toEqual([])
    expect(document.activeElement).toBe(box())
    late += 600
    press(stage, { pointerType: 'mouse' })
    expect(grabs).toEqual([1])

    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    hold.pick = DEMO_IDS.centerUnit
    const picks = () => hold.made[0]?.picks.length
    send({ act: 'tour', ids: STOPS })
    const before = picks()
    clickBy(button(made, 'end'))
    press(stage, { pointerType: 'mouse' })
    expect(picks()).toBe(before)
    send({ act: 'tour', ids: STOPS })
    enter(button(made, 'end'))
    late += 600
    const held = picks() ?? 0
    press(stage, { pointerType: 'mouse' })
    expect(picks()).toBe(held + 1)
  })

  it('띠 단추를 마우스로 누르면 초점이 칸으로 돌아와 곧바로 키로 걷는다', async () => {
    const made = await touring()
    const { box } = made
    clickBy(button(made, 'next'))
    expect(at(made)[0]).toBe('2/3')
    expect(document.activeElement).toBe(box())
    const before = box().dataset['pose']
    fireEvent.keyDown(box(), { code: 'KeyW', key: 'w' })
    await waitFor(() => expect(box().dataset['pose']).not.toBe(before))
    fireEvent.keyUp(box(), { code: 'KeyW', key: 'w' })
    // 걸어서 다른 곳으로 가도 차례는 그대로다.
    expect(at(made)[0]).toBe('2/3')
  })

  it('잠긴 띠 단추 · 설비명도 마우스로 누르면 초점이 칸에 있어 곧바로 키로 걷고, 키 · 손가락으로 누르면 그 자리에 둔다', async () => {
    const made = await touring()
    const { box } = made
    const prev = button(made, 'prev')
    expect(locked(prev)).toBe(true)
    const name = named(made)
    if (!name) throw new Error('띠 글이 없다')
    for (const node of [prev, name]) {
      act(() => (document.activeElement as HTMLElement | null)?.blur())
      pressBy(node, 'mouse')
      expect(document.activeElement).toBe(box())
      pressBy(node, 'touch')
      expect(document.activeElement).toBe(node)
    }
    enter(prev)
    expect(document.activeElement).toBe(prev)
    expect(at(made)[0]).toBe('1/3')
    pressBy(button(made, 'next'), 'mouse')
    expect(at(made)[0]).toBe('2/3')
    expect(document.activeElement).toBe(box())
  })

  it('둘러보기 · 큰 지도에서도 N 을 받아 그 설비로 가며 지도를 닫고, 층을 옮기는 덮개 동안은 쉬며, Esc 는 순회를 끝내지 않는다', async () => {
    const made = await touring({ onTravel: () => false })
    const { view, box, send } = made
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    const glides = () => hold.made[0]?.glides.map(([goal]) => goal)
    const look = (id: string) => {
      const { rect } = inScene(id)
      return { kind: 'look', x: rect.x + rect.w / 2, y: rect.y + rect.h / 2, close: true }
    }
    key(box(), 'KeyN')
    expect(at(made)[0]).toBe('2/3')
    expect(box().dataset['mode']).toBe('orbit')
    expect(glides()).toEqual([look(STOPS[1])])
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(STOPS[1])
    openMap(made)
    expect(box().dataset['map']).toBe('1')
    key(box(), 'KeyN')
    expect(box().dataset['map']).toBeUndefined()
    expect(at(made)).toEqual(['3/3', STOPS[2]])
    expect(box().dataset['mode']).toBe('orbit')
    expect(glides()).toEqual([look(STOPS[1]), look(STOPS[2])])
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(STOPS[2])
    openMap(made)
    clickPlan(made, inScene(STOPS[0]))
    expect(at(made)).toEqual(['1/3', STOPS[0]])
    expect(box().dataset['mode']).toBe('orbit')
    expect(glides()?.at(-1)).toEqual(look(STOPS[0]))
    key(box(), 'KeyN')
    key(box(), 'KeyN')
    fireEvent.keyDown(box(), { key: 'Escape', code: 'Escape' })
    fireEvent.keyDown(box(), { key: 'Escape', code: 'Escape' })
    expect(at(made)[0]).toBe('3/3')

    const open = SCENE_1F.portals.find((portal) => portal.locked === null)
    if (!open) throw new Error('열린 통로가 없다')
    send({ act: 'mode', mode: 'walk' })
    send({ act: 'pose', ...facing(open.center, open.normal, 4) })
    send({ act: 'walk', forward: 1, ms: 3000 })
    const covered = () => box().querySelector('.capa-space3d-fade')?.hasAttribute('data-on')
    expect(covered()).toBe(true)
    key(box(), 'KeyP')
    clickBy(button(made, 'prev'))
    expect(at(made)[0]).toBe('3/3')
    await waitFor(() => expect(covered()).toBe(false))
    key(box(), 'KeyP')
    expect(at(made)[0]).toBe('2/3')
  })

  it('큰 지도에 차례 번호를 싣고, 번호 설비를 누르면 그 앞에 서며 차례도 맞춘다 — 번호 없는 설비는 차례를 바꾸지 않는다', async () => {
    const made = await touring()
    const { view, box, send } = made
    expect(view.getByTestId('capa-space3d-minimap').hasAttribute('data-tour')).toBe(false)
    openMap(made)
    expect(plan(made).dataset['tour']).toBe(STOPS.map((id, index) => `${index + 1}:${id}`).join(','))
    expect(plan(made).dataset['tourAt']).toBe('1')
    clickPlan(made, inScene(STOPS[2]))
    expect(box().dataset['map']).toBeUndefined()
    expect(at(made)).toEqual(['3/3', STOPS[2]])
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(STOPS[2]))
    openMap(made)
    expect(plan(made).dataset['tourAt']).toBe('3')
    clickPlan(made, inScene('DEMO-EQ-02'))
    expect(at(made)).toEqual(['3/3', STOPS[2]])
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe('DEMO-EQ-02'))
    send({ act: 'tour', ids: [] })
    openMap(made)
    expect(plan(made).hasAttribute('data-tour')).toBe(false)
    expect(plan(made).hasAttribute('data-tour-at')).toBe(false)
  })

  it('큰 지도에서 번호 설비에 마우스를 올리면 풍선 끝에 차례 번호가 붙는다', async () => {
    const made = await touring()
    openMap(made)
    const { x, y, w, h } = inScene(STOPS[1]).rect
    fireEvent.pointerEnter(plan(made))
    fireEvent.pointerMove(plan(made), bigMapPoint(SCENE_1F, x + w / 2, y + h / 2))
    const tip = () => made.view.getAllByRole('tooltip').map((node) => node.textContent ?? '')
    await waitFor(() => expect(tip().some((text) => text.endsWith(` · ${SPACE3D_TEXT.tourMark(2)}`))).toBe(true), { timeout: 2500 })
  })

  /** 시험 창은 캔버스 그림이 없다 — 글 폭만 재는 빈 그림판을 준다. */
  const drawOn = (measure: (text: string) => number) => {
    const pad = new Proxy({} as Record<string, unknown>, {
      get: (held, name) => (name === 'measureText' ? (text: string) => ({ width: measure(text) }) : (held[String(name)] ?? (() => undefined))),
      set: (held, name, value) => {
        held[String(name)] = value
        return true
      },
    })
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation((() => pad) as unknown as HTMLCanvasElement['getContext'])
  }

  it('번호 동그라미는 통로 표가 덮는 설비에서도 지금 차례일 때만 찍힌다', async () => {
    // 통로 표가 지도 폭을 다 덮게 길다고 치면, 표 높이에 왼쪽 위 모서리가 걸리는 설비가 생긴다. 이름은 모두 안 드는 폭이다.
    const measure = (text: string) => (text.startsWith('DEMO') || text.length > 3 ? 4000 : 7)
    const scale = bigMapSize(SCENE_1F.size, { w: 0, h: 0, top: 0 }).scale
    const under = (unit: UnitBox) =>
      tagBoxes(SCENE_1F, scale, measure).some((tag) => unit.rect.y * scale + 9 > tag.top && unit.rect.y * scale - 9 < tag.top + tag.h)
    // 반입 전 · 예정 견본이 실리는 설비는 고르지 않는다.
    const pool = SCENE_1F.units.filter((unit) => !['DEMO-EQ-03', 'DEMO-EQ-06', 'DEMO-EQ-23'].includes(unit.id))
    const covered = pool.find(under)
    const clear = pool.filter((unit) => !under(unit))
    if (!covered || clear.length < 2) throw new Error('통로 표 높이에 걸리는 설비가 없다')
    drawOn(measure)
    const made = await touring({}, [clear[0]?.id ?? '', covered.id, clear[1]?.id ?? ''])
    openMap(made)
    expect(plan(made).dataset['tourDots']).toBe('1,3')
    key(made.box(), 'KeyN')
    openMap(made)
    expect(plan(made).dataset['tourDots']).toBe('1,2,3')
  })

  it('번호 동그라미는 이름이 꽉 찬 작은 상자에서는 지금 차례일 때만 찍힌다', async () => {
    // 한 글자 4.8px 이면 보관 설비 상자가 이름으로 꽉 찬다.
    drawOn((text) => text.length * 4.8)
    const made = await touring({}, [STOPS[0], DEMO_IDS.storageUnit, STOPS[2]])
    openMap(made)
    expect(plan(made).dataset['tourDots']).toBe('1,3')
    key(made.box(), 'KeyN')
    openMap(made)
    expect(plan(made).dataset['tourDots']).toBe('1,2,3')
    made.send({ act: 'tour', ids: [] })
    expect(plan(made).dataset['tourDots']).toBeUndefined()
  })

  it('「끝내기」 로 띠를 걷고 초점을 칸으로 돌리며, 같은 층을 다시 열어도 순회가 없다', async () => {
    const made = await touring()
    const pose = made.box().dataset['pose']
    clickBy(button(made, 'end'))
    expect(bar(made)).toBeNull()
    expect(made.box().hasAttribute('data-tour')).toBe(false)
    expect(made.box().hasAttribute('data-tour-id')).toBe(false)
    expect(made.box().dataset['pose']).toBe(pose)
    expect(document.activeElement).toBe(made.box())
    made.view.unmount()
    expect(bar(await ready())).toBeNull()
  })

  it('끝내지 않은 순회는 층마다 남는다 — 다른 층에는 띠가 없고, 돌아오면 그 차례 그대로다(기억을 잊으면 사라짐)', async () => {
    const made = await touring()
    key(made.box(), 'KeyN')
    made.view.unmount()
    const other = await ready({ data: demoFloor2FData() })
    expect(bar(other)).toBeNull()
    other.view.unmount()
    const again = await ready()
    expect(at(again)).toEqual(['2/3', STOPS[1]])
    key(again.box(), 'KeyN')
    expect(at(again)[0]).toBe('3/3')
    again.view.unmount()
    forgetSpace3DPoses()
    expect(bar(await ready())).toBeNull()
  })

  it('같은 층 새 답에서 빠진 설비는 차례에 남긴 채 건너뛰고 「없음 n대」 표지를 달며, 다시 생기면 그대로 다시 든다', async () => {
    const made = await touring()
    const { view, box, props } = made
    view.rerender(<Space3DView {...props} data={without(STOPS[1])} />)
    expect(at(made)).toEqual(['1/3', STOPS[0]])
    expect(missing(made)?.textContent).toContain(SPACE3D_TEXT.tourMissing(1))
    expect(tipOf(missing(made))).toBe(SPACE3D_TEXT.tourMissingHelp([unitName(inScene(STOPS[1]))]))
    openMap(made)
    expect(plan(made).dataset['tour']).toBe(`1:${STOPS[0]},3:${STOPS[2]}`)
    key(box(), 'KeyN')
    expect(at(made)).toEqual(['3/3', STOPS[2]])

    view.rerender(<Space3DView {...props} data={demoFloor1FData()} />)
    expect(missing(made)).toBeNull()
    key(box(), 'KeyP')
    expect(at(made)).toEqual(['2/3', STOPS[1]])

    // 지금 차례가 빠지면 차례 수는 그대로, 이름은 「(없음)」 으로 흐리고 앞 · 다음은 있는 설비로 간다.
    view.rerender(<Space3DView {...props} data={without(STOPS[1])} />)
    expect(at(made)).toEqual(['2/3', STOPS[1]])
    expect(shownName(made)).toBe(SPACE3D_TEXT.tourGone(unitName(inScene(STOPS[1]))))
    expect(named(made)?.firstElementChild?.hasAttribute('data-gone')).toBe(true)
    openMap(made)
    expect(plan(made).hasAttribute('data-tour-at')).toBe(false)
    key(box(), 'KeyN')
    expect(at(made)).toEqual(['3/3', STOPS[2]])
    expect(named(made)?.firstElementChild?.hasAttribute('data-gone')).toBe(false)

    // 모두 빠지면 「끝내기」 만 남는다.
    view.rerender(<Space3DView {...props} data={without(...STOPS)} />)
    expect([locked(button(made, 'prev')), locked(button(made, 'next')), locked(button(made, 'end'))]).toEqual([true, true, false])
    expect(missing(made)?.textContent).toContain(SPACE3D_TEXT.tourMissing(3))
    key(box(), 'KeyN')
    key(box(), 'KeyP')
    expect(at(made)[0]).toBe('3/3')
    clickBy(button(made, 'end'))
    expect(bar(made)).toBeNull()
  })

  it('초점을 쥔 「없음」 표지가 새 답으로 걷히면 초점이 칸으로 돌아와 순회 키를 그대로 받는다', async () => {
    const made = await touring()
    const { view, box, props } = made
    view.rerender(<Space3DView {...props} data={without(STOPS[1])} />)
    const mark = missing(made)
    if (!mark) throw new Error('「없음」 표지가 없다')
    act(() => mark.focus())
    expect(document.activeElement).toBe(mark)
    view.rerender(<Space3DView {...props} data={demoFloor1FData()} />)
    expect(missing(made)).toBeNull()
    expect(document.activeElement).toBe(box())
    key(box(), 'KeyN')
    expect(at(made)).toEqual(['2/3', STOPS[1]])
  })

  it('띠의 설비명 · 「없음」 표지는 Tab 으로 닿아 전체 이름 · 빠진 설비 이름 풍선을 연다', async () => {
    const made = await touring({ data: demoFloor1FData() })
    made.view.rerender(<Space3DView {...made.props} data={without(STOPS[1])} />)
    for (const [node, text] of [
      [named(made), unitName(inScene(STOPS[0]))],
      [missing(made), SPACE3D_TEXT.tourMissingHelp([unitName(inScene(STOPS[1]))])],
    ] as const) {
      if (!node) throw new Error('띠 글이 없다')
      expect(node.tabIndex).toBe(0)
      fireEvent.keyDown(document.body, { key: 'Tab' })
      act(() => node.focus())
      await waitFor(() => expect(made.view.getByRole('tooltip').textContent).toBe(text), { timeout: 2500 })
    }
  })

  it('찾기 칸에 글을 쳐 두 대 이상 걸리면 「순회 시작」 이 켜지고, 누르면 보이는 차례 그대로 첫 설비부터 순회한다', async () => {
    const made = await ready()
    openMap(made)
    const start = button(made, 'start')
    const lockedHere = () => [locked(button(made, 'start')), tipOf(button(made, 'start'))]
    expect(lockedHere()).toEqual([true, SPACE3D_TEXT.tourNeedTwo])
    for (const text of ['   ', 'DEMO-EQ-01', 'zzzzz']) {
      type(made, text)
      expect([text, ...lockedHere()]).toEqual([text, true, SPACE3D_TEXT.tourNeedTwo])
      clickBy(button(made, 'start'))
      expect(bar(made)).toBeNull()
      expect(made.box().dataset['map']).toBe('1')
    }
    type(made, '공정B')
    const want = findUnits(SCENE_1F.units, '공정B').map((unit) => unit.id)
    expect(want.length).toBeGreaterThan(1)
    expect(lockedHere()).toEqual([false, SPACE3D_TEXT.tourStartHelp(want.length)])
    expect(button(made, 'start')).toBe(start)
    // 단추로 옮기며 목록이 닫혀도 친 글로 거른 차례를 쓴다.
    enter(start)
    expect(made.box().dataset['map']).toBeUndefined()
    expect(at(made)).toEqual([`1/${want.length}`, want[0]])
    expect(document.activeElement).toBe(made.box())
    await waitFor(() => expect(made.view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(want[0]))
    openMap(made)
    expect((made.view.getByTestId('capa-space3d-find') as HTMLInputElement).value).toBe('')
    expect(plan(made).dataset['tour']).toBe(want.map((id, index) => `${index + 1}:${id}`).join(','))
  })

  it('순회가 있는 층에서 다른 글로 「순회 시작」 을 누르면 새 순회의 첫 설비부터 다시 선다', async () => {
    const made = await touring()
    key(made.box(), 'KeyN')
    expect(at(made)[0]).toBe('2/3')
    openMap(made)
    type(made, '공정A')
    const want = findUnits(SCENE_1F.units, '공정A').map((unit) => unit.id)
    clickBy(button(made, 'start'))
    expect(at(made)).toEqual([`1/${want.length}`, want[0]])
    expect(want[0]).not.toBe(STOPS[1])
    await waitFor(() => expect(made.view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(want[0]))
  })

  it('설 빈 자리가 없는 설비는 차례만 옮기고 자리는 그대로 둔 채 알림을 한 번 낸다', async () => {
    const made = await touring()
    const pose = made.box().dataset['pose']
    hold.noStand = STOPS[1]
    clickBy(button(made, 'next'))
    expect(made.notices).toEqual([['info', SPACE3D_CODES.stand, SPACE3D_TEXT.noStand(unitName(inScene(STOPS[1])))]])
    expect(at(made)).toEqual(['2/3', STOPS[1]])
    expect(made.box().dataset['pose']).toBe(pose)
    expect(document.activeElement).toBe(made.box())
    key(made.box(), 'KeyN')
    expect(at(made)[0]).toBe('3/3')
    expect(made.notices).toHaveLength(1)
    // 첫 설비가 그런 순회도 선다 — 옮기지 못했으니 지도는 연 채이고, 친 글은 비운다.
    openMap(made)
    type(made, '공정B')
    clickBy(button(made, 'start'))
    expect(findUnits(SCENE_1F.units, '공정B')[0]?.id).toBe(STOPS[1])
    expect(at(made)[1]).toBe(STOPS[1])
    expect(made.notices).toHaveLength(2)
    expect(made.box().dataset['map']).toBe('1')
    expect((made.view.getByTestId('capa-space3d-find') as HTMLInputElement).value).toBe('')
    expect(document.activeElement).toBe(made.box())
  })

  it('좁은 칸에서도 작은 지도 없이 띠가 서고, 머리 조각 차례는 그대로다', async () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? 320 : 0
    })
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? 600 : 0
    })
    const made = await touring({ lead: <button type="button">켜기</button> })
    expect(made.view.queryByTestId('capa-space3d-minimap')).toBeNull()
    expect(bar(made)).toBeTruthy()
    const head = made.box().querySelector('.capa-space3d-head') as HTMLElement
    expect([...head.children].map((node) => node.className || node.tagName.toLowerCase())).toEqual([
      'capa-space3d-lead',
      'capa-space3d-floor',
      expect.stringContaining('stl-field'),
      'capa-space3d-mapbtn',
      expect.stringContaining('st-help'),
    ])
    expect(head.contains(bar(made))).toBe(false)
  })
})

describe('3D 보는 점', () => {
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  /** 둘러보기로 선 칸 — 그리는 쪽이 선 뒤. */
  async function inOrbit(overrides: Partial<Space3DViewProps> = {}) {
    const held = mount(overrides)
    await waitFor(() => expect(held.box().dataset['ready']).toBe('1'))
    fireEvent.click(held.view.getByLabelText(SPACE3D_TEXT.orbit))
    expect(held.box().dataset['mode']).toBe('orbit')
    const viewer = hold.made[0]
    if (!viewer) throw new Error('그리는 쪽이 서지 않았다')
    const stage = held.box().querySelector('.capa-space3d-stage') as HTMLElement
    const openMap = () => {
      fireEvent.click(held.view.getByTestId('capa-space3d-map-toggle'))
      return held.view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    }
    return { ...held, viewer, stage, openMap }
  }

  const middleOf = (rect: { x: number; y: number; w: number; h: number }) => ({ x: rect.x + rect.w / 2, y: rect.y + rect.h / 2 })
  const storage = SCENE_1F.units.find((item) => item.id === DEMO_IDS.storageUnit)
  const openPortal = SCENE_1F.portals.find((portal) => portal.locked === null)
  const lockedPortal = SCENE_1F.portals.find((portal) => portal.locked !== null)
  if (!storage || !openPortal || !lockedPortal) throw new Error('합성 층에 볼 설비 · 통로가 없다')

  it('둘러보기에서 오른쪽 끌기 · Shift+왼쪽 끌기는 보는 곳을 밀고, 설비를 고르거나 돌리지 않는다 — 맨 왼쪽 끌기는 돌리기 그대로', async () => {
    const { box, stage, viewer } = await inOrbit()
    for (const init of [{ button: 2 }, { button: 0, shiftKey: true }]) {
      const before = { orbits: viewer.orbits.length, picks: viewer.picks.length, pans: viewer.pans.length }
      fireEvent.pointerDown(stage, { pointerId: 1, clientX: 50, clientY: 60, ...init })
      expect(box().dataset['drag']).toBe('pan')
      expect(document.activeElement).toBe(box())
      // 밀기인지는 누를 때 정한다 — 끄는 동안 Shift 를 떼도 이어진다.
      fireEvent.pointerMove(stage, { pointerId: 1, clientX: 80, clientY: 70 })
      fireEvent.pointerUp(stage, { pointerId: 1, clientX: 80, clientY: 70, button: init.button })
      expect(viewer.pans.slice(before.pans)).toEqual([[30, 10]])
      expect(box().dataset['drag']).toBeUndefined()
      // 덜 움직인 누름도 설비를 고르지 않는다.
      fireEvent.pointerDown(stage, { pointerId: 2, clientX: 50, clientY: 60, ...init })
      fireEvent.pointerUp(stage, { pointerId: 2, clientX: 50, clientY: 60, button: init.button })
      expect([viewer.orbits.length, viewer.picks.length]).toEqual([before.orbits, before.picks])
    }
    fireEvent.pointerDown(stage, { pointerId: 3, button: 2, clientX: 50, clientY: 60 })
    fireEvent.pointerCancel(stage, { pointerId: 3 })
    expect(box().dataset['drag']).toBeUndefined()
    const pans = viewer.pans.length
    fireEvent.pointerDown(stage, { pointerId: 4, button: 0, clientX: 50, clientY: 60 })
    expect(box().dataset['drag']).toBeUndefined()
    fireEvent.pointerMove(stage, { pointerId: 4, clientX: 80, clientY: 70 })
    fireEvent.pointerUp(stage, { pointerId: 4, button: 0, clientX: 80, clientY: 70 })
    expect(viewer.orbits.at(-1)).toEqual([30, 10, 0])
    expect(viewer.pans).toHaveLength(pans)
  })

  it('걷기에서 오른쪽 단추는 받지 않는다 — 끌어도 시선 · 보는 곳이 그대로이고 메뉴도 막지 않는다', async () => {
    const { box } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const stage = box().querySelector('.capa-space3d-stage') as HTMLElement
    const before = box().dataset['pose']
    fireEvent.pointerDown(stage, { pointerId: 1, button: 2, clientX: 50, clientY: 60 })
    expect(fireEvent.contextMenu(stage)).toBe(true)
    fireEvent.pointerMove(stage, { pointerId: 1, clientX: 180, clientY: 90 })
    fireEvent.pointerUp(stage, { pointerId: 1, button: 2, clientX: 180, clientY: 90 })
    await new Promise((resolve) => setTimeout(resolve, 60))
    expect(box().dataset['pose']).toBe(before)
    expect(box().dataset['drag']).toBeUndefined()
    expect(hold.made[0]?.pans).toEqual([])
    expect(fireEvent.contextMenu(document.body)).toBe(true)
  })

  it('둘러보기 칸에서는 브라우저 오른쪽 누름 메뉴를 막고, 오른쪽 밀기를 칸 밖에서 떼면 뒤따라온 메뉴를 한 번만 막는다', async () => {
    const { view, box, stage } = await inOrbit()
    expect(fireEvent.contextMenu(stage)).toBe(false)
    expect(fireEvent.contextMenu(stage)).toBe(false)
    expect(fireEvent.contextMenu(document.body)).toBe(true)
    const head = box().querySelector('.capa-space3d-head') as HTMLElement
    for (const outside of [head, document.body]) {
      fireEvent.pointerDown(stage, { pointerId: 1, button: 2, clientX: 50, clientY: 60 })
      fireEvent.pointerUp(stage, { pointerId: 1, button: 2, clientX: 5, clientY: 5 })
      expect(fireEvent.contextMenu(outside)).toBe(false)
      expect(fireEvent.contextMenu(outside)).toBe(true)
    }
    // 뗀 뒤 잠깐이 지나면 막지 않는다 — 다시 잡으면 새로 건다(앞 듣개의 시계가 새 듣개를 걷지 않는다).
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    const grab = () => fireEvent.pointerDown(stage, { pointerId: 2, button: 2, clientX: 50, clientY: 60 })
    const drop = () => fireEvent.pointerUp(stage, { pointerId: 2, button: 2, clientX: 5, clientY: 5 })
    grab()
    drop()
    act(() => vi.advanceTimersByTime(299))
    expect(fireEvent.contextMenu(head)).toBe(false)
    grab()
    drop()
    act(() => vi.advanceTimersByTime(300))
    expect(fireEvent.contextMenu(head)).toBe(true)
    grab()
    drop()
    act(() => vi.advanceTimersByTime(200))
    grab()
    act(() => vi.advanceTimersByTime(5000))
    drop()
    expect(fireEvent.contextMenu(head)).toBe(false)
    // 칸이 내려가면 듣개가 남지 않는다.
    grab()
    view.unmount()
    expect(fireEvent.contextMenu(document.body)).toBe(true)
  })

  it('0 · 숫자판 0 은 둘러보기를 처음 맞춤으로 옮겨 간다 — 수식키 · 되풀이 · 칸 밖에서는 받지 않고, 걷기에서는 아무 일이 없다', async () => {
    const { view, box, viewer } = await inOrbit()
    act(() => box().focus())
    expect(fireEvent.keyDown(box(), { code: 'Digit0', key: '0' })).toBe(false)
    expect(viewer.glides).toEqual([[{ kind: 'fit' }, ORBIT_GLIDE_MS]])
    expect(fireEvent.keyDown(box(), { code: 'Numpad0', key: '0' })).toBe(false)
    expect(viewer.glides).toHaveLength(2)
    expect(viewer.glides.at(-1)).toEqual([{ kind: 'fit' }, ORBIT_GLIDE_MS])
    for (const mod of ['ctrlKey', 'metaKey', 'altKey']) expect(fireEvent.keyDown(box(), { code: 'Digit0', key: '0', [mod]: true })).toBe(true)
    fireEvent.keyDown(box(), { code: 'Digit0', key: '0', repeat: true })
    expect(fireEvent.keyDown(document.body, { code: 'Digit0', key: '0' })).toBe(true)
    expect(viewer.glides).toHaveLength(2)
    // 「지도」 단추에 초점이 있어도 받는다.
    fireEvent.keyDown(view.getByTestId('capa-space3d-map-toggle'), { code: 'Digit0', key: '0' })
    expect(viewer.glides).toHaveLength(3)

    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.walk))
    expect(fireEvent.keyDown(box(), { code: 'Digit0', key: '0' })).toBe(true)
    expect(box().dataset['mode']).toBe('walk')
    expect(viewer.glides).toHaveLength(3)
  })

  it('큰 지도를 연 채 0 을 치거나 「전체 보기」 를 누르면 지도를 닫고 처음 맞춤으로 간다', async () => {
    const { view, box, viewer, openMap } = await inOrbit()
    openMap()
    expect(box().dataset['map']).toBe('1')
    fireEvent.keyDown(box(), { code: 'Digit0', key: '0' })
    expect(box().dataset['map']).toBeUndefined()
    expect(viewer.glides).toEqual([[{ kind: 'fit' }, ORBIT_GLIDE_MS]])
    openMap()
    fireEvent.click(view.getByTestId('capa-space3d-fit'))
    expect(box().dataset['map']).toBeUndefined()
    expect(viewer.glides).toHaveLength(2)
    expect(viewer.glides.at(-1)).toEqual([{ kind: 'fit' }, ORBIT_GLIDE_MS])
  })

  it('「전체 보기」 는 둘러보기에서만 발치에 서고, 마우스로 누르면 초점이 칸으로 · 키로 누르면 단추에 남는다', async () => {
    const { view, box, viewer } = await inOrbit()
    const fit = view.getByTestId('capa-space3d-fit')
    expect(view.getByTestId('capa-space3d-foot').contains(fit)).toBe(true)
    expect(box().querySelector('.capa-space3d-head')?.contains(fit)).toBe(false)
    expect(fit.textContent).toBe(SPACE3D_TEXT.fit)
    expect(fit.hasAttribute('aria-pressed')).toBe(false)
    fireEvent.pointerDown(fit)
    act(() => fit.focus())
    fireEvent.click(fit)
    expect(viewer.glides).toHaveLength(1)
    expect(document.activeElement).toBe(box())
    act(() => fit.focus())
    fireEvent.keyDown(fit, { code: 'Enter', key: 'Enter' })
    fireEvent.click(fit)
    expect(viewer.glides).toHaveLength(2)
    expect(document.activeElement).toBe(fit)
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.walk))
    expect(view.queryByTestId('capa-space3d-fit')).toBeNull()
    expect(box().querySelector('.capa-space3d-foot-row')?.childNodes).toHaveLength(0)
  })

  it('발치 「전체 보기」 에 초점이 있어도 0 · M 을 받는다', async () => {
    const { view, box, viewer } = await inOrbit()
    const fit = view.getByTestId('capa-space3d-fit')
    act(() => fit.focus())
    expect(fireEvent.keyDown(fit, { code: 'Digit0', key: '0' })).toBe(false)
    expect(viewer.glides).toEqual([[{ kind: 'fit' }, ORBIT_GLIDE_MS]])
    expect(fireEvent.keyDown(fit, { code: 'KeyM', key: 'm' })).toBe(false)
    expect(box().dataset['map']).toBe('1')
  })

  it('층을 옮기는 덮개가 덮인 동안 둘러보기로 바꿔도 0 · 「전체 보기」 · 작은 지도 누름은 쉰다', async () => {
    const { view, box, send, travels } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const viewer = hold.made[0]
    send({ act: 'pose', ...facing(openPortal.center, openPortal.normal, 4) })
    send({ act: 'walk', forward: 1, ms: 3000 })
    expect(box().querySelector('.capa-space3d-fade')?.hasAttribute('data-on')).toBe(true)
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    const before = box().dataset['pose']
    fireEvent.keyDown(box(), { code: 'Digit0', key: '0' })
    fireEvent.click(view.getByTestId('capa-space3d-fit'))
    const free = farFree(SCENE_1F, SCENE_1F.size.w * 0.5, SCENE_1F.size.h * 0.6)
    press(view.getByTestId('capa-space3d-minimap'), fitPoint(SCENE_1F, minimapSize(SCENE_1F.size), free.x, free.y))
    expect(viewer?.glides).toEqual([])
    expect(box().dataset['pose']).toBe(before)
    await waitFor(() => expect(travels).toHaveLength(1))
  })

  it('큰 지도를 두 번 누르면 둘째 누름은 지도 밑에 있던 그림 · 작은 지도를 고르지 않고, 잠시 뒤의 누름은 그대로 받는다', async () => {
    const { view, box, viewer, stage, openMap } = await inOrbit()
    let late = 0
    const clock = performance.now.bind(performance)
    vi.spyOn(performance, 'now').mockImplementation(() => clock() + late)
    // 둘째 누름 자리의 그림에는 다른 설비가 있다.
    hold.pick = DEMO_IDS.centerUnit
    const at = bigMapPoint(SCENE_1F, middleOf(storage.rect).x, middleOf(storage.rect).y)
    press(openMap(), at)
    press(stage, at)
    expect(viewer.picks).toEqual([])
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(storage.id)
    const before = { glides: viewer.glides.length, pose: box().dataset['pose'] }
    const free = farFree(SCENE_1F, SCENE_1F.size.w * 0.5, SCENE_1F.size.h * 0.6)
    const mini = fitPoint(SCENE_1F, minimapSize(SCENE_1F.size), free.x, free.y)
    press(view.getByTestId('capa-space3d-minimap'), mini)
    expect([viewer.glides.length, box().dataset['pose']]).toEqual([before.glides, before.pose])
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(storage.id)
    // 끌기는 그 사이에도 손을 따른다.
    fireEvent.pointerDown(stage, { pointerId: 1, button: 0, clientX: 50, clientY: 60 })
    fireEvent.pointerMove(stage, { pointerId: 1, clientX: 80, clientY: 70 })
    fireEvent.pointerUp(stage, { pointerId: 1, button: 0, clientX: 80, clientY: 70 })
    expect(viewer.orbits.at(-1)).toEqual([30, 10, 0])
    // 잠시 뒤.
    late += 600
    press(stage, at)
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(DEMO_IDS.centerUnit)
    press(view.getByTestId('capa-space3d-minimap'), mini)
    expect(viewer.glides).toHaveLength(before.glides + 1)

    // 도면 밖 덮개를 두 번 눌러 닫아도 같고, 키로 닫은 뒤의 누름은 곧바로 받는다.
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    openMap()
    const picks = viewer.picks.length
    press(view.getByTestId('capa-space3d-map'), {})
    press(stage, at)
    expect(viewer.picks).toHaveLength(picks)
    late += 600
    openMap()
    fireEvent.keyDown(box(), { code: 'Escape', key: 'Escape' })
    press(stage, at)
    expect(viewer.picks).toHaveLength(picks + 1)
  })

  it('걷기에서 큰 지도를 두 번 누르면 둘째 누름은 마우스를 잡지 않고, 잠시 뒤의 누름은 잡는다', async () => {
    const { view, box } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    let late = 0
    const clock = performance.now.bind(performance)
    vi.spyOn(performance, 'now').mockImplementation(() => clock() + late)
    const stage = box().querySelector('.capa-space3d-stage') as HTMLElement
    const grabs: number[] = []
    Object.assign(stage, { requestPointerLock: () => void grabs.push(1) })
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const free = farFree(SCENE_1F, SCENE_1F.size.w * 0.5, SCENE_1F.size.h * 0.6)
    const at = { pointerType: 'mouse', ...bigMapPoint(SCENE_1F, free.x, free.y) }
    press(view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' }), at)
    expect(box().dataset['map']).toBeUndefined()
    press(stage, at)
    expect(grabs).toEqual([])
    late += 600
    press(stage, at)
    expect(grabs).toEqual([1])
  })

  it('둘러보기로 데려온 설비는 데이터 창이 선 때 한 번, 창 밑에 보일 높이를 청한다 — 그림에서 직접 고른 설비에는 청하지 않는다', async () => {
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? 500 : 0
    })
    vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-panel') ? 260 : this.classList.contains('capa-space3d-head') ? 40 : 0
    })
    vi.spyOn(HTMLElement.prototype, 'offsetTop', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-head') ? 8 : 0
    })
    const { view, box, viewer, stage, openMap } = await inOrbit()
    const at = middleOf(storage.rect)
    press(openMap(), bigMapPoint(SCENE_1F, at.x, at.y))
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(storage.id)
    const top = panelClear(260, { w: 0, h: 500 }, { top: 8 + 40 + PANEL_EDGE_PX })
    expect(viewer.lowered).toEqual([[storage.id, top]])
    // 창 자리를 다시 잡아도(큰 지도 열고 닫기) 거듭 청하지 않는다.
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    expect(viewer.lowered).toHaveLength(1)
    const now = performance.now.bind(performance)
    vi.spyOn(performance, 'now').mockImplementation(() => now() + 600)
    hold.pick = DEMO_IDS.centerUnit
    press(stage, { clientX: 100, clientY: 100 })
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(DEMO_IDS.centerUnit)
    expect(viewer.lowered).toHaveLength(1)
  })

  it('움직임 줄이기 설정이면 0 · 지도 누름이 곧바로(0 ms) 간다', async () => {
    const { box, viewer, openMap } = await inOrbit()
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('reduce'), media: query, addEventListener: () => {}, removeEventListener: () => {} }))
    fireEvent.keyDown(box(), { code: 'Digit0', key: '0' })
    expect(viewer.glides.at(-1)).toEqual([{ kind: 'fit' }, 0])
    const at = middleOf(storage.rect)
    press(openMap(), bigMapPoint(SCENE_1F, at.x, at.y))
    expect(viewer.glides.at(-1)).toEqual([{ kind: 'look', ...at, close: true }, 0])
  })

  it('둘러보기에서 큰 지도의 설비를 누르면 보는 법 그대로 그 설비로 다가서고, 데이터 창 · 내 자리가 따르며 지도를 닫고 칸에 초점을 돌린다', async () => {
    const { view, box, viewer, openMap } = await inOrbit()
    const at = middleOf(storage.rect)
    const want = frontOfUnit(storage, SCENE_1F.spawn, SCENE_1F)
    if (!want) throw new Error('설 자리가 없다')
    press(openMap(), bigMapPoint(SCENE_1F, at.x, at.y))
    expect(box().dataset['mode']).toBe('orbit')
    expect(viewer.glides).toEqual([[{ kind: 'look', ...at, close: true }, ORBIT_GLIDE_MS]])
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(storage.id)
    expect(viewer.highlights.at(-1)).toBe(storage.id)
    expect(box().dataset['pose']).toBe(poseText(want))
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    expect(document.activeElement).toBe(box())
  })

  it('둘러보기에서 큰 지도의 통로 · 빈 바닥을 누르면 그곳을 보되 다가서지 않고, 데이터 창을 닫으며 층을 옮기지 않는다', async () => {
    const { view, box, send, viewer, openMap, travels, notices } = await inOrbit()
    for (const portal of [openPortal, lockedPortal]) {
      send({ act: 'pick', id: storage.id })
      expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(storage.id)
      press(openMap(), bigMapPoint(SCENE_1F, portal.center.x + portal.normal.x * 0.3, portal.center.y + portal.normal.y * 0.3))
      expect(viewer.glides.at(-1)).toEqual([{ kind: 'look', x: portal.center.x, y: portal.center.y }, ORBIT_GLIDE_MS])
      expect(view.queryByTestId('capa-space3d-panel')).toBeNull()
      const door = frontOfPortal(portal, SCENE_1F)
      if (!door) throw new Error('통로 앞 자리가 없다')
      expect(box().dataset['pose']).toBe(poseText(door))
      expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    }
    await new Promise((resolve) => setTimeout(resolve, FADE_MS + 100))
    expect(travels).toEqual([])
    expect(notices).toEqual([])
    expect(box().dataset['floor']).toBe('C1 1F')
    expect(box().dataset['mode']).toBe('orbit')

    send({ act: 'pick', id: storage.id })
    const free = farFree(SCENE_1F, SCENE_1F.size.w * 0.5, SCENE_1F.size.h * 0.6)
    const yaw = box().dataset['pose']?.split(',').slice(2).join(',')
    press(openMap(), bigMapPoint(SCENE_1F, free.x, free.y))
    const [goal, ms] = viewer.glides.at(-1) ?? []
    if (goal?.kind !== 'look') throw new Error('옮겨 가지 않았다')
    expect(ms).toBe(ORBIT_GLIDE_MS)
    expect(goal.x).toBeCloseTo(free.x, 6)
    expect(goal.y).toBeCloseTo(free.y, 6)
    expect(goal.close).toBeUndefined()
    expect(box().dataset['pose']).toBe(`${free.x.toFixed(2)},${free.y.toFixed(2)},${yaw}`)
    expect(view.queryByTestId('capa-space3d-panel')).toBeNull()
  })

  it('설 자리가 없는 설비여도 둘러보기는 그곳을 보고 지도를 닫는다 — 내 자리는 그대로', async () => {
    // 층을 설비 하나가 거의 다 덮어 앞에 설 빈 자리가 없다.
    const data = demoFloor1FData()
    const wide = (data['items'] as Record<string, unknown>[]).find((row) => row['id'] === DEMO_IDS.centerUnit)
    if (!wide) throw new Error('넓힐 설비가 없다')
    Object.assign(wide, { x: 0.2, y: 0.2, w: SCENE_1F.size.w - 0.4, h: SCENE_1F.size.h - 0.4 })
    const scene = buildScene({ data, floors: DEMO_FLOORS })
    const unit = scene.units.find((item) => item.id === DEMO_IDS.centerUnit)
    if (!unit) throw new Error('넓힌 설비가 없다')
    expect(frontOfUnit(unit, scene.spawn, scene)).toBeNull()
    const { view, box, viewer, openMap } = await inOrbit({ data })
    const before = box().dataset['pose']
    // 위에 그린 다른 설비 · 통로가 없는 자리를 누른다.
    let spot: { x: number; y: number } | null = null
    for (let x = 2; x < scene.size.w - 2 && !spot; x += 1) {
      const hit = mapHit(x, scene.size.h * 0.4, scene, 1)
      if (hit?.kind === 'unit' && hit.unit.id === unit.id) spot = { x, y: scene.size.h * 0.4 }
    }
    if (!spot) throw new Error('누를 자리가 없다')
    press(openMap(), bigMapPoint(scene, spot.x, spot.y))
    expect(viewer.glides.at(-1)).toEqual([{ kind: 'look', ...middleOf(unit.rect), close: true }, ORBIT_GLIDE_MS])
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(unit.id)
    expect(box().dataset['pose']).toBe(before)
  })

  it('둘러보기 작은 지도는 설비 위를 눌러도 보는 곳이 그 자리로 가고(내 자리 그대로), 빈 곳이면 내 자리도 옮기며 데이터 창을 닫는다', async () => {
    const { view, box, send, viewer } = await inOrbit()
    const map = view.getByTestId('capa-space3d-minimap')
    const fit = minimapSize(SCENE_1F.size)
    const busy = middleOf(storage.rect)
    const before = box().dataset['pose']
    send({ act: 'pick', id: storage.id })
    press(map, fitPoint(SCENE_1F, fit, busy.x, busy.y))
    const [onUnit] = viewer.glides.at(-1) ?? []
    if (onUnit?.kind !== 'look') throw new Error('옮겨 가지 않았다')
    expect([onUnit.x, onUnit.y]).toEqual([expect.closeTo(busy.x, 6), expect.closeTo(busy.y, 6)])
    expect(onUnit.close).toBeUndefined()
    expect(box().dataset['pose']).toBe(before)
    expect(view.queryByTestId('capa-space3d-panel')).toBeNull()
    const free = farFree(SCENE_1F, SCENE_1F.size.w * 0.5, SCENE_1F.size.h * 0.6)
    press(map, fitPoint(SCENE_1F, fit, free.x, free.y))
    const [onFloor, ms] = viewer.glides.at(-1) ?? []
    if (onFloor?.kind !== 'look') throw new Error('옮겨 가지 않았다')
    expect([onFloor.x, onFloor.y, ms]).toEqual([expect.closeTo(free.x, 6), expect.closeTo(free.y, 6), ORBIT_GLIDE_MS])
    expect(box().dataset['pose']?.startsWith(`${free.x.toFixed(2)},${free.y.toFixed(2)},`)).toBe(true)
    expect(box().dataset['mode']).toBe('orbit')
  })

  it('갈고리 — 둘러보기 자리 · 옮겨 가는 중을 칸에 적고, 명령 fit · look · pan 이 그리는 쪽에 닿는다(걷기에서는 받지 않음)', async () => {
    const { box, send, viewer } = await inOrbit()
    await waitFor(() => expect(box().dataset['orbit']).toBe('30.00,20.00,1.57,0.95,60.00'))
    expect(box().dataset['glide']).toBe('')
    viewer.orbit = { x: 1, y: 2.345, az: -0.5, el: 0.2, dist: 24 }
    viewer.gliding = true
    send({ act: 'look', x: 12, y: 7 })
    expect(viewer.glides).toEqual([[{ kind: 'look', x: 12, y: 7, close: false }, ORBIT_GLIDE_MS]])
    await waitFor(() => expect(box().dataset['orbit']).toBe('1.00,2.35,-0.50,0.20,24.00'))
    expect(box().dataset['glide']).toBe('1')
    send({ act: 'look', x: 3, close: true })
    expect(viewer.glides.at(-1)).toEqual([{ kind: 'look', x: 3, y: 2.345, close: true }, ORBIT_GLIDE_MS])
    send({ act: 'fit' })
    expect(viewer.glides.at(-1)).toEqual([{ kind: 'fit' }, ORBIT_GLIDE_MS])
    send({ act: 'pan', dx: 4, dy: -6 })
    expect(viewer.pans).toEqual([[4, -6]])
    send({ act: 'mode', mode: 'walk' })
    const count = viewer.glides.length
    send({ act: 'look', x: 1, y: 1 })
    send({ act: 'fit' })
    send({ act: 'pan', dx: 1, dy: 1 })
    expect([viewer.glides.length, viewer.pans.length]).toEqual([count, 1])
  })

  it('옮겨 가는 동안 프레임마다 이어 그리고, 멎으면 다시 그리지 않는다', async () => {
    const { viewer } = await inOrbit()
    await new Promise((resolve) => setTimeout(resolve, 80))
    const still = viewer.renders
    await new Promise((resolve) => setTimeout(resolve, 80))
    expect(viewer.renders).toBe(still)
    viewer.moving = 4
    await waitFor(() => expect(viewer.moving).toBe(0))
    await waitFor(() => expect(viewer.renders).toBe(still + 4))
  })

  it('좁은 칸에서도 둘러보기 「전체 보기」 가 서고 작은 지도는 걷힌다', async () => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? MINIMAP_NARROW_PX - 90 : 0
    })
    const { view } = await inOrbit()
    expect(view.getByTestId('capa-space3d-fit')).toBeTruthy()
    expect(view.queryByTestId('capa-space3d-minimap')).toBeNull()
  })
})

describe('3D 화면 읽기 · 누름', () => {
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  const only = (id: string, scene: FloorScene = SCENE_1F): FloorScene => {
    const units = scene.units.filter((item) => item.id === id)
    if (!units.length) throw new Error(`합성 층에 ${id} 가 없다`)
    return { ...scene, units }
  }
  const UNIT_A = 'DEMO-EQ-01'
  const UNIT_B = 'DEMO-EQ-04'
  /** 설비 하나를 d m 앞에서 바라보는 자세 — 그 시선이 정말 그 설비인지까지 본다. */
  const seeing = (id: string, d = 3): Pose => {
    const { pose } = lookingAt(only(id), d)
    const hit = gazeTarget(pose, SCENE_1F)
    if (hit?.id !== id || Math.abs(hit.distance - d) > 0.01) throw new Error(`${id} 를 ${d} m 에서 바라볼 자리가 없다`)
    return pose
  }
  /** 바라보는 설비가 없는 자세. */
  const seeingNothing = (): Pose => {
    for (let y = 1; y < SCENE_1F.size.h; y += 1) {
      for (let x = 1; x < SCENE_1F.size.w; x += 1) {
        for (const yaw of [0, Math.PI / 2, Math.PI, -Math.PI / 2]) {
          const pose = { x, y, yaw, pitch: 0 }
          if (isFree(x, y, SCENE_1F) && gazeTarget(pose, SCENE_1F) === null) return pose
        }
      }
    }
    throw new Error('설비가 보이지 않는 자리가 없다')
  }

  /** 3D 가 선 뒤 시계만 가짜로 바꾼 칸. */
  async function quiet(overrides: Partial<Space3DViewProps> = {}) {
    const held = mount(overrides)
    const region = held.view.getByTestId('capa-space3d-said')
    expect(region.textContent).toBe('')
    await waitFor(() => expect(held.box().dataset['ready']).toBe('1'))
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    const said = () => held.view.getByTestId('capa-space3d-said').textContent
    const wait = (ms: number) => act(() => void vi.advanceTimersByTime(ms))
    const key = (code: string, name: string) => fireEvent.keyDown(held.box(), { code, key: name })
    return { ...held, region, said, wait, key }
  }

  it('화면 읽기 — 바라본 설비는 멈춘 뒤 한 번 읽고, 걷는 동안 · 큰 지도 연 동안 · 같은 설비는 다시 읽지 않는다', async () => {
    const { view, box, send, region, said, wait, key } = await quiet()
    expect(region.getAttribute('aria-live')).toBe('polite')
    expect(region.getAttribute('aria-atomic')).toBe('true')
    expect(region.className).toBe('capa-sr-only')
    expect(box().contains(region)).toBe(true)
    const a = SPACE3D_TEXT.said(UNIT_A, ['그룹 A', '가용'], '3 m')
    const b = SPACE3D_TEXT.said(UNIT_B, ['그룹 B', '가용'], '3 m')

    send({ act: 'pose', ...seeing(UNIT_A) })
    wait(SAY_SETTLE_MS - 1)
    expect(said()).toBe('')
    wait(1)
    expect(said()).toBe(a)
    // 데이터 창에는 읽기 표지를 달지 않는다(거리가 걸음마다 바뀐다).
    expect(view.getByTestId('capa-space3d-panel').closest('[aria-live]')).toBeNull()

    // 같은 설비를 본 채 다가서도 다시 읽지 않는다.
    send({ act: 'pose', ...seeing(UNIT_A, 2.5) })
    wait(2 * SAY_SETTLE_MS)
    expect(said()).toBe(a)

    // 걷는 중 — 멈출 때까지 미룬다.
    for (const d of [4, 3.5, 3]) {
      send({ act: 'pose', ...seeing(UNIT_B, d) })
      wait(300)
      expect(said()).toBe(a)
    }
    wait(SAY_SETTLE_MS - 301)
    expect(said()).toBe(a)
    wait(1)
    expect(said()).toBe(b)

    // 큰 지도를 연 동안은 쉬고, 닫고 멈추면 읽는다.
    key('KeyM', 'm')
    expect(box().dataset['map']).toBe('1')
    send({ act: 'pose', ...seeing(UNIT_A) })
    wait(2 * SAY_SETTLE_MS)
    expect(said()).toBe(b)
    key('KeyM', 'm')
    wait(SAY_SETTLE_MS - 1)
    expect(said()).toBe(b)
    wait(1)
    expect(said()).toBe(a)

    // 잠깐 다른 곳을 스친 것으로는 다시 읽지 않고, 설비를 잃은 채 멈췄다 돌아오면 다시 읽는다(같은 글이면 비운 뒤 다음 틱에 쓴다).
    send({ act: 'pose', ...seeingNothing() })
    wait(SAY_SETTLE_MS - 1)
    send({ act: 'pose', ...seeing(UNIT_A) })
    wait(SAY_SETTLE_MS)
    expect(said()).toBe(a)
    send({ act: 'pose', ...seeingNothing() })
    wait(SAY_SETTLE_MS)
    expect(said()).toBe(a)
    send({ act: 'pose', ...seeing(UNIT_A) })
    wait(SAY_SETTLE_MS)
    expect(said()).toBe('')
    wait(0)
    expect(said()).toBe(a)

    // 거리는 멈춘 자리에서 잰다 — 시계가 도는 동안 다가서면 다가선 거리다.
    send({ act: 'pose', ...seeingNothing() })
    wait(SAY_SETTLE_MS)
    send({ act: 'pose', ...seeing(UNIT_A) })
    wait(400)
    send({ act: 'pose', ...seeing(UNIT_A, 2) })
    wait(SAY_SETTLE_MS)
    expect(said()).toBe(SPACE3D_TEXT.said(UNIT_A, ['그룹 A', '가용'], '2 m'))
    // 구역은 다시 서지 않는다(처음부터 있던 그 구역이라야 더한 글이 읽힌다).
    expect(view.getByTestId('capa-space3d-said')).toBe(region)
  })

  it('둘러보기 누름은 곧바로 거리 없이 읽는다 — 큰 지도로 골라도 같고, 닫는 것은 읽지 않는다', async () => {
    const { view, box, send, said, wait, key } = await quiet()
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    const a = SPACE3D_TEXT.said(UNIT_A, ['그룹 A', '가용'], null)
    expect(a).toBe('DEMO-EQ-01 · 그룹 A · 가용')
    send({ act: 'pick', id: UNIT_A })
    wait(0)
    expect(said()).toBe(a)
    key('Escape', 'Escape')
    expect(view.queryByTestId('capa-space3d-panel')).toBeNull()
    wait(2 * SAY_SETTLE_MS)
    expect(said()).toBe(a)
    // 닫았다 같은 설비를 다시 고르면 다시 읽는다.
    hold.pick = UNIT_A
    press(box().querySelector('.capa-space3d-stage') as HTMLElement, { clientX: 50, clientY: 60 })
    wait(0)
    expect(said()).toBe('')
    wait(0)
    expect(said()).toBe(a)

    const unit = SCENE_1F.units.find((item) => item.id === UNIT_B)
    if (!unit) throw new Error('설비가 없다')
    key('KeyM', 'm')
    wait(2 * SAY_SETTLE_MS)
    expect(said()).toBe(a)
    press(view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' }), bigMapPoint(SCENE_1F, unit.rect.x + unit.rect.w / 2, unit.rect.y + unit.rect.h / 2))
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    wait(0)
    expect(said()).toBe(SPACE3D_TEXT.said(UNIT_B, ['그룹 B', '가용'], null))
  })

  it('화면 읽기 글은 범례와 단계가 같으면 한 번만 말하고, 범례가 없으면 뺀다', async () => {
    const data = demoFloor1FData()
    const entries = (data['legend'] as { entries: Record<string, unknown>[] }).entries
    const first = entries.find((item) => item['label'] === '그룹 A 2대')
    if (!first) throw new Error('범례 칸이 없다')
    first['label'] = '가용 2대'
    const { view, send, said, wait, props } = await quiet({ data })
    send({ act: 'pose', ...seeing(UNIT_A) })
    wait(SAY_SETTLE_MS)
    expect(said()).toBe('DEMO-EQ-01 · 가용 · 3 m')
    const bare = { ...demoFloor1FData(), epoch: 'demo-c1-1f|2', legend: { entries: [], asOf: '' } }
    view.rerender(<Space3DView {...props} data={bare} />)
    send({ act: 'pose', ...seeing(UNIT_B) })
    wait(SAY_SETTLE_MS)
    expect(said()).toBe('DEMO-EQ-04 · 가용 · 3 m')
  })

  it('통로로 닿은 도착은 읽지 않는다 — 다른 설비를 보고 멈추면 읽고, 다른 길로 연 같은 자리면 읽는다', async () => {
    // 2F 도착 자리 앞에 설비를 세운다(합성 층 그대로면 도착 자리에서 보이는 설비가 없다).
    const data = demoFloor2FData()
    const item = (data['items'] as Record<string, unknown>[]).find((row) => row['id'] === 'DEMO-EQ-22')
    if (!item) throw new Error('옮길 설비가 없다')
    Object.assign(item, { x: 17, y: 8 })
    data['marks'] = (data['marks'] as Record<string, unknown>[]).filter((row) => row['kind'] !== 'column')
    const scene = buildScene({ data, floors: DEMO_FLOORS })
    const pose = arrivalPose(scene, 'C1 1F')
    const hit = gazeTarget(pose, scene)
    expect(hit?.id).toBe('DEMO-EQ-22')
    const line = SPACE3D_TEXT.said('DEMO-EQ-22', ['그룹 A', '셋업 진행중'], distanceText(hit?.distance ?? 0))

    const arrived = await quiet({ data, arrivalFrom: 'C1 1F' })
    expect(arrived.box().dataset['gaze']).toBe('DEMO-EQ-22')
    arrived.send({ act: 'pose', ...pose })
    arrived.wait(2 * SAY_SETTLE_MS)
    expect(arrived.said()).toBe('')
    const other = lookingAt(only('DEMO-EQ-21', scene))
    arrived.send({ act: 'pose', ...other.pose })
    arrived.wait(SAY_SETTLE_MS)
    expect(arrived.said()).toContain('DEMO-EQ-21')
    // 내려가면 걸어 둔 읽기 시계도 걷힌다.
    arrived.send({ act: 'pose', ...pose })
    expect(vi.getTimerCount()).toBeGreaterThan(0)
    arrived.view.unmount()
    expect(vi.getTimerCount()).toBe(0)
    vi.useRealTimers()

    const opened = await quiet({ data })
    expect(opened.box().dataset['pose']).toBe(poseText(pose))
    opened.send({ act: 'pose', ...pose })
    opened.wait(SAY_SETTLE_MS)
    expect(opened.said()).toBe(line)
  })

  it('층을 옮기는 덮개가 덮인 동안에는 바라본 설비를 읽지 않는다', async () => {
    const { box, send, said, wait } = await quiet()
    const open = SCENE_1F.portals.find((portal) => portal.locked === null)
    if (!open) throw new Error('열린 통로가 없다')
    send({ act: 'pose', ...facing(open.center, open.normal, 4) })
    send({ act: 'walk', forward: 1, ms: 3000 })
    expect(box().querySelector('.capa-space3d-fade')?.hasAttribute('data-on')).toBe(true)
    send({ act: 'pose', ...seeing(UNIT_A) })
    expect(box().dataset['gaze']).toBe(UNIT_A)
    wait(3 * SAY_SETTLE_MS)
    expect(said()).toBe('')
  })

  it('큰 지도 — 설비 위에서 눌러 20px 끌고 떼거나 취소되면 지도는 연 채 자리 그대로이고, 떼지 않은 누름도 고르지 않는다', async () => {
    const { view, box } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const plan = view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    const unit = SCENE_1F.units.find((item) => item.id === UNIT_A)
    if (!unit) throw new Error('설비가 없다')
    const at = bigMapPoint(SCENE_1F, unit.rect.x + unit.rect.w / 2, unit.rect.y + unit.rect.h / 2)
    const before = box().dataset['pose']
    const same = () => {
      expect(box().dataset['map']).toBe('1')
      expect(box().dataset['pose']).toBe(before)
    }
    const hand = { pointerId: 4, button: 0 }
    fireEvent.pointerDown(plan, { ...hand, ...at })
    same()
    for (const dx of [10, 20]) fireEvent.pointerMove(plan, { ...hand, clientX: at.clientX + dx, clientY: at.clientY })
    fireEvent.pointerUp(plan, { ...hand, clientX: at.clientX + 20, clientY: at.clientY })
    same()
    fireEvent.pointerDown(plan, { ...hand, ...at })
    fireEvent.pointerCancel(plan, hand)
    fireEvent.pointerUp(plan, { ...hand, ...at })
    same()
    // 끌고 난 뒤의 짚기는 그대로 따라간다.
    fireEvent.pointerMove(plan, { ...hand, ...at })
    expect(plan.dataset['hover']).toBe(UNIT_A)
    press(plan, at)
    expect(box().dataset['map']).toBeUndefined()
    expect(box().dataset['pose']).not.toBe(before)
  })

  it('큰 지도를 연 동안 데이터 창 · 조준 점이 서지 않고, 닫으면 같은 창이 제자리에 다시 선다', async () => {
    const { view, box, send } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const panel = () => view.queryByTestId('capa-space3d-panel')
    const aim = () => box().querySelector('.capa-space3d-aim')
    const toggle = () => fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    send({ act: 'pose', ...seeing(UNIT_A) })
    expect(panel()?.dataset['unit']).toBe(UNIT_A)
    expect(aim()).toBeTruthy()
    const placed = panel()?.style.transform
    expect(placed).toMatch(/^translate\(/)
    toggle()
    expect(panel()).toBeNull()
    expect(aim()).toBeNull()
    // 고른 것 · 시선은 그대로 쥔다.
    expect(box().dataset['gaze']).toBe(UNIT_A)
    // 닫힌 그 회차에 이미 제자리다(다음 프레임을 기다리지 않는다).
    fireEvent.keyDown(box(), { code: 'Escape', key: 'Escape' })
    expect(panel()?.dataset['unit']).toBe(UNIT_A)
    expect(panel()?.style.transform).toBe(placed)
    expect(aim()).toBeTruthy()

    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    send({ act: 'pick', id: UNIT_B })
    expect(panel()?.dataset['unit']).toBe(UNIT_B)
    toggle()
    expect(panel()).toBeNull()
    toggle()
    expect(panel()?.dataset['unit']).toBe(UNIT_B)
    expect(panel()?.style.transform).toMatch(/^translate\(/)
    expect(aim()).toBeNull()
  })

  it('마우스 아래 있던 데이터 창이 지도를 열며 걷혀 들어옴을 못 받아도, 도면 위에서 움직이면 풍선이 지연 뒤 한 번 선다', async () => {
    const { view, send, wait, key } = await quiet()
    send({ act: 'pose', ...seeing(UNIT_A) })
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(UNIT_A)
    key('KeyM', 'm')
    const plan = view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    const unit = SCENE_1F.units[0]
    if (!unit) throw new Error('설비가 없다')
    const at = bigMapPoint(SCENE_1F, unit.rect.x + unit.rect.w / 2, unit.rect.y + unit.rect.h / 2)
    // 걷힌 요소에서 넘어온 들어옴 — 브라우저는 나감 없이 이것만 보내고 React 는 버린다.
    const over = () => fireEvent.pointerOver(plan, { ...at, relatedTarget: plan.ownerDocument.querySelector('.capa-space3d-stage') })
    over()
    wait(2 * tipDelayMs())
    expect(view.queryByRole('tooltip')).toBeNull()
    // 움직이는 동안 지연을 거듭 다시 재지 않는다.
    fireEvent.pointerMove(plan, at)
    wait(tipDelayMs() - 1)
    expect(view.queryByRole('tooltip')).toBeNull()
    fireEvent.pointerMove(plan, at)
    wait(1)
    expect(view.getByRole('tooltip').textContent).toBe([unitName(unit), ...unitWords(unit)].join(' · '))
    // 나갔다 다시 들면 다시 지연부터다.
    fireEvent.pointerLeave(plan)
    expect(view.queryByRole('tooltip')).toBeNull()
    over()
    fireEvent.pointerMove(plan, at)
    wait(tipDelayMs() - 1)
    expect(view.queryByRole('tooltip')).toBeNull()
    wait(1)
    expect(view.getByRole('tooltip')).toBeTruthy()
  })

  it('데이터 창은 칸에 드는 높이로 묶이고, 창 위 휠은 둘러보기를 다가서게 하지 않는다', async () => {
    // 칸 높이 500 · 머리 조각 아래 끝 100(8 + 92) · 발치 높이 42(아래 틈 8) 를 흉내 낸다.
    const isFoot = (node: Element) => node.classList.contains('capa-space3d-foot') && node.querySelector('button') !== null
    const isHead = (node: Element) => node.classList.contains('capa-space3d-head')
    const sizes = vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? 500 : 0
    })
    vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return isHead(this) ? 92 : isFoot(this) ? 42 : 0
    })
    vi.spyOn(HTMLElement.prototype, 'offsetTop', 'get').mockImplementation(function (this: HTMLElement) {
      return isHead(this) ? 8 : isFoot(this) ? 450 : 0
    })
    const { view, box, send } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const panel = () => view.getByTestId('capa-space3d-panel')
    send({ act: 'pose', ...seeing(UNIT_A) })
    expect(panel().style.maxHeight).toBe(`${500 - 100 - 16}px`)
    expect(fireEvent.wheel(panel(), { deltaY: 120 })).toBe(true)

    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    send({ act: 'pick', id: UNIT_A })
    // 발치 줄이 선 것은 칸 조각 관찰자가 알린다 — 시험 창에는 없어, 다시 재는 다른 길(큰 지도 열기)로 잰다.
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    expect(panel().style.maxHeight).toBe(`${500 - 100 - 50 - 16}px`)
    const viewer = hold.made[0]
    const count = viewer?.orbits.length ?? 0
    const name = panel().querySelector('.capa-space3d-panel-name') as HTMLElement
    for (const node of [panel(), name]) expect(fireEvent.wheel(node, { deltaY: 120 })).toBe(true)
    expect(viewer?.orbits).toHaveLength(count)
    expect(fireEvent.wheel(box().querySelector('.capa-space3d-host') as HTMLElement, { deltaY: 120 })).toBe(false)
    expect(viewer?.orbits.slice(count)).toEqual([[0, 0, -1]])
    view.unmount()

    // 못 잰 칸이면 묶지 않는다.
    sizes.mockImplementation(() => 0)
    forgetSpace3DPoses()
    const bare = mount()
    await waitFor(() => expect(bare.box().dataset['ready']).toBe('1'))
    bare.send({ act: 'pose', ...seeing(UNIT_A) })
    expect(bare.view.getByTestId('capa-space3d-panel').style.maxHeight).toBe('')
  })

  it('「n줄 더 보기」 를 마우스로 누르면 초점이 칸으로 돌아와 곧바로 키를 받고, 키로 누르면 단추에 남는다', async () => {
    // 비가동 구간을 실어 줄을 10줄 넘게 늘린다.
    const data = demoFloor1FData()
    const item = (data['items'] as Record<string, unknown>[]).find((row) => row['id'] === UNIT_A)
    if (!item) throw new Error('늘릴 설비가 없다')
    item['offline'] = [['2026-12-05', null]]
    const unit = buildScene({ data, floors: DEMO_FLOORS }).units.find((held) => held.id === UNIT_A)
    if (!unit || panelFacts(unit).length <= PANEL_ROWS) throw new Error(`상태 줄이 ${PANEL_ROWS}줄을 넘지 않는다`)
    const { view, box, send } = mount({ data })
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    send({ act: 'pick', id: unit.id })
    const more = () => view.getByTestId('capa-space3d-panel').querySelector('.capa-space3d-more') as HTMLElement
    const rows = () => view.getByTestId('capa-space3d-panel').querySelectorAll('.capa-space3d-fact').length
    act(() => more().focus())
    fireEvent.keyDown(more(), { code: 'Enter', key: 'Enter' })
    fireEvent.click(more())
    expect(rows()).toBe(panelFacts(unit).length)
    expect(document.activeElement).toBe(more())
    fireEvent.pointerDown(more())
    act(() => more().focus())
    fireEvent.click(more())
    expect(rows()).toBe(PANEL_ROWS)
    expect(document.activeElement).toBe(box())
    fireEvent.keyDown(document.activeElement as Element, { code: 'Escape', key: 'Escape' })
    expect(view.queryByTestId('capa-space3d-panel')).toBeNull()
  })

  it('데이터 창 크기가 바뀌면(줄을 펴고 접음) 선 채로도 곧바로 자리를 다시 잡는다', async () => {
    const watched = new Map<Element, ResizeObserverCallback>()
    class FakeResizeObserver {
      private readonly run: ResizeObserverCallback
      private readonly mine: Element[] = []
      constructor(run: ResizeObserverCallback) {
        this.run = run
      }
      observe(target: Element) {
        this.mine.push(target)
        watched.set(target, this.run)
      }
      unobserve() {}
      disconnect() {
        for (const target of this.mine) watched.delete(target)
      }
    }
    vi.stubGlobal('ResizeObserver', FakeResizeObserver)
    let tall = 40
    vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-panel') ? tall : 0
    })
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? 500 : 0
    })
    const { view, box, send } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    send({ act: 'pose', ...seeing(UNIT_A) })
    const panel = view.getByTestId('capa-space3d-panel')
    const top = () => Number(/translate\([^,]+, (-?\d+)px\)/.exec(panel.style.transform)?.[1])
    expect(top()).toBe(150 - 40 - PANEL_LIFT_PX)
    tall = 120
    act(() => watched.get(panel)?.([], {} as ResizeObserver))
    expect(top()).toBe(150 - 120 - PANEL_LIFT_PX)
    // 창이 걷히면 관찰도 걷는다.
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    expect(watched.has(panel)).toBe(false)
  })

  it('걷기에서는 데이터 창이 보고 있는 설비의 이름판 · 표지 판 옆에 서고, 둘러보기에서는 설비 위 그대로다', async () => {
    const sized = (name: string, panelPx: number, stagePx: number) => function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-panel') ? panelPx : name.startsWith('client') && this.classList.contains('capa-space3d-stage') ? stagePx : 0
    }
    for (const [name, panelPx, stagePx] of [['offsetWidth', 220, 0], ['offsetHeight', 180, 0], ['clientWidth', 0, 1300], ['clientHeight', 0, 780]] as const) vi.spyOn(HTMLElement.prototype, name, 'get').mockImplementation(sized(name, panelPx, stagePx))
    const { view, box, send } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const at = () => Number(/translate\((-?\d+)px/.exec(view.getByTestId('capa-space3d-panel').style.transform)?.[1])
    const pose = seeing(UNIT_A)
    const plate = plateOnScreen(unitOf(SCENE_1F, UNIT_A), pose, { w: 1300, h: 780 })
    if (!plate) throw new Error('이름판이 보이지 않는다')
    hold.point = { x: 650, y: plate.y + 20, visible: true }
    send({ act: 'pose', ...pose })
    expect(plate.x < 650 && plate.x + plate.w > 650).toBe(true)
    const right = Math.round(plate.x + plate.w + PANEL_EDGE_PX)
    expect(at()).toBe(right)
    // 같은 설비를 보는 동안에는 왼쪽이 더 가까워져도 선 옆을 지킨다.
    hold.point = { x: 600, y: plate.y + 20, visible: true }
    send({ act: 'pose', ...pose })
    expect(at()).toBe(right)
    // 설비 윗면 자리가 글 밖으로 벗어나도 그 자리에 머물고, 눈을 돌려 창이 걷혔다 다시 서면 설비 위에서 시작한다.
    expect(plate.x).toBeGreaterThan(20 + 220 + PANEL_EDGE_PX)
    hold.point = { x: 130, y: plate.y + 20, visible: true }
    send({ act: 'pose', ...pose })
    expect(at()).toBe(right)
    send({ act: 'pose', ...pose, yaw: pose.yaw + Math.PI })
    expect(view.queryByTestId('capa-space3d-panel')).toBeNull()
    send({ act: 'pose', ...pose })
    expect(at()).toBe(20)
    hold.point = { x: 650, y: plate.y + 20, visible: true }
    send({ act: 'mode', mode: 'orbit' })
    send({ act: 'pick', id: UNIT_A })
    expect(at()).toBe(650 - 110)
  })

  it('걷기로 바싹 다가서 이름판이 칸 밖으로 나가도 데이터 창은 선 옆을 지켜 그 아래 판정 글을 덮지 않는다', async () => {
    for (const [name, panelPx, stagePx] of [['offsetWidth', 260, 0], ['offsetHeight', 300, 0], ['clientWidth', 0, 1230], ['clientHeight', 0, 640]] as const) {
      vi.spyOn(HTMLElement.prototype, name, 'get').mockImplementation(function (this: HTMLElement) {
        return this.classList.contains('capa-space3d-panel') ? panelPx : this.classList.contains('capa-space3d-stage') ? stagePx : 0
      })
    }
    const data = demoFloorPaintData()
    const scene = buildScene({ data, floors: DEMO_FLOORS })
    const unit = unitOf(scene, DEMO_IDS.liveWatch)
    const { view, box, send } = mount({ data })
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const at = () => Number(/translate\((-?\d+)px/.exec(view.getByTestId('capa-space3d-panel').style.transform)?.[1])
    const front = (far: number): Pose => ({ x: unit.rect.x + unit.rect.w / 2, y: unit.rect.y + unit.rect.h + far, yaw: -Math.PI / 2, pitch: 0 })
    hold.point = { x: 615, y: 40, visible: true }
    send({ act: 'pose', ...front(3) })
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(DEMO_IDS.liveWatch)
    expect(at()).toBeGreaterThan(615)
    // 고개를 조금 숙이면 이름판은 칸 위로 나가고 판정 글만 보인다.
    const low: Pose = { ...front(0.8), pitch: -0.3 }
    expect(plateOnScreen(unit, low, { w: 1230, h: 640 })).toBeNull()
    expect(wordsOnScreen(unit, low, { w: 1230, h: 640 })).not.toBeNull()
    send({ act: 'pose', ...low })
    expect(at()).toBe(1230 - 260 - PANEL_EDGE_PX)
  })
})

describe('3D 보기 도우미', () => {
  it('화면 읽기 글 — 이름 · 낱말들 · 거리를 가운뎃점으로 잇고, 거리가 없으면 끝이 빠진다', () => {
    expect(SPACE3D_TEXT.saidDay('2026-12-15')).toBe('기준일 2026-12-15')
    expect(SPACE3D_TEXT.saidTour(2, 5, 'DEMO-EQ-02', ['그룹 A', '가용'])).toBe('순회 2 / 5 · DEMO-EQ-02 · 그룹 A · 가용')
    expect(SPACE3D_TEXT.said('DEMO-EQ-01', ['그룹 A', '가용'], '3 m')).toBe('DEMO-EQ-01 · 그룹 A · 가용 · 3 m')
    expect(SPACE3D_TEXT.said('DEMO-EQ-01', ['그룹 A', '가용'], null)).toBe('DEMO-EQ-01 · 그룹 A · 가용')
  })

  it('데이터 창 자리 — 설비 위 가운데, 칸 밖이면 가장자리 안으로 당긴다', () => {
    expect(panelPlace({ x: 300, y: 200, visible: true }, { w: 200, h: 100 }, { w: 800, h: 600 })).toEqual({ x: 200, y: 88, edge: false })
    const left = panelPlace({ x: -50, y: 20, visible: false }, { w: 200, h: 100 }, { w: 800, h: 600 })
    expect(left).toEqual({ x: PANEL_EDGE_PX, y: PANEL_EDGE_PX, edge: true })
    const right = panelPlace({ x: 900, y: 900, visible: true }, { w: 200, h: 100 }, { w: 800, h: 600 })
    expect(right).toEqual({ x: 800 - 200 - PANEL_EDGE_PX, y: 600 - 100 - PANEL_EDGE_PX, edge: true })
  })

  it('데이터 창 자리 — 머리 조각 띠 아래 · 작은 지도 밖에 선다(들어갈 자리가 없으면 그 비킴만 건너뜀)', () => {
    const panel = { w: 200, h: 100 }
    const box = { w: 800, h: 600 }
    // 위 띠 — 설비가 칸 위쪽이면 띠 아래 끝에 붙는다.
    expect(panelPlace({ x: 300, y: 60, visible: true }, panel, box, { top: 70 })).toEqual({ x: 200, y: 70, edge: true })
    expect(panelPlace({ x: 300, y: 300, visible: true }, panel, box, { top: 70 })).toEqual({ x: 200, y: 188, edge: false })
    // 칸이 낮아 띠 아래에 카드가 들지 않으면 띠를 건너뛴다(가장자리 안).
    expect(panelPlace({ x: 300, y: 60, visible: true }, panel, { w: 800, h: 150 }, { top: 70 }).y).toBe(PANEL_EDGE_PX)
    // 오른쪽 아래 상자 — 겹치면 덜 옮기는 쪽(위)으로.
    const corner = { w: 220, h: 160 }
    const up = panelPlace({ x: 700, y: 600, visible: true }, panel, box, { top: 70, corner })
    expect(up).toEqual({ x: 800 - 200 - PANEL_EDGE_PX, y: 600 - 160 - 100, edge: true })
    // 왼쪽으로 덜 옮기면 왼쪽으로.
    const aside = panelPlace({ x: 640, y: 600, visible: true }, { w: 100, h: 300 }, box, { top: 70, corner })
    expect(aside).toEqual({ x: 800 - 220 - 100, y: 600 - 300 - PANEL_LIFT_PX, edge: true })
    // 겹치지 않으면 그대로.
    expect(panelPlace({ x: 300, y: 300, visible: true }, panel, box, { top: 70, corner })).toEqual({ x: 200, y: 188, edge: false })
    // 위 · 왼쪽 어디에도 들지 않으면 상자를 건너뛴다(값은 늘 칸 안 · 수).
    // 설비를 덮지 않으려면 윗면이 와야 하는 높이 — 카드가 위 띠 바로 아래에 섰을 때의 아래 끝 + 틈. 이름판이 발치 · 칸 아래 끝 밑으로 들지 않는 데서 멈춘다.
    expect(panelClear(100, box)).toBe(PANEL_EDGE_PX + 100 + PANEL_LIFT_PX + 1)
    expect(panelClear(260, box, { top: 70 })).toBe(70 + 260 + PANEL_LIFT_PX + 1)
    expect(panelPlace({ x: 300, y: panelClear(100, box, { top: 70 }), visible: true }, panel, box, { top: 70 })).toMatchObject({ y: 71, edge: false })
    expect(panelClear(560, box, { top: 70 })).toBe(box.h - PANEL_EDGE_PX - PANEL_PLATE_PX)
    expect(panelClear(560, box, { top: 70, foot: { w: 420, h: 50 } })).toBe(box.h - 50 - PANEL_PLATE_PX)
    expect(panelClear(560, box, { top: 70, foot: { w: 300, h: 50 } })).toBe(box.h - PANEL_EDGE_PX - PANEL_PLATE_PX)
    const tight = panelPlace({ x: 150, y: 200, visible: true }, panel, { w: 260, h: 220 }, { top: 70, corner: { w: 200, h: 200 } })
    expect(tight.x).toBeGreaterThanOrEqual(PANEL_EDGE_PX)
    expect(tight.y).toBeGreaterThanOrEqual(PANEL_EDGE_PX)
    expect(Number.isFinite(tight.x) && Number.isFinite(tight.y)).toBe(true)
    // 왼쪽 아래 발치 상자 — 겹치면 위로 올리거나 오른쪽으로 민다(덜 옮기는 쪽), 안 겹치면 그대로.
    const foot = { w: 320, h: 100 }
    expect(panelPlace({ x: 120, y: 600, visible: true }, panel, box, { top: 70, foot })).toEqual({ x: 20, y: 400, edge: true })
    expect(panelPlace({ x: 400, y: 600, visible: true }, panel, box, { top: 70, foot })).toEqual({ x: 320, y: 488, edge: true })
    expect(panelPlace({ x: 500, y: 600, visible: true }, panel, box, { top: 70, foot })).toEqual({ x: 400, y: 488, edge: false })
    // 두 상자가 함께 서면 하나를 비키다 다른 하나 밑으로 들지 않는다 — 둘 다 안 겹치는 자리 가운데 덜 옮기는 쪽.
    expect(panelPlace({ x: 420, y: 600, visible: true }, panel, box, { top: 70, corner, foot: { w: 426, h: 122 } })).toEqual({ x: 320, y: 378, edge: true })
    expect(panelPlace({ x: 500, y: 600, visible: true }, panel, box, { top: 70, corner, foot: { w: 426, h: 100 } })).toEqual({ x: 380, y: 400, edge: true })
  })

  it('데이터 창 자리 — 이름판과 겹치면 같은 높이로 오른쪽(왼쪽이 훨씬 가까우면 왼쪽) 옆에 서고, 한번 선 옆은 설 수 있는 동안 지킨다', () => {
    const panel = { w: 200, h: 100 }
    const box = { w: 800, h: 600 }
    const keep = { x: 320, y: 150, w: 160, h: 40 }
    const at = (x: number, more: PanelReserve = {}, y = 170) => panelPlace({ x, y, visible: true }, panel, box, { top: 70, keep, ...more })
    const [right, left] = [480 + PANEL_EDGE_PX, 320 - PANEL_EDGE_PX - 200]
    // 정면 — 창이 가운데에서 이름판 위쪽을 덮는다. 두 쪽이 엇비슷하면 오른쪽이다.
    expect(panelPlace({ x: 400, y: 170, visible: true }, panel, box, { top: 70 })).toEqual({ x: 300, y: 70, edge: true })
    expect(at(400)).toEqual({ x: right, y: 70, edge: true, side: 'right' })
    expect(at(390)).toEqual({ x: right, y: 70, edge: true, side: 'right' })
    expect(at(370)).toEqual({ x: left, y: 70, edge: true, side: 'left' })
    // 선 옆은 덜 옮기는 쪽이 바뀌어도 그대로고, 그 옆에 설 수 없게 되면 다른 쪽이다.
    expect(at(370, { side: 'right' })).toMatchObject({ x: right, side: 'right' })
    expect(at(430, { side: 'left' })).toMatchObject({ x: left, side: 'left' })
    expect(at(640, { side: 'right', keep: { ...keep, x: 560 } })).toMatchObject({ x: 560 - PANEL_EDGE_PX - 200, side: 'left' })
    expect(at(400, { corner: { w: 250, h: 460 } })).toMatchObject({ x: left, side: 'left' })
    // 겹치지 않으면(위 · 옆) 제자리고, 비켜 선 뒤에는 틈만큼 더 벗어나야 돌아간다.
    expect(at(400, { keep: { ...keep, y: 250 } }, 250)).toEqual({ x: 300, y: 138, edge: false })
    expect(at(590)).toEqual({ x: 490, y: 70, edge: true })
    expect(at(583)).toEqual({ x: 483, y: 70, edge: true })
    expect(at(583, { side: 'right' })).toMatchObject({ x: right, side: 'right' })
    expect(at(590, { side: 'right' })).toEqual({ x: 490, y: 70, edge: true })
    // 처음부터 두 쪽 다 설 폭이 없으면(좁은 칸) · 이름판이 비치지 않으면 그대로다.
    expect(panelPlace({ x: 178, y: 170, visible: true }, panel, { w: 356, h: 600 }, { top: 70, keep: { ...keep, x: 98 } })).toEqual({ x: 78, y: 70, edge: true })
    expect(at(400, { keep: null })).toEqual({ x: 300, y: 70, edge: true })
  })

  it('데이터 창 자리 — 비켜 선 뒤 바싹 다가서 두 옆이 모두 좁아지면 가운데로 튀지 않고 선 옆의 칸 끝에 붙는다', () => {
    const panel = { w: 200, h: 100 }
    const box = { w: 800, h: 600 }
    // 이름판이 칸을 거의 채웠다 — 오른쪽 · 왼쪽 어디에도 설 폭이 없다.
    const keep = { x: 150, y: 80, w: 500, h: 300 }
    const at = (more: PanelReserve = {}) => panelPlace({ x: 400, y: 170, visible: true }, panel, box, { top: 70, keep, ...more })
    expect(at()).toEqual({ x: 300, y: 70, edge: true })
    expect(at({ side: 'right' })).toEqual({ x: 800 - 200 - PANEL_EDGE_PX, y: 70, edge: true, side: 'right' })
    expect(at({ side: 'left' })).toEqual({ x: PANEL_EDGE_PX, y: 70, edge: true, side: 'left' })
    // 다른 옆에 설 폭이 있으면 그쪽이 먼저다.
    expect(at({ side: 'right', keep: { ...keep, x: 250 } })).toMatchObject({ x: 250 - PANEL_EDGE_PX - 200, side: 'left' })
    // 그 칸 끝이 작은 지도 · 발치 밑이면 붙지 않는다.
    expect(at({ side: 'right', corner: { w: 250, h: 460 } })).toEqual({ x: 300, y: 70, edge: true })
    expect(at({ side: 'left', foot: { w: 250, h: 460 } })).toEqual({ x: 300, y: 70, edge: true })
  })

  it('데이터 창 자리 — 비켜 선 뒤에는 글에서 벗어나거나 글이 칸을 나가도 선 자리에 머문다', () => {
    const panel = { w: 200, h: 100 }
    const box = { w: 800, h: 600 }
    const keep = { x: 320, y: 150, w: 160, h: 40 }
    const at = (x: number, more: PanelReserve = {}) => panelPlace({ x, y: 170, visible: true }, panel, box, { top: 70, keep, ...more })
    // 설비 윗면 자리가 왼쪽으로 지나가 글과 겹치지 않는다 — 선 자리를 모르면 그리로 돌아가고, 알면 머문다.
    expect(at(150, { side: 'right' })).toEqual({ x: 50, y: 70, edge: true })
    expect(at(150, { side: 'right', at: 500 })).toEqual({ x: 500, y: 70, edge: true, side: 'right' })
    expect(at(150, { side: 'right', at: 500, keep: null })).toEqual({ x: 500, y: 70, edge: true, side: 'right' })
    expect(at(700, { side: 'left', at: 60 })).toMatchObject({ x: 60, side: 'left' })
    // 글과 겹치면 전처럼 글을 따라 옆에 선다 — 선 자리 쪽으로 글이 온 때도 그렇다.
    expect(at(400, { side: 'right', at: 560 })).toMatchObject({ x: 480 + PANEL_EDGE_PX, side: 'right' })
    expect(at(150, { side: 'right', at: 470 })).toMatchObject({ x: 480 + PANEL_EDGE_PX, side: 'right' })
    // 칸이 좁아지면 칸 안으로 당기고, 작은 지도 밑이거나 비켜 선 적이 없거나 수가 아니면 머물지 않는다.
    expect(at(150, { side: 'right', at: 900 })).toMatchObject({ x: 800 - 200 - PANEL_EDGE_PX, side: 'right' })
    expect(at(150, { side: 'right', at: 500, corner: { w: 250, h: 460 } })).toEqual({ x: 50, y: 70, edge: true })
    expect(at(150, { at: 500 })).toEqual({ x: 50, y: 70, edge: true })
    expect(at(150, { side: 'right', at: Number.NaN })).toEqual({ x: 50, y: 70, edge: true })
  })

  it('데이터 창 자리 — 칸 폭 640 ~ 1300 어디서나 작은 지도 · 발치 두 상자와 겹치지 않는다', () => {
    const corner = { w: 218, h: 151 }
    const bad: string[] = []
    for (const foot of [{ w: 426, h: 124 }, { w: 356, h: 66 }]) {
      for (const panel of [{ w: 190, h: 120 }, { w: 300, h: 317 }]) {
        for (let w = 640; w <= 1300; w += 10) {
          const box = { w, h: 578 }
          for (let px = 0; px <= w; px += 30) {
            for (let py = 100; py <= 578; py += 30) {
              // 이름판을 비켜 서거나 칸 끝에 붙거나(칸을 거의 채운 이름판) 선 자리에 머물러도 그렇다.
              const keep = { x: px - w * 0.35, y: py - 40, w: w * 0.7, h: 300 }
              for (const aside of [{}, { keep }, { keep, side: 'right' }, { keep, side: 'left' }, { side: 'right', at: w * 0.8 }, { side: 'left', at: 60 }] as const) {
                const at = panelPlace({ x: px, y: py, visible: true }, panel, box, { top: 62, corner, foot, ...aside })
                const low = at.y + panel.h
                if ((at.x + panel.w > w - corner.w && low > box.h - corner.h) || (at.x < foot.w && low > box.h - foot.h) || at.y < 62) bad.push(`${w} ${px},${py} ${JSON.stringify(aside)} → ${at.x},${at.y}`)
              }
            }
          }
        }
      }
    }
    expect(bad).toEqual([])
  })

  it('데이터 창 자리 — 값이 수가 아니면 가장자리 안에 선다', () => {
    const panel = { w: 200, h: 100 }
    const box = { w: 800, h: 600 }
    const corner = { w: 220, h: 160 }
    expect(panelPlace({ x: Number.NaN, y: Number.NaN, visible: false }, panel, box, { top: Number.NaN, corner })).toEqual({ x: PANEL_EDGE_PX, y: PANEL_EDGE_PX, edge: true })
  })

  it('큰 지도 배율 · 풍선 글 — 머리 조각 띠를 뺀 자리의 몫에 맞추고, 못 쟀으면 정한 크기에 맞춘다', () => {
    const fit = bigMapSize({ w: 60, h: 40 }, { w: 1000, h: 700, top: 60 })
    expect(fit.w).toBeLessThanOrEqual(Math.round(1000 * 0.92))
    expect(fit.h).toBeLessThanOrEqual(Math.round((700 - 60) * 0.92))
    expect(Math.max(fit.w / Math.round(1000 * 0.92), fit.h / Math.round(640 * 0.92))).toBeCloseTo(1, 1)
    expect(bigMapSize({ w: 60, h: 40 }, { w: 0, h: 0, top: 0 }).scale).toBeGreaterThan(0)
    // 발치 조작이 선 만큼 아래도 비운다.
    expect(bigMapSize({ w: 60, h: 40 }, { w: 1000, h: 700, top: 60, bottom: 60 }).h).toBeLessThan(fit.h)
    const unit = SCENE_1F.units[0]
    if (!unit) throw new Error('설비가 없다')
    const words = unitWords(unit)
    expect(mapHitText({ kind: 'unit', unit })).toBe(SPACE3D_TEXT.unitTag(unitName(unit), words))
    const pre = mapHitText({ kind: 'unit', unit: unitOf(SCENE_1F, DEMO_IDS.preUnit) })
    expect(pre.startsWith(`${DEMO_IDS.preUnit} · `) && pre.endsWith(` · ${SPACE3D_TEXT.ring.pre}`)).toBe(true)
    expect(mapHitText({ kind: 'unit', unit: unitOf(SCENE_1F, DEMO_IDS.exitUnit) }).endsWith(` · ${SPACE3D_TEXT.ring.exit}`)).toBe(true)
    for (const word of Object.values(SPACE3D_TEXT.ring)) expect(mapHitText({ kind: 'unit', unit })).not.toContain(word)
    // 꼬리 글은 설비에만, 이름 · 낱말 뒤 맨 끝에 붙는다.
    expect(mapHitText({ kind: 'unit', unit }, SPACE3D_TEXT.tourMark(2))).toBe(SPACE3D_TEXT.unitTag(unitName(unit), [...words, SPACE3D_TEXT.tourMark(2)]))
    expect(mapHitText({ kind: 'unit', unit: unitOf(SCENE_1F, DEMO_IDS.preUnit) }, SPACE3D_TEXT.tourMark(2))).toBe(`${pre} · ${SPACE3D_TEXT.tourMark(2)}`)
    expect(mapHitText({ kind: 'unit', unit }, '')).toBe(mapHitText({ kind: 'unit', unit }))
    expect(mapHitText({ kind: 'floor' }, SPACE3D_TEXT.tourMark(2))).toBe('')
    expect(mapHitText({ kind: 'floor' })).toBe('')
    expect(mapHitText(null)).toBe('')
    const open = SCENE_1F.portals.find((portal) => portal.locked === null)
    if (!open) throw new Error('열린 통로가 없다')
    expect(mapHitText({ kind: 'portal', portal: open })).toBe(SPACE3D_TEXT.portalSign(open.target))
  })

  it('큰 지도 이름 자리 — 이름이 드는 설비만, 설비 가운데에 글 폭만큼의 글자리를 낸다', () => {
    const [unit] = SCENE_1F.units
    if (!unit) throw new Error('설비가 없다')
    const scale = 10
    const held = { ...unit, rect: { x: 10, y: 20, w: 8, h: 3 } }
    const boxes = nameBoxes({ units: [held, { ...held, id: 'low', rect: { ...held.rect, h: 1.4 } }, { ...held, id: 'slim', rect: { ...held.rect, w: 6.5 } }] }, scale, () => 60)
    expect(boxes.map((box) => box.unit.id)).toEqual([unit.id])
    expect(boxes[0]).toMatchObject({ name: unitName(unit), x: 140, y: 215, left: 110, w: 60 })
    const [box] = boxes
    expect((box?.top ?? 0) + (box?.h ?? 0) / 2).toBeCloseTo(215)
  })

  it('통로 표는 글 폭만큼의 바탕으로 지도 안에 든다', () => {
    const scale = 5
    for (const tag of tagBoxes(SCENE_1F, scale, (text) => text.length * 6)) {
      expect([tag.text, tag.w]).toEqual([mapHitText({ kind: 'portal', portal: tag.portal }), tag.text.length * 6 + 8])
      expect(Math.min(tag.left, tag.top)).toBeGreaterThanOrEqual(1)
      expect(tag.left + tag.w).toBeLessThanOrEqual(SCENE_1F.size.w * scale - 1)
      expect(tag.top + tag.h).toBeLessThanOrEqual(SCENE_1F.size.h * scale - 1)
    }
    expect(tagBoxes(SCENE_1F, scale, () => 10)).toHaveLength(SCENE_1F.portals.length)
  })

  it('데이터 창 줄 — 머리 단계 칩과 같은 값의 「단계」 줄만 거르고 차례는 그대로 둔다', () => {
    const facts = [
      { name: '공정소분류', value: 'DEMO-공정A' },
      { name: '단계', value: '가용' },
      { name: '지연', value: '2026-12-01 ~' },
    ]
    expect(panelFacts({ stage: '가용', facts })).toEqual([facts[0], facts[2]])
    expect(panelFacts({ stage: '셋업 진행중', facts })).toEqual(facts)
    expect(panelFacts({ stage: '', facts })).toEqual(facts)
  })

  it('거리 글 · 자세 글 · 작은 지도 배율', () => {
    expect(distanceText(3.04)).toBe('3 m')
    expect(distanceText(2.46)).toBe('2.5 m')
    expect(distanceText(12.4)).toBe('12 m')
    expect(poseText({ x: 1, y: 2.345, yaw: -1.5708, pitch: 0 })).toBe('1.00,2.35,-1.57,0.00')
    const fit = minimapSize({ w: 60, h: 40 })
    expect(fit.w).toBeLessThanOrEqual(200)
    expect(fit.h).toBeLessThanOrEqual(140)
  })

  it('지도 누름 셈 · 그림 배율 — 잰 내용 칸에 대한 몫으로 m 를 셈하고, 그림은 반올림한 칸(버퍼)을 두 축 모두 꽉 채운다', () => {
    const size = { w: 160, h: 100 }
    // 내용 칸이 테두리만큼 줄어도(326×203) 오른쪽 아래 끝은 도면 끝이다.
    expect(mapToFloor(326, 203, size, { w: 326, h: 203 })).toEqual({ x: 160, y: 100 })
    expect(mapToFloor(163, 101.5, size, { w: 326, h: 203 })).toEqual({ x: 80, y: 50 })
    expect(mapToFloor(0, 0, size, { w: 0, h: 0 })).toEqual({ x: 0, y: 0 })
    // 반올림한 칸 — 배율 2.047 로 그리면 327.52 px 인 도면을 328×205 버퍼(2배 화면 656×410)에 맞춘다.
    const fit = bigMapSize(size, { w: 356, h: 600, top: 0 })
    expect([fit.w, fit.h]).toEqual([328, 205])
    for (const ratio of [1, 2]) {
      const buffer = { w: fit.w * ratio, h: fit.h * ratio }
      const stretch = bufferStretch(buffer, size, fit.scale)
      expect(size.w * fit.scale * stretch.x).toBeCloseTo(buffer.w, 9)
      expect(size.h * fit.scale * stretch.y).toBeCloseTo(buffer.h, 9)
      // 그린 도면 자리(버퍼 px)를 내용 칸 px 로 되돌려 셈하면 같은 m 다.
      const drawn = { x: 148.75 * fit.scale * stretch.x, y: 90 * fit.scale * stretch.y }
      const back = mapToFloor(drawn.x / ratio, drawn.y / ratio, size, fit)
      expect(back.x).toBeCloseTo(148.75, 9)
      expect(back.y).toBeCloseTo(90, 9)
    }
  })
})

describe('3D 테', () => {
  it('칸의 data-rings 는 그 층에 보이는 반입 전 · 반출/이설 예정 수다', async () => {
    const first = mount()
    await waitFor(() => expect(first.box().dataset['ready']).toBe('1'))
    expect(first.box().dataset['rings']).toBe('1,1')
    first.view.unmount()
    const second = mount({ data: demoFloor2FData() })
    await waitFor(() => expect(second.box().dataset['ready']).toBe('1'))
    expect(second.box().dataset['rings']).toBe('1,0')
  })

  it('둘러보기에서 누른 설비 — 반입 전 · 반출/이설 예정은 견본과 이름이 든 테 칩이 서고, 해당 없는 설비에는 없다', async () => {
    const { view, box, send } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const chips = () => [...view.getByTestId('capa-space3d-panel').querySelectorAll<HTMLElement>('.capa-space3d-chip[data-ring]')]
    for (const [id, kind] of [
      [DEMO_IDS.preUnit, 'pre'],
      [DEMO_IDS.exitUnit, 'exit'],
    ] as const) {
      send({ act: 'pick', id })
      await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(id))
      expect(view.getByTestId('capa-space3d-panel').dataset['ring']).toBe(kind)
      expect(chips().map((chip) => [chip.dataset['ring'], chip.textContent])).toEqual([[kind, SPACE3D_TEXT.ring[kind]]])
      expect(chips()[0]?.querySelector(`.capa-space3d-ring[data-ring="${kind}"]`)?.getAttribute('aria-hidden')).toBe('true')
      // 테 글은 줄 접기를 타는 상태 줄에 들지 않는다.
      const shown = Math.min(PANEL_ROWS, panelFacts(unitOf(SCENE_1F, id)).length)
      expect(view.getByTestId('capa-space3d-panel').querySelectorAll('.capa-space3d-fact')).toHaveLength(shown)
    }
    send({ act: 'pick', id: 'DEMO-EQ-01' })
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe('DEMO-EQ-01'))
    expect(view.getByTestId('capa-space3d-panel').dataset['ring']).toBeUndefined()
    expect(chips()).toEqual([])
  })

  it('태그 줄 — 색 점은 범례 글 곁에 서고 단계 칩에는 글만, 테 칩이 끝이다', async () => {
    const { view, box, send } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const unit = unitOf(SCENE_1F, DEMO_IDS.preUnit)
    send({ act: 'pick', id: unit.id })
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(unit.id))
    const tags = [...(view.getByTestId('capa-space3d-panel').querySelector('.capa-space3d-panel-tags')?.children ?? [])]
    expect(tags.map((tag) => tag.textContent)).toEqual([unit.legend, unit.stage, SPACE3D_TEXT.ring.pre])
    expect(tags.map((tag) => tag.querySelectorAll('.capa-space3d-dot').length)).toEqual([1, 0, 0])
    expect(tags[0]?.firstElementChild?.classList.contains('capa-space3d-dot')).toBe(true)
  })

  it('테 칩 — 둘 다 사실이면 반입 전 먼저 둘 다, 단계 이름이 이미 「반출/이설 예정」 이면 거듭 세우지 않는다', () => {
    const { pre, exit } = SPACE3D_TEXT.ring
    expect(panelMarks({ pre: true, exitPlan: true, stage: '입고 예정' })).toEqual([
      { kind: 'pre', text: pre },
      { kind: 'exit', text: exit },
    ])
    expect(panelMarks({ pre: false, exitPlan: true, stage: ` ${exit} ` })).toEqual([])
    expect(panelMarks({ pre: false, exitPlan: true, stage: '정지 예정' })).toEqual([{ kind: 'exit', text: exit }])
    expect(panelMarks({ pre: false, exitPlan: false, stage: '가용' })).toEqual([])
  })

  it('설비 낱말 — 범례 · 단계 · 테 이름 차례로 잇고 빈 것 · 거듭된 것은 뺀다', () => {
    const { pre, exit } = SPACE3D_TEXT.ring
    expect(unitWords({ legend: '그룹 A', stage: '입고 예정', pre: true, exitPlan: false })).toEqual(['그룹 A', '입고 예정', pre])
    expect(unitWords({ legend: null, stage: ' ', pre: false, exitPlan: false })).toEqual([])
    expect(unitWords({ legend: '입고 예정', stage: '입고 예정', pre: false, exitPlan: false })).toEqual(['입고 예정'])
    expect(unitWords({ legend: null, stage: exit, pre: false, exitPlan: true })).toEqual([exit])
  })

  it('지도 테 꼴 — 반입 전은 흐린 채움에 점선 하나, 반출/이설 예정은 짙은 바깥 획 다음 노랑 안 획, 작은 지도가 더 가늘다', () => {
    const pre = mapRingStyle('pre', true, 20)
    expect(pre.alpha).toBe(MAP_PRE_ALPHA)
    expect(pre.alpha).toBeLessThan(1)
    expect(pre.strokes.map((stroke) => [stroke.tone, stroke.dash.length])).toEqual([['pre', 2]])
    const exit = mapRingStyle('exit', true, 20)
    expect(exit.alpha).toBe(1)
    expect(exit.strokes.map((stroke) => stroke.tone)).toEqual(['outline', 'exit'])
    expect(exit.strokes[0]?.width ?? 0).toBeGreaterThan(exit.strokes[1]?.width ?? 0)
    for (const ring of ['pre', 'exit'] as const) {
      const small = mapRingStyle(ring, false, 20).strokes
      mapRingStyle(ring, true, 20).strokes.forEach((stroke, i) => expect(small[i]?.width ?? Number.POSITIVE_INFINITY).toBeLessThan(stroke.width))
      // 아주 작은 상자는 테가 덮을 바에는 그리지 않는다(흐림은 남음).
      const tiny = mapRingStyle(ring, false, MAP_RING_MIN_PX - 1)
      expect([tiny.alpha, tiny.strokes]).toEqual([ring === 'pre' ? MAP_PRE_ALPHA : 1, []])
    }
    expect(mapRingStyle(null, true, 20)).toEqual({ alpha: 1, strokes: [] })
  })

  it('반입 전 이름은 어느 채움 위에서도 읽힌다 — 바탕에 흐리게 섞은 채움과 테마 글자색의 대비가 두 테마 모두 4.5 이상', () => {
    for (const theme of ['light', 'dark'] as const) {
      const t = TOKENS.palettes[theme]
      const { shade, sheen } = scenePalette(theme)
      for (const fill of [shade, sheen, t.SPACE_UNIT_DEFAULT_FILL]) {
        const pair = [luminance(mixHex(t.SURFACE, fill, MAP_PRE_ALPHA)), luminance(t.TEXT)]
        expect((Math.max(...pair) + 0.05) / (Math.min(...pair) + 0.05)).toBeGreaterThanOrEqual(4.5)
      }
    }
  })

  it('큰 지도 풍선 자리 — 좁은 칸의 네 구석 · 가운데 어디서나 세 줄 상자가 칸 안 · 발치 위에 서고, 남은 폭이 넓은 쪽을 고른다', () => {
    const room = { w: 354, h: 520, bottom: 92 }
    for (const x of [8, 90, 177, 260, 346]) {
      for (const y of [100, 250, 360, 424]) {
        const at = tagPlace({ x, y }, room)
        const left = at.flip ? at.x - at.maxW : at.x
        const top = at.up ? at.y - TAG_ROOM_PX : at.y
        expect(left).toBeGreaterThanOrEqual(0)
        expect(left + at.maxW).toBeLessThanOrEqual(room.w)
        expect(top).toBeGreaterThanOrEqual(0)
        expect(top + TAG_ROOM_PX).toBeLessThanOrEqual(room.h - room.bottom)
        expect(at.flip).toBe(x > room.w - x)
        expect(at.maxW).toBeGreaterThanOrEqual(Math.min(TAG_MAX_PX, room.w / 2 - 24))
      }
    }
    // 넓은 칸에서는 가장 큰 폭, 못 잰 칸이면 오른쪽 아래.
    expect(tagPlace({ x: 900, y: 80 }, { w: 1200, h: 700 })).toMatchObject({ flip: true, up: false, maxW: TAG_MAX_PX })
    expect(tagPlace({ x: 900, y: 80 }, { w: 0, h: 0 })).toMatchObject({ flip: false, up: false, maxW: TAG_MAX_PX })
  })
})

describe('3D 기준일', () => {
  const TODAY = '2026-12-14'
  const RANGE = { today: TODAY, min: '2025-12-14', max: '2027-12-14', pinned: null }
  /** TODAY 에서 n일 옮긴 날. */
  const plus = (n: number) => {
    let day = TODAY
    for (let i = 0; i < Math.abs(n); i += 1) day = nextDay(day, n < 0 ? -1 : 1, RANGE)
    return day
  }

  beforeEach(() => {
    // happy-dom 의 창은 초점을 옮기지 않는다 — 브라우저처럼 닫힐 때 연 단추로 돌리고 닫힘 사건(올라오지 않음)을 낸다.
    const openers = new WeakMap<HTMLDialogElement, HTMLElement>()
    vi.spyOn(HTMLDialogElement.prototype, 'showModal').mockImplementation(function (this: HTMLDialogElement) {
      if (document.activeElement instanceof HTMLElement) openers.set(this, document.activeElement)
      this.setAttribute('open', '')
    })
    vi.spyOn(HTMLDialogElement.prototype, 'close').mockImplementation(function (this: HTMLDialogElement) {
      if (!this.hasAttribute('open')) return
      this.removeAttribute('open')
      openers.get(this)?.focus()
      this.dispatchEvent(new Event('close'))
    })
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  /** 기준일을 넘길 수 있는 칸 — 처음 그림까지 진짜 시계로 기다린 뒤 가짜 시계로 바꾼다. answer 는 같은 층의 새 답이다. */
  async function mountDay(more: Record<string, unknown> = {}, overrides: Partial<Space3DViewProps> = {}) {
    const sent: string[] = []
    const got = mount({ data: { ...demoFloor1FData(), ...more }, onAsOf: (day) => void sent.push(day), ...overrides })
    await waitFor(() => expect(got.box().dataset['ready']).toBe('1'))
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    const pass = (ms: number) => act(() => void vi.advanceTimersByTime(ms))
    const answer = (asOf: string, extra: Record<string, unknown> = {}) =>
      got.view.rerender(<Space3DView {...got.props} data={{ ...demoFloor1FData(), ...more, asOf, ...extra }} />)
    const button = (name: 'prev' | 'next' | 'today') => got.view.getByTestId(`capa-space3d-day-${name}`) as HTMLButtonElement
    const field = () => got.view.getByTestId('capa-space3d-day-field').querySelector('.capa-date-field') as HTMLButtonElement
    const key = (code: string, init: Record<string, unknown> = {}, target: Element = got.box()) =>
      fireEvent.keyDown(target, { code, key: code === 'BracketLeft' ? '[' : code === 'BracketRight' ? ']' : code, ...init })
    /** 마우스 누름 · 키 누름 — 앞의 것은 누름 사건이 먼저, 뒤의 것은 키가 먼저 온다. */
    const tap = (target: HTMLElement) => {
      fireEvent.pointerDown(target)
      act(() => target.focus())
      fireEvent.click(target)
    }
    const enter = (target: HTMLElement) => {
      act(() => target.focus())
      fireEvent.keyDown(target, { code: 'Enter', key: 'Enter' })
      fireEvent.click(target)
    }
    const asOf = () => got.box().dataset['asof']
    const waits = () => got.box().dataset['asofWait']
    const tip = () => got.view.queryAllByRole('tooltip').map((node) => node.textContent)
    const dayCell = (day: string) => got.box().querySelector(`[data-day="${day}"]`) as HTMLButtonElement
    const apply = () => got.box().querySelector('.capa-date-apply') as HTMLButtonElement
    return { ...got, sent, pass, answer, button, field, key, tap, enter, asOf, waits, tip, dayCell, apply }
  }

  it('onAsOf 가 없거나 범위 data 가 없으면 기준일 칸 · `[` `]` · 풍선의 기준일 줄이 모두 없다', async () => {
    const { view, box } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    expect(view.queryByTestId('capa-space3d-day')).toBeNull()
    expect(view.getByTestId('capa-space3d-foot').querySelector('.capa-space3d-foot-row')?.childElementCount).toBe(0)
    expect(box().dataset['asof']).toBe(TODAY)
    const before = box().dataset['pose']
    fireEvent.keyDown(box(), { code: 'BracketRight', key: ']' })
    expect(box().dataset['asof']).toBe(TODAY)
    expect(box().dataset['pose']).toBe(before)
    const help = () => box().querySelector('.capa-space3d-head [data-help]') as HTMLElement
    fireEvent.click(help())
    await waitFor(() => expect(view.getByRole('tooltip').textContent).toContain('지도'))
    expect(view.getByRole('tooltip').textContent).not.toContain(SPACE3D_TEXT.day)
    view.unmount()

    const sent: string[] = []
    const bare = mount({ data: { ...demoFloor1FData(), asOfMin: '' }, onAsOf: (day) => void sent.push(day) })
    await waitFor(() => expect(bare.box().dataset['ready']).toBe('1'))
    expect(bare.view.queryByTestId('capa-space3d-day')).toBeNull()
    fireEvent.keyDown(bare.box(), { code: 'BracketRight', key: ']' })
    expect(bare.box().dataset['asof']).toBe(TODAY)
    bare.view.unmount()
    expect(sent).toEqual([])

    // 넘길 수 있으면 풍선 끝에 글쇠 줄이 붙는다.
    const full = mount({ onAsOf: () => undefined })
    await waitFor(() => expect(full.box().dataset['ready']).toBe('1'))
    fireEvent.click(full.box().querySelector('.capa-space3d-head [data-help]') as HTMLElement)
    await waitFor(() => expect(full.view.getByRole('tooltip').textContent).toContain(`${SPACE3D_TEXT.day} — [ 하루 앞 · ] 하루 뒤`))
  })

  it('‹ › 는 날짜 글을 곧바로 바꾸고 마지막 누름 0.4초 뒤 한 번 보낸다 — 그 사이 장면은 다시 걸지 않는다', async () => {
    const { view, sent, pass, button, field, tap, asOf, waits } = await mountDay()
    const group = view.getByTestId('capa-space3d-day')
    expect(group.getAttribute('role')).toBe('group')
    expect(group.getAttribute('aria-label')).toBe(SPACE3D_TEXT.day)
    expect(view.getByTestId('capa-space3d-foot').contains(group)).toBe(true)
    // Tab 차례 — 전날 · 날짜 칸 · 다음 날 · 오늘.
    expect([...group.querySelectorAll('button')].filter((node) => !node.closest('dialog'))).toEqual([button('prev'), field(), button('next'), button('today')])
    expect(button('prev').textContent).toBe(`‹${SPACE3D_TEXT.dayPrev}`)
    expect(button('next').textContent).toBe(`›${SPACE3D_TEXT.dayNext}`)
    const scenes = hold.made[0]?.scenes.length
    tap(button('next'))
    expect(asOf()).toBe(plus(1))
    expect(field().textContent).toBe(shortDay(plus(1)))
    pass(100)
    tap(button('next'))
    pass(100)
    tap(button('next'))
    expect(asOf()).toBe(plus(3))
    expect(waits()).toBe('1')
    expect(group.getAttribute('aria-busy')).toBe('true')
    pass(DAY_COMMIT_MS - 1)
    expect(sent).toEqual([])
    pass(1)
    expect(sent).toEqual([plus(3)])
    pass(5000)
    expect(sent).toEqual([plus(3)])
    expect(hold.made[0]?.scenes.length).toBe(scenes)
  })

  it('같은 층 새 답은 칸을 다시 세우지 않고 자세 · 보는 법 · 큰 지도 · 누른 설비를 지킨다', async () => {
    const { view, box, send, sent, pass, answer, key, asOf, waits } = await mountDay()
    const node = box()
    expect(node.dataset['units']).toBe(String(SCENE_1F.units.length))
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    send({ act: 'pick', id: DEMO_IDS.exitUnit })
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const pose = node.dataset['pose']
    key('BracketLeft')
    for (let i = 1; i < 30; i += 1) key('BracketLeft', { repeat: true })
    expect(asOf()).toBe('2026-11-14')
    pass(DAY_COMMIT_MS)
    expect(sent).toEqual(['2026-11-14'])
    answer('2026-11-14')
    expect(box()).toBe(node)
    expect(hold.made).toHaveLength(1)
    expect(hold.made[0]?.scenes.at(-1)?.units.some((unit) => unit.id === 'DEMO-EQ-12')).toBe(true)
    expect(node.dataset['units']).toBe(String(SCENE_1F.units.length + 1))
    expect([node.dataset['pose'], node.dataset['mode'], node.dataset['map'], asOf(), waits()]).toEqual([pose, 'orbit', '1', '2026-11-14', undefined])
    // 큰 지도를 연 동안 데이터 창은 걷혀 있고, 닫으면 누른 설비 그대로 선다.
    expect(view.queryByTestId('capa-space3d-panel')).toBeNull()
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(DEMO_IDS.exitUnit)
    // 누른 설비가 없는 날에는 데이터 창만 숨고, 있는 날로 돌아오면 다시 뜬다.
    answer('2027-03-01')
    expect(view.queryByTestId('capa-space3d-panel')).toBeNull()
    answer(TODAY)
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(DEMO_IDS.exitUnit)
  })

  it('선 자리에 그날 설비가 들어서면 바라보는 쪽 그대로 가장 가까운 빈 자리로 비켜 선다', async () => {
    const { box, send, answer } = await mountDay()
    const stood: Pose = { x: 19, y: 30.5, yaw: 0.7, pitch: -0.2 }
    send({ act: 'pose', ...stood })
    expect(box().dataset['pose']).toBe(poseText(stood))
    answer('2026-11-14')
    const scene = hold.made[0]?.scenes.at(-1)
    if (!scene) throw new Error('장면이 없다')
    expect(isFree(stood.x, stood.y, scene)).toBe(false)
    const [x = 0, y = 0, yaw, pitch] = (box().dataset['pose'] ?? '').split(',').map(Number)
    expect(isFree(x, y, scene)).toBe(true)
    expect(Math.hypot(x - stood.x, y - stood.y)).toBeLessThanOrEqual(SNAP_RADIUS_M)
    expect([x.toFixed(2), y.toFixed(2)]).not.toEqual([scene.spawn.x.toFixed(2), scene.spawn.y.toFixed(2)])
    expect([yaw, pitch]).toEqual([stood.yaw, stood.pitch])
  })

  it('보낼 날이 이미 쥔 날과 같으면 보내지 않는다', async () => {
    const { sent, pass, button, tap, asOf, waits } = await mountDay()
    tap(button('next'))
    pass(200)
    tap(button('prev'))
    expect(asOf()).toBe(TODAY)
    pass(2000)
    expect(sent).toEqual([])
    expect([asOf(), waits()]).toEqual([TODAY, undefined])
  })

  it('한 틀 안에서 두 번 넘겨도 이틀이다', async () => {
    const { box, sent, pass, asOf } = await mountDay()
    const nudge = () => void box().dispatchEvent(new KeyboardEvent('keydown', { code: 'BracketRight', key: ']', bubbles: true }))
    act(() => {
      nudge()
      nudge()
    })
    expect(asOf()).toBe(plus(2))
    pass(DAY_COMMIT_MS)
    expect(sent).toEqual([plus(2)])
  })

  it('날짜 판 「적용」 은 기다리지 않고 보내고, 고른 날은 답을 기다리는 동안에도 보인다 — 마우스로 적용하면 초점이 칸, 키로 적용하면 날짜 칸', async () => {
    const { view, box, sent, answer, field, tap, enter, asOf, waits, dayCell, apply } = await mountDay()
    const dialog = () => box().querySelector('dialog') as HTMLDialogElement
    tap(field())
    expect(dialog().open).toBe(true)
    expect(dialog().querySelector('.capa-date-title-text')?.textContent).toBe(SPACE3D_TEXT.day)
    tap(dayCell('2026-12-24'))
    expect(sent).toEqual([])
    tap(apply())
    expect(dialog().open).toBe(false)
    expect(sent).toEqual(['2026-12-24'])
    expect([asOf(), waits(), field().textContent]).toEqual(['2026-12-24', '1', '26.12.24'])
    expect(document.activeElement).toBe(box())
    answer('2026-12-24')
    expect([asOf(), waits()]).toEqual(['2026-12-24', undefined])
    expect(view.getByTestId('capa-space3d-day').getAttribute('aria-busy')).toBeNull()

    // 키로 열고 고르면 날짜 칸에 남는다.
    enter(field())
    enter(dayCell('2026-12-10'))
    enter(apply())
    expect(sent).toEqual(['2026-12-24', '2026-12-10'])
    expect(document.activeElement).toBe(field())
    answer('2026-12-10')
    // 마우스로 고른 자리에서 Enter 로 적용한 것도 키로 누른 것이다(그 키 안에서 적용됨).
    tap(field())
    tap(dayCell('2026-12-11'))
    fireEvent.keyDown(dayCell('2026-12-11'), { key: 'Enter', code: 'Enter' })
    expect(sent.at(-1)).toBe('2026-12-11')
    expect(document.activeElement).toBe(field())
  })

  it('날짜 판을 고르지 않고 닫아도 마우스로 다뤘으면(✕ · 판 밖 · Esc) 초점이 칸에 있어 곧바로 걷고, 키로 열거나 닫았으면 날짜 칸에 둔다', async () => {
    const { box, sent, field, tap, enter, dayCell } = await mountDay()
    const dialog = () => box().querySelector('dialog') as HTMLDialogElement
    const cross = () => dialog().querySelector('.capa-date-close') as HTMLButtonElement
    const escape = (node: Element) => fireEvent.keyDown(node, { code: 'Escape', key: 'Escape' })
    tap(field())
    tap(cross())
    expect([dialog().open, document.activeElement]).toEqual([false, box()])
    tap(field())
    fireEvent.pointerDown(dialog())
    fireEvent.click(dialog())
    expect([dialog().open, document.activeElement]).toEqual([false, box()])
    tap(field())
    tap(dayCell('2026-12-20'))
    escape(dayCell('2026-12-20'))
    expect([dialog().open, document.activeElement]).toEqual([false, box()])
    const before = box().dataset['pose']
    fireEvent.keyDown(box(), { code: 'KeyW', key: 'w' })
    await vi.waitFor(() => expect(box().dataset['pose']).not.toBe(before))
    fireEvent.keyUp(box(), { code: 'KeyW', key: 'w' })

    enter(field())
    escape(dayCell('2026-12-20'))
    expect([dialog().open, document.activeElement]).toEqual([false, field()])
    enter(field())
    enter(cross())
    expect([dialog().open, document.activeElement]).toEqual([false, field()])
    // 마우스로 열었어도 판 안을 키로 다뤘으면 키로 닫은 것이다.
    tap(field())
    fireEvent.keyDown(dayCell('2026-12-20'), { code: 'ArrowRight', key: 'ArrowRight' })
    escape(dayCell('2026-12-20'))
    expect([dialog().open, document.activeElement]).toEqual([false, field()])
    expect(sent).toEqual([])
  })

  it('잠긴 ‹ · › · 「오늘」 도 마우스로 누르면 초점이 칸에 있고, 키 · 손가락으로 누르면 그 단추에 둔다 — 날짜 칸 누름은 막지 않는다', async () => {
    const { box, sent, pass, answer, button, field, enter } = await mountDay({ asOf: RANGE.min })
    const tries = (node: HTMLElement) => {
      expect(node.getAttribute('aria-disabled')).toBe('true')
      act(() => (document.activeElement as HTMLElement | null)?.blur())
      pressBy(node, 'mouse')
      expect(document.activeElement).toBe(box())
      pressBy(node, 'touch')
      expect(document.activeElement).toBe(node)
      enter(node)
      expect(document.activeElement).toBe(node)
    }
    tries(button('prev'))
    answer(RANGE.max)
    tries(button('next'))
    answer(TODAY)
    tries(button('today'))
    pass(DAY_COMMIT_MS)
    expect(sent).toEqual([])
    fireEvent.pointerDown(field(), { button: 0, pointerId: 3, pointerType: 'mouse' })
    expect(fireEvent.mouseDown(field())).toBe(true)
    expect((box().querySelector('dialog') as HTMLDialogElement).open).toBe(false)
  })

  it('이미 물어 놓고 답을 기다리는 날을 받으면 그 날을 쥐고 서서 거듭 보내지 않고, 답이 오면 그 날로 선다', async () => {
    const { view, props, sent, pass, button, tap, asOf, waits, field } = await mountDay({}, { asked: '2026-12-20' })
    expect([asOf(), waits(), field().textContent]).toEqual(['2026-12-20', '1', shortDay('2026-12-20')])
    pass(DAY_COMMIT_MS)
    expect(sent).toEqual([])
    tap(button('next'))
    expect(asOf()).toBe('2026-12-21')
    tap(button('prev'))
    pass(DAY_COMMIT_MS)
    expect(sent).toEqual([])
    view.rerender(<Space3DView {...props} data={{ ...demoFloor1FData(), asOf: '2026-12-20' }} asked={null} />)
    expect([asOf(), waits()]).toEqual(['2026-12-20', undefined])
    view.unmount()
    vi.useRealTimers()

    // 물은 날이 이미 답의 날이거나 기다리는 날이 없으면 답의 날이다.
    for (const asked of [TODAY, null]) {
      const plain = await mountDay({}, { asked })
      expect([plain.asOf(), plain.waits()]).toEqual([TODAY, undefined])
      plain.view.unmount()
      vi.useRealTimers()
    }
  })

  it('답을 기다리는 동안 › 를 누르면 고른 날에서 이어 간다', async () => {
    const { sent, pass, answer, button, field, tap, asOf, waits, dayCell, apply } = await mountDay()
    tap(field())
    tap(dayCell('2026-12-20'))
    tap(apply())
    tap(button('next'))
    expect(asOf()).toBe('2026-12-21')
    // 먼저 보낸 날의 답이 와도 모으는 중인 날을 지우지 않는다.
    answer('2026-12-20')
    expect([asOf(), waits()]).toEqual(['2026-12-21', '1'])
    pass(DAY_COMMIT_MS)
    expect(sent).toEqual(['2026-12-20', '2026-12-21'])
    // 보낸 날로 되돌리면 다시 보낸다(쥔 날은 마지막에 보낸 날).
    tap(button('prev'))
    pass(DAY_COMMIT_MS)
    expect(sent).toEqual(['2026-12-20', '2026-12-21', '2026-12-20'])
  })

  it('서버가 다른 날로 답하면(범위 끝 · 고정) 그 날을 보인다', async () => {
    const { sent, pass, answer, button, tap, asOf, waits } = await mountDay()
    tap(button('next'))
    pass(DAY_COMMIT_MS)
    expect(sent).toEqual([plus(1)])
    answer('2026-12-01')
    expect([asOf(), waits()]).toEqual(['2026-12-01', undefined])
    tap(button('next'))
    expect(asOf()).toBe('2026-12-02')
  })

  it('키 자리 — ‹ · 날짜 칸에 초점을 둔 채 `]` 도 받고, 날짜 판 안의 `]` 와 날짜 칸의 방향키는 받지 않는다', async () => {
    const { box, pass, sent, button, field, key, tap, asOf, dayCell } = await mountDay()
    key('BracketRight', {}, button('prev'))
    key('BracketRight', {}, field())
    expect(asOf()).toBe(plus(2))
    key('ArrowRight', {}, field())
    expect(asOf()).toBe(plus(2))
    tap(field())
    const before = box().dataset['pose']
    key('BracketRight', {}, dayCell('2026-12-18'))
    key('KeyM', {}, dayCell('2026-12-18'))
    expect([asOf(), box().dataset['map'], box().dataset['pose']]).toEqual([plus(2), undefined, before])
    // 판 안 Esc 는 판만 닫는다.
    key('KeyM')
    expect(box().dataset['map']).toBe('1')
    key('Escape', {}, dayCell('2026-12-18'))
    expect([(box().querySelector('dialog') as HTMLDialogElement).open, box().dataset['map']]).toEqual([false, '1'])
    fireEvent.keyDown(document.body, { code: 'BracketRight', key: ']' })
    expect(asOf()).toBe(plus(2))
    pass(DAY_COMMIT_MS)
    expect(sent).toEqual([plus(2)])
  })

  it('칸에서 `[` `]` 는 하루 — 달리는 중(Shift)에도 하루이고 걷지 않으며, 둘러보기 · 큰 지도를 연 동안도 받는다', async () => {
    const { view, box, key, asOf } = await mountDay()
    const before = box().dataset['pose']
    key('BracketRight')
    key('BracketRight', { key: 'ㅔ' })
    expect([asOf(), box().dataset['pose']]).toEqual([plus(2), before])
    for (const mod of ['ctrlKey', 'metaKey', 'altKey']) key('BracketRight', { [mod]: true })
    expect(asOf()).toBe(plus(2))
    key('ShiftLeft', { shiftKey: true })
    key('KeyW', { shiftKey: true })
    key('BracketRight', { shiftKey: true, key: '}' })
    expect(asOf()).toBe(plus(3))
    fireEvent.keyUp(box(), { code: 'KeyW' })
    fireEvent.keyUp(box(), { code: 'ShiftLeft' })
    key('KeyM')
    expect(box().dataset['map']).toBe('1')
    key('BracketLeft')
    expect(asOf()).toBe(plus(2))
    key('KeyM')
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    key('BracketLeft')
    expect([asOf(), box().dataset['mode']]).toEqual([plus(1), 'orbit'])
  })

  it('범위 끝 · 오늘은 잠그고 까닭 풍선을 단다 — 초점을 잃지 않고, 「오늘」 은 기다리지 않고 보낸다', async () => {
    const { sent, pass, answer, button, field, tap, enter, asOf, box } = await mountDay({ asOf: nextDay(RANGE.min, 1, RANGE) })
    const prev = button('prev')
    expect(prev.getAttribute('aria-disabled')).toBeNull()
    enter(prev)
    expect(asOf()).toBe(RANGE.min)
    expect(button('prev')).toBe(prev)
    expect(prev.getAttribute('aria-disabled')).toBe('true')
    expect(document.activeElement).toBe(prev)
    enter(prev)
    expect([asOf(), document.activeElement === prev]).toEqual([RANGE.min, true])
    expect(prev.parentElement?.textContent).toContain(SPACE3D_TEXT.dayFirst)
    pass(DAY_COMMIT_MS)
    expect(sent).toEqual([RANGE.min])
    answer(RANGE.min)

    // 「오늘」 — 곧바로 보내고 잠기며, 키로 눌렀으면 초점이 날짜 칸으로 간다.
    enter(button('today'))
    expect(sent).toEqual([RANGE.min, TODAY])
    expect(asOf()).toBe(TODAY)
    expect(button('today').getAttribute('aria-disabled')).toBe('true')
    expect(document.activeElement).toBe(field())

    // 마지막 날 — › 가 잠긴다. 마우스로 누른 것은 초점이 칸으로 돌아간다.
    answer(nextDay(RANGE.max, -1, RANGE))
    tap(button('next'))
    expect(asOf()).toBe(RANGE.max)
    expect(document.activeElement).toBe(box())
    expect(button('next').getAttribute('aria-disabled')).toBe('true')
    expect(button('next').parentElement?.textContent).toContain(SPACE3D_TEXT.dayLast)
    pass(DAY_COMMIT_MS)
    tap(button('today'))
    expect(sent).toEqual([RANGE.min, TODAY, RANGE.max, TODAY])
    expect(document.activeElement).toBe(box())
  })

  it('오늘이면 「오늘」 이 잠기고, 올려 두면 앱 풍선 지연 뒤 까닭이 뜬다 — 누름은 아무 일도 하지 않는다', async () => {
    // 앞 갈래에서 닫힌 풍선의 이어 가기 창을 넘긴다(그 안이면 곧바로 뜬다).
    await new Promise((resolve) => setTimeout(resolve, TIP_CHAIN_MS + 50))
    const { sent, pass, button, tap, asOf, tip } = await mountDay()
    expect(button('today').getAttribute('aria-disabled')).toBe('true')
    const spot = button('today').parentElement as HTMLElement
    fireEvent.pointerEnter(spot)
    pass(900)
    expect(tip()).toEqual([])
    pass(200)
    expect(tip()).toEqual([SPACE3D_TEXT.isToday])
    fireEvent.pointerLeave(spot)
    tap(button('today'))
    pass(DAY_COMMIT_MS)
    expect([asOf(), sent]).toEqual([TODAY, []])
  })

  it('보내지 않은 날은 통로 옮김 · 내려감 앞에 먼저 한 번 보낸다', async () => {
    const order: string[] = []
    const first = await mountDay({}, { onAsOf: (day) => void order.push(`기준일 ${day}`), onTravel: (param) => void order.push(`옮김 ${param}`) })
    const open = SCENE_1F.portals.find((portal) => portal.locked === null)
    if (!open) throw new Error('열린 통로가 없다')
    first.send({ act: 'pose', ...facing(open.center, open.normal, 4) })
    first.key('BracketRight')
    first.send({ act: 'walk', forward: 1, ms: 3000 })
    expect(order).toEqual([`기준일 ${plus(1)}`])
    // 옮기는 동안은 쉰다.
    first.key('BracketRight')
    expect(first.asOf()).toBe(plus(1))
    first.pass(FADE_MS)
    expect(order).toEqual([`기준일 ${plus(1)}`, `옮김 ${open.targetParam}`])
    first.view.unmount()
    expect(order).toHaveLength(2)
    vi.useRealTimers()

    forgetSpace3DPoses()
    const second = await mountDay()
    second.key('BracketLeft')
    second.view.unmount()
    expect(second.sent).toEqual([plus(-1)])
    vi.useRealTimers()

    // 두 번 세우는 개발 판(StrictMode)에서도 모은 날이 없으면 보내지 않는다.
    const quiet: string[] = []
    const strict = render(
      <StrictMode>
        <Space3DView {...second.props} onAsOf={(day) => void quiet.push(day)} />
      </StrictMode>,
    )
    await waitFor(() => expect(strict.getByTestId('capa-space3d').dataset['ready']).toBe('1'))
    strict.unmount()
    expect(quiet).toEqual([])
  })

  it('화면이 숨으면(Activity) 모으던 날을 한 번 보내고, 돌아와도 고른 날을 보이며 답을 기다린다', async () => {
    const sent: string[] = []
    const tree = (mode: 'visible' | 'hidden', asOf: string | null = null) => (
      <Activity mode={mode}>
        <Space3DView {...props} data={asOf ? { ...demoFloor1FData(), asOf } : props.data} />
      </Activity>
    )
    const props: Space3DViewProps = {
      data: demoFloor1FData(),
      floors: DEMO_FLOORS,
      theme: 'light',
      arrivalFrom: null,
      onTravel: () => undefined,
      onNotice: () => undefined,
      onUnavailable: () => undefined,
      onAsOf: (day) => void sent.push(day),
    }
    const view = render(tree('visible'))
    const box = () => view.getByTestId('capa-space3d')
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    fireEvent.keyDown(box(), { code: 'BracketRight', key: ']' })
    view.rerender(tree('hidden'))
    expect(sent).toEqual([plus(1)])
    view.rerender(tree('visible'))
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    expect([box().dataset['asof'], box().dataset['asofWait']]).toEqual([plus(1), '1'])
    view.rerender(tree('visible', plus(1)))
    expect([box().dataset['asof'], box().dataset['asofWait']]).toEqual([plus(1), undefined])
    await new Promise((resolve) => setTimeout(resolve, DAY_COMMIT_MS + 100))
    expect(sent).toEqual([plus(1)])
  })

  it('필요 단축 고정이면 「오늘 고정」 값 칸 하나다 — ‹ › 오늘 · 날짜 판 · `[` `]` 가 없고 풍선은 서버 글이다', async () => {
    const why = '필요 단축은 오늘 기준(DEMO)'
    const { view, box, sent, pass, answer, key, asOf, waits, tip } = await mountDay({ asOfPinned: why })
    const value = view.getByTestId('capa-space3d-day-pinned')
    expect(value.textContent).toBe(`${TODAY} · 오늘 고정`)
    expect(value.closest('.capa-space3d-foot-row')).toBeTruthy()
    for (const name of ['', '-prev', '-next', '-field', '-today']) expect(view.queryByTestId(`capa-space3d-day${name}`)).toBeNull()
    expect(box().querySelector('.capa-space3d-head [data-help]')?.parentElement?.textContent).not.toContain(SPACE3D_TEXT.dayNextHelp)
    key('BracketRight')
    pass(DAY_COMMIT_MS)
    expect([asOf(), sent]).toEqual([TODAY, []])
    const spot = value.closest('.capa-space3d-day') as HTMLElement
    expect(spot.tabIndex).toBe(0)
    fireEvent.pointerEnter(spot)
    pass(1100)
    expect(tip()).toEqual([why])
    pressBy(spot, 'mouse')
    expect(document.activeElement).toBe(box())
    pressBy(spot, 'touch')
    expect(document.activeElement).toBe(spot)

    // 모으는 중에 고정 답이 와도 값 칸은 서버의 오늘이고, 고른 날은 화면이 쥔다.
    answer(TODAY, { asOfPinned: null })
    key('BracketRight')
    answer(TODAY, { asOfPinned: why })
    expect([view.getByTestId('capa-space3d-day-pinned').textContent, asOf(), waits()]).toEqual([`${TODAY} · 오늘 고정`, TODAY, undefined])
    pass(DAY_COMMIT_MS)
    expect(sent).toEqual([plus(1)])
    expect([asOf(), waits()]).toEqual([TODAY, undefined])
  })

  it(`칸 폭이 ${MINIMAP_NARROW_PX}px 보다 좁으면 「오늘」 단추만 걷고 ‹ · 날짜 · › 는 남는다`, async () => {
    let width = MINIMAP_NARROW_PX - 140
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? width : 0
    })
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? 600 : 0
    })
    const slim = await mountDay()
    expect(slim.view.queryByTestId('capa-space3d-day-today')).toBeNull()
    expect([slim.button('prev'), slim.field(), slim.button('next')].every(Boolean)).toBe(true)
    expect(slim.field().textContent).toBe(shortDay(TODAY))
    slim.view.unmount()
    vi.useRealTimers()
    width = 1000
    const wide = await mountDay()
    expect(wide.button('today').textContent).toBe(SPACE3D_TEXT.today)
  })

  it('큰 지도에 마우스를 멈춰 둔 채 날을 넘기면 그 자리를 그날 장면으로 다시 짚는다 — 반입 전 글이 걷히고, 사라진 설비는 쥐지 않고, 돌아오면 다시 짚는다', async () => {
    const { view, answer, key, pass, tip } = await mountDay()
    key('KeyM')
    const plan = view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    const at = (unit: UnitBox) => bigMapPoint(SCENE_1F, unit.rect.x + unit.rect.w / 2, unit.rect.y + unit.rect.h / 2)
    const pre = unitOf(SCENE_1F, DEMO_IDS.preUnit)
    fireEvent.pointerEnter(plan)
    fireEvent.pointerMove(plan, at(pre))
    pass(1100)
    expect(tip()).toEqual([expect.stringContaining(SPACE3D_TEXT.ring.pre)])
    answer('2027-01-15')
    expect(plan.dataset['hover']).toBe(pre.id)
    expect(tip()).toEqual([expect.stringContaining(pre.label)])
    expect(tip()[0]).not.toContain(SPACE3D_TEXT.ring.pre)

    const exit = unitOf(SCENE_1F, DEMO_IDS.exitUnit)
    fireEvent.pointerMove(plan, at(exit))
    expect(plan.dataset['hover']).toBe(exit.id)
    answer('2027-03-01')
    expect(plan.dataset['hover']).toBe('')
    expect(tip()).toEqual([])
    answer('2027-01-15')
    expect(plan.dataset['hover']).toBe(exit.id)
    expect(tip()).toEqual([expect.stringContaining(exit.label)])

    // 지도를 벗어난 뒤의 새 답은 아무것도 짚지 않는다.
    fireEvent.pointerLeave(plan)
    answer('2027-01-16')
    expect(plan.dataset['hover']).toBe('')
    expect(tip()).toEqual([])
  })

  it.each([
    ['KeyW', 'w'],
    ['ShiftLeft', 'Shift'],
  ])('%s 를 누르고 있는 채 › 를 마우스로 눌러도 초점이 칸으로 돌아온다 — 되풀이 키는 새 누름이 아니다', async (code, name) => {
    const { box, button, key, enter } = await mountDay()
    const next = button('next')
    act(() => box().focus())
    key(code, { key: name })
    fireEvent.pointerDown(next)
    act(() => next.focus())
    key(code, { key: name, repeat: true }, next)
    fireEvent.click(next)
    expect(document.activeElement).toBe(box())
    // 키로 누른 때는 그대로 단추에 남는다.
    enter(next)
    expect(document.activeElement).toBe(next)
  })
})

describe('3D 이음', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  const STOPS = ['DEMO-EQ-01', DEMO_IDS.exitUnit, 'DEMO-EQ-07'] as const

  /** 순회가 선 채 큰 지도를 연 칸 — 기준일 칸도 선다. answer 는 같은 층의 새 답이다. */
  async function mountJoined(asOf?: string) {
    const data = (day?: string) => ({ ...demoFloor1FData(), ...(day ? { asOf: day } : {}) })
    const made = mount({ data: data(asOf), onAsOf: () => undefined })
    const { view, box, send, props } = made
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    send({ act: 'tour', ids: STOPS })
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    expect(box().dataset['map']).toBe('1')
    const answer = (day: string) => view.rerender(<Space3DView {...props} data={data(day)} />)
    const plan = () => view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    return { ...made, answer, plan }
  }

  it('칸에 초점을 둔 채 `]` 로 날을 넘기면 답이 온 뒤 그 날을, N 으로 순회를 옮기면 차례와 설비를 한 번 읽는다 — 멈춘 뒤 거듭 읽지 않고, 같은 설비로 다시 가면 다시 읽는다', async () => {
    const { view, box, answer, plan } = await mountJoined()
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    act(() => box().focus())
    const region = view.getByTestId('capa-space3d-said')
    const line = (index: number, id: string) => SPACE3D_TEXT.saidTour(index, STOPS.length, unitName(unitOf(SCENE_1F, id)), unitWords(unitOf(SCENE_1F, id)))
    expect(region.textContent).toBe(line(1, STOPS[0]))
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    const wait = (ms: number) => act(() => void vi.advanceTimersByTime(ms))
    wait(2 * SAY_SETTLE_MS)
    expect(region.textContent).toBe(line(1, STOPS[0]))

    fireEvent.keyDown(box(), { code: 'BracketRight', key: ']' })
    wait(DAY_COMMIT_MS)
    expect(box().dataset['asof']).toBe('2026-12-15')
    expect(region.textContent).toBe(line(1, STOPS[0]))
    answer('2026-12-15')
    expect(region.textContent).toBe(SPACE3D_TEXT.saidDay('2026-12-15'))
    wait(2 * SAY_SETTLE_MS)
    expect(region.textContent).toBe(SPACE3D_TEXT.saidDay('2026-12-15'))
    fireEvent.keyDown(box(), { code: 'KeyN', key: 'n' })
    expect(region.textContent).toBe(line(2, STOPS[1]))
    expect(region.textContent).toBe('순회 2 / 3 · DEMO-EQ-06 · 그룹 B · 가용 · 반출/이설 예정')
    // 같은 날의 새 답(색 기준)은 읽지 않는다.
    answer('2026-12-15')
    wait(2 * SAY_SETTLE_MS)
    expect(region.textContent).toBe(line(2, STOPS[1]))

    // 큰 지도에서 지금 차례 설비를 다시 누르면 같은 글을 비웠다 다시 쓴다.
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    const { rect } = unitOf(SCENE_1F, STOPS[1])
    press(plan(), bigMapPoint(SCENE_1F, rect.x + rect.w / 2, rect.y + rect.h / 2))
    expect(region.textContent).toBe('')
    wait(0)
    expect(region.textContent).toBe(line(2, STOPS[1]))
    wait(2 * SAY_SETTLE_MS)
    expect(region.textContent).toBe(line(2, STOPS[1]))

    // 둘러보기에서 옮겨도 고른 설비 읽기가 순회 글을 덮지 않는다.
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    wait(2 * SAY_SETTLE_MS)
    fireEvent.keyDown(box(), { code: 'KeyN', key: 'n' })
    wait(2 * SAY_SETTLE_MS)
    expect(region.textContent).toBe(line(3, STOPS[2]))
    expect(view.getByTestId('capa-space3d-said')).toBe(region)
  })

  it('설 자리가 없어 차례만 옮긴 순회도 차례를 읽고, 그 설비를 바라본 것으로 치지 않는다', async () => {
    const { view, box, send } = await mountJoined()
    fireEvent.keyDown(box(), { code: 'KeyM', key: 'm' })
    const region = view.getByTestId('capa-space3d-said')
    hold.noStand = STOPS[1]
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    const wait = (ms: number) => act(() => void vi.advanceTimersByTime(ms))
    wait(2 * SAY_SETTLE_MS)
    fireEvent.keyDown(box(), { code: 'KeyN', key: 'n' })
    expect(region.textContent).toContain('순회 2 / 3 · DEMO-EQ-06')
    hold.noStand = null
    send({ act: 'pose', ...(frontOfUnit(unitOf(SCENE_1F, STOPS[1]), SCENE_1F.spawn, SCENE_1F) as Pose) })
    wait(SAY_SETTLE_MS)
    expect(region.textContent).toMatch(/^DEMO-EQ-06 · 그룹 B · 가용 · 반출\/이설 예정 · .+ m$/)
  })

  it('처음 선 날 · 화면이 숨었다 돌아온 같은 날은 읽지 않고, 찾기 칸에 친 글로 설비가 없게 되면 「결과 없음」 을 한 번 읽는다', async () => {
    const data = demoFloor1FData()
    const props: Space3DViewProps = { data, floors: DEMO_FLOORS, theme: 'light', arrivalFrom: null, onTravel: () => undefined, onNotice: () => undefined, onUnavailable: () => undefined, onAsOf: () => undefined }
    const page = (mode: 'visible' | 'hidden') => (
      <Activity mode={mode}>
        <Space3DView {...props} />
      </Activity>
    )
    const view = render(page('visible'))
    const box = () => view.getByTestId('capa-space3d')
    const said = () => view.getByTestId('capa-space3d-said').textContent
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    expect(said()).not.toContain('기준일')
    view.rerender(page('hidden'))
    view.rerender(page('visible'))
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    expect(said()).not.toContain('기준일')

    fireEvent.keyDown(box(), { code: 'KeyF', key: 'f' })
    const input = view.getByTestId('capa-space3d-find')
    fireEvent.change(input, { target: { value: 'EQ-0' } })
    expect(said()).not.toBe(SPACE3D_TEXT.findNone)
    fireEvent.change(input, { target: { value: 'EQ-0없음' } })
    expect(said()).toBe(SPACE3D_TEXT.findNone)
    // 없는 채로 더 쳐도 다시 비우고 쓰지 않는다.
    fireEvent.change(input, { target: { value: 'EQ-0없음ㅁ' } })
    expect(said()).toBe(SPACE3D_TEXT.findNone)
  })

  it('큰 지도를 연 때 Tab 차례는 「지도」 → 풍선 → 찾기 칸 → 「순회 시작」 → 순회 띠 → 기준일 → 「전체 보기」(둘러보기만)다', async () => {
    const { view, box, answer } = await mountJoined()
    answer('2027-03-01')
    const stops = () => {
      const all = [...box().querySelectorAll<HTMLElement>('button, input, [tabindex]')].filter(
        (node) => !node.closest('dialog') && node.tabIndex >= 0 && !node.matches(':disabled'),
      )
      return all.slice(all.indexOf(view.getByTestId('capa-space3d-map-toggle')))
    }
    const bar = view.getByTestId('capa-space3d-tour')
    const walking = [
      view.getByTestId('capa-space3d-map-toggle'),
      box().querySelector('.capa-space3d-head [data-help]'),
      view.getByTestId('capa-space3d-find'),
      view.getByTestId('capa-space3d-tour-start'),
      view.getByTestId('capa-space3d-tour-prev'),
      bar.querySelector('.capa-space3d-tour-name'),
      bar.querySelector('.capa-space3d-tour-missing'),
      view.getByTestId('capa-space3d-tour-next'),
      view.getByTestId('capa-space3d-tour-end'),
      view.getByTestId('capa-space3d-day-prev'),
      view.getByTestId('capa-space3d-day-field').querySelector('.capa-date-field'),
      view.getByTestId('capa-space3d-day-next'),
      view.getByTestId('capa-space3d-day-today'),
    ]
    expect(stops()).toEqual(walking)
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    expect(stops()).toEqual([...walking, view.getByTestId('capa-space3d-fit')])
  })

  it('큰 지도에 마우스를 멈춰 둔 채 날을 넘기고 순회를 끝내면 풍선의 테 이름 · 차례 번호가 함께 따른다', async () => {
    const { view, send, answer, plan } = await mountJoined()
    const exit = unitOf(SCENE_1F, DEMO_IDS.exitUnit)
    const tip = () => view.queryAllByRole('tooltip').map((node) => node.textContent)
    const full = (words: readonly string[]) => [SPACE3D_TEXT.unitTag(unitName(exit), words)]
    fireEvent.pointerEnter(plan())
    fireEvent.pointerMove(plan(), bigMapPoint(SCENE_1F, exit.rect.x + exit.rect.w / 2, exit.rect.y + exit.rect.h / 2))
    await waitFor(() => expect(tip()).toEqual(full([...unitWords(exit), SPACE3D_TEXT.tourMark(2)])), { timeout: 2500 })
    expect(unitWords(exit)).toContain(SPACE3D_TEXT.ring.exit)
    // 그날 도면에서 사라지면 풍선 · 번호가 없고, 되돌아오면 다시 짚는다.
    answer('2027-03-01')
    expect(tip()).toEqual([])
    expect(plan().dataset['tour']).toBe(`1:${STOPS[0]},3:${STOPS[2]}`)
    answer('2026-12-14')
    expect(tip()).toEqual(full([...unitWords(exit), SPACE3D_TEXT.tourMark(2)]))
    send({ act: 'tour', ids: [] })
    expect(tip()).toEqual(full(unitWords(exit)))
  })

  it('기준일을 넘겨 지금 차례 설비가 그날 도면에서 사라지면 차례 수는 그대로 「(없음)」 이고, N 은 있는 설비로 간다', async () => {
    const { view, box, answer } = await mountJoined()
    fireEvent.keyDown(box(), { code: 'KeyN', key: 'n' })
    expect([box().dataset['tour'], box().dataset['tourId']]).toEqual(['2/3', DEMO_IDS.exitUnit])
    answer('2027-03-01')
    const bar = () => view.getByTestId('capa-space3d-tour').textContent
    expect(box().dataset['tour']).toBe('2/3')
    expect(bar()).toContain(SPACE3D_TEXT.tourGone(unitName(unitOf(SCENE_1F, DEMO_IDS.exitUnit))))
    expect(bar()).toContain(SPACE3D_TEXT.tourMissing(1))
    fireEvent.keyDown(box(), { code: 'KeyN', key: 'n' })
    expect([box().dataset['tour'], box().dataset['tourId']]).toEqual(['3/3', STOPS[2]])
    answer('2026-12-14')
    expect(bar()).not.toContain(SPACE3D_TEXT.tourMissing(1))
  })
})

describe('도면과 잇기 — 고른 설비로 서고, 보던 설비를 돌려준다', () => {
  const [FIRST, OTHER] = [DEMO_IDS.delayedUnit, DEMO_IDS.offlineUnit]

  /** 화면처럼 칸에 「보던 설비」 를 물을 자리를 준다. */
  function join(overrides: Partial<Space3DViewProps> = {}) {
    const lookedRef: NonNullable<Space3DViewProps['lookedRef']> = { current: null }
    const made = mount({ lookedRef, ...overrides })
    const up = () => waitFor(() => expect(made.box().dataset['ready']).toBe('1'))
    return { ...made, lookedRef, up, looked: () => lookedRef.current?.() ?? null }
  }
  /** 칸을 한 번 세워 그 자세(와 보는 법)를 기억하게 한 뒤 내린다. */
  async function remember(detail: Record<string, unknown>[]) {
    const before = mount()
    await waitFor(() => expect(before.box().dataset['ready']).toBe('1'))
    for (const item of detail) before.send(item)
    before.view.unmount()
  }
  const front = (id: string, from: { x: number; y: number }) => {
    const pose = frontOfUnit(unitOf(SCENE_1F, id), from, SCENE_1F)
    if (!pose) throw new Error(`${id} 앞에 설 자리가 없다`)
    return pose
  }
  /** 설비가 시선에 없는 자리 — 처음 자리에서 한 바퀴 돌며 찾는다. */
  const blank = (): Pose => {
    for (let step = 0; step < 32; step += 1) {
      const pose = { ...SCENE_1F.spawn, yaw: (step * Math.PI) / 16, pitch: 0 }
      if (gazeTarget(pose, SCENE_1F) === null) return pose
    }
    throw new Error('설비가 보이지 않는 쪽이 없다')
  }

  it('고른 설비를 주면 그 앞에 서서 데이터 창이 뜨고, 한 번 읽는다 — 주지 않으면 처음 자리다', async () => {
    const plain = join()
    await plain.up()
    expect(plain.box().dataset['pose']).toBe(poseText(SCENE_1F.spawn))
    plain.view.unmount()
    forgetSpace3DPoses()

    const { view, box, up, looked, notices } = join({ seek: FIRST })
    await up()
    expect(box().dataset['pose']).toBe(poseText(front(FIRST, SCENE_1F.spawn)))
    expect(box().dataset['gaze']).toBe(FIRST)
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(FIRST)
    expect(looked()).toBe(FIRST)
    expect(notices).toEqual([])
    const said = () => view.getByTestId('capa-space3d-said').textContent
    await waitFor(() => expect(said()).toContain(unitName(unitOf(SCENE_1F, FIRST))), { timeout: SAY_SETTLE_MS + 1500 })
  })

  it('기억한 자리에서 이미 그 설비를 보고 있으면 그 자리 그대로 서고, 다른 것을 보던 자리면 그 앞으로 간다', async () => {
    // 겉면 5 m 앞 — 데려가는 자리(3 m)와 다른 곳에서 보고 있다.
    const { id, pose } = lookingAt(SCENE_1F, 5)
    expect(gazeTarget(pose, SCENE_1F)?.id).toBe(id)
    expect(poseText(front(id, pose))).not.toBe(poseText(pose))
    await remember([{ act: 'pose', ...pose }])
    const same = join({ seek: id })
    await same.up()
    expect(same.box().dataset['pose']).toBe(poseText(pose))
    expect(same.looked()).toBe(id)
    same.view.unmount()

    const other = id === OTHER ? FIRST : OTHER
    const moved = join({ seek: other })
    await moved.up()
    expect(moved.box().dataset['pose']).toBe(poseText(front(other, pose)))
    expect(moved.box().dataset['gaze']).toBe(other)
  })

  it('이 층 도면에 없는 설비를 주면 기억한 자리에 선다 — 알림도 돌려줄 설비도 없다', async () => {
    await remember([{ act: 'pose', ...blank() }])
    const { box, up, looked, notices } = join({ seek: DEMO_IDS.exitedUnit })
    expect(looked()).toBeNull()
    await up()
    expect(box().dataset['pose']).toBe(poseText(blank()))
    expect(looked()).toBeNull()
    expect(notices).toEqual([])
  })

  it('둘러보기면 그리는 쪽이 선 뒤 그 설비로 한 번 다가서고 데이터 창이 뜬다 — 서기 전에 물어도 그 설비다', async () => {
    await remember([{ act: 'mode', mode: 'orbit' }])
    const { view, box, up, looked } = join({ seek: FIRST })
    expect(box().dataset['ready']).toBeUndefined()
    expect(looked()).toBe(FIRST)
    await up()
    const { rect } = unitOf(SCENE_1F, FIRST)
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(FIRST))
    expect(hold.made.at(-1)?.glides).toEqual([[{ kind: 'look', x: rect.x + rect.w / 2, y: rect.y + rect.h / 2, close: true }, ORBIT_GLIDE_MS]])
    expect(looked()).toBe(FIRST)
    // Esc 로 창을 닫으면 보던 설비가 없다.
    fireEvent.keyDown(box(), { key: 'Escape', code: 'Escape' })
    expect(looked()).toBeNull()
  })

  it('둘러보기로 서는 사이 걷기로 바꾸면 그 설비 앞에 서 있다(둘러보기 그림은 옮기지 않는다)', async () => {
    await remember([{ act: 'mode', mode: 'orbit' }])
    const { view, box, up, looked } = join({ seek: FIRST })
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.walk))
    await up()
    await waitFor(() => expect(box().querySelector('.capa-space3d-fade')?.hasAttribute('data-on')).toBe(false))
    expect(hold.made.at(-1)?.glides).toEqual([])
    expect([box().dataset['mode'], box().dataset['gaze']]).toEqual(['walk', FIRST])
    expect(looked()).toBe(FIRST)
  })

  it('설 자리가 없으면 자리를 두고 한 번 알린다 — 움직이지 않고 끄면 데려온 설비, 움직이면 보던 것이다', async () => {
    await remember([{ act: 'pose', ...blank() }])
    hold.noStand = FIRST
    const { view, box, send, up, looked, notices, props } = join({ seek: FIRST })
    await up()
    const told = [['info', SPACE3D_CODES.stand, SPACE3D_TEXT.noStand(unitName(unitOf(SCENE_1F, FIRST)))]]
    expect(notices).toEqual(told)
    expect(box().dataset['pose']).toBe(poseText(blank()))
    expect(box().dataset['gaze']).toBe('')
    expect(looked()).toBe(FIRST)
    // 같은 층의 새 답에는 다시 알리지 않는다.
    view.rerender(<Space3DView {...props} data={{ ...demoFloor1FData(), epoch: 'demo-c1-1f|2' }} />)
    expect(notices).toEqual(told)
    expect(looked()).toBe(FIRST)
    send({ act: 'pose', ...blank() })
    expect(looked()).toBeNull()
  })

  it('통로로 닿은 층이면 고른 설비가 함께 와도 떠나온 층의 통로 앞에 선다', async () => {
    const target = SCENE_2F.units[0]
    if (!target) throw new Error('합성 층에 설비가 없다')
    const { box, up } = join({ data: demoFloor2FData(), arrivalFrom: 'C1 1F', seek: target.id })
    await up()
    expect(box().dataset['pose']).toBe(poseText(arrivalPose(SCENE_2F, 'C1 1F')))
  })

  it('순회에 든 설비면 띠의 차례가 그 설비로 맞고, 들지 않은 설비면 순회는 그대로 남는다', async () => {
    const stops = [DEMO_IDS.preUnit, FIRST, OTHER]
    await remember([{ act: 'tour', ids: stops }])
    const inside = join({ seek: FIRST })
    await inside.up()
    expect([inside.box().dataset['tour'], inside.box().dataset['tourId']]).toEqual(['2/3', FIRST])
    expect(inside.box().dataset['gaze']).toBe(FIRST)
    inside.view.unmount()

    const outside = join({ seek: DEMO_IDS.exitUnit })
    await outside.up()
    expect([outside.box().dataset['tour'], outside.box().dataset['tourId']]).toEqual(['2/3', FIRST])
    expect(outside.box().dataset['gaze']).toBe(DEMO_IDS.exitUnit)
  })

  it('걷다 다른 설비를 보면 그 설비, 설비가 보이지 않으면 없음을 돌려주고, 칸이 내려가면 물을 자리를 비운다', async () => {
    const { view, send, up, looked, lookedRef } = join({ seek: FIRST })
    await up()
    send({ act: 'pose', ...front(OTHER, SCENE_1F.spawn) })
    expect(looked()).toBe(OTHER)
    send({ act: 'pose', ...blank() })
    expect(looked()).toBeNull()
    view.unmount()
    expect(lookedRef.current).toBeNull()
  })

  it('한 번 데려간 뒤에는 같은 층의 새 답 · 테마 · 화면 탭 왕복에 다시 데려가지도 다시 읽지도 않는다', async () => {
    const lookedRef: NonNullable<Space3DViewProps['lookedRef']> = { current: null }
    const asked: Space3DViewProps = {
      data: demoFloor1FData(),
      floors: DEMO_FLOORS,
      theme: 'light',
      arrivalFrom: null,
      seek: FIRST,
      lookedRef,
      onTravel: () => undefined,
      onNotice: () => undefined,
      onUnavailable: () => undefined,
    }
    const page = (mode: 'visible' | 'hidden', over: Partial<Space3DViewProps> = {}) => (
      <Activity mode={mode}>
        <Space3DView {...asked} {...over} />
      </Activity>
    )
    const view = render(page('visible'))
    const box = () => view.getByTestId('capa-space3d')
    const said = vi.fn<() => void>()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    // 걸어가 다른 설비를 본다.
    const away = front(OTHER, SCENE_1F.spawn)
    act(() => void box().dispatchEvent(new CustomEvent(SPACE3D_COMMAND, { detail: { act: 'pose', ...away } })))
    await waitFor(() => expect(view.getByTestId('capa-space3d-said').textContent).toContain(unitName(unitOf(SCENE_1F, OTHER))), { timeout: SAY_SETTLE_MS + 1500 })
    const watch = new MutationObserver(said)
    watch.observe(view.getByTestId('capa-space3d-said'), { childList: true, characterData: true, subtree: true })
    const still = () => {
      expect(box().dataset['pose']).toBe(poseText(away))
      expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(OTHER)
      expect(lookedRef.current?.()).toBe(OTHER)
    }
    // 판정이 바뀐 새 답(면 색이 다르고 epoch 가 새것) — 5분 다시 묻기 · 「다시 만들기」 · 색 기준 바꿈이 모두 이 꼴이다.
    const items = (demoFloor1FData()['items'] as Record<string, unknown>[]).map((item) => (item['fill'] ? { ...item, fill: DEMO_FILLS.storage } : item))
    const next = { ...demoFloor1FData(), items, epoch: 'demo-c1-1f|2' }
    view.rerender(page('visible', { data: next }))
    still()
    view.rerender(page('visible', { data: next, theme: 'dark' }))
    still()
    expect(hold.made.at(-1)?.scenes.length).toBeGreaterThan(2)
    view.rerender(page('hidden', { data: next, theme: 'dark' }))
    expect(lookedRef.current).toBeNull()
    view.rerender(page('visible', { data: next, theme: 'dark' }))
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    still()
    await new Promise((resolve) => setTimeout(resolve, SAY_SETTLE_MS + 200))
    watch.disconnect()
    expect(said).not.toHaveBeenCalled()
  })

  it('그림이 서기 전에는 자리를 옮겼어도 데려온 설비이고, 데려온 설비가 없으면 없음이다 — 아직 본 것이 없다', async () => {
    const brought = join({ seek: FIRST })
    brought.send({ act: 'pose', ...front(OTHER, SCENE_1F.spawn) })
    expect(brought.box().dataset['ready']).toBeUndefined()
    expect(brought.looked()).toBe(FIRST)
    await brought.up()
    expect(brought.looked()).toBe(OTHER)
    brought.view.unmount()

    const plain = join()
    expect(plain.box().dataset['gaze']).toBe(OTHER)
    expect(plain.looked()).toBeNull()
    await plain.up()
    expect(plain.looked()).toBe(OTHER)
  })

  it('그리는 쪽을 열지 못하면 알리는 그때 데려가던 설비를 돌려준다', async () => {
    hold.fail = new Space3DUnavailable('WebGL 없음(흉내)')
    const held: (string | null)[] = []
    const lookedRef: NonNullable<Space3DViewProps['lookedRef']> = { current: null }
    join({ seek: FIRST, lookedRef, onUnavailable: () => held.push(lookedRef.current?.() ?? null) })
    await waitFor(() => expect(held).toEqual([FIRST]))
  })

  it('선 자리 그대로인데 데려온 설비가 새 답에서 빠지면 데이터 창에 뜬 설비를 돌려준다 — 뜬 것이 없으면 없음이다', async () => {
    const { view, box, up, looked, props } = join({ seek: FIRST })
    await up()
    const stood = box().dataset['pose']
    const items = demoFloor1FData()['items'] as Record<string, unknown>[]
    const gone = items.find((item) => item['id'] === FIRST)
    const left = items.filter((item) => item['id'] !== FIRST)
    const answer = (next: Record<string, unknown>[], epoch: string) => view.rerender(<Space3DView {...props} data={{ ...demoFloor1FData(), items: next, epoch }} />)
    // 그 자리에 다른 설비가 들어온 날.
    answer(
      left.map((item) => (item['id'] === OTHER ? { ...item, x: gone?.['x'], y: gone?.['y'], w: gone?.['w'], h: gone?.['h'] } : item)),
      'demo-c1-1f|2',
    )
    expect(box().dataset['pose']).toBe(stood)
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(OTHER)
    expect(looked()).toBe(OTHER)
    // 시선에 아무 설비도 없는 날.
    answer(
      left.filter((item) => item['id'] === OTHER),
      'demo-c1-1f|3',
    )
    expect(box().dataset['pose']).toBe(stood)
    expect(box().dataset['gaze']).toBe('')
    expect(looked()).toBeNull()
  })
})
