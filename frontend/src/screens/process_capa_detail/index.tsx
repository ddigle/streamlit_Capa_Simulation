// Purpose: 공정 Capa 상세 — 지금 앱 app_pages/process_capa_detail.py 와 같은 차례.
// 머리(공정 표시명 · 배지 · ◀▶ · 제약 시뮬레이션 ·
// HOME) · UPEH 가정 효과 줄 · 출처 띠 → KPI 넷 → 표 도구 줄(구획 칩 · 비가동 기준 · ④ 보기 · 제품별 소요대수 · 분류 ·
// 내려받기) → 결합 월 캔버스(달 칸 누름) → 더 보기 → (설비 일정 없음 자리) → 산출 근거 → 정리 줄. 사이드바에 조회 조건
// 패널 줄(설비 시나리오 · 공정)과 「공정 상세 조건」 카드를 꽂는다. 수 · 글 · 그림은 모두 서버 덩이 그대로다(결정 4).
//
// 값의 자리(결정 7 · 10-24 「열린 탭은 이어 봄」): 보기 조건(구획 · 고르기 · 펼침 · 거르기 · 근거 상자)은 화면 값 칸 —
// 탭을 닫아도 남는다. 무엇을 열지(들어온 길 · 고른 공정)와 보는 달은 이 화면 상태 — 열린 탭에서는 살아 있고, 탭을
// 닫았다 다시 열면 새 방문이다. UPEH 가정은 필요 단축 일정과 나눠 쓰는 앱 값이다.
import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { ApiError } from '../../api/client.ts'
import type { AlertNote, Conditions } from '../../api/types.ts'
import { useDocumentTheme, type ChartPress } from '../../charts/index.ts'
import { hrefFor, HOME_SCREEN } from '../../router/router.ts'
import { mayOpen } from '../../shell/navigate.ts'
import { alertsStore } from '../../state/alerts.ts'
import { appStore, useApp } from '../../state/app.ts'
import { useHome } from '../../state/home.ts'
import { askReturn, withdrawReturn } from '../../state/returnFocus.ts'
import { useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { FOLLOWERS, sharedProcessStore, useSharedProcess } from '../../state/sharedProcess.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { KpiCard } from '../../ui/KpiCard.tsx'
import { readSideHeld, SidePane, writeSideHeld } from '../../ui/SidePane.tsx'
import { staleMark, useReadingNote } from '../../ui/stale.ts'
import { fileHref, screenBlocks, useProcessDetail, type KpiItem, type Tools } from './api.ts'
import { Canvas } from './Canvas.tsx'
import { ConditionCard } from './ConditionCard.tsx'
import { Badge, Caption, Download, ErrorMark, Help, Menu, PageLink, Pills, Segmented, TertiaryButton, Toggle } from './Controls.tsx'
import { EvidenceBody, EvidenceHead } from './Evidence.tsx'
import { ProcessPicker } from './ProcessPicker.tsx'
import './process_capa_detail.css'
import {
  askFromSearch,
  DEFAULT_UPEH,
  DEFAULT_VIEW,
  homeAsk,
  initialScroll,
  pressedMonth,
  reopened,
  SCREEN,
  steppedMonth,
  TITLE,
  toggledSection,
  UPEH_NAME,
  UPEH_SCREEN,
  viewSearch,
  type Ask,
  type Upeh,
  type ViewState,
} from './state.ts'
import { useDraftMarkText } from '../../state/draftSource.ts'

/** 산출 근거 옆 판(개편 grid-26) — 폭 · 접힘을 기억하는 이 브라우저 칸 · 위아래로 쌓이는 창 폭(지금 side_panel 640 — master-stack-width
 *  (가) 와 같은 값 · ui/sidePane.css). */
const SIDE_STORE = 'capa-process-detail-side-v1'
const SIDE_STACK_MEDIA = '(max-width: 640px)'
const SIDE_KEYS = {
  frame: 'process_detail_side_frame',
  left: 'process_detail_side_left',
  right: 'process_detail_side_right',
  splitter: 'process_detail_side_splitter',
  body: 'process_detail_side_body',
}

/** 가용설비 현황 화면 id — 그 화면 index.tsx 의 탭 값 칸(`tab` · `summaryTab`)과 같은 칸에 적는다. */
const GAP_SCREEN = 'available_equipment_status'

/** 지금 주소(경로 + 질의) — 뒤로 · 앞으로 · 다른 화면의 링크(go)가 바꾼다. 숨은 동안은 듣지 않고 다시 보일 때 견준다. */
function subscribeAddress(notify: () => void): () => void {
  window.addEventListener('popstate', notify)
  return () => window.removeEventListener('popstate', notify)
}

function currentAddress(): string {
  return `${window.location.pathname}${window.location.search}`
}

/** 공용 공정 출처 이름(하나 따라감 — 지금 shared_process.FOLLOWERS 의 「공정 Capa 상세」). */
const FOLLOW_NAME = FOLLOWERS.process_capa_detail?.name ?? TITLE

/** HOME 칸으로 온 길이면 그 칸 값(라우터 상태)을 싣는다 — 지금 전달 칸(ProcessDetailRequest)처럼 출처 띠 · 표시 확보율 식이 선다. */
function withHome(ask: Ask | null): Ask | null {
  if (!ask || ask.entry !== 'home') return ask
  const home = homeAsk(window.history.state)
  return home ? { ...ask, home } : ask
}

/** 다른 화면으로 — 탭 상한을 먼저 보고(상한이면 TAB-01 만 · 주소를 쌓지 않음) 주소를 바꾼 뒤 껍데기 뒤로 · 앞으로 귀(popstate)가 그
 *  탭을 연다. 옮겼으면 참. */
function go(href: string): boolean {
  const target = href.split('?')[0]?.replace(/^\/+|\/+$/g, '') || HOME_SCREEN
  if (!mayOpen(target)) return false
  window.history.pushState(null, '', href)
  window.dispatchEvent(new PopStateEvent('popstate'))
  return true
}

/** KPI 칸 — 공용 KPI 칸 부품(개편 views-19 — 최저 확보율 칸은 판정 글자 · 비교 셋 · 꺾은선을 서버 덩이 그대로). */
function Kpi(props: { item: KpiItem; index: number }) {
  const { item } = props
  return (
    <KpiCard
      item={item}
      dataKey={`process_detail_kpi_${props.index}`}
      className="pcd-kpi"
      labelClass="pcd-kpi-label"
      valueClass="pcd-kpi-value"
      noteClass="pcd-kpi-note"
      help={<Help text={item.help} />}
      labelSpan
    />
  )
}

function ToolRow(props: { tools: Tools; view: ViewState; setView: (next: ViewState) => void; search: string }) {
  const { tools, view, setView } = props
  const downloads = tools.downloads
  return (
    <div className="pcd-row pcd-tools" data-key="process_detail_tool_row">
      <span className="pcd-caption pcd-inline">{tools.sections.caption}</span>
      <span className="pcd-cell" data-key="process_detail_sections_row">
        <Pills
          label={tools.sections.caption}
          options={tools.sections.options}
          selected={view.opened}
          dataKey="process_detail_sections"
          onToggle={(section) => setView({ ...view, opened: toggledSection(view.opened, section) })}
        />
        <Help text={tools.sections.help} />
      </span>
      {tools.basis ? (
        <span className="pcd-cell" data-key="process_detail_basis_row">
          <Segmented
            label={tools.basis.label}
            options={tools.basis.options}
            value={view.basis}
            dataKey="process_detail_downtime_basis"
            onChange={(basis) => setView({ ...view, basis })}
          />
          <Help text={tools.basis.help} />
        </span>
      ) : null}
      {tools.units_view ? (
        <span className="pcd-cell" data-key="process_detail_units_view_row">
          <Segmented
            label={tools.units_view.label}
            options={tools.units_view.options}
            value={view.unitsView}
            dataKey="process_detail_units_view"
            onChange={(unitsView) => setView({ ...view, unitsView })}
          />
          <Help text={tools.units_view.help} />
        </span>
      ) : null}
      <Toggle
        label={tools.expand.label}
        on={view.expand}
        disabled={tools.expand.disabled}
        help={tools.expand.help}
        dataKey="process_detail_expand_products"
        onChange={(expand) => setView({ ...view, expand })}
      />
      {tools.split ? (
        <span className="pcd-cell" data-key="process_detail_split_row">
          <span className="pcd-caption pcd-inline">{tools.split.caption}</span>
          <Segmented
            label={tools.split.caption}
            options={tools.split.options.map((name) => [name, name] as [string, string])}
            value={tools.split.value}
            dataKey="process_detail_product_split"
            onChange={(split) => setView({ ...view, split })}
          />
        </span>
      ) : null}
      <span className="pcd-downloads" data-key="process_detail_downloads">
        {downloads.csv ? (
          <Menu label={downloads.menu} icon="download" dataKey="download_menu_process_detail">
            <Download
              label={downloads.csv.label}
              href={fileHref('units.csv', props.search)}
              fileName={downloads.csv.file_name}
              dataKey="process_detail_units_csv"
              icon="download"
            />
            <Download
              label={downloads.xlsx.label}
              href={fileHref('sheet.xlsx', props.search)}
              fileName={downloads.xlsx.file_name}
              dataKey="process_detail_sheet_xlsx"
              icon="download"
            />
          </Menu>
        ) : (
          <Download
            label={downloads.xlsx.label}
            href={fileHref('sheet.xlsx', props.search)}
            fileName={downloads.xlsx.file_name}
            dataKey="process_detail_sheet_xlsx"
            icon="download"
          />
        )}
      </span>
    </div>
  )
}

export default function ProcessCapaDetail() {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const resolved = useApp((state) => state.resolved)
  const theme = useDocumentTheme()
  // 방문 값 — 이 화면이 살아 있는 동안(열린 탭)만. 주소 인자로 들어왔으면 그 길.
  const [ask, setAsk] = useState<Ask | null>(() => withHome(askFromSearch(window.location.search)))
  // 들어온 길(주소 · HOME 칸 · 카드 링크)로 공정이 온 때 — 공용 공정 따라가기보다 들어온 길이 이긴다(지금 follow_single entered).
  // 길마다 한 번만 「들어옴」 으로 센다(handledRoad).
  const [roadKey, setRoadKey] = useState<string | null>(() => (ask?.process ? JSON.stringify(ask) : null))
  const handledRoad = useRef<string | null>(null)
  // 이미 연 탭으로 밖에서 새 길(다른 화면의 링크 · 주소)이 오면 새로 적는다 — 같은 주소 묶음이 다시 와도(탭 줄로 돌아옴 ·
  // 인자 없는 주소) 고른 공정을 덮지 않는다(process_detail_state.resolve_process_and_month 규칙).
  const address = useSyncExternalStore(subscribeAddress, currentAddress)
  const [seenAddress, setSeenAddress] = useState(address)
  if (address !== seenAddress) {
    setSeenAddress(address)
    const [path, query = ''] = address.split('?')
    const road = path?.replace(/\/+$/, '') === `/${SCREEN}` ? withHome(askFromSearch(query ? `?${query}` : '')) : null
    if (road && JSON.stringify(road) !== JSON.stringify(ask)) {
      if (road.process) setRoadKey(JSON.stringify(road))
      setAsk(road)
    }
  }
  const [applied, setApplied] = useState<string | null>(null)
  // 마지막으로 보인 공정 — 아무도 공정을 고르지 않은 기본 상태에서 조회기간 · 리비전을 바꿔도 보던 공정을 둔다(지금 앱은 정한
  // 공정을 세션에 적어 다음 회차가 기본 공정을 다시 고르지 않는다 — resolve_process_and_month).
  const [shownProcess, setShownProcess] = useState<string | null>(null)
  const [seenSource, setSeenSource] = useState(() => JSON.stringify([revision, period]))
  const sourceKey = JSON.stringify([revision, period])
  if (sourceKey !== seenSource) {
    setSeenSource(sourceKey)
    if (!ask?.process && shownProcess) setAsk({ ...(ask ?? {}), process: shownProcess })
  }
  const [month, setMonth] = useState<number | null>(null)
  const [anchor, setAnchor] = useState<{ key: string; month: number | null }>({ key: '', month: null })
  // 보기 조건 · 근거 상자 — 화면 값 칸(탭을 닫아도 남는다).
  const [view, setView] = useScreenValue<ViewState>(SCREEN, 'view', DEFAULT_VIEW)
  // 산출 근거 옆 판 접힘 — 이 브라우저에 기억(개편 grid-26, 공용 옆 판 그릇과 같은 칸 꼴). 기억이 없으면 처음 접혀 시트가 폭을 다 쓰고
  // (D3-Q5 줄 5 fold — 이름 단추 하나만), 달 칸을 누르거나 이름 단추를 누르면 편다.
  const [sideFolded, setSideFolded] = useState(() => readSideHeld(SIDE_STORE, true).folded)
  const unfoldSide = () => {
    if (!sideFolded) return
    setSideFolded(false)
    writeSideHeld(SIDE_STORE, { ...readSideHeld(SIDE_STORE, true), folded: false })
  }
  const [upeh, setUpeh] = useScreenValue<Upeh>(UPEH_SCREEN, UPEH_NAME, DEFAULT_UPEH)

  // 지금 HOME 토글 — HOME 표시 확보율 줄(확보율 보정 · 선행 B/O)을 HOME 과 같은 조건으로 짓는다(지금 home_view_flags).
  const homeToggles = useHome((state) => state.toggles)
  const askKey = JSON.stringify(ask)
  // 탭 편집본 표지(저장 전 적용 편집)가 바뀌면 계산 대상(draft · revision)을 다시 고른다.
  const draft = useDraftMarkText()
  const search = useMemo(
    () => viewSearch({ revision, period }, ask, view, upeh, theme, homeToggles).toString(),
    // oxlint-disable-next-line react-hooks/exhaustive-deps, react/memo-dependencies -- draft 는 viewSearch 가 읽는 표지(계산 대상)다.
    [revision, period, ask, view, upeh, theme, draft, homeToggles],
  )
  const result = useProcessDetail(search, resolved)
  const blocks = useMemo(() => screenBlocks(result.data), [result.data])
  const entry = blocks.entry
  const frame = blocks['canvas.frame']

  // 새 길(들어옴 · 공정을 바꿈)의 답이 오면 그 달을 열고 가로 시작 위치를 정한다(한 번만 — 그리는 동안 고친다).
  if (entry && !result.isPlaceholderData && applied !== askKey) {
    setApplied(askKey)
    setShownProcess(entry.process)
    setMonth(entry.month)
    setAnchor({ key: `${entry.process}:${entry.scroll_month ?? ''}:${askKey}`, month: entry.scroll_month })
  }
  // 들어온 길이 가리키는 구획을 다시 편다(보기 조건은 화면 값 칸 — 바깥 저장소라 그린 뒤에 적는다).
  const reopen = applied === askKey ? (entry?.reopen ?? null) : null
  useEffect(() => {
    if (!reopen) return
    const next = reopened(view.opened, reopen)
    if (next !== view.opened) setView({ ...view, opened: next })
  }, [reopen, view, setView])

  // 공용 공정 하나 따라가기(지금 follow_single) — 값이 바뀐 뒤 이 화면이 처음 보인 때, 공용 값이 하나이고 이 화면 목록에 있으면 그
  // 공정을 연다(여럿이면 보던 공정). 숨은 동안은 effect 가 걷혀 다시 보일 때 본다. 바깥 틀이 읽는 표지(그린 선택지 · 지금 공정)도 적는다.
  const sharedVersion = useSharedProcess((state) => state.version)
  const optionValues = useMemo(() => (entry?.options ?? []).map(([value]) => value), [entry?.options])
  const placeholder = result.isPlaceholderData
  useEffect(() => {
    const store = sharedProcessStore.getState()
    if (!entry || placeholder || store.version !== sharedVersion) return
    store.noteDrawn(FOLLOW_NAME, 'single', optionValues, entry.process)
    const entered = roadKey !== null && handledRoad.current !== roadKey
    handledRoad.current = roadKey
    const followed = store.followSingle(FOLLOW_NAME, optionValues, entered)
    if (followed !== null && followed !== entry.process) setAsk({ process: followed })
  }, [entry, placeholder, optionValues, sharedVersion, roadKey])

  // 조회 조건 줄 · 알림을 껍데기에 알린다(같은 값 · 같은 지문은 껍데기가 거른다).
  useEffect(() => {
    if (blocks.conditions) appStore.getState().noteConditions(SCREEN, blocks.conditions as Conditions)
    const notes: AlertNote[] = blocks.alerts?.items ?? []
    alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
  }, [blocks.conditions, blocks.alerts])

  const months = frame?.months ?? []
  const shownMonth = month !== null && months.includes(month) ? month : (entry?.month ?? null)
  const evidence = shownMonth !== null ? blocks['evidence.months']?.[String(shownMonth)] : undefined
  const header = blocks.header
  const steps = blocks.steps
  const links = blocks.links
  const tools = blocks.tools
  const card = blocks['card.condition']
  const error = blocks.error

  // 「공정」 칸 판에서 사용자가 직접 고른 공정만 공용 값을 그 하나로 바꾼다(지금 pick_single — ◀▶ · 들어온 길 · 기본 공정은 보내지 않음).
  const pickProcess = (process: string) => {
    sharedProcessStore.getState().pickSingle(FOLLOW_NAME, process, Object.fromEntries(entry?.options ?? []))
    setAsk({ process, ...(shownMonth !== null ? { keep: shownMonth } : {}) })
  }
  const stepTo = (process?: string, target?: number | null) => {
    if (!process) return
    setAsk({ process, ...(target !== null && target !== undefined ? { month: target } : {}) })
  }
  const openShortening = () => {
    if (!entry) return
    // 필요 단축 일정 「강조 공정」 — 그 화면이 읽는 화면 값 칸(공정 필터는 건드리지 않는다).
    writeScreenValue('required_shortening', 'highlight', entry.process)
    go(hrefFor('required_shortening'))
  }
  const onPress = (press: ChartPress) => pressedMonth(press.points, months)

  // 다시 읽는 동안 사이드바 화면 줄 — 지금 앱은 공정 Capa 상세 계산 뒤에 사이드바 「설비 시나리오」 · 「공정」 칸을 그려 회차 동안 그 칸도 흐린다(ui/stale.ts 「다시 읽는 중」).
  useReadingNote(SCREEN, staleMark(result), 'dim')
  return (
    // 다시 읽는 동안(공정 · 보기 조건을 바꿔 앞 답을 둔 채 받기) 본문을 0.3초 뒤 흐린다 — 지금 앱 낡음 흐림(ui/stale.ts).
    <div className="pcd-screen" data-testid="process-capa-detail" aria-busy={result.isFetching || undefined} data-stale={staleMark(result) && 'parts'}>
      <h1 className="capa-sr-only">{blocks.title?.items[0] ?? TITLE}</h1>
      {card ? (
        <ConditionCard
          block={card}
          products={view.products}
          setProducts={(products) => setView({ ...view, products })}
          upeh={upeh}
          setUpeh={setUpeh}
        />
      ) : null}
      {entry ? <ProcessPicker options={entry.options} current={entry.process} onPick={pickProcess} /> : null}
      {result.isError ? (
        <div className="capa-data-error" role="alert">
          {(result.error instanceof ApiError ? result.error.detail : null) ?? SHELL_TEXT.failed}
        </div>
      ) : null}
      {error?.mark ? <ErrorMark text={error.mark} next={error.next} /> : null}
      {error?.line ? <p className="capa-empty-line">{error.line}</p> : null}
      {blocks.empty ? <Caption text={blocks.empty.items[0] ?? ''} /> : null}
      {header ? (
        <div className="pcd-row pcd-head" data-key="process_detail_header">
          <span className="pcd-head-name">
            <strong>{header.label}</strong>
            {header.badges.map((badge, index) => (
              <Badge key={index} color={badge.color} text={badge.text} />
            ))}
          </span>
          {steps ? (
            <span className="pcd-steps">
              <TertiaryButton
                label={steps.previous.label}
                srOnlyLabel
                className="pcd-step"
                dataKey="process_detail_previous_process"
                help={steps.previous.help}
                disabled={steps.previous.disabled}
                onClick={() => stepTo(steps.previous.process, steps.previous.month)}
              />
              <Caption text={steps.position} help={steps.help} className="pcd-inline" />
              <TertiaryButton
                label={steps.following.label}
                srOnlyLabel
                className="pcd-step pcd-step-next"
                dataKey="process_detail_next_process"
                help={steps.following.help}
                disabled={steps.following.disabled}
                onClick={() => stepTo(steps.following.process, steps.following.month)}
              />
            </span>
          ) : null}
          <span className="pcd-spacer" />
          {links ? (
            <>
              <PageLink
                label={links.constraint.label}
                icon={links.constraint.icon}
                href={hrefFor('constraint_simulation', { process: links.constraint.process })}
                disabled={links.constraint.disabled}
                help={links.constraint.help}
                onGo={(href) => {
                  // HOME 칸으로 연 상세(설비 「공식 고정」)에서 넘어가면 그 공정을 적어 둔다 — 제약 시뮬레이션이 그 방문 동안
                  // 「설비는 세션 기준」 상태 알림(CS-03)을 낸다(지금 PROCESS_DETAIL_EQUIPMENT_BASIS_KEY 를 읽는 자리).
                  writeScreenValue('constraint_simulation', 'locked_from', links.constraint.locked ? links.constraint.process : null)
                  go(href)
                }}
              />
              <PageLink label={links.home.label} icon={links.home.icon} href={hrefFor(HOME_SCREEN)} onGo={go} />
            </>
          ) : null}
        </div>
      ) : null}
      {blocks.effect ? <Caption icon={blocks.effect.icon} text={blocks.effect.text} help={blocks.effect.help} dataKey="process_detail_effect" /> : null}
      {blocks.bands?.origin ? <Caption icon={blocks.bands.origin.icon} text={blocks.bands.origin.text} dataKey="process_detail_origin_band" /> : null}
      {blocks.bands?.route ? (
        // 목록 줄 · 칸에서 들어온 길(개편 views-23 · views-08) — 출처 띠 + 「← 그 화면」(필요 단축 카드 띠와 같은 꼴). 떠난 화면은 살아
        // 있어 돌아가면 표 정렬 · 스크롤 · 접힘 그대로.
        <div className="pcd-row" data-key="process_detail_route_band">
          <Caption icon={blocks.bands.route.icon} text={blocks.bands.route.text} className="pcd-inline" />
          <TertiaryButton
            label={blocks.bands.route.back.label}
            icon="arrow_back"
            help={blocks.bands.route.back.help}
            dataKey="process_detail_back_to_route"
            onClick={() => {
              const screen = blocks.bands?.route?.back.screen
              if (!screen) return
              // 돌아가면 떠난 줄 · 칸에 초점(state/returnFocus — 개편 views-23 · F38). 탭 상한에 막혀 옮기지 못하면 청을 거둔다 — 뒤에
              // 다른 길로 그 화면을 열 때 초점이 옮겨지지 않게.
              askReturn(screen)
              if (!go(hrefFor(screen))) withdrawReturn(screen)
            }}
          />
        </div>
      ) : null}
      {blocks.bands?.card ? (
        <div className="pcd-row" data-key="process_detail_card_band">
          <Caption icon={blocks.bands.card.icon} text={blocks.bands.card.text} help={blocks.bands.card.help} className="pcd-inline" />
          <TertiaryButton
            label={blocks.bands.card.back.label}
            icon="arrow_back"
            help={blocks.bands.card.back.help}
            dataKey="process_detail_back_to_shortening"
            onClick={openShortening}
          />
        </div>
      ) : null}
      {blocks.kpis ? (
        <div className="capa-metric-row pcd-kpis" data-key="process_detail_kpis">
          {blocks.kpis.items.map((item, index) => (
            <Kpi key={item.label} item={item} index={index} />
          ))}
        </div>
      ) : null}
      {tools ? <ToolRow tools={tools} view={view} setView={setView} search={search} /> : null}
      {(() => {
        // 캔버스 · 더 보기 · (설비 일정 없음 자리)는 옆 판 그릇 왼쪽, 산출 근거는 오른쪽 옆 판(개편 grid-26 — 근거가 캔버스 아래 접힌 상자 →
        // 캔버스 곁). 달 칸을 누르면 캔버스는 제자리, 옆 판에 그 달 근거 · 머리 ◀ ▶ 로 달 옮김. 근거가 없는 회차는 왼쪽 몫만 그대로.
        const left = (
          <>
            {frame ? (
              <Canvas
                labels={blocks['canvas.labels'] ?? null}
                months={blocks['canvas.months'] ?? null}
                frame={frame}
                month={shownMonth}
                anchor={anchor.key}
                anchorPx={initialScroll(months, anchor.month, frame.column_px)}
                anchorIndex={anchor.month === null || anchor.month === undefined ? -1 : months.indexOf(anchor.month)}
                pressedMonth={onPress}
                onMonth={(picked) => {
                  if (picked !== null) setMonth(picked)
                  // 칸을 누르면 접힌 산출 근거 옆 판을 편다(2026-11-12 k-c5 — 옆 판으로) — 축 밖 점이면 달은 그대로.
                  unfoldSide()
                }}
              />
            ) : null}
            {tools?.more.length ? (
              <div className="pcd-row pcd-more">
                {tools.more.map((item) => (
                  <Toggle
                    key={item.key}
                    label={item.label}
                    on={item.on}
                    dataKey={`process_detail_${item.key}`}
                    onChange={(on) => setView(item.key === 'show_all_units' ? { ...view, showAllUnits: on } : { ...view, showAllArrows: on })}
                  />
                ))}
              </div>
            ) : null}
            {blocks.absent ? (
              <div className="pcd-absent" data-key="process_detail_dynamic_absent">
                {blocks.absent.mark ? <ErrorMark text={blocks.absent.mark} next={blocks.absent.next} /> : null}
                {blocks.absent.line ? <Caption text={blocks.absent.line} help={blocks.absent.help} /> : null}
              </div>
            ) : null}
          </>
        )
        if (!evidence || shownMonth === null) return left
        const step = (by: 1 | -1) => {
          setMonth(steppedMonth(months, shownMonth, by))
          unfoldSide()
        }
        return (
          <SidePane
            left={left}
            head={<EvidenceHead data={evidence} onStep={step} />}
            // 접힌 동안 떠 있는 펴기 단추 이름 — 근거 제목의 앞 낱말(「산출 근거」 — 달 · 공정은 펼친 머리에).
            railLabel={evidence.heading.split(' · ')[0] ?? evidence.heading}
            folded={sideFolded}
            onFold={setSideFolded}
            store={SIDE_STORE}
            stackMedia={SIDE_STACK_MEDIA}
            keys={SIDE_KEYS}
          >
            <EvidenceBody
              month={shownMonth}
              data={evidence}
              search={search}
              shorteningHelp={entry?.shortening_link_help ?? null}
              onGo={go}
              onShortening={openShortening}
              onGap={() => {
                // 「Static 대비 일정」 은 Summary 안쪽 탭이다 — 가용설비 현황의 바깥 · 안쪽 탭 기억 칸을 함께 적고 옮긴다(지금
                // remembered_tab_key(EQUIPMENT_TAB_KEY · EQUIPMENT_SUMMARY_TAB_KEY) — 그 화면의 고르기 · 거르기는 건드리지 않는다).
                writeScreenValue(GAP_SCREEN, 'tab', 'summary')
                writeScreenValue(GAP_SCREEN, 'summaryTab', 'gap')
                go(hrefFor(GAP_SCREEN))
              }}
            />
          </SidePane>
        )
      })()}
      {blocks.closing ? (
        <div className="pcd-closing" data-key="process_detail_closing">
          {blocks.closing.marks.map((mark) => (
            <Caption key={mark.text} icon={mark.icon} text={mark.text} help={mark.help} />
          ))}
          {blocks.closing.link ? (
            <TertiaryButton
              label={blocks.closing.link.label}
              icon="arrow_forward"
              help={blocks.closing.link.help}
              dataKey="process_detail_open_shortening_tab"
              onClick={openShortening}
            />
          ) : null}
        </div>
      ) : null}
    </div>
  )
}
