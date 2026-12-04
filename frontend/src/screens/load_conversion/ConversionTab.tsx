// Purpose: 환산 탭 — 사이드바 「환산 조건」 카드(소요기준 · 집계 기준 · 상세 · EDP)와 표 머리(「환산」 · 단위 글 · CSV) · 월 표 그림 쌍 (분류 칸 고정 + 월 칸 가로 스크롤 — 지금 render_split_scroll_table 꼴).
// 그림 · 글은 서버가 짓는다(결정 4). 상태 알림 ST-05 는
// 알림창으로 간다(자리에는 그리지 않음 — D2 (나)). 카드는 이 탭이 열렸을 때만 선다(지금 「환산 탭이 열렸을 때만」).
import { useEffect, useRef } from 'react'
import type { AlertNote, Conditions } from '../../api/types.ts'
import { PlotlyFigure } from '../../charts/PlotlyFigure.tsx'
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
type Layout = { widths: number[]; floor_px: number; month_count: number }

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
  // 분류 칸 · 달 칸 상자 — 칸마다 위 손수 가로 막대(지금 render_split_scroll_table 의 horizontal_scrollbar 둘).
  const labelBox = useRef<HTMLDivElement>(null)
  const monthBox = useRef<HTMLDivElement>(null)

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
      {error?.line ? <p className="capa-empty-line">{error.line}</p> : null}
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
          {labels && months && layout ? (
            // 분류 칸 폭은 px 로 못박되 본문이 좁으면 같은 비율로 · 바닥 아래로는 달 칸 80px 를 남기고 분류 칸이 제 막대로 스크롤한다
            // (지금 split_scroll_columns_style · min_width_scroll_rules). 달 칸은 남는 폭 전부.
            <div className="capa-split-table" data-key="conversion_volume_table" style={{ ['--capa-split-label' as string]: labelColumnCss(layout.widths) }}>
              <div className="capa-split-labels" data-key="conversion_volume_table_label_canvas">
                <HScrollbar target={labelBox} label={LABEL_SCROLL_LABEL} dataKey="conversion_volume_table_label_scrollbar" />
                <div className="capa-split-lscroll capa-hscroll-target" ref={labelBox} data-key="conversion_volume_table_label_scroll">
                  <div style={{ minWidth: layout.floor_px }}>
                    <PlotlyFigure figure={labels} label={`${heading.items[0]} · labels`} />
                  </div>
                </div>
              </div>
              <div className="capa-split-months" data-key="conversion_volume_table_month_region">
                <HScrollbar target={monthBox} dataKey="conversion_volume_table_scrollbar" />
                <div className="capa-split-mscroll capa-hscroll-target" ref={monthBox} data-key="conversion_volume_table_month_scroll">
                  <div style={{ width: layout.month_count * MONTH_PX }}>
                    <PlotlyFigure figure={months} label={`${heading.items[0]} · months`} />
                  </div>
                </div>
              </div>
            </div>
          ) : null}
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

function Toggle(props: { label: string; checked: boolean; onChange: (value: boolean) => void; name: string }) {
  return (
    <label className="capa-st-toggle" data-key={props.name}>
      <input type="checkbox" role="switch" aria-checked={props.checked} checked={props.checked} onChange={(event) => props.onChange(event.target.checked)} />
      <span className="capa-st-toggle-track" aria-hidden="true" />
      <span>{props.label}</span>
    </label>
  )
}
