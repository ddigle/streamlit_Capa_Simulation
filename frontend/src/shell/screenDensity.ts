// Purpose: 화면마다 여백 밀도(촘촘 work · 한 단계 덜 view) — 원칙 문서 3장 화면 종류 표의 여백 열 그대로, 화면 칸 표지(data-density)가 읽는다.
// 한 화면 안에서는 탭 · 모드가 달라도 한 값이고, 표에 없는 화면 · 모듈 창 · 자리 상자는 틀과 같은 촘촘이다(문서 뿌리 index.html 의 표지).
// 밀도가 바꾸는 것은 바탕 토큰의 덩이 사이 · 상자 안 여백(--t-gap-block · --t-pad-box — 보드 MA-NUM ① 가)뿐이다.

export type Density = 'work' | 'view'

/** 한 단계 덜(보는 화면) — 표의 「한 단계 덜」 줄. 생산 계획 · 가용설비 · Space 는 「촘촘(한 화면 한 값)」 이라 넣지 않는다. */
const VIEW_SCREENS: ReadonlySet<string> = new Set([
  'home',
  'static_capa',
  'calculation_result',
  'standard_target_capa',
  'execution_management',
  'process_capa_detail',
  'required_shortening',
  'constraint_simulation',
  'internal_modules',
  'improve_cards',
  'improve_report',
])

export function screenDensity(tabKey: string): Density {
  return VIEW_SCREENS.has(tabKey) ? 'view' : 'work'
}
