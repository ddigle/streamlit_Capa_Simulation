// Purpose: 시험 — 공정 Capa 상세 표 도구 줄은 한 줄(D3-Q5 줄 1 다 · UI-LAY-11): 「구획」 글 줄 대신 칩 무리 이름(읽기 도구), 칸 사이 10px · ⓘ 4px · 고르기 단추 안 여백 10px, 내려받기는 줄 오른쪽 끝(남은 폭을 먹지 않음), 좁은 창에서만 다음 줄(줄 사이 8px).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const dir = here.slice(0, here.lastIndexOf('/'))
const css = fs.readFileSync(`${dir}/process_capa_detail.css`, 'utf8')
const INDEX = fs.readFileSync(`${dir}/index.tsx`, 'utf8')

/** 같은 고르개의 규칙을 모두 합친다(뒤 규칙이 앞을 덮는다 — 파일 차례). */
function rule(selector: string): Record<string, string> {
  const text = css.replace(/\/\*[\s\S]*?\*\//g, '')
  const out: Record<string, string> = {}
  for (const match of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0) out[line.slice(0, at).trim()] = line.slice(at + 1).trim()
    }
  }
  return out
}

describe('표 도구 줄 — 한 줄', () => {
  it('내려받기는 줄 오른쪽 끝 — 남은 폭을 먹지 않고 오른쪽으로 밀린다', () => {
    const cell = rule('.pcd-tools .pcd-downloads')
    expect(cell.flex).toBe('0 0 auto')
    expect(cell['margin-left']).toBe('auto')
  })

  it('칸 사이 10px · 넘친 줄 사이 8px · 고르기 · 칩 → ⓘ 4px · 고르기 단추 안 여백 좌우 10px(위아래 0 — 높이는 알약과 같은 작은 단추 높이)', () => {
    expect(rule('.pcd-tools')['column-gap']).toBe('10px')
    expect(rule('.pcd-tools')['row-gap']).toBe('8px')
    expect(rule('.pcd-tools .pcd-cell > .pcd-help')['margin-left']).toBe('0')
    expect(rule('.pcd-tools .pcd-cell').gap).toBe('4px')
    expect(rule('.pcd-tools .pcd-segment').padding).toBe('0 10px')
    expect(rule('.pcd-segment').height).toBe(rule('.pcd-pill').height)
    expect(rule('.pcd-tools .pcd-toggle').gap).toBe('7px')
  })

  it('「구획」 글 칸은 줄에 서지 않는다 — 칩 무리 이름(legend)이 뜻을 나른다', () => {
    const tools = INDEX.slice(INDEX.indexOf('function ToolRow'), INDEX.indexOf('export default function'))
    expect(tools).not.toContain('<span className="pcd-caption pcd-inline">{tools.sections.caption}</span>')
    expect(tools).toContain('label={tools.sections.caption}')
  })
})
