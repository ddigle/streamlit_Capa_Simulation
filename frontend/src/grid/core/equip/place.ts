// Purpose: 설비 마스터 표 규칙 — 팝오버 · 고르기 창 자리(화면 밖으로 나가면 당김 · 위아래 뒤집기 · 창 안 스크롤).
// 지금 grid.js `<grid-place>` 와 쌍둥이(공용 사례 파일로 맞댄다).

/** 팝오버를 단추 왼쪽에서 얼마나 당길지(px, 0 이하) — 화면 오른쪽 밖이면 왼쪽으로, 왼쪽 끝 margin 은 남긴다. */
export function popoverShift(left: number, width: number, viewport: number, margin: number): number {
  const over = left + width - (viewport - margin)
  if (over <= 0) return 0
  return -Math.min(over, Math.max(left - margin, 0))
}

/** end 가 start 를 넘어간 px(올림, 안 넘으면 0). */
export function overPx(end: unknown, start: unknown): number {
  return Math.max(Math.ceil(Number(end) - Number(start)), 0)
}

export interface Place {
  left: number
  top: number
  maxHeight: number | null
  up: boolean
}

/** 고르기 창의 화면 자리 — 칸 바로 아래(1px 겹침), 모자라고 위가 넓으면 위로, 편 쪽도 모자라면 그만큼 펴고 창 안에서 굴린다. */
export function choicePlace(
  cell: { left: number; top: number; bottom: number },
  size: { width: number; height: number },
  view: { width: number; height: number; top: number },
  margin: number,
): Place {
  const below = view.height - margin - (cell.bottom - 1)
  const above = cell.top + 1 - view.top
  const up = size.height > below && above > below
  const height = Math.min(size.height, Math.max(up ? above : below, 0))
  const left = cell.left - 1
  return {
    left: left + popoverShift(left, size.width, view.width, margin),
    top: up ? cell.top + 1 - height : cell.bottom - 1,
    maxHeight: height < size.height ? height : null,
    up,
  }
}

/** 줄여 편 창 안 스크롤 — 고른 값 [top, top + height] 이 보이는 칸 [current, current + room] 에 들게 가장 적게 옮긴다. */
export function listScroll(current: number, top: number, height: number, room: number, pad: number): number {
  if (top - pad < current) return Math.max(top - pad, 0)
  if (top + height + pad > current + room) return top + height + pad - room
  return current
}
