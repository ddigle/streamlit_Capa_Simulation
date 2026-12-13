// Purpose: Admin 「배포 확인」 — 창구 /admin/deploy-check 의 한 줄(`배포확인 …`)을 읽기 전용 칸과 「한 줄 복사」 로 그린다(지금
// deploy_check_panel 과 같은 줄 · 같은 보임). 보이지 않는 서버(개발 PC)는 목록 줄이 서지 않는다. 고를 때마다 다시 읽는다(index.tsx).
import { useQuery } from '@tanstack/react-query'
import { getJson } from '../../api/client.ts'
import { SCREEN } from './api.ts'
import { LineCopy } from './parts.tsx'

/** 창구 값 칸 이름 — 서버 start_check_view.DEPLOY_CHECK_BLOCK. */
export const DEPLOY_CHECK_BLOCK = `${SCREEN}/deploy_check`
/** 면 열쇠 — 지금 deploy_check.EXPANDER_KEY 와 같은 이름. */
export const DEPLOY_CHECK_NAME = 'admin_area_deploy_check'
const COPY_NAME = 'deploy_check'

export type DeployCheck = { visible: false } | { visible: true; icon: string; title: string; line: string }
type DeployCheckAnswer = { blocks: Record<string, DeployCheck> }

export const DEPLOY_CHECK_KEY = [SCREEN, 'deploy_check'] as const

export function useDeployCheck(enabled: boolean) {
  return useQuery({
    queryKey: DEPLOY_CHECK_KEY,
    queryFn: () => getJson<DeployCheckAnswer>('/admin/deploy-check'),
    staleTime: 30_000,
    enabled,
    retry: false,
  })
}

export function DeployCheckBody(props: { section: Extract<DeployCheck, { visible: true }> }) {
  return <LineCopy text={props.section.line} name={COPY_NAME} />
}
