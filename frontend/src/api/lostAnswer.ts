// Purpose: 서버 답을 받지 못한 창구 요청의 오류 — 망 끊김 · 시간 초과 · 앞단 5xx · 시작 임시 응답을 브라우저 원문 대신 쉬운 한 문장을 실은 ApiError 로 바꾼다.
// 화면마다 부르는 함수가 따로라 한 곳(fetch 감싸개 — api/writeWatch)에서 바꾼다. 화면은 서버 거절 글(`detail`)을 읽는 길로 그대로
// 보이고, 원문을 읽던 자리(`message`)도 같은 글이다. 쓰기는 서버가 받은 뒤 답만 끊겼을 수 있어 저장 안 됨이라고 단정하지 않는다 —
// 글 · 가름은 서버 글 표(api/shell_texts.py `SESSION_TEXT` · `READ_POSTS`) 생성물이다. 서버가 보낸 답(창구 머리가 있는 4xx · 5xx)은
// 건드리지 않는다.
import { SESSION } from '../text/gen/session.ts'
import { API_PREFIX, ApiError } from './client.ts'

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
