// Purpose: 시험 — 바깥 틀 공정 글자(지금 process_field._label_of · process_labels.unique_format_func 와 같은 판정).
import { describe, expect, it } from 'vitest'
import { normalizeProcessText, screenLabelOf, uniqueFormat } from './processLabels.ts'
import type { SharedProcessState } from './sharedProcess.ts'

type Held = Pick<SharedProcessState, 'values' | 'labels' | 'drawn'>

function held(values: string[], labels: Record<string, string> = {}, drawn: Held['drawn'] = {}): Held {
  return { values, labels, drawn }
}

describe('uniqueFormat(지금 unique_format_func)', () => {
  it('표시명이 다른 선택지의 원본과 같으면 「표시명 (원본)」, 표시명 없는 선택지는 글자 그대로', () => {
    const text = uniqueFormat({ 'Shipping Inspection': 'AVI' }, ['AVI', 'Shipping Inspection', 'Mold'])
    expect(['AVI', 'Shipping Inspection', 'Mold'].map(text)).toEqual(['AVI', 'AVI (Shipping Inspection)', 'Mold'])
  })

  it('겹치지 않으면 맨 표시명, 표지값과 겹치면 가름, 가른 글자가 또 겹치면 표시명 붙은 쪽에 (2)', () => {
    expect(uniqueFormat({ Mold: 'MD' }, ['Mold', 'DA'])('Mold')).toBe('MD')
    expect(uniqueFormat({ Mold: '전체 합계' }, ['Mold'], ['전체 합계'])('Mold')).toBe('전체 합계 (Mold)')
    const text = uniqueFormat({ A: 'X', B: 'X' }, ['A', 'B', 'X (A)'])
    expect(['A', 'B', 'X (A)'].map(text)).toEqual(['X (A) (2)', 'X (B)', 'X (A)'])
  })

  it('선택지 밖 값은 원본 뒤에 보이지 않는 글자(U+2060)를 붙여 어떤 선택지 글자와도 겹치지 않는다', () => {
    expect(uniqueFormat({}, ['A'])('B')).toBe('B⁠')
  })

  it('비교는 앞뒤 빈칸 · U+00A0 을 정리한 글자로', () => {
    expect(normalizeProcessText(' Mold ')).toBe('Mold')
    expect(uniqueFormat({ Mold: 'MD' }, ['Mold '])('Mold ')).toBe('MD')
  })
})

describe('screenLabelOf(지금 _label_of)', () => {
  const profile = { 'Shipping Inspection': 'AVI', 'Wafer Saw': 'WS' }

  it('Space(원본 이름 화면)는 보낸 표시명 · 프로필이 있어도 원본', () => {
    const label = screenLabelOf('space_status', held(['Wafer Saw'], { 'Wafer Saw': '옛 이름' }), profile)
    expect(label('Wafer Saw')).toBe('Wafer Saw')
  })

  it('표시명 화면은 보낸 글자보다 지금 프로필이 먼저(같은 탭의 Proc Rename 뒤 옛 이름이 남지 않음)', () => {
    const label = screenLabelOf('calculation_result', held(['Wafer Saw'], { 'Wafer Saw': '옛 이름' }), profile)
    expect(label('Wafer Saw')).toBe('WS')
  })

  it('따라가지 않는 화면(HOME) · Space 에서 고른 값(보낸 글자 없음)도 프로필 표시명, 그린 선택지로 겹친 표시명을 가름', () => {
    const drawn = { '산출 결과': { mode: 'multi' as const, options: ['AVI', 'Shipping Inspection', 'Wafer Saw'], selected: null } }
    expect(screenLabelOf('home', held(['Shipping Inspection'], {}, drawn), profile)('Shipping Inspection')).toBe('AVI (Shipping Inspection)')
    expect(screenLabelOf('calculation_result', held(['Shipping Inspection'], {}, drawn), profile)('Shipping Inspection')).toBe(
      'AVI (Shipping Inspection)',
    )
  })

  it('프로필이 비었으면(읽지 못함 · 표시명 없음) 보낸 글자, 그것도 없으면 원본', () => {
    const label = screenLabelOf('home', held(['Wafer Saw', 'Mold'], { 'Wafer Saw': 'WS' }), {})
    expect([label('Wafer Saw'), label('Mold')]).toEqual(['WS', 'Mold'])
  })
})
