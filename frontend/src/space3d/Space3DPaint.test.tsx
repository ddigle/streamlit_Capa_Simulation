// Purpose: 시험 — 3D 칸이 색 기준의 값을 잇는 자리(그리는 쪽 · 범례 줄은 흉내): 바깥 칸 갈고리 넷 · 테마로 푼 장면 · 기준일을 고정할 때만 순회 띠 앞에 서는 범례 줄.
import { act, cleanup, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { LegendEntry, LiveHead } from '../space/live.ts'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { DEMO_FLOORS, DEMO_IDS, DEMO_LIVE_MARK, demoFloor1FData, demoFloorPaintData } from './fixtures.ts'
import Space3DView, { SPACE3D_COMMAND, type Space3DViewProps } from './Space3DView.tsx'
import type { FloorScene } from './types.ts'

const hold = vi.hoisted(() => ({ scenes: [] as FloorScene[] }))

vi.mock('./renderer.ts', () => ({
  createViewer: () => ({
    setScene: (scene: FloorScene) => void hold.scenes.push(scene),
    setTheme: () => undefined,
    setMode: () => undefined,
    setPose: () => undefined,
    orbit: () => undefined,
    orbitPose: () => ({ x: 0, y: 0, az: 0, el: 1, dist: 10 }),
    glideOrbit: () => undefined,
    lowerOrbit: () => undefined,
    pan: () => undefined,
    step: () => false,
    gliding: false,
    setHighlight: () => undefined,
    project: () => null,
    pickAt: () => null,
    setPins: () => undefined,
    pinScreens: () => [],
    resize: () => undefined,
    render: () => undefined,
    info: { drawCalls: 1, triangles: 1, frameMs: 1 },
    dispose: () => undefined,
  }),
}))

vi.mock('./LegendRow.tsx', () => ({
  LegendRow: (props: { entries: readonly LegendEntry[]; live: LiveHead | null }) => (
    <div data-testid="legend-row">{`${props.live ? `${props.live.kind} ${props.live.mark}` : '-'} | ${props.entries.map((entry) => entry.label).join(', ')}`}</div>
  ),
}))

afterEach(() => {
  cleanup()
  hold.scenes = []
})

async function mount(data: Record<string, unknown>, theme: 'light' | 'dark' = 'light') {
  const props: Space3DViewProps = {
    data,
    floors: DEMO_FLOORS,
    theme,
    arrivalFrom: null,
    onTravel: () => undefined,
    onNotice: () => undefined,
    onUnavailable: () => undefined,
  }
  const view = render(<Space3DView {...props} />)
  const box = () => view.getByTestId('capa-space3d')
  await waitFor(() => expect(box().dataset['ready']).toBe('1'))
  return { view, box, props }
}

const fillOf = (id: string) => hold.scenes.at(-1)?.units.find((unit) => unit.id === id)?.fill

describe('3D 칸 — 색 기준의 값', () => {
  it('바깥 칸에 면 색의 뜻 · 덧표시 · 표지 글의 수와 새 색 기준의 종류를 적는다', async () => {
    const { box } = await mount(demoFloorPaintData())
    const { paints, unitMarks, signs, live } = box().dataset
    expect([paints, unitMarks, signs, live]).toEqual(['given:8 short-m:2 dim:1', 'stopped:1 delay:1 offline:1 flag:1', '5', 'state'])
    cleanup()
    const plain = await mount(demoFloor1FData())
    expect(plain.box().dataset['paints']).toBe('given:8 storage:1')
    expect(plain.box().dataset['signs']).toBe('0')
    expect(plain.box().hasAttribute('data-live')).toBe(false)
  })

  it('설비 색은 화면 테마로 풀고, 테마가 바뀌면 그 팔레트로 다시 푼다', async () => {
    const { view, props } = await mount(demoFloorPaintData(), 'dark')
    expect(fillOf(DEMO_IDS.shortModuleA)).toBe(TOKENS.palettes.dark.SPACE_SHORT_FILLS.m)
    view.rerender(<Space3DView {...props} theme="light" />)
    await waitFor(() => expect(fillOf(DEMO_IDS.shortModuleA)).toBe(TOKENS.palettes.light.SPACE_SHORT_FILLS.m))
  })

  it('범례 줄은 기준일을 고정하는 색 기준에서만 발치 순회 띠 앞에 선다', async () => {
    const { view, box, props } = await mount(demoFloorPaintData())
    const row = view.getByTestId('legend-row')
    expect(row.textContent).toContain(`state ${DEMO_LIVE_MARK} | 고장 1대, 상태 모름 1대`)
    expect(row.closest('[data-testid="capa-space3d-foot"]')).toBeTruthy()
    act(() => void box().dispatchEvent(new CustomEvent(SPACE3D_COMMAND, { detail: { act: 'tour', ids: [DEMO_IDS.liveDown, DEMO_IDS.liveWatch] } })))
    expect(row.compareDocumentPosition(view.getByTestId('capa-space3d-tour'))).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
    // 필요 단축은 판정 없이 고정만 한다 — 줄은 서고 원천 표지는 없다.
    view.rerender(<Space3DView {...props} data={{ ...demoFloorPaintData(), live: undefined }} />)
    expect(view.getByTestId('legend-row').textContent).toMatch(/^- \| /)
    view.rerender(<Space3DView {...props} data={{ ...demoFloorPaintData(), asOfPinned: '' }} />)
    expect(view.queryByTestId('legend-row')).toBeNull()
  })
})
