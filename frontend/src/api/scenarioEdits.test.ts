// Purpose: 불러오기 앞 확인 — 저장하지 않은 편집이나 적용 전 편집이 있으면 「변경을 버리고 불러오기」 를 받는다(D2).
import { describe, expect, it } from 'vitest'
import { needsDiscard, type ScenarioEditsState } from './scenarioEdits.ts'

function state(unsaved: boolean, pending: string[]): ScenarioEditsState {
  return { unsaved, pending, can_save: true, texts: {} as ScenarioEditsState['texts'] }
}

describe('불러오기 앞 확인', () => {
  it('편집이 없으면 묻지 않는다', () => {
    expect(needsDiscard(undefined)).toBe(false)
    expect(needsDiscard(state(false, []))).toBe(false)
  })
  it('적용한 편집 · 적용 전 편집 가운데 하나라도 있으면 묻는다', () => {
    expect(needsDiscard(state(true, []))).toBe(true)
    expect(needsDiscard(state(false, ['기준 정보 · UPEH 2칸']))).toBe(true)
  })
})
