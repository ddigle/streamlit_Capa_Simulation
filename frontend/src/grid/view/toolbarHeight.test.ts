// Purpose: 편집 그리드 표 도구 막대(찾기 칸 · 단추 · 그림 단추 · 전체 화면 창)의 높이는 작은 단추 이름(--capa-control-h-sm — 틀 28, iX 테마 층 24 · 보드 MA-NUM ② 가)을 읽는다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/grid/view/'))
const read = (path: string) => fs.readFileSync(`${src}/${path}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

describe('표 도구 막대 높이', () => {
  it('막대 칸은 작은 단추 이름을 읽고, 전체 화면 창도 그 이름을 칸 변수에 둔다 — 낱값 높이가 없다', () => {
    const css = read('grid/view/grid.css')
    const uses = [...css.matchAll(/var\(--cg-tb-height,\s*([^)]*\)?)\)/g)].map((match) => match[1]?.trim())
    expect(uses.length).toBeGreaterThanOrEqual(4)
    expect(new Set(uses)).toEqual(new Set(['var(--capa-control-h-sm)']))
    const declared = [...css.matchAll(/--cg-tb-height:\s*([^;]+);/g)].map((match) => match[1]?.trim())
    expect(declared).toEqual(['var(--capa-control-h-sm)'])
    expect(/--capa-control-h-sm:\s*([^;]+);/.exec(read('styles/shell.css'))?.[1]?.trim()).toBe('28px')
  })
})
