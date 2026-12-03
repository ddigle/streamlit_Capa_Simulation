// Purpose: Summary › Main — 지금 equipment_explorer 의 머리 줄(볼 내용 · 보기 · 표현 + 줄 끝 풍선)과 결과 상자 하나.
// 조건(조회일 · 공정소분류 ·
// 공정구분 · 투자구분 · 공정대분류)은 사이드바 「설비 조회 조건」 카드다. 값 · 글 · 그림은 모두 서버 덩이(결정 4)이고 고른 값은
// 화면 값 칸(탭을 다녀와도 남음)에 둔다. 가용대수(주차별 추이 · 공정별 내역)는 화면 값 묶음 덩이, 호기 현황 · 비가동 호기는 따로 창구
// 덩이(MainUnits)다. 주차 막대는 지금 앱 Altair 그림 그대로(서버가 Vega-Lite 명세를 짓고 VegaFigure 가 vega-embed 로 그림 — 끝 검토 R7 (가)).
// 카드의 조회일 · 기준일은 고른 볼 내용 · 보기가 쓰는 칸만 선다(지금 uses_period · uses_as_of).
// 화면 값 칸(탭을 다녀와도 남음)에 둔다. 옮긴 볼 내용은 가용대수(주차별 추이 · 공정별 내역 — 이 파일)와 Qual 일정 · 단계 전환
// (SummaryMore.tsx)이고, 카드 칸은 볼 내용을 따른다(조회일 · 기준일 · 단계 전환 거름). 그림은 지금 앱 Altair 그림 그대로(서버가
// Vega-Lite 명세를 짓고 VegaFigure 가 vega-embed 로 그림 — 끝 검토 R7 (가)).
import { VegaFigure } from '../../charts/VegaFigure.tsx'
import type { VegaPayload } from '../../charts/vegaTypes.ts'
import type { TableBlock } from '../../api/types.ts'
import { SidebarCard } from '../../shell/slots.tsx'
import { useScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { block, SCREEN, type ExploreQuery, type ViewData } from './api.ts'
import { HeadingValue, MultiSelect, Segmented, Select, headingParts, type Choice } from './controls.tsx'
import { AsOfField, EXPRESSION_VIEWS, MainResult, mainUses, QUESTION_VIEWS, useQuestionView } from './MainUnits.tsx'
import { AsOfField, isExpressed, MORE_QUESTIONS, MoreResult, TRANSITION, TransitionFields, useMoreView, usesAsOf, usesPeriod } from './SummaryMore.tsx'
import { TEXT } from './text.ts'

const S = `${SCREEN}@Summary`
const FILTERS = ['공정구분', '투자구분', '공정대분류'] as const

type Card = {
  processes: Choice[]
  filters: { column: string; options: string[]; picked: string[] }[]
  period: [string, string]
  default_period: [string, string]
}

export type ExploreState = {
  explore: ExploreQuery
  setExplore: (next: ExploreQuery) => void
}

function items(data: ViewData | undefined, name: string): string[] {
  return block<{ items: string[] }>(data, `${S}/${name}`)?.items ?? []
}

export function SummaryConditions(props: { data: ViewData | undefined } & ExploreState) {
  const { data, explore, setExplore } = props
  const [question] = useScreenValue(SCREEN, 'question', TEXT.questions[0] as string)
  const [view] = useQuestionView(question)
  const uses = mainUses(question, view)
  const card = block<Card>(data, `${S}/card`)
  // 카드 칸은 볼 내용 · 보기를 따른다(지금 탐색기 — 조회일 · 기준일 · 단계 전환 거름 칸).
  const [question] = useScreenValue(SCREEN, 'question', TEXT.questions[0] as string)
  const { view } = useMoreView(question)
  if (!card) return null
  const start = explore.start ?? card.default_period[0]
  const end = explore.end ?? card.default_period[1]
  return (
    <SidebarCard screen={SCREEN} name="equipment" label={TEXT.card} icon="filter_alt">
      <div className="eq-card-fields">
        <MultiSelect
          label={TEXT.process}
          options={card.processes}
          value={explore.processes}
          placeholder={TEXT.processPlaceholder}
          onChange={(value) => setExplore({ ...explore, processes: value })}
          testId="equipment_dashboard_small_processes"
        />
        {uses.period ? (
        {usesPeriod(question, view) ? (
          <div className="eq-date-range" data-testid="equipment_dashboard_period">
            <span className="eq-field-label">{TEXT.period}</span>
            <div className="eq-date-pair">
              <input
                type="date"
                aria-label={`${TEXT.period} 시작`}
                value={start}
                onChange={(event) => setExplore({ ...explore, start: event.currentTarget.value || null })}
              />
              <span aria-hidden="true">–</span>
              <input
                type="date"
                aria-label={`${TEXT.period} 끝`}
                value={end}
                onChange={(event) => setExplore({ ...explore, end: event.currentTarget.value || null })}
              />
            </div>
          </div>
        ) : null}
        {uses.asOf ? <AsOfField today={data?.meta.today} explore={explore} setExplore={setExplore} /> : null}
        {usesAsOf(question, view) ? <AsOfField data={data} explore={explore} setExplore={setExplore} /> : null}
        {question === TRANSITION ? <TransitionFields data={data} explore={explore} setExplore={setExplore} /> : null}
        {FILTERS.map((column) => {
          const filter = card.filters.find((item) => item.column === column)
          return (
            <MultiSelect
              key={column}
              label={column}
              options={(filter?.options ?? []).map((value) => ({ value, label: value }))}
              value={explore.filters[column] ?? []}
              placeholder={TEXT.all}
              onChange={(value) => setExplore({ ...explore, filters: { ...explore.filters, [column]: value } })}
              testId={`equipment_filter_${column}`}
            />
          )
        })}
      </div>
    </SidebarCard>
  )
}

export function SummaryMain(props: {
  data: ViewData | undefined
  loading: boolean
  theme: string
  /** 호기 현황 · 비가동 호기 결과(따로 창구 — MainUnits). */
  main?: ViewData | undefined
  mainLoading?: boolean
}) {
  const { data } = props
  const [question, setQuestion] = useScreenValue(SCREEN, 'question', TEXT.questions[0] as string)
  const [view, setView] = useQuestionView(question)
  const [expression, setExpression] = useScreenValue(SCREEN, `expression.${view}`, TEXT.expressions[0] as string)
  const help = block<Record<string, string>>(data, `${SCREEN}/texts`)?.main_row_help ?? ''
  const views = QUESTION_VIEWS[question]?.options
  const pending = new Set<string>(TEXT.questions.filter((item) => !QUESTION_VIEWS[item]))
  const [availabilityView, setView] = useScreenValue(SCREEN, 'availabilityView', TEXT.availabilityViews[0] as string)
  const more = useMoreView(question)
  const isMore = MORE_QUESTIONS.includes(question)
  const view = isMore ? more.view : availabilityView
  const [expression, setExpression] = useScreenValue(SCREEN, `expression.${view}`, TEXT.expressions[0] as string)
  const help = block<Record<string, string>>(data, `${SCREEN}/texts`)?.main_row_help ?? ''
  const pending = new Set(TEXT.questions.slice(1).filter((item) => !MORE_QUESTIONS.includes(item)))
  const filters = items(data, 'filters')
  const error = items(data, 'error')[0]
  const empty = items(data, 'empty')[0]
  const weekly = block<{ items: string[] }>(data, `${S}/weekly.heading`)?.items[0]
  const value = items(data, 'weekly.value')[0] ?? null
  const figure = block<VegaPayload>(data, `${S}/weekly.figure`) ?? null
  const trend = block<TableBlock>(data, `${S}/weekly.trend`)
  const processHeading = items(data, 'process.heading')[0]
  const processTable = block<TableBlock>(data, `${S}/process.table`)
  const isAvailability = question === TEXT.questions[0]
  const expressed = EXPRESSION_VIEWS.has(view)
  const weeklyShown = isAvailability && view === TEXT.availabilityViews[0]
  const expressed = weeklyShown || (isMore && isExpressed(view))
  return (
    <div className="eq-summary" data-testid="equipment-summary-main">
      <div className="eq-row" data-key="equipment_explorer_row">
        <Segmented
          options={TEXT.questions}
          value={question}
          onChange={setQuestion}
          label={TEXT.question}
          disabled={pending}
          testId="equipment_explorer_question"
        />
        {views ? (
          <Select
            options={views}
            value={view}
            onChange={setView}
            label={TEXT.view}
            testId={QUESTION_VIEWS[question]?.testId ?? 'equipment_explorer_view'}
          />
        ) : (
          more.select
        )}
        {expressed ? (
          <Segmented
            options={TEXT.expressions}
            value={expression}
            onChange={setExpression}
            label={TEXT.expression}
            testId="equipment_explorer_expression"
          />
        ) : null}
        <button type="button" className="eq-help" title={help} aria-label={help}>
          <Icon name="help" />
        </button>
      </div>
      {filters.length ? (
        <p className="capa-caption eq-filters">
          <Icon name="filter_alt" /> {filters.join(' · ')}
        </p>
      ) : null}
      <section className="eq-result" aria-busy={(isAvailability ? props.loading : props.mainLoading) || undefined}>
        {pending.has(question) ? (
      <section className="eq-result" aria-busy={props.loading || undefined}>
        {!isAvailability && !isMore ? (
          <div className="eq-wait">{TEXT.notYet}</div>
        ) : !isAvailability ? (
          <MainResult data={props.main} expression={expression} />
        ) : error ? (
          <div className="eq-error" role="alert">
            {error}
          </div>
        ) : isMore ? (
          <MoreResult data={data} question={question} view={view} expression={expression} />
        ) : empty ? (
          <p className="capa-caption">{empty}</p>
        ) : view === TEXT.availabilityViews[0] ? (
        ) : weeklyShown ? (
          <>
            {weekly ? <HeadingValue {...headingParts(weekly)} title={headingParts(weekly).text} value={value} push /> : null}
            {expression === TEXT.expressions[0] ? (
              <VegaFigure payload={figure} label={headingParts(weekly ?? '').text} />
            ) : trend ? (
              <DataTable screen={SCREEN} name="weekly_trend" table={trend} label={headingParts(weekly ?? '').text} />
            ) : null}
          </>
        ) : processHeading ? (
          <>
            <HeadingValue title={headingParts(processHeading).text} value={value} push />
            {processTable ? <DataTable screen={SCREEN} name="process_counts" table={processTable} label={headingParts(processHeading).text} /> : null}
          </>
        ) : null}
      </section>
    </div>
  )
}
