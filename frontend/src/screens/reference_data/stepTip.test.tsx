// Purpose: STEP 추가·삭제 팝업 — 적용 안 한 편집을 버리는 회차의 제출 단추 풍선(지금 st.form_submit_button(help=) — Streamlit 풍선)이 브라우저 title 이 아니라 공용 풍선 부품이다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { StepDialog } from './StepDialog.tsx'

const TEXTS = { dropHelp: '편집을 남기려면 먼저 그 표의 「변경사항 적용」 을 누릅니다.', submitAdd: 'STEP 일괄 추가', submitDelete: 'STEP 일괄 삭제' }
const ROUTES = [{ id: 'r1', text: 'DEMO 경로', variants: 2 }]

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

describe('STEP 팝업 제출 단추 풍선', () => {
  it('puts the drop reason on the shared bubble only when unapplied edits would be dropped', () => {
    vi.useFakeTimers()
    const seen: unknown[] = []
    for (const cells of [0, 3]) {
      const { container, unmount } = render(
        <StepDialog
          texts={TEXTS}
          routes={ROUTES}
          source={{ revision: null, period: null }}
          dropped={cells ? [{ name: 'RQ_UPEH', label: 'UPEH', cells }] : []}
          onClose={() => {}}
          onDone={() => {}}
        />,
      )
      const button = container.querySelector('[data-key=capacity_step_submit]') as HTMLElement
      const wrap = button.parentElement as HTMLElement
      let tip: string | null = null
      if (wrap.classList.contains('capa-step-submit-tip')) {
        fireEvent.pointerEnter(wrap, { pointerType: 'mouse' })
        act(() => {
          vi.advanceTimersByTime(1100)
        })
        const bubble = wrap.querySelector('.capa-tip')
        tip = bubble && !bubble.hasAttribute('hidden') ? bubble.textContent : null
      }
      seen.push({ cells, title: button.getAttribute('title'), wrapped: wrap.classList.contains('capa-step-submit-tip'), tip })
      unmount()
    }
    expect(seen).toEqual([
      { cells: 0, title: null, wrapped: false, tip: null },
      { cells: 3, title: null, wrapped: true, tip: TEXTS.dropHelp },
    ])
  })
})
