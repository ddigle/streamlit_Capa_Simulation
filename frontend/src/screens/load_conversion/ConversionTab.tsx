// Purpose: 환산 탭 — 사이드바 「환산 조건」 카드(소요기준 · 집계 기준 · 상세 · EDP)와 표 머리(「환산」 · 단위 글 · CSV) · 월 표 그림 쌍 (분류 칸 고정 + 월 칸 가로 스크롤 — 지금 render_split_scroll_table 꼴), 표를 내리면 두 칸 손잡이와 머리 줄(서버 글로 다시 세운 줄)이 탭 줄 밑에 붙는다.
// 그림 · 글은 서버가 짓는다(결정 4). 상태 알림 ST-05 는
// 알림창으로 간다(자리에는 그리지 않음 — D2 (나)). 카드는 이 탭이 열렸을 때만 선다(지금 「환산 탭이 열렸을 때만」).
// 보는 화면이라 페이지째 구르되(보드 답 MA-FIT 줄 7 가 · UI-DAT-13 가칭), 두 칸 손잡이는 붙박이 줄로(세로 휠은 페이지로), 머리 줄은 그림 안이라 붙일 수 없어
// 서버가 함께 낸 같은 글(table.layout head)로 칸마다 다시 세워 손잡이 밑에 붙인다 — 표가 제자리일 때는 숨어 그림 머리가 보이고, 표 위끝이
// 화면 칸 위끝을 지나는 동안만 보인다(HOME 달 머리 줄과 같은 길). 그 줄의 가로 자리는 그 칸 가로 자리를 따른다. 읽기 도구에는 숨긴다.
import { useEffect, useLayoutEffect, useRef } from 'react'
import type { AlertNote, Conditions } from '../../api/types.ts'
import { useDocumentTheme } from '../../charts/theme.ts'
import type { FigurePayload } from '../../charts/types.ts'
import { SidebarCard } from '../../shell/slots.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { Icon } from '../../ui/Icon.tsx'
import { FigureFrame } from '../../ui/kit/FigureFrame.tsx'
import { MonthSheetFrame } from '../../ui/kit/MonthSheetFrame.tsx'
import { Segmented } from '../../ui/kit/Segmented.tsx'
import { followStrip, SplitSheetHead } from '../../ui/kit/SheetHead.tsx'
import { Toggle as KitToggle } from '../../ui/kit/Toggle.tsx'
import { labelColumnCss, PERIOD_COLUMN_PX } from '../../ui/kit/periodWidths.ts'
import { csvHref, SCREEN, useConversion, type Choice, type Period, type ScreenTexts, type WsSummary } from './api.ts'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { Help } from '../../ui/Tip.tsx'
import { staleMark, useReadingNote } from '../../ui/stale.ts'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'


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
            <Segmented
              look="lc"
              label={card.aggregation.label}
              name="monthly_volume_aggregation"
              options={card.aggregation.options}
              disabled={card.aggregation.locked}
              value={aggregation}
              onChange={setAggregation}
            />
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
        <FigureFrame
          look="plan"
          name="conversion_table_box"
          title={heading.items[0]}
          note={heading.items[1]}
          // 부가 설명 글의 help ⓘ — 지금 st.caption(help=) 의 Streamlit 풍선(HOME 집계 기준)을 공용 풍선 부품으로.
          help={<Help text={heading.help} label={`${heading.items[1] ?? ''} 도움말`} />}
          tools={
            <a className="capa-button" href={csvHref('conversion.csv', ws.ws, period, choice)} download={heading.csv} data-key="download_conversion_csv">
              <Icon name="download" />
              {texts.csv}
            </a>
          }
        >
          {empty ? <p className="capa-st-caption">{empty}</p> : null}
          {labels && months && layout ? <SplitTable labels={labels} months={months} layout={layout} name={heading.items[0] ?? ''} /> : null}
        </FigureFrame>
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
  const width = layout.month_count * PERIOD_COLUMN_PX
  // 그릴 때마다(머리 줄이 새로 서거나 표를 다시 받음) 두 띠를 칸 가로 자리에 맞춘다 — 굴릴 때는 칸 굴림 알림이 맡는다.
  useLayoutEffect(() => {
    followStrip(labelStrip.current, labelBox.current?.scrollLeft ?? 0)
    followStrip(monthStrip.current, monthBox.current?.scrollLeft ?? 0)
  })
  const stuck = head ? { height: head.height, font: head.font, baseline: head.baseline } : null
  return (
    <MonthSheetFrame
      look="split"
      names={{
        root: 'conversion_volume_table',
        labels: 'conversion_volume_table_label_canvas',
        labelsBar: 'conversion_volume_table_label_scrollbar',
        labelsScroll: 'conversion_volume_table_label_scroll',
        months: 'conversion_volume_table_month_region',
        bar: 'conversion_volume_table_scrollbar',
        scroll: 'conversion_volume_table_month_scroll',
      }}
      labelWidth={labelColumnCss(layout.widths)}
      width={width}
      scroller={monthBox}
      onScroll={(event) => followStrip(monthStrip.current, event.currentTarget.scrollLeft)}
      labelsPane={{
        floor: layout.floor_px,
        scroller: labelBox,
        onScroll: (event) => followStrip(labelStrip.current, event.currentTarget.scrollLeft),
        head:
          head && stuck ? (
            <SplitSheetHead side="labels" name="conversion_volume_stuck_head_labels" cells={head.labels} widths={layout.widths} floor={layout.floor_px} strip={labelStrip} {...stuck} />
          ) : null,
      }}
      monthsHead={
        head && stuck ? <SplitSheetHead side="months" name="conversion_volume_stuck_head_months" cells={head.months} width={width} strong={head.strong} strip={monthStrip} {...stuck} /> : null
      }
      labels={<FigureFrame figure={labels} label={`${name} · labels`} />}
      months={<FigureFrame figure={months} label={`${name} · months`} />}
    />
  )
}

function Toggle(props: { label: string; checked: boolean; onChange: (value: boolean) => void; name: string }) {
  return <KitToggle look="lc" {...props} />
}
