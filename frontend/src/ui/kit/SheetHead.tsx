// Purpose: 월 시트의 붙는 머리 줄(규격 K4) — 그림 안 머리는 붙일 수 없어, 시트를 굴린 동안 같은 글(서버가 그림과 함께 낸 머리 값)로 막대 밑에 다시 세우는 줄과 그 가로 자리를 월 칸에 맞추는 손잡이.
// 바탕 · 글 · 선은 그림 머리에 구운 값(charts/figureHead)이라 붙는 순간 색이 바뀌지 않는다. 시트가 맨 위일 때는 숨고(스크롤 연동 CSS — 모르는 브라우저는 늘 숨어 그림
// 머리만) 그림 머리와 같은 글이라 읽기 도구에는 숨긴다. 칸 누름은 그림 머리 칸 누름과 같은 일이다(키보드 · 읽기 도구는 그 화면의 달 옮김 단추가 맡는다).
// 꼴 둘: 라벨 칸 + 달 칸이 한 줄(SheetHead) · 칸마다 따로 굴리는 시트의 한 칸 몫(SplitSheetHead — 생산 계획 환산).
import { useLayoutEffect, useRef, type CSSProperties, type ReactNode, type RefObject } from 'react'
import { useFigureHeadStyle } from '../../charts/figureHead.ts'
import { PERIOD_COLUMN_PX } from './periodWidths.ts'

/** 다시 세운 머리 줄의 달 칸 가로 자리 — 월 칸 가로 자리를 그대로 따른다. */
export function followStrip(strip: HTMLDivElement | null | undefined, left: number): void {
  if (strip) strip.style.transform = `translateX(${-left}px)`
}

/** 겉 — kit = 규격 겉. pcd · home 은 옮기는 동안만 쓰는 옛 겉(규격 ④ 에서 걷는다). */
export type SheetHeadLook = 'kit' | 'pcd' | 'home'
const ROOTS: Record<SheetHeadLook, string> = { kit: 'kit-sheet-head', pcd: 'pcd-stuck', home: 'capa-home-head' }

/** 달 칸 하나 — 글 · 아래끝 부족 띠 · 겹쳐 세울 표지(지금 보는 달) · 누름. */
export type SheetHeadCell = { text: string; shortage?: { height: number; color: string | undefined } | undefined; mark?: ReactNode; onPick?: (() => void) | undefined }

export function SheetHead(props: {
  look?: SheetHeadLook
  name: string
  label: string
  cells: readonly SheetHeadCell[]
  /** 달 칸 폭 · 머리 높이 · 달 글 크기(px — 서버 값). */
  columnPx: number
  height: number
  font: number
  /** 라벨 글 크기 · 들임 — 없으면 달 글과 같은 크기 · 가운데. */
  labelFont?: number | undefined
  inset?: number | undefined
  /** 막대 높이 — 머리 줄이 설 자리를 그만큼 내린다. */
  barPx: number
  strip: RefObject<HTMLDivElement | null>
  /** 달 칸 줄 안 맨 끝에 겹칠 것 — 가로 자리는 월 칸을 따른다. */
  children?: ReactNode
}) {
  const { strip } = props
  const look = props.look ?? 'kit'
  const root = ROOTS[look]
  const colors = useFigureHeadStyle()
  // HOME 은 칸마다 높이를 쥐고(줄 높이가 그것으로 정해짐) 나머지는 줄이 쥔다. 판 안에서 굴리는 시트(공정 Capa 상세)는 붙는 자리(top)가 막대 높이다 — 화면 칸
  // 굴림에 붙는 시트는 CSS 가 쥔다.
  const each = look === 'home'
  const row: CSSProperties = { ...colors, ...(each ? {} : { height: props.height }), marginTop: props.barPx, ...(look === 'pcd' ? { top: props.barPx } : {}) }
  return (
    <div className={root} aria-hidden="true" data-key={props.name} style={row}>
      <div className={`${root}-label`} style={each ? { height: props.height, fontSize: props.font } : { fontSize: props.labelFont ?? props.font, paddingLeft: props.inset }}>
        {props.label}
      </div>
      <div className={`${root}-months`}>
        <div ref={strip} className={`${root}-strip`} style={{ width: props.cells.length * props.columnPx }}>
          {props.cells.map((cell, at) => {
            const style: CSSProperties = each ? { height: props.height, fontSize: props.font, width: props.columnPx } : { width: props.columnPx, fontSize: props.font }
            return (
              // oxlint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions -- 읽기 도구에 숨긴 겹친 줄(aria-hidden)의 마우스 몫 — 키보드 · 읽기 도구의 달 옮김은 그 화면 단추가 맡는다
              <div key={`${cell.text}-${at}`} className={`${root}-cell`} style={style} data-shortage={cell.shortage ? true : undefined} onClick={cell.onPick}>
                {cell.text}
                {cell.shortage ? <span className={`${root}-shortage`} style={{ height: cell.shortage.height, background: cell.shortage.color }} /> : null}
                {cell.mark}
              </div>
            )
          })}
          {props.children}
        </div>
      </div>
    </div>
  )
}

/** 칸마다 따로 굴리는 시트의 머리 줄 한 칸 몫(분류 칸 · 달 칸) — 글 · 높이 · 글 크기는 그림 머리와 같은 서버 값. 분류 칸은 그림처럼 칸 폭 비율(`widths`)로 서고 바닥
 *  폭(`floor`) 아래로는 줄지 않는다, 달 칸은 100px 씩. 굵은 선(`strong`)은 분기가 바뀌는 달 앞. */
export function SplitSheetHead(props: {
  side: 'labels' | 'months'
  name: string
  cells: readonly string[]
  widths?: readonly number[] | undefined
  floor?: number | undefined
  width?: number | undefined
  strong?: readonly number[] | undefined
  height: number
  font: number
  /** 표 위끝에서 글 기준선까지(px) — 그림 머리 글자와 같은 셈. 없으면 칸 가운데 글. */
  baseline?: number | undefined
  strip: RefObject<HTMLDivElement | null>
}) {
  const { cells, strip: stripRef, baseline } = props
  const strong = new Set(props.strong ?? [])
  const strip: CSSProperties = props.widths
    ? { gridTemplateColumns: props.widths.map((width) => `${width}fr`).join(' '), minWidth: props.floor }
    : { gridTemplateColumns: `repeat(${cells.length}, ${PERIOD_COLUMN_PX}px)`, width: props.width }
  // 기준선 글의 그림은 머리 줄 위끝(표 위끝)부터 잡는다 — 칸 위끝은 그린 위 테두리만큼 아래라(테두리 1.8px 는 화면 화소에 맞춰 그려진다) 그
  // 거리를 재어 적는다. 숨은 탭에서 처음 선 줄은 잴 수 없어(크기 0) 보일 때 다시 잰다.
  const box = useRef<HTMLDivElement>(null)
  const colors = useFigureHeadStyle()
  useLayoutEffect(() => {
    const element = box.current
    const row = stripRef.current
    if (baseline === undefined || !element || !row) return
    const measure = () => {
      const outer = element.getBoundingClientRect()
      if (outer.height > 0) element.style.setProperty('--capa-split-head-inset', `${row.getBoundingClientRect().top - outer.top}px`)
    }
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    return () => observer.disconnect()
  }, [baseline, stripRef])
  return (
    <div ref={box} className="capa-split-head" data-side={props.side} aria-hidden="true" data-key={props.name} style={{ ...colors, height: props.height, fontSize: props.font }}>
      <div ref={stripRef} className="capa-split-head-strip" style={strip}>
        {cells.map((text, index) => (
          <div key={`${text}-${index}`} className="capa-split-head-cell" data-strong={strong.has(index) || undefined}>
            {baseline === undefined ? (
              text
            ) : (
              // 글은 그림 머리 글자와 같은 기준선에 놓는다 — 가운데 맞춤은 글꼴 어센트를 따라 그림 머리 글보다 2 ~ 3px 위에 섰다.
              <svg className="capa-split-head-text" height={props.height} aria-hidden="true">
                <text x="50%" y={baseline} textAnchor="middle">
                  {text}
                </text>
              </svg>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
