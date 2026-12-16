// Purpose: 제약 시뮬레이션 — 지금 앱 app_pages/constraint_simulation.py 의 「제약 영향」 모드와 같은 모습 · 동작(결정 9).
// 사이드바 「제약 시뮬레이션 조건」 카드(처음 펼침 — 모드 전환 · 대상 · 이 세션만 · 확보율 · 개조 · Cut-off · 견주기),
// 본문 요약 넷 → 월별 확보율 그래프(칸 클릭) → 월별 계산표(라벨 + 달 캔버스, 칸 클릭) → 가용이 모자란 달.
// 조건은 이 탭 메모리에만 두고(결정 7 — 저장하지 않음) 요청마다 질의로 보낸다. 수 · 글 · 그림은 모두 서버 덩이다(결정 4).
// 고른 달은 두 그림이 함께 짚는다 — 누르면 그 달로 다시 받는다(달 짚기가 그림에 구워짐).
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { ApiError, getJson } from '../../api/client.ts'
import type { AlertNote, Conditions as ShellConditions } from '../../api/types.ts'
import { PlotlyFigure, useDocumentTheme, type ChartPress, type FigurePayload } from '../../charts/index.ts'
import { SidebarCard } from '../../shell/slots.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { appStore, useApp } from '../../state/app.ts'
import { readScreenValue, useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { FOLLOWERS, sharedProcessStore, useSharedProcess } from '../../state/sharedProcess.ts'
import { SingleProcessPicker } from '../../shell/processField.tsx'
import { SHELL_TEXT } from '../../text/shell.ts'
import { Expander } from '../../ui/kit/Expander.tsx'
import { staleMark, useReadingNote } from '../../ui/stale.ts'
import {
  EMPTY_CONDITIONS,
  conditionSearch,
  pickHeld,
  pointMonth,
  settleMonth,
  applyPatch,
  handedProcess,
  type Arrival,
  type Conditions,
  type Patch,
} from './conditions.ts'
import './constraint.css'
import {
  Box,
  Caption,
  DateField,
  Help,
  InlineMarkdown,
  MultiSelect,
  NumberField,
  PresetNumber,
  ResetMark,
  Segmented,
  SelectField,
  Toggle,
} from './widgets.tsx'
import { useDraftMarkText } from '../../state/draftSource.ts'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { HScrollbar } from '../../ui/HScrollbar.tsx'
import { MonthRangeField } from '../../ui/stlike/MonthRangeField.tsx'
import { KpiCard, type KpiCompare, type KpiVerdict } from '../../ui/kit/KpiCard.tsx'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'

const SCREEN = 'constraint_simulation'
const TITLE = '제약 시뮬레이션'

const CARD = 'constraint_simulation'
const PATH = '/views/constraint-simulation'
/** 공용 공정 출처 이름(하나 따라감 — 지금 shared_process.FOLLOWERS 의 「제약 시뮬레이션」). */
const FOLLOW_NAME = FOLLOWERS.constraint_simulation?.name ?? TITLE

/** 지금 주소(경로 + 질의) — 공정 Capa 상세 머리 링크(`?process=`) · 뒤로 · 앞으로가 바꾼다. */
function subscribeAddress(notify: () => void): () => void {
  window.addEventListener('popstate', notify)
  return () => window.removeEventListener('popstate', notify)
}

function currentAddress(): string {
  return `${window.location.pathname}${window.location.search}`
}

type Option<T> = { value: T; text: string }
type Preset = Parameters<typeof PresetNumber>[0]['field']
type Card = {
  items: string[]
  label: string
  icon: string
  stopped?: string
  mode?: { label: string; options: Option<string>[]; help: string; value: string }
  product?: { label: string; help: string; options: string[]; value: string | null; disabled: boolean }
  product_mark?: string
  period?: {
    /** 시작 · 끝 한 벌인 달 값 칸의 이름 · 고를 달이 없어 잠긴 까닭. */
    label: string
    locked_help: string
    options: Option<number>[]
    start: number | null
    end: number | null
    edited: boolean
    disabled: boolean
    moved?: string
    /** 기본값을 떠난 칸 표지(개편 grid-31) — 시작(제품 첫 소요 달) · 끝(보이는 마지막 달)과 다르게 보낸 칸. */
    reset?: { start: boolean; end: boolean; help: string }
  }
  session?: { text: string; help: string }
  target?: Preset
  general?: Preset
  home_caption?: string
  modify?: { label: string; help: string; value: boolean }
  mod_days?: Preset
  held?: {
    label: string
    options: Option<string>[]
    value: string[]
    disabled: boolean
    placeholder: string
    help: string
    caption?: string
    dropped?: string
    idle?: boolean
  }
  owned?: { label: string; help: string; value: number; min: number; max: number; disabled: boolean }
  new_units?: { label: string; help: string; value: boolean; disabled: boolean; caption?: string }
  new_since?: { label: string; value: string; disabled: boolean; help: string }
  cutoff?: { text: string; help: string }
  proportional?: { label: string; help: string; value: boolean }
  s_units?: { label: string; help: string; value: number; min: number; max: number }
  s_days?: Preset
  s_concurrent?: Preset
  s_start?: { label: string; help: string; options: Option<number>[]; value: number }
  s_deadline?: { label: string; help: string; options: Option<number>[]; value: number }
  s_aligned?: { label: string; help: string; value: boolean }
  s_margin?: Preset
  s_objective?: { label: string; help: string; options: Option<string>[]; value: string; disabled: boolean }
}
type ScheduleList = { title: string; help: string; lines: string[]; empty: string | null }
type Shortfall = { title: string; lines: string[] }
type Kpi = {
  label: string
  value: string
  note: string | null
  tone: string
  help: string | null
  key: string
  /** 개편 views-19 — 기존 제품 최저 확보율 칸의 판정 글자 · 비교(확보 기준 · 경고 기준 대비). */
  verdict?: KpiVerdict | null
  compare?: KpiCompare[] | null
}
type Frame = { title: string; help: string; min_width: number }
type SheetFrame = {
  title: string
  help: string
  label_width: number
  narrow_label_width: number
  narrow_max: number
  month_width: number
  visible_months: number
  months: number[]
  height: number
}
type Short = { title: string; help: string; line: string | null; months: string[]; overdrawn: string[] }
type Resolved = {
  process: string | null
  processes: Option<string>[]
  product: string | null
  start: number | null
  end: number | null
  month?: number
  month_picked?: boolean
  held?: string[]
  mode?: 'constraint' | 'schedule'
  s_start?: number
  s_deadline?: number
  s_objective?: 'earliest' | 'even'
}
type View = { blocks: Record<string, unknown>; meta: { resolved?: Resolved; today: string } }

function block<T>(view: View | undefined, name: string): T | undefined {
  return view?.blocks[`${SCREEN}/${name}`] as T | undefined
}

// 카드는 처음 펼친 채 선다(모드 전환이 그 안 — 지금 condition_card(default=True)). 한 번 접으면 그 값을 따른다.
if (readScreenValue<boolean | undefined>(SCREEN, `card.${CARD}`, undefined) === undefined) {
  writeScreenValue(SCREEN, `card.${CARD}`, true)
}

function useConstraintView(search: string, enabled: boolean) {
  return useQuery({
    queryKey: [SCREEN, 'view', search],
    queryFn: () => getJson<View>(`${PATH}?${search}`),
    enabled,
    staleTime: 30_000,
    // 조건 · 달을 바꾸는 동안 앞 결과를 두어 그림 상자가 비지 않게(빈 상자로 깜빡이지 않게).
    placeholderData: keepPreviousData,
  })
}

/** 요약 칸 — 공용 KPI 칸 부품(개편 views-19). */
function Metric(props: { item: Kpi }) {
  const { item } = props
  return <KpiCard look="card" item={item} dataKey={item.key} className="cs-metric" labelClass="cs-metric-label" noteClass="cs-metric-note" help={<Help text={item.help} />} labelSpan />
}

export function SheetCanvas(props: {
  frame: SheetFrame
  labels: FigurePayload | null
  months: FigurePayload | null
  onPress: (press: ChartPress) => void
}) {
  const { frame } = props
  const scroll = useRef<HTMLDivElement>(null)
  const width = frame.months.length * frame.month_width
  return (
    <div
      className="cs-sheet"
      style={
        {
          '--cs-label-width': `${frame.label_width}px`,
          '--cs-label-width-narrow': `${frame.narrow_label_width}px`,
          '--cs-month-region': `${frame.visible_months * frame.month_width}px`,
        } as React.CSSProperties
      }
    >
      <div className="cs-sheet-labels">
        <PlotlyFigure figure={props.labels} label={`${frame.title} 라벨`} />
      </div>
      <div className="cs-sheet-months">
        {/* 위 손수 가로 막대(지금 horizontal_scrollbar — ui/HScrollbar), 달 칸 상자 자체 막대는 숨김. */}
        <HScrollbar target={scroll} dataKey="constraint_sheet_scrollbar" />
        <div className="cs-sheet-scroll" ref={scroll}>
          <div style={{ width }}>
            <PlotlyFigure figure={props.months} label={frame.title} onPress={props.onPress} />
          </div>
        </div>
      </div>
    </div>
  )
}

export default function ConstraintSimulation() {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const resolved = useApp((state) => state.resolved)
  const theme = useDocumentTheme()
  const [conditions, setConditions] = useScreenValue<Conditions>(SCREEN, 'conditions', EMPTY_CONDITIONS)
  // 보유 호기 고름은 공정마다 — 질의에는 지금 공정 몫만 싣는다. 공정은 서버가 정한 값(되받은 값)을 쓴다.
  const [lastProcess, setLastProcess] = useScreenValue<string | null>(SCREEN, 'resolved.process', null)
  const process = conditions.process ?? lastProcess
  // 주소 넘겨받기(공정 Capa 상세 머리 링크 `?process=`) — 들어온 길이 이긴다. 방문은 이 화면에 들어올 때마다 하나(다른 화면에
  // 다녀오면 새 방문 — 지금 page_visit). 넘겨받은 공정은 한 번 적용하고 주소에서 지운다(지금 CONSTRAINT_QUERY_SEEN_KEY — 같은
  // 방문의 다음 회차 · 탭 줄로 돌아옴이 다시 적용하지 않게). 다른 공정을 고르면 방문 표지가 걷힌다(CS-03 해소).
  const address = useSyncExternalStore(subscribeAddress, currentAddress)
  const entered = useRef(false)
  const visitRef = useRef({ here: false, visit: 0 })
  // 넘겨받은 인자를 지운 주소(replaceState) — 그 주소로 다시 그리는 회차는 같은 방문이다.
  const replacedRef = useRef<string | null>(null)
  const [visit, setVisit] = useState(0)
  const [arrival, setArrival] = useState<Arrival | null>(null)
  // 넘겨받은 주소를 아직 적용하지 않은 동안은 묻지 않는다 — 기본 공정 계산을 한 번 더 하지 않게.
  const [appliedAddress, setAppliedAddress] = useState<string | null>(null)
  const pending = handedProcess(address, `/${SCREEN}`) !== null && appliedAddress !== address
  useEffect(() => {
    const path = `/${SCREEN}`
    if (address.split('?')[0]?.replace(/\/+$/, '') !== path) return
    const leave = () => {
      visitRef.current = { ...visitRef.current, here: false }
    }
    if (replacedRef.current === address) {
      replacedRef.current = null
      visitRef.current = { ...visitRef.current, here: true }
      return leave
    }
    let current = visitRef.current.visit
    if (!visitRef.current.here) {
      current += 1
      visitRef.current = { here: true, visit: current }
      setVisit(current)
    }
    const handed = handedProcess(address, path)
    if (handed) {
      // 공용 공정 따라가기는 이번 값을 본 것으로 친다(지금 follow_single entered — 넘겨받은 공정이 이긴다).
      entered.current = true
      const locked = readScreenValue<string | null>(SCREEN, 'locked_from', null) === handed
      writeScreenValue(SCREEN, 'locked_from', null)
      setArrival({ process: handed, token: `${Date.now().toString(36)}-${current}`, locked, visit: current })
      setConditions(applyPatch(readScreenValue<Conditions>(SCREEN, 'conditions', EMPTY_CONDITIONS), { process: handed }))
      setAppliedAddress(address)
      replacedRef.current = path
      window.history.replaceState(null, '', path)
    }
    // 화면을 떠나면(숨음 — 다른 탭) 방문이 끝난다.
    return leave
  }, [address, setConditions])
  // 다른 공정을 고르거나(되돌아와도 다시 서지 않는다) 방문이 끝나면 넘겨받은 표지를 걷는다(지금 locked_arrival_label 의 pop).
  if (arrival && ((process !== null && arrival.process !== process) || arrival.visit !== visit)) setArrival(null)
  const live = arrival && arrival.visit === visit && arrival.process === process ? arrival : null
  // 앱 전체 UPEH 가정 % — 공정 Capa 상세 state.ts 의 shared::upeh_assumption 칸(비면 100 — 꺼짐).
  const [upehHeld] = useScreenValue<{ percent?: number } | null>('shared', 'upeh_assumption', null)
  const upeh = typeof upehHeld?.percent === 'number' ? upehHeld.percent : null
  // 탭 편집본 표지(저장 전 적용 편집)가 바뀌면 계산 대상(draft · revision)을 다시 고른다.
  const draft = useDraftMarkText()
  const search = useMemo(
    () => conditionSearch({ revision, period }, conditions, theme, process, live, upeh),
    // oxlint-disable-next-line react-hooks/exhaustive-deps, react/memo-dependencies -- draft 는 conditionSearch 가 읽는 표지(계산 대상)다.
    [revision, period, conditions, theme, process, live, upeh, draft],
  )
  const view = useConstraintView(search, resolved && !pending)
  const data = view.data
  const meta = data?.meta.resolved

  // 공용 공정 하나 따라가기 — 값이 바뀐 뒤 이 화면이 처음 보인 때, 공용 값이 하나이고 이 목록에 있으면 그 공정을 연다(여럿이면 보던
  // 공정). 바깥 틀 표지(그린 선택지 · 지금 공정)도 적는다.
  const sharedVersion = useSharedProcess((state) => state.version)
  useEffect(() => {
    const store = sharedProcessStore.getState()
    if (!data || view.isPlaceholderData || !meta || store.version !== sharedVersion) return
    const values = (meta.processes ?? []).map((option) => option.value)
    store.noteDrawn(FOLLOW_NAME, 'single', values, meta.process)
    const followed = store.followSingle(FOLLOW_NAME, values, entered.current)
    entered.current = false
    if (followed !== null && followed !== meta.process) {
      setConditions(applyPatch(readScreenValue<Conditions>(SCREEN, 'conditions', EMPTY_CONDITIONS), { process: followed }))
    }
  }, [data, view.isPlaceholderData, meta, sharedVersion, setConditions])

  useEffect(() => {
    // 앞 조건의 응답(조건을 바꾸는 동안 두는 자리 채움)으로는 아무것도 고치지 않는다 — 지금 질의의 답만 읽는다.
    if (!data || view.isPlaceholderData) return
    const shell = block<ShellConditions>(data, 'conditions')
    // 공정 줄도 껍데기 조건 패널이 그린다 — 그 칸을 누르면 이 화면의 공정 판(ProcessPicker)이 뜬다(지금 render_process_choice).
    if (shell) appStore.getState().noteConditions(SCREEN, shell)
    const notes = block<{ items: AlertNote[] }>(data, 'alerts')?.items ?? []
    alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
    if (meta?.process && meta.process !== lastProcess) setLastProcess(meta.process)
    if (!meta) return
    // 보낸 공정 · 제품이 선택지에 없어 서버가 기본값을 골랐으면 그 값을 적는다(지금 prune_choice — 되쓰기).
    // 누른 달이 보이는 달 밖으로 나가면 걷는다 — 다시 영향 시작 달을 따른다(settle_selected_month).
    // 서버가 그 칸을 이번에 정한 때만 고친다 — 멈춘 갈래 · 다른 모드 응답에 없는 칸은 그대로 둔다(지금 세션 칸처럼).
    const has = (key: keyof Resolved) => Object.prototype.hasOwnProperty.call(meta, key)
    let next = conditions
    if (next.process !== undefined && has('process') && meta.process !== next.process) {
      next = applyPatch(next, { process: meta.process ?? undefined })
    }
    if (next.product !== undefined && has('product') && meta.product !== next.product) {
      next = applyPatch(next, { product: meta.product ?? undefined })
    }
    if (next.month !== undefined && has('month_picked') && !meta.month_picked) next = settleMonth(next, false)
    // 개조 일정 시작 · 기한 · 목적 — 선택지 밖이면 서버가 「내일」 · 「없음」 · 「가장 빨리」 로 고른다(settle_choice ·
    // settle_objective — 되쓰기).
    if (next.sStart !== undefined && has('s_start') && meta.s_start !== next.sStart) next = applyPatch(next, { sStart: meta.s_start })
    if (next.sDeadline !== undefined && has('s_deadline') && meta.s_deadline !== next.sDeadline) {
      next = applyPatch(next, { sDeadline: meta.s_deadline })
    }
    if (next.sObjective !== undefined && has('s_objective') && meta.s_objective !== next.sObjective) {
      next = applyPatch(next, { sObjective: meta.s_objective })
    }
    if (next !== conditions) setConditions(next)
  }, [data, view.isPlaceholderData, meta, lastProcess, setLastProcess, conditions, setConditions])

  const card = block<Card>(data, 'card')
  const update = (patch: Patch) => setConditions(applyPatch(conditions, patch))
  const pressMonth = (press: ChartPress) => {
    const month = press.points.map((point) => pointMonth(point.customdata)).find((value) => value !== null)
    if (month !== undefined && month !== null && month !== conditions.month) update({ month })
  }

  const kpis = block<{ items: Kpi[] }>(data, 'kpis')?.items ?? []
  const chart = block<FigurePayload>(data, 'chart') ?? null
  const chartFrame = block<Frame>(data, 'chart.frame')
  const sheetFrame = block<SheetFrame>(data, 'sheet.frame')
  const short = block<Short>(data, 'short')
  const header = block<{ items: string[] }>(data, 'header')
  const error = block<{ code: string; mark: string | null; next: string | null; line: string | null }>(data, 'error')
  const empty = block<{ items: string[]; help?: string }>(data, 'empty')
  const note = block<{ items: string[] }>(data, 'note')
  const shortfall = block<Shortfall>(data, 'schedule.shortfall')
  const scheduleList = block<ScheduleList>(data, 'schedule.list')

  // 다시 읽는 동안 사이드바 화면 줄 — 지금 앱은 사이드바 화면 줄을 계산 앞에 그려 회차 동안 진하다 — 앞 줄만 남긴다(ui/stale.ts 「다시 읽는 중」).
  useReadingNote(SCREEN, staleMark(view), 'keep')
  return (
    // 다시 읽는 동안(공정 · 조건을 바꿔 앞 판을 둔 채 받기) 앞 판을 0.3초 뒤 흐린다 — 지금 앱 낡음 흐림(ui/stale.ts).
    <div className="capa-constraint-simulation cs-screen" data-testid="constraint-simulation" aria-busy={view.isFetching || undefined} data-stale={staleMark(view)}>
      <h1 className="cs-title">{block<{ items: string[] }>(data, 'title')?.items[0] ?? TITLE}</h1>
      {card ? (
        <ConditionCard
          card={card}
          meta={meta}
          conditions={conditions}
          update={update}
          set={setConditions}
          today={data?.meta.today}
        />
      ) : null}
      {meta?.processes?.length ? (
        <SingleProcessPicker
          options={meta.processes.map((option): [string, string] => [option.value, option.text])}
          current={meta.process}
          onPick={(value) => {
            // 판에서 사용자가 직접 고른 공정만 공용 값을 그 하나로 바꾼다(지금 pick_single).
            sharedProcessStore
              .getState()
              .pickSingle(FOLLOW_NAME, value, Object.fromEntries(meta.processes.map((option) => [option.value, option.text])))
            update({ process: value })
          }}
        />
      ) : null}
      {view.isError ? (
        <div className="capa-data-error" role="alert">
          {(view.error instanceof ApiError ? view.error.detail : null) ?? SHELL_TEXT.failed}
        </div>
      ) : null}
      {header?.items[0] ? (
        <p className="cs-header-line">
          <InlineMarkdown text={header.items[0]} />
        </p>
      ) : null}
      {error?.mark ? (
        <DataErrorMark code={error.code} text={error.mark} next={error.next} />
      ) : null}
      {error?.line ? <EmptyLine look="line">{error.line}</EmptyLine> : null}
      {empty ? <Caption text={empty.items[0] ?? ''} help={empty.help ?? null} className="cs-empty" /> : null}
      {note ? <Caption text={note.items[0] ?? ''} className="cs-empty" /> : null}
      {kpis.length ? (
        <div className="capa-metric-row cs-kpis" data-key="constraint_sim_kpis">
          {kpis.map((item) => (
            <Metric key={item.label} item={item} />
          ))}
        </div>
      ) : null}
      {shortfall ? (
        <section className="cs-box" data-key="constraint_sim_sched_shortfall">
          <p className="cs-box-title">
            <InlineMarkdown text={shortfall.title} />
          </p>
          <ul className="cs-lines">
            {shortfall.lines.map((line) => (
              <li key={line}>
                <InlineMarkdown text={line} />
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      {chartFrame ? (
        <Box name="constraint_sim_chart_card" title={chartFrame.title} help={chartFrame.help}>
          <div className="cs-chart-scroll">
            <div style={{ minWidth: chartFrame.min_width }}>
              <PlotlyFigure figure={chart} label={chartFrame.title} onPress={pressMonth} />
            </div>
          </div>
        </Box>
      ) : null}
      {sheetFrame ? (
        <Box name="constraint_sim_sheet_card" title={sheetFrame.title} help={sheetFrame.help}>
          <SheetCanvas
            frame={sheetFrame}
            labels={block<FigurePayload>(data, 'sheet.labels') ?? null}
            months={block<FigurePayload>(data, 'sheet.months') ?? null}
            onPress={pressMonth}
          />
        </Box>
      ) : null}
      {short ? <ShortMonths short={short} /> : null}
      {scheduleList ? (
        <Box name="constraint_sim_sched_list" title={scheduleList.title} help={scheduleList.help}>
          {scheduleList.empty ? <Caption text={scheduleList.empty} /> : null}
          {scheduleList.lines.map((line) => (
            <p key={line} className="cs-batch">
              <InlineMarkdown text={line} />
            </p>
          ))}
        </Box>
      ) : null}
    </div>
  )
}

function ShortMonths(props: { short: Short }) {
  const { short } = props
  const [open, setOpen] = useScreenValue(SCREEN, 'short.open', false)
  return (
    <Box name="constraint_sim_short" title={short.title} help={short.help}>
      {short.line ? <Caption text={short.line} /> : null}
      {short.months.length ? (
        <Expander look="cs" label="달마다 보기" open={open} onToggle={setOpen}>
          {short.months.map((line) => (
            <Caption key={line} text={line} />
          ))}
        </Expander>
      ) : null}
      {short.overdrawn.map((line) => (
        <Caption key={line} text={`:material/warning: ${line}`} />
      ))}
    </Box>
  )
}

/** 제약 기간 — 시작 · 끝 한 벌인 달 값 칸. 고치면 두 달을 함께 보내고(그 뒤로 제품 첫 소요 달을 따라가지 않음), 이름 곁 ↺ 하나가 두 칸을
 *  함께 비워 다시 따라간다(개편 grid-31 — 기본값을 떠난 회차에만 선다). 시작 ≤ 끝은 판이 지킨다. */
export function PeriodField(props: { period: NonNullable<Card['period']>; today: string | null | undefined; update: (patch: Patch) => void }) {
  const { period, update } = props
  const box = useRef<HTMLDivElement>(null)
  const left = period.reset?.start || period.reset?.end
  return (
    <div ref={box} className="cs-field">
      <MonthRangeField
        label={period.label}
        start={period.start}
        end={period.end}
        options={period.options.map((option) => option.value)}
        today={props.today}
        disabled={period.disabled}
        lockedHelp={period.locked_help}
        onApply={(start, end) => update({ start, end })}
        mark={
          <ResetMark
            name="constraint_sim_period"
            label={period.label}
            reset={
              left && period.reset
                ? {
                    help: period.reset.help,
                    onReset: () => update({ start: undefined, end: undefined }),
                    focus: () => box.current?.querySelector<HTMLButtonElement>('.capa-date-field')?.focus(),
                  }
                : null
            }
          />
        }
        name="constraint_sim_period"
      />
    </div>
  )
}

function ConditionCard(props: {
  card: Card
  meta: Resolved | undefined
  conditions: Conditions
  update: (patch: Patch) => void
  set: (next: Conditions) => void
  /** 서버 업무 오늘(meta.today) — 달 판의 「이번 달부터」. */
  today: string | null | undefined
}) {
  const { card, meta, conditions, update } = props
  const process = meta?.process ?? null
  return (
    <>
    <SidebarCard screen={SCREEN} name={CARD} label={card.label} icon={card.icon}>
      {card.stopped ? <Caption text={card.stopped} /> : null}
      {card.mode ? (
        <Segmented
          name="constraint_sim_mode"
          label={card.mode.label}
          help={card.mode.help}
          options={card.mode.options}
          value={card.mode.value}
          onChange={(value) => update({ mode: value === 'schedule' ? 'schedule' : undefined })}
        />
      ) : null}
      {card.s_units ? <ScheduleCard card={card} update={update} /> : null}
      {card.product ? (
        <>
          <Caption text="**대상**" />
          <SelectField
            name="constraint_sim_product"
            label={card.product.label}
            help={card.product.help}
            options={card.product.options.map((value) => ({ value, text: value }))}
            value={card.product.value}
            disabled={card.product.disabled}
            onChange={(value) => update({ product: value })}
          />
          {card.product_mark ? <Caption text={card.product_mark} /> : null}
        </>
      ) : null}
      {card.period ? (
        <>
          <PeriodField period={card.period} today={props.today} update={update} />
          {card.period.moved ? <Caption text={card.period.moved} /> : null}
        </>
      ) : null}
      {card.session ? <Caption text={card.session.text} help={card.session.help} /> : null}
      {card.target ? (
        <>
          <Caption text="**확보율**" />
          <PresetNumber
            name="constraint_sim_target"
            field={card.target}
            onChange={(value) => update({ target: value ?? undefined })}
            onReset={() => update({ target: undefined })}
          />
        </>
      ) : null}
      {card.general ? (
        <PresetNumber
          name="constraint_sim_general"
          field={card.general}
          onChange={(value) => update({ general: value === null ? 'home' : value })}
          onReset={() => update({ general: undefined })}
        />
      ) : null}
      {card.home_caption ? <Caption text={card.home_caption} /> : null}
      {card.modify ? (
        <>
          <Caption text="**개조**" />
          <Toggle
            name="constraint_sim_modify"
            label={card.modify.label}
            help={card.modify.help}
            value={card.modify.value}
            onChange={(value) => update({ modify: value })}
          />
        </>
      ) : null}
      {card.mod_days ? (
        <PresetNumber
          name="constraint_sim_mod_days"
          field={card.mod_days}
          onChange={(value) => update({ modDays: value ?? undefined })}
          onReset={() => update({ modDays: undefined })}
        />
      ) : null}
      {card.held ? (
        <>
          <MultiSelect
            name="constraint_sim_held_units"
            label={card.held.label}
            help={card.held.help}
            options={card.held.options}
            value={card.held.value}
            placeholder={card.held.placeholder}
            disabled={card.held.disabled}
            onChange={(units) => {
              if (process) props.set(pickHeld(conditions, process, units))
            }}
          />
          {card.held.caption ? <Caption text={card.held.caption} /> : null}
          {card.held.dropped ? <Caption text={card.held.dropped} /> : null}
        </>
      ) : null}
      {card.owned ? (
        <NumberField
          name="constraint_sim_owned_units"
          label={card.owned.label}
          help={card.owned.help}
          value={card.owned.value}
          min={card.owned.min}
          max={card.owned.max}
          step={1}
          disabled={card.owned.disabled}
          onCommit={(value) => update({ owned: Math.round(value) })}
        />
      ) : null}
      {card.new_units ? (
        <Toggle
          name="constraint_sim_new_units"
          label={card.new_units.label}
          help={card.new_units.help}
          value={card.new_units.value}
          disabled={card.new_units.disabled}
          onChange={(value) => update({ newUnits: value })}
        />
      ) : null}
      {card.new_since ? (
        <DateField
          name="constraint_sim_new_since"
          label={card.new_since.label}
          help={card.new_since.help}
          value={card.new_since.value}
          disabled={card.new_since.disabled}
          onChange={(value) => update({ newSince: value })}
        />
      ) : null}
      {card.new_units?.caption ? <Caption text={card.new_units.caption} /> : null}
      {card.cutoff ? <Caption text={card.cutoff.text} help={card.cutoff.help} /> : null}
      {card.proportional ? (
        <>
          <Caption text="**견주기**" />
          <Toggle
            name="constraint_sim_proportional"
            label={card.proportional.label}
            help={card.proportional.help}
            value={card.proportional.value}
            onChange={(value) => update({ proportional: value })}
          />
        </>
      ) : null}
    </SidebarCard>
    </>
  )
}

/** 「개조 일정」 모드 카드 나머지(지금 modification_schedule_view._render_conditions 차례) — 이 세션만 · 개조 · 일정 · 기준 ·
 *  Cut-off. 기준 확보율은 제약 영향 모드와 한 값이다. */
function ScheduleCard(props: { card: Card; update: (patch: Patch) => void }) {
  const { card, update } = props
  return (
    <>
      {card.session ? <Caption text={card.session.text} help={card.session.help} /> : null}
      <Caption text="**개조**" />
      {card.s_units ? (
        <NumberField
          name="constraint_sim_sched_units"
          label={card.s_units.label}
          help={card.s_units.help}
          value={card.s_units.value}
          min={card.s_units.min}
          max={card.s_units.max}
          step={1}
          onCommit={(value) => update({ sUnits: Math.round(value) })}
        />
      ) : null}
      {card.s_days ? (
        <PresetNumber name="constraint_sim_sched_days" field={card.s_days} onChange={(value) => update({ sDays: value ?? undefined })} />
      ) : null}
      {card.s_concurrent ? (
        <PresetNumber
          name="constraint_sim_sched_concurrent"
          field={card.s_concurrent}
          onChange={(value) => update({ sConcurrent: value === null ? 'none' : value })}
        />
      ) : null}
      <Caption text="**일정**" />
      {card.s_start ? (
        <SelectField
          name="constraint_sim_sched_start"
          label={card.s_start.label}
          help={card.s_start.help}
          options={card.s_start.options}
          value={card.s_start.value}
          onChange={(value) => update({ sStart: value })}
        />
      ) : null}
      {card.s_deadline ? (
        <SelectField
          name="constraint_sim_sched_deadline"
          label={card.s_deadline.label}
          help={card.s_deadline.help}
          options={card.s_deadline.options}
          value={card.s_deadline.value}
          onChange={(value) => update({ sDeadline: value })}
        />
      ) : null}
      {card.s_aligned ? (
        <Toggle
          name="constraint_sim_sched_aligned"
          label={card.s_aligned.label}
          help={card.s_aligned.help}
          value={card.s_aligned.value}
          onChange={(value) => update({ sAligned: value })}
        />
      ) : null}
      <Caption text="**기준**" />
      {card.general ? (
        <PresetNumber
          name="constraint_sim_general"
          field={card.general}
          onChange={(value) => update({ general: value === null ? 'home' : value })}
        />
      ) : null}
      {card.home_caption ? <Caption text={card.home_caption} /> : null}
      {card.s_margin ? (
        <PresetNumber name="constraint_sim_sched_margin" field={card.s_margin} onChange={(value) => update({ sMargin: value ?? undefined })} />
      ) : null}
      {card.s_objective ? (
        <div className="cs-field" data-key="constraint_sim_sched_objective">
          <div className="cs-label">
            <span>{card.s_objective.label}</span>
            <Help text={card.s_objective.help} />
          </div>
          <Segmented
            name="constraint_sim_sched_objective_switch"
            label={card.s_objective.label}
            options={card.s_objective.options}
            value={card.s_objective.value}
            disabled={card.s_objective.disabled}
            onChange={(value) => update({ sObjective: value === 'even' ? 'even' : 'earliest' })}
          />
        </div>
      ) : null}
      {card.cutoff ? <Caption text={card.cutoff.text} help={card.cutoff.help} /> : null}
    </>
  )
}
