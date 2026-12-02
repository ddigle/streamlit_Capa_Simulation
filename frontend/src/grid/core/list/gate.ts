// Purpose: 시나리오 목록 표 규칙 — 다시 그려도 되는가(칸을 쓰는 중 · 줄을 끄는 중 · 누르는 중이면 안 된다).
// 지금 list.js `<list-gate>` 와 쌍둥이(공용 사례 파일로 맞댄다).

export function canRepaint(state: { edit?: unknown; drag?: unknown; pressing?: unknown }): boolean {
  return !state.edit && !state.drag && !state.pressing
}
