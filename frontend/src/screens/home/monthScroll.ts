// Purpose: HOME 월 칸 가로 손잡이 셈 — 보이는 폭 · 전체 폭 · 굴린 자리와 손잡이 길 폭(오른쪽 끝 자리만큼 비움)으로 손잡이 자리 · 폭을 낸다.

/** 손잡이 최소 폭(px — 달이 많아도 잡을 수 있게). */
export const THUMB_MIN_PX = 24

/** 손잡이 자리 · 폭. 굴릴 것이 없거나 길이 없으면 폭 0(손잡이를 그리지 않음). `reserve` 는 길 오른쪽 끝에서 비우는 폭(달 넘기기 단추 자리). */
export function thumbOf(view: { visible: number; total: number; left: number }, rail: number, reserve = 0): { left: number; width: number } {
  const room = rail - reserve
  if (view.total <= view.visible || room <= 0) return { left: 0, width: 0 }
  const width = Math.max(THUMB_MIN_PX, (view.visible / view.total) * room)
  const left = (view.left / (view.total - view.visible)) * (room - width)
  return { left, width }
}
