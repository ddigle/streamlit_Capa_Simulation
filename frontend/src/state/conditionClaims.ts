// Purpose: 사이드바 조회 조건 칸 누름을 화면이 맡는다는 표지 — 맡은 화면이 보이는 동안(effect — 숨은 화면은 걷힌다) 껍데기는 그 칸의 자기 팝업을 열지 않는다.
// 지금은 생산 계획이 시나리오 칸(「신규 리비전 저장」 구획)을 맡는다 — 지금 앱처럼 시나리오 팝업 한
// 장에 불러오기 · 신규 리비전 저장 구획을 함께 세우는 일은 편집본 하나로 합칠 때의 몫이다(그 전에는 팝업이 둘 겹치지 않게).
const claims = new Map<string, number>()

/** 칸 하나를 맡는다 — 돌려받은 함수로 놓는다(effect 정리). */
export function claimCondition(slug: string): () => void {
  claims.set(slug, (claims.get(slug) ?? 0) + 1)
  return () => {
    const left = (claims.get(slug) ?? 1) - 1
    if (left > 0) claims.set(slug, left)
    else claims.delete(slug)
  }
}

export function conditionClaimed(slug: string): boolean {
  return (claims.get(slug) ?? 0) > 0
}
