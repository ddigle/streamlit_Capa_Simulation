// Purpose: 개선 지도 화면 — 탭 줄 바로 아래 옆 판(왼쪽 도면 섬 · 오른쪽 카드 창), 섬 첫 줄 「카드 넣기」 와 접힌 카드 창 펴기 단추, 사이드바 조회 조건(기간 · 층 · 분류 · 상태) · 층 보기의 화면 조작 상자(보기 종류 — 핀 · 밀도 · 구역). 섬 사건(점 · 핀 · 풀림 · 층 열기 · 기준일)으로 카드 창을 열고, 도면 밖 가장자리 표지는 카드 목록의 그 번호로 가며, 목록에서 넘어온 주소(층 · 카드 · 범위 · 분류)를 받는다.
// 카드 창의 머리 줄(제목 · 자리 · 닫기)과 빈 옆 판 값 한 줄은 옆 판 머리(접기 단추 앞)에 선다 — 접기 단추가 혼자 한 줄을 차지하지 않는다(UI-LAY-13 · UI-LAY-09).
// 저장소가 off 면 Alarm 상태 한 줄(IM-11), unset · error 면 섬 위 「데이터 Error」 와 까닭 오류 사건 알림이다. 층 보기 「레이아웃 인쇄」 의 빠진 설비명 · 실패도 Space 현황처럼 알림창 한 줄이다(printNote). 카드 창에 저장하지 않은 초안이 있으면 넘어옴 · 다른 핀 · 층 옮김 앞에서 한 번 묻는다.
// 다시 읽기가 거절 · 실패면 마지막으로 받은 보기를 둔 채(섬 · 카드 창 · 쓰던 초안) 알림과 낡음 표지만 낸다 — 「데이터 Error」 는 한 번도 받지 못했을 때만이다.
import { useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { IMPROVE_KEY } from '../../improve/api.ts'
import { CardWindow } from '../../improve/CardWindow.tsx'
import { CARD_TEXT } from '../../improve/cardText.ts'
import { ImproveCatsField, ImproveFloorField, ImproveStateField } from '../../improve/Conditions.tsx'
import { cardsHref, dropMapLink, readMapLink, type MapLink } from '../../improve/link.ts'
import type { PrepDeps } from '../../improve/photoPrep.ts'
import { dayBounds, followRange, localDay, mapQuery } from '../../improve/query.ts'
import { MARK_TEXT, storeMark, useStoreAlarm, writeLocked } from '../../improve/storeState.ts'
import type { ImproveCard } from '../../improve/types.ts'
import { PageConditionRow } from '../../shell/Sidebar.tsx'
import { openAddress } from '../../shell/navigate.ts'
import { SidebarPageBox, SidebarPageCondition } from '../../shell/slots.tsx'
import { postPrintNote, useEditorAssets } from '../../space/api.ts'
import type { IslandEvent, ModuleLoader } from '../../space/bridge.ts'
import { SpaceIsland } from '../../space/SpaceIsland.tsx'
import { alertsStore } from '../../state/alerts.ts'
import { useApp } from '../../state/app.ts'
import { localEditsStore, useDropLocalEditsOnUnmount } from '../../state/localEdits.ts'
import { readScreenValue, useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { Button } from '../../ui/kit/Button.tsx'
import { ConfirmDialog } from '../../ui/kit/ConfirmDialog.tsx'
import { Segmented } from '../../ui/kit/Segmented.tsx'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'
import { readSideHeld, SidePane, writeSideHeld } from '../../ui/SidePane.tsx'
import { DateRangeField } from '../../ui/stlike/DateRangeField.tsx'
import { UnfinishedStop } from '../pending/index.tsx'
import { sceneOf, useMapView } from './api.ts'
import {
  editorCall,
  FIRST_VIEW,
  isFloorView,
  islandImprove,
  MAP_MODES,
  nextFocusToken,
  rangeAfterApply,
  readAsOf,
  readCancel,
  readNavigate,
  readOff,
  readPin,
  readPoint,
  readPrintNote,
  type CardOpen,
  type MapAnswerData,
  type MapDraft,
  type MapFocus,
  type MapMode,
  type MapView,
} from './mapState.ts'
import { MAP_PATH, MAP_TEXT, PAGE, SCREEN, TITLE, VIEW_TEXT } from './texts.ts'
import './improve_map.css'

const SIDE_STORE = 'capa.improve.side.v1'
const SIDE_STACK_MEDIA = '(max-width: 640px)'
const MODE_OPTIONS = MAP_MODES.map((mode) => ({ value: mode, label: VIEW_TEXT[mode] }))
const SIDE_KEYS = {
  frame: 'improve_map_frame',
  left: 'improve_map_left',
  right: 'improve_map_right',
  splitter: 'improve_map_splitter',
  body: 'improve_map_side_body',
}

export type ImproveMapProps = {
  /** 시험 · 다른 실행 환경이 섬 모듈 부르기를 바꾼다. */
  loadModule?: ModuleLoader
  /** 사진 굽기 길(시험 — 기본은 브라우저 캔버스). */
  prep?: PrepDeps
}

function patchView(patch: Partial<MapView>): void {
  writeScreenValue(SCREEN, 'view', { ...readScreenValue<MapView>(SCREEN, 'view', FIRST_VIEW), ...patch })
}

export default function ImproveMap(props: ImproveMapProps) {
  const [view] = useScreenValue<MapView>(SCREEN, 'view', FIRST_VIEW)
  const [placing, setPlacing] = useState(false)
  const [draft, setDraft] = useState<MapDraft | null>(null)
  const [open, setOpen] = useState<CardOpen>(null)
  const [focus, setFocus] = useState<MapFocus | null>(null)
  const [draftSeq, setDraftSeq] = useState(0)
  // 묻고 버린 뒤 같은 카드 창이 남으면 쓰던 칸을 걷도록 창을 새로 세운다.
  const [windowSeq, setWindowSeq] = useState(0)
  const [dirty, setDirty] = useState(false)
  const [asking, setAsking] = useState<{ run: () => void } | null>(null)
  const [folded, setFolded] = useState(() => readSideHeld(SIDE_STORE, true).folded)
  // 접힌 카드 창 펴기 단추를 세울 섬 첫 줄 칸 — 틀 위에 혼자 한 줄을 두지 않는다(UI-LAY-13).
  const [railSlot, setRailSlot] = useState<HTMLElement | null>(null)
  // 옆 판 머리 칸 — 카드 창 머리 줄 · 빈 옆 판 값 한 줄이 선다(접기 단추가 그 줄 끝).
  const [headSlot, setHeadSlot] = useState<HTMLElement | null>(null)
  // 마지막으로 받은 보기 — 뒤 읽기가 거절 · 실패여도 섬 · 카드 창을 둔다.
  const [lastView, setLastView] = useState<MapAnswerData | null>(null)
  const rootRef = useRef<HTMLDivElement>(null)
  const dirtyRef = useRef(false)
  const queryClient = useQueryClient()
  const theme = useApp((state) => state.theme)
  const assets = useEditorAssets()

  const query = mapQuery({ asof: view.asof, range: view.range, cats: view.cats, state: view.state }, theme)
  const result = useMapView(view.floor, query)
  const scene = result.isError ? null : sceneOf(result.data, view.floor)
  const fresh = scene?.kind === 'view' ? scene.view : null
  if (fresh && fresh !== lastView) setLastView(fresh)
  const readFailed = result.isError || scene?.kind === 'failed'
  const shown = fresh ?? (readFailed ? lastView : null)
  const kept = !fresh && shown !== null
  const floorView = shown && isFloorView(shown) ? shown : null
  const call = shown ? editorCall(shown.editor) : null
  const epoch = call && typeof call.data['epoch'] === 'string' ? call.data['epoch'] : null
  const echoAsof = shown?.improve.asof ?? null
  const today = shown?.meta.today ?? echoAsof ?? ''

  // 저장하지 않은 카드 초안 — 껍데기의 떠나기 확인 · 탭 점(localEditsStore)과 화면 안 물음(guard)이 같은 값을 본다.
  useDropLocalEditsOnUnmount(SCREEN, rootRef)
  useEffect(() => {
    dirtyRef.current = dirty
    localEditsStore.getState().set(SCREEN, dirty ? { page: TITLE, names: [MAP_TEXT.editsName], top: MAP_TEXT.editsTop } : null)
  }, [dirty])
  const guard = useCallback((run: () => void) => {
    if (dirtyRef.current) setAsking({ run })
    else run()
  }, [])

  const unfold = useCallback(() => {
    setFolded(false)
    writeSideHeld(SIDE_STORE, { ...readSideHeld(SIDE_STORE, true), folded: false })
  }, [])
  const openCard = useCallback(
    (no: number) => {
      setPlacing(false)
      setDraft(null)
      setOpen((held) => (held && 'no' in held && held.no === no ? held : { no }))
      unfold()
    },
    [unfold],
  )
  const openDraft = useCallback(
    (point: MapDraft) => {
      setPlacing(false)
      setDraft(point)
      setDraftSeq((value) => value + 1)
      setOpen({ draft: true })
      unfold()
    },
    [unfold],
  )
  const closeCard = useCallback(() => {
    setOpen(null)
    setDraft(null)
    setFocus(null)
    setDirty(false)
  }, [])

  // 목록에서 넘어옴 — 처음 그릴 때 · 주소가 바뀔 때(popstate) · 숨었다 다시 보일 때 이 화면 주소면 읽고 걷는다.
  const applyLink = useCallback(
    (link: MapLink) => {
      // 카드를 띄우러 오면 핀 갈래로 선다(밀도 · 구역 갈래에는 핀이 없다).
      patchView({ floor: link.floor, range: link.range, cats: link.cats, ...(link.card === null ? {} : { mode: 'pin' as const }) })
      setPlacing(false)
      setDraft(null)
      if (link.card === null) {
        setOpen((held) => (held && 'draft' in held ? null : held))
        return
      }
      setOpen({ no: link.card })
      setFocus({ no: link.card, token: nextFocusToken() })
      unfold()
    },
    [unfold],
  )
  useEffect(() => {
    const take = () => {
      if (!window.location.pathname.replace(/\/+$/, '').endsWith(MAP_PATH)) return
      const link = readMapLink(window.location.search)
      if (!link) return
      dropMapLink()
      guard(() => applyLink(link))
    }
    take()
    window.addEventListener('popstate', take)
    return () => window.removeEventListener('popstate', take)
  }, [guard, applyLink])

  // 도면에 없는 층(R16 422) — FAB 로 서고 카드 창은 그대로 둔다.
  const noFloor = scene?.kind === 'no_floor' && !result.isPlaceholderData
  useEffect(() => {
    if (noFloor) patchView({ floor: null })
  }, [noFloor])

  // 저장소 없음(off) — Alarm 상태 한 줄. off 가 아니게 되면 같은 열쇠로 해소한다.
  const offRaised = useRef(false)
  const storeState = shown?.store.state ?? null
  const offWhy = shown?.can.why ?? null
  useEffect(() => {
    if (storeState === null) return
    const off = storeState === 'off'
    if (!off && !offRaised.current) return
    offRaised.current = off
    const text = offWhy ?? ''
    alertsStore.getState().ingest([{ code: 'IM-11', kind: 'state', level: 'check', short: text, full: text, scope: 'improve', fp: 'off', active: off }], PAGE)
  }, [storeState, offWhy])

  // 「데이터 Error」 표지의 짝 — 까닭은 오류 사건 알림(UI-NTF-08).
  useStoreAlarm(shown?.store ?? null, PAGE)

  // 보기를 못 받음 — 까닭은 알림창, 화면 자리는 「데이터 Error」.
  const failedText = result.isError ? SHELL_TEXT.failed : scene?.kind === 'failed' ? (scene.message ?? SHELL_TEXT.failed) : null
  useEffect(() => {
    if (failedText) alertsStore.getState().ingest([{ code: 'FL-04', kind: 'event', level: 'error', short: failedText, full: failedText }], PAGE)
  }, [failedText])

  // 「카드 넣기」 — 층 보기 · 저장소 ready · 쓰기 됨 · 섬이 섰을 때만. FAB 는 늘 잠근다.
  const addWhy: string | null = !shown
    ? null
    : !floorView
      ? shown.can.write
        ? MAP_TEXT.fabWhy
        : (shown.can.why ?? MAP_TEXT.fabWhy)
      : (writeLocked(shown.store, shown.can) ?? (shown.store.state === 'ready' ? null : (shown.can.why ?? MARK_TEXT)))
  const islandReady = Boolean(assets.data && call)
  // 잠기면 넣기 손짓도 풀린 셈이다(누름은 보이는 값에서 뒤집는다).
  const placingOn = placing && !addWhy && islandReady

  // 층 옮김(섬 FAB 블록 · 사이드바 「층」) — 넣던 자리 · 넣기 꼴 창은 걷고, 열린 카드는 둔다.
  const goFloor = useCallback(
    (floor: string | null) => {
      guard(() => {
        patchView({ floor })
        setPlacing(false)
        setDraft(null)
        setOpen((held) => (held && 'draft' in held ? null : held))
      })
    },
    [guard],
  )

  const onEvent = useCallback(
    (event: IslandEvent) => {
      if (event.kind === 'state') {
        const day = event.name === 'asOf' ? readAsOf(event.value) : null
        if (day && day !== (readScreenValue<MapView>(SCREEN, 'view', FIRST_VIEW).asof ?? echoAsof)) patchView({ asof: day })
        return
      }
      if (event.name === 'improvePoint') {
        const point = readPoint(event.value, epoch)
        if (point) guard(() => openDraft(point))
      } else if (event.name === 'improvePin') {
        const no = readPin(event.value, epoch)
        if (no !== null) guard(() => openCard(no))
      } else if (event.name === 'improveOff') {
        const no = readOff(event.value, epoch)
        const plan = floorView?.improve
        if (no !== null && plan) openAddress(cardsHref({ find: no, floor: plan.floor, range: { start: plan.from, end: plan.to } }))
      } else if (event.name === 'improveCancel') {
        if (readCancel(event.value, epoch)) setPlacing(false)
      } else if (event.name === 'navigate') {
        const floor = readNavigate(event.value, epoch)
        if (floor) goFloor(floor)
      } else if (event.name === 'printNote') {
        // 층 보기 「레이아웃 인쇄」 의 빠진 설비명 · 인쇄 문서 실패 — Space 현황과 같은 길(글 · 종류 · 코드는 서버 print-note 가 짓는다).
        const note = readPrintNote(event.value, epoch)
        const floor = floorView?.improve.floor
        if (!note || !floor) return
        const raise = (code: string, level: 'info' | 'error', text: string) =>
          alertsStore.getState().ingest([{ code, kind: 'event', level, short: text, full: text }], PAGE)
        postPrintNote(floor, note).then(
          (answer) => {
            if (answer.text && answer.code) raise(answer.code, answer.kind, answer.text)
          },
          () => raise('FL-04', 'error', SHELL_TEXT.failed),
        )
      }
    },
    [epoch, echoAsof, floorView, guard, goFloor, openCard, openDraft],
  )

  const onSaved = useCallback(
    (saved: { no: number; card: ImproveCard | null; purged?: boolean }) => {
      void queryClient.invalidateQueries({ queryKey: IMPROVE_KEY })
      if (saved.purged) {
        closeCard()
        return
      }
      setDraft(null)
      setOpen((held) => (held && 'no' in held && held.no === saved.no ? held : { no: saved.no }))
    },
    [queryClient, closeCard],
  )

  const improve = useMemo(
    () => (shown ? islandImprove({ view: shown, placing: placingOn, draft, open, focus, mode: view.mode }) : null),
    [shown, placingOn, draft, open, focus, view.mode],
  )
  const extra = useMemo(() => (improve ? { improve } : null), [improve])

  if (scene?.kind === 'stop') {
    return (
      <div className="imp-map" ref={rootRef} data-testid="improve-map">
        <h1 className="capa-sr-only">{TITLE}</h1>
        <UnfinishedStop stop={scene.stop} />
      </div>
    )
  }

  const mark = shown ? storeMark(shown.store) : null
  const lead = (
    <>
      <Button
        label={MAP_TEXT.add}
        icon="add_location_alt"
        kind="secondary"
        size="sm"
        pressed={placingOn}
        disabled={!islandReady || Boolean(addWhy)}
        why={addWhy}
        name="improve_map_add"
        testId="improve-map-add"
        onClick={() => setPlacing(!placingOn)}
        onKeyDown={(event) => {
          if (event.key !== 'Escape' || !placingOn) return
          event.preventDefault()
          setPlacing(false)
        }}
      />
      <span ref={setRailSlot} className="imp-map-rail-slot" data-testid="improve-map-rail-slot" />
    </>
  )
  const left = (
    <div className="imp-map-left" data-stale={kept ? 'true' : undefined}>
      {mark ? <DataErrorMark code={mark.code} text={mark.text} next={mark.next} /> : null}
      {(failedText && !shown) || (shown && !call) ? <DataErrorMark code="FL-04" text={MARK_TEXT} next={null} /> : null}
      {assets.data && call ? (
        <SpaceIsland
          key={call.key}
          islandKey={call.key}
          assets={assets.data}
          data={call.data}
          onEvent={onEvent}
          lead={lead}
          extra={extra}
          {...(props.loadModule ? { loadModule: props.loadModule } : {})}
        />
      ) : null}
    </div>
  )

  const cardDraft =
    open && 'draft' in open && draft && floorView ? { floor: floorView.improve.floor, x: draft.x, y: draft.y, asof: floorView.improve.asof } : null
  const side =
    shown && open && ('no' in open || cardDraft) ? (
      <CardWindow
        key={'no' in open ? `card-${open.no}-${windowSeq}` : `draft-${draftSeq}`}
        draft={cardDraft}
        no={'no' in open ? open.no : null}
        categories={shown.categories}
        can={shown.can}
        limits={shown.limits}
        notices={shown.notices}
        today={today}
        page={PAGE}
        onClose={closeCard}
        onSaved={onSaved}
        onDirty={setDirty}
        headSlot={headSlot}
        {...(props.prep ? { prep: props.prep } : {})}
      />
    ) : headSlot ? (
      createPortal(<EmptyLine testId="improve-map-no-card">{MAP_TEXT.noCard}</EmptyLine>, headSlot)
    ) : null

  const echo = shown?.improve ?? null
  // 기간 줄은 답을 받기 전에도 같은 자리에 선다 — 보는 날을 모르면 화면 값 · 브라우저 날로 셈하고 칸은 잠근다.
  const rangeDay = echoAsof ?? view.asof ?? localDay()
  const bounds = dayBounds(rangeDay)
  const rangeShown = echo ? { start: echo.from, end: echo.to } : (view.range ?? followRange(rangeDay))
  return (
    <div className="imp-map" ref={rootRef} data-testid="improve-map">
      <h1 className="capa-sr-only">{TITLE}</h1>
      <SidePane
        left={left}
        head={<div ref={setHeadSlot} className="imp-map-side-head" data-testid="improve-map-side-head" />}
        railLabel={MAP_TEXT.rail}
        folded={folded}
        onFold={setFolded}
        store={SIDE_STORE}
        stackMedia={SIDE_STACK_MEDIA}
        keys={SIDE_KEYS}
        railSlot={railSlot}
      >
        {side}
      </SidePane>
      {floorView ? (
        <SidebarPageBox screen={SCREEN} name="improve_view" title={VIEW_TEXT.box} icon="layers">
          <Segmented<MapMode>
            label={VIEW_TEXT.label}
            options={MODE_OPTIONS}
            value={view.mode}
            onChange={(mode) => patchView({ mode })}
            size="sm"
            name="improve_map_mode"
            testId="improve-map-mode"
          />
        </SidebarPageBox>
      ) : null}
      <SidebarPageCondition>
        <PageConditionRow
          slug="improve_range"
          name={MAP_TEXT.range}
          field={
            <DateRangeField
              label={MAP_TEXT.range}
              start={rangeShown.start}
              end={rangeShown.end}
              min={bounds.min}
              max={bounds.max}
              today={rangeDay}
              chips={[{ label: MAP_TEXT.followLabel, group: MAP_TEXT.followGroup, aria: MAP_TEXT.followAria, range: followRange(rangeDay), name: 'follow' }]}
              bounded={false}
              clearable={false}
              disabled={!echo}
              name="improve_map_range"
              testId="improve-map-range"
              onApply={(range) => {
                if (range.start && range.end && echoAsof) patchView({ range: rangeAfterApply(range, echoAsof) })
              }}
            />
          }
        />
        <ImproveFloorField floors={shown?.floor_list ?? []} value={view.floor} disabled={!shown} onPick={goFloor} />
        <ImproveCatsField categories={shown?.categories ?? []} value={view.cats} onApply={(cats) => patchView({ cats })} />
        <ImproveStateField value={view.state} onApply={(state) => patchView({ state })} />
      </SidebarPageCondition>
      <ConfirmDialog
        open={asking !== null}
        title={CARD_TEXT.leaveTitle}
        confirmLabel={CARD_TEXT.leaveMove}
        danger
        onConfirm={() => {
          const run = asking?.run
          setAsking(null)
          dirtyRef.current = false
          setDirty(false)
          setWindowSeq((value) => value + 1)
          run?.()
        }}
        onClose={() => setAsking(null)}
        name="improve_map_leave"
      >
        <p>{CARD_TEXT.leaveLost}</p>
      </ConfirmDialog>
    </div>
  )
}
