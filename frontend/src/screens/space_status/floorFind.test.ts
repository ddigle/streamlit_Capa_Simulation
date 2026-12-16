// Purpose: 시험 — 층 보기 「설비 찾기」 후보 꼴(층 이름은 처음 만난 차례로 한 번 · 줄은 받은 차례 · 아직 받지 못함 null).
import { describe, expect, it } from 'vitest'
import { floorFind } from './floorFind.ts'

const FLOORS = [
  { label: 'C1 1F', param: 'C1-1F' },
  { label: 'C2 3F', param: 'C2-3F' },
]

describe('층 보기 설비 찾기 후보', () => {
  it('FAB 도면 data find 와 같은 꼴 — 층 이름은 한 번씩, 설비명은 받은 차례, 이름을 모르는 층은 주소 낱말을 푼다', () => {
    const made = floorFind({ 'DEMO-A': { floor: 'C2-3F' }, 'DEMO-B': { floor: 'C1-1F' }, 'DEMO-C': { floor: 'C2-3F' }, 'DEMO-D': { floor: 'C9-2F' } }, FLOORS, '')
    expect(made).toEqual({
      find: { floors: ['C2 3F', 'C1 1F', 'C9 2F'], units: [['DEMO-A', 0], ['DEMO-B', 1], ['DEMO-C', 0], ['DEMO-D', 2]] },
      openConfirm: '',
    })
  })

  it('후보를 아직 받지 못했으면 null 이고(칸은 잠긴 채 선다), 받았는데 비었으면 빈 목록이다 — 확인 글은 그대로 싣는다', () => {
    expect(floorFind(undefined, FLOORS, '열까요?')).toEqual({ find: null, openConfirm: '열까요?' })
    expect(floorFind({}, FLOORS, '')).toEqual({ find: { floors: [], units: [] }, openConfirm: '' })
  })
})
