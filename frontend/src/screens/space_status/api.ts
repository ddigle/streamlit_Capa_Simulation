// Purpose: Space 현황 화면 창구 받기 — 화면 묶음(층 목록 · 설비 찾기 · 조건 카드) · 도면 data(층 · FAB 보기 · 편집기) · 저장 안 한 배치 상자 · 층 사용 편집표, 그리고 쓰기(적용 · 배치 저장 · 버리기 · 층 사용 저장).
// 키 꼴은 ['space', 무엇, 인자](frontend 5-2).
import { keepPreviousData, type Query, useQuery } from '@tanstack/react-query'
import { API_PREFIX, ApiError, capaHeaders, type Envelope, getJson } from '../../api/client.ts'
import type { AlertNote, ConditionRow, Conditions, TableCsv } from '../../api/types.ts'
import { sourceText, useDraftMarkText } from '../../state/draftSource.ts'
import type { EditorAssets, EditorCall } from '../../space/bridge.ts'
import type { FloorEntry, ToggleMeta } from '../../space/api.ts'
import { isLiveBasis } from '../../space/live.ts'

/** 색 기준이 이 사람에게 서지 않는다는 거절 부호(403) — 화면은 기준을 기본으로 되돌린다. */
export const BASIS_HIDDEN = 'basis_hidden'

export type SpaceTarget = { scope: 'fab' } | { scope: 'floor'; floor: string }

/** 색 기준 「필요 단축」 보기 값(지금 세션 칸 — 결정 7 로 브라우저가 든다). 현재 일정 기준 · 시작 · 끝 월 · 기한 임박 날수는
 *  필요 단축 일정 화면 값과 같은 칸이고(두 화면이 같은 계획 키), 목표 · 흐리게는 Space 칸이다. */
export type LayerQuery = {
  level: number | null
  basis: string | null
  start: number | null
  end: number | null
  due: number | null
  dim: boolean
}

/** 층 상세의 필요 단축 칸 값 — 공정 칩(칩을 고른 목표) · 누른 호기(이번에 눌렀나). */
export type FloorLayerQuery = { chip: string | null; chipLevel: number | null; picked: string | null; pickedNow: boolean }

/** 도면 · 화면 묶음이 함께 쓰는 보기 조건. */
export type SpaceConditions = {
  /** 문서 테마 — 편집기 팔레트 · 범례 · 상자 색은 서버가 굽는다(그림 창구와 같은 `theme` 질의). */
  theme?: 'light' | 'dark' | undefined
  asOf: string | null
  basis: string | null
  off: readonly string[]
  compare: boolean
  arrival: boolean
  /** 공용 공정 값(B7 — 이 화면 선택지에 있는 것만 서버가 건다)과 그 값을 보낸 화면 이름(「… 에서」). */
  processes?: readonly string[] | undefined
  origin?: string | undefined
  /** 고른 시나리오 리비전 · 조회기간 — 조회 조건 줄과 필요 단축 계획이 쓴다. */
  revision?: string | null | undefined
  period?: readonly [number, number] | null | undefined
  layer?: LayerQuery | null | undefined
  /** 가상 값의 시드(0 ~ 9999) — 새 색 기준을 고른 보기만 싣는다(0 은 싣지 않는다). */
  seed?: number | undefined
  /** 배치 편집 중인가 — 필요 단축 보기가 쉰다(화면 묶음의 카드 칸 · 목표 줄 잠김). */
  editing?: boolean | undefined
}

export type DrawingQuery = SpaceConditions & {
  target: SpaceTarget
  mode: 'view' | 'edit'
  openConfirm: boolean
  floorLayer?: FloorLayerQuery | null | undefined
}

/** 필요 단축 칸의 읽기 표 — 칸 꼴 · 서버 CSV 자리(설비 화면 내려받기 등급만)를 싣는다(층 목록 표와 같은 읽기 표 막대). */
export type TableData = ReadTable

export type PickedView = {
  name: string
  none?: string
  facts?: string[]
  main?: string
  tag?: { text: string; tone: 'red' | 'orange' | 'gray' }
  qual?: { from: string | null; to: string }
  lines?: string[]
  open?: { label: string; help: string; process: string; level: number }
}

export type FloorPanel = {
  key: string
  head: { icon: string; text: string; help: string | null }
  chips: { label: string; help: string; options: { value: string; text: string }[]; value: string | null }
  picked: PickedView | null
  empty: string | null
  rows: { title: string; table: TableData; pick: string[] } | null
  loose: { title: string; help: string; table: TableData } | null
}

export type LayerStop = { kind: 'info'; text: string } | { kind: 'error'; text: string; next: string | null; goto: { title: string; href: string } | null }

export type FloorLayerMeta = { panel: FloorPanel | null; released: boolean; picked: string | null; stop: LayerStop | null }

export type DrawingMeta = {
  /** 설비 세션 표지 — 남이 저장 · 발행하면 바뀐다(누름 · 키 입력 때 `/space/stamp` 와 견준다). */
  stamp?: string
  today: string
  asOf: string
  asOfRange: [string, string]
  basis: string
  floors: FloorEntry[]
  floorJump: string
  toggles: { edit: ToggleMeta; compare: ToggleMeta; arrival: ToggleMeta }
  pending: boolean
  draftId: string | null
  generation: number
  rebuilt: string | null
  rebuiltShort?: string | null
  editLocked?: string | null
  /** 층 배치 편집기 — 낡은 세션이라 새 호기 폼이 꺼진 까닭(편집기 위 한 줄 — 지금 화면 lock_clock 캡션). */
  newUnitLock?: string | null
  inactive?: { mark: string; reason: string; help: string } | null
  focusHidden?: { where: string; covered: string; hidden: string }
  layer?: FloorLayerMeta | null
  /** 새 색 기준 — 다음 시각 칸까지 남은 시간(때에 매이지 않는 기준은 refreshMs 가 null). */
  live?: { refreshMs: number | null } | null
  session?: SessionLine
}

/** 옮길 설비 시나리오 쌍 하나(「최신 rM 불러오기」 · 「공식으로 바꾸기」). */
export type SessionMove = { label: string; help: string; target: { scenario: string; revision: string | null } | null; done: string }

/** 「Space 도면」 상자 자리 줄 밑 세션 줄 — 잠김 · 빨리 감기 표지와 옮기기 단추(지금 `_render_edit_lock_line`). */
export type SessionLine = {
  mark: { icon: string; text: string; help: string } | null
  action: SessionMove | null
  official: SessionMove | null
  discard: { label: string; help: string }
}

export type LevelFieldData = {
  label: string
  value: number
  text: string
  options: { value: number; text: string }[]
  preset: number | null
  entryLabel: string
  entry: number
  resting: boolean
  restHelp: string
}

export type ScreenLayer = {
  card: {
    switch: { label: string; options: string[]; value: string; help: string }
    dim: { label: string; value: boolean }
    line: { icon: string; text: string; help: string } | null
  }
  level: LevelFieldData
  summary: { icon: string; text: string; help: string } | null
  virtuals: { label: string; table: TableData } | null
  stop: LayerStop | null
  resting: boolean
  restNote: { icon: string; text: string; help: string } | null
}

/** 도면 답 — 층 편집기 창구는 그 사이 잠긴 쌍이면 편집기 없이(`editor` null) 잠김 까닭(`meta.editLocked`)을 싣는다. */
export type Drawing = { editor: EditorCall | null; meta: DrawingMeta }

/** 표 칸 — `figure` 는 칸 설정 없는 수 칸(오른쪽 맞춤 · 지금 glide 기본 수 글). */
export type TableColumn = { name: string; kind: 'text' | 'number' | 'percent' | 'checkbox' | 'figure'; help: string | null }
/** 읽기 표(지금 st.dataframe — 표 도구 막대) — 서버가 원본 프레임을 건넨 표는 표 도구 막대 CSV 자리(`csv` — getJson 이 응답 주소 · 자리로
 *  바꾼다)를 싣는다. 층을 여는 표는 줄마다 층(`floors`)을 싣는다. */
export type ReadTable = { columns: TableColumn[]; rows: unknown[][]; floors?: string[]; csv?: boolean | TableCsv | null; csv_sum?: string }
/** 층 목록 표 — 서버가 원본 프레임을 건넨 표는 표 도구 막대 CSV 자리(`csv` — getJson 이 응답 주소 · 자리로 바꾼다)를 싣는다. */
export type FloorTable = ReadTable & { floors: string[] }

export type SearchTarget = { floor: string; place: string; focus: string | null; message: string | null }

/** 「Space 조건」 카드의 새 색 기준 몫 — 세우지 않는 사람 · 호기 없는 화면은 null. */
export type CardLive = {
  /** 라디오에 이어 붙일 선택지와 색 기준 풍선 덧글. */
  options: string[]
  help: string
  /** 새 기준을 고른 묶음만 — 원천 표지(배치 편집 중에는 null) · 「다시 만들기」(잠기면 `lock` 이 까닭). */
  picked: {
    mark: { icon: string; text: string; help: string } | null
    remake: { label: string; help: string; lock: string | null }
  } | null
}

export type ColorGroup = { name: string; on: boolean; fill: string | null }

export type ScreenData = {
  floorList: {
    label: string
    help: string
    toggle: { label: string; visible: boolean; lock: string | null; help: string; dropped?: string }
    active: FloorTable
    inactive: FloorTable | null
    inactiveLabel: string | null
  }
  search: { label: string; targets: Record<string, SearchTarget> }
  card: {
    label: string
    help: string
    options: string[]
    locked: Record<string, string>
    value: string
    groups: ColorGroup[]
    capaEmpty: { text: string; help: string } | null
    /** 호기 없는 화면 — 라디오 · 그룹 대신 값 한 마디 + 풍선(지금 `no_fleet` 카드 — 서버 `space_no_fleet.card`). */
    noUnits?: { text: string; help: string } | null
    live?: CardLive | null
  }
  fabButton: { label: string; help: string }
  exited: { icon: string; text: string; help: string } | null
  layer?: ScreenLayer | null
  conditions?: Conditions
  alerts?: AlertNote[]
  /** 설비 저장본에 호기가 없다(지금 「샘플 데이터」 끈 모습 — 서버 `space_no_fleet`). */
  noFleet?: boolean
  /** 호기 없는 화면의 본문 머리 — 제목(풍선) + 점선 「설비 운영 DB 연결 대기」(지금 render_pending_source). */
  pending?: PendingSource | null
}

export type PendingSource = {
  heading: { icon: string; text: string; help: string }
  slot: { title: string; text: string; min_height: string; print_min_height: string }
}

/** 조회 조건 패널의 공용 공정 줄(서버 `space_editor.process_condition` — 지금 render_process_filter 글). */
export type ProcessRow = ConditionRow & {
  screen: string
  accent: boolean
  disabled: boolean
  help: string | null
  options: string[]
  texts: string[]
  selected: string[]
  missing: string[]
  picker: { title: string; icon: string; search: string; search_label: string; all: string; apply: string; none: string; count: string }
}

export type ScreenView = {
  blocks: Record<string, unknown>
  screen: ScreenData
  process?: ProcessRow | null
  meta: { today: string; asOf: string; basis: string }
}

export type TableRows = ReadTable

export type DraftSummary = {
  pending: boolean
  idle: { mark: string; detailsHelp: string; saveHelp: string; discardHelp: string }
  /** 저장 줄 「버리기 ▾」 의 「편집 취소」 풍선(편집기에서 적용하지 않은 변경을 버림 — 되돌릴 수 없음). */
  cancelHelp?: string
  notePlaceholder: string
  noteLabel: string
  savedByLabel: string
  savedByPlaceholder: string
  draftId: string | null
  generation: number
  rebuilt: string | null
  parts?: string[]
  title?: string
  fabOnly?: boolean
  detailsHelp?: string
  saveHelp?: string
  saveDisabled?: boolean
  layoutLocked?: boolean
  discardAllHelp?: string
  discardFab?: boolean
  discardFabHelp?: string
  changes?: TableRows | null
  changesLabel?: string | null
  names?: TableRows | null
  namesLabel?: string | null
  /** 이름 바꿈 표 아래 한 마디 + 풍선(지금 `render_name_changes`). */
  namesNote?: { icon: string; text: string; help: string } | null
  /** 층 배치 편집이 잠긴 회차에 남은 배치 변경 — 「배치 저장 잠김」 표지(까닭은 풍선) · 「배치 변경만 버리기」 풍선. */
  lockedMark?: { icon: string; text: string; help: string }
  discardLayoutHelp?: string
  /** 남이 그 시나리오에 다른 배치를 저장한 잠금이고 버릴 것이 배치 변경뿐일 때의 한 단계 「배치 변경 버리고 최신 rM 불러오기」. */
  loadLatest?: { label: string; help: string; target: { scenario: string; revision: string | null } }
  rebuiltShort?: string | null
}

/** 「버리기」 답 — `layout_latest` 는 남은 설비 편집이 없을 때만 옮길 쌍(`load`)을 싣는다. */
export type DiscardAnswer = {
  message: string | null
  load?: { target: { scenario: string; revision: string | null }; done: string } | null
  /** 남은 편집본의 겹침 상태 알림(EQ-17 — 다 버렸으면 꺼진 표지). */
  alerts?: AlertNote[]
}

export type FloorStateRow = {
  floor: string
  동: string
  층: string
  use: boolean
  reason: string | null
  units: number
  placed: number
  unplaced: number
}

export type FloorStateEditor = {
  version: number
  rows: FloorStateRow[]
  reasonMax: number
  buildings: string[]
  bulk: { value: string; label: string }[]
  help: Record<'save' | 'use' | 'reason' | 'units' | 'placed' | 'unplaced' | 'confirm', string>
  openConfirm: string
  openDiscardLabel: string
  /** 확인 없이 온 열기를 초안을 두고 거절할 때 층 목록 알림 칸의 경고 한 줄 — 층 낱말마다(서버 판정 글 — 지금 `floor_open_allowed`). */
  openRefused: Record<string, string>
}

export type FloorStateAnswer = {
  saved: boolean
  message?: string
  kind?: 'warning' | 'error' | 'info'
  restart?: boolean
  version?: number
  confirm?: { floors: [string, number][]; line: string; overlays: string[]; help: string }
}

export type ApplyAnswer = {
  accepted: boolean
  message: string
  draft: Record<string, unknown> | null
  draftId?: string
  generation?: number
  rebuilt?: string | null
  rebuiltShort?: string | null
  /** 받은 적용이 얹은 편집본의 겹침 상태 알림(EQ-17 — 켜짐 · 꺼짐 표지 하나, 화면 묶음 `screen.alerts` 와 같은 지문). 「호기 정보」 창 칸이
   * 막혀 거부한 적용이면 새로 막힌 칸의 `EQ-25` 사건 알림이다. */
  alerts?: AlertNote[]
  /** 「호기 정보」 창 칸이 막혀 거부한 적용의 판정(편집기 data `sheetRefused` 꼴 — {epoch, nonce, blocked, follow}). 이때 적용 거부 글(FL-04)은 없다. */
  sheetRefused?: Record<string, unknown> | null
}

/** 「호기 정보」 창 칸 「확인만」 답 — 판정(편집기 data `sheetVerdict` 꼴, 버린 요청이면 null)과 새로 막힌 칸의 `EQ-25`. */
export type SheetCheckAnswer = { verdict: Record<string, unknown> | null; alerts?: AlertNote[] }

/** 「배치 저장」 답 — `follow` 는 이 탭이 든 쌍의 시나리오에 새 일정 리비전을 썼을 때 옮길 쌍(가용설비 저장과 같다). */
export type SaveAnswer = {
  saved: boolean
  message: string
  follow?: { scenario_id: string; schedule_revision_id: string } | null
  // 이 누름이 남의 저장을 처음 알아채 편집본을 다시 세웠으면(저장하지 않음) 그 알림(EQ-05).
  rebuilt?: string | null
  rebuiltShort?: string | null
  // FAB 만 거부되고 설비 쪽은 저장했다(saved 는 거짓) — 쌍 옮기기 · 다른 화면 다시 받기는 저장과 같게.
  equipmentSaved?: boolean
  // 저장 회차의 꺼진 겹침 상태 알림(EQ-17 — 저장 앞 범위, 저장했을 때만).
  alerts?: AlertNote[]
}

function conditionParams(conditions: SpaceConditions): URLSearchParams {
  const params = new URLSearchParams()
  if (conditions.theme === 'dark') params.set('theme', 'dark')
  if (conditions.asOf) params.set('asOf', conditions.asOf)
  if (conditions.basis) params.set('basis', conditions.basis)
  for (const group of conditions.off) params.append('off', group)
  for (const value of conditions.processes ?? []) params.append('process', value)
  if (conditions.processes?.length && conditions.origin) params.set('origin', conditions.origin)
  const layer = conditions.layer
  if (layer) {
    // 시나리오 · 조회기간은 필요 단축 보기만 읽는다 — 끈 화면 요청은 싣지 않아 조회기간을 바꿔도 다시 묻지 않는다.
    if (conditions.revision) params.set('source', sourceText(conditions.revision))
    if (conditions.period) {
      params.set('from', String(conditions.period[0]))
      params.set('to', String(conditions.period[1]))
    }
    // 필요 단축 일정 질의와 같은 꼴(목표는 정수 %) — 현재 일정 기준은 색 기준 `basis` 와 갈라 `sbasis` 다.
    if (layer.level !== null) params.set('level', String(Math.round(layer.level * 100)))
    if (layer.basis) params.set('sbasis', layer.basis)
    if (layer.start !== null) params.set('start', String(layer.start))
    if (layer.end !== null) params.set('end', String(layer.end))
    if (layer.due !== null) params.set('due', String(layer.due))
    if (!layer.dim) params.set('dim', '0')
  }
  if (conditions.seed && !conditions.editing && isLiveBasis(conditions.basis)) params.set('seed', String(conditions.seed))
  if (conditions.editing) params.set('editing', '1')
  return params
}

function withQuery(path: string, params: URLSearchParams): string {
  const text = params.toString()
  return text ? `${path}?${text}` : path
}

export type Focus = { id: string; token: string } | null

export function drawingPath(query: DrawingQuery, focus: Focus = null): string {
  const params = conditionParams(query)
  if (query.compare) params.set('compare', '1')
  if (query.arrival) params.set('arrival', '1')
  if (query.openConfirm && query.target.scope === 'fab') params.set('openConfirm', '1')
  if (focus && query.target.scope === 'floor' && query.mode === 'view') {
    params.set('focus', focus.id)
    params.set('focusToken', focus.token)
  }
  const floorLayer = query.floorLayer
  if (floorLayer && query.layer && query.target.scope === 'floor' && query.mode === 'view') {
    if (floorLayer.chip) params.set('chip', floorLayer.chip)
    if (floorLayer.chip && floorLayer.chipLevel !== null) params.set('chipLevel', String(Math.round(floorLayer.chipLevel * 100)))
    if (floorLayer.picked) params.set('picked', floorLayer.picked)
    if (floorLayer.pickedNow) params.set('pickedNow', '1')
  }
  const tail = query.mode === 'edit' ? 'editor' : 'view'
  const base =
    query.target.scope === 'fab'
      ? `/space/fab/${tail}`
      : `/space/floors/${encodeURIComponent(query.target.floor)}/${tail}`
  return withQuery(base, params)
}

export function screenPath(conditions: SpaceConditions): string {
  const params = conditionParams(conditions)
  if (conditions.compare) params.set('compare', '1')
  return withQuery('/views/space-status', params)
}

export function useEditorAssets() {
  return useQuery({
    queryKey: ['space', 'assets'],
    queryFn: () => getJson<EditorAssets>('/space/editor/assets'),
    staleTime: Infinity,
  })
}

/** 끊긴 물음을 다시 묻기까지 — 다음 시각 칸의 답이 오기 전에도 새로 묻는다. */
const LIVE_RETRY_MS = 60_000

/** 이 도면을 다시 물을 때까지 남은 시간(ms) — 다시 묻지 않으면 null. 새 색 기준의 답만 값이 있다. 주기는 서버가 준 값(답을 받은 때부터의
 *  시간)이라 남은 만큼으로 고쳐 센다. 막히거나 세션이 끝나면(401 — 끝난 탭이 문지기를 두드리지 않게, state/notice.ts noticeStep 과 같은 규칙) 멈추고,
 *  그 밖의 오류는 얼마 뒤 다시 묻는다(통신이 한 번 끊겼다고 멎지 않게). */
export function liveDelay(query: Pick<Query<Drawing>, 'state'>): number | null {
  const { status, error, data, dataUpdatedAt, errorUpdatedAt } = query.state
  const ms = data?.meta.live?.refreshMs ?? null
  if (ms === null || (error instanceof ApiError && (error.status === 401 || error.code === BASIS_HIDDEN))) return null
  return Math.max(1_000, (status === 'error' ? errorUpdatedAt + LIVE_RETRY_MS : dataUpdatedAt + ms) - Date.now())
}

export function useDrawing(query: DrawingQuery, focus: Focus = null) {
  // 필요 단축 보기의 계산 대상(draft:<번호> · revision:<id>)은 주소에 든다 — 탭 편집본 표지가 바뀌면 다시 지어 키가 따라간다.
  useDraftMarkText()
  const path = drawingPath(query, focus)
  return useQuery({
    queryKey: ['space', 'drawing', path],
    queryFn: () => getJson<Drawing>(path),
    // 기준일 · 색 기준만 바뀐 다시 묻기 동안 앞 data 를 쥔다 — 섬을 내리지 않고 같은 epoch 로 바뀐 것만 다시 칠한다.
    placeholderData: keepPreviousData,
    staleTime: 30_000,
    // 시각 칸이 바뀌는 색 기준만 — 다음 칸에 한 번 묻고, 창에 돌아오면 문턱(30초) 안이어도 묻는다.
    refetchInterval: (asked) => liveDelay(asked) ?? false,
    refetchOnWindowFocus: (asked) => (liveDelay(asked) === null ? false : 'always'),
  })
}

export function useScreenView(conditions: SpaceConditions, enabled: boolean) {
  useDraftMarkText()
  const path = screenPath(conditions)
  return useQuery({
    queryKey: ['space', 'screen', path],
    queryFn: () => getJson<ScreenView>(path),
    placeholderData: keepPreviousData,
    staleTime: 30_000,
    enabled,
  })
}

export function useDraftSummary(enabled: boolean) {
  return useQuery({
    queryKey: ['space', 'draft'],
    queryFn: () => getJson<DraftSummary>('/space/draft'),
    staleTime: 10_000,
    enabled,
  })
}

export function useFloorStateEditor(enabled: boolean) {
  return useQuery({
    queryKey: ['space', 'floor-states'],
    queryFn: () => getJson<FloorStateEditor>('/space/floor-states'),
    staleTime: 0,
    enabled,
  })
}

/** 쓰기 하나 — 봉투를 풀고, 거절(4xx)이면 글을 담은 ApiError 다. */
export async function sendJson<T>(method: 'POST' | 'PUT', path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_PREFIX}${path}`, {
    method,
    credentials: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders() },
    body: JSON.stringify(body),
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  const parsed = (await response.json()) as Envelope<T> & { error?: string; message?: string }
  if (!response.ok) throw new ApiError(response.status, 'http', parsed.error ?? null, parsed.message ?? null)
  return parsed.data
}

/** 적용 길 — `held` 는 그 답을 기다리며 알림을 붙든 「호기 정보」 창 칸 확인(마운트 · seq)이다. 막힌 칸으로 거부하면 서버가 그 확인이
 *  처음 알린 칸을 「「적용」 누름」 으로 알린다(지금 화면은 판정 전에 누른 「적용」 이 확인과 한 회차에 합쳐 적용 거부가 알림). */
export function applyPath(query: DrawingQuery, held: { mount: string; seq: number } | null = null): string {
  const base =
    query.target.scope === 'fab' ? '/space/fab/apply' : `/space/floors/${encodeURIComponent(query.target.floor)}/apply`
  const params = conditionParams(query)
  if (held && query.target.scope === 'floor') {
    params.set('heldSeq', String(held.seq))
    params.set('heldMount', held.mount)
  }
  return withQuery(base, params)
}

/** 층 편집기 「호기 정보」 창 칸 「확인만」 — 편집기 data 를 지은 것과 같은 조건(epoch 가 같아야 판정한다). */
export function sheetCheckPath(query: DrawingQuery, floor: string): string {
  return withQuery(`/space/floors/${encodeURIComponent(floor)}/sheet-check`, conditionParams(query))
}

/** 거절 글 — ApiError 면 서버 글, 아니면 그 오류 글. */
export function refusalText(error: unknown): string {
  if (error instanceof ApiError) return error.detail ?? error.message
  return error instanceof Error ? error.message : String(error)
}

/** 설비 세션 표지만 묻는다(도면 묶음보다 가볍다). */
export function fetchSessionStamp(): Promise<{ stamp: string }> {
  return getJson<{ stamp: string }>('/space/stamp')
}
