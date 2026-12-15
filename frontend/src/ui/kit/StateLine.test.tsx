// Purpose: 공용 상태 줄(규격 K9) 시험 — 빈 결과 한 줄이 옛 겉마다 그 자리 지금 태그 · 클래스 · 이름 그대로이고, 못 읽은 까닭은 읽기 도구가 곧바로 읽는다.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { EmptyLine } from './StateLine.tsx'

afterEach(cleanup)

describe('빈 결과 한 줄', () => {
  it('옛 겉은 그 자리 지금 짜임 그대로, 새 자리는 규격 겉', () => {
    const view = render(
      <>
        <EmptyLine look="line">고른 조건의 표가 없습니다</EmptyLine>
        <EmptyLine look="side" title="표에서 호기를 고릅니다" testId="demo">
          고른 호기가 없습니다
        </EmptyLine>
        <EmptyLine look="board">기한 임박 호기가 없습니다</EmptyLine>
        <EmptyLine>없습니다</EmptyLine>
      </>,
    )
    expect(view.container.innerHTML).toBe(
      '<p class="capa-empty-line">고른 조건의 표가 없습니다</p>' +
        '<p class="eqm-side-empty" title="표에서 호기를 고릅니다" data-testid="demo">고른 호기가 없습니다</p>' +
        '<div class="shk-empty">기한 임박 호기가 없습니다</div>' +
        '<p class="kit-empty">없습니다</p>',
    )
  })

  it('못 읽은 까닭 한 줄은 알림 글(role=alert)', () => {
    const view = render(
      <EmptyLine look="line" alert>
        서버에 닿지 않았습니다
      </EmptyLine>,
    )
    expect(view.getByRole('alert').textContent).toBe('서버에 닿지 않았습니다')
  })
})
