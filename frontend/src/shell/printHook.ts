// Purpose: 머리 띠 Print 와 화면 인쇄의 이음 — 화면이 보이는 동안 제 인쇄를 걸어 두면(useScreenPrint) 머리 띠 Print 가 브라우저 인쇄 대신 그것을 부른다(runScreenPrint).
// 숨은 탭은 effect 가 걷히므로(ScreenHost 의 Activity) 걸린 인쇄는 보이는 화면 것만 남는다. 건 화면이 없으면 머리 띠는 지금처럼 window.print() 다.
import { useEffect } from 'react'
import { parseLocation } from '../router/router.ts'

const hooks = new Map<string, () => void>()

/** 이 화면의 인쇄를 머리 띠 Print 에 건다 — print 가 null 이면 걸지 않는다. print 는 바뀌지 않는 함수(useCallback)로 준다. */
export function useScreenPrint(screen: string, print: (() => void) | null): void {
  useEffect(() => {
    if (!print) return
    hooks.set(screen, print)
    return () => {
      if (hooks.get(screen) === print) hooks.delete(screen)
    }
  }, [screen, print])
}

/** 그 화면에 걸린 인쇄를 부른다 — 불렀으면 참, 걸린 것이 없으면 거짓(부르는 쪽이 브라우저 인쇄로). */
export function runScreenPrint(screen: string | null): boolean {
  const print = screen === null ? undefined : hooks.get(screen)
  if (!print) return false
  print()
  return true
}

/** 지금 주소의 화면 id(코어 화면이 아니면 null). */
export function currentScreen(): string | null {
  const route = parseLocation(window.location.pathname, window.location.search)
  return route.kind === 'screen' ? route.screen : null
}
