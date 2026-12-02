// Purpose: 아직 옮기지 않은 화면의 자리 상자(D7 방향 — 지우지 않고 자리만).
// 탭 · 주소 · 사이드바는 그대로 산다.
import { SHELL_TEXT } from '../text/shell.ts'
import { Icon } from '../ui/Icon.tsx'

export function Placeholder(props: { screen: string; title: string; icon: string | null }) {
  return (
    <div className="capa-placeholder" data-key={`placeholder_${props.screen}`}>
      <h1 className="capa-sr-only">{props.title}</h1>
      <div className="capa-placeholder-box">
        <Icon name={props.icon ?? 'construction'} />
        <strong>{props.title}</strong>
        <span>{SHELL_TEXT.placeholder}</span>
      </div>
    </div>
  )
}
