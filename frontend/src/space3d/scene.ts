// Purpose: 3D 보기 장면 짓기 — 층 보기 data(편집기 data)를 믿지 않고 읽어 벽 · 구멍 · 통로 · 기둥 · 바닥 칠 · 기준일에 보이는 설비 상자와 그 테(반입 전 · 반출/이설 예정) · 부딪힘 · 처음 자리로 바꾼다.
// three 를 쓰지 않는 순수 모듈이다. 설비의 기준일 판정(반출 · 반입)과 겹친 반입 예정 숨기기는 층 보기 그림(편집기 `unitState` ·
// `coveredBy` · `coveredWithMates` · `overlaps`)과 같은 규칙이다. 편집기 data 는 원점이 도면 왼쪽 아래(Y 위로)이고 장면(types.ts)은 왼쪽 위(y 아래로)라 상자마다
// 장면 y = (캔버스 높이 − (Y + 높이)) × CELL_M 로 뒤집는다 — 편집기 화면 그림과 같은 방향이다. 요소 rot 은 편집기 화면(SVG — y 아래로)
// 기준 시계 방향이라 그대로 싣는다.
import {
  ARRIVE_OFFSET_M,
  BODY_RADIUS_M,
  CEILING_M,
  CELL_M,
  DOOR_HEIGHT_M,
  PORTAL_DEPTH_M,
  SHUTTER_HEIGHT_M,
  STORAGE_HEIGHT_M,
  UNIT_HEIGHT_M,
  UNIT_HEIGHT_SPREAD_M,
  WALL_SNAP_M,
  WALL_THICK_M,
} from './dims.ts'
import { readLive, readLiveHead, type LiveMark } from '../space/live.ts'
import { SPACE3D_TEXT } from './texts.ts'
import type {
  Column,
  Decal,
  Fact,
  FloorInput,
  FloorRef,
  FloorScene,
  Opening,
  Portal,
  Pose,
  Rect,
  Side,
  UnitBox,
  UnitRing,
  Vec2,
  ViewerTheme,
  WallSeg,
} from './types.ts'
import { hexOrEmpty, shortBucket, UNIT_MARKS, unitPaint, type UnitSign } from './unitPaint.ts'

/** 데이터 창 줄 차례 — 호기 정보 창(`sheet`)의 칸 이름. 빈 값은 싣지 않는다. */
export const FACT_COLUMNS = [
  '공정소분류',
  '공정구분',
  '투자구분',
  '사용기준',
  '반입일정',
  '반입실적',
  '반입상태',
  'Qual일정',
  'Qual실적',
  'Qual상태',
  '정지일정',
  '반출/이설일정',
  '단계',
] as const

/** 호기 정보 창 줄 뒤에 붙는 구간 줄의 이름(설비 data `delays` · `offline`). */
export const DELAY_FACT = '지연'
export const OFFLINE_FACT = '비가동'

/** 데이터 창 맨 앞 줄의 이름 — 필요 단축 배지 한 줄 · 설비 상태 판정의 첫 줄(서버 글). */
const SHORT_FACT = '필요 단축'
const STATE_FACT = '상태'

/** 통로 이름표가 빈 문 · 반입구의 이름(편집기 종류 이름과 같다). */
const OPENING_NAMES = { door: '문', shutter: '반입구' } as const

/** 잠긴 통로의 까닭. */
export const LOCK_MISSING = '없는 층'
export const LOCK_INACTIVE = '비활성 층'

/** 처음 자리 · 도착 자리의 여유 — 몸 반지름에 더하는 거리, 도착 자리를 미는 걸음 · 한계. */
const SPAWN_CLEAR_M = 0.3
const ARRIVE_PUSH_STEP_M = 0.5
const ARRIVE_PUSH_STEPS = 8

/** 캔버스 칸이 틀렸고 요소도 없을 때의 도면 크기(칸). */
const FALLBACK_CANVAS = 20

/** 같은 거리로 보는 차이. */
const EPS = 1e-9

const UNIT_COUNT_TAIL = /\s*\d[\d.,]*\s*대\s*$/
const SPAN_START_KEYS = ['start', 'from', 'begin', '시작'] as const
const SPAN_END_KEYS = ['end', 'to', 'until', '끝'] as const
const SPAN_JSON_MAX = 40

const DECAL_KINDS = ['zone', 'arrow', 'footprints', 'bay', 'shape', 'text'] as const
type DecalKind = (typeof DECAL_KINDS)[number]
/** 선 색을 모양 값 `look.line` 으로 고르는 종류와 그 처음 값(편집기 LOOK_DEFAULTS 와 같다). */
const LINE_DEFAULTS: Partial<Record<DecalKind, string>> = { arrow: 'accent', footprints: 'accent', bay: 'ink' }

type Raw = Record<string, unknown>
type Box = { x: number; y: number; w: number; h: number }

function asRecord(value: unknown): Raw | null {
  return typeof value === 'object' && value !== null && !Array.isArray(value) ? (value as Raw) : null
}

function asList(value: unknown): readonly unknown[] {
  return Array.isArray(value) ? value : []
}

function asText(value: unknown): string {
  return typeof value === 'string' ? value : ''
}

function asNumber(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

function round2(value: number): number {
  return Math.round(value * 100) / 100
}

/** 편집기 좌표(칸 — 원점 왼쪽 아래)의 상자. 넷 다 유한한 수이고 폭 · 높이가 양수일 때만. */
function rawBox(raw: Raw | null): Box | null {
  if (!raw) return null
  const x = asNumber(raw.x)
  const y = asNumber(raw.y)
  const w = asNumber(raw.w)
  const h = asNumber(raw.h)
  if (x === null || y === null || w === null || h === null || w <= 0 || h <= 0) return null
  return { x, y, w, h }
}

/** 「C1-2F」 · 「 C1  2F 」 → 「C1 2F」 — 앞뒤 공백을 걷고 공백 · 「-」 거듭을 공백 하나로. */
export function floorLabelOf(text: string): string {
  return (typeof text === 'string' ? text : '').trim().replace(/[\s-]+/g, ' ')
}

/** 같은 층 이름인가(공백 · 「-」 · 대소문자를 가리지 않는다). 빈 이름은 어느 층과도 같지 않다. */
export function sameFloor(a: string, b: string): boolean {
  const left = floorLabelOf(a).toUpperCase()
  return left !== '' && left === floorLabelOf(b).toUpperCase()
}

/** 층 이름 → 주소 낱말(「C1 2F」 → 「C1-2F」). */
function floorParamOf(label: string): string {
  return label.replaceAll(' ', '-')
}

function floorRefs(value: unknown): FloorRef[] {
  const refs: FloorRef[] = []
  for (const raw of asList(value)) {
    const ref = asRecord(raw)
    const label = floorLabelOf(asText(ref?.label))
    if (!ref || !label) continue
    const param = asText(ref.param).trim() || floorParamOf(label)
    refs.push({ label, param, inactive: ref.inactive === true })
  }
  return refs
}

function findFloor(refs: readonly FloorRef[], name: string): FloorRef | null {
  return refs.find((ref) => sameFloor(ref.label, name) || sameFloor(ref.param, name)) ?? null
}

/** 공정(detail) 글의 32비트 해시 — FNV-1a 뒤 murmur3 마무리 섞기(끝 글자 하나만 다른 공정 이름도 높이가 고르게 갈린다). */
function hash32(text: string): number {
  let hash = 0x811c9dc5
  for (let index = 0; index < text.length; index += 1) {
    hash ^= text.charCodeAt(index)
    hash = Math.imul(hash, 0x01000193)
  }
  hash ^= hash >>> 16
  hash = Math.imul(hash, 0x85ebca6b)
  hash ^= hash >>> 13
  hash = Math.imul(hash, 0xc2b2ae35)
  hash ^= hash >>> 16
  return hash >>> 0
}

/** 설비 상자 높이(m) — 보관은 STORAGE_HEIGHT_M, 그 밖은 UNIT_HEIGHT_M 에 공정 글 해시로 정한 ±SPREAD 안 값(cm 로 반올림). */
export function unitHeight(detail: string, storage: boolean): number {
  if (storage) return STORAGE_HEIGHT_M
  const key = detail.trim()
  if (!key) return UNIT_HEIGHT_M
  const unit = hash32(key) / 0xffffffff
  return round2(UNIT_HEIGHT_M + (unit * 2 - 1) * UNIT_HEIGHT_SPREAD_M)
}

type Sheet = { columns: ReadonlyMap<string, number>; rows: ReadonlyMap<string, readonly unknown[]> }

function readSheet(value: unknown): Sheet {
  const sheet = asRecord(value)
  const columns = new Map<string, number>()
  asList(sheet?.columns).forEach((raw, index) => {
    const name = (typeof raw === 'string' ? raw : asText(asRecord(raw)?.name)).trim()
    if (name && !columns.has(name)) columns.set(name, index)
  })
  const rows = new Map<string, readonly unknown[]>()
  for (const raw of asList(sheet?.rows)) {
    const row = asRecord(raw)
    const id = asText(row?.id).trim()
    if (row && id && Array.isArray(row.cells) && !rows.has(id)) rows.set(id, row.cells)
  }
  return { columns, rows }
}

function cellText(value: unknown): string {
  if (typeof value === 'string') return value.trim()
  if (typeof value === 'number' && Number.isFinite(value)) return String(value)
  return ''
}

function shortJson(value: unknown): string {
  if (value === null || value === undefined) return ''
  let text: string
  try {
    text = JSON.stringify(value) ?? ''
  } catch {
    return ''
  }
  return text.length > SPAN_JSON_MAX ? `${text.slice(0, SPAN_JSON_MAX - 1)}…` : text
}

function spanRange(start: string, end: string): string {
  return end ? `${start} ~ ${end}` : `${start} ~`
}

/** 구간 하나의 글 — 편집기 data 꼴 `[시작, 끝 | null]` 은 「시작 ~ 끝」(끝이 없으면 「시작 ~」), 글은 그대로, 객체는 시작 · 끝 칸, 그 밖은 짧은 JSON. */
function spanText(span: unknown): string {
  if (typeof span === 'string') return span.trim()
  if (Array.isArray(span)) {
    const start = cellText(span[0])
    if (start) return spanRange(start, cellText(span[1]))
    return shortJson(span)
  }
  const record = asRecord(span)
  if (record) {
    const start = SPAN_START_KEYS.map((key) => cellText(record[key])).find(Boolean) ?? ''
    if (start) return spanRange(start, SPAN_END_KEYS.map((key) => cellText(record[key])).find(Boolean) ?? '')
  }
  return shortJson(span)
}

function spanFact(name: string, value: unknown): Fact | null {
  const text = asList(value).map(spanText).filter(Boolean).join(', ')
  return text ? { name, value: text } : null
}

function unitFacts(item: Raw, id: string, sheet: Sheet): Fact[] {
  const cells = sheet.rows.get(id) ?? sheet.rows.get(id.trim())
  const facts: Fact[] = []
  if (cells) {
    for (const name of FACT_COLUMNS) {
      const index = sheet.columns.get(name)
      const value = index === undefined ? '' : cellText(cells[index])
      if (value) facts.push({ name, value })
    }
  } else {
    // 호기 정보 창에 줄이 없는 설비는 설비 data 의 공정 · 단계만(같은 칸 이름).
    const detail = asText(item.detail).trim()
    const stage = asText(item.stage).trim()
    if (detail) facts.push({ name: '공정소분류', value: detail })
    if (stage) facts.push({ name: '단계', value: stage })
  }
  for (const fact of [spanFact(DELAY_FACT, item.delays), spanFact(OFFLINE_FACT, item.offline)]) {
    if (fact) facts.push(fact)
  }
  return facts
}

/** 범례 채움 색(소문자) → 이름(끝의 「 n대」 를 뗀 것). 면(`look` 「fill」) 칸만. */
function legendNames(value: unknown): ReadonlyMap<string, string> {
  const names = new Map<string, string>()
  for (const raw of asList(asRecord(value)?.entries)) {
    const entry = asRecord(raw)
    if (!entry || entry.look !== 'fill') continue
    const fill = hexOrEmpty(entry.fill).toLowerCase()
    const name = asText(entry.label).replace(UNIT_COUNT_TAIL, '').trim()
    if (fill && name && !names.has(fill)) names.set(fill, name)
  }
  return names
}

type Frame = { w: number; h: number }

function canvasFrame(data: Raw): Frame {
  const canvas = asRecord(data.canvas)
  const width = asNumber(canvas?.width)
  const height = asNumber(canvas?.height)
  if (width !== null && width > 0 && height !== null && height > 0) return { w: width, h: height }
  let right = 0
  let top = 0
  for (const raw of [...asList(data.items), ...asList(data.marks)]) {
    const box = rawBox(asRecord(raw))
    if (!box) continue
    right = Math.max(right, box.x + box.w)
    top = Math.max(top, box.y + box.h)
  }
  return {
    w: width !== null && width > 0 ? width : right > 0 ? right : FALLBACK_CANVAS,
    h: height !== null && height > 0 ? height : top > 0 ? top : FALLBACK_CANVAS,
  }
}

/** 편집기 점(칸 · 원점 왼쪽 아래) → 장면 점(m · 원점 왼쪽 위). 상자(sceneRect)와 개선 카드 핀(pins.ts)이 함께 쓰는 한 식이다. */
export function scenePoint(point: Vec2, frame: Frame): Vec2 {
  return { x: point.x * CELL_M, y: (frame.h - point.y) * CELL_M }
}

/** 편집기 상자(칸 · 원점 왼쪽 아래) → 장면 상자(m · 원점 왼쪽 위) — 장면 왼쪽 위 모서리는 편집기 상자의 왼쪽 위(y + h) 점이다. */
function sceneRect(box: Box, frame: Frame): Rect {
  const corner = scenePoint({ x: box.x, y: box.y + box.h }, frame)
  return { x: corner.x, y: corner.y, w: box.w * CELL_M, h: box.h * CELL_M }
}

const DAY = /^\d{4}-\d{2}-\d{2}$/

/** 편집기 data 의 소수 자리(`decimals`) — 겹침을 견줄 때 끝을 이 자리로 반올림한다. 없거나 틀리면 1. */
const DEFAULT_DECIMALS = 1
const MAX_DECIMALS = 10

/** 날짜 글(`YYYY-MM-DD`)이면 그대로, 아니면 null. 날짜는 글자 비교가 곧 날짜 비교다(「처음부터」 는 `0000-01-01`). */
function dayOr(value: unknown): string | null {
  return typeof value === 'string' && DAY.test(value) ? value : null
}

type Span = readonly [string, string | null]

/** 구간 목록 `[시작, 끝 | null]` — 시작이 날짜인 것만, 끝은 날짜가 아니면 null(열린 구간). */
function spansOf(value: unknown): Span[] {
  const spans: Span[] = []
  for (const span of asList(value)) {
    if (!Array.isArray(span)) continue
    const from = dayOr(span[0])
    if (from) spans.push([from, dayOr(span[1])])
  }
  return spans
}

/** 호기의 기준일 판정 — 층 보기 그림(편집기 `unitState`)과 같다. */
export type UnitState = {
  /** 그날 도면에 있다(반출/이설 날 전). */
  visible: boolean
  /** 그날 반입한 실물이 있다(실물시작일 ≤ 기준일). */
  real: boolean
  /** 반출/이설 날이 정해졌고 아직 그날 전. */
  exitPlan: boolean
  /** 정지 날 ≤ 기준일 < 반출/이설 날. */
  stopped: boolean
  /** 지연 구간 안(끝 날은 들지 않음). */
  delay: boolean
  /** 운영 비가동 구간 안(끝 날 포함). */
  offline: boolean
  storage: boolean
  flag: boolean
}

/** 기준일 `asOf`(`YYYY-MM-DD`)에 호기 하나의 판정. 기준일이 없으면(날짜가 아니면) 모두 보이고 모두 반입한 것으로 본다. */
export function unitState(item: unknown, asOf: string): UnitState {
  const raw = asRecord(item) ?? {}
  const storage = raw.storage === true
  const flag = raw.flag === true
  const today = dayOr(asOf)
  if (!today) return { visible: true, real: true, exitPlan: false, stopped: false, delay: false, offline: false, storage, flag }
  const exitOn = dayOr(raw.exitOn)
  const realFrom = dayOr(raw.realFrom)
  const stopOn = dayOr(raw.stopOn)
  return {
    visible: exitOn === null || today < exitOn,
    real: realFrom !== null && realFrom <= today,
    exitPlan: exitOn !== null && today < exitOn,
    stopped: stopOn !== null && exitOn !== null && stopOn <= today && today < exitOn,
    delay: spansOf(raw.delays).some(([from, until]) => from <= today && (until === null || today < until)),
    offline: spansOf(raw.offline).some(([from, until]) => from <= today && (until === null || today <= until)),
    storage,
    flag,
  }
}

/** 설비 상자의 테 — 층 보기 그림(편집기 `paintUnit`)과 같은 차례로 실물 없음(반입 전)이 반출/이설 예정을 이긴다. */
export function unitRing(unit: Pick<UnitBox, 'pre' | 'exitPlan'>): UnitRing | null {
  if (unit.pre) return 'pre'
  return unit.exitPlan ? 'exit' : null
}

/** 겹친 반입 예정 숨기기의 재료 한 호기 — 편집기 좌표(칸 · 원점 왼쪽 아래) 상자 · Main 설비 묶음 · 「필요 단축」 표시 · 기준일 판정. */
export type CoverUnit = { id: string; box: Rect; group: string | null; layer: boolean; state: UnitState }

/** 넓이가 0 보다 크게 겹치는가 — 편집기 `overlaps` 와 같다(남의 오른쪽 · 위 끝만 저장 정밀도로 반올림해 엄격히 견줌 — 맞닿음은 겹침 아님). */
function overlaps(p: Rect, q: Rect, scale: number): boolean {
  const roundTo = (value: number): number => Math.round(value * scale) / scale
  return p.x < roundTo(q.x + q.w) && q.x < roundTo(p.x + p.w) && p.y < roundTo(q.y + q.h) && q.y < roundTo(p.y + p.h)
}

/**
 * 겹친 반입 예정으로 숨길 호기 id — 층 보기 그림(편집기 `coveredBy` · `coveredWithMates`)과 같다. 그날 보이고 반입 전인 호기가 그날 보이고
 * 반입한 다른 호기와 넓이가 겹치면 숨긴다. 반입 전끼리의 겹침 · 같은 Main 설비 묶음 모듈끼리의 겹침은 셈하지 않는다. 모듈은 묶음째다 — 반입 전
 * 모듈 하나라도 덮이면 그 묶음의 반입 전 모듈을 모두 숨기고 반입한 모듈은 남긴다. 「필요 단축」 표시 호기는 숨기지 않고, 묶음에 표시 모듈이
 * 있으면(그날 빠진 모듈이어도) 묶음을 숨기지 않는다. 덮는 쪽은 늘 반입한 호기라 숨김이 묶음을 건너 번지지 않는다.
 */
export function coveredUnitIds(units: readonly CoverUnit[], decimals: number = DEFAULT_DECIMALS): Set<string> {
  const scale = 10 ** decimals
  const mates = new Map<string, CoverUnit[]>()
  for (const unit of units) {
    if (!unit.group) continue
    const list = mates.get(unit.group)
    if (list) list.push(unit)
    else mates.set(unit.group, [unit])
  }
  const memo = new Map<CoverUnit, boolean>()
  /** 상자 하나만 본 판정(편집기 `coveredBy`). */
  const alone = (unit: CoverUnit): boolean => {
    const known = memo.get(unit)
    if (known !== undefined) return known
    const covered =
      !unit.layer &&
      unit.state.visible &&
      !unit.state.real &&
      units.some(
        (other) =>
          other !== unit &&
          !(unit.group && other.group === unit.group) &&
          other.state.visible &&
          other.state.real &&
          overlaps(unit.box, other.box, scale),
      )
    memo.set(unit, covered)
    return covered
  }
  const hidden = new Set<string>()
  for (const unit of units) {
    if (unit.layer || unit.state.real || !unit.state.visible) continue
    const group = unit.group ? (mates.get(unit.group) ?? [unit]) : null
    const covered = group ? !group.some((mate) => mate.layer) && group.some(alone) : alone(unit)
    if (covered) hidden.add(unit.id)
  }
  return hidden
}

function groupOf(value: unknown): string | null {
  if (typeof value === 'string') return value || null
  return typeof value === 'number' && Number.isFinite(value) && value !== 0 ? String(value) : null
}

function decimalsOf(value: unknown): number {
  return typeof value === 'number' && Number.isInteger(value) && value >= 0 && value <= MAX_DECIMALS ? value : DEFAULT_DECIMALS
}

type Candidate = CoverUnit & { item: Raw }

type Badge = { sign: UnitSign; fact: Fact }

/** 「필요 단축」 배지(`shortBadges`) — 설비키 하나에 하나라 모듈마다 같은 글을 단다. 글이 없는 배지는 싣지 않는다. */
function readBadges(value: unknown): ReadonlyMap<string, Badge> {
  const badges = new Map<string, Badge>()
  for (const raw of asList(value)) {
    const badge = asRecord(raw)
    const main = asText(badge?.main).trim()
    if (!badge || !main) continue
    const sub = asText(badge.sub).trim()
    const made: Badge = {
      sign: { text: main, strong: badge.imminent === true },
      fact: { name: SHORT_FACT, value: sub ? `${main} · ${sub}` : main },
    }
    for (const id of asList(badge.ids)) if (typeof id === 'string' && !badges.has(id)) badges.set(id, made)
  }
  return badges
}

/**
 * 그릴 설비 — 놓였고(`placed`) 도면이 있는(`floorless` 아님) 호기 가운데 기준일에 보이고(`visible`) 겹친 반입 예정으로 숨지 않은 것.
 * 숨김 판정은 그날 빠진 호기까지 놓인 호기 전부를 재료로 한다(편집기 `overlapPairs` · `groupMates` 와 같다). 배지는 기준일을 고정한
 * 보기(필요 단축)에서만 읽는다.
 */
function readUnits(data: Raw, frame: Frame, theme: ViewerTheme): UnitBox[] {
  const sheet = readSheet(data.sheet)
  const legend = legendNames(data.legend)
  const asOf = dayOr(data.asOf) ?? ''
  const pinned = asText(data.asOfPinned) !== ''
  const badges = readBadges(pinned ? data.shortBadges : null)
  const source = readLiveHead(data.live)?.mark ?? ''
  const seen = new Set<string>()
  const candidates: Candidate[] = []
  for (const raw of asList(data.items)) {
    const item = asRecord(raw)
    if (!item || item.placed !== true || item.floorless === true) continue
    const id = asText(item.id)
    const box = rawBox(item)
    if (!id.trim() || !box || seen.has(id)) continue
    seen.add(id)
    candidates.push({
      id,
      box,
      group: groupOf(item.group),
      layer: shortBucket(item.layer) !== null,
      state: unitState(item, asOf),
      item,
    })
  }
  const covered = coveredUnitIds(candidates, decimalsOf(data.decimals))
  const units: UnitBox[] = []
  for (const { id, box, state, item } of candidates) {
    if (!state.visible || covered.has(id)) continue
    const detail = asText(item.detail)
    const storage = item.storage === true
    const { paint, fill, ink } = unitPaint(item, state, pinned, theme)
    const live = readLive(item.live)
    const badge = badges.get(id)
    const named = legend.get(fill.toLowerCase()) ?? (paint === 'delay' || paint === 'storage' ? SPACE3D_TEXT.mark[paint] : null)
    units.push({
      id,
      label: asText(item.label).trim() || id,
      rect: sceneRect(box, frame),
      height: unitHeight(detail, storage),
      fill,
      ink,
      paint,
      dim: item.dim === true,
      marks: UNIT_MARKS.filter((mark) => state[mark]),
      sign: live?.text ? { text: live.text, strong: live.watch !== undefined } : (badge?.sign ?? null),
      live: live ? { ...live, mark: source } : null,
      stage: asText(item.stage),
      detail,
      storage,
      pre: !state.real,
      exitPlan: state.exitPlan,
      legend: live?.name || named,
      facts: unitFacts(item, id, sheet),
      lead: live ? liveFacts(live) : badge ? [badge.fact] : [],
    })
  }
  return units
}

/** 판정의 데이터 창 줄 — 첫 줄 「상태」 가 판정 이름을 되풀이하면 뺀다(이름은 이미 범례 자리에 선다). */
function liveFacts(live: LiveMark): Fact[] {
  const facts = live.lines.map(([name, value]) => ({ name, value }))
  return facts[0]?.name === STATE_FACT && facts[0].value === live.name ? facts.slice(1) : facts
}

type Mark = { id: string; kind: string; raw: Raw; rect: Rect }

function readMarks(data: Raw, frame: Frame): Mark[] {
  const marks: Mark[] = []
  for (const value of asList(data.marks)) {
    const raw = asRecord(value)
    const id = asText(raw?.id)
    const kind = asText(raw?.kind)
    const box = rawBox(raw)
    if (!raw || !id || !kind || !box) continue
    marks.push({ id, kind, raw, rect: sceneRect(box, frame) })
  }
  return marks
}

/** 연결 층 — 편집기 data 에 펼친 `link`, 없으면 모양 값 `look.link`. 층 이름 꼴로 맞춘다. */
function markLink(raw: Raw): string {
  const direct = floorLabelOf(asText(raw.link))
  return direct || floorLabelOf(asText(asRecord(raw.look)?.link))
}

type Hole = { side: Side; from: number; to: number }

/** 문 · 반입구가 벽에 난 구멍이면 그 변과 변을 따른 범위(도면 안으로 자름). 가장 가까운 변 하나 — 같으면 변을 따라 긴 쪽, 그다음 n · s · w · e 차례. */
function holeOf(rect: Rect, size: Frame): Hole | null {
  const candidates: ReadonlyArray<{ side: Side; gap: number; along: number; from: number; to: number; limit: number }> = [
    { side: 'n', gap: rect.y, along: rect.w, from: rect.x, to: rect.x + rect.w, limit: size.w },
    { side: 's', gap: size.h - (rect.y + rect.h), along: rect.w, from: rect.x, to: rect.x + rect.w, limit: size.w },
    { side: 'w', gap: rect.x, along: rect.h, from: rect.y, to: rect.y + rect.h, limit: size.h },
    { side: 'e', gap: size.w - (rect.x + rect.w), along: rect.h, from: rect.y, to: rect.y + rect.h, limit: size.h },
  ]
  let best: (typeof candidates)[number] | null = null
  for (const candidate of candidates) {
    if (!best || candidate.gap < best.gap - EPS || (Math.abs(candidate.gap - best.gap) <= EPS && candidate.along > best.along + EPS)) {
      best = candidate
    }
  }
  if (!best || best.gap > WALL_SNAP_M) return null
  const from = Math.max(0, best.from)
  const to = Math.min(best.limit, best.to)
  return to - from > EPS ? { side: best.side, from, to } : null
}

/** 구멍 범위로 자른 열린 상자 — 변을 따른 축만 도면 안으로 자른다(그 범위가 곧 벽 구멍). */
function clipAlong(rect: Rect, hole: Hole): Rect {
  return hole.side === 'n' || hole.side === 's'
    ? { x: hole.from, y: rect.y, w: hole.to - hole.from, h: rect.h }
    : { x: rect.x, y: hole.from, w: rect.w, h: hole.to - hole.from }
}

/** [start, end] 에서 구멍들을 뺀 토막들. */
function subtractSpans(start: number, end: number, cuts: ReadonlyArray<readonly [number, number]>): Array<[number, number]> {
  const sorted = [...cuts].sort((a, b) => a[0] - b[0])
  const pieces: Array<[number, number]> = []
  let cursor = start
  for (const [from, to] of sorted) {
    if (from > cursor + EPS) pieces.push([cursor, Math.min(from, end)])
    cursor = Math.max(cursor, to)
    if (cursor >= end) break
  }
  if (end - cursor > EPS) pieces.push([cursor, end])
  return pieces.filter(([from, to]) => to - from > EPS)
}

/** 도면 바깥 둘레 네 변의 벽 — 가운데 선은 가장자리에서 바깥으로 두께 절반. 남 · 북 벽이 모서리를 덮는다(동 · 서 벽은 0 ~ 높이). */
function buildWalls(size: Frame, holes: readonly Hole[]): WallSeg[] {
  const thick = WALL_THICK_M
  const half = thick / 2
  const walls: WallSeg[] = []
  const sides: ReadonlyArray<{ side: Side; start: number; end: number; at: (p: number) => Vec2 }> = [
    { side: 'n', start: -thick, end: size.w + thick, at: (p) => ({ x: p, y: -half }) },
    { side: 's', start: -thick, end: size.w + thick, at: (p) => ({ x: p, y: size.h + half }) },
    { side: 'w', start: 0, end: size.h, at: (p) => ({ x: -half, y: p }) },
    { side: 'e', start: 0, end: size.h, at: (p) => ({ x: size.w + half, y: p }) },
  ]
  for (const { side, start, end, at } of sides) {
    const cuts = holes.filter((hole) => hole.side === side).map((hole) => [hole.from, hole.to] as const)
    for (const [from, to] of subtractSpans(start, end, cuts)) {
      walls.push({ a: at(from), b: at(to), thickness: thick, height: CEILING_M })
    }
  }
  return walls
}

/** 벽 토막의 바닥 상자(가운데 선 a → b 둘레 두께). */
function wallFootprint(wall: WallSeg): Rect {
  const half = wall.thickness / 2
  if (Math.abs(wall.a.y - wall.b.y) <= Math.abs(wall.a.x - wall.b.x)) {
    return { x: Math.min(wall.a.x, wall.b.x), y: wall.a.y - half, w: Math.abs(wall.b.x - wall.a.x), h: wall.thickness }
  }
  return { x: wall.a.x - half, y: Math.min(wall.a.y, wall.b.y), w: wall.thickness, h: Math.abs(wall.b.y - wall.a.y) }
}

const SIDE_NORMALS: Readonly<Record<Side, Vec2>> = {
  n: { x: 0, y: 1 },
  s: { x: 0, y: -1 },
  w: { x: 1, y: 0 },
  e: { x: -1, y: 0 },
}

function sidePortalGeometry(hole: Hole, size: Frame): { center: Vec2; normal: Vec2; width: number; trigger: Rect } {
  const width = hole.to - hole.from
  const mid = (hole.from + hole.to) / 2
  const depth = PORTAL_DEPTH_M
  switch (hole.side) {
    case 'n':
      return { center: { x: mid, y: 0 }, normal: SIDE_NORMALS.n, width, trigger: { x: hole.from, y: 0, w: width, h: depth } }
    case 's':
      return { center: { x: mid, y: size.h }, normal: SIDE_NORMALS.s, width, trigger: { x: hole.from, y: size.h - depth, w: width, h: depth } }
    case 'w':
      return { center: { x: 0, y: mid }, normal: SIDE_NORMALS.w, width, trigger: { x: 0, y: hole.from, w: depth, h: width } }
    case 'e':
      return { center: { x: size.w, y: mid }, normal: SIDE_NORMALS.e, width, trigger: { x: size.w - depth, y: hole.from, w: depth, h: width } }
  }
}

/**
 * 안쪽에 선 문 · 반입구 — 문은 상자의 긴 변을 따라 서고(세로가 가로보다 길 때만 세로, 같으면 가로 — 그리는 쪽 openingFrame 의 연결 없는
 * 문과 같은 규칙이라 연결을 달아도 꼴이 그대로다) normal 은 짧은 변 축에서 도면 가운데 쪽(가운데 위면 +), width 는 긴 변, trigger 는
 * 상자를 사방 PORTAL_DEPTH_M/2 넓힌 것.
 */
function innerPortalGeometry(rect: Rect, size: Frame): { center: Vec2; normal: Vec2; width: number; trigger: Rect } {
  const center = { x: rect.x + rect.w / 2, y: rect.y + rect.h / 2 }
  const dx = size.w / 2 - center.x
  const dy = size.h / 2 - center.y
  const alongX = rect.h > rect.w
  const normal = alongX ? { x: dx < 0 ? -1 : 1, y: 0 } : { x: 0, y: dy < 0 ? -1 : 1 }
  const grow = PORTAL_DEPTH_M / 2
  return {
    center,
    normal,
    width: alongX ? rect.h : rect.w,
    trigger: { x: rect.x - grow, y: rect.y - grow, w: rect.w + grow * 2, h: rect.h + grow * 2 },
  }
}

function byMarkId(a: { markId: string }, b: { markId: string }): number {
  return a.markId < b.markId ? -1 : a.markId > b.markId ? 1 : 0
}

/** 바닥 칠 색 — 색 키(`markColors` 의 이름)는 hex 로. 선 종류(동선 · 발자국 · 베이)는 색 키가 비면 `look.line`(처음 값 포함), 글자는 글자 색 키 먼저. */
function decalColor(kind: DecalKind, raw: Raw, data: Raw): string {
  const markColors = asRecord(data.markColors)
  const palette = asRecord(data.palette)
  const resolve = (key: string): string => {
    if (!key) return ''
    const named = hexOrEmpty(markColors?.[key])
    if (named) return named
    if (key === 'accent') return hexOrEmpty(palette?.accent)
    if (key === 'ink') return hexOrEmpty(palette?.text)
    if (key === 'surface') return hexOrEmpty(palette?.surface)
    return ''
  }
  if (kind === 'text') {
    const font = resolve(asText(raw.fontColor))
    if (font) return font
  }
  const own = resolve(asText(raw.color))
  if (own) return own
  const lineDefault = LINE_DEFAULTS[kind]
  if (lineDefault === undefined) return ''
  return resolve(asText(asRecord(raw.look)?.line) || lineDefault)
}

function decalRotation(value: unknown): number {
  const degrees = asNumber(value)
  if (degrees === null) return 0
  const turned = ((Math.round(degrees) % 360) + 360) % 360
  return turned === 90 || turned === 180 || turned === 270 ? turned : 0
}

function isDecalKind(kind: string): kind is DecalKind {
  return (DECAL_KINDS as readonly string[]).includes(kind)
}

function readDecal(mark: Mark, data: Raw): Decal | null {
  if (!isDecalKind(mark.kind)) return null
  const label = asText(mark.raw.label).trim()
  return {
    markId: mark.id,
    kind: mark.kind,
    rect: mark.rect,
    rot: decalRotation(mark.raw.rot),
    color: decalColor(mark.kind, mark.raw, data),
    // 베이는 번호만 저장하고 그릴 때 앞에 「B」 를 붙인다(편집기와 같다).
    label: mark.kind === 'bay' && label ? `B${label}` : label,
    hatch: mark.raw.hatch === true,
    keepOut: mark.kind === 'zone' && mark.raw.keepOut === true,
  }
}

/** 원(가운데 x, y · 반지름)이 상자와 겹치는가(맞닿음은 겹침 아님). */
function circleHits(x: number, y: number, radius: number, rect: Rect): boolean {
  const dx = Math.max(rect.x - x, 0, x - (rect.x + rect.w))
  const dy = Math.max(rect.y - y, 0, y - (rect.y + rect.h))
  return dx * dx + dy * dy < radius * radius - EPS
}

type Room = { size: { w: number; h: number }; obstacles: readonly Rect[]; triggers: readonly Rect[] }

/** 몸 원이 도면 안이고 부딪히는 것 · 통로 띠와 겹치지 않는가. */
function roomAt(x: number, y: number, radius: number, room: Room): boolean {
  if (x < radius || y < radius || x > room.size.w - radius || y > room.size.h - radius) return false
  return !room.obstacles.some((rect) => circleHits(x, y, radius, rect)) && !room.triggers.some((rect) => circleHits(x, y, radius, rect))
}

/** 줄(가운데 o · 방향 d)이 상자에 처음 닿는 거리 — 닿지 않으면 null, 안에서 시작하면 0. */
function rayToRect(ox: number, oy: number, dx: number, dy: number, rect: Rect): number | null {
  let near = 0
  let far = Number.POSITIVE_INFINITY
  for (const [origin, dir, low, high] of [
    [ox, dx, rect.x, rect.x + rect.w],
    [oy, dy, rect.y, rect.y + rect.h],
  ] as const) {
    if (Math.abs(dir) < EPS) {
      if (origin < low || origin > high) return null
      continue
    }
    const t1 = (low - origin) / dir
    const t2 = (high - origin) / dir
    near = Math.max(near, Math.min(t1, t2))
    far = Math.min(far, Math.max(t1, t2))
    if (near > far) return null
  }
  return near
}

/** 바라볼 여덟 방향(yaw) — 차례가 같은 거리일 때의 우선이다(동 → 시계 방향). */
const OPEN_YAWS = [0, Math.PI / 4, Math.PI / 2, (3 * Math.PI) / 4, Math.PI, (-3 * Math.PI) / 4, -Math.PI / 2, -Math.PI / 4] as const

/** 여덟 방향 가운데 앞으로 가장 멀리 트인 쪽. */
function openYaw(x: number, y: number, room: Room): number {
  let bestYaw = 0
  let bestRun = -1
  for (const yaw of OPEN_YAWS) {
    const dx = Math.abs(Math.cos(yaw)) < EPS ? 0 : Math.cos(yaw)
    const dy = Math.abs(Math.sin(yaw)) < EPS ? 0 : Math.sin(yaw)
    let run = Number.POSITIVE_INFINITY
    if (dx > 0) run = Math.min(run, (room.size.w - x) / dx)
    if (dx < 0) run = Math.min(run, -x / dx)
    if (dy > 0) run = Math.min(run, (room.size.h - y) / dy)
    if (dy < 0) run = Math.min(run, -y / dy)
    for (const rect of room.obstacles) {
      const hit = rayToRect(x, y, dx, dy, rect)
      if (hit !== null) run = Math.min(run, hit)
    }
    if (run > bestRun + EPS) {
      bestRun = run
      bestYaw = yaw
    }
  }
  return bestYaw
}

/** 처음 자리 — 도면 가운데가 비면 거기, 아니면 1 m 격자 칸 가운데 중 빈 것에서 도면 가운데에 가장 가까운 것(같으면 위 줄 · 왼쪽 먼저). */
function spawnPose(room: Room): Pose {
  const radius = BODY_RADIUS_M + SPAWN_CLEAR_M
  const cx = room.size.w / 2
  const cy = room.size.h / 2
  let spot: Vec2 = { x: cx, y: cy }
  if (!roomAt(cx, cy, radius, room)) {
    const columns = Math.max(1, Math.floor(room.size.w))
    const rows = Math.max(1, Math.floor(room.size.h))
    const ci = Math.min(columns - 1, Math.max(0, Math.floor(cx)))
    const cj = Math.min(rows - 1, Math.max(0, Math.floor(cy)))
    const reach = Math.max(ci, cj, columns - 1 - ci, rows - 1 - cj)
    const found: { best: { x: number; y: number; d: number } | null } = { best: null }
    for (let ring = 0; ring <= reach; ring += 1) {
      for (let j = cj - ring; j <= cj + ring; j += 1) {
        for (let i = ci - ring; i <= ci + ring; i += 1) {
          if (Math.max(Math.abs(i - ci), Math.abs(j - cj)) !== ring) continue
          if (i < 0 || j < 0 || i >= columns || j >= rows) continue
          const x = i + 0.5
          const y = j + 0.5
          if (!roomAt(x, y, radius, room)) continue
          const d = Math.hypot(x - cx, y - cy)
          const best = found.best
          if (!best || d < best.d - EPS || (Math.abs(d - best.d) <= EPS && (y < best.y || (y === best.y && x < best.x)))) {
            found.best = { x, y, d }
          }
        }
      }
      // 다음 고리의 칸 가운데는 도면 가운데에서 적어도 ring + 0.5 떨어진다.
      if (found.best && ring + 0.5 > found.best.d) break
    }
    if (found.best) spot = { x: found.best.x, y: found.best.y }
  }
  return { x: spot.x, y: spot.y, yaw: openYaw(spot.x, spot.y, room), pitch: 0 }
}

/** 층 보기 data → 장면. 꼴이 틀린 칸은 건너뛰고 던지지 않는다. */
/** 층 보기 data 의 도면 크기(칸 — 편집기 캔버스, buildScene 과 같은 셈) — 개선 카드 핀 칸 자리를 장면 점으로 뒤집을 때(pins.scenePins) 쓴다. */
export function editorFrame(data: unknown): { w: number; h: number } {
  return canvasFrame(asRecord(data) ?? {})
}

export function buildScene(input: FloorInput): FloorScene {
  const data = asRecord(input?.data) ?? {}
  const floors = floorRefs(input?.floors)
  const frame = canvasFrame(data)
  const size = { w: frame.w * CELL_M, h: frame.h * CELL_M }
  const floorLabel = floorLabelOf(asText(data.floor) || asText(data.title))
  const here = findFloor(floors, floorLabel)
  const floorParam = here?.param ?? floorParamOf(floorLabel)

  const units = readUnits(data, frame, input?.theme ?? 'light')
  const marks = readMarks(data, frame)

  const openings: Opening[] = []
  const holes: Hole[] = []
  const portals: Portal[] = []
  const columns: Column[] = []
  const decals: Decal[] = []
  for (const mark of marks) {
    if (mark.kind === 'door' || mark.kind === 'shutter') {
      const kind = mark.kind
      const hole = holeOf(mark.rect, size)
      if (hole) holes.push(hole)
      openings.push({
        markId: mark.id,
        kind,
        rect: hole ? clipAlong(mark.rect, hole) : mark.rect,
        side: hole?.side ?? null,
        height: kind === 'door' ? DOOR_HEIGHT_M : SHUTTER_HEIGHT_M,
      })
      const link = markLink(mark.raw)
      if (!link || sameFloor(link, floorLabel)) continue
      const target = findFloor(floors, link)
      const geometry = hole ? sidePortalGeometry(hole, size) : innerPortalGeometry(mark.rect, size)
      portals.push({
        markId: mark.id,
        kind,
        label: asText(mark.raw.label).trim() || OPENING_NAMES[kind],
        ...geometry,
        target: target?.label ?? link,
        targetParam: target?.param ?? floorParamOf(link),
        locked: !target ? LOCK_MISSING : target.inactive ? LOCK_INACTIVE : null,
      })
    } else if (mark.kind === 'column') {
      columns.push({ rect: mark.rect })
    } else {
      const decal = readDecal(mark, data)
      if (decal) decals.push(decal)
    }
  }
  portals.sort(byMarkId)

  const walls = buildWalls(size, holes)
  const obstacles: Rect[] = [...walls.map(wallFootprint), ...units.map((unit) => unit.rect), ...columns.map((column) => column.rect)]
  const room: Room = { size, obstacles, triggers: portals.map((portal) => portal.trigger) }
  const epoch = typeof data.epoch === 'string' ? data.epoch : typeof data.epoch === 'number' ? String(data.epoch) : null

  return {
    floorLabel,
    floorParam,
    epoch,
    size,
    ceiling: CEILING_M,
    walls,
    openings,
    portals,
    columns,
    decals,
    units,
    live: readLiveHead(data.live) !== null,
    obstacles,
    spawn: spawnPose(room),
  }
}

/**
 * 그 층에 들어설 자리 — `fromFloorLabel` 로 이어진 통로(여럿이면 markId 차례 첫째), 없으면 첫 통로, 통로가 없으면 spawn.
 * 통로 앞 ARRIVE_OFFSET_M 에 서서 normal 쪽을 보고, 막혔거나 통로 띠에 걸리면 normal 쪽으로 0.5 m 씩 4 m 까지 민다 — 그래도 안 되면 spawn.
 */
export function arrivalPose(scene: FloorScene, fromFloorLabel: string | null): Pose {
  const portals = [...scene.portals].sort(byMarkId)
  const back = fromFloorLabel ? portals.find((portal) => sameFloor(portal.target, fromFloorLabel)) : undefined
  const portal = back ?? portals[0]
  if (!portal) return { ...scene.spawn }
  const room: Room = { size: scene.size, obstacles: scene.obstacles, triggers: portals.map((item) => item.trigger) }
  const yaw = Math.atan2(portal.normal.y, portal.normal.x)
  for (let step = 0; step <= ARRIVE_PUSH_STEPS; step += 1) {
    const distance = ARRIVE_OFFSET_M + step * ARRIVE_PUSH_STEP_M
    const x = portal.center.x + portal.normal.x * distance
    const y = portal.center.y + portal.normal.y * distance
    if (roomAt(x, y, BODY_RADIUS_M, room)) return { x, y, yaw, pitch: 0 }
  }
  return { ...scene.spawn }
}
