// Purpose: 줄 · 칸 링크로 다른 화면(공정 Capa 상세)에 갔다가 출처 띠 「← 그 화면」 으로 돌아오면 떠난 줄 · 칸에 키보드 초점을 한 번 돌려준다(개편 views-23 · 장부 F38).
// 떠날 때 링크 요소가 `data-return-key`(표 이름:줄)와 `data-return-to`(갈 곳 — 그 줄의 정체: 달이 줄 정체의 일부인 Static Capa 두 표
// (경고 · 확보)는 공정 · 달, 한 줄이 공정 하나인 산출 결과 확보율 「미달 첫 달」 칸은 공정만)를 달고 `noteLeft` 로 그 화면 · 열쇠 · 갈 곳을
// 적는다. 「←」 단추가 `askReturn` 으로 그 화면에 돌려주기를 청하면, 그 화면 칸(shell/ScreenHost)이 다시 보일 때 `takeReturnPlace` 로
// 떠난 자리를 받아 `returnFocusTo` 가 초점을 준다(스크롤은 그대로 — preventScroll). 탭 줄 등 다른 길로 돌아오면 청이 없어 초점을 옮기지
// 않는다(「←」 가 탭 상한에 막혀 옮기지 못하면 `withdrawReturn` 으로 청을 거둔다). 한 번 쓰면 걷힌다.
// 떠난 자리는 열쇠와 갈 곳이 함께 맞는 요소다 — 상세에 있는 동안 조회기간 · 리비전이 바뀌어 표가 새 답으로 바뀌면 같은 차례의 다른 줄에는
// 주지 않고, 갈 곳이 같은 줄이 같은 표의 다른 차례로 옮겨 갔으면(하나뿐일 때) 그 줄에 준다. 맞는 것이 없으면 초점을 옮기지 않는다.
// 앞 답(흐림)을 보이며 돌아오면 그 자리에 초점을 준 뒤 새 답이 설 때까지 지켜 보고, 새 답에서 같은 줄이 옮겨 갔으면 그 줄로 따라간다 —
// 앞 답(흐림)에 준 초점은 새 답에 맞는 것이 없으면 놓는다. 그 사이 사용자가 초점을 옮겼으면 손대지 않고(새 답에 그 줄 요소가 빠져 초점이
// body 면, 그 사이 누름이 초점을 뺐을 때만 — 누른 그 일 안에서 초점 쥔 요소가 붙은 채 초점을 잃음: 빈 자리 · 다른 요소 누름 — 사용자가
// 옮긴 것으로 본다. 스크롤 막대 · 터치 끌기처럼 초점을 옮기지 않는 누름과 키보드로 옮긴 초점은 세지 않는다), 화면 칸이 숨거나 내려가면
// 지켜보기를 걷는다.

/** 떠난 자리 — 열쇠(표 이름:원래 줄 차례)와 갈 곳(없으면 열쇠만 본다). */
export type ReturnPlace = { key: string; to: string | null }

const left = new Map<string, ReturnPlace>()
const asked = new Set<string>()

/** 달이 줄 정체의 일부인 표(Static Capa 두 표(경고 · 확보) — 표 덩이 links)의 갈 곳 글(`data-return-to`) — 여는 원본 공정 · 달. */
export function returnTo(link: { process: string; month: number }): string {
  return `${link.process}|${link.month}`
}

/** 그 화면에서 이 열쇠(· 갈 곳)의 줄 · 칸 링크로 떠난다 — 앞 기록 · 앞 청은 걷는다. */
export function noteLeft(screen: string, key: string, to: string | null = null): void {
  left.set(screen, { key, to })
  asked.delete(screen)
}

/** 그 화면으로 돌아갈 때 떠난 줄 · 칸에 초점을 돌려 달라고 청한다(떠난 기록이 있을 때만). */
export function askReturn(screen: string): void {
  if (left.has(screen)) asked.add(screen)
}

/** 청을 거둔다(옮기기가 탭 상한에 막혀 그 화면으로 가지 못함) — 떠난 기록은 둔다. */
export function withdrawReturn(screen: string): void {
  asked.delete(screen)
}

/** 청이 있으면 떠난 자리를 돌려주고 기록 · 청을 걷는다. 청이 없으면 null(기록은 둔다). */
export function takeReturnPlace(screen: string): ReturnPlace | null {
  if (!asked.has(screen)) return null
  asked.delete(screen)
  const place = left.get(screen) ?? null
  left.delete(screen)
  return place
}

/** takeReturnPlace 의 열쇠만. */
export function takeReturn(screen: string): string | null {
  return takeReturnPlace(screen)?.key ?? null
}

/** 그 칸 안에서 떠난 자리 요소 — 열쇠 · 갈 곳이 함께 맞는 것, 없으면 같은 표에서 갈 곳이 맞는 하나(줄이 다른 차례로 옮겨 감). */
function findPlace(root: HTMLElement, place: ReturnPlace): HTMLElement | null {
  const marked = [...root.querySelectorAll<HTMLElement>('[data-return-key]')]
  const goes = (element: HTMLElement) => place.to === null || element.dataset.returnTo === place.to
  const exact = marked.find((element) => element.dataset.returnKey === place.key && goes(element))
  if (exact || place.to === null) return exact ?? null
  const table = place.key.slice(0, place.key.lastIndexOf(':') + 1)
  const moved = marked.filter((element) => (element.dataset.returnKey ?? '').startsWith(table) && goes(element))
  return moved.length === 1 ? (moved[0] ?? null) : null
}

/** 떠난 자리에 초점을 준다. 그 자리가 앞 답(흐림 — data-stale)이라 새 답을 받는 중이면, 새 답이 선 뒤 초점이 아직 그 요소에 있고 그 요소가
 *  다른 갈 곳을 그리게 됐으면 갈 곳이 맞는 요소로 옮기고 없으면 초점을 놓는다(같은 줄 칸이 다른 공정을 그린 채 초점을 쥐지 않게). 새 답의 표가
 *  줄어 그 요소가 빠지고 초점이 body 로 떨어졌으면, 지켜보는 동안 누름이 초점을 빼지(누른 그 일 안에서 초점 쥔 요소가 붙은 채 초점을 잃음)
 *  않았을 때 옮겨 간 같은 줄을 한 번 다시 찾아 준다.
 *  돌려준 함수는 지켜보기를 걷는다(화면 칸이 숨거나 내려갈 때). */
export function returnFocusTo(root: HTMLElement, place: ReturnPlace): () => void {
  const held = findPlace(root, place)
  if (!held) return () => undefined
  held.focus({ preventScroll: true })
  if (place.to === null || !held.closest('[data-stale]')) return () => undefined
  // 지켜보는 동안 누름이 초점을 뺐는가(away) — 빈 자리를 누르면 초점이 body 로 가서, 줄 요소가 빠져 떨어진 초점(body)과 activeElement
  // 만으로는 가를 수 없다. 그래서 누름 표지(pressing)를 그 누름 일(task) 안에서만 살리고 — 누름이 세우고 다음 일(setTimeout 0)에 걷는다 —
  // 표지가 선 동안 온 focusout 만 본다: 초점을 잃은 요소가 그 일이 끝난 뒤(미세과제)에도 붙은 채 초점을 쥐지 않았으면 누름이 초점을 뺀 것이다.
  // 그 요소는 지켜보는 줄이든(빈 자리 누름) 키보드로 옮겨 간 다른 요소든(그 뒤 빈 자리 누름) 같다. 스크롤 막대 누름 · 터치 끌기처럼 초점을
  // 옮기지 않는 누름은 focusout 이 없어, 누름 없이 떨어진 초점 · 키보드로 옮긴 초점(Tab · 화살표 · PageDown)은 표지가 없어 세지 않는다 — 앞서
  // 누름이 있었어도 그 일이 지나면 표지는 없다. 터치 누름은 초점을 pointerdown 이 아니라 그 뒤 mousedown 일에서 옮기므로 둘 다 표지를 세운다.
  // 요소를 떼는 도중 아직 붙은 채로 focusout 을 내는 브라우저(Chrome)가 있어 붙음은 그 자리가 아니라 그 일이 끝난 뒤에 보고, 창을 떠날 때의
  // focusout 은 activeElement 가 그 요소로 남아 세지 않는다. 지켜보는 줄로 초점이 돌아오면 다시 「빼지 않음」 으로 본다(다른 요소로 들어온
  // 초점은 그대로 둔다).
  let pressing = false
  let pressEnd: ReturnType<typeof setTimeout> | undefined
  let away = false
  const onPress = () => {
    pressing = true
    clearTimeout(pressEnd)
    pressEnd = setTimeout(() => {
      pressing = false
      pressEnd = undefined
    }, 0)
  }
  const onLeave = (event: FocusEvent) => {
    const lost = event.target
    if (!pressing || !(lost instanceof Element)) return
    queueMicrotask(() => {
      if (lost.isConnected && document.activeElement !== lost) away = true
    })
  }
  const onBack = (event: FocusEvent) => {
    if (event.target === held) away = false
  }
  const observer = new MutationObserver(() => {
    if (held.isConnected && held.closest('[data-stale]')) return
    stop()
    const active = document.activeElement
    if (held.isConnected) {
      // 그 사이 사용자가 초점을 옮겼거나 그 요소가 같은 갈 곳을 그리면 손대지 않는다.
      if (active !== held || held.dataset.returnTo === place.to) return
    } else if (active !== null && active !== document.body) {
      // 줄 요소가 빠졌는데 초점이 다른 데 있으면 사용자가 옮긴 것 — 손대지 않는다.
      return
    } else if (away) {
      // 줄 요소가 빠졌고 초점은 body 지만 그 사이 누름이 초점을 뺐다 — 빈 자리를 눌러 놓은 초점이라 손대지 않는다.
      return
    }
    // 그 요소가 다른 갈 곳을 그리게 됐거나, 새 답의 표가 줄어 그 줄 요소(key = 원래 차례)가 빠져 초점이 떨어졌으면(body · null — 누름이
    // 뺀 것이 아님) 옮겨 간 같은 줄을 한 번 다시 찾는다. 없으면 초점을 놓는다(빠진 요소는 이미 놓였다).
    const moved = findPlace(root, place)
    if (moved) moved.focus({ preventScroll: true })
    else if (held.isConnected) held.blur()
  })
  function stop() {
    observer.disconnect()
    clearTimeout(pressEnd)
    document.removeEventListener('pointerdown', onPress, { capture: true })
    document.removeEventListener('mousedown', onPress, { capture: true })
    document.removeEventListener('focusout', onLeave, { capture: true })
    document.removeEventListener('focusin', onBack, { capture: true })
  }
  document.addEventListener('pointerdown', onPress, { capture: true, passive: true })
  document.addEventListener('mousedown', onPress, { capture: true, passive: true })
  document.addEventListener('focusout', onLeave, { capture: true })
  document.addEventListener('focusin', onBack, { capture: true })
  observer.observe(root, { subtree: true, childList: true, attributes: true, attributeFilter: ['data-stale', 'data-return-to'] })
  return stop
}
