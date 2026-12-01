// 보내기 장치 — 서버가 거절한 요청(4xx)은 다시 보내지 않고 멈추며, 닿지 않음 · 5xx 는 다시 보낸다.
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
  it('4xx 는 멈추고 서버 글을 보인다(1초마다 다시 보내지 않는다)', async () => {
    vi.useFakeTimers()
    const transport = new Failing(404)
    const sender = new OpSender(new GridStore(SHELL), transport, START)
    sender.queue({ op: 'write', rows: ['A'], cols: ['202701'], values: [['2']] })
    await vi.advanceTimersByTimeAsync(5_000)
    expect(transport.calls).toBe(1)
    expect(sender.snapshot()).toMatchObject({ state: 'refused', toast: '그 편집본을 찾지 못했습니다.', pending: 1 })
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
