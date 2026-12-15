// Purpose: Admin Area 창구 부르기 — 화면 값 묶음 · 진단 · 쓰기(이 화면 안에만 둔다 — space/api.ts 와 같은 결).
// 질의 키는 frontend.md 5장 꼴 [화면, 갈래]. 쓰기가 되면 Admin 묶음과 계산 · 껍데기 질의를 다시 묻게 한다 —
// 표시명 · 표시순서 · 라인 그룹 · 부하 예외는 모든 계산 화면이 읽는 공용 설정이다(설계 shell 3-6).
import { useQuery, type QueryClient } from '@tanstack/react-query'
import { API_PREFIX, ApiError, capaHeaders, type Envelope, getJson } from '../../api/client.ts'
import type { AlertNote, Blocks, TableBlock } from '../../api/types.ts'
import { invalidateSharedData } from '../../api/queries.ts'
import { lostOf } from '../../api/lostAnswer.ts'

export const SCREEN = 'admin_area'
export const ADMIN_KEY = [SCREEN, 'view'] as const
export const DIAG_KEY = [SCREEN, 'diag'] as const
export const SSO_KEY = [SCREEN, 'sso_status'] as const
export const ACCESS_KEY = [SCREEN, 'access_list'] as const

export type RawTable = {
  /** 머리 풍선(help) · 고름 선택지(options)는 서버가 지금 표 칸 설정과 같은 글로 싣는다(있을 때만). */
  columns: { name: string; label: string; help?: string; options?: string[]; px?: number }[]
  rows: (string | number | null | { value: string | number | null; text: string })[][]
  /** 표 도구 막대 CSV 자리 — 서버가 원본 프레임을 건넨 표(getJson 이 바꾼 것). */
  csv?: TableBlock['csv']
}

export type AdminView = { blocks: Blocks; meta: { today: string | null } }

/** `enabled` 는 부를 때마다 판정한다 — 「이 등급으로 보기」 시작이 모든 질의를 낡히는 순간(바깥 틀을 새로 세우기 전)에도 보는
 *  등급으로 다시 묻지 않게(그 판정은 이 탭 값을 그때 읽는다). */
export function useAdminView(enabled: () => boolean = () => true) {
  return useQuery({
    queryKey: ADMIN_KEY,
    queryFn: () => getJson<AdminView>('/views/admin-area'),
    staleTime: 30_000,
    enabled: () => enabled(),
    retry: (count, error) => !(error instanceof ApiError && error.status === 403) && count < 2,
  })
}

export type Section = { visible: boolean } & Record<string, unknown>
export type Diag = { blocks: { 'admin_area/diag': Record<'audit' | 'bdq' | 'sync' | 'modules', Section> } }

/** 「DB 동기화」 가 서는 서버는 이 간격으로 진단을 다시 읽는다 — 지금 object_sync_status.REFRESH_SECONDS(펼침이 서 있는 동안 접혀
 *  있어도 늘 — 제목 배지가 판정이다). 목록 줄 둘째 줄의 CI/CD 판정이 다른 회차의 저장 · 올리기 뒤에도 그린 순간의 초록으로 남지 않게.
 *  다른 화면 탭으로 떠나 숨은 동안(<Activity hidden>)은 관찰이 떨어져 멈춘다. */
export const SYNC_REFRESH_MS = 5_000

export function useAdminDiag(enabled: () => boolean) {
  return useQuery({
    queryKey: DIAG_KEY,
    queryFn: () => getJson<Diag>('/admin/diag'),
    staleTime: 30_000,
    enabled: () => enabled(),
    retry: false,
    refetchInterval: (query) => (query.state.data?.blocks['admin_area/diag']?.sync?.visible ? SYNC_REFRESH_MS : false),
  })
}

/** 캡션 한 줄(서버가 지금 st.caption 에 넘기는 마크다운 글) · 그 곁 풍선. */
export type CaptionLine = { text: string; help?: string | null }

/** 「통합인증 점검」 펼침 값(GET /admin/sso-status — 지금 sso_status.render_sso_status 차례). 보이지 않는 서버는 visible 만. */
export type SsoSection =
  | { visible: false }
  | {
      visible: true
      title: string
      /** 목록 줄 둘째 줄 — 제목 끝 판정 · 점(D4-A). */
      verdict?: string
      tone?: 'ok' | 'wait' | 'bad'
      copy: string
      conclusion: { kind: 'caption' | 'error'; text: string; icon?: string; help?: string }
      readiness: string | null
      environment: RawTable
      redirect: CaptionLine
      facts: string[]
      flow: CaptionLine | null
      refresh: CaptionLine | null
      claims: string | null
      events: { empty: string | null; caption: string | null; table: RawTable | null } | null
      boot: string | null
      denied: { text: string; table: RawTable | null } | null
      anonymous: { text: string; help: string; table: RawTable } | null
    }

export function useAdminSso(enabled: () => boolean) {
  return useQuery({
    queryKey: SSO_KEY,
    queryFn: () => getJson<{ blocks: Record<string, SsoSection> }>('/admin/sso-status'),
    staleTime: 30_000,
    enabled: () => enabled(),
    retry: false,
  })
}

type AccessTexts = {
  title: string
  save: string
  save_help: string
  discard: string
  discard_help: string
  reread: string
  new_title: string
  recent: string
}

/** 「접속 명단」 펼침 값(GET /admin/access-list — 지금 access_list_admin.render_access_list_admin). 통합인증 · S3 명단이 켜진 서버의 실제
 *  개발자에게만 선다. 명단 표 줄마다 업무 키(keys)와 편집을 시작할 때의 (등급, 등록 시각)(origins — 「그 사이 바뀐 줄」 대조), 바꿀 수 없는
 *  줄의 까닭(locked)을 싣는다. */
export type AccessSection =
  | { visible: false }
  | ({ visible: true; read: false; unread: string } & AccessTexts)
  | ({
      visible: true
      read: true
      caption: string
      revision: number
      columns: string[]
      listed_locked: string[]
      grade_options: string[]
      remove_mark: string
      new_columns: string[]
      keys: string[]
      origins: [string, string][]
      locked: Record<string, string>
      rows: (string | null)[][]
      recent_table: RawTable | null
      recent_empty: string | null
      /** 표 하나의 꼴(지금 access_list_grid) — 분류 칸 · 새 줄 수 · 줄 규칙(명단 줄 · 새 줄 잠긴 칸 · 까닭) · 칸 형식 · 표 글. */
      key_column: string
      fresh_rows: number
      fresh_label: string
      listed_why: string
      fresh_locked: string[]
      fresh_why: string
      formats: Record<string, { pattern?: string; max_length?: number }>
      grid_texts: Record<string, unknown>
      errors_text: string
      problems_lead: string
      /** 「기억한 명단으로 파일 다시 만들기」(새 화면 몫) — 받아 둔 명단 파일이 저장소에서 사라졌다고 읽힌 동안만 이름 · 풍선, 아니면 null. */
      restore: { label: string; help: string } | null
    } & AccessTexts)

export function useAdminAccess(enabled: () => boolean) {
  return useQuery({
    queryKey: ACCESS_KEY,
    queryFn: () => getJson<{ blocks: Record<string, AccessSection> }>('/admin/access-list'),
    staleTime: 30_000,
    enabled: () => enabled(),
    retry: false,
  })
}

export type WriteAnswer = {
  ok: boolean
  status: number
  message: string
  data: Record<string, unknown> | null
}

/** 받지 못한 답의 거절 꼴(ok 거짓 · 쉬운 한 문장) — 받기 취소 등 그 밖 오류는 그대로 던진다. */
function unanswered(method: string, url: string, error: unknown): WriteAnswer {
  const lost = error instanceof ApiError ? error : lostOf(method, url, error)
  if (!(lost instanceof ApiError)) throw lost
  return { ok: false, status: lost.status, message: lost.detail ?? lost.message, data: null }
}

/** 쓰기 한 번 — 봉투를 풀어 성공 · 거절(글)을 돌려준다. 판 머리가 없으면 「서버가 바뀌었다」.
 *  서버 답을 받지 못한 요청(fetch 감싸개가 쉬운 한 문장을 실어 던진 오류 — api/lostAnswer — 읽기뿐인 POST 는 본문이 끊긴 것도)도
 *  던지지 않고 거절과 같은 갈래(ok 거짓 · 그 글)로 돌려준다 — 부르는 쪽은 모두 거절 글을 그 자리 · 알림창에 내는 길만 둔다(던지면
 *  아무 글 없이 세션 띠만 남는다). 꼴이 틀린 JSON(SyntaxError)은 그대로 던진다. */
export async function send(method: 'POST' | 'PUT' | 'DELETE', path: string, body: unknown): Promise<WriteAnswer> {
  const url = `${API_PREFIX}${path}`
  let response: Response
  try {
    response = await fetch(url, {
      method,
      credentials: 'same-origin',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...capaHeaders() },
      body: JSON.stringify(body ?? {}),
    })
  } catch (error) {
    return unanswered(method, url, error)
  }
  if (response.headers.get('X-Capa-Api') !== '1') throw new ApiError(response.status, 'not-api')
  let parsed: Envelope<Record<string, unknown> | null> & { message?: string }
  try {
    parsed = (await response.json()) as typeof parsed
  } catch (error) {
    if (error instanceof SyntaxError) throw error
    return unanswered(method, url, error)
  }
  if (!response.ok) {
    // 거절 봉투도 data 를 실을 수 있다(공지 끝 시각 칸 새 기본값 — 글 거부 회차에도 칸이 움직인다).
    return { ok: false, status: response.status, message: parsed.message ?? `HTTP ${response.status}`, data: parsed.data ?? null }
  }
  const data = parsed.data ?? {}
  // 고칠 수 있는 저장 거절(표시명 · 표시순서 · 라인 그룹 — 겹친 이름 · 검사 실패 · 빈 붙여넣기 · 확인 안 함)은 200 + refused 로 온다
  // (콘솔에 요청 실패 줄이 남지 않게 — 가정 A10). 부르는 쪽은 4xx 거절과 같은 갈래(거절 글 상자)로 받는다 — 본디 상태 코드를 싣는다.
  const refused = data.refused as { message?: unknown; status?: unknown } | null | undefined
  if (refused && typeof refused === 'object') {
    const status = typeof refused.status === 'number' ? refused.status : response.status
    return { ok: false, status, message: String(refused.message ?? data.message ?? ''), data }
  }
  return { ok: true, status: response.status, message: String(data.message ?? ''), data }
}

/** 공용 설정을 바꾼 뒤 — Admin 묶음 · 계산 화면 · 껍데기 상태를 낡게 한다(목록 · 나 · Guide 는 그대로 — api/queries.ts). */
export function invalidateAfterWrite(client: QueryClient): void {
  void invalidateSharedData(client)
}

export function block<T>(blocks: Blocks | undefined, name: string): T | undefined {
  return blocks?.[name] as T | undefined
}

export function alertsOf(blocks: Blocks | undefined, name: string): AlertNote[] {
  return block<{ items: AlertNote[] }>(blocks, name)?.items ?? []
}

export function fileHref(path: string): string {
  return `${API_PREFIX}${path}`
}
