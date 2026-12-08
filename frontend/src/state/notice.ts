// Purpose: 공지 받기 — 열린 탭이 10초마다 `GET /capa/notice` 를 묻고 판이 오른 공지를 알림 칸(GL-09)과 공지 칩에 싣는다.
// 지금 앱은 툴바 iframe 의 공지 물음(sso_reconnect `_NOTICE_POLL`)이 알림 칸 입구(`__capaAlerts.notice` — alert_center.js applyNotice)에
// 넘겼다. React 틀에는 회차 data 길이 없어 물음 하나가 정본이다 — 그래서 받는 규칙(`<alerts-notice>` noticeNewer)에서 「물음 응답은
// data 가 받은 표지와 같을 때만」 을 뺐다(처음이거나 표지가 다르면 받는다 — 재시작 뒤 새 표지를 물음이 먼저 싣는다).
// 묻는 조건(`noticeWanted`)은 통합인증 켜짐이다 — 켜진 새 서버는 문지기 · 로그인 경로 묶음(sso_routes)에 공지 경로가 함께 선다. 꺼진
// 시험 빌드 서버에는 그 경로가 없어(host.py — `/capa/*` 404) 묻으면 탭마다 콘솔 오류 하나가 남는다. 404 를 받으면 이 문서는 더 묻지 않는다.
import { createStore, useStore } from 'zustand'
import { appPath } from '../api/root.ts'
import type { AlertNote } from '../api/types.ts'
import { SESSION } from '../text/gen/session.ts'
import { alertsStore } from './alerts.ts'

/** 공지 칸(지금 notice_board.view) — 시각은 서버가 지은 KST 글이다. */
export type NoticeView = { id: string; text: string; sender: string; sent: string; until: string; untilMs: number }

/** 받은 공지 꼴 — 프로세스 표지 · 판 · 공지(없으면 null). */
export type HeldNotice = { mark: string; rev: number; notice: NoticeView | null }

type Payload = { mark: string; rev: number; notice?: unknown; note?: unknown }

// <notice-rule>
/** 물음 답 글 → 꼴. JSON 이 아니거나(앞단이 낸 HTML 등) 표지 · 판이 없으면 null(지금 sso_reconnect noticeRead). */
export function readNotice(text: string): Payload | null {
  let payload: unknown
  try {
    payload = JSON.parse(text)
  } catch {
    return null
  }
  if (!payload || typeof payload !== 'object') return null
  const { mark, rev } = payload as { mark?: unknown; rev?: unknown }
  if (typeof mark !== 'string' || typeof rev !== 'number' || !Number.isFinite(rev)) return null
  return payload as Payload
}

/** 받아들일까 — 처음이거나 프로세스 표지가 다르면(재시작) 받고, 같으면 판이 오른 것만(지금 alert_center noticeNewer — 물음 하나가
 *  정본이라 「물음은 표지가 같을 때만」 은 뺐다). */
export function noticeNewer(held: HeldNotice | null, payload: Payload): boolean {
  if (!held || held.mark !== payload.mark) return true
  return payload.rev > held.rev
}

/** 공지 칸의 꼴을 본다 — 글 · id 가 있고 끝 시각이 수일 때만(지금 alert_center noticeOf). */
export function noticeOf(value: unknown): NoticeView | null {
  if (!value || typeof value !== 'object') return null
  const raw = value as Record<string, unknown>
  const untilMs = Number(raw.until_ms)
  if (typeof raw.id !== 'string' || !raw.id || typeof raw.text !== 'string' || !Number.isFinite(untilMs)) return null
  const text = (key: string) => (typeof raw[key] === 'string' ? raw[key] : '')
  return { id: raw.id, text: raw.text, sender: text('sender'), sent: text('sent'), until: text('until'), untilMs }
}

/** 물음 답의 상태 → 할 일. 401 은 멈춤(만료 · 로그아웃한 탭이 문지기를 두드리지 않게 — 지금 noticeStep), 404 는 이 서버에 경로가
 *  없음(꺼진 시험 빌드 — 다시 묻지 않음), 2xx 는 읽음, 그 밖(5xx · 시작 임시 응답 · 앞단 거절 · 답 없음)은 다음 차례. */
export function noticeStep(status: number | null): 'stop' | 'absent' | 'read' | 'next' {
  if (status === 401) return 'stop'
  if (status === 404) return 'absent'
  if (status !== null && status >= 200 && status < 300) return 'read'
  return 'next'
}
// </notice-rule>

/** 묻는 탭인가 — 통합인증이 켜진 서버(문지기 · 공지 경로가 함께 선다). */
export function noticeWanted(me: { sso?: string } | undefined): boolean {
  return me?.sso === 'on'
}

export const noticeStore = createStore<{ held: HeldNotice | null }>()(() => ({ held: null }))

export function useNotice(): NoticeView | null {
  return useStore(noticeStore, (state) => state.held?.notice ?? null)
}

/** 공지 꼴 하나를 받는다 — 받아들이면 칩 값을 갈고 상태 표지(GL-09)를 알림 칸 상태 길로 넣는다(화면 없는 꼴 — 지금 pageless). */
export function applyNotice(payload: Payload): boolean {
  if (!noticeNewer(noticeStore.getState().held, payload)) return false
  noticeStore.setState({ held: { mark: payload.mark, rev: payload.rev, notice: noticeOf(payload.notice) } })
  const note = payload.note && typeof payload.note === 'object' && (payload.note as { code?: unknown }).code ? (payload.note as AlertNote) : null
  if (note) alertsStore.getState().ingest([note], { title: '', href: '' })
  return true
}

/** 물음 하나 — 상한(PROBE_TIMEOUT_MS) 안에 답이 없으면 끊고 답 없음(null). 쿠키를 싣고 담아 두지 않는다. */
async function ask(fetcher: typeof fetch): Promise<{ status: number | null; text: string; reason: string | null }> {
  const stop = new AbortController()
  const timer = window.setTimeout(() => stop.abort(), SESSION.times.probeTimeoutMs)
  try {
    const response = await fetcher(appPath(SESSION.paths.notice), { credentials: 'same-origin', cache: 'no-store', signal: stop.signal })
    const step = noticeStep(response.status)
    const reason = response.headers.get(SESSION.headers.reason)
    return { status: response.status, text: step === 'read' ? await response.text() : '', reason }
  } catch {
    return { status: null, text: '', reason: null }
  } finally {
    window.clearTimeout(timer)
  }
}

/** 공지 물음을 건다 — 곧바로 한 번(새로 연 탭은 이미 서 있는 공지를 곧 본다 — React 틀에는 회차 data 가 없다), 그 뒤 답을 받은 때에서
 *  NOTICE_POLL_MS 마다. 401 · 404 면 이 문서는 멈춘다(`onEnded` — 401 이면 세션 띠가 그 까닭을 받는다). 돌려준 함수로 멈춘다. */
export function startNoticePoll(options: {
  fetcher?: typeof fetch
  onEnded?: (status: number, reason: string | null) => void
} = {}): () => void {
  const fetcher = options.fetcher ?? ((input, init) => window.fetch(input, init))
  let stopped = false
  let timer = 0
  const round = async () => {
    if (stopped) return
    const answer = await ask(fetcher)
    if (stopped) return
    const step = noticeStep(answer.status)
    if (step === 'stop' || step === 'absent') {
      stopped = true
      options.onEnded?.(answer.status ?? 0, answer.reason)
      return
    }
    if (step === 'read') {
      const payload = readNotice(answer.text)
      if (payload) applyNotice(payload)
    }
    timer = window.setTimeout(() => void round(), SESSION.times.noticePollMs)
  }
  void round()
  return () => {
    stopped = true
    window.clearTimeout(timer)
  }
}
