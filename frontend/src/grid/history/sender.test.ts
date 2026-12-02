// Purpose: 보내기 장치 — 서버가 거절한 요청(4xx)은 다시 보내지 않고 멈추며, 닿지 않음 · 5xx 는 다시 보낸다.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { GridStore } from '../model/store.ts'
import { OpSender, type OpsBody, type OpsReply, type Transport } from './sender.ts'

const SHELL = {
  table: 'RQ_DEMO',
  title: '데모',
  keyCols: [{ name: '공정' }],
  valueCols: ['202701'],
  fmt: { kind: 'sig', digits: 6 },
  rows: 1,
  keys: ['A'],
  keyText: [['A']],
  values: [[1]],
}
const START = { rev: 0, gen: 'g1', counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0 } }

class Failing implements Transport {
  calls = 0
  constructor(private readonly status: number | null) {}

  send(_body: OpsBody): Promise<OpsReply> {
    this.calls += 1
    const error = this.status === null ? new TypeError('Failed to fetch') : Object.assign(new Error('그 편집본을 찾지 못했습니다.'), { status: this.status })
    return Promise.reject(error)
  }
}

afterEach(() => vi.useRealTimers())

describe('보내기 장치', () => {
  it('4xx 는 멈추고 서버 글을 보인다(1초마다 다시 보내지 않는다) — 받지 않은 고침의 미리보기는 걷고 새 고침은 받지 않는다', async () => {
    vi.useFakeTimers()
    const transport = new Failing(404)
    const store = new GridStore(SHELL)
    const sender = new OpSender(store, transport, START)
    sender.queue({ op: 'write', rows: ['A'], cols: ['202701'], values: [['2']] }, [{ r: 0, vc: 0, value: 2, bad: null }])
    await vi.advanceTimersByTimeAsync(5_000)
    expect(transport.calls).toBe(1)
    expect(sender.snapshot()).toMatchObject({ state: 'refused', toast: '그 편집본을 찾지 못했습니다.', pending: 0 })
    // 서버에 없는 고침을 고친 칸으로 칠해 두지 않는다.
    expect([store.value(0, 0), store.isDirty(0, 0)]).toEqual([1, false])
    expect(sender.queue({ op: 'write', rows: ['A'], cols: ['202701'], values: [['3']] }, [{ r: 0, vc: 0, value: 3, bad: null }])).toBe(false)
    expect(sender.undo()).toBe(false)
    await vi.advanceTimersByTimeAsync(5_000)
    expect(transport.calls).toBe(1)
    expect([store.value(0, 0), sender.snapshot().pending]).toEqual([1, 0])
  })

  it('닿지 않음 · 5xx 는 1초 뒤 다시 보낸다', async () => {
    vi.useFakeTimers()
    for (const status of [null, 503]) {
      const transport = new Failing(status)
      const sender = new OpSender(new GridStore(SHELL), transport, START)
      sender.queue({ op: 'undo' })
      await vi.advanceTimersByTimeAsync(2_100)
      expect(transport.calls).toBe(3)
      expect(sender.snapshot().state).toBe('retrying')
    }
  })
})

// 답을 손으로 놓아 주는 서버 — 보낸 본문을 쥐고, release(답)이 그 요청에 답한다.
class Manual implements Transport {
  bodies: OpsBody[] = []
  private waiting: ((reply: OpsReply) => void)[] = []

  send(body: OpsBody): Promise<OpsReply> {
    this.bodies.push(body)
    return new Promise<OpsReply>((resolve) => this.waiting.push(resolve))
  }

  release(patch: OpsReply['patch'], counts: Partial<OpsReply['counts']> = {}): void {
    const body = this.bodies[this.bodies.length - this.waiting.length]
    const last = body?.ops[body.ops.length - 1]
    this.waiting.shift()?.({
      acks: { [body?.mount ?? '']: last ? Number(last.seq) : 0 },
      rev: this.bodies.length,
      gen: 'g1',
      patch,
      full: null,
      counts: { cells: 0, rows: 0, errors: 0, undo: 0, redo: 0, ...counts },
      toasts: [],
    })
  }
}

const TWO = { ...SHELL, rows: 2, keys: ['A', 'B'], keyText: [['A', 'B']], values: [[1], [2]] }

describe('보내기 장치 — 미리보기는 서버 값 위의 한 겹', () => {
  it('서버가 버린 op(바뀐 칸 없음)의 미리보기는 답이 오면 걷혀 서버 값이 보인다', async () => {
    const store = new GridStore(TWO)
    const transport = new Manual()
    const sender = new OpSender(store, transport, START)
    sender.queue({ op: 'write', rows: ['A'], cols: ['202701'], values: [['9']] }, [{ r: 0, vc: 0, value: 9, bad: null }])
    expect([store.value(0, 0), store.isDirty(0, 0)]).toEqual([9, true])
    transport.release([])
    await vi.waitFor(() => expect(sender.snapshot().pending).toBe(0))
    expect([store.value(0, 0), store.isDirty(0, 0)]).toEqual([1, false])
  })

  it('ack 뒤에도 아직 답을 못 받은 op 의 미리보기는 서버 값 위에 다시 칠한다', async () => {
    const store = new GridStore(TWO)
    const transport = new Manual()
    const sender = new OpSender(store, transport, START)
    sender.queue({ op: 'write', rows: ['A'], cols: ['202701'], values: [['5']] }, [{ r: 0, vc: 0, value: 5, bad: null }])
    sender.queue({ op: 'write', rows: ['A'], cols: ['202701'], values: [['7']] }, [{ r: 0, vc: 0, value: 7, bad: null }])
    sender.queue({ op: 'write', rows: ['B'], cols: ['202701'], values: [['8']] }, [{ r: 1, vc: 0, value: 8, bad: null }])
    expect(transport.bodies.map((body) => body.ops.length)).toEqual([1])
    transport.release([{ r: 0, c: 0, v: 5, dirty: true, bad: null }], { cells: 1 })
    await vi.waitFor(() => expect(transport.bodies).toHaveLength(2))
    // 첫 op 의 답(A=5)이 왔어도 아직 가는 중인 A=7 · B=8 이 보인다.
    expect([store.value(0, 0), store.value(1, 0)]).toEqual([7, 8])
    transport.release([
      { r: 0, c: 0, v: 7, dirty: true, bad: null },
      { r: 1, c: 0, v: 8, dirty: true, bad: null },
    ])
    await vi.waitFor(() => expect(sender.snapshot().pending).toBe(0))
    expect([store.value(0, 0), store.value(1, 0), store.isDirty(1, 0)]).toEqual([7, 8, true])
  })

  it('편집 취소 · 적용 뒤 맞춤(reset)은 남은 미리보기를 걷는다', () => {
    const store = new GridStore(TWO)
    const sender = new OpSender(store, new Manual(), START)
    sender.queue({ op: 'write', rows: ['B'], cols: ['202701'], values: [['4']] }, [{ r: 1, vc: 0, value: 4, bad: null }])
    expect(store.value(1, 0)).toBe(4)
    sender.reset({ rev: 3, gen: 'g2', counts: START.counts })
    expect([store.value(1, 0), store.isDirty(1, 0)]).toEqual([2, false])
  })
})

describe('보내기 장치 — 한 요청의 크기는 서버 상한 안', () => {
  it('요청 하나가 걸린 동안 op 가 서버 상한(껍데기 limits.opsPerRequest)보다 많이 쌓이면 나눠 보내고 모두 차례로 ack 된다', async () => {
    const store = new GridStore({ ...TWO, limits: { opsPerRequest: 500, bodyBytes: 2_000_000 } })
    const transport = new Manual()
    const sender = new OpSender(store, transport, START)
    for (let k = 0; k < 1_201; k += 1) sender.queue({ op: 'write', rows: ['A'], cols: ['202701'], values: [[String(k)]] })
    for (let round = 0; round < 4; round += 1) {
      await vi.waitFor(() => expect(transport.bodies).toHaveLength(round + 1))
      transport.release([])
    }
    await vi.waitFor(() => expect(sender.snapshot().pending).toBe(0))
    expect(transport.bodies.map((body) => body.ops.length)).toEqual([1, 500, 500, 200])
    const seqs = transport.bodies.flatMap((body) => body.ops.map((op) => op.seq))
    expect(seqs).toEqual(Array.from({ length: 1_201 }, (_, k) => k + 1))
    expect(sender.snapshot().state).toBe('idle')
  })

  it('본문 바이트 상한(limits.bodyBytes)도 넘지 않게 나눈다(한글은 UTF-8 바이트로 잰다)', async () => {
    const store = new GridStore({ ...TWO, limits: { opsPerRequest: 500, bodyBytes: 4_000 } })
    const transport = new Manual()
    const sender = new OpSender(store, transport, START)
    sender.queue({ op: 'undo' })
    for (let k = 0; k < 6; k += 1) sender.queue({ op: 'write', rows: ['A'], cols: ['202701'], values: [['가'.repeat(300)]] })
    let released = 0
    for (;;) {
      await vi.waitFor(() => expect(transport.bodies.length > released || !sender.snapshot().pending).toBe(true))
      if (transport.bodies.length <= released) break
      transport.release([])
      released += 1
    }
    expect(sender.snapshot().pending).toBe(0)
    const sizes = transport.bodies.map((body) => new TextEncoder().encode(JSON.stringify(body)).length)
    expect(Math.max(...sizes)).toBeLessThanOrEqual(4_000)
    expect(transport.bodies.flatMap((body) => body.ops).length).toBe(7)
  })
})

describe('보내기 장치 — 다 보낸 뒤 판정(settled)', () => {
  it('보내는 중이면 답이 와 목록이 빈 뒤 풀리고, 거절 뒤에는 곧바로 풀린다', async () => {
    const store = new GridStore(TWO)
    const transport = new Manual()
    const sender = new OpSender(store, transport, START)
    await sender.settled()
    sender.queue({ op: 'write', rows: ['A'], cols: ['202701'], values: [['5']] }, [{ r: 0, vc: 0, value: 5, bad: null }])
    sender.queue({ op: 'write', rows: ['B'], cols: ['202701'], values: [['6']] }, [{ r: 1, vc: 0, value: 6, bad: null }])
    let done = false
    const waiting = sender.settled().then(() => (done = true))
    transport.release([{ r: 0, c: 0, v: 5, dirty: true, bad: null }], { cells: 1 })
    await vi.waitFor(() => expect(transport.bodies).toHaveLength(2))
    expect(done).toBe(false)
    transport.release([{ r: 1, c: 0, v: 6, dirty: true, bad: null }], { cells: 2 })
    await waiting
    expect(sender.snapshot().counts.cells).toBe(2)
    const refused = new OpSender(new GridStore(TWO), new Failing(404), START)
    refused.queue({ op: 'undo' })
    await refused.settled()
    expect(refused.snapshot().state).toBe('refused')
  })
})
