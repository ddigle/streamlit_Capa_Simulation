// Purpose: Summary › Main — 지금 equipment_explorer 의 머리 줄(볼 내용 · 보기 · 표현 + 줄 끝 풍선)과 결과 상자 하나.
// 조건(조회일 · 기준일 · 공정구분 · 투자구분 · 공정대분류 · 단계 전환 거름)은 사이드바 「설비 조회 조건」 카드, 공정소분류는 조회 조건 패널의
// 공용 공정 칸이다(지금 shared_screen 「가용설비」 — 화면 index 가 그 줄 · 판을 단다). 값 · 글 · 그림은
// 모두 서버 덩이(결정 4)이고 고른 값은 화면 값 칸(탭을 다녀와도 남음)에 둔다. 가용대수(주차별 추이 · 공정별 내역)는 화면 값 묶음 덩이,
// 그 밖 볼 내용 넷(호기 현황 · 비가동 호기 · Qual 일정 · 단계 전환)은 Main 따로 창구 덩이(MainUnits · SummaryMore)다. 그림은 지금 앱
// Altair 그림 그대로(서버가 Vega-Lite 명세를 짓고 VegaFigure 가 vega-embed 로 그림 — 끝 검토 R7 (가)). 카드 칸은 고른 볼 내용 · 보기가
// 쓰는 칸만 선다(지금 uses_period · uses_as_of · 단계 전환 거름). 호기 없는 설비 DB 는 지금 「샘플 데이터」 끈 모습(12-06 물음 1 (가)) — 카드에
// 값 한 마디 「조회할 호기 없음」 + 풍선, 본문에 「등록된 호기가 없습니다.」 한 줄만(볼 내용 줄 · 카드 칸 · 공용 공정 줄 없음 — 서버 @Summary/no_units).
import { useMemo } from 'react'
import { VegaFigure } from '../../charts/VegaFigure.tsx'
import type { VegaPayload } from '../../charts/vegaTypes.ts'
import type { TableBlock } from '../../api/types.ts'
import { SidebarCard } from '../../shell/slots.tsx'
import { useScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { Caption, Help } from '../../ui/stlike/stlike.tsx'
import { staleMark } from '../../ui/stale.ts'
import { block, SCREEN, type ExploreQuery, type ViewData } from './api.ts'
import { HeadingValue, MultiSelect, Segmented, Select, headingParts } from './controls.tsx'
import { EXPRESSION_VIEWS, MainResult, mainUses, QUESTION_VIEWS, useQuestionView } from './MainUnits.tsx'
import { AsOfField, PeriodField, TRANSITION, TransitionFields } from './SummaryMore.tsx'
import { CARD_ICON, TEXT } from './text.ts'

const S = `${SCREEN}@Summary`

/** 가용대수 결과 표 둘(주차별 추이 · 공정별 내역) — 서버 높이(지금 st.dataframe 기본 350 상한) 대신 내용 높이로 페이지째 굴리고 머리 줄은
 *  탭 줄 밑에 붙는다(보는 표 — 보드 답 MA-FIT 줄 9 · D3-FIT 줄 1 꼴, UI-DAT-13 가칭). 가로로 넘치면 손잡이도 붙는다(DataTable pageBar). */
function pageTable(table: TableBlock): TableBlock {
  return { ...table, height: 'content' }
}
const FILTERS = ['공정구분', '투자구분', '공정대분류'] as const

type Card = {
  filters: { column: string; options: string[]; picked: string[] }[]
  period: [string, string]
  default_period: [string, string]
  period_limits?: [string, string]
}

export type ExploreState = {
  explore: ExploreQuery
  setExplore: (next: ExploreQuery) => void
}

function items(data: ViewData | undefined, name: string): string[] {
  return block<{ items: string[] }>(data, `${S}/${name}`)?.items ?? []
}

export type NoUnits = { text: string; help: string }

/** 호기 없는 회차의 값 한 마디(지금 st.caption(NO_UNITS_MARK, help=NO_UNITS_HELP)) — 없으면 undefined. */
export function noUnitsOf(data: ViewData | undefined): NoUnits | undefined {
  return block<NoUnits>(data, `${S}/no_units`)
}

export function SummaryConditions(props: { data: ViewData | undefined } & ExploreState) {
  const { data, explore, setExplore } = props
  const [question] = useScreenValue(SCREEN, 'question', TEXT.questions[0] as string)
  const [view] = useQuestionView(question)
  const uses = mainUses(question, view)
  const card = block<Card>(data, `${S}/card`)
  const noUnits = noUnitsOf(data)
  if (noUnits) {
    // 호기 없는 카드 — 고를 조건이 없어 값 한 마디 + 풍선만(지금 카드를 비워 두지 않는 갈래).
    return (
      <SidebarCard screen={SCREEN} name="equipment" label={TEXT.card} icon={CARD_ICON}>
        <Caption className="eq-no-units">
          <span data-key="equipment_no_units">{noUnits.text}</span>
          <Help text={noUnits.help} />
        </Caption>
      </SidebarCard>
    )
  }
  if (!card) return null
  return (
    <SidebarCard screen={SCREEN} name="equipment" label={TEXT.card} icon={CARD_ICON}>
      <div className="eq-card-fields">
        {uses.period ? (
          <PeriodField
            card={card}
            today={data?.meta.today}
            explore={explore}
            setExplore={setExplore}
            testId="equipment_dashboard_period"
          />
        ) : null}
        {uses.asOf ? <AsOfField data={data} explore={explore} setExplore={setExplore} /> : null}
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
  /** 가용대수 밖 볼 내용 넷의 결과(따로 창구 — MainUnits). */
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
  // 걸린 조건 줄 — 단계 전환이면 따로 창구가 지은 단계 전환 거름 몫(지금 차례 — 전환단계 · Qual상태 · 일정상태)을 끝에 잇는다.
  const filters = [...items(data, 'filters'), ...(question === TRANSITION ? items(props.main, 'main.filters') : [])]
  const error = items(data, 'error')[0]
  const empty = items(data, 'empty')[0]
  const weekly = block<{ items: string[] }>(data, `${S}/weekly.heading`)?.items[0]
  const value = items(data, 'weekly.value')[0] ?? null
  const figure = block<VegaPayload>(data, `${S}/weekly.figure`) ?? null
  const trend = block<TableBlock>(data, `${S}/weekly.trend`)
  // 「가용 대 필요」(views-17) — 공정 하나일 때만 그림, 아니면 잠김 까닭(보기 고르기 줄을 막고 고른 채면 결과 자리에 까닭).
  const needFigure = block<VegaPayload>(data, `${S}/need.figure`) ?? null
  const needLock = block<{ text: string }>(data, `${S}/need.lock`)?.text ?? null
  const needView = TEXT.availabilityViews[2] as string
  const processHeading = items(data, 'process.heading')[0]
  const processTable = block<TableBlock>(data, `${S}/process.table`)
  // 내용 높이 표 덩이는 서버 덩이가 바뀔 때만 새로 짓는다 — 그릴 때마다 새 객체면 표가 칸 폭 재기를 다시 돈다.
  const trendTable = useMemo(() => (trend ? pageTable(trend) : null), [trend])
  const processPageTable = useMemo(() => (processTable ? pageTable(processTable) : null), [processTable])
  const isAvailability = question === TEXT.questions[0]
  const expressed = EXPRESSION_VIEWS.has(view)
  if (noUnitsOf(data)) {
    // 호기 없는 Main — 지금 화면은 탐색기를 부르지 않고 본문에 빈 줄 한 줄만 둔다.
    return (
      <div className="eq-summary" data-testid="equipment-summary-main">
        <Caption className="eq-no-fleet">{empty}</Caption>
      </div>
    )
  }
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
            locked={question === TEXT.questions[0] && needLock ? { [needView]: needLock } : undefined}
          />
        ) : null}
        {expressed ? (
          <Segmented
            options={TEXT.expressions}
            value={expression}
            onChange={setExpression}
            label={TEXT.expression}
            testId="equipment_explorer_expression"
          />
        ) : null}
        {/* 줄 끝 풍선 — 지금 st.caption("", help=MAIN_ROW_HELP, width="content") 의 ⓘ(공용 풍선 · 마크다운). */}
        <Help text={help} />
      </div>
      {filters.length ? (
        <p className="capa-caption eq-filters">
          <Icon name="filter_alt" /> {filters.join(' · ')}
        </p>
      ) : null}
      <section
        className="eq-result"
        aria-busy={(isAvailability ? props.loading : props.mainLoading) || undefined}
        // 앞 결과를 둔 채 다시 받는 동안만 흐린다 — 가용대수는 화면 값 묶음, 밖 볼 내용 넷은 Main 따로 창구(지금 앱 0.3초 뒤 낡음 흐림).
        data-stale={staleMark(isAvailability ? { isFetching: props.loading, data } : { isFetching: Boolean(props.mainLoading), data: props.main })}
      >
        {pending.has(question) ? (
          <div className="eq-wait">{TEXT.notYet}</div>
        ) : !isAvailability ? (
          <MainResult data={props.main} question={question} view={view} expression={expression} />
        ) : error ? (
          <div className="eq-error" role="alert">
            {error}
          </div>
        ) : empty ? (
          <p className="capa-caption">{empty}</p>
        ) : view === TEXT.availabilityViews[0] ? (
          <>
            {weekly ? <HeadingValue {...headingParts(weekly)} title={headingParts(weekly).text} value={value} push /> : null}
            {expression === TEXT.expressions[0] ? (
              <VegaFigure payload={figure} label={headingParts(weekly ?? '').text} />
            ) : trendTable ? (
              <DataTable screen={SCREEN} name="weekly_trend" table={trendTable} label={headingParts(weekly ?? '').text} pageHead pageBar />
            ) : null}
          </>
        ) : view === needView ? (
          needFigure && !needLock ? (
            <>
              {weekly ? <HeadingValue {...headingParts(weekly)} title={headingParts(weekly).text} value={value} push /> : null}
              <VegaFigure payload={needFigure} label={needView} />
            </>
          ) : (
            <p className="capa-caption eq-need-lock" data-testid="equipment_explorer_need_lock">
              <Icon name="lock" />
              <span>{needView}</span>
              <Help text={needLock ?? ''} />
            </p>
          )
        ) : processHeading ? (
          <>
            <HeadingValue title={headingParts(processHeading).text} value={value} push />
            {processPageTable ? (
              <DataTable screen={SCREEN} name="process_counts" table={processPageTable} label={headingParts(processHeading).text} pageHead pageBar />
            ) : null}
          </>
        ) : null}
      </section>
    </div>
  )
}
