// Purpose: 시험 — 3D 칸이 색 기준의 뜻을 말하는 자리: 발치 범례 줄 · 데이터 창의 원천 표지 · 덧표시 칩 · 합친 줄 접기 · 큰 지도 풍선 · 큰 지도를 열고 닫을 때 옮겨 서는 범례와 지도 크기 · 다시 물은 답에서 글만 바뀜(그리는 쪽만 흉내).
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { PANEL_EDGE_PX, PANEL_ROWS, panelFacts, panelMarks, unitWords } from './DataPanel.tsx'
import { DEMO_FLOORS, DEMO_IDS, DEMO_LIVE_MARK, demoFloor1FData, demoFloorPaintData } from './fixtures.ts'
import { legendCells, LegendRow } from './LegendRow.tsx'
import { bigMapSize, MAP_FIND_GAP_PX, MAP_FIND_ROW_PX } from './Minimap.tsx'
import { buildScene } from './scene.ts'
import Space3DView, { SPACE3D_COMMAND, type Space3DViewProps } from './Space3DView.tsx'
import { SPACE3D_TEXT } from './texts.ts'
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
    project: () => ({ x: 200, y: 150, visible: true }),
    pickAt: () => null,
    setPins: () => undefined,
    pinScreens: () => [],
    resize: () => undefined,
    render: () => undefined,
    info: { drawCalls: 1, triangles: 1, frameMs: 1 },
    dispose: () => undefined,
  }),
}))

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  hold.scenes = []
})

type Data = Record<string, unknown>
const paint = (): Data => demoFloorPaintData()
/** 실제 원천이 붙은 날 — 표지 낱말이 빈 글이다. */
const realSource = (): Data => ({ ...paint(), live: { kind: 'state', mark: '', notes: [] } })
/** 필요 단축 — 판정 없이 기준일만 고정한다. */
const shortening = (): Data => ({ ...paint(), live: undefined, items: (paint()['items'] as Data[]).map((item) => ({ ...item, live: undefined })) })

async function mount(data: Data) {
  const props: Space3DViewProps = { data, floors: DEMO_FLOORS, theme: 'light', arrivalFrom: null, onTravel: () => undefined, onNotice: () => undefined, onUnavailable: () => undefined }
  const view = render(<Space3DView {...props} />)
  const box = () => view.getByTestId('capa-space3d')
  await waitFor(() => expect(box().dataset['ready']).toBe('1'))
  const pick = (id: string) => act(() => void box().dispatchEvent(new CustomEvent(SPACE3D_COMMAND, { detail: { act: 'pick', id } })))
  return { view, box, pick, props }
}

const unitOf = (data: Data, id: string) => {
  const unit = buildScene({ data, floors: DEMO_FLOORS }).units.find((item) => item.id === id)
  if (!unit) throw new Error(`${id} 없음`)
  return unit
}

describe('발치 범례 줄', () => {
  it('기준일을 고정하지 않는 색 기준(공정구분 · 투자Capa)이면 범례 줄도 원천 표지도 없다', async () => {
    const { view, pick } = await mount(demoFloor1FData())
    expect(view.queryByTestId('capa-space3d-legend')).toBeNull()
    pick(DEMO_IDS.delayedUnit)
    expect(view.getByTestId('capa-space3d-panel').querySelector('.capa-space3d-virtual')).toBeNull()
  })

  it('필요 단축이면 원천 표지 없이 범례 칸만 선다', async () => {
    const { view } = await mount(shortening())
    const row = view.getByTestId('capa-space3d-legend')
    expect(row.querySelector('.capa-space3d-virtual')).toBeNull()
    expect([...row.children].map((item) => item.textContent)).toContain('8–14일 1대')
  })

  it('면 칸과 들여다볼 설비 · 모델 섞어 견줌만 싣고 테 · 덧표시 칸은 싣지 않으며, 견본은 서버가 준 스타일 글 그대로다', () => {
    const entry = (label: string, look: string) => ({ label, css: `width: 11px; background: ${TOKENS.palettes.light.SPACE_LIVE_FILLS.down};`, inner: look === 'flag' ? '!' : '', look, fill: '' })
    const entries = ['fill', 'watch', 'mixed', 'imminent', 'dim', 'pre', 'exit', 'stopped', 'offline', 'flag'].map((look) => entry(look, look))
    expect(legendCells(entries).map((item) => item.look)).toEqual(['fill', 'watch', 'mixed', 'imminent', 'dim'])
    const view = render(<LegendRow entries={entries} live={null} />)
    const row = view.getByTestId('capa-space3d-legend')
    expect([...row.children].map((item) => item.textContent)).toEqual(['fill', 'watch', 'mixed', 'imminent', 'dim'])
    expect(row.querySelector<HTMLElement>('li > span')?.style.width).toBe('11px')
    // 칸도 표지도 없으면 빈 상자를 세우지 않는다.
    view.rerender(<LegendRow entries={entries.filter((item) => item.look === 'flag')} live={null} />)
    expect(view.queryByTestId('capa-space3d-legend')).toBeNull()
  })

  it('원천 표지는 기준 줄을 풍선으로 달고 Tab 으로도 닿는다', () => {
    const notes = ['09:10 에 지은 값', '최근 4주']
    const view = render(<LegendRow entries={[]} live={{ kind: 'state', mark: DEMO_LIVE_MARK, notes }} />)
    const mark = view.getByTestId('capa-space3d-legend').querySelector<HTMLElement>('.capa-space3d-virtual')
    expect(mark?.tabIndex).toBe(0)
    expect(document.getElementById(mark?.getAttribute('aria-describedby') ?? '')?.textContent).toBe(notes.join('\n'))
  })
})

describe('「가상 데이터」 표지', () => {
  /** 범례 줄 · 데이터 창 · 큰 지도 풍선 세 곳의 글. */
  async function seen(data: Data) {
    const { view, pick } = await mount(data)
    pick(DEMO_IDS.liveDown)
    const row = view.getByTestId('capa-space3d-legend').textContent
    const panel = view.getByTestId('capa-space3d-panel').textContent
    fireEvent.click(view.getByTestId('capa-space3d-map-toggle'))
    const plan = view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' })
    const scene = buildScene({ data, floors: DEMO_FLOORS })
    const fit = bigMapSize(scene.size, { w: 0, h: 0, top: 0 })
    const { rect } = unitOf(data, DEMO_IDS.liveDown)
    const at = { clientX: ((rect.x + rect.w / 2) * fit.w) / scene.size.w, clientY: ((rect.y + rect.h / 2) * fit.h) / scene.size.h }
    fireEvent.pointerEnter(plan)
    fireEvent.pointerMove(plan, at)
    // 범례 줄의 원천 표지 풍선은 닫힌 채다 — 열린 풍선이 큰 지도의 것이다.
    const open = () => view.queryAllByRole('tooltip').filter((node) => !node.hidden)
    await waitFor(() => expect(open()).toHaveLength(1), { timeout: 2500 })
    return [row, panel, open()[0]?.textContent ?? '']
  }

  it('새 색 기준을 켜면 범례 줄 · 데이터 창 · 큰 지도 풍선 셋에 선다', async () => {
    const texts = await seen(paint())
    for (const text of texts) expect(text).toContain(DEMO_LIVE_MARK)
    expect(texts[2]).toContain('고장')
  })

  it('표지 낱말이 빈 글이면(실제 원천이 온 날) 셋 다 없고 판정은 그대로 선다', async () => {
    const texts = await seen(realSource())
    for (const text of texts) expect(text).not.toContain(DEMO_LIVE_MARK)
    expect(texts[1]).toContain('고장')
    expect(texts[2]).toContain('고장')
  })
})

describe('데이터 창의 판정 · 덧표시', () => {
  it('판정 줄은 상태 줄 앞에 서고 합쳐 열 줄에서 접는다', () => {
    const line = (name: string) => ({ name, value: '값' })
    const unit = { stage: '가용', lead: ['가', '나', '다'].map(line), facts: [...Array.from({ length: 9 }, (_, i) => line(`줄${i}`)), { name: '단계', value: '가용' }] }
    const rows = panelFacts(unit)
    expect(rows.slice(0, 4).map((row) => row.name)).toEqual(['가', '나', '다', '줄0'])
    expect(rows).toHaveLength(12)
  })

  it('창은 합친 줄에서 열 줄까지만 펴고 나머지를 「n줄 더 보기」 로 접는다', async () => {
    const data = paint()
    const lines = Array.from({ length: 6 }, (_, i) => [`판정 ${i}`, '값'])
    data['items'] = (data['items'] as Data[]).map((item) => (item['id'] === DEMO_IDS.liveDown ? { ...item, live: { ...(item['live'] as Data), lines }, delays: [['2026-12-05', null]], offline: [['2026-12-01', null]] } : item))
    data['sheet'] = { columns: ['호기', '도면', '공정소분류', '공정구분', '투자구분', '사용기준', '반입일정', '단계'], rows: [] }
    const unit = unitOf(data, DEMO_IDS.liveDown)
    const { view, pick } = await mount(data)
    pick(DEMO_IDS.liveDown)
    const rows = () => [...view.getByTestId('capa-space3d-panel').querySelectorAll('dt')].map((node) => node.textContent)
    const all = panelFacts(unit).map((fact) => fact.name)
    expect(rows()).toEqual(all.slice(0, PANEL_ROWS))
    expect(rows().slice(0, 6)).toEqual(lines.map(([name]) => name))
  })

  it('덧표시 칩은 단계 · 범례가 이미 말한 낱말을 거듭하지 않는다', () => {
    const base = { pre: false, exitPlan: false, stage: '가용', legend: '그룹 A' }
    const all = ['stopped', 'delay', 'storage', 'offline', 'flag'] as const
    const { mark } = SPACE3D_TEXT
    expect(panelMarks({ ...base, marks: all }).map((item) => item.text)).toEqual(all.map((kind) => mark[kind]))
    expect(panelMarks({ ...base, stage: '정지', marks: ['stopped'] })).toEqual([])
    expect(panelMarks({ ...base, stage: ' 운영 비가동 ', marks: ['offline', 'flag'] })).toEqual([{ kind: 'flag', text: mark.flag }])
    expect(panelMarks({ ...base, stage: '보관 설비', marks: ['storage'] })).toEqual([])
    expect(panelMarks({ ...base, legend: '지연', marks: ['delay', 'storage'] })).toEqual([{ kind: 'storage', text: mark.storage }])
    // 낱말 차례 — 판정 이름 · 원천 표지 · 단계 · 테 · 덧표시.
    const live = { code: 'down' as const, name: '고장', text: '고장', lines: [], mark: DEMO_LIVE_MARK }
    expect(unitWords({ ...base, legend: '고장', live, exitPlan: true, marks: ['flag'] })).toEqual(['고장', DEMO_LIVE_MARK, '가용', SPACE3D_TEXT.ring.exit, mark.flag])
  })

  it('데이터 창에 덧표시 칩이 서고, 판정 빗금이면 색 점에도 빗금을 얹는다', async () => {
    const { view, pick } = await mount(paint())
    const tags = () => view.getByTestId('capa-space3d-panel').querySelector('.capa-space3d-panel-tags')
    pick(DEMO_IDS.markedUnit)
    expect([...(tags()?.querySelectorAll<HTMLElement>('[data-mark]') ?? [])].map((node) => node.textContent)).toEqual([SPACE3D_TEXT.mark.flag])
    expect(tags()?.querySelector('.capa-space3d-dot[data-hatch]')).toBeNull()
    pick(DEMO_IDS.liveUnknown)
    expect(tags()?.querySelector('.capa-space3d-dot[data-hatch]')).toBeTruthy()
    expect(tags()?.textContent).toBe(`상태 모름${DEMO_LIVE_MARK}가용`)
  })

  it('필요 단축의 첫 줄은 배지 두 줄이다', async () => {
    const { view, pick } = await mount(shortening())
    pick(DEMO_IDS.shortModuleA)
    const panel = view.getByTestId('capa-space3d-panel')
    expect(panel.querySelector('dt')?.textContent).toBe('필요 단축')
    expect(panel.querySelector('dd')?.textContent).toBe('−10일 · D-5')
  })

  it('같은 설비를 본 채 다시 물은 답이 오면 창 글만 바뀌고 다시 읽지 않는다', async () => {
    const { view, pick, props } = await mount(paint())
    pick(DEMO_IDS.liveDown)
    const said = () => view.getByTestId('capa-space3d-said').textContent
    await waitFor(() => expect(said()).toContain('고장'))
    const before = said()
    const next = paint()
    next['items'] = (next['items'] as Data[]).map((item) =>
      item['id'] === DEMO_IDS.liveDown ? { ...item, live: { code: 'idle', name: '대기', text: '대기', lines: [['상태', '대기'], ['이어진 시간', '5분']] }, fill: TOKENS.palettes.light.SPACE_LIVE_FILLS.idle } : item,
    )
    const spoken: (string | null)[] = []
    const watch = new MutationObserver(() => void spoken.push(said()))
    watch.observe(view.getByTestId('capa-space3d-said'), { childList: true, characterData: true, subtree: true })
    const scenes = hold.scenes.length
    view.rerender(<Space3DView {...props} data={next} />)
    await waitFor(() => expect(view.getByTestId('capa-space3d-panel').textContent).toContain('이어진 시간5분'))
    expect(view.getByTestId('capa-space3d-panel').dataset['unit']).toBe(DEMO_IDS.liveDown)
    expect(hold.scenes.length).toBeGreaterThan(scenes)
    await act(() => new Promise((done) => setTimeout(done, 1200)))
    watch.disconnect()
    expect(spoken).toEqual([])
    expect(said()).toBe(before)
  })
})

describe('큰 지도를 열고 닫을 때의 자리', () => {
  it('범례가 옆으로 비켜 발치가 낮아진 만큼 지도가 처음부터 큰 크기로 서고, 닫으면 데이터 창이 높아진 발치를 다시 비킨다', async () => {
    // 칸 1200 × 700 — 발치는 범례가 위에 쌓인 동안(지도를 닫은 동안) 높이 144, 옆에 선 동안 42 다(아래 틈 8). 칸 크기 관찰자는 시험 창에 없다.
    const ROOM = { w: 1200, h: 700 }
    const isStage = (node: Element) => node.classList.contains('capa-space3d-stage')
    const isFoot = (node: Element) => node.classList.contains('capa-space3d-foot')
    const footH = (node: Element) => (node.closest('[data-testid="capa-space3d"]')?.querySelector('.capa-space3d-map') ? 42 : 144)
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(function (this: HTMLElement) {
      return isStage(this) ? ROOM.w : 0
    })
    vi.spyOn(HTMLElement.prototype, 'clientHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return isStage(this) ? ROOM.h : 0
    })
    vi.spyOn(HTMLElement.prototype, 'offsetHeight', 'get').mockImplementation(function (this: HTMLElement) {
      return isFoot(this) ? footH(this) : 0
    })
    vi.spyOn(HTMLElement.prototype, 'offsetTop', 'get').mockImplementation(function (this: HTMLElement) {
      return isFoot(this) ? ROOM.h - 8 - footH(this) : 0
    })
    const { view, pick } = await mount(paint())
    pick(DEMO_IDS.liveDown)
    const panelMax = () => view.getByTestId('capa-space3d-panel').style.maxHeight
    const closed = panelMax()
    expect(closed).toBe(`${ROOM.h - 152 - PANEL_EDGE_PX * 2}px`)

    const toggle = view.getByTestId('capa-space3d-map-toggle')
    fireEvent.click(toggle)
    expect(view.getByTestId('capa-space3d-map').style.paddingBottom).toBe('50px')
    const { size } = buildScene({ data: paint(), floors: DEMO_FLOORS })
    const fit = bigMapSize(size, { w: ROOM.w, h: ROOM.h - MAP_FIND_ROW_PX - MAP_FIND_GAP_PX, bottom: 50 })
    expect(view.getByLabelText(SPACE3D_TEXT.map, { selector: 'canvas' }).style.height).toBe(`${fit.h}px`)

    fireEvent.click(toggle)
    expect(panelMax()).toBe(closed)
  })
})
