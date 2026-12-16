// Purpose: 알림창 글 · Alarm 줄 글이 좁은 창에서도 띄어쓰기에서만 꺾이고(낱말 가운데서 꺾지 않음) 띄어쓰기 없는 긴 글만 접히는지 서식 소스를 지킨다.
import { describe, expect, it } from 'vitest'

// 저장소 파일은 node fs 로 읽는다(시험에서만 — 이 파일 경로에서 이 폴더를 센다).
const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/shell.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

/** 선택자 하나가 머리인 규칙들의 선언(뒤 규칙이 앞을 덮음). */
function rule(selector: string): Record<string, string> {
  const out: Record<string, string> = {}
  for (const match of CSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const heads = (match[1] ?? '').split(',').map((part) => part.replace(/\s+/g, ' ').trim())
    if (!heads.includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

describe('알림 글의 줄바꿈', () => {
  it.each(['.capa-toast', '.capa-alarm-tx'])('%s — 띄어쓰기에서만 꺾고, 띄어쓰기 없는 긴 글만 접는다', (selector) => {
    const declared = rule(selector)
    expect(declared['word-break']).toBe('keep-all')
    expect(declared['overflow-wrap']).toBe('anywhere')
  })
})
