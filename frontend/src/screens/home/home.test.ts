// Purpose: HOME 브라우저 규칙 — 판정 대상 적용(services/process_selection.apply_dialog_selection 과 같은 규칙) · 창구 질의 꼴 · 보는 조건 저장소.
import { describe, expect, it } from 'vitest'
import { createHomeStore, HOME_TOGGLE_DEFAULTS } from '../../state/home.ts'
import { homeSearch, TOGGLE_PARAMS } from './api.ts'
import { applyDialogSelection } from './types.ts'

describe('applyDialogSelection', () => {
  it('고른 공정을 선택지 차례로 두고 선택지 밖 공정은 그대로 붙인다', () => {
    expect(applyDialogSelection(['C', 'A'], ['A', 'B', 'C'], ['B', 'X', 'Y'])).toEqual(['A', 'C', 'X', 'Y'])
  })
  it('전체 OFF 여도 보이지 않는 공정은 지우지 않는다', () => {
    expect(applyDialogSelection([], ['A', 'B'], ['A', 'Z', 'Z'])).toEqual(['Z'])
  })
})

describe('homeSearch', () => {
  const view = {
    toggles: { ...HOME_TOGGLE_DEFAULTS, home_preference_include_edp: true },
    basis: 'PKG',
    preset: 'A 그룹',
    include: ['A', 'B'],
    seen: null,
    comparison: null,
    theme: 'dark' as const,
  }
  it('토글 일곱을 늘 싣고 · 비운 칸(본 공정 · 비교 짝)은 싣지 않는다', () => {
    const params = new URLSearchParams(homeSearch({ revision: 'r1', period: [202601, 202612] }, view))
    expect(params.get('source')).toBe('revision:r1')
    expect(params.get('from')).toBe('202601')
    expect(params.get('edp')).toBe('1')
    expect(params.get('past')).toBe('1')
    expect(params.get('advance')).toBe('0')
    expect(Object.values(TOGGLE_PARAMS).every((name) => params.has(name))).toBe(true)
    expect(params.get('basis')).toBe('PKG')
    expect(params.get('preset')).toBe('A 그룹')
    expect(JSON.parse(params.get('include') ?? 'null')).toEqual(['A', 'B'])
    expect(params.has('seen')).toBe(false)
    expect(params.has('cmp')).toBe(false)
    expect(params.get('theme')).toBe('dark')
  })
})

describe('homeStore', () => {
  it('서버가 고친 값으로 덮고 · 빈 비교 짝은 「없음」 으로 둔다', () => {
    const store = createHomeStore()
    store.getState().absorb({ include: ['A'], seen: ['A', 'B'], preset: 'P', comparison: [] })
    expect(store.getState().include).toEqual(['A'])
    expect(store.getState().seen).toEqual(['A', 'B'])
    expect(store.getState().preset).toBe('P')
    expect(store.getState().comparison).toBeNull()
    store.getState().absorb({ include: ['A'], seen: ['A', 'B'], preset: 'P', comparison: ['s', 'r'] })
    expect(store.getState().comparison).toEqual(['s', 'r'])
  })
  it('시나리오가 바뀌면 토글 일곱 · 판정 대상 · 기준값만 되돌리고 비중 단위 · 프리셋 · 비교 짝은 남긴다', () => {
    const store = createHomeStore()
    store.getState().setToggle('home_show_advance', true)
    store.getState().setBasis('PKG')
    store.getState().setPreset('P')
    store.getState().applyProcesses(['A'])
    store.getState().setLineClassBase(['A', 'B'])
    store.getState().absorb({ include: ['A'], seen: ['A'], preset: 'P', comparison: ['s', 'r'] })
    store.getState().resetForScenario()
    const state = store.getState()
    expect(state.toggles).toEqual(HOME_TOGGLE_DEFAULTS)
    expect(state.include).toBeNull()
    expect(state.seen).toBeNull()
    expect(state.lineClassBase).toBeNull()
    expect(state.basis).toBe('PKG')
    expect(state.preset).toBe('P')
    expect(state.comparison).toEqual(['s', 'r'])
  })
})
