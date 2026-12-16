// Purpose: 가용설비 현황 조작 부품 — 제목 글 가르기 · 고르기 줄 · 여럿 고르기(목록 Esc 는 목록만) · 화면 탭 점.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Dialog } from '../../ui/kit/Dialog.tsx'
import { Popover } from '../../ui/stlike/stlike.tsx'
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

  it('팝업 안 손 팝오버 안에서 목록을 연 채 Esc 는 목록만 닫고(키를 막음) 다음 Esc 가 판을 닫는다(지금 st.multiselect)', () => {
    const options = [
      { value: 'Mold', label: '몰드' },
      { value: 'AVI', label: 'AVI' },
    ]
    render(
      <Dialog look="stl" size="md" title="설정" open onClose={() => {}}>
        <Popover label="표 보기">
          <MultiSelect label="볼 컬럼" options={options} value={[]} onChange={() => {}} placeholder="전체" testId="ms" />
        </Popover>
      </Dialog>,
    )
    const toggle = screen.getByRole('button', { name: '표 보기' })
    fireEvent.click(toggle)
    const field = screen.getByTestId('ms').querySelector('button.eq-multi-field') as HTMLButtonElement
    // 칸 단추에서 연 목록 · 목록 안 찾기 칸 두 자리에서 잰다 — 둘 다 목록만 닫히고 초점은 칸 단추.
    for (const from of ['field', 'search'] as const) {
      field.focus()
      fireEvent.click(field)
      const search = screen.getByRole('textbox', { name: '볼 컬럼' })
      const at = from === 'field' ? field : search
      at.focus()
      expect([from, fireEvent.keyDown(at, { key: 'Escape' })]).toEqual([from, false])
      expect(screen.queryByRole('checkbox', { name: '몰드' })).toBeNull()
      expect(screen.getByTestId('ms')).toBeTruthy()
      expect(document.activeElement).toBe(field)
    }
    expect(fireEvent.keyDown(field, { key: 'Escape' })).toBe(false)
    expect(screen.queryByTestId('ms')).toBeNull()
    expect(document.activeElement).toBe(toggle)
  })

  it('목록을 연 채 초점이 칸 밖(판 안 다른 칸)이면 Esc 는 여럿 고르기가 받지 않는다 — 판이 닫히고 초점은 연 단추', () => {
    render(
      <Dialog look="stl" size="md" title="설정" open onClose={() => {}}>
        <Popover label="표 보기">
          <MultiSelect label="볼 컬럼" options={[{ value: 'Mold', label: '몰드' }]} value={[]} onChange={() => {}} placeholder="전체" testId="ms" />
          <button type="button">다른 칸</button>
        </Popover>
      </Dialog>,
    )
    const toggle = screen.getByRole('button', { name: '표 보기' })
    fireEvent.click(toggle)
    fireEvent.click(screen.getByTestId('ms').querySelector('button.eq-multi-field') as HTMLButtonElement)
    expect(screen.getByRole('checkbox', { name: '몰드' })).toBeTruthy()
    const other = screen.getByRole('button', { name: '다른 칸' })
    other.focus()
    expect(fireEvent.keyDown(other, { key: 'Escape' })).toBe(false)
    expect(screen.queryByTestId('ms')).toBeNull()
    expect(document.activeElement).toBe(toggle)
  })

  it('목록 안 손잡이가 먼저 막은 Esc 는 목록을 닫지 않는다', () => {
    render(<MultiSelect label="볼 컬럼" options={[{ value: 'Mold', label: '몰드' }]} value={[]} onChange={() => {}} placeholder="전체" testId="ms" />)
    fireEvent.click(screen.getByTestId('ms').querySelector('button.eq-multi-field') as HTMLButtonElement)
    const search = screen.getByRole('textbox', { name: '볼 컬럼' })
    search.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') event.preventDefault()
    })
    search.focus()
    expect(fireEvent.keyDown(search, { key: 'Escape' })).toBe(false)
    expect(screen.getByRole('checkbox', { name: '몰드' })).toBeTruthy()
    expect(document.activeElement).toBe(search)
  })
})

describe('ScreenTabs', () => {
  it('저장하지 않은 편집이 있는 탭에 점을 단다', () => {
    const items = [
      { id: 'master', label: '설비 마스터', icon: 'table_rows' },
      { id: 'preference', label: 'Preference', icon: 'tune' },
    ] as const
    render(<ScreenTabs items={items} value="master" onChange={() => {}} label="가용설비 현황" dots={new Set(['preference'] as const)} testId="tabs" />)
    expect(screen.getByRole('tab', { name: /Preference/ }).querySelector('.kit-tab-dot')).toBeTruthy()
    expect(screen.getByRole('tab', { name: /설비 마스터/ }).querySelector('.kit-tab-dot')).toBeNull()
  })
})
