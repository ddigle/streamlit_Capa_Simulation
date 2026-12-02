// Purpose: 설비 편집 미저장 표지 — 설비 시나리오 줄 배지 · 주황 띠 · 머리 띠 꼬리를 바꾸고, 잠근 꼴(「(고정)」)에는 달지 않는다.
import { describe, expect, it } from 'vitest'
import type { Conditions } from '../api/types.ts'
import { withEquipmentUnsaved } from './equipmentUnsaved.ts'

const base: Conditions = {
  items: [],
  selected: [202601, 202612],
  rows: [
    { slug: 'scenario', name: '시나리오', status: null, value: '증설안 · r2', pending: false },
    { slug: 'equipment', name: '설비 시나리오', status: { text: '공식 v3', color: 'green' }, value: '운영 일정 · r3', pending: false },
  ],
}
const unsaved = {
  unsaved: true,
  count: 2,
  badge: { text: '미저장 변경', color: 'orange' },
  suffix: '설비 시나리오 · 운영 일정 · r3 · 미저장 변경',
  locked_mark: '(고정)',
}

describe('withEquipmentUnsaved', () => {
  it('marks the equipment row and the header tail while edits are unsaved', () => {
    const shown = withEquipmentUnsaved(base, '설비 시나리오 · 운영 일정 · r3 · 공식 v3', unsaved)
    const row = shown.conditions?.rows[1]
    expect(row?.status).toEqual({ text: '미저장 변경', color: 'orange' })
    expect(row?.pending).toBe(true)
    expect(shown.suffix).toBe('설비 시나리오 · 운영 일정 · r3 · 미저장 변경')
    expect(shown.conditions?.rows[0]).toBe(base.rows[0])
  })

  it('leaves everything alone when nothing is unsaved', () => {
    const shown = withEquipmentUnsaved(base, '꼬리', { ...unsaved, unsaved: false, count: 0 })
    expect(shown.conditions).toBe(base)
    expect(shown.suffix).toBe('꼬리')
  })

  it('never marks a locked row and reports it as locked', () => {
    const locked: Conditions = {
      ...base,
      rows: [{ slug: 'equipment_scenario', name: '설비 시나리오', status: null, value: '운영 일정 · r3 (고정)', pending: false }],
    }
    const shown = withEquipmentUnsaved(locked, '꼬리', unsaved)
    expect(shown.conditions).toBe(locked)
    expect(shown.suffix).toBe('꼬리')
    expect(shown.locked(locked)).toBe(true)
    expect(shown.locked(base)).toBe(false)
  })
})
