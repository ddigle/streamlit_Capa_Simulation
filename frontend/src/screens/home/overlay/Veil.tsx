// Purpose: HOME 겹층 옅은 막 — 칸 상자 목록마다 판 바탕색을 비친 막을 덮는다(판정 끔 · 따라 보기의 나머지 칸).
import type { MarkBox } from '../types.ts'

export function Veil(props: { boxes: readonly MarkBox[] }) {
  return props.boxes.map((box, index) => (
    <div key={`${box.x}-${box.y}-${index}`} className="capa-home-veil" style={{ left: box.x, top: box.y, width: box.w, height: box.h }} />
  ))
}
