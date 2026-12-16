// Purpose: 창구 받기 감싸개 — 같은 출처 · 쿠키는 브라우저가 싣는다.
// 응답 봉투 {data, alerts, versions} 를 푼다.
// 판 머리(X-Capa-Api)가 없거나 JSON 이 아니면 「서버가 바뀌었다」 로 읽는다(되돌린 날 모르는 GET 에 HTML 200 이 오는 자리).
import { useQuery } from '@tanstack/react-query'
import { draftTicket, forgetDraft, noteDraftHeader } from '../state/draftSource.ts'
import { PREVIEW_HEADER, previewGrade, type PreviewGrade } from '../state/gradePreview.ts'
import { notePairMove } from '../state/pairMove.ts'

export const API_PREFIX = '/api/v1'
const TAB_KEY = 'capa-tab-id'
const TAB_HEADER = 'X-Capa-Tab'

export type Envelope<T> = { data: T; alerts: unknown[]; versions: Record<string, unknown> }

export class ApiError extends Error {
  readonly status: number
  /** 'lost' 는 서버 답을 받지 못한 요청이다(api/lostAnswer). */
  readonly kind: 'http' | 'not-api' | 'lost'
  /** 창구 거절 본문의 코드 · 사람이 읽는 글(봉투 꼴 `{error, message}` — 없으면 null). */
  readonly code: string | null
  readonly detail: string | null
  /** 창구가 처리 못 한 오류(code 'unhandled' — 서버 UnhandledGate)의 오류 종류 · 첫 줄(개발자 몫만 — 아니면 빈 글). */
  readonly failure: { kind: string; line: string } | null
  /** 거절 머리 `Retry-After`(초)를 ms 로 — 없거나 꼴이 틀리면 null(무거운 계산 문의 바쁨 거절이 단다). */
  readonly retryAfterMs: number | null

  constructor(
    status: number,
    kind: 'http' | 'not-api' | 'lost',
    code: string | null = null,
    detail: string | null = null,
    failure: { kind: string; line: string } | null = null,
    retryAfterMs: number | null = null,
  ) {
    super(`${kind}:${status}`)
    this.status = status
    this.kind = kind
    this.code = code
    this.detail = detail
    this.failure = failure
    this.retryAfterMs = retryAfterMs
  }
}

/** 무거운 계산 문의 바쁨 거절 코드(서버 heavy_gate.BUSY_CODE — 503 · `Retry-After`). */
export const BUSY_CODE = 'busy'
/** 바쁨 거절을 받은 읽기를 저절로 다시 받는 횟수 상한 — 넘으면 그 읽기는 오류로 서고 띠의 「다시 시도」 를 기다린다(오래 둔 탭이
 *  끝없이 묻지 않게 — 받기는 창이 가려지면 react-query 가 멈춘다). */
export const BUSY_RETRIES = 3
/** `Retry-After` 가 없을 때 다시 받기까지(ms — 서버 BUSY_RETRY_SECONDS 와 같은 값). */
export const BUSY_RETRY_FALLBACK_MS = 5_000

export function isBusy(error: unknown): error is ApiError {
  return error instanceof ApiError && error.code === BUSY_CODE
}

/** 질의 다시 받기 판정(QueryClient 기본) — 바쁨 거절만 상한까지 다시 받는다(그 밖 오류는 지금처럼 다시 받지 않음). */
export function retryBusy(failureCount: number, error: unknown): boolean {
  return isBusy(error) && failureCount < BUSY_RETRIES
}

/** 다시 받기까지 — 서버가 준 `Retry-After` 를 따른다. */
export function busyRetryDelay(_failureCount: number, error: unknown): number {
  return isBusy(error) ? Math.max(0, error.retryAfterMs ?? BUSY_RETRY_FALLBACK_MS) : 0
}

/** `Retry-After` 머리(초 수만 — 날짜 꼴은 읽지 않음) → ms. */
export function retryAfterOf(response: Response): number | null {
  const raw = response.headers.get('Retry-After')
  if (raw === null || !/^\s*\d+\s*$/.test(raw)) return null
  return Number(raw.trim()) * 1000
}

/** 창구가 처리 못 한 오류의 봉투 코드(서버 stop_panel_view.UNHANDLED_CODE) — 바깥 틀이 그 화면 멈춤 판을 세운다(ScreenHost). */
export const UNHANDLED_CODE = 'unhandled'

type Refusal = { code: string | null; detail: string | null; failure: { kind: string; line: string } | null }

/** 거절 본문({data: null, error, message[, failure]})을 읽는다 — JSON 이 아니거나 꼴이 다르면 모두 null. */
async function refusalOf(response: Response): Promise<Refusal> {
  try {
    const body = (await response.json()) as { error?: unknown; message?: unknown; failure?: unknown }
    const raw = body.failure && typeof body.failure === 'object' ? (body.failure as { kind?: unknown; line?: unknown }) : null
    return {
      code: typeof body.error === 'string' ? body.error : null,
      detail: typeof body.message === 'string' ? body.message : null,
      failure: raw && typeof raw.kind === 'string' ? { kind: raw.kind, line: typeof raw.line === 'string' ? raw.line : '' } : null,
    }
  } catch {
    return { code: null, detail: null, failure: null }
  }
}

let memoryTab: string | null = null

function freshMark(): string {
  return crypto.randomUUID().replaceAll('-', '')
}

/** 브라우저 탭 하나의 표지(sessionStorage) — 감사 · 편집본 열쇠용. 신원이 아니다. */
export function tabMark(): string {
  try {
    const known = window.sessionStorage.getItem(TAB_KEY)
    if (known) return known
    const made = freshMark()
    window.sessionStorage.setItem(TAB_KEY, made)
    return made
  } catch {
    memoryTab ??= freshMark()
    return memoryTab
  }
}

const TAB_CHANNEL = 'capa-tab-mark'
type TabMessage = { kind: 'who' | 'mine'; mark: string; from: string }

/** 「탭 복제」 가르기 — 브라우저의 탭 복제는 sessionStorage 를 베껴 두 창이 같은 표지(편집본 열쇠)를 쥔다. 첫 요청 전에 같은
 *  표지를 쥔 살아 있는 창이 있는지 BroadcastChannel 로 묻고, 답이 오면 이 창이 새 표지를 짓는다(지금 앱은 복제 탭이 새 세션 —
 *  state.md 「서버가 탭 id 로 알아채고 새 창에 새 편집본」). 그 뒤로는 다른 창의 물음에 답한다. 채널이 없으면 그대로 둔다. */
export function settleTabMark(waitMs = 150): Promise<void> {
  if (typeof BroadcastChannel === 'undefined') return Promise.resolve()
  const me = freshMark()
  const channel = new BroadcastChannel(TAB_CHANNEL)
  const asked = tabMark()
  // 이 창이 쥔 표지 — 다른 창의 물음에는 이것으로 답한다(가른 뒤 새로 지었으면 새 표지).
  let held = asked
  let taken = false
  channel.onmessage = (event: MessageEvent<TabMessage>) => {
    const message = event.data
    if (message.from === me) return
    if (message.kind === 'mine' && message.mark === asked) taken = true
    if (message.kind === 'who' && message.mark === held) channel.postMessage({ kind: 'mine', mark: message.mark, from: me } satisfies TabMessage)
  }
  channel.postMessage({ kind: 'who', mark: asked, from: me } satisfies TabMessage)
  return new Promise((resolve) => {
    window.setTimeout(() => {
      if (taken) {
        held = freshMark()
        try {
          window.sessionStorage.setItem(TAB_KEY, held)
        } catch {
          memoryTab = held
        }
      }
      resolve()
    }, waitMs)
  })
}

const ACCOUNT_HEADER = 'X-Capa-Account'
let accountSeen: string | null = null

/** 이 문서가 처음 받은 「나」 의 계정(loginid) — 그 뒤 모든 창구 요청에 실어 서버가 쿠키 신원과 견준다(api identity_gate — 같은
 *  브라우저의 다른 탭이 다른 계정으로 로그인하면 409 계정 바뀜 판, 지금 앱 sso_identity 계정 바뀜 멈춤). 처음 값만 쥔다 — 새 계정은
 *  「새로고침」(새 문서)에서 받는다. 꺼짐(신원 없음 — null)은 싣지 않는다. */
export function noteAccount(loginid: string | null | undefined): void {
  if (accountSeen === null && loginid) accountSeen = loginid
}

/** 시험 몫 — 쥔 계정을 지운다. */
export function forgetAccount(): void {
  accountSeen = null
}

const EQUIPMENT_HEADER = 'X-Capa-Eq'
let equipmentPairText: string | null = null

/** 고른 설비 시나리오 쌍(결정 7 — id 둘)을 모든 창구 요청에 싣는다(서버 `EquipmentPairGate` — 꼴 「시나리오:리비전」).
 *  null 이면 싣지 않는다 — 서버가 새 세션 기본값(최신 공식 발행)을 연다. */
export function setEquipmentPairHeader(pair: { scenario: string; revision: string | null } | null): void {
  equipmentPairText = pair ? `${pair.scenario}:${pair.revision ?? ''}` : null
}

/** 머리를 싣지 못하는 내려받기 주소(<a download>)에 붙일 질의 `eq_pair` 값(고른 쌍이 없으면 null). */
export function equipmentPairParam(): string | null {
  return equipmentPairText
}

/** 창구 요청 공통 머리 — 탭 표지 · 처음 받은 계정 · 고른 설비 시나리오 쌍 · 「이 등급으로 보기」 등급(서버가 실제 개발자일 때만 화면 판정에 쓴다). */
export function capaHeaders(): Record<string, string> {
  const headers: Record<string, string> = { [TAB_HEADER]: tabMark() }
  // 머리 값은 Latin-1 만 실린다 — 퍼센트 부호화(서버가 푼다).
  if (accountSeen) headers[ACCOUNT_HEADER] = encodeURIComponent(accountSeen)
  if (equipmentPairText) headers[EQUIPMENT_HEADER] = equipmentPairText
  const preview = previewGrade()
  if (preview) headers[PREVIEW_HEADER] = preview
  return headers
}

/** 읽기 창구 부르기 — 공통 머리를 싣고, 답이 아니거나 거절이면 ApiError 를 던진다. */
async function getAnswer(path: string, accept: string): Promise<Response> {
  const ticket = draftTicket()
  const response = await fetch(`${API_PREFIX}${path}`, {
    credentials: 'same-origin',
    headers: { Accept: accept, ...capaHeaders() },
  })
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  noteDraftHeader(response, ticket)
  notePairMove(response)
  if (!response.ok) {
    const { code, detail, failure } = await refusalOf(response)
    // 서버가 그 편집본 번호를 모른다(다시 섬 · 버림) — 표지를 비워 저장된 리비전으로 다시 묻는다.
    if (code === 'draft_not_found') forgetDraft()
    throw new ApiError(response.status, 'http', code, detail, failure, retryAfterOf(response))
  }
  return response
}

export async function getJson<T>(path: string): Promise<T> {
  const body = (await (await getAnswer(path, 'application/json')).json()) as Envelope<T>
  markTableCsv(body.data, path)
  return body.data
}

/** 파일 창구의 내용 — 실패하면 getJson 처럼 서버 글을 든 ApiError 다. */
export async function getBlob(path: string): Promise<Blob> {
  return (await getAnswer(path, '*/*')).blob()
}

/** 응답 안 읽기 표 덩이(칸 머리가 {name, label} 인 표) 가운데 서버가 내려받기를 세운 것(`csv: true` — 원본 프레임을 건넨 표)을
 *  그 응답 주소 · 자리(JSON Pointer) · 화면이 든 표의 지문(`csv_sum`)으로 바꾼다 — 표 도구 막대가 같은 주소로 서버 CSV 를 다시 짓게(`/tables/csv`). 거짓은 그대로,
 *  알림 표(칸 머리가 글 — 제 `csv` 참거짓을 AlertCenter 가 읽음)는 건드리지 않는다. 표 칸(`rows`) 안으로는 내려가지 않는다. */
export function markTableCsv(data: unknown, path: string): void {
  const visit = (node: unknown, pointer: string): void => {
    if (Array.isArray(node)) {
      node.forEach((item, index) => {
        if (item !== null && typeof item === 'object') visit(item, `${pointer}/${index}`)
      })
      return
    }
    if (node === null || typeof node !== 'object') return
    const record = node as Record<string, unknown>
    if (Array.isArray(record.columns) && Array.isArray(record.rows)) {
      const first: unknown = record.columns[0]
      if (record.csv === true && first !== null && typeof first === 'object') {
        record.csv = { src: path, ptr: pointer, ...(typeof record.csv_sum === 'string' ? { sum: record.csv_sum } : {}) }
      }
      return
    }
    for (const [key, value] of Object.entries(record)) {
      if (value !== null && typeof value === 'object') visit(value, `${pointer}/${key.replace(/~/g, '~0').replace(/\//g, '~1')}`)
    }
  }
  visit(data, '')
}

export type Grade = 'viewer' | 'editor' | 'manager' | 'developer'

/** 「이 등급으로 보기」 재료 — available 이 거짓이면(운영 아님 · 꺼짐 · 실제 개발자 아님) 팝오버가 서지 않는다. grade 는 서버가
 *  이 요청에서 따른 등급(자격이 없으면 머리를 실어도 null). 글은 서버가 짓는다(지금 access_list_admin 글). */
export type MePreview = {
  available: boolean
  grade: PreviewGrade | null
  options: { value: PreviewGrade; label: string }[]
  /** `locked` — 보는 동안 Admin Area 잠김 글(서버 `admin_area` 잠금 글 그대로). */
  texts: { label: string; icon: string; help: string; start: string; end: string; locked: string }
}

export type Me = {
  signed_in: boolean
  loginid: string | null
  name: string | null
  dept: string | null
  /** 실제 등급(쓰는 순간의 벽). */
  grade: Grade
  grade_label: string
  /** 화면 등급 — 「이 등급으로 보기」 를 따른다(화면 판정 — 지금 viewer_can). */
  screen_grade?: Grade
  screen_grade_label?: string
  real_developer?: boolean
  preview?: MePreview
  unrestricted: boolean
  sign_in_ended: string | null
  sso: 'off' | 'on' | 'broken'
  operational: boolean
  tab: string | null
}

export function useMe() {
  return useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      const me = await getJson<Me>('/me')
      noteAccount(me.loginid)
      return me
    },
    staleTime: Infinity,
  })
}
