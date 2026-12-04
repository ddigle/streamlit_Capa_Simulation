// Purpose: 기준 정보 편집 표 책 — 표마다 서버 편집본(번호) · 표 저장소 · 보내기 장치를 하나씩 든다(표마다 그리드를 따로 살려 둔다 — screens-edit 4장 ⑨.
// 지금은 한 마운트에 표를 바꿔 실었지만 React 에서는 표마다 보기 상태가 남는다). 고른 리비전 · 조회기간이
// 바뀌면 모두 버리고 다시 연다(서버도 그 기간 편집본을 따로 든다). 다시 여는 동안 보이던 그리드는 「앞 그리드」 로 남겨 화면이 흐리게
// 둔다(지금 앱 낡음 — 회차 동안 앞 표가 흐린 채 같은 자리에 선다) — 그 표의 새 그리드가 서거나 못 열면 걷는다. 종류 단추 점(적용하지 않은
// 편집)은 보내기 장치의 고친 칸 수다.
import { OpSender, type Counts } from '../../grid/history/sender.ts'
import { draftTransport } from '../../grid/model/server.ts'
import { GridStore, type GridShell } from '../../grid/model/store.ts'
import { openReferenceGrid, type ReferenceDraft, type TableInfo } from './api.ts'
import type { Source } from '../../api/queries.ts'
import type { AlertNote } from '../../api/types.ts'

export interface LoadedGrid {
  table: string
  draftId: string
  store: GridStore
  sender: OpSender
  /** 다시 지을 때마다 바뀌는 열쇠(그리드 부품을 새로 세운다 — 줄 꼴이 바뀐 적용 뒤). */
  mount: number
}

type Listener = () => void

let mounts = 0

export function loadedFrom(table: string, state: ReferenceDraft): LoadedGrid | null {
  if (!state.shell) return null
  const store = new GridStore(state.shell)
  store.replaceDraft(state.draft)
  const sender = new OpSender(store, draftTransport(state.draft_id), { rev: state.rev, gen: state.gen, counts: state.counts })
  mounts += 1
  return { table, draftId: state.draft_id, store, sender, mount: mounts }
}

/** 화면 값 묶음이 실은 편집본 표지 — 내용 토큰(편집본이 바뀜) · 공용 표시순서 지문(줄 차례가 바뀜). */
export type EditMark = { token: string; order: string }

/** 열린 편집 표를 다시 열까 — 표시순서가 바뀌었거나(지금 화면은 다음 회차에 새 차례 양식 위에 초안을 얹는다 — 초안은 업무 키라
 *  서버가 제 줄에 남긴다), 제 쓰기(적용 · 붙여넣기 · STEP) 없이 내용 토큰이 바뀌었으면(다른 화면의 적용). 처음 받은 표지는 견줄 앞 값이 없다. */
export function editMarkMoved(known: EditMark | null, next: EditMark, ownWrite: boolean): boolean {
  if (known === null) return false
  if (known.order !== next.order) return true
  return known.token !== next.token && !ownWrite
}

function sameShape(a: GridShell, b: GridShell): boolean {
  return a.rows === b.rows && a.valueCols.join() === b.valueCols.join() && a.keys.join('\u001e') === b.keys.join('\u001e')
}

export class GridBook {
  private grids = new Map<string, LoadedGrid>()
  /** 다시 여는 동안 흐리게 남기는 앞 그리드(표마다) — 편집 · 적용은 받지 않는다(보내기 장치는 앞 기간 편집본을 겨눈다). */
  private held = new Map<string, LoadedGrid>()
  private loading = new Map<string, Promise<LoadedGrid | null>>()
  private errors = new Map<string, string>()
  private listeners = new Set<Listener>()
  private senderOff = new Map<string, () => void>()
  private stamp = 0
  private sourceKey = ''

  subscribe = (listener: Listener): (() => void) => {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }

  version = (): number => this.stamp

  private touch(): void {
    this.stamp += 1
    for (const listener of this.listeners) listener()
  }

  private infos = new Map<string, TableInfo>()

  /** 표마다 마지막으로 받은 표 정의(숨긴 표의 그리드가 같은 꼴로 살아 있게). */
  remember(table: TableInfo): void {
    this.infos.set(table.name, table)
  }

  info(table: string): TableInfo | null {
    return this.infos.get(table) ?? null
  }

  /** 고른 리비전 · 조회기간이 바뀌거나 서버 편집본을 버렸으면(`generation` — 같은 리비전 「변경을 버리고 불러오기」) 모두 버린다. */
  follow(source: Source, generation: number | string = 0): void {
    const key = `${source.revision ?? ''}|${source.period?.join('-') ?? ''}|${generation}`
    if (key === this.sourceKey) return
    this.sourceKey = key
    for (const off of this.senderOff.values()) off()
    this.senderOff.clear()
    for (const [table, grid] of this.grids) this.held.set(table, grid)
    this.grids.clear()
    this.loading.clear()
    this.errors.clear()
    this.touch()
  }

  get(table: string): LoadedGrid | undefined {
    return this.grids.get(table)
  }

  error(table: string): string | undefined {
    return this.errors.get(table)
  }

  /** 세운 그리드 — 새로 연 것과, 아직 새 그리드가 서지 않은 표의 앞 그리드. */
  all(): LoadedGrid[] {
    return [...this.grids.values(), ...[...this.held.values()].filter((grid) => !this.grids.has(grid.table))]
  }

  /** 그 표가 다시 여는 동안 앞 그리드를 흐리게 남겼나. */
  isHeld(table: string): boolean {
    return !this.grids.has(table) && this.held.has(table)
  }

  /** 그 그리드가 남긴 앞 그리드인가(새로 연 것이 아님). */
  stale(grid: LoadedGrid): boolean {
    return this.held.get(grid.table) === grid && this.grids.get(grid.table) !== grid
  }

  /** 적용하지 않은 편집이 있는 표(종류 단추 점). */
  pending(): Set<string> {
    const out = new Set<string>()
    for (const grid of this.grids.values()) {
      const status = grid.sender.snapshot()
      if (status.counts.cells > 0 || status.pending > 0) out.add(grid.table)
    }
    return out
  }

  counts(table: string): Counts | null {
    return this.grids.get(table)?.sender.snapshot().counts ?? null
  }

  private hold(grid: LoadedGrid): void {
    this.senderOff.get(grid.table)?.()
    this.senderOff.set(grid.table, grid.sender.subscribe(() => this.touch()))
    this.grids.set(grid.table, grid)
    this.errors.delete(grid.table)
    // 새 그리드가 섰으면 앞 그리드는 모두 걷는다 — 숨은 표의 앞 그리드도(다시 고르면 그 표를 새로 연다).
    this.held.clear()
    this.touch()
  }

  /** 그 표를 연다(이미 열렸거나 여는 중이면 그것). 서버가 다시 지으며 버린 초안 알림(notes)은 `onNotes` 로 넘긴다. */
  ensure(table: string, source: Source, failed: string, onNotes?: (notes: AlertNote[]) => void): Promise<LoadedGrid | null> {
    const known = this.grids.get(table)
    if (known) return Promise.resolve(known)
    const busy = this.loading.get(table)
    if (busy) return busy
    const key = this.sourceKey
    const made = openReferenceGrid(table, source)
      .then((state) => {
        if (key !== this.sourceKey) return null
        if (state.notes?.length) onNotes?.(state.notes)
        const grid = loadedFrom(table, state)
        if (grid) this.hold(grid)
        else if (this.held.delete(table)) this.touch()
        return grid
      })
      .catch((error: unknown) => {
        if (key === this.sourceKey) {
          this.errors.set(table, error instanceof Error && 'detail' in error && typeof error.detail === 'string' ? error.detail : failed)
          this.held.delete(table)
          this.touch()
        }
        return null
      })
      .finally(() => {
        if (this.loading.get(table) === made) this.loading.delete(table)
      })
    this.loading.set(table, made)
    return made
  }

  /** 적용 뒤 — 같은 줄 꼴이면 양식만 갈아 끼우고, 줄이 바뀌었으면 새로 세운다. */
  applied(table: string, state: ReferenceDraft): void {
    const grid = this.grids.get(table)
    if (!grid || !state.shell) return
    if (sameShape(grid.store.shell, state.shell)) {
      grid.store.replaceShell(state.shell)
      grid.sender.reset(state)
      this.touch()
      return
    }
    const fresh = loadedFrom(table, state)
    if (fresh) this.hold(fresh)
  }

  /** 서버가 그 표 편집본을 버렸다(붙여넣기 · STEP) — 다음에 열 때 새로 받는다. */
  drop(table: string): void {
    this.senderOff.get(table)?.()
    this.senderOff.delete(table)
    this.grids.delete(table)
    this.held.delete(table)
    this.loading.delete(table)
    this.touch()
  }
}
