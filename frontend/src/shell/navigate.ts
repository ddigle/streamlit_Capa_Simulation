// Purpose: 화면 안 링크로 다른 화면 열기 — 지금 render_page_link(st.page_link)와 같은 일.
// 주소를 그 화면 주소로 바꾸고 바깥 틀의
// 뒤로 · 앞으로 손잡이(popstate)를 한 번 불러 탭 길(상한 거름 · 차례)을 그대로 탄다 — 바깥 틀에 새 손잡이를 꽂지 않는다.
import { useCallback } from 'react'
import { MODULE_ADDRESS, SCREENS } from '../router/links.gen.ts'
import { HOME_SCREEN, parseLocation } from '../router/router.ts'
import { COMMUNITY_PATH, COMMUNITY_TAB } from '../screens/community/names.ts'

/** 화면 id(또는 모듈 주소 mod-… · 커뮤니티) → 주소. 모르는 이름이면 null. */
export function pathFor(target: string): string | null {
  const screen = SCREENS.find((item) => item.id === target)
  if (screen) return screen.path
  if (target === COMMUNITY_TAB) return COMMUNITY_PATH
  return MODULE_ADDRESS.test(target) ? `/${target}` : null
}

/** 떠나기 신호 이름 — 지금 grid_shared_assets/leave.js 의 LEAVING_EVENT 와 같은 글(지금 Space 편집기 editor.js 가 joinLeaving 으로 듣는다). */
export const LEAVING_EVENT = 'capa-leaving'

/** 화면을 떠나는 누름(탭 줄 고르기 · 지금 탭 닫기 · 사이드바 화면 링크 · 테마 단추 · 알림 칸 「그 화면으로」)이 옮기기 **전에** 쏘는 창 사건
 *  (지금 leave.js announceLeaving) — 듣는 편집기는 처리기 안에서 묶어 둔 것(Space 칸 확인 등)을 곧바로 보낸다. 화면에 머무는 누름(지금 화면
 *  링크 · 떠나기 확인 취소 · 상한에 막힌 링크)도 쏜다(지금과 같다 — 받은 편집기는 보낼 것이 없으면 그 자리에서 걷는다). */
export function announceLeaving(target: Window = window): void {
  if (typeof target.dispatchEvent !== 'function') return
  target.dispatchEvent(new CustomEvent(LEAVING_EVENT))
}

/** 바깥 틀이 꽂는 탭 상한 문 — 열 수 있으면 참, 상한이면 TAB-01 을 내고 거짓(AppShell 이 단다). */
let tabGate: ((key: string) => boolean) | null = null

export function setTabGate(gate: (key: string) => boolean): () => void {
  tabGate = gate
  return () => {
    if (tabGate === gate) tabGate = null
  }
}

/** 옮기기 **전에** 탭 상한을 본다(지금 page_tabs — 상한이면 옮기지 않고 TAB-01 만). 주소를 쌓은 뒤 되돌리면 브라우저 기록에 지금
 *  화면이 한 칸 더 남는다 — 화면 링크는 pushState 앞에 이것을 부른다. 문이 없으면(시험 · 바깥 틀 밖) 참. */
export function mayOpen(target: string): boolean {
  return tabGate ? tabGate(target) : true
}

export function navigateTo(target: string): void {
  const path = pathFor(target)
  if (path === null) return
  if (!mayOpen(target)) return
  if (window.location.pathname !== path || window.location.search) window.history.pushState(null, '', path)
  window.dispatchEvent(new PopStateEvent('popstate'))
}

/** 주소(경로 · 질의)가 여는 탭 열쇠 — 바깥 틀 탭 길(AppShell tabOf)과 같은 판정: 화면 id · 모듈 주소 · 커뮤니티, 모르는 주소는 HOME. */
export function targetOf(href: string): string {
  const at = href.indexOf('?')
  const route = parseLocation(at < 0 ? href : href.slice(0, at), at < 0 ? '' : href.slice(at))
  if (route.kind === 'screen') return route.screen
  if (route.kind === 'module' || route.kind === 'community') return route.address
  return HOME_SCREEN
}

/** 화면 안 링크가 질의를 실은 주소로 옮긴다 — navigateTo 와 같은 길: 탭 상한을 **먼저** 보고 상한이면 TAB-01 만 내고 주소를
 *  쌓지 않는다(되돌림 없음). 옮겼으면 참. */
export function openAddress(href: string): boolean {
  if (!mayOpen(targetOf(href))) return false
  window.history.pushState(null, '', href)
  window.dispatchEvent(new PopStateEvent('popstate'))
  return true
}

export function useShellNavigate(): (target: string) => void {
  return useCallback((target: string) => navigateTo(target), [])
}
