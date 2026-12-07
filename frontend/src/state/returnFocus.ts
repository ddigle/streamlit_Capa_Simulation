// Purpose: 줄 · 칸 링크로 다른 화면(공정 Capa 상세)에 갔다가 출처 띠 「← 그 화면」 으로 돌아오면 떠난 줄 · 칸에 키보드 초점을 한 번 돌려준다(개편 views-23 · 장부 F38).
// 떠날 때 링크 요소가 `data-return-key`(표 이름:줄)를 달고 `noteLeft` 로 그 화면 · 열쇠를 적는다. 「←」 단추가 `askReturn` 으로 그 화면에 돌려주기를
// 청하면, 그 화면 칸(shell/ScreenHost)이 다시 보일 때 `takeReturn` 으로 열쇠를 받아 같은 열쇠를 단 요소에 초점을 준다(스크롤은 그대로 —
// preventScroll). 탭 줄 등 다른 길로 돌아오면 청이 없어 초점을 옮기지 않는다(「←」 가 탭 상한에 막혀 옮기지 못하면 `withdrawReturn` 으로 청을
// 거둔다). 한 번 쓰면 걷힌다.

const left = new Map<string, string>()
const asked = new Set<string>()

/** 그 화면에서 이 열쇠의 줄 · 칸 링크로 떠난다 — 앞 기록 · 앞 청은 걷는다. */
export function noteLeft(screen: string, key: string): void {
  left.set(screen, key)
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

/** 청이 있으면 떠난 열쇠를 돌려주고 기록 · 청을 걷는다. 청이 없으면 null(기록은 둔다). */
export function takeReturn(screen: string): string | null {
  if (!asked.has(screen)) return null
  asked.delete(screen)
  const key = left.get(screen) ?? null
  left.delete(screen)
  return key
}

/** 그 칸 안에서 열쇠를 단 요소에 초점을 준다 — 없으면(줄이 바뀌거나 빠짐) 아무것도 하지 않는다. */
export function focusReturnKey(root: HTMLElement, key: string): boolean {
  const target = [...root.querySelectorAll<HTMLElement>('[data-return-key]')].find((element) => element.dataset.returnKey === key)
  if (!target) return false
  target.focus({ preventScroll: true })
  return true
}
