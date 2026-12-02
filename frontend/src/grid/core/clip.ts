// Purpose: 편집 표 바닥 — 엑셀 호환 TSV 쓰기 · 읽기와 기준 칸 붙여넣기.
// 지금 범용 그리드 eg_select.js `<eg-clip>` · 설비 마스터 grid.js `<grid-paste>` 와
// 쌍둥이 — 두 읽기는 CR 처리 옵션 하나로 바닥에서 하나다(두 사례 묶음을 다 통과).

export type Matrix = string[][]

/** 엑셀 따옴표 칸 — 탭 · 줄바꿈 · 따옴표가 있으면 감싸고 안의 따옴표를 겹친다. */
export function quoteCell(value: unknown): string {
  const text = value === null || value === undefined ? '' : String(value)
  return /[\t\r\n"]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text
}

/** 칸 판 → TSV(줄 사이 CRLF). 마지막 줄이 빈 글이면 끝 CRLF 를 하나 더 붙인다(붙여넣기가 끝 줄바꿈 하나를 뗀다). */
export function toTsv(matrix: readonly (readonly unknown[])[]): string {
  const lines = matrix.map((line) => line.map(quoteCell).join('\t'))
  const text = lines.join('\r\n')
  return lines.length && lines[lines.length - 1] === '' ? text + '\r\n' : text
}

/** `start` 의 `"` 로 연 칸 — 값과 닫는 따옴표 다음 자리. 따옴표 칸이 아니면 null. */
function quotedAt(body: string, start: number): { value: string; end: number } | null {
  let value = ''
  for (let at = start + 1; at < body.length; at += 1) {
    if (body[at] !== '"') value += body[at]
    else if (body[at + 1] === '"') {
      value += '"'
      at += 1
    } else {
      const next = at + 1
      return next === body.length || body[next] === '\t' || body[next] === '\n' ? { value, end: next } : null
    }
  }
  return null
}

/**
 * 붙인 글 → 칸 판. `cr` 이 'newline' 이면 CRLF · CR 을 줄바꿈으로(범용 그리드), 'drop' 이면 CR 을 버린다(설비 마스터). 끝 줄바꿈
 * 하나는 뗀다. `"` 로 시작해 `"` + 탭 · 줄바꿈 · 끝으로 닫히는 칸은 엑셀 따옴표 칸이고, 닫히지 않으면 글자 그대로다.
 */
export function readClipboard(text: unknown, cr: 'newline' | 'drop'): Matrix {
  const raw = String(text === null || text === undefined ? '' : text)
  const body = (cr === 'newline' ? raw.replace(/\r\n?/g, '\n') : raw.replace(/\r/g, '')).replace(/\n$/, '')
  const rows: Matrix = [[]]
  let at = 0
  for (;;) {
    const quoted = body[at] === '"' ? quotedAt(body, at) : null
    let end = at
    if (quoted) end = quoted.end
    else while (end < body.length && body[end] !== '\t' && body[end] !== '\n') end += 1
    rows[rows.length - 1]!.push(quoted ? quoted.value : body.slice(at, end))
    if (end >= body.length) return rows
    if (body[end] === '\n') rows.push([])
    at = end + 1
  }
}

/** 범용 그리드 읽기 — 늘 한 줄 한 칸 이상. */
export function parseClipboard(text: unknown): Matrix {
  return readClipboard(text, 'newline')
}

export interface AnchorPlan {
  r0: number
  r1: number
  c0: number
  c1: number
  values: (string | null)[][]
  cells: number
  clipped: number
  skipped: number
  span: { r0: number; r1: number; c0: number; c1: number }
}

/**
 * 기준 칸(보기 좌표 r0, c0)부터 덩어리를 그대로 편다. 표 끝을 넘은 칸은 버리고(clipped), 분류 칸(c < keyCount)에 걸린 칸은
 * 건너뛴다(skipped). values 의 null 은 덩어리가 모자라 그 칸을 그대로 둔다.
 */
export function pasteAtAnchor(r0: number, c0: number, matrix: readonly (readonly string[])[], rows: number, cols: number, keyCount: number): AnchorPlan {
  const width = matrix.reduce((most, line) => Math.max(most, line.length), 0)
  const r1 = Math.min(r0 + matrix.length, rows) - 1
  const cEnd = Math.min(c0 + width, cols) - 1
  const v0 = Math.max(c0, keyCount)
  let clipped = 0
  let skipped = 0
  let cells = 0
  const values: (string | null)[][] = []
  matrix.forEach((line, i) => {
    const r = r0 + i
    line.forEach((_value, j) => {
      const c = c0 + j
      if (r >= rows || c >= cols) clipped += 1
      else if (c < keyCount) skipped += 1
      else cells += 1
    })
    if (r > r1 || v0 > cEnd) return
    const out: (string | null)[] = []
    for (let c = v0; c <= cEnd; c += 1) {
      const value = line[c - c0]
      out.push(value === undefined ? null : value)
    }
    values.push(out)
  })
  return { r0, r1, c0: v0, c1: cEnd, values, cells, clipped, skipped, span: { r0, r1, c0, c1: cEnd } }
}
