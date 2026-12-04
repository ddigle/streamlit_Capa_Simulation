// Purpose: 시험 — 설비 DB 를 읽지 못한 회차의 가용설비 자리: 「데이터 Error」 마크 곁 둘째 칸이 공용 꼴(.capa-data-error-mark-row · -next)이고 탭이 없으며 「가용설비 설정」 상자는 잠긴 채 선다.
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { PageBoxSlotContext } from '../../shell/slots.tsx'
import { Unreadable } from './Unreadable.tsx'

afterEach(cleanup)

describe('설비 DB 를 읽지 못한 회차', () => {
  it('마크 · 둘째 칸은 공용 부품 꼴, 설정 상자는 잠금 · 풍선, 탭 줄 없음', () => {
    const slot = document.createElement('div')
    document.body.appendChild(slot)
    render(
      <PageBoxSlotContext.Provider value={slot}>
        <Unreadable
          title="가용설비 현황"
          error={{ code: 'EQ-09', mark: '데이터 Error', next: 'Alarm 확인 필요' }}
          settings={{ title: '가용설비 설정', help: '설비 DB 를 읽지 못해 열 수 없습니다 — Alarm 의 오류를 먼저 고칩니다.' }}
        />
      </PageBoxSlotContext.Provider>,
    )
    const mark = screen.getByTestId('equipment_data_error')
    expect(mark.className).toBe('capa-data-error-mark')
    expect(mark.getAttribute('data-code')).toBe('EQ-09')
    const row = mark.parentElement as HTMLElement
    expect(row.className).toBe('capa-data-error-mark-row')
    expect(row.querySelector('.capa-data-error-mark-next')?.textContent).toBe('Alarm 확인 필요')
    expect(document.querySelector('.eq-error-mark-row, .eq-error-mark-next')).toBeNull()
    expect(screen.queryByRole('tablist')).toBeNull()
    const box = slot.querySelector('button.eq-settings-box') as HTMLButtonElement
    expect(box.disabled).toBe(true)
    expect(box.title).toContain('설비 DB 를 읽지 못해')
  })
})
