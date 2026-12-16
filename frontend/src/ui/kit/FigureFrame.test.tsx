// Purpose: 시험 — 공용 그림 틀(규격 K4): 제목을 주면 상자 · 제목 줄(ⓘ · 곁글 · 범례 · 오른쪽 끝 도구)이 서고 주지 않으면 그림만 선다, 엔진은 준 덩이가 정하고, 받은 자리 · 상태(slot · phase)는 두 그림 그릇에 그대로 닿고, 그림이 없을 때 설 한 줄과 그림 밑 한 줄이 번갈아 선다. 월 시트 틀: 라벨 칸 · 월 칸 격자 · 공용 막대 · 붙는 머리 줄 · 지금 보는 달 표지.
import { cleanup, render } from '@testing-library/react'
import { createRef } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { FigurePayload, FigureSlot, SlotPhase } from '../../charts/index.ts'
import type { VegaPayload } from '../../charts/vegaTypes.ts'
import { FigureFrame } from './FigureFrame.tsx'
import { MonthSheetFrame, SelectedMonth } from './MonthSheetFrame.tsx'
import { followStrip, SheetHead } from './SheetHead.tsx'

/** 그림 그릇이 받은 자리 · 상태를 그대로 적는다 — 자리는 덩이 통째로 견준다. */
type Held = { slot?: FigureSlot | null; phase?: SlotPhase }
const held = (props: Held) => ({ 'data-slot': props.slot ? JSON.stringify(props.slot) : undefined, 'data-phase': props.phase })

vi.mock('../../charts/PlotlyFigure.tsx', () => ({
  PlotlyFigure: (props: Held & { figure: unknown; label: string; problem?: string | null; stale?: boolean }) => (
    <figure aria-label={props.label} data-engine="plotly" data-drawn={Boolean(props.figure)} data-stale={props.stale} data-problem={props.problem ?? undefined} {...held(props)} />
  ),
}))
vi.mock('../../charts/VegaFigure.tsx', () => ({
  VegaFigure: (props: Held & { payload: unknown; label: string }) => <figure aria-label={props.label} data-engine="vega" data-drawn={Boolean(props.payload)} {...held(props)} />,
}))

afterEach(cleanup)

const FIGURE: FigurePayload = { data: [], layout: { height: 300 }, config: {}, chart: { schema: '1', theme: 'light', traces: [], click: null } }
const shape = (node: Element) => [...node.children].map((child) => child.className || child.tagName.toLowerCase())

describe('공용 그림 틀', () => {
  it('제목이 있으면 상자와 제목 줄이 서고 도구는 오른쪽 끝이다 — 제목 → ⓘ → 곁글 → 범례 → 도구', () => {
    const view = render(
      <FigureFrame name="demo_figure" title="월별 확보율" help={<i>ⓘ</i>} note="단위 %" legend={<b>Case1</b>} tools={<button type="button">내려받기</button>} figure={FIGURE} label="월별 확보율" />,
    )
    const box = view.container.querySelector('[data-key=demo_figure]') as HTMLElement
    expect(box.className).toBe('kit-figure')
    expect(shape(box.querySelector('.kit-figure-head') as Element)).toEqual(['kit-figure-title', 'i', 'kit-figure-note', 'kit-figure-legend', 'kit-figure-tools'])
    expect(view.getByRole('heading', { level: 3 }).textContent).toBe('월별 확보율')
    expect(box.querySelector('.kit-figure-body > figure')?.getAttribute('data-engine')).toBe('plotly')
  })

  it('제목이 없으면 상자 없이 그림만 — 펼침 머리 · 결과 구획 제목이 이미 말하는 자리', () => {
    const view = render(<FigureFrame figure={FIGURE} label="DEMO 그림" />)
    expect(view.container.innerHTML).toMatch(/^<figure [^>]*><\/figure>$/)
  })

  it('엔진은 준 덩이가 정하고, 아직 없는 덩이(null)도 그 엔진 그릇이 기다린다', () => {
    const view = render(<FigureFrame vega={{} as VegaPayload} label="DEMO" />)
    expect(view.container.querySelector('figure')?.dataset).toMatchObject({ engine: 'vega', drawn: 'true' })
    view.rerender(<FigureFrame vega={null} label="DEMO" />)
    expect(view.container.querySelector('figure')?.dataset).toMatchObject({ engine: 'vega', drawn: 'false' })
  })

  it('그림이 오기 전 · 빈 답 · 못 받음 동안 같은 높이로 설 자리(slot)와 그 상태(phase)를 두 그림 그릇에 그대로 넘긴다 — 주차별 그림(views-25)', () => {
    const slot: FigureSlot = { height: 340, empty: 'DEMO 기록이 없습니다.', code: 'DEMO-01', mark: '데이터 Error', next: 'Alarm 확인 필요' }
    const phases: SlotPhase[] = ['loading', 'empty', 'error']
    const view = render(<FigureFrame figure={null} slot={slot} label="DEMO" />)
    expect(view.container.querySelector('figure')?.dataset).toMatchObject({ engine: 'plotly', slot: JSON.stringify(slot) })
    for (const phase of phases) {
      view.rerender(<FigureFrame figure={null} slot={slot} phase={phase} label="DEMO" />)
      expect(view.container.querySelector('figure')?.dataset).toMatchObject({ engine: 'plotly', slot: JSON.stringify(slot), phase })
      view.rerender(<FigureFrame vega={null} slot={slot} phase={phase} label="DEMO" />)
      expect(view.container.querySelector('figure')?.dataset).toMatchObject({ engine: 'vega', slot: JSON.stringify(slot), phase })
    }
  })

  it('그림이 없으면 대신 설 한 줄만, 있으면 그림과 그림 밑 한 줄 — 앞 그림을 남긴 동안은 문제 글이 그림 그릇에 얹힌다', () => {
    const frame = (figure: FigurePayload | null) => <FigureFrame figure={figure} stale problem="받지 못했습니다" label="DEMO" empty={<p>값이 없습니다</p>} caption={<p>단위 %</p>} />
    const view = render(frame(null))
    expect(view.container.textContent).toBe('값이 없습니다')
    expect(view.container.querySelector('figure')).toBeNull()
    view.rerender(frame(FIGURE))
    expect(view.container.textContent).toBe('단위 %')
    expect(view.container.querySelector('figure')?.dataset).toMatchObject({ stale: 'true', problem: '받지 못했습니다' })
  })

  it('줄이지 않는 그림은 칸 안에서만 가로로 민다', () => {
    const view = render(<FigureFrame figure={FIGURE} label="DEMO" minWidth={720} />)
    const inner = view.container.querySelector('.kit-figure-scroll > div') as HTMLElement
    expect(inner.style.minWidth).toBe('720px')
  })
})

describe('공용 월 시트 틀', () => {
  it('라벨 칸 위를 막대 높이만큼 비워 두 그림 첫 줄을 맞추고, 월 칸 위에 공용 막대 · 붙는 머리 줄 · 지금 보는 달 표지가 선다', () => {
    const scroller = createRef<HTMLDivElement>()
    const strip = createRef<HTMLDivElement>()
    const view = render(
      <MonthSheetFrame
        names={{ root: 'demo_sheet' }}
        labelWidth={200}
        narrowLabelWidth={140}
        barPx={10}
        width={300}
        height={120}
        scroller={scroller}
        head={<SheetHead name="demo_head" label="구분" cells={['26.12', '27.01', '27.02'].map((text) => ({ text }))} columnPx={100} height={30} font={14} barPx={10} strip={strip} />}
        labels={<figure aria-label="라벨" />}
        months={
          <>
            <figure aria-label="월" />
            <SelectedMonth index={2} last columnPx={100} height={120} headerPx={30} widths={{ border: 2, underline: 2, outer: 2 }} colors={{ accent: 'teal', strong: 'black' }} name="demo_selected" />
          </>
        }
      />,
    )
    const root = view.container.querySelector('[data-key=demo_sheet]') as HTMLElement
    expect([root.style.getPropertyValue('--c-sheet-label'), root.style.getPropertyValue('--c-sheet-label-narrow')]).toEqual(['200px', '140px'])
    expect(shape(root)).toEqual(['kit-sheet-head', 'kit-sheet-labels', 'kit-sheet-months'])
    expect((root.querySelector('.kit-sheet-labels') as HTMLElement).style.paddingTop).toBe('10px')
    expect(shape(root.querySelector('.kit-sheet-months') as Element)).toEqual(['capa-hscroll capa-pagehead-bar', 'kit-sheet-scroll capa-hscroll-target'])
    expect((root.querySelector('.kit-sheet-content') as HTMLElement).style.cssText).toBe('width: 300px; height: 120px;')
    const mark = root.querySelector('[data-key=demo_selected]') as SVGElement
    expect(mark.style.left).toBe('200px')
    // 마지막 달은 오른쪽 바깥 선까지.
    expect(mark.querySelectorAll('path')).toHaveLength(4)
    const head = root.querySelector('[data-key=demo_head]') as HTMLElement
    expect([head.getAttribute('aria-hidden'), head.textContent]).toEqual(['true', '구분26.1227.0127.02'])
    followStrip(strip.current, 130)
    expect(strip.current?.style.transform).toBe('translateX(-130px)')
  })
})
