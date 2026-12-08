// Purpose: 공지 받기(장부 D2)가 실제 공지판 꼴(notice.fixture.json — notice_board.payload)을 받아 알림 칸 GL-09 줄 · 공지 칩을 세우고 걷는지 본다.
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NoticeChip } from '../shell/HeaderChips.tsx'
import { SESSION } from '../text/gen/session.ts'
import { alertsStore } from './alerts.ts'
import fixtures from './notice.fixture.json'
import { applyNotice, noticeNewer, noticeStep, noticeStore, noticeWanted, readNotice, startNoticePoll } from './notice.ts'

const { none, standing, withdrawn } = fixtures

function reset(): void {
  noticeStore.setState({ held: null })
  alertsStore.setState({ rows: [], toasts: [], live: {}, result: null, placed: null, seen: {} })
}

beforeEach(reset)
afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

function answer(status: number, body: string, headers: Record<string, string> = {}): Response {
  return new Response(status === 204 ? null : body, { status, headers })
}

describe('받는 규칙(<notice-rule>)', () => {
  it('JSON 이 아니거나 표지 · 판이 없으면 받지 않는다', () => {
    expect(readNotice('<!doctype html><title>Capa</title>')).toBeNull()
    expect(readNotice('{"rev": 1}')).toBeNull()
    expect(readNotice('{"mark": "a", "rev": "1"}')).toBeNull()
    expect(readNotice(JSON.stringify(standing))?.rev).toBe(1)
  })

  it('처음 · 표지가 다름(재시작)은 받고, 같은 표지는 판이 오른 것만 받는다', () => {
    expect(noticeNewer(null, standing)).toBe(true)
    const held = { mark: standing.mark, rev: 1, notice: null }
    expect(noticeNewer(held, standing)).toBe(false)
    expect(noticeNewer(held, none)).toBe(false)
    expect(noticeNewer(held, withdrawn)).toBe(true)
    expect(noticeNewer(held, { ...none, mark: 'restarted' })).toBe(true)
  })

  it('401 은 멈춤 · 404 는 경로 없음 · 2xx 는 읽음 · 그 밖은 다음 차례', () => {
    expect(noticeStep(401)).toBe('stop')
    expect(noticeStep(404)).toBe('absent')
    expect(noticeStep(200)).toBe('read')
    for (const status of [null, 500, 502, 503, 504, 403]) expect(noticeStep(status)).toBe('next')
  })

  it('통합인증이 켜진 서버에서만 묻는다', () => {
    expect(noticeWanted({ sso: 'on' })).toBe(true)
    expect(noticeWanted({ sso: 'off' })).toBe(false)
    expect(noticeWanted(undefined)).toBe(false)
  })
})

describe('알림 칸 · 공지 칩', () => {
  it('서 있는 공지는 화면 없는 GL-09 상태 줄 하나와 칩 값이 되고, 거두면 줄이 해소된다', () => {
    expect(applyNotice(none)).toBe(true)
    expect(alertsStore.getState().rows).toHaveLength(0)
    expect(applyNotice(standing)).toBe(true)
    const rows = alertsStore.getState().rows
    expect(rows).toHaveLength(1)
    expect(rows[0]).toMatchObject({ code: 'GL-09', kind: 'state', level: 'info', page: '', href: '', resolvedAt: null })
    expect(rows[0]?.short).toBe(standing.note.short)
    expect(noticeStore.getState().held?.notice).toMatchObject({ text: standing.notice?.text, sent: '17:40', until: '18:20' })
    // 같은 판을 다시 받아도 줄이 늘지 않는다.
    expect(applyNotice(standing)).toBe(false)
    expect(applyNotice(withdrawn)).toBe(true)
    expect(alertsStore.getState().rows[0]?.resolvedAt).not.toBeNull()
    expect(noticeStore.getState().held?.notice).toBeNull()
  })

  it('칩을 누르면 머리 · 글 · 끝 줄 판이 열리고 공지가 없으면 칩이 서지 않는다', () => {
    applyNotice(standing)
    const notice = noticeStore.getState().held?.notice ?? null
    const view = render(<NoticeChip notice={notice} texts={{ ...SESSION.notice, close: '닫기' }} />)
    const chip = screen.getByRole('button', { name: SESSION.notice.notice_title })
    fireEvent.click(chip)
    expect(screen.getByRole('heading').textContent).toBe('공지 · 개발자 · 17:40')
    expect(view.container.ownerDocument.body.textContent).toContain(standing.notice?.text ?? '')
    expect(view.container.ownerDocument.body.textContent).toContain('18:20 까지')
    view.rerender(<NoticeChip notice={null} texts={{ ...SESSION.notice, close: '닫기' }} />)
    expect(screen.queryByRole('button', { name: SESSION.notice.notice_title })).toBeNull()
  })
})

describe('물음', () => {
  it('곧바로 한 번 묻고 10초마다 다시 묻는다 — 앞단이 낸 HTML 은 버린다', async () => {
    vi.useFakeTimers()
    const answers = [answer(200, '<!doctype html>'), answer(200, JSON.stringify(standing))]
    const fetcher = vi.fn<typeof fetch>(async () => answers.shift() ?? answer(200, JSON.stringify(standing)))
    const stop = startNoticePoll({ fetcher })
    await vi.advanceTimersByTimeAsync(0)
    expect(fetcher).toHaveBeenCalledTimes(1)
    expect(fetcher.mock.calls[0]?.[0]).toBe(SESSION.paths.notice)
    expect(noticeStore.getState().held).toBeNull()
    await vi.advanceTimersByTimeAsync(SESSION.times.noticePollMs - 1)
    expect(fetcher).toHaveBeenCalledTimes(1)
    await vi.advanceTimersByTimeAsync(1)
    expect(fetcher).toHaveBeenCalledTimes(2)
    expect(noticeStore.getState().held?.rev).toBe(1)
    stop()
    await vi.advanceTimersByTimeAsync(SESSION.times.noticePollMs * 3)
    expect(fetcher).toHaveBeenCalledTimes(2)
  })

  it('401 이면 까닭과 함께 멈추고, 404(경로 없는 서버)도 더 묻지 않는다', async () => {
    vi.useFakeTimers()
    for (const [status, reason] of [
      [401, 'denied'],
      [404, null],
    ] as const) {
      const ended = vi.fn<(status: number, reason: string | null) => void>()
      const fetcher = vi.fn<typeof fetch>(async () => answer(status, 'x', reason ? { [SESSION.headers.reason]: reason } : {}))
      startNoticePoll({ fetcher, onEnded: ended })
      await vi.advanceTimersByTimeAsync(SESSION.times.noticePollMs * 3)
      expect(fetcher).toHaveBeenCalledTimes(1)
      expect(ended).toHaveBeenCalledWith(status, reason)
    }
  })

  it('답이 없거나 5xx 면 다음 차례에 다시 묻는다', async () => {
    vi.useFakeTimers()
    let calls = 0
    const fetcher = vi.fn<typeof fetch>(async () => {
      calls += 1
      if (calls === 1) throw new TypeError('Failed to fetch')
      return answer(503, 'starting', { [SESSION.headers.stage]: '1' })
    })
    const stop = startNoticePoll({ fetcher })
    await act(async () => {
      await vi.advanceTimersByTimeAsync(SESSION.times.noticePollMs * 2)
    })
    expect(fetcher).toHaveBeenCalledTimes(3)
    stop()
  })
})
