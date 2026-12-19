// Purpose: 개선 카드 창구 답 꼴 — 서버 api/improve_view.py · api/improve_views.py 의 JSON 그대로다.
import type { AlertNote, Meta } from '../api/types.ts'

export type ImproveState = 'doing' | 'done'
export type ImproveSide = 'before' | 'after'
export type OffPlanReason = 'canvas' | 'floor_off' | 'no_floor'
export type ImproveStoreState = 'ready' | 'read' | 'off' | 'unset'

export type ImproveStore = {
  state: ImproveStoreState
  error: { code: 'unreadable' | 'store_down' | 'too_new'; mark: string } | null
  /** 「데이터 Error」 표지가 설 때(읽기 실패 · unset)만 — 표지 둘째 칸 글(서버 MARK_NEXT)과 짝 알림 글(까닭). */
  next: string | null
  why: string | null
}
export type ImproveCan = { write: boolean; manage: boolean; categories: boolean; why: string | null }
export type ImproveCategory = { id: number; name: string; letter: string; order: number; retired: boolean; color: string }
export type ImproveAround = { zones: string[]; bays: string[]; units: string[]; columns: string[] }
/** 주소는 API_PREFIX 를 뺀 꼴("/improve/photos/12/3.t.jpg") — 화면이 앞에 붙인다. */
export type ImprovePhotoRef = { pid: number; view: string; thumb: string }
export type ImproveRemovedPhoto = ImprovePhotoRef & { side: ImproveSide; rev: number }
export type ImproveCardCan = { edit: boolean; hide: boolean; restore: boolean; purge: boolean; photo: boolean; restore_photo: boolean }

/** 날짜는 "YYYY-MM-DD", 시각은 UTC "…Z". x · y 는 칸 단위 · 원점 왼쪽 아래. state 는 오늘 기준. */
export type ImproveCard = {
  no: number
  rev: number
  floor: string
  floor_label: string
  x: number
  y: number
  canvas: { w: number; h: number }
  around: ImproveAround
  around_day: string
  place: string
  title: string
  text: string
  cat: number | null
  before: string
  after: string | null
  state: ImproveState | null
  photos: { before: ImprovePhotoRef[]; after: ImprovePhotoRef[] }
  /** 뺀 사진 — 관리자에게만 실리고, 아니면 빈 배열. */
  removed: ImproveRemovedPhoto[]
  author: string
  mine: boolean
  at: string
  hidden: { at: string } | null
  can: ImproveCardCan
}
export type ImproveCardAnswer = { card: ImproveCard; ver: number | null }

export type ImproveBesideField =
  | 'title' | 'text' | 'cat' | 'before' | 'after' | 'floor' | 'photo' | 'name' | 'letter' | 'items'
export type ImproveBeside = { kind: 'error'; text: string; field: ImproveBesideField | null; index: number | null }
export type ImproveCategoriesAnswer = { rev: number; items: ImproveCategory[]; can: { edit: boolean } }
/** 쓰기 답 data — 실린 칸만 온다(api/write.ts WriteAnswer<ImproveWriteResult>). */
export type ImproveWriteResult = {
  card?: ImproveCard
  categories?: ImproveCategoriesAnswer
  ver?: number | null
  no?: number
  objects?: number
  notices?: AlertNote[]
  beside?: ImproveBeside | null
  refusal?: { code: string; text: string }
  replayed?: boolean
}
export type ImprovePurgePreview = { no: number; rev: number; objects: number; photos: number; line: string }
export type ImproveAroundAnswer = { around: ImproveAround; place: string; around_day: string; off_plan: OffPlanReason | null }

export type ImproveLimits = {
  title: number
  text: number
  photos_per_side: number
  original_bytes: number
  original_pixels: number
  view_edge: number
  thumb_edge: number
  view_bytes: number
  thumb_bytes: number
}
/** 사진 준비 거절 알림 꼴 — partial 의 글에는 "{n}" 자리가 있다(화면이 장 수로 바꾼다). */
export type ImprovePhotoNotices = Record<'heic' | 'format' | 'unreadable' | 'size' | 'pixels' | 'too_large_after' | 'partial', AlertNote>

export type ImprovePin = {
  no: number
  x: number
  y: number
  state: ImproveState
  cat: number | null
  title: string
  place: string
  before: string
  after: string | null
  cover: { before: string | null; after: string | null }
  mine: boolean
}
export type ImproveOffPin = { no: number; x: number; y: number; title: string; reason: OffPlanReason }
export type ImproveCell = { col: number; row: number; count: number }
/** 구역 수 — 그날 공식 영역마다 한 줄(도면 차례 · 0 도), 자리는 그 영역 상자(칸 단위 · 원점 왼쪽 아래). 합 + outside = 도면 안 핀 수. */
export type ImproveZones = { zones: { name: string; count: number; x: number; y: number; w: number; h: number }[]; outside: number }
export type ImproveTallyShort = { total: number; done: number; doing: number }
export type ImproveRangeEcho = { asof: string; from: string; to: string }
/** 개선 지도가 열 수 있는 층(R16 이 받는 낱말 전부 · FAB 차례). */
export type ImproveFloorRef = { floor: string; label: string }

export type ImproveMapFloor = {
  editor: unknown
  improve: ImproveRangeEcho & {
    floor: string
    label: string
    pins: ImprovePin[]
    off_plan: ImproveOffPin[]
    cells: ImproveCell[] | null
    zones: ImproveZones | null
    /** 밀도 칸 한 변(칸 단위) — 칸 (col, row) 은 [col·size, (col+1)·size) × [row·size, (row+1)·size). */
    cell_size: number
    tally: ImproveTallyShort
  }
  floor_list: ImproveFloorRef[]
  categories: ImproveCategory[]
  store: ImproveStore
  can: ImproveCan
  notices: ImprovePhotoNotices
  limits: ImproveLimits
  ver: number | null
  meta: Meta
}
export type ImproveMapFab = {
  editor: unknown
  improve: ImproveRangeEcho & { floors: { floor: string; label: string; count: number }[]; tally: ImproveTallyShort }
  floor_list: ImproveFloorRef[]
  categories: ImproveCategory[]
  store: ImproveStore
  can: ImproveCan
  notices: ImprovePhotoNotices
  limits: ImproveLimits
  ver: number | null
  meta: Meta
}

export type ImproveListRow = {
  no: number
  title: string
  floor: string
  floor_label: string
  place: string
  cat: number | null
  state: ImproveState | null
  before: string
  after: string | null
  author: string
  thumb: string | null
  off_plan: OffPlanReason | null
  hidden: boolean
  mine: boolean
}
export type ImproveCardsView = {
  filter: { from: string | null; to: string | null; floors: string[]; cats: (number | null)[]; state: ImproveState | null; q: string; hidden: boolean }
  rows: ImproveListRow[]
  categories: ImproveCategory[]
  store: ImproveStore
  can: ImproveCan
  ver: number | null
  meta: Meta
}

export type ImprovePins = {
  floor: string
  asof: string
  from: string
  to: string
  locked: { why: string } | null
  pins: ImprovePin[]
  categories: ImproveCategory[]
  store: ImproveStore
  ver: number | null
}

export type ImproveReportLine = {
  no: number
  title: string
  floor: string
  floor_label: string
  place: string
  cat: number | null
  state: ImproveState
  before: string
  after: string | null
  author: string
}
export type ImproveReportCard = ImproveReportLine & { text: string | null; cover: { before: string | null; after: string | null } }
export type ImproveSketchBox = { x: number; y: number; w: number; h: number }
export type ImproveSketch = {
  floor: string
  label: string
  w: number
  h: number
  units: ImproveSketchBox[]
  columns: ImproveSketchBox[]
  pins: { no: number; x: number; y: number; state: ImproveState; cat: number | null }[]
}
export type ImproveReportView = {
  range: { from: string; to: string; view_day: string; made: string }
  filter: { floors: string[]; cats: (number | null)[]; head: string }
  tally: {
    total: number
    done: number
    doing: number
    started: number
    by_floor: { floor: string; label: string; count: number }[]
    by_cat: { cat: number | null; count: number }[]
  }
  sketches: ImproveSketch[]
  done: ImproveReportCard[]
  doing: ImproveReportLine[]
  listed: ImproveReportLine[]
  unreadable: number[]
  /** 메일 글 — 줄 끝 CRLF. */
  mail: string
  categories: ImproveCategory[]
  store: ImproveStore
  ver: number | null
  /** 사이드바 「층」 고르기 판 — 개선 지도와 같은 층 목록(R15 · R16 의 floor_list). */
  floor_list: ImproveFloorRef[]
  meta: Meta
}
