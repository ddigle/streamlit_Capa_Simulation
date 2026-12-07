// Purpose: Summary › Main 의 가용대수 밖 볼 내용 넷(호기 현황 · 비가동 호기 · Qual 일정 · 단계 전환) — 고른 보기 · 기준일 · 거름으로 부르는
// 따로 창구(/views/available-equipment/main)와 그 결과 상자. 지금 equipment_explorer 의 그 갈래(상태 분포 Altair 막대 · 표, 호기 목록,
// 생애주기 Gantt, 기준일 시점 · 그 달 전체 비가동 표 — Qual 일정 · 단계 전환은 SummaryMore)를 그대로 — 표 · 그림 · 제목 글은 모두 서버
// 덩이(결정 4)이고, 「표현」(차트 · 표)만 화면이 고른다(두 덩이가 같은 값). 이 창구는 Main 이 보이고 이 볼 내용을 고른 동안만 부른다(지금
// 앱도 숨은 Main 은 셈하지 않는다). 기준일 · 단계 전환 거름은 조건 카드 값(`explore` — 지금 위젯 key 처럼 볼 내용 사이에 하나 · 탭을
// 다녀와도 남음)이다.
import { useQuery } from '@tanstack/react-query'
import { getJson } from '../../api/client.ts'
import type { Source } from '../../api/queries.ts'
import type { TableBlock } from '../../api/types.ts'
import { PlotlyFigure } from '../../charts/PlotlyFigure.tsx'
import type { FigurePayload } from '../../charts/types.ts'
import { VegaFigure } from '../../charts/VegaFigure.tsx'
import type { VegaPayload } from '../../charts/vegaTypes.ts'
import { sourceText } from '../../state/draftSource.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { Help } from '../../ui/controls.tsx'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { DataTable } from '../../ui/DataTable.tsx'
import { block, RECHECK_MS, SCREEN, useStaleWhenHidden, type ExploreQuery, type ViewData } from './api.ts'
import { headingParts } from './controls.tsx'
import { MORE_QUESTIONS, MoreResult, QUAL, QUAL_VIEWS, TRANSITION, TRANSITION_VIEWS } from './SummaryMore.tsx'
import { TEXT } from './text.ts'

const S = `${SCREEN}@Summary`
/** 이 창구가 답하는 볼 내용(가용대수는 화면 값 묶음). */
export const MAIN_QUESTIONS: ReadonlySet<string> = new Set(['호기 현황', '비가동 호기', ...MORE_QUESTIONS])
/** 서버가 고른 보기 하나만 짓는 볼 내용 — Qual 일정 · 단계 전환은 두 보기를 함께 받아 화면이 고른다(보기를 바꿔도 다시 부르지
 * 않음). */
const VIEW_ASKED: ReadonlySet<string> = new Set(['호기 현황', '비가동 호기'])
/** 볼 내용마다 보기 고르기(화면 값 칸 이름 · 선택지 · 지금 selectbox 위젯 key) — 줄마다 하나. */
export const QUESTION_VIEWS: Readonly<Record<string, { key: string; options: readonly string[]; testId: string }>> = {
  가용대수: { key: 'availabilityView', options: TEXT.availabilityViews, testId: 'equipment_explorer_availability_view' },
  '호기 현황': { key: 'unitView', options: TEXT.unitViews, testId: 'equipment_explorer_unit_view' },
  '비가동 호기': { key: 'inactiveView', options: TEXT.inactiveViews, testId: 'equipment_explorer_inactive_view' },
  [QUAL]: { key: 'qualView', options: QUAL_VIEWS, testId: 'equipment_explorer_qual_view' },
  [TRANSITION]: { key: 'transitionView', options: TRANSITION_VIEWS, testId: 'equipment_explorer_transition_view' },
}
/** 「표현」(차트 · 표)이 서는 보기 — 지금 EXPRESSION_VIEWS. */
export const EXPRESSION_VIEWS: ReadonlySet<string> = new Set(['주차별 추이', '상태 분포', QUAL_VIEWS[1], TRANSITION_VIEWS[0]])

/** 고른 볼 내용 · 보기가 쓰는 조건 칸 — 지금 uses_period · uses_as_of(단계 전환은 둘 다). */
export function mainUses(question: string, view: string): { period: boolean; asOf: boolean } {
  const period = question === '가용대수' || question === '단계 전환' || view === '생애주기 일정'
  return { period, asOf: !period || question === '단계 전환' }
}

/** 고른 볼 내용의 보기(화면 값 칸 — 볼 내용마다 따로 남는다). 보기가 없는 볼 내용이면 빈 글. */
export function useQuestionView(question: string): [string, (value: string) => void] {
  const spec = QUESTION_VIEWS[question]
  return useScreenValue(SCREEN, spec?.key ?? 'view', spec?.options[0] ?? '')
}

export type MainAsk = {
  question: string
  /** 서버가 고른 보기 하나만 짓는 볼 내용의 보기(그 밖은 빈 글 — 두 보기를 함께 받음). */
  view: string
  asOf: string | null
  /** 단계 전환 거름 — 단계 전환일 때만. */
  stages?: readonly string[]
  schedule?: string
  confirmations?: readonly string[]
}

/** 이 창구로 부를 고른 값 — 볼 내용이 이 창구 몫이 아니면 null. 기준일은 그 보기가 쓸 때만, 단계 전환 거름은 단계 전환일 때만. */
export function useMainAsk(explore: ExploreQuery): MainAsk | null {
  const [question] = useScreenValue(SCREEN, 'question', TEXT.questions[0] as string)
  const [view] = useQuestionView(question)
  if (!MAIN_QUESTIONS.has(question)) return null
  const ask: MainAsk = {
    question,
    view: VIEW_ASKED.has(question) ? view : '',
    asOf: mainUses(question, view).asOf ? (explore.asOf ?? null) : null,
  }
  if (question !== TRANSITION) return ask
  return { ...ask, stages: explore.stages ?? [], schedule: explore.schedule ?? '전체', confirmations: explore.confirmations ?? [] }
}

export function mainSearch(source: Source, explore: ExploreQuery, ask: MainAsk, theme: string): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  if (explore.start) params.set('start', explore.start)
  if (explore.end) params.set('end', explore.end)
  if (explore.processes.length) params.set('processes', JSON.stringify(explore.processes))
  for (const [column, values] of Object.entries(explore.filters)) {
    if (values.length) params.set(`f.${column}`, JSON.stringify(values))
  }
  params.set('question', ask.question)
  if (ask.view) params.set('view', ask.view)
  if (ask.asOf) params.set('as_of', ask.asOf)
  // 단계 전환 거름(지금 카드 위젯 값 — 비면 싣지 않음).
  if (ask.stages?.length) params.set('stages', JSON.stringify(ask.stages))
  if (ask.schedule && ask.schedule !== '전체') params.set('schedule', ask.schedule)
  if (ask.confirmations?.length) params.set('confirmations', JSON.stringify(ask.confirmations))
  params.set('theme', theme)
  return `?${params.toString()}`
}

/** Main 의 가용대수 밖 볼 내용 한 결과 — 그 볼 내용을 볼 때만 부르고, 고르는 동안 앞 결과를 둔다(지금 회차처럼). `shown` 은 Main
 * 탭이 보이나 — 탭이 숨었다 다시 보이면 볼 내용 결과를 늘 한 번 다시 묻는다(avail-split (가) · useStaleWhenHidden). 「볼 내용」 을
 * 바꾸는 것은 탭을 숨기지 않아 그 거동은 그대로(그 볼 내용 몫 — staleTime 30초). */
export function useMainView(source: Source, explore: ExploreQuery, ask: MainAsk | null, theme: string, enabled: boolean, shown: boolean = enabled) {
  useStaleWhenHidden([SCREEN, 'main'], shown)
  const query = ask ? mainSearch(source, explore, ask, theme) : ''
  return useQuery({
    queryKey: [SCREEN, 'main', query],
    queryFn: () => getJson<ViewData>(`/views/available-equipment/main${query}`),
    staleTime: RECHECK_MS,
    placeholderData: (previous) => previous,
    enabled: enabled && ask !== null,
  })
}

type Text = { items: string[]; help?: string }

function text(data: ViewData | undefined, name: string): Text | undefined {
  return block<Text>(data, `${S}/${name}`)
}

/** 구획 제목(마크다운 ####) — 풍선이 있으면 제목 끝 물음표(지금 st.markdown help=). */
function Heading(props: { markdown: string; help?: string | undefined; value?: Text | undefined }) {
  const title = headingParts(props.markdown).text
  return (
    <div className="eq-heading-row">
      <h4 className="eq-heading">
        <span>{title}</span>
        <Help text={props.help} />
      </h4>
      {props.value ? (
        <span className="eq-heading-value eq-heading-push">
          {props.value.items[0]}
          <Help text={props.value.help} />
        </span>
      ) : null}
    </div>
  )
}

/** 평문 한 줄(st.caption) — 풍선이 있으면 끝 물음표. */
function Line(props: { line: Text }) {
  return (
    <p className="capa-caption">
      {props.line.items[0]}
      <Help text={props.line.help} />
    </p>
  )
}

/** 결과 상자 안 — 받은 덩이대로(호기 현황 상태 분포 · 호기 목록 · 생애주기 일정, 비가동 호기, Qual 일정 · 단계 전환). 고르는 동안은
 * 앞 결과가 남는다(받은 덩이로 그 볼 내용을 가린다 — 지금 회차처럼). */
export function MainResult(props: { data: ViewData | undefined; question: string; view: string; expression: string }) {
  const { data } = props
  const error = text(data, 'main.error')?.items[0]
  if (error) {
    return (
      <div className="eq-error" role="alert">
        {error}
      </div>
    )
  }
  // 「볼 내용」 을 그리다 난 오류 — 지금 render_data_error: 자리에는 「데이터 Error」 마크(빈 상태 글이면 회색 한 줄)만, 글은 사건
  // 알림 EQ-09(그 회차 알림 끝 — 화면 index 가 껍데기에 넘김).
  const dataError = block<{ code: string; mark: string | null; next: string | null; line: string | null }>(data, `${S}/main.data_error`)
  if (dataError) {
    return dataError.line ? (
      <p className="capa-caption">{dataError.line}</p>
    ) : (
      <DataErrorMark code={dataError.code} text={dataError.mark} next={dataError.next} testId="equipment_main_data_error" />
    )
  }
  const shown = text(data, 'qual.heading') ? QUAL : text(data, 'transition.heading') ? TRANSITION : null
  if (shown) {
    // 앞 볼 내용의 덩이가 남은 동안은 그 볼 내용의 첫 보기로 그린다.
    const view = shown === props.question ? props.view : (QUESTION_VIEWS[shown]?.options[0] ?? '')
    return <MoreResult data={data} question={shown} view={view} expression={props.expression} />
  }
  const unit = text(data, 'unit.heading')?.items[0]
  if (unit) {
    const label = headingParts(unit).text
    const list = block<TableBlock>(data, `${S}/unit.list`)
    const counts = block<TableBlock>(data, `${S}/unit.counts`)
    const figure = block<VegaPayload>(data, `${S}/unit.figure`) ?? null
    return (
      <>
        <Heading markdown={unit} value={text(data, 'unit.value')} />
        {list ? (
          <DataTable screen={SCREEN} name="unit_list" table={list} label={label} />
        ) : props.expression === TEXT.expressions[0] ? (
          <VegaFigure payload={figure} label={label} />
        ) : counts ? (
          <DataTable screen={SCREEN} name="unit_counts" table={counts} label={label} />
        ) : null}
      </>
    )
  }
  const lifecycle = text(data, 'lifecycle.heading')?.items[0]
  if (lifecycle) {
    const figure = block<FigurePayload>(data, `${S}/lifecycle.figure`)
    const empty = text(data, 'lifecycle.empty')
    const more = text(data, 'lifecycle.more')
    return (
      <>
        <Heading markdown={lifecycle} />
        {figure ? <PlotlyFigure figure={figure} label={headingParts(lifecycle).text} /> : null}
        {empty ? <Line line={empty} /> : null}
        {more ? <Line line={more} /> : null}
      </>
    )
  }
  const inactive = text(data, 'inactive.heading')
  if (inactive?.items[0]) {
    const table = block<TableBlock>(data, `${S}/inactive.table`)
    const empty = text(data, 'inactive.empty')
    return (
      <>
        <Heading markdown={inactive.items[0]} help={inactive.help} />
        {table ? <DataTable screen={SCREEN} name="inactive" table={table} label={headingParts(inactive.items[0]).text} /> : null}
        {empty ? <Line line={empty} /> : null}
      </>
    )
  }
  return null
}
