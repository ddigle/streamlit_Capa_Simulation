// Purpose: 편집 표 바닥 — 표 저장소.
// 양식 값(서버 껍데기) · 서버 초안 칸 · 못 읽은 칸 · 미리보기 겹을 들고 줄 단위로 구독하게 한다
// (useSyncExternalStore — 칸 하나 고침이 표 전체를 다시 그리지 않게, frontend 설계 7-3). 칸 번호 = 줄 × 값 칸 수 + 값 칸.
// 보이는 값은 미리보기 → 서버 초안 → 양식 차례다(지금 egCellState 와 같다). 서버 초안 겹은 서버 답(patch · full)만 고치므로
// 서버가 버리거나 받지 않은 op 의 미리보기는 겹을 걷으면 서버 값으로 돌아간다.
import { changeEntries, type BadCell, type ChangeEntry } from '../core/changes.ts'
import { editText, formatValue, type CellValue, type Fmt } from '../core/format.ts'

/** 그리드 글 표 — 서버가 짓는다(결정 4 — 지금 그리드 글 표 `services/edit_grid_texts.texts` + 보내기 상태 글). 브라우저는 `{n}` 만 채운다. */
export type GridTexts = Readonly<Record<string, unknown>>

export interface GridShell {
  table: string
  title: string
  /** label 은 머리 글(없으면 name — 지금 그리드 eg_core egHead 와 같다). */
  keyCols: { name: string; label?: string; width?: number }[]
  /** 첫 식별 분류 칸 자리(서버 api/grid_drafts.id_key_index — 원본 칸 이름으로 가름). 없으면 화면이 칸 이름으로 가른다(view/rowName). */
  idKey?: number | null
  valueCols: string[]
  /** 값 칸 머리에 보일 이름(없으면 칸 이름 — 예 입력 비가동 「26.01」). */
  valueLabels?: string[]
  fmt: Fmt
  /** 값 칸마다 다른 형식(로컬 편집 꾸러미 — 글 · 수 칸이 섞인 st.data_editor 짝 표). 없으면 모든 값 칸이 `fmt`. */
  fmts?: Fmt[]
  /** 값 칸 머리 풍선(칸마다 — 지금 column_config help). 없거나 빈 글이면 그 칸 풍선 없음. */
  valueHelps?: (string | null)[]
  /** 잠긴 값 칸(로컬 편집 꾸러미 — 지금 disabled=[칸] · column_config disabled). 칸 편집 · 붙여 넣기 · 지우기 · 채우기가 그 칸을 건너뛴다. */
  lockedCols?: boolean[]
  /**
   * 줄마다 잠긴 값 칸(지금 범용 그리드 줄 규칙 LockKind — 접속 명단 「나 자신」 · 「환경변수 개발자」 · 명단 사람 줄): 원본 줄 번호 → 값 칸마다
   * 잠김. 없거나 그 줄이 null 이면 칸 단위 잠금(lockedCols)만 본다. 고칠 때 보일 까닭은 rowWhy(줄마다 — 없으면 공용 「잠긴 칸」 글).
   */
  rowLocks?: (readonly boolean[] | null)[]
  rowWhy?: (string | null)[]
  /** 필수 값 칸(지금 required=True) — 값이 든 칸을 비우는 고침을 받지 않는다(로컬 보내기 자리). */
  requiredCols?: boolean[]
  /** 글을 흐리게(60%) 보일 값 칸 — 지금 glide 가 흐리는 칸(고정 칸 pinned · disabled=[칸] 갈래). */
  fadedCols?: boolean[]
  /** 값 칸 폭(지금 column_config width — small 75 · medium 200 · large 400). 없거나 null 이면 glide 자동 폭. */
  valueWidths?: (number | null)[]
  /** 앞에서부터 고정할 값 칸 수(지금 column_config pinned — 분류 칸 뒤에 이어 고정). */
  pinnedCols?: number
  rows: number
  keys: string[]
  keyText: (string | null)[][]
  values: (number | string | null)[][]
  texts?: GridTexts
  /** 서버 창구 상한 — 한 요청의 op 수 · 본문 바이트(서버 OPS_PER_REQUEST · BODY_LIMIT 그대로). */
  limits?: { opsPerRequest?: number; bodyBytes?: number }
  /**
   * 불러온 값 가운데 그 칸 형식 하한 · 상한 밖인 칸 [줄, 값 칸](grid-14 show-invalid — 서버가 짓는다). 이 칸이 있는 표에만 막대 「틀린 값 모두
   * 표시」 가 선다(기준 정보 효율 · Lot · WF 측정률). 보기만 — 고칠 칸 셈 · 적용 막힘에 들지 않는다.
   */
  outOfRange?: [number, number][]
  /** 이 표의 적용 기록(최근이 위 — grid-17): 시각 · 칸 [줄 글, 달, 앞 값, 새 값]. 「적용 전 (n)」 셈 밖. */
  appliedLog?: { at: string; cells: [string, string, CellValue, CellValue][] }[]
  /** 적용 되돌리기 있음(grid-09 — 서버가 판정): 빈 이력의 되돌리기가 화면 손잡이로 간다. */
  applyUndo?: boolean
}

/** 잠긴 값 칸인가 — 칸 단위 잠금(lockedCols) 또는 그 줄(원본 줄 번호)의 줄 잠금(rowLocks). */
export function cellLocked(shell: GridShell, r: number, vc: number): boolean {
  return Boolean(shell.lockedCols?.[vc] || shell.rowLocks?.[r]?.[vc])
}

/** 「적용 전」 서랍 카드 하나(grid-16 — 서버 이력 걸음 하나) — 동작 이름(paste · fill · clear · write · rows · earlier)과 지금 남은 칸 [줄, 값 칸]. */
export interface GridCard {
  kind: string
  cells: [number, number][]
}

export interface DraftCells {
  cells: [number, number, CellValue][]
  bad: [number, number, string, string][]
  /** 서랍 카드 — 최근 동작이 위(서버 grid_drafts.cards_payload). 없으면 카드를 모르는 운반(로컬 · 데모)이다. */
  cards?: GridCard[]
}

/** 서버 답의 바뀐 칸 — v 는 보일 값(초안이 없으면 양식 값). */
export interface PatchCell {
  r: number
  c: number
  v: CellValue
  dirty: boolean
  bad: [string, string] | null
}

/** 화면이 먼저 칠하는 칸(서버 답 전 미리보기). */
export interface LocalCell {
  r: number
  vc: number
  value: CellValue
  bad: BadCell | null
}

type Listener = () => void

function sameValue(a: CellValue, b: CellValue): boolean {
  return a === b || (a === null && b === null)
}

export class GridStore {
  shell: GridShell
  readonly keyCount: number
  readonly valueCount: number
  readonly colCount: number
  rows: number
  private template: CellValue[]
  private draft = new Map<number, CellValue>()
  private badCells = new Map<number, BadCell>()
  // 미리보기 겹 — 보내고 아직 답을 못 받은 op 가 칠한 칸.
  private overlay = new Map<number, { value: CellValue; bad: BadCell | null }>()
  private versions: Uint32Array
  private rowListeners = new Map<number, Set<Listener>>()
  private allListeners = new Set<Listener>()
  private stamp = 0

  constructor(shell: GridShell) {
    this.shell = shell
    this.keyCount = shell.keyCols.length
    this.valueCount = shell.valueCols.length
    this.colCount = this.keyCount + this.valueCount
    this.rows = shell.rows
    this.template = shell.values.flat()
    this.versions = new Uint32Array(Math.max(shell.rows, 1))
    this.outCells = this.outSet(shell)
  }

  private outCells: ReadonlySet<number>
  private cardList: readonly GridCard[] | null = null

  /** 서랍 카드(서버가 준 것) — 모르면 null(서랍은 칸 줄 목록). */
  cards(): readonly GridCard[] | null {
    return this.cardList
  }

  /** 서버 답의 카드로 갈아 끼운다(칸 꼴은 그대로 — 서랍만 다시 그린다). */
  setCards(cards: readonly GridCard[] | null): void {
    this.cardList = cards
    this.stamp += 1
    for (const listener of this.allListeners) listener()
  }

  private outSet(shell: GridShell): ReadonlySet<number> {
    return new Set((shell.outOfRange ?? []).map(([r, vc]) => r * shell.valueCols.length + vc))
  }

  /** 불러온 값이 형식 범위 밖이고 아직 고치지 않은 칸인가(고쳐 바뀐 칸은 칸 검증이 맡는다 — 범위 안 값으로 고치면 걷힘). */
  isOutOfRange(r: number, vc: number): boolean {
    const cell = this.cellIndex(r, vc)
    return this.outCells.has(cell) && !this.dirtyAt(cell)
  }

  /** 지금 범위 밖으로 칠할 칸 수(상태 줄 「범위 밖 n칸」). */
  outOfRangeCount(): number {
    let n = 0
    for (const cell of this.outCells) if (!this.dirtyAt(cell)) n += 1
    return n
  }

  /** 적용 뒤 — 양식을 갈아 끼우고 초안을 비운다(줄 · 칸 꼴은 같다는 전제). */
  replaceShell(shell: GridShell): void {
    this.shell = shell
    this.rows = shell.rows
    this.template = shell.values.flat()
    this.outCells = this.outSet(shell)
    this.cardList = null
    this.draft.clear()
    this.badCells.clear()
    this.overlay.clear()
    if (this.versions.length < shell.rows) this.versions = new Uint32Array(shell.rows)
    this.touchAll()
  }

  fmtOf(vc: number): Fmt {
    return this.shell.fmts?.[vc] ?? this.shell.fmt
  }

  cellIndex(r: number, vc: number): number {
    return r * this.valueCount + vc
  }

  templateValue(r: number, vc: number): CellValue {
    return this.template[this.cellIndex(r, vc)] ?? null
  }

  /** 지금 보일 값(미리보기 ∪ 초안 ∪ 양식). 못 읽은 칸이면 null. */
  value(r: number, vc: number): CellValue {
    return this.valueAt(this.cellIndex(r, vc))
  }

  isDirty(r: number, vc: number): boolean {
    return this.dirtyAt(this.cellIndex(r, vc))
  }

  /** 이 줄에 바뀐 칸(초안 · 못 읽은 칸 · 미리보기)이 하나라도 있나 — 고친 줄 표지(grid-07). 줄 판(rowVersion) 구독은 칸과 같다. */
  rowDirty(r: number): boolean {
    for (let vc = 0; vc < this.valueCount; vc += 1) if (this.isDirty(r, vc)) return true
    return false
  }

  badOf(r: number, vc: number): BadCell | null {
    const cell = this.cellIndex(r, vc)
    const local = this.overlay.get(cell)
    if (local) return local.bad
    return this.badCells.get(cell) ?? null
  }

  private valueAt(cell: number): CellValue {
    const local = this.overlay.get(cell)
    if (local) return local.bad ? null : local.value
    if (this.badCells.has(cell)) return null
    return this.draft.has(cell) ? (this.draft.get(cell) ?? null) : (this.template[cell] ?? null)
  }

  private dirtyAt(cell: number): boolean {
    const local = this.overlay.get(cell)
    if (local) return Boolean(local.bad) || !sameValue(local.value, this.template[cell] ?? null)
    return this.draft.has(cell) || this.badCells.has(cell)
  }

  keyText(r: number, c: number): string {
    return this.shell.keyText[c]?.[r] ?? ''
  }

  rowKey(r: number): string {
    return this.shell.keys[r] ?? ''
  }

  colName(vc: number): string {
    return this.shell.valueCols[vc] ?? ''
  }

  /** 보이는 글(c 는 열쇠 칸 포함 전체 칸 번호). 못 읽은 칸은 적은 글 그대로. */
  displayText(r: number, c: number): string {
    if (c < this.keyCount) return this.keyText(r, c)
    const vc = c - this.keyCount
    const bad = this.badOf(r, vc)
    if (bad) return bad.text
    return formatValue(this.value(r, vc), this.fmtOf(vc))
  }

  /** 칸 편집기 · 복사의 글 — 수 칸은 원값, 분류 칸은 표시 글. */
  rawText(r: number, c: number): string {
    if (c < this.keyCount) return this.keyText(r, c)
    const vc = c - this.keyCount
    const bad = this.badOf(r, vc)
    if (bad) return bad.text
    return editText(this.value(r, vc), this.fmtOf(vc))
  }

  isBlank(r: number, c: number): boolean {
    if (c < this.keyCount) return this.keyText(r, c) === ''
    const vc = c - this.keyCount
    return !this.badOf(r, vc) && this.value(r, vc) === null
  }

  /** 미리보기까지 친 적용 전 칸 수 · 줄 수 · 못 읽은 칸 수. */
  counts(): { cells: number; rows: number; errors: number } {
    const spots = new Set<number>([...this.draft.keys(), ...this.badCells.keys(), ...this.overlay.keys()])
    const rows = new Set<number>()
    let cells = 0
    let errors = 0
    for (const cell of spots) {
      if (!this.dirtyAt(cell)) continue
      cells += 1
      rows.add(Math.floor(cell / this.valueCount))
      const local = this.overlay.get(cell)
      if (local ? local.bad : this.badCells.has(cell)) errors += 1
    }
    return { cells, rows: rows.size, errors }
  }

  /**
   * 적용 전 변경 목록(표 도구 막대 서랍) — 서버 초안 ∪ 못 읽은 칸 ∪ 아직 답을 못 받은 미리보기 가운데 양식과 다른 칸을 보기 차례(rank — 원본 줄 →
   * 보기 줄, 보기에 없으면 -1)로, 앞 limit 개와 전체 수. 미리보기 칸은 pending 이다(지금 서랍의 is-pending 과 같은 뜻 — 흐리게).
   */
  changeListing(rank: ArrayLike<number> | null, limit: number): { entries: (ChangeEntry & { pending: boolean })[]; total: number } {
    const draft = new Map<number, CellValue>()
    const bad = new Map<number, BadCell>()
    const pending = new Set<number>()
    const spots = new Set<number>([...this.draft.keys(), ...this.badCells.keys(), ...this.overlay.keys()])
    for (const cell of spots) {
      if (!this.dirtyAt(cell)) continue
      const local = this.overlay.get(cell)
      if (local) {
        pending.add(cell)
        if (local.bad) bad.set(cell, local.bad)
        else draft.set(cell, local.value)
        continue
      }
      const held = this.badCells.get(cell)
      if (held) bad.set(cell, held)
      else draft.set(cell, this.draft.get(cell) ?? null)
    }
    const listing = changeEntries(draft, bad, this.template, this.valueCount, rank, limit)
    return {
      entries: listing.entries.map((entry) => ({ ...entry, pending: pending.has(entry.row * this.valueCount + entry.col) })),
      total: listing.total,
    }
  }

  /** 화면 미리보기 — 서버 답 전에 칠하는 겹. 양식과 같은 값이면 고치지 않은 칸으로 보인다(서버 _state_of 와 같은 뜻). */
  paintLocal(cells: readonly LocalCell[]): void {
    const touched = new Set<number>()
    for (const item of cells) {
      this.overlay.set(this.cellIndex(item.r, item.vc), { value: item.bad ? null : item.value, bad: item.bad })
      touched.add(item.r)
    }
    this.touchRows(touched)
  }

  /** 미리보기 겹을 걷는다 — 그 칸은 서버 초안 · 양식 값으로 돌아간다(서버 답 뒤 · 편집 취소 · 거절 뒤). */
  clearOverlay(): void {
    if (!this.overlay.size) return
    const touched = new Set<number>()
    for (const cell of this.overlay.keys()) touched.add(Math.floor(cell / this.valueCount))
    this.overlay.clear()
    this.touchRows(touched)
  }

  /** 서버 답의 바뀐 칸을 덧칠한다(c 는 값 칸 번호). */
  applyPatch(patch: readonly PatchCell[]): void {
    const touched = new Set<number>()
    for (const item of patch) {
      const cell = this.cellIndex(item.r, item.c)
      if (item.bad) {
        this.badCells.set(cell, { text: item.bad[0], code: item.bad[1] })
        this.draft.delete(cell)
      } else if (item.dirty) {
        this.badCells.delete(cell)
        this.draft.set(cell, item.v)
      } else {
        this.badCells.delete(cell)
        this.draft.delete(cell)
      }
      touched.add(item.r)
    }
    this.touchRows(touched)
  }

  /** 서버 전체 초안으로 갈아 끼운다(판이 어긋났을 때). */
  replaceDraft(draft: DraftCells): void {
    if (draft.cards !== undefined) this.cardList = draft.cards
    this.draft.clear()
    this.badCells.clear()
    for (const [r, c, v] of draft.cells) this.draft.set(this.cellIndex(r, c), v)
    for (const [r, c, text, code] of draft.bad) this.badCells.set(this.cellIndex(r, c), { text, code })
    this.touchAll()
  }

  rowVersion(r: number): number {
    return this.versions[r] ?? 0
  }

  version(): number {
    return this.stamp
  }

  subscribeRow(r: number, listener: Listener): () => void {
    let set = this.rowListeners.get(r)
    if (!set) {
      set = new Set()
      this.rowListeners.set(r, set)
    }
    set.add(listener)
    return () => {
      set.delete(listener)
      if (!set.size) this.rowListeners.delete(r)
    }
  }

  subscribe(listener: Listener): () => void {
    this.allListeners.add(listener)
    return () => this.allListeners.delete(listener)
  }

  private touchRows(rows: Iterable<number>): void {
    this.stamp += 1
    for (const r of rows) {
      if (r < this.versions.length) this.versions[r] = (this.versions[r] ?? 0) + 1
      for (const listener of this.rowListeners.get(r) ?? []) listener()
    }
    for (const listener of this.allListeners) listener()
  }

  private touchAll(): void {
    this.stamp += 1
    for (let r = 0; r < this.versions.length; r += 1) this.versions[r] = (this.versions[r] ?? 0) + 1
    for (const set of this.rowListeners.values()) for (const listener of set) listener()
    for (const listener of this.allListeners) listener()
  }
}
