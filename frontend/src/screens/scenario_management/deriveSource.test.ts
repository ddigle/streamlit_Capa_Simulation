// Purpose: 시험 — 파생 저장 원본 상자의 리비전 씨앗 규칙(지금 render_source_selector): 올라와 있는 리비전을 따라 다시 서고, 일부러 고른 리비전은 활성이 그대로인 동안 남는다.
import { describe, expect, it } from 'vitest'
import { chosenRevision, EMPTY_SEED, followSeed } from './DeriveSource.tsx'

describe('원본 리비전 씨앗(test_source_revisions_follow_a_changed_active_revision_in_both_roles)', () => {
  it('올라와 있는 리비전이 이 시나리오 것이면 그것으로 선다', () => {
    expect(followSeed(EMPTY_SEED, 'r1')).toEqual({ picked: 'r1', mark: 'r1' })
  })

  it('일부러 고른 리비전은 활성이 그대로인 동안 남고, 활성이 바뀌면 새 활성으로 다시 선다', () => {
    const picked = { picked: 'r0', mark: 'r1' }
    expect(followSeed(picked, 'r1')).toBe(picked)
    expect(followSeed(picked, 'r2')).toEqual({ picked: 'r2', mark: 'r2' })
  })

  it('다른 시나리오가 올라오면 고른 것은 두고 씨앗 표지만 버린다 — 같은 리비전으로 돌아오면 다시 선다', () => {
    const away = followSeed({ picked: 'r0', mark: 'r1' }, null)
    expect(away).toEqual({ picked: 'r0', mark: null })
    expect(followSeed(away, 'r1')).toEqual({ picked: 'r1', mark: 'r1' })
    expect(followSeed(EMPTY_SEED, null)).toBe(EMPTY_SEED)
  })

  it('고른 것이 목록에 없으면 첫 리비전(지금 prune_choice 기본값)', () => {
    expect(chosenRevision({ picked: 'gone', mark: null }, ['r2', 'r1'])).toBe('r2')
    expect(chosenRevision({ picked: 'r1', mark: null }, ['r2', 'r1'])).toBe('r1')
    expect(chosenRevision(EMPTY_SEED, [])).toBeNull()
  })
})
