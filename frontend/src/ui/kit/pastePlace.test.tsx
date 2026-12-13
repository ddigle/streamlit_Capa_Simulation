// Purpose: 시험 — 표준 목표 · 생산 계획 붙여넣기 창의 작업 단추가 창 아래에서 제목 옆 왼쪽(「적용」 · 그 오른쪽 「양식 다운로드」)으로 오고, 생산 계획에도 창 크기 손잡이가 선다(보드 답 D2-POPUP P1 · UI-INP-08).
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { PasteDialog as PlanPaste } from '../../screens/load_conversion/dialogs.tsx'
import { PasteDialog as TargetPaste } from '../../screens/standard_target_capa/dialogs.tsx'

afterEach(cleanup)

const box = () => document.querySelector('dialog')!

/** 머리 줄 차례 — 제목 다음 작업 줄(적용 · 양식) 다음 닫기. */
function headOrder(head: Element, actions: string): string[] {
  return [...head.children].map((node) => (node.tagName === 'H2' ? 'title' : node.matches(actions) ? 'actions' : node.getAttribute('aria-label') === '닫기' ? 'close' : node.className))
}

describe('붙여넣기 창 작업 단추 자리(P1)', () => {
  it('표준 목표 — 「붙여넣기 적용」 · 「양식 다운로드」 가 제목 옆, 창 아래 줄은 없다', () => {
    const texts = { paste_title: '가용설비 붙여넣기', paste_apply: '붙여넣기 적용', template: 'CSV 양식 다운로드', paste_text_label: '붙여넣을 표', paste_empty_why: '붙여넣을 표가 비었습니다' }
    render(<TargetPaste open texts={texts as never} templateHref="/demo.csv" templateName="demo.csv" busy={false} onApply={() => undefined} onClose={() => undefined} />)
    const head = box().querySelector('.stc-dialog-head')!
    expect(headOrder(head, '.stc-dialog-head-tools')).toEqual(['title', 'actions', 'close'])
    const tools = head.querySelector('.stc-dialog-head-tools')!
    expect([...tools.querySelectorAll('button, a')].map((node) => node.textContent)).toEqual(['content_paste붙여넣기 적용', 'downloadCSV 양식 다운로드'])
    expect(box().querySelector('.stc-dialog-foot')).toBeNull()
    expect(box().querySelectorAll('[data-capa-paste-handle]')).toHaveLength(3)
  })

  it('생산 계획 — 「붙여넣기 올리기」 · 「CSV 양식 다운로드」 가 제목 옆, 창 크기 손잡이가 선다', () => {
    const texts = {
      title: '생산 계획',
      close: '닫기',
      pasteTitle: { RQ_PKG_PLAN: 'Excel 붙여넣기 · PKG PLAN' },
      pasteLabel: { RQ_PKG_PLAN: 'PKG PLAN 붙여넣기' },
      pasteApply: { RQ_PKG_PLAN: '붙여넣기 올리기' },
      pasteHeight: 220,
      pasteEmptyWhy: '붙여넣을 표가 비었습니다',
      csvTemplate: 'CSV 양식 다운로드',
      pasteDropsEdits: '',
    }
    render(
      <PlanPaste
        table={'RQ_PKG_PLAN' as never}
        ws={{ ws: 'w1', epoch: 0 } as never}
        period={[202701, 202712] as never}
        texts={texts as never}
        dropsEdits={false}
        onDone={() => undefined}
        onClose={() => undefined}
      />,
    )
    const head = box().querySelector('.capa-st-dialog-head')!
    expect(headOrder(head, '.capa-st-dialog-actions')).toEqual(['title', 'actions', 'close'])
    expect([...head.querySelectorAll('.capa-st-dialog-actions > *')].map((node) => node.textContent)).toEqual([
      'content_paste붙여넣기 올리기',
      'downloadCSV 양식 다운로드',
    ])
    expect(box().querySelector('.capa-st-dialog-body .capa-st-dialog-actions')).toBeNull()
    expect(box().querySelectorAll('[data-capa-paste-handle]')).toHaveLength(3)
  })
})
