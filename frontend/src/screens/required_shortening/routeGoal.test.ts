// Purpose: 누적 진척 띠 경로 글 — 「첫 기록」 만 줄다 숨고 최종 목표 글은 줄지 않는다(경로 칸 224 에서 목표 주차가 잘리던 결함 — 검토 R2).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs
  .readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/shortening.css`, 'utf8')
  .replace(/\/\*[\s\S]*?\*\//g, '')

const NARROW = '@container (max-width: 220px)'

/** 선택자의 선언 이름 → 값 — 좁은 경로 칸(@container 220) 안 규칙은 narrow 로, 밖은 그 묶음을 뺀 글에서. */
function rule(selector: string, narrow = false): Record<string, string> {
  const at = CSS.indexOf(NARROW)
  const end = CSS.indexOf('}\n}', at) + 3
  const text = narrow ? CSS.slice(at + NARROW.length, end) : CSS.slice(0, at) + CSS.slice(end)
  const out: Record<string, string> = {}
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const head = (match[1] ?? '').replace(/^\s*\{/, '').trim()
    if (!head.split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const colon = line.indexOf(':')
      if (colon >= 0) out[line.slice(0, colon).trim()] = line.slice(colon + 1).trim()
    }
  }
  return out
}

describe('누적 진척 띠 경로 글', () => {
  it('목표 글은 줄지 않고(칸보다 넓을 때만 칸 폭에서 말줄임), 모자란 폭은 「첫 기록」 이 먹는다', () => {
    expect(rule('.shk-cum-route-goal')).toMatchObject({ flex: 'none', 'max-width': '100%', overflow: 'hidden', 'text-overflow': 'ellipsis' })
    expect(rule('.shk-cum-route-from')).toMatchObject({ flex: '0 1000 auto', 'min-width': '0' })
    expect(rule('.shk-cum-route-from', true)).toEqual({ display: 'none' })
  })
})
