// Purpose: 설비 마스터 불러오기 줄의 순수 셈 — 지금 equipment_master_grid_assets/grid.js 의 <grid-match> · <grid-codes> · 잠금 글 · 줄 꼴(loaderFit)을 그대로 옮겼다.
// 설비명 · 공정 · 조건을 행 id 로 푸는 것은 지금처럼 브라우저 몫이고 서버는 편집본에 있는
// id 만 받는다(equipment_loader.load).
import type { LoaderPayload } from './masterTypes.ts'

// 불러오기 조건 칸 — 파이썬 `equipment_grid.encode_codes` 와 같은 64자 고정 폭 번호.
const CODE_ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_'
// 찾기 칸 한 줄에 입력 칸 180 · 테 · 여백 · 돋보기 · 「불러오기」 가 드는 폭(지금 SEARCH_LINE_PX).
export const SEARCH_LINE_PX = 300
// 줄 끝 메뉴 「엑셀·CSV」 가 비우는 자리 — 메뉴 폭 101 + 간격 8(지금 TOOLS_MENU_WIDTH_PX + TOOLS_MENU_GAP_PX).
export const TOOLS_RESERVE_PX = 109
// 못 찾은 설비명 · 결과 글 머리의 상한(지금 브라우저 · 서버 같은 값).
export const MISSING_LIMIT = 50
// 조건별 팝오버의 조건 줄 상한.
export const CONDITION_LIMIT = 4
export const BLANK_LABEL = '(빈칸)'

export type LoaderModel = {
  names: string[]
  ids: string[]
  columns: string[]
  values: string[][]
  codes: number[][]
}

export type Pick = { col: number; text: string | null }
export type Resolved = { col: number; value: number | null }

export function decodeCodes(text: string, width: number | undefined): number[] {
  const codes: number[] = []
  const size = Math.max(width || 1, 1)
  for (let at = 0; at + size <= text.length; at += size) {
    let code = 0
    for (let k = 0; k < size; k += 1) code = code * CODE_ALPHABET.length + CODE_ALPHABET.indexOf(text[at + k] ?? '0')
    codes.push(code)
  }
  return codes
}

/** 불러오기 재료 → 설비명 · 행 id(자리마다 — `s:` + 설비명이 아닌 자리만 `ids` 에 실려 온다) · 조건 칸 값 번호. */
export function loaderModel(data: LoaderPayload | null): LoaderModel {
  const names = (data?.names ?? []).map(String)
  const sparse = data?.ids ?? {}
  const ids = names.map((name, index) => sparse[String(index)] ?? `s:${name}`)
  const conds = data?.conditions ?? { columns: [], values: [], codes: [], widths: [] }
  return {
    names,
    ids,
    columns: conds.columns,
    values: conds.values,
    codes: conds.codes.map((text, k) => decodeCodes(String(text), conds.widths[k])),
  }
}

// 설비명 찾기 — 낱말 하나면 대소문자 무시 부분 일치, 여럿(쉼표 · 세미콜론 · 공백 · 탭 · 줄바꿈)이면 낱말마다 같음 또는 앞부분 일치.
export function splitNames(text: string): string[] {
  return String(text || '')
    .split(/[,;\s]+/)
    .map((token) => token.trim())
    .filter(Boolean)
}

export function isNameList(text: string): boolean {
  return splitNames(text).length > 1 || /[,;\n\t]/.test(String(text || '').trim())
}

export function matchNames(text: string, names: readonly string[]): { found: number[]; missing: string[]; list: boolean } {
  const tokens = splitNames(text)
  const found: number[] = []
  const missing: string[] = []
  const lower = names.map((name) => String(name).toLowerCase())
  if (!tokens.length) return { found, missing, list: false }
  if (!isNameList(text)) {
    const needle = (tokens[0] ?? '').toLowerCase()
    lower.forEach((name, index) => {
      if (name.includes(needle)) found.push(index)
    })
    if (!found.length) missing.push(tokens[0] ?? '')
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

/** 조건 여럿(칸 번호 · 값 번호)을 모두 맞는 줄 자리. 값 번호가 null 인 조건은 건너뛴다. */
export function matchConditions(columns: readonly number[][], picks: readonly Resolved[], count: number): number[] {
  const found: number[] = []
  for (let row = 0; row < count; row += 1) {
    if (picks.every((pick) => pick.value === null || columns[pick.col]?.[row] === pick.value)) found.push(row)
  }
  return found
}

/** 조건이 기억한 값 글을 이 회차 값 번호로 푼다 — 값 목록이 다시 지어져 번호가 밀려도 같은 값을 가리킨다(사라졌으면 null). */
export function resolvePicks(picks: readonly Pick[], values: readonly string[][]): Resolved[] {
  return picks.map((pick) => {
    if (typeof pick.text !== 'string') return { col: pick.col, value: null }
    const code = (values[pick.col] ?? []).indexOf(pick.text)
    return { col: pick.col, value: code < 0 ? null : code }
  })
}

/** 행 하나의 「공정소분류 · 동 층」(찾기 칸 제안 줄의 옅은 글). */
export function describeIndex(model: LoaderModel, index: number): string {
  const value = (name: string) => {
    const k = model.columns.indexOf(name)
    if (k < 0) return ''
    return model.values[k]?.[model.codes[k]?.[index] ?? -1] ?? ''
  }
  return [value('공정소분류'), `${value('동')} ${value('층')}`.trim()].filter(Boolean).join(' · ')
}

/** 그 공정(공정소분류 글 — 「(빈칸)」 은 빈 값)의 행 자리. */
export function processRows(model: LoaderModel, label: string): number[] {
  const k = model.columns.indexOf('공정소분류')
  const value = label === BLANK_LABEL ? '' : label
  const code = k < 0 ? -1 : (model.values[k] ?? []).indexOf(value)
  return code < 0 ? [] : matchConditions(model.codes, [{ col: k, value: code }], model.names.length)
}

// 잠긴 단추의 까닭 — 빈 글이면 켠다(지금 searchLockText · conditionLockText · loadAllLockText).
export function searchLockText(query: string): string {
  return String(query || '').trim() ? '' : '설비명을 치면 누를 수 있습니다'
}

export function conditionLockText(picked: number, rows: number): string {
  if (rows) return ''
  return picked ? '조건에 맞는 호기가 없습니다' : '조건을 고르면 누를 수 있습니다'
}

export function loadAllLockText(shown: number, total: number): string {
  return total && shown >= total ? '전체를 불러왔습니다' : ''
}

/** 왼쪽 칸 폭으로 고르는 불러오기 줄 꼴 — 메뉴 자리까지 한 줄에 못 들면 stack(메뉴가 제 줄), 찾기 칸 혼자도 못 들면 tight. */
export function loaderFit(width: number, reserve: number): '' | 'stack' | 'tight' {
  if (width < SEARCH_LINE_PX) return 'tight'
  return width < SEARCH_LINE_PX + reserve ? 'stack' : ''
}

/** 결과 알림 머리 글 — 조건별(지금 「조건 「동 C1 · Qual상태 계획」」). */
export function conditionLabel(model: LoaderModel, picked: readonly Resolved[]): string {
  const words = picked.map((pick) => `${model.columns[pick.col] ?? ''} ${(pick.value === null ? '' : model.values[pick.col]?.[pick.value]) || BLANK_LABEL}`)
  return `조건 「${words.join(' · ')}」`
}
