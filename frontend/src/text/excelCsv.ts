// Purpose: 새 화면이 짓는 CSV 칸 글의 Excel 수식 막기와 표에 바로 붙인 글의 벗기기 — services/excel_csv.py 의 글 칸 규칙(`guard_formula_text` ·
// `strip_excel_text_guard`)과 쌍둥이다(사례 tests/fixtures/excel_csv_cases.json 을 두 쪽 시험이 함께 읽는다). 붙여넣기 칸 · 파일은 서버 입구가 벗긴다.
// 표에 바로 붙이기는 두 길이다 — 칸 판(`stripPasted`)과 열린 칸 편집 입력(`pasteWholeCell`). 상세 판 · 새 호기 창의 글 칸은 표가 아니라 벗기지 않는다.
import type { ClipboardEvent } from 'react'

const FORMULA_START = ['=', '+', '@']
// `-` 뒤가 그냥 수(-5 · -.5 · -1e3 · -1,234 · -3.2%)면 Excel 이 수로 읽는다. `-1+2` 처럼 수 뒤에 글이 더 있으면 수식이다.
const PLAIN_NEGATIVE = /^-(?:(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?%?$/
// `-` 만으로 된 글(빈 값 표지 「-」 · 구분 줄)은 수식이 되지 않는다.
const DASHES = /^-+$/
const QUOTED = /[",\r\n]/

/** Excel 이 수식으로 읽을 글인가 — `=` · `+` · `@` 나 수가 아닌 `-` 로 시작(`-` 만으로 된 글은 뺀다). */
export function formulaLike(text: string): boolean {
  if (FORMULA_START.some((lead) => text.startsWith(lead))) return true
  return text.startsWith('-') && !PLAIN_NEGATIVE.test(text) && !DASHES.test(text)
}

/** 글 칸 — 수식 꼴 글(앞에 `'` 가 이어져도)만 앞에 `'` 하나를 붙인다. 되올릴 때 `'` 하나만 떼면 원래 글이다. */
export function guardFormulaText(text: string): string {
  return formulaLike(text.replace(/^'+/, '')) ? `'${text}` : text
}

/** 한 겹만 벗긴다 — `'` 접두를 먼저 보고, 아니면 글 통째가 `="…"` 인 껍데기. 씌우지 않은 글은 그대로. */
export function stripExcelTextGuard(text: string): string {
  if (text.startsWith("'") && formulaLike(text.replace(/^'+/, ''))) return text.slice(1)
  return /^="([\s\S]*)"$/.exec(text)?.[1] ?? text
}

/** 표에 바로 붙인 칸 판 — 내려받은 CSV 를 Excel 로 열어 복사한 글의 지킴을 칸마다 한 겹 벗긴다(붙이는 자리마다 한 번). */
export function stripPasted(matrix: readonly (readonly string[])[]): string[][] {
  return matrix.map((line) => line.map(stripExcelTextGuard))
}

/** 열린 칸 편집 입력에 한 칸을 붙일 때 — 칸 글 전체를 갈아 끼우는 붙여넣기(빈 칸이거나 모두 고름)면 지킴을 한 겹 벗긴 글을 넣는다. 벗길 것이 없거나
 *  글 가운데에 끼우는 붙여넣기 · 여러 칸(탭 · 줄바꿈)은 브라우저 기본 그대로 둔다. 되돌리기(Ctrl+Z)가 서게 브라우저의 글 넣기를 먼저 쓴다. */
export function pasteWholeCell(event: ClipboardEvent<HTMLInputElement | HTMLTextAreaElement>): void {
  const field = event.currentTarget
  if (field.selectionStart !== 0 || field.selectionEnd !== field.value.length) return
  const pasted = event.clipboardData.getData('text/plain').replace(/\r?\n$/, '')
  const text = stripExcelTextGuard(pasted)
  if (text === pasted || /[\t\r\n]/.test(pasted)) return
  event.preventDefault()
  if (document.execCommand?.('insertText', false, text)) return
  field.setRangeText(text, 0, field.value.length, 'end')
  field.dispatchEvent(new Event('input', { bubbles: true }))
}

/** CSV 한 칸 — 빈 값은 빈칸, 글 값은 수식 꼴 막기(`guardFormulaText`), 쉼표 · 큰따옴표 · 줄바꿈이 든 칸은 큰따옴표로 싸고 안 큰따옴표는 둘로. */
export function csvField(value: unknown): string {
  if (value === null || value === undefined) return ''
  const text = typeof value === 'string' ? guardFormulaText(value) : String(value)
  return QUOTED.test(text) ? `"${text.replace(/"/g, '""')}"` : text
}
