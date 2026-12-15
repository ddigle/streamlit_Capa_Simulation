// Purpose: 시험 — 3D 보기 화면(그리는 쪽은 가짜 Viewer): 첫 그림 갈고리 · 명령 · 시선 데이터 창 · 통로 옮김 · 잠긴 통로 알림 · 자리 고르기 · 둘러보기 · 작은 지도 · 큰 지도 · 좁은 칸 · 테(반입 전 · 반출/이설 예정) · 쓸 수 없음.
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { distanceText, panelFacts, panelMarks, panelPlace, PANEL_EDGE_PX, PANEL_LIFT_PX, PANEL_ROWS, unitWords } from './DataPanel.tsx'
import { FADE_MS } from './dims.ts'
import { DEMO_FLOORS, DEMO_IDS, demoFloor1FData, demoFloor2FData } from './fixtures.ts'
import { frontOfPortal, frontOfUnit, mapHit } from './mapPick.ts'
import { luminance, mixHex, scenePalette } from './materials.ts'
import {
  bigMapSize,
  bufferStretch,
  mapHitText,
  mapRingStyle,
  mapToFloor,
  MAP_PRE_ALPHA,
  MAP_RING_MIN_PX,
  minimapSize,
  tagPlace,
  TAG_MAX_PX,
  TAG_ROOM_PX,
} from './Minimap.tsx'
import { gazeTarget, isFree } from './motion.ts'
import { arrivalPose, buildScene } from './scene.ts'
import Space3DView, { forgetSpace3DPoses, MINIMAP_NARROW_PX, poseText, SPACE3D_COMMAND, type Space3DViewProps } from './Space3DView.tsx'
import { SPACE3D_CODES, SPACE3D_TEXT } from './texts.ts'
import { Space3DUnavailable, type FloorScene, type Pose, type ScreenPoint, type UnitBox, type ViewMode } from './types.ts'

type FakeViewer = {
  canvas: HTMLCanvasElement
  scenes: FloorScene[]
  modes: ViewMode[]
  poses: Pose[]
  highlights: (string | null)[]
  orbits: [number, number, number][]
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
    const fake: FakeViewer = { canvas, scenes: [], modes: [], poses: [], highlights: [], orbits: [], picks: [], renders: 0, disposed: false }
    hold.made.push(fake)
    return {
      setScene: (scene: FloorScene) => void fake.scenes.push(scene),
      setTheme: () => undefined,
      setMode: (mode: ViewMode) => void fake.modes.push(mode),
      setPose: (pose: Pose) => void fake.poses.push(pose),
      orbit: (dx: number, dy: number, zoom: number) => void fake.orbits.push([dx, dy, zoom]),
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

/** 설비 하나를 3 m 앞에서 바라보는 빈 자리(네 쪽 가운데 처음 빈 곳). */
function lookingAt(scene: FloorScene): { id: string; pose: Pose } {
  for (const unit of scene.units) {
    const { x, y, w, h } = unit.rect
    const tries: Pose[] = [
      { x: x + w / 2, y: y - 3, yaw: Math.PI / 2, pitch: 0 },
      { x: x + w / 2, y: y + h + 3, yaw: -Math.PI / 2, pitch: 0 },
      { x: x - 3, y: y + h / 2, yaw: 0, pitch: 0 },
      { x: x + w + 3, y: y + h / 2, yaw: Math.PI, pitch: 0 },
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

  it('작은 지도를 누르면 빈 자리로 옮기고, 설비 위는 옮기지 않는다', async () => {
    const { view, box } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const map = view.getByTestId('capa-space3d-minimap')
    const fit = minimapSize(SCENE_1F.size)
    const free = lookingAt(SCENE_1F).pose
    fireEvent.pointerDown(map, fitPoint(SCENE_1F, fit, free.x, free.y))
    await waitFor(() => expect(box().dataset['pose']?.startsWith(`${free.x.toFixed(2)},${free.y.toFixed(2)},`)).toBe(true))
    const busy = SCENE_1F.units[0]
    if (!busy) throw new Error('설비가 없다')
    const before = box().dataset['pose']
    fireEvent.pointerDown(map, fitPoint(SCENE_1F, fit, busy.rect.x + busy.rect.w / 2, busy.rect.y + busy.rect.h / 2))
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
    fireEvent.pointerDown(mini, aim(mini, corner.x, corner.y))
    await waitFor(() => expect(near(box().dataset['pose'], corner.x, corner.y)).toBeLessThan(0.01))

    const middle = farFree(SCENE_1F, SCENE_1F.size.w * 0.5, SCENE_1F.size.h * 0.5)
    send({ act: 'pose', x: middle.x, y: middle.y, yaw: 0.4, pitch: 0 })
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const plan = view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    fireEvent.pointerDown(plan, { button: 0, ...aim(plan, corner.x, corner.y) })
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

  it('큰 지도에서 설비를 누르면 그 앞에 서서(둘러보기였으면 걷기로) 시선 데이터 창이 뜨고, 지도를 닫고 칸에 초점을 돌린다', async () => {
    const { view, box } = mount()
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    fireEvent.click(view.getByLabelText(SPACE3D_TEXT.orbit))
    expect(box().dataset['mode']).toBe('orbit')
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const plan = view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    const unit = SCENE_1F.units.find((item) => item.id === DEMO_IDS.storageUnit) ?? SCENE_1F.units[0]
    if (!unit) throw new Error('설비가 없다')
    const from = poseText(SCENE_1F.spawn)
    expect(box().dataset['pose']).toBe(from)
    fireEvent.pointerDown(plan, { button: 0, ...bigMapPoint(SCENE_1F, unit.rect.x + unit.rect.w / 2, unit.rect.y + unit.rect.h / 2) })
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
    fireEvent.pointerDown(plan2, { button: 0, ...bigMapPoint(SCENE_1F, open.center.x + open.normal.x * 0.3, open.center.y + open.normal.y * 0.3) })
    const door = frontOfPortal(open, SCENE_1F)
    if (!door) throw new Error('통로 앞 자리가 없다')
    await waitFor(() => expect(box().dataset['pose']).toBe(poseText(door)))
    await new Promise((resolve) => setTimeout(resolve, FADE_MS + 100))
    expect(box().querySelector('.capa-space3d-fade')?.hasAttribute('data-on')).toBe(false)

    // 빈 바닥은 그 자리에 방향 그대로, 도면 밖 덮개 누름은 옮기지 않고 닫는다.
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const free = lookingAt(SCENE_1F).pose
    fireEvent.pointerDown(view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' }), { button: 0, ...bigMapPoint(SCENE_1F, free.x, free.y) })
    await waitFor(() => expect(box().dataset['pose']).toBe(poseText({ ...door, x: free.x, y: free.y })))
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const before = box().dataset['pose']
    fireEvent.pointerDown(view.getByTestId('capa-space3d-map'), { button: 0 })
    expect(view.queryByTestId('capa-space3d-map')).toBeNull()
    expect(box().dataset['pose']).toBe(before)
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

describe('3D 보기 도우미', () => {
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
    expect(mapHitText({ kind: 'unit', unit })).toBe(SPACE3D_TEXT.unitTag(unit.label || unit.id, unitWords(unit)))
    const pre = mapHitText({ kind: 'unit', unit: unitOf(SCENE_1F, DEMO_IDS.preUnit) })
    expect(pre.startsWith(`${DEMO_IDS.preUnit} · `) && pre.endsWith(` · ${SPACE3D_TEXT.ring.pre}`)).toBe(true)
    expect(mapHitText({ kind: 'unit', unit: unitOf(SCENE_1F, DEMO_IDS.exitUnit) }).endsWith(` · ${SPACE3D_TEXT.ring.exit}`)).toBe(true)
    for (const word of Object.values(SPACE3D_TEXT.ring)) expect(mapHitText({ kind: 'unit', unit })).not.toContain(word)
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
