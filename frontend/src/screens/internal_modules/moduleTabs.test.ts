// Purpose: 시험 — 모듈 화면 탭 이름 · 아이콘 · 풍선 제목이 지금 탭 줄과 같다(「 (구현중)」 을 뗀 이름 · 선언 아이콘 · 사이드바 이름 풍선 — B1).
// 지금 page_tabs 의 tab_label · tab_icon · _tooltip(test_page_tabs::test_a_module_page_becomes_a_tab_without_server_paths 의
// (label, icon) == ("데모 화면", "extension")). 구현 중이라는 것은 곁 「구현중」 표지가 말해, 이름에 「(구현중)」 이 두 번 서지 않는다.
import { describe, expect, it } from 'vitest'
import type { ModulePage } from './api.ts'
import { moduleTabs } from './ModuleBox.tsx'

const PAGES: ModulePage[] = [
  {
    module: 'demo_ok',
    href: 'mod-demo_ok-main',
    title: '데모 화면 (구현중)',
    tab_label: '데모 화면',
    icon: 'extension',
    implementing: true,
    wip_title: '구현 중',
  },
  { module: 'demo_keys', href: 'mod-demo_keys-main', title: '키 데모', tab_label: '키 데모', icon: null, implementing: false },
]

describe('모듈 화면 탭(B1)', () => {
  it('이름은 「 (구현중)」 을 뗀 서버 탭 이름, 아이콘은 선언 아이콘, 풍선 제목은 사이드바 이름 그대로다', () => {
    const tabs = moduleTabs(PAGES)
    expect(tabs.labels.get('mod-demo_ok-main')).toBe('데모 화면')
    expect(tabs.icons.get('mod-demo_ok-main')).toBe('extension')
    expect(tabs.titles.get('mod-demo_ok-main')).toBe('데모 화면 (구현중)')
    expect(tabs.labels.get('mod-demo_keys-main')).toBe('키 데모')
    expect(tabs.icons.get('mod-demo_keys-main')).toBeNull()
  })

  it('탭 이름이 없는 옛 답은 선언 이름을 쓴다', () => {
    const old: ModulePage = { module: 'demo_keys', href: 'mod-demo_keys-main', title: '키 데모', icon: null, implementing: false }
    const tabs = moduleTabs([old])
    expect(tabs.labels.get('mod-demo_keys-main')).toBe('키 데모')
    expect(moduleTabs(undefined).labels.size).toBe(0)
  })
})
