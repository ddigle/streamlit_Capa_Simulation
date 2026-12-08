// Purpose: 앱 뿌리 주소 한 곳 — 바깥 틀이 새로 짓는 같은 출처 주소(로그인 · 공지 · 상태 검사 · 늘리기)는 이것을 거친다.
// 새 화면은 주소 뿌리에서 선다(vite base '/' — 장부 B9 · 아침 보드 9 (가) 「뿌리 그대로」). C-DEP 주소에 경로가 붙는다는 사내 답이 오면
// 뿌리를 정하는 곳은 여기 · vite.config.ts base · API_PREFIX(api/client.ts) · 라우터(router/router.ts)다(frontendRoot.test.ts 가 목록을 못박는다).
export const APP_ROOT = ''

/** 같은 출처 앱 주소 — `path` 는 `/` 로 시작한다. */
export function appPath(path: string): string {
  return `${APP_ROOT}${path}`
}
