// Purpose: 쓰는 동안 로그인 늘리기 — 사람 입력이 있으면 다음 차례에 같은 출처 `POST /auth/sso/refresh` 를 보낸다(통합인증 켜짐만).
// 지금 앱 툴바 스크립트(components/sso_refresh.py)를 옮겼다 — 같은 요청(머리 `X-Capa-Sso-Refresh: 1` · 본문 없음 · 쿠키 실음 ·
// `redirect: 'error'` — 무엇이 와도 IdP 로 따라가지 않음)을 같은 차례로 보낸다(앞단 머리 확인 거리가 새로 생기지 않게).
// - 사람 입력(`pointerdown` · `keydown` · `wheel` · `touchstart` — capture · passive, `isTrusted` 인 것만)만 센다. 로그아웃 링크 위 입력은
//   세지 않는다(그 누름의 늘리기 답이 로그아웃보다 늦게 닿으면 폐기된 묶음의 쿠키가 다시 선다).
// - 차례: 서버가 판정한 답(2xx · 4xx) 뒤 5분, 닿지 못함 · 5xx 뒤 30초. 보낸 뒤 30초 안이면 답을 기다린다.
// - 타이머 없음 — 사람이 쓰지 않으면 유지 시간 뒤 끝난다(사용자 결정). 자동 다시 받기 · 공지 물음은 사람 입력이 아니다.
// 「다시 로그인」 띠(api/sessionBand)와 서로 부르지 않는다 — 이것은 쓰는 동안 늘리기, 띠는 끝난 뒤 알리기다.
// 모듈 창(iframe) 안 입력은 이 문서에 닿지 않아 창 조각이 사건(MODULE_INPUT_EVENT)으로 알린다 — 그것도 사람 입력으로 센다.
import { appPath } from '../api/root.ts'
import { SESSION } from '../text/gen/session.ts'
import { MODULE_INPUT_EVENT } from './moduleEvents.ts'

// <sso-refresh-rule>
/** 이 입력이 「앱을 쓰는 것」 인가 — 사람이 낸 사건이고 로그아웃 링크 위가 아니다(지금 countsAsUse). */
export function countsAsUse(trusted: unknown, onLogoutLink: boolean): boolean {
  return trusted === true && !onLogoutLink
}

/** 지금 보낼 때인가 — 보낸 지 staleMs 안이면 아니다, 다음 차례가 없거나 됐으면 그렇다, 시계가 gap 보다 더 뒤로 갔으면 기다리지 않는다
 *  (지금 refreshDue). */
export function refreshDue(nextAt: number | null, sentAt: number | null, now: number, gapMs: number, staleMs: number): boolean {
  if (sentAt !== null && now - sentAt >= 0 && now - sentAt < staleMs) return false
  if (nextAt === null) return true
  if (nextAt - now > gapMs) return true
  return now >= nextAt
}

/** 답을 받은 뒤 다음 차례 — 2xx · 4xx 는 gap 뒤, 닿지 못함(0) · 5xx 는 retry 뒤(지금 nextRefreshAt). */
export function nextRefreshAt(status: number, now: number, gapMs: number, retryMs: number): number {
  if (status >= 200 && status < 500) return now + gapMs
  return now + retryMs
}
// </sso-refresh-rule>

/** 묻는 탭인가 — 통합인증이 켜진 서버(꺼짐이면 지금처럼 보내지 않는다). */
export function refreshWanted(me: { sso?: string } | undefined): boolean {
  return me?.sso === 'on'
}

const LOGOUT_SELECTOR = `a[href*="${SESSION.paths.logout}"]`

/** 늘리기를 건다 — 돌려준 함수로 듣개를 뗀다(StrictMode 두 번 걸기에도 하나). */
export function startSsoRefresh(options: { fetcher?: typeof fetch; target?: Document; now?: () => number } = {}): () => void {
  const fetcher = options.fetcher ?? ((input, init) => window.fetch(input, init))
  const target = options.target ?? document
  const now = options.now ?? Date.now
  const state: { nextAt: number | null; sentAt: number | null } = { nextAt: null, sentAt: null }
  const finish = (status: number) => {
    state.sentAt = null
    state.nextAt = nextRefreshAt(status, now(), SESSION.times.refreshGapMs, SESSION.times.retryGapMs)
  }
  const send = () => {
    state.sentAt = now()
    fetcher(appPath(SESSION.paths.refresh), {
      method: 'POST',
      credentials: 'same-origin',
      cache: 'no-store',
      redirect: 'error',
      headers: { [SESSION.headers.refresh]: SESSION.headers.refreshValue },
    }).then(
      (response) => finish(response.status),
      () => finish(0),
    )
  }
  const onUse = (event: Event) => {
    const element = event.target instanceof Element ? event.target : null
    if (!countsAsUse(event.isTrusted, Boolean(element?.closest(LOGOUT_SELECTOR)))) return
    if (!refreshDue(state.nextAt, state.sentAt, now(), SESSION.times.refreshGapMs, SESSION.times.staleSendMs)) return
    send()
  }
  // 모듈 창(iframe) 안 사람 입력 — 창 조각이 사람 입력(isTrusted)만 1초에 한 번까지 이 문서의 window 로 알린다(장부 I1).
  const onModuleUse = () => {
    if (!refreshDue(state.nextAt, state.sentAt, now(), SESSION.times.refreshGapMs, SESSION.times.staleSendMs)) return
    send()
  }
  const view = target.defaultView
  for (const name of SESSION.useEvents) target.addEventListener(name, onUse, { capture: true, passive: true })
  view?.addEventListener(MODULE_INPUT_EVENT, onModuleUse)
  return () => {
    for (const name of SESSION.useEvents) target.removeEventListener(name, onUse, { capture: true })
    view?.removeEventListener(MODULE_INPUT_EVENT, onModuleUse)
  }
}
