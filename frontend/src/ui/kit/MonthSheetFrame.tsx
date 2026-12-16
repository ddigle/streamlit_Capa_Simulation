// Purpose: 공용 월 시트 틀(규격 K4) — 왼쪽에 머무는 라벨 그림 칸 + 가로로 굴리는 월 그림 칸 + 그 위 손수 가로 막대를 한 격자로 세우고, 붙는 머리 줄(SheetHead) · 지금 보는 달 표지 자리를 둔다.
// 그림은 부르는 쪽이 그림 틀(FigureFrame)로 준다 — 이 부품은 칸 · 막대 · 굴림 상자만 쥔다. 라벨 칸 폭은 px 로 못박고 좁은 창(640 이하)에는 좁은 폭을, 월 칸은 나머지를
// 가진다. 가로 자리를 기억하거나(공정 Capa 상세 — 앵커) 두 상자를 잇는 일은 그 화면이 상자 ref · onScroll 로 한다.
// look 은 옮기는 동안만 쓰는 옛 겉 이름이다 — 그 자리 지금 짜임 · 클래스를 그대로 그려 꼴 바뀜 0 으로 한 벌에 모으고, 겉 입힘(규격 ④)에서 'kit' 하나로
// 걷는다: pcd = 공정 Capa 상세, gap = Static 대비 일정, cs = 제약 시뮬레이션, split = 생산 계획 환산(라벨 칸도 제 막대로 민다). HOME 판은 그림 여덟과
// 구획 제목 띠 · 겹층이 한 격자라 이 틀을 쓰지 않는다(붙는 머리 줄과 그림 틀만 함께 쓴다 — 장부 `SHEETS_LEFT`).
import type { CSSProperties, ReactNode, RefObject, UIEventHandler } from 'react'
import { HScrollbar } from '../HScrollbar.tsx'
import '../pageHead.css'
import { LABEL_SCROLL_LABEL } from './periodWidths.ts'
import './figureFrame.css'

/** 겉 — kit = 규격 겉. 나머지는 옮기는 동안만 쓰는 옛 겉(규격 ④ 에서 걷는다). */
export type MonthSheetLook = 'kit' | LegacyMonthSheetLook
export type LegacyMonthSheetLook = 'pcd' | 'gap' | 'cs' | 'split'

type Skin = {
  root: string
  labels: string
  months: string
  scroll: string
  content?: string
  /** 라벨 칸 폭 · 좁은 창 라벨 칸 폭을 싣는 CSS 이름(없으면 격자를 부르는 쪽이 쥔다). */
  label?: string
  narrow?: string
  /** 막대가 화면 칸 굴림에 붙는다(세로 휠은 페이지로 넘김). */
  pageBar?: boolean
}
const SKINS: Record<MonthSheetLook, Skin> = {
  kit: { root: 'kit-sheet', labels: 'kit-sheet-labels', months: 'kit-sheet-months', scroll: 'kit-sheet-scroll capa-hscroll-target', content: 'kit-sheet-content', label: '--c-sheet-label', narrow: '--c-sheet-label-narrow', pageBar: true },
  pcd: { root: 'pcd-canvas', labels: 'pcd-canvas-labels', months: 'pcd-canvas-months', scroll: 'pcd-month-scroll capa-hscroll-target', content: 'pcd-month-content', label: '--pcd-label-px', narrow: '--pcd-narrow-label-px' },
  gap: { root: 'eqg-canvas', labels: 'eqg-canvas-labels', months: 'eqg-canvas-months', scroll: 'eqg-month-scroll', label: '--eqg-label-px', narrow: '--eqg-narrow-label-px' },
  cs: { root: 'cs-sheet', labels: 'cs-sheet-labels', months: 'cs-sheet-months', scroll: 'cs-sheet-scroll', label: '--cs-label-width', narrow: '--cs-label-width-narrow' },
  split: { root: 'capa-split-table', labels: 'capa-split-labels', months: 'capa-split-months', scroll: 'capa-split-mscroll capa-hscroll-target', label: '--capa-split-label', pageBar: true },
}
/** 옛 겉 이름 목록(그물이 읽는다) — 겉 입힘(규격 ④)이 끝나면 'kit' 하나만 남는다. */
export const MONTH_SHEET_LOOKS = Object.keys(SKINS) as MonthSheetLook[]

/** 자리 이름(data-key) — 준 것만 단다. */
export type MonthSheetNames = { root?: string; labels?: string; labelsBar?: string; labelsScroll?: string; months?: string; bar?: string; scroll?: string }

export type MonthSheetFrameProps = {
  /** 라벨 그림(들) · 월 그림(들)과 그 위 겹층. */
  labels: ReactNode
  months: ReactNode
  /** 월 그림 폭(px — 달 수 × 칸 폭) · 높이(그림이 오기 전부터 자리를 지킬 때). */
  width: number
  height?: number | undefined
  /** 라벨 칸 폭 — px, 또는 좁은 본문에서 줄어드는 식(periodWidths.labelColumnCss). */
  labelWidth?: number | string | undefined
  narrowLabelWidth?: number | undefined
  /** 막대 높이(px) — 라벨 칸 위를 그만큼 비워 두 그림 첫 줄을 맞춘다. 주지 않으면 공용 막대 높이이고 비움은 겉 CSS 가 쥔다. */
  barPx?: number | undefined
  /** 공용 가로 막대 대신 설 막대 — 브라우저 막대를 얹은 Static 대비 일정만. */
  bar?: ReactNode
  scroller?: RefObject<HTMLDivElement | null> | undefined
  onScroll?: UIEventHandler<HTMLDivElement> | undefined
  /** 시트를 굴리면 붙는 머리 줄(SheetHead) — 뿌리 맨 앞에 겹친다. */
  head?: ReactNode
  /** 라벨 칸도 따로 굴리는 시트 — 그 칸 바닥 폭 · 상자 · 칸마다 붙는 머리 줄. */
  labelsPane?: { floor: number; scroller: RefObject<HTMLDivElement | null>; onScroll?: UIEventHandler<HTMLDivElement>; head?: ReactNode } | undefined
  monthsHead?: ReactNode
  names?: MonthSheetNames
  rootRef?: RefObject<HTMLDivElement | null> | undefined
  /** 뿌리에 더할 꼴(판 높이 맞춤 등). */
  style?: CSSProperties | undefined
  look?: MonthSheetLook
}

const px = (value: number | string | undefined) => (typeof value === 'number' ? `${value}px` : value)

export function MonthSheetFrame(props: MonthSheetFrameProps) {
  const skin = SKINS[props.look ?? 'kit']
  const { names = {}, labelsPane: pane, barPx, scroller, rootRef } = props
  const paneScroller = pane?.scroller
  const bar = { ...(barPx === undefined ? {} : { height: barPx }), ...(skin.pageBar ? { className: 'capa-pagehead-bar', passVertical: true } : {}) }
  const style: CSSProperties = {
    ...(skin.label && props.labelWidth !== undefined ? { [skin.label]: px(props.labelWidth) } : {}),
    ...(skin.narrow && props.narrowLabelWidth !== undefined ? { [skin.narrow]: px(props.narrowLabelWidth) } : {}),
    ...props.style,
  }
  return (
    <div ref={rootRef} className={skin.root} data-key={names.root} style={style}>
      {props.head}
      <div className={skin.labels} data-key={names.labels} style={barPx === undefined || pane ? undefined : { paddingTop: barPx }}>
        {pane && paneScroller ? (
          <>
            <HScrollbar target={paneScroller} label={LABEL_SCROLL_LABEL} {...bar} {...(names.labelsBar ? { dataKey: names.labelsBar } : {})} />
            {pane.head}
            <div className="capa-split-lscroll capa-hscroll-target" ref={paneScroller} data-key={names.labelsScroll} onScroll={pane.onScroll}>
              <div style={{ minWidth: pane.floor }}>{props.labels}</div>
            </div>
          </>
        ) : (
          props.labels
        )}
      </div>
      <div className={skin.months} data-key={names.months}>
        {props.bar ?? (scroller ? <HScrollbar target={scroller} {...bar} {...(names.bar ? { dataKey: names.bar } : {})} /> : null)}
        {props.monthsHead}
        <div className={skin.scroll} ref={scroller} data-key={names.scroll} onScroll={props.onScroll}>
          <div className={skin.content} style={{ width: props.width, ...(props.height === undefined ? {} : { height: props.height }) }}>
            {props.months}
          </div>
        </div>
      </div>
    </div>
  )
}

/** 지금 보는 달 표지 — 그림에 굽지 않고 월 그림 위에 겹친다(열 테두리 · 머리 밑줄 · 그 위 바깥 테두리). 굵기 · 색은 서버 값. `part` 가 head 면 붙는 머리 줄 칸 위의 머리 몫만. */
export function SelectedMonth(props: {
  index: number
  last?: boolean
  columnPx: number
  height: number
  headerPx: number
  widths: { border: number; underline: number; outer: number }
  colors: { accent: string; strong: string }
  part?: 'sheet' | 'head'
  className?: string
  name?: string | undefined
}) {
  const { index, columnPx: width, height, headerPx, widths, colors } = props
  const line = headerPx - 8
  const head = props.part === 'head'
  return (
    <svg className={props.className ?? 'kit-sheet-selected'} data-key={props.name} width={width} height={height} style={head ? undefined : { left: index * width }} aria-hidden="true">
      <path d={head ? `M1,${height}V1H${width - 1}V${height}` : `M1,1H${width - 1}V${height - 1}H1Z`} fill="none" stroke={colors.accent} strokeWidth={widths.border} />
      <path d={`M${width * 0.24},${line}H${width * 0.76}`} stroke={colors.accent} strokeWidth={widths.underline} />
      <path d={head ? `M0,0H${width}` : `M0,0H${width}M0,${height}H${width}`} stroke={colors.strong} strokeWidth={widths.outer} />
      {!head && props.last ? <path d={`M${width},0V${height}`} stroke={colors.strong} strokeWidth={widths.outer} /> : null}
    </svg>
  )
}
