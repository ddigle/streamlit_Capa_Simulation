// Purpose: 시험 — 실행 관리 칸 제목(VOC 새 글 제목은 팝업 제목)과 필요 단축 일정 블록 사이 · 누적 진척 상자 안 여백이 지금 st.markdown 제목 · Streamlit 칸 사이 · st.container(border) 잰 값이다(12차 반박 B2).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))
const read = (path: string) => fs.readFileSync(`${src}/${path}`, 'utf8')

function rule(css: string, selector: string): Record<string, string> {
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

describe('첫 블록 자리 — 두 앱 장면 w12-fx12-1 r7(제목 글 124.5 · 다음 칸 156.7 · 「주차별」 단추 117 두 앱 같음)', () => {
  it('실행 관리 칸 제목은 지금 #### 제목 — 위 안쪽 0.5rem · 줄 높이 1.2(아래 안쪽 1rem 은 칸 사이 상쇄로 없음)', () => {
    for (const [file, selector] of [['screens/execution_management/execution.css', '.capa-execution .st-heading']] as const) {
      const css = rule(read(file), selector)
      expect([selector, css['padding-top'], css['line-height']]).toEqual([selector, '0.5rem', '1.2'])
    }
  })

  it('VOC 「새 글 쓰기」 는 본문 칸 제목이 아니라 팝업 제목이다(D3-Q5 줄 4 — 본문 위 칸 제목 규칙을 걷음 · 팝업은 머리 띠 「VOC」 — MB-VOC 나)', () => {
    expect(rule(read('screens/voc/voc.css'), '.capa-voc .st-heading')).toEqual({})
    const voc = read('screens/voc/index.tsx')
    expect(voc).not.toContain('<Heading')
    expect(voc).not.toContain('<Dialog')
    expect(read('screens/voc/postDialog.tsx')).toMatch(/<Dialog look="stl" size="md" title=\{texts\.new_post \?\? ''\}/)
  })

  it('필요 단축 일정 블록 사이는 Streamlit 칸 사이 1rem, 누적 진척 상자는 테 1 + 안 여백 calc(1rem - 1px)', () => {
    const css = read('screens/required_shortening/shortening.css')
    expect(rule(css, '.shk-screen')['gap']).toBe('var(--capa-block-gap)')
    expect(rule(css, '.shk-cum-box')['padding']).toBe('calc(1rem - 1px)')
  })
})
