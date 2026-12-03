// Purpose: 시험 — 필요 단축 일정 조건 카드의 멈춘 회차(「현재 일정 기준」 전환은 같은 자리 · 그 밑 표지 한 줄).
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DEFAULT_UPEH } from '../process_capa_detail/state.ts'
import { FIRST_ASK, type Ask } from './api.ts'
import { ConditionsBody } from './index.tsx'

afterEach(cleanup)

describe('멈춘 회차의 조건 카드', () => {
  it('현재 일정 기준 전환을 세우고 그 밑에 표지를 둔다(지금 화면 — 전환은 계산보다 먼저)', () => {
    const patch = vi.fn<(next: Partial<Ask>) => void>()
    const view = render(
      <ConditionsBody
        card={{ mark: { text: '공정 없음', help: null }, basis: 'Static', bases: ['Static', '설비 마스터'], basisHelp: '기준 풍선' }}
        baselines={undefined}
        ask={FIRST_ASK}
        patch={patch}
        upeh={DEFAULT_UPEH}
        setUpeh={() => undefined}
      />,
    )
    const field = view.container.querySelector('fieldset[data-key="equipment_shortening_basis_v1"]')
    expect(field).not.toBeNull()
    expect(screen.getByRole('button', { name: 'Static' }).getAttribute('aria-pressed')).toBe('true')
    expect(screen.getByText('공정 없음')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: '설비 마스터' }))
    expect(patch).toHaveBeenCalledWith({ basis: '설비 마스터' })
  })

  it('호기가 없는 표지(전환 재료 없음)는 표지 한 줄뿐이다', () => {
    const view = render(
      <ConditionsBody
        card={{ mark: { text: '호기 없음', help: null } }}
        baselines={undefined}
        ask={FIRST_ASK}
        patch={() => undefined}
        upeh={DEFAULT_UPEH}
        setUpeh={() => undefined}
      />,
    )
    expect(view.container.querySelector('fieldset')).toBeNull()
    expect(screen.getByText('호기 없음')).toBeTruthy()
  })
})
