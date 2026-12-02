// Purpose: 가용설비 현황 조작 부품 — 제목 글 가르기 · 고르기 줄 · 여럿 고르기 · 화면 탭 점.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { headingParts, MultiSelect, ScreenTabs, Segmented } from './controls.tsx'

afterEach(cleanup)

describe('headingParts', () => {
  it('마크다운 제목의 아이콘과 글을 가른다', () => {
    expect(headingParts('#### :material/event_busy: 월별 비가동대수(입력)')).toEqual({ icon: 'event_busy', text: '월별 비가동대수(입력)' })
    expect(headingParts('#### 주차별 설비 현황')).toEqual({ icon: null, text: '주차별 설비 현황' })
  })
})

describe('Segmented', () => {
  it('고른 것 하나만 눌린 꼴이고 누르면 그 값을 알린다', () => {
    const onChange = vi.fn<(value: string) => void>()
    render(<Segmented options={['차트', '표']} value="차트" onChange={onChange} label="표현" testId="seg" />)
    expect(screen.getByRole('button', { name: '차트' }).getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(screen.getByRole('button', { name: '표' }))
    expect(onChange).toHaveBeenCalledWith('표')
  })
})

describe('MultiSelect', () => {
  it('비면 안내 글, 펼쳐 고르면 값 목록에 더하고 다시 누르면 뺀다', () => {
    const onChange = vi.fn<(value: string[]) => void>()
    const options = [
      { value: 'Mold', label: '몰드' },
      { value: 'AVI', label: 'AVI' },
    ]
    const { rerender } = render(<MultiSelect label="공정소분류" options={options} value={[]} onChange={onChange} placeholder="전체" testId="ms" />)
    expect(screen.getByText('전체')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { expanded: false }))
    fireEvent.click(screen.getByRole('checkbox', { name: '몰드' }))
    expect(onChange).toHaveBeenLastCalledWith(['Mold'])
    rerender(<MultiSelect label="공정소분류" options={options} value={['Mold']} onChange={onChange} placeholder="전체" testId="ms" />)
    expect(screen.getAllByText('몰드').length).toBeGreaterThan(0)
    fireEvent.click(screen.getByRole('checkbox', { name: '몰드' }))
    expect(onChange).toHaveBeenLastCalledWith([])
  })
})

describe('ScreenTabs', () => {
  it('저장하지 않은 편집이 있는 탭에 점을 단다', () => {
    const items = [
      { id: 'master', label: '설비 마스터', icon: 'table_rows' },
      { id: 'preference', label: 'Preference', icon: 'tune' },
    ] as const
    render(<ScreenTabs items={items} value="master" onChange={() => {}} label="가용설비 현황" dots={new Set(['preference'] as const)} testId="tabs" />)
    expect(screen.getByRole('tab', { name: /Preference/ }).querySelector('.eq-tab-dot')).toBeTruthy()
    expect(screen.getByRole('tab', { name: /설비 마스터/ }).querySelector('.eq-tab-dot')).toBeNull()
  })
})
