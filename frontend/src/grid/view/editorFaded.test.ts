// Purpose: st.data_editor 짝 작은 편집표의 고칠 수 없는 칸 꼴을 본다 — 흐린 칸(fadedCols)은 glide 「faded」(글자색 60%), 칸만 잠긴 갈래의 분류 칸 · 잠긴 값 칸은 개편 꼴 한 벌(grid-30 lock-cell-look (가) — 칠 · 흐린 글 · 못 누름), 표 전체가 잠긴 갈래는 보통 글.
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

describe('st.data_editor 짝 작은 편집표 — 흐린 칸은 glide faded(60%), 잠긴 칸은 개편 꼴 한 벌(grid-30), 표 전체 잠김은 보통 글', () => {
  it.each([
    // 로컬 편집 꾸러미 흐린 칸(고정 칸 pinned · disabled=[칸] 갈래 — 비가동 일정 · 기존 보유대수 고정 칸, 낡은 세션 비가동 칸).
    ['frontend/src/grid/view/grid.css', '.cg-root.is-editor-look .cg-cell.is-faded', 'src/capa_simulation/components/equipment_data_workspace.py'],
  ])('흐린 칸 — %s %s', (css, selector, current) => {
    expect(decl(read(css), selector, 'color')).toMatch(FADED)
    expect(read(current)).toMatch(/st\.data_editor\(/)
  })

  // grid-30 lock-cell-look (가)가 뒤집은 지금 단언 둘 — Space 층 목록 잠긴 칸 · editorLook 칸만 잠김 갈래 분류 칸은 60% 흐림 대신 개편 꼴.
  it('칸만 잠김 — Space 층 목록 잠긴 칸은 칠 + 흐린 글 + 못 누름, editorLook 분류 칸은 칠 + 보통 글(60% 걷음)', () => {
    const space = read('frontend/src/screens/space_status/space_status.css')
    expect(decl(space, '.st-widgets .st-data-editor td[data-locked]', 'background-color')).toBe('var(--capa-grid-lock-fill)')
    expect(decl(space, '.st-widgets .st-data-editor td[data-locked]', 'color')).toBe('var(--capa-text-muted)')
    expect(decl(space, '.st-widgets .st-data-editor td[data-locked]', 'cursor')).toBe('not-allowed')
    const grid = read('frontend/src/grid/view/grid.css')
    expect(decl(grid, '.cg-root.is-editor-partial .cg-cell.cg-key', 'color')).toBeUndefined()
    expect(decl(grid, '.cg-root.is-editor-look:not(.is-readonly) .cg-cell.cg-key', 'background-color')).toBe('var(--capa-grid-lock-fill)')
    expect(read('src/capa_simulation/components/space_floor_list.py')).toMatch(/st\.data_editor\(/)
    expect(read('src/capa_simulation/components/manual_downtime_tab.py')).toMatch(/st\.data_editor\(/)
  })

  it('표 전체 잠김은 지금 꼴(보통 글 · 칠 없음) — 흐림은 흐린 칸 표지(is-faded)를 단 칸만, 잠긴 값 칸(is-locked) 꼴은 표 전체 잠김 표지에서 걷힌다', () => {
    expect(read('frontend/src/grid/view/EditGrid.tsx')).toMatch(/store\.shell\.fadedCols\?\.\[vc\]\) className \+= ' is-faded'/)
    // grid-30 이 뒤집음 — 잠긴 값 칸 규칙이 선다(표 전체 잠김 whole · readonly 밖).
    expect(read('frontend/src/grid/view/EditGrid.tsx')).toMatch(/cellLocked\(store\.shell, src, vc\)\) className \+= ' is-locked'/)
    expect(read('frontend/src/grid/view/grid.css')).toMatch(/\.cg-root:not\(\.is-readonly\) \.cg-cell\.is-locked/)
  })

  it('Admin 라인 그룹의 잠긴 「공정」 칸은 지금 칸 설정 disabled=True 다 — 흐리지 않는 갈래', () => {
    expect(read('src/capa_simulation/components/process_group_editor.py')).toMatch(/SelectboxColumn\(\s*"공정",[\s\S]*?disabled=True,/)
  })

  it('Space 층 목록의 잠긴 칸은 지금 disabled 목록(동 · 층 · 대수 셋)이다 — 칸만 잠긴 갈래', () => {
    expect(read('src/capa_simulation/components/space_floor_list.py')).toMatch(/disabled=\["동", "층", _UNITS_COLUMN, "배치대수", "미배치대수"\]/)
  })
})
