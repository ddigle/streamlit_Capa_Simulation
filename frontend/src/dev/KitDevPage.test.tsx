// Purpose: 시험 — 공통 부품 견본 /_dev/kit 의 팝업 · 확인창 · 붙여넣기 창은 실제 공용 부품(ui/kit)이 제자리에 열린 채 그린 것이고(모달 아님), 크기 단계 · 종류를 모두 싣는다(규격 N8).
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
