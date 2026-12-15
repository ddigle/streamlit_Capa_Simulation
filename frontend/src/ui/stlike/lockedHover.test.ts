// Purpose: 시험 — 까닭 풍선이 달려 aria-disabled 로 잠긴 지금 앱 꼴 단추(.stl-button)가 마우스를 올려도 겉이 바뀌지 않는지 본다(으뜸 단추의 올림 글 색은 칠한 바탕 몫이라 잠긴 흰 바탕에서 글이 사라진다).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')

describe('지금 앱 꼴 단추의 올림 겉', () => {
  it('누를 수 있는 단추에만 든다', () => {
    const css = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/stlike.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
    const hovers = [...css.matchAll(/([^{}]+)\{/g)].map((match) => (match[1] ?? '').trim()).filter((selector) => /^\.stl-button[a-z-]*:hover/.test(selector))
    expect(hovers).toHaveLength(3)
    for (const selector of hovers) expect(selector).toContain(":not(:disabled, [aria-disabled='true'])")
  })
})
