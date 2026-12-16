// Purpose: 시험 — 공통 부품 견본 /_dev/kit 의 팝업 · 확인창 · 붙여넣기 창은 실제 공용 부품(ui/kit)이 제자리에 열린 채 그린 것이고(모달 아님), 크기 단계 · 종류를 모두 싣는다. 작은 부품(고르기 · 탭 · 펼침 · 칩 · 배지) · 표 막대 · 작은 표 · 옆 판 · 상태 · 팝오버 · 메뉴도 부품 그대로 모든 변형을 그린다(규격 N8).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import KitDevPage from './KitDevPage.tsx'

afterEach(cleanup)

describe('공통 부품 견본 — K1 팝업 갈래', () => {
  it('팝업은 공용 부품 <dialog> 가 제자리에 열린 채 서고, 붙여넣기 창은 부품 손잡이 셋을 단다', () => {
    render(<KitDevPage />)
    const boxes = [...document.querySelectorAll<HTMLDialogElement>('.kx-dialogs > dialog.kit-dialog')]
    expect(boxes.map((node) => [node.dataset.size, node.dataset.kind])).toEqual([
      ['lg', 'paste'],
      ['md', 'form'],
      ['sm', 'confirm'],
      ['md', 'picker'],
      ['md', 'viewer'],
      ['full', 'viewer'],
    ])
    for (const node of boxes) {
      expect(node.open).toBe(true)
      expect(node.hasAttribute('data-specimen')).toBe(true)
      expect(node.getAttribute('aria-labelledby')).toBe(node.querySelector('h2')?.id)
    }
    const paste = boxes[0]!
    expect(paste.querySelectorAll('[data-capa-paste-handle]')).toHaveLength(3)
    expect(document.querySelector('.kx-grip')).toBeNull()
    const confirm = boxes[2]!
    expect([...confirm.querySelectorAll('.kit-dialog-foot button')].map((node) => (node as HTMLElement).dataset.kind)).toEqual(['danger', 'secondary'])
  })
})

describe('공통 부품 견본 — 작은 부품 갈래', () => {
  it('고르기 · 탭 · 펼침 · 칩 · 배지는 공용 부품 그대로 그리고 변형을 모두 싣는다', () => {
    render(<KitDevPage />)
    const seen = (selector: string) => [...document.querySelectorAll<HTMLElement>(selector)]
    expect(seen('.kit-seg').map((node) => node.dataset.size)).toEqual(['md', 'sm'])
    expect([seen(".kit-seg-item[aria-disabled='true']").length, seen('.kit-seg-dot').length]).toEqual([1, 1])
    expect([seen('.kit-pill').length, seen('.kit-radio-item[data-disabled]').length, seen('.kit-toggle').length, seen('.kit-toggle[data-disabled]').length]).toEqual([3, 1, 2, 1])
    expect(seen('.kit-tab').map((node) => [node.getAttribute('aria-selected'), node.querySelector('.kit-tab-dot') !== null])).toEqual([
      ['true', false],
      ['false', false],
      ['false', true],
      ['false', false],
    ])
    expect(seen('.kit-exp').map((node) => node.hasAttribute('data-open'))).toEqual([true, false])
    expect([seen('.kit-chip[data-on]').length, seen('.kit-chip-x').length]).toEqual([1, 1])
    expect(seen('.kit-badge').map((node) => node.dataset.tone)).toEqual(['neutral', 'warning', 'shortage', 'secure'])
    // 견본 짜임으로 남은 조각이 없다.
    expect(seen('.kx-seg, .kx-toggle, .kx-tabs, .kx-exp, .kx-chip, .kx-badge')).toEqual([])
  })
})

describe('공통 부품 견본 — 표 막대 · 작은 표 · 옆 판 · 상태 · 팝오버 · 메뉴', () => {
  it('지은 갈래는 공용 부품 그대로 규격 겉으로 선다(견본 짜임으로 흉내 내지 않는다)', () => {
    render(<KitDevPage />)
    const section = (id: string) => document.getElementById(`kx-${id}`)?.closest('section') as HTMLElement
    // 편집 표 막대 — 줄 더하기부터, 읽기 표 막대 — 칸 보이기부터.
    const tools = (id: string) => [...(section(id).querySelector('.kit-tools')?.querySelectorAll('button') ?? [])].map((button) => button.getAttribute('aria-label'))
    expect(tools('K2')).toEqual(['줄 더하기', '칸 보이기 · 숨기기', 'CSV 내려받기', '찾기', '전체 화면'])
    expect(tools('K3')).toEqual(['칸 보이기 · 숨기기', 'CSV 내려받기', '찾기', '전체 화면'])
    expect([...section('K3').querySelectorAll<HTMLElement>('.kit-table')].map((box) => box.dataset.row)).toEqual(['compact', 'regular', 'relaxed'])
    // 달 표 — 이름 칸 · 분기 앞 굵은 선 · 묶음 경계 · 새 열 뼈대.
    expect(['.kit-period-name[data-last]', '[data-quarter]', 'tr[data-odd]', 'thead [data-skeleton]'].map((name) => section('K3').querySelectorAll(`.kit-period ${name}`).length)).toEqual([4, 4, 1, 1])
    expect(section('K8').querySelector('.capa-side-frame .capa-side-grip')).not.toBeNull()
    expect(['.kit-empty', '.kit-loading', '.capa-state-box[data-state=error]'].map((name) => section('K9').querySelectorAll(name).length)).toEqual([1, 1, 1])
    expect([section('K12').querySelectorAll('.kit-pop').length, section('K12').querySelectorAll('[role=menu] [role=menuitem]').length]).toEqual([6, 3])
  })

  it('KPI 칸은 공용 부품 그대로 — 판정 셋 · 단위 · 갈 곳 · 둘째 값 · 곁 자리를 싣고, 판정 색은 네모에만 선다', () => {
    render(<KitDevPage />)
    const cards = [...document.querySelectorAll<HTMLElement>('.kit-kpi')]
    expect(cards.map((card) => card.querySelector<HTMLElement>('.kit-verdict')?.dataset.verdict)).toEqual(['shortage', 'warning', 'secure', undefined])
    expect(['.kit-kpi-link', '.kit-kpi-unit', '.kit-kpi-compare', '.kit-kpi-spark', '.kit-kpi-figure', '.kit-kpi-line', '.kit-kpi-aside'].map((name) => document.querySelectorAll(name).length)).toEqual([1, 3, 1, 1, 1, 1, 1])
    expect(document.querySelectorAll('.kx-kpi, .kx-verdict')).toHaveLength(0)
  })

  it('그림 틀은 공용 부품 그대로 — 제목 줄(ⓘ · 곁글 · 범례 · 내려받기) · 빈 그림 한 줄 · 월 시트 틀(막대 · 붙는 머리 줄 · 지금 보는 달)', () => {
    render(<KitDevPage />)
    const frames = [...document.querySelectorAll<HTMLElement>('.kit-figure')]
    expect(frames.map((frame) => frame.querySelector('h3')?.textContent)).toEqual(['월별 확보율', '히트맵', '월별 시트'])
    expect(frames[0]?.querySelector('.kit-figure-tools button')?.textContent).toContain('내려받기')
    expect(frames[1]?.querySelector('.kit-figure-body')?.textContent).toBe('고른 공정에 값이 없습니다')
    expect(['.kit-sheet-labels', '.capa-hscroll', '.kit-sheet-head', '.kit-sheet-selected'].map((name) => frames[2]?.querySelectorAll(name).length)).toEqual([1, 1, 1, 1])
    expect(document.querySelectorAll('.kx-figure, .kx-figure-head')).toHaveLength(0)
  })
})
