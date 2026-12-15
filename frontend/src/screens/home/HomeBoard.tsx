// Purpose: 「Capa LOB 현황」 상자 — 제목 줄(제목 · 표 보기 · 판정 색 범례 · 요약 엑셀) + 두 칸 그림 틀(왼쪽 라벨 칸 고정 폭 · 오른쪽 월 칸 가로 스크롤 · 위에 얹은 스크롤바 · 열면 DB 계산 구간 첫 달이 왼쪽), 사이에 구획 제목 줄 셋(높이 못박음 — 한 줄이라도 빠지면 그 아래 행이 어긋난다, home_rendering.dashboard_title_row_style).
// 치수는 서버 덩이(home/layout — home_dimensions · tokens)에서 읽는다.
// 월 칸 그림 셋(LOB B/N · Top5 막대 · 주요공정 칸 · 상세 B/N 막대)을 누르면 그 공정 · 그 달로 공정 Capa 상세가 열린다.
// B/N Top 5 는 지금 앱과 같은 세운 막대(서버 그림 함수 하나 — 한 그림에 달이 가로로, 달 칸마다 막대 다섯)이고 막대마다 보이지 않는 단추를 얹어 Tab · Enter 로도 연다(그림 그릇은 고치지 않음).
// 판을 내리면 가로 손잡이 · 달 머리 줄 · 지금 구획 제목 띠가 탭 줄 밑에 붙는다(보드 답 D3-FIT 줄 1 · D3-BULK 줄 1 — 「Capa LOB 현황」 제목 줄은 굴러감).
// 달 머리 줄은 그림 안이라 붙일 수 없어, 판이 내려간 동안에만 같은 글(서버 layout.head)로 머리 줄을 위에 다시 세운다(그림 머리 위에 겹침 —
// 읽기 도구에는 숨김). 그 줄의 가로 자리는 월 칸 가로 자리를 따른다.
// 화면 자리(slots — HOME 차트 개선 갈래 짓개를 mergeSlots 로 이음)는 있을 때만 그림을 감싼다 — 없으면 DOM 이 자리 없는 판과 같다.
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type CSSProperties, type ReactNode, type RefObject } from 'react'
import { homeCellLink, PlotlyFigure, processDetailHref, useFigureHeadStyle, type ChartPoint, type ChartPress, type FigurePayload } from '../../charts/index.ts'
import { mayOpen } from '../../shell/navigate.ts'
import type { TableView } from '../../state/home.ts'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { Help as TipHelp, Tipped } from '../../ui/Tip.tsx'
import { thumbOf } from './monthScroll.ts'
import { filled } from './slots.tsx'
import { SCREEN, type BoardLayout, type BoardSlots, type Sections, type TableViewsBlock, type Top5Key } from './types.ts'
import './overlay.css'
import './board-frame.css'
import './legend.css'
import './follow.css'

const LEGEND: readonly [string, string][] = [
  ['var(--capa-status-secure)', '확보'],
  ['var(--capa-status-warning)', '경고'],
  ['var(--capa-status-shortage)', '부족'],
]
const SCROLL_KEY = 'board.scroll'

export function SectionTitle(props: { text: string; mark?: { caption: string; help: string } | null; band?: boolean; name: string; head?: ReactNode; children?: ReactNode }) {
  const title = (
    <h2 className="capa-home-title" title={props.text}>
      <span aria-hidden="true" className="capa-home-title-bar" />
      <span className="capa-home-title-text">{props.text}</span>
    </h2>
  )
  return (
    <div className="capa-home-title-row" data-band={props.band || undefined} data-key={props.name}>
      {/* 제목 곁 표 보기 단추 줄(views-11)은 제목과 한 묶음 — 넓은 창은 묶음 상자 없이(display: contents) 지금 줄 그대로, 좁은 창(640 이하)은
          묶음이 첫 줄(제목 + 단추 줄)이 되어 범례 · 요약 엑셀이 지금처럼 둘째 줄에 함께 선다(셋째 줄로 밀리지 않음). */}
      {props.head ? (
        <div className="capa-home-title-head">
          {title}
          {props.head}
        </div>
      ) : (
        title
      )}
      {props.mark ? (
        // 제목 줄 끝 회색 표지 — 지금 st.caption(mark, help=mark_help): 글 뒤 물음표 ⓘ 에 Streamlit 풍선(공용 풍선 부품).
        <span className="capa-home-title-mark">
          {props.mark.caption}
          <TipHelp text={props.mark.help} buttonClassName="capa-home-tip-mark capa-home-title-mark-icon" />
        </span>
      ) : null}
      {props.children}
    </div>
  )
}

/** 표 보기 「값 · 차이 · % 차이」(개편 views-11 · home-diff-view (나) — 표 위마다 따로, 지금 사이드바 GAP 토글 자리). 비교
 *  시나리오가 없으면 「차이 · % 차이」 를 잠그고 그 까닭을 단추 줄 풍선(지금 GAP 잠김 풍선 글)으로 보인다. 줄 높이는 제목 줄
 *  (title_line) 안이다 — 제목 줄 높이가 바뀌면 아래 행이 어긋난다. */
export function ViewSwitch(props: {
  block: TableViewsBlock
  value: TableView | null
  name: string
  label: string
  onChange: (view: TableView) => void
}) {
  const { block } = props
  const row = (
    <fieldset className="capa-segmented capa-home-view-switch" aria-label={props.label} data-key={props.name}>
      {block.options.map((option) => {
        const active = option.value === props.value
        return (
          <button
            key={option.value}
            type="button"
            className="capa-segment"
            aria-pressed={active}
            data-active={active || undefined}
            disabled={block.locked && option.value !== 'value'}
            onClick={() => props.onChange(option.value)}
          >
            {option.label}
          </button>
        )
      })}
    </fieldset>
  )
  if (!block.locked || !block.help) return row
  return (
    <Tipped text={block.help} className="capa-home-view-switch-tip" focusable>
      {row}
    </Tipped>
  )
}

/** B/N Top 5 막대마다 얹는 보이지 않는 단추 — 마우스는 그림이 받고(누름 길 그대로), Tab 이 닿으면 그 막대 칸(막대 · 값 · 공정명)에
 *  초점 테가 서고 Enter · Space 로 같은 공정 · 같은 달의 공정 Capa 상세를 연다(탭 상한이면 TAB-01 만 — openProcessDetail). */
function Top5Keys(props: { items: Top5Key[]; onOpen: (press: ChartPress) => void }) {
  return (
    <div className="capa-home-top5-keys" data-key="home_top5_keys">
      {props.items.map((item, index) => (
        <button
          key={`${item.left}-${item.top}-${index}`}
          type="button"
          className="capa-home-top5-key"
          aria-label={item.label}
          style={{ left: item.left, top: item.top, width: item.width, height: item.height }}
          onClick={() => props.onOpen({ points: [], link: homeCellLink(item.link) })}
        />
      ))}
    </div>
  )
}

/** 그림 자리(BoardSlots) — 자리가 있으면 그림과 자리를 한 감싸개에(겹층이 그 그림 상자를 기준으로 선다), 없으면 그림 그대로(DOM 이 자리 없는 판과 같다). */
function withSlot(figure: ReactNode, slot: ReactNode, name: string): ReactNode {
  return filled(slot) ? (
    <div className="capa-home-fig" data-fig={name}>
      {figure}
      {slot}
    </div>
  ) : (
    figure
  )
}

/** 판정 색의 뜻(경계 숫자는 적지 않는다 — 월별 기준이 다를 수 있다). */
export function StatusLegend() {
  return (
    <div className="capa-status-legend" data-key="home_status_legend">
      {LEGEND.map(([color, label]) => (
        <span key={label} className="capa-status-legend-item">
          <span className="capa-status-legend-chip" style={{ background: color }} />
          <span>{label}</span>
        </span>
      ))}
    </div>
  )
}

/** 공정 Capa 상세로 옮긴다 — 주소를 바꾸고 바깥 틀의 뒤로 · 앞으로 처리기를 그대로 탄다. 탭 상한은 옮기기 **전에** 본다(지금
 *  page_tabs — 상한이면 TAB-01 만 내고 주소를 쌓지 않는다, 브라우저 기록이 그 화면에 갇히지 않게). 누른 칸의 나머지 값(확보율 · 가용 ·
 *  소요 · 보정) · 그때 토글 셋 · 누른 그림(구획 — 지금 open_clicked_home_cell 의 section)은 라우터 상태로 넘긴다. */
/** 누른 그림 — 공정 Capa 상세 서버가 출처 띠 구획 이름(HOME_LOB_SECTION 등)으로 읽는다(h_section). */
export type HomeSection = 'lob' | 'key_process' | 'bottleneck'

export function openProcessDetail(press: ChartPress, toggles: Record<string, boolean>, section: HomeSection): void {
  if (!press.link) return
  if (!mayOpen('process_capa_detail')) return
  const href = processDetailHref(press.link)
  window.history.pushState({ homeCell: press.link, homeToggles: toggles, homeSection: section, from: 'home' }, '', href)
  window.dispatchEvent(new PopStateEvent('popstate', { state: window.history.state }))
}

/** 판을 내렸을 때 위에 다시 세우는 달 머리 줄의 가로 자리 — 월 칸 가로 자리를 그대로 따른다. */
function follow(strip: HTMLDivElement | null | undefined, left: number): void {
  if (strip) strip.style.transform = `translateX(${-left}px)`
}

/** 월 칸 위에 얹은 가로 스크롤바(지금 horizontal_scrollbar — 대상 상자 scrollLeft 를 잡는 얇은 손잡이). 손잡이를 끌거나 길을 누르면
 *  월 칸이 따라가고, 월 칸을 (터치 · 휠로) 옮기면 손잡이가 따라간다. 판을 내리면 손잡이는 위에 붙는다. */
function MonthScroller(props: {
  layout: BoardLayout
  width: number
  leading: number
  head?: RefObject<HTMLDivElement | null>
  /** 월 칸 전체 높이 겹층(BoardSlots.canvas) · 손잡이 줄 오른쪽 끝(BoardSlots.scrollEnd) · 그 끝 자리 폭(손잡이 길이 비움). */
  canvas?: ReactNode
  end?: ReactNode
  reserve?: number | undefined
  children: ReactNode
}) {
  const canvas = useRef<HTMLDivElement>(null)
  const track = useRef<HTMLDivElement>(null)
  const [thumb, setThumb] = useState({ left: 0, width: 0 })
  const reserve = props.reserve ?? 0
  const measure = useCallback(() => {
    const box = canvas.current
    const rail = track.current
    if (!box || !rail) return
    const next = thumbOf({ visible: box.clientWidth, total: box.scrollWidth, left: box.scrollLeft }, rail.clientWidth, reserve)
    setThumb((before) => (before.left === next.left && before.width === next.width ? before : next))
  }, [reserve])
  // 처음 위치는 과거 칸 수 × 칸 폭(지금 initial_offset_px). 탭을 다녀오면 옮겨 둔 자리 그대로.
  useLayoutEffect(() => {
    if (props.width <= 0 || !canvas.current) return
    const start = readScreenValue<number | null>(SCREEN, SCROLL_KEY, null) ?? props.leading * props.layout.month_width
    canvas.current.scrollLeft = start
    follow(props.head?.current, canvas.current.scrollLeft)
    measure()
  }, [props.leading, props.layout.month_width, props.width, props.head, measure])
  useEffect(() => {
    const box = canvas.current
    if (!box) return
    const observer = new ResizeObserver(() => measure())
    observer.observe(box)
    return () => observer.disconnect()
  }, [measure])
  const moveTo = (clientX: number, grab: number) => {
    const box = canvas.current
    const rail = track.current
    if (!box || !rail) return
    const room = rail.clientWidth - reserve - thumb.width
    if (room <= 0) return
    const ratio = Math.min(1, Math.max(0, (clientX - rail.getBoundingClientRect().left - grab) / room))
    box.scrollLeft = ratio * (box.scrollWidth - box.clientWidth)
  }
  return (
    <div className="capa-home-month-region" data-key="production_lob_month_region">
      <div
        ref={track}
        className="capa-home-scrollbar"
        data-key="production_lob_custom_scrollbar"
        style={{ height: props.layout.scrollbar }}
        onPointerDown={(event) => {
          if (event.target !== event.currentTarget) return
          moveTo(event.clientX, thumb.width / 2)
        }}
      >
        {thumb.width > 0 ? (
          <div
            className="capa-home-scrollbar-thumb"
            style={{ width: thumb.width, transform: `translateX(${thumb.left}px)` }}
            onPointerDown={(event) => {
              const grab = event.clientX - event.currentTarget.getBoundingClientRect().left
              event.currentTarget.setPointerCapture(event.pointerId)
              const move = (next: PointerEvent) => moveTo(next.clientX, grab)
              const up = () => {
                window.removeEventListener('pointermove', move)
                window.removeEventListener('pointerup', up)
              }
              window.addEventListener('pointermove', move)
              window.addEventListener('pointerup', up)
            }}
          />
        ) : null}
        {props.end}
      </div>
      <div
        ref={canvas}
        className="capa-home-month-scroll"
        data-key="production_lob_month_scroll"
        onScroll={(event) => {
          writeScreenValue(SCREEN, SCROLL_KEY, event.currentTarget.scrollLeft)
          follow(props.head?.current, event.currentTarget.scrollLeft)
          measure()
        }}
      >
        <div className="capa-home-month-canvas" style={{ width: props.width }}>
          {props.children}
          {props.canvas}
        </div>
      </div>
    </div>
  )
}

/** 판을 내린 동안 탭 줄 밑(손잡이 밑)에 다시 세우는 달 머리 줄 — 글 · 높이 · 글 크기는 그림 머리 줄과 같은 서버 값(layout.head). 판이
 *  제자리일 때는 숨어 그림 머리가 보이고, 판이 위로 지나가는 동안만 보인다(home.css 스크롤 연동). 그림 머리와 같은 글이라 읽기 도구에는 숨긴다.
 *  extra 는 달 칸 strip 안 맨 끝 자리(BoardSlots.head — 이번 달 줄)다. */
function StuckHead(props: { layout: BoardLayout; head: NonNullable<BoardLayout['head']>; months: string[]; width: number; strip: RefObject<HTMLDivElement | null>; extra?: ReactNode }) {
  const { layout, head, months, width, strip } = props
  const cell: CSSProperties = { height: head.height, fontSize: head.font }
  // 바탕 · 글 · 선은 그림 머리에 구운 값(charts/figureHead) — 붙는 순간 색이 바뀌지 않는다.
  const colors = useFigureHeadStyle()
  return (
    <div className="capa-home-head" aria-hidden="true" data-key="home_lob_stuck_head" style={{ ...colors, marginTop: layout.scrollbar }}>
      <div className="capa-home-head-label" style={cell}>
        {head.label}
      </div>
      <div className="capa-home-head-months">
        <div ref={strip} className="capa-home-head-strip" style={{ width }}>
          {months.map((month, index) => (
            <div key={`${month}-${index}`} className="capa-home-head-cell" style={{ ...cell, width: layout.month_width }}>
              {month}
            </div>
          ))}
          {props.extra}
        </div>
      </div>
    </div>
  )
}

export type BoardFigures = {
  lobLabels?: FigurePayload | undefined
  lobMonths?: FigurePayload | undefined
  planLabels?: FigurePayload | undefined
  planMonths?: FigurePayload | undefined
  keyLabels?: FigurePayload | undefined
  keyMonths?: FigurePayload | undefined
  bnLabels?: FigurePayload | undefined
  bnMonths?: FigurePayload | undefined
}

export function HomeBoard(props: {
  layout: BoardLayout
  sections: Sections
  monthLabels: string[]
  leadingPast: number
  figures: BoardFigures
  toggles: Record<string, boolean>
  sheet: ReactNode
  /** B/N Top 5 막대의 키보드 자리 · 이동 정보(api/home_view top5.keys). */
  top5Keys?: Top5Key[] | undefined
  /** 거른 결과가 빈 계획 세부수량 — 표 자리(머리 아래 빈 줄)에 얹는 빈 결과 한 줄(개편 views-12 · UI-STA-03). */
  planEmpty?: { items: string[]; top: number; height: number } | undefined
  /** 표 보기 덩이와 고른 값 — 없으면(옛 응답) 단추 줄을 세우지 않는다. */
  views?: { block: TableViewsBlock; lob: TableView; plan: TableView; onChange: (table: 'lob' | 'plan', view: TableView) => void } | undefined
  /** 화면 자리(HOME 차트 개선 — slots.mergeSlots). 없거나 비면 판은 지금 그대로. */
  slots?: BoardSlots | undefined
}) {
  const { layout, sections, figures } = props
  const headStrip = useRef<HTMLDivElement>(null)
  const width = props.monthLabels.length * layout.month_width
  const band: CSSProperties = { height: layout.title_band }
  const press = (section: HomeSection) => (event: ChartPress) => openProcessDetail(event, props.toggles, section)
  const slots = props.slots ?? {}
  const fold = slots.bnFold
  const lobMonths = <PlotlyFigure figure={figures.lobMonths ?? null} label={`${sections.lob} 월`} onPress={press('lob')} />
  const bnLabels = withSlot(<PlotlyFigure figure={figures.bnLabels ?? null} label={`${sections.bottleneck} 라벨`} />, slots.bnLabel, 'bn-label')
  const bnMonths = withSlot(
    <PlotlyFigure figure={figures.bnMonths ?? null} label={`${sections.bottleneck} 월`} onPress={press('bottleneck')} {...slots.bnHover} />,
    slots.bnMonths,
    'bn',
  )
  // 접기 감싸개가 접은 꼴 짝 덩이를 같은 이름 · 누름 · 올림 귀로 그린다.
  const drawBnLabels = (payload: FigurePayload) => <PlotlyFigure figure={payload} label={`${sections.bottleneck} 라벨`} />
  const bnHover = slots.bnHover
  const drawBnMonths = (payload: FigurePayload) => (
    <PlotlyFigure
      figure={payload}
      label={`${sections.bottleneck} 월`}
      onPress={press('bottleneck')}
      {...(bnHover ? { onHover: (points: ChartPoint[]) => bnHover.onHover(points, payload), onUnhover: bnHover.onUnhover } : {})}
    />
  )
  // 라벨 칸은 px 로 못박고 월 칸이 나머지를 가진다(scroll_shell.split_scroll_columns_style) — 좁은 창에서도 월 칸이 가로로 스크롤한다.
  const grid: CSSProperties = {
    gridTemplateColumns: `${layout.label_width}px minmax(0, 1fr)`,
    ['--home-title-line' as string]: `${layout.title_line}px`,
    ['--home-title-band' as string]: `${layout.title_band}px`,
    ['--home-section-gap' as string]: `${layout.section_gap}px`,
    ['--home-title-sheet-gap' as string]: `${layout.title_sheet_gap}px`,
    // 구획 제목 띠의 위 · 아래 안쪽 여백(board-frame.css — 띠 줄에만).
    ['--home-band-top' as string]: layout.band_pad ? `${layout.band_pad[0]}px` : undefined,
    ['--home-band-bottom' as string]: layout.band_pad ? `${layout.band_pad[1]}px` : undefined,
    // 판을 내렸을 때 붙는 자리 — 손잡이(scrollbar) 밑에 달 머리 줄(head.height), 그 밑에 구획 제목 띠.
    ['--home-label' as string]: `${layout.label_width}px`,
    ['--home-scrollbar' as string]: `${layout.scrollbar}px`,
    ['--home-head' as string]: `${layout.head?.height ?? 0}px`,
  }
  return (
    <section className="capa-home-panel" data-key="home_dashboard_panel" style={{ gap: layout.panel_gap, ...grid }}>
      <SectionTitle
        text={sections.lob}
        name="lob_title_row"
        head={
          props.views ? (
            <ViewSwitch
              block={props.views.block}
              value={props.views.lob}
              name="home_lob_view"
              label={`${sections.lob} 보기`}
              onChange={(view) => props.views?.onChange('lob', view)}
            />
          ) : null
        }
      >
        {filled(slots.legend) ? slots.legend : <StatusLegend />}
        {props.sheet}
      </SectionTitle>
      <div className="capa-home-board" style={grid}>
        {layout.head ? <StuckHead layout={layout} head={layout.head} months={props.monthLabels} width={width} strip={headStrip} extra={slots.head} /> : null}
        <div className="capa-home-labels" data-key="production_lob_label_canvas" style={{ paddingTop: layout.scrollbar }}>
          {withSlot(<PlotlyFigure figure={figures.lobLabels ?? null} label={`${sections.lob} 라벨`} />, slots.lobLabel, 'lob-label')}
          {/* 구획마다 한 칸 — 붙은 제목 띠가 제 구획 끝에서 함께 밀려 올라간다(home.css .capa-home-label-part). */}
          <div className="capa-home-label-part">
            <SectionTitle text={sections.plan_detail} band name="plan_detail_title_row">
              {props.views ? (
                <ViewSwitch
                  block={props.views.block}
                  value={props.views.plan}
                  name="home_plan_detail_view"
                  label={`${sections.plan_detail} 보기`}
                  onChange={(view) => props.views?.onChange('plan', view)}
                />
              ) : null}
            </SectionTitle>
            {props.planEmpty ? (
              <div className="capa-home-plan-empty-wrap">
                <PlotlyFigure figure={figures.planLabels ?? null} label={`${sections.plan_detail} 라벨`} />
                <p
                  className="capa-home-plan-empty"
                  data-key="home_plan_detail_empty"
                  style={{ top: props.planEmpty.top, height: props.planEmpty.height, lineHeight: `${props.planEmpty.height}px` }}
                >
                  {props.planEmpty.items[0]}
                </p>
              </div>
            ) : (
              <PlotlyFigure figure={figures.planLabels ?? null} label={`${sections.plan_detail} 라벨`} />
            )}
          </div>
          <div className="capa-home-label-part">
            <SectionTitle text={sections.key_process} band name="key_process_title_row" />
            {withSlot(<PlotlyFigure figure={figures.keyLabels ?? null} label={`${sections.key_process} 라벨`} />, slots.keyLabel, 'key-label')}
          </div>
          <div className="capa-home-label-part">
            <SectionTitle text={sections.bottleneck} band mark={sections.bottleneck_mark} name="bottleneck_title_row" />
            {fold ? fold.labels(bnLabels, drawBnLabels) : bnLabels}
            {fold?.foot?.[0]}
          </div>
        </div>
        <MonthScroller layout={layout} width={width} leading={props.leadingPast} head={headStrip} canvas={slots.canvas} end={slots.scrollEnd} reserve={slots.scrollEndWidth}>
          {props.top5Keys?.length ? (
            <div className="capa-home-top5-wrap">
              {lobMonths}
              <Top5Keys items={props.top5Keys} onOpen={press('lob')} />
              {slots.lobMonths}
            </div>
          ) : (
            withSlot(lobMonths, slots.lobMonths, 'lob')
          )}
          <div className="capa-home-spacer" data-key="plan_detail_title_spacer" style={band} />
          {withSlot(<PlotlyFigure figure={figures.planMonths ?? null} label={`${sections.plan_detail} 월`} />, slots.planMonths, 'plan')}
          <div className="capa-home-spacer" data-key="key_process_title_spacer" style={band} />
          {withSlot(
            <PlotlyFigure figure={figures.keyMonths ?? null} label={`${sections.key_process} 월`} onPress={press('key_process')} {...slots.keyHover} />,
            slots.keyMonths,
            'key',
          )}
          <div className="capa-home-spacer" data-key="bottleneck_title_spacer" style={band} />
          {fold ? fold.months(bnMonths, drawBnMonths) : bnMonths}
          {fold?.foot?.[1]}
        </MonthScroller>
      </div>
    </section>
  )
}
