// Purpose: 시험 — 3D 보기 화면(그리는 쪽은 가짜 Viewer): 첫 그림 갈고리 · 명령 · 시선 데이터 창 · 통로 옮김 · 잠긴 통로 알림 · 자리 고르기 · 둘러보기 · 작은 지도 · 쓸 수 없음.
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { Activity } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { distanceText, panelFacts, panelPlace, PANEL_EDGE_PX, PANEL_ROWS } from './DataPanel.tsx'
import { FADE_MS } from './dims.ts'
import { DEMO_FLOORS, demoFloor1FData, demoFloor2FData } from './fixtures.ts'
import { minimapSize, minimapToFloor } from './Minimap.tsx'
import { isFree } from './motion.ts'
import { arrivalPose, buildScene } from './scene.ts'
import Space3DView, { forgetSpace3DPoses, poseText, SPACE3D_COMMAND, type Space3DViewProps } from './Space3DView.tsx'
import { SPACE3D_CODES, SPACE3D_TEXT } from './texts.ts'
import { Space3DUnavailable, type FloorScene, type Pose, type ScreenPoint, type ViewMode } from './types.ts'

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

beforeEach(() => {
  hold.made = []
  hold.fail = null
  hold.pick = null
  hold.point = { x: 200, y: 150, visible: true }
  forgetSpace3DPoses()
})

afterEach(() => {
  cleanup()
})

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
    const { scale } = minimapSize(SCENE_1F.size)
    const free = lookingAt(SCENE_1F).pose
    fireEvent.pointerDown(map, { clientX: free.x * scale, clientY: free.y * scale })
    await waitFor(() => expect(box().dataset['pose']?.startsWith(`${free.x.toFixed(2)},${free.y.toFixed(2)},`)).toBe(true))
    const busy = SCENE_1F.units[0]
    if (!busy) throw new Error('설비가 없다')
    const before = box().dataset['pose']
    fireEvent.pointerDown(map, { clientX: (busy.rect.x + busy.rect.w / 2) * scale, clientY: (busy.rect.y + busy.rect.h / 2) * scale })
    expect(box().dataset['pose']).toBe(before)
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
    expect(minimapToFloor(fit.scale * 10, fit.scale * 5, fit.scale)).toEqual({ x: 10, y: 5 })
  })
})
