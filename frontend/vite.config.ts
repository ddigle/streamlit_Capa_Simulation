import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// 주소 접두 · 결과물 폴더 · 라이선스 전문 · 이름표는 여기 못박는다 — 명령 줄에서 바꾸면 결과물 지문이 바뀐다.
// 결과물 폴더 이름은 저장소 .gitignore 의 dist/ · build/ 를 피한다(어느 깊이에서나 걸린다).
export default defineConfig({
  base: '/',
  plugins: [react()],
  build: {
    outDir: 'release',
    emptyOutDir: true,
    license: true,
    manifest: true,
    sourcemap: false,
  },
})
