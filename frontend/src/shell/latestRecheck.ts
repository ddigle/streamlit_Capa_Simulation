// Purpose: 「최신 rN 있음」 확인 주체 — 올라와 있는 시나리오에 남이 새 리비전을 저장했는가를 껍데기 상태(GET /shell/status 의 newer_revision_no — 사이드바 시나리오 줄 배지 · 머리 띠)가 30초에 한 번 다시 본다.
// 지금 앱은 `app.py` 가 회차마다
// `check_active_scenario_latest` 로 마지막 확인에서 `LATEST_RECHECK_SECONDS`(30초)가 지났을 때만 저장소를 보므로 사람의 조작이
// 있어야 확인이 돈다 — 새 앱도 같은 꼴로 누름 · 키 입력이 들어온 때 마지막 받은 지 30초가 지났으면 다시 받는다(비어 있는
// 시간의 시계 확인은 하지 않는다 — 자동 요청이 통합인증 유휴 끝맺음을 미루지 않게, sso_refresh 와 같은 뜻). 이 값은 배지 몫일
// 뿐 저장의 「본 최신」(나중 저장 거절 대조 — 서버 편집본이 연 때 적음)에는 쓰지 않는다. 같은 답의 바깥 틀 알림(shell/alerts —
// 개발자 상태 · 로그인 최대 시간)도 이 손길 확인으로만 다시 받는다 — 지금 앱도 그 알림을 회차마다 짓고 시계 회차가 없다(주기 물음을 두지 않음).
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import { RECHECK_MS } from '../api/queries.ts'

export function useLatestRecheck(updatedAt: number, fetching: boolean): void {
  const queryClient = useQueryClient()
  const held = useRef({ updatedAt, fetching })
  useEffect(() => {
    held.current = { updatedAt, fetching }
  }, [updatedAt, fetching])
  useEffect(() => {
    const onInput = () => {
      const { updatedAt: at, fetching: busy } = held.current
      if (busy || at === 0 || Date.now() - at < RECHECK_MS) return
      void queryClient.invalidateQueries({ queryKey: ['shell', 'status'] })
    }
    window.addEventListener('pointerdown', onInput, { capture: true, passive: true })
    window.addEventListener('keydown', onInput, { capture: true, passive: true })
    return () => {
      window.removeEventListener('pointerdown', onInput, { capture: true })
      window.removeEventListener('keydown', onInput, { capture: true })
    }
  }, [queryClient])
}
