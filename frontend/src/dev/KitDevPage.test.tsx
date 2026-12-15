// Purpose: 시험 — 공통 부품 견본 /_dev/kit 의 팝업 · 확인창 · 붙여넣기 창은 실제 공용 부품(ui/kit)이 제자리에 열린 채 그린 것이고(모달 아님), 크기 단계 · 종류를 모두 싣는다(규격 N8). 표 막대 · 작은 표 · 옆 판 · 상태 · 팝오버 · 메뉴도 부품 그대로다.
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
      ['sm', 'picker'],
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

describe('공통 부품 견본 — 표 막대 · 작은 표 · 옆 판 · 상태 · 팝오버 · 메뉴', () => {
  it('지은 갈래는 공용 부품 그대로 규격 겉으로 선다(견본 짜임으로 흉내 내지 않는다)', () => {
    render(<KitDevPage />)
    const section = (id: string) => document.getElementById(`kx-${id}`)?.closest('section') as HTMLElement
    // 편집 표 막대 — 줄 더하기부터, 읽기 표 막대 — 칸 보이기부터.
    const tools = (id: string) => [...(section(id).querySelector('.kit-tools')?.querySelectorAll('button') ?? [])].map((button) => button.getAttribute('aria-label'))
    expect(tools('K2')).toEqual(['줄 더하기', '칸 보이기 · 숨기기', 'CSV 내려받기', '찾기', '전체 화면'])
    expect(tools('K3')).toEqual(['칸 보이기 · 숨기기', 'CSV 내려받기', '찾기', '전체 화면'])
    expect([...section('K3').querySelectorAll<HTMLElement>('.kit-table')].map((box) => box.dataset.row)).toEqual(['compact', 'regular', 'relaxed'])
    expect(section('K8').querySelector('.capa-side-frame .capa-side-grip')).not.toBeNull()
    expect(['.kit-empty', '.kit-loading', '.capa-state-box[data-state=error]'].map((name) => section('K9').querySelectorAll(name).length)).toEqual([1, 1, 1])
    expect([section('K12').querySelectorAll('.kit-pop').length, section('K12').querySelectorAll('[role=menu] [role=menuitem]').length]).toEqual([6, 3])
  })
})
