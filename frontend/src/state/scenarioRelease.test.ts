// Purpose: 시나리오를 불러오면 푸는 값 · 새 리비전 저장은 두는 값(지금 scenario_activation._release_stale_ui_state 의 release_toggles 갈래).
import { beforeEach, describe, expect, it } from 'vitest'
import { appStore } from './app.ts'
import { HOME_TOGGLE_DEFAULTS, homeStore } from './home.ts'
import { UPEH_VALUE_KEY } from './scenarioRelease.ts'
import { screenValues } from './screenValues.ts'

function flipAll(): void {
  for (const [key, value] of Object.entries(HOME_TOGGLE_DEFAULTS)) {
    homeStore.getState().setToggle(key as keyof typeof HOME_TOGGLE_DEFAULTS, !value)
  }
  homeStore.getState().applyProcesses(['A', 'B'])
  homeStore.getState().setLineClassBase(['A'])
}

describe('불러오기 · 새 리비전 저장', () => {
  beforeEach(() => {
    appStore.getState().resolve('r1', [202601, 202612])
    homeStore.getState().resetForScenario()
    screenValues.getState().set(UPEH_VALUE_KEY, { percent: 120, start: 202603, end: 202606 })
  })

  it('같은 시나리오의 새 리비전 저장은 HOME 토글 · 판정 대상 · 기준값 · UPEH 가정을 풀지 않는다', () => {
    flipAll()
    appStore.getState().saved('r2', [202601, 202612])
    expect(appStore.getState().revision).toBe('r2')
    const toggles = homeStore.getState().toggles
    for (const [key, value] of Object.entries(HOME_TOGGLE_DEFAULTS)) expect(toggles[key as keyof typeof toggles]).toBe(!value)
    expect(homeStore.getState().include).toEqual(['A', 'B'])
    expect(homeStore.getState().lineClassBase).toEqual(['A'])
    expect(screenValues.getState().values[UPEH_VALUE_KEY]).toEqual({ percent: 120, start: 202603, end: 202606 })
  })

  it('불러오기는 토글을 기본값으로 · UPEH 가정 % 만 100 으로(적용 구간은 조회 조건이라 둔다)', () => {
    flipAll()
    appStore.getState().activate('r3', [202601, 202612])
    expect(homeStore.getState().toggles).toEqual(HOME_TOGGLE_DEFAULTS)
    expect(homeStore.getState().include).toBeNull()
    expect(homeStore.getState().lineClassBase).toBeNull()
    expect(screenValues.getState().values[UPEH_VALUE_KEY]).toEqual({ percent: 100, start: 202603, end: 202606 })
  })

  it('같은 리비전을 다시 불러와도 불러오기다(지금 load_saved_revision — 변경을 버리고 불러오기)', () => {
    flipAll()
    appStore.getState().activate('r1', [202601, 202612])
    expect(homeStore.getState().toggles).toEqual(HOME_TOGGLE_DEFAULTS)
  })
})
