// Purpose: 세션 · 연결 띠 상태 — 창구 답을 「세션 끝 · 재시작 · 끊김 · 서버 바뀜」 으로 가르고, 띠가 선 동안 서버를 다시 물어 걷을 때를 정한다.
// 지금 앱은 툴바 iframe 스크립트(sso_reconnect — 연결 표지를 1초마다 읽고 끊기면 host-config 를 물음)가 「다시 로그인」 · 재시작 · 설정 막힘
// 띠를 세웠다. React 틀에는 websocket 연결 표지가 없어 창구 답 하나하나가 표지다 — fetch 감싸개(api/writeWatch)가 답을 가르기만 해
// 이 저장소에 적고(`noteResponse` · `noteFailure`), 묻기는 띠 부품(shell/SessionBand)이 걸어 둔 지켜보기(`startBandWatch`)만 한다.
// 갈래(지금 띠와 같은 글 — 생성물 text/gen/session.ts):
// - login: 401(문지기 · 창구 바깥 감싸개 — 까닭 머리 셋 · 머리 없음은 옛 글). 걷지 않는다 — 쿠키는 탭끼리 같아 다른 탭의 다른 계정
//   로그인으로 이 탭이 이어지면 안 된다. 사람이 「다시 로그인」 을 누른다(지금처럼 IdP 로 저절로 보내지 않는다).
// - stage: 시작 임시 응답(`X-Capa-Stage`) — `/_capa_stage` 셋째 줄 짧은 글을 실은 재시작 띠. waiting · unreachable: 답이 없음(20초 넘으면
//   「닿지 않습니다」). blocked: 상태 검사는 앱이 답하는데 창구가 표 없는 5xx(통합인증 설정 막힘). 이 넷은 10초마다 다시 묻고, 앱이 답하면
//   같은 빌드인지(첫 화면 조각이 아직 있는지) 본 뒤 걷고 화면 값을 다시 받는다 — 빌드가 바뀌었으면 changed.
// - changed: 창구 주소에 앱이 아닌 답(되돌린 날의 Streamlit index.html 200 등) · 화면 조각을 못 받았는데 앱은 떠 있음 — 「새로고침」.
// - cut(새 앱 몫 — 장부 D3): 요청 하나가 표 없는 5xx(앞단 504 등) · 망 끊김으로 실패했는데 다시 물은 서버는 떠 있음 — 「다시 시도」 가
//   실패한 읽기만 다시 받는다(쓰기는 다시 보내지 않는다).
// - account: 409 `account_changed`(서버 identity_gate — 이 문서가 처음 받은 계정과 쿠키 신원이 다름, 지금 앱 계정 바뀜 멈춤). 띠가 아니라
//   바깥 틀 자리를 멈춤 판(shell/AccountStop — 서버가 지은 글)으로 바꾼다. 걷지 않는다(「새로고침」 — 새 문서가 새 계정으로 선다).
// 받기 취소(AbortError — 질의 취소 · 문서 떠남)는 끊김으로 세지 않는다.
import { createStore, useStore } from 'zustand'
import { SESSION, type BandKind } from '../text/gen/session.ts'
import { API_PREFIX } from './client.ts'
import { appPath } from './root.ts'

export type Band =
  | { kind: 'none' }
  | { kind: 'login'; reason: BandKind }
  | { kind: 'changed' }
  | { kind: 'blocked' }
  | { kind: 'stage'; text: string }
  | { kind: 'waiting' }
  | { kind: 'unreachable' }
  | { kind: 'cut' }
  | { kind: 'account'; stop: AccountStopText }

/** 계정 바뀜 판 글(서버 identity_gate.account_changed_stop — 지금 sso_identity 계정 바뀜 멈춤의 글). */
export type AccountStopText = {
  headline: string
  icon: string
  refresh: string
  tip: string
  contact: { prefix: string; email: string; desk: string } | null
  reference: string
}

/** 다시 물을 까닭 — 표 없는 5xx · 망 끊김 · 그 밖 앱이 아닌 답 · 화면 조각 못 받음. */
export type Suspect = '5xx' | 'network' | 'other' | 'chunk'

type BandState = { band: Band; suspect: Suspect | null; silentSince: number | null; serial: number }

export const bandStore = createStore<BandState>()(() => ({ band: { kind: 'none' }, suspect: null, silentSince: null, serial: 0 }))

export function useBand(): Band {
  return useStore(bandStore, (state) => state.band)
}

// <session-band-rule>
/** 문지기가 401 에 단 까닭 낱말 → 띠 갈래. 모르는 낱말 · 머리 없음(앞단이 뗌 · 옛 서버)은 옛 글(지금 bandKind). */
export function bandKind(reason: string | null): BandKind {
  return reason === 'denied' || reason === 'unread' || reason === 'other' ? reason : 'legacy'
}

/** 창구 답 하나 → 띠 표지. 앱의 답(`X-Capa-Api`)이면 null. */
export function classify(status: number, staged: boolean, api: boolean): 'login' | 'stage' | Suspect | null {
  if (status === 401) return 'login'
  if (staged) return 'stage'
  if (api) return null
  return status >= 500 ? '5xx' : 'other'
}

/** 다시 물은 답(`/api/v1/me`) → 판정. `status` 가 null 이면 답이 없었다. 표 없는 5xx 는 상태 검사가 앱의 답(`healthUp`)이면 막힘. */
export function probeVerdict(
  status: number | null,
  staged: boolean,
  api: boolean,
  healthUp: boolean,
): 'login' | 'stage' | 'up' | 'down' | 'blocked' | 'changed' {
  if (status === null) return 'down'
  if (status === 401) return 'login'
  if (staged) return 'stage'
  if (api) return 'up'
  if (status >= 500) return healthUp ? 'blocked' : 'down'
  return 'changed'
}

/** 재시작 띠 글 — 임시 응답 상태 줄(`/_capa_stage`)의 셋째 줄(JSON) 짧은 글, 없으면 첫 줄, 그것도 없으면 상태 없이(지금 restartNotice). */
export function restartNotice(statusText: string): string {
  const lines = statusText.split('\n')
  let phrase = ''
  try {
    const info = JSON.parse(lines[2] ?? '') as { band?: unknown }
    if (info && typeof info.band === 'string') phrase = info.band
  } catch {
    phrase = ''
  }
  if (!phrase) phrase = lines[0] ?? ''
  return `${SESSION.texts.restartLead}${phrase ? ` — ${phrase}` : ''}. ${SESSION.texts.restartTail}`
}

/** 이 띠가 서 있는 동안 서버를 다시 묻나(걷을 때를 기다리는 띠). */
export function waitsForServer(band: Band): boolean {
  return band.kind === 'stage' || band.kind === 'waiting' || band.kind === 'unreachable' || band.kind === 'blocked'
}

/** 다른 표지로 갈지 않는 띠 — 세션 끝 · 서버 바뀜 · 계정 바뀜은 사람이 다시 열 때까지 선다. */
export function sticks(band: Band): boolean {
  return band.kind === 'login' || band.kind === 'changed' || band.kind === 'account'
}
// </session-band-rule>

function setBand(band: Band): void {
  const state = bandStore.getState()
  // 걷지 않는 띠는 세션 끝(까닭이 바뀐 글 포함)만 갈 수 있다.
  if (sticks(state.band) && band.kind !== 'login') return
  bandStore.setState({ band, serial: state.serial + 1 })
}

/** 「다시 로그인」 주소 — 지금 경로 + 질의를 next 로(서버가 다시 정화한다). */
export function loginHref(pathname: string, search: string): string {
  return `${appPath(SESSION.paths.login)}?next=${encodeURIComponent(`${pathname || '/'}${search}`)}`
}

/** 창구 주소(`/api/v1/`)의 답 하나를 적는다(api/writeWatch — 답을 받는 그 자리). */
export function noteResponse(url: string, response: Response): void {
  if (!url.includes('/api/v1/')) return
  const sign = classify(response.status, response.headers.has(SESSION.headers.stage), response.headers.get('X-Capa-Api') === '1')
  if (sign === null) return
  if (sign === 'login') {
    setBand({ kind: 'login', reason: bandKind(response.headers.get(SESSION.headers.reason)) })
    return
  }
  if (sign === 'stage') {
    // 띠가 이미 서버를 기다리면 10초 물음이 맡는다. 아니면 재시작 띠를 세우고 곧 물어 상태 글을 싣는다.
    const band = bandStore.getState().band
    if (sticks(band) || waitsForServer(band)) return
    setBand({ kind: 'stage', text: restartNotice('') })
    bandStore.setState({ suspect: 'other' })
    return
  }
  noteSuspect(sign)
}

/** 창구 답이 계정 바뀜 거절(409 `account_changed` · 창구 머리)이면 그 판 글 — 아니면 null. 본문은 사본으로 읽는다(부른 쪽이 받기 전 — api/writeWatch). */
export async function accountStopOf(url: string, response: Response): Promise<AccountStopText | null> {
  if (!url.includes('/api/v1/') || response.status !== 409 || response.headers.get('X-Capa-Api') !== '1') return null
  try {
    const body = (await response.clone().json()) as { error?: unknown; stop?: unknown }
    if (body.error !== 'account_changed' || !body.stop || typeof body.stop !== 'object') return null
    const stop = body.stop as Partial<AccountStopText>
    return typeof stop.headline === 'string' ? (stop as AccountStopText) : null
  } catch {
    return null
  }
}

/** 계정 바뀜 — 바깥 틀을 멈춤 판으로 바꾼다(세션 끝 띠만 그 위로 갈 수 있다). */
export function noteAccountChanged(stop: AccountStopText): void {
  setBand({ kind: 'account', stop })
}

/** 창구 요청이 답 없이 실패했다(망 끊김 — fetch 거절). 받기 취소는 세지 않는다. */
export function noteFailure(url: string, error: unknown): void {
  if (!url.includes('/api/v1/')) return
  if (error instanceof DOMException && error.name === 'AbortError') return
  noteSuspect('network')
}

/** 다시 물을 까닭을 적는다 — 띠 지켜보기가 곧 묻는다. 걷지 않는 띠가 서 있으면 적지 않는다. */
export function noteSuspect(cause: Suspect): void {
  const state = bandStore.getState()
  // 서버를 기다리는 띠가 서 있으면 10초 물음이 맡는다.
  if (sticks(state.band) || waitsForServer(state.band)) return
  // 더 무거운 까닭을 남긴다(화면 조각 > 5xx > 망 끊김 > 그 밖).
  const order: Suspect[] = ['other', 'network', '5xx', 'chunk']
  const held = state.suspect
  if (held && order.indexOf(held) >= order.indexOf(cause)) return
  bandStore.setState({ suspect: cause })
}

/** 세션 끝(공지 물음 401 등 창구 밖에서 받은 401). */
export function noteSignedOut(reason: string | null): void {
  setBand({ kind: 'login', reason: bandKind(reason) })
}

/** 「다시 시도」 · 닫기 — 끊김 띠를 걷는다. */
export function clearCut(): void {
  if (bandStore.getState().band.kind === 'cut') setBand({ kind: 'none' })
}

type Ask = { status: number | null; staged: boolean; api: boolean; reason: string | null; text: string }

/** 물음 하나 — 옮김은 따라가지 않는다(`redirect: 'manual'`). 문지기는 Sec-Fetch-* 머리가 없는 GET 을 탐색으로 보고 IdP 로 302 를 낸다
 *  (auth/gate.is_navigation — 앞단이 그 머리를 떼는 사내 길). 따라가면 교차 출처 실패(TypeError)라 「답 없음」 으로 읽혀 로그인 띠가
 *  서지 못한다 — 옮김 답(opaqueredirect)은 세션 끝(까닭 머리 없음 → 옛 글)으로 읽는다. */
async function ask(fetcher: typeof fetch, path: string, withText = false, method = 'GET'): Promise<Ask> {
  const stop = new AbortController()
  const timer = window.setTimeout(() => stop.abort(), SESSION.times.probeTimeoutMs)
  try {
    const response = await fetcher(path, { method, credentials: 'same-origin', cache: 'no-store', redirect: 'manual', signal: stop.signal })
    return {
      status: response.type === 'opaqueredirect' ? 401 : response.status,
      staged: response.headers.has(SESSION.headers.stage),
      api: response.headers.get('X-Capa-Api') === '1',
      reason: response.headers.get(SESSION.headers.reason),
      text: withText ? await response.text() : '',
    }
  } catch {
    return { status: null, staged: false, api: false, reason: null, text: '' }
  } finally {
    window.clearTimeout(timer)
  }
}

/** 이 문서가 받은 첫 화면 조각(`<script type=module src>`) — 서버가 다시 선 뒤 같은 빌드인지 본다. 없으면(시험 · 개발 서버) null. */
function entryScript(): string | null {
  const script = document.querySelector<HTMLScriptElement>('script[type="module"][src]')
  return script?.getAttribute('src') ?? null
}

/** 물음 한 번 — 판정을 띠에 적는다. `fetcher` 는 감싸지 않은 fetch 다(물음 답이 다시 표지가 되어 물음을 부르지 않게 — writeWatch.rawFetch). 돌려준 값이 참이면 앱이 다시 섰다(화면 값을 다시 받을 때). */
export async function probeOnce(
  fetcher: typeof fetch,
  options: { now?: () => number; entry?: () => string | null } = {},
): Promise<boolean> {
  const now = options.now ?? Date.now
  const entryOf = options.entry ?? entryScript
  const before = bandStore.getState()
  const cause = before.suspect
  bandStore.setState({ suspect: null })
  const me = await ask(fetcher, `${API_PREFIX}/me`)
  let healthUp = false
  if (me.status !== null && me.status >= 500 && !me.staged && !me.api) {
    const health = await ask(fetcher, appPath(SESSION.paths.health))
    healthUp = health.status !== null && health.status >= 200 && health.status < 300 && !health.staged
  }
  const verdict = probeVerdict(me.status, me.staged, me.api, healthUp)
  if (verdict !== 'down') bandStore.setState({ silentSince: null })
  const band = bandStore.getState().band
  switch (verdict) {
    case 'login':
      setBand({ kind: 'login', reason: bandKind(me.reason) })
      return false
    case 'changed':
      setBand({ kind: 'changed' })
      return false
    case 'blocked':
      setBand({ kind: 'blocked' })
      return false
    case 'stage': {
      const status = await ask(fetcher, appPath(SESSION.paths.stage), true)
      setBand({ kind: 'stage', text: restartNotice(status.staged ? status.text : '') })
      return false
    }
    case 'down': {
      const since = bandStore.getState().silentSince ?? now()
      bandStore.setState({ silentSince: since })
      setBand(now() - since >= SESSION.times.unreachableAfterMs ? { kind: 'unreachable' } : { kind: 'waiting' })
      return false
    }
    case 'up': {
      if (waitsForServer(band)) {
        // 서버가 다시 섰다 — 빌드가 바뀌었으면(첫 화면 조각이 없음) 옛 조각을 받지 못하므로 새로고침 띠.
        const entry = entryOf()
        if (entry) {
          const script = await ask(fetcher, entry, false, 'HEAD')
          if (script.status === null || script.status >= 400 || script.staged) {
            setBand({ kind: 'changed' })
            return false
          }
        }
        setBand({ kind: 'none' })
        return true
      }
      if (cause === 'chunk') setBand({ kind: 'changed' })
      else if (cause === '5xx' || cause === 'network') setBand({ kind: 'cut' })
      return false
    }
  }
}

/** 띠 지켜보기 — 다시 물을 까닭이 적히면 곧, 서버를 기다리는 띠가 선 동안은 10초마다 묻는다. 화면 조각을 못 받으면(vite:preloadError)
 *  까닭으로 적는다. 앱이 다시 서면 `onBack`(화면 값을 다시 받음). 돌려준 함수로 멈춘다(StrictMode 두 번 걸기에도 하나만 돈다). */
export function startBandWatch(options: { fetcher: typeof fetch; onBack: () => void }): () => void {
  const { fetcher } = options
  let stopped = false
  let running = false
  let timer = 0
  const run = async () => {
    if (stopped || running) return
    window.clearTimeout(timer)
    timer = 0
    running = true
    try {
      const back = await probeOnce(fetcher)
      if (!stopped && back) options.onBack()
    } finally {
      running = false
    }
    schedule()
  }
  const schedule = () => {
    if (stopped || running) return
    const state = bandStore.getState()
    if (state.suspect !== null) {
      window.clearTimeout(timer)
      timer = window.setTimeout(() => void run(), 0)
      return
    }
    if (waitsForServer(state.band) && !timer) timer = window.setTimeout(() => void run(), SESSION.times.probeGapMs)
  }
  const unsubscribe = bandStore.subscribe(schedule)
  const onChunk = () => noteSuspect('chunk')
  window.addEventListener('vite:preloadError', onChunk)
  schedule()
  return () => {
    stopped = true
    window.clearTimeout(timer)
    unsubscribe()
    window.removeEventListener('vite:preloadError', onChunk)
  }
}
