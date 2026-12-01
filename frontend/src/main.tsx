// 진입 — 쿼리 클라이언트 · 바깥 틀을 세운다. 색 · 글꼴 · 간격은 파이썬 토큰에서 뽑은 CSS 변수만 쓴다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './tokens/gen/tokens.css'
import './styles/fonts.css'
import './styles/shell.css'
import './styles/screens.css'
import { AppShell } from './shell/AppShell.tsx'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
})

const root = document.getElementById('root')
if (root) {
  createRoot(root).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <AppShell />
      </QueryClientProvider>
    </StrictMode>,
  )
}
