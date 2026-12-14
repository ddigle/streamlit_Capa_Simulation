// Purpose: 시험 — Admin Proc Rename · 표시순서 틀이 지금 앱 잰 값 그대로다(폼 상자 13px · 저장 줄 막대 자리 120 / 20rem + 120 · CSV · Excel 칸 차례와 자리 · 범위 고르기 240 · 칸 높이 35(단추와 한 이름) · 팝오버 몸 280 · 넓은 팝오버는 사이드바 폭 이름에서 뺌 — 12차 a25 · a26 · c03 · c04 · b77 · b85) · 좁은 작업 면 단추 글은 이름의 한 토막만 걷는다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import type { Blocks } from '../../api/types.ts'
import { DisplayOrderTab, ProcessRenameTab } from './tabs.tsx'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const CSS = fs.readFileSync(`${here.slice(0, here.lastIndexOf('/'))}/admin.css`, 'utf8')

/** 선택자 하나가 든 규칙들의 선언 — `source` 를 주면 그 글 안만(좁은 작업 면 @container 앞 = 넓은 꼴 값). */
function rule(selector: string, source: string = CSS): Record<string, string> {
  const text = source.replace(/\/\*[\s\S]*?\*\//g, '')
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

const PASTE = { title: 'Excel 붙여넣기', text_label: '붙여넣기', apply: '적용', opening: '열림', confirm: '확인' }
const BLOCKS: Blocks = {
  'admin_area/process_rename.heading': { title: '직접 편집', caption: '공용 버전 v1', version: 1, mark: null, available: null, csv: 'P.csv', save: '공용 공정 표시명 저장', placeholder: '메모', paste: PASTE },
  'admin_area/process_rename.table': { columns: [{ name: '공정', label: '공정' }, { name: '표시명', label: '표시명' }], rows: [['DEMO-A', 'DEMO 가']] },
  'admin_area/display_order.heading': { title: '직접 편집', caption: '공용 버전 v1', help: '범위 풍선', version: 1, csv: 'D.csv', save: '공용 표시순서 저장', placeholder: '메모', paste: PASTE },
  'admin_area/display_order.rules': {
    columns: ['페이지 구분', '탭 구분', '정렬우선순위', '분류컬럼', '정렬방식', '분류값', '값표시순서', '활성여부'].map((name) => ({ name, label: name })),
    rows: [['DEMO 화면', 'DEMO 탭', 1, '공정', '사용자지정', 'DEMO-A', 1, 'Y']],
    scopes: [{ page: 'DEMO 화면', tabs: ['DEMO 탭'] }],
    choices: { 정렬방식: ['사용자지정', '오름차순', '내림차순'], 활성여부: ['Y', 'N'] },
    numbers: ['정렬우선순위', '값표시순서'],
  },
}

function mount(node: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}>{node}</QueryClientProvider>)
}

afterEach(cleanup)

describe('Admin Proc Rename · 표시순서 틀 — 지금 st.form · ACTION_ROW_CSS', () => {
  it('Proc Rename — 폼 상자 안 저장 줄(막대 자리 120) · 편집 표', () => {
    const view = mount(<ProcessRenameTab blocks={BLOCKS} />)
    const form = view.container.querySelector('.adm-edit-form[data-key="admin_area_process_rename_edit_form"]') as HTMLElement
    expect(form).not.toBeNull()
    expect(form.querySelector('form.adm-save-row')?.getAttribute('data-room')).toBe('toolbar')
    expect(form.querySelector('[data-testid="cg-local"], .adm-editor')).not.toBeNull()
  })

  it('표시순서 — CSV · Excel 칸은 폼 상자 앞(문서 차례 범위 → CSV → Excel → 저장), 저장 줄은 그 칸 · 막대 자리만큼 비움, 범위 고르기는 제목 곁', () => {
    const view = mount(<DisplayOrderTab blocks={BLOCKS} />)
    const box = view.container.querySelector('.adm-edit-box') as HTMLElement
    const tools = box.firstElementChild as HTMLElement
    expect(tools.getAttribute('data-key')).toBe('display_order_edit_tools')
    expect([...tools.querySelectorAll('a, button')].map((node) => node.querySelector('span:last-child')?.textContent)).toEqual(['CSV 내려받기', 'Excel 붙여넣기'])
    expect(tools.nextElementSibling?.classList.contains('adm-edit-form')).toBe(true)
    expect(box.querySelector('form.adm-save-row')?.getAttribute('data-room')).toBe('tools')
    expect(box.querySelector('form.adm-save-row .adm-save-tools')).toBeNull()
    expect(view.container.querySelector('.adm-heading-row-scope .adm-heading-tools')?.querySelectorAll('select')).toHaveLength(2)
  })

  it('좁은 작업 면에서 걷는 몫(.adm-cut)은 단추 이름의 한 토막 — CSV 는 「 내려받기」 를 걷어 「CSV」, Excel 은 「Excel 」 을 걷어 「붙여넣기」 가 남고 읽기 이름은 이름 전체', () => {
    /** [걷는 몫, 남는 글, 읽기 이름] — 단추 글은 앞 아이콘 뒤 맏칸. */
    const parts = (root: HTMLElement, key: string) => {
      const node = root.querySelector(`[data-key="${key}"]`) as HTMLElement
      const text = node.lastElementChild as HTMLElement
      const cut = text.querySelector(':scope > .adm-cut')
      const kept = [...text.childNodes].filter((child) => child !== cut).map((child) => child.textContent).join('')
      return [cut?.textContent, kept, node.getAttribute('aria-label')]
    }
    const rename = mount(<ProcessRenameTab blocks={BLOCKS} />).container
    expect(parts(rename, 'admin_area_process_rename_download')).toEqual([' 내려받기', 'CSV', 'CSV 내려받기'])
    expect(parts(rename, 'admin_area_process_rename_open_paste')).toEqual(['Excel ', '붙여넣기', 'Excel 붙여넣기'])
    cleanup()
    const order = mount(<DisplayOrderTab blocks={BLOCKS} />).container
    expect(parts(order, 'display_order_download')).toEqual([' 내려받기', 'CSV', 'CSV 내려받기'])
    expect(parts(order, 'display_order_open_paste')).toEqual(['Excel ', '붙여넣기', 'Excel 붙여넣기'])
  })

  it('꼴 값 — 폼 상자 13px · 1rem, 막대 자리 120 / 20rem + 120, CSV · Excel 칸 위 1rem · 오른쪽 1rem + 120, 고르기 240, 칸 35, 팝오버 몸 280 · 20px', () => {
    expect(rule('.adm-edit-form').padding).toBe('calc(1rem - var(--capa-bar-outline-width))')
    expect(rule('.adm-edit-form').gap).toBe('1rem')
    expect(rule(".adm-save-row[data-room='toolbar']")['padding-right']).toBe('120px')
    // 넓은 상자는 지금 ACTION_ROW_CSS(20rem + 120px 비움 · 작업 칸 absolute), 567px 보다 좁은 상자는 작업 칸을 폼 상자 위 제 줄로(지금 800 · 390 의 가려진 저장 단추는 옮기지 않음).
    const at = CSS.indexOf('@container (max-width: 566.98px)')
    expect(at).toBeGreaterThan(0)
    const wide = CSS.slice(0, at)
    const narrow = CSS.slice(at, CSS.indexOf('}\n}', at) + 3)
    expect(wide).toMatch(/\.adm-save-row\[data-room='tools'\] \{\s*padding-right: calc\(20rem \+ 120px\);/)
    expect(wide).toMatch(/\.adm-edit-tools \{\s*position: absolute;\s*top: 1rem;\s*right: calc\(1rem \+ 120px\);/)
    expect(narrow).toMatch(/\.adm-edit-tools \{\s*position: static;/)
    expect(narrow).toMatch(/\.adm-save-row\[data-room='tools'\] \{\s*padding-right: 120px;/)
    // 넓은 작업 면은 지금 SCOPE_PICKER_WIDTH 240 — 좁은 작업 면(@container adm-work)의 180 은 아래 시험이 본다.
    expect(rule('.adm-heading-row-scope .adm-select', CSS.slice(0, CSS.indexOf('@container adm-work'))).width).toBe('240px')
    expect(CSS).toContain('max-width: calc(100% - 512px);')
    // 한 줄 칸 높이는 같은 줄 단추와 한 이름(틀 2.5rem = 35) — iX 테마 층에서 단추와 함께 32(저장 줄 높이 섞임 없음).
    expect(rule('.adm-select:not(.adm-select-multi)').height).toBe('var(--st-min-element-height)')
    expect(rule('.adm-input').height).toBe('var(--st-min-element-height)')
    expect(rule('.adm-button')['min-height']).toBe('var(--st-min-element-height)')
    expect(rule('.adm-popover-body').width).toBe('280px')
    expect(rule('.adm-popover-body').padding).toBe('calc(1.5rem - var(--capa-bar-outline-width))')
    expect(rule('.adm-popover-body[data-wide]').padding).toBe('12px')
    // 넓은 팝오버는 펼친 사이드바를 덮지 않게 사이드바 폭 이름에서 뺀다(지금 300 + 78 = 27rem 378 — iX 테마 층 사이드바 272 를 따른다, 검토 R8).
    expect(rule('.adm-popover-body[data-wide]').width).toBe('max(min(896px, calc(100vw - var(--shell-sidebar-width) - 78px)), min(420px, calc(100vw - 32px)))')
    expect(/--shell-sidebar-width:\s*([^;]+);/.exec(fs.readFileSync(`${here.slice(0, here.lastIndexOf('/screens/'))}/styles/shell.css`, 'utf8'))?.[1]?.trim()).toBe('300px')
    // 꺼진 단추 — 지금 Streamlit 꺼진 단추(바탕 없음 · 테두리 색 테 · 글자색 40% · 흐림 없음).
    expect(rule(".adm-button[data-kind='primary']:disabled").background).toBe('transparent')
    expect(rule(".adm-button[data-kind='primary']:disabled").color).toBe('color-mix(in srgb, var(--st-text-color) 40%, transparent)')
    expect(rule(".adm-button[data-kind='primary']:disabled").opacity).toBe('1')
  })

  it('좁은 작업 면(1360 창 아래 — 목업 꼴)은 이름 붙은 잣대(adm-work)로 묻는다: 단추 글 걷는 몫 · 판 글 말줄임 · 고르기 180 · 저장 줄 14.5rem + 120', () => {
    expect(rule('.adm-work').container).toBe('adm-work / inline-size')
    const at = CSS.indexOf('@container adm-work (max-width: 879.98px)')
    expect(at).toBeGreaterThan(0)
    const narrow = CSS.slice(at)
    expect(rule('.adm-cut', narrow).display).toBe('none')
    expect(rule('.adm-heading-box > .adm-version', narrow)['text-overflow']).toBe('ellipsis')
    expect(rule('.adm-heading-row-scope .adm-select', narrow).width).toBe('180px')
    expect(narrow).toMatch(/\.adm-save-row\[data-room='tools'\] \{\s*padding-right: calc\(14\.5rem \+ 120px\);/)
  })

  it('Proc Rename 판 글 — 넓은 작업 면은 넓은 꼴 글, 좁은 작업 면은 서버가 지은 짧은 글(출처 뺌)로 바꿔 서고 전체 글은 풍선(MB-ADMIN ③)', () => {
    const heading = { ...(BLOCKS['admin_area/process_rename.heading'] as object), caption: '공용 버전 v4 · 웹 직접 편집 · 2026-12-02 17:58', short: '공용 버전 v4 · 12-02 17:58' }
    const view = mount(<ProcessRenameTab blocks={{ ...BLOCKS, 'admin_area/process_rename.heading': heading }} />)
    const version = view.container.querySelector('[data-key="admin_area_process_rename_heading_row"] .adm-version') as HTMLElement
    expect(version.title).toBe('공용 버전 v4 · 웹 직접 편집 · 2026-12-02 17:58')
    expect(version.querySelector('.adm-version-wide')?.textContent).toBe('공용 버전 v4 · 웹 직접 편집 · 2026-12-02 17:58')
    expect(version.querySelector('.adm-version-narrow')?.textContent).toBe('공용 버전 v4 · 12-02 17:58')
    const wide = CSS.slice(0, CSS.indexOf('@container adm-work (max-width: 879.98px)'))
    const narrow = CSS.slice(CSS.indexOf('@container adm-work (max-width: 879.98px)'))
    expect(rule('.adm-version-narrow', wide).display).toBe('none')
    expect(rule('.adm-version-wide', wide).display).toBeUndefined()
    expect(rule('.adm-version-wide', narrow).display).toBe('none')
    expect(rule('.adm-version-narrow', narrow).display).toBe('inline')
    // 짧은 글이 없는 판 글(v0 · 다른 탭)은 지금처럼 글 하나.
    const plain = mount(<ProcessRenameTab blocks={BLOCKS} />)
    const only = plain.container.querySelectorAll('[data-key="admin_area_process_rename_heading_row"] .adm-version')
    expect(only[only.length - 1]?.querySelector('.adm-version-narrow')).toBeNull()
  })
})
