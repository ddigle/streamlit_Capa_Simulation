// Purpose: 시험 — 읽기 표 꼴 값(머리 32px · 도구 막대 상자 · 단추 · 칸 판 · 머리 풍선 줄 높이 · 표 앞 띄움 거리)이 지금 st.dataframe 잰 값 그대로다(10차 tables — 두 앱 머리 없는 Chrome).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const src = here.slice(0, here.lastIndexOf('/ui/'))
const read = (path: string) => fs.readFileSync(`${src}/${path}`, 'utf8')
const SCREENS = read('styles/screens.css')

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

describe('읽기 표 꼴 — 지금 st.dataframe 잰 값', () => {
  it('머리 줄 32px(칸 선 포함) · 줄 31px(칸 설정 줄 높이는 --capa-table-row)', () => {
    expect(rule(SCREENS, '.capa-table thead th').height).toBe('32px')
    expect(rule(SCREENS, '.capa-table tbody td').height).toBe('var(--capa-table-row, 31px)')
    expect(read('ui/DataTable.tsx')).toContain('const HEADER_PX = 32')
  })

  it('도구 막대 — 표 위 3.5px 에 26.6px 상자(안쪽 0.25rem · 테두리 없음 · 단추 바탕 · 그림자), 단추 1.4rem · 아이콘 0.9rem', () => {
    const tools = rule(SCREENS, '.capa-table-tools')
    expect([tools.top, tools.padding, tools.border, tools.background, tools['box-shadow']]).toEqual([
      'calc(-1.9rem - 0.25rem)',
      '0.25rem',
      '0',
      'var(--st-button-background-color)',
      '1px 2px 8px var(--capa-table-tools-shadow)',
    ])
    const tool = rule(SCREENS, '.capa-tool')
    expect([tool.width, tool.height, tool.padding, tool['border-radius']]).toEqual(['1.4rem', '1.4rem', '0.25rem', 'var(--st-base-radius)'])
    expect(rule(SCREENS, '.capa-tool .capa-icon')['font-size']).toBe('0.9rem')
  })

  it('칸 판 — 앱 바탕 · 폭은 글만큼 · 목록 높이 끝 18.75rem · 줄 0.25rem 0.75rem · 체크 상자 1rem', () => {
    const menu = rule(SCREENS, '.capa-table-pick-menu')
    expect([menu.position, menu.width, menu.background, menu['line-height']]).toEqual(['fixed', 'max-content', 'var(--st-background-color)', '1.6'])
    expect(rule(SCREENS, '.capa-table-pick-list')['max-height']).toBe('18.75rem')
    expect(rule(SCREENS, '.capa-table-pick-row').padding).toBe('0.25rem 0.75rem')
    const box = rule(SCREENS, '.capa-table-pick-box')
    expect([box.width, box.height, box['margin-top']]).toEqual(['1rem', '1rem', '0.15625rem'])
  })

  it('칸 머리 풍선 글 줄 높이 1rem(지금 상자 24.5px)', () => {
    expect(rule(SCREENS, '.capa-tip.capa-table-head-tip')['line-height']).toBe('1rem')
    expect(rule(SCREENS, '.capa-tip.capa-table-head-tip .capa-markdown')['line-height']).toBe('1rem')
  })

  it('표 앞 띄움 — 위 칸 아래 → 표 위가 지금 거리(52 · 28.1px)가 되게 자리마다 둘레 칸 사이를 뺀 값', () => {
    expect(rule(read('screens/calculation_result/calc.css'), '.calc-list-tools').margin).toBe('0 0 52px')
    expect(rule(read('screens/required_shortening/shortening.css'), '.qcalc-clearance').height).toBe('28px')
    expect(read('screens/required_shortening/index.tsx')).toContain('<div className="capa-table-room" aria-hidden="true" style={{ height: 32 }} />')
    expect(read('screens/scenario_management/CheckPanel.tsx')).toContain('const PREVIEW_CLEARANCE_PX = { group: 16, rules: 20 } as const')
  })

  it('펼침 첫 요소 표 — 펼침 한 벌 몸 위(가름줄 1 + 안쪽 14)에 더해 머리 아래 → 표 위 53px(공정 상세 38 · 표준 목표 8 + 표 위 30)', () => {
    const pcd = read('screens/process_capa_detail/process_capa_detail.css')
    const stc = read('screens/standard_target_capa/standard_target.css')
    expect(rule(pcd, '.pcd-routes:first-child')['margin-top']).toBe('38px')
    expect(rule(stc, '.stc-expander-body .capa-table')['margin-top']).toBe('30px')
    expect(read('screens/standard_target_capa/views.tsx')).toContain('<div className="capa-table-room" aria-hidden="true" style={{ height: 8 }} />')
    // 몸 안쪽은 펼침 한 벌만 준다 — 화면 몸 규칙이 안쪽을 따로 적으면(구체도가 낮아 지는 값) 띄움 셈이 다시 어긋난다.
    expect(rule(pcd, '.pcd-expander-body')['padding']).toBeUndefined()
    expect(rule(stc, '.stc-expander-body')['padding']).toBeUndefined()
  })
})
