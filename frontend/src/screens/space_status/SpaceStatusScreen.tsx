// Purpose: Space 현황 — 편집기 섬(지금 editor.js 그대로) 위의 화면 전체.
// 사이드바 「Space 도면」 상자(FAB 전체 · 층 바로 가기 ·
// 공식과 견주기 · 반입 일정)와 「Space 조건」 카드(색 기준 · 그룹), 본문(저장 줄 · 도면 · 반출/이설 한 마디 ·
// 층 목록과 층 사용 편집). 「배치 편집」 켜기는 저장 줄 왼쪽 끝이고, 줄이 서지 않는 동안(보기 · 저장할 배치 변경 없음)은 도면 첫 줄 왼쪽
// 끝(섬 칸 `lead`)에 선다 — 본문 위에 켜기 혼자 한 줄을 세우지 않는다(UI-LAY-13). 저장 줄의 「적용」 · 「편집 취소」 는
// 섬의 숨은 두 단추를 누르고(`commandRef`), 섬이 알린 적용 전 상태(`edits`)를 그린 편집기 · epoch 의 것만 쓴다.
// 「설비 찾기」 칸은 도면 도구 줄(섬)이다 — FAB(보기 · 편집)은 도면 data `find` 가, 층 보기는 이 화면이 같은 후보를 얹어(`floorFind.ts`)
// 세운다. 섬 이벤트는 지금 화면 콜백과 같은 뜻으로 받는다:
//   asOf → 기준일을 바꿔 다시 묻는다 · navigate → 그 층을 연다(비활성 층은 열지 않음) · find → 고른 설비의 층을 연다(비활성 층도 연다 · 맞춤 ·
//   도면 밖 알림 — 지금 `_find_unit`). 둘 다 층 사용 초안이 있으면 열기 전에 앱 안 확인창으로 묻고 확인한 때만 초안을 버리고 연다(섬의 브라우저
//   확인 글은 받지 않아 섬은 묻지 않는다 — 층 보기에서 연 층의 설비를 찾으면 버릴 것이 없어 묻지 않는다) ·
//   apply → 서버 편집본에 얹는다(새 epoch 로 편집기가 다시 선다 — 「호기 정보」 창 칸이 막혀 거부되면 같은 epoch 에 막힌 칸 판정을 싣는다) ·
//   sheetCheck(「호기 정보」 창 칸 「확인만」) → 서버 판정을 같은 epoch 편집기 data `sheetVerdict` 로 · 새로 막힌 칸 EQ-25 는 알림 칸으로 ·
//   focusHidden → 알림 · pick → 누른 호기로 쥔다(필요 단축 칸이 선 층 보기에서만 온다) ·
//   printNote(층 보기 「레이아웃 인쇄」 — 빠진 설비명 · 인쇄 실패) → 그린 epoch 값만 서버가 지은 글로 알림(지금 `_print_note`).
// 쓰기 결과 글은 알림 칸(알림창 · Alarm)으로, 층 사용 저장 거절 · 충돌 · 층 열기 거절은 층 목록 알림 상자에 남기고 알림창 · Alarm 에도
// 한 번 낸다(지금 `space_floor_list._notice` → `render_flash` — 안내는 알림창으로만).
// 색 기준 「필요 단축」(지금 space_shortening_view): 카드에 현재 일정 기준 전환 · 흐리게 · 기준 달 줄, 조회 조건 패널에 목표 확보율
// 줄(누르면 필요 단축 일정과 같은 팝업), FAB 아래 요약 · 추가 호기, 층 아래 칸(칩 · 누른 호기 · 목록). 배치 편집 중에는 쉰다.
// 필요 단축 일정 「도면에서 보기」 주소(?layer=short&floor=&proc=&target=)는 받는 즉시 색 기준 · 목표 · 칩 · 층을 적고 걷는다.
// 「3D 보기」(상자 반입 일정 밑 토글 — FAB 전체 · 배치 편집 중에는 값을 쥔 채 잠김)를 켠 층 보기는 섬 자리에 3D 칸(늦게 받는 조각)이
// 서고, 「배치 편집」 켜기는 그 칸 머리 조각에 선다. 3D 통로는 층 사용 초안이 없을 때만 그 층을 열고, 닿은 층의 3D 칸이 떠나온 층의
// 통로 앞에 선다. 3D 칸의 기준일은 섬 asOf 와 같은 칸에 적고 다시 묻는다(같은 층이면 칸은 다시 서지 않는다). 3D 를 그릴 수 없으면
// 토글을 끄고 알린다. 도면과 3D 는 보던 설비를 잇는다 — 켜면 도면에서 고른 호기(섬 `chosen`)를 3D 칸에 넘기고, 끄면 3D 에서 보던 설비를 도면의
// 맞춤 신호로 얹는다(도면을 다시 묻지 않는다). 개선 지도가 사이드바에 서는 사람(끄개 · 숨긴 화면이면 상자가 빠짐)만 3D 머리 줄에 「개선 카드」 가 서고,
// 켬 · 범위는 화면 값이다(층을 옮겨도 남음). 켠 동안만 그 층 핀을 묻고(improvePins.ts), 「자세히」 는 보기 전용 카드 창(CardDialog — 켰을 때 받는 조각)을 연다.
import { useQueryClient } from '@tanstack/react-query'
import { Component, lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useDocumentTheme } from '../../charts/theme.ts'
import { postPrintNote } from '../../space/api.ts'
import { islandChosen, islandEdits, type IslandCommand, type IslandEdits, type IslandEvent, type ModuleLoader } from '../../space/bridge.ts'
import { isLiveBasis } from '../../space/live.ts'
import type { AlertNote } from '../../api/types.ts'
import { SpaceIsland } from '../../space/SpaceIsland.tsx'
import { SPACE3D_CODES, SPACE3D_TEXT } from '../../space3d/texts.ts'
import type { FloorRef } from '../../space3d/types.ts'
// 3D 칸의 기다림 칸(같은 높이 빈 칸)이 조각을 받기 전에도 서게 칸 꼴을 함께 싣는다.
import '../../space3d/space3d.css'
import { alertsStore, eventKey } from '../../state/alerts.ts'
import { CHANGES_KEY } from '../../state/changes.ts'
import { appStore, useApp } from '../../state/app.ts'
import { useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { noteFloorDraftPending } from '../../state/spaceFloorDraft.ts'
import { sharedProcessStore, useSharedProcess } from '../../state/sharedProcess.ts'
import { SharedProcessPicker } from '../../shell/processField.tsx'
import { ConfirmDialog } from '../../ui/kit/ConfirmDialog.tsx'
import { LevelDialog } from '../required_shortening/dialogs.tsx'
import { FIRST_ASK, type Ask as ShorteningAsk } from '../required_shortening/api.ts'
import '../required_shortening/shortening.css'
import { FabLayerSummary, FloorLayerPanel, LayerCard, LayerStopMark, RestNote } from './LayerParts.tsx'
import { LiveCard } from './LiveCard.tsx'
import { SessionLineView } from './SessionLine.tsx'
import {
  applyPath,
  BASIS_HIDDEN,
  fetchSessionStamp,
  sheetCheckPath,
  refusalText,
  sendJson,
  useDraftSummary,
  useDrawing,
  useEditorAssets,
  useFloorStateEditor,
  useScreenView,
  type ApplyAnswer,
  type DiscardAnswer,
  type DrawingQuery,
  type FloorLayerQuery,
  type FloorStateAnswer,
  type LayerQuery,
  type SaveAnswer,
  type SheetCheckAnswer,
  type SpaceTarget,
} from './api.ts'
import { floorFind } from './floorFind.ts'
import { changedCount, FloorList, savedDraft, type FloorDraft } from './FloorList.tsx'
import { UnsavedPanel } from './UnsavedPanel.tsx'
import { StButton, StCaption, StCheckbox, StNotice, StPopover, StRadio, StSelect, StToggle } from './widgets.tsx'
import { invalidateSharedData, useManifest } from '../../api/queries.ts'
import { dayBounds, followRange, localDay } from '../../improve/query.ts'
import { useStoreAlarm } from '../../improve/storeState.ts'
import { floorDays } from '../../space3d/day.ts'
import type { Space3DImprove } from '../../space3d/Space3DView.tsx'
import type { DayRange } from '../../ui/stlike/dateRange.ts'
import { DateRangeField } from '../../ui/stlike/DateRangeField.tsx'
import { islandAssumed, LOCKED_TEXT, pinsQuery, pinsRangeAfter, pinsShown, usePins } from './improvePins.ts'
import { followPair, noteEquipmentEdits } from '../../api/equipmentScenario.ts'
import { fetchEquipmentActivation } from '../../api/scenarioMgmt.ts'
import { ApiError } from '../../api/client.ts'
import { rebuiltNoticeId } from '../../state/rebuiltNotice.ts'
import { Heading, Slot } from '../../ui/controls.tsx'

// 3D 보기 — three 를 실은 조각은 켰을 때만 받는다. React.lazy 는 한 번 거절된 받기를 쥐고 있어, 못 받으면 늦게 부르기를 새로 지어
// 다음에 켤 때 다시 받는다.
const loadSpace3D = () => import('../../space3d/Space3DView.tsx')
let Space3DView = lazy(loadSpace3D)
// 3D 개선 카드 「자세히」 의 보기 전용 카드 창 — 카드 창 조각은 처음 열 때 받는다.
const CardDialog = lazy(() => import('../../improve/CardDialog.tsx').then((module) => ({ default: module.CardDialog })))
/** 개선 지도 화면 이름 — 껍데기 상자(react_groups)에 이 화면이 있으면 개선 카드를 볼 수 있는 사람이다. */
const IMPROVE_PAGE = 'improve_map'

/** 3D 칸 울타리 — 조각을 못 받았거나 칸이 그리다 멈추면 화면 전체를 멈춤 판으로 바꾸지 않고 3D 를 끄고 도면으로 돌아간다(onFail). */
class Space3DBoundary extends Component<{ onFail: () => void; children: ReactNode }, { failed: boolean }> {
  override state = { failed: false }

  static getDerivedStateFromError(): { failed: boolean } {
    return { failed: true }
  }

  override componentDidCatch(error: unknown): void {
    console.error('Space3D', error)
    Space3DView = lazy(loadSpace3D)
    this.props.onFail()
  }

  override render(): ReactNode {
    return this.state.failed ? <div className="capa-space3d" data-testid="capa-space3d-wait" /> : this.props.children
  }
}

/** 선 3D 칸의 표지 — 3D 칸과 같은 Suspense 안에 두어 조각을 다 받아 칸이 선 뒤에만 서고, 그 층의 칸이 내려가면(화면 탭을 떠나도) 알린다. */
function Stood3d({ floor, onDown }: { floor: string; onDown: (floor: string) => void }) {
  useEffect(() => () => onDown(floor), [floor, onDown])
  return null
}

const SCREEN = 'space_status'
const SHORTENING_SCREEN = 'required_shortening'
const PAGE_TITLE = 'Space 현황'
// 색 기준 「필요 단축」(지금 space_color_basis.SPACE_SHORTENING_BASIS) — 공통 줄을 읽는 보기.
const SHORTENING_BASIS = '필요 단축'
// 조회 조건 패널의 목표 확보율 줄(지금 target_level_field slug space_target).
const LEVEL_SLUG = 'space_target'
// 새 색 기준의 시드 수 — 「다시 만들기」 는 0 ~ 9999 를 하나씩 돈다.
const SEED_COUNT = 10_000
const DAY = /^\d{4}-\d{2}-\d{2}$/
// 설비 시나리오를 옮긴 뒤 다시 받지 않는 질의(세션 줄 「최신 rM 불러오기」 와 같다).
const STABLE_QUERY_KEYS = new Set(['me', 'guide'])
// 누름 · 키 입력이 설비 세션 표지를 묻는 가장 짧은 사이 — 한 번 누름의 눌림 · 키 여럿을 한 번으로 묶는다.
const STAMP_GAP_MS = 1_000

/** 알림 하나 — `short` 는 알림창 짧은 글(없으면 `text`), `text` 는 Alarm 전문. `id` 가 있으면 이 탭에서 한 번만 띄운다. */
export type SpaceNotice = { kind: 'info' | 'warning' | 'error' | 'success'; code: string; text: string; short?: string; id?: string }

// 층 목록 알림 칸의 알림창 코드 — 지금 화면 `queue_flash` 의 종류별 기본(`alerts.FLASH_CODES`).
const FLOOR_NOTICE_CODES = { info: 'FL-02', warning: 'FL-03', error: 'FL-04' } as const

export { rebuiltNoticeId }

/** 필요 단축 일정 「도면에서 보기」 로 온 주소 하나(`nonce` 가 바뀔 때마다 한 번 받는다). */
export type LayerLink = { nonce: number; floor: string | null; process: string | null; target: number | null }

type ChipHeld = { value: string | null; level: number | null }

export type SpaceStatusProps = {
  initialFloor?: string | null
  onFloorChange?: (floor: string | null) => void
  onNotice?: (notice: SpaceNotice) => void
  loadModule?: ModuleLoader
  /** 조건 칸을 놓을 자리 — 껍데기가 「Space 도면」 상자 · 「Space 조건」 카드(사이드바 포털)에 꽂는다. */
  placeControls?: (parts: { box: ReactNode; conditions: ReactNode }) => ReactNode
  /** 필요 단축 일정 「도면에서 보기」 도착(입구가 주소에서 읽어 넘긴다). */
  link?: LayerLink | null
  /** 받은 도착 주소를 걷는다(층 낱말만 남긴다). */
  onLinkTaken?: (floor: string | null) => void
  /** 다른 화면 열기(「필요 단축 일정에서 이 공정 보기」). */
  onOpenScreen?: (path: string, params: Record<string, string>) => void
}

/** 「C1 3F」 → 「C1-3F」(주소 낱말). */
export function floorParam(label: string): string {
  return label.trim().replace(/\s+/, '-')
}

/** 그려 둔 도면의 층(주소 낱말) — 층을 옮기는 동안은 떠나온 층의 도면이 서 있어 연 층과 다르다. 층 도면이 아니면 null. */
function drawnFloorOf(data: Readonly<Record<string, unknown>> | undefined): string | null {
  return data?.['scope'] === 'floor' && typeof data['floor'] === 'string' ? floorParam(data['floor']) : null
}

function record(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : null
}

/** FAB 도면 도구 줄 「설비 찾기」 칸 — 섬(그림자 뿌리) 안에 있다. */
function findField(): HTMLElement | null {
  const island = document.querySelector('[data-testid="capa-space-screen"] .capa-space-island-host')
  return island?.shadowRoot?.querySelector<HTMLElement>('.sle-find-input') ?? null
}

/** 서버가 돌려준 「호기 정보」 창 칸 판정 — 그린 편집기(열쇠 · epoch)에만 싣는다(지금 화면은 같은 epoch 의 다음 회차 data 에 싣는다). */
type SheetBack = { key: string; epoch: string; verdict: Record<string, unknown> | null; refused: Record<string, unknown> | null }

/** 판정 하나를 쥔 것에 얹는다 — 같은 편집기 · epoch 면 다른 갈래(확인 · 거부)는 남기고, 다르면 새로 쥔다. */
function heldSheet(
  held: SheetBack | null,
  key: string,
  epoch: string,
  part: { verdict: Record<string, unknown> } | { refused: Record<string, unknown> },
): SheetBack {
  const base = held && held.key === key && held.epoch === epoch ? held : { key, epoch, verdict: null, refused: null }
  return { ...base, ...part }
}

/** 층 사용 초안이 있는 동안의 자리 고르기 — 「변경을 버리고 열기」 를 체크해야 고를 수 있다(지금 화면 팝오버 꼴). */
function Guarded(props: { pending: boolean; label: string; discardLabel: string; children: (locked: boolean) => ReactNode }) {
  const [checked, setChecked] = useState(false)
  if (!props.pending) return <>{props.children(false)}</>
  return (
    <StPopover label={props.label} icon="warning" stretch>
      <div className="capa-space-stack">
        <StCheckbox label={props.discardLabel} checked={checked} onChange={setChecked} />
        {props.children(!checked)}
      </div>
    </StPopover>
  )
}

export function SpaceStatusScreen(props: SpaceStatusProps) {
  const { onFloorChange, onNotice } = props
  const queries = useQueryClient()
  const [target, setTarget] = useState<SpaceTarget>(() =>
    props.initialFloor ? { scope: 'floor', floor: props.initialFloor } : { scope: 'fab' },
  )
  // 배치 편집은 층 · FAB 이 따로다(지금 화면 EDIT_MODE_KEY · FAB_EDIT_MODE_KEY).
  const [floorEdit, setFloorEdit] = useState(false)
  const [fabEdit, setFabEdit] = useState(false)
  const editing = target.scope === 'fab' ? fabEdit : floorEdit
  const [asOf, setAsOf] = useState<string | null>(null)
  const [basis, setBasis] = useScreenValue<string | null>(SCREEN, 'basis', null)
  // 공통 줄(Capa 시나리오 · 조회기간)은 색 기준이 「필요 단축」 일 때만 선다(지금 navigation SPACE_STATUS ConditionTabs) —
  // 그 밖에는 설비 시나리오 줄 · 화면 칸만.
  const readsCommon = basis === SHORTENING_BASIS
  useEffect(() => {
    appStore.getState().noteCommonRows(SCREEN, { scenario: readsCommon, period: readsCommon })
  }, [readsCommon])
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  // 현재 일정 기준 · 시작 · 끝 월 · 기한 임박 날수는 필요 단축 일정 화면 값 칸(같은 계획 키 — 지금 같은 세션 칸).
  const [shorteningAsk, setShorteningAsk] = useScreenValue<ShorteningAsk>(SHORTENING_SCREEN, 'ask', FIRST_ASK)
  // 목표는 Space 칸 — 비면 필요 단축 일정 목표를 따른다(지금 LEVEL_FIELD seed_keys), 그것도 없으면 서버 첫 값(110%).
  const [spaceLevel, setSpaceLevel] = useScreenValue<number | null>(SCREEN, 'layer.level', null)
  const [dim, setDim] = useScreenValue(SCREEN, 'layer.dim', true)
  const [chips, setChips] = useScreenValue<Readonly<Record<string, ChipHeld>>>(SCREEN, 'layer.chips', {})
  // 누른 호기(지금 SPACE_PICKED_KEY — 층마다 하나) · 이번에 눌렀나(지금 take_unit_pick).
  const [picked, setPicked] = useScreenValue<{ floor: string; unit: string | null; now: boolean } | null>(SCREEN, 'layer.picked', null)
  const [levelOpen, setLevelOpen] = useState(false)
  const level = spaceLevel ?? shorteningAsk.level
  const layer: LayerQuery | null = useMemo(
    () =>
      readsCommon
        ? {
            level,
            basis: shorteningAsk.basis,
            start: shorteningAsk.start,
            end: shorteningAsk.end,
            due: shorteningAsk.due,
            dim,
          }
        : null,
    [readsCommon, level, shorteningAsk.basis, shorteningAsk.start, shorteningAsk.end, shorteningAsk.due, dim],
  )
  const [off, setOff] = useScreenValue<readonly string[]>(SCREEN, `off.${basis ?? ''}`, [])
  // 새 색 기준의 가상 값 시드 — 두 기준이 하나를 나눈다(새로고침하면 0).
  const [seed, setSeed] = useScreenValue(SCREEN, 'live.seed', 0)
  const [compare, setCompare] = useScreenValue(SCREEN, 'compare', false)
  const [arrival, setArrival] = useScreenValue(SCREEN, 'arrival', false)
  const [view3d, setView3d] = useScreenValue(SCREEN, 'view3d', false)
  // 3D 칸이 처음 설 때 데려갈 곳 — 통로로 연 층이면 떠나온 층 이름(그 통로 앞에 선다), 도면에서 켰으면 고른 호기(그 앞에 선다). 다른 길로 층을 열거나
  // 칸이 한 번 섰다 내려가면 걷는다.
  const [arrival3d, setArrival3d] = useState<{ floor: string; from: string | null; unit: string | null } | null>(null)
  // 3D 를 끌 때 도면에 넘긴 호기(그린 편집기 열쇠의 것 — 도면이 다시 설 때 한 번 고르고 맞춘다). id 가 null 이면 넘길 호기가 없음이다.
  const [handed, setHanded] = useState<{ key: string; id: string | null; token: string } | null>(null)
  const handedCount = useRef(0)
  // 도면이 알린 고른 호기(다시 그리지 않는다 — 3D 를 켜는 누름만 읽는다) · 3D 칸의 「보던 설비」 묻기.
  const chosenRef = useRef<{ key: string; epoch: string; id: string | null } | null>(null)
  const lookedRef = useRef<(() => string | null) | null>(null)
  const [focus, setFocus] = useState<{ floor: string; id: string; token: string } | null>(null)
  const [floorEditing, setFloorEditing] = useScreenValue(SCREEN, 'floorState.editing', false)
  const [floorDraft, setFloorDraft] = useScreenValue<FloorDraft | null>(SCREEN, 'floorState.draft', null)
  const [floorNotice, setFloorNotice] = useState<{ kind: 'warning' | 'error'; text: string } | null>(null)
  const [floorConfirm, setFloorConfirm] = useState<FloorStateAnswer['confirm'] | null>(null)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const floorEditor = useFloorStateEditor(floorEditing && target.scope === 'fab')
  // 층 사용 초안이 있나 — 저장본과 다른 층이 하나라도 있을 때만(되돌려 같아진 초안은 잃을 것이 없다 — 지금 화면
  // `floor_state_draft_pending` 과 같은 뜻).
  const floorPending = useMemo(() => {
    if (!floorEditing || floorDraft === null || !floorEditor.data) return false
    return changedCount(floorDraft, savedDraft(floorEditor.data), floorEditor.data) > 0
  }, [floorDraft, floorEditing, floorEditor.data])
  // 사이드바 설비 시나리오 팝업이 가정 시나리오를 불러오기 전에 물을 수 있게 바깥 표지로 적는다(지금 floor_state_draft_pending).
  useEffect(() => {
    noteFloorDraftPending(floorPending)
  }, [floorPending])
  const theme = useDocumentTheme()
  // 공용 공정 값(B7) — 이 화면 선택지에 있는 것만 서버가 도면에 건다(지금 render_process_filter · _space_rows).
  const processes = useSharedProcess((state) => state.values)
  const processOrigin = useSharedProcess((state) => state.origin)
  // 주소 낱말 `?floor=` 를 연 층에 맞춘다 — 탭을 옮겼다 돌아오면(<Activity> 가 효과를 다시 돌린다) 껍데기가 화면 path 만
  // 적은 주소에 연 층을 다시 단다(새로고침 · 즐겨찾기로 그 층이 열린다 — 지금 화면 FLOOR_PARAM).
  useEffect(() => {
    onFloorChange?.(target.scope === 'floor' ? target.floor : null)
  }, [onFloorChange, target])

  const floorLayer: FloorLayerQuery | null = useMemo(() => {
    if (target.scope !== 'floor' || !layer) return null
    const held = chips[target.floor]
    const mine = picked && picked.floor === target.floor ? picked : null
    return { chip: held?.value ?? null, chipLevel: held?.level ?? null, picked: mine?.unit ?? null, pickedNow: mine?.now ?? false }
  }, [target, layer, chips, picked])

  const query: DrawingQuery = useMemo(
    () => ({
      theme,
      target,
      mode: editing ? 'edit' : 'view',
      asOf,
      basis,
      off,
      // 잠긴 토글 값은 쥔 채 보내지 않는다 — 견주기는 편집 중이 아닐 때, 반입 일정은 층 보기에서만.
      compare: compare && !editing,
      arrival: arrival && !editing && target.scope === 'floor',
      processes,
      origin: processOrigin,
      revision,
      period,
      // 배치 편집 중에는 필요 단축 보기가 쉰다 — 편집기 요청에 그 값을 싣지 않는다(바꿔도 편집기를 다시 묻지 않게).
      layer: editing ? null : layer,
      floorLayer: editing ? null : floorLayer,
      seed: editing ? 0 : seed,
    }),
    [theme, target, editing, asOf, basis, off, compare, arrival, processes, processOrigin, revision, period, layer, floorLayer, seed],
  )
  const focusQuery = focus && target.scope === 'floor' && focus.floor === target.floor && !editing ? focus : null
  const assets = useEditorAssets()
  const drawing = useDrawing(query, focusQuery)
  // 배치 편집을 켠 채 둔 살려 둔 탭 — 그 사이 남이 그 시나리오에 다른 배치를 저장해 편집기 창구가 잠김(`meta.editLocked`, 옛 판
  // 거절은 409 layout_locked)으로 답하면 편집을 끄고 보기로 다시 받는다. 지금 화면은 잠기면 「배치 편집」 을 끈 채 꺼진 칸으로
  // 세우고 잠금 줄 · 저장 안 한 배치 상자(「배치 저장 잠김」 · 한 단계 불러오기)를 보인다.
  const drawingError = drawing.error
  const editLocked = Boolean(drawing.data?.meta.editLocked)
  useEffect(() => {
    const refused = drawingError instanceof ApiError && drawingError.status === 409 && drawingError.code === 'layout_locked'
    if (!refused && !editLocked) return
    // 서버가 알린 잠금(바깥 상태)에 편집 토글을 맞추는 동기화다.
    // oxlint-disable-next-line react/set-state-in-effect
    if (target.scope === 'floor') setFloorEdit(false)
  }, [drawingError, editLocked, target.scope])
  const meta = drawing.data?.meta
  // 남의 저장 · 발행 뒤 Space 표지(「배치 잠김」 · 세션 줄 · 편집 잠금)는 다음 누름에 선다 — 지금 앱은 회차(누름)마다 설비
  // 시나리오 목록을 다시 읽는다(DB stat). 새 앱은 이 화면 안(사이드바 상자 · 카드 포함) 누름 · 키 입력 때 설비 세션 표지만 묻고,
  // 받아 둔 도면의 표지와 다르면 Space 를 다시 받는다(살린 질의 30초 문턱을 기다리지 않음). 화면을 옮기는 누름은 이 화면 밖이라
  // 묻지 않는다.
  const stamp = meta?.stamp ?? null
  const stampAsked = useRef(0)
  // 편집본 · 세션을 바꾼 때(이 탭의 적용 · 저장 · 버리기, 남의 저장 · 발행을 알아챈 때) — 그 앞에 받은 화면 묶음 답의 상태 표지는 싣지
  // 않는다(아래 상태 알림 효과).
  const writtenAt = useRef(0)
  const noteWrite = useCallback(() => {
    writtenAt.current = Date.now()
  }, [])
  const recheckStamp = useCallback(() => {
    if (!stamp) return
    const now = Date.now()
    if (now - stampAsked.current < STAMP_GAP_MS) return
    stampAsked.current = now
    fetchSessionStamp().then(
      (answer) => {
        if (answer.stamp === stamp) return
        // 남의 저장 · 발행 — 그 앞에 받은 답(옛 범위 · 옛 편집본 표지)은 캐시로 다시 서도 싣지 않는다(반박 B6 — 두 앱 장면
        // w10-space b6-a: 가정 세션 · 적용 · 남의 공통 저장 뒤 층 줄로 다시 열면 옛 범위 표지가 새 범위 줄을 닫고 또 세웠다).
        noteWrite()
        void queries.invalidateQueries({ queryKey: ['space'], refetchType: 'active' })
      },
      () => undefined,
    )
  }, [stamp, queries, noteWrite])
  const call = drawing.data?.editor
  const epoch = typeof call?.data['epoch'] === 'string' ? call.data['epoch'] : null
  // 「호기 정보」 창 칸 판정(칸 「확인만」 답 · 막힌 칸으로 거부한 적용 답) — 같은 편집기 · epoch 의 data 에 얹어 섬을 다시 부른다(편집기는
  // 같은 epoch 라 고친 칸을 그대로 두고 판정만 받는다). 다음 도면 답도 서버가 쥔 같은 판정을 싣는다.
  const [sheetBack, setSheetBack] = useState<SheetBack | null>(null)
  const islandData = useMemo(() => {
    if (!call) return null
    if (!sheetBack || sheetBack.key !== call.key || sheetBack.epoch !== epoch) return call.data
    return {
      ...call.data,
      ...(sheetBack.verdict ? { sheetVerdict: sheetBack.verdict } : {}),
      ...(sheetBack.refused ? { sheetRefused: sheetBack.refused } : {}),
    }
  }, [call, epoch, sheetBack])
  // 도면 data — 3D 에서 넘겨받은 호기를 맞춤 신호(`focus` — 「설비 찾기」 와 같은 길)로 얹는다. 넘겨받은 뒤에는 앞선 찾기의 맞춤 신호를 되살리지 않는다.
  // 화면의 focus 로 쥐지 않는다 — 주소에 실려 도면을 다시 묻는다.
  const callKey = call?.key ?? null
  const planData = useMemo(() => {
    if (!islandData || !handed || handed.key !== callKey) return islandData
    const rest: Record<string, unknown> = { ...islandData }
    delete rest['focus']
    return handed.id === null ? rest : { ...rest, focus: { id: handed.id, token: handed.token } }
  }, [islandData, handed, callKey])
  const drawnFloor = drawnFloorOf(call?.data)
  const canEdit = meta?.toggles.edit.visible !== false
  // 섬이 알린 적용 전 상태(편집기 열쇠와 함께 쥔다 — 다른 편집기 · epoch 의 것은 쓰지 않는다).
  const [edits, setEdits] = useState<{ key: string; edits: IslandEdits } | null>(null)
  const liveEdits = edits && call && edits.key === call.key && edits.edits.epoch === epoch ? edits.edits : null
  // 저장 줄 「적용」 · 「편집 취소」 가 섬에 누름을 보내는 함수(섬이 서 있는 동안만).
  const commandRef = useRef<((act: IslandCommand) => void) | null>(null)
  // 「배치 편집」 켜기는 저장 줄 ↔ 도면 첫 줄로 자리를 옮겨 다시 선다 — 켜기에 있던 초점을 새 자리로 옮긴다(도면 첫 줄 칸은 섬이 다시 선
  // 뒤에야 보여 몇 프레임 기다린다).
  const screenRef = useRef<HTMLDivElement>(null)
  const toggleFocus = useRef(false)
  const view = useScreenView(
    { theme, asOf, basis, off, compare: compare && !editing, arrival: false, processes, origin: processOrigin, revision, period, layer, seed, editing },
    true,
  )
  const screen = view.data?.screen
  // 호기 없는 화면은 색 기준 라디오가 없다 — 남은(또는 「도면에서 보기」 주소가 적은) 「필요 단축」 이면 공통 줄을 끌 길이 없어
  // 기본 값으로 되돌린다(지금 `sidebar_rows_stale` — 회차 끝에 한 번 더 돈다). 다른 기준은 그대로 둔다(지금도 세션 값 그대로).
  const noFleet = Boolean(screen?.noFleet) && !view.isPlaceholderData
  useEffect(() => {
    if (noFleet && basis === SHORTENING_BASIS) setBasis(null)
  }, [noFleet, basis, setBasis])
  // 막힌 새 색 기준 — 서버가 거절했거나(등급이 내려감 · 「이 등급으로 보기」) 카드에 더는 서지 않으면 기본 색 기준으로 되돌린다. 끝난 물음의
  // 거절만 읽는다: 막혔던 열쇠에는 옛 거절이 남아 있어, 풀린 뒤 다시 고른 첫 누름을 다시 묻는 동안의 그 거절로 튕기지 않게 한다.
  const basisRefused = [drawing, view].some((asked) => asked.fetchStatus === 'idle' && asked.error instanceof ApiError && asked.error.code === BASIS_HIDDEN)
  const basisGone = isLiveBasis(basis) && Boolean(screen) && !view.isPlaceholderData && !screen?.card.live
  useEffect(() => {
    if (!isLiveBasis(basis) || !(basisRefused || basisGone)) return
    // 쥐고 있던 기본 색 기준의 묶음은 막히기 전 카드일 수 있다 — 낡혀 두면 되돌아갈 때 다시 물어 선택지도 함께 걷힌다.
    if (basisRefused) void queries.invalidateQueries({ queryKey: ['space', 'screen'], refetchType: 'none' })
    setBasis(null)
  }, [basis, basisRefused, basisGone, setBasis, queries])
  const screenLayer = readsCommon ? (screen?.layer ?? null) : null
  const floorLayerMeta = target.scope === 'floor' && !editing ? (meta?.layer ?? null) : null

  // 조회 조건 줄을 껍데기에 알린다 — 공통 줄(시나리오 · 조회기간 — 서버가 껍데기 줄 그대로) 뒤에 공용 공정 줄(B7), 필요 단축을
  // 고른 동안 그 뒤에 목표 확보율 줄(설비 시나리오 줄은 껍데기가 공통 줄 뒤 · 공정 줄 앞에 끼운다 — 지금 패널 차례). 같은 값은
  // 껍데기가 거른다. 앞 조건의 자리 채움 응답으로는 알리지 않는다.
  const processRow = view.data?.process
  useEffect(() => {
    if (!screen || view.isPlaceholderData) return
    // 필요 단축을 끈 화면은 서버가 공통 줄을 싣지 않는다(시뮬레이션 쪽을 열지 않음) — 공정 줄만 알려 앞서 알린 목표 줄이 남지
    // 않게 한다(공통 줄은 그 동안 껍데기가 읽지 않음).
    const base = screen.conditions ?? { items: [], rows: [], selected: [period?.[0] ?? 0, period?.[1] ?? 0] as [number, number] }
    const levelRows = base.rows.filter((row) => row.slug === LEVEL_SLUG)
    const rows = [...base.rows.filter((row) => row.slug !== LEVEL_SLUG), ...(processRow ? [processRow] : []), ...levelRows]
    const items = rows.flatMap((row) => [row.name, ...(row.status ? [row.status.text] : []), row.value])
    appStore.getState().noteConditions(SCREEN, { ...base, items, rows })
    // 그린 선택지를 적어 둔다 — 바깥 틀 탭 표지 · 머리 칩이 이 화면에 걸린 · 없는 공정을 가른다(지금 render_process_filter 의 note_drawn).
    if (processRow?.options.length) sharedProcessStore.getState().noteDrawn(processRow.screen, 'multi', processRow.options)
  }, [screen, view.isPlaceholderData, processRow, period])
  // 상태 알림 — 같은 지문은 껍데기가 거른다. 새 답마다 넣는다(앞 답과 같은 꼴이라 구조 공유로 같은 객체여도) — 적용 답이 세운
  // 겹침 줄(EQ-17)을 적용 뒤 묶음 답을 거른 채 저장 뒤 꺼진 표지가 닫게(표지는 지문 · id 로 걸러 몇 번 넣어도 같다).
  // 편집본 · 세션을 바꾼 때(이 탭의 적용 · 저장 · 버리기 답, 남의 저장 · 발행을 알아챈 표지 · 다시 세운 편집본) 앞에 받은 묶음 답은 싣지 않는다 — 질의 열쇠가 바뀌어(배치 편집을 끄고 FAB 으로
  // 옮김 등) 캐시의 그 앞 회차 답이 먼저 서면 옛 편집본의 표지(편집 앞 꺼진 EQ-17)가 열린 줄을 「해소」 로 닫고, 곧 온 새 답이 같은
  // 줄을 또 세웠다(반박 B6 — 두 앱 장면 w10-space eq05-c: 지금 앱은 회차마다 그 회차 표지만 내 EQ-17 줄 하나). 쓰기 뒤에 받은
  // 답은 열쇠를 바꿨다 돌아와 캐시로 서도(30초 문턱 안) 그 화면 표지라 싣는다(지금 앱 회차마다 그 화면 표지).
  const viewAnswered = view.dataUpdatedAt
  useEffect(() => {
    if (!screen || view.isPlaceholderData || !viewAnswered) return
    if (viewAnswered < writtenAt.current) return
    if (screen.alerts?.length) alertsStore.getState().ingest(screen.alerts, { title: PAGE_TITLE, href: SCREEN })
  }, [screen, view.isPlaceholderData, viewAnswered])

  // 층 칸 — 서버가 칩을 풀었으면(목표를 바꿔 「단축 없음」 · 칩 밖 공정 호기를 누름) 칩 칸을 비우고, 칩을 본 목표를 지금
  // 목표로 적는다(지금 release_process_chip). 누른 호기가 이 층에 없으면 푼다. 「이번에 누름」 표지는 한 번만 싣는다.
  useEffect(() => {
    if (!floorLayerMeta || target.scope !== 'floor' || drawing.isPlaceholderData) return
    const floor = target.floor
    const held = chips[floor]
    const shownLevel = screenLayer?.level.value ?? null
    if (floorLayerMeta.released && held?.value) setChips({ ...chips, [floor]: { value: null, level: null } })
    else if (held?.value && shownLevel !== null && held.level !== shownLevel) setChips({ ...chips, [floor]: { value: held.value, level: shownLevel } })
    if (picked && picked.floor === floor) {
      if (picked.unit !== null && floorLayerMeta.picked === null) setPicked(null)
      else if (picked.now) setPicked({ ...picked, now: false })
    }
  }, [floorLayerMeta, target, drawing.isPlaceholderData, chips, setChips, picked, setPicked, screenLayer])

  // 누른 호기는 필요 단축 칸만 쓴다 — 그 보기가 쉬는 동안(다른 색 기준 · 배치 편집)에는 풀어 둔다(지금 앱과 같다). 섬은 그 동안 누름을 보내지 않으므로
  // 남겨 두면 다시 켤 때 낡은 호기가 도면의 고르기를 덮는다. 다시 켜면 섬이 지금 고른 호기를 한 번 보낸다.
  const picksRest = !readsCommon || editing
  useEffect(() => {
    if (picksRest && picked) setPicked(null)
  }, [picksRest, picked, setPicked])

  // 조회 조건 패널의 목표 확보율 값 칸 — 누르면 이 화면 팝업(보기가 쉬는 배치 편집 중에는 열지 않는다).
  const resting = screenLayer?.resting ?? false
  useEffect(() => {
    if (!readsCommon) return
    const onClick = (event: MouseEvent) => {
      const clicked = event.target as HTMLElement | null
      if (clicked?.closest(`[data-slug="${LEVEL_SLUG}"] .capa-condition-field`) && !resting) setLevelOpen(true)
    }
    document.addEventListener('click', onClick)
    return () => document.removeEventListener('click', onClick)
  }, [readsCommon, resting])
  const summary = useDraftSummary(canEdit && Boolean(meta))
  // 도면 답이 편집본을 다시 세웠거나(남의 저장 — 번호 · 세대가 바뀜) 층 배치 편집 잠김이 바뀌었으면 저장 안 한 배치 상자 재료도
  // 다시 받는다(「배치 저장 잠김」 · 한 단계 불러오기 · 다시 얹은 건수). 표지마다 한 번만 — 상자 답이 표지를 바꾸지 않아 되돌지
  // 않는다. 처음 표지는 상자가 처음 받으므로 건너뛴다.
  const draftSign = meta
    ? `${meta.draftId ?? ''}|${meta.generation}|${target.scope === 'floor' ? String(meta.toggles.edit.lock !== null) : 'fab'}`
    : null
  const seenSign = useRef<string | null>(null)
  useEffect(() => {
    if (draftSign === null || draftSign === seenSign.current) return
    const first = seenSign.current === null
    seenSign.current = draftSign
    if (!first) void queries.invalidateQueries({ queryKey: ['space', 'draft'], refetchType: 'active' })
  }, [draftSign, queries])
  // 배치 편집본이 미저장 ↔ 저장됨으로 바뀌면 사이드바 설비 시나리오 줄 배지 · 머리 띠 꼬리를 다시 묻는다(3차 eq-scenario). 머리 띠 변경 칩 ·
  // 탭 점(껍데기 변경 목록 — 쓰기 수가 열쇠라 읽기 답이 편집본을 다시 세운 때는 저절로 다시 묻지 않는다)도 함께 — 남의 저장이 내 편집을
  // 버린 회차에 지금 앱은 칩 · 탭 점이 곧바로 걷힌다(두 앱 장면 w12-space badge-s8 — 새 앱만 「변경 1 · 설비 미저장」 · 탭 점이 남았다).
  const draftPending = summary.data?.pending
  useEffect(() => {
    if (draftPending === undefined) return
    noteEquipmentEdits(queries)
    void queries.invalidateQueries({ queryKey: [CHANGES_KEY] })
  }, [draftPending, queries])

  const notify = useCallback(
    (kind: SpaceNotice['kind'], code: string, text: string, short?: string | null, id?: string | null) =>
      onNotice?.({ kind, code, text, ...(short ? { short } : {}), ...(id ? { id } : {}) }),
    [onNotice],
  )
  // 층 목록 알림 칸 — 알림창 · Alarm 에 한 번 내고 경고 · 오류만 층 목록 곁에도 남긴다(지금 `render_flash` 의 곁 칸 · 설계 규칙
  // UI-NTF-03). 안내(「바뀐 층이 없습니다.」)는 알림창으로만 간다.
  const showFloorNotice = useCallback(
    (kind: keyof typeof FLOOR_NOTICE_CODES, text: string) => {
      notify(kind, FLOOR_NOTICE_CODES[kind], text)
      setFloorNotice(kind === 'info' ? null : { kind, text })
    },
    [notify],
  )
  // 도면 답이 남의 저장으로 다시 세운 편집본을 실으면(`rebuilt` — 다음 적용 · 버리기 · 저장까지 모든 답이 싣는다) 알림창 ·
  // Alarm 에 사건 알림 EQ-05 를 한 번 낸다(지금 앱은 편집본을 다시 세운 회차에 낸다 — ensure_equipment_drafts). 다시 세운
  // 편집본 번호를 id 로 실어 같은 편집본의 다른 답 · 적용 답이 또 띄우지 않는다.
  const rebuiltNote = meta?.rebuilt ?? null
  const rebuiltShort = meta?.rebuiltShort ?? null
  const rebuiltDraft = meta?.draftId ?? null
  const rebuiltSeen = useRef<string | null>(null)
  useEffect(() => {
    if (!rebuiltNote || !rebuiltDraft) return
    // 다시 세운 편집본을 처음 받은 때 — 그 앞 묶음 답은 옛 편집본 표지다(표지 확인 없이 도면 답이 먼저 알린 길).
    if (rebuiltSeen.current !== rebuiltDraft) {
      rebuiltSeen.current = rebuiltDraft
      noteWrite()
    }
    notify('warning', 'EQ-05', rebuiltNote, rebuiltShort, rebuiltNoticeId(rebuiltDraft))
  }, [notify, noteWrite, rebuiltNote, rebuiltShort, rebuiltDraft])
  const refresh = useCallback(() => queries.invalidateQueries({ queryKey: ['space'], refetchType: 'active' }), [queries])

  const forgetFloorDraft = useCallback(() => {
    setFloorDraft(null)
    setFloorEditing(false)
    setFloorConfirm(null)
    setFloorNotice(null)
  }, [setFloorDraft, setFloorEditing])

  const openTarget = useCallback(
    (next: SpaceTarget, options?: { discard?: boolean; focus?: { id: string } | null }) => {
      if (options?.discard) forgetFloorDraft()
      setArrival3d(null)
      setHanded(null)
      setTarget(next)
      setFocus(next.scope === 'floor' && options?.focus ? { floor: next.floor, id: options.focus.id, token: crypto.randomUUID().slice(0, 8) } : null)
      onFloorChange?.(next.scope === 'floor' ? next.floor : null)
    },
    [forgetFloorDraft, onFloorChange],
  )

  // 아직 답을 받지 못한 「호기 정보」 창 칸 「확인만」 — 「적용」 은 그 답 뒤에 보낸다. 요청 둘의 서버 도착 차례가 바뀌어 같은 칸을 두 번
  // 알리지 않게 그 차례를 지킨다. 지금 화면은 판정이 닿기 전에 누른 「적용」 이 확인과 한 회차에 합쳐 확인 트리거가 사라지고 적용
  // 거부가 「「적용」 누름」 으로 알린다(두 앱 장면 w11-sp3 after-refused) — 그래서 「적용」 이 기다린 확인의 알림(EQ-25)은 붙들었다가
  // 적용 답을 보고 낸다: 막힌 칸으로 거부했으면 서버가 그 칸을 거부 알림으로 싣고(`held` — 붙든 확인의 마운트 · seq), 아니면 붙든
  // 알림을 그대로 낸다(지금 화면은 다시 보낸 확인이 「「호기 정보」 칸 확정」 으로 알림).
  const pendingCheck = useRef<{ done: Promise<void>; mount: string; seq: number } | null>(null)
  const heldAlerts = useRef<AlertNote[] | null>(null)
  // 「호기 정보」 창 칸 막음 알림(EQ-25)의 사건 열쇠 — 그 칸 값을 버리면 풀린 것으로 걷는다(알림창 칸 걷음 · Alarm 줄 해소). 버리는 길은
  // 저장 줄 「편집 취소」 · 「모두 버리기」(2026-12-13 보드 D6-BULK ② 나, 칸을 먼저 확정한 길도)와, 편집기를 떠나는 것 — 다른 층 · FAB 으로
  // 옮기거나 「배치 편집」 을 꺼(잠겨 꺼진 것도) 그린 편집기(층 · FAB 마운트 key)가 바뀌면 그 편집기에서 적용하지 않은 칸 값이 버려진다(2026-12-14
  // 보드 MB-ALERT 나). 버린 차례(`cellRounds` — 편집기마다, 「모두 버리기」 는 모든 편집기)가 오른 뒤에 닿은 그 편집기 답(「버리기 ▾」 · 켜기
  // 누름이 확정한 칸의 확인 등)의 알림은 닿자마자 걷는다. 받아들여진 적용은 막힌 칸이 없었다는 뜻이라 쥔 열쇠를 놓는다(그 뒤 버림 · 떠남은
  // 앞 알림을 걷지 않는다). 열쇠는 지금 그린 편집기의 것만 쥔다 — 새 층의 「편집 취소」 는 앞 층 알림을 걷지 않는다(앞 층 알림은 떠날 때 걷혔다).
  const cellAlerts = useRef(new Set<string>())
  const cellRounds = useRef({ all: 0, by: new Map<string, number>() })
  const cellEditor = useRef<string | null>(null)
  const drawnEditor = call?.key ?? null
  const cellRoundOf = useCallback((editor: string | null) => {
    const rounds = cellRounds.current
    return `${rounds.all}|${editor ? (rounds.by.get(editor) ?? 0) : 0}`
  }, [])
  const page = useMemo(() => ({ title: PAGE_TITLE, href: SCREEN }), [])
  const ingestCellAlerts = useCallback(
    (notes: readonly AlertNote[], round: string, editor: string | null) => {
      alertsStore.getState().ingest(notes, page)
      const keys = notes.filter((note) => note.code === 'EQ-25').map((note) => eventKey(note))
      if (round !== cellRoundOf(editor)) alertsStore.getState().settle(keys)
      else if (editor !== null && editor === cellEditor.current) for (const key of keys) cellAlerts.current.add(key)
    },
    [cellRoundOf, page],
  )
  const settleCellAlerts = useCallback((scope: 'editor' | 'all', editor: string | null = cellEditor.current) => {
    const rounds = cellRounds.current
    if (scope === 'all') rounds.all += 1
    else if (editor) rounds.by.set(editor, (rounds.by.get(editor) ?? 0) + 1)
    const keys = [...cellAlerts.current]
    cellAlerts.current.clear()
    if (keys.length) alertsStore.getState().settle(keys)
  }, [])
  // 그린 편집기가 바뀌면(층 · FAB 옮김 · 「배치 편집」 끔) 떠난 편집기의 칸 값은 버려졌다 — 그 편집기 차례를 올리고 쥔 열쇠를 걷는다. 정의된
  // key 가 다른 key 로 바뀔 때만이다(다시 받는 동안 key 가 비는 회차는 건드리지 않는다).
  useEffect(() => {
    if (!drawnEditor || drawnEditor === cellEditor.current) return
    const left = cellEditor.current
    cellEditor.current = drawnEditor
    if (left) settleCellAlerts('editor', left)
  }, [drawnEditor, settleCellAlerts])

  const apply = useCallback(
    async (payload: unknown) => {
      const drawnKey = call?.key ?? null
      const round = cellRoundOf(drawnKey)
      const checking = pendingCheck.current
      if (checking) {
        heldAlerts.current = heldAlerts.current ?? []
        await checking.done
      }
      const held = heldAlerts.current
      heldAlerts.current = null
      try {
        const answer = await sendJson<ApplyAnswer>('POST', applyPath(query, checking ? { mount: checking.mount, seq: checking.seq } : null), payload)
        if (answer.rebuilt) notify('warning', 'EQ-05', answer.rebuilt, answer.rebuiltShort, answer.draftId ? rebuiltNoticeId(answer.draftId) : null)
        const refused = record(answer.sheetRefused)
        if (refused && drawnKey && typeof refused['epoch'] === 'string') {
          // 「호기 정보」 창 칸이 막혀 받지 않은 적용 — 편집기 아래 글 · 적용 거부 글(FL-04) 없이 막힌 칸을 빨갛게 짚고 EQ-25 만 알린다(지금 화면).
          const refusedEpoch = refused['epoch']
          setSheetBack((back) => heldSheet(back, drawnKey, refusedEpoch, { refused }))
        } else {
          if (held?.length) ingestCellAlerts(held, round, drawnKey)
          notify(answer.accepted ? 'success' : 'error', answer.accepted ? 'FL-01' : 'FL-04', answer.message)
        }
        // 얹은 편집본의 겹침 상태 알림(EQ-17)은 적용 답이 싣는다 — 지금 앱 적용 회차가 남기는 표지라 바로 뒤 저장 · 버리기가 화면
        // 묶음 다시 받기를 앞질러도 Alarm 줄이 선다. 뒤 묶음 답의 같은 표지는 껍데기가 지문으로 거른다.
        if (answer.accepted || answer.rebuilt) noteWrite()
        if (answer.accepted) cellAlerts.current.clear()
        if (answer.alerts?.length) ingestCellAlerts(answer.alerts, round, drawnKey)
        if (answer.accepted) await refresh()
      } catch (error) {
        if (held?.length) ingestCellAlerts(held, round, drawnKey)
        notify('error', 'FL-04', refusalText(error))
      }
    },
    [call?.key, cellRoundOf, ingestCellAlerts, notify, noteWrite, query, refresh],
  )

  // 「호기 정보」 창 칸 「확인만」 — 편집본은 그대로, 판정만 받는다. 꼴이 어긋나 · 옛 epoch 로 버린 요청(판정 null)과 닿지 못한 요청은
  // 조용히 둔다(편집기가 판정을 못 받으면 한 번 다시 보내고, 「적용」 이 같은 판정을 한 번 더 한다 — 지금 화면 콜백과 같다).
  const checkSheet = useCallback(
    async (payload: Record<string, unknown>) => {
      if (target.scope !== 'floor' || !call) return
      const drawnKey = call.key
      const round = cellRoundOf(drawnKey)
      try {
        const answer = await sendJson<SheetCheckAnswer>('POST', sheetCheckPath(query, target.floor), payload)
        // 「적용」 이 이 답을 기다리면 알림은 붙든다(적용 답을 보고 낸다 — 위 `apply`).
        if (answer.alerts?.length) {
          if (heldAlerts.current) heldAlerts.current.push(...answer.alerts)
          else ingestCellAlerts(answer.alerts, round, drawnKey)
        }
        const verdict = record(answer.verdict)
        if (verdict && typeof verdict['epoch'] === 'string') {
          const verdictEpoch = verdict['epoch']
          setSheetBack((held) => heldSheet(held, drawnKey, verdictEpoch, { verdict }))
        }
      } catch {
        // 닿지 못한 확인 — 편집기가 다시 보낸다.
      }
    },
    [call, cellRoundOf, ingestCellAlerts, query, target],
  )

  // 도면에서 층을 연다(FAB 블록 누름 · 「설비 찾기」) — 층 사용 초안이 있으면 열기 전에 앱 안 확인창으로 묻고, 확인을 받은 때만 초안을 버리고
  // 연다(`open(true)`). 초안이 없으면 곧바로 연다. 「설비 찾기」 는 섬이 고른 뒤 칸을 놓아(pickFind) 확인창이 돌아갈 연 자리가 없다 — 그
  // 물음은 열지 않고 걷으면 찾기 칸으로 돌린다(블록은 연 자리인 도면으로 저절로 돌아간다).
  const [floorAsk, setFloorAsk] = useState<{ floor: string; open: () => void } | null>(null)
  const backToFind = useRef(false)
  const openOrAsk = useCallback(
    (from: 'block' | 'find', floor: string, open: (discard: boolean) => void) => {
      if (!floorPending) {
        open(false)
        return
      }
      backToFind.current = from === 'find'
      setFloorAsk({ floor, open: () => open(true) })
    },
    [floorPending],
  )

  // 도면 도구 줄 「설비 찾기」 에서 고른 설비(섬 `find` — 지금 `_dispatch_find` → `_find_unit`). 그린 epoch 와 다른 값 · 후보 밖
  // 이름 · 빈 이름은 버린다. 비활성 층도 연다(배너가 말한다). 도면 밖 호기면 알림 한 마디, 「필요 단축」 이면 맞춘 호기를 그 층 칸의 누른
  // 호기로도 쥔다(지금 `_pick_unit` — 이번 누름). 층 보기에서 고른 것이 연 층의 설비면(도면에 보이지 않는 호기 — 보이면 섬이 그 자리에서
  // 맞춘다) 버릴 초안을 묻지 않고, 맞출 형제도 없으면 알림 한 마디뿐이다.
  const targets = view.data?.screen.search.targets
  const refusedTexts = floorEditor.data?.openRefused
  // 층 보기 도면(그린 것)에 얹을 「설비 찾기」 후보 — 다른 도면(FAB · 편집기)에는 얹지 않는다(FAB 은 서버 data 가 싣고, 층 편집에는 칸이 없다).
  const planView = call?.data['scope'] === 'floor' && call.data['mode'] === 'view'
  const knownFloors = meta?.floors
  const planFind = useMemo(() => (planView ? floorFind(targets, knownFloors ?? []) : null), [planView, targets, knownFloors])
  const findUnit = useCallback(
    (value: Record<string, unknown> | null) => {
      if (!value || value['epoch'] !== epoch) return
      const name = typeof value['name'] === 'string' ? value['name'] : ''
      const found = name ? targets?.[name] : undefined
      if (!found) return
      const here = target.scope === 'floor' && target.floor === found.floor
      const go = (discard: boolean) => {
        if (found.message) notify('info', 'SP-SEARCH', found.message)
        if (here && !found.focus) return
        openTarget({ scope: 'floor', floor: found.floor }, { discard, focus: found.focus ? { id: found.focus } : null })
        if (readsCommon && found.focus) setPicked({ floor: found.floor, unit: found.focus, now: true })
        // 찾은 호기는 도면에서 맞춘다 — 3D 를 켜 두었어도 끄고 도면으로 연다(3D 는 맞춤을 그리지 않는다).
        setView3d(false)
        setArrival3d(null)
      }
      if (here) go(false)
      else openOrAsk('find', found.floor, go)
    },
    [epoch, target, targets, openOrAsk, notify, openTarget, readsCommon, setPicked, setView3d],
  )

  const onEvent = useCallback(
    (event: IslandEvent) => {
      if (event.kind === 'state') {
        if (event.name === 'asOf' && typeof event.value === 'string' && DAY.test(event.value)) setAsOf(event.value)
        if (event.name === 'edits' && call) {
          const got = islandEdits(event.value)
          if (got && got.epoch === epoch) setEdits({ key: call.key, edits: got })
        }
        if (event.name === 'chosen' && call) {
          const got = islandChosen(event.value)
          if (got && got.epoch === epoch) chosenRef.current = { key: call.key, ...got }
        }
        return
      }
      const value = record(event.value)
      if (event.name === 'pick') {
        // 층 상세에서 누른 호기(필요 단축 칸이 선 동안만 온다 — pickToServer). 옛 epoch 값은 버린다(지금 `_dispatch_pick`). 연 층이 아니라 그린 층의
        // 것으로 쥔다 — 층을 옮기는 동안 떠나온 층의 도면에서 누른 호기가 새 층 물음에 섞이지 않는다.
        if (!value || value['epoch'] !== epoch || drawnFloor === null) return
        const id = typeof value['id'] === 'string' && value['id'].trim() ? value['id'].trim() : null
        setPicked({ floor: drawnFloor, unit: id, now: id !== null })
      } else if (event.name === 'navigate') {
        if (!value || value['epoch'] !== epoch || typeof value['target'] !== 'string') return
        const param = floorParam(value['target'])
        const entry = meta?.floors.find((floor) => floor.param === param)
        if (!entry || entry.inactive) return
        openOrAsk('block', param, (discard) => openTarget({ scope: 'floor', floor: param }, { discard }))
      } else if (event.name === 'find') {
        findUnit(value)
      } else if (event.name === 'focusHidden') {
        if (!value || value['epoch'] !== epoch || !meta?.focusHidden) return
        const why = value['covered'] === true ? meta.focusHidden.covered : meta.focusHidden.hidden
        notify('info', 'SP-FOCUS', `「${String(value['id'] ?? '')}」 ${meta.focusHidden.where} ${why}`)
      } else if (event.name === 'printNote') {
        // 층 보기 「레이아웃 인쇄」 — 그린 epoch 와 다른 값은 버린다(지금 `_dispatch_print_note`). 글 · 종류 · 코드는 서버가 짓는다.
        if (!value || value['epoch'] !== epoch || target.scope !== 'floor') return
        postPrintNote(target.floor, value).then(
          (answer) => {
            if (answer.text && answer.code) notify(answer.kind, answer.code, answer.text)
          },
          (error: unknown) => notify('error', 'FL-04', refusalText(error)),
        )
      } else if (event.name === 'apply') {
        void apply(event.value)
      } else if (event.name === 'sheetCheck') {
        // 그린 epoch 와 다른 요청(다시 서기 전에 보낸 옛 요청)은 버린다(지금 `_dispatch_sheet_check`).
        if (!value || value['epoch'] !== epoch || target.scope !== 'floor') return
        const checking = {
          done: checkSheet(value),
          mount: typeof value['mount'] === 'string' ? value['mount'] : '',
          seq: typeof value['seq'] === 'number' ? value['seq'] : 0,
        }
        pendingCheck.current = checking
        void checking.done.finally(() => {
          if (pendingCheck.current === checking) pendingCheck.current = null
        })
      }
    },
    [apply, call, checkSheet, drawnFloor, epoch, findUnit, meta, notify, openOrAsk, openTarget, setPicked, target],
  )

  // 필요 단축 일정 「도면에서 보기」 도착 — 색 기준 = 필요 단축, 목표 = target(받을 수 있는 값만), 그 층의 칩 = proc, 누른
  // 호기 비움, 층 · FAB 배치 편집 끔. 층이 비활성 층이거나 없으면 FAB 전체로 연다. 받은 뒤 주소 인자를 걷는다(지금
  // consume_layer_link).
  const takenLink = useRef<number | null>(null)
  const { link, onLinkTaken } = props
  useEffect(() => {
    if (!link || takenLink.current === link.nonce) return
    takenLink.current = link.nonce
    setBasis(SHORTENING_BASIS)
    if (link.target !== null) setSpaceLevel(link.target)
    setPicked(null)
    setFloorEdit(false)
    setFabEdit(false)
    // 도면의 칩 강조로 오는 길이다 — 3D 는 칩을 그리지 않아 끈다.
    setView3d(false)
    setArrival3d(null)
    setHanded(null)
    const entry = link.floor ? meta?.floors.find((floor) => floor.param === link.floor) : undefined
    const floor = link.floor && !entry?.inactive ? link.floor : null
    if (floor && link.process) setChips({ ...chips, [floor]: { value: link.process, level: null } })
    setTarget(floor ? { scope: 'floor', floor } : { scope: 'fab' })
    setFocus(null)
    onLinkTaken?.(floor)
  }, [link, onLinkTaken, meta, chips, setChips, setBasis, setSpaceLevel, setPicked, setView3d])

  const openBoard = useCallback(
    (process: string, chosen: number) => {
      // 「필요 단축 일정에서 이 공정 보기」 — 그 화면 목표를 같은 목표로 적고 강조 공정을 그 화면 값 칸(`highlight` —
      // {공정, 출처 space})에 적어 연다(공정 필터 · 공용 조회 조건은 바꾸지 않는다 — 지금 switch_to_queued_shortening).
      setShorteningAsk({ ...shorteningAsk, level: chosen })
      writeScreenValue(SHORTENING_SCREEN, 'highlight', { process, source: 'space' })
      props.onOpenScreen?.('/required_shortening', {})
    },
    [props, setShorteningAsk, shorteningAsk],
  )

  const [, setNote] = useScreenValue(SCREEN, 'unsaved.note', '')
  const saveLayout = useCallback(
    async (note: string, savedBy: string) => {
      setBusy(true)
      setSaveError(null)
      try {
        const answer = await sendJson<SaveAnswer>('POST', '/space/draft/save', { note, savedBy })
        if (answer.saved || answer.equipmentSaved || answer.rebuilt) noteWrite()
        if (answer.saved) {
          // 저장 성공 결과 글 — 지금 앱 flash 의 동작 결과 성공 코드(FL-01).
          notify('success', 'FL-01', answer.message)
          // 저장 뒤 회차의 꺼진 겹침 표지(EQ-17 — 저장 뒤 범위) — 저장 앞 줄이 「범위 바뀜」 으로 닫히고 그 알림창 칸이 걷힌다(지금
          // 앱). 바로 뒤 적용이 묶음 다시 받기를 앞질러도 앞 줄이 닫혀 있다.
          if (answer.alerts?.length) alertsStore.getState().ingest(answer.alerts, { title: PAGE_TITLE, href: SCREEN })
          // 저장에 성공하면 메모 칸을 비운다(지금 화면은 메모 칸 key 의 세대를 올린다). 저장자는 남는다.
          setNote('')
          // 가정 배치처럼 든 쌍의 시나리오에 새 일정 리비전을 썼으면 그 리비전으로 옮긴다(지금 앱 — 저장한 세션이 새
          // 리비전으로 옮는다). 옮기지 않으면 제 저장으로 쌍이 낡아 배치 편집이 잠긴다. 다시 받기 전에 옮겨 옛 쌍으로
          // 묻지 않게 한다.
          followPair(queries, answer.follow)
          // 설비 저장본을 읽는 다른 화면(가용설비 현황 · 공정 Capa 상세 · 제약 시뮬 · 필요 단축)도 다시 받게.
          void invalidateSharedData(queries)
        } else {
          // 남의 저장으로 다시 세운 누름은 저장하지 않는다 — 다시 연 화면의 알림을 알림창에도 남긴다(지금 EQ-05).
          if (answer.rebuilt) notify('warning', 'EQ-05', answer.rebuilt, answer.rebuiltShort)
          setSaveError(answer.message)
          if (answer.equipmentSaved) {
            // FAB 만 거부되고 설비 쪽은 저장했다 — 메모 칸 · 쌍 옮기기 · 다른 화면 다시 받기는 저장에 성공한 것과 같다.
            setNote('')
            followPair(queries, answer.follow)
            void invalidateSharedData(queries)
          }
        }
        await refresh()
      } catch (error) {
        setSaveError(refusalText(error))
      } finally {
        setBusy(false)
      }
    },
    [notify, noteWrite, queries, refresh, setNote],
  )

  const discard = useCallback(
    async (scope: 'all' | 'fab' | 'layout' | 'layout_latest') => {
      setSaveError(null)
      try {
        const answer = await sendJson<DiscardAnswer>('POST', '/space/draft/discard', { scope })
        noteWrite()
        // 「모두 버리기」 는 적용 전 칸 값도 함께 버린다 — 그 칸의 막음 알림(EQ-25)을 풀린 것으로 걷는다(D6-BULK ② 나).
        if (scope === 'all') settleCellAlerts('all')
        if (answer.message) notify('success', 'SP-DISCARD', answer.message)
        // 버린 회차의 겹침 표지(남은 편집본 — 다 버렸으면 꺼짐).
        if (answer.alerts?.length) alertsStore.getState().ingest(answer.alerts, { title: PAGE_TITLE, href: SCREEN })
        const load = answer.load
        if (load) {
          // 「배치 변경 버리고 최신 rM 불러오기」 — 버린 뒤 남은 설비 편집이 없을 때만 서버가 쌍을 준다. 옮기기는 세션 줄과 같은
          // 설비 시나리오 활성화 길이고, 편집본째 버리는 확인한 불러오기는 부르지 않는다(FAB 대기분은 남는다 — 지금 화면).
          setBusy(true)
          try {
            const done = await fetchEquipmentActivation(load.target.scenario, load.target.revision)
            appStore.getState().setEquipment({ scenario: done.scenario_id, revision: done.schedule_revision_id })
            await queries.invalidateQueries({ predicate: (held) => !STABLE_QUERY_KEYS.has(String(held.queryKey[0])) })
            notify('success', 'SP-SWITCH', load.done)
          } catch (error) {
            notify('error', 'SP-SWITCH', `설비 시나리오를 바꾸지 못했습니다: ${error instanceof Error ? error.message : String(error)}`)
          } finally {
            setBusy(false)
          }
        }
        await refresh()
      } catch (error) {
        notify('error', 'SP-DISCARD', refusalText(error))
      }
    },
    [notify, noteWrite, queries, refresh, settleCellAlerts],
  )

  const saveFloorStates = useCallback(
    async (confirmed: [string, number][] | null): Promise<FloorStateAnswer | null> => {
      const editor = floorEditor.data
      if (!editor) return null
      setBusy(true)
      setFloorNotice(null)
      try {
        const draft = floorDraft ?? Object.fromEntries(editor.rows.filter((row) => !row.use).map((row) => [row.floor, row.reason ?? '']))
        const answer = await sendJson<FloorStateAnswer>('PUT', '/space/floor-states', {
          floors: draft,
          expectedVersion: editor.version,
          confirmed,
        })
        if (answer.confirm) setFloorConfirm(answer.confirm)
        else setFloorConfirm(null)
        if (answer.saved) {
          // 지금 화면은 저장 알림을 queue_flash 성공 기본 코드(FL-01)로 낸다(두 앱 장면 w12-space nofleet-s4b — 같은 글 · 단계, 코드만 달랐다).
          notify('success', 'FL-01', answer.message ?? '')
          forgetFloorDraft()
          await refresh()
        } else if (answer.message && answer.kind) {
          showFloorNotice(answer.kind, answer.message)
          if (answer.restart) {
            setFloorDraft(null)
            await queries.invalidateQueries({ queryKey: ['space', 'floor-states'] })
          }
        }
        return answer
      } catch (error) {
        // 확인창을 걷는다 — 거절 글은 그 뒤 층 목록 알림 칸에 선다.
        setFloorConfirm(null)
        showFloorNotice('error', refusalText(error))
        return null
      } finally {
        setBusy(false)
      }
    },
    [floorDraft, floorEditor.data, forgetFloorDraft, notify, queries, refresh, setFloorDraft, showFloorNotice],
  )

  // 층 사용을 고칠 수 없게 되면(등급이 내려감 · 가정 설비 시나리오로 옮김) 편집을 끄고 남은 초안을 버린 뒤 버린 층 수를
  // 알림창 · Alarm 으로만 알린다(지금 화면 `editable` 거름 · FLOOR_DROPPED_LOCKED · `queue_floor_state_notice` — 그 자리에 고칠
  // 입력이 없는 상태 글이라 층 목록 곁에는 남기지 않는다, 설계 규칙 UI-NTF-03). 되돌려 같아진 초안은 말없이 걷는다.
  const floorToggle = screen?.floorList.toggle
  useEffect(() => {
    if (!floorToggle || (floorToggle.visible && floorToggle.lock === null)) return
    if (!floorEditing && floorDraft === null) return
    const editor = floorEditor.data
    // 버린 층 수는 저장본과 견준 수다 — 편집 표가 아직 오는 중이면 기다린다.
    if (floorDraft !== null && !editor && floorEditor.isFetching) return
    const count = floorDraft === null ? 0 : editor ? changedCount(floorDraft, savedDraft(editor), editor) : Object.keys(floorDraft).length
    // 서버가 알린 등급 · 설비 시나리오(바깥 상태)에 맞춰 초안을 걷는 동기화다 — 렌더에서 셀 값이 아니다.
    // oxlint-disable-next-line react/set-state-in-effect
    forgetFloorDraft()
    if (count > 0 && floorToggle.dropped) notify('warning', FLOOR_NOTICE_CODES.warning, floorToggle.dropped.replace('{count}', String(count)))
  }, [floorToggle, floorEditing, floorDraft, floorEditor.data, floorEditor.isFetching, forgetFloorDraft, notify])

  const floors = meta?.floors ?? []
  const metaFloors = meta?.floors
  // 3D 보기 잠김 — FAB 전체 · 배치 편집 중(값은 쥔 채 — 풀리면 돌아온다, 반입 일정 토글과 같은 규칙).
  const lock3d = target.scope !== 'floor' ? SPACE3D_TEXT.lockFab : editing ? SPACE3D_TEXT.lockEdit : null
  const floors3d: readonly FloorRef[] = useMemo(
    () => (metaFloors ?? []).map(({ label, param, inactive }) => ({ label, param, inactive })),
    [metaFloors],
  )
  const enter3d = arrival3d && target.scope === 'floor' && arrival3d.floor === target.floor ? arrival3d : null
  // 3D 통로 — 층 사용 초안이 있으면 옮기지 않고 경고 한 줄(FAB 블록 누름과 같은 판정 · 같은 글), 비활성 · 없는 층은 열지 않는다(장면이 이미
  // 잠근 통로다). 연 층의 3D 칸이 떠나온 층의 통로 앞에 서게 떠나온 층을 쥔다.
  const travel3d = useCallback(
    (param: string, from: string): boolean => {
      const entry = metaFloors?.find((floor) => floor.param === param)
      if (!entry || entry.inactive) return false
      if (floorPending) {
        const refused = refusedTexts?.[param]
        if (refused) showFloorNotice('warning', refused)
        else notify('warning', SPACE3D_CODES.held, SPACE3D_TEXT.travelHeld(entry.label))
        return false
      }
      openTarget({ scope: 'floor', floor: param })
      setArrival3d({ floor: param, from, unit: null })
      return true
    },
    [metaFloors, floorPending, refusedTexts, showFloorNotice, notify, openTarget],
  )
  // 3D 칸이 넘긴 기준일 — 섬 asOf 사건과 같은 판정 · 같은 칸(도면 페이더 · 다른 층도 이 날로 선다).
  const asOf3d = useCallback((day: string) => {
    if (DAY.test(day)) setAsOf(day)
  }, [])
  const notice3d = useCallback((kind: 'info' | 'warning' | 'error', code: string, text: string) => notify(kind, code, text), [notify])
  // 3D 켜기 — 도면에서 고른 호기를 3D 칸에 넘긴다(그린 편집기 · epoch 의 것만).
  const open3d = useCallback(() => {
    const held = chosenRef.current
    const unit = held && held.key === callKey && held.epoch === epoch ? held.id : null
    setView3d(true)
    setArrival3d(unit !== null && target.scope === 'floor' && drawnFloor === target.floor ? { floor: target.floor, from: null, unit } : null)
  }, [callKey, drawnFloor, epoch, setView3d, target])
  // 3D 끄기 — carry 면 보던 설비를 도면에 넘긴다(칸이 서지 못했으면 도면에서 데려가던 것 그대로). 색 기준 「필요 단축」 의 층 칸도 도면에서 그 호기를
  // 고른 것과 같게 따른다 — 누름이 아니라 보던 것이라 칩은 풀지 않는다(now 거짓). 이미 쥔 호기면 그대로 둔다 — 방금 누른 물음의 답이 오기 전이면 칩을 푸는 그 답을 놓치지 않는다.
  const enterUnit = enter3d?.unit ?? null
  const followed = floorLayerMeta?.panel && drawnFloor !== null && target.scope === 'floor' && drawnFloor === target.floor ? drawnFloor : null
  const close3d = useCallback(
    (carry: boolean) => {
      const id = !carry ? null : lookedRef.current ? lookedRef.current() : enterUnit
      setView3d(false)
      setArrival3d(null)
      handedCount.current += 1
      setHanded(callKey === null ? null : { key: callKey, id, token: `3d-${handedCount.current}` })
      chosenRef.current = callKey === null || epoch === null ? null : { key: callKey, epoch, id }
      if (id !== null && followed !== null && !(picked?.floor === followed && picked.unit === id)) setPicked({ floor: followed, unit: id, now: false })
    },
    [callKey, enterUnit, epoch, followed, picked, setPicked, setView3d],
  )
  const off3d = useCallback(
    (text: string) => {
      close3d(true)
      notify('warning', SPACE3D_CODES.off, text)
    },
    [close3d, notify],
  )
  const fail3d = useCallback(() => off3d(SPACE3D_TEXT.loadFailed), [off3d])
  // 도면의 그 자리를 보이는 길(FAB 「설비 찾기」 · 필요 단축 일정 「도면에서 보기」 · 층 아래 칸 목록 누름)은 3D 를 끄고 도면을 연다 —
  // 3D 는 그 호기 맞춤 · 칩 강조 · 누른 호기 표지를 그리지 않는다.
  const leave3d = useCallback(() => close3d(false), [close3d])
  // 3D 칸이 서는 동안 도면에만 그리는 토글(공식과 견주기 · 반입 일정)은 값을 쥔 채 잠근다.
  const lock2d = view3d && lock3d === null ? SPACE3D_TEXT.lockIn3d : null
  const jumpOptions = floors.filter((floor) => floor.selectable).map((floor) => floor.label)
  const currentLabel = target.scope === 'floor' ? floors.find((floor) => floor.param === target.floor)?.label ?? null : null
  const discardLabel = floorEditor.data?.openDiscardLabel ?? ''

  const box = (
    <>
      <div className="capa-space-row capa-space-place-row">
        <StButton
          label={screen?.fabButton.label ?? ''}
          icon="domain"
          kind={target.scope === 'fab' ? 'primary' : 'secondary'}
          help={screen?.fabButton.help}
          onClick={() => openTarget({ scope: 'fab' })}
          testId="capa-space-fab"
        />
        <div className="capa-space-grow">
          <Guarded pending={floorPending} label={meta?.floorJump ?? ''} discardLabel={discardLabel}>
            {(locked) => (
              <StSelect
                label={meta?.floorJump ?? ''}
                placeholder={meta?.floorJump}
                options={jumpOptions}
                value={floorPending ? null : currentLabel}
                disabled={locked || jumpOptions.length === 0}
                onChange={(label) => openTarget({ scope: 'floor', floor: floorParam(label) }, { discard: floorPending })}
                testId="capa-space-floor"
              />
            )}
          </Guarded>
        </div>
      </div>
      {meta?.session ? (
        <SessionLineView
          line={meta.session}
          onDone={(text) => notify('success', 'SP-SWITCH', text)}
          onFail={(text) => notify('error', 'SP-SWITCH', text)}
        />
      ) : null}
      {meta ? (
        <>
          <StToggle
            label={meta.toggles.compare.label}
            checked={compare}
            disabled={meta.toggles.compare.lock !== null || lock2d !== null}
            help={meta.toggles.compare.lock ?? lock2d ?? meta.toggles.compare.help}
            onChange={setCompare}
            testId="capa-space-compare"
          />
          <StToggle
            label={meta.toggles.arrival.label}
            checked={arrival}
            disabled={meta.toggles.arrival.lock !== null || lock2d !== null}
            help={meta.toggles.arrival.lock ?? lock2d ?? meta.toggles.arrival.help}
            onChange={setArrival}
            testId="capa-space-arrival"
          />
          <StToggle
            label={SPACE3D_TEXT.toggle}
            checked={view3d}
            disabled={lock3d !== null}
            help={lock3d ?? SPACE3D_TEXT.toggleHelp}
            onChange={(on) => (on ? open3d() : close3d(true))}
            testId="capa-space-3d"
          />
        </>
      ) : null}
    </>
  )

  const card = screen?.card
  const conditions = card?.noUnits ? (
    // 호기 없는 화면 — 값 한 마디 + 풍선만(지금 `no_fleet` 카드: 조건 위젯을 세우지 않는다).
    <div className="capa-space-stack">
      <StCaption text={card.noUnits.text} help={card.noUnits.help} testId="capa-space-no-units" />
    </div>
  ) : card ? (
    <div className="capa-space-stack">
      <StRadio
        label={card.label}
        options={[...card.options, ...(card.live?.options ?? [])]}
        value={basis ?? card.value}
        help={card.live ? `${card.help}\n\n${card.live.help}` : card.help}
        disabledOptions={card.locked}
        onChange={(value) => setBasis(value === card.options[0] ? null : value)}
        testId="capa-space-basis"
      />
      {card.capaEmpty ? <StCaption text={card.capaEmpty.text} help={card.capaEmpty.help} /> : null}
      {readsCommon && screenLayer ? (
        <LayerCard
          layer={screenLayer}
          onBasis={(value) => setShorteningAsk({ ...shorteningAsk, basis: value })}
          onDim={setDim}
        />
      ) : null}
      {isLiveBasis(basis) && card.live?.picked ? <LiveCard view={card.live.picked} onRemake={() => setSeed((seed + 1) % SEED_COUNT)} /> : null}
      <div className="capa-space-row capa-space-groups">
        {card.groups.map((group) => (
          <StCheckbox
            key={group.name}
            label={group.name}
            checked={!off.includes(group.name)}
            swatch={group.fill}
            onChange={(on) => setOff(on ? off.filter((name) => name !== group.name) : [...off, group.name])}
            testId={`capa-space-group-${group.name}`}
          />
        ))}
      </div>
    </div>
  ) : null

  // 「배치 편집」 켜기 — 저장 줄 왼쪽 끝, 줄이 서지 않는 동안은 도면 첫 줄 왼쪽 끝(섬 칸 `lead`). 자리를 옮겨 다시 서도 누른 초점은
  // 따라간다(`toggleFocus`).
  const editToggle =
    meta && meta.toggles.edit.visible !== false ? (
      <StToggle
        label={meta.toggles.edit.label}
        checked={editing}
        disabled={meta.toggles.edit.lock !== null}
        help={meta.toggles.edit.lock || meta.toggles.edit.help}
        onChange={(on) => {
          toggleFocus.current = document.activeElement instanceof HTMLElement && document.activeElement.dataset['testid'] === 'capa-space-edit'
          if (target.scope === 'fab') setFabEdit(on)
          else setFloorEdit(on)
          // 「설비 찾기」 맞춤은 찾은 때 한 번이다 — 편집을 다녀온 도면이 앞서 찾은 호기로 돌아가지 않게 켤 때 걷는다.
          if (on) setFocus(null)
          // 편집을 켜면 통로로 온 자리는 끝난다 — 편집을 끄고 3D 가 다시 서면 그 층에서 마지막에 선 자리로 선다.
          if (on) setArrival3d(null)
          // 편집을 다녀온 도면은 고른 것 없이 선다 — 넘겨받은 맞춤을 다시 하지 않고, 떠난 도면이 알린 고른 호기도 잊는다.
          setHanded((held) => held && { ...held, id: null })
          chosenRef.current = null
        }}
        testId="capa-space-edit"
      />
    ) : null
  // 3D 칸은 켜져 있고 잠기지 않았고 층 보기 data 가 섰을 때 섬 자리에 선다(층을 옮기는 동안 쥔 FAB data · 편집기 data 로는 세우지 않는다).
  const show3d = view3d && lock3d === null && Boolean(islandData) && call?.data['scope'] === 'floor' && call.data['mode'] === 'view'
  // 3D 개선 카드 — 켬 · 범위(null = 보는 날까지 기본 범위를 따라감)는 화면 값, 핀은 켠 3D 층만 묻는다. 저장을 못 읽으면 Alarm(IM-08 등).
  const manifest = useManifest()
  const improveShown = Boolean(manifest.data?.react_groups?.some((group) => group.pages.includes(IMPROVE_PAGE)))
  const [improveOn, setImproveOn] = useScreenValue(SCREEN, 'improve.on', false)
  const [improveRange, setImproveRange] = useScreenValue<DayRange | null>(SCREEN, 'improve.range', null)
  const [cardOpen, setCardOpen] = useState<{ no: number; title: string; floor: string; range: DayRange | null } | null>(null)
  const equipmentPair = useApp((state) => state.equipment)
  const pinsFloor = show3d && improveShown && improveOn ? drawnFloor : null
  // 묻는 날은 3D 가 그린 날(층 보기 data asOf — 필요 단축 「오늘 고정」 이면 오늘)이고, 기준일 칸이 서지 않는 층은 범위 칸도 없어 기본 범위로 묻는다.
  const drawnDay = typeof islandData?.['asOf'] === 'string' ? islandData['asOf'] : asOf
  const rangeShown3d = islandData ? floorDays(islandData) !== null : false
  const pinsAsk = useMemo(
    () => pinsQuery({ asof: drawnDay, range: rangeShown3d ? improveRange : null }),
    [drawnDay, rangeShown3d, improveRange],
  )
  const pinsAnswer = usePins(pinsFloor, pinsAsk, equipmentPair)
  const pinsData = pinsFloor === null ? undefined : pinsAnswer.data
  const pins = useMemo(() => pinsShown(pinsData), [pinsData])
  useStoreAlarm(pins.store, page)
  const pinsDay = pins.echo?.asof ?? drawnDay ?? view.data?.meta.today ?? localDay()
  const pinsBounds = dayBounds(pinsDay)
  const pinsRange = pins.echo ? { start: pins.echo.from, end: pins.echo.to } : (improveRange ?? followRange(pinsDay))
  // 가정 배치 잠김은 켜기 전에도 선다 — 핀은 켰을 때만 묻으므로 층 보기 data 의 가정 표지로 미리 잠근다(켠 뒤는 핀 답의 까닭).
  const assumed = islandAssumed(islandData)
  const improveLocked = pins.locked ?? (assumed ? LOCKED_TEXT : null)
  const improve3d = useMemo<Space3DImprove | undefined>(() => {
    if (!improveShown) return undefined
    const follow = SPACE3D_TEXT.improveFollow
    return {
      on: improveOn,
      locked: improveLocked,
      pins: pins.pins,
      categories: pins.categories,
      rangeField: (
        <DateRangeField
          label={SPACE3D_TEXT.improveRange}
          start={pinsRange.start}
          end={pinsRange.end}
          min={pinsBounds.min}
          max={pinsBounds.max}
          today={pinsDay}
          chips={[{ label: follow.label, group: follow.group, aria: follow.aria, range: followRange(pinsDay), name: 'follow' }]}
          bounded={false}
          clearable={false}
          disabled={!pins.echo}
          name="space3d_improve_range"
          testId="capa-space3d-pin-range"
          onApply={(range) => {
            if (range.start && range.end && pins.echo) setImproveRange(pinsRangeAfter(range, pins.echo.asof))
          }}
        />
      ),
      onToggle: setImproveOn,
      // 「개선 지도에서 열기」 는 3D 에서 본 범위 그대로 데려간다(따라감이면 보는 날이 다를 수 있어 답이 적은 범위를 싣는다).
      onDetail: (pin) =>
        pinsFloor && setCardOpen({ no: pin.no, title: pin.title, floor: pinsFloor, range: pins.echo ? { start: pins.echo.from, end: pins.echo.to } : improveRange }),
    }
  }, [improveShown, improveOn, improveLocked, pins, pinsDay, pinsBounds.min, pinsBounds.max, pinsRange.start, pinsRange.end, pinsFloor, improveRange, setImproveOn, setImproveRange])
  // 칸이 한 번 섰다 내려가면 데려갈 곳을 걷는다 — 막힌 색 기준의 답 등으로 칸이 다시 설 때 그 층에서 마지막에 선 자리로 선다(다시 데려가지 않는다).
  // 통로로 옮기는 중이면 새 층의 것이라 남긴다. 조각을 받는 동안에는 아직 서지 않은 것이라 걷지 않는다(`Stood3d`).
  const down3d = useCallback((floor: string) => setArrival3d((held) => (held?.floor === floor ? null : held)), [])
  const islandShown = Boolean(call && islandData && (assets.data || show3d))
  // 넘겨받은 호기는 도면이 그것을 고른 채인 동안만 쥔다 — 다른 것을 고른 뒤 도면이 내려가면(물음 실패 · 막힌 색 기준) 걷어, 같은 도면이 다시 설 때 옛
  // 호기로 되맞추지 않는다.
  const stoodPlan = islandShown && !show3d ? callKey : null
  useEffect(() => {
    if (stoodPlan === null) return
    return () => {
      const last = chosenRef.current?.id ?? null
      setHanded((held) => (held?.id && held.id !== last ? { ...held, id: null } : held))
    }
  }, [stoodPlan])
  // 저장 줄은 배치 편집 중이거나 저장할 배치 변경이 있을 때 선다. 도면이 서지 못한 회차(도면 · 편집기 파일 거절)는 켜기 자리가 없어 줄로
  // 세운다(읽는 중에는 세우지 않는다 — 도면이 서면 곧 첫 줄로 옮겨 본문이 출렁인다).
  const rowShown =
    editToggle !== null && (editing || Boolean(summary.data?.pending) || (!islandShown && (drawing.isError || assets.isError)))
  useEffect(() => {
    if (!toggleFocus.current) return
    let frame = 0
    let tries = 0
    const settle = () => {
      const input = screenRef.current?.querySelector<HTMLInputElement>('[data-testid="capa-space-edit"]')
      input?.focus({ preventScroll: true })
      if ((input && document.activeElement === input) || ++tries > 30) toggleFocus.current = false
      else frame = requestAnimationFrame(settle)
    }
    settle()
    return () => cancelAnimationFrame(frame)
  })
  const panel = rowShown ? (
    <UnsavedPanel
      summary={summary.data ?? null}
      toggle={editToggle}
      editing={editing}
      edits={liveEdits}
      saving={busy}
      onSave={(note, savedBy) => void saveLayout(note, savedBy)}
      onDiscard={(scope) => void discard(scope)}
      onApply={() => commandRef.current?.('apply')}
      onCancel={() => {
        commandRef.current?.('reset')
        settleCellAlerts('editor')
      }}
      onFocusDrawing={() => commandRef.current?.('focus')}
    />
  ) : null

  return (
    <div
      ref={screenRef}
      className="capa-space-screen"
      data-testid="capa-space-screen"
      data-scope={target.scope}
      onPointerDownCapture={recheckStamp}
      // 3D 칸 안에서 친 키(걷기 · 찾기 글 · 칸 안 단추)는 편집 누름이 아니다 — 설비 세션 표지를 묻지 않는다(누르고 있는 동안 1초마다 묻지
      // 않게). 편집기를 세우는 「배치 편집」 켜기 자리만 그대로 묻는다.
      onKeyDownCapture={(event) => {
        const node = event.target instanceof Element ? event.target : null
        if (!node?.closest('[data-testid="capa-space3d"]') || node.closest('.capa-space3d-lead')) recheckStamp()
      }}
    >
      {props.placeControls ? (
        props.placeControls({ box, conditions })
      ) : (
        <div className="capa-space-controls" role="toolbar">
          {box}
          {conditions}
        </div>
      )}
      {processRow ? <SharedProcessPicker row={processRow} screen={processRow.screen} /> : null}
      {screen?.pending ? (
        // 호기 없는 화면의 본문 머리 — 제목(아이콘 · 풍선) + 점선 「설비 운영 DB 연결 대기」(지금 render_pending_source).
        <div className="capa-space-pending" data-testid="capa-space-pending">
          <Heading icon={screen.pending.heading.icon} text={screen.pending.heading.text} help={screen.pending.heading.help} />
          <Slot
            title={screen.pending.slot.title}
            text={screen.pending.slot.text}
            minHeight={screen.pending.slot.min_height}
            printMinHeight={screen.pending.slot.print_min_height}
            dataKey="pending-source-slot"
          />
        </div>
      ) : null}
      {panel}
      {saveError ? <StNotice kind="error" text={saveError} testId="capa-space-save-error" /> : null}
      {meta?.rebuilt ? <StNotice kind="warning" text={meta.rebuilt} testId="capa-space-rebuilt" /> : null}
      {readsCommon && screenLayer ? (
        <div className="capa-space-layer-toolbar" data-testid="capa-space-layer-toolbar">
          {target.scope === 'fab' && screenLayer.stop ? <LayerStopMark stop={screenLayer.stop} /> : null}
          {floorLayerMeta?.stop ? <LayerStopMark stop={floorLayerMeta.stop} /> : null}
          {target.scope === 'fab' && editing && screenLayer.restNote ? <RestNote note={screenLayer.restNote} /> : null}
        </div>
      ) : null}
      {target.scope === 'floor' && meta?.inactive ? (
        <StCaption icon="block" text={`${meta.inactive.mark} · ${meta.inactive.reason}`} help={meta.inactive.help} testId="capa-space-inactive" />
      ) : null}
      {drawing.isError && !(drawing.error instanceof ApiError && drawing.error.code === BASIS_HIDDEN) ? (
        <div className="capa-space-island-error" role="alert">
          {refusalText(drawing.error)}
        </div>
      ) : null}
      {target.scope === 'floor' && editing && meta?.newUnitLock ? (
        <StCaption icon="lock_clock" text={meta.newUnitLock} testId="capa-space-new-unit-lock" />
      ) : null}
      {show3d && call && islandData ? (
        // 3D 칸 — 섬 자리에 같은 폭 · 비슷한 높이로 선다. 조각을 받는 동안은 같은 높이 빈 칸이다.
        <Space3DBoundary onFail={fail3d}>
          <Suspense fallback={<div className="capa-space3d" data-testid="capa-space3d-wait" />}>
            <Space3DView
              key={call.key}
              data={islandData}
              floors={floors3d}
              theme={theme}
              arrivalFrom={enter3d?.from ?? null}
              seek={enterUnit}
              lookedRef={lookedRef}
              onTravel={travel3d}
              onNotice={notice3d}
              onUnavailable={off3d}
              onAsOf={asOf3d}
              asked={drawing.isPlaceholderData ? asOf : null}
              lead={rowShown || editing ? null : editToggle}
              improve={improve3d}
            />
            {drawnFloor !== null ? <Stood3d floor={drawnFloor} onDown={down3d} /> : null}
          </Suspense>
        </Space3DBoundary>
      ) : assets.data && call && planData ? (
        <SpaceIsland
          key={call.key}
          islandKey={call.key}
          assets={assets.data}
          data={planData}
          onEvent={onEvent}
          lead={rowShown || editing ? null : editToggle}
          commandRef={commandRef}
          saveRow
          extra={planFind}
          {...(props.loadModule ? { loadModule: props.loadModule } : {})}
        />
      ) : null}
      {target.scope === 'fab' && screenLayer && !editing ? <FabLayerSummary layer={screenLayer} /> : null}
      {target.scope === 'floor' && floorLayerMeta?.panel ? (
        <FloorLayerPanel
          panel={floorLayerMeta.panel}
          onChip={(value) => setChips({ ...chips, [target.floor]: { value, level: value ? (screenLayer?.level.value ?? null) : null } })}
          onPick={(unit) => {
            setPicked({ floor: drawnFloor ?? target.floor, unit, now: true })
            if (show3d) leave3d()
          }}
          onOpenBoard={openBoard}
        />
      ) : null}
      {target.scope === 'fab' && screen ? (
        <>
          {screen.exited ? <StCaption icon={screen.exited.icon} text={screen.exited.text} help={screen.exited.help} testId="capa-space-exited" /> : null}
          <FloorList
            data={screen.floorList}
            editor={floorEditor.data}
            editing={floorEditing}
            onEditing={(value) => {
              if (!value) forgetFloorDraft()
              else setFloorEditing(true)
            }}
            draft={floorDraft}
            onDraft={(draft) => {
              setFloorDraft(draft)
              setFloorConfirm(null)
            }}
            onOpen={(floor) => openTarget({ scope: 'floor', floor })}
            onSave={saveFloorStates}
            notice={floorNotice}
            confirm={floorConfirm}
            onCancelConfirm={() => setFloorConfirm(null)}
            saving={busy}
          />
        </>
      ) : null}
      {cardOpen ? (
        // 3D 개선 카드 「자세히」 — 보기 전용 카드 창(닫으면 초점은 팝업이 연 자리로 돌아간다).
        <Suspense fallback={null}>
          <CardDialog
            no={cardOpen.no}
            title={cardOpen.title}
            categories={pins.categories}
            today={view.data?.meta.today ?? localDay()}
            page={page}
            mapLink={{ floor: cardOpen.floor, card: cardOpen.no, range: cardOpen.range, cats: [] }}
            onClose={() => setCardOpen(null)}
          />
        </Suspense>
      ) : null}
      {/* 층 사용 초안이 있는 동안 도면에서 다른 층을 열 때(UI-STA-02) — 취소 · Esc 면 열지 않고 초안을 둔다. */}
      <ConfirmDialog
        open={floorAsk !== null && (target.scope === 'fab' || planView)}
        title={`${floors.find((floor) => floor.param === floorAsk?.floor)?.label ?? ''} 열기`}
        confirmLabel={discardLabel}
        onConfirm={() => {
          backToFind.current = false
          setFloorAsk(null)
          floorAsk?.open()
        }}
        onClose={() => {
          // 섬은 보내면서 「… 여는 중…」 을 적어 둔다 — 열지 않으니 걷게 한다(확인한 뒤의 닫힘에서는 열리는 중이라 둔다).
          if (floorAsk) commandRef.current?.('stay')
          setFloorAsk(null)
        }}
        returnTo={() => (backToFind.current ? findField() : null)}
        name="space_floor_open"
      >
        <p>{floorEditor.data?.openLost}</p>
      </ConfirmDialog>
      {readsCommon && screenLayer ? (
        <LevelDialog
          open={levelOpen}
          field={screenLayer.level}
          onClose={() => setLevelOpen(false)}
          onPick={(value) => {
            setLevelOpen(false)
            setSpaceLevel(value)
          }}
        />
      ) : null}
    </div>
  )
}
