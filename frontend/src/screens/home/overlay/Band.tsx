// Purpose: HOME 겹층 띠 — 줄 · 열 상자 목록마다 강조색을 옅게 비친 띠를 깐다(올린 칸의 줄 · 열 따라 보기).
import type { MarkBox } from '../types.ts'

export function Band(props: { boxes: readonly MarkBox[] }) {
  return props.boxes.map((box, index) => (
    <div key={`${box.x}-${box.y}-${index}`} className="capa-home-band" style={{ left: box.x, top: box.y, width: box.w, height: box.h }} />
  ))
}
