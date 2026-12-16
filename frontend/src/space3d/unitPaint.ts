// Purpose: 설비 상자의 면 색 · 덧표시 · 표지 글 판정 — 층 보기 그림(편집기 unitColors · paintUnit)과 같은 차례를 3D 그림 · 지도 · 데이터 창이 함께 쓴다.
// three 를 쓰지 않는다. 도면과 갈리지 않게 경우 표 하나(tests/fixtures/space_unit_paint_cases.json)를 편집기 JS 시험과 이 모듈 시험이 함께 읽는다.
import type { LiveMark } from '../space/live.ts'
import { TOKENS } from '../tokens/gen/tokens.ts'
import type { UnitState } from './scene.ts'
import type { FloorScene, UnitBox, ViewerTheme } from './types.ts'

/** 「필요 단축」 표시 구간(편집기 SHORT_LAYERS). */
export type ShortBucket = 's' | 'm' | 'l' | 'x'

/** 면 색의 뜻 — 서버가 정한 면(그룹 색 · 상태 · 효율) · 기본 회색 · 지연 · 보관 · 필요 단축 구간. */
export type PaintKey = 'given' | 'default' | 'delay' | 'storage' | `short-${ShortBucket}`

/** 덧표시 — 도면 풍선 낱말(편집기 unitWords)의 차례. */
export const UNIT_MARKS = ['stopped', 'delay', 'storage', 'offline', 'flag'] as const
export type UnitMark = (typeof UNIT_MARKS)[number]

/** 상자에 다는 표지 글 — strong 은 굵은 테(임박 · 들여다볼 설비). */
export type UnitSign = { text: string; strong: boolean }

const BUCKETS: readonly unknown[] = ['s', 'm', 'l', 'x']
const HEX = /^#[0-9a-f]{6}$/i

/** #RRGGBB 글이면 그대로, 아니면 빈 글. */
export function hexOrEmpty(value: unknown): string {
  const text = typeof value === 'string' ? value.trim() : ''
  return HEX.test(text) ? text : ''
}

/** 「필요 단축」 구간 글자 — 모르는 값이면 null(표시하지 않은 호기). */
export function shortBucket(value: unknown): ShortBucket | null {
  return BUCKETS.includes(value) ? (value as ShortBucket) : null
}

/**
 * 면 색 차례 — 필요 단축 구간 → (기준일을 고정하지 않았을 때) 지연 → 보관 → 서버가 정한 면 → 기본 회색. 편집기 `unitColors` 와 같다.
 * fill · ink 는 테마까지 푼 hex 라 빈 글이 없다.
 */
export function unitPaint(
  item: { layer?: unknown; fill?: unknown; ink?: unknown },
  state: Pick<UnitState, 'delay' | 'storage'>,
  pinned: boolean,
  theme: ViewerTheme,
): { paint: PaintKey; fill: string; ink: string } {
  const tokens = TOKENS.palettes[theme]
  const bucket = shortBucket(item.layer)
  if (bucket) return { paint: `short-${bucket}`, fill: tokens.SPACE_SHORT_FILLS[bucket], ink: tokens.SPACE_SHORT_INKS[bucket] }
  if (state.delay && !pinned) return { paint: 'delay', fill: tokens.SPACE_UNIT_DELAY_FILL, ink: tokens.SPACE_UNIT_DELAY_INK }
  if (state.storage && !pinned) return { paint: 'storage', fill: tokens.SPACE_UNIT_STORAGE_FILL, ink: tokens.SPACE_UNIT_STORAGE_INK }
  const fill = hexOrEmpty(item.fill)
  const ink = hexOrEmpty(item.ink) || tokens.SPACE_UNIT_DEFAULT_INK
  return fill ? { paint: 'given', fill, ink } : { paint: 'default', fill: tokens.SPACE_UNIT_DEFAULT_FILL, ink }
}

/** 빗금 줄이 기운 쪽 — `/` 정지 중, `\\` 판정(상태 모름 · 판정 안 함 · 모델 섞어 견줌). */
export type HatchSlant = '/' | '\\'
/** 빗금 한 벌 — 줄 색과 그 불투명도(면 색 위에 얹는 몫). */
export type UnitHatch = { slant: HatchSlant; color: string; opacity: number }
/** 도면 정지 빗금의 불투명도(편집기 `.sle-unit-hatch-line`) · 판정 빗금에 얹는 글자색의 몫. */
export const STOPPED_HATCH_OPACITY = 0.75
export const JUDGED_HATCH_OPACITY = 0.55

/**
 * 설비 하나의 빗금(그리는 차례) — 판정 빗금 위에 정지 빗금, 둘 다면 그물이다. 정지 빗금 색은 도면과 같은 `stopped` 이고, 설비 상태 · 효율 차이를 켠
 * 장면(live)에서는 그 상자 글자색이다(면마다 밝기가 달라 한 색이 묻힌다). 판정 빗금은 늘 글자색이다.
 */
export function unitHatches(unit: Pick<UnitBox, 'ink' | 'marks' | 'live'>, live: boolean, stopped: string): UnitHatch[] {
  const out: UnitHatch[] = []
  if (unit.live?.hatch) out.push({ slant: '\\', color: unit.ink, opacity: JUDGED_HATCH_OPACITY })
  if (unit.marks.includes('stopped')) out.push({ slant: '/', color: live ? unit.ink : stopped, opacity: STOPPED_HATCH_OPACITY })
  return out
}

/** 신호등에서 켤 등 — 위부터 0 빨강(고장) · 1 노랑(대기) · 2 초록(가동) · 3 파랑(PM). 그 밖의 판정 · 판정 없음은 null(모두 꺼짐). */
export function lampOf(live: Pick<LiveMark, 'code'> | null): 0 | 1 | 2 | 3 | null {
  switch (live?.code) {
    case 'down':
      return 0
    case 'idle':
      return 1
    case 'run':
      return 2
    case 'pm':
      return 3
    default:
      return null
  }
}

/** 이름마다 센 글 「이름:수 …」 — 주어진 차례로, 0 인 것은 뺀다. */
function tally(names: readonly string[], found: readonly string[]): string {
  return names
    .map((name) => [name, found.filter((item) => item === name).length] as const)
    .filter(([, count]) => count > 0)
    .map(([name, count]) => `${name}:${count}`)
    .join(' ')
}

/** 갈고리 글 — 면 색의 뜻마다 설비 수(이름 글자 차례) 뒤에 흐린 설비 수 「dim:n」. */
export function paintTally(scene: Pick<FloorScene, 'units'>): string {
  const paints = scene.units.map((unit) => unit.paint)
  const dims = scene.units.filter((unit) => unit.dim).map(() => 'dim')
  return tally([...[...new Set(paints)].sort(), 'dim'], [...paints, ...dims])
}

/** 갈고리 글 — 덧표시마다 설비 수(덧표시 차례). */
export function markTally(scene: Pick<FloorScene, 'units'>): string {
  return tally(
    UNIT_MARKS,
    scene.units.flatMap((unit) => unit.marks),
  )
}
