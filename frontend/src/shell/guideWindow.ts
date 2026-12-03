// Purpose: 따라하기 가이드 옆 창 — Guide 를 누른 그 순간 앱 옆(화면 오른쪽 끝)에 좁은 창을 연다(지금 page_guide 툴바 버튼과 같은 꼴).
// 같은 이름 창이 이미 있으면 다시 읽지 않고 앞으로 부른다(보던 단계가 남는다). 팝업이 막히면 거짓 — 부르는 쪽이 md 대화상자로 물러선다.
// 창은 opener 를 끊지 않는다 — 창 머리 「설정 사전」 이 window.opener 의 숨은 Guide 단추(GuideSettingsTrigger)를 누른다.

/** 옆 창 이름 · 폭(지금 page_guide.GUIDE_WINDOW_NAME · GUIDE_WINDOW_WIDTH — 서버 manifest.howto). */
export type GuideWindowRule = { window: string; width: number }

/** 창을 여는 쪽 — 시험이 가짜를 넣는다. */
export type GuideHost = Pick<Window, 'open'> & {
  document: { baseURI: string }
  screen: { availWidth: number; availHeight: number; availTop?: number; availLeft?: number }
}

/** 창 모양 — 앱 옆(화면 오른쪽 끝) · 화면 높이 − 24(최소 480), 지금 page_guide 스크립트와 같은 셈. */
export function guideWindowFeatures(screen: GuideHost['screen'], width: number): string {
  const availWidth = screen.availWidth || width
  const height = Math.max(480, (screen.availHeight || 900) - 24)
  const left = (screen.availLeft || 0) + Math.max(0, availWidth - width)
  const top = screen.availTop || 0
  return `popup=yes,width=${width},height=${height},left=${left},top=${top}`
}

/** 누름 처리기 안에서 바로 부른다(사용자 몸짓이 남아야 팝업 막이에 걸리지 않는다). 같은 이름의 창이 이미 있으면 빈 주소로 열어 그
 *  창을 돌려받고, 다른 가이드일 때만 주소를 바꾼다(보던 단계 #과업:단계 가 남는다). 열었으면 참. */
export function openGuideWindow(href: string | null | undefined, rule: GuideWindowRule | undefined, host: GuideHost = window): boolean {
  if (!href || !rule) return false
  let url: string
  try {
    url = new URL(href, host.document.baseURI).href
  } catch {
    return false
  }
  const features = guideWindowFeatures(host.screen, rule.width)
  // 빈 주소로 열면 같은 이름의 창을 그대로 돌려받는다 — 새로 생긴 빈 창만 가이드로 보낸다.
  let opened: Window | null
  try {
    opened = host.open('', rule.window, features)
  } catch {
    return false
  }
  if (!opened) return false
  try {
    if (opened.location.href.split('#')[0] !== url) opened.location.replace(url)
  } catch {
    // 다른 출처(이전 앱 주소 등)의 창이면 주소를 읽지 못한다 — 가이드로 다시 보낸다.
    opened = host.open(url, rule.window, features) ?? opened
  }
  try {
    opened.focus()
  } catch {
    // 막혀도 창은 열렸다.
  }
  return true
}
