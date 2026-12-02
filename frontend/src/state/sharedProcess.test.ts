// 공용 공정 저장소 — 지금 shared_process 의 따라가기 규칙(follow_single · pick_single · screen_mark · publish_from_home)과 같은 답.
import { beforeEach, describe, expect, it } from 'vitest'
import { markOf, screenMark, screenOrder, sharedProcessStore, singleApplied } from './sharedProcess.ts'

const DETAIL = '공정 Capa 상세'

beforeEach(() => {
  sharedProcessStore.setState({ values: [], selected: [], origin: '', version: 0, labels: {}, drawn: {}, seen: {}, followed: {} })
})

describe('HOME 은 보내기만(publish_from_home)', () => {
  it('좁힌 공정을 복사하고 모두 켰으면 지운다 — 출처는 HOME', () => {
    const store = sharedProcessStore.getState()
    store.publishFromHome(['Mold'], ['Saw', 'Mold', 'PMC'], { Mold: '몰드' })
    expect(sharedProcessStore.getState()).toMatchObject({ values: ['Mold'], origin: 'HOME', version: 1, labels: { Mold: '몰드' } })
    store.publishFromHome(['Saw', 'Mold', 'PMC'], ['Saw', 'Mold', 'PMC'])
    expect(sharedProcessStore.getState()).toMatchObject({ values: [], origin: '', version: 2 })
  })
})

describe('하나 따라감(follow_single · pick_single)', () => {
  it('값이 바뀐 뒤 처음 그 화면에서 하나이고 목록에 있으면 연다 — 한 번만', () => {
    sharedProcessStore.getState().publishFromHome(['Mold'], ['Saw', 'Mold'])
    const store = sharedProcessStore.getState()
    expect(store.followSingle(DETAIL, ['Saw', 'Mold'], false)).toBe('Mold')
    expect(sharedProcessStore.getState().followSingle(DETAIL, ['Saw', 'Mold'], false)).toBeNull()
    expect(singleApplied(sharedProcessStore.getState(), DETAIL, 'Mold')).toBe(true)
  })

  it('여럿이거나 목록에 없으면 보던 공정 · 들어온 길이 이긴다', () => {
    sharedProcessStore.getState().publishFromHome(['Mold', 'Saw'], ['Saw', 'Mold', 'PMC'])
    expect(sharedProcessStore.getState().followSingle(DETAIL, ['Saw', 'Mold'], false)).toBeNull()
    sharedProcessStore.getState().publishFromHome(['PMC'], ['Saw', 'Mold', 'PMC'])
    expect(sharedProcessStore.getState().followSingle(DETAIL, ['Saw', 'Mold'], false)).toBeNull()
    expect(sharedProcessStore.getState().followSingle(DETAIL, ['Saw', 'PMC'], true)).toBeNull()
    expect(sharedProcessStore.getState().followSingle(DETAIL, ['Saw', 'PMC'], false)).toBeNull()
  })

  it('판에서 직접 고른 공정은 공용 값을 그 하나로 바꾸고 이 화면은 본 것으로 친다', () => {
    sharedProcessStore.getState().publishFromHome(['Mold', 'Saw'], ['Saw', 'Mold', 'PMC'])
    sharedProcessStore.getState().pickSingle(DETAIL, 'PMC', { PMC: '피엠씨' })
    const state = sharedProcessStore.getState()
    expect(state).toMatchObject({ values: ['PMC'], origin: DETAIL, labels: { PMC: '피엠씨' } })
    expect(state.followSingle(DETAIL, ['PMC'], false)).toBeNull()
    expect(singleApplied(state, DETAIL, 'PMC')).toBe(true)
  })
})

describe('화면 표지(screen_mark · screen_order)', () => {
  it('그리지 않은 화면은 짐작(drawn 거짓) · 그린 화면은 그 선택지로 없는 공정을 가른다', () => {
    sharedProcessStore.getState().publishFromHome(['Mold', 'PMC'], ['Saw', 'Mold', 'PMC'])
    expect(markOf(sharedProcessStore.getState(), 'calculation_result')).toMatchObject({ drawn: false, follows: true, on: true })
    sharedProcessStore.getState().noteDrawn('산출 결과', 'multi', ['Saw', 'Mold'])
    const mark = markOf(sharedProcessStore.getState(), 'calculation_result')
    expect(mark).toMatchObject({ drawn: true, on: true, inside: ['Mold'], missing: ['PMC'] })
    expect(screenOrder(['PMC', 'Mold'], mark)).toEqual(['Mold', 'PMC'])
    expect(markOf(sharedProcessStore.getState(), 'home')).toBeNull()
  })

  it('하나 따라감은 값이 하나일 때만 따르고, 본 뒤에는 지금 공정이 따라 연 공정일 때만 걸린다', () => {
    sharedProcessStore.getState().publishFromHome(['Mold', 'PMC'], ['Saw', 'Mold', 'PMC'])
    expect(screenMark(sharedProcessStore.getState(), DETAIL, 'single')).toMatchObject({ follows: false, on: false })
    sharedProcessStore.getState().publishFromHome(['Mold'], ['Saw', 'Mold', 'PMC'])
    sharedProcessStore.getState().followSingle(DETAIL, ['Saw', 'Mold'], false)
    sharedProcessStore.getState().noteDrawn(DETAIL, 'single', ['Saw', 'Mold'], 'Saw')
    expect(screenMark(sharedProcessStore.getState(), DETAIL, 'single')).toMatchObject({ follows: true, on: false })
    sharedProcessStore.getState().noteDrawn(DETAIL, 'single', ['Saw', 'Mold'], 'Mold')
    expect(screenMark(sharedProcessStore.getState(), DETAIL, 'single')).toMatchObject({ on: true, inside: ['Mold'] })
  })
})
