// Purpose: 설비 마스터 표 규칙 — 설비명 찾기(낱말 하나면 부분 일치, 여럿이면 낱말마다 같음 또는 앞부분).
// 지금 grid.js `<grid-match>` 와 쌍둥이(공용 사례 파일로 맞댄다).

export function splitNames(text: unknown): string[] {
  return String(text || '')
    .split(/[,;\s]+/)
    .map((token) => token.trim())
    .filter(Boolean)
}

export function isNameList(text: unknown): boolean {
  return splitNames(text).length > 1 || /[,;\n\t]/.test(String(text || '').trim())
}

export function matchNames(text: unknown, names: readonly unknown[]): { found: number[]; missing: string[]; list: boolean } {
  const tokens = splitNames(text)
  const found: number[] = []
  const missing: string[] = []
  const lower = names.map((name) => String(name).toLowerCase())
  if (!tokens.length) return { found, missing, list: false }
  if (!isNameList(text)) {
    const needle = (tokens[0] as string).toLowerCase()
    lower.forEach((name, index) => {
      if (name.includes(needle)) found.push(index)
    })
    if (!found.length) missing.push(tokens[0] as string)
    return { found, missing, list: false }
  }
  const seen = new Set<number>()
  for (const token of tokens) {
    const needle = token.toLowerCase()
    let hit = false
    lower.forEach((name, index) => {
      if (name === needle || name.startsWith(needle)) {
        hit = true
        if (!seen.has(index)) {
          seen.add(index)
          found.push(index)
        }
      }
    })
    if (!hit) missing.push(token)
  }
  return { found, missing, list: true }
}
