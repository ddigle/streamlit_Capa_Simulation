// Purpose: HOME(Capa LOB Summary) — 지금 앱 app_pages/home.py 의 보기 몫.
// 사이드바 조건 칸 둘(공정 필터 · 주요공정 히트맵) · 「LOB 표시 조건」
// 카드(주요 Case 칩 · 라인 그룹 · 토글 · 비중 단위) · 본문 맨 위 「Capa 요약」 접힌 상자 · 「Capa LOB 현황」 상자(그림 여덟 · 범례 ·
// 요약 엑셀) · 「시나리오 비교 · 차이 큰 분류」 접힌 상자(덤벨). 그리는 값은 모두 서버 덩이(지문 등록표 id) 그대로다(결정 4).
// 보는 조건은 브라우저 값(state/home.ts)이고 서버가 고친 값(새 공정 · 본 공정 · 풀린 프리셋 · 심은 비교 짝)을 받아 덮는다.
// 「HOME 설정」 상자 · 팝업(쓰기)은 설정 갈래 몫이다 — 이 화면은 homeStore.openDialog === 'settings' 를 열어 둘 뿐이다.
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { ApiError, getJson } from '../../api/client.ts'
import { activateLoaded, EDITS_KEY, needsDiscard, type ScenarioEditsState } from '../../api/scenarioEdits.ts'
import { noticeAlert } from '../../api/scenarioMgmt.ts'
import type { Source } from '../../api/queries.ts'
import type { AlertNote, Conditions } from '../../api/types.ts'
import { PlotlyFigure, type FigurePayload } from '../../charts/index.ts'
import { settleAllSenders } from '../../grid/history/sender.ts'
import { alertsStore } from '../../state/alerts.ts'
import { appStore, useApp } from '../../state/app.ts'
import { homeStore, useHome } from '../../state/home.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { Icon } from '../../ui/Icon.tsx'
import { staleMark, useReadingNote } from '../../ui/stale.ts'
import { checkChip, homeSearch, homeViewKey, summaryHref, useHomeView, type ChipCheck, type HomeData, type HomeView } from './api.ts'
import { useHomeStages } from './stages.ts'
import { HomeBoard, ViewSwitch, type BoardFigures } from './HomeBoard.tsx'
import { mergeSlots, type SlotContext } from './slots.tsx'
import { slotsL0a } from './slotsL0a.tsx'
import { slotsL1 } from './slotsL1.tsx'
import { slotsL3 } from './slotsL3.tsx'
import { useShareFocused, type ShareLegend } from './ShareFocus.tsx'
import { KeyProcessDialog, ProcessFilterDialog } from './HomeDialogs.tsx'
import { HomeConditionFields, HomeViewCard } from './HomeSidebar.tsx'
import { HomeSettingsBox } from '../home_settings/index.tsx'
import { CASES_TAB, openHomeSettings } from '../home_settings/state.ts'
import { openScenarioPopupOn } from '../../state/scenarioPopup.ts'
import './home.css'
import {
  SCREEN,
  type BoardLayout,
  type Chip,
  type ErrorBlock,
  type PageField,
  type Sections,
  type TableViewsBlock,
  type Top5Key,
  type ViewCard,
} from './types.ts'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { RailFrame } from '../../ui/SectionRail.tsx'
import { homeRail } from './rail.ts'
import { SummaryNote, type SummarySpans } from './SummaryNote.tsx'
import type { FoldBlock } from './BottleneckFold.tsx'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'

const TITLE = 'HOME'

function block<T>(data: HomeData | undefined, name: string): T | undefined {
  return data?.blocks[`${SCREEN}/${name}`] as T | undefined
}

/** 「요약 엑셀 만들기」 → 지어 받은 뒤 같은 칸에 「요약 엑셀」(지금 앱 두 걸음 단추 — 조건이 바뀌면 다시 첫 걸음). */
function SummarySheet(props: { href: string; make: string; label: string }) {
  const [made, setMade] = useState<{ href: string; url: string; name: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState<string | null>(null)
  // 받은 통의 주소는 새 통으로 바꿀 때만 걷는다 — 떠난 탭은 <Activity hidden> 으로 effect 가 정리되지만 칸(상태)은 남아, 정리에서
  // 걷으면 돌아온 뒤 「요약 엑셀」 이 걷힌 주소를 가리킨다.
  const held = useRef<string | null>(null)
  if (made && made.href === props.href) {
    return (
      <a className="capa-button capa-home-sheet" data-key="home_summary_xlsx" href={made.url} download={made.name}>
        <Icon name="download" /> {props.label}
      </a>
    )
  }
  return (
    <button
      type="button"
      className="capa-button capa-home-sheet"
      data-key="home_summary_xlsx_make"
      disabled={busy}
      title={failed ?? undefined}
      onClick={async () => {
        setBusy(true)
        setFailed(null)
        try {
          const response = await fetch(props.href, { credentials: 'same-origin' })
          if (!response.ok) throw new Error(String(response.status))
          const disposition = response.headers.get('Content-Disposition') ?? ''
          const encoded = /filename\*=UTF-8''([^;]+)/.exec(disposition)?.[1]
          const name = encoded ? decodeURIComponent(encoded) : 'Home_Summary.xlsx'
          const url = URL.createObjectURL(await response.blob())
          if (held.current) URL.revokeObjectURL(held.current)
          held.current = url
          setMade({ href: props.href, url, name })
        } catch {
          setFailed(SHELL_TEXT.failed)
        } finally {
          setBusy(false)
        }
      }}
    >
      <Icon name="note_add" /> {props.make}
    </button>
  )
}

export function Expander(props: { label: string; name: string; className?: string; children: ReactNode }) {
  const box = useRef<HTMLDetailsElement>(null)
  // 지금 「Capa 요약」 · 「시나리오 비교 · 차이 큰 분류」 는 키 없는 st.expander 라 다른 화면에 다녀오면 새로 서 접힌 채다(두 앱 장면
  // w10-scr-b exp — 「Capa 요약」 연 뒤 Static Capa 에 다녀오면 지금 앱 접힘). 화면이 숨거나(<Activity hidden>) 걷히면 접는다.
  useEffect(() => {
    const element = box.current
    return () => {
      if (element) element.open = false
    }
  }, [])
  return (
    // 머리를 품은 칸(.capa-stale-split) — 다시 읽는 동안 펼침 머리만 천천히 흐린다(지금 st.expander 머리 기본 낡음 흐림, screens.css).
    <details ref={box} className={`capa-home-expander capa-stale-split${props.className ? ` ${props.className}` : ''}`} data-key={props.name}>
      <summary className="capa-stale-head">
        <span className="capa-home-expander-label">{props.label}</span>
      </summary>
      <div className="capa-home-expander-body">{props.children}</div>
    </details>
  )
}

export default function Home() {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const resolved = useApp((state) => state.resolved)
  const theme = useApp((state) => state.theme)
  const toggles = useHome((state) => state.toggles)
  const views = useHome((state) => state.views)
  const filters = useHome((state) => state.filters)
  const lobChart = useHome((state) => state.lobChart)
  const basis = useHome((state) => state.basis)
  const preset = useHome((state) => state.preset)
  const include = useHome((state) => state.include)
  const seen = useHome((state) => state.seen)
  const comparison = useHome((state) => state.comparison)
  const openDialog = useHome((state) => state.openDialog)
  const source: Source = { revision, period }
  const view: HomeView = { toggles, views, filters, lobChart, basis, preset, include, seen, comparison, theme }
  const query = useHomeView(source, view, resolved)
  const data = query.data
  // 받는 동안 계산 단계를 머리 띠 단계 막대로(지금 HOME 진행 막대 — 개편 progress-stop).
  useHomeStages(homeSearch(source, view), query.isFetching)

  // 서버가 고친 보는 조건을 브라우저 값에 덮고, 이번 계산의 조회 조건 줄 · 알림을 껍데기에 알린다(HOME 칸 둘은 이 화면이 패널 안
  // 화면 칸에 직접 그린다 — 껍데기 줄에서는 뺀다). 리비전을 칩으로 바꾼 뒤 첫 응답이면 그 프리셋 조회기간으로 세운다.
  const queryClient = useQueryClient()
  useEffect(() => {
    if (!data || query.isPlaceholderData) return
    const app = appStore.getState()
    const held = homeStore.getState()
    // 서버가 고친 보는 조건으로 바뀔 키에 같은 답을 먼저 심는다 — 고친 값을 되실어도 같은 화면이라(서버 시험) 첫 화면 · 칩
    // 누름마다 같은 묶음을 두 번 받지 않는다(껍데기 상태 응답과 같은 꼴).
    const settled = data.resolved
    const nextSource: Source = { revision: app.revision, period: app.period ?? data.meta.period }
    const nextView: HomeView = {
      toggles: held.toggles,
      views: held.views,
      filters: held.filters,
      lobChart: held.lobChart,
      basis: held.basis,
      preset: settled.preset ?? held.preset,
      include: settled.include ?? held.include,
      seen: settled.seen ?? held.seen,
      comparison: settled.comparison.length ? settled.comparison : null,
      theme: app.theme,
    }
    if (app.revision === data.meta.revision) queryClient.setQueryData(homeViewKey(nextSource, nextView), data)
    homeStore.getState().absorb(settled)
    if (data.meta.period && app.revision === data.meta.revision && app.period === null) {
      app.resolve(data.meta.revision, data.meta.period)
    }
    const conditions = block<Conditions>(data, 'conditions')
    if (conditions) {
      const rows = conditions.rows.filter((row) => !(row as unknown as { page?: boolean }).page)
      app.noteConditions(SCREEN, { ...conditions, rows })
    }
    const notes = block<{ items: AlertNote[] }>(data, 'alerts')?.items ?? []
    alertsStore.getState().ingest(notes, { title: TITLE, href: '' })
  }, [data, query.isPlaceholderData, queryClient])

  const conditions = block<Conditions>(data, 'conditions')
  const fields = (conditions?.rows ?? []).filter((row) => (row as unknown as { page?: boolean }).page) as unknown as PageField[]
  const card = block<ViewCard>(data, 'card.view')
  const error = block<ErrorBlock>(data, 'error')
  const layout = block<BoardLayout>(data, 'layout')
  const sections = block<Sections>(data, 'sections')
  const axis = block<{ month_labels: string[]; leading_past: number }>(data, 'axis')
  const note = block<{ items: string[]; label: string }>(data, 'summary_note')
  const noteSpans = block<SummarySpans>(data, 'summary_note.spans')
  const sheet = block<{ make: string; label: string }>(data, 'summary_sheet')
  const dumbbell = block<FigurePayload>(data, 'dumbbell')
  const dumbbellEmpty = block<{ items: string[] }>(data, 'dumbbell.empty')
  const dumbbellLabel = block<{ items: string[]; caption: string }>(data, 'dumbbell.label')
  const figure = (name: string) => block<FigurePayload>(data, name)
  const tableViews = block<TableViewsBlock>(data, 'table_views')
  const planEmpty = block<{ items: string[]; top: number; height: number }>(data, 'plan_detail.empty')
  const top5Keys = block<{ items: Top5Key[] }>(data, 'top5.keys')?.items
  // 고른 보기는 이 탭의 값이 먼저다 — 잠긴 판(비교 시나리오 없음)은 서버가 「값」 으로 푼 값.
  const shownViews = tableViews?.locked ? { lob: tableViews.lob, plan: tableViews.plan } : views
  // 제품 비중 범례 눌러 따라 보기(ShareFocus — 그 제품 도넛 조각만 색을 남긴 덩이, 풀면 받은 덩이 그대로).
  const lobMonths = useShareFocused(figure('lob.months'), block<ShareLegend>(data, 'share.legend'))
  const boardFigures: BoardFigures = {
    lobLabels: figure('lob.labels'),
    lobMonths,
    planLabels: figure('plan_detail.labels'),
    planMonths: figure('plan_detail.months'),
    keyLabels: figure('key_process.labels'),
    keyMonths: figure('key_process.months'),
    bnLabels: figure('bottleneck.labels'),
    bnMonths: figure('bottleneck.months'),
  }
  // 판 화면 자리(HOME 차트 개선 — 갈래 짓개는 제 파일만 채운다). 짓개는 아래 차례 메모보다 먼저 부른다 — 짓개에 넘긴 값을
  // 메모 뒤에 건드리면 React Compiler 가 메모를 지키지 못한다.
  const slotContext: SlotContext | undefined =
    layout && axis
      ? {
          block: <T,>(name: string) => block<T>(data, name),
          layout,
          monthLabels: axis.month_labels,
          figures: boardFigures,
          home: homeStore,
        }
      : undefined
  const boardSlots = slotContext && mergeSlots(slotsL0a(slotContext), slotsL1(slotContext), slotsL3(slotContext))

  // 칩 = 사이드바에서 그 리비전을 불러온 것과 같다(지금 칩 콜백 `_open_slot` 차례). 누르는 순간 서버가 그린 짝을 지금 짝과 다시
  // 견주고(낡은 칩 · 보관된 시나리오 · 새 공식버전 — 알림만), 미지정이면 「HOME 설정」 비교 · 주요 Case 탭(그 Case 칸 강조), 저장하지
  // 않은 편집 · 적용 전 편집이 있으면 사이드바 팝업을 그 짝으로 미리 골라 열고, 아니면 불러온다 — 리비전 · 프리셋 조회기간을 바꾸고
  // 토글 일곱 · 판정 대상 · 기준값 · UPEH 가정을 되돌리며(불러오기 횟수 구독) 성공 글(FL-01)을 알림창에 낸다. 막힌 리비전(옛
  // 리비전 호환)은 앞 시나리오에 남고 그 까닭을 알린다.
  const pressing = useRef(false)
  const pressCase = async (index: number, chip: Chip) => {
    if (pressing.current) return
    pressing.current = true
    const say = (notices: ChipCheck['notices']) =>
      alertsStore.getState().ingest((notices ?? []).map((item) => noticeAlert(item)), { title: TITLE, href: '' })
    try {
      const edits = () =>
        queryClient.fetchQuery({
          queryKey: [EDITS_KEY, revision],
          queryFn: () => getJson<ScenarioEditsState>(`/scenario-edits/state${revision ? `?source=revision:${revision}` : ''}`),
          staleTime: 0,
        })
      // 편집 표가 보내는 중인 칸 고침이 서버에 닿은 뒤 편집 상태를 묻는다 — 닿기 전에 불러오면 늦게 닿은 고침이 다시 연 표에 없는 편집으로 남는다.
      await settleAllSenders()
      // 칠한 칩(이미 보는 Case)은 편집이 없으면 아무것도 하지 않는다 — 다시 불러오면 조회기간 · 공정 필터가 리비전 프리셋으로 돌아간다.
      if (chip.painted && !needsDiscard(await edits())) return
      const answer = await checkChip(index, chip.target)
      if (answer.action === 'settings') {
        openHomeSettings(CASES_TAB, answer.case)
        return
      }
      if (answer.action !== 'load' || !answer.scenario_id || !answer.revision_id || !answer.period) {
        say(answer.notices)
        return
      }
      if (needsDiscard(await edits())) {
        openScenarioPopupOn(answer.scenario_id, answer.revision_id)
        return
      }
      activateLoaded(queryClient, { revision_id: answer.revision_id, period: answer.period })
      say(answer.notices)
      await queryClient.invalidateQueries({ queryKey: ['scenario_management'] })
    } catch (failure) {
      say([{ kind: 'warning', text: failure instanceof ApiError ? (failure.detail ?? SHELL_TEXT.failed) : SHELL_TEXT.failed }])
    } finally {
      pressing.current = false
    }
  }

  // 다시 읽는 동안 사이드바 화면 줄 — HOME 화면 칸(공정 필터 · 주요공정 히트맵)은 HomeConditionFields 가 제 흐림 표지를 단다 — 알린 줄은 앞 줄만 남긴다(ui/stale.ts 「다시 읽는 중」).
  useReadingNote(SCREEN, staleMark(query), 'keep')
  // 오른쪽 차례(D3-Q4 가 home same) — 구획 제목 줄마다 한 줄. 판이 서지 않는 회차(멈춤 · 빈 답)는 줄이 없어 레일이 서지 않는다.
  const rail = useMemo(() => homeRail(!error && layout && axis ? sections : undefined), [error, layout, axis, sections])
  return (
    <RailFrame name={SCREEN} title={`구획 ${rail.length}`} label={`${TITLE} 차례`} items={rail}>
    {/* 다시 읽는 동안(토글 · 조건을 바꿔 앞 판을 둔 채 받기) 앞 판을 0.3초 뒤 흐린다 — 지금 앱 낡음 흐림(ui/stale.ts). 펼침 머리는 천천히(parts). */}
    <div className="capa-home" data-testid="home" aria-busy={query.isFetching || undefined} data-stale={staleMark(query) && 'parts'}>
      <h1 className="capa-sr-only">{block<{ items: string[] }>(data, 'title')?.items[0] ?? 'Capa LOB Summary'}</h1>
      {fields.length ? <HomeConditionFields fields={fields} locked={Boolean(error)} stale={staleMark(query)} /> : null}
      {card ? <HomeViewCard card={card} onCase={pressCase} /> : null}
      {query.isError ? (
        <div className="capa-data-error" role="alert">
          {(query.error instanceof ApiError ? query.error.detail : null) ?? SHELL_TEXT.failed}
        </div>
      ) : null}
      {error && tableViews?.stopped ? (
        // 비교 계획을 읽다 멈춘 회차 — 그림 틀이 서지 않아 표 위 단추 줄이 없으므로 멈춘 마크 위에 같은 단추 줄 하나를 세워
        // 「값」 으로 돌아가게 한다(두 표 함께 — 임시 자리, 개편 views-11 held_part (2) 다음 보드).
        <div className="capa-home-stopped-views">
          <ViewSwitch
            block={tableViews}
            value={views.lob === views.plan ? views.lob : null}
            name="home_stopped_view"
            label="표 보기"
            onChange={(next) => homeStore.getState().setViews(next)}
          />
        </div>
      ) : null}
      {error?.mark ? (
        <DataErrorMark code={error.code} text={error.mark} next={error.next} />
      ) : null}
      {error?.line ? <EmptyLine look="line">{error.line}</EmptyLine> : null}
      {!error && note ? (
        <Expander label={note.label} name="home_summary_notice" className="capa-home-summary">
          <SummaryNote
            text={note.items[0] ?? ''}
            spans={noteSpans}
            rail={rail}
            monthWidth={layout?.month_width ?? 0}
            fold={block<FoldBlock>(data, 'bottleneck.fold')}
          />
        </Expander>
      ) : null}
      {!error && layout && sections && axis ? (
        <HomeBoard
          layout={layout}
          sections={sections}
          monthLabels={axis.month_labels}
          leadingPast={axis.leading_past}
          toggles={toggles}
          planEmpty={planEmpty}
          top5Keys={top5Keys}
          views={
            tableViews
              ? {
                  block: tableViews,
                  lob: shownViews.lob,
                  plan: shownViews.plan,
                  onChange: (table, next) => homeStore.getState().setView(table, next),
                }
              : undefined
          }
          figures={boardFigures}
          slots={boardSlots}
          sheet={sheet ? <SummarySheet href={summaryHref(source, view)} make={sheet.make} label={sheet.label} /> : null}
        />
      ) : null}
      {!error && dumbbellLabel ? (
        <Expander label={dumbbellLabel.items[0] ?? ''} name="home_plan_comparison" className="capa-home-compare">
          {dumbbell ? (
            <>
              <PlotlyFigure figure={dumbbell} label={dumbbellLabel.items[0] ?? ''} />
              <p className="capa-caption">{dumbbellLabel.caption}</p>
            </>
          ) : (
            <p className="capa-caption">{dumbbellEmpty?.items[0]}</p>
          )}
        </Expander>
      ) : null}
      <ProcessFilterDialog open={openDialog === 'process_filter'} source={source} view={view} />
      <KeyProcessDialog open={openDialog === 'key_process'} source={source} view={view} />
      {/* 「HOME 설정」 상자 · 팝업(설정 갈래) — 상자는 바깥 틀 화면 조작 상자 칸(조회 조건 밑 · 카드 위)에 꽂힌다. */}
      <HomeSettingsBox
        source={source}
        toggles={{
          past: toggles.home_preference_include_past,
          edp: toggles.home_preference_include_edp,
          execution: toggles.home_show_execution,
        }}
        stopped={Boolean(error)}
      />
    </div>
    </RailFrame>
  )
}
