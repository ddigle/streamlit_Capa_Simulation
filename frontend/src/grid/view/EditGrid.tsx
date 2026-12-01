// 편집 표 바닥 — 범용 편집 표 부품(frontend 설계 7장). 줄 가상 스크롤(줄 높이 고정 · 창 높이만 잼) · 고정 칸 · 칸 · 범위 고르기 ·
// 키보드 이동 · 칸 편집기 · 한글 입력 · 엑셀 TSV 복사 · 여러 칸 붙여넣기 · 지우기 · 채우기(Ctrl+D/R) · 되돌리기(Ctrl+Z/Y — 서버가
// 정본) · 읽기 전용 · 상태 줄 요약.
//
// 한글(12장): 표가 초점을 가진 동안 숨은 입력 칸(<textarea>) 하나가 늘 초점을 쥐고 지금 칸 자리에 붙어 있다. 쉬는 동안 그 칸에는
// 고른 빈 글자 하나가 들어 있어, 글쇠를 치거나 조합이 시작되면 그 글자를 덮어쓰며 같은 칸이 그대로 편집기가 된다 — 조합이 이 칸
// 안에서 시작하므로 첫 자모부터 끊기지 않는다. 편집기는 제어하지 않는 입력(ref)이라 조합 중 React 가 값을 다시 쓰지 않고, 확정
// 때만 읽는다. 조합 중 keydown(isComposing · 229)은 칸 동작으로 쓰지 않고, 조합 중 Enter 는 기억했다가 조합이 끝난 뒤 한 번 확정한다.
import {
  memo,
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
  type ClipboardEvent as ReactClipboardEvent,
  type KeyboardEvent as ReactKeyboardEvent,
  type MouseEvent as ReactMouseEvent,
  type PointerEvent as ReactPointerEvent,
} from 'react'
import { TOKENS } from '../../tokens/gen/tokens.ts'
import { parseClipboard, toTsv } from '../core/clip.ts'
import { fillByHandle, fillByKey, type FillPlan } from '../core/fill.ts'
import { formatValue, parseInput } from '../core/format.ts'
import { colAtX, columnLefts, defaultWidths, frozenCount } from '../core/layout.ts'
import { composingKey, remembersEnter } from '../core/list/ime.ts'
import { moveCell, shortcutLetter, tabMove, type Cell } from '../core/nav.ts'
import { planPaste } from '../core/paste.ts'
import { rectNorm, rectSpan, rectSize, type Rect } from '../core/rect.ts'
import { summaryAdd, summaryStart, summaryText, type SummaryTexts } from '../core/summary.ts'
import { nextSort, viewOrder, viewRank, type SortState } from '../core/view.ts'
import type { OpSender, SenderStatus } from '../history/sender.ts'
import type { GridStore, GridTexts, LocalCell } from '../model/store.ts'
import './grid.css'

export interface EditGridProps {
  store: GridStore
  /** 보내기 장치 — 없으면 읽기 전용과 같다. */
  sender?: OpSender | null
  readOnly?: boolean
  /** 표 이름(접근성 이름). */
  label: string
  rowHeight?: number
  keyWidth?: number
  valueWidth?: number
  /** 스크롤 창 높이(px). */
  height?: number
  overscan?: number
  /** 글 표(서버가 준다 — 없으면 껍데기의 글 표). 문장은 서버가 짓고 이 부품은 `{n}` 만 채운다(결정 4). */
  texts?: GridTexts
  /**
   * 거른 보기 — 보일 원본 줄(양식 차례). 없으면 모든 줄. 거름은 보기만 좁히고(초안은 업무 키라 그대로) 좁힌 표에는 여러 줄을 붙이지
   * 않는다(지금 그리드 selNarrowed · 글 pasteFiltered — 덩어리 줄이 보이는 줄에 차례로 들어가 다른 줄 값이 바뀐다).
   */
  visibleRows?: Int32Array | null
  /** 상태 줄 맨 앞 편집 범위 글(지금 그리드 feed `scope` — 서버가 짓는다). */
  scope?: string | null
}

// 줄 높이 — 범용 편집 그리드 30px(tokens MONTH_GRID_ROW_HEIGHT_PX). 머리 줄도 같은 높이.
const ROW_H = TOKENS.constants.MONTH_GRID_ROW_HEIGHT_PX
const KEY_W = 104
const VALUE_W = 80
const FROZEN_SHARE = 0.45
// 한 번에 붙일 수 있는 값 칸(서버 PASTE_CELL_LIMIT 과 같다 — 거절 글은 서버 글 표 pasteLimit).
const PASTE_LIMIT = 15_000
// 요약을 셀 칸 상한(넘으면 칸 수만).
const SUMMARY_LIMIT = 200_000
// 조합을 Enter 로 끝낸 뒤 따라오는 조합 아닌 Enter 를 한 번 거르는 시간(ms) — 두 번 옮기지 않게.
const TRAILING_ENTER_MS = 80
// 쉬는 동안 입력 칸에 넣어 두는 고른 글자 — 글쇠 · 조합이 이것을 덮어쓴다(복사 사건이 서게 비우지 않는다).
const IDLE_TEXT = ' '
// 값이 글인 형식(파이썬 `TEXT_KINDS`) — 정렬 때 수가 아니라 한국어 자연 차례로 견준다.
const TEXT_KINDS: readonly string[] = ['text', 'suggest']

type EditMode = 'enter' | 'edit'

interface Editing {
  r: number
  c: number
  mode: EditMode
}

interface Selection {
  anchor: Cell
  focus: Cell
}

// 보기(정렬) — 고른 칸 · 범위는 보기 줄이고, 저장소 · op 열쇠 · 미리보기는 원본 줄(order[보기 줄])이다. 정렬은 머리를 누른
// 때의 값으로 한 번 짓고 고침마다 다시 짓지 않는다(지금 egRebuildView 와 같다 — 고친 줄이 튀지 않게).
interface ViewState {
  sort: SortState | null
  order: Int32Array | null
}

function identityOrder(rows: number): Int32Array {
  const order = new Int32Array(rows)
  for (let r = 0; r < rows; r += 1) order[r] = r
  return order
}

const NO_STATUS = (): SenderStatus | null => null

function countText(n: number): string {
  return Number(n).toLocaleString('ko-KR')
}
const NO_SUBSCRIBE = () => () => {}

interface RowProps {
  store: GridStore
  /** 보기 줄(자리 · 접근성 번호). */
  r: number
  /** 원본 줄(저장소 칸). */
  src: number
  rowH: number
  headH: number
  widths: readonly number[]
  lefts: readonly number[]
  frozen: number
  total: number
  selC0: number
  selC1: number
  activeC: number
  gridId: string
}

const GridRow = memo(function GridRow(props: RowProps) {
  const { store, r, src, rowH, headH, widths, lefts, frozen, total, selC0, selC1, activeC, gridId } = props
  const subscribe = useCallback((listener: () => void) => store.subscribeRow(src, listener), [store, src])
  useSyncExternalStore(subscribe, () => store.rowVersion(src))
  const cells = []
  for (let c = 0; c < store.colCount; c += 1) {
    const isKey = c < store.keyCount
    const vc = c - store.keyCount
    const bad = isKey ? null : store.badOf(src, vc)
    const dirty = !isKey && store.isDirty(src, vc)
    const selected = c >= selC0 && c <= selC1
    let className = isKey ? 'cg-cell cg-key' : 'cg-cell cg-num'
    if (c < frozen) className += ' cg-frozen'
    if (dirty) className += ' is-dirty'
    if (bad) className += ' is-bad'
    if (selected) className += ' is-sel'
    if (c === activeC) className += ' is-active'
    const style = c < frozen ? { width: widths[c], left: lefts[c] } : { width: widths[c] }
    cells.push(
      // 가상 스크롤 표라 <table> 대신 ARIA grid 꼴(div + role)을 쓴다 — 보이는 줄만 그리고 aria-rowindex 로 자리를 알린다.
      <div
        key={c}
        id={`${gridId}-r${r}-c${c}`}
        // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
        role="gridcell"
        aria-colindex={c + 1}
        aria-selected={selected}
        aria-invalid={bad ? true : undefined}
        className={className}
        style={style}
      >
        {store.displayText(src, c)}
      </div>,
    )
  }
  return (
    // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
    <div role="row" aria-rowindex={r + 2} className="cg-row" style={{ top: headH + r * rowH, height: rowH, width: total }}>
      {cells}
    </div>
  )
})

export function EditGrid(props: EditGridProps) {
  const { store, sender = null, label } = props
  const texts: GridTexts | null = props.texts ?? store.shell.texts ?? null
  const rowH = props.rowHeight ?? ROW_H
  const headH = rowH
  const overscan = props.overscan ?? 8
  const gridId = useId().replace(/:/g, '')
  const scroller = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const [scroll, setScroll] = useState({ top: 0, left: 0 })
  const [view, setView] = useState({ width: 1000, height: props.height ?? 480 })
  const [sel, setSel] = useState<Selection>({ anchor: { r: 0, c: store.keyCount }, focus: { r: 0, c: store.keyCount } })
  const [editing, setEditing] = useState<Editing | null>(null)
  const [note, setNote] = useState('')
  const [viewState, setViewState] = useState<ViewState>({ sort: null, order: null })
  const editingRef = useRef<Editing | null>(null)
  // 칸 편집을 열 때의 글 — 확정 때 같으면 보내지 않는다(지금 commitEdit 의 edit.original).
  const originalRef = useRef('')
  const selRef = useRef(sel)
  const composing = useRef(false)
  const enterAfterComposition = useRef(false)
  const swallowEnterUntil = useRef(0)
  const drag = useRef<{ id: number } | null>(null)
  // 채우기 손잡이 끌기 — 고른 범위 오른쪽 아래 모서리를 끌어 한 방향으로 되풀이(지금 그리드 eg_fill 손잡이, fillByHandle).
  const fillDrag = useRef<{ id: number; src: Rect } | null>(null)
  const [fillPreview, setFillPreview] = useState<Rect | null>(null)

  const storeVersion = useSyncExternalStore(
    useCallback((listener: () => void) => store.subscribe(listener), [store]),
    () => store.version(),
  )
  const subscribeSender = useMemo(() => (sender ? sender.subscribe.bind(sender) : NO_SUBSCRIBE), [sender])
  const senderSnapshot = useMemo(() => (sender ? sender.snapshot.bind(sender) : NO_STATUS), [sender])
  const status = useSyncExternalStore(subscribeSender, senderSnapshot)
  // 서버가 고침을 거절한 뒤(편집본을 잃음 등)는 읽기 전용 — 더 고쳐도 서버에 닿지 않는다(다시 열어야 한다).
  const readOnly = Boolean(props.readOnly) || !sender || status?.state === 'refused'

  const widths = useMemo(
    () => defaultWidths(store.shell.keyCols, store.valueCount, props.keyWidth ?? KEY_W, props.valueWidth ?? VALUE_W),
    [store, props.keyWidth, props.valueWidth],
  )
  const { lefts, total } = useMemo(() => columnLefts(widths), [widths])
  const frozen = useMemo(() => frozenCount(widths, store.keyCount, view.width, FROZEN_SHARE), [widths, store.keyCount, view.width])
  const frozenWidth = frozen > 0 ? (lefts[frozen - 1] ?? 0) + (widths[frozen - 1] ?? 0) : 0
  const visibleRows = props.visibleRows ?? null
  const narrowed = visibleRows !== null
  const rows = visibleRows ? visibleRows.length : store.rows
  const cols = store.colCount
  const identity = useMemo(() => visibleRows ?? identityOrder(store.rows), [visibleRows, store.rows])
  // 거름이 바뀌면 정렬을 풀고(보기 줄이 바뀐다) 고른 칸이 보기 밖이면 맨 위로 — 지금 그리드도 거름을 바꾸면 보기를 다시 짓는다.
  const [shownRows, setShownRows] = useState(visibleRows)
  if (shownRows !== visibleRows) {
    setShownRows(visibleRows)
    setViewState({ sort: null, order: null })
  }
  const order = viewState.order && viewState.order.length === rows ? viewState.order : identity
  const sort = viewState.order && viewState.order.length === rows ? viewState.sort : null
  // 보기 줄 → 원본 줄.
  const src = useCallback((r: number) => order[r] ?? r, [order])
  const rect = rectNorm(sel.anchor, sel.focus)
  const { r0: selR0, r1: selR1, c0: selC0, c1: selC1 } = rect

  const setSelection = useCallback((next: Selection) => {
    selRef.current = next
    setSel(next)
  }, [])

  // 거른 보기가 줄어 고른 칸이 보기 밖으로 나가면 첫 줄로 옮긴다.
  useLayoutEffect(() => {
    const held = selRef.current
    if (rows > 0 && (held.anchor.r >= rows || held.focus.r >= rows)) {
      const at = { r: 0, c: held.anchor.c }
      setSelection({ anchor: at, focus: at })
    }
  }, [rows, setSelection])

  const setEdit = useCallback((next: Editing | null) => {
    editingRef.current = next
    setEditing(next)
  }, [])

  // 글 표의 글 — 없는 글은 빈 글. n 을 주면 `{n}` 을 천 단위 수로 채운다(지금 그리드 selText 와 같다).
  const say = useCallback(
    (name: string, n?: number): string => {
      const value = texts ? texts[name] : undefined
      const text = typeof value === 'string' ? value : ''
      return n === undefined ? text : text.replace('{n}', countText(n))
    },
    [texts],
  )

  // 못 읽은 칸의 까닭 — 칸마다 다른 글(colErrors[값 칸])이 표 글(errors)보다 먼저(지금 egErrorText 와 같다).
  const errorText = useCallback(
    (code: string, vc: number): string => {
      const own = ((texts?.colErrors ?? {}) as Record<string, Record<string, unknown> | undefined>)[String(vc)] ?? {}
      const errors = (texts?.errors ?? {}) as Record<string, unknown>
      const picked = own[code] ?? errors[code]
      return typeof picked === 'string' ? picked : code
    },
    [texts],
  )

  // 창 크기 — 숨긴 동안(0)은 마지막 값을 쓴다(0 크기로 줄을 내리지 않게).
  useLayoutEffect(() => {
    const node = scroller.current
    if (!node) return
    const measure = () => {
      if (node.clientHeight > 0 && node.clientWidth > 0) setView({ width: node.clientWidth, height: node.clientHeight })
    }
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(node)
    return () => observer.disconnect()
  }, [])

  const idle = useCallback(() => {
    const node = input.current
    if (!node) return
    node.value = IDLE_TEXT
    node.select()
  }, [])

  // 처음 · 다시 보일 때(Activity) 입력 칸을 쉬는 꼴로 — 열린 칸 편집이 있으면 그 글을 건드리지 않는다.
  useEffect(() => {
    if (!editingRef.current) idle()
  }, [idle])

  // 입력 칸에 줄바꿈이 들지 않게 한다 — 조합을 Enter 로 끝낸 플랫폼이 줄바꿈 입력을 따로 보내도 다음 칸 편집이 열리지 않는다.
  useEffect(() => {
    const node = input.current
    if (!node) return
    const refuseLineBreak = (event: InputEvent) => {
      if (event.inputType === 'insertLineBreak' || event.inputType === 'insertParagraph') event.preventDefault()
    }
    node.addEventListener('beforeinput', refuseLineBreak)
    return () => node.removeEventListener('beforeinput', refuseLineBreak)
  }, [])

  const focusInput = useCallback(() => {
    input.current?.focus({ preventScroll: true })
  }, [])

  const ensureVisible = useCallback(
    (cell: Cell) => {
      const node = scroller.current
      if (!node) return
      const bodyH = Math.max(view.height - headH, rowH)
      const top = cell.r * rowH
      if (top < node.scrollTop) node.scrollTop = top
      else if (top + rowH > node.scrollTop + bodyH) node.scrollTop = top + rowH - bodyH
      if (cell.c >= frozen) {
        const left = lefts[cell.c] ?? 0
        const right = left + (widths[cell.c] ?? 0)
        if (left < node.scrollLeft + frozenWidth) node.scrollLeft = Math.max(left - frozenWidth, 0)
        else if (right > node.scrollLeft + view.width) node.scrollLeft = right - view.width
      }
    },
    [view, headH, rowH, frozen, lefts, widths, frozenWidth],
  )

  const moveTo = useCallback(
    (cell: Cell, extend: boolean) => {
      const current = selRef.current
      const next = extend ? { anchor: current.anchor, focus: cell } : { anchor: cell, focus: cell }
      setSelection(next)
      ensureVisible(cell)
    },
    [setSelection, ensureVisible],
  )

  const valueCells = useCallback(
    (area: Rect) => {
      const c0 = Math.max(area.c0, store.keyCount)
      const rowsList: string[] = []
      const colsList: string[] = []
      for (let r = area.r0; r <= area.r1; r += 1) rowsList.push(store.rowKey(src(r)))
      for (let c = c0; c <= area.c1; c += 1) colsList.push(store.colName(c - store.keyCount))
      return { c0, rows: rowsList, cols: colsList }
    },
    [store, src],
  )

  const preview = useCallback(
    (r: number, vc: number, text: string): LocalCell => {
      const parsed = parseInput(text, store.fmtOf(vc), store.templateValue(r, vc))
      return parsed.error ? { r, vc, value: null, bad: { text: parsed.text ?? text, code: parsed.error } } : { r, vc, value: parsed.value, bad: null }
    },
    [store],
  )

  const startEdit = useCallback(
    (mode: EditMode, seed: 'keep' | 'value' | 'empty') => {
      if (readOnly) return false
      const at = selRef.current.anchor
      if (at.c < store.keyCount) {
        setNote(say('locked'))
        // 조합 중에는 입력 칸 글을 건드리지 않는다(조합이 끝나면 비운다).
        if (!composing.current) idle()
        return false
      }
      const node = input.current
      originalRef.current = store.rawText(src(at.r), at.c)
      if (node && seed !== 'keep') {
        node.value = seed === 'value' ? originalRef.current : ''
        node.setSelectionRange(node.value.length, node.value.length)
      }
      setNote('')
      setEdit({ r: at.r, c: at.c, mode })
      ensureVisible(at)
      return true
    },
    [readOnly, store, idle, setEdit, ensureVisible, say, src],
  )

  const finishEdit = useCallback(
    (commit: boolean, all: boolean) => {
      const current = editingRef.current
      const node = input.current
      if (!current || !node) return
      const text = node.value
      setEdit(null)
      idle()
      if (!commit || !sender) return
      const vc = current.c - store.keyCount
      if (all) {
        const area = rectNorm(selRef.current.anchor, selRef.current.focus)
        if (area.r0 === area.r1 && area.c0 === area.c1 && text === originalRef.current) return
        const picked = valueCells(area)
        if (!picked.cols.length) {
          setNote(say('locked'))
          return
        }
        const cells: LocalCell[] = []
        for (let r = area.r0; r <= area.r1; r += 1) for (let c = picked.c0; c <= area.c1; c += 1) cells.push(preview(src(r), c - store.keyCount, text))
        if (!sender.queue({ op: 'write', rows: picked.rows, cols: picked.cols, values: [[text]] }, cells)) return
        const skipped = picked.rows.length * (area.c1 - area.c0 + 1 - picked.cols.length)
        setNote([say('filledAll', picked.rows.length * picked.cols.length), skipped ? say('pasteSkipped', skipped) : ''].filter(Boolean).join(' · '))
        return
      }
      if (text === originalRef.current) return
      const row = src(current.r)
      sender.queue({ op: 'write', rows: [store.rowKey(row)], cols: [store.colName(vc)], values: [[text]] }, [preview(row, vc, text)])
    },
    [sender, store, idle, setEdit, valueCells, preview, say, src],
  )

  const step = useCallback(
    (key: string, shift: boolean) => {
      const at = selRef.current.anchor
      if (key === 'Tab') {
        const next = tabMove(at, shift, cols)
        if (next) moveTo(next, false)
        return
      }
      const next = moveCell(at, shift ? 'ArrowUp' : 'ArrowDown', {}, rows, cols, 1, 1)
      if (next) moveTo(next, false)
    },
    [cols, rows, moveTo],
  )

  const copyText = useCallback(() => {
    const area = rectNorm(selRef.current.anchor, selRef.current.focus)
    const matrix: string[][] = []
    for (let r = area.r0; r <= area.r1; r += 1) {
      const line: string[] = []
      for (let c = area.c0; c <= area.c1; c += 1) line.push(store.rawText(src(r), c))
      matrix.push(line)
    }
    return toTsv(matrix)
  }, [store, src])

  const pasteText = useCallback(
    (text: string) => {
      if (readOnly || !sender) return
      const area = rectNorm(selRef.current.anchor, selRef.current.focus)
      const matrix = parseClipboard(text)
      if (matrix.length > 1 && narrowed) {
        setNote(say('pasteFiltered'))
        return
      }
      const plan = planPaste(area, matrix, rows, cols, store.keyCount)
      if (!plan.cells) {
        setNote(say(plan.skipped ? 'locked' : 'clipped', plan.clipped))
        return
      }
      if (plan.valueCells > PASTE_LIMIT) {
        setNote(say('pasteLimit'))
        return
      }
      const rowsList: string[] = []
      for (let r = plan.r0; r <= plan.r1; r += 1) rowsList.push(store.rowKey(src(r)))
      const colsList: string[] = []
      for (let c = plan.c0; c <= plan.c1; c += 1) colsList.push(store.colName(c - store.keyCount))
      const cells: LocalCell[] = []
      const h = plan.values.length
      const w = plan.values[0]?.length ?? 0
      for (let i = 0; i <= plan.r1 - plan.r0; i += 1) {
        for (let j = 0; j <= plan.c1 - plan.c0; j += 1) {
          const value = plan.values[i % h]?.[j % Math.max(w, 1)]
          if (value === null || value === undefined) continue
          cells.push(preview(src(plan.r0 + i), plan.c0 + j - store.keyCount, value))
        }
      }
      if (!sender.queue({ op: 'write', rows: rowsList, cols: colsList, values: plan.values }, cells)) return
      if (!plan.tiled) setSelection({ anchor: { r: plan.span.r0, c: plan.span.c0 }, focus: { r: plan.span.r1, c: plan.span.c1 } })
      const parts = [say('pasted', plan.cells)]
      if (plan.tiled) parts.push(say('pasteTiled'))
      if (plan.skipped) parts.push(say('pasteSkipped', plan.skipped))
      if (plan.clipped) parts.push(say('clipped', plan.clipped))
      setNote(parts.filter(Boolean).join(' · '))
    },
    [readOnly, sender, rows, cols, store, preview, setSelection, say, src, narrowed],
  )

  const clearSelection = useCallback(() => {
    if (readOnly || !sender) return
    const area = rectNorm(selRef.current.anchor, selRef.current.focus)
    const picked = valueCells(area)
    if (!picked.cols.length) {
      setNote(say('locked'))
      return
    }
    const cells: LocalCell[] = []
    for (let r = area.r0; r <= area.r1; r += 1) for (let c = picked.c0; c <= area.c1; c += 1) cells.push(preview(src(r), c - store.keyCount, ''))
    if (sender.queue({ op: 'clear', rows: picked.rows, cols: picked.cols }, cells)) setNote(say('cleared', picked.rows.length * picked.cols.length))
  }, [readOnly, sender, valueCells, preview, store, say, src])

  const sendFill = useCallback(
    (plan: FillPlan): boolean => {
      if (readOnly || !sender) return false
      const key = (r: number) => store.rowKey(src(r))
      const col = (c: number) => store.colName(c - store.keyCount)
      const sent = sender.queue({
        op: 'fill',
        rows: plan.rows.map(key),
        cols: plan.cols.map(col),
        src: { rows: plan.srcRows.map(key), cols: plan.srcCols.map(col) },
        dir: plan.dir,
      })
      if (sent) setNote([say('filled', plan.cells), plan.skipped ? say('pasteSkipped', plan.skipped) : ''].filter(Boolean).join(' · '))
      return sent
    },
    [readOnly, sender, store, say, src],
  )

  const fill = useCallback(
    (axis: 'down' | 'right') => {
      if (readOnly || !sender) return
      const area = rectNorm(selRef.current.anchor, selRef.current.focus)
      const plan = fillByKey(area, axis, store.keyCount)
      if ('error' in plan) {
        setNote(say(plan.error === 'noSource' ? 'fillNoSource' : 'locked'))
        return
      }
      sendFill(plan)
    },
    [readOnly, sender, store, say, sendFill],
  )

  // 되돌리기 · 다시 실행 — 서버 이력이 정본. 할 것이 없으면(서버 수가 0 이고 보내지 않은 고침도 없으면) 보내지 않고 알린다
  // (지금 egHistory 와 같다).
  const history = useCallback(
    (name: 'undo' | 'redo') => {
      if (readOnly || !sender) return
      const counts = sender.snapshot().counts
      if (!counts[name] && !(name === 'undo' && sender.hasPendingEdits())) {
        setNote(say(name === 'undo' ? 'undoEmpty' : 'redoEmpty'))
        return
      }
      if (name === 'undo' ? sender.undo() : sender.redo()) setNote(say(name === 'undo' ? 'undone' : 'redone'))
    },
    [readOnly, sender, say],
  )

  // 머리 누름 = 정렬(오름 → 내림 → 풂, 보기만). 지금 칸은 같은 원본 줄을 따라간다(지금 egSort 와 같다).
  const sortBy = useCallback(
    (c: number) => {
      const next = nextSort(sort, c)
      const anchorRow = src(selRef.current.anchor.r)
      let nextOrder: Int32Array | null = null
      if (next) {
        const vc = next.col - store.keyCount
        const numeric = vc >= 0 && !TEXT_KINDS.includes(store.fmtOf(vc).kind)
        const keyOf = (row: number): unknown => {
          if (vc < 0) return store.keyText(row, next.col)
          if (numeric) return store.badOf(row, vc) ? Number.NaN : (store.value(row, vc) ?? Number.NaN)
          return formatValue(store.value(row, vc), store.fmtOf(vc))
        }
        nextOrder = viewOrder(store.rows, [], null, next, keyOf, numeric)
        if (visibleRows) {
          const shown = new Set(visibleRows)
          nextOrder = nextOrder.filter((row) => shown.has(row))
        }
      }
      const rank = viewRank(nextOrder ?? identity, store.rows)
      const at = { r: Math.max(rank[anchorRow] ?? 0, 0), c: selRef.current.anchor.c }
      setViewState({ sort: next, order: nextOrder })
      setSelection({ anchor: at, focus: at })
      ensureVisible(at)
      setNote(say(next ? (next.dir === 'asc' ? 'sortedAsc' : 'sortedDesc') : 'sortCleared'))
    },
    [sort, src, store, identity, setSelection, ensureVisible, say, visibleRows],
  )

  const onKeyDown = useCallback(
    (event: ReactKeyboardEvent<HTMLTextAreaElement>) => {
      const native = event.nativeEvent
      if (composingKey(native)) {
        if (editingRef.current && remembersEnter(native)) enterAfterComposition.current = true
        return
      }
      const key = event.key
      const ctrl = event.ctrlKey || event.metaKey
      const current = editingRef.current
      if (current) {
        if (key === 'Enter') {
          event.preventDefault()
          finishEdit(true, ctrl)
          if (!ctrl) step('Enter', event.shiftKey)
        } else if (key === 'Tab') {
          event.preventDefault()
          finishEdit(true, false)
          step('Tab', event.shiftKey)
        } else if (key === 'Escape') {
          event.preventDefault()
          finishEdit(false, false)
        } else if (current.mode === 'enter' && key.startsWith('Arrow') && !event.shiftKey) {
          event.preventDefault()
          finishEdit(true, false)
          const next = moveCell(selRef.current.anchor, key, {}, rows, cols, 1, 1)
          if (next) moveTo(next, false)
        }
        return
      }
      if (key === 'Enter' && performance.now() < swallowEnterUntil.current) {
        event.preventDefault()
        return
      }
      const letter = ctrl ? shortcutLetter(key, event.code) : ''
      if ((letter === 'z' || letter === 'y') && !event.altKey) {
        event.preventDefault()
        history(letter === 'y' || event.shiftKey ? 'redo' : 'undo')
        return
      }
      if (letter === 'a') {
        event.preventDefault()
        const span = rectSpan('all', selRef.current.anchor, selRef.current.focus, rows, cols)
        if (span) setSelection({ anchor: span.origin, focus: span.focus })
        return
      }
      if (letter === 'd' || letter === 'r') {
        event.preventDefault()
        fill(letter === 'd' ? 'down' : 'right')
        return
      }
      if (letter === 'x' && !event.altKey && !event.shiftKey) {
        event.preventDefault()
        setNote(say('cut'))
        return
      }
      if (letter === 'c' || letter === 'v' || letter === 'x') return
      if (key === ' ' && (event.shiftKey || ctrl)) {
        event.preventDefault()
        const span = rectSpan(event.shiftKey ? 'row' : 'col', selRef.current.anchor, selRef.current.focus, rows, cols)
        if (span) setSelection({ anchor: span.origin, focus: span.focus })
        return
      }
      if (key === 'Tab') {
        // 줄 끝 · 첫 칸에서는 막지 않는다 — 초점이 표 밖으로 나간다(키보드만 쓰는 사람이 표를 빠져나갈 길).
        const next = tabMove(selRef.current.anchor, event.shiftKey, cols)
        if (next) {
          event.preventDefault()
          moveTo(next, false)
        }
        return
      }
      if (key === 'Enter' || key === 'F2') {
        event.preventDefault()
        startEdit('edit', 'value')
        return
      }
      if (key === 'Delete') {
        event.preventDefault()
        clearSelection()
        return
      }
      if (key === 'Backspace') {
        event.preventDefault()
        startEdit('enter', 'empty')
        return
      }
      if (key === 'Escape') {
        event.preventDefault()
        setSelection({ anchor: selRef.current.anchor, focus: selRef.current.anchor })
        return
      }
      const page = Math.max(Math.floor((view.height - headH) / rowH), 1)
      const from = event.shiftKey ? selRef.current.focus : selRef.current.anchor
      const next = moveCell(from, key, { ctrl, alt: event.altKey }, rows, cols, page, 4, (r, c) => store.isBlank(src(r), c))
      if (next) {
        event.preventDefault()
        moveTo(next, event.shiftKey)
      }
    },
    [finishEdit, step, rows, cols, moveTo, setSelection, fill, startEdit, clearSelection, view.height, headH, rowH, store, say, history, src],
  )

  const onInput = useCallback(() => {
    if (editingRef.current || composing.current) return
    if (readOnly) {
      idle()
      return
    }
    startEdit('enter', 'keep')
  }, [readOnly, idle, startEdit])

  const onCompositionStart = useCallback(() => {
    composing.current = true
    enterAfterComposition.current = false
    if (!editingRef.current && !readOnly) startEdit('enter', 'keep')
  }, [readOnly, startEdit])

  const onCompositionEnd = useCallback(() => {
    composing.current = false
    if (readOnly || !editingRef.current) {
      idle()
      return
    }
    if (enterAfterComposition.current && editingRef.current) {
      enterAfterComposition.current = false
      finishEdit(true, false)
      step('Enter', false)
      swallowEnterUntil.current = performance.now() + TRAILING_ENTER_MS
    }
  }, [readOnly, idle, finishEdit, step])

  const onCopy = useCallback(
    (event: ReactClipboardEvent<HTMLTextAreaElement>) => {
      if (editingRef.current) return
      event.preventDefault()
      event.clipboardData.setData('text/plain', copyText())
      setNote(say('copied', rectSize(rectNorm(selRef.current.anchor, selRef.current.focus)).cells))
    },
    [copyText, say],
  )

  // 잘라내기는 없다 — 복사하지 않고 까닭만 알린다(지금 그리드 selOnCut 과 같다).
  const onCut = useCallback(
    (event: ReactClipboardEvent<HTMLTextAreaElement>) => {
      if (editingRef.current) return
      event.preventDefault()
      setNote(say('cut'))
    },
    [say],
  )

  const onPaste = useCallback(
    (event: ReactClipboardEvent<HTMLTextAreaElement>) => {
      if (editingRef.current) return
      event.preventDefault()
      pasteText(event.clipboardData.getData('text/plain'))
    },
    [pasteText],
  )

  const onBlur = useCallback(() => {
    if (editingRef.current && !composing.current) finishEdit(true, false)
  }, [finishEdit])

  // 화면이 숨을 때(Activity hidden — effect 정리) · 내릴 때: 열린 칸 편집은 칸 떠남과 같이 확정한다(숨은 표에서는 blur 가 오지
  // 않는 길이 있다 — 뒤로 가기 · Alt+←). 보일 때 숨기 직전 초점이 표에 있었으면 되돌린다. 정리는 한 번만 걸게 ref 로 부른다.
  const finishRef = useRef(finishEdit)
  useLayoutEffect(() => {
    finishRef.current = finishEdit
  }, [finishEdit])
  const focusedWhenHidden = useRef(false)
  useLayoutEffect(() => {
    const node = input.current
    if (focusedWhenHidden.current) {
      focusedWhenHidden.current = false
      node?.focus({ preventScroll: true })
    }
    return () => {
      focusedWhenHidden.current = node !== null && node.ownerDocument.activeElement === node
      if (editingRef.current) {
        composing.current = false
        finishRef.current(true, false)
      }
    }
  }, [])

  const cellAt = useCallback(
    (clientX: number, clientY: number): Cell | null => {
      const node = scroller.current
      if (!node) return null
      const box = node.getBoundingClientRect()
      const x = clientX - box.left
      const y = clientY - box.top
      const r = Math.floor((y + node.scrollTop - headH) / rowH)
      const absolute = x < frozenWidth ? x : x + node.scrollLeft
      const c = colAtX(lefts, absolute)
      if (y < headH) return { r: -1, c: Math.min(Math.max(c, 0), cols - 1) }
      return { r: Math.min(Math.max(r, 0), rows - 1), c: Math.min(Math.max(c, 0), cols - 1) }
    },
    [headH, rowH, frozenWidth, lefts, cols, rows],
  )

  const onPointerDown = useCallback(
    (event: ReactPointerEvent<HTMLDivElement>) => {
      if (event.button !== 0 || rows <= 0) return
      const target = event.target as HTMLElement
      if (target === input.current && editingRef.current) return
      event.preventDefault()
      if (editingRef.current) finishEdit(true, false)
      focusInput()
      if (target.classList.contains('cg-fill-handle') && !readOnly) {
        fillDrag.current = { id: event.pointerId, src: rectNorm(selRef.current.anchor, selRef.current.focus) }
        try {
          scroller.current?.setPointerCapture(event.pointerId)
        } catch {
          // 흉내 환경 — 끌기만 안 된다.
        }
        return
      }
      const head = target.closest('[role="columnheader"]')
      if (head) {
        sortBy(Number(head.getAttribute('aria-colindex')) - 1)
        return
      }
      const cell = cellAt(event.clientX, event.clientY)
      if (!cell) return
      if (cell.r < 0) {
        sortBy(cell.c)
        return
      }
      moveTo(cell, event.shiftKey)
      drag.current = { id: event.pointerId }
      try {
        scroller.current?.setPointerCapture(event.pointerId)
      } catch {
        // 흉내 환경 · 이미 놓은 손가락 — 끌기만 안 된다.
      }
    },
    [rows, cellAt, focusInput, finishEdit, sortBy, moveTo, readOnly],
  )

  const onPointerMove = useCallback(
    (event: ReactPointerEvent<HTMLDivElement>) => {
      const filling = fillDrag.current
      if (filling && filling.id === event.pointerId) {
        const cell = cellAt(event.clientX, event.clientY)
        if (!cell || cell.r < 0) return
        const plan = fillByHandle(filling.src, cell, store.keyCount)
        setFillPreview(plan && !('error' in plan) ? plan.span : null)
        return
      }
      if (!drag.current || drag.current.id !== event.pointerId) return
      const cell = cellAt(event.clientX, event.clientY)
      if (!cell || cell.r < 0) return
      const focus = selRef.current.focus
      if (focus.r !== cell.r || focus.c !== cell.c) setSelection({ anchor: selRef.current.anchor, focus: cell })
    },
    [cellAt, setSelection, store],
  )

  const onPointerUp = useCallback(
    (event: ReactPointerEvent<HTMLDivElement>) => {
      const filling = fillDrag.current
      if (filling && filling.id === event.pointerId) {
        fillDrag.current = null
        setFillPreview(null)
        const cell = cellAt(event.clientX, event.clientY)
        if (!cell || cell.r < 0 || event.type === 'pointercancel') return
        const plan = fillByHandle(filling.src, cell, store.keyCount)
        if (!plan) return
        if ('error' in plan) {
          setNote(say(plan.error === 'noSource' ? 'fillNoSource' : 'locked'))
          return
        }
        if (sendFill(plan)) setSelection({ anchor: { r: plan.span.r0, c: plan.span.c0 }, focus: { r: plan.span.r1, c: plan.span.c1 } })
        return
      }
      if (drag.current?.id === event.pointerId) drag.current = null
    },
    [cellAt, store, say, sendFill, setSelection],
  )

  // 두 번 누름 = 그 칸 편집(지금 값). 분류 칸 · 머리는 아무것도 하지 않는다(지금 egOnDoubleClick 과 같다).
  const onDoubleClick = useCallback(
    (event: ReactMouseEvent<HTMLDivElement>) => {
      const cell = cellAt(event.clientX, event.clientY)
      if (!cell || cell.r < 0 || cell.c < store.keyCount) return
      moveTo(cell, false)
      startEdit('edit', 'value')
    },
    [cellAt, store, moveTo, startEdit],
  )

  const frame = useRef(0)
  const onScroll = useCallback(() => {
    if (frame.current) return
    frame.current = requestAnimationFrame(() => {
      frame.current = 0
      const node = scroller.current
      if (node) setScroll({ top: node.scrollTop, left: node.scrollLeft })
    })
  }, [])
  useEffect(() => () => cancelAnimationFrame(frame.current), [])

  const first = Math.max(Math.floor(scroll.top / rowH) - overscan, 0)
  const last = Math.min(Math.ceil((scroll.top + view.height) / rowH) + overscan, rows - 1)
  const anchor = sel.anchor
  const rowElements = []
  for (let r = first; r <= last; r += 1) {
    const inRange = r >= rect.r0 && r <= rect.r1
    rowElements.push(
      <GridRow
        key={r}
        store={store}
        r={r}
        src={src(r)}
        rowH={rowH}
        headH={headH}
        widths={widths}
        lefts={lefts}
        frozen={frozen}
        total={total}
        selC0={inRange ? rect.c0 : -1}
        selC1={inRange ? rect.c1 : -2}
        activeC={r === anchor.r ? anchor.c : -1}
        gridId={gridId}
      />,
    )
  }

  const sortHint = say('sortHint')
  const heads = useMemo(() => {
    const out = []
    for (let c = 0; c < cols; c += 1) {
      const name = c < store.keyCount ? (store.shell.keyCols[c]?.label ?? store.shell.keyCols[c]?.name ?? '') : (store.shell.valueLabels?.[c - store.keyCount] ?? store.colName(c - store.keyCount))
      let className = c < store.keyCount ? 'cg-head-cell cg-key' : 'cg-head-cell cg-num'
      if (c < frozen) className += ' cg-frozen'
      if (c >= selC0 && c <= selC1) className += ' is-sel'
      const sorted = sort && sort.col === c ? sort.dir : null
      out.push(
        <div
          key={c}
          // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
          role="columnheader"
          aria-colindex={c + 1}
          aria-sort={sorted ? (sorted === 'asc' ? 'ascending' : 'descending') : undefined}
          title={sortHint || undefined}
          className={className}
          style={c < frozen ? { width: widths[c], left: lefts[c] } : { width: widths[c] }}
        >
          <span className="cg-head-label">{name}</span>
          {sorted ? <span className="cg-sort">{sorted === 'asc' ? '▲' : '▼'}</span> : null}
        </div>,
      )
    }
    return out
  }, [cols, store, frozen, selC0, selC1, widths, lefts, sort, sortHint])

  const editLeft = anchor.c < frozen ? scroll.left + (lefts[anchor.c] ?? 0) : (lefts[anchor.c] ?? 0)
  // 채우기 손잡이 — 고른 범위에 값 칸이 있고 고칠 수 있을 때만, 범위 오른쪽 아래 모서리.
  const showHandle = !readOnly && !editing && rows > 0 && selC1 >= store.keyCount
  const edgeLeft = (c: number) => (c < frozen ? scroll.left : 0) + (lefts[c] ?? 0) + (widths[c] ?? 0)
  const handleStyle = { left: edgeLeft(selC1) - 4, top: headH + (selR1 + 1) * rowH - 4 }
  const previewStyle = fillPreview
    ? {
        left: (fillPreview.c0 < frozen ? scroll.left : 0) + (lefts[fillPreview.c0] ?? 0),
        top: headH + fillPreview.r0 * rowH,
        width: edgeLeft(fillPreview.c1) - ((fillPreview.c0 < frozen ? scroll.left : 0) + (lefts[fillPreview.c0] ?? 0)),
        height: (fillPreview.r1 - fillPreview.r0 + 1) * rowH,
      }
    : null
  const editorStyle = {
    left: editLeft,
    top: headH + anchor.r * rowH,
    width: Math.max(widths[anchor.c] ?? VALUE_W, editing ? 120 : 0),
    height: rowH,
  }
  const activeName = anchor.c < store.keyCount ? (store.shell.keyCols[anchor.c]?.label ?? store.shell.keyCols[anchor.c]?.name ?? '') : store.colName(anchor.c - store.keyCount)
  const activeRowName = store.keyCount ? store.keyText(src(anchor.r), 0) : String(anchor.r + 1)

  const summary = useMemo(() => {
    void storeVersion
    const area = { r0: selR0, r1: selR1, c0: selC0, c1: selC1 }
    const size = rectSize(area)
    if (size.cells <= 1) return ''
    const c0 = Math.max(area.c0, store.keyCount)
    const valueCount = Math.max(area.c1 - c0 + 1, 0) * size.h
    if (size.cells > SUMMARY_LIMIT) return say('summaryCells', size.cells)
    const acc = summaryStart()
    for (let r = area.r0; r <= area.r1; r += 1) {
      for (let c = c0; c <= area.c1; c += 1) {
        const bad = store.badOf(src(r), c - store.keyCount)
        summaryAdd(acc, bad ? bad.text : store.value(src(r), c - store.keyCount))
      }
    }
    return summaryText(acc, size.cells, valueCount, store.fmtOf(0), texts as SummaryTexts)
    // 칸 값이 바뀌면(storeVersion) 다시 센다 — 저장소는 같은 객체라 판 수로 알린다.
    // oxlint-disable-next-line react/memo-dependencies
  }, [selR0, selR1, selC0, selC1, store, texts, storeVersion, say, src])

  const counts = status?.counts ?? store.counts()
  const sendWord = status && status.state !== 'idle' ? say(status.state) : ''
  const activeBad = anchor.c >= store.keyCount ? store.badOf(src(anchor.r), anchor.c - store.keyCount) : null
  const countsText = [
    counts.cells ? `${say('changesButton')} (${countText(counts.cells)})` : '',
    counts.errors ? say('errorCount', counts.errors) : '',
    sendWord,
    status?.toast ?? '',
  ]
    .filter(Boolean)
    .join(' · ')

  return (
    <div className={readOnly ? 'cg-root is-readonly' : 'cg-root'}>
      <div
        ref={scroller}
        className="cg-scroll"
        style={{ height: props.height ?? 480 }}
        onScroll={onScroll}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
        onDoubleClick={onDoubleClick}
      >
        <div
          className="cg-sizer"
          role="grid"
          aria-label={label}
          aria-rowcount={rows + 1}
          aria-colcount={cols}
          aria-readonly={readOnly}
          aria-multiselectable
          style={{ width: total, height: headH + rows * rowH }}
        >
          {/* oxlint-disable-next-line jsx-a11y/prefer-tag-over-role */}
          <div role="row" aria-rowindex={1} className="cg-head" style={{ height: headH, width: total }}>
            {heads}
          </div>
          {rowElements}
          {previewStyle ? <div className="cg-fill-preview" style={previewStyle} aria-hidden="true" /> : null}
          {showHandle ? <div className="cg-fill-handle" style={handleStyle} aria-hidden="true" data-testid="cg-fill-handle" /> : null}
          <textarea
            ref={input}
            className={editing ? 'cg-input is-editing' : 'cg-input'}
            style={editorStyle}
            aria-label={`${label} — ${activeRowName} · ${activeName}`}
            aria-activedescendant={`${gridId}-r${anchor.r}-c${anchor.c}`}
            aria-readonly={readOnly}
            autoComplete="off"
            autoCorrect="off"
            spellCheck={false}
            rows={1}
            onKeyDown={onKeyDown}
            onInput={onInput}
            onCompositionStart={onCompositionStart}
            onCompositionEnd={onCompositionEnd}
            onCopy={onCopy}
            onCut={onCut}
            onPaste={onPaste}
            onBlur={onBlur}
          />
        </div>
      </div>
      <div className="cg-status" aria-live="polite">
        {props.scope ? <span className="cg-status-scope">{props.scope}</span> : null}
        <span className="cg-status-summary">{summary}</span>
        <span className="cg-status-note">{activeBad ? `${activeBad.text} — ${errorText(activeBad.code, anchor.c - store.keyCount)}` : note}</span>
        <span className="cg-status-counts">{countsText}</span>
      </div>
    </div>
  )
}
