// 편집 표 시제품 따로 빌드 — 결과물은 저장소 밖(GRID_DEMO_OUT, 없으면 이 폴더 옆 임시 자리 금지 — 꼭 준다).
// 실행: cd frontend && GRID_DEMO_OUT=<저장소 밖 폴더> npmw exec vite build -- --config src/grid/demo/vite.demo.mjs
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

const out = globalThis.process?.env?.GRID_DEMO_OUT
if (!out) throw new Error('GRID_DEMO_OUT 을 저장소 밖 폴더로 줍니다')

export default defineConfig({
  root: fileURLToPath(new URL('.', import.meta.url)),
  base: '/',
  plugins: [react()],
  build: { outDir: out, emptyOutDir: true, sourcemap: false },
})
