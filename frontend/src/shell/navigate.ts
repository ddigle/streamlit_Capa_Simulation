// Purpose: 화면 안 링크로 다른 화면 열기 — 지금 render_page_link(st.page_link)와 같은 일.
// 주소를 그 화면 주소로 바꾸고 바깥 틀의
// 뒤로 · 앞으로 손잡이(popstate)를 한 번 불러 탭 길(상한 거름 · 차례)을 그대로 탄다 — 바깥 틀에 새 손잡이를 꽂지 않는다.
import { useCallback } from 'react'
import { MODULE_ADDRESS, SCREENS } from '../router/links.gen.ts'

/** 화면 id(또는 모듈 주소 mod-…) → 주소. 모르는 이름이면 null. */
export function pathFor(target: string): string | null {
  const screen = SCREENS.find((item) => item.id === target)
  if (screen) return screen.path
  return MODULE_ADDRESS.test(target) ? `/${target}` : null
}

export function navigateTo(target: string): void {
  const path = pathFor(target)
  if (path === null) return
  if (window.location.pathname !== path || window.location.search) window.history.pushState(null, '', path)
  window.dispatchEvent(new PopStateEvent('popstate'))
}

export function useShellNavigate(): (target: string) => void {
  return useCallback((target: string) => navigateTo(target), [])
}
