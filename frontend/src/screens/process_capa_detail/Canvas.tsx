// Purpose: 결합 월 캔버스 — 공용 월 시트 틀(ui/kit/MonthSheetFrame 옛 겉 pcd)에 지금 HOME 틀 그대로, 판 안을 세로로 굴리면 손수 가로 막대와 달 머리 줄(서버 글로 다시 세운 줄)이 판 위에 붙는다.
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
import { useCallback, useLayoutEffect, useRef } from 'react'
import type { ChartPress } from '../../charts/index.ts'
import type { FigurePayload } from '../../charts/types.ts'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { useFitHeight } from '../../ui/fitHeight.ts'
import { FigureFrame } from '../../ui/kit/FigureFrame.tsx'
import { MonthSheetFrame, SelectedMonth } from '../../ui/kit/MonthSheetFrame.tsx'
import { followStrip, SheetHead } from '../../ui/kit/SheetHead.tsx'
import type { Frame } from './api.ts'
import { fitScroll, SCREEN } from './state.ts'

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
    followStrip(headStrip.current, element.scrollLeft)
    if (!held || held.anchor !== props.anchor) writeScreenValue(SCREEN, 'canvas.scroll', { anchor: props.anchor, left })
  }, [props.anchor, props.anchorPx, props.anchorIndex, frame.column_px])

  const remember = useCallback(() => {
    const element = scroller.current
    if (!element) return
    followStrip(headStrip.current, element.scrollLeft)
    writeScreenValue(SCREEN, 'canvas.scroll', { anchor: props.anchor, left: element.scrollLeft })
  }, [props.anchor])

  const onPress = (press: ChartPress) => {
    const month = props.pressedMonth(press)
    props.onMonth(month)
  }

  const selected = {
    columnPx: frame.column_px,
    headerPx: frame.header_height,
    widths: { border: frame.border_px, underline: frame.underline_px, outer: frame.outer_px },
    colors: frame.colors,
  }
  const { head } = frame
  const shortage = new Set(head?.shortage ?? [])
  return (
    <MonthSheetFrame
      look="pcd"
      rootRef={board}
      names={{ root: 'process_detail_canvas_frame', labels: 'process_detail_label_canvas', months: 'process_detail_month_region', bar: 'process_detail_scrollbar', scroll: 'process_detail_canvas_scroll' }}
      labelWidth={frame.label_px}
      narrowLabelWidth={frame.narrow_label_px}
      barPx={frame.scrollbar_px}
      style={fitted !== null ? { maxHeight: fitted } : undefined}
      width={contentWidth}
      height={frame.height}
      scroller={scroller}
      onScroll={remember}
      head={
        head ? (
          // 판을 굴린 동안 막대 밑에 다시 세우는 머리 줄(라벨 칸 「구분 · 공정」 + 달 칸) — 부족 달은 머리 아래끝 띠, 지금 보는 달은 겹친 표지의 머리 몫을 같은
          // 자리에 그린다. 달 칸 누름은 그림 머리 달 칸 누름과 같다(그 달 고르기 · 산출 근거 열기 — 붙은 동안 그림 머리를 덮어도 누름이 이어진다).
          <SheetHead
            look="pcd"
            name="process_detail_stuck_head"
            label={head.label}
            labelFont={head.label_font}
            inset={head.inset}
            columnPx={frame.column_px}
            height={frame.header_height}
            font={head.font}
            barPx={frame.scrollbar_px}
            strip={headStrip}
            cells={head.months.map((text, at) => ({
              text,
              shortage: shortage.has(at) ? { height: head.strip_px, color: frame.colors.shortage } : undefined,
              mark: at === index ? <SelectedMonth {...selected} part="head" className="pcd-stuck-selected" index={at} height={frame.header_height} /> : null,
              onPick: () => {
                const picked = frame.months[at]
                if (picked !== undefined) props.onMonth(picked)
              },
            }))}
          />
        ) : null
      }
      labels={<FigureFrame figure={props.labels} label="공정 Capa 상세 줄 이름" className="pcd-label-figure" />}
      months={
        <>
          <FigureFrame figure={props.months} label="공정 Capa 상세 월 시트" onPress={onPress} className="pcd-month-figure" />
          {index >= 0 ? (
            <SelectedMonth {...selected} className="pcd-selected-mark" name="process_detail_selected_month" index={index} last={index === frame.months.length - 1} height={frame.height} />
          ) : null}
        </>
      }
    />
  )
}
