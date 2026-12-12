// Purpose: Admin 「배포 확인」 펼침 — 창구 /admin/deploy-check 의 한 줄(`배포확인 …`)을 읽기 전용 칸과 「한 줄 복사」 로 그린다(지금
// deploy_check_panel 과 같은 줄 · 같은 보임). 보이지 않는 서버(개발 PC)는 아무것도 그리지 않는다. 펼칠 때마다 다시 읽는다.
import { useEffect } from 'react'
import { useQuery } from '@tanstack/react-query'
import { getJson } from '../../api/client.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { Icon } from '../../ui/Icon.tsx'
import { SCREEN } from './api.ts'
import { LineCopy } from './parts.tsx'

/** 창구 값 칸 이름 — 서버 start_check_view.DEPLOY_CHECK_BLOCK. */
export const DEPLOY_CHECK_BLOCK = `${SCREEN}/deploy_check`
/** 펼침 열쇠 — 지금 deploy_check.EXPANDER_KEY 와 같은 이름(편 상태는 화면 값 칸 — 다녀와도 그대로). */
export const DEPLOY_CHECK_NAME = 'admin_area_deploy_check'
const COPY_NAME = 'deploy_check'

export type DeployCheck = { visible: false } | { visible: true; icon: string; title: string; line: string }
type DeployCheckAnswer = { blocks: Record<string, DeployCheck> }

export const DEPLOY_CHECK_KEY = [SCREEN, 'deploy_check'] as const

export function DeployCheckPanel(props: { enabled?: boolean }) {
  const enabled = props.enabled ?? true
  const answer = useQuery({
    queryKey: DEPLOY_CHECK_KEY,
    queryFn: () => getJson<DeployCheckAnswer>('/admin/deploy-check'),
    staleTime: 30_000,
    enabled,
    retry: false,
  })
  const section = answer.data?.blocks[DEPLOY_CHECK_BLOCK]
  const [open, setOpen] = useScreenValue(SCREEN, `expander.${DEPLOY_CHECK_NAME}`, false)
  const { refetch } = answer
  // 펼칠 때마다 다시 읽는다 — 동기화 · 감사 미전송 · 자동 로그인은 이 프로세스의 지금 값이다(지금 앱도 편 회차마다 다시 짓는다).
  // 편 채로 마운트돼 useQuery 가 이미 읽는 중이면 그 읽기를 쓴다(cancelRefetch: false — 끊고 한 번 더 보내지 않는다).
  useEffect(() => {
    if (open && enabled) void refetch({ cancelRefetch: false })
  }, [open, enabled, refetch])
  if (!section || !section.visible) return null
  return (
    <section className="adm-expander" data-key={DEPLOY_CHECK_NAME} data-open={open || undefined}>
      <button type="button" className="adm-expander-head" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Icon name={section.icon} />
        <span>{section.title}</span>
        <Icon name={open ? 'expand_less' : 'expand_more'} className="adm-expander-chevron" />
      </button>
      {open ? (
        <div className="adm-expander-body">
          <LineCopy text={section.line} name={COPY_NAME} />
        </div>
      ) : null}
    </section>
  )
}
