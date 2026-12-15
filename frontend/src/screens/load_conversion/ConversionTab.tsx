// Purpose: 환산 탭 — 사이드바 「환산 조건」 카드(소요기준 · 집계 기준 · 상세 · EDP)와 표 머리(「환산」 · 단위 글 · CSV) · 월 표 그림 쌍 (분류 칸 고정 + 월 칸 가로 스크롤 — 지금 render_split_scroll_table 꼴), 표를 내리면 두 칸 손잡이와 머리 줄(서버 글로 다시 세운 줄)이 탭 줄 밑에 붙는다.
// 그림 · 글은 서버가 짓는다(결정 4). 상태 알림 ST-05 는
// 알림창으로 간다(자리에는 그리지 않음 — D2 (나)). 카드는 이 탭이 열렸을 때만 선다(지금 「환산 탭이 열렸을 때만」).
// 보는 화면이라 페이지째 구르되(보드 답 MA-FIT 줄 7 가 · UI-DAT-13 가칭), 두 칸 손잡이는 붙박이 줄로(세로 휠은 페이지로), 머리 줄은 그림 안이라 붙일 수 없어
// 서버가 함께 낸 같은 글(table.layout head)로 칸마다 다시 세워 손잡이 밑에 붙인다 — 표가 제자리일 때는 숨어 그림 머리가 보이고, 표 위끝이
// 화면 칸 위끝을 지나는 동안만 보인다(HOME 달 머리 줄과 같은 길). 그 줄의 가로 자리는 그 칸 가로 자리를 따른다. 읽기 도구에는 숨긴다.
import { useEffect, useLayoutEffect, useRef, type CSSProperties, type RefObject } from 'react'
import type { AlertNote, Conditions } from '../../api/types.ts'
import { PlotlyFigure } from '../../charts/PlotlyFigure.tsx'
import { useFigureHeadStyle } from '../../charts/figureHead.ts'
import { useDocumentTheme } from '../../charts/theme.ts'
import type { FigurePayload } from '../../charts/types.ts'
import { SidebarCard } from '../../shell/slots.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { TOKENS } from '../../tokens/gen/tokens.ts'
import { HScrollbar } from '../../ui/HScrollbar.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { LABEL_SCROLL_LABEL, labelColumnCss } from '../calculation_result/MonthTable.tsx'
import { csvHref, SCREEN, useConversion, type Choice, type Period, type ScreenTexts, type WsSummary } from './api.ts'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { Help } from '../../ui/Tip.tsx'
import { staleMark, useReadingNote } from '../../ui/stale.ts'
import '../../ui/pageHead.css'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'

const MONTH_PX = TOKENS.constants.MONTH_COLUMN_WIDTH_PX

type Card = {
  items: string[]
  icon: string
  basis: { label: string; options: string[]; value: string }
  aggregation: { label: string; options: { value: string; label: string }[]; value: string; locked: boolean; help: string }
  detail: { label: string; value: boolean }
  edp: { label: string; value: boolean }
}

type Heading = { items: string[]; help: string | null; csv: string }
/** 다시 세우는 머리 줄 — 분류 · 달 머리 글(그림 머리와 같은 글), 분기가 바뀌는 달 자리(굵은 선), 높이 · 글 크기(px), 글 기준선(표 위끝에서
 *  px — 그림 머리 글자와 같은 셈, 없으면 칸 가운데). 옛 응답은 없다. */
export type SplitHead = { labels: string[]; months: string[]; strong: number[]; height: number; font: number; baseline?: number }
export type Layout = { widths: number[]; floor_px: number; month_count: number; head?: SplitHead }

/** 다시 세운 머리 줄의 가로 자리 — 그 칸 가로 자리를 그대로 따른다. */
function follow(strip: HTMLDivElement | null, left: number): void {
  if (strip) strip.style.transform = `translateX(${-left}px)`
}

/** 표를 내린 동안 손잡이 밑에 다시 세우는 머리 줄 한 칸 몫(분류 칸 · 달 칸) — 글 · 높이 · 글 크기는 그림 머리와 같은 서버 값. 분류 칸은
 *  그림처럼 칸 폭 비율로 서고 바닥 폭 아래로는 줄지 않는다, 달 칸은 100px 씩. 굵은 선은 분기가 바뀌는 달 앞. */
function StuckHead(props: {
  head: SplitHead
  cells: string[]
  widths?: number[] | undefined
  floor?: number | undefined
  width?: number | undefined
  strong?: number[] | undefined
  strip: RefObject<HTMLDivElement | null>
  side: 'labels' | 'months'
}) {
  const { head, cells, strip: stripRef } = props
  const strong = new Set(props.strong ?? [])
  const strip: CSSProperties = props.widths
    ? { gridTemplateColumns: props.widths.map((width) => `${width}fr`).join(' '), minWidth: props.floor }
    : { gridTemplateColumns: `repeat(${cells.length}, ${MONTH_PX}px)`, width: props.width }
  // 기준선 글의 그림은 머리 줄 위끝(표 위끝)부터 잡는다 — 칸 위끝은 그린 위 테두리만큼 아래라(테두리 1.8px 는 화면 화소에 맞춰 그려진다) 그
  // 거리를 재어 적는다. 숨은 탭에서 처음 선 줄은 잴 수 없어(크기 0) 보일 때 다시 잰다.
  const box = useRef<HTMLDivElement>(null)
  const baseline = head.baseline
  // 바탕 · 글 · 선은 그림 머리에 구운 값(charts/figureHead) — 붙는 순간 색이 바뀌지 않는다.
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
    <div
      ref={box}
      className="capa-split-head"
      data-side={props.side}
      aria-hidden="true"
      data-key={`conversion_volume_stuck_head_${props.side}`}
      style={{ ...colors, height: head.height, fontSize: head.font }}
    >
      <div ref={stripRef} className="capa-split-head-strip" style={strip}>
        {cells.map((text, index) => (
          <div key={`${text}-${index}`} className="capa-split-head-cell" data-strong={strong.has(index) || undefined}>
            {head.baseline === undefined ? (
              text
            ) : (
              // 글은 그림 머리 글자와 같은 기준선에 놓는다 — 가운데 맞춤은 글꼴 어센트를 따라 그림 머리 글보다 2 ~ 3px 위에 섰다.
              <svg className="capa-split-head-text" height={head.height} aria-hidden="true">
                <text x="50%" y={head.baseline} textAnchor="middle">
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

function block<T>(blocks: Record<string, unknown> | undefined, name: string): T | undefined {
  return blocks?.[`${SCREEN}/${name}`] as T | undefined
}

export function ConversionTab(props: { ws: WsSummary; period: Period; texts: ScreenTexts; visible: boolean }) {
  const { ws, period, texts, visible } = props
  // 그림 색은 서버가 굽는다 — 테마는 <html data-theme>(그림 바닥과 같은 값)이 키에 든다.
  const theme = useDocumentTheme()
  const [basis, setBasis] = useScreenValue(SCREEN, 'basis', 'PKG')
  const [aggregation, setAggregation] = useScreenValue(SCREEN, 'aggregation', 'total')
  const [detail, setDetail] = useScreenValue(SCREEN, 'detail', false)
  const [edp, setEdp] = useScreenValue(SCREEN, 'edp', false)
  const choice: Choice = { basis, aggregation, detail, edp }
  const view = useConversion(ws.ws, ws.epoch, period, choice, theme, visible)
  const blocks = view.data?.blocks

  // 계산에 쓴 조회 조건 줄 · 상태 알림을 껍데기에 알린다(보일 때만 — 숨은 탭은 세지 않는다).
  useEffect(() => {
    if (!visible || !blocks) return
    const conditions = block<Conditions>(blocks, 'conditions')
    if (conditions) appStore.getState().noteConditions(SCREEN, conditions)
    const notes = block<{ items: AlertNote[] }>(blocks, 'alerts')?.items ?? []
    alertsStore.getState().ingest(notes, { title: texts.title, href: SCREEN })
  }, [blocks, visible, texts.title])

  const card = block<Card>(blocks, 'card.conversion')
  const heading = block<Heading>(blocks, 'heading')
  const labels = block<FigurePayload>(blocks, 'table.labels')
  const months = block<FigurePayload>(blocks, 'table.months')
  const layout = block<Layout>(blocks, 'table.layout')
  const empty = block<{ items: string[] }>(blocks, 'table.empty')?.items[0]
  const error = block<{ code: string; message: string; mark: string | null; next: string | null; line: string | null }>(blocks, 'error')
  const excluded = block<{ label: string; name: string }>(blocks, 'excluded.csv')
  // 화면 탭 줄(부모)이 「환산」 을 다시 읽는 동안 천천히 흐리게 알린다 — 지금 앱은 환산 계산 동안 st.tabs 줄이 낡음(기본 흐림)이다.
  useReadingNote(SCREEN, visible ? staleMark(view) : undefined)

  return (
    // 다시 읽는 동안(조회기간 · 환산 조건 · 편집본 판을 바꿔 앞 표를 둔 채 받기) 앞 표를 0.3초 뒤 흐린다 — 지금 앱 낡음(ui/stale.ts).
    // 사이드바 「환산 조건」 카드는 포털이라 흐리지 않는다(지금 앱도 카드는 진함).
    <div className="capa-plan-conversion" aria-busy={view.isFetching || undefined} data-stale={staleMark(view)}>
      {card && visible ? (
        <SidebarCard screen={SCREEN} name="load_conversion" label={card.items[0] ?? texts.card} icon={card.icon}>
          <label className="capa-st-field">
            <span className="capa-st-label">{card.basis.label}</span>
            <select className="capa-st-select" value={basis} onChange={(event) => setBasis(event.target.value)} data-key="monthly_volume_basis">
              {card.basis.options.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>
          <div className="capa-st-field">
            {/* 알약 help ⓘ — 지금 st.segmented_control(help=) 의 Streamlit 풍선을 공용 풍선 부품으로(글 뒤 ⓘ · 잠긴 동안도 ⓘ 는 연다). */}
            <span className="capa-st-label">
              {card.aggregation.label}
              <Help text={card.aggregation.help} label={`${card.aggregation.label} 도움말`} />
            </span>
            <fieldset className="capa-st-segmented" aria-label={card.aggregation.label} data-key="monthly_volume_aggregation">
              {card.aggregation.options.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={aggregation === option.value}
                  disabled={card.aggregation.locked}
                  className="capa-st-segment"
                  onClick={() => setAggregation(option.value)}
                >
                  {option.label}
                </button>
              ))}
            </fieldset>
          </div>
          <div className="capa-st-row">
            <Toggle label={card.detail.label} checked={detail} onChange={setDetail} name="monthly_volume_detail" />
            <Toggle label={card.edp.label} checked={edp} onChange={setEdp} name="monthly_volume_edp" />
          </div>
        </SidebarCard>
      ) : null}
      {view.isError ? (
        <div className="capa-data-error" role="alert">
          {view.error instanceof Error ? view.error.message : ''}
        </div>
      ) : null}
      {error?.mark ? (
        // 자리에는 마크만 — 오류 글은 ST-20 알림으로만 간다(지금 render_data_error · place_html).
        <DataErrorMark code={error.code} text={error.mark} next={error.next} dataKey={null} />
      ) : null}
      {error?.line ? <EmptyLine look="line">{error.line}</EmptyLine> : null}
      {heading ? (
        <div className="capa-st-container capa-plan-table-box" data-key="conversion_table_box">
          <div className="capa-plan-heading">
            <div className="capa-plan-heading-text">
              <h3 className="capa-plan-heading-title">{heading.items[0]}</h3>
              {/* 부가 설명 글의 help ⓘ — 지금 st.caption(help=) 의 Streamlit 풍선(HOME 집계 기준)을 공용 풍선 부품으로. */}
              <span className="capa-st-caption">
                {heading.items[1]}
                <Help text={heading.help} label={`${heading.items[1] ?? ''} 도움말`} />
              </span>
            </div>
            <a className="capa-button" href={csvHref('conversion.csv', ws.ws, period, choice)} download={heading.csv} data-key="download_conversion_csv">
              <Icon name="download" />
              {texts.csv}
            </a>
          </div>
          {empty ? <p className="capa-st-caption">{empty}</p> : null}
          {labels && months && layout ? <SplitTable labels={labels} months={months} layout={layout} name={heading.items[0] ?? ''} /> : null}
        </div>
      ) : null}
      {excluded ? (
        <a className="capa-button" href={csvHref('excluded-plans.csv', ws.ws, period, choice)} download={excluded.name} data-key="download_excluded_plans_csv">
          <Icon name="download" />
          {excluded.label}
        </a>
      ) : null}
    </div>
  )
}

/** 분류 칸 · 달 칸 그림 쌍 — 칸마다 위 손수 가로 막대(지금 render_split_scroll_table 의 horizontal_scrollbar 둘). 분류 칸 폭은 px 로 못박되
 *  본문이 좁으면 같은 비율로 · 바닥 아래로는 달 칸 80px 를 남기고 분류 칸이 제 막대로 스크롤한다(지금 split_scroll_columns_style ·
 *  min_width_scroll_rules). 달 칸은 남는 폭 전부. 표를 내리면 막대와 다시 세운 머리 줄이 탭 줄 밑에 붙는다(머리 글이 온 응답만). */
export function SplitTable(props: { labels: FigurePayload | null; months: FigurePayload | null; layout: Layout; name: string }) {
  const { labels, months, layout, name } = props
  const labelBox = useRef<HTMLDivElement>(null)
  const monthBox = useRef<HTMLDivElement>(null)
  // 다시 세운 머리 줄 띠 — 칸 가로 자리를 따른다(손잡이 · 휠 · 표를 다시 받아 자리가 바뀜).
  const labelStrip = useRef<HTMLDivElement>(null)
  const monthStrip = useRef<HTMLDivElement>(null)
  const head = layout.head
  // 그릴 때마다(머리 줄이 새로 서거나 표를 다시 받음) 두 띠를 칸 가로 자리에 맞춘다 — 굴릴 때는 칸 굴림 알림이 맡는다.
  useLayoutEffect(() => {
    follow(labelStrip.current, labelBox.current?.scrollLeft ?? 0)
    follow(monthStrip.current, monthBox.current?.scrollLeft ?? 0)
  })
  return (
    <div className="capa-split-table" data-key="conversion_volume_table" style={{ ['--capa-split-label' as string]: labelColumnCss(layout.widths) }}>
      <div className="capa-split-labels" data-key="conversion_volume_table_label_canvas">
        <HScrollbar target={labelBox} label={LABEL_SCROLL_LABEL} dataKey="conversion_volume_table_label_scrollbar" className="capa-pagehead-bar" passVertical />
        {head ? <StuckHead head={head} cells={head.labels} widths={layout.widths} floor={layout.floor_px} strip={labelStrip} side="labels" /> : null}
        <div
          className="capa-split-lscroll capa-hscroll-target"
          ref={labelBox}
          data-key="conversion_volume_table_label_scroll"
          onScroll={(event) => follow(labelStrip.current, event.currentTarget.scrollLeft)}
        >
          <div style={{ minWidth: layout.floor_px }}>
            <PlotlyFigure figure={labels} label={`${name} · labels`} />
          </div>
        </div>
      </div>
      <div className="capa-split-months" data-key="conversion_volume_table_month_region">
        <HScrollbar target={monthBox} dataKey="conversion_volume_table_scrollbar" className="capa-pagehead-bar" passVertical />
        {head ? (
          <StuckHead head={head} cells={head.months} width={layout.month_count * MONTH_PX} strong={head.strong} strip={monthStrip} side="months" />
        ) : null}
        <div
          className="capa-split-mscroll capa-hscroll-target"
          ref={monthBox}
          data-key="conversion_volume_table_month_scroll"
          onScroll={(event) => follow(monthStrip.current, event.currentTarget.scrollLeft)}
        >
          <div style={{ width: layout.month_count * MONTH_PX }}>
            <PlotlyFigure figure={months} label={`${name} · months`} />
          </div>
        </div>
      </div>
    </div>
  )
}

function Toggle(props: { label: string; checked: boolean; onChange: (value: boolean) => void; name: string }) {
  return (
    <label className="capa-st-toggle" data-key={props.name}>
      <input type="checkbox" role="switch" aria-checked={props.checked} checked={props.checked} onChange={(event) => props.onChange(event.target.checked)} />
      <span className="capa-st-toggle-track" aria-hidden="true" />
      <span>{props.label}</span>
    </label>
  )
}
