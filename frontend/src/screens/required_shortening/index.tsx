// Purpose: 필요 단축 일정 — 지금 앱 app_pages/required_shortening.py 와 같은 화면.
// 머리 「누적 진척」 띠(주차별 그림) → KPI 넷 →
// 작업 줄(내려받기 ▾ · 기준선 저장 · 지우기 · 오른쪽 끝 기준 값) → 공정 진척 보드(접는 상자 — 기한 임박 · 이행 지연) →
// 계획 · LOB 요약 → 공정 카드(호기 줄) + 근거 · 도면 링크. 사이드바에는 조회 조건 패널 줄(설비 시나리오 · 목표 확보율)을
// 알리고, 상자 둘(Qual 마감 계산기 · 누적 진척 설정)과 「필요 단축 일정 조건」 카드(현재 일정 기준 · 진척 비교 · 공용 설정 ·
// UPEH 가정)를 꽂는다. 수 · 글은 모두 서버 덩이 그대로다(결정 4). 화면 값은 브라우저가 화면 값 칸에 들고(결정 7) 요청마다
// 싣는다 — 탭을 다녀와도 남는다. 쓰기는 서버 창구(결정 1)이고 「보인 계획 = 얼린 계획」 은 서버가 지문으로 지킨다.
import { useQueryClient } from '@tanstack/react-query'
import { useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { ApiError } from '../../api/client.ts'
import type { Source } from '../../api/queries.ts'
import type { AlertNote, Conditions, TableBlock } from '../../api/types.ts'
import { PlotlyFigure, useDocumentTheme, useHeldFigure, type FigurePayload, type SlotPhase } from '../../charts/index.ts'
import { PageBoxSlotContext, SidebarCard } from '../../shell/slots.tsx'
import { openAddress } from '../../shell/navigate.ts'
import { alertsStore } from '../../state/alerts.ts'
import { appStore, useApp } from '../../state/app.ts'
import { readScreenValue, useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { ValueBand } from '../../ui/ValueBand.tsx'
import { RailFrame } from '../../ui/SectionRail.tsx'
import { Button } from '../../ui/controls.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { staleMark, useReadingNote } from '../../ui/stale.ts'
import { TipBubble, useTip } from '../../ui/Tip.tsx'
import { useSharedScrollX } from '../../ui/sharedScrollX.ts'
import {
  askParams,
  block,
  sendJson,
  fileHref,
  FIRST_ASK,
  useShorteningView,
  useWeeklyFigure,
  type Ask,
  type Baselines,
  type BoardView,
  type CardValues,
  type CardView,
  type Cumulative,
  type GridRow,
  type HighlightNotice,
  type LobCell,
  type Extra,
} from './api.ts'
import { BaselineDelete, BaselineSave, CumulativeDialog, Downloads, LevelDialog, ProcessPicker, write, type LevelField } from './dialogs.tsx'
import { QualDialog } from './qual.tsx'
import { CumulativeStrip, Expander, Help, Lob, MONTHS_GROUP, ProcessCard, StripErrorSlot } from './parts.tsx'
import { UpehControls } from './upeh.tsx'
import { shorteningRail } from './rail.ts'
import { useHighlight, useReceiveShared, type SharedBlock } from './sharedHighlight.ts'
import {
  ProgressCard,
  ProgressNoteLine,
  ProgressSummaryView,
  type ProgressCards,
  type ProgressNote,
  type ProgressSummary,
} from './progress.tsx'
import { DEFAULT_UPEH, UPEH_NAME, UPEH_SCREEN, type Upeh } from '../process_capa_detail/state.ts'
import './shortening.css'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'

const SCREEN = 'required_shortening'
const TITLE = '필요 단축 일정'
const LEVEL_SLUG = 'equipment_shortening_level'
const QUAL_TITLE = 'Qual 마감 계산기'
const QUAL_HELP = 'Cut-off · 월별 목표 가용대수 · 신규 호기로 호기마다 Qual 완료 마감을 내는 계산기입니다. 설비 데이터와 잇지 않습니다.'
const STRIP_SELECTOR = '[data-key="shortening_cumulative_strip_box"]'

/** 그린 누적 진척 띠의 접힌 높이 — 「주차별」 을 편 채면 그림을 뺀 첫 줄 몫(첫 줄 아래 끝 + 아래 안 여백 · 테두리). */
function closedStripHeight(root: HTMLElement | null): number | null {
  const box = root?.querySelector<HTMLElement>(STRIP_SELECTOR)
  const line = box?.querySelector<HTMLElement>(':scope > .shk-cum-line')
  // 숨은 탭(살려 둔 화면 — display:none)은 상자가 없다 — 잰 값을 덮지 않는다.
  if (!box || !line || box.getClientRects().length === 0) return null
  const style = getComputedStyle(box)
  const height = line.getBoundingClientRect().bottom - box.getBoundingClientRect().top + parseFloat(style.paddingBottom) + parseFloat(style.borderBottomWidth)
  return height > 0 ? Math.round(height) : null
}

type DownloadsBlock = { label: string; items: { key: string; label: string; fileName: string }[] }
type StopBlock = { kind: string; mark: string | null; next: string | null; line?: string | null; basis: string | null; goto?: { title: string; href: string } | null }
type EmptyBlock = { line: string; help: string | null; basis: string | null }

/** 사이드바 상자(지금 settings_box — 상자 = 전폭 단추, 오른쪽 끝 ⇕). 조건 패널 밑 · 카드 위. */
function SettingsBox(props: { title: string; icon: string; tooltip: string; name: string; onClick: () => void }) {
  // 상자 단추 풍선 — 지금 settings_box 의 st.button(help=) 풍선과 같은 공용 풍선 부품(마우스 1초 · 초점 0.8초 · Esc 닫힘, 맨 글).
  const tip = useTip('center')
  return (
    <section className="capa-card" data-key={`sidebar_dialog_box_${props.name}`}>
      <button
        type="button"
        className="capa-card-head"
        aria-describedby={props.tooltip ? tip.id : undefined}
        onClick={props.onClick}
        {...(props.tooltip ? tip.handlers : {})}
      >
        <Icon name={props.icon} />
        <span className="capa-card-label">{props.title}</span>
        <Icon name="unfold_more" className="capa-card-chevron" />
      </button>
      {props.tooltip ? <TipBubble tip={tip} text={props.tooltip} /> : null}
    </section>
  )
}

function SidebarBoxes(props: { children: ReactNode }) {
  const slot = useContext(PageBoxSlotContext)
  if (!slot) return null
  return createPortal(<div className="shk-settings-box" data-screen={SCREEN}>{props.children}</div>, slot)
}

function useAsk(): [Ask, (patch: Partial<Ask>) => void] {
  const [ask, setAsk] = useScreenValue<Ask>(SCREEN, 'ask', FIRST_ASK)
  return [ask, (patch) => setAsk({ ...ask, ...patch })]
}

function openScreen(path: string, params: Record<string, string>) {
  const query = new URLSearchParams(params).toString()
  openAddress(query ? `${path}?${query}` : path)
}

export default function RequiredShortening() {
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const resolved = useApp((state) => state.resolved)
  const source: Source = useMemo(() => ({ revision, period }), [revision, period])
  const [ask, patch] = useAsk()
  // UPEH 가정은 공정 Capa 상세와 나눠 쓰는 앱 값, 강조 공정은 다른 화면이 이 화면 값 칸에 적는 값이다.
  const [upeh, setUpeh] = useScreenValue<Upeh>(UPEH_SCREEN, UPEH_NAME, DEFAULT_UPEH)
  // 공용 공정은 강조로만 받는다(sharedHighlight.ts).
  const { highlight, off: highlightOff, pickBoard } = useHighlight()
  const extra: Extra = useMemo(() => ({ upeh, highlight }), [upeh, highlight])
  // 보드 줄을 누른 회차 — 받은 화면에서 그 공정 카드로 한 번 굴린다(지금 _pick_board_row · _CARD_REVEAL).
  const reveal = useRef<string | null>(null)
  const view = useShorteningView(source, ask, extra, resolved)
  const data = view.data
  useReceiveShared(block<SharedBlock>(data, 'shared_process'), view.isPlaceholderData, highlight)
  const queryClient = useQueryClient()
  const theme = useDocumentTheme()
  const [levelOpen, setLevelOpen] = useState(false)
  const [cumulativeOpen, setCumulativeOpen] = useState(false)
  const [qualOpen, setQualOpen] = useState(false)
  const [weeksOpen, setWeeksOpen] = useScreenValue(SCREEN, 'weeksOpen', false)
  const [boardOpen, setBoardOpen] = useScreenValue(SCREEN, 'boardOpen', false)
  const [imminentOpen, setImminentOpen] = useScreenValue(SCREEN, 'imminentOpen', false)
  const [delayedOpen, setDelayedOpen] = useScreenValue(SCREEN, 'delayedOpen', false)

  // 조건 카드는 처음 펼친 채 선다(지금 condition_card default=True) — 한 번 접으면 그 값을 따른다.
  useEffect(() => {
    if (readScreenValue<boolean | undefined>(SCREEN, 'card.shortening', undefined) === undefined) {
      writeScreenValue(SCREEN, 'card.shortening', true)
    }
  }, [])

  const notify = (notes: AlertNote[]) => alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
  const cumulative = block<Cumulative>(data, 'cumulative')
  const stamp = JSON.stringify(cumulative?.records ?? null) + JSON.stringify(cumulative?.goal ?? null)
  const weeksOn = weeksOpen && !(cumulative?.strip?.weeksDisabled ?? true)
  const weekly = useWeeklyFigure(theme, weeksOn, stamp)

  // 조회 조건 줄 · 상태 알림을 껍데기에 알린다(숨었다 돌아와도 같은 값 · 같은 지문은 껍데기가 거른다).
  useEffect(() => {
    if (!data) return
    const conditions = block<Conditions>(data, 'conditions')
    if (conditions) appStore.getState().noteConditions(SCREEN, conditions)
    const notes = block<{ items: AlertNote[] }>(data, 'alerts')?.items ?? []
    alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
    // 보던 기준선이 목록에서 사라졌다(남이 지움) — 알림(RS-06) 한 번 · 비교 칸을 「비교 안 함」 으로(지금 render_compare_select).
    const pending = reveal.current
    if (pending) {
      reveal.current = null
      const slot = document.querySelector(`.shk-card-slot[data-process="${CSS.escape(pending)}"]`)
      const calm = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
      slot?.scrollIntoView({ block: 'start', behavior: calm ? 'auto' : 'smooth' })
    }
    const gone = block<Baselines>(data, 'baselines')?.gone
    // 이 탭이 지운 기준선은 지우기 콜백이 먼저 「비교 안 함」 으로 적는다 — 그 뒤 늦게 온 옛 질의 답의 gone 은
    // 알리지 않는다(지금 _BASELINE_DELETE_HANDLED_KEY). 비교 칸에 아직 그 기준선이 있을 때만 남이 지운 것이다.
    if (gone && readScreenValue<Ask>(SCREEN, 'ask', FIRST_ASK).compare) {
      alertsStore.getState().ingest([gone], { title: TITLE, href: SCREEN })
      writeScreenValue(SCREEN, 'ask', { ...readScreenValue<Ask>(SCREEN, 'ask', FIRST_ASK), compare: null, compareName: null })
    }
  }, [data])

  // 조건 패널의 목표 확보율 값 칸 — 껍데기 패널 줄을 누르면 이 화면 팝업을 연다(이 화면이 보일 때만).
  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      const target = event.target as HTMLElement | null
      if (target?.closest(`[data-slug="${LEVEL_SLUG}"] .capa-condition-field`)) setLevelOpen(true)
    }
    document.addEventListener('click', onClick)
    return () => document.removeEventListener('click', onClick)
  }, [])

  const refresh = async () => {
    await queryClient.invalidateQueries({ queryKey: ['required_shortening'] })
    const fresh = await view.refetch()
    return block<Cumulative>(fresh.data, 'cumulative')
  }
  const query = () => askParams(source, ask, extra)

  const title = block<{ items: string[] }>(data, 'title')?.items[0] ?? TITLE
  const card = block<CardValues>(data, 'card.values')
  const cardLabel = block<{ items: string[]; icon: string }>(data, 'card.conditions')
  const baselines = block<Baselines>(data, 'baselines')
  const save = block<{ refusal: string | null; token: string }>(data, 'save')
  const stop = block<StopBlock>(data, 'stop')
  const empty = block<EmptyBlock>(data, 'empty')
  const kpis = block<{ items: { label: string; value: string }[] }>(data, 'kpis')
  const basis = block<{ text: string }>(data, 'basis')
  const downloads = block<DownloadsBlock>(data, 'downloads')
  const board = block<BoardView>(data, 'board')
  const lob = block<{ title: string; months: string[]; rows: (GridRow & { cells: LobCell[] })[]; error: string | null }>(data, 'lob')
  const cards = block<{ items: CardView[]; empty: string | null }>(data, 'cards')
  const level = block<LevelField>(data, 'level')
  const notice = block<HighlightNotice>(data, 'highlight')
  const progressSummary = block<ProgressSummary>(data, 'progress.summary')
  const progressNote = block<ProgressNote>(data, 'progress.note')
  const progressCards = block<ProgressCards>(data, 'progress.cards')
  const compareNote = block<string | null>(data, 'progress.compareNote')
  const progressError = block<{ mark: string; next: string | null }>(data, 'progress.error')
  const listEmpty = progressCards ? progressCards.empty : cards?.empty
  const weeklyFailure = weekly.error ? ((weekly.error instanceof ApiError ? weekly.error.detail : null) ?? SHELL_TEXT.failed) : null
  // 다시 받는 동안 · 받지 못했을 때 앞 주차별 그림을 흐리게 남겨 칸 높이를 지킨다(T12 — 지금 앱 낡음 흐림). 질의가 꺼지면(기록이
  // 없어져 「주차별」 이 잠김) 앞 답 유지(keepPreviousData)가 꺼진 질의에도 앞 그림을 주므로 그림을 넘기지 않는다 — 지금처럼 빈 자리.
  const weeklyFigure = useHeldFigure(
    weeksOn ? ((weekly.data?.blocks['required_shortening/weekly'] as FigurePayload | undefined) ?? null) : null,
    weeksOn && (weekly.isFetching || weeklyFailure !== null),
  )
  // 그림 자리(views-25) — 띠 덩이가 먼저 실은 「주차별」 그림 높이로, 그림이 오기 전(처음 펼침) · 받은 답에 그림이 없음 · 받지 못함을 같은 높이로 세운다.
  const weeklySlot = weeksOn ? (cumulative?.strip?.weeksSlot ?? null) : null
  const weeklyPhase: SlotPhase = weeklyFailure !== null ? 'error' : weekly.isFetching || !weekly.data ? 'loading' : 'empty'

  // 띠 자리 높이(views-25) — 띠를 그린 회차마다 접힌 높이를 재 두고, 기록을 못 읽은 회차의 마크 그릇이 그 높이를 지킨다(아직 재지 않았으면
  // 띠 상자 폭에 따른 접힌 높이 CSS 변수 — StripErrorSlot).
  const rootRef = useRef<HTMLDivElement>(null)
  // 계획 · LOB 요약과 공정 카드 달 표는 가로 자리 한 값 — 어느 표에서 굴려도 모두 같은 달에 선다(D3-Q3 가).
  useSharedScrollX(rootRef, MONTHS_GROUP)
  const [stripHeight, setStripHeight] = useState<number | null>(null)
  const stripShown = Boolean(cumulative?.strip)
  useLayoutEffect(() => {
    if (!stripShown) return
    const measure = () => {
      const measured = closedStripHeight(rootRef.current)
      if (measured !== null) setStripHeight(measured)
    }
    measure()
    const box = rootRef.current?.querySelector(STRIP_SELECTOR)
    const observer = typeof ResizeObserver === 'undefined' || !box ? null : new ResizeObserver(measure)
    if (box) observer?.observe(box)
    return () => observer?.disconnect()
  }, [stripShown])

  // 오른쪽 차례(D3-Q4 가) — 계획 · LOB 요약 + 공정 카드마다 한 줄. 지금 보는 구획을 짚고 누르면 그 카드 머리로.
  const rail = useMemo(() => shorteningRail(lob?.title, cards?.items, progressCards?.items), [lob?.title, cards?.items, progressCards?.items])

  // 다시 읽는 동안 사이드바 화면 줄 — 지금 앱은 사이드바 화면 줄(설비 시나리오 · 단축 수준)을 계산 앞에 그려 회차 동안 진하다 — 앞 줄만 남긴다(ui/stale.ts 「다시 읽는 중」).
  useReadingNote(SCREEN, staleMark(view), 'keep')
  return (
    <RailFrame name={SCREEN} title={`공정 ${rail.filter((item) => !item.section).length}`} label={`${TITLE} 차례`} items={rail}>
    {/* 다시 읽는 동안(조건을 바꿔 앞 판을 둔 채 받기) 앞 판을 0.3초 뒤 흐린다 — 지금 앱 낡음 흐림(ui/stale.ts).
        다시 읽는 동안 맏칸마다 0.3초 뒤 흐리고 펼침 머리는 천천히(parts — screens.css · ui/stale.ts). */}
    <div ref={rootRef} className="shk-screen" data-testid="required-shortening" aria-busy={view.isFetching || undefined} data-stale={staleMark(view) && 'parts'}>
      <h1 className="capa-sr-only">{title}</h1>
      <SidebarBoxes>
        <SettingsBox title={QUAL_TITLE} icon="calculate" tooltip={QUAL_HELP} name="qual_calculator" onClick={() => setQualOpen(true)} />
        <SettingsBox
          title={cumulative?.title ?? '누적 진척 설정'}
          icon="timeline"
          tooltip={cumulative?.help ?? ''}
          name="shortening_cumulative"
          onClick={() => setCumulativeOpen(true)}
        />
      </SidebarBoxes>
      {cardLabel ? (
        <SidebarCard screen={SCREEN} name="shortening" label={cardLabel.items[0] ?? ''} icon={cardLabel.icon}>
          {/* 고른 기간 · 공정은 이 화면 값에만 건다(shared-default (가)) — 모두의 기본은 카드 「모두의 기본으로 저장」 단추로만. */}
          <ConditionsBody
            card={card}
            baselines={baselines}
            ask={ask}
            patch={patch}
            upeh={upeh}
            setUpeh={setUpeh}
            onShare={shareDefault}
            shareLocked={view.isFetching}
          />
        </SidebarCard>
      ) : null}

      {view.isError ? (
        <div className="capa-data-error" role="alert">
          {(view.error instanceof ApiError ? view.error.detail : null) ?? SHELL_TEXT.failed}
        </div>
      ) : null}

      {cumulative?.strip ? (
        <CumulativeStrip strip={cumulative.strip} open={weeksOpen} onToggle={() => setWeeksOpen(!weeksOpen)}>
          {weeklyFigure.figure || weeklySlot ? (
            // 누적 진척 띠는 진한 채(keep) 그 안 주차별 그림은 화면을 다시 읽는 동안에도 흐린다 — 지금 앱은 띠를 계산 앞에, 그림을 계산
            // 뒤에 다시 그린다(띠 진함 · 그림 낡음). 그림이 없는 동안은 자리 그릇이 같은 높이로 서고, 못 받음은 마크 둘뿐(까닭 글 없음).
            <PlotlyFigure
              figure={weeklyFigure.figure}
              stale={weeklyFigure.stale || Boolean(staleMark(view))}
              problem={weeklyFigure.figure ? weeklyFailure : null}
              slot={weeklySlot}
              phase={weeklyPhase}
              label="주차별 누적 진척"
            />
          ) : null}
        </CumulativeStrip>
      ) : cumulative?.error ? (
        // 기록을 못 읽은 회차 — 마크를 띠 높이 그릇에 담아 아래 KPI 줄 자리를 지킨다(views-25 — 상태 그릇 grid-05).
        <StripErrorSlot measured={stripHeight} mark={cumulative.mark} next={cumulative.next} />
      ) : null}

      {stop ? (
        <div className="shk-toolbar">
          {/* 빈 상태(공식버전 없음 등)는 마크 대신 회색 한 줄(지금 render_data_error · place_html — 서버가 mark 를 비우고 line 을 싣는다). */}
          {stop.mark ? <DataErrorMark code="RS-01" text={stop.mark} next={stop.next} /> : <p className="capa-empty-line">{stop.line}</p>}
          {stop.basis ? <span className="shk-basis">{stop.basis}</span> : null}
        </div>
      ) : null}
      {empty ? (
        <div className="shk-toolbar">
          <p className="shk-caption">
            {empty.line} <Help text={empty.help} />
          </p>
          {empty.basis ? <span className="shk-basis">{empty.basis}</span> : null}
        </div>
      ) : null}

      {compareNote ? (
        <p className="shk-mark-line-text">
          <Icon name="account_tree" />
          {compareNote}
        </p>
      ) : null}
      {progressError ? (
        <DataErrorMark code="RS-01" text={progressError.mark} next={progressError.next} dataKey={null} />
      ) : null}
      {progressSummary ? <ProgressSummaryView summary={progressSummary} /> : null}
      {kpis || downloads ? (
        // 요약 넷 · 작업 단추는 한 줄 값 띠(D3-Q5 줄 2 move) — 단추는 띠 오른쪽 끝. 지금 앱은 작업 줄을 계산 앞에 다시 그려 다시 읽는
        // 동안에도 진하다(.capa-stale-keep) — 값 칸만 흐린다.
        <ValueBand
          items={kpis?.items ?? []}
          label="필요 단축 일정 요약"
          dataKey="shk-band"
          className="shk-band capa-stale-keep"
          stale={staleMark(view)}
          actions={
            downloads ? (
              <>
                <Downloads
                  label={downloads.label}
                  items={downloads.items.map((item) => ({ ...item, href: fileHref(source, ask, item.key) }))}
                />
                {baselines && save ? (
                  <BaselineSave
                    baselines={baselines}
                    refusal={save.refusal}
                    token={save.token}
                    query={query}
                    notify={notify}
                    onSaved={() => void refresh()}
                  />
                ) : null}
                {baselines?.selected && baselines.canSave ? (
                  <BaselineDelete
                    selected={baselines.selected}
                    notify={notify}
                    onDeleted={() => {
                      patch({ compare: null, compareName: null })
                      void refresh()
                    }}
                  />
                ) : null}
                {/* 기준 값 글은 계획 · LOB 요약 제목 줄 끝(D3-Q5 줄 3) — 그 요약이 없는 회차만 띠 끝에. */}
                {basis && !lob ? <span className="shk-basis">{basis.text}</span> : null}
              </>
            ) : null
          }
        />
      ) : null}

      {progressNote ? <ProgressNoteLine note={progressNote} /> : null}
      {board?.shown ? (
        <Expander title={board.title} icon="view_list" open={boardOpen} onToggle={setBoardOpen} name="equipment_shortening_board_box">
          <div className="shk-controls">
            <label className="shk-field">
              <span className="shk-field-label">
                카드 차례{' '}
                <Help text="보드와 공정 카드의 차례입니다(강조 공정은 늘 맨 위). 「기준선 대비 악화 먼저」 는 「진척 비교」 에서 기준선을 골랐을 때 씁니다 — 아니면 표시순서입니다." />
              </span>
              <select className="shk-select" value={board.orderName} onChange={(event) => patch({ order: event.target.value })}>
                {board.orders.map((order) => (
                  <option key={order} value={order}>
                    {order}
                  </option>
                ))}
              </select>
            </label>
            <label className="shk-field">
              <span className="shk-field-label">
                기한 임박(일) <Help text="목표 Qual(신규는 필요 Qual)이 오늘부터 이 날수 안인 호기를 「기한 임박」 에 모읍니다." />
              </span>
              <input
                className="shk-input"
                type="number"
                min={1}
                max={board.dueMax}
                step={1}
                defaultValue={board.dueDays}
                key={board.dueDays}
                onBlur={(event) => {
                  const value = Number(event.target.value)
                  if (Number.isInteger(value) && value >= 1 && value <= board.dueMax && value !== board.dueDays) patch({ due: value })
                }}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') event.currentTarget.blur()
                }}
              />
            </label>
          </div>
          {board.orderFallback ? (
            <p className="shk-mark-line-text">
              <Icon name="sort" />
              {board.orderFallback.text} <Help text={board.orderFallback.help} />
            </p>
          ) : null}
          {/* 표 도구 막대 띄움 — 막대가 바로 위 「기한 임박(일)」 칸을 덮지 않게(지금 보드 앞 toolbar_clearance). 두 앱 잰 값: 칸 아래 → 표 위
              52px = 칸 사이 14 + st.space 24 + 칸 사이 14, 새 펼침 안은 칸 사이가 10 이라 띄움 32. */}
          <div className="capa-table-room" aria-hidden="true" style={{ height: 32 }} />
          {/* 줄을 누르면 그 공정을 강조한다(지금 보드 표 줄 고르기 — 공정 필터는 건드리지 않는다). */}
          {/* oxlint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions */}
          <div
            className="shk-board-pick"
            onClick={(event) => {
              const row = (event.target as HTMLElement).closest('tbody tr')
              const label = row?.querySelector('td')?.textContent ?? null
              const hit = board.rowProcesses?.find(([text]) => text === label)
              if (!hit) return
              reveal.current = hit[1]
              pickBoard(hit[1])
            }}
          >
            <DataTable screen={SCREEN} name="board" table={board.table} label={board.title} />
          </div>
          <Expander title={board.imminent.title} icon="alarm" open={imminentOpen} onToggle={setImminentOpen} name="equipment_shortening_imminent">
            {board.imminent.table ? (
              <DataTable screen={SCREEN} name="imminent" table={board.imminent.table as TableBlock} label={board.imminent.title} />
            ) : (
              <p className="shk-caption">{board.imminent.empty}</p>
            )}
          </Expander>
          {'title' in board.delayed ? (
            <Expander title={board.delayed.title} icon="running_with_errors" open={delayedOpen} onToggle={setDelayedOpen} name="equipment_shortening_delayed">
              {board.delayed.table ? (
                <DataTable screen={SCREEN} name="delayed" table={board.delayed.table} label={board.delayed.title} />
              ) : (
                <p className="shk-caption">{board.delayed.empty}</p>
              )}
            </Expander>
          ) : (
            <p className="shk-mark-line-text">
              <Icon name="history" />
              {board.delayed.text} <Help text={board.delayed.help} />
            </p>
          )}
        </Expander>
      ) : null}

      {lob ? <Lob lob={lob} basis={basis?.text ?? null} /> : null}
      {listEmpty ? <p className="shk-caption">{listEmpty}</p> : null}
      {notice ? (
        <div className="shk-highlight-notice" data-key="equipment_shortening_highlight_notice">
          {notice.text ? (
            <p className="shk-mark-line-text">
              {notice.icon ? <Icon name={notice.icon} /> : null}
              {notice.text}
            </p>
          ) : null}
          <Button label={notice.off} kind="tertiary" icon="close" dataKey="equipment_shortening_highlight_off" onClick={highlightOff} />
        </div>
      ) : null}
      {progressCards ? (
        <div className="shk-card-stack">
          {progressCards.items.map((item) => (
            <ProgressCard key={item.process} card={item} onLink={openScreen} />
          ))}
          {progressCards.outside.map((item) => (
            <ProgressCard key={`out-${item.process}`} card={item} />
          ))}
        </div>
      ) : null}
      {cards ? (
        <div className="shk-card-stack">
          {cards.items.map((item) => (
            <ProcessCard key={item.process} card={item} onLink={openScreen} />
          ))}
        </div>
      ) : null}

      <LevelDialog
        open={levelOpen}
        field={level}
        onClose={() => setLevelOpen(false)}
        onPick={(picked) => {
          setLevelOpen(false)
          patch({ level: picked })
        }}
      />
      <CumulativeDialog
        open={cumulativeOpen}
        data={cumulative}
        onClose={() => setCumulativeOpen(false)}
        notify={notify}
        refresh={refresh}
        fillQuery={query}
      />
      <QualDialog open={qualOpen} title={QUAL_TITLE} icon="calculate" onClose={() => setQualOpen(false)} />
    </div>
    </RailFrame>
  )

  /** 「모두의 기본으로 저장」 — 카드에 보인 기간 · 공정을 함께 공용 조회 조건으로 쓴다(관리자부터 — 창구 · 등급은 그대로, 부르는 때만
   *  단추 누름으로). 결과 · 거절 글은 서버가 짓고 알림창으로 간다(지금 저장 단추 결). */
  async function shareDefault() {
    if (!card || 'mark' in card) return
    await write(() => sendJson('PUT', '/shortening/filter-profile', query(), { start: card.start, end: card.end, processes: card.selected }), notify)
  }
}

export function ConditionsBody(props: {
  card: CardValues | undefined
  baselines: Baselines | undefined
  ask: Ask
  patch: (next: Partial<Ask>) => void
  upeh: Upeh
  setUpeh: (next: Upeh) => void
  /** 「모두의 기본으로 저장」 단추가 부른다 — 관리자부터(card.canShare)만 단추가 선다. */
  onShare?: (() => Promise<unknown>) | undefined
  /** 화면 값으로 다시 읽는 동안 단추를 잠근다 — 카드가 아직 앞 값이라 고른 값과 다른 몸이 가지 않게. */
  shareLocked?: boolean | undefined
}) {
  const { card, baselines, ask } = props
  if (!card) return null
  if ('mark' in card) {
    // 멈춘 회차 — 「현재 일정 기준」 전환은 같은 자리에 서고(지금 화면) 그 밑에 표지 한 줄.
    return (
      <>
        {card.bases ? (
          <div className="shk-dialog-section">
            <div className="shk-row-inline">
              <fieldset className="shk-segmented" aria-label="현재 일정 기준" data-key="equipment_shortening_basis_v1">
                {card.bases.map((value) => (
                  <button key={value} type="button" aria-pressed={card.basis === value} onClick={() => props.patch({ basis: value })}>
                    {value}
                  </button>
                ))}
              </fieldset>
              <Help text={card.basisHelp ?? null} />
            </div>
          </div>
        ) : null}
        <p className="shk-caption">
          {card.mark.text} <Help text={card.mark.help} />
        </p>
      </>
    )
  }
  const months = card.monthOptions
  return (
    <div className="shk-dialog-section">
      <div className="shk-row-inline">
        <fieldset className="shk-segmented" aria-label="현재 일정 기준" data-key="equipment_shortening_basis_v1">
          {card.bases.map((value) => (
            <button key={value} type="button" aria-pressed={card.basis === value} onClick={() => props.patch({ basis: value })}>
              {value}
            </button>
          ))}
        </fieldset>
        <Help text={card.basisHelp} />
      </div>
      {baselines ? (
        <label className="shk-field">
          <span className="shk-field-label">
            진척 비교 <Help text={baselines.compareHelp} />
          </span>
          <select
            className="shk-select"
            data-key="equipment_shortening_compare_v1"
            value={baselines.compare}
            onChange={(event) => {
              const id = event.target.value
              const name = baselines.options.find((option) => option.id === id)?.name ?? null
              props.patch(id === '-' ? { compare: null, compareName: null } : { compare: id, compareName: name })
            }}
          >
            {baselines.options.map((option) => (
              <option key={option.id} value={option.id}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
      ) : null}
      <p className="shk-mark-line-text">
        <Icon name="groups" />
        공용 설정 <Help text={card.sharedHelp} />
      </p>
      <div className="shk-two">
        <label className="shk-field">
          <span className="shk-field-label">시작 월</span>
          <select
            className="shk-select"
            data-key="equipment_shortening_start_month_v1"
            value={card.start ?? ''}
            onChange={(event) => props.patch({ start: Number(event.target.value), end: ask.end ?? card.end })}
          >
            {months.map((month) => (
              <option key={month.value} value={month.value}>
                {month.label}
              </option>
            ))}
          </select>
        </label>
        <label className="shk-field">
          <span className="shk-field-label">끝 월</span>
          <select
            className="shk-select"
            data-key="equipment_shortening_end_month_v1"
            value={card.end ?? ''}
            onChange={(event) => props.patch({ end: Number(event.target.value), start: ask.start ?? card.start })}
          >
            {months.map((month) => (
              <option key={month.value} value={month.value}>
                {month.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      {card.swapped ? <p className="shk-caption">시작 월이 끝 월보다 늦어 바꿔 읽었습니다.</p> : null}
      <ProcessPicker
        name={card.processName}
        empty={card.processEmpty}
        clearLabel={card.processClear}
        options={card.processes}
        selected={card.selected}
        onApply={(values) => props.patch({ processes: values })}
      />
      {card.absent ? (
        <p className="shk-mark-line-text">
          <Icon name="visibility_off" />
          {card.absent.text} <Help text={card.absent.help} />
        </p>
      ) : null}
      {card.canShare && props.onShare ? <ShareDefault label={card.shareLabel} onShare={props.onShare} locked={props.shareLocked ?? false} /> : null}
      <UpehControls field={card.upeh} upeh={props.upeh} setUpeh={props.setUpeh} />
    </div>
  )
}

/** 「공용 설정」 묶음 끝 저장 단추 — 누르는 동안 잠가 두 번 누름을 막는다(쓰기는 부르는 쪽). */
function ShareDefault(props: { label: string; onShare: () => Promise<unknown>; locked: boolean }) {
  const [busy, setBusy] = useState(false)
  return (
    <Button
      label={props.label}
      icon="save"
      busy={busy}
      disabled={busy || props.locked}
      dataKey="equipment_shortening_share_default"
      onClick={() => {
        setBusy(true)
        void props.onShare().finally(() => setBusy(false))
      }}
    />
  )
}
