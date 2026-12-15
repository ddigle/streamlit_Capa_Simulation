// Purpose: 시험 — 「HOME 설정」 상자 꼴 값이 지금 앱 잰 값 그대로다(상자 · 폼 상자 안 여백 13px · 칸 사이 1rem · 탭 몸 위 1rem · 표 앞 띄움 24px · 폼 안 표 칸 아래 7.4px · 막대 자리 120px — 12차 a24 · c01).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/settings.css`, 'utf8')

function rule(selector: string): Record<string, string> {
  const text = CSS.replace(/\/\*[\s\S]*?\*\//g, '')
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

describe('「HOME 설정」 상자 꼴 — 지금 st.container(border) · st.form 잰 값', () => {
  it('상자 · 폼 상자는 테 1px · 안 여백 13px · 칸 사이 1rem(표 사이 228px — 선행 · 보정)', () => {
    for (const selector of ['.hs-box', '.hs-form']) {
      expect(rule(selector).padding).toBe('calc(1rem - 1px)')
      expect(rule(selector).gap).toBe('1rem')
    }
    expect(rule('.hs-form').border).toBe('1px solid var(--st-border-color)')
    expect(rule('.hs-tabpanel')['padding-top']).toBe('1rem')
    expect(rule('.hs-tabpanel').gap).toBe('1rem')
  })

  it('표 앞 띄움 24px(toolbar_clearance) · 폼 안 표 칸 아래 7.4px · 저장 줄 막대 자리 120px(toolbar_room_css)', () => {
    expect(rule('.hs-table-room').height).toBe('24px')
    expect(rule('.hs-form > .hs-grid')['padding-bottom']).toBe('7.4px')
    expect(rule('.hs-save-row[data-room]')['padding-right']).toBe('120px')
    expect(rule('.hs-heading:has(.hs-heading-caption)')['min-height']).toBe('23.6px')
    expect(rule('.hs-heading').gap).toBe('1rem')
    // 칸 높이는 보통 단추 높이 이름(틀 35 · iX 32 — 보드 NB-IX-HEIGHT 가) · 메모 · 폼 안 가로 줄 칸은 최소 8rem(지금 늘어나는 칸).
    expect(rule('.hs-input')['min-height']).toBe('var(--st-min-element-height)')
    expect(rule('.hs-note')['min-width']).toBe('min(8rem, 100%)')
    expect(rule('.hs-form > .hs-row > .hs-field')['min-width']).toBe('min(8rem, 100%)')
  })

  it('글 칸 · 고르기 상자 · 글 상자(.hs-input · .hs-select)는 바탕과 함께 글자색을 적는다 — 고르기 상자 · 글 상자는 글자색을 물려받지 않아 어두운 테마에서 검은 글이 된다(UI-ACC-05)', () => {
    for (const selector of ['.hs-input', '.hs-select']) {
      expect(rule(selector).background).toBe('var(--st-secondary-background-color)')
      expect(rule(selector).color).toBe('var(--capa-text)')
    }
  })

  it('프리셋 「공정」 고르기 칸(.hs-chip-add)은 같은 팝업 칸과 한 글꼴 · 한 크기다 — 고르기 상자는 글꼴을 물려받지 않아 적지 않으면 브라우저 기본 글꼴로 선다', () => {
    expect(rule('.hs-chip-add')['font-family']).toBe('inherit')
    expect(rule('.hs-chip-add')['font-size']).toBe(rule('.hs-select')['font-size'])
  })

  it('Past Data 「현재 n행 확인」 펼침 — 몸 안쪽은 펼침 한 벌만(표 상자 바깥 여백 없음), 몸 안 표 상자 높이 240(지금 st.dataframe(height=240))', () => {
    expect(rule('.hs-expander-body .hs-table-tall')['max-height']).toBe('240px')
    expect(rule('.hs-expander[data-open] .hs-table-scroll')).toEqual({})
    expect(rule('.hs-expander-body')['padding']).toBeUndefined()
  })
})
