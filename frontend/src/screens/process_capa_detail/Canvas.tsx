// Purpose: 결합 월 캔버스 — 지금 HOME 틀 그대로.
// 라벨 칸(260px · 좁은 창 150px)에 라벨 그림, 월 칸(가로 스크롤 상자 하나, 위에
// 가로 스크롤 막대)에 월 그림. 그림은 서버가 지은 것을 그리기만 한다(결정 4). 지금 보는 달 표지(머리 밑줄 · 열 테두리 ·
// 그 위 바깥 테두리)는 그림에 굽지 않고 겹쳐 그린다(지금 selected_month_style 과 같은 모양 · 같은 값 — 서버 frame).
// 가로 위치는 화면 값 칸에 둔다 — 탭을 다녀와도 보던 자리(지금 「열린 탭은 이어 봄」).
import { useCallback, useLayoutEffect, useRef } from 'react'
import { PlotlyFigure, type ChartPress } from '../../charts/index.ts'
import type { FigurePayload } from '../../charts/types.ts'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import type { Frame } from './api.ts'
import { SCREEN } from './state.ts'

function SelectedMark(props: { frame: Frame; index: number }) {
  const { frame, index } = props
  const width = frame.column_px
  const height = frame.height
  const line = frame.header_height - 8
  const last = index === frame.months.length - 1
  return (
    <svg
      className="pcd-selected-mark"
      data-key="process_detail_selected_month"
      width={width}
      height={height}
      style={{ left: index * width }}
      aria-hidden="true"
    >
      <path d={`M1,1H${width - 1}V${height - 1}H1Z`} fill="none" stroke={frame.colors.accent} strokeWidth={frame.border_px} />
      <path d={`M${width * 0.24},${line}H${width * 0.76}`} stroke={frame.colors.accent} strokeWidth={frame.underline_px} />
      <path d={`M0,0H${width}M0,${height}H${width}`} stroke={frame.colors.strong} strokeWidth={frame.outer_px} />
      {last ? <path d={`M${width},0V${height}`} stroke={frame.colors.strong} strokeWidth={frame.outer_px} /> : null}
    </svg>
  )
}

export function Canvas(props: {
  labels: FigurePayload | null
  months: FigurePayload | null
  frame: Frame
  month: number | null
  /** 스크롤 시작 달이 바뀔 때만(새 방문 · 밖에서 들어옴 · 공정을 바꿈) 가로 위치를 다시 건다. */
  anchor: string
  anchorPx: number
  onMonth: (month: number | null) => void
  pressedMonth: (press: ChartPress) => number | null
}) {
  const { frame } = props
  const scroller = useRef<HTMLDivElement>(null)
  const bar = useRef<HTMLDivElement>(null)
  const contentWidth = frame.months.length * frame.column_px
  const index = props.month === null ? -1 : frame.months.indexOf(props.month)

  // 시작 위치 — 앵커(공정 · 달)가 바뀐 때만. 같은 앵커로 다시 보이면 적어 둔 위치로.
  useLayoutEffect(() => {
    const element = scroller.current
    if (!element) return
    const held = readScreenValue<{ anchor: string; left: number } | null>(SCREEN, 'canvas.scroll', null)
    const left = held && held.anchor === props.anchor ? held.left : props.anchorPx
    element.scrollLeft = left
    if (bar.current) bar.current.scrollLeft = left
    if (!held || held.anchor !== props.anchor) writeScreenValue(SCREEN, 'canvas.scroll', { anchor: props.anchor, left })
  }, [props.anchor, props.anchorPx])

  const sync = useCallback(
    (from: 'bar' | 'canvas') => {
      const source = from === 'bar' ? bar.current : scroller.current
      const target = from === 'bar' ? scroller.current : bar.current
      if (!source || !target) return
      if (target.scrollLeft !== source.scrollLeft) target.scrollLeft = source.scrollLeft
      writeScreenValue(SCREEN, 'canvas.scroll', { anchor: props.anchor, left: source.scrollLeft })
    },
    [props.anchor],
  )

  const onPress = (press: ChartPress) => {
    const month = props.pressedMonth(press)
    props.onMonth(month)
  }

  return (
    <div className="pcd-canvas" data-key="process_detail_canvas_frame" style={{ ['--pcd-label-px' as string]: `${frame.label_px}px`, ['--pcd-narrow-label-px' as string]: `${frame.narrow_label_px}px` }}>
      <div className="pcd-canvas-labels" data-key="process_detail_label_canvas" style={{ paddingTop: frame.scrollbar_px }}>
        <PlotlyFigure figure={props.labels} label="공정 Capa 상세 줄 이름" className="pcd-label-figure" />
      </div>
      <div className="pcd-canvas-months" data-key="process_detail_month_region">
        <div
          className="pcd-scrollbar"
          ref={bar}
          style={{ height: frame.scrollbar_px }}
          onScroll={() => sync('bar')}
          data-key="process_detail_scrollbar"
          aria-hidden="true"
        >
          <div style={{ width: contentWidth, height: 1 }} />
        </div>
        <div className="pcd-month-scroll" ref={scroller} onScroll={() => sync('canvas')} data-key="process_detail_canvas_scroll">
          <div className="pcd-month-content" style={{ width: contentWidth, height: frame.height }}>
            <PlotlyFigure figure={props.months} label="공정 Capa 상세 월 시트" onPress={onPress} className="pcd-month-figure" />
            {index >= 0 ? <SelectedMark frame={frame} index={index} /> : null}
          </div>
        </div>
      </div>
    </div>
  )
}
