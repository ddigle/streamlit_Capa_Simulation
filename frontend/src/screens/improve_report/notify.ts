// Purpose: 개선 보고 화면 알림 길 한 곳 — 창구 답에 실린 알림(notices)은 그대로, 알림 없는 거절은 서버 글을 실은 동작 결과 경고(FL-03) · 실패(FL-04)로, 보고 몫 사건(IM-08 · IM-09 · IM-10)은 장 수를 실어 알림창에 낸다.
import type { AlertNote } from '../../api/types.ts'
import type { WriteAnswer } from '../../api/write.ts'
import { alertsStore } from '../../state/alerts.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { PAGE } from './texts.ts'

/** 경고(FL-03)로 낼 거절 코드 — 등급 · 신원 · 없어짐 · 판 꼴 · 보기만 · 판 어긋남 · 끈 서버. 그 밖(저장소 · 붐빔 · 꼴)은 실패(FL-04). */
const CHECK_CODES: ReadonlySet<string> = new Set(['grade', 'login_required', 'gone', 'too_new', 'improve_read_only', 'conflict', 'stale', 'improve_off'])

let serial = 0

function nextId(): string {
  serial += 1
  return `${PAGE.href}-${Date.now()}-${serial}`
}

export function notify(notes: readonly AlertNote[]): void {
  if (notes.length) alertsStore.getState().ingest(notes, PAGE)
}

/** 답 data 의 알림 줄(없으면 빈 줄). */
export function noticesOf(data: unknown): AlertNote[] {
  if (!data || typeof data !== 'object') return []
  const notes = (data as { notices?: unknown }).notices
  return Array.isArray(notes) ? (notes as AlertNote[]) : []
}

/** 한 번 일어난 결과 하나(서버 글 그대로) — 경고 · 실패. */
export function notifyText(text: string, check: boolean): void {
  notify([{ id: nextId(), code: check ? 'FL-03' : 'FL-04', kind: 'event', level: check ? 'check' : 'error', short: text, full: text }])
}

/** 보고 몫 사건 하나 — 코드 · 단계 · 글(장 수를 실은 글). id 를 주면 같은 사건은 한 줄이다. */
export function notifyEvent(code: 'IM-08' | 'IM-09' | 'IM-10', level: 'check' | 'error', text: string, id?: string): void {
  notify([{ id: id ?? nextId(), code, kind: 'event', level, short: text, full: text }])
}

/** 거절 · 실패 답 — 실린 알림이 있으면 그것, 없으면 서버 글을 경고 · 실패로. */
export function notifyRefusal(answer: Pick<WriteAnswer<unknown>, 'code' | 'message' | 'data'>): void {
  const notes = noticesOf(answer.data)
  if (notes.length) {
    notify(notes)
    return
  }
  notifyText(answer.message ?? SHELL_TEXT.failed, answer.code !== null && CHECK_CODES.has(answer.code))
}
