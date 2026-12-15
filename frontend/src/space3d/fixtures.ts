// Purpose: 3D 보기 시험 · 탐침용 합성 층 data 두 벌(C1 1F · C1 2F — 편집기 data 꼴, 모든 요소 종류)과 층 목록을 짓는다.
// 실제 운영 값이 아니라 DEMO- 꼴 합성이다. 좌표는 편집기 data 그대로(칸 · 원점 도면 왼쪽 아래 · Y 위로) — 「북쪽 벽」 은 Y + 높이 = 캔버스
// 높이인 변이다. 부를 때마다 새 객체를 낸다(시험이 고쳐도 다음 시험에 새지 않는다). 채움 · 범례 · 요소 색 · 색 묶음은 밝은 테마 디자인
// 토큰에서 읽어 짓는다(UI-ACC-01).
import type { EditorData } from '../space/bridge.ts'
import { TOKENS } from '../tokens/gen/tokens.ts'
import type { FloorInput, FloorRef } from './types.ts'

export const DEMO_FLOOR_1F = 'C1 1F'
export const DEMO_FLOOR_2F = 'C1 2F'
/** 층 목록에 있지만 비활성인 층 · 목록에 없는 층(잠긴 통로의 두 까닭). */
export const DEMO_FLOOR_INACTIVE = 'C2 1F'
export const DEMO_FLOOR_MISSING = 'C3 1F'

/** 층 목록(창구 meta.floors 꼴) — C2 1F 는 비활성. */
export const DEMO_FLOORS: readonly FloorRef[] = [
  { label: 'C1 1F', param: 'C1-1F', inactive: false },
  { label: 'C1 2F', param: 'C1-2F', inactive: false },
  { label: 'C2 1F', param: 'C2-1F', inactive: true },
  { label: 'C2 2F', param: 'C2-2F', inactive: false },
]

/** 합성 층의 요소 · 설비 id(시험 · 탐침이 찾는 이름). */
export const DEMO_IDS = {
  /** C1 1F 북쪽 벽 반입구 → C1 2F(펼친 `link`). */
  shutterNorth: 'DEMO-MK-SH1',
  /** C1 1F 동쪽 벽 문 → C2 1F(비활성 — 잠김). */
  doorEast: 'DEMO-MK-DR1',
  /** C1 1F 안쪽 문 → C3 1F(목록에 없음 — 잠김). */
  doorInner: 'DEMO-MK-DR2',
  /** C1 1F 서쪽 벽 반입구 — 연결 없음(닫힌 셔터). */
  shutterWest: 'DEMO-MK-SH2',
  /** C1 2F 남쪽 벽 반입구 → C1 1F(모양 값 `look.link` · 「C1-1F」 꼴). */
  shutterSouth2F: 'DEMO-MK-SH21',
  /** C1 1F 「설비 금지」 영역. */
  keepOutZone: 'DEMO-MK-ZN2',
  /** C1 1F 도면 가운데를 덮는 설비(처음 자리는 격자에서 찾는다). */
  centerUnit: 'DEMO-EQ-05',
  /** 지연 구간이 있는 설비 · 비가동 구간이 있는 설비 · 호기 정보 창 줄이 없는 설비 · 보관 설비. */
  delayedUnit: 'DEMO-EQ-02',
  offlineUnit: 'DEMO-EQ-05',
  sheetlessUnit: 'DEMO-EQ-08',
  storageUnit: 'DEMO-EQ-09',
  /** 그리지 않는 설비 — 놓지 않음 · 도면 없음 · 기준일 전에 반출. */
  unplacedUnit: 'DEMO-EQ-10',
  floorlessUnit: 'DEMO-EQ-11',
  exitedUnit: 'DEMO-EQ-12',
  /** 테가 있는 설비 — 반입 전 · 반출/이설 예정. */
  preUnit: 'DEMO-EQ-03',
  exitUnit: 'DEMO-EQ-06',
} as const

/** 호기 정보 창 칸(창구 `sheet.columns` 차례). */
export const DEMO_SHEET_COLUMNS = [
  'Area Code',
  '공정소분류',
  '설비명',
  '공정구분',
  '투자Capa',
  '투자구분',
  '사용기준',
  '동',
  '층',
  '제진대일정',
  '물류일정',
  '반입일정',
  '반입실적',
  '반입상태',
  'Qual일정',
  'Qual실적',
  'Qual상태',
  '정지일정',
  '반출/이설일정',
  '반입/Qual 이력',
  '단계',
  '도면',
] as const

type SheetColumn = (typeof DEMO_SHEET_COLUMNS)[number]
type Cell = string | number | null

const DATE_COLUMNS: ReadonlySet<string> = new Set([
  '제진대일정',
  '물류일정',
  '반입일정',
  '반입실적',
  'Qual일정',
  'Qual실적',
  '정지일정',
  '반출/이설일정',
])

const LIGHT = TOKENS.palettes.light

/** 설비 채움(지금 색 기준) — 밝은 테마 토큰에서 서로 다른 다섯. 범례 칸은 그룹 A 채움을 소문자로 실어 대소문자를 가리지 않는 범례 맞춤을 시험한다. */
export const DEMO_FILLS = {
  groupA: LIGHT.EQUIPMENT_STAGE_COLORS['입고 예정'],
  groupB: LIGHT.EQUIPMENT_STAGE_COLORS['가용'],
  other: LIGHT.SPACE_UNIT_DEFAULT_FILL,
  delay: LIGHT.SPACE_UNIT_DELAY_FILL,
  storage: LIGHT.SPACE_UNIT_STORAGE_FILL,
} as const

const UNIT_INK = LIGHT.SPACE_UNIT_DEFAULT_INK

const [SHARE_BLUE, SHARE_ROSE, SHARE_GREEN, SHARE_VIOLET, SHARE_SKY] = LIGHT.PRODUCT_SHARE_COLORS

/** 도면 요소 색 키 → 색 — 창구 `markColors` 와 같은 짜임(범주 팔레트 앞 다섯 + 「그 밖」 색). */
export const DEMO_MARK_COLORS = {
  blue: SHARE_BLUE,
  rose: SHARE_ROSE,
  green: SHARE_GREEN,
  violet: SHARE_VIOLET,
  sky: SHARE_SKY,
  gray: LIGHT.PRODUCT_SHARE_OTHER,
} as const

/** 편집기 색 묶음(창구 `palette`)에서 장면이 읽는 칸. */
export const DEMO_PALETTE = {
  canvas: LIGHT.SPACE_CANVAS,
  frame: LIGHT.SPACE_BORDER,
  text: LIGHT.SPACE_TEXT,
  surface: LIGHT.SURFACE,
  accent: LIGHT.ACCENT,
} as const

type UnitSpec = {
  id: string
  detail: string
  stage: string
  box: readonly [number, number, number, number] | null
  fill: string
  storage?: boolean
  placed?: boolean
  floorless?: boolean
  /** 실물시작일 — 비면 처음부터 있던 설비. */
  realFrom?: string | null
  exitOn?: string
  delays?: ReadonlyArray<readonly [string, string | null]>
  offline?: ReadonlyArray<readonly [string, string | null]>
}

function unit(spec: UnitSpec): Record<string, unknown> {
  const [x, y, w, h] = spec.box ?? [null, null, null, null]
  return {
    id: spec.id,
    label: spec.id,
    stage: spec.stage,
    detail: spec.detail,
    x,
    y,
    w,
    h,
    placed: spec.placed ?? true,
    isNew: false,
    arrived: false,
    floorless: spec.floorless ?? false,
    group: null,
    fill: spec.fill,
    ink: UNIT_INK,
    storage: spec.storage ?? false,
    realFrom: spec.realFrom ?? '0000-01-01',
    exitOn: spec.exitOn ?? null,
    stopOn: null,
    delays: (spec.delays ?? []).map((span) => [...span]),
    offline: (spec.offline ?? []).map((span) => [...span]),
    flag: false,
    share: 1,
    arrivalPlan: null,
    arrivalDelayed: false,
  }
}

type MarkSpec = {
  id: string
  kind: string
  box: readonly [number, number, number, number]
  rot?: number
  label?: string
  color?: string
  hatch?: boolean
  keepOut?: boolean
  fontColor?: string
  extra?: Record<string, unknown>
}

function mark(spec: MarkSpec): Record<string, unknown> {
  const [x, y, w, h] = spec.box
  return {
    id: spec.id,
    kind: spec.kind,
    x,
    y,
    w,
    h,
    rot: spec.rot ?? 0,
    label: spec.label ?? '',
    color: spec.color ?? '',
    hatch: spec.hatch ?? false,
    keepOut: spec.keepOut ?? false,
    fontSize: null,
    fontColor: spec.fontColor ?? '',
    borderStyle: 'dashed',
    labelAlign: 'left',
    ...spec.extra,
  }
}

function sheetRow(id: string, floor: string, values: Partial<Record<SheetColumn, Cell>>): Record<string, unknown> {
  const [building, level] = floor.split(' ')
  const base: Partial<Record<SheetColumn, Cell>> = { 'Area Code': 'DEMO-AREA', 설비명: id, 동: building ?? '', 층: level ?? '', 도면: '층 도면' }
  return { id, group: null, cells: DEMO_SHEET_COLUMNS.map((column) => values[column] ?? base[column] ?? null) }
}

function sheet(rows: ReadonlyArray<Record<string, unknown>>): Record<string, unknown> {
  return {
    columns: DEMO_SHEET_COLUMNS.map((name) => ({ name, type: name === '투자Capa' ? 'number' : DATE_COLUMNS.has(name) ? 'date' : 'text' })),
    rows: [...rows],
    cut: 0,
  }
}

function frame(floor: string, epoch: string, canvas: { width: number; height: number }): Record<string, unknown> {
  return {
    mode: 'view',
    scope: 'floor',
    epoch,
    title: floor,
    floor,
    today: '2026-12-14',
    asOf: '2026-12-14',
    asOfMin: '2025-12-14',
    asOfMax: '2027-12-14',
    canvas,
    palette: { ...DEMO_PALETTE },
    markColors: { ...DEMO_MARK_COLORS },
  }
}

/** C1 1F — 캔버스 60 × 40. 북쪽 벽 반입구 → C1 2F · 동쪽 벽 문 → C2 1F(비활성) · 안쪽 문 → C3 1F(없음) · 서쪽 벽 닫힌 반입구 · 기둥 넷 · 영역 둘(설비 금지 하나) · 동선 · 발자국 · 베이 · 도형 · 글자 · 설비 열두 줄(그리는 것 아홉 — 반입 전 하나 · 반출/이설 예정 하나). */
export function demoFloor1FData(): EditorData {
  const items = [
    unit({ id: 'DEMO-EQ-01', detail: 'DEMO-공정A', stage: '가용', box: [6, 28, 6, 3], fill: DEMO_FILLS.groupA }),
    unit({ id: 'DEMO-EQ-02', detail: 'DEMO-공정A', stage: '셋업 진행중', box: [16, 28, 6, 3], fill: DEMO_FILLS.delay, delays: [['2026-11-25', '2026-12-10']] }),
    unit({ id: 'DEMO-EQ-03', detail: 'DEMO-공정A', stage: '입고 예정', box: [36, 28, 6, 3], fill: DEMO_FILLS.groupA, realFrom: '2027-01-15' }),
    unit({ id: 'DEMO-EQ-04', detail: 'DEMO-공정B', stage: '가용', box: [6, 18.5, 6, 3], fill: DEMO_FILLS.groupB }),
    unit({ id: 'DEMO-EQ-05', detail: 'DEMO-공정B', stage: '가용', box: [27, 18.5, 6, 3], fill: DEMO_FILLS.groupB, offline: [['2026-12-01', null]] }),
    unit({ id: 'DEMO-EQ-06', detail: 'DEMO-공정B', stage: '가용', box: [44, 18.5, 6, 3], fill: DEMO_FILLS.groupB, exitOn: '2027-03-01' }),
    unit({ id: 'DEMO-EQ-07', detail: 'DEMO-공정C', stage: '가용', box: [6, 8, 6, 3], fill: DEMO_FILLS.other }),
    unit({ id: 'DEMO-EQ-08', detail: 'DEMO-공정C', stage: '가용', box: [36, 8, 6, 3], fill: DEMO_FILLS.other }),
    unit({ id: 'DEMO-EQ-09', detail: 'DEMO-보관', stage: '가용', box: [48, 4, 4, 2], fill: DEMO_FILLS.storage, storage: true }),
    unit({ id: 'DEMO-EQ-10', detail: 'DEMO-공정C', stage: '입고 예정', box: null, fill: '', placed: false }),
    unit({ id: 'DEMO-EQ-11', detail: 'DEMO-공정C', stage: '가용', box: [50, 30, 6, 3], fill: DEMO_FILLS.other, floorless: true }),
    unit({ id: 'DEMO-EQ-12', detail: 'DEMO-공정C', stage: '가용', box: [16, 8, 6, 3], fill: DEMO_FILLS.other, exitOn: '2026-12-01' }),
  ]
  const marks = [
    mark({ id: 'DEMO-MK-SH1', kind: 'shutter', box: [26, 39.5, 8, 0.5], rot: 180, label: 'DEMO 반입구 북', extra: { link: DEMO_FLOOR_2F } }),
    mark({ id: 'DEMO-MK-DR1', kind: 'door', box: [59.6, 10, 0.4, 2], rot: 270, extra: { link: DEMO_FLOOR_INACTIVE } }),
    mark({ id: 'DEMO-MK-DR2', kind: 'door', box: [20, 36, 2, 0.4], label: 'DEMO 안쪽 문', extra: { link: DEMO_FLOOR_MISSING } }),
    mark({ id: 'DEMO-MK-SH2', kind: 'shutter', box: [0, 4, 0.5, 4], rot: 90 }),
    mark({ id: 'DEMO-MK-CL1', kind: 'column', box: [15, 14, 1, 1] }),
    mark({ id: 'DEMO-MK-CL2', kind: 'column', box: [25, 14, 1, 1] }),
    mark({ id: 'DEMO-MK-CL3', kind: 'column', box: [35, 14, 1, 1] }),
    mark({ id: 'DEMO-MK-CL4', kind: 'column', box: [45, 14, 1, 1] }),
    mark({ id: 'DEMO-MK-ZN1', kind: 'zone', box: [4, 26, 22, 7], label: 'DEMO 베이 A', color: 'blue' }),
    mark({ id: 'DEMO-MK-ZN2', kind: 'zone', box: [52, 26, 6, 8], label: 'DEMO 설비 금지', color: 'rose', hatch: true, keepOut: true }),
    mark({ id: 'DEMO-MK-AR1', kind: 'arrow', box: [8, 16, 40, 1.5], extra: { look: { lineWidth: 3 } } }),
    mark({ id: 'DEMO-MK-FP1', kind: 'footprints', box: [54, 8, 3, 8], rot: 90, extra: { look: { line: 'green' } } }),
    mark({ id: 'DEMO-MK-BY1', kind: 'bay', box: [20, 4, 8, 3], label: '12' }),
    mark({ id: 'DEMO-MK-SP1', kind: 'shape', box: [28, 30, 4, 4], color: 'violet', extra: { look: { shape: 'ellipse' } } }),
    mark({ id: 'DEMO-MK-TX1', kind: 'text', box: [4, 34, 12, 2], label: 'DEMO 라인 A', fontColor: 'gray' }),
  ]
  const rows = [
    sheetRow('DEMO-EQ-01', DEMO_FLOOR_1F, {
      공정소분류: 'DEMO-공정A',
      공정구분: 'Main',
      투자Capa: 1200,
      투자구분: '신규',
      사용기준: '양산',
      반입일정: '2026-10-05',
      반입실적: '2026-10-07',
      반입상태: '완료',
      Qual일정: '2026-11-02',
      Qual실적: '2026-11-04',
      Qual상태: '완료',
      단계: '가용',
    }),
    sheetRow('DEMO-EQ-02', DEMO_FLOOR_1F, {
      공정소분류: 'DEMO-공정A',
      공정구분: 'Main',
      투자구분: '신규',
      사용기준: '양산',
      반입일정: '2026-10-20',
      반입실적: '2026-10-22',
      반입상태: '완료',
      Qual일정: '2026-12-20',
      Qual상태: '진행',
      단계: '셋업 진행중',
    }),
    sheetRow('DEMO-EQ-03', DEMO_FLOOR_1F, { 공정소분류: 'DEMO-공정A', 공정구분: 'Main', 투자구분: '신규', 반입일정: '2027-01-15', 반입상태: '예정', 단계: '입고 예정' }),
    sheetRow('DEMO-EQ-04', DEMO_FLOOR_1F, { 공정소분류: 'DEMO-공정B', 공정구분: 'Sub', 투자구분: '전환', 사용기준: '  ', 정지일정: '2027-02-01', 단계: '가용' }),
    sheetRow('DEMO-EQ-05', DEMO_FLOOR_1F, { 공정소분류: 'DEMO-공정B', 공정구분: 'Sub', 투자구분: '기존', 사용기준: '양산', 단계: '가용' }),
    sheetRow('DEMO-EQ-06', DEMO_FLOOR_1F, { 공정소분류: 'DEMO-공정B', 공정구분: 'Sub', 투자구분: '기존', '반출/이설일정': '2027-03-01', 단계: '가용' }),
    sheetRow('DEMO-EQ-07', DEMO_FLOOR_1F, { 공정소분류: 'DEMO-공정C', 투자구분: '기존', 단계: '가용' }),
    sheetRow('DEMO-EQ-09', DEMO_FLOOR_1F, { 공정소분류: 'DEMO-보관', 사용기준: '보관', 단계: '가용' }),
  ]
  return {
    ...frame(DEMO_FLOOR_1F, 'demo-c1-1f', { width: 60, height: 40 }),
    items,
    marks,
    legend: {
      entries: [
        { label: '그룹 A 2대', css: '', inner: '', look: 'fill', fill: DEMO_FILLS.groupA.toLowerCase() },
        { label: '그룹 B 3대', css: '', inner: '', look: 'fill', fill: DEMO_FILLS.groupB },
        { label: '그 밖 2대', css: '', inner: '', look: 'fill', fill: DEMO_FILLS.other },
        { label: '보관 0.25대', css: '', inner: '', look: 'fill', fill: DEMO_FILLS.storage },
        { label: '지연 1대', css: '', inner: '', look: 'fill', fill: DEMO_FILLS.delay },
        { label: '반입 전 1대', css: '', inner: '', look: 'dashed', fill: '' },
      ],
      asOf: '기준 2026-12-14',
    },
    sheet: sheet(rows),
  }
}

/** C1 2F — 캔버스 40 × 30. 남쪽 벽 반입구 → C1 1F(모양 값 `look.link` · 「C1-1F」 꼴) · 기둥 하나 · 영역 하나 · 설비 셋(반입 전 하나). */
export function demoFloor2FData(): EditorData {
  const items = [
    unit({ id: 'DEMO-EQ-21', detail: 'DEMO-공정D', stage: '가용', box: [6, 10, 6, 3], fill: DEMO_FILLS.groupA }),
    unit({ id: 'DEMO-EQ-22', detail: 'DEMO-공정D', stage: '셋업 진행중', box: [16, 18, 6, 3], fill: DEMO_FILLS.groupA }),
    unit({ id: 'DEMO-EQ-23', detail: 'DEMO-공정E', stage: '입고 예정', box: [28, 10, 6, 3], fill: DEMO_FILLS.other, realFrom: '2027-02-20' }),
  ]
  const marks = [
    mark({ id: 'DEMO-MK-SH21', kind: 'shutter', box: [16, 0, 8, 0.5], extra: { look: { link: 'C1-1F' } } }),
    mark({ id: 'DEMO-MK-CL21', kind: 'column', box: [20, 8, 1, 1] }),
    mark({ id: 'DEMO-MK-ZN21', kind: 'zone', box: [4, 8, 32, 7], label: 'DEMO 베이 D', color: 'sky' }),
  ]
  const rows = [
    sheetRow('DEMO-EQ-21', DEMO_FLOOR_2F, { 공정소분류: 'DEMO-공정D', 공정구분: 'Main', 투자구분: '신규', 단계: '가용' }),
    sheetRow('DEMO-EQ-22', DEMO_FLOOR_2F, { 공정소분류: 'DEMO-공정D', 공정구분: 'Main', 투자구분: '신규', Qual일정: '2027-01-10', 단계: '셋업 진행중' }),
    sheetRow('DEMO-EQ-23', DEMO_FLOOR_2F, { 공정소분류: 'DEMO-공정E', 투자구분: '신규', 반입일정: '2027-02-20', 단계: '입고 예정' }),
  ]
  return {
    ...frame(DEMO_FLOOR_2F, 'demo-c1-2f', { width: 40, height: 30 }),
    items,
    marks,
    legend: {
      entries: [
        { label: '그룹 A 2대', css: '', inner: '', look: 'fill', fill: DEMO_FILLS.groupA },
        { label: '그 밖 1대', css: '', inner: '', look: 'fill', fill: DEMO_FILLS.other },
      ],
      asOf: '기준 2026-12-14',
    },
    sheet: sheet(rows),
  }
}

/** 층 이름(「C1 1F」 · 「C1 2F」)의 장면 재료 — 층 목록은 DEMO_FLOORS. 그 밖의 이름은 C1 1F. */
export function demoFloorInput(floor: string = DEMO_FLOOR_1F): FloorInput {
  const data = floor.replace(/[\s-]+/g, ' ').trim() === DEMO_FLOOR_2F ? demoFloor2FData() : demoFloor1FData()
  return { data, floors: DEMO_FLOORS }
}
