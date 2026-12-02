// Purpose: HOME 칩이 사이드바 시나리오 팝업을 그 짝으로 미리 골라 여는 이음매(지금 open_scenario_dialog_on).
import { afterEach, describe, expect, it, vi } from 'vitest'
import { openScenarioPopupOn, takeScenarioPopupPreselect } from './scenarioPopup.ts'

describe('openScenarioPopupOn', () => {
  afterEach(() => {
    document.body.innerHTML = ''
    takeScenarioPopupPreselect()
  })

  it('사이드바 「시나리오」 칸이 없으면 열지 않고 미리 고른 짝도 남기지 않는다', () => {
    expect(openScenarioPopupOn('s1', 'r1')).toBe(false)
    expect(takeScenarioPopupPreselect()).toBeNull()
  })

  it('칸을 눌러 팝업을 열고, 팝업이 처음 설 때 짝을 한 번 꺼낸다(「불러오기」 구획)', () => {
    const field = document.createElement('button')
    field.dataset.key = 'sidebar_scenario_field'
    const clicked = vi.fn<() => void>()
    field.addEventListener('click', clicked)
    document.body.append(field)
    expect(openScenarioPopupOn('s1', 'r1')).toBe(true)
    expect(clicked).toHaveBeenCalledTimes(1)
    expect(takeScenarioPopupPreselect()).toEqual({ scenario: 's1', revision: 'r1', mode: 'load' })
    expect(takeScenarioPopupPreselect()).toBeNull()
  })
})
