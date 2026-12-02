// Purpose: 브라우저 적용 전 편집(작은 편집표)을 서버 변경에 더하는 셈 — 칩 줄 차례 · 탭 점 풍선 · 떠나기.
import { describe, expect, it } from 'vitest'
import type { Changes } from './changes.ts'
import { closeAsk, leaveList, localEditsStore, mergeChanges } from './localEdits.ts'

const server: Changes = {
  items: [
    { group: 'lose', page: '기준 정보', text: '적용 전 편집 · UPEH', top: '기준 정보 적용 전', href: 'reference_data', tab: '' },
    { group: 'keep', page: '가용설비 · Space', text: '설비 편집 저장 안 함', top: '설비 미저장', href: 'available_equipment_status', tab: '' },
  ],
  marks: { available_equipment_status: '저장하지 않은 설비 편집' },
  leave: false,
}

describe('mergeChanges', () => {
  it('적용 전 편집이 없으면 서버 값 그대로', () => {
    expect(mergeChanges(server, {})).toBe(server)
  })

  it('작은 편집표 적용 전 편집은 잃음 묶음 끝 줄 · 탭 점 풍선 꼬리 · 떠나기 확인이 된다', () => {
    const merged = mergeChanges(server, {
      available_equipment_status: { page: '가용설비 현황', names: ['비가동 일정'], top: '가용설비 적용 전' },
    })
    expect(merged?.items.map((item) => item.top)).toEqual(['기준 정보 적용 전', '가용설비 적용 전', '설비 미저장'])
    expect(merged?.items[1]).toMatchObject({ group: 'lose', text: '적용 전 편집 · 비가동 일정', href: 'available_equipment_status' })
    expect(merged?.marks.available_equipment_status).toBe('저장하지 않은 설비 편집 · 적용 전 편집: 가용설비 현황 · 비가동 일정')
    expect(merged?.leave).toBe(true)
  })

  it('서버 값이 아직 없어도(첫 받기 전) 적용 전 편집만으로 칩 · 점 · 떠나기가 선다', () => {
    const merged = mergeChanges(undefined, { s: { page: '화면', names: ['기존 보유대수', '비가동 일정'], top: '적용 전' } })
    expect(merged).toEqual({
      items: [{ group: 'lose', page: '화면', text: '적용 전 편집 · 기존 보유대수, 비가동 일정', top: '적용 전', href: 's', tab: '' }],
      marks: { s: '적용 전 편집: 화면 · 기존 보유대수, 화면 · 비가동 일정' },
      leave: true,
    })
  })

  it('저장소는 같은 값이면 바꾸지 않고, 빈 이름이면 걷는다', () => {
    const store = localEditsStore.getState()
    store.set('s', { page: '화면', names: ['비가동 일정'], top: '적용 전' })
    const first = localEditsStore.getState().edits
    store.set('s', { page: '화면', names: ['비가동 일정'], top: '적용 전' })
    expect(localEditsStore.getState().edits).toBe(first)
    store.set('s', null)
    expect(localEditsStore.getState().edits).toEqual({})
  })
})

describe('화면 탭 × 확인(UI-STA-02)', () => {
  const LEAVE = '적용하지 않은 편집이 사라집니다 — {list}\n이 화면을 떠날까요?'

  it('그 화면에 적용 전 편집이 없으면 묻지 않는다', () => {
    localEditsStore.getState().set('s', null)
    expect(closeAsk('s', LEAVE)).toBeNull()
  })

  it('있으면 지금 leave_notice 꼴(「제목 · 이름」 을 쉼표로)로 한 번 묻는다', () => {
    const edit = { page: '가용설비 현황', names: ['기존 보유대수', '비가동 일정'], top: '가용설비 적용 전' }
    expect(leaveList(edit)).toBe('가용설비 현황 · 기존 보유대수, 가용설비 현황 · 비가동 일정')
    localEditsStore.getState().set('available_equipment_status', edit)
    expect(closeAsk('available_equipment_status', LEAVE)).toBe(
      '적용하지 않은 편집이 사라집니다 — 가용설비 현황 · 기존 보유대수, 가용설비 현황 · 비가동 일정\n이 화면을 떠날까요?',
    )
    expect(closeAsk('home', LEAVE)).toBeNull()
    localEditsStore.getState().set('available_equipment_status', null)
  })
})
