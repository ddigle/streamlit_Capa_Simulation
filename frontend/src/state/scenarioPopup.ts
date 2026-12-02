// Purpose: 사이드바 시나리오 팝업을 그 시나리오 · 리비전으로 미리 골라 「불러오기」 구획으로 여는 이음매(지금 scenario_status.open_scenario_dialog_on).
// HOME 주요 Case 칩이 저장하지 않은 편집 · 적용 전 편집이 있을 때 쓴다 — 사이드바에서
// 다른 리비전을 불러올 때와 같은 확인(「변경을 버리고 불러오기」 · 「불러오기」)을 팝업 그대로 거친다.
// 팝업 열림은 껍데기 칸이라 사이드바 「시나리오」 칸 누름과 같은 길로 연다(그 칸을 누른다).

export type PopupPreselect = { scenario: string; revision: string; mode: 'load' }

let held: PopupPreselect | null = null

/** 팝업이 처음 설 때 한 번 꺼낸다(꺼내면 비운다). */
export function takeScenarioPopupPreselect(): PopupPreselect | null {
  const value = held
  held = null
  return value
}

/** 그 짝으로 미리 골라 팝업을 연다 — 사이드바 「시나리오」 칸이 없으면(조회 조건 줄이 서지 않은 화면) 거짓. */
export function openScenarioPopupOn(scenario: string, revision: string): boolean {
  const field = document.querySelector<HTMLButtonElement>('[data-key="sidebar_scenario_field"]')
  if (!field) return false
  held = { scenario, revision, mode: 'load' }
  field.click()
  return true
}
