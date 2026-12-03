// Purpose: Summary › Main 볼 내용 「Qual 일정」 · 「단계 전환」 — 지금 equipment_explorer 의 보기 고르기 · 결과 상자(제목 · 표 · 지표 · 그림)와
// 조건 카드 칸(기준일 · 전환단계 · 일정상태 · Qual상태). 값 · 글 · 그림은 서버 덩이(결정 4 — api/equipment_explore_views.py)이고 고른 보기 ·
// 표현 · 거름은 화면 값 칸에 둔다(탭을 다녀와도 남음). 서버는 한 볼 내용의 두 보기 · 두 표현을 함께 주고 화면은 고른 것만 그린다.
import { useMemo, type ReactNode } from 'react'
import { VegaFigure } from '../../charts/VegaFigure.tsx'
import type { VegaPayload } from '../../charts/vegaTypes.ts'
import type { Metric, TableBlock } from '../../api/types.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { DateRangeField } from '../../ui/stlike/DateRangeField.tsx'
import { block, SCREEN, type ExploreQuery, type ViewData } from './api.ts'
import { HeadingValue, MultiSelect, Select, headingParts } from './controls.tsx'
import { TEXT } from './text.ts'
import './summaryMore.css'

const S = `${SCREEN}@Summary`
export const QUAL = 'Qual 일정'
export const TRANSITION = '단계 전환'
/** 이 파일이 그리는 볼 내용 — 질의 `question` 으로 서버에 싣는다. */
export const MORE_QUESTIONS: readonly string[] = [QUAL, TRANSITION]
export const QUAL_VIEWS = ['호기 목록', 'Qual상태 분포'] as const
export const TRANSITION_VIEWS = ['단계별 건수', '전환 일정 목록'] as const
// 「표현」(차트 · 표)이 서는 보기(지금 EXPRESSION_VIEWS 의 이 파일 몫).
const EXPRESSED = new Set<string>([QUAL_VIEWS[1], TRANSITION_VIEWS[0]])
const VIEWS: Record<string, { options: readonly string[]; testId: string }> = {
  [QUAL]: { options: QUAL_VIEWS, testId: 'equipment_explorer_qual_view' },
  [TRANSITION]: { options: TRANSITION_VIEWS, testId: 'equipment_explorer_transition_view' },
}

type AsOfCard = { label: string; value: string; default: string; min: string; max: string }
type TransitionCard = {
  fields: { name: 'stages' | 'schedule' | 'confirmations'; label: string; options: string[] }[]
}

/** 지금 탐색기 판정 — 조회일은 가용대수 · 단계 전환 · 생애주기 일정, 기준일은 그 밖과 단계 전환. */
export function usesPeriod(question: string, view: string): boolean {
  return question === TEXT.questions[0] || question === TRANSITION || view === '생애주기 일정'
}

export function usesAsOf(question: string, view: string): boolean {
  return !usesPeriod(question, view) || question === TRANSITION
}

/** 이 파일 몫 볼 내용의 보기 고르기(화면 값 칸 — 볼 내용마다 따로, 지금 위젯 key 마다). 몫이 아니면 빈 보기 · 고르기 없음. */
export function useMoreView(question: string): { view: string; select: ReactNode } {
  const [qualView, setQualView] = useScreenValue<string>(SCREEN, 'qualView', QUAL_VIEWS[0])
  const [transitionView, setTransitionView] = useScreenValue<string>(SCREEN, 'transitionView', TRANSITION_VIEWS[0])
  const spec = VIEWS[question]
  if (!spec) return { view: '', select: null }
  const [view, setView] = question === QUAL ? [qualView, setQualView] : [transitionView, setTransitionView]
  return {
    view,
    select: <Select options={spec.options} value={view} onChange={setView} label={TEXT.view} testId={spec.testId} />,
  }
}

export function isExpressed(view: string): boolean {
  return EXPRESSED.has(view)
}

/** 조건 카드의 기준일 칸(지금 date_field 「기준일」 — 날짜 판). */
export function AsOfField(props: { data: ViewData | undefined; explore: ExploreQuery; setExplore: (next: ExploreQuery) => void }) {
  const field = block<{ as_of?: AsOfCard }>(props.data, `${S}/card`)?.as_of
  if (!field) return null
  const value = props.explore.asOf ?? field.default
  return (
    <DateRangeField
      label={field.label}
      mode="single"
      start={value}
      end={value}
      min={field.min}
      max={field.max}
      today={props.data?.meta.today ?? field.default}
      name="equipment_explorer_as_of_date_panel"
      testId="equipment_explorer_as_of"
      onApply={(range) => {
        // 기준일은 비울 수 없는 칸이다(clearable 아님) — 「적용」 은 늘 한 날을 싣는다.
        if (range.start) props.setExplore({ ...props.explore, asOf: range.start })
      }}
    />
  )
}

/** 조건 카드의 단계 전환 거름 칸 셋(지금 차례 — 전환단계 · 일정상태 · Qual상태). */
export function TransitionFields(props: { data: ViewData | undefined; explore: ExploreQuery; setExplore: (next: ExploreQuery) => void }) {
  const { explore, setExplore } = props
  const card = block<{ transition?: TransitionCard }>(props.data, `${S}/card`)?.transition
  if (!card) return null
  return (
    <>
      {card.fields.map((field) =>
        field.name === 'schedule' ? (
          <div key={field.name} className="eq-field" data-testid="equipment_transition_schedule_filter">
            <span className="eq-field-label">{field.label}</span>
            <Select
              options={field.options}
              value={explore.schedule ?? field.options[0] ?? ''}
              onChange={(value) => setExplore({ ...explore, schedule: value })}
              label={field.label}
              testId="equipment_transition_schedule_select"
            />
          </div>
        ) : (
          <MultiSelect
            key={field.name}
            label={field.label}
            options={field.options.map((value) => ({ value, label: value }))}
            value={explore[field.name] ?? []}
            placeholder={TEXT.all}
            onChange={(value) => setExplore({ ...explore, [field.name]: value })}
            testId={field.name === 'stages' ? 'equipment_transition_stage_filter' : 'equipment_transition_confirmation_filter'}
          />
        ),
      )}
    </>
  )
}

/** 숨긴 칸(지금 column_config 의 None — 서버가 `hidden` 으로 표지)을 걷은 표. */
export function shownTable(table: TableBlock): TableBlock {
  const keep = table.columns.flatMap((column, index) => (column.hidden ? [] : [index]))
  if (keep.length === table.columns.length) return table
  return {
    ...table,
    columns: table.columns.filter((column) => !column.hidden),
    rows: table.rows.map((row) => keep.map((index) => row[index] ?? { value: null, text: '' })),
  }
}

function items(data: ViewData | undefined, name: string): string[] {
  return block<{ items: string[] }>(data, `${S}/${name}`)?.items ?? []
}

function Heading(props: { markdown: string | undefined }) {
  if (!props.markdown) return null
  const parts = headingParts(props.markdown)
  return <HeadingValue title={parts.text} icon={parts.icon} />
}

function Expressed(props: {
  data: ViewData | undefined
  expression: string
  figure: string
  table: string
  name: string
  label: string
}) {
  const figure = block<VegaPayload>(props.data, `${S}/${props.figure}`) ?? null
  const table = block<TableBlock>(props.data, `${S}/${props.table}`)
  if (props.expression === TEXT.expressions[0]) return <VegaFigure payload={figure} label={props.label} />
  return table ? <DataTable screen={SCREEN} name={props.name} table={table} label={props.label} /> : null
}

/** 결과 상자 안 — 지금 `_render_result` 의 Qual 일정 · 단계 전환 갈래. */
export function MoreResult(props: { data: ViewData | undefined; question: string; view: string; expression: string }) {
  const { data, question, view, expression } = props
  const events = block<TableBlock>(data, `${S}/transition.list`)
  // 숨긴 칸을 걷은 표는 자료가 바뀔 때만 다시 짓는다(표 부품이 표가 바뀌면 칸 폭을 다시 잰다).
  const list = useMemo(() => (events ? shownTable(events) : undefined), [events])
  if (question === QUAL) {
    const heading = items(data, 'qual.heading')[0]
    const title = headingParts(heading ?? '').text
    const table = block<TableBlock>(data, `${S}/qual.table`)
    return (
      <div className="eq-more" data-key="equipment_explorer_qual">
        <Heading markdown={heading} />
        {view === QUAL_VIEWS[0] ? (
          table ? <DataTable screen={SCREEN} name="qual_units" table={table} label={title} /> : null
        ) : (
          <Expressed data={data} expression={expression} figure="qual.figure" table="qual.counts" name="qual_counts" label={title} />
        )}
      </div>
    )
  }
  const heading = items(data, 'transition.heading')[0]
  const title = headingParts(heading ?? '').text
  const empty = items(data, 'transition.empty')[0]
  const metrics = block<{ items: Metric[] }>(data, `${S}/transition.metrics`)?.items ?? []
  return (
    <div className="eq-more" data-key="equipment_explorer_transition">
      <Heading markdown={heading} />
      {empty ? (
        <p className="capa-caption">{empty}</p>
      ) : view === TRANSITION_VIEWS[1] ? (
        list ? <DataTable screen={SCREEN} name="transition_events" table={list} label={title} /> : null
      ) : (
        <>
          <div className="capa-metric-row" data-key="equipment_transition_metrics">
            {metrics.map((metric) => (
              <div key={metric.label} className="capa-metric" data-key={`equipment_transition_${metric.label}`}>
                <div className="capa-metric-label">{metric.label}</div>
                <div className="capa-metric-value">{metric.value}</div>
              </div>
            ))}
          </div>
          <Expressed
            data={data}
            expression={expression}
            figure="transition.figure"
            table="transition.summary"
            name="transition_summary"
            label={title}
          />
        </>
      )}
    </div>
  )
}
