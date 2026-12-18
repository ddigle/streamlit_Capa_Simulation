// Purpose: 시험 — 3D 칸 개선 카드(그리는 쪽은 흉내): 「개선 카드」 단추 자리 · 켬 · 가정 잠김(soft 잠김 · 핀 숨김 · 탐침), 그리는 쪽에 얹는 핀(분류는 색만 — 글자 없음 · 읽기 이름에 분류 이름 · 도면 밖 뺌),
// 범위 칸이 서는 때, 둘러보기 핀 누름(설비 고르기보다 먼저 · 데이터 창 접음), 큰 지도 핀 누름(지도를 연 채), Esc 차례, 걷기 조준(가림 · 닫은 핀 · Esc 밖 · 「자세히」), 명령 사건 pin.
import { act, cleanup, fireEvent, render, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ImproveCategory, ImprovePin } from '../improve/types.ts'
import { DEMO_FLOORS, DEMO_IDS, demoFloor1FData } from './fixtures.ts'
import { bigMapSize, type MapPin } from './Minimap.tsx'
import { PIN_HEAD_PX } from './dims.ts'
import { firstBlock, isFree } from './motion.ts'
import type { ScreenPin } from './pins.ts'
import { buildScene } from './scene.ts'
import Space3DView, { forgetSpace3DPoses, SPACE3D_COMMAND, type Space3DImprove, type Space3DViewProps } from './Space3DView.tsx'
import { SPACE3D_TEXT } from './texts.ts'
import type { FloorScene, ViewerPin, ViewMode } from './types.ts'

const hold = vi.hoisted(() => ({
  screens: [] as ScreenPin[],
  pinsSet: [] as ViewerPin[][],
  modes: [] as ViewMode[],
  picks: 0,
  pick: null as string | null,
}))

vi.mock('./renderer.ts', () => ({
  createViewer: () => ({
    setScene: () => undefined,
    setTheme: () => undefined,
    setMode: (mode: ViewMode) => void hold.modes.push(mode),
    setPose: () => undefined,
    orbit: () => undefined,
    orbitPose: () => ({ x: 30, y: 20, az: 1.5708, el: 0.95, dist: 60 }),
    glideOrbit: () => undefined,
    lowerOrbit: () => undefined,
    pan: () => undefined,
    step: () => false,
    gliding: false,
    setHighlight: () => undefined,
    project: () => ({ x: 200, y: 150, visible: true }),
    pickAt: () => {
      hold.picks += 1
      return hold.pick
    },
    setPins: (pins: readonly ViewerPin[]) => void hold.pinsSet.push([...pins]),
    pinScreens: () => hold.screens,
    resize: () => undefined,
    render: () => undefined,
    info: { drawCalls: 1, triangles: 1, frameMs: 1 },
    dispose: () => undefined,
  }),
}))

const SCENE_1F: FloorScene = buildScene({ data: demoFloor1FData(), floors: DEMO_FLOORS })
/** 합성 층 C1 1F 캔버스 높이(칸) — 편집기 칸 y = 높이 − 장면 y. */
const FRAME_H = 40

const CATEGORIES: ImproveCategory[] = [
  { id: 1, name: '안전', letter: '안', order: 1, retired: false, color: 'blue' },
  { id: 2, name: '5S', letter: '5', order: 2, retired: false, color: 'green' },
]

function pin(no: number, scene: { x: number; y: number }, extra: Partial<ImprovePin> = {}): ImprovePin {
  return {
    no,
    x: scene.x,
    y: FRAME_H - scene.y,
    state: 'doing',
    cat: 1,
    title: `DEMO 카드 ${no}`,
    place: 'DEMO 베이 A',
    before: '2026-12-01',
    after: null,
    cover: { before: null, after: null },
    mine: false,
    ...extra,
  }
}

// 눈 자리(장면 15.5, 22 — 북쪽을 봄)와 그 앞 1.5 m 의 핀(가리는 것 없음), 남쪽 기둥(장면 15 ~ 16, 25 ~ 26) 너머의 핀(기둥에 가림).
const EYE = { x: 15.5, y: 22 }
const OPEN = pin(1, { x: 15.5, y: 20.5 })
const BEHIND = pin(2, { x: 15.5, y: 28 }, { cat: null, state: 'done', title: 'DEMO 카드 2' })
const OUTSIDE = pin(3, { x: 70, y: 10 })

function screen(no: number, sx: number, sy: number, hidden = false): ScreenPin {
  return { no, sx, sy, depth: 2, hidden }
}

type Seen = { toggles: boolean[]; details: number[] }

function mount(improve: Partial<Space3DImprove> | null, days = true) {
  const seen: Seen = { toggles: [], details: [] }
  const make = (next: Partial<Space3DImprove> | null): Space3DImprove | undefined =>
    next === null
      ? undefined
      : {
          on: true,
          locked: null,
          pins: [OPEN, BEHIND, OUTSIDE],
          categories: CATEGORIES,
          rangeField: <span data-testid="demo-range">기간</span>,
          onToggle: (on) => void seen.toggles.push(on),
          onDetail: (item) => void seen.details.push(item.no),
          ...next,
        }
  const props: Space3DViewProps = {
    data: demoFloor1FData(),
    floors: DEMO_FLOORS,
    theme: 'light',
    arrivalFrom: null,
    onTravel: () => undefined,
    onNotice: () => undefined,
    onUnavailable: () => undefined,
    // 날을 옮길 수 있는 칸(onAsOf)에만 기준일 칸이 선다.
    ...(days ? { onAsOf: () => undefined } : {}),
    improve: make(improve),
  }
  const view = render(<Space3DView {...props} />)
  const box = () => view.getByTestId('capa-space3d')
  const send = (detail: Record<string, unknown>) => act(() => void box().dispatchEvent(new CustomEvent(SPACE3D_COMMAND, { detail })))
  const again = (next: Partial<Space3DImprove> | null) => view.rerender(<Space3DView {...props} improve={make(next)} />)
  const win = () => view.queryByTestId('capa-space3d-pin')
  const esc = () => fireEvent.keyDown(box(), { key: 'Escape', code: 'Escape' })
  return { view, box, send, again, win, esc, seen }
}

/** 누르고 뗀다 — 같은 손 · 같은 자리. */
function press(node: Element, init: Record<string, unknown>): void {
  const hand = { pointerId: 9, button: 0, ...init }
  fireEvent.pointerDown(node, hand)
  fireEvent.pointerUp(node, hand)
}

/** 큰 지도 — 시험 창은 칸을 재지 못해 BIG_MAP_FALLBACK 자리에 맞춘다. */
function bigMapPoint(x: number, y: number): { clientX: number; clientY: number } {
  const fit = bigMapSize(SCENE_1F.size, { w: 0, h: 0, top: 0 })
  return { clientX: (x * fit.w) / SCENE_1F.size.w, clientY: (y * fit.h) / SCENE_1F.size.h }
}

beforeEach(() => {
  // 보는 법 · 자세는 칸이 다시 서도 남는다 — 시험마다 걷기 · 처음 자리로 선다.
  forgetSpace3DPoses()
  hold.screens = []
  hold.pinsSet = []
  hold.modes = []
  hold.picks = 0
  hold.pick = null
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('3D 개선 카드 — 단추 · 켬 · 가정 잠김', () => {
  it('improve 를 주지 않으면 단추가 없고, 주면 「지도」 와 ⓘ 사이에 켜고 끄는 단추로 선다', async () => {
    const plain = mount(null)
    await waitFor(() => expect(plain.box().dataset['ready']).toBe('1'))
    expect(plain.view.queryByTestId('capa-space3d-improve-toggle')).toBeNull()
    expect(plain.box().hasAttribute('data-pins')).toBe(false)
    cleanup()

    const { view, box, seen } = mount({ on: false })
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    const toggle = view.getByTestId('capa-space3d-improve-toggle')
    const mapToggle = view.getByTestId('capa-space3d-map-toggle')
    // 머리 조각 차례 — 「지도」 바로 뒤, 끝(ⓘ) 앞.
    const kids = [...(toggle.parentElement?.children ?? [])]
    expect(kids.indexOf(toggle)).toBe(kids.indexOf(mapToggle) + 1)
    expect(kids.indexOf(toggle)).toBe(kids.length - 2)
    expect([toggle.getAttribute('aria-pressed'), toggle.hasAttribute('aria-disabled'), toggle.textContent]).toEqual(['false', false, `push_pin${SPACE3D_TEXT.improve}`])
    // 꺼 두면 핀 · 범위 칸 · 탐침이 없다.
    expect(hold.pinsSet.at(-1)).toEqual([])
    expect(box().hasAttribute('data-pins')).toBe(false)
    expect(view.queryByTestId('demo-range')).toBeNull()
    fireEvent.click(toggle)
    expect(seen.toggles).toEqual([true])
  })

  it('켜면 도면 안 핀만 분류 색(글자 없음)과 함께 그리는 쪽에 얹고 읽기 이름에 분류 이름을 실으며, 기준일 칸 오른쪽에 범위 칸이 선다', async () => {
    const { view, box } = mount({})
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    expect(box().dataset['pins']).toBe('2')
    // 그리는 쪽이 받는 것은 MapPin(읽기 이름 label 을 더한 꼴)이다.
    const last = (hold.pinsSet.at(-1) ?? []) as MapPin[]
    expect(last.map(({ no, color, state }) => [no, color, state])).toEqual([
      [1, 'blue', 'doing'],
      [2, '', 'done'],
    ])
    // 화면 핀은 분류를 색만으로 — 분류 글자를 싣지 않는다(종이 몫만 글자).
    for (const item of last) expect(Object.hasOwn(item, 'letter')).toBe(false)
    expect(last.map((item) => item.label)).toEqual(['1 DEMO 카드 1 · 진행 중 · 안전', '2 DEMO 카드 2 · 완료'])
    expect(last[0]?.base).toEqual({ x: OPEN.x, y: FRAME_H - OPEN.y })
    expect(view.getByTestId('capa-space3d-improve-toggle').getAttribute('aria-pressed')).toBe('true')
    const range = view.getByTestId('demo-range')
    expect(range.closest('.capa-space3d-foot-row')).toBeTruthy()
    expect(view.getByTestId('capa-space3d-day').compareDocumentPosition(range) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('기준일 칸이 서지 않는 칸(날을 옮길 수 없음)은 범위 칸도 없다', async () => {
    const { view, box } = mount({}, false)
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    expect(view.queryByTestId('capa-space3d-day')).toBeNull()
    expect(view.queryByTestId('demo-range')).toBeNull()
    expect(box().dataset['pins']).toBe('2')
  })

  it('가정 배치면 핀을 내리고, 끈 단추는 까닭 풍선과 함께 잠기며(초점은 받음 · 누름 무시) 큰 지도에도 핀이 없다 — 켠 채 잠기면 끄기만 받는다', async () => {
    const why = '가정 배치에서는 개선 카드를 보이지 않습니다'
    const { view, box, again, seen } = mount({})
    await waitFor(() => expect(box().dataset['pins']).toBe('2'))
    again({ locked: why, pins: [] })
    await waitFor(() => expect(box().dataset['pinLock']).toBe('1'))
    expect(hold.pinsSet.at(-1)).toEqual([])
    expect(box().hasAttribute('data-pins')).toBe(false)
    expect(view.queryByTestId('demo-range')).toBeNull()
    const toggle = view.getByTestId('capa-space3d-improve-toggle')
    // 켠 채 잠김 — 눌린 채 박히지 않게 끄기는 받고, 까닭은 단추 풍선(title)에 남는다.
    expect([toggle.getAttribute('aria-pressed'), toggle.hasAttribute('aria-disabled'), toggle.getAttribute('title')]).toEqual(['true', false, why])
    fireEvent.click(toggle)
    expect(seen.toggles).toEqual([false])
    again({ on: false, locked: why, pins: [] })
    await waitFor(() => expect(view.getByTestId('capa-space3d-improve-toggle').getAttribute('aria-disabled')).toBe('true'))
    const off = view.getByTestId('capa-space3d-improve-toggle')
    expect([off.getAttribute('aria-pressed'), off.hasAttribute('disabled')]).toEqual(['false', false])
    expect(document.getElementById(off.getAttribute('aria-describedby') ?? '')?.textContent).toBe(why)
    fireEvent.click(off)
    expect(seen.toggles).toEqual([false])
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    expect(view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' }).hasAttribute('data-pins')).toBe(false)
  })
})

describe('3D 개선 카드 — 작은 창', () => {
  it('둘러보기 — 핀 누름이 설비 고르기보다 먼저이고 데이터 창을 접으며, Esc 가 작은 창을 닫는다', async () => {
    const { view, box, send, win, esc } = mount({})
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    send({ act: 'mode', mode: 'orbit' })
    const stage = box().querySelector('.capa-space3d-stage')
    if (!stage) throw new Error('칸이 없다')
    hold.screens = [screen(1, 50, 60)]
    hold.pick = DEMO_IDS.storageUnit
    press(stage, { clientX: 300, clientY: 200 })
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(DEMO_IDS.storageUnit))
    expect(hold.picks).toBe(1)

    press(stage, { clientX: 52, clientY: 61 })
    await waitFor(() => expect(win()?.dataset['pin']).toBe('1'))
    expect(win()?.dataset['via']).toBe('pick')
    expect(hold.picks).toBe(1)
    expect(view.queryByTestId('capa-space3d-panel')).toBeNull()
    const card = within(win() as HTMLElement)
    expect(card.getByText(OPEN.title)).toBeTruthy()
    expect(card.getByText('안전')).toBeTruthy()
    expect(card.getByText(OPEN.place)).toBeTruthy()

    esc()
    await waitFor(() => expect(win()).toBeNull())
    expect(view.queryByTestId('capa-space3d-panel')).toBeNull()
  })

  it('큰 지도 — 핀을 누르면 지도를 연 채 작은 창이 서고, Esc 는 큰 지도 → 작은 창 차례로 닫는다', async () => {
    const { view, box, win, esc } = mount({})
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const plan = view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    expect(plan.dataset['pins']).toBe('1,2')
    const base = hold.pinsSet.at(-1)?.find((item) => item.no === 2)?.base
    if (!base) throw new Error('핀이 없다')
    const pose = box().dataset['pose']
    press(plan, bigMapPoint(base.x, base.y))
    await waitFor(() => expect(win()?.dataset['pin']).toBe('2'))
    // 서지 않고(자세 그대로) 지도를 연 채 둔다.
    expect(view.getByTestId('capa-space3d-map')).toBeTruthy()
    expect(box().dataset['pose']).toBe(pose)
    esc()
    await waitFor(() => expect(view.queryByTestId('capa-space3d-map')).toBeNull())
    expect(win()?.dataset['pin']).toBe('2')
    esc()
    await waitFor(() => expect(win()).toBeNull())
  })

  it('누른 작은 창은 설비가 새로 잡히면(큰 지도 설비 누름 · 명령 pick) 닫히고 그 설비 데이터 창이 선다 — 핀 밖 누름은 지금대로', async () => {
    const { view, box, send, win } = mount({})
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const plan = view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    const base = hold.pinsSet.at(-1)?.find((item) => item.no === 2)?.base
    const unit = SCENE_1F.units.find((item) => item.id === DEMO_IDS.storageUnit)
    if (!base || !unit) throw new Error('핀 · 설비가 없다')
    press(plan, bigMapPoint(base.x, base.y))
    await waitFor(() => expect(win()?.dataset['pin']).toBe('2'))
    // 걷기 — 지도에서 설비를 누르면 그 앞에 서서 그 설비 데이터 창이 선다.
    press(view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' }), bigMapPoint(unit.rect.x + unit.rect.w / 2, unit.rect.y + unit.rect.h / 2))
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(unit.id))
    expect(win()).toBeNull()

    // 둘러보기 — 명령 pick 으로 설비를 고르면 누른 작은 창이 닫힌다.
    send({ act: 'mode', mode: 'orbit' })
    send({ act: 'pin', no: 1 })
    expect(win()?.dataset['pin']).toBe('1')
    send({ act: 'pick', id: unit.id })
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(unit.id))
    expect(win()).toBeNull()

    // 고른 그 설비를 다시 골라도 누른 작은 창이 닫히고 데이터 창이 선다.
    send({ act: 'pin', no: 1 })
    expect(win()?.dataset['pin']).toBe('1')
    send({ act: 'pick', id: unit.id })
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(unit.id))
    expect(win()).toBeNull()
  })

  it('명령 사건 pin — 얹은 핀이면 작은 창을 열고, 없는 번호면 닫는다', async () => {
    const { box, send, win } = mount({})
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    send({ act: 'pin', no: 2 })
    expect(win()?.dataset['pin']).toBe('2')
    send({ act: 'pin', no: 3 })
    expect(win()).toBeNull()
  })

  it('끄면(또는 범위에서 빠지면) 연 작은 창을 닫는다', async () => {
    const { box, send, win, again } = mount({})
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    send({ act: 'pin', no: 1 })
    expect(win()?.dataset['pin']).toBe('1')
    again({ pins: [BEHIND] })
    await waitFor(() => expect(win()).toBeNull())
    send({ act: 'pin', no: 2 })
    again({ on: false })
    await waitFor(() => expect(win()).toBeNull())
  })
})

describe('3D 개선 카드 — 걷기 조준', () => {
  beforeEach(() => {
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? 400 : 0
    })
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.classList.contains('capa-space3d-stage') ? 300 : 0
    })
  })

  it('조준 점 둘레의 가리지 않은 핀이면 작은 창 — Esc 밖, 닫으면 조준이 떠날 때까지 다시 열지 않고, 「자세히」 는 카드를 넘긴다', async () => {
    expect(isFree(EYE.x, EYE.y, SCENE_1F)).toBe(true)
    const { view, box, send, win, esc, seen } = mount({})
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    send({ act: 'pose', x: EYE.x, y: EYE.y, yaw: -Math.PI / 2, pitch: 0 })
    const paint = () => send({ act: 'walk', ms: 0 })

    hold.screens = [screen(1, 205, 148)]
    paint()
    await waitFor(() => expect(win()?.dataset['pin']).toBe('1'))
    expect(win()?.dataset['via']).toBe('aim')
    // Esc 는 걷기 조준 창을 닫지 않는다(마우스를 푸는 Esc 뒤 「자세히」 를 누를 수 있게).
    esc()
    expect(win()?.dataset['pin']).toBe('1')

    // 나가는 반경(28px) 안이면 남고, 넘으면 닫힌다.
    hold.screens = [screen(1, 225, 150)]
    paint()
    expect(win()?.dataset['pin']).toBe('1')
    hold.screens = [screen(1, 240, 150)]
    paint()
    await waitFor(() => expect(win()).toBeNull())

    // 닫기로 접으면 조준이 그 핀에 머무는 동안 다시 열지 않는다.
    hold.screens = [screen(1, 200, 150)]
    paint()
    await waitFor(() => expect(win()?.dataset['pin']).toBe('1'))
    fireEvent.click(within(win() as HTMLElement).getByRole('button', { name: SPACE3D_TEXT.pinClose }))
    await waitFor(() => expect(win()).toBeNull())
    paint()
    expect(win()).toBeNull()
    hold.screens = [screen(1, 300, 150)]
    paint()
    hold.screens = [screen(1, 200, 150)]
    paint()
    await waitFor(() => expect(win()?.dataset['pin']).toBe('1'))

    fireEvent.click(view.getByTestId('capa-space3d-pin-detail'))
    expect(seen.details).toEqual([1])
    await waitFor(() => expect(win()).toBeNull())
    expect(document.activeElement).toBe(box())
  })

  it('기둥 · 벽 · 설비에 가린 핀은 조준해도 열지 않는다', async () => {
    const eye = { x: EYE.x, y: 1.6, z: EYE.y }
    expect(firstBlock(eye, { x: 15.5, y: 3.3, z: 28 }, SCENE_1F)).not.toBeNull()
    const { box, send, win } = mount({})
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    send({ act: 'pose', x: EYE.x, y: EYE.y, yaw: Math.PI / 2, pitch: 0 })
    hold.screens = [screen(2, 200, 150)]
    send({ act: 'walk', ms: 0 })
    expect(win()).toBeNull()
    // 같은 화면 자리의 가리지 않은 핀은 연다(조준 셈은 돌고 있다).
    hold.screens = [screen(1, 200, 150)]
    send({ act: 'walk', ms: 0 })
    await waitFor(() => expect(win()?.dataset['pin']).toBe('1'))
    // 둘러보기로 바꾸면 조준 창을 닫고 조준 셈을 하지 않는다.
    send({ act: 'mode', mode: 'orbit' })
    send({ act: 'fit' })
    await waitFor(() => expect(win()).toBeNull())
  })
  it('위 띠에 눌려 창이 핀 머리 높이로 내려오면 제 핀 머리를 덮지 않게 옆으로 비킨다', async () => {
    vi.spyOn(HTMLElement.prototype, 'offsetWidth', 'get').mockImplementation(function (this: HTMLElement) {
      return this.dataset['testid'] === 'capa-space3d-pin' ? 160 : 0
    })
    vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return this.dataset['testid'] === 'capa-space3d-pin' ? 120 : 0
    })
    const { box, send, win } = mount({})
    await waitFor(() => expect(box().dataset['ready']).toBe('1'))
    send({ act: 'mode', mode: 'orbit' })
    hold.screens = [screen(1, 200, 60)]
    send({ act: 'pin', no: 1 })
    await waitFor(() => expect(win()?.style.transform).toMatch(/^translate\(/))
    const [x, y] = (win()?.style.transform.match(/-?\d+(?:\.\d+)?/g) ?? []).map(Number)
    if (x === undefined || y === undefined) throw new Error('자리가 없다')
    const head = { left: 200 - PIN_HEAD_PX / 2, right: 200 + PIN_HEAD_PX / 2, top: 60 - PIN_HEAD_PX / 2, bottom: 60 + PIN_HEAD_PX / 2 }
    const covers = x < head.right && x + 160 > head.left && y < head.bottom && y + 120 > head.top
    expect(covers).toBe(false)
  })
})
