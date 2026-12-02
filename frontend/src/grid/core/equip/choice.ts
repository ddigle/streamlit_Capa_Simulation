// Purpose: 설비 마스터 표 규칙 — 고르는 칸의 선택지(층 칸은 그 줄의 동으로 좁힘 · 지금 값은 늘 남김).
// 지금 grid.js `<grid-choice>` 와 쌍둥이(공용 사례 파일로 맞댄다).

export interface ChoiceColumn {
  name?: string
  options?: readonly string[]
  optionsBy?: Readonly<Record<string, Readonly<Record<string, readonly string[]>>>>
  blank?: boolean
}

export function choiceOptions(
  columns: readonly (ChoiceColumn | null)[],
  column: ChoiceColumn,
  valueAt: (k: number) => unknown,
  current: string,
): string[] {
  let options: readonly string[] = column.options || []
  const by = column.optionsBy || {}
  for (const name of Object.keys(by)) {
    const k = columns.findIndex((item) => item && item.name === name)
    const key = k < 0 ? '' : String(valueAt(k) || '').trim()
    const table = by[name] || {}
    if (!key || !Object.hasOwn(table, key)) continue
    const allowed = new Set(table[key] || [])
    options = options.filter((option) => allowed.has(option) || option === current)
  }
  return options.concat(column.blank ? [''] : [])
}
