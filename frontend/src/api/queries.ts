// Purpose: 창구 부르기 — 질의 키는 여기 한 곳에서 짓는다(빠뜨리면 낡은 결과가 조용히 보인다 — state 9-3).
// 화면 값 묶음은 「쓴 조건(리비전 · 조회기간)」 을 키에 싣고, 숨긴 화면이 돌아올 때 다시 묻지 않게
// staleTime 을 지금 앱의 30초 확인 주기와 같게 둔다(<Activity> 가 effect 를 걷어 돌아오면 다시 구독한다).
import { keepPreviousData, useQuery, type QueryClient } from '@tanstack/react-query'
import { getJson } from './client.ts'
import type { Blocks, ConditionRow, Conditions, Manifest, Meta } from './types.ts'
import { sourceText } from '../state/draftSource.ts'
import { resumeQuery } from '../state/resume.ts'
import type { ShellDrafts } from '../state/draftExpiry.ts'

export const RECHECK_MS = 30_000

export type Source = { revision: string | null; period: readonly [number, number] | null }

function query(source: Source, extra?: Record<string, string>): string {
  const params = new URLSearchParams()
  if (source.revision) params.set('source', sourceText(source.revision))
  if (source.period) {
    params.set('from', String(source.period[0]))
    params.set('to', String(source.period[1]))
  }
  for (const [name, value] of Object.entries(extra ?? {})) params.set(name, value)
  const text = params.toString()
  return text ? `?${text}` : ''
}

export type ViewData = { blocks: Blocks; meta: Meta }

export function useManifest() {
  return useQuery({
    queryKey: ['shell', 'manifest'],
    queryFn: () => getJson<Manifest & ViewData>('/shell/manifest'),
    staleTime: Infinity,
  })
}

export type ShellStatus = ViewData & {
  header: { top: string; bottom: string }
  /** 머리 띠 아래 줄 끝 설비 시나리오 꼬리(「설비 시나리오 · 운영 일정 · r3 · 공식 v3」) — 설비 시나리오를 읽는 화면만 붙인다. */
  equipment?: string | null
  /** 조회 조건 패널의 설비 시나리오 줄(지금 render_equipment_scenario_row — 「운영 일정 · r3」 · 「공식 v3」). */
  equipment_row?: ConditionRow | null
  conditions: Conditions
  credits: string[]
  /** 이 탭 서버 편집본 수명 몫 — 오래 고치지 않아 버린 기록 · 새로고침 뒤 이어 쓴 설비 쌍(api/draft_life.py · state/draftExpiry.ts). */
  drafts?: ShellDrafts
  /** 앱 정보 카드 셋째 줄 — 통합인증 켜짐에 신원이 있을 때만(「이름 · 부서 · 표지 · 로그아웃」, 「이 등급으로 보기」 동안 끝내기). */
  credits_sso?: CreditLine | null
  /** 「정본 아님」 표지의 알림 코드(정본이 아닌 데이터로 뜬 서버만 — 지금 object_sync_status.not_canonical_code). */
  canon?: string | null
  /** 공용 표시명 프로필(Admin Proc Rename — 정리한 원본 → 표시명). 머리 칩 · 판 · 탭 풍선이 표시명 화면 글자로 적는다. */
  process_labels?: Record<string, string>
  /** 계산 앞에 조회기간을 정하는 화면(화면 id → 조회기간 줄 표지 「✓ 적용 · …」 · 「데이터 없음」) — 그 화면이 다시 읽는 동안 쓴다. */
  period_early?: Record<string, ConditionRow['status']>
}

export type CreditLine = {
  parts: string[]
  logout: { label: string; href: string }
  suffix: string | null
  /** 「이 등급으로 보기」 동안만 서는 「끝내기」 글(서버가 따른 미리 보기가 없으면 null). */
  end: string | null
}

export function useShellStatus(source: Source) {
  return useQuery({
    queryKey: ['shell', 'status', source.revision, source.period],
    // 리비전을 세우기 전 첫 상태는 이어 쓰기를 청한다 — 그 탭이 쥔 편집본의 리비전으로 선다(state/resume.ts).
    queryFn: () => getJson<ShellStatus>(`/shell/status${query(source, source.revision ? undefined : resumeQuery())}`),
    staleTime: RECHECK_MS,
    // 리비전 · 조회기간을 바꿔 새 상태를 받는 동안 앞 상태를 둔다 — 사이드바 조회 조건 패널 · 머리 띠가 그 사이 사라졌다 서지 않게
    // (지금 앱은 회차가 그 칸을 다시 그릴 때까지 앞 칸이 그 자리에 선다 — UI-PRF-03).
    placeholderData: keepPreviousData,
  })
}

export function useStaticCapa(source: Source, enabled: boolean) {
  return useQuery({
    queryKey: ['static_capa', 'view', source.revision, source.period],
    queryFn: () => getJson<ViewData>(`/views/static-capa${query(source)}`),
    staleTime: RECHECK_MS,
    enabled,
    // 조건(리비전 · 조회기간)을 바꿔 받는 동안 앞 결과를 두고 흐린다(지금 앱 낡음 흐림 — ui/stale.ts) — 빈 화면으로 접히지 않게.
    placeholderData: keepPreviousData,
  })
}

/** Static Capa 부족 표 CSV 주소 — 서버가 누를 때 짓는다(화면은 표시명, 파일은 원본). */
export function staticCapaCsvHref(source: Source, section: 'warning' | 'secure'): string {
  return `/api/v1/views/static-capa/shortfalls.csv${query(source, { section })}`
}

/** Guide 글 나무 마디 — 글자 또는 태그(서버 api/guide_text.TAGS) · 자식. 번호 목록은 시작 번호, 표 칸은 정렬을 단다. */
export type GuideNode =
  | string
  | { tag: string; children: GuideNode[]; start?: number; align?: 'left' | 'right' | 'center' }

/** Guide — 서버가 원문 마크다운을 푼 나무(L50 — 화면은 그리기만). */
export type Guide = { screen: string; title: string; heading: string; blocks: GuideNode[] }

export function useGuide(screen: string | null) {
  return useQuery({
    queryKey: ['guide', screen],
    queryFn: () => getJson<Guide>(`/guides/${screen ?? ''}`),
    staleTime: Infinity,
    enabled: screen !== null,
  })
}

/** 여러 화면이 함께 읽는 저장본(공용 판정 기준 · 설비 저장본 · Admin 공용 값)을 쓴 뒤 — 계산 화면 · 껍데기 상태를 모두 낡게
 *  한다(목록 · 나 · Guide 는 그대로). 살려 둔 화면은 30초 문턱 안에 돌아와도 다시 받는다(지금 앱은 저장 뒤 캐시를 비워 다음
 *  회차가 새 값을 읽는다). */
export function invalidateSharedData(client: QueryClient): Promise<void> {
  return client.invalidateQueries({
    predicate: (cached) => {
      const head = cached.queryKey[0]
      if (head === 'me' || head === 'guide') return false
      if (head === 'shell') return cached.queryKey[1] === 'status'
      return true
    },
  })
}
