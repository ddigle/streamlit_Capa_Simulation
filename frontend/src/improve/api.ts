// Purpose: 개선 카드 창구 부르기 — 카드 · 사진 · 분류 · 보기 경로를 한 곳에서 부르고, 사진은 동시 수 상한 안에서 받고 올리며, 받은 엑셀을 서버 이름으로 저장한다.
// 읽기는 거절도 봉투로 받는다(403 멈춤 · 404 gone · 503 unset 을 화면이 그린다). 쓰기 열쇠는 부르는 쪽 ResendKey 가 쥔다.
import { API_PREFIX, ApiError, capaHeaders, getBlob, type Envelope } from '../api/client.ts'
import { fetchAnswer, refusalIn, sendJson, type WriteAnswer } from '../api/write.ts'
import { notePairMove } from '../state/pairMove.ts'
import { SPLIT_HEADER, uploadBody } from './photoPrep.ts'
import type {
  ImproveAroundAnswer,
  ImproveCardAnswer,
  ImproveCardsView,
  ImproveCategoriesAnswer,
  ImproveMapFab,
  ImproveMapFloor,
  ImprovePurgePreview,
  ImproveReportView,
  ImproveSide,
  ImproveWriteResult,
} from './types.ts'

/** react-query 열쇠 머리 — 쓰기 뒤 이 머리째 무른다. */
export const IMPROVE_KEY = ['improve'] as const
/** 사진 동시 받기 수 — 서버 improve_gate.PHOTO_READERS 와 같다(tests/test_improve_front_constants.py 맞댐). */
export const PHOTO_PARALLEL = 2
/** 503 에 Retry-After 가 없을 때 다시 받기까지. */
const PHOTO_RETRY_FALLBACK_MS = 1000

const CARDS = '/improve/cards'
const cardPath = (no: number) => `${CARDS}/${no}`
const withQuery = (path: string, query: string) => (query ? `${path}?${query}` : path)

// --------------------------------------------------------------------------- 읽기
export function readMapFab(query: string): Promise<WriteAnswer<ImproveMapFab>> {
  return fetchAnswer(withQuery('/views/improve_map/fab', query))
}

export function readMapFloor(floor: string, query: string): Promise<WriteAnswer<ImproveMapFloor>> {
  return fetchAnswer(withQuery(`/views/improve_map/floors/${encodeURIComponent(floor)}`, query))
}

export function readCards(query: string): Promise<WriteAnswer<ImproveCardsView>> {
  return fetchAnswer(withQuery('/views/improve_cards', query))
}

export function readCard(no: number): Promise<WriteAnswer<ImproveCardAnswer>> {
  return fetchAnswer(cardPath(no))
}

export function readPurgePreview(no: number): Promise<WriteAnswer<ImprovePurgePreview>> {
  return fetchAnswer(`${cardPath(no)}/purge_preview`)
}

export function readReport(query: string): Promise<WriteAnswer<ImproveReportView>> {
  return fetchAnswer(withQuery('/views/improve_report', query))
}

export function readCategories(): Promise<WriteAnswer<ImproveCategoriesAnswer>> {
  return fetchAnswer('/improve/categories')
}

export function readAround(floor: string, x: number, y: number, asof: string): Promise<WriteAnswer<ImproveAroundAnswer>> {
  const query = new URLSearchParams({ floor, x: String(x), y: String(y), asof })
  return fetchAnswer(`/improve/around?${query.toString()}`)
}

// --------------------------------------------------------------------------- 쓰기
export type CreateBody = { floor: string; x: number; y: number; asof: string; title: string; text: string; cat: number | null; before: string }
export type EditBody = { rev: number; title?: string; text?: string; cat?: number | null; before?: string; after?: string | null }
export type CategoriesBody = { rev: number; items: { id: number | null; name: string; letter: string; retired: boolean }[] }

export function createCard(body: CreateBody, key: string): Promise<WriteAnswer<ImproveWriteResult>> {
  return sendJson('POST', CARDS, body, key)
}

export function editCard(no: number, body: EditBody, key: string): Promise<WriteAnswer<ImproveWriteResult>> {
  return sendJson('PATCH', cardPath(no), body, key)
}

export function hideCard(no: number, key: string): Promise<WriteAnswer<ImproveWriteResult>> {
  return sendJson('POST', `${cardPath(no)}/hide`, {}, key)
}

export function restoreCard(no: number, key: string): Promise<WriteAnswer<ImproveWriteResult>> {
  return sendJson('POST', `${cardPath(no)}/restore`, undefined, key)
}

export function purgeCard(no: number, rev: number, key: string): Promise<WriteAnswer<ImproveWriteResult>> {
  return sendJson('DELETE', `${cardPath(no)}?rev=${rev}`, undefined, key)
}

export function removePhoto(no: number, pid: number, key: string): Promise<WriteAnswer<ImproveWriteResult>> {
  return sendJson('DELETE', `${cardPath(no)}/photos/${pid}`, undefined, key)
}

export function restorePhoto(no: number, pid: number, key: string): Promise<WriteAnswer<ImproveWriteResult>> {
  return sendJson('POST', `${cardPath(no)}/photos/${pid}/restore`, undefined, key)
}

export function saveCategories(body: CategoriesBody, key: string): Promise<WriteAnswer<ImproveWriteResult>> {
  return sendJson('PUT', '/improve/categories', body, key)
}

type Parsed<T> = Envelope<T> & { error?: unknown; message?: unknown }

/** 창구 답(봉투) → 쓰기 답 — sendJson 과 같은 풀기(판 머리가 없거나 JSON 이 아니면 「서버가 바뀌었다」). */
async function answerOf<T>(response: Response): Promise<WriteAnswer<T>> {
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  notePairMove(response)
  let parsed: Parsed<T>
  try {
    parsed = (await response.json()) as Parsed<T>
  } catch {
    throw new ApiError(response.status, 'not-api')
  }
  const refusal = refusalIn(parsed.data)
  return {
    ok: response.ok && refusal === null,
    status: response.status,
    data: (parsed.data ?? ({} as T)) as T,
    code: typeof parsed.error === 'string' ? parsed.error : (refusal?.code ?? null),
    message: typeof parsed.message === 'string' ? parsed.message : (refusal?.text ?? null),
  }
}

/** R8 사진 올리기 — 보기 판 · 작은 판을 한 본문에 잇고 나눔 자리를 머리에 싣는다. */
export async function uploadPhoto(no: number, side: ImproveSide, view: Blob, thumb: Blob, key: string): Promise<WriteAnswer<ImproveWriteResult>> {
  const { body, split } = uploadBody(view, thumb)
  const response = await fetch(`${API_PREFIX}${cardPath(no)}/photos?side=${side}`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/octet-stream',
      ...capaHeaders(),
      'Idempotency-Key': key,
      [SPLIT_HEADER]: String(split),
    },
    body,
  })
  return answerOf<ImproveWriteResult>(response)
}

// --------------------------------------------------------------------------- 사진 받기(R11)
const waiting: (() => void)[] = []
let running = 0

function aborted(signal: AbortSignal | undefined): boolean {
  return signal?.aborted ?? false
}

/** 동시 PHOTO_PARALLEL 칸 하나를 얻는다 — 걷으면 줄에서 빠지고 false. */
function takeSlot(signal: AbortSignal | undefined): Promise<boolean> {
  if (aborted(signal)) return Promise.resolve(false)
  if (running < PHOTO_PARALLEL) {
    running += 1
    return Promise.resolve(true)
  }
  return new Promise((resolve) => {
    const start = () => {
      signal?.removeEventListener('abort', leave)
      running += 1
      resolve(true)
    }
    const leave = () => {
      const at = waiting.indexOf(start)
      if (at >= 0) waiting.splice(at, 1)
      resolve(false)
    }
    waiting.push(start)
    signal?.addEventListener('abort', leave, { once: true })
  })
}

function freeSlot(): void {
  running -= 1
  waiting.shift()?.()
}

function pause(ms: number, signal: AbortSignal | undefined): Promise<void> {
  return new Promise((resolve) => {
    const timer = setTimeout(done, ms)
    function done() {
      clearTimeout(timer)
      signal?.removeEventListener('abort', done)
      resolve()
    }
    signal?.addEventListener('abort', done, { once: true })
  })
}

/** 사진 받기 결과 — got 은 객체 주소(blob:), missing 은 끝내 없음(503 · 401 밖 4xx 거절 — 지운 사진 · 없는 칸), later 는 일시(503 을 다시
 *  받아도 503 · 로그인 끝남 401 · 연결 실패 · 5xx · 앱 밖 답), aborted 는 걷음. */
export type PhotoGot = { kind: 'got'; url: string } | { kind: 'missing' } | { kind: 'later' } | { kind: 'aborted' }

/** 못 받은 까닭 — 401(로그인 끝남 — 다시 로그인하면 받는 사진)은 없음이 아니라 일시다. */
function failureKind(error: unknown): 'missing' | 'later' {
  if (!(error instanceof ApiError) || error.kind !== 'http' || error.status === 401) return 'later'
  return error.status >= 400 && error.status < 500 ? 'missing' : 'later'
}

/** 동시 PHOTO_PARALLEL 장 안에서 차례로 받고 못 받은 까닭을 가른다. 503 은 Retry-After(없으면 1초) 뒤 한 번 다시 부른다. signal 로 걷으면
 *  줄에서 빠진다. 받은 주소는 부르는 쪽이 URL.revokeObjectURL 로 놓는다. */
export async function fetchPhoto(path: string, signal?: AbortSignal): Promise<PhotoGot> {
  if (!(await takeSlot(signal))) return { kind: 'aborted' }
  try {
    for (let attempt = 0; attempt < 2; attempt += 1) {
      if (aborted(signal)) return { kind: 'aborted' }
      try {
        const blob = await getBlob(path)
        return aborted(signal) ? { kind: 'aborted' } : { kind: 'got', url: URL.createObjectURL(blob) }
      } catch (error) {
        if (attempt > 0 || !(error instanceof ApiError) || error.status !== 503) return { kind: failureKind(error) }
        await pause(error.retryAfterMs ?? PHOTO_RETRY_FALLBACK_MS, signal)
      }
    }
    return { kind: aborted(signal) ? 'aborted' : 'later' }
  } finally {
    freeSlot()
  }
}

/** 동시 PHOTO_PARALLEL 장 안에서 차례로 받아 객체 주소(blob:)를 돌려준다. 503 은 Retry-After(없으면 1초) 뒤 한 번 다시, 그래도
 *  못 받으면 null. signal 로 걷으면 줄에서 빠진다. 받은 주소는 부르는 쪽이 URL.revokeObjectURL 로 놓는다. */
export async function loadPhoto(path: string, signal?: AbortSignal): Promise<string | null> {
  const got = await fetchPhoto(path, signal)
  return got.kind === 'got' ? got.url : null
}

// --------------------------------------------------------------------------- 엑셀(R18 · R21)
const XLSX_FALLBACK_NAME = 'improve_cards.xlsx'
const REPORT_XLSX_FALLBACK_NAME = 'improve_report.xlsx'

function fileNameOf(response: Response, fallback: string): string {
  const disposition = response.headers.get('Content-Disposition') ?? ''
  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(disposition)?.[1]
  if (encoded) return decodeURIComponent(encoded)
  return /filename="([^"]+)"/i.exec(disposition)?.[1] ?? fallback
}

export type XlsxGot = { ok: true; blob: Blob; name: string } | { ok: false; answer: WriteAnswer<unknown> }

async function downloadXlsx(path: string, fallback: string, query: string, ver: number): Promise<XlsxGot> {
  const params = new URLSearchParams(query)
  params.set('v', String(ver))
  const response = await fetch(`${API_PREFIX}${path}?${params.toString()}`, {
    credentials: 'same-origin',
    headers: { Accept: '*/*', ...capaHeaders() },
  })
  if (!response.ok) return { ok: false, answer: await answerOf<unknown>(response) }
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  return { ok: true, blob: await response.blob(), name: fileNameOf(response, fallback) }
}

/** 지금 보기 질의 + v 의 엑셀. 409 stale(그 밖 거절도)은 ok=false 로 돌려준다(화면이 IM-07 알림 · 다시 읽기). */
export function downloadCardsXlsx(query: string, ver: number): Promise<XlsxGot> {
  return downloadXlsx('/improve/cards.xlsx', XLSX_FALLBACK_NAME, query, ver)
}

/** 보고 질의 + v 의 엑셀(R21) — 돌려주는 꼴은 downloadCardsXlsx 와 같다(409 stale 은 ok=false). */
export function downloadReportXlsx(query: string, ver: number): Promise<XlsxGot> {
  return downloadXlsx('/improve/report.xlsx', REPORT_XLSX_FALLBACK_NAME, query, ver)
}

/** 받은 파일을 서버 이름으로 저장한다(화면 상태를 바꾸지 않는다 — 카드 목록 · 개선 보고 엑셀). */
export function saveBlob(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.style.display = 'none'
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
