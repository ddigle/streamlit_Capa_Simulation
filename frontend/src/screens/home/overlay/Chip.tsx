// Purpose: HOME 겹층 작은 값 글 — 칸 상자 오른쪽 끝 안쪽(기본 2px)에 세로 가운데로 값 글 하나를 얹는다(서버가 정한 글 그대로).
import type { MarkBox } from '../types.ts'

export function Chip(props: { box: MarkBox; text: string; inset?: number }) {
  const { box } = props
  return (
    <span className="capa-home-chip" style={{ left: box.x + box.w - (props.inset ?? 2), top: box.y + box.h / 2 }}>
      {props.text}
    </span>
  )
}
