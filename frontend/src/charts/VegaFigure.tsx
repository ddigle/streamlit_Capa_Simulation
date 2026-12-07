// Purpose: Altair 그림 감싸개 — 서버가 지은 Vega-Lite 그림(api/vega_charts.py — 지금 앱 그림 칸과 같은 명세 · 자료 · 테마 설정)을 vega-embed 로 그리기만 한다(결정 4 · 2026-12-02 끝 검토 R7 (가)).
// 하는 일은 넷 — 지금 Streamlit ArrowVegaLiteChart 와 같은 차례다:
// ① 엔진을 처음 그릴 때 늦게 받기(vegaLoader.ts) ② 그림 칸 폭으로 그리기(width="stretch" — 명세 손질은 vegaPrepare.ts, 폭이 바뀌면
// 다시 그리지 않고 view.width 로 맞춤 — 그리기 전에 그림 글꼴을 받아 둠) ③ 자료는 그린 뒤 이름마다 넣고 한 번 돌려 크기를 맞춤
// ④ 숨은 상자(폭 0)에서는 그리지 않고 보일 때 그리거나 한 번 다시 맞추기. 테마를 바꾸면 서버가 새 그림(색 · 설정)을 주고 감싸개는
// 그것을 다시 그린다.
// 바깥 틀은 떠난 탭을 <Activity hidden> 으로 살려 둔다 — 그린 상태는 effect 밖(ref)에 두고, 그림을 걷는(finalize) 것은 상자가
// 문서에서 빠졌을 때(진짜 떠남)와 그림 예산(shell/chartRetention — L05)이 숨은 화면의 그림만 걷을 때다(PlotlyFigure 와 같은 꼴 —
// 다시 보이면 같은 그림 값으로 처음부터 다시 그린다).
import { useEffect, useRef, useState } from 'react'
import { chartReleases } from '../shell/chartRetention.ts'
import './charts.css'
import { CHART_TEXT, type ChartDrawn } from './PlotlyFigure.tsx'
import { loadVega } from './vegaLoader.ts'
import { SlotState } from './SlotState.tsx'
import type { FigureSlot, SlotPhase } from './types.ts'
import { prepareVegaSpec, vegaHeight } from './vegaPrepare.ts'
import type { VegaEngine, VegaPayload, VegaResult } from './vegaTypes.ts'

type DrawState = 'waiting' | 'loading' | 'drawn' | 'error'

export type VegaFigureProps = {
  payload: VegaPayload | null
  /** 그림 이름(읽기 도구가 읽는다). */
  label: string
  /** 서버가 먼저 실은 그림 자리(높이 · 빈 글 · 마크 글) — 주면 그림이 없는 동안에도 그 높이로 선다(views-25 — PlotlyFigure 와 같음). */
  slot?: FigureSlot | null | undefined
  /** 그림이 없는 동안 자리의 상태(기본 받는 중) — slot 을 줄 때만 쓴다. */
  phase?: SlotPhase | undefined
  onDrawn?: (drawn: ChartDrawn) => void
  /** 시험이 엔진을 바꿔 끼운다. */
  loadEngine?: () => Promise<VegaEngine>
  className?: string
}

type Handlers = {
  onDrawn?: VegaFigureProps['onDrawn'] | undefined
  loadEngine: () => Promise<VegaEngine>
}

type Run = {
  width: number
  payload: VegaPayload | null
  engine: VegaEngine | null
  result: VegaResult | null
  drawn: VegaPayload | null
  /** 엔진이 거절한 그림 — 같은 그림은 다시 그리지 않는다. 새 그림이 오면 다시 해 본다. */
  failed: VegaPayload | null
  drawnWidth: number
  hiddenSinceDraw: boolean
  sync: () => void
}

function newRun(): Run {
  return {
    width: 0,
    payload: null,
    engine: null,
    result: null,
    drawn: null,
    failed: null,
    drawnWidth: 0,
    hiddenSinceDraw: false,
    sync: () => {},
  }
}

/** 그림 글꼴(설정 `font` — 지금 앱 "Source Sans")을 그리기 전에 받는다. vega 는 그리기 전에 글 폭을 재어 축 · 막대 자리를 정하므로,
 * 글꼴이 늦게 오면 대신 글꼴 폭으로 자리가 잡힌다(지금 앱은 본문 글꼴이라 이미 받아 둠). 글꼴이 없으면 헛돌고 그대로 그린다. */
export async function vegaFontsReady(payload: VegaPayload): Promise<void> {
  const font = payload.config.font
  const fonts = typeof document === 'undefined' ? undefined : (document as Document & { fonts?: FontFaceSet }).fonts
  if (typeof font !== 'string' || !fonts || typeof fonts.load !== 'function') return
  try {
    await fonts.load(`12px ${font}`)
  } catch {
    // 글꼴을 못 받으면 대신 글꼴로 그린다.
  }
}

/** 그림 예산이 숨은 동안 부르는 걷기 — 그린 그림이 있으면 엔진 view 를 걷고 칸을 비운다(걷었으면 참). */
function releaseDrawing(current: Run, root: HTMLElement): boolean {
  if (!current.drawn) return false
  release(current)
  root.replaceChildren()
  return true
}

function release(current: Run) {
  try {
    current.result?.finalize()
  } catch (error) {
    console.error(error)
  }
  current.result = null
  current.drawn = null
  current.drawnWidth = 0
  current.hiddenSinceDraw = false
}

export function VegaFigure(props: VegaFigureProps) {
  const { payload, label, className } = props
  const boxRef = useRef<HTMLElement>(null)
  const rootRef = useRef<HTMLDivElement>(null)
  const runRef = useRef<Run>(null)
  const handlers = useRef<Handlers>({ loadEngine: loadVega })
  const [state, setState] = useState<DrawState>('waiting')
  const [problem, setProblem] = useState<string | null>(null)

  useEffect(() => {
    handlers.current = { onDrawn: props.onDrawn, loadEngine: props.loadEngine ?? loadVega }
  })

  useEffect(() => {
    const box = boxRef.current
    const root = rootRef.current
    if (!box || !root) return
    runRef.current ??= newRun()
    const current = runRef.current
    const session = { alive: true }
    let queue: Promise<unknown> = Promise.resolve()
    current.width = Math.floor(box.getBoundingClientRect().width)
    current.sync = () => {
      queue = queue.then(step).catch(() => {})
    }
    // 그림 예산이 숨은 동안 부르는 걷기 — DOM 에 달아 둔다(숨으면 ref 가 떨어져도 칸은 문서에 남는다).
    chartReleases.set(root, () => releaseDrawing(current, root))

    async function step(): Promise<void> {
      const wanted = current.payload
      if (!session.alive || !root) return
      if (!wanted) {
        // 그릴 것이 없어졌다(빈 덩이) — 앞 그림을 남기지 않는다.
        release(current)
        root.replaceChildren()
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
      const width = current.width
      const began = performance.now()
      if (current.drawn !== wanted) {
        await vegaFontsReady(wanted)
        if (!session.alive) return
        release(current)
        try {
          const result = await engine.embed(root, prepareVegaSpec(wanted, width), wanted.chart.embed)
          current.result = result
          for (const [name, rows] of Object.entries(wanted.datasets)) result.view.insert(name, rows)
          await result.view.runAsync()
          await result.view.resize().runAsync()
        } catch (error) {
          console.error(error)
          release(current)
          current.failed = wanted
          if (session.alive) {
            setProblem(CHART_TEXT.drawFailed)
            setState('error')
          }
          return
        }
        current.drawn = wanted
        current.drawnWidth = width
        current.hiddenSinceDraw = !session.alive
        if (!session.alive) return
        setProblem(null)
        setState('drawn')
        handlers.current.onDrawn?.({ ms: performance.now() - began, width, height: root.clientHeight, kind: 'draw' })
        return
      }
      const view = current.result?.view
      if (!view) return
      if (current.drawnWidth !== width) {
        view.width(width)
        await view.resize().runAsync()
        current.drawnWidth = width
        current.hiddenSinceDraw = false
        handlers.current.onDrawn?.({ ms: performance.now() - began, width, height: root.clientHeight, kind: 'resize' })
        return
      }
      if (current.hiddenSinceDraw) {
        // 같은 폭으로 다시 보이면 한 번만 다시 맞춘다.
        await view.resize().runAsync()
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
      // 숨김(<Activity hidden>)은 DOM 을 문서에 두고, 진짜 떠남은 이 정리보다 먼저 DOM 을 뗀다.
      if (root.isConnected) {
        if (current.drawn) current.hiddenSinceDraw = true
        return
      }
      release(current)
      runRef.current = null
    }
  }, [])

  useEffect(() => {
    const current = runRef.current
    if (!current) return
    current.payload = payload
    current.sync()
  }, [payload])

  const slot = props.slot ?? null
  const height = payload ? vegaHeight(payload) : slot?.height
  return (
    <figure
      ref={boxRef}
      className={className ? `capa-chart capa-vega ${className}` : 'capa-chart capa-vega'}
      aria-label={label}
      data-state={state}
      data-theme={payload?.chart.theme}
      style={{ minHeight: height }}
    >
      {/* 그리지 못해도 칸 높이는 그림 값 높이 그대로 — 남은 앞 그림은 흐리고 까닭 한 줄은 그 위에 얹는다(PlotlyFigure 와 같음). */}
      {problem ? (
        <div className="capa-chart-problem" role="alert">
          {problem}
        </div>
      ) : null}
      {!payload && slot ? <SlotState slot={slot} phase={props.phase ?? 'loading'} /> : null}
      <div ref={rootRef} className="capa-vega-plot" data-stale={state === 'error' ? 'true' : undefined} />
    </figure>
  )
}
