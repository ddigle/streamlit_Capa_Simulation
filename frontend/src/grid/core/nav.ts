// Purpose: 편집 표 바닥 — 키 → 옮겨 갈 칸.
// 지금 범용 그리드 eg_pure.js `<eg-nav>` 와 쌍둥이(공용 사례 파일로 맞댄다). 보기 좌표다.
// 표 밖으로는 나가지 않는다.

export interface Cell {
  r: number
  c: number
}

export interface Mods {
  ctrl?: boolean
  alt?: boolean
  shift?: boolean
}

export type BlankTest = (r: number, c: number) => boolean

export function clampNum(value: number, low: number, high: number): number {
  return Math.min(Math.max(value, low), high)
}

const STEPS: Readonly<Record<string, readonly [number, number]>> = {
  ArrowUp: [-1, 0],
  ArrowDown: [1, 0],
  ArrowLeft: [0, -1],
  ArrowRight: [0, 1],
}

/** 키 → 옮겨 갈 칸. 모르는 키면 null. page 는 보이는 줄 수, pageCols 는 보이는 칸 수, isBlank 는 Ctrl+화살표(덩어리 끝)가 쓴다. */
export function moveCell(
  pos: Cell,
  key: string,
  mods: Mods | null | undefined,
  rows: number,
  cols: number,
  page: number,
  pageCols: number,
  isBlank?: BlankTest | null,
): Cell | null {
  if (rows <= 0 || cols <= 0) return null
  const ctrl = Boolean(mods && mods.ctrl)
  const alt = Boolean(mods && mods.alt)
  let r = pos.r
  let c = pos.c
  const step = STEPS[key]
  if (step) {
    const [dr, dc] = step
    if (ctrl) return blockEdge(pos, dr, dc, rows, cols, isBlank || (() => false))
    r += dr
    c += dc
  } else if (key === 'PageUp' || key === 'PageDown') {
    const sign = key === 'PageUp' ? -1 : 1
    if (alt) c += sign * Math.max(pageCols || 1, 1)
    else r += sign * Math.max(page || 1, 1)
  } else if (key === 'Home') {
    c = 0
    if (ctrl) r = 0
  } else if (key === 'End') {
    c = cols - 1
    if (ctrl) r = rows - 1
  } else return null
  return { r: clampNum(r, 0, rows - 1), c: clampNum(c, 0, cols - 1) }
}

/** 엑셀 Ctrl+화살표 — 지금 칸과 다음 칸이 다 차 있으면 그 덩어리 끝, 아니면 다음으로 찬 칸(없으면 표 끝). */
export function blockEdge(pos: Cell, dr: number, dc: number, rows: number, cols: number, isBlank: BlankTest): Cell {
  const inside = (r: number, c: number) => r >= 0 && r < rows && c >= 0 && c < cols
  let r = pos.r
  let c = pos.c
  if (!inside(r + dr, c + dc)) return { r, c }
  if (!isBlank(r, c) && !isBlank(r + dr, c + dc)) {
    while (inside(r + dr, c + dc) && !isBlank(r + dr, c + dc)) {
      r += dr
      c += dc
    }
    return { r, c }
  }
  r += dr
  c += dc
  while (inside(r + dr, c + dc) && isBlank(r, c)) {
    r += dr
    c += dc
  }
  return { r, c }
}

/** Tab — 오른쪽(Shift 면 왼쪽) 칸. 줄 끝 · 첫 칸이면 null(표 밖으로 초점이 나간다). */
export function tabMove(pos: Cell, back: boolean, cols: number): Cell | null {
  const c = pos.c + (back ? -1 : 1)
  return c < 0 || c >= cols ? null : { r: pos.r, c }
}

/**
 * 단축키 글자(소문자 라틴) — key 가 라틴 글자면 그 글자, 아니면 자판 자리(code 'KeyZ' → 'z'). 한글 자판의 Ctrl 조합은
 * key 가 「ㅋ」 로 오므로 편집 표 키 등록부의 Ctrl 글자 줄(keys.ts GRID_KEYS — 글자 목록은 ctrlLetters())은 모두 이 한 길을 탄다. 글자 키가 아니면 빈 글.
 */
export function shortcutLetter(key: unknown, code: unknown): string {
  const text = String(key === null || key === undefined ? '' : key)
  if (/^[a-z]$/i.test(text)) return text.toLowerCase()
  const match = /^Key([A-Z])$/.exec(String(code === null || code === undefined ? '' : code))
  return match?.[1] ? match[1].toLowerCase() : ''
}
