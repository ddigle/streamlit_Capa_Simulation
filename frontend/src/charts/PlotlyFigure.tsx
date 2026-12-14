// Purpose: 그림 감싸개 — 서버가 지은 그림(api/figures.py)을 plotly.js 로 그리기만 한다(결정 4).
// 하는 일은 넷:
// ① 엔진을 처음 그릴 때 늦게 받기(loader.ts) ② 상자 폭에 맞추기(Streamlit width="stretch" 꼴 — 높이는 그림 값)
// ③ 숨은 상자(폭 0)에서는 그리지 않고 보일 때 그리거나 한 번 다시 맞추기(숨은 탭에서 글자 폭이 0 으로 재지는 문제 — HOME R1)
// ④ 누름(plotly_click)을 화면 처리기로 넘기기(HOME 칸이면 이동 정보를 읽어 같이) · 올림(plotly_hover) · 떠남(plotly_unhover)도 같은 자리에서 넘기기.
// 테마를 바꾸면 서버가 새 그림을 주고(색이 구워짐) 감싸개는 그것을 다시 그린다.
// 그림 칸 높이는 그림 값 높이로 늘 잡는다 — 앞 그림을 두고 새 그림을 기다리는 동안(stale)과 그리지 못한 동안(오류 · 바깥이 알린 문제)에도
// 앞 그림을 흐리게 남기고(지금 앱 낡음 흐림 — ui/stale.ts) 문제 글은 그 위에 얹어 높이를 바꾸지 않는다(UI-PRF-03).
// 서버가 그림 자리(slot — api/figures.py figure_slot, views-25)를 먼저 실으면 그림이 오기 전(처음 열기) · 받은 답에 그림이 없음 · 받지 못함도
// 그 높이로 자리를 잡는다(그림 상자 안 상태 그릇 — SlotState). 자리를 주지 않으면 지금 꼴 그대로(그림이 없으면 높이 없음).
// 바깥 틀은 떠난 탭을 <Activity hidden> 으로 살려 둔다 — 숨길 때 effect 가 정리되지만 DOM 은 문서에 남는다. 그래서 그린 상태는
// effect 밖(ref)에 두고, 정리 때는 관찰과 귀 기울이기만 뗀다. 그림을 걷는(purge) 것은 상자가 문서에서 빠졌을 때(진짜 떠남)뿐이고,
// 다시 보이면 처음부터 그리지 않고 한 번만 다시 맞춘다(설계 frontend 4-2 셋째 · 8-4). 그림 예산(shell/chartRetention — L05)이
// 숨은 화면의 그림을 걷으면(releaseDrawing) 다시 보일 때 같은 그림 값으로 처음부터 다시 그린다.
import { useEffect, useRef, useState } from 'react'
import { chartReleases } from '../shell/chartRetention.ts'
import './charts.css'
import { firstHomeCellLink, type HomeCellLink } from './click.ts'
import { loadPlotly } from './loader.ts'
import { figureHeight, figureWidth, prepareFigure, unknownTraces } from './prepare.ts'
import { SlotState } from './SlotState.tsx'
import type { ChartPoint, FigurePayload, FigureSlot, PlotlyEngine, PlotlyRoot, SlotPhase } from './types.ts'

export const CHART_TEXT = {
  unknownTraces: (kinds: readonly string[]) => `그림을 그릴 수 없습니다 — 그림 묶음에 없는 종류: ${kinds.join(', ')}`,
  engineFailed: '그림 엔진을 받지 못했습니다. 새로고침 뒤 다시 엽니다.',
  drawFailed: '그림을 그리지 못했습니다. 새로고침 뒤 다시 엽니다.',
} as const

export type ChartPress = { points: ChartPoint[]; link: HomeCellLink | null }
export type ChartDrawn = { ms: number; width: number; height: number; kind: 'draw' | 'resize' }
type DrawState = 'waiting' | 'loading' | 'drawn' | 'error'

export type PlotlyFigureProps = {
  figure: FigurePayload | null
  /** 그림 이름(읽기 도구가 읽는다). */
  label: string
  /** 이 그림은 앞 그림이다 — 새 그림을 받는 중이거나 받지 못했다. 그린 그림을 0.3초 뒤 흐린다. */
  stale?: boolean | undefined
  /** 바깥(그림 창구)이 알린 문제 한 줄 — 그림 칸 위에 얹는다(높이 그대로). */
  problem?: string | null | undefined
  /** 서버가 먼저 실은 그림 자리(높이 · 빈 글 · 마크 글) — 주면 그림이 없는 동안에도 그 높이로 선다(views-25). */
  slot?: FigureSlot | null | undefined
  /** 그림이 없는 동안 자리의 상태(기본 받는 중) — slot 을 줄 때만 쓴다. */
  phase?: SlotPhase | undefined
  onPress?: (press: ChartPress) => void
  /** 점에 올림(plotly_hover) — 겹층 따라 보기가 읽는다. */
  onHover?: (points: ChartPoint[]) => void
  /** 점에서 떠남(plotly_unhover). */
  onUnhover?: () => void
  onDrawn?: (drawn: ChartDrawn) => void
  /** 시험이 엔진을 바꿔 끼운다. */
  loadEngine?: () => Promise<PlotlyEngine>
  className?: string
}

type Handlers = {
  onPress?: PlotlyFigureProps['onPress'] | undefined
  onHover?: PlotlyFigureProps['onHover'] | undefined
  onUnhover?: PlotlyFigureProps['onUnhover'] | undefined
  onDrawn?: PlotlyFigureProps['onDrawn'] | undefined
  loadEngine: () => Promise<PlotlyEngine>
}

/** 감싸개 하나의 그리기 상태 — 숨김(effect 정리) · 다시 보임을 건너 산다. 그리기는 줄 하나로 차례차례(늦게 온 엔진 · 폭 · 그림이
 * 엇갈리지 않게). */
type Run = {
  width: number
  figure: FigurePayload | null
  engine: PlotlyEngine | null
  drawn: FigurePayload | null
  /** 엔진이 거절한 그림 — 같은 그림은 다시 그리지 않는다(오류 칸이 깜빡이지 않게). 새 그림이 오면 다시 해 본다. */
  failed: FigurePayload | null
  drawnWidth: number
  hiddenSinceDraw: boolean
  listening: boolean
  sync: () => void
}

function newRun(): Run {
  return {
    width: 0,
    figure: null,
    engine: null,
    drawn: null,
    failed: null,
    drawnWidth: 0,
    hiddenSinceDraw: false,
    listening: false,
    sync: () => {},
  }
}

/** 숨은 그림을 걷는다(엔진 purge — 그림 · 귀 기울이기 · 엔진 상태). 그림 값(figure)은 남아 다시 보일 때 다시 그린다. 걷었으면 참. */
function releaseDrawing(current: Run, root: PlotlyRoot): boolean {
  if (!current.engine || !current.drawn) return false
  current.engine.purge(root)
  current.drawn = null
  current.drawnWidth = 0
  current.hiddenSinceDraw = false
  current.listening = false
  return true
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
  const { figure, label, className, stale } = props
  const boxRef = useRef<HTMLElement>(null)
  const rootRef = useRef<PlotlyRoot>(null)
  const runRef = useRef<Run>(null)
  const handlers = useRef<Handlers>({ loadEngine: loadPlotly })
  const [state, setState] = useState<DrawState>('waiting')
  const [problem, setProblem] = useState<string | null>(null)

  useEffect(() => {
    handlers.current = {
      onPress: props.onPress,
      onHover: props.onHover,
      onUnhover: props.onUnhover,
      onDrawn: props.onDrawn,
      loadEngine: props.loadEngine ?? loadPlotly,
    }
  })

  useEffect(() => {
    const box = boxRef.current
    const root = rootRef.current
    if (!box || !root) return
    runRef.current ??= newRun()
    const current = runRef.current
    // 이 붙음(effect 한 번) 동안만 산다 — 숨기면 끝나고, 다시 보이면 새로 선다.
    const session = { alive: true }
    let queue: Promise<unknown> = Promise.resolve()
    current.width = Math.floor(box.getBoundingClientRect().width)
    current.sync = () => {
      queue = queue.then(step).catch(() => {})
    }

    function onClick(event: unknown) {
      const press = handlers.current.onPress
      if (!press) return
      const points = pointsOf(event)
      const click = current.figure?.chart.click
      press({ points, link: click?.kind === 'home_cell' ? firstHomeCellLink(points) : null })
    }

    function onHover(event: unknown) {
      handlers.current.onHover?.(pointsOf(event))
    }

    function onUnhover() {
      handlers.current.onUnhover?.()
    }

    function listen(target: PlotlyRoot) {
      if (current.listening || !target.on) return
      target.on('plotly_click', onClick)
      target.on('plotly_hover', onHover)
      target.on('plotly_unhover', onUnhover)
      current.listening = true
    }

    function stopListening(target: PlotlyRoot) {
      if (!current.listening) return
      target.removeListener?.('plotly_click', onClick)
      target.removeListener?.('plotly_hover', onHover)
      target.removeListener?.('plotly_unhover', onUnhover)
      current.listening = false
    }

    // 숨었다 다시 보인 붙음 — 이미 그린 그림에 귀를 다시 기울인다(그리기는 step 이 폭 맞춤만 한다).
    if (current.drawn) listen(root)
    // 그림 예산이 숨은 동안 부르는 걷기 — DOM 에 달아 둔다(숨으면 ref 가 떨어져도 칸은 문서에 남는다).
    chartReleases.set(root, () => releaseDrawing(current, root))

    async function step(): Promise<void> {
      const wanted = current.figure
      if (!session.alive || !root) return
      if (!wanted) {
        // 그릴 것이 없어졌다(빈 덩이) — 앞 그림을 남기지 않는다. purge 는 귀 기울이기까지 걷는다.
        if (current.drawn && current.engine) current.engine.purge(root)
        current.drawn = null
        current.drawnWidth = 0
        current.hiddenSinceDraw = false
        current.listening = false
        setProblem(null)
        setState('waiting')
        return
      }
      if (current.width <= 0) {
        if (current.drawn) current.hiddenSinceDraw = true
        else setState('waiting')
        return
      }
      if (current.failed === wanted) return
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
          if (session.alive) {
            setProblem(CHART_TEXT.engineFailed)
            setState('error')
          }
          return
        }
        if (!session.alive) return
      }
      const engine = current.engine
      const width = figureWidth(wanted, current.width)
      const began = performance.now()
      if (current.drawn !== wanted) {
        const prepared = prepareFigure(wanted, current.width)
        if (!prepared.ok) return
        try {
          await engine.react(root, prepared.data, prepared.layout, prepared.config)
        } catch (error) {
          console.error(error)
          current.failed = wanted
          if (session.alive) {
            setProblem(CHART_TEXT.drawFailed)
            setState('error')
          }
          return
        }
        current.drawn = wanted
        current.drawnWidth = width
        // 그리는 사이에 숨었으면(붙음이 끝남) 다시 보일 때 한 번 맞추고 그때 귀를 기울인다.
        current.hiddenSinceDraw = !session.alive
        if (!session.alive) return
        listen(root)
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
      session.alive = false
      observer?.disconnect()
      stopListening(root)
      // 숨김(<Activity hidden>)은 DOM 을 문서에 두고, 진짜 떠남은 이 정리보다 먼저 DOM 을 뗀다(passive effect 정리는 DOM 을 바꾼 뒤).
      if (root.isConnected) {
        if (current.drawn) current.hiddenSinceDraw = true
        return
      }
      if (current.engine && current.drawn) current.engine.purge(root)
      runRef.current = null
    }
  }, [])

  useEffect(() => {
    const current = runRef.current
    if (!current) return
    current.figure = figure
    current.sync()
  }, [figure])

  const slot = props.slot ?? null
  const height = figure ? figureHeight(figure) : slot?.height
  // 그림이 폭을 정했으면(가로 스크롤 그림) 그림 상자도 그 폭이다 — 바깥이 가로로 스크롤한다(지금 앱 width="content").
  const fixedWidth = typeof figure?.layout.width === 'number' && figure.layout.width > 0 ? figure.layout.width : undefined
  const notice = problem ?? props.problem ?? null
  return (
    <figure
      ref={boxRef}
      className={className ? `capa-chart ${className}` : 'capa-chart'}
      aria-label={label}
      data-state={state}
      data-theme={figure?.chart.theme}
      style={{ minHeight: height }}
    >
      {notice ? (
        <div className="capa-chart-problem" role="alert">
          {notice}
        </div>
      ) : null}
      {!figure && slot ? <SlotState slot={slot} phase={props.phase ?? 'loading'} /> : null}
      <div
        ref={rootRef}
        className="capa-chart-plot"
        data-stale={stale || state === 'error' ? 'true' : undefined}
        style={fixedWidth ? { width: fixedWidth } : undefined}
      />
    </figure>
  )
}
