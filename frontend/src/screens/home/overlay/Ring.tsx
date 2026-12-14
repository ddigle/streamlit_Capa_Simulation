// Purpose: HOME 겹층 테 — 칸 상자 목록마다 2px 테를 두른다(따라 보는 공정 칸).
import type { MarkBox } from '../types.ts'

export function Ring(props: { boxes: readonly MarkBox[] }) {
  return props.boxes.map((box, index) => (
    <div key={`${box.x}-${box.y}-${index}`} className="capa-home-ring" style={{ left: box.x, top: box.y, width: box.w, height: box.h }} />
  ))
}
