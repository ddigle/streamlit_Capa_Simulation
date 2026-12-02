// Purpose: 편집 표 시제품 따로 세우는 입구 — 앱 껍데기 없이 시연 · 머리 없는 브라우저 확인만 한다(vite.demo.mjs 로 빌드).
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '../../tokens/gen/tokens.css'
import './demo.css'
import { GridDemo } from './GridDemo.tsx'

const root = document.getElementById('root')
if (root) {
  createRoot(root).render(
    <StrictMode>
      <GridDemo />
    </StrictMode>,
  )
}
