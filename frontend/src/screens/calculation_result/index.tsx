// Purpose: 산출 결과 — 지금 앱 app_pages/calculation_result.py 와 같은 꼴.
// 안쪽 탭 셋(대당 Capa · 소요대수 · 확보율), 사이드바 「표 조건」
// 카드 하나를 열린 탭이 채우고(대당 Capa: 표시 방식 · 집계 수준 / 소요대수: 상세 · 필터 지우기 · 분류 칸 거름 / 확보율: 카드 없음),
// 조회 조건 패널의 공용 공정 칸이 세 탭에 걸린다. 탭 본문은 표 제목 줄(제목 · 「계산 밖 n공정」 표지 + 풍선 · 「내려받기 ▾」) →
// 계층 월 표, 소요대수 상세는 「표시 범위」 60줄씩, 확보율은 접힌 「히트맵」. 알림(HM-02 · ST-14 · ST-15 · ST-21 · ST-22 · ST-01 ·
// ST-20)은 서버가 지어 덩이로 내리고 화면은 알림 칸에 넘기기만 한다. 그리는 값 · 글은 모두 서버 덩이(지문 등록표 id)다(결정 4).
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { ApiError } from '../../api/client.ts'
import type { Source } from '../../api/queries.ts'
import type { AlertNote, Conditions, TableBlock } from '../../api/types.ts'
import { FIGURE_ROUTES, PlotlyFigure, figureBlock, useFigureBundle, useHeldFigure, type FigureQuery } from '../../charts/index.ts'
import { screenOwns } from '../../shell/ScreenHost.tsx'
import { SidebarCard } from '../../shell/slots.tsx'
import { StopPanel } from '../../shell/StopPanel.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { appStore, useApp } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { sharedProcessStore, useSharedProcess } from '../../state/sharedProcess.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { staleMark, useReadingNote } from '../../ui/stale.ts'
import { listFileHref, tabFileHref, useCalculationTab, type TabConditions, type TabSlug } from './api.ts'
import './calc.css'
import {
  DownloadButton,
  DownloadMenu,
  Expander,
  HelpTip,
  InnerTabs,
  MultiSelect,
  Segmented,
  SelectBox,
  Toggle,
  WideButton,
} from './controls.tsx'
import { MonthTable, type MonthTableBlock } from './MonthTable.tsx'
import { ProcessPicker, type PickerTexts } from './ProcessPicker.tsx'
import { sourceText, useDraftMarkText } from '../../state/draftSource.ts'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'

const SCREEN = 'calculation_result'
const CARD = 'calculation_result'
const TITLE = '산출 결과'

type Blocks = Record<string, unknown>
type Texts = {
  download: string
  csv: string
  /** 「내려받기 ▾」 메뉴 안 CSV 항목 — 메뉴 밖 홑 단추 · 제외 목록 단추는 `csv`. */
  csv_menu: string
  sheet: string
  page: string
  placeholder: string
  select_all: string
  heatmap: string
  picker: PickerTexts
}
type TabsBlock = { items: string[]; icons: string[]; slugs: TabSlug[]; open: string }
type Heading = { title: string; caption?: string; help?: string; files: { csv: string; xlsx?: string } }
type ErrorBlock = { code: string; mark: string | null; next: string | null; line: string | null }
type ProcessRow = Conditions['rows'][number] & {
  screen?: string
  disabled?: boolean
  options?: string[]
  texts?: string[]
  selected?: string[]
}
type UnitCard = {
  items: string[]
  icon: string
  view: { label: string; options: string[]; value: string; help: string }
  level: { label: string; options: string[]; value: string; disabled: boolean; help: string | null }
}
type RequiredCard = {
  items: string[]
  icon: string
  detail: { label: string; value: boolean }
  reset: string
  filters: { column: string; label: string; options: string[]; texts: string[]; selected: string[] }[]
}
type ListBlock = TableBlock & { title: string; file: string; tab: string; index: number }

function pick<T>(blocks: Blocks | undefined, name: string): T | undefined {
  return blocks?.[`${SCREEN}${name.startsWith('@') ? '' : '/'}${name}`] as T | undefined
}

function ErrorMark(props: { error: ErrorBlock }) {
  return (
    <>
      {props.error.mark ? (
        // 자리에는 마크만 — 글은 ST-20 알림(알림창 · Alarm)으로만 간다(지금 data_error_mark).
        <DataErrorMark code={props.error.code} text={props.error.mark} next={props.error.next} />
      ) : null}
      {props.error.line ? <EmptyLine look="line">{props.error.line}</EmptyLine> : null}
    </>
  )
}

function HeadingRow(props: {
  heading: Heading
  texts: Texts
  tab: TabSlug
  source: Source
  conditions: TabConditions
  page?: MonthTableBlock['page'] | undefined
  onPage?: ((index: number) => void) | undefined
}) {
  const { heading, texts, tab, source, conditions } = props
  const csv = { label: texts.csv, href: tabFileHref(source, tab, conditions, 'csv'), file: heading.files.csv }
  return (
    <div className="calc-heading" data-key={`table_heading_row_${tab}`}>
      <h3 className="calc-heading-title">{heading.title}</h3>
      {heading.caption ? (
        <span className="calc-heading-caption" data-key="outside_calculation_mark">
          {heading.caption}
          <HelpTip text={heading.help} />
        </span>
      ) : null}
      {heading.files.xlsx ? (
        <DownloadMenu
          name={`download_menu_${tab}`}
          label={texts.download}
          items={[{ ...csv, label: texts.csv_menu }, { label: texts.sheet, href: tabFileHref(source, tab, conditions, 'xlsx'), file: heading.files.xlsx }]}
        />
      ) : (
        <DownloadButton name={`download_${tab}_csv`} label={csv.label} href={csv.href} file={csv.file} />
      )}
      {props.page && props.onPage ? (
        <SelectBox
          name="required_equipment_detail_table_page"
          label={texts.page}
          collapsed
          width={180}
          options={props.page.options.map((_, index) => String(index))}
          texts={props.page.options}
          value={String(props.page.index)}
          onPick={(value) => props.onPage?.(Number(value))}
        />
      ) : null}
    </div>
  )
}

function Lists(props: { lists: ListBlock[] | undefined; source: Source; csvLabel: string | undefined }) {
  const [open, setOpen] = useScreenValue<Record<string, boolean>>(SCREEN, 'lists.open', {})
  return (
    <>
      {(props.lists ?? []).map((list) => {
        const key = `${list.tab}.${list.index}`
        return (
          <Expander
            key={key}
            name={`exclusion_list_${key}`}
            label={list.title}
            open={open[key] ?? false}
            onToggle={(value) => setOpen({ ...open, [key]: value })}
          >
            {/* 지금 render_exclusion_table — 원본 CSV 단추 → (표 도구 막대 띄움) → 표시명 표. */}
            <div className="calc-list-tools">
              <DownloadButton
                full
                name={`download_exclusion_list_${key}_csv`}
                label={props.csvLabel ?? 'CSV 내려받기'}
                href={listFileHref(props.source, list.tab, list.index)}
                file={list.file}
              />
            </div>
            <DataTable screen={SCREEN} name={`list_${key}`} table={list} label={list.title} />
          </Expander>
        )
      })}
    </>
  )
}

/** 히트맵 그림 창구 질의 — 펼친 상자와 앞서 받아 두기(CalculationResult)가 같은 키를 쓴다. */
function heatmapQuery(source: Source, processes: string[]): FigureQuery {
  return {
    source: source.revision ? sourceText(source.revision) : undefined,
    from: source.period ? String(source.period[0]) : undefined,
    to: source.period ? String(source.period[1]) : undefined,
    process: processes,
  }
}

function Heatmap(props: { source: Source; processes: string[]; label: string; open: boolean }) {
  const route = FIGURE_ROUTES.securementHeatmap
  // 탭 편집본 표지가 바뀌면 다시 그려 계산 대상(draft · revision)을 다시 고른다.
  useDraftMarkText()
  const bundle = useFigureBundle(route.path, heatmapQuery(props.source, props.processes), { enabled: props.open })
  const failure = bundle.error ? ((bundle.error instanceof ApiError ? bundle.error.detail : null) ?? SHELL_TEXT.failed) : null
  // 새 그림을 받는 동안 · 받지 못했을 때 앞 히트맵을 흐리게 남겨 칸 높이를 지킨다(T12 — 지금 앱 낡음 흐림). 앞 그림이 없으면 지금처럼.
  const held = useHeldFigure(figureBlock(bundle.data, route.block), bundle.isFetching || failure !== null)
  const empty = (bundle.data?.blocks[route.empty] as { items: string[] } | undefined)?.items[0]
  if (held.figure) return <PlotlyFigure figure={held.figure} stale={held.stale} problem={failure} label={props.label} />
  if (failure) {
    return (
      <EmptyLine look="line" alert>
        {failure}
      </EmptyLine>
    )
  }
  return empty ? <EmptyLine look="line">{empty}</EmptyLine> : null
}

export default function CalculationResult() {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const resolved = useApp((state) => state.resolved)
  const source: Source = { revision, period }
  const [tab, setTab] = useScreenValue<TabSlug>(SCREEN, 'tab', 'unit-capacity')
  const [view, setView] = useScreenValue(SCREEN, 'view', '')
  const [level, setLevel] = useScreenValue(SCREEN, 'level', '')
  const [detail, setDetail] = useScreenValue(SCREEN, 'detail', false)
  const [filters, setFilters] = useScreenValue<Record<string, string[]>>(SCREEN, 'filters', {})
  const [page, setPage] = useScreenValue(SCREEN, 'page', 0)
  const [heatmapOpen, setHeatmapOpen] = useScreenValue(SCREEN, 'heatmap.open', false)
  const [picking, setPicking] = useState(false)
  const shared = useSharedProcess((state) => state.values)
  const origin = useSharedProcess((state) => state.origin)
  const conditions: TabConditions = { process: shared, origin, view, level, detail, filters, page }
  const query = useCalculationTab(source, tab, conditions, resolved)
  const queryClient = useQueryClient()
  const [retries, setRetries] = useState(0)
  const data = query.data
  const blocks = data?.blocks
  const tabs = pick<TabsBlock>(blocks, 'tabs')
  const label = tabs ? (tabs.items[tabs.slugs.indexOf(tab)] ?? tabs.open) : ''
  const at = (name: string) => `@${label}/${name}`
  const texts = pick<Texts>(blocks, 'texts')
  const conditionsBlock = pick<Conditions>(blocks, 'conditions')
  const processRow = conditionsBlock?.rows.find((row) => (row.slug as string) === 'process') as ProcessRow | undefined

  // 화면이 계산에 쓴 조회 조건 줄(「✓ 적용」 · 공용 공정 줄)과 그 탭의 상태 알림을 껍데기에 알린다 — 같은 값 · 같은
  // 지문은 껍데기가 걸러 알림창이 다시 뜨지 않는다.
  useEffect(() => {
    if (!blocks || !label) return
    const block = blocks[`${SCREEN}/conditions`] as Conditions | undefined
    if (block) appStore.getState().noteConditions(SCREEN, block)
    // 바깥 틀 표지(머리 공정 칩 · 탭 깔때기)가 읽는 이 화면 선택지(지금 note_drawn — 공정 칸을 그린 탭만).
    const row = block?.rows.find((item) => (item.slug as string) === 'process') as ProcessRow | undefined
    if (row?.options?.length) sharedProcessStore.getState().noteDrawn(row.screen ?? TITLE, 'multi', row.options)
    const notes = (blocks[`${SCREEN}@${label}/alerts`] as { items: AlertNote[] } | undefined)?.items ?? []
    alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
  }, [blocks, label])

  // 조회 조건 패널의 「공정」 칸(껍데기가 그린 단추)을 누르면 이 화면이 판을 띄운다 — 이 화면이 보일 때만 귀 기울인다
  // (숨으면 <Activity> 가 effect 를 걷는다).
  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      const target = (event.target as Element | null)?.closest?.('[data-key="sidebar_process_field"]')
      if (!target) return
      event.preventDefault()
      setPicking(true)
    }
    document.addEventListener('click', onClick)
    return () => document.removeEventListener('click', onClick)
  }, [])

  const error = pick<ErrorBlock>(blocks, 'error') ?? pick<ErrorBlock>(blocks, at('error'))
  const heading = pick<Heading>(blocks, at('heading'))
  const table = pick<MonthTableBlock>(blocks, at('table'))
  // 「표시 범위」 — 행이 줄어 고른 차례가 없어지면 서버가 끝 범위로 자른다. 자른 차례를 칸 값에도 적는다(지금
  // render_hierarchical_monthly_table — 칸 값과 그린 행이 함께 맞고, 거름을 풀어 행이 다시 늘어도 옛 차례가 되살지 않는다).
  // 서버가 그린 차례가 바뀔 때만 맞춘다 — 고르기는 page 를 먼저 바꾸고 서버가 같은 차례로 답한다.
  const shownPage = tab === 'required' ? table?.page?.index : undefined
  useEffect(() => {
    if (shownPage !== undefined && shownPage !== page) setPage(shownPage)
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [shownPage])
  const tableEmpty = pick<{ items: string[] }>(blocks, at('table.empty'))?.items[0]
  const stepEmpty = pick<{ items: string[] }>(blocks, at('empty'))?.items[0]
  const lists = pick<{ items: ListBlock[] }>(blocks, at('lists'))?.items
  const unitCard = tab === 'unit-capacity' ? pick<UnitCard>(blocks, at('card')) : undefined
  const requiredCard = tab === 'required' ? pick<RequiredCard>(blocks, at('card')) : undefined
  const heatmapBox = pick<{ items: string[]; processes: string[] }>(blocks, at('heatmap.box'))
  // 접힌 히트맵도 받아 둔다 — 지금 앱은 접힌 상자 안에 히트맵을 미리 그려 두어 펴면 곧바로 선다(처음 여는 그림 그대로 — T12).
  useDraftMarkText()
  useFigureBundle(FIGURE_ROUTES.securementHeatmap.path, heatmapQuery(source, heatmapBox?.processes ?? []), {
    enabled: Boolean(heatmapBox) && !heatmapOpen,
  })
  const card = unitCard ?? requiredCard
  const title = pick<{ items: string[] }>(blocks, 'title')?.items[0] ?? TITLE

  // 다시 읽는 동안 사이드바 화면 줄 — 지금 앱은 산출 결과 계산 뒤에 사이드바 「공정」 칸을 그려 회차 동안 그 칸도 흐린다(ui/stale.ts 「다시 읽는 중」).
  useReadingNote(SCREEN, staleMark(query), 'dim')
  // 탭 계산이 처리 못 한 오류로 끝났으면 안쪽 탭 줄 아래에 멈춤 판(지금 st.tabs 를 그린 뒤 탭 본문이 넘어져 page_failure_card 가 탭 줄 아래에
  // 선다 — 두 앱 장면 w12-screens-misc crash). 판 글 · 참고 번호는 바깥 틀 부품(StopPanel)이 받고, 「다시 시도」 는 이 화면 몫 질의만 다시 받는다.
  const unhandled = pick<{ kind: string; line: string }>(blocks, 'unhandled')
  if (unhandled && tabs) {
    // 판은 「다시 시도」 때만 새로 선다(참고 번호 한 번 — 바깥 틀 ScreenHost 가 판을 붙드는 것과 같다). 다시 받기 · 탭 옮김으로는 다시 적지 않는다
    // (지금 st.tabs 옮김은 회차를 돌리지 않아 카드가 그대로다).
    return (
      <div className="calc-screen" data-testid="calculation-result" data-tab={tab}>
        <h1 className="capa-sr-only">{title}</h1>
        <InnerTabs
          tabs={tabs.items.map((item, index) => ({ label: item, icon: tabs.icons[index] ?? '' }))}
          active={label}
          onPick={(picked) => setTab(tabs.slugs[tabs.items.indexOf(picked)] ?? 'unit-capacity')}
        />
        <div className="calc-unhandled">
          <StopPanel
            key={retries}
            failure={{ screen: SCREEN, kind: unhandled.kind, message: unhandled.line, frames: [] }}
            onRetry={() => {
              setRetries(retries + 1)
              void queryClient.resetQueries({ predicate: (item) => screenOwns(item.queryKey, SCREEN) })
            }}
          />
        </div>
      </div>
    )
  }
  return (
    <div className="calc-screen" data-testid="calculation-result" data-tab={tab}>
      <h1 className="capa-sr-only">{title}</h1>
      {tabs ? (
        <InnerTabs
          tabs={tabs.items.map((item, index) => ({ label: item, icon: tabs.icons[index] ?? '' }))}
          active={label}
          onPick={(picked) => setTab(tabs.slugs[tabs.items.indexOf(picked)] ?? 'unit-capacity')}
        />
      ) : null}
      {card ? (
        <SidebarCard screen={SCREEN} name={CARD} label={card.items[0] ?? ''} icon={card.icon}>
          {unitCard ? (
            <>
              <Segmented
                name="unit_capacity_view_mode"
                label={unitCard.view.label}
                help={unitCard.view.help}
                options={unitCard.view.options}
                value={unitCard.view.value}
                onPick={setView}
              />
              <SelectBox
                name="unit_capacity_detail_level"
                label={unitCard.level.label}
                options={unitCard.level.options}
                value={unitCard.level.value}
                disabled={unitCard.level.disabled}
                help={unitCard.level.help}
                onPick={setLevel}
              />
            </>
          ) : null}
          {requiredCard && texts ? (
            <>
              <Toggle
                name="required_equipment_detail"
                label={requiredCard.detail.label}
                value={requiredCard.detail.value}
                onChange={setDetail}
              />
              {requiredCard.filters.length ? (
                <WideButton name="required_equipment_filter_reset" label={requiredCard.reset} icon="filter_alt_off" onClick={() => setFilters({})} />
              ) : null}
              {requiredCard.filters.map((filter) => (
                <MultiSelect
                  key={filter.column}
                  name={`required_equipment_filter_${filter.column}`}
                  label={filter.label}
                  options={filter.options}
                  texts={filter.texts}
                  value={filter.selected}
                  placeholder={texts.placeholder}
                  selectAll={texts.select_all}
                  onChange={(values) => setFilters({ ...filters, [filter.column]: values })}
                />
              ))}
            </>
          ) : null}
        </SidebarCard>
      ) : null}
      {picking && texts && processRow && !processRow.disabled ? (
        <ProcessPicker
          texts={texts.picker}
          options={processRow.options ?? []}
          labels={processRow.texts ?? []}
          selected={processRow.selected ?? []}
          hasShared={shared.length > 0}
          onClear={() => sharedProcessStore.getState().clear()}
          onApply={(chosen) =>
            sharedProcessStore
              .getState()
              .applyFromScreen(
                chosen,
                processRow.options ?? [],
                processRow.screen ?? title,
                Object.fromEntries((processRow.options ?? []).map((option, index) => [option, processRow.texts?.[index] ?? option])),
              )
          }
          onClose={() => setPicking(false)}
        />
      ) : null}
      {query.isError ? (
        <div className="capa-data-error" role="alert">
          {(query.error instanceof ApiError ? query.error.detail : null) ?? SHELL_TEXT.failed}
        </div>
      ) : null}
      {/* 다시 읽는 동안 앞 표를 0.3초 뒤 흐린다(지금 앱 낡음 흐림 — ui/stale.ts). 처음 읽기는 빈 자리다(지금 앱도 스피너 없음). 맏칸마다
          흐리고(data-stale='parts') 히트맵 상자는 머리만 천천히(지금 st.expander 머리 기본 낡음 흐림 — 두 앱 장면 w10-scr-b heat). */}
      <section className="calc-body" role="tabpanel" aria-label={label} aria-busy={query.isFetching || undefined} data-stale={staleMark(query) && 'parts'}>
        {error ? <ErrorMark error={error} /> : null}
        <Lists lists={lists} source={source} csvLabel={texts?.csv} />
        {stepEmpty ? <EmptyLine look="line">{stepEmpty}</EmptyLine> : null}
        {heading && texts ? (
          <HeadingRow
            heading={heading}
            texts={texts}
            tab={tab}
            source={source}
            conditions={conditions}
            page={tab === 'required' ? table?.page : undefined}
            onPage={setPage}
          />
        ) : null}
        {table ? <MonthTable screen={SCREEN} name={`${tab}_monthly_table`} table={table} /> : null}
        {tableEmpty ? <EmptyLine look="line">{tableEmpty}</EmptyLine> : null}
        {heatmapBox && texts ? (
          <Expander name="securement_heatmap_expander" label={texts.heatmap} open={heatmapOpen} onToggle={setHeatmapOpen}>
            <Heatmap source={source} processes={heatmapBox.processes} label={heatmapBox.items[0] ?? ''} open={heatmapOpen} />
          </Expander>
        ) : null}
      </section>
    </div>
  )
}
