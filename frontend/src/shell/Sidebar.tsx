// 사이드바 자리 — HOME 과 화면 목록. 묶음 상자 · 조회 조건 패널은 화면 선언 창구가 붙을 때 채운다.
import { SCREENS } from '../router/links.gen.ts'
import { HOME_SCREEN } from '../router/router.ts'

export function Sidebar(props: { active: string; onGo: (key: string) => void }) {
  return (
    <nav className="capa-sidebar" data-testid="capa-shell-sidebar" aria-label="화면">
      {SCREENS.map((screen) => (
        <button
          key={screen.id}
          type="button"
          className={screen.id === HOME_SCREEN ? 'capa-nav-home' : 'capa-nav-item'}
          data-nav={screen.id}
          aria-current={props.active === screen.id ? 'page' : undefined}
          onClick={() => props.onGo(screen.id)}
        >
          {screen.title}
        </button>
      ))}
    </nav>
  )
}
