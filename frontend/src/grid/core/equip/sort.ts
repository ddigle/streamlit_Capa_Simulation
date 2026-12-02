// Purpose: 설비 마스터 표 규칙 — 머리 정렬(빈 값은 늘 아래 · 글 칸은 설비명 자연 차례 · 투자Capa 는 수 차례).
// 지금 grid.js `<grid-sort>` 와
// 쌍둥이(공용 사례 파일로 맞댄다). 자연 차례는 파이썬 space_layout_edit.natural_name_key 쌍둥이다.

export type SortDir = 'asc' | 'desc'

export function textSorted(kind: string): boolean {
  return kind !== 'number' && kind !== 'date' && kind !== 'capa'
}

// 파이썬 str.isspace 와 같은 공백 벌(JS \s · trim 과 다르다 — U+FEFF 를 빼고 U+001C ~ 001F · U+0085 를 넣음).
const CAPA_SPACE = '\\t\\n\\v\\f\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000'
const CAPA_TRIM = new RegExp('^[' + CAPA_SPACE + ']+|[' + CAPA_SPACE + ']+$', 'g')
const CAPA_NUMBER = new RegExp('^([0-9][0-9,]*(?:\\.[0-9]+)?)[' + CAPA_SPACE + ']*([KkMm]?)$')
const CAPA_EXPONENTS: Readonly<Record<string, string>> = { '': '', k: 'e3', m: 'e6' }

/** 투자Capa 글의 수 — 숫자(쉼표 · 소수) + 꼬리 K · M 하나뿐이면 그 수, 아니면 null(꼬리는 지수로 붙여 한 번에 읽는다). */
export function capaNumber(value: unknown): number | null {
  const match = CAPA_NUMBER.exec(String(value == null ? '' : value).replace(CAPA_TRIM, ''))
  return match ? Number((match[1] as string).replace(/,/g, '') + CAPA_EXPONENTS[(match[2] as string).toLowerCase()]) : null
}

export interface NamePart {
  digit: boolean
  value: string
}

export interface NameKey {
  text: string
  parts: NamePart[]
}

export interface CapaKey {
  number: number | null
  name: NameKey
}

export function capaKey(value: unknown): CapaKey {
  return { number: capaNumber(value), name: nameKey(value) }
}

export function compareCapaKeys(a: CapaKey, b: CapaKey): number {
  if (a.number !== null && b.number !== null) return a.number < b.number ? -1 : a.number > b.number ? 1 : 0
  if (a.number !== null || b.number !== null) return a.number !== null ? -1 : 1
  return compareNameKeys(a.name, b.name)
}

export function compareCells(left: unknown, right: unknown, kind: string): number {
  const a = String(left == null ? '' : left)
  const b = String(right == null ? '' : right)
  if (a === '' && b === '') return 0
  if (a === '') return 1
  if (b === '') return -1
  if (kind === 'capa') return compareCapaKeys(capaKey(a), capaKey(b))
  if (textSorted(kind)) return compareNameKeys(nameKey(a), nameKey(b))
  if (kind === 'number') {
    const x = Number(a)
    const y = Number(b)
    if (Number.isFinite(x) && Number.isFinite(y) && x !== y) return x - y
  }
  return a.localeCompare(b, 'ko')
}

/** 설비명 자연 차례 열쇠 — 숫자 덩이는 수로, 나머지는 소문자 코드 포인트로. 줄마다 한 번만 짓는다. */
export function nameKey(name: unknown): NameKey {
  const text = String(name == null ? '' : name)
  const parts = (text.match(/[0-9]+|[^0-9]+/g) || []).map((part) =>
    part[0]! >= '0' && part[0]! <= '9' ? { digit: true, value: part.replace(/^0+/, '') } : { digit: false, value: part.toLowerCase() },
  )
  return { text, parts }
}

/** 글자를 코드 포인트로 견준다 — 파이썬 글자 비교와 같다. */
export function codeCompare(a: string, b: string): number {
  const pa = Array.from(a)
  const pb = Array.from(b)
  for (let i = 0; i < Math.min(pa.length, pb.length); i += 1) {
    if (pa[i] !== pb[i]) return (pa[i] as string).codePointAt(0)! - (pb[i] as string).codePointAt(0)!
  }
  return pa.length - pb.length
}

export function compareNameKeys(a: NameKey, b: NameKey): number {
  if (a.text === '' || b.text === '') return a.text === b.text ? 0 : a.text === '' ? 1 : -1
  for (let i = 0; i < Math.min(a.parts.length, b.parts.length); i += 1) {
    const x = a.parts[i] as NamePart
    const y = b.parts[i] as NamePart
    if (x.digit !== y.digit) return x.digit ? -1 : 1
    if (x.digit && x.value.length !== y.value.length) return x.value.length - y.value.length
    if (x.value !== y.value) return x.digit ? (x.value < y.value ? -1 : 1) : codeCompare(x.value, y.value)
  }
  if (a.parts.length !== b.parts.length) return a.parts.length - b.parts.length
  return codeCompare(a.text, b.text)
}

/** 보이는 줄 차례 — 정렬 칸 먼저, 같으면 설비명 오름(내림이어도), 그래도 같으면 원래 차례. 빈 값은 늘 아래. */
export function sortOrder(values: readonly unknown[], dir: SortDir | null | undefined, kind: string, names?: readonly unknown[] | null): number[] {
  const order = values.map((_, index) => index)
  const keys = names ? names.map(nameKey) : null
  const tie = (i: number, j: number) => (keys ? compareNameKeys(keys[i] as NameKey, keys[j] as NameKey) : 0) || i - j
  if (!dir) return keys ? order.sort(tie) : order
  const sign = dir === 'desc' ? -1 : 1
  let primary = (i: number, j: number) => compareCells(values[i], values[j], kind)
  if (kind === 'capa') {
    const capa = values.map(capaKey)
    primary = (i, j) => compareCapaKeys(capa[i] as CapaKey, capa[j] as CapaKey)
  } else if (textSorted(kind)) {
    const own = values === names && keys ? keys : values.map(nameKey)
    primary = (i, j) => compareNameKeys(own[i] as NameKey, own[j] as NameKey)
  }
  return order.sort((i, j) => {
    const first = primary(i, j)
    return (values[i] === '' || values[j] === '' ? first : sign * first) || tie(i, j)
  })
}

export interface ColSort {
  col: number
  dir: SortDir
}

/** 머리를 누른 뒤의 정렬(null = 처음 차례 — 설비명 오름). 다른 칸은 오름 → 내림 → 처음, 설비명 칸은 처음 ↔ 내림. */
export function nextSort(current: ColSort | null | undefined, col: number, nameCol: number): ColSort | null {
  const shown = current || { col: nameCol, dir: 'asc' }
  let next: ColSort | null = null
  if (shown.col !== col) next = { col, dir: 'asc' }
  else if (shown.dir === 'asc') next = { col, dir: 'desc' }
  return next && !(next.col === nameCol && next.dir === 'asc') ? next : null
}
