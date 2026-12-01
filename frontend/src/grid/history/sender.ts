// 편집 표 바닥 — 보내기 장치. 고침은 표에 곧바로 칠하고(미리보기 겹) op 를 보낼 목록에 쌓아 보낸다. 표마다 보내는 요청은
// 하나만이고, 그 사이 쌓인 op 는 답이 오면 한 번에 간다(시간 기다림 없음 — screens-edit.md 6-4 권고). 되돌리기 이력의 정본은
// 서버다(A5) — undo · redo 는 op 로 보내고 서버가 돌려준 칸으로 칠한다. 답이 오면 미리보기 겹을 모두 걷고 서버 값(patch · full)을
// 칠한 뒤, 아직 ack 가 오지 않은 op 의 미리보기만 그 위에 다시 칠한다 — 서버가 버린 op(다른 세대 · 꼴 틀림 · 잠긴 줄)의
// 미리보기는 그렇게 서버 값으로 돌아간다.
import { boxAck, boxQueue, createBox, type Box, type GridOp } from '../core/outbox.ts'
import type { DraftCells, GridStore, LocalCell, PatchCell } from '../model/store.ts'

export interface Counts {
  cells: number
  rows: number
  errors: number
  undo: number
  redo: number
}

export interface OpsReply {
  acks: Record<string, number>
  rev: number
  gen: string
  patch: PatchCell[]
  full: { rev: number; gen: string; draft: DraftCells; counts: Counts } | null
  counts: Counts
  toasts: string[]
}

export interface OpsBody {
  mount: string
  known_rev: number
  ops: GridOp[]
}

export interface Transport {
  send(body: OpsBody): Promise<OpsReply>
}

export type SendState = 'idle' | 'sending' | 'retrying' | 'refused'

export interface SenderStatus {
  state: SendState
  pending: number
  counts: Counts
  rev: number
  gen: string
  toast: string | null
}

// 한 번에 들 수 있는 보낼 칸 수(서버 OUTBOX_CELL_LIMIT 30,000 과 같은 뜻).
export const OUTBOX_CELLS = 30_000
const RETRY_MS = 1_000

function newMount(): string {
  const random = typeof crypto !== 'undefined' && 'randomUUID' in crypto ? crypto.randomUUID() : String(Math.random())
  return 'm-' + random.replace(/-/g, '').slice(0, 12)
}

export class OpSender {
  readonly mount = newMount()
  private box: Box = createBox()
  private previews = new Map<number, LocalCell[]>()
  private inFlight = false
  private timer: ReturnType<typeof setTimeout> | null = null
  private listeners = new Set<() => void>()
  private status: SenderStatus

  constructor(
    private readonly store: GridStore,
    private readonly transport: Transport,
    start: { rev: number; gen: string; counts: Counts },
  ) {
    this.status = { state: 'idle', pending: 0, counts: start.counts, rev: start.rev, gen: start.gen, toast: null }
  }

  snapshot(): SenderStatus {
    return this.status
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }

  /** op 하나를 칠하고(preview) 쌓아 보낸다. 칸 상한을 넘으면 false(아무것도 하지 않음). */
  queue(op: GridOp, preview: readonly LocalCell[] = []): boolean {
    const queued = boxQueue(this.box, { ...op, table: this.store.shell.table, gen: this.status.gen }, OUTBOX_CELLS, Date.now())
    if (!queued) return false
    if (preview.length) {
      this.previews.set(queued.seq, preview.slice())
      this.store.paintLocal(preview)
    }
    this.set({ pending: this.box.ops.length })
    void this.flush()
    return true
  }

  /** 아직 서버 답을 못 받은 칸 고침(되돌리기 · 다시 실행 밖)이 있는가 — 되돌릴 것이 있는지 가를 때 쓴다(지금 egHistory 와 같다). */
  hasPendingEdits(): boolean {
    return this.box.ops.some((op) => op.op !== 'undo' && op.op !== 'redo')
  }

  undo(): boolean {
    return this.queue({ op: 'undo' })
  }

  redo(): boolean {
    return this.queue({ op: 'redo' })
  }

  /** 편집 취소 · 적용 뒤 — 서버가 새 세대 · 판을 주면 그것으로 맞춘다(보낼 목록의 옛 op 는 서버가 세어 버린다). */
  reset(next: { rev: number; gen: string; counts: Counts }): void {
    this.previews.clear()
    this.store.clearOverlay()
    this.set({ rev: next.rev, gen: next.gen, counts: next.counts })
  }

  async flush(): Promise<void> {
    if (this.inFlight || !this.box.ops.length) return
    this.inFlight = true
    this.set({ state: 'sending' })
    const ops = this.box.ops.slice()
    let reply: OpsReply
    try {
      reply = await this.transport.send({ mount: this.mount, known_rev: this.status.rev, ops })
    } catch (error) {
      this.inFlight = false
      // 서버가 거절한 요청(4xx — 번호를 잃음 · 너무 큼 · 꼴 틀림)은 다시 보내도 같다 — 멈추고 글을 보인다. 다음 고침이 다시 보낸다.
      const status = typeof error === 'object' && error !== null && 'status' in error ? Number((error as { status: unknown }).status) : 0
      if (status >= 400 && status < 500) {
        const message = error instanceof Error ? error.message : String(status)
        this.set({ state: 'refused', toast: message })
        return
      }
      this.set({ state: 'retrying' })
      if (this.timer === null) {
        this.timer = setTimeout(() => {
          this.timer = null
          void this.flush()
        }, RETRY_MS)
      }
      return
    }
    this.inFlight = false
    this.receive(reply)
    if (this.box.ops.length) void this.flush()
    else this.set({ state: 'idle' })
  }

  private receive(reply: OpsReply): void {
    const acked = reply.acks[this.mount] ?? 0
    boxAck(this.box, acked)
    for (const seq of Array.from(this.previews.keys())) if (seq <= acked) this.previews.delete(seq)
    this.store.clearOverlay()
    if (reply.full) this.store.replaceDraft(reply.full.draft)
    if (reply.patch.length) this.store.applyPatch(reply.patch)
    // 아직 답을 못 받은 op 의 미리보기는 서버 값 위에 다시 칠한다.
    for (const preview of this.previews.values()) this.store.paintLocal(preview)
    this.set({
      rev: reply.rev,
      gen: reply.gen,
      counts: reply.counts,
      pending: this.box.ops.length,
      toast: reply.toasts.length ? reply.toasts.join(' · ') : null,
    })
  }

  private set(patch: Partial<SenderStatus>): void {
    this.status = { ...this.status, ...patch }
    for (const listener of this.listeners) listener()
  }
}
