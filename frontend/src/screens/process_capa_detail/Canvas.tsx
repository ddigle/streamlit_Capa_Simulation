// Purpose: 결합 월 캔버스 — 지금 HOME 틀 그대로, 판 안을 세로로 굴리면 손수 가로 막대와 달 머리 줄(서버 글로 다시 세운 줄)이 판 위에 붙는다.
// 라벨 칸(260px · 좁은 창 150px)에 라벨 그림, 월 칸(가로 스크롤 상자 하나, 위에
// 손수 가로 막대 — 지금 horizontal_scrollbar 와 같은 ui/HScrollbar, 상자 자체 막대는 숨김)에 월 그림. 그림은 서버가 지은 것을 그리기만 한다(결정 4). 지금 보는 달 표지(머리 밑줄 · 열 테두리 ·
// 그 위 바깥 테두리)는 그림에 굽지 않고 겹쳐 그린다(지금 selected_month_style 과 같은 모양 · 같은 값 — 서버 frame).
// 가로 위치는 화면 값 칸에 둔다 — 탭을 다녀와도 보던 자리(지금 「열린 탭은 이어 봄」).
// 판(라벨 칸 + 월 칸)은 일하는 면이라 창 바닥까지 맞추고(ui/fitHeight — 아래 틈 24 · 최소 360, 보드 답 D3-BULK 줄 2) 판 안에서 세로로
// 굴린다 — 손수 가로 막대는 판 위에 붙어 있다. 판이 내용보다 길면 내용 높이 그대로.
// 달 머리 줄은 그림 안이라 붙일 수 없어, 판을 굴린 동안에만 서버가 함께 낸 같은 글(frame head)로 머리 줄을 막대 밑에 다시 세운다(그림 머리
// 위에 겹침 — 판이 맨 위일 때는 숨어 그림 머리의 풍선 · 누름이 그대로다, 보드 답 MA-FIT 줄 8 가). 그 줄의 달 칸 가로 자리는 월 칸 가로
// 자리를 따르고, 부족 달 띠 · 지금 보는 달 표지도 그림 머리와 같은 자리에 선다. 붙은 동안 달 칸 누름은 그림 머리 누름과 같다(그 달 고르기 ·
// 산출 근거 열기). 읽기 도구에는 숨긴다.
import { useCallback, useLayoutEffect, useRef, type CSSProperties, type RefObject } from 'react'
import { PlotlyFigure, useFigureHeadStyle, type ChartPress } from '../../charts/index.ts'
import type { FigurePayload } from '../../charts/types.ts'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { useFitHeight } from '../../ui/fitHeight.ts'
import { HScrollbar } from '../../ui/HScrollbar.tsx'
import type { Frame, FrameHead } from './api.ts'
import { fitScroll, SCREEN } from './state.ts'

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

/** 다시 세운 머리 줄의 달 칸 가로 자리 — 월 칸 가로 자리를 그대로 따른다. */
function follow(strip: HTMLDivElement | null, left: number): void {
  if (strip) strip.style.transform = `translateX(${-left}px)`
}

/** 판을 굴린 동안 막대 밑에 다시 세우는 머리 줄(라벨 칸 「구분 · 공정」 + 달 칸) — 글 · 높이 · 글 크기 · 들임은 그림 머리 줄과 같은 서버 값.
 *  부족 달은 머리 아래끝 띠, 지금 보는 달은 그림 위 겹친 표지(SelectedMark)의 머리 몫(바깥 선 · 열 테두리 · 밑줄)을 같은 자리에 그린다.
 *  달 칸 누름은 그림 머리 달 칸 누름과 같다(그 달 고르기 · 산출 근거 열기 — 붙은 동안 그림 머리를 덮어도 누름이 이어진다). */
function StuckHead(props: { frame: Frame; head: FrameHead; index: number; strip: RefObject<HTMLDivElement | null>; onMonth: (month: number) => void }) {
  const { frame, head, index, strip, onMonth } = props
  const width = frame.column_px
  const height = frame.header_height
  const shortage = new Set(head.shortage)
  const line = height - 8
  // 바탕 · 글 · 선은 그림 머리에 구운 값(charts/figureHead) — 붙는 순간 색이 바뀌지 않는다.
  const colors = useFigureHeadStyle()
  return (
    <div className="pcd-stuck" aria-hidden="true" data-key="process_detail_stuck_head" style={{ ...colors, height, marginTop: frame.scrollbar_px, top: frame.scrollbar_px }}>
      <div className="pcd-stuck-label" style={{ fontSize: head.label_font, paddingLeft: head.inset }}>
        {head.label}
      </div>
      <div className="pcd-stuck-months">
        <div ref={strip} className="pcd-stuck-strip" style={{ width: head.months.length * width }}>
          {head.months.map((month, at) => (
            // oxlint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions -- 읽기 도구에 숨긴 겹친 줄(aria-hidden)의 마우스 몫 — 키보드 · 읽기 도구의 달 옮김은 산출 근거 판 머리 ◀ ▶ 그대로
            <div
              key={`${month}-${at}`}
              className="pcd-stuck-cell"
              style={{ width, fontSize: head.font }}
              data-shortage={shortage.has(at) || undefined}
              onClick={() => {
                const picked = frame.months[at]
                if (picked !== undefined) onMonth(picked)
              }}
            >
              {month}
              {shortage.has(at) ? (
                <span className="pcd-stuck-shortage" style={{ height: head.strip_px, background: frame.colors.shortage } as CSSProperties} />
              ) : null}
              {at === index ? (
                <svg className="pcd-stuck-selected" width={width} height={height} aria-hidden="true">
                  <path d={`M1,${height}V1H${width - 1}V${height}`} fill="none" stroke={frame.colors.accent} strokeWidth={frame.border_px} />
                  <path d={`M${width * 0.24},${line}H${width * 0.76}`} stroke={frame.colors.accent} strokeWidth={frame.underline_px} />
                  <path d={`M0,0H${width}`} stroke={frame.colors.strong} strokeWidth={frame.outer_px} />
                </svg>
              ) : null}
            </div>
          ))}
        </div>
      </div>
    </div>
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
  /** 시작 달 자리(축 안 차례 — 모르면 -1) — 펼친 옆 판으로 좁아진 폭에서도 그 달 칸이 다 보이게 시작 위치를 맞춘다(fitScroll). */
  anchorIndex?: number
  onMonth: (month: number | null) => void
  pressedMonth: (press: ChartPress) => number | null
}) {
  const { frame } = props
  const scroller = useRef<HTMLDivElement>(null)
  const board = useRef<HTMLDivElement>(null)
  const headStrip = useRef<HTMLDivElement>(null)
  const fitted = useFitHeight(board, true)
  const contentWidth = frame.months.length * frame.column_px
  const index = props.month === null ? -1 : frame.months.indexOf(props.month)

  // 시작 위치 — 앵커(공정 · 달)가 바뀐 때만. 같은 앵커로 다시 보이면 적어 둔 위치로.
  useLayoutEffect(() => {
    const element = scroller.current
    if (!element) return
    const held = readScreenValue<{ anchor: string; left: number } | null>(SCREEN, 'canvas.scroll', null)
    const left = held && held.anchor === props.anchor ? held.left : fitScroll(props.anchorPx, props.anchorIndex ?? -1, frame.column_px, element.clientWidth)
    element.scrollLeft = left
    follow(headStrip.current, element.scrollLeft)
    if (!held || held.anchor !== props.anchor) writeScreenValue(SCREEN, 'canvas.scroll', { anchor: props.anchor, left })
  }, [props.anchor, props.anchorPx, props.anchorIndex, frame.column_px])

  const remember = useCallback(() => {
    const element = scroller.current
    if (!element) return
    follow(headStrip.current, element.scrollLeft)
    writeScreenValue(SCREEN, 'canvas.scroll', { anchor: props.anchor, left: element.scrollLeft })
  }, [props.anchor])

  const onPress = (press: ChartPress) => {
    const month = props.pressedMonth(press)
    props.onMonth(month)
  }

  return (
    <div
      ref={board}
      className="pcd-canvas"
      data-key="process_detail_canvas_frame"
      style={{ ['--pcd-label-px' as string]: `${frame.label_px}px`, ['--pcd-narrow-label-px' as string]: `${frame.narrow_label_px}px`, ...(fitted !== null ? { maxHeight: fitted } : {}) }}
    >
      {frame.head ? <StuckHead frame={frame} head={frame.head} index={index} strip={headStrip} onMonth={props.onMonth} /> : null}
      <div className="pcd-canvas-labels" data-key="process_detail_label_canvas" style={{ paddingTop: frame.scrollbar_px }}>
        <PlotlyFigure figure={props.labels} label="공정 Capa 상세 줄 이름" className="pcd-label-figure" />
      </div>
      <div className="pcd-canvas-months" data-key="process_detail_month_region">
        <HScrollbar target={scroller} height={frame.scrollbar_px} dataKey="process_detail_scrollbar" />
        <div className="pcd-month-scroll capa-hscroll-target" ref={scroller} onScroll={remember} data-key="process_detail_canvas_scroll">
          <div className="pcd-month-content" style={{ width: contentWidth, height: frame.height }}>
            <PlotlyFigure figure={props.months} label="공정 Capa 상세 월 시트" onPress={onPress} className="pcd-month-figure" />
            {index >= 0 ? <SelectedMark frame={frame} index={index} /> : null}
          </div>
        </div>
      </div>
    </div>
  )
}
