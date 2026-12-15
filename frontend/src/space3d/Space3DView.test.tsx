// Purpose: 시험 — 3D 보기 화면(그리는 쪽은 가짜 Viewer): 첫 그림 갈고리 · 명령 · 시선 데이터 창 · 통로 옮김 · 잠긴 통로 알림 · 자리 고르기 · 둘러보기 · 작은 지도 · 큰 지도 · 좁은 칸 · 쓸 수 없음 · 둘러보기 보는 점(밀기 · 옮겨 가기 · 전체 보기) · 화면 읽기 · 누름 확정 · 데이터 창 높이.
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { distanceText, panelFacts, panelPlace, PANEL_EDGE_PX, PANEL_LIFT_PX, PANEL_ROWS } from './DataPanel.tsx'
import { FADE_MS, ORBIT_GLIDE_MS } from './dims.ts'
import { DEMO_FLOORS, DEMO_IDS, demoFloor1FData, demoFloor2FData } from './fixtures.ts'
import { frontOfPortal, frontOfUnit, mapHit } from './mapPick.ts'
import { bigMapSize, bufferStretch, mapHitText, mapToFloor, minimapSize, PRESS_SLOP_PX } from './Minimap.tsx'
import { gazeTarget, isFree } from './motion.ts'
import { arrivalPose, buildScene } from './scene.ts'
import Space3DView, { forgetSpace3DPoses, MINIMAP_NARROW_PX, poseText, SAY_SETTLE_MS, SPACE3D_COMMAND, type Space3DViewProps } from './Space3DView.tsx'
import { tipDelayMs } from '../ui/Tip.tsx'
import { SPACE3D_CODES, SPACE3D_TEXT } from './texts.ts'
import { Space3DUnavailable, type FloorScene, type OrbitGoal, type OrbitPose, type Pose, type ScreenPoint, type ViewMode } from './types.ts'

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
    act(() => orbit.focus())
    fireEvent.click(orbit)
    expect(box().dataset['mode']).toBe('orbit')
    expect(document.activeElement).toBe(orbit)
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

  it('큰 지도에 마우스를 올리면 그 설비 · 통로를 짚고, 앱 풍선 지연 뒤 이름 · 갈 층 풍선이 선다', async () => {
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
    await waitFor(() => expect(view.getByRole('tooltip').textContent).toBe(unit.label || unit.id), { timeout: 2500 })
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
    const fit = bigMapSize(SCENE_1F.size, { w: MINIMAP_NARROW_PX - 90, h: 600, top: 0 })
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
    expect(view.getByRole('tooltip').textContent).toBe(unit.label || unit.id)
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
})

describe('3D 보기 도우미', () => {
  it('화면 읽기 글 — 이름 · 낱말들 · 거리를 가운뎃점으로 잇고, 거리가 없으면 끝이 빠진다', () => {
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

  it('데이터 창 자리 — 칸 폭 640 ~ 1300 어디서나 작은 지도 · 발치 두 상자와 겹치지 않는다', () => {
    const corner = { w: 218, h: 151 }
    const bad: string[] = []
    for (const foot of [{ w: 426, h: 124 }, { w: 356, h: 66 }]) {
      for (const panel of [{ w: 190, h: 120 }, { w: 300, h: 317 }]) {
        for (let w = 640; w <= 1300; w += 10) {
          const box = { w, h: 578 }
          for (let px = 0; px <= w; px += 30) {
            for (let py = 100; py <= 578; py += 30) {
              const at = panelPlace({ x: px, y: py, visible: true }, panel, box, { top: 62, corner, foot })
              const low = at.y + panel.h
              if ((at.x + panel.w > w - corner.w && low > box.h - corner.h) || (at.x < foot.w && low > box.h - foot.h) || at.y < 62) bad.push(`${w} ${px},${py} → ${at.x},${at.y}`)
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
    expect(mapHitText({ kind: 'unit', unit })).toBe(unit.label || unit.id)
    expect(mapHitText({ kind: 'floor' })).toBe('')
    expect(mapHitText(null)).toBe('')
    const open = SCENE_1F.portals.find((portal) => portal.locked === null)
    if (!open) throw new Error('열린 통로가 없다')
    expect(mapHitText({ kind: 'portal', portal: open })).toBe(SPACE3D_TEXT.portalSign(open.target))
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
