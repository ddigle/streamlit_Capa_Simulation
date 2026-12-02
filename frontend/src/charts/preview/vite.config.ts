// Purpose: 그림 바닥 견본 화면을 앱 묶음과 따로 짓는 vite 설정(개발용).
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// 그림 바닥 견본 화면 빌드(개발용 — 앱 묶음과 따로). frontend 에서: npx vite build --config src/charts/preview/vite.config.ts
// 결과물은 frontend/release/charts-preview(커밋 밖). 이름표(manifest)로 엔진 묶음이 늦게 받는 조각인지 본다.
export default defineConfig({
  root: 'src/charts/preview',
  base: '/',
  plugins: [react()],
  build: {
    outDir: '../../../release/charts-preview',
    emptyOutDir: true,
    manifest: true,
    sourcemap: false,
  },
})
