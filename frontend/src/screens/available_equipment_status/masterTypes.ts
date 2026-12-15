// Purpose: 설비 마스터 탭 자료 꼴 · 짧은 화면 글 · 알림창 한 줄.
// 자료는 서버 편집본 창구(/equipment/drafts — 결정 7)가 지금 표 부품
// data 그대로 낸다(grid_data · detail_data · new_unit_data · changes_data). 값이 든 글(결과 · 거절)은 서버가 짓는다(결정 4).
import { alertsStore } from '../../state/alerts.ts'
import { SCREEN } from './api.ts'
import { TITLE } from './text.ts'

export type MasterColumn = {
  name: string
  kind: string
  scope: string
  width: string
  help: string
  options?: string[]
  blank?: boolean
  optionsBy?: Record<string, Record<string, string[]>>
  sort?: string
}

export type MasterRow = {
  id: string
  values: string[]
  tag?: string
  changed?: Record<string, string>
  errors?: Record<string, string>
  warns?: Record<string, string>
  locks?: string[]
  alert?: string
  /** 이 설비 시나리오에 일정이 없는 호기 — none 은 저장해도 들지 않음, included 는 「이 시나리오에 넣기」 로 넣음(저장하면 듦). */
  schedule?: 'none' | 'included'
}

export type GridPayload = {
  base: string
  columns: MasterColumn[]
  colSets: [string, string, string, number[]][]
  lockSets: Record<string, number[]>
  lockReasons: Record<string, string>
  rows: MasterRow[]
  counts: { loaded: number; total: number; limit: number }
  newRowsLocked: boolean
  deleteLock: string | null
  scenario: { name: string; official: boolean }
  limits?: { pasteCells?: number; outboxCells?: number }
}

/** 불러오기 줄 재료 — 지금 `equipment_grid.loader_data` 그대로(편집본 창구 `equipment_loader.loader_payload`). */
export type LoaderPayload = {
  names: string[]
  /** 자리 → 행 id — `s:` + 설비명이 아닌 자리만(새 호기 · 이름 바꾼 호기). */
  ids: Record<string, string>
  processes: [string, number][]
  conditions: { columns: string[]; values: string[][]; codes: string[]; widths: number[] }
  loaded: string[]
  loadedCount: number
  alertIds: string[]
  /** 이 설비 시나리오에 일정이 없는 호기(아직 넣지 않은 것) — 「일정 없음 n대」. */
  unscheduledIds?: string[]
  total: number
  limit: number
  missing: string[]
  firstData: boolean
  newEnabled: boolean
  newRowsLocked: boolean
}

export type ChangesPayload = {
  /** `included` 는 「이 시나리오에 넣기」 로 넣을 호기가 있을 때만 온다. */
  counts: { cells: number; new: number; deleted: number; errors: number; included?: number }
  errors: (string | null)[][]
  moreErrors: number
  units: { id: string; name: string; tag?: string; lines: string[][] }[]
  moreLines: number
  others: string
}

export type Summary = {
  cells: number
  new: number
  deleted: number
  errors: number
  total: number
  undo: number
  overlay: number
  pending?: number
}

/** 머리 줄 배치 칸 재료 — 표 고르기 풍선(배치 칸 저장 자리) · 잠긴 회차의 「배치 잠김」 표지와 풍선(지금 head_help ·
 *  LAYOUT_LOCK_MARK · layout_lock_help). 판정은 서버가 그 탭 설비 편집본의 살아 있는 찍힌 역할로 낸다. */
export type LayoutInfo = {
  mode: 'official' | 'overlay' | 'locked'
  headHelp: string
  mark: { icon?: string; text: string } | null
  lock: string | null
}

export type DraftPayload = {
  editable?: boolean
  downtimeEditable?: boolean
  draft_id: string
  rev: number
  base: string
  session: Record<string, unknown>
  grid: GridPayload
  loader: LoaderPayload
  changes: ChangesPayload
  summary: Summary
  notice: string | null
  // 다시 세운 알림의 알림창 짧은 글(지금 EQ-05 text) — 알림이 있을 때만.
  noticeShort?: string | null
  // 다시 세운 알림 id 의 편집본 번호 — Space 도면 답 meta.draftId 와 같은 그 탭 설비 편집본 번호(알림이 있을 때만).
  noticeId?: string | null
  // 표 밖이 편집본을 바꿔 표의 되돌리기를 비웠다는 한 번 알림(지금 _forget_grid_undo).
  result?: { kind: FlashKind; text: string } | null
  loaded_result?: { added: number; already: number; cut: number }
  layout?: LayoutInfo
  // 머리 표지(지금 「일정 잠김」 — 서버 head_marks). 없으면 서지 않는다. 「배치 잠김」 은 layout.mark.
  marks?: HeadMarks
}

/** 머리 표지 하나 — 아이콘 · 한 마디 · 풍선(평문). */
export type HeadMark = { icon?: string; text: string; help: string }
/** 「최신 rN 불러오기(변경 버림)」 — 낡은 세션의 낡기 전 편집이 저장을 막을 때만(지금 render_load_latest_button). */
export type LoadLatest = { label: string; scenario_id: string; schedule_revision_id: string; help: string }
/** 머리 재료 — 「일정 잠김」 표지 · 머리 줄 아래 비활성 층 경고(맨 글) · 저장 구획 「최신 rN 불러오기」. */
export type HeadMarks = { stale: HeadMark | null; inactive?: string[]; loadLatest?: LoadLatest | null }

export type NewDraft = { seq: number; values: string[] }

export type OpsReply = {
  rev: number
  base: string
  rows: MasterRow[]
  gone: string[]
  order: string[]
  moved: Record<string, string>
  added: [string, string][]
  toast: string | null
  toastAt: 'new' | null
  toastKind: FlashKind
  draftSeq: number
  keptDraft: NewDraft | null
  dropped: number
  refused: number
  summary: Summary
  changes: ChangesPayload
  loader: LoaderPayload | null
  // 머리 줄 배치 칸 재료 — 판정이 바뀌었으면(layoutMoved — 찍힘이 걷혀 잠금이 풀림 등) 표의 칸 잠금도 바뀌어 편집본을 다시 받는다.
  layout?: LayoutInfo
  layoutMoved?: boolean
  marks?: HeadMarks
}

/** 상세 묶음 — [열쇠, 이름, 범위, 설명, 칸 자리들]. */
export type DetailGroup = [string, string, string, string, number[]]

export type DetailUnit = MasterRow & {
  meta: string
  downtime: string[][]
  deletable: boolean
  deleteLock: string | null
  group?: { name: string; count: number }
  official?: { text: string; count: number }
  /** 이 설비 시나리오에 일정이 없는 호기의 「이 시나리오에 넣기」 — 이미 넣었나 · 풍선 · 잠긴 까닭(낡은 세션). */
  include?: { done: boolean; tip: string; lock: string | null }
}

export type DetailPayload = {
  base: string
  columns: MasterColumn[]
  groups: DetailGroup[]
  lockSets: Record<string, number[]>
  lockReasons: Record<string, string>
  sharedCols: number[]
  unit: DetailUnit | null
  newRowsLocked: boolean
  readOnly: string | null
  rev: number
}

export type NewUnitPayload = {
  base: string
  columns: MasterColumn[]
  groups: DetailGroup[]
  draft: NewDraft
  checked: number
  errors: Record<string, string>
  warns: Record<string, string>
  locks: Record<string, string>
  tiers: { required: [number, boolean][]; flags: [number, boolean][]; calc: [number, boolean][]; map: [number, boolean][] }
  required: number[]
  blocked: boolean
  hint: string
  notes: (string | [string, string])[]
  blank: string[]
  locked: string | null
  serverSeq: number
  readOnly: string | null
}

export type CopyReply = { found: boolean; draft: NewDraft | null; toast?: string; result?: string; target: 'new' | 'detail' }

export type FlashKind = 'success' | 'info' | 'warning' | 'error'

const FLASH: Record<FlashKind, { code: string; level: 'info' | 'check' | 'error' }> = {
  success: { code: 'FL-01', level: 'info' },
  info: { code: 'FL-02', level: 'info' },
  warning: { code: 'FL-03', level: 'check' },
  error: { code: 'FL-04', level: 'error' },
}

let flashCount = 0

/** 동작 결과 한 줄 — 알림창 · Alarm 으로만(지금 queue_flash popup_only — 설계 규칙 UI-NTF-03). */
export function flash(text: string | null | undefined, kind: FlashKind = 'success'): void {
  if (!text) return
  flashCount += 1
  const { code, level } = FLASH[kind]
  alertsStore
    .getState()
    .ingest([{ id: `eqm-${Date.now()}-${flashCount}`, code, kind: 'event', level, short: text, full: text }], { title: TITLE, href: SCREEN })
}

export const TABLES = ['설비 마스터', '기존 보유대수', '비가동 일정'] as const
export type TableName = (typeof TABLES)[number]

export const SIDES = ['호기 상세', '새 호기', '저장 전 변경', '저장 이력'] as const
export type SideName = (typeof SIDES)[number]

export const SCOPE_LABELS: Record<string, string> = { scenario: '시나리오', layout: '배치' }
export const SCOPE_SHORT: Record<string, string> = { scenario: '시', layout: '배' }
export const DATE_PLACEHOLDER = 'YYYY-MM-DD'
export const DELETE_TIP = '리비전을 저장하면 모든 설비 시나리오에서 지워집니다 — 이 시나리오에서만 빼려면 정지·반출/이설일정을 적습니다'
export const COLSET_KEY = 'capa.equipmentGrid.colSet'

export const MT = {
  failed: '서버에 닿지 않았습니다 — 잠시 뒤 다시 합니다.',
  noUnit: '고른 호기가 없습니다',
  noUnitTip: '표에서 설비명을 누르면 그 호기의 모든 칸이 여기 한 장에 펼쳐집니다',
  keys: '⌨ 키보드 조작',
  keysHelp: '칸을 누르면 바로 고칩니다 · Enter 확정 · Esc 취소 · Tab ↑ ↓ 옆·위아래 칸 · 엑셀 여러 칸을 칸 위에서 Ctrl+V · 칸 위 Space = 줄 고르기 · 체크 Shift+클릭 = 범위 · 줄 끝 − 는 목록에서 빼기',
  unitDowntime: '그 호기의 비가동 일정',
  none: '없음',
  fixDowntime: '비가동 일정 표에서 고치기',
  restore: '되살리기',
  remove: '이 호기 지우기',
  copyNew: '이 호기로 새 호기 만들기',
  copyNewTip: '오른쪽 「새 호기」 칸을 이 호기의 호기 정보·위치(동·층)로 채웁니다 — 설비명·일정·실적·좌표는 비웁니다',
  officialBack: '공식 자리로 되돌리기',
  officialBackTip: '이 호기의 배치 일곱 칸을 공식 값으로 — 저장하면 이 설비 시나리오의 배치 차이에서 빠집니다',
  deletedTag: '지울 목록',
  newTag: '새 호기',
  noScheduleTag: '일정 없음',
  noScheduleTip: '이 설비 시나리오에 일정이 없는 호기 — 이 시나리오 계산 · 도면에 들지 않습니다',
  includedTag: '넣음',
  includedTip: '리비전을 저장하면 이 설비 시나리오에 듭니다',
  include: '이 시나리오에 넣기',
  includeTip: '고른 일정 없음 호기를 공식 설비 시나리오의 일정 · 비가동으로 채워 넣습니다 — 공식에도 없으면 빈 일정입니다',
  groupTag: '묶음',
  newHead: '새 호기 추가',
  newHeadTip: '한 장에 채우고 「호기 추가」를 누르면 표 맨 위에 들어가고, 리비전 저장 때 함께 저장됩니다',
  defaults: '기본값 · 보관유무 N · 기존설비여부 N · 레이아웃표시 Y',
  defaultsTip: '필수 Y/N 칸을 기본값으로 채워 두었습니다',
  rest: '나머지 칸 · 선택',
  restTip: '나머지 칸은 비워도 됩니다. 넣은 값끼리 맞지 않으면(일정 차례 등) 칸 아래에 바로 알려 줍니다',
  mapTip: '좌표·크기는 Space 배치 편집기에서 정합니다',
  mapOff: '레이아웃표시 N',
  mapOffTip: '도면에 그리지 않습니다',
  copyLabel: '비슷한 호기에서 값 가져오기',
  copyTip: '호기 정보·위치(동·층)만 가져옵니다 — 설비명·일정·실적·좌표는 가져오지 않습니다',
  copyPlaceholder: '설비명 (예: WBA-08)',
  copyGo: '가져오기',
  reset: '양식 비우기',
  add: '호기 추가',
  addChecking: '고친 칸을 확인하는 중입니다',
  addMissing: (names: string[]) => `아직 추가할 수 없습니다 — ${names.join(' · ')} 칸을 확인합니다`,
  addLeave: '칸을 벗어나면 확인합니다',
  tiers: [
    ['required', '에러 없이 추가하려면'],
    ['calc', '가용대수에 세려면'],
    ['map', '도면에 놓으려면'],
  ] as const,
  tierTags: { required: '필수', calc: '가용대수', map: '도면' } as Record<string, string>,
  closeNote: '알림 닫기',
  // 설비명 칸 붙여넣기 · 칸 수 상한 — 지금 grid.js NAME_PASTE_NOTE · onPaste 의 브라우저 한 줄(표 위에 뜸).
  namePaste: '설비명은 붙여 넣지 않습니다 — 이름은 오른쪽 호기 상세의 설비명 칸에서 바꿉니다',
  pasteTooMany: (limit: number) => '한 번에 ' + limit.toLocaleString() + '칸까지 붙입니다 — 더 많으면 「엑셀·CSV」 의 「엑셀·CSV로 한꺼번에」 를 씁니다',
  // 붙여넣기 op 를 보내고 답을 기다리는 동안의 한 줄(지금 grid.js onPaste — n = 붙인 글 줄 수).
  pasting: (lines: number) => '붙여넣는 중 — ' + lines.toLocaleString() + '줄',
} as const
