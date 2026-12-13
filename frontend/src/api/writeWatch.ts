// Purpose: 쓰기 지켜보기 — 이 문서가 보낸 창구 쓰기(GET · HEAD 밖 /api/v1/ 요청)가 답을 받을 때마다 수를 올리고, 도는 쓰기 수를 들며, 오래 둔 탭의 첫 쓰기를 껍데기 상태 확인 뒤로 미룬다.
// 모든 창구 답은 세션 띠 표지로도 가른다(api/sessionBand — 401 · 재시작 · 끊김 · 서버 바뀜 · 계정 바뀜).
// 머리 변경 칩 · 화면 탭
// 점 · 떠나기 확인(state/changes.ts)이 그 수가 오를 때 「이 탭의 변경」 을 다시 묻는다 — 편집본은 쓰기로만 바뀐다(편집 표 op ·
// 적용 · 저장 · 버리기 · Space 적용). 화면마다 쓰기 함수가 따로라(편집 표 · Space 섬 · 화면 api) 한 곳(fetch)에서 본다.
// 같은 자리에서 「창구가 처리 못 한 오류」 봉투(500 · code 'unhandled' — 서버 UnhandledGate)를 읽어, 쓰기 · POST 읽기면 그 요청을 보낸 화면 탭에
// 적는다(state/screenFailures — 화면 칸이 멈춤 판으로 바꾼다, 지금 page_failure_card). 봉투는 부른 쪽이 답을 받기 **전에** 읽는다.
// 서버 답을 받지 못한 요청(망 끊김 · 앞단 5xx · 시작 임시 응답 · 본문이 끊김)과 앱이 아닌 쪽의 200 · 4xx(문지기의 401 · 다른 서버)는
// 여기서 쉬운 한 문장을 실은 오류로 바꿔 던진다(api/lostAnswer).
import { createStore } from 'zustand'
import { noteLastFailure, noteScreenFailure, type UnhandledFailure } from '../state/screenFailures.ts'
import { answeredByApp, foreignOf, lostOf, settleBody } from './lostAnswer.ts'
import { accountStopOf, noteAccountChanged, noteFailure, noteResponse } from './sessionBand.ts'

export const writeStore = createStore<{ count: number; pending: number }>()(() => ({ count: 0, pending: 0 }))

/** 이 쓰기가 회차 표지(shell/RunStatus — 지금 Streamlit 달리는 사람 · Stop)를 켜나 — 편집 표 칸 고침(op)은 지금 앱 편집기 구역
 *  회차(fragment_scope — 실행 표시를 감춤)라 켜지 않는다. */
export function lightsRun(method: string, url: string): boolean {
  return countsAsWrite(method, url) && !/\/api\/v1\/grid-drafts\/[^/]+\/ops/.test(url)
}

/** 이 요청이 셀 쓰기인가 — 창구 아래 · 읽기가 아님 · 변경 목록 창구 자신이 아님. */
export function countsAsWrite(method: string, url: string): boolean {
  const verb = method.toUpperCase()
  if (verb === 'GET' || verb === 'HEAD' || verb === 'OPTIONS') return false
  return url.includes('/api/v1/') && !url.includes('/api/v1/shell/changes')
}

// ---------------------------------------------------------------- 편집본 수명(R3) — 오래 둔 탭의 첫 쓰기
// 서버는 오래 고치지 않은 탭의 편집본을 버리고 다음 껍데기 상태에 그 기록을 싣는다(api/draft_life — GL-08). 돌아온 사람의 첫 누름이
// 그 편집본 번호를 실은 쓰기면(편집 표 칸 고침 · 적용 등) 서버는 404 를 준다(콘솔 오류 한 번). 첫 손길(누름 · 키)은 껍데기 상태를 다시
// 받으므로(shell/latestRecheck) 그 받기가 도는 동안 나간 쓰기는 그 답 뒤로 미루고, 그 답이 새 버린 기록을 실었으면 그 기록의 버린
// 편집본 번호(서버 draft_life — `drafts`)를 주소나 본문에 실은 쓰기는 보내지 않고 서버가 줄 답(404 draft_not_found 봉투)을 여기서
// 돌려준다 — 화면은 지금처럼 새 편집본으로 다시 열고 알림은 GL-08 하나다. 같은 꼴(32자리 16진)이지만 편집본이 아닌 번호(VOC 글 ·
// 설비 시나리오 · 일정 리비전)를 실은 쓰기는 그대로 나간다. 껍데기가 단 문(setWriteGate)이 없으면 그냥 보낸다.

/** 껍데기 상태에 실린 버린 기록 — id 와 버린 편집본 번호들. */
export type GateExpired = { id: string; drafts?: readonly string[] | undefined }

/** 쓰기 문 — 껍데기 상태를 받는 중이면 그 답을 기다려 지금 실린 버린 기록을, 받는 중이 아니면 undefined 를 준다. */
export type WriteGate = () => Promise<GateExpired | null | undefined>

let writeGate: WriteGate | null = null
const seenExpired = new Set<string>()
// 문을 지나는 쓰기의 차례 사슬 — 앞 쓰기가 망에 나간(또는 여기서 답한) 뒤 풀린다.
let gateChain: Promise<void> = Promise.resolve()

export function setWriteGate(gate: WriteGate): () => void {
  writeGate = gate
  return () => {
    if (writeGate === gate) writeGate = null
  }
}

/** 껍데기가 받아 처리한 버린 기록 — 그 뒤의 쓰기는 새 편집본 번호를 싣는다. */
export function noteExpiredSeen(id: string | null | undefined): void {
  if (id) seenExpired.add(id)
}

/** 이 쓰기가 버린 편집본 번호(서버가 버린 기록에 실은 것 — 편집 표 · 설비 · Space · 시나리오 편집본) 가운데 하나를 주소나 본문에 실었나. */
export function carriesDraftId(url: string, body: BodyInit | null | undefined, dropped: readonly string[]): boolean {
  return dropped.some((id) => id !== '' && (url.includes(id) || (typeof body === 'string' && body.includes(id))))
}

/** 서버가 버린 편집본 번호에 줄 답과 같은 봉투(404 draft_not_found) — 망에 나가지 않아 콘솔 오류가 서지 않는다. */
export function staleDraftAnswer(): Response {
  return new Response(
    JSON.stringify({ data: null, alerts: [], versions: {}, error: 'draft_not_found', message: '그 편집본을 찾지 못했습니다.' }),
    { status: 404, headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' } },
  )
}

/** 미룰 쓰기인가 — 창구 쓰기이고 껍데기 창구(/shell/ — 변경 목록 · 멈춤 판)가 아님. */
function gated(method: string, url: string): boolean {
  return countsAsWrite(method, url) && !url.includes('/api/v1/shell/')
}

// ---------------------------------------------------------------- 창구가 처리 못 한 오류(T12) — 그 요청을 보낸 화면 탭
/** 바깥 틀이 꽂는 지금 탭 묻기 — 요청이 나갈 때의 탭이 그 실패의 화면이다(누름은 보이는 화면에서 온다). */
let activeTab: (() => string) | null = null

export function setActiveTab(getter: () => string): () => void {
  activeTab = getter
  return () => {
    if (activeTab === getter) activeTab = null
  }
}

/** 지금 탭이 아닌 화면 몫으로 보내는 요청의 탭 — `sendFrom` 이 부르는 동안만 선다. */
let sentFrom: string | null = null

/** 이 요청은 `tab` 화면 몫이다 — 껍데기 팝업이 어느 화면에서나 그 화면 쓰기를 보낼 때(머리 띠 「VOC」 새 글 팝업 — 실패는 VOC 탭에 적고
 *  보던 화면을 멈추지 않는다, 지금 앱은 VOC 콜백 예외가 VOC 화면에만 선다). `send` 는 첫 await 앞에서 fetch 를 불러야 한다(감싸개가 탭을
 *  요청이 나갈 때 곧바로 읽는다 — 공용 sendJson 이 그 꼴). */
export function sendFrom<T>(tab: string, send: () => Promise<T>): Promise<T> {
  const held = sentFrom
  sentFrom = tab
  try {
    return send()
  } finally {
    sentFrom = held
  }
}

/** 처리 못 한 오류 봉투를 읽을 요청인가 — 창구 아래이고 껍데기 창구(/shell/ — 멈춤 판 적기 · 변경 목록)가 아님. */
export function watchesUnhandled(url: string): boolean {
  return url.includes('/api/v1/') && !url.includes('/api/v1/shell/')
}

/** 봉투가 처리 못 한 오류면 그 종류 · 첫 줄 — 아니면 null. */
export async function unhandledOf(response: Response): Promise<UnhandledFailure | null> {
  if (response.status !== 500 || response.headers.get('X-Capa-Api') !== '1') return null
  try {
    const body = (await response.clone().json()) as { error?: unknown; failure?: { kind?: unknown; line?: unknown } | null }
    if (body.error !== 'unhandled') return null
    const raw = body.failure && typeof body.failure === 'object' ? body.failure : null
    return { kind: typeof raw?.kind === 'string' && raw.kind ? raw.kind : 'Exception', line: typeof raw?.line === 'string' ? raw.line : '' }
  } catch {
    return null
  }
}

let installed = false
let rawFetchImpl: typeof fetch | null = null

export function installWriteWatch(target: Window = window): void {
  if (installed || typeof target.fetch !== 'function') return
  installed = true
  rawFetchImpl = target.fetch.bind(target)
  target.fetch = watchFetch(rawFetchImpl)
}

/** 감싸지 않은 fetch — 세션 띠 물음이 쓴다(물음 답이 다시 띠 표지가 되어 물음을 부르지 않게). 감싸기 전이면 지금 fetch. */
export function rawFetch(): typeof fetch {
  return rawFetchImpl ?? ((input, init) => window.fetch(input, init))
}

/** fetch 감싸개 — 쓰기가 답을 받으면 수(count)를 올리고, 회차 표지를 켜는 쓰기는 도는 동안 pending 에 센다. */
export function watchFetch(original: typeof fetch): typeof fetch {
  return async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const method = init?.method ?? (input instanceof Request ? input.method : 'GET')
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    const lights = lightsRun(method, url)
    const tab = sentFrom ?? activeTab?.() ?? null
    if (lights) writeStore.setState({ pending: writeStore.getState().pending + 1 })
    try {
      let release: (() => void) | null = null
      let pending: Promise<Response>
      if (writeGate && gated(method, url)) {
        // 문을 지나는 쓰기는 들어온 차례대로 내보낸다(앞 쓰기가 망에 나간 뒤 다음 쓰기) — 기다림마다 따로 깨어 차례가 뒤집히지 않게.
        const previous = gateChain
        gateChain = new Promise<void>((done) => {
          release = done
        })
        try {
          await previous
          const before = new Set(seenExpired)
          const expired = await writeGate()
          if (expired && !before.has(expired.id)) {
            seenExpired.add(expired.id)
            if (carriesDraftId(url, init?.body, expired.drafts ?? [])) return staleDraftAnswer()
          }
          pending = original(input, init)
        } finally {
          ;(release as (() => void) | null)?.()
        }
      } else {
        pending = original(input, init)
      }
      let response: Response
      try {
        response = await pending
      } catch (error) {
        // 망 끊김 — 세션 띠가 서버를 다시 물어 가른다(받기 취소는 세지 않는다 — api/sessionBand).
        noteFailure(url, error)
        throw lostOf(method, url, error)
      }
      // 창구 답을 세션 띠 표지로 가른다(401 · 시작 임시 응답 · 앱이 아닌 답 — api/sessionBand). 가르기만 하고 묻지 않는다.
      noteResponse(url, response)
      // 계정 바뀜 거절(409 — 서버 identity_gate)이면 바깥 틀을 멈춤 판으로(지금 앱 계정 바뀜 멈춤).
      const accountStop = await accountStopOf(url, response)
      if (accountStop) noteAccountChanged(accountStop)
      if (countsAsWrite(method, url)) writeStore.setState({ count: writeStore.getState().count + 1 })
      if (watchesUnhandled(url)) {
        const failure = await unhandledOf(response)
        if (failure) {
          const verb = method.toUpperCase()
          if (verb === 'GET' || verb === 'HEAD') noteLastFailure(failure)
          else if (tab !== null) noteScreenFailure(tab, failure)
        }
      }
      // 앞단 · 시작 임시 응답이 대신 답한 것(그 밖 앱이 아닌 쪽의 200 · 4xx 도)은 위 표지를 모두 적은 뒤 던진다.
      if (!answeredByApp(url, response)) throw lostOf(method, url, null, response.status)
      const foreign = foreignOf(method, url, response)
      if (foreign) throw foreign
      return await settleBody(method, url, response)
    } finally {
      if (lights) writeStore.setState({ pending: Math.max(0, writeStore.getState().pending - 1) })
    }
  }
}
