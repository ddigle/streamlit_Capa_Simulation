// Purpose: 편집 표 바닥 — 보낼 목록(seq · ack).
// 지금 범용 그리드 eg_pure.js `<eg-outbox>` 와 쌍둥이(공용 사례 파일로 맞댄다). Streamlit 상태 값 대신 HTTP 로
// 나르지만 「마운트별 seq · 서버가 정본 · 응답에 ack」 규약은 그대로라 서버 services/edit_grid.new_ops 가 같은 꼴을 받는다.

export interface GridOp {
  op: string
  table?: string
  gen?: string
  rows?: readonly string[]
  cols?: readonly string[]
  values?: readonly (readonly (string | number | null)[])[]
  src?: { rows: readonly string[]; cols: readonly string[] }
  dir?: string
  [key: string]: unknown
}

export interface QueuedOp extends GridOp {
  seq: number
  at: number
}

export interface Box {
  seq: number
  ops: QueuedOp[]
}

/** 실어 보내는 크기 — write 는 값 칸, 채우기 · 비우기 · 되돌리기는 줄 + 칸 이름 수. */
export function opCells(op: GridOp): number {
  if (op.op === 'write') return (op.values || []).reduce((sum, line) => sum + line.length, 0)
  if (op.op === 'fill' || op.op === 'clear' || op.op === 'revert') return (op.rows || []).length + (op.cols || []).length
  return 1
}

export function createBox(): Box {
  return { seq: 0, ops: [] }
}

export function boxCells(box: Box): number {
  return box.ops.reduce((sum, op) => sum + opCells(op), 0)
}

/** 넣는다 — 칸 상한을 넘으면 넣지 않고 null. */
export function boxQueue(box: Box, op: GridOp, limit: number, now: number): QueuedOp | null {
  if (boxCells(box) + opCells(op) > limit) return null
  box.seq += 1
  const queued: QueuedOp = { ...op, seq: box.seq, at: now }
  box.ops.push(queued)
  return queued
}

/** ack 가 온 seq 이하를 뺀다 — 뺀 수. */
export function boxAck(box: Box, seq: number): number {
  const before = box.ops.length
  box.ops = box.ops.filter((op) => op.seq > seq)
  return before - box.ops.length
}

/** 그 표의 이력 세대(gen)가 바뀐 뒤의 옛 세대 op — 빼지 않는다(서버가 버리며 세어 알리고 ack 가 지운다). */
export function boxStale(box: Box, table: string, gen: string): QueuedOp[] {
  return box.ops.filter((op) => op.table === table && op.gen !== gen)
}

/** 아직 ack 가 오지 않은 같은 op(seq · at 밖의 칸이 모두 같은 것)가 있는가 — 두 번 누름의 둘째를 거른다. */
export function boxHasOp(box: Box, op: GridOp): boolean {
  const keys = Object.keys(op).filter((key) => key !== 'seq' && key !== 'at')
  return box.ops.some((queued) => keys.every((key) => JSON.stringify(queued[key]) === JSON.stringify(op[key])))
}
