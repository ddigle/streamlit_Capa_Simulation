// Purpose: Admin 왼쪽 목록 서식 소스를 지킨다 — 발의 「이 등급으로 보기」 몸은 단추 위로 열리고, 목록 높이는 잰 위 몫 변수(없으면 143px)를 쓴다.
import { describe, expect, it } from 'vitest'

// 저장소 파일은 node fs 로 읽는다(시험에서만 — 이 파일 경로에서 이 화면 폴더를 센다).
const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/admin.css`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

/** 선택자 하나가 든 규칙들의 선언(뒤 규칙이 앞을 덮음 · @media 안 규칙도 든다). `before` 를 주면 그 머리 글 앞까지만(좁은 창 @media 의
 *  덮어쓰기 앞 — 넓은 창 값). */
function rule(selector: string, before?: string): Record<string, string> {
  const source = before ? CSS.slice(0, CSS.indexOf(before)) : CSS
  const out: Record<string, string> = {}
  for (const match of source.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    const heads = (match[1] ?? '').split(',').map((part) => part.replace(/\s+/g, ' ').trim())
    if (!heads.includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

describe('Admin 왼쪽 목록 서식', () => {
  it('목록 발은 창 바닥에 붙어 있다 — 「이 등급으로 보기」 몸은 단추 위로 연다(아래로 열면 창 밖)', () => {
    const body = rule('.adm-list-foot-tools .adm-popover-body')
    expect(body.top).toBe('auto')
    expect(body.bottom).toMatch(/^calc\(100% \+ [0-9.]+rem\)$/)
  })

  it('목록 높이는 창 높이에서 잰 위 몫(--adm-list-offset)을 뺀다 — 재지 못하면 143px', () => {
    const wide = rule('.adm-list', '@media (max-width: 767.98px)')
    expect(wide.height).toBe('max(320px, calc(100vh - var(--adm-list-offset, 143px)))')
    expect(wide.position).toBe('sticky')
  })
})
