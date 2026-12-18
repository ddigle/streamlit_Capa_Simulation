// Purpose: 개선 지도 화면 값(보기 종류 포함) · 섬 data 의 개선 칸 짓기 · 섬 사건 읽기 · 기간 따라감 판정 — 순수 셈이다(화면 몸은 index.tsx).
import type { EditorCall } from '../../space/bridge.ts'
import { followRange } from '../../improve/query.ts'
import type { ImproveCategory, ImproveCell, ImproveMapFab, ImproveMapFloor, ImproveState, ImproveZones } from '../../improve/types.ts'
import type { DayRange } from '../../ui/stlike/dateRange.ts'
import { ISLAND_WORDS } from './texts.ts'

/** 보기 종류 — 핀 · 밀도(칸 진하기) · 구역(영역 진하기). */
export type MapMode = 'pin' | 'density' | 'zone'
export const MAP_MODES: readonly MapMode[] = ['pin', 'density', 'zone']

/** 보는 조건(화면 값 — 탭을 다녀와도 남는다). range null = 보는 날을 따라감(질의에 from · to 없음). mode 는 보기 종류(층을 옮겨도 남고
 *  질의에 싣지 않는다 — 서버는 칸 · 구역 수를 늘 싣는다). */
export type MapView = {
  floor: string | null
  asof: string | null
  range: DayRange | null
  cats: (number | null)[]
  state: ImproveState | null
  mode: MapMode
}
export const FIRST_VIEW: MapView = { floor: null, asof: null, range: null, cats: [], state: null, mode: 'pin' }

export type CardOpen = { no: number } | { draft: true } | null
export type MapDraft = { x: number; y: number }
export type MapFocus = { no: number; token: string }

/** 섬 data 의 개선 칸 — 화면이 SpaceIsland `extra` 로 덧얹고 섬은 improve_pins.js improveData 로 읽는다(꼴 표본은 tests/test_space_improve_hooks_js.py SAMPLE). */
export type IslandImprove = {
  pins: { no: number; x: number; y: number; state: ImproveState; cat: number | null; title: string }[]
  cats: { id: number; letter: string; name: string; color: string; retired: boolean }[]
  placing: boolean
  draft: MapDraft | null
  open: number | null
  focus: MapFocus | null
  words: typeof ISLAND_WORDS
  mode: MapMode
  cells: ImproveCell[]
  cellSize: number
  zones: ImproveZones | null
  edges: { no: number; x: number; y: number; title: string }[]
  range: { from: string; to: string }
}

export type MapAnswerData = ImproveMapFab | ImproveMapFloor

export function isFloorView(view: MapAnswerData): view is ImproveMapFloor {
  return 'pins' in view.improve
}

function cats(categories: readonly ImproveCategory[]): IslandImprove['cats'] {
  return categories.map((item) => ({ id: item.id, letter: item.letter, name: item.name, color: item.color, retired: item.retired }))
}

export function islandImprove(args: {
  view: MapAnswerData
  placing: boolean
  draft: MapDraft | null
  open: CardOpen
  focus: MapFocus | null
  mode: MapMode
}): IslandImprove {
  const { view } = args
  const floor = isFloorView(view)
  const plan = floor ? view.improve : null
  return {
    pins: floor ? view.improve.pins.map((pin) => ({ no: pin.no, x: pin.x, y: pin.y, state: pin.state, cat: pin.cat, title: pin.title })) : [],
    cats: cats(view.categories),
    placing: floor && args.placing,
    draft: floor ? args.draft : null,
    open: args.open && 'no' in args.open ? args.open.no : null,
    focus: args.focus,
    words: ISLAND_WORDS,
    mode: floor ? args.mode : 'pin',
    cells: plan?.cells ?? [],
    cellSize: plan?.cell_size ?? 0,
    zones: plan?.zones ?? null,
    // 도면 밖 가장자리 표지 — 캔버스 밖 자리만(층이 꺼진 카드는 이 층 도면에 표지를 두지 않는다).
    edges: plan ? plan.off_plan.filter((pin) => pin.reason === 'canvas').map((pin) => ({ no: pin.no, x: pin.x, y: pin.y, title: pin.title })) : [],
    range: { from: view.improve.from, to: view.improve.to },
  }
}

/** 서버 `editor` 칸 → 섬 부르기(꼴이 어긋나면 null — 화면은 「데이터 Error」). */
export function editorCall(raw: unknown): EditorCall | null {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return null
  const { key, data, events } = raw as { key?: unknown; data?: unknown; events?: unknown }
  if (typeof key !== 'string' || !data || typeof data !== 'object' || Array.isArray(data)) return null
  return { key, data: data as EditorCall['data'], events: Array.isArray(events) ? events.filter((item): item is string => typeof item === 'string') : [] }
}

function record(value: unknown): Record<string, unknown> | null {
  return value !== null && typeof value === 'object' && !Array.isArray(value) ? (value as Record<string, unknown>) : null
}

/** 지금 그린 epoch 의 사건 값만 — 옛 epoch 값은 버린다(섬 editor.js improveAct 가 개선 사건(improvePoint · improvePin · improveOff · improveCancel)마다 그 epoch 를 싣는다). */
function current(value: unknown, epoch: string | null): Record<string, unknown> | null {
  const got = record(value)
  return got && epoch !== null && got['epoch'] === epoch ? got : null
}

export function readPoint(value: unknown, epoch: string | null): MapDraft | null {
  const got = current(value, epoch)
  const x = got?.['x']
  const y = got?.['y']
  return typeof x === 'number' && typeof y === 'number' && Number.isFinite(x) && Number.isFinite(y) ? { x, y } : null
}

export function readPin(value: unknown, epoch: string | null): number | null {
  const no = current(value, epoch)?.['no']
  return typeof no === 'number' && Number.isInteger(no) && no > 0 ? no : null
}

/** 가장자리 표지(도면 밖 카드) → 카드 번호. */
export function readOff(value: unknown, epoch: string | null): number | null {
  return readPin(value, epoch)
}

export function readCancel(value: unknown, epoch: string | null): boolean {
  return current(value, epoch) !== null
}

/** 층 보기 「레이아웃 인쇄」 알림값(빠진 설비명 수 · 최소 글자, 또는 인쇄 문서 실패) — 그린 epoch 값만 그대로(글은 서버 print-note 가 짓는다). */
export function readPrintNote(value: unknown, epoch: string | null): Record<string, unknown> | null {
  return current(value, epoch)
}

/** FAB 블록 → 층 낱말(「C1 2F」 → 「C1-2F」). */
export function readNavigate(value: unknown, epoch: string | null): string | null {
  const target = current(value, epoch)?.['target']
  return typeof target === 'string' && target.trim() ? target.trim().replace(/\s+/, '-') : null
}

const DAY = /^\d{4}-\d{2}-\d{2}$/
export function readAsOf(value: unknown): string | null {
  return typeof value === 'string' && DAY.test(value) ? value : null
}

/** 적용한 범위 — 보는 날까지 기본 범위와 같으면 따라감(null), 아니면 멈춘 범위. */
export function rangeAfterApply(range: DayRange, asof: string): DayRange | null {
  const follow = followRange(asof)
  return range.start === follow.start && range.end === follow.end ? null : range
}

let tokenSeq = 0
/** 목록에서 넘어온 카드의 맞춤 토큰 — 넘어올 때마다 새것(섬은 같은 토큰을 한 번만 맞춘다). */
export function nextFocusToken(): string {
  tokenSeq += 1
  return `t-${Date.now().toString(36)}-${tokenSeq}`
}
