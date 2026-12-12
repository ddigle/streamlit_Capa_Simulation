// Purpose: 서버 답을 받지 못한 창구 요청의 오류 — 망 끊김 · 시간 초과 · 앞단 5xx · 시작 임시 응답 · 앱이 아닌 쪽의 200 · 4xx 를 브라우저 원문 · 코드 대신 쉬운 한 문장을 실은 ApiError 로 바꾼다.
// 화면마다 부르는 함수가 따로라 한 곳(fetch 감싸개 — api/writeWatch)에서 바꾼다. 화면은 서버 거절 글(`detail`)을 읽는 길로 그대로
// 보이고, 원문을 읽던 자리(`message`)도 같은 글이다. 쓰기는 서버가 받은 뒤 답만 끊겼을 수 있어 저장 안 됨이라고 단정하지 않는다 —
// 글 · 가름은 서버 글 표(api/shell_texts.py `SESSION_TEXT` · `READ_POSTS`) 생성물이다. 서버가 보낸 답(창구 머리가 있는 4xx · 5xx)은
// 건드리지 않는다. 감싸개를 지나지 않는 받기(Space 편집기 모듈의 동적 import)는 실패했을 때 같은 주소를 감싸개로 다시 받아 같은
// 오류로 바꾼다(`throughWatch`).
import { SESSION } from '../text/gen/session.ts'
import { API_PREFIX, ApiError } from './client.ts'
import { bandKind } from './sessionBand.ts'

/** 답을 받지 못한 요청 — `status` 는 대신 답한 쪽이 준 5xx, 그 밖(망 끊김 · 본문 끊김 · 임시 응답의 200)은 0(편집 표 보내기 장치가 다시
 *  보내는 갈래). */
export class LostAnswerError extends ApiError {
  constructor(status: number, text: string, cause: unknown = null) {
    super(status, 'lost', null, text)
    this.message = text
    this.cause = cause
  }
}

const READ_POSTS = SESSION.readPosts.map((path) => new RegExp(`${API_PREFIX}${path.replace(/\{[^}]+\}/g, '[^/]+')}$`))

/** 저장도 적용도 하지 않는 요청인가 — GET · HEAD 와 읽기 · 열기뿐인 POST(모르는 쓰기는 거짓). */
export function onlyReads(method: string, url: string): boolean {
  const verb = method.toUpperCase()
  if (verb === 'GET' || verb === 'HEAD') return true
  const path = url.split(/[?#]/, 1)[0] ?? url
  return verb === 'POST' && READ_POSTS.some((shape) => shape.test(path))
}

/** 창구 주소에 앱이 아닌 쪽이 답한 200 · 4xx(창구 머리도 시작 표도 없음 — 문지기의 401 · 앞단 · 되돌린 날의 다른 서버) — 세션 띠
 *  갈래(「서버가 바뀌었다」 · 세션 끝)와 편집 표 보내기 장치의 가름(4xx 는 멈춤)은 그대로 두려고 `kind` 'not-api' 와 본디 상태 코드를
 *  싣고, 글만 코드(「not-api:401」) 대신 쉬운 한 문장이다. */
export class ForeignAnswerError extends ApiError {
  constructor(status: number, text: string) {
    super(status, 'not-api', null, text)
    this.message = text
  }
}

/** 앱이 아닌 쪽이 답한 200 · 4xx 의 오류 — 앱의 답 · 시작 임시 응답 · 5xx(받지 못한 답 — `lostOf`) · 창구 밖 요청이면 null. 401 은 같은
 *  때 선 세션 띠(까닭 머리로 고른 갈래)의 단추 이름만 가리키는 짧은 한 줄(긴 글은 띠에만), 그 밖은 받지 못한 답과 같은 읽기 글 · 쓰기 글이다. */
export function foreignOf(method: string, url: string, response: Response): ForeignAnswerError | null {
  if (!url.includes(`${API_PREFIX}/`) || response.headers.get('X-Capa-Api') === '1') return null
  if (response.headers.has(SESSION.headers.stage) || response.status >= 500) return null
  if (response.status === 401) return new ForeignAnswerError(401, loginEndedText(response.headers.get(SESSION.headers.reason)))
  return new ForeignAnswerError(response.status, onlyReads(method, url) ? SESSION.texts.lostRead : SESSION.texts.lostWrite)
}

/** 앱 밖 401 의 화면 안 글 — 까닭 머리로 고른 띠 갈래의 단추 이름을 든 한 줄. */
export function loginEndedText(reason: string | null): string {
  return SESSION.texts.loginEnded.replace('{label}', SESSION.bands[bandKind(reason)].label)
}

/** 감싸개를 지나지 않은 받기의 실패(동적 import 는 브라우저가 fetch 를 거치지 않고 받는다) — 같은 주소를 감싸개로 한 번 다시 받아 그
 *  오류(받지 못한 답 · 세션 끝 · 앱이 아닌 답)로 바꾼다. 세션 띠 표지도 그 받기가 적는다. 다시 받은 답이 앱의 답이면 그 사이 끊겼던
 *  것이라 읽기 글이다. 받은 뒤 모듈 안에서 난 오류(TypeError 밖 — 꼴 틀림 · 기본 내보내기 없음)와 창구 밖 주소는 그대로 둔다. */
export async function throughWatch(url: string, error: unknown): Promise<unknown> {
  if (!(error instanceof TypeError) || !url.includes(`${API_PREFIX}/`)) return error
  try {
    const response = await fetch(url, { credentials: 'same-origin', cache: 'no-store' })
    // 머리만 보면 된다 — 큰 모듈 본문은 받지 않는다.
    void response.body?.cancel().catch(() => undefined)
  } catch (watched) {
    return watched instanceof ApiError ? watched : lostOf('GET', url, watched)
  }
  return lostOf('GET', url, error)
}

/** 받지 못한 답의 오류 — 받기 취소(AbortError)와 창구 밖 요청은 원래 오류 그대로. */
export function lostOf(method: string, url: string, error: unknown, status = 0): unknown {
  if (!url.includes(`${API_PREFIX}/`)) return error
  if (error instanceof DOMException && error.name === 'AbortError') return error
  return new LostAnswerError(status >= 500 ? status : 0, onlyReads(method, url) ? SESSION.texts.lostRead : SESSION.texts.lostWrite, error)
}

/** 앱이 준 답인가 — 시작 임시 응답은 상태 코드와 상관없이 제 표(`X-Capa-Stage`)로 가른다(서버가 다시 서는 동안 창구 GET · POST 에도 200
 *  안내 쪽을 준다 — scripts/container_stage.py). 그 밖에는 창구 주소의 5xx 에 창구 머리가 없으면 앞단(502 · 504)이 대신 답한 것이다. */
export function answeredByApp(url: string, response: Response): boolean {
  if (!url.includes(`${API_PREFIX}/`)) return true
  if (response.headers.has(SESSION.headers.stage)) return false
  return response.status < 500 || response.headers.get('X-Capa-Api') === '1'
}

/** 머리는 왔는데 본문이 끊긴 답 — 쓰기는 부른 쪽에 주기 전에 끝까지 받아 본다(본문 실패를 삼키고 「저장하지 못했습니다」 로 읽는 자리가
 *  있다). 읽기는 큰 답이 있어 두 번 들지 않고 `json()` 이 실패할 때 바꾼다. 꼴이 틀린 JSON(SyntaxError)은 그대로 둔다. */
export async function settleBody(method: string, url: string, response: Response): Promise<Response> {
  if (!url.includes(`${API_PREFIX}/`)) return response
  if (!onlyReads(method, url)) {
    try {
      await response.clone().arrayBuffer()
    } catch (error) {
      throw lostOf(method, url, error)
    }
    return response
  }
  const read = response.json.bind(response)
  response.json = () =>
    read().catch((error: unknown) => {
      throw error instanceof SyntaxError ? error : lostOf(method, url, error)
    })
  return response
}
