// Purpose: 새 화면이 짓는 CSV 칸 글의 Excel 수식 막기 — services/excel_csv.py 의 글 칸 규칙(`guard_formula_text`)과 쌍둥이다(사례
// tests/fixtures/excel_csv_cases.json 을 두 쪽 시험이 함께 읽는다). 되올릴 때 벗기기는 서버 입구(붙여넣기 · 파일)의 몫이다.

const FORMULA_START = ['=', '+', '@']
// `-` 뒤가 그냥 수(-5 · -0.3 · -.5 · -1e3)면 Excel 이 수로 읽는다. `-1+2` 처럼 수 뒤에 글이 더 있으면 수식이다.
const PLAIN_NEGATIVE = /^-(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?$/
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

/** CSV 한 칸 — 빈 값은 빈칸, 글 값은 수식 꼴 막기(`guardFormulaText`), 쉼표 · 큰따옴표 · 줄바꿈이 든 칸은 큰따옴표로 싸고 안 큰따옴표는 둘로. */
export function csvField(value: unknown): string {
  if (value === null || value === undefined) return ''
  const text = typeof value === 'string' ? guardFormulaText(value) : String(value)
  return QUOTED.test(text) ? `"${text.replace(/"/g, '""')}"` : text
}
