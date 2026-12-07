// Purpose: 편집 표 바닥 — 편집 표 키 등록부(줄마다 키 조합 · 동작 · 표 갈래 · 판 글 열쇠). EditGrid 칸 키 처리가 이 표로 가른다.
// 줄 차례가 곧 가르는 차례다 — 한 사건은 그 모드(칸 · 편집기 · 끝 줄)에서 처음 맞는 줄 하나로 간다. 「하는 일」 글은 서버 껍데기 글 표
// (grid_drafts KEYS_TEXTS — 결정 4)의 `keyDo.<id>` 이고 이 파일은 글을 짓지 않는다. 로컬 편집 표(st.data_editor 짝)는 되돌리기 · 다시
// 실행이 없다(지금 glide — 12차 b28): 그 키는 「없음」 줄(noHistory)로 삼킨다. 「?」 같은 글자는 등록부에 없다 — 칸 편집기에 들어간다.
import { shortcutLetter } from './nav.ts'

/** 표 갈래 — 범용 편집 그리드 · 로컬 편집 표(st.data_editor 짝 — LocalBar). */
export type GridFlavor = 'generic' | 'local'
/** 키를 받는 자리 — 칸(편집기 닫힘) · 칸 편집기 · 로컬 표 끝 줄(줄 더하기 칸) · 표 도구 막대 찾기 칸. */
export type KeyMode = 'cell' | 'edit' | 'append' | 'find'

export interface KeyEventLike {
  key: string
  code?: string
  ctrlKey: boolean
  metaKey: boolean
  shiftKey: boolean
  altKey: boolean
}

/** 맞춤에 쓰는 지금 상태 — 편집기의 선택지 판이 열렸나(pick) · 편집기가 「입력」 모드인가(enter — 화살표가 확정 후 옮김). */
export interface KeyContext {
  pick?: boolean
  enter?: boolean
}

export interface GridKeyRow {
  /** 동작 id — EditGrid onKeyDown 의 `case '<id>':` 와 짝(그물 시험이 맞댄다). 판 글 열쇠는 `keyDo.<id>`. */
  id: string
  mode: KeyMode
  /** 판에 적는 조합 — aria-keyshortcuts 꼴(Control · Shift · Alt + 키 이름). */
  keys: readonly string[]
  flavors: readonly GridFlavor[]
  match: (event: KeyEventLike, context: KeyContext) => boolean
}

const BOTH: readonly GridFlavor[] = ['generic', 'local']
const GENERIC: readonly GridFlavor[] = ['generic']
const LOCAL: readonly GridFlavor[] = ['local']
const MOVE_KEYS: readonly string[] = ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'PageUp', 'PageDown', 'Home', 'End']

function ctrlOf(event: KeyEventLike): boolean {
  return event.ctrlKey || event.metaKey
}

/** Ctrl(⌘) 과 함께 친 단축키 글자 — 한글 자판도 자판 자리(code)로 읽는다(nav.shortcutLetter). Ctrl 이 없으면 빈 글. */
export function ctrlLetter(event: KeyEventLike): string {
  return ctrlOf(event) ? shortcutLetter(event.key, event.code ?? '') : ''
}

/**
 * 편집 표 키 등록부 — 모드마다 줄 차례가 가르는 차례다(지금 EditGrid onKeyDown 의 if 차례 그대로). 다시 실행 두 키(Ctrl+Y ·
 * Ctrl+Shift+Z)는 한 줄(grid-11).
 */
export const GRID_KEYS: readonly GridKeyRow[] = [
  // 칸 — 편집기가 닫힌 때.
  { id: 'find', mode: 'cell', keys: ['Control+F'], flavors: BOTH, match: (e) => ctrlLetter(e) === 'f' && !e.altKey && !e.shiftKey },
  { id: 'findNext', mode: 'cell', keys: ['F3', 'Shift+F3'], flavors: BOTH, match: (e) => e.key === 'F3' },
  { id: 'escape', mode: 'cell', keys: ['Escape'], flavors: BOTH, match: (e) => e.key === 'Escape' },
  { id: 'undo', mode: 'cell', keys: ['Control+Z'], flavors: GENERIC, match: (e) => ctrlLetter(e) === 'z' && !e.altKey && !e.shiftKey },
  {
    id: 'redo',
    mode: 'cell',
    keys: ['Control+Y', 'Control+Shift+Z'],
    flavors: GENERIC,
    match: (e) => !e.altKey && (ctrlLetter(e) === 'y' || (ctrlLetter(e) === 'z' && e.shiftKey)),
  },
  { id: 'noHistory', mode: 'cell', keys: ['Control+Z', 'Control+Y', 'Control+Shift+Z'], flavors: LOCAL, match: (e) => !e.altKey && (ctrlLetter(e) === 'z' || ctrlLetter(e) === 'y') },
  { id: 'selectAll', mode: 'cell', keys: ['Control+A'], flavors: BOTH, match: (e) => ctrlLetter(e) === 'a' },
  { id: 'fillDown', mode: 'cell', keys: ['Control+D'], flavors: BOTH, match: (e) => ctrlLetter(e) === 'd' },
  { id: 'fillRight', mode: 'cell', keys: ['Control+R'], flavors: BOTH, match: (e) => ctrlLetter(e) === 'r' },
  { id: 'cut', mode: 'cell', keys: ['Control+X'], flavors: BOTH, match: (e) => ctrlLetter(e) === 'x' && !e.altKey && !e.shiftKey },
  // 복사 · 붙여넣기는 막지 않고 지나간다(브라우저 copy · paste 사건이 맡는다).
  { id: 'clipboard', mode: 'cell', keys: ['Control+C', 'Control+V'], flavors: BOTH, match: (e) => ['c', 'v', 'x'].includes(ctrlLetter(e)) },
  { id: 'toggle', mode: 'cell', keys: ['Space'], flavors: BOTH, match: (e) => e.key === ' ' && !e.shiftKey && !ctrlOf(e) },
  { id: 'selectRow', mode: 'cell', keys: ['Shift+Space'], flavors: BOTH, match: (e) => e.key === ' ' && e.shiftKey },
  { id: 'selectCol', mode: 'cell', keys: ['Control+Space'], flavors: BOTH, match: (e) => e.key === ' ' && ctrlOf(e) },
  { id: 'tab', mode: 'cell', keys: ['Tab', 'Shift+Tab'], flavors: BOTH, match: (e) => e.key === 'Tab' },
  { id: 'edit', mode: 'cell', keys: ['Enter', 'F2'], flavors: BOTH, match: (e) => e.key === 'Enter' || e.key === 'F2' },
  { id: 'clear', mode: 'cell', keys: ['Delete'], flavors: BOTH, match: (e) => e.key === 'Delete' },
  { id: 'editEmpty', mode: 'cell', keys: ['Backspace'], flavors: BOTH, match: (e) => e.key === 'Backspace' },
  {
    id: 'move',
    mode: 'cell',
    keys: ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Shift+ArrowDown', 'Control+ArrowDown', 'PageUp', 'PageDown', 'Alt+PageDown', 'Home', 'End', 'Control+Home', 'Control+End'],
    flavors: BOTH,
    match: (e) => MOVE_KEYS.includes(e.key),
  },
  // 칸 편집기 — 열린 동안.
  { id: 'pickMove', mode: 'edit', keys: ['ArrowUp', 'ArrowDown'], flavors: BOTH, match: (e, ctx) => Boolean(ctx.pick) && (e.key === 'ArrowDown' || e.key === 'ArrowUp') },
  { id: 'commit', mode: 'edit', keys: ['Enter', 'Shift+Enter', 'Control+Enter'], flavors: BOTH, match: (e) => e.key === 'Enter' },
  { id: 'commitTab', mode: 'edit', keys: ['Tab', 'Shift+Tab'], flavors: BOTH, match: (e) => e.key === 'Tab' },
  { id: 'cancel', mode: 'edit', keys: ['Escape'], flavors: BOTH, match: (e) => e.key === 'Escape' },
  { id: 'commitMove', mode: 'edit', keys: ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'], flavors: BOTH, match: (e, ctx) => Boolean(ctx.enter) && e.key.startsWith('Arrow') && !e.shiftKey },
  // 로컬 표 끝 줄(줄 더하기 칸)을 고른 동안 — 그 밖의 칸 동작 키는 삼킨다(Tab · Ctrl+C · Ctrl+F 는 지나감).
  { id: 'appendAdd', mode: 'append', keys: ['Enter'], flavors: LOCAL, match: (e) => e.key === 'Enter' },
  { id: 'appendLeave', mode: 'append', keys: ['ArrowUp'], flavors: LOCAL, match: (e) => e.key === 'ArrowUp' },
  { id: 'appendMove', mode: 'append', keys: ['ArrowLeft', 'ArrowRight'], flavors: LOCAL, match: (e) => e.key === 'ArrowLeft' || e.key === 'ArrowRight' },
  { id: 'appendStay', mode: 'append', keys: ['ArrowDown'], flavors: LOCAL, match: (e) => e.key === 'ArrowDown' },
  {
    id: 'appendPass',
    mode: 'append',
    keys: ['Tab', 'Control+C', 'Control+F'],
    flavors: LOCAL,
    match: (e) => e.key === 'Tab' || ['c', 'f'].includes(ctrlLetter(e)) || ['Shift', 'Control', 'Alt', 'Meta'].includes(e.key),
  },
  // 표 도구 막대 찾기 칸 — 판에만 싣는다(찾기 칸 키 처리는 GridToolbar findKeyAction · EditGrid onFindKey).
  { id: 'findStep', mode: 'find', keys: ['Enter', 'Shift+Enter', 'F3'], flavors: GENERIC, match: (e) => e.key === 'Enter' || e.key === 'F3' },
  { id: 'findClear', mode: 'find', keys: ['Escape'], flavors: GENERIC, match: (e) => e.key === 'Escape' },
]

/** 그 모드 · 갈래에서 이 사건이 가는 줄 id — 없으면 null(지금 키 처리가 받지 않는 키 — 글자는 칸 편집기로). */
export function gridKeyAction(event: KeyEventLike, mode: KeyMode, flavor: GridFlavor, context: KeyContext = {}): string | null {
  for (const row of GRID_KEYS) {
    if (row.mode === mode && row.flavors.includes(flavor) && row.match(event, context)) return row.id
  }
  return null
}

/** 「단축키」 판 줄 — 그 갈래의 줄 모두(로컬 갈래 몫 — 끝 줄 · 「없음」 줄은 범용 갈래에 없다). 판은 범용 편집 그리드 막대에만 선다. */
export function panelRows(flavor: GridFlavor): GridKeyRow[] {
  return GRID_KEYS.filter((row) => row.flavors.includes(flavor))
}

/** 조합 글 — 'Control+Shift+Z' → 'Ctrl+Shift+Z', 'ArrowDown' → '↓'(판에 보이는 꼴). */
export function keyLabel(combo: string): string {
  const names: Record<string, string> = { Control: 'Ctrl', Escape: 'Esc', ArrowUp: '↑', ArrowDown: '↓', ArrowLeft: '←', ArrowRight: '→', Delete: 'Delete', Backspace: 'Backspace' }
  return combo
    .split('+')
    .map((part) => names[part] ?? part)
    .join('+')
}
