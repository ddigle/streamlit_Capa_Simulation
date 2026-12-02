// Purpose: 쓰기 지켜보기 — 이 문서가 보낸 창구 쓰기(GET · HEAD 밖 /api/v1/ 요청)가 답을 받을 때마다 수를 올린다.
// 머리 변경 칩 · 화면 탭
// 점 · 떠나기 확인(state/changes.ts)이 그 수가 오를 때 「이 탭의 변경」 을 다시 묻는다 — 편집본은 쓰기로만 바뀐다(편집 표 op ·
// 적용 · 저장 · 버리기 · Space 적용). 화면마다 쓰기 함수가 따로라(편집 표 · Space 섬 · 화면 api) 한 곳(fetch)에서 본다.
import { createStore } from 'zustand'

export const writeStore = createStore<{ count: number }>()(() => ({ count: 0 }))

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
  const original = target.fetch.bind(target)
  target.fetch = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const method = init?.method ?? (input instanceof Request ? input.method : 'GET')
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    const response = await original(input, init)
    if (countsAsWrite(method, url)) writeStore.setState({ count: writeStore.getState().count + 1 })
    return response
  }
}
