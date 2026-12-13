// Purpose: 사이드바 「커뮤니티」 상자 — 껍데기 목록 밖 바깥 틀 전용 상자(모듈 상자 뒤), 상태 창구가 켜짐일 때만 선다(404 · 오류 · 꺼짐이면 없음).
// 하위 화면 없는 그룹 상자와 같은 꼴(UI-CON-03 — capa-nav-box capa-nav-single). 화면 확인 도구는 사이드바 화면 링크(a[data-nav])를 차례로
// 여는데 이 상자는 그 목록 밖이라 data-nav 를 달지 않는다.
import { Icon } from '../../ui/Icon.tsx'
import { COMMUNITY_BOX_KEY, COMMUNITY_ICON, COMMUNITY_LABEL, COMMUNITY_PATH, COMMUNITY_TAB } from './names.ts'
import { useCommunityStatus } from './status.ts'

export function CommunityBox(props: { active: string; onGo: (key: string) => void }) {
  const on = useCommunityStatus().data?.enabled === true
  if (!on) return null
  return (
    <section className="capa-nav-box capa-nav-single" data-key={COMMUNITY_BOX_KEY}>
      <a
        href={COMMUNITY_PATH}
        className="capa-nav-box-head"
        aria-current={props.active === COMMUNITY_TAB ? 'page' : undefined}
        onClick={(event) => {
          event.preventDefault()
          props.onGo(COMMUNITY_TAB)
        }}
      >
        <Icon name={COMMUNITY_ICON} />
        <span>{COMMUNITY_LABEL}</span>
      </a>
    </section>
  )
}
