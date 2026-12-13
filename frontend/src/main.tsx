// Purpose: 진입 — 쿼리 클라이언트 · 바깥 틀을 세운다.
// 색 · 글꼴 · 간격은 파이썬 토큰에서 뽑은 CSS 변수만 쓴다. 겉은 iX 테마 층(styles/skin-ix.css — 문서 뿌리 index.html 의 범위 표지)이 그 변수를 바탕 토큰에 잇는다.
// 주소가 /_dev/ 로 시작하면 바깥 틀 대신 개발용 시연 경로(화면 목록 밖 — dev/DevRoutes.tsx)를 세운다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './tokens/gen/tokens.css'
import './styles/fonts.css'
import './styles/shell.css'
import './styles/screens.css'
import './tokens/gen/kit-ix.css'
import './styles/skin-ix.css'
import { busyRetryDelay, retryBusy, settleTabMark } from './api/client.ts'
import { installWriteWatch } from './api/writeWatch.ts'
import { DevRoutes, isDevPath } from './dev/DevRoutes.tsx'
import { trimmedPath } from './router/router.ts'
import { AppShell } from './shell/AppShell.tsx'
import { watchDraftSource } from './state/draftSource.ts'
import { installResumeNote } from './state/resume.ts'

// 다시 받기는 무거운 계산 문의 바쁨 거절(503 busy)만 — 서버가 준 Retry-After 뒤 상한까지(api/client retryBusy). 그 밖 오류는 지금처럼 그대로 선다.
const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: retryBusy, retryDelay: busyRetryDelay, refetchOnWindowFocus: false } },
})
// 탭 편집본 표지(저장 전 적용 편집)가 바뀌면 계산 질의를 낡힌다 — 지금 앱처럼 HOME 등이 편집본으로 다시 계산한다.
watchDraftSource(queryClient)

// 이 탭의 리비전 · 조회기간을 탭 저장소에 적는다 — 새로고침 뒤 첫 상태가 서버 편집본으로 이어 쓸 때 조회기간 힌트(state/resume.ts).
installResumeNote()

// 창구 쓰기를 한 곳에서 센다 — 「이 탭의 변경」(변경 칩 · 탭 점 · 떠나기 확인)을 쓰기 뒤에만 다시 묻는다(api/writeWatch.ts).
installWriteWatch()

// 끝 빗금 주소(옛 즐겨찾기 `/static_capa/`)는 그리기 전에 빗금을 뗀다 — 화면 안 상대 주소가 빗금 밑으로 풀리지 않게(router.trimmedPath).
if (!isDevPath(window.location.pathname)) {
  const { pathname, search, hash } = window.location
  const trimmed = trimmedPath(pathname)
  if (trimmed !== pathname) window.history.replaceState(null, '', `${trimmed}${search}${hash}`)
}

const container = document.getElementById('root')
// 첫 요청 전에 탭 표지를 가른다(브라우저 「탭 복제」 가 sessionStorage 를 베껴 같은 편집본 열쇠를 쥐지 않게 — api/client.ts).
if (container) void settleTabMark().then(() => mount(container))

function mount(target: HTMLElement): void {
  createRoot(target).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        {isDevPath(window.location.pathname) ? <DevRoutes pathname={window.location.pathname} /> : <AppShell />}
      </QueryClientProvider>
    </StrictMode>,
  )
}
