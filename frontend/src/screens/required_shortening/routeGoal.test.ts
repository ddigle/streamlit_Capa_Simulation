// Purpose: 누적 진척 띠 경로 글 — 「첫 기록」 은 목표 글 곁에 다 들 때만 서고 모자라면 통째로 숨으며(말줄임 없음 — 11-20 결정 · Guide), 최종 목표 글은 줄지 않는다(경로 칸 224 에서 목표 주차가 잘리던 결함 — 검토 R2).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs
  .readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/shortening.css`, 'utf8')
  .replace(/\/\*[\s\S]*?\*\//g, '')

/** 선택자의 선언 이름 → 값(@ 묶음 밖 · 안 모두). */
function rule(selector: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const match of CSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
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
  it('경로 글은 한 줄 높이 칸 — 목표 글을 먼저 놓고 줄을 넘기므로 다 들지 못한 「첫 기록」 은 둘째 줄로 넘어가 잘려 숨는다', () => {
    expect(rule('.shk-cum-route-text')).toMatchObject({
      display: 'flex',
      'flex-flow': 'row-reverse wrap',
      'justify-content': 'flex-end',
      'line-height': '1.45',
      height: '1lh',
      overflow: 'hidden',
      'white-space': 'nowrap',
    })
    // lh 를 모르는 브라우저는 1lh 선언을 버린다 — 바로 앞 같은 높이(줄 높이 1.45 × 글 12px)가 남아 칸이 한 줄로 선다.
    expect(CSS).toMatch(/\.shk-cum-route-text\s*\{[^}]*line-height:\s*1\.45;\s*height:\s*1\.45em;\s*height:\s*1lh;[^}]*font-size:\s*12px;/)
  })

  it('「첫 기록」 은 줄지 않고(말줄임 없음) 목표 글 뒤 차례로 놓인다 — 보이는 차례는 왼쪽', () => {
    const from = rule('.shk-cum-route-from')
    expect(from).toMatchObject({ order: '1', flex: 'none' })
    expect(from).not.toHaveProperty('text-overflow')
    expect(from).not.toHaveProperty('display')
  })

  it('목표 글은 줄지 않고 경로 칸보다 넓을 때만 칸 폭에서 말줄임', () => {
    expect(rule('.shk-cum-route-goal')).toMatchObject({ flex: 'none', 'max-width': '100%', overflow: 'hidden', 'text-overflow': 'ellipsis' })
  })

  it('폭 문턱(@container)으로 숨기던 옛 규칙은 없다 — 글 길이가 달라도 같은 규칙', () => {
    expect(CSS).not.toMatch(/@container[^{]*\{\s*\.shk-cum-route-from/)
  })
})
