// Purpose: 공용 사례 파일(tests/fixtures/edit_grid_cases.json 의 `pure`) 풀이기 — 지금 JS 쪽 node 러너(tests/test_grid_pure_cases_js.py 의 RUNNER)와 같은 규칙으로 인자를 풀고 결과를 고르게 한다.
// 두 쪽이 같은 사례를 같은 답으로 내야 쌍둥이가 맞다.
//
// 인자 꼴: 보통 JSON 값 그대로, 아래 표지 객체만 풀어 쓴다.
//   {"$nan": true} → NaN · {"$f64": [..]} → Float64Array(null → NaN) · {"$i32": [..]} → Int32Array · {"$map": [[k, v]..]} → Map ·
//   {"$set": [..]} → Set · {"$var": "이름"} → 앞 단계가 `as` 로 남긴 값 · {"$fn": "이름", ...} → 아래 FNS 의 함수.
// 결과 고르기: Map → 짝 배열, Set → 배열, 형식 배열 → 배열(NaN → null), undefined → {"$undefined": true}(null 과 가른다 —
// 「옮길 수 없음」 과 「끝으로」 가 다르다), NaN · ±Infinity → null(JSON 규칙).

export type Pure = Readonly<Record<string, unknown>>

export interface CaseStep {
  fn: string
  args?: unknown[]
  as?: string
  want?: unknown
}

export interface PureCase {
  name: string
  sections: string[]
  steps?: CaseStep[]
  fn?: string
  args?: unknown[]
  want?: unknown
}

type AnyFn = (...args: unknown[]) => unknown

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function idOf(value: unknown): unknown {
  return isRecord(value) && 'id' in value ? value.id : value
}

// 콜백 인자 — 두 러너가 같은 이름 · 같은 뜻으로 짓는다.
const FNS: Readonly<Record<string, (spec: Record<string, unknown>, decode: (v: unknown) => unknown) => unknown>> = {
  // 인자(객체면 id)를 쉼표로 이은 글이 keys 에 있나.
  has: (spec) => {
    const keys = new Set((spec.keys as unknown[]).map(String))
    return (...args: unknown[]) => keys.has(args.map((a) => String(idOf(a))).join(','))
  },
  not: (spec, decode) => {
    const inner = decode(spec.of) as AnyFn
    return (...args: unknown[]) => !inner(...args)
  },
  const: (spec) => () => spec.value,
  // list[i] — nan 이면 null 을 NaN 으로.
  at: (spec) => {
    const list = spec.list as unknown[]
    const nan = Boolean(spec.nan)
    return (i: unknown) => {
      const value = list[Number(i)]
      return nan && (value === null || value === undefined) ? NaN : value
    }
  },
  // 글 폭 — 글자마다 perChar px, 머리 글이면 head px 더.
  measure: (spec) => (text: unknown, head: unknown) =>
    String(text).length * Number(spec.perChar) + (head ? Number(spec.head || 0) : 0),
  // 브라우저 저장소 흉내 — broken 이면 읽기 · 쓰기가 던진다.
  storage: (spec) => {
    const items: Record<string, string> = { ...((spec.items as Record<string, string>) || {}) }
    const broken = Boolean(spec.broken)
    return {
      items,
      getItem(key: string) {
        if (broken) throw new Error('막힘')
        return Object.hasOwn(items, key) ? items[key] : null
      },
      setItem(key: string, value: string) {
        if (broken) throw new Error('막힘')
        items[key] = String(value)
      },
    }
  },
}

export function decodeArg(value: unknown, vars: Map<string, unknown>): unknown {
  if (Array.isArray(value)) return value.map((item) => decodeArg(item, vars))
  if (!isRecord(value)) return value
  if ('$nan' in value) return NaN
  if ('$f64' in value) return Float64Array.from(value.$f64 as (number | null)[], (x) => (x === null ? NaN : x))
  if ('$i32' in value) return Int32Array.from(value.$i32 as number[])
  if ('$map' in value) return new Map((value.$map as [unknown, unknown][]).map(([k, v]) => [decodeArg(k, vars), decodeArg(v, vars)]))
  if ('$set' in value) return new Set((value.$set as unknown[]).map((item) => decodeArg(item, vars)))
  if ('$var' in value) return vars.get(String(value.$var))
  if ('$fn' in value) {
    const make = FNS[String(value.$fn)]
    if (!make) throw new Error(`모르는 콜백 이름: ${String(value.$fn)}`)
    return make(value, (inner) => decodeArg(inner, vars))
  }
  const out: Record<string, unknown> = {}
  for (const [key, item] of Object.entries(value)) out[key] = decodeArg(item, vars)
  return out
}

export function normalize(value: unknown): unknown {
  const text = JSON.stringify(value, (_key, item: unknown) => {
    if (item === undefined) return { $undefined: true }
    if (item instanceof Map) return Array.from(item.entries())
    if (item instanceof Set) return Array.from(item)
    if (ArrayBuffer.isView(item) && !(item instanceof DataView)) {
      return Array.from(item as unknown as ArrayLike<number>, (x) => (Number.isNaN(x) ? null : x))
    }
    return item
  })
  return text === undefined ? null : (JSON.parse(text) as unknown)
}

export interface StepResult {
  step: CaseStep
  got: unknown
}

/** 사례 하나를 돌린다 — 단계마다 고른 결과(그 단계에 want 가 있을 때만 견줄 몫). `$get` 은 인자 그대로(상태 보기). */
export function runCase(pure: Pure, item: PureCase): StepResult[] {
  const steps: CaseStep[] = item.steps ?? [{ fn: String(item.fn), args: item.args ?? [], want: item.want }]
  const vars = new Map<string, unknown>()
  const results: StepResult[] = []
  for (const step of steps) {
    const args = (step.args ?? []).map((arg) => decodeArg(arg, vars))
    let raw: unknown
    if (step.fn === '$get') raw = args[0]
    else {
      const fn = pure[step.fn]
      if (typeof fn !== 'function') throw new Error(`${item.name}: 모르는 함수 ${step.fn}`)
      raw = (fn as AnyFn)(...args)
    }
    if (step.as) vars.set(step.as, raw)
    results.push({ step, got: normalize(raw) })
  }
  return results
}
