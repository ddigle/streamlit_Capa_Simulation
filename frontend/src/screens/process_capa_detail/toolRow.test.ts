// Purpose: 시험 — 공정 Capa 상세 표 도구 줄이 지금 st 가로 칸 줄 바꿈 규칙을 쓴다(내려받기 칸 flex 1 0 112px · 최소 max-content, 스위치 → 글 7px, 「분류」 칸 gap 14px — 지금 잰 문턱 1456 · 1682 · 1822).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const css = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/process_capa_detail.css`, 'utf8')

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

describe('표 도구 줄 — 지금 st 가로 칸 줄 바꿈', () => {
  it('내려받기 칸은 stretch 칸(flex 1 0 112px · 최소 max-content) — 남은 폭 112px 아래면 칸째 다음 줄, 서면 남은 폭을 채워 단추를 오른쪽 끝에', () => {
    const cell = rule('.pcd-tools .pcd-downloads')
    expect(cell.flex).toBe('1 0 112px')
    expect(cell['min-width']).toBe('max-content')
    expect(cell['justify-content']).toBe('flex-end')
    expect(cell['margin-left']).toBe('0')
  })

  it('줄 칸 사이 28px(gap medium) · 스위치 → 글 7px · 「분류」 캡션 → 고르기 14px(gap small)', () => {
    expect(rule('.pcd-tools')['column-gap']).toBe('28px')
    expect(rule('.pcd-tools .pcd-toggle').gap).toBe('7px')
    expect(rule(".pcd-tools [data-key='process_detail_split_row']").gap).toBe('14px')
  })
})
