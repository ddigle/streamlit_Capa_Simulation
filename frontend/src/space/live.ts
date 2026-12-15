// Purpose: 색 기준 「설비 상태」 · 「효율 차이」 의 도면 data 칸(호기 판정 `items[].live` · 도면 머리 `live` · 범례 칸) 타입과 읽기 — 도면 · 3D · 카드 · 시험이 함께 쓴다.
// three 도 React 도 쓰지 않는다. 기준 이름 · 부호 목록은 파이썬 상수와 한 벌이다(tests/test_space_live_names.py). 판정 이름 · 줄 글은 서버가 다 지어
// 주므로 여기서 잇거나 고치지 않는다.

/** 새 화면(React)만 세우는 색 기준 둘 — 파이썬 `space_color_basis.LIVE_BASES` 와 같은 글자. */
export const LIVE_BASES = ['설비 상태', '효율 차이'] as const

/** 판정 부호 — 상태 다섯 · 차이 다섯 · 판정 안 함. 파이썬 `space_layout_editor` 가 실어 보내는 목록과 같다. */
export const LIVE_CODES = ['run', 'idle', 'down', 'pm', 'unknown', 'low2', 'low1', 'mid', 'high1', 'high2', 'none'] as const

/** 호기 하나에 싣는 줄 수의 끝(서버와 같은 값). */
const LINES_MAX = 8

export type LiveKind = 'state' | 'efficiency'
export type LiveCode = (typeof LIVE_CODES)[number]

/** 호기 하나의 판정 — 판정이 없는 호기에는 칸이 없다. */
export type LiveMark = {
  code: LiveCode
  /** 풍선 첫 줄 · 3D 첫 말 — 「고장」 · 「−14% · 들여다볼 설비」. */
  name: string
  /** 상자 안 짧은 글 — 「대기」 · 「−14%」. 없으면 칸이 없다. */
  text?: string
  /** 판정 빗금(상태 모름 · 판정 안 함 · 모델 섞어 견줌). */
  hatch?: true
  /** 들여다볼 설비 — 낮은 쪽 · 높은 쪽. */
  watch?: 'low' | 'high'
  /** 풍선 · 데이터 창의 줄 — [이름, 값]. */
  lines: readonly (readonly [string, string])[]
}

/** 도면 하나의 머리 — 표지 낱말(실제 원천이면 빈 글)과 짧은 기준 줄. */
export type LiveHead = { kind: LiveKind; mark: string; notes: readonly string[] }

/** 범례 한 칸 — `look` 이 「fill」 인 칸만 대수의 합이 배치 대수다(들여다볼 설비 · 모델 섞어 견줌은 겹쳐 센 줄). */
export type LegendEntry = { label: string; css: string; inner: string; look: string; fill: string; hatch?: true }

type Raw = Record<string, unknown>

function asRecord(value: unknown): Raw | null {
  return typeof value === 'object' && value !== null && !Array.isArray(value) ? (value as Raw) : null
}

function asText(value: unknown): string {
  return typeof value === 'string' ? value : ''
}

function isLiveCode(value: unknown): value is LiveCode {
  return (LIVE_CODES as readonly unknown[]).includes(value)
}

/** 새 색 기준인가(고르지 않은 null 은 아니다). */
export function isLiveBasis(basis: string | null | undefined): boolean {
  return (LIVE_BASES as readonly (string | null | undefined)[]).includes(basis)
}

/** 줄 목록 — 이름 · 값이 모두 글인 것만, 앞 여덟 줄. */
function readLines(value: unknown): (readonly [string, string])[] {
  const lines: (readonly [string, string])[] = []
  for (const raw of Array.isArray(value) ? (value as unknown[]) : []) {
    if (!Array.isArray(raw)) continue
    const [name, text] = raw as unknown[]
    if (typeof name === 'string' && typeof text === 'string') lines.push([name, text])
  }
  return lines.slice(0, LINES_MAX)
}

/** 호기 판정 하나 — 모르는 부호면 null, 글 아닌 칸은 버린다. */
export function readLive(raw: unknown): LiveMark | null {
  const value = asRecord(raw)
  if (!value || !isLiveCode(value['code'])) return null
  const text = asText(value['text'])
  const watch = value['watch']
  return {
    code: value['code'],
    name: asText(value['name']),
    ...(text ? { text } : {}),
    ...(value['hatch'] === true ? { hatch: true as const } : {}),
    ...(watch === 'low' || watch === 'high' ? { watch } : {}),
    lines: readLines(value['lines']),
  }
}

/** 도면 머리 `data.live` — 모르는 종류면 null. */
export function readLiveHead(raw: unknown): LiveHead | null {
  const value = asRecord(raw)
  const kind = value?.['kind']
  if (!value || (kind !== 'state' && kind !== 'efficiency')) return null
  const notes = Array.isArray(value['notes']) ? (value['notes'] as unknown[]) : []
  return { kind, mark: asText(value['mark']), notes: notes.filter((note): note is string => typeof note === 'string' && note !== '') }
}

/** 범례 칸 `data.legend`(`{ entries: […] }`) — 이름이 없는 칸은 버리고, 꼴이 어긋나면 빈 목록이다. */
export function readLegend(raw: unknown): readonly LegendEntry[] {
  const entries = asRecord(raw)?.['entries']
  const out: LegendEntry[] = []
  for (const item of Array.isArray(entries) ? (entries as unknown[]) : []) {
    const value = asRecord(item)
    const label = asText(value?.['label'])
    if (!value || !label) continue
    out.push({
      label,
      css: asText(value['css']),
      inner: asText(value['inner']),
      look: asText(value['look']),
      fill: asText(value['fill']),
      ...(value['hatch'] === true ? { hatch: true as const } : {}),
    })
  }
  return out
}
