// Purpose: 설비 마스터 39칸 표 — 지금 grid.js 표 구획의 꼴.
// 칸 묶음 고르기(브라우저 저장소 capa.equipmentGrid.colSet 에 기억) · 저장 갈래
// 꼬리표 범례 · 고르기 칸(머리 = 모두 고르기, Shift 누름 = 범위) · 설비명 고정 칸(누르면 오른쪽 「호기 상세」) · 칸 · 목록에서 빼기.
// 머리를 누르면 정렬(설비명 자연 차례가 처음 차례 — grid/core/equip/sort.ts), 고른 줄이 있으면 불러오기 줄 자리에 띠
// 「선택 n대 · 값 넣기 ▾ · 일정 밀기 ▾ · 선택 n대 지우기 · 선택 풀기」(grid/core/equip/plan.ts 판정). 칸 고침 · 붙여넣기 ·
// 한꺼번에 고치기 · 지우기 · 되살리기는 지금 op 낱말 그대로 서버 편집본에 보낸다(결정 7). 줄은 가상 스크롤(줄 높이 고정).
// 설비명 칸에서 붙이면 붙인 설비명으로 줄을 맞대 옆 칸부터 펴고, 못 맞대거나 넣을 칸이 없으면 볼 칸 줄 위에 한 줄(지금 grid.js onPaste · showNote).
// 붙여넣기 op 를 보낸 뒤 답이 올 때까지 그 한 줄은 「붙여넣는 중 — n줄」. 편집 칸을 자판 · 고르기로 닫으면 초점이 표로 돌아온다.
// Tab 차례는 지금 grid.js 처럼 머리 줄(모두 고르기 · 정렬 단추) 다음 표 몸 정지 하나(tbody)이고, 칸 키 · 붙여넣기는 표 몸에서 일어난 것만 받는다.
import { useEffect, useLayoutEffect, useMemo, useRef, useState, useSyncExternalStore, type ClipboardEvent, type FocusEvent, type KeyboardEvent, type UIEvent } from 'react'
import { choiceOptions } from '../../grid/core/equip/choice.ts'
import { namePasteRefusal, parseClipboard, pasteRowsByName, planPaste } from '../../grid/core/equip/paste.ts'
import {
  applyLockText,
  lockedShiftCell,
  parseDays,
  type PlanRow,
  planSet,
  planShift,
  shiftIso,
  shiftLockText,
} from '../../grid/core/equip/plan.ts'
import { holdOrder } from '../../grid/core/equip/hold.ts'
import { nextSort, sortOrder, type ColSort } from '../../grid/core/equip/sort.ts'
import { appStore } from '../../state/app.ts'
import { pasteWholeCell, stripPasted } from '../../text/excelCsv.ts'
import { TOKENS } from '../../tokens/gen/tokens.ts'
import { useFitHeight } from '../../ui/fitHeight.ts'
import { Icon } from '../../ui/Icon.tsx'
import { keepGridView, takeGridView, type GridView } from './gridCarry.ts'
import { COLSET_KEY, DATE_PLACEHOLDER, DELETE_TIP, MT, SCOPE_LABELS, type GridPayload, type MasterColumn, type MasterRow } from './masterTypes.ts'
import { GridTip } from './GridTip.tsx'

// 줄 높이는 넉넉 단계(토큰 rowSteps.relaxed 34px — 아래 선 포함, UI-ACC-01). 머리는 두 줄 머리(「동 / 배치」)라 42px 그대로 —
// 지금 grid.js ensureVisible headH 42 · cells.css .emg-head 42px(34 이면 첫 줄 글이 범위 띠에 닿는다).
// 표 상자 높이 끝은 창 바닥까지(ui/fitHeight — 아래 틈 24 · 최소 360, 보드 답 D3-FIT 줄 2) — 재기 전 첫 값은 지금 .emg-box max-height
// min(70vh, 640px)(master.css). 그리는 줄 수는 그 높이에 보이는 줄 + 앞뒤 여유다.
export const ROW_PX = TOKENS.rowSteps.relaxed
export const HEAD_PX = 42
const FIRST_BOX_PX = 640
// 칸 폭 — 지금 equipment_master_grid_assets/grid.css 의 .emg-w-<칸 꼴>(서버 GridColumn.width 낱말 그대로) · 고르기 칸 .emg-w-chk ·
// 목록에서 빼기 칸 .emg-w-rm. 표는 고정 칸 폭(table-layout fixed + colgroup)이라 글이 길어도 칸이 늘지 않는다(지금 flex: none).
export const WIDTHS: Readonly<Record<string, number>> = { name: 150, short: 84, status: 84, date: 108, num: 76, text: 118, memo: 180 }
export const CHECK_W = 40
export const REMOVE_W = 36
// 좁은 창에서는 설비명 칸만 좁다(지금 grid.css @media (max-width: 640px) .emg-w-name).
export const NARROW_MEDIA = '(max-width: 640px)'
export const NARROW_NAME_W = 120
// 표 위 한 줄이 걷히는 때(지금 grid.js showNote 의 6초).
export const NOTE_MS = 6000

/** 굴림 자리 하나 — 조상 요소 · 세로 · 가로. */
type ScrollSpot = readonly [Element, number, number]

/** 요소의 조상들(문서 뿌리까지) 굴림 자리. */
function scrollSpots(from: Element | null): ScrollSpot[] {
  const out: ScrollSpot[] = []
  for (let el = from?.parentElement ?? null; el; el = el.parentElement) out.push([el, el.scrollTop, el.scrollLeft])
  return out
}

/** 적어 둔 굴림 자리로 되돌린다(바뀐 것만). */
function restoreScroll(spots: readonly ScrollSpot[]): void {
  for (const [el, top, left] of spots) {
    if (el.scrollTop !== top) el.scrollTop = top
    if (el.scrollLeft !== left) el.scrollLeft = left
  }
}

/** 창이 NARROW_MEDIA 에 드는지 — 창 폭이 바뀌면 다시 그린다. */
function subscribeNarrow(on: () => void): () => void {
  const query = typeof window.matchMedia === 'function' ? window.matchMedia(NARROW_MEDIA) : null
  if (!query) return () => undefined
  query.addEventListener('change', on)
  return () => query.removeEventListener('change', on)
}
const narrowNow = (): boolean => typeof window.matchMedia === 'function' && window.matchMedia(NARROW_MEDIA).matches
const useNarrow = (): boolean => useSyncExternalStore(subscribeNarrow, narrowNow, () => false)

function readColSet(): string | null {
  try {
    return window.localStorage.getItem(COLSET_KEY)
  } catch {
    return null
  }
}

function writeColSet(value: string): void {
  try {
    window.localStorage.setItem(COLSET_KEY, value)
  } catch {
    // 저장소가 막힌 창(시크릿 · 미리보기)에서는 기억하지 않는다.
  }
}

export function lockOf(row: MasterRow, col: number, lockSets: Record<string, number[]>): string | null {
  if (row.tag === 'deleted') return 'deleted'
  for (const kind of row.locks ?? []) if (lockSets[kind]?.includes(col)) return kind
  return null
}

function cellTip(row: MasterRow, col: number, column: MasterColumn | undefined, reasons: Record<string, string>, lock: string | null): string {
  const key = String(col)
  const parts: string[] = []
  const error = row.errors?.[key]
  const warn = row.warns?.[key]
  const changed = row.changed?.[key]
  if (error !== undefined) parts.push(`오류: ${error}`)
  if (warn !== undefined) parts.push(`확인: ${warn}`)
  if (lock) parts.push(reasons[lock] ?? '')
  if (changed !== undefined) parts.push(`저장본: ${changed || '(빈칸)'}`)
  if (column?.help) parts.push(column.help)
  return parts.filter(Boolean).join('\n')
}

/** 편집 칸이 서면 초점을 준다(칸을 열 때만). */
function focusOnMount(element: HTMLInputElement | HTMLSelectElement | null): void {
  element?.focus()
}

/** 초점을 문서로 떨구되 크롬의 다음 Tab · Shift+Tab 출발점은 이 칸 자리에 둔다 — 크롬은 blur 뒤 뗀 칸 자리에서 다음 · 앞 Tab 정지를
 *  찾는다. 칸은 초점을 받지 않는 칸이라 그동안만 tabindex 를 단다(굴리지 않음). */
function dropFocusAt(element: HTMLElement): void {
  element.tabIndex = -1
  element.focus({ preventScroll: true })
  element.blur()
  element.removeAttribute('tabindex')
}

type Ops = (ops: Record<string, unknown>[]) => unknown

export function MasterGrid(props: {
  grid: GridPayload
  rows: MasterRow[]
  onOps: Ops
  readOnly: boolean
  openId: string | null
  onOpen: (id: string) => void
  onUnload: (ids: string[]) => void
  onRefuse: (text: string) => void
  /** 고른 줄이 생기고 사라질 때 — 그동안 불러오기 줄 · 메뉴는 숨고 띠가 그 자리에 선다(지금 html[data-emg-sel]). */
  onSelecting?: (on: boolean) => void
  /** Ctrl+Z — 오른쪽 「한 단계 되돌리기」 와 같은 창구(…/undo: 표 단계가 없으면 일괄 삭제 되살리기 · 적용 전 비가동 편집 먼저
   * 넣기)를 탄다. 단추처럼 단계 수로 막지 않는다 — 일괄 삭제 되살리기는 표 단계가 0 일 때 서는 길이다. */
  onUndo?: () => void
  /** 이 줄을 보이는 맨 위로 굴린다 — 「호기 추가」 뒤 넣은 호기(지금 grid.js — 표를 그 줄로 굴려 열림 · 새 호기 표지 줄이 맨 위).
   *  `seq` 가 오를 때마다 한 번. */
  reveal?: { id: string; seq: number } | null
  /** 정렬해 둔 줄 차례를 다시 지을 때마다 오른다 — 불러오기 · 저장 · 다시 열기(쌍 옮김 · 남의 저장) · 모두 버리기 · 가져오기(편집본 전체를
   *  들인 때). 칸 고침 · 되돌리기 · 「저장 전 변경」 고르기는 올리지 않는다(grid-25 master-row-hold (가) — 줄 차례 붙듦). */
  orderGen?: number
  /** 설비 마스터 편집본의 모든 설비명(불러오기 재료 names) — 설비명 칸에 붙인 표에 없는 이름이 마스터 어디에도 없는지(새 호기 줄 —
   *  views-18) · 불러오지 않았을 뿐인지(지금 거절 한 줄) 가른다. 없으면 모든 없는 이름을 지금처럼 거절한다. */
  masterNames?: readonly string[] | undefined
}) {
  const { grid, rows, onOps, readOnly, onRefuse, onSelecting, reveal } = props
  const columns = grid.columns
  const [colSet, setColSetState] = useState<string>(() => readColSet() ?? '')
  const [sort, setSort] = useState<ColSort | null>(null)
  const [selected, setSelected] = useState<ReadonlySet<string>>(() => new Set())
  const [anchor, setAnchor] = useState<string | null>(null)
  const [cursor, setCursor] = useState<{ r: number; c: number }>({ r: 0, c: -1 })
  const [editing, setEditing] = useState<string | null>(null)
  const [scroll, setScroll] = useState(0)
  const [note, setNote] = useState('')
  const noteTimer = useRef<number | null>(null)
  // 진행 한 줄(붙여넣는 중)의 차례 — 0 이면 지금 한 줄은 진행 한 줄이 아니다(지금 grid.js S.noteSeq). pasteSeq 는 보낸 붙여넣기 차례.
  const noteSeq = useRef(0)
  const pasteSeq = useRef(0)
  // 표 몸의 Tab 정지(tbody — 지금 grid.js 표 몸 로빙 정지처럼 머리 줄 다음). 편집 칸을 Escape · Enter · 고르기로 닫으면 칸이 내려간 뒤
  // 초점을 이 정지로 돌린다(지금 grid.js S.wantFocus) — 자판으로 이어 옮기고 붙인다.
  const stopRef = useRef<HTMLTableSectionElement>(null)
  const wantFocus = useRef(false)
  // 표 몸에 초점이 든 적이 있나 — 지금 grid.js S.focus(표 몸 칸(data-col)에 든 초점이 적고 지우지 않음). 줄 고르기 칸 · 목록에서 빼기
  // 칸에 든 초점은 세지 않는다. 머리 줄 끝 빈 칸(dropRef)은 그런 적 없는 표에서 고르기 칸을 누를 때 Tab 출발점으로 쓴다(leaveCheck).
  const bodyFocused = useRef(false)
  const dropRef = useRef<HTMLTableCellElement>(null)
  useEffect(
    () => () => {
      if (noteTimer.current !== null) window.clearTimeout(noteTimer.current)
    },
    [],
  )
  const body = useRef<HTMLDivElement>(null)
  // 쌍 옮김으로 다시 선 표 — 앞 표의 굴림 · 고른 칸을 잇는다(gridCarry). 이 표가 선 쌍은 처음 그릴 때의 쌍이다.
  const [origin] = useState<{ pair: string; carried: GridView | null }>(() => {
    const now = appStore.getState().equipment
    const pair = now ? `${now.scenario}:${now.revision ?? ''}` : ''
    return { pair, carried: takeGridView(pair) }
  })
  const [cursorCarried, setCursorCarried] = useState(false)

  const nameCol = columns.findIndex((column) => column.kind === 'name')
  const set = grid.colSets.find((item) => item[0] === colSet) ?? grid.colSets[0]
  const visible = useMemo(
    () => (set ? set[3] : columns.map((_column, k) => k)).filter((k) => columns[k] && columns[k]?.kind !== 'name'),
    [set, columns],
  )
  // 정렬해 둔 줄 차례(grid-25 master-row-hold (가)) — 머리를 누른 때 · 불러오기 · 저장 · 다시 열기(orderGen)에 짓고, 그 사이 칸을 고쳐도
  // 줄 차례 · ▲ 표지 그대로(범용 편집 표 ViewState 꼴). 붙든 차례에 없는 줄(새 호기 · 이름을 바꿔 id 가 바뀐 줄)만 그 정렬로 셈한 자리에
  // 끼운다(holdOrder). 정렬하지 않은 처음 차례(설비명 자연 차례)는 지금 그대로 — 설비명은 표에서 고칠 수 없어 칸 고침에 줄이 뛰지 않는다.
  const orderGen = props.orderGen ?? 0
  const holdKey = sort ? `${orderGen}|${sort.col}|${sort.dir}` : null
  const [held, setHeld] = useState<{ key: string; ids: readonly string[] } | null>(null)
  const ordered = useMemo(() => {
    const names = nameCol >= 0 ? rows.map((row) => String(row.values[nameCol] ?? '')) : null
    let order = rows.map((_row, index) => index)
    if (sort) {
      const column = columns[sort.col]
      const kind = column ? (column.sort ?? column.kind) : 'text'
      const values = sort.col === nameCol && names ? names : rows.map((row) => String(row.values[sort.col] ?? ''))
      order = sortOrder(values, sort.dir, kind, names)
    } else if (names) order = sortOrder(names, null, 'name', names)
    const fresh = order.map((index) => rows[index]).filter((row): row is MasterRow => Boolean(row))
    if (!holdKey || !held || held.key !== holdKey) return fresh
    const byId = new Map(fresh.map((row) => [row.id, row]))
    return holdOrder(held.ids, fresh.map((row) => row.id))
      .map((id) => byId.get(id))
      .filter((row): row is MasterRow => Boolean(row))
  }, [rows, sort, columns, nameCol, holdKey, held])
  // 보인 차례를 붙든 차례로 적는다 — 다음 칸 고침 답이 이 차례를 지킨다(머리 누름 · orderGen 이 열쇠를 바꾸면 새로 셈한 차례가 적힘).
  // 그리는 동안 고침(앞 그림 정보 지키기 — React 의 상태 맞춤 꼴): 같은 차례면 다시 적지 않아 한 번에 멈춘다.
  if (holdKey) {
    if (!held || held.key !== holdKey || held.ids.length !== ordered.length || held.ids.some((id, k) => id !== ordered[k]?.id)) {
      setHeld({ key: holdKey, ids: ordered.map((row) => row.id) })
    }
  } else if (held) setHeld(null)
  const live = useMemo(() => ordered.filter((row) => row.tag !== 'deleted'), [ordered])
  // 이은 자리 — 줄이 서면(다시 연 편집본의 불러온 목록) 한 번 그 줄 · 칸으로(그리는 동안 고침 — 앞 값으로 다시 맞춤), 굴림은 그린 뒤.
  const carried = origin.carried
  if (carried && !cursorCarried && ordered.length) {
    setCursorCarried(true)
    const at = carried.rowId ? ordered.findIndex((row) => row.id === carried.rowId) : -1
    if (at >= 0) setCursor({ r: at, c: carried.col })
  }
  const scrolled = useRef(false)
  useLayoutEffect(() => {
    const element = body.current
    if (!carried || scrolled.current || !element || !ordered.length) return
    scrolled.current = true
    // 굴리면 onScroll 이 화면 값(scroll)을 맞춘다.
    element.scrollLeft = carried.left
    element.scrollTop = carried.top
  }, [carried, ordered])
  // 내려갈 때 지금 자리를 적어 둔다(다음 표가 다른 쌍이면 잇는다).
  const view = useRef<{ rowId: string | null; col: number }>({ rowId: null, col: -1 })
  useEffect(() => {
    view.current = { rowId: ordered[cursor.r]?.id ?? null, col: cursor.c }
  }, [ordered, cursor])
  useLayoutEffect(() => {
    const element = body.current
    const pair = origin.pair
    return () => {
      keepGridView({ pair, ...view.current, left: element?.scrollLeft ?? 0, top: element?.scrollTop ?? 0 })
    }
  }, [origin.pair])
  // 굴릴 줄이 차례에 서면(바뀐 줄을 받은 뒤) 한 번 굴린다.
  const revealed = useRef(0)
  useLayoutEffect(() => {
    if (!reveal || reveal.seq === revealed.current) return
    const at = ordered.findIndex((row) => row.id === reveal.id)
    const element = body.current
    if (at < 0 || !element) return
    revealed.current = reveal.seq
    element.scrollTop = at * ROW_PX
    setScroll(element.scrollTop)
  }, [reveal, ordered])
  const picked = useMemo(() => live.filter((row) => selected.has(row.id)), [live, selected])
  const selecting = picked.length > 0
  // 그리기 전에 알린다 — 띠가 선 첫 그림에 불러오기 줄이 아직 보여 둘이 겹치는 한 장이 없게(지금 html[data-emg-sel] 은 같은 회차).
  useLayoutEffect(() => {
    onSelecting?.(selecting)
  }, [selecting, onSelecting])
  useEffect(() => () => onSelecting?.(false), [onSelecting])
  const fitted = useFitHeight(body, true)
  const start = Math.max(0, Math.floor(scroll / ROW_PX) - 4)
  const end = Math.min(ordered.length, start + Math.ceil(Math.max(fitted ?? 0, FIRST_BOX_PX) / ROW_PX) + 8)
  const narrow = useNarrow()
  const width = (col: number) => {
    const kind = columns[col]?.width ?? 'text'
    if (kind === 'name' && narrow) return NARROW_NAME_W
    return WIDTHS[kind] ?? WIDTHS['text'] ?? 118
  }
  // 잠긴 칸 — 열람 등급은 모든 칸이 잠긴다(지금 read_only_data 의 잠금 갈래 grade).
  const locked = (row: MasterRow, col: number): string | null => (readOnly ? 'grade' : lockOf(row, col, grid.lockSets))
  const editable = (row: MasterRow, col: number) => col !== nameCol && locked(row, col) === null
  // 고르기 칸 선택지 — 층은 그 줄의 동으로 좁힌다(optionsBy — 지금 grid.js choiceOptions).
  const choices = (row: MasterRow, column: MasterColumn) => choiceOptions(columns, column, (k) => row.values[k], row.values[columns.indexOf(column)] ?? '')

  const pickColSet = (key: string) => {
    setColSetState(key)
    writeColSet(key)
    setEditing(null)
  }

  const toggleRow = (id: string, shift: boolean) => {
    const index = live.findIndex((row) => row.id === id)
    const on = !selected.has(id)
    const next = new Set(selected)
    const from = anchor ? live.findIndex((row) => row.id === anchor) : -1
    if (shift && from >= 0 && index >= 0) {
      for (let k = Math.min(from, index); k <= Math.max(from, index); k += 1) {
        const row = live[k]
        if (!row) continue
        if (on) next.add(row.id)
        else next.delete(row.id)
      }
    } else if (on) next.add(id)
    else next.delete(id)
    setSelected(next)
    setAnchor(id)
  }
  const allPicked = live.length > 0 && live.every((row) => selected.has(row.id))

  const commit = (row: MasterRow, col: number, text: string) => {
    setEditing(null)
    if ((row.values[col] ?? '') === text) return
    onOps([{ op: 'cell', id: row.id, col: columns[col]?.name, text }])
  }
  // 편집 칸을 자판(Escape · Enter)이나 고르기로 닫았다 — 칸이 내려간 뒤 표 몸 정지에 초점(지금 grid.js commitEdit · Escape 의 S.wantFocus).
  // 칸이 선 채 초점을 옮기면 onBlur 가 한 번 더 commit 하므로 그린 뒤에 옮긴다. 다른 곳을 눌러 빠진 초점(blur)은 돌리지 않는다.
  const closeByKey = () => {
    wantFocus.current = true
  }
  useLayoutEffect(() => {
    if (editing !== null || !wantFocus.current) return
    wantFocus.current = false
    stopRef.current?.focus({ preventScroll: true })
  }, [editing])

  // 칸 키 · 붙여넣기를 받는 곳 — 지금 grid.js 는 표 몸(body)에 귀를 달고 칸(data-col)에서 일어난 것만 받는다. 표 몸 정지(tbody) 자체와
  // 표 몸 칸이면 받고, 머리 줄(모두 고르기 · 정렬 단추) · 줄 고르기 칸 · 목록에서 빼기 칸 · 표 상자 자체는 받지 않는다(브라우저 기본 —
  // Space 고름 · Enter 정렬 · Tab 옮김). 크롬은 초점이 든 표 안에 선택 영역(값 칸을 누를 때 생긴 글자 자리)이 있으면 그 시작 칸에서
  // 붙여넣기를 쏜다 — 값 칸을 눌렀다 닫고 ← 로 설비명 칸에 온 붙여넣기는 그 값 칸(TD)에서 뜬다.
  const fromBody = (target: EventTarget) => {
    const stop = stopRef.current
    if (!stop || !(target instanceof Element)) return false
    if (target === stop) return true
    const cell = target.closest('td')
    return cell !== null && stop.contains(cell) && !cell.classList.contains('eqm-check-cell') && !cell.classList.contains('eqm-rm-cell')
  }
  // Tab 으로 표 몸 정지에 들면 크롬은 초점 사건 전에 화면보다 큰 정지(tbody)를 보이려고 표 상자(첫 줄이 머리 줄 밑에 숨음)와 페이지를
  // 굴린다 — 지금 grid.js 정지는 보이는 칸 단추 하나라 굴리지 않는다. Tab 키가 눌린 때(굴리기 전) 정지 조상들의 굴림 자리를 적어 두고 그
  // Tab 으로 정지에 초점이 들면 같은 일 안(그리기 전)에 그 자리로 되돌린다. 마우스 · 스크립트(preventScroll) 초점은 굴리지 않아 건드리지 않는다.
  const tabScroll = useRef<ScrollSpot[] | null>(null)
  useEffect(() => {
    const onTab = (event: globalThis.KeyboardEvent) => {
      if (event.key !== 'Tab') return
      const kept = scrollSpots(stopRef.current)
      tabScroll.current = kept
      window.setTimeout(() => {
        if (tabScroll.current === kept) tabScroll.current = null
      }, 0)
    }
    document.addEventListener('keydown', onTab, true)
    return () => document.removeEventListener('keydown', onTab, true)
  }, [])
  const onGridFocus = (event: FocusEvent<HTMLDivElement>) => {
    if (fromBody(event.target)) bodyFocused.current = true
    keepScroll(event)
  }
  // 줄 고르기 칸을 마우스로 눌렀다 — 지금 grid.js toggleRow → paintWindow 는 표 몸을 지우고 다시 그려 초점이 고르기 칸에 남지 않는다
  // (hadFocus). 표 몸에 초점이 든 적이 있으면(S.focus) 그 칸으로 돌린다(focusTarget — 여기서는 커서를 그린 표 몸 정지). 없으면 초점이
  // 문서로 떨어지고 크롬의 Tab 출발점은 지운 표 몸 맨 앞에 남는다 — Tab 은 표 몸 정지, Shift+Tab 은 머리 줄 마지막 정렬 단추이고 붙여넣기는
  // 받지 않는다. 여기서는 머리 줄 끝 빈 칸(마지막 정렬 단추와 표 몸 정지 사이)에서 초점을 떨궈 출발점을 그 자리에 둔다.
  const leaveCheck = () => {
    const stop = stopRef.current
    if (!stop || !stop.contains(document.activeElement)) return
    if (bodyFocused.current) stop.focus({ preventScroll: true })
    else if (dropRef.current) dropFocusAt(dropRef.current)
  }
  const keepScroll = (event: FocusEvent<HTMLDivElement>) => {
    const kept = tabScroll.current
    if (!kept || event.target !== stopRef.current) return
    tabScroll.current = null
    restoreScroll(kept)
  }

  const onKey = (event: KeyboardEvent<HTMLDivElement>) => {
    if (editing !== null) return
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'z') {
      event.preventDefault()
      props.onUndo?.()
      return
    }
    if (!fromBody(event.target)) return
    const at = visible.indexOf(cursor.c)
    // 칸 옮김은 화살표만 — Tab · Shift+Tab 은 지금 grid.js 처럼 막지 않아 표 몸 정지에서 다음 · 앞 Tab 정지로 나간다.
    const moves: Record<string, [number, number]> = { ArrowDown: [1, 0], ArrowUp: [-1, 0], ArrowRight: [0, 1], ArrowLeft: [0, -1] }
    const step = moves[event.key]
    if (step) {
      event.preventDefault()
      const r = Math.min(Math.max(cursor.r + step[0], 0), Math.max(ordered.length - 1, 0))
      const next = Math.min(Math.max(at + step[1], -1), visible.length - 1)
      setCursor({ r, c: next < 0 ? -1 : (visible[next] ?? cursor.c) })
      const element = body.current
      if (element) {
        // 지금 ensureVisible — 위로 벗어나면 그 줄이 맨 위, 아래로 벗어나면 머리 줄 아래 끝에 그 줄이 닿게.
        const top = r * ROW_PX
        if (top < element.scrollTop) element.scrollTop = top
        else if (top + ROW_PX + HEAD_PX > element.scrollTop + element.clientHeight) element.scrollTop = top + ROW_PX + HEAD_PX - element.clientHeight
      }
      return
    }
    const row = ordered[cursor.r]
    if (!row) return
    if (cursor.c < 0) {
      if (event.key === 'Enter') props.onOpen(row.id)
      if (event.key === ' ') {
        event.preventDefault()
        if (row.tag === 'deleted') onOps([{ op: 'restore', ids: [row.id] }])
        else toggleRow(row.id, event.shiftKey)
      }
      return
    }
    if (event.key === 'Enter' || event.key === 'F2') {
      event.preventDefault()
      if (editable(row, cursor.c)) setEditing(`${row.id}:${cursor.c}`)
      return
    }
    if (event.key === 'Delete' || event.key === 'Backspace') {
      event.preventDefault()
      if (editable(row, cursor.c)) commit(row, cursor.c, '')
    }
  }

  // 표 위 한 줄(지금 grid.js showNote — 설비명 칸 붙여넣기 거절 · 칸 수 상한 · 잠긴 칸 까닭 · 붙여넣는 중): 새 줄이 앞 줄을 갈고 6초 뒤
  // 걷힌다. `seq` 를 주면 진행 한 줄 — 그 붙여넣기의 답이 오면 걷는다(sendPaste).
  const showNote = (text: string, seq = 0) => {
    if (noteTimer.current !== null) window.clearTimeout(noteTimer.current)
    noteSeq.current = seq
    setNote(text)
    noteTimer.current = window.setTimeout(() => {
      noteTimer.current = null
      noteSeq.current = 0
      setNote('')
    }, NOTE_MS)
  }
  const closeNote = () => {
    if (noteTimer.current !== null) window.clearTimeout(noteTimer.current)
    noteTimer.current = null
    noteSeq.current = 0
    setNote('')
  }
  // 붙여넣기 op 를 보낸다 — 지금 grid.js 처럼 한 줄을 「붙여넣는 중 — n줄」(n = 붙인 글 줄 수)로 갈고, 답이 오면(op 창구가 바뀐 줄을
  // 덮은 뒤) 그 한 줄이 아직 진행 한 줄이면 걷는다. 그 사이 다른 한 줄(거절 등)이 갈았으면 둔다.
  const sendPasteOps = (ops: Record<string, unknown>[], lines: number) => {
    pasteSeq.current += 1
    const seq = pasteSeq.current
    showNote(MT.pasting(lines), seq)
    void Promise.resolve(onOps(ops)).then(() => {
      if (noteSeq.current !== 0 && noteSeq.current <= seq) closeNote()
    })
  }
  const sendPaste = (op: Record<string, unknown>, lines: number) => sendPasteOps([op], lines)
  const knownNames = useMemo(() => (props.masterNames ? new Set(props.masterNames.map((name) => name.trim())) : null), [props.masterNames])

  // 설비명 칸에서 붙이기 — 지금 grid.js onPaste 의 설비명 갈래. 한 칸이면 붙이지 않고 한 줄. 설비명 옆 칸까지 붙였으면(엑셀에서 설비명
  // 열부터 잡은 꼴) 줄은 보이는 차례가 아니라 붙인 설비명으로 불러온 줄(지운 줄 밖)에 맞대고(pasteRowsByName) 설비명 열은 열쇠라
  // 세지 않는다 — 하나라도 못 맞대면 보내지 않고 한 줄. 설비명만 붙였으면 설비명 칸부터 펴 넣을 칸이 없다.
  const pasteOnName = (event: ClipboardEvent<HTMLDivElement>) => {
    const pasted = parseClipboard(event.clipboardData.getData('text/plain'))
    const matrix = pasted && stripPasted(pasted)
    event.preventDefault()
    if (!matrix) {
      showNote(MT.namePaste)
      return
    }
    const at = live.findIndex((row) => row.id === ordered[cursor.r]?.id)
    if (at < 0 || nameCol < 0) return
    const order = [nameCol, ...visible]
    let rowIds = live.map((row) => row.id)
    let block: (readonly string[])[] = matrix
    let from = { row: at, col: 0 }
    // 붙인 새 이름 줄(views-18 paste-new-unit (가)) — 설비 마스터 어디에도 없는 이름은 거절하지 않고 새 호기 줄로(서버 paste_new op —
    // 「호기 추가」 와 같은 이름 판정, 필수 칸이 빈 줄은 오류 칸으로 남아 저장을 막음). 마스터에는 있으나 불러오지 않은 이름은 지금
    // 거절 한 줄 그대로(「찾기 칸으로 불러온 뒤 다시」 — held_part).
    let fresh: (readonly string[])[] = []
    if (matrix.some((line) => line.length > 1)) {
      const matched = pasteRowsByName(
        matrix,
        live.map((row) => [row.id, row.values[nameCol]] as const),
      )
      const freshNames = new Set(matched.missing.filter((name) => Boolean(name) && knownNames !== null && !knownNames.has(name)))
      const refusal = namePasteRefusal({ ...matched, missing: matched.missing.filter((name) => !freshNames.has(name)) })
      if (refusal) {
        showNote(refusal)
        return
      }
      const isFresh = (line: readonly string[]) => freshNames.has(String(line[0] ?? '').trim())
      fresh = matrix.filter(isFresh)
      rowIds = matched.ids
      block = matrix.filter((line) => !isFresh(line)).map((line) => line.slice(1))
      from = { row: 0, col: 1 }
    }
    // 새 호기 줄 초안 — 39칸 글(계약 차례 = 표 칸 차례), 붙인 칸은 설비명 열부터 보이는 칸 차례로.
    const freshOp = fresh.length
      ? {
          op: 'paste_new',
          drafts: fresh.map((line) => {
            const texts = columns.map(() => '')
            order.forEach((k, index) => {
              if (index < line.length) texts[k] = String(line[index] ?? '').trim()
            })
            return texts
          }),
        }
      : null
    const byName = new Map(order.map((k) => [columns[k]?.name ?? '', k]))
    const byId = new Map(live.map((row) => [row.id, row]))
    const limit = grid.limits?.pasteCells ?? 5000
    const plan = planPaste(
      block,
      from.row,
      from.col,
      rowIds,
      order.map((k) => columns[k]?.name ?? ''),
      (id, name) => {
        const row = byId.get(id)
        const k = byName.get(name)
        return row !== undefined && k !== undefined && editable(row, k)
      },
      limit,
    )
    if (plan.tooMany) {
      showNote(MT.pasteTooMany(limit))
      return
    }
    if (freshOp) {
      // 맞댄 줄 펴기 + 새 호기 줄을 한 요청에(새 줄을 뒤에 — 한 답의 결과 글은 끝 op 의 것이라 「새 호기 n대를 붙여 넣었습니다」 가 선다,
      // 되돌리기 단계는 op 마다).
      const pasteOp = plan.count ? [{ op: 'paste', ids: plan.ids, cols: plan.cols, rows: plan.rows, cut: plan.cut, skipped: plan.skipped }] : []
      sendPasteOps([...pasteOp, freshOp], matrix.length)
      return
    }
    // 넣을 칸이 하나도 없으면 보내지 않고 처음 만난 잠금의 까닭(지금 lockNote), 까닭이 없으면 설비명 한 줄.
    if (!plan.count) {
      for (const id of plan.ids) {
        const row = byId.get(id)
        for (const name of plan.cols) {
          const k = byName.get(name)
          const lock = row !== undefined && k !== undefined ? locked(row, k) : null
          const why = lock ? grid.lockReasons[lock] : ''
          if (why) {
            showNote(why)
            return
          }
        }
      }
      showNote(MT.namePaste)
      return
    }
    sendPaste({ op: 'paste', ids: plan.ids, cols: plan.cols, rows: plan.rows, cut: plan.cut, skipped: plan.skipped }, matrix.length)
  }

  const onPaste = (event: ClipboardEvent<HTMLDivElement>) => {
    if (editing !== null) return
    // 지금 grid.js 는 표 몸 칸(data-col)에서 일어난 붙여넣기만 받는다 — 머리 줄 · 고르기 칸 · 목록에서 빼기 칸 · 표 상자에서 뜬 것은
    // 받지 않는다(fromBody). 받으면 사건이 뜬 칸이 아니라 커서 칸을 따른다(표 몸 정지 · 선택 영역 시작 칸에서 떠도).
    if (!fromBody(event.target)) return
    if (cursor.c < 0) {
      // 커서가 설비명 칸이면 설비명 갈래. 열람 등급도 이 갈래를 탄다(지금 onPaste 는 등급으로 거르지 않는다) — 모든 칸이 잠겨
      // (locked → grade) 한 칸이면 설비명 한 줄, 맞는 덩이면 등급 까닭, 못 찾은 이름이면 거절 글.
      pasteOnName(event)
      return
    }
    if (readOnly) return
    const pasted = parseClipboard(event.clipboardData.getData('text/plain'))
    const matrix = pasted && stripPasted(pasted)
    if (!matrix) return
    event.preventDefault()
    const limit = grid.limits?.pasteCells ?? 5000
    const plan = planPaste(
      matrix,
      cursor.r,
      visible.indexOf(cursor.c),
      ordered.map((row) => row.id),
      visible.map((k) => columns[k]?.name ?? ''),
      (id, name) => {
        const row = ordered.find((item) => item.id === id)
        const k = columns.findIndex((column) => column.name === name)
        return Boolean(row) && k >= 0 && editable(row as MasterRow, k)
      },
      limit,
    )
    if (plan.tooMany) {
      onRefuse(`한 번에 붙일 수 있는 칸은 ${limit.toLocaleString()}칸입니다 — 나눠 붙여넣으세요.`)
      return
    }
    if (plan.ids.length) sendPaste({ op: 'paste', ids: plan.ids, cols: plan.cols, rows: plan.rows }, matrix.length)
  }

  const headCell = (k: number, extra?: string) => {
    const column = columns[k]
    if (!column) return null
    const shown = sort ?? { col: nameCol, dir: 'asc' as const }
    const mark = sort && sort.col === k ? (sort.dir === 'asc' ? ' ▲' : ' ▼') : ''
    return (
      <th
        key={k}
        data-sticky={extra === 'name' ? 'name' : undefined}
        data-scope={column.scope}
        aria-sort={shown.col === k ? (shown.dir === 'asc' ? 'ascending' : 'descending') : undefined}
      >
        <button type="button" className="eqm-head" title={`${column.help || ''} · 눌러서 정렬`} onClick={() => setSort(nextSort(sort, k, nameCol))}>
          <span>
            {column.name}
            {mark}
          </span>
          {SCOPE_LABELS[column.scope] ? <small>{SCOPE_LABELS[column.scope]}</small> : null}
        </button>
      </th>
    )
  }

  return (
    // 글자 언어 ko — 지금 설비 마스터 표 부품 뿌리(grid.html <div class="emg" lang="ko">)와 같다(문서는 en).
    <div className="eqm-gridbox" lang="ko">
      {picked.length ? (
        <SelectionBand
          grid={grid}
          rows={picked}
          readOnly={readOnly}
          editable={editable}
          locked={locked}
          onOps={onOps}
          onClear={() => {
            setSelected(new Set())
            setAnchor(null)
          }}
        />
      ) : null}
      {/* 볼 칸 줄과 그 위에 뜨는 한 줄(지금 .emg-note.is-float — 흐름 밖이라 표를 밀지 않는다). */}
      <div className="eqm-barwrap">
        <div className="eqm-bar">
          {/* oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 칸 묶음 단추 묶음(지금 grid.js emg-seg) */}
          <div className="eqm-seg" role="group" aria-label="볼 칸 묶음" data-testid="equipment_master_colset">
            {grid.colSets.map(([key, label, tip]) => (
              <button key={key} type="button" title={tip} aria-pressed={key === (set?.[0] ?? '')} onClick={() => pickColSet(key)}>
                {label}
              </button>
            ))}
          </div>
          <div className="eqm-legend">
            <span className="eqm-scope" data-scope="scenario" title={`${grid.scenario.name || '지금 설비 시나리오'}에만 저장`}>
              시나리오
            </span>
            <span
              className="eqm-scope"
              data-scope="layout"
              title={grid.scenario.official === false ? `${grid.scenario.name || '지금 설비 시나리오'}에만 저장(공식과 다른 것만)` : '공식 배치에 저장'}
            >
              배치
            </span>
            <span className="eqm-scope" title="모든 설비 시나리오에 함께 저장">
              공통
            </span>
          </div>
        </div>
        <output className="eqm-grid-note" hidden={!note} data-testid="equipment_grid_note">
          {note ? (
            <>
              <span>{note}</span>
              <button type="button" className="eqm-icon" aria-label={MT.closeNote} title={MT.closeNote} onClick={closeNote}>
                <Icon name="close" />
              </button>
            </>
          ) : null}
        </output>
      </div>
      {/* 키 · 붙여넣기 귀는 표에 달고 받는 곳은 fromBody 가 가린다. Tab 정지는 표 상자가 아니라(-1 — 초점은 받되 Tab 이 서지 않음) 머리 줄 다음의 표 몸(tbody)이다. */}
      <div
        className="eq-grid"
        role="grid"
        aria-label="설비 마스터"
        aria-rowcount={ordered.length + 1}
        tabIndex={-1}
        onKeyDown={onKey}
        onPaste={onPaste}
        onFocus={onGridFocus}
        data-testid="equipment_grid_table"
      >
        <div className="eq-grid-scroll eqm-grid-scroll" ref={body} style={fitted !== null ? { maxHeight: fitted } : undefined} onScroll={(event: UIEvent<HTMLDivElement>) => setScroll(event.currentTarget.scrollTop)}>
          <table className="eq-grid-table eqm-grid-table" style={{ width: CHECK_W + (nameCol >= 0 ? width(nameCol) : 0) + visible.reduce((sum, k) => sum + width(k), 0) + REMOVE_W }}>
            <colgroup>
              <col style={{ width: CHECK_W }} />
              {nameCol >= 0 ? <col style={{ width: width(nameCol) }} /> : null}
              {visible.map((k) => (
                <col key={k} style={{ width: width(k) }} />
              ))}
              <col style={{ width: REMOVE_W }} />
            </colgroup>
            <thead>
              <tr>
                <th className="eqm-check-cell" data-sticky="check">
                  <input
                    type="checkbox"
                    aria-label="불러온 호기 모두 고르기"
                    checked={allPicked}
                    onChange={() => {
                      setSelected(allPicked ? new Set() : new Set(live.map((row) => row.id)))
                      setAnchor(null)
                    }}
                  />
                </th>
                {nameCol >= 0 ? headCell(nameCol, 'name') : null}
                {visible.map((k) => headCell(k))}
                <th className="eqm-rm-cell" aria-label="목록에서 빼기" ref={dropRef} />
              </tr>
            </thead>
            {/* oxlint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- 표 몸 Tab 정지: 지금 grid.js 표 몸 로빙 정지(초점 칸 하나)처럼 머리 줄 다음에 서고 커서 칸은 aria-selected 로 그린다 */}
            <tbody ref={stopRef} tabIndex={0}>
              {start > 0 ? (
                <tr style={{ height: start * ROW_PX }} aria-hidden="true">
                  {/* oxlint-disable-next-line jsx-a11y/control-has-associated-label -- 가상 스크롤 자리 메움 줄(보이지 않음) */}
                  <td colSpan={visible.length + 3} />
                </tr>
              ) : null}
              {ordered.slice(start, end).map((row, offset) => {
                const r = start + offset
                const name = row.values[nameCol] ?? ''
                const nameKey = String(nameCol)
                const nameTip = [
                  row.errors?.[nameKey] !== undefined ? `오류: ${row.errors[nameKey]}` : '',
                  row.changed?.[nameKey] !== undefined ? `저장본: ${row.changed[nameKey]}` : '',
                  row.alert ?? '',
                  row.schedule === 'none' ? MT.noScheduleTip : row.schedule === 'included' ? MT.includedTip : '',
                  row.tag === 'deleted' ? '지운 호기 — Space 로 되살립니다' : '',
                  '누르면 오른쪽에 이 호기의 모든 칸이 열립니다',
                ]
                  .filter(Boolean)
                  .join('\n')
                return (
                  <tr
                    key={row.id}
                    data-tag={row.tag}
                    data-row={row.id}
                    data-selected={selected.has(row.id) || undefined}
                    data-open={props.openId === row.id || undefined}
                  >
                    <td className="eqm-check-cell" data-sticky="check">
                      {row.tag === 'deleted' ? (
                        <button type="button" className="eqm-icon" title="되살리기" aria-label={`${name} 되살리기`} tabIndex={-1} onClick={() => onOps([{ op: 'restore', ids: [row.id] }])}>
                          <Icon name="undo" />
                        </button>
                      ) : (
                        <input
                          type="checkbox"
                          tabIndex={-1}
                          aria-label={`${name || '새 호기'} 고르기`}
                          checked={selected.has(row.id)}
                          onChange={(event) => {
                            toggleRow(row.id, (event.nativeEvent as MouseEvent).shiftKey === true)
                            leaveCheck()
                          }}
                        />
                      )}
                    </td>
                    <td
                      data-sticky="name"
                      aria-selected={cursor.r === r && cursor.c < 0}
                      data-error={row.errors?.[nameKey] !== undefined || undefined}
                      data-changed={row.changed?.[nameKey] !== undefined || undefined}
                    >
                      <button
                        type="button"
                        className="eqm-name"
                        title={nameTip}
                        aria-label={`${name || '새 호기'} 상세 열기${row.tag === 'deleted' ? ' (지운 호기 — Space 로 되살리기)' : ''}`}
                        tabIndex={-1}
                        onClick={() => {
                          setCursor({ r, c: -1 })
                          props.onOpen(row.id)
                          // 누른 설비명 칸이 Tab 차례의 표 몸 정지가 된다(지금 grid.js 는 누른 칸 단추가 로빙 정지) — 단추에 남으면 Shift+Tab 이
                          // 머리 줄이 아니라 그 조상인 표 몸 정지에 먼저 선다. 붙여넣기 · 키는 표 몸 정지에서도 커서(이 칸)를 따른다.
                          stopRef.current?.focus({ preventScroll: true })
                        }}
                      >
                        <span className="eqm-name-text">{name || '(설비명 없음)'}</span>
                        {row.alert ? <span className="eqm-alert" title={row.alert} /> : null}
                        {row.tag === 'new' ? <span className="eqm-tag" data-tag="new">새 호기</span> : null}
                        {row.tag === 'deleted' ? <span className="eqm-tag" data-tag="deleted">지움</span> : null}
                        {row.schedule === 'none' ? <NoScheduleMark /> : null}
                        {row.schedule === 'included' ? <span className="eqm-tag" data-tag="included">{MT.includedTag}</span> : null}
                      </button>
                    </td>
                    {visible.map((col) => {
                      const key = String(col)
                      const lock = locked(row, col)
                      const column = columns[col]
                      const id = `${row.id}:${col}`
                      return (
                        <td
                          key={col}
                          aria-selected={cursor.r === r && cursor.c === col}
                          data-locked={lock || undefined}
                          data-error={row.errors?.[key] !== undefined || undefined}
                          data-warn={row.warns?.[key] !== undefined || undefined}
                          data-changed={row.changed?.[key] !== undefined || undefined}
                          title={cellTip(row, col, column, grid.lockReasons, lock)}
                          onMouseDown={() => setCursor({ r, c: col })}
                          onClick={() => (!lock && editing !== id ? setEditing(id) : undefined)}
                        >
                          {editing === id && column ? (
                            column.kind === 'choice' ? (
                              <select
                                ref={focusOnMount}
                                aria-label={column.name}
                                defaultValue={row.values[col]}
                                onBlur={(event) => commit(row, col, event.currentTarget.value)}
                                onChange={(event) => {
                                  closeByKey()
                                  commit(row, col, event.currentTarget.value)
                                }}
                                onKeyDown={(event) => {
                                  if (event.key === 'Escape') {
                                    closeByKey()
                                    setEditing(null)
                                  }
                                  event.stopPropagation()
                                }}
                              >
                                {choices(row, column).map((option) => (
                                  <option key={option || '(비움)'} value={option}>
                                    {option || '(비움)'}
                                  </option>
                                ))}
                              </select>
                            ) : (
                              <input
                                ref={focusOnMount}
                                aria-label={column.name}
                                placeholder={column.kind === 'date' ? DATE_PLACEHOLDER : ''}
                                defaultValue={row.values[col]}
                                onBlur={(event) => commit(row, col, event.currentTarget.value)}
                                onPaste={pasteWholeCell}
                                onKeyDown={(event) => {
                                  if (event.key === 'Enter') {
                                    closeByKey()
                                    commit(row, col, event.currentTarget.value)
                                  }
                                  if (event.key === 'Escape') {
                                    closeByKey()
                                    setEditing(null)
                                  }
                                  event.stopPropagation()
                                }}
                              />
                            )
                          ) : (
                            row.values[col]
                          )}
                        </td>
                      )
                    })}
                    <td className="eqm-rm-cell">
                      <button type="button" className="eqm-icon" tabIndex={-1} title="목록에서 빼기 (지우는 것이 아닙니다)" aria-label="목록에서 빼기 (지우는 것이 아닙니다)" onClick={() => props.onUnload([row.id])}>
                        <Icon name="remove" />
                      </button>
                    </td>
                  </tr>
                )
              })}
              {end < ordered.length ? (
                <tr style={{ height: (ordered.length - end) * ROW_PX }} aria-hidden="true">
                  {/* oxlint-disable-next-line jsx-a11y/control-has-associated-label -- 가상 스크롤 자리 메움 줄(보이지 않음) */}
                  <td colSpan={visible.length + 3} />
                </tr>
              ) : null}
            </tbody>
          </table>
        </div>
      </div>
      {/* 표 아래 줄 — 키보드 조작 표지(풍선은 title — 지금 grid.js emg-keys) · 칸 칠 범례(지금 emg-foot · emg-legend · emg-swatch). */}
      <div className="eqm-foot" data-testid="equipment_grid_foot">
        <span className="eqm-muted eqm-keys" title={MT.keysHelp}>
          {MT.keys}
        </span>
        <span className="eqm-foot-legend">
          {/* 줄 표지의 뜻 — 그 줄이 있을 때만(표지는 이름 칸이 좁아 그림뿐이다). */}
          {rows.some((row) => row.schedule === 'none') ? (
            <span data-testid="equipment_grid_unscheduled_legend">
              <NoScheduleMark />
              <span>{MT.noScheduleTag}</span>
            </span>
          ) : null}
          {FOOT_LEGEND.map(([kind, label]) => (
            <span key={kind}>
              <span className="eqm-swatch" data-kind={kind} />
              <span>{label}</span>
            </span>
          ))}
        </span>
      </div>
    </div>
  )
}

/** 일정 없음 줄 표지 — 이름 칸(좁음)에서 설비명이 잘리지 않게 그림 하나로 서고, 말은 풍선 · 표 아래 범례가 맡는다. */
function NoScheduleMark() {
  return (
    <span className="eqm-tag" data-tag="unscheduled" title={MT.noScheduleTip}>
      <Icon name="event_busy" />
    </span>
  )
}

/** 표 아래 범례 — 지금 grid.js buildGridSkeleton(고친 칸 · 오류 · 잠긴 칸). */
const FOOT_LEGEND: readonly (readonly [string, string])[] = [
  ['changed', '고친 칸'],
  ['error', '오류'],
  ['locked', '잠긴 칸(모듈 좌표 등)'],
]

/** 고른 줄 띠 — 「선택 n대 · 값 넣기 ▾ · 일정 밀기 ▾ · 선택 n대 지우기 · 선택 풀기」. 열람 등급은 편집 도구 없이 수 · 풀기만. */
function SelectionBand(props: {
  grid: GridPayload
  rows: MasterRow[]
  readOnly: boolean
  editable: (row: MasterRow, col: number) => boolean
  locked: (row: MasterRow, col: number) => string | null
  onOps: Ops
  onClear: () => void
}) {
  const { grid, rows, onOps } = props
  const [open, setOpen] = useState<'set' | 'shift' | null>(null)
  const lock = grid.deleteLock
  const deletable = rows.filter((row) => !(lock && row.tag !== 'new'))
  // 일정 칸을 잠그는 낡은 세션이면 넣기도 같은 까닭으로 잠근다(서버가 같은 글로 거절한다).
  const missing = rows.filter((row) => row.schedule === 'none')
  // 넣은 뒤에도 단추는 잠긴 채 남는다 — 사라지면 「지우기」 가 그 자리로 밀려와 이어진 누름을 받는다.
  const including = missing.length || rows.filter((row) => row.schedule === 'included').length
  const stale = grid.lockReasons['stale']
  return (
    <div className="eqm-band" data-testid="equipment_grid_selection">
      <span className="eqm-band-count">선택 {rows.length.toLocaleString()}대</span>
      {!props.readOnly ? (
        <>
          <div className="eqm-pop">
            <button type="button" className="capa-button capa-button-small" aria-expanded={open === 'set'} title="고른 호기의 칸에 값 넣기" onClick={() => setOpen(open === 'set' ? null : 'set')}>
              값 넣기 <Icon name={open === 'set' ? 'expand_less' : 'expand_more'} />
            </button>
            {open === 'set' ? <BulkSet grid={grid} rows={rows} editable={props.editable} locked={props.locked} onOps={onOps} done={() => setOpen(null)} /> : null}
          </div>
          <div className="eqm-pop">
            <button type="button" className="capa-button capa-button-small" aria-expanded={open === 'shift'} title="고른 호기의 반입·Qual 일정 밀기" onClick={() => setOpen(open === 'shift' ? null : 'shift')}>
              일정 밀기 <Icon name={open === 'shift' ? 'expand_less' : 'expand_more'} />
            </button>
            {open === 'shift' ? <BulkShift grid={grid} rows={rows} editable={props.editable} locked={props.locked} onOps={onOps} done={() => setOpen(null)} /> : null}
          </div>
          {including ? (
            <button
              type="button"
              className="capa-button capa-button-small"
              disabled={Boolean(stale) || !missing.length}
              title={stale || (missing.length ? MT.includeTip : MT.includedTip)}
              onClick={() => onOps([{ op: 'include', ids: missing.map((row) => row.id) }])}
              data-testid="equipment_grid_include"
            >
              {MT.include} ({including.toLocaleString()}대)
            </button>
          ) : null}
          <button
            type="button"
            className="capa-button capa-button-small"
            data-danger="true"
            disabled={deletable.length === 0}
            title={lock || (rows.some((row) => row.tag !== 'new') ? DELETE_TIP : '')}
            onClick={() => {
              onOps([{ op: 'delete', ids: rows.map((row) => row.id) }])
              props.onClear()
            }}
          >
            선택 {rows.length.toLocaleString()}대 지우기
          </button>
        </>
      ) : null}
      <button type="button" className="capa-button capa-button-small capa-button-ghost" onClick={props.onClear}>
        선택 해제
      </button>
    </div>
  )
}

function BulkSet(props: {
  grid: GridPayload
  rows: MasterRow[]
  editable: (row: MasterRow, col: number) => boolean
  locked: (row: MasterRow, col: number) => string | null
  onOps: Ops
  done: () => void
}) {
  const { grid, rows } = props
  const columns = grid.columns
  const firstCol = columns.find((column) => column.kind !== 'name')?.name ?? ''
  const [colName, setColName] = useState(firstCol)
  const [value, setValue] = useState('')
  const [chosen, setChosen] = useState(false)
  const col = columns.findIndex((column) => column.name === colName)
  const column = columns[col]
  const isLocked = (row: PlanRow, k: number | string) => !props.editable(row as unknown as MasterRow, Number(k))
  const ready = column?.kind !== 'choice' || chosen
  const count = col < 0 || !ready ? 0 : planSet(rows, col, value, isLocked)
  const allLocked = rows.length > 0 && col >= 0 && rows.every((row) => isLocked(row, col))
  const reason = allLocked && rows[0] ? (grid.lockReasons[props.locked(rows[0], col) ?? ''] ?? '') : ''
  const why = applyLockText(count, ready, reason)
  return (
    <section className="eqm-pop-panel" aria-label="고른 호기의 칸에 값 넣기">
      <select
        aria-label="값을 넣을 칸"
        value={colName}
        onChange={(event) => {
          setColName(event.currentTarget.value)
          setValue('')
          setChosen(false)
        }}
      >
        {columns
          .filter((item) => item.kind !== 'name')
          .map((item) => (
            <option key={item.name} value={item.name}>
              {item.name}
              {SCOPE_LABELS[item.scope] ? ` (${SCOPE_LABELS[item.scope]})` : ''}
            </option>
          ))}
      </select>
      <span>에</span>
      {column?.kind === 'choice' ? (
        // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 고르는 칸 낱말 칩 묶음
        <div className="eqm-chips" role="group" aria-label={column.name}>
          {(column.options ?? []).concat(column.blank ? [''] : []).map((option) => (
            <button
              key={option || '(비움)'}
              type="button"
              className="eqm-chip"
              aria-pressed={chosen && value === option}
              onClick={() => {
                setValue(option)
                setChosen(true)
              }}
            >
              {option || '(비움)'}
            </button>
          ))}
        </div>
      ) : (
        <input
          className="eqm-input"
          aria-label="넣을 값"
          value={value}
          placeholder={column?.kind === 'date' ? `${DATE_PLACEHOLDER} (비우면 지움)` : '값 (비우면 지움)'}
          onChange={(event) => setValue(event.currentTarget.value)}
        />
      )}
      <GridTip reason={why}>
        <button
          type="button"
          className="capa-button capa-button-small capa-button-primary"
          disabled={Boolean(why)}
          onClick={() => {
            const targets = rows.filter((row) => !isLocked(row, col)).map((row) => row.id)
            if (!targets.length || !ready || !column) return
            props.onOps([{ op: 'set', ids: targets, col: column.name, text: value }])
            props.done()
          }}
        >
          넣기 ({count.toLocaleString()}칸)
        </button>
      </GridTip>
    </section>
  )
}

function BulkShift(props: {
  grid: GridPayload
  rows: MasterRow[]
  editable: (row: MasterRow, col: number) => boolean
  locked: (row: MasterRow, col: number) => string | null
  onOps: Ops
  done: () => void
}) {
  const { grid, rows } = props
  const [days, setDays] = useState('')
  const dateCols = grid.columns.map((column, k) => (column.name === '반입일정' || column.name === 'Qual일정' ? k : -1)).filter((k) => k >= 0)
  const isLocked = (row: PlanRow, k: number | string) => !props.editable(row as unknown as MasterRow, Number(k))
  const value = parseDays(days)
  const count = planShift(rows, dateCols, value, isLocked)
  const held = lockedShiftCell(rows, dateCols, isLocked)
  const reason = held ? (grid.lockReasons[props.locked(held[0] as unknown as MasterRow, Number(held[1])) ?? ''] ?? '') : ''
  const why = shiftLockText(count, value, reason)
  return (
    <section className="eqm-pop-panel" aria-label="고른 호기의 반입·Qual 일정 밀기">
      <span className="eqm-shift">
        <span>반입·Qual 일정</span>
        <input className="eqm-input eqm-days" aria-label="밀 날 수" value={days} onChange={(event) => setDays(event.currentTarget.value)} />
        <span>일</span>
        <GridTip reason={why}>
          <button
            type="button"
            className="capa-button capa-button-small capa-button-primary"
            disabled={Boolean(why)}
            onClick={() => {
              if (value === null) return
              const moved = rows.some((row) => dateCols.some((k) => !isLocked(row, k) && shiftIso(String(row.values[k] ?? ''), value)))
              if (!moved) return
              props.onOps([{ op: 'shift', ids: rows.map((row) => row.id), days: value }])
              props.done()
            }}
          >
            밀기 ({count.toLocaleString()}칸)
          </button>
        </GridTip>
      </span>
    </section>
  )
}
