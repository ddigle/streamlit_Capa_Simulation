/// <reference types="node" />
import react from '@vitejs/plugin-react'
import { appendFileSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { defineConfig, type Plugin } from 'vite'

const HERE = fileURLToPath(new URL('.', import.meta.url))
const ROOT = fileURLToPath(new URL('..', import.meta.url))

type Bundled = { path: string; name: string; license: string; notice: string; source?: string }

// 꾸러미가 아닌데 결과물에 드는 파일(글꼴)과 꾸러미 한 파일 안에 묶인 꾸러미(그림 엔진 plotly.min.js 가 묶은 것)의 고지
// 전문을 결과물 고지 파일 끝에 붙인다. Vite 의 build.license 는 npm 꾸러미만 모으고 엔진 조각의 법적 주석은 지운다. 목록은
// third-party/licenses.json 의 bundled_files(scripts/export_frontend_licenses.py 가 짓는다) — 같은 고지는 한 번만, 차례는
// 목록 그대로라 같은 입력이면 같은 바이트다.
function bundledNotices(): Plugin {
  return {
    name: 'capa-bundled-notices',
    apply: 'build',
    closeBundle() {
      const listing = JSON.parse(readFileSync(`${HERE}third-party/licenses.json`, 'utf8')) as { bundled_files: Bundled[] }
      const lines = ['', '# 꾸러미가 아닌 결과물 파일 · 꾸러미 한 파일 안에 묶인 꾸러미', '']
      const told = new Set<string>()
      for (const item of listing.bundled_files) {
        lines.push(`## ${item.name} — ${item.license}`, '', `파일: ${item.path}`, `출처: ${item.source ?? ''}`, '')
        if (told.has(item.notice)) {
          lines.push(`고지: 위 ${item.notice} 와 같다.`, '')
          continue
        }
        told.add(item.notice)
        lines.push('```', readFileSync(`${ROOT}${item.notice}`, 'utf8').trimEnd(), '```', '')
      }
      appendFileSync(`${HERE}release/.vite/license.md`, lines.join('\n'))
    },
  }
}

// 주소 접두 · 결과물 폴더 · 라이선스 전문 · 이름표는 여기 못박는다 — 명령 줄에서 바꾸면 결과물 지문이 바뀐다.
// 결과물 폴더 이름은 저장소 .gitignore 의 dist/ · build/ 를 피한다(어느 깊이에서나 걸린다).
export default defineConfig({
  base: '/',
  plugins: [react(), bundledNotices()],
  build: {
    outDir: 'release',
    emptyOutDir: true,
    license: true,
    manifest: true,
    sourcemap: false,
    // 둘째 입구 — 커뮤니티 화면이 같은 출처 iframe 으로 띄우는 게임 문서(/village.html).
    rolldownOptions: {
      input: { index: `${HERE}index.html`, village: `${HERE}village.html` },
    },
  },
})
