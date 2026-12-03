// Purpose: 다시 읽는 동안 흐림 표지 — 앞 답이 있는 다시 받기에만 서고, 꼴(0.3초 뒤 0.33 · 풀리면 곧바로 · 겹쳐도 한 번)은 지금 앱 값 그대로다.
import { describe, expect, it } from 'vitest'
import { staleMark } from './stale.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))

/** 주석을 걷은 screens.css 에서 선택자 그대로인 규칙 하나의 본문. */
function rule(selector: string): string {
  const text = fs.readFileSync(`${src}/styles/screens.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if ((match[1] ?? '').trim() === selector) return (match[2] ?? '').replace(/\s+/g, ' ').trim()
  }
  return ''
}

describe('다시 읽는 동안 흐림 표지', () => {
  it('앞 답이 있는 채로 다시 받는 동안만 선다(처음 읽기 · 다 받은 뒤는 없음)', () => {
    expect(staleMark({ isFetching: true, data: { blocks: {} } })).toBe('true')
    expect(staleMark({ isFetching: true, data: undefined })).toBeUndefined()
    expect(staleMark({ isFetching: false, data: { blocks: {} } })).toBeUndefined()
  })

  it('여러 질의 가운데 하나라도 다시 받으면 선다', () => {
    expect(staleMark({ isFetching: false, data: 1 }, { isFetching: true, data: 2 })).toBe('true')
    expect(staleMark({ isFetching: false, data: 1 }, { isFetching: true })).toBeUndefined()
  })

  it('꼴은 지금 앱 그대로 — 0.3초 뒤 곧바로 0.33, 표지가 떨어지면 곧바로 돌아오고 겹친 표지는 한 번만 흐린다', () => {
    expect(rule("[data-stale='true']")).toBe('animation: capa-stale-dim 0s linear 0.3s forwards;')
    expect(rule('to')).toBe('opacity: 0.33;')
    // 겹친 칸은 애니메이션 값을 !important 로 덮는다 — 시계를 다시 세우지 않아 바깥이 먼저 풀려도 깜빡이지 않는다.
    expect(rule("[data-stale='true'] [data-stale='true']")).toBe('opacity: 1 !important;')
  })
})
