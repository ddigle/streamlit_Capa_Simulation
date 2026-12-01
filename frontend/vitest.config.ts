import { defineConfig, mergeConfig } from 'vitest/config'
import viteConfig from './vite.config.ts'

// 부품 시험은 happy-dom 위에서 돈다(jsdom 31 은 이 PC 의 Node 22.22.1 범위 밖 — frontend 설계 14-1).
export default mergeConfig(
  viteConfig,
  defineConfig({
    test: {
      environment: 'happy-dom',
      include: ['src/**/*.test.{ts,tsx}'],
    },
  }),
)
