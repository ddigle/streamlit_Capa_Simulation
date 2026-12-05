// Purpose: 시험 — 설비 DB 를 읽지 못한 회차의 가용설비 자리: 「데이터 Error」 마크가 공용 두 칸 상자(둘째 칸 .capa-data-error-mark__next)이고 탭이 없으며 「가용설비 설정」 상자는 잠긴 채 선다.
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
    // 둘째 칸은 공용 마크 상자 안 칸이다(지금 data_error_mark_html 짜임 — 감싸개 줄 없음).
    expect(mark.querySelector('.capa-data-error-mark__next')?.textContent).toBe('Alarm 확인 필요')
    expect(document.querySelector('.eq-error-mark-row, .eq-error-mark-next')).toBeNull()
    expect(screen.queryByRole('tablist')).toBeNull()
    const box = slot.querySelector('button.eq-settings-box') as HTMLButtonElement
    expect(box.disabled).toBe(true)
    // 까닭은 공용 풍선(지금 settings_box 의 st.button help= 풍선 — 9차 g-mark-tip)으로 단다.
    const tipId = box.getAttribute('aria-describedby') as string
    expect(document.getElementById(tipId)?.textContent).toContain('설비 DB 를 읽지 못해')
    // 상자 앞 칸 없는 조회 조건 띠(지금 앱 — 설비 시나리오 칸이 서지 않은 빈 패널), 잠긴 상자는 표식 ⇕ 을 걷는다(서식).
    const band = slot.firstElementChild as HTMLElement
    expect(band.getAttribute('data-testid')).toBe('equipment_empty_conditions')
    expect(band.className).toContain('capa-conditions')
    expect(band.childElementCount).toBe(0)
    expect(band.nextElementSibling).toBe(box)
  })
})
