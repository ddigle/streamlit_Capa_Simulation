// Purpose: 시험 도우미 — 커뮤니티 통로가 여는 웹소켓의 가짜 하나(보낸 말을 모으고, 열림 · 받음 · 끊김을 손으로 민다).
import type { SocketLike } from './transport.ts'

export class FakeSocket implements SocketLike {
  onopen: ((event: unknown) => void) | null = null
  onmessage: ((event: { data: unknown }) => void) | null = null
  onclose: ((event: { code: number }) => void) | null = null
  onerror: ((event: unknown) => void) | null = null
  readonly sent: Record<string, unknown>[] = []
  closed: number | null = null
  /** 참이면 ping 에 pong 을 돌려주지 않는다(FIN/RST 없이 끊긴 연결). */
  silent = false
  constructor(readonly url = '') {}
  send(data: string): void {
    const message = JSON.parse(data) as Record<string, unknown>
    this.sent.push(message)
    // 허브처럼 ping 에는 pong.
    if (message.t === 'ping' && !this.silent) this.receive({ t: 'pong' })
  }
  close(code = 1000): void {
    this.closed = code
  }
  open(): void {
    this.onopen?.({})
  }
  receive(message: Record<string, unknown>): void {
    this.onmessage?.({ data: JSON.stringify(message) })
  }
  drop(code: number): void {
    this.onclose?.({ code })
  }
}
