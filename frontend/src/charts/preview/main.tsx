// Purpose: 그림 바닥 견본 화면(개발용) 따로 서는 입구 — 몸통은 PreviewApp.tsx(주소 인자는 그 머리말).
// 앱 묶음(frontend/index.html)에는
// 이 입구가 들지 않고, 몸통만 개발용 경로 /_dev/chart 의 늦게 받는 조각으로 든다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { PreviewApp } from './PreviewApp.tsx'

const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } })
const root = document.getElementById('root')
if (root) {
  createRoot(root).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <PreviewApp />
      </QueryClientProvider>
    </StrictMode>,
  )
}
