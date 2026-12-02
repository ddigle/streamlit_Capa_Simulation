// Purpose: 아이콘 — 지금 앱과 같은 Material Symbols Rounded 글꼴의 합자(이름 글자)로 그린다(읽기 도구에는 숨김).
export function Icon(props: { name: string | null | undefined; className?: string }) {
  if (!props.name) return null
  return (
    <span className={`capa-icon${props.className ? ` ${props.className}` : ''}`} aria-hidden="true">
      {props.name}
    </span>
  )
}
