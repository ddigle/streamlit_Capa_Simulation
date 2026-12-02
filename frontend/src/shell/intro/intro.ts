// Purpose: 입장 화면 섬 — 지금 입장 화면 부품(intro.js · html · css · 부분 글꼴)을 다시 짓지 않고 그대로 얹는다(설계 shell S10 · Q5 (가)).
// intro.js 는 Streamlit Components v2 부품이라 기본 내보내기를 { data } 하나로 부르고, 나머지는 창 전역으로 주고받는다:
//   window.__capaIntro — intro.js 가 세우는 다리(setSummary · setTeaser · openSummary · decorate · done)
//   window.__capaSummary · __capaSummaryJson — 받은 요약(지금 intro_summary 의 받은 값 JS 가 하던 일)
//   window.__capaTeaser — 티저 칸({available, html}) · __capaTeaserRequest — 티저 본문 달라기 · __capaSummaryRefresh — 요약 다시 받기
// Streamlit 이 주던 신호 넷은 바깥 틀이 같은 이름의 자리로 세운다(AppShell — [data-testid="stApp"] 의 data-test-script-state ·
// 앱 바탕색, #root inert). 모듈은 같은 출처 파일(창구가 지문 붙은 주소로 냄)로 부른다 — CSP 'self' 에서 blob 모듈이 막혀서.
import { API_PREFIX, capaHeaders, getJson } from '../../api/client.ts'

export type IntroLabel = {
  id: string
  brand: string
  subtitle: string
  aria: string
  waiting: string
  icon: string
  hint: string
  css: { light: string; dark: string }
}

export type IntroShell = { digest: string; module: string; data: Record<string, unknown>; label: IntroLabel }

export type SummaryReply = { summary: Record<string, unknown>; teaser: { available: boolean } }

export type IntroApi = {
  done?: boolean
  setSummary?: (payload: unknown) => void
  setTeaser?: (state: unknown) => void
  openSummary?: (button: HTMLElement) => void
  decorate?: (label: HTMLElement) => void
}

export type TeaserState = { available: boolean; html: string | null }

// 창 전역 이름 — 지금 intro.js · 받은 값 JS 가 쓰는 이름 그대로(바꾸면 intro.js 가 못 찾는다).
const G = {
  intro: '__capaIntro',
  summary: '__capaSummary',
  summaryJson: '__capaSummaryJson',
  teaser: '__capaTeaser',
  teaserRequest: '__capaTeaserRequest',
  summaryRefresh: '__capaSummaryRefresh',
} as const

type Globals = Record<string, unknown>

export type IntroModule = { default: (component: { data: Record<string, unknown> }) => unknown }
export type ModuleImporter = (url: string) => Promise<unknown>

const browserImport: ModuleImporter = (url) => import(/* @vite-ignore */ url)

function win(): Globals {
  return window as unknown as Globals
}

/** 지금 탭에서 intro.js 가 세운 다리(없으면 undefined). */
export function introApi(): IntroApi | undefined {
  return win()[G.intro] as IntroApi | undefined
}

export function fetchIntroShell(): Promise<IntroShell> {
  return getJson<IntroShell>('/intro/shell')
}

export function fetchSummary(): Promise<SummaryReply> {
  return getJson<SummaryReply>('/intro/summary')
}

/** 티저 본문(text/html) — 없거나 막히면 null. */
export async function fetchTeaser(): Promise<string | null> {
  try {
    // 공통 머리(「이 등급으로 보기」 포함) — 티저는 구현 중 화면 몫이라 보는 등급을 따른다(지금 intro_summary.teaser_payload).
    const response = await fetch(`${API_PREFIX}/intro/teaser`, { credentials: 'same-origin', headers: capaHeaders() })
    if (!response.ok || response.headers.get('X-Capa-Api') !== '1') return null
    return await response.text()
  } catch {
    return null
  }
}

/** 받은 요약을 넘긴다 — 지금 intro_summary 받은 값 JS 와 같은 규칙(같은 글이면 다시 넘기지 않는다 — 워커 준비를 되풀이하지 않게). */
export function deliverSummary(summary: unknown): boolean {
  const w = win()
  const json = JSON.stringify(summary)
  if (json === w[G.summaryJson]) return false
  w[G.summaryJson] = json
  w[G.summary] = summary
  const api = introApi()
  if (api && typeof api.setSummary === 'function') api.setSummary(summary)
  return true
}

/** 티저 칸을 넘긴다 — 한 번 받은 본문은 창에 남긴다(그 뒤 칸에는 다시 싣지 않는다). */
export function deliverTeaser(state: { available: boolean; html?: string | null }): void {
  const w = win()
  const held = w[G.teaser] as TeaserState | undefined
  const next: TeaserState = { available: Boolean(state.available), html: state.html ?? held?.html ?? null }
  w[G.teaser] = next
  const api = introApi()
  if (api && typeof api.setTeaser === 'function') api.setTeaser(next)
}

/** 창 전역 부름 둘 — 티저 본문 달라기 · 요약 다시 받기(지금은 trigger 로 회차를 하나 더 돌리던 자리). */
export function installRequests(requests: { teaser: () => void; refresh: () => void }): () => void {
  const w = win()
  w[G.teaserRequest] = requests.teaser
  w[G.summaryRefresh] = requests.refresh
  return () => {
    if (w[G.teaserRequest] === requests.teaser) delete w[G.teaserRequest]
    if (w[G.summaryRefresh] === requests.refresh) delete w[G.summaryRefresh]
  }
}

/** 모듈을 불러 기본 내보내기를 data 로 한 번 부른다(intro.js 는 같은 페이지에서 두 번 서지 않는다 — window.__capaIntro). */
export async function startIntro(shell: IntroShell, importer: ModuleImporter = browserImport): Promise<void> {
  if (introApi()) return
  const loaded = (await importer(`${API_PREFIX}${shell.module}`)) as Partial<IntroModule> | null
  if (!loaded || typeof loaded.default !== 'function') throw new Error('JS module does not have a default export function.')
  loaded.default({ data: shell.data })
}
