// Purpose: st.data_editor 짝 작은 편집표의 고칠 수 없는 칸 글이 glide 꼴인지 본다 — 칸만 잠긴 갈래(disabled=[칸])는 「faded」(글자색 60%), 표 전체가 잠긴 갈래(disabled=True) · 칸 설정으로 잠근 칸(column_config disabled=True)은 보통 글.
// 지금 앱 화소: Preference 분류 칸(칸만 잠김) 114,115,117 = 글자색 60% · 페이지 바탕 40%, 열람 등급 기존 보유대수(표 전체 잠김) 칸 글 24,24,27,
// Admin 라인 그룹 「공정」 칸(SelectboxColumn disabled=True) 글 24,24,27(10차 w10-grid-local small_pair).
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

describe('st.data_editor 짝 작은 편집표 — 칸만 잠긴 갈래는 glide faded(60%), 표 전체 잠김은 보통 글', () => {
  it.each([
    ['frontend/src/screens/space_status/space_status.css', '.st-widgets .st-data-editor td[data-locked]', 'src/capa_simulation/components/space_floor_list.py'],
    ['frontend/src/grid/view/grid.css', '.cg-root.is-editor-partial .cg-cell.cg-key', 'src/capa_simulation/components/manual_downtime_tab.py'],
    // 로컬 편집 꾸러미 흐린 칸(고정 칸 pinned · disabled=[칸] 갈래 — 비가동 일정 · 기존 보유대수 고정 칸, 낡은 세션 비가동 칸).
    ['frontend/src/grid/view/grid.css', '.cg-root.is-editor-look .cg-cell.is-faded', 'src/capa_simulation/components/equipment_data_workspace.py'],
  ])('칸만 잠김 — %s %s', (css, selector, current) => {
    expect(decl(read(css), selector, 'color')).toMatch(FADED)
    expect(read(current)).toMatch(/st\.data_editor\(/)
  })

  it('표 전체 잠김 · disabled=True 칸은 보통 글 — 작은 편집표 넷(로컬 편집 꾸러미)은 흐린 칸 표지(is-faded)를 단 칸만 흐린다', () => {
    // 잠긴 칸(lockedCols) 칠은 따로 없다 — 흐림은 fadedCols 가 고른 칸만(EditGrid GridRow).
    expect(read('frontend/src/grid/view/EditGrid.tsx')).toMatch(/store\.shell\.fadedCols\?\.\[vc\]\) className \+= ' is-faded'/)
    expect(read('frontend/src/grid/view/grid.css')).not.toMatch(/\.cg-cell\.is-locked/)
  })

  it('Admin 라인 그룹의 잠긴 「공정」 칸은 지금 칸 설정 disabled=True 다 — 흐리지 않는 갈래', () => {
    expect(read('src/capa_simulation/components/process_group_editor.py')).toMatch(/SelectboxColumn\(\s*"공정",[\s\S]*?disabled=True,/)
  })

  it('Space 층 목록의 잠긴 칸은 지금 disabled 목록(동 · 층 · 대수 셋)이다 — 칸만 잠긴 갈래', () => {
    expect(read('src/capa_simulation/components/space_floor_list.py')).toMatch(/disabled=\["동", "층", _UNITS_COLUMN, "배치대수", "미배치대수"\]/)
  })
})
