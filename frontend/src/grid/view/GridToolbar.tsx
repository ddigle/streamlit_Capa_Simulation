// Purpose: 편집 표 바닥 — 표 도구 막대 · 적용 전 변경 서랍 · 칸 폭 장치.
// 지금 범용 그리드 eg_toolbar.js 와 같은 차례 · 같은 글이다:
// [찾기 칸 ▲ ▼ 찾은 수] | [되돌리기] [다시 실행] | [칸 폭 맞춤] [틀린 값 모두 표시 — 범위 밖 칸 목록을 실은 표만] [적용 전 (n)] [단축키] [전체 화면]. 글은 서버 글 표(edit_grid_texts.texts —
// 결정 4)에서 읽고 브라우저는 `{n}` 같은 칸만 채운다. 그림 단추는 Material Symbols 글자(지금 TB_GLYPH)이고 이름은 풍선 · aria-label 이다.
// 순수 셈(찾기 · 변경 목록 · 폭)은 core/ 의 쌍둥이 모듈(search · changes · width)이 맡는다. 「단축키」 단추는 막대가 여는 판 한 곳에
// 키 등록부(core/keys)의 범용 갈래 줄을 「키 · 하는 일」 로 싣는다(UI-INP-02 — 하는 일 글은 서버 KEYS_TEXTS).
import { useCallback, useId, useMemo, useRef, useState, type KeyboardEvent as ReactKeyboardEvent, type MouseEvent as ReactMouseEvent, type RefObject } from 'react'
import { usePopoverDismiss } from '../../ui/modal.ts'
import type { ChangeEntry } from '../core/changes.ts'
import { formatValue, type CellValue } from '../core/format.ts'
import { keyLabel, panelRows } from '../core/keys.ts'
import { defaultWidths } from '../core/layout.ts'
import { shortcutLetter } from '../core/nav.ts'
import { fitWidth, readWidths, widthNames, widthStoreKey, writeWidths, type Measure, type WidthStorage } from '../core/width.ts'
import type { GridCard, GridStore, GridTexts } from '../model/store.ts'
import { shortRowName } from './rowName.ts'

// 지금 eg_toolbar.js 상수 그대로.
export const FIT_LOW = 40
export const FIT_HIGH = 160
export const DRAG_LOW = 40
export const DRAG_HIGH = 480
const CELL_PAD = 16
const HEAD_PAD = 30
export const FIND_MS = 120
export const CHANGES_LIMIT = 500
const GLYPH = { undo: 'undo', redo: 'redo', fit: 'fit_width', out: 'rule', keys: 'keyboard', full: 'fullscreen', fullExit: 'fullscreen_exit' } as const
// 값이 글인 형식 — 폭을 잴 때 수 칸 규칙(가장 긴 글보다 두 글자 넘게 짧은 글은 재지 않음)을 쓰지 않는다.
const TEXT_KINDS: readonly string[] = ['text', 'suggest']

export function tbText(texts: GridTexts | null, name: string, fallback: string): string {
  const value = texts ? texts[name] : undefined
  return typeof value === 'string' ? value : fallback
}

export function tbFill(text: string, vars: Record<string, string | number>): string {
  return text.replace(/\{(\w+)\}/g, (whole, name: string) => (Object.hasOwn(vars, name) ? String(vars[name]) : whole))
}

export function tbNumber(n: number): string {
  return Number(n).toLocaleString('ko-KR')
}

function storage(): WidthStorage | null {
  try {
    return window.localStorage
  } catch {
    return null
  }
}

let shared: Measure | null = null

/** 글 폭 재기 — 칸 13px · 머리 굵게 12px(지금 tbMeasurer — 본문 글꼴). 캔버스를 못 쓰는 자리(jsdom 흉내)는 글자 수로 어림한다. 한 번 지어 함께 쓴다. */
function measurer(): Measure {
  shared ??= makeMeasure()
  return shared
}

function makeMeasure(): Measure {
  const fallback: Measure = (text, head) => text.length * (head ? 7.5 : 7)
  if (typeof document === 'undefined' || (typeof navigator !== 'undefined' && navigator.userAgent.includes('jsdom'))) return fallback
  const canvas = document.createElement('canvas')
  const context = typeof canvas.getContext === 'function' ? canvas.getContext('2d') : null
  if (!context) return fallback
  // 표 글꼴 — 편집 표 뿌리(.cg-root)가 쓰는 한글 글꼴 토큰(지금 eg_toolbar.js 는 그리드 뿌리의 글꼴로 잰다). 바탕 글꼴
  // (--st-font)은 표 글꼴과 달라 그것으로 재면 칸이 좁게 맞춰진다.
  const root = typeof getComputedStyle === 'function' ? getComputedStyle(document.documentElement) : null
  const family =
    root?.getPropertyValue('--capa-font-family').trim() ||
    (typeof getComputedStyle === 'function' && document.body ? getComputedStyle(document.body).fontFamily : '') ||
    'sans-serif'
  const fonts = ['13px ' + family, '700 12px ' + family]
  let current = ''
  return (text, head) => {
    const font = fonts[head ? 1 : 0] as string
    if (font !== current) {
      context.font = font
      current = font
    }
    return context.measureText(text).width
  }
}

function headName(store: GridStore, c: number): string {
  if (c < store.keyCount) return store.shell.keyCols[c]?.label ?? store.shell.keyCols[c]?.name ?? ''
  return store.shell.valueLabels?.[c - store.keyCount] ?? store.colName(c - store.keyCount)
}

/** 한 칸을 글에 맞춘 폭 — 그 칸의 모든 줄(초안까지 든 보이는 글)과 머리. */
function fitColumn(store: GridStore, c: number, measure: Measure): number {
  const texts: string[] = []
  for (let r = 0; r < store.rows; r += 1) texts.push(store.displayText(r, c))
  // 값 칸은 수 규칙으로 잰다(지금 tbFitColumns 의 `!isKey`) — 글 형식 칸만 모든 글을 잰다.
  const numeric = c >= store.keyCount && !TEXT_KINDS.includes(store.fmtOf(c - store.keyCount).kind)
  return fitWidth(texts, measure, headName(store, c), CELL_PAD, HEAD_PAD, FIT_LOW, FIT_HIGH, numeric)
}

export interface ColumnWidths {
  widths: number[]
  /** 모든 칸을 글에 맞춰 저장한다(「칸 폭 맞춤」) — 맞춘 칸 수(지금 fitDone 의 n). */
  fitAll: () => number
  /** 한 칸을 글에 맞춰 저장한다(머리 경계 두 번 누름) — 그 폭. */
  fitOne: (c: number) => number
  /** 끌어 바꾼 폭 — save 면 저장한다(끌기를 놓을 때). */
  setOne: (c: number, width: number, save: boolean) => void
}

/**
 * 칸 폭 — 도구 막대가 없으면 고정 폭(지금 그대로). 막대가 있으면 지금 그리드처럼: 표마다 브라우저에 저장한 폭이 있으면 그것, 없으면 새 표마다
 * 초안까지 든 글에 맞춘다(저장하지 않는다). 「칸 폭 맞춤」 · 끌기 · 두 번 누름은 저장한다.
 */
export function useColumnWidths(store: GridStore, enabled: boolean, keyWidth: number, valueWidth: number, host: string): ColumnWidths {
  const base = useMemo(() => defaultWidths(store.shell.keyCols, store.valueCount, keyWidth, valueWidth), [store, keyWidth, valueWidth])
  const names = useMemo(() => widthNames(store.shell.keyCols, store.shell.valueCols), [store])
  const key = widthStoreKey(host, store.shell.table)
  // 저장 폭 · 처음 맞춤은 표(저장소)마다 한 번 — 칸을 고칠 때마다 폭이 튀지 않게.
  const initial = useMemo(() => {
    if (!enabled) return base
    const saved = readWidths(storage(), key, names, base, DRAG_LOW, DRAG_HIGH)
    if (saved) return saved
    const m = measurer()
    return base.map((_width, c) => fitColumn(store, c, m))
  }, [enabled, base, key, names, store])
  const [own, setOwn] = useState<{ for: number[]; widths: number[] } | null>(null)
  const widths = own && own.for === initial ? own.widths : initial

  const commit = useCallback(
    (next: number[], save: boolean) => {
      setOwn({ for: initial, widths: next })
      if (save) writeWidths(storage(), key, names, next)
    },
    [initial, key, names],
  )
  const fitAll = useCallback(() => {
    const m = measurer()
    const next = widths.map((_width, c) => fitColumn(store, c, m))
    commit(next, true)
    return next.length
  }, [widths, store, commit])
  const fitOne = useCallback(
    (c: number) => {
      const next = widths.slice()
      next[c] = fitColumn(store, c, measurer())
      commit(next, true)
      return next[c] as number
    },
    [widths, store, commit],
  )
  const setOne = useCallback(
    (c: number, width: number, save: boolean) => {
      const next = widths.slice()
      next[c] = width
      commit(next, save)
    },
    [widths, commit],
  )
  return { widths, fitAll, fitOne, setOne }
}

export interface ToolbarProps {
  texts: GridTexts | null
  title: string
  query: string
  findCount: string
  undoOn: boolean
  redoOn: boolean
  cells: number
  drawerOpen: boolean
  full: boolean
  findInput: RefObject<HTMLInputElement | null>
  onQuery: (text: string) => void
  onFindKey: (event: ReactKeyboardEvent<HTMLInputElement>) => void
  onFindStep: (dir: number, event: ReactMouseEvent) => void
  onHistory: (name: 'undo' | 'redo', event: ReactMouseEvent) => void
  onFit: (event: ReactMouseEvent) => void
  onChanges: (event: ReactMouseEvent) => void
  onFull: () => void
  /** 「틀린 값 모두 표시」 켬 상태 — null 이면 단추 없음(범위 밖 칸 목록을 싣지 않는 표 — grid-14). */
  showOut?: boolean | null
  onShowOut?: (event: ReactMouseEvent) => void
}

/** 도구 막대 한 줄 — 지금 tbInit 의 차례 그대로. */
export function GridToolbar(props: ToolbarProps) {
  const { texts, title, query, findCount, undoOn, redoOn, cells, drawerOpen, full, findInput, onQuery, onFindKey, onFindStep, onHistory, onFit, onChanges, onFull } = props
  const t = (name: string, fallback: string) => tbText(texts, name, fallback)
  const fullName = full ? t('fullExit', '전체 화면 닫기 (Esc)') : t('full', '전체 화면')
  return (
    // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
    <div className="cg-toolbar" role="toolbar" aria-label={t('toolbar', `${title} 표 도구`)} data-testid="cg-toolbar">
      <div className={query ? 'cg-tb-find has-q' : 'cg-tb-find'}>
        <input
          ref={findInput}
          className="cg-tb-q"
          type="text"
          autoComplete="off"
          spellCheck={false}
          placeholder={t('find', '찾기')}
          aria-label={t('findHint', '표에서 찾기 (Ctrl+F)')}
          aria-keyshortcuts="Control+F"
          value={query}
          onChange={(event) => onQuery(event.target.value)}
          onKeyDown={onFindKey}
        />
        <button type="button" className="cg-tb-btn cg-tb-icon" aria-label={t('findPrev', '이전 일치 (Shift+Enter)')} title={t('findPrev', '이전 일치 (Shift+Enter)')} onClick={(event) => onFindStep(-1, event)}>
          ▲
        </button>
        <button type="button" className="cg-tb-btn cg-tb-icon" aria-label={t('findNext', '다음 일치 (Enter)')} title={t('findNext', '다음 일치 (Enter)')} onClick={(event) => onFindStep(1, event)}>
          ▼
        </button>
        <span className="cg-tb-count">{findCount}</span>
      </div>
      <span className="cg-tb-sep" aria-hidden="true" />
      <button
        type="button"
        className={undoOn ? 'cg-tb-btn cg-tb-glyph' : 'cg-tb-btn cg-tb-glyph is-off'}
        aria-label={t('undo', '되돌리기')}
        title={t('undoHint', '되돌리기 (Ctrl+Z)')}
        aria-keyshortcuts="Control+Z"
        aria-disabled={!undoOn}
        onClick={(event) => onHistory('undo', event)}
      >
        {GLYPH.undo}
      </button>
      <button
        type="button"
        className={redoOn ? 'cg-tb-btn cg-tb-glyph' : 'cg-tb-btn cg-tb-glyph is-off'}
        aria-label={t('redo', '다시 실행')}
        title={t('redoHint', '다시 실행 (Ctrl+Y)')}
        aria-keyshortcuts="Control+Y"
        aria-disabled={!redoOn}
        onClick={(event) => onHistory('redo', event)}
      >
        {GLYPH.redo}
      </button>
      <span className="cg-tb-sep" aria-hidden="true" />
      <button
        type="button"
        className="cg-tb-btn cg-tb-glyph"
        aria-label={t('fit', '칸 폭 맞춤')}
        title={`${t('fit', '칸 폭 맞춤')} — ${t('fitHint', '모든 칸 폭을 글에 맞춥니다')}`}
        onClick={onFit}
      >
        {GLYPH.fit}
      </button>
      {props.showOut === null || props.showOut === undefined ? null : (
        <button
          type="button"
          className="cg-tb-btn cg-tb-glyph"
          aria-label={t('showInvalid', '틀린 값 모두 표시')}
          title={t('showInvalid', '틀린 값 모두 표시')}
          aria-pressed={props.showOut}
          data-key="cg-show-invalid"
          onClick={(event) => props.onShowOut?.(event)}
        >
          {GLYPH.out}
        </button>
      )}
      <button type="button" className="cg-tb-btn cg-tb-changes" title={t('changes', '적용 전 변경')} aria-pressed={drawerOpen} onClick={onChanges}>
        {`${t('changesButton', '적용 전')} (${tbNumber(cells)})`}
      </button>
      <KeysButton texts={texts} />
      <button type="button" className="cg-tb-btn cg-tb-glyph" aria-label={fullName} title={fullName} aria-pressed={full} onClick={onFull}>
        {full ? GLYPH.fullExit : GLYPH.full}
      </button>
    </div>
  )
}

/** 「단축키」 단추와 그 판 — 막대 그림 단추(이름은 풍선 · aria). 판은 누를 때만 서고 Esc · 바깥 누름 · 단추로 닫힌다(Esc 뒤 초점은 단추로). */
export function KeysButton(props: { texts: GridTexts | null }) {
  const t = (name: string, fallback: string) => tbText(props.texts, name, fallback)
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLSpanElement>(null)
  const toggle = useRef<HTMLButtonElement>(null)
  const close = useCallback(() => setOpen(false), [])
  // 판 끝 Tab 은 브라우저 차례 그대로 — 지금 편집 표에는 맞댈 판이 없다(판에 Tab 자리도 없음).
  usePopoverDismiss(open, close, box, toggle, 'free')
  const name = t('keys', '단축키')
  const panelId = useId()
  return (
    <span className="cg-tb-keys" ref={box}>
      <button
        ref={toggle}
        type="button"
        className="cg-tb-btn cg-tb-glyph"
        aria-label={name}
        title={name}
        aria-expanded={open}
        aria-controls={open ? panelId : undefined}
        data-key="cg-keys"
        onClick={() => setOpen((on) => !on)}
      >
        {GLYPH.keys}
      </button>
      {open ? (
        <section className="cg-keys" id={panelId} aria-label={t('keysTitle', name)} tabIndex={-1} data-testid="cg-keys">
          <div className="cg-keys-title">{t('keysTitle', name)}</div>
          <table className="cg-keys-table">
            <tbody>
              {panelRows('generic').map((row) => (
                <tr key={`${row.mode}:${row.id}`} data-key-row={row.id}>
                  <th scope="row">
                    {row.keys.map((combo) => (
                      <kbd key={combo}>{keyLabel(combo)}</kbd>
                    ))}
                  </th>
                  <td>{t(`keyDo.${row.id}`, '')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ) : null}
    </span>
  )
}

/** 서랍 목록의 한 줄(지운 줄 표지는 이 바닥에 줄 규칙이 없어 싣지 않는다). */
export interface DrawerEntry extends ChangeEntry {
  pending: boolean
}

/** 적용 전 변경 목록 — 서버 초안 ∪ 못 읽은 칸 ∪ 아직 답을 못 받은 미리보기를 보기 차례로, 앞 limit 개와 전체 수(지금 tbRenderDrawer). */
export function drawerEntries(store: GridStore, rank: ArrayLike<number> | null, limit: number): { entries: DrawerEntry[]; total: number } {
  return store.changeListing(rank, limit)
}

export interface DrawerProps {
  texts: GridTexts | null
  store: GridStore
  entries: DrawerEntry[]
  total: number
  rowLabel: (row: number) => string
  onGo: (entry: DrawerEntry) => void
  onRevert: (entry: DrawerEntry) => void
  onClose: () => void
  /** 서버 서랍 카드(store.cards()) — 없거나 null 이면 칸 줄 목록(grid-16). */
  cards?: readonly GridCard[] | null
  /** 거름 — 이 칸(원본 줄 · 값 칸)이 든 카드만(카드를 모르면 그 칸 줄만, grid-18). 머리에 칸 이름 + ✕ 표지. */
  filter?: { row: number; col: number } | null
  onClearFilter?: () => void
}

function valueText(texts: GridTexts | null, store: GridStore, value: CellValue, col: number): string {
  return value === null || value === undefined ? tbText(texts, 'changesBlank', '빈칸') : formatValue(value, store.fmtOf(col))
}

function errorWhy(texts: GridTexts | null, code: string, vc: number): string {
  const own = ((texts?.colErrors ?? {}) as Record<string, Record<string, unknown> | undefined>)[String(vc)] ?? {}
  const errors = (texts?.errors ?? {}) as Record<string, unknown>
  const picked = own[code] ?? errors[code]
  return typeof picked === 'string' ? picked : code
}

/** 서랍 카드 하나(grid-16) — 동작 이름 · 그 동작이 고친 칸 수(머리 n) · 서랍에 실린 칸 줄(보기 차례). */
export interface DrawerCard {
  key: string
  kind: string
  /** 머리 「붙여넣기 n칸」 의 n — 그 동작이 고친 칸 수. 서랍 줄이 CHANGES_LIMIT 로 잘렸으면 서버 카드의 칸 수(줄은 잘려도 셈은 그대로). */
  count: number
  entries: DrawerEntry[]
}

/**
 * 서랍 줄을 동작 카드로 묶는다 — 서버 카드(최근이 위)의 칸 차례로 줄을 나누고, 아직 답을 못 받은 미리보기 줄은 맨 위 「보내는 중」, 어느 카드에도
 * 없는 줄은 끝 「앞 고침」. 카드를 모르면(로컬 · 데모 운반) null — 서랍은 칸 줄 목록 그대로.
 * `truncated` — 서랍 줄이 앞 CHANGES_LIMIT 줄에서 잘렸음(total > entries). 그때 카드 머리 n 은 실린 줄 수가 아니라 서버 카드의 칸 수이고, 실린 줄이
 * 하나도 없는 카드도 머리는 선다(줄은 아래 「외 n개」 몫). 잘리지 않았으면 n 은 실린 줄 수 그대로(답을 기다리는 ✕ 되돌림이 곧바로 셈에 듦).
 */
export function drawerCards(entries: readonly DrawerEntry[], cards: readonly GridCard[] | null, valueCount: number, truncated = false): DrawerCard[] | null {
  if (!cards) return null
  const owner = new Map<number, number>()
  cards.forEach((card, at) => {
    for (const [r, c] of card.cells) if (!owner.has(r * valueCount + c)) owner.set(r * valueCount + c, at)
  })
  const pending: DrawerEntry[] = []
  const grouped: DrawerEntry[][] = cards.map(() => [])
  const earlier: DrawerEntry[] = []
  for (const entry of entries) {
    if (entry.pending) {
      pending.push(entry)
      continue
    }
    const at = owner.get(entry.row * valueCount + entry.col)
    if (at === undefined) earlier.push(entry)
    else grouped[at]?.push(entry)
  }
  const out: DrawerCard[] = []
  if (pending.length) out.push({ key: 'pending', kind: 'pending', count: pending.length, entries: pending })
  const orphans = earlier.length
  let earlierCells = 0
  cards.forEach((card, at) => {
    const list = grouped[at] ?? []
    if (card.kind === 'earlier') {
      earlier.unshift(...list)
      earlierCells = card.cells.length
      return
    }
    if (!list.length && !(truncated && card.cells.length)) return
    out.push({ key: `${at}:${card.kind}:${card.cells[0]?.join(',') ?? ''}`, kind: card.kind, count: truncated ? Math.max(list.length, card.cells.length) : list.length, entries: list })
  })
  const earlierCount = truncated ? Math.max(earlier.length, earlierCells + orphans) : earlier.length
  if (earlierCount) out.push({ key: 'earlier', kind: 'earlier', count: earlierCount, entries: earlier })
  return out
}

/** 서랍 칸 줄 하나 — 「분류 · 월」 · 「옛 값 → 새 값」, 누르면 그 칸으로, ✕ 는 그 칸 되돌리기(revert op). */
function ChangeRow(props: { texts: GridTexts | null; store: GridStore; entry: DrawerEntry; rowLabel: (row: number) => string; onGo: (entry: DrawerEntry) => void; onRevert: (entry: DrawerEntry) => void }) {
  const { texts, store, entry } = props
  const t = (name: string, fallback: string) => tbText(texts, name, fallback)
  const where = `${props.rowLabel(entry.row)} · ${store.colName(entry.col)}`
  let className = 'cg-chg'
  if (entry.bad) className += ' is-bad'
  if (entry.pending) className += ' is-pending'
  return (
    <li className={className}>
      <button type="button" className="cg-chg-go" title={where} onClick={() => props.onGo(entry)}>
        <span className="cg-chg-where">{where}</span>
        <span className="cg-chg-val">
          <span className="cg-chg-old">{valueText(texts, store, entry.before, entry.col)}</span>
          <span className="cg-chg-arrow"> → </span>
          <span className="cg-chg-new" title={entry.bad ? errorWhy(texts, entry.bad.code, entry.col) : undefined}>
            {entry.bad ? entry.bad.text : valueText(texts, store, entry.after, entry.col)}
          </span>
        </span>
      </button>
      <button
        type="button"
        className="cg-tb-btn cg-tb-icon cg-chg-x"
        aria-label={tbFill(t('revertHint', '{where} 되돌리기'), { where })}
        title={tbFill(t('revertHint', '{where} 되돌리기'), { where })}
        onClick={() => props.onRevert(entry)}
      >
        ✕
      </button>
    </li>
  )
}

/** 적용 전 변경 서랍 — 서버가 카드를 주면 동작 한 번이 카드 하나(머리 「붙여넣기 6칸」 · 펼침 「칸 보기」 에 칸 줄), 모르면 칸 줄 목록. */
export function ChangesDrawer(props: DrawerProps) {
  const { texts, store } = props
  const t = (name: string, fallback: string) => tbText(texts, name, fallback)
  const label = t('changes', '적용 전 변경')
  const rest = props.total - props.entries.length
  const filter = props.filter ?? null
  const hit = (entry: DrawerEntry) => filter !== null && entry.row === filter.row && entry.col === filter.col
  const allCards = drawerCards(props.entries, props.cards ?? null, store.valueCount, rest > 0)
  const cards = allCards && filter ? allCards.filter((card) => card.entries.some(hit)) : allCards
  const flat = filter ? props.entries.filter(hit) : props.entries
  const [open, setOpen] = useState<ReadonlySet<string>>(() => new Set())
  // 거름 표지 칸 이름은 짧게 — 첫 식별 분류 칸(「구분」 으로 끝나는 칸은 건너뜀 — 편집 표가 그리는 글, 공정은 표시명) + 달(「DEMO-PKG-C ·
  // 202612」 — 리드 L21 D8). 분류 칸이 없거나 비면 줄 이름.
  const filterLabel = filter ? `${shortRowName(store, filter.row) || props.rowLabel(filter.row)} · ${store.colName(filter.col)}` : ''
  const row = (entry: DrawerEntry) => <ChangeRow key={`${entry.row}:${entry.col}`} texts={texts} store={store} entry={entry} rowLabel={props.rowLabel} onGo={props.onGo} onRevert={props.onRevert} />
  return (
    <section className="cg-drawer" aria-label={label} data-testid="cg-drawer">
      <div className="cg-drawer-head">
        <span className="cg-drawer-title">{tbFill(t('changesTitle', '{label} {n}칸'), { label, n: tbNumber(props.total) })}</span>
        {filter ? (
          <span className="cg-drawer-filter" data-testid="cg-drawer-filter">
            <span className="cg-drawer-filter-text">{filterLabel}</span>
            <button type="button" className="cg-tb-btn cg-tb-icon" aria-label={t('changesFilterClear', '거름 풀기')} title={t('changesFilterClear', '거름 풀기')} onClick={() => props.onClearFilter?.()}>
              ✕
            </button>
          </span>
        ) : null}
        <button type="button" className="cg-tb-btn cg-tb-icon cg-drawer-close" aria-label={t('changesClose', '닫기')} title={t('changesClose', '닫기')} onClick={props.onClose}>
          ✕
        </button>
      </div>
      {cards ? (
        <ul className="cg-drawer-list cg-cards">
          {cards.map((card) => {
            // 거름으로 남은 카드는 펼친 채.
            const shown = open.has(card.key) || filter !== null
            return (
              <li key={card.key} className="cg-card" data-kind={card.kind} data-testid="cg-card">
                <div className="cg-card-head">
                  <span className="cg-card-title">{tbFill(t(`card.${card.kind}`, `${card.kind} {n}칸`), { n: tbNumber(card.count) })}</span>
                  <button
                    type="button"
                    className="cg-tb-btn cg-card-toggle"
                    aria-expanded={shown}
                    onClick={() =>
                      setOpen((held) => {
                        const next = new Set(held)
                        if (next.has(card.key)) next.delete(card.key)
                        else next.add(card.key)
                        return next
                      })
                    }
                  >
                    {t('cardCells', '칸 보기')}
                  </button>
                </div>
                {shown ? <ul className="cg-drawer-list cg-card-cells">{card.entries.map(row)}</ul> : null}
              </li>
            )
          })}
        </ul>
      ) : (
        <ul className="cg-drawer-list">{flat.map(row)}</ul>
      )}
      {rest > 0 ? <div className="cg-drawer-more">{tbFill(t('changesMore', '외 {n}개'), { n: tbNumber(rest) })}</div> : null}
      {props.total === 0 ? <div className="cg-drawer-empty">{t('changesEmpty', '적용 전 변경이 없습니다')}</div> : null}
      <AppliedLog texts={texts} store={store} />
    </section>
  )
}

/** 서랍 「적용한 것」 묶음(grid-17 — 1단계): 이 탭 편집본에서 적용한 것마다 카드 「적용 n칸 · 시각」(펼치면 칸마다 앞 → 새, 읽기만) — 「적용 전
 *  (n)」 셈 밖. 기록은 서버 껍데기 appliedLog(최근이 위 — 적용 되돌리기를 하면 그 카드가 빠짐). 칸 줄 글은 서버가 지은 첫 분류 칸(공정은 표시명) + 달. */
function AppliedLog(props: { texts: GridTexts | null; store: GridStore }) {
  const { texts, store } = props
  const t = (name: string, fallback: string) => tbText(texts, name, fallback)
  const log = store.shell.appliedLog ?? []
  const [open, setOpen] = useState<ReadonlySet<number>>(() => new Set())
  if (!log.length) return null
  const title = t('appliedTitle', '적용한 것')
  const valueOf = (value: CellValue, month: string) => {
    const col = store.shell.valueCols.indexOf(month)
    return valueText(texts, store, value, Math.max(col, 0))
  }
  return (
    <section className="cg-applied" aria-label={title} data-testid="cg-applied">
      <div className="cg-applied-title">{title}</div>
      <ul className="cg-drawer-list cg-cards">
        {log.map((entry, at) => {
          const shown = open.has(at)
          return (
            // oxlint-disable-next-line react/no-array-index-key -- 기록은 최근이 위인 목록 — 자리 번호가 곧 열쇠(서버가 통째로 갈아 줌)
            <li key={`${at}:${entry.at}`} className="cg-card" data-kind="applied" data-testid="cg-applied-card">
              <div className="cg-card-head">
                <span className="cg-card-title">{tbFill(t('card.applied', '적용 {n}칸 · {at}'), { n: tbNumber(entry.cells.length), at: entry.at })}</span>
                <button
                  type="button"
                  className="cg-tb-btn cg-card-toggle"
                  aria-expanded={shown}
                  onClick={() =>
                    setOpen((held) => {
                      const next = new Set(held)
                      if (next.has(at)) next.delete(at)
                      else next.add(at)
                      return next
                    })
                  }
                >
                  {t('cardCells', '칸 보기')}
                </button>
              </div>
              {shown ? (
                <ul className="cg-drawer-list cg-card-cells">
                  {entry.cells.map(([where, month, before, after], index) => (
                    // oxlint-disable-next-line react/no-array-index-key -- 줄 글은 첫 분류 칸뿐이라 같은 달 두 줄이 겹칠 수 있다 — 서버가 통째로 갈아 주는 읽기 목록
                    <li key={`${index}:${where}:${month}`} className="cg-chg is-applied">
                      <span className="cg-chg-go">
                        <span className="cg-chg-where">{`${where} · ${month}`}</span>
                        <span className="cg-chg-val">
                          <span className="cg-chg-old">{valueOf(before, month)}</span>
                          <span className="cg-chg-arrow"> → </span>
                          <span className="cg-chg-new">{valueOf(after, month)}</span>
                        </span>
                      </span>
                    </li>
                  ))}
                </ul>
              ) : null}
            </li>
          )
        })}
      </ul>
    </section>
  )
}

/** 찾기 칸의 키 이름 — Enter · F3 다음(Shift 이전), Esc 지움, Ctrl+F 칸 고름(지금 tbFindKey). */
export function findKeyAction(event: { key: string; code?: string; shiftKey: boolean; ctrlKey: boolean; metaKey: boolean; altKey: boolean; isComposing?: boolean }): 'next' | 'prev' | 'clear' | 'focus' | null {
  if (event.isComposing) return null
  if (event.key === 'Enter' || event.key === 'F3') return event.shiftKey ? 'prev' : 'next'
  if (event.key === 'Escape') return 'clear'
  if ((event.ctrlKey || event.metaKey) && !event.altKey && shortcutLetter(event.key, event.code ?? '') === 'f') return 'focus'
  return null
}
