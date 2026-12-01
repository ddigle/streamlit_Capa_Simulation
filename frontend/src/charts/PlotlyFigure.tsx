// 그림 감싸개 — 서버가 지은 그림(api/figures.py)을 plotly.js 로 그리기만 한다(결정 4). 하는 일은 넷:
// ① 엔진을 처음 그릴 때 늦게 받기(loader.ts) ② 상자 폭에 맞추기(Streamlit width="stretch" 꼴 — 높이는 그림 값)
// ③ 숨은 상자(폭 0)에서는 그리지 않고 보일 때 그리거나 한 번 다시 맞추기(숨은 탭에서 글자 폭이 0 으로 재지는 문제 — HOME R1)
// ④ 누름(plotly_click)을 화면 처리기로 넘기기(HOME 칸이면 이동 정보를 읽어 같이).
// 테마를 바꾸면 서버가 새 그림을 주고(색이 구워짐) 감싸개는 그것을 다시 그린다.
import { useEffect, useRef, useState } from 'react'
import './charts.css'
import { firstHomeCellLink, type HomeCellLink } from './click.ts'
import { loadPlotly } from './loader.ts'
import { figureHeight, figureWidth, prepareFigure, unknownTraces } from './prepare.ts'
import type { ChartPoint, FigurePayload, PlotlyEngine, PlotlyRoot } from './types.ts'

export const CHART_TEXT = {
  unknownTraces: (kinds: readonly string[]) => `그림을 그릴 수 없습니다 — 그림 묶음에 없는 종류: ${kinds.join(', ')}`,
  engineFailed: '그림 엔진을 받지 못했습니다. 새로고침 뒤 다시 엽니다.',
} as const

export type ChartPress = { points: ChartPoint[]; link: HomeCellLink | null }
export type ChartDrawn = { ms: number; width: number; height: number; kind: 'draw' | 'resize' }
type DrawState = 'waiting' | 'loading' | 'drawn' | 'error'

export type PlotlyFigureProps = {
  figure: FigurePayload | null
  /** 그림 이름(읽기 도구가 읽는다). */
  label: string
  onPress?: (press: ChartPress) => void
  onDrawn?: (drawn: ChartDrawn) => void
  /** 시험이 엔진을 바꿔 끼운다. */
  loadEngine?: () => Promise<PlotlyEngine>
  className?: string
}

type Handlers = {
  onPress?: PlotlyFigureProps['onPress'] | undefined
  onDrawn?: PlotlyFigureProps['onDrawn'] | undefined
  loadEngine: () => Promise<PlotlyEngine>
}

/** 한 번 붙은 동안의 그리기 상태 — 그리기는 줄 하나로 차례차례(늦게 온 엔진 · 폭 · 그림이 엇갈리지 않게). */
type Run = {
  width: number
  figure: FigurePayload | null
  engine: PlotlyEngine | null
  drawn: FigurePayload | null
  drawnWidth: number
  hiddenSinceDraw: boolean
  listening: boolean
  alive: boolean
  sync: () => void
}

function pointsOf(event: unknown): ChartPoint[] {
  const raw = (event as { points?: unknown } | null)?.points
  if (!Array.isArray(raw)) return []
  return raw.map((item: Record<string, unknown>) => ({
    curveNumber: typeof item.curveNumber === 'number' ? item.curveNumber : -1,
    pointNumber: (item.pointNumber ?? item.pointIndex ?? null) as ChartPoint['pointNumber'],
    x: item.x,
    y: item.y,
    customdata: item.customdata,
  }))
}

export function PlotlyFigure(props: PlotlyFigureProps) {
  const { figure, label, className } = props
  const boxRef = useRef<HTMLElement>(null)
  const rootRef = useRef<PlotlyRoot>(null)
  const runRef = useRef<Run | null>(null)
  const handlers = useRef<Handlers>({ loadEngine: loadPlotly })
  const [state, setState] = useState<DrawState>('waiting')
  const [problem, setProblem] = useState<string | null>(null)

  useEffect(() => {
    handlers.current = {
      onPress: props.onPress,
      onDrawn: props.onDrawn,
      loadEngine: props.loadEngine ?? loadPlotly,
    }
  })

  useEffect(() => {
    const box = boxRef.current
    const root = rootRef.current
    if (!box || !root) return
    let queue: Promise<unknown> = Promise.resolve()
    const current: Run = {
      width: Math.floor(box.getBoundingClientRect().width),
      figure: null,
      engine: null,
      drawn: null,
      drawnWidth: 0,
      hiddenSinceDraw: false,
      listening: false,
      alive: true,
      sync: () => {
        queue = queue.then(step).catch(() => {})
      },
    }
    runRef.current = current

    function listen(target: PlotlyRoot) {
      if (current.listening || !target.on) return
      target.on('plotly_click', (event) => {
        const press = handlers.current.onPress
        if (!press) return
        const points = pointsOf(event)
        const click = current.figure?.chart.click
        press({ points, link: click?.kind === 'home_cell' ? firstHomeCellLink(points) : null })
      })
      current.listening = true
    }

    async function step(): Promise<void> {
      const wanted = current.figure
      if (!current.alive || !wanted || !root) return
      if (current.width <= 0) {
        if (current.drawn) current.hiddenSinceDraw = true
        else setState('waiting')
        return
      }
      const unknown = unknownTraces(wanted)
      if (unknown.length > 0) {
        setProblem(CHART_TEXT.unknownTraces(unknown))
        setState('error')
        return
      }
      if (!current.engine) {
        setState('loading')
        try {
          current.engine = await handlers.current.loadEngine()
        } catch (error) {
          console.error(error)
          if (current.alive) {
            setProblem(CHART_TEXT.engineFailed)
            setState('error')
          }
          return
        }
        if (!current.alive) return
      }
      const engine = current.engine
      const width = figureWidth(wanted, current.width)
      const began = performance.now()
      if (current.drawn !== wanted) {
        const prepared = prepareFigure(wanted, current.width)
        if (!prepared.ok) return
        await engine.react(root, prepared.data, prepared.layout, prepared.config)
        listen(root)
        current.drawn = wanted
        current.drawnWidth = width
        current.hiddenSinceDraw = false
        setProblem(null)
        setState('drawn')
        handlers.current.onDrawn?.({ ms: performance.now() - began, width, height: prepared.height, kind: 'draw' })
        return
      }
      if (current.drawnWidth !== width) {
        await engine.relayout(root, { width })
        current.drawnWidth = width
        current.hiddenSinceDraw = false
        handlers.current.onDrawn?.({ ms: performance.now() - began, width, height: root.clientHeight, kind: 'resize' })
        return
      }
      if (current.hiddenSinceDraw) {
        // 같은 폭으로 다시 보이면 한 번만 다시 맞춘다(숨는 동안 바뀐 글꼴 · 주석 자리를 바로잡는다).
        await engine.Plots.resize(root)
        current.hiddenSinceDraw = false
        handlers.current.onDrawn?.({ ms: performance.now() - began, width, height: root.clientHeight, kind: 'resize' })
      }
    }

    const observer =
      typeof ResizeObserver === 'undefined'
        ? null
        : new ResizeObserver((entries) => {
            const entry = entries[entries.length - 1]
            if (!entry) return
            current.width = Math.floor(entry.contentRect.width)
            current.sync()
          })
    observer?.observe(box)
    return () => {
      current.alive = false
      observer?.disconnect()
      if (current.engine) current.engine.purge(root)
      if (runRef.current === current) runRef.current = null
    }
  }, [])

  useEffect(() => {
    const current = runRef.current
    if (!current) return
    current.figure = figure
    current.sync()
  }, [figure])

  const height = figure ? figureHeight(figure) : undefined
  // 그림이 폭을 정했으면(가로 스크롤 그림) 그림 상자도 그 폭이다 — 바깥이 가로로 스크롤한다(지금 앱 width="content").
  const fixedWidth = typeof figure?.layout.width === 'number' && figure.layout.width > 0 ? figure.layout.width : undefined
  return (
    <figure
      ref={boxRef}
      className={className ? `capa-chart ${className}` : 'capa-chart'}
      aria-label={label}
      data-state={state}
      data-theme={figure?.chart.theme}
      style={{ minHeight: state === 'error' ? undefined : height }}
    >
      {problem ? (
        <div className="capa-chart-problem" role="alert">
          {problem}
        </div>
      ) : null}
      <div ref={rootRef} className="capa-chart-plot" hidden={state === 'error'} style={fixedWidth ? { width: fixedWidth } : undefined} />
    </figure>
  )
}
