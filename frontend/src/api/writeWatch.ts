// Purpose: 쓰기 지켜보기 — 이 문서가 보낸 창구 쓰기(GET · HEAD 밖 /api/v1/ 요청)가 답을 받을 때마다 수를 올리고, 도는 쓰기 수를 든다.
// 머리 변경 칩 · 화면 탭
// 점 · 떠나기 확인(state/changes.ts)이 그 수가 오를 때 「이 탭의 변경」 을 다시 묻는다 — 편집본은 쓰기로만 바뀐다(편집 표 op ·
// 적용 · 저장 · 버리기 · Space 적용). 화면마다 쓰기 함수가 따로라(편집 표 · Space 섬 · 화면 api) 한 곳(fetch)에서 본다.
import { createStore } from 'zustand'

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

let installed = false

export function installWriteWatch(target: Window = window): void {
  if (installed || typeof target.fetch !== 'function') return
  installed = true
  target.fetch = watchFetch(target.fetch.bind(target))
}

/** fetch 감싸개 — 쓰기가 답을 받으면 수(count)를 올리고, 회차 표지를 켜는 쓰기는 도는 동안 pending 에 센다. */
export function watchFetch(original: typeof fetch): typeof fetch {
  return async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const method = init?.method ?? (input instanceof Request ? input.method : 'GET')
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    const lights = lightsRun(method, url)
    if (lights) writeStore.setState({ pending: writeStore.getState().pending + 1 })
    try {
      const response = await original(input, init)
      if (countsAsWrite(method, url)) writeStore.setState({ count: writeStore.getState().count + 1 })
      return response
    } finally {
      if (lights) writeStore.setState({ pending: Math.max(0, writeStore.getState().pending - 1) })
    }
  }
}
