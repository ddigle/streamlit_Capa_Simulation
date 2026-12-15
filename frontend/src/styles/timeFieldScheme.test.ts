// Purpose: 시험 — 어두운 테마에서 시각 · 날짜 칸의 시계 · 달력 그림(브라우저가 그림)이 어두운 꼴로 서는 공용 규칙이 한 곳에 있다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as {
  readFileSync(path: string, encoding: 'utf8'): string
  readdirSync(path: string, options: { recursive: true }): string[]
}
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/styles/'))

describe('시각 · 날짜 칸 어두운 꼴', () => {
  it('늘 실리는 바깥 틀 CSS 하나가 맡는다 — 화면 CSS 에 따로 적지 않는다', () => {
    const css = fs.readFileSync(`${src}/styles/shell.css`, 'utf8')
    expect(css).toMatch(/:root\[data-theme='dark'\] input:is\(\[type='time'\], \[type='date'\]\) \{\s*color-scheme: dark;\s*\}/)
    const others = fs
      .readdirSync(src, { recursive: true })
      .map((name) => String(name).replace(/\\/g, '/'))
      .filter((name) => name.startsWith('screens/') && name.endsWith('.css') && /color-scheme:/.test(fs.readFileSync(`${src}/${name}`, 'utf8')))
    expect(others).toEqual([])
  })
})
