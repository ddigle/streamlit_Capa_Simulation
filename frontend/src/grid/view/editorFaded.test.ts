// Purpose: st.data_editor 짝 작은 편집표(가용설비 기존 보유대수 · 비가동 일정 · Admin 줄 편집 표 · Space 층 목록 · Preference · HOME 설정 월별 표)의 고칠 수 없는 칸 글이 모두 glide 「faded」(글자색 60%) 한 꼴인지 본다.
// 지금 앱은 이 표들이 모두 st.data_editor 이고 disabled 칸을 glide 가 60% 로 그린다(Preference 장면 화소 114,115,117 = 글자색 60% · 페이지 바탕 40%).
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const repoRoot = here.slice(0, here.lastIndexOf('/frontend/src/grid/view/'))
const read = (path: string): string => fs.readFileSync(`${repoRoot}/${path}`, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')

/** 선택자 하나의 선언 하나(뒤 규칙이 앞을 덮음). */
function decl(css: string, selector: string, name: string): string | undefined {
  let out: string | undefined
  for (const match of css.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
    if (!(match[1] ?? '').split(',').map((part) => part.trim()).includes(selector)) continue
    for (const line of (match[2] ?? '').split(';')) {
      const at = line.indexOf(':')
      if (at >= 0 && line.slice(0, at).trim() === name) out = line.slice(at + 1).trim()
    }
  }
  return out
}

const FADED = /^color-mix\(in srgb, var\(--(capa-text|st-text-color)\) 60%, transparent\)$/

describe('st.data_editor 짝 작은 편집표 — 고칠 수 없는 칸 글은 glide faded(60%)', () => {
  it.each([
    ['frontend/src/screens/admin_area/admin.css', '.adm-editor tbody td[data-locked]', 'src/capa_simulation/components/display_order_management.py'],
    ['frontend/src/screens/space_status/space_status.css', '.st-widgets .st-data-editor td[data-locked]', 'src/capa_simulation/components/space_floor_list.py'],
    ['frontend/src/screens/available_equipment_status/tables.css', '.eq-dt-table td[data-locked]', 'src/capa_simulation/components/equipment_data_workspace.py'],
    ['frontend/src/screens/available_equipment_status/master.css', '.eqm-small-table .eq-grid-table td[data-locked]', 'src/capa_simulation/components/equipment_data_workspace.py'],
    ['frontend/src/grid/view/grid.css', '.cg-root.is-editor-look .cg-cell.cg-key', 'src/capa_simulation/components/manual_downtime_tab.py'],
  ])('%s %s', (css, selector, current) => {
    expect(decl(read(css), selector, 'color')).toMatch(FADED)
    // 지금 앱 짝은 st.data_editor 다.
    expect(read(current)).toMatch(/st\.data_editor\(/)
  })
})
